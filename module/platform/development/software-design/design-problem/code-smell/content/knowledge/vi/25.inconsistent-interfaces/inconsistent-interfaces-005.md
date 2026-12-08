# Tách giao diện hoặc bộ chuyển đổi để cô lập khác biệt cần giữ

Một nhóm đang tích hợp hai hãng vận chuyển. Hãng A trả phí và số ngày giao hàng ngay khi gọi API. Hãng B chỉ tiếp nhận yêu cầu, trả một mã theo dõi và gửi phí qua callback sau đó. Để hai hãng “cùng giao diện”, code cũ bắt cả hai phải implement `quote(): Promise<ShippingQuote>`. Adapter của hãng B trả `feeVnd = 0` cùng `etaDays = 0` khi chưa có kết quả, khiến checkout hiểu nhầm rằng đơn hàng đã có báo giá miễn phí.

Đây là ví dụ của **Inconsistent Interfaces** (*giao diện thiếu thống nhất*) nhưng bài toán không đơn giản là ép tất cả method có cùng tên. Có hai loại khác biệt: **khác biệt biểu diễn** như `weight_g` so với `weight_kg` có thể được **cô lập bằng Adapter**; **khác biệt ngữ nghĩa** như *trả giá ngay* so với *chỉ xác nhận đã nhận yêu cầu* phải được **giữ rõ trong hợp đồng**, có thể bằng việc **tách giao diện** hoặc dùng kiểu kết quả phân biệt trạng thái.

Bài thuộc chương **Giao diện thiếu thống nhất** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module rèn cách nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, kiểm chứng rủi ro trách nhiệm và khả năng bảo trì bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring thay vì sửa máy móc. Trọng tâm bài này là **tách giao diện hoặc bộ chuyển đổi để cô lập khác biệt cần giữ**: chuẩn hóa những gì thực sự tương đương, công khai những gì không tương đương và bảo vệ consumer khỏi sự mơ hồ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện giao diện thiếu nhất quán qua tên, tham số, kiểu, thứ tự, trạng thái và điều kiện lỗi.
2. Phân biệt **khác biệt cú pháp/biểu diễn** với **khác biệt khả năng và thời điểm hoàn thành** không thể chuẩn hóa một cách trung thực.
3. Chọn giữa **Rename/Align Methods, Adapter, Interface Segregation, Facade và Anti-corruption Layer** theo ranh giới trách nhiệm.
4. Thiết kế các port có **hợp đồng chính xác**: trả báo giá sẵn sàng khác với trả mã yêu cầu đang xử lý.
5. Dùng **kiểu kết quả phân biệt trạng thái** thay vì `null`, số `0` hay exception giả để che một khả năng chưa có.
6. Viết test cho mapping đơn vị, contract, lỗi, compatibility, callback và các trạng thái bất đồng bộ.
7. Thực hiện migration giao diện an toàn, giữ API cũ khi cần và chỉ version khi semantics quan sát được thực sự thay đổi.

## 1. Nhất quán là nhất quán về ý nghĩa, không chỉ chữ ký

Hai phương thức có thể trông khác nhau nhưng thực hiện **cùng một hợp đồng**:

~~~typescript
// API A (minh họa): trọng lượng tính bằng gram.
carrierA.quote({ zone_code: "L", weight_g: 1250 });

// API B (minh họa): trọng lượng tính bằng kilogram dạng thập phân.
carrierB.requestRate({
  region: "near",
  weight_kg: "1.250",
  client_request_id: "quote-17"
});
~~~

Chúng khác **tên trường, đơn vị và cả mô hình thời gian**. Hai khác biệt đầu có thể map nếu biết chính xác ý nghĩa, miền giá trị và độ chính xác. Khác biệt thứ ba phải được giữ: lời gọi đầu có thể trả `feeVnd`; lời gọi thứ hai mới chỉ xác nhận **yêu cầu được tiếp nhận**.

Một giao diện tốt trả lời rõ:

- **Đầu vào biểu thị gì?** Vùng giao, trọng lượng, đơn vị, ID và nguồn tin cậy.
- **Đầu ra cam kết gì?** Giá cuối, giá tạm tính, yêu cầu đang chờ hay lỗi?
- **Khi nào thao tác hoàn thành?** Sau response của HTTP call hay sau event/webhook?
- **Lỗi nào có thể xuất hiện?** Input invalid, nhà cung cấp từ chối, timeout, duplicate request, trạng thái chưa sẵn sàng.
- **Ai sở hữu vòng đời?** Use case, domain object, adapter bên ngoài hay workflow bất đồng bộ?

Đặt tên method giống nhau nhưng đưa ra các cam kết khác nhau là **nhất quán giả**. Ngược lại, hai method có tên khác nhau vì chúng có **ý nghĩa khác nhau** có thể là thiết kế đúng.

### 1.1. Dấu hiệu cần điều tra

| Biểu hiện | Nguy cơ | Điều cần xác minh |
| --- | --- | --- |
| Cùng nghiệp vụ, nơi dùng `calculateFee`, nơi dùng `getCost` | Consumer phải nhớ API của từng class | Có thật cùng một trách nhiệm và cùng semantics không? |
| Tham số lúc là gram, lúc là kilogram hoặc ngược thứ tự | Truyền nhầm đơn vị và dữ liệu | Adapter/value object có thể chuẩn hóa không? |
| `0` vừa là giá miễn phí vừa là “chưa có giá” | Thanh toán sai hoặc báo cáo sai | Cần trạng thái `PENDING` riêng không? |
| Một implementation ném `NotSupported` cho nửa interface | Interface quá rộng so với khả năng thực | Nên tách port theo năng lực không? |
| Mỗi controller có `if (provider === ...)` để parse JSON | Vendor knowledge lan vào core | Nên có adapter tại biên nào? |
| API V1 và V2 khác tên trường/`null` | Consumer cũ bị phá khi đổi domain | Cần serializer theo phiên bản không? |
| Method trả `Promise<void>` ở một provider nhưng trả receipt ở provider khác | Caller không biết thao tác hoàn thành tới đâu | Cần đặt lại contract/lifecycle không? |
| Cùng interface nhưng một adapter làm retry, một adapter không | Side effect và idempotency khác nhau | Ai sở hữu retry policy và boundary transaction? |

Không kết luận mọi khác biệt đều là smell. **Sự khác biệt có chủ đích và có contract rõ ràng** có thể phải giữ nguyên để không làm sai nghiệp vụ.

## 2. Hai loại khác biệt: representation và semantics

### 2.1. Khác biệt có thể chuẩn hóa

Một phép chuyển đổi có ý nghĩa khi hai dạng dữ liệu biểu thị **cùng một thực thể hoặc giá trị**:

| Trong core | Ở biên ngoài | Cách cô lập |
| --- | --- | --- |
| `zone: "LOCAL"` | `zone_code: "L"` | Ánh xạ enum có kiểm chứng |
| `weightGrams: 1250` | `weight_kg: "1.250"` | Chuyển đơn vị không mất thông tin được hỗ trợ |
| `feeVnd: 45000` | `total_vnd: 45000` | Đổi tên, kiểm tra số nguyên và đơn vị |
| `etaDays: 3` | `eta_days: 3` | Chuyển tên có contract |
| Lỗi vendor `BAD_ZONE` | Lỗi miền `UnsupportedDeliveryZone` | Error mapping theo bảng chính sách |

Adapter có thể che những khác biệt này khỏi core nếu mapping **đầy đủ, minh bạch và giữ chính xác dữ liệu**. Một mapping mất đơn vị, precision hoặc trạng thái sẽ không còn là refactoring thuần túy.

### 2.2. Khác biệt cần giữ vì không tương đương

| Khác biệt | Vì sao không được ép bằng một đổi tên đơn giản? | Hướng thiết kế |
| --- | --- | --- |
| A trả báo giá ngay, B trả ticket chờ callback | Ticket **không phải** giá | Port riêng hoặc outcome `READY/PENDING` |
| Một carrier nhận tạo nhãn, carrier khác chỉ báo giá | Khả năng thật khác nhau | Tách giao diện theo khả năng |
| Một API trả *estimated fee*, API kia trả *committed fee* | Mức cam kết khác | Kiểu và tên method bộc lộ semantics |
| Một thao tác idempotent, thao tác kia có side effect lặp | Retry có thể gây ghi trùng | Tách operation/policy idempotency |
| Một bên hỗ trợ hủy, bên kia không | `cancel()` không thể triển khai trung thực | Tách `Cancellable` hoặc khai báo capability rõ |
| Một thao tác đồng bộ transaction, thao tác kia eventual | Không cùng thứ tự quan sát dữ liệu | Contract trạng thái và event riêng |

**Nguyên tắc:** Adapter chỉ nên tạo *sự tương đương thực*. Nếu dữ liệu/hành vi không tương đương, cần **thể hiện sự khác biệt trong type, method, trạng thái hoặc boundary**, không giấu vào fallback.

## 3. Chẩn đoán trước refactoring: một giao diện đánh đồng hai lời hứa

Giả sử ứng dụng yêu cầu báo giá vận chuyển theo vùng `LOCAL/REMOTE` và khối lượng nguyên gram. Hãng A trả `total_vnd` và `eta_days` trong response. Hãng B trả `ticket` để lấy kết quả khi callback đến.

~~~typescript
type Zone = "LOCAL" | "REMOTE";

type QuoteInput = Readonly<{
  zone: Zone;
  weightGrams: number;
}>;

type ShippingQuote = Readonly<{
  feeVnd: number;
  etaDays: number;
}>;

// Thiết kế cũ: mọi provider bắt buộc trả giá ngay.
interface UniversalQuoteProvider {
  quote(input: QuoteInput): Promise<ShippingQuote>;
}
~~~

Đây là **giao diện sai về cam kết** nếu có provider chỉ hỗ trợ yêu cầu bất đồng bộ. Một đoạn code đáng nghi:

~~~typescript
class BetaFakeQuoteAdapter implements UniversalQuoteProvider {
  constructor(private readonly beta: BetaCarrierSdk) {}

  async quote(input: QuoteInput): Promise<ShippingQuote> {
    await this.beta.requestRate({
      region: input.zone === "LOCAL" ? "near" : "far",
      weight_kg: String(input.weightGrams / 1000),
      client_request_id: "temp"
    });

    // Sai: chưa có giá nhưng tạo một giá hợp lệ giả.
    return { feeVnd: 0, etaDays: 0 };
  }
}
~~~

`BetaCarrierSdk` sẽ được định nghĩa ở phần ví dụ sau. Đoạn này **cố ý là phản ví dụ, không được dùng cho production**. Ngoài việc đánh đồng `PENDING` với miễn phí, nó còn dùng cùng `client_request_id: "temp"` cho nhiều lời gọi và có thể làm mất ý nghĩa idempotency/correlation của provider.

Một caller có thể viết:

~~~typescript
const quote = await provider.quote(input);
if (quote.feeVnd === 0) {
  showFreeShippingBadge();
}
~~~

Với A, `0` có thể là phí thật. Với B, `0` giả làm UI nói sai rằng **đã có giá miễn phí**. Đây không phải lỗi naming; đây là **lỗi contract** có thể tác động kết quả checkout.

### 3.1. Bản đồ rò rỉ khác biệt

~~~mermaid
flowchart TD
  OLD["UniversalQuoteProvider.quote() → ShippingQuote"] --> A["Carrier A: có fee + ETA"]
  OLD --> B["Carrier B: chỉ có ticket"]
  B --> FAKE["Adapter giả fee=0, ETA=0"]
  FAKE --> WRONG["Checkout hiểu nhầm: đã có giá"]
~~~

Hãy xác định **thông tin nào chưa tồn tại** trước khi chọn kiểu trả về. Không thể “normalize” một mức phí mà provider chưa tính.

## 4. Thiết kế đích: tách hai port theo khả năng thật

Nếu use case có hai đường nghiệp vụ — lấy báo giá ngay và gửi yêu cầu chờ — hãy diễn đạt bằng **hai contract nhỏ**.

~~~typescript
type ShippingQuote = Readonly<{
  feeVnd: number;
  etaDays: number;
}>;

type QuoteInput = Readonly<{
  zone: "LOCAL" | "REMOTE";
  weightGrams: number;
}>;

// Cam kết trả báo giá đã sẵn sàng khi Promise resolve.
interface InstantRatePort {
  quote(input: QuoteInput): Promise<ShippingQuote>;
}

// Chỉ cam kết provider đã tiếp nhận yêu cầu.
type PendingReceipt = Readonly<{
  providerReference: string; // nội bộ, không trả thẳng client
}>;

interface DeferredRatePort {
  submit(
    input: QuoteInput,
    correlationId: string
  ): Promise<PendingReceipt>;
}
~~~

Hai interface không cố mang tất cả khả năng. `InstantRatePort` **không đòi** `submit()`, và `DeferredRatePort` **không hứa** `quote()` trả giá khi provider chỉ có ticket.

### 4.1. Đường luồng sau khi tách

~~~mermaid
flowchart LR
  UI["API / Use case"] --> SELECT{"Chọn nguồn giá"}
  SELECT -->|A| INSTANT["InstantRatePort"]
  SELECT -->|B| DEFER["DeferredRatePort"]
  INSTANT --> AADAPTER["AlphaAdapter"]
  DEFER --> BADAPTER["BetaAdapter"]
  AADAPTER --> AEXT["Carrier A API"]
  BADAPTER --> BEXT["Carrier B API"]
  INSTANT --> READY["READY: fee + ETA"]
  DEFER --> PENDING["PENDING: quoteId"]
  BEXT -.-> WEBHOOK["Webhook verified"]
  WEBHOOK --> STORE["Quote state / completion"]
~~~

Việc chọn carrier nên do ứng dụng đưa ra theo **routing/config/quyền được kiểm chứng**, không mặc định cho client tùy ý gửi tên provider rồi truy cập hợp đồng bên ngoài. Cả hai port nằm về phía core; adapter là nơi hiểu dialect riêng của vendor.

### 4.2. Cũng có thể dùng một union khi consumer cần một đầu ra chung

Tách port ở tầng tích hợp không ngăn application service cung cấp **một outcome rõ trạng thái**:

~~~typescript
type QuoteOutcome =
  | Readonly<{
      kind: "READY";
      quote: ShippingQuote;
    }>
  | Readonly<{
      kind: "PENDING";
      quoteId: string;
    }>;
~~~

Sử dụng `kind` giúp caller **bắt buộc xử lý cả hai trạng thái** qua TypeScript narrowing. `PENDING` **không chứa phí 0 giả hoặc ETA giả**. Việc dùng union không biến asynchronous provider thành synchronous; nó chỉ làm rõ trạng thái quan sát được tại ranh giới ứng dụng.

## 5. Đặt kiểu miền và validation ở core, chi tiết vendor ở adapter

Để các ví dụ có thể nối với nhau, xét các kiểu dữ liệu của hệ thống minh họa. Một số đoạn mã trong bài nhắc lại `QuoteInput`, `ShippingQuote` và tên port để từng phần dễ đọc độc lập; **trong một dự án thật chỉ khai báo các kiểu chung một lần**, rồi import chúng ở adapter, use case và test:

~~~typescript
type Zone = "LOCAL" | "REMOTE";

type QuoteInput = Readonly<{
  zone: Zone;
  weightGrams: number;
}>;

type ShippingQuote = Readonly<{
  feeVnd: number;
  etaDays: number;
}>;

function assertQuoteInput(input: QuoteInput): void {
  if (input.zone !== "LOCAL" && input.zone !== "REMOTE") {
    throw new Error("Unsupported delivery zone");
  }
  if (
    typeof input.weightGrams !== "number" ||
    !Number.isSafeInteger(input.weightGrams) ||
    input.weightGrams <= 0
  ) {
    throw new Error("Invalid weight in grams");
  }
}

function assertShippingQuote(quote: ShippingQuote): void {
  if (
    !Number.isSafeInteger(quote.feeVnd) ||
    quote.feeVnd < 0 ||
    !Number.isSafeInteger(quote.etaDays) ||
    quote.etaDays < 0
  ) {
    throw new Error("Invalid shipping quote");
  }
}
~~~

Đây là **đặc tả bài học**: khối lượng phải là số nguyên gram dương; phí VND nguyên không âm; ETA là số ngày nguyên không âm. Trong một ứng dụng thật, phải xác định ETA là **ngày lịch, ngày làm việc hay ước lượng**, có thể bằng `null` không, và giá có bao gồm VAT/phụ phí không. Không ép hai đại diện chỉ vì chúng cùng được đặt tên `etaDays`.

### 5.1. Runtime type khác với static TypeScript type

`type QuoteInput` không kiểm chứng JSON đến từ mạng. Một request có thể gửi `{zone:"LOCAL",weightGrams:"1250"}` dù compiler không báo lỗi ở biên `unknown`. Adapter API nên parse dữ liệu runtime trước khi gọi use case.

~~~typescript
function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}

function parseQuoteInput(raw: unknown): QuoteInput {
  if (!isRecord(raw)) throw new Error("Invalid request");
  const zone = raw.zone;
  const weightGrams = raw.weight_grams;

  if (zone !== "LOCAL" && zone !== "REMOTE") {
    throw new Error("Invalid request zone");
  }
  if (
    typeof weightGrams !== "number" ||
    !Number.isSafeInteger(weightGrams) ||
    weightGrams <= 0
  ) {
    throw new Error("Invalid request weight");
  }
  return { zone, weightGrams };
}
~~~

Hàm parser nhận `weight_grams` theo **API request giả định** rồi chuyển sang `weightGrams` của core. Nếu API cũ đã chấp nhận chuỗi số hoặc kilogram, siết quy tắc này có thể **đổi behavior**, phải đánh giá compatibility trước. Ví dụ không đưa thêm validation một cách âm thầm vào hệ thống đang chạy.

## 6. Adapter A: chuẩn hóa biểu diễn khi semantics đã tương đương

Hãng Alpha giả định nhận `zone_code`, `weight_g` và trả một báo giá ngay:

~~~typescript
type AlphaRateRequest = Readonly<{
  zone_code: "L" | "R";
  weight_g: number;
}>;

interface AlphaCarrierSdk {
  quote(request: AlphaRateRequest): Promise<unknown>;
}

class ProviderProtocolError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ProviderProtocolError";
  }
}

function parseAlphaQuote(raw: unknown): ShippingQuote {
  if (
    !isRecord(raw) ||
    typeof raw.total_vnd !== "number" ||
    typeof raw.eta_days !== "number"
  ) {
    throw new ProviderProtocolError("Invalid Alpha quote response");
  }

  const quote: ShippingQuote = {
    feeVnd: raw.total_vnd,
    etaDays: raw.eta_days
  };

  try {
    assertShippingQuote(quote);
  } catch {
    throw new ProviderProtocolError("Invalid Alpha quote value");
  }
  return quote;
}

class AlphaRateAdapter implements InstantRatePort {
  constructor(private readonly sdk: AlphaCarrierSdk) {}

  async quote(input: QuoteInput): Promise<ShippingQuote> {
    assertQuoteInput(input);
    const raw = await this.sdk.quote({
      zone_code: input.zone === "LOCAL" ? "L" : "R",
      weight_g: input.weightGrams
    });
    return parseAlphaQuote(raw);
  }
}
~~~

Các lớp và giao thức vendor ở đây là **hư cấu** để học, không phải tài liệu SDK một hãng vận chuyển thật. Adapter chịu trách nhiệm **map tên trường/enum, validate response và cô lập lỗi protocol**. Core nhận `ShippingQuote` có nghĩa ổn định, không cần biết Alpha gọi vùng xa là `"R"`.

### 6.1. Vì sao response vẫn được xem là `unknown`?

Kể cả SDK khai báo TypeScript response là `{total_vnd:number}`, dữ liệu runtime có thể không đúng do version, downtime, schema drift hoặc giá trị không hợp lệ. Với một ranh giới ngoài, **kiểm chứng runtime** ở adapter có ích hơn việc cast ép `as ShippingQuote`.

Một lỗi `ProviderProtocolError` trong ví dụ chỉ minh họa phân loại **response sai hợp đồng**; ở production nên phân biệt timeout, reject, rate limit và protocol error theo chính sách retry/circuit breaker, tránh dùng một `catch` chung rồi trả giá `0`.

### 6.2. Chuyển đổi tên không giống chuyển đổi ý nghĩa

Nếu `Alpha.eta_days` thật ra là **ngày làm việc** còn core `etaDays` nghĩa là **ngày lịch**, mapping một-một ở trên là sai. Trước khi chuẩn hóa, phải hỏi provider để xác nhận cách tính ETA và trường nào được cam kết. Đặt tên giống nhau không tạo ra tính tương đương.

## 7. Adapter B: chuyển đơn vị, nhưng giữ kết quả đang chờ

Hãng Beta giả định nhận kg dạng **decimal string với đúng ba chữ số thập phân** và mã tương quan riêng cho mỗi yêu cầu. Nó chỉ trả ticket chờ xử lý.

~~~typescript
type BetaRateRequest = Readonly<{
  region: "near" | "far";
  weight_kg: string;
  client_request_id: string;
}>;

interface BetaCarrierSdk {
  requestRate(request: BetaRateRequest): Promise<unknown>;
}

function gramsToKgDecimalString(grams: number): string {
  if (
    !Number.isSafeInteger(grams) ||
    grams <= 0
  ) {
    throw new Error("Invalid weight in grams");
  }
  const whole = Math.floor(grams / 1000);
  const fraction = String(grams % 1000).padStart(3, "0");
  return whole + "." + fraction;
}

function parseBetaAcceptance(raw: unknown): PendingReceipt {
  if (
    !isRecord(raw) ||
    typeof raw.ticket !== "string" ||
    raw.ticket.length === 0
  ) {
    throw new ProviderProtocolError("Invalid Beta ticket");
  }
  return { providerReference: raw.ticket };
}

class BetaRateAdapter implements DeferredRatePort {
  constructor(private readonly sdk: BetaCarrierSdk) {}

  async submit(
    input: QuoteInput,
    correlationId: string
  ): Promise<PendingReceipt> {
    assertQuoteInput(input);
    if (correlationId.length === 0) {
      throw new Error("Missing correlation id");
    }
    const raw = await this.sdk.requestRate({
      region: input.zone === "LOCAL" ? "near" : "far",
      weight_kg: gramsToKgDecimalString(input.weightGrams),
      client_request_id: correlationId
    });
    return parseBetaAcceptance(raw);
  }
}
~~~

Với `1250` gram, adapter gửi `"1.250"` kg. Việc xây **decimal string** giúp giữ ba chữ số cần thiết của hợp đồng ví dụ; `String(grams / 1000)` có thể tạo `"1.25"`, vẫn đúng về giá trị toán học nhưng **khác format đã cam kết**. Nếu API thực dùng số thực, rounding/precision khác hoặc tính khối lượng quy đổi, phải viết mapper theo đúng hợp đồng đó.

**Điểm quan trọng:** `BetaRateAdapter.submit()` trả `PendingReceipt`, không trả `ShippingQuote`. Ticket chỉ chứng minh provider **đã tiếp nhận yêu cầu**, không phải đã tính phí, không phải đã giữ giá và không phải đơn hàng đã được chấp thuận thanh toán.

### 7.1. Gắn correlation ID đúng vòng đời

`client_request_id` không nên được hardcode chung cho mọi người dùng. Nó phải gắn với **một yêu cầu nghiệp vụ đã xác định**, có quy tắc idempotency theo API vendor. Một retry của **cùng thao tác** thường cần giữ cùng idempotency key nếu đó là hợp đồng provider; một quote mới cần ID riêng. Không thể chọn chiến lược retry chỉ dựa trên tên field.

`providerReference` là dữ liệu **nội bộ** để đối soát callback. API công khai nên trả một `quoteId` do hệ thống quản lý, không nhất thiết phơi bày mã ticket nội bộ của vendor.

## 8. Application service phối hợp hai khả năng mà không nói dối caller

Use case có thể quyết định chọn Alpha/Beta rồi trả một `QuoteOutcome`:

~~~typescript
type QuoteProvider = "ALPHA" | "BETA";

type QuoteOutcome =
  | Readonly<{ kind: "READY"; quote: ShippingQuote }>
  | Readonly<{ kind: "PENDING"; quoteId: string }>;

interface QuoteProgressStore {
  markPending(
    quoteId: string,
    providerReference: string
  ): Promise<void>;
}

function assertNever(value: never): never {
  throw new Error("Unsupported provider: " + String(value));
}

class RequestShippingQuote {
  constructor(
    private readonly instant: InstantRatePort,
    private readonly deferred: DeferredRatePort,
    private readonly progress: QuoteProgressStore
  ) {}

  async execute(
    provider: QuoteProvider,
    input: QuoteInput,
    quoteId: string
  ): Promise<QuoteOutcome> {
    assertQuoteInput(input);
    if (quoteId.length === 0) {
      throw new Error("Missing quote id");
    }

    switch (provider) {
      case "ALPHA":
        return {
          kind: "READY",
          quote: await this.instant.quote(input)
        };
      case "BETA": {
        const accepted = await this.deferred.submit(input, quoteId);
        await this.progress.markPending(
          quoteId,
          accepted.providerReference
        );
        return { kind: "PENDING", quoteId };
      }
      default:
        return assertNever(provider);
    }
  }
}
~~~

Use case phân biệt các trạng thái, còn adapter thực hiện chi tiết của mỗi hãng. Consumer phải xét `outcome.kind`; không có chỗ nào mặc định `PENDING` thành `feeVnd = 0`.

**Giới hạn quan trọng của mã minh họa:** thao tác `submit()` và `markPending()` đi qua **hai hệ thống**, không có transaction chung. Nếu provider nhận yêu cầu nhưng database lưu ticket lỗi, có thể xuất hiện **orphaned quote**. Bản production cần thiết kế **record khởi tạo bền vững trước khi gọi provider, idempotency, retry/reconciliation và xử lý callback tới sớm**, tùy API thật. Mã ở trên diễn đạt phân chia trách nhiệm, **không phải mẫu hoàn chỉnh an toàn khi mất mạng hoặc crash**.

### 8.1. Bảng trạng thái quan sát được

| Outcome | Hệ thống biết chắc điều gì? | UI/checkout nên làm gì? |
| --- | --- | --- |
| `READY` | Đã có fee và ETA hợp lệ theo contract nguồn | Hiển thị báo giá; còn cần chính sách hiệu lực/giữ giá |
| `PENDING` | Yêu cầu đã được tiếp nhận và có `quoteId` | Hiển thị đang xử lý, không coi là miễn phí |
| `FAILED` trong state lưu trữ, nếu có | Quote không thành công theo quy tắc xác định | Cho người dùng retry hoặc chọn provider theo hợp đồng |
| `EXPIRED` trong state lưu trữ, nếu có | Kết quả không còn hiệu lực | Không dùng kết quả cũ để thanh toán |

Các trạng thái `FAILED` và `EXPIRED` là **khả năng thiết kế workflow**, chưa được khai báo trong `QuoteOutcome` rút gọn phía trên. Một hệ thống đầy đủ cần mô hình tiến trình lưu trữ với state machine, timeout và idempotency; không trộn trạng thái workflow vào một `ShippingQuote` giả.

## 9. Callback bất đồng bộ là một hợp đồng riêng

Với hãng Beta, callback có thể đến **sau vài giây, nhiều lần, sai thứ tự hoặc sau khi request của client đã kết thúc**. Việc parse callback cần thuộc **adapter/webhook boundary**, không phải method `quote()` trả ngay.

~~~mermaid
sequenceDiagram
  participant Client
  participant App as Shipping Use Case
  participant Beta as Carrier Beta
  participant Store as Quote Store
  Client->>App: Request quote (quoteId)
  App->>Beta: submit(input, correlationId)
  Beta-->>App: accepted(ticket)
  App->>Store: markPending(quoteId, ticket)
  App-->>Client: PENDING(quoteId)
  Beta-->>App: verified callback(ticket, result)
  App->>Store: idempotent transition to READY
  Client->>App: getQuote(quoteId)
  App-->>Client: READY(fee, ETA) khi đã hoàn tất
~~~

Sơ đồ mô tả **luồng lý tưởng**, không ngụ ý callback luôn đến sau khi `markPending` hoàn tất. Khi triển khai thật phải xử lý **callback đến trước, callback lặp, sự kiện trễ, retry và failover**.

### 9.1. Validation và an toàn tại biên webhook

Một boundary tốt cần:

1. **Xác thực nguồn callback** bằng chữ ký/secret hoặc cơ chế vendor quy định, không tự tin một chuỗi `ticket` bất kỳ.
2. Parse runtime body `unknown`, kiểm tra field, đơn vị và miền giá trị.
3. Tìm internal quote theo mapping ticket/correlation được quản lý an toàn.
4. Kiểm tra tenant/request ownership, version và khả năng chuyển trạng thái.
5. Ghi kết quả **idempotent**: callback lặp không trừ tiền/gửi event lặp.
6. Không tự sửa một quote `READY` đã chốt nếu callback đến muộn mà không có chính sách version.
7. Ghi log/metric đủ để đối soát nhưng không làm lộ dữ liệu nhạy cảm.

Nếu provider callback dùng `fee_cents` hoặc `eta_business_days`, adapter phải xử lý **khác biệt ngữ nghĩa** trước khi tạo `ShippingQuote`. Nếu không chuyển đổi được chính xác, dữ liệu phải được giữ bằng loại phù hợp, **không ép thành số VND/ETA ngày lịch**.

### 9.2. Không dùng callback như giá “real-time” không có trạng thái

Một API `GET /quote/{id}` có thể trả `PENDING` hoặc `READY`. Dù `getQuote()` trả một union, các trạng thái vẫn cần được lưu/đối soát đúng. Không nên dựa vào biến module `currentQuote` vì nhiều request và nhiều process có thể đè trạng thái; nếu quote quan trọng, cần persistence/state store đúng phạm vi.

## 10. Interface Segregation: đừng buộc mọi provider hỗ trợ mọi thao tác

Một giao diện quá rộng thường tạo implemention giả:

~~~typescript
interface ShippingEverything {
  quote(input: QuoteInput): Promise<ShippingQuote>;
  createLabel(orderId: string): Promise<string>;
  cancelShipment(shipmentId: string): Promise<void>;
  track(shipmentId: string): Promise<string>;
}

class QuoteOnlyCarrier implements ShippingEverything {
  async quote(_input: QuoteInput): Promise<ShippingQuote> {
    return { feeVnd: 50_000, etaDays: 3 };
  }
  async createLabel(_orderId: string): Promise<string> {
    throw new Error("Not supported");
  }
  async cancelShipment(_id: string): Promise<void> {
    throw new Error("Not supported");
  }
  async track(_id: string): Promise<string> {
    throw new Error("Not supported");
  }
}
~~~

Đây là dấu hiệu **Interface Segregation Principle (ISP)**: caller chỉ cần báo giá nhưng phụ thuộc contract bao gồm tạo nhãn/hủy/theo dõi, còn provider không thực hiện được các phần khác.

### 10.1. Tách theo nhu cầu của client

~~~typescript
interface InstantRatePort {
  quote(input: QuoteInput): Promise<ShippingQuote>;
}

interface LabelCreationPort {
  createLabel(orderId: string): Promise<{
    labelId: string;
  }>;
}

interface ShipmentTrackingPort {
  track(shipmentId: string): Promise<{
    status: "IN_TRANSIT" | "DELIVERED";
  }>;
}

// Mỗi use case chỉ nhận port nó thật sự cần.
class ShowShippingPrice {
  constructor(private readonly rates: InstantRatePort) {}

  quote(input: QuoteInput): Promise<ShippingQuote> {
    return this.rates.quote(input);
  }
}
~~~

Đây là ví dụ về **tách năng lực**, không khẳng định mọi hãng có cùng semantics tracking/status. Nếu một hãng có `UNKNOWN`, `RETURNED` hoặc tracking async, cần model/adapter chính xác. Một provider hỗ trợ cả ba có thể implement nhiều interface; provider chỉ báo giá không bị ép implement thao tác không tồn tại.

### 10.2. Optional method có phải giải pháp?

~~~typescript
interface CarrierMaybe {
  quote?(input: QuoteInput): Promise<ShippingQuote>;
  createLabel?(orderId: string): Promise<string>;
}
~~~

Optional method có thể đúng trong một **capability registry có khám phá năng lực**. Nhưng nếu mỗi caller phải `if (carrier.quote)` rồi đoán logic fallback, điều kiện có thể lan ra nhiều module (**Repeated Conditionals/Shotgun Surgery**). Nếu use case **bắt buộc** cần quote ngay, hãy inject đúng `InstantRatePort` thay vì để compiler chấp nhận provider không có `quote()`.

### 10.3. Thế nào là “tách quá nhiều”?

Không bắt buộc tạo một interface cho mỗi method nếu chúng có **một hợp đồng và vòng đời chung thực sự**. Ví dụ một `OrderRepository` với `load()` và `save()` cho cùng aggregate có thể hợp lý. ISP không phải “mỗi method một interface”; mục đích là **không buộc consumer phụ thuộc vào khả năng mà nó không dùng hoặc provider không thể cung cấp trung thực**.

## 11. Adapter, Facade, Policy và Strategy khác nhau thế nào?

| Kỹ thuật | Nó chủ yếu giải quyết vấn đề gì? | Không tự giải quyết |
| --- | --- | --- |
| **Adapter** | Dịch giữa hợp đồng core và dialect một hệ thống ngoài | Provider có khả năng nghiệp vụ khác hẳn |
| **Anti-corruption Layer** | Cô lập mô hình/thuật ngữ bên ngoài khỏi domain, có thể gồm nhiều adapter | Phát minh dữ liệu provider chưa tạo ra |
| **Interface Segregation** | Tách hợp đồng theo nhu cầu caller và khả năng implementation | Chuyển đơn vị JSON/vendor cụ thể |
| **Facade** | Cung cấp mặt trước ổn định cho subsystem | Đảm bảo mọi subsystem có cùng semantics |
| **Strategy/Polymorphism** | Thay implementation của **cùng một hành vi** có contract | Cho phép thay bằng một hành vi không tương đương |
| **Domain Policy** | Giữ một quy tắc nghiệp vụ có owner và version | Chuyển giao thức nhà cung cấp |
| **Mapper/Serializer** | Chuyển domain ↔ API/DB schema | Cô lập workflow async hay transaction |
| **Versioned API** | Quản lý thay đổi hợp đồng công khai | Thay thế việc chọn abstraction nội bộ đúng |

Một Adapter mỏng có thể rất có giá trị dù chỉ map vài field: nó giữ tên vendor không lan vào core. Một Facade có thể nhiều method forwarding nhưng bảo vệ public API; đừng xóa nó như Middle Man nếu có consumer thật. Mặt khác, một `UniversalCarrierStrategy` với nhiều `throw NotSupported` thường là **abstraction ép buộc**, không phải polymorphism tốt.

### 11.1. Khi chỉ cần đồng nhất tên method

Nếu hai class nội bộ có **cùng contract thực tế**, cùng owner và chỉ khác cách đặt tên `getTotal()`/`calculateTotal()`, một refactor **Rename Method** hoặc **Align Signatures** có thể đủ. Không cần dựng Adapter, interface hierarchy hay factory khi chưa có ranh giới thực.

### 11.2. Khi cần giữ khác biệt công khai

Nếu consumer đã sử dụng `getTotal()` ở API V1, đổi tên ngay có thể làm vỡ SDK. Có thể thêm method mới, giữ method cũ **forward với vai trò compatibility adapter**, rồi deprecate theo lộ trình. Một phương thức forwarding có **hợp đồng công khai hợp lệ** không tự là Middle Man cần xóa.

## 12. Kiểm thử hợp đồng: chứng minh Adapter không làm mất thông tin

Mỗi Adapter cần test **đầu vào core → request vendor**, **response vendor → output core**, và nhánh lỗi/dữ liệu không hợp lệ.

### 12.1. Test Alpha Adapter

Ví dụ Vitest; giả định các kiểu và class được import từ các phần trước:

~~~typescript
import { describe, expect, it, vi } from "vitest";

describe("AlphaRateAdapter", () => {
  it("đổi Zone và gram, nhận phí VND đúng", async () => {
    const sdk: AlphaCarrierSdk = {
      quote: vi.fn(async (_request: AlphaRateRequest) => ({
        total_vnd: 45_000,
        eta_days: 3
      }))
    };
    const adapter = new AlphaRateAdapter(sdk);

    await expect(adapter.quote({
      zone: "LOCAL", weightGrams: 1250
    })).resolves.toEqual({
      feeVnd: 45_000,
      etaDays: 3
    });

    expect(sdk.quote).toHaveBeenCalledWith({
      zone_code: "L",
      weight_g: 1250
    });
  });

  it("không chấp nhận fee sai kiểu hoặc âm", async () => {
    const sdk: AlphaCarrierSdk = {
      quote: async () => ({
        total_vnd: "-100", eta_days: 3
      })
    };
    await expect(new AlphaRateAdapter(sdk).quote({
      zone: "REMOTE", weightGrams: 1250
    })).rejects.toThrow(ProviderProtocolError);
  });
});
~~~

Expected value trong test được viết theo **hợp đồng minh họa**, không lấy bằng cách chạy cùng adapter hai lần. Test loại lỗi `ProviderProtocolError` cho response không đúng shape; test runtime thật còn cần timeout, rate limit, network error và mã lỗi vendor.

### 12.2. Test Beta Adapter và chuyển đơn vị

~~~typescript
describe("BetaRateAdapter", () => {
  it("giữ 3 chữ số kg và chỉ trả receipt", async () => {
    const requestRate = vi.fn(
      async (_request: BetaRateRequest) => ({
        ticket: "beta-ticket-17"
      })
    );
    const adapter = new BetaRateAdapter({ requestRate });

    await expect(adapter.submit(
      { zone: "REMOTE", weightGrams: 1250 },
      "quote-17"
    )).resolves.toEqual({
      providerReference: "beta-ticket-17"
    });

    expect(requestRate).toHaveBeenCalledWith({
      region: "far",
      weight_kg: "1.250",
      client_request_id: "quote-17"
    });
  });

  it("không chấp nhận ticket rỗng", async () => {
    const adapter = new BetaRateAdapter({
      requestRate: async () => ({ ticket: "" })
    });

    await expect(adapter.submit(
      { zone: "LOCAL", weightGrams: 1000 },
      "quote-18"
    )).rejects.toThrow(ProviderProtocolError);
  });
});
~~~

Adapter B **không có test fee** vì API submit **chưa trả fee**. Khi có callback hoàn tất, parser và state-transition handler cần bộ test riêng cho fee, ETA, chữ ký, trạng thái lặp và idempotency. Đừng viết test bắt `submit()` trả `0` rồi xem đó là hợp đồng.

### 12.3. Test ranh giới trạng thái ở use case

~~~typescript
describe("RequestShippingQuote", () => {
  it("giữ PENDING, không tạo phí 0", async () => {
    const progress = {
      markPending: vi.fn(async (
        _id: string,
        _reference: string
      ) => {})
    };
    const instant: InstantRatePort = {
      quote: async () => ({ feeVnd: 0, etaDays: 0 })
    };
    const deferred: DeferredRatePort = {
      submit: async () => ({
        providerReference: "beta-ticket-17"
      })
    };

    const useCase = new RequestShippingQuote(
      instant, deferred, progress
    );
    const outcome = await useCase.execute(
      "BETA",
      { zone: "REMOTE", weightGrams: 1250 },
      "quote-17"
    );

    expect(outcome).toEqual({
      kind: "PENDING",
      quoteId: "quote-17"
    });
    expect("quote" in outcome).toBe(false);
    expect(progress.markPending).toHaveBeenCalledWith(
      "quote-17", "beta-ticket-17"
    );
  });
});
~~~

Ở test này `instant.quote` là fake không được gọi; việc fake trả giá 0 **không có nghĩa hãng A thật luôn miễn phí**. Điều đang được bảo vệ là luồng B không bịa `ShippingQuote` và `providerReference` vẫn nằm ở tầng persistence nội bộ.

Để bảo vệ chiều ngược lại, kiểm tra một giá **0 VND thật sự có sẵn** vẫn được báo là `READY`, không bị suy diễn thành `PENDING`:

~~~typescript
it("ALPHA có giá 0 thật vẫn trả READY", async () => {
  const quote = vi.fn(async (_input: QuoteInput) => ({
    feeVnd: 0,
    etaDays: 0
  }));
  const instant: InstantRatePort = { quote };
  const deferred: DeferredRatePort = {
    submit: async () => {
      throw new Error("Deferred provider was not selected");
    }
  };
  const progress = {
    markPending: vi.fn(async (
      _id: string,
      _reference: string
    ) => {})
  };

  const outcome = await new RequestShippingQuote(
    instant, deferred, progress
  ).execute(
    "ALPHA",
    { zone: "LOCAL", weightGrams: 1250 },
    "quote-free-1"
  );

  expect(outcome).toEqual({
    kind: "READY",
    quote: { feeVnd: 0, etaDays: 0 }
  });
  expect(quote).toHaveBeenCalledOnce();
  expect(progress.markPending).not.toHaveBeenCalled();
});
~~~

### 12.4. Bảo vệ contract API/public response

Nếu API công khai hỗ trợ cả hai trạng thái, nó có thể chọn một response V2 như sau:

~~~typescript
type QuoteResponseV2 =
  | Readonly<{
      state: "ready";
      fee_vnd: number;
      eta_days: number;
    }>
  | Readonly<{
      state: "pending";
      quote_id: string;
    }>;

function toQuoteResponseV2(
  outcome: QuoteOutcome
): QuoteResponseV2 {
  if (outcome.kind === "READY") {
    return {
      state: "ready",
      fee_vnd: outcome.quote.feeVnd,
      eta_days: outcome.quote.etaDays
    };
  }
  return {
    state: "pending",
    quote_id: outcome.quoteId
  };
}
~~~

Nếu API V1 trước đây **chỉ trả báo giá đã sẵn sàng**, thêm `state:"pending"` vào cùng response là **thay đổi semantics quan sát được**. Không âm thầm đổi V1; cần versioning hoặc một lộ trình tương thích được xác nhận. Không phải vì gọi một trong hai port bằng tên giống nhau mà API ngoài tự nhiên chấp nhận union mới.

## 13. Migration giao diện an toàn: expand → migrate → contract

Một refactor Inconsistent Interfaces có thể chạm **API, plugin, SDK, DI registration và dữ liệu lưu**. Chọn thứ tự để consumer không gãy.

### 13.1. Expand: đưa hợp đồng mới vào song song

1. Định nghĩa `InstantRatePort`, `DeferredRatePort` và `QuoteOutcome`.
2. Tạo Adapter A/B với validation và error mapping.
3. Giữ facade/API V1 hiện hữu cho luồng cũ đã cam kết.
4. Thêm V2 hoặc một endpoint dành cho yêu cầu báo giá bất đồng bộ nếu semantics mới chưa có ở V1.
5. Thêm consumer/contract tests theo từng phiên bản.

### 13.2. Migrate: chuyển caller có kiểm soát

| Nhóm consumer | Trước | Chuyển sang | Điều phải xác minh |
| --- | --- | --- | --- |
| Quote ngay qua Alpha | Gọi universal `quote()` | `InstantRatePort.quote()` | Fee/ETA, lỗi, units không đổi |
| Quote qua Beta | Dùng giá 0 giả | `DeferredRatePort.submit()` và trạng thái PENDING | Không thanh toán khi chưa có phí |
| API V1 bên ngoài | Mong response fee luôn có | Giữ behavior V1 hoặc có kế hoạch version | Không thêm field/trạng thái phá schema |
| API V2 | Chưa có | READY/PENDING có type rõ | Client xử lý được cả hai |
| Job xử lý callback | Dùng vendor ticket trực tiếp | Mapping ticket ↔ quoteId, verified events | Idempotency, tenant, reconciliation |
| Báo cáo và dữ liệu đã lưu | Có thể hiểu `fee=0` là miễn phí | Cần phân biệt pending với free shipping | Migration dữ liệu cũ theo đặc tả |

### 13.3. Contract: bỏ giao diện cũ khi hết phụ thuộc

Chỉ bỏ `UniversalQuoteProvider` hoặc facade cũ sau khi:

- Không còn caller nội bộ, plugin, SDK hay consumer ngoài cần contract đó.
- Dữ liệu lịch sử đã được phân loại: phí `0` thật và `0` giả trước đây **không thể tự suy ra từ số tiền**.
- DI/config/feature flags đã được chuyển và có test runtime phù hợp.
- Telemetry/correlation có thể đối soát quote đang chờ và lỗi.
- Đã có kế hoạch rollback không làm mất state hoặc tạo nhiều quote trùng.

Không tự migration mọi hàng `fee_vnd=0` thành `PENDING`: có thể có những đơn **thật sự được miễn phí vận chuyển**. Cần provenance hoặc dữ liệu bổ sung để phân loại.

## 14. Khi nào tách giao diện không phải giải pháp?

### 14.1. Chỉ khác naming nội bộ

Hai hàm `priceFor()` và `getPrice()` có cùng input/output, cùng owner và không có consumer ngoài. Một rename thống nhất kèm test có thể đủ; thêm Adapter chỉ tạo tầng Middle Man mới.

### 14.2. Hai chính sách khác owner nhưng tình cờ giống code

`MembershipDiscount` và `EmployeeBenefit` cùng trả 10% hôm nay nhưng do hai nhóm sở hữu và thay đổi độc lập. Ép vào một `CommonDiscountStrategy` có thể gây **inappropriate coupling**. Tên gọi giống nhau không đòi dùng chung implementation.

### 14.3. Domain không cần biết vendor

Đôi khi người ta thiết kế `Order.quoteViaAlpha()` và `Order.quoteViaBeta()` chỉ để tránh adapter. Cách này khiến domain entity phụ thuộc tên nhà cung cấp, thay vì application layer chọn port phù hợp. Domain nên chứa bất biến của đơn hàng; adapter xử lý vendor dialect và use case điều phối.

### 14.4. Giao diện có nhiều method nhưng thực sự thuộc một vòng đời

Không cần tách `beginTransaction`, `commit` và `rollback` thành các interface rời nếu chúng cùng một **Unit of Work** với invariant và lifecycle rõ. Tách method máy móc có thể làm caller khó đảm bảo sequence đúng.

### 14.5. Framework đã có boundary có giá trị

Một `RepositoryPort` mỏng chỉ có `load/save` có thể giúp domain không phụ thuộc ORM. Nếu bỏ nó và cho controller hoặc entity gọi thẳng ORM, code có thể ít file hơn nhưng phụ thuộc sai tầng hơn. **Độ mỏng không chứng minh thừa.**

## 15. Những bẫy điển hình khi “thống nhất” giao diện

### Bẫy A — Chuẩn hóa dữ liệu không tồn tại

Trả `feeVnd=0` hoặc `etaDays=0` cho provider đang chờ. Hãy dùng `PENDING` và chỉ tạo giá khi có sự kiện hoàn tất được xác thực.

### Bẫy B — Dùng `null` mơ hồ thay cho trạng thái

`feeVnd: null` có thể nghĩa là chưa biết, không áp dụng hoặc lỗi. Nếu các tình huống có hành vi khác nhau, dùng discriminated union/state rõ ràng thay vì buộc caller đoán.

### Bẫy C — Interface quá rộng, method giả `NotSupported`

Cho mọi hãng implement `quote/createLabel/cancel/track` dù chỉ hỗ trợ một phần. Tách theo **capability thật**; không để use case cần quote phụ thuộc các method không có.

### Bẫy D — Map số mà bỏ đơn vị

Lấy `1.250` kg thành `1.250` gram, hoặc lấy VND thành cent. Dùng tên trường/kiểu hoặc value object có đơn vị và test cả biên/chuyển đổi round-trip khi phù hợp.

### Bẫy E — Làm mất độ chính xác khi đổi representation

`Number(bigintValue)` hoặc decimal → floating-point có thể mất precision. Adapter phải theo miền giá trị vendor và contract tiền, không dùng `as number` để compiler im lặng.

### Bẫy F — Gộp mọi lỗi thành một fallback

Timeout, invalid schema và provider từ chối yêu cầu có **cách retry khác nhau**. Trả quote `0` cho mọi lỗi làm caller không thể phân biệt và có thể gây thanh toán sai.

### Bẫy G — Đưa callback logic vào một method trả ngay

Webhook đến sau không thể được xem như response của cùng HTTP call nếu không có cơ chế chờ/bảo đảm được thiết kế rõ. Dùng workflow state, correlation và consumer update phù hợp.

### Bẫy H — Trả vendor ticket thẳng cho public API

Vendor reference có thể không ổn định, mang thông tin nhạy cảm hoặc đổi format. Có thể trả `quoteId` nội bộ và giữ mapping trong persistence.

### Bẫy I — Tạo một Universal Service có vô số cờ

Một `quote(provider, waitForCallback, allowCancel, useKg, isV2,...)` với hàng loạt Boolean làm semantics khó hiểu. Nếu caller có các nhu cầu khác nhau, port/command rõ nghĩa thường dễ test hơn.

### Bẫy J — Version API nội bộ khi chỉ cần Adapter

Nếu chỉ đổi tên `zone_code` sang `zone` ở biên vendor nhưng public response không đổi, không cần phá API V1. Dùng Adapter để giữ core ổn định.

### Bẫy K — Bỏ qua consumer plugin/DI

Một interface có vẻ nội bộ có thể được plugin implement hoặc DI container tạo. Đổi chữ ký mà không có migration sẽ gây lỗi build/runtime ở consumer ngoài.

### Bẫy L — Tách mỗi method thành một abstraction vô nghĩa

ISP bảo vệ client khỏi các khả năng không cần; không yêu cầu interface cho từng getter. Quá nhiều lớp trung gian có thể thành **Speculative Generality/Middle Man**.

### Bẫy M — Dùng shared mutable singleton chứa request state

Adapter hoặc strategy có thể là singleton nếu stateless; không để `currentTenantId`, `currentZone` hoặc `pendingTicket` mutable trên instance dùng chung. Dữ liệu theo lời gọi phải thuộc request/command hoặc scope đúng.

### Bẫy N — Coi test compile là đủ

Hai adapter cùng implement interface và compile xanh vẫn có thể map sai vùng, sai đơn vị hoặc đánh đồng `PENDING` với `READY`. Phải test **hợp đồng runtime và hành vi quan sát được**.

## 16. Liên hệ với các code smell khác trong module

| Smell | Quan hệ với Inconsistent Interfaces | Điều cần phân biệt |
| --- | --- | --- |
| **Duplicate Code** | Nhiều nơi tự map `LOCAL ↔ near` hoặc xử lý lỗi vendor | Có một quy tắc chuyển đổi chung thuộc adapter không? |
| **Shotgun Surgery** | Thay API vendor buộc sửa controller, use case, report | Adapter boundary có giảm điểm sửa không? |
| **Feature Envy** | Core đọc sâu `carrier.response.payload.fee` | Hành vi parse có thuộc adapter không, hay đây là projection hợp lệ? |
| **Long Method** | Một hàm lớn chứa mọi nhánh nhà cung cấp | Có thể trích adapter và state transition riêng không? |
| **Large Class** | UniversalGateway ôm quote, label, track, cancel, webhook | Có nhiều lý do thay đổi hoặc capability không liên quan không? |
| **Middle Man** | Thêm Adapter vô nghĩa chỉ đổi tên cùng một interface nội bộ | Adapter có bảo vệ boundary hoặc conversion thật không? |
| **Inappropriate Intimacy** | Use case biết chi tiết dialect của từng SDK | Có thể giảm coupling nhờ port/adapter không? |
| **Primitive Obsession** | Weight/fee là `number` thiếu đơn vị | Nên dùng value object/validation ngữ nghĩa nào? |
| **Repeated Conditionals** | Mọi caller switch theo provider và tự map behavior | Có thể tập trung chọn capability mà vẫn công khai khác biệt không? |
| **Speculative Generality** | Framework plugin được dựng cho một provider giả định | Có nhu cầu mở rộng thật đủ biện minh chi phí không? |

Các smell có thể xuất hiện cùng nhau nhưng **không tự chứng minh lẫn nhau**. Một adapter mỏng vẫn có thể bảo vệ hợp đồng vendor quan trọng; một interface nhiều method không nhất thiết quá rộng nếu cùng một lifecycle và caller cần tất cả.

## 17. Bài luyện quyết định: tách interface, viết adapter hay giữ khác biệt?

Với mỗi tình huống, hãy xác định **(1) khác biệt nằm ở biểu diễn hay semantics, (2) ai sở hữu contract, (3) phương án nhỏ nhất phù hợp, (4) test bắt buộc**.

### Tình huống A — Hai SDK cùng trả báo giá ngay

SDK A nhận `grams`; SDK B nhận `kg` và cả hai trả **cùng loại phí VND đã chốt** cùng định nghĩa ETA. Chỉ khác tên/đơn vị.

**Gợi ý:** Một `InstantRatePort` chung với **hai Adapter** có thể đủ, miễn xác nhận đơn vị/precision, lỗi và ETA thật sự tương đương. Test mapping, biên, runtime response.

### Tình huống B — Hãng B chỉ trả ticket

Core bắt B implement `quote(): Promise<ShippingQuote>`. Adapter đang tạo `feeVnd=0` để thỏa kiểu.

**Gợi ý:** Contract sai. Tách **DeferredRatePort** hoặc khai báo outcome có trạng thái rõ; không tạo giá giả. Test PENDING, correlation, callback, idempotency và không cho checkout thanh toán giá chưa có.

### Tình huống C — Một carrier hỗ trợ tạo nhãn, carrier khác không

`ShippingGateway` có `createLabel()` bắt buộc, provider chỉ báo giá luôn `throw NotSupported`.

**Gợi ý:** Xem ISP: tách `LabelCreationPort`, chỉ inject vào use case tạo nhãn. Có thể giữ capability discovery nếu nhu cầu động thật. Test caller không phải thử method không tồn tại.

### Tình huống D — Hai API version có semantics `null` khác nhau

V1 luôn xuất `"delivery_eta": null` khi chưa biết, V2 bỏ field và có `state: "pending"`.

**Gợi ý:** Không gộp thành DTO chung trả shape tùy tiện. Giữ **serializer/contract test theo phiên bản**; chỉ share conversion thuần giống nhau. Xác minh V1 consumer có chấp nhận “pending” hay phải version.

### Tình huống E — Domain biết quá nhiều vendor

`OrderService` có `if (provider=="ALPHA")` rồi parse `zone_code`, `total_vnd`; nhánh Beta xử lý `ticket` và `weight_kg`.

**Gợi ý:** Tách adapter cho dialect, application service xử lý lựa chọn capability và state. Không để domain entity import SDK hoặc đặt tên theo carrier. Test error mapping và boundary.

### Tình huống F — Cùng tên method nhưng hai ý nghĩa ETA

Alpha trả ngày lịch; Beta trả ngày làm việc. Adapter cùng map thành `etaDays` không chú thích.

**Gợi ý:** Không tương đương. Cần hỏi sản phẩm muốn loại ETA nào; giữ type/field khác hoặc chuyển qua lịch vận hành được định nghĩa (có timezone, ngày nghỉ) nếu conversion thực sự khả thi. Test tình huống cuối tuần/ngày lễ.

### Tình huống G — Carrier trả phí dạng decimal string

Provider gửi `"15000.50"` theo đơn vị tiền khác nhưng adapter dùng `Number(...)` và gán vào `feeVnd`.

**Gợi ý:** Sai đơn vị và có nguy cơ precision. Cần contract currency/minor unit/rounding, chuyển đổi đáng tin cậy; nếu không thể xác định tỷ giá hoặc chính sách, không thể chuẩn hóa thành VND nguyên bằng cast.

### Tình huống H — Chỉ khác tên hai method nội bộ

Hai class trong cùng module đều có `getTotal()` và `total()` cùng nghĩa, không có dependency ngoài và không phải plugin.

**Gợi ý:** Rename/Align Method có thể đủ. Tránh thêm một Adapter trống hoặc interface chỉ để đổi tên.

### Tình huống I — Interface ổn định cho plugin bên ngoài

Plugin đối tác đang implement `PaymentPortV1`, nhóm muốn đổi tham số và return type để “nhất quán” với module mới.

**Gợi ý:** Cần đánh giá **public contract và migration**; có thể thêm V2 và adapter tương thích, contract tests, deprecation. Không sửa âm thầm chữ ký của consumer ngoài.

### Tình huống J — Hai domain policy trùng giá trị hôm nay

Discount khách VIP và discount nhân viên đều là 10% nhưng có owner và kỳ hiệu lực khác.

**Gợi ý:** Không ép dùng chung policy/interface chỉ vì trùng giá trị. Giữ ranh giới độc lập, có thể dùng chung `Percentage` value object nếu thật sự đồng nghĩa về miền giá trị.

### Tình huống K — Request pending được lưu sau khi gọi provider

Beta đã nhận request, nhưng database lỗi trước `markPending()`. Webhook đến mà hệ thống không tìm được quote.

**Gợi ý:** Đây là rủi ro **distributed workflow**, không chỉ lỗi interface. Cần durable intent, idempotency, reconciliation, mapping callback đến sớm và test failure/retry. Không dùng transaction SQL để giả định có thể rollback yêu cầu bên ngoài.

### Tình huống L — Adapter mỏng chỉ đổi tên và đơn vị

`ShippingCarrierAdapter` có 20 dòng mapping `weightGrams` ↔ `weight_kg` và `feeVnd` ↔ `total_vnd`. Reviewer muốn bỏ vì class “quá mỏng”.

**Gợi ý:** Adapter có **giá trị bảo vệ contract/anti-corruption** nếu đó là boundary vendor thật. Không xem là Middle Man chỉ vì ít dòng. Test mapping, sai kiểu, precision, upgrade vendor.

## 18. Quy trình thực hiện trong dự án thật

Để cô lập khác biệt nhưng không mất nghĩa nghiệp vụ:

1. **Liệt kê consumer và use case.** Ai cần kết quả ngay, ai chấp nhận chờ, ai cần tạo nhãn/hủy/theo dõi?
2. **Chụp hợp đồng hiện hữu.** Chữ ký, API/JSON, enum, đơn vị, lỗi, retry, tính idempotent và timestamp; xác định consumer ngoài.
3. **Phân loại từng khác biệt.** Naming/representation có thể map hay capability/lifecycle không thể ép tương đương?
4. **Xác định owner.** Core sở hữu `QuoteInput`/trạng thái, adapter sở hữu vendor dialect, application service sở hữu routing và workflow.
5. **Tạo characterization/contract tests.** Bao gồm free shipping thật, PENDING, invalid response, conversion precision, lỗi và callback.
6. **Tách port nhỏ theo khả năng.** `InstantRatePort`, `DeferredRatePort`; không tạo method `NotSupported` vô nghĩa.
7. **Tạo adapter tường minh.** Parse runtime input/output, đơn vị, status, lỗi; không rò SDK/JSON vendor lên domain.
8. **Cung cấp outcome có nghĩa cho caller.** `READY/PENDING` hoặc workflow state; controller/API map đúng hợp đồng version.
9. **Thiết kế trạng thái bền vững.** Quote ID, idempotency, correlation, callback verify, retry/reconciliation và chống update trùng.
10. **Chuyển consumer có kế hoạch.** Expand–migrate–contract, giữ adapter V1 và test cho plugin nếu cần.
11. **Kiểm tra dependency và scope.** Không giữ mutable request/tenant state trong singleton, không khiến domain import SDK.
12. **Đo lợi ích thực.** Vendor đổi API có chỉ phải sửa một adapter? Consumer còn cần hiểu trường `ticket`/kg/vendor error không? Có giảm lỗi sai trạng thái không?

### 18.1. Mẫu quyết định review

~~~text
Ứng viên:
- UniversalQuoteProvider.quote(): Promise<ShippingQuote>

Quan sát:
- Carrier A trả feeVnd và ETA ngay.
- Carrier B chỉ trả ticket, kết quả đến qua callback.
- Adapter B đang trả feeVnd=0 giả.

Khác biệt:
- Zone/weight là khác biệt representation -> Adapter map được.
- READY và PENDING là khác biệt semantics -> không được giấu.

Quyết định:
- InstantRatePort cho A.
- DeferredRatePort cho B.
- Use case trả QuoteOutcome = READY | PENDING.
- Callback/persistence xử lý hoàn tất Quote B.

Kiểm chứng:
- Test input mapping và đơn vị gram ↔ kg.
- Test vendor response invalid và fee thật 0.
- Test PENDING không có feeVnd giả.
- Contract test API theo version, auth/tenant/idempotency.
- Failure test provider accepted nhưng database chưa lưu.

Điều kiện dừng:
- Không còn caller bắt deferred provider trả quote ngay.
- Không còn consumer dùng vendor ticket như giá.
- Giao diện công khai cũ được giữ hoặc migration có kiểm chứng.
~~~

## 19. Checklist cuối bài

- [ ] Tôi đã mô tả **ý nghĩa hợp đồng** của mỗi method, không chỉ so sánh tên và tham số?
- [ ] Mỗi khác biệt đã được phân loại là **representation** hay **semantic/capability/lifecycle**?
- [ ] Có trường hợp nào bị biến thành `0`, `null` hoặc default giả để thỏa interface không?
- [ ] Các client có phải phụ thuộc method **không dùng hoặc provider không hỗ trợ** không?
- [ ] Port được tách theo **khả năng và nhu cầu thật** thay vì mỗi method một interface tùy tiện không?
- [ ] Adapter đã cô lập enum, tên trường, đơn vị, precision, lỗi và runtime schema của vendor chưa?
- [ ] Giá và ETA có cùng **đơn vị, mức cam kết và semantics thời gian** trước khi map không?
- [ ] Callback/async outcome có state, correlation, idempotency và transition rõ không?
- [ ] Có phân biệt **free shipping thật** với quote **PENDING** trong API, DB và báo cáo không?
- [ ] Public API/SDK/plugin V1 có phụ thuộc contract cũ và cần compatibility adapter/versioning không?
- [ ] Consumer nhận `READY/PENDING` có test handling đầy đủ không?
- [ ] Test có bảo vệ **số 0 hợp lệ, unknown input, invalid provider response và conversion biên** không?
- [ ] Security boundary, tenant ownership, chữ ký webhook và error mapping có được bảo vệ không?
- [ ] Adapter/Strategy có vô tình giữ mutable request state trong singleton hoặc lộ vendor model vào core không?
- [ ] Refactor có giảm **Shotgun Surgery/Feature Envy/Duplicate Code** mà không tạo **Middle Man/Speculative Generality** mới không?
- [ ] Khi provider đổi API, còn một nơi rõ ràng để sửa và hợp đồng core vẫn có thể kiểm chứng không?

**Điều cần nhớ:** Giải quyết **Inconsistent Interfaces** không có nghĩa làm mọi thứ mang cùng chữ ký. **Khác biệt biểu diễn** có thể cô lập qua Adapter, mapper và value object có đơn vị; **khác biệt khả năng hoặc thời điểm hoàn thành** phải được công khai bằng port phù hợp và trạng thái rõ ràng. Chỉ chuẩn hóa khi hai bên **thực sự có cùng cam kết**. Hãy giữ API/consumer ổn định khi cần, kiểm tra cả nhánh lỗi và bất đồng bộ, rồi chọn interface hoặc bộ chuyển đổi nhỏ nhất giúp core hiểu đúng nghiệp vụ mà không phải biết chi tiết nhà cung cấp.
