# Phân biệt cùng trách nhiệm với chỉ tình cờ có thao tác giống nhau

Hai lớp có những phương thức trông giống nhau không nhất thiết cần triển khai cùng một interface. Ngược lại, hai lớp dùng tên method khác nhau vẫn có thể đang thực hiện **cùng một trách nhiệm** và khiến caller phải viết những nhánh chuyển đổi lặp đi lặp lại. Nếu nhóm chỉ tìm các tên như `get`, `send`, `process` rồi ép mọi lớp vào một hợp đồng chung, thiết kế có thể tạo thêm nhánh đặc biệt, kết quả thiếu ngữ nghĩa và vi phạm bất biến nghiệp vụ.

Ví dụ: hai hãng vận chuyển cung cấp **báo giá giao hàng**. Hãng A gọi API `requestRate` và nhận `feeMinorVnd`; hãng B gọi `calculateDelivery` và nhận `pricing.estimateVnd`. Tên và cấu trúc dữ liệu khác nhau, nhưng cả hai có thể cùng đáp ứng nhu cầu của checkout: **xem phí dự kiến mà không đặt giữ chuyến giao**. Một adapter với hợp đồng domain thống nhất có thể hữu ích. Trái lại, `quoteShipping` và `reserveShipment` đều xử lý vận chuyển nhưng có **trách nhiệm khác nhau**: một bên hỏi thông tin, một bên thay đổi trạng thái. Không nên hợp nhất chúng thành một method `processShipping` có cờ `commit` chỉ để làm giao diện “đồng bộ”.

Bài thuộc chương **Giao diện thiếu thống nhất** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Nội dung thực hành nhận diện code smell và rủi ro về trách nhiệm, khả năng bảo trì, đặc biệt khi giao diện không nhất quán dẫn đến **Long Method, Large Class, Duplicate Code, Feature Envy hoặc Shotgun Surgery**. Chúng ta sẽ dùng ngữ cảnh, test, hợp đồng và dấu vết thay đổi để chọn refactoring có căn cứ thay vì sửa máy móc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **giống chữ ký**, **giống một thao tác kỹ thuật** và **cùng trách nhiệm nghiệp vụ**.
- Nhận ra trường hợp hai class thực hiện cùng vai trò nhưng bộc lộ interface khác nhau, khiến caller phải viết `if/switch` hoặc adapter tạm ở nhiều nơi.
- Chỉ ra những trường hợp có method cùng tên như `send`, `save`, `validate`, `process` nhưng khác nghĩa, side effect, quyền truy cập và hậu điều kiện.
- Kiểm tra khả năng **thay thế an toàn theo hành vi** (behavioral substitutability/Liskov Substitution Principle, LSP), không chỉ kiểm tra TypeScript có compile hay không.
- Dùng port và adapter để chuẩn hóa hợp đồng **khi trách nhiệm thực sự tương đương**, đồng thời tránh interface quá lớn hoặc “fake polymorphism”.
- Chọn **Rename Method**, **Change Function Declaration**, **Extract Interface**, **Adapter**, **Move Method**, **Split Interface** hay giữ nguyên có lý do.
- Viết contract test cho các implementation và kiểm tra lỗi, side effect, dữ liệu rỗng/không hỗ trợ, retries, versioning và quyền truy cập.
- Lập kế hoạch migration khi có caller, API, event hoặc dữ liệu lịch sử đang dùng interface cũ.

## 2. Vấn đề của giao diện thiếu thống nhất

Một interface nên giúp người dùng suy luận:

> “Khi tôi cần một loại công việc cụ thể, tôi có thể yêu cầu nó bằng hợp đồng nào, và điều gì được bảo đảm khi lời gọi thành công hoặc thất bại?”

Nếu nhiều thành phần cung cấp cùng năng lực nhưng dùng các tên, tham số, kiểu trả về và cách báo lỗi khác nhau không có chủ đích, caller phải học các chi tiết riêng và lặp chuyển đổi:

~~~typescript
if (provider === "ALPHA") {
  const raw = await alpha.requestRate({ zone: "INNER", grams: 1500 });
  return raw.feeMinorVnd;
}

if (provider === "BETA") {
  const raw = await beta.calculateDelivery({
    shippingZone: "INNER",
    kilograms: 1.5
  });
  return raw.pricing.estimateVnd;
}

throw new Error("Unsupported provider");
~~~

Đây là đoạn minh họa, không phải adapter production. Caller đang biết **chi tiết payload của hai provider** và tự quy đổi đầu vào. Nếu logic lặp tại trang giỏ hàng, API, job và báo cáo, đổi một provider sẽ kéo theo nhiều sửa.

Nhưng chiều ngược lại cũng nguy hiểm:

~~~typescript
interface AnyProcessor {
  process(payload: unknown): Promise<unknown>;
}
~~~

Một `PaymentCaptureService`, một `EmailSender` và một `SearchIndexer` đều có thể viết method `process` nhưng **không cùng trách nhiệm, không có cùng hậu điều kiện và không nên thay thế cho nhau**. Ép tất cả vào `AnyProcessor` chỉ chuyển sự không thống nhất thành một hợp đồng gần như không có ý nghĩa.

### 2.1. Ba cấp độ giống nhau

| Cấp độ | Ví dụ | Có nên dùng chung interface? |
| --- | --- | --- |
| **Giống từ/cú pháp** | `send(email)` và `send(money)` | Chưa đủ, thường không |
| **Giống thao tác kỹ thuật** | Cả hai gọi HTTP POST, parse JSON | Chưa đủ; transport không phải trách nhiệm domain |
| **Cùng mục đích và contract** | Hai provider cùng trả **báo giá giao hàng dự kiến** theo input tương đương | Có thể, nếu tiền điều kiện, hậu điều kiện và lỗi phù hợp |
| **Cùng một phần khả năng** | Provider A có quote + reserve, provider B chỉ quote | Tách interface quote; không ép B phải reserve |
| **Liên quan trong một workflow** | Quote, reserve, confirm shipment | Không mặc định gộp; chúng có thời điểm và side effect khác |

**“Cùng trách nhiệm” là một khẳng định về ngữ nghĩa và quyền sở hữu thay đổi**, không phải phép so sánh tên method.

## 3. Dùng sáu câu hỏi để kiểm tra trách nhiệm có thật sự giống

Khi nhìn hai class, trả lời:

1. **Mục đích:** Người gọi muốn giải quyết cùng một câu hỏi/hành động nghiệp vụ không?
2. **Tiền điều kiện:** Input hợp lệ, quyền truy cập, giới hạn và thời điểm có cùng nghĩa không?
3. **Hậu điều kiện:** Khi thành công, điều gì phải đúng? Khi thất bại, điều gì không được xảy ra?
4. **Side effect:** Chỉ đọc, đặt giữ, ghi tiền, phát event hay gửi thông báo? Có thể retry an toàn không?
5. **Kiểu kết quả và lỗi:** Có thể chuẩn hóa mà **không mất thông tin quan trọng hoặc nói sai** không?
6. **Lý do thay đổi:** Hai implementation có thể thay thế nhau trong cùng use case hay chỉ ngẫu nhiên dùng từ giống nhau?

Một bảng đánh giá ngắn:

| Tiêu chí | Hai API báo giá vận chuyển | Báo giá và giữ vận chuyển |
| --- | --- | --- |
| Câu hỏi của caller | Phí dự kiến bao nhiêu? | Một bên hỏi phí, bên kia đặt giữ |
| Side effect nghiệp vụ | Không tạo reservation | Reserve thay đổi trạng thái |
| Input chính | Điểm đến, khối lượng, mức dịch vụ | Quote facts so với lệnh có order/key |
| Kết quả | Ước tính, currency, provider | Reservation ID/trạng thái/expiry |
| Lỗi | Không hỗ trợ vùng, provider unavailable | Hết năng lực, conflict, timeout sau commit |
| Retry | Truy vấn không tiêu thụ reservation | Cần idempotency |
| Khả năng thay thế | Có thể, nếu hợp đồng ước tính tương đương | Không thể thay thế trực tiếp |

**Mấu chốt:** Một hai tên method tương tự không vượt qua bảng này thì chưa có lý do tạo một interface chung.

## 4. Nguyên tắc thay thế: giống kiểu chưa đủ

TypeScript sử dụng kiểm tra kiểu mang tính cấu trúc. Hai object có chữ ký tương đương về dạng có thể cùng thỏa một interface:

~~~typescript
interface Action {
  execute(id: string): Promise<void>;
}

const sendReminder: Action = {
  async execute(id) {
    // Gửi lời nhắc cho id.
  }
};

const deleteAccount: Action = {
  async execute(id) {
    // Xóa dữ liệu tài khoản id.
  }
};
~~~

Cả hai có `execute(id: string): Promise<void>`, nhưng hoàn toàn **khác ngữ nghĩa**. Caller mong gửi lời nhắc không thể thay bằng xóa tài khoản, dù compiler không báo lỗi.

### 4.1. Liskov Substitution Principle ở mức thực hành

Một implementation chỉ có thể thay thế implementation khác cho cùng một port nếu **consumer vẫn nhận được những bảo đảm mà port đã hứa**. Cần xem:

- Không lén đòi hỏi **tiền điều kiện mạnh hơn** khiến request hợp lệ theo port bị từ chối bất ngờ.
- Không đưa ra **hậu điều kiện yếu hơn** khiến caller phải kiểm tra thêm loại provider để tin kết quả.
- Không phá bất biến về trạng thái, side effect, quyền và thông tin lỗi.
- Không thay nghĩa của đơn vị: gram với kilogram, số tiền nguyên VND với giá trị float khác currency.
- Không biến quote đọc thành lệnh reserve hoặc thu phí.
- Không bỏ hỗ trợ một năng lực mà interface tuyên bố là phổ quát; nếu provider thiếu khả năng, phải mô hình hóa rõ tính năng hỗ trợ hoặc tách port.

LSP không yêu cầu mọi provider cho **cùng mức phí**: đó là kết quả được phép khác nhau. Nó yêu cầu cùng câu hỏi được trả lời theo **cùng ý nghĩa**, như cùng tiền tệ, cách biểu diễn và thời điểm cam kết.

### 4.2. Hợp đồng phải chứa thông tin đủ để phân biệt

Nếu một provider chỉ cung cấp **ước tính** còn provider khác cung cấp **giá chốt đảm bảo 30 phút**, không được trả cả hai như một `GuaranteedQuote`. Có thể:

- Chỉ thống nhất phần thật sự chung là `EstimatedQuote`.
- Tách `GuaranteedRateReservationPort` cho năng lực giữ mức giá.
- Có một result type phân biệt estimate/guarantee với điều kiện phù hợp.
- Nếu use case thật sự bắt buộc guarantee, chỉ lựa chọn provider đáp ứng contract đó.

Ép những khác biệt nghiệp vụ quan trọng thành null/default hoặc một method “làm gì cũng được” là **giao diện giả thống nhất**.

## 5. Tình huống xuyên suốt: hai hãng cùng báo phí nhưng API khác

Giả sử checkout cần hiển thị **báo giá giao hàng dự kiến**, không đặt giữ hàng/vận chuyển. Hệ thống tích hợp:

- **AlphaCarrier:** nhận khối lượng bằng gram, vùng `zoneCode`; trả số tiền nguyên VND ở `feeMinorVnd`.
- **BetaCarrier:** nhận khối lượng bằng kilogram, vùng `shippingZone`; trả số tiền nguyên VND tại `pricing.estimateVnd`.

Cả hai API và số liệu trong bài đều là **giả định để học**. Với VND, đơn vị nhỏ nhất thông dụng được trình bày ở đây là số nguyên VND. Hệ thống thật phải xác minh minor-unit theo currency, API provider và chính sách làm tròn trước khi dùng.

### 5.1. Những gì nghiệp vụ yêu cầu

- Input có điểm đến `INNER`/`OUTER` và khối lượng nguyên gram dương.
- Query trả phí dự kiến **không âm**, biểu diễn bằng số nguyên VND an toàn.
- Kết quả cho biết **provider**, `currency` và tính chất `ESTIMATE`.
- Query không tạo vận đơn, không giữ chỗ, không trừ tồn kho.
- Trường hợp provider từ chối vùng, timeout, không có dữ liệu hoặc response sai schema phải được diễn đạt theo hợp đồng; không âm thầm coi phí là 0.
- Caller không cần biết Alpha dùng gram hay Beta dùng kilogram.
- Khi đặt đơn thật, pricing cần được xác minh lại hoặc chốt theo quy tắc đặt hàng; quote chỉ là ảnh chụp tại thời điểm đọc.

### 5.2. Các API bên ngoài

~~~typescript
type Zone = "INNER" | "OUTER";

interface AlphaCarrierClient {
  requestRate(request: {
    zoneCode: string;
    weightGrams: number;
  }): Promise<unknown>;
}

interface BetaCarrierClient {
  calculateDelivery(request: {
    shippingZone: string;
    weightKilograms: number;
  }): Promise<unknown>;
}
~~~

Các client trả `unknown` để nhấn mạnh rằng **HTTP JSON phải được kiểm chứng tại runtime**, không chỉ cast sang type mong muốn. Trong production, API còn có authentication, version, timeout, cancellation, quotas, correlation ID và chính sách vùng.

Một response minh họa:

~~~json
{
  "feeMinorVnd": 30000
}
~~~

Response từ Beta minh họa:

~~~json
{
  "pricing": {
    "estimateVnd": 32000
  }
}
~~~

**Hai con số khác nhau không phải lỗi hợp đồng**: mỗi hãng có thể báo mức phí khác. Cả hai cùng đáp ứng trách nhiệm “trả một **ước tính phí giao hàng** theo input hợp lệ”.

## 6. Port chung: thống nhất ngữ nghĩa ở ranh giới domain

~~~typescript
type ShippingQuoteRequest = Readonly<{
  zone: Zone;
  weightGrams: number;
}>;

type CarrierId = "ALPHA" | "BETA";

type EstimatedShippingQuote = Readonly<{
  carrier: CarrierId;
  kind: "ESTIMATE";
  feeVnd: number;
  currency: "VND";
}>;

interface ShippingQuotePort {
  quote(request: ShippingQuoteRequest):
    Promise<EstimatedShippingQuote>;
}
~~~

Port định nghĩa **trách nhiệm** chứ không mô tả HTTP:

- Input là facts dùng cho báo giá, không phải cấu trúc riêng của hãng.
- Output là một dự toán có nghĩa với checkout.
- `kind: "ESTIMATE"` giúp tránh nhầm với việc giữ giá hoặc đã đặt chuyến.
- `currency: "VND"` làm rõ ý nghĩa `feeVnd`; không phải “một con số tiền bất kỳ”.
- Việc port trả Promise nói rằng nguồn có thể bất đồng bộ, **không** tự có nghĩa là tác động phụ nghiệp vụ.

### 6.1. Bất biến đầu vào và đầu ra

~~~typescript
function assertQuoteRequest(
  request: ShippingQuoteRequest
): void {
  if (
    request.zone !== "INNER" &&
    request.zone !== "OUTER"
  ) {
    throw new Error("Unsupported zone");
  }

  if (
    !Number.isSafeInteger(request.weightGrams) ||
    request.weightGrams <= 0
  ) {
    throw new Error("Invalid weight");
  }
}

function requireFeeVnd(value: unknown): number {
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value < 0
  ) {
    throw new Error("Invalid carrier quote");
  }
  return value;
}
~~~

Hai hàm kiểm tra ở mức minh họa. Khi dữ liệu đến từ network, việc kiểm tra `zone` vẫn cần xảy ra ở boundary thật. Với giá trị cân nặng khổng lồ hoặc vượt giới hạn provider, adapter phải từ chối cụ thể; một phép chia ra kilogram **không tự bảo đảm** provider hỗ trợ input đó.

### 6.2. Những điều port không được hứa quá mức

Port trên **không hứa**:

- Hai provider sẽ trả cùng fee.
- Provider luôn khả dụng.
- Kết quả luôn được bảo đảm trong tương lai.
- Báo giá đủ để đặt vận đơn.
- Có thể gọi query này để giữ mức giá.
- Có thể dùng kết quả thay cho kiểm tra khi checkout commit.

Khai báo ít nhưng **chính xác** tốt hơn một interface chứa bảo đảm mà implementation không thể giữ.

## 7. Adapter cho AlphaCarrier

~~~typescript
class AlphaShippingQuoteAdapter implements ShippingQuotePort {
  constructor(private readonly client: AlphaCarrierClient) {}

  async quote(
    request: ShippingQuoteRequest
  ): Promise<EstimatedShippingQuote> {
    assertQuoteRequest(request);

    const raw = await this.client.requestRate({
      zoneCode: request.zone,
      weightGrams: request.weightGrams
    });

    if (
      typeof raw !== "object" ||
      raw === null ||
      !("feeMinorVnd" in raw)
    ) {
      throw new Error("Invalid Alpha quote payload");
    }

    return {
      carrier: "ALPHA",
      kind: "ESTIMATE",
      feeVnd: requireFeeVnd(raw.feeMinorVnd),
      currency: "VND"
    };
  }
}
~~~

Adapter sở hữu mapping giữa `ShippingQuoteRequest` và yêu cầu cụ thể của Alpha. Nếu API đổi `feeMinorVnd` sang một object khác, **chỉ adapter Alpha và contract test tương ứng** cần hiểu schema mới, miễn kết quả domain không thay nghĩa.

Chú ý: ví dụ không chuyển lỗi mạng sang một kiểu lỗi domain cụ thể. Ở sản phẩm thật, phải xác định policy retry, timeout và lỗi “không hỗ trợ vùng” so với “provider tạm lỗi”. Việc xử lý exception là một phần hợp đồng; không được đồng nhất mọi lỗi thành `feeVnd = 0`.

## 8. Adapter cho BetaCarrier

~~~typescript
class BetaShippingQuoteAdapter implements ShippingQuotePort {
  constructor(private readonly client: BetaCarrierClient) {}

  async quote(
    request: ShippingQuoteRequest
  ): Promise<EstimatedShippingQuote> {
    assertQuoteRequest(request);

    const raw = await this.client.calculateDelivery({
      shippingZone: request.zone,
      weightKilograms: request.weightGrams / 1_000
    });

    if (
      typeof raw !== "object" ||
      raw === null ||
      !("pricing" in raw) ||
      typeof raw.pricing !== "object" ||
      raw.pricing === null ||
      !("estimateVnd" in raw.pricing)
    ) {
      throw new Error("Invalid Beta quote payload");
    }

    return {
      carrier: "BETA",
      kind: "ESTIMATE",
      feeVnd: requireFeeVnd(raw.pricing.estimateVnd),
      currency: "VND"
    };
  }
}
~~~

Beta nhận kilogram nên adapter chuyển `weightGrams / 1_000`. Ví dụ giả định API Beta chấp nhận kilogram dạng số thập phân với độ chính xác phù hợp. Trong hệ thống thật, **độ chính xác, bậc tính cước, làm tròn lên bội 0,5 kg, giới hạn khối lượng và currency** phải được xác minh theo tài liệu provider; không tự làm tròn ở domain port nếu mỗi hãng có quy tắc khác nhau.

### 8.1. Hai interface bên ngoài không cần cùng tên

Alpha dùng `requestRate`, Beta dùng `calculateDelivery`. Chúng có thể vẫn giữ nguyên vì đó là **hợp đồng của đối tác**. Giao diện thống nhất là `ShippingQuotePort.quote` ở tầng ứng dụng/domain, không phải ép các SDK bên ngoài đổi tên.

### 8.2. Adapter có thể chứa truy cập sâu mà không là smell

~~~typescript
const fee = raw.pricing.estimateVnd;
~~~

Đường đi sâu ở **adapter chuyển đổi schema** có thể hợp lý. Nếu checkout controller, notification, report và business rule đều đọc `raw.pricing.estimateVnd` thì mới có dấu hiệu **Message Chains/Inappropriate Intimacy** lan rộng.

### 8.3. Kết quả khác nhau vẫn cùng contract

Alpha có thể trả 30.000 VND và Beta 32.000 VND cho cùng facts. Sự khác biệt giá là **đặc điểm hợp lệ của nhà cung cấp**, miễn những bảo đảm chung được giữ: loại báo giá, đơn vị, dữ liệu hợp lệ, không tạo reservation và lỗi theo hợp đồng.

## 9. Caller sau khi chuẩn hóa interface

Một service so sánh báo giá có thể làm việc với các implementation qua port:

~~~typescript
class QuoteComparisonService {
  constructor(
    private readonly carriers:
      ReadonlyArray<ShippingQuotePort>
  ) {}

  async listQuotes(
    request: ShippingQuoteRequest
  ): Promise<ReadonlyArray<EstimatedShippingQuote>> {
    assertQuoteRequest(request);

    const results: EstimatedShippingQuote[] = [];

    for (const carrier of this.carriers) {
      results.push(await carrier.quote(request));
    }

    return results;
  }
}
~~~

Ví dụ này có một **hợp đồng all-or-nothing**: nếu một provider ném lỗi, hàm ném lỗi và không trả danh sách một phần. Các lời gọi trước đó đã hoàn tất nhưng không đặt reservation theo contract query. Nếu sản phẩm cần trả giá các hãng còn hoạt động dù một hãng lỗi, phải thiết kế **partial result** rõ ràng, không âm thầm nuốt mọi exception.

### 9.1. Không ẩn thất bại dưới giá 0

Một thiết kế sai:

~~~typescript
try {
  return await quotePort.quote(request);
} catch {
  return {
    carrier: "ALPHA",
    kind: "ESTIMATE",
    feeVnd: 0,
    currency: "VND"
  };
}
~~~

Giá 0 có thể được hiểu là miễn phí giao hàng. Đây không phải fallback trung tính. Nếu business muốn cho phép tiếp tục checkout khi chưa tính được phí, result type cần diễn tả **“không báo giá được”**, không giả mạo một giá trị hợp lệ.

### 9.2. Kết quả thành công và thất bại có nhãn

Một lựa chọn khác khi thực sự cần partial results:

~~~typescript
type QuoteAttempt =
  | Readonly<{
      ok: true;
      quote: EstimatedShippingQuote;
    }>
  | Readonly<{
      ok: false;
      carrier: CarrierId;
      reason: "UNAVAILABLE" | "UNSUPPORTED_ZONE";
    }>;
~~~

Để dùng kiểu này đúng, adapter phải phân loại lỗi mạng/unsupported một cách đáng tin cậy; những lỗi lập trình hoặc dữ liệu không hợp lệ **không nên tự động** bị che thành `UNAVAILABLE`. Không bắt buộc mọi ứng dụng phải triển khai kiểu kết quả này.

## 10. Sơ đồ ranh giới: thống nhất domain, giữ sự khác biệt tại adapter

~~~mermaid
flowchart TB
    UI["Checkout / quote comparison"] --> P["ShippingQuotePort.quote(request)"]
    P --> A["AlphaShippingQuoteAdapter"]
    P --> B["BetaShippingQuoteAdapter"]
    A --> AC["Alpha API<br/>requestRate: grams"]
    B --> BC["Beta API<br/>calculateDelivery: kilograms"]
    A --> V["EstimatedShippingQuote<br/>feeVnd / carrier / ESTIMATE"]
    B --> V
    V --> UI
~~~

Port giúp một use case có thể phụ thuộc vào **một trách nhiệm có ý nghĩa**. Mỗi adapter vẫn chịu trách nhiệm cho schema, đơn vị đo, lỗi và giới hạn riêng của nhà cung cấp.

## 11. Ví dụ đối chứng: hai method giống tên nhưng khác trách nhiệm

~~~typescript
interface NotificationSender {
  send(message: {
    recipientEmail: string;
    subject: string;
    body: string;
  }): Promise<void>;
}

interface MoneyTransferService {
  send(request: {
    sourceAccountId: string;
    targetAccountId: string;
    amountMinor: bigint;
    currency: string;
  }): Promise<string>;
}
~~~

Cùng tên `send`, cùng hình thức gọi async. Nhưng:

| Tiêu chí | Gửi email | Chuyển tiền |
| --- | --- | --- |
| Mục đích | Giao tiếp với người nhận | Thay đổi số dư hoặc ghi lệnh chuyển tiền |
| Đầu vào | Địa chỉ, tiêu đề, nội dung | Tài khoản, tiền, quyền truy cập |
| Kết quả | Đã gửi/yêu cầu gửi theo contract | Transaction ID hoặc trạng thái lệnh |
| Retry | Có thể gửi trùng email | Có thể chuyển tiền hai lần nếu thiếu idempotency |
| Bất biến | Consent, deliverability, template | Số dư, currency, chống giao dịch trùng |
| Error | Invalid recipient, provider unavailable | Insufficient funds, fraud review, conflict |
| Interface chung `send(any)`? | Không có giá trị domain | Có thể cực kỳ nguy hiểm |

Một generic `Sender` nếu làm mất dữ liệu domain có thể khiến compiler dễ thỏa nhưng consumer không thể suy luận an toàn. Nếu có một thư viện hạ tầng chung phục vụ HTTP transport, đó là **tầng khác**, không phải bằng chứng cùng trách nhiệm nghiệp vụ.

### 11.1. Giống danh từ cũng chưa đủ

Hai service đều gọi `validate` không nhất thiết có cùng contract:

- `ValidateEmailAddress` kiểm tra cú pháp hoặc domain.
- `ValidatePaymentAuthorization` kiểm tra quyền tạo giao dịch.
- `ValidateShipmentAddress` có thể gọi đối tác để kiểm tra vùng phục vụ.

Nếu một caller đổi implementation validator mà không nhận ra side effect/quyền khác nhau, có thể tạo bug. Tên method `validate` quá chung nên cần **context về input và nghĩa**.

## 12. Quote và Reserve: cùng lĩnh vực, khác lời hứa

Một provider vận chuyển thường có nhiều năng lực:

- `quote`: hỏi phí dự kiến.
- `reserve`: đặt giữ chỗ hoặc tạo yêu cầu vận chuyển.
- `confirm`: xác nhận giao hàng.
- `cancel`: hủy yêu cầu theo điều kiện.
- `track`: xem trạng thái.

Chúng liên quan cùng domain nhưng **không phải một operation**.

### 12.1. Interface sai: cờ điều khiển ý định

~~~typescript
interface ShippingProcessor {
  process(
    input: {
      zone: string;
      weightGrams: number;
      orderId?: string;
    },
    reserve: boolean
  ): Promise<number | string>;
}
~~~

Caller phải tự giải mã:

- Nếu `reserve = false` trả fee, nếu `true` trả reservation ID?
- Khi reserve lỗi, có thể quote còn đúng không?
- Một lời gọi có thể tạo side effect không?
- Nếu quên `orderId` khi reserve thì sao?
- Retry có thể ghi trùng không?

Đây là **Boolean Parameter / Flag Argument** che hai trách nhiệm. Union `number | string` cũng khiến caller kiểm tra runtime, và `orderId?` cho phép dữ liệu không hợp lệ về mặt cấu trúc.

### 12.2. Tách interface theo hành vi

~~~typescript
interface ShippingQuotePort {
  quote(request: ShippingQuoteRequest):
    Promise<EstimatedShippingQuote>;
}

type ReserveShipmentCommand = Readonly<{
  orderId: string;
  carrier: CarrierId;
  idempotencyKey: string;
  zone: Zone;
  weightGrams: number;
}>;

type ShipmentReservation = Readonly<{
  reservationId: string;
  carrier: CarrierId;
  status: "RESERVED";
}>;

interface ShipmentReservationPort {
  reserve(
    command: ReserveShipmentCommand
  ): Promise<ShipmentReservation>;
}
~~~

Một provider có thể hỗ trợ cả hai interface; một provider chỉ có quote **không nên phải giả lập reserve** bằng method ném `NotImplementedError`. Đó là dấu hiệu của việc **vi phạm Interface Segregation Principle (ISP)** và có thể vi phạm tiền điều kiện/hậu điều kiện của interface chung.

### 12.3. Không biến quote thành reservation

Nếu adapter gọi API đặt giữ chỉ để lấy phí, một request “xem giá” có thể tạo vận đơn hoặc thu phí dịch vụ. Tên `quote` không đủ; contract và test phải kiểm tra side effect của provider.

Một lệnh `reserve` sau timeout có thể đã thành công bên provider mà client chưa nhận response. Vì vậy, idempotency, reconciliation và giao dịch bền vững cần thiết tùy nghiệp vụ. **Không dùng những test quote để chứng minh an toàn của reserve.**

## 13. Interface Segregation: thống nhất phần chung, không ép phần khác

Một interface “cho mọi hãng” thường quá rộng:

~~~typescript
interface EveryCarrierFeature {
  quote(request: ShippingQuoteRequest):
    Promise<EstimatedShippingQuote>;
  reserve(command: ReserveShipmentCommand):
    Promise<ShipmentReservation>;
  printLabel(reservationId: string):
    Promise<Uint8Array>;
  track(reservationId: string):
    Promise<string>;
  cancel(reservationId: string):
    Promise<void>;
}
~~~

Nếu một provider không có chức năng in nhãn, nó không nên phải viết method giả. Nếu UI chỉ cần quote, nó cũng không nên được cấp quyền gọi `cancel`.

Phân tách theo **năng lực có hợp đồng ổn định**:

| Consumer | Năng lực thật sự cần | Port có thể dùng |
| --- | --- | --- |
| Giỏ hàng | Ước tính phí | `ShippingQuotePort` |
| Tạo đơn | Đặt giữ vận chuyển | `ShipmentReservationPort` |
| In nhãn kho | Tạo nhãn vận chuyển | `ShipmentLabelPort` |
| Theo dõi đơn | Lấy trạng thái giao | `ShipmentTrackingPort` |
| Hủy giao | Yêu cầu hủy vận đơn | `ShipmentCancellationPort` |

Không cần tạo mọi port ngay từ đầu khi chưa có use case. Chỉ tách khi có **sự khác nhau về trách nhiệm, quyền hoặc khả năng hỗ trợ**, không phải “mỗi method phải có một interface”.

### 13.1. Một class được phép triển khai nhiều port

Nếu Alpha hỗ trợ quote và reserve, một implementation adapter có thể cung cấp hai năng lực. Điều này không sai. Điều nên tránh là **consumer chỉ cần quote phải phụ thuộc vào toàn bộ chức năng** của adapter.

### 13.2. Khả năng không hỗ trợ phải được mô hình hóa đúng

Nếu Beta chỉ báo giá cho vùng INNER, cần quyết định contract:

- `ShippingQuotePort.quote` chấp nhận mọi `Zone` nhưng cho phép trả **unsupported zone** với lỗi được mô tả rõ.
- Hoặc port công bố **capabilities/coverage** và consumer chỉ gọi vùng được hỗ trợ.
- Hoặc chỉ đăng ký Beta vào use case thực sự phù hợp.

Đừng trả một giá giả để che thiếu khả năng, cũng đừng hứa provider hỗ trợ mọi vùng khi thực tế không có.

## 14. Trách nhiệm chung và cùng lý do thay đổi

Một kỹ thuật hỏi rất hữu ích:

> “Nếu một yêu cầu nghiệp vụ đổi, hai class này có phải thay đổi **vì cùng một loại lý do** không? Hay chỉ tình cờ dùng một động từ giống nhau?”

Giả sử ticket:

> “Giỏ hàng phải so sánh phí dự kiến giữa Alpha và Beta; khi đổi provider, UI không được sửa mapping payload.”

Ticket này gợi ý cả Alpha và Beta cùng cung cấp **năng lực quote** cho use case. Một port thống nhất giúp giảm coupling.

Nhưng ticket khác:

> “Khi khách xác nhận đơn, shipment phải được đặt giữ một lần, chống trùng khi mạng timeout.”

Đây là **reserve**, không phải quote. Nếu thêm cờ `reserve` vào quote, các caller hỏi giá có thể vô tình kích hoạt side effect.

### 14.1. Bảng lý do thay đổi

| Thay đổi | Alpha quote adapter | Beta quote adapter | Quote domain/use case | Reserve workflow |
| --- | --- | --- | --- | --- |
| Alpha đổi tên field `feeMinorVnd` | Có | Không | Không, nếu contract giữ | Không |
| Beta đổi đơn vị cân | Không | Có | Không, nếu adapter quy đổi đúng | Có thể riêng |
| Giỏ muốn hiển thị currency | Có thể nếu nguồn thiếu | Có thể | Có thể thay view | Không |
| Thêm vùng giao mới | Có thể | Có thể | Có thể thay domain type | Có thể |
| Thay idempotency của reserve | Không | Không | Không | Có |
| Đổi timeout của quote | Có thể | Có thể | Có thể policy | Không mặc định |
| Thêm hãng báo giá thứ ba | Thường không | Thường không | Đăng ký adapter mới | Không, nếu chỉ quote |

Nếu thay **schema Alpha** mà mọi component khác phải sửa, đó là tín hiệu interface đang rò chi tiết. Nếu thay **chính sách giá chung** khiến nhiều nơi chính đáng cập nhật contract, không tự gọi đó là Shotgun Surgery.

## 15. Ba dấu hiệu của giao diện đang “thống nhất giả”

### 15.1. Cờ theo type hoặc provider trong mọi method

~~~typescript
function getQuote(provider: string, input: unknown) {
  if (provider === "ALPHA") {
    // Alpha-only details.
  } else if (provider === "BETA") {
    // Beta-only details.
  }
}
~~~

Nếu cùng `if/switch` xuất hiện ở UI, API, worker và report, có thể các caller đang phụ thuộc trực tiếp vào đặc điểm provider. Adapter/registry ở composition root có thể cô lập sự khác biệt.

Tuy nhiên, một switch **tập trung tại điểm lựa chọn provider** chưa chắc là smell; hệ thống cần chọn implementation đâu đó. Vấn đề là **logic riêng provider bị rải trong các consumer**, không phải còn một phép chọn.

### 15.2. Method có optional parameter chỉ dùng cho một implementation

~~~typescript
interface ConfusingQuote {
  quote(input: {
    zone: string;
    grams?: number;
    kilograms?: number;
    customerToken?: string;
    betaPlanCode?: string;
  }): Promise<number>;
}
~~~

Một caller muốn quote phải biết “Alpha dùng grams, Beta dùng kilograms”. Đây không phải contract chung mà là **tổng hợp parameter riêng của từng provider**.

### 15.3. Kết quả có những field không bao giờ cùng có nghĩa

~~~typescript
type AmbiguousResult = {
  price?: number;
  deliveryCost?: number;
  reservationId?: string;
  errorCode?: string;
};
~~~

Consumer phải dùng `if (provider === ...)` hoặc fallback `price ?? deliveryCost ?? 0`. Nó có thể nhầm **0** là miễn phí hợp lệ, hoặc coi một reservation ID là quote. Nên tách result theo **ngữ nghĩa nghiệp vụ**, dùng discriminated union nếu các trạng thái thật sự khác nhau.

## 16. Không phải cứ giống nhau là phải dùng inheritance

Một class có interface giống class khác không bắt buộc phải kế thừa một base class.

Các phương án:

| Phương án | Khi nên cân nhắc | Rủi ro |
| --- | --- | --- |
| **Rename Method** | Trách nhiệm giống, khác cách gọi trong cùng codebase | Breaking change với caller nếu public |
| **Extract Interface** | Nhiều implementation đáp ứng cùng contract | Interface được thiết kế quá rộng |
| **Adapter** | SDK bên ngoài khác schema/tên/đơn vị | Adapter che lỗi quan trọng hoặc thêm overhead |
| **Strategy** | Nhiều thuật toán biến thể cùng nhiệm vụ | Strategy cho từng hằng số thành boilerplate |
| **Polymorphism** | Caller có thể thay thế implementation theo hành vi | Ép subtype không giữ hợp đồng |
| **Composition** | Một class phối hợp nhiều năng lực độc lập | Có thể tăng số layer không cần thiết |
| **Shared pure function** | Hai nơi thực sự dùng cùng một rule | Gộp nhầm rule khác version |
| **Giữ hai interface** | Chỉ giống cú pháp, khác trách nhiệm | Có thể còn duplication kỹ thuật chấp nhận được |

Inheritance là một công cụ, không phải đích. Hai hãng vận chuyển có thể triển khai chung `ShippingQuotePort` bằng **structural typing/composition** mà không cần kế thừa một lớp `AbstractCarrier` chứa state, retry, logger, token, policy và các method không liên quan.

### 16.1. “Alternative Classes with Different Interfaces”

Đây là một code smell thường gặp khi **hai class phục vụ cùng vai trò trong use case nhưng được gọi bằng những bộ method khác nhau**, khiến code phải nhánh theo loại đối tượng. Phương pháp có thể gồm:

- Rename/Change Function Declaration cho hợp đồng trong code thuộc quyền quản lý.
- Extract Interface thể hiện hành vi chung.
- Adapter khi không thể sửa SDK/legacy API.
- Tách khác biệt thành strategy có mục đích.

Nhưng luôn kiểm tra **đúng là cùng trách nhiệm**. Nếu không, đổi tên để chúng nhìn giống chỉ khiến người đọc khó hiểu hơn.

### 16.2. Abstraction theo consumer hơn là theo provider

`AlphaCarrier` và `BetaCarrier` có thể có hàng chục API: báo phí, lưu vận đơn, tra cứu trạng thái, in tem. Không nhất thiết domain phải có một interface `Carrier` chứa mọi thứ.

Use case “so sánh báo giá” cần `ShippingQuotePort`. Use case “đặt giữ” cần `ShipmentReservationPort`. **Các port theo trách nhiệm của consumer** giúp tránh sửa cả application khi provider bổ sung một API không liên quan.

## 17. Contract tests: xác minh các implementation thay thế được nhau

Một implementation được nhận là `ShippingQuotePort` khi nó đáp ứng cùng **các bất biến hợp đồng**. Unit test cho một fake chỉ cho biết caller dùng interface đúng, chưa chứng minh adapter thật map schema đúng.

### 17.1. Bộ bất biến dùng chung

~~~typescript
function assertEstimatedQuote(
  quote: EstimatedShippingQuote,
  expectedCarrier: CarrierId
): void {
  expect(quote.carrier).toBe(expectedCarrier);
  expect(quote.kind).toBe("ESTIMATE");
  expect(quote.currency).toBe("VND");
  expect(Number.isSafeInteger(quote.feeVnd)).toBe(true);
  expect(quote.feeVnd).toBeGreaterThanOrEqual(0);
}
~~~

Đây là **một phần contract chung**, không đủ để kiểm tra đúng số tiền hoặc side effect. Phải có test riêng theo payload/đơn vị của từng hãng.

### 17.2. Test adapter Alpha

~~~typescript
describe("AlphaShippingQuoteAdapter", () => {
  it("maps rate response to a VND estimate", async () => {
    const requestRate = jest.fn().mockResolvedValue({
      feeMinorVnd: 30_000
    });
    const adapter = new AlphaShippingQuoteAdapter({
      requestRate
    });

    const result = await adapter.quote({
      zone: "INNER",
      weightGrams: 1_500
    });

    expect(requestRate).toHaveBeenCalledWith({
      zoneCode: "INNER",
      weightGrams: 1_500
    });
    expect(result.feeVnd).toBe(30_000);
    assertEstimatedQuote(result, "ALPHA");
  });

  it("rejects an invalid provider amount", async () => {
    const adapter = new AlphaShippingQuoteAdapter({
      requestRate: async () => ({
        feeMinorVnd: -20
      })
    });

    await expect(adapter.quote({
      zone: "INNER",
      weightGrams: 1_500
    })).rejects.toThrow("Invalid carrier quote");
  });
});
~~~

Test còn cần kiểm tra response thiếu field, sai currency nếu provider có trả currency, timeout và trạng thái “unsupported zone”. Với mock provider, test trên chủ yếu xác minh mapping; **contract test với sandbox/fixture chính thức** mới giúp xác nhận schema provider thật.

### 17.3. Test adapter Beta và quy đổi đơn vị

~~~typescript
describe("BetaShippingQuoteAdapter", () => {
  it("converts grams to kilograms and normalizes the quote", async () => {
    const calculateDelivery = jest.fn().mockResolvedValue({
      pricing: {
        estimateVnd: 32_000
      }
    });
    const adapter = new BetaShippingQuoteAdapter({
      calculateDelivery
    });

    const result = await adapter.quote({
      zone: "OUTER",
      weightGrams: 1_500
    });

    expect(calculateDelivery).toHaveBeenCalledWith({
      shippingZone: "OUTER",
      weightKilograms: 1.5
    });
    expect(result.feeVnd).toBe(32_000);
    assertEstimatedQuote(result, "BETA");
  });

  it("rejects a payload without a valid price", async () => {
    const adapter = new BetaShippingQuoteAdapter({
      calculateDelivery: async () => ({
        pricing: {}
      })
    });

    await expect(adapter.quote({
      zone: "INNER",
      weightGrams: 1_000
    })).rejects.toThrow("Invalid Beta quote payload");
  });
});
~~~

Test cần ghi nhớ: đổi từ `grams` sang `kilograms` có thể làm thay đổi nghĩa nếu API Beta chỉ chấp nhận bội số cố định hoặc tự làm tròn lên. Nếu contract yêu cầu khối lượng billable, policy cần mô tả rõ cách làm tròn, không chỉ kiểm tra một ví dụ 1,5 kg.

## 18. Test ở cấp consumer: không phải biết provider riêng

~~~typescript
describe("QuoteComparisonService", () => {
  it("uses the same contract for both providers", async () => {
    const alpha: ShippingQuotePort = {
      quote: async () => ({
        carrier: "ALPHA",
        kind: "ESTIMATE",
        feeVnd: 30_000,
        currency: "VND"
      })
    };

    const beta: ShippingQuotePort = {
      quote: async () => ({
        carrier: "BETA",
        kind: "ESTIMATE",
        feeVnd: 32_000,
        currency: "VND"
      })
    };

    const service = new QuoteComparisonService([alpha, beta]);
    const result = await service.listQuotes({
      zone: "INNER",
      weightGrams: 1_500
    });

    expect(result).toEqual([
      {
        carrier: "ALPHA",
        kind: "ESTIMATE",
        feeVnd: 30_000,
        currency: "VND"
      },
      {
        carrier: "BETA",
        kind: "ESTIMATE",
        feeVnd: 32_000,
        currency: "VND"
      }
    ]);
  });

  it("returns an empty list when no providers are configured", async () => {
    const service = new QuoteComparisonService([]);
    await expect(service.listQuotes({
      zone: "INNER",
      weightGrams: 1_500
    })).resolves.toEqual([]);
  });
});
~~~

Theo hợp đồng ví dụ, danh sách provider rỗng trả `[]`, không phải phí 0. Một sản phẩm thật có thể chọn lỗi `NO_PROVIDERS_CONFIGURED` thay vì danh sách rỗng; cần ghi quy tắc này từ yêu cầu. Không tự suy rằng việc “không có báo giá” đồng nghĩa “miễn phí vận chuyển”.

### 18.1. Test nên ưu tiên hành vi thay vì khóa tên implementation

Caller có thể chọn Alpha hay Beta qua dependency injection mà không biết SDK tên gì. Test của consumer nên assert kết quả domain và lỗi được bảo đảm. Test adapter kiểm tra payload và chuyển đổi; không bắt test UI dựng response `raw.pricing.estimateVnd`.

### 18.2. Test khi một provider không hỗ trợ

Nếu Beta không hỗ trợ OUTER, contract test phải xác minh nó **báo unsupported theo hợp đồng** chứ không trả 0 hoặc giả một giá. Consumer phải quyết định hiển thị “không có báo giá” hay bỏ provider đó. Cách triển khai cụ thể phụ thuộc vào loại kết quả/lỗi đã được thống nhất.

## 19. LSP: kiểm thử cả những hành vi khó thấy từ signature

Một hàm gọi được qua `ShippingQuotePort` nhưng chưa chắc là implementation đúng. Xét các trường hợp:

| Trường hợp | TypeScript có thể không báo? | Vì sao vi phạm hợp đồng hoặc cần thiết kế lại? |
| --- | --- | --- |
| Trả phí bằng USD nhưng gán `currency: "VND"` | Có | Sai đơn vị tiền tệ |
| Báo giá rồi tự gọi `reserveShipment` | Có | Query tạo side effect nghiệp vụ |
| Trả số âm hoặc `NaN` | Có | Phá bất biến giá trị |
| Trả `0` khi timeout | Có | Giả mức giá hợp lệ |
| Yêu cầu `orderId` dù port chỉ yêu cầu zone + weight | Có nếu implementation tự throw | Làm mạnh tiền điều kiện |
| Trả giá đã chốt khi contract hứa estimate | Không hẳn vi phạm, nhưng ngữ nghĩa cần rõ | Có thể cho khả năng mạnh hơn, không được làm caller hiểu nhầm |
| Bỏ hỗ trợ vùng ngoài mà port hứa hỗ trợ mọi vùng | Có | Không thỏa miền input |
| Phát event `ShipmentReserved` ở query | Có | Tác động phụ bất ngờ |
| Đọc cache thiếu tenant khi pricing phụ thuộc tenant | Có | Kết quả có thể lẫn dữ liệu |
| Không chống retry ở command reserve | Có | Side effect trùng khi timeout |

**Giữ chữ ký không đủ.** LSP phải được xem qua tiền/hậu điều kiện, lỗi, side effect và những gì consumer được phép tin.

### 19.1. Không ép mọi provider có cùng giới hạn

Provider A có thể giới hạn tối đa 20 kg, provider B 30 kg. Nếu port hứa mọi trọng lượng dương đều được báo giá, cả hai không thể thỏa trọn hợp đồng. Cần:

- Giới hạn miền input của port về phần thật sự chung (nếu hợp lý).
- Tách capability/query coverage trước khi gọi.
- Mô hình hóa trạng thái không hỗ trợ theo contract.
- Chỉ đăng ký adapter vào các use case/phạm vi có thể đáp ứng.

Điều **không** nên làm là im lặng clamp 25 kg về 20 kg vì “cho giống nhau”.

## 20. Không đồng nhất lỗi kỹ thuật với từ chối nghiệp vụ

Một adapter có thể gặp:

- **Validation error**: input không hợp lệ.
- **Unsupported capability**: provider không giao vùng yêu cầu.
- **Unavailable**: mạng timeout/hãng đang bảo trì.
- **Invalid provider payload**: schema response không đúng hoặc giá không hợp lệ.
- **Rate limited**: quá hạn mức.
- **Business rejection**: provider từ chối sau khi kiểm tra chính sách.
- **Unknown outcome**: đã gọi lệnh ghi nhưng chưa biết commit hay chưa.

Một interface chung nên mô tả điều consumer **cần phân biệt**. Không phải mọi exception đều cần một type phức tạp, nhưng tuyệt đối không nén lỗi có hậu quả khác nhau thành `false` hay `0` nếu làm sai quyết định.

### 20.1. Quote query và command reserve cần phân loại lỗi khác

Với quote, timeout thường chỉ nghĩa chưa lấy được giá. Với reserve, timeout **có thể đã tạo reservation** ở hệ thống bên ngoài. Việc bắt cả hai rồi trả `tryAgain: true` có thể nguy hiểm nếu reserve thiếu idempotency.

### 20.2. Trạng thái không có provider

`[]` từ `listQuotes` có thể là:

- Chưa cấu hình provider.
- Tất cả provider không phục vụ vùng.
- Mọi provider đang lỗi.
- User không có quyền xem.
- Input thiếu.

Nếu sản phẩm cần phân biệt, hãy có result type với lý do phù hợp. Chỉ để một `[]` là hợp lý khi **hợp đồng use case** tuyên bố “không có tùy chọn hiển thị” và chi tiết khác được xử lý ở nơi khác.

## 21. Giao diện thiếu thống nhất có thể do name drift, không phải architecture

Không phải mọi trường hợp đều cần adapter hay domain port. Ví dụ trong một codebase do nhóm sở hữu:

~~~typescript
class UserRepository {
  findById(id: string): Promise<User | null> {
    throw new Error("Example");
  }
}

class OrderRepository {
  getOrder(id: string): Promise<Order | null> {
    throw new Error("Example");
  }
}
~~~

Cả hai đều tìm entity theo ID, nhưng **UserRepository và OrderRepository không thay thế nhau**. Nếu hai tên `findById` và `getOrder` gây khó khăn cho conventions, **Rename Method** có thể cải thiện tính nhất quán nội bộ mà không tạo một `IRepository<unknown>` dùng chung.

### 21.1. Đặt tên thống nhất có giá trị, nhưng không bằng đồng nhất trách nhiệm

Một quy ước `findById` trả `null` khi không có bản ghi, `getById` ném lỗi nếu không có có thể giúp caller hiểu contract. Ngược lại, nếu cả hai dùng tùy tiện, người dùng API phải đọc implementation để đoán.

Thống nhất tên nên đi kèm **thống nhất ý nghĩa không tìm thấy, lỗi và side effect**. Không đổi mọi method `get` thành `find` trong một PR lớn mà chưa kiểm tra caller.

### 21.2. Không ép một interface cho mọi repository

User và Order có bất biến, quan hệ, cách lưu và quyền truy cập khác. Một generic repository ở tầng hạ tầng có thể có lý do riêng, nhưng không được coi nó là lời giải mặc định cho “method cùng là truy vấn”.

## 22. Quy trình refactoring có căn cứ

### Bước 1 — Chọn một luồng hoặc ticket có thật

Ví dụ:

> “Thêm hãng Beta vào trang so sánh phí, không để checkout controller biết đơn vị kilogram hay schema pricing của Beta. Không được tạo vận đơn khi chỉ xem phí.”

Từ ticket suy ra mục tiêu **cùng trách nhiệm báo giá**, không phải yêu cầu thống nhất mọi API vận chuyển.

### Bước 2 — Tìm các caller và hợp đồng hiện tại

Kiểm tra chỗ gọi `requestRate`, `calculateDelivery`, các bản sao tính fee, error handling và các nơi đang chọn provider bằng `if/switch`. Xem SDK/provider contract, consumer, test và version đang hỗ trợ.

### Bước 3 — Dựng bảng so sánh ngữ nghĩa

Ghi mục đích, input, output, đơn vị, currency, permission, lỗi, side effect, consistency, timeout và khả năng retry. Nếu hai implementation không đáp ứng được cùng lời hứa, **dừng ý tưởng gom interface** hoặc thu hẹp phần chung một cách trung thực.

### Bước 4 — Chọn consumer contract nhỏ nhất nhưng đủ nghĩa

Ví dụ `ShippingQuotePort.quote(ShippingQuoteRequest)` trả `EstimatedShippingQuote`. Không đưa `reserve` vào cùng port vì giỏ hàng không cần nó.

### Bước 5 — Viết characterization tests

Test mapping hiện tại và những edge case thật: 0 gram, khối lượng lẻ, phí âm, response thiếu field, provider unavailable, currency không hỗ trợ. Nếu code cũ có bug, ghi rõ đó là bug được sửa; tránh gọi thay đổi chính sách là refactoring.

### Bước 6 — Viết adapter không đổi public SDK

Giữ API Alpha/Beta nguyên dạng ở boundary. Map sang domain input/output và kiểm tra runtime. Không để hai phần dữ liệu ngoại biên lan vào presenter hoặc use case.

### Bước 7 — Chuyển từng caller

Thử chuyển trang giỏ hàng trước. Nếu report lịch sử cần phí đã chốt, **không** chuyển nó sang query quote hiện tại chỉ vì dùng chung interface. Nó có trách nhiệm khác.

### Bước 8 — Thêm contract tests theo implementation

Chạy cùng các bất biến trên Alpha/Beta, cộng test riêng đơn vị và schema. Với provider thật, có thể dùng sandbox hoặc fixtures hợp lệ, không mặc định mock hoàn toàn chứng minh contract tích hợp.

### Bước 9 — Đọc lại diff và đo tác động

Một đổi schema của Beta còn buộc sửa checkout UI không? Có xuất hiện provider-specific branch ở nơi không cần biết provider không? Đã tạo thêm abstraction vô nghĩa hoặc làm mất thông tin lỗi chưa?

### Bước 10 — Giữ tương thích khi cần

Nếu interface cũ được public, có thể cần wrapper, version API, kế hoạch deprecation và kiểm kê consumer. Không xóa method đang được plugin, job hoặc client ngoài repo gọi khi chưa xác minh.

## 23. Tác động của versioning và dữ liệu lịch sử

Báo giá dự kiến và phí giao đã chốt là hai loại dữ liệu khác nhau:

~~~typescript
type EstimatedShippingQuote = Readonly<{
  carrier: CarrierId;
  kind: "ESTIMATE";
  feeVnd: number;
  currency: "VND";
}>;

type BookedShippingCharge = Readonly<{
  kind: "BOOKED";
  orderId: string;
  carrier: CarrierId;
  chargedFeeVnd: number;
  currency: "VND";
  rateVersion: string;
}>;
~~~

Nếu sau này provider tăng giá, **không được tính lại đơn đã chốt** bằng `quote` hiện tại. Lịch sử phải lưu snapshot phí hoặc thông tin rate version đủ để đối soát theo contract.

### 23.1. Adapter phải quản lý nhiều schema nếu có dữ liệu cũ

Provider Beta có thể đổi từ `pricing.estimateVnd` sang `quote.totalMinorVnd` ở API v2. Adapter hoặc versioned decoder có thể phải hỗ trợ cả hai theo hợp đồng. Không dùng một phép cast để “làm giống nhau” và vô tình đọc sai đơn vị.

### 23.2. Public API có thể không đồng nhất có chủ đích

Nếu API v1 có `shippingFee` còn API v2 có `deliveryEstimate`, phải bảo vệ consumer v1 khi còn nghĩa vụ hỗ trợ. Một domain port có thể chuẩn hóa phía trong mà không đổi JSON public ngay lập tức.

## 24. Liên hệ với các code smell của module

| Code smell | Tình huống có thể xuất hiện | Câu hỏi chẩn đoán |
| --- | --- | --- |
| **Long Method** | Controller có chuỗi `if provider`, convert unit, parse response, format và retry | Có nhiều trách nhiệm bị trộn không? |
| **Large Class** | `CarrierManager` chứa quote, reserve, payment, email, track của mọi provider | Các nhóm hành vi có lý do đổi riêng không? |
| **Duplicate Code** | Nhiều caller chép mapping schema/fee và logic điều kiện | Có cùng tri thức cần một nguồn không? |
| **Feature Envy** | Checkout service đọc sâu cấu trúc SDK của hãng để tự tính phí | Mapping/policy nên thuộc adapter hay domain? |
| **Shotgun Surgery** | Beta đổi field làm UI, API, report và worker cùng sửa | Có thể cô lập schema Beta ở adapter không? |
| **Repeated Conditionals** | Nhiều nơi có `switch (provider)` với cùng lựa chọn | Phải chọn implementation tập trung ở đâu? |
| **Message Chains** | Caller đọc `response.data.pricing.total...` | Có thể che schema trong adapter không? |
| **Inappropriate Intimacy** | Consumer biết state/đơn vị/provider internals | Có hiểu quá nhiều hơn nhu cầu không? |
| **Inconsistent Interfaces** | Hai implementation của cùng trách nhiệm dùng tên/contract khác; hoặc interface chung sai nghĩa | Có thật sự thay thế theo hành vi không? |

### 24.1. Không nhầm Duplicate Code với “thao tác giống nhau”

Hai nơi cùng gọi `send` không phải Duplicate Code có ý nghĩa nếu một nơi gửi email và một nơi chuyển tiền. Hai nơi cùng quy đổi **gram sang kilogram cho cùng provider** có thể là trùng tri thức phù hợp để tập trung ở adapter.

### 24.2. Không nhầm Shotgun Surgery với việc mở rộng chức năng thật

Thêm một cách vận chuyển mới có thể cần giá, UI, fulfillment, notification và migration. Đó là nhiều hợp đồng **thực sự được bổ sung**, không nhất thiết do interface xấu. Nhưng thay tên một trường của Beta mà kéo theo thay trong cả bốn thành phần thì là tín hiệu phụ thuộc ngoài ý muốn.

### 24.3. Không giải quyết Large Class bằng một interface rộng hơn

`ICarrierEverything` có thể gom các method chung vào một interface nhưng **không phân tách trách nhiệm**. Nếu nhiều consumer chỉ cần quote, nên dùng port quote hẹp và để workflow reserve riêng.

## 25. Tiêu chí đo cải thiện

Không có ngưỡng “trên ba method khác tên phải gộp”. Có thể dùng:

| Tín hiệu | Ý nghĩa tiềm năng | Giới hạn |
| --- | --- | --- |
| Số provider-specific branches ở consumer | Có thể đang rò khác biệt adapter | Chọn provider ở composition root có thể hợp lý |
| Số vị trí parse schema Alpha/Beta | Có thể mapping bị phân tán | Adapter có thể có nhiều file/test hợp lệ |
| Số lần thêm provider buộc sửa UI | Có thể thiếu port chung | UI có thể cần thay vì tính năng mới thật |
| Số method `NotImplementedError` | Interface có năng lực không phổ quát | Một số API có trạng thái unsupported hợp lệ |
| Số optional field theo provider | Hợp đồng quá mơ hồ | Optional có thể cần cho nghiệp vụ thật |
| Số kiểu `any/unknown` ngoài adapter | Dữ liệu ngoài chưa được chuẩn hóa | `unknown` ở boundary là tốt để validate |
| Số lỗi do nhầm đơn vị hoặc currency | Contract thiếu thông tin | Cần xác định nguyên nhân bằng test/log |
| Change coupling giữa SDK và domain | Schema ngoài lan rộng | Có thể public contract liên quan |
| Coverage của contract tests | Implementation có được kiểm chứng như nhau? | Coverage không bảo đảm assertion đúng |
| Độ ổn định của consumer contract | Caller ít phải sửa vì internals | Cần đo cả latency/độ phức tạp mới |

**Một dấu hiệu có thể chấp nhận** là việc thêm provider mới chỉ cần adapter, đăng ký implementation và test contract, nếu use case quote không đổi. Nhưng tuyệt đối không biến đó thành mục tiêu “được phép thêm mọi provider mà không bao giờ sửa domain”: khi provider mang năng lực mới thật sự, contract có thể cần mở rộng hoặc tách mới.

## 26. Những sai lầm thường gặp

### Sai lầm 1 — Gộp hai class chỉ vì có method cùng tên

`send(email)` và `send(money)` không có trách nhiệm chung ở tầng domain. Tạo `ISender<any>` làm mất ngữ nghĩa và quyền.

### Sai lầm 2 — Thống nhất tên nhưng quên tiền/hậu điều kiện

Đổi `calculateDelivery` thành `quote` không làm nó tương đương nếu vẫn tự tạo reservation hoặc trả giá không có currency.

### Sai lầm 3 — Buộc provider thiếu năng lực cài method giả

`printLabel() { throw new Error("Not supported"); }` là tín hiệu interface quá rộng, nếu port đã hứa mọi carrier đều có năng lực in nhãn.

### Sai lầm 4 — Trả `null`/`0` cho mọi lỗi

Không có giá, lỗi mạng, unsupported zone và miễn phí hợp lệ có ý nghĩa khác nhau. Hợp đồng cần giữ đủ thông tin để caller quyết định đúng.

### Sai lầm 5 — Nhét mọi dữ liệu provider vào một parameter bag

`quote({ grams?, kilograms?, alphaToken?, betaPlanCode? })` buộc consumer hiểu provider. Port chung nên dùng đơn vị/khái niệm domain, adapter quy đổi.

### Sai lầm 6 — Dùng Boolean flag để hợp nhất query và command

`processShipping(input, true/false)` che khác biệt giữa hỏi phí và đặt giữ có side effect. Tách method/port với tên và contract cụ thể.

### Sai lầm 7 — Tạo inheritance cho vài mapping đơn giản

Một adapter nhỏ hoặc hàm mapper có thể dễ bảo trì hơn cây abstract class có hook phức tạp. Chọn mức abstraction theo nhu cầu thực.

### Sai lầm 8 — Chỉ kiểm tra TypeScript compile

Cùng shape `execute(id)` có thể là gửi nhắc nhở hoặc xóa tài khoản. LSP đòi tương đương **hành vi**, không chỉ cấu trúc.

### Sai lầm 9 — Đổi API provider tại nhiều consumer cùng lúc

Nếu thư viện bên ngoài là dependency không kiểm soát được, dùng adapter và chuyển caller từng bước. Không chỉnh SDK giả định chỉ để khớp naming.

### Sai lầm 10 — Dùng quote hiện tại cho phí lịch sử

Đơn đã chốt giá phải dùng snapshot/version phù hợp, không tính lại qua API ước tính ở thời điểm hiện tại.

### Sai lầm 11 — Bỏ qua vùng/khối lượng nhà cung cấp không hỗ trợ

Một port có miền input chung phải nói rõ unsupported behavior. Không âm thầm clamp khối lượng hoặc chọn zone khác để “giữ chung interface”.

### Sai lầm 12 — Coi mọi adapter đều cần có retry giống nhau

Query quote và command reserve có rủi ro khác. Các provider cũng có rate limit và idempotency API khác nhau. Contract có thể thống nhất **hành vi quan sát**, còn retry nội bộ phải tôn trọng từng provider.

### Sai lầm 13 — Đổi nhiều tên method nhưng không kiểm tra consumer

Một method trong API public có thể được client hoặc plugin gọi ngoài repo. Cần versioning/deprecation nếu hợp đồng đã được phát hành.

### Sai lầm 14 — Mục tiêu là giảm số interface bằng mọi giá

Một interface khổng lồ có thể nhìn “gọn” trong sơ đồ nhưng tăng quyền truy cập và làm consumer phụ thuộc vào năng lực không cần. Interface segregation phục vụ trách nhiệm, không phục vụ số dòng.

### Sai lầm 15 — Mục tiêu là tăng số interface bằng mọi giá

Một helper thuần chỉ dùng trong một module không nhất thiết cần interface, abstract factory, registry và adapter. Những tầng thêm phải bảo vệ một ranh giới có căn cứ.

## 27. Bài tập tình huống

### Bài A — Hai provider báo giá, tên API khác

Alpha có `requestRate(zone, grams)`, Beta có `calculateDelivery(zone, kilograms)`, đều trả ước tính VND, không reserve.

**Gợi ý:** Cùng trách nhiệm ở tầng domain. Tạo `ShippingQuotePort` và hai adapter chuẩn hóa đơn vị, schema và lỗi. Không ép SDK đối tác đổi tên.

### Bài B — Gửi mail và chuyển tiền cùng `send`

Nhóm muốn một `ISender<T>` để tái sử dụng controller chung cho hai hành động.

**Gợi ý:** Trách nhiệm, quyền, rủi ro retry và hậu điều kiện khác nhau. Có thể tái sử dụng phần transport/observability ở tầng hạ tầng, không coi hai hành động domain thay thế được nhau.

### Bài C — Provider chỉ báo phí

Beta chỉ cung cấp quote, Alpha có quote và reserve. Team yêu cầu mọi adapter implement `CarrierService` với cả hai method.

**Gợi ý:** Tách capability/port. Beta chỉ triển khai quote; không viết method reserve giả rồi ném lỗi từ một interface hứa reserve.

### Bài D — Response khác tên field

Alpha dùng `feeMinorVnd`; Beta dùng `pricing.estimateVnd`. UI hiện có `if (provider)` ở ba nơi để parse.

**Gợi ý:** Đây là khác biệt schema có thể cô lập ở adapter. Test mapping riêng và contract chung; UI chỉ nên nhận quote domain.

### Bài E — Hai method tên `validate`

Một validator kiểm tra input local, một validator gọi API xa và có thể ghi audit nghiệp vụ.

**Gợi ý:** Không vội dùng chung interface nếu side effect, timeout, quyền và lỗi khác. Có thể tách `parse/validateLocal` và `verifyWithProvider` với contract rõ.

### Bài F — Quote bị hiểu là giá chốt

Một hãng trả ước tính, hãng khác trả giá có hiệu lực 15 phút nhưng chỉ khi tạo reservation. Team muốn kết quả chung `feeVnd` và bỏ qua tính chất này.

**Gợi ý:** Không xóa thông tin cần cho quyết định. Có thể thống nhất estimate cho use case đọc, tách năng lực giữ giá/đặt giữ theo command và policy thời hạn.

### Bài G — Thêm đơn vị đo

Beta chuyển sang chấp nhận kg có bậc 0,5 kg; input domain vẫn là gram. Adapter hiện chia `/1000`.

**Gợi ý:** Cần xác minh rule quy đổi/làm tròn với provider và hợp đồng giá. Không tự làm tròn lên toàn hệ thống nếu chỉ Beta yêu cầu. Test các ranh giới 499/500/501 gram theo chính sách thật.

### Bài H — Generic repository

`UserRepository.findById` và `OrderRepository.findById` có cùng chữ ký dạng string → entity|null. Team muốn nhập làm một `Repository<unknown>`.

**Gợi ý:** Giống cơ chế truy xuất, không tự đồng nghĩa cùng trách nhiệm domain. Có thể thống nhất naming convention, nhưng quyền truy cập, bất biến và schema có thể cần port riêng.

### Bài I — LSP ở runtime

Một adapter trả `feeVnd: 0` mỗi khi network timeout, nhưng contract xem 0 là miễn phí hợp lệ.

**Gợi ý:** Không tương đương về hậu điều kiện. Phải phân biệt lỗi không lấy được báo giá với phí 0 hợp lệ, và test tình huống timeout.

### Bài J — Retry command reserve

Client timeout sau lệnh `reserve`, service thử lại mà không có idempotency key.

**Gợi ý:** Một reservation có thể đã được tạo. Cần contract chống trùng/reconciliation và integration test. Không dùng quy tắc retry của query cho command.

### Bài K — Trùng lựa chọn provider ở nhiều lớp

UI, controller, job và report đều có `switch(provider)` để gọi Alpha/Beta. Team muốn một switch lớn cho mọi chức năng.

**Gợi ý:** Có thể đưa lựa chọn adapter quote vào composition root/registry và dùng port hẹp. Nhưng không trộn quote, reserve, tracking, payment vào một God Service để chỉ còn một switch.

### Bài L — Thay schema provider

Beta đổi response từ `pricing.estimateVnd` sang `quote.amountMinorVnd`, gây lỗi trong 14 module.

**Gợi ý:** Tìm phạm vi schema ngoài bị lộ; chuyển mapping vào adapter và bảo vệ bằng contract test. Không cần 14 consumer hiểu biến thể API.

### Bài M — Không có provider

`QuoteComparisonService([])` trả `[]`. PM muốn hiển thị “Miễn phí giao hàng”.

**Gợi ý:** `[]` nghĩa là không có tùy chọn giá, không phải phí 0. Cần quyết định UI/error/empty state theo yêu cầu; không thay nghĩa output.

### Bài N — Đổi method public

API v1 cung cấp `getShippingCost`, code mới dùng `quote`. Một client cũ vẫn đang gọi v1.

**Gợi ý:** Cần adapter tương thích, version hoặc deprecation plan; không xóa public method chỉ vì naming mới hay hơn.

### Bài O — Một interface có nhiều optional field

`ShippingProcessor.process({ orderId?, grams?, kg?, quoteOnly?, labelFormat? })` được dùng cho quote, reserve và print label.

**Gợi ý:** Interface đang trộn nhiều trách nhiệm và các cặp tham số không hợp lệ. Tách các request/command và port theo năng lực; dùng discriminated unions khi có các trạng thái cùng domain nhưng khác dữ liệu bắt buộc.

### Bài P — Chỉ có một implementation và một caller

Một hàm `calculateTax(amount, rate)` thuần ở một module được gọi một lần. Team muốn lập port, adapter, factory để “thống nhất interface”.

**Gợi ý:** Chưa có bằng chứng cần đa hình hay cô lập nguồn ngoài. Một hàm rõ nghĩa và test phù hợp có thể là lựa chọn tốt hơn.

## 28. Checklist ra quyết định

- [ ] Tôi bắt đầu từ **use case và trách nhiệm**, không từ tên method giống nhau.
- [ ] Tôi đã kiểm tra input, output, tiền/hậu điều kiện, lỗi, side effect và quyền.
- [ ] Hai implementation thật sự có thể **thay thế về hành vi** trong cùng consumer.
- [ ] Tôi không gộp quote đọc với reserve ghi chỉ vì cùng thuộc shipping.
- [ ] Tôi hiểu capability nào là chung và capability nào chỉ có ở một provider.
- [ ] Port dùng đơn vị và khái niệm domain, không bắt consumer biết schema SDK.
- [ ] Adapter kiểm tra payload từ API ở runtime, không cast `unknown` mù quáng.
- [ ] Tôi không giả giá 0 cho timeout, unsupported hay missing response.
- [ ] Tôi xác định rõ currency và đơn vị đo; chuyển đổi và làm tròn theo contract thật.
- [ ] Tôi dùng interface segregation khi consumer chỉ cần một phần năng lực.
- [ ] Tôi không tạo `NotImplementedError` cho method mà interface hứa phải hỗ trợ.
- [ ] Tôi dùng contract tests chung và test mapping/đơn vị/lỗi riêng từng adapter.
- [ ] Tôi test query không tạo side effect nghiệp vụ khi hợp đồng yêu cầu.
- [ ] Tôi xem retry/idempotency khác nhau giữa query và command.
- [ ] Tôi không biến interface mới thành `AnyProcessor`, `EverythingContext` hay God Service.
- [ ] Tôi không tự tạo inheritance khi adapter/composition/hàm thuần dễ hiểu hơn.
- [ ] Tôi đọc caller, lịch sử thay đổi, lỗi và data contract trước khi đổi tên API public.
- [ ] Tôi xét dữ liệu lịch sử, fee đã chốt và policy version khi thống nhất kết quả.
- [ ] Tôi phân biệt refactoring giữ hành vi với sửa lỗi hoặc thay chính sách nghiệp vụ.
- [ ] Tôi đo cải thiện bằng **phạm vi thay đổi đúng trách nhiệm, độ rõ hợp đồng và tính đúng**, không chỉ số interface được dùng chung.

## 29. Kết luận

**Hai giao diện nên được thống nhất khi chúng đại diện cho cùng một trách nhiệm và có thể giữ cùng hợp đồng hành vi trong mắt consumer.** Tên method, số tham số hoặc việc cùng gọi HTTP không đủ. Hai hãng vận chuyển có thể khác API và schema nhưng cùng cung cấp **báo giá dự kiến**, nên adapter và port chung giúp checkout không phụ thuộc chi tiết đối tác. Ngược lại, báo giá và đặt giữ là hai lời hứa khác nhau dù cùng thuộc vận chuyển; gửi email và chuyển tiền cũng không phải một trách nhiệm chỉ vì cùng có method `send`.

Hãy kiểm chứng mục đích, tiền/hậu điều kiện, lỗi, side effect, quyền, version và khả năng thay thế trước khi chọn Rename Method, Extract Interface, Adapter, Strategy hay Split Interface. **Thống nhất đúng phần trách nhiệm chung và giữ khác biệt có nghĩa**, rồi bảo vệ bằng contract tests và kiểm tra consumer, sẽ giảm phụ thuộc và lỗi khi thay đổi mà không tạo một abstraction “đẹp trên sơ đồ nhưng sai trong thực tế”.
