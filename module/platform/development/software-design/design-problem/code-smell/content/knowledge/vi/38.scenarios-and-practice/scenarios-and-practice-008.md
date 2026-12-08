# Giảm dữ liệu toàn cục và kiểm chứng cô lập giữa các kiểm thử

Một module lập hóa đơn có biến toàn cục lưu tenant hiện tại, cache dùng chung và danh sách email đã gửi. Test A đổi tenant sang A rồi kiểm tra thuế; test B đổi tenant sang B rồi kiểm tra hóa đơn. Khi chạy riêng, cả hai đều xanh. Khi chạy cả suite theo thứ tự khác hoặc song song, test A đôi khi nhận thuế suất của tenant B. Một test khác thất bại vì danh sách email còn dữ liệu từ lần chạy trước.

Đây là dấu hiệu của **dữ liệu toàn cục có thể thay đổi** và **kiểm thử không cô lập**. Test phụ thuộc vào trạng thái do test khác để lại, thứ tự thực thi hoặc thời điểm chạy. Trong ứng dụng thật, cùng kiểu trạng thái ẩn còn có thể gây request này đọc context của request khác, cache không được invalidation hoặc dữ liệu của tenant này ảnh hưởng tenant khác.

Bài **“Giảm dữ liệu toàn cục và kiểm chứng cô lập giữa các kiểm thử”** thuộc chương **Tình huống và thực hành** của mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mô-đun giúp nhận diện *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery* để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; sau đó kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp.

**Sau bài học**, người học có thể phân biệt constant dùng chung với mutable global state; tìm hidden dependency và shared fixture; chuyển context thành dependency/input tường minh; tạo dữ liệu riêng cho mỗi test; cô lập database, file, clock, random, environment và mock; kiểm chứng test không phụ thuộc thứ tự hoặc chạy đồng thời; và chọn đúng lúc cần reset state, namespace riêng hay process isolation.

## 1. Vì sao dữ liệu toàn cục gây rủi ro?

Dữ liệu toàn cục là dữ liệu có thể được truy cập từ nhiều phần của chương trình mà không cần truyền qua tham số hoặc dependency rõ ràng. Nó có thể là:
- Biến ở module scope có thể thay đổi.
- Singleton giữ mutable state.
- Static field hoặc global registry.
- Cache dùng chung.
- Process environment hoặc system clock bị thay đổi trong test.
- Shared test database, thư mục tạm hoặc queue.
- Module-level mock hoặc spy không được khôi phục.

Một biến toàn cục có thể làm code ngắn hơn vì caller không cần truyền context. Nhưng nó tạo **hidden dependency**: nhìn chữ ký function không biết function đang đọc hoặc sửa trạng thái nào.

Ví dụ, function chỉ nhận invoice nhưng kết quả còn phụ thuộc active tenant, tax rates và cache toàn cục. Người đọc phải biết các biến ở nơi khác mới hiểu đầy đủ behavior.

### Hệ quả trong ứng dụng

- Request đồng thời có thể ghi đè context của nhau.
- Dữ liệu giữa tenant hoặc user có thể bị trộn.
- Cache có thể trả dữ liệu cũ hoặc sai phạm vi.
- Test thay đổi trạng thái làm test khác thất bại.
- Thứ tự test trở thành điều kiện ngầm.
- Debug khó vì trạng thái thay đổi ngoài call stack.
- Một thay đổi nhỏ có thể ảnh hưởng nhiều module không thấy qua dependency graph.

Không phải mọi dữ liệu global đều xấu. Hằng số bất biến, registry có lifecycle rõ hoặc cache được quản lý đúng có thể hợp lý. Vấn đề là **mutable state không có owner, boundary và quy tắc vòng đời rõ ràng**.

## 2. Phân biệt constant dùng chung và mutable global state

| Dạng dữ liệu | Ví dụ | Đánh giá |
| --- | --- | --- |
| Constant primitive | Mã currency mặc định, số giới hạn cố định | Thường an toàn nếu thực sự bất biến. |
| Constant object bất biến | Bảng mã quốc gia chỉ đọc | Có thể dùng chung nếu không có đường mutate. |
| Mutable module variable | currentTenantId, currentUser, currentLocale | Rủi ro cao vì nhiều caller có thể ghi. |
| Singleton có state | Global cart, current transaction, mutable service registry | Cần owner và lifecycle rõ; dễ gây coupling. |
| Shared cache | Map kết quả theo key | Có thể hợp lý nếu key, invalidation, concurrency và scope được thiết kế. |
| Test fixture dùng chung | Một repository in-memory được mọi test sửa | Dễ gây phụ thuộc thứ tự và dữ liệu rò giữa test. |
| Runtime ambient state | process.env, system clock, default timezone | Test phải khôi phục hoặc cô lập thay đổi. |

TypeScript có thể đánh dấu property là readonly, nhưng readonly ở compile time không tự đảm bảo deep immutability tại runtime. Một object được chia sẻ vẫn có thể bị mutate qua alias khác nếu cấu trúc không được bảo vệ.

### Quy tắc thực dụng

- Chia sẻ giá trị bất biến nếu nó có ý nghĩa dùng chung.
- Truyền dữ liệu thay đổi theo request qua input/context rõ ràng.
- Tạo mutable dependency theo scope cần thiết.
- Nếu cần singleton, ghi rõ ai sở hữu lifecycle, concurrency và invalidation.
- Không dùng reset toàn cục như cách che một thiết kế có hidden dependency.

## 3. Ví dụ lỗi: tenant context nằm trong biến toàn cục

Giả sử mỗi tenant có thuế suất khác nhau:

~~~ts
type Invoice = Readonly<{
  subtotalVnd: number;
}>;

const taxRatesBps: ReadonlyMap<string, number> = new Map<string, number>([
  ["tenant-a", 1_000],
  ["tenant-b", 2_000],
]);

let activeTenantId = "tenant-a";

function invoiceTotal(invoice: Invoice): number {
  const rateBps = taxRatesBps.get(activeTenantId);

  if (rateBps === undefined) {
    throw new Error("Unknown tenant");
  }

  const tax = Math.round(invoice.subtotalVnd * rateBps / 10_000);
  return invoice.subtotalVnd + tax;
}
~~~

Function invoiceTotal không thể hiện tenant trong input. Kết quả của cùng một invoice có thể thay đổi chỉ vì một đoạn code khác đổi activeTenantId.

### Test phụ thuộc thứ tự

~~~ts
import { expect, it } from "vitest";

it("tính tổng cho tenant A", () => {
  expect(invoiceTotal({ subtotalVnd: 1_000 })).toBe(1_100);
});

it("tính tổng cho tenant B", () => {
  activeTenantId = "tenant-b";
  expect(invoiceTotal({ subtotalVnd: 1_000 })).toBe(1_200);
});
~~~

Nếu test tenant B chạy trước, activeTenantId vẫn là tenant B khi test tenant A chạy; test A sẽ thất bại. Nếu test chạy song song, hai test có thể ghi/đọc biến ở những thời điểm khác nhau. Test chạy riêng có thể luôn xanh và che giấu vấn đề.

**Điểm quan trọng:** test không sai vì framework chạy ngẫu nhiên. Test đang phụ thuộc vào trạng thái chung không được khai báo trong setup của chính nó.

## 4. Refactor: truyền context tường minh

Thay vì đọc tenant toàn cục, truyền pricing context vào function:

~~~ts
type TenantPricingContext = Readonly<{
  tenantId: string;
  taxRateBps: number;
}>;

function calculateInvoiceTotal(
  invoice: Invoice,
  pricing: TenantPricingContext
): number {
  const tax = Math.round(
    invoice.subtotalVnd * pricing.taxRateBps / 10_000
  );

  return invoice.subtotalVnd + tax;
}
~~~

Test giờ tự cung cấp toàn bộ input:

~~~ts
it("tính tổng cho tenant A mà không phụ thuộc trạng thái ngoài", () => {
  const tenantA: TenantPricingContext = {
    tenantId: "tenant-a",
    taxRateBps: 1_000,
  };

  expect(calculateInvoiceTotal(
    { subtotalVnd: 1_000 },
    tenantA
  )).toBe(1_100);
});

it("tính tổng cho tenant B mà không phụ thuộc trạng thái ngoài", () => {
  const tenantB: TenantPricingContext = {
    tenantId: "tenant-b",
    taxRateBps: 2_000,
  };

  expect(calculateInvoiceTotal(
    { subtotalVnd: 1_000 },
    tenantB
  )).toBe(1_200);
});
~~~

Mỗi test tạo input riêng; không test nào phải dọn tenant hiện tại cho test khác. Function thuần dễ kiểm tra và có thể chạy đồng thời nếu input không bị mutate.

### Khi context lớn hơn

Nếu nhiều use case cần cùng một request context, tạo một object có owner rõ và truyền qua application boundary:

~~~ts
type RequestContext = Readonly<{
  requestId: string;
  tenantId: string;
  actorId: string;
  locale: string;
}>;

interface InvoiceUseCase {
  execute(
    command: CreateInvoiceCommand,
    context: RequestContext
  ): Promise<InvoiceResult>;
}
~~~

CreateInvoiceCommand và InvoiceResult là contract của application được định nghĩa tại module tương ứng. RequestContext nên được tạo từ thông tin request đã xác thực ở boundary; không nhận tenantId hoặc actorId tùy ý từ payload rồi xem đó là danh tính đáng tin cậy.

Không đưa mọi thứ của ứng dụng vào một GlobalContext khổng lồ. Chỉ truyền những dữ liệu cần cho use case; dependency có thể được chia theo capability để chữ ký không trở thành túi chứa mọi thứ.

## 5. Chuyển global service thành dependency có lifecycle rõ

Không phải lúc nào cũng có thể dùng function thuần. Một service có repository, clock và email sender có thể nhận dependency qua constructor:

~~~ts
type InvoiceRecord = Readonly<{
  id: string;
  issuedAt: Date;
  subtotalVnd: number;
}>;

type IssueInvoiceInput = Readonly<{
  invoiceId: string;
  subtotalVnd: number;
}>;

type InvoiceEmail = Readonly<{
  invoiceId: string;
}>;

interface Clock {
  now(): Date;
}

interface InvoiceRepository {
  save(invoice: InvoiceRecord): Promise<void>;
}

interface MailSender {
  send(message: InvoiceEmail): Promise<void>;
}

type InvoiceServiceDependencies = Readonly<{
  repository: InvoiceRepository;
  mailSender: MailSender;
  clock: Clock;
}>;

class InvoiceService {
  constructor(
    private readonly dependencies: InvoiceServiceDependencies
  ) {}

  async issue(input: IssueInvoiceInput): Promise<void> {
    const record: InvoiceRecord = {
      id: input.invoiceId,
      issuedAt: this.dependencies.clock.now(),
      subtotalVnd: input.subtotalVnd,
    };

    await this.dependencies.repository.save(record);
    await this.dependencies.mailSender.send({
      invoiceId: record.id,
    });
  }
}
~~~

Dependency injection không có nghĩa phải tạo một container framework. Có thể khởi tạo service ở composition root và truyền các dependency cụ thể. Lợi ích là:
- Nhìn constructor biết service cần gì.
- Test có thể cấp fake repository, fake clock và fake sender.
- Lifecycle của dependency được quyết định ở composition root.
- Không cần import singleton toàn cục từ mọi module.

## 6. Tạo fixture mới cho từng test

Một test nên tự sở hữu mutable state mà nó thay đổi. Thay vì dùng một repository chung cho cả file test, tạo factory:

~~~ts
type TestContext = {
  invoices: Map<string, InvoiceRecord>;
  sentEmails: InvoiceEmail[];
  now: Date;
};

function createTestContext(): TestContext {
  return {
    invoices: new Map(),
    sentEmails: [],
    now: new Date("2026-01-15T10:00:00.000Z"),
  };
}
~~~

Fake dependencies được tạo từ context riêng:

~~~ts
function createInvoiceServiceForTest(context: TestContext): InvoiceService {
  return new InvoiceService({
    repository: {
      async save(invoice) {
        context.invoices.set(invoice.id, invoice);
      },
    },
    mailSender: {
      async send(message) {
        context.sentEmails.push(message);
      },
    },
    clock: {
      now() {
        return new Date(context.now);
      },
    },
  });
}
~~~

Mỗi test tạo context mới:

~~~ts
it("lưu hóa đơn và gửi đúng thông báo", async () => {
  const context = createTestContext();
  const service = createInvoiceServiceForTest(context);

  await service.issue({
    invoiceId: "INV-001",
    subtotalVnd: 100_000,
  });

  expect(context.invoices.has("INV-001")).toBe(true);
  expect(context.sentEmails).toEqual([
    { invoiceId: "INV-001" },
  ]);
});
~~~

Factory này làm rõ dữ liệu nào thuộc test. Không cần gọi reset toàn cục trước mỗi test vì không có trạng thái dùng chung giữa các lần chạy.

## 7. Kiểm thử cô lập nghĩa là gì?

Một test được cô lập khi kết quả của nó không phụ thuộc vào:
- Test nào chạy trước hoặc sau.
- Test khác có mutate biến hoặc mock nào.
- Số lần suite đã chạy trước đó.
- Thời điểm thực của máy.
- Random seed không được kiểm soát.
- Dữ liệu còn lại trong database, file, queue hoặc cache.
- Test khác chạy song song trong cùng process.
- Trạng thái môi trường do test khác thay đổi.

Cô lập không có nghĩa mọi test phải chạy trong một process riêng hoặc không được chia sẻ immutable fixture. Mục tiêu là test có **precondition, dữ liệu, side effect và cleanup xác định**.

### Hai tính chất cần kiểm tra

- **Order independence:** kết quả không đổi khi thứ tự test thay đổi.
- **Repeatability:** chạy test lặp lại với cùng input và môi trường cho kết quả nhất quán.

Với test chạy song song, cần thêm:
- **Concurrency safety:** test không tranh chấp mutable resource hoặc namespace.
- **Isolation of effects:** dữ liệu và side effect của test này không xuất hiện trong test khác.

## 8. Dùng beforeEach/afterEach đúng cách

Setup/teardown hữu ích khi test framework cần lifecycle chung, nhưng phải tạo state mới hoặc khôi phục state đã thay đổi.

~~~ts
import { afterEach, beforeEach, vi } from "vitest";

let context: TestContext;
let service: InvoiceService;

beforeEach(() => {
  context = createTestContext();
  service = createInvoiceServiceForTest(context);
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});
~~~

Ví dụ trên tạo fixture mới trước mỗi test và khôi phục timer/mocks sau test. Nếu một test dùng fake timers hoặc thay đổi system time, hãy restore real timers và không để fake clock dùng chung giữa test.concurrent.

### Tránh setup ẩn quá rộng

Một beforeEach ở cấp file có thể tạo nhiều state mà test không cần. Một beforeEach ở cấp describe có thể che giấu dependency quan trọng. Nếu test chỉ đọc tên, hãy tạo fixture nhỏ ngay trong test hoặc dùng helper có tên mô tả.

Không dùng afterEach để âm thầm sửa mọi global state trong ứng dụng nếu cách đúng là bỏ hidden dependency. Reset là biện pháp bảo vệ tạm thời cho legacy code, không phải kiến trúc mặc định.

## 9. Cô lập clock, timezone và random

Code dùng trực tiếp Date.now(), new Date() hoặc Math.random() có thể tạo test phụ thuộc thời điểm.

### Truyền clock

~~~ts
interface Clock {
  now(): Date;
}

function isInvoiceOverdue(
  dueAt: Date,
  clock: Clock
): boolean {
  return clock.now().getTime() > dueAt.getTime();
}
~~~

Test dùng clock cố định:

~~~ts
const fixedClock: Clock = {
  now: () => new Date("2026-01-15T10:00:00.000Z"),
};

expect(isInvoiceOverdue(
  new Date("2026-01-15T09:00:00.000Z"),
  fixedClock
)).toBe(true);
~~~

Nếu chỉ cần kiểm tra code legacy, fake timers của framework có thể kiểm soát system time. Luôn khôi phục real timers và không để fake clock dùng chung giữa test.concurrent.

### Randomness

Với logic cần random:
- Inject random source hoặc seedable generator.
- Ghi seed khi property test thất bại.
- Không dựa vào random toàn cục trong test cần kết quả chính xác.
- Test phân phối thống kê riêng nếu behavior thật sự là xác suất.

Một test kiểm tra ID ngẫu nhiên chỉ cần kiểm tra format/uniqueness theo contract, không nên phụ thuộc một giá trị random cố định nếu không inject generator.

### Timezone

- Dùng timestamp có timezone rõ trong fixture.
- Không giả định máy CI có cùng timezone với máy developer.
- Test chuyển ngày/giờ mùa hè nếu hệ thống hỗ trợ timezone có DST.
- Tách logic lịch nghiệp vụ khỏi timezone mặc định của process.

## 10. Cô lập environment variables và module cache

Environment variables thường là process-wide mutable state. Test thay process.env có thể ảnh hưởng test khác nếu chạy song song.

~~~ts
const originalRegion = process.env.APP_REGION;

afterEach(() => {
  if (originalRegion === undefined) {
    delete process.env.APP_REGION;
  } else {
    process.env.APP_REGION = originalRegion;
  }
});
~~~

Đây là cách khôi phục một biến trong ví dụ đơn giản. Nếu nhiều test cùng sửa APP_REGION, việc lưu/restore riêng vẫn có thể race. Tốt hơn là đọc environment tại composition root và truyền config vào service:

~~~ts
type AppConfig = Readonly<{
  region: string;
}>;

function createInvoiceService(config: AppConfig): InvoiceService {
  return buildInvoiceService(config);
}
~~~

buildInvoiceService đại diện cho hàm wiring tại composition root; nó được định nghĩa trong bootstrap của ứng dụng và nhận config rõ ràng, không đọc một service singleton ẩn.

Module cache cũng có thể giữ singleton giữa test. Nếu framework hỗ trợ reset module registry, chỉ dùng khi cần kiểm tra module initialization; đừng dùng reset module như cách thường xuyên thay thế dependency injection. Việc import lại module có thể tạo hai instance singleton khác nhau, khiến test khó hiểu hơn.

## 11. Cô lập database và dữ liệu persistent

Test database là một nguồn shared state thường gặp. Nếu nhiều test ghi cùng bảng hoặc cùng ID, chúng có thể xóa hoặc đọc dữ liệu của nhau.

| Chiến lược | Cách hoạt động | Lưu ý |
| --- | --- | --- |
| Transaction rollback | Mỗi test chạy trong transaction và rollback cuối test. | Chỉ hiệu quả nếu code được test dùng cùng transaction/connection. |
| Schema/database riêng | Mỗi worker hoặc test suite có schema/database riêng. | Cần tạo và dọn tài nguyên, chi phí cao hơn. |
| Namespace/test tenant | Gắn test run ID hoặc tenant ID vào dữ liệu. | Query và cleanup phải luôn giới hạn đúng namespace. |
| Unique test IDs | Mỗi test tạo ID duy nhất. | Không thay thế cleanup nếu dữ liệu tích tụ. |
| Truncate/reset fixture | Xóa bảng hoặc nạp seed trước test. | Chỉ an toàn khi test không chạy song song trên cùng DB/schema. |

### Transaction rollback có giới hạn

Nếu application mở connection riêng, transaction do test harness tạo có thể không bao trùm thao tác đó. Test có thể commit thật dù outer transaction rollback. Cần xác minh transaction propagation trong test infrastructure.

### Namespace dữ liệu

Ví dụ:
- testRunId = ci-build-4821.
- tenantId = testRunId + "-tenant-a".
- invoiceId = testRunId + "-invoice-001".

Mọi query của test phải dùng đúng namespace. Cleanup chỉ xóa dữ liệu của test run, không xóa theo pattern rộng có thể đụng dữ liệu người khác.

## 12. Cô lập file, queue, cache và external service

### File system

- Tạo temporary directory riêng cho từng test.
- Không ghi vào cùng một file cố định.
- Dọn directory trong finally/afterEach.
- Không dùng thư mục repository làm nơi chứa output test tạm nếu có thể tránh.

### Queue và event bus

- Dùng queue/topic riêng theo test run hoặc test suite.
- Kiểm tra message correlation ID để xác định message thuộc test nào.
- Dọn subscription và consumer.
- Không để test một publish event mà test khác tình cờ consume.

### Cache

- Tạo cache instance riêng hoặc prefix key theo test.
- Kiểm tra invalidation và expiration bằng clock có kiểm soát.
- Không dùng cache global đã warm từ test trước làm precondition ngầm.

### External service

- Unit/integration test thường dùng fake hoặc sandbox theo contract.
- Không gọi production provider từ test.
- Dùng idempotency key riêng và dữ liệu test hợp lệ.
- Cleanup resource tạo trên sandbox nếu provider hỗ trợ.
- Ghi rõ test nào thực sự cần network để không khiến cả suite phụ thuộc internet.

## 13. Mock và spy cũng là shared state

Mock có thể giữ lịch sử call, implementation thay thế hoặc fake timer. Nếu không reset, test sau có thể nhìn thấy call của test trước.

Phân biệt:
- clearAllMocks: xóa lịch sử call nhưng giữ implementation mock.
- resetAllMocks: xóa call và reset implementation về trạng thái mặc định của framework.
- restoreAllMocks: khôi phục implementation gốc của spy/việc mock method nếu framework hỗ trợ.

Tên và semantics chính xác tùy test framework; kiểm tra tài liệu phiên bản dự án đang dùng. Đừng gọi tất cả các hàm này theo thói quen mà không biết test cần giữ mock implementation nào.

### Tạo mock mới theo test

~~~ts
function createMailSenderFake() {
  const sent: InvoiceEmail[] = [];

  return {
    sent,
    sender: {
      async send(message: InvoiceEmail) {
        sent.push(message);
      },
    } satisfies MailSender,
  };
}
~~~

Mỗi test gọi createMailSenderFake sẽ có mảng sent mới. Không cần chia sẻ một spy toàn cục giữa mọi test trong file.

## 14. Test song song và race condition

Một test có thể xanh khi chạy tuần tự nhưng thất bại khi chạy song song nếu hai test:
- Cùng sửa biến global.
- Dùng cùng database row hoặc file path.
- Cùng chiếm port.
- Dùng chung fake clock.
- Cùng thay process.env.
- Cùng đọc/ghi một queue hoặc cache key.
- Chạy cleanup trong lúc test khác vẫn sử dụng resource.

### Ví dụ race condition với biến global

~~~ts
let activeTenant = "tenant-a";

async function createInvoiceForActiveTenant(
  invoiceId: string
): Promise<string> {
  await Promise.resolve();
  return activeTenant + ":" + invoiceId;
}
~~~

Hai request có thể xen kẽ:
1. Request A đặt tenant A.
2. Request B đặt tenant B.
3. Request A tiếp tục và tạo invoice với tenant B.

Một cách minh họa lịch xen kẽ bằng Promise:

~~~ts
async function handleRequest(
  tenantId: string,
  invoiceId: string
): Promise<string> {
  activeTenant = tenantId;
  return createInvoiceForActiveTenant(invoiceId);
}

const results = await Promise.all([
  handleRequest("tenant-a", "INV-A"),
  handleRequest("tenant-b", "INV-B"),
]);
~~~

Vì cả hai lời gọi đều tạm dừng tại await trong createInvoiceForActiveTenant, cả hai có thể đọc tenant-b khi tiếp tục. Đây là race trên shared mutable state, không phải chỉ là một test chạy sai thứ tự.

Đây không chỉ là vấn đề test; đây là lỗi correctness trong ứng dụng đồng thời.

Sửa bằng cách truyền tenant trong từng lời gọi:

~~~ts
async function createInvoice(
  tenantId: string,
  invoiceId: string
): Promise<string> {
  await Promise.resolve();
  return tenantId + ":" + invoiceId;
}
~~~

Mỗi request mang context riêng nên không ghi đè lẫn nhau.

### Async context có thể là ngoại lệ có kiểm soát

Một số nền tảng có AsyncLocalStorage hoặc request-scoped context để truyền correlation ID mà không thêm tham số ở mọi hàm. Đây vẫn là ambient state có scope theo async execution. Chỉ dùng khi framework và runtime bảo đảm propagation; không thay thế contract rõ ở domain logic. Test phải xác nhận hai async flow song song không đọc nhầm context.

## 15. Kiểm chứng test độc lập bằng nhiều cách

Không chỉ chạy suite một lần theo thứ tự mặc định. Dùng nhiều cách để tìm shared state:

1. Chạy từng test riêng để biết test nào tự nó fail.
2. Chạy cả suite theo thứ tự mặc định.
3. Chạy test với thứ tự ngẫu nhiên nếu framework hỗ trợ.
4. Lặp suite nhiều lần để tìm state tích tụ.
5. Chạy các test được đánh dấu concurrent.
6. Chạy test trong môi trường CI sạch.
7. Chạy song song nhiều worker nếu suite được thiết kế cho điều đó.
8. So sánh kết quả khi chạy một file test riêng với cả suite.

Ví dụ với Vitest, các option cụ thể tùy phiên bản:

~~~bash
# Chạy toàn bộ suite.
npx vitest run

# Xáo trộn thứ tự và lặp test để tìm phụ thuộc trạng thái.
npx vitest run --sequence.shuffle --repeat-each=5

# Chạy một file riêng để điều tra failure.
npx vitest run path/to/invoice.test.ts
~~~

Nếu phiên bản runner không hỗ trợ option trên, dùng cơ chế tương đương. Không thêm các option không tồn tại vào script CI chỉ vì ví dụ minh họa.

### Đọc failure đúng cách

Nếu test chỉ fail khi chạy cùng suite:
- Xác định test nào chạy trước và mutate state.
- Kiểm tra setup/teardown và module-level variables.
- Kiểm tra cache, mock, timer, environment và test database.
- Kiểm tra cleanup có hoàn tất trước test kế tiếp không.
- Kiểm tra race condition nếu chạy song song.

Đừng chỉ thêm retry cho test flaky. Retry có thể che dấu hiệu shared state và khiến lỗi khó tái hiện hơn.

## 16. Một test suite cô lập bằng fixture factory

Ví dụ rút gọn sau cho thấy mỗi test có repository, sender và clock riêng:

~~~ts
import { describe, expect, it } from "vitest";

describe("InvoiceService", () => {
  it("lưu và gửi invoice A", async () => {
    const context = createTestContext();
    const service = createInvoiceServiceForTest(context);

    await service.issue({
      invoiceId: "INV-A",
      subtotalVnd: 100_000,
    });

    expect(context.invoices.has("INV-A")).toBe(true);
    expect(context.sentEmails).toEqual([
      { invoiceId: "INV-A" },
    ]);
  });

  it("lưu và gửi invoice B mà không thấy state của test A", async () => {
    const context = createTestContext();
    const service = createInvoiceServiceForTest(context);

    expect(context.invoices.size).toBe(0);
    expect(context.sentEmails).toHaveLength(0);

    await service.issue({
      invoiceId: "INV-B",
      subtotalVnd: 200_000,
    });

    expect([...context.invoices.keys()]).toEqual(["INV-B"]);
    expect(context.sentEmails).toEqual([
      { invoiceId: "INV-B" },
    ]);
  });
});
~~~

Test thứ hai khẳng định fixture bắt đầu rỗng. Nó không cần biết test A đã chạy hay chưa. Nếu framework chạy hai test đồng thời, hai context vẫn độc lập vì không dùng mutable object chung.

## 17. Khi nào reset global state vẫn cần thiết?

Có code legacy khó thay ngay. Trong thời gian chuyển đổi, reset có thể là biện pháp tạm thời nếu:
- State global có API reset rõ.
- Test không chạy song song trên cùng state.
- Setup khôi phục đúng giá trị ban đầu, kể cả khi test fail.
- Có ticket hoặc bước refactor để loại hidden dependency nếu nó gây rủi ro thật.

Ví dụ:

~~~ts
const originalTenant = getActiveTenant();

afterEach(() => {
  setActiveTenant(originalTenant);
});
~~~

Cách này vẫn có race nếu test cùng sửa active tenant. Nó cũng phụ thuộc test gọi đúng teardown. Khi có thể, hãy tạo service instance riêng hoặc truyền tenant trong input.

### Không reset mọi thứ một cách mù quáng

- Không xóa toàn bộ database dùng chung.
- Không xóa cache của process khác.
- Không khôi phục environment bằng một snapshot cũ nếu test khác đang thay đổi biến đó.
- Không restore fake timers trong khi test concurrent khác vẫn cần chúng.
- Không reset singleton mà ứng dụng đang giữ reference đến object cũ.

Reset chỉ an toàn khi phạm vi sở hữu và thời điểm sử dụng đã được xác định.

## 18. Quy trình giảm global state từng bước

1. **Tìm nguồn state:** module variables, static fields, singleton, global cache, environment và shared fixtures.
2. **Xác định owner:** ai tạo, ai mutate, ai đọc, lifecycle bắt đầu/kết thúc ở đâu?
3. **Tìm hidden dependency:** function nào đọc state mà chữ ký không thể hiện?
4. **Xác định scope đúng:** process, application, tenant, request, job hay test?
5. **Phân loại immutable/mutable:** dữ liệu nào thật sự cần thay đổi?
6. **Đưa context vào input:** tenant, actor, locale, clock hoặc configuration cần thiết.
7. **Inject dependency có side effect:** repository, sender, cache, clock, random source.
8. **Tạo fixture factory:** mỗi test có state mới hoặc namespace riêng.
9. **Cô lập persistent resources:** DB, file, queue, cache và sandbox.
10. **Bảo đảm cleanup:** dùng finally/afterEach và cleanup đúng namespace.
11. **Chạy test theo thứ tự khác và lặp lại:** phát hiện phụ thuộc ngầm.
12. **Thử concurrency:** chỉ đánh dấu concurrent khi tài nguyên đã được cô lập.
13. **Đo lại độ ổn định:** flaky rate, thời gian debug, thời gian suite và lỗi cross-test.
14. **Xóa reset tạm:** khi dependency đã được chuyển khỏi global state.

Không cần refactor toàn bộ repository cùng lúc. Bắt đầu từ một global state có rủi ro cao, ví dụ currentTenant hoặc currentUser, rồi chuyển dần theo call graph.

## 19. Các sai lầm thường gặp

**Chỉ thêm beforeEach để reset global.** Test có thể xanh nhưng production vẫn có race condition. Xác định xem global state có nên tồn tại không.

**Dùng một fixture object chung cho toàn file.** Một test mutate object sẽ làm test khác phụ thuộc thứ tự. Tạo fixture mới qua factory.

**Dùng random ID nhưng không cleanup.** Dữ liệu test vẫn tích tụ và có thể gây chậm hoặc collision. Namespace và cleanup phải đi cùng nhau.

**Chạy test tuần tự để tránh race.** Đây có thể là workaround tạm thời; nó không chứng minh code hoặc test an toàn đồng thời.

**Dùng process isolation cho mọi test.** Process riêng tốn tài nguyên và vẫn không cô lập database/queue external dùng chung nếu namespace trùng.

**Dùng in-memory DB thay production DB mà không xét semantics.** Test có thể bỏ sót transaction, constraint hoặc locking khác biệt.

**Mock quá nhiều dependency.** Test có thể chỉ kiểm tra các mock tương tác với nhau, không xác nhận contract thật. Dùng unit test cho logic thuần và integration test cho boundary.

**Dùng một GlobalContext khổng lồ.** Hidden dependency chỉ chuyển từ biến toàn cục sang object truyền khắp nơi. Chia context theo use case/capability và chỉ đưa dữ liệu cần thiết.

**Quên restore clock, environment và spies.** Một test thay đổi process-wide state có thể ảnh hưởng test khác dù fixture nghiệp vụ riêng.

**Retry test flaky cho đến khi xanh.** Retry che dấu trạng thái rò hoặc race; phải tìm nguyên nhân gốc.

## 20. Bài tập: điều tra test phụ thuộc thứ tự

Một module notification có code:

~~~ts
const sentMessages: string[] = [];
let currentLocale = "vi";

function sendWelcomeMessage(userId: string): string {
  const message = currentLocale === "vi"
    ? "Chào mừng " + userId
    : "Welcome " + userId;

  sentMessages.push(message);
  return message;
}
~~~

Test hiện tại:

~~~ts
it("gửi lời chào tiếng Việt", () => {
  currentLocale = "vi";
  expect(sendWelcomeMessage("USER-A")).toBe("Chào mừng USER-A");
});

it("gửi lời chào tiếng Anh", () => {
  currentLocale = "en";
  expect(sendWelcomeMessage("USER-B")).toBe("Welcome USER-B");
});

it("đã gửi hai message", () => {
  expect(sentMessages).toHaveLength(2);
});
~~~

### Câu hỏi

1. Test nào phụ thuộc vào thứ tự chạy?
2. Nếu test chạy lặp hai lần, assertion số message còn đúng không?
3. Nếu hai test locale chạy song song, điều gì có thể xảy ra?
4. Vì sao sentMessages là shared mutable state?
5. Nên truyền locale qua tham số hay qua dependency?
6. Danh sách message nên thuộc service, test context hay một fake sender?
7. Nếu đây là production service gửi message, ai sở hữu retry và delivery status?

### Gợi ý refactor

~~~ts
type Locale = "vi" | "en";

function buildWelcomeMessage(
  userId: string,
  locale: Locale
): string {
  return locale === "vi"
    ? "Chào mừng " + userId
    : "Welcome " + userId;
}

function createMessageRecorder() {
  const sent: string[] = [];

  return {
    sent,
    async send(message: string) {
      sent.push(message);
    },
  };
}
~~~

Test mỗi trường hợp dùng recorder mới:

~~~ts
it("tạo message tiếng Việt mà không chia sẻ state", async () => {
  const recorder = createMessageRecorder();
  const message = buildWelcomeMessage("USER-A", "vi");

  await recorder.send(message);

  expect(recorder.sent).toEqual(["Chào mừng USER-A"]);
});

it("tạo message tiếng Anh với recorder riêng", async () => {
  const recorder = createMessageRecorder();
  const message = buildWelcomeMessage("USER-B", "en");

  await recorder.send(message);

  expect(recorder.sent).toEqual(["Welcome USER-B"]);
});
~~~

Trong ứng dụng thật, sender adapter thực hiện network I/O và service nhận locale từ request/user preference đã xác thực. Recorder chỉ là fake cho test.

## 21. Checklist: test có thật sự độc lập không?

1. **Test có khai báo đầy đủ input/context không?** Có đọc current user/tenant/locale từ global?
2. **Mutable fixture có được tạo mới cho mỗi test không?** Có Map, array, repository hoặc cache dùng chung?
3. **Test có thể chạy riêng không?** Một test fail khi chạy suite nhưng pass riêng là tín hiệu điều tra.
4. **Thứ tự test có ảnh hưởng kết quả không?** Đã thử shuffle hoặc chạy theo thứ tự khác?
5. **Chạy lặp có tích tụ state không?** Có duplicate message, row hoặc cache entry?
6. **Test concurrent có dùng resource chung không?** Có cùng file, port, DB row, queue hoặc environment variable?
7. **Clock/random có kiểm soát được không?** Có timezone mặc định hoặc seed không xác định?
8. **Mock/spy/timer có được restore không?** Có giữ implementation hoặc call history ngoài ý muốn?
9. **Database có namespace hoặc transaction đúng không?** Có đảm bảo code dùng cùng connection nếu rollback?
10. **File/queue/cache có cleanup đúng scope không?** Cleanup có thể xóa resource của test khác?
11. **Global state có owner và lifecycle rõ không?** Có thể thay bằng dependency injection hoặc immutable config?
12. **Request context có bị chia sẻ giữa async flow không?** Có race khi hai tenant/request chạy cùng lúc?
13. **Test có kiểm tra behavior thay vì chi tiết implementation không?** Mock có đang kiểm tra một graph nội bộ?
14. **Process isolation có thực sự cần thiết không?** External resource có vẫn được namespace riêng?
15. **Có test bảo vệ regression cross-tenant/cross-request không?** Dữ liệu của scope này có thể xuất hiện ở scope khác?
16. **Cleanup có chạy cả khi assertion hoặc operation fail không?** Có dùng finally/afterEach đúng?
17. **Có đo độ ổn định sau refactor không?** Flaky rate, order-dependent failures và thời gian debug có giảm?
18. **Đã xóa workaround reset không còn cần thiết chưa?** Hidden dependency có được loại bỏ thật?

**Kết luận:** Mutable global state làm dependency bị ẩn, khiến request và test có thể ảnh hưởng lẫn nhau. Hãy giữ constant thực sự bất biến, đưa tenant/request context và dependency có side effect vào boundary rõ ràng, tạo fixture mới hoặc namespace riêng cho từng test, và cleanup theo đúng owner. Kiểm chứng bằng chạy test riêng, đảo thứ tự, lặp lại và chạy song song; đồng thời cô lập database, file, queue, cache, clock, random và environment. **Một test đáng tin cậy phải tự thiết lập điều kiện của nó và cho cùng kết quả mà không cần biết test nào đã chạy trước.**
