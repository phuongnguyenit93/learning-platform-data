# Chọn dữ liệu sự kiện đủ dùng mà không công khai toàn bộ nội bộ

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao payload của event là một phần hợp đồng giữa producer và consumer.
- Chọn dữ liệu tối thiểu nhưng vẫn đủ để consumer thực hiện đúng trách nhiệm.
- Phân biệt event chỉ mang định danh với event mang snapshot dữ liệu tại thời điểm phát sinh.
- Phân biệt domain event nội bộ với integration event công khai qua ranh giới.
- Tránh làm lộ cấu trúc aggregate, mô hình lưu trữ, dữ liệu cá nhân và chi tiết triển khai.
- Thiết kế schema có khả năng tiến hóa và kiểm thử hợp đồng event với nhiều consumer.

## 1. Payload sự kiện là hợp đồng cộng tác

Event (sự kiện) thông báo rằng một điều gì đó đã xảy ra. Producer phát event sau khi một sự kiện nghiệp vụ hoặc kỹ thuật được ghi nhận; consumer nhận thông tin đó để cập nhật trạng thái, gửi thông báo, tạo báo cáo hoặc kích hoạt một quy trình khác.

Khi event đi qua ranh giới module, tiến trình hoặc hệ thống, payload trở thành một phần của hợp đồng cộng tác. Consumer dựa vào tên event, trường dữ liệu, kiểu dữ liệu và ngữ nghĩa của chúng để quyết định hành động. Nếu payload thay đổi theo cấu trúc nội bộ của producer, các consumer sẽ bị kéo theo mỗi lần producer tái cấu trúc.

Ví dụ, một aggregate đơn hàng có thể chứa:

- Thông tin người mua, địa chỉ giao hàng và ghi chú riêng.
- Các dòng hàng, giá, chiết khấu và quy tắc tính thuế.
- Trạng thái thanh toán, mã tham chiếu của cổng thanh toán.
- Kết quả kiểm tra gian lận và dữ liệu phục vụ vận hành.
- Lịch sử thay đổi, metadata lưu trữ và các trường kỹ thuật.

Khi đơn hàng được xác nhận, consumer gửi email có thể chỉ cần mã đơn, tên hiển thị của người nhận, ngôn ngữ và thông tin tóm tắt cần đưa vào thư. Consumer kho vận có thể cần địa chỉ giao hàng và các dòng hàng phải chuẩn bị. Không consumer nào mặc nhiên cần toàn bộ aggregate hoặc mọi trường đang có trong database.

Thiết kế payload cần cân bằng hai yêu cầu:

- **Đủ dùng:** consumer có đủ thông tin để thực hiện trách nhiệm theo hợp đồng mà không phải đoán hoặc phụ thuộc vào truy vấn không được bảo đảm.
- **Giới hạn công khai:** producer chỉ tiết lộ những dữ liệu cần thiết, có ngữ nghĩa ổn định và được phép chia sẻ qua ranh giới đó.

Payload quá ít có thể buộc consumer gọi ngược producer nhiều lần hoặc tạo ra race giữa thời điểm phát event và thời điểm truy vấn. Payload quá nhiều làm tăng coupling, rủi ro riêng tư, kích thước message và chi phí tiến hóa schema.

## 2. Phân biệt domain event và integration event

Không phải mọi event nội bộ đều nên được phát nguyên trạng ra hệ thống khác.

### 2.1. Domain event

Domain event mô tả một sự kiện có ý nghĩa trong mô hình nghiệp vụ của một domain hoặc aggregate. Nó có thể chứa kiểu dữ liệu giàu ngữ nghĩa, value object hoặc tham chiếu đến entity nội bộ để phục vụ quy trình trong cùng domain.

Ví dụ:

~~~ts
type OrderLine = {
  productId: string;
  quantity: number;
  unitPrice: Money;
};

class OrderConfirmed {
  constructor(
    readonly order: Order,
    readonly confirmedBy: UserId,
  ) {}
}
~~~

Domain event có thể tham chiếu aggregate hoặc các kiểu domain nội bộ nếu consumer nằm trong cùng ranh giới và được phép hiểu mô hình đó. Tuy nhiên, điều này không có nghĩa payload đó phù hợp để serialize thành message công khai.

### 2.2. Integration event

Integration event được thiết kế để truyền thông tin qua ranh giới module hoặc hệ thống. Nó cần có schema và ngữ nghĩa độc lập với cấu trúc nội bộ của producer.

Ví dụ:

~~~ts
type OrderConfirmedV1 = {
  eventId: string;
  eventType: "sales.order-confirmed";
  schemaVersion: 1;
  occurredAt: string;
  orderId: string;
  customerReference: string;
  currency: string;
  totalMinorUnits: string;
};
~~~

Integration event mô tả sự kiện đã xảy ra và dữ liệu cần thiết cho consumer. Nó không cần mang toàn bộ object Order, database row hoặc entity ORM.

### 2.3. Chuyển đổi tại ranh giới

Một cách tổ chức thường gặp:

~~~mermaid
flowchart LR
    A[Order aggregate] --> B[Domain event]
    B --> C[Event mapper]
    C --> D[Integration event contract]
    D --> E[Message broker]
    E --> F[Consumer A]
    E --> G[Consumer B]
~~~

Mapper chuyển từ ngôn ngữ và cấu trúc domain sang hợp đồng tích hợp. Khi aggregate thay đổi trường nội bộ, mapper có thể được cập nhật mà consumer vẫn nhận schema ổn định.

Ranh giới chuyển đổi cũng là nơi kiểm tra quyền chia sẻ dữ liệu, chuẩn hóa định dạng, gắn phiên bản schema và loại bỏ thông tin không cần thiết.

## 3. Chọn dữ liệu theo trách nhiệm của consumer

Không nên bắt đầu bằng câu hỏi “aggregate có những trường nào?”. Hãy bắt đầu bằng “consumer cần biết điều gì để thực hiện đúng công việc của nó?”.

### 3.1. Liệt kê consumer và hành động

Giả sử event OrderConfirmed được dùng bởi ba consumer:

| Consumer | Hành động | Dữ liệu có thể cần |
| --- | --- | --- |
| Notification | Gửi xác nhận đơn hàng. | Mã đơn, thông tin liên hệ được phép dùng, ngôn ngữ, tổng tiền và currency nếu thư cần hiển thị. |
| Fulfillment | Chuẩn bị và giao hàng. | Mã đơn, địa chỉ giao hàng, dòng hàng, số lượng và yêu cầu vận chuyển. |
| Analytics | Tổng hợp số liệu bán hàng. | Mã đơn, thời điểm xác nhận, tổng tiền, currency, kênh bán và nhóm sản phẩm ở mức được phép. |

Các consumer có thể có nhu cầu khác nhau. Một payload chung có thể chứa phần giao nhau đủ dùng cho nhiều bên, nhưng không nên biến thành bản sao đầy đủ của aggregate chỉ để đáp ứng một consumer đặc biệt.

Nếu nhu cầu khác nhau đáng kể, cân nhắc:

- Một integration event có dữ liệu cốt lõi ổn định và các event chuyên biệt cho từng capability.
- Một event công khai kèm định danh để consumer được cấp quyền truy vấn dữ liệu bổ sung.
- Các projection hoặc message riêng theo consumer khi quyền truy cập và ngữ nghĩa thực sự khác nhau.

Không nên tạo một event riêng cho mọi màn hình hoặc từng consumer nếu dữ liệu và ngữ nghĩa giống nhau. Số lượng schema cũng là chi phí cần quản lý.

### 3.2. Chỉ đưa trường cần thiết vào hợp đồng

Một event gửi xác nhận đơn hàng có thể trông như sau:

~~~json
{
  "eventId": "evt_01J8M4",
  "eventType": "sales.order-confirmed",
  "schemaVersion": 1,
  "occurredAt": "2026-12-11T09:30:00Z",
  "orderId": "ord_7421",
  "customerReference": "cus_318",
  "locale": "vi-VN",
  "total": {
    "minorUnits": "1250000",
    "currency": "VND"
  }
}
~~~

Payload trên có thể đủ cho một consumer gửi thông báo đơn giản. Nếu thư cần tên người nhận hoặc địa chỉ email, cần quyết định liệu event có nên mang dữ liệu đó hay consumer nên lấy từ một capability được cấp quyền. Không có câu trả lời chung cho mọi hệ thống; lựa chọn phải dựa trên quyền truy cập, nhu cầu gửi thông báo, độ trễ và yêu cầu lưu giữ dữ liệu.

Event không bao gồm:

- Toàn bộ entity khách hàng và đơn hàng.
- Token thanh toán hoặc thông tin xác thực.
- Kết quả chấm điểm gian lận nội bộ.
- Ghi chú riêng của nhân viên.
- Trường database, khóa ngoại hoặc metadata ORM.
- Các cờ tạm thời chỉ phục vụ thuật toán triển khai.

Đây là một hợp đồng có chủ đích. Consumer biết điều gì đã xảy ra và nhận các dữ liệu được công bố, không được mặc định có quyền truy cập mọi thông tin producer đang lưu.

## 4. Chọn giữa ID và snapshot dữ liệu

Một quyết định quan trọng là event chỉ mang định danh để consumer truy vấn thêm, hay mang một snapshot của dữ liệu tại thời điểm sự kiện xảy ra.

### 4.1. Chỉ gửi định danh

Ví dụ:

~~~json
{
  "eventType": "sales.order-confirmed",
  "schemaVersion": 1,
  "eventId": "evt_01J8M4",
  "orderId": "ord_7421"
}
~~~

Consumer dùng orderId để gọi API hoặc truy vấn một read model được công bố.

Ưu điểm:

- Payload nhỏ.
- Giảm dữ liệu được sao chép vào broker và log.
- Producer có thể kiểm soát quyền truy cập khi consumer truy vấn.
- Không cần công bố nhiều trường nếu consumer chỉ cần một số ít.

Đánh đổi:

- Consumer phụ thuộc vào API hoặc capability truy vấn của producer.
- Producer phải còn khả năng trả dữ liệu khi consumer xử lý event.
- Trạng thái có thể đã thay đổi sau thời điểm event xảy ra.
- Consumer có thể không tái tạo được chính xác điều kiện tại thời điểm sự kiện.
- Một lần xử lý có thể cần thêm network call, tạo độ trễ và điểm lỗi.

ID-only phù hợp khi consumer cần trạng thái hiện tại, dữ liệu lớn hoặc dữ liệu nhạy cảm không nên nhân bản. Cần định nghĩa API truy vấn, authorization, consistency và thời gian dữ liệu còn khả dụng.

### 4.2. Gửi snapshot đủ dùng

Snapshot mang những giá trị consumer cần tại thời điểm event xảy ra:

~~~json
{
  "eventType": "sales.order-confirmed",
  "schemaVersion": 1,
  "eventId": "evt_01J8M4",
  "orderId": "ord_7421",
  "confirmedAt": "2026-12-11T09:30:00Z",
  "currency": "VND",
  "totalMinorUnits": "1250000"
}
~~~

Ưu điểm:

- Consumer có thể xử lý mà không phải truy vấn ngược producer.
- Giữ lại giá trị đã có tại thời điểm phát sinh event.
- Giảm phụ thuộc vào trạng thái hiện tại của producer.
- Hỗ trợ replay và xử lý bất đồng bộ tốt hơn nếu payload đủ thông tin.

Đánh đổi:

- Dữ liệu được sao chép và có thể tồn tại lâu trong broker, log, dead-letter queue hoặc hệ thống consumer.
- Payload lớn hơn và schema cần được quản lý.
- Consumer có thể dựa vào snapshot cũ khi thực sự cần trạng thái hiện tại.
- Producer phải xác định rõ snapshot nào được cam kết và thời điểm snapshot được tạo.

Snapshot phù hợp khi consumer cần sự thật tại thời điểm event xảy ra, chẳng hạn giá đã chốt khi đơn hàng được xác nhận. Nếu consumer cần giá hiện tại, snapshot có thể không phải nguồn phù hợp.

### 4.3. Kết hợp ID và snapshot

Trong nhiều hệ thống, lựa chọn tốt là mang ID cùng một tập trường snapshot tối thiểu. ID dùng để truy vết hoặc lấy chi tiết khi cần; snapshot cung cấp những dữ liệu quan trọng để consumer xử lý đúng sự kiện lịch sử.

Ví dụ, event xác nhận đơn hàng có thể mang orderId, confirmedAt, currency và totalAtConfirmation. Consumer không phải gọi lại producer chỉ để biết số tiền đã chốt, nhưng vẫn có thể truy vấn chi tiết nếu được cấp quyền và có nhu cầu.

Không nên đưa toàn bộ dữ liệu vào event chỉ vì có ID. Mỗi trường cần có lý do gắn với trách nhiệm consumer hoặc khả năng truy vết được công bố.

## 5. Event là sự thật tại thời điểm xảy ra, không phải bản sao trạng thái hiện tại

Một event thường biểu diễn một sự kiện đã xảy ra trong quá khứ. Ngữ nghĩa thời gian phải rõ để consumer không nhầm dữ liệu tại thời điểm phát sinh với dữ liệu hiện tại.

Ví dụ, OrderConfirmed có thể mang:

- totalAtConfirmation: tổng tiền được chốt khi đơn được xác nhận.
- confirmedAt: thời điểm xác nhận.
- customerReference: định danh khách hàng tại hệ thống producer.

Nếu khách hàng đổi tên hoặc đơn hàng được điều chỉnh sau đó, event cũ vẫn cần phản ánh sự thật đã xảy ra. Consumer phân tích doanh thu lịch sử không nên truy vấn lại tổng tiền hiện tại rồi thay thế giá trị đã chốt.

Ngược lại, consumer gửi thông báo nhắc giao hàng có thể cần địa chỉ hiện tại theo chính sách cập nhật của khách hàng. Khi đó, nó có thể dùng ID để lấy thông tin mới nhất từ capability phù hợp. Cần xác định rõ nghiệp vụ cần snapshot lịch sử hay trạng thái hiện tại.

Tránh tên trường mơ hồ như total, date hoặc status nếu chúng có thể được hiểu theo nhiều thời điểm. Tên như totalAtConfirmation, occurredAt, statusAtDispatch làm ngữ nghĩa rõ hơn khi cần.

## 6. Không công khai cấu trúc nội bộ của producer

Payload công khai nên mô tả ngôn ngữ nghiệp vụ hoặc capability mà consumer cần, thay vì phản ánh trực tiếp cấu trúc lưu trữ.

### 6.1. Tránh serialize toàn bộ aggregate

Một cách làm có vẻ tiện:

~~~ts
await eventBus.publish({
  type: "OrderConfirmed",
  payload: order
});
~~~

Điều này có thể làm lộ:

- Các thuộc tính private hoặc chỉ phục vụ logic nội bộ.
- Quan hệ entity và cấu trúc object lồng sâu.
- Trường ORM, navigation properties hoặc metadata database.
- Các trạng thái trung gian không có ý nghĩa với consumer.
- Thông tin có thể bị thêm vào aggregate trong tương lai mà không qua review hợp đồng event.

Serialize trực tiếp aggregate cũng khiến schema message thay đổi theo mỗi lần refactor model. Một thay đổi nội bộ như đổi tên customer thành buyerProfile có thể làm consumer hỏng dù nghiệp vụ không đổi.

### 6.2. Tạo integration event riêng

Hãy định nghĩa một kiểu message có mục đích rõ:

~~~ts
type OrderConfirmedIntegrationEvent = {
  eventId: string;
  eventType: "sales.order-confirmed";
  schemaVersion: 1;
  occurredAt: string;
  orderId: string;
  totalAtConfirmation: {
    minorUnits: string;
    currency: string;
  };
};

function toIntegrationEvent(
  order: Order,
  eventId: string,
  occurredAt: Date,
): OrderConfirmedIntegrationEvent {
  return {
    eventId,
    eventType: "sales.order-confirmed",
    schemaVersion: 1,
    occurredAt: occurredAt.toISOString(),
    orderId: order.id,
    totalAtConfirmation: {
      minorUnits: order.total.minorUnits.toString(),
      currency: order.total.currency,
    },
  };
}
~~~

Mapper là nơi lựa chọn rõ trường nào được công khai. Khi aggregate thay đổi, nhóm chỉ cần cập nhật mapper nếu ngữ nghĩa integration event vẫn giữ nguyên.

### 6.3. Không để lộ tên bảng và quan hệ lưu trữ

Các trường như orders_v2_row_id, customer_fk, payment_join_key hoặc is_deleted_flag phản ánh schema lưu trữ. Consumer không nên phải biết chúng để xử lý nghiệp vụ.

Dùng định danh và thuật ngữ có ý nghĩa trong hợp đồng, chẳng hạn orderId, customerReference, cancelledAt. Nếu database thay đổi, producer có thể giữ nguyên message contract.

## 7. Giới hạn dữ liệu cá nhân và dữ liệu nhạy cảm

Event có thể được lưu trong broker, log, trace, dead-letter queue, hệ thống analytics và bản sao của consumer. Một trường được đưa vào payload có thể tồn tại ở nhiều nơi và lâu hơn vòng đời của bản ghi gốc.

Trước khi công bố dữ liệu, hãy hỏi:

- Consumer nào thực sự cần trường này?
- Mục đích xử lý có thể đạt được bằng ID hoặc dữ liệu đã giảm định danh không?
- Dữ liệu có chứa thông tin cá nhân, bí mật xác thực, thông tin thanh toán hoặc dữ liệu nội bộ hạn chế không?
- Consumer và hệ thống trung gian có quyền nhận, lưu và xử lý dữ liệu đó không?
- Thời hạn lưu giữ, xóa, mã hóa và audit có được xác định không?
- Khi cần xóa hoặc sửa dữ liệu, các bản sao trong event store và hệ thống consumer được xử lý thế nào?

### 7.1. Tránh đưa bí mật vào event

Không đưa password, access token, refresh token, API key, session secret hoặc thông tin xác thực thanh toán vào message. Nếu consumer cần thực hiện hành động với một tài nguyên được bảo vệ, truyền một reference có kiểm soát và để consumer lấy quyền truy cập qua cơ chế xác thực riêng.

### 7.2. Chỉ chia sẻ PII khi có mục đích rõ

Email, số điện thoại, địa chỉ nhà và tên đầy đủ là dữ liệu có thể nhận diện cá nhân. Một consumer có thể cần email để gửi thông báo, nhưng consumer analytics có thể chỉ cần customer ID đã được pseudonymize hoặc một nhóm phân loại.

Không nên phát một event duy nhất chứa tất cả PII rồi dựa vào từng consumer để tự bỏ trường không cần. Dữ liệu đã đi qua broker và log thì việc thu hồi bản sao khó hơn.

### 7.3. Tách quyền truy cập khỏi khả năng đọc message

Một consumer có thể nhận được event không có nghĩa nó được quyền truy cập mọi dữ liệu mà event tham chiếu. API truy vấn bổ sung cần xác thực và authorization theo tenant, mục đích và vai trò. ID khó đoán không thay thế kiểm soát truy cập.

### 7.4. Giảm dữ liệu và giới hạn lưu giữ

Nếu consumer chỉ cần một kết quả như isEligible, không nhất thiết phải phát toàn bộ dữ liệu dùng để tính eligibility. Nếu chỉ cần phân tích theo vùng, có thể dùng mã vùng hoặc nhóm địa lý thay vì địa chỉ chi tiết.

Giảm dữ liệu trong event làm giảm tác động khi log hoặc bản sao bị truy cập trái phép, đồng thời giúp consumer không vô tình phụ thuộc vào thông tin riêng tư.

## 8. Schema event cần tiến hóa có kiểm soát

Integration event có thể được nhiều consumer sử dụng ở các phiên bản triển khai khác nhau. Producer và consumer không nhất thiết được deploy cùng lúc. Vì vậy, thay đổi schema cần có chính sách tương thích.

### 8.1. Các thay đổi thường dễ tương thích hơn

- Thêm trường tùy chọn mà consumer cũ có thể bỏ qua.
- Thêm một event type mới mà consumer không đăng ký không bị ảnh hưởng.
- Thêm metadata không làm đổi ngữ nghĩa các trường hiện có.
- Mở rộng enum chỉ khi consumer được thiết kế để xử lý giá trị chưa biết.

Ngay cả thay đổi thêm trường cũng cần xem serializer, schema registry và consumer có từ chối trường không nhận diện hay không.

### 8.2. Các thay đổi có nguy cơ phá hợp đồng

- Xóa hoặc đổi tên trường bắt buộc.
- Đổi kiểu dữ liệu hoặc đơn vị.
- Đổi ngữ nghĩa của trường nhưng giữ nguyên tên.
- Chuyển từ snapshot sang ID-only mà không bảo đảm API truy vấn tương đương.
- Đổi timezone, quy tắc làm tròn hoặc ý nghĩa null.
- Thêm enum value nhưng consumer cũ giả định chỉ có danh sách đóng.

Nếu cần thay đổi không tương thích, cân nhắc version mới hoặc event type mới, lộ trình chuyển consumer và thời gian hỗ trợ phiên bản cũ.

### 8.3. Trường tùy chọn phải có ý nghĩa rõ

Trường tùy chọn không nên được dùng để che giấu một thay đổi ngữ nghĩa. Nếu shippingAddress có thể vắng mặt vì đơn hàng chưa yêu cầu giao hàng, hãy ghi rõ điều đó. Nếu trường vắng mặt vì producer không còn cung cấp dữ liệu, đó là thay đổi hợp đồng khác.

Phân biệt:

- Trường không xuất hiện: producer không cung cấp hoặc schema không yêu cầu trường đó.
- null: producer xác nhận không có giá trị theo ngữ nghĩa đã định nghĩa.
- Chuỗi rỗng hoặc số 0: một giá trị cụ thể, không tự động tương đương với thiếu hoặc null.

## 9. Metadata giúp consumer xử lý và truy vết

Ngoài dữ liệu nghiệp vụ, event thường cần metadata để định danh, sắp xếp và truy vết. Metadata cũng phải được giới hạn ở những trường có mục đích rõ.

Các trường thường hữu ích:

| Trường | Mục đích |
| --- | --- |
| eventId | Định danh duy nhất để deduplicate và truy vết. |
| eventType | Phân biệt loại sự kiện theo tên ổn định. |
| schemaVersion | Xác định phiên bản schema hoặc contract. |
| occurredAt | Thời điểm sự kiện nghiệp vụ xảy ra. |
| publishedAt | Thời điểm producer phát message nếu khác thời điểm xảy ra. |
| correlationId | Liên kết các bước trong cùng một quy trình. |
| causationId | Chỉ ra command hoặc event dẫn đến sự kiện này. |
| aggregateId | Định danh aggregate khi consumer cần liên kết hoặc phân vùng. |

Không nên đưa toàn bộ request headers, access token, stack trace hoặc object context vào metadata. Trace context nên được truyền qua cơ chế quan sát phù hợp và loại bỏ thông tin bí mật.

occurredAt và publishedAt không giống nhau. Một sự kiện có thể xảy ra lúc transaction commit nhưng chỉ được phát sau khi outbox worker xử lý. Consumer cần biết thời điểm nào phục vụ nghiệp vụ và thời điểm nào phục vụ đo độ trễ.

## 10. Kích thước payload và hiệu năng

Payload lớn làm tăng chi phí serialize, truyền mạng, lưu trữ, replication và xử lý lại. Nếu event chứa cả tài liệu lớn, hình ảnh hoặc toàn bộ danh sách chi tiết, broker có thể đạt giới hạn kích thước message hoặc làm tăng độ trễ.

Các cách xử lý:

- Chỉ đưa dữ liệu cần thiết vào payload.
- Với nội dung lớn, lưu ở object storage và phát reference có kiểm soát.
- Chia message theo đơn vị nghiệp vụ phù hợp nếu consumer có thể xử lý từng phần.
- Tránh lặp dữ liệu bất biến lớn trong mọi event nếu có một capability tra cứu phù hợp.
- Đặt giới hạn kích thước và đo payload thực tế trong môi trường production.

Nếu dùng reference đến tệp hoặc object, hợp đồng cần xác định thời hạn khả dụng, quyền truy cập, checksum/version và hành vi khi object không còn tồn tại. Reference không có lifecycle rõ chỉ chuyển vấn đề payload lớn thành lỗi truy cập dữ liệu về sau.

## 11. Thứ tự, tính đầy đủ và thời điểm phát event

Payload đủ trường vẫn có thể không đủ để consumer xử lý đúng nếu event được phát sai thời điểm hoặc thiếu bảo đảm về thứ tự.

### 11.1. Phát sau khi nghiệp vụ được commit

Nếu event tuyên bố OrderConfirmed, consumer thường kỳ vọng đơn hàng đã ở trạng thái xác nhận theo hợp đồng. Phát event trước khi transaction commit có thể khiến consumer truy vấn không thấy dữ liệu hoặc nhận một sự kiện cho thao tác cuối cùng bị rollback.

Transactional outbox thường được dùng để ghi thay đổi nghiệp vụ và bản ghi event trong cùng transaction. Một worker phát message sau commit. Consumer vẫn cần idempotency vì việc gửi lại có thể xảy ra.

### 11.2. Không giả định broker bảo đảm thứ tự toàn cục

Một broker có thể chỉ bảo đảm thứ tự trong một partition hoặc theo một key. Nếu thứ tự theo đơn hàng là quan trọng, cần dùng orderId làm partition/ordering key theo khả năng nền tảng và thiết kế consumer chịu được message đến trễ hoặc trùng lặp.

### 11.3. Payload phải đủ để diễn giải sự kiện độc lập

Nếu event chỉ mang status = "3", consumer cần biết mã 3 có nghĩa gì và có thay đổi theo phiên bản không. Dùng event type và trạng thái có ngữ nghĩa rõ. Nếu trạng thái phụ thuộc vào một bảng nội bộ, chuyển đổi sang thuật ngữ công khai tại mapper.

## 12. Kịch bản thiết kế: đơn hàng được xác nhận

Một đơn hàng có thể chứa hàng chục trường nội bộ. Ba consumer cần dữ liệu khác nhau:

- Notification gửi email xác nhận.
- Fulfillment tạo yêu cầu chuẩn bị hàng.
- Analytics ghi nhận doanh thu tại thời điểm xác nhận.

Hãy xác định hợp đồng theo từng câu hỏi:

1. **Điều gì đã xảy ra?** Đơn hàng đã được xác nhận, không chỉ được cập nhật một trường trạng thái.
2. **Consumer nào cần biết?** Notification, Fulfillment và Analytics có trách nhiệm riêng.
3. **Dữ liệu chung nào đủ dùng?** eventId, orderId, occurredAt, currency và tổng tiền tại thời điểm xác nhận.
4. **Dữ liệu riêng nào cần thêm?** Fulfillment có thể cần địa chỉ giao và dòng hàng; Notification có thể cần thông tin liên hệ nếu không có capability truy vấn phù hợp.
5. **Dữ liệu nào không công khai?** Token thanh toán, fraud score, ghi chú nhân viên, internal database IDs và lịch sử thao tác.
6. **Snapshot hay ID?** Tổng tiền tại thời điểm xác nhận cần snapshot cho Analytics; thông tin liên hệ hiện tại có thể được truy vấn theo quyền của Notification.
7. **Khi nào phát?** Sau khi trạng thái xác nhận được commit.
8. **Xử lý lặp thế nào?** Consumer dùng eventId hoặc khóa nghiệp vụ để tránh gửi email hoặc tạo lệnh fulfillment trùng.
9. **Schema tiến hóa ra sao?** Trường mới được thêm theo cách tương thích; thay đổi đơn vị hoặc ngữ nghĩa cần version và kế hoạch chuyển consumer.

Không nhất thiết phải có một payload chứa mọi trường cho cả ba consumer. Có thể phát một event cốt lõi và một event chuyên biệt cho fulfillment nếu dữ liệu giao hàng có quyền truy cập hoặc vòng đời riêng. Quyết định này cần dựa trên số lượng consumer, khả năng tái sử dụng và chi phí quản lý schema.

## 13. Kiểm thử hợp đồng event

Event contract cần được kiểm thử ở producer, mapper và consumer.

### 13.1. Producer contract test

Xác minh:

- Event type và schema version đúng.
- Trường bắt buộc luôn có mặt và có kiểu dữ liệu đúng.
- Giá trị snapshot phản ánh đúng thời điểm nghiệp vụ.
- Không phát các trường nội bộ hoặc dữ liệu nhạy cảm không được phép.
- Event chỉ được phát sau điều kiện commit đã cam kết.

### 13.2. Consumer contract test

Consumer test với payload hợp lệ, payload tối thiểu và trường tùy chọn bị thiếu. Kiểm tra consumer không dựa vào trường ngoài hợp đồng hoặc giả định một enum chỉ có các giá trị đã biết nếu schema cho phép mở rộng.

### 13.3. Schema compatibility test

Kiểm tra schema mới với consumer cũ hoặc fixture của các phiên bản đã phát hành. Xác minh trường bắt buộc, kiểu dữ liệu, nullability và ngữ nghĩa không bị thay đổi âm thầm.

### 13.4. Privacy assertion

Có thể dùng allowlist trường được phép phát hoặc kiểm tra các trường nhạy cảm không xuất hiện. Kiểm thử này giúp phát hiện trường mới trong aggregate vô tình bị serialize vào event.

### 13.5. Integration test

Kiểm tra serialization thực tế, broker, outbox, retry, dead-letter handling và authorization khi consumer truy vấn dữ liệu bổ sung. Unit test mapper không thể chứng minh toàn bộ luồng message hoạt động đúng.

## 14. Quy trình chọn payload sự kiện

Khi thiết kế một event mới, hãy đi theo trình tự:

1. **Xác định sự thật nghiệp vụ:** event mô tả điều gì đã xảy ra và ở thời điểm nào?
2. **Liệt kê consumer:** mỗi consumer sẽ làm gì với event?
3. **Xác định dữ liệu tối thiểu:** trường nào cần thiết để hoàn thành hành động theo hợp đồng?
4. **Chọn ID hoặc snapshot:** consumer cần trạng thái hiện tại hay sự thật tại thời điểm event?
5. **Tách mô hình nội bộ:** tạo integration event riêng, không serialize aggregate hoặc entity trực tiếp.
6. **Kiểm tra dữ liệu nhạy cảm:** loại bỏ trường không cần, bí mật và PII không có mục đích rõ.
7. **Định nghĩa metadata:** event ID, type, version, thời điểm và correlation nếu cần.
8. **Định nghĩa semantics:** ordering, delivery, duplicate, retry, consistency và thời điểm commit.
9. **Lập kế hoạch tiến hóa schema:** xác định thay đổi tương thích và cách version hóa thay đổi phá vỡ.
10. **Kiểm thử hợp đồng:** producer, mapper, consumer, privacy và integration.
11. **Đo kích thước và tần suất:** kiểm tra giới hạn broker, chi phí lưu trữ và độ trễ.

## 15. Những sai lầm thường gặp

**Serialize toàn bộ aggregate.** Consumer nhận nhiều dữ liệu hơn nhu cầu và bị ràng buộc vào cấu trúc domain. Tạo integration event riêng với trường có chủ đích.

**Chỉ gửi ID trong mọi trường hợp.** Consumer có thể phải truy vấn ngược nhiều lần hoặc mất khả năng tái tạo sự thật lịch sử. Chọn snapshot cho dữ liệu cần giữ tại thời điểm event.

**Đưa toàn bộ dữ liệu vào để tránh truy vấn.** Payload phình to, tăng rủi ro riêng tư và làm consumer phụ thuộc vào các trường không cần thiết. Chỉ thêm trường khi có consumer và mục đích rõ.

**Dùng kiểu dữ liệu hoặc enum nội bộ.** Consumer phải hiểu cách producer lưu trạng thái. Chuyển đổi sang thuật ngữ công khai ở mapper.

**Đổi ngữ nghĩa nhưng giữ nguyên tên trường.** Consumer cũ vẫn parse được nhưng xử lý sai. Dùng version hoặc event type mới khi thay đổi không tương thích.

**Phát event trước khi transaction commit.** Consumer có thể quan sát một sự kiện không tồn tại trong trạng thái bền vững cuối cùng. Dùng outbox hoặc cơ chế bảo đảm thời điểm phát phù hợp.

**Đưa PII và secret vào message vì tiện.** Broker, log và dead-letter queue tạo thêm bản sao. Giảm dữ liệu và dùng truy vấn được kiểm soát khi cần.

**Giả định event chỉ được giao một lần.** Retry và redelivery có thể tạo duplicate. Định danh event và thiết kế consumer idempotent.

**Không kiểm thử schema với consumer cũ.** Thay đổi nhỏ có thể phá các consumer deploy độc lập. Dùng contract test và kiểm tra compatibility.

## 16. Checklist review

- Event mô tả rõ sự thật nghiệp vụ và thời điểm xảy ra chưa?
- Đã liệt kê consumer và hành động của từng bên chưa?
- Mỗi trường payload có mục đích cụ thể đối với ít nhất một consumer hoặc nhu cầu truy vết hợp lệ không?
- Payload có chứa aggregate, entity ORM hoặc trường database nội bộ không?
- Consumer cần snapshot lịch sử hay trạng thái hiện tại?
- Nếu chỉ gửi ID, API truy vấn bổ sung có authorization, consistency và lifecycle rõ không?
- PII, secret và dữ liệu hạn chế đã được loại bỏ hoặc có mục đích chia sẻ rõ chưa?
- Event type, schema version, event ID và timestamp có ngữ nghĩa ổn định không?
- Ordering, duplicate, retry và thời điểm commit đã được xác định chưa?
- Thay đổi schema có chính sách tương thích và version hóa không?
- Producer, mapper và consumer có contract test phù hợp không?
- Kích thước payload và thời hạn lưu giữ có được kiểm soát không?

Payload sự kiện là một hợp đồng công khai giữa producer và consumer. Chọn đúng dữ liệu giúp consumer xử lý sự kiện độc lập và đúng ngữ nghĩa, trong khi producer vẫn tự do thay đổi mô hình nội bộ. Hãy bắt đầu từ trách nhiệm của consumer, quyết định rõ ID hay snapshot, chuyển đổi tại ranh giới và loại bỏ dữ liệu không cần thiết. Khi schema, thời điểm, quyền truy cập và khả năng tiến hóa được xác định rõ, event hỗ trợ cộng tác mà không biến toàn bộ nội bộ của producer thành API công khai.
