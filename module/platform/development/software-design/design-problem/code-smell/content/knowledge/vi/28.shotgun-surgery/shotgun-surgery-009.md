# Tránh tạo lớp trung tâm chứa mọi hành vi nhằm giảm số tệp phải sửa

Một thay đổi chính sách giao hàng đang buộc nhóm sửa checkout, xác nhận đơn, hỗ trợ khách hàng và báo cáo. Để tránh phải sửa nhiều nơi lần sau, một kỹ sư tạo `CommerceRulesHub` rồi chuyển **giảm giá, phí giao hàng, thuế, điều kiện hủy đơn, kiểm tra tồn kho và nội dung thông báo** vào cùng một class. Từ đó, nhiều caller chỉ gọi một object trung tâm.

Số nơi phải sửa có thể giảm trong một vài thay đổi đầu tiên, nhưng class mới lại phải đổi mỗi khi **bất kỳ** chính sách nào đổi. Nó nhập dependency của marketing, logistics, finance, inventory và communication; test của nó phải dựng nhiều loại dữ liệu và collaborator; các team khác nhau phải chờ nhau sửa cùng một điểm. Ta có thể đã làm Shotgun Surgery bớt lộ ra ở caller, nhưng tạo một **God Service / God Class** có *Divergent Change*, coupling và rủi ro bảo trì lớn hơn.

Đây là đề bài **“Tránh tạo lớp trung tâm chứa mọi hành vi nhằm giảm số tệp phải sửa”**, thuộc chương **Thay đổi phân tán** của mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mô-đun giúp nhận diện các code smell như *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery*, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp thay vì sửa máy móc.

**Mục tiêu học tập:** phân biệt tập trung một quy tắc có owner với dồn mọi quy tắc vào một nơi; nhận diện God Service và *Divergent Change*; tách **domain policy**, **application orchestration**, **adapter** và **cấu hình**; thiết kế dependency theo capability; và kiểm chứng rằng thay đổi một chính sách không làm các domain không liên quan phải cùng sửa.

## 1. Vì sao “một nơi để sửa tất cả” có thể là một bẫy?

Khi gặp Shotgun Surgery, phản ứng thường gặp là **gom các đoạn logic rải rác vào một class**. Điều đó chỉ có lợi nếu các đoạn thực sự biểu đạt **cùng một quyết định, cùng một lý do thay đổi và cùng một owner**.

Ví dụ, các nơi cùng quyết định một ngưỡng miễn phí giao hàng nên dùng chung một **ShippingFeePolicy**. Nhưng điều đó không có nghĩa:

- Thuế cũng phải chuyển vào ShippingFeePolicy.
- Điều kiện hủy đơn phải nằm trong cùng class.
- Adapter gửi email phải được tạo bởi một service trung tâm biết API email.
- Kiểm tra tồn kho và trừ tồn phải trở thành method của một object chứa mọi rule.

**Một điểm truy cập chung không đồng nghĩa một trách nhiệm chung.** Nếu class trung tâm thay đổi vì nhiều lý do độc lập, nó chỉ che sự phân tán bằng cách tập trung mọi thay đổi vào một file.

### Phân biệt hai dạng thay đổi

| Dạng | Biểu hiện | Rủi ro chính |
| --- | --- | --- |
| **Shotgun Surgery** | Một quy tắc thay đổi buộc sửa nhiều nơi rải rác. | Bỏ sót, không đồng nhất, khó xác minh đầy đủ. |
| **Divergent Change** | Một class/module thường xuyên bị sửa vì nhiều lý do không liên quan. | Trách nhiệm pha trộn, coupling và xung đột thay đổi. |
| **God Service / God Class** | Một nơi tập trung quá nhiều quyết định và dependency. | Mọi domain cùng phụ thuộc, test khó, thay đổi va chạm. |

Ba vấn đề có thể nối tiếp nhau: rule rải rác dẫn đến gom vào hub; hub lớn dần; sau đó mỗi thay đổi nhỏ lại phải sửa một class trung tâm, khiến nhiều team cùng phụ thuộc vào nó.

## 2. Một thay đổi nhiều file chưa chắc là Shotgun Surgery

Trước khi refactor, hãy phân loại **vì sao từng file cần thay đổi**.

Ví dụ thay đổi một mức thuế có thể hợp lý cần cập nhật:

- Module tax policy để tính số tiền mới.
- Persistence để lưu phiên bản chính sách đã áp dụng.
- API schema để công bố thông tin thuế.
- UI để hiển thị dòng thuế.
- Tests để kiểm chứng biên và dữ liệu lịch sử.

Đây là các lớp thực hiện **những trách nhiệm khác nhau** trong một thay đổi contract/behavior. Không nên cố gộp chúng vào một class chỉ để PR chạm ít file hơn.

Ngược lại, nếu checkout, support và batch worker **đều tự quyết định cùng một điều kiện miễn phí vận chuyển**, đó là các decision site trùng về owner. Nên gom quyết định vào ShippingFeePolicy rồi để các caller dùng kết quả.

### Bảng câu hỏi

| Câu hỏi | Nếu câu trả lời là “có” | Hướng suy nghĩ |
| --- | --- | --- |
| Nhiều nơi đang tự thực hiện cùng một quy tắc? | Cùng công thức hoặc cùng quyết định bị lặp. | Tìm một owner policy phù hợp. |
| Các đoạn giống nhau nhưng thay đổi vì lý do khác? | Ví dụ hai miền có hợp đồng riêng. | Không gom chỉ vì cú pháp giống. |
| Một class phải sửa khi tax, shipping, campaign và inventory đổi? | Nhiều reason-to-change cùng hội tụ. | Có thể là God Service/Divergent Change. |
| Nhiều file thay vì một file phải đổi do contract xuyên tầng? | API, DB, serializer và consumer có trách nhiệm riêng. | Có thể là thay đổi hợp lý; giữ ranh giới. |
| Mọi caller phải biết cấu trúc của một module khác? | Tri thức nội bộ bị rò rỉ. | Cung cấp API theo ý nghĩa tại đúng owner. |
| Một application service gọi nhiều policy? | Nó có thể đang điều phối một use case. | Đánh giá cohesion và số lý do thay đổi, không kết luận chỉ vì nhiều dependency. |

## 3. Ca xuyên suốt: marketplace có nhiều chính sách độc lập

Giả sử một marketplace có use case xác nhận đơn. Các quy tắc hiện hành trong ví dụ:

1. Khách `gold` được giảm **5%** trên tiền hàng; khách `standard` không được giảm.
2. Sau giảm giá, đơn từ **600.000đ** trở lên được miễn phí giao hàng.
3. Nếu chưa đạt ngưỡng, phí `city` là **25.000đ**, phí `remote` là **45.000đ**.
4. Thuế minh họa là **8%** trên tiền hàng sau giảm giá cộng phí giao; làm tròn xuống đến đồng.
5. Chỉ đơn có đủ tồn kho mới được xác nhận; inventory có API riêng để reserve.
6. Hủy miễn phí phụ thuộc **điều khoản gắn với đơn khi mua**, không mặc định theo chính sách hiện tại.
7. Gửi thông báo xác nhận là một side effect sau khi đơn được lưu thành công theo workflow giả định.

Các con số là **hợp đồng minh họa**, không phải tư vấn thuế hay bảng phí vận chuyển thực tế. Mục đích là phân tích ranh giới thay đổi.

### 3.1. Những lý do thay đổi khác nhau

| Quy tắc | Thay đổi có thể xảy ra vì | Owner hợp lý |
| --- | --- | --- |
| Giảm giá theo hạng khách | Marketing thay chương trình/hạng hội viên. | Discount policy |
| Phí giao hàng theo vùng/ngưỡng | Logistics thay biểu phí hoặc ngưỡng miễn phí. | Shipping policy |
| Thuế | Chính sách thuế/phạm vi tính thuế thay đổi. | Tax policy |
| Đủ tồn kho và reserve | Inventory thay quy trình giữ hàng. | Inventory service/port |
| Điều kiện hủy | Điều khoản bán hàng và thời điểm mua thay đổi. | Cancellation policy/terms |
| Gửi thông báo | Nhà cung cấp, template hoặc kênh giao tiếp đổi. | Notification adapter/renderer |
| Thứ tự xác nhận đơn | Use case và transaction boundary đổi. | Application service |

Những owner này không nhất thiết là bảy class riêng. Chúng có thể là **hàm thuần trong module**, aggregate method, domain service hoặc adapter tùy kiến trúc. Điểm quan trọng là **lý do thay đổi và quyền quyết định**.

## 4. Thiết kế đáng nghi: CommerceRulesHub chứa tất cả

### 4.1. Một class trung tâm nhận mọi dependency

```ts
type CustomerTier = "standard" | "gold";
type DeliveryZone = "city" | "remote";

type OrderDraft = Readonly<{
  id: string;
  customerTier: CustomerTier;
  zone: DeliveryZone;
  subtotalVnd: number;
}>;

type InventoryPort = {
  reserve(orderId: string): Promise<void>;
};

type PaymentPort = {
  charge(orderId: string, amountVnd: number): Promise<string>;
};

type NotificationPort = {
  sendOrderConfirmed(orderId: string): Promise<void>;
};

type TaxPort = {
  currentRate(): Promise<number>;
};

type CampaignPort = {
  activeDiscountPercent(tier: CustomerTier): Promise<number>;
};

type ShippingConfigPort = {
  currentThresholdVnd(): Promise<number>;
  feeFor(zone: DeliveryZone): Promise<number>;
};

class CommerceRulesHub {
  constructor(
    private readonly inventory: InventoryPort,
    private readonly payments: PaymentPort,
    private readonly notifications: NotificationPort,
    private readonly tax: TaxPort,
    private readonly campaigns: CampaignPort,
    private readonly shipping: ShippingConfigPort
  ) {}

  async discountVnd(order: OrderDraft): Promise<number> {
    const percent = await this.campaigns.activeDiscountPercent(
      order.customerTier
    );
    return Math.floor(order.subtotalVnd * percent / 100);
  }

  async shippingFeeVnd(
    order: OrderDraft,
    discountVnd: number
  ): Promise<number> {
    const threshold = await this.shipping.currentThresholdVnd();
    if (order.subtotalVnd - discountVnd >= threshold) return 0;
    return this.shipping.feeFor(order.zone);
  }

  async taxVnd(
    order: OrderDraft,
    discountVnd: number,
    shippingFeeVnd: number
  ): Promise<number> {
    const rate = await this.tax.currentRate();
    return Math.floor(
      (order.subtotalVnd - discountVnd + shippingFeeVnd) * rate
    );
  }

  async reserveStock(order: OrderDraft): Promise<void> {
    await this.inventory.reserve(order.id);
  }

  async chargeOrder(order: OrderDraft, amountVnd: number): Promise<string> {
    return this.payments.charge(order.id, amountVnd);
  }

  async notifyConfirmed(order: OrderDraft): Promise<void> {
    await this.notifications.sendOrderConfirmed(order.id);
  }
}
```

Đoạn code là **một hub đáng nghi**, không phải mẫu thiết kế nên sao chép. Nó vừa tính discount, shipping, tax, vừa gọi inventory/payment/notification. Mỗi nhóm thay đổi có thể yêu cầu sửa class, test và constructor. Thậm chí một số dependency có thể chỉ phục vụ một method, làm object mang theo những hệ thống không liên quan.

### 4.2. Một use case phải biết hub cho mọi quyết định

```ts
async function confirmWithHub(
  order: OrderDraft,
  rules: CommerceRulesHub
): Promise<void> {
  const discount = await rules.discountVnd(order);
  const shipping = await rules.shippingFeeVnd(order, discount);
  const tax = await rules.taxVnd(order, discount, shipping);
  const total = order.subtotalVnd - discount + shipping + tax;

  await rules.reserveStock(order);
  await rules.chargeOrder(order, total);
  await rules.notifyConfirmed(order);
}
```

Use case này gọi một object duy nhất, nhưng **không có nghĩa dependency đã được thiết kế tốt**. Mọi thao tác nghiệp vụ và I/O bị gom vào một bề mặt. Khi tax đổi, class và test của hub phải hiểu tax; khi notification đổi, cùng class lại phải hiểu notification. Đây là **Divergent Change**.

### 4.3. Vì sao số file sửa có thể giảm nhưng rủi ro tăng?

- Các team marketing, finance và logistics phải chỉnh cùng một class.
- Một thay đổi shipping có thể làm conflict với thay đổi tax đang review.
- Test hub cần mock sáu collaborator dù test chỉ tính giảm giá.
- Thêm một rule mới dễ thêm một method cùng dependency và làm class phình ra.
- Caller có thể dùng hub cho thao tác không liên quan chỉ vì đây là dependency sẵn có.
- Một lỗi trong orchestration có thể trộn lẫn với lỗi tính toán thuần, làm khó cô lập nguyên nhân.

**Giảm số file không phải mục tiêu độc lập.** Mục tiêu là giảm **số nơi cùng sở hữu một quyết định** trong khi mỗi trách nhiệm vẫn có ranh giới dễ kiểm thử và thay đổi.

## 5. Đừng thay God Service bằng một interface cho mỗi dòng

Một phản ứng thái quá khác là tạo:

```ts
interface DiscountCalculator {
  calculate(input: DiscountInput): number;
}

interface ShippingFeeCalculator {
  calculate(input: ShippingInput): number;
}

interface TaxCalculator {
  calculate(input: TaxInput): number;
}

interface GoldCustomerDiscountCalculator {
  calculate(input: DiscountInput): number;
}

interface StandardCustomerDiscountCalculator {
  calculate(input: DiscountInput): number;
}
```

Đây có thể là quá nhiều abstraction nếu chưa có consumer, implementation hoặc ranh giới thay thế thực. **Interface không tự tạo cohesion.** Một hàm thuần trong module discount có thể đủ; một interface hữu ích khi caller cần thay implementation, tách hạ tầng hoặc kiểm soát dependency.

### Ba câu hỏi trước khi tạo abstraction

1. **Ai sử dụng contract?** Có caller cần phụ thuộc vào capability này độc lập không?
2. **Điều gì có thể thay thế?** Có provider, policy, tenant hoặc implementation thực sự khác nhau?
3. **Ai sở hữu hợp đồng?** Nó thuộc domain, application hay infrastructure?

Nếu chưa có câu trả lời, hãy bắt đầu bằng **module và hàm có tên rõ**. Chỉ thêm interface khi nó làm dependency direction hoặc thay thế implementation tốt hơn.

## 6. Refactor theo owner: policy thuần và application orchestration

Thiết kế sau tách các quyết định có lý do thay đổi khác nhau. **Không bắt buộc mỗi policy phải là class**; trong ví dụ, các quy tắc tính toán là hàm thuần để dễ nhìn rõ input/output.

### 6.1. Kiểu dữ liệu đầu vào và kết quả

```ts
export type CustomerTier = "standard" | "gold";
export type DeliveryZone = "city" | "remote";

export type OrderDraft = Readonly<{
  id: string;
  customerTier: CustomerTier;
  zone: DeliveryZone;
  subtotalVnd: number;
}>;

export type PriceBreakdown = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  shippingFeeVnd: number;
  taxVnd: number;
  totalVnd: number;
}>;
```

### 6.2. Discount policy chỉ sở hữu giảm giá

```ts
export type DiscountPolicy = Readonly<{
  version: string;
  goldPercent: number;
  standardPercent: number;
}>;

export const DEFAULT_DISCOUNT_POLICY: DiscountPolicy = {
  version: "discount-v1",
  goldPercent: 5,
  standardPercent: 0,
};

export function calculateDiscountVnd(
  order: OrderDraft,
  policy: DiscountPolicy
): number {
  const percent = order.customerTier === "gold"
    ? policy.goldPercent
    : policy.standardPercent;
  return Math.floor(order.subtotalVnd * percent / 100);
}
```

### 6.3. Shipping policy chỉ sở hữu phí giao hàng

```ts
export type ShippingPolicy = Readonly<{
  version: string;
  freeThresholdVnd: number;
  cityFeeVnd: number;
  remoteFeeVnd: number;
}>;

export const DEFAULT_SHIPPING_POLICY: ShippingPolicy = {
  version: "shipping-v1",
  freeThresholdVnd: 600_000,
  cityFeeVnd: 25_000,
  remoteFeeVnd: 45_000,
};

export function calculateShippingFeeVnd(
  amountAfterDiscountVnd: number,
  zone: DeliveryZone,
  policy: ShippingPolicy
): number {
  if (amountAfterDiscountVnd >= policy.freeThresholdVnd) return 0;
  return zone === "city" ? policy.cityFeeVnd : policy.remoteFeeVnd;
}
```

### 6.4. Tax policy chỉ sở hữu phép tính thuế

```ts
export type TaxPolicy = Readonly<{
  version: string;
  rate: number;
}>;

export const DEFAULT_TAX_POLICY: TaxPolicy = {
  version: "tax-v1",
  rate: 0.08,
};

export function calculateTaxVnd(
  taxableAmountVnd: number,
  policy: TaxPolicy
): number {
  return Math.floor(taxableAmountVnd * policy.rate);
}
```

Các policy trên nhận **snapshot input** và trả kết quả, không gọi network hoặc sửa state. Trong hệ thống có nhiều merchant/quốc gia, việc chọn version/config có thể được thực hiện ở application boundary hoặc policy provider. Không nên đặt một biến global mutable rồi thay nó theo request.

### 6.5. Inventory, payment và notification là port cho side effect

```ts
export interface InventoryPort {
  reserve(orderId: string): Promise<void>;
}

export interface PaymentPort {
  charge(orderId: string, amountVnd: number): Promise<string>;
}

export interface NotificationPort {
  sendOrderConfirmed(orderId: string): Promise<void>;
}

export interface OrderRepository {
  save(order: ConfirmedOrder): Promise<void>;
}

export type ConfirmedOrder = Readonly<{
  id: string;
  price: PriceBreakdown;
  discountPolicyVersion: string;
  shippingPolicyVersion: string;
  taxPolicyVersion: string;
  paymentId: string;
}>;
```

Các port này là **capability được use case cần**, không phải một base class buộc mọi adapter có đủ chức năng. Adapter cụ thể triển khai port; domain policy không cần biết SDK hoặc database.

### 6.6. Application service điều phối, không sở hữu mọi quy tắc

```ts
export type ConfirmOrderDependencies = Readonly<{
  inventory: InventoryPort;
  payments: PaymentPort;
  notifications: NotificationPort;
  orders: OrderRepository;
  discountPolicy: DiscountPolicy;
  shippingPolicy: ShippingPolicy;
  taxPolicy: TaxPolicy;
}>;

export async function confirmOrder(
  draft: OrderDraft,
  deps: ConfirmOrderDependencies
): Promise<ConfirmedOrder> {
  const discountVnd = calculateDiscountVnd(
    draft, deps.discountPolicy
  );
  const amountAfterDiscountVnd = draft.subtotalVnd - discountVnd;
  const shippingFeeVnd = calculateShippingFeeVnd(
    amountAfterDiscountVnd,
    draft.zone,
    deps.shippingPolicy
  );
  const taxableAmountVnd = amountAfterDiscountVnd + shippingFeeVnd;
  const taxVnd = calculateTaxVnd(taxableAmountVnd, deps.taxPolicy);
  const totalVnd = taxableAmountVnd + taxVnd;

  await deps.inventory.reserve(draft.id);
  const paymentId = await deps.payments.charge(draft.id, totalVnd);

  const confirmed: ConfirmedOrder = {
    id: draft.id,
    price: {
      subtotalVnd: draft.subtotalVnd,
      discountVnd,
      shippingFeeVnd,
      taxVnd,
      totalVnd,
    },
    discountPolicyVersion: deps.discountPolicy.version,
    shippingPolicyVersion: deps.shippingPolicy.version,
    taxPolicyVersion: deps.taxPolicy.version,
    paymentId,
  };

  await deps.orders.save(confirmed);
  await deps.notifications.sendOrderConfirmed(draft.id);
  return confirmed;
}
```

Đây là một **application use case** có thứ tự rõ: tính breakdown, reserve, charge, save, notify. Nó phụ thuộc vào nhiều capability, nhưng **không chứa công thức giảm giá/phí giao/thuế**. Việc có bảy dependency không tự làm nó thành God Service; cần xem nó có **một lý do thay đổi chính là điều phối use case xác nhận đơn** hay đang bị thêm nhiều workflow không liên quan.

Ví dụ cũng **không khẳng định transaction phân tán đã an toàn**. Nếu payment thành công nhưng save thất bại, hoặc notify lỗi sau khi save, cần thiết kế idempotency, outbox, compensation và retry theo hệ thống thật. Bài tập trung vào ownership của policy, không thay thế thiết kế giao dịch.

## 7. Dùng Composition Root để nối các policy, không biến nó thành God Service

Ứng dụng cần tạo dependency graph ở một điểm cấu hình. Đó là trách nhiệm **composition root**:

```ts
const confirmationDependencies: ConfirmOrderDependencies = {
  inventory: inventoryAdapter,
  payments: paymentAdapter,
  notifications: notificationAdapter,
  orders: orderRepository,
  discountPolicy: DEFAULT_DISCOUNT_POLICY,
  shippingPolicy: DEFAULT_SHIPPING_POLICY,
  taxPolicy: DEFAULT_TAX_POLICY,
};

const confirmed = await confirmOrder(
  orderDraft,
  confirmationDependencies
);
```

`inventoryAdapter`, `paymentAdapter`, `notificationAdapter` và `orderRepository` là **placeholder cho implementation được cấu hình trong ứng dụng**, không phải biến đã khai báo trong snippet trước. Mục đích là minh họa nơi lắp ghép object.

Composition root có thể import nhiều module vì nó **nối dependency**. Nó không nên trở thành nơi tính giảm giá, tự quyết định miễn phí vận chuyển, biết mọi trạng thái đơn và triển khai retry. **Lắp ghép không đồng nghĩa sở hữu toàn bộ hành vi**.

### Phân biệt ba điểm tập trung

| Loại | Có thể tập trung những gì? | Điều cần tránh |
| --- | --- | --- |
| **Composition root** | Cấu hình, chọn implementation, nối dependency. | Nhúng policy nghiệp vụ vào wiring. |
| **Application service** | Một use case và thứ tự tương tác. | Gom nhiều use case/lý do thay đổi vào một service. |
| **Domain policy/module** | Một quyết định hoặc nhóm quy tắc cùng owner. | Biến thành nơi chứa tất cả rule của toàn sản phẩm. |

## 8. Một quy tắc thay đổi, ai cần sửa sau refactor?

Hãy dùng cùng các thay đổi đã nêu trong ca marketplace:

| Thay đổi | Module cần sửa | Module thường không cần sửa |
| --- | --- | --- |
| Gold giảm 5% thành 7% | Discount policy và test tương ứng | Shipping policy, tax policy, adapter notification |
| Ngưỡng miễn phí 600.000đ thành 650.000đ | Shipping policy và test tương ứng | Discount policy, tax policy, email transport |
| Thuế 8% thành mức mới theo contract | Tax policy và test, có thể schema/version nếu yêu cầu | Discount policy, shipping policy |
| Đổi API nhà cung cấp thanh toán | Payment adapter và integration tests | Domain pricing policies |
| Đổi thứ tự reserve/charge theo use case | Application service và integration tests | Công thức discount/shipping/tax nếu không đổi |
| Đổi template email | Notification renderer/adapter | Domain policies |
| Đổi điều kiện hủy theo terms đã mua | Cancellation policy và use case liên quan | Checkout tax/shipping nếu độc lập |

Một thay đổi có thể chạm nhiều file **bên trong một module có cohesion**: source, tests, docs và config. Đó không phải vấn đề. Điều cần giảm là **một quyết định duy nhất bị nhiều module tự thực hiện**.

### Bản đồ thay đổi sau refactor

```mermaid
flowchart TD
    A["Change: shipping threshold"] --> B["ShippingPolicy"]
    B --> C["ShippingPolicy tests"]
    B --> D["Quote / Confirm use cases consume result"]
    D --> E["ConfirmedOrder stores snapshot"]
    E --> F["Receipt / Support / Report read snapshot"]
    G["Change: tax rule"] --> H["TaxPolicy + tests"]
    H --> D
    I["Change: email provider"] --> J["Notification adapter"]
    J --> D
```

**Caller vẫn phải thay đổi khi hợp đồng output đổi**, nhưng không cần tự viết lại quy tắc. Dependency hướng vào contract, còn owner của policy chịu trách nhiệm thực hiện.

## 9. Khi nào một service điều phối bắt đầu thành God Service?

Application service được phép phối hợp nhiều collaborator. Hãy nghi vấn khi:

- Một class có method `confirmOrder`, `cancelOrder`, `refundOrder`, `reconcilePayment`, `exportReport`, `notifyCustomer` — mỗi method là một use case khác nhau với lý do thay đổi khác nhau.
- Constructor có dependency cho hầu hết domain/infrastructure của ứng dụng.
- Thay đổi ở một workflow thường xuyên buộc sửa method khác không liên quan trong cùng class.
- Các test cần khởi tạo mọi collaborator dù chỉ kiểm thử một hành vi.
- Class chứa cả policy thuần, validation domain, mapping DTO, SQL, HTTP và retry.
- Các module khác gọi trực tiếp những helper nội bộ của service vì nó trở thành “nơi tiện nhất”.

### Không đánh giá chỉ bằng số dependency

Một use case xác nhận đơn có thể cần nhiều dependency thật. Nếu nó chỉ có **một mục tiêu** và các dependency đều phục vụ trình tự xác nhận, nhiều dependency không tự động là smell.

Ngược lại, một class chỉ có ba dependency vẫn có thể là God Service nếu nó sở hữu nhiều hành vi không liên quan. Dùng **reasons-to-change, cohesion, fan-in/fan-out, lịch sử sửa đổi và test setup** để đánh giá.

### Khi cần tách use case

```ts
// Thay vì một service có nhiều method nghiệp vụ độc lập:
class CommerceApplicationService {
  confirmOrder() { /* ... */ }
  cancelOrder() { /* ... */ }
  refundOrder() { /* ... */ }
  exportSettlementReport() { /* ... */ }
}
```

Có thể tách thành `ConfirmOrder`, `CancelOrder`, `RefundOrder` và `ExportSettlementReport` nếu chúng có dependency, lifecycle và lý do thay đổi riêng. Đây là **Extract Class / Split Application Service**, không phải quy tắc tạo class cho từng method. Những hành vi cùng một workflow vẫn có thể ở chung một use case.

## 10. Tránh phân mảnh policy quá mức

Nếu mỗi phép tính nhỏ có một class và interface riêng, ta có thể tạo **Shotgun Surgery kiểu mới**: thêm một trường input phải sửa nhiều interface, DTO, factory, DI registration và mock dù tất cả cùng thuộc một quyết định.

### Gom theo cohesion, không theo số dòng

Ví dụ một policy giảm giá có thể hợp lý giữ chung:

- Hạng khách.
- Ngưỡng tối thiểu của giỏ.
- Trần giảm giá.
- Quy tắc làm tròn.

Nếu tất cả là các phần của **cùng một chương trình giảm giá** và được thay đổi cùng nhau, chúng có thể thuộc một module `DiscountPolicy`. Không cần tạo `TierChecker`, `MinimumCartChecker`, `DiscountCapChecker` và `RoundingService` riêng nếu không có owner/consumer độc lập.

Ngược lại, giảm giá theo hạng khách và phí giao hàng có thể có **chính sách, team và vòng đời** khác nhau. Không gom chúng vào một `CommercePolicy` chỉ vì cả hai đều trả về số tiền.

### Một thước đo định tính

Hãy thử hoàn thành câu:

> “Module này thay đổi khi ______ thay đổi.”

Nếu phải liệt kê “chiến dịch, thuế, nhà vận chuyển, trạng thái kho, giao diện email, thời hạn hủy và schema báo cáo”, module có thể đang có quá nhiều reason-to-change.

Nếu câu trả lời là “quy tắc áp dụng discount theo hạng khách, ngưỡng giỏ và trần giảm giá”, các quy tắc ấy có thể có cohesion tốt hơn.

## 11. Các chiến thuật gom rule đúng cách

### 11.1. Extract Function/Module cho policy thuần

Khi rule chỉ đọc input và trả kết quả, bắt đầu bằng hàm thuần có tên rõ. Điều này giảm coupling và cho phép test nhanh, không cần dựng hệ thống.

### 11.2. Strategy/Policy khi có biến thể thực

Nếu nhiều tenant, quốc gia hoặc phiên bản thật sự có thuật toán khác nhau, dùng một contract nhỏ và implementation có tên. Chọn strategy ở boundary theo tenant/region/version. Không tạo registry động nếu chỉ có một biến thể và chưa có yêu cầu mở rộng.

### 11.3. Versioned snapshot khi dữ liệu lịch sử cần giữ

Đối với giá đã chốt, lưu **giá trị kết quả và phiên bản policy**. Không tính lại từ config hiện tại khi in hóa đơn cũ. Snapshot nên có semantics rõ: những fact nào được lưu, thời điểm chốt, khả năng tái dựng và audit.

### 11.4. Domain event hoặc kết quả đã xác nhận cho consumer

Consumer chỉ cần biết đơn đã xác nhận có thể nhận event/result chứa **phí đã chốt**. Nó không cần truy cập policy và tính lại. Tuy nhiên event schema/versioning và khả năng replay phải được quản lý; không biến event thành nơi nhét mọi dữ liệu.

### 11.5. Adapter ở boundary

Payment, notification, database và inventory có port/adapter tương ứng. Adapter chịu trách nhiệm chuyển đổi giao thức và lỗi; policy không cần biết SDK. Đừng tạo một adapter tổng hợp biết tất cả nhà cung cấp nếu chúng có lifecycle và contract khác nhau.

## 12. Kiểm chứng bằng test và chỉ số

Không chỉ kiểm tra số file giảm. Cần đo **mức tập trung của quyết định** và **mức lan truyền của dependency**.

| Bằng chứng | Cách thu thập | Cách diễn giải |
| --- | --- | --- |
| Số decision site tự tính cùng rule | Tìm literal, điều kiện, tên hàm và đọc call site. | Nhiều site cùng owner là dấu hiệu cần tập trung. |
| Change coupling | Xem lịch sử commit và các file đổi cùng khi một policy đổi. | Cần đọc lý do thay đổi; co-change không tự chứng minh smell. |
| Fan-in của module policy | Tìm consumer phụ thuộc vào contract. | Fan-in cao có thể tốt nếu contract nhỏ và ổn định. |
| Fan-out của God Service | Đếm dependency và domain mà class biết. | Fan-out rộng kèm nhiều reason-to-change đáng nghi. |
| Chỉ số cohesion theo lý do thay đổi | Nhóm method/field theo owner và consumer. | Một class có nhiều nhóm độc lập có thể cần tách. |
| Test setup size | Xem một unit test cần mock bao nhiêu collaborator. | Test nặng có thể phản ánh coupling; không phải chỉ số tuyệt đối. |
| Defect leakage giữa luồng | Theo dõi bug do module dùng rule/version khác nhau. | Bằng chứng tác động thực tế của policy bị phân tán. |
| Blast radius của thay đổi | Đếm module phải hiểu policy nội bộ. | Caller chỉ cần contract/result sẽ có coupling thấp hơn. |

### Lệnh Git minh họa

Các lệnh dưới đây dùng để điều tra trong repository phù hợp; đường dẫn là placeholder, không phải kết quả đã chạy trên module:

```bash
# Tìm các commit làm thay đổi số lần xuất hiện của một ngưỡng.
git log -S'600_000' -p -- path/to/commerce

# Tìm patch sửa các dòng liên quan tới policy.
git log -G'freeThreshold|shippingFee|discountPercent' -p -- path/to/commerce

# Xem các file cùng thay đổi trong một commit.
git show --name-only --format=fuller <commit-id>

# Tìm các caller của một hàm policy đã biết.
rg 'calculateShippingFeeVnd' path/to/src

# Tìm class trung tâm và các method đang dồn trách nhiệm.
rg 'class CommerceRulesHub|class .*RulesService' path/to/src
```

`git log -S` phát hiện thay đổi số lần xuất hiện của chuỗi; `-G` tìm các dòng thay đổi khớp regex. Search tĩnh có thể bỏ sót rule được cấu hình từ DB, expression hoặc rename. **Đọc lịch sử và caller**, không dựa vào grep một mình.

## 13. Test phải kiểm tra cả ranh giới và kết quả

### 13.1. Test unit cho từng policy

```ts
import { expect, it } from "vitest";
import {
  calculateDiscountVnd,
  calculateShippingFeeVnd,
  calculateTaxVnd,
  DEFAULT_DISCOUNT_POLICY,
  DEFAULT_SHIPPING_POLICY,
  DEFAULT_TAX_POLICY,
} from "./commerce-policies";

const goldOrder: OrderDraft = {
  id: "ORD-01",
  customerTier: "gold",
  zone: "remote",
  subtotalVnd: 700_000,
};

it("discount policy chỉ tính mức giảm theo hạng", () => {
  expect(calculateDiscountVnd(
    goldOrder, DEFAULT_DISCOUNT_POLICY
  )).toBe(35_000);
});

it("shipping policy miễn phí ở đúng ngưỡng sau giảm", () => {
  expect(calculateShippingFeeVnd(
    600_000, "remote", DEFAULT_SHIPPING_POLICY
  )).toBe(0);
  expect(calculateShippingFeeVnd(
    599_999, "remote", DEFAULT_SHIPPING_POLICY
  )).toBe(45_000);
});

it("tax policy tính trên taxable amount được cấp", () => {
  expect(calculateTaxVnd(
    100_000, DEFAULT_TAX_POLICY
  )).toBe(8_000);
});
```

Test giả định type/hàm được export từ module `commerce-policies.ts` tương ứng khi tổ chức source. Mỗi policy có input nhỏ, nên test không cần mock payment, inventory hoặc notification.

### 13.2. Test tích hợp cho use case orchestration

```ts
it("confirm order điều phối reserve, charge, save và notify", async () => {
  const calls: string[] = [];
  const deps: ConfirmOrderDependencies = {
    discountPolicy: DEFAULT_DISCOUNT_POLICY,
    shippingPolicy: DEFAULT_SHIPPING_POLICY,
    taxPolicy: DEFAULT_TAX_POLICY,
    inventory: {
      async reserve(orderId) {
        calls.push("reserve:" + orderId);
      },
    },
    payments: {
      async charge(orderId, amountVnd) {
        calls.push("charge:" + orderId + ":" + amountVnd);
        return "PAY-01";
      },
    },
    orders: {
      async save(order) {
        calls.push("save:" + order.id);
        expect(order.paymentId).toBe("PAY-01");
      },
    },
    notifications: {
      async sendOrderConfirmed(orderId) {
        calls.push("notify:" + orderId);
      },
    },
  };

  const result = await confirmOrder({
    id: "ORD-02",
    customerTier: "gold",
    zone: "city",
    subtotalVnd: 400_000,
  }, deps);

  expect(result.price).toEqual({
    subtotalVnd: 400_000,
    discountVnd: 20_000,
    shippingFeeVnd: 25_000,
    taxVnd: 32_400,
    totalVnd: 437_400,
  });
  expect(calls).toEqual([
    "reserve:ORD-02",
    "charge:ORD-02:437400",
    "save:ORD-02",
    "notify:ORD-02",
  ]);
});
```

Test dùng fake port để xác minh thứ tự orchestration trong ví dụ. Nó **không thay thế integration tests** cho payment gateway, persistence transaction, retry hoặc outbox. Trong hệ thống thật, nếu notification thất bại sau save, use case có thể cần retry/outbox thay vì trả lỗi như thể toàn bộ đơn chưa được xác nhận.

### 13.3. Test chống rò state giữa các request

Vì policy được truyền vào use case thay vì ghi vào global mutable object, có thể chạy hai request với hai phiên bản khác nhau mà không ghi đè nhau. Nên bổ sung test nếu ứng dụng có multi-tenant hoặc feature rollout:

```ts
it("hai request dùng policy riêng không ảnh hưởng lẫn nhau", () => {
  const shippingV2 = DEFAULT_SHIPPING_POLICY;
  const shippingV3: ShippingPolicy = {
    ...DEFAULT_SHIPPING_POLICY,
    version: "shipping-v3",
    freeThresholdVnd: 700_000,
  };

  expect(calculateShippingFeeVnd(
    650_000, "city", shippingV2
  )).toBe(0);
  expect(calculateShippingFeeVnd(
    650_000, "city", shippingV3
  )).toBe(25_000);
});
```

Đây là test hàm thuần với hai snapshot policy; nó không chứng minh configuration service trong production chọn đúng tenant/version. Việc chọn policy và lưu version cần integration test riêng.

## 14. Khi một Rules Engine trung tâm thực sự hợp lý

Không phải mọi trung tâm điều phối rule đều là God Service. Một **rules engine** có thể hợp lý nếu sản phẩm thật sự yêu cầu:

- Nhiều rule có cấu trúc dữ liệu và semantics thống nhất.
- Rule do người có quyền cấu hình thay đổi mà không deploy code.
- Có version, audit, effective date, giải thích quyết định và mô phỏng.
- Một engine có contract ổn định đánh giá **một miền quyết định được giới hạn**, chẳng hạn eligibility của chương trình ưu đãi.
- Có cách cô lập sandbox, kiểm soát quyền và test rule do người dùng cấu hình.

Ngay cả khi có rules engine, vẫn nên giới hạn phạm vi. **Discount rules engine** không tự động trở thành nơi chứa tax calculation, inventory mutation, email rendering và workflow thanh toán. Engine có thể trả **quyết định**; application service sở hữu **thứ tự thực hiện**; adapter sở hữu **I/O**.

### Dấu hiệu tổng quát hóa sớm

- Chưa có consumer ngoài một use case nhưng đã tạo registry plugin động.
- Mọi policy phải chuyển sang JSON/DSL dù chưa có yêu cầu chỉnh sửa ngoài code.
- Thêm một quy tắc đơn giản lại cần factory, registry, expression parser và nhiều interface.
- Không ai biết module nào chịu trách nhiệm versioning và phê duyệt rule.

Nếu chỉ có vài policy ổn định, **module + hàm thuần** có thể là thiết kế tốt hơn một framework.

## 15. Cách quyết định ranh giới module

Để chọn nơi đặt hành vi, hãy dùng những câu hỏi sau:

1. **Ai thay đổi quy tắc?** Marketing, logistics, finance, vận hành hay đội ứng dụng?
2. **Ai sở hữu dữ liệu đầu vào?** Có một aggregate/value object chứa invariant không?
3. **Quy tắc có phụ thuộc nhiều domain không?** Nếu có, domain service/policy có thể đúng hơn việc ép vào một entity.
4. **Hàm có I/O không?** Nếu có, có thể cần application service/adapter thay vì policy thuần.
5. **Ai là caller?** Một use case hay nhiều consumer độc lập?
6. **Kết quả cần lưu lịch sử không?** Có cần version/snapshot để không tính lại theo config hiện tại?
7. **Nếu thay đổi policy, những module nào thật sự cần đổi?** Phân biệt implementation, contract, consumer và test.

### Bản đồ ownership mẫu

| Module | Sở hữu | Không nên sở hữu |
| --- | --- | --- |
| `discount` | Công thức/điều kiện giảm giá theo hạng và chương trình | Gọi payment gateway, render email |
| `shipping` | Phí theo zone, ngưỡng, biểu phí/version | Quyền hủy đơn, tax |
| `tax` | Taxable amount/rate/rounding theo contract | Chọn transport hoặc reserve inventory |
| `orders` | Invariant và snapshot đơn đã xác nhận | Toàn bộ logic marketing/logistics ngoài owner |
| `inventory-adapter` | Giao tiếp với kho và lỗi transport | Tự tính giảm giá |
| `notification-adapter` | Giao tiếp provider, template/channel mapping | Quyết định tổng tiền |
| `confirm-order` | Điều phối use case xác nhận | Sở hữu mọi công thức domain |

Tên module là ví dụ, không phải cấu trúc thư mục bắt buộc. Một codebase nhỏ có thể đặt nhiều policy trong cùng package nếu **cohesion và ownership vẫn rõ**.

## 16. Sai lầm thường gặp khi chữa Shotgun Surgery

**Tạo `CommonRulesService` cho mọi quy tắc.** Nó thay một nhóm decision site bằng một class có nhiều reason-to-change, dependency và consumer.

**Chỉ gom hằng số.** Một constant dùng chung không đảm bảo công thức, điều kiện, rounding và thời điểm áp dụng cũng dùng chung.

**Gom code giống nhau dù owner khác.** Retail discount và partner rebate có thể cùng công thức hôm nay nhưng roadmap độc lập.

**Đẩy mọi rule vào entity trung tâm như `Order`.** Order có thể trở thành *Large Class* và có *Feature Envy* với Customer, Campaign, Tax và Carrier.

**Biến application service thành domain service.** Điều phối I/O và transaction không nên bị giấu trong một hàm tính toán thuần.

**Tạo interface cho mọi method.** Quá nhiều abstraction không có consumer làm việc đọc dependency khó hơn.

**Dùng global mutable config.** Một request đổi policy có thể làm request khác tính theo version sai.

**Bỏ snapshot lịch sử.** Dùng policy mới nhất để hiển thị hóa đơn cũ có thể thay đổi số tiền đã thu.

**Chỉ test từng policy, bỏ test orchestration.** Các policy có thể đúng nhưng use case chọn sai version, sai thứ tự hoặc lưu thiếu dữ liệu.

**Chỉ test orchestration, bỏ test policy.** Một test happy path không đủ bao phủ biên và từng rule.

**Coi số file ít hơn là thành công.** Một file trung tâm lớn có thể khó bảo trì hơn nhiều file có cohesion tốt.

**Cố chia mọi module đến mức vi mô.** Quá nhiều interface, package và dependency có thể tái tạo Shotgun Surgery qua wiring.

## 17. Bài tập thực hành: thay đổi chính sách hủy vé

Một hệ thống bán vé có quy tắc:

- Vé `standard` được hủy miễn phí nếu còn ít nhất **24 giờ** trước giờ diễn ra.
- Vé `flex` được hủy miễn phí nếu còn ít nhất **6 giờ**.
- Vé đã mua lưu **terms version** tại thời điểm thanh toán; thay đổi điều khoản chỉ áp dụng cho vé mới.
- Nếu đủ điều kiện, refund service hoàn tiền theo dữ liệu giao dịch đã chốt.

Hiện tại có một class:

```ts
class TicketRulesHub {
  canCancel(ticket: Ticket, hoursBeforeStart: number): boolean {
    return ticket.type === "flex"
      ? hoursBeforeStart >= 6
      : hoursBeforeStart >= 24;
  }

  refundAmount(ticket: Ticket): number {
    return ticket.payment.amountVnd;
  }

  async refund(ticket: Ticket): Promise<void> {
    await ticket.paymentGateway.refund(
      ticket.payment.transactionId,
      this.refundAmount(ticket)
    );
  }

  async notifyCancellation(ticket: Ticket): Promise<void> {
    await ticket.notificationGateway.send(
      ticket.customer.email,
      "Ticket cancelled"
    );
  }

  async exportDailyReport(tickets: readonly Ticket[]): Promise<string> {
    // Tổng hợp và ghi báo cáo.
    return String(tickets.length);
  }
}
```

Các type `Ticket`, `Payment` và gateway là **mô hình giả định của bài tập**; snippet tập trung vào trách nhiệm, không mô tả đầy đủ bảo mật, idempotency hoặc transaction.

### Câu hỏi

1. Những lý do thay đổi độc lập nào đang làm `TicketRulesHub` phải sửa?
2. Method nào là **policy thuần**, method nào là **orchestration/I/O**, method nào thuộc **reporting**?
3. Nếu chỉ tăng thời hạn hủy của vé standard từ 24 lên 48 giờ, những module nào nên phải đổi?
4. Nếu điều khoản vé cũ được giữ nguyên, tại sao không thể dùng policy hiện hành để kiểm tra lại mọi vé?
5. Thiết kế các input/output cho `CancellationPolicy` mà không để nó gọi payment gateway.
6. Thiết kế use case `CancelTicket` điều phối kiểm tra điều kiện, refund và notification.
7. Vì sao `TicketRulesHub` vẫn có thể là God Service ngay cả khi tất cả caller chỉ phụ thuộc một object?
8. Test nào cần có để bảo vệ boundary 6/24/48 giờ, terms version và side effect refund?

### Hướng giải tham khảo

Tách **policy eligibility** khỏi **thực thi refund**:

```ts
type TicketType = "standard" | "flex";

type CancellationTerms = Readonly<{
  version: string;
  standardFreeHours: number;
  flexFreeHours: number;
}>;

type TicketFacts = Readonly<{
  type: TicketType;
  purchasedTermsVersion: string;
  paymentAmountVnd: number;
  transactionId: string;
}>;

function canCancelForFree(
  ticket: TicketFacts,
  hoursBeforeStart: number,
  terms: CancellationTerms
): boolean {
  if (ticket.purchasedTermsVersion !== terms.version) {
    throw new Error("Cancellation terms version mismatch");
  }
  const threshold = ticket.type === "flex"
    ? terms.flexFreeHours
    : terms.standardFreeHours;
  return hoursBeforeStart >= threshold;
}
```

Trong hệ thống thực, phải tra **terms snapshot/version của chính vé** thay vì truyền một policy hiện hành không liên quan tới lịch sử mua. Ví dụ hàm trên nhận `terms` rõ ràng để thể hiện phụ thuộc, nhưng chưa cài repository chọn version.

Use case có thể nhận port:

```ts
interface RefundPort {
  refund(
    transactionId: string,
    amountVnd: number,
    idempotencyKey: string
  ): Promise<void>;
}

interface CancellationRepository {
  markCancelled(ticketId: string): Promise<void>;
}

interface CancellationNotifier {
  notifyCancelled(ticketId: string): Promise<void>;
}

async function cancelTicket(
  ticketId: string,
  ticket: TicketFacts,
  hoursBeforeStart: number,
  terms: CancellationTerms,
  refund: RefundPort,
  repository: CancellationRepository,
  notifier: CancellationNotifier
): Promise<void> {
  if (!canCancelForFree(ticket, hoursBeforeStart, terms)) {
    throw new Error("Free cancellation window has passed");
  }

  await refund.refund(
    ticket.transactionId,
    ticket.paymentAmountVnd,
    "cancel:" + ticketId
  );
  await repository.markCancelled(ticketId);
  await notifier.notifyCancelled(ticketId);
}
```

Đây là **orchestration minh họa**, không phải transaction phân tán hoàn chỉnh. Nếu refund thành công nhưng repository fail, cần trạng thái workflow, idempotency và retry/compensation phù hợp. Không nên chuyển refund gateway vào `CancellationPolicy` chỉ để caller có một method.

### Test policy và use case

```ts
import { expect, it, vi } from "vitest";

const termsV1: CancellationTerms = {
  version: "terms-v1",
  standardFreeHours: 24,
  flexFreeHours: 6,
};

const termsV2: CancellationTerms = {
  version: "terms-v2",
  standardFreeHours: 48,
  flexFreeHours: 6,
};

it("giữ ngưỡng standard theo phiên bản điều khoản", () => {
  const standardV1: TicketFacts = {
    type: "standard",
    purchasedTermsVersion: "terms-v1",
    paymentAmountVnd: 200_000,
    transactionId: "TX-01",
  };
  const standardV2: TicketFacts = {
    type: "standard",
    purchasedTermsVersion: "terms-v2",
    paymentAmountVnd: 200_000,
    transactionId: "TX-02",
  };
  expect(canCancelForFree(standardV1, 24, termsV1)).toBe(true);
  expect(canCancelForFree(standardV2, 36, termsV2)).toBe(false);
  expect(canCancelForFree(standardV2, 48, termsV2)).toBe(true);
});

it("flex giữ ngưỡng 6 giờ", () => {
  const flex: TicketFacts = {
    type: "flex",
    purchasedTermsVersion: "terms-v1",
    paymentAmountVnd: 300_000,
    transactionId: "TX-02",
  };
  expect(canCancelForFree(flex, 5.99, termsV1)).toBe(false);
  expect(canCancelForFree(flex, 6, termsV1)).toBe(true);
});

it("không gọi refund nếu ngoài cửa sổ hủy miễn phí", async () => {
  const refundCall = vi.fn(async () => {});
  await expect(cancelTicket(
    "T-03",
    {
      type: "standard",
      purchasedTermsVersion: "terms-v1",
      paymentAmountVnd: 100_000,
      transactionId: "TX-03",
    },
    12,
    termsV1,
    { refund: refundCall },
    { async markCancelled() {} },
    { async notifyCancelled() {} }
  )).rejects.toThrow("Free cancellation window has passed");
  expect(refundCall).not.toHaveBeenCalled();
});
```

Các test trên cần type/function của phần giải được export/import trong module thật. Với tính thời gian production, nên tính từ timestamp chuẩn và lưu terms version, không dựa vào số giờ float không rõ độ chính xác. Cũng cần test lỗi refund, retry và thứ tự cập nhật trạng thái trong integration tests.

**Điểm rút ra:** một thay đổi thời hạn hủy chỉ nên tác động tới **CancellationPolicy/terms và consumer contract liên quan**; nó không nên buộc sửa logic xuất báo cáo, notification transport hay shipping policy. Use case CancelTicket điều phối những bước cần thiết nhưng không trở thành nơi sở hữu mọi quy tắc của sản phẩm.

## 18. Checklist review: gom đúng owner, không tạo trung tâm mới

1. **Một quy tắc có đang được quyết định ở nhiều nơi?** Liệt kê decision sites, không chỉ literal.
2. **Các đoạn giống nhau có cùng ngữ nghĩa và lý do thay đổi không?** Kiểm tra input, đơn vị, thời điểm và version.
3. **Một class/module có đang đổi vì nhiều domain độc lập?** Tax, shipping, campaign, inventory và notification có cùng owner không?
4. **Có đang tạo God Service để giảm số file sửa?** Số dependency, consumer và reason-to-change có tăng không?
5. **Có thể dùng hàm thuần/module thay interface không?** Abstraction có consumer và khả năng thay thế thực?
6. **Policy và orchestration đã tách chưa?** Hàm tính toán có gọi network/database hoặc sửa state không?
7. **Application service có một use case rõ không?** Nó điều phối một workflow hay gom nhiều use case?
8. **Composition root chỉ nối dependency hay chứa logic nghiệp vụ?** Có biến thành service locator/registry không cần thiết?
9. **Ai sở hữu dữ liệu và policy version?** Có rò mutable global config giữa request/tenant?
10. **Dữ liệu lịch sử có được giữ snapshot?** Receipt, support và report có tính lại theo policy mới nhất không?
11. **Side effect và transaction boundary đã rõ chưa?** Reserve, charge, save, notify có retry/idempotency phù hợp?
12. **Test policy có bao phủ biên không?** Threshold, rounding, zone, tier, version và null/error?
13. **Test use case có bảo vệ thứ tự và lỗi không?** Test unit không thay thế integration test.
14. **Lịch sử Git có bằng chứng co-change và bug bỏ sót không?** Có phân biệt contract change hợp lý?
15. **Sau refactor có phân mảnh quá mức không?** Quá nhiều interface/class có tạo thêm điểm phối hợp?
16. **Một thay đổi đơn lẻ lần sau phải sửa ở đâu?** Có đúng owner và consumer chỉ dùng contract/output?
17. **Có smell mới nào phát sinh?** Large Class, Divergent Change, Feature Envy, Message Chains, Global Data?
18. **Điều kiện dừng đã rõ chưa?** Khi rule có owner, test có căn cứ và caller không tự quyết định, không tiếp tục tách vì số file.

**Kết luận:** Tránh Shotgun Surgery không có nghĩa là **dồn mọi hành vi vào một class trung tâm**. Hãy tập trung **mỗi quyết định vào đúng owner**, giữ các policy có lý do thay đổi riêng biệt, và để application service điều phối một use case qua những capability rõ ràng. Composition root nối các dependency; adapter giữ ranh giới hạ tầng; consumer nhận kết quả hoặc snapshot thay vì tự tính lại. Dùng lịch sử thay đổi, test biên và dependency evidence để kiểm chứng. Một thiết kế tốt có thể vẫn sửa nhiều file khi contract thật sự đổi, nhưng **không buộc nhiều module cùng sở hữu một quy tắc hoặc buộc một service sở hữu mọi quy tắc**.
