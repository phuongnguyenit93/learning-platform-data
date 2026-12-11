# Quản lý timeout, retry và tính lặp an toàn qua ranh giới mạng

## Mục tiêu bài học

Khi một thành phần gọi dịch vụ qua mạng, nó không kiểm soát được toàn bộ thời gian xử lý và cũng không luôn biết yêu cầu đã được thực hiện hay chưa. Server có thể đã ghi dữ liệu nhưng phản hồi bị mất; client thấy timeout và không thể phân biệt thao tác chưa chạy với thao tác đã thành công.

Nếu retry thiếu kiểm soát, một yêu cầu có thể tạo ra nhiều giao dịch, gửi nhiều thông báo hoặc ghi lặp dữ liệu. Nếu timeout quá ngắn, hệ thống tạo retry không cần thiết; nếu timeout quá dài, tài nguyên bị giữ và lỗi lan rộng. Vì vậy timeout, retry và idempotency phải được thiết kế cùng nhau tại ranh giới mạng.

Trong thiết kế liên kết lỏng (Loose Coupling), hợp đồng mạng cần mô tả thời hạn, khả năng lặp lại, kết quả không chắc chắn và cách đối soát. Sau bài học, bạn có thể:

- Giải thích vì sao timeout không chứng minh thao tác phía server đã thất bại.
- Thiết lập timeout theo từng giai đoạn và deadline tổng thể.
- Phân loại lỗi có thể retry và lỗi không nên retry.
- Dùng backoff, jitter, retry budget và `Retry-After` để tránh khuếch đại tải.
- Thiết kế idempotency key ổn định cho cùng một ý định nghiệp vụ.
- Xử lý request trùng, request đồng thời và kết quả chưa xác định.
- Phân biệt bảo đảm at-most-once, at-least-once và hiệu ứng nghiệp vụ effectively-once.
- Kiểm thử timeout, retry, duplicate, partial failure và khả năng đối soát.

## 1. Ranh giới mạng tạo ra kết quả không chắc chắn

Trong cùng một process, một lời gọi hàm thường trả kết quả hoặc ném lỗi trực tiếp. Qua mạng, caller và server có thể mất liên lạc ở bất kỳ giai đoạn nào:

1. Client chưa gửi được request.
2. Request đã rời client nhưng chưa đến server.
3. Server đã nhận request nhưng chưa xử lý xong.
4. Server đã thực hiện side effect nhưng chưa gửi phản hồi.
5. Phản hồi đã được gửi nhưng bị mất trên đường về.
6. Client nhận phản hồi nhưng hết thời gian chờ trước khi ứng dụng xử lý nó.

Một timeout ở client chỉ cho biết client không nhận được kết quả đúng hạn. Nó không cho biết chắc chắn server đã làm gì.

### 1.1. Tình huống phản hồi bị mất sau khi ghi thành công

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Payment Service
    participant DB as Payment Database
    C->>S: POST /payments
    S->>DB: Create payment
    DB-->>S: Commit success
    S--xC: Response lost / timeout
    Note over C: Client không biết payment đã được tạo
    C->>S: Retry POST /payments
    S->>DB: Create another payment?
```

Nếu client gửi lại yêu cầu như một thao tác mới, server có thể tạo giao dịch thứ hai. Đây là lý do retry một thao tác có side effect cần idempotency hoặc một cơ chế xác định kết quả của lần thực hiện trước.

### 1.2. Timeout không phải rollback

Timeout phía client không tự động hủy transaction hoặc đảo ngược side effect phía server. Ngay cả khi client ngắt socket, server có thể tiếp tục xử lý nếu nó chưa nhận được tín hiệu hủy hoặc thao tác không thể dừng an toàn.

Hãy phân biệt:

- **Không gửi được:** có bằng chứng request chưa rời client hoặc chưa được chấp nhận; có thể an toàn để gửi lại tùy giao thức.
- **Đã gửi nhưng không nhận phản hồi:** kết quả không chắc chắn; cần idempotency key hoặc truy vấn trạng thái.
- **Nhận lỗi rõ ràng từ server:** server đã phản hồi lỗi, nhưng cần hiểu lỗi xảy ra trước hay sau side effect.
- **Nhận xác nhận thành công:** chỉ bảo đảm mức hoàn tất được hợp đồng công bố, chẳng hạn đã ghi bền vững hoặc đã tiếp nhận vào queue.

Không gộp mọi trường hợp này thành một lỗi chung `NETWORK_ERROR` nếu caller cần quyết định retry khác nhau.

## 2. Thiết kế timeout theo từng giai đoạn

Timeout giới hạn thời gian chờ hoặc thời gian một thao tác được phép chạy. Một request mạng thường có nhiều giai đoạn với đặc điểm khác nhau:

| Loại timeout | Giới hạn | Ví dụ rủi ro nếu thiếu |
|---|---|---|
| DNS timeout | Thời gian phân giải tên host | Request chờ phân giải quá lâu |
| Connect timeout | Thời gian thiết lập TCP/TLS connection | Connection pool bị chiếm bởi kết nối không thành công |
| TLS/handshake timeout | Thời gian hoàn tất bắt tay bảo mật | Kết nối bị treo trong giai đoạn thiết lập |
| Write timeout | Thời gian gửi request body | Client bị giữ khi gửi dữ liệu lớn hoặc đường truyền chậm |
| Read/response timeout | Thời gian chờ phản hồi hoặc dữ liệu tiếp theo | Request giữ tài nguyên quá lâu |
| Overall deadline | Tổng thời gian cho toàn use case | Nhiều bước và retry cộng lại vượt thời gian caller cho phép |

Tên và khả năng cấu hình phụ thuộc HTTP client, RPC framework hoặc driver. Cần hiểu timeout nào chỉ dừng việc chờ, timeout nào yêu cầu hủy thao tác và timeout nào được truyền đến server.

### 2.1. Dùng deadline tổng thể

Giả sử API checkout có ngân sách thời gian 2 giây. Nó gọi dịch vụ tồn kho, thanh toán và lưu đơn hàng. Nếu mỗi dependency tự đặt timeout 2 giây, tổng thời gian có thể vượt xa giới hạn của request.

Thay vào đó, tạo một deadline chung và truyền thời gian còn lại xuống từng bước:

```typescript
type Deadline = Readonly<{ expiresAtMonotonicMs: number }>;

function remainingMs(deadline: Deadline, nowMs: number): number {
  return Math.max(0, deadline.expiresAtMonotonicMs - nowMs);
}

async function checkout(command: CheckoutCommand): Promise<CheckoutResult> {
  const deadline: Deadline = {
    expiresAtMonotonicMs: monotonicNow() + 2_000,
  };

  const inventoryBudget = Math.min(500, remainingMs(deadline, monotonicNow()));
  const reservation = await inventory.reserve(command.items, {
    timeoutMs: inventoryBudget,
  });

  const paymentBudget = Math.min(1_000, remainingMs(deadline, monotonicNow()));
  const payment = await payments.authorize(command.payment, {
    timeoutMs: paymentBudget,
  });

  return orders.confirm(command.orderId, reservation, payment, {
    timeoutMs: remainingMs(deadline, monotonicNow()),
  });
}
```

Đây là pseudocode minh họa việc chia ngân sách. `monotonicNow()` biểu diễn đồng hồ monotonic của runtime; không nên tính deadline bằng đồng hồ lịch có thể bị chỉnh lùi/tiến trong lúc request chạy. Mỗi dependency vẫn cần giới hạn riêng, nhưng không được vượt deadline tổng thể.

### 2.2. Truyền deadline thay vì cộng timeout mới ở mỗi tầng

Nếu mỗi tầng nhận timeout 2 giây và tạo timeout 2 giây mới cho dependency tiếp theo, chuỗi năm tầng có thể kéo dài gần 10 giây. Deadline được truyền xuyên tầng giúp giữ ngân sách chung.

Hợp đồng có thể truyền:

- deadline tuyệt đối theo clock semantics đã thống nhất;
- hoặc thời gian còn lại được tính tại mỗi hop.

Khi qua nhiều máy, không nên so sánh timestamp monotonic của máy này với máy khác. Thường cần truyền deadline theo giao thức hoặc truyền budget còn lại và trừ thời gian xử lý tại mỗi hop, đồng thời cân nhắc sai lệch đồng hồ.

### 2.3. Chọn timeout dựa trên phân bố độ trễ

Timeout nên dựa trên latency thực tế và SLO, không chọn tùy ý. Hãy xem:

- phân bố latency theo percentile như p50, p95, p99;
- thời gian xử lý bình thường và thời gian hàng đợi;
- chi phí khi timeout quá sớm hoặc quá muộn;
- số lần retry có thể xảy ra trong deadline;
- thời gian caller hoặc người dùng sẵn sàng chờ.

Timeout đặt sát p50 sẽ gây nhiều timeout giả ở tải bình thường. Timeout quá dài lại giữ connection, thread, request context và memory lâu hơn cần thiết. Cần theo dõi và điều chỉnh bằng dữ liệu vận hành.

## 3. Khi nào nên retry?

Retry là gửi lại một thao tác sau lỗi được xem là tạm thời hoặc sau một kết quả không xác định. Retry có thể tăng khả năng hoàn thành khi lỗi mạng ngắn hạn, nhưng cũng có thể khuếch đại sự cố.

### 3.1. Phân loại kết quả trước khi retry

| Kết quả | Ví dụ | Hướng xử lý thường gặp |
|---|---|---|
| Lỗi xác thực/phân quyền | Token hết hạn, thiếu quyền | Không retry cùng request; làm mới thông tin xác thực hoặc trả lỗi |
| Lỗi validation/nghiệp vụ | Số tiền không hợp lệ, đơn hàng đã bị từ chối | Không retry tự động nếu dữ liệu/điều kiện không đổi |
| Lỗi tạm thời | Connection reset, service unavailable | Có thể retry có giới hạn nếu thao tác an toàn |
| Rate limit | HTTP 429 hoặc tín hiệu throttling | Tôn trọng `Retry-After` và retry budget |
| Gateway/transient server error | 502, 503, một số 504 | Có thể retry tùy semantics và idempotency |
| Timeout sau khi gửi request | Không biết server đã thực hiện chưa | Chỉ retry an toàn với idempotency hoặc khả năng đối soát |
| Conflict/version mismatch | Optimistic concurrency conflict | Đọc lại trạng thái và quyết định nghiệp vụ; không lặp mù quáng |
| Lỗi lập trình/cấu hình | Null reference, thiếu cấu hình | Retry thường không giúp; cần sửa nguyên nhân |

Không nên quyết định chỉ dựa trên mã HTTP. Ví dụ, một `500` có thể xảy ra trước hoặc sau side effect; một `409` có thể là xung đột nghiệp vụ hoặc key idempotency được dùng sai payload. Hợp đồng API cần phân loại lỗi đủ rõ.

### 3.2. Điều kiện để retry một thao tác có side effect

Trước khi retry, cần ít nhất một trong các điều kiện:

1. Có bằng chứng request chưa được thực thi.
2. Thao tác vốn idempotent theo hợp đồng.
3. Request mang idempotency key và server bảo đảm xử lý trùng theo key.
4. Caller có thể truy vấn trạng thái/operation ID để xác định kết quả trước khi quyết định.

Nếu không có điều kiện nào, retry có thể tạo side effect trùng. Với thao tác không an toàn, cần trả trạng thái chưa xác định hoặc yêu cầu đối soát thay vì gửi lại mù quáng.

## 4. Backoff, jitter và retry budget

Retry ngay lập tức có thể khiến nhiều client cùng gọi lại một dịch vụ đang quá tải. Nếu tất cả client retry theo cùng chu kỳ, chúng có thể tạo ra các đợt tải đồng bộ (thundering herd).

### 4.1. Exponential backoff

Một công thức phổ biến cho thời gian chờ trước lần retry thứ `n`:

\[
d_n = \min(d_{max}, d_{base} \times 2^n)
\]

Trong đó `d_base` là thời gian chờ ban đầu, `d_max` là giới hạn trên. Exponential backoff làm khoảng chờ tăng sau mỗi lần thất bại.

### 4.2. Thêm jitter

Jitter ngẫu nhiên hóa thời gian retry để các client không đồng loạt gọi lại:

\[
d_n = U(0, \min(d_{max}, d_{base} \times 2^n))
\]

`U(0, x)` là giá trị ngẫu nhiên trong khoảng từ 0 đến `x` (full jitter). Một số hệ thống dùng equal jitter hoặc decorrelated jitter; điều quan trọng là chọn chính sách có giới hạn và kiểm thử được.

Ví dụ:

```typescript
function retryDelayMs(
  attempt: number,
  baseMs: number,
  maxMs: number,
  random: () => number,
): number {
  const ceiling = Math.min(maxMs, baseMs * 2 ** attempt);
  return Math.floor(random() * ceiling);
}
```

Tiêm hàm random giúp test có thể kiểm soát kết quả. Trong production, dùng nguồn random phù hợp của runtime.

### 4.3. Tôn trọng Retry-After

Nếu server trả `Retry-After`, client nên tuân theo giá trị đó trong phạm vi deadline và chính sách của mình. Header có thể biểu diễn số giây hoặc thời điểm HTTP-date tùy giao thức. Không retry sớm hơn chỉ vì backoff cục bộ ngắn hơn.

Nếu `Retry-After` vượt deadline tổng thể, caller nên dừng và trả kết quả phù hợp thay vì giữ request vô thời hạn.

### 4.4. Retry budget

Giới hạn số lần retry hoặc tỷ lệ retry trên tổng request. Ví dụ, một client có thể cho phép tối đa hai lần retry trong một deadline, hoặc giới hạn tỷ lệ retry theo cửa sổ thời gian.

Retry budget giúp lỗi tạm thời không biến thành tải khuếch đại. Khi budget cạn, hệ thống cần trả lỗi, đưa công việc vào queue hoặc chuyển sang cơ chế dự phòng đã định nghĩa.

### 4.5. Tránh retry ở mọi tầng

Nếu API gateway retry 3 lần, service A retry 3 lần và service B retry 3 lần, một thao tác cuối có thể bị gọi đến 27 lần trong tình huống xấu. Hãy chọn một tầng chịu trách nhiệm retry cho từng operation, hoặc phân chia trách nhiệm rõ ràng với ngân sách tổng thể.

Không để nhiều thư viện retry độc lập mà không biết chính sách của nhau. Ghi rõ số attempt tối đa end-to-end và số attempt ở từng hop.

## 5. Idempotency: lặp lại mà không lặp tác dụng phụ

Một thao tác idempotent có cùng hiệu ứng nghiệp vụ khi được thực hiện một hoặc nhiều lần với cùng đầu vào/định danh thao tác. Định nghĩa này nói về hiệu ứng quan sát được, không nhất thiết là mọi phản hồi đều giống nhau.

Ví dụ, đặt trạng thái tài khoản thành `SUSPENDED` có thể idempotent nếu gọi nhiều lần vẫn giữ cùng trạng thái. Thao tác “trừ 100.000 đồng” không idempotent nếu mỗi lần gọi đều trừ thêm tiền.

### 5.1. Idempotency key

Idempotency key là định danh ổn định cho một ý định nghiệp vụ. Client tạo key một lần cho thao tác đó và dùng lại key trong các lần retry của cùng ý định.

```http
POST /payments
Idempotency-Key: pay-intent-8c1f
Content-Type: application/json

{
  "orderId": "ORD-2048",
  "amount": 1250000,
  "currency": "VND"
}
```

Nếu client timeout và gửi lại cùng request, server dùng key để nhận diện yêu cầu đã được xử lý hoặc đang xử lý. Không tạo key mới cho mỗi lần retry; làm vậy sẽ biến retry thành một ý định mới.

### 5.2. Phạm vi của key

Key cần có phạm vi rõ, thường kết hợp:

- tenant hoặc account;
- operation/endpoint;
- key do client tạo;
- thời gian lưu và quy tắc hết hạn.

Không nên dùng key như thông tin xác thực. Người biết key không tự động có quyền đọc kết quả hoặc thao tác trên tài nguyên. Server vẫn phải xác thực và phân quyền độc lập.

### 5.3. Ràng buộc payload với key

Server nên lưu fingerprint/hash của payload chuẩn hóa cùng key. Nếu cùng key được dùng lại với payload khác, trả lỗi xung đột thay vì trả nhầm kết quả cũ hoặc thực hiện side effect mới.

Ví dụ:

```text
Key: pay-intent-8c1f
Fingerprint: hash(orderId=ORD-2048, amount=1250000, currency=VND)
Result: paymentId=PAY-771, status=AUTHORIZED
```

Một request lặp với cùng key và cùng fingerprint có thể nhận lại kết quả đã lưu. Cùng key nhưng số tiền khác cần bị từ chối theo hợp đồng.

## 6. Lưu trữ idempotency một cách nguyên tử

Chỉ lưu key trong cache trước khi thực hiện side effect là chưa đủ. Hai request đồng thời có thể cùng kiểm tra “chưa tồn tại”, rồi cả hai cùng thực hiện thao tác.

### 6.1. Tránh race condition giữa hai request trùng

Một cách triển khai cho side effect nằm trong cùng database là:

1. Tạo unique constraint trên phạm vi key.
2. Trong transaction, tạo hoặc khóa bản ghi idempotency.
3. Kiểm tra fingerprint.
4. Nếu đã hoàn tất, trả lại kết quả đã lưu.
5. Nếu là request đầu tiên, áp dụng thay đổi nghiệp vụ và lưu response trong cùng transaction.
6. Commit cả thay đổi nghiệp vụ lẫn kết quả idempotency.

Pseudocode:

```typescript
async function executeTransfer(
  command: TransferCommand,
  key: string,
): Promise<TransferResult> {
  const fingerprint = hash(canonicalize(command));

  return database.transaction(async (tx) => {
    const { record, created } = await tx.idempotency.claimOrGetForUpdate({
      scope: `transfer:${command.accountId}`,
      key,
      fingerprint,
      state: "PROCESSING",
    });

    if (record.fingerprint !== fingerprint) {
      throw new IdempotencyKeyConflict();
    }

    if (record.state === "COMPLETED") {
      return record.response as TransferResult;
    }

    if (!created) {
      throw new IdempotencyOperationInProgress(record.operationId);
    }

    const result = await tx.transfers.apply(command);
    await tx.idempotency.complete(record.id, result);
    return result;
  });
}
```

Đây là pseudocode; `claimOrGetForUpdate` phải được triển khai bằng unique constraint/locking hoặc cơ chế tương đương của database và trả `created=true` chỉ cho request giành được quyền xử lý. Request trùng thấy `COMPLETED` thì replay kết quả; nếu một workflow dài đã commit trạng thái `PROCESSING`, nó nhận operation-in-progress để chờ hoặc truy vấn, không thực hiện side effect lần nữa. Việc áp dụng transfer và lưu response phải thuộc cùng transaction. Không được giả định một lần `SELECT` rồi `INSERT` riêng rẽ là an toàn khi có request đồng thời.

### 6.2. Trạng thái PROCESSING

Nếu thao tác dài, server có thể cần thể hiện trạng thái `PROCESSING`. Request trùng đến trong lúc thao tác đang chạy có thể:

- chờ kết quả của request đầu;
- nhận `202 Accepted` kèm operation ID để truy vấn;
- nhận lỗi retryable kèm hướng dẫn thử lại sau;
- nhận kết quả hiện tại nếu hợp đồng cho phép.

Điều quan trọng là không khởi chạy side effect thứ hai. Trạng thái processing cần có lease/timeout hoặc cơ chế phục hồi nếu worker chết giữa chừng; nếu không, key có thể bị kẹt vô thời hạn.

### 6.3. Lưu kết quả để replay

Để retry nhận được kết quả nhất quán, server thường lưu response đã hoàn tất hoặc một tham chiếu đến kết quả. Hợp đồng cần quy định:

- có replay status code và body ban đầu không;
- header nào được replay;
- dữ liệu nào có thể thay đổi theo thời gian;
- client có thể truy vấn operation bằng key hay operation ID không;
- kết quả được giữ bao lâu.

Không nhất thiết lưu toàn bộ response nếu có thể tái tạo an toàn từ operation record. Nhưng phải bảo đảm lần retry không tạo side effect mới.

## 7. Idempotency qua nhiều dịch vụ

Một transaction database cục bộ không thể tự động bao phủ side effect ở provider bên ngoài. Ví dụ payment service ghi operation vào database rồi gọi cổng thanh toán. Nếu provider đã charge nhưng phản hồi bị mất, local database không thể biết chắc kết quả.

### 7.1. Truyền idempotency key đến downstream

Nếu provider hỗ trợ idempotency key, hãy truyền cùng key hoặc một key dẫn xuất ổn định cho cùng ý định thanh toán. Điều này giúp provider deduplicate request lặp ở ranh giới của họ.

```typescript
await paymentProvider.charge({
  amount: command.amount,
  currency: command.currency,
  customerId: command.customerId,
  idempotencyKey: command.idempotencyKey,
});
```

Không phải provider nào cũng dùng cùng semantics hoặc retention. Cần kiểm tra phạm vi key, thời gian lưu, xử lý payload khác nhau và cách truy vấn trạng thái.

### 7.2. Durable operation record và reconciliation

Với side effect bên ngoài, một workflow có thể:

1. Lưu operation record với trạng thái `PENDING` và idempotency key.
2. Gửi request đến provider bằng key ổn định.
3. Lưu kết quả provider và chuyển trạng thái sang `SUCCEEDED` hoặc `FAILED`.
4. Nếu timeout khiến kết quả chưa rõ, đánh dấu `UNKNOWN`/`RECONCILIATION_REQUIRED`.
5. Truy vấn provider theo operation/reference/key trước khi gửi lại một thao tác có thể tạo charge mới.

Trạng thái `UNKNOWN` có ý nghĩa: hệ thống không có đủ bằng chứng để khẳng định thành công hay thất bại. Không nên ép nó thành `FAILED` chỉ vì client hết thời gian chờ.

### 7.3. Outbox và inbox

Transactional outbox giúp lưu thay đổi nghiệp vụ và thông điệp cần publish trong cùng transaction database. Một publisher nền gửi outbox record đến broker; nếu gửi lại, message ID ổn định giúp consumer nhận diện.

Inbox/deduplication ở consumer giúp ghi nhận message đã xử lý. Nếu consumer cập nhật dữ liệu cục bộ, việc ghi inbox record và side effect cục bộ nên nằm trong cùng transaction.

```mermaid
flowchart TD
    A[Business transaction] --> B[(Business data)]
    A --> C[(Outbox record)]
    C --> D[Outbox publisher]
    D --> E[(Message broker)]
    E --> F[Consumer]
    F --> G[Inbox / dedup record]
    F --> H[(Consumer data)]
```

Outbox/inbox giảm cửa sổ mất message và xử lý trùng trong các ranh giới được kiểm soát. Chúng không tạo ra bảo đảm exactly-once tuyệt đối xuyên mọi hệ thống bên ngoài; consumer và provider vẫn cần idempotency phù hợp.

## 8. At-most-once, at-least-once và effectively-once

Các hệ thống phân tán thường phải lựa chọn hoặc kết hợp các bảo đảm giao nhận:

| Bảo đảm | Ý nghĩa | Đánh đổi |
|---|---|---|
| At-most-once | Một message/operation được thử tối đa một lần | Có thể mất thao tác nếu lỗi xảy ra trước khi hoàn tất |
| At-least-once | Hệ thống tiếp tục giao/thử cho đến khi được xác nhận theo chính sách | Có thể có duplicate; consumer cần idempotent |
| Effectively-once effect | Có thể giao/thử nhiều lần nhưng side effect nghiệp vụ chỉ được ghi nhận một lần trong phạm vi được bảo vệ | Cần deduplication/idempotency, lưu trạng thái và transaction đúng ranh giới |

“Exactly once” thường bị dùng quá rộng. Một broker có thể bảo đảm xử lý exactly-once trong phạm vi transaction hoặc log riêng của nó, nhưng side effect sang database khác, email provider hoặc cổng thanh toán vẫn cần cơ chế riêng. Hãy nêu rõ phạm vi bảo đảm thay vì hứa exactly-once end-to-end.

### 8.1. Retry không tự tạo at-least-once an toàn

Retry làm tăng khả năng một request được thực hiện, nhưng nếu không có deduplication nó có thể tạo nhiều side effect. At-least-once delivery thường đi cùng idempotent consumer hoặc inbox record.

### 8.2. At-most-once cũng có rủi ro mất thao tác

Nếu client không retry sau timeout, thao tác có thể chưa từng đến server. Với một số telemetry hoặc thông báo không quan trọng, bỏ mất có thể chấp nhận. Với thanh toán, đặt hàng hoặc thay đổi quyền truy cập, cần xác định trạng thái và cách đối soát.

## 9. HTTP method và semantics idempotent

HTTP định nghĩa một số method có semantics idempotent:

- `GET` được thiết kế để đọc và không tạo side effect nghiệp vụ.
- `PUT` thường thay thế trạng thái của tài nguyên tại URI; gửi cùng biểu diễn nhiều lần nên có cùng hiệu ứng.
- `DELETE` có semantics idempotent về hiệu ứng cuối: tài nguyên đã xóa thì xóa lại vẫn giữ trạng thái không tồn tại, dù response có thể khác.
- `POST` không mặc nhiên idempotent; server có thể tạo tài nguyên hoặc thực hiện hành động mới mỗi lần.

Đừng suy luận chỉ từ method. Một endpoint `GET` triển khai sai vẫn có thể ghi dữ liệu. Một `POST` có thể trở nên idempotent theo hợp đồng nếu dùng idempotency key và lưu kết quả.

### 9.1. Response không nhất thiết giống nhau

Idempotency nói về hiệu ứng của thao tác, không bắt buộc mọi lần gọi trả cùng status code. Ví dụ, lần `DELETE` đầu có thể trả `204`, lần sau trả `404`, nhưng trạng thái tài nguyên cuối vẫn là đã xóa. Với API idempotency key, server có thể replay chính response đầu để tạo trải nghiệm nhất quán.

### 9.2. Conditional request và optimistic concurrency

Với cập nhật tài nguyên, `ETag`/`If-Match` hoặc version có thể ngăn ghi đè trạng thái mới hơn. Nếu version không khớp, client cần đọc lại và quyết định thay đổi dựa trên trạng thái mới; không retry mù cùng payload cũ.

Idempotency và optimistic concurrency giải quyết hai vấn đề khác nhau:

- Idempotency ngăn cùng một ý định tạo side effect nhiều lần.
- Version/precondition ngăn một cập nhật cũ ghi đè trạng thái đã thay đổi.

## 10. Timeout, cancellation và retry phải phối hợp

Timeout có thể kết thúc việc chờ của caller nhưng không hủy tác vụ server. Cancellation có thể gửi tín hiệu dừng, nhưng không thể đảo ngược side effect đã commit.

Một chính sách cần trả lời:

- Khi hết deadline, có được bắt đầu lần retry mới không?
- Nếu caller hủy, có hủy retry đang chờ và các request tiếp theo không?
- Nếu request đầu đang có kết quả không chắc chắn, retry dùng cùng key hay truy vấn trạng thái trước?
- Nếu server nhận cancellation sau khi đã commit, response/operation state biểu diễn thế nào?
- Công việc nền có tiếp tục khi client disconnect không?

Ví dụ caller có deadline và cancellation:

```typescript
async function callWithDeadline<T>(
  operation: (signal: AbortSignal) => Promise<T>,
  timeoutMs: number,
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    return await operation(controller.signal);
  } finally {
    clearTimeout(timer);
  }
}
```

Đây là ví dụ minh họa ở client. `AbortSignal` chỉ có tác dụng đến mức dependency hỗ trợ cancellation; nếu request đã được server xử lý, abort không tự rollback side effect. Hệ thống vẫn cần idempotency hoặc reconciliation để xử lý kết quả không chắc chắn.

## 11. Ví dụ retry có giới hạn

Một retry policy có thể kết hợp deadline, số attempt tối đa, phân loại lỗi và backoff:

```typescript
type RetryPolicy = Readonly<{
  maxAttempts: number;
  baseDelayMs: number;
  maxDelayMs: number;
}>;

async function retry<T>(
  operation: (attempt: number) => Promise<T>,
  policy: RetryPolicy,
  shouldRetry: (error: unknown) => boolean,
  remainingBudgetMs: () => number,
  sleep: (ms: number) => Promise<void>,
  random: () => number,
): Promise<T> {
  for (let attempt = 1; ; attempt++) {
    try {
      return await operation(attempt);
    } catch (error) {
      if (attempt >= policy.maxAttempts || !shouldRetry(error)) throw error;

      const ceiling = Math.min(
        policy.maxDelayMs,
        policy.baseDelayMs * 2 ** (attempt - 1),
      );
      const delay = Math.floor(random() * ceiling);

      if (delay >= remainingBudgetMs()) throw error;
      await sleep(delay);
    }
  }
}
```

Đây là pseudocode rút gọn. Production implementation còn cần:

- truyền cancellation signal vào operation và sleep;
- xử lý `Retry-After`;
- tính timeout riêng cho từng attempt;
- bảo đảm thao tác có thể retry an toàn;
- phân biệt timeout có kết quả không chắc chắn với lỗi chắc chắn chưa thực hiện;
- ghi nhận attempt, delay và nguyên nhân;
- tránh vượt deadline trong lúc sleep hoặc khi bắt đầu attempt mới.

Retry helper không thể tự quyết định idempotency thay cho hợp đồng nghiệp vụ. Caller phải cung cấp key ổn định hoặc chỉ dùng helper cho thao tác an toàn khi lặp.

## 12. Circuit breaker, bulkhead và rate limiting

Retry không phải công cụ duy nhất để xử lý lỗi mạng. Khi dependency đang lỗi kéo dài, retry liên tục làm tình trạng tệ hơn.

### 12.1. Circuit breaker

Circuit breaker theo dõi lỗi và tạm ngừng gửi request khi dependency có dấu hiệu không khỏe. Các trạng thái thường gặp:

- **Closed:** request được gửi bình thường; lỗi được thống kê.
- **Open:** từ chối hoặc chuyển hướng request trong thời gian nghỉ.
- **Half-open:** cho phép một số request thử để kiểm tra dependency đã phục hồi chưa.

Circuit breaker giúp ngăn request tiếp tục chiếm tài nguyên và giảm tải cho dependency. Nó không thay thế timeout, retry hoặc idempotency.

### 12.2. Bulkhead

Bulkhead giới hạn tài nguyên cho từng dependency hoặc nhóm công việc. Ví dụ, payment provider chỉ được dùng tối đa một số connection/task nhất định để một dependency chậm không chiếm hết tài nguyên của toàn ứng dụng.

### 12.3. Rate limiting

Rate limiting giới hạn tốc độ request. Khi server trả throttling, client nên tôn trọng `Retry-After`, giảm tốc độ và tránh tạo retry storm.

Ba cơ chế này bổ sung cho retry:

| Cơ chế | Mục tiêu |
|---|---|
| Timeout/deadline | Giới hạn thời gian chờ và ngân sách use case |
| Retry/backoff | Thử lại lỗi tạm thời có kiểm soát |
| Idempotency | Ngăn side effect trùng khi cùng ý định được gửi lại |
| Circuit breaker | Ngừng gọi dependency đang lỗi kéo dài |
| Bulkhead | Giới hạn mức tài nguyên một dependency có thể chiếm |
| Rate limiting | Điều tiết tốc độ để tránh quá tải |

## 13. Quan sát timeout, retry và idempotency

Nếu không có telemetry phù hợp, retry có thể che giấu sự cố hoặc tạo tải mà không ai nhận ra.

Nên ghi nhận:

- operation name và dependency/provider;
- operation ID hoặc idempotency key đã được che/mã hóa phù hợp;
- số attempt và loại lỗi;
- timeout phase và thời gian còn lại của deadline;
- backoff delay và `Retry-After`;
- trạng thái idempotency record: new, processing, completed, conflict, unknown;
- kết quả reconciliation;
- latency tổng và latency từng attempt.

Không ghi key bí mật, token, payload thanh toán hoặc dữ liệu cá nhân không cần thiết. Nếu cần tìm kiếm theo key, dùng cách lưu log an toàn và kiểm soát quyền truy cập.

Metrics hữu ích:

- tỷ lệ timeout theo dependency và phase;
- số retry trên mỗi operation;
- retry exhaustion rate;
- số idempotency replay và key conflict;
- số operation ở trạng thái unknown/reconciliation required;
- circuit breaker open duration;
- queue depth và age của công việc đang chờ.

Tránh dùng idempotency key, order ID hoặc request ID làm metric label có cardinality cao. Dùng log/trace cho định danh riêng lẻ, metric cho tổng hợp.

## 14. Kiểm thử an toàn khi lặp qua ranh giới mạng

Kiểm thử happy path không đủ. Cần mô phỏng các tình huống mà request và response có thể mất độc lập.

| Kịch bản | Điều cần xác nhận |
|---|---|
| Request không đến server | Client timeout/retry theo chính sách; không có side effect |
| Server xử lý thành công, response bị mất | Retry cùng key trả lại kết quả cũ, không tạo side effect thứ hai |
| Server lỗi trước side effect | Retry chỉ khi lỗi thuộc nhóm tạm thời và còn ngân sách |
| Server lỗi sau side effect | Client có thể đối soát hoặc replay kết quả bằng key |
| Hai request cùng key đến đồng thời | Chỉ một side effect được ghi nhận; request còn lại chờ/replay/trả trạng thái theo hợp đồng |
| Cùng key, payload khác | Server từ chối với lỗi xung đột |
| Retry vượt deadline | Không bắt đầu attempt mới khi không còn đủ ngân sách |
| `Retry-After` dài hơn deadline | Client dừng theo deadline và trả kết quả rõ |
| Duplicate sau khi record hết hạn | Hành vi phù hợp với retention và rủi ro nghiệp vụ đã công bố |
| Provider trả kết quả không chắc chắn | Operation chuyển sang trạng thái cần đối soát, không charge mù lần nữa |

### 14.1. Kiểm thử response bị mất sau commit

Một test quan trọng nên mô phỏng:

1. Server nhận request với key K.
2. Server ghi side effect và lưu kết quả idempotency.
3. Test làm mất response trước khi client nhận được.
4. Client gửi lại request với cùng key K và cùng payload.
5. Server trả kết quả đã lưu.
6. Test xác nhận chỉ có một side effect.

Đây là tình huống chứng minh cơ chế idempotency hoạt động tại ranh giới thực tế, không chỉ chứng minh key được lưu.

### 14.2. Kiểm thử cạnh tranh

Gửi nhiều request đồng thời cùng key. Xác nhận unique constraint/locking bảo đảm chỉ một request trở thành chủ sở hữu xử lý. Kiểm tra request còn lại không quan sát trạng thái nửa hoàn tất hoặc tạo side effect thứ hai.

### 14.3. Fault injection

Có thể mô phỏng:

- độ trễ mạng tăng;
- connection reset trước và sau khi gửi body;
- response bị drop;
- server trả 429/503;
- worker chết sau commit nhưng trước ack;
- database deadlock hoặc transaction rollback;
- provider đã xử lý nhưng lookup trạng thái tạm thời không khả dụng.

Test nên dùng fake clock, deterministic random và controllable transport để tránh phụ thuộc vào sleep ngẫu nhiên.

## 15. Quy trình thiết kế timeout, retry và idempotency

### Bước 1: Xác định side effect và mức độ quan trọng

Ghi rõ thao tác chỉ đọc, cập nhật trạng thái hay tạo tác dụng phụ bên ngoài. Đánh giá hậu quả khi thao tác bị lặp hoặc bị mất.

### Bước 2: Định nghĩa hợp đồng kết quả

Nêu rõ khi nào thao tác được xem là hoàn tất, lỗi nào có thể xảy ra và trường hợp nào kết quả chưa xác định.

### Bước 3: Thiết lập deadline tổng thể

Chọn ngân sách theo SLO và truyền thời gian còn lại qua các hop. Đặt timeout phù hợp cho connect, write, read và từng attempt.

### Bước 4: Phân loại retry

Chỉ retry lỗi được xem là tạm thời. Xác định rõ lỗi nào chứng minh request chưa thực hiện và lỗi nào có thể xảy ra sau side effect.

### Bước 5: Thiết kế idempotency

Chọn key ổn định theo ý định nghiệp vụ, phạm vi duy nhất, fingerprint payload, trạng thái processing/completed và retention.

### Bước 6: Bảo vệ xử lý đồng thời

Dùng unique constraint, transaction, lock hoặc compare-and-set để request trùng không cùng thực hiện side effect. Kiểm tra trạng thái đang xử lý và phục hồi khi worker chết.

### Bước 7: Chọn backoff và retry budget

Giới hạn attempt, dùng exponential backoff với jitter, tôn trọng `Retry-After` và không vượt deadline. Tránh retry độc lập ở nhiều tầng.

### Bước 8: Thiết kế reconciliation cho kết quả không chắc chắn

Với provider bên ngoài, dùng operation record, idempotency key downstream, status query hoặc quy trình đối soát. Không đổi `UNKNOWN` thành `FAILED` chỉ vì timeout.

### Bước 9: Kiểm soát tải và tài nguyên

Dùng circuit breaker, bulkhead, rate limit và concurrency limit khi cần. Đảm bảo timeout/cancellation giải phóng tài nguyên ở mức có thể.

### Bước 10: Kiểm thử và quan sát

Test response loss, duplicate, concurrency, timeout, retry exhaustion và partial failure. Theo dõi retry rate, timeout, unknown operations và idempotency conflict trong production.

## 16. Những sai lầm thường gặp

- **Retry ngay sau mọi timeout:** server có thể đã thực hiện side effect; request lặp có thể tạo giao dịch thứ hai.
- **Tạo idempotency key mới mỗi lần retry:** server xem mỗi lần là ý định khác nhau và không thể deduplicate.
- **Chỉ lưu key trong cache không nguyên tử:** hai request đồng thời có thể cùng vượt qua bước kiểm tra và thực hiện side effect.
- **Không ràng buộc key với payload:** cùng key nhưng payload khác có thể nhận nhầm kết quả hoặc gây sai lệch dữ liệu.
- **Đặt timeout riêng ở từng tầng mà không có deadline chung:** tổng thời gian vượt ngân sách caller.
- **Retry ở nhiều tầng:** số lần gọi thực tế tăng theo cấp số nhân và làm dependency quá tải.
- **Không dùng jitter:** nhiều client cùng retry theo nhịp cố định.
- **Retry lỗi nghiệp vụ hoặc validation:** lãng phí tài nguyên và có thể tạo tải không cần thiết.
- **Cho rằng cancellation đảo ngược thao tác:** side effect đã commit không tự biến mất khi client abort.
- **Hứa exactly-once end-to-end:** broker, database và provider bên ngoài có ranh giới transaction khác nhau.
- **Xóa idempotency record quá sớm:** retry đến muộn có thể tạo lại side effect.
- **Coi timeout là thất bại chắc chắn:** bỏ qua trạng thái unknown và không đối soát.
- **Không kiểm thử response loss sau commit:** chỉ test duplicate request trước xử lý nên bỏ sót tình huống nguy hiểm nhất.

## 17. Checklist tự đánh giá

- [ ] Hợp đồng đã phân biệt timeout trước khi gửi với timeout sau khi request có thể đã được thực hiện chưa?
- [ ] Có timeout riêng cho connect/write/read và deadline tổng thể không?
- [ ] Deadline được truyền qua các hop mà không cộng lại ngân sách mới không?
- [ ] Timeout được chọn dựa trên SLO và phân bố latency không?
- [ ] Retry chỉ áp dụng cho lỗi phù hợp và thao tác an toàn khi lặp không?
- [ ] Có giới hạn attempt, exponential backoff, jitter và retry budget không?
- [ ] Có tôn trọng `Retry-After` và tránh retry ở nhiều tầng không?
- [ ] Idempotency key có ổn định cho cùng một ý định nghiệp vụ không?
- [ ] Key có phạm vi rõ, fingerprint payload và retention phù hợp không?
- [ ] Việc lưu key, side effect và kết quả có nguyên tử ở ranh giới database được bảo vệ không?
- [ ] Request trùng đồng thời có được xử lý an toàn không?
- [ ] Side effect bên ngoài có downstream idempotency hoặc reconciliation không?
- [ ] Hệ thống có trạng thái `UNKNOWN` cho kết quả chưa xác định không?
- [ ] Cancellation, circuit breaker, bulkhead và rate limiting có semantics rõ không?
- [ ] Test bao phủ response loss sau commit, duplicate, concurrency, timeout và retry exhaustion chưa?

Qua ranh giới mạng, timeout chỉ cho biết caller chưa nhận được kết quả đúng hạn; nó không chứng minh side effect chưa xảy ra. Hãy truyền deadline tổng thể, retry có phân loại và giới hạn, đồng thời dùng idempotency key ổn định để cùng một ý định không tạo hiệu ứng nghiệp vụ lặp. Với kết quả không chắc chắn, lưu operation state và đối soát trước khi tạo tác dụng phụ mới. Thiết kế này giúp các service có thể retry khi cần mà vẫn giữ hợp đồng cộng tác an toàn và dễ dự đoán.
