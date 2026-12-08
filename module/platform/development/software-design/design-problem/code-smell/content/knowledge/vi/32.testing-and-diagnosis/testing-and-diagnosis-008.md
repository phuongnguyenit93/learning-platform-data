# Tạo điểm kiểm soát phụ thuộc để kiểm thử thời gian, I/O và nguồn dữ liệu

Một hàm có thể đúng khi đọc bằng mắt nhưng rất khó kiểm thử nếu nó tự gọi Date.now(), tự mở kết nối database, đọc file trực tiếp và gửi HTTP ngay bên trong cùng một method. Test khi đó phải chờ thời gian thật, phụ thuộc môi trường, chạm dịch vụ ngoài hoặc dựng một hệ thống lớn chỉ để kiểm tra một quy tắc nhỏ. Kết quả thường là test chậm, chập chờn và khó xác định lỗi nằm ở đâu.

Cách giải quyết là tạo **điểm kiểm soát phụ thuộc** (dependency seam): một ranh giới rõ nơi code nhận thời gian, I/O hoặc dữ liệu từ bên ngoài. Trong production, điểm đó được nối với đồng hồ hệ thống, database hoặc provider thật. Trong test, ta thay bằng đồng hồ giả, repository trong bộ nhớ hoặc adapter kiểm thử có hành vi xác định. Logic nghiệp vụ nhờ vậy có thể được kiểm tra nhanh và lặp lại.

Bài học thuộc chương **Kiểm thử và chẩn đoán** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp. Bài này tập trung vào việc thiết kế điểm kiểm soát cho **thời gian, I/O và nguồn dữ liệu**, để test xác minh hành vi mà không bị khóa vào hạ tầng bên ngoài.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích dependency seam/control point và lý do một code path cần ranh giới kiểm soát phụ thuộc.
- Nhận diện sự phụ thuộc ẩn vào đồng hồ, random, filesystem, network, database, environment variable và global state.
- Truyền thời gian qua Clock hoặc tham số thay vì gọi trực tiếp Date.now() trong logic nghiệp vụ.
- Phân biệt đồng hồ lịch (wall clock) với bộ đo thời gian đơn điệu (monotonic timer).
- Đặt I/O sau port/interface và cung cấp adapter production cùng fake/test implementation.
- Dùng repository/query port để kiểm soát nguồn dữ liệu và tạo fixture xác định.
- Chọn giữa pure function, function parameter, constructor injection, fake, stub, mock, contract test và integration test.
- Kiểm tra timeout, retry, ngày giờ, lỗi provider, thứ tự side effect và concurrency mà không dựa vào may rủi của môi trường.
- Refactor code legacy từng bước bằng cách bọc dependency bên ngoài rồi chuyển caller.
- Đánh giá testability qua độ ổn định, thời gian chạy, khả năng cô lập lỗi và chất lượng assertion thay vì chỉ nhìn coverage.

## 2. Dependency seam là gì?

Một **seam** là điểm trong cấu trúc phần mềm nơi ta có thể thay hành vi hoặc dependency mà không phải viết lại logic đang cần kiểm tra. Trong bài này, seam thường nằm tại ranh giới với thứ mà code không kiểm soát trực tiếp:

- Thời gian hệ thống.
- Random number/ID generator.
- Database, cache hoặc message broker.
- HTTP client và dịch vụ bên thứ ba.
- Filesystem, object storage hoặc process environment.
- Hệ thống gửi email/SMS/push.
- Nguồn dữ liệu ngoài như API, queue hoặc stream.

Ví dụ, thay vì một hàm tự đọc đồng hồ và ghi database:

~~~typescript
async function expireOrders(): Promise<void> {
  const now = Date.now();
  const orders = await database.query(
    "SELECT * FROM orders WHERE expires_at <= ?",
    [now]
  );

  for (const order of orders) {
    await database.execute(
      "UPDATE orders SET status = 'EXPIRED' WHERE id = ?",
      [order.id]
    );
  }
}
~~~

ta có thể tách:

- Quy tắc xác định đơn đã đến hạn thành hàm thuần.
- Nguồn thời gian thành Clock.
- Truy vấn/cập nhật dữ liệu thành OrderRepository.
- Thông báo ra ngoài thành ExpiryNotifier.

Điểm seam cho phép test thay từng dependency mà không cần đổi quy tắc nghiệp vụ.

### 2.1. Seam không đồng nghĩa với một interface mới

Một seam có thể được tạo bằng nhiều cách:

| Cách tạo seam | Ví dụ | Khi phù hợp |
| --- | --- | --- |
| Tham số hàm | isExpired(order, now) | Một dependency đơn giản, chỉ cần ở một phép tính |
| Constructor injection | Nhận Clock, Repository trong constructor | Dependency là cộng tác viên lâu dài của object |
| Function injection | Nhận callback readFile, sendRequest | Một thao tác cần thay thế hành vi cụ thể |
| Port/interface | OrderRepository, PaymentGateway | Cần contract ổn định giữa logic và adapter |
| Module boundary | Import một public API thay vì module nội bộ | Muốn kiểm soát phụ thuộc giữa các package |
| Adapter/wrapper | SystemClock, FetchPaymentGateway | Cô lập API hoặc SDK bên ngoài |

Không cần tạo interface cho mọi hàm. Nếu chỉ cần truyền một timestamp vào phép tính, một tham số số có tên rõ có thể là seam tốt hơn một hệ thống Clock abstraction phức tạp.

### 2.2. Một seam tốt làm rõ điều gì?

- Dependency nào đang được sử dụng?
- Ai sở hữu contract?
- Test có thể thay dependency bằng cách nào?
- Adapter thật xử lý lỗi và lifecycle ra sao?
- Caller cần biết những chi tiết nào?
- Có thể thay implementation mà không đổi logic nghiệp vụ không?

Seam không nên chỉ là một lớp chuyển tiếp không có contract. Nó cần tạo ra **ranh giới có ý nghĩa và có thể kiểm chứng**.

## 3. Nhận diện phụ thuộc ẩn

Các lời gọi sau thường tạo phụ thuộc môi trường:

~~~typescript
Date.now()
new Date()
Math.random()
crypto.randomUUID()
fetch(url)
fs.readFile(path)
process.env.API_KEY
globalDatabase.query(...)
setTimeout(callback, delay)
~~~

Chúng không sai tự thân. Vấn đề là khi chúng nằm bên trong logic nghiệp vụ mà test cần kiểm tra, không có cách điều khiển kết quả hoặc quan sát tác động.

### 3.1. Bảng chẩn đoán

| Phụ thuộc ẩn | Dấu hiệu test khó | Seam có thể dùng |
| --- | --- | --- |
| Date.now() | Test phụ thuộc thời điểm chạy | Clock hoặc tham số now |
| new Date() | Kết quả thay đổi theo timezone/locale | Clock + timezone policy |
| Math.random() | Test khó tái lập | RandomSource hoặc seed |
| UUID generator | Khó assert ID và trace | IdGenerator |
| fetch() | Test gọi network hoặc mock global | HTTP port/adapter |
| SQL/global ORM | Test cần database đầy đủ | Repository port |
| fs.readFile() | Test phụ thuộc file máy | File reader port/fixture |
| process.env | Test phụ thuộc cấu hình máy | Config object được inject |
| setTimeout() | Test chờ thật, có thể flaky | Scheduler/timer abstraction |
| Global singleton | Test bị rò state giữa case | Instance scope và dependency injection |

### 3.2. Phụ thuộc ẩn làm test khó xác định nguyên nhân

Giả sử test thất bại lúc 23:59 nhưng pass lúc 00:01 vì code so sánh ngày hiện tại. Có thể bug nằm ở logic timezone, không phải dữ liệu test. Nếu test phải gọi provider thật, lỗi mạng có thể bị hiểu nhầm là lỗi domain.

Điểm kiểm soát giúp **cố định điều kiện đầu vào và cô lập nguồn lỗi**.

## 4. Tình huống xuyên suốt: tự động hết hạn đơn hàng

Giả sử một hệ thống cần đánh dấu đơn hàng hết hạn khi expiresAt đã đến. Quy tắc ví dụ:

- Chỉ đơn PENDING mới có thể hết hạn.
- Đơn hết hạn khi expiresAt <= now.
- Đơn tương lai chưa được hết hạn.
- Chỉ gửi thông báo khi việc chuyển trạng thái thành công.
- Một worker có thể chạy lại nhiều lần.

Đây là quy tắc minh họa; hệ thống thật cần xác nhận thời điểm hết hạn, timezone, grace period, trạng thái thanh toán và cách xử lý đơn đang có thao tác đồng thời.

### 4.1. Code ban đầu khó kiểm thử

~~~typescript
async function expirePendingOrders(): Promise<number> {
  const now = Date.now();

  const rows = await globalDb.query(
    "SELECT id, expires_at FROM orders WHERE status = 'PENDING'"
  );

  let expired = 0;

  for (const row of rows) {
    if (row.expires_at <= now) {
      await globalDb.execute(
        "UPDATE orders SET status = 'EXPIRED' WHERE id = ?",
        [row.id]
      );

      await fetch("https://notify.example.test/order-expired", {
        method: "POST",
        body: JSON.stringify({ orderId: row.id })
      });

      expired += 1;
    }
  }

  return expired;
}
~~~

Method đang làm nhiều việc:

1. Đọc đồng hồ hệ thống.
2. Truy vấn database.
3. Tự quyết định điều kiện hết hạn.
4. Ghi trạng thái.
5. Gọi HTTP notification.
6. Đếm kết quả.

Test một quy tắc expiresAt <= now lại phải mock database, global state và fetch. Nếu không kiểm soát được các dependency, test có thể chạm môi trường thật.

### 4.2. Các smell có thể xuất hiện

- **Long Method:** một method vừa đọc dữ liệu, kiểm tra điều kiện, ghi DB và gọi HTTP.
- **Large Class/Divergent Change:** nếu logic này nằm trong một manager còn xử lý billing, report và notification.
- **Feature Envy:** method có thể đọc sâu dữ liệu row/entity mà không sở hữu invariant của order.
- **Shotgun Surgery:** điều kiện hết hạn được copy trong cron, admin API và worker.
- **Duplicate Code:** các nơi lặp so sánh thời gian và cập nhật trạng thái.
- **Hidden Dependency:** global DB, clock và fetch khiến test khó điều khiển.

Đây là dấu hiệu để điều tra, không phải kết luận tự động. Một hàm ngắn vẫn có thể phụ thuộc ẩn; một workflow dài có thể hợp lệ nếu được tách rõ contract và test.

## 5. Tách quy tắc thuần khỏi thời gian hệ thống

Nếu một phép tính chỉ cần biết thời điểm hiện tại, hãy truyền thời điểm đó vào:

~~~typescript
type ExpirableOrder = Readonly<{
  id: string;
  status: "PENDING" | "EXPIRED" | "COMPLETED";
  expiresAtEpochMs: number;
}>;

function isExpired(
  order: ExpirableOrder,
  nowEpochMs: number
): boolean {
  return (
    order.status === "PENDING" &&
    order.expiresAtEpochMs <= nowEpochMs
  );
}
~~~

Đây là **pure function**: cùng input luôn cho cùng output, không đọc clock hoặc thay đổi dữ liệu bên ngoài.

Test không cần đợi đồng hồ:

~~~typescript
describe("isExpired", () => {
  const now = 1_800_000_000_000;

  it("expires an order at the exact boundary", () => {
    expect(isExpired({
      id: "order-1",
      status: "PENDING",
      expiresAtEpochMs: now
    }, now)).toBe(true);
  });

  it("does not expire an order in the future", () => {
    expect(isExpired({
      id: "order-2",
      status: "PENDING",
      expiresAtEpochMs: now + 1
    }, now)).toBe(false);
  });

  it("does not expire an already completed order", () => {
    expect(isExpired({
      id: "order-3",
      status: "COMPLETED",
      expiresAtEpochMs: now - 1
    }, now)).toBe(false);
  });
});
~~~

Test ở ranh giới expiresAt === now đặc biệt hữu ích vì nó xác định rõ toán tử <= hay <. Không dùng timestamp được tạo bằng Date.now() trong test nếu mục tiêu là kiểm tra logic này.

### 5.1. Khi nên truyền tham số thay vì inject Clock

Nếu chỉ một hàm cần thời điểm hiện tại, nowEpochMs là đủ. Nó làm dependency hiển thị ngay trong chữ ký hàm và tránh thêm abstraction không cần thiết.

Nếu nhiều method trong một use case cần cùng một nguồn thời gian, hoặc cần test điều khiển đồng hồ theo từng bước, một Clock object có thể phù hợp hơn.

## 6. Clock abstraction: kiểm soát wall clock

Một contract đơn giản:

~~~typescript
interface Clock {
  nowEpochMs(): number;
}

class SystemClock implements Clock {
  nowEpochMs(): number {
    return Date.now();
  }
}
~~~

Logic nghiệp vụ nhận Clock:

~~~typescript
class OrderExpiryPolicy {
  constructor(private readonly clock: Clock) {}

  isExpired(order: ExpirableOrder): boolean {
    return isExpired(order, this.clock.nowEpochMs());
  }
}
~~~

Test dùng fixed clock:

~~~typescript
class FixedClock implements Clock {
  constructor(private readonly instant: number) {}

  nowEpochMs(): number {
    return this.instant;
  }
}
~~~

~~~typescript
it("uses the injected clock", () => {
  const now = 1_800_000_000_000;
  const policy = new OrderExpiryPolicy(new FixedClock(now));

  expect(policy.isExpired({
    id: "order-4",
    status: "PENDING",
    expiresAtEpochMs: now - 1
  })).toBe(true);
});
~~~

### 6.1. Fixed clock và advancing clock

FixedClock luôn trả cùng thời điểm. Nó phù hợp cho logic chỉ cần một instant. Nếu test cần mô phỏng thời gian trôi qua, có thể dùng clock điều khiển được:

~~~typescript
class AdjustableClock implements Clock {
  constructor(private current: number) {}

  nowEpochMs(): number {
    return this.current;
  }

  advanceBy(milliseconds: number): void {
    if (milliseconds < 0) {
      throw new Error("Cannot move clock backwards");
    }
    this.current += milliseconds;
  }
}
~~~

Test có thể tiến thời gian rõ ràng:

~~~typescript
it("becomes expired after the clock advances", () => {
  const clock = new AdjustableClock(1_800_000_000_000);
  const policy = new OrderExpiryPolicy(clock);

  const order: ExpirableOrder = {
    id: "order-5",
    status: "PENDING",
    expiresAtEpochMs: clock.nowEpochMs() + 60_000
  };

  expect(policy.isExpired(order)).toBe(false);

  clock.advanceBy(60_000);

  expect(policy.isExpired(order)).toBe(true);
});
~~~

Không cần sleep(60_000) hoặc chờ một phút trong test. Test điều khiển clock nên chạy tức thời.

### 6.2. Tránh mutable global clock

Một số test framework cho phép fake timer hoặc override system time. Đây là công cụ hữu ích, nhưng nếu thay đổi global clock trong test song song, các test khác có thể bị ảnh hưởng. Dùng dependency instance-scoped khi có thể; nếu dùng fake timers toàn cục, luôn khôi phục trong afterEach và tránh chia sẻ state giữa test.

## 7. Wall clock khác monotonic clock

Hai loại thời gian có mục đích khác nhau:

- **Wall clock:** biểu diễn thời điểm lịch, ví dụ một timestamp UTC. Dùng để ghi createdAt, expiresAt, paidAt hoặc so với thời điểm nghiệp vụ.
- **Monotonic clock:** chỉ tăng theo thời gian đo, không bị điều chỉnh lùi/tiến bởi đồng bộ đồng hồ hệ thống. Dùng đo duration, timeout và latency.

Không dùng wall clock để đo thời gian chạy nếu hệ thống có thể chỉnh clock. Nếu clock bị lùi, phép trừ hai timestamp có thể âm hoặc sai.

~~~typescript
interface MonotonicTimer {
  elapsedMillisecondsSince(startedAt: number): number;
  start(): number;
}
~~~

Một implementation production có thể dùng performance.now() trong runtime hỗ trợ:

~~~typescript
class SystemMonotonicTimer implements MonotonicTimer {
  start(): number {
    return performance.now();
  }

  elapsedMillisecondsSince(startedAt: number): number {
    return performance.now() - startedAt;
  }
}
~~~

### 7.1. Không dùng monotonic timestamp làm ngày lưu trữ

performance.now() thường là số tương đối với một mốc trong process, không phải thời điểm lịch UTC. Không lưu nó thành createdAt hoặc gửi sang service khác như timestamp nghiệp vụ.

### 7.2. Test timeout và duration

Có thể inject MonotonicTimer hoặc fake scheduler để kiểm tra logic timeout mà không chờ thật. Với test tích hợp timer framework, fake timers có thể giúp điều khiển callback; nhưng cần kiểm tra cả microtask/promise scheduling và luôn restore timer sau test.

## 8. Timezone, lịch và daylight saving

Một timestamp epoch có thể so sánh trực tiếp, nhưng nghiệp vụ đôi khi dựa vào ngày địa phương:

- Hạn thanh toán vào cuối ngày tại múi giờ của khách.
- Lịch làm việc theo ngày nghỉ địa phương.
- Báo cáo theo ngày kế toán.
- Thời gian giao hàng theo timezone của kho.

Không nên gọi new Date() ở nhiều nơi rồi để runtime mặc định timezone. Đưa timezone/policy vào boundary hoặc lưu dữ liệu đủ rõ:

~~~typescript
type LocalDeadline = Readonly<{
  localDate: string;
  localTime: string;
  timeZone: string;
}>;
~~~

Cần xác định cách xử lý giờ không tồn tại hoặc lặp lại khi daylight saving thay đổi. Ví dụ 02:30 có thể không xuất hiện ở một ngày chuyển DST, hoặc xuất hiện hai lần ở ngày khác. Chọn policy rõ: reject, shift forward hoặc chọn offset cụ thể.

### 8.1. Test boundary theo timezone

Test nên có fixture cho:

- Đúng trước và sau thời hạn.
- Nửa đêm địa phương.
- Cuối tháng/năm.
- Ngày nhuận.
- Chuyển DST nếu timezone có áp dụng.
- Timezone khác nhau cho cùng một instant.

Không giả định máy chạy CI dùng timezone của developer. Cố định timezone trong test hoặc truyền timezone explicit.

### 8.2. Clock không tự giải quyết lịch nghiệp vụ

Clock chỉ cung cấp thời điểm. Nó không quyết định ngày làm việc, ngày lễ, cut-off hoặc timezone của khách. Những quy tắc đó thuộc calendar/business policy riêng.

## 9. Tạo điểm kiểm soát cho I/O bằng port và adapter

Một use case không nên cần biết HTTP client cụ thể hoặc SQL driver. Đặt contract theo năng lực cần dùng:

~~~typescript
interface OrderRepository {
  findPendingExpired(
    nowEpochMs: number
  ): Promise<readonly ExpirableOrder[]>;

  markExpiredIfPending(
    orderId: string,
    nowEpochMs: number
  ): Promise<boolean>;
}

interface ExpiryNotifier {
  notifyExpired(orderId: string): Promise<void>;
}
~~~

Use case điều phối:

~~~typescript
class ExpireOrdersUseCase {
  constructor(
    private readonly orders: OrderRepository,
    private readonly clock: Clock,
    private readonly notifier: ExpiryNotifier
  ) {}

  async execute(): Promise<number> {
    const now = this.clock.nowEpochMs();
    const dueOrders = await this.orders.findPendingExpired(now);
    let changed = 0;

    for (const order of dueOrders) {
      const didExpire =
        await this.orders.markExpiredIfPending(order.id, now);

      if (!didExpire) continue;

      changed += 1;
      await this.notifier.notifyExpired(order.id);
    }

    return changed;
  }
}
~~~

Use case nhận nguồn thời gian, repository và notifier qua constructor. Nó không cần biết database dùng SQL hay NoSQL, notifier dùng HTTP hay message broker.

### 9.1. Tại sao repository nhận mốc thời gian?

findPendingExpired(now) làm rõ truy vấn sử dụng cùng một instant đã chụp ở đầu use case. Nếu repository tự gọi Date.now(), một batch dài có thể dùng nhiều thời điểm khác nhau và test khó kiểm soát ranh giới.

Đối với production, markExpiredIfPending phải là thao tác atomic: chỉ đổi trạng thái khi record vẫn đang PENDING và expires_at <= nowEpochMs. Truyền cùng mốc now đã chụp ở đầu use case vào câu lệnh ghi để truy vấn và cập nhật dùng một mốc nhất quán.

### 9.2. Không đưa SQL vào contract

Contract nên nói “tìm đơn pending đã đến hạn”, không nhận một chuỗi SQL tùy ý. Nếu use case truyền SQL hoặc tên table, abstraction vẫn phụ thuộc persistence implementation.

### 9.3. Sơ đồ các điểm kiểm soát

~~~mermaid
flowchart LR
    U[ExpireOrdersUseCase] --> C[Clock port]
    U --> R[OrderRepository port]
    U --> N[ExpiryNotifier port]
    C --> SC[SystemClock / FixedClock]
    R --> DB[SQL adapter / In-memory fake]
    N --> HTTP[HTTP adapter / Recording fake]
~~~

Use case phụ thuộc vào contract; composition root chọn implementation. Unit test có thể lắp các fake trong cùng process, còn integration test thay adapter tương ứng bằng database hoặc endpoint kiểm thử.

## 10. Adapter production và fake repository

Adapter thật triển khai port:

~~~typescript
class SqlOrderRepository implements OrderRepository {
  constructor(private readonly db: SqlClient) {}

  async findPendingExpired(
    nowEpochMs: number
  ): Promise<readonly ExpirableOrder[]> {
    const rows = await this.db.query(
      "SELECT id, status, expires_at FROM orders " +
      "WHERE status = ? AND expires_at <= ?",
      ["PENDING", nowEpochMs]
    );

    return rows.map(row => ({
      id: row.id,
      status: row.status,
      expiresAtEpochMs: row.expires_at
    }));
  }

  async markExpiredIfPending(
    orderId: string,
    nowEpochMs: number
  ): Promise<boolean> {
    const result = await this.db.execute(
      "UPDATE orders SET status = ? " +
      "WHERE id = ? AND status = ? AND expires_at <= ?",
      ["EXPIRED", orderId, "PENDING", nowEpochMs]
    );

    return result.affectedRows === 1;
  }
}
~~~

Đây là ví dụ SQL rút gọn. Schema mapping, transaction, row count và kiểu timestamp phụ thuộc database driver thực tế.

Fake repository cho unit test:

~~~typescript
class InMemoryOrderRepository implements OrderRepository {
  private readonly rows = new Map<string, ExpirableOrder>();

  constructor(initial: readonly ExpirableOrder[]) {
    for (const order of initial) {
      this.rows.set(order.id, { ...order });
    }
  }

  async findPendingExpired(
    nowEpochMs: number
  ): Promise<readonly ExpirableOrder[]> {
    return [...this.rows.values()]
      .filter(order =>
        order.status === "PENDING" &&
        order.expiresAtEpochMs <= nowEpochMs
      )
      .map(order => ({ ...order }));
  }

  async markExpiredIfPending(
    orderId: string,
    nowEpochMs: number
  ): Promise<boolean> {
    const order = this.rows.get(orderId);
    if (
      !order ||
      order.status !== "PENDING" ||
      order.expiresAtEpochMs > nowEpochMs
    ) return false;

    this.rows.set(orderId, {
      ...order,
      status: "EXPIRED"
    });

    return true;
  }

  get(orderId: string): ExpirableOrder | undefined {
    const order = this.rows.get(orderId);
    return order ? { ...order } : undefined;
  }
}
~~~

Fake này mô phỏng contract ở mức đơn giản. Nó không chứng minh SQL transaction, isolation hoặc atomicity dưới tải đồng thời; những điều đó cần integration test với database thật hoặc test chuyên biệt.

## 11. Unit test use case với dependency giả

Fake notifier ghi lại lời gọi:

~~~typescript
class RecordingExpiryNotifier implements ExpiryNotifier {
  readonly notifiedOrderIds: string[] = [];

  async notifyExpired(orderId: string): Promise<void> {
    this.notifiedOrderIds.push(orderId);
  }
}
~~~

Test điều khiển cả thời gian và dữ liệu:

~~~typescript
describe("ExpireOrdersUseCase", () => {
  it("expires due orders and notifies only successful transitions", async () => {
    const now = 1_800_000_000_000;

    const repository = new InMemoryOrderRepository([
      {
        id: "due",
        status: "PENDING",
        expiresAtEpochMs: now
      },
      {
        id: "future",
        status: "PENDING",
        expiresAtEpochMs: now + 1
      },
      {
        id: "done",
        status: "COMPLETED",
        expiresAtEpochMs: now - 1
      }
    ]);

    const notifier = new RecordingExpiryNotifier();

    const useCase = new ExpireOrdersUseCase(
      repository,
      new FixedClock(now),
      notifier
    );

    const changed = await useCase.execute();

    expect(changed).toBe(1);
    expect(repository.get("due")?.status).toBe("EXPIRED");
    expect(repository.get("future")?.status).toBe("PENDING");
    expect(repository.get("done")?.status).toBe("COMPLETED");
    expect(notifier.notifiedOrderIds).toEqual(["due"]);
  });
});
~~~

Test chạy nhanh và không cần database, clock hệ thống hoặc network. Nó kiểm tra phối hợp use case với contract giả.

### 11.1. Test trường hợp cạnh tranh

Có thể giả lập một repository trả đơn đã đến hạn nhưng markExpiredIfPending trả false vì worker khác đã xử lý trước:

~~~typescript
const repository: OrderRepository = {
  findPendingExpired: async () => [{
    id: "race",
    status: "PENDING",
    expiresAtEpochMs: 100
  }],
  markExpiredIfPending: async () => false
};
~~~

Kỳ vọng: use case không gửi thông báo và số đơn thay đổi là 0. Test này kiểm tra phản ứng của use case trước kết quả conflict; database integration test mới xác minh atomic update thực tế.

## 12. Chọn fake, stub, mock hay spy?

Các từ này đôi khi được dùng lẫn nhau. Phân biệt theo vai trò:

| Test double | Vai trò | Ví dụ |
| --- | --- | --- |
| **Dummy** | Được truyền vào nhưng không dùng | UnusedLogger |
| **Stub** | Trả dữ liệu định trước | Repository trả một danh sách order |
| **Fake** | Implementation đơn giản nhưng có hành vi | In-memory repository |
| **Mock** | Kiểm tra tương tác/kỳ vọng lời gọi | Mock notifier phải được gọi đúng ID |
| **Spy** | Quan sát lời gọi của object/function thật | Spy vào logger hoặc adapter wrapper |

Không cần mock mọi dependency. Fake repository có thể dễ đọc hơn mock từng câu SQL. Mock hữu ích khi tương tác là contract quan trọng, chẳng hạn notifier chỉ được gọi sau khi state transition thành công.

### 12.1. Tránh test quá gắn với implementation

Test kiểu “method A gọi B đúng một lần, B gọi C hai lần” có thể thất bại khi refactor nội bộ dù behavior không đổi. Ưu tiên kiểm tra output, state và side effect có ý nghĩa với consumer.

### 12.2. Khi nào cần kiểm tra tương tác?

- Một payment command phải dùng idempotency key ổn định.
- Notification chỉ được gửi sau khi transition thành công.
- Một adapter phải truyền đúng currency hoặc tenant.
- Một command bị từ chối không được gọi provider.

Không kiểm tra mọi lần gọi getter hoặc helper nội bộ nếu chúng không thuộc contract.

### 12.3. Khi fake tốt hơn mock

Fake tốt khi cần nhiều thao tác trên cùng nguồn dữ liệu, cần query/filter/update có trạng thái, hoặc muốn test một workflow với dữ liệu có ý nghĩa. Fake thường dễ đọc hơn một danh sách mock setup dài.

### 12.4. Đừng mock class nội bộ

Mock từng private helper hoặc method nội bộ khiến test khóa vào cấu trúc implementation. Ưu tiên seam tại boundary có ý nghĩa; nếu không thể test mà không mock nội bộ, có thể class/method chưa có trách nhiệm rõ.

## 13. I/O cần seam riêng theo loại side effect

Không phải mọi I/O đều giống nhau:

| I/O | Contract gợi ý | Điều test cần bảo vệ |
| --- | --- | --- |
| HTTP provider | PaymentGateway | Request mapping, timeout, status/error, idempotency |
| Database | OrderRepository | Query semantics, transaction, concurrency |
| File/object storage | DocumentStore | Path/key, bytes, permissions, not found |
| Email | ExpiryNotifier | Recipient, template, retry/deduplication |
| Message broker | EventPublisher | Schema, ordering assumptions, delivery behavior |
| Cache | OrderCache | Expiry, invalidation, stale data |
| Clock | Clock | Boundary time, timezone assumptions |
| Random/ID | IdGenerator | Format/uniqueness contract, deterministic test |

Đừng tạo một interface ExternalService có method call(anything) cho tất cả. Contract nên nói rõ năng lực và failure semantics của từng boundary.

### 13.1. HTTP adapter

Use case gọi PaymentGateway.capture() thay vì gọi fetch() trực tiếp. Adapter chịu trách nhiệm URL, header, authentication, serialization, timeout và chuyển provider error thành kết quả có nghĩa.

### 13.2. File adapter

Use case yêu cầu DocumentStore.saveInvoice(orderId, bytes). Adapter chịu trách nhiệm path, bucket, permissions, retry và checksum. Unit test không cần tạo file thật; integration test kiểm tra adapter với filesystem/storage phù hợp.

### 13.3. Cache adapter

Fake cache có thể giúp kiểm tra fallback, nhưng cache invalidation và consistency thường cần test integration. Không giả định fake Map có cùng semantics với Redis TTL hoặc eviction.

## 14. Nguồn dữ liệu: repository, query service và fixture

Nguồn dữ liệu là dependency quan trọng vì nó quyết định test đang kiểm tra logic hay đang kiểm tra database.

Một query port:

~~~typescript
type CustomerRisk = Readonly<{
  customerId: string;
  riskLevel: "LOW" | "MEDIUM" | "HIGH";
}>;

interface CustomerRiskSource {
  getRisk(customerId: string): Promise<CustomerRisk | null>;
}
~~~

Use case chỉ cần dữ liệu có nghĩa, không cần biết nguồn đến từ SQL, HTTP hay file.

### 14.1. Fixture có ý nghĩa

Một fixture tốt đặt tên theo điều kiện:

~~~typescript
const lowRiskCustomer: CustomerRisk = {
  customerId: "customer-low",
  riskLevel: "LOW"
};

const highRiskCustomer: CustomerRisk = {
  customerId: "customer-high",
  riskLevel: "HIGH"
};
~~~

Tránh fixture khổng lồ chứa hàng trăm field không liên quan. Dữ liệu test nên làm nổi bật điều kiện đang được kiểm tra.

### 14.2. Test builder

Khi object phức tạp, dùng builder có default hợp lệ:

~~~typescript
function makePendingOrder(
  overrides: Partial<ExpirableOrder> = {}
): ExpirableOrder {
  return {
    id: "order-default",
    status: "PENDING",
    expiresAtEpochMs: 1_800_000_000_000,
    ...overrides
  };
}
~~~

Builder cần tránh default làm test che mất field quan trọng. Nếu test kiểm tra một trạng thái, ghi rõ state/field liên quan ngay trong case.

### 14.3. Không chia sẻ mutable fixture giữa test

Nếu một test sửa fixture dùng chung, test chạy song song có thể phụ thuộc thứ tự. Tạo object mới mỗi test hoặc dùng factory trả instance mới; freeze dữ liệu bất biến khi phù hợp.

## 15. Fake data source có thể sai contract thật

Một in-memory fake có thể trả kết quả theo thứ tự insertion, trong khi database không cam kết thứ tự nếu query không có ORDER BY. Fake có thể cho phép update hai lần, trong khi database có unique constraint. Fake có thể xử lý transaction đơn giản hơn thực tế.

Vì vậy:

- Unit tests với fake kiểm tra logic consumer.
- Contract tests kiểm tra adapter tuân theo port.
- Integration tests kiểm tra semantics database/provider.
- End-to-end tests kiểm tra workflow quan trọng xuyên boundary.

Không coi fake xanh là bằng chứng database thật có cùng behavior.

### 15.1. Contract test cho repository

Có thể tạo một bộ test dùng chung cho mọi implementation repository:

~~~typescript
async function orderRepositoryContract(
  createRepository: () => Promise<OrderRepository>
): Promise<void> {
  const repository = await createRepository();

  // Setup fixture qua API test phù hợp với implementation.
  // Assert findPendingExpired chỉ trả PENDING và expiresAt <= now.
  // Assert markExpiredIfPending chỉ thành công một lần.
  // Assert order không tồn tại trả false.
}
~~~

Đây là skeleton minh họa; setup/cleanup phụ thuộc implementation. Chạy contract suite cho fake và SQL adapter, nhưng bổ sung integration test riêng cho transaction/locking mà fake không mô phỏng được.

## 16. Kiểm soát random và ID generator

Một code path tạo ID bằng crypto.randomUUID() có thể khó assert chính xác. Có thể tách:

~~~typescript
interface IdGenerator {
  nextId(): string;
}

class UuidGenerator implements IdGenerator {
  nextId(): string {
    return crypto.randomUUID();
  }
}

class SequenceIdGenerator implements IdGenerator {
  private next = 1;

  nextId(): string {
    return "test-id-" + this.next++;
  }
}
~~~

Test dùng SequenceIdGenerator để xác minh ID được gắn đúng vào order/event. Production dùng UUID generator.

### 16.1. Không kiểm tra uniqueness bằng một test đơn lẻ

Một test generator trả hai ID khác nhau không chứng minh xác suất collision trong production. Đó là thuộc tính thuật toán/thư viện và có thể cần kiểm tra ở mức khác. Unit test ở đây chủ yếu bảo vệ **logic sử dụng ID**.

### 16.2. Random nghiệp vụ và random bảo mật khác nhau

Một RandomSource cho shuffle/experiment không thay thế cryptographically secure random cho token bảo mật. Đừng inject PRNG yếu vào nơi tạo password reset token hoặc security nonce. Contract cần diễn tả yêu cầu bảo mật.

## 17. Kiểm soát scheduler, timeout và retry

Một hàm dùng setTimeout() trực tiếp có thể khiến test phải đợi:

~~~typescript
async function retryAfterDelay(): Promise<void> {
  await new Promise(resolve => setTimeout(resolve, 5_000));
}
~~~

Có thể tách scheduler:

~~~typescript
interface Delay {
  wait(milliseconds: number): Promise<void>;
}

class RealDelay implements Delay {
  wait(milliseconds: number): Promise<void> {
    return new Promise(resolve => setTimeout(resolve, milliseconds));
  }
}
~~~

Test có thể fake delay để hoàn tất ngay hoặc dùng fake timers của framework. Nhưng nếu đang kiểm tra behavior của scheduler/runtime thật, cần integration test riêng.

### 17.1. Retry policy nên là logic có thể test thuần

~~~typescript
function nextDelayMs(
  attempt: number,
  baseDelayMs: number,
  maxDelayMs: number
): number {
  if (attempt < 1) {
    throw new Error("Attempt must be positive");
  }

  return Math.min(
    maxDelayMs,
    baseDelayMs * 2 ** (attempt - 1)
  );
}
~~~

Test các attempt, cap và invalid input mà không đợi timer. Nếu có jitter random, inject random source hoặc test khoảng hợp lệ thay vì kỳ vọng một số chính xác.

### 17.2. Fake timer có giới hạn

Fake timers giúp kiểm tra callback được lên lịch và chạy khi clock tiến. Nhưng chúng không tự mô phỏng latency network, scheduling của OS hoặc race trong database. Chọn công cụ theo hành vi cần xác minh.

## 18. Test lỗi I/O và failure semantics

Một port nên diễn tả lỗi có thể xảy ra. Ví dụ HTTP provider có thể timeout, trả lỗi tạm thời, lỗi validation hoặc kết quả chưa rõ.

~~~typescript
type CaptureResult =
  | Readonly<{ kind: "CAPTURED"; transactionId: string }>
  | Readonly<{ kind: "DECLINED"; reason: string }>
  | Readonly<{ kind: "OUTCOME_UNKNOWN"; reference: string }>;

interface PaymentGateway {
  capture(input: {
    orderId: string;
    amountMinor: number;
    idempotencyKey: string;
  }): Promise<CaptureResult>;
}
~~~

Nếu adapter chỉ throw generic Error("failed"), application khó quyết định retry hay báo khách. Contract cần phân biệt lỗi có thể retry, từ chối nghiệp vụ và unknown outcome.

### 18.1. Timeout không chứng minh side effect chưa xảy ra

Request có thể đã được provider xử lý nhưng response bị mất. Không retry bằng key mới hoặc đánh dấu failed ngay. Dùng idempotency reference, query/reconciliation và state OUTCOME_UNKNOWN nếu phù hợp.

### 18.2. Test failure theo contract

Unit test có thể stub:

- Provider trả DECLINED.
- Provider trả OUTCOME_UNKNOWN.
- Port throw lỗi tạm thời.
- Repository save thất bại.
- Notifier lỗi sau khi trạng thái đã commit.

Kiểm tra use case giữ state hợp lệ và trả result đúng. Integration test kiểm tra adapter ánh xạ status/error từ provider thật theo contract.

## 19. Tránh over-mocking và test brittle

Một test có thể mock mọi thứ và chỉ assert lời gọi:

~~~typescript
expect(repository.findPendingExpired).toHaveBeenCalled();
expect(repository.markExpiredIfPending).toHaveBeenCalledTimes(3);
expect(notifier.notifyExpired).toHaveBeenCalledTimes(3);
~~~

Test này không chứng minh đơn nào thực sự hết hạn, không gửi thông báo cho đơn tương lai hoặc không xử lý lại đơn đã hoàn tất. Nó có thể xanh dù logic sai.

Một test tốt hơn xác minh kết quả quan sát được:

- Đơn đã đến hạn đổi sang EXPIRED.
- Đơn chưa đến hạn giữ PENDING.
- Đơn COMPLETED không bị đổi.
- Notification chỉ gửi cho transition thành công.
- Conflict không làm tăng số đơn được xử lý.

### 19.1. Khi mock là phù hợp

Mock phù hợp khi tương tác là yêu cầu cần xác minh, ví dụ:

- Không gọi payment provider khi validation thất bại.
- Gửi đúng idempotency key.
- Chỉ phát event sau khi commit/outbox ghi thành công.
- Gọi đúng endpoint/headers trong contract adapter test.

### 19.2. Khi fake tốt hơn mock

Fake tốt khi cần nhiều thao tác trên cùng nguồn dữ liệu, cần query/filter/update có trạng thái, hoặc muốn test một workflow với dữ liệu có ý nghĩa. Fake thường dễ đọc hơn một danh sách mock setup dài.

### 19.3. Đừng mock class nội bộ

Mock từng private helper hoặc method nội bộ khiến test khóa vào cấu trúc implementation. Ưu tiên seam tại boundary có ý nghĩa; nếu không thể test mà không mock nội bộ, có thể class/method chưa có trách nhiệm rõ.

## 20. Composition root: nối dependency thật ở một nơi

Production cần một nơi tạo và lắp các implementation:

~~~typescript
function buildExpireOrdersUseCase(
  db: SqlClient,
  http: HttpClient
): ExpireOrdersUseCase {
  const repository = new SqlOrderRepository(db);
  const clock = new SystemClock();
  const notifier = new HttpExpiryNotifier(http);

  return new ExpireOrdersUseCase(
    repository,
    clock,
    notifier
  );
}
~~~

Test tạo object bằng fake:

~~~typescript
function buildTestExpireOrdersUseCase(
  orders: readonly ExpirableOrder[],
  now: number
): {
  useCase: ExpireOrdersUseCase;
  repository: InMemoryOrderRepository;
  notifier: RecordingExpiryNotifier;
} {
  const repository = new InMemoryOrderRepository(orders);
  const notifier = new RecordingExpiryNotifier();

  return {
    useCase: new ExpireOrdersUseCase(
      repository,
      new FixedClock(now),
      notifier
    ),
    repository,
    notifier
  };
}
~~~

Composition root giữ wiring tập trung. Không để domain code tự tìm dependency qua global service locator vì khi đó dependency lại bị ẩn.

### 20.1. Dependency injection không phải mục tiêu tự thân

Constructor nhận 15 interface có thể là dấu hiệu class đang làm quá nhiều việc. Đừng thêm injection chỉ để mọi thứ đều mock được; trước tiên xem có thể tách trách nhiệm hoặc chuyển phép tính thành pure function không.

### 20.2. Không tạo test-only branch trong production

Tránh code:

~~~typescript
if (process.env.NODE_ENV === "test") {
  return fakeResult;
}
~~~

Nó làm behavior production phụ thuộc môi trường và có thể che lỗi. Inject dependency phù hợp từ composition root thay vì để code nghiệp vụ tự kiểm tra đang chạy test hay không.

## 21. Refactor legacy code để tạo seam từng bước

Không phải lúc nào cũng có thể thay cả kiến trúc. Có thể tạo seam an toàn theo trình tự.

### Bước 1 — Xác định hành vi cần kiểm tra

Chọn một bug/ticket cụ thể: đơn hết hạn sai ở ranh giới thời gian, retry gửi notification trùng, hoặc test phụ thuộc database.

### Bước 2 — Ghi characterization test

Ghi lại input, output, state change, exception và side effect hiện tại. Nếu behavior hiện tại sai, đánh dấu behavior mong muốn riêng để tránh nhầm refactor với bug fix.

### Bước 3 — Extract pure function

Đưa phép tính không I/O ra hàm có input rõ. Ví dụ isExpired(order, now).

### Bước 4 — Wrap global dependency

Tạo SystemClock bao Date.now(), repository bao SQL hoặc gateway bao fetch(). Ban đầu có thể chỉ một wrapper nhỏ.

### Bước 5 — Inject dependency vào caller

Truyền wrapper qua constructor hoặc tham số. Giữ một default composition ở entry point để caller cũ không phải thay cùng lúc nếu cần.

### Bước 6 — Thay global access ở từng nơi

Chuyển một method/caller một lần. Chạy test liên quan sau mỗi thay đổi; không để code vừa đọc clock injected vừa gọi Date.now() trực tiếp.

### Bước 7 — Thêm fake và contract test

Fake kiểm tra logic use case; contract test kiểm tra adapter. Integration test bảo vệ transaction, SQL semantics hoặc provider behavior.

### Bước 8 — Xóa đường cũ khi không còn consumer

Sau khi tất cả caller dùng seam, loại global access cũ nếu an toàn. Không giữ hai nguồn thời gian hoặc hai cách ghi state không đồng bộ.

## 22. Chẩn đoán bằng chất lượng test và chỉ số

| Tín hiệu | Có thể chỉ ra | Cần kiểm tra thêm |
| --- | --- | --- |
| Test thất bại không ổn định theo thời điểm | Phụ thuộc clock/timezone | Timestamp, DST, order of tests |
| Test chậm do network/database | I/O chưa cô lập hoặc integration scope quá rộng | Test layer, adapter boundary |
| Test phải mock nhiều global | Hidden dependency | Composition root, seam |
| Test cần sleep thật | Scheduler/time chưa điều khiển | Clock, timer, fake scheduler |
| Fixture rất lớn | Contract hoặc aggregate quá rộng | Data ownership, test builder |
| Mock setup dài hơn assertion | Test phụ thuộc implementation | Fake/pure function |
| Test chạy riêng pass, chạy cả suite fail | Shared mutable state hoặc test order | Global clock, singleton, DB cleanup |
| Coverage cao nhưng bug vẫn lọt | Assertion yếu hoặc thiếu boundary cases | Mutation tests, contract tests |
| Adapter đổi làm nhiều unit test fail | Consumer phụ thuộc implementation | Port ownership, public contract |
| Retry test không tái lập | Random/time/network chưa kiểm soát | Inject random/clock, fake gateway |

### 22.1. Coverage không phải bằng chứng đầy đủ

Line coverage cho biết code đã chạy, không cho biết assertion có kiểm tra đúng invariant. Một test có thể chạy cả nhánh if nhưng không xác minh trạng thái cuối. Mutation testing có thể giúp đánh giá test có phát hiện một số lỗi thay đổi logic hay không.

### 22.2. Theo dõi flaky test

Ghi nhận test nào thỉnh thoảng fail, thời gian chạy, phụ thuộc bên ngoài và thứ tự thực thi. Một test flaky không nhất thiết do seam thiếu; có thể do race, shared resource, clock, eventual consistency hoặc cleanup.

### 22.3. Đo đúng tầng

- Unit test nên nhanh, deterministic và không chạm I/O thật.
- Contract test kiểm tra port/adapter semantics.
- Integration test xác minh database/provider/broker thật trong môi trường kiểm soát.
- End-to-end test xác minh workflow quan trọng, số lượng ít và có observability.

Không cố biến mọi test thành unit test. Mục tiêu là chọn đúng tầng cho bằng chứng cần có.

## 23. Các seam có thể ảnh hưởng bảo mật

Dependency injection không được biến thành đường bỏ qua security:

- Fake authorization chỉ dùng trong test; production phải inject implementation xác thực thật.
- Không nhận API key/tenant identity từ dữ liệu caller không đáng tin.
- Không cho phép client tự chọn file path hoặc SQL thông qua port quá rộng.
- Fake repository phải tôn trọng tenant scope trong contract test nếu đó là invariant.
- Không log secret hoặc dữ liệu nhạy cảm trong fake/spy.
- Không dùng random generator không bảo mật cho token hoặc nonce.

Test cần xác minh quyền ở boundary thật hoặc integration test phù hợp; unit test với fake authorization chỉ chứng minh use case phản ứng đúng với kết quả được trả về.

## 24. Bài tập thực hành

### Bài A — Hàm phụ thuộc thời gian hệ thống

Một hàm tính thời gian còn lại gọi Date.now() ba lần trong cùng một method.

**Gợi ý:** Chụp một instant duy nhất hoặc truyền now vào pure function. Nếu nhiều method cùng cần clock, inject Clock. Test đúng ranh giới thời gian mà không sleep.

### Bài B — Test cần đợi năm giây

Một retry method dùng setTimeout(5000) và test phải chờ thật.

**Gợi ý:** Tách retry policy thuần và scheduler/delay. Dùng fake timer hoặc fake Delay; vẫn có integration test cho runtime scheduling khi cần.

### Bài C — Global database trong domain service

Một service gọi globalDb.query() và globalDb.execute().

**Gợi ý:** Xác định dữ liệu/hành vi cần dùng, tạo repository port có nghĩa, inject adapter SQL ở composition root và fake repository trong unit test.

### Bài D — Mock mọi method repository

Test setup có 20 jest.fn() và assertion chủ yếu kiểm tra số lần gọi.

**Gợi ý:** Cân nhắc in-memory fake có state, rồi assert kết quả domain/use case. Chỉ mock interaction là contract thật.

### Bài E — Test flaky ở nửa đêm

Một test pass ban ngày nhưng fail khi CI chạy gần nửa đêm.

**Gợi ý:** Kiểm tra new Date(), timezone và ranh giới toán tử nhỏ hơn/nhỏ hơn hoặc bằng; cố định dữ liệu fixture, inject clock và timezone tường minh.

### Bài F — Wall clock dùng đo timeout

Code lấy hai giá trị Date.now() để tính latency request.

**Gợi ý:** Dùng monotonic timer cho duration; wall clock cho timestamp nghiệp vụ. Test timer bằng fake monotonic source.

### Bài G — Fake repository không giống SQL

Fake trả row theo thứ tự insertion; production query không có ORDER BY.

**Gợi ý:** Contract chưa cam kết thứ tự. Hoặc thêm ordering vào repository contract và SQL, hoặc test không giả định order. Không để fake tạo guarantee mà production không có.

### Bài H — HTTP timeout

Provider timeout nhưng có thể đã xử lý payment.

**Gợi ý:** Port cần biểu diễn unknown outcome/reference. Dùng idempotency và reconciliation; test timeout không tự chuyển sang failed.

### Bài I — Test suite rò state

Test A đổi fake global clock; test B fail chỉ khi chạy sau A.

**Gợi ý:** Loại shared mutable global, dùng instance-scoped dependency, hoặc restore fake timers trong teardown. Kiểm tra test parallel.

### Bài J — File I/O trực tiếp

Một invoice service gọi filesystem để ghi file vào thư mục máy developer.

**Gợi ý:** Tạo DocumentStore port hoặc truyền writer function. Unit test dùng fake; adapter test kiểm tra filesystem thật trong temp directory.

### Bài K — Random ID khó assert

Order creation dùng crypto.randomUUID() trực tiếp.

**Gợi ý:** Inject IdGenerator nếu ID là dependency cần điều khiển. Test logic mapping ID; không dùng PRNG yếu cho token bảo mật.

### Bài L — Interface cho mọi function

Một hàm addTax(a, b) được bọc thành ba interface chỉ để mock.

**Gợi ý:** Pure function đã deterministic và không cần seam I/O. Test trực tiếp; chỉ thêm abstraction khi có nhiều implementation/contract thực sự.

### Bài M — Fake cache quá đơn giản

Fake Map không mô phỏng TTL và eviction như Redis.

**Gợi ý:** Unit test logic consumer với fake phù hợp contract; contract/integration test Redis semantics riêng. Không dùng fake để khẳng định behavior hạ tầng.

### Bài N — Notification trước khi commit

Use case gửi email rồi database save thất bại.

**Gợi ý:** Xác định side-effect contract và thứ tự mong muốn. Cân nhắc transaction/outbox, idempotency và retry; test failure giữa các bước.

## 25. Checklist thiết kế điểm kiểm soát phụ thuộc

- [ ] Tôi đã xác định dependency ẩn: clock, random, global, database, HTTP, filesystem, environment và timer.
- [ ] Logic thuần đã được tách khỏi I/O khi có lợi.
- [ ] Thời điểm nghiệp vụ được truyền rõ hoặc lấy từ Clock.
- [ ] Tôi phân biệt wall clock với monotonic timer.
- [ ] Timezone/calendar policy được nêu rõ khi nghiệp vụ phụ thuộc ngày địa phương.
- [ ] I/O được đặt sau port/adapter có contract theo năng lực.
- [ ] Repository contract mô tả semantics, không phơi SQL.
- [ ] Fake/stub/mock được chọn theo mục tiêu test.
- [ ] Fake không tạo guarantee khác với contract production.
- [ ] Fixture nhỏ, có tên theo điều kiện và không chia sẻ mutable state.
- [ ] Unit test không gọi network/database thật ngoài chủ đích.
- [ ] Contract/integration tests kiểm tra adapter và semantics hạ tầng.
- [ ] Timeout, retry, unknown outcome và idempotency có test phù hợp.
- [ ] Test không phụ thuộc sleep hoặc thời điểm chạy thật nếu không cần.
- [ ] Global fake timers được khôi phục sau test.
- [ ] Composition root nối implementation production và test riêng.
- [ ] Không có nhánh if test làm thay đổi behavior production.
- [ ] Không mock private implementation detail một cách tràn lan.
- [ ] Security/tenant scope vẫn được bảo vệ qua boundary.
- [ ] Coverage được đọc cùng assertion quality, flaky rate và mutation evidence.
- [ ] Sau refactor, một thay đổi clock/adapter ít buộc sửa logic nghiệp vụ hơn.

## 26. Kết luận

**Điểm kiểm soát phụ thuộc làm cho thời gian, I/O và nguồn dữ liệu trở thành input hoặc contract có thể điều khiển.** Một pure function nhận timestamp, một Clock instance, repository port, fake data source hoặc adapter HTTP có thể giúp test chạy nhanh và xác định. Chọn seam nhỏ nhất phù hợp: không cần interface cho một phép tính thuần, nhưng cũng không để domain logic tự gọi global database hoặc provider.

Hãy kiểm chứng ở đúng tầng: unit test với dữ liệu/clock giả cho logic; contract test cho port và adapter; integration test cho SQL, network và scheduler thật; end-to-end test cho workflow quan trọng. Khi test chậm, flaky hoặc cần mock quá nhiều chi tiết, hãy dùng chúng như tín hiệu để tìm dependency ẩn và ranh giới chưa rõ. Mục tiêu là **kiểm soát được điều kiện đầu vào, quan sát được side effect và chứng minh behavior mà không phụ thuộc may rủi của môi trường**.
