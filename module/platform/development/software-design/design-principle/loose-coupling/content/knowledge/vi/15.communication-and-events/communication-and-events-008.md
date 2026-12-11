# Xử lý lỗi một bên nhận mà không làm mơ hồ kết quả toàn luồng

Một sự kiện có thể được gửi đến nhiều bên nhận: dịch vụ thông báo, hệ thống phân tích, kho dữ liệu báo cáo, hệ thống tìm kiếm hoặc một dịch vụ nghiệp vụ khác. Các bên nhận thường có mục đích và mức độ quan trọng khác nhau. Khi một bên nhận lỗi, hệ thống cần giữ lại kết quả của những bên đã xử lý thành công, xác định rõ bên nào cần thử lại và cho biết toàn bộ quy trình đang ở trạng thái nào.

Nếu gom mọi kết quả vào một boolean thành công/thất bại, một lỗi cục bộ có thể làm mơ hồ kết quả chung. Ví dụ, email đã gửi thành công nhưng consumer phân tích bị timeout. Nếu publisher báo toàn bộ sự kiện thất bại, người vận hành có thể không biết email đã được gửi và có nguy cơ gửi trùng khi retry. Nếu publisher báo thành công chỉ vì đã phát message, nhóm lại có thể tưởng tất cả consumer đã hoàn tất dù một bên nhận quan trọng chưa xử lý.

Bài học này trình bày cách phân biệt kết quả phát sự kiện với kết quả xử lý của từng bên nhận, cô lập lỗi, phân loại mức độ bắt buộc, theo dõi trạng thái từng consumer, retry và phục hồi mà không làm mất ý nghĩa của toàn luồng nghiệp vụ.

## 1. Phân biệt kết quả phát sự kiện và kết quả xử lý

### 1.1. Một event có thể có nhiều bên nhận độc lập

Giả sử khi một đơn hàng được xác nhận, hệ thống phát sự kiện OrderConfirmed cho ba bên:

- Notification Service gửi email xác nhận.
- Analytics Consumer cập nhật số liệu bán hàng.
- Search Indexer cập nhật trạng thái đơn để hỗ trợ tra cứu.

Các bên nhận có thể xử lý độc lập và có thời gian hoàn tất khác nhau. Publisher không nhất thiết phải đợi tất cả consumer hoàn thành mới được trả kết quả cho yêu cầu xác nhận đơn.

~~~mermaid
flowchart TD
    A[Order được xác nhận] --> B[Phát OrderConfirmed]
    B --> C[Notification Consumer]
    B --> D[Analytics Consumer]
    B --> E[Search Index Consumer]
    C --> F[Trạng thái gửi thông báo]
    D --> G[Trạng thái cập nhật phân tích]
    E --> H[Trạng thái cập nhật tìm kiếm]
~~~

Một consumer lỗi không có nghĩa những consumer khác phải bị hủy hoặc thực hiện lại. Mỗi bên nhận cần có trạng thái và chính sách phục hồi riêng.

### 1.2. Ba loại kết quả cần tách biệt

Cần phân biệt ít nhất ba kết quả:

1. **Kết quả phát hoặc ghi nhận sự kiện:** event đã được chấp nhận bởi event bus, broker hoặc outbox chưa?
2. **Kết quả giao đến từng bên nhận:** message đã được chuyển đến consumer hoặc handler tương ứng chưa?
3. **Kết quả xử lý của từng bên nhận:** consumer đã hoàn tất tác vụ nghiệp vụ của nó chưa?

Ví dụ, API xác nhận đơn có thể trả thành công sau khi transaction lưu đơn và bản ghi outbox đã commit. Điều đó chứng minh sự kiện đã được ghi nhận bền vững để phát sau; nó không chứng minh email đã gửi, báo cáo đã cập nhật hoặc search index đã đồng bộ.

Tương tự, broker xác nhận đã nhận message thường chỉ xác nhận message đã được broker chấp nhận theo cơ chế của nó. Nó không tự chứng minh consumer đã xử lý xong.

### 1.3. Không dùng một trạng thái cho mọi cấp

Một trạng thái đơn giản như SUCCESS hoặc FAILED không đủ để mô tả fan-out. Có thể dùng các trạng thái riêng:

| Phạm vi | Trạng thái ví dụ | Ý nghĩa |
|---|---|---|
| Event publication | PENDING, RECORDED, PUBLISHED, PUBLISH_FAILED | RECORDED nghĩa là đã lưu bền vững trong outbox; PUBLISHED nghĩa là broker đã chấp nhận message |
| Consumer delivery | READY, DELIVERED, RETRYING, DEAD_LETTER | Message đang ở đâu trong vòng đời giao nhận |
| Consumer processing | PROCESSING, PROCESSED, FAILED, SKIPPED | Bên nhận đã hoàn thành tác vụ chưa |
| Business workflow | COMPLETED, COMPLETED_WITH_WARNINGS, AWAITING_RECOVERY, MANUAL_REVIEW | Quy trình nghiệp vụ tổng thể đang ở trạng thái nào |

Tên trạng thái có thể khác theo hệ thống. Điều quan trọng là không đánh đồng PUBLISHED với PROCESSED, hoặc lỗi của một consumer với thất bại của toàn bộ quy trình.

## 2. Xác định bên nhận bắt buộc và bên nhận tùy chọn

### 2.1. Không phải mọi consumer đều có cùng mức độ quan trọng

Một consumer có thể là:

- **Bắt buộc đối với bất biến nghiệp vụ:** quy trình không thể hoàn tất nếu consumer chưa xác nhận một hành động cần thiết.
- **Bắt buộc về eventual consistency:** kết quả nghiệp vụ chính đã hoàn tất, nhưng một hệ thống liên quan phải được đồng bộ cuối cùng.
- **Tùy chọn hoặc hỗ trợ:** lỗi có thể được ghi nhận và xử lý sau mà không thay đổi kết quả nghiệp vụ chính.
- **Quan sát hoặc phân tích:** consumer phục vụ telemetry, báo cáo hoặc phân tích, thường không nên làm thất bại giao dịch chính.

Ví dụ, nếu hệ thống yêu cầu giữ hàng và thanh toán được chấp thuận trước khi xác nhận đơn, đó là các bước bắt buộc của quy trình. Gửi email sau xác nhận có thể là tác vụ bất đồng bộ hỗ trợ. Không nên coi hai loại này giống nhau chỉ vì chúng đều được kích hoạt bởi một sự kiện.

### 2.2. Phân loại theo cam kết với người dùng và quy tắc nghiệp vụ

Hãy hỏi:

1. Nếu bên nhận này không xử lý, kết quả mà người dùng vừa yêu cầu có còn đúng không?
2. Có thể hoàn tất nghiệp vụ chính và xử lý bên nhận sau không?
3. Bên nhận có sở hữu một bất biến phải được bảo vệ trước khi quy trình chuyển trạng thái không?
4. Có thể retry độc lập mà không làm lặp tác động ở các bên khác không?
5. Khi không thể phục hồi tự động, ai chịu trách nhiệm xử lý?

Ví dụ:

| Bên nhận | Phân loại có thể phù hợp | Lý do |
|---|---|---|
| Inventory Reservation trong bước đặt hàng | Bắt buộc trước khi xác nhận | Không thể xác nhận đơn nếu điều kiện giữ hàng chưa đạt |
| Payment Authorization trong checkout trả trước | Bắt buộc trước khi xác nhận | Kết quả thanh toán ảnh hưởng trực tiếp đến nghiệp vụ |
| Email xác nhận đơn | Thường là tác vụ hỗ trợ sau xác nhận | Email lỗi không nhất thiết làm đơn đã xác nhận mất hiệu lực |
| Analytics Consumer | Tùy chọn đối với giao dịch chính | Có thể cập nhật lại từ event đã lưu |
| Search Indexer | Thường eventual consistency | Có thể đồng bộ lại mà không thay đổi dữ liệu gốc |

Phân loại này phải dựa trên cam kết thật của sản phẩm. Nếu một nghiệp vụ yêu cầu khách hàng nhận được mã xác nhận qua một kênh trước khi hoàn tất, kênh đó có thể trở thành điều kiện bắt buộc. Không có quy tắc chung rằng email, analytics hay search luôn là tùy chọn.

### 2.3. Tách bước bắt buộc khỏi event thông báo

Nếu publisher cần một consumer trả kết quả để quyết định có tiếp tục hay không, đó có thể là một command hoặc request/response thay vì một event thông báo thuần túy.

- **Command:** yêu cầu một bên có trách nhiệm thực hiện một hành động; thường có một owner rõ.
- **Event:** thông báo rằng một điều đã xảy ra; có thể có nhiều consumer độc lập.
- **Workflow/Process Manager:** điều phối các bước bắt buộc và lưu trạng thái của quy trình.

Không dùng fan-out event để che giấu một lời gọi đồng bộ bắt buộc. Nếu kết quả của Inventory hoặc Payment quyết định đơn có được xác nhận hay không, hãy mô hình hóa bước đó trong workflow với kết quả rõ ràng.

## 3. Cô lập lỗi của từng bên nhận

### 3.1. Không để một lỗi làm dừng các bên nhận độc lập

Với fan-out đồng bộ trong cùng process, nếu dùng Promise.all và một handler reject, Promise tổng hợp sẽ reject ngay khi có một lỗi. Những handler khác vẫn có thể tiếp tục chạy, nhưng caller không nhận được báo cáo đầy đủ theo cách đơn giản đó.

Promise.allSettled cho phép đợi mọi handler kết thúc và giữ kết quả riêng của từng bên:

~~~ts
type OrderConfirmed = {
  eventId: string;
  orderId: string;
};

type Recipient = {
  id: string;
  required: boolean;
  handle(event: OrderConfirmed): Promise<void>;
};

type RecipientResult =
  | {
      recipientId: string;
      required: boolean;
      status: "PROCESSED";
    }
  | {
      recipientId: string;
      required: boolean;
      status: "FAILED";
      errorCode: string;
    }
  | {
      recipientId: string;
      required: boolean;
      status: "UNKNOWN";
      errorCode: string;
    };

async function dispatchInProcess(
  event: OrderConfirmed,
  recipients: Recipient[],
): Promise<RecipientResult[]> {
  const settled = await Promise.allSettled(
    recipients.map((recipient) => recipient.handle(event)),
  );

  return settled.map((result, index) => {
    const recipient = recipients[index];

    if (result.status === "fulfilled") {
      return {
        recipientId: recipient.id,
        required: recipient.required,
        status: "PROCESSED",
      };
    }

    return {
      recipientId: recipient.id,
      required: recipient.required,
      ...classifyError(result.reason),
    };
  });
}

function classifyError(
  error: unknown,
): { status: "FAILED" | "UNKNOWN"; errorCode: string } {
  if (
    typeof error === "object" &&
    error !== null &&
    "code" in error &&
    error.code === "TIMEOUT_AFTER_SEND"
  ) {
    return {
      status: "UNKNOWN",
      errorCode: "TIMEOUT_RESULT_UNKNOWN",
    };
  }

  if (error instanceof Error) {
    return { status: "FAILED", errorCode: "HANDLER_FAILURE" };
  }

  return { status: "FAILED", errorCode: "UNKNOWN_FAILURE" };
}
~~~

Mỗi kết quả gắn với một recipient ID. Khi một handler thất bại, các kết quả thành công vẫn được giữ lại. Dispatcher không nên retry toàn bộ danh sách chỉ vì một handler lỗi.

Ví dụ này phù hợp để minh họa fan-out trong cùng process. Nó không tự cung cấp lưu trữ bền vững, retry sau khi process khởi động lại hoặc bảo đảm giao nhận giữa nhiều service. Với hệ phân tán, cần lưu trạng thái theo event và consumer hoặc dùng broker có semantics phù hợp.

Promise.allSettled vẫn chờ mọi handler kết thúc. Nếu một handler có thể treo lâu, cần deadline riêng, giới hạn concurrency và chính sách cancellation hoặc tách nó sang worker/queue riêng. Chỉ dùng Promise.race để báo timeout không dừng công việc gốc; handler có thể vẫn tạo side effect sau khi caller đã nhận timeout. Khi kết quả side effect chưa rõ, ghi trạng thái UNKNOWN và đối soát trước khi retry.

### 3.2. Không dùng một transaction giả cho nhiều hệ thống độc lập

Một transaction database cục bộ không thể tự rollback email đã gửi, message đã nhận bởi broker hoặc cập nhật đã commit ở một dịch vụ khác.

Nếu ba consumer lần lượt xử lý và consumer thứ ba lỗi, không thể giả định hai tác động đầu có thể được hoàn tác bằng cách throw exception ở publisher.

Hãy xác định ranh giới nhất quán:

- Transaction cục bộ bảo vệ các thay đổi thuộc cùng một database transaction.
- Outbox giúp ghi nhận event cùng thay đổi dữ liệu nguồn.
- Consumer xử lý message theo transaction riêng.
- Saga hoặc thao tác bù xử lý quy trình nhiều bước khi cần khôi phục nghiệp vụ.
- Tác vụ hỗ trợ có thể retry độc lập mà không rollback kết quả chính.

Không gắn nhãn toàn bộ fan-out là atomic nếu nền tảng không cung cấp bảo đảm đó.

### 3.3. Lưu kết quả riêng theo từng consumer

Với consumer quan trọng hoặc cần theo dõi lâu dài, có thể lưu một delivery record theo cặp event và recipient:

| event_id | recipient_id | status | attempts | last_error |
|---|---|---|---:|---|
| evt-501 | notification | PROCESSED | 1 | |
| evt-501 | analytics | RETRYING | 2 | TEMPORARY_TIMEOUT |
| evt-501 | search-index | PROCESSED | 1 | |

Bản ghi này cho biết chính xác bên nào hoàn tất và bên nào còn cần xử lý. Khi analytics retry, notification và search-index không bị chạy lại chỉ vì cùng thuộc một event.

Không nhất thiết lưu bảng delivery riêng nếu broker hoặc nền tảng đã cung cấp trạng thái tương đương. Nhưng hệ thống phải có nguồn thông tin đáng tin cậy để xác định tiến độ từng consumer.

## 4. Xác định kết quả toàn luồng một cách tường minh

### 4.1. Kết quả toàn luồng phụ thuộc vào chính sách nghiệp vụ

Sau khi có kết quả từng bên nhận, cần áp dụng chính sách để xác định trạng thái quy trình. Ví dụ:

- Tất cả bên bắt buộc hoàn tất, bên tùy chọn có thể còn retry: COMPLETED hoặc COMPLETED_WITH_WARNINGS tùy cam kết.
- Một bên bắt buộc lỗi tạm thời: AWAITING_RECOVERY.
- Một bên bắt buộc lỗi không thể tự khắc phục: MANUAL_REVIEW hoặc FAILED theo quy tắc nghiệp vụ.
- Chỉ bên tùy chọn lỗi: nghiệp vụ chính có thể hoàn tất, nhưng cần giữ cảnh báo và tác vụ retry.
- Event chưa được ghi nhận bền vững: không được tuyên bố quy trình đã phát event thành công.

Ví dụ hàm tổng hợp trạng thái:

~~~ts
type FlowStatus =
  | "COMPLETED"
  | "COMPLETED_WITH_WARNINGS"
  | "AWAITING_RECOVERY"
  | "PENDING_RECONCILIATION"
  | "MANUAL_REVIEW";

function summarizeRecipients(
  results: RecipientResult[],
): FlowStatus {
  const requiredUnknown = results.some(
    (result) => result.required && result.status === "UNKNOWN",
  );

  const requiredFailures = results.some(
    (result) => result.required && result.status === "FAILED",
  );

  const optionalFailures = results.some(
    (result) => !result.required && result.status !== "PROCESSED",
  );

  if (requiredUnknown) {
    return "PENDING_RECONCILIATION";
  }

  if (requiredFailures) {
    return "AWAITING_RECOVERY";
  }

  if (optionalFailures) {
    return "COMPLETED_WITH_WARNINGS";
  }

  return "COMPLETED";
}
~~~

Trong implementation thực tế, cần phân biệt lỗi bắt buộc có thể retry với lỗi vĩnh viễn. Khi đã vượt giới hạn retry hoặc gặp lỗi không thể xử lý, trạng thái có thể chuyển sang MANUAL_REVIEW. Hàm trên minh họa chính sách tổng quát; nó không thay thế quy tắc của từng workflow.

### 4.2. Không gộp kết quả consumer vào kết quả HTTP một cách tùy tiện

Ví dụ, API xác nhận đơn có thể trả:

~~~json
{
  "orderId": "order-42",
  "businessStatus": "CONFIRMED",
  "eventStatus": "RECORDED",
  "followUpStatus": "PENDING",
  "correlationId": "corr-901"
}
~~~

Response này nói rõ đơn đã xác nhận, event đã được ghi nhận bền vững trong outbox và một số tác vụ theo sau còn đang chờ. Nó không tuyên bố broker đã nhận message hoặc mọi consumer đã hoàn tất.

Nếu API chỉ cần trả kết quả nghiệp vụ chính, có thể trả order status cùng một mã theo dõi để tra cứu tiến độ. Không nên bắt request HTTP chờ mọi consumer nếu các consumer được thiết kế bất đồng bộ.

### 4.3. Trạng thái không rõ phải được biểu diễn như trạng thái không rõ

Một timeout khi gọi consumer không chứng minh consumer chưa xử lý. Consumer có thể đã commit dữ liệu nhưng phản hồi hoặc ack bị mất.

Vì vậy, tránh biến timeout thành FAILED chắc chắn hoặc tự động đánh dấu PROCESSED. Có thể dùng trạng thái như DELIVERY_UNKNOWN hoặc PENDING_RECONCILIATION cho tới khi tra cứu hoặc retry an toàn xác định được kết quả.

Tương tự, publisher timeout khi gửi message có thể không biết broker đã nhận message hay chưa. Dùng message ID ổn định, idempotency hoặc tra cứu outbox/broker state để tránh phát lại gây tác động trùng.

## 5. Retry riêng cho bên nhận thất bại

### 5.1. Phân loại lỗi trước khi retry

Không phải mọi lỗi đều có thể khắc phục bằng retry:

| Loại lỗi | Ví dụ | Cách xử lý thường phù hợp |
|---|---|---|
| Tạm thời | Timeout, connection reset, HTTP 503 | Retry có backoff và giới hạn |
| Giới hạn tốc độ | HTTP 429 | Tôn trọng Retry-After hoặc backoff |
| Lỗi dữ liệu | Schema sai, thiếu trường bắt buộc | Dừng retry mù; đưa vào dead-letter hoặc điều tra |
| Lỗi nghiệp vụ | Consumer từ chối vì trạng thái không hợp lệ | Chuyển nhánh nghiệp vụ hoặc xử lý thủ công |
| Kết quả không xác định | Request timeout sau khi gửi | Tra cứu hoặc retry với idempotency key |
| Cấu hình/quyền | Credential hết hạn, permission denied | Báo vận hành; không retry liên tục nếu chưa sửa cấu hình |

Retry chỉ nên áp dụng cho recipient bị lỗi. Không phát lại toàn bộ fan-out nếu các bên khác đã hoàn tất.

### 5.2. Backoff, giới hạn và jitter

Một chính sách retry thường gồm:

- Số lần thử tối đa.
- Khoảng chờ tăng dần giữa các lần thử.
- Jitter để tránh nhiều consumer retry đồng thời.
- Deadline tổng hoặc thời gian tối đa giữ message.
- Điều kiện chuyển sang dead-letter hoặc manual review.

Ví dụ, consumer có thể retry sau khoảng 1 giây, 2 giây, 4 giây và tăng dần đến giới hạn. Giá trị thực tế cần dựa trên latency, SLA và chính sách của provider.

Không retry vô hạn một message lỗi dữ liệu. Một message độc hại hoặc không hợp lệ có thể làm consumer liên tục thất bại và giữ backlog.

### 5.3. Dead-letter queue và khả năng phục hồi

Khi message vượt quá retry policy, có thể chuyển nó vào dead-letter queue (DLQ) kèm metadata:

- Event ID và recipient ID.
- Số lần thử.
- Thời điểm lỗi gần nhất.
- Error code đã phân loại.
- Correlation ID và schema version.
- Tham chiếu tới payload đã được bảo vệ phù hợp.

DLQ không phải nơi bỏ quên lỗi. Cần có quy trình cảnh báo, phân tích nguyên nhân, sửa dữ liệu hoặc adapter, rồi replay có kiểm soát. Replay phải giữ event identity hoặc tạo attempt identity riêng theo thiết kế để tránh duplicate.

## 6. Bảo đảm xử lý lặp an toàn

### 6.1. Vì sao một consumer có thể nhận cùng event nhiều lần?

Các tình huống thường gặp:

- Consumer xử lý xong nhưng chết trước khi ack.
- Broker không nhận được ack và giao lại message.
- Publisher gửi lại vì không rõ lần gửi trước đã được nhận chưa.
- Operator replay message từ DLQ.
- Worker retry sau timeout.
- Một consumer group thay đổi assignment và message chưa commit được xử lý lại.

Vì vậy, nhiều hệ thống phân tán cung cấp delivery at-least-once. Không nên mặc định event chỉ được xử lý đúng một lần.

### 6.2. Idempotency theo event và consumer

Mỗi consumer nên xác định khóa idempotency phù hợp, thường là event ID kết hợp consumer ID hoặc loại hành động. Việc ghi nhận đã xử lý cần được phối hợp với tác động nghiệp vụ.

~~~ts
interface Inbox {
  executeOnce(
    consumerId: string,
    eventId: string,
    work: () => Promise<void>,
  ): Promise<"EXECUTED" | "ALREADY_PROCESSED">;
}

interface AnalyticsRepository {
  recordOrderConfirmed(orderId: string): Promise<void>;
}

class AnalyticsConsumer {
  constructor(
    private readonly inbox: Inbox,
    private readonly analytics: AnalyticsRepository,
  ) {}

  async handle(event: OrderConfirmed): Promise<void> {
    await this.inbox.executeOnce(
      "analytics-order-confirmed",
      event.eventId,
      async () => {
        await this.analytics.recordOrderConfirmed(event.orderId);
      },
    );
  }
}
~~~

Inbox implementation cần bảo đảm claim event và ghi kết quả xử lý theo transaction hoặc cơ chế đồng bộ phù hợp. Chỉ kiểm tra hasProcessed rồi ghi ở một thao tác riêng có thể tạo race khi hai worker nhận cùng event đồng thời.

Nếu consumer gọi một provider ngoài, truyền idempotency key của consumer khi provider hỗ trợ. Không dựa vào inbox database để bảo đảm một tác động bên ngoài chỉ xảy ra một lần nếu hai thao tác không có cơ chế phối hợp.

### 6.3. Idempotency không có nghĩa bỏ qua mọi lần lặp

Cùng một event có thể được giao lại và cần bỏ qua sau khi đã xử lý thành công. Nhưng một event mới có cùng order ID vẫn có thể là một thay đổi nghiệp vụ hợp lệ. Khóa chống trùng phải dựa trên danh tính sự kiện hoặc hành động, không chỉ dựa trên entity ID.

## 7. Giữ thứ tự và trạng thái nhất quán

### 7.1. Một consumer chậm không nhất thiết chặn consumer khác

Nếu broker dùng một queue chung và một worker xử lý tuần tự, message đầu tiên bị lỗi có thể chặn các message sau. Khi các bên nhận có yêu cầu độc lập, có thể dùng subscription hoặc consumer group riêng để tách tiến độ.

Ví dụ:

- Notification Consumer có backlog riêng.
- Analytics Consumer có offset riêng.
- Search Index Consumer có retry/DLQ riêng.

Nhờ đó, consumer chậm không làm dừng các consumer khác. Tuy nhiên, việc tách queue hoặc group cần cân nhắc thứ tự, chi phí vận hành và khả năng replay.

### 7.2. Bảo đảm thứ tự trong phạm vi cần thiết

Một số consumer cần xử lý event theo thứ tự đối với cùng một aggregate. Ví dụ OrderCreated phải được áp dụng trước OrderConfirmed.

Có thể dùng partition key theo orderId, sequence/version của aggregate hoặc kiểm tra trạng thái trước khi áp dụng. Không nhất thiết phải tuần tự hóa mọi event toàn hệ thống; điều đó có thể làm giảm throughput không cần thiết.

Nếu một event cũ đến sau event mới, consumer nên phát hiện version đã lỗi thời và xử lý theo hợp đồng: bỏ qua, retry sau hoặc đối soát. Không âm thầm ghi đè trạng thái mới bằng dữ liệu cũ.

### 7.3. Lỗi một consumer không được làm mất tiến độ của consumer khác

Mỗi consumer cần checkpoint hoặc trạng thái xử lý riêng. Nếu dùng một offset chung cho nhiều tác vụ độc lập, một consumer lỗi có thể buộc hệ thống replay tất cả tác vụ hoặc khiến không thể xác định bên nào đã hoàn tất.

Tách tiến độ giúp retry đúng phạm vi và điều tra sự cố dễ hơn.

## 8. Dùng Outbox và Inbox để theo dõi fan-out bền vững

### 8.1. Transactional Outbox ở phía publisher

Khi nghiệp vụ chính và event cần được ghi nhận nhất quán, lưu event vào outbox cùng transaction với dữ liệu nguồn:

1. Cập nhật trạng thái đơn.
2. Ghi bản ghi OrderConfirmed vào outbox.
3. Commit transaction.
4. Publisher đọc outbox và phát message.
5. Đánh dấu bản ghi đã phát hoặc lưu trạng thái retry.

Nếu publisher dừng sau khi broker nhận message nhưng trước khi cập nhật trạng thái outbox, message có thể được gửi lại. Vì vậy, consumer vẫn cần idempotency.

Outbox giúp tránh trường hợp dữ liệu đã commit nhưng event chưa từng được ghi nhận để phát. Nó không bảo đảm mọi consumer đã xử lý.

### 8.2. Inbox ở phía consumer

Inbox ghi nhận event đã được consumer nhận và xử lý. Nó giúp chống duplicate và cung cấp lịch sử xử lý. Nếu một consumer cần nhiều bước, có thể lưu trạng thái riêng như RECEIVED, PROCESSING, PROCESSED, RETRYING và DEAD_LETTER.

Không cần cùng một inbox database cho mọi service. Mỗi consumer có thể sở hữu kho trạng thái của nó; điều quan trọng là quyền sở hữu và semantics xử lý được rõ ràng.

### 8.3. Delivery ledger khi cần trạng thái từng recipient

Một hệ thống fan-out có thể duy trì bảng hoặc kho trạng thái theo event-recipient:

~~~text
event_id       recipient_id       status       attempts
evt-501        notification       PROCESSED    1
evt-501        analytics          RETRYING     2
evt-501        search-index       PROCESSED    1
~~~

Delivery ledger hữu ích khi sản phẩm hoặc vận hành cần trả lời: consumer nào đã xử lý, consumer nào còn chờ và event nào cần can thiệp.

Chỉ lưu thông tin cần thiết. Payload có thể chứa dữ liệu nhạy cảm; ưu tiên lưu tham chiếu, mã lỗi và metadata thay vì sao chép toàn bộ dữ liệu nếu không cần.

## 9. Xử lý một bên nhận bắt buộc thất bại trong quy trình nghiệp vụ

### 9.1. Không rollback mù những bên đã thành công

Giả sử quy trình xác nhận đơn cần giữ hàng, ủy quyền thanh toán và lưu đơn. Đây là các bước có quan hệ nghiệp vụ. Nếu thanh toán thành công nhưng lưu đơn thất bại, cần xác định thao tác bù như hủy authorization hoặc đối soát.

Ngược lại, nếu email thông báo thất bại sau khi đơn đã được xác nhận, không nên tự động hủy đơn chỉ để làm cho mọi consumer cùng thành công. Hai tác vụ có ý nghĩa và khả năng đảo ngược khác nhau.

### 9.2. Process Manager hoặc Saga giữ trạng thái quy trình

Với các bước bắt buộc qua nhiều dịch vụ, process manager có thể theo dõi:

- Bước đã hoàn tất.
- Bước đang chờ hoặc đang retry.
- Bước thất bại và loại lỗi.
- Thao tác bù cần thực hiện.
- Trạng thái cuối hoặc trạng thái chờ xử lý thủ công.

Ví dụ trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> RESERVING
    RESERVING --> AUTHORIZING: Reservation succeeded
    RESERVING --> REJECTED: Reservation rejected
    AUTHORIZING --> CONFIRMING: Payment authorized
    AUTHORIZING --> COMPENSATING: Payment declined or unrecoverable
    CONFIRMING --> COMPLETED: Order confirmed
    CONFIRMING --> COMPENSATING: Confirmation failed
    COMPENSATING --> MANUAL_REVIEW: Compensation unresolved
    COMPENSATING --> FAILED: Compensation completed
    COMPLETED --> [*]
    FAILED --> [*]
    REJECTED --> [*]
~~~

Đây là luồng minh họa cho các bước bắt buộc. Notification hoặc Analytics có thể tiếp tục chạy sau khi COMPLETED với trạng thái riêng; chúng không cần được đưa vào saga nếu không ảnh hưởng đến bất biến của đơn.

### 9.3. Phân biệt hoàn tất nghiệp vụ và hoàn tất tác vụ hỗ trợ

Có thể một đơn đã COMPLETED trong domain nhưng notification vẫn RETRYING. Đây không phải trạng thái mâu thuẫn nếu hai trạng thái mô tả hai phạm vi khác nhau.

Ví dụ báo cáo vận hành:

- Business status: COMPLETED.
- Notification status: RETRYING.
- Analytics status: PROCESSED.
- Search index status: PROCESSED.

Người vận hành biết đơn đã được xác nhận và chỉ cần xử lý tác vụ thông báo. Không nên hạ trạng thái đơn về FAILED chỉ vì email chưa gửi được.

Nếu sản phẩm cam kết email là một phần của hoàn tất nghiệp vụ, cần thay đổi định nghĩa workflow và trạng thái ngay từ đầu; không nên suy ra điều đó sau khi có lỗi.

## 10. Quan sát và cảnh báo theo từng bên nhận

### 10.1. Ghi log có ngữ cảnh

Mỗi lần xử lý nên có metadata phù hợp:

- eventId.
- recipientId hoặc consumerName.
- correlationId.
- causationId nếu có.
- attempt number.
- schema version.
- processing status.
- error code đã phân loại.
- thời gian bắt đầu và kết thúc.

Không ghi token, thông tin thanh toán hoặc payload nhạy cảm vào log.

### 10.2. Đo lường riêng từng consumer

Các chỉ số hữu ích:

- Số event đang chờ theo consumer.
- Consumer lag hoặc tuổi của message cũ nhất.
- Tỷ lệ thành công và thất bại.
- Số lần retry trung bình.
- Số message trong DLQ.
- Thời gian xử lý p50/p95/p99.
- Tỷ lệ event ở trạng thái không xác định hoặc manual review.

Một chỉ số tổng hợp cho toàn broker không đủ để tìm consumer gây backlog.

### 10.3. Cảnh báo theo mức độ nghiệp vụ

Cảnh báo nên phản ánh tác động:

- Consumer hỗ trợ lỗi trong thời gian ngắn: cảnh báo vận hành hoặc tự retry.
- Consumer bắt buộc bị backlog vượt SLA: cảnh báo mức ưu tiên cao.
- Event nằm trong DLQ: yêu cầu điều tra và quyết định replay.
- Quy trình nghiệp vụ ở MANUAL_REVIEW: cần người sở hữu quy trình xử lý.
- Tỷ lệ duplicate tăng bất thường: kiểm tra ack, retry hoặc idempotency.

Không gửi cảnh báo nghiêm trọng cho mọi lần retry tạm thời; điều đó gây nhiễu và làm người vận hành bỏ qua cảnh báo quan trọng.

## 11. Kiểm thử lỗi một bên nhận

### 11.1. Kiểm thử fan-out không làm mất kết quả thành công

Tạo ba fake consumer: một thành công, một lỗi và một thành công. Xác nhận dispatcher trả đủ ba kết quả và không làm mất trạng thái của hai bên thành công.

Các điều cần kiểm tra:

- Handler lỗi không ngăn handler độc lập khác chạy.
- Kết quả gắn đúng recipient ID.
- Lỗi được phân loại và không lộ thông tin nhạy cảm.
- Không retry các recipient đã hoàn tất.

### 11.2. Kiểm thử chính sách required/optional

Các tình huống nên bao gồm:

| Kết quả consumer | Kết quả toàn luồng mong đợi |
|---|---|
| Tất cả bắt buộc và tùy chọn thành công | COMPLETED |
| Chỉ consumer tùy chọn lỗi | COMPLETED_WITH_WARNINGS |
| Consumer bắt buộc lỗi tạm thời | AWAITING_RECOVERY |
| Consumer bắt buộc lỗi vĩnh viễn | MANUAL_REVIEW hoặc FAILED theo nghiệp vụ |
| Timeout với kết quả chưa xác định | PENDING_RECONCILIATION |
| Publisher chưa ghi nhận event bền vững | Chưa được tuyên bố event đã publish |

Test phải phản ánh chính sách của sản phẩm. Không hard-code một kết quả chung cho mọi workflow.

### 11.3. Kiểm thử retry và duplicate

- Retry chỉ consumer thất bại.
- Event giao lại không tạo tác động trùng.
- Consumer chết trước ack có thể phục hồi.
- DLQ replay giữ đúng identity và metadata.
- Consumer chậm không làm chặn consumer độc lập.
- Ordering được giữ trong phạm vi key hoặc aggregate cần thiết.

### 11.4. Kiểm thử tình huống timeout không rõ kết quả

Giả lập consumer thực hiện side effect thành công nhưng phản hồi bị mất. Khi retry, xác nhận idempotency hoặc tra cứu trạng thái ngăn side effect bị lặp.

Đây là một trong những test quan trọng nhất vì timeout không cho biết chắc tác vụ chưa xảy ra.

## 12. Quy trình thiết kế và xử lý sự cố

Khi một bên nhận lỗi trong fan-out, có thể thực hiện theo trình tự:

1. **Xác định event và recipient:** lấy event ID, consumer ID và correlation ID.
2. **Xác minh event đã được ghi nhận:** kiểm tra outbox hoặc broker acknowledgment theo hợp đồng.
3. **Đọc trạng thái từng bên nhận:** phân biệt PROCESSED, RETRYING, FAILED, DEAD_LETTER và UNKNOWN.
4. **Xác định mức độ bắt buộc:** đối chiếu với cam kết nghiệp vụ của từng recipient.
5. **Phân loại lỗi:** tạm thời, vĩnh viễn, nghiệp vụ, cấu hình hay kết quả không xác định.
6. **Retry đúng phạm vi:** chỉ retry recipient chưa hoàn tất và bảo đảm idempotency.
7. **Phục hồi hoặc chuyển xử lý thủ công:** replay DLQ, đối soát hoặc chạy thao tác bù khi cần.
8. **Cập nhật trạng thái toàn luồng:** dùng chính sách required/optional và trạng thái quy trình đã định nghĩa.
9. **Ghi nhận và cảnh báo:** lưu kết quả, số lần thử và nguyên nhân.
10. **Đóng sự cố:** xác minh consumer đã phục hồi và không còn tác động trùng hoặc mất event.

Khi thiết kế mới, hãy xác định các chính sách này trước khi triển khai consumer. Khi xử lý sự cố, không chỉ nhìn vào trạng thái publisher; cần kiểm tra tiến độ của từng bên nhận.

## 13. Những lỗi thiết kế thường gặp

### 13.1. Xem publish thành công là mọi consumer đã xử lý xong

Broker nhận message không có nghĩa consumer đã hoàn tất. Dùng trạng thái riêng cho publication, delivery và processing.

### 13.2. Một consumer lỗi làm retry toàn bộ fan-out

Điều này có thể gửi lại email, ghi lại analytics hoặc cập nhật search index nhiều lần. Theo dõi trạng thái từng recipient và retry độc lập.

### 13.3. Báo toàn luồng thất bại dù nghiệp vụ chính đã hoàn tất

Một tác vụ hỗ trợ như email lỗi không nhất thiết làm đơn đã xác nhận trở thành FAILED. Tách business status và follow-up status.

### 13.4. Nuốt lỗi để publisher luôn báo thành công

Bỏ qua lỗi mà không lưu trạng thái hoặc cảnh báo làm mất khả năng phục hồi. Nếu consumer thất bại, phải ghi nhận recipient, event, attempt và chính sách tiếp theo.

### 13.5. Retry không giới hạn hoặc không idempotent

Retry vô hạn gây backlog; retry thao tác không an toàn có thể tạo side effect trùng. Dùng giới hạn, backoff, DLQ và idempotency.

### 13.6. Dùng một trạng thái cho mọi cấp

Một boolean success không thể mô tả publication, delivery, processing và business workflow. Tách trạng thái theo phạm vi và quy định cách tổng hợp.

### 13.7. Dùng event cho bước cần kết quả đồng bộ

Nếu quy trình phải chờ một quyết định bắt buộc từ bên nhận, hãy mô hình hóa command hoặc workflow rõ ràng thay vì phát event rồi đoán xem consumer đã xử lý chưa.

## 14. Checklist đánh giá thiết kế fan-out

- [ ] Đã phân biệt kết quả publish, delivery và processing chưa?
- [ ] Mỗi recipient có định danh và trạng thái xử lý riêng không?
- [ ] Bên nhận bắt buộc và tùy chọn được phân loại theo cam kết nghiệp vụ chưa?
- [ ] Một consumer lỗi có giữ nguyên kết quả thành công của consumer khác không?
- [ ] Retry chỉ tác động đến recipient chưa hoàn tất không?
- [ ] Timeout hoặc ack mất có được xem là kết quả chưa xác định khi phù hợp không?
- [ ] Consumer có idempotency hoặc deduplication cho event giao lại không?
- [ ] Có giới hạn retry, backoff, DLQ và quy trình replay không?
- [ ] Event publication có được ghi nhận bền vững khi yêu cầu cần không?
- [ ] Business workflow có trạng thái riêng, không bị đồng nhất với trạng thái consumer không?
- [ ] Các bước bắt buộc nhiều dịch vụ có coordinator/saga và thao tác bù phù hợp không?
- [ ] Log, metrics và alert có phân biệt từng recipient không?
- [ ] Có test cho lỗi một consumer, timeout, duplicate, retry và consumer chậm không?

**Kết luận:** Trong fan-out, lỗi của một bên nhận phải được ghi nhận ở phạm vi bên nhận đó. Hãy tách kết quả publish, delivery, processing và trạng thái nghiệp vụ; phân loại consumer theo cam kết; lưu tiến độ riêng; retry đúng recipient với idempotency; và chỉ tổng hợp trạng thái toàn luồng theo chính sách đã định nghĩa. Nếu một bước thực sự quyết định tính hợp lệ của nghiệp vụ, hãy đưa nó vào workflow bắt buộc. Cách thiết kế này giữ được kết quả đã thành công, làm rõ phần còn chờ phục hồi và giúp hệ thống vận hành đáng tin cậy khi nhiều thành phần cộng tác bất đồng bộ.

