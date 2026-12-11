# Quản lý đăng ký callback và thời điểm bắt đầu nhận sự kiện

Callback và event handler giúp một thành phần phản ứng khi một sự kiện xảy ra mà không cần publisher gọi trực tiếp từng consumer. Cách giao tiếp này giảm liên kết trực tiếp, nhưng tạo ra một vấn đề thiết kế quan trọng: **khi nào callback được đăng ký, khi nào nó thực sự bắt đầu nhận sự kiện và ai chịu trách nhiệm kết thúc đăng ký?**

Nếu publisher phát sự kiện trước khi listener được đăng ký, một event bus trong bộ nhớ có thể bỏ lỡ sự kiện. Nếu callback được đăng ký nhiều lần, một event có thể kích hoạt cùng một xử lý nhiều lần. Nếu listener không được hủy khi thành phần dừng, callback cũ vẫn có thể chạy, giữ tham chiếu đến object đã hết vòng đời hoặc làm rò rỉ tài nguyên.

Trong thiết kế liên kết lỏng, việc đăng ký callback là một phần của vòng đời thành phần và cần được quản lý tường minh. Bài học này trình bày cách thiết kế hợp đồng subscription, xác định thời điểm sẵn sàng, tổ chức thứ tự khởi động và dừng, xử lý callback đang chạy, cùng cách kiểm thử các tình huống giao nhận sự kiện.

## 1. Phân biệt đăng ký callback và nhận sự kiện

### 1.1. Callback là một hợp đồng phản ứng

Callback là một hàm được truyền cho thành phần khác để thành phần đó gọi khi một điều kiện xảy ra. Event handler là callback có nhiệm vụ xử lý một sự kiện đã được phát.

Ví dụ:

~~~ts
type OrderConfirmed = {
  eventId: string;
  orderId: string;
  occurredAt: string;
};

type EventHandler<T> = (event: T) => void | Promise<void>;

interface EventBus {
  subscribe<T>(
    topic: string,
    handler: EventHandler<T>,
  ): Promise<Subscription>;

  publish<T>(topic: string, event: T): Promise<void>;
}

interface Subscription {
  unsubscribe(): Promise<void>;
}
~~~

Publisher chỉ biết tên topic và hợp đồng sự kiện. Subscriber đăng ký một handler để nhận sự kiện phù hợp. Publisher không cần biết lớp cụ thể hoặc danh sách listener đang tồn tại.

### 1.2. Ba thời điểm cần phân biệt

Một subscription có ít nhất ba thời điểm khác nhau:

1. **Được yêu cầu đăng ký:** thành phần gọi subscribe và cung cấp callback.
2. **Đã đăng ký:** event source đã ghi nhận callback hoặc consumer đã được cấu hình.
3. **Sẵn sàng nhận sự kiện:** cơ chế giao nhận có thể chuyển event đến callback theo bảo đảm của hệ thống.

Với event bus trong bộ nhớ, ba thời điểm này thường gần như trùng nhau vì đăng ký listener có thể hoàn tất đồng bộ. Với broker từ xa, subscribe có thể cần kết nối mạng, xác thực, tạo consumer, tham gia consumer group hoặc nhận assignment trước khi thực sự sẵn sàng.

Không nên coi việc gọi subscribe là bằng chứng rằng callback đã có thể nhận event. Hợp đồng cần nói rõ khi nào thao tác đăng ký được xem là hoàn tất.

### 1.3. Đăng ký callback không đồng nghĩa event được phát lại

Một event bus trong bộ nhớ thường chỉ chuyển event đến những listener đang đăng ký tại thời điểm publish. Nếu event được phát trước khi subscriber đăng ký, listener mới có thể không bao giờ nhìn thấy event đó.

Broker lưu trữ message có thể giữ event để consumer nhận sau, nhưng hành vi này phụ thuộc vào retention, consumer group, offset và chính sách replay. Việc tạo subscription mới không tự động bảo đảm nhận lại mọi event cũ.

Cần xác định rõ hệ thống đang dùng:

- **Ephemeral pub/sub:** chỉ nhận event khi listener đang hoạt động.
- **Durable subscription:** message được lưu và consumer có thể tiếp tục nhận sau khi kết nối lại.
- **Replay từ offset hoặc checkpoint:** consumer có thể yêu cầu đọc lại một phần lịch sử.
- **Callback nội bộ theo vòng đời object:** chỉ tồn tại trong thời gian một thành phần hoặc request còn hoạt động.

Đừng áp dụng giả định của một loại event source cho loại khác.

## 2. Xác định thời điểm bắt đầu nhận sự kiện

### 2.1. Đăng ký trước khi publisher bắt đầu phát

Với event bus trong cùng process, thứ tự khởi động thường cần bảo đảm:

1. Tạo event bus.
2. Tạo subscriber và đăng ký callback.
3. Chờ việc đăng ký hoàn tất.
4. Khởi động publisher hoặc mở cổng nhận request có thể phát event.

Ví dụ:

~~~ts
async function startApplication(): Promise<void> {
  const eventBus = createEventBus();

  const orderNotifications = new OrderNotificationSubscriber(eventBus);
  await orderNotifications.start();

  const orderService = createOrderService(eventBus);
  const server = createHttpServer(orderService);

  await server.listen();
}
~~~

Khi server bắt đầu nhận request, subscriber đã đăng ký. Nếu một request tạo và phát OrderConfirmed ngay sau khi server mở cổng, listener trong process đã sẵn sàng.

Nếu đăng ký thất bại, startup cần xử lý theo chính sách. Nếu thông báo là một phần bắt buộc của luồng khởi động hoặc nghiệp vụ, ứng dụng không nên âm thầm tiếp tục như thể listener đã hoạt động.

### 2.2. Không đăng ký ngầm trong constructor

Một cách dễ gây bất ngờ là đăng ký callback ngay trong constructor:

~~~ts
class OrderNotificationSubscriber {
  constructor(private readonly events: EventBus) {
    this.events.subscribe("order.confirmed", this.handle);
  }

  private handle = async (event: OrderConfirmed) => {
    // Gửi thông báo.
  };
}
~~~

Việc tạo object đồng thời tạo side effect và đăng ký listener. Người lắp ghép khó biết lúc nào listener bắt đầu hoạt động, việc khởi tạo có thể thất bại ở đâu và ai phải hủy đăng ký.

Constructor nên thiết lập trạng thái nội bộ và nhận collaborator. Hãy dùng phương thức start/register rõ ràng để bắt đầu nhận sự kiện, rồi dùng stop/close để kết thúc vòng đời.

### 2.3. Tách bước đăng ký khỏi bước mở traffic

Trong một ứng dụng HTTP, có thể khởi động subscriber trước khi server nhận request. Trong worker, có thể đăng ký handler và đợi consumer sẵn sàng trước khi đánh dấu process healthy.

Một trình tự tham khảo:

~~~mermaid
flowchart TD
    A[Tạo cấu hình và tài nguyên] --> B[Tạo event bus/client]
    B --> C[Đăng ký callback]
    C --> D{Subscription sẵn sàng?}
    D -->|Không| E[Fail startup hoặc retry theo chính sách]
    D -->|Có| F[Đánh dấu subscriber ready]
    F --> G[Mở traffic hoặc bắt đầu publisher]
    G --> H[Nhận và xử lý event]
    H --> I[Ngừng nhận traffic]
    I --> J[Hủy subscription và drain callback]
    J --> K[Đóng tài nguyên]
~~~

Thứ tự chính xác phụ thuộc vào event source và yêu cầu nghiệp vụ. Sơ đồ nhấn mạnh rằng readiness phải được xác định trước khi hệ thống nhận công việc có thể tạo event.

### 2.4. Readiness của process khác với readiness của subscriber

Một process có thể đã khởi động nhưng subscriber chưa sẵn sàng. Nếu readiness probe chỉ kiểm tra HTTP server đang mở cổng, hệ thống điều phối có thể gửi traffic quá sớm.

Có thể theo dõi trạng thái riêng:

- starting: đang tạo kết nối hoặc đăng ký handler.
- ready: subscription đã hoạt động theo hợp đồng.
- stopping: không nhận thêm công việc mới.
- failed: không thể đáp ứng điều kiện hoạt động.

Với một ứng dụng có nhiều subscriber, readiness có thể phụ thuộc vào những subscriber nào là bắt buộc. Một subscriber tùy chọn bị tắt không nhất thiết phải chặn toàn bộ ứng dụng; một subscriber bắt buộc cho nghiệp vụ quan trọng có thể phải chặn readiness.

## 3. Thiết kế hợp đồng subscription có vòng đời rõ ràng

### 3.1. Trả về handle để hủy đăng ký

Một lời gọi subscribe nên trả về handle hoặc token đại diện cho đăng ký đó. Handle cho phép đúng thành phần sở hữu callback hủy đăng ký khi kết thúc vòng đời.

~~~ts
interface Subscription {
  unsubscribe(): Promise<void>;
}

interface EventBus {
  subscribe<T>(
    topic: string,
    handler: EventHandler<T>,
  ): Promise<Subscription>;
}
~~~

Trong hợp đồng này, Promise chỉ nên hoàn tất khi subscription đã được đăng ký theo bảo đảm của event source. Nếu adapter cần phân biệt đăng ký và readiness, hãy thể hiện rõ bằng một phương thức hoặc trạng thái riêng thay vì để client tự đoán.

### 3.2. Quy định unsubscribe có nghĩa gì

Hợp đồng unsubscribe nên trả lời:

- Sau khi unsubscribe hoàn tất, event mới có còn gọi handler không?
- Callback đã bắt đầu trước lúc unsubscribe có được tiếp tục không?
- Unsubscribe có chờ các callback đang chạy hoàn tất không?
- Nếu unsubscribe được gọi nhiều lần, có an toàn không?
- Nếu event source đã mất kết nối, thao tác hủy đăng ký xử lý ra sao?

Một quy ước hữu ích là unsubscribe idempotent: gọi nhiều lần vẫn có kết quả an toàn. Tuy nhiên, việc dừng nhận event mới và việc chờ callback đang chạy là hai yêu cầu riêng. Nếu cần drain, hợp đồng có thể cung cấp close/drain rõ ràng.

### 3.3. Ví dụ quản lý vòng đời subscriber

~~~ts
class OrderNotificationSubscriber {
  private subscription?: Subscription;
  private starting?: Promise<void>;

  constructor(
    private readonly events: EventBus,
    private readonly handler: OrderNotificationHandler,
  ) {}

  async start(): Promise<void> {
    if (this.subscription) {
      return;
    }

    if (this.starting) {
      return this.starting;
    }

    this.starting = this.register();

    try {
      await this.starting;
    } finally {
      this.starting = undefined;
    }
  }

  private async register(): Promise<void> {
    const subscription = await this.events.subscribe<OrderConfirmed>(
      "order.confirmed",
      (event) => this.handler.handle(event),
    );

    this.subscription = subscription;
  }

  async stop(): Promise<void> {
    if (this.starting) {
      await this.starting;
    }

    const current = this.subscription;
    this.subscription = undefined;

    await current?.unsubscribe();
  }
}
~~~

Ví dụ minh họa việc tránh đăng ký lặp khi start được gọi nhiều lần và giữ handle để hủy đăng ký. Trong code production, cần quyết định rõ điều gì xảy ra nếu stop được gọi trong lúc start đang chờ hoặc nếu register thất bại. Một state machine tường minh có thể phù hợp hơn nếu subscriber có nhiều trạng thái kết nối và retry.

### 3.4. Không giữ handle ở nơi không sở hữu callback

Thành phần đăng ký callback thường là nơi hiểu callback phục vụ trách nhiệm nào và khi nào trách nhiệm đó kết thúc. Nó nên sở hữu subscription handle hoặc giao quyền sở hữu cho một lifecycle manager rõ ràng.

Không để một event bus toàn cục tự đăng ký callback của nhiều module mà không có cơ chế xác định ai chịu trách nhiệm unsubscribe. Khi module được unload, test kết thúc hoặc ứng dụng shutdown, callback cũ có thể vẫn tồn tại.

## 4. Quản lý đăng ký lặp và tính idempotent

### 4.1. Start có thể được gọi nhiều lần

Framework hoặc lifecycle hook có thể gọi start lại khi ứng dụng reload, reconnect hoặc phục hồi sau lỗi. Nếu mỗi lần start đều đăng ký listener mới, một event sẽ được xử lý nhiều lần.

Các biện pháp:

- Giữ trạng thái subscription hiện tại.
- Bảo đảm start idempotent hoặc từ chối chuyển trạng thái không hợp lệ.
- Chỉ đăng ký lại sau khi subscription cũ đã được dọn dẹp.
- Dùng registration key ổn định nếu event source hỗ trợ và hợp đồng cho phép.
- Kiểm thử gọi start nhiều lần chỉ tạo số đăng ký dự kiến.

Không dựa vào việc broker tự loại bỏ đăng ký trùng nếu chưa có bảo đảm rõ từ client library hoặc broker.

### 4.2. Idempotent registration khác với idempotent handler

Hai vấn đề thường bị nhầm:

- **Idempotent registration:** gọi start hoặc subscribe lặp không tạo thêm listener ngoài ý muốn.
- **Idempotent handling:** cùng một event được giao nhiều lần nhưng xử lý nghiệp vụ không tạo tác động trùng.

Một subscription chỉ được đăng ký một lần vẫn có thể nhận lại cùng event do retry hoặc delivery semantics của broker. Vì vậy, handler cần được thiết kế theo khả năng giao nhận thực tế, thường bao gồm event ID, deduplication hoặc thao tác ghi idempotent.

### 4.3. Ví dụ chống xử lý event trùng

~~~ts
interface ProcessedEventStore {
  hasProcessed(eventId: string): Promise<boolean>;
  markProcessed(eventId: string): Promise<void>;
}

class OrderNotificationHandler {
  constructor(
    private readonly processed: ProcessedEventStore,
    private readonly notifications: NotificationGateway,
  ) {}

  async handle(event: OrderConfirmed): Promise<void> {
    if (await this.processed.hasProcessed(event.eventId)) {
      return;
    }

    await this.notifications.sendOrderConfirmed(event.orderId);
    await this.processed.markProcessed(event.eventId);
  }
}
~~~

Đây chỉ là minh họa ý tưởng. Trong hệ thống thực tế, kiểm tra trùng, gửi thông báo và ghi nhận đã xử lý có thể cần transaction, outbox/inbox hoặc idempotency key để tránh khoảng hở khi process dừng giữa các thao tác. Nếu gửi thành công nhưng markProcessed thất bại, event được giao lại có thể gửi thông báo lần nữa.

## 5. Quản lý thời điểm publisher bắt đầu phát

### 5.1. Publisher không nên phát trước khi listener sẵn sàng nếu event không được lưu

Với event bus trong bộ nhớ không lưu trữ, publisher phát trước khi subscriber đăng ký có thể làm mất event. Cách đơn giản là tổ chức startup theo thứ tự: đăng ký listener trước, sau đó mới mở traffic hoặc kích hoạt publisher.

Nếu publisher và subscriber là hai process độc lập, không thể luôn điều khiển thứ tự khởi động toàn cục. Khi đó cần dùng broker có lưu message, durable subscription hoặc một cơ chế lưu trạng thái/outbox phù hợp.

### 5.2. Durable subscription và offset

Với broker, "đã subscribe" có thể có nhiều nghĩa:

- Consumer đã tạo kết nối.
- Consumer đã tham gia group.
- Partition đã được gán.
- Consumer đã bắt đầu polling.
- Consumer đã xác nhận offset hoặc checkpoint.

Ứng dụng cần biết điều kiện nào đủ để đánh dấu readiness. Nếu cần bảo đảm không bỏ lỡ event, cần hiểu retention, offset reset policy, subscription persistence và cách consumer tiếp tục sau reconnect.

Một consumer group đã tồn tại có thể tiếp tục từ offset đã commit. Một group mới có thể bắt đầu từ earliest hoặc latest tùy cấu hình. Chọn sai chính sách có thể làm xử lý lại lịch sử hoặc bỏ qua event cũ.

### 5.3. Outbox khi dữ liệu và event cần nhất quán

Nếu một use case lưu thay đổi nghiệp vụ rồi phát event, process có thể dừng giữa hai bước. Transactional outbox ghi dữ liệu nghiệp vụ và bản ghi event trong cùng database transaction; publisher riêng phát bản ghi outbox sau đó.

Cơ chế này giúp event không bị mất chỉ vì publisher chưa chạy tại thời điểm commit. Subscriber có thể khởi động sau và tiếp tục nhận event theo chính sách lưu trữ. Consumer vẫn cần xử lý duplicate an toàn vì publisher có thể gửi lại khi không chắc message đã được broker xác nhận.

Không cần thêm broker hoặc outbox cho mọi callback nội bộ. Chọn cơ chế dựa trên yêu cầu độ bền, quy mô, khả năng khôi phục và phạm vi process.

## 6. Xử lý callback đang chạy khi thành phần dừng

### 6.1. Unsubscribe không nhất thiết hủy callback đang thực thi

Giả sử callback đã bắt đầu xử lý một event, sau đó ứng dụng gọi unsubscribe. Nhiều event source chỉ ngăn các lần gọi mới; callback đang chạy vẫn tiếp tục. Nếu thành phần đóng database connection ngay lập tức, callback có thể lỗi giữa chừng.

Cần phân biệt:

- **Stop accepting:** không nhận event mới.
- **Unsubscribe:** loại bỏ listener khỏi event source.
- **Drain:** chờ callback đã bắt đầu hoàn tất trong giới hạn thời gian.
- **Cancel:** yêu cầu callback đang chạy dừng nếu handler hỗ trợ cancellation.
- **Dispose:** giải phóng tài nguyên sau khi công việc đã kết thúc hoặc được xử lý theo chính sách.

Không giả định unsubscribe tự động chờ drain. Hãy kiểm tra và ghi rõ semantics của adapter.

### 6.2. Trình tự shutdown

Một trình tự shutdown thường dùng:

1. Đánh dấu thành phần đang dừng để không nhận công việc mới.
2. Dừng publisher hoặc ngừng nhận traffic có thể tạo event mới trong process.
3. Unsubscribe listener hoặc pause consumer.
4. Chờ callback đang chạy hoàn tất trong deadline.
5. Xử lý message chưa hoàn tất theo semantics của broker: ack, nack, retry hoặc để được giao lại.
6. Đóng database, HTTP client và các tài nguyên mà handler sử dụng.

Nếu consumer dùng broker, chỉ ack sau khi công việc đạt điều kiện hoàn tất theo hợp đồng. Nếu process dừng trước khi ack, message có thể được giao lại; handler phải chịu được việc đó.

### 6.3. Dùng AbortSignal hoặc cancellation token khi phù hợp

Một callback dài có thể cần nhận tín hiệu hủy:

~~~ts
type EventHandler<T> = (
  event: T,
  signal: AbortSignal,
) => Promise<void>;

interface Subscription {
  unsubscribe(): Promise<void>;
  drain(deadlineMs: number): Promise<void>;
}
~~~

Event source hoặc lifecycle manager có thể cung cấp AbortSignal khi dừng. Handler cần kiểm tra tín hiệu ở các điểm an toàn và giải phóng tài nguyên đúng cách.

Không hủy giữa một thao tác ghi mà không biết transaction đang ở trạng thái nào. Cancellation phải được phối hợp với transaction, idempotency và quy trình phục hồi.

## 7. Xử lý lỗi và thứ tự thực thi callback

### 7.1. Xác định lỗi callback được xử lý ở đâu

Một callback có thể ném exception hoặc reject Promise. Event bus cần có hợp đồng rõ:

- Lỗi được truyền về publisher hay được ghi nhận riêng?
- Một handler lỗi có ngăn các handler khác chạy không?
- Có retry tự động không?
- Khi nào message được ack hoặc chuyển dead-letter?
- Có giới hạn thời gian xử lý không?

Với event bus trong bộ nhớ, publisher có thể chờ tất cả handler và nhận lỗi tổng hợp, hoặc event bus có thể cách ly lỗi từng handler. Không có lựa chọn đúng cho mọi ứng dụng; quan trọng là semantics không mơ hồ.

Với broker, handler thường cần phân biệt lỗi tạm thời và lỗi không thể xử lý. Retry vô hạn một message lỗi dữ liệu có thể chặn partition hoặc làm tăng backlog. Có thể cần retry có giới hạn và dead-letter queue.

### 7.2. Xác định callback chạy tuần tự hay đồng thời

Một event bus có thể gọi handler:

- Tuần tự theo thứ tự đăng ký.
- Song song tất cả handler.
- Song song theo partition hoặc key.
- Tuần tự trong cùng một consumer nhưng đồng thời giữa các consumer.

Nếu thứ tự có ý nghĩa nghiệp vụ, hợp đồng phải quy định cách bảo đảm thứ tự. Ví dụ, hai event OrderCreated và OrderConfirmed của cùng một đơn cần được xử lý đúng trình tự hoặc handler phải kiểm tra version/state trước khi áp dụng.

Không dựa vào thứ tự callback ngẫu nhiên của một thư viện khi hợp đồng không bảo đảm. Nếu xử lý song song, tránh chia sẻ mutable state không an toàn giữa các handler.

### 7.3. Callback không nên giữ công việc lâu hơn cần thiết

Handler nên thực hiện một trách nhiệm rõ ràng. Nếu cần xử lý lâu, có thể chuyển công việc vào queue hoặc workflow có trạng thái. Cần có giới hạn concurrency, timeout và giám sát backlog để callback chậm không làm cạn tài nguyên.

## 8. Ví dụ hoàn chỉnh về subscriber có start và stop

Ví dụ sau minh họa một subscriber sở hữu handle và tách đăng ký khỏi constructor. Hợp đồng EventBus quy định Promise subscribe chỉ hoàn tất khi listener đã được đăng ký để nhận event mới.

~~~ts
type OrderConfirmed = {
  eventId: string;
  orderId: string;
};

type EventHandler<T> = (event: T) => Promise<void>;

interface Subscription {
  unsubscribe(): Promise<void>;
  drain(deadlineMs: number): Promise<void>;
}

interface EventBus {
  subscribe<T>(
    topic: string,
    handler: EventHandler<T>,
  ): Promise<Subscription>;
}

interface OrderNotificationHandler {
  handle(event: OrderConfirmed): Promise<void>;
}

class OrderConfirmedSubscriber {
  private subscription?: Subscription;
  private startPromise?: Promise<void>;
  private stopping = false;

  constructor(
    private readonly bus: EventBus,
    private readonly handler: OrderNotificationHandler,
  ) {}

  async start(): Promise<void> {
    if (this.stopping) {
      throw new Error("Subscriber is stopping");
    }

    if (this.subscription) {
      return;
    }

    if (this.startPromise) {
      return this.startPromise;
    }

    this.startPromise = this.register();

    try {
      await this.startPromise;
    } finally {
      this.startPromise = undefined;
    }
  }

  private async register(): Promise<void> {
    const subscription = await this.bus.subscribe<OrderConfirmed>(
      "order.confirmed",
      async (event) => {
        await this.handler.handle(event);
      },
    );

    if (this.stopping) {
      await subscription.unsubscribe();
      return;
    }

    this.subscription = subscription;
  }

  async stop(deadlineMs = 10_000): Promise<void> {
    this.stopping = true;

    if (this.startPromise) {
      await this.startPromise;
    }

    const current = this.subscription;
    this.subscription = undefined;

    if (!current) {
      return;
    }

    await current.unsubscribe();
    await current.drain(deadlineMs);
  }
}
~~~

Điểm chính:

- Constructor chỉ nhận collaborator, không tạo side effect đăng ký.
- start là điểm bắt đầu nhận event có chủ đích.
- startPromise ngăn hai lời gọi start đồng thời tạo hai subscription.
- Nếu stop xảy ra trong lúc đăng ký, subscription vừa tạo sẽ được hủy ngay.
- stop hủy đăng ký trước rồi drain callback đang chạy theo hợp đồng.

Trong production, cần định nghĩa thêm hành vi khi subscribe thất bại, drain quá deadline, reconnect và retry. Nếu cần khởi động lại cùng một instance sau stop, nên dùng state machine rõ ràng thay vì chỉ đặt lại một boolean.

## 9. Kiểm thử thời điểm đăng ký và vòng đời callback

### 9.1. Kiểm thử listener được đăng ký trước khi publisher hoạt động

Một integration test có thể kiểm tra trình tự bootstrap:

- start subscriber.
- Chờ start hoàn tất.
- Publish một event.
- Xác nhận handler nhận event.
- Sau đó stop subscriber.
- Publish event khác và xác nhận handler không nhận thêm.

Test này giúp phát hiện race condition giữa startup và publish.

### 9.2. Kiểm thử đăng ký lặp

Gọi start hai lần và xác nhận chỉ có một subscription hoạt động. Gọi stop nhiều lần và xác nhận thao tác an toàn nếu hợp đồng quy định idempotent.

Cũng cần kiểm tra trường hợp hai lời gọi start đồng thời, vì đây là tình huống dễ tạo đăng ký trùng khi dùng async subscribe.

### 9.3. Kiểm thử unsubscribe và drain

Dùng một handler có thể tạm dừng bằng Promise để kiểm tra:

1. Publish event và chờ handler bắt đầu.
2. Gọi stop.
3. Xác nhận event mới không được giao.
4. Giải phóng handler đang chạy.
5. Xác nhận drain hoàn tất.
6. Xác nhận tài nguyên chỉ đóng sau khi handler đã kết thúc.

Nếu deadline drain hết hạn, cần xác nhận chính sách: shutdown chờ thêm, hủy callback, để broker giao lại message hay ghi nhận công việc chưa hoàn tất.

### 9.4. Kiểm thử duplicate, ordering và lỗi

Các trường hợp nên có:

- Cùng event ID được giao hai lần.
- Hai event cùng aggregate đến sai thứ tự.
- Handler ném lỗi hoặc reject Promise.
- Broker reconnect và giao lại message chưa ack.
- Callback chạy đồng thời vượt giới hạn concurrency.
- Event đến trong lúc subscriber đang dừng.

Unit test xác minh logic subscriber; contract test xác minh semantics của adapter; integration test với event source thực tế hoặc test broker xác minh readiness, offset và delivery behavior.

## 10. Những lỗi thiết kế thường gặp

### 10.1. Đăng ký callback trong constructor

Side effect bị ẩn trong quá trình tạo object, khiến thứ tự khởi động và trách nhiệm cleanup khó thấy. Hãy dùng lifecycle method hoặc bootstrap registration rõ ràng.

### 10.2. Mở publisher trước khi listener sẵn sàng

Với event source không lưu event, sự kiện đầu tiên có thể bị mất. Đăng ký và chờ readiness trước khi mở traffic hoặc phát event; với hệ phân tán, dùng durable delivery/outbox khi yêu cầu cần bảo đảm.

### 10.3. Không hủy subscription

Callback cũ có thể tiếp tục chạy sau khi module đã dừng, gây rò rỉ bộ nhớ hoặc sử dụng tài nguyên đã đóng. Giữ subscription handle và hủy theo vòng đời.

### 10.4. Nghĩ rằng subscribe một lần đồng nghĩa xử lý đúng một lần

Reconnect, retry hoặc broker redelivery có thể giao cùng event nhiều lần. Registration deduplication và handler idempotency giải quyết hai vấn đề khác nhau.

### 10.5. Không chờ callback đang chạy khi shutdown

Đóng tài nguyên quá sớm có thể làm callback lỗi giữa chừng. Tách unsubscribe khỏi drain và đặt deadline shutdown rõ ràng.

### 10.6. Phụ thuộc vào thứ tự handler không được cam kết

Nếu event bus xử lý song song hoặc không bảo đảm thứ tự đăng ký, kết quả có thể khác nhau giữa các lần chạy. Chỉ dựa vào ordering khi hợp đồng hoặc broker thực sự bảo đảm điều đó.

### 10.7. Dùng event để che giấu lời gọi đồng bộ bắt buộc

Nếu publisher cần kết quả ngay để tiếp tục, event bất đồng bộ có thể làm quy trình khó hiểu và khó phục hồi. Chọn request/response khi cần quyết định đồng bộ; chọn event khi phản ứng độc lập hoặc bất đồng bộ có ý nghĩa.

## 11. Quy trình thiết kế và triển khai

Khi thêm callback hoặc subscriber mới, có thể làm theo trình tự:

1. **Xác định sự kiện:** tên, schema, producer, consumer và ý nghĩa nghiệp vụ.
2. **Chọn semantics giao nhận:** ephemeral, durable, replay, at-most-once hoặc at-least-once theo khả năng nền tảng.
3. **Định nghĩa hợp đồng subscription:** điều kiện subscribe hoàn tất, readiness, unsubscribe và drain.
4. **Xác định chủ sở hữu callback:** thành phần nào đăng ký, giữ handle và chịu trách nhiệm cleanup.
5. **Thiết kế startup order:** đăng ký listener và chờ sẵn sàng trước khi mở publisher/traffic nếu cần.
6. **Thiết kế shutdown:** dừng công việc mới, unsubscribe, drain, xử lý message chưa ack rồi đóng tài nguyên.
7. **Ngăn đăng ký trùng:** bảo đảm start/reconnect không tạo listener ngoài ý muốn.
8. **Bảo vệ xử lý lặp:** dùng event ID, idempotency hoặc deduplication khi semantics giao nhận cho phép duplicate.
9. **Xác định lỗi và ordering:** retry, dead-letter, concurrency và thứ tự xử lý.
10. **Kiểm thử vòng đời:** startup, publish sớm, đăng ký lặp, stop, drain, reconnect và redelivery.
11. **Quan sát vận hành:** đo trạng thái subscription, lag, backlog, lỗi handler và thời gian xử lý.

Không phải hệ thống nào cũng cần một event broker hoặc framework lifecycle phức tạp. Một event bus nội bộ đơn giản có thể đủ nếu semantics và vòng đời được xác định rõ.

## 12. Checklist đánh giá subscription

- [ ] Đã phân biệt thời điểm yêu cầu đăng ký, đăng ký hoàn tất và sẵn sàng nhận event chưa?
- [ ] Hợp đồng có quy định subscribe hoàn tất khi nào không?
- [ ] Publisher có thể phát trước khi listener sẵn sàng không; nếu có, event có được lưu hoặc replay không?
- [ ] Ai sở hữu subscription handle và chịu trách nhiệm unsubscribe?
- [ ] Constructor có tránh đăng ký callback như side effect ẩn không?
- [ ] start có chống đăng ký trùng khi gọi lặp hoặc đồng thời không?
- [ ] unsubscribe có định nghĩa event mới và callback đang chạy được xử lý thế nào không?
- [ ] Shutdown có dừng nhận công việc mới, unsubscribe và drain trước khi đóng tài nguyên không?
- [ ] Handler có chịu được duplicate và retry theo delivery semantics không?
- [ ] Ordering và concurrency có được quy định nếu nghiệp vụ phụ thuộc vào chúng không?
- [ ] Lỗi callback, retry, ack/nack và dead-letter có chính sách rõ không?
- [ ] Có unit, contract và integration test cho readiness, startup, stop và reconnect không?
- [ ] Có metrics hoặc log để biết subscriber đang ready, lagging, failed hay stopping không?

**Kết luận:** Đăng ký callback là một phần của vòng đời thành phần, không chỉ là một lời gọi subscribe. Hãy xác định rõ khi nào đăng ký hoàn tất và khi nào subscriber sẵn sàng, mở publisher hoặc traffic theo đúng thứ tự, giữ handle để hủy đăng ký, và drain callback đang chạy trước khi đóng tài nguyên. Đồng thời, phân biệt đăng ký lặp với xử lý event lặp, xác định semantics giao nhận và kiểm thử các race condition quanh startup/shutdown. Khi thời điểm bắt đầu nhận sự kiện và quyền sở hữu subscription được quản lý tường minh, các thành phần có thể cộng tác bất đồng bộ mà vẫn giữ hành vi dự đoán được và ít phụ thuộc thời gian hơn.

