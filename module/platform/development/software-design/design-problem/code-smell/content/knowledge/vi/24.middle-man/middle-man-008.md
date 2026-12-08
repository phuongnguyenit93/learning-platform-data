# Kiểm chứng ranh giới phụ thuộc sau khi bỏ một tầng trung gian

**Middle Man** (trung gian dư thừa) là code smell xuất hiện khi một đối tượng dành phần lớn công việc để **chuyển tiếp lời gọi** sang đối tượng khác nhưng không sở hữu một trách nhiệm rõ ràng. Người đọc phải đi qua thêm constructor, interface, file hoặc đăng ký dependency injection (DI) chỉ để tìm ra nơi thật sự xử lý quy tắc. Khi API đổi, lớp trung gian có thể phải sửa theo dù bản thân nó không đưa ra quyết định nào.

Tuy nhiên, **bỏ được một tầng gọi không đồng nghĩa đã cải thiện thiết kế**. Một tầng nhỏ có thể đang cách ly SDK bên ngoài, chuyển đổi đơn vị dữ liệu, giữ API cũ, thực thi quyền truy cập, cung cấp transaction hoặc kiểm soát retry. Nếu xóa nó rồi cho logic nghiệp vụ gọi thẳng vào hạ tầng, hệ thống có thể bớt một file nhưng **đánh mất ranh giới phụ thuộc quan trọng hơn**.

Trong chương **Trung gian dư thừa** thuộc học phần Code Smell, bài này tập trung vào bước hay bị bỏ qua sau Inline Class/Remove Middle Man: **kiểm chứng ai phụ thuộc vào ai, hợp đồng nào còn được bảo vệ, và việc xóa tầng trung gian có làm thay đổi hành vi hay không**. Cách đánh giá phải dựa trên ngữ cảnh, test, phụ thuộc và chi phí bảo trì; không áp dụng mẹo “thấy một method forwarding là xóa”.

Sau bài học, bạn có thể:

- Phân biệt **lớp chỉ chuyển tiếp vô ích** với adapter, port, facade, decorator hoặc proxy đang giữ trách nhiệm thật.
- Vẽ lại **đồ thị phụ thuộc lúc biên dịch** và **đường gọi lúc chạy** trước/sau khi xóa một tầng.
- Loại bỏ một relay mà vẫn giữ application code phụ thuộc vào **hợp đồng trừu tượng phù hợp**, không vô tình ràng buộc vào SDK cụ thể.
- Kiểm chứng hành vi bằng characterization tests, test wiring/DI và các kiểm tra ranh giới kiến trúc.
- Xác định trường hợp cần giữ hoặc chuyển giao trách nhiệm bảo mật, tương thích, telemetry và xử lý lỗi trước khi xóa.

## 1. Trung gian dư thừa là gì và vì sao một lời gọi chuyển tiếp chưa đủ kết luận?

Xét ví dụ tối giản:

```ts
interface RatePolicy {
  feeVnd(subtotalVnd: number): number;
}

class RateRelay implements RatePolicy {
  constructor(private readonly target: RatePolicy) {}

  feeVnd(subtotalVnd: number): number {
    return this.target.feeVnd(subtotalVnd);
  }
}
```

`RateRelay` chỉ nhận một lời gọi và chuyển nguyên tham số, kết quả, lỗi sang `target`. Nếu nó là lớp nội bộ, không có caller cần hợp đồng riêng, không chứa cross-cutting concern và không được dùng để thay implementation, nó là **ứng viên Middle Man**.

Nhưng một đoạn thân hàm giống như trên có thể có giá trị trong ngữ cảnh khác:

| Thành phần nhỏ | Vì sao có thể giữ | Điều phải xác minh |
| --- | --- | --- |
| **Compatibility facade** | Giữ chữ ký API cũ cho client bên ngoài | Ai dùng, thời hạn hỗ trợ, phiên bản và deprecation |
| **Adapter/anti-corruption layer** | Chuyển mô hình domain sang mô hình SDK/legacy | Quy tắc ánh xạ, đơn vị, lỗi, bảo mật, phạm vi phụ thuộc |
| **Proxy** | Có thể áp dụng cache, lazy loading, quyền, transaction hoặc retry | Cơ chế đó đang hoạt động ở đâu và có thật sự cần không |
| **Decorator** | Thêm metrics, audit, tracing hoặc chính sách quanh lời gọi | Side effect, thứ tự và yêu cầu observability |
| **Port interface** | Định nghĩa hợp đồng ổn định cho core | Ai sở hữu interface, implementation có thay thế được không |
| **Forwarder thuần nội bộ** | Có thể chỉ là tàn dư thiết kế | Đã hết nhiệm vụ tương thích, không còn hành vi hoặc cấu hình riêng chưa |

**Không đánh đồng interface và forwarding class.** Một interface chỉ khai báo hợp đồng, không tự tạo thêm một bước gọi runtime. Một lớp implement interface có thể là trung gian dư, nhưng việc xóa lớp đó **không bắt buộc xóa interface**. Trong nhiều kiến trúc, giữ port và bỏ relay chính là lựa chọn ít rủi ro nhất.

## 2. Hai loại ranh giới cần kiểm chứng

Để đánh giá tác động của việc xóa lớp trung gian, phải nhìn **hai sơ đồ khác nhau**.

**Đường gọi ở runtime:** lời gọi đi qua bao nhiêu đối tượng, ai thực hiện kiểm tra, ai tạo side effect, lỗi đi qua đâu.

**Đồ thị phụ thuộc mã nguồn:** module nào import hoặc biết kiểu của module nào; tầng application có phụ thuộc vào domain port hay SDK, module core có vô tình import adapter/hạ tầng hay không.

Ví dụ:

```text
Trước — đường gọi runtime:
CheckoutQuoteService
    -> ShippingFeeRelay
        -> DomesticShippingFeePolicy

Sau — đường gọi runtime:
CheckoutQuoteService
    -> DomesticShippingFeePolicy

Nhưng đồ thị phụ thuộc mã nguồn được mong muốn cả trước và sau:
CheckoutQuoteService ---> ShippingFeePolicy <--- DomesticShippingFeePolicy
          (dùng port)                   (implements port)

Composition root (bootstrap) biết các implementation cụ thể để lắp ghép.
```

Vì vậy, một lời gọi runtime trực tiếp từ `CheckoutQuoteService` tới instance `DomesticShippingFeePolicy` **không nhất thiết** có nghĩa mã của service import hoặc tự khởi tạo lớp đó. Nó có thể tiếp tục nhận dependency với kiểu `ShippingFeePolicy`, còn bootstrap quyết định instance cụ thể. Đây là điểm then chốt của việc **giữ ranh giới khi bỏ middle man**.

### Ranh giới nào đang được bảo vệ?

Trước khi xóa, hãy trả lời:

1. **Hợp đồng:** lớp trung gian có giữ interface công khai, định dạng JSON, lỗi hay một cách gọi ổn định không?
2. **Chuyển đổi:** nó có ánh xạ DTO, tiền tệ, thời gian, locale, mã vùng hoặc version của provider không?
3. **Kiểm soát:** nó có thêm authorization, transaction, idempotency, timeout, retry, audit hoặc rate limit không?
4. **Hướng phụ thuộc:** nếu bỏ lớp, có khiến domain/application import trực tiếp SDK, persistence hoặc module ngoài không?
5. **Vòng đời:** nó có quản lý scope theo request, cache, connection, lazy initialization hoặc đối tượng có state không?
6. **Khả năng thay thế:** có mock/fake, implementation thứ hai, hợp đồng plugin hoặc DI token nào vẫn được dùng không?

Một phép xóa an toàn trong một hệ thống có thể nguy hiểm ở hệ thống khác dù hai method đều chỉ có một dòng `return target.call(...)`.

## 3. Hợp đồng ví dụ: báo giá checkout và chính sách phí giao hàng

Ta xét một checkout trong ứng dụng bán hàng. Service cần tạo bản báo giá gồm tiền hàng, phí giao hàng và tổng phải trả. Hệ thống dùng một chính sách phí thuần, chưa tích hợp bên vận chuyển bên ngoài.

Các quy tắc **chỉ dành cho ví dụ**:

1. `subtotalVnd` là số nguyên an toàn không âm của JavaScript, đơn vị **đồng VND**.
2. Vùng giao hàng là `"local"` hoặc `"remote"`. Chuỗi khác bị từ chối ở ranh giới nhập.
3. `local` có phí 20.000 VND, được miễn phí từ `subtotalVnd >= 300_000`.
4. `remote` có phí cố định 50.000 VND, không áp dụng miễn phí trong ví dụ.
5. Tổng `payableVnd = subtotalVnd + shippingVnd` phải là số nguyên an toàn; tràn số bị từ chối.
6. Nếu chính sách phí trả một giá trị không phải số nguyên an toàn không âm, checkout từ chối thay vì tạo báo giá sai.
7. Refactoring **chỉ** bỏ lớp forwarding thuần nội bộ. Kết quả, thứ tự validation, lỗi, cách chọn policy và giá trị trả về của checkout không được đổi.

Đây không phải định giá vận chuyển hoàn chỉnh: chưa xét trọng lượng, thuế, khuyến mãi, phân tuyến, thời gian giao, thanh toán hay cập nhật giá động. Phạm vi nhỏ giúp ta tách **đổi cấu trúc phụ thuộc** khỏi **đổi chính sách nghiệp vụ**.

Khai báo kiểu và kiểm tra:

```ts
type DeliveryZone = "local" | "remote";

type QuoteInput = Readonly<{
  subtotalVnd: number;
  zone: DeliveryZone;
}>;

type CheckoutQuote = Readonly<{
  subtotalVnd: number;
  zone: DeliveryZone;
  shippingVnd: number;
  payableVnd: number;
}>;

interface ShippingFeePolicy {
  feeVnd(input: QuoteInput): number;
}

function validateQuoteInput(input: QuoteInput): void {
  if (
    !Number.isSafeInteger(input.subtotalVnd) ||
    input.subtotalVnd < 0
  ) {
    throw new Error("INVALID_SUBTOTAL");
  }
  if (input.zone !== "local" && input.zone !== "remote") {
    throw new Error("UNSUPPORTED_ZONE");
  }
}

function parseQuoteInput(raw: unknown): QuoteInput {
  if (typeof raw !== "object" || raw === null) {
    throw new Error("INVALID_REQUEST");
  }
  const record = raw as Record<string, unknown>;
  if (
    typeof record.subtotalVnd !== "number" ||
    !Number.isSafeInteger(record.subtotalVnd) ||
    record.subtotalVnd < 0
  ) {
    throw new Error("INVALID_SUBTOTAL");
  }
  if (record.zone !== "local" && record.zone !== "remote") {
    throw new Error("UNSUPPORTED_ZONE");
  }
  return Object.freeze({
    subtotalVnd: record.subtotalVnd,
    zone: record.zone,
  });
}
```

`QuoteInput` là type nội bộ sau parse. `parseQuoteInput` bảo vệ dữ liệu đến từ HTTP/JSON, trong khi `validateQuoteInput` giữ tiền điều kiện nếu một caller nội bộ dùng kiểu dữ liệu không đáng tin hoặc ép kiểu. TypeScript không tự bảo vệ runtime nếu có `as QuoteInput` với dữ liệu sai.

## 4. Trước refactoring: một relay không thêm hợp đồng nào

Chính sách phí chứa quy tắc thực:

```ts
class DomesticShippingFeePolicy implements ShippingFeePolicy {
  feeVnd(input: QuoteInput): number {
    validateQuoteInput(input);

    if (input.zone === "local") {
      return input.subtotalVnd >= 300_000 ? 0 : 20_000;
    }
    return 50_000; // "remote" đã được kiểm tra.
  }
}
```

Checkout nhận **port `ShippingFeePolicy`**, không tự biết policy cụ thể. Nó kiểm tra kết quả và bảo vệ phép cộng:

```ts
class CheckoutQuoteService {
  constructor(
    private readonly shippingPolicy: ShippingFeePolicy
  ) {}

  quote(input: QuoteInput): CheckoutQuote {
    validateQuoteInput(input);

    const shippingVnd = this.shippingPolicy.feeVnd(input);
    if (!Number.isSafeInteger(shippingVnd) || shippingVnd < 0) {
      throw new Error("INVALID_SHIPPING_FEE");
    }

    const payableVnd = input.subtotalVnd + shippingVnd;
    if (!Number.isSafeInteger(payableVnd)) {
      throw new Error("AMOUNT_OVERFLOW");
    }

    return Object.freeze({
      subtotalVnd: input.subtotalVnd,
      zone: input.zone,
      shippingVnd,
      payableVnd,
    });
  }
}
```

Tại bootstrap, một lớp trung gian đã tồn tại từ trước:

```ts
class ShippingFeeRelay implements ShippingFeePolicy {
  constructor(
    private readonly delegate: ShippingFeePolicy
  ) {}

  feeVnd(input: QuoteInput): number {
    return this.delegate.feeVnd(input);
  }
}

function buildCheckoutQuoteBefore(): CheckoutQuoteService {
  const policy: ShippingFeePolicy = new DomesticShippingFeePolicy();
  const relay: ShippingFeePolicy = new ShippingFeeRelay(policy);
  return new CheckoutQuoteService(relay);
}

const before = buildCheckoutQuoteBefore();
console.log(before.quote({ subtotalVnd: 100_000, zone: "local" }));
// {
//   subtotalVnd: 100000,
//   zone: "local",
//   shippingVnd: 20000,
//   payableVnd: 120000
// }
```

**Đánh giá theo giả định đã kiểm chứng:** `ShippingFeeRelay` không validate, chuyển đổi, ghi log, đo metrics, cache, phân quyền, dịch lỗi hoặc bảo đảm một public API riêng. Nó chỉ chuyển cùng đối số và trả lại cùng kết quả. Nó không sở hữu một chính sách hay vòng đời tài nguyên. Trong phạm vi ví dụ, có thể xác định đây là **Middle Man dư thừa**.

Trước khi áp dụng kết luận ấy cho hệ thống thật, vẫn phải xem code tạo instance, cấu hình DI, public export, annotation/decorator, reflection và consumer bên ngoài. Một lớp thoạt nhìn chỉ forwarding trong TypeScript có thể được framework dùng làm token, interceptor, scope hoặc giao thức ổn định. Bài chọn giả định relay **thuần nội bộ** để tập trung vào bước kiểm chứng ranh giới.

### Phân tích các cạnh phụ thuộc trước khi sửa

| Thành phần | Biết loại gì? | Có trách nhiệm gì? |
| --- | --- | --- |
| `CheckoutQuoteService` | `ShippingFeePolicy` | Điều phối phép tính báo giá, kiểm tra tổng |
| `ShippingFeeRelay` | `ShippingFeePolicy` | Chỉ chuyển lời gọi, không có nhiệm vụ riêng |
| `DomesticShippingFeePolicy` | `QuoteInput`, `ShippingFeePolicy` | Chọn mức phí dựa trên vùng và ngưỡng |
| Bootstrap/composition root | Cả policy, relay và checkout service | Chọn và tạo các object cụ thể |
| HTTP/parser boundary | `parseQuoteInput`, dữ liệu không tin cậy | Chuyển JSON thành input đã kiểm tra |

Trong mô hình này, **sự trừu tượng cần giữ là `ShippingFeePolicy`**, vì nó biểu đạt một hợp đồng mà checkout dựa vào và có thể dùng fake khi test. `ShippingFeeRelay` chỉ là một đối tượng khác implement cùng hợp đồng mà không thêm trách nhiệm.

## 5. Sau refactoring: bỏ relay, không làm application phụ thuộc vào implementation

Thay đổi tối thiểu là **chỉ sửa composition root** để truyền implementation trực tiếp qua cổng `ShippingFeePolicy`:

```ts
function buildCheckoutQuoteAfter(): CheckoutQuoteService {
  const policy: ShippingFeePolicy = new DomesticShippingFeePolicy();
  return new CheckoutQuoteService(policy);
}

const after = buildCheckoutQuoteAfter();
console.log(after.quote({ subtotalVnd: 100_000, zone: "local" }));
// {
//   subtotalVnd: 100000,
//   zone: "local",
//   shippingVnd: 20000,
//   payableVnd: 120000
// }
```

Trong code sản phẩm, sau khi tất cả caller và registration đã đổi, có thể xóa **định nghĩa `ShippingFeeRelay`**, constructor và binding dành riêng cho nó. Ở bài này ta giữ mã `buildCheckoutQuoteBefore` để người học so sánh và chạy characterization tests; đó **không** phải khuyến nghị duy trì hai luồng ở production vô thời hạn.

Đáng chú ý, `CheckoutQuoteService` không phải sửa thân hàm `quote` hoặc chữ ký constructor. Nó vẫn nhận `ShippingFeePolicy`. Việc bỏ middle man giảm **một bước runtime/wiring**, không bắt core phải biết class `DomesticShippingFeePolicy`.

**Không làm thế này nếu muốn giữ ranh giới:**

```ts
// Phản ví dụ: đẩy quyết định implementation vào application service.
class HardwiredCheckoutQuoteService {
  private readonly policy = new DomesticShippingFeePolicy();

  quote(input: QuoteInput): number {
    return this.policy.feeVnd(input);
  }
}
```

Ở ví dụ nhỏ, code này vẫn có thể trả đúng phí. Nhưng giờ service **tự khởi tạo implementation**, khó thay bằng fake hoặc policy khác qua dependency injection. Nó còn trả mỗi số phí thay vì `CheckoutQuote`, tức **đổi hợp đồng đầu ra** — không phải refactoring tương đương. Quan trọng hơn, nếu implementation là một adapter đến SDK bên ngoài, cách hardwire như vậy có thể phá ranh giới giữa application và infrastructure.

### Hai đồ thị trước/sau

```mermaid
flowchart TB
  subgraph Before["Trước: đường gọi runtime"]
    B1["CheckoutQuoteService"] --> B2["ShippingFeeRelay"]
    B2 --> B3["DomesticShippingFeePolicy"]
  end
  subgraph After["Sau: đường gọi runtime"]
    A1["CheckoutQuoteService"] --> A3["DomesticShippingFeePolicy"]
  end
  subgraph Compile["Phụ thuộc mã nguồn mong muốn (cả trước và sau)"]
    C1["CheckoutQuoteService"] --> C2["ShippingFeePolicy (core port)"]
    C3["DomesticShippingFeePolicy"] --> C2
    C4["Composition root"] --> C1
    C4 --> C3
  end
```

Các mũi tên ở cụm runtime mô tả **đối tượng nhận lời gọi**; các mũi tên ở cụm phụ thuộc mã nguồn mô tả **kiểu/module được biết tại lúc phát triển/biên dịch**. Nhầm hai sơ đồ này dễ khiến người refactor tuyên bố “service gọi thẳng policy nên phải import class policy” — điều đó **không bắt buộc** khi dùng port và DI.

### Đối chiếu một thay đổi

| Tiêu chí | Trước | Sau |
| --- | --- | --- |
| Đường chạy | Checkout → Relay → Policy | Checkout → Policy |
| Service phụ thuộc kiểu | `ShippingFeePolicy` | **Vẫn** `ShippingFeePolicy` |
| Ai chọn implementation? | Bootstrap | **Vẫn** bootstrap |
| Policy tính phí | `DomesticShippingFeePolicy` | Không đổi |
| Validation và lỗi tổng | `CheckoutQuoteService` | Không đổi |
| Đăng ký relay | Có | Bỏ được |
| Khả năng test bằng fake policy | Có | Vẫn có |
| Cần sửa khi đổi tên method ở port | Service, relay, policy | Service, policy |

Giảm số tầng là lợi ích, nhưng lợi ích quan trọng hơn là **giảm một nơi phải đồng bộ API**, trong khi cổng phụ thuộc vẫn là một hợp đồng có nghĩa.

## 6. Khi gỡ một tầng, kiểm chứng phụ thuộc cụ thể như thế nào?

**Chỉ nhìn diff số dòng bị xóa là chưa đủ.** Sau khi bỏ một lớp trung gian, cần phân biệt các kiểm tra ở bốn mức:

### 6.1. Import graph: ai được phép biết module nào?

Ví dụ tổ chức thư mục theo vai trò (minh họa, không bắt buộc cho mọi dự án):

```text
src/
  core/
    quote/QuoteInput.ts
    ports/ShippingFeePolicy.ts
    shipping/DomesticShippingFeePolicy.ts
  application/
    CheckoutQuoteService.ts
  adapters/
    carrier/CarrierRateAdapter.ts
  bootstrap/
    buildCheckoutQuote.ts
```

Nguyên tắc ví dụ:

- `application/CheckoutQuoteService.ts` được import **port** và kiểu domain ở `core`, không import SDK nhà vận chuyển hoặc file adapter.
- `core` không import `bootstrap` hay `adapters`.
- `adapters` có thể phụ thuộc port ở core và API vendor để thực thi hợp đồng.
- `bootstrap` là nơi **cố ý biết** cả application, core policy và các implementation cụ thể để lắp ghép.

Xóa relay nhưng service bắt đầu `import { VendorCarrierClient } from "...";` là dấu hiệu **rút ngắn đường chạy bằng cách đảo chiều phụ thuộc sai**, dù test tính phí vẫn có thể xanh.

### 6.2. Wiring/DI: instance nào thực sự được tiêm?

Trong một DI container thực, lớp relay có thể được đăng ký nhiều tên:

```text
Trước (mô tả):
ShippingFeePolicy token
    -> ShippingFeeRelay
        -> DomesticShippingFeePolicy

Sau (mô tả):
ShippingFeePolicy token
    -> DomesticShippingFeePolicy
```

Phải kiểm tra mọi registration theo môi trường, request scope, feature flag, override theo tenant và test setup. Không để token trỏ tới lớp đã xóa hoặc khiến container tạo nhầm một implementation khác. Với code ví dụ tự tạo object, `buildCheckoutQuoteAfter` chính là wiring cần kiểm chứng.

### 6.3. Hành vi tại ranh giới

Đối chiếu cùng input và cùng implementation trước/sau: giá trị, lỗi, số lần gọi, side effect, định dạng kết quả và thứ tự kiểm tra. Trong ví dụ, relay chỉ chuyển tiếp đồng bộ, nên cả kết quả lẫn lỗi từ policy phải đi qua mà không bị biến đổi.

### 6.4. Khả năng thay thế

Tạo một fake policy hoặc policy thứ hai qua **cùng port**. Nếu `CheckoutQuoteService` vẫn hoạt động khi được tiêm fake, ranh giới contract chưa bị hardwire vào class cụ thể. Đây là bằng chứng runtime hữu ích, nhưng **chưa thay thế kiểm tra import graph**, vì một service vẫn có thể import SDK không cần thiết mà test fake không phát hiện.

## 7. Characterization tests: trước và sau cho kết quả giống nhau

Một bộ test đúng phải kiểm chứng **hợp đồng checkout**, không chỉ xác nhận relay đã biến mất khỏi sơ đồ. Các test Vitest dưới sử dụng những khai báo đã có ở phần trước và chạy cùng kịch bản trên hai cách wiring:

```ts
import { describe, expect, it } from "vitest";

type QuoteVariant = Readonly<{
  name: string;
  create(policy?: ShippingFeePolicy): CheckoutQuoteService;
}>;

const variants: QuoteVariant[] = [
  {
    name: "trước: policy qua relay",
    create(policy = new DomesticShippingFeePolicy()) {
      return new CheckoutQuoteService(new ShippingFeeRelay(policy));
    },
  },
  {
    name: "sau: policy được tiêm trực tiếp",
    create(policy = new DomesticShippingFeePolicy()) {
      return new CheckoutQuoteService(policy);
    },
  },
];

for (const variant of variants) {
  describe(variant.name, () => {
    it("giữ phí nội thành dưới ngưỡng", () => {
      expect(
        variant.create().quote({ subtotalVnd: 100_000, zone: "local" })
      ).toEqual({
        subtotalVnd: 100_000,
        zone: "local",
        shippingVnd: 20_000,
        payableVnd: 120_000,
      });
    });

    it("miễn phí đúng ngưỡng 300000", () => {
      expect(
        variant.create().quote({ subtotalVnd: 299_999, zone: "local" })
          .shippingVnd
      ).toBe(20_000);
      expect(
        variant.create().quote({ subtotalVnd: 300_000, zone: "local" })
      ).toMatchObject({ shippingVnd: 0, payableVnd: 300_000 });
    });

    it("vùng xa không được miễn phí ở đơn lớn", () => {
      expect(
        variant.create().quote({ subtotalVnd: 500_000, zone: "remote" })
      ).toMatchObject({
        shippingVnd: 50_000,
        payableVnd: 550_000,
      });
    });

    it("vẫn có thể tạo báo giá khi tiền hàng bằng 0", () => {
      expect(
        variant.create().quote({ subtotalVnd: 0, zone: "local" })
      ).toMatchObject({ shippingVnd: 20_000, payableVnd: 20_000 });
    });

    it("từ chối subtotal không hợp lệ trước khi tính phí", () => {
      for (const subtotalVnd of [-1, 1.5, NaN, Infinity]) {
        expect(() =>
          variant.create().quote({ subtotalVnd, zone: "local" })
        ).toThrow("INVALID_SUBTOTAL");
      }
    });

    it("từ chối vùng không được hỗ trợ", () => {
      expect(() =>
        variant.create().quote({
          subtotalVnd: 100_000,
          zone: "island" as DeliveryZone,
        })
      ).toThrow("UNSUPPORTED_ZONE");
    });

    it("từ chối tổng vượt số nguyên an toàn", () => {
      expect(() =>
        variant.create().quote({
          subtotalVnd: Number.MAX_SAFE_INTEGER,
          zone: "remote",
        })
      ).toThrow("AMOUNT_OVERFLOW");
    });
  });
}
```

Các ca này xác minh giá trị **theo hợp đồng**, không chỉ dùng `expect(before).toEqual(after)`. Nếu cả hai implementation cùng sai mức phí hoặc ngưỡng, so sánh trực tiếp trước/sau sẽ không đủ. Test kỳ vọng cụ thể giúp phân biệt **bảo toàn hành vi hiện hành** với **hành vi đúng theo quy tắc**.

Trong bài, không có I/O hoặc trạng thái toàn cục: quote là phép tính đồng bộ. Với hệ thống thật, test còn cần kiểm tra timeout, event, transaction và contract tại những điểm mà lớp trung gian từng có thể xử lý.

## 8. Test ranh giới: còn tiêm được policy thay thế không?

Bộ test ở mục 7 dùng cùng implementation phí thật. Để kiểm chứng **khả năng thay thế của port**, ta dùng fake `ShippingFeePolicy` ghi nhận lời gọi và tự quyết định kết quả. Đây là một cách phát hiện nếu checkout bị hardwire vào `DomesticShippingFeePolicy` trong quá trình bỏ relay.

```ts
import { describe, expect, it } from "vitest";

describe("ranh giới ShippingFeePolicy trước và sau", () => {
  const input: QuoteInput = {
    subtotalVnd: 100_000,
    zone: "remote",
  };

  for (const variant of variants) {
    it(variant.name + ": gọi policy đúng một lần", () => {
      const seen: QuoteInput[] = [];
      const fake: ShippingFeePolicy = {
        feeVnd(actual) {
          seen.push(actual);
          return 7_000;
        },
      };

      const quote = variant.create(fake).quote(input);
      expect(seen).toHaveLength(1);
      expect(seen[0]).toBe(input);
      expect(quote).toEqual({
        subtotalVnd: 100_000,
        zone: "remote",
        shippingVnd: 7_000,
        payableVnd: 107_000,
      });
    });

    it(variant.name + ": lỗi policy giữ nguyên", () => {
      const original = new Error("POLICY_UNAVAILABLE");
      const failing: ShippingFeePolicy = {
        feeVnd() {
          throw original;
        },
      };
      let caught: unknown;
      try {
        variant.create(failing).quote(input);
      } catch (error) {
        caught = error;
      }
      expect(caught).toBe(original);
    });

    it(variant.name + ": từ chối phí do policy trả sai", () => {
      for (const invalid of [-1, 0.5, NaN, Infinity]) {
        const fake: ShippingFeePolicy = {
          feeVnd: () => invalid,
        };
        expect(() => variant.create(fake).quote(input))
          .toThrow("INVALID_SHIPPING_FEE");
      }
    });

    it(variant.name + ": không gọi policy khi input đã sai", () => {
      let calls = 0;
      const fake: ShippingFeePolicy = {
        feeVnd() {
          calls += 1;
          return 0;
        },
      };
      expect(() =>
        variant.create(fake).quote({
          subtotalVnd: -1,
          zone: "remote",
        })
      ).toThrow("INVALID_SUBTOTAL");
      expect(calls).toBe(0);
    });
  }
});

describe("parse input tại boundary", () => {
  it("nhận dữ liệu hợp lệ", () => {
    expect(parseQuoteInput({
      subtotalVnd: 300_000,
      zone: "local",
    })).toEqual({
      subtotalVnd: 300_000,
      zone: "local",
    });
  });

  it("từ chối shape và giá trị sai", () => {
    expect(() => parseQuoteInput(null)).toThrow("INVALID_REQUEST");
    expect(() => parseQuoteInput("not-an-object"))
      .toThrow("INVALID_REQUEST");
    expect(() => parseQuoteInput({
      subtotalVnd: "100000",
      zone: "local",
    })).toThrow("INVALID_SUBTOTAL");
    expect(() => parseQuoteInput({
      subtotalVnd: 100_000,
      zone: "island",
    })).toThrow("UNSUPPORTED_ZONE");
  });
});
```

Trong đoạn test, `variants` là mảng khai báo ở mục 7. Có thể đặt hai khối `describe` trong cùng file test, hoặc import các định nghĩa và helper từ module phù hợp. Các ca test **không tự chạy trong tài liệu này**; chúng là ví dụ về phép kiểm tra cần triển khai tại dự án.

**Tại sao test fake quan trọng?**

- Một fake nhận được lời gọi chứng minh service có thể dùng implementation khác qua `ShippingFeePolicy`.
- `seen[0] === input` xác minh relay không tạo hoặc sửa một input mới trong hợp đồng đơn giản này.
- Lỗi policy được chuyển qua nguyên vẹn (chính xác **cùng object lỗi**), không bị dịch hoặc nuốt.
- Checkout từ chối kết quả sai và không gọi policy khi input đã sai; trách nhiệm validation vẫn ở đúng nơi.

Nhưng test này **không thể tự chứng minh hướng phụ thuộc của source code**. Một module vẫn có thể import SDK dù test chỉ dùng fake. Do đó phải có bước kiểm tra import graph riêng.

### Test wiring thật sự, không chỉ constructor trực tiếp

Nếu production dùng DI container, cần một integration test tạo **container đúng cấu hình production** rồi resolve `CheckoutQuoteService`, gọi `quote` với một input đặc trưng và kiểm tra kết quả. Cần xác nhận mọi module/tenant/environment liên quan đã đổi binding từ `ShippingFeeRelay` sang `DomesticShippingFeePolicy`.

Trong ví dụ không dùng framework DI, một phép kiểm tra wiring đơn giản là:

```ts
import { expect, it } from "vitest";

it("bootstrap mới trả chính sách phù hợp", () => {
  expect(buildCheckoutQuoteAfter().quote({
    subtotalVnd: 300_000,
    zone: "local",
  })).toEqual({
    subtotalVnd: 300_000,
    zone: "local",
    shippingVnd: 0,
    payableVnd: 300_000,
  });
});
```

Nó xác nhận tuyến bootstrap mới hoạt động, nhưng không chứng minh mọi đăng ký DI khác đã được dọn sạch. Khi có DI bằng token chuỗi, decorator, reflection hoặc dynamic import, hãy kiểm tra các reference ấy theo công cụ/framework thực tế.

## 9. Kiểm soát kiến trúc: đừng chỉ kiểm chứng kết quả chạy

Một codebase có thể **trả đúng số tiền** nhưng thiết kế phụ thuộc đã thay đổi từ tốt sang xấu. Ví dụ:

```text
Phụ thuộc dự định:
application/CheckoutQuoteService
          -> core/ports/ShippingFeePolicy

Phụ thuộc không mong muốn:
application/CheckoutQuoteService
          -> adapters/carrier/VendorSdkClient
          -> định dạng của nhà cung cấp
```

Để tránh điều đó, nên có quy tắc kiến trúc có thể kiểm tra tự động theo đúng công cụ của dự án:

- Module **core** không import **adapters**, **bootstrap** hoặc các package vendor.
- Module **application** không import SDK/vendor/adapters cụ thể khi đã có port bảo vệ ranh giới.
- Module **adapters** implement port của core và được phép import SDK cần thiết.
- Module **bootstrap** được phép biết các implementation để lắp ghép, không chứa quy tắc tính phí.

Một ví dụ rút gọn về quy tắc `no-restricted-imports` khi dùng ESLint flat config:

```js
// Minh họa một phần eslint.config.js.
// Tên alias/path cần điều chỉnh theo chính cấu trúc dự án.
export default [
  {
    files: ["src/core/**/*.ts", "src/application/**/*.ts"],
    rules: {
      "no-restricted-imports": ["error", {
        patterns: [
          {
            group: [
              "@vendor/**",
              "@app/adapters/**",
              "@app/bootstrap/**",
            ],
            message: "Core/application phải dùng port, không import adapter/SDK.",
          },
        ],
      }],
    },
  },
];
```

**Đây là một ví dụ cấu hình, không phải bộ luật đầy đủ có thể copy vào mọi repo.** Nó chỉ bắt những đường import khớp các pattern đã liệt kê; import tương đối (`../../adapters/...`), alias khác, `require`/dynamic import, cấu hình DI bằng tên chuỗi hoặc các phụ thuộc runtime ẩn cần được kiểm soát bằng rule bổ sung hoặc công cụ phân tích dependency graph phù hợp. Không được báo “đã kiểm chứng kiến trúc” chỉ vì chạy một rule không bao phủ các đường import thực tế.

### Kiểm chứng qua hai chiều

| Loại kiểm chứng | Trả lời câu hỏi nào? | Có thể bỏ sót gì? |
| --- | --- | --- |
| **Test kết quả** | Báo giá trước/sau có giữ phí, tổng, lỗi không? | Hướng import và DI trong môi trường khác |
| **Test port/fake** | Checkout còn thay được implementation và chuyển lỗi đúng không? | Adapter nào đang được dùng tại production |
| **Test DI/integration** | Bootstrap/container chọn implementation nào? | Import vi phạm kiến trúc nhưng chưa được dùng |
| **Static import/dependency rules** | Source code có tạo cạnh phụ thuộc bị cấm không? | Hành vi runtime, dynamic config, lỗi nghiệp vụ |
| **Contract tests của adapter** | Adapter có còn chuyển đổi và phát lỗi đúng hợp đồng không? | Toàn bộ lifecycle production hoặc sự cố mạng hiếm |
| **Quan sát sau triển khai** | Traffic, lỗi và thời gian phản hồi có thay đổi đáng kể không? | Những đường chạy chưa xuất hiện trong cửa sổ quan sát |

Một refactoring đáng tin cần **kết hợp** kiểm tra hành vi và kiến trúc. Không có một chỉ số đơn lẻ nào chứng minh lớp trung gian chắc chắn vô giá trị.

## 10. Phản ví dụ quan trọng: adapter nhỏ nhưng không nên xóa

Giả sử hệ thống có thêm một luồng lấy báo giá **thời gian thực** từ SDK của hãng vận chuyển. Đây là use case khác với `DomesticShippingFeePolicy` đồng bộ ở phần trên; nó nhận dữ liệu qua mạng và phải chuyển đổi hợp đồng vendor sang dữ liệu domain.

Ta định nghĩa port riêng cho luồng bất đồng bộ:

```ts
interface CarrierRatePort {
  quoteShippingVnd(input: QuoteInput): Promise<number>;
}

interface CarrierSdk {
  requestRate(payload: {
    service_zone: "CITY" | "RURAL";
    goods_total_vnd: number;
  }): Promise<unknown>;
}

class CarrierRateAdapter implements CarrierRatePort {
  constructor(private readonly sdk: CarrierSdk) {}

  async quoteShippingVnd(input: QuoteInput): Promise<number> {
    validateQuoteInput(input);

    const payload = {
      service_zone:
        input.zone === "local" ? "CITY" as const : "RURAL" as const,
      goods_total_vnd: input.subtotalVnd,
    };

    let response: unknown;
    try {
      response = await this.sdk.requestRate(payload);
    } catch {
      throw new Error("CARRIER_UNAVAILABLE");
    }

    if (response === null || typeof response !== "object") {
      throw new Error("INVALID_CARRIER_RATE");
    }
    const record = response as Record<string, unknown>;
    const fee = record.fee_vnd;
    if (
      record.currency !== "VND" ||
      typeof fee !== "number" ||
      !Number.isSafeInteger(fee) ||
      fee < 0
    ) {
      throw new Error("INVALID_CARRIER_RATE");
    }
    return fee;
  }
}
```

Mặc dù `CarrierRateAdapter` có một method public chính, nó thực hiện **nhiều trách nhiệm ranh giới cụ thể**:

1. Chuyển `DeliveryZone` nội bộ sang `service_zone` của vendor.
2. Chuyển tên trường `subtotalVnd` thành `goods_total_vnd` và trả phí bằng đồng VND.
3. Không tin toàn bộ response runtime của SDK; kiểm tra tiền tệ, kiểu và số nguyên an toàn.
4. Đổi lỗi mạng hoặc lỗi provider thành lỗi tích hợp `CARRIER_UNAVAILABLE` ở ranh giới.
5. Ngăn service phía trong phụ thuộc trực tiếp payload và định dạng response của vendor.

**Không nên xóa adapter này chỉ vì nó nằm giữa một service và SDK.** Nếu bỏ nó, code application sẽ phải biết các tên `service_zone`, `goods_total_vnd`, `fee_vnd` và quy tắc kiểm tra `currency`. Khi vendor đổi SDK, nhiều caller có thể phải sửa. Việc giữ adapter có thể tốn một lớp nhưng làm **giảm mức phụ thuộc vào nhà cung cấp**.

Hợp đồng của `CarrierRatePort` là `Promise<number>`, nên **không thể thay trực tiếp** vào `ShippingFeePolicy` đồng bộ mà giữ nguyên chữ ký. Nếu sản phẩm thật chuyển sang định giá bất đồng bộ, application service và các test phải thay theo một thay đổi thiết kế riêng. Đây là ví dụ **giữ ranh giới**, không phải đề nghị dùng adapter mạng trong refactoring thuần ở mục 5.

### Một adapter có thể chỉ một dòng mà vẫn có giá trị

Ngay cả khi adapter hiện chỉ `return sdk.quote(input)` và chưa có chuyển đổi, nó **có thể** là ranh giới hợp đồng có chủ đích (chẳng hạn core không được import kiểu vendor, cần fake adapter trong test và có kế hoạch đổi nhà cung cấp). Ngược lại, nếu nó không bảo vệ hợp đồng, không cô lập phụ thuộc và không có consumer nào cần, nó có thể là trung gian thừa. **Độ dài method không phải thước đo.**

### Test hợp đồng của adapter thay vì test số lớp

Đối với adapter thật, cần kiểm tra **ánh xạ sang SDK** và **lỗi đưa về hợp đồng nội bộ**. Một số ca minh họa Vitest:

```ts
import { describe, expect, it } from "vitest";

describe("CarrierRateAdapter: bảo vệ ranh giới vendor", () => {
  it("đổi vùng, tham số và kết quả về hợp đồng VND", async () => {
    const requests: unknown[] = [];
    const sdk: CarrierSdk = {
      async requestRate(payload) {
        requests.push(payload);
        return { currency: "VND", fee_vnd: 36_000 };
      },
    };

    const adapter = new CarrierRateAdapter(sdk);
    await expect(adapter.quoteShippingVnd({
      subtotalVnd: 100_000,
      zone: "local",
    })).resolves.toBe(36_000);

    expect(requests).toEqual([{
      service_zone: "CITY",
      goods_total_vnd: 100_000,
    }]);
  });

  it("không chấp nhận đơn vị tiền khác", async () => {
    const sdk: CarrierSdk = {
      async requestRate() {
        return { currency: "USD", fee_vnd: 36_000 };
      },
    };
    await expect(
      new CarrierRateAdapter(sdk).quoteShippingVnd({
        subtotalVnd: 100_000,
        zone: "remote",
      })
    ).rejects.toThrow("INVALID_CARRIER_RATE");
  });

  it("từ chối response thiếu giá trị hoặc phí âm", async () => {
    const badResponses: unknown[] = [
      null,
      { currency: "VND" },
      { currency: "VND", fee_vnd: -1 },
      { currency: "VND", fee_vnd: 12.5 },
    ];
    for (const response of badResponses) {
      const sdk: CarrierSdk = {
        async requestRate() { return response; },
      };
      await expect(
        new CarrierRateAdapter(sdk).quoteShippingVnd({
          subtotalVnd: 100_000,
          zone: "remote",
        })
      ).rejects.toThrow("INVALID_CARRIER_RATE");
    }
  });

  it("dịch lỗi kết nối thành lỗi tích hợp có nghĩa", async () => {
    const sdk: CarrierSdk = {
      async requestRate() {
        throw new Error("vendor connection failed");
      },
    };
    await expect(
      new CarrierRateAdapter(sdk).quoteShippingVnd({
        subtotalVnd: 100_000,
        zone: "remote",
      })
    ).rejects.toThrow("CARRIER_UNAVAILABLE");
  });
});
```

Nếu xóa `CarrierRateAdapter` và chuyển `sdk.requestRate` vào application, các test này **không nên đơn giản bị xóa theo**. Trước hết phải xác định **ai sẽ sở hữu** chuyển đổi vùng, đơn vị tiền, validation response và chính sách lỗi. Nếu không có nơi bảo vệ rõ ràng, việc xóa đang làm mất trách nhiệm.

Trong hệ thống thật, một test tích hợp ở sandbox/vendor hoặc contract test với fake server có thể cần thiết vì SDK và response ngoài có thể thay đổi. Test dùng fake ở đây chỉ chứng minh logic chuyển đổi của adapter trong phạm vi giả định.

## 11. Những ranh giới có thể biến mất khi xóa lớp trung gian

### 11.1. Ranh giới phân quyền

Một facade nhỏ có thể kiểm tra quyền trước khi gọi nghiệp vụ:

```ts
type QuoteAuthorization = Readonly<{
  ensureCanQuote(actorId: string): void;
}>;

class AuthorizedQuoteBoundary {
  constructor(
    private readonly quoteService: CheckoutQuoteService,
    private readonly authorization: QuoteAuthorization
  ) {}

  quoteFor(actorId: string, input: QuoteInput): CheckoutQuote {
    this.authorization.ensureCanQuote(actorId);
    return this.quoteService.quote(input);
  }
}
```

`AuthorizedQuoteBoundary` chỉ có một method nhưng nó **không** đơn thuần chuyển tiếp: nó đảm bảo quyền trước khi tính. Nếu xóa mà không chuyển trách nhiệm kiểm soát quyền sang API/application boundary thích hợp, một caller có thể gọi `CheckoutQuoteService.quote` trực tiếp và bỏ qua kiểm tra.

Việc kiểm tra quyền thuộc ranh giới nào tùy kiến trúc và threat model. Trong ví dụ, phép tính báo giá thuần không có thông tin nhạy cảm; nhưng ở sản phẩm thật, một bảng giá theo tenant hoặc khách hàng có thể cần phân quyền. **Phải kiểm tra cả đường bị từ chối**, không chỉ đường gọi thành công.

### 11.2. Ranh giới API tương thích

Một wrapper có thể giữ chữ ký cũ dù phần tính toán mới đã đổi:

```ts
class LegacyQuoteV1Api {
  constructor(
    private readonly service: CheckoutQuoteService
  ) {}

  // Hợp đồng v1 chỉ trả về phí, không phải cả CheckoutQuote.
  getShippingFeeV1(input: QuoteInput): number {
    return this.service.quote(input).shippingVnd;
  }
}
```

Lớp này có thể nhỏ nhưng **sở hữu hợp đồng v1**. Với client cũ đang dùng `getShippingFeeV1`, xóa lớp hoặc đổi kết quả từ `number` sang `CheckoutQuote` là **thay đổi API**, không phải Inline Class an toàn. Cần xác nhận thời hạn hỗ trợ, số consumer, kế hoạch deprecation/migration và contract tests.

Đừng đánh đồng `ShippingFeeRelay` thuần nội bộ với `LegacyQuoteV1Api` giữ định dạng đầu ra công khai. Cả hai có một method chính, nhưng **lý do tồn tại khác nhau**.

### 11.3. Ranh giới transaction và tính nhất quán

Một wrapper có thể được framework gắn annotation/decorator transaction, hoặc mở transaction khi gọi repository. Thân method nhìn như một dòng forwarding nhưng lifecycle transaction do **metadata/runtime** thực hiện. Bỏ wrapper có thể đổi commit boundary, isolation level, thứ tự phát event hoặc rollback.

Khi có database, cần xem annotation, interceptor, cấu hình container và transaction integration tests. Đặc biệt, không nên cho rằng việc bỏ một lớp không đổi thứ tự side effect chỉ vì phép tính trả về giống nhau.

### 11.4. Ranh giới audit, metrics và tracing

Một decorator có thể ghi audit log, correlation ID hoặc metric latency. Nếu xóa mà không chuyển trách nhiệm, kết quả nghiệp vụ vẫn đúng nhưng hệ thống mất dấu vết phục vụ giám sát và điều tra sự cố.

Mặt khác, không nên giữ một lớp `MetricsForwarder` rỗng nếu metrics đã được thu ở một boundary khác và không còn người dùng cụ thể. Cần chứng minh nơi mới đã đảm nhận **đúng sự kiện, nhãn, thời điểm và dữ liệu cần thiết**, đồng thời tránh log dữ liệu cá nhân không cần thiết.

### 11.5. Ranh giới timeout, retry và idempotency

Một tầng trung gian có thể cấu hình timeout, retry theo loại lỗi hoặc circuit breaker. Nếu xóa và cho gọi trực tiếp provider, ứng dụng có thể chờ vô hạn hoặc mất khả năng phục hồi đã được thiết kế.

Nhưng **retry không tự luôn đúng**: với lệnh có side effect như thu tiền hoặc tạo đơn, retry có thể thực hiện hành động hai lần nếu thiếu idempotency key hay đối soát. Khi di chuyển retry, cần bảo vệ semantics, số lần gọi và thứ tự của nó bằng contract/integration tests. Không áp dụng cùng chiến lược retry của một phép đọc giá thuần cho một lệnh thu tiền.

### 11.6. Ranh giới cache, scope và trạng thái

Một proxy có thể giữ cache theo tenant, tham số, version chính sách hoặc request scope. Nếu xóa và thay một implementation singleton, có thể rò dữ liệu giữa khách hàng; nếu bỏ cache, latency hoặc số lần gọi provider có thể thay đổi.

Trước khi xóa, ghi rõ:

- cache key bao gồm yếu tố nào (input, tenant, locale, policy version);
- cache hết hạn hoặc bị invalidation thế nào;
- scope của instance (mỗi request, worker, singleton);
- việc cùng một object được dùng ở nhiều request có an toàn không.

Nếu wrapper thật sự không lưu state và không thêm cache, những câu hỏi này có thể xác nhận **không áp dụng**; không cần tạo caching mới chỉ để giữ lớp.

### 11.7. Ranh giới chống phụ thuộc vào nhà cung cấp

Một adapter chuyển lỗi và payload vendor sang domain port giúp nhà cung cấp có thể thay đổi độc lập. Đây là **anti-corruption layer** có nhiệm vụ. Bỏ tầng này rồi import SDK từ domain/application có thể làm tăng coupling, tăng số nơi cần sửa khi API vendor đổi và làm test cần môi trường bên ngoài.

**Quy tắc thực dụng:** chỉ bỏ tầng gọi **không có trách nhiệm độc lập**; không bỏ một ranh giới cần bảo vệ chỉ vì nó nằm trên đường đi của lời gọi.

## 12. Những cách refactor Middle Man dễ gây hồi quy

### 12.1. Xóa relay rồi new implementation ngay trong service

`new DomesticShippingFeePolicy()` trong `CheckoutQuoteService` buộc application biết implementation cụ thể. Nếu policy trở thành adapter truy cập mạng, service có thể phải biết thêm SDK và cấu hình hạ tầng. Nên để **composition root** tạo implementation và tiêm qua port khi hợp đồng đó còn hữu ích.

Không phải mọi hàm thuần nhỏ đều cần DI/interface: nếu một phép toán không có implementation cần thay, không có boundary hoặc khả năng test đặc thù, một hàm module có thể đủ. Nhưng đừng **xóa cổng đang làm nhiệm vụ thật** chỉ vì đã xóa lớp relay.

### 12.2. Chỉ đổi tên Middle Man thành Facade/Manager

Một `ShippingFeeManager` chỉ thực hiện `return policy.feeVnd(input)` nhưng không sở hữu policy, chuyển đổi, validation hoặc contract riêng có thể vẫn là Middle Man. Tên lớp mang tính kiến trúc không chứng minh có trách nhiệm.

### 12.3. Gộp port và implementation rồi kéo theo import vòng

Nếu `ShippingFeePolicy` được chuyển vào module application còn adapter phải import application, và application lại import adapter để khởi tạo, có thể xuất hiện vòng phụ thuộc. Khi port là hợp đồng của core/use case, đặt port ở phía **bên cần hợp đồng**, và để bootstrap kết nối các bên cụ thể.

### 12.4. Xóa wrapper nhưng giữ hai công thức tính phí

Một số caller có thể chuyển sang `DomesticShippingFeePolicy` trực tiếp, còn caller khác tự dùng `subtotal >= 300_000 ? ...` trong service. Lúc đó có **hai nguồn sự thật**, dù relay không còn. Việc dọn dẹp nên bảo đảm mọi đường tính phí cùng dùng policy có hợp đồng phù hợp.

### 12.5. Dọn registration mà quên đường gọi động

DI container, plugin registry, reflection, queue consumer, cron job hoặc environment override có thể vẫn nhắc tên relay. Xóa class có thể khiến một worker chỉ chạy cuối tháng lỗi, dù test tính giá hàng ngày vẫn xanh. Cần tìm đường khởi tạo **theo runtime và cấu hình**, không chỉ reference TypeScript tĩnh.

### 12.6. Xóa public facade mà không xử lý consumer cũ

Một facade giữ định dạng/trường API v1 là một **hợp đồng tương thích**, ngay cả khi phần thân chỉ có một dòng. Khi chưa có kế hoạch ngừng hỗ trợ đã xác minh, không nên xóa để giảm số class.

### 12.7. Chuyển thứ tự kiểm tra và đổi loại lỗi ngoài ý muốn

Giả sử wrapper cũ kiểm tra quyền hoặc dữ liệu trước khi gọi delegate; sau khi inline, code kiểm tra sau lời gọi. Một input không hợp lệ có thể gây I/O, lỗi khác hoặc side effect trước khi bị từ chối. Test cần bao phủ **thứ tự validation** và tình huống thất bại, không chỉ kết quả thành công.

### 12.8. Coi test xanh là bằng chứng kiến trúc đã giữ nguyên

Unit tests có thể chỉ mock `ShippingFeePolicy` và không kiểm tra service import trực tiếp vendor SDK ở một method khác. Ngược lại, lint kiến trúc sạch không chứng minh adapter trả đúng VND hoặc lỗi provider được xử lý. **Hai trục hành vi và phụ thuộc phải được kiểm tra riêng.**

### 12.9. Tạo một abstraction mới không có nhu cầu để thay relay cũ

Xóa `ShippingFeeRelay` rồi thêm `IFeeMediator`, `DefaultFeeMediator` và `FeeMediatorFactory` chỉ vì “có thể thay nhiều implementation về sau” có thể tăng **Speculative Generality**. Với một phép tính ổn định, hãy dùng abstraction nhỏ nhất cần thiết và chứng minh lợi ích bằng use case thật.

### 12.10. Xóa mọi test liên quan đến wrapper quá sớm

Khi relay bị xóa, các test chỉ xác nhận “relay chuyển tiếp” có thể hết nhiệm vụ. Nhưng test **hợp đồng của checkout**, **port**, **adapter** hoặc **API tương thích** vẫn cần giữ. Dọn test theo **trách nhiệm đã kết thúc**, không theo tên lớp bị xóa.

## 13. Lập bảng trách nhiệm và so sánh ranh giới trước/sau

Một bản kiểm chứng tốt không chỉ viết “đã xóa class A”. Nó phải trả lời **trách nhiệm của A chuyển về đâu, và những phụ thuộc nào thay đổi**.

Mẫu dùng cho code review:

| Hạng mục cần xác minh | Trước thay đổi | Sau thay đổi | Bằng chứng chấp nhận |
| --- | --- | --- | --- |
| Ai sở hữu quy tắc phí? | `DomesticShippingFeePolicy` | Không đổi | Test phí/ngưỡng/biên |
| Core gọi qua hợp đồng nào? | `ShippingFeePolicy` | Không đổi | Import graph, type/contract |
| Đối tượng trung gian | `ShippingFeeRelay` | Không còn ở production | Call sites + DI bindings |
| Ai tạo implementation? | Bootstrap | Bootstrap | Test wiring đúng môi trường |
| Parser input | `parseQuoteInput` | Không đổi | Negative input tests |
| Kiểm tra phí và tổng | `CheckoutQuoteService` | Không đổi | Test invalid fee/overflow |
| Error từ policy | Relay trả nguyên lỗi | Service nhận nguyên lỗi | Test identity hoặc mapping theo contract |
| Dữ liệu vendor | Không có trong use case thuần | Vẫn không có | Cấm import SDK ở core/application |
| Tương thích bên ngoài | Không có client dùng relay | Vẫn không có | Kiểm tra public exports, DI, dynamic consumer |
| Đo lường vận hành | Relay không có metrics riêng | Không mất metric nào | Kiểm tra config/trace khi áp dụng thật |

Nếu một dòng bảng không thể trả lời, đừng mặc định là “không áp dụng”. Đó có thể là **khoảng trống cần điều tra** trước khi xóa code trên production.

### Định nghĩa tiêu chí chấp nhận có thể quan sát

Với ví dụ, có thể ghi:

```text
Scope:
  Bỏ ShippingFeeRelay trong luồng báo giá nội bộ.

Hành vi phải giữ:
  local < 300000: 20000 VND
  local >= 300000: 0 VND
  remote: 50000 VND
  input sai: INVALID_SUBTOTAL hoặc UNSUPPORTED_ZONE
  fee trả sai: INVALID_SHIPPING_FEE
  tổng tràn: AMOUNT_OVERFLOW

Ranh giới phải giữ:
  CheckoutQuoteService phụ thuộc ShippingFeePolicy.
  Policy được chọn ở bootstrap.
  Không đưa SDK/adapter cụ thể vào core hoặc application.
  Không bỏ validation tại input boundary.

Cấu hình phải thay:
  Bỏ registration và import ShippingFeeRelay.
  Tiêm DomesticShippingFeePolicy vào ShippingFeePolicy.

Không nằm trong phạm vi:
  Đổi giá phí, thay carrier, thêm cache hoặc thay API công khai.
```

Phần “không nằm trong phạm vi” giúp tránh việc tiện tay sửa nhiều điều và khó phân biệt nguyên nhân hồi quy. Nếu trong lúc kiểm tra phát hiện relay thật ra chứa hành vi khác, nên **xem lại kế hoạch** thay vì ép kết quả cho đúng giả định ban đầu.

### Chỉ số cần đọc đúng cách

| Tín hiệu/chỉ số | Có thể phản ánh | Không đủ để chứng minh |
| --- | --- | --- |
| Giảm một lớp và một DI binding | Ít điểm chuyển tiếp hơn | Không mất bảo mật hoặc tương thích |
| Giảm độ sâu đường gọi runtime | Dễ theo dõi hơn, ít lớp phải mở | Đồ thị import đang tốt hơn |
| Service vẫn chỉ import một port | Có thể giữ inversion of control | Adapter/runtime wiring thực tế đúng |
| Số file phải sửa khi đổi policy giảm | Ít Shotgun Surgery hơn | Policy đúng nghiệp vụ |
| Số lượng test fake đi qua port | Khả năng thay thế được bảo vệ phần nào | Production chắc chắn dùng implementation mong muốn |
| Số lần gọi SDK hoặc latency | Có thể thay đổi do bỏ proxy/cache | Mọi tác dụng phụ và lỗi đã tương đương |
| Số lần đổi wrapper theo lịch sử commit | Có thể là tầng chỉ chạy theo API khác | Một tầng forwarding có thể giữ contract rất quan trọng |
| Tỷ lệ lỗi sau phát hành | Chỉ báo hồi quy thực tế | Không thay thế contract tests trước khi phát hành |

Các metric như fan-in/fan-out, độ sâu dependency graph, số LOC, số class hoặc thời gian build là **manh mối**. Một adapter có nhiều fan-in và ít code có thể vẫn đáng giữ vì nó tập trung một ranh giới vendor; một lớp chỉ có một caller có thể là gateway bảo mật quan trọng. Không đặt ngưỡng tự động “method dài dưới 3 dòng là xóa”.

## 14. Quy trình gỡ Middle Man có kiểm chứng

Một quy trình theo thứ tự giảm rủi ro:

1. **Chốt phạm vi và owner.** Xác nhận lớp nghi vấn, các caller, lý do tồn tại lịch sử và hệ thống nào sở hữu nó. Viết câu “lớp này chịu trách nhiệm...” mà không chỉ lặp tên method nó gọi. Nếu không có câu trả lời, khảo sát thêm.
2. **Tìm toàn bộ đường phụ thuộc.** Đọc constructor, public exports, DI registration, reflection, plugins, cấu hình theo môi trường và caller ngoài repo (nếu có). Kiểm tra cả những chỗ test/mock đang bind qua lớp trung gian.
3. **Phân loại hành vi của lớp.** Thuần forwarding hay có mapping, quyền, transaction, audit, retry, cache, translation lỗi, timeouts, scope hoặc public compatibility? Với mỗi trách nhiệm, xác định nó cần giữ ở đâu.
4. **Vẽ hai sơ đồ.** Một sơ đồ cho runtime call chain; một cho source import graph. Đánh dấu ranh giới cho phép: core port, application orchestration, adapter và bootstrap.
5. **Ghi hợp đồng và test hiện hành.** Bao gồm giá trị thành công, lỗi, side effect, thứ tự validation, số lần gọi, input biên và các case bị từ chối. Bảo vệ public API và dynamic consumer nếu có.
6. **Chọn thay đổi nhỏ nhất.** Với relay thuần, sửa bootstrap để tiêm implementation hiện có qua port, chuyển tất cả caller rồi xóa relay. Với adapter/facade có trách nhiệm, không xóa trước khi có cơ chế thay thế được kiểm chứng.
7. **Kiểm tra static boundaries.** Đảm bảo application/core không import adapter hoặc vendor trái thiết kế; không tạo vòng phụ thuộc; port vẫn ở owner phù hợp. Dùng quy tắc lint/dependency graph được cấu hình theo repo thật.
8. **Kiểm tra wiring và contract.** Chạy unit/characterization, fake policy, DI integration, contract của adapter/API tương thích và các luồng thất bại cần thiết trong dự án thực tế.
9. **Dọn dấu vết đã nghỉ.** Xóa class/constructor không cần, import, token DI, registration, mock, tài liệu và test **chỉ** bảo vệ tầng đã xóa. Giữ những test bảo vệ hợp đồng vẫn sống.
10. **Quan sát sau triển khai.** Theo dõi lỗi theo đường gọi, latency, telemetry, các biến thể tenant/region và khả năng khôi phục. Nếu hành vi ngoài dự tính thay đổi, sử dụng kế hoạch rollback hoặc fix-forward phù hợp với môi trường.

### Phân biệt refactoring thuần với thay đổi kiến trúc/hành vi

Việc bỏ `ShippingFeeRelay` thuần và tiêm cùng policy có thể là **refactoring giữ hành vi** theo hợp đồng đã kiểm chứng. Những việc sau không còn cùng phạm vi:

- Đổi `DomesticShippingFeePolicy` sang hãng vận chuyển tính giá động.
- Chuyển từ `ShippingFeePolicy.feeVnd` đồng bộ sang `CarrierRatePort.quoteShippingVnd` bất đồng bộ.
- Bỏ kiểm tra `Number.isSafeInteger` vì nghĩ provider luôn trả số đúng.
- Đổi phí vùng remote hoặc ngưỡng miễn phí.
- Xóa wrapper đang cấp quyền, transaction hoặc tương thích API.

Chúng có thể là thay đổi cần thiết trong một dự án, nhưng phải được ghi **riêng** với tiêu chí chấp nhận, người phê duyệt và test theo trách nhiệm mới.

### Khi cần rollback

Nếu production sau khi xóa relay xuất hiện lỗi, việc khôi phục có thể là deploy lại phiên bản trước hoặc khôi phục binding đúng. Nhưng nếu đã xóa một adapter chứa state, cache hoặc compatibility behavior, rollback có thể cần khôi phục cấu hình, dữ liệu hoặc client cùng lúc. Vì vậy kế hoạch rollback phải dựa trên **thực tế triển khai**, không chỉ câu “git revert là đủ”.

## 15. Bài tập tình huống và gợi ý giải

### Tình huống A — một lớp chỉ có một dòng

`ShippingFeeRelay` implement `ShippingFeePolicy`, gọi `delegate.feeVnd(input)` rồi trả lại kết quả, không có side effect hoặc consumer riêng. Checkout service vốn nhận `ShippingFeePolicy` qua constructor.

**Hỏi:** Thay đổi nhỏ nhất là gì?

Gợi ý: đổi bootstrap/DI từ relay sang `DomesticShippingFeePolicy`, giữ `ShippingFeePolicy` và service nguyên hợp đồng, kiểm tra tất cả caller rồi xóa relay. Test trước/sau về phí, lỗi và wiring; không tự chuyển `new DomesticShippingFeePolicy()` vào service.

### Tình huống B — adapter nhỏ nhưng dịch mã lỗi

Một lớp `PaymentAdapter` có một method, gọi SDK để thu tiền, đổi lỗi timeout thành `PAYMENT_UNKNOWN` và giữ idempotency key. Reviewer muốn xóa vì “chỉ gọi một method”.

**Hỏi:** Có thể bỏ ngay không?

Gợi ý: không. Lớp đang sở hữu **ranh giới payment provider** và semantics của giao dịch. Nếu chuyển nhiệm vụ đi, phải có nơi giữ đúng error contract, idempotency và khả năng đối soát. Với thu tiền, retry ngây thơ có thể gây thanh toán kép.

### Tình huống C — DI token vẫn trỏ lớp cũ

Code đã bỏ `ShippingFeeRelay` và sửa test đơn vị, nhưng cấu hình worker production vẫn resolve token `shipping-fee` thành tên relay qua reflection.

**Hỏi:** Loại test/kiểm tra nào thiếu?

Gợi ý: thiếu kiểm chứng **wiring/runtime configuration** theo môi trường. Unit test service không tạo container production nên không thấy lỗi. Cần kiểm tra dynamic registration, worker startup và các cấu hình deployment liên quan.

### Tình huống D — test xanh nhưng import xấu đi

Sau refactor, `CheckoutQuoteService` trực tiếp import SDK của hãng vận chuyển; unit test dùng mock SDK vẫn xanh và giá đúng.

**Hỏi:** Vì sao không nên coi đây là thành công?

Gợi ý: hướng phụ thuộc đang có nguy cơ bị đảo ngược: application gắn với định dạng và vòng đời của vendor. Nên giữ port do core/use case sở hữu và adapter thực thi port, bootstrap chọn implementation. Kết hợp test hành vi và kiến trúc.

### Tình huống E — facade v1 có một method

`LegacyQuoteV1Api.getShippingFeeV1` trả về `number`, trong khi API mới trả object có nhiều trường. Một số client ngoài vẫn dùng v1.

**Hỏi:** Lớp v1 là Middle Man cần xóa không?

Gợi ý: nó có trách nhiệm **tương thích công khai**, không thể đánh giá bằng số dòng. Có thể đánh dấu deprecation và lên kế hoạch migration, nhưng không xóa hợp đồng trước khi các nghĩa vụ hỗ trợ đã được xử lý.

### Tình huống F — wrapper gắn transaction bằng annotation

Một service Java/Kotlin có method chỉ `return delegate.save(order)`, nhưng method được annotation `@Transactional`. Nhóm xóa wrapper để gọi repository trực tiếp.

**Hỏi:** Cần xác minh thêm gì?

Gợi ý: transaction có thể được mở qua proxy/interceptor dù thân method chỉ một dòng. Cần xác định transaction boundary, isolation, rollback, thứ tự event và test tích hợp. Không kết luận annotation không có tác dụng vì không thấy code trong method.

### Tình huống G — wrapper cache theo tenant

Một proxy báo giá lưu cache có key `(tenantId, zone, subtotal, policyVersion)` và TTL rõ ràng. Nếu xóa, hệ thống sẽ gọi provider nhiều hơn.

**Hỏi:** Việc xóa có được gọi là hành vi không đổi không?

Gợi ý: chưa đủ. Giá trị trả về có thể giống nhau trong test thuần, nhưng latency, chi phí I/O, rate limit và fallback có thể đổi. Phải xác định cache có vai trò thật, điều kiện stale, dữ liệu tenant và nơi chuyển trách nhiệm nếu muốn bỏ proxy.

### Tình huống H — bỏ wrapper nhưng còn giữ interface

Sau khi xóa relay, một người đề xuất xóa luôn `ShippingFeePolicy` vì “chỉ còn một implementation”.

**Hỏi:** Nên đánh giá theo tiêu chí nào?

Gợi ý: xem port có bảo vệ core khỏi implementation bên ngoài, giúp mock/fake, cho phép policy theo tenant hay bảo đảm ranh giới tổ chức không. Nếu chỉ là speculative interface cho một hàm nội bộ không cần thay, có thể xem xét đơn giản hóa tiếp, **nhưng đó là một quyết định khác** với việc xóa relay.

### Tình huống I — wrapper gắn audit và quyền

`QuoteAccessFacade.quoteFor(actorId, input)` kiểm tra role, ghi audit rồi gọi service. Sau khi bỏ facade, endpoint mới gọi trực tiếp service và trả đúng giá.

**Hỏi:** Những test và đối chiếu nào cần có?

Gợi ý: test cả người **không có quyền**, audit event và thứ tự kiểm tra trước I/O, không chỉ giá của người được phép. Rà soát quyền qua mọi endpoint/worker và nơi trách nhiệm đã được chuyển; không được xem giá đúng là đủ.

### Tình huống J — adapter đổi kiểu tiền

Vendor trả `amount_cents` bằng USD, trong khi core cần `feeVnd`. Một forwarding class đang quy đổi tỷ giá ở thời điểm đặt hàng và ghi giá trị đã chốt. Có thể bỏ nó để gọi vendor trực tiếp không?

Gợi ý: không thể chỉ bỏ đường chuyển tiếp. Tỷ giá, đơn vị tiền, thời điểm chốt và cách làm tròn là **chính sách có hậu quả tài chính**. Cần xác định owner, snapshot dữ liệu lịch sử, kiểm thử biên và hợp đồng đổi tiền trước khi thiết kế lại ranh giới.

## 16. Checklist cuối: đã bỏ tầng thừa mà không phá ranh giới?

### Chứng minh tầng đó thật sự thừa

- Đã đọc toàn bộ thân method, constructor, annotation, decorator và cấu hình liên quan chưa?
- Có khả năng caller động, public API, DI token, plugin hoặc client ngoài vẫn cần lớp này không?
- Lớp có xử lý mapping, lỗi, quyền, transaction, cache, audit, tracing, retry, timeout hoặc lifecycle nào không?
- Có phân biệt **interface/port đang cần** với **forwarding implementation có thể bỏ** không?

### Giữ hướng phụ thuộc

- Sau khi xóa, application/core có còn phụ thuộc **hợp đồng phù hợp**, thay vì class vendor/hạ tầng không?
- Composition root có tiếp tục sở hữu việc chọn implementation và scope không?
- Đã xem import graph, dynamic registration, DI configuration, alias/module export và nguy cơ vòng phụ thuộc chưa?
- Có giữ adapter/anti-corruption layer khi nó đang chuyển đổi nghĩa dữ liệu và cách lỗi của bên ngoài không?

### Giữ hành vi và an toàn

- Các test đã đối chiếu input, output, giá trị biên, lỗi và thời điểm validation chưa?
- Có test fake đảm bảo port vẫn thay được implementation, và test integration đảm bảo wiring production đúng không?
- Đã bảo vệ hợp đồng API v1, các side effect cần thiết và đường lỗi/không có quyền chưa?
- Nếu có I/O, đã xem timeout, idempotency, retry, transaction và khả năng phục hồi chưa?
- Đã bỏ registration, import và test chỉ dành cho relay nghỉ hưu, nhưng giữ lại test của các hợp đồng còn sống chưa?

### Chứng minh lợi ích

- Người đọc có phải mở ít tầng chuyển tiếp hơn mà vẫn nhận biết rõ nơi giữ quy tắc không?
- Một lần thay chữ ký port hoặc policy có cần sửa ít nơi hơn không?
- Có tránh tạo thêm Lazy Class, Speculative Generality hoặc đường coupling mới không?
- Quyết định cuối cùng có dựa trên trách nhiệm, test và phụ thuộc, **không chỉ số LOC hoặc số forwarding method** không?

**Điểm cần nhớ:** Khi loại bỏ **Middle Man**, thành công không chỉ là xóa một lớp và rút ngắn call chain. Cần chứng minh **hành vi được giữ, hợp đồng còn sống, dependency direction không bị đảo sai và các ranh giới an toàn vẫn có chủ sở hữu**. Có thể bỏ `ShippingFeeRelay` thuần mà giữ `ShippingFeePolicy`; nhưng không nên bỏ adapter, facade tương thích hoặc decorator đang bảo vệ hệ thống chỉ vì chúng cũng nằm giữa hai lời gọi.
