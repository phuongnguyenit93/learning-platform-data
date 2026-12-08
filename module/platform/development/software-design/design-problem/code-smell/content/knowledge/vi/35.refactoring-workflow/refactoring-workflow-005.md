# Di chuyển dữ liệu, hành vi và bên gọi theo thứ tự an toàn

> **Chương:** Quy trình tái cấu trúc  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — học nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc.

Một refactoring có thể đúng trong một commit nhưng vẫn gây sự cố khi triển khai vì hệ thống đang chạy nhiều phiên bản cùng lúc. Phiên bản mới đọc field vừa được đổi tên trong database trong khi phiên bản cũ vẫn ghi field cũ; API đã trả cấu trúc mới nhưng mobile app chưa cập nhật; worker mới phát event schema mới trong khi consumer cũ chưa hiểu. **Thứ tự thay đổi giữa dữ liệu, hành vi và bên gọi quyết định việc migration có an toàn hay không.**

Cách làm an toàn thường chia thay đổi thành các bước tương thích:

1. **Expand:** mở rộng schema hoặc contract để phiên bản cũ và mới cùng tồn tại.
2. **Migrate:** chuyển dữ liệu và triển khai code tương thích; kiểm tra tính đầy đủ và nhất quán.
3. **Switch:** chuyển dần bên đọc, bên gọi hoặc hành vi sang contract mới.
4. **Contract:** chỉ xóa field, API hoặc đường tương thích cũ sau khi không còn consumer/writer cần nó và rollback window đã được xử lý.

Tên gọi thường gặp là *expand-and-contract* hoặc *parallel change*. Đây không phải công thức áp dụng máy móc. Với một thư viện nội bộ chưa được phát hành, một thay đổi atomic có thể đủ. Với database dùng chung, nhiều service, mobile app hoặc event broker, các phiên bản có thể cùng tồn tại trong nhiều ngày hoặc nhiều tháng; lúc đó phải thiết kế migration theo từng giai đoạn.

Bài học này tập trung vào **di chuyển dữ liệu, hành vi và bên gọi theo thứ tự an toàn**. Ta sẽ học cách khảo sát mọi consumer, khóa behavior bằng test, thêm contract mới mà vẫn giữ contract cũ, backfill dữ liệu theo lô, chuyển reader/writer, quan sát fallback và loại bỏ đường cũ. Ví dụ xuyên suốt là đổi tên trường thời hạn hủy đơn trong database và API mà không làm gián đoạn API server, worker hay client đang chạy.

Sau bài học, bạn có thể:

- Phân biệt thay đổi cấu trúc dữ liệu, thay đổi hành vi và thay đổi contract của caller.
- Tìm writer, reader, consumer, job và client có thể vẫn dùng phiên bản cũ.
- Thiết kế migration theo expand → migrate → switch → contract.
- Giữ hai phiên bản code tương thích trong thời gian rolling deployment.
- Backfill dữ liệu theo lô, idempotent và có thể tiếp tục sau khi bị gián đoạn.
- Chuyển reader/writer mà không để dữ liệu mới và cũ lệch nhau.
- Dùng adapter, mapper, compatibility layer và feature flag đúng phạm vi.
- Kiểm thử behavior, schema, API và event contract qua nhiều phiên bản.
- Xác định điều kiện dừng, rollback và thời điểm xóa compatibility code.
- Đo tiến độ migration bằng số liệu có ý nghĩa thay vì chỉ dựa vào việc deploy thành công.

## 1. Ba thứ có thể thay đổi độc lập

Khi refactor một module, ta thường thay đổi đồng thời ba lớp. Cần gọi đúng tên để tránh gộp chúng thành một công việc khó kiểm soát.

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Dữ liệu (data)** | Thông tin được lưu và biểu diễn như thế nào? | Đổi cột `cancel_until_ms` thành `cancellation_deadline_ms` |
| **Hành vi (behavior)** | Hệ thống quyết định hoặc xử lý điều gì? | Đúng tại deadline thì đơn không còn được hủy |
| **Bên gọi (callers/consumers)** | Ai gọi API, đọc field hoặc phụ thuộc vào contract? | API controller, worker, mobile app, báo cáo và integration |

Ba phần liên quan nhưng không nên mặc định phải đổi cùng lúc.

- Có thể đổi tên cột mà giữ nguyên behavior.
- Có thể sửa behavior trong khi giữ nguyên schema và API.
- Có thể chuyển caller sang API mới trong khi server vẫn hỗ trợ API cũ.
- Có thể thay implementation bên trong mà không thay contract public.
- Có thể thêm một field mới và duy trì field cũ trong thời gian chuyển đổi.

**Tách các chiều thay đổi giúp biết chính xác bước nào gây lỗi và có thể rollback ở đâu.**

### 1.1. Data migration không đồng nghĩa với behavior change

Ví dụ, chuyển thời hạn hủy từ số milliseconds sang một kiểu timestamp có thể chỉ là thay đổi representation. Nếu cùng một thời điểm được biểu diễn chính xác, quyết định nghiệp vụ không đổi.

Nhưng nếu trong quá trình đó ta cũng đổi điều kiện từ `now < deadline` sang `now <= deadline`, behavior đã thay đổi tại thời điểm biên. Nếu có incident, khó biết nguyên nhân là conversion dữ liệu hay thay đổi quy tắc.

Quy tắc thực hành:

- Trước tiên xác định behavior hiện tại bằng test và ví dụ biên.
- Nếu cần sửa behavior, ghi rõ đó là một thay đổi riêng và có owner xác nhận.
- Khi chỉ di chuyển dữ liệu, bảo toàn semantics cũ.
- Nếu buộc phải kết hợp, tách commit/flag/rollout và có test chứng minh từng phần.

### 1.2. Caller có thể tồn tại ngoài repository hiện tại

Danh sách caller không chỉ gồm các nơi tìm được bằng search trong code:

- API controller và internal service.
- Background worker, cron job và scheduled task.
- Mobile app hoặc desktop app có thể không cập nhật cùng lúc.
- Frontend đã được cache hoặc deploy theo CDN.
- Consumer của message queue hoặc event stream.
- Script vận hành, data export và reporting.
- Partner integration hoặc webhook receiver.
- SQL view, stored procedure, ETL pipeline và dashboard.
- Một phiên bản ứng dụng cũ đang chạy trong rolling deployment.

Nếu không biết caller nào còn tồn tại, không thể tuyên bố contract cũ đã an toàn để xóa.

## 2. Ca nghiên cứu: đổi tên trường thời hạn hủy đơn

Giả sử bảng `orders` hiện lưu thời hạn hủy bằng cột `cancel_until_ms`, là epoch milliseconds. API và worker đều đọc trường này.

Một thay đổi thiết kế muốn dùng tên rõ hơn `cancellation_deadline_ms`, đồng thời domain model chuyển sang tên `cancellationDeadlineMs`. API public cũng muốn cung cấp field `cancellationDeadline`.

### 2.1. Contract hiện tại

- `cancel_until_ms` là số nguyên epoch milliseconds hoặc `NULL` nếu đơn không có hạn hủy.
- `status = 'PENDING'` là điều kiện cần để được hủy.
- Policy hiện tại từ chối hủy khi `now >= cancel_until_ms`.
- API cũ trả `cancelUntilMs`.
- Worker cũ đọc `cancel_until_ms` từ database.
- Mỗi order có một `id` ổn định.
- Database là PostgreSQL trong ví dụ.
- API server và worker có thể deploy khác thời điểm.
- Trong thời gian rollout, phiên bản cũ và mới có thể cùng chạy.

Ta muốn đổi tên field để thống nhất domain language, nhưng **không thay đổi quy tắc hủy đơn** trong migration này.

### 2.2. Trạng thái trước migration

```text
Database:
  orders.cancel_until_ms

API v1:
  response.cancelUntilMs

Worker v1:
  reads cancel_until_ms

Domain:
  order.cancelUntilMs

Policy:
  status == PENDING && now < cancelUntilMs
```

Các thành phần có coupling với tên cũ. Một lần rename trực tiếp có thể làm worker cũ query thất bại hoặc API consumer không đọc được response.

### 2.3. Mục tiêu sau migration

```text
Database:
  orders.cancellation_deadline_ms

API:
  response.cancellationDeadline

Domain:
  order.cancellationDeadlineMs

Policy:
  giữ nguyên semantics hiện tại

Compatibility:
  tên cũ còn hoạt động trong giai đoạn chuyển tiếp
```

Tên mới chỉ được coi là nguồn chính sau khi dữ liệu được backfill và các writer cũ đã được xử lý.

## 3. Bước chuẩn bị: khảo sát contract và caller

Không bắt đầu bằng migration SQL. Trước tiên lập bản đồ dependency.

### 3.1. Tìm tất cả reader và writer

Có thể dùng search trong repository:

```bash
rg -n "cancel_until_ms|cancelUntilMs|cancel_until" src/
rg -n "cancel_until_ms|cancelUntilMs|cancel_until" workers/
rg -n "cancel_until_ms|cancelUntilMs|cancel_until" tests/
```

Search là bước khám phá, không phải bằng chứng đầy đủ. Cần kiểm tra:

- Query được dựng động hoặc nằm trong ORM mapping.
- SQL view, stored procedure và migration script.
- Report/ETL ở repository khác.
- Consumer bên ngoài gọi API.
- Worker cũ còn chạy trong môi trường nào.
- Job có thể được retry bằng payload cũ.
- Cache hoặc persisted message có giữ schema cũ không.

Tạo một bảng ownership:

| Consumer/writer | Đọc field cũ? | Ghi field cũ? | Có thể deploy cùng API? | Owner |
| --- | --- | --- | --- | --- |
| API server | Có | Có | Có | Order team |
| Expiration worker | Có | Không | Không | Operations/Order |
| Reporting job | Có | Không | Có lịch riêng | Data team |
| Mobile client | Đọc API v1 | Không | Không đồng bộ | Client team |
| Partner webhook | Đọc payload cũ | Không | Theo partner | Integration team |

Bảng này cần được xác minh với owner. Không tự suy ra rằng một consumer đã biến mất chỉ vì không thấy trong repository.

### 3.2. Ghi lại behavior bằng characterization tests

Test hiện tại cần khóa semantics trước khi đổi representation:

```ts
type LegacyOrder = Readonly<{
  id: string;
  status: "PENDING" | "PAID" | "CANCELLED";
  cancelUntilMs: number | null;
}>;

function canCancelLegacy(
  order: LegacyOrder,
  nowMs: number
): boolean {
  return order.status === "PENDING"
    && order.cancelUntilMs !== null
    && nowMs < order.cancelUntilMs;
}
```

```ts
import { describe, expect, it } from "vitest";

describe("legacy cancellation behavior", () => {
  const deadline = 2_000_000;

  it("allows cancellation immediately before deadline", () => {
    expect(canCancelLegacy({
      id: "O-1",
      status: "PENDING",
      cancelUntilMs: deadline
    }, deadline - 1)).toBe(true);
  });

  it("rejects cancellation at the exact deadline", () => {
    expect(canCancelLegacy({
      id: "O-1",
      status: "PENDING",
      cancelUntilMs: deadline
    }, deadline)).toBe(false);
  });

  it("rejects cancellation after deadline", () => {
    expect(canCancelLegacy({
      id: "O-1",
      status: "PENDING",
      cancelUntilMs: deadline
    }, deadline + 1)).toBe(false);
  });

  it("rejects non-pending orders and missing deadlines", () => {
    expect(canCancelLegacy({
      id: "O-1",
      status: "PAID",
      cancelUntilMs: deadline
    }, deadline - 1)).toBe(false);

    expect(canCancelLegacy({
      id: "O-2",
      status: "PENDING",
      cancelUntilMs: null
    }, deadline - 1)).toBe(false);
  });
});
```

Đây là test contract của ví dụ. Trong hệ thống thật, hãy dùng behavior đã được xác nhận từ domain owner và test hiện hành; không biến một bug cũ thành contract chỉ vì nó đang tồn tại.

### 3.3. Xác định invariants dữ liệu

Trước khi chuyển dữ liệu, ghi rõ các điều kiện cần đúng:

- Mỗi order có một deadline cũ hoặc `NULL`.
- Nếu deadline có giá trị, đó là epoch milliseconds, không phải seconds.
- Giá trị mới phải bằng giá trị cũ trong giai đoạn chỉ đổi tên.
- Không tự tính lại deadline từ `created_at` nếu chưa chứng minh cùng semantics.
- `NULL` phải được giữ nguyên.
- Không thay đổi `status` hoặc các field khác.
- Backfill không ghi đè giá trị mới đã được tạo hợp lệ.
- Việc chuyển đổi phải có thể tiếp tục nếu job bị dừng.

Invariants giúp viết query kiểm tra và quyết định điều kiện hoàn tất.

## 4. Mô hình expand → migrate → switch → contract

```mermaid
flowchart TD
    A["Khóa behavior và lập danh sách caller"] --> B["EXPAND: thêm field/contract mới"]
    B --> C["Deploy compatibility writers/readers"]
    C --> D["DRAIN: chờ writer cũ ngừng hoạt động"]
    D --> E["MIGRATE: backfill theo lô"]
    E --> F["VERIFY: kiểm tra parity và completeness"]
    F --> G["SWITCH: chuyển reader/caller sang tên mới"]
    G --> H["OBSERVE: theo dõi fallback, lỗi và consumer cũ"]
    H --> I{"Còn reader/writer cũ?"}
    I -- "Có" --> H
    I -- "Không" --> J["CONTRACT: ngừng dual-write và xóa field/API cũ"]
    J --> K["Kiểm tra hậu migration và cập nhật tài liệu"]
```

Bốn giai đoạn có mục tiêu khác nhau:

- **Expand** tạo chỗ cho phiên bản mới nhưng không phá phiên bản cũ.
- **Migrate** làm dữ liệu mới đầy đủ và đúng.
- **Switch** chuyển traffic và quyền sở hữu sang representation mới.
- **Contract** loại bỏ phần tương thích cũ sau khi có bằng chứng không còn ai cần.

Không nên bỏ qua bước verify giữa migrate và switch.

## 5. EXPAND: thêm cấu trúc mới mà chưa xóa cấu trúc cũ

### 5.1. Thêm cột mới theo cách tương thích

Với PostgreSQL, ví dụ migration:

```sql
ALTER TABLE orders
ADD COLUMN cancellation_deadline_ms BIGINT NULL;
```

Cột mới nullable để row cũ vẫn hợp lệ. Không đổi tên hoặc xóa cột cũ ở cùng migration.

Trước khi chạy production, cần kiểm tra phiên bản PostgreSQL, kích thước bảng, lock behavior, thời gian migration và chiến lược deploy. Một câu lệnh DDL có thể cần lock; chạy thử trên dữ liệu có quy mô gần production và chọn maintenance/online strategy phù hợp.

### 5.2. Triển khai compatibility writer trước khi chuyển reader

Phiên bản tương thích vẫn coi field cũ là nguồn chuẩn nhưng ghi cả hai cột trong cùng transaction:

```ts
type OrderDeadlineInput = Readonly<{
  orderId: string;
  cancelUntilMs: number | null;
}>;

interface OrderDeadlineStore {
  updateDeadline(input: OrderDeadlineInput): Promise<void>;
}

class CompatibleOrderDeadlineStore implements OrderDeadlineStore {
  constructor(private readonly db: Database) {}

  async updateDeadline(input: OrderDeadlineInput): Promise<void> {
    await this.db.transaction(async tx => {
      await tx.execute(
        "UPDATE orders " +
        "SET cancel_until_ms = $1, " +
        "cancellation_deadline_ms = $1 " +
        "WHERE id = $2",
        [input.cancelUntilMs, input.orderId]
      );
    });
  }
}
```

Ví dụ giả định hai cột cùng nằm trong một database và một transaction. Nếu cập nhật hai hệ thống độc lập, không thể giả định một transaction bao trùm cả hai; cần outbox, retry, idempotency và reconciliation.

### 5.3. Vì sao chưa chuyển reader ngay?

Trong rolling deployment, có thể vẫn còn phiên bản cũ ghi `cancel_until_ms` nhưng không biết cột mới. Nếu phiên bản mới đọc `cancellation_deadline_ms` làm nguồn duy nhất, giá trị mới có thể `NULL` hoặc stale.

Trình tự an toàn:

1. Thêm cột mới.
2. Deploy compatibility writer tới mọi writer được kiểm soát.
3. Chờ phiên bản chỉ ghi cột cũ ngừng chạy.
4. Backfill những row chưa có giá trị mới.
5. Xác minh dữ liệu.
6. Sau đó mới chuyển reader sang cột mới.

Trong giai đoạn rolling deploy, cột cũ vẫn là nguồn chuẩn. Compatibility writer cập nhật cả hai để giữ parity.

### 5.4. Nếu cần fallback reader tạm thời

Một adapter có thể đọc cột mới, fallback sang cột cũ và ghi metric:

```ts
type DeadlineRecord = Readonly<{
  cancellationDeadlineMs: number | null;
  cancelUntilMs: number | null;
}>;

type DeadlineRead = Readonly<{
  value: number | null;
  usedLegacyFallback: boolean;
}>;

function readCompatibleDeadline(row: DeadlineRecord): DeadlineRead {
  if (row.cancellationDeadlineMs !== null) {
    return {
      value: row.cancellationDeadlineMs,
      usedLegacyFallback: false
    };
  }

  return {
    value: row.cancelUntilMs,
    usedLegacyFallback: true
  };
}
```

Fallback hữu ích trong rollout nhưng có thể che dữ liệu thiếu. Vì vậy, ghi lại số lần fallback, phân loại theo service/version và đặt điều kiện dừng. Không để fallback tồn tại vô thời hạn rồi coi migration đã hoàn tất.

## 6. MIGRATE: backfill dữ liệu theo lô

Backfill là thao tác đưa dữ liệu cũ sang representation mới. Với bảng lớn, không nên mặc định chạy một update không giới hạn trong giờ cao điểm.

### 6.1. Backfill phải idempotent

Một thao tác idempotent có thể chạy lại mà không làm thay đổi kết quả đã đúng. Trong ví dụ, chỉ copy giá trị cũ sang cột mới khi cột mới chưa có giá trị:

```sql
UPDATE orders
SET cancellation_deadline_ms = cancel_until_ms
WHERE cancellation_deadline_ms IS NULL
  AND cancel_until_ms IS NOT NULL;
```

Query này có thể chạy lại mà không ghi đè giá trị mới đã có. Tuy nhiên, nếu old field được phép `NULL`, phải xác minh `NULL` có nghĩa là “không có deadline” hay “chưa được backfill”. Có thể cần thêm trạng thái migration hoặc phân biệt bằng một predicate khác.

### 6.2. Backfill theo batch trên PostgreSQL

Ví dụ dùng CTE và `FOR UPDATE SKIP LOCKED` để nhiều worker không xử lý cùng một row trong batch:

```sql
WITH batch AS (
  SELECT id
  FROM orders
  WHERE cancellation_deadline_ms IS NULL
    AND cancel_until_ms IS NOT NULL
  ORDER BY id
  LIMIT 500
  FOR UPDATE SKIP LOCKED
)
UPDATE orders AS target
SET cancellation_deadline_ms = target.cancel_until_ms
FROM batch
WHERE target.id = batch.id;
```

Job có thể lặp query tới khi không còn row cần xử lý. Đây là ví dụ PostgreSQL; cú pháp và transaction behavior phải được kiểm tra theo phiên bản và workload thực tế.

### 6.3. Chọn kích thước batch

Batch quá lớn có thể:

- Giữ lock lâu.
- Tạo nhiều WAL.
- Tăng replication lag.
- Gây I/O spike.
- Ảnh hưởng transaction latency của ứng dụng.

Batch quá nhỏ có thể kéo dài migration và tăng overhead. Bắt đầu với kích thước bảo thủ, đo latency/replication lag/lock waits, rồi điều chỉnh. Có thể pause hoặc throttle job khi tải production tăng.

### 6.4. Theo dõi tiến độ và checkpoint

Một job backfill nên ghi:

- Số row đã xử lý.
- Số row còn lại theo predicate.
- Số row lỗi hoặc retry.
- Last processed key/checkpoint nếu dùng keyset pagination.
- Thời gian mỗi batch.
- Tốc độ xử lý và replication lag.
- Phiên bản job và migration run ID.

Không chỉ dựa vào “job exit code 0”. Cần query xác nhận dữ liệu sau khi job hoàn tất.

### 6.5. Không backfill bằng suy đoán

Nếu deadline cũ lưu epoch milliseconds, copy nguyên giá trị sang cột mới cùng đơn vị là phép chuyển đổi rõ. Nếu muốn đổi sang timestamp timezone-aware, cần xác định:

- Giá trị cũ là seconds hay milliseconds?
- Epoch UTC hay một local time đã bị chuyển đổi?
- Precision có bị mất không?
- `NULL` và sentinel value có semantics gì?
- Có giá trị ngoài range hoặc dữ liệu sai không?

Chuyển đổi đơn vị sai có thể tạo ngày ở tương lai xa hoặc quá khứ. Viết conversion tests với các mốc thực tế trước khi chạy trên toàn bảng.

## 7. VERIFY: xác minh parity và completeness

Sau backfill, kiểm tra dữ liệu bằng query độc lập.

### 7.1. Đếm row chưa được migrate

```sql
SELECT COUNT(*) AS rows_missing_new_deadline
FROM orders
WHERE cancel_until_ms IS NOT NULL
  AND cancellation_deadline_ms IS NULL;
```

Kết quả mong đợi là 0 sau khi backfill hoàn tất và mọi writer tương thích đã được triển khai.

### 7.2. Kiểm tra hai cột có khác nhau không

```sql
SELECT COUNT(*) AS mismatched_deadlines
FROM orders
WHERE cancellation_deadline_ms
      IS DISTINCT FROM cancel_until_ms;
```

`IS DISTINCT FROM` của PostgreSQL so sánh cả trường hợp `NULL`, hữu ích cho kiểm tra parity. Trong hệ quản trị khác, dùng cú pháp tương đương đã xác minh.

### 7.3. Kiểm tra phân bố và mẫu dữ liệu

```sql
SELECT
  COUNT(*) AS total_orders,
  COUNT(cancel_until_ms) AS legacy_non_null,
  COUNT(cancellation_deadline_ms) AS new_non_null,
  MIN(cancellation_deadline_ms) AS earliest_deadline,
  MAX(cancellation_deadline_ms) AS latest_deadline
FROM orders;
```

Ngoài aggregate, lấy mẫu row theo nhiều thời điểm, status và tenant. Aggregate có thể cho thấy số lượng khớp nhưng không phát hiện mọi sai lệch theo nhóm.

### 7.4. Đối chiếu ở tầng ứng dụng

Có thể chạy shadow read: đọc cả hai field, trả kết quả từ field đang là source of truth nhưng so sánh kết quả mới và cũ trong log/metric. Không để shadow path gây side effect hoặc thay đổi response.

Ví dụ:

```ts
type DeadlineComparison = Readonly<{
  legacy: number | null;
  candidate: number | null;
  matches: boolean;
}>;

function compareDeadlineValues(
  legacy: number | null,
  candidate: number | null
): DeadlineComparison {
  return {
    legacy,
    candidate,
    matches: legacy === candidate
  };
}
```

Trong production, tránh log dữ liệu cá nhân hoặc payload nhạy cảm. Chỉ ghi ID nội bộ phù hợp, mismatch category và trace correlation đã được kiểm soát.

### 7.5. Điều kiện verify phải được ghi trước

Ví dụ acceptance criteria:

- Số row cần migrate còn thiếu = 0.
- Số mismatch giữa hai cột = 0 trong phạm vi đã xác định.
- Mọi writer production đã chạy compatibility version.
- Shadow comparison không có mismatch trong một khoảng quan sát đủ đại diện.
- Không có query/report phụ thuộc field mới chưa được cập nhật.
- Replication lag và latency trở lại mức chấp nhận.
- Có kế hoạch rollback đã thử.

Không chọn “đợi vài phút” nếu consumer có chu kỳ chạy hàng ngày hoặc mobile client có thể offline nhiều tuần. Khoảng quan sát cần theo lifecycle của consumer.

## 8. SWITCH: chuyển reader và caller sang contract mới

Chỉ chuyển nguồn đọc sau khi dữ liệu mới đã đủ và writer cũ không còn có thể tạo giá trị mới chỉ ở cột cũ.

### 8.1. Chuyển domain mapper trước khi đổi toàn bộ caller

Có thể tạo mapper tương thích:

```ts
type LegacyOrderRow = Readonly<{
  id: string;
  status: "PENDING" | "PAID" | "CANCELLED";
  cancel_until_ms: number | null;
}>;

type NewOrderRow = Readonly<{
  id: string;
  status: "PENDING" | "PAID" | "CANCELLED";
  cancellation_deadline_ms: number | null;
}>;

type Order = Readonly<{
  id: string;
  status: "PENDING" | "PAID" | "CANCELLED";
  cancellationDeadlineMs: number | null;
}>;

function mapNewOrderRow(row: NewOrderRow): Order {
  return {
    id: row.id,
    status: row.status,
    cancellationDeadlineMs: row.cancellation_deadline_ms
  };
}
```

Mapper là boundary giữa persistence schema và domain model. Caller domain không cần biết tên cột SQL.

### 8.2. Chuyển reader theo từng nhóm

Thay vì bật toàn bộ cùng lúc:

1. Chuyển một query path hoặc một worker canary sang field mới.
2. Theo dõi kết quả, fallback và error rate.
3. Chuyển API read path.
4. Chuyển reporting/ETL đã xác nhận.
5. Chuyển các caller còn lại theo owner và release schedule.
6. Sau mỗi bước, kiểm tra parity và business metrics.

Nếu có feature flag, flag nên kiểm soát **read source** hoặc rollout group rõ ràng. Không để một flag thay đổi đồng thời schema, policy và response contract mà không thể xác định nguyên nhân.

### 8.3. API contract có thể cần một giai đoạn tương thích riêng

Database field mới không bắt buộc API phải đổi ngay. API v1 có thể tiếp tục trả:

```json
{
  "id": "O-1",
  "cancelUntilMs": 2000000
}
```

API v2 hoặc response mở rộng có thể thêm:

```json
{
  "id": "O-1",
  "cancelUntilMs": 2000000,
  "cancellationDeadline": 2000000
}
```

Trong thời gian chuyển, server có thể map cả hai field từ một domain value duy nhất. Tránh duy trì hai giá trị trong memory mà không có source of truth.

Nếu request có cả field cũ và mới, cần quy định rõ:
- Field nào được ưu tiên?
- Nếu hai giá trị khác nhau thì reject hay chọn theo version?
- Có log deprecation usage không?
- Khi nào ngừng chấp nhận field cũ?

Không nên âm thầm chọn một giá trị trong trường hợp conflict.

### 8.4. Caller migration có thể lâu hơn server migration

Web frontend có thể deploy nhanh nhưng mobile app offline. Partner integration có lịch release riêng. Event consumer có thể chạy phiên bản cũ đến khi được restart.

Hãy xác định:
- Consumer nào có deadline hỗ trợ.
- Consumer nào cần API versioning.
- Consumer nào cần compatibility adapter.
- Consumer nào phải gửi version/schema ID.
- Ai xác nhận đã chuyển.
- Metric nào chứng minh không còn traffic theo contract cũ.

Không xóa response field cũ chỉ vì codebase server không còn tham chiếu nó.

## 9. Hành vi mới cần triển khai theo thứ tự riêng

Một migration dữ liệu có thể đi kèm mong muốn đổi behavior. Ví dụ, team muốn thay policy từ “hủy trước deadline” sang “hủy đến hết ngày theo timezone của khách hàng”. Đây không còn là rename field.

### 9.1. Tách behavior change khỏi data migration

Thứ tự an toàn thường là:

1. Khóa behavior cũ bằng test.
2. Hoàn thành data/schema compatibility mà không đổi kết quả.
3. Chuyển reader/caller sang model mới.
4. Xác nhận behavior mới có đặc tả và owner.
5. Triển khai behavior mới riêng, có test boundary.
6. Rollout theo flag/canary nếu rủi ro cao.
7. Quan sát metric và lỗi.
8. Chỉ xóa behavior fallback khi không còn cần rollback.

Nếu buộc phải chuyển đổi representation và behavior cùng lúc, tạo mapping rõ giữa version cũ/mới và test mọi boundary. Không dùng tên field mới để ngầm thay đổi ý nghĩa.

### 9.2. Feature flag không thay thế data compatibility

Flag có thể bật/tắt cách đọc hoặc quyết định policy, nhưng không thể khôi phục dữ liệu đã bị xóa hoặc làm phiên bản cũ hiểu schema mới. Trước khi bật flag, cần bảo đảm:
- Cả hai code path có dữ liệu hợp lệ.
- Reader/writer compatibility được giữ.
- Flag có owner, default và thời điểm loại bỏ.
- Rollback đã được thử.
- Metric cho biết request đang dùng path nào.

### 9.3. Canary và progressive rollout

Có thể chuyển một tỷ lệ nhỏ traffic hoặc một nhóm tenant trước. Theo dõi:
- Tỷ lệ lỗi.
- Tỷ lệ fallback.
- Mismatch giữa path cũ/mới.
- Business outcome như tỷ lệ hủy thành công.
- Latency và database load.
- Error rate theo app version/consumer.

Không chỉ nhìn aggregate toàn hệ thống vì một tenant hoặc một consumer cũ có thể gặp lỗi riêng.

## 10. Chuyển behavior và callers bằng Branch by Abstraction

Khi thay một implementation lớn, không nhất thiết phải tạo một nhánh Git dài ngày. **Branch by Abstraction** tạo một interface hoặc seam ổn định, rồi chuyển dần implementation phía sau.

### 10.1. Trước: caller gọi implementation cũ trực tiếp

```ts
class OrderService {
  async canCancel(orderId: string, nowMs: number): Promise<boolean> {
    const row = await this.db.findOrder(orderId);
    if (!row) return false;

    return row.status === "PENDING"
      && nowMs < row.cancel_until_ms;
  }
}
```

Nếu API, worker và CLI đều chứa logic tương tự, mỗi caller có thể tạo ra một biến thể.

### 10.2. Thêm abstraction với contract giữ nguyên

```ts
interface CancellationEligibility {
  canCancel(order: Order, nowMs: number): boolean;
}

class LegacyCancellationEligibility implements CancellationEligibility {
  canCancel(order: Order, nowMs: number): boolean {
    return order.status === "PENDING"
      && order.cancellationDeadlineMs !== null
      && nowMs < order.cancellationDeadlineMs;
  }
}
```

Các caller phụ thuộc vào interface. Ban đầu adapter có thể bọc implementation cũ để không đổi behavior.

### 10.3. Thay implementation mới phía sau abstraction

```ts
class PolicyCancellationEligibility implements CancellationEligibility {
  constructor(private readonly policy: CancellationPolicy) {}

  canCancel(order: Order, nowMs: number): boolean {
    return this.policy.evaluate(order, nowMs).allowed;
  }
}
```

Sau khi test và rollout, composition root có thể lắp implementation mới. Caller không phải đổi cùng lúc với implementation.

### 10.4. Khi Branch by Abstraction hữu ích?

- Nhiều caller phụ thuộc vào một implementation cũ.
- Cần chuyển dần một service hoặc repository.
- Không thể deploy mọi consumer cùng lúc.
- Muốn so sánh behavior cũ/mới.
- Cần giữ compatibility trong lúc migration.

Không tạo interface chỉ để bọc một method nếu không có biến thể, boundary hoặc kế hoạch chuyển đổi thực tế. Abstraction cần diễn đạt contract ổn định, không phản chiếu mọi chi tiết implementation.

## 11. Event và message schema cũng cần expand-and-contract

Database không phải nơi duy nhất có phiên bản dữ liệu. Message broker có thể giữ message cũ trong queue hoặc replay event từ lịch sử.

### 11.1. Consumer-first hay producer-first?

Nếu producer phát field mới mà consumer cũ không hiểu, message có thể bị reject hoặc xử lý sai. Một thứ tự phổ biến:

1. Mở rộng consumer để chấp nhận schema cũ và mới.
2. Deploy consumer tương thích.
3. Cập nhật producer phát field mới (có thể giữ field cũ).
4. Chờ queue cũ drain hoặc bảo đảm consumer đọc cả hai version.
5. Đo số message theo schema version.
6. Ngừng field cũ khi không còn message/consumer phụ thuộc.
7. Xóa compatibility code sau retention/replay window.

Thứ tự cụ thể phụ thuộc schema registry, broker và guarantee của hệ thống. Với một số protocol, consumer cũ có thể bỏ qua field không biết; với protocol khác, thay đổi là breaking. Kiểm tra compatibility rule thực tế.

### 11.2. Version event rõ ràng

```ts
type OrderCancelledV1 = Readonly<{
  type: "OrderCancelled";
  version: 1;
  orderId: string;
  cancelledAtMs: number;
}>;

type OrderCancelledV2 = Readonly<{
  type: "OrderCancelled";
  version: 2;
  orderId: string;
  cancelledAt: string;
  reason: "CUSTOMER_REQUEST" | "EXPIRED";
}>;
```

Consumer có thể parse theo version rồi map về một internal command/event. Đừng để domain logic rải `if (version === 1)` ở nhiều nơi.

### 11.3. Idempotency và replay

Migration consumer có thể nhận lại message do retry hoặc replay. Xử lý phải idempotent hoặc có deduplication key phù hợp. Nếu cùng event được diễn giải khác sau khi deploy code mới, cân nhắc:
- Event có chứa snapshot đủ để giữ semantics lịch sử không?
- Consumer mới có phải xử lý event cũ theo policy mới không?
- Có cần upcaster chuyển schema cũ sang schema nội bộ mới không?
- Có thể replay an toàn không?
- Side effect đã thực hiện có được lặp không?

**Schema compatibility không tự bảo đảm behavioral compatibility.**

## 12. ROLLBACK: quay lại phiên bản cũ mà không mất dữ liệu

Rollback cần được thiết kế trước khi deploy. Một bản build cũ có thể không đọc schema mới hoặc không hiểu dữ liệu mới.

### 12.1. Rollback theo giai đoạn

| Giai đoạn | Có thể rollback code? | Điều kiện |
| --- | --- | --- |
| Sau expand | Thường có | Cột mới chưa được yêu cầu bởi code cũ; cột cũ còn nguyên |
| Sau compatibility writer | Có | Writer vẫn giữ field cũ đồng bộ |
| Sau backfill | Thường có | Cột cũ còn nguyên và dữ liệu chưa bị xóa |
| Sau switch reader | Có nếu compatibility còn | Code cũ vẫn đọc field cũ đầy đủ |
| Sau ngừng dual-write | Khó hơn | Phải backfill ngược hoặc giữ writer tương thích |
| Sau drop cột cũ | Không thể rollback đơn giản | Cần restore/migration ngược và có thể mất dữ liệu phát sinh sau đó |

Rollback không nhất thiết là chạy migration ngược. Với data migration, **forward fix** có thể an toàn hơn nếu dữ liệu đã được ghi theo schema mới.

### 12.2. Không drop field cũ quá sớm

Giữ field cũ cho tới khi:
- Không còn binary cũ có thể chạy.
- Không còn reader/writer bên ngoài.
- Backfill và parity được xác nhận.
- Consumer/API deprecation window đã kết thúc.
- Snapshot/backup và restore path đã được thử.
- Team chấp nhận rằng rollback về binary cũ không còn trực tiếp.

### 12.3. Flag rollback có giới hạn

Tắt feature flag có thể chuyển traffic về path cũ, nhưng nếu path cũ không còn được ghi hoặc schema đã drop, flag không cứu được. Flag cần được kiểm thử ở trạng thái bật và tắt trong **mỗi giai đoạn migration**.

## 13. CONTRACT: loại bỏ đường tương thích cũ

Contract là giai đoạn dễ bị trì hoãn hoặc thực hiện quá sớm. Giữ compatibility vô thời hạn tạo code phức tạp; xóa trước khi mọi consumer chuyển xong gây downtime.

### 13.1. Điều kiện trước khi xóa

- Search trong mọi repository và catalog consumer đã được kiểm tra.
- Không còn writer nào chỉ cập nhật field cũ.
- Không còn reader/API client hợp lệ cần field cũ.
- Metric usage của contract cũ bằng 0 trong khoảng thời gian đại diện.
- Scheduled jobs, retry queues và replay windows đã qua.
- Data parity và backup/restore được xác nhận.
- Owner các consumer đã xác nhận chuyển.
- Rollback strategy sau khi drop đã được thống nhất.

### 13.2. Ngừng ghi cũ trước khi xóa cũ

Một thứ tự ví dụ:

1. Chuyển mọi reader sang field mới.
2. Chuyển mọi writer sang field mới.
3. Ngừng dual-write cũ sau khi không còn binary/consumer cũ.
4. Theo dõi trong thời gian đã định.
5. Xóa field cũ ở migration riêng.
6. Xóa mapper, DTO field và compatibility tests cũ.
7. Cập nhật tài liệu/API schema.

Không xóa field cũ cùng deployment đầu tiên có field mới.

### 13.3. Dọn compatibility code

Sau khi contract cũ không còn consumer, xóa:
- Legacy read fallback.
- Dual-write logic.
- API alias cũ.
- Event upcaster chỉ còn phục vụ schema đã hết retention.
- Feature flag và nhánh code cũ.
- Metric deprecation tạm thời.

Ghi nhận quyết định và thời điểm xóa trong PR. Compatibility layer không được biến thành một nhánh vĩnh viễn không ai sở hữu.

## 14. Kiểm thử migration nhiều phiên bản

Test một phiên bản đơn lẻ không đủ cho migration có rolling deployment.

### 14.1. Ma trận tương thích

| Writer | Reader | Kỳ vọng |
| --- | --- | --- |
| Old | Old | Behavior cũ hoạt động |
| Compatibility | Old | Field cũ luôn được cập nhật |
| Compatibility | New | Field mới hợp lệ sau backfill |
| New | Compatibility | Adapter mới vẫn hỗ trợ consumer cũ |
| New | New | Contract cuối hoạt động |
| Old | New | Chỉ an toàn nếu new reader có fallback hoặc writer cũ đã drain |

Ma trận cần được điều chỉnh theo kiến trúc thực tế. Đừng giả định mọi cặp version đều phải tương thích; hãy xác định rõ cặp nào có thể cùng tồn tại trong rollout.

### 14.2. Test migration SQL

Kiểm tra:
- Row có giá trị cũ được copy đúng.
- Row `NULL` giữ semantics.
- Chạy backfill hai lần cho cùng kết quả.
- Backfill không ghi đè giá trị mới.
- Row mới tạo trong lúc migration được compatibility writer cập nhật.
- Batch retry sau rollback không làm sai dữ liệu.
- Unique/index/constraint không bị vi phạm.
- Migration chạy được trên snapshot schema/data đại diện.

### 14.3. Test API compatibility

- Response cũ vẫn có field cũ trong thời gian deprecation.
- Response mới có field mới và cùng giá trị.
- Request cũ được parse đúng.
- Request mới được parse đúng.
- Nếu cả hai field cùng xuất hiện nhưng khác nhau, hệ thống xử lý theo contract đã công bố.
- Error code và status không đổi ngoài chủ đích.

### 14.4. Test behavior không bị đổi ngoài ý muốn

Dùng contract tests và boundary cases. Với ví dụ cancellation:
- Trước deadline một millisecond.
- Đúng tại deadline.
- Sau deadline một millisecond.
- `NULL` deadline.
- Order không còn pending.
- Clock sai hoặc timestamp ngoài range.
- API và worker gọi cùng policy.

### 14.5. Test rollback và recovery

Mô phỏng:
- Backfill bị dừng giữa chừng.
- Một batch bị retry.
- Phiên bản mới deploy lỗi.
- Worker cũ khởi động lại từ queue.
- Replication lag vượt ngưỡng.
- Feature flag bị tắt.
- Một consumer gửi field cũ sau khi switch bắt đầu.

Test recovery cho biết migration có thể tiếp tục hoặc quay lại trạng thái an toàn không.

## 15. Quan sát migration trong production

### 15.1. Metric nên theo dõi

| Metric | Câu hỏi |
| --- | --- |
| Rows pending backfill | Còn bao nhiêu dữ liệu chưa migrate? |
| Rows mismatched | Hai representation có lệch nhau không? |
| Legacy fallback count | Reader mới còn phải dùng field cũ không? |
| Legacy API usage | Consumer nào còn gọi contract cũ? |
| Old writer heartbeat/version | Binary cũ còn hoạt động không? |
| Backfill throughput | Job tiến triển với tốc độ nào? |
| Replication lag | Backfill ảnh hưởng replica không? |
| DB lock/latency | Migration gây ảnh hưởng query production không? |
| Error rate by version | Phiên bản nào gặp lỗi? |
| Business outcome | Tỷ lệ hủy/đơn lỗi có thay đổi bất thường không? |

### 15.2. Alert và stop condition

Đặt ngưỡng dừng trước rollout:
- Mismatch vượt 0 hoặc ngưỡng đã được owner chấp thuận.
- Error rate tăng rõ ở canary.
- Replication lag hoặc lock wait vượt giới hạn vận hành.
- Fallback tăng sau khi kỳ vọng đã về 0.
- Business metric thay đổi ngoài dự kiến.
- Một consumer cũ chưa có owner/plan.

Khi stop, pause backfill hoặc rollout theo runbook. Không tiếp tục chỉ vì job đã chạy được một nửa.

### 15.3. Log có thể giải thích phiên bản nào được dùng

Log/trace nên có version, migration stage, path selection và correlation ID. Tránh log toàn bộ payload hoặc thông tin cá nhân. Với dữ liệu nhạy cảm, ghi trạng thái/mismatch code thay vì giá trị thực.

## 16. Các lỗi thường gặp khi di chuyển theo thứ tự

### 16.1. Rename/drop trực tiếp

Đổi tên cột và deploy code mới trong một lần khiến binary cũ không còn chạy được. Dùng expand-and-contract khi có version overlap.

### 16.2. Switch reader trước khi backfill xong

Reader mới thấy `NULL` hoặc dữ liệu cũ, tạo quyết định sai. Verify completeness/parity trước khi switch.

### 16.3. Backfill trước khi kiểm soát writer cũ

Job copy dữ liệu xong nhưng binary cũ tiếp tục cập nhật field cũ, field mới trở nên stale. Drain old writers hoặc duy trì một compatibility strategy có kiểm soát.

### 16.4. Dual-write không atomic

Ghi database cũ thành công nhưng database mới thất bại, hoặc ngược lại. Nếu cùng DB, dùng transaction; nếu qua service/broker, dùng outbox, retry, idempotency và reconciliation thay vì giả định distributed transaction.

### 16.5. Backfill ghi đè dữ liệu mới

Một job chạy chậm có thể copy snapshot cũ lên giá trị mới vừa được cập nhật. Dùng predicate có điều kiện, version/checkpoint hoặc row locking phù hợp; kiểm tra race giữa app writer và backfill.

### 16.6. Fallback che migration thiếu

Reader fallback sang field cũ khiến ứng dụng có vẻ hoạt động trong khi cột mới chưa hoàn chỉnh. Ghi metric và có deadline/stop condition cho fallback.

### 16.7. Thay behavior cùng schema

Khi output thay đổi, khó phân biệt lỗi conversion với lỗi policy. Giữ semantics trong migration cấu trúc; phát hành behavior change riêng nếu có thể.

### 16.8. Chỉ cập nhật caller trong cùng repository

Mobile, partner, reporting và consumer ở repository khác có thể vẫn dùng contract cũ. Lập danh sách consumer và theo dõi usage.

### 16.9. Xóa feature flag nhưng giữ nhánh cũ không ai kiểm thử

Một nhánh compatibility không có test dễ hỏng theo thời gian. Hoặc giữ với owner và test, hoặc xóa khi hết nhu cầu.

### 16.10. Rollback sau khi dữ liệu đã mất

Nếu drop cột cũ hoặc chuyển đổi lossy, quay về binary cũ không khôi phục được dữ liệu. Phải xác định điểm không thể rollback trực tiếp trước khi contract.

### 16.11. Dùng migration script không thể tiếp tục

Job không có checkpoint hoặc idempotency có thể phải chạy lại toàn bảng, gây tải lớn. Thiết kế batch có thể resume và quan sát được.

### 16.12. Không kiểm tra persisted messages và cache

Queue, cache, search index và object storage có thể giữ schema cũ lâu hơn deployment. Xác định retention, replay và invalidation strategy.

## 17. Workflow thực hiện một migration an toàn

```mermaid
flowchart TD
    A["Mô tả thay đổi data, behavior, caller"] --> B["Khảo sát mọi reader/writer/consumer"]
    B --> C["Khóa contract bằng tests và invariants"]
    C --> D["Expand schema/API tương thích"]
    D --> E["Deploy compatibility writers/readers"]
    E --> F["Drain old writers hoặc kiểm soát source of truth"]
    F --> G["Backfill idempotent theo batch"]
    G --> H["Verify completeness, parity, performance"]
    H --> I["Switch readers và callers theo nhóm"]
    I --> J["Observe fallback, version, business metrics"]
    J --> K{"Consumer cũ còn hoạt động?"}
    K -- "Có" --> J
    K -- "Không" --> L["Contract: ngừng dual-write, xóa field cũ"]
    L --> M["Xóa compatibility code và cập nhật docs"]
```

### Bước 1 — Mô tả riêng ba thay đổi

Ghi rõ dữ liệu nào đổi, behavior nào đổi, caller nào cần chuyển. Nếu chỉ rename representation, xác nhận behavior không đổi.

### Bước 2 — Lập danh sách reader/writer/consumer

Tìm trong code, query, job, message queue, client và integration. Ghi owner, release cadence và cách đo usage.

### Bước 3 — Khóa contract và invariants

Viết characterization tests, boundary tests và data invariants. Xác nhận null semantics, units, precision, ordering và side effects.

### Bước 4 — Expand trước

Thêm field/API/contract mới theo cách phiên bản cũ vẫn hoạt động. Không drop hoặc rename trực tiếp khi old consumer còn tồn tại.

### Bước 5 — Deploy compatibility code

Reader/writer mới hiểu contract cũ; writer cập nhật cả hai representation khi cần. Xác định source of truth trong từng giai đoạn.

### Bước 6 — Drain writer cũ

Xác nhận không còn binary chỉ ghi dữ liệu cũ, hoặc có một cơ chế đồng bộ khác được chứng minh. Theo dõi heartbeat/version, không chỉ thời điểm deploy.

### Bước 7 — Backfill và verify

Chạy batch idempotent, theo dõi tiến độ, kiểm tra mismatch và completeness, sample dữ liệu và hiệu năng. Pause nếu vượt stop condition.

### Bước 8 — Switch caller/reader từng nhóm

Dùng canary hoặc feature flag có owner. Giữ mapping tương thích và theo dõi fallback/usage. Không đổi behavior ngoài phạm vi đã xác nhận.

### Bước 9 — Quan sát và quyết định contract

Chờ đủ lifecycle của scheduled job, mobile client, partner hoặc message retention. Thu thập xác nhận của owner và số liệu usage.

### Bước 10 — Contract và dọn dẹp

Ngừng dual-write, xóa alias/field/adapter cũ trong migration riêng, xóa flag và cập nhật tài liệu. Kiểm tra code search và database schema sau khi deploy.

## 18. Bài tập vận dụng

### Bài tập A — Rename cột trong rolling deployment

Một API server mới đọc `new_name`, worker cũ vẫn đọc `old_name`. Thứ tự deploy nào an toàn?

*Gợi ý:* Expand cột mới; deploy compatibility writer; drain worker cũ; backfill/verify; switch reader; chờ consumer cũ rồi contract.

### Bài tập B — Backfill và writer đồng thời

Job backfill copy giá trị cũ trong khi API đang cập nhật deadline mới. Làm sao tránh backfill ghi đè giá trị mới?

*Gợi ý:* Writer cập nhật cả hai trong transaction; backfill chỉ cập nhật row có field mới `NULL` hoặc dùng version/lock phù hợp; kiểm tra race và parity.

### Bài tập C — `NULL` có hai ý nghĩa

Trong schema cũ, `cancel_until_ms = NULL` có nghĩa không có deadline. Trong schema mới, `NULL` được dùng để đánh dấu chưa backfill. Có thể copy trực tiếp không?

*Gợi ý:* Không thể phân biệt hai nghĩa bằng một giá trị. Cần migration marker, trạng thái riêng hoặc mapping xác định; không suy diễn từ `NULL`.

### Bài tập D — Behavior thay đổi đúng mốc deadline

Trong lúc rename field, team muốn cho phép hủy đúng tại deadline. Làm cùng migration được không?

*Gợi ý:* Đây là behavior change. Khóa semantics cũ, hoàn thành migration representation, sau đó phát hành policy mới với test boundary và rollout riêng hoặc có versioning rõ.

### Bài tập E — Mobile client offline

API server đã bỏ field cũ nhưng một số mobile client offline vài tuần. Làm sao xử lý?

*Gợi ý:* Giữ response alias hoặc API version cũ trong deprecation window; đo usage theo client version; thông báo deadline; không xóa field chỉ dựa trên server deployment.

### Bài tập F — Dual-write qua hai service

Một request phải ghi database đơn hàng và hệ thống billing. Có thể dùng hai lệnh ghi tuần tự rồi coi thành công nếu cả hai trả về không lỗi?

*Gợi ý:* Không có atomicity giữa hai hệ thống. Xem outbox/saga, idempotency, retry, reconciliation và trạng thái partial success.

### Bài tập G — Event schema mới

Producer muốn đổi `cancelledAtMs` thành `cancelledAt` ISO string. Consumer cũ chưa deploy. Thứ tự nào an toàn?

*Gợi ý:* Mở rộng consumer trước để hiểu cả hai schema; sau đó producer phát field mới/dual field; đo consumer/version và chờ replay/retention window trước khi bỏ field cũ.

### Bài tập H — Fallback luôn được dùng

Sau switch, metric cho thấy 8% request vẫn fallback sang cột cũ. Có thể drop cột cũ không?

*Gợi ý:* Chưa. Xác định consumer/version/row nào thiếu; kiểm tra backfill, old writer và code path. Đặt owner và điều kiện fallback về 0 trước contract.

### Bài tập I — Backfill bị dừng giữa chừng

Job đã xử lý 60% bảng rồi process bị kill. Thiết kế nào giúp chạy tiếp an toàn?

*Gợi ý:* Predicate idempotent, batch checkpoint, retry, row count và query remaining. Không dựa vào một offset dễ bỏ sót khi dữ liệu thay đổi.

### Bài tập J — Rollback sau khi ngừng dual-write

Phiên bản mới chỉ ghi field mới; sau đó cần rollback về binary cũ. Cần chuẩn bị gì?

*Gợi ý:* Có thể backfill ngược hoặc tiếp tục dual-write trong rollback window. Nếu field cũ đã drop, rollback cần migration/restore; đánh dấu điểm không thể rollback đơn giản.

### Bài tập K — Chuyển policy và schema cùng lúc

Một PR đổi tên cột, đổi timezone semantics và đổi điều kiện biên. Reviewer khó xác định lỗi ở đâu. Nên chia thế nào?

*Gợi ý:* Tách representation migration, policy change và caller migration thành các bước có contract/tests riêng. Nếu bắt buộc kết hợp, dùng test matrix và rollout controls cho từng chiều.

### Bài tập L — Consumer không có telemetry

Một partner đọc field cũ nhưng không gửi client version hoặc usage event. Làm sao biết có thể xóa field?

*Gợi ý:* Cần phối hợp xác nhận với partner, gateway/access logs phù hợp hoặc deprecation endpoint/version. Thiếu telemetry không phải bằng chứng không có consumer.

### Phiếu kế hoạch migration

```text
Thay đổi:                    Data / Behavior / Caller
Contract hiện tại:           Input, output, error, side effects
Contract đích:                Schema, API/event, domain model
Source of truth từng giai đoạn:
Readers:                      Service, job, client, report, partner
Writers:                      API, worker, script, integration
Owners/release cadence:       Nhóm chịu trách nhiệm và lịch triển khai
Expand:                       Field/API mới, compatibility plan
Compatibility version:        Read/write mapping và transaction
Drain condition:              Bằng chứng writer cũ đã dừng
Backfill:                     Predicate, batch, checkpoint, retry
Verification:                 Completeness, parity, sample, performance
Switch:                       Canary, flag, caller group, fallback
Behavior change:              Tách riêng hay version hóa
Rollback:                     Code/data rollback và điểm không thể quay lại
Contract condition:           Consumer cũ = 0 trong cửa sổ đại diện
Cleanup:                      Drop field, alias, adapter, flag, docs
Owner/on-call:                 Người quyết định pause/rollback
```

## Ghi nhớ

**Di chuyển dữ liệu, hành vi và bên gọi theo thứ tự an toàn bằng cách mở rộng contract trước, chuyển đổi có kiểm soát, xác minh rồi mới loại bỏ đường cũ.** Khảo sát mọi reader/writer/consumer; khóa behavior và invariants bằng test; thêm schema/API mới mà phiên bản cũ vẫn hoạt động; triển khai compatibility writer; drain writer cũ; backfill idempotent theo lô; kiểm tra completeness và parity; chuyển reader/caller từng nhóm; theo dõi fallback và business metrics; cuối cùng mới contract field, API hoặc event cũ. Giữ behavior change riêng với representation migration nếu có thể. Thiết kế rollback, retry, idempotency và stop condition trước khi chạy production. Kết quả tốt là **phiên bản cũ và mới có thể cùng tồn tại trong giai đoạn chuyển tiếp, dữ liệu không bị mất hoặc lệch, và contract cũ chỉ bị xóa khi có bằng chứng mọi consumer đã rời đi**.
