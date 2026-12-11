# Command để biểu diễn yêu cầu và tách thời điểm thực thi

Bài học này thuộc module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, trong chương **Mẫu thiết kế hỗ trợ**. Module hướng dẫn thiết kế thành phần liên kết lỏng nhằm giảm tác động dây chuyền khi thay đổi triển khai, trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt, dùng encapsulation, Dependency Inversion, dependency injection và kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này trình bày Command pattern như cách đóng gói một yêu cầu thành dữ liệu có tên, để bên gửi không cần biết trực tiếp ai sẽ xử lý yêu cầu và yêu cầu được thực thi ngay, đưa vào hàng đợi hay lên lịch vào thời điểm khác.

## 1. Vấn đề khi gọi trực tiếp hành vi

Trong thiết kế đơn giản, một thành phần gọi thẳng phương thức của thành phần khác:

```ts
await paymentService.charge(orderId, amountMinor, currency);
```

Cách gọi này phù hợp khi caller biết rõ collaborator và muốn chờ kết quả ngay. Tuy nhiên, caller đang phụ thuộc vào tên service, chữ ký phương thức và thời điểm thực thi. Nếu sau này yêu cầu cần được ghi nhận trước, đưa vào queue, xử lý theo lịch hoặc chuyển sang worker khác, caller có thể phải thay đổi theo cơ chế thực thi mới.

Một số nhu cầu thường xuất hiện:

- Ghi nhận yêu cầu và xử lý sau khi request HTTP đã kết thúc.
- Đưa công việc vào hàng đợi để worker xử lý theo năng lực hiện có.
- Lên lịch thực hiện vào một thời điểm cụ thể.
- Retry khi gặp lỗi tạm thời mà không giữ kết nối của caller.
- Ghi audit trail về yêu cầu đã được gửi và người yêu cầu.
- Lưu yêu cầu để có thể tiếp tục sau khi tiến trình khởi động lại.
- Cho phép thay handler mà không sửa thành phần phát sinh yêu cầu.

**Command pattern** giải quyết phần phụ thuộc này bằng cách biểu diễn một ý định thực hiện công việc thành một đối tượng hoặc thông điệp có cấu trúc. Bên gửi tạo command và chuyển nó cho một điểm tiếp nhận; handler được chọn ở phía thực thi. Command có thể được xử lý ngay hoặc được lưu lại để xử lý sau.

## 2. Command là gì?

Command là một yêu cầu có chủ đích, thường được diễn đạt bằng tên hành động và dữ liệu cần thiết để thực hiện hành động đó. Ví dụ:

- `CreateOrder`: tạo đơn hàng.
- `CancelOrder`: yêu cầu hủy đơn hàng.
- `ReserveInventory`: giữ một lượng tồn kho.
- `SendInvoice`: gửi hóa đơn.
- `RebuildSearchIndex`: yêu cầu xây dựng lại chỉ mục tìm kiếm.

Một command thường có các đặc điểm:

1. **Diễn đạt ý định:** tên command cho biết bên gửi muốn hệ thống làm gì.
2. **Mang dữ liệu đầu vào:** chứa thông tin cần thiết để handler xử lý yêu cầu.
3. **Được gửi đến nơi xử lý:** caller không cần gọi trực tiếp một implementation cụ thể.
4. **Có thể được ghi nhận:** command có thể được lưu, xếp hàng hoặc chuyển tiếp.
5. **Có ngữ nghĩa thực thi:** command yêu cầu thay đổi trạng thái hoặc tạo tác dụng phụ; nó không chỉ hỏi dữ liệu.

Command thường được biểu diễn bằng một object bất biến hoặc một message DTO. Ví dụ:

```ts
type ReserveInventoryCommand = Readonly<{
  commandId: string;
  orderId: string;
  sku: string;
  quantity: number;
  requestedAt: string;
}>;
```

Object trên mô tả yêu cầu giữ hàng cho một đơn hàng. Nó chưa thực hiện thao tác giữ hàng. Handler sẽ xác thực dữ liệu, kiểm tra quy tắc nghiệp vụ và gọi thành phần sở hữu tồn kho.

## 3. Các vai trò trong Command pattern

Một luồng command thường có các thành phần sau:

| Vai trò | Trách nhiệm |
| --- | --- |
| Sender / caller | Tạo command từ ý định của người dùng hoặc một quy trình khác |
| Command | Đóng gói tên hành động và dữ liệu đầu vào |
| Invoker / command bus | Tiếp nhận command và chuyển nó đến handler phù hợp |
| Handler | Thực thi một loại command và điều phối nghiệp vụ cần thiết |
| Receiver | Thành phần thực hiện công việc cụ thể, chẳng hạn repository hoặc gateway |
| Queue / scheduler | Lưu hoặc trì hoãn command để xử lý sau, nếu cần |
| Result / status store | Lưu kết quả hoặc trạng thái để caller tra cứu khi xử lý bất đồng bộ |

```mermaid
flowchart LR
    A[Sender] --> B[Command]
    B --> C[Invoker / Command Bus]
    C --> D[Command Handler]
    D --> E[Receiver / Ports]
    C -. deferred dispatch .-> Q[(Queue / Scheduler)]
    Q --> D
    D --> R[(Result / Status Store)]
```

Trong một ứng dụng nhỏ, invoker có thể gọi handler ngay trong cùng tiến trình. Trong hệ thống phân tán, invoker có thể ghi command vào broker và một worker xử lý sau. Command pattern không bắt buộc phải có queue, broker hoặc microservice; điều cốt lõi là tách yêu cầu khỏi đối tượng thực hiện nó.

## 4. Command tách bên gửi khỏi handler như thế nào?

Nếu caller gọi trực tiếp `PaymentService.charge()`, caller phải biết service đó tồn tại và phụ thuộc vào chữ ký của nó. Khi dùng command, caller chỉ cần tạo một yêu cầu theo hợp đồng đã công bố:

```ts
type SubmitPaymentCommand = Readonly<{
  commandId: string;
  orderId: string;
  amountMinor: number;
  currency: string;
}>;

interface CommandBus {
  dispatch(command: SubmitPaymentCommand): Promise<void>;
}

class CheckoutController {
  constructor(private readonly commands: CommandBus) {}

  async confirmPayment(order: Order): Promise<void> {
    await this.commands.dispatch({
      commandId: crypto.randomUUID(),
      orderId: order.id,
      amountMinor: order.total.amountMinor,
      currency: order.total.currency,
    });
  }
}
```

`CheckoutController` phụ thuộc vào `CommandBus`, không phụ thuộc trực tiếp vào `PaymentService` hay `PaymentGateway`. Phía cấu hình ứng dụng quyết định command được chuyển đến handler nào và handler dùng adapter gì.

Command không tự động loại bỏ mọi phụ thuộc. Caller vẫn phụ thuộc vào schema và ngữ nghĩa của command. Vì vậy, command cần có tên, dữ liệu và semantics ổn định, phù hợp với trách nhiệm của bên gửi.

## 5. Command và Command Handler

Thông thường, mỗi loại command có một handler sở hữu việc thực thi. Handler nhận command, kiểm tra đầu vào, gọi các port cần thiết và trả kết quả hoặc phát sinh lỗi.

```ts
type ChargePaymentCommand = Readonly<{
  commandId: string;
  orderId: string;
  amountMinor: number;
  currency: string;
  idempotencyKey: string;
}>;

type ChargePaymentResult = Readonly<{
  paymentId: string;
  status: "authorized" | "declined";
}>;

interface PaymentPort {
  charge(input: {
    orderId: string;
    amountMinor: number;
    currency: string;
    idempotencyKey: string;
  }): Promise<ChargePaymentResult>;
}

class ChargePaymentHandler {
  constructor(private readonly payment: PaymentPort) {}

  async handle(command: ChargePaymentCommand): Promise<ChargePaymentResult> {
    if (!Number.isInteger(command.amountMinor) || command.amountMinor <= 0) {
      throw new Error("INVALID_PAYMENT_AMOUNT");
    }

    if (!command.orderId || !command.currency || !command.idempotencyKey) {
      throw new Error("INVALID_PAYMENT_COMMAND");
    }

    return this.payment.charge({
      orderId: command.orderId,
      amountMinor: command.amountMinor,
      currency: command.currency,
      idempotencyKey: command.idempotencyKey,
    });
  }
}
```

Handler phụ thuộc vào `PaymentPort`, không phụ thuộc trực tiếp vào SDK của nhà cung cấp thanh toán. Adapter production hiện thực port; test có thể inject fake. Command mô tả yêu cầu, handler điều phối, còn port đại diện cho khả năng bên ngoài.

Với command có tác dụng phụ quan trọng, handler cũng cần kiểm tra quyền, trạng thái nghiệp vụ và tính hợp lệ tại thời điểm thực thi. Việc command đã được chấp nhận trước đó không có nghĩa trạng thái dữ liệu vẫn còn như lúc gửi.

## 6. Tách thời điểm gửi và thời điểm thực thi

Command cho phép bên gửi tạo yêu cầu tại một thời điểm và handler thực thi ở thời điểm khác. Có một số kiểu sử dụng phổ biến:

| Cách thực thi | Khi nào handler chạy? | Cách caller nhận kết quả |
| --- | --- | --- |
| Đồng bộ trong tiến trình | Ngay trong lời gọi dispatch | Chờ kết quả hoặc lỗi trong cùng request |
| Bất đồng bộ qua queue | Khi worker lấy được message | Nhận mã command/trạng thái tiếp nhận, tra cứu kết quả sau |
| Lên lịch | Tại thời điểm hoặc điều kiện đã định | Nhận mã lịch/command và trạng thái chờ |
| Batch | Khi hệ thống gom đủ công việc hoặc đến lịch chạy | Tra cứu kết quả theo từng command hoặc batch |

```mermaid
sequenceDiagram
    participant U as Caller
    participant I as Invoker
    participant Q as Queue
    participant W as Worker
    participant H as Handler
    U->>I: Submit Command
    I->>Q: Persist / enqueue
    Q-->>I: Accepted
    I-->>U: commandId + accepted
    Note over Q,W: Thời gian chờ có thể thay đổi
    W->>Q: Receive command
    W->>H: Handle command
    H-->>W: Result or error
    W->>Q: Acknowledge / retry
```

Trong mô hình bất đồng bộ, `accepted` chỉ có nghĩa hệ thống đã nhận yêu cầu theo hợp đồng. Nó không chứng minh nghiệp vụ đã hoàn tất. Caller cần biết cách tra cứu trạng thái hoặc nhận thông báo kết quả.

## 7. Phân biệt tiếp nhận command và hoàn tất command

Khi command được đưa vào queue, response có thể trả mã định danh và trạng thái ban đầu:

```json
{
  "commandId": "cmd-8f42",
  "status": "accepted",
  "statusUrl": "/commands/cmd-8f42"
}
```

Sau đó, trạng thái có thể chuyển qua các bước:

```mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> Pending
    Pending --> Running
    Running --> Succeeded
    Running --> RetryScheduled
    RetryScheduled --> Running
    Running --> Failed
    Pending --> Cancelled
    Accepted --> Rejected
```

Các hệ thống không nhất thiết dùng đúng các trạng thái này. Điều quan trọng là định nghĩa rõ:

- `accepted`: yêu cầu đã qua bước tiếp nhận và được ghi nhận.
- `pending`: đang chờ worker hoặc thời điểm thực thi.
- `running`: handler đang xử lý.
- `succeeded`: nghiệp vụ hoàn tất thành công.
- `retry_scheduled`: lỗi tạm thời và sẽ được thử lại theo chính sách.
- `failed`: đã dừng sau lỗi không thể retry hoặc hết ngân sách retry.
- `cancelled`: yêu cầu được hủy trước khi bắt đầu hoặc theo quy tắc hủy đã định nghĩa.
- `rejected`: yêu cầu bị từ chối ngay ở bước tiếp nhận.

Không nên dùng một trạng thái `success` cho cả việc enqueue thành công và nghiệp vụ hoàn tất. Hai mốc này có ý nghĩa khác nhau với caller và hệ thống vận hành.

## 8. Command khác Query và Event

Command, Query và Event đều có thể được biểu diễn bằng object/message nhưng mang ý nghĩa khác nhau:

| Loại | Ý nghĩa | Kỳ vọng về tác dụng phụ | Ví dụ |
| --- | --- | --- | --- |
| Command | Yêu cầu hệ thống thực hiện một hành động | Có thể thay đổi trạng thái | `CancelOrder` |
| Query | Yêu cầu đọc dữ liệu hoặc tính kết quả | Không thay đổi trạng thái nghiệp vụ | `GetOrderDetails` |
| Event | Thông báo một sự việc đã xảy ra | Là dữ kiện quá khứ, consumer phản ứng tùy nhu cầu | `OrderCancelled` |

Tên command thường dùng động từ mệnh lệnh: `Create`, `Approve`, `Reserve`, `Cancel`. Event thường mô tả sự kiện đã xảy ra: `OrderCreated`, `PaymentAuthorized`, `InventoryReserved`.

Một command có thể được chấp nhận nhưng chưa thực thi; một event mô tả điều đã xảy ra. Không nên phát `OrderCreated` chỉ vì đã nhận `CreateOrder`. Chỉ phát event khi đơn hàng thực sự được tạo theo quy tắc nghiệp vụ.

Command có thể trả kết quả trong một luồng đồng bộ. Query có thể trả dữ liệu. Event thường không yêu cầu producer chờ consumer hoàn tất. Đây là khác biệt về semantics, không chỉ khác biệt tên lớp.

## 9. Command đồng bộ trong ứng dụng

Command pattern có thể dùng mà không cần queue. Một command bus trong tiến trình nhận command và gọi handler phù hợp, trả kết quả cho caller:

```ts
type CreateOrderCommand = Readonly<{
  customerId: string;
  items: ReadonlyArray<{ sku: string; quantity: number }>;
}>;

type CreateOrderResult = Readonly<{ orderId: string }>;

interface CreateOrderHandler {
  handle(command: CreateOrderCommand): Promise<CreateOrderResult>;
}

class CreateOrderUseCase {
  constructor(private readonly handler: CreateOrderHandler) {}

  execute(command: CreateOrderCommand): Promise<CreateOrderResult> {
    return this.handler.handle(command);
  }
}
```

Caller gửi một yêu cầu có cấu trúc, còn handler được inject từ bên ngoài. Trong ứng dụng lớn, command bus có thể tra cứu handler theo command type và áp dụng middleware như logging, authorization, validation hoặc transaction.

Nếu chỉ có một handler và không cần dispatch động, một interface use case cụ thể có thể đơn giản hơn command bus tổng quát. Không nên tạo bus chỉ để thêm một lớp chuyển tiếp không mang lại lợi ích về ranh giới hoặc điều phối.

## 10. Command bất đồng bộ qua queue

Để thực thi sau, command cần được biểu diễn thành dữ liệu có thể serialize và lưu truyền. Một envelope thường chứa:

- `type`: loại command.
- `schemaVersion`: phiên bản cấu trúc payload.
- `commandId`: định danh duy nhất của yêu cầu.
- `createdAt`: thời điểm tạo yêu cầu.
- `correlationId` hoặc `causationId`: thông tin liên kết với luồng công việc, nếu cần.
- `payload`: dữ liệu nghiệp vụ của command.

Ví dụ:

```json
{
  "type": "ChargePayment",
  "schemaVersion": 1,
  "commandId": "cmd-8f42",
  "createdAt": "2026-12-11T09:00:00.000Z",
  "correlationId": "checkout-92a1",
  "payload": {
    "orderId": "order-2048",
    "amountMinor": 250000,
    "currency": "VND",
    "idempotencyKey": "pay-order-2048"
  }
}
```

Sender không cần biết worker nào sẽ xử lý hoặc worker đang chạy trên máy nào. Queue giữ message theo chính sách lưu trữ và phân phối của nó. Worker nhận envelope, xác thực schema, chuyển thành command có kiểu và gọi handler.

Command lưu trong queue cần dùng dữ liệu đơn giản, ổn định và có thể serialize. Không đưa object chứa connection, callback, closure, class instance phụ thuộc runtime hoặc reference đến bộ nhớ của sender vào payload.

## 11. Lên lịch thực thi và thời điểm có ý nghĩa

Command có thể được lưu để thực hiện tại một thời điểm tương lai, ví dụ gửi hóa đơn vào ngày đã hẹn hoặc đóng một đơn hàng sau khi hết hạn thanh toán.

Một yêu cầu lên lịch cần xác định:

- Thời điểm tuyệt đối hay khoảng thời gian tương đối.
- Múi giờ và quy tắc daylight saving nếu dùng giờ địa phương.
- Thời điểm tạo, thời điểm dự kiến chạy và deadline cuối cùng.
- Hành vi khi scheduler chạy trễ hoặc worker đang dừng.
- Có cho phép thay đổi hoặc hủy command đã lên lịch không.
- Nếu command đến trễ, handler xử lý theo trạng thái hiện tại hay theo snapshot lúc tạo?

Ví dụ, “gửi vào 9 giờ sáng ngày mai tại Hà Nội” cần được chuyển thành thời điểm có múi giờ rõ ràng. Lưu chuỗi “tomorrow 9 AM” có thể gây hiểu sai khi worker chạy ở múi giờ khác hoặc khi dữ liệu được xử lý sau nhiều ngày.

Command có thể chứa `executeAt` hoặc scheduler có thể lưu thời điểm chạy trong metadata riêng. Dù chọn cách nào, semantics cần rõ để tránh handler tự suy đoán thời gian.

## 12. Xử lý command lặp lại và idempotency

Queue thường có thể giao lại message khi worker lỗi, mất kết nối hoặc không gửi acknowledgment kịp. Vì vậy, cùng một command có thể được xử lý nhiều lần. Không nên giả định command chỉ được giao đúng một lần.

**Idempotency** là khả năng xử lý cùng một yêu cầu lặp lại mà không tạo thêm tác dụng phụ ngoài kết quả đã định. Có thể dùng `commandId` hoặc `idempotencyKey` để nhận diện yêu cầu đã xử lý.

Một quy trình thường gồm:

1. Handler nhận command và kiểm tra bảng inbox/deduplication theo `commandId`.
2. Nếu command đã hoàn tất, trả lại kết quả đã lưu hoặc xác nhận đã xử lý.
3. Nếu chưa có, thực hiện thay đổi nghiệp vụ và ghi nhận command cùng kết quả trong cùng transaction khi có thể.
4. Sau khi transaction commit, xác nhận message với broker.

Nếu tác dụng phụ diễn ra ở hệ thống bên ngoài, transaction cục bộ không thể tự bảo đảm toàn bộ thao tác chỉ xảy ra một lần. Cần truyền idempotency key đến provider nếu provider hỗ trợ, lưu trạng thái xử lý và có quy trình đối soát khi kết quả không rõ do timeout.

## 13. Retry, lỗi và dead-letter

Handler có thể gặp lỗi tạm thời như timeout, mất kết nối hoặc rate limit; cũng có thể gặp lỗi không thể khắc phục bằng retry như dữ liệu sai, không đủ quyền hoặc trạng thái nghiệp vụ không cho phép.

Hợp đồng xử lý cần phân biệt:

- **Retryable error:** lỗi có khả năng hết khi thử lại, với backoff và giới hạn rõ.
- **Permanent error:** yêu cầu không hợp lệ hoặc bị từ chối; cần đánh dấu failed/rejected và lưu lý do.
- **Unknown outcome:** hệ thống bên ngoài có thể đã thực hiện tác dụng phụ nhưng phản hồi bị mất; cần idempotency hoặc reconciliation trước khi retry.

Sau khi hết số lần thử, message có thể được chuyển sang dead-letter queue để điều tra. Dead-letter không phải nơi bỏ quên dữ liệu; cần lưu command ID, loại lỗi, số lần giao, thời điểm và thông tin tương quan đủ để xử lý mà không lộ secret.

Không nên retry vô hạn. Retry budget, deadline, backoff, jitter và cảnh báo vận hành giúp giới hạn tải và phát hiện command bị kẹt.

## 14. Đảm bảo không mất command khi ghi dữ liệu và gửi message

Một lỗi phổ biến là cập nhật database rồi gửi command/event đến broker bằng hai thao tác riêng:

1. Ghi đơn hàng vào database thành công.
2. Tiến trình dừng trước khi gửi message.

Khi đó trạng thái đơn hàng đã được lưu nhưng worker không nhận được yêu cầu tiếp theo. Nếu gửi message trước rồi database rollback, worker có thể xử lý một command cho thay đổi chưa commit.

**Transactional Outbox** giải quyết khoảng trống này bằng cách ghi thay đổi nghiệp vụ và bản ghi outbox trong cùng transaction database. Một publisher đọc outbox và gửi message đến broker; sau khi gửi, nó đánh dấu bản ghi đã được phát. Publisher có thể gửi trùng khi gặp lỗi ở giữa, do đó consumer vẫn cần idempotency.

Outbox giúp bảo đảm command/event cần phát được lưu bền vững cùng thay đổi dữ liệu trong một transaction cục bộ. Nó không tự bảo đảm giao nhận end-to-end đúng một lần.

## 15. Bảo mật và dữ liệu trong command

Command có thể được lưu trên disk, queue, log hoặc hệ thống quan sát trong một khoảng thời gian dài. Vì vậy, payload chỉ nên chứa dữ liệu thực sự cần để xử lý.

- Không đưa mật khẩu, access token, private key hoặc secret vào command.
- Không tin `actorId`, `tenantId` hoặc quyền do client tùy ý gửi; xác định chúng từ context đã xác thực ở ranh giới đáng tin cậy.
- Handler cần kiểm tra quyền và trạng thái nghiệp vụ tại thời điểm thực thi, vì quyền có thể bị thu hồi sau khi command được enqueue.
- Hạn chế dữ liệu cá nhân trong payload và log; dùng ID tham chiếu khi có thể.
- Kiểm tra schema, kích thước, enum và giới hạn đầu vào trước khi xử lý.
- Xác định chính sách retention, mã hóa và quyền truy cập queue/dead-letter.

Việc command được chấp nhận không đồng nghĩa quyền thực hiện hành động đã được bảo đảm mãi mãi. Với các thao tác nhạy cảm, handler cần xác thực lại ngữ cảnh và điều kiện trước khi tạo tác dụng phụ.

## 16. Versioning và tương thích command

Command có thể tồn tại trong queue lâu hơn vòng đời của một lần deploy. Producer phiên bản mới có thể gửi payload mà worker phiên bản cũ chưa hiểu; worker mới có thể nhận message được tạo từ phiên bản trước.

Hãy quản lý:

- Phiên bản schema hoặc message type.
- Trường bắt buộc, trường tùy chọn và giá trị mặc định.
- Cách xử lý trường hoặc enum chưa biết.
- Quy tắc chuyển đổi payload cũ sang command nội bộ hiện tại.
- Thời gian hỗ trợ phiên bản cũ và cách xử lý message tồn đọng.
- Khả năng chạy đồng thời nhiều worker phiên bản khác nhau.

Không nên serialize trực tiếp tên class nội bộ rồi coi tên class là hợp đồng bền vững. Dùng message type và schema có version, sau đó adapter chuyển envelope thành kiểu command nội bộ. Điều này cho phép refactor class mà không buộc mọi message đã lưu phải đổi theo.

## 17. Command có thể hủy hoặc hoàn tác không?

Một command đã được tạo không nhất thiết có thể hủy hoặc undo. Khả năng này phụ thuộc trạng thái thực thi và quy tắc nghiệp vụ.

- Nếu command còn pending, scheduler hoặc queue có thể hỗ trợ hủy trước khi worker nhận.
- Nếu handler đã bắt đầu, hủy có thể chỉ là yêu cầu hợp tác; handler cần kiểm tra cancellation token ở các điểm an toàn.
- Nếu tác dụng phụ đã commit, không thể giả định xóa command sẽ khôi phục trạng thái cũ.
- Với nghiệp vụ phân tán, có thể cần một **compensating command** như `RefundPayment` hoặc `ReleaseReservation` để bù trừ hành động đã xảy ra.

Command history có thể giúp audit và điều tra, nhưng tự nó không cung cấp undo an toàn. Hãy mô tả rõ semantics hủy, hoàn tác, bù trừ và các trạng thái không thể đảo ngược.

## 18. Kiểm thử Command và Handler

Command pattern tạo ranh giới rõ để kiểm thử từng phần:

| Tầng kiểm thử | Điều cần xác nhận | Dependency phù hợp |
| --- | --- | --- |
| Command validation | Payload đúng kiểu, miền giá trị và quy tắc đầu vào | Dữ liệu trực tiếp |
| Handler unit test | Quy tắc nghiệp vụ, quyền, tác dụng phụ được yêu cầu | Fake/stub cho port |
| Command bus test | Command type được chuyển đúng handler, middleware đúng thứ tự | Fake handler hoặc registry test |
| Serialization contract | Envelope encode/decode giữ đúng schema và version | Serializer thực tế |
| Queue integration | Ack, retry, visibility timeout, dead-letter và redelivery | Broker test hoặc môi trường tương thích |
| Outbox integration | Thay đổi nghiệp vụ và outbox commit/rollback cùng nhau | Database test |
| End-to-end | Luồng tiếp nhận, thực thi và tra cứu trạng thái | Các thành phần tích hợp |

Ví dụ handler unit test có thể inject fake `PaymentPort` để xác nhận command hợp lệ gọi đúng số tiền và idempotency key. Một integration test riêng cần xác minh adapter thanh toán ánh xạ response, lỗi và timeout của provider đúng hợp đồng.

Với command bất đồng bộ, nên kiểm thử trường hợp message được giao hai lần, worker dừng trước acknowledgment, handler lỗi tạm thời, command hết hạn và command có schema cũ. Test cần chứng minh kết quả nghiệp vụ và trạng thái được ghi nhận, không chỉ chứng minh hàm handler đã được gọi.

## 19. Những anti-pattern thường gặp

**Command chỉ là một lớp bọc không có ý nghĩa:** nếu object chỉ chứa một tham số rồi gọi lại ngay một phương thức không tạo ranh giới hoặc khả năng điều phối, command có thể làm tăng lớp mà không đem lại lợi ích.

**Command chứa cả hành vi và phụ thuộc hạ tầng:** nhét database connection, HTTP client hoặc callback vào command khiến nó khó serialize và gắn với môi trường tạo ra nó. Command nên mô tả yêu cầu bằng dữ liệu.

**Dùng command cho truy vấn thuần túy:** query có semantics đọc; đặt tên command cho thao tác chỉ đọc làm mờ ý nghĩa và gây nhầm lẫn về tác dụng phụ.

**Coi enqueue là hoàn tất:** response `accepted` không chứng minh handler đã chạy. Cần trạng thái và cách tra cứu kết quả.

**Giả định message chỉ được xử lý một lần:** redelivery có thể xảy ra. Thiết kế handler idempotent và quản lý tác dụng phụ.

**Retry mọi lỗi:** lỗi vĩnh viễn hoặc unknown outcome có thể tạo tác dụng phụ trùng. Phân loại lỗi, giới hạn retry và dùng reconciliation khi cần.

**Đưa dữ liệu nhạy cảm vào payload:** queue, log và dead-letter có thể lưu lâu. Giảm dữ liệu, phân quyền và áp dụng retention phù hợp.

**Không version schema:** message tồn đọng có thể không tương thích với worker mới. Dùng schema version và migration/adapter.

**Dùng command bus tổng quát quá mức:** một bus có nhiều tầng registry, reflection và middleware nhưng không có nhu cầu thực tế sẽ làm luồng xử lý khó theo dõi. Bắt đầu với hợp đồng đơn giản và mở rộng theo nhu cầu.

## 20. Quy trình áp dụng Command pattern

Khi cần tách bên gửi khỏi thời điểm hoặc nơi thực thi, có thể tiến hành:

1. **Xác định ý định:** viết rõ hành động mà caller yêu cầu và kết quả mong muốn.
2. **Thiết kế command data:** chọn tên, trường dữ liệu, định danh, thời điểm và semantics; giữ payload tối thiểu.
3. **Xác định handler owner:** chọn module sở hữu quy tắc và trạng thái cần thay đổi.
4. **Định nghĩa port:** handler phụ thuộc abstraction cho database, API hoặc broker cần thiết.
5. **Chọn thời điểm thực thi:** đồng bộ, queue, scheduler hoặc batch dựa trên nhu cầu latency và độ bền.
6. **Quy định kết quả:** phân biệt accepted, running, succeeded, failed, retry và cancelled.
7. **Bảo vệ xử lý lặp:** command ID, idempotency key, inbox/outbox hoặc đối soát theo tác dụng phụ.
8. **Quản lý lỗi và version:** retry policy, dead-letter, schema version và thời gian hỗ trợ.
9. **Kiểm thử ranh giới:** handler, bus, serializer, queue và adapter ở tầng phù hợp.
10. **Quan sát vận hành:** theo dõi queue depth, command age, thời gian xử lý, retry, failure và dead-letter.

Không nên chọn xử lý bất đồng bộ chỉ vì queue có sẵn. Nếu caller cần kết quả ngay và quy trình ngắn, command đồng bộ trong tiến trình có thể đủ. Chỉ tách thời điểm thực thi khi có nhu cầu rõ về độ bền, tải, retry, lịch chạy hoặc quyền sở hữu.

## 21. Checklist tự đánh giá

Trước khi đưa command vào hệ thống, hãy xác nhận:

- [ ] Tên command diễn đạt một ý định nghiệp vụ cụ thể.
- [ ] Payload chỉ chứa dữ liệu cần thiết và có thể serialize nếu phải lưu/chuyển đi.
- [ ] Caller phụ thuộc vào command contract hoặc bus abstraction, không cần biết handler cụ thể.
- [ ] Có handler sở hữu việc thực thi và quy tắc nghiệp vụ.
- [ ] Handler phụ thuộc vào port thay vì SDK hoặc chi tiết hạ tầng trực tiếp.
- [ ] Đã quyết định xử lý đồng bộ, bất đồng bộ, theo lịch hay theo batch.
- [ ] Đã phân biệt trạng thái tiếp nhận với trạng thái hoàn tất.
- [ ] Có command ID/idempotency strategy cho redelivery và retry.
- [ ] Lỗi tạm thời, lỗi vĩnh viễn và unknown outcome có cách xử lý riêng.
- [ ] Schema có version và chính sách tương thích với message tồn đọng.
- [ ] Quyền và trạng thái nghiệp vụ được kiểm tra tại thời điểm thực thi phù hợp.
- [ ] Payload, log và dead-letter không chứa secret hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] Có test cho handler, contract, queue/outbox và các tình huống giao lặp.
- [ ] Có metric và quy trình xử lý command bị kẹt hoặc thất bại.

## 22. Kết luận

Command đóng gói một yêu cầu thành dữ liệu có tên và hợp đồng rõ ràng. Sender tạo command; invoker hoặc command bus chuyển nó đến handler; handler thực thi thông qua các port mà nó cần. Cách tổ chức này giảm phụ thuộc trực tiếp giữa caller và implementation, đồng thời cho phép lựa chọn thời điểm thực thi phù hợp.

Command có thể chạy ngay trong tiến trình, được đưa vào queue hoặc được lên lịch. Khi tách thời điểm gửi và thực thi, hệ thống phải định nghĩa rõ trạng thái accepted so với completed, schema version, retry, idempotency, bảo mật và cách tra cứu kết quả. Khi các semantics này được công bố và kiểm thử ở đúng ranh giới, Command pattern giúp các thành phần cộng tác qua hợp đồng ổn định và thay đổi triển khai độc lập hơn.
