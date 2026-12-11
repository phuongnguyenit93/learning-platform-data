# Chọn tham số và giá trị trả về vừa đủ cho thao tác

## Mục tiêu

Một API là hợp đồng giữa thành phần cung cấp khả năng và thành phần sử dụng khả năng đó. Chữ ký của thao tác — tên, tham số, kiểu dữ liệu trả về và cách biểu diễn lỗi — quyết định bên gọi cần biết những gì để cộng tác. Nếu API yêu cầu quá nhiều dữ liệu, để lộ mô hình nội bộ hoặc trả về một cấu trúc rộng hơn nhu cầu, bên gọi sẽ bị ràng buộc vào chi tiết không cần thiết. Nếu API cung cấp quá ít thông tin, bên gọi phải đoán, gọi nhiều lần hoặc tự tái tạo quy tắc của bên cung cấp.

Nguyên tắc **chọn tham số và giá trị trả về vừa đủ cho thao tác** giúp tạo hợp đồng nhỏ, rõ nghĩa và ổn định. “Vừa đủ” có nghĩa là cung cấp mọi thông tin cần thiết để thực hiện thao tác và mọi kết quả mà bên gọi cần để quyết định bước tiếp theo, đồng thời giới hạn dữ liệu và chi tiết được chia sẻ.

Trong thiết kế liên kết lỏng, hợp đồng tốt giảm tác động dây chuyền khi một thành phần thay đổi cách triển khai. Bài học này giải thích cách xác định đầu vào cần thiết, chọn kiểu dữ liệu có ý nghĩa, thiết kế kết quả và lỗi, tránh trả lộ cấu trúc nội bộ, và kiểm tra hợp đồng trước khi công bố.

Sau bài học, bạn có thể:

- Xác định dữ liệu tối thiểu nhưng đầy đủ cho một thao tác.
- Chọn giữa tham số riêng lẻ, kiểu giá trị và đối tượng yêu cầu.
- Thiết kế giá trị trả về thể hiện đúng kết quả mà bên gọi cần.
- Tránh tham số mơ hồ, DTO quá rộng và giá trị trả về làm lộ mô hình nội bộ.
- Đánh giá khả năng tương thích và kiểm thử hợp đồng API.

## 1. Bắt đầu từ mục đích của thao tác

Trước khi chọn chữ ký, hãy mô tả thao tác bằng một câu: thành phần này cần làm gì, trong điều kiện nào, và bên gọi cần biết điều gì sau khi thao tác hoàn tất?

Ví dụ, một dịch vụ vận chuyển cần tính phí giao hàng. Nếu chỉ nhìn vào đối tượng có sẵn trong ứng dụng, ta có thể thiết kế:

~~~java
ShippingQuote quote(Order order);
~~~

Nhưng dịch vụ vận chuyển có thể chỉ cần địa chỉ nhận hàng, khối lượng kiện hàng và cấp dịch vụ giao. Truyền toàn bộ `Order` khiến bên vận chuyển phụ thuộc vào một mô hình lớn chứa khách hàng, thanh toán, khuyến mãi, trạng thái và các chi tiết khác không liên quan.

Có thể xác định hợp đồng theo nhu cầu thực tế:

~~~java
ShippingQuote quote(
    Address destination,
    ParcelDimensions dimensions,
    Weight weight,
    DeliverySpeed speed
);
~~~

Hoặc gom các dữ liệu luôn đi cùng nhau thành một yêu cầu có ý nghĩa:

~~~java
record ShippingRequest(
    Address destination,
    ParcelDimensions dimensions,
    Weight weight,
    DeliverySpeed speed
) {}

ShippingQuote quote(ShippingRequest request);
~~~

Cả hai chữ ký đều có thể hợp lý. Lựa chọn phụ thuộc vào số lượng trường, quan hệ giữa chúng, khả năng tái sử dụng và cách hợp đồng sẽ phát triển. Điều quan trọng là dịch vụ vận chuyển nhận đủ thông tin để tính phí mà không phải hiểu toàn bộ đơn hàng.

Hãy phân biệt:

- **Dữ liệu cần cho quyết định:** thông tin thực sự ảnh hưởng đến kết quả của thao tác.
- **Dữ liệu tiện lấy:** trường có sẵn trong một đối tượng lớn nhưng không cần cho thao tác.
- **Dữ liệu nội bộ:** thông tin mà bên gọi không nên phụ thuộc vì đó là chi tiết lưu trữ hoặc triển khai.
- **Ngữ cảnh không thể suy ra an toàn:** thông tin như tiền tệ, múi giờ hoặc danh tính chủ thể cần được truyền tường minh nếu nó ảnh hưởng đến kết quả.

Một API nên nhận dữ liệu cần thiết cho trách nhiệm của nó, không nhận cả đối tượng chỉ vì đối tượng đó đã có sẵn ở nơi gọi.

## 2. Chọn kiểu tham số thể hiện đúng ý nghĩa

Tham số là một phần của hợp đồng. Tên và kiểu của nó cần giúp người gọi truyền đúng giá trị và hiểu ý nghĩa của giá trị đó.

### 2.1. Dùng kiểu miền nghiệp vụ thay cho các giá trị nguyên thủy mơ hồ

Chữ ký sau khó hiểu nếu chỉ nhìn vào tên kiểu:

~~~java
Money calculateTax(
    long amount,
    String country,
    int category
);
~~~

Người gọi phải nhớ `amount` tính bằng đơn vị nào, `country` dùng mã ISO hay tên đầy đủ, và `category` có những giá trị hợp lệ nào. Các giá trị nguyên thủy có cùng kiểu cũng dễ bị truyền nhầm vị trí.

Có thể biểu đạt ý nghĩa rõ hơn:

~~~java
TaxAmount calculateTax(
    Money taxableAmount,
    CountryCode country,
    TaxCategory category
);
~~~

Các kiểu như `Money`, `CountryCode` và `TaxCategory` làm rõ đơn vị, miền giá trị và quy tắc hợp lệ. Chúng có thể kiểm tra dữ liệu ngay khi được tạo, giúp lỗi xuất hiện gần nguồn đầu vào.

Không cần tạo kiểu mới cho mọi chuỗi hoặc số. Hãy tạo value object khi kiểu đó có ý nghĩa nghiệp vụ riêng, có quy tắc xác thực, đơn vị hoặc cách so sánh riêng. Nếu một giá trị chỉ được dùng một lần và không gây mơ hồ, kiểu nguyên thủy có thể đủ rõ.

### 2.2. Dùng tham số có tên và tránh boolean không rõ nghĩa

Một thao tác như:

~~~java
invoiceService.generate(order, true, false);
~~~

không cho người đọc biết hai giá trị boolean có nghĩa gì. Người gọi phải tra tài liệu hoặc mã nguồn để hiểu các cờ. Khi thêm tùy chọn, chữ ký có thể trở nên khó đọc và có nhiều tổ hợp không hợp lệ.

Có thể thay bằng enum hoặc kiểu tùy chọn có tên:

~~~java
invoiceService.generate(
    order,
    InvoiceDelivery.EMAIL,
    InvoiceFormat.PDF
);
~~~

Nếu các tùy chọn có quy tắc kết hợp phức tạp, dùng một đối tượng cấu hình hoặc yêu cầu có tên trường:

~~~java
record InvoiceOptions(
    InvoiceDelivery delivery,
    InvoiceFormat format
) {}

invoiceService.generate(order, options);
~~~

Enum hoặc options object chỉ nên chứa những lựa chọn thực sự thuộc quyền quyết định của bên gọi. Không nên biến nó thành một tập cờ để bên gọi điều khiển thuật toán nội bộ của thành phần cung cấp.

### 2.3. Giới hạn số lượng tham số bằng cách nhóm đúng khái niệm

Một phương thức có nhiều tham số rời rạc dễ gây nhầm lẫn:

~~~java
Reservation reserve(
    String warehouseId,
    String sku,
    int quantity,
    String unit,
    String destinationCode,
    boolean priority
);
~~~

Nếu một số giá trị tạo thành khái niệm có ý nghĩa, hãy nhóm chúng:

~~~java
record StockItem(ProductId productId, Quantity quantity) {}

record ReservationRequest(
    WarehouseId warehouse,
    List<StockItem> items,
    Destination destination,
    ReservationPriority priority
) {}

ReservationResult reserve(ReservationRequest request);
~~~

Đối tượng yêu cầu giúp tên trường rõ ràng, dễ xác thực và dễ mở rộng. Nó cũng làm cho chữ ký ít thay đổi khi thêm một trường tùy chọn có liên quan.

Tuy nhiên, đừng tạo một lớp bao chỉ để giảm số tham số. Nếu các giá trị không có quan hệ khái niệm, việc gom chúng vào một DTO chung có thể che giấu sự thiếu gắn kết. Hãy nhóm các trường cùng mô tả một yêu cầu, một giá trị hoặc một ngữ cảnh cụ thể.

## 3. Tham số vừa đủ không có nghĩa là ít nhất có thể

Một hợp đồng quá nhỏ có thể khiến bên cung cấp phải đoán hoặc truy vấn thêm thông tin. Ví dụ:

~~~java
ShippingQuote quote(ProductId productId);
~~~

Nếu phí giao hàng còn phụ thuộc địa chỉ, số lượng, kích thước kiện và tốc độ giao, chỉ truyền mã sản phẩm không đủ để tính kết quả chính xác. Dịch vụ có thể phải tự truy vấn đơn hàng, tìm hồ sơ khách hàng hoặc dùng mặc định ẩn. Những phụ thuộc ẩn này làm hành vi khó kiểm soát.

Ngược lại, truyền toàn bộ đối tượng đơn hàng có thể chia sẻ quá nhiều dữ liệu. Mục tiêu là **đủ cho hợp đồng, tối thiểu về phạm vi**.

Có thể đánh giá từng tham số bằng các câu hỏi:

1. Thao tác có thực sự cần giá trị này để thực hiện hoặc kiểm tra quy tắc không?
2. Bên gọi có quyền quyết định giá trị này không, hay nó thuộc sở hữu của thành phần khác?
3. Kiểu dữ liệu có diễn đạt rõ đơn vị, miền giá trị và ý nghĩa không?
4. Giá trị có thể được suy ra một cách ổn định từ tham số khác không?
5. Nếu bỏ tham số, bên cung cấp có phải tạo phụ thuộc ẩn hoặc dùng mặc định khó đoán không?
6. Nếu thêm tham số, nó có làm hợp đồng gắn chặt với mô hình nội bộ của bên gọi không?

Không nên bỏ `currency` chỉ vì hiện tại hệ thống chỉ dùng một loại tiền. Nếu thao tác có ý nghĩa về tiền tệ và có thể phục vụ nhiều thị trường, tiền tệ là một phần của ngữ nghĩa. Ngược lại, không nên truyền `customerDisplayName` vào thao tác tính thuế nếu tên hiển thị không ảnh hưởng đến quy tắc thuế.

## 4. Thiết kế giá trị trả về theo quyết định của bên gọi

Giá trị trả về cần giúp bên gọi biết điều gì đã xảy ra và chọn bước tiếp theo. Nó nên thể hiện kết quả công khai của thao tác, không để lộ cấu trúc nội bộ.

Ví dụ, thao tác giữ hàng có thể chỉ trả về boolean:

~~~java
boolean reserve(ReservationRequest request);
~~~

Giá trị `false` không cho biết giữ hàng thất bại vì thiếu tồn kho, kho không khả dụng hay yêu cầu không hợp lệ. Nếu bên gọi cần phân biệt các trường hợp để phản hồi người dùng hoặc quyết định thử lại, boolean không đủ thông tin.

Có thể trả một kiểu kết quả có ý nghĩa:

~~~java
enum ReservationStatus {
    RESERVED,
    INSUFFICIENT_STOCK,
    WAREHOUSE_UNAVAILABLE
}

record ReservationResult(
    ReservationStatus status,
    ReservationId reservationId
) {
    boolean accepted() {
        return status == ReservationStatus.RESERVED;
    }
}
~~~

Bên gọi có thể xử lý theo trạng thái. Kiểu kết quả công bố những khác biệt có ý nghĩa đối với hợp đồng, nhưng không phơi bày mã lỗi nội bộ hoặc cấu trúc phản hồi của hệ thống kho.

Không phải thao tác nào cũng cần đối tượng kết quả. Nếu bên gọi chỉ cần biết thao tác thành công và lỗi được biểu diễn bằng exception theo hợp đồng, phương thức có thể trả `void`. Nếu cần một giá trị tính toán duy nhất, trả value object tương ứng có thể là lựa chọn rõ nhất.

### 4.1. Chọn giữa void, giá trị, kết quả và exception

| Hình thức | Phù hợp khi | Điều cần tránh |
|---|---|---|
| `void` | Bên gọi không cần dữ liệu kết quả; lỗi được xử lý theo hợp đồng | Trả void khi bên gọi cần mã định danh hoặc trạng thái để tiếp tục |
| Giá trị đơn | Kết quả là một giá trị có ý nghĩa rõ, như `Money` hoặc `TaxAmount` | Trả số nguyên hoặc chuỗi không có đơn vị và ngữ nghĩa |
| Kiểu kết quả | Có nhiều kết quả nghiệp vụ hợp lệ mà bên gọi cần phân biệt | Đưa chi tiết stack trace, SQL hoặc mã nhà cung cấp vào hợp đồng |
| Exception | Thao tác không thể hoàn thành theo hợp đồng hoặc gặp lỗi cần chuyển luồng xử lý | Dùng exception cho mọi kết quả nghiệp vụ bình thường |
| Optional | Kết quả có thể không tồn tại và sự vắng mặt là một trường hợp hợp lệ | Dùng Optional để che lỗi hoặc làm mơ hồ lý do không có kết quả |

Phân biệt **kết quả nghiệp vụ** và **lỗi kỹ thuật**. Ví dụ, “không đủ hàng” có thể là kết quả nghiệp vụ bình thường mà bên gọi cần hiển thị; “kết nối kho hết thời gian chờ” là lỗi kỹ thuật có thể kích hoạt retry hoặc fallback. Hợp đồng cần mô tả sự khác biệt này một cách nhất quán.

## 5. Không trả về đối tượng lớn hoặc trạng thái nội bộ

Một cách dễ tạo liên kết chặt là trả về entity hoặc đối tượng nội bộ chỉ vì bên gọi muốn lấy một vài trường.

Ví dụ:

~~~java
OrderEntity findOrder(OrderId id);
~~~

Nếu `OrderEntity` là đối tượng ORM chứa lazy relationships, trạng thái persistence, cờ nội bộ và cấu trúc bảng, bên gọi có thể phụ thuộc vào chi tiết lưu trữ. Thay đổi schema hoặc framework ORM có thể lan sang nhiều thành phần.

Nếu bên gọi chỉ cần mã đơn, tổng tiền và trạng thái công khai, hãy trả một DTO được thiết kế cho mục đích đó:

~~~java
record OrderSummary(
    OrderId id,
    Money total,
    OrderStatus status
) {}

Optional<OrderSummary> findOrderSummary(OrderId id);
~~~

DTO không nhất thiết là xấu hoặc luôn cần thiết. Nó hữu ích khi định hình dữ liệu trao đổi, giới hạn trường được chia sẻ và tách hợp đồng bên ngoài khỏi mô hình lưu trữ. Tránh tạo DTO sao chép nguyên xi mọi trường của entity nếu bên gọi chỉ cần một phần nhỏ.

Hãy xem xét giá trị trả về theo các khía cạnh:

- **Phạm vi dữ liệu:** chỉ trả các trường mà bên gọi cần cho mục đích cụ thể.
- **Ngữ nghĩa:** dùng kiểu dữ liệu có tên và đơn vị rõ ràng.
- **Tính bất biến:** ưu tiên giá trị không thể sửa để tránh bên gọi vô tình thay đổi trạng thái của bên cung cấp.
- **Quyền sở hữu:** không trả tham chiếu trực tiếp đến cấu trúc nội bộ có thể thay đổi.
- **Độ ổn định:** tránh để API phụ thuộc vào framework, schema hoặc kiểu riêng của nhà cung cấp.

## 6. Giới hạn kết quả collection và dữ liệu lớn

Một thao tác tìm kiếm có thể trả về danh sách không giới hạn:

~~~java
List<OrderSummary> findOrders(CustomerId customerId);
~~~

Khi số đơn hàng tăng, việc tải tất cả kết quả có thể tốn bộ nhớ, làm tăng thời gian phản hồi và tạo hợp đồng khó mở rộng. Bên gọi có thể chỉ cần một trang dữ liệu hoặc một tập trường nhất định.

Có thể thiết kế phân trang:

~~~java
record PageRequest(int page, int size) {}

record Page<T>(
    List<T> items,
    int page,
    int size,
    long totalItems
) {}

Page<OrderSummary> findOrders(
    CustomerId customerId,
    PageRequest pageRequest
);
~~~

Trong hệ thống dữ liệu lớn hoặc thay đổi liên tục, cursor-based pagination có thể ổn định hơn offset-based pagination. Hợp đồng cần quy định thứ tự kết quả, giới hạn kích thước trang, cách tiếp tục và ý nghĩa của cursor. Không nên để bên gọi tự đoán thứ tự hoặc tự tải toàn bộ dữ liệu.

Với dữ liệu nhạy cảm hoặc nhiều trường, có thể cung cấp projection hoặc truy vấn chuyên biệt. Tuy nhiên, tránh tạo hàng chục endpoint chỉ khác nhau một trường nếu chúng không đại diện cho nhu cầu sử dụng có ý nghĩa. Cần cân bằng giữa khả năng chọn dữ liệu và số lượng hợp đồng phải duy trì.

## 7. Quy định rõ đơn vị, thời gian và giá trị vắng mặt

Nhiều API có chữ ký ngắn nhưng vẫn tạo liên kết ngầm vì hai bên hiểu khác nhau về dữ liệu.

Ví dụ:

~~~java
Receipt charge(long amount, String createdAt);
~~~

Các câu hỏi chưa được trả lời gồm: `amount` là đồng hay xu? `createdAt` là thời điểm địa phương hay UTC? Chuỗi có chứa offset không? Có được phép bỏ trống không?

Một hợp đồng rõ hơn có thể dùng kiểu giá trị:

~~~java
Receipt charge(Money amount, Instant requestedAt);
~~~

Hoặc nếu thời gian là do hệ thống tự xác định, không cần truyền thời điểm chỉ để bên gọi cung cấp một giá trị mặc định. Thành phần có thể sử dụng clock được tiêm vào để kiểm thử và kiểm soát thời gian.

Đối với từng tham số và trường kết quả, hãy quy định:

- Đơn vị và độ chính xác.
- Múi giờ hoặc quy ước thời gian.
- Miền giá trị hợp lệ và điều kiện bắt buộc.
- Ý nghĩa của `null`, giá trị vắng mặt và giá trị mặc định.
- Quy tắc chuẩn hóa, làm tròn hoặc so sánh.
- Giới hạn kích thước và định dạng nếu dữ liệu được truyền qua mạng.

Không nên dùng `null` để đại diện nhiều trạng thái khác nhau như “chưa biết”, “không áp dụng”, “không tìm thấy” và “bị từ chối”. Nếu những trạng thái này ảnh hưởng đến quyết định của bên gọi, hãy thể hiện chúng bằng kiểu dữ liệu hoặc trạng thái kết quả rõ ràng.

## 8. Thiết kế yêu cầu và kết quả theo ngôn ngữ của nghiệp vụ

Một hợp đồng tốt giúp người đọc hiểu mục đích mà không cần biết cách triển khai. Ví dụ, `reserveStock`, `calculateTax` và `authorizePayment` mô tả hành động nghiệp vụ. Tên như `processData` hoặc `handleRequest` thường quá chung và khiến tham số phải gánh phần giải thích.

Hãy đặt tên cho kiểu yêu cầu và kết quả theo ý nghĩa:

~~~java
record PaymentAuthorizationRequest(
    OrderId orderId,
    Money amount,
    PaymentMethod paymentMethod
) {}

record PaymentAuthorization(
    AuthorizationId id,
    AuthorizationStatus status,
    Optional<DeclineReason> declineReason
) {}

PaymentAuthorization authorize(PaymentAuthorizationRequest request);
~~~

Kiểu yêu cầu gom dữ liệu cần thiết cho một hành động. Kiểu kết quả cho biết trạng thái nghiệp vụ và thông tin mà bên gọi cần để tiếp tục. Nó không cần chứa toàn bộ đối tượng thanh toán hoặc phản hồi thô từ cổng thanh toán.

Hãy cẩn thận với request object quá rộng như `GenericOperationRequest` chứa hàng chục trường tùy chọn dùng chung cho nhiều thao tác. Những trường không liên quan tạo ra trạng thái không hợp lệ và buộc bên cung cấp phải đoán tổ hợp nào được phép. Một thao tác nên có hợp đồng phù hợp với mục đích của chính nó.

## 9. Tham số và kết quả ảnh hưởng đến khả năng tương thích API

Hợp đồng công khai có thể được nhiều thành phần hoặc khách hàng sử dụng. Thay đổi chữ ký hoặc ngữ nghĩa có thể ảnh hưởng đến họ ngay cả khi mã triển khai bên trong vẫn đúng.

Một số thay đổi thường có rủi ro:

- Đổi kiểu tham số, đơn vị hoặc ý nghĩa của trường.
- Đổi giá trị trả về từ một kiểu đơn giản sang cấu trúc có quy tắc khác.
- Làm trường tùy chọn trở thành bắt buộc.
- Thêm trạng thái kết quả mà bên gọi cũ không xử lý.
- Đổi cách phân biệt lỗi nghiệp vụ và lỗi kỹ thuật.
- Thay đổi thứ tự mặc định của collection hoặc giới hạn phân trang.

Khi cần mở rộng hợp đồng, hãy cân nhắc:

1. Thêm trường tùy chọn có mặc định được định nghĩa rõ, nếu điều đó không làm thay đổi ngữ nghĩa cũ.
2. Tạo phiên bản API hoặc kiểu request mới khi ý nghĩa của thao tác thay đổi đáng kể.
3. Duy trì tương thích trong giai đoạn chuyển tiếp nếu có nhiều bên sử dụng.
4. Công bố trạng thái lỗi và kết quả mới để bên gọi xử lý tường minh.
5. Dùng contract test để xác nhận provider và consumer cùng hiểu hợp đồng.

Không phải mọi thay đổi đều cần version mới. Việc thêm một trường kết quả tùy chọn có thể tương thích nếu consumer không bị buộc phải đọc nó. Nhưng đổi đơn vị từ đồng sang xu mà vẫn giữ tên trường là thay đổi ngữ nghĩa phá vỡ hợp đồng, dù kiểu dữ liệu không đổi.

## 10. Ví dụ hoàn chỉnh: API báo giá vận chuyển

Giả sử một use case đặt hàng cần báo phí vận chuyển. Một thiết kế kém có thể truyền toàn bộ entity và trả về phản hồi thô của nhà cung cấp:

~~~java
WarehouseShippingResponse calculate(OrderEntity order);
~~~

Bên sử dụng phải biết entity persistence và cấu trúc của nhà cung cấp. Nếu đổi cơ sở dữ liệu hoặc nhà vận chuyển, hợp đồng có thể thay đổi.

Có thể thiết kế một hợp đồng theo nhu cầu nghiệp vụ:

~~~java
record ShippingRequest(
    Address destination,
    ParcelDimensions dimensions,
    Weight weight,
    DeliverySpeed speed
) {}

record ShippingQuote(
    Money fee,
    EstimatedDeliveryWindow deliveryWindow,
    QuoteValidity validity
) {}

interface ShippingQuotePort {
    ShippingQuote quote(ShippingRequest request);
}
~~~

Adapter chuyển đổi hợp đồng nội bộ sang API của nhà cung cấp:

~~~java
final class CarrierShippingAdapter implements ShippingQuotePort {
    private final CarrierClient client;

    CarrierShippingAdapter(CarrierClient client) {
        this.client = client;
    }

    @Override
    public ShippingQuote quote(ShippingRequest request) {
        CarrierResponse response = client.getQuote(
            toCarrierPayload(request)
        );

        return mapToShippingQuote(response);
    }
}
~~~

Bên gọi chỉ cung cấp địa chỉ, kích thước, khối lượng và tốc độ giao; nó nhận phí, khoảng thời gian dự kiến và thời hạn hiệu lực của báo giá. Các kiểu phản hồi riêng của nhà vận chuyển nằm trong adapter.

Hợp đồng này cũng cho phép kiểm thử rõ ràng:

- Unit test của use case xác nhận phí và thời gian giao được sử dụng đúng.
- Contract test xác nhận adapter chuyển đúng đơn vị và ánh xạ trạng thái.
- Integration test xác nhận kết nối thật với nhà vận chuyển trong môi trường phù hợp.

Nếu nhà cung cấp thêm trường nội bộ hoặc đổi cấu trúc JSON, bên gọi không cần biết khi adapter vẫn đáp ứng hợp đồng. Nếu nghiệp vụ cần thêm một lựa chọn giao hàng mới, có thể mở rộng `DeliverySpeed` hoặc định nghĩa hợp đồng tương thích theo quy tắc phiên bản.

## 11. Checklist đánh giá một chữ ký API

Trước khi công bố thao tác, hãy kiểm tra:

| Câu hỏi | Dấu hiệu đạt |
|---|---|
| Tên thao tác có diễn đạt mục đích không? | Động từ và danh từ nghiệp vụ rõ ràng |
| Tham số có thực sự cần thiết không? | Mỗi tham số ảnh hưởng đến hành vi hoặc là ngữ cảnh bắt buộc |
| Kiểu dữ liệu có rõ đơn vị và ý nghĩa không? | Không phải đoán `String`, `int` hoặc `boolean` đại diện điều gì |
| Có truyền cả đối tượng lớn không cần thiết không? | Chỉ chia sẻ dữ liệu thuộc hợp đồng |
| Các tham số có tạo thành một yêu cầu gắn kết không? | Request object biểu diễn một khái niệm, không phải túi trường tùy tiện |
| Giá trị trả về có đủ cho bước tiếp theo không? | Bên gọi biết kết quả, trạng thái và dữ liệu cần dùng |
| Có làm lộ trạng thái nội bộ không? | Không trả tham chiếu mutable hoặc entity triển khai |
| Lỗi và trường hợp vắng mặt có rõ không? | Phân biệt kết quả nghiệp vụ với lỗi kỹ thuật |
| Collection có giới hạn và thứ tự rõ không? | Có phân trang, cursor hoặc giới hạn phù hợp |
| Có thể thay đổi triển khai mà giữ hợp đồng không? | Consumer không cần biết framework hoặc nhà cung cấp |

Một API không cần đạt điểm tối đa ở mọi tiêu chí bằng cách thêm nhiều lớp. Mỗi kiểu dữ liệu, tham số và trạng thái trả về phải giúp hợp đồng rõ hơn hoặc bảo vệ một ranh giới có ý nghĩa.

## Kết luận

Tham số và giá trị trả về là phần cốt lõi của hợp đồng cộng tác. Hãy truyền đủ dữ liệu để thực hiện thao tác và kiểm tra quy tắc, dùng kiểu có ý nghĩa, trả kết quả phục vụ quyết định của bên gọi và giữ chi tiết nội bộ trong thành phần sở hữu chúng. Hợp đồng vừa đủ giúp tránh phụ thuộc vào mô hình lớn, kiểu triển khai và trạng thái ẩn; đồng thời giữ API dễ hiểu, dễ kiểm thử và có thể phát triển theo thời gian.
