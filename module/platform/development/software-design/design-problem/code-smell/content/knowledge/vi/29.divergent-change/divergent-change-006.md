# Cô lập chi tiết kỹ thuật khỏi quy tắc nghiệp vụ khi cần

Một use case **tạo đơn hàng** phải đọc cấu hình thuế, gọi dịch vụ định giá, chuyển tiền sang cổng thanh toán, ghi đơn vào cơ sở dữ liệu và gửi thông báo. Tất cả được đặt trong một lớp **OrderService**. Khi nhà cung cấp thanh toán đổi API, nhóm sửa OrderService; khi quy tắc tính thuế thay đổi, cũng sửa OrderService; khi định dạng thông báo đổi, lại sửa cùng lớp. Một thành phần có nhiều lý do thay đổi độc lập đang làm việc bảo trì khó dự đoán.

Đây là ứng viên của **Divergent Change (nhiều lý do thay đổi)**: một module hoặc class bị tác động bởi nhiều loại thay đổi khác nhau, mỗi loại xuất phát từ một nhóm yêu cầu hoặc một nguồn chính sách riêng. Một dấu hiệu thường gặp là cùng một class có nhiều vùng code phục vụ những tác nhân thay đổi khác nhau: thuế, thanh toán, lưu trữ, thông báo, trình bày.

Bài học thuộc chương **Nhiều lý do thay đổi** của module Code Smell. Trọng tâm là **cô lập chi tiết kỹ thuật khỏi quy tắc nghiệp vụ khi cần**. Ta sẽ phân biệt Divergent Change với Shotgun Surgery, xác định ai hoặc điều gì có lý do thay đổi, dùng port/adapter, policy và hàm thuần để đặt trách nhiệm đúng nơi, rồi kiểm chứng bằng test và lịch sử thay đổi.

Không phải cứ class dài hoặc có nhiều dependency là Divergent Change. Một use case có thể điều phối nhiều collaborator mà vẫn có một lý do thay đổi thống nhất: **quy trình nghiệp vụ của chính use case**. Ngược lại, một class ngắn vẫn có thể chịu nhiều lý do thay đổi nếu nó kết hợp các quy tắc độc lập.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện Divergent Change qua nhiều nhóm yêu cầu độc lập cùng buộc sửa một module.
2. Phân biệt Divergent Change với Shotgun Surgery, Large Class, Feature Envy và Data Clumps.
3. Xác định actor, policy, nguồn thay đổi và ranh giới kỹ thuật của từng đoạn code.
4. Tách quy tắc nghiệp vụ khỏi SDK, database, HTTP, filesystem và serialization bằng port/adapter khi có lợi ích thực.
5. Thiết kế một use case điều phối nhiều dependency mà không biến nó thành nơi sở hữu mọi chi tiết triển khai.
6. Viết test đặc tả để chứng minh thay đổi provider không làm đổi nghiệp vụ và thay đổi chính sách không buộc sửa adapter.
7. Đánh giá chi phí abstraction, tương thích, side effect và migration trước khi refactor.

## 1. Divergent Change: một module, nhiều nguyên nhân sửa

~~~typescript
class OrderService {
  calculateTax(order: Order): number { /* ... */ }
  applyDiscount(order: Order): number { /* ... */ }
  chargeCard(order: Order): Promise<void> { /* ... */ }
  saveToSql(order: Order): Promise<void> { /* ... */ }
  sendReceipt(order: Order): Promise<void> { /* ... */ }
  formatConfirmation(order: Order): string { /* ... */ }
}
~~~

Các method này cùng xuất hiện trong quy trình đặt hàng, nhưng không nhất thiết cùng một lý do thay đổi:

- Quy tắc thuế đổi theo chính sách thuế.
- Quy tắc giảm giá đổi theo chính sách khuyến mại.
- Nhà cung cấp thanh toán đổi API theo hợp đồng kỹ thuật.
- Database đổi schema theo cách lưu trữ.
- Nội dung biên nhận đổi theo sản phẩm/locale.
- Quy trình đặt hàng có thể đổi thứ tự hoặc điều kiện phối hợp.

Nếu tất cả nằm trong OrderService, mỗi thay đổi có thể kéo theo class này dù những phần khác không liên quan.

### 1.1. Định nghĩa bằng nguyên nhân thay đổi

Divergent Change không được xác định bằng số method hoặc số dòng. Hãy hỏi:

> Có những loại yêu cầu độc lập nào khiến phải mở và sửa cùng một module?

| Nguyên nhân thay đổi | Vùng code bị sửa | Owner hợp lý có thể là |
| --- | --- | --- |
| Thuế suất/điều kiện chịu thuế | calculateTax | TaxPolicy/domain module |
| Chiến dịch giảm giá | applyDiscount | DiscountPolicy |
| Provider đổi API | chargeCard | Payment adapter |
| DB đổi schema | saveToSql | Repository adapter |
| Mẫu email/locale đổi | sendReceipt/formatConfirmation | Notification/presentation |
| Thứ tự bước checkout đổi | orchestration | PlaceOrder use case |

Bảng này là giả thuyết ban đầu, không phải chỉ thị phải tạo sáu class. Một số quy tắc có thể thuộc cùng một policy; một số adapter có thể chưa cần abstraction riêng nếu chỉ có một chi tiết ổn định và không gây coupling.

### 1.2. Một use case điều phối nhiều thứ chưa chắc là smell

Một **PlaceOrder** use case có thể gọi:

1. kiểm tra giỏ hàng;
2. tính tổng;
3. giữ tồn kho;
4. thanh toán;
5. lưu đơn;
6. phát sự kiện.

Đó vẫn có thể là một trách nhiệm: **thực hiện quy trình đặt hàng theo hợp đồng ứng dụng**. Điều đáng nghi là khi use case còn tự biết chi tiết SQL, tên trường của provider, format JSON, cách escape email và công thức thuế không thuộc nó.

Phân biệt điều phối một workflow với sở hữu mọi chính sách và chi tiết kỹ thuật của workflow.

## 2. Phân biệt Divergent Change với Shotgun Surgery

- **Divergent Change:** nhiều loại yêu cầu khác nhau cùng làm thay đổi một module/class.
- **Shotgun Surgery:** một loại yêu cầu thay đổi buộc sửa nhiều module/class ở nhiều nơi.

~~~mermaid
flowchart TD
  subgraph DC["Divergent Change"]
    TAX["Thay đổi thuế"] --> ONE["OrderService"]
    PAY["Đổi payment provider"] --> ONE
    DB["Đổi schema DB"] --> ONE
    MAIL["Đổi email template"] --> ONE
  end
  subgraph SS["Shotgun Surgery"]
    RULE["Một quy tắc thuế đổi"] --> A["Checkout"]
    RULE --> B["Invoice"]
    RULE --> C["Subscription"]
    RULE --> D["AdminReport"]
  end
~~~

| Tiêu chí | Divergent Change | Shotgun Surgery |
| --- | --- | --- |
| Hướng tác động | Nhiều nguyên nhân → một module | Một nguyên nhân → nhiều module |
| Dấu hiệu | Một class có nhiều nhóm trách nhiệm độc lập | Một quy tắc bị copy/phân tán |
| Câu hỏi | Vì sao class này phải đổi vì nhiều chuyện? | Vì sao một thay đổi phải sửa nhiều nơi? |
| Kỹ thuật có thể hữu ích | Extract Class/Module, Move Method, Ports and Adapters, tách policy | Move Method, Extract Function, tập trung quy tắc, thay thế duplication |
| Rủi ro khi sửa sai | Tạo quá nhiều lớp hoặc tách workflow không cần thiết | Tạo facade chung nhưng không tập trung được quy tắc |

Một hệ thống có thể mắc cả hai: OrderService chứa nhiều lý do thay đổi, trong khi công thức thuế còn bị lặp ở InvoiceService và SubscriptionService.

### 2.1. Một phép thử với thay đổi cụ thể

Giả sử yêu cầu là **thay nhà cung cấp thanh toán**:

- Nếu chỉ cần sửa PaymentAdapter và cấu hình composition root, ranh giới kỹ thuật được cách ly tốt.
- Nếu phải sửa OrderService để đổi endpoint, tên field provider và cách đọc response, chi tiết tích hợp đang rò vào use case.
- Nếu còn phải sửa mười service vì mỗi nơi gọi SDK trực tiếp, có thêm Shotgun Surgery/coupling tới provider.

Đừng chỉ đếm số file. Đọc diff để xác định mỗi sửa đổi có lý do gì.

## 3. Ví dụ trước refactoring: OrderService ôm cả nghiệp vụ lẫn hạ tầng

Giả định của ví dụ:

- Đơn có subtotal tính bằng VND nguyên, không âm.
- Thuế suất và mức giảm giá được truyền vào dưới dạng policy đã xác thực.
- Phí và tổng tiền phải là số nguyên an toàn theo hợp đồng học tập.
- Cổng thanh toán có thể chấp nhận hoặc từ chối giao dịch.
- Repository lưu đơn sau khi thanh toán được xác nhận.
- Biên nhận được gửi sau khi đơn đã được lưu.
- Idempotency key được truyền cho payment port; tính chất exactly-once phụ thuộc hợp đồng provider và storage, không được suy ra chỉ từ tên key.

Đây là mô hình đơn giản để phân tích ranh giới. Hệ thống thực có thể cần Money, currency, rounding, transaction, authorization, fraud check, reservation và xử lý trạng thái không chắc chắn.

### 3.1. Những hợp đồng kỹ thuật đang bị gọi trực tiếp

~~~typescript
interface RawPaymentSdk {
  createCharge(input: {
    account_ref: string;
    amount_minor: number;
    request_token: string;
  }): Promise<{
    state: "ok" | "declined";
    charge_ref?: string;
    reason?: string;
  }>;
}

interface SqlClient {
  execute(
    sql: string,
    parameters: ReadonlyArray<unknown>
  ): Promise<void>;
}

interface MailSdk {
  sendMessage(input: {
    recipient_email: string;
    subject_line: string;
    html_body: string;
  }): Promise<void>;
}
~~~

Các interface trên mô phỏng hợp đồng bên ngoài. Tên field account_ref, amount_minor, request_token, recipient_email và html_body là chi tiết provider cụ thể, không nên tự nhiên trở thành ngôn ngữ của domain.

### 3.2. Lớp cũ kết hợp nhiều lý do thay đổi

~~~typescript
type OrderDraft = Readonly<{
  orderId: string;
  customerEmail: string;
  paymentAccountRef: string;
  subtotalVnd: number;
}>;

type PlacedOrder = Readonly<{
  orderId: string;
  subtotalVnd: number;
  taxVnd: number;
  discountVnd: number;
  totalVnd: number;
  chargeRef: string;
}>;

class OrderServiceBefore {
  constructor(
    private readonly paymentSdk: RawPaymentSdk,
    private readonly sql: SqlClient,
    private readonly mail: MailSdk
  ) {}

  async place(
    draft: OrderDraft,
    taxRateBasisPoints: number,
    discountVnd: number,
    requestToken: string
  ): Promise<PlacedOrder> {
    if (
      !Number.isSafeInteger(draft.subtotalVnd) ||
      draft.subtotalVnd < 0
    ) {
      throw new Error("INVALID_SUBTOTAL");
    }

    if (
      !Number.isSafeInteger(taxRateBasisPoints) ||
      taxRateBasisPoints < 0
    ) {
      throw new Error("INVALID_TAX_RATE");
    }

    if (
      !Number.isSafeInteger(discountVnd) ||
      discountVnd < 0 ||
      discountVnd > draft.subtotalVnd
    ) {
      throw new Error("INVALID_DISCOUNT");
    }

    const taxVnd = Math.floor(
      draft.subtotalVnd * taxRateBasisPoints / 10_000
    );

    const totalVnd =
      draft.subtotalVnd - discountVnd + taxVnd;

    if (!Number.isSafeInteger(totalVnd)) {
      throw new Error("TOTAL_OVERFLOW");
    }

    const payment = await this.paymentSdk.createCharge({
      account_ref: draft.paymentAccountRef,
      amount_minor: totalVnd,
      request_token: requestToken
    });

    if (payment.state !== "ok") {
      throw new Error(
        "PAYMENT_DECLINED:" + (payment.reason ?? "UNKNOWN")
      );
    }

    const chargeRef = payment.charge_ref;
    if (typeof chargeRef !== "string" || chargeRef === "") {
      throw new Error("INVALID_PAYMENT_RECEIPT");
    }

    await this.sql.execute(
      "INSERT INTO orders (id, subtotal, tax, discount, total, charge_ref) VALUES (?, ?, ?, ?, ?, ?)",
      [
        draft.orderId,
        draft.subtotalVnd,
        taxVnd,
        discountVnd,
        totalVnd,
        chargeRef
      ]
    );

    await this.mail.sendMessage({
      recipient_email: draft.customerEmail,
      subject_line: "Đơn hàng đã được tạo",
      html_body: "<p>Đơn " + draft.orderId + " đã được tạo.</p>"
    });

    return {
      orderId: draft.orderId,
      subtotalVnd: draft.subtotalVnd,
      taxVnd,
      discountVnd,
      totalVnd,
      chargeRef
    };
  }
}
~~~

Lớp này có thể bị buộc sửa bởi ít nhất bốn nhóm thay đổi:

- Chính sách tính thuế/chiết khấu.
- Payment SDK đổi contract.
- SQL schema hoặc database đổi.
- Email provider/template đổi.

Nhưng cần thận trọng: place() vẫn có thể đúng vai trò điều phối. Vấn đề là nó tự biết chi tiết của từng SDK và schema, đồng thời sở hữu các phép tính chính sách không được cô lập.

### 3.3. Sơ đồ phụ thuộc cũ

~~~mermaid
flowchart TD
  UC["OrderServiceBefore"] --> TAX["Tax calculation"]
  UC --> DISC["Discount validation"]
  UC --> SDK["RawPaymentSdk"]
  UC --> SQL["SqlClient / SQL schema"]
  UC --> MAIL["MailSdk / HTML"]
~~~

Use case đang phụ thuộc vào cả hợp đồng nghiệp vụ lẫn hợp đồng triển khai. Khi SDK thay đổi, lớp phải đổi dù thứ tự nghiệp vụ đặt hàng không đổi.

## 4. Trước khi tách, xác định ai sở hữu quy tắc

| Phần trong place() | Loại trách nhiệm | Vị trí có thể phù hợp |
| --- | --- | --- |
| Kiểm tra subtotal, discount, tax rate | Invariant/validation miền | Factory, value object hoặc domain policy |
| Tính tax theo chính sách | Tax policy/domain service | Module thuế hoặc domain policy |
| Tính discount theo chiến dịch | Discount policy | Module khuyến mại |
| Tính tổng đơn | Domain calculation | Order/OrderPricing hoặc hàm miền |
| Dịch field sang payment SDK | Payment adapter | Infrastructure adapter |
| SQL INSERT và mapping schema | Order repository adapter | Infrastructure |
| Subject/HTML email | Notification/presenter | Notification adapter/template |
| Thứ tự thanh toán, lưu đơn, gửi biên nhận | Workflow | PlaceOrder use case |

Bảng này không phải bản thiết kế bắt buộc. Ví dụ tax và discount có thể thuộc cùng một pricing policy nếu chúng có cùng owner và cùng vòng đời. Một hàm tính tổng có thể ở Order nếu bất biến của Order sở hữu nó. Chỉ tách khi có ranh giới thay đổi thực.

### 4.1. Phân biệt policy và mechanism

- **Policy** trả lời: được tính như thế nào, điều kiện nào đúng?
- **Mechanism/adapter** trả lời: gọi hệ thống nào, theo giao thức nào, lưu ở đâu?
- **Use case** trả lời: các bước nào diễn ra, theo thứ tự nào, với kết quả và lỗi nào?

Một thay đổi policy thuế không nên buộc sửa SQL. Một thay đổi SDK không nên buộc sửa công thức thuế. Một thay đổi thứ tự workflow có thể chính đáng làm use case thay đổi.

### 4.2. Không tạo một class cho mỗi method

Nếu một lớp có ba method calculateTax, calculateDiscount, calculateTotal, chưa chắc phải tạo ba class. Nếu cả ba thuộc một pricing policy với cùng owner, một module có các hàm thuần hoặc một service nhỏ có thể rõ hơn.

Mục tiêu là tách các lý do thay đổi độc lập, không tối đa hóa số file.
## 5. Tách chi tiết kỹ thuật bằng port và adapter

Một **port** là hợp đồng mà use case cần; **adapter** triển khai hợp đồng đó bằng một công nghệ hoặc provider cụ thể. Use case phụ thuộc vào port, còn adapter chịu trách nhiệm dịch hợp đồng ngoài.

### 5.1. Port thanh toán

~~~typescript
type ChargeRequest = Readonly<{
  accountRef: string;
  amountVnd: number;
  idempotencyKey: string;
}>;

type ChargeReceipt = Readonly<{
  chargeRef: string;
}>;

interface PaymentPort {
  charge(request: ChargeRequest): Promise<ChargeReceipt>;
}
~~~

Use case không cần biết account_ref hay request_token. Nó cần một ChargeRequest theo ngôn ngữ của ứng dụng.

### 5.2. Adapter cho SDK cũ

~~~typescript
class LegacyPaymentAdapter implements PaymentPort {
  constructor(private readonly sdk: RawPaymentSdk) {}

  async charge(
    request: ChargeRequest
  ): Promise<ChargeReceipt> {
    if (
      !Number.isSafeInteger(request.amountVnd) ||
      request.amountVnd < 0
    ) {
      throw new Error("INVALID_CHARGE_AMOUNT");
    }

    const response = await this.sdk.createCharge({
      account_ref: request.accountRef,
      amount_minor: request.amountVnd,
      request_token: request.idempotencyKey
    });

    if (response.state !== "ok") {
      throw new Error(
        "PAYMENT_DECLINED:" + (response.reason ?? "UNKNOWN")
      );
    }

    if (
      typeof response.charge_ref !== "string" ||
      response.charge_ref.trim() === ""
    ) {
      throw new Error("INVALID_PAYMENT_RECEIPT");
    }

    return Object.freeze({
      chargeRef: response.charge_ref
    });
  }
}
~~~

Adapter có lý do thay đổi khi contract provider thay đổi. Nó chuyển field và lỗi sang hợp đồng nội bộ. Nếu chuyển sang provider khác, có thể tạo adapter khác nhưng use case vẫn nhận PaymentPort.

**Giới hạn ví dụ:** amount_minor được giả định có cùng đơn vị và scale với VND nguyên. Nhiều provider biểu diễn tiền bằng minor unit riêng của currency; adapter thực phải chuyển đổi theo currency/scale đã xác nhận, không được dùng phép gán trực tiếp này một cách máy móc.

### 5.3. Port repository và adapter

~~~typescript
interface OrderRepository {
  save(order: PlacedOrder): Promise<void>;
}

class SqlOrderRepository implements OrderRepository {
  constructor(private readonly sql: SqlClient) {}

  async save(order: PlacedOrder): Promise<void> {
    await this.sql.execute(
      "INSERT INTO orders (id, subtotal, tax, discount, total, charge_ref) VALUES (?, ?, ?, ?, ?, ?)",
      [
        order.orderId,
        order.subtotalVnd,
        order.taxVnd,
        order.discountVnd,
        order.totalVnd,
        order.chargeRef
      ]
    );
  }
}
~~~

Nếu schema đổi, phần mapping và SQL ở SqlOrderRepository là nơi chịu tác động. Nhưng một repository thực có thể phải xử lý transaction, unique constraint, optimistic locking và lỗi persistence; ví dụ trên chỉ thể hiện ranh giới, không tuyên bố cung cấp bảo đảm giao dịch.

### 5.4. Port thông báo

~~~typescript
type ReceiptMessage = Readonly<{
  recipient: string;
  orderId: string;
  totalVnd: number;
}>;

interface ReceiptNotifier {
  sendReceipt(message: ReceiptMessage): Promise<void>;
}
~~~

Adapter email chịu HTML template, field provider và SDK. Nếu thay email bằng SMS, use case vẫn có thể dùng port nếu contract của ReceiptNotifier được định nghĩa theo nghĩa phù hợp. Nếu yêu cầu về delivery channel khác nhau đáng kể, tách port theo năng lực cụ thể thay vì tạo interface quá rộng.

## 6. Cô lập quy tắc nghiệp vụ thành policy có thể kiểm thử

Tách adapter không tự giải quyết phần tax/discount. Đây là những quy tắc nghiệp vụ cần có owner riêng nếu chúng thay đổi độc lập.

### 6.1. Input và kết quả pricing

~~~typescript
type PricingInput = Readonly<{
  subtotalVnd: number;
  taxRateBasisPoints: number;
  discountVnd: number;
}>;

type PricingResult = Readonly<{
  subtotalVnd: number;
  taxVnd: number;
  discountVnd: number;
  totalVnd: number;
}>;
~~~

### 6.2. Một hàm thuần theo giả định bài học

~~~typescript
function calculatePricing(
  input: PricingInput
): PricingResult {
  const {
    subtotalVnd,
    taxRateBasisPoints,
    discountVnd
  } = input;

  if (
    !Number.isSafeInteger(subtotalVnd) ||
    subtotalVnd < 0
  ) {
    throw new Error("INVALID_SUBTOTAL");
  }

  if (
    !Number.isSafeInteger(taxRateBasisPoints) ||
    taxRateBasisPoints < 0
  ) {
    throw new Error("INVALID_TAX_RATE");
  }

  if (
    !Number.isSafeInteger(discountVnd) ||
    discountVnd < 0 ||
    discountVnd > subtotalVnd
  ) {
    throw new Error("INVALID_DISCOUNT");
  }

  const taxVnd = Math.floor(
    subtotalVnd * taxRateBasisPoints / 10_000
  );

  const totalVnd =
    subtotalVnd - discountVnd + taxVnd;

  if (!Number.isSafeInteger(taxVnd) ||
      !Number.isSafeInteger(totalVnd)) {
    throw new Error("PRICING_OVERFLOW");
  }

  return Object.freeze({
    subtotalVnd,
    taxVnd,
    discountVnd,
    totalVnd
  });
}
~~~

Đây là hàm thuần: cùng input hợp lệ cho cùng output, không gọi SDK/DB/clock và không có side effect. Nó có thể được test độc lập.

**Giới hạn học thuật:** công thức floor(subtotal × basisPoints / 10.000) là quy tắc giả định. Một hệ thống thật phải xác nhận thuế tính trên subtotal hay sau discount, cách làm tròn, miễn giảm, currency và thứ tự áp dụng. Không lấy ví dụ này làm tư vấn thuế hoặc quy tắc tài chính thực tế.

### 6.3. Khi nào policy nên là class?

Nếu policy cần một collaborator có vòng đời, cấu hình được xác thực hoặc phụ thuộc dữ liệu miền, class/interface có thể hợp lý:

~~~typescript
interface PricingPolicy {
  calculate(draft: OrderDraft): PricingResult;
}

class DefaultPricingPolicy implements PricingPolicy {
  constructor(
    private readonly taxRateBasisPoints: number,
    private readonly discountVnd: number
  ) {}

  calculate(draft: OrderDraft): PricingResult {
    return calculatePricing({
      subtotalVnd: draft.subtotalVnd,
      taxRateBasisPoints: this.taxRateBasisPoints,
      discountVnd: this.discountVnd
    });
  }
}
~~~

Một policy đơn giản không cần class chỉ để có thể mock. Hàm thuần thường dễ kiểm thử hơn. Ngược lại, nếu có nhiều policy được chọn theo quốc gia/loại khách và chúng là extension point thật, interface/Strategy có thể là hợp đồng đúng.

## 7. Use case sau refactoring: điều phối mà không biết chi tiết SDK

Ta giữ một class PlaceOrder để thực hiện workflow, nhưng nó nhận các port và policy qua constructor.

~~~typescript
type OrderDraft = Readonly<{
  orderId: string;
  customerEmail: string;
  paymentAccountRef: string;
  subtotalVnd: number;
}>;

type PlacedOrder = Readonly<{
  orderId: string;
  subtotalVnd: number;
  taxVnd: number;
  discountVnd: number;
  totalVnd: number;
  chargeRef: string;
}>;

class PlaceOrder {
  constructor(
    private readonly pricing: PricingPolicy,
    private readonly payment: PaymentPort,
    private readonly orders: OrderRepository,
    private readonly notifier: ReceiptNotifier
  ) {}

  async execute(
    draft: OrderDraft,
    idempotencyKey: string
  ): Promise<PlacedOrder> {
    const pricing = this.pricing.calculate(draft);

    const charge = await this.payment.charge({
      accountRef: draft.paymentAccountRef,
      amountVnd: pricing.totalVnd,
      idempotencyKey
    });

    const placed: PlacedOrder = Object.freeze({
      orderId: draft.orderId,
      subtotalVnd: pricing.subtotalVnd,
      taxVnd: pricing.taxVnd,
      discountVnd: pricing.discountVnd,
      totalVnd: pricing.totalVnd,
      chargeRef: charge.chargeRef
    });

    await this.orders.save(placed);

    await this.notifier.sendReceipt({
      recipient: draft.customerEmail,
      orderId: placed.orderId,
      totalVnd: placed.totalVnd
    });

    return placed;
  }
}
~~~

Use case vẫn biết thứ tự: tính giá → thanh toán → lưu đơn → gửi biên nhận. Đó là trách nhiệm workflow. Nó không biết:

- SDK provider dùng account_ref hay accountId.
- SQL table tên gì và có bao nhiêu placeholder.
- Email provider nhận html_body hay content.
- HTML escaping cụ thể được thực hiện ra sao.

### 7.1. Sơ đồ phụ thuộc sau refactoring

~~~mermaid
flowchart TD
  APP["PlaceOrder use case"] --> PRICE["PricingPolicy"]
  APP --> PAY["PaymentPort"]
  APP --> REPO["OrderRepository"]
  APP --> NOTICE["ReceiptNotifier"]
  PAY -. implemented by .-> PAD["LegacyPaymentAdapter"]
  REPO -. implemented by .-> SQL["SqlOrderRepository"]
  NOTICE -. implemented by .-> MAIL["EmailReceiptAdapter"]
  PRICE -. implemented by .-> PR["DefaultPricingPolicy"]
  PAD --> SDK["Payment SDK"]
  SQL --> DB["Database"]
  MAIL --> EMAIL["Email SDK"]
~~~

Use case phụ thuộc vào hợp đồng; adapter phụ thuộc vào công nghệ bên ngoài. Đây là hướng phụ thuộc mong muốn trong một thiết kế ports-and-adapters phù hợp.

Không phải hệ thống nào cũng cần bốn interface mới. Nếu codebase nhỏ, một adapter ổn định hoặc một hàm thuần có thể đủ. Hãy thêm port khi nó cách ly thay đổi thật hoặc là hợp đồng ứng dụng có ý nghĩa.
## 8. Không nhầm cô lập chi tiết kỹ thuật với chia nhỏ vô hạn

Một cách refactor không tốt là tạo class cho từng method:

- TaxCalculator chỉ gọi calculateTax.
- DiscountCalculator chỉ gọi calculateDiscount.
- TotalCalculator chỉ gọi calculateTotal.
- PaymentManager chỉ gọi PaymentAdapter.
- SqlManager chỉ gọi Repository.
- EmailManager chỉ gọi Notifier.

Nếu mỗi lớp chỉ forward mà không có contract, owner hoặc lifecycle riêng, hệ thống có thể đổi Divergent Change thành **Middle Man** và tăng số bước điều hướng.

### 8.1. Chia theo lý do thay đổi

Có thể giữ một module Pricing chứa các hàm thuần nếu thuế, discount và tổng tiền thuộc cùng một nhóm chính sách. Chỉ tách thành module riêng khi có owner, vòng đời, mức biến động hoặc consumer độc lập.

Tương tự, PaymentPort và PaymentAdapter có thể là một ranh giới đáng giữ nếu provider thường thay đổi hoặc cần cách ly SDK. Nhưng một helper chuyển một giá trị không nhất thiết cần interface và class riêng.

### 8.2. Bảng quyết định

| Tình huống | Phương án có thể phù hợp | Tránh |
| --- | --- | --- |
| Một công thức thuần có đầu vào/đầu ra rõ | Hàm thuần trong module domain | Class chỉ để bọc một phép tính |
| Một nhóm policy cùng owner | Module hoặc service nhỏ | Tách mỗi method thành một service |
| SDK/provider có contract khác domain | Port + adapter | Import SDK vào use case/domain |
| Schema DB đổi độc lập | Repository adapter | SQL rải trong nhiều use case |
| Template/email provider thay đổi | Notification port/adapter hoặc template module | HTML/email SDK trong domain |
| Workflow cần điều phối nhiều bước | Application use case | Đẩy toàn bộ orchestration vào entity |
| Hai implementation được chọn động theo policy | Strategy/interface nếu có nhu cầu thực | Registry cho một implementation cố định không cần mở rộng |
| Một đoạn code trùng nhưng lý do thay đổi khác | Giữ riêng hoặc tách phần thực sự chung | DRY máy móc theo cú pháp |

### 8.3. Use case không phải God Object chỉ vì có nhiều dependency

Một PlaceOrder use case có thể cần PaymentPort, OrderRepository và ReceiptNotifier. Điều đó phản ánh workflow có ba tác dụng phụ. Nó trở thành vấn đề nếu:

- tự viết SQL hoặc biết schema;
- tự map field provider;
- tự render HTML;
- tự sở hữu mọi chính sách thuế/khuyến mại;
- có nhiều nhánh cho từng provider và database cụ thể.

Một use case điều phối vẫn có thể ngắn, rõ và dễ test dù gọi nhiều collaborator.

## 9. Kiểm thử trước–sau: bảo vệ cả policy lẫn boundary

Một refactoring tốt phải bảo vệ hai lớp hợp đồng:

1. **Hợp đồng nghiệp vụ:** cùng đầu vào hợp lệ cho kết quả pricing/đơn như mong đợi.
2. **Hợp đồng tích hợp:** use case gửi đúng request tới port; adapter ánh xạ đúng provider; lỗi và side effect được giữ.

### 9.1. Expected độc lập cho pricing

Theo giả định của bài:

- subtotal = 1.000.000 VND;
- tax rate = 1.000 basis points (10%);
- discount = 100.000 VND;
- thuế được tính trên subtotal;
- tax làm tròn xuống theo số nguyên;
- total = subtotal − discount + tax.

Kết quả mong đợi là:

| Trường | Expected |
| --- | ---: |
| subtotalVnd | 1.000.000 |
| taxVnd | 100.000 |
| discountVnd | 100.000 |
| totalVnd | 1.000.000 |

Đây là đặc tả minh họa, không phải quy tắc thuế phổ quát.

### 9.2. Test pricing policy độc lập

~~~typescript
describe("calculatePricing", () => {
  it("calculates a valid order price", () => {
    expect(calculatePricing({
      subtotalVnd: 1_000_000,
      taxRateBasisPoints: 1_000,
      discountVnd: 100_000
    })).toEqual({
      subtotalVnd: 1_000_000,
      taxVnd: 100_000,
      discountVnd: 100_000,
      totalVnd: 1_000_000
    });
  });

  it("rejects a negative subtotal", () => {
    expect(() => calculatePricing({
      subtotalVnd: -1,
      taxRateBasisPoints: 1_000,
      discountVnd: 0
    })).toThrow("INVALID_SUBTOTAL");
  });

  it("rejects a discount above subtotal", () => {
    expect(() => calculatePricing({
      subtotalVnd: 100,
      taxRateBasisPoints: 0,
      discountVnd: 101
    })).toThrow("INVALID_DISCOUNT");
  });
});
~~~

Test này không cần mock payment, database hoặc email. Đó là dấu hiệu policy được tách khỏi chi tiết kỹ thuật.

### 9.3. Test adapter mapping

~~~typescript
it("maps the application charge to the legacy SDK contract", async () => {
  const calls: Array<{
    account_ref: string;
    amount_minor: number;
    request_token: string;
  }> = [];

  const sdk: RawPaymentSdk = {
    createCharge: async input => {
      calls.push(input);
      return {
        state: "ok",
        charge_ref: "CHARGE-101"
      };
    }
  };

  const adapter = new LegacyPaymentAdapter(sdk);

  const result = await adapter.charge({
    accountRef: "ACCOUNT-1",
    amountVnd: 1_000_000,
    idempotencyKey: "ORDER-101"
  });

  expect(calls).toEqual([{
    account_ref: "ACCOUNT-1",
    amount_minor: 1_000_000,
    request_token: "ORDER-101"
  }]);

  expect(result).toEqual({
    chargeRef: "CHARGE-101"
  });
});
~~~

Test adapter xác nhận mapping và kết quả. Nó không chứng minh provider thật đã xử lý giao dịch đúng; cần contract/integration tests theo sandbox hoặc cơ chế provider được hỗ trợ.

### 9.4. Test từ chối thanh toán

~~~typescript
it("translates a provider decline", async () => {
  const sdk: RawPaymentSdk = {
    createCharge: async () => ({
      state: "declined",
      reason: "LIMIT_REACHED"
    })
  };

  const adapter = new LegacyPaymentAdapter(sdk);

  await expect(adapter.charge({
    accountRef: "ACCOUNT-1",
    amountVnd: 10_000,
    idempotencyKey: "ORDER-102"
  })).rejects.toThrow(
    "PAYMENT_DECLINED:LIMIT_REACHED"
  );
});
~~~

Không được chuyển trạng thái declined thành receipt thành công. Nếu hợp đồng ứng dụng cần biểu diễn Declined như một kết quả thay vì exception, hãy dùng Result type nhất quán; quan trọng là lỗi/decline có nghĩa rõ và caller xử lý đúng.

### 9.5. Test use case bằng fake ports

~~~typescript
it("orchestrates pricing, payment, persistence and receipt", async () => {
  const events: string[] = [];

  const pricing: PricingPolicy = {
    calculate: draft => {
      events.push("pricing");
      return calculatePricing({
        subtotalVnd: draft.subtotalVnd,
        taxRateBasisPoints: 1_000,
        discountVnd: 0
      });
    }
  };

  const payment: PaymentPort = {
    charge: async request => {
      events.push("payment:" + request.amountVnd);
      return { chargeRef: "CHARGE-201" };
    }
  };

  const orders: OrderRepository = {
    save: async order => {
      events.push("save:" + order.orderId);
    }
  };

  const notifier: ReceiptNotifier = {
    sendReceipt: async message => {
      events.push("receipt:" + message.orderId);
    }
  };

  const useCase = new PlaceOrder(
    pricing,
    payment,
    orders,
    notifier
  );

  const result = await useCase.execute({
    orderId: "ORDER-201",
    customerEmail: "customer@example.test",
    paymentAccountRef: "ACCOUNT-201",
    subtotalVnd: 100_000
  }, "IDEMPOTENCY-201");

  expect(result.totalVnd).toBe(110_000);
  expect(events).toEqual([
    "pricing",
    "payment:110000",
    "save:ORDER-201",
    "receipt:ORDER-201"
  ]);
});
~~~

Đây là test điều phối theo giả định của bài. Nó chứng minh thứ tự gọi các port, nhưng không chứng minh transaction phân tán giữa payment và database.

### 9.6. Xác định side effect khi một bước thất bại

Nếu payment thành công nhưng repository.save thất bại, use case trên ném lỗi sau khi tiền đã được charge. Đây là rủi ro thực tế cần có workflow xử lý như:

- payment authorization/capture theo hai giai đoạn nếu provider hỗ trợ;
- compensation/refund có idempotency;
- durable state machine/outbox;
- retry và reconciliation cho trạng thái không chắc chắn.

Không tự ý thêm những cơ chế này vào refactor chỉ để làm kiến trúc đẹp. Nhưng cũng không được tuyên bố use case an toàn giao dịch khi chưa có hợp đồng và test cho failure window.

### 9.7. Test thay provider không làm đổi policy

Khi thay LegacyPaymentAdapter bằng một PaymentPort implementation khác, test pricing vẫn phải cho cùng kết quả. Adapter mới cần vượt qua contract tests của PaymentPort; use case tests không nên phải biết field của provider mới.

Đây là bằng chứng trực tiếp cho mục tiêu cô lập chi tiết kỹ thuật khỏi quy tắc nghiệp vụ.
## 10. Khi nào không cần tạo port/adapter?

Ports and Adapters là công cụ, không phải nghĩa vụ tạo interface cho mọi dependency.

Một module nhỏ có thể chỉ có một hàm chuyển đổi, ít khả năng thay đổi và không cần test thay thế implementation. Nếu một wrapper chỉ gọi SDK một dòng, không cách ly contract hoặc không bảo vệ một boundary có ý nghĩa, có thể chưa cần port riêng.

Hãy cân nhắc:

- Provider có thực sự thay đổi hoặc có nguy cơ thay đổi không?
- Có cần test use case mà không gọi network/database không?
- Hợp đồng bên ngoài khác ngôn ngữ của ứng dụng đến mức cần dịch không?
- Nhiều use case có đang gọi trực tiếp cùng SDK và lặp mapping/error handling không?
- Ranh giới có được team hoặc module khác sở hữu độc lập không?
- Chi phí interface/adapter có thấp hơn chi phí coupling hiện tại không?

Nếu câu trả lời đều không, abstraction mới có thể là **Speculative Generality**. Có thể giữ code đơn giản và trích xuất khi có bằng chứng.

## 11. Các chỉ số và bằng chứng chẩn đoán

| Tín hiệu | Cách thu thập | Giới hạn |
| --- | --- | --- |
| Số nhóm yêu cầu làm một class phải sửa | Phân loại commit/diff theo policy, provider, schema, UI | Một workflow có thể chính đáng thay đổi vì một yêu cầu xuyên tầng |
| Số import SDK trong domain/use case | Dependency graph hoặc tìm import | Một dependency không tự chứng minh smell |
| Số nơi map cùng provider response | Tìm field/error handling trùng lặp | Có thể là adapter riêng theo hợp đồng thực |
| Số file bị sửa khi provider đổi | Theo dõi một thay đổi provider thực hoặc mô phỏng | Một migration lớn có thể cần thay đổi có chủ đích |
| Số test phải mock hạ tầng để kiểm tra pricing | Quan sát test setup | Mock nhiều chưa chắc xấu nếu policy thật phụ thuộc dữ liệu ngoài |
| Số nhóm owner/code review khác nhau | CODEOWNERS, ownership và lịch sử review | Team boundary không luôn trùng module boundary |
| Số class chỉ forward | Tìm method chuyển tiếp và contract | Wrapper mỏng có thể giữ API công khai |
| Churn của module theo nhóm thay đổi | Lịch sử version control | Correlation không tự chứng minh nguyên nhân |

Không có ngưỡng “một class có ba dependency là Divergent Change”. Dùng dữ liệu để đặt giả thuyết rồi kiểm tra nguyên nhân thay đổi, hợp đồng và caller.

## 12. Những cách refactor sai thường gặp

### 12.1. Tách mỗi method thành một class

Điều này có thể tạo nhiều Middle Man, làm caller phải đi qua nhiều object mà không cô lập thêm một lý do thay đổi nào.

### 12.2. Tạo interface cho mọi SDK dù không có boundary

Một interface trùng chữ ký SDK, không dịch ngữ nghĩa và chỉ có một consumer có thể không thêm giá trị. Hãy xác định hợp đồng ứng dụng cần ổn định điều gì trước.

### 12.3. Đưa toàn bộ quy tắc vào adapter

Adapter nên dịch giao thức. Nếu adapter tự quyết định discount, eligibility, tax và workflow, nó trở thành một service nghiệp vụ lớn gắn với provider.

### 12.4. Đưa mọi chi tiết kỹ thuật vào một InfrastructureManager

Một manager gom SQL, email, payment và file storage vẫn có nhiều lý do thay đổi. Đổi tên lớp không giải quyết trách nhiệm.

### 12.5. Tách policy thành class nhưng vẫn phụ thuộc SDK

TaxPolicy gọi trực tiếp payment SDK hoặc đọc SQL để quyết định thuế sẽ làm mất lợi ích cô lập. Policy nên nhận dữ kiện đã được cung cấp qua hợp đồng phù hợp.

### 12.6. Dùng service locator che dependency

Lấy PaymentSdk/SqlClient từ global container bên trong OrderService không làm coupling biến mất. Nó chỉ làm dependency khó nhìn và khó test hơn.

### 12.7. Tách validation sai vòng đời

Chuyển validation từ lúc publish về constructor có thể cấm draft hợp lệ. Phải xác định các trạng thái và thời điểm kiểm tra theo nghiệp vụ.

### 12.8. Tạo abstraction trước khi biết ai sở hữu

Nếu team thuế và team checkout cùng sửa một policy vì chưa rõ owner, tạo thêm interface không tự giải quyết quyền sở hữu. Cần thống nhất contract và module owner.

### 12.9. Giữ workflow quá mỏng rồi rải điều phối

Nếu PlaceOrder chỉ gọi từng helper nhưng caller phải tự biết thứ tự thanh toán/lưu/thông báo, orchestration bị phân tán. Hãy giữ workflow ở application use case.

### 12.10. Gộp lỗi nghiệp vụ và lỗi kỹ thuật

Payment declined, timeout, invalid request và DB conflict không phải cùng một lỗi. Adapter có thể dịch lỗi provider, nhưng không nên làm mất thông tin cần thiết để use case quyết định retry, compensate hoặc báo caller.

## 13. Các code smell liên quan

| Code smell | Mối quan hệ với Divergent Change |
| --- | --- |
| **Shotgun Surgery** | Một policy bị lặp ở nhiều module; một thay đổi lại buộc sửa nhiều nơi. |
| **Large Class** | Một class có thể gom nhiều trách nhiệm và nhiều nhóm lý do thay đổi. |
| **Feature Envy** | Một method trong use case đọc nhiều dữ liệu của collaborator rồi tự thực hiện policy thuộc collaborator đó. |
| **Duplicate Code** | Mapping provider hoặc công thức chính sách bị copy ở nhiều caller. |
| **Middle Man** | Tách quá nhiều class chỉ forwarding có thể thay smell cũ bằng wrapper thừa. |
| **Misplaced Behavior** | Logic nghiệp vụ bị đặt trong adapter hoặc chi tiết kỹ thuật bị đặt trong domain. |
| **Primitive Obsession** | Các giá trị tiền, mã tài khoản, tỷ lệ thuế dùng primitive không thể hiện đơn vị/invariant. |
| **Data Clumps** | Một nhóm tham số pricing/payment luôn đi cùng nhau có thể cần một value object hoặc request type. |
| **Speculative Generality** | Tạo nhiều port/adapter/policy chưa có consumer hay thay đổi độc lập được xác nhận. |

Các smell có thể xuất hiện cùng nhau. Đừng refactor tất cả chỉ vì một class có nhiều dependency; chọn nguyên nhân thay đổi có bằng chứng làm điểm bắt đầu.

## 14. Quy trình refactoring an toàn

### Bước 1 — Chọn một thay đổi đại diện

Ví dụ: “thay nhà cung cấp thanh toán”. Ghi các file đang bị sửa và lý do của từng file.

### Bước 2 — Phân loại các đoạn code theo nguyên nhân

Đánh dấu phần thuộc pricing, payment integration, persistence, notification và workflow. Không phân loại chỉ theo tên method; xem dữ liệu và chính sách mà đoạn code sở hữu.

### Bước 3 — Xác định hợp đồng của use case

Ghi rõ input, output, lỗi, thứ tự side effect, trạng thái khi payment thành công nhưng save thất bại, và hành vi retry. Đây là nền tảng để giữ workflow trong lúc tách adapter.

### Bước 4 — Viết characterization tests

Bảo vệ kết quả hiện tại cho input hợp lệ, mã lỗi được công bố, request gửi provider, mapping DB và notification. Tách bug cũ khỏi hành vi cần giữ.

### Bước 5 — Tách một ranh giới có bằng chứng

Nếu provider leak vào use case, tạo PaymentPort và adapter. Nếu SQL leak, tách repository. Không cần đồng thời tách mọi phần còn lại.

### Bước 6 — Di chuyển policy thuần

Đưa công thức pricing và validation có cùng owner vào module miền/policy. Xác nhận rounding, currency và vòng đời draft trước khi thay thời điểm validation.

### Bước 7 — Giữ workflow ở application use case

PlaceOrder điều phối các bước theo hợp đồng. Nó không phải nơi triển khai SQL, HTTP, SDK hoặc template.

### Bước 8 — Chuyển caller và composition root

Thay implementation cụ thể trong composition root, giữ use case phụ thuộc port. Kiểm tra mọi đường khởi tạo để không có caller bypass adapter/policy cần thiết.

### Bước 9 — Chạy test theo boundary

Unit test policy, contract test port/adapter, test use case bằng fake và integration test cho DB/payment/notification theo rủi ro. Kiểm tra lỗi, thứ tự side effect và failure window.

### Bước 10 — Đánh giá lại thay đổi đại diện

Mô phỏng thay provider: có còn phải sửa pricing không? Mô phỏng đổi thuế: có còn phải sửa SQL adapter không? Nếu hai thay đổi được cách ly mà workflow vẫn rõ, refactoring đã có lợi ích.

## 15. Tương thích, migration và side effect

### 15.1. Public API

Nếu OrderService là API công khai được consumer ngoài dùng, đổi constructor hoặc tách thành PlaceOrder có thể là breaking change. Cần kiểm tra consumer, version, wrapper chuyển tiếp hoặc deprecation. Không dựa duy nhất vào tìm kiếm references nội bộ.

### 15.2. Schema và dữ liệu cũ

Tách repository không tự migration SQL schema. Nếu tên cột, kiểu dữ liệu hoặc cách lưu tiền thay đổi, cần migration và test đọc/ghi dữ liệu cũ. Adapter nên chịu mapping giữa model ứng dụng và schema thực.

### 15.3. Payment thành công, persistence thất bại

Đây là failure window quan trọng. Một use case gọi tuần tự payment rồi database không tạo thành transaction phân tán. Cần xác định cơ chế reconciliation, compensation, authorization/capture hoặc state machine theo năng lực provider.

### 15.4. Notification thất bại sau khi lưu đơn

Nếu gửi email lỗi sau khi đơn đã lưu, retry toàn bộ use case có thể charge lần nữa. Có thể dùng outbox hoặc một workflow thông báo độc lập với idempotency riêng. Đây là thay đổi consistency cần đặc tả và test, không chỉ là việc di chuyển MailSdk sang adapter.

### 15.5. Idempotency không phải bảo đảm tự động

Một chuỗi key được gửi tới provider chỉ có tác dụng nếu provider thực sự cam kết semantics đó, key scope và thời gian lưu. Database và notification cũng cần chính sách riêng nếu muốn chống lặp. Không dùng tên biến idempotencyKey làm bằng chứng exactly-once.

### 15.6. Thay đổi chính sách không phải refactoring thuần

Nếu tax formula đổi, discount được tính sau tax hoặc thời điểm gửi receipt thay đổi, đó là thay đổi nghiệp vụ. Tách nó khỏi việc đổi provider giúp reviewer nhìn rõ hai loại thay đổi và test độc lập.

## 16. Bài tập tình huống

### Bài A — Một class sửa vì bốn loại yêu cầu

OrderService có công thức thuế, SQL INSERT, payment SDK mapping và email HTML.

**Hướng phân tích:** Phân loại từng lý do thay đổi. Giữ workflow ở PlaceOrder, cô lập payment/repository/notifier qua port phù hợp, tách pricing policy. Không tạo một class cho từng dòng nếu các hàm cùng owner.

### Bài B — Một thay đổi thuế sửa mười module

Checkout, Invoice, Subscription và AdminReport đều copy cùng công thức tax.

**Hướng phân tích:** Đây thiên về Shotgun Surgery/Duplicate Code. Tập trung quy tắc thuế vào một owner có contract, chuyển caller và test các trường hợp dùng chung/khác biệt. Không chỉ tách OrderService.

### Bài C — Use case có nhiều dependency

PlaceOrder nhận PricingPolicy, PaymentPort, OrderRepository và ReceiptNotifier, nhưng chỉ điều phối thứ tự gọi và xử lý kết quả.

**Hướng phân tích:** Nhiều dependency không tự là Divergent Change. Workflow có một lý do thay đổi; các policy và adapter có boundary rõ.

### Bài D — Tạo một interface trùng SDK

PaymentPort có chữ ký và kiểu dữ liệu giống hệt SDK, chỉ chuyển tiếp, không có consumer khác hoặc boundary.

**Hướng phân tích:** Kiểm tra giá trị thực. Nếu interface không ổn định hóa contract, không dịch lỗi và không giúp test, có thể chưa cần. Đừng tạo abstraction theo phong trào.

### Bài E — Provider đổi response

Provider chuyển từ state=ok/declined sang status=accepted/rejected. Use case hiện phải đổi nhiều nhánh.

**Hướng phân tích:** Tách mapping provider response vào adapter và giữ một kết quả nội bộ. Contract test adapter bảo vệ mapping; use case test không phụ thuộc field provider.

### Bài F — TaxPolicy gọi SQL trực tiếp

Một TaxPolicy query bảng thuế trong method calculate() và tự biết SQL schema.

**Hướng phân tích:** Policy có thể cần dữ liệu cấu hình, nhưng không nhất thiết phải biết SQL. Cung cấp tax rules đã tải qua port/repository hoặc thiết kế policy với input rõ. Đừng biến adapter thành owner của quy tắc tính thuế.

### Bài G — Email template đổi theo locale

OrderService chứa nhiều if locale để tạo HTML, subject và nội dung.

**Hướng phân tích:** Tách presentation/template hoặc notification adapter. Xác định ai chọn locale và dữ liệu được phép hiển thị. Không đưa HTML vào domain entity.

### Bài H — Tách quá nhiều service

Team tạo TaxCalculator, DiscountCalculator, TotalCalculator, PaymentManager, RepositoryManager và EmailManager, tất cả chỉ delegate.

**Hướng phân tích:** Refactor đã tạo Middle Man. Gộp những hàm cùng owner vào module/policy phù hợp, giữ port chỉ nơi có contract/boundary thật.

### Bài I — Payment thành công, DB thất bại

Sau khi tách adapter, test use case vẫn xanh với happy path nhưng không test tình huống save lỗi sau charge.

**Hướng phân tích:** Chưa bảo vệ failure window. Đặc tả compensation/reconciliation hoặc state machine và viết integration tests. Không tuyên bố giao dịch an toàn chỉ vì adapter đã tách.

### Bài J — Draft chưa hợp lệ

Ứng dụng cho lưu draft chưa có tax rate cuối cùng. Refactor chuyển mọi validation vào constructor và từ chối draft.

**Hướng phân tích:** Đã đổi vòng đời. Phân biệt DraftOrder và ReadyToPlaceOrder hoặc đặt validation ở bước chuyển trạng thái/publish. Không coi mọi dữ liệu chưa hoàn chỉnh là invalid ở mọi pha.

### Bài K — Một adapter có nhiều policy nghiệp vụ

PaymentAdapter tự quyết định người dùng có được trả góp, mức discount và có được miễn thuế.

**Hướng phân tích:** Adapter đã gánh policy không thuộc giao thức provider. Tách eligibility/pricing thành policy có owner; adapter chỉ chuyển hợp đồng và lỗi provider.

### Bài L — Một module thay đổi nhiều lần vì một owner duy nhất

PlaceOrder thay đổi thường xuyên khi thứ tự workflow, điều kiện đặt đơn và kết quả use case thay đổi; các thay đổi đều đến từ cùng nhóm nghiệp vụ.

**Hướng phân tích:** Không tự gọi Divergent Change. Có thể đó là một use case có trách nhiệm rõ. Chỉ tách khi có các lý do thay đổi độc lập và lợi ích cách ly thực.

## 17. Checklist code review

Trước khi refactor một module bị nghi Divergent Change, hãy hỏi:

- **Nguyên nhân:** những nhóm yêu cầu độc lập nào khiến module phải sửa?
- **Owner:** ai sở hữu từng policy và từng hợp đồng kỹ thuật?
- **Workflow:** class có đang điều phối một use case thống nhất hay tự triển khai mọi chi tiết?
- **Boundary:** SDK, SQL, HTTP, email và serialization có rò vào domain/use case không?
- **Policy:** thuế, discount và eligibility có cùng owner hay cần tách?
- **Abstraction:** port/adapter mới có cách ly thay đổi thật hay chỉ forward?
- **Test:** có unit test policy, contract test adapter và test workflow không?
- **Failure:** payment/save/notification thất bại ở từng thời điểm có trạng thái và cách khôi phục rõ không?
- **Compatibility:** API công khai, schema, consumer ngoài và dữ liệu cũ có cần migration?
- **Evidence:** lịch sử diff có chứng minh các thay đổi độc lập cùng chạm một class không?
- **Kết quả:** thay provider có còn sửa pricing? Thay policy có còn sửa SQL?
- **Chi phí:** có tạo thêm Middle Man, Large Class hoặc abstraction chưa cần không?

Một nhận xét pull request có thể viết:

> **Dấu hiệu:** OrderService vừa tính giá, vừa map Payment SDK, viết SQL và dựng email HTML.  
> **Bằng chứng:** thay provider làm sửa workflow; thay schema DB làm sửa cùng class; policy pricing cần test nhưng phải mock SDK.  
> **Đề xuất:** tách PaymentPort/adapter và OrderRepository/adapter; giữ PlaceOrder làm workflow; đưa pricing thuần vào policy có owner. Tách notifier chỉ khi contract và vòng đời thông báo cần độc lập.  
> **Kiểm chứng:** test expected pricing, adapter mapping/decline, thứ tự use case và các failure window.  
> **Giới hạn:** thay đổi transaction, retry và idempotency cần đặc tả riêng; không tuyên bố được bảo đảm chỉ nhờ port.  
> **Tiêu chí:** đổi provider không sửa pricing; đổi tax policy không sửa SQL; workflow vẫn điều phối đúng hợp đồng.

## Kết luận

**Divergent Change** xuất hiện khi một module phải sửa vì nhiều loại yêu cầu độc lập, khiến trách nhiệm và chi phí thay đổi bị dồn vào cùng một nơi. Cần phân biệt nó với **Shotgun Surgery**, nơi một quy tắc bị phân tán và một thay đổi phải chạm nhiều module. Hai smell có thể cùng tồn tại nhưng cần bằng chứng và cách xử lý khác nhau.

Hãy xác định **ai sở hữu quy tắc, đâu là hợp đồng ứng dụng và đâu là chi tiết triển khai**. Dùng hàm thuần hoặc policy cho logic nghiệp vụ có thể kiểm thử độc lập; dùng port/adapter để cô lập SDK, database và dịch vụ ngoài khi chúng có vòng đời thay đổi riêng; giữ application use case chịu trách nhiệm điều phối. Không tạo interface hay class chỉ để tăng số abstraction.

**Refactoring có giá trị khi thay đổi provider không kéo theo sửa quy tắc nghiệp vụ, thay đổi chính sách không buộc sửa adapter, workflow vẫn giữ đúng thứ tự và lỗi, và mỗi module có lý do thay đổi đủ rõ để kiểm thử.**



