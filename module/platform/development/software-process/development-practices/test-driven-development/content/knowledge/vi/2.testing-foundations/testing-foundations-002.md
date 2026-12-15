# Phân biệt kiểm thử đơn vị, tích hợp, hợp đồng và đầu cuối

Trong một hệ thống phần mềm, một lỗi có thể nằm trong quy tắc nghiệp vụ, cách các thành phần phối hợp, giao diện giữa hai dịch vụ hoặc toàn bộ hành trình người dùng. Vì vậy, một loại kiểm thử duy nhất khó phát hiện mọi vấn đề với tốc độ và độ tin cậy phù hợp.

Bốn loại kiểm thử thường gặp là **kiểm thử đơn vị (unit test)**, **kiểm thử tích hợp (integration test)**, **kiểm thử hợp đồng (contract test)** và **kiểm thử đầu cuối (end-to-end test, E2E)**. Chúng khác nhau chủ yếu ở phạm vi được xác minh, ranh giới được kiểm tra và mức độ phụ thuộc vào môi trường thật.

Bài học này giúp bạn chọn đúng loại kiểm thử, đọc kết quả thất bại và kết hợp chúng trong quy trình Test-Driven Development (TDD) theo chu trình Red–Green–Refactor.

## 1. Bốn loại kiểm thử trả lời bốn câu hỏi khác nhau

Hãy hình dung một ứng dụng bán hàng có luồng đặt hàng. Người dùng gửi yêu cầu qua giao diện web hoặc API; dịch vụ đặt hàng tính giá, lưu đơn vào cơ sở dữ liệu và gọi dịch vụ thanh toán.

| Loại kiểm thử | Câu hỏi chính | Phạm vi thường kiểm tra | Phụ thuộc thường dùng |
|---|---|---|---|
| Đơn vị | Quy tắc hoặc thành phần nhỏ này có hành xử đúng không? | Một hàm, lớp hoặc đơn vị logic có ranh giới rõ | Thường thay thế phụ thuộc bằng fake, stub hoặc mock |
| Tích hợp | Các thành phần có phối hợp đúng khi kết nối với nhau không? | Repository với cơ sở dữ liệu, adapter với thư viện, hoặc nhiều thành phần trong một dịch vụ | Dùng một hay nhiều phụ thuộc thật trong môi trường kiểm thử |
| Hợp đồng | Hai bên có hiểu và tuân thủ cùng một giao ước giao tiếp không? | API, sự kiện, schema hoặc giao thức giữa consumer và provider | Dựa trên hợp đồng được mô tả; provider có thể chạy độc lập khi xác minh |
| Đầu cuối | Một luồng nghiệp vụ hoàn chỉnh có hoạt động từ điểm vào đến kết quả không? | Hành trình người dùng xuyên qua nhiều lớp hoặc dịch vụ | Dùng hệ thống gần với thực tế, gồm nhiều thành phần thật |

Các tên gọi này mô tả **mục tiêu và ranh giới của bài kiểm thử**, không phải số dòng mã hay số lớp được gọi. Một bài kiểm thử có thể gọi qua HTTP nhưng vẫn tập trung xác minh hợp đồng API. Một bài kiểm thử khác có thể dùng nhiều lớp trong cùng tiến trình nhưng tập trung xác minh tích hợp với cơ sở dữ liệu.

### Sơ đồ luồng đặt hàng

```text
Người dùng
   |
   v
Giao diện web / API
   |
   v
Dịch vụ đặt hàng -------> Dịch vụ thanh toán
   |
   v
OrderRepository
   |
   v
Cơ sở dữ liệu
```

- Kiểm thử đơn vị tập trung vào quy tắc tính giá hoặc quyết định có cho phép đặt hàng hay không.
- Kiểm thử tích hợp xác minh repository ghi và đọc dữ liệu đúng với cơ sở dữ liệu.
- Kiểm thử hợp đồng xác minh dịch vụ đặt hàng và dịch vụ thanh toán thống nhất về request, response và ý nghĩa của các trường.
- Kiểm thử đầu cuối xác minh người dùng có thể hoàn thành một đơn hàng và nhận được kết quả phù hợp.

## 2. Kiểm thử đơn vị: xác minh logic trong phạm vi nhỏ

Kiểm thử đơn vị xác minh hành vi của một phần logic có thể kiểm tra độc lập. Đơn vị có thể là một hàm, một lớp hoặc một nhóm nhỏ các đối tượng cộng tác chặt chẽ. Mục tiêu là nhận phản hồi nhanh và chỉ ra khá chính xác quy tắc nào đang sai.

Ví dụ, cửa hàng áp dụng mức giảm giá theo số lượng sản phẩm:

- Từ 0 đến 4 sản phẩm: không giảm giá.
- Từ 5 đến 9 sản phẩm: giảm 5%.
- Từ 10 sản phẩm trở lên: giảm 10%.
- Số lượng âm là dữ liệu không hợp lệ.

Đây là logic phù hợp với kiểm thử đơn vị vì không cần cơ sở dữ liệu, mạng hoặc dịch vụ thanh toán để xác định kết quả.

### Viết test trước theo Red–Green–Refactor

Với TDD, bắt đầu bằng một ví dụ mô tả hành vi mong muốn. Chẳng hạn, viết test cho trường hợp có 5 sản phẩm và kỳ vọng mức giảm là 5%. Khi chạy lần đầu, test thất bại vì lớp hoặc phương thức chưa tồn tại. Đó là bước **Red**.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "0, 0",
        "4, 0",
        "5, 5",
        "9, 5",
        "10, 10",
        "15, 10"
    })
    void returnsDiscountRateForItemCount(int itemCount, int expectedPercent) {
        assertEquals(expectedPercent, policy.ratePercentFor(itemCount));
    }
}
```

Sau đó viết phần mã tối thiểu để các test chuyển sang thành công (**Green**):

```java
public final class DiscountPolicy {
    public int ratePercentFor(int itemCount) {
        if (itemCount < 0) {
            throw new IllegalArgumentException("itemCount must not be negative");
        }
        if (itemCount >= 10) {
            return 10;
        }
        if (itemCount >= 5) {
            return 5;
        }
        return 0;
    }
}
```

Tiếp theo, bổ sung test cho dữ liệu không hợp lệ và xác minh ngoại lệ:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class DiscountPolicyInvalidInputTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void rejectsNegativeItemCount() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.ratePercentFor(-1)
        );
    }
}
```

Khi test đã xanh, có thể cải thiện tên biến, tách hằng số hoặc đơn giản hóa cấu trúc mà không đổi hành vi (**Refactor**). Chạy lại test sau mỗi thay đổi để phát hiện hồi quy.

### Trường hợp biên cần nghĩ đến

Test đơn vị thường hiệu quả khi kiểm tra các điểm chuyển giữa các nhánh, thay vì chỉ kiểm tra một giá trị đại diện. Với ví dụ giảm giá, các giá trị 4, 5, 9 và 10 quan trọng vì chúng nằm ngay trước hoặc tại ranh giới thay đổi chính sách.

Tùy nghiệp vụ, hãy xem xét thêm:

- Giá trị nhỏ nhất, lớn nhất và giá trị ngay ngoài miền hợp lệ.
- Chuỗi rỗng, danh sách rỗng, giá trị `null` hoặc trường bị thiếu.
- Số tiền bằng 0, số âm, độ chính xác thập phân và làm tròn.
- Dữ liệu trùng lặp, thứ tự phần tử và trạng thái không hợp lệ.
- Thời điểm sát ranh giới ngày, múi giờ hoặc thời hạn.

Không cần tạo test cho mọi tổ hợp dữ liệu. Hãy ưu tiên các ranh giới, quy tắc nghiệp vụ và trường hợp có hậu quả lớn nếu xử lý sai.

### Test double trong kiểm thử đơn vị

Khi đơn vị cần cộng tác với thành phần khác, test double giúp kiểm soát phụ thuộc và tạo phản hồi ổn định. Các dạng phổ biến gồm:

| Dạng | Công dụng | Ví dụ |
|---|---|---|
| Dummy | Đối tượng được truyền vào nhưng không dùng trong test | Một context rỗng để thỏa mãn tham số constructor |
| Stub | Trả về dữ liệu định trước | Repository luôn trả về một khách hàng mẫu |
| Fake | Cài đặt đơn giản có thể hoạt động được | Repository lưu dữ liệu trong map thay cho cơ sở dữ liệu |
| Mock | Ghi nhận và cho phép xác minh lời gọi | Xác minh dịch vụ gửi đúng yêu cầu đến cổng thanh toán |
| Spy | Bao một đối tượng thật và ghi nhận một phần tương tác | Theo dõi số lần một adapter được gọi |

Ví dụ, khi kiểm tra `CheckoutService`, có thể dùng fake repository và stub cho cổng thanh toán để kiểm soát dữ liệu trả về. Chỉ dùng mock khi tương tác đó là một phần quan trọng của hành vi cần xác minh, chẳng hạn không được gửi yêu cầu thu tiền khi giỏ hàng không hợp lệ.

Mock quá nhiều chi tiết nội bộ khiến test dễ hỏng khi refactor dù hành vi bên ngoài vẫn đúng. Hãy ưu tiên kiểm tra kết quả quan sát được; chỉ xác minh tương tác khi thứ tự hoặc việc gọi thành phần đó thực sự có ý nghĩa nghiệp vụ.

## 3. Kiểm thử tích hợp: xác minh các thành phần phối hợp

Một thành phần có thể đúng khi đứng riêng nhưng vẫn lỗi khi kết nối với thành phần khác. Nguyên nhân thường nằm ở cấu hình, ánh xạ dữ liệu, giao dịch, serialization, truy vấn, cách xử lý lỗi hoặc giả định về môi trường.

Kiểm thử tích hợp xác minh một ranh giới kết nối cụ thể. Ví dụ:

- Repository lưu và truy vấn dữ liệu qua cơ sở dữ liệu thật.
- Adapter chuyển đổi đúng dữ liệu giữa ứng dụng và thư viện bên ngoài.
- Một consumer gửi và nhận message đúng qua broker.
- Nhiều lớp trong một dịch vụ phối hợp đúng khi xử lý một yêu cầu.

Ví dụ sau minh họa kiểm thử repository bằng JUnit 5 và Spring Data JPA:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

@DataJpaTest
class OrderRepositoryIntegrationTest {
    @Autowired
    private OrderRepository orders;

    @Test
    void savesAndReloadsOrder() {
        Order order = new Order("order-42", "customer-7", 12500);

        orders.saveAndFlush(order);

        Order loaded = orders.findById("order-42").orElseThrow();
        assertNotNull(loaded);
        assertEquals("customer-7", loaded.getCustomerId());
        assertEquals(12500, loaded.getTotalInCents());
    }
}
```

Đây là ví dụ minh họa; constructor và getter cần khớp với mô hình `Order` của dự án. Điểm quan trọng là test đi qua repository và cơ chế persistence thực tế, thay vì thay repository bằng mock. Nhờ đó, test có thể phát hiện lỗi ánh xạ entity, câu lệnh truy vấn hoặc ràng buộc dữ liệu.

### Chọn môi trường tích hợp

Có thể dùng cơ sở dữ liệu trong bộ nhớ cho test nhanh nếu hành vi của nó đủ gần với cơ sở dữ liệu triển khai. Nếu ứng dụng phụ thuộc vào cú pháp SQL, kiểu dữ liệu, extension hoặc hành vi riêng của một hệ quản trị cụ thể, hãy chạy test với đúng loại cơ sở dữ liệu đó, thường qua container dùng riêng cho test.

Môi trường tích hợp nên có dữ liệu kiểm thử độc lập, cấu hình rõ ràng và cách dọn trạng thái sau mỗi test. Với test dùng transaction, cần hiểu transaction nào được rollback tự động và thao tác nào chạy ngoài transaction đó. Không để test phụ thuộc vào thứ tự chạy hoặc dữ liệu còn sót từ lần chạy trước.

### Khi nào nên dùng test double ở mức tích hợp?

Một test tích hợp thường giữ thật thành phần nằm ở ranh giới đang được kiểm tra. Chẳng hạn, khi kiểm tra repository thì dùng cơ sở dữ liệu thật trong môi trường test. Các phụ thuộc xa và khó kiểm soát như cổng thanh toán bên ngoài có thể được thay bằng stub hoặc sandbox.

Hãy ghi rõ phụ thuộc nào là thật, phụ thuộc nào được thay thế. Một test chỉ gọi mock của repository không thể chứng minh repository tích hợp đúng với cơ sở dữ liệu.

## 4. Kiểm thử hợp đồng: xác minh giao ước giữa hai bên

Trong hệ thống có nhiều dịch vụ, hai bên có thể triển khai độc lập nhưng vẫn phải thống nhất cách giao tiếp. **Hợp đồng** mô tả những điều consumer được phép gửi, những gì provider cam kết trả về và cách hai bên diễn giải dữ liệu.

Ví dụ, dịch vụ đặt hàng gọi API thanh toán bằng request:

```json
{
  "orderId": "order-42",
  "amount": 12500,
  "currency": "VND"
}
```

Hợp đồng có thể quy định rằng khi yêu cầu hợp lệ, provider trả mã HTTP `201` và JSON có `paymentId` dạng chuỗi cùng `status` thuộc tập giá trị đã thống nhất. Hợp đồng cũng nên mô tả các trường bắt buộc, trường tùy chọn, định dạng lỗi, ý nghĩa mã trạng thái và các quy tắc như tính idempotent nếu consumer dựa vào chúng.

Kiểm thử hợp đồng trả lời câu hỏi: **consumer và provider có còn tương thích với giao ước đã công bố không?**

### Consumer-driven contract

Với cách tiếp cận consumer-driven contract, consumer ghi lại những tương tác mà nó thực sự cần từ provider. Hợp đồng được lưu thành một tài liệu hoặc artifact có thể kiểm tra. Provider chạy bộ xác minh để chứng minh rằng phiên bản hiện tại vẫn đáp ứng những kỳ vọng đó.

Quy trình khái quát:

1. Consumer định nghĩa request và response cần thiết cho hành vi của mình.
2. Bộ test consumer xác minh client sử dụng giao ước đó đúng cách.
3. Hợp đồng được chia sẻ với provider qua kho artifact hoặc quy trình CI.
4. Provider chạy xác minh trên ứng dụng của mình để kiểm tra khả năng tương thích.
5. Pipeline chặn việc phát hành khi thay đổi phá vỡ hợp đồng của consumer đang được hỗ trợ.

Các công cụ như Pact hỗ trợ tạo và xác minh consumer-driven contract. Với API dùng schema chung, có thể kết hợp kiểm tra OpenAPI hoặc JSON Schema. Dù dùng công cụ nào, hợp đồng nên phản ánh hành vi consumer thật sự cần, tránh khóa chặt những chi tiết nội bộ không phải cam kết công khai.

### Hợp đồng khác kiểm thử tích hợp như thế nào?

Kiểm thử tích hợp xác minh các thành phần hoạt động cùng nhau trong một cấu hình cụ thể. Kiểm thử hợp đồng xác minh hai phía tuân thủ giao ước tại ranh giới giao tiếp. Một bài kiểm thử hợp đồng có thể xác minh provider độc lập dựa trên các tương tác đã ghi nhận, không cần khởi chạy toàn bộ consumer và provider cùng lúc.

Ví dụ:

- Test tích hợp gọi dịch vụ thanh toán trong môi trường kiểm thử và xác minh luồng gửi request, nhận response hoạt động.
- Test hợp đồng xác minh dịch vụ thanh toán vẫn chấp nhận các trường request và trả cấu trúc response mà dịch vụ đặt hàng đã cam kết sử dụng.

Một endpoint trả HTTP 200 chưa chắc đã đáp ứng hợp đồng. Tên trường, kiểu dữ liệu, giá trị có thể có và ngữ nghĩa của response cũng phải đúng.

## 5. Kiểm thử đầu cuối: xác minh luồng nghiệp vụ hoàn chỉnh

Kiểm thử đầu cuối xác minh hệ thống từ một điểm vào gần với người dùng hoặc hệ thống bên ngoài đến kết quả cuối cùng. Với luồng đặt hàng, test có thể mở giao diện, chọn sản phẩm, xác nhận đơn và kiểm tra trang kết quả hoặc trạng thái đơn trong hệ thống.

Một E2E có thể đi qua giao diện, API, dịch vụ nghiệp vụ, cơ sở dữ liệu, hàng đợi và các dịch vụ khác. Vì phạm vi rộng, nó có thể phát hiện lỗi cấu hình, kết nối, phân quyền hoặc phối hợp mà test ở phạm vi nhỏ không nhìn thấy.

Ví dụ luồng cần xác minh:

1. Người dùng đăng nhập bằng tài khoản kiểm thử.
2. Người dùng thêm một sản phẩm còn hàng vào giỏ.
3. Người dùng gửi yêu cầu đặt hàng.
4. Hệ thống tạo đơn và xử lý thanh toán trong môi trường kiểm thử.
5. Người dùng nhìn thấy xác nhận có mã đơn; trạng thái đơn phù hợp với kết quả thanh toán.

E2E thường tốn thời gian hơn, khó cô lập nguyên nhân thất bại hơn và nhạy cảm với dữ liệu, mạng, cấu hình hoặc thời điểm chạy. Vì vậy, hãy giữ số lượng E2E ở mức tập trung vào những hành trình quan trọng, chẳng hạn đăng nhập, đặt hàng hoặc hoàn tiền. Các quy tắc chi tiết và nhiều tổ hợp trường hợp biên nên được kiểm tra ở mức đơn vị hoặc tích hợp phù hợp.

### Giữ E2E ổn định

- Tạo dữ liệu test riêng và có thể lặp lại; không phụ thuộc dữ liệu do người khác tạo.
- Tránh `sleep` cố định. Chờ một điều kiện có giới hạn thời gian rõ ràng.
- Kiểm soát đồng hồ, mã ngẫu nhiên và các dịch vụ bên ngoài khi chúng làm kết quả không ổn định.
- Dọn dữ liệu sau test hoặc dùng namespace riêng cho mỗi lần chạy.
- Xác minh kết quả nghiệp vụ có ý nghĩa thay vì phụ thuộc vào chi tiết bố cục giao diện dễ thay đổi.
- Khi test thất bại, lưu log, request/response và ảnh chụp màn hình cần thiết để tìm nguyên nhân.

Một test chỉ khởi chạy ứng dụng rồi gọi một hàm nội bộ chưa chắc là E2E. Hãy xác định điểm bắt đầu và kết thúc của luồng, cũng như những ranh giới thật mà test đi qua.

## 6. Chọn loại kiểm thử cho từng câu hỏi

Khi bắt đầu viết test, hãy xác định ranh giới cần bảo vệ:

| Nếu bạn cần biết… | Hãy ưu tiên… | Ví dụ |
|---|---|---|
| Một quy tắc nghiệp vụ có xử lý đúng các giá trị và ranh giới không | Đơn vị | Tính phí vận chuyển theo trọng lượng |
| Mã ứng dụng có lưu, đọc hoặc chuyển dữ liệu đúng qua một phụ thuộc không | Tích hợp | Repository lưu đơn vào PostgreSQL |
| Một thay đổi API có làm consumer hiện tại không tương thích không | Hợp đồng | Provider đổi tên trường `paymentId` |
| Người dùng có thể hoàn tất một nhiệm vụ quan trọng qua toàn bộ hệ thống không | Đầu cuối | Đăng nhập và đặt hàng thành công |

Các mức kiểm thử bổ sung cho nhau. Test đơn vị cho phản hồi nhanh và khoanh vùng lỗi tốt. Test tích hợp kiểm tra các ranh giới kỹ thuật quan trọng. Test hợp đồng giảm rủi ro thay đổi giao diện giữa các dịch vụ. E2E xác minh một số luồng nghiệp vụ có giá trị cao.

### Phân bổ test theo chi phí và rủi ro

Một chiến lược phổ biến là có nhiều test đơn vị, một lượng vừa phải test tích hợp và hợp đồng, cùng một tập E2E nhỏ cho các luồng quan trọng. Đây là định hướng để cân bằng phản hồi và chi phí, không phải tỷ lệ bắt buộc cho mọi dự án.

Nếu hệ thống có nhiều dịch vụ độc lập, kiểm thử hợp đồng có thể chiếm vai trò lớn hơn. Nếu rủi ro chính nằm ở truy vấn và giao dịch dữ liệu, cần đầu tư nhiều hơn cho kiểm thử tích hợp cơ sở dữ liệu. Hãy phân bổ theo nơi lỗi có khả năng xảy ra và hậu quả khi lỗi lọt ra môi trường thật.

### Gắn các mức kiểm thử vào TDD

TDD thường bắt đầu ở nơi quy tắc có thể mô tả rõ nhất:

1. Viết một test đơn vị thất bại cho hành vi hoặc trường hợp biên mới (**Red**).
2. Viết mã tối thiểu để test thành công (**Green**).
3. Refactor và chạy lại test để giữ hành vi ổn định (**Refactor**).
4. Khi hành vi phụ thuộc vào cơ sở dữ liệu, message broker hoặc adapter, bổ sung test tích hợp để xác minh ranh giới đó.
5. Khi thay đổi giao tiếp giữa consumer và provider, cập nhật và xác minh hợp đồng ở cả hai phía.
6. Duy trì một số E2E cho các hành trình quan trọng nhằm kiểm tra hệ thống được cấu hình và kết nối đúng.

Không phải mọi thay đổi đều cần cả bốn loại test. Một hàm tính toán thuần có thể chỉ cần test đơn vị. Một thay đổi schema hoặc API có thể cần test tích hợp và hợp đồng. Một luồng nghiệp vụ mới có thể cần thêm một E2E đại diện.

## 7. Những nhầm lẫn thường gặp

**“Test đơn vị chỉ được gọi đúng một hàm.”** Không có quy tắc phổ quát về số hàm hoặc số lớp. Điều quan trọng là phạm vi logic có ranh giới rõ và phụ thuộc được kiểm soát.

**“Test tích hợp luôn phải khởi chạy toàn bộ hệ thống.”** Không. Test tích hợp có thể chỉ xác minh một repository với cơ sở dữ liệu hoặc một adapter với thư viện. Phạm vi nên đủ để kiểm tra ranh giới đang quan tâm.

**“Test hợp đồng chỉ cần kiểm tra HTTP 200.”** Không. Hợp đồng còn bao gồm cấu trúc, kiểu dữ liệu, trường bắt buộc, ý nghĩa dữ liệu và cách biểu diễn lỗi.

**“Có E2E là không cần test đơn vị.”** E2E thường khó chỉ ra chính xác quy tắc nào sai và không kinh tế để bao phủ mọi trường hợp biên. Test ở phạm vi nhỏ giúp tìm lỗi sớm hơn.

**“Test double nào cũng là mock.”** Stub, fake, mock và spy có mục đích khác nhau. Chọn dạng đơn giản nhất đủ để kiểm soát phụ thuộc trong test.

**“Test càng nhiều càng tốt.”** Test trùng lặp, khó bảo trì hoặc kiểm tra chi tiết triển khai có thể làm chậm thay đổi mà không tăng nhiều độ tin cậy. Hãy đặt test tại ranh giới có rủi ro và kiểm tra hành vi có ý nghĩa.

## 8. Quy trình thực hành khi thêm một thay đổi

Trước khi viết test, mô tả hành vi bằng một câu có thể quan sát được, ví dụ: “Khi đơn có ít nhất 10 sản phẩm hợp lệ, hệ thống áp dụng mức giảm 10%.” Sau đó làm theo các bước:

1. Xác định quy tắc và các giá trị biên; chọn test đơn vị cho logic thuần.
2. Liệt kê phụ thuộc mà logic cần gọi. Dùng fake hoặc stub nếu mục tiêu là cô lập quy tắc.
3. Xác định ranh giới kỹ thuật có thể lỗi khi ghép nối; viết test tích hợp cho các ranh giới quan trọng.
4. Nếu thay đổi request, response, message hoặc schema giữa các thành phần độc lập, cập nhật test hợp đồng.
5. Nếu thay đổi ảnh hưởng hành trình người dùng quan trọng, bổ sung hoặc cập nhật một E2E đại diện.
6. Chạy test nhanh trước, rồi chạy các test liên quan đến ranh giới đã thay đổi và toàn bộ bộ kiểm thử theo pipeline của dự án.
7. Khi test thất bại, phân loại nguyên nhân: logic, tích hợp, không tương thích hợp đồng hay môi trường/luồng E2E. Sửa nguyên nhân và chạy lại test có liên quan.

Trong JUnit, dùng tên test thể hiện điều kiện và kết quả mong đợi, dùng `@ParameterizedTest` cho nhiều trường hợp cùng quy tắc và dùng `assertThrows` để xác minh lỗi đầu vào. Giữ test độc lập, có dữ liệu rõ ràng và không phụ thuộc thứ tự chạy.

## 9. Tự kiểm tra trước khi hoàn thành

- Tôi có thể giải thích test đang bảo vệ một quy tắc, một kết nối, một giao ước hay một hành trình hoàn chỉnh không?
- Test có dùng phụ thuộc thật tại ranh giới cần kiểm tra không?
- Những trường hợp ngay trước, tại và sau ranh giới nghiệp vụ đã được xem xét chưa?
- Test double có được chọn đúng mục đích và có làm test phụ thuộc vào chi tiết triển khai không?
- Test có chạy lặp lại được với dữ liệu và môi trường kiểm soát được không?
- Nếu test thất bại, thông tin có đủ để khoanh vùng nguyên nhân không?

Khi phân biệt rõ mục tiêu của từng loại kiểm thử, bạn có thể đặt test gần với rủi ro cần bảo vệ, nhận phản hồi nhanh trong chu trình Red–Green–Refactor và tự tin hơn khi thay đổi mã cũng như giao diện giữa các thành phần.
