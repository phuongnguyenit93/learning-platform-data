# Kiểm chứng vòng đời đối tượng và thời điểm cấp phát tài nguyên

Một thiết kế có thể đúng về kết quả nghiệp vụ nhưng vẫn gây rủi ro nếu **đối tượng được tạo quá sớm, sống lâu hơn dữ liệu mà nó giữ, hoặc tài nguyên không được giải phóng đúng lúc**. Database connection mở ngay khi ứng dụng khởi động có thể bị giữ dù không dùng; một object singleton giữ dữ liệu của request trước có thể làm rò rỉ trạng thái giữa người dùng; một cache không có chính sách hết hạn có thể làm bộ nhớ tăng liên tục.

Khi refactor, cần xác định rõ **ai tạo đối tượng, ai sở hữu nó, nó sống trong phạm vi nào, khi nào tài nguyên được cấp phát và ai chịu trách nhiệm giải phóng**. Những câu hỏi này giúp nhận ra các vấn đề ẩn sau Temporary Field, Large Class, Long Method, Global State hoặc các abstraction quản lý tài nguyên không rõ ràng.

Trong chương **Rủi ro và đánh đổi** của học phần Code Smell, bài này hướng dẫn kiểm chứng vòng đời đối tượng và thời điểm cấp phát tài nguyên bằng ngữ cảnh sử dụng, test, trace và metrics. Mục tiêu là chọn thời điểm tạo phù hợp với nhu cầu, quản lý ownership minh bạch và cân bằng chi phí khởi tạo với latency, memory, concurrency và độ phức tạp vận hành.

Sau bài học, bạn có thể:

- Phân biệt vòng đời object với vòng đời tài nguyên mà object đang giữ.
- Xác định ownership, lifetime scope và trách nhiệm dispose/close.
- Phân tích đánh đổi giữa eager allocation và lazy allocation.
- Phát hiện lifetime mismatch giữa singleton, request-scoped và transient dependencies.
- Thiết kế cache, pool và lazy initialization có giới hạn, có quan sát.
- Kiểm tra đường thành công, lỗi, timeout, cancellation và concurrency.
- Dùng allocation count, heap, GC, latency và active-resource metrics để xác minh quyết định.
- Refactor từng bước mà vẫn bảo toàn behavior và không tạo resource leak.

## 1. Vòng đời đối tượng và vòng đời tài nguyên

**Object lifecycle** mô tả các giai đoạn của một đối tượng: được tạo, khởi tạo, sử dụng, chuyển trạng thái, ngừng sử dụng và cuối cùng được thu hồi hoặc giải phóng. Với ngôn ngữ có garbage collector, bộ nhớ của object có thể được thu hồi tự động khi không còn reachable; nhưng điều đó không tự động đóng file, socket, transaction hoặc database connection.

**Resource lifecycle** mô tả vòng đời của tài nguyên bên ngoài hoặc tài nguyên hữu hạn: mở, sử dụng, commit/rollback nếu cần, rồi đóng hoặc trả lại pool. Ví dụ:

- File handle cần được đóng.
- Database connection cần được trả về pool.
- Transaction cần commit hoặc rollback.
- Lock/semaphore cần được release.
- Timer/subscription/event listener cần được hủy.
- Temporary file cần được xóa khi không còn cần.
- Stream/socket cần kết thúc đúng giao thức.

Một object có thể vẫn tồn tại sau khi tài nguyên đã đóng; ngược lại, object có thể bị bỏ tham chiếu nhưng tài nguyên bên ngoài vẫn đang mở do không có cleanup.

### 1.1. Ba thời điểm cần phân biệt

1. **Allocation time:** khi bộ nhớ/object hoặc tài nguyên được tạo/cấp phát.
2. **Use time:** khi object/tài nguyên thực sự được dùng.
3. **Release time:** khi tài nguyên được đóng, trả về pool hoặc trạng thái không còn được sở hữu.

Ví dụ một `ReportExporter` được tạo khi ứng dụng khởi động, nhưng chỉ chạy mỗi đêm. Nếu constructor mở connection ngay, allocation time cách xa use time nhiều giờ. Nếu không có shutdown hook hoặc dispose, release time có thể không bao giờ xảy ra.

### 1.2. Lifetime không phải lúc nào cũng bằng scope của biến

Biến local có thể chỉ tồn tại trong một function, nhưng nó có thể giữ một connection được mở trong pool. Object singleton có thể giữ reference tới một object request-scoped. Một closure có thể giữ dữ liệu lớn sau khi màn hình đã đóng. Vì vậy, hãy xem **đường reachable và ownership thực tế**, không chỉ nhìn từ khóa `const`, `let`, `private` hay vị trí file.

## 2. Ownership: ai tạo thì ai giải phóng?

Một nguyên tắc dễ áp dụng là **mỗi tài nguyên có một owner rõ ràng tại một thời điểm**. Owner chịu trách nhiệm bảo đảm tài nguyên được giải phóng trên mọi đường thoát phù hợp.

Ownership có thể chuyển giao có chủ đích. Ví dụ một factory tạo stream rồi trả về cho caller; sau khi chuyển giao, caller trở thành owner và phải đóng stream. Nếu cả factory lẫn caller đều nghĩ bên kia sẽ đóng, tài nguyên bị leak. Nếu cả hai cùng đóng mà API không idempotent, có thể phát sinh lỗi double-close.

### 2.1. Bảng ownership

| Câu hỏi | Ví dụ câu trả lời rõ |
| --- | --- |
| Ai tạo? | `ReportJob` gọi `connectionFactory.open()` |
| Ai sở hữu? | `ReportJob` sở hữu connection trong lần chạy |
| Ai được dùng? | `ReportRepository` mượn connection, không giữ sau job |
| Khi nào kết thúc? | Sau khi query và ghi report hoàn tất |
| Ai đóng? | `ReportJob` đóng trong `finally` |
| Nếu lỗi? | Rollback nếu transaction còn mở, rồi close |
| Nếu hủy? | Abort query, chờ thao tác dừng, rồi close |

### 2.2. Mượn tài nguyên khác với sở hữu tài nguyên

Một repository nhận connection qua constructor có thể chỉ **mượn** connection. Khi repository kết thúc, nó không nhất thiết có quyền đóng connection vì connection có thể còn được caller hoặc transaction manager dùng.

Hãy biểu đạt điều này qua tên API, documentation hoặc type:

```ts
interface QueryConnection {
  query(sql: string): Promise<unknown>;
}

interface OwnedConnection extends QueryConnection {
  close(): Promise<void>;
}

class ReportRepository {
  constructor(private readonly connection: QueryConnection) {}

  // Repository dùng connection nhưng không đóng connection.
}
```

`ReportRepository` nhận interface chỉ có quyền query; owner giữ reference có quyền close. Đây là một cách giảm khả năng đóng nhầm tài nguyên. TypeScript không có borrow checker như một số ngôn ngữ khác, nên vẫn cần quy ước ownership và test.

## 3. Eager allocation và lazy allocation

**Eager allocation** tạo object/tài nguyên sớm, thường khi khởi tạo component hoặc ứng dụng. **Lazy allocation** chỉ tạo khi có nhu cầu thực tế, thường ở lần sử dụng đầu tiên.

| Khía cạnh | Eager | Lazy |
| --- | --- | --- |
| Chi phí khởi động | Có thể cao hơn | Thường thấp hơn nếu dependency chưa dùng |
| Latency lần dùng đầu | Thường thấp hơn vì đã chuẩn bị | Có thể cao do khởi tạo dồn vào request đầu |
| Tài nguyên không dùng | Có thể bị lãng phí | Có thể tránh cấp phát |
| Failure timing | Lỗi thường xuất hiện lúc khởi động | Lỗi có thể xuất hiện giữa request |
| Concurrency | Dễ chuẩn bị trước nếu init tuần tự | Cần bảo vệ khỏi khởi tạo trùng |
| Debugging | Thấy lỗi sớm hơn | Cần theo dõi lifecycle lần đầu |

Không có lựa chọn tốt trong mọi tình huống. Hãy đo theo workload, startup objective, latency budget, resource quota và xác suất dependency được dùng.

### 3.1. Eager phù hợp khi nào?

- Dependency bắt buộc để ứng dụng sẵn sàng phục vụ.
- Khởi tạo thất bại phải làm startup fail sớm để tránh nhận request không thể xử lý.
- Chi phí khởi tạo nhỏ, ổn định và resource budget đủ.
- Tài nguyên có vòng đời trùng với process và được đóng trong shutdown.

### 3.2. Lazy phù hợp khi nào?

- Feature hiếm khi được dùng.
- Khởi tạo tốn tài nguyên và có thể tránh được.
- Một plugin hoặc provider chỉ cần trong một số workflow.
- Có thể chấp nhận hoặc kiểm soát latency của lần dùng đầu.

Lazy không có nghĩa “không cần quản lý”. Cần xác định init có chạy một lần không, lỗi init có retry được không, và object được giải phóng khi nào.

## 4. Ví dụ: khởi tạo exporter mở connection quá sớm

Giả sử ứng dụng có một exporter chỉ chạy theo lịch. Constructor hiện mở database connection ngay:

```ts
interface DbConnection {
  query(sql: string): Promise<unknown[]>;
  close(): Promise<void>;
}

interface DbConnectionFactory {
  open(): Promise<DbConnection>;
}

class NightlyReportExporter {
  private connection: DbConnection;

  private constructor(connection: DbConnection) {
    this.connection = connection;
  }

  static async create(
    factory: DbConnectionFactory
  ): Promise<NightlyReportExporter> {
    const connection = await factory.open();
    return new NightlyReportExporter(connection);
  }

  async run(): Promise<void> {
    await this.connection.query("SELECT ...");
  }

  async close(): Promise<void> {
    await this.connection.close();
  }
}
```

Nếu exporter được tạo lúc startup và chạy mỗi đêm, connection có thể bị giữ trong nhiều giờ. Nếu job không chạy do scheduler bị disable, connection vẫn chiếm slot. Nếu ứng dụng không gọi `close()` khi shutdown, tài nguyên có thể bị giữ tới khi process bị dừng.

### 4.1. Một phương án cấp phát theo lần chạy

```ts
class NightlyReportJob {
  constructor(private readonly factory: DbConnectionFactory) {}

  async run(): Promise<void> {
    const connection = await this.factory.open();
    try {
      await connection.query("SELECT ...");
      // Tạo report và ghi output trong phạm vi job.
    } finally {
      await connection.close();
    }
  }
}
```

Ở đây connection chỉ sống trong lần chạy job. Nhưng nếu `run()` có nhiều query cần cùng transaction, phải quản lý transaction trong cùng scope. Nếu `close()` có thể ném lỗi, cần quy định cách xử lý lỗi cleanup để không che mất lỗi gốc.

### 4.2. Phương án lazy nhưng dùng chung connection

Có thể trì hoãn việc tạo exporter tới lần chạy đầu, nhưng nếu connection sau đó được giữ vô thời hạn thì vấn đề lifetime vẫn còn. **Lazy giải quyết thời điểm cấp phát, không tự giải quyết thời điểm giải phóng.**

## 5. Lifetime scope: transient, request-scoped và singleton

Trong hệ thống có dependency injection, scope thường mô tả thời gian một dependency được giữ:

| Scope | Vòng đời thường gặp | Ví dụ phù hợp |
| --- | --- | --- |
| Transient | Tạo mới mỗi lần resolve | Mapper/stateless formatter nhẹ |
| Request-scoped | Một instance trong một request/job | Request context, unit of work của request |
| Singleton | Một instance trong toàn process/container | Config bất biến, connection pool, metrics registry |

Đây là khái niệm phổ biến, tên gọi và semantics chính xác phụ thuộc DI container.

### 5.1. Captive dependency: singleton giữ request state

Một singleton `OrderCoordinator` giữ một `RequestContext` chứa user ID. Nếu context đáng lẽ thay đổi theo request, singleton có thể giữ context của request đầu tiên hoặc dùng chung mutable state giữa các request.

```ts
interface RequestContext {
  userId: string;
}

// Anti-pattern: singleton giữ một context của một request cụ thể.
class OrderCoordinator {
  constructor(private readonly context: RequestContext) {}

  async placeOrder(): Promise<void> {
    await saveAuditRecord({ actorId: this.context.userId });
  }
}
```

Một phương án tốt hơn là truyền request context vào method hoặc inject provider có scope được quản lý đúng:

```ts
class OrderCoordinator {
  async placeOrder(context: RequestContext): Promise<void> {
    await saveAuditRecord({ actorId: context.userId });
  }
}
```

Khi đó singleton chỉ giữ logic stateless; dữ liệu theo request đi theo lời gọi. Trong môi trường async/concurrent, không nên dùng một biến global mutable để lưu current user.

### 5.2. Scope mismatch là một tín hiệu cần điều tra

- Singleton giữ object request-scoped: nguy cơ leak state và race condition.
- Request-scoped object giữ connection mãi sau khi response đã hoàn tất: resource leak.
- Transient tạo một client nặng ở mỗi lần gọi: có thể tăng allocation và connection churn.
- Singleton giữ mutable collection của mọi request: memory growth và dữ liệu chéo request.

Đừng chọn scope chỉ vì framework mặc định. Xác định object có state gì, ai sở hữu state, và lifetime cần thiết cho state đó.

## 6. Giải phóng tài nguyên theo scope

Tài nguyên có thể được cấp phát trong một scope ngắn và giải phóng khi scope kết thúc. Pattern này thường được gọi là **resource acquisition is initialization (RAII)** ở một số ngôn ngữ, hoặc **try/finally / structured resource management** trong các ngôn ngữ khác.

Với TypeScript/JavaScript, một helper có thể đóng connection bất kể callback thành công hay thất bại:

```ts
async function withConnection<T>(
  factory: DbConnectionFactory,
  work: (connection: DbConnection) => Promise<T>
): Promise<T> {
  const connection = await factory.open();
  try {
    return await work(connection);
  } finally {
    await connection.close();
  }
}

const rows = await withConnection(factory, async (connection) => {
  return connection.query("SELECT ...");
});
```

`withConnection` sở hữu connection và đóng nó sau callback. Callback chỉ mượn connection. Cách này giảm khả năng caller quên cleanup ở một nhánh return hoặc throw.

### 6.1. Transaction có lifecycle riêng

Connection và transaction không phải cùng một tài nguyên. Một connection có thể sống trong pool; transaction thường chỉ sống trong một unit of work. Cần xác định rõ:

1. Bắt đầu transaction sau khi connection được mượn.
2. Commit khi tất cả thao tác cần thiết thành công.
3. Rollback nếu thao tác thất bại và transaction còn active.
4. Trả connection về pool sau khi transaction kết thúc.

```ts
interface DbTransaction {
  query(sql: string): Promise<unknown>;
  commit(): Promise<void>;
  rollback(): Promise<void>;
}

interface TransactionalConnection extends DbConnection {
  begin(): Promise<DbTransaction>;
}

async function withTransaction<T>(
  connection: TransactionalConnection,
  work: (tx: DbTransaction) => Promise<T>
): Promise<T> {
  const tx = await connection.begin();
  try {
    const result = await work(tx);
    await tx.commit();
    return result;
  } catch (error) {
    await tx.rollback();
    throw error;
  }
}
```

Đây là ví dụ rút gọn. Implementation thực tế cần xử lý rollback chỉ khi transaction còn active, tránh rollback sau commit, và quyết định cách giữ lỗi gốc nếu rollback cũng thất bại. Có thể log cả hai lỗi hoặc gộp bằng `AggregateError`; đừng để lỗi cleanup che mất lỗi nghiệp vụ mà không có dấu vết.

### 6.2. Cleanup phải bao phủ mọi đường thoát

Kiểm tra cả:

- Return sớm sau khi đã mở resource.
- Exception trong bước giữa.
- Timeout hoặc cancellation.
- Một bước cleanup thất bại.
- Retry chạy lại sau một lần thất bại.
- Shutdown trong khi job đang chạy.

Một `finally` đúng scope thường đáng tin cậy hơn việc gọi `close()` ở nhiều nhánh rời rạc. Tuy nhiên, cleanup phải được thiết kế theo semantics của resource; có resource cần flush, commit, rollback hoặc unsubscribe theo thứ tự cụ thể.

## 7. Connection pool và object pool

**Connection pool** giữ một tập connection để nhiều request mượn và trả lại. Connection vật lý thường có lifetime gần với process/pool; lần mượn chỉ có lifetime ngắn của operation hoặc transaction.

Phân biệt:

- **Pool owner:** tạo pool khi application khởi động và đóng pool khi shutdown.
- **Pool borrower:** mượn connection, dùng trong scope, trả connection về pool.
- **Connection:** tài nguyên được pool quản lý; borrower không được đóng toàn bộ pool.

### 7.1. Ví dụ ownership đúng

```ts
interface ConnectionLease {
  connection: DbConnection;
  release(): Promise<void>;
}

interface DbPool {
  acquire(): Promise<ConnectionLease>;
  end(): Promise<void>;
}

async function withPooledConnection<T>(
  pool: DbPool,
  work: (connection: DbConnection) => Promise<T>
): Promise<T> {
  const lease = await pool.acquire();
  try {
    return await work(lease.connection);
  } finally {
    await lease.release();
  }
}

// Application lifecycle:
// create pool once -> serve jobs/requests -> pool.end() on shutdown.
```

`release()` trả lease về pool; nó không nhất thiết đóng socket vật lý. Nếu borrower gọi `pool.end()` sau mỗi request, các request khác có thể mất connection. Nếu borrower quên release, pool cạn dần dù số connection vật lý không tăng.

### 7.2. Khi nào object pool không đáng dùng?

Object pool hữu ích khi object có chi phí tạo/hủy cao, số lượng cần giới hạn và việc tái sử dụng an toàn. Với object nhỏ, stateless và rẻ, pool có thể thêm lock, reset logic, stale state và complexity mà không đem lại lợi ích.

Không pool một object có state request nếu chưa có quy trình reset đầy đủ. Một object được tái sử dụng có thể mang dữ liệu cũ sang lần dùng tiếp theo.

### 7.3. Đo pool bằng queue và saturation

Theo dõi:

- Active connections và idle connections.
- Wait time để acquire lease.
- Timeout hoặc acquisition failure.
- Pool saturation và số borrower chờ.
- Lease duration và các lease sống quá lâu.
- Số lần connection bị invalidate/recreate.

Pool size lớn hơn không tự động giải quyết vấn đề. Có thể chỉ chuyển áp lực sang database và làm concurrency tăng quá mức.

## 8. Lazy initialization có kiểm soát concurrency

Một lỗi phổ biến khi lazy initialization là nhiều request cùng thấy dependency chưa được tạo và cùng mở resource. Kết quả có thể là nhiều client, nhiều connection hoặc nhiều lần migration chạy đồng thời.

### 8.1. Cache Promise để chỉ khởi tạo một lần

```ts
class LazyClientProvider {
  private clientPromise: Promise<DbConnection> | undefined;

  constructor(private readonly factory: DbConnectionFactory) {}

  get(): Promise<DbConnection> {
    if (!this.clientPromise) {
      this.clientPromise = this.factory.open().catch((error) => {
        // Cho phép lần gọi sau thử lại nếu khởi tạo thất bại.
        this.clientPromise = undefined;
        throw error;
      });
    }
    return this.clientPromise;
  }
}
```

Việc lưu Promise giúp các caller đồng thời chờ cùng một lần khởi tạo. Nếu init thất bại, ví dụ xóa Promise để lần sau retry. Đây chỉ là policy minh họa: với lỗi cấu hình cố định, retry liên tục có thể gây load và log noise; có thể cần backoff hoặc trạng thái failed rõ ràng.

### 8.2. Lazy singleton vẫn cần shutdown

Nếu client được tạo một lần và sống đến hết process, provider cần API shutdown để đóng client. Nếu không, lazy init chỉ trì hoãn leak.

### 8.3. Không lazy mọi thứ

Lazy initialization làm failure xuất hiện ở thời điểm khác. Nếu dependency là điều kiện bắt buộc để nhận traffic, khởi tạo eager và fail startup có thể dễ vận hành hơn. Chọn theo readiness contract và failure policy.

## 9. Cache và vòng đời dữ liệu được giữ lại

Cache là một object sống lâu giữ dữ liệu thay mặt cho nguồn khác. Vì vậy, cache cần lifecycle policy:

- **Capacity:** tối đa bao nhiêu entry hoặc byte?
- **Expiry:** entry hết hạn khi nào?
- **Invalidation:** nguồn thay đổi thì cache được cập nhật/xóa ra sao?
- **Ownership:** module nào quyết định key và semantics?
- **Isolation:** dữ liệu có được phân tách theo tenant/user/security context?
- **Shutdown:** có cần flush hoặc persist cache không?

### 9.1. Cache không giới hạn có thể trở thành memory leak

Một Map global ghi mọi user ID và profile có thể tăng mãi. Garbage collector không thể thu hồi entry nếu Map vẫn giữ reference. Cần TTL, bounded size, eviction policy hoặc không cache loại dữ liệu đó.

### 9.2. Cache key phải bao gồm context cần thiết

Nếu kết quả phụ thuộc tenant, locale, quyền hoặc version policy, key cần biểu đạt những yếu tố đó. Thiếu một chiều key có thể trả dữ liệu của tenant khác hoặc dùng policy cũ.

### 9.3. Cache invalidation và stale data

TTL ngắn giảm thời gian stale nhưng tăng tải nguồn; TTL dài giảm tải nhưng có thể trả dữ liệu cũ. Với dữ liệu quan trọng, cần version, event invalidation hoặc đọc authoritative source thay vì chỉ chọn một TTL tùy ý.

### 9.4. Cache không thay thế ownership

Một module có thể cache read model của module khác, nhưng không nên tự sửa cache như thể sở hữu domain state. Cần xác định source of truth, consistency window và hành vi khi invalidation bị mất.

## 10. Liên hệ vòng đời với code smell

Một số smell thường che giấu vấn đề ownership/lifetime:

| Smell/tín hiệu | Dấu hiệu vòng đời | Rủi ro có thể kiểm chứng |
| --- | --- | --- |
| Temporary Field | Field chỉ được gán trong một workflow nhưng object sống lâu hơn workflow | State cũ hoặc null ở method không liên quan |
| Large Class | Một class vừa quản lý nghiệp vụ vừa mở/đóng resource | Ownership không rõ, cleanup rải rác |
| Long Method | Một method mở resource rồi có nhiều nhánh return/throw | Một nhánh bỏ quên release |
| Global State | Singleton giữ request/user-specific state | Rò dữ liệu giữa request, race condition |
| Lazy Initialization | Khởi tạo ở lần gọi đầu không có synchronization | Nhiều instance hoặc burst latency |
| Message Chains | Caller đi qua nhiều object để lấy resource/connection | Khó biết ai được quyền đóng |
| Dead Code | Resource hoặc subscription không còn consumer nhưng vẫn được tạo | Tốn quota và khó phát hiện |

Smell là điểm bắt đầu. Cần theo dõi allocation, reference, ownership và release path để xác nhận hệ quả.

### 10.1. Temporary Field và state theo workflow

Một class singleton có field `currentReport` được gán trong `start()` và dùng ở `write()`. Nếu hai job chạy đồng thời, một job có thể ghi report của job kia. Nếu field chỉ có ý nghĩa trong một lần chạy, đưa state vào object job/request-scoped hoặc truyền qua tham số thường rõ hơn.

### 10.2. Large Class kiêm resource manager

Nếu `OrderService` vừa tính giá, mở transaction, giữ connection, quản lý retry và gửi notification, nó có nhiều lý do thay đổi. Có thể tách policy khỏi orchestration và giao resource lifecycle cho unit-of-work/adapter. Nhưng đừng tạo thêm class forwarding chỉ để chia file; phải có ownership và boundary thực.

## 11. Đo chi phí cấp phát và lifetime bằng metrics

Một quyết định chuyển từ eager sang lazy hoặc tạo pool cần được kiểm chứng bằng số liệu. Chỉ nhìn code không cho biết object có thật sự được dùng, connection giữ bao lâu hay GC có đang gây pause đáng kể.

### 11.1. Metrics về allocation và memory

- Allocation rate: số object/byte được tạo trong một đơn vị thời gian.
- Heap used/committed: bộ nhớ heap đang dùng và đã cấp cho runtime.
- Retained size: lượng bộ nhớ còn reachable qua một object/reference tree.
- Garbage collection frequency và pause time.
- Memory growth theo thời gian hoặc theo số request.
- Số object cùng loại tồn tại đồng thời.

Nếu heap tăng liên tục, hãy xác định object nào còn reference và ai giữ reference đó. Không kết luận mọi heap tăng là leak; runtime có thể giữ memory đã cấp để tái sử dụng. Cần xem xu hướng sau GC, heap snapshot và workload tương đương.

### 11.2. Metrics về resource

| Resource | Metrics nên quan sát |
| --- | --- |
| Database pool | Active/idle, wait time, acquisition timeout, lease duration |
| File/stream | Số handle mở, lỗi close, số stream bị bỏ dở |
| Socket/client | Active sockets, reconnect, pending request, timeout |
| Lock/semaphore | Wait duration, contention, hold duration |
| Subscription/timer | Số listener/timer active sau khi workflow kết thúc |
| Cache | Entry count, bytes, hit/miss, eviction, stale-read rate |

### 11.3. Metrics về latency

Đo riêng:

- Startup time và readiness time.
- Latency của lần gọi đầu tiên (cold path).
- Latency của các lần gọi tiếp theo (warm path).
- p50, p95 và p99, không chỉ average.
- Time spent waiting for resource, initializing client và executing business work.

Lazy initialization có thể giảm startup time nhưng tăng p99 của request đầu. Nếu request đầu là traffic quan trọng, tổng thể có thể xấu đi dù startup dashboard đẹp hơn.

### 11.4. So sánh trước/sau có kiểm soát

Để so sánh:

1. Dùng cùng workload và data shape.
2. Giữ runtime, config, pool size và concurrency tương đương.
3. Đo đủ cold start và warm steady state.
4. Chạy nhiều lần để hiểu variance.
5. Ghi cả resource usage lẫn latency.
6. Kiểm tra error rate và timeout, không chỉ throughput.

Đừng thay đổi đồng thời allocation strategy, pool size và query behavior rồi quy kết kết quả cho một thay đổi duy nhất.

## 12. Kiểm thử vòng đời và thời điểm cấp phát

Test cần xác nhận không chỉ kết quả mà còn **resource được tạo khi cần và giải phóng đúng owner**.

### 12.1. Test không cấp phát trước khi dùng

Nếu chọn lazy allocation, một test có thể xác nhận factory chưa được gọi khi provider mới được tạo:

```ts
import { describe, expect, it, vi } from "vitest";

it("chỉ mở connection khi get được gọi", async () => {
  const connection: DbConnection = {
    query: vi.fn(async () => []),
    close: vi.fn(async () => undefined),
  };
  const open = vi.fn(async () => connection);
  const provider = new LazyClientProvider({ open });

  expect(open).not.toHaveBeenCalled();

  await provider.get();

  expect(open).toHaveBeenCalledTimes(1);
});
```

### 12.2. Test chỉ khởi tạo một lần khi nhiều caller đồng thời

```ts
it("chia sẻ một lần khởi tạo giữa các caller đồng thời", async () => {
  let resolveOpen!: (value: DbConnection) => void;
  const open = vi.fn(() => new Promise<DbConnection>((resolve) => {
    resolveOpen = resolve;
  }));
  const provider = new LazyClientProvider({ open });
  const first = provider.get();
  const second = provider.get();

  expect(open).toHaveBeenCalledTimes(1);
  resolveOpen({
    query: async () => [],
    close: async () => undefined,
  });

  const [a, b] = await Promise.all([first, second]);
  expect(a).toBe(b);
});
```

### 12.3. Test release khi callback ném lỗi

```ts
it("đóng connection ngay cả khi công việc thất bại", async () => {
  const close = vi.fn(async () => undefined);
  const connection: DbConnection = {
    query: async () => [],
    close,
  };
  const factory = { open: async () => connection };

  await expect(withConnection(factory, async () => {
    throw new Error("QUERY_FAILED");
  })).rejects.toThrow("QUERY_FAILED");

  expect(close).toHaveBeenCalledTimes(1);
});
```

Các test minh họa cần được đặt trong test suite có setup phù hợp. Chúng không thay thế integration test với driver thật, nhưng xác nhận ownership contract ở mức unit.

### 12.4. Test close/release đúng một lần

Một resource có thể bị đóng ở cả catch và finally nếu cleanup bị lặp. Spy/fake có thể xác nhận close một lần trong success, error và cancellation path. Nếu API close được thiết kế idempotent, vẫn nên ghi rõ semantics và test.

### 12.5. Test cancellation và timeout

Nếu công việc nhận `AbortSignal`, cần kiểm tra:

- Abort trước khi bắt đầu có tránh cấp phát không?
- Abort trong lúc acquire có hủy được thao tác hoặc xử lý lease đến muộn không?
- Abort trong query có dừng công việc và giải phóng resource không?
- Timeout có để lại transaction/lock/subscription nào không?

Một cancellation signal không tự đóng resource. Code phải truyền signal tới API hỗ trợ và vẫn thực hiện cleanup.

## 13. Refactor theo vòng đời: từng bước và có bằng chứng

Không nên bắt đầu bằng việc thay toàn bộ DI container hoặc chuyển mọi dependency sang lazy. Một lộ trình an toàn:

1. **Tìm điểm cấp phát:** constructor, factory, module initialization, request handler, global cache hoặc background job.
2. **Tìm điểm dùng:** xác định tất cả consumer và tần suất thực tế.
3. **Tìm owner:** ai tạo, ai mượn, ai release; tìm mọi đường return/throw/cancel.
4. **Ghi baseline:** allocation, active resource, startup/first-use latency, heap và error rate nếu có.
5. **Viết characterization/lifecycle tests:** bảo vệ behavior và resource ownership hiện tại.
6. **Tạo seam nhỏ:** đưa factory/clock/config vào dependency có thể kiểm soát.
7. **Chọn scope:** transient, request/job-scoped, singleton hoặc pool dựa trên semantics.
8. **Chuyển một resource path:** tạo và cleanup trong một scope có thể đọc được.
9. **Test failure/concurrency:** kiểm tra init lỗi, callback lỗi, timeout, duplicate init và shutdown.
10. **Đo lại:** so sánh cold/warm latency, allocation, active resource và leak indicators.
11. **Thêm guardrail:** lint/architecture rule hoặc test ngăn caller đóng resource không sở hữu.
12. **Cập nhật debt record:** ghi bằng chứng, trade-off còn lại và trigger xem lại.

### 13.1. Giữ behavior khi thay đổi lifetime

Chuyển connection từ singleton sang per-job có thể thay đổi transaction boundary, isolation, session settings hoặc prepared statements. Chuyển object từ transient sang singleton có thể khiến mutable state tồn tại lâu hơn. Vì vậy cần test cả **business behavior lẫn lifecycle semantics**.

Nếu một resource cần session state, không được chỉ đổi scope vì metrics báo connection count cao. Có thể dùng pool với reset/checkout hooks phù hợp, hoặc tách session state khỏi connection.

### 13.2. Pay as you touch

Khi đang sửa một Long Method có resource leak đã xác nhận, có thể sửa cleanup path trực tiếp và thêm test cho nhánh lỗi. Không nhất thiết phải tái cấu trúc toàn bộ service trong cùng PR. Giới hạn phạm vi giúp reviewer thấy rõ rủi ro nào đã được xử lý.

## 14. Rủi ro và đánh đổi khi chọn thời điểm cấp phát

Không có chiến lược allocation miễn phí. Quyết định cần cân nhắc cả chi phí trực tiếp lẫn failure mode mới.

| Lựa chọn | Lợi ích | Rủi ro/chi phí | Câu hỏi kiểm chứng |
| --- | --- | --- | --- |
| Eager init | Dependency sẵn sàng, lỗi lộ sớm | Startup chậm, tài nguyên bị giữ dù chưa dùng | Dependency có thật sự cần cho readiness? |
| Lazy init | Tránh tạo thứ không dùng, startup nhẹ | Cold-path latency, lỗi xuất hiện giữa request | Lần dùng đầu có latency budget và retry policy không? |
| Transient object | State cô lập, ownership ngắn | Allocation churn, init lặp | Object có rẻ và stateless không? |
| Singleton | Tái sử dụng, ít init | Mutable state chia sẻ, lifetime dài, cleanup phức tạp | Object có immutable/thread-safe không? |
| Request scope | State gắn với request | Giữ resource tới hết request; scope có thể bị kéo dài | Request có timeout và cleanup rõ không? |
| Connection pool | Tái sử dụng kết nối, giới hạn concurrency | Pool saturation, queueing, stale connection | Acquire/release và pool shutdown có được đo không? |
| Object pool | Tránh tạo object đắt | Reset bugs, lock, stale state, complexity | Benchmark có chứng minh allocation là bottleneck? |
| Cache | Giảm latency và tải nguồn | Stale data, memory growth, invalidation | Capacity, TTL và source of truth là gì? |

### 14.1. Eager hay lazy: chọn theo readiness contract

Nếu ứng dụng không thể phục vụ request nào khi database không sẵn sàng, mở pool trong startup và fail readiness có thể hợp lý. Nếu một plugin export hiếm dùng, lazy load plugin có thể tránh chi phí cho phần lớn process.

Điều cần tránh là trì hoãn một lỗi bắt buộc tới request đầu chỉ để làm startup time đẹp hơn. Readiness phải phản ánh khả năng phục vụ thật.

### 14.2. Singleton hay transient: chọn theo state và chi phí

Singleton phù hợp với config bất biến, registry hoặc pool được quản lý. Transient phù hợp với object nhẹ, stateless hoặc object có state chỉ phục vụ một lần. Nếu object chứa mutable state, phải chứng minh cách đồng bộ/reset và isolation trước khi dùng chung.

### 14.3. Cache hay đọc nguồn: chọn theo consistency

Cache hữu ích nếu stale window được chấp nhận và invalidation có thể kiểm soát. Với quyền truy cập, số dư, trạng thái thanh toán hoặc dữ liệu có yêu cầu nhất quán mạnh, cache sai scope có thể tạo hậu quả nghiêm trọng. Đừng tối ưu latency bằng cách bỏ qua semantics.

### 14.4. Pool hay tạo mới: chọn theo benchmark

Pool có thể giảm handshake và giới hạn số resource đồng thời. Nhưng pool cũng tạo queue, timeout, reset và shutdown logic. Với object thuần nhỏ, tạo mới có thể đơn giản và nhanh hơn pool. Benchmark trên workload đại diện trước khi thêm cơ chế tái sử dụng.

### 14.5. Các phản mẫu cần tránh

- **Open in constructor, never close:** constructor có side effect cấp phát tài nguyên nhưng không có ownership API.
- **Lazy forever:** trì hoãn khởi tạo nhưng không định nghĩa shutdown/dispose.
- **Singleton request state:** giữ dữ liệu của một request trong object process-wide.
- **Double owner:** factory và caller cùng nghĩ mình phải đóng resource.
- **No owner:** mọi thành phần đều dùng nhưng không ai chịu trách nhiệm release.
- **Pool per request:** tạo và hủy pool liên tục, làm mất lợi ích pooling.
- **Pool without release:** lease không được trả lại, pool cạn dần.
- **Unbounded cache:** giữ reference không giới hạn và làm heap tăng.
- **Cache key thiếu tenant/context:** có thể trả nhầm dữ liệu hoặc quyền.
- **Reset không đầy đủ:** object pool tái sử dụng state cũ.
- **Cleanup che lỗi gốc:** close/rollback ném lỗi và làm mất nguyên nhân ban đầu.
- **Optimize without evidence:** thêm lazy/pool/cache dù chưa có số liệu về bottleneck.

## 15. Bài tập tình huống: xác định lifetime và thời điểm cấp phát

### Tình huống A — exporter giữ connection cả ngày

Một `NightlyReportExporter` được khởi tạo khi app startup, mở một connection và chỉ chạy lúc 2 giờ sáng. Connection không được dùng trong phần lớn thời gian.

**Hỏi:** Nên xem xét điều gì trước khi đổi sang lazy?

Gợi ý: xác định pool hay physical connection, ai sở hữu và đóng khi shutdown, job có cần một transaction xuyên suốt không. Có thể mượn connection từ pool theo lần chạy và release sau job. Đo active connection và job latency.

### Tình huống B — singleton giữ user hiện tại

Một singleton `AuditService` có field `currentUserId`. Hai request đồng thời có thể ghi audit record bằng cùng field.

**Hỏi:** Rủi ro là gì và nên sửa scope nào?

Gợi ý: shared mutable state tạo race và có thể gắn nhầm actor. Truyền context vào method hoặc dùng request-scoped dependency được quản lý đúng; test hai request chạy đồng thời với hai user khác nhau.

### Tình huống C — lazy init tạo nhiều client

Mười request đầu cùng gọi `getClient()`. Mỗi request thấy field chưa được set và mở một client riêng.

**Hỏi:** Làm sao kiểm soát?

Gợi ý: lưu Promise đang khởi tạo để caller cùng chờ một lần init; xác định retry/backoff khi init fail và shutdown API. Test bằng deferred Promise để chứng minh factory chỉ được gọi một lần.

### Tình huống D — connection pool cạn dần

Active connections không tăng nhưng số request chờ acquire tăng. Một số code path return sớm trước khi release lease.

**Hỏi:** Metrics và test nào hữu ích?

Gợi ý: xem lease duration, acquisition wait, timeout và call path không release. Bọc acquire/use/release trong helper try/finally; test success, exception và cancellation đều release đúng một lần.

### Tình huống E — cache profile tăng liên tục

Một Map singleton lưu profile của mọi user từng đăng nhập. Heap tăng sau mỗi ngày và không giảm sau GC.

**Hỏi:** Có phải GC bị lỗi?

Gợi ý: Map vẫn giữ reference nên object reachable. Xác định cache có cần tồn tại không; thêm capacity/TTL/eviction hoặc bỏ cache. Theo dõi entry count, retained heap và hit rate.

### Tình huống F — object pool trả dữ liệu cũ

Một formatter được pool tái sử dụng. Lần chạy đầu có `locale = vi-VN`; lần tiếp theo không truyền locale nhưng object vẫn giữ giá trị cũ.

**Hỏi:** Vấn đề nằm ở đâu?

Gợi ý: reset lifecycle không đầy đủ hoặc state không phù hợp để pool. Có thể tạo formatter mới nếu rẻ, hoặc reset tất cả state trước khi trả object về pool và test isolation.

### Tình huống G — eager init làm startup fail

Một integration hiếm dùng được khởi tạo eager. Khi provider tạm unavailable, toàn bộ ứng dụng không thể readiness dù các chức năng khác không phụ thuộc nó.

**Hỏi:** Có nên lazy integration này?

Gợi ý: xác định readiness contract và mức criticality. Nếu provider chỉ phục vụ một feature độc lập, lazy có thể phù hợp; cần trạng thái feature unavailable, timeout và retry. Nếu dependency bắt buộc cho mọi request, fail startup có thể đúng.

### Tình huống H — lazy init tăng p99

Startup nhanh hơn 2 giây nhưng request đầu tiên của mỗi process chậm thêm 1,5 giây. Traffic thường đến ngay sau deploy.

**Hỏi:** Đánh giá thành công bằng startup time có đủ không?

Gợi ý: không. Đo cold-path p95/p99, readiness, warm latency và traffic sau deploy. Có thể warm-up trước khi nhận traffic hoặc eager init dependency quan trọng.

### Tình huống I — repository đóng connection của caller

`ReportRepository` nhận một connection từ unit-of-work nhưng gọi `close()` sau mỗi query. Query tiếp theo trong transaction thất bại.

**Hỏi:** Ownership bị hiểu sai thế nào?

Gợi ý: repository mượn connection nhưng hành xử như owner. Đưa quyền close về unit-of-work/caller; type/API của repository chỉ cần quyền query.

### Tình huống J — close che lỗi truy vấn

Query ném `QUERY_FAILED`, sau đó `close()` cũng ném `CLOSE_FAILED`. Caller chỉ nhận `CLOSE_FAILED`.

**Hỏi:** Cần quy định gì?

Gợi ý: xác định error precedence và ghi nhận cả lỗi gốc lẫn cleanup. Có thể log cleanup error hoặc dùng AggregateError; không để mất nguyên nhân query failure.

### Tình huống K — connection pool lớn hơn nhưng latency xấu hơn

Nhóm tăng pool size gấp đôi. Acquisition wait giảm nhưng database CPU và query latency tăng mạnh.

**Hỏi:** Có phải pool mới sai?

Gợi ý: concurrency đã vượt khả năng database hoặc workload đang gây contention. Cần đo database saturation, active query, p95/p99 và throughput; điều chỉnh concurrency/queue chứ không chỉ tăng pool.

### Tình huống L — resource leak trong Long Method

Một method mở file, parse, ghi database và gửi event. Có ba nhánh return sớm, một nhánh không đóng file khi parse lỗi.

**Hỏi:** Nên refactor thế nào để giảm rủi ro?

Gợi ý: ghi characterization tests cho output và side effects; đưa file handle vào scope try/finally hoặc helper quản lý resource; tách parse thuần khỏi I/O nếu có boundary rõ. Test mọi đường return/error và xác nhận close đúng một lần.

## 16. Checklist review: lifetime và allocation đã được kiểm chứng chưa?

### A. Ownership và scope

- Ai tạo, ai sở hữu, ai mượn và ai giải phóng từng resource?
- Object/resource sống trong process, request, job, transaction hay một lần gọi?
- Có lifetime mismatch giữa singleton, request-scoped và transient không?
- Ownership có chuyển giao rõ ràng qua factory/API không?
- Có state request/tenant/user nào bị giữ trong object sống lâu không?

### B. Allocation timing

- Dependency có bắt buộc cho readiness hay chỉ dùng ở một feature hiếm?
- Eager/lazy choice có dựa trên workload và latency budget không?
- Cold-path failure và first-use latency có được kiểm tra không?
- Lazy initialization có chống duplicate init và có retry/backoff policy không?
- Pool/cache có capacity, timeout, expiry và shutdown policy không?

### C. Cleanup và failure paths

- Resource được release trên success, exception, early return, timeout và cancellation?
- Connection lease được trả về pool thay vì đóng nhầm pool?
- Transaction commit/rollback đúng trạng thái và thứ tự?
- Cleanup error có che mất lỗi gốc không?
- Shutdown có chờ job/subscription kết thúc và giải phóng resource không?

### D. Bằng chứng và test

- Có test cho creation timing, init count và release count không?
- Có test concurrency, cancellation, retry và lỗi cleanup không?
- Allocation, heap, GC, active resource, lease duration và latency có baseline không?
- Cold/warm path được đo với workload tương đương không?
- Có xác minh retained reference hoặc resource leak thay vì suy luận từ heap một lần không?

### E. Trade-off và refactoring

- Lợi ích eager/lazy/pool/cache có lớn hơn complexity mới không?
- Thay đổi lifetime có vô tình thay transaction/session semantics không?
- Smell có được xác minh bằng hệ quả ownership/lifetime cụ thể không?
- Refactor có giữ behavior và thay đổi từng bước nhỏ không?
- Có guardrail hoặc debt record cho rủi ro còn lại không?

**Điểm cần nhớ:** Vòng đời đối tượng và thời điểm cấp phát tài nguyên là quyết định kiến trúc có ảnh hưởng trực tiếp tới memory, latency, concurrency và độ tin cậy. Hãy xác định owner, scope và release path trước khi chọn eager, lazy, pool hay cache. Sau đó dùng test cho success/error/cancellation/concurrency và metrics cho cold/warm latency, allocation, heap cùng active resources để kiểm chứng. Một refactor tốt làm ownership dễ hiểu hơn và giảm rủi ro có bằng chứng; nó không chỉ chuyển thời điểm tạo object hoặc thêm cơ chế tái sử dụng.
