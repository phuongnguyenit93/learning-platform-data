# Thiết kế giao diện giữa các phần sau khi phân chia

Một `OrderService` trong hệ thống bán hàng vừa quyết định thuế theo quốc gia, vừa gọi SDK thanh toán, vừa tạo nội dung hóa đơn HTML. Mỗi khi quy định thuế thay đổi, nhóm phải sửa class này. Khi nhà cung cấp thanh toán đổi API, lại sửa chính class đó. Khi thương hiệu thay mẫu hóa đơn, cũng tiếp tục sửa nó. Một class có **nhiều lý do độc lập để thay đổi** là dấu hiệu của **Divergent Change** (*nhiều lý do thay đổi*).

Tách class lớn thành các module nhỏ là bước đầu. Nhưng nếu sau khi tách, mọi module đều nhận toàn bộ `OrderEntity`, import kiểu của SDK, gọi lẫn nhau qua nhiều getter hoặc tự hiểu trạng thái giao dịch theo cách riêng, hệ thống vẫn khó thay đổi. **Giao diện giữa các phần** quyết định liệu việc phân chia có thực sự giảm coupling hay chỉ chuyển một class lớn thành nhiều class phụ thuộc chặt chẽ.

Bài học thuộc chương **Nhiều lý do thay đổi** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp học nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp.

Trọng tâm của bài:

> **Sau khi chia một thành phần theo các lý do thay đổi, hãy thiết kế hợp đồng để mỗi phần chỉ biết dữ liệu và hành vi cần thiết cho trách nhiệm của mình. Hợp đồng phải nói rõ ý nghĩa, lỗi, trạng thái, quyền sở hữu và thời điểm; không chỉ thống nhất tên phương thức hoặc kiểu dữ liệu.**

Ta sẽ dùng ví dụ đặt đơn hàng để thiết kế các boundary giữa application, domain, thuế, thanh toán, persistence và presentation; so sánh trước–sau bằng TypeScript; viết test hợp đồng minh họa; và xác định lúc nào nên dùng interface, DTO, value object, event hoặc một lời gọi trực tiếp đơn giản.

## 1. Vì sao tách class chưa đủ?

Hãy hình dung một service cũ:

~~~text
OrderService
  ├── đọc đơn và kiểm tra trạng thái
  ├── tính thuế theo vùng/quốc gia
  ├── gọi payment provider
  ├── cập nhật trạng thái đơn
  ├── tạo HTML hóa đơn
  └── gửi email xác nhận
~~~

Các trách nhiệm trên thay đổi vì những lý do khác nhau:

| Lý do thay đổi | Ví dụ trigger | Phần nên sở hữu quyết định |
| --- | --- | --- |
| Quy định thuế | Thuế suất, miễn giảm, jurisdiction hoặc cách làm tròn thay đổi | Tax policy/domain calculation |
| Nhà cung cấp thanh toán | SDK, authentication, trạng thái hoặc lỗi provider đổi | Payment adapter/integration |
| Quy tắc đơn hàng | Không cho xác nhận đơn thiếu hàng hoặc đã hủy | Order domain/application use case |
| Mẫu hóa đơn | Branding, ngôn ngữ, HTML/PDF hoặc accessibility đổi | Presentation/receipt renderer |
| Cách lưu trữ | Schema, index, transaction hoặc database đổi | Persistence adapter/repository |

Nếu một class phải thay đổi vì nhiều nhóm độc lập, **Divergent Change** đang xuất hiện. Tách theo trách nhiệm có thể tạo ra `TaxPolicy`, `PaymentGatewayAdapter`, `OrderPlacementService`, `ReceiptRenderer` và `OrderRepository`.

Nhưng việc tách tên lớp không đảm bảo ranh giới tốt. Ví dụ, `OrderService` có thể được thay bằng:

~~~text
OrderCoordinator
  → TaxManager
  → PaymentManager
  → InvoiceManager
  → RepositoryManager
~~~

Nếu các manager đều nhận nguyên `OrderEntity`, truy cập field của nhau và truyền tiếp SDK response, hệ thống chỉ có thêm tầng điều hướng. **Giao diện cần thể hiện trách nhiệm và ngữ nghĩa**, không chỉ tạo thêm class.

### 1.1. Phân biệt Divergent Change và Shotgun Surgery

| Code smell | Nhìn từ đâu? | Ví dụ |
| --- | --- | --- |
| **Divergent Change** | Một class/module thay đổi vì nhiều lý do không liên quan | `OrderService` đổi khi thuế, thanh toán và HTML thay đổi |
| **Shotgun Surgery** | Một thay đổi nghiệp vụ buộc sửa nhiều vị trí | Đổi một ngưỡng phí giao hàng phải sửa cart, checkout, banner và email |

Hai smell có thể xuất hiện cùng nhau. Tách `OrderService` giúp giảm nhiều lý do thay đổi trong một nơi; thiết kế interface tốt giúp mỗi thay đổi chỉ lan tới những phần thực sự cần biết. Nếu hợp đồng mới bị thay đổi mỗi lần một adapter đổi implementation, **Shotgun Surgery có thể xuất hiện ở ranh giới mới**.

### 1.2. Chia theo lý do thay đổi, không theo số dòng

Một class 400 dòng không tự động cần bốn class 100 dòng. Có thể một thuật toán 400 dòng vẫn là một trách nhiệm có cohesion cao. Ngược lại, một class 60 dòng chứa logic thuế, thanh toán và trình bày có thể đã có ba lý do thay đổi.

Hãy hỏi:

- Ai yêu cầu thay đổi phần này?
- Quy định hoặc hợp đồng nào chi phối nó?
- Thay đổi đó có thể xảy ra mà không đổi phần còn lại không?
- Ai chịu trách nhiệm kiểm thử và phát hành phần đó?
- Dữ liệu nào cần đi qua ranh giới để consumer hoàn thành công việc?

Đó là cơ sở để chọn boundary trước khi định nghĩa interface.

## 2. Interface là hợp đồng giữa bên cung cấp và bên sử dụng

Trong bài này, **giao diện** không chỉ là từ khóa `interface` của TypeScript. Nó là hợp đồng quan sát được giữa hai phần:

- **Consumer** là phần cần một khả năng hoặc dữ liệu.
- **Provider** là phần cung cấp khả năng hoặc dữ liệu ấy.
- **Contract** định nghĩa đầu vào, đầu ra, lỗi, trạng thái, thời điểm và các bảo đảm.
- **Boundary** là điểm mà dữ liệu hoặc quyền điều khiển đi từ phần này sang phần khác.

Một hợp đồng có thể được biểu diễn bằng:

- TypeScript `interface` hoặc `type`;
- DTO/value object có ngữ nghĩa;
- HTTP/JSON schema hoặc message/event schema;
- Function signature và tài liệu hành vi;
- Database port/repository contract;
- Protocol được kiểm tra bằng contract tests.

### 2.1. Cùng chữ ký chưa chắc cùng hợp đồng

~~~ts
interface PaymentPort {
  charge(amount: number): Promise<boolean>;
}
~~~

Chữ ký trên không nói:

- `amount` là VND, cent hay đơn vị tiền nhỏ nhất của currency khác;
- `true` nghĩa là đã authorize, đã capture hay chỉ nhận yêu cầu;
- Khi nào có thể retry;
- Lỗi timeout có thể xảy ra sau khi provider đã xử lý hay chưa;
- Có cần idempotency key không;
- Giao dịch có thể bị hoàn tiền hoặc hủy theo cách nào.

Hai adapter cùng triển khai `PaymentPort` nhưng hiểu `true` khác nhau sẽ khiến caller phải đoán. Một interface tốt phải **giảm việc đoán đó bằng hợp đồng rõ**.

### 2.2. Một contract tốt trả lời được những câu hỏi nào?

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| Input | Trường nào bắt buộc, đơn vị gì, miền hợp lệ nào? |
| Output | Giá trị biểu thị điều gì, có thể thiếu không, có snapshot/version không? |
| Failure | Lỗi nghiệp vụ, lỗi validation và lỗi hạ tầng khác nhau thế nào? |
| State | Trạng thái nào được phép chuyển, ai sở hữu invariant? |
| Time | Khi Promise resolve, thao tác đã hoàn tất hay chỉ được tiếp nhận? |
| Side effects | Có ghi dữ liệu, gửi tiền, phát event hoặc thay đổi trạng thái không? |
| Ownership | Ai có quyền tạo, sửa và version hóa dữ liệu? |
| Compatibility | Khi contract đổi, consumer được migration theo cách nào? |

Không phải mọi interface nội bộ cần một tài liệu dài. Nhưng những điều **ảnh hưởng quyết định của consumer** phải được nói rõ và kiểm thử.

## 3. Xác định boundary từ các lý do thay đổi

Với ví dụ đặt hàng, ta có năm vùng trách nhiệm. Đây là một cách phân chia ban đầu; hệ thống thực tế có thể gộp hoặc tách thêm tùy owner, transaction và vòng đời.

| Phần | Trách nhiệm chính | Nên biết | Không nên phụ thuộc trực tiếp vào |
| --- | --- | --- | --- |
| Order domain | Bất biến và trạng thái đơn | Order lines, trạng thái, giá trị miền | SDK payment, HTML, ORM |
| Application/use case | Điều phối đặt đơn | Domain, các port cần thiết | Chi tiết endpoint/provider |
| Tax policy | Tính thuế theo dữ liệu đầu vào và phiên bản policy | Jurisdiction, taxable amounts, policy version | Order ORM, payment SDK |
| Payment integration | Chuyển hợp đồng ứng dụng sang provider | Payment port, SDK provider | HTML, entity persistence nội bộ |
| Receipt presentation | Trình bày snapshot hóa đơn | Receipt data, locale/theme | ORM entity, SDK payment |
| Persistence | Lưu và đọc aggregate/snapshot | Mapping và transaction storage | Template HTML, provider SDK |

### 3.1. Đừng chia boundary theo tên phòng ban một cách máy móc

Một đội có thể sở hữu nhiều module; một module có thể có nhiều người đóng góp. Boundary nên dựa vào **lý do thay đổi, invariant và hợp đồng**, sau đó mới cân nhắc cách tổ chức team.

Ví dụ, nếu thuế là quy tắc cốt lõi ảnh hưởng trực tiếp đến giá phải thu, nó có thể nằm trong domain/application policy. Nếu việc lấy thuế suất cần gọi một cơ quan ngoài, adapter hạ tầng có thể lấy dữ liệu nhưng không nên tự ý thay thế quyết định nghiệp vụ.

### 3.2. Hướng phụ thuộc quan trọng hơn số lượng interface

Một kiến trúc có thể đặt interface ở phía consumer để phần điều phối sở hữu hợp đồng cần thiết:

~~~mermaid
flowchart TD
    U["Order placement use case"] --> TP["TaxPolicy port"]
    U --> PP["PaymentPort"]
    U --> RP["OrderRepository port"]
    TP -. "implemented by" .-> TA["Tax adapter / policy implementation"]
    PP -. "implemented by" .-> PA["Payment provider adapter"]
    RP -. "implemented by" .-> DB["Persistence adapter"]
    U --> OD["Order domain"]
    OD --> SS["Confirmed order snapshot"]
    SS --> RR["Receipt renderer"]
~~~

Sơ đồ thể hiện hướng phụ thuộc ở mức khái niệm: application gọi các contract cần thiết; adapter biết chi tiết bên ngoài và chuyển đổi về contract. **Không phải mọi dự án cần đúng một port cho từng box**. Nếu một helper thuần chỉ được dùng nội bộ, lời gọi trực tiếp có thể rõ và ít ceremony hơn.

## 4. Trước refactoring: OrderService biết quá nhiều chi tiết

Ví dụ sau là mã rút gọn để thể hiện coupling. Nó không phải implementation thanh toán/thuế production:

~~~ts
// order-service-before.ts
type Order = {
  id: string;
  country: string;
  subtotalCents: number;
  currency: string;
  status: "draft" | "confirmed";
  customerEmail: string;
};

type TaxSdk = {
  calculate(input: {
    country_code: string;
    amount_minor: number;
  }): Promise<{ tax_minor: number; rate_code: string }>;
};

type PaymentSdk = {
  createCharge(input: {
    amount: number;
    currency: string;
  }): Promise<{ result: string; ref: string }>;
};

type OrderRepository = {
  save(order: Order): Promise<void>;
};

export class OrderService {
  constructor(
    private readonly taxSdk: TaxSdk,
    private readonly paymentSdk: PaymentSdk,
    private readonly orders: OrderRepository
  ) {}

  async place(order: Order): Promise<string> {
    if (order.status !== "draft") {
      throw new Error("Order is not a draft");
    }

    const tax = await this.taxSdk.calculate({
      country_code: order.country,
      amount_minor: order.subtotalCents,
    });
    const total = order.subtotalCents + tax.tax_minor;

    const payment = await this.paymentSdk.createCharge({
      amount: total,
      currency: order.currency,
    });
    if (payment.result !== "success") {
      throw new Error("Payment failed");
    }

    order.status = "confirmed";
    await this.orders.save(order);

    return (
      "<h1>Order " + order.id + "</h1>" +
      "<p>Total: " + total + "</p>" +
      "<p>Payment: " + payment.ref + "</p>" +
      "<p>Contact: " + order.customerEmail + "</p>"
    );
  }
}
~~~

Các vấn đề ở ví dụ:

- Order service biết tên field của **Tax SDK** và **Payment SDK**.
- `payment.result === "success"` tự suy đoán ý nghĩa trạng thái provider.
- Đơn vị tiền và cách cộng thuế chưa được mô hình hóa rõ.
- HTML được ghép ngay trong application workflow.
- `Order` là object mutable, được thay trạng thái trước khi persistence hoàn tất.
- Nếu provider xử lý thành công nhưng `orders.save` lỗi, giao dịch bên ngoài có thể đã được capture trong khi order chưa được lưu.
- Consumer/test phải mock chi tiết của cả hai SDK và repository.

Tách thành ba class nhưng vẫn truyền `Order` và `PaymentSdkResponse` qua mọi tầng sẽ chưa xử lý các vấn đề cốt lõi. Cần định nghĩa **hợp đồng giữa các phần**.

## 5. Thiết kế kiểu dữ liệu có ngữ nghĩa trước khi viết port

Hãy bắt đầu bằng các value object nhỏ, có đơn vị rõ ràng. Trong ví dụ, dùng một loại tiền `VND` và số tiền nguyên; không thực hiện quy đổi ngoại tệ.

~~~ts
// order-contracts.ts
export type Money = Readonly<{
  amountMinor: number;
  currency: "VND";
}>;

export type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPrice: Money;
}>;

export type OrderDraft = Readonly<{
  orderId: string;
  countryCode: string;
  lines: readonly OrderLine[];
  customerEmail: string;
}>;

export type TaxInput = Readonly<{
  countryCode: string;
  taxableSubtotal: Money;
}>;

export type TaxQuote = Readonly<{
  amount: Money;
  jurisdictionCode: string;
  policyVersion: string;
  calculatedAt: string;
}>;

export type PaymentRequest = Readonly<{
  orderId: string;
  amount: Money;
  idempotencyKey: string;
}>;

export type PaymentOutcome =
  | Readonly<{
      kind: "authorized";
      authorizationId: string;
    }>
  | Readonly<{
      kind: "declined";
      reasonCode: string;
    }>
  | Readonly<{
      kind: "pending";
      operationId: string;
    }>;

export type ReceiptSnapshot = Readonly<{
  orderId: string;
  lines: readonly Readonly<{
    description: string;
    quantity: number;
    lineTotal: Money;
  }>[];
  subtotal: Money;
  tax: Money;
  total: Money;
  paymentReference: string;
  confirmedAt: string;
}>;
~~~

Những kiểu này cố ý **không dùng tên field theo SDK** như `amount_minor`, `country_code` hoặc `ref`. Chúng mô tả ngôn ngữ của ứng dụng.

### 5.1. Vì sao không truyền nguyên OrderEntity qua mọi interface?

Nếu tax adapter nhận toàn bộ `OrderEntity`, nó có thể truy cập trạng thái, customer, payment reference và các field không cần thiết. Điều đó:

- Tăng phụ thuộc vào schema nội bộ;
- Làm test tax phải dựng aggregate lớn;
- Có nguy cơ adapter sửa nhầm state hoặc giữ alias mutable;
- Khi Order thêm field hoặc đổi ORM, adapter cũng có thể phải sửa;
- Khó kiểm soát dữ liệu cá nhân đi ra hệ thống ngoài.

Một `TaxInput` chỉ chứa country và taxable subtotal nói rõ **tax policy cần gì**. Một `ReceiptSnapshot` chứa dữ liệu đã chốt nói rõ renderer được phép trình bày gì.

### 5.2. Money phải mang đơn vị

Một `number` có thể là VND, cent, USD hoặc basis points. Nếu cùng một hệ thống có nhiều currency, không nên chỉ khai báo `amount: number` và kỳ vọng caller nhớ đơn vị.

Trong ví dụ đơn giản, `Money.currency` là literal `"VND"`. Hệ thống đa tiền tệ cần type/currency code phù hợp, validation và quy tắc cộng hai khoản cùng currency. Không cộng hai `Money` khác currency chỉ vì cùng là số nguyên.

### 5.3. Snapshot khác entity mutable

`ReceiptSnapshot` là dữ liệu được chụp tại thời điểm xác nhận. Nó không phải `OrderEntity` chứa mọi method và quan hệ ORM. Renderer chỉ cần dữ kiện để tạo hóa đơn; nó không cần quyền cập nhật trạng thái đơn.

TypeScript `Readonly` giúp ngăn sửa qua một số đường truy cập ở compile time, nhưng không tự deep-freeze object runtime. Nếu cần bảo vệ snapshot khỏi mutation, hãy tạo bản sao phù hợp, không chia sẻ alias mutable và kiểm soát serialization/persistence.

## 6. Thiết kế contract theo trách nhiệm

Với các kiểu dữ liệu ở trên, ta định nghĩa các port. Một port chỉ nên chứa các thao tác **cùng một khả năng và cùng một lý do thay đổi**.

### 6.1. TaxPolicy

~~~ts
// tax-policy.ts
import {
  type TaxInput,
  type TaxQuote,
} from "./order-contracts";

export interface TaxPolicy {
  quote(input: TaxInput): Promise<TaxQuote>;
}
~~~

Contract này nói rõ:

- Input đã được chuẩn hóa theo ngôn ngữ ứng dụng;
- Output có số tiền, jurisdiction, policy version và thời điểm tính;
- Consumer không phải biết SDK thuế trả field nào;
- Implementation có thể là policy thuần, service nội bộ hoặc adapter tới nguồn dữ liệu ngoài.

Nếu việc tính thuế hoàn toàn thuần và nhanh, `quote` có thể đồng bộ; nếu cần gọi dịch vụ ngoài, Promise phù hợp. **Đừng chọn async chỉ vì các service khác đang async**; hãy phản ánh bản chất I/O và hợp đồng thời gian.

### 6.2. PaymentPort

~~~ts
// payment-port.ts
import {
  type PaymentOutcome,
  type PaymentRequest,
} from "./order-contracts";

export interface PaymentPort {
  authorize(request: PaymentRequest): Promise<PaymentOutcome>;
}
~~~

Contract này không trả `boolean`. Nó phân biệt:

- `authorized`: provider xác nhận quyền thu tiền theo ngữ nghĩa authorize;
- `declined`: provider từ chối theo một mã lý do được mapping;
- `pending`: chưa có kết quả cuối, có operation ID để tra cứu.

**Authorize không đồng nghĩa capture/settlement.** Nếu use case cần capture, refund hoặc void, hãy định nghĩa thao tác và trạng thái tương ứng với hợp đồng payment thật. Không gộp tất cả vào một `charge()` trả `success`.

### 6.3. OrderRepository

~~~ts
// order-repository.ts
import {
  type OrderDraft,
  type ReceiptSnapshot,
} from "./order-contracts";

export interface OrderRepository {
  loadDraft(orderId: string): Promise<OrderDraft | undefined>;
  saveConfirmation(snapshot: ReceiptSnapshot): Promise<void>;
}
~~~

Đây là port tối giản để minh họa. Trong hệ thống thực, repository thường lưu aggregate/domain model và snapshot theo transaction/version; không nhất thiết chỉ lưu `ReceiptSnapshot`. Điều quan trọng là **application không phụ thuộc ORM entity hoặc query builder**.

### 6.4. ReceiptRenderer

~~~ts
// receipt-renderer.ts
import {
  type ReceiptSnapshot,
} from "./order-contracts";

export type RenderedReceipt = Readonly<{
  content: string;
  contentType: "text/html";
}>;

export interface ReceiptRenderer {
  render(snapshot: ReceiptSnapshot): RenderedReceipt;
}
~~~

Nếu chỉ có một renderer và không có nhu cầu thay thế/test boundary riêng, có thể dùng một function thuần thay vì tạo interface. Port trở nên hữu ích khi nhiều format/implementation được thay thế hoặc application cần kiểm soát hợp đồng. **Không phải mỗi class đều cần interface riêng**.

## 7. Hợp đồng có hướng phụ thuộc rõ

Các contract được định nghĩa bằng kiểu của ứng dụng, còn adapter dịch sang SDK. Ví dụ:

~~~mermaid
flowchart TD
    APP["OrderPlacementService"] --> TP["TaxPolicy"]
    APP --> PAY["PaymentPort"]
    APP --> REPO["OrderRepository"]
    APP --> DOMAIN["Order domain rules"]
    TAX["External tax SDK adapter"] -. "implements/maps" .-> TP
    PSP["Payment provider adapter"] -. "implements/maps" .-> PAY
    DB["Database repository adapter"] -. "implements" .-> REPO
    APP --> SNAP["ReceiptSnapshot"]
    SNAP --> RENDER["ReceiptRenderer / presentation"]
~~~

Một nguyên tắc hữu ích: **chi tiết hạ tầng phụ thuộc vào hợp đồng của ứng dụng**, thay vì domain/application import kiểu SDK. Điều này giúp thay provider hoặc database mà không buộc mọi consumer hiểu schema ngoài.

### 7.1. Ai sở hữu interface?

Interface nên ở phía **consumer cần khả năng**, nếu điều đó giúp consumer định nghĩa đúng nhu cầu. Ví dụ:

- Application sở hữu `PaymentPort` vì use case cần authorize một khoản tiền với idempotency key.
- Tax domain/application sở hữu `TaxPolicy` vì use case cần một tax quote có jurisdiction/version.
- Presentation có thể sở hữu contract `ReceiptSnapshot`/renderer nếu nó là boundary nội bộ của presentation.

Không phải quy tắc cứng. Với API công khai giữa hai package độc lập, contract có thể được sở hữu bởi package chung hoặc schema registry có version. Điều cần tránh là **để provider SDK quyết định ngôn ngữ và kiểu dữ liệu của toàn ứng dụng**.

### 7.2. Tránh interface phụ thuộc ngược vào implementation

~~~ts
// Không nên: contract của application để lộ SDK.
import { ProviderChargeResponse } from "payment-sdk";

interface BadPaymentPort {
  authorize(input: ProviderChargeResponse): Promise<ProviderChargeResponse>;
}
~~~

Nếu consumer phải import `payment-sdk`, thay adapter nhưng không thay provider vẫn có thể buộc consumer cập nhật. Định nghĩa input/output riêng của ứng dụng và mapping ở adapter.

### 7.3. Đừng tạo một "CommonService" quá rộng

~~~ts
// Anti-pattern: một interface cho mọi thứ.
interface CommonOrderService {
  calculateTax(order: unknown): Promise<unknown>;
  charge(order: unknown): Promise<unknown>;
  render(order: unknown): string;
  save(order: unknown): Promise<void>;
  sendEmail(order: unknown): Promise<void>;
}
~~~

Interface này không giảm divergent change: thay thuế, payment, HTML, persistence hay email đều có thể khiến cùng một contract đổi. Nó còn buộc consumer phụ thuộc vào những khả năng không cần.

Hãy tách **theo nhóm hành vi có cohesion và lý do thay đổi**, không theo ý tưởng gom mọi method dùng chung từ một entity.

## 8. Điều phối workflow sau khi có contract

Application service là nơi điều phối các bước đặt đơn. Nó biết **thứ tự nghiệp vụ**, nhưng không biết endpoint hay kiểu SDK.

### 8.1. Kết quả use case có trạng thái rõ

~~~ts
// order-placement.ts
import {
  type OrderRepository,
} from "./order-repository";
import {
  type TaxPolicy,
} from "./tax-policy";
import {
  type PaymentPort,
} from "./payment-port";
import {
  type ReceiptSnapshot,
  type Money,
} from "./order-contracts";

export type PlaceOrderResult =
  | Readonly<{
      kind: "confirmed";
      snapshot: ReceiptSnapshot;
    }>
  | Readonly<{
      kind: "payment_declined";
      reasonCode: string;
    }>
  | Readonly<{
      kind: "payment_pending";
      operationId: string;
    }>
  | Readonly<{ kind: "order_not_found" }>;

function addMoney(left: Money, right: Money): Money {
  if (left.currency !== right.currency) {
    throw new Error("Currency mismatch");
  }
  const amountMinor = left.amountMinor + right.amountMinor;
  if (!Number.isSafeInteger(amountMinor) || amountMinor < 0) {
    throw new Error("Invalid money total");
  }
  return { amountMinor, currency: left.currency };
}

export class OrderPlacementService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly taxPolicy: TaxPolicy,
    private readonly payments: PaymentPort
  ) {}

  async place(
    orderId: string,
    idempotencyKey: string,
    confirmedAt: string
  ): Promise<PlaceOrderResult> {
    const draft = await this.orders.loadDraft(orderId);
    if (!draft) return { kind: "order_not_found" };

    const subtotal = draft.lines.reduce(
      (sum, line) => addMoney(sum, {
        amountMinor:
          line.unitPrice.amountMinor * line.quantity,
        currency: line.unitPrice.currency,
      }),
      { amountMinor: 0, currency: "VND" } as Money
    );

    const tax = await this.taxPolicy.quote({
      countryCode: draft.countryCode,
      taxableSubtotal: subtotal,
    });
    const total = addMoney(subtotal, tax.amount);

    const payment = await this.payments.authorize({
      orderId,
      amount: total,
      idempotencyKey,
    });

    if (payment.kind === "declined") {
      return {
        kind: "payment_declined",
        reasonCode: payment.reasonCode,
      };
    }
    if (payment.kind === "pending") {
      return {
        kind: "payment_pending",
        operationId: payment.operationId,
      };
    }

    const snapshot: ReceiptSnapshot = {
      orderId,
      lines: draft.lines.map((line) => ({
        description: line.sku,
        quantity: line.quantity,
        lineTotal: {
          amountMinor:
            line.unitPrice.amountMinor * line.quantity,
          currency: line.unitPrice.currency,
        },
      })),
      subtotal,
      tax: tax.amount,
      total,
      paymentReference: payment.authorizationId,
      confirmedAt,
    };

    await this.orders.saveConfirmation(snapshot);
    return { kind: "confirmed", snapshot };
  }
}
~~~

Đoạn mã minh họa cách application gọi các port và xử lý **declined/pending/authorized**. Nó giả định các dòng hàng cùng currency VND, `quantity` hợp lệ và phép nhân nằm trong giới hạn an toàn; production cần validate các giả định đó từ domain model, không tin dữ liệu ngoài.

### 8.2. Điều gì thuộc application, điều gì thuộc domain?

Trong snippet, `OrderPlacementService` điều phối load → tax → authorize → save. Một số invariant có thể nên được đặt trong `Order` aggregate, chẳng hạn:

- Đơn phải ở trạng thái draft mới được xác nhận;
- Không thể xác nhận đơn không có dòng hàng;
- Tổng tiền và các thành phần phải nhất quán;
- Chỉ có thể chuyển trạng thái theo state machine hợp lệ.

Không nên để application service tự sửa field của entity tùy tiện. Có thể gọi `order.confirm(...)` để domain object kiểm soát invariant, sau đó repository lưu aggregate.

### 8.3. Lưu ý quan trọng về transaction giữa database và payment provider

Ví dụ trên **không tạo transaction phân tán**. Nếu payment provider authorize thành công rồi `saveConfirmation` thất bại, cần xử lý trạng thái "đã authorize nhưng chưa lưu xác nhận". Hệ thống thật thường cần một hoặc nhiều cơ chế:

- Idempotency key ổn định cho cùng một yêu cầu;
- Payment state có thể truy vấn lại;
- Outbox/inbox hoặc workflow bền vững;
- Saga/compensation, ví dụ void authorization nếu không thể hoàn tất;
- Reconciliation job xử lý trạng thái không xác định sau timeout.

Không được giả định một database transaction bao trùm được network call tới provider. **Boundary của PaymentPort phải nói rõ authorize khác capture**, và application phải có workflow xử lý failure phù hợp.

## 9. Thiết kế lỗi và trạng thái ở từng boundary

Một interface tốt không ném mọi lỗi thành `Error("failed")` rồi để caller tự phân tích chuỗi. Cần phân biệt:

| Phần | Lỗi/trạng thái có thể xuất hiện | Cách biểu diễn phù hợp |
| --- | --- | --- |
| OrderRepository | Không tìm thấy, conflict version, storage unavailable | Kết quả nghiệp vụ cho not-found; lỗi persistence có phân loại |
| TaxPolicy | Không có jurisdiction, dữ liệu đầu vào không hợp lệ, nguồn thuế unavailable | Tax quote có version; lỗi có ngữ nghĩa và retry policy |
| PaymentPort | Declined, pending, timeout/unknown, provider unavailable | Discriminated union cho trạng thái nghiệp vụ; lỗi tích hợp riêng |
| ReceiptRenderer | Template/config lỗi, dữ liệu không render được | Lỗi presentation có ngữ cảnh; không thay đổi payment/order state |

### 9.1. Không nhầm decline với timeout

Nếu provider trả `declined`, ứng dụng biết thanh toán bị từ chối theo kết quả provider. Nếu request timeout, ứng dụng **chưa chắc biết** provider đã xử lý hay chưa. Retry một cách mù quáng có thể tạo charge trùng.

Một contract có thể bổ sung trạng thái `unknown` hoặc để adapter ném một lỗi có operation key để workflow tra cứu. Quyết định phụ thuộc API provider; điều quan trọng là **không biến timeout thành decline hoặc success** nếu không có bằng chứng.

### 9.2. Không để chi tiết provider rò qua boundary

~~~ts
// Không nên: application phải hiểu mã lỗi riêng của SDK.
if (error.code === "PAYMENT_GATEWAY_91") {
  // ...
}
~~~

Adapter nên map mã provider sang lỗi/ý nghĩa của ứng dụng nếu mapping đó được xác nhận. Nhưng đừng xóa thông tin cần điều tra: có thể giữ mã gốc trong metadata/log bảo mật ở integration layer, đồng thời cung cấp một `reasonCode` ổn định cho consumer.

### 9.3. Tránh `null`/boolean mơ hồ

~~~ts
// Mơ hồ:
type PaymentResult = {
  success: boolean;
  reference?: string;
  error?: string;
};
~~~

Khi `success === false`, không rõ là declined, pending, timeout hay provider lỗi. Một discriminated union bắt caller xử lý các trạng thái có ý nghĩa:

~~~ts
type PaymentResult =
  | { kind: "authorized"; authorizationId: string }
  | { kind: "declined"; reasonCode: string }
  | { kind: "pending"; operationId: string };
~~~

Union không thay thế error taxonomy cho lỗi kỹ thuật, nhưng giúp **trạng thái nghiệp vụ không bị dồn vào boolean**.

## 10. Transaction, thời điểm và quyền sở hữu dữ liệu

Các module có thể có cùng dữ liệu nhưng **không cùng quyền sở hữu**.

### 10.1. Order sở hữu trạng thái đơn

Không để payment adapter tự gán `order.status = "confirmed"`. Payment adapter sở hữu giao tiếp provider; domain/order sở hữu state transition của đơn.

### 10.2. TaxPolicy sở hữu cách tính thuế, không sở hữu toàn bộ đơn

Tax policy nhận `TaxInput` tối thiểu và trả `TaxQuote`. Nó không cần sửa customer email, payment status hay receipt HTML. Nếu thuế cần dữ liệu bổ sung, hãy đưa đúng field và nguồn tin cậy vào input; tránh truyền nguyên aggregate.

### 10.3. Payment adapter sở hữu mapping provider

Payment adapter chuyển amount, currency, idempotency key và kết quả SDK sang contract ứng dụng. Nó không nên tự quyết định trạng thái đơn hay format email.

### 10.4. Receipt renderer sở hữu trình bày

Renderer nhận `ReceiptSnapshot` đã chốt. Nó không tự truy vấn database, tính lại thuế theo policy hiện hành hoặc gọi payment provider. Nếu cần tên người mua, địa chỉ, locale hoặc thông tin pháp lý, đưa **snapshot các dữ liệu được phép trình bày** qua hợp đồng.

### 10.5. Persistence sở hữu mapping và transaction storage

Repository adapter biết ORM/schema. Nó không nên trả `PrismaOrderRecord` hoặc query builder ra application nếu muốn giữ boundary độc lập.

### 10.6. Quy tắc về thời điểm

| Dữ liệu | Thời điểm cần dùng | Hành vi khi policy đổi |
| --- | --- | --- |
| Tax quote trước khi chốt | Policy có hiệu lực tại thời điểm quote/confirm theo quy định | Quote mới có thể khác; lưu version |
| Payment authorization | Thời điểm provider xác nhận | Tra cứu/đối soát theo operation ID |
| Confirmed order total | Thời điểm giao dịch được chốt | Giữ snapshot đã chốt |
| Receipt history | Thời điểm render lại hóa đơn cũ | Dùng dữ liệu lịch sử, không tự tính lại bằng policy hiện tại |
| Preview UI | Trạng thái giỏ hàng và policy hiện tại | Có thể refresh và hiển thị quote mới |

Giao diện cần biểu đạt **snapshot hay dữ liệu live**. Một trường `taxAmount` không đủ nếu caller không biết đó là số thuế đã chốt hay số thuế vừa tính lại.

## 11. Thiết kế DTO và event: không dùng một object cho mọi ranh giới

Một cách tách module kém là dùng một `OrderDTO` có 80 field làm ngôn ngữ chung. Mọi phần import nó, dù chỉ cần vài field. Khi một module thêm thuộc tính, các module khác có thể phải rebuild hoặc cập nhật theo.

### 11.1. DTO theo nhu cầu của consumer

| Boundary | Dữ liệu phù hợp |
| --- | --- |
| Application → TaxPolicy | `TaxInput`: jurisdiction, taxable subtotal, currency, dữ kiện chịu thuế |
| Application → PaymentPort | `PaymentRequest`: order ID, amount, idempotency key |
| Application → ReceiptRenderer | `ReceiptSnapshot`: dòng hóa đơn và tổng đã chốt |
| Persistence → Application | Domain aggregate hoặc projection theo use case |
| Application → API client | `OrderConfirmationDto` đã version hóa, không phải ORM entity |

Không cần tạo DTO mới cho mọi function. Một type dùng chung hợp lý nếu **ngữ nghĩa, owner và vòng đời** thực sự giống nhau.

### 11.2. Event khác command và query

- **Command** yêu cầu thực hiện hành động, ví dụ `PlaceOrder`.
- **Query** yêu cầu dữ liệu, ví dụ `GetOrderSummary`.
- **Event** thông báo điều đã xảy ra, ví dụ `OrderConfirmed`.

Event `OrderConfirmed` nên diễn tả **sự kiện đã hoàn tất** theo hợp đồng; không phát event đó ngay khi mới authorize hoặc mới nhận yêu cầu pending. Event schema cần version và semantics rõ, vì consumer có thể xử lý sau vài phút hoặc nhiều ngày.

### 11.3. Khi nào dùng event để giảm coupling?

Nếu receipt/email không cần nằm trong cùng synchronous request, application có thể phát `OrderConfirmed` qua outbox sau khi trạng thái được lưu bền vững; một handler riêng tạo receipt/email. Điều này giảm coupling thời gian giữa workflow và notification.

Nhưng event không miễn phí:

- Cần đảm bảo outbox/inbox hoặc cơ chế phát event đáng tin cậy;
- Consumer phải idempotent;
- Cần xử lý retry, poison message, ordering và schema version;
- Dữ liệu event cần đủ cho consumer hoặc có hợp đồng truy vấn bổ sung;
- Observability phải truy vết được correlation ID.

Đừng biến mọi lời gọi function nội bộ thành event chỉ để "giảm phụ thuộc". Với thao tác đồng bộ, thuần và đơn giản, một lời gọi trực tiếp có thể dễ hiểu hơn.

## 12. Độ ổn định và version của interface

Một interface được nhiều module sử dụng là một **hợp đồng có vòng đời**. Nếu thay đổi nó liên tục theo từng adapter, việc tách module chưa đạt mục tiêu.

### 12.1. Thay đổi tương thích và không tương thích

| Thay đổi | Có thể tương thích? | Điều cần xem |
| --- | --- | --- |
| Thêm field optional có default rõ | Thường có thể | JSON decoder, consumer strict và schema |
| Đổi đơn vị `amountMinor` từ VND sang cent | Không tương thích về ngữ nghĩa | Dùng currency/unit rõ và migration |
| Đổi `authorized` thành `captured` | Không tương thích | Trạng thái giao dịch khác nhau |
| Đổi Promise resolve từ "đã hoàn tất" sang "đã tiếp nhận" | Không tương thích | Thời điểm và workflow |
| Thêm một biến thể vào union | Có thể làm compile lỗi ở exhaustive switch | Chuyển consumer xử lý biến thể mới |
| Đổi tên field public | Thường không tương thích | Versioning/alias/deprecation |
| Bỏ một error code | Có thể phá consumer | Contract tests và lộ trình deprecation |

Không nên xem "thêm field" luôn là thay đổi an toàn. Một consumer có thể strict-parse JSON, hoặc một union exhaustive sẽ cần cập nhật khi có biến thể mới.

### 12.2. Versioning phải gắn với ngữ nghĩa

Với public HTTP API hoặc event schema, có thể dùng version trong URL/header/schema registry. Với module nội bộ, có thể dùng package version và deprecation. Dù cách nào, cần ghi rõ:

- Hợp đồng cũ được hỗ trợ đến khi nào;
- Consumer nào đang dùng;
- Cách migrate dữ liệu và test;
- Cách xử lý event/message cũ đến muộn;
- Cách rollback nếu implementation mới sai.

### 12.3. Tránh version chỉ vì thay đổi nội bộ

Đổi tên private method hoặc chuyển file không nhất thiết cần version contract. Versioning dành cho **ranh giới consumer có thể quan sát**, không phải mọi commit.

## 13. Interface granularity: đủ nhỏ để rõ, đủ lớn để có ý nghĩa

### 13.1. Interface quá rộng

~~~ts
interface OrderSubsystem {
  load(id: string): Promise<unknown>;
  calculateTax(order: unknown): Promise<unknown>;
  authorizePayment(order: unknown): Promise<unknown>;
  renderReceipt(order: unknown): string;
  save(order: unknown): Promise<void>;
}
~~~

Mọi consumer phụ thuộc vào một interface lớn và dễ bị thay đổi vì nhiều lý do. Nó tái tạo Divergent Change ở cấp contract.

### 13.2. Interface quá nhỏ và chatty

~~~ts
interface TaxProvider {
  getRate(country: string): Promise<number>;
  getSurcharge(country: string): Promise<number>;
  getExemption(country: string): Promise<boolean>;
  getRoundingMode(country: string): Promise<string>;
}
~~~

Nếu mỗi lần tính thuế phải gọi bốn method rời rạc, caller phải tự phối hợp và có thể nhận dữ liệu ở **những thời điểm/version khác nhau**. Một thao tác có ý nghĩa `quote(TaxInput): TaxQuote` có thể giữ snapshot nhất quán hơn.

### 13.3. Interface đúng kích thước theo use case

Một interface hợp lý:

~~~ts
interface TaxPolicy {
  quote(input: TaxInput): Promise<TaxQuote>;
}
~~~

Nó gom một thao tác có ý nghĩa, có input/output cụ thể và một lý do thay đổi tương đối rõ. Nếu consumer có nhu cầu độc lập để **kiểm tra khả năng áp dụng** mà không cần tính thuế, có thể thêm capability riêng sau khi có use case thật.

### 13.4. Đừng tạo interface cho từng class theo thói quen

Một function thuần `formatMoney()` nội bộ không nhất thiết cần `IMoneyFormatter`, `MoneyFormatterInterface` và một DI registration. Nếu không có biến thể, boundary thay đổi hay nhu cầu test thay thế, abstraction có thể tăng chi phí điều hướng mà không giảm coupling.

**Interface là công cụ thiết kế hợp đồng, không phải mục tiêu đếm được.**

## 14. Kiểm thử hợp đồng giữa các phần

Khi chia hệ thống, test cần bảo vệ **hành vi ở boundary**, không chỉ test từng class riêng lẻ.

Các đoạn kiểm thử dưới đây dùng **Vitest** để minh họa cách viết contract/unit tests; chúng là ví dụ trong bài học, chưa được thực thi trên codebase này. Khi áp dụng, hãy dùng đúng phiên bản thư viện, implementation và fixtures thực tế.

### 14.1. TaxPolicy contract test

Giả sử một implementation tax policy có các trường hợp:

- VND;
- Jurisdiction hợp lệ;
- Tổng chịu thuế không âm;
- Tax quote trả cùng currency, policy version và thời điểm tính;
- Số thuế là số nguyên không âm theo đặc tả của ví dụ.

~~~ts
// tax-policy.contract.test.ts
import { describe, expect, it } from "vitest";
import {
  type TaxInput,
} from "./order-contracts";
import {
  type TaxPolicy,
} from "./tax-policy";

type TaxPolicyFactory = Readonly<{
  name: string;
  create: () => TaxPolicy;
}>;

const implementations: readonly TaxPolicyFactory[] = [
  // Thêm implementation thật sau khi xác nhận cùng contract.
];

const sample: TaxInput = {
  countryCode: "VN",
  taxableSubtotal: {
    amountMinor: 1_000_000,
    currency: "VND",
  },
};

for (const item of implementations) {
  describe("TaxPolicy contract: " + item.name, () => {
    it("trả quote có đơn vị và version rõ", async () => {
      const quote = await item.create().quote(sample);
      expect(quote.amount.currency).toBe("VND");
      expect(Number.isSafeInteger(quote.amount.amountMinor))
        .toBe(true);
      expect(quote.amount.amountMinor).toBeGreaterThanOrEqual(0);
      expect(quote.jurisdictionCode).toBeTruthy();
      expect(quote.policyVersion).toBeTruthy();
      expect(Number.isFinite(Date.parse(quote.calculatedAt)))
        .toBe(true);
    });
  });
}
~~~

Danh sách rỗng ở snippet là **điểm mở rộng cho implementation thật**, không phải test đã xác nhận tax provider nào. Contract test cần chạy trên từng implementation được đăng ký. Ngoài các invariant chung, cần test công thức thuế theo đặc tả pháp lý/phiên bản tương ứng.

### 14.2. PaymentPort consumer test

~~~ts
// order-placement.test.ts
import { describe, expect, it, vi } from "vitest";
import {
  type OrderRepository,
} from "./order-repository";
import {
  type TaxPolicy,
} from "./tax-policy";
import {
  type PaymentPort,
} from "./payment-port";
import {
  OrderPlacementService,
} from "./order-placement";

const draft = {
  orderId: "o-1",
  countryCode: "VN",
  customerEmail: "buyer@example.test",
  lines: [{
    sku: "BOOK",
    quantity: 1,
    unitPrice: {
      amountMinor: 100_000,
      currency: "VND" as const,
    },
  }],
};

function makeTaxPolicy(): TaxPolicy {
  return {
    async quote(input) {
      expect(input.taxableSubtotal.amountMinor).toBe(100_000);
      return {
        amount: {
          amountMinor: 10_000,
          currency: "VND",
        },
        jurisdictionCode: "VN",
        policyVersion: "tax-v1",
        calculatedAt: "2030-01-01T00:00:00.000Z",
      };
    },
  };
}

describe("OrderPlacementService contracts", () => {
  it("gửi tổng tiền và idempotency key qua PaymentPort", async () => {
    const saveConfirmation = vi.fn(async () => {});
    const repository: OrderRepository = {
      async loadDraft(id) {
        return id === "o-1" ? draft : undefined;
      },
      saveConfirmation,
    };
    const authorize = vi.fn(async () => ({
      kind: "authorized" as const,
      authorizationId: "auth-1",
    }));
    const payments: PaymentPort = { authorize };

    const service = new OrderPlacementService(
      repository,
      makeTaxPolicy(),
      payments
    );
    const result = await service.place(
      "o-1",
      "request-1",
      "2030-01-01T00:00:00.000Z"
    );

    expect(authorize).toHaveBeenCalledWith({
      orderId: "o-1",
      amount: { amountMinor: 110_000, currency: "VND" },
      idempotencyKey: "request-1",
    });
    expect(saveConfirmation).toHaveBeenCalledOnce();
    expect(result.kind).toBe("confirmed");
  });

  it("không lưu xác nhận khi payment bị decline", async () => {
    const saveConfirmation = vi.fn(async () => {});
    const repository: OrderRepository = {
      async loadDraft() { return draft; },
      saveConfirmation,
    };
    const payments: PaymentPort = {
      async authorize() {
        return {
          kind: "declined",
          reasonCode: "insufficient_funds",
        };
      },
    };

    const service = new OrderPlacementService(
      repository,
      makeTaxPolicy(),
      payments
    );
    const result = await service.place(
      "o-1",
      "request-2",
      "2030-01-01T00:00:00.000Z"
    );

    expect(result).toEqual({
      kind: "payment_declined",
      reasonCode: "insufficient_funds",
    });
    expect(saveConfirmation).not.toHaveBeenCalled();
  });

  it("giữ trạng thái pending thay vì coi là confirmed", async () => {
    const saveConfirmation = vi.fn(async () => {});
    const repository: OrderRepository = {
      async loadDraft() { return draft; },
      saveConfirmation,
    };
    const payments: PaymentPort = {
      async authorize() {
        return {
          kind: "pending",
          operationId: "op-9",
        };
      },
    };
    const service = new OrderPlacementService(
      repository,
      makeTaxPolicy(),
      payments
    );

    expect(await service.place(
      "o-1",
      "request-3",
      "2030-01-01T00:00:00.000Z"
    )).toEqual({
      kind: "payment_pending",
      operationId: "op-9",
    });
    expect(saveConfirmation).not.toHaveBeenCalled();
  });
});
~~~

Đây là **test minh họa** cho consumer và các port. Nó kiểm tra workflow không phụ thuộc SDK response và không coi pending/declined là confirmed. Nó **chưa kiểm tra transaction phân tán, race condition, authorization hoặc provider thật**; những phần đó cần integration/contract tests ở môi trường phù hợp.

### 14.3. Test adapter riêng

Payment adapter cần test mapping:

- Request của ứng dụng sang request SDK đúng currency/đơn vị;
- Idempotency key được chuyển đúng;
- Provider status được map đúng sang authorized/declined/pending;
- Timeout không bị map thành declined;
- Provider error code không rò vào application contract nếu không cần;
- Log/trace có correlation ID nhưng không lộ thông tin thẻ hoặc bí mật.

Tax adapter cần test:

- Jurisdiction mapping;
- Phiên bản chính sách;
- Đơn vị và cách làm tròn;
- Mã lỗi nguồn thuế;
- Response không hợp lệ hoặc thiếu trường;
- Cache/refresh và thời điểm hiệu lực.

Receipt renderer cần test:

- Escape HTML;
- Currency/locale và format số;
- Không tự tính lại thuế hoặc tổng từ policy hiện hành;
- Dữ liệu nhạy cảm chỉ được hiển thị theo contract;
- Snapshot lịch sử được render ổn định.

### 14.4. Integration tests kiểm tra wiring thật

Unit test fake có thể pass ngay cả khi DI container đăng ký nhầm adapter hoặc transaction interceptor không chạy. Cần integration tests cho:

- Application service nhận đúng implementation từ DI;
- Repository mapping với schema thật;
- Payment sandbox hoặc provider contract test;
- Outbox/event publication sau commit;
- Retry/idempotency và reconciliation;
- API authorization và tenant boundary.

Không chạy integration test trong bài học không có nghĩa có thể bỏ qua chúng khi triển khai.

## 15. Khi nào dùng interface, function, DTO hay event?

| Nhu cầu | Công cụ thường phù hợp | Vì sao |
| --- | --- | --- |
| Một phép tính thuần, một implementation | Function thuần | Ít ceremony, dễ test |
| Nhiều implementation thay thế theo contract | Interface/port | Consumer không phụ thuộc class cụ thể |
| Truyền dữ liệu qua boundary | DTO/value object | Kiểu dữ liệu và ý nghĩa rõ, không lộ entity nội bộ |
| Báo sự kiện đã xảy ra, xử lý không đồng bộ | Event | Giảm coupling thời gian giữa producer/consumer |
| Thực hiện yêu cầu có kết quả cần biết ngay | Command/use case đồng bộ hoặc Promise | Caller biết kết quả theo contract |
| Đọc dữ liệu theo nhu cầu cụ thể | Query/projection | Không trả toàn bộ aggregate |
| Chuyển đổi SDK hoặc schema ngoài | Adapter/mapper | Giữ chi tiết ngoài ở integration boundary |

### 15.1. Không tạo interface nếu không có nhu cầu thay thế hoặc boundary

Một hàm nội bộ:

~~~ts
function normalizePostalCode(value: string): string {
  return value.trim().toUpperCase();
}
~~~

không cần mặc định trở thành:

~~~ts
interface PostalCodeNormalizer {
  normalize(value: string): string;
}
~~~

Nếu chỉ có một implementation thuần và không có ranh giới cần thay thế, function đơn giản thường tốt hơn. Interface hữu ích khi có **nhiều adapter, consumer cần fake, contract public hoặc một boundary thay đổi độc lập**.

### 15.2. DTO không phải domain entity

DTO mô tả dữ liệu đi qua boundary. Domain entity bảo vệ trạng thái và invariant. Nếu một `OrderDto` có setter cho mọi field và được truyền qua tax/payment/presentation, nó có thể trở thành **God DTO**. Hãy tạo snapshot/input nhỏ theo nhu cầu consumer.

### 15.3. Event không thay thế mọi lời gọi

Nếu caller cần biết ngay payment đã authorize hay declined, một event fire-and-forget không đủ. Nếu email có thể được gửi sau khi order commit, event phù hợp hơn. Chọn theo **mức đồng bộ và bảo đảm** mà use case cần.

## 16. Những lỗi thiết kế interface sau khi tách module

### 16.1. Shared mutable entity

Mọi module nhận cùng một `OrderEntity` mutable và có thể sửa `status`, `tax`, `paymentReference`. Ai chịu trách nhiệm giữ invariant? Ai biết field nào được sửa trước/sau?

**Cách sửa:** dùng aggregate/domain method cho state transition; truyền input/output snapshot bất biến qua boundary; repository sở hữu persistence mapping.

### 16.2. Leaking infrastructure types

Application nhận `PrismaOrder`, `AxiosResponse`, `StripeCharge` hoặc một kiểu ORM/SDK. Khi đổi công nghệ, nhiều module phải sửa.

**Cách sửa:** map ở adapter sang contract ứng dụng. Giữ mã gốc trong integration metadata/log nếu cần điều tra.

### 16.3. Interface quá rộng

`OrderSubsystem` chứa load, tax, payment, render, email và persistence. Một thay đổi bất kỳ có thể làm nhiều consumer compile lại.

**Cách sửa:** chia theo use case và capability; consumer chỉ phụ thuộc những thao tác nó cần.

### 16.4. Interface quá chatty

Caller gọi `getTaxRate`, `getExemption`, `getSurcharge`, `getVersion` riêng lẻ. Các kết quả có thể không cùng snapshot.

**Cách sửa:** tạo một thao tác có ý nghĩa `quote(TaxInput)` trả `TaxQuote` đầy đủ.

### 16.5. Error bị làm phẳng

Mọi lỗi trở thành `false`, `null` hoặc `Error("failed")`. Caller không phân biệt decline, pending, validation, timeout và unavailable.

**Cách sửa:** union cho trạng thái nghiệp vụ và taxonomy lỗi có ngữ nghĩa; giữ thông tin kỹ thuật ở adapter.

### 16.6. Contract thay đổi theo implementation

Mỗi lần provider thêm field, application contract lại thêm field SDK-specific. Consumer dần biết quá nhiều chi tiết provider.

**Cách sửa:** chỉ thêm dữ liệu có ý nghĩa với consumer; metadata provider-specific nằm trong integration boundary hoặc extension được quản lý rõ.

### 16.7. Một interface cho nhiều lý do thay đổi

`TaxPaymentReceiptPort` có method tax, authorize và render. Nó lại có nhiều lý do thay đổi như class ban đầu.

**Cách sửa:** tách theo cohesion và owner. Không gom method chỉ vì cùng được gọi trong workflow.

### 16.8. Abstraction quá sớm

Nhóm tạo mười port cho mười class nội bộ dù chưa có consumer độc lập hay nhu cầu thay implementation.

**Cách sửa:** bắt đầu từ boundary đã xác nhận; dùng function/class trực tiếp ở bên trong. Trừu tượng hóa khi có lý do thay đổi hoặc hợp đồng cần bảo vệ.

### 16.9. Compatibility adapter không có lộ trình

Wrapper cũ giữ API legacy nhưng không ai biết khi nào bỏ; mọi thay đổi phải cập nhật cả adapter cũ và contract mới.

**Cách sửa:** đánh dấu deprecated, theo dõi usage, có owner và điều kiện loại bỏ. Nếu adapter vẫn có consumer ngoài, đó có thể là public boundary cần giữ.

### 16.10. Dồn transaction sai tầng

Tax adapter hoặc receipt renderer tự mở transaction cập nhật order, hoặc payment adapter tự sửa database. Trách nhiệm và failure boundary bị nhập nhằng.

**Cách sửa:** application/domain điều phối state transition; repository quản lý transaction storage theo contract; payment adapter chỉ giao tiếp provider. Dùng saga/outbox khi cần phối hợp hệ thống ngoài.

## 17. Quy trình thiết kế giao diện sau khi phân chia

~~~mermaid
flowchart TD
    A["Một class có nhiều lý do thay đổi"] --> B["Ghi trigger và owner của từng lý do"]
    B --> C["Tách trách nhiệm có cohesion"]
    C --> D["Xác định consumer và dữ liệu tối thiểu"]
    D --> E["Viết contract: input, output, lỗi, state, time"]
    E --> F["Đặt hướng phụ thuộc và adapter"]
    F --> G["Kiểm tra transaction, security, version"]
    G --> H["Viết contract/unit/integration tests"]
    H --> I{"Consumer có còn biết implementation?"}
    I -- "Có" --> J["Thu hẹp DTO, mapping hoặc đổi ownership"]
    I -- "Không" --> K["Đánh giá co-change và compatibility"]
    J --> H
    K --> L["Migration từng consumer và quan sát"]
~~~

### Bước 1 — Ghi các lý do thay đổi riêng biệt

Ví dụ: quy định thuế, payment provider, mẫu hóa đơn. Mỗi lý do phải có trigger cụ thể, không dùng câu chung "service quá lớn".

### Bước 2 — Xác định owner và invariant

Ai được quyết định số thuế? Ai được chuyển trạng thái order? Ai được authorize tiền? Ai được tạo HTML? Đừng chuyển hành vi chỉ vì method đang nằm cạnh dữ liệu.

### Bước 3 — Xác định consumer và nhu cầu tối thiểu

Tax policy cần subtotal chịu thuế và jurisdiction. Payment port cần số tiền, currency, order ID và idempotency key. Renderer cần snapshot đã chốt. Không truyền nguyên entity nếu consumer chỉ cần một phần.

### Bước 4 — Viết contract trước implementation

Định nghĩa input/output, unit, status, error, time semantics, side effect và version. Nếu chưa trả lời được "Promise resolve nghĩa là gì?", contract chưa đủ rõ cho I/O.

### Bước 5 — Chọn hướng phụ thuộc

Application phụ thuộc port; adapter phụ thuộc SDK. Domain không import HTML/ORM/provider. Đặt interface ở nơi consumer sở hữu nhu cầu, hoặc dùng schema chung có version khi boundary độc lập.

### Bước 6 — Giữ transaction và bảo mật

Kiểm tra authorization, tenant, idempotency, transaction, outbox, retry và dữ liệu cá nhân. Tách class không được làm mất boundary bảo vệ vốn có.

### Bước 7 — Test contract

Viết test cho các invariant chung của mọi implementation, test adapter mapping, test consumer workflow và integration test wiring thật. Không chỉ mock mọi thứ rồi xác nhận lời gọi đã xảy ra.

### Bước 8 — Chuyển từng consumer

Giữ API cũ nếu cần, thêm adapter tương thích có kế hoạch. Theo dõi consumer và version trước khi bỏ code legacy.

### Bước 9 — Đánh giá sau thay đổi

Một thay đổi thuế có còn chạm payment adapter không? Đổi SDK có buộc receipt renderer sửa không? Nếu có, xác định liệu đó là phụ thuộc thực sự hay contract đang lộ implementation.

## 18. Đo xem boundary mới có giảm coupling không

| Bằng chứng/chỉ số | Câu hỏi | Giới hạn |
| --- | --- | --- |
| **Số lý do thay đổi trên một module** | Module có nhiều owner/trigger không? | Một module có thể phối hợp nhiều bước cùng một use case |
| **Số consumer import SDK/ORM type** | Chi tiết hạ tầng có rò qua boundary không? | Adapter hợp lệ phải import SDK |
| **Số field truyền qua mỗi interface** | Contract có mang quá nhiều dữ liệu không? | DTO lớn có thể hợp lý cho snapshot cụ thể |
| **Số co-change giữa các module** | Một thay đổi độc lập có kéo module khác không? | Co-change đôi khi là yêu cầu nghiệp vụ thật |
| **Số nhánh provider trong application** | Consumer có biết implementation không? | Nhánh theo trạng thái nghiệp vụ vẫn cần thiết |
| **Số lỗi do hiểu sai trạng thái** | Contract có làm rõ authorized/pending/declined không? | Cần log và phân tích sự cố |
| **Số mock cần để test use case** | Consumer có phụ thuộc quá nhiều chi tiết không? | Nhiều port hợp lý có thể cần nhiều fake |
| **Thời gian thêm adapter mới** | Boundary có giúp thay implementation không? | Adapter phức tạp có thể do provider contract |
| **Số thay đổi breaking ở API** | Contract có ổn định theo nhu cầu consumer không? | Business requirement mới có thể cần version mới |
| **Latency và số network hop** | Có tạo indirection hoặc remote call không cần thiết? | Không thể dùng hiệu năng thay thế đánh giá semantics |
| **Tỷ lệ lỗi/retry/idempotency conflict** | Boundary vận hành có rõ không? | Cần phân tích theo provider và loại failure |

### 18.1. Một kịch bản kiểm chứng trước/sau

| Thay đổi | Trước: OrderService | Sau: boundary theo trách nhiệm |
| --- | --- | --- |
| Thuế đổi field SDK | Sửa OrderService và có thể caller | Tax adapter mapping; TaxPolicy contract chỉ đổi khi semantics đổi |
| Payment provider đổi response | Sửa OrderService | Payment adapter, trừ khi trạng thái nghiệp vụ thực sự thay đổi |
| HTML đổi layout | Sửa OrderService | Receipt renderer |
| ORM đổi schema | Sửa OrderService/references | Persistence adapter và mapping |
| Order state transition đổi | Sửa OrderService | Domain/application contract có liên quan |
| Thêm payment pending | Có thể thêm nhánh ad hoc | PaymentOutcome union và consumer xử lý trạng thái |

Đây là **mục tiêu kiến trúc**, không phải kết quả đo của repository cụ thể. Sau khi refactor, hãy kiểm tra PR thật để xác nhận thay đổi thuế không còn sửa renderer hoặc payment adapter nếu semantics của chúng không đổi.

### 18.2. Đừng tối ưu số file bằng mọi giá

Một thay đổi có thể hợp lý khi sửa tax policy, contract test và migration. Không cần ép mọi thay đổi chỉ chạm một file. Mục tiêu là **chỉ sửa những phần có lý do thay đổi thực sự liên quan**, không phải giảm số file bất kể tính đúng đắn.

## 19. Tình huống thực hành

### Tình huống A — Một OrderService biết cả ORM và SDK

`OrderService` nhận `PrismaOrder`, gọi `StripeCharge` và tạo HTML. Team đã tách thành ba class nhưng vẫn truyền nguyên `PrismaOrder` và `StripeCharge` giữa chúng.

**Gợi ý:** tạo contract ứng dụng như `PaymentRequest`, `PaymentOutcome`, `ReceiptSnapshot`; mapping SDK/ORM ở adapter. Không để presentation biết ORM hoặc tax policy biết payment SDK.

### Tình huống B — Interface chỉ có boolean success

`PaymentPort.charge()` trả `true` khi provider nhận yêu cầu, nhưng use case hiểu đó là tiền đã capture.

**Gợi ý:** phân biệt authorize, capture, pending và declined theo semantics thật. Dùng union trạng thái; kiểm tra thời điểm Promise resolve và quy tắc retry/idempotency.

### Tình huống C — ReceiptRenderer cần toàn bộ Order

Renderer nhận `OrderEntity` và tự query customer profile, tax record, payment details.

**Gợi ý:** tạo `ReceiptSnapshot` chứa dữ liệu đã chốt và được phép hiển thị. Nếu cần query bổ sung, một query/application boundary chuẩn bị snapshot; renderer không sở hữu persistence.

### Tình huống D — TaxPolicy bị sửa khi SDK đổi field

Application contract dùng `countryCode`, `Money` và `TaxQuote`, nhưng sau khi SDK đổi `tax_minor` thành `tax_amount`, mọi consumer phải sửa.

**Gợi ý:** mapping đang rò qua boundary hoặc consumer import SDK response. Đặt mapping trong adapter và test contract; chỉ thay app contract nếu ngữ nghĩa/requirement thật sự đổi.

### Tình huống E — Một interface cho mọi hành vi

`OrderPort` chứa `load`, `calculateTax`, `authorize`, `render`, `sendEmail`, `save`. Một thay đổi template khiến test payment phải cập nhật.

**Gợi ý:** contract có nhiều lý do thay đổi. Tách theo consumer/capability và chỉ điều phối tại use case.

### Tình huống F — Một function thuần bị bọc quá mức

`normalizeCountryCode()` nội bộ được biến thành một interface, factory, adapter và DI token dù chỉ có một implementation.

**Gợi ý:** abstraction không tạo giá trị thay thế hoặc boundary. Giữ function thuần nếu không có lý do khác; không tạo interface theo thói quen.

### Tình huống G — Payment đã authorize nhưng database lưu thất bại

Provider trả authorization thành công, sau đó `saveConfirmation` lỗi. Retry toàn bộ use case tạo authorization thứ hai.

**Gợi ý:** cần idempotency key ổn định, trạng thái workflow, tra cứu provider và compensation/reconciliation. Một interface rõ phải nói được semantics; một transaction DB đơn thuần không giải quyết atomicity với provider ngoài.

### Tình huống H — Tax quote cũ được dùng khi policy đổi

Cart preview lấy tax quote version v1. Trước khi checkout, policy v2 có hiệu lực. Hệ thống không biết nên dùng quote nào.

**Gợi ý:** xác định thời điểm áp dụng theo nghiệp vụ, quote expiry và version. Checkout phải xác nhận lại theo contract; order lịch sử lưu snapshot đã chốt.

### Tình huống I — Receipt history bị đổi theo mẫu mới

Email hóa đơn cũ được render lại bằng policy thuế hiện hành và template mới, khiến số tiền lịch sử khác.

**Gợi ý:** tách dữ liệu snapshot đã chốt khỏi presentation. Có thể render lại theo template mới nếu nghiệp vụ cho phép, nhưng số tiền và dữ kiện pháp lý phải theo snapshot/version phù hợp.

### Tình huống J — Event phát trước khi transaction commit

`OrderConfirmed` được phát ngay sau authorize nhưng trước khi order được lưu. Consumer gửi email dù order chưa được xác nhận bền vững.

**Gợi ý:** event phải phản ánh sự kiện đã xảy ra theo contract. Dùng outbox hoặc cơ chế bảo đảm publish sau commit; consumer idempotent và có reconciliation.

### Tình huống K — DTO chung chứa cả thông tin bí mật

`OrderDto` truyền qua tax, receipt và payment chứa email, địa chỉ, payment token và internal risk flags.

**Gợi ý:** tách input/output tối thiểu theo consumer; chỉ gửi dữ liệu được phép tới provider. Kiểm thử authorization, data minimization và log redaction.

## 20. Checklist thiết kế interface sau khi chia module

- [ ] Đã xác định các **lý do thay đổi độc lập** của thành phần ban đầu.
- [ ] Đã tách theo ownership, invariant và lý do thay đổi, không chỉ số dòng.
- [ ] Đã xác định consumer thực tế của mỗi phần và dữ liệu tối thiểu cần đi qua boundary.
- [ ] Đã viết rõ input, output, unit, lỗi, state, side effect và time semantics.
- [ ] Đã dùng value object có đơn vị cho tiền, thời gian và đại lượng quan trọng.
- [ ] Đã tránh truyền nguyên ORM entity, SDK response hoặc object mutable qua mọi module.
- [ ] Đã đặt contract ở phía consumer/ứng dụng hoặc schema owner phù hợp.
- [ ] Đã giữ hướng phụ thuộc để core không import chi tiết hạ tầng không cần thiết.
- [ ] Đã phân biệt command, query và event; không dùng event thay lời gọi đồng bộ khi cần kết quả ngay.
- [ ] Đã định nghĩa trạng thái authorized/declined/pending và xử lý timeout rõ ràng.
- [ ] Đã xác định transaction boundary, idempotency, outbox/saga hoặc reconciliation khi có side effect ngoài.
- [ ] Đã xác định snapshot/version và thời điểm hiệu lực cho dữ liệu lịch sử.
- [ ] Đã giữ authorization, tenant scope và data minimization ở boundary có thẩm quyền.
- [ ] Đã tránh interface quá rộng, quá chatty hoặc interface chỉ tồn tại theo thói quen.
- [ ] Đã có contract tests cho implementation, unit tests cho consumer và integration tests cho wiring thật.
- [ ] Đã kiểm tra public API, versioning, compatibility và kế hoạch migration.
- [ ] Đã đo co-change, số consumer import SDK/ORM và phạm vi file phải sửa sau thay đổi thật.

### Ghi nhớ

**Chia một class có nhiều lý do thay đổi thành nhiều phần chỉ có ích khi các phần giao tiếp qua hợp đồng đúng với trách nhiệm và ngữ nghĩa của chúng.** Tax policy cần input và kết quả thuế có version; payment port cần số tiền, idempotency key và trạng thái authorize/pending/declined; persistence sở hữu mapping lưu trữ; receipt renderer nhận snapshot đã chốt. Đừng truyền nguyên entity hoặc SDK response qua mọi tầng, cũng đừng tạo interface cho mọi class. Hãy xác định **ai sở hữu quyết định, consumer cần gì, Promise resolve có nghĩa gì, lỗi và side effect được xử lý ra sao**, rồi bảo vệ contract bằng test. Khi đổi thuế không còn buộc sửa renderer và đổi SDK không còn buộc application hiểu field provider, boundary mới đang giúp giảm coupling thay vì chỉ chia nhỏ code.
