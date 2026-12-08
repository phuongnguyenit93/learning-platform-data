# Kiểm chứng cô lập dữ liệu và hành vi của các bên gọi sau thay đổi

Một bài kiểm thử có thể thành công khi chạy một mình, nhưng thất bại khi chạy sau bài khác. Hai yêu cầu của hai khách hàng có thể nhận mức giảm giá giống nhau dù mỗi khách hàng dùng chính sách riêng. Một hàm "chỉ đọc cấu hình" có thể đổi kết quả bất ngờ vì một thành phần khác đã thay đổi object cấu hình dùng chung. Những hiện tượng này là tín hiệu đáng điều tra của **Global Data** (*dữ liệu toàn cục*) — nhất là khi dữ liệu toàn cục có thể bị thay đổi từ nhiều nơi.

Bài học thuộc chương **Dữ liệu toàn cục**, module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện những code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc. Trọng tâm của bài này là bước **sau khi thay đổi cấu trúc**: làm thế nào chứng minh các bên gọi được **cô lập cả dữ liệu lẫn hành vi**, thay vì chỉ xóa một biến `global` hoặc chuyển nó vào một singleton?

> **Một refactoring xử lý Global Data chỉ đáng tin khi ta biết ai sở hữu dữ liệu, ai được phép sửa, mỗi bên gọi nhìn thấy phiên bản nào, và việc xử lý bên gọi A không âm thầm đổi kết quả hoặc trạng thái thuộc bên gọi B.**

Mục tiêu không phải "mọi thứ phải được khởi tạo lại ở mỗi lời gọi". Một hằng số bất biến dùng chung, connection pool có kiểm soát hoặc cache có phân vùng và chính sách nhất quán rõ vẫn có thể phù hợp. Điều cần loại bỏ là **trạng thái chia sẻ không được kiểm soát và phụ thuộc ẩn khiến hành vi khó dự đoán**.

## 1. Global Data: phạm vi truy cập và quyền thay đổi

**Dữ liệu toàn cục** là trạng thái có thể được truy cập từ nhiều thành phần mà không cần truyền tường minh qua hợp đồng của từng lời gọi. Nó có thể xuất hiện dưới nhiều hình thức, không nhất thiết được khai báo với từ khóa `global`.

| Hình thức | Ví dụ | Nguy cơ cần kiểm chứng |
| --- | --- | --- |
| **Biến cấp module** | `let activePolicy = ...` được import từ nhiều nơi | Một module sửa, mọi module khác thấy chính sách mới |
| **Singleton mutable** | `AppSettings.instance.currentTenant` | Trộn trạng thái giữa yêu cầu hoặc người dùng |
| **Đối tượng được export** | `export const settings = { discount: 0.1 }` | `const` không ngăn caller sửa thuộc tính |
| **Cache/registry dùng chung** | `Map` chứa dữ liệu khách hàng và cache key không đủ phân vùng | Rò dữ liệu hoặc trả dữ liệu cũ/sai ngữ cảnh |
| **Cấu hình môi trường đọc ở mọi nơi** | `process.env.X`, biến môi trường runtime | Phụ thuộc ẩn, test cần sửa environment, khó cố định snapshot |
| **State framework hoặc request context** | "current user", "current locale" trong holder chung | Lẫn user, locale, tenant khi xử lý bất đồng bộ |
| **Tài nguyên dùng chung** | Pool kết nối, logger, event bus | Không tự động sai; cần hợp đồng thread/request safety và phân quyền |

**Không phải mọi dữ liệu chia sẻ đều là smell.** Hằng số `MAX_RETRIES = 3` bất biến và thực sự thống nhất cho cả module có thể đơn giản, an toàn. Một connection pool chia sẻ để tái sử dụng kết nối thường cần thiết; vấn đề chỉ phát sinh nếu session/transaction hoặc thông tin tenant bị giữ chung sai phạm vi.

### 1.1. Bốn loại phạm vi cần phân biệt

1. **Phạm vi tiến trình (process/module):** nhiều request và test trong cùng process có thể nhìn thấy trạng thái chung.
2. **Phạm vi ứng dụng hoặc tenant:** một cấu hình có thể cố ý dùng chung cho tenant A, nhưng không được lan sang tenant B.
3. **Phạm vi yêu cầu/giao dịch:** một request cần dùng phiên bản policy và dữ liệu ngữ cảnh nhất quán từ đầu đến cuối.
4. **Phạm vi lời gọi hoặc tính toán:** một hàm thuần phải phụ thuộc đúng những đầu vào đã nhận và không làm thay đổi dữ liệu mà caller khác sở hữu.

Một refactoring có thể cô lập cấp lời gọi nhưng vẫn không cô lập cấp tenant nếu **cùng object mutable được inject vào mọi request**. Vì vậy cần viết rõ "cô lập đối với ai, ở phạm vi nào" trước khi tuyên bố thành công.

## 2. Thế nào là cô lập dữ liệu và cô lập hành vi?

### 2.1. Cô lập dữ liệu (*data isolation*)

Bên gọi A không được vô tình đọc hoặc sửa phần trạng thái mà bên gọi B sở hữu, trừ những dữ liệu đã được quy định **cố ý chia sẻ** qua một hợp đồng rõ ràng.

Với tính năng tạo báo giá đa tenant:

- Chính sách giá tenant A không bị sửa bởi thao tác cấu hình của B.
- Danh sách kết quả audit của A không xuất hiện trong bản đọc của B.
- Một caller nhận kết quả hoặc snapshot không thể sửa trạng thái nội bộ của service chỉ bằng cách đổi object nhận được.
- Nếu policy được cập nhật, một lời gọi phải biết phiên bản chính sách nào được áp dụng.

Cô lập dữ liệu **không nhất thiết** là tạo bản sao của mọi object. Có thể chia sẻ object bất biến, cô lập bằng phân vùng khóa, hoặc kiểm soát quyền ghi tại một nguồn sở hữu duy nhất. Điều cốt lõi là không có đường thay đổi ngoài dự kiến.

### 2.2. Cô lập hành vi (*behavior isolation*)

Kết quả, lỗi và tác dụng phụ của lời gọi A không bị phụ thuộc vào **thứ tự, thời điểm hoặc cấu hình tạm thời của lời gọi B** ngoài những tương tác đã được hợp đồng cho phép.

Ví dụ:

- Với cùng `QuoteRequest` và cùng `PricingPolicy`, A phải có cùng giá trị trả về dù B vừa tạo báo giá.
- Lỗi ghi audit của A không làm chính sách giá của B biến mất.
- Khi A đang chờ `await`, B không thể thay một biến `currentPolicy` khiến A dùng một phần chính sách cũ, một phần mới.
- Test của B không cần test của A chạy trước để khởi tạo hoặc reset singleton.

Một phép tính có đầu ra đúng nhưng ghi audit nhầm tenant **vẫn vi phạm cô lập hành vi**. Bởi vậy phải kiểm tra cả **giá trị trả về, tác dụng phụ, lỗi, thứ tự và phạm vi ghi nhận**.

### 2.3. Cô lập không đồng nghĩa không bao giờ tương tác

Hai yêu cầu đặt cùng sản phẩm có thể hợp lệ khi cùng tác động đến tồn kho. Đó là **tương tác được thiết kế** và cần transaction, concurrency control, idempotency hoặc khóa thích hợp. Không nên "cô lập" bằng cách cho mỗi request giữ một bản tồn kho riêng mà không đồng bộ.

Trong bài này, ta chỉ đặt chính sách giá và audit minh họa vào những phạm vi riêng. Các giao dịch lưu trữ/phân quyền thực tế vẫn đòi hỏi thiết kế riêng ở boundary.

## 3. Dấu hiệu kiểm tra sau refactoring Global Data

| Triệu chứng | Giả thuyết | Phép kiểm chứng phù hợp |
| --- | --- | --- |
| Test chạy lẻ pass, chạy cả bộ fail | Test phụ thuộc state module/singleton hoặc reset không đầy đủ | Đảo thứ tự, chạy song song, kiểm tra fixtures và module cache |
| Tenant A đôi lúc nhận mức giảm của B | Cấu hình `currentTenant`/`activeDiscount` dùng chung | Chạy xen kẽ A → B → A và hai request đồng thời |
| Đổi cấu hình sau khi tạo service làm kết quả service cũ thay đổi | Service giữ tham chiếu mutable thay vì policy snapshot | Sửa object đầu vào sau constructor, kiểm tra service cũ |
| Audit/telemetry lẫn dữ liệu | Store hoặc key chưa phân vùng theo caller | Ghi và đọc xen kẽ, so sánh dấu vết mỗi scope |
| Kết quả không đổi nhưng một bên bị lỗi bất thường | Exception/cleanup của bên khác sửa state chia sẻ | Tiêm lỗi, chạy lại bên còn lại, kiểm tra side effect |
| Test phải sửa `process.env` ở nhiều nơi | Core đọc cấu hình ngầm | Inject policy, cô lập môi trường tại composition root |
| Một thay đổi policy buộc sửa nhiều module | Tri thức cấu hình và công thức bị phân tán | Xem PR co-change, tập trung nguồn chân lý phù hợp |

Trong module nhận diện code smell, đây là những bằng chứng quan trọng hơn việc đếm số dòng `static` hoặc số singleton. Một singleton có thể hoàn toàn an toàn nếu nó chỉ chứa giá trị không đổi; một object được tạo ở mỗi request vẫn nguy hiểm nếu giữ cùng con trỏ tới state mutable ngoài.

## 4. Ví dụ trước thay đổi: cấu hình giá và audit dùng chung toàn tiến trình

Giả sử hệ thống tính báo giá hiện hành:

- Khách `vip` được giảm theo tỷ lệ của tenant, biểu diễn bằng **basis points**: 1.000 điểm tương ứng 10%, 2.000 điểm tương ứng 20%.
- Khách `standard` không giảm.
- Tiền tính bằng cent; số lượng dương và đơn giá không âm; phép tính nằm trong miền số nguyên an toàn.
- Quy tắc làm tròn trong ví dụ là `Math.round` sau khi tính tổng, không tính riêng từng dòng.

Một implementation ban đầu dùng biến module và mảng audit chung:

~~~ts
// quote-before.ts
export type QuoteRequest = Readonly<{
  orderId: string;
  tier: "standard" | "vip";
  lines: readonly Readonly<{
    unitPriceCents: number;
    quantity: number;
  }>[];
}>;

export type QuoteResult = {
  orderId: string;
  subtotalCents: number;
  payableCents: number;
  policyVersion: string;
};

let activeVipDiscountBps = 1_000;
let activePolicyVersion = "default-v1";
const sharedAudit: QuoteResult[] = [];

export function configurePricing(
  discountBps: number,
  policyVersion: string
): void {
  activeVipDiscountBps = discountBps;
  activePolicyVersion = policyVersion;
}

export function quotePayable(request: QuoteRequest): QuoteResult {
  const subtotalCents = request.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
  const discount = request.tier === "vip"
    ? activeVipDiscountBps
    : 0;
  const result = {
    orderId: request.orderId,
    subtotalCents,
    payableCents: Math.round(
      subtotalCents * (10_000 - discount) / 10_000
    ),
    policyVersion: activePolicyVersion,
  };

  sharedAudit.push(result);
  return result;
}

export function getRecentQuotes(): QuoteResult[] {
  return sharedAudit; // Trả nguyên tham chiếu tới dữ liệu dùng chung.
}
~~~

Có ít nhất ba vấn đề:

1. `configurePricing` thay **một cặp biến áp dụng toàn tiến trình**; việc tenant B cấu hình có thể đổi kết quả của tenant A.
2. `sharedAudit` tập trung kết quả của nhiều lời gọi mà không có thông tin phạm vi hoặc phân quyền; nếu đem dùng cho nhiều tenant có thể làm lẫn dữ liệu.
3. `getRecentQuotes` trả chính mảng nội bộ; caller có thể `pop`, `splice` hoặc sửa một `QuoteResult`, ảnh hưởng những caller khác.

### 4.1. Tái hiện lỗi xen kẽ hai bên gọi

~~~ts
import {
  configurePricing,
  quotePayable,
  getRecentQuotes,
  type QuoteRequest,
} from "./quote-before";

const sameBasket: QuoteRequest = {
  orderId: "order-1",
  tier: "vip",
  lines: [{ unitPriceCents: 10_000, quantity: 1 }],
};

configurePricing(1_000, "tenant-A-v1");
const a1 = quotePayable(sameBasket); // 9_000 cent.

configurePricing(2_000, "tenant-B-v1");
const b1 = quotePayable(sameBasket); // 8_000 cent.

// A không cấu hình lại; kết quả đã phụ thuộc vào B.
const a2 = quotePayable(sameBasket); // 8_000 cent, version tenant-B-v1.

const visibleAudit = getRecentQuotes();
visibleAudit.splice(0, 1); // Xóa một bản ghi trong audit dùng chung.
~~~

Điều nguy hiểm không phải phép tính toán học mà là **đầu vào thật sự của hàm không nằm trong chữ ký**. `quotePayable(request)` thực tế còn phụ thuộc hai biến module; `getRecentQuotes()` làm lộ state có thể thay đổi.

### 4.2. Vấn đề có thể tệ hơn khi xử lý bất đồng bộ

~~~ts
// Minh họa anti-pattern, không dùng trong production:
async function quoteAfterLookup(
  request: QuoteRequest,
  loadCustomer: () => Promise<void>
): Promise<QuoteResult> {
  await loadCustomer();
  return quotePayable(request);
}
~~~

Giữa thời điểm nhận request A và lúc `loadCustomer()` hoàn tất, request B có thể gọi `configurePricing`. A sẽ dùng policy **đang hiện hành ở module lúc tiếp tục thực thi**, không nhất thiết là policy của A khi request bắt đầu.

Một số môi trường chỉ xử lý một luồng JavaScript mỗi lúc, nhưng `await`, callback và lập lịch giữa các task vẫn làm các lời gọi **xen kẽ**. Không cần có hai CPU thread chạy cùng một dòng code mới có lỗi phụ thuộc trạng thái chung.

## 5. Thiết kế lại: đưa bối cảnh và phụ thuộc về đúng phạm vi

Một phương án phù hợp với ví dụ là tạo `QuoteService` với một **policy snapshot** và một **audit port** được cấp ở ranh giới ứng dụng. Mỗi tenant hoặc request có thể nhận instance và phụ thuộc phù hợp; core không tự truy cập một biến `currentTenant` hay `activePolicy` toàn cục.

### 5.1. Hợp đồng rõ ràng

~~~ts
// quote-service.ts
export type PricingPolicy = Readonly<{
  vipDiscountBps: number;
  version: string;
}>;

export type QuoteRequest = Readonly<{
  orderId: string;
  tier: "standard" | "vip";
  lines: readonly Readonly<{
    unitPriceCents: number;
    quantity: number;
  }>[];
}>;

export type QuoteResult = Readonly<{
  orderId: string;
  subtotalCents: number;
  payableCents: number;
  policyVersion: string;
}>;

export interface QuoteAuditPort {
  record(entry: QuoteResult): Promise<void>;
}
~~~

`PricingPolicy` mô tả **giá trị**, không đòi hỏi một singleton. `QuoteAuditPort` mô tả hành vi cần ghi nhận, nhưng chưa quyết định storage, tenancy hay giao dịch. Những thứ đó thuộc implementation/boundary. Tên `version` giúp kết quả báo giá thể hiện chính sách được dùng — hữu ích khi so sánh và truy vết.

### 5.2. Implementation có quyền sở hữu dữ liệu rõ

Đặt cùng file `quote-service.ts` sau các type ở trên:

~~~ts
export class QuoteService {
  private readonly policy: PricingPolicy;

  constructor(
    policy: PricingPolicy,
    private readonly audit: QuoteAuditPort
  ) {
    if (
      !Number.isInteger(policy.vipDiscountBps) ||
      policy.vipDiscountBps < 0 ||
      policy.vipDiscountBps > 10_000 ||
      typeof policy.version !== "string" ||
      !policy.version.trim()
    ) {
      throw new Error("Invalid pricing policy");
    }

    // Giữ bản sao: caller không thay được policy của service
    // bằng cách sửa object đã truyền vào constructor.
    this.policy = Object.freeze({
      vipDiscountBps: policy.vipDiscountBps,
      version: policy.version,
    });
  }

  async quote(request: QuoteRequest): Promise<QuoteResult> {
    if (
      typeof request.orderId !== "string" ||
      !request.orderId.trim()
    ) {
      throw new Error("Order id is required");
    }
    if (request.tier !== "standard" && request.tier !== "vip") {
      throw new Error("Unsupported customer tier");
    }
    if (!Array.isArray(request.lines)) {
      throw new Error("Order lines must be an array");
    }

    let subtotalCents = 0;
    for (const line of request.lines) {
      if (
        !line ||
        !Number.isSafeInteger(line.unitPriceCents) ||
        line.unitPriceCents < 0 ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0
      ) {
        throw new Error("Invalid quote line");
      }
      const amount = line.unitPriceCents * line.quantity;
      if (!Number.isSafeInteger(amount)) {
        throw new Error("Line amount exceeds safe integer range");
      }
      subtotalCents += amount;
      if (!Number.isSafeInteger(subtotalCents)) {
        throw new Error("Subtotal exceeds safe integer range");
      }
    }

    const discountBps = request.tier === "vip"
      ? this.policy.vipDiscountBps
      : 0;
    const scaled = subtotalCents * (10_000 - discountBps);
    if (!Number.isSafeInteger(scaled)) {
      throw new Error("Scaled subtotal exceeds safe integer range");
    }

    const result: QuoteResult = Object.freeze({
      orderId: request.orderId,
      subtotalCents,
      payableCents: Math.round(scaled / 10_000),
      policyVersion: this.policy.version,
    });

    // Audit nhận một value record độc lập, không có alias
    // mutable với object trả về cho caller.
    await this.audit.record(Object.freeze({ ...result }));
    return result;
  }
}
~~~

Trong phạm vi ví dụ:

- Mỗi instance giữ một bản sao **policy bất biến theo thời gian sống của instance**.
- Phép tính không đọc biến module mutable, nên **lời gọi B không thể đổi policy của instance A** chỉ bằng cách cấu hình instance B.
- `QuoteResult` chỉ chứa các trường primitive; `Object.freeze` nông đủ cho các trường trực tiếp trong ví dụ. Với kết quả chứa object/mảng lồng sâu, phải thiết kế sao chép/bất biến tương ứng.
- Audit được inject. **Chỉ khi tầng tạo service cung cấp audit port đúng phạm vi**, hai caller mới có thể tách ghi nhận theo tenant/request; một port dùng chung không có phân quyền vẫn có thể gây lẫn dữ liệu.
- Lời gọi `quote` chỉ trả kết quả **sau khi audit thành công**, đúng lựa chọn hợp đồng minh họa. Nếu audit lỗi, promise bị reject; việc thay đổi chính sách xử lý lỗi phải được coi là thay đổi chức năng riêng.

Phép nhân ở đây được giới hạn ở `Number.isSafeInteger(scaled)` để tránh mất chính xác. Hệ thống thực có thể cần đơn vị tiền, chính sách làm tròn hoặc kiểu số chính xác riêng. Đừng biến refactoring Global Data thành thay đổi công thức tiền tệ ngoài mục tiêu.

### 5.3. Nơi tạo service quyết định phạm vi cô lập

~~~ts
import {
  QuoteService,
  type PricingPolicy,
  type QuoteAuditPort,
} from "./quote-service";

function createQuoteScope(
  policy: PricingPolicy,
  audit: QuoteAuditPort
): QuoteService {
  return new QuoteService(policy, audit);
}

const auditA: QuoteAuditPort = {
  async record(entry) {
    // Ghi vào kênh audit của scope A (ví dụ minh họa).
    void entry;
  },
};

const auditB: QuoteAuditPort = {
  async record(entry) {
    // Ghi vào kênh audit của scope B (ví dụ minh họa).
    void entry;
  },
};

const scopeA = createQuoteScope(
  { vipDiscountBps: 1_000, version: "A-v1" },
  auditA
);
const scopeB = createQuoteScope(
  { vipDiscountBps: 2_000, version: "B-v1" },
  auditB
);
~~~

`scopeA` và `scopeB` có dữ liệu và phụ thuộc khác nhau. Trong hệ thống thật, **composition root** (nơi khởi tạo phụ thuộc) phải lấy policy từ nguồn đáng tin **theo tenant được xác thực**, không tin một chuỗi tenant tùy ý do client gửi. Service tính giá không tự giải quyết authorization hay phân vùng dữ liệu ở database.

Cũng không nhất thiết tạo `QuoteService` mới cho *mọi* request: nếu toàn bộ request của tenant A dùng cùng policy bất biến và audit port an toàn khi chia sẻ, có thể tái sử dụng service trong phạm vi tenant. Khi policy đổi, tạo snapshot/instance mới hoặc cơ chế versioning phù hợp. **Phạm vi sở hữu mới là điều quan trọng, không phải số lần gọi `new`.**

## 6. Kiểm chứng dữ liệu: A không bị thao tác của B làm thay đổi

Ta cần test điều mà cấu trúc mới **cam kết**. Test chỉ thấy hai instance khác nhau chưa đủ; phải thực hiện các thao tác xen kẽ và xem kết quả, audit, policy và object bị mutate.

### 6.1. Test độc lập theo scope và thứ tự gọi

Ví dụ Vitest, với `QuoteService` và các type đã export từ `quote-service.ts`:

~~~ts
// quote-service.test.ts
import { describe, expect, it } from "vitest";
import {
  QuoteService,
  type QuoteAuditPort,
  type QuoteResult,
  type QuoteRequest,
} from "./quote-service";

const basket: QuoteRequest = {
  orderId: "q-1",
  tier: "vip",
  lines: [{ unitPriceCents: 10_000, quantity: 1 }],
};

describe("QuoteService: cô lập dữ liệu", () => {
  it("A → B → A vẫn giữ đúng policy của từng scope", async () => {
    const auditEntriesA: QuoteResult[] = [];
    const auditEntriesB: QuoteResult[] = [];

    const auditA: QuoteAuditPort = {
      async record(entry) {
        auditEntriesA.push(entry);
      },
    };
    const auditB: QuoteAuditPort = {
      async record(entry) {
        auditEntriesB.push(entry);
      },
    };

    const a = new QuoteService(
      { vipDiscountBps: 1_000, version: "A-v1" },
      auditA
    );
    const b = new QuoteService(
      { vipDiscountBps: 2_000, version: "B-v1" },
      auditB
    );

    const a1 = await a.quote(basket);
    const b1 = await b.quote(basket);
    const a2 = await a.quote(basket);

    expect(a1.payableCents).toBe(9_000);
    expect(b1.payableCents).toBe(8_000);
    expect(a2.payableCents).toBe(9_000);
    expect(a1.policyVersion).toBe("A-v1");
    expect(b1.policyVersion).toBe("B-v1");
    expect(a2.policyVersion).toBe("A-v1");
    expect(auditEntriesA).toHaveLength(2);
    expect(auditEntriesB).toHaveLength(1);
    expect(auditEntriesA.every(
      (entry) => entry.policyVersion === "A-v1"
    )).toBe(true);
    expect(auditEntriesB[0].policyVersion).toBe("B-v1");
  });

  it("sửa object policy đầu vào không đổi instance đã tạo", async () => {
    const mutablePolicy = {
      vipDiscountBps: 1_000,
      version: "A-v1",
    };
    const audit: QuoteAuditPort = {
      async record() {},
    };
    const a = new QuoteService(mutablePolicy, audit);

    mutablePolicy.vipDiscountBps = 2_500;
    mutablePolicy.version = "A-v2";

    const existing = await a.quote(basket);
    expect(existing.payableCents).toBe(9_000);
    expect(existing.policyVersion).toBe("A-v1");

    const updated = new QuoteService(mutablePolicy, audit);
    expect((await updated.quote(basket)).payableCents).toBe(7_500);
  });

  it("không để lỗi dữ liệu đầu vào ghi audit", async () => {
    const entries: QuoteResult[] = [];
    const audit: QuoteAuditPort = {
      async record(entry) { entries.push(entry); },
    };
    const service = new QuoteService(
      { vipDiscountBps: 1_000, version: "A-v1" },
      audit
    );

    await expect(service.quote({
      orderId: "invalid",
      tier: "vip",
      lines: [{ unitPriceCents: 100, quantity: -1 }],
    })).rejects.toThrow("Invalid quote line");

    expect(entries).toHaveLength(0);
    expect((await service.quote(basket)).payableCents).toBe(9_000);
  });
});
~~~

Kiểm tra **A → B → A** không chỉ là một test đẹp mắt. Nó nhắm trực tiếp vào một dạng lỗi của global state: A trả đúng lần đầu, B thay state chung, rồi A trả sai lần sau. Có thể chạy thêm **B → A → B** để tránh một thứ tự duy nhất vô tình che lỗi.

### 6.2. Test chống alias giữa đầu ra và audit

Với kết quả gồm trường primitive và dùng `Object.freeze`, test có thể xác nhận:

~~~ts
const records: QuoteResult[] = [];
const audit: QuoteAuditPort = {
  async record(entry) { records.push(entry); },
};
const service = new QuoteService(
  { vipDiscountBps: 1_000, version: "A-v1" },
  audit
);

const result = await service.quote(basket);
expect(result).toEqual({
  orderId: "q-1",
  subtotalCents: 10_000,
  payableCents: 9_000,
  policyVersion: "A-v1",
});
expect(records[0]).toEqual(result);
expect(records[0]).not.toBe(result);
expect(Object.isFrozen(result)).toBe(true);
~~~

`not.toBe` kiểm tra **hai object khác tham chiếu**, không phải cô lập toàn diện cho mọi kiểu dữ liệu. Với kết quả có mảng lồng hoặc đối tượng mutable, cần test những phần đó. Ngoài ra, copy ở đây phục vụ ranh giới audit–caller; không có nghĩa audit đã lưu vào database hay đáp ứng quy định bảo mật.

## 7. Kiểm chứng hành vi khi các request xen kẽ bất đồng bộ

Một lỗi Global Data khó phát hiện nhất là phụ thuộc thời điểm. Test chạy tuần tự có thể bỏ sót khi request A đang chờ I/O, B thay đổi trạng thái rồi A tiếp tục.

### 7.1. Test với cổng audit được trì hoãn

Ví dụ tiếp theo nằm trong cùng file test; sử dụng `basket`, `QuoteService` và các type đã import ở mục 6:

~~~ts
it("A chờ audit vẫn không bị lời gọi B ảnh hưởng", async () => {
  let signalAStarted!: () => void;
  let resumeA!: () => void;
  const aStarted = new Promise<void>((resolve) => {
    signalAStarted = resolve;
  });
  const gateA = new Promise<void>((resolve) => {
    resumeA = resolve;
  });

  const eventsA: string[] = [];
  const eventsB: string[] = [];

  const auditA: QuoteAuditPort = {
    async record(entry) {
      eventsA.push(entry.policyVersion);
      signalAStarted();
      await gateA; // Giả lập I/O của A chưa hoàn tất.
    },
  };
  const auditB: QuoteAuditPort = {
    async record(entry) {
      eventsB.push(entry.policyVersion);
    },
  };
  const a = new QuoteService(
    { vipDiscountBps: 1_000, version: "A-v1" },
    auditA
  );
  const b = new QuoteService(
    { vipDiscountBps: 2_000, version: "B-v1" },
    auditB
  );

  const pendingA = a.quote(basket);
  await aStarted;
  const resultB = await b.quote(basket);
  resumeA();
  const resultA = await pendingA;

  expect(resultA.payableCents).toBe(9_000);
  expect(resultB.payableCents).toBe(8_000);
  expect(eventsA).toEqual(["A-v1"]);
  expect(eventsB).toEqual(["B-v1"]);
});
~~~

Test này có một điểm đồng bộ có chủ đích (`aStarted`) và một cổng chờ (`gateA`), nên tái hiện thứ tự A bắt đầu → B hoàn tất → A tiếp tục **mà không dựa vào `setTimeout` hoặc tốc độ máy**. Khi một test tương tranh được viết dựa vào sleep ngẫu nhiên, nó có thể pass hoặc fail thất thường và khó làm bằng chứng tin cậy.

Test vẫn **không chứng minh an toàn mọi interleaving**. Với hệ thống có nhiều await, cache, giao dịch hoặc thread, cần chọn các điểm xen kẽ nhạy cảm, kiểm tra race/transaction ở tầng tương ứng và có thể thêm stress test hoặc kiểm thử mô hình.

### 7.2. Test lỗi của A không làm sai B

~~~ts
it("audit của A lỗi không làm thay đổi B", async () => {
  const auditA: QuoteAuditPort = {
    async record() { throw new Error("audit-A unavailable"); },
  };
  const eventsB: string[] = [];
  const auditB: QuoteAuditPort = {
    async record(entry) {
      eventsB.push(entry.policyVersion);
    },
  };

  const a = new QuoteService(
    { vipDiscountBps: 1_000, version: "A-v1" },
    auditA
  );
  const b = new QuoteService(
    { vipDiscountBps: 2_000, version: "B-v1" },
    auditB
  );

  await expect(a.quote(basket))
    .rejects.toThrow("audit-A unavailable");

  const resultB = await b.quote(basket);
  expect(resultB.payableCents).toBe(8_000);
  expect(eventsB).toEqual(["B-v1"]);
});
~~~

Ở đây, ta kiểm tra **failure isolation ở cấp instance và fake port**. Nó không chứng minh một database hay event bus dùng chung ở production có thể luôn cô lập lỗi. Nếu cả A và B dùng cùng hệ thống lưu trữ, lỗi hạ tầng diện rộng vẫn có thể ảnh hưởng cả hai; đó là ranh giới lỗi cần được thiết kế và quan sát riêng.

## 8. Ma trận kiểm chứng: dữ liệu, hành vi, thời điểm và phạm vi

Khi bàn giao một refactoring Global Data, nên lập ma trận minh bạch:

| Bài kiểm tra | A thực hiện | B thực hiện | Điều phải bất biến |
| --- | --- | --- | --- |
| **Độc lập cấu hình** | Tạo quote với policy A | Tạo quote với policy B | Kết quả A tiếp tục dùng version A |
| **Bản sao phòng vệ** | Tạo service từ object policy | Sửa object policy gốc | Service A giữ snapshot đã nhận |
| **Đầu ra không ghi ngược** | Nhận quote result | Caller thử sửa result | State dùng để tính lần sau không đổi |
| **Audit theo scope** | Ghi event A | Ghi event B | Log của A không tự chứa dữ liệu B |
| **Thứ tự xen kẽ** | Bắt đầu rồi chờ `await` | Hoàn tất trong lúc A chờ | A vẫn trả kết quả theo policy A |
| **Lỗi riêng lẻ** | Port A ném exception | Port B vẫn dùng được | Lỗi A không sửa dữ liệu/phụ thuộc B |
| **Nhiều lần gọi** | A → B → A | B → A → B | Không cần reset singleton giữa các lời gọi |
| **Phiên bản chính sách** | Dùng policy snapshot cũ | Công bố policy mới | Quote ghi đúng policyVersion đã dùng |
| **Đầu vào không hợp lệ** | Gửi dòng hàng âm | B gửi request hợp lệ | Lỗi A không tạo audit hoặc trạng thái sai ở B |
| **Consumer tương thích** | Caller dùng public API cũ | Core đã đổi cách lấy cấu hình | Đầu ra, lỗi và side effect cam kết không bất ngờ thay đổi |

Không phải bài nào cũng cần mọi hàng. Với bài toán **đọc dữ liệu chung bất biến**, kiểm thử mutation/tenant có thể đơn giản hơn. Với dữ liệu nhạy cảm hoặc multi-tenant, phải kết hợp kiểm thử phân quyền và phân vùng dữ liệu ở storage; riêng test service không đủ.

### 8.1. Điều kiện chấp nhận có thể viết trước refactor

Một nhóm có thể thống nhất các câu như:

1. **Cùng dữ liệu và cùng policy version** phải cho cùng kết quả báo giá.
2. Không một request nào được đổi policy dùng bởi request khác thông qua trạng thái mutable ngoài hợp đồng.
3. Audit nhận bản ghi theo **scope được xác thực**; dữ liệu A không được đọc qua API của B.
4. Thứ tự chạy A/B và việc một bên thất bại không thay đổi hành vi hợp lệ của bên còn lại.
5. Public API và hành vi được consumer cam kết tiếp tục tương thích, hoặc có kế hoạch versioning/migration rõ ràng.

Khi test được đặt theo những điều kiện này, thành công của refactoring có thể được xác minh bằng **hành vi quan sát được**, không chỉ bằng biểu đồ phụ thuộc đẹp hơn.

## 9. Đừng vô tình chỉ đổi chỗ của biến toàn cục

### 9.1. Singleton được inject vẫn có thể là global data

~~~ts
class MutablePricingConfig {
  vipDiscountBps = 1_000;
}

const sharedConfig = new MutablePricingConfig();

class PriceCalculator {
  constructor(private readonly config: MutablePricingConfig) {}

  payableCents(subtotalCents: number): number {
    return Math.round(
      subtotalCents * (10_000 - this.config.vipDiscountBps) / 10_000
    );
  }
}

const a = new PriceCalculator(sharedConfig);
const b = new PriceCalculator(sharedConfig);
sharedConfig.vipDiscountBps = 2_000;
// Cả a và b giờ cùng đọc tỷ lệ mới.
~~~

Chữ ký constructor đã chứa dependency, nhưng cả hai instance vẫn giữ **cùng object mutable**. Dependency injection giải quyết **phụ thuộc ẩn**, không tự giải quyết **quyền sở hữu và phạm vi sống**. Nếu cần snapshot ổn định, service phải nhận một giá trị bất biến hoặc sao chép dữ liệu cần thiết như ví dụ mục 5.

### 9.2. `const` và `readonly` chưa đủ

~~~ts
export const sharedSettings = {
  policy: { vipDiscountBps: 1_000 },
};

// Ở một file khác:
sharedSettings.policy.vipDiscountBps = 2_000;
~~~

`const` ngăn gán lại biến `sharedSettings`, không cấm sửa object lồng bên trong. `readonly` của TypeScript chủ yếu kiểm tra ở compile time và có thể bị đi vòng qua alias mutable, ép kiểu hoặc code JavaScript. `Object.freeze` nông cũng không tự đóng băng object lồng.

Muốn chia sẻ thật sự an toàn, cần chọn **kiểu giá trị, quyền ghi và cấu trúc ownership phù hợp**. Với object chứa `Date`, `Map`, `Set` hoặc class có trạng thái nội bộ, không nên tin rằng freeze bề mặt đủ bảo đảm bất biến.

### 9.3. Biến global chuyển sang AsyncLocalStorage không tự hết rủi ro

Các cơ chế request context như AsyncLocalStorage trong Node.js có thể giúp gắn dữ liệu theo chuỗi async khi sử dụng đúng. Tuy nhiên, chúng **không tự bảo đảm phân quyền**, không sửa được cache key thiếu tenant, và không biến một object mutable được chia sẻ bên trong context thành bất biến. Mỗi scope vẫn cần dữ liệu đúng, vòng đời rõ và test với những ranh giới async thực tế.

Nếu không thực sự cần ngữ cảnh ngầm, **truyền tường minh policy/context tới use case** có thể đơn giản hơn và dễ test hơn.

## 10. Những ranh giới cần giữ ngay cả khi loại bỏ global state

### 10.1. Cấu hình thay đổi theo thời gian

Một policy có thể cập nhật giữa hai request. Đòi hỏi **mọi request mãi mãi dùng cùng version** là sai. Điều cần xác định là **điểm chụp snapshot và tính nhất quán trong một use case**.

Ví dụ:

- Request A bắt đầu với `policyVersion = v1`, nên mọi bước tính trong A dùng v1.
- Policy mới v2 được công bố.
- Request B bắt đầu sau đó có thể dùng v2.
- A hoàn tất theo v1 và ghi version v1 vào kết quả/audit.

Nếu ứng dụng phải đổi policy ngay giữa một giao dịch theo quy định, đó là yêu cầu khác và cần hợp đồng rõ, không thể suy ra từ kỹ thuật dependency injection.

### 10.2. Cache dùng chung nhưng phải phân vùng

Một cache toàn tiến trình có thể hợp lý để giảm chi phí đọc, miễn là key chứa **đúng các chiều phân tách và tính hiệu lực**:

~~~ts
type CacheKey = Readonly<{
  tenantId: string;
  policyVersion: string;
  currency: string;
}>;

function cacheKey(key: CacheKey): string {
  // JSON.stringify tạo một cách mã hóa có cấu trúc
  // theo đúng thứ tự trường của object literal ở đây.
  return JSON.stringify([
    key.tenantId,
    key.policyVersion,
    key.currency,
  ]);
}
~~~

Đây chỉ là ví dụ khóa cho một cache policy; **không đủ** cho cache báo giá phụ thuộc đơn hàng, số lượng, hạng khách và những yếu tố khác. Cache key phải chứa mọi đầu vào liên quan hoặc cache đúng kết quả trung gian được phép tái sử dụng. Phải có expiration/invalidation, bảo vệ quyền truy cập và không trả tham chiếu mutable có thể làm hỏng entry.

### 10.3. Shared database hoặc connection pool không nên nhân bản tùy tiện

Database pool thường được chia sẻ để quản lý số kết nối. Tuy nhiên **transaction/session state, quyền tenant và dữ liệu request** phải được gắn đúng vào giao dịch và cleanup đúng cách. Nếu pool tái sử dụng kết nối có session variables, cần xác nhận chúng được reset theo hợp đồng trước khi dùng lại.

Không nên cố tạo một database riêng cho từng lời gọi chỉ để "loại global". **Cô lập trạng thái nghiệp vụ** và **tái sử dụng tài nguyên hạ tầng** là hai vấn đề khác nhau.

## 11. Giữ hợp đồng của các bên gọi khi chuyển sang dependency tường minh

Chuyển một API từ:

~~~ts
configurePricing(1_000, "A-v1");
const quote = quotePayable(request);
~~~

sang:

~~~ts
const scoped = new QuoteService(policyA, auditA);
const quote = await scoped.quote(request);
~~~

có thể **đổi chữ ký, cách trả về đồng bộ/bất đồng bộ, lỗi và thời điểm ghi audit**. Đó không còn là refactoring nội bộ hoàn toàn nếu các consumer bên ngoài được kỳ vọng giữ nguyên.

### 11.1. Phân biệt hai loại thay đổi

| Loại | Ví dụ | Cách kiểm chứng |
| --- | --- | --- |
| **Refactor nội bộ, giữ public contract** | Giữ endpoint cũ, chỉ thay cách lấy policy trong use case; adapter vẫn trả kết quả theo hợp đồng cũ | Contract tests và regression tests ở cùng entry point |
| **Đổi giao diện có chủ đích** | Cho caller cung cấp tenant context/policy thay vì sửa biến global; đồng bộ thành async | Versioning, migration, tài liệu và test từng nhóm consumer |

Không nên âm thầm biến một hàm sync thành async rồi cho rằng "chỉ sửa global state". Nếu mục tiêu là giữ API sync, core cần cung cấp phép tính sync từ policy snapshot đã có, còn bước I/O audit có thể được điều phối riêng **khi hợp đồng và chính sách lỗi cho phép**.

### 11.2. Facade tương thích có giá trị nhưng phải định nghĩa giới hạn

Trong quá trình di chuyển, có thể tạm giữ API cũ:

~~~ts
// Ví dụ chữ ký tương thích, không phải triển khai đầy đủ.
function quoteWithLegacyApi(request: QuoteRequest): number {
  // Lấy policy đã được xác định từ đúng scope của caller,
  // hoặc dùng một default chính thức cho API legacy.
  return legacyCalculator(request);
}
~~~

`legacyCalculator` ở đây là chỗ minh họa; implementation thật cần một nguồn policy có thẩm quyền và test hợp đồng. Nếu API cũ không mang tenant identity hoặc context, **không thể tự suy ra policy đúng của nhiều tenant** bằng phép đổi tên biến; cần một context được xác thực từ boundary hoặc một kế hoạch nâng phiên bản.

Giữ facade không có nghĩa giữ một global `currentTenant` mutable để "cho tiện". Nếu cách làm cũ vốn không cô lập tenant, nhóm cần **xử lý bug và thay đổi hợp đồng công khai** chứ không được tuyên bố hành vi không đổi khi đã sửa sai khác có chủ đích.

### 11.3. Kiểm thử cả những điều không được phép thay

Khi chuyển đổi, test không chỉ kỳ vọng số tiền:

- Hình dạng và phiên bản của response/API;
- Giá trị lỗi, điều kiện ném exception hoặc reject promise;
- Thứ tự ghi audit và trả kết quả;
- Thời điểm chụp policy;
- Phân vùng và bảo vệ thông tin tenant;
- Cách xử lý dữ liệu lịch sử/snapshot đã chốt;
- Độ trễ, cấp phát hoặc số lượng kết nối nếu có SLO.

Thay đổi định dạng hay chính sách có thể cần được quản lý như **thay đổi chức năng riêng**, dù cùng xuất hiện trong một kế hoạch dọn Global Data.

## 12. Quy trình refactoring và xác minh từ đầu đến cuối

~~~mermaid
flowchart TD
    A["Phát hiện Global Data mutable"] --> B["Liệt kê nơi đọc, ghi, giữ alias và phạm vi sống"]
    B --> C["Xác định caller, hợp đồng và dữ liệu cố ý chia sẻ"]
    C --> D["Viết test A-B-A, xen kẽ và lỗi"]
    D --> E{"State có cần dùng chung thật không?"}
    E -- "Có, theo hợp đồng" --> F["Thiết kế owner, phân vùng, đồng bộ và invalidation"]
    E -- "Không" --> G["Truyền dependency / snapshot đúng phạm vi"]
    F --> H["Giữ contract và cô lập dữ liệu nhạy cảm"]
    G --> H
    H --> I["Chuyển caller từng bước; giữ adapter nếu cần"]
    I --> J["Unit + integration + contract tests"]
    J --> K{"Không lẫn dữ liệu/hành vi, không đổi contract ngoài phạm vi?"}
    K -- "Có" --> L["Quan sát vận hành, chấp nhận thay đổi"]
    K -- "Không" --> M["Điều chỉnh ranh giới hoặc hoàn tác"]
~~~

**Bước 1 — Đặt tên cho state dùng chung.** Tìm biến module, singleton, cache, static field, môi trường, request holder, đối tượng được export và closure tồn tại lâu. Ghi **ai đọc, ai ghi, khi nào được tạo, khi nào hết hiệu lực**. Một biến được export dưới dạng `const` vẫn cần kiểm tra thuộc tính mutable.

**Bước 2 — Chọn ranh giới cô lập.** Phân biệt policy toàn ứng dụng, policy theo tenant, phiên bản theo request và state cục bộ lời gọi. Xác định nguồn dữ liệu được xác thực; không tin tenant ID tự do từ đầu vào không đáng tin.

**Bước 3 — Ghi hành vi hiện tại và yêu cầu đúng.** Thử A → B → A, B → A → B, chạy xen kẽ, mutate alias và tiêm lỗi. Nếu hành vi hiện tại là bug rò dữ liệu, **characterization test có thể ghi nhận lỗi**, nhưng test nghiệm thu phải phản ánh hợp đồng an toàn đã xác nhận.

**Bước 4 — Đưa state về nơi sở hữu.** Chọn tham số rõ, policy snapshot, dependency injection theo scope hoặc một service quản lý state có kiểm soát. Không chỉ đổi `globalSettings` thành `SingletonSettings.instance`.

**Bước 5 — Giữ API ở boundary khi cần.** Chuyển các caller nội bộ, giữ facade tương thích nếu có consumer ngoài phạm vi. Nếu cần đổi sync/async hoặc thêm tenant context, lập kế hoạch versioning thay vì giấu việc đổi contract.

**Bước 6 — Kiểm tra lỗi và đồng thời.** Thử lời gọi thất bại, timeout, retry và xen kẽ ở các điểm await. Với DB/cache, chạy integration tests có phân vùng thật; test với fake port chỉ kiểm chứng một phần.

**Bước 7 — Đánh giá sau thay đổi.** Xem có giảm lỗi phụ thuộc thứ tự test, giảm việc reset singleton, giảm các thay đổi dây chuyền và dễ xác định policy đúng hơn không. Đồng thời đo chi phí khởi tạo scope, memory và latency nếu đường chạy có ràng buộc.

## 13. Những bằng chứng và chỉ số nên theo dõi

| Bằng chứng/chỉ số | Cho biết điều gì? | Giới hạn |
| --- | --- | --- |
| **Số nơi ghi vào cùng state** | Có nhiều chủ thể có quyền thay đổi một nguồn dữ liệu không? | Một điểm ghi có thể vẫn sai nếu không kiểm soát quyền hoặc phiên bản |
| **Phạm vi sống của object** | Object tồn tại qua bao nhiêu request/tenant/test? | Object sống lâu không nguy hiểm nếu bất biến và có hợp đồng chia sẻ |
| **Test order dependence** | Test có phụ thuộc reset global hoặc thứ tự chạy không? | Một bộ test nhỏ không bao phủ tất cả interleaving |
| **Số lần reset singleton trong test** | Core có thể đang giữ state ẩn khó thiết lập không? | Đôi khi reset fixture là nhu cầu hợp lệ của integration test |
| **Co-change và code churn** | Thêm một policy/tenant có buộc sửa nhiều nơi không? | Cần phân tích nguyên nhân, không chỉ đếm commit |
| **Cross-tenant access trong audit/log** | Có dấu hiệu dữ liệu bị trả hoặc ghi sai scope không? | Không ghi log nhạy cảm để phục vụ chẩn đoán; cần bảo vệ dữ liệu |
| **Error propagation** | Lỗi của một scope có ảnh hưởng các scope khác không? | Hạ tầng dùng chung vẫn có điểm lỗi diện rộng hợp lệ cần quản lý |
| **Latency, CPU, memory, allocations** | Việc tạo snapshot/instance có chi phí đáng kể không? | Không suy ra tính đúng đắn cô lập từ benchmark |
| **Contract/integration tests** | Public API và boundary hoạt động theo hợp đồng không? | Không chứng minh mọi consumer và môi trường đã được kiểm thử |

Chỉ số nên dùng để **ưu tiên điều tra** và đánh giá sau refactor. Số biến global giảm từ 10 xuống 2 không tự chứng minh cô lập tốt hơn nếu hai biến còn lại là mutable registry có thể bị mọi request sửa.

## 14. Khi nào chia sẻ toàn cục vẫn là lựa chọn tốt?

### 14.1. Hằng số bất biến thực sự

~~~ts
export const BASIS_POINTS_PER_WHOLE = 10_000;
~~~

Một định nghĩa chung cho đơn vị đo hoặc công thức ổn định có thể giúp giảm Duplicate Code. Tuy nhiên, hai chính sách tình cờ cùng tỷ lệ 10% nhưng có lý do thay đổi khác nhau **không nên dùng chung một hằng policy** chỉ để xóa trùng lặp.

### 14.2. Registry đọc nhiều, ghi ít và có chủ sở hữu

Một registry chứa handler/plugin được khởi tạo lúc startup rồi khóa cấu hình có thể phù hợp. Cần kiểm tra có plugin nào được phép đăng ký sau startup, tính đồng thời khi cập nhật và cách xử lý phiên bản. Chỉ export một `Map` mutable để mọi module tự `set` không phải là kiểm soát ownership.

### 14.3. Connection pool, logger và monitoring

Đây là tài nguyên được nhiều request dùng chung theo thiết kế. Chúng có thể được inject để dễ test và thay implementation, nhưng không nhất thiết phải tạo một instance cho mỗi request. Cần bảo đảm context nhạy cảm như tenant, trace hoặc thông tin giao dịch được **gắn đúng scope**, không lưu như một mutable field "current user" trên logger/pool dùng chung.

### 14.4. Cache chia sẻ có chính sách nhất quán

Cache có thể global để tận dụng dữ liệu chung. Điều kiện quan trọng là key hợp lệ, quyền truy cập, tính hiệu lực, invalidation và dữ liệu trả ra không bị sửa ngoài ý muốn. Cô lập bằng **key và hợp đồng truy cập** có thể hiệu quả hơn việc nhân bản toàn bộ cache theo request.

## 15. Những ngộ nhận cần tránh

**"Chuyển biến global thành private static field là xong."** Sai nếu nhiều caller vẫn có thể gọi setter và thay trạng thái cùng instance.

**"Mỗi service nhận constructor parameter nên đã cô lập."** Chưa đủ nếu mọi service nhận cùng một object mutable. Kiểm tra alias, vòng đời và cách cập nhật.

**"Test tuần tự đều xanh nên không còn lỗi."** Lỗi có thể chỉ xuất hiện với thứ tự khác hoặc khi hai request xen kẽ trong lúc chờ I/O.

**"Node.js single-thread nên không có race."** Một chương trình có thể xen kẽ nhiều async task qua event loop; shared state vẫn gây hành vi phụ thuộc thời điểm. Một số môi trường còn dùng workers/processes, dẫn đến phạm vi state phức tạp hơn.

**"Cứ clone toàn bộ dữ liệu sẽ an toàn."** Deep clone có thể đắt, phá semantics của class, làm mất identity hoặc tạo snapshot không còn đồng bộ với database. Cần clone đúng đối tượng/ranh giới và vẫn phải bảo vệ quyền truy cập.

**"Để request nào cũng có cache riêng là tốt nhất."** Không luôn đúng. Với dữ liệu chung lớn, cache per request có thể gây lãng phí; cache có phân vùng, hạn hiệu lực và hợp đồng truy cập có thể phù hợp hơn.

**"Unit test tách audit A/B chứng minh không rò dữ liệu thật."** Chưa. Nó chứng minh đường inject và logic trong phạm vi fake. Với hệ thống nhiều tenant, phải kiểm tra query, quyền truy cập và cách phân vùng của database/cache thực tế.

**"Không còn Global Data nghĩa là không còn Shotgun Surgery."** Không hẳn; policy vẫn có thể bị sao chép ở nhiều lớp. Cần xem một thay đổi nghiệp vụ đi qua bao nhiêu nơi quyết định quy tắc, không chỉ biến được cất ở đâu.

## 16. Tình huống thực hành

### Tình huống A — Cấu hình locale dùng chung

Một API đặt `AppSettings.currentLocale = "vi-VN"` trước khi render hóa đơn. Request B đặt lại `"en-US"` lúc A đang chờ dữ liệu, nên A đôi khi xuất hóa đơn tiếng Anh.

**Câu hỏi:** kiểm chứng cô lập theo dữ liệu và hành vi ra sao?

**Gợi ý:** đưa locale đã xác thực vào context theo request hoặc tham số render, chụp snapshot trước các bước async. Test A(locale vi) → B(locale en) → A cùng với interleaving tại `await`. Kiểm tra cả nội dung hóa đơn và metadata locale, không chỉ việc hai đối tượng context khác nhau.

### Tình huống B — Singleton config được inject vào mọi instance

`PriceCalculator` nhận `Config` qua constructor, nhưng cả A và B đều nhận `sharedConfig`. B gọi `sharedConfig.vipDiscount = 0.2`, A bắt đầu trả giảm 20%.

**Gợi ý:** dependency injection làm phụ thuộc tường minh nhưng chưa cô lập state. Chọn một `PricingPolicy` snapshot bất biến cho từng scope, test mutate object đầu vào sau constructor, kiểm tra A → B → A. Cần định nghĩa khi nào policy mới được áp dụng cho request mới.

### Tình huống C — Audit dùng chung nhưng API chỉ trả dữ liệu "gần đây"

`getRecentQuotes()` lấy 50 bản ghi từ một mảng chung, không có tenant filter. Consumer tenant A thấy `orderId` của B.

**Gợi ý:** đây là rủi ro cô lập dữ liệu và quyền truy cập. Cần thiết kế storage/query theo tenant đã xác thực, bảo vệ authorization, có test integration với hai tenant và dữ liệu canary không nhạy cảm. Chỉ trả bản copy của mảng chưa đủ vì bản copy vẫn **chứa dữ liệu B**.

### Tình huống D — Bỏ global khiến API sync đổi thành async

Trước kia `quote(request): number` đọc tỷ lệ trong global; sau refactor developer đổi thành `async quote(request): Promise<number>` để lấy tỷ lệ từ database theo request.

**Gợi ý:** đây là thay đổi public contract, không đơn thuần là dọn global. Cân nhắc lấy snapshot policy ở composition root trước khi gọi core sync, hoặc version/migrate caller theo kế hoạch. Viết contract test cho hàm cũ và API mới, kiểm tra xử lý lỗi.

### Tình huống E — Test pass khi chạy riêng nhưng fail ngẫu nhiên

Một test thay `process.env.DISCOUNT_RATE`, test khác giả định giá trị mặc định. Cả hai dùng chung module được cache trong cùng test worker.

**Gợi ý:** core không nên đọc environment ngầm ở mọi phép tính. Parse và validate config tại setup/composition root, inject policy; test chỉ thao tác dependency riêng. Nếu vẫn cần test đọc environment, khôi phục giá trị ở cleanup, kiểm soát module cache và không chạy đồng thời các test cùng mutate process state.

### Tình huống F — Cache có tenant key nhưng vẫn trả sai

Cache key gồm `tenantId` nhưng bỏ `policyVersion`. Tenant A vừa đổi tỷ lệ, API vẫn trả báo giá được tính theo tỷ lệ cũ.

**Gợi ý:** tách biệt tenant đã giải quyết **một chiều cô lập**, nhưng chưa giải quyết **độ tươi và phiên bản**. Xác định đầu vào thực sự quyết định kết quả, bổ sung version/invalidation và test A-v1 → A-v2. Không nên chỉ thêm key mà thiếu chính sách hết hạn.

### Tình huống G — Dùng chung connection pool

Một nhóm muốn tạo pool database mới cho mỗi request vì "tránh Global Data". Trong khi đó connection pool hiện tại có quản lý transaction theo request và bảo đảm cleanup.

**Gợi ý:** giữ tài nguyên dùng chung có kiểm soát nếu test chứng minh scope giao dịch, quyền tenant và session reset đúng. Nhân bản pool có thể làm tăng kết nối, chi phí và lỗi vận hành. Xác định **trạng thái mutable nào cần cô lập**, thay vì cô lập mọi tài nguyên.

## 17. Checklist trước khi chấp nhận refactoring Global Data

- [ ] Đã xác định **tất cả nguồn state dùng chung** liên quan đến use case: module, singleton, cache, environment, callback context hoặc resource.
- [ ] Đã ghi ai **đọc, ghi, giữ tham chiếu** và phạm vi sống của state.
- [ ] Đã nêu ranh giới cô lập cần thiết: process, tenant, request, transaction, instance hay lời gọi.
- [ ] Đã phân biệt dữ liệu **cố ý chia sẻ** với dữ liệu cần bảo vệ riêng.
- [ ] Đã kiểm tra policy/config có được **chụp snapshot đúng thời điểm** và có version không.
- [ ] Đã thử test **A → B → A**, **B → A → B**, interleaving và trường hợp lỗi.
- [ ] Đã kiểm tra mutate object policy đầu vào hoặc kết quả trả về không thể sửa state ngoài hợp đồng.
- [ ] Đã xem cả **đầu ra, exception, audit, I/O, thứ tự và tác dụng phụ**, không chỉ số tiền được tính.
- [ ] Đã test quyền tenant, khóa cache và truy vấn dữ liệu ở tầng integration nếu có dữ liệu nhiều tenant.
- [ ] Đã kiểm tra API công khai còn tương thích hoặc đã có kế hoạch migration khi đổi chữ ký/sync-async.
- [ ] Đã tránh chuyển mutable global sang shared singleton được inject, hoặc tạo clone tốn kém không cần thiết.
- [ ] Đã cân nhắc CPU, memory, latency, connection count và test thực tế trước khi quyết định scope.
- [ ] Đã đối chiếu lịch sử lỗi, test order dependence, và các thay đổi dây chuyền sau refactor.

### Ghi nhớ

**Cô lập dữ liệu** là kiểm soát ai có thể đọc, sửa và giữ từng phần trạng thái; **cô lập hành vi** là bảo đảm kết quả, lỗi và tác dụng phụ của bên gọi A không bị phụ thuộc bất ngờ vào bên gọi B. Với Global Data, đừng chỉ xóa tên biến toàn cục: phải xác định **nguồn chân lý, phạm vi sống, quyền sở hữu, phiên bản và hợp đồng**. Hãy kiểm chứng bằng test xen kẽ nhiều caller, mutation, lỗi, integration và contract. Giữ dữ liệu/tài nguyên dùng chung khi chúng có cơ chế kiểm soát rõ; loại bỏ chia sẻ mutable khi nó làm tăng rủi ro khó phát hiện và chi phí bảo trì.
