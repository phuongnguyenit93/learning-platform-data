# Xác định bên phát, bên nhận và chủ sở hữu hợp đồng sự kiện

**Chương:** Giao tiếp và sự kiện  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Giao tiếp bằng sự kiện giúp các thành phần phản ứng với điều đã xảy ra mà không cần gọi trực tiếp từng thành phần quan tâm. Một module phát sự kiện `OrderConfirmed`; các consumer có thể cập nhật báo cáo, gửi thông báo hoặc bắt đầu quy trình giao hàng. Producer không cần biết có bao nhiêu consumer, chúng nằm ở đâu hoặc được triển khai bằng công nghệ nào.

Tuy nhiên, giao tiếp qua message broker không tự động tạo ra liên kết lỏng. Nếu không rõ ai phát sự kiện, ai tiêu thụ và ai chịu trách nhiệm về ý nghĩa cùng schema của sự kiện, các nhóm có thể thay đổi payload mà không biết consumer đang dựa vào trường nào. Một sự kiện có thể bị dùng như lệnh điều khiển, chứa dữ liệu nội bộ không ổn định hoặc được phát nhiều lần mà consumer không xử lý an toàn.

Thiết kế tốt cần phân định ba vai trò: **publisher** chịu trách nhiệm công bố sự kiện và hợp đồng của sự kiện; **consumer** chịu trách nhiệm xử lý sự kiện theo nhu cầu của mình; **event contract owner** chịu trách nhiệm duy trì ý nghĩa, schema và quy tắc tương thích. Trong nhiều hệ thống, producer team là chủ sở hữu hợp đồng vì họ sở hữu sự kiện nghiệp vụ đã xảy ra, còn consumer team sở hữu handler và subscription của mình. Bài học này trình bày cách xác định các trách nhiệm đó, thiết kế hợp đồng ổn định và quản lý vòng đời sự kiện.

## 1. Phân biệt publisher, consumer và broker

Một luồng sự kiện thường có ba thành phần chính:

- **Publisher (bên phát):** thành phần công bố sự kiện khi một sự kiện nghiệp vụ hoặc kỹ thuật đã xảy ra. Publisher chịu trách nhiệm phát đúng sự kiện, đúng ngữ nghĩa và đúng schema.
- **Consumer (bên nhận):** thành phần đăng ký nhận sự kiện và thực hiện hành động thuộc trách nhiệm của nó. Consumer chịu trách nhiệm xử lý message, quản lý trạng thái riêng và bảo đảm xử lý lặp an toàn khi cần.
- **Broker hoặc event transport:** hạ tầng nhận, định tuyến, lưu giữ và chuyển message theo cấu hình. Broker hỗ trợ giao nhận nhưng không quyết định ý nghĩa nghiệp vụ của sự kiện.

Ví dụ khi đơn hàng được xác nhận:

1. Ordering là publisher của `OrderConfirmed` vì nó sở hữu vòng đời đơn hàng và biết thời điểm xác nhận đã thực sự xảy ra.
2. Billing có thể là consumer để tạo khoản phải thu.
3. Shipping có thể là consumer để chuẩn bị giao hàng.
4. Notification có thể là consumer để gửi thông báo cho khách hàng.
5. Message broker định tuyến sự kiện đến các subscription tương ứng.

Ordering không cần gọi trực tiếp Billing, Shipping và Notification. Mỗi consumer có thể phát triển và triển khai độc lập, miễn là họ tiếp tục hiểu hợp đồng `OrderConfirmed`.

## 2. Ai sở hữu hợp đồng sự kiện?

Từ “ownership” cần được phân biệt thành quyền sở hữu ngữ nghĩa, quyền sở hữu xử lý và trách nhiệm hạ tầng. Nếu không phân biệt, mọi nhóm có thể nghĩ nhóm khác chịu trách nhiệm khi schema thay đổi hoặc message bị xử lý sai.

### 2.1. Publisher sở hữu ý nghĩa sự kiện

Publisher thường là module sở hữu sự kiện nghiệp vụ. Nó quyết định:

- sự kiện nào đã xảy ra và điều kiện nào làm sự kiện đó hợp lệ;
- thời điểm phát sự kiện so với transaction nghiệp vụ;
- tên và ý nghĩa các trường do nó công bố;
- schema và chính sách tương thích;
- cách thông báo, deprecate và chuyển đổi phiên bản khi hợp đồng thay đổi.

Ví dụ, chỉ Ordering mới có thẩm quyền xác định `OrderConfirmed` nghĩa là đơn hàng đã vượt qua các kiểm tra và chuyển sang trạng thái được xác nhận. Billing không nên tự phát một sự kiện cùng tên dựa trên một truy vấn thấy `orders.status = 'confirmed'`, vì khi đó có hai nơi cùng tuyên bố sở hữu cùng một sự kiện.

Publisher không cần biết consumer cụ thể hoặc cách mỗi consumer xử lý sự kiện. Nó duy trì hợp đồng chung và công bố thay đổi có kiểm soát.

### 2.2. Consumer sở hữu cách sử dụng sự kiện

Consumer quyết định:

- có đăng ký sự kiện đó hay không;
- dữ liệu nào cần đọc và lưu vào read model riêng;
- xử lý đồng bộ hay bất đồng bộ;
- cách bảo đảm idempotency, retry và xử lý lỗi;
- cách theo dõi tiến độ, offset hoặc acknowledgement;
- cách phục hồi và replay khi cần.

Consumer không nên yêu cầu publisher thay đổi ý nghĩa sự kiện chỉ để phù hợp với cấu trúc bảng hoặc mô hình nội bộ của consumer. Nếu cần dữ liệu khác, consumer có thể gọi API được công bố, dùng một sự kiện khác hoặc yêu cầu bổ sung trường có lý do và được đánh giá tương thích.

### 2.3. Platform team sở hữu năng lực vận chuyển

Nhóm nền tảng hoặc nhóm vận hành có thể sở hữu broker, topic, cluster, schema registry, quyền truy cập, quota, retention, giám sát và khả năng khôi phục. Họ bảo đảm message được vận chuyển theo cam kết hạ tầng.

Broker không phải chủ sở hữu ngữ nghĩa. Việc broker lưu được JSON hợp lệ không chứng minh `OrderConfirmed` có ý nghĩa nghiệp vụ đúng. Trách nhiệm schema và trách nhiệm vận chuyển cần được ghi nhận riêng.

### 2.4. Ma trận trách nhiệm

| Hoạt động | Publisher / contract owner | Consumer owner | Platform / broker owner |
|---|---|---|---|
| Định nghĩa ý nghĩa sự kiện | Chịu trách nhiệm chính | Góp ý khi cần | Hỗ trợ quy ước chung |
| Định nghĩa và phát hành schema | Chịu trách nhiệm chính | Kiểm tra khả năng tương thích với nhu cầu | Quản lý registry và quy trình kỹ thuật nếu có |
| Phát sự kiện đúng thời điểm | Chịu trách nhiệm chính | Không quyết định thời điểm phát | Bảo đảm transport theo cấu hình |
| Đăng ký subscription | Cung cấp tài liệu và quyền truy cập cần thiết | Chịu trách nhiệm chính | Cấp quyền và cấu hình broker |
| Xử lý trùng lặp và retry | Công bố đặc tính giao nhận | Chịu trách nhiệm chính | Cung cấp acknowledgement, retry hoặc DLQ theo năng lực |
| Theo dõi consumer lag và lỗi handler | Có thể theo dõi chất lượng phát | Chịu trách nhiệm chính | Cung cấp metric và cảnh báo hạ tầng |
| Thay đổi không tương thích | Đề xuất, thông báo và quản lý phiên bản | Đánh giá, nâng cấp consumer | Hỗ trợ thời gian chuyển tiếp nếu cần |

Trong tổ chức nhỏ, một nhóm có thể đảm nhiệm nhiều vai trò. Dù vậy, trách nhiệm vẫn nên được nêu rõ để không có khoảng trống khi xảy ra sự cố.

## 3. Sự kiện mô tả điều đã xảy ra, không phải yêu cầu tùy tiện

Tên sự kiện thường diễn đạt ở thì quá khứ vì nó thông báo một sự thật đã xảy ra: `OrderConfirmed`, `PaymentCaptured`, `ShipmentDispatched`. Điều này giúp phân biệt event với command.

| Loại thông điệp | Ý nghĩa | Ví dụ |
|---|---|---|
| Command | Yêu cầu một thành phần thực hiện hành động | `ConfirmOrder`, `CapturePayment` |
| Event | Thông báo một sự kiện đã xảy ra | `OrderConfirmed`, `PaymentCaptured` |
| Query | Yêu cầu đọc thông tin | `GetOrderDetails`, `FindPaymentStatus` |

Command thường có một bên chịu trách nhiệm thực hiện và trả kết quả hoặc xác nhận. Event có thể có nhiều consumer độc lập; publisher không điều khiển consumer phải làm gì. Query yêu cầu dữ liệu hiện tại từ nơi sở hữu dữ liệu hoặc read model.

Không nên đặt tên event là `SendEmailNow` nếu nó thực chất là yêu cầu Notification thực hiện một hành động. Có thể dùng command `SendOrderConfirmationEmail` khi cần điều khiển một handler cụ thể; hoặc phát event `OrderConfirmed` để các consumer tự quyết định có cần gửi thông báo hay không.

Phân biệt này giúp tránh tạo ra một hệ thống event mà publisher vẫn phải biết chính xác consumer và thứ tự xử lý của chúng.

## 4. Thiết kế event contract ổn định

Một event contract cần mô tả ý nghĩa và dữ liệu mà consumer được phép dựa vào. Payload không nên là bản sao tùy tiện của một hàng database hoặc object nội bộ.

### 4.1. Chọn thông tin theo ý nghĩa nghiệp vụ

Ví dụ `OrderConfirmed` có thể công bố:

```json
{
  "event_id": "evt-01JXYZ",
  "event_type": "OrderConfirmed",
  "event_version": 1,
  "occurred_at": "2026-12-11T09:30:00Z",
  "producer": "ordering",
  "aggregate": {
    "type": "Order",
    "id": "ORD-1042",
    "version": 7
  },
  "data": {
    "order_id": "ORD-1042",
    "customer_id": "CUS-203",
    "total_amount": "1250000.00",
    "currency": "VND",
    "confirmed_at": "2026-12-11T09:29:58Z"
  }
}
```

Đây là ví dụ envelope và payload. Các trường có ý nghĩa:

- `event_id` nhận diện duy nhất một message logic để consumer có thể phát hiện giao nhận lặp.
- `event_type` cho biết loại sự kiện.
- `event_version` hoặc metadata schema xác định phiên bản hợp đồng.
- `occurred_at` là thời điểm sự kiện xảy ra theo quy ước UTC.
- `producer` giúp xác định nguồn phát và hỗ trợ vận hành.
- `aggregate.id` nhận diện thực thể nghiệp vụ liên quan.
- `aggregate.version` có thể hỗ trợ phát hiện sự kiện đến sai thứ tự nếu được định nghĩa là số phiên bản tăng theo aggregate.
- `data` chứa dữ liệu nghiệp vụ được công bố cho consumer.

Không phải mọi hệ thống cần chính xác các trường này. Hãy thống nhất một envelope phù hợp và tránh thêm metadata không có người sử dụng hoặc ý nghĩa rõ.

### 4.2. Ghi rõ đơn vị, múi giờ và quy tắc null

Các trường dữ liệu cần tránh mơ hồ:

- Số tiền phải đi cùng mã tiền tệ; dùng chuỗi decimal hoặc kiểu số có quy ước chính xác, tránh số thực nhị phân cho tiền.
- Thời điểm nên có timezone và định dạng thống nhất, thường dùng UTC.
- Trường không có giá trị cần phân biệt giữa không áp dụng, chưa biết và bị lược bỏ vì phiên bản schema.
- Trạng thái cần có miền giá trị và ý nghĩa rõ, không tái sử dụng một chuỗi cho các vòng đời khác nhau.
- ID cần có phạm vi duy nhất và quy tắc định dạng nếu consumer cần tạo liên kết.

Một consumer không nên phải đoán `amount=100` là 100 đồng hay 100.00 đơn vị tiền, hoặc `created_at` là giờ địa phương nào.

### 4.3. Tránh công bố cấu trúc nội bộ

Không nên gửi trực tiếp ORM entity, toàn bộ database row hoặc object chứa trường nội bộ. Nếu Ordering đổi cách lưu địa chỉ từ một cột thành bảng riêng, event không nên buộc consumer phải đổi theo nếu ý nghĩa địa chỉ nhận hàng không thay đổi.

Payload nên thể hiện sự kiện nghiệp vụ, không phải trạng thái lưu trữ. Chỉ đưa dữ liệu consumer cần để phản ứng độc lập. Với dữ liệu nhạy cảm, cân nhắc chỉ phát định danh và để consumer có quyền truy cập lấy chi tiết qua API được kiểm soát.

### 4.4. Phân biệt event occurrence với trạng thái hiện tại

`OrderConfirmed` mô tả một sự kiện tại một thời điểm. Nó không nhất thiết là bản chụp đầy đủ trạng thái đơn hàng hiện tại. Nếu đơn hàng sau đó bị hủy, consumer nhận event cũ vẫn cần hiểu đó là sự kiện đã xảy ra, không phải khẳng định đơn hàng hiện đang ở trạng thái confirmed.

Nếu consumer cần xây dựng trạng thái hiện tại, nó phải áp dụng chuỗi sự kiện theo thứ tự và quy tắc chuyển trạng thái, hoặc truy vấn nguồn dữ liệu có thẩm quyền. Đừng dùng một event đơn lẻ như API đọc trạng thái hiện tại trừ khi hợp đồng tuyên bố rõ đây là snapshot.

## 5. Xác định ranh giới phát và nhận trong ví dụ đơn hàng

Giả sử module Ordering sở hữu đơn hàng. Khi xác nhận thành công, nó ghi trạng thái và công bố `OrderConfirmed`.

```mermaid
flowchart LR
    ORDER["Ordering"] -->|"OrderConfirmed"| BROKER["Event broker"]
    BROKER --> BILLING["Billing consumer"]
    BROKER --> SHIPPING["Shipping consumer"]
    BROKER --> NOTICE["Notification consumer"]
    BILLING -->|"PaymentRequested / internal workflow"| PAY["Payment processing"]
```

Ordering là chủ sở hữu sự kiện vì nó quyết định lúc nào đơn hàng được xác nhận. Billing, Shipping và Notification sở hữu cách xử lý của mình. Nếu Billing cần một khoản phải thu, nó tạo dữ liệu trong miền Billing; nếu Shipping cần chuẩn bị vận chuyển, nó tạo lô giao hàng trong miền Shipping.

Consumer không nên ghi ngược vào bảng `orders` để đánh dấu trạng thái riêng của mình. Nếu cần thay đổi đơn hàng, nó phải gọi API hoặc gửi command tới Ordering theo hợp đồng tương ứng. Sự kiện là thông báo về sự thật, không trao quyền ghi vào dữ liệu của publisher.

### 5.1. Ai phát sự kiện khi một quy trình có nhiều bước?

Giả sử Ordering xác nhận đơn sau khi kiểm tra tồn kho. Nếu việc xác nhận là quyết định thuộc Ordering, module này phát `OrderConfirmed` sau khi trạng thái đơn được ghi thành công. Inventory có thể phát `StockReserved` khi nó đã giữ chỗ thành công; Ordering tiêu thụ sự kiện đó rồi quyết định có xác nhận đơn hay không.

Không nên để Inventory phát `OrderConfirmed` chỉ vì nó biết việc giữ chỗ là bước cuối trong một luồng hiện tại. Điều đó chuyển quyền sở hữu ngữ nghĩa của đơn hàng sang module không sở hữu đơn hàng.

### 5.2. Một sự kiện có nhiều consumer

Mỗi consumer nên xử lý sự kiện theo nhu cầu riêng và không phụ thuộc thứ tự chạy của consumer khác, trừ khi hợp đồng điều phối nêu rõ. Ví dụ, Notification không nên giả định Billing đã hoàn tất trước khi nó gửi email, vì broker có thể chuyển message tới hai consumer độc lập.

Nếu một quy trình yêu cầu tuần tự, hãy thể hiện bằng các event hoặc command có ý nghĩa rõ, hoặc dùng một orchestrator/saga chịu trách nhiệm điều phối. Không nên dựa vào thứ tự đăng ký consumer hoặc tốc độ xử lý tình cờ.

## 6. Quyền sở hữu schema và quản lý phiên bản

Schema là một phần của hợp đồng. Khi publisher thay đổi payload, consumer có thể bị ảnh hưởng ngay cả khi topic và event name không đổi.

### 6.1. Thay đổi thường tương thích

Một số thay đổi thường có thể tương thích nếu consumer được thiết kế đúng:

- thêm trường tùy chọn mới;
- thêm metadata không làm thay đổi ý nghĩa trường cũ;
- bổ sung một loại event mới mà consumer có thể bỏ qua theo chính sách.

Tính tương thích còn phụ thuộc định dạng và cấu hình schema registry. Consumer có thể thất bại nếu validator yêu cầu chính xác tập trường hoặc code deserialize không chấp nhận trường mới. Vì vậy, cần kiểm tra bằng schema compatibility tool và consumer contract test.

### 6.2. Thay đổi có nguy cơ phá vỡ consumer

- đổi tên hoặc xóa trường đang được sử dụng;
- đổi kiểu dữ liệu hoặc đơn vị;
- thay đổi ý nghĩa trạng thái;
- biến trường bắt buộc thành tùy chọn hoặc ngược lại;
- đổi ngữ nghĩa thời điểm phát hoặc mức độ hoàn tất;
- đổi khóa partition làm thay đổi thứ tự mà consumer đang dựa vào.

Một thay đổi schema có thể vẫn parse thành công nhưng làm thay đổi ngữ nghĩa. Ví dụ, trường `total_amount` chuyển từ tổng trước thuế sang tổng sau thuế mà vẫn là decimal. Đây là thay đổi hợp đồng không tương thích dù schema hình thức không đổi.

### 6.3. Quy trình thay đổi hợp đồng

Khi cần thay đổi:

1. Publisher mô tả lý do và các consumer có thể bị ảnh hưởng.
2. Xác định thay đổi cấu trúc hay ngữ nghĩa và mức độ tương thích.
3. Nếu có thể, thêm trường mới trước, hỗ trợ giai đoạn chuyển tiếp và deprecate trường cũ sau khi consumer đã di chuyển.
4. Nếu ngữ nghĩa thay đổi không tương thích, cân nhắc event type hoặc version mới thay vì âm thầm tái sử dụng tên cũ.
5. Consumer owner kiểm thử và xác nhận khả năng xử lý phiên bản mới.
6. Theo dõi consumer lag, lỗi deserialize và tỷ lệ xử lý trước khi loại bỏ phiên bản cũ.

Publisher là chủ sở hữu schema không có nghĩa publisher được thay đổi tùy ý. Họ chịu trách nhiệm điều phối thay đổi và duy trì cam kết với consumer đã đăng ký.

## 7. Giao nhận lặp, thứ tự và tính idempotent

Trong hệ thống phân tán, message có thể được giao lại khi consumer xử lý xong nhưng acknowledgement bị mất, consumer khởi động lại hoặc broker retry. Thiết kế cần giả định một sự kiện có thể được nhận nhiều lần trừ khi nền tảng và hợp đồng bảo đảm khác.

### 7.1. Consumer cần xử lý idempotent

Idempotency nghĩa là xử lý cùng một sự kiện nhiều lần không tạo thêm tác dụng phụ ngoài kết quả mong muốn một lần. Consumer có thể lưu `event_id` đã xử lý trong cùng transaction với thay đổi nghiệp vụ:

```python
def handle_order_confirmed(event, repository, processed_events):
    if processed_events.contains(event.event_id):
        return

    with repository.transaction():
        if processed_events.contains(event.event_id):
            return

        repository.create_receivable(
            order_id=event.data.order_id,
            amount=event.data.total_amount,
            currency=event.data.currency,
        )
        processed_events.record(event.event_id)
```

Việc kiểm tra và ghi nhận `event_id` phải được bảo vệ bởi transaction hoặc constraint duy nhất phù hợp để hai lần xử lý đồng thời không cùng tạo tác dụng phụ. Ví dụ rút gọn trên giả định repository cung cấp transaction bao trùm cả khoản phải thu và bảng processed events.

Không nên ghi nhận event đã xử lý trước khi thay đổi nghiệp vụ được commit. Nếu process crash sau khi đánh dấu nhưng trước khi tạo khoản phải thu, consumer có thể bỏ qua sự kiện và mất tác dụng phụ.

### 7.2. Thứ tự sự kiện

Broker thường chỉ bảo đảm thứ tự trong một phạm vi nhất định, chẳng hạn partition hoặc message key. Nếu các event của cùng một đơn hàng cần được xử lý theo thứ tự, publisher có thể dùng `aggregate.id` làm partition key và tăng `aggregate.version` theo mỗi thay đổi.

Consumer cần quyết định cách xử lý event đến trễ hoặc thiếu phiên bản: bỏ qua bản cũ, buffer chờ bản trước, tải lại trạng thái hiện tại hoặc đưa vào luồng đối soát. Không nên giả định thứ tự toàn cục giữa mọi đơn hàng hoặc mọi consumer.

### 7.3. Retry và dead-letter queue

Lỗi tạm thời có thể được retry với giới hạn, backoff và jitter. Lỗi schema hoặc dữ liệu không hợp lệ thường cần cách xử lý khác: đưa vào dead-letter queue, ghi nhận lý do và cảnh báo để người sở hữu hợp đồng điều tra.

Retry vô hạn có thể giữ partition, làm tăng lag hoặc lặp lại một tác dụng phụ không an toàn. Hợp đồng vận hành cần nêu chính sách retry, số lần tối đa, cách replay và ai chịu trách nhiệm xử lý message bị cách ly.

## 8. Đảm bảo sự kiện phản ánh đúng transaction nghiệp vụ

Một lỗi phổ biến là cập nhật database rồi gửi event riêng:

```python
order_repository.save(order)
event_bus.publish(OrderConfirmed(...))
```

Nếu database commit thành công nhưng process dừng trước khi publish, consumer không nhận được sự kiện. Nếu publish thành công nhưng database rollback, consumer nhận một sự kiện không phản ánh trạng thái đã commit.

Transactional outbox là một cách giải quyết phổ biến: ghi thay đổi nghiệp vụ và bản ghi sự kiện vào cùng transaction database. Một publisher nền đọc outbox và gửi message tới broker; sau khi gửi thành công, nó đánh dấu bản ghi đã được chuyển tiếp.

```python
def confirm_order(order_id, repository, outbox):
    with repository.transaction():
        order = repository.get(order_id)
        order.confirm()
        repository.save(order)

        outbox.add(
            event_type="OrderConfirmed",
            aggregate_id=order.id,
            payload={
                "order_id": order.id,
                "customer_id": order.customer_id,
                "total_amount": str(order.total_amount),
                "currency": order.currency,
            },
        )
```

Outbox publisher có thể gửi lại cùng bản ghi nếu không biết broker đã nhận message trước khi process gặp lỗi. Vì vậy consumer vẫn cần idempotency. Outbox giảm nguy cơ lệch giữa commit database và publish, nhưng không tạo ra giao nhận exactly-once xuyên suốt mọi hệ thống.

## 9. Quyền riêng tư và dữ liệu trong sự kiện

Event có thể được lưu giữ, sao chép sang nhiều consumer, replay hoặc chuyển tới môi trường phân tích. Vì vậy, publisher cần xem xét dữ liệu nào thực sự cần công bố.

- Chỉ đưa dữ liệu cần thiết cho mục đích sự kiện.
- Tránh gửi mật khẩu, token, secret hoặc dữ liệu nhạy cảm không cần thiết.
- Dùng định danh tham chiếu nếu consumer có quyền có thể lấy chi tiết qua API được kiểm soát.
- Xác định retention và quyền truy cập cho topic, schema registry, log và dead-letter queue.
- Cân nhắc yêu cầu xóa hoặc hạn chế dữ liệu cá nhân khi message đã được sao chép sang nhiều hệ thống.
- Không ghi toàn bộ payload nhạy cảm vào log chỉ để hỗ trợ debug.

Consumer chịu trách nhiệm bảo vệ dữ liệu sau khi nhận. Publisher chịu trách nhiệm không công bố quá mức và ghi rõ phân loại dữ liệu trong hợp đồng.

## 10. Kiểm thử và quan sát hợp đồng sự kiện

Một hệ thống event-driven cần kiểm tra cả ý nghĩa payload và hành vi giao nhận.

### 10.1. Publisher contract test

Kiểm tra publisher:

- phát đúng event type khi điều kiện nghiệp vụ đã xảy ra;
- không phát khi transaction nghiệp vụ thất bại;
- payload có trường bắt buộc, đúng kiểu, đơn vị và timestamp;
- event ID duy nhất cho mỗi event occurrence;
- schema tương thích với phiên bản được hỗ trợ.

### 10.2. Consumer contract test

Kiểm tra consumer:

- có thể deserialize schema đã công bố;
- chỉ phụ thuộc vào các trường và ngữ nghĩa được cam kết;
- xử lý event lặp mà không tạo tác dụng phụ trùng;
- xử lý event cũ, mới hoặc đến sai thứ tự theo chính sách;
- phân loại lỗi tạm thời và lỗi không thể retry;
- không giả định consumer khác đã xử lý trước.

### 10.3. Schema compatibility test

Đưa schema vào registry hoặc pipeline kiểm tra để phát hiện thay đổi phá vỡ consumer. Schema test cần đi cùng test ngữ nghĩa, vì một trường có thể giữ nguyên kiểu nhưng đổi đơn vị hoặc ý nghĩa.

### 10.4. Observability

Theo dõi các chỉ số:

- số lượng event được phát và tỷ lệ publish thất bại;
- consumer lag và độ trễ từ `occurred_at` đến thời điểm xử lý;
- tỷ lệ deserialize hoặc schema validation lỗi;
- số lần retry, dead-letter và replay;
- tỷ lệ duplicate event được phát hiện;
- lỗi xử lý theo event type và consumer.

Sử dụng `event_id`, `correlation_id` hoặc `causation_id` để liên kết log và trace qua nhiều thành phần. Tránh đưa dữ liệu nhạy cảm vào các trường correlation hoặc log.

## 11. Những sai lầm thường gặp khi phân định ownership

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Consumer tự định nghĩa lại ý nghĩa event | Các consumer diễn giải khác nhau | Publisher công bố ngữ nghĩa và ví dụ chuẩn |
| Không có owner cho schema | Không ai điều phối thay đổi hoặc xử lý vi phạm | Ghi owner và quy trình versioning |
| Publisher biết và gọi từng consumer | Tạo phụ thuộc trực tiếp và điều phối cứng | Phát event theo sự kiện đã xảy ra; consumer tự đăng ký |
| Event sao chép toàn bộ database row | Schema nội bộ bị lộ và khó thay đổi | Công bố payload theo ngữ nghĩa nghiệp vụ |
| Dùng event như command tùy tiện | Publisher vẫn điều khiển consumer và thứ tự xử lý | Phân biệt command, event và query |
| Giả định broker giao đúng một lần | Tác dụng phụ bị lặp khi retry | Consumer idempotent và theo dõi event ID |
| Thay đổi ý nghĩa nhưng giữ nguyên schema | Consumer vẫn parse nhưng xử lý sai | Xem thay đổi ngữ nghĩa là thay đổi hợp đồng |
| Dùng một topic chung không có quy ước | Khó phân quyền, version và quan sát | Xác định ownership, naming và subscription rõ |

## 12. Quy trình xác định publisher, consumer và contract owner

Khi thiết kế một sự kiện mới, thực hiện các bước sau:

1. **Xác định sự kiện nghiệp vụ.** Viết rõ điều gì đã xảy ra, điều kiện nào làm nó đúng và module nào có thẩm quyền xác nhận.
2. **Chọn publisher.** Giao trách nhiệm phát cho module sở hữu sự kiện và transaction làm phát sinh sự kiện.
3. **Liệt kê consumer theo nhu cầu.** Mỗi consumer cần làm gì khi sự kiện xảy ra? Có thật sự cần event này hay nên dùng query/command khác?
4. **Chỉ định contract owner.** Ghi rõ nhóm chịu trách nhiệm ngữ nghĩa, schema, versioning và thông báo thay đổi.
5. **Thiết kế envelope và payload.** Định nghĩa ID, timestamp, aggregate/version, dữ liệu nghiệp vụ, đơn vị và quy tắc null.
6. **Xác định giao nhận.** Chọn partition key, delivery semantics, retry, idempotency, ordering, retention và DLQ phù hợp.
7. **Bảo đảm phát sự kiện nhất quán.** Chọn outbox hoặc cơ chế tương đương nếu cần đồng bộ commit và publish.
8. **Viết kiểm thử hợp đồng.** Kiểm tra publisher, consumer và schema compatibility trước khi phát hành.
9. **Công bố và quan sát.** Tài liệu hóa owner, consumer đã đăng ký, chỉ số vận hành và quy trình deprecation.

Một bản ghi ownership tối thiểu có thể gồm: event type, mô tả ngữ nghĩa, publisher/owner, schema location và version, consumer đã đăng ký, kênh hỗ trợ, chính sách tương thích, retention và ngày rà soát. Mục đích là để một nhóm biết cần liên hệ ai trước khi thay đổi.

## 13. Kết luận

Giao tiếp bằng sự kiện giảm phụ thuộc gọi trực tiếp khi publisher và consumer được tách qua một hợp đồng rõ ràng. Publisher sở hữu sự kiện và chịu trách nhiệm về ý nghĩa cùng schema; consumer sở hữu subscription, handler, idempotency và cách xử lý; platform owner chịu trách nhiệm năng lực vận chuyển. Các vai trò có thể nằm trong cùng một nhóm, nhưng trách nhiệm cần được xác định.

Hãy đặt tên event theo sự kiện đã xảy ra, công bố payload theo ngôn ngữ nghiệp vụ, ghi rõ đơn vị và trạng thái, quản lý schema như một API và kiểm thử khả năng tương thích. Kết hợp outbox, retry có giới hạn, consumer idempotent và quan sát vận hành để message phản ánh đúng sự thật nghiệp vụ ngay cả khi hệ thống phân tán gặp lỗi. Khi quyền sở hữu và hợp đồng rõ ràng, mỗi producer và consumer có thể thay đổi nội bộ với ít tác động dây chuyền hơn.
