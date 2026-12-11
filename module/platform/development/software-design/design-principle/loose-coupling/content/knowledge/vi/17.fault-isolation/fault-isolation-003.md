# Giới hạn thời gian chờ và cơ chế hủy xử lý

Một thành phần phụ thuộc vào database, dịch vụ mạng, message broker hoặc tác vụ nền có thể bị chậm, treo hoặc không trả lời. Nếu bên gọi chờ vô hạn, thread, connection, bộ nhớ và slot xử lý có thể bị chiếm giữ cho đến khi hệ thống không còn khả năng phục vụ yêu cầu mới. Lỗi ở một dependency khi đó lan sang các thành phần khác dù chúng vẫn hoạt động bình thường.

**Timeout** đặt giới hạn thời gian một thao tác được phép chờ. **Cancellation** truyền tín hiệu cho công việc rằng nó không còn cần tiếp tục và nên dừng an toàn. Hai cơ chế phối hợp với nhau để giới hạn thời gian giữ tài nguyên, giảm tác động dây chuyền và cô lập lỗi từ dependency chậm.

Trong thiết kế liên kết lỏng, timeout và cancellation cần được thể hiện qua hợp đồng cộng tác, truyền xuyên các ranh giới và gắn với vòng đời tài nguyên. Người gọi cần biết thao tác có thể mất bao lâu, kết quả timeout có ý nghĩa gì, và việc hủy có thực sự dừng công việc ở phía bên kia hay chỉ dừng chờ ở phía caller.

Sau bài học, người học có thể phân biệt timeout với cancellation, thiết lập deadline và timeout ở các điểm chờ, truyền ngân sách thời gian qua nhiều thành phần, triển khai hủy hợp tác, xử lý tài nguyên và retry an toàn, đồng thời kiểm thử hành vi khi dependency chậm hoặc không phản hồi.

## 1. Vì sao chờ vô hạn làm lỗi lan truyền?

Giả sử một API nhận yêu cầu đặt hàng và gọi lần lượt kho, thanh toán và giao hàng. Nếu dịch vụ kho bị treo, request giữ một thread và có thể giữ connection hoặc dữ liệu trung gian trong khi chờ. Khi lượng request tăng, các thread xử lý bị chiếm hết. Những request không liên quan đến kho cũng phải chờ vì server đã cạn worker.

Một chuỗi tác động có thể xảy ra:

1. Dependency phản hồi chậm hoặc không phản hồi.
2. Caller giữ thread, connection hoặc slot xử lý lâu hơn dự kiến.
3. Hàng đợi request tăng và độ trễ lan sang các request khác.
4. Retry từ client hoặc service khác làm tăng tải lên dependency đang lỗi.
5. Pool cạn, timeout xuất hiện ở nhiều tầng và lỗi lan rộng.

Đây là một dạng *cascading failure*. Timeout giới hạn thời gian chờ ở từng ranh giới; cancellation giúp dừng công việc không còn cần thiết và giải phóng tài nguyên. Bulkhead, giới hạn concurrency và circuit breaker có thể bổ sung khả năng cô lập, nhưng không thay thế timeout và cancellation.

## 2. Phân biệt timeout, deadline và cancellation

Ba khái niệm liên quan nhưng có ý nghĩa khác nhau:

- **Timeout:** khoảng thời gian tối đa một thao tác được phép chờ hoặc chạy trước khi hệ thống coi nó đã quá hạn. Timeout thường được cấu hình tại một ranh giới cụ thể, như kết nối HTTP hoặc truy vấn database.
- **Deadline:** thời điểm cuối cùng mà toàn bộ công việc còn có giá trị. Deadline có thể được truyền qua nhiều thành phần để mỗi bước dùng phần ngân sách thời gian còn lại.
- **Cancellation:** tín hiệu yêu cầu công việc dừng vì caller không còn cần kết quả, deadline đã hết, người dùng hủy, request bị ngắt hoặc ứng dụng đang shutdown.

Ví dụ, một request có deadline tổng cộng 2 giây. Nó dành 200 ms để lấy connection, 500 ms gọi service khách hàng và phần còn lại cho xử lý nghiệp vụ. Nếu mỗi bước tự đặt timeout 2 giây, tổng thời gian có thể vượt xa 2 giây. Nếu truyền deadline hoặc ngân sách còn lại, các bước sau biết thời gian thực sự còn bao nhiêu.

Timeout là giới hạn thời gian; cancellation là cách thông báo và yêu cầu dừng. Khi timeout xảy ra, runtime hoặc thư viện có thể phát cancellation signal, nhưng việc đó không bảo đảm mọi công việc bên dưới đã dừng ngay.

## 3. Đặt timeout tại từng điểm có thể chờ

Một hệ thống có nhiều điểm chờ khác nhau. Chỉ đặt timeout ở HTTP client là chưa đủ nếu request còn phải đợi connection pool, lock hoặc database.

| Điểm chờ | Timeout cần cân nhắc | Điều cần kiểm soát |
|---|---|---|
| Lấy connection từ pool | Pool acquisition timeout | Không để request xếp hàng vô hạn khi pool cạn |
| Thiết lập kết nối TCP/TLS | Connect timeout | Giới hạn thời gian bắt tay mạng |
| Chờ phản hồi HTTP | Request/response timeout | Giới hạn thời gian nhận phản hồi theo hợp đồng client |
| Đọc dữ liệu streaming | Read/idle timeout | Phát hiện luồng không tiến triển |
| Truy vấn database | Query/statement timeout | Hạn chế truy vấn chạy quá lâu |
| Chờ lock | Lock acquisition timeout | Tránh giữ worker trong khi chờ khóa |
| Chờ queue hoặc future | Poll/join timeout | Không chờ vô hạn một tác vụ khác |
| Chờ thao tác nghiệp vụ nhiều bước | Overall deadline | Giới hạn tổng thời gian toàn use case |

Timeout cần dựa trên đặc tính thao tác và SLO của hệ thống. Đặt quá ngắn làm từ chối cả thao tác bình thường; đặt quá dài làm tài nguyên bị giữ lâu khi dependency gặp sự cố. Nên đo latency thực tế, phân vị cao và ngân sách của caller để chọn giá trị phù hợp.

## 4. Truyền deadline thay vì đặt lại timeout ở mỗi tầng

Nếu mỗi service đặt timeout riêng mà không tính thời gian đã tiêu thụ, một request có thể kéo dài theo tổng timeout của mọi tầng. Deadline giúp giới hạn thời gian end-to-end.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant O as Order Service
    participant I as Inventory Service
    participant P as Payment Service
    C->>A: Request (deadline 2s)
    A->>O: Command (còn 1.8s)
    O->>I: Reserve (còn 1.2s)
    I-->>O: Kết quả
    O->>P: Charge (còn 0.7s)
    P-->>O: Kết quả hoặc timeout
    O-->>A: Kết quả trong deadline
    A-->>C: Response
```

Sơ đồ minh họa ngân sách giảm dần qua từng bước. Thời gian thực tế cần tính cả thời gian xếp hàng, serialization, mạng và xử lý nội bộ.

Một thành phần nên:

1. Nhận deadline hoặc ngân sách còn lại từ caller.
2. Tính thời gian còn lại trước khi bắt đầu một thao tác có thể chờ.
3. Từ chối bắt đầu bước mới nếu ngân sách đã hết hoặc không đủ cho bước đó.
4. Truyền ngân sách còn lại xuống dependency thay vì cấp lại toàn bộ timeout ban đầu.
5. Dành một phần ngân sách cho cleanup và trả kết quả nếu cần.

Trong cùng một tiến trình, nên dùng đồng hồ monotonic để đo thời gian trôi qua, vì đồng hồ hệ thống có thể bị điều chỉnh. Khi truyền deadline giữa các máy, cần dùng định dạng giao thức có quy ước rõ về đồng hồ và sai lệch thời gian; một lựa chọn khác là truyền thời lượng còn lại và trừ thời gian xử lý tại mỗi hop. Không nên giả định đồng hồ wall-clock giữa các máy luôn đồng bộ tuyệt đối.

## 5. Ví dụ Java: deadline tổng và timeout cho HTTP

Ví dụ sau dùng `System.nanoTime()` để đo thời gian còn lại trong một tiến trình. Đây là giá trị monotonic, không phải timestamp để gửi trực tiếp sang máy khác.

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

final class Deadline {
    private final long endNanos;

    private Deadline(long endNanos) {
        this.endNanos = endNanos;
    }

    static Deadline after(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("Budget phải dương");
        }
        return new Deadline(System.nanoTime() + budget.toNanos());
    }

    Duration remaining() {
        long nanos = endNanos - System.nanoTime();
        if (nanos <= 0) {
            throw new DeadlineExceededException();
        }
        return Duration.ofNanos(nanos);
    }

    long remainingNanos() {
        return remaining().toNanos();
    }
}
```

Một HTTP adapter có thể dùng phần ngân sách còn lại:

```java
HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(deadline.remaining())
    .GET()
    .build();

HttpResponse<String> response = httpClient.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);
```

`HttpClient` cũng hỗ trợ `connectTimeout` ở cấu hình client. Connect timeout và request timeout kiểm soát các giai đoạn khác nhau; cần chọn cả hai theo ngân sách tổng. Nếu dùng API bất đồng bộ, caller có thể dừng chờ khi deadline hết, nhưng cần kiểm tra hợp đồng hủy của HTTP client đang dùng để biết thao tác I/O bên dưới có được hủy thực sự hay không.

## 6. Cancellation là hợp tác, không phải phép thuật cưỡng bức

Nhiều runtime dùng cancellation hợp tác (*cooperative cancellation*). Một tác vụ nhận token hoặc tín hiệu interruption, kiểm tra tín hiệu tại các điểm phù hợp và chủ động dừng.

```mermaid
flowchart TD
    A[Caller bắt đầu công việc] --> B[Truyền cancellation token]
    B --> C[Thực hiện bước xử lý]
    C --> D{Đã bị hủy hoặc hết deadline?}
    D -- Chưa --> E[Tiếp tục bước kế tiếp]
    E --> C
    D -- Rồi --> F[Ngừng nhận việc mới]
    F --> G[Cleanup tài nguyên]
    G --> H[Trả trạng thái cancelled/timeout]
```

Cancellation hợp tác có một số đặc điểm:

- Nó yêu cầu tác vụ dừng tại điểm có thể kiểm tra tín hiệu hoặc tại API hỗ trợ cancellation.
- Nó không thể tự động dừng đoạn code đang chạy vô hạn mà không kiểm tra tín hiệu.
- Nó không nên bỏ qua cleanup hoặc để transaction ở trạng thái không xác định.
- Một lời gọi mạng đã gửi có thể vẫn được server xử lý dù client đã ngừng chờ.
- Hủy một `Future` hoặc wrapper không nhất thiết hủy được công việc thật bên dưới; cần hiểu semantics của thư viện cụ thể.

Vì vậy, cancellation cần được thiết kế xuyên suốt: caller phát tín hiệu, service truyền tín hiệu xuống, adapter chuyển nó thành cơ chế hủy mà dependency hỗ trợ, và mỗi thành phần giải phóng tài nguyên thuộc quyền sở hữu của mình.

## 7. Ví dụ .NET: truyền CancellationToken qua các tầng

Trong .NET, `CancellationToken` thường được truyền từ ranh giới request qua application service đến repository hoặc HTTP client.

```csharp
public sealed class OrderService
{
    private readonly InventoryClient inventory;

    public OrderService(InventoryClient inventory)
    {
        this.inventory = inventory;
    }

    public async Task<Reservation> ReserveAsync(
        ReserveCommand command,
        CancellationToken cancellationToken)
    {
        cancellationToken.ThrowIfCancellationRequested();

        return await inventory.ReserveAsync(
            command.Sku,
            command.Quantity,
            cancellationToken);
    }
}
```

Adapter HTTP chuyển token xuống API mạng:

```csharp
public async Task<Reservation> ReserveAsync(
    string sku,
    int quantity,
    CancellationToken cancellationToken)
{
    using var response = await httpClient.PostAsJsonAsync(
        "/reservations",
        new { sku, quantity },
        cancellationToken);

    response.EnsureSuccessStatusCode();
    return await response.Content.ReadFromJsonAsync<Reservation>(
        cancellationToken: cancellationToken)
        ?? throw new InvalidOperationException("Response rỗng");
}
```

Token được truyền xuyên các abstraction thay vì service tự tạo token không liên quan. Khi caller hủy request, các thao tác hỗ trợ token có thể dừng sớm và `using` vẫn dispose response.

## 8. Phân biệt timeout do hệ thống với cancellation do caller

Không phải mọi trường hợp dừng đều có cùng ý nghĩa nghiệp vụ.

| Nguyên nhân | Ý nghĩa | Hành vi thường phù hợp |
|---|---|---|
| Deadline của request hết | Hệ thống không hoàn thành trong ngân sách | Trả lỗi timeout hoặc trạng thái chưa xác định; cleanup và ghi metric |
| Người dùng bấm hủy | Caller không còn cần kết quả | Dừng công việc có thể hủy, tránh retry tự động |
| Client ngắt kết nối | Không còn kênh trả kết quả | Hủy xử lý không còn giá trị nếu hợp đồng cho phép |
| Ứng dụng shutdown | Tiến trình đang dừng | Ngừng nhận việc mới, hoàn tất hoặc hủy tác vụ theo grace period |
| Operator hủy workflow | Quyết định vận hành | Ghi nhận actor/lý do, chạy compensation nếu nghiệp vụ yêu cầu |
| Timeout nội bộ của dependency | Một bước không hoàn thành đúng hạn | Phân loại lỗi, cân nhắc retry có giới hạn và idempotency |

Nên phân loại rõ `Timeout`, `CancelledByCaller`, `Shutdown` và lỗi dependency. Nếu gom tất cả thành một lỗi chung, hệ thống có thể retry một thao tác mà người dùng đã chủ động hủy hoặc bỏ qua tín hiệu shutdown.

## 9. Ví dụ phân biệt timeout và cancellation trong .NET

Có thể kết hợp token từ caller với token timeout riêng để phân loại nguyên nhân:

```csharp
using var timeoutCts = new CancellationTokenSource(
    TimeSpan.FromSeconds(2));
using var linkedCts = CancellationTokenSource.CreateLinkedTokenSource(
    requestAborted,
    timeoutCts.Token);

try
{
    return await downstream.CallAsync(linkedCts.Token);
}
catch (OperationCanceledException) when (
    timeoutCts.IsCancellationRequested &&
    !requestAborted.IsCancellationRequested)
{
    throw new DownstreamTimeoutException();
}
```

Ví dụ rút gọn này giả định `requestAborted` là token của caller. Nếu caller và timeout xảy ra gần như đồng thời, hệ thống cần quy định thứ tự ưu tiên phân loại. Trong code thực tế, cần giữ nguyên cancellation do caller và tránh chuyển nó thành timeout một cách máy móc.

## 10. Cleanup khi timeout hoặc cancellation xảy ra

Hủy công việc không có nghĩa là bỏ qua cleanup. Tài nguyên phải được giải phóng theo ownership và vòng đời đã định nghĩa.

```java
try (InputStream input = openInput()) {
    while (true) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Task bị hủy");
        }
        int value = input.read();
        if (value == -1) {
            break;
        }
        process(value);
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new TaskCancelledException(ex);
}
```

`try-with-resources` bảo đảm stream được đóng khi vòng lặp kết thúc do EOF, exception hoặc cancellation. Với thread interruption trong Java, code nên khôi phục interrupt status khi bắt `InterruptedException` nếu không tiếp tục truyền exception; không nên âm thầm nuốt tín hiệu.

Với transaction, cần quyết định rollback hay commit theo trạng thái nghiệp vụ. Với lock, cần unlock trong `finally`. Với subscription, cần unsubscribe. Với tác vụ nền, cần tránh để task bị hủy nhưng vẫn giữ connection hoặc tiếp tục phát side effect.

## 11. Timeout không chứng minh thao tác phía xa chưa xảy ra

Một timeout khi gọi dịch vụ từ xa thường tạo ra kết quả **không xác định**. Caller không nhận được phản hồi trong thời gian quy định, nhưng server có thể đã xử lý và commit trước khi response bị mất hoặc đến trễ.

Ví dụ, client gửi yêu cầu thu tiền. Payment service đã charge thành công nhưng phản hồi bị timeout. Nếu client gửi lại yêu cầu mới với mã giao dịch khác, khách hàng có thể bị thu tiền hai lần.

Để xử lý:

- Dùng idempotency key hoặc operation ID ổn định qua các lần retry.
- Cho phép truy vấn trạng thái thao tác bằng ID nếu phản hồi ban đầu không rõ.
- Thiết kế command để xử lý lặp an toàn.
- Chỉ retry các lỗi có thể phục hồi và còn ngân sách thời gian.
- Nếu kết quả vẫn chưa xác định, biểu diễn trạng thái `PENDING/UNKNOWN` và có quy trình đối soát.

Timeout là giới hạn chờ của caller, không phải bằng chứng rằng side effect phía server đã bị rollback.

## 12. Retry phải nằm trong deadline và có giới hạn

Retry có thể giúp vượt qua lỗi tạm thời, nhưng retry vô hạn hoặc retry ngay lập tức làm tăng tải khi dependency đang suy giảm.

Một chính sách retry nên xác định:

1. Loại lỗi nào có thể retry, chẳng hạn timeout kết nối hoặc lỗi tạm thời của dịch vụ.
2. Loại lỗi nào không retry, chẳng hạn dữ liệu không hợp lệ hoặc caller cancellation.
3. Số lần retry tối đa và tổng ngân sách thời gian.
4. Exponential backoff và jitter để tránh nhiều client retry đồng thời.
5. Idempotency hoặc cơ chế bảo vệ side effect lặp.
6. Thời điểm dừng retry khi deadline không còn đủ cho một lần thử mới.

Không nên đặt timeout 2 giây cho mỗi lần thử rồi retry ba lần nếu deadline tổng của caller cũng chỉ là 2 giây. Mỗi lần thử phải dùng phần ngân sách còn lại; nếu không đủ, dừng và trả kết quả timeout.

Cancellation từ người dùng thường không nên kích hoạt retry. Nếu thao tác đã được chấp nhận để chạy nền và caller chỉ ngừng chờ, hợp đồng cần phân biệt việc hủy request chờ với việc hủy chính workflow nghiệp vụ.

## 13. Kết hợp timeout với bulkhead và circuit breaker

Timeout giới hạn thời gian một thao tác chờ. Tuy nhiên, nhiều thao tác có thể cùng chờ đến timeout và chiếm hết tài nguyên trước khi timeout xảy ra.

- **Bulkhead:** giới hạn số thao tác đồng thời hoặc tách pool theo dependency để một dịch vụ chậm không chiếm hết tài nguyên của toàn ứng dụng.
- **Circuit breaker:** tạm ngừng gọi dependency khi lỗi vượt ngưỡng, cho hệ thống thời gian phục hồi và tránh tạo thêm tải.
- **Concurrency limit:** giới hạn số request đang hoạt động với một dependency.
- **Queue bound:** giới hạn số việc chờ để tránh backlog tăng vô hạn.

Các cơ chế này bổ sung cho timeout và cancellation. Circuit breaker không thay thế timeout vì một lời gọi đang chạy vẫn có thể chờ vô hạn nếu không có giới hạn. Bulkhead cũng cần timeout để slot được trả lại khi thao tác không tiến triển.

## 14. Hợp đồng timeout và cancellation giữa các thành phần

Một abstraction tốt cần mô tả cách timeout và cancellation được áp dụng. Ví dụ, một port có thể nhận deadline hoặc token trong tham số:

```java
interface InventoryPort {
    Reservation reserve(
        ReserveCommand command,
        Deadline deadline,
        CancellationSignal cancellation
    );
}
```

Không phải hệ thống nào cũng cần đưa cả hai tham số vào mọi interface. Có thể dùng context chung theo request hoặc abstraction do framework cung cấp. Điều quan trọng là dependency có khả năng chờ phải nhận được giới hạn và tín hiệu dừng phù hợp; consumer biết loại lỗi có thể nhận và trách nhiệm cleanup.

Hợp đồng nên làm rõ:

- Timeout áp dụng cho bước nào và deadline tổng có được truyền xuống không.
- Timeout được trả dưới dạng lỗi nào; kết quả remote có thể chưa xác định không.
- Cancellation có được truyền xuống dependency không và có tính hợp tác không.
- Caller có quyền hủy side effect hay chỉ hủy chờ kết quả?
- Tài nguyên nào được cleanup và ai sở hữu chúng?
- Retry có được thực hiện tự động không, tối đa bao nhiêu lần và cần idempotency nào?

## 15. Kiểm thử timeout và cancellation

Kiểm thử cần xác minh cả kết quả lẫn việc giải phóng tài nguyên và giới hạn tác động.

1. **Timeout ở một dependency:** dùng fake hoặc mock server phản hồi chậm hơn giới hạn và xác minh caller nhận timeout.
2. **Deadline tổng:** mô phỏng nhiều bước để xác minh ngân sách còn lại giảm dần, không được đặt lại ở mỗi hop.
3. **Cancellation từ caller:** hủy request và xác minh token được truyền đến collaborator.
4. **Cancellation hợp tác:** tạo tác vụ kiểm tra token và xác minh nó dừng tại điểm an toàn.
5. **Cleanup:** xác minh stream, connection, lock và subscription được giải phóng khi timeout/cancellation xảy ra.
6. **Remote outcome không xác định:** mô phỏng server đã commit nhưng response bị mất; xác minh idempotency key ngăn side effect lặp.
7. **Retry budget:** xác minh số lần thử có giới hạn và dừng khi deadline hết.
8. **Bulkhead:** giữ một dependency ở trạng thái chậm và xác minh các dependency hoặc pool độc lập vẫn phục vụ được.
9. **Shutdown:** xác minh hệ thống ngừng nhận việc mới, hủy hoặc chờ tác vụ trong grace period và cleanup tài nguyên.

Tránh dùng `sleep` cố định dài trong unit test vì test dễ chậm và không ổn định. Ưu tiên fake clock, controllable future, latch, cancellation token giả lập hoặc test server có thể chủ động trì hoãn/giữ kết nối. Integration test mới cần kiểm tra semantics thật của HTTP client, database driver và broker.

## 16. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Hướng xử lý |
|---|---|---|
| Chờ vô hạn dependency | Thread và connection bị giữ, lỗi lan rộng | Đặt timeout tại mọi điểm chờ có thể treo |
| Mỗi service đặt lại toàn bộ timeout | Tổng thời gian vượt deadline caller | Truyền deadline/ngân sách còn lại |
| Chỉ dừng chờ ở caller nhưng không truyền cancellation | Công việc bên dưới tiếp tục tiêu tốn tài nguyên | Truyền cancellation xuống adapter và dependency hỗ trợ |
| Giả định timeout nghĩa là server chưa xử lý | Retry có thể tạo side effect trùng | Dùng idempotency key và truy vấn trạng thái |
| Nuốt interruption/cancellation | Task tiếp tục chạy dù không còn cần | Giữ tín hiệu và dừng tại điểm an toàn |
| Cleanup không chạy khi hủy | Rò rỉ connection, stream hoặc lock | Gắn cleanup với scope/finally và ownership |
| Retry vô hạn hoặc retry ngay | Làm dependency đang lỗi quá tải hơn | Giới hạn retry, backoff, jitter và deadline |
| Dùng một timeout cho mọi loại thao tác | Timeout quá ngắn hoặc quá dài ở một số tầng | Đặt ngân sách theo SLO và đặc tính từng điểm chờ |
| Không phân biệt caller cancellation và timeout | Xử lý lỗi hoặc retry sai ngữ nghĩa | Phân loại nguyên nhân hủy rõ ràng |

## 17. Quy trình thiết kế timeout và cancellation

Khi một use case phụ thuộc vào thao tác có thể chờ, hãy thực hiện:

1. **Vẽ chuỗi lời gọi.** Xác định HTTP, database, queue, lock, future và tác vụ nền có thể chờ.
2. **Xác định SLO và deadline tổng.** Chọn ngân sách end-to-end phù hợp với trải nghiệm caller.
3. **Chia ngân sách cho từng bước.** Tính thời gian còn lại, tính cả queueing và cleanup.
4. **Đặt timeout ở từng ranh giới.** Connect, pool acquisition, request/read, query, lock và future wait.
5. **Truyền cancellation.** Caller, service, adapter và tác vụ nền cần có đường truyền tín hiệu dừng.
6. **Xác định semantics.** Timeout, caller cancel, shutdown và remote outcome unknown phải được phân loại.
7. **Bảo vệ side effect.** Dùng idempotency, operation ID và status query khi retry có thể lặp thao tác.
8. **Cleanup tài nguyên.** Đóng hoặc trả lease, rollback/commit đúng quy tắc, nhả lock và unsubscribe.
9. **Cô lập tải.** Bổ sung bulkhead, concurrency limit, queue bound hoặc circuit breaker khi cần.
10. **Kiểm thử và quan sát.** Theo dõi timeout rate, cancellation rate, latency, retry, pool saturation và tác vụ còn chạy sau khi caller đã hủy.

## 18. Checklist tự đánh giá

- Mọi lời gọi mạng, database, queue, lock và future có timeout phù hợp không?
- Có deadline tổng cho use case và ngân sách còn lại được truyền qua các tầng không?
- Có tính thời gian queueing và cleanup vào deadline không?
- Cancellation có được truyền đến các collaborator và adapter không?
- Tác vụ có kiểm tra cancellation tại các điểm an toàn không?
- Cleanup có chạy khi timeout, exception, return sớm và shutdown không?
- Hợp đồng có phân biệt caller cancellation với timeout dependency không?
- Timeout có thể để lại kết quả remote chưa xác định không, và có idempotency/status query không?
- Retry có giới hạn, backoff, jitter và nằm trong deadline không?
- Có bulkhead hoặc concurrency limit để tránh cạn tài nguyên không?
- Kiểm thử có xác minh deadline propagation, cancellation và cleanup không?

## Kết luận

Timeout giới hạn thời gian một thành phần được phép chờ; deadline đặt giới hạn cho toàn bộ use case; cancellation truyền yêu cầu dừng đến công việc không còn cần thiết. Chúng cần được thiết kế cùng nhau qua các ranh giới cộng tác: truyền ngân sách còn lại, hủy hợp tác, giải phóng tài nguyên, phân loại lỗi và bảo vệ side effect khi kết quả từ xa chưa xác định. Kết hợp timeout với retry có giới hạn, idempotency, bulkhead, circuit breaker và kiểm thử ranh giới giúp một dependency chậm không chiếm hết tài nguyên hoặc kéo sập các thành phần khác.
