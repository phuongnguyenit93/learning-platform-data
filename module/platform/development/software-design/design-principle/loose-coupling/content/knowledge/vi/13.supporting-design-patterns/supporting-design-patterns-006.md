# Observer để phân phối thông báo và quản lý đăng ký phụ thuộc

## Mục tiêu bài học

Một thành phần thường cần thông báo cho các thành phần khác khi trạng thái hoặc một sự kiện nghiệp vụ thay đổi. Nếu thành phần phát sinh thay đổi gọi trực tiếp từng consumer, nó phải biết danh sách consumer, cách khởi tạo chúng và thứ tự gọi. Mỗi consumer mới có thể làm bên phát sinh thay đổi phải sửa theo.

Mẫu **Observer** giúp tách bên phát thông báo khỏi các bên nhận bằng cơ chế đăng ký và hủy đăng ký. Bên phát duy trì danh sách observer quan tâm; khi có thay đổi phù hợp, nó thông báo cho các observer đã đăng ký.

Trong thiết kế liên kết lỏng (Loose Coupling), Observer có thể giảm phụ thuộc trực tiếp giữa publisher và consumer, đồng thời tạo một hợp đồng cộng tác rõ ràng. Sau bài học, bạn có thể:

- Nhận diện vai trò Subject/Publisher, Observer/Subscriber và hợp đồng thông báo.
- Thiết kế API đăng ký, hủy đăng ký và phân phối thông báo.
- Phân biệt push notification với pull notification.
- Quản lý vòng đời subscription để tránh rò rỉ bộ nhớ và thông báo ngoài phạm vi.
- Chọn chính sách thứ tự, lỗi, đồng bộ và bất đồng bộ phù hợp.
- Phân biệt Observer trực tiếp với Publish-Subscribe qua broker.
- Kiểm thử việc đăng ký, hủy đăng ký và phân phối thông báo tại ranh giới.

## 1. Bài toán: một thay đổi cần thông báo cho nhiều bên

Giả sử khi đơn hàng được thanh toán, hệ thống cần cập nhật giao diện, ghi audit và gửi thông báo cho khách hàng. Một cách triển khai trực tiếp là:

```typescript
class CheckoutService {
  constructor(
    private readonly orderRepository: OrderRepository,
    private readonly dashboard: Dashboard,
    private readonly audit: AuditLog,
    private readonly email: EmailSender,
  ) {}

  async pay(order: Order): Promise<void> {
    await this.orderRepository.markPaid(order.id);
    this.dashboard.refreshOrder(order.id);
    this.audit.recordPayment(order.id);
    await this.email.sendPaymentReceipt(order);
  }
}
```

`CheckoutService` biết mọi consumer và cách gọi từng consumer. Khi thêm một consumer như phân tích doanh thu hoặc đồng bộ CRM, service phải thay đổi. Nó cũng phải quyết định thứ tự, xử lý lỗi và biết vòng đời của từng dịch vụ.

Observer thay danh sách lời gọi được mã hóa cứng bằng một hợp đồng thông báo. Các bên quan tâm tự đăng ký; publisher phát thông báo đến danh sách observer hiện tại.

## 2. Các vai trò trong Observer

Mẫu Observer thường có các vai trò:

| Vai trò | Trách nhiệm | Ví dụ trong nghiệp vụ đơn hàng |
|---|---|---|
| Subject/Publisher | Quản lý danh sách đăng ký và phát thông báo khi có thay đổi. | `OrderPaidPublisher` |
| Observer/Subscriber | Đăng ký quan tâm và xử lý thông báo nhận được. | `ReceiptNotifier`, `SalesDashboard` |
| Event/Notification | Dữ liệu mô tả thay đổi hoặc sự kiện được thông báo. | `OrderPaid` |
| Subscription | Biểu diễn một lần đăng ký và cung cấp cách hủy đăng ký. | `unsubscribe()` hoặc `dispose()` |

Luồng tổng quát:

```mermaid
flowchart TD
    P[Publisher / Subject]
    E[Event / Notification]
    S1[Observer A]
    S2[Observer B]
    S3[Observer C]
    S1 -->|subscribe| P
    S2 -->|subscribe| P
    S3 -->|subscribe| P
    P -->|notify| E
    E --> S1
    E --> S2
    E --> S3
```

Publisher cần biết hợp đồng observer và quản lý subscription. Nó không cần biết chi tiết triển khai của từng observer. Observer chỉ nhận dữ liệu được công bố và xử lý theo trách nhiệm của mình.

## 3. Hợp đồng Observer tối thiểu

Một hợp đồng đơn giản có thể gồm phương thức đăng ký và hủy đăng ký:

```typescript
type Unsubscribe = () => void;

interface Observer<T> {
  update(notification: T): void;
}

interface Subject<T> {
  subscribe(observer: Observer<T>): Unsubscribe;
}
```

`subscribe()` trả về một hàm hủy đăng ký. Cách này giúp bên đăng ký quản lý vòng đời mà không cần gọi trực tiếp một phương thức nội bộ trên publisher.

Ví dụ publisher:

```typescript
class InMemorySubject<T> implements Subject<T> {
  private readonly observers = new Set<Observer<T>>();

  subscribe(observer: Observer<T>): Unsubscribe {
    this.observers.add(observer);
    return () => {
      this.observers.delete(observer);
    };
  }

  publish(notification: T): void {
    for (const observer of [...this.observers]) {
      observer.update(notification);
    }
  }
}
```

Publisher lưu observer trong `Set` để tránh đăng ký trùng cùng một object. Khi phân phối, nó duyệt một snapshot của tập đăng ký. Điều này giúp thay đổi danh sách đăng ký trong lúc callback đang chạy không làm thay đổi tập phần tử của vòng lặp hiện tại một cách bất ngờ.

Một observer có thể là object có phương thức `update()` hoặc một callback function. Chọn hình thức nào tùy độ phức tạp của hợp đồng và nhu cầu quản lý subscription.

## 4. Ví dụ hoàn chỉnh: thông báo khi đơn hàng được thanh toán

### 4.1. Định nghĩa event bất biến

Thông báo nên mô tả sự kiện đã xảy ra và chỉ mang dữ liệu consumer cần:

```typescript
type OrderPaid = Readonly<{
  orderId: string;
  customerId: string;
  paidAmount: number;
  currency: string;
  occurredAt: string;
}>;
```

Không nên gửi nguyên aggregate `Order` mutable nếu consumer chỉ cần vài giá trị. Gửi snapshot bất biến giúp observer không vô tình sửa trạng thái đơn hàng và không phụ thuộc vào toàn bộ cấu trúc nội bộ của aggregate.

### 4.2. Định nghĩa publisher

```typescript
type OrderPaidHandler = (event: OrderPaid) => void;

class OrderPaidPublisher {
  private readonly handlers = new Set<OrderPaidHandler>();

  subscribe(handler: OrderPaidHandler): Unsubscribe {
    this.handlers.add(handler);
    let active = true;

    return () => {
      if (!active) return;
      active = false;
      this.handlers.delete(handler);
    };
  }

  publish(event: OrderPaid): void {
    for (const handler of [...this.handlers]) {
      handler(event);
    }
  }
}
```

Hàm hủy đăng ký có thể gọi nhiều lần mà không gây tác dụng phụ. Cách làm này hữu ích khi nhiều nhánh cleanup cùng có thể được kích hoạt.

### 4.3. Đăng ký observer

```typescript
const publisher = new OrderPaidPublisher();

const unsubscribeReceipt = publisher.subscribe((event) => {
  receiptNotifier.sendReceipt(event.orderId, event.customerId);
});

const unsubscribeDashboard = publisher.subscribe((event) => {
  dashboard.incrementPaidOrders(event.paidAmount, event.currency);
});
```

Khi đơn hàng được thanh toán:

```typescript
publisher.publish({
  orderId: "ORD-2048",
  customerId: "CUS-100",
  paidAmount: 1250000,
  currency: "VND",
  occurredAt: new Date().toISOString(),
});
```

Publisher không biết observer là dịch vụ email hay dashboard. Nó chỉ phát một event theo hợp đồng `OrderPaid`.

### 4.4. Hủy đăng ký khi không còn cần nhận

Khi một màn hình bị đóng hoặc một module kết thúc vòng đời, cần hủy subscription:

```typescript
function disposeCheckoutScreen(): void {
  unsubscribeReceipt();
  unsubscribeDashboard();
}
```

Trong ví dụ thực tế, subscription của màn hình thường gắn với lifecycle component; subscription của dịch vụ chạy suốt ứng dụng có thể được quản lý bởi composition root hoặc lifecycle manager.

## 5. Push và Pull notification

Observer có thể nhận dữ liệu theo hai cách.

### 5.1. Push model

Publisher gửi dữ liệu cần thiết trực tiếp trong thông báo:

```typescript
observer.update({
  orderId: "ORD-2048",
  status: "PAID",
  paidAmount: 1250000,
});
```

Ưu điểm:

- Observer nhận đủ dữ liệu để xử lý mà không cần gọi ngược publisher.
- Dễ kiểm thử vì input của observer tường minh.
- Có thể dùng event snapshot bất biến để tránh chia sẻ trạng thái.

Điểm cần cân nhắc:

- Nếu publisher gửi quá nhiều field, observer bị ràng buộc vào schema rộng.
- Nếu mỗi observer cần dữ liệu rất khác nhau, event có thể phình to hoặc chứa thông tin không cần thiết.
- Dữ liệu event cần được version và quản lý tương thích nếu có nhiều consumer.

### 5.2. Pull model

Publisher chỉ thông báo rằng có thay đổi; observer tự truy vấn dữ liệu cần thiết:

```typescript
interface OrderChanged {
  orderId: string;
}

class OrderDetailsObserver {
  constructor(private readonly orders: OrderQuery) {}

  async update(event: OrderChanged): Promise<void> {
    const order = await this.orders.getById(event.orderId);
    this.refreshView(order);
  }
}
```

Ưu điểm:

- Event nhỏ, ít phụ thuộc vào cấu trúc dữ liệu chi tiết.
- Observer tự chọn phần dữ liệu cần đọc.
- Publisher không cần biết nhu cầu dữ liệu của từng observer.

Điểm cần cân nhắc:

- Observer tạo thêm lời gọi đến nguồn dữ liệu.
- Dữ liệu được đọc có thể đã thay đổi so với thời điểm event phát ra.
- Observer có thêm dependency vào query service hoặc repository.

### 5.3. Chọn push hay pull

| Tiêu chí | Push | Pull |
|---|---|---|
| Dữ liệu | Publisher gửi snapshot/giá trị trong event | Publisher gửi tín hiệu hoặc định danh |
| Coupling | Consumer phụ thuộc vào schema event | Consumer phụ thuộc vào API truy vấn |
| Tính nhất quán theo thời điểm | Có thể giữ dữ liệu tại thời điểm phát | Có thể nhận trạng thái mới hơn thời điểm phát |
| Chi phí xử lý | Ít truy vấn bổ sung | Có thể phát sinh truy vấn cho từng observer |
| Phù hợp | Consumer cần cùng một dữ liệu sự kiện | Consumer cần các góc nhìn khác nhau hoặc dữ liệu mới nhất |

Không có lựa chọn luôn tốt hơn. Hãy quyết định dựa trên ngữ nghĩa sự kiện, lượng dữ liệu, độ trễ và yêu cầu nhất quán.

## 6. Quản lý vòng đời đăng ký

Quản lý subscription là phần quan trọng của Observer. Nếu observer đã kết thúc vòng đời nhưng vẫn được publisher giữ tham chiếu, publisher có thể tiếp tục gọi nó và giữ bộ nhớ không cần thiết.

### 6.1. Rò rỉ bộ nhớ do quên unsubscribe

Ví dụ, một component giao diện đăng ký nhận cập nhật:

```typescript
class OrderPanel {
  private readonly unsubscribe: Unsubscribe;

  constructor(publisher: OrderPaidPublisher) {
    this.unsubscribe = publisher.subscribe((event) => {
      this.showPaidStatus(event.orderId);
    });
  }

  dispose(): void {
    this.unsubscribe();
  }
}
```

Nếu `dispose()` không gọi hàm unsubscribe, publisher tiếp tục giữ callback. Callback có thể giữ gián tiếp tham chiếu đến panel, dữ liệu hoặc tài nguyên đã hết vòng đời.

### 6.2. Gắn subscription với lifecycle

Một quy tắc thực hành hữu ích:

- Khi tạo component hoặc bắt đầu use case, đăng ký observer.
- Khi component bị hủy, request scope kết thúc hoặc module bị unload, hủy đăng ký.
- Với subscription sống suốt ứng dụng, composition root/lifecycle manager chịu trách nhiệm giải phóng khi ứng dụng dừng.
- Nếu một observer cần đăng ký lại, bảo đảm không tạo nhiều subscription trùng ngoài ý muốn.

Có thể gom nhiều hàm cleanup vào một đối tượng quản lý:

```typescript
class SubscriptionGroup {
  private readonly cleanups: Unsubscribe[] = [];

  add(unsubscribe: Unsubscribe): void {
    this.cleanups.push(unsubscribe);
  }

  dispose(): void {
    for (const cleanup of this.cleanups.splice(0).reverse()) {
      cleanup();
    }
  }
}
```

Nhóm subscription giúp một thành phần giải phóng tất cả đăng ký của nó tại một điểm rõ ràng. Gọi `dispose()` nhiều lần không còn cleanup nào để chạy.

### 6.3. Đăng ký trùng và hủy đăng ký

Hãy quy định rõ:

- cùng một observer đăng ký hai lần được coi là một hay hai subscription;
- unsubscribe một lần có hủy tất cả hay chỉ một đăng ký;
- gọi unsubscribe nhiều lần có an toàn không;
- nếu publish đang diễn ra khi unsubscribe, observer có thể còn nhận event hiện tại không;
- đăng ký mới trong lúc publish có nhận event đang phát hay chỉ event tiếp theo.

Ví dụ publisher dùng `Set` thường coi cùng một callback là một đăng ký. Nếu cần nhiều subscription độc lập cho cùng callback, hãy tạo subscription ID riêng thay vì dựa trên identity của function.

## 7. Thứ tự phân phối và thay đổi danh sách observer

Nếu thứ tự xử lý có ý nghĩa nghiệp vụ, publisher phải công bố quy tắc rõ ràng. `Set` trong JavaScript duy trì thứ tự chèn, nhưng không nên dựa vào chi tiết đó như một hợp đồng nghiệp vụ nếu thứ tự cần được bảo đảm lâu dài.

Các lựa chọn phổ biến:

- **Theo thứ tự đăng ký:** đơn giản, phù hợp khi thứ tự không quan trọng hoặc đã được kiểm soát.
- **Theo priority:** mỗi subscription có độ ưu tiên rõ ràng; publisher sắp xếp trước khi phát.
- **Không bảo đảm thứ tự:** phù hợp khi observer độc lập và thứ tự xử lý không liên quan.
- **Theo chuỗi tuần tự bất đồng bộ:** chỉ observer sau chạy khi observer trước hoàn tất.
- **Song song:** các observer độc lập chạy đồng thời, nhưng kết quả và thời điểm hoàn tất không theo thứ tự cố định.

Snapshot danh sách observer trước khi duyệt giúp định nghĩa rõ hành vi khi đăng ký/hủy đăng ký ngay trong callback:

```typescript
publish(event: OrderPaid): void {
  const currentObservers = [...this.observers];
  for (const observer of currentObservers) {
    observer.update(event);
  }
}
```

Với cách này, observer được thêm trong lúc publish sẽ nhận thông báo ở lần publish sau. Observer bị xóa trong lúc vòng lặp đang chạy vẫn có thể nằm trong snapshot hiện tại. Nếu muốn unsubscribe có hiệu lực ngay cả với snapshot, cần kiểm tra trạng thái active của từng subscription trước khi gọi.

## 8. Xử lý lỗi của observer

Một observer có thể ném exception, timeout hoặc gặp lỗi khi xử lý thông báo. Nếu publisher không xác định chính sách lỗi, một observer có thể ngăn các observer khác nhận thông báo.

### 8.1. Lỗi đồng bộ

Với vòng lặp gọi trực tiếp, nếu observer đầu tiên ném lỗi và publisher không bắt lỗi, vòng lặp dừng. Các observer phía sau không được gọi.

Một chính sách cô lập lỗi có thể là:

```typescript
publish(event: OrderPaid): void {
  for (const observer of [...this.observers]) {
    try {
      observer.update(event);
    } catch (error) {
      this.errorHandler.report(error, observer, event);
    }
  }
}
```

Chính sách này cho phép các observer khác tiếp tục. Tuy nhiên, nó cũng có nghĩa publisher không truyền lỗi xử lý của observer về caller. Điều đó phải được tài liệu hóa và có nơi ghi nhận lỗi.

### 8.2. Lỗi bất đồng bộ

Nếu observer trả về Promise, hợp đồng cần nói rõ publisher chờ kết quả hay chỉ khởi chạy xử lý:

```typescript
type AsyncObserver<T> = (event: T) => Promise<void>;

class AsyncPublisher<T> {
  private readonly observers = new Set<AsyncObserver<T>>();

  subscribe(observer: AsyncObserver<T>): Unsubscribe {
    this.observers.add(observer);
    return () => this.observers.delete(observer);
  }

  async publishSequential(event: T): Promise<void> {
    for (const observer of [...this.observers]) {
      await observer(event);
    }
  }

  async publishParallel(event: T): Promise<void> {
    await Promise.all([...this.observers].map((observer) => observer(event)));
  }
}
```

`publishSequential()` giữ thứ tự hoàn tất nhưng observer chậm sẽ làm chậm observer phía sau. `publishParallel()` chạy đồng thời nhưng `Promise.all()` sẽ reject khi một promise reject; các công việc khác có thể vẫn đang chạy. Nếu cần cô lập lỗi từng observer, có thể dùng `Promise.allSettled()` và tổng hợp kết quả.

### 8.3. Chọn chính sách theo ngữ nghĩa

| Chính sách | Hành vi | Khi phù hợp |
|---|---|---|
| Fail-fast | Dừng khi observer đầu tiên lỗi | Mọi observer đều bắt buộc và lỗi cần trả về caller |
| Continue-on-error | Ghi nhận lỗi rồi tiếp tục observer khác | Observer độc lập, một consumer lỗi không nên chặn consumer còn lại |
| Sequential async | Chờ từng observer theo thứ tự | Có phụ thuộc thứ tự hoặc giới hạn tài nguyên |
| Parallel async | Chạy đồng thời và tổng hợp kết quả | Observer độc lập, ưu tiên độ trễ thấp |
| Durable queue | Lưu thông báo để retry sau | Cần độ tin cậy, xử lý qua process hoặc chấp nhận eventual consistency |

Không nên âm thầm bỏ lỗi. Nếu thông báo có ý nghĩa quan trọng như thanh toán, hóa đơn hoặc tuân thủ, cần xác định retry, dead-letter, idempotency và cách quan sát trạng thái xử lý.

## 9. Observer đồng bộ và bất đồng bộ

Observer trong cùng process thường được gọi đồng bộ hoặc thông qua event emitter nội bộ. Cách này đơn giản nhưng publisher và observer vẫn gắn với cùng tiến trình, vòng đời và cơ chế lỗi.

Với thông báo bất đồng bộ, cần xác định:

- publisher có chờ observer hoàn thành không;
- event được lưu bền vững trước khi báo thành công không;
- retry có thể tạo xử lý trùng không;
- thứ tự event của cùng aggregate có được bảo toàn không;
- consumer có thể xử lý lại event cũ không;
- schema event thay đổi theo version thế nào.

Nếu yêu cầu thông báo phải tồn tại qua sự cố process, một danh sách observer trong bộ nhớ không đủ. Có thể cần message broker, transactional outbox hoặc durable queue. Observer pattern trong bộ nhớ không tự cung cấp bảo đảm giao nhận bền vững.

## 10. Phân biệt Observer với Publish-Subscribe

Hai mô hình đều cho phép một bên phát thông báo và nhiều bên nhận, nhưng mức độ liên kết khác nhau.

| Tiêu chí | Observer | Publish-Subscribe |
|---|---|---|
| Quan hệ | Subject thường giữ tham chiếu trực tiếp đến observer hoặc callback | Publisher gửi đến channel/topic; broker hoặc event bus định tuyến đến subscriber |
| Phạm vi | Thường trong cùng process và object graph | Có thể trong cùng process hoặc qua mạng/nhiều service |
| Đăng ký | Gọi `subscribe()` trên subject | Đăng ký với broker/topic hoặc subscription manager |
| Vòng đời | Thường gắn với object hoặc component | Có thể bền vững, theo consumer group hoặc theo cấu hình broker |
| Giao nhận | Thường trực tiếp, theo lời gọi | Có thể queue, retry, lưu bền vững và phân phối lại tùy nền tảng |
| Coupling | Publisher không biết nghiệp vụ cụ thể nhưng vẫn quản lý observer trực tiếp | Publisher có thể không biết subscriber tồn tại; broker quản lý định tuyến |

Observer thường phù hợp cho cập nhật nội bộ trong một ứng dụng. Publish-Subscribe hữu ích khi cần tách producer và consumer qua channel, process hoặc dịch vụ độc lập.

Không phải mọi event bus đều bảo đảm durable delivery. Cần đọc semantics thực tế của thư viện hoặc broker: lưu trữ, retry, thứ tự, duplicate, retention và consumer acknowledgement.

## 11. Quản lý hợp đồng event và phụ thuộc dữ liệu

Observer giúp giảm phụ thuộc vào consumer cụ thể, nhưng publisher và observer vẫn cùng phụ thuộc vào hợp đồng notification. Nếu event chứa toàn bộ object nội bộ, consumer sẽ bị ràng buộc với cấu trúc của publisher.

Ưu tiên event mô tả sự kiện nghiệp vụ và chứa dữ liệu tối thiểu cần thiết:

```typescript
type OrderPaid = Readonly<{
  eventId: string;
  orderId: string;
  paidAmount: number;
  currency: string;
  occurredAt: string;
  version: 1;
}>;
```

Hợp đồng nên làm rõ:

- tên và ý nghĩa sự kiện;
- định danh duy nhất để phát hiện xử lý trùng;
- thời điểm sự kiện xảy ra;
- dữ liệu snapshot tại thời điểm phát;
- version schema và quy tắc tương thích;
- field nào bắt buộc, field nào có thể vắng mặt;
- consumer có thể dựa vào những bảo đảm nào.

Nếu consumer cần dữ liệu mới nhất, event có thể chỉ mang định danh và consumer truy vấn API phù hợp. Nếu consumer cần biết trạng thái chính xác tại thời điểm sự kiện xảy ra, nên gửi snapshot đủ ngữ nghĩa.

## 12. Dependency Injection và quản lý đăng ký

Observer thường cần các dependency riêng để xử lý notification, chẳng hạn repository, logger hoặc API client. Hãy inject chúng qua constructor thay vì để observer tự tạo dịch vụ cụ thể:

```typescript
class ReceiptObserver {
  constructor(
    private readonly receipts: ReceiptSender,
    private readonly logger: Logger,
  ) {}

  update(event: OrderPaid): void {
    void this.receipts.send(event).catch((error) => {
      this.logger.error("Unable to send receipt", { orderId: event.orderId, error });
    });
  }
}
```

Composition root tạo publisher, observer và đăng ký chúng:

```typescript
const publisher = new OrderPaidPublisher();
const receiptObserver = new ReceiptObserver(receiptSender, logger);
const unsubscribeReceipt = publisher.subscribe((event) => receiptObserver.update(event));
```

Với observer sống suốt ứng dụng, composition root giữ và gọi hàm unsubscribe khi ứng dụng dừng. Với observer theo request hoặc component, scope sở hữu đăng ký và hủy khi scope kết thúc.

Không nên để publisher trở thành service locator. Publisher chỉ quản lý việc phát thông báo và subscription; việc tạo observer và cung cấp dependency thuộc composition root hoặc lifecycle manager.

## 13. Quy trình thiết kế Observer

### Bước 1: Xác định sự kiện hoặc thay đổi cần thông báo

Chọn một sự kiện có ý nghĩa, ví dụ `OrderPaid`, `InventoryChanged` hoặc `DocumentPublished`. Tránh tạo notification chung chung như `SomethingChanged` nếu consumer cần hiểu ngữ nghĩa.

### Bước 2: Xác định publisher và observer

Publisher là thành phần có thẩm quyền phát sự kiện hoặc sở hữu nguồn thay đổi. Observer là các thành phần có nhu cầu phản ứng. Tránh để một consumer không liên quan có quyền phát lại event thay cho owner nếu điều đó làm mờ trách nhiệm.

### Bước 3: Thiết kế hợp đồng notification

Chọn push hay pull, định nghĩa kiểu dữ liệu, thời điểm phát, version và bảo đảm. Ưu tiên dữ liệu bất biến, không để lộ entity nội bộ.

### Bước 4: Thiết kế API subscription

Quy định cách đăng ký, unsubscribe, đăng ký trùng và hành vi khi subscription thay đổi trong lúc notify. Trả về handle cleanup để bên đăng ký quản lý vòng đời.

### Bước 5: Chọn semantics phân phối

Xác định thứ tự, đồng bộ/bất đồng bộ, chạy tuần tự/song song và chính sách lỗi. Nếu cần lưu bền vững, chọn cơ chế queue/broker thay vì dựa vào danh sách observer trong bộ nhớ.

### Bước 6: Lắp ghép và quản lý lifecycle

Dùng DI cung cấp dependency cho observer. Composition root hoặc lifecycle manager chịu trách nhiệm đăng ký và hủy đăng ký đúng scope.

### Bước 7: Kiểm thử hợp đồng và tình huống biên

Kiểm tra subscriber nhận đúng event, unsubscribe có hiệu lực, lỗi không làm mất thông báo của observer khác theo chính sách, và thay đổi schema không phá consumer ngoài ý muốn.

## 14. Kiểm thử Observer

Các kiểm thử quan trọng:

| Kiểm thử | Điều cần xác nhận |
|---|---|
| Đăng ký | Observer đã đăng ký nhận notification phù hợp. |
| Nhiều observer | Mọi observer trong tập đăng ký nhận đúng một lần theo semantics đã chọn. |
| Hủy đăng ký | Observer không nhận các notification tiếp theo sau khi unsubscribe có hiệu lực. |
| Hủy nhiều lần | Gọi unsubscribe lặp lại không gây lỗi hoặc xóa nhầm subscription khác. |
| Đăng ký trong lúc notify | Observer mới nhận hoặc không nhận event hiện tại theo quy tắc đã công bố. |
| Hủy trong lúc notify | Hành vi của snapshot hiện tại và lần phát tiếp theo được xác định. |
| Observer lỗi | Các observer còn lại được xử lý theo chính sách lỗi. |
| Bất đồng bộ | Publisher chờ, chạy song song hoặc ghi nhận lỗi đúng semantics. |
| Lifecycle | Component kết thúc không còn bị publisher giữ subscription. |
| Contract/version | Consumer tương thích với schema event đã công bố. |

Ví dụ test đăng ký và hủy đăng ký:

```typescript
it("stops notifying an observer after unsubscribe", () => {
  const publisher = new OrderPaidPublisher();
  const received: OrderPaid[] = [];
  const unsubscribe = publisher.subscribe((event) => received.push(event));

  publisher.publish(firstEvent);
  unsubscribe();
  publisher.publish(secondEvent);

  expect(received).toEqual([firstEvent]);
});
```

Test nên kiểm tra hành vi quan sát được qua hợp đồng. Không cần khóa chặt cấu trúc collection nội bộ của publisher nếu cấu trúc đó không phải API công khai.

## 15. Những lỗi thường gặp

- **Quên hủy đăng ký:** publisher giữ callback hoặc observer sau khi component đã kết thúc vòng đời, gây rò bộ nhớ và cập nhật ngoài phạm vi.
- **Gửi toàn bộ aggregate mutable:** observer phụ thuộc vào cấu trúc nội bộ và có thể sửa trạng thái publisher.
- **Không quy định thứ tự:** consumer dựa vào thứ tự ngầm nhưng publisher thay collection hoặc cách dispatch.
- **Không cô lập lỗi:** một observer lỗi làm các observer còn lại không nhận thông báo.
- **Bỏ qua Promise:** publisher gọi observer bất đồng bộ nhưng không chờ hoặc không bắt lỗi rejection.
- **Chạy song song khi có phụ thuộc:** observer sau cần kết quả observer trước nhưng publisher dùng dispatch song song.
- **Đăng ký trùng:** cùng một callback được thêm nhiều lần và xử lý một event nhiều lần ngoài ý muốn.
- **Dùng Observer cho giao nhận bền vững:** process dừng làm mất notification chưa xử lý vì danh sách chỉ ở bộ nhớ.
- **Nhầm Observer với Pub-Sub:** broker/topic có thể tách process và định tuyến; subject trực tiếp thường giữ observer trong cùng object graph.
- **Để publisher tạo consumer cụ thể:** publisher lại biết cách khởi tạo từng observer, làm mất lợi ích tách rời.
- **Không xác định semantics event:** consumer hiểu sai thời điểm xảy ra hoặc trạng thái được phản ánh trong notification.

## 16. Checklist tự đánh giá

- [ ] Publisher có trách nhiệm phát notification rõ ràng không?
- [ ] Observer chỉ phụ thuộc vào hợp đồng notification cần thiết không?
- [ ] Event có ngữ nghĩa cụ thể và dữ liệu tối thiểu không?
- [ ] Dữ liệu gửi đi có bất biến hoặc là snapshot an toàn không?
- [ ] API subscribe trả về handle để unsubscribe không?
- [ ] Vòng đời subscription gắn với component/request/application scope phù hợp không?
- [ ] Quy tắc đăng ký trùng và thay đổi subscription trong lúc notify đã rõ chưa?
- [ ] Thứ tự, sync/async và chính sách lỗi đã được công bố chưa?
- [ ] Có cần broker hoặc durable queue thay cho Observer trong bộ nhớ không?
- [ ] Observer nhận dependency qua DI và được lắp ghép tại composition root không?
- [ ] Unit/contract/integration test bao phủ đăng ký, hủy đăng ký, lỗi và lifecycle chưa?

Observer giúp publisher thông báo cho các thành phần quan tâm mà không cần gọi trực tiếp từng consumer. Lợi ích này chỉ bền vững khi hợp đồng notification rõ, subscription có vòng đời được quản lý và semantics phân phối được xác định. Hãy chọn Observer cho cộng tác trực tiếp phù hợp trong ứng dụng; khi cần giao nhận bền vững hoặc tách các dịch vụ qua mạng, hãy cân nhắc Publish-Subscribe và broker với các bảo đảm được thiết kế riêng.
