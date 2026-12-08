# Tránh chuyển dữ liệu toàn cục thành một đối tượng trung tâm vẫn dùng chung mọi nơi

Một cách sửa phổ biến khi phát hiện **Global Data** là gom các biến toàn cục vào một lớp `AppContext` hoặc `GlobalState`:

~~~typescript
// Trước:
let activeTenantId = "";
let currentDiscountRateBps = 0;

// Sau:
const appContext = {
  activeTenantId: "",
  currentDiscountRateBps: 0
};
~~~

Mã nhìn có tổ chức hơn, nhưng **quyền đọc/ghi vẫn là toàn cục**. Bất kỳ nơi nào có thể truy cập `appContext` đều có thể thay thông tin của request khác. Thêm một object không tự tạo ranh giới trách nhiệm, không thay đổi vòng đời của trạng thái, cũng không loại bỏ phụ thuộc ẩn.

Đây là trọng tâm của bài **“Tránh chuyển dữ liệu toàn cục thành một đối tượng trung tâm vẫn dùng chung mọi nơi”**, thuộc chương **Dữ liệu toàn cục** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Ta sẽ học cách nhận ra biến toàn cục được **ngụy trang thành context/service locator**, kiểm chứng tác hại bằng luồng chạy và test, rồi phân phối dữ liệu hoặc dependency theo **đúng phạm vi sử dụng và lý do thay đổi**. Cách tiếp cận này cũng giúp chẩn đoán các smell **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery** dựa vào bằng chứng thay vì sửa mã máy móc.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao chuyển các biến toàn cục sang một **singleton object** không nhất thiết xử lý smell Global Data.
- Phân biệt **phạm vi nhìn thấy (visibility)**, **quyền ghi**, **vòng đời (lifetime)** và **chủ sở hữu trạng thái (ownership)**.
- Nhận diện các biến thể: module-level mutable state, static field, singleton, service locator, mutable context bag và dependency container bị gọi từ mọi lớp.
- Phân biệt **immutable configuration**, **tài nguyên stateless dùng chung**, **request-scoped data** và **trạng thái nghiệp vụ cần persistence**.
- Phát hiện rủi ro request A đọc nhầm tenant B do xử lý bất đồng bộ và việc dùng trạng thái process-wide.
- Đề xuất refactoring với **explicit parameters**, **narrow interfaces**, **dependency injection**, **value object** hoặc **composition root** phù hợp.
- Viết test chứng minh request không can thiệp nhau, dependency không bị che giấu, và hành vi hiện tại được giữ khi đổi cấu trúc.
- Kiểm tra tác động của refactoring tới worker, job, cache, authentication, rollback, deployment và consumer ngoài module.

## 2. Global Data không chỉ là biến nằm ngoài hàm

Một biến toàn cục dễ nhận ra:

~~~typescript
let currentCurrency = "VND";

export function setCurrency(value: string): void {
  currentCurrency = value;
}

export function formatPrice(amount: number): string {
  // Nơi gọi không truyền currency nhưng kết quả phụ thuộc
  // vào một giá trị có thể bị nơi khác thay đổi.
  return amount + " " + currentCurrency;
}
~~~

Hàm `formatPrice` có vẻ chỉ cần `amount`, nhưng kết quả còn phụ thuộc **lịch sử lời gọi `setCurrency` ở bất kỳ nơi nào khác**. Unit test có thể xanh khi chạy riêng nhưng thất bại khi chạy sau test đổi currency.

Điều đáng chẩn đoán không phải vị trí khai báo đơn thuần. Hãy xem bốn câu hỏi:

| Câu hỏi | Ví dụ cần điều tra | Ý nghĩa thiết kế |
| --- | --- | --- |
| **Ai nhìn thấy?** | Mọi module có thể import `appContext` | Bề mặt phụ thuộc rộng |
| **Ai được ghi?** | Bất kỳ caller nào cũng gọi `setActiveTenant` | Bất biến có thể bị phá |
| **Giá trị sống bao lâu?** | Process sống nhiều ngày; request chỉ vài giây | Dễ giữ trạng thái sai vòng đời |
| **Ai sở hữu quy tắc?** | Pricing, checkout và notification cùng sửa `AppContext` | Không rõ trách nhiệm thay đổi |

Một giá trị được đọc từ nhiều nơi **không tự xấu**. Ví dụ hằng số toán học hoặc cấu hình bất biến theo process có thể được dùng chung hợp lý. Smell mạnh hơn xuất hiện khi **dữ liệu mutable hoặc dependency có vòng đời khác nhau bị tập trung thành một không gian dùng chung** và caller không thể nhìn thấy sự phụ thuộc của mình qua hợp đồng.

### 2.1. Ba kiểu phụ thuộc cần phân biệt

- **Phụ thuộc dữ liệu:** hàm cần `tenantId`, tiền tệ, múi giờ hoặc thông số giá cho lần gọi hiện tại.
- **Phụ thuộc năng lực:** hàm cần một `DiscountPolicy` hoặc `OrderRepository` thực hiện thao tác.
- **Phụ thuộc trạng thái chia sẻ:** nhiều thành phần đọc/ghi cùng biến `activeTenantId` hoặc `currentOrder`.

Gom cả ba vào `AppContext` dễ tạo cảm giác “chỉ truyền một tham số” nhưng xóa mất ranh giới ý nghĩa. Một service không nên tự nhận quyền truy cập repository, secret, request identity và settings của toàn ứng dụng nếu nó chỉ cần đọc một chính sách giảm giá.

## 3. Ca nghiên cứu: báo giá đa tenant trên một server

Giả sử nền tảng thương mại điện tử phục vụ nhiều cửa hàng/tenant trong cùng một tiến trình Node.js. Mỗi tenant có mức giảm giá riêng trong một ví dụ giả định:

| Tenant | Mức giảm | Tổng giỏ | Giảm đúng | Thành tiền đúng |
| --- | ---: | ---: | ---: | ---: |
| `shop-A` | 5% | 100.000 VND | 5.000 VND | 95.000 VND |
| `shop-B` | 20% | 100.000 VND | 20.000 VND | 80.000 VND |

Để dễ tính, ví dụ sử dụng **basis points (bps)**: 10.000 bps = 100%; `500` bps = 5%, `2_000` bps = 20%. Tổng tiền được giả định là số nguyên VND, có giới hạn an toàn; ví dụ không mô phỏng toàn bộ chính sách định giá thật.

### 3.1. Thiết kế đầu tiên: biến global

~~~typescript
let activeTenantId: string | null = null;

const discountRatesBps: Record<string, number> = {
  "shop-A": 500,
  "shop-B": 2_000
};

async function previewPriceVnd(
  subtotalVnd: number,
  loadCart: () => Promise<void>
): Promise<number> {
  await loadCart();

  if (activeTenantId === null) {
    throw new Error("Missing active tenant");
  }

  const rateBps = discountRatesBps[activeTenantId] ?? 0;
  const discountVnd = Math.floor(
    (subtotalVnd * rateBps) / 10_000
  );

  return subtotalVnd - discountVnd;
}

async function handleRequest(
  tenantId: string,
  subtotalVnd: number,
  loadCart: () => Promise<void>
): Promise<number> {
  activeTenantId = tenantId;
  return previewPriceVnd(subtotalVnd, loadCart);
}
~~~

Vấn đề: `activeTenantId` có **vòng đời của process** nhưng đại diện **danh tính của request**. Mỗi request mới có thể ghi lại biến đó. Sau `await loadCart()`, một request đã bị tạm dừng có thể tiếp tục trong lúc tenant khác đã thay biến global.

### 3.2. Thay biến bằng AppContext nhưng vẫn lỗi

Một refactoring hình thức:

~~~typescript
class AppContext {
  currentTenantId: string | null = null;

  readonly discountRatesBps: Readonly<Record<string, number>> = {
    "shop-A": 500,
    "shop-B": 2_000
  };

  rateForCurrentTenant(): number {
    if (this.currentTenantId === null) {
      throw new Error("Missing tenant");
    }
    return this.discountRatesBps[this.currentTenantId] ?? 0;
  }
}

export const appContext = new AppContext();

async function previewPriceVnd(
  subtotalVnd: number,
  loadCart: () => Promise<void>
): Promise<number> {
  await loadCart();
  const rateBps = appContext.rateForCurrentTenant();

  return subtotalVnd
    - Math.floor((subtotalVnd * rateBps) / 10_000);
}
~~~

Dù `AppContext` có tên và method, nó vẫn là **một instance process-wide với trường `currentTenantId` có thể thay đổi**. Nếu request A và B cùng dùng, bug ở phần trước không biến mất. Thậm chí nó khó nhận ra hơn vì quyền ghi được ẩn sau một object có vẻ “chuẩn kiến trúc”.

**Kết luận chẩn đoán:** Việc tập trung biến vào một class chỉ thay đổi **cách tổ chức cú pháp**; không tự sửa **scope, ownership hay quyền chia sẻ trạng thái**.

## 4. Chứng minh bằng lịch thực thi bất đồng bộ

JavaScript chạy callback theo event loop, nhưng điều đó **không** có nghĩa hai request bất đồng bộ sẽ không làm ảnh hưởng cùng biến. Sau mỗi `await`, code có thể tiếp tục khi những request khác đã chạy và ghi trạng thái.

Một lịch minh họa:

~~~text
T0  Request A: appContext.currentTenantId = "shop-A"
T1  Request A: await loadCartA()       → tạm dừng
T2  Request B: appContext.currentTenantId = "shop-B"
T3  Request B: await loadCartB()       → tạm dừng
T4  loadCartB xong → B đọc "shop-B" → trả 80.000 VND
T5  loadCartA xong → A đọc "shop-B" → trả 80.000 VND
                                  (đúng phải 95.000 VND)
~~~

### 4.1. Một test tái hiện lỗi một cách chủ động

Ta có thể dùng hai Promise được điều khiển để chứng minh lỗi mà không dựa vào timing may rủi:

~~~typescript
function makeGate() {
  let open!: () => void;
  const wait = new Promise<void>(resolve => {
    open = resolve;
  });
  return { wait, open };
}

it("reveals request state leaking through a singleton", async () => {
  const gateA = makeGate();
  const gateB = makeGate();

  appContext.currentTenantId = "shop-A";
  const pendingA = previewPriceVnd(
    100_000,
    () => gateA.wait
  );

  appContext.currentTenantId = "shop-B";
  const pendingB = previewPriceVnd(
    100_000,
    () => gateB.wait
  );

  gateB.open();
  expect(await pendingB).toBe(80_000);

  gateA.open();
  // Đây là hành vi lỗi được chủ động chứng minh của mã cũ.
  expect(await pendingA).toBe(80_000);
  // Với hợp đồng đúng của shop-A, kết quả cần là 95_000.
});
~~~

Test này cố ý xác nhận **bug của thiết kế cũ** để minh họa. Khi chuyển sang thiết kế mới, test mong muốn phải kiểm tra request A nhận **95.000 VND** và B nhận **80.000 VND**. Không nên giữ assertion sai `80_000` như một hợp đồng nghiệp vụ sau khi sửa lỗi.

Đây không phải data race theo nghĩa nhiều CPU thread ghi đồng thời; đây là **interleaving của các request bất đồng bộ** chia sẻ cùng state. Trong môi trường nhiều thread/process, vấn đề có thể còn phức tạp hơn với các nguồn trạng thái chung khác.

### 4.2. Rủi ro còn lớn hơn phép tính sai

Nếu một biến global giữ `currentUserId`, `tenantId`, `authorizationScope` hoặc `currentAccount`, rò rỉ trạng thái có thể dẫn tới **đọc hoặc ghi sai dữ liệu của tenant khác**, không chỉ giảm giá sai. Vì vậy, không dùng singleton mutable làm nguồn danh tính/ủy quyền của một request.

Việc sửa cấu trúc chưa đủ để chứng minh an toàn bảo mật: vẫn cần xác minh danh tính request tại boundary, kiểm tra quyền truy cập trong query/write và ràng buộc tenant trong persistence.

## 5. Một object trung tâm có thể là “global trá hình”

Không chỉ có mutable singleton. Một `AppContext` được truyền khắp mọi lớp cũng có thể tạo smell nếu nó là **túi mọi thứ**:

~~~typescript
type EverythingContext = {
  tenantId: string;
  actorId: string;
  currentOrderId?: string;
  locale: string;
  featureFlags: Record<string, boolean>;
  db: DatabaseClient;
  mailer: Mailer;
  paymentGateway: PaymentGateway;
  discountPolicy: DiscountPolicy;
  logger: Logger;
  cache: Cache;
  clock: Clock;
};
~~~

Giả sử một hàm chỉ cần tenant và discount policy:

~~~typescript
async function quoteCheckout(
  ctx: EverythingContext,
  subtotalVnd: number
): Promise<number> {
  const rateBps = await ctx.discountPolicy.rateBpsFor(ctx.tenantId);
  return subtotalVnd
    - Math.floor((subtotalVnd * rateBps) / 10_000);
}
~~~

Hàm giờ có **một tham số object** nhưng được cấp quyền truy cập nhiều năng lực không cần thiết. Chỉ cần thêm `ctx.db` hay `ctx.mailer` vào implementation là hàm có thể làm nhiều việc hơn mà chữ ký không đổi. Test phải xây object lớn với nhiều fake hoặc dùng fixture khó kiểm soát.

Vì vậy, có hai vấn đề khác nhau:

1. **Shared mutable singleton:** nguy cơ lẫn state giữa request, job, test hoặc người dùng.
2. **Broad context/service locator:** phụ thuộc ẩn và bề mặt quyền hạn lớn, ngay cả khi object riêng cho từng request.

Chuyển từ dạng 1 sang dạng 2 có thể giảm rủi ro interleaving nếu context thật sự request-scoped, nhưng **chưa đủ** để giảm coupling và làm rõ trách nhiệm nếu mọi nơi vẫn nhận toàn bộ context.

### 5.1. “Central object” không phải lúc nào cũng sai

Một **composition root** nơi lắp ráp dependency, một ứng dụng ghi rõ cấu hình bất biến hoặc một context nhỏ, request-scoped phục vụ đúng một use case có thể hợp lý. Điều cần tránh là **một nguồn dữ liệu/năng lực trung tâm không có ranh giới**, bị import hoặc truyền qua mọi tầng mà không biết thành phần nào cần gì.

### 5.2. Đừng nhầm đổi tên với thay đổi thiết kế

| Thay đổi | Có thật sự giảm rủi ro? |
| --- | --- |
| `globalTenantId` → `appContext.tenantId` | **Không**, nếu vẫn là process-wide mutable |
| `AppContext.get("db")` thay `globalDb` | Có thể chỉ tạo service locator khó truy vết |
| Truyền nguyên `EverythingContext` vào mọi function | Có thể làm phụ thuộc lan rộng hơn |
| Tạo `RequestContext` riêng cho từng request và chỉ truyền dữ liệu liên quan | Có thể giảm lẫn state, nếu không bị giữ lại lâu hơn request |
| Inject `DiscountPolicy` vào use case có interface hẹp | Làm dependency được khai báo rõ |
| Xác thực tenant tại boundary và truyền `tenantId` qua tham số | Giảm phụ thuộc vào “active tenant” vô danh |
| Dùng immutable config theo process | Có thể phù hợp nếu thực sự không chứa dữ liệu theo request |

## 6. Sửa từ đúng gốc: trạng thái nào có vòng đời nào?

Một ứng dụng thường có nhiều loại state khác nhau. Không nên đặt mọi thứ vào cùng một object chỉ vì chúng đều cần truy cập.

| Dữ liệu hoặc năng lực | Vòng đời phù hợp thường gặp | Quy tắc quan trọng |
| --- | --- | --- |
| Hằng số `MAX_CART_ITEMS` | Code/process | Nếu là policy thay đổi theo tenant, hằng số chung có thể không đủ |
| Cấu hình khởi động bất biến | Process/deployment | Không tự giữ `currentUser` trong config |
| Kết nối/pool database | Process | Pool quản lý kết nối đồng thời; không giữ current tenant bên trong |
| Stateless pricing policy | Component/process | Nhận dữ liệu dùng cho lần tính từ lời gọi |
| Identity đã xác thực | Request | Không ghi vào process-wide singleton |
| Tenant và quyền truy cập | Request / operation | Có nguồn xác thực; persistence phải ràng buộc đúng tenant |
| Giỏ hàng đang chỉnh | Session/persistence tùy thiết kế | Có identity, version và kiểm soát đồng thời |
| Transaction / unit of work | Một nghiệp vụ hoặc transaction | Không chia sẻ qua request khác |
| Cache có khóa tenant | Process/distributed cache | Key, TTL và invalidation phải chứa đủ chiều dữ liệu |
| Bộ đếm/metric | Process hoặc hệ giám sát | Không dùng nhầm làm trạng thái nghiệp vụ |
| Snapshot báo giá đã chốt | Persistence theo đơn | Không dựa vào biến `lastQuote` global |
| Locale/timezone hiển thị | Request / người dùng / tenant tùy contract | Không dùng biến `currentLocale` toàn process |

Phân loại này có tính gợi ý, không phải luật mọi hệ thống. Ví dụ một ứng dụng desktop một người dùng có thể giữ settings mutable ở phạm vi ứng dụng, nhưng vẫn cần xác định nơi sở hữu và khả năng thay đổi. Cùng một tên như `session` có thể có ý nghĩa hoàn toàn khác giữa trình duyệt, server và database.

### 6.1. Vòng đời sai là nguồn bug đặc biệt khó phát hiện

Một đối tượng được tạo **một lần khi server khởi động** không phù hợp để chứa `currentTenantId` hoặc `currentCartId`. Dù dùng `private` và có getter/setter, state vẫn bị chia sẻ giữa nhiều người dùng.

Ngược lại, tạo một database pool mới cho từng request chỉ để “không dùng global” thường gây lãng phí tài nguyên. **Dữ liệu theo request và tài nguyên thread-safe dùng chung phải được phân biệt.**

## 7. Thiết kế thay thế: dependency rõ và dữ liệu riêng của từng yêu cầu

Ta có thể giữ `DiscountPolicy` như một **năng lực được inject** và truyền `tenantId` cùng subtotal như **dữ liệu của lần gọi**.

~~~typescript
type PricingFacts = Readonly<{
  tenantId: string;
  subtotalVnd: number;
}>;

type Quote = Readonly<{
  tenantId: string;
  subtotalVnd: number;
  discountVnd: number;
  payableVnd: number;
}>;

interface DiscountPolicy {
  rateBpsFor(tenantId: string): Promise<number>;
}

class QuoteUseCase {
  constructor(private readonly discounts: DiscountPolicy) {}

  async preview(facts: PricingFacts): Promise<Quote> {
    if (
      !Number.isSafeInteger(facts.subtotalVnd) ||
      facts.subtotalVnd < 0
    ) {
      throw new Error("Invalid subtotal");
    }

    const rateBps = await this.discounts.rateBpsFor(facts.tenantId);
    if (
      !Number.isInteger(rateBps) ||
      rateBps < 0 ||
      rateBps > 10_000
    ) {
      throw new Error("Invalid discount rate");
    }

    const scaled = facts.subtotalVnd * rateBps;
    if (!Number.isSafeInteger(scaled)) {
      throw new Error("Subtotal out of supported range");
    }

    const discountVnd = Math.floor(scaled / 10_000);
    return {
      tenantId: facts.tenantId,
      subtotalVnd: facts.subtotalVnd,
      discountVnd,
      payableVnd: facts.subtotalVnd - discountVnd
    };
  }
}
~~~

Trong ví dụ này:

- `QuoteUseCase` không biết đến `AppContext`, `activeTenantId` hay mọi service khác.
- `DiscountPolicy` là **dependency được công khai qua constructor**.
- `tenantId` và `subtotalVnd` thuộc **input của từng lần gọi**, không được ghi lên singleton.
- Sau `await`, `facts.tenantId` của request A vẫn thuộc object A; request B không thể ghi đè biến process-wide của A.
- `PricingFacts` nhỏ và có ý nghĩa với use case, không biến thành túi chứa repository, logger và thông tin riêng tư.

Vẫn cần kiểm tra giá trị `tenantId` ở ranh giới xác thực: không lấy bất kỳ string do client gửi rồi tin rằng caller có quyền xem báo giá cho tenant đó. Tính an toàn của tenant không được bảo đảm chỉ vì mã dùng dependency injection.

### 7.1. Adapter cho chính sách giảm giá

~~~typescript
class InMemoryDiscountPolicy implements DiscountPolicy {
  private readonly rates = new Map<string, number>([
    ["shop-A", 500],
    ["shop-B", 2_000]
  ]);

  async rateBpsFor(tenantId: string): Promise<number> {
    return this.rates.get(tenantId) ?? 0;
  }
}
~~~

Đây là adapter giả định để test/học. Ở hệ thống thật, rate có thể lấy từ database hoặc dịch vụ định giá, có phiên bản và thời điểm hiệu lực. Quan trọng là nó **trả policy theo `tenantId` được truyền vào**, không đọc “tenant đang hoạt động” từ trạng thái chia sẻ.

### 7.2. Composition root để lắp ráp dependency

~~~typescript
function createQuoteUseCase(): QuoteUseCase {
  const discounts: DiscountPolicy = new InMemoryDiscountPolicy();
  return new QuoteUseCase(discounts);
}

// Minh họa tại nơi khởi tạo ứng dụng:
const quoteUseCase = createQuoteUseCase();
~~~

Một `QuoteUseCase` **không giữ trạng thái request** có thể được tái sử dụng an toàn cho nhiều lời gọi, miễn các dependency cũng đáp ứng hợp đồng tương ứng. Đây khác với việc tạo `AppContext` để lưu `currentTenantId` và cho mọi request thay đổi nó.

**Composition root** là nơi khai báo và lắp ráp đồ thị dependency, thường nằm ở entry point/khởi động ứng dụng. Nó có thể biết nhiều implementation, nhưng các lớp nghiệp vụ không nên import container rồi tự tìm dependency mỗi khi cần.

### 7.3. Luồng sau khi đổi thiết kế

~~~mermaid
flowchart TB
    A["HTTP request A"] --> AA["Auth + tenant boundary A"]
    B["HTTP request B"] --> BB["Auth + tenant boundary B"]
    AA --> FA["PricingFacts A<br/>tenantId = shop-A"]
    BB --> FB["PricingFacts B<br/>tenantId = shop-B"]
    FA --> Q["QuoteUseCase"]
    FB --> Q
    Q --> DP["DiscountPolicy<br/>rateBpsFor(tenantId)"]
    DP --> DR["Discount reader"]
    Q --> QA["Quote A: 95.000 VND"]
    Q --> QB["Quote B: 80.000 VND"]
~~~

Hai kết quả được ghi để minh họa với cùng subtotal 100.000 VND và hai policy đã nêu. Chúng **không phụ thuộc vào thứ tự hai request được lập lịch**. Sơ đồ thể hiện một use case có thể nhận nhiều lời gọi, không có trường “current tenant” nào bị cập nhật trên use case.

## 8. Context nhỏ, có phạm vi rõ, vẫn có thể hợp lý

Không nên diễn giải bài thành “không được sử dụng bất kỳ object nào tên Context”.

Một context được thiết kế đúng có thể là:

~~~typescript
type AuthenticatedRequestContext = Readonly<{
  tenantId: string;
  actorId: string;
  correlationId: string;
}>;

async function previewCheckout(
  request: AuthenticatedRequestContext,
  subtotalVnd: number,
  quotes: QuoteUseCase
): Promise<Quote> {
  // Quyền tenant phải được xác nhận bởi auth boundary.
  return quotes.preview({
    tenantId: request.tenantId,
    subtotalVnd
  });
}
~~~

Trường `actorId` và `correlationId` có thể cần ở một số luồng; không có nghĩa `QuoteUseCase` cũng phải nhận chúng nếu không sử dụng. Context này có thể được tạo riêng cho request sau xác thực, nhưng không được lưu vào biến mutable toàn process hoặc cache dùng chung.

### 8.1. Một context có giới hạn rõ

Một object nhỏ hữu ích khi nó biểu diễn **một khái niệm trọn vẹn**:

- `AuthenticatedActor`: danh tính và quyền đã được chứng thực theo contract.
- `PricingFacts`: các dữ liệu cần tính một báo giá.
- `TransactionContext`: đơn vị giao dịch được truyền trong một phạm vi rõ, không sống quá vòng đời transaction.
- `TraceContext`: thông tin tương quan kỹ thuật, cần tránh mang quyền ghi nghiệp vụ.

Một **Context** trở thành dấu hiệu đáng ngờ khi:

- Có hàng chục trường không liên quan và nhiều trường tùy chọn.
- Chứa cả request data lẫn database client, secrets, gateways và mutable cache.
- Được import như singleton hoặc truy xuất động từ mọi module.
- Caller phải dựng đủ object lớn dù chỉ dùng một giá trị.
- Đổi trách nhiệm của một luồng khiến nhiều thành phần không liên quan phải đổi context.

### 8.2. Passing a giant context không nhất thiết tốt hơn importing a global

~~~typescript
// Thay đổi hình thức, vẫn cấp quyền truy cập toàn bộ application.
function calculateShipping(ctx: EverythingContext): number {
  return ctx.featureFlags["freeShipping"]
    ? 0
    : 25_000;
}
~~~

Hàm này không phụ thuộc vào tất cả trường ngay lúc viết, nhưng **chữ ký không giới hạn năng lực** mà implementation có thể dùng sau này. Một interface hẹp như `ShippingPolicy` hoặc input chỉ chứa những facts cần thiết giúp reviewer nhận ra phụ thuộc mới khi nó được bổ sung.

## 9. Service Locator: tên khác, phụ thuộc vẫn ẩn

Một cách “gom global” thường gặp là biến các import toàn cục thành một container truy cập ở mọi nơi:

~~~typescript
class ServiceLocator {
  private static services = new Map<string, unknown>();

  static get<T>(name: string): T {
    const value = this.services.get(name);
    if (!value) {
      throw new Error("Missing service: " + name);
    }
    return value as T;
  }

  static register(name: string, value: unknown): void {
    this.services.set(name, value);
  }
}

class CheckoutService {
  async checkout(): Promise<void> {
    const payments = ServiceLocator.get<PaymentGateway>("payments");
    await payments.capture();
  }
}
~~~

`CheckoutService` không khai báo `PaymentGateway` ở constructor hoặc tham số, nhưng lại phụ thuộc vào nó. Lỗi thiếu service có thể chỉ xuất hiện khi runtime gọi đến. Test phải biết đăng ký global name `"payments"` trước khi chạy.

**Đây là Service Locator**, khác với **Dependency Injection** theo nghĩa dependency được cung cấp rõ từ bên ngoài. Một DI container có thể hợp lý ở composition root để tạo object; việc domain service tự mở container ở mọi method lại tái tạo **phụ thuộc ẩn**.

### 9.1. So sánh trước và sau

~~~typescript
class CheckoutService {
  constructor(private readonly payments: PaymentGateway) {}

  async checkout(): Promise<void> {
    await this.payments.capture();
  }
}
~~~

Ví dụ chỉ tập trung vào sự khai báo dependency; `capture()` trong hệ thống thật cần thông tin lệnh thanh toán, quyền truy cập, idempotency, hợp đồng kết quả và xử lý lỗi. Đổi Service Locator thành constructor injection **không tự giải quyết** nghiệp vụ thanh toán, nhưng làm khả năng cần thiết được nhìn thấy trong hợp đồng.

### 9.2. Đừng nhầm một adapter factory với service locator toàn cục

Một factory tạo implementation tại điểm cấu hình rồi truyền vào service không giống việc mọi lớp gọi `ServiceLocator.get(...)`. Câu hỏi chính là: **ai biết tên container và ai có quyền truy xuất những service không thuộc trách nhiệm của mình?**

## 10. Quyền truy cập quan trọng không kém sự thay đổi trạng thái

Một `EverythingContext` thường chứa:

~~~typescript
type InsecureContext = {
  currentUserId: string;
  tenantId: string;
  db: DatabaseClient;
  adminToken: string;
  paymentGateway: PaymentGateway;
  emailSender: EmailSender;
};
~~~

Hàm chỉ cần định dạng báo giá mà nhận context trên có thể chạm **adminToken** hoặc gửi email ngoài ý định. Ngay cả khi các trường `readonly`, quyền truy cập vẫn quá rộng.

Có thể áp dụng nguyên tắc **least privilege** ở thiết kế interface:

- Hàm cần **đọc policy** → chỉ nhận `DiscountPolicy` có phương thức cần thiết.
- Hàm cần **ghi đơn** → nhận port hẹp như `OrderWriter`.
- Hàm chỉ cần tính thuần → truyền số tiền và chính sách đã chuẩn hóa, không truyền database.
- Luồng cần quyền của người dùng → nhận thông tin đã xác thực theo hợp đồng và kiểm tra authorization tại ranh giới.

Việc giảm bề mặt quyền **không tự chứng minh bảo mật đầy đủ**. Cần kiểm tra dữ liệu đầu vào, tenant isolation, chính sách quyền, query scoping và rủi ro lộ thông tin khi lưu cache hay log.

## 11. Vấn đề cache khi dùng chung cho nhiều tenant

Không chỉ `currentTenantId` mới nguy hiểm. Một cache process-wide cũng có thể lẫn dữ liệu nếu khóa cache bỏ qua các chiều ảnh hưởng kết quả.

### 11.1. Cache khóa sai

~~~typescript
const quoteCache = new Map<number, number>();

function cachedPayableVnd(
  subtotalVnd: number,
  calculate: () => number
): number {
  const cached = quoteCache.get(subtotalVnd);
  if (cached !== undefined) {
    return cached;
  }
  const payableVnd = calculate();
  quoteCache.set(subtotalVnd, payableVnd);
  return payableVnd;
}
~~~

Nếu tenant A với tổng 100.000 VND có giá 95.000 VND, cache theo subtotal sẽ trả **95.000 VND** cho tenant B dù chính sách B phải là 80.000 VND. Việc đưa cache vào `AppContext.cache` không giúp gì: **cùng cách khóa sai sẽ có cùng bug**.

### 11.2. Khóa cache phải phản ánh hợp đồng dữ liệu

Một khóa hợp lý hơn có thể bao gồm:

- `tenantId`.
- Giỏ hàng/snapshot đầu vào thực sự ảnh hưởng giá.
- Phiên bản policy hoặc thời điểm hiệu lực.
- Loại tiền, thị trường, nhóm người dùng nếu các yếu tố đó ảnh hưởng kết quả.
- TTL/invalidation được chọn theo mức độ thay đổi dữ liệu.

Không có một khóa chung cho mọi use case. Nếu báo giá dựa vào khuyến mãi theo người dùng, key chỉ gồm tenant và subtotal vẫn sai. Cần xem chính xác dependency của phép tính, đồng thời tránh lưu dữ liệu nhạy cảm nguyên văn trong cache key/log.

### 11.3. Cache chia sẻ có thể hợp lệ

Một cache dùng chung process có thể hợp lý khi **thread-safe**, cách cô lập tenant đúng, không lộ state qua reference và có chính sách invalidation phù hợp. Smell không nằm ở việc có cache toàn cục, mà ở việc cache trở thành **nguồn trạng thái mơ hồ** hoặc làm kết quả một request phụ thuộc lịch sử của request khác theo cách không được định nghĩa.

## 12. Immutable configuration và singleton stateless: ngoại lệ có điều kiện

Không phải mọi dữ liệu ở phạm vi process đều cần truyền qua mọi hàm.

### 12.1. Hằng số và cấu hình không đổi

~~~typescript
const MAX_CART_LINES = 100;

const serverConfig: Readonly<{
  serviceName: string;
  defaultCurrency: "VND";
}> = Object.freeze({
  serviceName: "checkout",
  defaultCurrency: "VND"
});
~~~

Nếu `MAX_CART_LINES` đúng là giới hạn cố định của ứng dụng và `serverConfig` không thay đổi sau khởi động, việc dùng chung có thể hợp lý. Nhưng đừng lấy `defaultCurrency` để ghi đè currency thực của mọi request nếu ứng dụng hỗ trợ nhiều đồng tiền.

**`Readonly` và `Object.freeze` là bảo vệ nông.** Với object có cấu trúc lồng nhau, cần xem liệu các object con còn mutable không. Ngoài ra, cấu hình có thể thay giữa các deployment; test vẫn cần khả năng cung cấp giá trị cấu hình thay thế khi cần.

### 12.2. Stateless singleton có thể dùng chung

Một `TaxRateFormatter` không lưu current user hoặc trạng thái của từng lời gọi có thể được dùng lại. Một database connection pool cũng thường có vòng đời process nhưng quản lý tài nguyên đồng thời qua cơ chế riêng.

Không nên áp nguyên tắc “không global” thành “tạo database pool mới cho mỗi request”. Phân biệt:

- **Service dùng chung nhưng không giữ request state**: có thể hợp lý.
- **Một instance giữ mutable data của từng request**: dễ sai vòng đời.
- **Một resource manager có state nội bộ được quản lý**: có thể cần thiết, nhưng phải thread-safe và có hợp đồng rõ.

### 12.3. Mutable configuration cần một chủ sở hữu rõ

Feature flag hoặc tỷ giá có thể cập nhật trong lúc process chạy. Khi đó cần xác định **nguồn dữ liệu, phiên bản, tính nhất quán, cache và thời điểm áp dụng**. Không giải quyết bằng cách cho mọi lớp tự gán `appContext.featureFlags`. Một `FeatureFlagReader` hoặc service cấu hình có hợp đồng rõ có thể phù hợp hơn.

## 13. AsyncLocalStorage và “ambient context”: tiện lợi không đồng nghĩa không có phụ thuộc

Trong Node.js, những cơ chế như `AsyncLocalStorage` có thể giữ thông tin liên quan đến luồng bất đồng bộ, thường được dùng cho tracing, correlation ID hoặc logging. Chúng giúp tránh truyền thủ công một số metadata ở mỗi lời gọi.

Tuy nhiên:

- Code đọc ambient context vẫn có **phụ thuộc không thể nhìn thấy qua chữ ký**.
- Cần có vòng đời request chính xác và kiểm chứng propagation qua các async boundary.
- Không dùng ambient data chưa xác thực làm nguồn duy nhất cho authorization hoặc tenant scoping.
- Job và sự kiện chạy ngoài HTTP request có thể **không có** ambient context.
- Test phải chủ động tạo scope; không giả định state từ test trước được giữ đúng.

Vì vậy, có thể cân nhắc ambient context cho **tracing/logging metadata** theo nhu cầu thực, nhưng nghiệp vụ quan trọng như **tenant identity, amount và quyền sửa dữ liệu** thường nên được đưa vào hợp đồng rõ ràng hoặc được ràng buộc qua một boundary đã xác thực.

Một API tiện dụng không thay thế khả năng suy luận về trách nhiệm.

## 14. Request scope không tự bảo đảm context nhỏ hoặc an toàn

Giả sử framework tạo một instance `RequestContext` mới cho từng HTTP request. Điều đó có thể tránh việc request A ghi đè `tenantId` của request B như ví dụ process-wide.

Nhưng nếu object chứa cả `db`, `mailer`, `paymentGateway` và `adminToken` rồi được truyền tới mọi hàm, hai vấn đề vẫn còn:

1. **Coupling rộng:** caller phụ thuộc vào object có quá nhiều năng lực.
2. **Rò vòng đời:** một callback, queue job hoặc timer có thể giữ lại tham chiếu đến context sau khi request kết thúc.

### 14.1. Không giữ request context qua job bất đồng bộ không có hợp đồng

Ví dụ nguy hiểm về mặt thiết kế:

~~~typescript
function scheduleReceiptEmail(
  ctx: EverythingContext,
  orderId: string
): void {
  backgroundQueue.enqueue(async () => {
    // Callback có thể chạy sau khi request kết thúc.
    await ctx.mailer.sendReceipt(
      ctx.actorId,
      orderId
    );
  });
}
~~~

Đoạn này minh họa nguy cơ; `backgroundQueue` và `mailer` là dependency giả định. Dữ liệu actor có thể đã cũ; các dependency request-scoped có thể không còn hợp lệ; queue có thể serialize không được object.

Thay vào đó, một job nên nhận **payload tối thiểu, bền vững và đã được xác thực**, ví dụ `orderId`, `tenantId`, message/event version và idempotency key. Worker tự tạo scope và tải dữ liệu cần thiết theo chính sách truy cập hợp lệ. Không gửi nguyên object context chứa secret hoặc database client vào queue.

### 14.2. Authenticated context không phải “global user”

Một object nhỏ biểu diễn danh tính đã xác thực trong **một request** có thể phù hợp. Nhưng tên `currentUser` không đủ nếu object có thể bị thay bởi request khác. Boundary phải chứng minh actor/tenant bằng cơ chế xác thực thực sự, và repository phải áp các ràng buộc tenant của từng thao tác.

## 15. Tách dữ liệu vào đúng nơi sở hữu thay vì “gom trung tâm”

Một bảng quyết định:

| Dữ liệu/phụ thuộc | Dấu hiệu đang bị đặt sai | Phương án có thể phù hợp |
| --- | --- | --- |
| `currentTenantId` ở singleton | Ghi mỗi request, đọc sau `await` | Truyền tenant đã xác thực trong request facts |
| `currentCart` process-wide | Giỏ hàng của request A bị request B thay | Giỏ theo session/order ID và persistence/version rõ |
| `discountRate` mutable toàn app | Nhiều tenant/đợt policy thay riêng | `DiscountPolicy.rateBpsFor(tenantId)` |
| `mailer` trong context cho mọi use case | Pricing cũng có quyền gửi email | Inject `EmailSender` chỉ vào notification use case |
| `db` qua `getService("db")` | Domain tự lấy database từ global locator | Repository port hẹp, tạo ở composition root |
| `currentLocale` global | Request đa ngôn ngữ ảnh hưởng nhau | Locale của request/actor/tenant theo contract |
| `config` constant | Không chứa request data, không thay trong runtime | Có thể dùng chung hoặc inject tùy test |
| `logger` dùng chung | Stateless adapter, thêm correlation theo lời gọi | Có thể inject logger hẹp, hoặc ambient trace có kiểm soát |
| `taxRate` phụ thuộc quốc gia/thời điểm | Toàn process chỉ giữ một giá trị | Domain policy có market/date/version rõ |
| `requestTransaction` process-wide | Transaction của hai request xen nhau | Unit-of-work gắn phạm vi nghiệp vụ |

**Không có một kỹ thuật duy nhất đúng cho mọi hàng.** Câu hỏi chủ đạo là: đối tượng nào sở hữu giá trị, bao nhiêu nơi được phép đọc/ghi, giá trị sống tới khi nào, và thay đổi của một use case có ảnh hưởng những use case khác không?

## 16. Refactoring từng bước từ global sang dependency rõ

Thay toàn bộ global cùng lúc có thể rủi ro, đặc biệt khi API cũ đã được dùng rộng. Một lộ trình hợp lý:

### Bước 1 — Chọn một lỗi hoặc luồng thay đổi có thật

Ví dụ ticket:

> “Khi hai cửa hàng cùng báo giá, chính sách giảm giá của cửa hàng A không được áp cho cửa hàng B. Giữ nguyên công thức tính phí của từng cửa hàng.”

Đây là một mục tiêu có thể kiểm chứng. Không cần tạo lại toàn bộ kiến trúc để xử lý một luồng rõ ràng.

### Bước 2 — Vẽ bản đồ mọi nơi đọc/ghi biến global

Tìm `activeTenantId`, `appContext.currentTenantId`, `setTenant`, `getCurrentTenant` và các lời gọi tương đương. Kiểm tra:

- Controller/API handler và xác thực.
- Application service, domain policy và adapter.
- Worker, job, task chạy theo lịch.
- Middleware, hook, observer và event listener.
- Test setup/reset và các chỗ mock singleton.
- Cache key, log và truy vấn database.
- Code chạy qua callback sau `await` hoặc queue.

Đừng chỉ đếm import; cần đọc **đường chạy thực** và xác định quyền ghi.

### Bước 3 — Ghi hợp đồng hiện tại và tác động cần sửa

Tách hai loại hành vi:

- **Hành vi mong muốn giữ:** công thức, quy tắc làm tròn, output hợp lệ và mapping policy.
- **Hành vi lỗi cần sửa:** request A có thể đọc tenant B hoặc test phụ thuộc thứ tự chạy.

Nếu đổi cấu trúc nhằm sửa bug, ghi nhận rõ **sửa lỗi thay đổi kết quả** ở một số trường hợp; không gọi toàn bộ là refactoring thuần túy.

### Bước 4 — Thêm đường đọc mới có ngữ nghĩa rõ

Giới thiệu `PricingFacts` và `DiscountPolicy`. Đầu tiên có thể tạo adapter đọc lại logic cũ nhưng nhận `tenantId` rõ. Không cần tạo `EverythingContextV2`.

### Bước 5 — Chuyển từng caller, bắt đầu từ đường có test

Chuyển preview checkout trước, sau đó các use case gần kề nếu chúng thực sự dùng chung chính sách. Không chuyển controller, background worker và event handler như một khối nếu hợp đồng/vòng đời khác nhau.

### Bước 6 — Gỡ khả năng ghi vào global khi không còn phụ thuộc

Sau khi các caller đã chuyển, không nên để lại setter process-wide “để phòng khi cần” mà nơi khác vẫn có thể sử dụng. Cân nhắc loại bỏ biến và các entry point cũ theo kế hoạch tương thích.

### Bước 7 — Kiểm tra cache, authorization và transaction

Tách tenant input nhưng vẫn dùng cache key chỉ theo subtotal có thể tiếp tục sai. Repository bỏ lọc tenant vẫn có thể lộ dữ liệu. Sửa đúng gốc đòi xác minh **toàn bộ đường ảnh hưởng** đến kết quả và quyền truy cập.

### Bước 8 — Chạy test và đối chiếu phạm vi thay đổi

Bảo vệ happy path, concurrent requests, missing tenant, invalid rate, stale cache và retry. Sau mỗi bước, xem liệu dependency của use case đã hiển thị qua constructor/input hay vẫn gọi global ở một helper sâu.

### Bước 9 — Ghi điều kiện loại bỏ và theo dõi sau phát hành

Nếu cần giữ API cũ, gắn owner, consumer, thời hạn hoặc điều kiện loại bỏ. Một compatibility shim có chủ đích không tự xấu; một singleton mutable được giữ mãi vì không biết ai dùng mới là nguy cơ tiếp diễn.

## 17. Test chứng minh độc lập giữa các request

### 17.1. Unit test không cần thiết lập global state

~~~typescript
describe("QuoteUseCase", () => {
  const policy: DiscountPolicy = {
    async rateBpsFor(tenantId: string): Promise<number> {
      if (tenantId === "shop-A") return 500;
      if (tenantId === "shop-B") return 2_000;
      throw new Error("Unknown tenant");
    }
  };

  const useCase = new QuoteUseCase(policy);

  it("uses the tenant provided by this call", async () => {
    const a = await useCase.preview({
      tenantId: "shop-A",
      subtotalVnd: 100_000
    });
    const b = await useCase.preview({
      tenantId: "shop-B",
      subtotalVnd: 100_000
    });

    expect(a.payableVnd).toBe(95_000);
    expect(b.payableVnd).toBe(80_000);
    expect(a.tenantId).toBe("shop-A");
    expect(b.tenantId).toBe("shop-B");
  });

  it("rejects invalid subtotal", async () => {
    await expect(useCase.preview({
      tenantId: "shop-A",
      subtotalVnd: -1
    })).rejects.toThrow("Invalid subtotal");
  });
});
~~~

Test không cần `beforeEach` reset một biến global. Dependency `policy` được cung cấp rõ. Trong hệ thống thật, test integration vẫn phải chứng minh tenant lấy từ nguồn xác thực đúng và query database không đọc nhầm dữ liệu tenant khác.

### 17.2. Test concurrency có kiểm soát

Để chứng minh use case mới không đọc mutable “current tenant”, ta có thể buộc các lời gọi hoàn tất đảo thứ tự:

~~~typescript
function deferredRate() {
  let resolve!: (rateBps: number) => void;
  const promise = new Promise<number>(done => {
    resolve = done;
  });
  return { promise, resolve };
}

it("does not mix tenants across interleaved calls", async () => {
  const rateA = deferredRate();
  const rateB = deferredRate();

  const policy: DiscountPolicy = {
    rateBpsFor(tenantId: string): Promise<number> {
      if (tenantId === "shop-A") return rateA.promise;
      if (tenantId === "shop-B") return rateB.promise;
      throw new Error("Unknown tenant");
    }
  };

  const useCase = new QuoteUseCase(policy);
  const pendingA = useCase.preview({
    tenantId: "shop-A",
    subtotalVnd: 100_000
  });
  const pendingB = useCase.preview({
    tenantId: "shop-B",
    subtotalVnd: 100_000
  });

  rateB.resolve(2_000);
  expect((await pendingB).payableVnd).toBe(80_000);

  rateA.resolve(500);
  expect((await pendingA).payableVnd).toBe(95_000);
});
~~~

Đây là test về **cách dùng kết quả policy theo từng lời gọi**. Nó không chứng minh persistence hoặc cache có tenant isolation hoàn chỉnh; cần test integration ở những boundary đó.

### 17.3. Test tránh ô nhiễm giữa các test

Với singleton mutable, một test thường phải:

~~~typescript
beforeEach(() => {
  appContext.currentTenantId = null;
});
~~~

Việc thêm reset có thể giúp test bớt flaky nhưng **không sửa lỗi interleaving giữa request thật**. Cần xem đây là bằng chứng về state có vòng đời quá rộng. Trong thiết kế mới, test tạo instance/use case với dependency riêng hoặc dùng dependency stateless được cô lập hợp lý; không dựa vào giá trị còn lại từ test trước.

### 17.4. Ma trận test theo ranh giới

| Trường hợp | Kết quả cần xác minh | Tầng kiểm thử |
| --- | --- | --- |
| Tenant A/B báo giá khác rate | Kết quả đúng cho từng tenant | Unit policy/use case |
| Hai request hoàn tất đảo thứ tự | Không lẫn tenant | Concurrency unit/integration |
| Request không được xác thực | Không tùy ý dùng tenant do client khai | API/auth integration |
| Cache hit ở tenant B sau tenant A | Không trả giá của tenant A | Cache integration |
| Policy bị đổi giữa các phiên bản | Quote đã chốt giữ phiên bản/giá theo hợp đồng | Domain/persistence |
| Worker chạy ngoài HTTP request | Không dựa vào `currentTenant` process-wide | Job integration |
| Transaction của A/B xen nhau | Không dùng chung unit of work | Persistence integration |
| Đăng xuất/đổi actor | Không lộ dữ liệu qua state/caches | Security integration |
| Retry request | Không tạo side effect trùng khi có command | Workflow/idempotency |
| Tắt API cũ | Consumer được hỗ trợ không bị gãy | Contract/version test |

**Một mock của `DiscountPolicy` không tự chứng minh hệ thống an toàn multi-tenant.** Unit test và test tích hợp trả lời những câu hỏi khác nhau.

## 18. Một thay đổi cụ thể: thêm thị trường hoặc loại tiền

Giả sử ticket tiếp theo yêu cầu hỗ trợ thị trường mới với currency khác VND. Nếu thiết kế hiện tại có:

~~~typescript
appContext.currentCurrency = "USD";
appContext.activeTenantId = "shop-B";
~~~

những request khác có thể bị ảnh hưởng, đặc biệt khi một service định dạng số tiền bằng `currentCurrency` mà không truyền currency của chính giao dịch.

Một hướng ổn định hơn:

~~~typescript
type Money = Readonly<{
  currency: "VND" | "USD";
  minorUnits: bigint;
}>;

function presentAmount(money: Money): string {
  return money.minorUnits.toString() + " " + money.currency;
}
~~~

Đây chỉ là cách hiển thị **giá trị nguyên của đơn vị nhỏ nhất**, không phải format thân thiện cho người dùng. Trong sản phẩm thật, cần quy tắc minor units, locale và rounding phù hợp; không dùng chuỗi này làm hóa đơn. Điểm thiết kế cần nhìn thấy là currency là **một phần của dữ liệu tiền**, không phải một biến “đồng tiền đang được chọn” dùng chung toàn server.

### 18.1. Khi nào thay đổi có thể tạo Shotgun Surgery?

Nếu thêm currency mới buộc sửa hàng chục nơi đọc `appContext.currentCurrency`, đây là tín hiệu phụ thuộc vào trạng thái toàn cục đã lan rộng. Tuy nhiên, không phải mọi số file đổi đều là Shotgun Surgery: nếu có thay đổi hợp đồng thanh toán thật sự trên nhiều dịch vụ, một phần tác động là hợp lệ. Cần phân biệt **cập nhật vì cùng một giá trị global bị dùng sai** với **cập nhật vì yêu cầu nghiệp vụ mới**.

## 19. Liên hệ với các code smell khác

| Code smell | Mối liên hệ khi chuyển global sang central object | Câu hỏi cần kiểm chứng |
| --- | --- | --- |
| **Long Method** | Hàm lớn dùng global để lấy ngầm nhiều đầu vào, nhiều thao tác bị trộn | Nếu khai báo dependency rõ, những trách nhiệm độc lập có lộ ra không? |
| **Large Class** | `AppContext` hoặc `ApplicationManager` thành lớp chứa mọi state/service | Các trường và phương thức có lý do thay đổi độc lập không? |
| **Duplicate Code** | Nhiều module tự đọc global rồi áp các quy tắc mapping/validation giống nhau | Có một contract chung thực sự để đưa về boundary không? |
| **Feature Envy** | Một service đọc hàng loạt `ctx.customer...`, `ctx.pricing...` và đưa quyết định thay nơi sở hữu | Quy tắc có thuộc policy/domain object khác không? |
| **Shotgun Surgery** | Thay một global setting buộc cập nhật nhiều caller, test và service | Phụ thuộc có bị lan rộng do ambient context không? |
| **Global Data** | Shared state bị đưa vào singleton object, service locator hoặc context bag | Dữ liệu có đúng scope, ownership và quyền ghi chưa? |

### 19.1. “Giải quyết global” không đồng nghĩa dồn vào Large Class

Một lớp `AppContext` với 50 trường và 30 getter có thể nhìn gọn hơn hàng chục biến global, nhưng trở thành nơi mọi trách nhiệm hội tụ. Nếu mọi ticket phải sửa một lớp để thêm dependency, đây có thể là **Large Class** hoặc kiến trúc service locator, không phải giải pháp.

### 19.2. “Giấu global trong helper” có thể tạo Feature Envy

Ví dụ `OrderService` phải đọc `ctx.customer.profile.tier`, `ctx.shipping.policy.region` và `ctx.discount.rate` chỉ để quyết định một ưu đãi. Cần xác định ai sở hữu chính sách giảm giá và những dữ liệu tối thiểu. Đưa toàn bộ `ctx` vào policy không giải quyết việc biết quá nhiều chi tiết ngoài trách nhiệm.

### 19.3. Chia sẻ policy đúng nghĩa khác chia sẻ mutable state

Một `DiscountPolicy` stateless có thể là **nguồn chung của quy tắc** để tránh Duplicate Code. Một biến `currentDiscountRate` toàn cục lại biến policy của request A thành policy của request B. DRY nói đến **tri thức cần nhất quán**, không có nghĩa mọi giá trị runtime phải được lưu chung ở một nơi.

## 20. Chỉ số và bằng chứng để ưu tiên refactoring

Không có ngưỡng “hơn ba global là xấu” có giá trị mọi hệ thống. Hãy chọn số đo gắn với tác hại thực:

| Tín hiệu | Có thể gợi ý | Giới hạn |
| --- | --- | --- |
| Số điểm ghi `appContext` | Nhiều nơi có thể thay state dùng chung | Có thể có central owner hợp lý nếu được kiểm soát |
| Số nơi đọc trạng thái không có trong signature | Phụ thuộc ẩn, khó test | Một số telemetry/logging ambient là có chủ đích |
| Số field của mega-context được từng consumer dùng | Context quá rộng, quyền truy cập dư | Cần đọc vai trò, không chỉ đếm field |
| Số test phải reset singleton | Test pollution / phụ thuộc thứ tự | Có thể còn nguyên nhân môi trường khác |
| Lỗi tenant/currency bị lẫn | Tác động thực tế của sai scope | Phải xác minh nguyên nhân bằng log/test |
| Fan-in của AppContext | Tập trung quá nhiều consumer | Composition root cũng có thể được dùng rộng khi lắp ráp |
| Change coupling | Một thay đổi context gây nhiều file sửa | Cần phân biệt sửa hợp đồng đúng với phụ thuộc không cần |
| Churn và số nhánh cấu hình | Trạng thái/rule bị chia sẻ qua nhiều trách nhiệm | Churn cao không tự chứng minh smell |
| Phạm vi quyền cấp cho một service | Service có khả năng I/O không cần thiết | Interface hẹp chưa thay thế authorization runtime |
| Thời gian debug request xen nhau | Có thể bị ẩn dependency và state leakage | Cần test tái hiện thay vì suy đoán |

Một phiếu chẩn đoán nên ghi **bằng chứng có thể kiểm chứng**:

| Mục | Ví dụ |
| --- | --- |
| Use case | Báo giá đồng thời cho hai tenant |
| Dữ liệu toàn cục | `appContext.currentTenantId` |
| Vòng đời thật | Request, không phải process |
| Nơi đọc/ghi | API handler ghi, `previewPriceVnd` đọc sau `await` |
| Tác hại | Shop A nhận mức giảm của shop B |
| Test tái hiện | Promise gate làm A tạm dừng trong lúc B ghi |
| Nguyên nhân | Shared mutable singleton giữ request identity |
| Phương án | `PricingFacts.tenantId` + injected `DiscountPolicy` |
| Hợp đồng phải giữ | Công thức, rate theo tenant, currency và rounding |
| Kiểm chứng sau sửa | Concurrency test, auth boundary, cache scoping |
| Rủi ro còn lại | Cache key, DB tenant filter, job ngoài request |

## 21. Các sai lầm thường gặp

### Sai lầm 1 — Đổi tên `GlobalState` thành `AppContext` rồi kết luận đã sửa

Một instance duy nhất có mutable `currentTenantId` vẫn được mọi request ghi. Tên và getter/setter không giải quyết sai vòng đời.

### Sai lầm 2 — Biến context thành object chứa mọi service

`EverythingContext` dễ cấp quyền ngoài nhu cầu, che giấu dependency và tạo test fixture khổng lồ. Định nghĩa interface hẹp theo từng trách nhiệm.

### Sai lầm 3 — Truyền context khắp nơi nhưng không kiểm soát vòng đời

Request context được giữ bởi queue callback, singleton hoặc cache có thể sống lâu hơn request. Truyền payload ổn định và tạo scope đúng tại worker.

### Sai lầm 4 — Cho rằng `readonly` giải quyết mọi dữ liệu mutable

`readonly` giúp typecheck; không tự làm object graph bất biến tại runtime. Object con, Map, Set hoặc value được adapter dùng có thể vẫn thay đổi.

### Sai lầm 5 — Tạo một database pool mới cho mỗi request để “bỏ global”

Tài nguyên dùng chung có thể là lựa chọn đúng nếu an toàn đồng thời. Dữ liệu danh tính người dùng phải request-scoped, nhưng pool quản lý kết nối có thể process-scoped.

### Sai lầm 6 — Dùng service locator như hình thức Dependency Injection

Nếu mọi service gọi `Container.get("db")` khi cần, dependency vẫn ẩn và runtime phụ thuộc registry. DI hữu ích khi dependency được truyền qua constructor/input tại điểm lắp ráp hợp lý.

### Sai lầm 7 — Dùng AsyncLocalStorage như nguồn ủy quyền mặc định

Ambient context có thể hữu ích cho trace, nhưng phải kiểm tra vòng đời, propagation, nguồn xác thực và quyền truy cập. Đừng xem context ngầm là bằng chứng cho tenant isolation.

### Sai lầm 8 — Quên cache và database vẫn có thể lẫn tenant

Đưa tenant vào tham số use case mà cache chỉ khóa theo subtotal hoặc SQL không lọc tenant vẫn sai. Đánh giá toàn bộ đường dữ liệu.

### Sai lầm 9 — Đổi chính sách định giá cùng lúc sửa state

Thay 5% thành 7% trong khi tách context khiến test không rõ thất bại vì logic hay ranh giới. Tách refactoring và thay quy tắc có acceptance criteria riêng.

### Sai lầm 10 — Dựa vào unit test tuần tự để kết luận không có race

Hai request chạy tuần tự thường không phát hiện biến bị ghi trong thời gian `await`. Viết test interleaving có kiểm soát và test integration với cache/storage thực.

### Sai lầm 11 — Đưa thông tin nhạy cảm vào “context tiện lợi”

Một object mang `adminToken`, thông tin cá nhân và gateway tới mọi hàm làm tăng bề mặt rò rỉ. Không log hoặc serialize nguyên context; cấp dữ liệu tối thiểu.

### Sai lầm 12 — Gộp các quy tắc có lý do thay đổi khác nhau thành “settings chung”

Settings của tenant, feature flag, chính sách phí, phân quyền và thông số thanh toán có thể có owner/vòng đời khác. Không gom chỉ vì đều là “cấu hình”.

### Sai lầm 13 — Xóa toàn bộ global ngay lập tức mà chưa tìm consumer

Một số cấu hình hoặc API có thể được plugin, job hoặc client khác sử dụng. Cần tìm caller, contract, deprecation và dữ liệu lịch sử trước khi xóa entry point cũ.

### Sai lầm 14 — Tách quá nhiều interface khi chưa có rủi ro

Một hàm thuần dùng một hằng số có thể không cần DI framework. Mục tiêu là **giảm phụ thuộc ẩn và sai vòng đời**, không tạo một interface cho mọi literal.

## 22. Bài tập tự kiểm tra

### Bài A — Biến global hay object global?

~~~typescript
export const appContext = {
  currentTenantId: "",
  locale: "vi-VN"
};
~~~

Mỗi HTTP request gán `currentTenantId` và `locale` trước khi xử lý.

**Câu hỏi:** Việc dùng `const` đã làm object an toàn chưa?

**Gợi ý:** Chưa. `const` ngăn gán lại biến `appContext` chứ không ngăn sửa thuộc tính. Instance vẫn process-wide, request có thể ghi đè nhau. Nên chuyển dữ liệu request vào hợp đồng riêng theo từng lời gọi.

### Bài B — Ít tham số nhưng coupling tăng

Một hàm trước đây nhận `tenantId` và `subtotalVnd`. Sau refactor, nó nhận `EverythingContext` chứa database, payment gateway, mailer, actor token và nhiều settings.

**Gợi ý:** Số tham số không phải thước đo đủ. Context làm tăng năng lực được cấp và che giấu phụ thuộc, có thể gây Large Class/Service Locator. Dùng một type `PricingFacts` nhỏ và dependency hẹp phù hợp.

### Bài C — AppContext chỉ chứa immutable startup config

Ứng dụng có một object chứa `serviceName` và `maxBatchSize` không đổi trong quá trình chạy, các hàm đọc nó theo contract rõ.

**Gợi ý:** Chưa đủ bằng chứng để gọi đó là code smell. Cấu hình bất biến cấp process có thể dùng chung hợp lý. Kiểm tra liệu một số field thật ra phụ thuộc tenant, môi trường hoặc feature flag runtime không.

### Bài D — Hai request xen nhau

Request A của `shop-A` dừng ở `await`, B đổi `appContext.currentTenantId = "shop-B"`, rồi A tiếp tục lấy discount rate.

**Gợi ý:** Đây là state leakage theo lịch bất đồng bộ. Tái hiện với controlled promises, sau đó truyền tenant ID từ boundary qua input riêng và test kết quả A/B độc lập.

### Bài E — Không có global tenant nhưng cache vẫn sai

`QuoteUseCase.preview({ tenantId, subtotalVnd })` dùng input đúng. Tuy nhiên cache chỉ dùng `subtotalVnd` làm khóa.

**Gợi ý:** Vẫn có rủi ro trộn giá giữa tenant. Key/invalidation cần phản ánh các facts thực sự quyết định kết quả, như tenant, currency, policy version và cart snapshot.

### Bài F — AsyncLocalStorage cho mọi service

Nhóm muốn đặt actor, tenant, currency, database transaction và secret vào ambient context để khỏi truyền tham số.

**Gợi ý:** Không xem ambient context như giải pháp cho mọi dependency. Tracing metadata có thể có lý do chính đáng; dữ liệu nghiệp vụ/authorization cần hợp đồng rõ và kiểm chứng scope, không để worker ngoài HTTP request phụ thuộc state ngầm.

### Bài G — Singleton stateless

`QuoteUseCase` chỉ giữ một dependency `DiscountPolicy` không lưu request state; mỗi lời gọi nhận `PricingFacts` riêng.

**Gợi ý:** Dùng chung instance có thể phù hợp nếu dependency thực hiện đúng hợp đồng, không lưu tenant hiện tại, cache an toàn và các dữ liệu per-call không bị chia sẻ mutable.

### Bài H — Worker gửi email sau request

Một callback background nhận nguyên `RequestContext` chứa actor, tenant, DB session và mailer, sau đó chạy khi request đã kết thúc.

**Gợi ý:** Đang rò rỉ vòng đời context và cấp năng lực rộng. Gửi payload tối thiểu như orderId, tenantId đã được xác thực, event version và idempotency key; worker tự tạo dependency scope của mình.

### Bài I — Không thấy lỗi ở unit test

Mọi unit test `previewPriceVnd` chạy tuần tự đều xanh, nhưng production báo sai tenant ngẫu nhiên.

**Gợi ý:** Test tuần tự không bao phủ interleaving. Viết controlled gate test và integration với thực thi hai request, xác minh cả cache và DB tenant scoping.

### Bài J — Global State và Shotgun Surgery

Một thay đổi về định dạng tiền tệ buộc sửa hàng chục service vì chúng đều đọc `appContext.currentCurrency`.

**Gợi ý:** Điều tra liệu currency có phải thuộc `Money`/quote/request thay vì global hay không. Nhưng phải tách phần lan truyền do global sai phạm vi khỏi những thay đổi hợp đồng tiền tệ thực sự.

## 23. Checklist chẩn đoán và triển khai

- [ ] Tôi đã đọc **luồng sử dụng và yêu cầu thay đổi thực tế**, không kết luận chỉ vì nhìn thấy object tên `Context`.
- [ ] Tôi xác định dữ liệu nào là **process-scoped, request-scoped, session-scoped, transaction-scoped** hoặc persisted.
- [ ] Tôi biết **ai được đọc, ai được ghi** và ai sở hữu bất biến của từng giá trị.
- [ ] Không còn biến `currentUser`/`currentTenant` mutable sống chung giữa mọi request.
- [ ] Tôi không thay một nhóm global bằng **singleton AppContext** mutable mà mọi nơi vẫn truy cập.
- [ ] Các service chỉ nhận **dependency cần thiết**, không tự tìm từ service locator toàn cục.
- [ ] Tôi dùng **composition root** cho lắp ráp dependency thay vì truyền container vào domain.
- [ ] Context nhỏ có tên và vòng đời rõ; không nhồi database, token, mailer và mọi settings vào cùng object.
- [ ] Giá trị từ ranh giới xác thực được dùng đúng để ràng buộc tenant và quyền truy cập.
- [ ] Cache, database, job và event cũng được kiểm tra về **scope và isolation**.
- [ ] Nếu dùng shared cache/pool/config, tôi hiểu tính bất biến, đồng thời và hợp đồng của chúng.
- [ ] Tôi không nhầm `const`, `readonly` và object freeze nông với bất biến toàn bộ runtime.
- [ ] Tôi có test tái hiện **request interleaving**, không chỉ test tuần tự.
- [ ] Tôi bảo vệ công thức, policy version, lỗi và API contract khi chuyển state.
- [ ] Tôi tách **refactoring** khỏi việc sửa bug hoặc thay đổi chính sách nghiệp vụ.
- [ ] Tôi xem tác động tới DI, background worker, plugin, client ngoài và phiên bản còn hỗ trợ.
- [ ] Tôi đánh giá cải thiện qua **giảm phụ thuộc ẩn, phạm vi quyền và lỗi ảnh hưởng chéo**, không chỉ số global giảm.
- [ ] Những API/entry point cũ được loại bỏ theo kế hoạch tương thích khi không còn consumer.

## 24. Tổng kết

**Global Data không hết nguy hiểm chỉ vì được gói vào một đối tượng trung tâm.** Nếu `AppContext` hoặc `ServiceLocator` vẫn là một nơi dùng chung để đọc/ghi danh tính, cấu hình, trạng thái và dependency của mọi luồng, hệ thống có thể tiếp tục chịu rủi ro lẫn request, phụ thuộc ẩn, coupling cao và test phụ thuộc thứ tự chạy.

Giải pháp có căn cứ là **đặt dữ liệu đúng vòng đời, giới hạn quyền đọc/ghi và công khai dependency cần thiết**. Tenant ID của một request nên đi theo request; một `DiscountPolicy` có thể được inject vào use case; cấu hình bất biến và tài nguyên stateless có thể dùng chung khi an toàn; dữ liệu nghiệp vụ đã chốt phải có nơi lưu và phiên bản rõ. Hãy kiểm chứng bằng đường chạy, test interleaving, hợp đồng cache/DB và lịch sử thay đổi, rồi chọn refactoring nhỏ nhất làm ranh giới trách nhiệm rõ hơn—thay vì chỉ chuyển mọi thứ sang một object tên mới.
