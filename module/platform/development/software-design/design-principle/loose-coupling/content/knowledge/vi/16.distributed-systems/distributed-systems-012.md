# Chọn giao tiếp đồng bộ hoặc bất đồng bộ theo đánh đổi cụ thể

Khi một thành phần cần năng lực do thành phần khác sở hữu, nhóm phải chọn cách trao đổi phù hợp. Một request đồng bộ có thể trả lời ngay để caller quyết định bước tiếp theo. Một message hoặc event bất đồng bộ có thể tách thời điểm xử lý, giảm phụ thuộc vào trạng thái sẵn sàng của consumer và hấp thụ tải theo đợt. Mỗi cách đều tạo ra những dạng coupling, chi phí và cách xử lý lỗi khác nhau.

**Chọn giao tiếp đồng bộ hoặc bất đồng bộ theo đánh đổi cụ thể** nghĩa là bắt đầu từ yêu cầu nghiệp vụ, độ trễ chấp nhận được, mức nhất quán cần có, khả năng chịu lỗi và trách nhiệm vận hành; sau đó mới chọn request/response, command, event, queue hoặc workflow. Không nên mặc định đồng bộ luôn đơn giản hơn, hoặc bất đồng bộ luôn mở rộng tốt hơn.

Trong thiết kế liên kết lỏng, điều quan trọng là hợp đồng cộng tác phải nói rõ ai cần kết quả, khi nào kết quả có sẵn, trạng thái nào được công bố, lỗi được xử lý ra sao và thành phần nào sở hữu việc tiếp tục quy trình. Một hệ thống bất đồng bộ vẫn có thể coupling chặt nếu consumer phụ thuộc schema nội bộ, thứ tự message hoặc một chuỗi event không có owner. Một lời gọi đồng bộ vẫn có thể giữ coupling thấp nếu nó đi qua contract ổn định, có timeout rõ và không làm lộ implementation.

## 1. Hai kiểu giao tiếp giải quyết hai nhu cầu khác nhau

**Giao tiếp đồng bộ (synchronous communication)** xảy ra khi caller gửi yêu cầu và chờ kết quả của thao tác đó trước khi tiếp tục. HTTP request/response, RPC hoặc lời gọi hàm qua một abstraction đều có thể mang semantics đồng bộ.

Ví dụ: Checkout gọi Payment để authorize khoản tiền. Checkout cần biết thanh toán được chấp nhận hay từ chối để quyết định có thể tiếp tục xác nhận đơn hay không.

**Giao tiếp bất đồng bộ (asynchronous communication)** xảy ra khi caller gửi một thông điệp hoặc khởi tạo công việc rồi tiếp tục mà không chờ consumer hoàn tất xử lý. Consumer xử lý sau đó, có thể trả kết quả qua event, callback, trạng thái workflow hoặc một API truy vấn.

Ví dụ: sau khi đơn được xác nhận, Order phát OrderConfirmed. Notification nhận event và gửi email khi có khả năng xử lý. Order không cần chờ email được gửi xong mới xác nhận đơn.

| Khía cạnh | Đồng bộ | Bất đồng bộ |
|---|---|---|
| Phản hồi | Có kết quả trong cùng luồng chờ | Kết quả có thể đến sau hoặc được truy vấn |
| Phụ thuộc thời gian | Caller phụ thuộc provider sẵn sàng trong lúc gọi | Caller thường chỉ cần broker hoặc nơi nhận message chấp nhận |
| Nhất quán | Dễ lấy quyết định mới nhất từ owner nếu API bảo đảm | Có thể có độ trễ cập nhật và eventual consistency |
| Lỗi | Trả lỗi ngay trong call hoặc timeout | Lỗi xuất hiện sau, cần retry, dead-letter và theo dõi |
| Điều phối | Thường nằm trong call stack hoặc request workflow | Cần quản lý message, trạng thái và correlation |
| Tải | Caller giữ kết nối/tài nguyên trong lúc chờ | Queue có thể hấp thụ burst và điều tiết consumer |
| Coupling | Coupling về thời gian và availability | Coupling về schema, event semantics, ordering và lifecycle |
| Quan sát | Trace request-response trực tiếp | Cần correlation qua nhiều message và bước xử lý |
| Trải nghiệm người dùng | Phù hợp khi cần phản hồi ngay | Phù hợp khi có thể hiển thị pending hoặc hoàn tất sau |

Không có lựa chọn nào tốt trong mọi tình huống. Chọn theo điều caller thực sự cần biết và thời điểm nghiệp vụ cần biết điều đó.

## 2. Bắt đầu từ yêu cầu nghiệp vụ, không bắt đầu từ công nghệ

Trước khi chọn HTTP, message broker hay event bus, hãy trả lời các câu hỏi:

1. Caller có cần kết quả của provider để hoàn tất quyết định hiện tại không?
2. Người dùng hoặc hệ thống gọi có thể chấp nhận trạng thái pending không?
3. Nếu provider tạm thời không sẵn sàng, quy trình có thể tiếp tục an toàn không?
4. Dữ liệu cần đọc phải mới đến mức nào?
5. Công việc có tác dụng phụ hoặc cần idempotency không?
6. Thứ tự xử lý có ý nghĩa nghiệp vụ không?
7. Có cần phản hồi cho từng request, hay chỉ cần thông báo một sự kiện đã xảy ra?
8. Ai chịu trách nhiệm retry, theo dõi và xử lý công việc thất bại?
9. Thời gian chờ tối đa và ngân sách latency là bao nhiêu?
10. Có cần hủy thao tác nếu caller không còn quan tâm không?

Ví dụ:
- Kiểm tra quyền truy cập trước khi trả dữ liệu thường cần kết quả đồng bộ vì hệ thống phải quyết định ngay có cho phép hay không.
- Gửi email xác nhận sau khi đặt hàng thường có thể bất đồng bộ vì việc gửi email không quyết định đơn đã được chấp nhận.
- Giữ hàng trước khi xác nhận đơn thường cần phản hồi có thẩm quyền từ Inventory, nhưng có thể nằm trong một workflow bất đồng bộ nếu nghiệp vụ cho phép đơn ở trạng thái đang xử lý.
- Tạo báo cáo lớn có thể trả job ID ngay, sau đó worker tạo file và cập nhật trạng thái.
- Cập nhật search index thường có thể theo event vì dữ liệu tìm kiếm chấp nhận trễ trong một khoảng xác định.

Cùng một capability có thể cần cả hai kiểu. Payment có thể cung cấp lệnh authorize đồng bộ để nhận kết quả nhanh, đồng thời phát event PaymentSettled để thông báo kết quả quyết toán đến sau.

## 3. Khi nào nên dùng giao tiếp đồng bộ?

Đồng bộ phù hợp khi caller cần kết quả có thẩm quyền trước khi đưa ra quyết định tiếp theo.

Các trường hợp thường gặp:

- Kiểm tra quyền hoặc chính sách phải được áp dụng trước khi trả dữ liệu.
- Xác thực thông tin cần thiết để tiếp tục một thao tác.
- Truy vấn dữ liệu cần mới theo cam kết của owner.
- Một command cần trả kết quả chấp nhận/từ chối ngay.
- Người dùng cần phản hồi tức thời và thao tác nằm trong ngân sách latency.
- Tác vụ ngắn, có giới hạn tài nguyên và provider có khả năng đáp ứng ổn định.

Ví dụ kiểm tra tồn kho có thẩm quyền:

~~~ts
type Availability = Readonly<{
  productId: string;
  availableQuantity: number;
  version: number;
}>;

interface InventoryQueries {
  getAvailability(productId: string): Promise<Availability>;
}

class AddToCartHandler {
  constructor(private readonly inventory: InventoryQueries) {}

  async execute(productId: string, quantity: number): Promise<void> {
    const availability = await this.inventory.getAvailability(productId);

    if (availability.availableQuantity < quantity) {
      throw new InsufficientStockError();
    }

    // Thêm vào giỏ; thao tác này chưa giữ hàng.
  }
}
~~~

Đây là truy vấn để hiển thị hoặc kiểm tra sơ bộ. Nó không bảo đảm hàng vẫn còn khi checkout vì trạng thái có thể thay đổi sau khi query. Nếu nghiệp vụ cần giữ hàng, phải gọi command reserve có thẩm quyền; không được coi một read response là reservation.

Đồng bộ thường đơn giản hơn khi cần một quyết định ngay, nhưng mỗi dependency bổ sung có thể tăng latency và xác suất request thất bại. Hãy giới hạn số hop và thời gian chờ.

## 4. Khi nào nên dùng giao tiếp bất đồng bộ?

Bất đồng bộ phù hợp khi caller không cần chờ kết quả cuối cùng hoặc khi công việc có thể hoàn tất sau request ban đầu.

Các trường hợp thường gặp:

- Gửi thông báo, lập chỉ mục, analytics hoặc đồng bộ read model.
- Xử lý tệp, báo cáo, video hoặc tác vụ dài.
- Công việc có thể được xếp hàng để điều tiết tải.
- Một sự kiện cần thông báo cho nhiều consumer độc lập.
- Quy trình nhiều bước cần lưu trạng thái và phục hồi sau lỗi.
- Provider có thời gian sẵn sàng không ổn định nhưng công việc có thể chờ.
- Caller cần được giải phóng nhanh và có thể tra cứu kết quả sau.

Ví dụ gửi yêu cầu tạo báo cáo:

~~~ts
type ReportJobAccepted = Readonly<{
  jobId: string;
  status: "queued";
}>;

interface ReportJobs {
  submit(command: CreateReportCommand): Promise<ReportJobAccepted>;
  getStatus(jobId: string): Promise<ReportJobStatus>;
}
~~~

API có thể trả HTTP 202 Accepted cùng job ID. Worker xử lý sau đó. Client có thể polling trạng thái, nhận webhook hoặc subscribe notification khi báo cáo sẵn sàng.

Điểm cần làm rõ: 202 có nghĩa yêu cầu đã được chấp nhận theo hợp đồng, không có nghĩa công việc đã hoàn tất. Hệ thống cần công bố trạng thái queued, running, succeeded, failed hoặc cancelled và thời gian lưu kết quả.

Bất đồng bộ không xóa lỗi. Nó chuyển lỗi sang một lifecycle khác cần retry, quan sát, dead-letter và thao tác phục hồi.

## 5. Phân biệt command, query và event

Ba loại thông điệp thường bị dùng lẫn nhau:

- **Query:** yêu cầu dữ liệu và mong đợi một kết quả. Thường là request/response đồng bộ, nhưng cũng có thể tạo tác vụ truy vấn bất đồng bộ nếu kết quả lớn hoặc lâu.
- **Command:** yêu cầu một owner thực hiện hành động. Command có thể đồng bộ nếu caller cần kết quả ngay, hoặc bất đồng bộ nếu chấp nhận pending.
- **Event:** thông báo một sự kiện đã xảy ra. Event thường được phát bất đồng bộ và có thể có nhiều consumer.

Ví dụ:

| Message | Ý nghĩa | Dạng thường phù hợp |
|---|---|---|
| GetAvailability | Hỏi số lượng khả dụng | Query đồng bộ |
| ReserveItems | Yêu cầu Inventory giữ hàng | Command; đồng bộ hoặc bất đồng bộ tùy workflow |
| InventoryReserved | Thông báo reservation đã được tạo | Event bất đồng bộ |
| SendOrderEmail | Yêu cầu gửi email | Command bất đồng bộ |
| OrderConfirmed | Thông báo đơn đã xác nhận | Event bất đồng bộ |
| GetReportStatus | Hỏi trạng thái job | Query đồng bộ |

Event không phải command được đổi tên. Event mô tả điều đã xảy ra; command mô tả điều caller muốn owner thực hiện. Nếu event yêu cầu một consumer phải làm điều gì đó, consumer vẫn cần xác định command hoặc policy của mình.

## 6. Trade-off về latency và trải nghiệm người dùng

Với chuỗi gọi đồng bộ tuần tự, latency đầu cuối gần bằng tổng thời gian các bước cộng overhead:

\[
T_{total} \approx T_1 + T_2 + \dots + T_n + T_{network}
\]

Nếu các bước độc lập và được gọi song song, latency gần bằng bước chậm nhất cộng overhead, nhưng tải và số dependency vẫn còn.

Bất đồng bộ có thể rút ngắn thời gian phản hồi ban đầu vì caller chỉ chờ message được chấp nhận. Tuy nhiên, thời gian hoàn tất nghiệp vụ vẫn tồn tại và người dùng có thể phải chờ trạng thái cuối cùng.

Ví dụ:
- Đồng bộ: người dùng bấm “xác nhận”, hệ thống chờ Payment và Inventory, sau đó trả kết quả.
- Bất đồng bộ: hệ thống tạo workflow, trả “đang xử lý”, rồi cập nhật khi Payment và Inventory hoàn tất.

Cần đo hai loại thời gian:
- **Response latency:** thời gian caller nhận phản hồi.
- **Completion latency:** thời gian toàn bộ công việc nghiệp vụ hoàn tất.

Tối ưu response latency bằng cách trả pending có thể cải thiện UX nếu giao diện giải thích rõ trạng thái. Nếu người dùng cần xác nhận chắc chắn ngay, trả pending mà không có cách theo dõi có thể làm trải nghiệm tệ hơn.

## 7. Trade-off về availability và failure propagation

Trong lời gọi đồng bộ, provider cần sẵn sàng trong thời gian caller chờ. Nếu caller phụ thuộc vào ba provider bắt buộc, lỗi hoặc timeout của một provider có thể làm cả request thất bại.

Một cách ước lượng đơn giản: nếu các dependency độc lập và mỗi dependency có availability Aᵢ, availability của một request cần tất cả dependency gần bằng tích các Aᵢ. Giả định độc lập thường không đúng hoàn toàn, nhưng phép tính cho thấy thêm dependency bắt buộc có thể giảm khả năng hoàn tất.

Bất đồng bộ giảm phụ thuộc vào availability tức thời của consumer nếu message broker có thể nhận và lưu message bền vững. Tuy vậy:
- Broker trở thành dependency quan trọng.
- Queue có thể đầy hoặc tăng backlog.
- Consumer có thể dừng lâu.
- Message có thể bị poison hoặc không xử lý được.
- Hệ thống có thể xác nhận đã nhận message nhưng không bao giờ hoàn tất nếu thiếu giám sát.

Hãy xác định điểm chấp nhận trách nhiệm:
- Nếu API trả success sau khi ghi message vào outbox/broker, nó đang cam kết message đã được lưu bền vững theo mức bảo đảm cụ thể.
- Nếu API trả success sau khi chỉ đưa message vào bộ nhớ, process crash có thể làm mất yêu cầu.
- Nếu consumer chưa xử lý, nghiệp vụ phải biểu diễn trạng thái pending chứ không được coi là hoàn tất.

## 8. Coupling về thời gian và availability

Giao tiếp đồng bộ tạo **temporal coupling**: caller và provider phải cùng sẵn sàng trong khoảng thời gian thực hiện request. Caller còn bị ràng buộc bởi timeout, connection pool và năng lực phục vụ của provider.

Bất đồng bộ có thể giảm temporal coupling vì publisher và consumer không cần chạy cùng lúc. Nhưng nó tạo các dạng coupling khác:
- Schema và version của message.
- Semantics của event và trạng thái workflow.
- Ordering, partition key và delivery guarantees.
- Retention, replay và dead-letter policy.
- Consumer group và quyền sở hữu subscription.
- Thời hạn xử lý và SLA hoàn tất.

Ví dụ, Order phát event OrderPlaced. Inventory consumer phụ thuộc schema event và semantics của trường orderId, items, quantity. Nếu publisher đổi ý nghĩa quantity mà không version contract, consumer vẫn bị coupling dù giao tiếp bất đồng bộ.

Một message contract ổn định và có version là điều kiện để asynchronous communication giảm coupling thay vì chuyển coupling từ call API sang message schema.

## 9. Nhất quán dữ liệu và độ mới

Đồng bộ không tự động bảo đảm consistency; điều đó phụ thuộc contract và storage semantics. Tuy nhiên, một query đồng bộ tới owner có thể cung cấp dữ liệu mới theo mức nhất quán mà owner cam kết.

Bất đồng bộ thường tạo eventual consistency: publisher phát event, consumer xử lý sau, projection được cập nhật sau một khoảng thời gian.

Cần xác định:
- Dữ liệu được đọc từ nguồn có thẩm quyền hay read model?
- Projection có thể trễ bao lâu?
- Consumer có cần biết version hoặc updatedAt không?
- Có cho phép hiển thị dữ liệu cũ không?
- Nếu event bị trễ hoặc mất, cơ chế reconcile là gì?
- Một quyết định nghiệp vụ có thể dựa trên snapshot cũ không?

Ví dụ:
- Search index có thể trễ vài giây mà vẫn chấp nhận được.
- Số dư tài khoản dùng để quyết định một giao dịch có thể cần kiểm tra đồng bộ tại owner.
- Dashboard báo cáo thường chấp nhận eventual consistency.
- Reservation hàng cần một thao tác có thẩm quyền, tránh chỉ dựa vào projection tồn kho có thể cũ.

Đừng dùng event để thay một query cần dữ liệu mới nếu nghiệp vụ không chấp nhận stale read. Cũng đừng gọi đồng bộ mọi nguồn chỉ để làm một dashboard, nếu dữ liệu có thể được tổng hợp và cập nhật theo event.

## 10. Tác động đến transaction và tính nguyên tử

Một transaction database cục bộ có thể bảo đảm nhiều thay đổi cùng commit hoặc rollback trong một database. Một chuỗi gọi đồng bộ qua nhiều service không tự động trở thành một transaction phân tán. Nếu service A commit rồi service B thất bại, trạng thái A đã thay đổi.

Bất đồng bộ cũng không tự giải quyết transaction. Publisher có thể commit dữ liệu nhưng crash trước khi publish event; hoặc publish event rồi transaction rollback.

Một pattern phổ biến là transactional outbox:
1. Trong cùng transaction database, lưu thay đổi nghiệp vụ và một bản ghi outbox.
2. Worker đọc outbox và publish message.
3. Sau khi publish thành công, đánh dấu hoặc lưu trạng thái đã gửi.
4. Consumer xử lý idempotently.

~~~text
Application command
       |
       v
+------------------------+
| One database transaction|
| - update business data  |
| - insert outbox record  |
+------------------------+
       |
       v
Outbox publisher
       |
       v
Message broker
       |
       v
Consumer
~~~

Outbox giúp tránh khoảng hở giữa commit dữ liệu và phát message, nhưng publisher có thể gửi lặp nếu crash sau publish trước khi đánh dấu. Consumer vẫn cần idempotency.

Nếu workflow gồm nhiều owner, hãy xem xét Saga hoặc process manager. Mỗi bước có thể commit cục bộ và có hành động bù khi bước sau thất bại. Compensation không phải rollback nguyên tử; nó là hành động nghiệp vụ mới có thể thất bại và cần theo dõi.

## 11. Xử lý lỗi trong giao tiếp đồng bộ

Một contract đồng bộ cần quy định rõ:
- Timeout tổng và timeout từng hop.
- Deadline được truyền xuyên suốt request.
- Lỗi nào là validation, business rejection, provider unavailable hoặc protocol error.
- Retry có được phép không và tối đa bao nhiêu lần.
- Idempotency key cho command có side effect.
- Circuit breaker hoặc bulkhead khi provider lỗi kéo dài.
- Hành vi fallback nếu có.
- Cancellation khi caller không còn chờ.

Không nên retry mọi lỗi. Validation và business rejection thường không retry được. Timeout sau khi gửi command có thể để lại kết quả chưa xác định; trước khi gửi lại cần tra cứu theo idempotency key hoặc operation ID.

~~~ts
type ReserveResult =
  | { status: "reserved"; reservationId: string }
  | { status: "rejected"; reason: "insufficient-stock" }
  | { status: "unknown"; operationId: string };

interface InventoryCommands {
  reserve(command: {
    orderId: string;
    items: readonly { productId: string; quantity: number }[];
    idempotencyKey: string;
  }): Promise<ReserveResult>;
}
~~~

Union result làm rõ rằng timeout hoặc mất kết nối không đồng nghĩa với reservation thất bại. Consumer có thể tra cứu operationId hoặc idempotency key để xác định kết quả.

## 12. Xử lý lỗi trong giao tiếp bất đồng bộ

Một consumer bất đồng bộ cần chính sách lifecycle:
- Retry có giới hạn và backoff.
- Phân loại lỗi retryable và non-retryable.
- Dead-letter queue hoặc quarantine cho message không xử lý được.
- Idempotency khi message được giao lại.
- Xử lý message đến trễ hoặc sai thứ tự.
- Theo dõi backlog, age of oldest message và consumer lag.
- Reconciliation khi event bị mất hoặc trạng thái không đồng bộ.
- Quy trình replay an toàn.
- Owner xử lý poison message và alert.

Delivery semantics thường được mô tả như sau:
- **At-most-once:** message không được giao lại, nhưng có thể mất.
- **At-least-once:** message có thể được giao nhiều lần; consumer cần idempotent.
- **Effectively-once:** đạt hiệu ứng gần như một lần nhờ deduplication, idempotency và lưu trạng thái phù hợp; không nên giả định broker tự bảo đảm exactly-once cho toàn bộ nghiệp vụ.

Ví dụ consumer idempotent:

~~~ts
interface ProcessedMessages {
  hasProcessed(eventId: string): Promise<boolean>;
  markProcessed(eventId: string): Promise<void>;
}

class OrderConfirmedHandler {
  constructor(
    private readonly processed: ProcessedMessages,
    private readonly notifications: NotificationSender
  ) {}

  async handle(event: OrderConfirmed): Promise<void> {
    if (await this.processed.hasProcessed(event.eventId)) {
      return;
    }

    await this.notifications.sendOrderConfirmation(event.orderId);
    await this.processed.markProcessed(event.eventId);
  }
}
~~~

Đoạn mã minh họa ý tưởng nhưng có khoảng hở nếu notification gửi thành công rồi process crash trước khi markProcessed. Trong production cần thiết kế idempotency ở notification provider hoặc ghi nhận trạng thái gửi theo cách có thể phục hồi. Thứ tự lưu deduplication và side effect cần được thiết kế cùng transaction/outbox/inbox khi có thể.

## 13. Timeout, deadline và cancellation

Trong giao tiếp đồng bộ, timeout giới hạn thời gian caller chờ. Deadline là thời điểm cuối cùng mà toàn bộ thao tác còn có ý nghĩa. Nếu mỗi hop đặt timeout độc lập mà không truyền deadline, tổng thời gian có thể vượt ngân sách của caller.

Ví dụ request có deadline 2 giây:
- Gateway dùng 200 ms.
- Checkout dùng tối đa phần thời gian còn lại.
- Payment nhận deadline còn lại thay vì luôn được cấp 2 giây mới.
- Retry chỉ thực hiện nếu còn đủ ngân sách.

Timeout không chứng minh provider đã dừng. Nếu caller ngừng chờ nhưng provider tiếp tục thực hiện side effect, hệ thống cần idempotency và trạng thái operation.

Trong bất đồng bộ, timeout có thể áp dụng cho:
- Thời gian chờ message được broker xác nhận.
- Thời hạn consumer phải bắt đầu xử lý.
- SLA hoàn tất workflow.
- Lease/visibility timeout cho worker.
- Hạn cuối nghiệp vụ, chẳng hạn reservation hết hiệu lực.

Cancellation cần semantics rõ: hủy việc chờ, yêu cầu hủy công việc, hay xác nhận rằng công việc đã được hủy. Không được coi ba hành động đó là tương đương.

## 14. Backpressure và điều tiết tải

Đồng bộ thường truyền áp lực ngược về caller: provider chậm làm caller giữ connection, thread hoặc request slot lâu hơn. Nếu không giới hạn, một provider chậm có thể làm cạn tài nguyên ở các consumer.

Bất đồng bộ dùng queue để hấp thụ burst, nhưng queue không tạo năng lực xử lý vô hạn. Khi tốc độ publish lớn hơn tốc độ consume, backlog tăng.

Cần theo dõi:
- Publish rate và consume rate.
- Queue depth và tuổi message lâu nhất.
- Consumer lag.
- Số lần retry và dead-letter.
- Concurrency và giới hạn tài nguyên.
- Thời gian hoàn tất theo loại công việc.

Biện pháp điều tiết:
- Giới hạn concurrency của worker.
- Batch message với kích thước phù hợp.
- Rate limit theo provider.
- Pause hoặc throttle publisher khi cần.
- Dùng queue riêng cho workload có SLA khác nhau.
- Đặt retry budget và backoff.
- Dùng bulkhead để một nhóm công việc không chiếm hết worker.

Không nên dùng queue như kho lưu vô hạn. Cần retention, quota, cảnh báo backlog và quy trình xử lý khi consumer ngừng hoạt động.

## 15. Thứ tự và quan hệ nhân quả

Đồng bộ request/response thường giữ thứ tự trong một luồng caller nếu caller await từng bước. Nhưng nhiều request đồng thời vẫn có thể hoàn thành sai thứ tự.

Bất đồng bộ càng cần quy định ordering:
- Có cần giữ thứ tự theo aggregate hoặc entity không?
- Có thể xử lý song song giữa các entity không?
- Event có version hoặc sequence number không?
- Consumer xử lý event cũ như thế nào?
- Có thể nhận event trùng không?
- Correlation ID và causation ID giúp truy vết chuỗi nào?

Ví dụ, OrderUpdated version 8 đến trước version 7. Consumer projection có thể bỏ qua version 7 nếu version 8 đã được áp dụng, hoặc cần lưu lịch sử đầy đủ tùy mục đích. Quy tắc phải rõ và được kiểm thử.

Không nên dựa vào thứ tự toàn cục của broker nếu broker chỉ bảo đảm thứ tự trong một partition. Hãy chọn partition key theo aggregate nếu cần ordering trong phạm vi đó.

## 16. Quan sát và chẩn đoán hai kiểu giao tiếp

Đồng bộ thường có một trace gắn request và các downstream span. Bất đồng bộ cần nối trace qua producer, broker và consumer, kể cả khi xử lý diễn ra sau nhiều phút.

Thông tin nên có:
- Correlation ID cho use case hoặc workflow.
- Causation ID cho message đã kích hoạt message hiện tại.
- Message/event ID để deduplicate.
- Aggregate ID và version nếu phù hợp.
- Producer, consumer và contract version.
- Timestamp tạo, nhận và xử lý.
- Retry count và dead-letter reason.
- Workflow/job ID và trạng thái.

Metric cho đồng bộ:
- p50/p95/p99 latency.
- Timeout và error rate.
- Connection pool saturation.
- Retry count và circuit breaker state.
- Dependency availability.

Metric cho bất đồng bộ:
- Queue depth.
- Age of oldest message.
- Consumer lag.
- Processing duration.
- Retry/dead-letter rate.
- End-to-end completion latency.
- Số workflow pending quá hạn.

Không log secret hoặc toàn bộ payload nhạy cảm. Dùng metadata đã lọc để truy vết và giữ dữ liệu nghiệp vụ theo chính sách lưu trữ.

## 17. Bảo mật và quyền truy cập

Đồng bộ và bất đồng bộ đều cần xác thực và authorization, nhưng nơi thực hiện có thể khác nhau.

Với đồng bộ:
- Xác thực caller và audience.
- Kiểm tra quyền tại owner có thẩm quyền.
- Giới hạn payload, request rate và timeout.
- Không tin header hoặc identity do caller tự khai nếu chưa xác minh.

Với bất đồng bộ:
- Xác thực publisher và quyền publish topic/queue.
- Consumer xác minh nguồn, schema và tenant context.
- Không coi việc có thể gửi message là quyền thực hiện mọi hành động.
- Bảo vệ message broker, encryption và retention.
- Kiểm tra replay và message giả mạo.
- Tránh đưa credential hoặc PII không cần thiết vào event.

Event thường được lưu lâu hơn request HTTP, có thể được replay hoặc nhiều consumer đọc. Vì vậy cần tối thiểu hóa dữ liệu, phân quyền topic và có chính sách xóa/retention.

## 18. Kết hợp đồng bộ và bất đồng bộ trong một workflow

Nhiều hệ thống thực tế dùng cả hai. Một workflow có thể nhận command đồng bộ để xác nhận đã tiếp nhận, rồi xử lý bất đồng bộ và công bố event khi hoàn tất.

Ví dụ tạo đơn:
1. API đồng bộ xác thực request và tạo Order ở trạng thái pending.
2. Trong cùng transaction, ghi Order và outbox event OrderSubmitted.
3. Worker xử lý kiểm tra tín dụng và giữ hàng.
4. Các bước phát kết quả CreditApproved hoặc InventoryReserved.
5. Workflow cập nhật Order thành confirmed hoặc rejected.
6. API query hoặc notification cho client biết kết quả.

~~~text
Client
  |
  | POST /orders
  v
Order API
  |
  | transaction: Order(pending) + Outbox
  v
Outbox Publisher ---> Broker
                         |
                         v
                   Order Workflow
                    |          |
                    v          v
                  Credit    Inventory
                    |          |
                    +----+-----+
                         |
                         v
                 Order status update
                         |
                         v
                Query / notification
~~~

API có thể trả 202 với orderId. Hợp đồng cần nói rõ:
- Khi nào order được coi là accepted?
- Pending có thể tồn tại bao lâu?
- Khi nào chuyển sang confirmed/rejected?
- Client tra cứu bằng endpoint nào?
- Nếu workflow thất bại, ai retry hoặc xử lý thủ công?
- Nếu người dùng hủy khi đang xử lý, semantics là gì?

Không nên trả 200 với ý nghĩa “đơn đã xác nhận” nếu thực tế mới chỉ lưu yêu cầu vào queue.

## 19. Bảng quyết định nhanh theo yêu cầu

| Yêu cầu | Lựa chọn thường phù hợp | Điều kiện cần |
|---|---|---|
| Cần quyết định quyền truy cập ngay | Đồng bộ | Timeout ngắn, owner có thẩm quyền |
| Cần query dữ liệu mới trước khi tiếp tục | Đồng bộ | Contract consistency rõ |
| Gửi email sau giao dịch | Bất đồng bộ | Retry, idempotency và trạng thái gửi |
| Tạo báo cáo dài | Bất đồng bộ | Job ID, status query, retention |
| Cập nhật search index | Bất đồng bộ | Chấp nhận lag và có replay/rebuild |
| Giữ hàng để xác nhận đơn | Command đồng bộ hoặc workflow async | Quy định reservation, expiry và compensation |
| Thanh toán cần xác nhận trước khi tiếp tục | Thường đồng bộ cho authorize, event cho kết quả sau | Idempotency và unknown outcome |
| Phát thông báo cho nhiều consumer | Event bất đồng bộ | Versioned schema và consumer ownership |
| Chạy workflow nhiều bước, lâu | Bất đồng bộ/process manager | Durable state, retry và compensation |
| Đọc dữ liệu nhỏ, ổn định trong cùng use case | Đồng bộ | Latency và availability nằm trong budget |

Bảng là điểm khởi đầu. Quyết định cuối cùng phải dựa vào semantics và SLA của nghiệp vụ, không chỉ loại thao tác.

## 20. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng async cho mọi lời gọi | Workflow phức tạp, pending và eventual consistency không cần thiết | Chỉ async khi có lợi ích rõ |
| Dùng sync cho mọi bước | Caller giữ tài nguyên và phụ thuộc availability của tất cả provider | Tách tác vụ không cần kết quả tức thời |
| Coi event là command | Consumer không rõ event mô tả điều đã xảy ra hay yêu cầu hành động | Phân biệt event và command |
| Trả success khi chỉ enqueue nhưng không nói rõ | Caller hiểu nhầm công việc đã hoàn tất | Trả accepted/pending và job ID |
| Không có idempotency | Message hoặc request lặp tạo side effect trùng | Dùng operation ID, deduplication và idempotent handler |
| Retry mọi lỗi | Tải tăng, tạo giao dịch trùng | Phân loại lỗi và retry budget |
| Timeout nhưng không biết kết quả | Caller gửi lại command có thể đã thành công | Trạng thái unknown và query theo idempotency key |
| Không có dead-letter/reconciliation | Message lỗi nằm im hoặc mất dấu | DLQ, alert và quy trình replay |
| Dùng event nhưng không version schema | Consumer cũ bị hỏng khi publisher đổi payload | Version contract và compatibility tests |
| Dựa vào ordering toàn cục | Race khi broker chỉ bảo đảm thứ tự theo partition | Partition theo aggregate và version |
| Queue không giới hạn | Backlog tăng đến khi cạn storage hoặc SLA | Quota, backpressure và cảnh báo |
| Dùng async để che ownership sai | Nhiều consumer cùng quyết định hoặc ghi dữ liệu | Giữ write authority tại owner |
| Đo response latency nhưng bỏ completion latency | UX có vẻ nhanh nhưng nghiệp vụ treo | Theo dõi cả hai mốc |

## 21. Quy trình lựa chọn và kiểm chứng

Khi thiết kế một ranh giới giao tiếp mới, hãy làm theo các bước:

1. **Mô tả quyết định nghiệp vụ:** caller cần biết điều gì để tiếp tục?
2. **Xác định owner:** thành phần nào có thẩm quyền cho dữ liệu hoặc hành động?
3. **Đặt SLA:** response latency, completion latency, availability và deadline.
4. **Xác định consistency:** dữ liệu phải mới đến đâu, pending/stale có chấp nhận không?
5. **Chọn interaction:** query, command hay event; sync hay async.
6. **Thiết kế lỗi:** timeout, unknown outcome, retry, idempotency, cancellation và compensation.
7. **Thiết kế lifecycle:** nếu async, ai theo dõi job, queue, dead-letter và trạng thái?
8. **Định nghĩa contract:** schema, version, ordering, ownership và compatibility.
9. **Kiểm thử:** contract tests, failure path, duplicate, late message và timeout.
10. **Quan sát:** trace, correlation ID, queue lag, latency và completion rate.
11. **Đánh giá sau triển khai:** so sánh SLA và failure rate với mục tiêu.
12. **Điều chỉnh:** chuyển sync sang async hoặc ngược lại khi bằng chứng cho thấy trade-off đã thay đổi.

Hãy ghi lại lý do chọn kiểu giao tiếp. Ví dụ: “Notification được xử lý bất đồng bộ vì việc gửi email không quyết định trạng thái đơn; API chỉ cam kết event được lưu bền vững, consumer có retry và trạng thái gửi được quan sát.” Một quyết định như vậy rõ hơn câu “dùng queue để scale”.

## 22. Checklist review

Trước khi chấp nhận một contract giao tiếp, hãy hỏi:

- [ ] Caller có cần kết quả ngay để đưa ra quyết định nghiệp vụ không?
- [ ] Có thể biểu diễn trạng thái pending mà không làm sai semantics không?
- [ ] Owner và write authority đã rõ chưa?
- [ ] Response latency và completion latency có SLA riêng không?
- [ ] Mức nhất quán và freshness đã được công bố chưa?
- [ ] Sync call có timeout, deadline và giới hạn retry không?
- [ ] Async message có schema version, idempotency và ordering policy không?
- [ ] Có xử lý duplicate, late message, poison message và dead-letter không?
- [ ] Outbox/inbox hoặc cơ chế bền vững có cần thiết không?
- [ ] Workflow có trạng thái, owner, timeout và compensation không?
- [ ] Queue có backpressure, quota và cảnh báo backlog không?
- [ ] Correlation ID và trace nối được qua các bước không?
- [ ] Authorization và dữ liệu nhạy cảm được bảo vệ ở cả publisher và consumer không?
- [ ] Contract tests và failure-path tests bao phủ các trade-off quan trọng chưa?
- [ ] Có đo cả response time, completion time, availability và operational cost không?

## Kết luận

Đồng bộ phù hợp khi caller cần kết quả có thẩm quyền ngay để tiếp tục quyết định; bất đồng bộ phù hợp khi công việc có thể hoàn tất sau, cần hấp thụ tải hoặc cần tách availability và vòng đời của consumer. Lựa chọn phải dựa trên latency, consistency, failure propagation, transaction, backpressure, ordering, observability và trải nghiệm người dùng. Đồng bộ tạo temporal coupling; bất đồng bộ chuyển một phần phụ thuộc sang message schema, workflow state và delivery semantics. Cả hai đều cần contract ổn định, owner rõ, xử lý lỗi và kiểm thử. Hãy chọn kiểu giao tiếp theo một đánh đổi nghiệp vụ có thể giải thích và đo lường, rồi theo dõi cả thời gian phản hồi lẫn thời gian hoàn tất để xác nhận thiết kế thực sự đáp ứng nhu cầu.
