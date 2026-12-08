# Thực hiện tái cấu trúc mã cũ bằng các bước nhỏ có kiểm thử bảo vệ

> **Chương:** Tình huống và thực hành  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — học nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc.

Mã cũ thường không có test đủ tốt, chứa nhiều trách nhiệm trong một method và phụ thuộc trực tiếp vào database, clock, network hoặc trạng thái toàn cục. Khi cần thay đổi, việc viết lại toàn bộ có thể hấp dẫn vì ta nhìn thấy cấu trúc mới rõ ràng hơn. Nhưng code cũ thường chứa những quy tắc chưa được ghi thành tài liệu: cách làm tròn, thứ tự cập nhật, lỗi được trả về, side effect và các trường hợp biên mà hệ thống đang dựa vào.

Cách tiếp cận an toàn là **thực hiện một thay đổi cấu trúc nhỏ, chứng minh hành vi vẫn đúng, rồi mới chuyển sang bước tiếp theo**. Ta không cần hiểu và sửa toàn bộ module cùng lúc. Hãy chọn một đường đi có mục tiêu, tạo một safety net đủ mạnh, tạo seam để kiểm soát dependency, tách một quyết định có tên, chuyển một caller, chạy test và quan sát kết quả. Mỗi bước phải để code ở trạng thái có thể build, review và rollback.

Bài học này hướng dẫn refactor một luồng checkout cũ đang chứa validation, tính tiền và side effect trong cùng một method. Ta sẽ bắt đầu bằng characterization tests, tách phép tính thuần khỏi thao tác lưu/gửi thông báo, rồi chuyển caller và xóa phần logic cũ. Các bước tương tự có thể áp dụng cho Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery.

Sau bài học, bạn có thể:

- Chọn phạm vi refactoring nhỏ dựa trên một vấn đề có thể mô tả và kiểm chứng.
- Khảo sát caller, contract, side effect và lịch sử trước khi sửa.
- Viết characterization tests cho behavior hiện có mà chưa vội thay đổi nó.
- Phân biệt test ghi nhận behavior cũ với test xác nhận behavior mong muốn.
- Tạo seam để cô lập clock, repository, network, filesystem hoặc dependency khó kiểm soát.
- Tách logic thuần khỏi I/O và chuyển một trách nhiệm mỗi lần.
- Giữ API/caller tương thích trong khi chuyển implementation.
- Dùng test theo lớp: unit, integration, contract và end-to-end đúng mức.
- Chia commit theo bước có thể review và rollback.
- Đo kết quả bằng khả năng thay đổi, lỗi, phạm vi diff và độ tin cậy của test.

## 1. Tái cấu trúc mã cũ theo từng lát cắt

Refactoring là thay đổi cấu trúc bên trong mà giữ nguyên behavior quan sát được theo contract đã xác định. Khi làm với legacy code, khó khăn lớn nhất thường là **chưa biết đầy đủ contract**. Code có thể đang thực hiện những quyết định không ai nhớ vì sao được viết như vậy.

Ví dụ, một method checkout có thể:
- Từ chối giỏ hàng rỗng.
- Kiểm tra quantity và giá.
- Tính subtotal.
- Áp dụng discount cho khách hàng VIP.
- Chọn phí vận chuyển theo ngưỡng.
- Lưu hóa đơn.
- Gửi email hoặc event.
- Trả response cho controller.

Đây là nhiều lý do thay đổi trong một luồng. Nếu tách mọi class ngay lập tức, ta có thể thay đổi thứ tự side effect hoặc rounding mà không nhận ra.

### 1.1. Một bước nhỏ phải có ranh giới rõ

Một bước refactoring tốt có thể mô tả bằng câu:

> Trước bước này, **[cấu trúc hiện tại]** làm **[một trách nhiệm cụ thể]** khó kiểm thử hoặc thay đổi. Sau bước này, **[một cấu trúc mới]** tách trách nhiệm đó trong khi **[contract cần giữ]** không đổi.

Ví dụ:

> Phép tính discount và shipping đang nằm trong method có I/O. Tách chúng thành hàm thuần **calculateInvoice**, giữ nguyên input/output và thứ tự lưu hóa đơn/gửi receipt.

Câu này xác định phạm vi và tiêu chí. “Refactor CheckoutService cho sạch” thì quá rộng để kiểm soát.

### 1.2. Không phải mọi bước đều cần thêm abstraction

Một số thay đổi nhỏ chỉ cần:
- Đổi tên biến cục bộ để diễn đạt đơn vị.
- Extract Function cho một quyết định nghiệp vụ.
- Đưa literal thành constant có tên.
- Thêm test cho boundary.
- Chuyển một dependency toàn cục thành constructor parameter.
- Thay một call site sang API mới.

Chỉ tạo class/interface khi có trách nhiệm, boundary hoặc biến thể thực sự. Tách một method thành mười wrapper một dòng có thể làm code khó theo dõi hơn.

### 1.3. Tách refactoring và behavior change

Nếu phát hiện code cũ tính discount sai, đừng lặng lẽ sửa trong một PR chỉ ghi “refactor”. Có hai lựa chọn:

1. Ghi nhận behavior cũ bằng characterization test, refactor giữ nguyên, sau đó sửa bug trong thay đổi riêng.
2. Nếu cần sửa ngay, nêu rõ behavior nào thay đổi, có xác nhận contract, test regression và review riêng cho phần bugfix.

Một test ghi nhận behavior hiện tại không có nghĩa behavior đó là đúng. Người sở hữu nghiệp vụ phải xác nhận quy tắc mong muốn.

## 2. Khảo sát trước khi chạm vào code

Bước đầu tiên không phải extract method. Hãy hiểu đường đi có liên quan.

### 2.1. Tìm caller và contract

Kiểm tra:
- Method được gọi từ controller, worker, command hay scheduled job nào?
- Có caller nào dựa vào exception hoặc thứ tự side effect không?
- Input có thể null, thiếu field hoặc chứa dữ liệu lịch sử không?
- Output có được serialize thành API response hoặc event không?
- Có transaction, retry hoặc idempotency boundary không?
- Có test hiện tại nào mô tả behavior?
- Có feature flag hoặc compatibility path không?

Một số lệnh tìm kiếm minh họa:

```bash
rg -n "checkout\\(" src/
rg -n "CheckoutService|calculateInvoice|sendReceipt" src/ tests/
rg -n "discount|shipping|subtotal" src/ tests/
```

Search giúp khám phá. Tiếp theo đọc method, caller, dependency và test liên quan; không giả định mọi caller đều nằm trong một thư mục.

### 2.2. Vẽ đường đi hiện tại

Ví dụ:

```mermaid
flowchart TD
    A["HTTP Controller"] --> B["CheckoutService.checkout"]
    B --> C["Validate cart"]
    C --> D["Calculate subtotal and discount"]
    D --> E["Calculate shipping and total"]
    E --> F["InvoiceRepository.save"]
    F --> G["ReceiptNotifier.send"]
    G --> H["Return Invoice"]
```

Sơ đồ giúp nhận ra:
- Quyết định nghiệp vụ đang nằm trong service.
- Repository và notifier là side effect.
- Thứ tự save trước send là behavior có thể quan trọng.
- Nếu notifier lỗi, invoice có thể đã được lưu.

Không tự ý đổi thứ tự F và G khi chỉ định tách phép tính.

### 2.3. Lập bảng behavior và side effect

| Thành phần | Hành vi hiện tại | Cần giữ trong refactor? |
| --- | --- | --- |
| Cart validation | Giỏ rỗng bị từ chối | Có |
| Item validation | Quantity phải là số nguyên dương; giá không âm | Có |
| Discount | VIP được giảm 10% khi subtotal đạt ngưỡng | Có |
| Rounding | Discount dùng Math.floor | Có |
| Shipping | Miễn phí từ ngưỡng subtotal | Có |
| Persistence | Lưu invoice trước khi gửi receipt | Có |
| Notification | Gửi receipt sau khi save | Có |
| Error propagation | Lỗi save/notifier được chuyển lên caller | Xác minh và giữ |

Bảng này là contract tạm thời của ví dụ. Hệ thống thực tế có thể có thêm tax, currency, coupon, inventory reservation, payment authorization hoặc event publication.

### 2.4. Kiểm tra dữ liệu thật và lịch sử

Nếu có thể, xem:
- Ví dụ invoice đã tạo trong môi trường test/staging.
- Các input gần threshold.
- Commit từng sửa discount/shipping.
- Incident liên quan đến total hoặc notification.
- Schema và precision của tiền.
- Cách hệ thống xử lý currency khác nhau.

Không dùng dữ liệu production nhạy cảm trong test fixture. Tạo dữ liệu giả có cấu trúc và đơn vị rõ ràng.

## 3. Tạo safety net bằng characterization tests

Characterization test ghi lại behavior quan sát được của code hiện tại. Nó đặc biệt hữu ích khi chưa có đặc tả đầy đủ.

Mục tiêu là có một cách phát hiện khi refactor vô tình đổi output, error hoặc side effect.

### 3.1. Ví dụ legacy code

Giả sử service cũ:

```ts
type CartItem = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type CheckoutInput = Readonly<{
  customer: Readonly<{ isVip: boolean }>;
  items: readonly CartItem[];
}>;

type Invoice = Readonly<{
  subtotalCents: number;
  discountCents: number;
  shippingCents: number;
  totalCents: number;
}>;

interface InvoiceRepository {
  save(invoice: Invoice): Promise<void>;
}

interface ReceiptNotifier {
  send(invoice: Invoice): Promise<void>;
}

class LegacyCheckoutService {
  constructor(
    private readonly repository: InvoiceRepository,
    private readonly notifier: ReceiptNotifier
  ) {}

  async checkout(input: CheckoutInput): Promise<Invoice> {
    if (input.items.length === 0) {
      throw new Error("Cart is empty");
    }

    let subtotalCents = 0;

    for (const item of input.items) {
      if (!Number.isSafeInteger(item.unitPriceCents)
          || item.unitPriceCents < 0
          || !Number.isSafeInteger(item.quantity)
          || item.quantity <= 0) {
        throw new Error("Invalid cart item");
      }

      subtotalCents += item.unitPriceCents * item.quantity;

      if (!Number.isSafeInteger(subtotalCents)) {
        throw new Error("Invoice amount is too large");
      }
    }

    const discountCents =
      input.customer.isVip && subtotalCents >= 50_000
        ? Math.floor(subtotalCents * 0.10)
        : 0;

    const shippingCents =
      subtotalCents >= 100_000 ? 0 : 5_000;

    const invoice: Invoice = {
      subtotalCents,
      discountCents,
      shippingCents,
      totalCents: subtotalCents - discountCents + shippingCents
    };

    await this.repository.save(invoice);
    await this.notifier.send(invoice);

    return invoice;
  }
}
```

Method vừa validate, tính toán, vừa điều phối I/O. Nhưng service đã nhận repository và notifier qua constructor, nên ta có thể test side effects mà không cần kết nối thật.

### 3.2. Fake dependency để quan sát behavior

```ts
class RecordingInvoiceRepository implements InvoiceRepository {
  readonly saved: Invoice[] = [];

  async save(invoice: Invoice): Promise<void> {
    this.saved.push(invoice);
  }
}

class RecordingReceiptNotifier implements ReceiptNotifier {
  readonly sent: Invoice[] = [];

  async send(invoice: Invoice): Promise<void> {
    this.sent.push(invoice);
  }
}
```

Fake ở đây lưu lại lời gọi để test. Với test phức tạp hơn, có thể dùng spy hoặc mock framework, nhưng đừng mock mọi hàm thuần; test output trực tiếp thường đơn giản hơn.

### 3.3. Characterization tests cho kết quả

```ts
import { describe, expect, it } from "vitest";

describe("LegacyCheckoutService", () => {
  it("calculates a regular invoice and sends a receipt after saving", async () => {
    const repository = new RecordingInvoiceRepository();
    const notifier = new RecordingReceiptNotifier();
    const service = new LegacyCheckoutService(repository, notifier);

    const invoice = await service.checkout({
      customer: { isVip: false },
      items: [
        { sku: "A", unitPriceCents: 2_000, quantity: 2 },
        { sku: "B", unitPriceCents: 1_000, quantity: 1 }
      ]
    });

    expect(invoice).toEqual({
      subtotalCents: 5_000,
      discountCents: 0,
      shippingCents: 5_000,
      totalCents: 10_000
    });
    expect(repository.saved).toEqual([invoice]);
    expect(notifier.sent).toEqual([invoice]);
  });

  it("applies the existing VIP discount at its threshold", async () => {
    const repository = new RecordingInvoiceRepository();
    const notifier = new RecordingReceiptNotifier();
    const service = new LegacyCheckoutService(repository, notifier);

    const invoice = await service.checkout({
      customer: { isVip: true },
      items: [{ sku: "A", unitPriceCents: 50_000, quantity: 1 }]
    });

    expect(invoice.discountCents).toBe(5_000);
    expect(invoice.shippingCents).toBe(5_000);
    expect(invoice.totalCents).toBe(50_000);
  });

  it("uses the existing free-shipping threshold", async () => {
    const service = new LegacyCheckoutService(
      new RecordingInvoiceRepository(),
      new RecordingReceiptNotifier()
    );

    const invoice = await service.checkout({
      customer: { isVip: false },
      items: [{ sku: "A", unitPriceCents: 100_000, quantity: 1 }]
    });

    expect(invoice.shippingCents).toBe(0);
    expect(invoice.totalCents).toBe(100_000);
  });

  it("rejects an empty cart before performing side effects", async () => {
    const repository = new RecordingInvoiceRepository();
    const notifier = new RecordingReceiptNotifier();
    const service = new LegacyCheckoutService(repository, notifier);

    await expect(service.checkout({
      customer: { isVip: false },
      items: []
    })).rejects.toThrow("Cart is empty");

    expect(repository.saved).toEqual([]);
    expect(notifier.sent).toEqual([]);
  });
});
```

Đây là các test minh họa cho contract đã quan sát. Nên bổ sung:
- Subtotal ngay dưới và ngay trên ngưỡng discount.
- Giá trị discount có phần lẻ để khóa rounding.
- Quantity bằng 0, âm, decimal.
- Unit price âm hoặc không an toàn.
- Tổng tiền vượt safe integer.
- Repository save thất bại.
- Notifier send thất bại sau khi save.
- Kiểm tra thứ tự save trước send nếu đó là contract.

### 3.4. Characterization test không phải xác nhận nghiệp vụ

Giả sử test cho thấy discount đang làm tròn xuống, nhưng đặc tả nói phải làm tròn theo currency rule khác. Ta không nên giữ behavior sai chỉ vì test cũ xanh.

Hãy phân loại:
- **Behavior cần giữ:** đúng contract hiện tại.
- **Behavior cần thay đổi:** bug hoặc yêu cầu mới đã được xác nhận.
- **Behavior chưa rõ:** cần owner hoặc product/domain decision.

Nếu cần sửa behavior, tạo test thể hiện behavior đích và ghi rõ trong PR. Không đổi kỳ vọng của test chỉ để làm test xanh.

## 4. Chọn bước refactoring đầu tiên

Với ví dụ checkout, phần tính invoice là phép tính thuần: cùng input hợp lệ cho cùng output, không cần database hay network. Đây là seam tốt để tách.

Không cần tách repository và notifier thêm lần nữa vì chúng đã là dependency riêng. Không cần tạo interface cho calculateInvoice nếu một hàm thuần là đủ.

### 4.1. Trích phép tính thành hàm thuần

```ts
type InvoiceCalculation = Readonly<{
  subtotalCents: number;
  discountCents: number;
  shippingCents: number;
  totalCents: number;
}>;

function calculateInvoice(input: CheckoutInput): InvoiceCalculation {
  if (input.items.length === 0) {
    throw new Error("Cart is empty");
  }

  let subtotalCents = 0;

  for (const item of input.items) {
    if (!Number.isSafeInteger(item.unitPriceCents)
        || item.unitPriceCents < 0
        || !Number.isSafeInteger(item.quantity)
        || item.quantity <= 0) {
      throw new Error("Invalid cart item");
    }

    subtotalCents += item.unitPriceCents * item.quantity;

    if (!Number.isSafeInteger(subtotalCents)) {
      throw new Error("Invoice amount is too large");
    }
  }

  const discountCents =
    input.customer.isVip && subtotalCents >= 50_000
      ? Math.floor(subtotalCents * 0.10)
      : 0;

  const shippingCents =
    subtotalCents >= 100_000 ? 0 : 5_000;

  return {
    subtotalCents,
    discountCents,
    shippingCents,
    totalCents: subtotalCents - discountCents + shippingCents
  };
}
```

Ở bước này ta cố ý giữ:
- Điều kiện validation.
- Ngưỡng discount.
- Công thức rounding.
- Ngưỡng free shipping.
- Error message.
- Cách tính total.

Có thể cải thiện naming hoặc tách policy nhỏ hơn ở bước sau. Không làm tất cả cùng lúc.

### 4.2. Service chỉ điều phối

```ts
class CheckoutService {
  constructor(
    private readonly repository: InvoiceRepository,
    private readonly notifier: ReceiptNotifier
  ) {}

  async checkout(input: CheckoutInput): Promise<Invoice> {
    const invoice = calculateInvoice(input);

    await this.repository.save(invoice);
    await this.notifier.send(invoice);

    return invoice;
  }
}
```

Service còn trách nhiệm orchestration:
- Gọi policy.
- Lưu kết quả.
- Gửi receipt.
- Trả kết quả.

Một class có thể điều phối nhiều dependency nếu nó có một use case rõ. Không cần tách thành SaveInvoiceService và SendReceiptService chỉ để mỗi class có một method.

### 4.3. Chạy lại characterization tests

Các test service cũ phải vẫn pass. Sau đó thêm unit tests trực tiếp cho calculateInvoice để kiểm tra nhiều boundary mà không cần fake repository/notifier.

```ts
describe("calculateInvoice", () => {
  it("calculates subtotal, VIP discount and shipping", () => {
    expect(calculateInvoice({
      customer: { isVip: true },
      items: [
        { sku: "A", unitPriceCents: 30_000, quantity: 2 }
      ]
    })).toEqual({
      subtotalCents: 60_000,
      discountCents: 6_000,
      shippingCents: 5_000,
      totalCents: 59_000
    });
  });

  it("does not apply VIP discount below the threshold", () => {
    const invoice = calculateInvoice({
      customer: { isVip: true },
      items: [{ sku: "A", unitPriceCents: 49_999, quantity: 1 }]
    });

    expect(invoice.discountCents).toBe(0);
  });

  it("rejects a fractional quantity", () => {
    expect(() => calculateInvoice({
      customer: { isVip: false },
      items: [{ sku: "A", unitPriceCents: 100, quantity: 1.5 }]
    })).toThrow("Invalid cart item");
  });
});
```

Sau khi tách, nếu test kết quả khác legacy, dừng lại và điều tra. Có thể ta đã thay behavior trong lúc di chuyển code.

## 5. Chia bước nhỏ hơn khi method còn phức tạp

Một hàm thuần vẫn có thể dài. Tiếp tục tách theo khái niệm có tên khi nó giúp hiểu policy.

### 5.1. Đặt tên cho ngưỡng nghiệp vụ

```ts
const VIP_DISCOUNT_THRESHOLD_CENTS = 50_000;
const VIP_DISCOUNT_RATE = 0.10;
const FREE_SHIPPING_THRESHOLD_CENTS = 100_000;
const STANDARD_SHIPPING_CENTS = 5_000;
```

Tên constant làm lộ policy và đơn vị. Đừng đặt một constant chung tên LIMIT nếu có nhiều loại threshold.

### 5.2. Extract các quyết định có nghĩa

```ts
function calculateDiscountCents(
  subtotalCents: number,
  isVip: boolean
): number {
  if (!isVip || subtotalCents < VIP_DISCOUNT_THRESHOLD_CENTS) {
    return 0;
  }

  return Math.floor(subtotalCents * VIP_DISCOUNT_RATE);
}

function calculateShippingCents(subtotalCents: number): number {
  return subtotalCents >= FREE_SHIPPING_THRESHOLD_CENTS
    ? 0
    : STANDARD_SHIPPING_CENTS;
}
```

Tên hàm trả lời “đang quyết định điều gì?”. Nếu helper chỉ tên lại cú pháp như checkCondition hoặc doCalculation, nó chưa làm rõ intent.

### 5.3. Ghép lại trong hàm điều phối thuần

```ts
function calculateInvoice(input: CheckoutInput): InvoiceCalculation {
  const subtotalCents = calculateSubtotalCents(input.items);
  const discountCents = calculateDiscountCents(
    subtotalCents,
    input.customer.isVip
  );
  const shippingCents = calculateShippingCents(subtotalCents);

  return {
    subtotalCents,
    discountCents,
    shippingCents,
    totalCents: subtotalCents - discountCents + shippingCents
  };
}
```

Nếu cần, calculateSubtotalCents giữ validation item và overflow check. Hãy test từng policy nhỏ và test hàm tổng hợp để bảo đảm chúng phối hợp đúng.

### 5.4. Không tạo abstraction quá sớm

Chưa cần DiscountEngineFactoryProvider nếu chỉ có một quy tắc discount ổn định. Khi có nhiều chương trình khuyến mãi với owner, lifecycle và điều kiện độc lập, có thể cân nhắc Strategy hoặc rule engine. Đợi đến khi variation thật sự xuất hiện và hiểu được contract.

## 6. Tạo seam để kiểm soát dependency khó kiểm thử

Không phải code cũ nào cũng có dependency được inject. Một method có thể gọi Date.now(), đọc environment variable, dùng singleton database hoặc gửi HTTP trực tiếp.

**Seam** là điểm mà ta có thể thay thế hoặc quan sát một dependency/hành vi mà không phải viết lại toàn bộ module.

### 6.1. Các dependency thường cần cô lập

| Dependency | Vấn đề khi gọi trực tiếp | Seam thường dùng |
| --- | --- | --- |
| Clock/system time | Test phụ thuộc thời điểm chạy | Clock.now() hoặc truyền timestamp |
| Random | Test không ổn định | Random source được inject |
| Database | Test cần hạ tầng và dữ liệu | Repository interface/adapter |
| HTTP/API | Test phụ thuộc network | Gateway/client adapter |
| Filesystem | Khó cô lập đường dẫn và permission | File port hoặc temp directory |
| Environment/config | Test phụ thuộc máy chạy | Config object được truyền |
| Queue/event bus | Side effect khó xác nhận | Publisher interface/outbox |
| Global singleton | State rò giữa test | Composition root và dependency injection |

Không phải mọi dependency cần interface riêng. Với một hàm nhỏ, truyền value hoặc callback là đủ.

### 6.2. Ví dụ cô lập system clock

Code cũ:

```ts
function isWithinCancellationWindow(createdAtMs: number): boolean {
  return Date.now() - createdAtMs < 24 * 60 * 60 * 1000;
}
```

Hàm này khó test tại boundary vì phụ thuộc thời điểm thực. Có thể truyền nowMs:

```ts
function isWithinCancellationWindow(
  createdAtMs: number,
  nowMs: number
): boolean {
  return nowMs - createdAtMs < 24 * 60 * 60 * 1000;
}
```

Caller lấy clock; policy nhận value thuần. Nếu nhiều use case cần clock và quy tắc thống nhất, có thể tạo interface:

```ts
interface Clock {
  nowMs(): number;
}

class SystemClock implements Clock {
  nowMs(): number {
    return Date.now();
  }
}

class FixedClock implements Clock {
  constructor(private readonly value: number) {}

  nowMs(): number {
    return this.value;
  }
}
```

Test có thể dùng FixedClock. Trong production, composition root cung cấp SystemClock.

### 6.3. Ví dụ bọc dependency global

Nếu code cũ gọi một SDK singleton, không cần thay mọi call site cùng lúc. Tạo adapter ở boundary, sau đó chuyển từng caller. Giữ contract ổn định để phần còn lại không cần biết SDK cụ thể.

### 6.4. Tránh mock quá sâu

Mock mọi method của object có thể khiến test chỉ xác nhận implementation gọi mock theo đúng thứ tự, không xác nhận behavior. Ưu tiên:
- Test hàm thuần bằng input/output.
- Test adapter với fake server/database hoặc contract test.
- Test orchestration qua port ở boundary.
- Test end-to-end cho một số luồng quan trọng.

## 7. Giữ side effect và thứ tự xử lý an toàn

Khi tách code, đừng vô tình đổi thứ tự của thao tác có side effect.

Trong checkout ví dụ, legacy code save invoice trước khi send receipt. Nếu notifier lỗi, invoice có thể đã tồn tại. Đổi thành send trước save sẽ tạo một behavior khác.

### 7.1. Test thứ tự khi thứ tự là contract

```ts
class OrderedRepository implements InvoiceRepository {
  constructor(private readonly events: string[]) {}

  async save(): Promise<void> {
    this.events.push("save");
  }
}

class OrderedNotifier implements ReceiptNotifier {
  constructor(private readonly events: string[]) {}

  async send(): Promise<void> {
    this.events.push("send");
  }
}

it("saves the invoice before sending the receipt", async () => {
  const events: string[] = [];
  const service = new CheckoutService(
    new OrderedRepository(events),
    new OrderedNotifier(events)
  );

  await service.checkout({
    customer: { isVip: false },
    items: [{ sku: "A", unitPriceCents: 1_000, quantity: 1 }]
  });

  expect(events).toEqual(["save", "send"]);
});
```

Đây là test minh họa thứ tự. Nếu contract thực tế cho phép asynchronous notification qua outbox, test nên kiểm tra transaction ghi invoice và outbox cùng nhau thay vì bắt buộc notifier gửi đồng bộ.

### 7.2. Failure path cũng là behavior

Xem xét:
- Repository save thất bại: notifier có được gọi không?
- Notifier thất bại sau save: caller nhận lỗi gì?
- Retry checkout có tạo invoice trùng không?
- Có idempotency key không?
- Event/email có thể gửi hai lần không?
- Transaction có rollback cả dữ liệu liên quan không?

Không thay đổi semantics lỗi và retry khi chỉ định tách hàm tính toán.

### 7.3. Khi cần thay đổi side effect, tách thành một nhiệm vụ có chủ đích

Nếu phát hiện notifier đồng bộ gây latency, chuyển sang outbox có thể là cải thiện tốt. Nhưng đó là thay đổi kiến trúc/behavior riêng: cần transaction, worker, retry, deduplication, observability và delivery semantics. Đừng lén đưa vào cùng một bước Extract Function.

## 8. Chuyển caller từng bước

Sau khi có hàm hoặc abstraction mới, chưa cần xóa ngay toàn bộ đường cũ nếu nhiều caller phụ thuộc.

### 8.1. Chuyển một caller trước

Ví dụ, controller dùng CheckoutService mới nhưng worker cũ vẫn gọi legacy path. Chuyển từng caller:
1. Ghi lại contract caller.
2. Thay implementation phía sau cùng API.
3. Chạy test caller.
4. Theo dõi behavior trong canary nếu rủi ro cao.
5. Chuyển caller tiếp theo.
6. Xác nhận không còn call site cũ.

### 8.2. Adapter giữ API cũ

Nếu có nhiều consumer, giữ adapter có cùng signature và delegate sang implementation mới:

```ts
class LegacyCheckoutAdapter {
  constructor(private readonly checkout: CheckoutService) {}

  async placeOrder(input: CheckoutInput): Promise<Invoice> {
    return this.checkout.checkout(input);
  }
}
```

Adapter hữu ích khi caller chưa thể cập nhật cùng lúc. Đặt deprecation note, owner và điều kiện xóa; không để adapter tồn tại mãi mà không ai kiểm soát.

### 8.3. Branch by Abstraction

Với một implementation lớn, tạo seam hoặc interface ổn định rồi chuyển dần implementation phía sau. Các caller tiếp tục gọi abstraction trong khi team thay thế logic. Khi mọi caller đã chuyển và behavior mới được xác minh, xóa implementation cũ.

Không cần tạo interface cho một hàm thuần nếu caller có thể gọi trực tiếp. Chọn abstraction phù hợp với boundary và khả năng thay thế thực tế.

### 8.4. Strangler pattern cho module lớn

Nếu module cũ phục vụ nhiều use case, có thể đưa một use case ra module mới, giữ façade/router chuyển request đến path mới hoặc cũ. Chuyển dần từng use case và đo usage. Chỉ xóa module cũ khi không còn traffic và dữ liệu/contract đã được xử lý.

## 9. Làm việc với test legacy chưa ổn định

Có trường hợp test hiện tại flaky hoặc phụ thuộc môi trường. Không nên bỏ hết test rồi refactor.

### 9.1. Phân loại test hiện tại

- **Reliable:** chạy ổn định, có assertion hữu ích.
- **Flaky:** cùng commit nhưng kết quả lúc pass lúc fail.
- **Slow:** chạy lâu do tích hợp nhiều dependency.
- **Brittle:** kiểm tra implementation detail, đổi tên method là fail.
- **Missing:** chưa có test cho behavior quan trọng.

Giữ test reliable làm safety net. Với flaky test, xác định nguyên nhân và ghi nhận; không dùng nó làm bằng chứng duy nhất. Với brittle test, thay assertion bằng contract/output khi phù hợp.

### 9.2. Test characterization bằng golden master

Với output phức tạp, có thể ghi snapshot/golden master của input đại diện rồi so sánh output trước/sau. Cần:
- Loại bỏ timestamp, ID ngẫu nhiên và field không ổn định.
- Chuẩn hóa ordering nếu thứ tự không thuộc contract.
- Giữ fixture nhỏ, có tên giải thích scenario.
- Review thay đổi snapshot bằng người hiểu domain.
- Không tự động cập nhật snapshot để làm test pass.

Golden master giúp phát hiện thay đổi, nhưng không chứng minh output hiện tại là đúng.

### 9.3. Test trên dữ liệu đại diện

Chọn fixture:
- Giá trị bình thường.
- Boundary.
- Empty/null nếu hợp lệ.
- Dữ liệu lịch sử.
- Input lỗi.
- Giá trị lớn/nhỏ.
- Nhiều tenant/currency/locale nếu liên quan.

Không cần tạo hàng nghìn fixture trùng nhau. Chọn các trường hợp phân biệt được rule.

### 9.4. Bảo vệ hành vi chưa biết

Nếu không thể xác định semantics của một nhánh, đừng đoán. Hãy:
- Tìm caller và lịch sử.
- Hỏi owner.
- Tạo test mô tả kết quả quan sát được.
- Ghi rõ giả định.
- Trì hoãn thay đổi behavior đó cho đến khi contract được xác nhận.

## 10. Một chuỗi commit có thể review

Chia commit theo mục tiêu giúp reviewer và người vận hành hiểu thay đổi.

| Commit | Mục tiêu | Kết quả mong đợi |
| --- | --- | --- |
| 1. Add characterization tests | Ghi lại behavior quan trọng | Test pass trên code cũ |
| 2. Extract pure calculation | Tách logic không I/O | Output không đổi |
| 3. Delegate service to function | Service chỉ orchestration | Side effect và thứ tự giữ nguyên |
| 4. Add boundary tests | Khóa ngưỡng và invalid input | Test mới mô tả contract |
| 5. Migrate one caller | Chuyển một đường đi | Caller mới dùng API mới |
| 6. Remove legacy path | Xóa code không còn caller | Không còn duplicate path |
| 7. Update docs/metrics | Cập nhật owner và follow-up | Dễ duy trì sau merge |

Không bắt buộc mỗi hàng là một commit riêng. Nếu commit quá nhỏ làm khó hiểu hoặc repo dùng squash, vẫn giữ các bước logic rõ trong diff và PR description.

### 10.1. Mỗi bước nên giữ repository ở trạng thái xanh

Sau mỗi thay đổi:
- Build/compile.
- Chạy unit tests liên quan.
- Chạy integration/contract tests khi boundary bị ảnh hưởng.
- Kiểm tra lint/typecheck nếu dự án yêu cầu.
- Review diff.
- Commit khi bước có ý nghĩa và trạng thái ổn định.

Nếu một bước làm test fail, sửa hoặc rollback bước đó trước khi tiếp tục thêm thay đổi khác.

### 10.2. Không dùng commit để che diff khó review

Squash cuối cùng không thay thế việc giữ lịch sử làm việc dễ hiểu. Một diff có 50 file formatting, rename và policy change cùng lúc vẫn khó review dù chỉ có một commit.

## 11. Kiểm thử theo lớp

Không cần mọi refactoring đều có full end-to-end suite. Chọn loại test theo ranh giới bị thay đổi.

| Loại test | Kiểm tra gì? | Khi hữu ích |
| --- | --- | --- |
| **Unit** | Policy/hàm thuần, boundary, error | Extract Function, Move Method, tách rule |
| **Integration** | Repository, transaction, adapter và database | Đổi persistence boundary hoặc side effect |
| **Contract** | API/event input-output giữa consumer/provider | Đổi DTO, schema hoặc adapter |
| **End-to-end** | Luồng nghiệp vụ qua nhiều thành phần | Thay orchestration hoặc critical user journey |
| **Architecture** | Dependency direction và module boundary | Move Class, tách layer, giảm coupling |

### 11.1. Unit test không thay integration test

Hàm calculateInvoice có thể pass unit tests nhưng repository mapping sai column hoặc transaction không commit. Khi thay adapter/persistence, cần integration test phù hợp.

### 11.2. Integration test không cần bao phủ mọi nhánh policy

Nếu policy thuần có nhiều boundary, unit tests nhanh hơn và rõ hơn. Integration tests nên tập trung vào contract giữa các thành phần.

### 11.3. End-to-end test cần chọn luồng đại diện

Một số E2E cho checkout thành công, lỗi validation và failure path quan trọng có thể đủ. Không dùng E2E để thay tất cả unit tests vì test chậm và khó chẩn đoán.

### 11.4. Test architecture sau khi chuyển dependency

Nếu mục tiêu là domain không phụ thuộc ORM, có thể dùng dependency rule hoặc architecture test để ngăn import persistence model vào domain. Test phải phản ánh boundary thật, không tạo quy tắc chỉ để bắt mọi class theo một pattern.

## 12. Kiểm soát rủi ro khi refactor production

Một refactor cấu trúc có thể deploy như thay đổi bình thường nếu behavior giữ nguyên và blast radius nhỏ. Với luồng nhạy cảm, cần thêm guardrail.

### 12.1. Chọn mức rollout theo rủi ro

| Phạm vi | Cách triển khai thường phù hợp |
| --- | --- |
| Hàm thuần, private, có test tốt | Merge và deploy qua pipeline thông thường |
| Một use case nội bộ | Chuyển một caller, theo dõi lỗi |
| API nhiều consumer | Compatibility adapter, version/deprecation |
| Database schema lớn | Expand/backfill/verify/switch/contract |
| Payment hoặc side effect không idempotent | Canary, idempotency, reconciliation và rollback plan |
| Nhiều service/event consumers | Contract versioning, consumer-first khi cần, telemetry |

### 12.2. Feature flag cần có vòng đời

Một flag nên có:
- Mục đích và path nó điều khiển.
- Owner.
- Default an toàn.
- Metric để đánh giá.
- Điều kiện bật/tắt.
- Thời điểm xóa.

Flag không thay thế test hoặc compatibility. Nếu hai path có behavior khác nhau, test cả hai và so sánh output trên input đại diện.

### 12.3. Shadow comparison

Có thể chạy path cũ và mới trên cùng input, trả kết quả từ path cũ trong giai đoạn đầu, rồi ghi mismatch metric. Chỉ làm khi cả hai path an toàn để thực thi và không tạo side effect trùng.

Với hàm thuần:

```ts
function compareInvoiceCalculations(
  oldResult: InvoiceCalculation,
  newResult: InvoiceCalculation
): boolean {
  return oldResult.subtotalCents === newResult.subtotalCents
    && oldResult.discountCents === newResult.discountCents
    && oldResult.shippingCents === newResult.shippingCents
    && oldResult.totalCents === newResult.totalCents;
}
```

Không chạy đồng thời hai implementation nếu chúng ghi database, gửi email hoặc phát event. Shadow path phải chỉ đọc/tính toán hoặc dùng sandbox có kiểm soát.

### 12.4. Stop condition và rollback

Đặt điều kiện dừng trước rollout:
- Output mismatch vượt ngưỡng.
- Error rate tăng.
- Latency vượt SLO.
- Duplicate notification hoặc duplicate charge.
- Data integrity check fail.
- Consumer compatibility error.
- Alert quan trọng không hoạt động.

Rollback có thể là chuyển caller về adapter cũ hoặc tắt flag. Nhưng nếu refactor có migration dữ liệu, rollback code không tự khôi phục dữ liệu; cần kế hoạch forward fix/restore riêng.

## 13. Áp dụng từng bước cho các code smell

### 13.1. Long Method

Cách làm:
1. Xác định các đoạn theo trách nhiệm hoặc decision.
2. Viết characterization tests cho output và side effect.
3. Extract một đoạn có tên diễn đạt policy.
4. Chạy test sau mỗi lần extract.
5. Chỉ tiếp tục khi tên và ranh giới đã rõ.
6. Dừng khi method điều phối đọc được; không cần ép số dòng xuống một ngưỡng.

Dấu hiệu bước đầu có ích: một policy có thể test riêng mà không phải khởi tạo toàn bộ service.

### 13.2. Large Class

Cách làm:
1. Liệt kê các lý do thay đổi và caller.
2. Xác định nhóm state/invariant thuộc cùng owner.
3. Tạo characterization tests ở public behavior.
4. Extract một trách nhiệm có boundary ổn định.
5. Chuyển một caller.
6. Xóa state/method cũ khi không còn sử dụng.

Không tách class chỉ theo số field hoặc method. Nếu các phần luôn thay đổi cùng nhau và bảo vệ một invariant, giữ chúng gần nhau có thể đúng.

### 13.3. Duplicate Code

Cách làm:
1. Mở từng fragment đầy đủ, không chỉ đoạn scanner báo.
2. So sánh input, output, error, side effect và owner.
3. Viết test độc lập cho contract chung.
4. Extract phần policy thực sự giống nhau.
5. Giữ variation có tên trong caller/strategy.
6. Chuyển từng call site và xác minh không thay đổi semantics.

Không gộp hai đoạn chỉ vì token giống nhau. Nếu hai bounded context có nhịp thay đổi khác nhau, giữ riêng có thể giảm coupling.

### 13.4. Feature Envy

Cách làm:
1. Xác định object nào sở hữu dữ liệu và invariant.
2. Xem method đang hỏi nhiều field hay chỉ tạo projection.
3. Viết test cho behavior và quyền sở hữu state.
4. Move Method hoặc đưa policy về object owner nếu hợp lý.
5. Giữ adapter ở boundary nếu logic phụ thuộc framework.
6. Kiểm tra dependency direction sau khi chuyển.

Không move method chỉ vì số field truy cập lớn; cần hiểu owner và contract.

### 13.5. Shotgun Surgery

Cách làm:
1. Dùng PR history/search để xác định các file thường đổi cùng một policy.
2. Tìm nguồn quyết định và owner.
3. Viết test cho invariant chung.
4. Tạo một policy/service có owner rõ nếu semantics thực sự chung.
5. Chuyển caller theo nhóm.
6. Theo dõi usage và xóa đường cũ sau khi không còn caller.

Nếu nhiều file đổi vì một feature có nhiều adapter hợp lệ, không nhất thiết phải gom tất cả vào một module.

## 14. Đo kết quả của từng bước

Đừng chỉ đo số dòng giảm hoặc số class mới. Hãy quay lại vấn đề ban đầu.

| Mục tiêu | Bằng chứng trước/sau |
| --- | --- |
| Tách policy khỏi I/O | Hàm policy test được không cần DB/network |
| Giảm Duplicate Code | Số nơi quyết định cùng một rule giảm; không tăng coupling sai |
| Giảm Feature Envy | Invariant được thực thi tại owner phù hợp |
| Giảm Shotgun Surgery | Một thay đổi policy cần sửa ít caller hơn |
| Tăng khả năng kiểm thử | Test nhanh, ổn định, có boundary/failure coverage |
| Giảm rủi ro deploy | Compatibility matrix và rollback path được kiểm chứng |
| Tăng khả năng review | Diff nhỏ, từng bước có mục tiêu, ít file không liên quan |

### 14.1. Metric không thay thế review

Các metric như LOC, cyclomatic complexity, duplication density, coverage và test duration giúp quan sát xu hướng. Chúng không chứng minh thiết kế tốt.

Ví dụ:
- LOC giảm nhưng abstraction tăng có thể làm flow khó theo dõi.
- Coverage tăng nhưng assertion yếu không tăng safety.
- Duplication density giảm do thêm code không liên quan không có nghĩa clone đã được xử lý.
- Complexity của một method giảm nhưng complexity bị chuyển sang nhiều helper có thể không tạo lợi ích.

### 14.2. Theo dõi một vài thay đổi tiếp theo

Giá trị refactoring thường rõ hơn khi team thực hiện feature tương tự lần nữa. Theo dõi:
- Số file/caller phải sửa.
- Thời gian từ bắt đầu đến test pass.
- Số vòng review/rework.
- Lỗi regression liên quan.
- Thời gian chạy test cần thiết.
- Mức độ hiểu contract của người mới.

Không khẳng định hiệu quả chỉ từ một PR. Ghi baseline và đánh giá sau một số thay đổi đại diện.

## 15. Workflow refactoring mã cũ bằng bước nhỏ

```mermaid
flowchart TD
    A["Chọn một vấn đề cụ thể và phạm vi nhỏ"] --> B["Khảo sát caller, contract, data và side effects"]
    B --> C["Viết characterization/boundary tests"]
    C --> D{"Behavior đã đủ rõ?"}
    D -- "Chưa" --> E["Tìm history, hỏi owner, bổ sung fixture"]
    E --> C
    D -- "Rồi" --> F["Tạo seam cho dependency khó kiểm soát"]
    F --> G["Extract một policy/trách nhiệm"]
    G --> H["Chạy tests và review diff"]
    H --> I{"Behavior được giữ và bước có ích?"}
    I -- "Không" --> J["Điều tra, sửa hoặc rollback bước này"]
    J --> F
    I -- "Có" --> K["Chuyển một caller và kiểm tra"]
    K --> L{"Còn đường cũ?"}
    L -- "Có" --> K
    L -- "Không" --> M["Xóa code cũ và đo kết quả"]
    M --> N["Ghi follow-up/owner nếu còn nợ"]
```

### Bước 1 — Chọn một mục tiêu có thể kiểm chứng

Không chọn “làm sạch cả module”. Chọn một policy, một caller hoặc một trách nhiệm đang gây chi phí cụ thể.

### Bước 2 — Khảo sát contract

Đọc code, caller, tests, data, error và side effects. Xác định những gì phải giữ nguyên.

### Bước 3 — Tạo safety net

Viết characterization tests, boundary tests và failure-path tests phù hợp. Nếu behavior chưa rõ, dừng để xác nhận thay vì tự đoán.

### Bước 4 — Tạo seam

Cô lập dependency global hoặc hạ tầng chỉ khi nó cản trở kiểm thử/thay thế. Dùng injection, adapter hoặc truyền value.

### Bước 5 — Thực hiện một refactoring nhỏ

Extract Function, Move Method, Introduce Parameter Object, Replace Conditional with Polymorphism hoặc kỹ thuật khác chỉ khi nó giải quyết đúng vấn đề.

### Bước 6 — Kiểm chứng ngay

Chạy test liên quan, build/typecheck và xem diff. Nếu behavior thay đổi ngoài dự kiến, dừng và điều tra.

### Bước 7 — Chuyển caller

Chuyển một caller, xác minh contract và tiếp tục. Dùng adapter/flag khi có version overlap hoặc consumer khó cập nhật cùng lúc.

### Bước 8 — Xóa đường cũ

Chỉ xóa code cũ sau khi search và telemetry xác nhận không còn caller. Không để hai implementation cùng được dùng không kiểm soát.

### Bước 9 — Đo lại

Đối chiếu tiêu chí ban đầu: testability, change amplification, defect risk, review effort hoặc deploy safety.

### Bước 10 — Ghi nhận phần còn lại

Follow-up phải có owner, trigger và acceptance criteria. Không mở rộng refactor vô hạn chỉ vì còn code chưa hoàn hảo.

## 16. Bài tập vận dụng

### Bài tập A — Một method chứa cả tính toán và I/O

Một method 150 dòng đọc database, tính discount và gửi email. Bước đầu tiên nên là gì?

*Gợi ý:* Khảo sát caller/contract/side effects, viết characterization tests. Sau đó tách phép tính thuần; giữ thứ tự database và email.

### Bài tập B — Không có test cho legacy code

Bạn cần thay một method nhưng chưa có test. Có nên rewrite ngay?

*Gợi ý:* Chọn input đại diện, ghi output/error/side effects bằng characterization tests. Nếu behavior chưa rõ, hỏi owner và tách behavior change riêng.

### Bài tập C — Test ghi nhận behavior sai

Characterization test cho thấy discount bị làm tròn sai so với policy được duyệt. Có nên giữ test đó?

*Gợi ý:* Giữ test để ghi nhận hiện trạng trong quá trình refactor nếu cần; thêm test đích theo policy đúng và nêu rõ bugfix. Không coi output cũ là contract đúng.

### Bài tập D — Extract Function làm test dễ hơn

Một method validation có ba nhánh độc lập. Có nên extract cả ba?

*Gợi ý:* Extract phần có khái niệm và contract riêng, chạy test sau mỗi bước. Dừng khi method điều phối đã dễ đọc; không chạy theo số helper.

### Bài tập E — Global clock làm test flaky

Một policy gọi Date.now() và test chỉ pass vào một số thời điểm. Cách tạo seam?

*Gợi ý:* Truyền nowMs hoặc inject Clock. Test boundary với FixedClock; production dùng SystemClock ở composition root.

### Bài tập F — Repository singleton

Một class gọi static Database.current() trong nhiều method. Nên thay toàn bộ cùng lúc?

*Gợi ý:* Tạo repository adapter hoặc constructor dependency tại boundary, chuyển từng use case và giữ API ổn định. Không đổi tất cả caller nếu chưa cần.

### Bài tập G — Duplicate Code giữa hai domain

Hai module có đoạn tính phí giống nhau nhưng khác currency rounding và owner. Có nên tạo shared helper?

*Gợi ý:* So sánh semantics, unit, rounding, change history và ownership. Chỉ chia sẻ invariant thực sự chung; giữ riêng phần policy khác nhau.

### Bài tập H — Refactor thay đổi thứ tự side effect

Trước đây lưu invoice rồi gửi email; sau khi tách service, email được gửi trước save. Test nào cần có?

*Gợi ý:* Test orchestration order và failure path. Nếu muốn đổi sang outbox, coi đó là behavior/architecture change riêng với transaction và retry design.

### Bài tập I — Một class có nhiều trách nhiệm

Class 400 dòng có persistence, mapping, validation và policy. Tách thành bốn class ngay?

*Gợi ý:* Liệt kê lý do thay đổi, caller và invariants; chọn một responsibility có boundary rõ, tạo test và chuyển từng caller.

### Bài tập J — Test snapshot thay đổi

Sau refactor, snapshot output khác do timestamp và random ID. Có thể update snapshot tự động?

*Gợi ý:* Chuẩn hóa nondeterministic fields, xác nhận phần khác biệt thuộc contract hay không, review fixture. Không auto-accept thay đổi snapshot.

### Bài tập K — Caller nằm ngoài repository

API field cũ có consumer mobile không thể deploy cùng lúc. Có thể xóa field ngay sau khi server chuyển sang model mới?

*Gợi ý:* Giữ adapter/alias, đo usage theo client version, deprecation window và xác nhận owner trước contract.

### Bài tập L — Test pass nhưng production lỗi

Unit tests pass sau khi extract policy, nhưng integration test phát hiện transaction không commit. Điều đó nói gì?

*Gợi ý:* Unit test chứng minh logic thuần trong phạm vi test; integration test kiểm tra adapter/transaction boundary. Bổ sung test đúng tầng và kiểm tra wiring.

### Bài tập M — Refactor kéo dài

Một task ban đầu tách policy nhưng sau đó phát sinh đề xuất đổi framework, format toàn thư mục và chuyển database. Nên làm gì?

*Gợi ý:* Quay lại mục tiêu ban đầu. Tách các đề xuất độc lập thành follow-up có bằng chứng; giữ PR nhỏ và review được.

### Bài tập N — Xóa legacy path

Một adapter cũ không được gọi trong unit tests nhưng chưa có telemetry production. Có thể xóa?

*Gợi ý:* Kiểm tra external callers, scheduled jobs, reflection/config wiring và runtime usage. Không dựa vào unit tests hoặc search đơn lẻ để kết luận không còn consumer.

### Phiếu kế hoạch refactoring từng bước

```text
Mục tiêu:                     Vấn đề cụ thể cần giảm
Phạm vi:                      Method, policy, caller hoặc adapter
Evidence:                     Bug, PR history, caller, metric, test
Behavior cần giữ:             Input, output, errors, side effects
Behavior cần đổi:             Quy tắc mới đã được owner xác nhận
Dependencies:                 DB, clock, network, filesystem, globals
Characterization tests:       Fixture, boundary, failure path
Seam:                         Parameter, port, adapter hoặc fake
Refactoring step:             Một thay đổi cấu trúc có tên
Caller migration:             Caller nào chuyển ở bước này
Verification:                 Unit, integration, contract, E2E
Rollback:                     Cách quay lại trạng thái an toàn
Acceptance:                   Bằng chứng đạt mục tiêu
Remaining debt:               Follow-up, owner và trigger
```

## Ghi nhớ

**Tái cấu trúc mã cũ an toàn bằng cách khóa behavior, tạo seam cần thiết, thay đổi một trách nhiệm mỗi lần và kiểm chứng ngay sau từng bước.** Bắt đầu từ một vấn đề cụ thể; khảo sát caller, contract, dữ liệu và side effect; viết characterization tests trước khi di chuyển logic; tách phép tính thuần khỏi I/O; chuyển caller từng bước; giữ thứ tự và semantics; chỉ xóa đường cũ khi đã xác nhận không còn consumer. Dùng unit, integration, contract và end-to-end tests đúng tầng. Chia diff/commit để mỗi bước có thể review và rollback. Kết quả tốt không phải là rewrite nhanh hay giảm số dòng, mà là **mỗi thay đổi nhỏ đều có bằng chứng rằng behavior được bảo vệ và cấu trúc trở nên dễ thay đổi hơn**.
