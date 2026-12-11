# Liên kết qua thông điệp và hợp đồng tương tác

Bài học này thuộc module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, trong chương **Các dạng liên kết**. Module tập trung vào cách thiết kế các thành phần liên kết lỏng để hạn chế tác động dây chuyền khi thay đổi triển khai, đồng thời duy trì hợp đồng cộng tác rõ ràng. Bài học xem xét cách các thành phần trao đổi thông tin qua thông điệp, cách mô tả hợp đồng tương tác và cách kiểm thử để các bên có thể phát triển độc lập.

## 1. Liên kết qua thông điệp là gì?

Khi hai thành phần gọi trực tiếp phương thức của nhau, bên gọi thường cần biết tên lớp hoặc interface, kiểu dữ liệu, chữ ký phương thức, cách tạo đối tượng và đôi khi cả vòng đời của đối tượng được gọi. Những hiểu biết đó tạo ra liên kết ở mức mã nguồn và có thể kéo theo liên kết triển khai: một bên đổi API thì bên còn lại phải cập nhật, biên dịch hoặc triển khai lại.

Liên kết qua thông điệp (message-based coupling) tổ chức cộng tác bằng cách một bên gửi một thông điệp theo hợp đồng đã thống nhất, còn bên kia nhận và xử lý thông điệp đó. Thông điệp thường là dữ liệu có thể tuần tự hóa như JSON, Avro hoặc Protobuf. Nó mô tả một yêu cầu, một câu hỏi hoặc một sự kiện bằng dữ liệu và ngữ nghĩa mà các bên cùng hiểu.

Ví dụ, sau khi đơn hàng được xác nhận, dịch vụ bán hàng phát ra thông điệp `sales.order-placed`. Dịch vụ kho nhận thông điệp để giữ hàng; dịch vụ thông báo nhận cùng sự kiện để gửi xác nhận cho khách hàng. Dịch vụ bán hàng không cần gọi trực tiếp lớp nội bộ của dịch vụ kho hay dịch vụ thông báo, và không cần biết hai dịch vụ đó được viết bằng ngôn ngữ hoặc framework nào.

```mermaid
flowchart LR
    A[Order Service] -->|OrderPlaced message| B[(Message Broker)]
    B -->|OrderPlaced message| C[Inventory Service]
    B -->|OrderPlaced message| D[Notification Service]
    C --> E[(Inventory Store)]
    D --> F[Email Provider]
```

Thông điệp tạo ra một ranh giới cộng tác dựa trên dữ liệu và ý nghĩa. Các bên vẫn phụ thuộc vào hợp đồng thông điệp, nhưng không cần phụ thuộc trực tiếp vào lớp, đối tượng hoặc cách triển khai nội bộ của nhau.

## 2. Thông điệp giảm một số phụ thuộc, nhưng vẫn tạo ra hợp đồng

Một message broker hoặc event bus có thể tách người gửi khỏi người nhận về địa chỉ mạng và thời điểm thực thi. Người gửi xuất bản thông điệp đến một topic hoặc queue; hạ tầng định tuyến thông điệp đến một hay nhiều consumer. Người gửi thường không cần biết chính xác instance nào sẽ xử lý.

Tuy vậy, broker không tự động làm cho hệ thống liên kết lỏng. Các bên vẫn phải thống nhất:

- Tên và mục đích của thông điệp.
- Cấu trúc dữ liệu, kiểu, đơn vị đo, trường bắt buộc và trường tùy chọn.
- Ý nghĩa nghiệp vụ của từng trường và thời điểm sự kiện xảy ra.
- Cách xử lý thông điệp trùng lặp, sai định dạng hoặc không thể xử lý.
- Thứ tự xử lý, thời hạn, thời điểm hoàn tất và hành vi khi thử lại.
- Quy tắc bảo mật, quyền truy cập và dữ liệu được phép truyền.

Nếu producer và consumer cùng phụ thuộc vào một lớp domain nội bộ hoặc một schema thay đổi tùy tiện, sự phụ thuộc chỉ chuyển từ lời gọi phương thức sang cấu trúc thông điệp. Liên kết lỏng xuất hiện khi hợp đồng được thiết kế ổn định, có chủ sở hữu và có quy tắc tiến hóa rõ ràng.

Có thể phân biệt ba dạng phụ thuộc:

| Dạng phụ thuộc | Bên gửi cần biết | Rủi ro khi thay đổi |
| --- | --- | --- |
| Gọi trực tiếp | API, kiểu đối tượng, địa chỉ hoặc vòng đời của bên nhận | Bên gọi có thể phải biên dịch và triển khai cùng lúc với bên được gọi |
| Gửi thông điệp theo hợp đồng | Schema và ngữ nghĩa thông điệp | Thay đổi không tương thích schema có thể làm consumer lỗi dù không có lời gọi trực tiếp |
| Gửi thông điệp với hợp đồng ổn định | Các trường và hành vi đã công bố; chi tiết xử lý nằm phía consumer | Nhiều thay đổi triển khai được cô lập sau ranh giới thông điệp |

Mục tiêu là giảm hiểu biết về chi tiết triển khai và giới hạn phạm vi thay đổi, không phải loại bỏ mọi thỏa thuận giữa các thành phần.

## 3. Phân biệt command, event và query

Tên và ngữ nghĩa của thông điệp cần thể hiện đúng ý định. Ba loại thường gặp là command, event và query.

| Loại | Ý nghĩa | Ví dụ | Quan hệ với người nhận |
| --- | --- | --- | --- |
| Command | Yêu cầu một hành động được thực hiện | `ReserveInventory` | Thường hướng đến một handler hoặc một nhóm xử lý có trách nhiệm rõ ràng |
| Event | Thông báo một sự việc đã xảy ra | `OrderPlaced` | Có thể có nhiều consumer độc lập quan tâm |
| Query | Yêu cầu thông tin để đọc | `GetOrderStatus` | Cần một nơi trả lời; thường gắn với request-response |

Command diễn đạt mong muốn hoặc yêu cầu, vì vậy có thể bị từ chối do không thỏa điều kiện nghiệp vụ. Event diễn đạt một sự thật đã xảy ra; consumer quyết định phản ứng với sự thật đó. Không nên đặt tên event như một mệnh lệnh, vì `OrderPlaced` có nghĩa đơn hàng đã được đặt, còn `PlaceOrder` là yêu cầu đặt đơn hàng.

Query qua message broker có thể hữu ích khi cần định tuyến hoặc tách giao thức, nhưng nó vẫn cần cơ chế phản hồi, timeout và tương quan yêu cầu. Nếu bên gọi cần câu trả lời ngay để tiếp tục một giao dịch, API đồng bộ có thể phù hợp hơn. Không nên chọn messaging chỉ vì đó là công nghệ đang có sẵn.

## 4. Giao tiếp đồng bộ và bất đồng bộ

Thông điệp có thể được dùng trong cả tương tác đồng bộ lẫn bất đồng bộ. Điểm khác biệt chính nằm ở thời điểm bên gửi chờ kết quả và mức độ phụ thuộc vào trạng thái sẵn sàng của bên nhận.

### 4.1. Request-response đồng bộ

Trong request-response, bên gọi gửi yêu cầu và chờ phản hồi trong cùng luồng xử lý. Giao tiếp có thể đi qua HTTP, RPC hoặc một request/reply channel. Hợp đồng cần định nghĩa request, response, lỗi và timeout.

Ưu điểm là luồng nghiệp vụ dễ theo dõi khi kết quả cần ngay. Đổi lại, bên gọi vẫn phụ thuộc vào khả năng phản hồi của bên nhận và thường chịu ảnh hưởng bởi độ trễ, timeout hoặc sự cố của dịch vụ từ xa. Việc sử dụng thông điệp làm payload không xóa đi sự phụ thuộc về thời gian này.

### 4.2. Messaging bất đồng bộ

Trong giao tiếp bất đồng bộ, bên gửi xuất bản thông điệp và tiếp tục công việc sau khi hạ tầng đã tiếp nhận thông điệp theo cam kết. Consumer có thể xử lý sau, thậm chí khi producer không còn hoạt động. Bên gửi không chờ kết quả nghiệp vụ của từng consumer.

Mô hình này giảm phụ thuộc về thời gian và cho phép các consumer mở rộng hoặc triển khai độc lập. Nó cũng đưa vào các vấn đề cần thiết kế rõ: xử lý trễ, eventual consistency, thông điệp trùng lặp, thứ tự, thử lại và theo dõi luồng xử lý qua nhiều dịch vụ.

| Tiêu chí | Request-response | Messaging bất đồng bộ |
| --- | --- | --- |
| Kết quả | Có phản hồi trong yêu cầu hiện tại | Kết quả có thể đến sau hoặc qua một thông điệp khác |
| Phụ thuộc thời gian | Bên nhận thường phải sẵn sàng lúc gọi | Producer có thể tiếp tục khi consumer tạm thời không sẵn sàng |
| Độ trễ | Bên gọi chịu thời gian phản hồi | Xử lý có thể bị trì hoãn bởi queue và lịch consumer |
| Nhất quán | Thường dễ biểu đạt kết quả ngay trong luồng | Có thể cần chấp nhận trạng thái nhất quán cuối cùng |
| Xử lý lỗi | Timeout, lỗi HTTP/RPC và retry có kiểm soát | Retry, dead-letter, deduplication và quan sát thông điệp |

Chọn cách giao tiếp theo nhu cầu nghiệp vụ. Nếu người dùng cần biết ngay một khoản thanh toán bị từ chối hay được chấp nhận, một phản hồi đồng bộ có thể cần thiết. Nếu các hệ thống khác cần biết đơn hàng đã được tạo để cập nhật báo cáo hoặc gửi thông báo, event bất đồng bộ thường phù hợp hơn.

## 5. Thiết kế một hợp đồng thông điệp rõ ràng

Hợp đồng thông điệp là thỏa thuận về cấu trúc và ý nghĩa mà producer công bố và consumer sử dụng. Một hợp đồng tốt giúp các bên hiểu cùng một điều mà không phải đọc mã nguồn nội bộ của nhau.

### 5.1. Tách hợp đồng tích hợp khỏi mô hình nội bộ

Không nên tuần tự hóa trực tiếp domain entity, đối tượng ORM hoặc kiểu dữ liệu của SDK thành thông điệp công khai. Những mô hình đó thường chứa chi tiết riêng của một dịch vụ và có thể thay đổi khi refactor. Thay vào đó, producer ánh xạ dữ liệu cần thiết sang một DTO hoặc schema tích hợp được thiết kế cho người nhận.

Ví dụ, dịch vụ bán hàng có thể dùng aggregate `Order` với nhiều phương thức, quan hệ và trạng thái nội bộ. Consumer chỉ cần biết mã đơn hàng, khách hàng và tổng tiền đã xác nhận. Hợp đồng công bố phần dữ liệu đó, không công bố toàn bộ object graph của `Order`.

```ts
export type OrderPlacedV1 = {
  orderId: string;
  customerId: string;
  total: {
    amount: number;
    currency: string;
  };
};

export type MessageEnvelope<T> = {
  messageId: string;
  messageType: string;
  schemaVersion: number;
  occurredAt: string;
  correlationId?: string;
  causationId?: string;
  payload: T;
};
```

`OrderPlacedV1` là dữ liệu tích hợp. `MessageEnvelope` chứa thông tin chung để định danh, định tuyến và theo dõi thông điệp. `occurredAt` nên có định dạng thời gian đã thống nhất, ví dụ ISO 8601 UTC. Số tiền phải đi kèm đơn vị tiền tệ; chỉ gửi một con số mà không có đơn vị sẽ tạo ra cách hiểu khác nhau giữa consumer.

Ví dụ một thông điệp đã tuần tự hóa:

```json
{
  "messageId": "msg-8f31",
  "messageType": "sales.order-placed",
  "schemaVersion": 1,
  "occurredAt": "2026-12-11T02:00:00Z",
  "correlationId": "checkout-71a2",
  "payload": {
    "orderId": "ord-1042",
    "customerId": "cus-208",
    "total": {
      "amount": 125000,
      "currency": "VND"
    }
  }
}
```

Các giá trị định danh trong ví dụ chỉ minh họa cấu trúc. Hệ thống thực tế cần quy định phạm vi duy nhất của `messageId`, định dạng mã và chính sách lưu giữ dữ liệu.

### 5.2. Quy định ngữ nghĩa, không chỉ quy định kiểu dữ liệu

Schema cho biết trường `amount` là số, nhưng chưa cho biết đó là số tiền trước hay sau thuế, có được âm không, làm tròn theo quy tắc nào và thuộc loại tiền nào. Hợp đồng cần ghi rõ ngữ nghĩa, ví dụ:

- `total.amount` là tổng tiền phải thanh toán sau chiết khấu và thuế.
- `total.currency` là mã tiền tệ ISO 4217.
- `occurredAt` là thời điểm nghiệp vụ xảy ra theo UTC, không phải thời điểm consumer nhận được thông điệp.
- `orderId` xác định đơn hàng trong phạm vi hệ thống bán hàng.
- Event chỉ được phát sau khi giao dịch tạo đơn hàng đã được xác nhận.

Hãy xác định trường bắt buộc, trường có thể vắng mặt, trường có thể nhận `null`, giá trị mặc định, đơn vị, miền giá trị và quy tắc dữ liệu nhạy cảm. `null` và không có trường thường mang ý nghĩa khác nhau; hợp đồng cần nói rõ cách diễn giải.

### 5.3. Quy định hành vi tương tác

Hợp đồng hoàn chỉnh còn cần mô tả:

- Consumer nào được phép đăng ký hoặc nhận thông điệp.
- Một thông điệp được gửi một lần hay có thể gửi lại.
- Consumer phải xác nhận đã xử lý vào thời điểm nào.
- Thứ tự có được bảo đảm trong toàn topic, theo partition hay theo một khóa nghiệp vụ.
- Retry được thực hiện bao nhiêu lần, khoảng cách ra sao và lỗi nào có thể thử lại.
- Thông điệp hết hạn hoặc không thể xử lý được chuyển đi đâu.
- Producer có cam kết thời gian phát và consumer có cam kết thời gian xử lý hay không.
- Cách truyền trace, correlation ID, quyền truy cập và dữ liệu cá nhân.

Một hợp đồng chỉ có JSON schema mà thiếu các quy tắc hành vi vẫn có thể khiến producer và consumer hiểu khác nhau về cùng một thông điệp.

## 6. Producer và consumer phụ thuộc vào abstraction

Để giữ ranh giới rõ, producer nên phụ thuộc vào một abstraction xuất bản thông điệp thay vì trực tiếp gọi SDK của broker. Cấu trúc này áp dụng Dependency Inversion: chính sách nghiệp vụ biết nhu cầu xuất bản theo hợp đồng, còn bộ điều hợp hạ tầng biết cách kết nối đến Kafka, RabbitMQ, dịch vụ cloud hoặc một hệ thống khác.

```ts
interface MessagePublisher {
  publish<T>(topic: string, message: MessageEnvelope<T>): Promise<void>;
}

class OrderApplicationService {
  constructor(private readonly publisher: MessagePublisher) {}

  async publishOrderPlaced(order: Order): Promise<void> {
    const event: MessageEnvelope<OrderPlacedV1> = {
      messageId: createMessageId(),
      messageType: "sales.order-placed",
      schemaVersion: 1,
      occurredAt: order.placedAt.toISOString(),
      payload: {
        orderId: order.id,
        customerId: order.customerId,
        total: {
          amount: order.totalAmount,
          currency: order.currency,
        },
      },
    };

    await this.publisher.publish("sales.order-events", event);
  }
}
```

`OrderApplicationService` tạo thông điệp theo hợp đồng ứng dụng và gọi `MessagePublisher`. Một bộ điều hợp cụ thể chịu trách nhiệm serialize, xác thực schema, gửi đến broker và chuyển lỗi của SDK thành cách biểu đạt phù hợp với ứng dụng. Composition root cung cấp implementation thông qua dependency injection.

Consumer cũng nên tách handler nghiệp vụ khỏi chi tiết nhận thông điệp. Adapter đọc từ broker, giải mã và xác thực schema, sau đó gọi handler với kiểu dữ liệu đã được kiểm tra. Handler thực hiện quy tắc nghiệp vụ; nó không cần biết offset, channel hoặc thư viện broker cụ thể.

Việc tách này giúp thay broker hoặc thư viện vận chuyển mà ít ảnh hưởng đến chính sách nghiệp vụ. Tuy nhiên, abstraction không nên che giấu những đặc tính vận hành mà ứng dụng cần kiểm soát, chẳng hạn ack, retry, partition key hoặc transaction boundary. Những hành vi đó cần được thể hiện rõ ở lớp adapter và hợp đồng vận hành.

## 7. Xử lý trùng lặp, thứ tự và lỗi

Trong hệ thống phân tán, producer có thể gửi lại thông điệp khi không nhận được xác nhận, dù consumer đã xử lý thành công. Consumer có thể nhận cùng một thông điệp nhiều lần. Vì vậy, thiết kế phải xem duplicate là tình huống có thể xảy ra, trừ khi hạ tầng và hợp đồng chứng minh được bảo đảm mạnh hơn.

### 7.1. Idempotency và chống xử lý lặp

Một thao tác idempotent có thể được thực hiện nhiều lần với cùng một đầu vào mà kết quả quan sát được vẫn tương đương với thực hiện một lần. Consumer thường dùng `messageId` hoặc khóa nghiệp vụ để phát hiện thông điệp đã xử lý.

Ví dụ, khi nhận `OrderPlaced`, consumer lưu `messageId` vào bảng inbox cùng với cập nhật nghiệp vụ trong một transaction. Nếu thông điệp đó xuất hiện lại, consumer nhận ra ID đã tồn tại và bỏ qua tác dụng phụ lặp. Việc ghi dấu đã xử lý và thay đổi dữ liệu nghiệp vụ nên được phối hợp nguyên tử; nếu ghi dấu trước rồi crash trước khi cập nhật nghiệp vụ, thông điệp có thể bị bỏ qua dù công việc chưa hoàn tất. Một số nền tảng có chế độ exactly-once trong phạm vi broker hoặc transaction nhất định, nhưng điều đó không tự động bảo đảm tác dụng phụ ở cơ sở dữ liệu khác hay API bên ngoài chỉ xảy ra một lần.

Idempotency không có nghĩa là mọi thông điệp có nội dung giống nhau đều là bản sao. Hai đơn hàng khác nhau có thể có payload gần giống nhau. Khóa chống trùng phải phản ánh danh tính của thao tác hoặc thông điệp theo hợp đồng.

### 7.2. Thứ tự thông điệp

Không nên mặc định thông điệp đến theo thứ tự nghiệp vụ đã phát. Một số broker chỉ bảo đảm thứ tự trong một partition hoặc một nhóm khóa. Nếu thứ tự cập nhật quan trọng với một đơn hàng, producer có thể dùng `orderId` làm partition key và consumer có thể kiểm tra số phiên bản hoặc sequence của aggregate.

Hợp đồng phải nêu rõ consumer có thể nhận thông điệp cũ sau thông điệp mới hay không và cách xử lý. Ví dụ, `OrderShipped` đến sau `OrderCancelled` có thể biểu hiện lỗi thứ tự hoặc một tình huống nghiệp vụ cần đối soát. Không nên âm thầm ghi đè trạng thái mới bằng một sự kiện cũ.

### 7.3. Retry và dead-letter

Lỗi tạm thời như mất kết nối cơ sở dữ liệu có thể được thử lại với backoff. Lỗi không thể khắc phục bằng retry, như schema sai hoặc mã đơn hàng không hợp lệ, cần được phân loại và xử lý theo chính sách riêng. Nếu một thông điệp liên tục thất bại, có thể chuyển nó sang dead-letter queue để điều tra, sửa dữ liệu hoặc phát lại có kiểm soát.

Retry cần giới hạn để tránh tạo vòng lặp vô hạn hoặc làm quá tải hệ thống đang gặp sự cố. Trước khi phát lại thông điệp dead-letter, cần xác định liệu tác dụng phụ trước đó đã xảy ra hay chưa và consumer có idempotent không.

### 7.4. Transaction giữa lưu trữ và xuất bản

Một lỗi thường gặp là cập nhật đơn hàng trong cơ sở dữ liệu rồi xuất bản event bằng hai thao tác độc lập. Nếu tiến trình dừng giữa hai thao tác, dữ liệu đơn hàng có thể đã commit nhưng event không được gửi, hoặc event đã gửi trong khi giao dịch nghiệp vụ rollback.

Outbox pattern giải quyết khoảng trống này bằng cách ghi thay đổi nghiệp vụ và bản ghi thông điệp cần phát vào cùng một transaction cơ sở dữ liệu. Một tiến trình riêng đọc outbox và gửi thông điệp đến broker, sau đó đánh dấu đã phát. Consumer vẫn cần idempotency vì tiến trình phát có thể gửi lặp khi lỗi xảy ra sau khi broker nhận thông điệp nhưng trước khi outbox được đánh dấu hoàn tất.

## 8. Tiến hóa schema mà không gây tác động dây chuyền

Producer và consumer có thể được triển khai ở những thời điểm khác nhau. Vì vậy, thay đổi schema phải tính đến các phiên bản đang chạy đồng thời.

Một số nguyên tắc thường giúp duy trì tương thích:

- Thêm trường tùy chọn có giá trị mặc định hoặc quy tắc xử lý rõ ràng thường dễ tương thích hơn việc thêm trường bắt buộc.
- Consumer nên bỏ qua trường không nhận diện nếu định dạng và thư viện cho phép, thay vì từ chối mọi thông điệp có trường mới.
- Không đổi tên hoặc xóa trường đang được consumer sử dụng khi chưa có kế hoạch chuyển đổi.
- Không thay đổi ý nghĩa, đơn vị đo hoặc miền giá trị của trường mà vẫn giữ nguyên tên và version.
- Không tái sử dụng một giá trị enum cũ với ý nghĩa mới.
- Khi có thay đổi phá vỡ tương thích, công bố phiên bản mới hoặc một hợp đồng mới và có thời gian hỗ trợ song song.

Ví dụ, phiên bản 1 có trường `customerId`. Nếu phiên bản sau cần thêm `customerEmail`, có thể bổ sung trường tùy chọn trong giai đoạn mở rộng, cập nhật consumer để chấp nhận cả trường hợp có và không có email, rồi mới điều chỉnh producer. Nếu đổi `total.amount` từ đơn vị đồng sang đơn vị nghìn đồng mà vẫn giữ nguyên schema, consumer có thể tính sai nghiêm trọng; thay đổi đơn vị là thay đổi ngữ nghĩa và cần hợp đồng/version rõ ràng.

Một quy trình tiến hóa thường dùng là **expand – migrate – contract**:

1. Mở rộng schema để hỗ trợ cả cách cũ và cách mới.
2. Triển khai consumer có thể đọc cả hai dạng.
3. Chuyển producer sang phát dạng mới và quan sát các consumer.
4. Khi không còn consumer phụ thuộc dạng cũ, mới loại bỏ trường hoặc phiên bản cũ theo chính sách đã công bố.

Schema registry hoặc công cụ kiểm tra tương thích tự động có thể hỗ trợ quản lý schema, nhưng không thay thế việc thống nhất ngữ nghĩa và hành vi. Công cụ chỉ có thể kiểm tra những quy tắc được khai báo.

## 9. Kiểm thử hợp đồng tương tác

Kiểm thử ranh giới xác nhận producer và consumer hiểu đúng hợp đồng mà không cần phụ thuộc vào toàn bộ hệ thống đang chạy.

### 9.1. Kiểm thử producer

Kiểm thử producer xác nhận thông điệp được tạo đúng schema và ngữ nghĩa. Ví dụ, khi đơn hàng được xác nhận, producer phát `sales.order-placed` với đúng `orderId`, `customerId`, tổng tiền, đơn vị tiền tệ và thời điểm xảy ra. Bài kiểm thử nên xác nhận cả các trường bắt buộc và các quy tắc nghiệp vụ có ý nghĩa, không chỉ xác nhận JSON parse được.

### 9.2. Kiểm thử consumer

Consumer cần kiểm thử với thông điệp hợp lệ, thông điệp thiếu trường bắt buộc, trường tùy chọn bị vắng mặt, phiên bản cũ, dữ liệu không hợp lệ và thông điệp lặp. Kiểm thử xác nhận handler tạo đúng tác dụng phụ, từ chối hoặc cách ly dữ liệu sai và không thực hiện nghiệp vụ hai lần khi nhận trùng.

### 9.3. Consumer-driven contract test

Trong consumer-driven contract testing, consumer mô tả những phần của hợp đồng mà nó thực sự cần và những hành vi nó kỳ vọng. Producer chạy kiểm tra để chứng minh thông điệp mà nó phát vẫn đáp ứng các kỳ vọng đó. Cách làm này giúp phát hiện thay đổi gây lỗi cho consumer trước khi triển khai.

Consumer-driven contract không có nghĩa producer phải giữ mọi chi tiết mà consumer từng sử dụng một cách vô điều kiện. Các kỳ vọng cần được rà soát, có chủ sở hữu và phản ánh hợp đồng công khai. Nếu một consumer không còn dùng một trường, hợp đồng và kiểm thử có thể được cập nhật theo quy trình thay đổi có kiểm soát.

### 9.4. Kiểm thử adapter và tích hợp

Adapter cần được kiểm thử để xác nhận cấu hình broker, serialize/deserialize, ack, retry và chuyển lỗi đúng cách. Kiểm thử tích hợp với broker thật hoặc môi trường tương thích giúp phát hiện vấn đề về routing, quyền truy cập, partition và chính sách lưu giữ. Không phải mọi bài kiểm thử đều cần chạy toàn bộ hệ thống; chọn mức kiểm thử theo rủi ro ở ranh giới.

## 10. Quan sát và vận hành luồng thông điệp

Khi một yêu cầu đi qua nhiều dịch vụ, log của từng thành phần riêng lẻ có thể không đủ để tìm nguyên nhân lỗi. Hợp đồng và envelope nên hỗ trợ truy vết xuyên suốt:

- `messageId` định danh một thông điệp cụ thể.
- `correlationId` liên kết các thông điệp và thao tác thuộc cùng một luồng nghiệp vụ.
- `causationId` cho biết thông điệp hoặc thao tác đã tạo ra thông điệp hiện tại.
- Trace context có thể liên kết span giữa producer, broker và consumer.
- Metric nên theo dõi độ sâu queue, tuổi thông điệp, thời gian xử lý, tỷ lệ retry và số lượng dead-letter.

Không nên ghi toàn bộ payload vào log nếu payload chứa thông tin cá nhân, thông tin thanh toán hoặc bí mật. Hãy giới hạn dữ liệu log, áp dụng che giấu dữ liệu và quy định thời gian lưu giữ. ID truy vết thường đủ để liên kết log với dữ liệu được lưu an toàn ở nơi khác.

## 11. Các sai lầm thường gặp

**Cho rằng có broker là đã liên kết lỏng:** broker giảm phụ thuộc địa chỉ và thời điểm, nhưng producer và consumer vẫn phụ thuộc schema, ngữ nghĩa, routing và quy tắc vận hành. Hợp đồng không rõ sẽ tạo lỗi khó phát hiện hơn vì các bên không gọi trực tiếp nhau.

**Chia sẻ domain model giữa các dịch vụ:** dùng chung một thư viện chứa entity nội bộ khiến các dịch vụ bị khóa vào cùng cấu trúc và nhịp phát hành. Nên chia sẻ schema tích hợp có chủ đích, với dữ liệu tối thiểu cần thiết.

**Biến event thành lệnh:** event mô tả điều đã xảy ra. Nếu thông điệp yêu cầu một consumer thực hiện hành động cụ thể, hãy thể hiện nó như command và xác định rõ người xử lý.

**Đưa quá nhiều dữ liệu vào một thông điệp:** payload lớn làm tăng chi phí truyền, lưu trữ và rủi ro lộ dữ liệu. Chỉ gửi dữ liệu cần thiết cho consumer; nếu cần truy xuất thêm, cung cấp định danh ổn định và một hợp đồng đọc phù hợp.

**Giả định thông điệp chỉ được xử lý một lần:** retry và xác nhận có thể tạo duplicate. Consumer cần idempotency và quy trình xử lý thông điệp lỗi.

**Thay đổi schema mà không xem xét consumer đang chạy:** thêm trường bắt buộc, xóa trường hoặc đổi ngữ nghĩa có thể làm hỏng consumer cũ. Cần quản lý phiên bản và triển khai theo giai đoạn.

**Dùng bất đồng bộ cho mọi tương tác:** nếu một thao tác cần câu trả lời ngay và không có lợi ích rõ ràng từ queue, messaging có thể làm luồng xử lý phức tạp hơn. Hãy chọn cơ chế theo yêu cầu thời gian, khả năng chịu lỗi và nhất quán nghiệp vụ.

## 12. Quy trình thiết kế một tương tác qua thông điệp

Khi tạo một luồng cộng tác mới, có thể đi theo các bước sau:

1. Xác định sự kiện, yêu cầu hoặc câu hỏi nghiệp vụ mà các thành phần cần trao đổi.
2. Chọn command, event, query hoặc request-response theo ngữ nghĩa và nhu cầu nhận kết quả.
3. Xác định producer, consumer, chủ sở hữu hợp đồng và ranh giới trách nhiệm.
4. Thiết kế schema tích hợp nhỏ, có tên trường, kiểu, đơn vị, tính bắt buộc và ngữ nghĩa rõ ràng.
5. Quy định delivery, ack, retry, thứ tự, idempotency, timeout và dead-letter.
6. Dùng adapter và dependency injection để cô lập SDK vận chuyển khỏi chính sách nghiệp vụ.
7. Viết kiểm thử schema, producer, consumer và hợp đồng; thêm kiểm thử tích hợp cho các đặc tính của broker.
8. Lập kế hoạch versioning, quan sát và chuyển đổi khi hợp đồng thay đổi.

Trước khi đưa vào sử dụng, hãy thử trả lời câu hỏi: nếu thay broker, ngôn ngữ lập trình hoặc cách lưu trữ của một consumer, producer có cần thay đổi không? Nếu câu trả lời là có, hãy xác định xem đó là phụ thuộc thực sự cần thiết của hợp đồng hay một chi tiết triển khai đang rò rỉ qua ranh giới.

## 13. Tiêu chí tự đánh giá

Một thiết kế tương tác qua thông điệp có chất lượng khi:

- Producer và consumer trao đổi qua schema tích hợp rõ ràng, có chủ sở hữu và có phiên bản.
- Thông điệp diễn đạt đúng ý nghĩa nghiệp vụ; command, event và query không bị trộn lẫn.
- Payload chỉ chứa dữ liệu cần thiết và không để lộ domain model hoặc công nghệ nội bộ.
- Hợp đồng nêu rõ thời điểm, lỗi, delivery, duplicate, thứ tự và quy tắc bảo mật.
- Consumer xử lý được thông điệp lặp và có cách xử lý dữ liệu không hợp lệ.
- Thay đổi schema được kiểm tra tương thích và triển khai theo kế hoạch.
- Producer và consumer được kiểm thử độc lập qua hợp đồng; adapter được kiểm thử với hạ tầng vận chuyển.
- Có thể truy vết một luồng thông điệp qua các thành phần mà không phải ghi dữ liệu nhạy cảm vào log.

Liên kết qua thông điệp giúp các thành phần cộng tác qua dữ liệu và ngữ nghĩa đã thống nhất, giảm hiểu biết về lớp và chi tiết triển khai của nhau. Hợp đồng tương tác ổn định, quy tắc tiến hóa schema và kiểm thử tại ranh giới mới là những yếu tố giữ cho sự độc lập đó tồn tại khi hệ thống thay đổi.
