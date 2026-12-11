# Phân biệt phụ thuộc về thứ tự với phụ thuộc vào thời gian thực

Một worker phải kết nối database trước khi đọc dữ liệu. Một reservation phải được xác nhận trước khi hết hạn. Cả hai tình huống đều liên quan đến thời gian, nhưng chúng tạo ra hai loại phụ thuộc khác nhau.

**Phụ thuộc về thứ tự (ordering dependency)** xảy ra khi một thao tác chỉ hợp lệ sau khi một thao tác khác đã hoàn tất hoặc hệ thống đã đạt một trạng thái nhất định. Điều quan trọng là quan hệ trước–sau, không phải phải chờ bao lâu.

**Phụ thuộc vào thời gian thực (timing dependency)** xảy ra khi tính đúng đắn còn phụ thuộc vào một mốc thời gian, khoảng thời lượng, deadline, thời hạn hiệu lực hoặc nhịp thực thi. Một thao tác có thể đúng thứ tự nhưng vẫn thất bại nếu thực hiện quá muộn hoặc quá sớm.

Trong thiết kế liên kết lỏng, cần phân biệt hai loại này để chọn cách xử lý phù hợp. Phụ thuộc thứ tự thường cần mô hình trạng thái, hợp đồng readiness và điều phối rõ ràng. Phụ thuộc thời gian cần quy định deadline, clock, timeout, expiry, retry hoặc freshness. Dùng một khoảng chờ cố định để xử lý cả hai thường tạo ra coupling mong manh.

## 1. Hai loại phụ thuộc trả lời hai câu hỏi khác nhau

Hãy xem hai ví dụ:

- Ứng dụng phải nạp cấu hình trước khi khởi động worker. Worker chạy ngay sau khi cấu hình sẵn sàng hay sau một phút đều được; miễn là cấu hình đã được nạp thành công.
- Một reservation chỉ có hiệu lực trong 10 phút. Xác nhận sau thời hạn đó không còn hợp lệ, dù mọi bước trước đó đã hoàn tất đúng thứ tự.

Ví dụ thứ nhất là phụ thuộc thứ tự. Ví dụ thứ hai là phụ thuộc thời gian.

| Tiêu chí | Phụ thuộc về thứ tự | Phụ thuộc vào thời gian thực |
|---|---|---|
| Câu hỏi chính | Việc nào phải xảy ra trước việc nào? | Việc đó phải xảy ra vào lúc nào hoặc trong bao lâu? |
| Điều kiện hợp lệ | Một trạng thái hoặc bước trước đã hoàn tất | Mốc thời gian, deadline, khoảng thời lượng hoặc tần suất được đáp ứng |
| Ví dụ | Kết nối database trước khi truy vấn | Hoàn tất thanh toán trước khi reservation hết hạn |
| Lỗi thường gặp | Gọi thao tác khi dependency chưa sẵn sàng | Quá hạn, token hết hiệu lực, retry quá sớm |
| Cách biểu đạt | Trạng thái, readiness, workflow, quan hệ trước–sau | Deadline, expiry, clock, timeout, rate limit |
| Cách kiểm thử | Đảo thứ tự hoặc bỏ qua bước chuẩn bị | Điều khiển clock và tiến thời gian qua các mốc |

Hai loại có thể cùng xuất hiện trong một quy trình. Ví dụ, phải giữ hàng trước khi thanh toán (phụ thuộc thứ tự), và thanh toán phải hoàn tất trước khi reservation hết hạn (phụ thuộc thời gian). Hợp đồng nên thể hiện cả hai thay vì gộp chúng thành một câu mơ hồ như “thực hiện nhanh sau khi giữ hàng”.

Trong một số tài liệu, thuật ngữ temporal coupling được dùng theo nghĩa rộng cho mọi phụ thuộc vào trình tự hoặc thời điểm. Bài học này tách riêng quan hệ thứ tự và ràng buộc thời gian thực để việc phân tích và kiểm thử chính xác hơn.

## 2. Phụ thuộc thứ tự: điều kiện là trạng thái đã đạt được

Một thao tác phụ thuộc thứ tự khi nó cần kết quả hoặc trạng thái do thao tác trước tạo ra.

Ví dụ, một worker cần database đã kết nối và schema đã sẵn sàng:

~~~ts
async function startApplication(): Promise<void> {
  await database.connect();
  await database.migrate();

  await reportWorker.start();
  await httpServer.listen(8080);
}
~~~

reportWorker.start() chỉ được gọi sau khi connect() và migrate() hoàn tất. Quan hệ này đúng dù database khởi động mất 100 mili giây hay 20 giây. Không có yêu cầu rằng worker phải đợi đúng một khoảng thời gian; nó cần một điều kiện cụ thể: database sẵn sàng.

Nếu bỏ await, hoặc gọi các bước song song mà không xét quan hệ phụ thuộc, worker có thể truy vấn trước khi schema được tạo:

~~~ts
async function startApplication(): Promise<void> {
  void database.connect();
  void database.migrate();

  await reportWorker.start();
}
~~~

Đoạn mã này không bảo đảm thứ tự. Nó chỉ khởi chạy các thao tác rồi tiếp tục. Việc ứng dụng đôi khi chạy được có thể là do môi trường phát triển khởi động nhanh hoặc database đã có sẵn schema.

### Biểu diễn thứ tự bằng hợp đồng rõ ràng

Hãy làm cho trạng thái sẵn sàng trở thành một phần của API:

~~~ts
interface StartableService {
  start(): Promise<void>;
}
~~~

Hợp đồng của start() cần nói rõ Promise chỉ hoàn tất khi thành phần có thể nhận công việc. Nếu start() chỉ gửi yêu cầu khởi động nền rồi trả về ngay, consumer vẫn cần một hợp đồng readiness riêng:

~~~ts
interface BackgroundWorker {
  start(): Promise<void>;
  ready(): Promise<void>;
}
~~~

Consumer chờ điều kiện thực sự cần:

~~~ts
await worker.start();
await worker.ready();
await scheduler.start();
~~~

Như vậy, quan hệ thứ tự được biểu diễn bằng kết quả hoàn tất hoặc readiness, không dựa vào phỏng đoán về tốc độ khởi động.

## 3. Khoảng chờ cố định không chứng minh thứ tự đã đúng

Một cách xử lý thường thấy là chờ một khoảng thời gian rồi tiếp tục:

~~~ts
await database.connect();
await new Promise(resolve => setTimeout(resolve, 1000));
await reportWorker.start();
~~~

Một giây không chứng minh database hoặc một dịch vụ nền đã sẵn sàng. Nếu dịch vụ khởi động trong 100 mili giây, ứng dụng lãng phí thời gian. Nếu nó cần 2 giây, lỗi vẫn xảy ra. Kết quả phụ thuộc vào tải máy, mạng, môi trường và lịch thực thi.

Cần phân biệt:

- **Chờ trạng thái:** tiếp tục khi điều kiện cần đã được xác nhận.
- **Chờ thời lượng:** tiếp tục sau khi một khoảng thời gian trôi qua, bất kể trạng thái thực tế.

Chờ thời lượng là đúng khi thời gian trôi qua chính là yêu cầu nghiệp vụ hoặc kỹ thuật, chẳng hạn chờ trước lần retry theo backoff. Nó không phải cách đáng tin cậy để thay thế readiness.

Nếu không thể có tín hiệu readiness trực tiếp, có thể dùng health check hoặc polling có giới hạn để kiểm tra điều kiện cụ thể. Khi đó, consumer vẫn kiểm tra trạng thái, đồng thời cần có deadline và chính sách xử lý khi trạng thái không bao giờ đạt được.

## 4. Phụ thuộc thời gian thực: điều kiện là một mốc hoặc khoảng thời gian

Một thao tác có phụ thuộc thời gian khi kết quả đúng hay sai dựa vào thời điểm thực hiện, thời gian đã trôi qua hoặc thời hạn hiệu lực.

Các trường hợp thường gặp:

- Reservation hết hạn sau một khoảng thời gian.
- Token xác thực chỉ hợp lệ đến một thời điểm.
- Yêu cầu phải hoàn thành trước deadline.
- Một API giới hạn số lần gọi trong một phút.
- Cache chỉ được coi là đủ mới trong một khoảng TTL.
- Retry cần chờ backoff trước khi thử lại.
- Một phiên làm việc tự hết hạn nếu không có hoạt động.
- Hệ thống điều khiển phải phản hồi trong một giới hạn thời gian.

Ví dụ, hợp đồng reservation có thể quy định:

~~~ts
type Reservation = Readonly<{
  id: string;
  orderId: string;
  expiresAtEpochMs: number;
}>;

interface ReservationService {
  confirm(reservationId: string): Promise<void>;
}
~~~

confirm() chỉ hợp lệ khi reservation chưa hết hạn. Owner của reservation phải xác định thời điểm hết hạn và kiểm tra tại nơi có thẩm quyền khi xác nhận.

Điều kiện này khác với việc gọi confirm() sau reserve(). Dù thứ tự đã đúng, consumer vẫn có thể xác nhận quá muộn.

## 5. Một quy trình có thể chứa cả thứ tự lẫn deadline

Xét quy trình đặt hàng:

1. Tạo đơn ở trạng thái chờ.
2. Giữ hàng trong Inventory.
3. Thu tiền qua Payment.
4. Xác nhận đơn.
5. Nếu thanh toán bị từ chối, giải phóng hàng.

Quan hệ thứ tự:
- Không thể xác nhận đơn trước khi giữ hàng thành công.
- Không thể đánh dấu đã thanh toán trước khi nhận kết quả thanh toán hợp lệ.
- Nếu từ chối thanh toán, cần yêu cầu giải phóng reservation.

Ràng buộc thời gian:
- Reservation chỉ có hiệu lực trong một khoảng thời gian.
- Cổng thanh toán có deadline phản hồi.
- Một yêu cầu retry phải tuân theo backoff.
- Kết quả từ một callback có thể đến sau khi quy trình đã chuyển sang trạng thái khác.

Sơ đồ:

~~~text
ORDER_CREATED
     |
     v
INVENTORY_RESERVED --------- reservation expiresAt
     |
     v
PAYMENT_REQUESTED
     |
     +---- accepted before expiry ----> ORDER_CONFIRMED
     |
     +---- declined ------------------> RELEASE_REQUESTED
     |
     +---- pending/timeout -----------> CHECK_PAYMENT_STATUS
~~~

Nếu chỉ mô hình hóa trình tự, hệ thống có thể bỏ qua hạn reservation. Nếu chỉ kiểm tra thời gian, hệ thống có thể xác nhận đơn khi chưa có reservation. Cần kiểm tra cả trạng thái và deadline.

## 6. Nhận diện phụ thuộc thứ tự bị ẩn

Phụ thuộc thứ tự thường bị che giấu trong cách khởi tạo, cách gọi API hoặc một chuỗi thao tác được ghi nhớ bởi người phát triển.

Một số dấu hiệu:

**Phương thức chỉ hoạt động sau một lời gọi khác.** Ví dụ send() chỉ hợp lệ sau connect(), commit() chỉ hợp lệ sau begin() hoặc publish() chỉ hoạt động sau initialize().

**Consumer phải nhớ trình tự đặc biệt.** Tài liệu hướng dẫn yêu cầu “gọi A trước B rồi mới gọi C”, nhưng API không thể hiện hoặc kiểm tra trạng thái đó.

**Có cờ isReady được chia sẻ.** Nhiều nơi đọc và cập nhật cờ mà không có quy tắc đồng bộ hoặc tín hiệu hoàn tất đáng tin cậy.

**Test phải thêm sleep để tránh lỗi.** Nếu test chỉ ổn định sau khi chờ 500 ms, có thể hệ thống đang dựa vào một bước chuẩn bị chưa được chờ rõ ràng.

**Lỗi phụ thuộc tốc độ máy.** Chạy trên máy phát triển thành công nhưng CI hoặc production thất bại vì một thành phần chưa hoàn tất bước trước.

**Có lời gọi fire-and-forget trước thao tác cần kết quả.** Promise bị bỏ qua hoặc task chạy nền không được theo dõi, khiến consumer không biết lúc nào có thể tiếp tục.

Khi thấy các dấu hiệu này, hãy tìm trạng thái hoặc kết quả cụ thể mà thao tác sau cần. Sau đó biểu diễn nó bằng Promise readiness, state machine, event, transaction hoặc API có trạng thái rõ ràng.

## 7. Nhận diện phụ thuộc vào thời gian thực bị ẩn

Timing dependency thường xuất hiện khi mã dựa vào đồng hồ, bộ hẹn giờ, thời hạn hoặc giả định về tốc độ xử lý.

Một số dấu hiệu:

- Dùng setTimeout hoặc sleep để “đợi hệ thống ổn định”.
- So sánh trực tiếp Date.now() ở nhiều module với các ngưỡng khác nhau.
- Mỗi consumer tự tính TTL hoặc expiry theo cách riêng.
- Retry cố định mà không phân biệt lỗi tạm thời và lỗi nghiệp vụ.
- Test thất bại ngẫu nhiên do thời gian chạy hoặc scheduler.
- Dùng timestamp từ nhiều máy như thể chúng luôn đồng bộ tuyệt đối.
- Giả định một API sẽ phản hồi trong một khoảng thời gian mà không có timeout hoặc hợp đồng deadline.
- Dựa vào thời gian cache hoặc dữ liệu gần nhất nhưng không kiểm tra độ mới.

Cần xác định thời gian là một phần của nghiệp vụ hay chỉ là chi tiết triển khai. Ví dụ, “reservation hết hạn sau 10 phút” là quy tắc nghiệp vụ; “đợi 10 giây để database khởi động” thường là một cách triển khai mong manh cho điều kiện readiness.

## 8. Phân biệt timeout với deadline và hủy thao tác

Các khái niệm này liên quan nhưng không đồng nghĩa:

- **Timeout:** giới hạn thời gian chờ mà một caller sẵn sàng đợi kết quả.
- **Deadline:** thời điểm cuối cùng mà một thao tác hoặc quy trình được phép hoàn tất.
- **Cancellation:** yêu cầu dừng công việc đang thực hiện.
- **Expiry:** thời điểm một tài nguyên, token hoặc reservation không còn hiệu lực.

Ví dụ, client chờ thanh toán tối đa 5 giây rồi timeout. Điều đó không chứng minh giao dịch đã thất bại. Provider có thể đã xử lý giao dịch, nhưng phản hồi bị chậm hoặc mất trên mạng. Consumer không nên tự tạo một giao dịch mới như thể lần đầu chắc chắn chưa xảy ra.

Một hợp đồng tốt cần nêu:
- Timeout chỉ dừng việc chờ hay cũng yêu cầu provider hủy công việc?
- Provider có hỗ trợ cancellation không?
- Nếu kết quả chưa xác định, consumer tra cứu trạng thái bằng mã nào?
- Retry có dùng cùng idempotency key không?
- Deadline được tính từ lúc nào và do bên nào quyết định?

Ví dụ wrapper timeout với AbortSignal:

~~~ts
async function callWithTimeout<T>(
  operation: (signal: AbortSignal) => Promise<T>,
  timeoutMs: number
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    return await operation(controller.signal);
  } finally {
    clearTimeout(timer);
  }
}
~~~

Đoạn mã yêu cầu operation hỗ trợ AbortSignal. Nếu provider bỏ qua signal, thao tác có thể vẫn tiếp tục sau khi caller ngừng chờ. Với tác dụng phụ như thanh toán hoặc gửi thông điệp, cần xử lý kết quả chưa xác định và tính lặp an toàn.

## 9. Dùng clock được tiêm thay vì đọc thời gian tùy tiện

Nếu logic nghiệp vụ phụ thuộc vào thời gian, việc gọi trực tiếp Date.now() ở nhiều nơi làm khó kiểm thử và có thể khiến các thành phần diễn giải thời điểm khác nhau. Có thể tiêm một abstraction clock:

~~~ts
interface Clock {
  nowEpochMs(): number;
}

class SystemClock implements Clock {
  nowEpochMs(): number {
    return Date.now();
  }
}

class ReservationPolicy {
  constructor(private readonly clock: Clock) {}

  isExpired(expiresAtEpochMs: number): boolean {
    return this.clock.nowEpochMs() >= expiresAtEpochMs;
  }
}
~~~

Trong production, composition root cung cấp SystemClock. Trong test, có thể dùng clock giả và điều khiển thời gian:

~~~ts
class FakeClock implements Clock {
  constructor(private currentTime: number) {}

  nowEpochMs(): number {
    return this.currentTime;
  }

  advanceBy(milliseconds: number): void {
    this.currentTime += milliseconds;
  }
}
~~~

Kiểm thử:

~~~ts
const clock = new FakeClock(1_000);
const policy = new ReservationPolicy(clock);

expect(policy.isExpired(2_000)).toBe(false);

clock.advanceBy(1_000);

expect(policy.isExpired(2_000)).toBe(true);
~~~

Clock được tiêm giúp kiểm thử các mốc trước hạn, đúng hạn và sau hạn mà không phải chờ thời gian thực. Nó cũng làm rõ thành phần nào chịu trách nhiệm diễn giải thời gian.

Đối với đo thời lượng trong một tiến trình, nên dùng đồng hồ monotonic thay vì đồng hồ lịch có thể bị chỉnh bởi NTP hoặc người vận hành. Đồng hồ lịch (wall clock) phù hợp cho thời điểm nghiệp vụ như ngày hết hạn; đồng hồ monotonic phù hợp đo thời gian đã trôi qua. Không nên dùng timestamp lịch để đo elapsed time nếu hệ thống có thể điều chỉnh đồng hồ.

## 10. Thời gian trong hệ thống phân tán

Trong hệ thống có nhiều máy, đồng hồ của các node có thể lệch nhau. Một máy có thể cho rằng token còn hạn trong khi máy khác đã coi token hết hạn. Timestamp sự kiện cũng có thể không phản ánh chính xác thứ tự nhân quả nếu đồng hồ không đồng bộ.

Các nguyên tắc hữu ích:

- Để owner có thẩm quyền quyết định expiry hoặc trạng thái cuối cùng kiểm tra điều kiện thời gian.
- Truyền deadline hoặc thời điểm hết hạn rõ trong hợp đồng khi consumer cần biết.
- Dùng UTC hoặc epoch cho mốc thời gian trao đổi; lưu múi giờ nghiệp vụ riêng nếu cần quy tắc lịch địa phương.
- Không dựa vào thứ tự timestamp của các máy khác nhau như một bằng chứng tuyệt đối về thứ tự sự kiện.
- Dùng version, sequence number hoặc cơ chế đồng bộ phù hợp khi thứ tự nhân quả quan trọng.
- Với lease phân tán, cân nhắc token fencing hoặc version để ngăn chủ thể đã hết lease tiếp tục ghi dữ liệu.
- Xử lý callback và message đến trễ bằng cách kiểm tra trạng thái hiện tại, idempotency và correlation ID.

Ví dụ, một worker nhận lease để xử lý job trong 30 giây. Sau khi lease hết hạn, worker khác có thể được cấp quyền xử lý. Worker cũ có thể vẫn chạy do pause hoặc mạng chậm. Chỉ kiểm tra đồng hồ cục bộ không đủ để bảo vệ dữ liệu; hệ thống cần owner xác nhận lease và có thể dùng fencing token tăng dần để từ chối thao tác từ worker cũ.

## 11. Retry và backoff: thời gian là chính sách, không phải phỏng đoán

Retry thường cần một khoảng chờ. Đây là timing dependency có chủ đích nếu chính sách được công bố.

Ví dụ backoff tăng dần:

~~~ts
function retryDelayMs(attempt: number): number {
  const baseDelay = 250;
  const maximumDelay = 10_000;
  return Math.min(baseDelay * 2 ** attempt, maximumDelay);
}
~~~

Trong hệ thống thật, có thể thêm jitter để nhiều client không retry cùng một lúc. Cần giới hạn số lần thử, tổng thời gian và loại lỗi được retry.

Không nên retry:
- Lỗi đầu vào hoặc lỗi nghiệp vụ không thể khắc phục bằng chờ.
- Thao tác không idempotent khi kết quả lần trước chưa xác định.
- Vượt quá deadline của yêu cầu.
- Khi retry có thể gây tải lớn hơn cho hệ thống đang quá tải.

Retry policy nên được đặt tại thành phần sở hữu giao tiếp hoặc workflow, không để mỗi consumer tự tạo một khoảng chờ khác nhau. Nếu retry là một phần hợp đồng, cần mô tả số lần, khoảng chờ, jitter, deadline và cách xử lý khi hết lượt.

## 12. Kiểm thử phụ thuộc thứ tự và phụ thuộc thời gian riêng biệt

Một bộ kiểm thử có thể thất bại nếu trộn lẫn hai loại điều kiện. Hãy thiết kế test để xác nhận đúng nguyên nhân.

### Kiểm thử thứ tự

- Gọi thao tác sau trước khi dependency sẵn sàng và xác nhận nó bị từ chối hoặc chưa thể chạy.
- Xác nhận start() hoặc ready() chỉ hoàn tất khi trạng thái thực sự sẵn sàng.
- Đảo thứ tự khởi tạo để phát hiện phụ thuộc ngầm.
- Xác nhận bước sau chỉ chạy sau khi bước trước trả kết quả thành công.
- Kiểm tra lỗi ở bước chuẩn bị không để worker chạy trong trạng thái dở dang.

### Kiểm thử thời gian

- Kiểm tra ngay trước deadline.
- Kiểm tra đúng tại deadline theo quy tắc inclusive/exclusive đã công bố.
- Kiểm tra ngay sau deadline.
- Điều khiển clock giả thay vì chờ thật.
- Kiểm tra timeout và cancellation riêng biệt.
- Kiểm tra retry/backoff và tổng thời gian tối đa.
- Kiểm tra dữ liệu cache quá hạn hoặc lease hết hiệu lực.

Ví dụ kiểm thử thứ tự:

~~~ts
it("starts the worker only after the database is ready", async () => {
  const calls: string[] = [];

  const database = {
    async connect() {
      calls.push("database-ready");
    }
  };

  const worker = {
    async start() {
      calls.push("worker-started");
    }
  };

  await database.connect();
  await worker.start();

  expect(calls).toEqual([
    "database-ready",
    "worker-started"
  ]);
});
~~~

Ví dụ kiểm thử thời gian nên dùng FakeClock để tiến thời gian có kiểm soát, như ví dụ ReservationPolicy ở trên. Không cần sleep(1000) để chờ test đi qua deadline.

## 13. Thiết kế giảm coupling thời gian

Có thể giảm phụ thuộc ngầm bằng một số cách:

**Biểu diễn trạng thái rõ ràng.** Thay vì yêu cầu consumer nhớ rằng phải gọi initialize() trước, cung cấp một Promise readiness hoặc API chỉ khả dụng sau khi trạng thái đã sẵn sàng.

**Dùng orchestration có chủ đích.** Application service hoặc workflow coordinator điều phối các bước theo quan hệ trước–sau. Không để thứ tự bị rải rác trong nhiều callback.

**Công bố deadline và expiry.** Đưa mốc thời gian vào command hoặc kết quả khi nó ảnh hưởng đến quyết định của consumer. Ghi rõ nguồn thời gian và quy tắc tại biên.

**Tiêm clock và scheduler.** Logic nghiệp vụ không đọc đồng hồ toàn cục hoặc tự tạo timer tùy tiện. Clock và scheduler có thể được thay trong kiểm thử.

**Dùng event hoặc queue khi phù hợp.** Consumer đăng ký nhận sự kiện readiness hoặc xử lý message thay vì polling liên tục hoặc chờ một khoảng cố định. Event cần có hợp đồng về trùng lặp, thứ tự và độ trễ.

**Thiết kế thao tác idempotent.** Khi retry hoặc message đến trễ, thao tác lặp không tạo tác dụng phụ ngoài dự kiến.

**Giữ quyền quyết định tại owner.** Provider sở hữu reservation, token hoặc lease phải kiểm tra hiệu lực cuối cùng. Consumer không tự suy luận từ một snapshot cũ rằng tài nguyên vẫn còn hợp lệ.

Không phải mọi timing dependency đều có thể loại bỏ. Một deadline thanh toán hoặc thời hạn token là yêu cầu thật. Mục tiêu là làm nó tường minh, có chủ sở hữu và có thể kiểm thử, thay vì để các module dựa vào giả định không được công bố.

## 14. Ví dụ tổng hợp: cache phải sẵn sàng và dữ liệu phải còn mới

Một API cần cache đã nạp trước khi phục vụ request. Đây là phụ thuộc thứ tự: cache phải đạt trạng thái ready trước khi API nhận lưu lượng.

Dữ liệu trong cache cũng chỉ được coi là đủ mới trong 60 giây. Đây là phụ thuộc thời gian: consumer cần biết thời điểm snapshot được làm mới.

Hai hợp đồng có thể được tách:

~~~ts
type CacheSnapshot = Readonly<{
  values: Readonly<Record<string, string>>;
  loadedAtEpochMs: number;
}>;

interface CacheLifecycle {
  start(): Promise<void>;
  ready(): Promise<void>;
}

interface CacheQueries {
  getSnapshot(): CacheSnapshot;
}

interface Clock {
  nowEpochMs(): number;
}
~~~

Điểm khởi động bảo đảm thứ tự:

~~~ts
await cache.start();
await cache.ready();
await apiServer.listen(8080);
~~~

Consumer kiểm tra độ mới:

~~~ts
function isFresh(
  snapshot: CacheSnapshot,
  clock: Clock,
  maxAgeMs: number
): boolean {
  const age = clock.nowEpochMs() - snapshot.loadedAtEpochMs;
  return age >= 0 && age <= maxAgeMs;
}
~~~

Ở đây, API không cần đợi một khoảng cố định sau khi cache khởi động. Nó chờ tín hiệu ready. Khi đọc dữ liệu, nó đánh giá độ mới theo timestamp và chính sách TTL. Nếu cache không đủ mới, hệ thống có thể làm mới, đọc nguồn có thẩm quyền hoặc trả trạng thái phù hợp theo hợp đồng.

Ví dụ này cho thấy hai loại phụ thuộc có thể được mô hình hóa riêng: readiness quyết định **khi nào được bắt đầu**, còn freshness quyết định **dữ liệu có còn phù hợp tại thời điểm sử dụng hay không**.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng sleep để thay readiness | Chạy nhanh thì lãng phí, chạy chậm vẫn lỗi | Chờ trạng thái hoặc Promise readiness |
| Nghĩ đúng thứ tự là đủ | Có thể vẫn vi phạm expiry hoặc deadline | Kiểm tra cả trạng thái và mốc thời gian |
| Nghĩ timeout đồng nghĩa thao tác thất bại | Có thể retry một thao tác đã hoàn tất | Tra cứu trạng thái và dùng idempotency |
| Dùng wall clock để đo thời lượng | Đồng hồ bị chỉnh có thể làm sai phép đo | Dùng monotonic clock cho elapsed time |
| Mỗi module tự tính TTL | Quy tắc hết hạn không nhất quán | Đặt chính sách và nguồn thời gian tại owner |
| Dùng timestamp node làm thứ tự tuyệt đối | Clock skew làm sai suy luận nhân quả | Dùng sequence/version hoặc cơ chế phối hợp |
| Retry mọi lỗi theo cùng khoảng chờ | Tăng tải và lặp tác dụng phụ | Phân loại lỗi, backoff, jitter và deadline |
| Test bằng thời gian thực | Test chậm và không ổn định | Tiêm FakeClock và scheduler giả |
| Bỏ qua kết quả đến trễ | Trạng thái cũ ghi đè trạng thái mới | Kiểm tra version, correlation và state hiện tại |

## 16. Checklist review

Khi một thành phần phụ thuộc vào một bước trước hoặc một mốc thời gian, hãy hỏi:

- [ ] Điều kiện là phải hoàn thành bước trước hay phải đáp ứng một thời hạn?
- [ ] Nếu chỉ cần thứ tự, trạng thái hoặc readiness có được biểu diễn rõ không?
- [ ] API có trả về khi công việc thực sự sẵn sàng hay chỉ khi đã khởi chạy nền?
- [ ] Có khoảng chờ cố định nào đang thay thế một tín hiệu readiness không?
- [ ] Deadline, expiry, TTL hoặc freshness có được định nghĩa và có chủ sở hữu không?
- [ ] Timeout có bị nhầm với cancellation hoặc kết quả thất bại không?
- [ ] Có xử lý request lặp, callback đến trễ và kết quả chưa xác định không?
- [ ] Wall clock hay monotonic clock phù hợp với phép tính?
- [ ] Hệ thống phân tán có xem xét clock skew và quyền quyết định của owner không?
- [ ] Test có thể điều khiển thứ tự và thời gian độc lập không?
- [ ] Retry có giới hạn, backoff và deadline rõ ràng không?

## Kết luận

Phụ thuộc về thứ tự quy định một bước phải xảy ra sau khi trạng thái hoặc công việc trước đã hoàn tất. Phụ thuộc vào thời gian thực quy định thao tác phải đáp ứng một mốc, thời lượng, deadline, expiry hoặc tần suất. Một quy trình có thể cần cả hai: đúng thứ tự nhưng vẫn quá hạn, hoặc còn thời gian nhưng chưa đạt trạng thái sẵn sàng. Hãy biểu diễn thứ tự bằng readiness, state machine và orchestration; biểu diễn thời gian bằng deadline, clock, timeout, expiry và retry policy có chủ sở hữu. Tránh dùng sleep cố định để che giấu trạng thái chưa rõ, tiêm clock để kiểm thử xác định và kiểm tra cả hai chiều riêng biệt. Cách làm này giúp giảm coupling ngầm vào tốc độ môi trường và làm hợp đồng cộng tác dễ hiểu, dự đoán và thay thế hơn.
