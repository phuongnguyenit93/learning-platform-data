# Đánh giá kiểm thử cần dựng quá nhiều đối tượng để gọi một hành vi nhỏ

Một lập trình viên muốn kiểm tra quy tắc giảm giá 10% cho khách hàng thân thiết. Nhưng để gọi được method tính giảm giá, bài test phải tạo một CheckoutService, OrderRepository, CustomerRepository, CouponRepository, InventoryGateway, PaymentGateway, TaxPolicy, ShippingPolicy, Clock, EventPublisher và Logger. Hầu hết đối tượng chỉ được tạo để thỏa mãn constructor; assertion cuối cùng chỉ kiểm tra một con số.

Đây là dấu hiệu **test setup quá nặng (excessive test setup / fixture setup friction)**: chi phí dựng bối cảnh kiểm thử lớn hơn nhiều so với hành vi cần xác minh. Tình trạng này có thể xuất phát từ một test đang đi qua quá nhiều tầng, một class có quá nhiều dependency, một hành vi nhỏ bị trộn vào orchestration lớn, hoặc một fixture không có cách tạo dữ liệu hợp lệ gọn gàng.

Tuy nhiên, số lượng object trong test không tự động chứng minh production code có thiết kế xấu. Một integration test thực sự có thể cần database, message broker và nhiều adapter. Câu hỏi đúng là: **test này muốn xác minh điều gì, và những đối tượng nào thực sự cần thiết để xác minh điều đó?**

Bài học thuộc chương **Kiểm thử và chẩn đoán** của học phần **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Học phần rèn cách nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery bằng ngữ cảnh, test và chỉ số, rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc. Trong bài này, ta dùng chi phí setup như một tín hiệu để tìm trách nhiệm bị trộn, dependency không cần thiết và ranh giới test chưa phù hợp; sau đó giảm setup bằng cách tách hành vi thuần, dùng fake/fixture có chủ đích và giữ integration test ở đúng tầng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện test phải dựng quá nhiều object chỉ để gọi một hành vi nhỏ.
2. Phân biệt setup nặng do production class có quá nhiều dependency với setup nặng vì test đang kiểm tra một luồng tích hợp rộng.
3. Xác định hành vi nào có thể kiểm thử độc lập bằng function, value object hoặc domain policy.
4. Dùng test data builder, fixture và object mother mà không che giấu dữ kiện quan trọng.
5. Chọn stub, fake, mock hoặc integration fixture theo mục tiêu của test.
6. Refactor một service có nhiều trách nhiệm thành policy/use case với dependency rõ.
7. Tránh các cách sửa giả tạo như làm mọi dependency optional, dùng null object không đúng semantics hoặc mock mọi class.
8. Đánh giá hiệu quả bằng độ dễ đọc của test, số dependency cần dựng, mức độ cô lập và khả năng phát hiện lỗi.

## 2. Test setup là gì?

**Test setup** là phần chuẩn bị dữ liệu và collaborator trước khi thực hiện hành vi cần kiểm tra. Nó có thể gồm:

- Tạo object hoặc aggregate với trạng thái hợp lệ.
- Khởi tạo fake repository hoặc stub dependency.
- Cấu hình clock, feature flag hoặc policy.
- Tạo dữ liệu trong database test.
- Khởi động server, broker hoặc container cho integration test.
- Đăng ký handler và cấu hình dependency injection.

Setup là phần cần thiết của test. Nó chỉ trở thành vấn đề khi có nhiều thành phần không liên quan tới hành vi đang kiểm tra, khi người đọc phải hiểu một object graph dài mới thấy assertion có ý nghĩa gì, hoặc khi thay đổi constructor production làm hỏng hàng loạt test không liên quan.

### 2.1. Ví dụ setup và hành vi

~~~ts
const order = makeOrder();
const customer = makeLoyalCustomer();
const coupon = makeActiveCoupon();
const policy = new DiscountPolicy();

const result = policy.discountCents({
  subtotalCents: order.subtotalCents,
  customerTier: customer.tier,
  coupon
});

assert.equal(result, 1_000);
~~~

Setup ở đây tạo đúng dữ liệu đầu vào cho quy tắc giảm giá. Nó không cần dựng payment gateway, shipment provider hay event broker vì hành vi này không phụ thuộc các thành phần ấy.

### 2.2. Một test có setup dài chưa chắc sai

Test tạo đơn hàng qua HTTP, ghi database, phát event và kiểm tra consumer nhận event có thể cần nhiều đối tượng. Đó là phạm vi integration hoặc end-to-end. Nếu mục tiêu là kiểm tra toàn luồng, việc dựng nhiều thành phần có thể hợp lý.

Ngược lại, nếu mục tiêu chỉ là kiểm tra phép tính 10% nhưng test phải boot cả ứng dụng, setup có thể đang ở sai tầng.

## 3. Dấu hiệu nhận diện excessive test setup

| Dấu hiệu | Câu hỏi chẩn đoán |
| --- | --- |
| Một assertion nhưng tạo rất nhiều object | Có thể test đang gọi một tầng quá cao? |
| Nhiều mock chỉ trả dữ liệu mặc định | Các dependency này có tham gia hành vi không? |
| Thay đổi constructor làm hỏng nhiều test | Test có phụ thuộc cấu trúc nội bộ hơn là hành vi? |
| Fixture có hàng chục field không liên quan | Có thể dữ liệu test đang quá rộng? |
| Phải cấu hình nhiều feature flag để gọi một method | Method có đang trộn nhiều use case? |
| Test cần database/network dù chỉ kiểm tra phép tính | Có thể tách logic thuần hoặc dùng fake? |
| Test helper rất phức tạp để tạo một object hợp lệ | Domain model có factory hoặc test builder rõ ràng chưa? |
| Setup che khuất điều kiện quan trọng | Người đọc có nhận ra dữ kiện làm test thành công/thất bại không? |

### 3.1. Tín hiệu từ constructor

Một class cần nhiều dependency có thể đang làm nhiều việc, nhưng không phải lúc nào cũng vậy. Application service điều phối một quy trình có thể cần vài port khác nhau. Điều đáng điều tra là:

- Một method chỉ dùng một hoặc hai dependency, nhưng class phải nhận rất nhiều dependency khác.
- Một nhóm dependency luôn được khởi tạo cùng nhau cho một trách nhiệm riêng.
- Nhiều test cho method A phải mock dependency chỉ được method B dùng.
- Mỗi thay đổi constructor buộc sửa fixture của nhiều hành vi không liên quan.

### 3.2. Tín hiệu từ fixture

Fixture có thể quá rộng nếu một test cho discount phải tạo:

- Địa chỉ giao hàng hợp lệ.
- Payment token.
- Shipment method.
- Invoice settings.
- Retry configuration.
- Logger và event bus.

Nếu những dữ kiện này không ảnh hưởng đến discount, chúng làm giảm khả năng đọc hiểu mà không tăng độ tin cậy của test.

## 4. Chẩn đoán trước khi refactor

Đừng vội giảm số object bằng cách xóa dependency hoặc thêm default. Trước tiên, hãy trả lời:

1. **Hành vi cần kiểm tra là gì?** Một phép tính, một quyết định nghiệp vụ, một orchestration hay toàn luồng?
2. **Đầu vào tối thiểu là gì?** Dữ liệu nào làm kết quả thay đổi?
3. **Dependency nào thực sự được gọi?** Dependency nào chỉ tồn tại vì constructor của class quá rộng?
4. **Có side effect nào cần xác minh?** Ghi database, phát event, gọi payment provider?
5. **Test đang ở tầng nào?** Unit, component, integration hay end-to-end?
6. **Setup lặp lại ở đâu?** Nhiều test cùng tạo một object graph giống nhau?
7. **Test thất bại vì lý do gì?** Assertion sai hay fixture hỏng vì một field không liên quan?

Setup là một triệu chứng để điều tra. Kết luận refactor phải dựa vào trách nhiệm và dependency thực tế của production code.

## 5. Ví dụ trước refactoring: CheckoutService có quá nhiều trách nhiệm

Giả sử service báo giá vừa đọc order/customer/coupon, tính discount, gọi tax và shipping, ghi log, phát event và kiểm tra feature flag.

### 5.1. Các hợp đồng phụ thuộc

~~~ts
type OrderLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  lines: readonly OrderLine[];
  couponCode: string | null;
}>;

type Customer = Readonly<{
  id: string;
  tier: "regular" | "loyal";
}>;

type Coupon = Readonly<{
  code: string;
  percentageOff: number;
  active: boolean;
}>;

interface OrderRepository {
  findById(id: string): Promise<Order | null>;
}

interface CustomerRepository {
  findById(id: string): Promise<Customer | null>;
}

interface CouponRepository {
  findByCode(code: string): Promise<Coupon | null>;
}

interface TaxPolicy {
  taxCents(taxableCents: number): number;
}

interface ShippingPolicy {
  shippingCents(order: Order): number;
}

interface InventoryGateway {
  isAvailable(order: Order): Promise<boolean>;
}

interface PaymentGateway {
  authorize(orderId: string, amountCents: number): Promise<void>;
}

interface EventPublisher {
  publish(event: unknown): Promise<void>;
}

interface Logger {
  info(message: string, context?: unknown): void;
}

interface Clock {
  now(): Date;
}
~~~

### 5.2. Một service vừa tính vừa điều phối

~~~ts
class CheckoutServiceBefore {
  constructor(
    private readonly orders: OrderRepository,
    private readonly customers: CustomerRepository,
    private readonly coupons: CouponRepository,
    private readonly taxes: TaxPolicy,
    private readonly shipping: ShippingPolicy,
    private readonly inventory: InventoryGateway,
    private readonly payment: PaymentGateway,
    private readonly events: EventPublisher,
    private readonly logger: Logger,
    private readonly clock: Clock
  ) {}

  async preview(orderId: string): Promise<number> {
    const order = await this.orders.findById(orderId);
    if (!order) throw new Error("ORDER_NOT_FOUND");

    const customer = await this.customers.findById(order.customerId);
    if (!customer) throw new Error("CUSTOMER_NOT_FOUND");

    const subtotalCents = order.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );

    let discountCents = 0;
    if (order.couponCode) {
      const coupon = await this.coupons.findByCode(order.couponCode);
      if (coupon?.active && customer.tier === "loyal") {
        discountCents = Math.floor(
          subtotalCents * coupon.percentageOff / 100
        );
      }
    }

    const taxableCents = subtotalCents - discountCents;
    const taxCents = this.taxes.taxCents(taxableCents);
    const shippingCents = this.shipping.shippingCents(order);
    this.logger.info("Order preview calculated", {
      orderId,
      at: this.clock.now()
    });

    return taxableCents + taxCents + shippingCents;
  }
}
~~~

Trong ví dụ, constructor có mười dependency. Method preview không dùng InventoryGateway, PaymentGateway, EventPublisher; nhưng test vẫn phải cung cấp chúng để tạo instance. Clock và Logger chỉ phục vụ telemetry, không ảnh hưởng phép tính. Coupon và customer được dùng để quyết định discount; TaxPolicy và ShippingPolicy tham gia tổng giá.

Ngoài setup nặng, service còn có thể đang gánh nhiều lý do thay đổi: tính giá, truy vấn dữ liệu, kiểm tra khách hàng, logging và điều phối. Đây là dấu hiệu cần xem xét **Large Class hoặc Divergent Change**, nhưng phải xác minh thêm các method khác và lịch sử thay đổi.

### 5.3. Test trước: dựng toàn bộ object graph

~~~ts
import assert from "node:assert/strict";

const before = new CheckoutServiceBefore(
  { async findById() {
    return {
      id: "ORD-1",
      customerId: "CUSTOMER-1",
      couponCode: "LOYAL10",
      lines: [{ unitPriceCents: 10_000, quantity: 1 }]
    };
  } },
  { async findById() {
    return { id: "CUSTOMER-1", tier: "loyal" };
  } },
  { async findByCode() {
    return { code: "LOYAL10", percentageOff: 10, active: true };
  } },
  { taxCents: () => 900 },
  { shippingCents: () => 2_000 },
  { async isAvailable() { return true; } },
  { async authorize() {} },
  { async publish() {} },
  { info() {} },
  { now: () => new Date("2026-01-01T00:00:00Z") }
);

assert.equal(await before.preview("ORD-1"), 11_900);
~~~

Test chỉ muốn xác nhận tổng tiền preview, nhưng phải tạo cả payment và inventory dependency. Chúng không giúp kiểm tra hành vi đang được assert. Đây là setup friction rõ ràng.

## 6. Phân biệt setup nặng do test sai tầng với setup nặng do thiết kế

Có ít nhất ba nguyên nhân khác nhau:

| Nguyên nhân | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| Test ở tầng quá cao | Muốn test một phép tính nhưng gọi endpoint hoặc boot app | Test phép tính ở domain/unit; giữ một số integration test cho luồng |
| Class có trách nhiệm/dependency quá rộng | Method nhỏ kéo theo dependency không liên quan | Extract policy/use case, thu hẹp constructor |
| Domain object cần nhiều invariant | Muốn tạo aggregate hợp lệ phải cung cấp nhiều dữ liệu nghiệp vụ | Dùng factory/builder rõ ràng, giữ invariant |

Không nên giải quyết cả ba bằng một test helper tổng quát. Nếu test cần tạo một Order hợp lệ với nhiều điều kiện nghiệp vụ, builder có thể giúp; nếu hành vi không cần Order hoàn chỉnh, hãy dùng input nhỏ hơn hoặc kiểm tra một policy thuần.

## 7. Refactor hành vi thuần thành DiscountPolicy

Phép tính discount trong ví dụ không cần repository, clock, event bus hoặc gateway. Nó chỉ cần subtotal, tier và coupon đã được xác minh. Hãy đưa quyết định này về một policy có input/output rõ.

### 7.1. Kiểu dữ liệu tối thiểu

~~~ts
type DiscountInput = Readonly<{
  subtotalCents: number;
  customerTier: "regular" | "loyal";
  coupon: Coupon | null;
}>;

function calculateDiscountCents(input: DiscountInput): number {
  if (input.subtotalCents < 0) {
    throw new Error("INVALID_SUBTOTAL");
  }
  if (!input.coupon || !input.coupon.active) return 0;
  if (input.customerTier !== "loyal") return 0;

  return Math.floor(
    input.subtotalCents * input.coupon.percentageOff / 100
  );
}
~~~

Hàm thuần không đọc database, thời gian hệ thống hoặc trạng thái global. Cùng input cho cùng kết quả, nên test không cần mock.

### 7.2. Test trực tiếp hành vi

~~~ts
const activeCoupon: Coupon = {
  code: "LOYAL10",
  percentageOff: 10,
  active: true
};

assert.equal(
  calculateDiscountCents({
    subtotalCents: 10_000,
    customerTier: "loyal",
    coupon: activeCoupon
  }),
  1_000
);

assert.equal(
  calculateDiscountCents({
    subtotalCents: 10_000,
    customerTier: "regular",
    coupon: activeCoupon
  }),
  0
);

assert.equal(
  calculateDiscountCents({
    subtotalCents: 10_000,
    customerTier: "loyal",
    coupon: null
  }),
  0
);
~~~

Giờ test chỉ cần một object input và coupon fixture. Nó không tạo service, repository, gateway hay event publisher. Test tập trung đúng quyết định nghiệp vụ.

### 7.3. Thêm validation ở đúng boundary

Trong hệ thống thật, percentageOff cần nằm trong miền hợp lệ, ví dụ từ 0 đến 100; subtotal phải là số nguyên an toàn; coupon đã được kiểm tra tenant, thời hạn và quyền áp dụng. Có thể validate coupon khi đọc hoặc bằng domain value object. Không nên để hàm thuần nhận dữ liệu untrusted mà mặc định mọi field đều hợp lệ.

## 8. Thu hẹp application use case theo trách nhiệm

Sau khi tách phép tính, use case preview chỉ cần những collaborator phục vụ luồng preview. PaymentGateway, InventoryGateway và EventPublisher không nên là dependency của class nếu preview không dùng chúng.

### 8.1. Hợp đồng của use case

~~~ts
type Quote = Readonly<{
  subtotalCents: number;
  discountCents: number;
  taxCents: number;
  shippingCents: number;
  totalCents: number;
}>;

interface QuoteRepository {
  findInput(orderId: string): Promise<{
    order: Order;
    customer: Customer;
    coupon: Coupon | null;
  } | null>;
}

class PreviewOrderUseCase {
  constructor(
    private readonly quotes: QuoteRepository,
    private readonly taxes: TaxPolicy,
    private readonly shipping: ShippingPolicy
  ) {}

  async execute(orderId: string): Promise<Quote> {
    const input = await this.quotes.findInput(orderId);
    if (!input) throw new Error("ORDER_NOT_FOUND");

    const subtotalCents = input.order.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );
    const discountCents = calculateDiscountCents({
      subtotalCents,
      customerTier: input.customer.tier,
      coupon: input.coupon
    });
    const taxableCents = subtotalCents - discountCents;
    const taxCents = this.taxes.taxCents(taxableCents);
    const shippingCents = this.shipping.shippingCents(input.order);

    return {
      subtotalCents,
      discountCents,
      taxCents,
      shippingCents,
      totalCents: taxableCents + taxCents + shippingCents
    };
  }
}
~~~

PreviewOrderUseCase vẫn cần ba dependency có ý nghĩa: dữ liệu cần cho báo giá, tax policy và shipping policy. Đây không phải dependency thừa chỉ vì test phải tạo chúng. Nếu một use case thật sự cần nhiều collaborator để điều phối một quy trình, không nên tách chỉ để constructor ngắn.

### 8.2. Tách dữ liệu truy vấn khỏi nhiều repository khi phù hợp

QuoteRepository trong ví dụ trả một projection gồm order, customer và coupon. Nó có thể phù hợp nếu preview luôn cần dữ liệu này cùng nhau và query được tối ưu. Nếu mỗi phần có consistency hoặc owner khác nhau, có thể giữ các port riêng. Không nên gộp repository chỉ để giảm một object trong test.

## 9. Test use case bằng fake thay vì mock mọi class

Fake là một implementation đơn giản có hành vi đủ dùng cho test. Nó thường giữ dữ liệu trong memory và thực hiện contract cơ bản.

### 9.1. Fake QuoteRepository

~~~ts
class InMemoryQuoteRepository implements QuoteRepository {
  constructor(
    private readonly value: Awaited<ReturnType<QuoteRepository["findInput"]>>
  ) {}

  async findInput() {
    return this.value;
  }
}

const quoteInput = {
  order: {
    id: "ORD-1",
    couponCode: "LOYAL10",
    lines: [{ unitPriceCents: 10_000, quantity: 1 }]
  },
  customer: { id: "CUSTOMER-1", tier: "loyal" as const },
  coupon: activeCoupon
};

const useCase = new PreviewOrderUseCase(
  new InMemoryQuoteRepository(quoteInput),
  { taxCents: taxable => Math.floor(taxable * 0.1) },
  { shippingCents: () => 2_000 }
);

const quote = await useCase.execute("ORD-1");
assert.equal(quote.totalCents, 11_900);
~~~

Fake giúp test use case mà không khởi động database hoặc network. Nó vẫn kiểm tra orchestration qua contract. Với các test cần xác minh SQL, transaction hoặc mapping ORM, fake không đủ; cần integration test cho repository thật.

### 9.2. Khi nào dùng stub?

Stub trả một giá trị được định trước để test đi qua một nhánh. Ví dụ TaxPolicy stub luôn trả 900 khi test cách use case cộng tổng. Stub không mô phỏng đầy đủ logic thật.

### 9.3. Khi nào dùng mock?

Mock hữu ích khi cần xác minh một tương tác có ý nghĩa, ví dụ PaymentGateway không được gọi khi đơn chưa đủ điều kiện. Không nên mock mọi class chỉ để kiểm tra method A gọi method B; test như vậy thường khóa implementation và dễ hỏng khi refactor.

### 9.4. Khi nào dùng spy?

Spy ghi nhận lời gọi hoặc đối số mà không thay toàn bộ hành vi. Nó hữu ích để kiểm tra event được phát đúng một lần hoặc logger nhận error code, nhưng không nên kiểm tra mọi lời gọi nội bộ không thuộc contract.

## 10. Test data builder và fixture

Khi domain object có nhiều field bắt buộc, builder giúp tạo dữ liệu hợp lệ nhanh hơn. Builder tốt phải làm rõ field nào được mặc định và field nào test đang chủ động thay đổi.

### 10.1. Builder có default hợp lệ

~~~ts
type OrderBuilderInput = Partial<Order> & {
  lines?: readonly OrderLine[];
};

function buildOrder(overrides: OrderBuilderInput = {}): Order {
  return {
    id: "ORD-TEST",
    customerId: "CUSTOMER-1",
    couponCode: null,
    lines: [{ unitPriceCents: 10_000, quantity: 1 }],
    ...overrides
  };
}

const regularOrder = buildOrder();
const orderWithCoupon = buildOrder({
  couponCode: "LOYAL10"
});
const highValueOrder = buildOrder({
  lines: [{ unitPriceCents: 100_000, quantity: 3 }]
});
~~~

Builder giúp test nêu rõ phần khác biệt. Nhưng nếu Order có invariant phức tạp, buildOrder phải tạo object hợp lệ hoặc gọi factory domain; không nên bypass invariant bằng ép kiểu.

### 10.2. Builder không nên che dữ kiện quan trọng

Một test kiểm tra phí giao vùng xa phải viết rõ zone = remote. Nếu builder âm thầm mặc định remote, test dễ gây hiểu lầm. Default chỉ dành cho field không ảnh hưởng mục tiêu test hoặc có default domain thực sự.

### 10.3. Object Mother và Test Data Builder

- **Object Mother:** cung cấp các fixture mẫu có tên theo tình huống, như loyalCustomer, expiredCoupon hoặc orderReadyForShipment.
- **Test Data Builder:** cho phép tùy chỉnh từng field khi cần tạo biến thể.

Hai cách có thể kết hợp. Đừng tạo một Object Mother khổng lồ với hàng trăm phương thức và phụ thuộc lẫn nhau.

### 10.4. Fixture dùng chung phải tránh mutable state

Nếu nhiều test dùng chung một object rồi sửa field, thứ tự chạy có thể ảnh hưởng kết quả. Ưu tiên factory tạo object mới cho mỗi test hoặc deep freeze dữ liệu bất biến. Không để một test thay đổi fixture khiến test khác thất bại ngẫu nhiên.

## 11. Không làm dependency optional chỉ để test dễ hơn

Một cách sửa nguy hiểm là đổi constructor:

~~~ts
// Không nên: production dependency bắt buộc trở thành optional
// chỉ để test có thể bỏ qua.
class CheckoutServiceRisky {
  constructor(
    private readonly payment?: PaymentGateway,
    private readonly events?: EventPublisher
  ) {}

  async charge(orderId: string, amount: number): Promise<void> {
    await this.payment?.authorize(orderId, amount);
    await this.events?.publish({ type: "charged", orderId });
  }
}
~~~

Nếu PaymentGateway là bắt buộc để thu tiền, optional chaining có thể làm lệnh charge thành công giả dù không có payment provider. Test setup giảm đi nhưng invariant production bị suy yếu.

Thay vào đó:

- Tách use case chỉ cần những dependency thực sự cần.
- Dùng fake implementation có contract phù hợp.
- Nếu một hành vi thực sự optional theo nghiệp vụ, biểu diễn bằng policy hoặc capability có tên.
- Kiểm tra cấu hình bắt buộc tại composition root.

## 12. Không mock mọi dependency

Mock mọi class có thể khiến test setup dài hơn vì phải khai báo nhiều method không liên quan. Nó còn làm test phụ thuộc vào chi tiết triển khai.

| Cách test double | Mục đích | Ví dụ |
| --- | --- | --- |
| Stub | Trả dữ liệu cố định | TaxPolicy trả 900 xu |
| Fake | Hành vi đơn giản có thể dùng thật trong test | InMemoryQuoteRepository |
| Mock | Xác minh tương tác quan trọng | PaymentGateway không được gọi |
| Spy | Quan sát lời gọi và đối số | EventPublisher nhận một event |
| Real collaborator | Dùng implementation thật khi nhẹ và ổn định | Pure DiscountPolicy |

Ưu tiên dùng function thuần hoặc real object đơn giản khi có thể. Test double nên tập trung ở ranh giới có side effect như database, network, clock hoặc broker.

## 13. Phân tầng test để setup phù hợp

| Tầng test | Mục tiêu | Setup thường thấy |
| --- | --- | --- |
| Unit | Một hàm/policy/value object | Input nhỏ, không cần container |
| Component | Một use case/module với adapter thay thế | Fake repository, stub policy, dependency rõ |
| Integration | Nhiều thành phần thật phối hợp | Database, queue hoặc adapter thật trong môi trường test |
| End-to-end | Luồng người dùng qua hệ thống | Server, auth, storage, browser/client |

### 13.1. Không ép integration test thành unit test

Một integration test xác minh transaction rollback phải dùng database thật hoặc môi trường tương đương. Thay database bằng fake sẽ không chứng minh transaction hoạt động.

### 13.2. Không biến unit test thành end-to-end

Một unit test cho phép tính discount không cần boot HTTP server, DI container và database. Nếu setup yêu cầu những thứ đó, hãy kiểm tra lại phạm vi test.

### 13.3. Test kim tự tháp không phải công thức cứng

Một hệ thống có thể cần nhiều integration test cho contract và database, ít end-to-end hơn vì chi phí cao. Điều quan trọng là mỗi test có mục tiêu rõ, phản hồi đủ nhanh và phát hiện đúng loại lỗi.

## 14. Setup quá nặng có thể chỉ ra smell nào?

### 14.1. Large Class hoặc Divergent Change

Một class có nhiều dependency và nhiều method thuộc các lý do thay đổi khác nhau khiến test một method phải dựng toàn bộ constructor. Tách trách nhiệm có thể giảm setup và làm owner rõ hơn.

### 14.2. Long Method

Một method xử lý dữ liệu, gọi service, tính giá, gửi event và mapping response làm test phải tạo nhiều collaborator để đi qua toàn bộ method. Extract Function hoặc tách policy có thể làm từng quyết định được test riêng.

### 14.3. Feature Envy

Một service cần nhiều object chỉ để đọc field của aggregate khác và tự tính toán. Có thể hành vi nên chuyển về owner hoặc thành domain policy có input rõ.

### 14.4. Shotgun Surgery và Duplicate Code

Nhiều test fixture lặp logic tạo cùng một trạng thái hoặc nhiều module tự chuẩn bị object theo cách khác nhau có thể chỉ ra contract dữ liệu không thống nhất. Cần phân biệt trùng fixture hợp lệ với bản sao nghiệp vụ.

### 14.5. Inappropriate Intimacy

Test phải truy cập private field, sửa state nội bộ hoặc mock sâu nhiều object để gọi một hành vi có thể cho thấy API của class không thể biểu đạt use case một cách tự nhiên. Đừng mở public mọi thứ chỉ để test; hãy tìm contract đúng.

## 15. Refactor test setup theo từng bước

1. **Ghi rõ assertion mục tiêu:** hành vi nhỏ nào đang được kiểm tra?
2. **Liệt kê object graph:** dependency nào cần thiết trực tiếp, dependency nào chỉ được kéo theo?
3. **Theo dõi đường gọi:** test đang gọi một policy, use case, controller hay toàn application?
4. **Tách logic thuần:** phép tính/quyết định không cần I/O có thể thành function hoặc value object.
5. **Thu hẹp constructor:** class chỉ nhận dependency phục vụ trách nhiệm của nó.
6. **Giữ orchestration:** không tách một workflow thành nhiều object rỗng chỉ để giảm constructor count.
7. **Tạo fake/fixture nhỏ:** dùng builder có default hợp lệ, nêu rõ các field quan trọng.
8. **Chuyển test sang đúng tầng:** unit cho policy, component cho use case, integration cho persistence/transaction.
9. **Giữ test hành vi:** không xóa assertion chỉ vì setup khó.
10. **Đo lại:** setup có dễ đọc hơn, lỗi có được định vị tốt hơn, test có ít phụ thuộc nội bộ hơn không?

## 16. Đánh giá bằng bằng chứng thay vì số lượng object đơn thuần

| Quan sát | Điều có thể chỉ ra | Giới hạn |
| --- | --- | --- |
| Số object được tạo trong test | Quy mô setup | Một aggregate hợp lệ có thể cần nhiều object |
| Số dependency constructor | Mức coupling của class | Application service điều phối có thể cần nhiều port |
| Số mock/stub | Test phụ thuộc vào collaborator | Nhiều mock chưa chắc xấu nếu test là orchestration |
| Số dòng setup so với assertion | Setup có lấn át mục tiêu test không | Không có tỷ lệ chuẩn áp dụng mọi test |
| Số test hỏng khi đổi constructor | Test có khóa implementation không | Có thể constructor là public composition contract |
| Thời gian hiểu fixture | Test có diễn đạt được tình huống không | Phụ thuộc kinh nghiệm và công cụ |
| Số lỗi do fixture dùng chung | Mutable test data có gây flaky test không | Cần phân tích nguyên nhân |
| Tỷ lệ test cần database/network | Phân tầng test có phù hợp không | Nhiều test tích hợp có thể là yêu cầu thật |
| Thời gian chạy và độ ổn định | Chi phí phản hồi của suite | Không phản ánh đầy đủ chất lượng test |
| Số dependency không được dùng trong hành vi | Có thể class có trách nhiệm quá rộng | Static analysis không luôn nhận diện chính xác |

Không có ngưỡng phổ quát như “quá năm object là smell” hoặc “setup dài hơn assertion là sai”. Hãy dùng chỉ số để chọn test cần xem xét, rồi đọc mục tiêu và object graph.

## 17. Những bẫy khi giảm setup

### 17.1. Rút setup bằng cách xóa assertion

Nếu test khó tạo PaymentGateway, đừng xóa assertion kiểm tra không thu tiền hai lần. Hãy dùng fake/mock có mục tiêu hoặc chuyển test sang integration phù hợp.

### 17.2. Tạo một universal test builder

Builder có hàng trăm option và default ngầm có thể trở thành một API khó hiểu. Ưu tiên builder nhỏ theo aggregate và các named fixture theo tình huống.

### 17.3. Mock mọi thứ để tránh object thật

Mock value object hoặc domain policy thuần khiến test phải khai báo nhiều hành vi giả, dễ lệch implementation. Dùng object thật đơn giản khi nó không có I/O hoặc side effect khó kiểm soát.

### 17.4. Dùng null object không đúng nghiệp vụ

Một NoopPaymentGateway có thể làm test chạy nhưng nếu production code vô tình nhận nó, hệ thống có thể bỏ qua thanh toán. Null object chỉ hợp lý khi “không làm gì” là một capability hợp lệ và được cấu hình rõ.

### 17.5. Tách class chỉ để constructor ngắn

Tạo DiscountService chỉ forward sang DiscountPolicy không tự cải thiện thiết kế. Mỗi abstraction phải có contract hoặc lý do thay đổi riêng; nếu không, có thể inline.

### 17.6. Dùng fake không tương đương contract thật

Fake repository có thể không mô phỏng transaction isolation, unique constraint hoặc query ordering. Dùng fake cho unit/component test, nhưng giữ integration test để kiểm tra behavior của adapter thật.

## 18. Một ví dụ hoàn chỉnh: test nhỏ và test luồng

### 18.1. Unit test cho discount

~~~ts
describe("calculateDiscountCents", () => {
  it("áp dụng coupon cho khách hàng thân thiết", () => {
    assert.equal(
      calculateDiscountCents({
        subtotalCents: 20_000,
        customerTier: "loyal",
        coupon: {
          code: "LOYAL10",
          percentageOff: 10,
          active: true
        }
      }),
      2_000
    );
  });
});
~~~

Test này dựng đúng dữ liệu cần thiết. Nó không kiểm tra repository có query coupon đúng hay use case có phát event.

### 18.2. Component test cho use case

~~~ts
describe("PreviewOrderUseCase", () => {
  it("tổng hợp subtotal, discount, tax và shipping", async () => {
    const repository = new InMemoryQuoteRepository({
      order: buildOrder(),
      customer: { id: "C-1", tier: "loyal" },
      coupon: activeCoupon
    });
    const useCase = new PreviewOrderUseCase(
      repository,
      { taxCents: value => Math.floor(value * 0.1) },
      { shippingCents: () => 2_000 }
    );

    const result = await useCase.execute("ORD-TEST");
    assert.equal(result.totalCents, 11_900);
  });
});
~~~

Component test dựng fake repository và policy stub vì mục tiêu là kiểm tra phối hợp. Nếu cần xác minh query SQL, test riêng adapter repository bằng database test.

### 18.3. Integration test cho persistence

Integration test có thể tạo database tạm, migrate schema, seed Order và đọc qua repository thật. Setup dài là hợp lý nếu test cần chứng minh:

- Mapping entity đúng.
- Transaction rollback.
- Unique constraint.
- Query filter theo tenant.
- Isolation hoặc optimistic concurrency.

Không nên thay integration test bằng fake chỉ để giảm thời gian setup; thay vào đó, giữ số test tích hợp vừa đủ và tăng unit/component test nhanh.

## 19. Liên hệ với testability và thiết kế production

Khả năng test không phải mục tiêu duy nhất của thiết kế, nhưng nó là một cách quan sát coupling. Nếu một quyết định nhỏ chỉ có thể được kiểm tra bằng cách boot cả ứng dụng, có thể decision đang nằm quá sâu trong I/O hoặc bị trộn với orchestration.

### 19.1. Pure function tạo seam tự nhiên

Một function không phụ thuộc database, clock hay global state dễ test và dễ tái sử dụng. Không phải logic nào cũng có thể thuần hóa; điều kiện phụ thuộc thời gian hoặc trạng thái bên ngoài cần truyền dependency rõ.

### 19.2. Dependency injection không tự động làm code testable

Inject mười interface vào một class vẫn là mười dependency. DI giúp thay implementation, nhưng không giải quyết việc một class đang gánh quá nhiều trách nhiệm. Hãy tách theo use case/policy trước khi thêm abstraction.

### 19.3. Public API nhỏ giúp test dễ hơn

Một API diễn đạt hành vi nghiệp vụ rõ như calculateDiscount(input) hoặc confirmOrder(command) thường dễ test hơn API yêu cầu caller set nhiều field nội bộ rồi gọi save(). API tốt giảm nhu cầu test phải thao tác representation.

### 19.4. Không thiết kế production chỉ để thỏa một unit test

Không nên mở private state, bỏ invariant hoặc thêm optional dependency chỉ để test gọi được. Nếu behavior không thể kiểm tra qua API có ý nghĩa, hãy đánh giá xem production abstraction có đang đặt sai trách nhiệm không. Testability là bằng chứng, không phải giấy phép phá encapsulation.

## 20. Bài tập tình huống và gợi ý lời giải

### Bài 1. Một assertion, mười dependency

Test chỉ kiểm tra hàm tính tổng tiền nhưng phải tạo CheckoutService với mười dependency.

**Gợi ý:** Xác định phép tính cần input nào. Nếu là logic thuần, extract function/policy và test trực tiếp. Giữ test use case riêng cho orchestration.

### Bài 2. Aggregate có nhiều invariant

Một Order cần customer, line items, currency, address và trạng thái hợp lệ mới tạo được. Test chuyển trạng thái phải dựng đủ dữ liệu.

**Gợi ý:** Setup có thể hợp lý vì invariant là một phần của hành vi. Dùng factory hoặc builder tạo aggregate hợp lệ; không xóa field bắt buộc chỉ để test ngắn.

### Bài 3. Constructor đổi làm 40 test hỏng

Một class thêm Logger vào constructor khiến hàng chục test phải cập nhật dù không kiểm tra logging.

**Gợi ý:** Có thể dùng test factory tập trung hoặc inject logger qua decorator/adapter tùy thiết kế. Nhưng trước tiên xác minh class có đang gom nhiều trách nhiệm. Không làm Logger optional nếu logging là dependency bắt buộc của production behavior.

### Bài 4. Mock mọi domain object

Test dùng mock Order, Customer, Coupon và TaxPolicy; mỗi mock phải khai báo nhiều getter và method.

**Gợi ý:** Dùng value object/domain object thật nếu chúng đơn giản và không có I/O. Mock/fake ở ranh giới bên ngoài; không mock toàn bộ graph.

### Bài 5. Fake repository không bắt được lỗi transaction

Component test dùng InMemoryOrderRepository, tất cả test xanh, nhưng production không rollback khi ghi invoice thất bại.

**Gợi ý:** Fake không chứng minh transaction của database. Bổ sung integration test dùng database thật hoặc môi trường tương đương, xác minh rollback và constraint.

### Bài 6. Builder che dữ kiện quan trọng

Test phí giao vùng xa dùng buildOrder() nhưng builder mặc định zone = remote. Người đọc không biết vì sao phí cao.

**Gợi ý:** Đưa zone vào test một cách tường minh hoặc dùng fixture tên orderForRemoteDelivery. Builder chỉ default field không ảnh hưởng mục tiêu hoặc có default domain rõ.

### Bài 7. Null object làm test qua

PaymentGateway mặc định là NoopPaymentGateway trong constructor để test khỏi phải tạo mock; một cấu hình production bị thiếu gateway cũng không báo lỗi.

**Gợi ý:** Noop gateway không nên là default cho capability thu tiền bắt buộc. Validate composition root và yêu cầu gateway; dùng fake trong test, fail fast khi production config thiếu.

### Bài 8. Integration test setup rất dài

Test tạo đơn qua HTTP, ghi DB, phát message và xác minh email provider fake nhận thông báo.

**Gợi ý:** Đây có thể là integration test hợp lệ. Giảm setup lặp bằng fixture/containers dùng chung, nhưng giữ phạm vi kiểm tra xuyên các boundary. Không ép thành unit test nếu mục tiêu là chứng minh toàn luồng.

### Bài 9. Một method cần nhiều dependency

OrderApplicationService có 12 dependency nhưng mỗi method chỉ dùng 2 hoặc 3 dependency khác nhau.

**Gợi ý:** Có thể class đang gộp nhiều use case. Xem xét tách use case theo trách nhiệm; tránh chỉ gom dependency vào một ServiceLocator vì nó che coupling thay vì giảm.

### Bài 10. Setup ngắn nhưng test không có ý nghĩa

Test tạo một object, gọi method và chỉ assert rằng không throw; không xác minh kết quả hoặc side effect.

**Gợi ý:** Setup ngắn không chứng minh test tốt. Xác định observable behavior, assert kết quả, lỗi và side effect cần bảo vệ. Chất lượng test dựa vào khả năng phát hiện lỗi, không phải số dòng setup.

## 21. Checklist chẩn đoán test setup

Trước khi refactor, hãy hỏi:

1. Test này đang xác minh một policy, một use case hay toàn hệ thống?
2. Những object nào trực tiếp ảnh hưởng kết quả hoặc side effect?
3. Có dependency nào chỉ tồn tại vì constructor của class rộng?
4. Hành vi có thể được biểu diễn bằng function/value object với input nhỏ hơn không?
5. Test có đang đi qua controller, DI container hoặc database không cần thiết?
6. Domain aggregate có invariant thực sự yêu cầu fixture lớn không?
7. Fake/stub có phù hợp contract hay đang mô phỏng quá đơn giản?
8. Mock có xác minh tương tác quan trọng hay khóa implementation?
9. Builder có làm rõ dữ kiện quan trọng hay che bằng default?
10. Test integration có thật sự cần database/network để kiểm tra điều gì?
11. Có đang làm dependency optional hoặc bỏ invariant chỉ để test dễ hơn?
12. Sau refactor, test có dễ đọc, dễ định vị lỗi và vẫn giữ assertion quan trọng không?

## 22. Tổng kết

Một test cần dựng quá nhiều object để gọi một hành vi nhỏ là tín hiệu đáng điều tra. Nó có thể cho thấy test đang ở sai tầng, class có quá nhiều dependency, hành vi nghiệp vụ bị trộn với I/O hoặc fixture chưa có cách tạo dữ liệu rõ. Nhưng setup lớn cũng có thể hợp lý với integration test hoặc aggregate có invariant phức tạp; không dùng số object làm tiêu chuẩn máy móc.

Hãy bắt đầu từ **mục tiêu test và dữ liệu tối thiểu**, tách logic thuần khi phù hợp, thu hẹp constructor theo trách nhiệm, dùng fake/stub/mock đúng vai trò và tạo test data builder có default minh bạch. Giữ integration test cho những điều chỉ môi trường thật mới chứng minh được như transaction, schema và giao tiếp mạng. Không làm dependency optional, xóa assertion hoặc mở private state chỉ để giảm setup.

Một thiết kế testable giúp người đọc nhìn thấy **đầu vào nào tạo ra quyết định nào**, dependency nào có ảnh hưởng và lỗi được kiểm tra ở tầng nào. Setup gọn có giá trị khi nó làm hành vi rõ hơn và giảm coupling; setup dài vẫn có chỗ đứng khi nó đang kiểm tra đúng một luồng tích hợp cần thiết.
