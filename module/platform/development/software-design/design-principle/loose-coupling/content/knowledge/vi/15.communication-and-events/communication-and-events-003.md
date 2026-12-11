# Phân biệt sự kiện nghiệp vụ với thông báo chi tiết triển khai

Các thành phần trong một hệ thống thường cần thông báo cho nhau rằng một điều gì đó đã xảy ra. Đơn hàng đã được xác nhận, khoản thanh toán đã được thu, lượt giữ chỗ đã hết hạn hoặc hồ sơ khách hàng đã thay đổi. Những thông tin này giúp các thành phần cộng tác mà không cần gọi trực tiếp từng thành phần theo một chuỗi phụ thuộc cứng.

Tuy nhiên, không phải mọi thông báo đều là sự kiện nghiệp vụ. Một message có thể chỉ nói rằng worker đã nhận job, HTTP request đã được gửi, một lần retry đã xảy ra hoặc một bản ghi đã được ghi vào bảng cụ thể. Nếu các thành phần nghiệp vụ phụ thuộc vào những chi tiết này, thay đổi framework, broker, database hoặc cách triển khai có thể lan ra toàn hệ thống.

**Sự kiện nghiệp vụ (business event/domain event) mô tả một sự thật có ý nghĩa trong miền đã xảy ra.** Thông báo triển khai mô tả hoạt động hoặc trạng thái kỹ thuật của một thành phần. Phân biệt hai loại này giúp xác định nội dung nào nên trở thành hợp đồng cộng tác, ai sở hữu ý nghĩa của thông điệp và thành phần nào được phép thay đổi cách phát hoặc nhận nó.

Bài học này trình bày cách nhận diện sự kiện nghiệp vụ, phân biệt event với command, log, metric và thông báo hạ tầng, thiết kế payload theo ngôn ngữ miền, quản lý schema và vòng đời thông điệp, cũng như kiểm thử để sự kiện giữ được ý nghĩa ổn định khi triển khai thay đổi.

## 1. Sự kiện nghiệp vụ là gì?

Sự kiện nghiệp vụ là bản ghi hoặc thông điệp mô tả một sự thật có ý nghĩa đối với miền và đã xảy ra. Nó thường được đặt tên ở thì quá khứ vì nó thông báo một điều đã hoàn tất hoặc đã được ghi nhận.

Ví dụ:

- OrderPlaced: một đơn hàng đã được đặt.
- OrderConfirmed: đơn hàng đã được xác nhận.
- PaymentCaptured: khoản thanh toán đã được thu.
- ReservationExpired: lượt giữ chỗ đã hết hạn.
- CustomerAddressChanged: địa chỉ khách hàng đã thay đổi.
- ShipmentDispatched: lô hàng đã được bàn giao cho đơn vị vận chuyển.

Một sự kiện tốt trả lời câu hỏi: **điều gì đã xảy ra trong miền?** Người nhận có thể dùng sự kiện để cập nhật mô hình đọc, khởi động một quy trình tiếp theo, gửi thông báo cho khách hàng hoặc ghi nhận lịch sử.

Sự kiện không phải là lời yêu cầu thực hiện một hành động. Nó mô tả kết quả đã xảy ra theo hợp đồng của thành phần sở hữu.

### 1.1. Ví dụ: đặt hàng và xác nhận đơn

Khi Checkout xác nhận một đơn hàng, các thành phần khác có thể cần biết:

- Inventory cần bắt đầu quy trình fulfillment.
- Notification cần gửi email xác nhận.
- Reporting cần cập nhật số liệu đơn đã xác nhận.
- Customer Timeline cần thêm hoạt động vào lịch sử khách hàng.

Checkout có thể phát OrderConfirmed sau khi trạng thái đơn được ghi nhận thành công. Các thành phần tiêu thụ sự kiện theo nhu cầu riêng mà không cần Checkout gọi trực tiếp từng thành phần.

~~~mermaid
flowchart LR
    C["Checkout"]
    E[("OrderConfirmed")]
    I["Fulfillment"]
    N["Notification"]
    R["Reporting"]
    T["Customer Timeline"]
    C --> E
    E --> I
    E --> N
    E --> R
    E --> T
~~~

Checkout không cần biết có bao nhiêu consumer hoặc mỗi consumer triển khai bằng công nghệ gì. Hợp đồng sự kiện thể hiện sự thật thuộc miền Order.

### 1.2. Sự kiện không đồng nghĩa với mọi thay đổi dữ liệu

Một câu lệnh SQL cập nhật một cột không tự động tạo ra sự kiện nghiệp vụ. Ví dụ:

~~~sql
UPDATE orders
SET updated_at = CURRENT_TIMESTAMP
WHERE order_id = :id;
~~~

Đây có thể chỉ là cập nhật kỹ thuật phục vụ kiểm toán hoặc lưu trữ. Nếu việc thay đổi updated_at không có ý nghĩa độc lập với người sử dụng miền, không cần phát một event tên OrderUpdated chỉ để phản ánh thao tác database.

Ngược lại, thay đổi địa chỉ giao hàng đã xác nhận có thể là sự thật nghiệp vụ vì nó ảnh hưởng đến vận chuyển, hóa đơn hoặc cam kết với khách hàng. Khi đó CustomerShippingAddressChanged có thể là sự kiện phù hợp.

### 1.3. Sự kiện có chủ sở hữu

Sự kiện cần thuộc về một khái niệm hoặc thành phần có thẩm quyền. Order sở hữu ý nghĩa của OrderConfirmed; Payment sở hữu PaymentCaptured; Inventory sở hữu ReservationExpired.

Consumer có thể phản ứng với sự kiện nhưng không vì thế mà trở thành chủ sở hữu sự kiện. Consumer không nên thay đổi ngữ nghĩa hoặc tái phát cùng tên event với nội dung khác.

Quyền sở hữu giúp trả lời:

- ai quyết định sự kiện có nghĩa gì;
- ai định nghĩa schema và phiên bản;
- điều kiện nào khiến sự kiện được phát;
- ai có trách nhiệm sửa khi nội dung hoặc ngữ nghĩa thay đổi;
- consumer nào cần được thông báo khi hợp đồng thay đổi.

## 2. Phân biệt sự kiện nghiệp vụ với thông báo triển khai

Một thông điệp kỹ thuật có thể hữu ích cho vận hành nhưng không nên tự động trở thành hợp đồng nghiệp vụ.

### 2.1. Thông báo triển khai là gì?

Thông báo triển khai (implementation notification) mô tả hoạt động nội bộ hoặc tình trạng kỹ thuật của một thành phần. Ví dụ:

- WorkerStarted: worker bắt đầu chạy.
- HttpRequestSent: một HTTP request đã được gửi.
- DatabaseRowInserted: một dòng đã được chèn.
- RetryAttempted: hệ thống đã thử lại một lần.
- CacheEntryEvicted: một mục cache đã bị loại bỏ.
- MessageDeserialized: một message đã được giải tuần tự.
- BatchJobFinished: một job kỹ thuật đã kết thúc.

Những thông báo này có thể phục vụ logging, metrics, tracing, giám sát hoặc điều phối hạ tầng. Chúng thường gắn với framework, broker, database hoặc cách triển khai hiện tại.

### 2.2. So sánh theo ý nghĩa

| Tiêu chí | Sự kiện nghiệp vụ | Thông báo triển khai |
|---|---|---|
| Mô tả | Một sự thật trong miền đã xảy ra | Một hoạt động hoặc tình trạng kỹ thuật |
| Người quan tâm | Các thành phần có quyết định nghiệp vụ liên quan | Vận hành, nền tảng, công cụ giám sát hoặc worker |
| Ngôn ngữ | Thuật ngữ miền | Thuật ngữ framework, hạ tầng hoặc giao thức |
| Vòng đời | Có ý nghĩa ngoài cách triển khai hiện tại | Thường phụ thuộc implementation |
| Chủ sở hữu | Thành phần sở hữu sự thật nghiệp vụ | Thành phần hoặc nền tảng tạo thông báo |
| Tương thích | Cần quản lý như hợp đồng cộng tác | Có thể thay đổi theo công cụ vận hành |
| Ví dụ | PaymentCaptured | ProviderHttpRequestRetried |

### 2.3. Một sự kiện có thể kéo theo nhiều thông báo kỹ thuật

Khi PaymentCaptured xảy ra, hệ thống có thể:

- ghi một log;
- tăng metric số giao dịch thành công;
- tạo trace span;
- gửi một message qua broker;
- cập nhật read model;
- gửi thông báo cho khách hàng.

PaymentCaptured là sự thật nghiệp vụ. Các log, metric, trace và message transport là cách hệ thống ghi nhận hoặc phân phối sự thật đó.

Không nên đặt tên sự kiện nghiệp vụ theo hoạt động kỹ thuật chỉ vì hoạt động đó đang được dùng để truyền thông tin.

### 2.4. Cùng một điều có thể có hai biểu diễn

Một lần gửi email có thể được mô tả theo hai góc nhìn:

- NotificationRequested: ứng dụng yêu cầu gửi thông báo cho một người nhận về một sự kiện miền.
- EmailProviderRequestRetried: adapter email đã thử lại request do lỗi kết nối.

Thông báo đầu có thể là command hoặc sự kiện ứng dụng tùy ngữ nghĩa và chủ sở hữu. Thông báo thứ hai là thông tin vận hành. Không nên dùng EmailProviderRequestRetried để làm căn cứ nghiệp vụ rằng khách hàng đã nhận thông báo.

## 3. Phân biệt event, command, query, log và metric

Các loại thông điệp có thể dùng cùng một broker hoặc cùng định dạng JSON, nhưng chúng có mục đích khác nhau.

| Loại | Mục đích | Ví dụ | Có thể bị từ chối? |
|---|---|---|---|
| Command | Yêu cầu một hành động | ConfirmOrder | Có |
| Event | Thông báo một điều đã xảy ra | OrderConfirmed | Không phải yêu cầu; sự kiện đã được ghi nhận |
| Query | Yêu cầu dữ liệu | GetOrderStatus | Có thể lỗi hoặc không tìm thấy |
| Log | Ghi lại hoạt động để chẩn đoán | Payment adapter gọi API | Không phải quyết định nghiệp vụ |
| Metric | Đo lường số lượng hoặc xu hướng | payment_capture_total | Không |
| Trace | Theo dõi một request qua nhiều thành phần | checkout trace span | Không |

### 3.1. Command và event

Command thường dùng động từ mệnh lệnh: ConfirmOrder, ReserveStock, RefundPayment. Nó yêu cầu một thành phần có thẩm quyền thực hiện hành động. Thành phần đó có thể từ chối nếu điều kiện không thỏa mãn.

Event thường dùng thì quá khứ: OrderConfirmed, StockReserved, PaymentRefunded. Nó thông báo một sự thật đã được ghi nhận.

Ví dụ:

~~~text
Command:
    ConfirmOrder(order_id, payment_reference)

Thành phần Order:
    kiểm tra trạng thái, quyền và điều kiện
    lưu trạng thái CONFIRMED

Event:
    OrderConfirmed(order_id, confirmed_at, version)
~~~

Không phát OrderConfirmed ngay khi nhận ConfirmOrder. Nếu điều kiện không hợp lệ hoặc transaction thất bại, sự kiện xác nhận chưa xảy ra.

### 3.2. Query và event

Query yêu cầu trạng thái hoặc dữ liệu hiện tại. Event mô tả một thay đổi đã xảy ra.

Ví dụ:

- GetOrderStatus trả trạng thái hiện tại tại thời điểm truy vấn.
- OrderConfirmed thông báo rằng một transition xác nhận đã xảy ra.

Consumer có thể dùng event để cập nhật read model, nhưng read model có thể trễ. Khi cần xác nhận trạng thái có thẩm quyền ngay tại thời điểm quyết định, hãy truy vấn thành phần sở hữu hoặc dùng command có kết quả xác nhận.

### 3.3. Log và event

Log thường được viết để con người hoặc công cụ vận hành điều tra. Nội dung có thể thay đổi theo phiên bản logger, định dạng JSON, mức log hoặc nền tảng.

Event là hợp đồng mà consumer có thể dựa vào. Nếu một consumer parse nội dung log để kích hoạt thanh toán hoặc xác nhận đơn, hệ thống đã vô tình biến log thành API không được quản lý.

### 3.4. Metric và event

Metric thường tổng hợp dữ liệu như số lần thanh toán thành công trong một khoảng thời gian. Nó có thể bỏ qua định danh từng giao dịch và không phù hợp để điều phối một quy trình cụ thể.

Event có thể là nguồn để cập nhật metric, nhưng metric không thay thế event khi consumer cần biết đơn hàng hoặc thanh toán cụ thể nào đã thay đổi.

## 4. Nhận diện một thông điệp có thực sự là sự kiện nghiệp vụ

Không phải mọi thông điệp đều cần được công bố như một event. Hãy đánh giá theo các câu hỏi:

1. Thông điệp có mô tả một sự thật đã xảy ra hay đang yêu cầu một hành động?
2. Sự thật đó có ý nghĩa trong ngôn ngữ của miền không?
3. Có thành phần khác cần biết để thực hiện trách nhiệm nghiệp vụ của mình không?
4. Ý nghĩa của nó có còn đúng nếu framework, database hoặc broker thay đổi không?
5. Thành phần nào sở hữu sự thật và có quyền định nghĩa event?
6. Điều kiện nào bảo đảm event chỉ được phát khi sự thật thực sự xảy ra?

### 4.1. Ví dụ phân loại

| Thông điệp | Phân loại phù hợp | Lý do |
|---|---|---|
| OrderConfirmed | Sự kiện nghiệp vụ | Đơn đã chuyển sang trạng thái xác nhận |
| PaymentCaptured | Sự kiện nghiệp vụ | Tiền đã được thu theo hợp đồng thanh toán |
| ReservationExpired | Sự kiện nghiệp vụ | Lượt giữ chỗ đã hết hiệu lực |
| SqlRowUpdated | Thông báo triển khai | Phản ánh thao tác lưu trữ |
| WorkerRestarted | Thông báo vận hành | Phản ánh vòng đời worker |
| RetryAttempted | Thông báo triển khai | Phản ánh cơ chế thử lại |
| CustomerAddressChanged | Sự kiện nghiệp vụ nếu địa chỉ đã được cập nhật hợp lệ | Thay đổi có ý nghĩa với các quy trình khác |
| CacheInvalidated | Thông báo kỹ thuật | Phản ánh hành động trên cache |
| InvoiceIssued | Sự kiện nghiệp vụ | Hóa đơn đã được phát hành |
| EmailSent | Có thể là sự kiện nghiệp vụ hoặc thông báo kỹ thuật tùy ngữ cảnh | Cần phân biệt email có ý nghĩa nghiệp vụ với trạng thái gửi qua provider |

### 4.2. Kiểm tra bằng phép thay công nghệ

Hãy tưởng tượng thay database, broker, framework hoặc provider:

- OrderConfirmed vẫn có ý nghĩa không?
- PaymentCaptured vẫn là sự thật cần thông báo không?
- SqlRowUpdated còn tồn tại không?
- KafkaConsumerRestarted có còn là khái niệm mà nghiệp vụ cần biết không?

Nếu ý nghĩa biến mất khi thay công nghệ, thông điệp nhiều khả năng là chi tiết triển khai. Phép thử này hữu ích nhưng không phải tiêu chí duy nhất; một sự kiện vận hành có thể rất quan trọng đối với reliability dù không phải sự kiện nghiệp vụ.

### 4.3. Không ép sự kiện kỹ thuật thành sự kiện nghiệp vụ

Ví dụ, khi một worker retry do broker tạm thời không sẵn sàng, không nên phát OrderRetryRequested chỉ để biểu diễn số lần retry của worker. Nếu nghiệp vụ thực sự cho phép khách hàng yêu cầu thử lại đơn hàng hoặc thanh toán, đó là một command hoặc event khác có ngữ nghĩa riêng.

Giữ hai khái niệm riêng giúp consumer không nhầm một lần retry hạ tầng với một quyết định nghiệp vụ.

## 5. Đặt tên sự kiện theo sự thật đã xảy ra

Tên event là một phần của hợp đồng. Tên tốt giúp consumer hiểu ý nghĩa mà không phải đọc code của producer.

### 5.1. Dùng danh từ miền và thì quá khứ

Ví dụ:

- OrderPlaced;
- OrderConfirmed;
- PaymentAuthorized;
- PaymentCaptured;
- RefundIssued;
- ReservationReleased;
- ShipmentDispatched.

Tên nên phản ánh kết quả đã xảy ra, không chỉ thao tác kỹ thuật được gọi.

### 5.2. Tránh tên chung chung

Các tên như Updated, Changed, Processed, Completed hoặc Success thường không đủ thông tin:

- Updated đối tượng nào?
- Changed trường nào?
- Processed có nghĩa là tiếp nhận hay hoàn tất?
- Completed là hoàn tất bước kỹ thuật hay quy trình nghiệp vụ?

Hãy thêm khái niệm miền hoặc loại thay đổi:

- CustomerEmailChanged;
- OrderConfirmed;
- InvoiceIssued;
- PaymentCaptureFailed nếu thất bại là một sự thật cần consumer xử lý.

### 5.3. Phân biệt event thành công và event thất bại

Một thao tác bị từ chối có thể là kết quả nghiệp vụ có ý nghĩa, ví dụ PaymentDeclined. Nhưng lỗi do adapter không kết nối được provider không nhất thiết là PaymentDeclined vì chưa biết provider đã xử lý hay chưa.

Có thể cần các khái niệm khác nhau:

- PaymentDeclined: nhà cung cấp hoặc quy tắc thanh toán đã xác định yêu cầu bị từ chối.
- PaymentResultUnknown: hệ thống chưa xác định được kết quả.
- PaymentIntegrationUnavailable: một thành phần tích hợp tạm thời không đáp ứng.

Tên event phải phản ánh đúng mức độ chắc chắn của sự thật. Không biến lỗi kỹ thuật thành một sự kiện nghiệp vụ sai nghĩa.

### 5.4. Tên event không phải tên handler

Tên như SendConfirmationEmail hoặc UpdateSearchIndex mô tả hành động của consumer. Chúng phù hợp với command hoặc handler task hơn là sự kiện miền.

OrderConfirmed có thể kích hoạt nhiều hành động: gửi email, cập nhật tìm kiếm, tạo fulfillment. Producer không nên đặt tên event theo một consumer cụ thể nếu sự thật đó có ý nghĩa rộng hơn.

## 6. Thiết kế payload sự kiện theo ngôn ngữ miền

Payload là một phần của hợp đồng. Nó cần chứa dữ liệu giúp consumer hiểu và xử lý sự kiện, đồng thời không làm lộ mô hình lưu trữ hoặc dữ liệu nội bộ không cần thiết.

### 6.1. Chứa đủ dữ liệu để hiểu sự kiện

Ví dụ:

~~~json
{
  "event_id": "evt-882",
  "event_type": "OrderConfirmed",
  "occurred_at": "2026-12-11T10:15:00Z",
  "order_id": "ORD-42",
  "customer_id": "CUS-8",
  "total": {
    "amount": "125.50",
    "currency": "USD"
  },
  "version": 8
}
~~~

Payload có định danh sự kiện, loại sự kiện, thời điểm và dữ liệu miền. Consumer có thể cập nhật read model hoặc gửi thông báo mà không cần đọc trực tiếp bảng nội bộ của Order.

### 6.2. Không gửi nguyên database row

Một row có thể chứa:

- cột nội bộ phục vụ migration;
- cờ kỹ thuật;
- khóa ngoại và cấu trúc ORM;
- trường bí mật hoặc dữ liệu cá nhân không cần thiết;
- thông tin chỉ có ý nghĩa với một query cụ thể.

Nếu phát nguyên row, consumer sẽ phụ thuộc vào schema lưu trữ. Một thay đổi index, cột hoặc quan hệ có thể trở thành thay đổi hợp đồng ngoài ý muốn.

Hãy xây payload từ các khái niệm được công bố. Chỉ đưa trường mà consumer có lý do hợp lệ để sử dụng.

### 6.3. Không gửi toàn bộ aggregate một cách mặc định

Aggregate có thể lớn và chứa nhiều trạng thái nội bộ. Event không nhất thiết phải là bản sao toàn bộ aggregate sau mỗi thay đổi.

Có thể chọn:

- event delta: chỉ mô tả thay đổi đã xảy ra;
- event snapshot: chứa một biểu diễn đủ dùng của trạng thái sau thay đổi;
- event reference: chứa định danh để consumer truy vấn thêm qua API.

Mỗi lựa chọn có đánh đổi:

| Cách biểu diễn | Ưu điểm | Hạn chế |
|---|---|---|
| Delta | Nhỏ, tập trung vào điều đã thay đổi | Consumer cần biết trạng thái trước hoặc xử lý thứ tự |
| Snapshot | Dễ cập nhật read model độc lập | Payload lớn hơn, dễ công bố nhiều trường |
| Reference | Payload gọn, có thể lấy dữ liệu mới nhất | Consumer phụ thuộc API và dữ liệu có thể đã thay đổi |

Hãy chọn theo nhu cầu consumer và bảo đảm của hệ thống. Không dùng reference nếu consumer cần biết chính xác sự thật tại thời điểm event xảy ra nhưng API chỉ trả trạng thái hiện tại.

### 6.4. Định nghĩa đơn vị và ngữ nghĩa

Trường quantity cần biết là số sản phẩm, hộp hay đơn vị đóng gói. Trường amount cần loại tiền và quy tắc độ chính xác. Trường occurred_at cần định nghĩa múi giờ và ý nghĩa thời điểm.

Tên trường và schema nên làm rõ:

- đơn vị;
- nullable hay bắt buộc;
- giá trị thiếu;
- thứ tự hoặc version;
- ý nghĩa của trạng thái;
- nguồn có thẩm quyền.

### 6.5. Metadata và correlation

Event envelope có thể chứa:

- event_id: định danh duy nhất của event;
- event_type: tên loại event;
- schema_version: phiên bản cấu trúc;
- occurred_at: thời điểm sự thật xảy ra;
- producer: thành phần sở hữu phát event;
- aggregate_id: định danh đối tượng liên quan;
- aggregate_version: phiên bản của đối tượng sau transition;
- correlation_id: liên kết các thông điệp trong cùng một quy trình;
- causation_id: command hoặc event trực tiếp gây ra event hiện tại;
- tenant_id nếu phạm vi tenant là một phần của hợp đồng.

Không nên nhét mọi header broker, offset, partition hoặc thông tin triển khai vào payload nghiệp vụ. Metadata vận chuyển có thể được lưu trong envelope transport riêng.

## 7. Sự kiện nghiệp vụ và sự kiện tích hợp

Trong một hệ thống lớn, cần phân biệt domain event và integration event.

- **Domain event** mô tả điều có ý nghĩa trong mô hình miền, thường được dùng bên trong bounded context hoặc module.
- **Integration event** là sự kiện được công bố qua ranh giới để hệ thống hoặc bounded context khác tiêu thụ. Nó có schema và chính sách tương thích được quản lý.

Một domain event có thể được ánh xạ thành integration event, nhưng không nhất thiết phải phát nguyên dạng.

### 7.1. Vì sao cần tách?

Domain event có thể chứa kiểu, đối tượng hoặc chi tiết chỉ phù hợp với nội bộ module. Integration event cần ổn định, có phiên bản và chỉ công bố thông tin mà consumer bên ngoài được phép dựa vào.

Ví dụ:

~~~text
Domain event nội bộ:
    OrderPricingRecalculated
    chứa các value object và chi tiết tính giá nội bộ

Integration event:
    OrderTotalChanged
    order_id, total, currency, version, occurred_at
~~~

Consumer bên ngoài không cần biết từng bước nội bộ dùng để tính lại giá. Nó cần biết tổng tiền của đơn đã thay đổi.

### 7.2. Mapping tại ranh giới

Application layer hoặc integration adapter có thể chuyển domain event thành integration event:

~~~python
def to_integration_event(event: OrderConfirmed) -> dict:
    return {
        "event_type": "OrderConfirmed",
        "schema_version": 1,
        "order_id": str(event.order_id),
        "confirmed_at": event.confirmed_at.isoformat(),
        "version": event.version,
    }
~~~

Đoạn mã minh họa việc tạo payload công khai. Trong thực tế, schema nên được định nghĩa và kiểm tra bằng công cụ hoặc contract test phù hợp.

### 7.3. Không công bố mọi domain event

Một domain event có thể chỉ phục vụ một quy tắc nội bộ hoặc một handler trong cùng module. Không cần phát tất cả event ra broker. Công bố một event tạo thêm hợp đồng, consumer và trách nhiệm tương thích.

Hãy công bố khi có nhu cầu cộng tác thực sự qua ranh giới. Giữ các sự kiện nội bộ ở phạm vi nội bộ khi chúng không mang giá trị cho bên ngoài.

### 7.4. Không để integration event quyết định mô hình miền

Consumer có thể ánh xạ integration event vào mô hình riêng. Nó không nên dùng trực tiếp schema ngoài làm domain entity hoặc để mọi module phụ thuộc cùng một kiểu sự kiện toàn cục.

Mỗi bounded context có thể duy trì ngôn ngữ riêng. Integration event là hợp đồng giao tiếp giữa chúng, không phải mô hình miền dùng chung cho mọi nơi.

## 8. Sự kiện không phải thông báo gửi cho người dùng

Một event có thể kích hoạt notification, nhưng hai khái niệm có mục đích khác nhau.

### 8.1. Event mô tả sự thật; notification truyền tải nội dung

Ví dụ:

- OrderConfirmed: sự thật nghiệp vụ về đơn hàng.
- EmailConfirmationRequested: yêu cầu tạo email.
- EmailDeliveryAttempted: một lần gửi email đã được thực hiện.
- EmailDelivered: nhà cung cấp báo email đã được chấp nhận hoặc chuyển theo mức bảo đảm mà họ cung cấp.

Các trạng thái gửi email không nên được hiểu nhầm thành trạng thái đơn hàng. Một email gửi thất bại không làm đơn hàng quay lại PENDING_PAYMENT.

### 8.2. Notification có vòng đời riêng

Nếu việc gửi thông báo cần theo dõi, hãy mô hình hóa NotificationDelivery với trạng thái riêng:

- PENDING;
- SENDING;
- ACCEPTED_BY_PROVIDER;
- DELIVERED nếu có xác nhận phù hợp;
- BOUNCED;
- FAILED;
- CANCELLED.

Không nên thêm EMAIL_SENT, SMS_SENT, PUSH_SENT vào enum Order nếu chúng là các tiến trình độc lập.

### 8.3. Phân biệt được gửi, được chấp nhận và được nhận

Một API email trả thành công có thể chỉ có nghĩa provider đã tiếp nhận request. Nó không chứng minh người nhận đã thấy email trong hộp thư.

Hợp đồng phải dùng trạng thái chính xác:

- request accepted;
- provider processed;
- delivery confirmed;
- bounced hoặc rejected.

Không phát EmailDelivered chỉ vì HTTP request gửi email trả 200 nếu provider chỉ xác nhận đã nhận yêu cầu.

## 9. Thời điểm phát event và tính nhất quán

Sự kiện phải phản ánh một sự thật đã xảy ra. Nếu phát quá sớm, consumer có thể hành động dựa trên trạng thái chưa được commit.

### 9.1. Không phát event trước khi lưu thành công

Một trình tự không an toàn:

1. phát OrderConfirmed;
2. lưu Order;
3. transaction lưu thất bại.

Consumer đã nhận một sự kiện không đúng với trạng thái có thẩm quyền.

### 9.2. Transactional outbox

Một cách phổ biến là lưu thay đổi miền và bản ghi outbox trong cùng transaction:

~~~mermaid
flowchart TD
    A["ConfirmOrder command"]
    B["Database transaction"]
    C["Update Order state"]
    D["Insert OrderConfirmed into outbox"]
    E["Commit"]
    F["Outbox publisher"]
    G["Message broker"]
    H["Consumers"]
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
~~~

Nếu transaction commit, cả state và outbox record đều tồn tại. Nếu rollback, cả hai đều không tồn tại. Publisher gửi event sau commit.

Outbox thường tạo giao ít nhất một lần: publisher có thể gửi thành công nhưng bị dừng trước khi đánh dấu đã gửi, khiến event được gửi lại. Consumer vẫn cần idempotency.

### 9.3. Event sourcing không phải điều kiện để dùng event

Một hệ thống có thể lưu trạng thái hiện tại trong bảng thông thường và phát integration event qua outbox. Nó không cần lưu mọi event làm nguồn dữ liệu chính.

Event sourcing là một lựa chọn kiến trúc khác, trong đó event là nguồn có thẩm quyền để tái dựng state. Nó có thêm chi phí về schema evolution, replay, snapshot và vận hành. Không nên đồng nhất việc phát sự kiện với event sourcing.

### 9.4. occurred_at và published_at

Hai thời điểm này có thể khác nhau:

- occurred_at: lúc sự thật nghiệp vụ xảy ra hoặc được ghi nhận;
- published_at: lúc publisher gửi event ra broker.

Outbox có thể gửi chậm vài giây hoặc vài phút. Consumer không nên dùng thời điểm nhận message làm thời điểm nghiệp vụ nếu hợp đồng cần thời gian xảy ra.

Nếu thứ tự sự kiện quan trọng, hãy dùng aggregate_version hoặc sequence theo phạm vi aggregate thay vì chỉ dựa vào timestamp, vì đồng hồ giữa các máy có thể lệch và nhiều event có thể có cùng thời điểm.

## 10. Consumer xử lý sự kiện như thế nào?

Consumer nhận event để cập nhật mô hình hoặc thực hiện hành động phù hợp. Nó cần hiểu schema, xác định event có liên quan và xử lý lặp hoặc sai thứ tự.

### 10.1. Consumer chỉ phụ thuộc hợp đồng công khai

Consumer không nên:

- đọc trực tiếp bảng nội bộ của producer;
- import domain entity hoặc ORM model riêng của producer;
- dựa vào tên cột database;
- phân tích log của producer;
- suy đoán event từ một thay đổi cache.

Consumer nên dùng schema integration event và API công khai khi cần thêm dữ liệu.

### 10.2. Idempotent consumer

Message broker có thể giao lại một event. Consumer có thể dùng event_id để tránh áp dụng tác dụng phụ trùng:

~~~python
def handle_order_confirmed(event, inbox, reporting):
    if inbox.already_processed(event.event_id):
        return

    with inbox.transaction():
        reporting.mark_order_confirmed(
            order_id=event.order_id,
            version=event.version,
        )
        inbox.record_processed(event.event_id)
~~~

Ví dụ này giả định thay đổi read model và ghi inbox nằm trong cùng đơn vị transaction hoặc có cơ chế nhất quán tương đương. Nếu chúng ở hai hệ thống khác nhau, cần thiết kế xử lý lặp và phục hồi phù hợp.

### 10.3. Xử lý sự kiện sai thứ tự

Nếu consumer nhận version 9 rồi mới nhận version 8, không nên ghi đè dữ liệu mới bằng snapshot cũ. Có thể:

- so sánh aggregate_version;
- bỏ qua event cũ nếu consumer chỉ cần trạng thái mới nhất;
- giữ delta event trong buffer đến khi đủ thứ tự;
- truy vấn snapshot có thẩm quyền để đồng bộ lại;
- đưa event bất thường vào quy trình điều tra.

Chính sách phụ thuộc vào việc event là delta hay snapshot và mức nhất quán consumer cần.

### 10.4. Consumer không được giả định event là lệnh

OrderConfirmed thông báo một sự thật. Consumer Notification có thể quyết định gửi email. Nhưng nếu email gửi thất bại, nó không nên yêu cầu producer phát lại OrderConfirmed như một command. Consumer cần quản lý vòng đời notification của chính nó.

## 11. Schema và khả năng tương thích của event

Integration event là hợp đồng giữa các thành phần có thể được triển khai độc lập. Schema cần được quản lý như API.

### 11.1. Phiên bản schema

Một event có thể chứa:

~~~json
{
  "event_type": "OrderConfirmed",
  "schema_version": 1,
  "event_id": "evt-882",
  "occurred_at": "2026-12-11T10:15:00Z",
  "order_id": "ORD-42",
  "version": 8
}
~~~

Consumer biết loại event và phiên bản payload. Cách biểu diễn version có thể là trường trong envelope, subject/version của schema registry hoặc một quy ước khác. Điều quan trọng là chính sách hỗ trợ phiên bản được xác định rõ.

### 11.2. Thay đổi thường tương thích

Thêm một trường tùy chọn có thể tương thích nếu:

- consumer cũ bỏ qua trường không biết;
- producer không yêu cầu consumer cũ phải gửi lại trường mới;
- ý nghĩa các trường cũ không đổi;
- giá trị mặc định hoặc trường thiếu được định nghĩa.

Không nên giả định mọi serializer hoặc consumer đều bỏ qua trường mới. Hãy kiểm thử theo công nghệ thực tế.

### 11.3. Thay đổi có thể phá vỡ consumer

Những thay đổi sau thường cần phiên bản hoặc lộ trình chuyển đổi:

- xóa hoặc đổi tên trường;
- đổi kiểu hoặc đơn vị;
- đổi ý nghĩa của trạng thái;
- biến trường tùy chọn thành bắt buộc;
- thay đổi thời điểm phát event;
- đổi event từ snapshot thành delta;
- đổi bảo đảm thứ tự hoặc tính lặp.

Giữ nguyên JSON shape nhưng đổi ngữ nghĩa vẫn là thay đổi hợp đồng.

### 11.4. Deprecation và chuyển đổi

Một lộ trình có thể là:

1. Công bố event schema mới hoặc trường mới.
2. Hỗ trợ producer phát theo quy ước tương thích trong giai đoạn chuyển đổi.
3. Chuyển consumer sang phiên bản mới.
4. Theo dõi consumer cũ và xác nhận không còn sử dụng.
5. Ngừng phiên bản cũ theo thời hạn đã thông báo.

Không xóa trường hoặc thay ý nghĩa event chỉ vì producer đã được triển khai mới. Consumer có thể cập nhật ở thời điểm khác.

### 11.5. Schema registry và contract test

Schema registry có thể lưu schema, phiên bản và quy tắc tương thích. Contract test có thể xác nhận payload producer phát ra đúng schema và consumer đọc được các phiên bản được hỗ trợ.

Registry không tự bảo đảm ngữ nghĩa nghiệp vụ. Nhóm vẫn cần review xem tên, trường và trạng thái có phản ánh đúng sự thật hay không.

## 12. Bảo mật và quyền riêng tư trong event

Event có thể được lưu trong broker, dead-letter queue, log hoặc hệ thống phân tích trong thời gian dài. Không nên phát dữ liệu chỉ vì nó đang có sẵn trong aggregate.

### 12.1. Chỉ công bố dữ liệu cần thiết

Ví dụ OrderConfirmed có thể chỉ cần:

- order_id;
- customer_id nếu consumer có quyền và thực sự cần;
- tổng tiền và currency nếu cần cho báo cáo;
- thời điểm và version.

Không nên gửi:

- password hoặc token;
- dữ liệu thẻ thanh toán;
- credential;
- toàn bộ địa chỉ hoặc thông tin cá nhân nếu consumer không cần;
- stack trace hoặc response thô của provider;
- trường nội bộ phục vụ debug.

### 12.2. Phân quyền consumer

Không phải consumer nào cũng cần nhận mọi event hoặc mọi trường. Có thể tách topic, subscription, schema hoặc payload theo mục đích và quyền truy cập.

Nếu consumer chỉ cần order_id để cập nhật một chỉ mục, không cần gửi toàn bộ hồ sơ khách hàng.

### 12.3. Log payload có kiểm soát

Không ghi nguyên event vào log nếu payload có dữ liệu nhạy cảm. Log có thể chứa event_id, event_type, aggregate_id và correlation_id để truy vết, trong khi payload được bảo vệ theo chính sách lưu trữ và quyền truy cập.

### 12.4. Xử lý dữ liệu cần xóa

Nếu event chứa dữ liệu cá nhân được sao chép sang nhiều consumer, cần xác định cách thực hiện yêu cầu xóa hoặc hạn chế xử lý theo chính sách của hệ thống. Event bất biến không có nghĩa dữ liệu cá nhân phải được lưu vĩnh viễn ở mọi bản sao.

Thiết kế payload tối thiểu và dùng định danh tham chiếu có kiểm soát giúp giảm phạm vi dữ liệu phải quản lý.

## 13. Kiểm thử phân biệt sự kiện nghiệp vụ và thông báo triển khai

Kiểm thử cần xác nhận sự kiện được phát đúng lúc, có ý nghĩa ổn định và không phụ thuộc vào cách triển khai.

| Loại kiểm thử | Điều cần xác nhận | Ví dụ |
|---|---|---|
| Domain test | Event chỉ phát khi transition nghiệp vụ thành công | OrderConfirmed không phát nếu thanh toán chưa được thu |
| Naming/semantic review | Tên mô tả sự thật đã xảy ra | PaymentCaptured không được dùng cho timeout |
| Payload contract test | Payload đúng schema và ngữ nghĩa | Money có currency, timestamp có timezone |
| Producer contract test | Producer phát đúng phiên bản công bố | OrderConfirmed v1 có đủ trường bắt buộc |
| Consumer contract test | Consumer xử lý phiên bản được hỗ trợ | Consumer bỏ qua trường tùy chọn mới |
| Idempotency test | Event trùng không tạo tác dụng phụ trùng | Một event_id chỉ cập nhật read model một lần |
| Ordering test | Event cũ không ghi đè trạng thái mới | Version 8 không ghi đè version 9 |
| Architecture test | Domain không phụ thuộc broker hoặc framework | Module Order không import Kafka client |
| Privacy test | Payload không chứa trường nhạy cảm không cần thiết | Không có credential hoặc dữ liệu thẻ |

### 13.1. Kiểm thử event chỉ phát sau transition

~~~python
def test_order_confirmed_event_is_emitted_after_valid_confirmation():
    order = make_order(status=OrderStatus.PENDING_PAYMENT)
    payment = captured_payment_for(order)

    order.confirm(payment)

    assert order.status is OrderStatus.CONFIRMED
    assert order.pending_events == [
        OrderConfirmed(order_id=order.order_id)
    ]
~~~

Với trường hợp thanh toán chưa được thu, test phải xác nhận transition bị từ chối và không có OrderConfirmed trong danh sách event.

### 13.2. Kiểm thử mapping từ domain event sang integration event

~~~python
def test_order_confirmed_maps_to_public_contract():
    event = OrderConfirmed(
        order_id=OrderId("ORD-42"),
        confirmed_at=fixed_time(),
        version=8,
    )

    payload = mapper.to_integration_event(event)

    assert payload["event_type"] == "OrderConfirmed"
    assert payload["schema_version"] == 1
    assert payload["order_id"] == "ORD-42"
    assert payload["version"] == 8
~~~

Test này kiểm tra ánh xạ tại ranh giới. Không nên để payload công khai phụ thuộc vào tên class hoặc cấu trúc nội bộ nếu chúng không thuộc schema.

### 13.3. Kiểm thử không rò rỉ chi tiết triển khai

Có thể kiểm tra schema hoặc payload không chứa các trường như:

- database_table;
- orm_entity;
- sql_query;
- broker_partition;
- provider_stack_trace;
- internal_retry_counter.

Danh sách cần dựa trên hợp đồng cụ thể. Không phải mọi metadata kỹ thuật đều bị cấm; event_id, correlation_id hoặc schema_version có thể hữu ích cho vận hành. Mục tiêu là phân biệt metadata vận chuyển với nội dung nghiệp vụ và không làm chúng trở thành phụ thuộc của consumer.

## 14. Những sai lầm thường gặp

### 14.1. Đặt tên event theo thao tác kỹ thuật

DatabaseRowUpdated hoặc KafkaMessagePublished không mô tả sự thật nghiệp vụ. Hãy xác định điều gì đã xảy ra trong miền rồi đặt tên theo điều đó.

### 14.2. Dùng event để yêu cầu hành động

ConfirmOrder là command; OrderConfirmed là event. Nếu dùng event như command, consumer có thể không biết nó đang nhận một yêu cầu có thể bị từ chối hay một sự thật đã xảy ra.

### 14.3. Phát event trước khi commit

Consumer có thể hành động dựa trên sự thật chưa được lưu. Dùng transaction outbox hoặc cơ chế đảm bảo nhất quán phù hợp.

### 14.4. Phát nguyên database row hoặc aggregate

Consumer sẽ phụ thuộc vào schema và trường nội bộ. Xây payload theo hợp đồng công khai, chỉ chứa dữ liệu cần thiết.

### 14.5. Công bố mọi domain event

Mỗi integration event tạo thêm hợp đồng và chi phí tương thích. Chỉ công bố sự kiện có nhu cầu cộng tác qua ranh giới.

### 14.6. Coi log là event

Parse log để kích hoạt quy trình làm consumer phụ thuộc vào định dạng chẩn đoán. Hãy tạo hợp đồng sự kiện riêng.

### 14.7. Coi việc gửi email thành trạng thái đơn hàng

Notification delivery có vòng đời riêng. Email thất bại không nhất thiết làm đơn hàng thay đổi trạng thái.

### 14.8. Gộp domain event và integration event

Sự kiện nội bộ có thể chứa kiểu và khái niệm không phù hợp cho consumer bên ngoài. Ánh xạ qua hợp đồng tích hợp ổn định.

### 14.9. Không quản lý schema evolution

Consumer có thể triển khai chậm hơn producer. Đổi kiểu, tên hoặc ngữ nghĩa mà không có lộ trình sẽ phá hợp đồng.

### 14.10. Cho rằng event chỉ được giao một lần

Broker và publisher có thể giao lại. Consumer cần idempotency và chính sách xử lý thứ tự.

### 14.11. Đưa quá nhiều dữ liệu vào event

Payload lớn và chứa dữ liệu không cần thiết làm tăng rủi ro bảo mật, quyền riêng tư và liên kết dữ liệu. Chỉ công bố phần consumer thực sự cần.

## 15. Quy trình thiết kế sự kiện

Khi cần thông báo cho thành phần khác, hãy thực hiện:

1. **Xác định sự thật:** điều gì đã xảy ra trong miền?
2. **Xác định chủ sở hữu:** thành phần nào có thẩm quyền ghi nhận sự thật đó?
3. **Phân biệt loại thông điệp:** đây là command, event, query, log, metric hay thông báo hạ tầng?
4. **Xác định consumer:** thành phần nào cần biết và để đưa ra quyết định gì?
5. **Đặt tên:** dùng thuật ngữ miền, thể hiện điều đã xảy ra.
6. **Thiết kế payload:** chỉ chứa định danh, dữ liệu và metadata cần thiết.
7. **Tách nội bộ và công khai:** chuyển domain event thành integration event nếu cần.
8. **Chọn thời điểm phát:** chỉ phát sau khi sự thật được ghi nhận theo hợp đồng.
9. **Bảo vệ giao nhận:** outbox, idempotency, thứ tự và dead-letter handling khi phù hợp.
10. **Quản lý schema:** phiên bản, tương thích và deprecation.
11. **Bảo vệ dữ liệu:** tối thiểu hóa payload và phân quyền consumer.
12. **Kiểm thử:** transition, schema, mapping, lặp, thứ tự và kiến trúc.

## 16. Checklist review

Trước khi chấp nhận một thông điệp hoặc event, hãy hỏi:

- [ ] Thông điệp mô tả sự thật đã xảy ra hay yêu cầu một hành động?
- [ ] Nó có ý nghĩa trong ngôn ngữ của miền?
- [ ] Thành phần sở hữu sự thật và schema đã rõ?
- [ ] Tên event có thể hiểu mà không cần biết framework hoặc broker?
- [ ] Event chỉ được phát sau khi transition thành công?
- [ ] Domain event và integration event có được phân biệt khi cần?
- [ ] Payload có chứa database row, ORM model hoặc response provider thô không?
- [ ] Trường, đơn vị, trạng thái và thời điểm có ngữ nghĩa rõ?
- [ ] Metadata nghiệp vụ và metadata vận chuyển có được phân biệt?
- [ ] Event có chứa dữ liệu nhạy cảm không cần thiết?
- [ ] Consumer có thể xử lý event trùng và sai thứ tự?
- [ ] Schema có phiên bản và chính sách tương thích?
- [ ] Log, metric và trace có bị dùng nhầm làm hợp đồng?
- [ ] Có contract test cho producer và consumer?

## 17. Ghi nhớ

- Sự kiện nghiệp vụ mô tả một sự thật có ý nghĩa trong miền đã xảy ra.
- Thông báo triển khai mô tả hoạt động hoặc trạng thái kỹ thuật của framework, worker, database, broker hoặc provider.
- Command yêu cầu hành động; event thông báo sự thật; query yêu cầu dữ liệu; log, metric và trace phục vụ quan sát hệ thống.
- Event cần có tên miền, chủ sở hữu và payload theo hợp đồng; không phát nguyên database row hoặc SDK response.
- Domain event có thể được ánh xạ thành integration event ổn định tại ranh giới.
- Event chỉ nên được phát khi sự thật đã được ghi nhận; transactional outbox giúp phối hợp state và việc phát message.
- Consumer phải xử lý giao lặp, sai thứ tự và schema evolution.
- Payload cần tối thiểu hóa dữ liệu và tránh biến chi tiết vận chuyển thành phụ thuộc nghiệp vụ.

Khi sự kiện mô tả đúng sự thật của miền và được tách khỏi thông báo triển khai, các thành phần có thể cộng tác qua hợp đồng có ý nghĩa. Nhóm có thể thay broker, framework, cách ghi log hoặc cơ chế vận hành mà không buộc các consumer nghiệp vụ phải hiểu những thay đổi đó.
