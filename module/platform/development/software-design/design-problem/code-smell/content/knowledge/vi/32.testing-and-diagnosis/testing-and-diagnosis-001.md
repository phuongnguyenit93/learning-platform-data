# Nhận diện mã khó kiểm thử do phụ thuộc ngầm và trạng thái dùng chung

Một bài test gọi **InvoiceService.issue("ORD-1")** và đôi khi nhận số hóa đơn khác nhau dù dữ liệu đầu vào không đổi. Bài test chạy riêng thì xanh, chạy cả suite thì thất bại; chạy lại theo thứ tự khác thì kết quả lại đổi. Khi điều tra, service đang tự đọc tenant hiện tại từ context toàn cục, lấy giờ từ đồng hồ hệ thống, tạo mã bằng bộ sinh ngẫu nhiên, truy cập repository singleton và ghi vào một map dùng chung.

Những thứ đó là **phụ thuộc ngầm (hidden dependencies)**: chúng ảnh hưởng kết quả nhưng không xuất hiện rõ trong tham số hoặc hợp đồng của thành phần. Khi dữ liệu có thể bị nhiều lời gọi cùng đọc/ghi, ta còn có **trạng thái dùng chung (shared state)**. Các phụ thuộc này khiến test khó tái lập, khó cô lập và khó hiểu vì sao một lần chạy khác lần trước.

Refactoring không chỉ nhằm làm test dễ viết hơn. Mục tiêu là **làm rõ dữ liệu và collaborator mà hành vi cần**, giới hạn nơi sở hữu state, và cho phép kiểm tra quy tắc quan trọng bằng đầu vào xác định. Ta có thể dùng dependency injection, tham số context tường minh, adapter ở biên và **functional core / imperative shell**. Nhưng không nên mock mọi thứ hoặc chuyển mọi hằng số thành interface; chỉ đưa ra ranh giới cho những phụ thuộc có ảnh hưởng thật đến hành vi.

Bài thuộc chương **Kiểm thử và chẩn đoán** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện các code smell như **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn kỹ thuật refactoring phù hợp. Trọng tâm bài này là chẩn đoán mã khó kiểm thử do phụ thuộc ngầm và state dùng chung, sau đó thay đổi có kiểm soát mà vẫn giữ hợp đồng cần thiết.

## 1. Phụ thuộc ngầm là gì?

Một hàm có phụ thuộc khi nó cần một giá trị hoặc khả năng bên ngoài để thực hiện công việc. Phụ thuộc không xấu tự thân; vấn đề là **người đọc không nhìn thấy nó ở ranh giới của hàm hoặc object**, và không có cách rõ ràng để kiểm soát nó trong test.

Ví dụ:

~~~ts
function createInvoice(orderId: string) {
  const tenantId = TenantContext.currentTenantId();
  const order = GlobalOrderRepository.find(orderId);
  const issuedAt = new Date();
  const taxRate = GlobalTaxRates[tenantId];
  // ...
}
~~~

Chữ ký chỉ cho thấy hàm nhận **orderId**, nhưng hành vi còn phụ thuộc tenant context, repository, đồng hồ và cấu hình thuế. Hai lần gọi cùng orderId có thể khác kết quả vì context hoặc thời gian đã thay đổi.

### Những nguồn phụ thuộc ngầm thường gặp

| Nguồn | Ví dụ | Vì sao khó kiểm thử? |
| --- | --- | --- |
| **Đồng hồ hệ thống** | Date.now(), new Date() | Không kiểm soát được thời điểm và múi giờ |
| **Ngẫu nhiên** | Math.random(), UUID mặc định | Khó tái lập kết quả nếu không seed hoặc thay thế |
| **Biến môi trường** | process.env, config global | Test phụ thuộc máy chạy và thứ tự thay env |
| **Singleton/service locator** | Container.resolve(...), GlobalRepository | Dependency không hiện trên constructor |
| **Static mutable field** | Cache.currentTenant, Sequence.next | State sống lâu hơn một test hoặc request |
| **Module-level state** | let activeUser, const cache = new Map() | Nhiều import dùng chung một instance |
| **Ambient context** | Thread-local, AsyncLocalStorage, request context | Hành vi phụ thuộc ai đã thiết lập context trước |
| **I/O trực tiếp** | HTTP, filesystem, database trong hàm nghiệp vụ | Test cần môi trường ngoài hoặc mock sâu |
| **Locale/timezone mặc định** | toLocaleString() không truyền locale | Kết quả khác theo máy và cấu hình |
| **Process state** | Current working directory, global registry | Test có thể làm thay đổi môi trường của test khác |

Một hằng số bất biến hoặc hàm thuần dùng chung không phải vấn đề chỉ vì nó nằm ở phạm vi module. Hãy tập trung vào phụ thuộc **có thể thay đổi, có tác dụng phụ hoặc phụ thuộc môi trường thực thi**.

## 2. Trạng thái dùng chung là gì?

**Shared state** là dữ liệu có thể được nhiều lời gọi, object hoặc test truy cập. Nếu ít nhất một bên có thể thay đổi dữ liệu đó, các bên còn lại có thể bị ảnh hưởng bởi thời điểm và thứ tự thao tác.

~~~text
                 Shared mutable state
                 currentTenant / cache
                         |
             +-----------+-----------+
             |           |           |
             v           v           v
          Request A   Request B    Test C
             |           |           |
          writes       reads       resets
~~~

Ví dụ:

~~~ts
const invoiceSequenceByTenant = new Map<string, number>();

function nextInvoiceSequence(tenantId: string): number {
  const next = (invoiceSequenceByTenant.get(tenantId) ?? 0) + 1;
  invoiceSequenceByTenant.set(tenantId, next);
  return next;
}
~~~

Hai test dùng cùng tenant có thể nhận số thứ tự khác nhau tùy test nào chạy trước. Trong một process, hai request cũng chia sẻ map; khi chạy nhiều process, mỗi process lại có một map riêng nên sequence có thể trùng. Reset map trong test chỉ che một phần vấn đề, không biến nó thành bộ cấp số an toàn trong production.

### 2.1. Shared state không đồng nghĩa với mọi object được chia sẻ

- **Immutable shared data:** bảng mã cố định được đóng băng và chỉ đọc thường an toàn.
- **Per-call local state:** biến cục bộ được tạo mới mỗi lần gọi, không bị chia sẻ giữa các lần chạy.
- **Per-instance mutable state:** chỉ một instance sở hữu state; vẫn cần xem instance có được dùng đồng thời không.
- **Process-wide mutable state:** static field, singleton hoặc module variable có thể ảnh hưởng nhiều request.
- **Distributed shared state:** database, cache hoặc message broker được nhiều process truy cập; cần concurrency/consistency contract.

Không nên loại bỏ cache hoặc state chỉ vì nó được chia sẻ. Cần xác định owner, quy tắc đồng bộ, lifetime, quyền đọc/ghi và cách test.

## 3. Vì sao những phụ thuộc này làm test khó?

Một test tốt cần kiểm soát các điều kiện ảnh hưởng kết quả và có thể lặp lại. Phụ thuộc ngầm làm test phải biết thêm môi trường bên ngoài.

| Vấn đề | Biểu hiện trong test | Hậu quả |
| --- | --- | --- |
| **Nondeterminism** | Đồng hồ hoặc random tạo kết quả khác mỗi lần | Test chập chờn, khó tái hiện bug |
| **Order dependence** | Test A phải chạy trước test B | Chạy riêng hoặc chạy song song bị lỗi |
| **Leakage** | Một test để lại global state cho test kế tiếp | Kết quả suite phụ thuộc lịch sử chạy |
| **Slow feedback** | Unit test phải gọi DB/network | Test lâu và khó chạy thường xuyên |
| **Difficult setup** | Phải cấu hình env, tenant, singleton và file | Test cần nhiều kiến thức ngoài behavior |
| **Hidden failure paths** | Mock sâu che mất timeout hoặc exception thực | Test xanh nhưng integration vẫn hỏng |
| **Parallel interference** | Hai test cùng ghi cache hoặc env | Race condition và lỗi khó lặp |
| **Unclear ownership** | Không biết ai được reset hoặc thay state | Fix test có thể làm hỏng request khác |

**Code khó kiểm thử thường là tín hiệu của coupling hoặc trách nhiệm không rõ**, nhưng không phải mọi hàm cần database đều phải biến thành một kiến trúc nhiều interface. Một integration test có thể dùng database thật trong môi trường cô lập; điều quan trọng là biết test nào đang kiểm tra logic thuần và test nào đang kiểm tra tích hợp.

## 4. Ví dụ trước refactoring: InvoiceService dựa vào môi trường toàn cục

Giả sử một ứng dụng phát hành hóa đơn với các quy tắc sau:

1. Mỗi hóa đơn thuộc một **tenant** và một order trong tenant đó.
2. Tiền đầu vào là VND nguyên không âm; thuế được biểu diễn bằng basis points (1% = 100 bps).
3. Thuế được làm tròn lên đến VND nguyên.
4. Hóa đơn lưu số tiền trước thuế, tiền thuế, tổng tiền, mã hóa đơn và thời điểm phát hành.
5. Một sự kiện **INVOICE_ISSUED** phải được ghi vào outbox cùng giao dịch với hóa đơn để consumer có thể xử lý sau.
6. Caller hiện tại gọi **issue(orderId)**; tenant được lấy từ request context.

Đoạn code sau mô tả vấn đề. Các global service là **giả định của ví dụ**, không phải API của một framework cụ thể:

~~~ts
const sequenceByTenant = new Map<string, number>();

export class InvoiceService {
  async issue(orderId: string) {
    const tenantId = TenantContext.currentTenantId();
    const order = await GlobalOrderRepository.find(orderId);

    if (order === null) {
      throw new Error("ORDER_NOT_FOUND");
    }
    if (order.tenantId !== tenantId) {
      throw new Error("ORDER_NOT_ACCESSIBLE");
    }

    const issuedAt = new Date();
    const taxRateBps = GlobalTaxRates[tenantId];
    const sequence = (sequenceByTenant.get(tenantId) ?? 0) + 1;
    sequenceByTenant.set(tenantId, sequence);

    const randomPart = Math.floor(Math.random() * 1_000_000);
    const invoiceNumber =
      "INV-" + tenantId + "-" + Date.now() + "-" + randomPart;

    const taxVnd = Math.ceil(order.subtotalVnd * taxRateBps / 10_000);
    const invoice = {
      invoiceNumber,
      orderId,
      tenantId,
      issuedAt: issuedAt.toISOString(),
      subtotalVnd: order.subtotalVnd,
      taxVnd,
      totalVnd: order.subtotalVnd + taxVnd,
      sequence,
    };

    await GlobalInvoiceRepository.saveAndEnqueue(invoice, {
      type: "INVOICE_ISSUED",
      invoiceNumber,
      tenantId,
      occurredAt: invoice.issuedAt,
    });

    return invoice;
  }
}
~~~

### 4.1. Dependency inventory

| Dependency | Đang được truy cập ở đâu? | Có thể kiểm soát từ chữ ký không? |
| --- | --- | --- |
| Tenant context | TenantContext.currentTenantId() | Không |
| Order repository | GlobalOrderRepository.find() | Không |
| Tax config | GlobalTaxRates[tenantId] | Không |
| Clock | new Date(), Date.now() | Không |
| Random source | Math.random() | Không |
| Sequence map | sequenceByTenant | Không |
| Invoice/outbox writer | GlobalInvoiceRepository.saveAndEnqueue() | Không |

Người đọc method chỉ thấy **orderId**, nhưng behavior phụ thuộc ít nhất bảy nguồn. Một test muốn kiểm tra công thức thuế phải mock hoặc thay thế nhiều singleton, hoặc chạy cả môi trường tích hợp.

### 4.2. Lỗi shared state và race

Map sequence là state dùng chung trong process. Nếu hai request cùng tenant chạy gần nhau, phép đọc rồi ghi không phải một thao tác cấp số duy nhất được bảo vệ xuyên process. Trong môi trường nhiều instance, mỗi instance có map riêng. Restart còn làm sequence quay về trạng thái ban đầu.

Random cộng timestamp cũng không tạo ra đảm bảo uniqueness. Hai request có thể va chạm; nếu số hóa đơn cần duy nhất theo tenant, owner dữ liệu phải cấp số bằng cơ chế atomic/unique phù hợp, thường tại persistence boundary.

### 4.3. Vì sao test có thể chập chờn?

- Kết quả issuedAt thay đổi theo thời điểm chạy.
- invoiceNumber thay đổi theo đồng hồ và random.
- Tenant hiện tại phụ thuộc context được thiết lập bên ngoài.
- Sequence của test trước ảnh hưởng test sau.
- Test song song có thể cùng sửa map hoặc global config.
- Invoice/outbox writer có thể ghi dữ liệu thật nếu test quên thay singleton.

Việc thêm clearAllMocks không reset một module-level Map hoặc state nằm trong service locator nếu test không sở hữu chúng.

## 5. Chẩn đoán trước khi sửa: phân biệt nguồn phụ thuộc và state

Hãy lập bảng theo **ai tạo, ai sở hữu, ai đọc, ai ghi và sống bao lâu**:

| Giá trị | Nguồn | Lifetime | Có mutable không? | Rủi ro |
| --- | --- | --- | --- | --- |
| Tenant ID | Ambient request context | Theo request | Context có thể thay đổi | Sai tenant hoặc thiếu context trong job |
| Order snapshot | Repository singleton | Theo lời gọi/query | Dữ liệu persistence thay đổi | Test phụ thuộc DB |
| Tax rate | Global config | Theo process/version | Có thể reload | Test phụ thuộc env/config |
| Current time | System clock | Mỗi lần đọc | Thời gian luôn tiến | Boundary test khó tái lập |
| Invoice number | Clock + random + map | Process/request | Có state | Collision, race, test order |
| Invoice storage | Global repository | Dài hạn | Có | Integration khó cô lập |
| Event bus | Global publisher | Dài hạn | Có side effect | Test có thể phát event thật |

### 5.1. Câu hỏi chẩn đoán

1. Nếu truyền cùng input hai lần trong cùng điều kiện, output có giống nhau không?
2. Những gì cần biết để chạy method có thể thấy trong constructor hoặc tham số không?
3. Có thể test quy tắc chính mà không mở network, DB hoặc filesystem không?
4. Một test có thể làm thay đổi kết quả của test khác không?
5. Hai request đồng thời có thể ghi đè hoặc đọc state của nhau không?
6. Có cách thay clock, random và config bằng giá trị cố định không?
7. Có module nào truy cập trực tiếp singleton thay vì nhận một contract?
8. Ai chịu trách nhiệm uniqueness, transaction và event delivery?

Không cần xóa mọi phụ thuộc. Hãy xác định phụ thuộc nào **cần thay thế trong test**, phụ thuộc nào cần **hợp đồng vận hành**, và phụ thuộc nào có thể là **giá trị bất biến**.

## 6. Sau refactoring: đưa phụ thuộc vào ranh giới tường minh

Ta giữ public method **issue(orderId)** cho caller cũ. Adapter ở biên nhận tenant từ request context rồi gọi use case nội bộ với một command đầy đủ. Use case nhận các collaborator qua constructor.

### 6.1. Định nghĩa contract của các phụ thuộc

~~~ts
export type OrderSnapshot = Readonly<{
  id: string;
  tenantId: string;
  subtotalVnd: number;
}>;

export type IssueInvoiceCommand = Readonly<{
  orderId: string;
  tenantId: string;
}>;

export type Invoice = Readonly<{
  invoiceNumber: string;
  orderId: string;
  tenantId: string;
  issuedAt: string;
  subtotalVnd: number;
  taxVnd: number;
  totalVnd: number;
}>;

export type InvoiceIssuedEvent = Readonly<{
  type: "INVOICE_ISSUED";
  invoiceNumber: string;
  tenantId: string;
  occurredAt: string;
}>;

export interface OrderReader {
  findForTenant(
    orderId: string,
    tenantId: string
  ): Promise<OrderSnapshot | null>;
}

export interface Clock {
  nowEpochMs(): number;
}

export interface TaxRateProvider {
  rateBpsFor(tenantId: string): number;
}

export interface InvoiceNumberGenerator {
  nextForTenant(tenantId: string): Promise<string>;
}

export interface InvoiceWriter {
  saveAndEnqueue(
    invoice: Invoice,
    event: InvoiceIssuedEvent
  ): Promise<void>;
}
~~~

Các contract cho biết use case cần:

- Một order thuộc tenant được yêu cầu.
- Một thời điểm xác định.
- Một tỷ lệ thuế cho tenant.
- Một số hóa đơn được cấp duy nhất theo quy tắc của owner.
- Một thao tác lưu hóa đơn và ghi outbox event theo contract.

Chúng không tiết lộ ORM, SQL, tên bảng, message broker hoặc cách triển khai clock.

### 6.2. Tách phép tính thuần khỏi I/O

**Functional core** là phần tính toán dựa trên dữ liệu đầu vào tường minh, không tự đọc môi trường hoặc ghi state. **Imperative shell** là phần lấy dữ liệu, gọi collaborator và thực hiện side effect. Ví dụ dùng BigInt để tính tiền, vì vậy TypeScript target và runtime cần hỗ trợ ES2020 trở lên.

~~~ts
type InvoiceCalculationInput = Readonly<{
  invoiceNumber: string;
  order: OrderSnapshot;
  issuedAtEpochMs: number;
  taxRateBps: number;
}>;

export function calculateInvoice(
  input: InvoiceCalculationInput
): Invoice {
  if (!Number.isSafeInteger(input.order.subtotalVnd) ||
      input.order.subtotalVnd < 0) {
    throw new RangeError("INVALID_SUBTOTAL");
  }
  if (!Number.isInteger(input.taxRateBps) ||
      input.taxRateBps < 0 ||
      input.taxRateBps > 10_000) {
    throw new RangeError("INVALID_TAX_RATE");
  }
  if (!Number.isFinite(input.issuedAtEpochMs)) {
    throw new RangeError("INVALID_ISSUED_AT");
  }

  const issuedAt = new Date(input.issuedAtEpochMs);
  if (Number.isNaN(issuedAt.getTime())) {
    throw new RangeError("INVALID_ISSUED_AT");
  }

  const subtotal = BigInt(input.order.subtotalVnd);
  const rate = BigInt(input.taxRateBps);
  const tax = (subtotal * rate + 9_999n) / 10_000n;
  const total = subtotal + tax;

  if (total > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new RangeError("INVOICE_TOTAL_OUT_OF_RANGE");
  }

  return {
    invoiceNumber: input.invoiceNumber,
    orderId: input.order.id,
    tenantId: input.order.tenantId,
    issuedAt: issuedAt.toISOString(),
    subtotalVnd: input.order.subtotalVnd,
    taxVnd: Number(tax),
    totalVnd: Number(total),
  };
}
~~~

Hàm này không đọc đồng hồ, repository hoặc config. Với cùng input hợp lệ, kết quả luôn giống nhau. Việc truyền **epoch milliseconds** dưới dạng number tránh đưa một đối tượng Date mutable từ caller vào core. Hàm vẫn kiểm tra input để bảo vệ invariant của chính phép tính.

### 6.3. Use case nhận các dependency qua constructor

~~~ts
export class IssueInvoiceUseCase {
  constructor(
    private readonly orders: OrderReader,
    private readonly clock: Clock,
    private readonly taxRates: TaxRateProvider,
    private readonly invoiceNumbers: InvoiceNumberGenerator,
    private readonly invoices: InvoiceWriter
  ) {}

  async execute(command: IssueInvoiceCommand): Promise<Invoice> {
    const order = await this.orders.findForTenant(
      command.orderId,
      command.tenantId
    );

    if (order === null) {
      throw new Error("ORDER_NOT_FOUND");
    }
    if (order.tenantId !== command.tenantId) {
      throw new Error("ORDER_NOT_ACCESSIBLE");
    }

    const issuedAtEpochMs = this.clock.nowEpochMs();
    const taxRateBps = this.taxRates.rateBpsFor(command.tenantId);
    const invoiceNumber =
      await this.invoiceNumbers.nextForTenant(command.tenantId);

    const invoice = calculateInvoice({
      invoiceNumber,
      order,
      issuedAtEpochMs,
      taxRateBps,
    });

    const event: InvoiceIssuedEvent = {
      type: "INVOICE_ISSUED",
      invoiceNumber,
      tenantId: command.tenantId,
      occurredAt: invoice.issuedAt,
    };

    await this.invoices.saveAndEnqueue(invoice, event);
    return invoice;
  }
}
~~~

**Điều đã rõ hơn:** mọi dependency cần thiết xuất hiện ở constructor; tenant đi qua command; thời gian, tỷ lệ, số hóa đơn và persistence đều có contract. Use case không còn biết về singleton.

**Điều được giữ:** use case vẫn kiểm tra order tồn tại và thuộc tenant; lỗi và dữ liệu hóa đơn được tạo theo contract. API ngoài chưa bị buộc thay đổi.

### 6.4. Giữ public facade cũ tại boundary

Nếu caller hiện tại đã gọi **issue(orderId)**, adapter có thể tiếp tục giữ chữ ký đó:

~~~ts
export interface TenantContext {
  currentTenantId(): string;
}

export class InvoiceService {
  constructor(
    private readonly tenantContext: TenantContext,
    private readonly useCase: IssueInvoiceUseCase
  ) {}

  issue(orderId: string): Promise<Invoice> {
    const tenantId = this.tenantContext.currentTenantId();
    return this.useCase.execute({ orderId, tenantId });
  }
}
~~~

Context vẫn tồn tại ở boundary vì request framework cần cung cấp tenant hiện tại. Khác biệt là **chỉ adapter biết cách lấy ambient context**; logic nghiệp vụ nhận tenant rõ ràng. Background job hoặc command line có thể gọi use case trực tiếp với tenant đã được xác thực, không cần giả lập request context.

## 7. Tạo fake dependencies để kiểm thử xác định

Test không cần khởi động DB hoặc dùng đồng hồ thật để kiểm tra phép tính và điều phối. Mỗi test tạo dependencies riêng, tránh state giữa các test:

~~~ts
import { describe, expect, it } from "vitest";

function createInvoiceHarness(
  order: OrderSnapshot | null = {
    id: "ORD-1",
    tenantId: "TENANT-A",
    subtotalVnd: 10_001,
  }
) {
  const saved: Invoice[] = [];
  const queued: InvoiceIssuedEvent[] = [];
  const orderCalls: Array<{ orderId: string; tenantId: string }> = [];

  const orders: OrderReader = {
    async findForTenant(orderId, tenantId) {
      orderCalls.push({ orderId, tenantId });
      if (order === null || order.tenantId !== tenantId ||
          order.id !== orderId) {
        return null;
      }
      return order;
    },
  };

  const clock: Clock = {
    nowEpochMs: () => Date.UTC(2026, 0, 1, 0, 0, 0),
  };

  const taxRates: TaxRateProvider = {
    rateBpsFor: tenantId => tenantId === "TENANT-A" ? 1_000 : 0,
  };

  const invoiceNumbers: InvoiceNumberGenerator = {
    nextForTenant: async tenantId => "INV-" + tenantId + "-TEST-001",
  };

  const invoices: InvoiceWriter = {
    async saveAndEnqueue(invoice, event) {
      saved.push(invoice);
      queued.push(event);
    },
  };

  const useCase = new IssueInvoiceUseCase(
    orders,
    clock,
    taxRates,
    invoiceNumbers,
    invoices
  );

  return { useCase, saved, queued, orderCalls };
}
~~~

Fake trên có các đặc tính hữu ích:

- Clock luôn trả cùng thời điểm.
- Tax rate được xác định từ tenant.
- Invoice number có thể dự đoán.
- Order reader ghi lại tham số đã nhận.
- Store ghi nhận invoice và event trong collection cục bộ của test.
- Mỗi lần gọi helper tạo state mới, không dùng một Map toàn cục.

Đây là **fake** vì nó có hành vi đơn giản và giữ dữ liệu trong bộ nhớ. Một **mock** thường tập trung kiểm tra tương tác/kỳ vọng; một **stub** chỉ trả kết quả cố định. Tên gọi không quan trọng bằng việc test có kiểm tra đúng behavior và contract hay không.

## 8. Test functional core và use case

### 8.1. Test phép tính thuần

~~~ts
import { describe, expect, it } from "vitest";

describe("calculateInvoice", () => {
  it("tính thuế, tổng tiền và thời điểm xác định", () => {
    const invoice = calculateInvoice({
      invoiceNumber: "INV-TEST-001",
      order: {
        id: "ORD-1",
        tenantId: "TENANT-A",
        subtotalVnd: 10_001,
      },
      issuedAtEpochMs: Date.UTC(2026, 0, 1),
      taxRateBps: 1_000,
    });

    expect(invoice).toEqual({
      invoiceNumber: "INV-TEST-001",
      orderId: "ORD-1",
      tenantId: "TENANT-A",
      issuedAt: "2026-01-01T00:00:00.000Z",
      subtotalVnd: 10_001,
      taxVnd: 1_001,
      totalVnd: 11_002,
    });
  });

  it("không đổi input và trả kết quả giống nhau cho cùng input", () => {
    const input: InvoiceCalculationInput = {
      invoiceNumber: "INV-TEST-002",
      order: {
        id: "ORD-2",
        tenantId: "TENANT-A",
        subtotalVnd: 100,
      },
      issuedAtEpochMs: Date.UTC(2026, 0, 1),
      taxRateBps: 500,
    };
    const before = structuredClone(input);

    expect(calculateInvoice(input)).toEqual(calculateInvoice(input));
    expect(input).toEqual(before);
  });

  it("từ chối subtotal hoặc rate không hợp lệ", () => {
    const base: InvoiceCalculationInput = {
      invoiceNumber: "INV-TEST-003",
      order: {
        id: "ORD-3",
        tenantId: "TENANT-A",
        subtotalVnd: 100,
      },
      issuedAtEpochMs: Date.UTC(2026, 0, 1),
      taxRateBps: 500,
    };

    expect(() => calculateInvoice({
      ...base,
      order: { ...base.order, subtotalVnd: -1 },
    })).toThrow(new RangeError("INVALID_SUBTOTAL"));

    expect(() => calculateInvoice({
      ...base,
      taxRateBps: 10_001,
    })).toThrow(new RangeError("INVALID_TAX_RATE"));
  });
});
~~~

Test này kiểm tra giá trị, làm tròn, timestamp và bất biến đầu vào. structuredClone yêu cầu runtime hỗ trợ API tương ứng; trong môi trường cũ có thể sao chép fixture bằng cách tạo object mới. Không nên thêm dependency chỉ để clone một object phẳng nhỏ.

### 8.2. Test điều phối use case

~~~ts
describe("IssueInvoiceUseCase", () => {
  it("truyền tenant rõ ràng và lưu invoice cùng outbox event", async () => {
    const { useCase, saved, queued, orderCalls } =
      createInvoiceHarness();

    const invoice = await useCase.execute({
      orderId: "ORD-1",
      tenantId: "TENANT-A",
    });

    expect(orderCalls).toEqual([{
      orderId: "ORD-1",
      tenantId: "TENANT-A",
    }]);
    expect(invoice.totalVnd).toBe(11_002);
    expect(saved).toEqual([invoice]);
    expect(queued).toEqual([{
      type: "INVOICE_ISSUED",
      invoiceNumber: "INV-TENANT-A-TEST-001",
      tenantId: "TENANT-A",
      occurredAt: "2026-01-01T00:00:00.000Z",
    }]);
  });

  it("không tạo invoice khi order không tồn tại hoặc sai tenant", async () => {
    const { useCase, saved, queued } = createInvoiceHarness(null);

    await expect(useCase.execute({
      orderId: "MISSING",
      tenantId: "TENANT-A",
    })).rejects.toThrow(new Error("ORDER_NOT_FOUND"));

    expect(saved).toEqual([]);
    expect(queued).toEqual([]);
  });
});
~~~

Fake giúp kiểm tra use case mà không cần DB. Nhưng fake không chứng minh adapter persistence thật thực hiện transaction/outbox đúng; việc đó cần integration test với implementation thật hoặc một môi trường kiểm thử tương đương.

### 8.3. Test adapter context

Adapter InvoiceService.issue(orderId) cần test riêng: khi context trả TENANT-A, use case nhận đúng tenant; khi context không có tenant, adapter trả đúng lỗi theo contract của ứng dụng. Đừng để tenant context biến mất khỏi kiểm thử chỉ vì use case đã nhận tenant tường minh.

## 9. Chọn đúng ranh giới: constructor injection, tham số hay context?

Không có một cách truyền dependency phù hợp cho mọi trường hợp:

| Cách truyền | Phù hợp khi | Ví dụ |
| --- | --- | --- |
| **Function parameter** | Dữ liệu chỉ cần cho một lần tính | calculateInvoice(input) |
| **Constructor injection** | Collaborator được dùng trong suốt lifetime object | IssueInvoiceUseCase(orders, clock, ...) |
| **Per-call context** | Thông tin thay đổi theo request/job | tenantId, actorId, correlationId |
| **Adapter at boundary** | Phải đọc ambient framework context | HTTP adapter lấy tenant rồi truyền vào use case |
| **Immutable configuration** | Giá trị ổn định theo instance/version | TaxPolicyConfig đã validate và freeze |
| **Port/interface** | Cần thay implementation hoặc test boundary | OrderReader, InvoiceWriter |

### 9.1. Đừng biến mọi hằng số thành dependency

Không cần inject:

- Một hằng số toán học không thay đổi.
- Một hàm thuần, deterministic và không có I/O.
- Một kiểu dữ liệu hoặc enum.
- Một bảng immutable thực sự có cùng semantics trong suốt lifetime.

Nếu một giá trị cần reload theo tenant hoặc version, hãy mô hình hóa thành provider có contract. Nếu nó không đổi, hằng số có tên rõ có thể đơn giản hơn.

### 9.2. Constructor không phải nơi chứa mọi thứ

Nếu constructor có 20 tham số, có thể object đang gom quá nhiều trách nhiệm hoặc các dependency có thể được nhóm theo capability có nghĩa. Nhưng đừng tạo một ApplicationContext khổng lồ chỉ để rút ngắn danh sách tham số; điều đó có thể che giấu phụ thuộc trở lại.

## 10. Kiểm soát shared state theo lifetime và ownership

Để đánh giá một state, ghi rõ:

| Câu hỏi | Ví dụ với invoice sequence |
| --- | --- |
| Ai tạo? | Invoice number generator |
| Ai được đọc/ghi? | Chỉ generator hoặc persistence owner |
| Sống bao lâu? | Có thể qua nhiều process/restart |
| Có cần duy nhất toàn hệ thống không? | Có, theo tenant nếu contract yêu cầu |
| Có concurrency không? | Nhiều request/process có thể cấp số đồng thời |
| Cơ chế bảo vệ? | Atomic sequence, unique constraint hoặc ID service |
| Test ra sao? | Contract test uniqueness/concurrency và test tích hợp storage |

Một map trong memory có thể đủ cho test hoặc cache cục bộ; không nên dùng nó làm nguồn sự thật cho một số thứ tự cần duy nhất qua nhiều instance. Thay state bằng dependency injection chỉ làm **nguồn sở hữu rõ hơn**; nó không tự giải quyết atomicity.

### 10.1. Không chia sẻ mutable fixture giữa các test

~~~ts
// Dễ gây rò rỉ giữa các test:
const sharedSavedInvoices: Invoice[] = [];

it("test A", async () => {
  sharedSavedInvoices.push(/* ... */);
});

it("test B", async () => {
  // Kết quả phụ thuộc test A đã chạy chưa.
});
~~~

Tạo fixture trong từng test hoặc beforeEach để có state mới:

~~~ts
function createSavedInvoiceStore() {
  const saved: Invoice[] = [];
  return {
    saved,
    writer: {
      async saveAndEnqueue(
        invoice: Invoice,
        _event: InvoiceIssuedEvent
      ) {
        saved.push(invoice);
      },
    } satisfies InvoiceWriter,
  };
}
~~~

Nếu dùng beforeEach, mỗi test cần nhận instance mới. afterEach reset global state có thể cần thiết khi test legacy code, nhưng đó là biện pháp cô lập tạm thời; không thay thế việc xác định owner và giảm state ẩn.

## 11. Đồng hồ, random và môi trường: làm cho kết quả tái lập

### 11.1. Clock

Đừng để domain logic gọi new Date() nhiều lần nếu cùng một quyết định cần một thời điểm nhất quán. Đưa thời điểm vào input hoặc dùng Clock:

~~~ts
interface Clock {
  nowEpochMs(): number;
}

class SystemClock implements Clock {
  nowEpochMs(): number {
    return Date.now();
  }
}
~~~

Trong test, fake clock trả timestamp cố định. Điều này giúp kiểm tra đúng ranh giới ngày, giờ hết hạn và timezone mà không chờ thời gian thật.

### 11.2. Random/ID

Nếu random là một phần behavior, đưa generator vào boundary:

~~~ts
interface IdGenerator {
  next(): string;
}

class UuidGenerator implements IdGenerator {
  next(): string {
    return crypto.randomUUID();
  }
}
~~~

Trong test dùng generator trả ID-TEST-001. Với ID cần uniqueness toàn hệ thống, generator phải có contract về xác suất/collision hoặc cấp phát atomic; test fake không chứng minh được đặc tính đó.

### 11.3. Environment và configuration

Đọc process.env ở composition root, validate và chuyển thành configuration rõ. Domain policy nhận giá trị đã parse, không tự đọc environment trong mỗi method. Nếu config thay đổi lúc runtime, provider phải mô tả version, cache và tính nhất quán.

### 11.4. Locale và timezone

Truyền locale/timezone khi format hoặc dùng một adapter xác định. Đừng dựa vào default máy chạy cho kết quả được lưu vào DB hoặc so sánh trong test. Với thời gian nghiệp vụ, lưu instant rõ ràng và áp timezone theo quy tắc domain.

## 12. Async context và tenant/request scope

Ambient context như **AsyncLocalStorage**, thread-local hoặc framework request scope tiện cho logging/correlation, nhưng nếu domain service tự đọc nó thì dependency trở nên ẩn.

~~~text
HTTP Request
    |
    v
Request Adapter
    | đọc authenticated tenant/actor
    v
IssueInvoiceCommand
    | tenantId, orderId
    v
Application Use Case
    |
    v
Domain Policy
~~~

Context có thể tiếp tục dùng cho **correlation ID, tracing hoặc logging** ở infrastructure. Với quyết định nghiệp vụ như tenant, actor, currency hoặc quyền sở hữu dữ liệu, truyền tường minh vào use case thường dễ kiểm tra và audit hơn.

**Không tin tenantId từ body request nếu danh tính đã được xác thực ở server.** Adapter cần lấy tenant từ security context đáng tin cậy, kiểm tra quyền, rồi mới tạo command. Làm rõ dependency không có nghĩa trao quyền cho caller tự chọn tenant.

### 12.1. Background jobs không có HTTP request

Job chạy theo lịch thường không có request context. Nếu use case phụ thuộc TenantContext.currentTenantId(), job phải giả lập ambient context hoặc thất bại. Một command có tenantId rõ giúp cả HTTP adapter, queue consumer và CLI gọi cùng use case theo contract. Mỗi boundary vẫn chịu trách nhiệm xác thực nguồn tenant của nó.

## 13. Functional core / imperative shell

~~~text
       Imperative Shell
  (load data, clock, IDs, I/O)
              |
              v
        Explicit Input
              |
              v
       Functional Core
  (pure calculation, decisions)
              |
              v
        Explicit Result
              |
              v
       Imperative Shell
 (save, outbox, response, retry)
~~~

**Functional core**:

- Nhận dữ liệu đầy đủ qua tham số.
- Không đọc clock/random/env/global.
- Không sửa input hoặc shared state.
- Không gọi network/DB/filesystem.
- Trả kết quả hoặc lỗi xác định theo input.

**Imperative shell**:

- Lấy dữ liệu từ repository hoặc API.
- Cấp ID và timestamp.
- Chọn config hoặc policy theo context.
- Gọi core để tính.
- Ghi dữ liệu, outbox, event hoặc gọi hệ thống ngoài.

Không phải mọi domain logic đều có thể thuần hoàn toàn. Một quyết định có thể cần trạng thái hiện tại hoặc lock. Khi đó hãy làm rõ **read model/input snapshot**, transaction boundary và side effect, thay vì giả vờ hàm thuần khi nó thực hiện I/O.

## 14. Mock, stub, fake và integration test: dùng cái nào?

| Loại test double | Đặc điểm | Dùng khi |
| --- | --- | --- |
| **Stub** | Trả dữ liệu cố định | Test nhánh logic với input xác định |
| **Fake** | Implementation đơn giản nhưng có hành vi thực trong phạm vi nhỏ | In-memory repository hoặc clock fake |
| **Mock/Spy** | Ghi nhận tương tác và kiểm tra lời gọi | Cần xác minh command/event được gửi đúng |
| **Real dependency** | Dùng DB/adapter thật trong môi trường test | Kiểm tra SQL, transaction, serialization, broker integration |

Không nên mock mọi method của mọi collaborator. Nếu test chỉ xác nhận một hàm gọi đúng năm method theo thứ tự nhưng không kiểm tra kết quả nghiệp vụ, test có thể trở nên giòn khi refactor. Ưu tiên kiểm tra **observable behavior**, chỉ kiểm tra tương tác khi thứ tự hoặc side effect là một phần contract.

### 14.1. Test pyramid theo ranh giới

- **Unit test:** logic thuần, nhanh, deterministic; nhiều case biên.
- **Component/module test:** use case với fake ports, kiểm tra orchestration.
- **Integration test:** repository, transaction, outbox, serialization hoặc adapter thật.
- **End-to-end/contract test:** consumer nhìn thấy đúng API và workflow hoàn chỉnh.

Không có tỷ lệ test cố định cho mọi dự án. Chọn test theo rủi ro và nơi behavior được sở hữu.

## 15. Chẩn đoán bằng lịch sử test và chỉ số

| Bằng chứng | Có thể chỉ ra | Giới hạn |
| --- | --- | --- |
| Test thất bại khi chạy song song | Shared state hoặc tài nguyên chung | Có thể do port/file/DB test dùng chung |
| Test chỉ xanh khi chạy theo thứ tự | Leakage hoặc phụ thuộc setup | Cần tái lập bằng chạy đảo thứ tự |
| Mock global nhiều nơi | Dependency chưa được biểu đạt rõ | Một số framework yêu cầu mock adapter |
| Test phải sửa clock hệ thống | Time dependency không có seam | Có thể có integration test cố ý dùng thời gian thật |
| Unit test cần DB/network | Logic và I/O có thể bị trộn | Một số behavior chỉ có thể xác minh tích hợp |
| Số test flaky | Mức bất ổn của suite | Cần phân loại nguyên nhân trước khi sửa |
| Setup/teardown phức tạp | State hoặc dependency lifetime chưa rõ | Fixture lớn đôi khi phản ánh domain phức tạp |
| Thời gian chạy unit suite | Feedback loop | Không tự đo chất lượng thiết kế |
| Số dependency trong constructor | Mức coupling bộc lộ | Nhiều dependency có thể là dấu hiệu nhiều trách nhiệm, nhưng không phải kết luận tự động |
| Số nơi đọc global/context | Phạm vi phụ thuộc ngầm | Search có thể bỏ sót dynamic access |
| Test order sensitivity | Shared mutable state | Có thể do test runner hoặc hạ tầng |
| Lỗi duplicate ID hoặc tenant bleed | Ownership/concurrency sai | Cần trace và dữ liệu production an toàn để xác minh |

**Code coverage cao không chứng minh test tốt.** Test có thể chạy qua dòng code mà không kiểm tra output, error hoặc invariant. Ngược lại, một adapter nhỏ có thể cần ít unit test nhưng một integration test quan trọng.

### 15.1. Tìm nguồn phụ thuộc trong repository

Các lệnh minh họa cho codebase TypeScript:

~~~bash
rg -n "Date\.now|new Date\(|Math\.random|randomUUID" src
rg -n "process\.env|globalThis|Container\.resolve|\.getInstance\(" src
rg -n "static .*Map|static .*Set|new Map\(|new Set\(" src
rg -n "AsyncLocalStorage|currentTenant|currentUser|requestContext" src
~~~

Kết quả tìm kiếm tạo danh sách ứng viên, không chứng minh mọi trường hợp là smell. Một map local trong một hàm không phải shared state; new Date() trong adapter có thể là đúng nơi lấy clock. Hãy lần theo owner và call graph.

## 16. Quy trình refactoring an toàn

1. **Chọn test khó tái lập hoặc một hành vi khó kiểm soát.** Ghi chính xác điều kiện khiến nó thất bại.
2. **Liệt kê dependency ẩn.** Clock, random, config, tenant context, repository, cache, event bus, filesystem, network.
3. **Lập state/lifetime inventory.** Ai tạo, đọc, ghi, reset và chia sẻ state qua request/test nào?
4. **Ghi characterization tests.** Bảo vệ output, lỗi, thứ tự và side effect đang được cam kết.
5. **Tách input nghiệp vụ khỏi ambient context.** Đưa tenant/actor/currency cần cho quyết định vào command/context tường minh.
6. **Đưa I/O sau port.** Định nghĩa interface theo hành vi consumer cần; không sao chép toàn bộ SDK vào một interface khổng lồ.
7. **Tách functional core.** Chuyển phép tính deterministic thành hàm nhận đủ input và trả kết quả.
8. **Inject các nguồn không xác định.** Clock, ID generator và config provider khi chúng ảnh hưởng kết quả.
9. **Xác định owner của shared state.** Dùng atomic storage/unique constraint cho uniqueness; scope riêng cho per-request state.
10. **Giữ facade/adapter cũ nếu API đã công bố.** Chuyển context và ánh xạ vào use case mới.
11. **Test từng boundary.** Unit test core, fake module test, integration test adapter/outbox/DB.
12. **Chạy suite ở nhiều cách.** Chạy riêng, toàn bộ, đảo thứ tự và song song nếu runner hỗ trợ.
13. **Đo lại và loại abstraction thừa.** Test có deterministic hơn? Có cần ít global mock hơn? Constructor có trở thành danh sách dependency khó hiểu?

### 16.1. Chuyển từng bước, không viết lại toàn bộ

Với code legacy, có thể bắt đầu bằng một seam nhỏ:

- Thay Date.now() trong một service bằng Clock.
- Thay một singleton repository bằng interface hẹp.
- Đưa tenantId vào một use case nội bộ, giữ adapter cũ.
- Tách một công thức thuần ra khỏi I/O.
- Sau mỗi bước, chạy characterization tests.

Không cần thiết kế lại toàn bộ application chỉ để sửa một test flaky. Khi nhiều smell cùng xuất hiện, ưu tiên dependency đang gây bug hoặc làm thay đổi khó kiểm chứng nhất.

## 17. Sai lầm thường gặp

**Mock toàn bộ hệ thống.** Test có thể chỉ kiểm tra mock gọi mock và không chứng minh adapter/database thật hoạt động.

**Dùng fake clock nhưng vẫn gọi Date.now() ở một nhánh khác.** Test không kiểm soát hết thời gian; cần tìm mọi điểm đọc clock trong boundary liên quan.

**Reset global state trong afterEach rồi coi đã sửa thiết kế.** Reset có thể giúp test legacy cô lập tạm thời, nhưng request production vẫn chia sẻ state.

**Inject một service locator.** Constructor nhận Container nhưng method lại resolve mọi thứ bên trong; dependency vẫn bị che giấu.

**Đưa toàn bộ request context vào domain.** Context khổng lồ chứa HTTP headers, user agent, trace, cookies và thông tin không liên quan khiến domain phụ thuộc framework.

**Dùng singleton mutable cho tiện.** Một instance có state theo request có thể bị nhiều request dùng đồng thời; singleton chỉ phù hợp khi behavior/state thực sự an toàn và contract rõ.

**Coi constructor injection là giải pháp concurrency.** Inject map hoặc cache không làm thao tác read-modify-write atomic.

**Tạo interface cho mọi hằng số.** Một giá trị bất biến hoặc hàm thuần không cần abstraction chỉ để tăng khả năng mock.

**Export private function chỉ để test.** Có thể test qua module boundary hoặc test core trong cùng package mà không mở public API ngoài ý muốn.

**Chỉ kiểm thử unit, bỏ qua persistence/outbox.** Fake không xác minh transaction, unique constraint, message delivery hoặc schema thật.

**Dựa vào coverage thay cho assertion.** Dòng code chạy không đồng nghĩa invariant được kiểm tra.

**Thay đổi lỗi và thứ tự side effect trong refactor.** Cần tách bug fix hoặc thay đổi contract thành hạng mục riêng.

**Dùng Date hoặc object mutable làm input core rồi sửa nó.** Core phải không mutate input; truyền instant hoặc value object bất biến.

## 18. Tình huống luyện tập

### Tình huống A — Test phụ thuộc thời gian thật

Một test kiểm tra subscription hết hạn trong 30 ngày. Khi chạy gần nửa đêm hoặc đổi timezone, kết quả khác.

**Câu hỏi:** Nên thay gì?

**Gợi ý:** Xác định timezone và semantics của “30 ngày”, đưa Clock hoặc instant vào input, test boundary tại thời điểm cố định. Không chỉ tăng timeout hoặc retry test.

### Tình huống B — Tenant context dùng chung

Một service lưu currentTenantId trong static field. Hai request đồng thời đặt tenant khác nhau; một request đọc dữ liệu của request kia.

**Câu hỏi:** Reset field sau mỗi request có đủ không?

**Gợi ý:** Không nếu request chồng lấn. Truyền tenant tường minh theo command hoặc dùng request-scoped context được framework bảo đảm, đồng thời kiểm tra authorization tại boundary.

### Tình huống C — Sequence trong memory

Invoice number generator dùng Map<string, number> và test chạy riêng đều xanh, nhưng production nhiều instance có số trùng.

**Câu hỏi:** Dependency injection có giải quyết uniqueness không?

**Gợi ý:** Không. Cần owner cấp số bằng atomic persistence/sequence hoặc dịch vụ ID có contract uniqueness; kiểm tra concurrent allocation và restart.

### Tình huống D — Random trong domain logic

Một hàm chọn một phần tử ngẫu nhiên để phân phối coupon. Test đôi khi nhận coupon khác.

**Câu hỏi:** Có nên bỏ random?

**Gợi ý:** Không nếu random là behavior. Đưa RandomSource/selector vào boundary hoặc truyền kết quả lựa chọn; test dùng fake xác định, còn integration kiểm tra nguồn random thực.

### Tình huống E — Global event bus

Unit test gọi service và vô tình gửi event đến broker dùng chung.

**Câu hỏi:** Cần thay dependency ở đâu?

**Gợi ý:** Đưa publisher/outbox vào constructor hoặc application boundary, dùng fake cho unit test và integration test với broker/outbox trong môi trường cô lập. Không dùng global bus trong core.

### Tình huống F — Test chỉ xanh khi chạy một mình

Test A thêm item vào module-level cache; Test B giả định cache rỗng. Chạy riêng B xanh, chạy suite B đỏ.

**Câu hỏi:** Cần tìm điều gì?

**Gợi ý:** Shared mutable state và test order dependence. Tạo cache riêng theo test hoặc reset có kiểm soát; nếu cache production cần chia sẻ, test ownership, invalidation và concurrency riêng.

### Tình huống G — Constructor có quá nhiều dependency

Một service có 18 dependency sau khi refactor. Trước đó nó dùng một global container.

**Câu hỏi:** Có nên đưa lại service locator?

**Gợi ý:** Không tự động. Xem service có nhiều trách nhiệm không, có thể tách use case hoặc nhóm collaborator có nghĩa không. Đừng che dependency bằng một object context khổng lồ.

### Tình huống H — Fake test xanh, DB thật lỗi

Fake InvoiceWriter luôn lưu thành công; production có unique constraint và transaction outbox. Khi ghi event lỗi, invoice đã lưu nhưng event không có.

**Câu hỏi:** Test nào còn thiếu?

**Gợi ý:** Integration test xác minh save invoice và enqueue event trong cùng transaction/outbox contract; kiểm tra rollback, retry và duplicate. Fake chỉ kiểm tra orchestration.

## 19. Checklist chẩn đoán mã khó kiểm thử

1. **Dependency inventory:** Method đọc clock, random, env, global, singleton, service locator hoặc I/O nào?
2. **Visibility:** Những dependency ảnh hưởng kết quả có hiện trên tham số, constructor hoặc contract không?
3. **State ownership:** State do ai tạo, ai được ghi, lifetime bao lâu và chia sẻ với những request/test nào?
4. **Determinism:** Cùng input và dependency snapshot có cho cùng kết quả không?
5. **Isolation:** Test có chạy riêng, chạy cùng suite, đảo thứ tự và song song được không?
6. **Concurrency:** Có read-modify-write, cache, sequence hoặc context mutable dùng chung không?
7. **Core/shell:** Có thể tách phép tính thuần khỏi I/O và orchestration không?
8. **Injection:** Clock, ID, config, repository và publisher nào thực sự cần thay thế?
9. **Contract:** API public, lỗi, side effect, tenant/auth và serialization có được giữ?
10. **Test doubles:** Stub/fake/mock nào phù hợp? Cần integration test với DB, broker hoặc filesystem thật ở đâu?
11. **Migration:** Có thể thêm seam từng bước và giữ facade cũ không?
12. **Evidence:** Test flaky, shared write, số global access, thời gian setup và lỗi production nào chứng minh vấn đề?
13. **Abstraction cost:** Có đang tạo interface/service locator/context chỉ để mock mà không cải thiện ownership không?

## Ghi nhớ

- **Phụ thuộc ngầm là nguồn dữ liệu hoặc hành vi bên ngoài không thể thấy rõ từ ranh giới của thành phần**, như clock, random, global config, singleton, ambient context và I/O.
- **Shared mutable state khiến kết quả phụ thuộc vào thứ tự, thời điểm hoặc request khác**, dẫn đến test chập chờn, race và khó tái lập.
- **Làm dependency tường minh và xác định owner của state** bằng tham số, constructor injection, port và adapter; không inject máy móc mọi hằng số.
- **Tách functional core khỏi imperative shell** giúp kiểm tra quy tắc deterministic bằng input rõ, trong khi adapter chịu trách nhiệm I/O, context và side effect.
- **Kết hợp unit, module, contract và integration tests** để bảo vệ cả logic lẫn persistence, outbox, concurrency và hợp đồng ngoài; coverage đơn lẻ không đủ.
