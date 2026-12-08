# Tìm các nhóm trách nhiệm có nhịp và lý do thay đổi khác nhau

**Divergent Change** (thay đổi phân kỳ) là code smell xuất hiện khi **một lớp hoặc module thường xuyên phải sửa vì nhiều lý do không liên quan**. Ví dụ, cùng một `OrderService` vừa đổi khi bộ phận Marketing điều chỉnh khuyến mãi, vừa đổi khi Pháp chế thay quy tắc thuế, vừa đổi khi Tài chính đổi mẫu hóa đơn, vừa đổi khi Chăm sóc khách hàng thay nội dung email. Những nhóm thay đổi ấy có **chủ thể quyết định, kiến thức và nhịp thay đổi khác nhau**, nhưng đang bị buộc vào một nơi.

Điều này làm tăng rủi ro: một thay đổi nhỏ có thể gây hồi quy ở chức năng không liên quan; người sửa phải hiểu quá nhiều chính sách; merge conflict dễ xảy ra; test một quy tắc thường phải dựng cả hệ thống. Cách xử lý có thể là **Extract Class**, **Move Method**, **Extract Function** hoặc tách policy/adapter theo trách nhiệm. Nhưng không nên chia class chỉ theo số method, theo phòng ban một cách máy móc, hoặc biến mỗi dòng code thành một service.

Trong chương **Nhiều lý do thay đổi** của học phần Code Smell, bài này giúp phân tích **ai yêu cầu thay đổi, tri thức nào đang được sửa và thành phần nào thật sự sở hữu tri thức ấy**. Chủ đề liên quan đến Shotgun Surgery nhưng khác hướng quan sát: Divergent Change hỏi *một lớp đổi vì nhiều lý do khác nhau*; Shotgun Surgery hỏi *một lý do thay đổi buộc sửa nhiều nơi*. Cả hai phải được xác minh bằng ngữ cảnh, lịch sử thay đổi và test.

Sau bài học, bạn có thể:

- Nhận diện một class có nhiều **nhóm lý do thay đổi độc lập** thay vì chỉ nhìn class dài hay nhiều method.
- Phân tích lịch sử issue/commit/PR để tìm **change vectors** và xác định nhóm trách nhiệm.
- Phân biệt **tách theo lý do thay đổi** với **phân tầng phối hợp hợp lý** trong một use case.
- Tách logic khuyến mãi, thuế, trình bày hóa đơn và thông báo khỏi một service ôm đồm bằng ví dụ TypeScript trước/sau.
- Bảo vệ kết quả bằng characterization tests, test từng policy, contract test và integration test ở đúng ranh giới.
- Đánh giá tác động bằng coupling, change dispersion, test setup và số lý do phải sửa; không dùng số file hoặc số dòng làm kết luận duy nhất.

## 1. Divergent Change là gì?

Hãy tưởng tượng một lớp `OrderService` đang làm tất cả:

```ts
class OrderService {
  calculatePromotion(order: OrderInput): number { /* ... */ }
  calculateTax(order: OrderInput): number { /* ... */ }
  renderInvoice(order: OrderInput): string { /* ... */ }
  sendConfirmation(order: OrderInput): Promise<void> { /* ... */ }
}
```

Nhìn riêng từng method, mỗi method có thể ngắn và dễ đọc. Nhưng khi:

- Marketing đổi cách áp dụng mã khuyến mãi;
- Pháp chế đổi cách làm tròn thuế;
- Tài chính đổi bố cục hóa đơn;
- Chăm sóc khách hàng đổi nội dung hoặc nhà cung cấp email;

thì **cùng một lớp** phải được mở và sửa vì bốn nhóm lý do khác nhau. Đó là tín hiệu của Divergent Change.

Điểm quan trọng không phải “một lớp có bốn method”. Một lớp có nhiều method vẫn có thể rất cohesive nếu chúng cùng phục vụ **một trách nhiệm và một lý do thay đổi**. Ngược lại, một lớp chỉ có hai method cũng có thể phân kỳ nếu hai method thay đổi theo hai chính sách độc lập.

### Ba câu hỏi chẩn đoán

1. **Ai là người yêu cầu thay đổi?** Marketing, Kế toán, Pháp chế, vận hành, bảo mật hay người sở hữu use case?
2. **Tri thức nào đang đổi?** Công thức chiết khấu, thuế, định dạng tài liệu, giao thức gửi, hay thứ tự workflow?
3. **Tại sao các tri thức ấy cùng nằm trong một lớp?** Chúng có chung dữ liệu và invariant, hay chỉ tình cờ được gọi trong cùng một quy trình?

Nếu câu trả lời thường xuyên chỉ tới **nhiều nhóm chính sách độc lập**, lớp đó có thể đang có nhiều lý do thay đổi. Nếu các thay đổi luôn đi cùng nhau vì cùng một invariant, việc tách có thể không mang lại lợi ích.

## 2. Phân biệt Divergent Change với Shotgun Surgery và phối hợp hợp lý

Hai smell thường bị nhầm vì đều có thể khiến một yêu cầu chạm nhiều file.

| Góc nhìn | Divergent Change | Shotgun Surgery |
| --- | --- | --- |
| Điểm bắt đầu | Một lớp/module | Một lý do thay đổi |
| Câu hỏi | Lớp này đổi vì nhiều nhóm nguyên nhân nào? | Cùng một quyết định bị phân tán ở bao nhiêu nơi? |
| Ví dụ | `OrderService` đổi vì khuyến mãi, thuế, hóa đơn, email | Đổi thời hạn hủy phải sửa predicate ở UI, support và command |
| Rủi ro | Một lớp có nhiều lý do sửa, coupling giữa chính sách | Một quy tắc có nhiều nguồn sự thật |
| Hướng xử lý | Tách nhóm trách nhiệm có lý do thay đổi riêng | Tập trung tri thức chung vào owner phù hợp |

### Một use case sửa nhiều tầng không tự là Divergent Change

Khi tạo hóa đơn, ứng dụng có thể cần:

1. API xác thực request và actor.
2. Pricing policy tính giá trị.
3. Tax policy tính thuế.
4. Repository lưu dữ liệu và revision.
5. Renderer tạo nội dung hóa đơn.
6. Notification adapter gửi thông báo.

Đó là **các trách nhiệm khác nhau phối hợp trong một use case**. Việc sửa từng thành phần khi yêu cầu thay đổi tương ứng có thể đúng kiến trúc. Divergent Change xuất hiện khi, chẳng hạn, một `OrderService` chứa luôn công thức thuế, HTML/PDF layout và payload email, khiến các nhóm thay đổi độc lập phải sửa chung một nơi.

### Một lớp nhiều method cũng chưa đủ bằng chứng

| Quan sát | Có thể là | Cần kiểm chứng |
| --- | --- | --- |
| Một class có 30 method | Large Class, hoặc API domain phong phú | Cohesion và lý do thay đổi |
| Một class thay đổi 4 lần trong một tuần | Hoạt động sản phẩm bình thường | Các lần sửa có thuộc 4 nhóm chính sách khác nhau không |
| Một PR sửa 12 file | Một use case nhiều tầng | Các file có sao chép cùng quyết định hay thực hiện trách nhiệm khác nhau |
| Nhiều method dùng chung một aggregate | Cohesion có thể cao | Chúng có bảo vệ cùng invariant không |
| Một class có nhiều dependency | Có thể có nhiều trách nhiệm | Dependency có cùng phục vụ một workflow hợp lý không |
| Các nhóm khác nhau cùng sửa một class | Dấu hiệu mạnh | Có phải do ownership/team boundary hay thực sự do trách nhiệm bị trộn |

**Không dùng số dòng, số method hoặc số dependency làm ngưỡng tự động.** Chúng có thể giúp ưu tiên nơi đọc, nhưng không thay thế việc xác định lý do thay đổi.

## 3. Hợp đồng ví dụ: báo giá, thuế, hóa đơn và xác nhận đơn hàng

Ta xét một quy trình tạo xác nhận đơn hàng đơn giản. Một service cũ vừa tính giá, tính thuế, dựng hóa đơn và gửi email. Bốn nhóm chính sách có nhịp thay đổi khác nhau.

Các quy tắc **chỉ dành cho ví dụ**:

1. `id` không rỗng sau `trim()`; `subtotalVnd` là số nguyên an toàn không âm, đơn vị đồng VND, tối đa `1_000_000_000_000`.
2. Mã khuyến mãi có thể là `null` hoặc `"SAVE10"`. Với `SAVE10`, đơn từ 200.000 VND được giảm 10% trên tiền hàng, tối đa 100.000 VND. Đơn thấp hơn ngưỡng không được giảm; mã khác bị từ chối.
3. Thuế áp dụng trên **tiền hàng sau giảm giá**. `standard` là 10%, `reduced` là 5%. Thuế được làm tròn tới đồng VND gần nhất theo cách half-up: `floor((taxable × rate + 5000) / 10000)`.
4. `payableVnd = subtotalVnd - discountVnd + taxVnd`. Giá trị phải là số nguyên an toàn.
5. Hóa đơn dạng text có mã đơn, tiền hàng, giảm giá, thuế và tổng. Bố cục/nhãn có thể đổi độc lập với phép tính.
6. Email xác nhận có người nhận, subject và body chứa tổng tiền. Nội dung thông báo có thể đổi độc lập với chính sách giá và mẫu hóa đơn.
7. Nếu validation thất bại, không tạo email và không trả báo giá thành công.
8. Ví dụ chưa xử lý phí vận chuyển, thuế nhiều jurisdiction, ngoại tệ, hoàn tiền, hóa đơn điện tử pháp lý, retry email hoặc giao dịch thanh toán. Không suy rộng các quy tắc minh họa thành chính sách thuế thực tế.

### Các kiểu dữ liệu dùng xuyên suốt

```ts
type TaxCategory = "standard" | "reduced";

type OrderInput = Readonly<{
  id: string;
  subtotalVnd: number;
  promoCode: string | null;
  taxCategory: TaxCategory;
  customerName: string;
  customerEmail: string;
}>;

type NormalizedOrder = Readonly<{
  id: string;
  subtotalVnd: number;
  promoCode: string | null;
  taxCategory: TaxCategory;
  customerName: string;
  customerEmail: string;
}>;

type OrderQuote = Readonly<{
  orderId: string;
  subtotalVnd: number;
  discountVnd: number;
  taxableVnd: number;
  taxVnd: number;
  payableVnd: number;
  taxCategory: TaxCategory;
}>;

type PreparedConfirmation = Readonly<{
  quote: OrderQuote;
  invoiceText: string;
}>;

interface EmailGateway {
  send(
    to: string,
    subject: string,
    body: string
  ): Promise<void>;
}

function normalizeOrder(input: OrderInput): NormalizedOrder {
  const id = input.id.trim();
  const customerName = input.customerName.trim();
  const customerEmail = input.customerEmail.trim();

  if (!id) throw new Error("EMPTY_ORDER_ID");
  if (
    !Number.isSafeInteger(input.subtotalVnd) ||
    input.subtotalVnd < 0 ||
    input.subtotalVnd > 1_000_000_000_000
  ) {
    throw new Error("INVALID_SUBTOTAL");
  }
  if (input.promoCode !== null &&
      input.promoCode !== "SAVE10") {
    throw new Error("UNSUPPORTED_PROMO_CODE");
  }
  if (input.taxCategory !== "standard" &&
      input.taxCategory !== "reduced") {
    throw new Error("UNSUPPORTED_TAX_CATEGORY");
  }
  if (!customerName) throw new Error("EMPTY_CUSTOMER_NAME");
  if (!customerEmail.includes("@")) {
    throw new Error("INVALID_CUSTOMER_EMAIL");
  }

  return Object.freeze({
    id,
    subtotalVnd: input.subtotalVnd,
    promoCode: input.promoCode,
    taxCategory: input.taxCategory,
    customerName,
    customerEmail,
  });
}

function requireSafeNonNegativeVnd(value: number, code: string): void {
  if (!Number.isSafeInteger(value) || value < 0) {
    throw new Error(code);
  }
}
```

`normalizeOrder` giả định các trường đã có kiểu chuỗi/số ở mức TypeScript. Nếu dữ liệu đến từ JSON, HTTP hoặc message bên ngoài, parser tại boundary phải kiểm tra **runtime shape** trước khi gọi; ép kiểu `as OrderInput` không biến dữ liệu không tin cậy thành hợp lệ.

## 4. Trước refactoring: một OrderService có nhiều change vectors

`OrderServiceBefore` gom bốn nhóm việc vào một class:

```ts
class OrderServiceBefore {
  constructor(private readonly email: EmailGateway) {}

  async prepare(input: OrderInput): Promise<PreparedConfirmation> {
    const order = normalizeOrder(input);
    const quote = this.calculateQuote(order);
    const invoiceText = this.renderInvoice(order, quote);
    await this.sendConfirmation(order, quote);
    return Object.freeze({ quote, invoiceText });
  }

  private calculateQuote(order: NormalizedOrder): OrderQuote {
    // Chính sách khuyến mãi: thay đổi theo Marketing.
    let discountVnd = 0;
    if (order.promoCode === "SAVE10" &&
        order.subtotalVnd >= 200_000) {
      discountVnd = Math.min(
        Math.floor(order.subtotalVnd * 1_000 / 10_000),
        100_000
      );
    }

    const taxableVnd = order.subtotalVnd - discountVnd;

    // Chính sách thuế: thay đổi theo Pháp chế/Kế toán.
    const rateBasisPoints =
      order.taxCategory === "standard" ? 1_000 : 500;
    const taxProduct = taxableVnd * rateBasisPoints;
    if (!Number.isSafeInteger(taxProduct + 5_000)) {
      throw new Error("TAX_CALCULATION_OVERFLOW");
    }
    const taxVnd = Math.floor(
      (taxProduct + 5_000) / 10_000
    );

    const payableVnd = taxableVnd + taxVnd;
    requireSafeNonNegativeVnd(payableVnd, "AMOUNT_OVERFLOW");

    return Object.freeze({
      orderId: order.id,
      subtotalVnd: order.subtotalVnd,
      discountVnd,
      taxableVnd,
      taxVnd,
      payableVnd,
      taxCategory: order.taxCategory,
    });
  }

  private renderInvoice(
    order: NormalizedOrder,
    quote: OrderQuote
  ): string {
    // Bố cục hóa đơn: thay đổi theo Tài chính.
    return [
      "HÓA ĐƠN " + order.id,
      "Khách hàng: " + order.customerName,
      "Tiền hàng: " + quote.subtotalVnd + " VND",
      "Giảm giá: -" + quote.discountVnd + " VND",
      "Thuế: " + quote.taxVnd + " VND",
      "Tổng cộng: " + quote.payableVnd + " VND",
    ].join("\n");
  }

  private async sendConfirmation(
    order: NormalizedOrder,
    quote: OrderQuote
  ): Promise<void> {
    // Nội dung thông báo: thay đổi theo Chăm sóc khách hàng.
    const subject = "Xác nhận đơn hàng " + order.id;
    const body =
      "Chào " + order.customerName + ", đơn hàng của bạn đã được xác nhận. " +
      "Tổng thanh toán: " + quote.payableVnd + " VND.";
    await this.email.send(order.customerEmail, subject, body);
  }
}
```

Một kịch bản:

```ts
const orderExample: OrderInput = {
  id: " order-42 ",
  subtotalVnd: 250_000,
  promoCode: "SAVE10",
  taxCategory: "standard",
  customerName: " An ",
  customerEmail: "an@example.test",
};

// SAVE10: giảm 25.000 VND.
// Taxable: 225.000 VND.
// Thuế 10%: 22.500 VND.
// Tổng: 247.500 VND.
```

### Bốn lý do thay đổi đang cùng chạm một class

| Nhóm thay đổi | Ai/đâu quyết định? | Phần code bị sửa trong `OrderServiceBefore` |
| --- | --- | --- |
| Khuyến mãi | Marketing/Promotion owner | `calculateQuote`, điều kiện mã, ngưỡng và giới hạn |
| Thuế | Pháp chế/Kế toán | `calculateQuote`, rate và cách làm tròn |
| Hóa đơn | Tài chính/Accounting | `renderInvoice`, nhãn và thứ tự dòng |
| Thông báo | Customer Communications | `sendConfirmation`, subject/body và kênh gửi |

Hai chính sách giá nằm cùng `calculateQuote` còn có thể xung đột khi sửa. Một nhóm muốn đổi cách áp dụng giảm giá, nhóm khác muốn đổi cơ sở tính thuế; cả hai cùng phải mở một method dài. Đó là **một class có nhiều lý do thay đổi**, đồng thời có thể chứa Long Method nếu logic tích tụ thêm.

### Những vấn đề có thể phát sinh

- Một thay đổi định dạng hóa đơn có thể tạo merge conflict với thay đổi công thức thuế dù hai nhóm không làm cùng nghiệp vụ.
- Test `calculateQuote` có thể phải tạo cả `OrderServiceBefore` và fake `EmailGateway` dù không cần gửi email.
- Một sửa lỗi ở email có thể vô tình thay logic giá vì method dùng chung biến hoặc được refactor cùng lúc.
- Người bảo trì không biết hỏi owner nào khi cần đổi quy tắc, vì mọi thứ được đặt tên chung là `OrderService`.
- Tách quyền sở hữu trở nên khó khi các nhóm phát hành độc lập hoặc dùng chung module.

**Không kết luận từ một method private:** `calculateQuote` kết hợp khuyến mãi và thuế có thể là một phần của cùng trách nhiệm pricing trong một hệ thống nhỏ. Cần bằng chứng rằng hai nhóm này **thực sự thay đổi độc lập** và có thể có owner/test riêng trước khi tách thành nhiều class.

## 5. Sau refactoring: tách theo nhóm trách nhiệm và giữ workflow

Ta chia logic thành các thành phần nhỏ có hợp đồng cụ thể:

1. `PromotionPolicy` sở hữu quy tắc giảm giá.
2. `TaxPolicy` sở hữu tỷ lệ và cách làm tròn thuế.
3. `OrderPricingService` kết hợp giảm giá và thuế để tạo báo giá.
4. `InvoiceRenderer` sở hữu cách trình bày hóa đơn.
5. `OrderConfirmationNotifier` sở hữu nội dung và việc gửi xác nhận.
6. `OrderConfirmationWorkflow` điều phối các bước cho use case.

### 5.1. PromotionPolicy

```ts
class PromotionPolicy {
  discountVnd(order: NormalizedOrder): number {
    requireSafeNonNegativeVnd(
      order.subtotalVnd,
      "INVALID_SUBTOTAL"
    );

    if (order.promoCode === null) return 0;
    if (order.promoCode !== "SAVE10") {
      throw new Error("UNSUPPORTED_PROMO_CODE");
    }
    if (order.subtotalVnd < 200_000) return 0;

    const rawDiscount = Math.floor(
      order.subtotalVnd * 1_000 / 10_000
    );
    return Math.min(rawDiscount, 100_000);
  }
}
```

Nếu Marketing thêm mã `SAVE15`, đổi ngưỡng hoặc giới hạn, nhóm sở hữu promotion sửa policy và test tương ứng. Không cần sửa renderer hóa đơn chỉ vì dòng giảm giá được hiển thị; renderer vẫn nhận **một quote đã tính xong**.

### 5.2. TaxPolicy

```ts
class TaxPolicy {
  taxVnd(
    taxableVnd: number,
    category: TaxCategory
  ): number {
    requireSafeNonNegativeVnd(
      taxableVnd,
      "INVALID_TAXABLE_AMOUNT"
    );

    const rateBasisPoints =
      category === "standard" ? 1_000 :
      category === "reduced" ? 500 :
      (() => { throw new Error("UNSUPPORTED_TAX_CATEGORY"); })();

    const product = taxableVnd * rateBasisPoints;
    if (!Number.isSafeInteger(product + 5_000)) {
      throw new Error("TAX_CALCULATION_OVERFLOW");
    }
    return Math.floor((product + 5_000) / 10_000);
  }
}
```

Nếu thuế đổi theo jurisdiction, thời điểm có hiệu lực hoặc loại hàng, policy có thể cần thêm dữ liệu và version hợp đồng. **Không nhét logic thuế mới vào promotion chỉ vì hai phép tính cùng nằm trong báo giá.**

### 5.3. OrderPricingService kết hợp hai policy

```ts
class OrderPricingService {
  constructor(
    private readonly promotion: PromotionPolicy,
    private readonly tax: TaxPolicy
  ) {}

  quote(order: NormalizedOrder): OrderQuote {
    const discountVnd = this.promotion.discountVnd(order);
    const taxableVnd = order.subtotalVnd - discountVnd;
    requireSafeNonNegativeVnd(taxableVnd, "INVALID_TAXABLE_AMOUNT");

    const taxVnd = this.tax.taxVnd(
      taxableVnd,
      order.taxCategory
    );
    const payableVnd = taxableVnd + taxVnd;
    requireSafeNonNegativeVnd(payableVnd, "AMOUNT_OVERFLOW");

    return Object.freeze({
      orderId: order.id,
      subtotalVnd: order.subtotalVnd,
      discountVnd,
      taxableVnd,
      taxVnd,
      payableVnd,
      taxCategory: order.taxCategory,
    });
  }
}
```

`OrderPricingService` vẫn có một lý do thay đổi riêng: **cách phối hợp các thành phần của báo giá**. Ví dụ nếu sản phẩm thay đổi thứ tự tính thuế so với giảm giá, đây là quy tắc composition của pricing, không phải thay đổi bố cục hóa đơn. Việc giữ class này hợp lý nếu phép kết hợp có ý nghĩa domain; nếu chỉ là một phép cộng tầm thường, có thể dùng function thuần.

### 5.4. InvoiceRenderer

```ts
class InvoiceRenderer {
  render(
    order: NormalizedOrder,
    quote: OrderQuote
  ): string {
    return [
      "HÓA ĐƠN " + order.id,
      "Khách hàng: " + order.customerName,
      "Tiền hàng: " + quote.subtotalVnd + " VND",
      "Giảm giá: -" + quote.discountVnd + " VND",
      "Thuế: " + quote.taxVnd + " VND",
      "Tổng cộng: " + quote.payableVnd + " VND",
    ].join("\n");
  }
}
```

Nếu Tài chính đổi nhãn, thứ tự dòng hoặc format file, renderer thay đổi mà không cần mở `TaxPolicy`. Với hóa đơn điện tử có schema pháp lý, chữ ký số hoặc nhà cung cấp, renderer có thể cần một adapter/contract riêng; ví dụ text này chưa đại diện cho hóa đơn hợp pháp.

### 5.5. OrderConfirmationNotifier

```ts
class OrderConfirmationNotifier {
  constructor(private readonly email: EmailGateway) {}

  async send(
    order: NormalizedOrder,
    quote: OrderQuote
  ): Promise<void> {
    const subject = "Xác nhận đơn hàng " + order.id;
    const body =
      "Chào " + order.customerName + ", đơn hàng của bạn đã được xác nhận. " +
      "Tổng thanh toán: " + quote.payableVnd + " VND.";
    await this.email.send(order.customerEmail, subject, body);
  }
}
```

Nếu nội dung hoặc nhà cung cấp gửi thay đổi, component này là nơi phù hợp để xử lý. Nếu email trở thành tác vụ bất đồng bộ qua queue/outbox, application workflow và notification adapter có thể thay đổi hợp đồng riêng; không cần đưa queue SDK vào tax/promotion policy.

### 5.6. OrderConfirmationWorkflow điều phối

```ts
class OrderConfirmationWorkflow {
  constructor(
    private readonly pricing: OrderPricingService,
    private readonly invoice: InvoiceRenderer,
    private readonly notifier: OrderConfirmationNotifier
  ) {}

  async prepare(input: OrderInput): Promise<PreparedConfirmation> {
    const order = normalizeOrder(input);
    const quote = this.pricing.quote(order);
    const invoiceText = this.invoice.render(order, quote);
    await this.notifier.send(order, quote);
    return Object.freeze({ quote, invoiceText });
  }
}
```

Workflow vẫn biết **thứ tự phối hợp**: chuẩn hóa input, tạo quote, dựng invoice, gửi xác nhận. Nếu quy trình sản phẩm đổi thứ tự hoặc thêm bước, workflow có thể thay đổi; điều đó không khiến nó trở thành lớp phân kỳ nếu các bước điều phối vẫn thuộc **một use case**. Nó không tự tính tỷ lệ giảm giá, rate thuế hay viết template email.

### Sơ đồ trách nhiệm trước và sau

```mermaid
flowchart TB
  subgraph Before["Trước: OrderService có nhiều lý do thay đổi"]
    B["OrderServiceBefore"]
    B --> BP["Khuyến mãi"]
    B --> BT["Thuế"]
    B --> BI["Hóa đơn"]
    B --> BN["Thông báo"]
  end
  subgraph After["Sau: mỗi nhóm có owner"]
    W["OrderConfirmationWorkflow"]
    W --> PR["OrderPricingService"]
    PR --> PP["PromotionPolicy"]
    PR --> TP["TaxPolicy"]
    W --> IR["InvoiceRenderer"]
    W --> N["OrderConfirmationNotifier"]
    N --> E["EmailGateway"]
  end
```

Sơ đồ thể hiện việc tách **lý do thay đổi**, không có nghĩa phải tạo đúng sáu class trong mọi ứng dụng. Nếu promotion và tax do cùng một policy ổn định sở hữu trong hệ thống nhỏ, có thể giữ chung. Nếu renderer chỉ là một function thuần, không nhất thiết phải có object. Hãy giữ mức abstraction phù hợp với ranh giới và nhịp thay đổi thực tế.

## 6. Characterization tests: bảo toàn hợp đồng trước/sau

Trước khi tách, ta cần một bộ test xác nhận **đầu ra và side effect hiện tại**. Sau khi tách, chạy cùng các ca trên workflow mới. Test nên có kỳ vọng cụ thể theo đặc tả, không chỉ so sánh hai implementation với nhau vì cả hai có thể cùng sai.

### 6.1. Fake EmailGateway ghi nhận lời gọi

```ts
import { describe, expect, it } from "vitest";

type SentEmail = Readonly<{
  to: string;
  subject: string;
  body: string;
}>;

class RecordingEmailGateway implements EmailGateway {
  readonly sent: SentEmail[] = [];

  async send(
    to: string,
    subject: string,
    body: string
  ): Promise<void> {
    this.sent.push({ to, subject, body });
  }
}

function buildWorkflow(
  email: EmailGateway
): OrderConfirmationWorkflow {
  const pricing = new OrderPricingService(
    new PromotionPolicy(),
    new TaxPolicy()
  );
  return new OrderConfirmationWorkflow(
    pricing,
    new InvoiceRenderer(),
    new OrderConfirmationNotifier(email)
  );
}

const sampleOrder: OrderInput = {
  id: " order-42 ",
  subtotalVnd: 250_000,
  promoCode: "SAVE10",
  taxCategory: "standard",
  customerName: " An ",
  customerEmail: "an@example.test",
};

```

### 6.2. Chạy cùng contract test cho service cũ và workflow mới

```ts
type PrepareVariant = Readonly<{
  name: string;
  prepare(
    input: OrderInput,
    email: EmailGateway
  ): Promise<PreparedConfirmation>;
}>;

const prepareVariants: PrepareVariant[] = [
  {
    name: "trước: một OrderService",
    prepare: (input, email) =>
      new OrderServiceBefore(email).prepare(input),
  },
  {
    name: "sau: các policy và workflow riêng",
    prepare: (input, email) =>
      buildWorkflow(email).prepare(input),
  },
];

for (const variant of prepareVariants) {
  describe(variant.name, () => {
    it("giữ đúng báo giá, hóa đơn và email", async () => {
      const email = new RecordingEmailGateway();
      const result = await variant.prepare(sampleOrder, email);

      expect(result.quote).toEqual({
        orderId: "order-42",
        subtotalVnd: 250_000,
        discountVnd: 25_000,
        taxableVnd: 225_000,
        taxVnd: 22_500,
        payableVnd: 247_500,
        taxCategory: "standard",
      });

      expect(result.invoiceText).toBe([
        "HÓA ĐƠN order-42",
        "Khách hàng: An",
        "Tiền hàng: 250000 VND",
        "Giảm giá: -25000 VND",
        "Thuế: 22500 VND",
        "Tổng cộng: 247500 VND",
      ].join("\n"));

      expect(email.sent).toEqual([{
        to: "an@example.test",
        subject: "Xác nhận đơn hàng order-42",
        body:
          "Chào An, đơn hàng của bạn đã được xác nhận. " +
          "Tổng thanh toán: 247500 VND.",
      }]);
    });

    it("không gửi email khi validation thất bại", async () => {
      const email = new RecordingEmailGateway();
      await expect(variant.prepare({
        ...sampleOrder,
        subtotalVnd: -1,
      }, email)).rejects.toThrow("INVALID_SUBTOTAL");
      expect(email.sent).toEqual([]);
    });

    it("không gửi email khi mã khuyến mãi không được hỗ trợ", async () => {
      const email = new RecordingEmailGateway();
      await expect(variant.prepare({
        ...sampleOrder,
        promoCode: "UNKNOWN",
      }, email)).rejects.toThrow("UNSUPPORTED_PROMO_CODE");
      expect(email.sent).toEqual([]);
    });

    it("không biến lỗi gửi email thành báo thành công", async () => {
      const failure = new Error("EMAIL_PROVIDER_UNAVAILABLE");
      const email: EmailGateway = {
        async send() { throw failure; },
      };
      await expect(variant.prepare(sampleOrder, email))
        .rejects.toBe(failure);
    });
  });
}
```

Các test này bảo vệ **một hợp đồng use case**: quote, invoice text và email vẫn nhất quán sau khi tách. Chúng không có nghĩa mọi thay đổi ở email phải chạy lại test thuế ở cấp implementation; đó là lý do cần test từng component ở mức phù hợp bên cạnh contract của workflow.

### 6.3. Test riêng chính sách khuyến mãi

```ts
describe("PromotionPolicy", () => {
  const policy = new PromotionPolicy();

  it("không giảm khi không có mã", () => {
    expect(policy.discountVnd(
      normalizeOrder({ ...sampleOrder, promoCode: null })
    )).toBe(0);
  });

  it("chưa đạt ngưỡng thì không giảm", () => {
    expect(policy.discountVnd(
      normalizeOrder({
        ...sampleOrder,
        subtotalVnd: 199_999,
      })
    )).toBe(0);
  });

  it("đạt ngưỡng thì giảm 10 phần trăm", () => {
    expect(policy.discountVnd(
      normalizeOrder({
        ...sampleOrder,
        subtotalVnd: 200_000,
      })
    )).toBe(20_000);
  });

  it("không vượt mức giảm tối đa", () => {
    expect(policy.discountVnd(
      normalizeOrder({
        ...sampleOrder,
        subtotalVnd: 2_000_000,
      })
    )).toBe(100_000);
  });
});
```

Khi Marketing đổi mã, ngưỡng hoặc cap, nhóm test này cho biết **chính sách khuyến mãi** có thay đổi đúng. Không cần khởi tạo email gateway hoặc renderer để test.

### 6.4. Test riêng thuế và làm tròn

```ts
describe("TaxPolicy", () => {
  const policy = new TaxPolicy();

  it("tính 10 phần trăm cho nhóm standard", () => {
    expect(policy.taxVnd(225_000, "standard")).toBe(22_500);
  });

  it("tính 5 phần trăm cho nhóm reduced", () => {
    expect(policy.taxVnd(225_000, "reduced")).toBe(11_250);
  });

  it("làm tròn half-up tới đồng", () => {
    expect(policy.taxVnd(10_050, "standard")).toBe(1_005);
    expect(policy.taxVnd(10_055, "standard")).toBe(1_006);
  });

  it("từ chối taxable amount không hợp lệ", () => {
    for (const amount of [-1, 1.5, NaN, Infinity]) {
      expect(() => policy.taxVnd(amount, "standard"))
        .toThrow("INVALID_TAXABLE_AMOUNT");
    }
  });
});
```

Trong bài, cách làm tròn được **đặc tả rõ** để tránh hai nhóm cùng nghĩ “làm tròn bình thường” nhưng chọn hai cách khác nhau. Quy định thuế thực tế có thể phụ thuộc luật, loại giao dịch và đơn vị tiền; không áp dụng ví dụ 10%/5% làm hướng dẫn pháp lý.

### 6.5. Test renderer và notifier theo hợp đồng riêng

```ts
describe("InvoiceRenderer", () => {
  it("render đúng các dòng từ quote đã tính", () => {
    const order = normalizeOrder(sampleOrder);
    const quote = new OrderPricingService(
      new PromotionPolicy(),
      new TaxPolicy()
    ).quote(order);

    expect(new InvoiceRenderer().render(order, quote))
      .toContain("Tổng cộng: 247500 VND");
  });
});

describe("OrderConfirmationNotifier", () => {
  it("gửi đúng recipient và nội dung theo quote", async () => {
    const email = new RecordingEmailGateway();
    const order = normalizeOrder(sampleOrder);
    const quote = new OrderPricingService(
      new PromotionPolicy(),
      new TaxPolicy()
    ).quote(order);

    await new OrderConfirmationNotifier(email).send(order, quote);
    expect(email.sent[0].to).toBe("an@example.test");
    expect(email.sent[0].body).toContain("247500 VND");
  });
});
```

Những test này giúp nhóm Tài chính sửa bố cục hóa đơn mà không phải hiểu thuật toán giảm giá; nhóm thông báo sửa subject/body mà không phải khởi tạo tax policy. **Test boundary** vẫn cần để bảo đảm các thành phần được phối hợp đúng trong workflow.

## 7. Đọc lịch sử thay đổi để tìm change vectors

Một class không trở thành Divergent Change chỉ vì người review thấy “nhiều thứ”. Ta cần **bằng chứng về các lý do sửa đổi độc lập**. Lịch sử issue, pull request, commit, incident và ownership có thể giúp tìm những vector thay đổi.

### 7.1. Ví dụ change history giả định

| Yêu cầu/issue | Người sở hữu quyết định | Method bị sửa trong class cũ | Nhóm thay đổi |
| --- | --- | --- | --- |
| Marketing thêm mã SAVE10 | Promotion team | `calculateQuote` | Khuyến mãi |
| Pháp chế đổi cách làm tròn thuế | Tax/Legal | `calculateQuote` | Thuế |
| Tài chính yêu cầu thêm dòng thuế | Accounting | `renderInvoice` và đôi khi quote | Hóa đơn |
| Chăm sóc khách hàng đổi nội dung xác nhận | Customer Communications | `sendConfirmation` | Thông báo |
| Đổi thứ tự bước gửi xác nhận sau khi lưu | Product/Workflow owner | `prepare` | Điều phối use case |

Nếu các lần sửa này thường xuyên xảy ra độc lập, class cũ có **nhiều change vectors**. Sau khi tách, mỗi nhóm chính sách có thể thay đổi trong module riêng; workflow vẫn đổi khi trình tự use case thay đổi.

### 7.2. Cách đọc Git history có ý nghĩa

Khi xem một class nghi vấn:

1. Tìm các commit/PR sửa file trong một khoảng thời gian có ý nghĩa với vòng đời sản phẩm.
2. Đọc **mục đích của thay đổi**, không chỉ tên commit hoặc số dòng.
3. Nhóm thay đổi theo nguyên nhân: pricing, thuế, format, giao tiếp, persistence, security...
4. Xác định phần nào của class bị sửa ở mỗi nhóm và phần nào thường bị chạm cùng nhau.
5. Xem các thay đổi độc lập có gây conflict, hồi quy hoặc cần người hiểu nhiều miền để review không.
6. Kiểm tra xem các thay đổi có thực sự độc lập hay luôn đi cùng nhau vì một invariant chung.

Một thống kê co-change có thể cho thấy `OrderService.ts` thường xuất hiện trong commit về khuyến mãi, thuế và email. Nhưng nó **không tự chứng minh** cần tách class: file có thể là application workflow trung tâm được thay đổi hợp lý vì nhiều chức năng. Hãy xem **method/logic bị sửa** và lý do thực tế.

### 7.3. Change vector matrix

Ta có thể lập ma trận để so sánh:

| Phần code | Promotion change | Tax change | Invoice change | Email change | Workflow change |
| --- | :---: | :---: | :---: | :---: | :---: |
| `OrderServiceBefore.calculateQuote` | ● | ● |  |  |  |
| `OrderServiceBefore.renderInvoice` |  |  | ● |  |  |
| `OrderServiceBefore.sendConfirmation` |  |  |  | ● |  |
| `OrderServiceBefore.prepare` |  |  |  |  | ● |
| `PromotionPolicy` sau refactor | ● |  |  |  |  |
| `TaxPolicy` sau refactor |  | ● |  |  |  |
| `InvoiceRenderer` sau refactor |  |  | ● |  |  |
| `OrderConfirmationNotifier` sau refactor |  |  |  | ● |  |
| `OrderConfirmationWorkflow` sau refactor |  |  |  |  | ● |

Các dấu chấm là **minh họa giả định**, không phải dữ liệu thực của repository. Ma trận tốt giúp nhìn thấy một thành phần có nhiều cột thay đổi độc lập, nhưng không nên biến nó thành KPI cứng “mỗi class chỉ được có một dấu”.

## 8. Single Responsibility Principle: một trách nhiệm là một lý do thay đổi

**Single Responsibility Principle (SRP)** thường được diễn đạt bằng ý: một module nên có **một lý do để thay đổi**. Trong thực tế, “một lý do” thường liên hệ với một nhóm người/actor hoặc một nhóm chính sách sở hữu quyết định. Nó không có nghĩa một class chỉ được có một method hoặc chỉ làm một câu lệnh.

Trong ví dụ:

- Promotion policy đổi khi điều kiện khuyến mãi, ngưỡng, cap hoặc campaign thay đổi.
- Tax policy đổi khi tỷ lệ, cơ sở tính, cách làm tròn hoặc phân loại thuế thay đổi.
- Invoice renderer đổi khi cách trình bày và định dạng tài liệu thay đổi.
- Notifier đổi khi thông điệp, kênh gửi hoặc hợp đồng notification thay đổi.
- Workflow đổi khi trình tự hoặc chính sách phối hợp use case thay đổi.

### “Một actor” không phải quy tắc chia lớp tuyệt đối

Hai team có thể cùng sở hữu một domain policy; một team cũng có thể chịu trách nhiệm cho nhiều module. **Tổ chức nhóm không tự quyết định class boundary.** Dùng actor/stakeholder để hiểu lý do thay đổi, rồi đối chiếu dữ liệu, invariant, dependency và mức độc lập thực tế.

Ví dụ, nếu promotion và tax luôn được phê duyệt cùng nhau, cùng dùng một nguồn cấu hình, luôn phát hành cùng version và không có yêu cầu thay đổi độc lập, có thể giữ một `OrderPricingPolicy` thống nhất. Tách thành hai class chỉ vì hai bộ phận có tên khác nhau có thể tăng coupling và ceremony mà không giảm rủi ro.

### Phân biệt SRP với “một class cho mỗi method”

| Cách tổ chức | Nhận định |
| --- | --- |
| Một class có 10 method cùng bảo vệ một aggregate invariant | Có thể rất cohesive |
| Bốn class, mỗi class một method forwarding không có trách nhiệm | Có thể tạo Middle Man |
| Một service vừa tính thuế, render hóa đơn, gửi email | Nhiều lý do thay đổi, cần khảo sát |
| Một workflow điều phối ba policy và một notifier | Có thể là một trách nhiệm orchestration |
| Một class tách theo từng phòng ban dù cùng một quy tắc | Có thể over-fragmentation |

**Cohesion** quan trọng hơn kích thước. Hãy hỏi các method có chia sẻ dữ liệu và invariant, có thay đổi cùng vì một quyết định không, và người đọc có thể giải thích vai trò của lớp trong một câu rõ ràng không.

## 9. Chọn kỹ thuật refactoring theo nhóm trách nhiệm

### 9.1. Extract Class

Chọn khi một nhóm dữ liệu và hành vi có **một lý do thay đổi độc lập**, có thể tạo thành khái niệm rõ:

- Tách `renderInvoice` và các formatter liên quan thành `InvoiceRenderer`.
- Tách template, subject và lựa chọn kênh thông báo thành `OrderConfirmationNotifier`.
- Tách các phép tính chiết khấu thành `PromotionPolicy`.

Không cần chuyển tất cả field từ class cũ vào class mới. Chỉ chuyển dữ liệu mà nhóm hành vi mới thực sự cần, giữ API của caller đơn giản và tránh làm lộ chi tiết nội bộ.

### 9.2. Move Method

Nếu method hiện nằm trong `OrderService` nhưng chỉ làm việc với dữ liệu/cấu hình của một policy, có thể chuyển nó vào class sở hữu tri thức đó. Ví dụ `calculateDiscount` chuyển sang `PromotionPolicy`. Trước khi chuyển, hãy kiểm tra mọi caller và các field mà method đọc/ghi.

### 9.3. Extract Function

Nếu logic nhỏ, thuần, không có state hay lifecycle riêng, một function module có thể đủ:

```ts
function calculateDiscountVnd(
  subtotalVnd: number,
  promoCode: string | null
): number {
  if (promoCode === null) return 0;
  if (promoCode !== "SAVE10") {
    throw new Error("UNSUPPORTED_PROMO_CODE");
  }
  if (subtotalVnd < 200_000) return 0;
  return Math.min(
    Math.floor(subtotalVnd * 1_000 / 10_000),
    100_000
  );
}
```

Một hàm như vậy có thể tốt hơn một class có constructor và interface không cần thiết. Nếu sau này promotion cần nhiều campaign, version, tenant và cấu hình, có thể nâng lên policy object khi nhu cầu thật xuất hiện.

### 9.4. Introduce Parameter Object hoặc Value Object

Nếu các method đang truyền nhiều tham số liên quan như subtotal, discount, tax category, currency, có thể nhóm thành một value object có invariant rõ. Nhưng không gom dữ liệu chỉ để giảm số tham số; hãy xác định **khái niệm domain** và quy tắc validation của nó.

### 9.5. Tách application orchestration khỏi domain policy

Workflow giữ thứ tự thực hiện và xử lý phụ thuộc bên ngoài; policy giữ quyết định thuần. Nếu gửi email thất bại, việc có rollback quote hay retry không phải trách nhiệm của `TaxPolicy`. Cần quyết định rõ side effect, idempotency và khả năng gửi lại ở application/integration layer.

### 9.6. Không tách khi hai nhóm thay đổi chưa độc lập

Nếu một method chỉ gọi hai hàm ngắn và cả hai luôn được chỉnh cùng một yêu cầu, tách class có thể chỉ tạo thêm interface và file. Nếu hai nhóm chính sách cần thay đổi độc lập, có contract và test riêng, việc tách mới có giá trị.

### 9.7. Lộ trình tách có kiểm soát

1. Chụp hành vi hiện tại bằng test.
2. Xác định một nhóm change vector và owner.
3. Extract class/function cho nhóm ấy, giữ signature ngoài nếu cần.
4. Chuyển từng caller sang abstraction mới.
5. Xóa logic cũ để tránh hai nguồn sự thật.
6. Chạy contract/integration tests cho workflow và các side effect.
7. Quan sát các lần thay đổi tiếp theo: nhóm trách nhiệm mới có thật sự ít bị ảnh hưởng bởi các lý do khác không?

## 10. Đo và đánh giá bằng bằng chứng

Không có một metric duy nhất xác nhận Divergent Change. Có thể kết hợp **lịch sử thay đổi**, **đồ thị phụ thuộc**, **độ gắn kết**, **chi phí test** và **lỗi thực tế**.

### 10.1. Change dispersion và co-change

- **Change dispersion:** cùng một yêu cầu nghiệp vụ phải thay đổi bao nhiêu module để cập nhật cùng một quy tắc.
- **Co-change:** hai file hoặc method có thường xuyên cùng xuất hiện trong commit không, và lý do là gì.
- **Change vector:** nhóm nguyên nhân làm một thành phần phải sửa, ví dụ thuế, promotion, hóa đơn, notification.

Co-change cao có thể cho thấy hai phần gắn kết; nhưng cũng có thể chỉ vì chúng được thay cùng lúc trong một workflow. Cần đọc commit/PR để biết **chúng cùng thay đổi vì một lý do hay nhiều lý do độc lập**.

### 10.2. Fan-in, fan-out và dependency graph

Một class có nhiều caller (**fan-in**) chưa chắc có vấn đề; một domain policy dùng rộng có thể là abstraction có giá trị. Một class có nhiều dependency (**fan-out**) cũng chưa tự là smell nếu nó là application orchestrator.

Hãy xem:

- Những dependency nào phục vụ cùng một nhóm trách nhiệm?
- Một thay đổi ở dependency có buộc class thay đổi dù class không sở hữu chính sách đó không?
- Có dependency chỉ được dùng trong một method thuộc nhóm lý do khác không?
- Có vòng phụ thuộc hoặc module import ngược khiến việc tách khó không?

Đồ thị phụ thuộc giúp **định vị vùng cần khảo sát**, còn kết luận phải dựa vào contract và lý do thay đổi.

### 10.3. Cohesion metrics như LCOM

Các metric cohesion (ví dụ LCOM — Lack of Cohesion of Methods) có thể gợi ý một class chứa các nhóm method ít chia sẻ dữ liệu. Tuy nhiên, cách tính LCOM có nhiều biến thể và không hiểu **actor, policy hoặc lý do thay đổi**. Một application service có nhiều collaborator nhưng chỉ phối hợp một use case có thể cho chỉ số thấp mà vẫn có trách nhiệm rõ.

Không dùng một ngưỡng LCOM, số method hoặc số field để tự động tạo class mới. Đọc metric cùng sơ đồ trách nhiệm và lịch sử sửa đổi.

### 10.4. Chi phí kiểm thử và dựng fixture

Nếu test thuế phải khởi tạo email gateway, renderer, template và workflow dù chỉ cần tính thuế, có thể ranh giới test chưa tốt. Nhưng một integration test đầy đủ cần các dependency ấy là bình thường. Hãy phân biệt:

- **Unit test của policy** nên dựng input nhỏ và kiểm tra kết quả thuần.
- **Test workflow** cần fake các collaborator để xác nhận thứ tự phối hợp.
- **Integration test** kiểm tra adapter, DB hoặc email provider ở ranh giới thật.

Một policy tách ra có giá trị nếu nó dễ kiểm thử độc lập **mà không làm mất test tích hợp bảo vệ workflow**.

### 10.5. Chỉ số có ý nghĩa khi gắn với câu hỏi

| Tín hiệu | Có thể giúp trả lời | Không thể tự kết luận |
| --- | --- | --- |
| Một class được sửa bởi nhiều nhóm issue độc lập | Có nhiều change vectors không? | Chắc chắn phải tách class |
| Một method thường bị sửa trong PR thuế và promotion | Hai chính sách đang dính nhau không? | Chúng phải luôn là hai class |
| Nhiều caller tự tính cùng một predicate | Có Duplicate Code/Shotgun Surgery không? | Tất cả caller cùng một use case |
| LCOM cao hoặc method cluster tách biệt | Có nhóm method ít liên quan không? | Ranh giới domain đã được xác định |
| Test một chính sách phải dựng nhiều adapter | Có coupling test không cần thiết không? | Mọi dependency phải được loại khỏi integration test |
| Một lần thay đổi làm số module sửa giảm | Phân tán đã giảm không? | Thiết kế mới chắc chắn tốt hơn nếu có thêm coupling khác |

**Đánh giá sau refactor** nên nhìn vào các lần thay đổi tiếp theo: khi Marketing sửa promotion, TaxPolicy/InvoiceRenderer có bị mở ra vô cớ không? Khi Tài chính đổi hóa đơn, promotion tests có cần sửa không? Đây là bằng chứng tốt hơn việc đếm số class mới.

## 11. Những trường hợp dễ chẩn đoán nhầm

### 11.1. Application service có nhiều collaborator nhưng một trách nhiệm

Một workflow có thể gọi pricing, repository, event publisher và notification. Nếu tất cả bước đó cùng phục vụ **một use case xác nhận đơn** và workflow chỉ điều phối thứ tự, không tự định nghĩa chính sách thuế hay nội dung email, nó có thể có cohesion tốt.

Không tách workflow thành bốn application service chỉ để mỗi class có một dependency. Việc chia nhỏ chỉ có giá trị khi từng phần có lifecycle, API hoặc lý do thay đổi riêng.

### 11.2. Aggregate có nhiều hành vi nhưng cùng bảo vệ invariant

Một `Order` có thể có method thêm dòng, thay địa chỉ, xác nhận, hủy và tính tổng. Dù nhiều method, chúng có thể cùng bảo vệ trạng thái và bất biến của **một đơn hàng**. Không nên tách mỗi method sang service khác nếu làm invariant khó bảo vệ hơn.

### 11.3. Nhiều nhóm stakeholder nhưng một chính sách thống nhất

Marketing và Tài chính có thể cùng tham gia phê duyệt một chiến dịch giá. Nếu các điều kiện được thay đổi cùng nhau và tạo thành một chính sách thống nhất, không nên chia class chỉ vì hai phòng ban có tên khác. SRP là về **lý do thay đổi**, không phải sơ đồ tổ chức cứng.

### 11.4. Adapter phải đổi theo nhiều hợp đồng bên ngoài

Một adapter có thể phải sửa khi API vendor đổi payload, auth, version hoặc retry. Những thay đổi này đều thuộc **trách nhiệm tích hợp với vendor**. Chúng không tự tạo Divergent Change nếu cùng một ranh giới tích hợp sở hữu chúng. Ngược lại, nếu adapter còn chứa chính sách thuế, trình bày hóa đơn và notification, cần khảo sát lại.

### 11.5. Code được sinh tự động hoặc schema-driven

File generated có thể thay đổi khi schema hoặc generator đổi; số lượng method lớn không phản ánh thiết kế thủ công. Đừng Extract Class trong generated file. Tìm **nguồn schema, generator và boundary mapping** để sửa ở nơi có chủ sở hữu.

### 11.6. Một class thay đổi vì nhiều yêu cầu nhưng cùng một lý do

Nếu một class được sửa nhiều lần vì nhiều loại mã khuyến mãi, đó có thể là một **nhóm thay đổi promotion** chứ không phải nhiều trách nhiệm. Số issue không bằng số lý do. Phải phân loại theo nội dung thay đổi và ai sở hữu quy tắc.

### 11.7. Nhiều class cùng thay đổi vì một yêu cầu

Đó có thể là Shotgun Surgery, nhưng cũng có thể là một schema/contract thay đổi qua nhiều tầng. Nếu mỗi lớp chỉ chuyển đổi, lưu trữ hoặc trình bày cùng một dữ liệu theo hợp đồng riêng, số file tăng không chứng minh có bản sao chính sách.

### 11.8. Một class lớn nhưng các phần phụ thuộc mạnh

Nếu các method dùng chung nhiều invariant và state, tách chúng có thể tạo API nội bộ rối, buộc truyền quá nhiều tham số và mở rộng transaction boundary. Có thể class cần được giữ nguyên và chỉ cần **Extract Function** cho đoạn dài, thay vì Extract Class.

## 12. Những cách tách lớp dễ tạo code smell mới

### 12.1. Một class cho mỗi method

`PromotionDiscountCalculator`, `TaxAmountCalculator`, `InvoiceLineLabelFormatter` có thể hữu ích khi mỗi nhóm có policy/lifecycle riêng. Nhưng tạo ba class chỉ để chuyển tiếp một dòng `return helper(...)` có thể sinh Middle Man và tăng số abstraction mà không giảm lý do thay đổi.

### 12.2. Chia theo tên phòng ban thay vì domain responsibility

Không nên tạo `MarketingService`, `FinanceService`, `LegalService` chỉ vì các phòng ban tham gia dự án. Một nhóm có thể sở hữu nhiều policy; một policy cũng có thể cần nhiều nhóm phê duyệt. Đặt tên theo **khái niệm nghiệp vụ và hành vi**, không theo sơ đồ nhân sự.

### 12.3. Dồn mọi chính sách vào một PolicyManager

Tách `OrderService` thành `OrderPolicyManager` nhưng vẫn giữ promotion, tax, invoice và email trong đó chỉ đổi tên, chưa giải quyết smell. Nếu manager có nhiều lý do thay đổi độc lập, nó vẫn phân kỳ.

### 12.4. Chuyển logic sang global utility

`OrderUtils.calculateTaxAndDiscountAndFormatInvoice(...)` có thể làm class cũ ngắn hơn nhưng tạo module tiện ích không có owner, khó kiểm soát dependency và có thể được gọi từ mọi nơi. Utility phù hợp với phép tính thuần nhỏ; không phải nơi gom mọi logic bị tách.

### 12.5. Giữ bản sao cũ và mới song song

Sau khi tạo `TaxPolicy`, nếu `OrderService` vẫn có công thức thuế riêng cho một luồng legacy, hai nguồn sự thật vẫn tồn tại. Chỉ giữ bridge có thời hạn nếu cần compatibility; chuyển consumer và xóa implementation cũ khi an toàn.

### 12.6. Tách policy nhưng để workflow biết mọi chi tiết

Nếu workflow phải đọc rate basis points, ngưỡng khuyến mãi, format ngày và template email để tự ghép mọi nội dung, tri thức vẫn bị rò ra tầng orchestration. Workflow nên **gọi API có nghĩa** và phối hợp kết quả, không tự dựng chính sách.

### 12.7. Đưa mọi dependency vào constructor

Một class có constructor nhận 15 collaborator có thể chỉ là dấu hiệu nó vẫn làm quá nhiều việc. Không giải quyết bằng cách tạo một interface duy nhất gom tất cả dependency; hãy phân tích nhóm lý do thay đổi và chia ranh giới có nghĩa.

### 12.8. Tạo abstraction cho tương lai chưa có nhu cầu

Một hệ thống hiện chỉ có một định dạng hóa đơn và một chính sách thuế đơn giản chưa chắc cần hierarchy, plugin registry hoặc strategy factory. Giữ hàm/class nhỏ vừa đủ; mở rộng khi có **biến thể thật** và contract rõ.

### 12.9. Tách class nhưng chia sẻ mutable state không kiểm soát

Nếu `InvoiceRenderer` và `TaxPolicy` cùng đọc/ghi một object `OrderServiceContext` mutable, chúng vẫn phụ thuộc chặt và có thể làm thay đổi thứ tự thực thi ảnh hưởng kết quả. Ưu tiên input/output rõ, value object bất biến hoặc ownership được định nghĩa.

### 12.10. Chia theo tầng kỹ thuật nhưng không theo lý do thay đổi

Chuyển mọi method sang `services/`, `helpers/` và `utils/` có thể làm file gọn hơn nhưng không tạo cohesion. Một class trong thư mục “service” vẫn có thể chứa ba chính sách độc lập; một module domain có thể cần nhiều function theo cùng một trách nhiệm.

### 12.11. Xóa test cũ vì class cũ biến mất

Test bảo vệ công thức khuyến mãi, làm tròn thuế và format hóa đơn vẫn cần tồn tại ở nơi mới. Xóa test chỉ vì tên class thay đổi sẽ làm mất hợp đồng. Hãy **di chuyển test theo trách nhiệm** và giữ contract tests của workflow.

### 12.12. Tách trách nhiệm nhưng thay đổi nghiệp vụ cùng lúc

Đổi công thức giảm giá, đổi thuế, đổi template và Extract Class trong một bước khiến test fail khó xác định nguyên nhân. Khi có thể, tách refactoring giữ hành vi khỏi thay đổi chính sách đã được phê duyệt; nếu phải làm cùng release, phân nhóm diff và test rõ.

## 13. Bài tập tình huống: tìm nhóm lý do thay đổi

### Tình huống A — một class bị ba nhóm sửa

`CustomerProfileService` chứa logic chuẩn hóa tên, xác minh giấy tờ và tạo email chào mừng. Nhóm Data sửa chuẩn hóa tên, nhóm Compliance sửa xác minh giấy tờ, nhóm Marketing sửa email. Các thay đổi thường độc lập.

**Hỏi:** Có dấu hiệu Divergent Change không? Nên tách theo cách nào?

Gợi ý: có ba change vectors rõ. Có thể tách `ProfileNormalizer`, `IdentityVerificationPolicy` và `WelcomeMessageNotifier`, còn application workflow điều phối. Nhưng nếu xác minh giấy tờ và chuẩn hóa tên cùng bảo vệ một invariant domain cụ thể, hãy xem xét ownership trước khi tách.

### Tình huống B — một use case thay đổi năm file

Khi khách đổi địa chỉ giao hàng, API DTO, application service, domain method, repository mapper và audit event đều thay đổi. Mỗi file chuyển đổi/lưu một phần hợp đồng khác nhau; không có công thức nghiệp vụ nào bị sao chép.

**Hỏi:** Có thể kết luận Divergent Change chỉ vì PR chạm năm file không?

Gợi ý: không. Đây có thể là phối hợp hợp lý của một use case qua nhiều boundary. Cần tìm một lớp cụ thể có nhiều lý do thay đổi độc lập hoặc một quy tắc bị lặp, thay vì dùng tổng số file.

### Tình huống C — tax và promotion luôn phát hành cùng nhau

Một hệ thống nhỏ chỉ có một gói giá duy nhất. Mỗi lần chiến dịch mới, Marketing và Tax cùng phê duyệt một bộ quy tắc; rate thuế chỉ thay đổi theo chiến dịch và không được dùng riêng.

**Hỏi:** Có bắt buộc tách `PromotionPolicy` và `TaxPolicy` không?

Gợi ý: không. Nếu hai phần có cùng owner, cùng vòng đời, cùng lý do thay đổi và cùng invariant, một policy giá chung có thể hợp lý. Đừng tách theo tên phòng ban nếu không tạo ranh giới thực.

### Tình huống D — thay template hóa đơn làm test thuế fail

Sau khi sửa `InvoiceRenderer`, test thuế cũng fail vì chúng đều chạy qua một `OrderService` lớn và dùng chung fixture có email gateway. Không có thay đổi công thức thuế.

**Hỏi:** Đây có thể là bằng chứng gì?

Gợi ý: test coupling có thể phản ánh trách nhiệm đang bị trộn hoặc test không tách unit/contract đúng mức. Sau khi tách, test tax policy nên không cần renderer/email; workflow test vẫn kiểm tra tích hợp. Cần xác định nguyên nhân cụ thể thay vì chỉ xóa test fail.

### Tình huống E — một class có nhiều method nhưng cùng invariant

`ShoppingCart` có 25 method cho thêm/xóa sản phẩm, áp coupon, tính subtotal và kiểm tra giới hạn số lượng. Tất cả cùng bảo vệ invariant của giỏ hàng và thường thay đổi cùng khi mô hình cart đổi.

**Hỏi:** Có phải Divergent Change vì có nhiều method?

Gợi ý: không có đủ bằng chứng. Đây có thể là một aggregate cohesive. Xem method có cùng lý do thay đổi và state ownership không; không tách chỉ để giảm method count.

### Tình huống F — class một method nhưng nhiều lý do thay đổi

`OrderExportService.export(order)` là một method 80 dòng, bên trong chọn schema cho kế toán, chuyển tiền tệ, che dữ liệu riêng tư và tạo CSV. Các yêu cầu từ Accounting, Finance và Privacy thường thay đổi độc lập.

**Hỏi:** Một method duy nhất có thể có Divergent Change không?

Gợi ý: có. Một method dài có thể chứa nhiều policy và nhiều change vector. Có thể cần Extract Class/Function cho từng nhóm; số method không phải tiêu chí quyết định.

### Tình huống G — nhóm Marketing sửa một class rất nhiều lần

`PromotionPolicy` được sửa 20 lần trong tháng để thêm các mã khuyến mãi. Không có nhóm khác sửa class này và mọi thay đổi thuộc cùng chính sách promotion.

**Hỏi:** Nhiều commit có đủ chứng minh Divergent Change không?

Gợi ý: không. Đây có thể là một trách nhiệm có nhịp thay đổi cao, không phải nhiều lý do độc lập. Cần xem có các nhóm policy khác nhau bị trộn không; nếu không, giữ class và xem xét mô hình dữ liệu campaign.

### Tình huống H — một class orchestration có nhiều collaborator

`OrderConfirmationWorkflow` gọi pricing, renderer và notifier. Workflow không chứa công thức, template hoặc provider-specific logic; chỉ quy định thứ tự gọi và xử lý lỗi.

**Hỏi:** Có nên tách workflow thành ba application service?

Gợi ý: không tự động. Nó có thể sở hữu một trách nhiệm điều phối use case. Chỉ tách khi có một phần workflow có lifecycle/contract/owner độc lập hoặc workflow quá phức tạp.

### Tình huống I — nhiều nơi tự kiểm tra thuế

Checkout, invoice generation và báo cáo doanh thu đều tự tính thuế bằng công thức 10%. Mỗi lần thay cách làm tròn, cả ba phải sửa.

**Hỏi:** Đây là Divergent Change hay Shotgun Surgery?

Gợi ý: các lớp có thể đang sao chép cùng một quyết định; đây là dấu hiệu Shotgun Surgery/duplicate policy. Nếu một class chứa nhiều công thức khác nhau do các nhóm thuế, promotion, invoice thay đổi độc lập, đó mới là Divergent Change. Hai smell có thể cùng xuất hiện nhưng không đồng nghĩa.

### Tình huống J — renderer cần thêm trường thuế mới

Luật thuế mới yêu cầu hóa đơn hiển thị mã loại thuế. Tax policy trả thêm metadata, quote contract mở rộng, renderer thêm dòng, API response thay đổi và test được cập nhật.

**Hỏi:** Việc nhiều thành phần cùng thay đổi có mâu thuẫn với việc tách theo SRP không?

Gợi ý: không. Một thay đổi nghiệp vụ có thể làm **nhiều contract liên quan** phải tiến hóa. Điều cần tránh là renderer tự tính lại rate hoặc API tự quyết định loại thuế; mỗi lớp dùng dữ liệu do owner tương ứng cung cấp.

### Tình huống K — tách theo phòng ban gây nhiều forwarding class

Nhóm tạo `MarketingService` chỉ gọi `PromotionPolicy`, `FinanceService` chỉ gọi `InvoiceRenderer` và `SupportService` chỉ gọi `Notifier`. Các service không có quyền, lifecycle hay contract riêng.

**Hỏi:** Điều gì có thể đã xảy ra?

Gợi ý: chia theo sơ đồ tổ chức đã tạo Middle Man. Nếu không có lý do giữ facade, caller có thể dùng trực tiếp API có nghĩa. Ownership team có thể được quản lý qua module/repository responsibility mà không cần class forwarding.

### Tình huống L — một thay đổi làm hai nhóm sửa cùng method

Tax và promotion cùng sửa `OrderPricingService.quote` vì luật mới quy định khuyến mãi làm giảm cơ sở tính thuế. Hai policy riêng vẫn giữ công thức riêng, còn method quote chịu trách nhiệm thứ tự phối hợp.

**Hỏi:** Việc hai nhóm cùng chạm một class có chứng minh ranh giới sai không?

Gợi ý: không nhất thiết. Nếu thay đổi là **một quy tắc kết hợp mới** giữa discount và taxable base, `OrderPricingService` có thể là owner đúng. Nếu hai nhóm thường sửa những đoạn không liên quan trong cùng class vì lý do riêng, cần tách sâu hơn hoặc xem lại contract.

## 14. Checklist review: class này có nhiều lý do thay đổi không?

### A. Xác định bằng chứng

- Có ghi rõ **những nhóm yêu cầu thay đổi** và chính sách họ sở hữu không?
- Đã đọc issue/PR/commit theo nội dung thay đổi thay vì chỉ đếm lần sửa file chưa?
- Một class bị sửa vì nhiều lý do độc lập, hay nhiều yêu cầu thực chất cùng thuộc một policy?
- Những phần bị sửa có tập trung ở các nhóm method/data khác nhau không?
- Có bug hoặc hồi quy do một nhóm thay đổi làm ảnh hưởng nhóm khác không?

### B. Kiểm tra cohesion và dependency

- Các method có cùng bảo vệ invariant hoặc cùng một khái niệm domain không?
- Một phần có thể tách mà không cần truyền quá nhiều state, mở rộng transaction hoặc tạo vòng phụ thuộc không?
- Những collaborator có thuộc các lý do thay đổi độc lập không?
- Class có chỉ làm nhiệm vụ orchestration hợp lý hay đang tự chứa policy, format và I/O?
- Có thể dùng function/value object thay class nếu không có state/lifecycle riêng không?

### C. Bảo vệ hành vi

- Characterization tests đã ghi lại output, validation, rounding và side effects trước khi tách chưa?
- Test policy có thể chạy độc lập mà không dựng renderer, email gateway hoặc repository không?
- Workflow test còn bảo vệ thứ tự phối hợp và lỗi giữa các collaborator không?
- Contract API và format tài liệu có được giữ khi chuyển implementation không?
- Có tách refactor giữ hành vi khỏi thay đổi chính sách mới không?

### D. Đánh giá kết quả

- Khi Marketing đổi promotion, TaxPolicy/InvoiceRenderer có bị sửa không cần thiết không?
- Khi Pháp chế đổi thuế, template email có phải thay không?
- Khi Tài chính đổi bố cục, test pricing có còn cần dựng notification không?
- Workflow vẫn có một trách nhiệm điều phối rõ ràng không?
- Có tránh over-fragmentation, Middle Man, God Class mới và duplicated policy không?
- Kết luận dựa trên **lý do thay đổi, lịch sử và test**, không chỉ số class, method hoặc file trong PR không?

**Điểm cần nhớ:** Divergent Change là dấu hiệu một lớp/module phải thay đổi vì **nhiều nhóm trách nhiệm có nhịp và lý do độc lập**. Hãy tìm change vectors từ lịch sử, xác định owner của từng chính sách và tách những nhóm thực sự độc lập. Giữ workflow điều phối các bước hợp lệ, giữ aggregate bảo vệ invariant và giữ test ở mỗi boundary. Thiết kế tốt không nhất thiết có ít class hơn; nó giúp một thay đổi chỉ tác động đến những thành phần **có lý do chính đáng để thay đổi cùng nó**.
