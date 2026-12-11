# Theo dõi luồng xử lý khi mất đường gọi trực tiếp

## Mục tiêu bài học

Trong một luồng gọi trực tiếp, ta thường lần theo stack từ caller đến callee để biết một request đã đi qua những hàm nào. Nhưng khi các thành phần giao tiếp qua event, message broker, queue, callback hoặc tác vụ nền, producer có thể kết thúc trước khi consumer bắt đầu. Không còn một call stack liên tục để giải thích toàn bộ quá trình.

Để theo dõi luồng xử lý trong kiến trúc hướng sự kiện, cần kết hợp ngữ cảnh truy vết (trace context), định danh nghiệp vụ, quan hệ nhân quả giữa message và event, log có cấu trúc cùng trạng thái xử lý. Một ID duy nhất hoặc một dòng log đơn lẻ thường không đủ để tái dựng luồng.

Trong thiết kế liên kết lỏng (Loose Coupling), việc theo dõi tốt giúp các thành phần độc lập về thời gian và triển khai nhưng vẫn có thể quan sát được cách chúng cộng tác. Sau bài học, bạn có thể:

- Phân biệt call stack trực tiếp với luồng xử lý qua message/event.
- Dùng trace ID, span ID, correlation ID và causation ID đúng mục đích.
- Truyền trace context qua header hoặc metadata của message.
- Theo dõi producer, broker, consumer, retry và các nhánh fan-out.
- Phân tích lỗi khi event bị trễ, trùng, sai thứ tự hoặc không được xử lý.
- Kết hợp distributed tracing, structured logging, metrics và trạng thái nghiệp vụ.
- Tránh các lỗi quan sát như mất context, gộp nhầm nhiều luồng hoặc đưa ID có cardinality cao vào metric label.

## 1. Vì sao mất đường gọi trực tiếp làm việc truy vết khó hơn?

Với giao tiếp đồng bộ, một request thường đi qua một chuỗi lời gọi:

```mermaid
flowchart LR
    A[HTTP Controller] --> B[Order Service]
    B --> C[Payment Adapter]
    C --> D[Payment Provider]
    D --> C
    C --> B
    B --> A
```

Ta có thể dùng stack trace, log trong cùng request hoặc một trace để nhìn thấy các span lồng nhau. Quan hệ caller/callee tương đối rõ vì lời gọi bắt đầu ở một thành phần và chờ thành phần kế tiếp trả kết quả.

Với giao tiếp qua event, luồng có thể như sau:

```mermaid
flowchart TD
    A[Order Service] -->|publish OrderPaid| Q[(Message Broker)]
    Q -->|deliver| B[Receipt Worker]
    Q -->|deliver| C[Analytics Consumer]
    B --> D[Email Provider]
    C --> E[Analytics Store]
```

`OrderService` có thể kết thúc request sau khi message được broker chấp nhận. `ReceiptWorker` và `AnalyticsConsumer` chạy sau đó, có thể ở process, máy hoặc thời điểm khác. Không có lời gọi trực tiếp từ `OrderService` đến hai consumer trong call stack của request ban đầu.

Điều này tạo ra một số câu hỏi:

- Message nào được tạo từ thao tác nghiệp vụ nào?
- Consumer nào đã nhận message và đã xử lý đến bước nào?
- Một event có tạo ra nhiều nhánh công việc không?
- Một lần retry thuộc cùng lần xử lý hay là một attempt mới?
- Message đã được publish nhưng chưa được consume, hay consumer đã xử lý nhưng acknowledgement bị mất?
- Một lỗi xảy ra ở consumer có liên quan đến request ban đầu nào?

Muốn trả lời, cần biểu diễn cả định danh và quan hệ nhân quả, rồi truyền ngữ cảnh qua ranh giới bất đồng bộ.

## 2. Phân biệt các loại định danh

Không nên dùng một ID cho mọi mục đích. Mỗi định danh mô tả một góc nhìn khác nhau của luồng xử lý.

| Định danh | Ý nghĩa | Phạm vi thường dùng |
|---|---|---|
| `traceId` | Định danh một distributed trace, gom các span liên quan trong một lần truy vết kỹ thuật | Quan sát một request hoặc một chuỗi xử lý được liên kết |
| `spanId` | Định danh một đơn vị công việc/thời gian trong trace | Một thao tác như publish, consume, gọi database hoặc gọi provider |
| `parentSpanId` | Cho biết span được tạo trong ngữ cảnh của span nào | Biểu diễn quan hệ cha/con trong trace |
| `correlationId` | Định danh một luồng nghiệp vụ cần được theo dõi xuyên qua nhiều message hoặc service | Một đơn hàng, workflow hoặc yêu cầu nghiệp vụ |
| `causationId` | Định danh message/event đã trực tiếp gây ra message/event hiện tại | Quan hệ nguyên nhân giữa các thông điệp |
| `eventId` / `messageId` | Định danh duy nhất một event hoặc message cụ thể | Deduplication, audit, retry và tra cứu message |
| `attempt` / delivery count | Số lần broker hoặc worker thử giao/xử lý | Phân tích retry và poison message |

### 2.1. Trace ID không phải correlation ID

`traceId` phục vụ telemetry. Nó có thể thay đổi khi một workflow kéo dài nhiều giờ, được tiếp tục bởi scheduler hoặc được tách thành nhiều trace độc lập. Sampling cũng có thể khiến một phần trace không được lưu đầy đủ.

`correlationId` phục vụ việc liên kết nghiệp vụ. Nó có thể được tạo khi bắt đầu một đơn hàng hoặc workflow và được giữ trong các message liên quan trong suốt vòng đời nghiệp vụ. Một correlation ID có thể xuất hiện trong nhiều trace kỹ thuật khác nhau.

Ví dụ, một đơn hàng được tạo trong request đầu tiên, sau đó thanh toán, gửi biên nhận và đối soát qua các worker khác nhau. Mỗi giai đoạn có thể tạo trace riêng, nhưng cùng mang `correlationId` của đơn hàng.

### 2.2. Causation ID không phải parent span ID

`causationId` mô tả quan hệ nghiệp vụ/message: event nào đã gây ra event hiện tại. `parentSpanId` mô tả quan hệ giữa các span trong trace. Chúng có thể cùng chỉ về một thao tác nguồn nhưng không đồng nghĩa.

Một consumer có thể tạo nhiều event từ một message. Mỗi event có `causationId` là message đầu vào, trong khi các span xử lý và publish được nối bằng quan hệ parent/child hoặc span link theo mô hình tracing.

## 3. Thiết kế envelope để giữ ngữ cảnh nghiệp vụ

Một message envelope có thể chứa payload nghiệp vụ cùng metadata phục vụ theo dõi:

```typescript
type MessageEnvelope<T> = Readonly<{
  messageId: string;
  messageType: string;
  schemaVersion: number;
  occurredAt: string;
  correlationId: string;
  causationId?: string;
  payload: T;
  headers: Readonly<Record<string, string>>;
}>;
```

Ví dụ event thanh toán thành công:

```typescript
type OrderPaid = Readonly<{
  orderId: string;
  customerId: string;
  amount: number;
  currency: string;
}>;

const event: MessageEnvelope<OrderPaid> = {
  messageId: "evt-7f31",
  messageType: "OrderPaid",
  schemaVersion: 1,
  occurredAt: "2026-12-11T09:30:00.000Z",
  correlationId: "order-flow-2048",
  causationId: "cmd-91a2",
  payload: {
    orderId: "ORD-2048",
    customerId: "CUS-100",
    amount: 1250000,
    currency: "VND",
  },
  headers: {},
};
```

Envelope giúp tách metadata vận chuyển khỏi payload nghiệp vụ. Consumer có thể đọc `correlationId`, `messageId` và `causationId` mà không cần nhét các trường quan sát vào entity miền.

### 3.1. Nguyên tắc chọn ID

- `messageId` cần ổn định khi broker giao lại cùng một message; đừng tạo ID mới cho mỗi delivery attempt.
- `correlationId` nên được tạo ở ranh giới bắt đầu workflow nếu chưa có, rồi truyền tiếp qua các bước nghiệp vụ liên quan.
- `causationId` nên trỏ đến message/event trực tiếp gây ra message mới, không phải lúc nào cũng trỏ về message đầu tiên của cả workflow.
- `traceId` và `spanId` nên do hệ thống tracing quản lý hoặc được tạo theo chuẩn instrumentation, không tự chế định dạng riêng nếu đã dùng OpenTelemetry/W3C Trace Context.
- Không đưa thông tin bí mật, token xác thực hoặc dữ liệu cá nhân không cần thiết vào metadata tracing.

## 4. Truyền trace context qua ranh giới message

Distributed tracing chia luồng thành các span. Khi một thành phần gửi message, nó cần inject trace context vào metadata để consumer có thể tiếp tục trace hoặc tạo span liên kết.

Với hệ sinh thái OpenTelemetry, context propagation thường dùng W3C Trace Context qua các trường như `traceparent` và có thể có `tracestate`. Tên header cụ thể của broker phụ thuộc adapter, nhưng nguyên tắc là giữ nguyên giá trị context khi serialize và extract ở consumer.

### 4.1. Producer tạo span publish

Pseudocode TypeScript:

```typescript
async function publishOrderPaid(
  event: OrderPaid,
  broker: MessageBroker,
  tracer: Tracer,
): Promise<void> {
  await tracer.startActiveSpan("orders.publish OrderPaid", async (span) => {
    try {
      const headers: Record<string, string> = {};
      propagation.inject(context.active(), headers);

      await broker.publish({
        messageId: createMessageId(),
        messageType: "OrderPaid",
        correlationId: event.orderId,
        payload: event,
        headers,
      });
    } catch (error) {
      span.recordException(error);
      span.setStatus({ code: "ERROR" });
      throw error;
    } finally {
      span.end();
    }
  });
}
```

Đây là pseudocode minh họa luồng instrumentation; API thực tế phụ thuộc phiên bản OpenTelemetry SDK và thư viện broker. Điểm quan trọng là inject context đang hoạt động vào message headers trước khi publish, đồng thời ghi nhận lỗi và kết thúc span.

### 4.2. Consumer extract context và tạo span xử lý

```typescript
async function handleOrderPaid(
  message: BrokerMessage<OrderPaid>,
  tracer: Tracer,
): Promise<void> {
  const parentContext = propagation.extract(context.active(), message.headers);

  await context.with(parentContext, async () => {
    await tracer.startActiveSpan("receipt.consume OrderPaid", async (span) => {
      try {
        logger.info("Handling OrderPaid", {
          messageId: message.messageId,
          correlationId: message.correlationId,
        });

        await receiptService.sendForOrder(message.payload.orderId);
      } catch (error) {
        span.recordException(error);
        span.setStatus({ code: "ERROR" });
        throw error;
      } finally {
        span.end();
      }
    });
  });
}
```

Consumer extract context từ message trước khi tạo span xử lý. Khi backend tracing hỗ trợ và context được truyền đúng, trace có thể nối producer với consumer dù hai phần chạy ở thời điểm khác nhau.

### 4.3. Khi nào dùng parent-child, khi nào dùng span link?

Nếu một message được tạo trực tiếp từ một thao tác và consumer tiếp tục đúng trace context đó, span consumer có thể là hậu duệ của span producer theo mô hình parent-child.

Nhưng có trường hợp quan hệ không còn là cây đơn giản:

- Một consumer xử lý batch gồm nhiều message từ nhiều trace.
- Một workflow chạy theo lịch sau nhiều giờ.
- Một event được tạo từ nhiều nguồn đầu vào.
- Một worker xử lý message độc lập nhưng cần liên kết với trace gốc.

Trong những trường hợp đó, span link có thể mô tả quan hệ giữa các trace/span mà không ép chúng thành quan hệ cha/con giả tạo. Hãy chọn mô hình phù hợp với causality thực tế và khả năng của tracing SDK.

## 5. Theo dõi luồng end-to-end qua producer, broker và consumer

Một message flow thường có ít nhất ba giai đoạn:

1. **Producer:** tạo event và publish.
2. **Broker/transport:** nhận, lưu, định tuyến và giao message.
3. **Consumer:** nhận message, xử lý, commit kết quả và acknowledgement.

```mermaid
sequenceDiagram
    participant API as Order API
    participant P as Event Publisher
    participant Q as Message Broker
    participant W as Receipt Worker
    participant E as Email Provider
    API->>P: Complete order
    P->>Q: Publish OrderPaid + trace context
    Q-->>P: Accepted / message ID
    Note over API,Q: Request có thể kết thúc tại đây
    Q->>W: Deliver message
    W->>E: Send receipt
    E-->>W: Accepted
    W-->>Q: Ack message
```

Khi điều tra một message, cần tìm được bằng chứng ở từng giai đoạn:

| Giai đoạn | Bằng chứng nên ghi nhận | Câu hỏi chẩn đoán |
|---|---|---|
| Producer | Trace/span publish, message ID, correlation ID, kết quả publish | Ứng dụng có tạo và gửi message không? |
| Broker | Enqueue time, topic/queue, partition, delivery count, consumer lag | Message đã được nhận, đang chờ hay bị dead-letter? |
| Consumer | Span consume/process, message ID, attempt, kết quả handler | Consumer có nhận và xử lý message không? |
| Side effect | Span gọi provider/database, operation ID, kết quả commit | Tác dụng phụ đã xảy ra chưa? |
| Acknowledgement | Ack/nack, offset commit hoặc trạng thái job | Broker đã được báo xử lý thành công chưa? |

Không phải broker nào cũng cung cấp mọi metadata. Hãy tận dụng metric, log và công cụ quản trị của transport đang dùng, đồng thời không giả định enqueue thành công đồng nghĩa consumer đã xử lý thành công.

## 6. Dùng correlation ID để theo dõi workflow nghiệp vụ

Một workflow có thể tạo nhiều event và chạy qua nhiều trace. `correlationId` cho phép tìm tất cả message liên quan đến cùng một hành trình nghiệp vụ.

Ví dụ workflow đơn hàng:

```mermaid
flowchart TD
    C[CheckoutRequested] --> P[PaymentAuthorized]
    P --> O[OrderConfirmed]
    O --> R[ReceiptRequested]
    O --> I[InventoryReserved]
    R --> S[ReceiptSent]
    I --> F[FulfillmentStarted]
```

Các event có thể mang cùng `correlationId` là mã workflow/đơn hàng. Mỗi event có `messageId` riêng và `causationId` trỏ đến event trực tiếp gây ra nó.

Ví dụ:

| Event | `messageId` | `correlationId` | `causationId` |
|---|---|---|---|
| `CheckoutRequested` | `m-100` | `flow-2048` | Không có |
| `PaymentAuthorized` | `m-101` | `flow-2048` | `m-100` |
| `OrderConfirmed` | `m-102` | `flow-2048` | `m-101` |
| `ReceiptRequested` | `m-103` | `flow-2048` | `m-102` |
| `InventoryReserved` | `m-104` | `flow-2048` | `m-102` |

`ReceiptRequested` và `InventoryReserved` là hai nhánh cùng phát sinh từ `OrderConfirmed`. Không nên suy ra thứ tự giữa hai nhánh chỉ vì chúng có cùng correlation ID.

### 6.1. Correlation không chứng minh causation

Hai event có cùng `correlationId` nghĩa là chúng thuộc cùng một workflow hoặc phạm vi nghiệp vụ được định nghĩa. Điều đó không chứng minh event A trực tiếp gây ra event B.

Để hiểu quan hệ nguyên nhân, dùng `causationId`, trace relationship hoặc trạng thái workflow. Nếu thiếu thông tin causation, chỉ nên kết luận các event có liên quan theo correlation, không tự suy ra thứ tự hoặc quan hệ nhân quả.

### 6.2. Correlation ID cần có phạm vi rõ

Một correlation ID có thể đại diện cho:

- một request người dùng;
- một đơn hàng;
- một saga/workflow;
- một lần chạy batch;
- một yêu cầu tích hợp từ đối tác.

Hãy định nghĩa phạm vi và nơi tạo ID. Nếu cùng một ID được tái sử dụng cho nhiều workflow không liên quan, việc tìm log sẽ gộp nhầm các luồng. Nếu mỗi message tự tạo correlation ID mới, khả năng theo dõi end-to-end bị mất.

## 7. Theo dõi fan-out, fan-in và batch

### 7.1. Fan-out

Một event có thể kích hoạt nhiều consumer độc lập. Mỗi consumer cần tạo span xử lý riêng và giữ thông tin liên kết về event nguồn.

```mermaid
flowchart TD
    E[OrderConfirmed]
    E --> R[Receipt Consumer]
    E --> I[Inventory Consumer]
    E --> A[Analytics Consumer]
```

Khi một nhánh thất bại, không nên kết luận toàn workflow thất bại nếu các nhánh khác đã thành công. Cần theo dõi trạng thái từng nhánh và quy tắc hoàn tất tổng thể.

### 7.2. Fan-in

Một bước tổng hợp có thể chờ nhiều kết quả:

```mermaid
flowchart TD
    R[Receipt Sent]
    I[Inventory Reserved]
    P[Payment Captured]
    R --> F[Order Fulfillment Gate]
    I --> F
    P --> F
```

Bước tổng hợp cần biết điều kiện nào là bắt buộc, timeout ra sao và xử lý kết quả đến trễ thế nào. Trace có thể hiển thị các nhánh, còn workflow state machine quyết định khi nào bước tổng hợp được phép tiếp tục.

### 7.3. Batch chứa nhiều message

Khi worker nhận một batch gồm nhiều message, không nên gán tất cả vào một quan hệ parent-child đơn giản nếu chúng đến từ các trace khác nhau. Có thể tạo một span xử lý batch và liên kết nó với context của từng message bằng span links. Mỗi message vẫn cần message ID, correlation ID và kết quả xử lý riêng.

Nếu một phần batch thất bại, cần ghi nhận chính xác message nào đã thành công, message nào cần retry và message nào đã bị loại. Một log “batch failed” chung không đủ để đối soát.

## 8. Retry, duplicate và thứ tự message

Trong hệ thống message, delivery có thể được lặp lại. Một consumer có thể xử lý side effect thành công nhưng chết trước khi acknowledgement được ghi nhận. Broker giao lại message và consumer nhận cùng message lần nữa.

### 8.1. Giữ message ID ổn định qua retry

Khi cùng một message được giao lại, `messageId` nên giữ nguyên. Delivery attempt có thể tăng, nhưng không tạo message ID mới cho cùng một message chỉ vì broker retry.

```typescript
type DeliveryMetadata = Readonly<{
  messageId: string;
  deliveryAttempt: number;
  receivedAt: string;
}>;
```

Nhờ vậy, log có thể phân biệt một message được giao nhiều lần với nhiều message khác nhau trong cùng workflow.

### 8.2. Idempotent consumer

Consumer cần tránh thực hiện side effect lặp khi nhận lại cùng message. Một cách phổ biến là lưu message ID đã xử lý trong cùng transaction với thay đổi nghiệp vụ:

```typescript
async function consumeOrderPaid(
  message: MessageEnvelope<OrderPaid>,
): Promise<void> {
  await database.transaction(async (tx) => {
    const alreadyProcessed = await tx.processedMessages.exists(message.messageId);
    if (alreadyProcessed) return;

    await receiptRepository.createIfAbsent(tx, message.payload.orderId);
    await tx.processedMessages.insert({ messageId: message.messageId });
  });
}
```

Ví dụ giả định việc tạo biên nhận và đánh dấu message đã xử lý cùng nằm trong một transaction. Nếu side effect là gọi provider bên ngoài, không thể tự động đưa provider vào transaction database; cần idempotency key, outbox/inbox hoặc quy trình đối soát thích hợp.

### 8.3. Theo dõi retry và dead-letter

Log nên ghi:

- message ID và correlation ID;
- consumer và queue/topic;
- delivery attempt;
- loại lỗi và nguyên nhân;
- thời điểm retry tiếp theo nếu có;
- trạng thái dead-letter hoặc bị từ chối.

Không đưa toàn bộ payload nhạy cảm vào log để tiện tìm kiếm. Chỉ ghi metadata cần thiết và tham chiếu an toàn đến bản ghi khi cần điều tra.

### 8.4. Thứ tự message

Nếu nghiệp vụ yêu cầu xử lý theo thứ tự, cần biết broker bảo đảm thứ tự trong phạm vi nào: partition, key, queue hay consumer. Việc có cùng correlation ID không tự đảm bảo message được giao theo thứ tự.

Có thể dùng sequence number hoặc aggregate version để phát hiện message đến trễ hoặc thiếu:

```typescript
type OrderEventMetadata = Readonly<{
  orderId: string;
  aggregateVersion: number;
  messageId: string;
}>;
```

Consumer có thể so sánh version hiện tại với version event để quyết định áp dụng, chờ, bỏ qua event cũ hoặc yêu cầu đồng bộ lại. Chính sách cần phù hợp với mô hình event và khả năng replay.

## 9. Theo dõi trạng thái workflow, không chỉ trace

Distributed trace là dữ liệu quan sát kỹ thuật; nó không nên là nguồn sự thật duy nhất về trạng thái nghiệp vụ. Trace có thể bị sampling, hết thời gian lưu hoặc không được truyền đầy đủ qua một adapter. Workflow quan trọng cần trạng thái bền vững riêng.

Ví dụ:

```typescript
type OrderWorkflowState = Readonly<{
  orderId: string;
  correlationId: string;
  payment: "PENDING" | "AUTHORIZED" | "FAILED";
  receipt: "PENDING" | "SENT" | "FAILED";
  inventory: "PENDING" | "RESERVED" | "FAILED";
  updatedAt: string;
}>;
```

Workflow state giúp trả lời câu hỏi “đơn hàng đang ở bước nào?” kể cả khi trace không còn đầy đủ. Trace giúp trả lời “vì sao bước này chậm hoặc lỗi?”. Hai loại dữ liệu bổ sung cho nhau.

### 9.1. Dùng trạng thái cho quy trình dài

Với quy trình kéo dài, có thể lưu từng transition:

| Transition | Trạng thái trước | Trạng thái sau | Message liên quan |
|---|---|---|---|
| Payment authorized | `PAYMENT_PENDING` | `PAYMENT_AUTHORIZED` | `m-101` |
| Receipt requested | `RECEIPT_PENDING` | `RECEIPT_QUEUED` | `m-103` |
| Receipt sent | `RECEIPT_QUEUED` | `RECEIPT_SENT` | `m-109` |
| Inventory reserved | `INVENTORY_PENDING` | `INVENTORY_RESERVED` | `m-110` |

Nhờ đó có thể xác định bước đang chờ, bước thất bại và message cần retry hoặc đối soát.

### 9.2. Phân biệt trạng thái message và trạng thái nghiệp vụ

Message được broker acknowledge không nhất thiết có nghĩa nghiệp vụ đã hoàn tất toàn bộ. Nó chỉ có thể có nghĩa consumer đã xử lý message theo semantics của queue. Workflow có thể còn chờ các nhánh khác.

Ngược lại, nghiệp vụ có thể đã hoàn tất nhưng acknowledgement bị mất, khiến broker giao lại message. Vì vậy cần tách:

- trạng thái vận chuyển: queued, delivered, acknowledged, retried, dead-lettered;
- trạng thái xử lý consumer: started, succeeded, failed;
- trạng thái nghiệp vụ: payment authorized, order confirmed, receipt sent.

## 10. Structured logging và metrics

Trace không thay thế log và metrics.

### 10.1. Structured logging

Log nên là dữ liệu có trường rõ ràng, không chỉ là chuỗi tự do:

```typescript
logger.info("Message processed", {
  messageId: message.messageId,
  correlationId: message.correlationId,
  causationId: message.causationId,
  traceId: activeTraceId(),
  consumer: "receipt-worker",
  messageType: message.messageType,
  deliveryAttempt: metadata.deliveryAttempt,
  outcome: "succeeded",
});
```

Các trường này giúp lọc theo message, workflow, consumer hoặc trace. Hãy dùng cùng tên trường và kiểu dữ liệu giữa các service để việc truy vấn nhất quán.

### 10.2. Metrics

Metrics phù hợp để theo dõi xu hướng và sức khỏe hệ thống:

- số message được publish/consume;
- tỷ lệ xử lý thành công/thất bại;
- queue depth và consumer lag;
- thời gian chờ trong queue;
- thời gian xử lý của consumer;
- retry rate và dead-letter count;
- số message bị từ chối hoặc quá hạn.

Không dùng `messageId`, `correlationId`, `orderId` hoặc `traceId` làm label metric có cardinality cao. Một label duy nhất cho mỗi message có thể làm hệ thống metrics phình rất nhanh. Các ID này phù hợp hơn với trace hoặc structured log.

### 10.3. Trace, log và metric trả lời các câu hỏi khác nhau

| Tín hiệu | Câu hỏi chính | Ví dụ |
|---|---|---|
| Trace | Một luồng cụ thể đi qua đâu và chậm ở đâu? | Consumer mất 4 giây gọi provider |
| Log | Tại sao một bước thành công hoặc thất bại? | Provider trả lỗi rate limit ở attempt 3 |
| Metric | Sự cố xảy ra rộng đến mức nào và xu hướng ra sao? | Queue lag tăng liên tục trong 10 phút |
| Workflow state | Nghiệp vụ hiện đang ở trạng thái nào? | Đơn hàng đã thanh toán nhưng biên nhận còn pending |

Khi điều tra, có thể bắt đầu từ metric phát hiện bất thường, lọc log để tìm message/correlation ID, rồi mở trace liên quan và kiểm tra workflow state.

## 11. Chẩn đoán khi không thấy đường xử lý liên tục

Một trace không đầy đủ không nhất thiết có nghĩa message không được xử lý. Có thể context propagation bị mất, sampling loại span, consumer chạy ở trace mới hoặc hệ thống không instrument broker.

Hãy chẩn đoán theo các bước:

1. Tìm message bằng `messageId` hoặc `correlationId` trong structured log.
2. Kiểm tra producer có ghi nhận publish thành công và broker có message không.
3. Kiểm tra queue/topic, partition, consumer lag, delivery count và dead-letter.
4. Tìm log/span ở consumer theo message ID và trace context đã truyền.
5. Kiểm tra handler có bắt đầu, hoàn tất, lỗi hoặc bị timeout không.
6. Kiểm tra side effect có được commit trước khi acknowledgement không.
7. Nếu message được retry, so sánh attempt và xác nhận message ID có giữ nguyên không.
8. Kiểm tra workflow state để biết nghiệp vụ đã tiến đến bước nào.
9. Nếu trace bị đứt, xác định ranh giới nào không inject/extract context hoặc tạo trace link.

### 11.1. Một số triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Producer có log nhưng không có consumer span | Message chưa được giao, consumer chưa instrument hoặc trace context bị mất | Kiểm tra broker, consumer lag và message headers |
| Có consumer log nhưng trace ID khác | Consumer tạo trace mới hoặc context không được extract | Kiểm tra propagation adapter và span links |
| Cùng message xuất hiện nhiều lần | Redelivery/retry hoặc producer publish trùng | So sánh message ID, delivery attempt và idempotency record |
| Workflow dừng sau một nhánh | Consumer lỗi, message dead-letter hoặc bước tổng hợp chưa đủ điều kiện | Kiểm tra trạng thái từng nhánh và workflow transition |
| Trace kéo dài bất thường | Queue delay, retry backoff hoặc consumer chậm | So sánh publish time, enqueue time, receive time và process duration |
| Log có event nhưng không thấy side effect | Handler fail trước commit hoặc log được ghi quá sớm | Kiểm tra span DB/provider và transaction outcome |
| Metric tăng nhưng không tìm được trace | Sampling, retention hoặc thiếu ID liên kết trong log | Dùng log/broker metadata và kiểm tra sampling policy |

## 12. Bảo mật và chất lượng dữ liệu quan sát

Trace context và metadata message có thể đi qua nhiều hệ thống, kể cả bên thứ ba. Chỉ truyền những thông tin cần thiết.

- Không đưa password, access token, session secret hoặc nội dung nhạy cảm vào baggage, header hoặc log.
- Không dùng dữ liệu cá nhân làm correlation ID nếu một định danh ngẫu nhiên hoặc mã workflow là đủ.
- Kiểm soát quyền truy cập trace/log vì chúng có thể chứa ID khách hàng, đơn hàng hoặc metadata vận hành.
- Áp dụng retention và sampling phù hợp với yêu cầu điều tra, chi phí và quyền riêng tư.
- Kiểm tra input metadata từ message bên ngoài; không tin trace header do client tùy ý gửi nếu chưa có chính sách tin cậy.
- Giới hạn kích thước header và metadata để tránh message quá lớn hoặc bị từ chối.

Trace context là dữ liệu quan sát, không phải bằng chứng xác thực danh tính hay quyền truy cập. Không dùng `traceparent`, `correlationId` hoặc `causationId` để cấp quyền nghiệp vụ.

## 13. Quy trình thiết kế khả năng truy vết cho luồng event

### Bước 1: Vẽ luồng nghiệp vụ

Liệt kê producer, broker, consumer, side effect và các nhánh. Đánh dấu nơi request trực tiếp kết thúc và nơi xử lý nền bắt đầu.

### Bước 2: Chọn định danh cho từng mục đích

Xác định nguồn tạo `correlationId`, cách tạo `messageId`, cách gán `causationId` và cách tracing SDK quản lý `traceId`/`spanId`.

### Bước 3: Chuẩn hóa envelope và headers

Định nghĩa schema, version, metadata nghiệp vụ và nơi chứa W3C trace context. Không trộn trace metadata vào payload nghiệp vụ nếu transport headers phù hợp hơn.

### Bước 4: Instrument producer và consumer

Tạo span cho publish, receive/process và side effect quan trọng. Inject context trước khi publish; extract context trước khi xử lý. Với fan-in hoặc workflow dài, xem xét span links.

### Bước 5: Xác định retry, duplicate và ordering

Giữ message ID ổn định qua redelivery, ghi delivery attempt, thiết kế idempotency và version/sequence nếu cần thứ tự.

### Bước 6: Lưu trạng thái nghiệp vụ khi quy trình kéo dài

Không dựa hoàn toàn vào trace để biết workflow đã hoàn tất. Lưu transition hoặc trạng thái bền vững cho các quy trình quan trọng.

### Bước 7: Chuẩn hóa log và metric

Dùng structured log với trường thống nhất. Dùng metrics có cardinality giới hạn để theo dõi queue, latency, lỗi và retry.

### Bước 8: Kiểm thử context propagation và failure path

Kiểm tra header được inject/extract, message retry giữ ID, consumer lỗi được ghi nhận, dead-letter có thể truy vết và trace link hoạt động ở những luồng phù hợp.

## 14. Kiểm thử khả năng truy vết

| Kiểm thử | Điều cần xác nhận | Ví dụ |
|---|---|---|
| Context propagation | Trace context được truyền qua transport | Producer inject và consumer extract cùng trace context |
| Correlation | Các message của một workflow giữ cùng correlation ID | Event thanh toán và biên nhận cùng thuộc một đơn hàng |
| Causation | Event mới tham chiếu đúng message gây ra nó | `ReceiptRequested.causationId` trỏ `OrderConfirmed.messageId` |
| Fan-out | Mỗi nhánh có span/log riêng và cùng liên kết nguồn | Receipt và analytics consumer |
| Retry | Redelivery giữ message ID và tăng attempt | Worker retry lần 2 vẫn ghi cùng message ID |
| Duplicate | Consumer không lặp side effect ngoài ý muốn | Inbox/dedup record ngăn tạo biên nhận hai lần |
| Ordering | Sequence/version phát hiện message đến sai thứ tự | Version 5 đến trước version 4 |
| Failure visibility | Lỗi, nack và dead-letter có thể truy tìm | Log chứa message ID, attempt và error type |
| Workflow state | Trạng thái nghiệp vụ phản ánh đúng các nhánh | Đơn hàng chờ inventory dù payment đã xong |
| Cardinality | Metric không gắn ID duy nhất từng message | ID nằm trong log/trace thay vì label metric |

Integration test nên dùng broker/test transport phù hợp để xác nhận header và acknowledgement thực tế. Unit test có thể kiểm tra việc tạo envelope, gán ID và chính sách xử lý lỗi của consumer.

## 15. Những lỗi thường gặp

- **Chỉ ghi trace ID trong log producer:** consumer không nhận được context nên trace bị đứt ở ranh giới message.
- **Dùng correlation ID thay cho trace ID:** gộp mọi lần retry hoặc giai đoạn workflow thành một trace khổng lồ, khó phân tích latency.
- **Dùng trace ID thay cho correlation ID nghiệp vụ:** workflow kéo dài hoặc tách trace sẽ mất liên kết nghiệp vụ.
- **Nhầm correlation với causation:** hai message cùng workflow không nhất thiết có quan hệ nhân quả trực tiếp.
- **Tạo message ID mới mỗi lần retry:** không nhận diện được redelivery của cùng message và khó chống xử lý trùng.
- **Không instrument broker/consumer:** chỉ biết producer đã gửi, không biết message đang chờ hay đã được xử lý.
- **Dựa vào trace làm nguồn sự thật nghiệp vụ:** sampling và retention có thể làm thiếu dữ liệu; workflow state cần được lưu riêng.
- **Ghi payload nhạy cảm vào log:** làm tăng rủi ro bảo mật và quyền riêng tư.
- **Dùng ID duy nhất làm metric label:** tạo cardinality quá cao và làm hệ thống metrics khó vận hành.
- **Không ghi delivery attempt:** khó phân biệt xử lý lần đầu với retry.
- **Coi acknowledgement là hoàn tất workflow:** ack thường chỉ xác nhận consumer đã xử lý message theo semantics transport.
- **Giả định event luôn có thứ tự:** broker chỉ bảo đảm thứ tự trong phạm vi và điều kiện cụ thể.

## 16. Checklist tự đánh giá

- [ ] Luồng producer, broker, consumer và side effect đã được vẽ rõ chưa?
- [ ] `traceId`, `spanId`, `correlationId`, `causationId` và `messageId` có mục đích riêng chưa?
- [ ] Correlation ID được tạo ở đúng ranh giới và giữ xuyên workflow chưa?
- [ ] Causation ID trỏ đến message/event trực tiếp gây ra event mới chưa?
- [ ] Trace context được inject vào message headers và extract ở consumer chưa?
- [ ] Fan-out, fan-in, batch và workflow dài có mô hình span/link phù hợp chưa?
- [ ] Retry giữ message ID, ghi attempt và có idempotency chưa?
- [ ] Ordering/version được kiểm soát khi nghiệp vụ cần chưa?
- [ ] Log có cấu trúc và trường liên kết nhất quán chưa?
- [ ] Metrics có cardinality được giới hạn chưa?
- [ ] Workflow state có được lưu riêng khi trace không đủ để thể hiện trạng thái nghiệp vụ chưa?
- [ ] Trace/log/metadata có tránh dữ liệu bí mật và dữ liệu cá nhân không cần thiết chưa?
- [ ] Test bao phủ context propagation, duplicate, retry, dead-letter và failure path chưa?

Khi mất đường gọi trực tiếp, không thể chỉ dựa vào call stack để tái dựng quá trình. Hãy nối producer và consumer bằng trace context, liên kết message bằng correlation và causation ID, giữ message ID ổn định qua retry, đồng thời ghi nhận trạng thái vận chuyển và trạng thái nghiệp vụ riêng. Distributed tracing cho thấy luồng kỹ thuật; structured log giải thích từng quyết định; metrics cho biết phạm vi sự cố; workflow state cho biết nghiệp vụ đang ở đâu. Kết hợp các tín hiệu này giúp hệ thống liên kết lỏng vẫn có thể quan sát và điều tra được.
