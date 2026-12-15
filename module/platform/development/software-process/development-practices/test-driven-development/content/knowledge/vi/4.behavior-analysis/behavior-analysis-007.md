# Thiết kế cách sử dụng API từ góc nhìn người gọi

Khi thiết kế một API trong Test-Driven Development (TDD), hãy bắt đầu bằng cách viết ra cách một thành phần khác sẽ sử dụng nó. Người gọi cần truyền dữ liệu gì, gọi hành động nào, nhận kết quả ra sao và xử lý lỗi thế nào? Một test mô tả luồng sử dụng đó giúp nhóm nhìn thấy giao diện công khai trước khi quyết định cấu trúc lớp, thuật toán hay cách lưu trữ bên trong.

API tốt giúp người gọi diễn đạt ý định bằng ít bước, tên gọi dễ hiểu và hợp đồng có thể dự đoán. Người gọi không cần biết các chi tiết nội bộ như truy vấn cơ sở dữ liệu, cách chọn chiến lược hoặc thứ tự các hàm private. Khi test chỉ tương tác qua API công khai, nó vừa kiểm tra hành vi vừa trở thành ví dụ sử dụng có thể chạy được.

Trong thực hành TDD, cách tiếp cận này nối trực tiếp việc mô tả hành vi với thiết kế: viết ví dụ từ phía người sử dụng, xem những điểm khó hiểu hoặc khó chuẩn bị, rồi điều chỉnh API cho đến khi luồng sử dụng rõ ràng và test có thể xác nhận hợp đồng.

## 1. Bắt đầu từ công việc của người gọi

Trước khi đặt tên lớp hoặc chọn pattern, hãy xác định ai sẽ gọi API và họ đang cố hoàn thành công việc gì. Người gọi có thể là một controller, một use case khác, một thư viện bên ngoài hoặc một thành phần trong cùng module. Mỗi đối tượng có kiến thức và nhu cầu khác nhau.

Ví dụ, một use case cần tạo đơn hàng từ giỏ hàng. Từ góc nhìn người gọi, câu chuyện có thể được viết như sau:

> Khi giỏ hàng hợp lệ và thanh toán được chấp nhận, tôi muốn gửi yêu cầu tạo đơn hàng và nhận biên nhận gồm mã đơn, mã giao dịch và tổng tiền để hiển thị cho khách hàng.

Từ mô tả đó, hãy trả lời các câu hỏi:

- Người gọi đã có những thông tin nào? Ví dụ: mã giỏ hàng, mã khách hàng và mã yêu cầu dùng để nhận diện lần gửi.
- Người gọi cần thực hiện hành động nào? Ví dụ: đặt hàng, thay vì tự tải giỏ, tính tiền, gọi thanh toán rồi ghi đơn.
- Kết quả nào cần thiết để tiếp tục công việc? Ví dụ: mã đơn, tổng tiền và tham chiếu thanh toán.
- Những tình huống nào người gọi cần xử lý? Ví dụ: giỏ hàng không tồn tại, dữ liệu không hợp lệ hoặc thanh toán bị từ chối.
- Người gọi có thể thử lại khi mạng gián đoạn hay không? Nếu có, hợp đồng cần quy định cách nhận diện yêu cầu lặp.

Các câu trả lời này xác định phạm vi API. Chúng cũng giúp tránh đưa những chi tiết chỉ có ý nghĩa với phần triển khai vào giao diện mà người gọi phải học.

## 2. Viết ví dụ sử dụng trước khi thiết kế chữ ký phương thức

Hãy phác thảo cách gọi mong muốn ngay trong một test. Ví dụ dưới đây minh họa API của dịch vụ đặt hàng:

```java
@Test
void placesAnOrderAndReturnsAReceipt() {
    CartReader carts = cartId ->
        new Cart(cartId, "customer-8", 125_000L);
    PaymentGateway payments = (customerId, amount, requestKey) ->
        new PaymentReceipt("payment-91");

    OrderService orders = new OrderService(carts, payments);

    OrderReceipt receipt = orders.placeOrder(
        new PlaceOrderRequest("cart-17", "customer-8", "request-2026-04")
    );

    assertEquals("payment-91", receipt.paymentReference());
    assertEquals(125_000L, receipt.totalVnd());
}
```

Đoạn test là bản phác thảo từ phía người gọi. Nó gợi ý một phương thức `placeOrder`, một kiểu yêu cầu có tên rõ và một kiểu kết quả mang dữ liệu cần dùng. Người gọi không phải tự gọi `CartReader` hoặc `PaymentGateway`; các phụ thuộc đó thuộc trách nhiệm của `OrderService`.

Các kiểu cộng tác trong ví dụ có thể được khai báo bằng những hợp đồng nhỏ:

```java
interface CartReader {
    Cart findById(String cartId);
}

interface PaymentGateway {
    PaymentReceipt charge(String customerId, long amountVnd, String requestKey);
}

record Cart(String id, String customerId, long totalVnd) {}
record PaymentReceipt(String reference) {}
```

`OrderService` nhận hai hợp đồng này qua constructor và công khai phương thức `placeOrder(PlaceOrderRequest)`. Phần cài đặt cụ thể của dịch vụ được lược bỏ để tập trung vào cách caller sử dụng API; test thay thế các phụ thuộc bằng lambda có kết quả xác định.

Ở bước đầu, các kiểu và phương thức trên có thể chưa tồn tại nên test chưa biên dịch. Hãy tạo những khai báo tối thiểu để test có thể chạy, rồi tiếp tục vòng Red–Green–Refactor. Lỗi biên dịch ban đầu giúp phát hiện phần giao diện chưa được tạo, nhưng bằng chứng Red có ý nghĩa là assertion hoặc kỳ vọng hành vi thất bại sau khi test đã chạy được.

Ví dụ dùng lambda cho hai phụ thuộc để minh họa rằng chúng có thể được thay thế trong test. Trong ứng dụng thật, các adapter thường được cấu hình bằng dependency injection. Điều quan trọng đối với người gọi `OrderService` là chỉ cần biết phương thức công khai và hợp đồng của nó.

## 3. Chọn tên và chữ ký thể hiện ý định

Tên API là một phần của tài liệu. Người gọi thường tìm hiểu một thành phần bằng cách đọc tên lớp, tên phương thức, tham số và kiểu trả về trước khi mở phần triển khai.

### Đặt tên theo hành động và khái niệm nghiệp vụ

Tên phương thức nên mô tả việc người gọi muốn thực hiện:

| Tên khó hiểu hoặc quá chung | Tên thể hiện ý định | Vì sao rõ hơn |
|---|---|---|
| `process(data)` | `placeOrder(request)` | Nêu hành động và đối tượng nghiệp vụ. |
| `handle(id)` | `cancelOrder(orderId)` | Cho biết thao tác và đối tượng bị tác động. |
| `getValue()` | `totalVnd()` | Diễn tả chính xác giá trị trả về. |
| `doPayment(...)` | `charge(customerId, amount, requestKey)` | Làm rõ giao dịch được thực hiện với thông tin nào. |
| `check(...)` | `isEligibleForFreeShipping(...)` | Cho biết điều kiện đang được kiểm tra. |

Ưu tiên từ vựng nhất quán với nghiệp vụ và phần còn lại của hệ thống. Nếu một khái niệm được gọi là `Order` trong toàn bộ module, không nên tùy tiện đổi sang `Purchase`, `Transaction` hoặc `Record` khi không có khác biệt về ý nghĩa.

### Giữ số lượng tham số vừa đủ

Phương thức có nhiều tham số cùng kiểu dễ bị truyền nhầm thứ tự:

```java
orderService.placeOrder(cartId, customerId, requestKey, currency, addressId);
```

Khi nhóm dữ liệu có quan hệ và cùng tạo thành một yêu cầu, có thể gom chúng vào một kiểu có tên:

```java
PlaceOrderRequest request = new PlaceOrderRequest(
    cartId,
    customerId,
    requestKey
);

orderService.placeOrder(request);
```

Một request object phù hợp khi các trường cùng mô tả một lần thực hiện hành động, cần được xác thực như một đơn vị hoặc có khả năng mở rộng. Với một phép tính đơn giản chỉ có một hoặc hai tham số rõ nghĩa, phương thức trực tiếp thường dễ dùng hơn. Không tạo request class chỉ để tránh một tham số mà không mang lại giá trị cho người gọi.

### Dùng kiểu dữ liệu thể hiện khái niệm

Các giá trị như `customerId`, `orderId` và `requestKey` đều có thể là `String`, nhưng không có cùng ý nghĩa. Với API lớn hoặc rủi ro truyền nhầm cao, kiểu riêng giúp trình biên dịch phát hiện lỗi:

```java
record CustomerId(String value) {}
record OrderId(String value) {}
record RequestKey(String value) {}
```

Không cần tạo kiểu bọc cho mọi chuỗi và số. Hãy cân nhắc khi một giá trị có quy tắc xác thực, đơn vị đo hoặc vòng đời riêng. Ví dụ `Money` có thể mang số tiền cùng loại tiền tệ, giúp tránh nhầm giữa đồng Việt Nam và đô la Mỹ.

## 4. Thiết kế kiểu đầu vào có hợp đồng rõ ràng

Người gọi cần biết dữ liệu nào bắt buộc, dữ liệu nào tùy chọn và điều gì xảy ra khi đầu vào sai. Không nên buộc người gọi suy ra quy tắc từ lỗi phát sinh sâu bên trong.

Với request object, có thể dùng record để biểu diễn dữ liệu bất biến:

```java
public record PlaceOrderRequest(
    String cartId,
    String customerId,
    String requestKey
) {
    public PlaceOrderRequest {
        if (cartId == null || cartId.isBlank()) {
            throw new IllegalArgumentException("cartId is required");
        }
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }
        if (requestKey == null || requestKey.isBlank()) {
            throw new IllegalArgumentException("requestKey is required");
        }
    }
}
```

Người gọi biết ngay ba trường là bắt buộc. Việc kiểm tra ở biên giúp dữ liệu không hợp lệ bị từ chối sớm và tránh để một lỗi null xuất hiện ở thành phần không liên quan.

Với mỗi trường, hãy quy định rõ:

- **Bắt buộc hay tùy chọn:** nếu tùy chọn, giá trị vắng mặt được biểu diễn như thế nào?
- **Đơn vị và định dạng:** số tiền tính bằng đồng hay đơn vị nhỏ nhất? Thời gian dùng UTC hay múi giờ địa phương?
- **Miền giá trị:** số lượng phải dương, mã có giới hạn độ dài hay trạng thái chỉ nhận một tập giá trị?
- **Quyền sở hữu:** API giữ bản sao dữ liệu hay giữ tham chiếu tới collection mà người gọi có thể tiếp tục sửa?

Tránh dùng `null` với nhiều ý nghĩa như “không biết”, “không áp dụng” và “đặt lại giá trị”. Nếu cần phân biệt các trường hợp, hãy dùng kiểu biểu diễn tường minh như `Optional` ở vị trí phù hợp, enum hoặc các kiểu request riêng. `Optional` thường hữu ích cho giá trị trả về có thể vắng mặt; không nên mặc định dùng nó cho mọi field hoặc tham số.

## 5. Trả về kết quả giúp người gọi tiếp tục công việc

Kiểu trả về nên chứa thông tin mà người gọi cần, đồng thời tránh làm lộ trạng thái nội bộ. Nếu một hành động thành công tạo ra dữ liệu cần dùng tiếp, hãy trả về một kiểu kết quả có tên:

```java
public record OrderReceipt(
    String orderId,
    String paymentReference,
    long totalVnd
) {}
```

Người gọi có thể sử dụng biên nhận mà không phải truy vấn lại nhiều lần hoặc tự ghép dữ liệu từ các phụ thuộc. Kiểu trả về cũng là nơi ghi rõ đơn vị, định danh và ý nghĩa của từng giá trị.

Tránh các kiểu trả về mơ hồ:

- `void` khi người gọi thực sự cần biết mã định danh hoặc kết quả tạo ra.
- `boolean` khi có nhiều trạng thái thành công khác nhau cần phân biệt.
- `Object` hoặc `Map<String, Object>` khi có thể định nghĩa một kiểu kết quả ổn định.
- `null` để biểu diễn nhiều loại thất bại khác nhau.

`boolean` vẫn phù hợp cho câu hỏi có/không đơn giản như `isAvailable()`. Với một hành động có nhiều kết quả nghiệp vụ, hãy dùng enum, sealed interface hoặc một result type để người gọi xử lý từng trường hợp rõ ràng.

Ví dụ, nếu yêu cầu giữ chỗ có thể thành công hoặc hết hàng, kết quả có thể được biểu diễn bằng các kiểu riêng:

```java
public sealed interface ReservationResult
    permits ReservationConfirmed, StockUnavailable {}

public record ReservationConfirmed(String reservationId)
    implements ReservationResult {}

public record StockUnavailable(String sku, int requestedQuantity)
    implements ReservationResult {}
```

Người gọi có thể xử lý hai kết quả nghiệp vụ dự kiến mà không phải diễn giải một giá trị `false` không rõ nguyên nhân. Trong dự án dùng Java version chưa hỗ trợ sealed interface, có thể dùng enum kèm dữ liệu hoặc các lớp kết quả thông thường.

## 6. Quy định cách báo lỗi và kết quả không thành công

Một API cần phân biệt lỗi đầu vào, kết quả nghiệp vụ dự kiến và sự cố kỹ thuật. Nếu mọi tình huống đều trả về `null`, `false` hoặc một chuỗi thông báo, người gọi sẽ khó quyết định cách phản hồi.

| Tình huống | Cách biểu diễn thường phù hợp | Điều người gọi cần biết |
|---|---|---|
| Đầu vào vi phạm hợp đồng | Ngoại lệ như `IllegalArgumentException` hoặc lỗi xác thực có cấu trúc | Trường nào sai và cách sửa. |
| Không tìm thấy tài nguyên | `Optional`, kết quả `NotFound` hoặc ngoại lệ miền tùy hợp đồng | Tài nguyên có thể vắng mặt như một kết quả bình thường hay không. |
| Quy tắc nghiệp vụ từ chối thao tác | Result type hoặc ngoại lệ miền đã được công bố | Có thể hiển thị thông báo, yêu cầu người dùng chọn hành động khác hay không. |
| Dịch vụ ngoài timeout hoặc không khả dụng | Ngoại lệ hạ tầng hoặc kết quả lỗi có phân loại | Có thể thử lại hay cần báo lỗi tạm thời. |

Không có một cách biểu diễn phù hợp cho mọi API. Chọn theo bản chất của tình huống và cách người gọi phải xử lý nó. Một truy vấn tìm người dùng có thể trả `Optional<User>` vì không tìm thấy là kết quả bình thường. Một lệnh thanh toán bị từ chối có thể cần một kết quả miền `PaymentDeclined` để người gọi hiển thị lý do. Lỗi kết nối cơ sở dữ liệu thường không nên bị biến thành “không tìm thấy”.

Nếu dùng ngoại lệ, hãy công bố loại ngoại lệ có thể xuất hiện và ý nghĩa của nó. Tránh bắt mọi ngoại lệ rồi trả `null`, vì điều đó làm mất thông tin cần thiết để xử lý và điều tra sự cố. Thông điệp dành cho người dùng cuối nên được tách khỏi thông điệp kỹ thuật; không buộc giao diện phải phân tích chuỗi exception để xác định hành động.

## 7. Làm rõ tác động phụ và khả năng thử lại

Tên phương thức và kiểu trả về chưa mô tả hết hợp đồng. Người gọi còn cần biết API có thay đổi trạng thái, ghi dữ liệu, gửi thông báo hoặc gọi dịch vụ bên ngoài hay không.

Với API có tác động phụ, hãy xác định:

- Tác động nào xảy ra khi gọi thành công?
- Nếu một bước giữa chừng thất bại, trạng thái nào đã được ghi nhận?
- Gọi lại cùng một yêu cầu có tạo thêm đơn hàng hoặc giao dịch hay không?
- Có giới hạn thời gian chờ hoặc cơ chế hủy không?
- Người gọi có thể phân biệt “đã xử lý” với “không biết kết quả vì kết nối bị ngắt” không?

Trong ví dụ đặt hàng, `requestKey` giúp nhận diện cùng một ý định khi người gọi phải thử lại sau timeout. API cần quy định cùng một khóa và cùng nội dung yêu cầu sẽ trả lại kết quả trước đó hoặc một kết quả tương đương, thay vì tạo giao dịch mới. Đây là hợp đồng idempotency; chỉ thêm một tham số tên `requestKey` là chưa đủ nếu hành vi lưu và kiểm tra khóa chưa được xác định.

Không phải mọi phương thức đều cần idempotency key. Nó có ý nghĩa với thao tác có tác động phụ mà người gọi có thể gửi lặp do retry, chẳng hạn tạo đơn hoặc thanh toán. Một phép tính thuần như `calculateTotal(items)` thường có thể gọi lại mà không tạo trạng thái mới.

Với API bất đồng bộ, cần làm rõ cách nhận kết quả và lỗi. Ví dụ một phương thức trả `CompletionStage<OrderReceipt>` cho biết kết quả đến sau; tài liệu phải giải thích cách xử lý lỗi, timeout và hủy. Không nên trả một kiểu bất đồng bộ chỉ vì muốn “hiện đại” nếu người gọi không có nhu cầu xử lý đồng thời.

## 8. Giữ API dễ khám phá và dễ dùng đúng

API dễ dùng thường giúp người gọi chọn được cách sử dụng hợp lệ mà không phải đọc toàn bộ mã nguồn. Một số nguyên tắc hữu ích:

- **Tên cụ thể:** chọn `placeOrder` thay cho `execute` hoặc `process`.
- **Kiểu dữ liệu rõ:** dùng `Duration` cho khoảng thời gian, `Instant` cho thời điểm tuyệt đối và kiểu tiền tệ có đơn vị xác định.
- **Giá trị mặc định có chủ đích:** nếu có mặc định, công bố rõ nó là gì và có thể thay đổi theo môi trường hay không.
- **Ít trạng thái ẩn:** tránh yêu cầu người gọi gọi `initialize()`, `setMode()` và `setContext()` theo một thứ tự khó nhớ nếu có thể tạo đối tượng ở trạng thái hợp lệ ngay từ đầu.
- **Bất biến khi phù hợp:** request và kết quả thường nên bất biến để người gọi không vô tình thay đổi dữ liệu trong khi xử lý.
- **Thông báo lỗi có cấu trúc:** cung cấp mã lỗi hoặc kiểu lỗi ổn định để caller xử lý mà không phải so khớp chuỗi tự do.
- **Ví dụ có thể chạy:** cung cấp test hoặc snippet cho luồng phổ biến và các tình huống quan trọng.

API cũng cần tránh cho phép những trạng thái không hợp lệ. Ví dụ, một request thanh toán có thể yêu cầu số tiền dương và loại tiền tệ hợp lệ ngay khi được tạo. Nếu đối tượng có thể tồn tại ở trạng thái thiếu dữ liệu rồi chỉ lỗi khi gọi một phương thức sâu hơn, người gọi phải gánh thêm nhiều quy tắc.

## 9. Test API qua góc nhìn người gọi

Test thiết kế API nên sử dụng đúng các phương thức và kiểu công khai mà người gọi thực tế có thể truy cập. Không gọi private method, không sửa field nội bộ và không dựa vào thứ tự gọi hàm bên trong nếu đó không phải hợp đồng.

Với API đặt hàng ở trên, các hành vi quan trọng có thể được mô tả bằng những test riêng:

```java
@Test
void rejectsARequestWithoutCartId() {
    assertThrows(
        IllegalArgumentException.class,
        () -> new PlaceOrderRequest(" ", "customer-8", "request-2026-04")
    );
}

@Test
void returnsTheReceiptNeededByTheCaller() {
    CartReader carts = cartId ->
        new Cart(cartId, "customer-8", 125_000L);
    PaymentGateway payments = (customerId, amount, requestKey) ->
        new PaymentReceipt("payment-91");
    OrderService orders = new OrderService(carts, payments);

    OrderReceipt receipt = orders.placeOrder(
        new PlaceOrderRequest("cart-17", "customer-8", "request-2026-04")
    );

    assertEquals("payment-91", receipt.paymentReference());
    assertEquals(125_000L, receipt.totalVnd());
}
```

Hai test kiểm tra hai khía cạnh của hợp đồng: request không hợp lệ bị từ chối ngay và luồng thành công trả về đủ dữ liệu người gọi cần. Trong bộ test đầy đủ, cần bổ sung hành vi giỏ hàng không tồn tại, thanh toán bị từ chối và yêu cầu lặp theo chính sách idempotency đã công bố.

Test double giúp kiểm soát phụ thuộc để test API chạy nhanh và lặp lại được. Một `CartReader` giả có thể trả về giỏ hàng cố định; `PaymentGateway` giả có thể trả thành công hoặc mô phỏng thanh toán bị từ chối. Test kiểm tra hành vi của `OrderService` qua kết quả công khai. Kiểm thử tích hợp riêng xác nhận adapter thực sự kết nối đúng với cơ sở dữ liệu và cổng thanh toán.

## 10. Tránh thiết kế API theo chi tiết triển khai

Một API trở nên khó dùng khi người gọi phải hiểu quá nhiều về cách thành phần được cài đặt. Các dấu hiệu thường gặp gồm:

- Người gọi phải truy vấn repository trước rồi truyền một entity nội bộ vào dịch vụ, dù họ chỉ có mã định danh và ý định nghiệp vụ.
- Người gọi phải tự gọi nhiều phương thức theo một thứ tự ngầm định để hoàn thành một thao tác.
- API trả về đối tượng persistence hoặc collection có thể sửa trực tiếp trạng thái bên trong.
- Test phải mock các phương thức private hoặc kiểm tra quá nhiều lời gọi nội bộ mới xác nhận được hành vi.
- Một thay đổi thuật toán làm hỏng test của người gọi dù kết quả và hợp đồng công khai không đổi.

Khi gặp các dấu hiệu này, hãy viết lại ví dụ sử dụng từ góc nhìn caller. Có thể API đang phơi bày chi tiết hạ tầng, có quá nhiều trách nhiệm hoặc chưa định nghĩa rõ ranh giới giữa các thành phần. Tuy vậy, đừng tạo thêm lớp trừu tượng chỉ để làm test ngắn hơn. Một API nhỏ, rõ nghĩa và phù hợp với ngữ cảnh thường tốt hơn một hệ thống facade, factory và builder phức tạp.

## 11. Refactor API có kiểm soát

Sau khi test mô tả hành vi công khai chuyển xanh, có thể cải thiện tên, kiểu dữ liệu và cấu trúc. Mỗi thay đổi nên giữ nguyên hợp đồng mà người gọi đang dựa vào.

Ví dụ, nếu API cũ nhận ba chuỗi, ta có thể chuyển sang request object:

```java
// Cách gọi cũ
OrderReceipt receipt = orders.placeOrder(cartId, customerId, requestKey);

// Cách gọi mới
OrderReceipt receipt = orders.placeOrder(
    new PlaceOrderRequest(cartId, customerId, requestKey)
);
```

Nếu API được dùng bên ngoài module hoặc bởi nhiều nhóm, đây là thay đổi tương thích cần được quản lý. Có thể cung cấp overload chuyển tiếp, đánh dấu phương thức cũ deprecated và ghi rõ thời điểm loại bỏ. Với API nội bộ chưa có người dùng khác, cập nhật caller và test trong cùng một thay đổi thường đơn giản hơn.

Không để test chỉ xác nhận một kiểu triển khai cụ thể. Khi API được thiết kế tốt, nhóm có thể thay đổi thuật toán, cơ sở dữ liệu hoặc adapter mà test hợp đồng của caller vẫn giữ nguyên. Nếu một thay đổi nội bộ không đổi hành vi lại làm nhiều test hỏng, hãy xem xét test có đang phụ thuộc quá sâu vào chi tiết triển khai hay không.

## 12. Quy trình thực hành khi thiết kế API bằng TDD

Khi bắt đầu một chức năng mới, có thể áp dụng quy trình sau:

1. **Xác định người gọi và công việc:** mô tả điều họ muốn hoàn thành bằng ngôn ngữ nghiệp vụ.
2. **Viết ví dụ sử dụng:** phác thảo một test gọi API như một caller thật, với dữ liệu đầu vào và kết quả cần dùng tiếp.
3. **Đọc lại chữ ký:** kiểm tra tên, số lượng tham số, kiểu dữ liệu, đơn vị và ý nghĩa của kiểu trả về.
4. **Xác định lỗi và tác động phụ:** liệt kê đầu vào không hợp lệ, kết quả nghiệp vụ có thể xảy ra, ngoại lệ kỹ thuật, side effect và chính sách retry.
5. **Tạo API tối thiểu:** thêm các kiểu và phương thức đủ để test biên dịch, sau đó xác nhận test thất bại đúng hành vi.
6. **Cài đặt hành vi:** viết mã vừa đủ để test chuyển xanh; dùng test double để cô lập phụ thuộc khi cần.
7. **Refactor từ cả hai phía:** cải thiện mã sản phẩm và test sao cho hợp đồng công khai rõ ràng, dễ đọc và không phụ thuộc chi tiết nội bộ.
8. **Bổ sung ví dụ quan trọng:** kiểm tra lỗi, ranh giới, retry và các kết quả khác mà caller phải xử lý.

Một API được thiết kế từ góc nhìn người gọi giúp yêu cầu trở nên cụ thể trước khi mã sản phẩm hình thành. Test thể hiện cách dùng mong muốn, buộc nhóm làm rõ đầu vào, kết quả và lỗi, đồng thời cung cấp ví dụ sống cho người phát triển tiếp theo. Khi hợp đồng công khai ổn định và test không phụ thuộc vào nội bộ, nhóm có thể cải thiện thiết kế bên trong với phản hồi nhanh và thay đổi an toàn hơn.
