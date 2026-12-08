# Tách trạng thái theo yêu cầu, phiên làm việc hoặc vòng đời phù hợp

> **Chương:** Dữ liệu toàn cục  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — nhận diện những code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery; kiểm chứng rủi ro bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp, không sửa máy móc.

Một biến `currentUser`, `currentTenantId` hoặc `currentTraceId` được khai báo ở cấp module có vẻ rất tiện: bất cứ hàm nào cũng có thể đọc mà không phải truyền tham số. Nhưng với server xử lý **nhiều yêu cầu bất đồng bộ**, “người dùng hiện tại” chỉ có nghĩa **trong một request hoặc một công việc cụ thể**, không phải trên toàn bộ tiến trình. Request A có thể ghi `currentTenantId = "A"`, đang chờ database; request B ghi thành `"B"`; khi A tiếp tục, nó vô tình sử dụng trạng thái của B.

Đây là một biểu hiện của **Global Data**: dữ liệu có **phạm vi truy cập và khả năng thay đổi lớn hơn vòng đời mà ý nghĩa của nó thực sự thuộc về**. Không phải biến toàn cục nào cũng là lỗi. Hằng số bất biến, cấu hình không đổi, pool kết nối được thiết kế cho truy cập đồng thời hoặc client metrics không giữ “người dùng hiện tại” có thể được chia sẻ an toàn. Cần phân biệt **trạng thái riêng của request, phiên làm việc, giao dịch, background job** với **tài nguyên có thể dùng chung trong process**.

Bài học tập trung vào một quyết định kiến trúc cụ thể: **đặt trạng thái đúng vòng đời**, truyền hoặc truy cập nó qua ranh giới có thể kiểm chứng, tránh làm rò thông tin giữa các luồng, giảm phụ thuộc ẩn và làm test xác định hơn. Đây cũng là cách ngăn Mutable Data, Feature Envy, Long Parameter List và Shotgun Surgery phát sinh quanh một biến global.

Sau bài học, bạn có thể:

- Nhận diện dữ liệu toàn cục có rủi ro qua **người sở hữu, vòng đời, phạm vi truy cập và khả năng ghi**.
- Phân biệt **request scope**, **session scope**, **transaction scope**, **job scope** và **application/process scope**.
- Chuyển những dữ liệu như tenant, trace, locale, deadline về context riêng cho từng request hoặc job.
- Quyết định khi nào sử dụng **tham số tường minh, scoped dependency injection, AsyncLocalStorage** hoặc session store.
- Viết test tái hiện lỗi xen kẽ hai request một cách **xác định**, thay vì phụ thuộc may rủi thời gian.
- Kiểm chứng tác dụng phụ, lỗi, dữ liệu tenant, khả năng cleanup và hợp đồng triển khai sau khi refactor.

## 1. Global Data là gì, vì sao nguy hiểm?

**Global Data** là dữ liệu có thể được truy cập từ nhiều nơi mà không cần đi qua một hợp đồng tham số, đối tượng sở hữu hoặc phạm vi được xác định rõ. Đặc biệt nguy hiểm khi nó **mutable** và có ý nghĩa chỉ trong một yêu cầu:

```ts
// Biến cấp module: tất cả request trong cùng tiến trình cùng thấy.
let currentTenantId: string | undefined;
let currentTraceId: string | undefined;
```

Một số module có thể đọc trực tiếp hai biến này. Điều đó tạo **phụ thuộc ẩn**: chữ ký `generateReport()` không nói nó phụ thuộc tenant nào; unit test có thể chạy một mình nhưng thất bại khi chạy sau test khác; hai request đồng thời có thể lấy dữ liệu sai.

### Phạm vi truy cập không phải vòng đời nghiệp vụ

| Thuộc tính | Câu hỏi |
| --- | --- |
| **Phạm vi thấy được (visibility)** | Những module, request và worker nào có thể đọc? |
| **Phạm vi ghi (mutability/ownership)** | Ai có thể sửa và có cần đồng bộ không? |
| **Vòng đời (lifetime)** | Giá trị phải tồn tại trong một function, request, session, transaction, job hay process? |
| **Danh tính (identity)** | Giá trị thuộc người dùng, tenant, phiên, giao dịch hay toàn hệ thống? |
| **Ranh giới đồng thời** | Có hai luồng có thể đọc/ghi giá trị này cùng lúc? |
| **Nguồn có thẩm quyền** | Khi hai bản sao khác nhau, nơi nào quyết định giá trị đúng? |
| **Cleanup** | Khi yêu cầu kết thúc, lỗi hoặc timeout, trạng thái có được giải phóng không? |

Nếu **visibility lớn hơn lifetime**, hoặc có nhiều writer không phối hợp, đó là tín hiệu cần refactor. Một biến toàn cục không mặc nhiên gây race nếu nó bất biến hoặc thực sự biểu diễn một cấu hình cấp process. Ngược lại, một object singleton có field `currentUser` vẫn là trạng thái toàn cục **dù không được khai báo bằng từ khóa `global`**.

### Các smell thường đi cùng

| Smell | Quan hệ với Global Data |
| --- | --- |
| **Mutable Data** | Nhiều request cùng thay một state không thuộc chúng |
| **Feature Envy** | Service đọc sâu một global context thay vì nhận dữ liệu rõ nghĩa |
| **Long Parameter List** | Nỗi sợ truyền context tạo động lực chuyển mọi tham số thành global |
| **Large Class** | Một `AppContext`/`GodService` ôm state của quá nhiều vòng đời |
| **Duplicate Code** | Mỗi nơi tự thiết lập/khôi phục global state theo cách riêng |
| **Shotgun Surgery** | Đổi cách lưu current tenant phải sửa nhiều module phụ thuộc ngầm |
| **Long Method** | Một luồng dài có nhiều bước cài đặt và xóa global state thủ công |

**Đừng “chữa” Long Parameter List bằng một object global không giới hạn.** Một context tường minh có ý nghĩa và vòng đời rõ thường là cải thiện; một `EverythingContext` mutable cấp process có thể là vấn đề lớn hơn.

## 2. Chọn phạm vi theo ý nghĩa và vòng đời

| Phạm vi | Ví dụ dữ liệu phù hợp | Khi bắt đầu/kết thúc | Sai lầm thường gặp |
| --- | --- | --- | --- |
| **Function / operation** | Biến tạm, kết quả trung gian, bộ đếm cho một thuật toán | Trong một lần gọi | Đưa ra global chỉ để tiết kiệm tham số |
| **Request** | Trace ID, tenant đã xác thực, locale của request, deadline | Từ khi nhận request đến khi công việc thuộc request kết thúc | Lưu `currentUser` ở singleton hoặc giữ qua request khác |
| **Session** | Tùy chọn ngôn ngữ, giỏ nháp theo phiên nếu nghiệp vụ chọn như vậy | Qua nhiều request thuộc một phiên; đến logout/expiry/revoke | Dùng biến `currentSession` chung cho mọi người |
| **Transaction / unit of work** | Connection/transaction handle, isolation context, pending writes | Mở transaction đến commit/rollback | Chia sẻ transaction qua nhiều request độc lập |
| **Background job / message** | Correlation ID, tenant/job ID, attempt number, cancellation scope | Từ lúc chạy một job đến khi hoàn tất/hủy | Dùng context còn sót từ HTTP request trước |
| **Application/process** | Immutable config, shared client/pool thread-safe, feature policy version | Khởi động đến tắt/reload theo hợp đồng | Giữ trạng thái “người dùng hiện tại” tại đây |
| **Distributed/shared store** | Session state đã định danh, cache phân tán, dữ liệu phối hợp nhiều instance | Theo TTL, version, persistence và chính sách hệ thống | Dùng in-memory Map không giới hạn rồi tưởng mọi instance đều thấy |

### Tên giống nhau chưa chắc phạm vi giống nhau

- `request.traceId`: giúp theo dõi một request; **không** dùng làm khóa của một phiên đăng nhập lâu dài.
- `session.locale`: sở thích người dùng có thể kéo dài nhiều request; request có thể có **override locale** tạm thời.
- `transactionId`: chỉ có ý nghĩa trong một transaction; không được giữ để tái sử dụng cho transaction khác.
- `tenantId`: có thể gắn với request, job hoặc session, nhưng phải được **thiết lập từ nguồn đã được xác thực/ủy quyền**, không tin một header tùy ý.
- `config.defaultCurrency`: nếu bất biến trong thời gian process sống, có thể share; `quotedCurrency` của một đơn lại thuộc snapshot nghiệp vụ riêng.

Câu hỏi thiết kế là: **mỗi giá trị nên sống bao lâu và ai được quyền thay nó?** Chọn nơi lưu trước khi chọn công cụ framework.

## 3. Ví dụ trước refactoring: hai request ghi đè trạng thái toàn cục

Giả sử server có API đọc đơn hàng và ghi audit. Hệ thống nhận `tenantId` và `traceId` từ một adapter đã xác thực (để đơn giản ví dụ); một repository tải đơn theo ID. Để cô lập vấn đề **xen kẽ trạng thái** trong bài, ví dụ chỉ ghi audit và **không mô tả đầy đủ cơ chế authorization hoặc lọc dữ liệu đa tenant**. Ở hệ thống thật, truy vấn đọc đơn cũng phải kiểm tra tenant/quyền truy cập.

### 3.1. Thiết kế có lỗi

```ts
type OrderRequest = Readonly<{
  orderId: string;
  tenantId: string;
  traceId: string;
}>;

type LoadedOrder = Readonly<{ id: string }>;

type AuditEvent = Readonly<{
  orderId: string;
  tenantId: string;
  traceId: string;
}>;

type Dependencies = {
  repo: {
    load(orderId: string): Promise<LoadedOrder>;
  };
  audit: {
    write(event: AuditEvent): Promise<void>;
  };
};

// TRẠNG THÁI DÙNG CHUNG TOÀN PROCESS, SAI CHO REQUEST.
let activeTenantId = "";
let activeTraceId = "";

async function handleOrderBefore(
  request: OrderRequest,
  deps: Dependencies
): Promise<string> {
  activeTenantId = request.tenantId;
  activeTraceId = request.traceId;

  const order = await deps.repo.load(request.orderId);

  await deps.audit.write({
    orderId: order.id,
    tenantId: activeTenantId,
    traceId: activeTraceId
  });

  return order.id;
}
```

Đường thành công **khi chỉ có một request** có vẻ đúng. Nhưng khi A đang `await deps.repo.load("A")` và B bắt đầu, B có thể ghi đè hai biến global trước khi A tới bước audit. Hàm `handleOrderBefore` không còn sử dụng context mà A đã nhận lúc bắt đầu.

### 3.2. Sơ đồ xen kẽ: lỗi xảy ra sau một `await`

```mermaid
sequenceDiagram
    participant A as Request A
    participant G as Global activeTenantId
    participant B as Request B
    participant DB as Repository
    participant AU as Audit
    A->>G: ghi TENANT_A
    A->>DB: load(A), chờ Promise
    B->>G: ghi TENANT_B
    B->>DB: load(B)
    DB-->>B: hoàn tất B
    B->>AU: audit B, TENANT_B
    DB-->>A: hoàn tất A
    A->>G: đọc activeTenantId = TENANT_B
    A->>AU: audit A, TENANT_B (SAI)
```

Không cần multi-thread để xảy ra lỗi: trong Node.js, các request có thể **xen kẽ nhau qua điểm bất đồng bộ**. Chạy nhiều worker process còn tạo thêm rủi ro khác: mỗi process có **bản global riêng**, nên dữ liệu toàn cục trong bộ nhớ cũng không phải một nguồn chia sẻ đáng tin giữa các instance.

### Vì sao `try/finally` đặt lại global vẫn không giải quyết được?

Một người có thể đề xuất:

```ts
const previous = activeTenantId;
activeTenantId = request.tenantId;
try {
  await doWork();
} finally {
  activeTenantId = previous;
}
```

Cách này chỉ hợp lý trong vài phạm vi **đồng bộ, không xen kẽ** và được quản lý rất chặt. Với request bất đồng bộ, A và B có thể đặt/khôi phục chéo nhau, khiến một request đọc trạng thái của request khác. `finally` đảm bảo có cleanup khi thoát nhánh, **không tự tạo request isolation**. Cần loại bỏ trạng thái “đang hoạt động” dùng chung, không chỉ hứa sẽ xóa nó sau.

## 4. Sửa đúng ranh giới: RequestContext tường minh

Một phương án dễ kiểm chứng là tạo **RequestContext riêng khi nhận request**, rồi truyền nó tới những thao tác cần biết tenant hoặc trace. Với ví dụ đơn giản, request đã được xác minh ở tầng vào.

```ts
type RequestContext = Readonly<{
  tenantId: string;
  traceId: string;
}>;

function contextFromAuthenticatedRequest(
  request: OrderRequest
): RequestContext {
  return {
    tenantId: request.tenantId,
    traceId: request.traceId
  };
}

async function handleOrder(
  request: OrderRequest,
  deps: Dependencies
): Promise<string> {
  const context = contextFromAuthenticatedRequest(request);
  return loadAndAuditOrder(request.orderId, context, deps);
}

async function loadAndAuditOrder(
  orderId: string,
  context: RequestContext,
  deps: Dependencies
): Promise<string> {
  const order = await deps.repo.load(orderId);

  await deps.audit.write({
    orderId: order.id,
    tenantId: context.tenantId,
    traceId: context.traceId
  });

  return order.id;
}
```

**Đây là phương án thay thế**, không phải khai báo cùng tên với `handleOrderBefore`. Trong ví dụ, hàm nhận context rõ ràng và không dùng `activeTenantId`/`activeTraceId`.

Tại sao an toàn hơn trước lỗi đang xét?

1. Mỗi lời gọi tạo một `context` riêng; A và B không thay được **tham chiếu** mà lời gọi kia đã nhận.
2. `RequestContext` giữ primitive `string`; không có object con mutable được chia sẻ trong ví dụ.
3. Cả trước và sau `await`, `loadAndAuditOrder` vẫn đọc từ **tham số cùng một lời gọi**.
4. Chữ ký cho thấy hàm phụ thuộc tenant/trace; unit test có thể truyền context trực tiếp.
5. Dữ liệu được truyền theo ranh giới nghiệp vụ: tenant/trace của request, không phải config chung.

**Giới hạn:** `Readonly<T>` trong TypeScript là ràng buộc **kiểu nông**, không tự đóng băng object ở runtime. Nếu context chứa mutable object hoặc được truyền tới code không tin cậy, dùng immutable representation/snapshot và không đưa token/bí mật không cần thiết vào context. `contextFromAuthenticatedRequest` chỉ đúng nếu `request` thật sự đã đi qua xác thực/ủy quyền; không lấy tenant từ payload client rồi mặc nhiên coi an toàn.

### Refactoring hay sửa bug?

Ở đường thực thi tuần tự, hàm cũ và mới trả cùng `order.id` và ghi cùng audit. Trong tình huống **nhiều request đồng thời**, bản cũ có bug và bản mới sửa bug: đó là **thay đổi hành vi có chủ đích nhằm đáp ứng hợp đồng đúng**. Không gọi nó là “refactoring giữ nguyên hành vi” theo nghĩa tuyệt đối. Khi làm PR, nên nêu rõ bug concurrency, test tái hiện và thay đổi cách truyền context; có thể tách PR nếu phạm vi hệ thống rộng.

### Context không phải “túi mọi thứ”

Một `RequestContext` tốt chỉ chứa thông tin **ổn định trong một request, cần cho nhiều bước và có cùng vòng đời**. Không nhét toàn bộ `User` mutable, mọi bản ghi DB, transaction hiện hành, cache không giới hạn, payment token hay các cờ nghiệp vụ không liên quan vào đó. Dữ liệu quan trọng theo một use case vẫn nên được truyền ở tham số rõ nghĩa.

## 5. Test xác định lỗi xen kẽ và xác nhận bản sửa

Race condition thường khó tái hiện khi test dựa vào `setTimeout` hoặc “thử chạy 100 lần”. Với ví dụ, ta kiểm soát **thời điểm Promise của repository hoàn tất** để buộc A/B xen kẽ theo trình tự xác định.

### 5.1. Deferred Promise để điều khiển thứ tự

```ts
import { describe, expect, it } from "vitest";

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(next => { resolve = next; });
  return { promise, resolve };
}

function createFixture() {
  const pendingA = deferred<LoadedOrder>();
  const pendingB = deferred<LoadedOrder>();
  const auditEvents: AuditEvent[] = [];

  const deps: Dependencies = {
    repo: {
      load(orderId) {
        if (orderId === "A") return pendingA.promise;
        if (orderId === "B") return pendingB.promise;
        throw new Error("Unknown order");
      }
    },
    audit: {
      async write(event) {
        auditEvents.push(event);
      }
    }
  };

  return { pendingA, pendingB, auditEvents, deps };
}

const requestA: OrderRequest = {
  orderId: "A",
  tenantId: "TENANT_A",
  traceId: "TRACE_A"
};
const requestB: OrderRequest = {
  orderId: "B",
  tenantId: "TENANT_B",
  traceId: "TRACE_B"
};
```

### 5.2. Test chứng minh global state tạo lỗi

```ts
describe("global request state: characterization", () => {
  it("bản cũ gán nhầm tenant/trace cho request A", async () => {
    const f = createFixture();

    const a = handleOrderBefore(requestA, f.deps);
    const b = handleOrderBefore(requestB, f.deps);

    f.pendingB.resolve({ id: "B" });
    await b;
    f.pendingA.resolve({ id: "A" });
    await a;

    expect(f.auditEvents).toEqual([
      { orderId: "B", tenantId: "TENANT_B", traceId: "TRACE_B" },
      // Đây là dấu vết của BUG, không phải hành vi muốn giữ.
      { orderId: "A", tenantId: "TENANT_B", traceId: "TRACE_B" }
    ]);
  });
});
```

Test này dùng để **tái hiện** và chứng minh lỗi của phiên bản cũ. Nó không phải kỳ vọng nên duy trì sau khi refactor. Khi sửa bug, hãy thay test mô tả hành vi lỗi bằng test yêu cầu **isolation đúng**.

### 5.3. Test yêu cầu mỗi request giữ context riêng

```ts
describe("request-scoped context", () => {
  it("hai request xen kẽ vẫn ghi đúng tenant và trace", async () => {
    const f = createFixture();

    const a = handleOrder(requestA, f.deps);
    const b = handleOrder(requestB, f.deps);

    f.pendingB.resolve({ id: "B" });
    await b;
    f.pendingA.resolve({ id: "A" });
    await a;

    expect(f.auditEvents).toEqual([
      { orderId: "B", tenantId: "TENANT_B", traceId: "TRACE_B" },
      { orderId: "A", tenantId: "TENANT_A", traceId: "TRACE_A" }
    ]);
  });

  it("đảo thứ tự hoàn tất vẫn không làm lẫn context", async () => {
    const f = createFixture();
    const a = handleOrder(requestA, f.deps);
    const b = handleOrder(requestB, f.deps);

    f.pendingA.resolve({ id: "A" });
    await a;
    f.pendingB.resolve({ id: "B" });
    await b;

    expect(f.auditEvents.map(e => e.tenantId))
      .toEqual(["TENANT_A", "TENANT_B"]);
  });
});
```

Test thứ hai minh họa **đảo thứ tự hoàn tất**. Trong suite thực tế, nên bổ sung test lỗi bằng deferred có `reject` và xác nhận không ghi audit cho request thất bại, không rò context sang request khác.

**Hai điểm quan trọng:**

- Không dùng timer và không phụ thuộc scheduler chạy nhanh/chậm: fixture cho kết quả **xác định**.
- Test chỉ chứng minh không **ghi nhầm thông tin vào audit** với dependency của ví dụ. Nó không kiểm tra authorization thực sự, truy vấn có lọc tenant hay distributed tracing của production. Cần test tích hợp/security phù hợp nếu chúng là hợp đồng hệ thống.

### 5.4. Trường hợp biên cần thêm

| Tình huống | Rủi ro | Kiểm chứng |
| --- | --- | --- |
| Một request thất bại giữa chừng | Context sót sang request kế tiếp | Test reject/cleanup và response lỗi |
| Request bị hủy/timeout | Tác vụ con giữ context và tài nguyên quá lâu | Cancellation, cleanup, timeout test |
| Hai tenant cùng order ID | Repo truy vấn sai phạm vi dữ liệu | Test authorization và tenant-scoped query |
| Event/job chạy sau response | Mang nhầm context đã hết vòng đời | Tạo context job riêng, giữ correlation cần thiết |
| Async callback/timer/queue | Context propagation có giới hạn theo runtime | Integration test của runtime/framework |
| Server nhiều process/instance | Map singleton không chia sẻ, dữ liệu không nhất quán | Test triển khai, store chung nếu cần |
| Test chạy song song | Global reset ở test A phá test B | Isolation test không dựa mutable singleton |

## 6. Session scope khác request scope thế nào?

**Request scope** kết thúc khi công việc thuộc request hoàn tất. **Session scope** có thể kéo dài qua **nhiều request** của cùng một phiên đăng nhập hoặc giỏ nháp. Vì vậy, không thể đưa mọi thứ về request scope: nếu nghiệp vụ yêu cầu sở thích ngôn ngữ hay draft cart tồn tại qua các request, state cần lưu ở session store hoặc nơi lưu trữ có định danh phù hợp.

### Minh họa lỗi global session

```ts
// Sai: mọi người dùng trên cùng process ghi vào cùng object.
let currentSession = {
  preferredLocale: "vi",
  cartId: ""
};

function changeCart(cartId: string) {
  currentSession.cartId = cartId;
}
```

Đây **không phải** session store: không có khóa session, quyền truy cập, thời hạn, logout hoặc đồng bộ đa instance. Nếu hai người dùng gọi `changeCart`, giá trị của người trước bị ghi đè.

### Session store phải dùng danh tính được xác thực

```ts
type SessionData = Readonly<{
  preferredLocale: string;
  cartId?: string;
  version: number;
}>;

interface SessionStore {
  get(sessionId: string): Promise<SessionData | undefined>;

  // Minh họa update có kiểm soát version, trả false nếu conflict.
  compareAndSet(
    sessionId: string,
    expectedVersion: number,
    next: SessionData
  ): Promise<boolean>;
}

async function changePreferredLocale(
  verifiedSessionId: string,
  newLocale: string,
  sessions: SessionStore
): Promise<void> {
  const existing = await sessions.get(verifiedSessionId);
  if (!existing) throw new Error("Session expired");

  const changed = await sessions.compareAndSet(
    verifiedSessionId,
    existing.version,
    {
      ...existing,
      preferredLocale: newLocale,
      version: existing.version + 1
    }
  );
  if (!changed) throw new Error("Concurrent session update");
}
```

Ví dụ trên chỉ thể hiện cách quản lý **vòng đời và cập nhật**; `verifiedSessionId` giả định đã qua middleware xác thực. Không lấy session ID bất kỳ từ client rồi tin mà không xác minh. Trong production, session còn cần các chính sách **TTL, revoke/logout, khóa truy cập, bảo vệ dữ liệu nhạy cảm, rotation và quản lý đồng thời**.

### Những câu hỏi hay bị bỏ qua

- “Một phiên” nghĩa là mỗi thiết bị, mỗi browser tab hay một tài khoản trên nhiều thiết bị?
- Dữ liệu có còn hợp lệ sau khi logout hoặc đổi quyền không?
- Session state có được share qua các instance hoặc worker process không?
- Hai request cùng sửa giỏ hàng: cập nhật nào thắng, có dùng version/transaction không?
- Một request có thể có override `locale`, nhưng có nên ghi thay `preferredLocale` của session không?
- Dữ liệu lưu trong cookie có cần ký/mã hóa theo quy trình, giới hạn kích thước và thời hạn không?

**Session scope không có nghĩa “đặt vào một global Map keyed by user ID”**. Một Map trong bộ nhớ vẫn cần TTL/cleanup và có thể không bền hoặc không đồng nhất giữa server instances. Mức lưu trữ phải đáp ứng nhu cầu triển khai và an toàn của hệ thống.

## 7. Transaction, job và singleton: ba vòng đời dễ bị nhầm

### 7.1. Transaction context chỉ sống trong một unit of work

```ts
interface Transaction {
  updateOrder(orderId: string): Promise<void>;
  writeAudit(orderId: string): Promise<void>;
}

interface UnitOfWork {
  withinTransaction<T>(
    work: (tx: Transaction) => Promise<T>
  ): Promise<T>;
}

async function finalizeOrder(
  orderId: string,
  unitOfWork: UnitOfWork
): Promise<void> {
  await unitOfWork.withinTransaction(async tx => {
    await tx.updateOrder(orderId);
    await tx.writeAudit(orderId);
  });
}
```

Đây là **ví dụ hợp đồng API** cho transaction, không phải implementation database hoàn chỉnh. Nếu implementation bảo đảm commit/rollback, mọi thao tác trong callback dùng **cùng tx**. Không nên lưu `let currentTransaction` cấp module rồi để request khác vô tình dùng chung; transaction có vòng đời và tài nguyên riêng. Nếu hệ thống sử dụng nested transaction, retry hoặc propagation, phải tuân theo semantics của framework/driver cụ thể.

### 7.2. Background job phải có context riêng

Khi một HTTP request tạo job bất đồng bộ, job có thể chạy **sau khi request đã kết thúc** và thậm chí trên một máy khác. Đừng để job đọc `activeTenantId` hoặc `requestStore.getStore()` từ HTTP request trước; hãy đưa **thông tin cần thiết có nguồn tin cậy** vào message/job payload rồi tái tạo JobContext ở worker:

```ts
type JobContext = Readonly<{
  jobId: string;
  tenantId: string;
  correlationId: string;
  attempt: number;
}>;

async function processInvoiceJob(
  context: JobContext,
  invoiceId: string,
  invoiceService: {
    generate(invoiceId: string, tenantId: string): Promise<void>;
  }
): Promise<void> {
  await invoiceService.generate(invoiceId, context.tenantId);
}
```

**Lưu ý bảo mật:** dữ liệu job cần được xác thực/ủy quyền theo threat model của hệ thống; không tin tenant từ message ngoài mà không kiểm tra. `correlationId` có thể nối trace nhưng không thay `jobId` hoặc quyền truy cập; `attempt` thuộc một lần retry, còn nghiệp vụ cần idempotency theo một khóa ổn định riêng.

### 7.3. Những gì được chia sẻ toàn process một cách hợp lý

Một pool kết nối có thiết kế concurrent, logger không giữ current-user mutable, metrics client, immutable configuration snapshot và registry policy bất biến có thể là **process-scoped dependencies**. Điều cần phân biệt:

```ts
const featureDefaults = Object.freeze({
  orderTimeoutMs: 5000,
  enableReceipt: true
});

// Có thể chia sẻ config bất biến.
// Không đặt userId, tenantId, traceId hiện hành vào đây.
```

Ngay cả cấu hình cũng có thể được **reload**: nếu một yêu cầu cần nhìn thấy cùng một phiên bản policy trong suốt luồng, hãy lấy **snapshot/version** vào request hoặc transaction. Chia sẻ tài nguyên an toàn không có nghĩa chia sẻ state mutable không kiểm soát.

## 8. Các cách triển khai request scope: chọn theo mức độ rõ ràng

| Kỹ thuật | Ưu điểm | Đánh đổi / khi cần kiểm tra |
| --- | --- | --- |
| **Truyền tham số tường minh** | Dependency hiện rõ ở chữ ký, test đơn giản, không phụ thuộc framework | Truyền qua nhiều tầng; tránh context quá lớn |
| **Tạo đối tượng service theo request** | Đóng gói dữ liệu request và dependency liên quan | Phải bảo đảm không vô tình đăng ký singleton |
| **Scoped dependency injection** | Framework quản lý vòng đời và cleanup, caller không phải truyền lặp | Scope semantics tùy framework; kiểm tra injection vào singleton |
| **AsyncLocalStorage (Node.js)** | Cho phép truy cập context trong một chuỗi async mà không truyền ở mọi call | Dependency trở nên ẩn; cần xác minh async propagation, cleanup và tích hợp runtime |
| **Context nội bộ framework** | Tận dụng middleware/request storage chuẩn | Cần biết scope, concurrency, streaming và background task |
| **Session store keyed** | Duy trì state qua nhiều request | Không thay thế request context; cần auth, TTL, concurrency, persistence |

### 8.1. Truyền tường minh thường là điểm xuất phát tốt

Với miền nghiệp vụ, hàm như:

```ts
function calculateTenantPrice(
  order: Order,
  tenantPricing: TenantPricingPolicy
): number {
  // Quy tắc dựa trên policy của tenant cụ thể.
  return tenantPricing.quote(order);
}
```

có dependency rõ ràng hơn `calculateTenantPrice(order)` mà bên trong âm thầm đọc `getCurrentTenant()`. Người dùng có thể xem signature, test với policy giả và không cần khởi tạo một môi trường request toàn cục.

### 8.2. Khi AsyncLocalStorage có ích và giới hạn của nó

Trong môi trường **Node.js**, `AsyncLocalStorage` là một lựa chọn truyền context theo luồng bất đồng bộ khi framework/middleware hỗ trợ. Ví dụ tối giản:

```ts
import { AsyncLocalStorage } from "node:async_hooks";

const requestContextStore = new AsyncLocalStorage<RequestContext>();

function withinRequest<T>(
  context: RequestContext,
  work: () => Promise<T>
): Promise<T> {
  return requestContextStore.run(context, work);
}

function requireRequestContext(): RequestContext {
  const context = requestContextStore.getStore();
  if (!context) throw new Error("Missing request context");
  return context;
}
```

Ví dụ sử dụng trong middleware/adapter **sau xác thực**:

```ts
async function adapterHandler(
  request: OrderRequest,
  deps: Dependencies
): Promise<string> {
  const context = contextFromAuthenticatedRequest(request);
  return withinRequest(context, () => handleOrder(request, deps));
}
```

Tuy nhiên, `handleOrder` trong ví dụ vẫn truyền context **tường minh**; wrapper AsyncLocalStorage chỉ minh họa phạm vi, không bắt buộc. Trong ứng dụng thực, nếu có log/trace helper dùng `requireRequestContext()`, phải kiểm tra chúng được gọi **bên trong scope**, không có đường chạy ngoài request mà gây `Missing request context`.

**Không coi AsyncLocalStorage là giải pháp “thần kỳ”:**

- Nó không phải session store, không có persistence và không tự đưa context qua **process, queue hay network**.
- Một vài integration với callback/event emitter/native addon hoặc task được tạo ngoài scope có thể cần xử lý propagation riêng; kiểm thử với runtime/framework thật.
- Nếu mở task tiếp tục sau khi response kết thúc, phải quyết định vòng đời và dữ liệu nào được giữ; tránh giữ object request lớn hoặc secret lâu hơn cần thiết.
- `getStore()` tạo **phụ thuộc ẩn**. Có thể dùng cho logging/tracing ở tầng hạ tầng, trong khi domain function vẫn ưu tiên dependency rõ ràng.
- Store là một object, **không tự bất biến**; không chia sẻ object mutable rồi cho mọi tầng sửa tùy ý.

### 8.3. Scoped DI không được “rò” vào singleton

Nếu `CurrentTenantService` được đăng ký request-scoped nhưng `PricingService` singleton giữ một **instance được lấy từ request đầu tiên**, nó có thể tiếp tục dùng tenant của request đó cho mọi request sau. Tùy framework, scope mismatch có thể bị chặn lúc cấu hình hoặc chỉ phát lộ khi runtime. Cần hiểu lifecycle của container, các factory, proxy và cleanup; test nhiều request song song cùng process và nhiều instance nếu relevant.

## 9. Kế hoạch refactoring từ global sang scope đúng

```mermaid
flowchart TD
    A["Tìm mutable globals và singleton có state"] --> B["Kiểm kê read/write/callers"]
    B --> C["Gán ý nghĩa và vòng đời từng field"]
    C --> D{"Request, session, tx, job hay process?"}
    D --> E["Chọn owner và cơ chế scope"]
    E --> F["Khóa hành vi/test; tái hiện race"]
    F --> G["Tạo context/contract mới"]
    G --> H["Chuyển một đường gọi sang context"]
    H --> I["Test đồng thời, lỗi, cleanup"]
    I --> J{"Còn đọc/ghi global cũ?"}
    J -- "Có" --> K["Chuyển caller và cập nhật adapter"]
    K --> H
    J -- "Không" --> L["Xóa state cũ, kiểm tra deployment"]
```

### Bước 1 — Liệt kê state và đường đọc/ghi

Tìm biến mutable cấp module, singleton object có field `current...`, global mutable Map, static field, helper `setCurrentTenant`/`getCurrentTenant`, middleware gắn context tạm và code test thay đổi singleton. Đọc call site và dependency graph; đừng suy rằng tên biến `cache` nghĩa là nó an toàn.

Ghi bản đồ đơn giản:

| Field | Writer | Reader | Lifetime đúng | Nguy cơ |
| --- | --- | --- | --- | --- |
| `activeTenantId` | Middleware của mọi request | Audit, repository helper | Request | Cross-tenant bleed |
| `traceId` | Request ingress | Logger | Request hoặc job riêng | Trace sai/khó điều tra |
| `preferredLocale` | Trang account/session update | UI rendering | Session/account tùy hợp đồng | Ghi đè giữa người dùng |
| `txConnection` | Unit of work | Repository trong transaction | Transaction | Transaction bị chia sẻ nhầm |
| `defaultTimeoutMs` | Startup/config reload có kiểm soát | Service clients | Process/config version | Reload không nhất quán |
| `pendingJobAttempt` | Worker nhận job | Retry policy | Job attempt | Trộn attempt giữa job |

### Bước 2 — Xác định nguồn tin cậy và bất biến

Với `tenantId`, nguồn thường là hệ thống auth/authorization; với trace, có thể khởi tạo hoặc xác minh đầu vào tương ứng; với session, có cơ chế key và expiry. Xác định giá trị **bắt buộc** hay **tùy chọn**, có thể đổi trong vòng đời không, ai được phép sửa, xử lý thiếu context thế nào. Không tạo default tenant để một hàm “luôn chạy được” nếu thiếu context là lỗi nghiêm trọng.

### Bước 3 — Viết test tái hiện trường hợp xấu

Dùng deferred Promise hoặc fake dependency để bảo đảm trình tự gây race, thay vì sleep ngẫu nhiên. Viết test cho một request bình thường, hai request xen kẽ, lỗi giữa chừng, context thiếu, job tách biệt và session concurrent update theo nhu cầu.

### Bước 4 — Chọn scope nhỏ nhất đáp ứng hợp đồng

Dùng local value cho một phép tính; request context cho tenant/trace; session store cho dữ liệu qua nhiều request; transaction handle cho một unit of work; job context cho từng message; process singleton chỉ cho tài nguyên hoặc cấu hình share hợp lệ.

### Bước 5 — Di chuyển caller từng bước

Ưu tiên luồng nhạy cảm như auth, tenant, audit, thanh toán. Thêm parameter object hoặc scoped provider rõ nghĩa; giữ adapter nếu phải đảm bảo API cũ, nhưng **không để hai đường đọc trạng thái khác nhau tồn tại vô thời hạn**. Nếu một API cũ dựa vào global mặc định không xác định, cần quyết định tương thích và test rõ, không âm thầm chuyển mọi caller về cùng một default.

### Bước 6 — Kiểm tra lỗi và cleanup

Trong đường success cũng như error/cancellation, context không được rò. Session có TTL/revoke, transaction commit/rollback và release connection, worker hoàn tất phải bỏ tham chiếu request cũ. Async context chỉ giảm công truyền, **không tự thực hiện cleanup của mọi tài nguyên**.

### Bước 7 — Loại đường global và đo kết quả

Khi tất cả caller hợp lệ đã chuyển, xóa `activeTenantId` và setter/getter cũ; cập nhật mock/test/tài liệu. Nếu có consumer bên ngoài, cần deprecation/versioning. Đánh giá test flakiness, số biến mutable process-scoped, số đường nhập tenant không xác thực, coupling và số điểm phải đổi khi thêm context field.

## 10. Sai lầm phổ biến khi “sửa” Global Data

### 10.1. Chuyển global sang singleton có tên đẹp

```ts
class RequestState {
  tenantId = "";
}
export const requestState = new RequestState();
```

Tên class `RequestState` không biến instance singleton thành request-scoped. Nơi nào import cũng đang đọc/ghi **cùng một object**. Cần đúng phạm vi khởi tạo và giải phóng, không chỉ di chuyển nơi khai báo.

### 10.2. Tạo `EverythingContext` mutable và truyền khắp nơi

Một object chứa `tenant`, `user`, database transaction, session, currency, gateway, logger, cache, feature flags và hàng chục field mutable có thể che trách nhiệm và kéo dài vòng đời sai. Hãy chia **context theo ranh giới thực**; truyền dependency của use case một cách tường minh, hạn chế quyền ghi.

### 10.3. Dùng session cho trạng thái request

Nếu lưu `currentTraceId` hoặc một trạng thái “đang xử lý bước 2” vào session rồi hai tab gửi request cùng lúc, chúng có thể ghi đè nhau. Những dữ liệu này nên **riêng từng request**; session chỉ chứa thông tin có ngữ nghĩa xuyên request.

### 10.4. Dùng request scope cho state cần sống lâu

Giỏ hàng nháp phải tồn tại qua request nhưng chỉ nằm trong memory của request handler thì sẽ mất sau khi response xong. Nếu cần phiên/account, dùng store có danh tính, thời hạn và concurrency semantics.

### 10.5. Dùng global Map không giới hạn làm session store

`const sessions = new Map()` chạy trong một process không tự có TTL, cleanup, consistency đa instance, revoke hoặc chống memory leak. Nếu dùng cache cục bộ, phải xác định chiến lược eviction, key, isolation và khả năng phục hồi. Không đặt secret nguyên văn vào cache không được kiểm soát.

### 10.6. Default tenant hay user khi không có context

`getCurrentTenant() ?? "default"` có thể làm lỗi isolation biến thành truy cập nhầm dữ liệu. Đối với những giá trị gắn với quyền truy cập, **thiếu context cần có đường lỗi rõ**, không im lặng dùng một tenant khác.

### 10.7. Coi tracing context là authorization

Một `traceId` có thể nhận từ client hoặc được truyền qua hạ tầng; nó là thông tin quan sát, **không chứng minh quyền truy cập**. Tương tự, một string `tenantId` trong RequestContext không tự xác nhận người gọi được phép truy vấn tenant đó. Hệ thống thật phải thực hiện auth/authz ở boundary và ràng buộc repository/query.

### 10.8. Giữ reference tới request sau khi job bắt đầu

Một background task vô tình đóng trên `req`/`res` và giữ nó tới vài giờ sau có thể giữ dữ liệu nhạy cảm và tài nguyên không cần thiết. Hãy truyền **payload nhỏ, đã xác thực và các giá trị correlation tối thiểu**, tạo job context mới; xử lý quyền lại khi cần.

### 10.9. Bỏ qua tác dụng phụ và thời điểm đọc config

Một singleton trước đây lấy cấu hình một lần; chuyển sang request-scoped làm nó load config ở mỗi request có thể đổi thời điểm đọc, số lần I/O và hiệu năng. Ngược lại, tạo process cache cho policy thay đổi theo tenant có thể trả giá sai. Chốt snapshot/version theo hợp đồng và test các đường đọc.

### 10.10. Tin unit test một request là đủ

Bug global state thường chỉ xuất hiện khi request xen kẽ. Cần test concurrency xác định, và khi quan trọng cần integration test với middleware, DB, queue, session store và nhiều process. Unit test tuần tự không chứng minh cô lập tenant hay transaction.

## 11. Chỉ số giúp phát hiện và đánh giá, không thay thế kết luận

| Tín hiệu | Có thể hỗ trợ | Không chứng minh được |
| --- | --- | --- |
| Số biến mutable ở cấp module/process | Ứng viên global state cần review | Mỗi biến đều sai vòng đời |
| Số singleton có `currentUser`/`tenant` | Nơi có thể rò context | Hệ thống thật sự rò nếu chưa kiểm thử |
| Test flakiness do chạy song song | Phụ thuộc state toàn cục giữa test | Mọi flakiness là do Global Data |
| Số hàm đọc context ẩn | Mức độ dependency khó thấy | Context ẩn luôn sai; tracing hạ tầng có thể chấp nhận |
| Số lỗi audit/tenant nhầm | Rủi ro và tác động thực tế | Chỉ đổi sang request scope là đủ bảo mật |
| Số instance/worker và lưu lượng đồng thời | Khả năng global state bị chia cắt hoặc đua | Không có concurrency là không có vấn đề thiết kế |
| Số nơi cần sửa khi thêm một field context | Shotgun Surgery hoặc context thiết kế sai | Thêm field luôn phải làm ở một nơi |
| Thời gian sống session/cached entries | Nguy cơ leak, stale, revoke sai | Tuổi thọ dài luôn là lỗi |

Một mục tiêu hợp lý sau refactor là **giảm số nguồn trạng thái mutable không đúng vòng đời, làm rõ dependency, giảm lỗi đồng thời và giữ dữ liệu giữa tenant/request không thể lẫn nhau theo hợp đồng**. Không đặt KPI “không còn bất kỳ singleton nào”: singleton giữ tài nguyên concurrent-safe có thể hoàn toàn đúng.

## 12. Bài tập vận dụng

### Bài tập A — Hai request cùng process

Request A đặt `activeTenantId = "A"` và đang chờ database. Request B đổi thành `"B"`; A tiếp tục ghi audit. Vì sao đây không chỉ là lỗi khi chạy nhiều thread? Hãy viết một test không dùng `setTimeout` để tái hiện.

*Gợi ý:* Promise bất đồng bộ cho phép xen kẽ cùng một event loop. Dùng hai deferred Promise và chủ động resolve B trước A; kiểm tra audit của A vẫn ghi A ở thiết kế đúng.

### Bài tập B — Cái gì nên sống qua nhiều request?

Ứng dụng cần giữ ngôn ngữ ưa thích, trace ID và cart nháp của người dùng. Hãy gán mỗi dữ liệu cho request/session/account/job hoặc nơi lưu khác, kèm lý do.

*Gợi ý:* Trace ID thuộc request/job; preferred locale có thể thuộc account hoặc session theo hợp đồng; cart nháp phải có lưu trữ phù hợp nếu cần sống qua nhiều request. Không tạo một `currentSession` global.

### Bài tập C — Singleton giữ connection pool

Một service có singleton database pool được thiết kế cho dùng đồng thời. Reviewer muốn đổi pool thành request scope vì “mọi global đều là smell”. Có nên đồng ý ngay?

*Gợi ý:* Không. Pool thường là tài nguyên process-scoped hợp lệ; transaction handle/connection đang dùng trong một transaction lại cần scope riêng. Đánh giá thread safety, giới hạn tài nguyên và lifecycle thay vì xóa singleton máy móc.

### Bài tập D — AsyncLocalStorage thay thế mọi tham số?

Team đưa tenant vào `AsyncLocalStorage` rồi xóa `tenantId` khỏi toàn bộ domain API. Unit test cần tạo async store cho mọi phép tính và khi chạy worker ngoài HTTP gặp `Missing request context`. Thiết kế nên điều chỉnh thế nào?

*Gợi ý:* Sử dụng async context ở middleware/logging phù hợp, nhưng domain/business methods nên nhận tenant hoặc policy tường minh khi đó là dependency ý nghĩa. Mỗi background job tạo context riêng; không phụ thuộc HTTP context không tồn tại.

### Bài tập E — Session update bị ghi đè

Hai tab cùng đọc `SessionData.version = 8`, một tab đổi locale, tab kia đổi cart. Cả hai ghi toàn bộ object trở lại không có version check, khiến một thay đổi mất. Việc lưu session trong Redis có tự sửa vấn đề không?

*Gợi ý:* Không. Cần xác định granularity và concurrency semantics như compare-and-set/transaction/version, retry có kiểm soát hoặc tách các phần state theo key/bounded ownership. Store chung không tự làm update nguyên tử ở cấp nghiệp vụ.

### Bài tập F — Job dùng tenant của request vừa kết thúc

Một worker queue gọi `getCurrentTenant()`; lúc không có request thì fallback về `"public"`. Hãy nêu lỗi có thể xảy ra và cách đổi.

*Gợi ý:* Job có thể chạy sai tenant hoặc không có quyền phù hợp. Message/job cần tenant được xác thực theo threat model, correlation ID, định danh job và context riêng. Khi thiếu context bắt buộc phải lỗi rõ, không fallback mù.

### Bài tập G — Transaction lưu trên singleton

`UnitOfWork.currentTx` được gán khi mở transaction; request khác đến trong lúc transaction đang chạy và gọi repository thông qua `currentTx`. Vì sao không đủ để thêm `finally { currentTx = undefined }`?

*Gợi ý:* Hai transaction có thể xen kẽ, thay/khôi phục chồng nhau trước khi finally chạy. Truyền handle tx theo callback, scope DI hoặc cơ chế propagation do framework bảo đảm; test rollback/commit và concurrent requests.

### Phiếu review Global Data theo vòng đời

```text
Ứng viên:             activeTenantId / activeTraceId
Ý nghĩa:              Tenant và correlation của một request
Vị trí hiện tại:       Mutable module globals
Writer/reader:        Middleware, audit, helper
Lifetime đúng:        Một request, không sống qua request khác
Nguy cơ:              Cross-request/tenant context bleed
Bằng chứng:           Deferred test A/B xen kẽ
Phương án:            RequestContext tường minh (hoặc DI đúng scope)
Nguồn xác thực:        Authenticated ingress / policy
Hợp đồng giữ:          Result, audit payload, lỗi và thứ tự I/O
Hành vi sửa có chủ đích: Audit A không ghi tenant B khi xen kẽ
Cần kiểm tra thêm:     Repo tenant filter, exception, job, cleanup
Không đưa vào scope:   Session cart, transaction handle, process pool
Test:                  Concurrency xác định, lỗi, integration auth/DB
Điều kiện hoàn tất:    Không còn caller đọc globals và test isolation đạt
```

## Ghi nhớ

**Trạng thái cần được đặt theo vòng đời mà nó thực sự thuộc về.** Dữ liệu của một request không được trở thành biến mutable toàn process; dữ liệu session phải có danh tính, expiry và chiến lược đồng thời; transaction handle chỉ thuộc một unit of work; background job cần context riêng; trong khi tài nguyên dùng chung concurrent-safe và cấu hình bất biến vẫn có thể ở application scope. Dùng **ngữ cảnh, call sites, test race xác định, hợp đồng auth/transaction và chỉ số vận hành** để phân biệt Global Data đáng xử lý với chia sẻ tài nguyên hợp lệ. Refactoring thành công làm dependency rõ ràng, bảo vệ **cô lập giữa request và tenant**, đồng thời không âm thầm thay đổi hành vi nghiệp vụ hoặc kéo dài dữ liệu qua sai vòng đời.
