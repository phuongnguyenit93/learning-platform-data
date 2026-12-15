# Chia hành vi lớn thành những bước có thể kiểm chứng độc lập

Một yêu cầu sản phẩm thường mô tả một kết quả lớn, chẳng hạn “khách hàng có thể đặt hàng”, “người dùng có thể đăng ký” hoặc “hệ thống xử lý thanh toán”. Nếu cố viết một test bao phủ toàn bộ hành vi ngay từ đầu, test thường có nhiều điều kiện chuẩn bị, nhiều phụ thuộc và nhiều lý do có thể thất bại. Khi test đỏ, người phát triển khó biết quy tắc nào chưa đúng; khi test xanh, cũng khó biết chính xác hành vi nào đã được bảo vệ.

Trong Test-Driven Development (TDD), hãy phân rã yêu cầu thành danh sách các hành vi nhỏ có thể quan sát và kiểm chứng riêng. Mỗi mục trong danh sách mô tả một quy tắc hoặc một tình huống có kết quả mong đợi rõ ràng. Ta chọn một mục, viết test thất bại, triển khai phần mã tối thiểu để test đạt, rồi cải thiện thiết kế trước khi chuyển sang mục tiếp theo. Cách làm này giữ phản hồi nhanh và giúp thay đổi mã an toàn theo chu trình Red–Green–Refactor.

Bài học thuộc mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, trong chương **Danh sách kiểm thử**. Mục tiêu là biết cách chia một hành vi lớn thành các bước nhỏ, ưu tiên chúng hợp lý và dùng JUnit cùng test double để kiểm tra từng quy tắc độc lập.

## 1. Danh sách kiểm thử là gì?

Danh sách kiểm thử (test list) là tập hợp các hành vi, ví dụ và điều kiện cần kiểm tra để xác nhận một yêu cầu. Danh sách giúp nhóm biến mô tả rộng thành các mục có thể thực hiện từng bước trong TDD. Nó có thể bắt đầu từ vài gạch đầu dòng và được cập nhật khi nhóm hiểu thêm về nghiệp vụ.

Một mục trong danh sách nên trả lời được ba câu hỏi:

1. **Điều kiện nào đang có?** Trạng thái ban đầu, dữ liệu, vai trò hoặc cấu hình liên quan là gì?
2. **Hành động hoặc sự kiện nào xảy ra?** Người dùng gọi chức năng nào, hoặc hệ thống nhận sự kiện nào?
3. **Kết quả quan sát được là gì?** Giá trị trả về, trạng thái, thông điệp hoặc tương tác nào phải xảy ra?

Ví dụ, “kiểm tra thanh toán” là mục quá rộng. Có thể chia thành “khi cổng thanh toán xác nhận thành công, đơn chuyển sang trạng thái đã thanh toán” và “khi cổng thanh toán từ chối, đơn không được đánh dấu đã thanh toán”. Mỗi mục có điều kiện và kết quả khác nhau, do đó có thể viết test và chẩn đoán độc lập.

Test list không nhất thiết là danh sách tên các phương thức test. Nó mô tả hành vi cần được bảo vệ, độc lập với việc sau này nhóm chọn unit test, integration test hay acceptance test để xác nhận hành vi đó. Một mục có thể dẫn đến một test, một nhóm test tham số hóa hoặc một vài test ở các cấp độ khác nhau.

## 2. Tìm ranh giới để chia một hành vi lớn

Đọc yêu cầu và tìm các điểm mà kết quả có thể thay đổi. Những điểm sau thường là ranh giới hữu ích:

### Các bước trong luồng nghiệp vụ

Tách luồng theo những kết quả có ý nghĩa với người dùng hoặc hệ thống. Ví dụ, quy trình đặt hàng có thể gồm xác nhận giỏ hàng, tính tổng tiền, kiểm tra tồn kho, tạo đơn, yêu cầu thanh toán và cập nhật trạng thái thanh toán. Mỗi bước có thể có hợp đồng đầu vào và đầu ra riêng.

### Nhánh điều kiện

Mỗi nhánh có quy tắc khác nhau có thể trở thành một mục riêng: khách hàng đủ điều kiện được áp dụng ưu đãi; khách hàng không đủ điều kiện thì không được áp dụng. Với một điều kiện có ngưỡng, cần kiểm tra giá trị ngay dưới, đúng tại và ngay trên ngưỡng nếu cả ba trường hợp có thể tạo ra kết quả khác nhau.

### Trạng thái trước và sau hành động

Một hành động có thể làm thay đổi trạng thái. Hãy liệt kê trạng thái hợp lệ và chuyển đổi được phép. Ví dụ, đơn hàng từ `PENDING_PAYMENT` có thể chuyển sang `PAID` khi thanh toán thành công; một sự kiện thanh toán thất bại không được làm đơn chuyển sang `PAID`.

### Dữ liệu đầu vào và trường hợp biên

Tìm dữ liệu rỗng, thiếu, không hợp lệ, trùng lặp, giá trị cực trị và các kết hợp có ý nghĩa. Không cần tạo mọi tổ hợp có thể. Chỉ tách thành mục riêng khi trường hợp đó đại diện cho một quy tắc hoặc rủi ro cần được kiểm tra.

### Phụ thuộc và kết quả lỗi

Nếu hành vi gọi cơ sở dữ liệu, cổng thanh toán, dịch vụ gửi thư hoặc đồng hồ hệ thống, hãy xác định các phản hồi có thể ảnh hưởng đến kết quả. Ví dụ: phụ thuộc trả về thành công, từ chối, timeout hoặc dữ liệu không hợp lệ. Các tình huống này có thể là các mục riêng trong test list.

## 3. Tiêu chí của một bước có thể kiểm chứng độc lập

Một bước đủ nhỏ khi người viết có thể giải thích rõ điều kiện, hành động và kết quả mà không cần hiểu toàn bộ luồng lớn. Hãy dùng các tiêu chí sau để xem một mục đã đủ rõ chưa:

- **Có một mục tiêu hành vi chính:** tên mục thể hiện một quy tắc cụ thể, chẳng hạn “từ chối mã giảm giá đã hết hạn”.
- **Có đầu vào và trạng thái xác định:** test biết dữ liệu cần chuẩn bị, trạng thái ban đầu và phụ thuộc nào cần kiểm soát.
- **Có kết quả quan sát được:** test có thể kiểm tra giá trị trả về, trạng thái hoặc tương tác thuộc hợp đồng của thành phần.
- **Có thể chạy lặp lại:** cùng dữ liệu và điều kiện cho cùng kết quả; thời gian, ngẫu nhiên và dịch vụ ngoài được kiểm soát khi cần.
- **Thất bại có thể chẩn đoán:** khi test đỏ, người phát triển có thể xác định quy tắc hoặc ranh giới nào đang sai.
- **Không buộc phải triển khai toàn bộ tính năng:** có thể viết mã tối thiểu để hoàn thành mục này rồi tiếp tục mở rộng.

“Một hành vi” không có nghĩa là chỉ có một assertion. Một test có thể kiểm tra nhiều khía cạnh của cùng một kết quả, ví dụ đơn được tạo với đúng tổng tiền và trạng thái ban đầu. Nhưng nếu test đồng thời kiểm tra quy tắc tính giảm giá, gửi email, ghi kho và xử lý hoàn tiền, nó đang gộp nhiều hành vi có thể thất bại độc lập. Hãy chia theo hợp đồng và mục tiêu kiểm tra, không chia máy móc theo số dòng mã.

## 4. Ví dụ: phân rã yêu cầu đặt hàng

Giả sử yêu cầu sản phẩm đã xác nhận rằng khách hàng có thể đặt hàng từ giỏ hàng, hệ thống kiểm tra hàng tồn kho, tạo đơn và gửi yêu cầu thanh toán. Để minh họa, giả định hợp đồng nghiệp vụ quy định:

- Giỏ hàng rỗng không thể tạo đơn.
- Mỗi dòng hàng phải có số lượng dương.
- Chỉ mặt hàng đủ tồn kho mới được đặt.
- Đơn được tạo ở trạng thái `PENDING_PAYMENT` trước khi có kết quả thanh toán.
- Thanh toán được xác nhận thành công thì đơn chuyển sang `PAID`.
- Thanh toán bị từ chối thì đơn giữ trạng thái chưa thanh toán và lưu kết quả thất bại.

Đây là các quy tắc giả định của ví dụ. Trong dự án thực tế, test list phải lấy quy tắc từ yêu cầu đã được xác nhận và ghi lại câu hỏi còn mở nếu có.

Một test duy nhất tên `placesOrderSuccessfully` có thể cố kiểm tra tất cả các bước trên. Thay vào đó, lập danh sách hành vi theo các nhóm sau:

| Nhóm | Mục kiểm thử | Kết quả cần xác nhận |
|---|---|---|
| Giỏ hàng | Từ chối giỏ hàng rỗng | Không tạo đơn; trả lỗi phù hợp |
| Giỏ hàng | Từ chối số lượng bằng không hoặc âm | Không tạo đơn với dòng hàng không hợp lệ |
| Tồn kho | Chấp nhận mặt hàng đủ số lượng | Có thể tiếp tục quy trình tạo đơn |
| Tồn kho | Từ chối khi số lượng yêu cầu vượt tồn kho | Không tạo đơn có hàng không đủ |
| Tạo đơn | Tạo đơn với các dòng hàng hợp lệ | Đơn có mã, các dòng hàng và tổng tiền đúng |
| Trạng thái | Đơn mới ở trạng thái chờ thanh toán | Đơn mang trạng thái `PENDING_PAYMENT` |
| Thanh toán | Cổng thanh toán xác nhận thành công | Đơn chuyển sang `PAID` |
| Thanh toán | Cổng thanh toán từ chối | Đơn không được đánh dấu `PAID` và lưu kết quả phù hợp |

Danh sách trên đã chuyển yêu cầu rộng thành các kết quả có thể kiểm chứng. Nhóm có thể bắt đầu với quy tắc nhỏ nhất, ví dụ từ chối giỏ hàng rỗng, rồi mở rộng từng bước. Khi test tạo đơn cần tồn kho hoặc cổng thanh toán, có thể dùng test double để kiểm soát phản hồi của các phụ thuộc.

### Sắp xếp thứ tự thực hiện

Thứ tự trong test list có thể dựa trên giá trị và rủi ro:

1. Bắt đầu với quy tắc cốt lõi, dễ xác nhận và ít phụ thuộc, chẳng hạn từ chối giỏ hàng rỗng.
2. Bổ sung xác thực dữ liệu và các điều kiện biên của dòng hàng.
3. Kiểm tra quyết định nghiệp vụ quan trọng như tồn kho và tổng tiền.
4. Xác nhận việc tạo đơn và trạng thái ban đầu.
5. Thêm các kết quả từ phụ thuộc như thanh toán thành công, từ chối, timeout hoặc phản hồi không hợp lệ khi chúng thuộc phạm vi yêu cầu.

Đây là thứ tự gợi ý, không phải trình tự bắt buộc. Nếu rủi ro lớn nhất nằm ở tính đúng đắn của thanh toán hoặc đồng bộ tồn kho, hãy đưa các hành vi đó lên sớm sau khi đã làm rõ hợp đồng phụ thuộc. Không để một bước phụ thuộc chưa có câu trả lời chặn những bước độc lập khác.

## 5. Tạo test list từ câu chuyện nghiệp vụ

Có thể thực hiện theo quy trình sau:

1. **Viết lại mục tiêu:** tóm tắt người dùng muốn đạt kết quả gì và lý do nghiệp vụ.
2. **Xác định ranh giới:** tìm thành phần chịu trách nhiệm, đầu vào, trạng thái và phụ thuộc có ảnh hưởng.
3. **Liệt kê đường đi chính:** ghi các bước cần xảy ra trong trường hợp thành công.
4. **Liệt kê nhánh và ngoại lệ:** thêm điều kiện từ chối, lỗi phụ thuộc, dữ liệu biên và trạng thái không hợp lệ.
5. **Viết kết quả quan sát:** thay các cụm mơ hồ như “xử lý đúng” bằng trạng thái, giá trị hoặc tương tác cụ thể.
6. **Kiểm tra câu hỏi còn mở:** đánh dấu điều chưa được xác nhận và tìm người hoặc nguồn có thẩm quyền giải đáp.
7. **Ưu tiên:** sắp xếp theo giá trị, rủi ro, phụ thuộc và khả năng tạo phản hồi sớm.
8. **Cập nhật liên tục:** sau mỗi test hoặc khi hiểu thêm về nghiệp vụ, thêm, sửa hoặc gộp mục phù hợp và ghi lý do thay đổi.

Một test list không phải hợp đồng đóng băng. Nó là công cụ làm việc giúp nhóm nhìn thấy phạm vi đã hiểu và phần còn thiếu. Khi một mục được triển khai và có test ổn định, đánh dấu hoàn thành; nếu phát hiện một trường hợp mới, thêm mục mới thay vì âm thầm mở rộng một test cũ quá phức tạp.

## 6. Từ test list đến test JUnit

Giả sử quy tắc đầu tiên trong ví dụ đặt hàng là giỏ hàng rỗng không thể tạo đơn. Ta có thể chuyển mục đó thành một test đơn giản. Ví dụ dưới đây dùng tên lớp minh họa; constructor và API thực tế tùy thuộc vào thiết kế ứng dụng.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderServiceTest {
    private final OrderService orderService = new OrderService();

    @Test
    void rejectsAnEmptyCart() {
        Cart emptyCart = new Cart();

        OrderResult result = orderService.placeOrder(emptyCart);

        assertTrue(result.isRejected());
        assertEquals("CART_EMPTY", result.errorCode());
    }
}
```

Test này tập trung vào một hành vi: giỏ hàng rỗng bị từ chối. Nó không cần kiểm tra cổng thanh toán hoặc dịch vụ gửi email vì các thành phần đó không liên quan đến kết quả đang xác nhận. Nếu API của hệ thống dùng ngoại lệ thay cho `OrderResult`, assertion sẽ tương ứng với hợp đồng thực tế.

Sau đó, bổ sung mục kiểm tra số lượng không hợp lệ. Vì đây là cùng một quy tắc xác thực, JUnit tham số hóa có thể kiểm tra nhiều giá trị:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;

class CartLineTest {
    @ParameterizedTest
    @ValueSource(ints = {0, -1, -5})
    void rejectsNonPositiveQuantity(int quantity) {
        assertThrows(
            IllegalArgumentException.class,
            () -> new CartLine("SKU-001", quantity)
        );
    }
}
```

Ở đây, ba bộ dữ liệu cùng kiểm tra một quy tắc: số lượng phải dương. Nếu một giá trị có hành vi nghiệp vụ khác, chẳng hạn số lượng vượt giới hạn tối đa, hãy tạo mục riêng và mô tả kết quả riêng thay vì gom tất cả vào một test tham số hóa chỉ vì cùng kiểu dữ liệu.

### Kiểm tra hành vi có phụ thuộc

Khi kiểm tra việc tạo đơn, `OrderService` có thể cần `InventoryGateway` để hỏi số lượng còn lại. Dùng stub giúp test tập trung vào phản hồi của SUT:

```java
@Test
void rejectsOrderWhenRequestedQuantityExceedsStock() {
    InventoryGateway inventory = sku -> 2;
    OrderService service = new OrderService(inventory);
    Cart cart = cartWithItem("SKU-001", 3);

    OrderResult result = service.placeOrder(cart);

    assertTrue(result.isRejected());
    assertEquals("INSUFFICIENT_STOCK", result.errorCode());
}
```

Stub trong ví dụ luôn trả về tồn kho bằng hai để test kiểm tra yêu cầu ba sản phẩm. Nhờ kiểm soát phản hồi, test có thể xác nhận hành vi từ chối mà không cần kết nối cơ sở dữ liệu hoặc dịch vụ tồn kho thật. Trong mã thực tế, nên dùng interface và fixture phù hợp; ví dụ rút gọn này chỉ minh họa ranh giới phụ thuộc.

Không cần mock mọi phương thức nội bộ. Chỉ thay thế phụ thuộc ở ranh giới khi điều đó giúp kiểm soát dữ liệu, lỗi hoặc tương tác bên ngoài. Test nên ưu tiên xác nhận kết quả nghiệp vụ có thể quan sát, để refactor nội bộ không làm hỏng test khi hợp đồng không thay đổi.

## 7. Giữ mỗi bước nhỏ nhưng vẫn có ý nghĩa

Phân rã quá ít khiến test lớn, chậm và khó chẩn đoán. Phân rã quá nhiều lại tạo ra test vụn, lặp lại cùng một quy tắc hoặc gắn chặt vào cấu trúc cài đặt. Hãy cân bằng bằng cách xem xét:

- **Tách khi quy tắc khác nhau:** nếu đầu vào hoặc kết quả mong đợi thay đổi theo một điều kiện nghiệp vụ, cân nhắc một mục riêng.
- **Gộp khi chỉ là dữ liệu của cùng quy tắc:** nếu nhiều giá trị kiểm tra cùng một hành vi, dùng test tham số hóa thay vì sao chép nhiều test gần giống nhau.
- **Giữ riêng các kết quả lỗi có ý nghĩa:** thanh toán bị từ chối, timeout và phản hồi sai định dạng có thể đòi hỏi hành vi khác nhau; không gộp chúng nếu cách xử lý khác.
- **Không tách theo từng phương thức nội bộ:** một phương thức nhỏ không tự động tương ứng với một hành vi nghiệp vụ. Test nên bảo vệ hợp đồng quan sát được.
- **Giữ thời gian chạy phù hợp:** unit test nên nhanh; các kiểm tra tích hợp có thể chạy ở tầng riêng nếu cần hạ tầng hoặc thời gian dài hơn.

Một test thất bại nên chỉ ra đủ rõ mục tiêu cần sửa. Nếu test có quá nhiều bước chuẩn bị hoặc nhiều assertion cho các quy tắc không liên quan, hãy xem lại ranh giới. Nếu một test chỉ xác nhận rằng một getter trả lại đúng trường vừa gán mà không bảo vệ quy tắc nào, nó có thể không đem lại nhiều giá trị.

## 8. Ưu tiên và quản lý trạng thái test list

Không nhất thiết triển khai theo thứ tự các mục được phát hiện. Có thể dùng các tiêu chí sau để ưu tiên:

| Tiêu chí | Câu hỏi giúp sắp xếp |
|---|---|
| Giá trị nghiệp vụ | Hành vi này có quan trọng đối với luồng chính của người dùng không? |
| Rủi ro | Nếu sai, hậu quả về dữ liệu, tiền, bảo mật hoặc trải nghiệm là gì? |
| Phụ thuộc | Có thể kiểm tra ngay bằng dữ liệu xác định hay phải chờ hệ thống ngoài? |
| Khả năng học hỏi | Test này có giúp làm rõ một hợp đồng hoặc rủi ro kỹ thuật quan trọng không? |
| Chi phí phản hồi | Có thể viết và chạy nhanh để xác nhận một phần nhỏ của yêu cầu không? |

Có thể ghi trạng thái mỗi mục là **Chưa bắt đầu**, **Đang thực hiện**, **Đã đạt**, **Đang chờ xác nhận** hoặc **Bị thay thế**. Trạng thái chờ cần nêu rõ câu hỏi và người cần phản hồi. Trạng thái đã đạt nên gắn với test hoặc bằng chứng chạy tương ứng. Nếu quy tắc thay đổi, đánh giá lại mục liên quan và các test phụ thuộc.

Ví dụ danh sách thực hiện cho luồng đặt hàng:

| Thứ tự | Mục | Ưu tiên | Trạng thái minh họa |
|---:|---|---|---|
| 1 | Từ chối giỏ hàng rỗng | Cao | Đã đạt |
| 2 | Từ chối số lượng không hợp lệ | Cao | Đang thực hiện |
| 3 | Từ chối khi tồn kho không đủ | Cao | Chưa bắt đầu |
| 4 | Tạo đơn với tổng tiền đúng | Cao | Chưa bắt đầu |
| 5 | Đơn mới ở trạng thái chờ thanh toán | Cao | Chưa bắt đầu |
| 6 | Xử lý kết quả thanh toán thành công | Cao | Đang chờ hợp đồng tích hợp |
| 7 | Xử lý thanh toán bị từ chối hoặc timeout | Cao | Đang chờ xác nhận quy tắc |

Trạng thái trong bảng chỉ minh họa cách theo dõi. Dự án cần cập nhật theo tiến độ thực tế và liên kết từng mục với issue, test hoặc tài liệu tương ứng.

## 9. Liên hệ với chu trình Red–Green–Refactor

Test list tạo đầu vào cho vòng TDD. Với mỗi mục:

1. **Chọn một hành vi:** lấy mục ưu tiên cao đã đủ rõ và có thể kiểm tra.
2. **Red:** viết test thể hiện điều kiện và kết quả mong đợi; chạy test để xác nhận nó thất bại vì hành vi chưa được hỗ trợ.
3. **Green:** viết lượng mã nhỏ nhất để test đạt. Chạy lại test mới và các test liên quan.
4. **Refactor:** cải thiện cấu trúc mã sản phẩm hoặc test trong khi giữ hành vi được xác nhận. Chạy lại test.
5. **Cập nhật danh sách:** đánh dấu mục hoàn thành, bổ sung trường hợp mới nếu phát hiện, rồi chọn mục tiếp theo.

Nếu test đỏ do không biên dịch, sai cấu hình hoặc chuẩn bị dữ liệu sai, đó chưa phải bằng chứng tốt rằng hành vi cần triển khai đang thiếu. Sửa vấn đề của test trước, sau đó chạy lại để quan sát thất bại có ý nghĩa. Nếu một test mới làm test cũ đỏ, điều đó có thể báo hiệu hồi quy hoặc giả định cũ cần xem lại.

Khi một mục phụ thuộc vào dịch vụ ngoài, test double có thể giúp kiểm tra logic của SUT nhanh chóng. Sau đó, integration test xác nhận hợp đồng thực tế giữa các thành phần. Hai cấp kiểm tra bổ sung cho nhau: test đơn vị xác nhận hành vi trong điều kiện kiểm soát, còn test tích hợp kiểm tra việc phối hợp thực tế.

## 10. Những lỗi thường gặp khi chia hành vi

| Lỗi | Dấu hiệu | Cách cải thiện |
|---|---|---|
| Chỉ có một test cho cả tính năng | Test có nhiều bước và nhiều phụ thuộc | Chia theo quy tắc và kết quả quan sát được |
| Chia theo từng dòng hoặc phương thức | Nhiều test không bảo vệ quy tắc nghiệp vụ | Xem lại hợp đồng bên ngoài và mục tiêu của test |
| Bỏ qua nhánh lỗi | Chỉ có đường đi thành công | Bổ sung dữ liệu không hợp lệ, từ chối và lỗi phụ thuộc có ý nghĩa |
| Tạo mọi tổ hợp đầu vào | Test list dài, lặp và khó duy trì | Dùng phân vùng tương đương, giá trị biên và rủi ro để chọn trường hợp |
| Không ghi kết quả mong đợi | Mục kiểm tra mơ hồ như “xử lý đơn hàng” | Mô tả trạng thái, giá trị hoặc tương tác phải quan sát |
| Đưa giả định chưa xác nhận vào test | Expected thay đổi khi nghiệp vụ được làm rõ | Ghi câu hỏi mở và chờ quyết định có thẩm quyền |
| Test phụ thuộc dịch vụ thật ở mọi bước | Vòng lặp TDD chậm và không ổn định | Dùng test double ở unit test; dành integration test cho ranh giới cần xác nhận |
| Không cập nhật test list | Mục đã hoàn thành vẫn lặp lại hoặc mục mới bị bỏ sót | Cập nhật trạng thái sau mỗi vòng và ghi lý do thay đổi |

## 11. Checklist để đánh giá test list

- [ ] Yêu cầu lớn đã được chia thành các hành vi hoặc tình huống có mục tiêu rõ ràng.
- [ ] Mỗi mục mô tả điều kiện ban đầu, hành động và kết quả quan sát được.
- [ ] Các nhánh nghiệp vụ, trạng thái và trường hợp biên quan trọng đã được xem xét.
- [ ] Mỗi mục có thể kiểm tra mà không cần triển khai toàn bộ tính năng.
- [ ] Phụ thuộc cần kiểm soát đã được xác định; test double được dùng tại ranh giới phù hợp.
- [ ] Các câu hỏi chưa được xác nhận được đánh dấu và liên kết với người cần giải đáp.
- [ ] Test list được ưu tiên theo giá trị, rủi ro và khả năng tạo phản hồi sớm.
- [ ] Nhiều dữ liệu của cùng một quy tắc được nhóm hợp lý, ví dụ bằng test tham số hóa.
- [ ] Mỗi mục hoàn thành có test hoặc bằng chứng kiểm tra tương ứng.
- [ ] Danh sách được cập nhật khi có quy tắc mới, câu trả lời mới hoặc thay đổi yêu cầu.

Chia hành vi lớn thành các bước có thể kiểm chứng độc lập giúp TDD tập trung vào từng quy tắc có ý nghĩa. Với test list rõ ràng, nhóm có thể viết test nhỏ, nhận phản hồi nhanh từ JUnit, kiểm soát phụ thuộc bằng test double và mở rộng độ bao phủ theo rủi ro. Nhờ đó, mỗi vòng Red–Green–Refactor đều có mục tiêu cụ thể và tiến trình phát triển dễ theo dõi hơn.
