# Đánh giá việc chuyển sang bất đồng bộ có làm hợp đồng phức tạp hơn

## Mục tiêu bài học

Chuyển một thao tác từ đồng bộ sang bất đồng bộ thường được xem là cách cải thiện khả năng đáp ứng, tránh chặn luồng xử lý hoặc tách công việc khỏi request hiện tại. Tuy nhiên, thay đổi này cũng làm thay đổi hợp đồng cộng tác: bên gọi phải hiểu khi nào công việc hoàn tất, lỗi được truyền ra sao, có thể hủy hay hết hạn không, thứ tự xử lý được bảo đảm thế nào và ai chịu trách nhiệm cho công việc còn chạy.

Trong thiết kế liên kết lỏng (Loose Coupling), bất đồng bộ có thể giảm phụ thuộc vào thời gian phản hồi của một thành phần, nhưng cũng có thể tạo thêm phụ thuộc về lịch thực thi và vòng đời. Bài học giúp đánh giá tổng thể hợp đồng trước khi chuyển đổi.

Sau bài học, bạn có thể:

- Phân biệt thay đổi cách thực thi với thay đổi ngữ nghĩa của hợp đồng.
- Nhận diện các thông tin mới mà API bất đồng bộ cần công bố.
- Đánh giá tác động đến lỗi, timeout, cancellation, thứ tự, concurrency và retry.
- Phân biệt chờ hoàn tất, fire-and-forget và đưa công việc vào hàng đợi.
- Xác định khi nào bất đồng bộ làm giảm coupling và khi nào chỉ chuyển coupling sang thời gian.
- Lập kế hoạch chuyển đổi, tương thích ngược và kiểm thử hợp đồng.

## 1. Đồng bộ và bất đồng bộ khác nhau ở đâu?

Với thao tác đồng bộ, lời gọi thường trả kết quả trước khi caller tiếp tục. Caller có thể giả định rằng khi phương thức trả về bình thường, công việc đã hoàn tất theo hợp đồng.

```typescript
interface CustomerRepository {
  findById(id: string): Customer | undefined;
}

function showCustomer(repository: CustomerRepository, id: string): void {
  const customer = repository.findById(id);
  renderCustomer(customer);
}
```

Với thao tác bất đồng bộ, phương thức trả quyền điều khiển trước khi công việc hoàn tất. Caller nhận một handle để theo dõi kết quả, ví dụ `Promise`:

```typescript
interface CustomerRepository {
  findById(id: string): Promise<Customer | undefined>;
}

async function showCustomer(repository: CustomerRepository, id: string): Promise<void> {
  const customer = await repository.findById(id);
  renderCustomer(customer);
}
```

Caller cần `await` hoặc xử lý Promise theo một cách có chủ đích. Kết quả không còn sẵn ngay tại thời điểm gọi. Điều này tác động đến mọi lớp trung gian truyền kết quả, lỗi và vòng đời công việc.

### 1.1. Bất đồng bộ không đồng nghĩa với chạy song song

Một hàm trả Promise không nhất thiết đang chạy song song trên một thread khác. Trong JavaScript, `async`/`await` thường phối hợp với event loop; một thao tác I/O có thể chờ bên ngoài call stack, sau đó tiếp tục bằng microtask. Trong runtime khác, cơ chế có thể là thread pool, coroutine, task scheduler hoặc callback.

Hãy phân biệt:

- **Synchronous:** caller chờ thao tác hoàn tất ngay trong luồng gọi.
- **Asynchronous:** caller có thể tiếp tục trước khi thao tác hoàn tất và nhận kết quả sau.
- **Concurrent:** nhiều công việc có khoảng thời gian thực thi chồng lấn.
- **Parallel:** nhiều công việc thực sự được thực thi đồng thời trên các đơn vị xử lý khác nhau.

Chuyển API sang bất đồng bộ không tự động làm công việc nhanh hơn, không bảo đảm chạy song song và cũng không tự giới hạn số tác vụ đang chạy.

## 2. Hợp đồng thay đổi như thế nào khi chuyển sang async?

Xét một dịch vụ gửi biên nhận:

```typescript
interface ReceiptSender {
  send(receipt: Receipt): void;
}
```

Caller gọi `send()` và tiếp tục. Nếu implementation mới gửi qua mạng, nó có thể cần thời gian và có khả năng thất bại sau khi caller đã tiếp tục. Chuyển thành:

```typescript
interface ReceiptSender {
  send(receipt: Receipt): Promise<void>;
}
```

Đây không chỉ là thay đổi kiểu trả về. Nó thay đổi ý nghĩa của lời gọi và trách nhiệm của caller.

| Khía cạnh | Hợp đồng đồng bộ | Hợp đồng bất đồng bộ |
|---|---|---|
| Hoàn tất | Thường hoàn tất trước khi trả về | Hoàn tất sau; caller theo dõi Promise/task/handle |
| Kết quả | Giá trị trực tiếp hoặc exception | Promise/result handle, có thể fulfilled hoặc rejected |
| Lỗi | Thường ném trong lời gọi | Có thể reject sau thời điểm gọi |
| Thứ tự | Theo thứ tự lời gọi nếu không có cơ chế khác | Phải xác định thứ tự bắt đầu, hoàn tất và commit |
| Hủy | Thường không áp dụng hoặc dừng ngay trong lời gọi | Cần hợp đồng cancellation hoặc deadline nếu hỗ trợ |
| Vòng đời | Gắn với stack gọi | Công việc có thể tiếp tục sau khi caller đã rời hàm |
| Tài nguyên | Thời gian giữ tài nguyên thường thấy trong lời gọi | Có thể giữ socket, lock, transaction hoặc context trong lúc chờ |
| Retry | Caller thường quyết định sau khi nhận lỗi | Cần phân biệt lỗi trước/sau khi tác vụ đã có hiệu lực |

Một hợp đồng async tốt cần trả lời những câu hỏi này bằng semantics rõ ràng, không chỉ bằng từ khóa `async`.

## 3. Tác động lan truyền qua các caller

Khi một dependency đổi từ sync sang async, các caller thường phải thay đổi theo. Nếu `OrderService` gọi `ReceiptSender`, rồi controller gọi `OrderService`, chuỗi async có thể lan lên nhiều tầng.

Trước:

```typescript
class OrderService {
  constructor(private readonly receipts: ReceiptSender) {}

  complete(order: Order): OrderSummary {
    this.receipts.send(order.receipt());
    return order.summary();
  }
}

function completeOrder(service: OrderService, order: Order): OrderSummary {
  return service.complete(order);
}
```

Sau khi sender cần trả Promise:

```typescript
interface ReceiptSender {
  send(receipt: Receipt): Promise<void>;
}

class OrderService {
  constructor(private readonly receipts: ReceiptSender) {}

  async complete(order: Order): Promise<OrderSummary> {
    await this.receipts.send(order.receipt());
    return order.summary();
  }
}

async function completeOrder(
  service: OrderService,
  order: Order,
): Promise<OrderSummary> {
  return service.complete(order);
}
```

Thay đổi đã lan từ sender sang service và caller. Các tầng phía trên có thể phải đổi kiểu trả về, thêm `await`, xử lý rejection và cập nhật test. Nếu API công khai được nhiều module sử dụng, việc chuyển đổi có thể là thay đổi phá vỡ tương thích.

### 3.1. Async contagion và ranh giới bất đồng bộ

Trong một call chain, một thao tác async thường khiến các hàm cần chờ kết quả cũng phải trở thành async. Hiện tượng lan truyền này đôi khi được gọi là *async contagion*.

Không phải mọi tầng đều phải chuyển sang async. Có thể đặt ranh giới ở application service, queue adapter hoặc background worker nếu nghiệp vụ cho phép. Tuy nhiên, ranh giới đó phải làm rõ ai nhận kết quả và ai chịu trách nhiệm theo dõi lỗi.

Ví dụ, controller có thể trả `202 Accepted` và job ID thay vì chờ toàn bộ công việc gửi email. Khi đó hợp đồng API không còn là “đã gửi xong”, mà là “đã tiếp nhận yêu cầu để xử lý”. Đây là một thay đổi ngữ nghĩa cần được thể hiện rõ.

## 4. Hợp đồng async phải định nghĩa thời điểm hoàn tất

Một câu hỏi quan trọng là Promise fulfilled có nghĩa gì?

Với `ReceiptSender.send()`, có thể có nhiều mốc:

1. Request được đưa vào bộ đệm trong process.
2. Message được ghi vào queue.
3. Provider đã nhận request.
4. Email đã được provider chấp nhận để gửi.
5. Email đã được chuyển tới máy chủ nhận.
6. Người nhận thực sự mở email.

Nếu API trả `Promise<void>`, tên phương thức và tài liệu cần nói rõ nó hoàn tất ở mốc nào. Nếu không, caller có thể hiểu `await send()` là email đã tới hộp thư trong khi implementation chỉ mới enqueue message.

Một kiểu kết quả có ngữ nghĩa rõ hơn:

```typescript
type ReceiptSubmission = Readonly<{
  messageId: string;
  acceptedAt: string;
}>;

interface ReceiptSender {
  submit(receipt: Receipt): Promise<ReceiptSubmission>;
}
```

Hợp đồng có thể nói rõ Promise fulfilled nghĩa là provider hoặc queue đã chấp nhận yêu cầu. Việc giao nhận cuối cùng được theo dõi qua trạng thái khác nếu nghiệp vụ cần.

### 4.1. Phân biệt request-response với enqueue

| Hành vi | Ý nghĩa khi Promise hoàn tất | Caller cần làm gì? |
|---|---|---|
| `load()` | Dữ liệu đã được đọc và trả về | Dùng kết quả hoặc xử lý lỗi |
| `save()` | Dữ liệu đã được ghi theo mức nhất quán được công bố | Quyết định bước nghiệp vụ tiếp theo |
| `enqueue()` | Công việc đã được tiếp nhận vào queue theo bảo đảm được công bố | Theo dõi job nếu cần kết quả cuối |
| `schedule()` | Công việc đã được lập lịch | Xử lý hủy, trạng thái và deadline nếu có |
| `send()` | Có thể là đã gửi, đã được provider nhận hoặc chỉ đã xếp hàng | Tên và tài liệu phải xác định mốc hoàn tất |

Không nên dùng cùng một tên `send()` cho những bảo đảm khác nhau mà không mô tả semantics.

## 5. Lỗi trong hợp đồng bất đồng bộ

Với API đồng bộ, lỗi thường xuất hiện trong lúc lời gọi đang chạy. Với Promise, lỗi có thể được biểu diễn bằng rejection xảy ra sau khi hàm trả Promise.

```typescript
async function loadOrder(id: string): Promise<Order> {
  const response = await fetch(`/api/orders/${id}`);
  if (!response.ok) {
    throw new Error(`Unable to load order: ${response.status}`);
  }
  return response.json() as Promise<Order>;
}
```

Caller phải chờ hoặc gắn handler:

```typescript
try {
  const order = await loadOrder("ORD-2048");
  render(order);
} catch (error) {
  showLoadError(error);
}
```

Nếu caller quên `await` hoặc không xử lý rejection, lỗi có thể trở thành unhandled rejection hoặc bị bỏ qua trong một luồng fire-and-forget.

### 5.1. Đồng bộ và bất đồng bộ có thể cùng ném lỗi

Một hàm khai báo trả Promise vẫn có thể ném lỗi đồng bộ trước khi trả Promise, ví dụ khi xác thực tham số hoặc tạo tài nguyên. Với `async function`, lỗi trong thân hàm thường trở thành Promise rejection; nhưng một hàm thông thường trả Promise có thể throw trước khi tạo Promise.

Hợp đồng nên tránh khiến caller phải xử lý hai cơ chế lỗi bất ngờ. Nếu API trả Promise, hãy ưu tiên quy định lỗi của thao tác qua rejection và tài liệu hóa các lỗi đầu vào nếu chúng được kiểm tra đồng bộ.

### 5.2. Phân loại lỗi

Không phải mọi rejection đều nên được retry:

| Loại lỗi | Ví dụ | Hướng xử lý thường gặp |
|---|---|---|
| Validation/business | Đơn hàng không hợp lệ, thanh toán bị từ chối | Trả lỗi nghiệp vụ; không retry tự động nếu dữ liệu không đổi |
| Transient infrastructure | Mất kết nối tạm thời, rate limit | Có thể retry có giới hạn nếu thao tác an toàn |
| Timeout | Không nhận phản hồi trước deadline | Trạng thái có thể chưa rõ; cần đối soát hoặc idempotency |
| Cancellation | Caller không còn cần kết quả | Dừng công việc nếu có thể và giải phóng tài nguyên |
| Programming/configuration | Thiếu cấu hình, lỗi invariant | Báo lỗi và sửa nguyên nhân; retry thường không giúp |

Timeout không nhất thiết có nghĩa thao tác thất bại. Provider có thể đã thực hiện thao tác nhưng phản hồi bị mất. Với thanh toán hoặc ghi dữ liệu, caller cần cơ chế truy vấn trạng thái hoặc idempotency key để tránh thực hiện trùng.

## 6. Timeout, deadline và cancellation

Khi công việc kéo dài, caller có thể không muốn chờ vô hạn. Hợp đồng async nên xác định có hỗ trợ timeout, deadline hoặc cancellation không.

### 6.1. Timeout

Timeout giới hạn thời gian caller chờ hoặc thời gian một thao tác được phép chạy. Nhưng cần phân biệt:

- **Caller wait timeout:** caller ngừng chờ kết quả sau một khoảng thời gian.
- **Operation timeout:** implementation chủ động dừng hoặc giới hạn thao tác.
- **End-to-end deadline:** toàn bộ use case có một hạn chót được truyền qua các dependency.

Chỉ đặt timeout ở caller không bảo đảm thao tác phía dưới đã dừng. Một request HTTP có thể tiếp tục chạy ở server sau khi client ngắt kết nối.

### 6.2. Cancellation

Ví dụ dùng `AbortSignal`:

```typescript
interface CustomerRepository {
  findById(id: string, signal?: AbortSignal): Promise<Customer | undefined>;
}

class HttpCustomerRepository implements CustomerRepository {
  async findById(
    id: string,
    signal?: AbortSignal,
  ): Promise<Customer | undefined> {
    const response = await fetch(`/api/customers/${id}`, { signal });
    if (response.status === 404) return undefined;
    if (!response.ok) throw new Error("Customer lookup failed");
    return response.json() as Promise<Customer>;
  }
}
```

Caller có thể hủy:

```typescript
const controller = new AbortController();

const pending = repository.findById("CUS-100", controller.signal);
controller.abort();

await pending;
```

Cancellation là một yêu cầu hợp tác. Implementation cần kiểm tra signal hoặc chuyển nó đến API hỗ trợ hủy. Không phải mọi công việc đều có thể dừng an toàn sau khi đã bắt đầu ghi hoặc gửi yêu cầu ra ngoài.

### 6.3. Ai sở hữu cancellation?

Hợp đồng nên làm rõ:

- caller nào có quyền hủy;
- hủy một consumer có ảnh hưởng đến công việc dùng chung hay không;
- khi hủy, Promise reject với dạng lỗi nào;
- thao tác có thể đã có hiệu lực trước khi hủy không;
- cleanup tài nguyên được thực hiện ở đâu;
- có hỗ trợ deadline chung cho toàn use case không.

Nếu nhiều caller cùng chờ một tác vụ dùng chung, một caller hủy không nên tự ý hủy công việc của tất cả caller khác. Có thể cần reference counting, task ownership hoặc tách cancellation của việc chờ khỏi cancellation của tác vụ gốc.

## 7. Thứ tự hoàn tất và temporal coupling

Trong hệ thống đồng bộ, thứ tự lời gọi thường gần với thứ tự hoàn tất. Trong hệ thống async, hai lời gọi theo thứ tự có thể hoàn tất theo thứ tự khác nhau.

```typescript
const first = saveProfile();
const second = savePreferences();

await Promise.all([first, second]);
```

Hai thao tác được khởi chạy trước khi chờ. Nếu `savePreferences()` phụ thuộc vào profile đã lưu, việc chạy song song có thể sai. Cần chờ tuần tự:

```typescript
await saveProfile();
await savePreferences();
```

### 7.1. Các dạng thứ tự cần phân biệt

- Thứ tự lời gọi được bắt đầu.
- Thứ tự tác vụ được đưa vào queue.
- Thứ tự tác vụ bắt đầu thực thi.
- Thứ tự tác vụ hoàn tất.
- Thứ tự thay đổi được commit hoặc nhìn thấy bởi reader.

Một API async không nên để caller suy đoán những bảo đảm này. Nếu thứ tự nghiệp vụ quan trọng, cần thể hiện trong hợp đồng hoặc gom điều phối vào một use case có trách nhiệm.

### 7.2. Promise.all và Promise.allSettled

`Promise.all()` phù hợp khi các công việc độc lập và caller cần tất cả kết quả thành công. Promise tổng hợp reject khi một công việc reject, nhưng những công việc khác đã bắt đầu không tự động bị hủy.

`Promise.allSettled()` chờ tất cả hoàn tất và trả trạng thái từng công việc. Nó hữu ích khi cần tổng hợp kết quả thành công/thất bại riêng lẻ.

Không dùng chạy song song chỉ để làm code ngắn hơn. Trước tiên xác định các tác vụ có độc lập về dữ liệu, tài nguyên và thứ tự hay không.

## 8. Concurrency, backpressure và giới hạn tài nguyên

Khi một thao tác chuyển sang async, caller có thể khởi chạy nhiều tác vụ mà không phải chờ từng tác vụ hoàn tất. Nếu không có giới hạn, hệ thống có thể tạo quá nhiều request, giữ nhiều Promise hoặc làm cạn connection pool.

Ví dụ không giới hạn:

```typescript
await Promise.all(customerIds.map((id) => repository.refresh(id)));
```

Nếu danh sách có hàng trăm nghìn phần tử, tất cả thao tác có thể được khởi chạy cùng lúc. Một API bất đồng bộ cần được đánh giá về năng lực tiếp nhận và giới hạn concurrency.

### 8.1. Backpressure

Backpressure là cơ chế điều tiết tốc độ producer khi consumer hoặc tài nguyên phía sau không thể xử lý nhanh bằng tốc độ tạo công việc. Các cách thường dùng:

- giới hạn số tác vụ đồng thời;
- queue có dung lượng và chính sách khi đầy;
- batching;
- rate limiting;
- stream có cơ chế demand/pull;
- từ chối sớm hoặc trả trạng thái quá tải.

Hợp đồng nên cho biết caller có thể gửi bao nhiêu yêu cầu, khi nào bị throttling và cách xử lý quá tải.

### 8.2. Ví dụ giới hạn concurrency

```typescript
async function mapWithLimit<T, R>(
  items: readonly T[],
  limit: number,
  work: (item: T) => Promise<R>,
): Promise<R[]> {
  const results = new Array<R>(items.length);
  let nextIndex = 0;

  async function worker(): Promise<void> {
    while (true) {
      const index = nextIndex++;
      if (index >= items.length) return;
      results[index] = await work(items[index]);
    }
  }

  const workers = Array.from(
    { length: Math.min(limit, items.length) },
    () => worker(),
  );
  await Promise.all(workers);
  return results;
}
```

Ví dụ giới hạn số worker cùng chạy. Trong ứng dụng thực tế, cần bổ sung xử lý cancellation, lỗi, fairness và giới hạn hợp lệ của `limit`; không nên tự viết scheduler nếu thư viện queue/task phù hợp đã có.

## 9. Retry, idempotency và trạng thái không chắc chắn

Async thường đi cùng mạng hoặc queue, nơi timeout và lỗi tạm thời phổ biến. Retry có thể tăng độ tin cậy, nhưng cũng có thể tạo tác dụng phụ trùng lặp.

Ví dụ caller gửi yêu cầu thanh toán, provider xử lý thành công nhưng phản hồi bị mất. Caller thấy timeout và retry. Nếu request không có idempotency key, hệ thống có thể tạo hai giao dịch.

```typescript
type PaymentCommand = Readonly<{
  orderId: string;
  amount: number;
  currency: string;
  idempotencyKey: string;
}>;

interface PaymentGateway {
  authorize(command: PaymentCommand): Promise<PaymentResult>;
}
```

Idempotency key cho phép provider nhận diện các lần gửi lại cùng một ý định. Hợp đồng cần xác định key được tạo bởi ai, phạm vi duy nhất, thời hạn lưu và cách xử lý khi cùng key nhưng payload khác nhau.

### 9.1. Retry có giới hạn

Một chính sách retry cần định nghĩa:

- loại lỗi có thể retry;
- số lần retry tối đa;
- backoff và jitter;
- deadline tổng thể;
- idempotency hoặc cơ chế chống tác dụng phụ trùng;
- cách quan sát và báo trạng thái cuối.

Không retry lỗi validation hoặc lỗi nghiệp vụ không thể tự hết. Không retry vô hạn vì có thể làm tăng tải khi hệ thống đang quá tải.

### 9.2. Partial failure

Nếu một use case gọi ba dịch vụ async và dịch vụ thứ ba thất bại sau khi hai dịch vụ đầu đã thành công, hệ thống có thể ở trạng thái một phần. `Promise.all()` không tự rollback những side effect đã hoàn tất.

Hợp đồng điều phối cần nêu:

- thao tác nào có thể rollback;
- thao tác nào cần compensation;
- trạng thái trung gian nào được lưu;
- cách retry phần chưa hoàn tất;
- ai theo dõi workflow đến trạng thái cuối.

Với quy trình kéo dài qua nhiều service, có thể cần saga hoặc workflow orchestration thay vì xem toàn bộ chuỗi như một Promise duy nhất.

## 10. Chuyển sang async có thực sự giảm coupling không?

Bất đồng bộ có thể tách caller khỏi thời gian xử lý của callee, nhưng nó không tự giảm mọi loại phụ thuộc.

| Loại phụ thuộc | Có thể giảm khi async? | Rủi ro mới hoặc còn lại |
|---|---|---|
| Phụ thuộc vào thời gian phản hồi | Có, nếu caller không cần chờ kết quả ngay hoặc công việc được queue | Caller phải theo dõi trạng thái hoặc kết quả về sau |
| Phụ thuộc vào implementation cụ thể | Không tự động | Vẫn cần abstraction/DI và hợp đồng ổn định |
| Phụ thuộc dữ liệu/schema | Không tự động | Event hoặc message schema có thể trở thành hợp đồng mới |
| Phụ thuộc thứ tự | Có thể giảm nếu tác vụ độc lập | Có thể tăng temporal coupling nếu thứ tự hoàn tất không được xác định |
| Phụ thuộc vòng đời | Có thể tách request khỏi background job | Cần owner cho job, cancellation, retry và cleanup |
| Phụ thuộc lỗi | Không tự động | Lỗi xảy ra muộn, cần nơi nhận và quan sát rejection |
| Phụ thuộc tài nguyên | Có thể giải phóng caller thread | Có thể tăng concurrency, queue depth và áp lực lên backend |

Hãy đánh giá theo câu hỏi: async có giúp consumer không phải biết chi tiết nào, hay chỉ buộc consumer phải biết thêm trạng thái, callback, queue, token hủy và chính sách retry?

### 10.1. Async không phải giải pháp cho coupling về cấu trúc

Nếu `OrderService` gọi trực tiếp `StripeClient`, đổi thành `Promise<StripeResponse>` không làm giảm source dependency. Service vẫn biết SDK cụ thể và kiểu response của provider.

Một hợp đồng tốt hơn có thể là:

```typescript
interface PaymentGateway {
  authorize(command: PaymentCommand): Promise<PaymentResult>;
}
```

Abstraction xử lý coupling về implementation; async thể hiện semantics về thời gian. Hai vấn đề này cần được thiết kế riêng.

## 11. Các lựa chọn hợp đồng khi công việc không cần kết quả ngay

Không phải lúc nào cũng cần trả Promise đại diện cho toàn bộ công việc. Hãy chọn hợp đồng phù hợp với kỳ vọng của caller.

| Kiểu hợp đồng | Caller nhận gì? | Khi phù hợp | Trách nhiệm bổ sung |
|---|---|---|---|
| `Promise<Result>` | Kết quả cuối khi hoàn tất | Caller cần kết quả để tiếp tục | Chờ, xử lý lỗi, timeout/cancellation |
| `Promise<void>` | Tín hiệu hoàn tất theo semantics đã công bố | Caller chỉ cần biết thao tác đã đạt mốc hoàn tất | Làm rõ mốc hoàn tất và lỗi |
| Job ID/handle | Định danh công việc đã được tiếp nhận | Công việc dài, caller không cần giữ request mở | API tra cứu trạng thái, retry, hủy job |
| Callback | Hàm được gọi khi có kết quả | Tích hợp API callback hoặc runtime cũ | Quản lý callback, lỗi và vòng đời |
| Event/message | Thông báo kết quả hoặc sự kiện sau đó | Consumer phản ứng độc lập | Schema, delivery, duplicate, ordering |
| Stream/iterator | Chuỗi kết quả theo thời gian | Nhiều phần dữ liệu hoặc tiến độ | Backpressure, đóng stream, lỗi giữa chừng |

### 11.1. Job ID cho công việc dài

```typescript
type JobAccepted = Readonly<{ jobId: string }>;

interface ReportJobService {
  startReport(command: ReportCommand): Promise<JobAccepted>;
  getStatus(jobId: string): Promise<ReportJobStatus>;
  cancel(jobId: string): Promise<void>;
}
```

Caller nhận xác nhận đã tiếp nhận công việc. Nó có thể truy vấn trạng thái hoặc hủy job theo hợp đồng. `startReport()` không tuyên bố báo cáo đã hoàn thành.

Đây là hợp đồng nhiều thao tác hơn `Promise<Report>` nhưng có thể phù hợp hơn cho công việc kéo dài nhiều phút hoặc cần theo dõi qua nhiều request.

### 11.2. Fire-and-forget

Fire-and-forget nghĩa là caller khởi chạy công việc và không chờ kết quả. Cách này chỉ phù hợp khi caller không cần biết kết quả và có cơ chế khác đảm bảo lỗi được quan sát.

Không nên viết:

```typescript
sender.send(receipt); // Promise bị bỏ qua
```

nếu Promise có thể reject và không có nơi ghi nhận lỗi. Một wrapper có chủ đích nên xử lý lỗi và thể hiện trách nhiệm:

```typescript
void sender.send(receipt).catch((error) => {
  logger.error("Receipt submission failed", { error });
});
```

Đối với công việc quan trọng, nên enqueue bền vững hoặc dùng workflow thay vì chỉ bỏ Promise. Việc log lỗi không tự tạo bảo đảm retry hay giao nhận.

## 12. Tương thích hợp đồng khi chuyển đổi

Đổi `T` thành `Promise<T>` thường là thay đổi không tương thích ở cấp source/API. Caller đang mong nhận `T` sẽ không thể tiếp tục sử dụng kết quả như trước.

Trước:

```typescript
interface ProductCatalog {
  findBySku(sku: string): Product | undefined;
}
```

Sau:

```typescript
interface ProductCatalog {
  findBySku(sku: string): Promise<Product | undefined>;
}
```

Consumer cần thay đổi kiểu, luồng điều khiển và xử lý lỗi. Với thư viện hoặc API được nhiều bên sử dụng, có thể cần:

- phát hành major version;
- giữ phương thức sync và thêm phương thức async có tên riêng trong giai đoạn chuyển tiếp;
- cung cấp adapter tương thích;
- thông báo deprecation và mốc loại bỏ;
- cập nhật contract test cho producer và consumer.

Không nên giữ hai API đồng thời lâu dài nếu chúng có semantics khác nhau mà không được tài liệu hóa. Caller có thể chọn nhầm phương thức hoặc nhận kết quả với bảo đảm khác nhau.

### 12.1. Adapter cho chuyển đổi dần

Nếu một dependency mới chỉ có API async nhưng consumer cũ cần API sync, không thể biến Promise thành giá trị đồng bộ một cách tổng quát mà không chặn runtime hoặc đổi kiến trúc. Có thể đặt adapter ở ranh giới và chuyển từng consumer sang async, hoặc giữ một implementation sync riêng nếu nguồn dữ liệu hỗ trợ.

Tránh tạo API giả đồng bộ bằng cách gọi `.then()` rồi trả biến chưa được gán. Kết quả async không thể được lấy ngay trong cùng call stack nếu thao tác chưa hoàn tất.

## 13. Ví dụ đánh giá hoàn chỉnh: tạo báo cáo

Giả sử trước đây việc tạo báo cáo từ dữ liệu trong bộ nhớ là đồng bộ:

```typescript
interface ReportGenerator {
  generate(command: ReportCommand): Report;
}
```

Sau này báo cáo cần truy vấn database và gọi dịch vụ phân tích từ xa. Có đề xuất đổi thành:

```typescript
interface ReportGenerator {
  generate(command: ReportCommand): Promise<Report>;
}
```

Đây là lựa chọn phù hợp nếu caller cần kết quả cuối để hiển thị hoặc tải xuống. Nhưng cần đánh giá thêm:

1. **Thời điểm hoàn tất:** Promise fulfilled khi dữ liệu đã được tổng hợp hay khi file đã được lưu và sẵn sàng tải?
2. **Lỗi:** lỗi truy vấn, lỗi phân tích và lỗi lưu file được biểu diễn ra sao?
3. **Timeout:** nếu báo cáo mất quá lâu, caller có thể hủy hay chỉ ngừng chờ?
4. **Concurrency:** người dùng có thể yêu cầu hàng trăm báo cáo cùng lúc không?
5. **Tài nguyên:** file tạm, database cursor và connection được đóng ở đâu?
6. **Retry:** nếu lưu file thành công nhưng phản hồi bị mất, retry có tạo file trùng không?
7. **Vòng đời request:** nếu HTTP request kết thúc, báo cáo có tiếp tục chạy không?

Nếu báo cáo thường hoàn tất trong vài giây và caller cần kết quả, `Promise<Report>` có thể đủ. Nếu báo cáo kéo dài nhiều phút, cần theo dõi tiến độ hoặc tiếp tục sau khi request kết thúc, job handle có thể phù hợp hơn:

```typescript
interface ReportJobService {
  submit(command: ReportCommand): Promise<{ jobId: string }>;
  status(jobId: string): Promise<ReportJobStatus>;
  download(jobId: string): Promise<ReportFile | undefined>;
  cancel(jobId: string): Promise<void>;
}
```

Hợp đồng job phức tạp hơn nhưng phản ánh đúng vòng đời công việc dài. Đó có thể là sự phức tạp cần thiết, miễn là hệ thống thực sự cần theo dõi, hủy hoặc truy xuất kết quả độc lập với request ban đầu.

## 14. Quy trình đánh giá trước khi chuyển sang bất đồng bộ

### Bước 1: Xác định vấn đề cần giải quyết

Làm rõ lý do chuyển đổi: I/O chậm, cần tăng throughput, không muốn giữ request mở, cần xử lý nền hay muốn tách thời gian sống của các thành phần. Không dùng async chỉ vì một thư viện hỗ trợ nó.

### Bước 2: Xác định ai cần kết quả và khi nào

Nếu caller cần kết quả ngay để quyết định bước tiếp theo, có thể cần chờ Promise. Nếu caller chỉ cần xác nhận tiếp nhận công việc, hãy cân nhắc job ID hoặc queue. Nếu không cần kết quả, xác định cơ chế quan sát lỗi.

### Bước 3: Định nghĩa semantics hoàn tất

Ghi rõ mốc hoàn tất: đã bắt đầu, đã tiếp nhận, đã ghi bền vững, đã xử lý xong hay đã có hiệu lực bên ngoài.

### Bước 4: Định nghĩa lỗi và trạng thái không chắc chắn

Phân loại lỗi nghiệp vụ, lỗi hạ tầng, timeout và cancellation. Xác định trường hợp caller không biết thao tác đã có hiệu lực hay chưa và cách truy vấn/đối soát.

### Bước 5: Định nghĩa cancellation và deadline

Chọn ai sở hữu cancellation, thao tác có thể dừng ở đâu, deadline có truyền qua các dependency không và cleanup tài nguyên được thực hiện thế nào.

### Bước 6: Kiểm tra thứ tự và concurrency

Xác định tác vụ nào độc lập, tác vụ nào phải tuần tự, giới hạn số tác vụ đồng thời và chính sách backpressure.

### Bước 7: Xem xét retry và idempotency

Chỉ retry lỗi phù hợp, có giới hạn và có cách chống tác dụng phụ trùng. Xác định cách xử lý partial failure.

### Bước 8: Đánh giá phạm vi thay đổi API

Tìm các caller, interface implementation, mock, test và API công khai bị ảnh hưởng. Quyết định chiến lược versioning hoặc chuyển đổi dần.

### Bước 9: Kiểm thử hợp đồng mới

Kiểm tra kết quả, lỗi, timeout, cancellation, thứ tự, concurrency, retry và tài nguyên được giải phóng. Dùng fake clock hoặc scheduler khi cần kiểm soát thời gian.

### Bước 10: Đo lường sau chuyển đổi

Theo dõi latency, queue depth, số tác vụ đang chạy, tỷ lệ timeout/retry, lỗi chưa xử lý và tài nguyên bị giữ. Async có thể cải thiện khả năng đáp ứng nhưng làm tăng áp lực backend nếu concurrency không được kiểm soát.

## 15. Kiểm thử hợp đồng bất đồng bộ

| Loại kiểm thử | Điều cần xác nhận | Ví dụ |
|---|---|---|
| Unit test kết quả | Promise trả đúng kết quả khi thành công | `await repository.findById()` trả entity đúng |
| Error test | Rejection có loại và ngữ nghĩa rõ | Payment declined được phân biệt với timeout |
| Timeout test | Deadline được áp dụng theo hợp đồng | Request chậm bị timeout và tài nguyên được giải phóng |
| Cancellation test | Hủy được truyền đến dependency hỗ trợ | AbortSignal dừng fetch và không cập nhật UI cũ |
| Ordering test | Thao tác phụ thuộc được thực hiện tuần tự | Save profile hoàn tất trước save preferences |
| Concurrency test | Giới hạn và invariant được giữ | Không vượt quá số worker đồng thời cho phép |
| Retry/idempotency test | Gửi lại không tạo tác dụng phụ trùng | Hai request cùng idempotency key tạo một payment |
| Resource lifecycle test | Socket, cursor, lock hoặc file được đóng | Lỗi giữa chừng vẫn chạy cleanup |
| Contract test | Consumer và provider thống nhất mốc hoàn tất | `submit()` chỉ hứa đã tiếp nhận job |
| Integration test | Runtime, queue và persistence hoạt động như thiết kế | Job được lưu bền vững và có thể truy vấn sau restart |

Test async nên tránh phụ thuộc vào sleep cố định. Hãy chờ Promise, dùng fake timer/clock hoặc đồng bộ bằng tín hiệu xác định để giảm test flaky.

## 16. Những lỗi thường gặp

- **Chuyển sang async chỉ để tránh chặn:** chưa xác định caller cần kết quả hay không và ai theo dõi công việc sau đó.
- **Quên await:** Promise bị bỏ qua, lỗi không được xử lý và luồng có thể kết thúc trước khi công việc hoàn tất.
- **Cho rằng async nghĩa là parallel:** các thao tác vẫn có thể chạy tuần tự hoặc bị giới hạn bởi cùng một tài nguyên.
- **Không định nghĩa mốc hoàn tất:** caller tưởng công việc đã xong trong khi hệ thống mới enqueue.
- **Timeout nhưng không hủy thao tác:** caller ngừng chờ nhưng backend vẫn tiếp tục giữ tài nguyên.
- **Retry mọi lỗi:** timeout có thể xảy ra sau khi side effect đã thành công, dẫn đến xử lý trùng.
- **Không giới hạn concurrency:** quá nhiều tác vụ cùng chạy làm cạn connection pool hoặc tăng tải hệ thống.
- **Chạy song song các bước phụ thuộc:** dữ liệu được đọc trước khi bước ghi trước đó hoàn tất.
- **Fire-and-forget không có giám sát:** lỗi bị bỏ qua và không có retry hoặc trạng thái để truy vết.
- **Giữ transaction hoặc lock trong lúc chờ lâu:** làm tăng contention và có thể gây timeout dây chuyền.
- **Cho rằng async tự giảm coupling về implementation:** caller vẫn có thể phụ thuộc trực tiếp vào class và kiểu dữ liệu cụ thể.
- **Bỏ qua tương thích API:** đổi `T` thành `Promise<T>` làm caller và implementation hiện tại không còn tương thích.

## 17. Checklist quyết định

- [ ] Có vấn đề thực tế về I/O, latency, throughput hoặc vòng đời công việc cần giải quyết không?
- [ ] Caller cần kết quả cuối hay chỉ cần xác nhận đã tiếp nhận?
- [ ] Promise fulfilled có mốc hoàn tất được định nghĩa rõ không?
- [ ] Lỗi nghiệp vụ, lỗi hạ tầng, timeout và cancellation được phân biệt không?
- [ ] Ai sở hữu cancellation và deadline?
- [ ] Thứ tự bắt đầu, hoàn tất và commit có được xác định khi cần không?
- [ ] Concurrency và backpressure có giới hạn phù hợp không?
- [ ] Retry có giới hạn và thao tác có idempotent hoặc có cơ chế đối soát không?
- [ ] Partial failure và tài nguyên cần cleanup được xử lý không?
- [ ] Thay đổi kiểu trả về có ảnh hưởng caller/API công khai và chiến lược chuyển đổi đã rõ không?
- [ ] Async có thực sự giảm phụ thuộc cần giảm hay chỉ thêm trách nhiệm thời gian cho caller?
- [ ] Test bao phủ kết quả, lỗi, timeout, cancellation, ordering, concurrency và retry chưa?

Chuyển sang bất đồng bộ có thể giảm việc caller phải chờ một thao tác, nhưng thường làm hợp đồng phong phú hơn về hoàn tất, lỗi, hủy, thứ tự và vòng đời. Hãy chọn async khi có nhu cầu thực tế, công bố rõ các bảo đảm, giới hạn concurrency và kiểm thử các tình huống thời gian. Nếu caller vẫn cần kết quả ngay và việc async chỉ đẩy thêm trách nhiệm xử lý sang nhiều tầng, lợi ích có thể không bù được độ phức tạp mới.
