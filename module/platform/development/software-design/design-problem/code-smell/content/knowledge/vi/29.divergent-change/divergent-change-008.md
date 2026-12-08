# Kiểm chứng tính gắn kết và tránh tách trách nhiệm quá vụn

Một nhóm phát hiện `CommerceService` có quá nhiều trách nhiệm nên quyết định tách từng method thành một class: `GoldTierChecker`, `DiscountAmountCalculator`, `DiscountCapApplier`, `ShippingZoneResolver`, `ShippingThresholdChecker`, `ShippingFeeCalculator` và `TaxRounder`. Sau refactor, một phép tính giá đơn giản phải đi qua nhiều object, constructor và interface. Để đổi chính sách giảm giá, người đọc phải lần theo chuỗi dependency dài hơn trước; test cần nhiều mock hơn; và các class mới vẫn thay đổi cùng nhau.

Đây là **tách quá vụn** (*over-fragmentation*): chia nhỏ theo từng thao tác hoặc từng dòng code mà không xác định **trách nhiệm có gắn kết và lý do thay đổi chung**. Ở chiều ngược lại, giữ mọi quy tắc trong `CommerceService` có thể tạo *Large Class* và *Divergent Change*. Mục tiêu không phải tìm số class lý tưởng, mà là tìm **ranh giới có ý nghĩa**, nơi dữ liệu, quyết định và thay đổi liên quan được giữ gần nhau.

Bài **“Kiểm chứng tính gắn kết và tránh tách trách nhiệm quá vụn”** thuộc chương **Nhiều lý do thay đổi** của mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mô-đun giúp nhận diện *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery* để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; sau đó kiểm chứng bằng ngữ cảnh, test và chỉ số trước khi chọn refactoring phù hợp.

**Sau bài học**, người học có thể đánh giá cohesion qua lý do thay đổi, dữ liệu/invariant chung, luồng use case và lịch sử commit; phân biệt module có cohesion tốt với class chỉ gom method tiện dụng; dùng LCOM, coupling và co-change đúng giới hạn; và chọn mức tách hợp lý giữa **God Service** với **một class cho mỗi method**.

## 1. Cohesion là gì và vì sao cần kiểm chứng?

**Cohesion (tính gắn kết)** mô tả mức độ các phần tử bên trong một module, class hoặc component cùng phục vụ **một mục đích có ý nghĩa**. Module có cohesion tốt thường có thể được mô tả bằng một trách nhiệm rõ; dữ liệu, invariant và các thao tác của nó liên hệ với nhau; khi một quy tắc thay đổi, những phần cần thay đổi thường nằm gần nhau.

Ví dụ, module `DiscountPolicy` có thể cùng sở hữu điều kiện chương trình giảm giá, tỷ lệ theo hạng khách, mức giảm tối đa, cách tính số tiền giảm và lý do không đủ điều kiện. Những phần này cùng trả lời **một quyết định: khoản giảm giá của đơn là bao nhiêu và vì sao**. Tách từng phép so sánh hoặc phép nhân thành một class riêng thường không làm owner rõ hơn.

Ngược lại, class chứa giảm giá, phí giao hàng, thuế, kết nối kho và gửi email có thể có cohesion thấp vì mỗi phần phục vụ một quyết định hoặc một workflow khác nhau.

### Cohesion không phải kích thước

- Class 40 dòng có thể chứa nhiều lý do thay đổi không liên quan.
- Module 400 dòng có thể có cohesion tốt nếu toàn bộ là một bộ quy tắc định giá có cùng contract.
- Một method duy nhất có thể là abstraction hợp lý nếu nó đại diện cho một policy hoàn chỉnh.
- Một class nhiều method không nhất thiết là God Class nếu các method phối hợp để bảo vệ cùng invariant.

**Không thể kết luận cohesion chỉ bằng số dòng, số method hay số file.** Cần xem nội dung, consumer, owner, dữ liệu và lịch sử thay đổi.

## 2. Hai cực cần tránh: God Service và class-per-method

| Thiết kế | Dấu hiệu | Chi phí có thể phát sinh |
| --- | --- | --- |
| **God Service** | Một class chứa nhiều quy tắc, nhiều use case và nhiều dependency. | Divergent Change, coupling, test nặng, xung đột sửa đổi. |
| **Class-per-method** | Mỗi phép tính/helper có class, interface và dependency riêng dù không có ranh giới độc lập. | Nhiều indirection, wiring, mock, file và thay đổi đồng bộ. |
| **Module theo policy/use case** | Gom các thao tác có chung ý nghĩa, dữ liệu và lý do thay đổi. | Cần xác định đúng owner; có thể điều chỉnh khi hiểu thêm domain. |

Hãy xem đây là một phổ lựa chọn, không phải bài toán chọn một trong hai cực. Một policy có thể là **hàm thuần trong module**, một class có state/invariant, hoặc một service có dependency. Chọn hình thức dựa trên nhu cầu thực.

### Câu hỏi định hướng

1. Nếu quy tắc này đổi, **ai có thẩm quyền yêu cầu đổi**?
2. Những method nào cùng dùng dữ liệu để bảo vệ **một invariant**?
3. Các method có được dùng cùng nhau trong một use case có ý nghĩa không?
4. Có consumer nào cần một phần độc lập với phần còn lại không?
5. Tách ra có làm giảm coupling thực tế, hay chỉ thêm lớp chuyển tiếp?

## 3. Cohesion, Single Responsibility và lý do thay đổi

Nguyên tắc Single Responsibility thường được diễn đạt là một module nên có **một lý do để thay đổi**. “Một lý do” không có nghĩa một method, một stakeholder hoặc một câu lệnh. Nó nói đến **một nhóm trách nhiệm có cùng chủ sở hữu và cùng loại quyết định**.

Ví dụ: Discount policy đổi vì chương trình marketing/hạng khách thay đổi; Shipping policy đổi vì biểu phí và điều kiện giao hàng thay đổi; Tax policy đổi vì quy tắc thuế thay đổi; Application workflow đổi vì thứ tự xác nhận, reserve hoặc charge thay đổi; Notification adapter đổi vì nhà cung cấp hoặc giao thức gửi thay đổi.

Những trách nhiệm này có thể phối hợp trong một use case, nhưng **phối hợp cùng nhau không có nghĩa chúng phải cùng một owner**.

### Một cách viết “lý do thay đổi”

Hãy hoàn thành câu: “Module này cần thay đổi khi ______ thay đổi.”

- “DiscountPolicy thay đổi khi điều kiện/tỷ lệ của chương trình giảm giá thay đổi.”
- “ShippingPolicy thay đổi khi ngưỡng miễn phí hoặc biểu phí theo vùng thay đổi.”
- “CommerceService thay đổi khi marketing, logistics, finance, inventory, email hoặc báo cáo thay đổi.” — đây là mô tả đáng nghi vì có nhiều chủ sở hữu độc lập.

Nếu một module cần liệt kê nhiều chủ sở hữu nghiệp vụ độc lập, hãy xem có thể tách trách nhiệm. Nếu một module chỉ làm một việc nhưng bị chia thành tám class helper không có consumer độc lập, có thể đã tách quá vụn.

## 4. Ca xuyên suốt: tính giá đơn hàng

Ta dùng một ví dụ checkout với các quy tắc giả định:

1. Khách **gold** được giảm **5%**; khách **standard** được giảm **0%**.
2. Khoản giảm không vượt quá **50.000đ** và chỉ áp dụng khi tiền hàng ít nhất **100.000đ**.
3. Sau giảm giá, đơn từ **600.000đ** trở lên được miễn phí giao hàng.
4. Nếu chưa đạt ngưỡng, vùng **city** thu **25.000đ**, vùng **remote** thu **45.000đ**.
5. Thuế minh họa là **8%** trên tiền hàng sau giảm giá cộng phí giao; làm tròn xuống đến đồng.
6. Tiền là số nguyên VND không âm và đã được validate ở boundary. Bài không xây dựng đầy đủ quy tắc thuế, địa chỉ hoặc payment production.

Mục tiêu là tìm cách nhóm các quy tắc và phép tính **có liên hệ**, không phải khẳng định mọi hệ thống thương mại đều phải có đúng ba class Discount, Shipping và Tax.

### Kiểu dữ liệu chung

~~~ts
export type CustomerTier = "standard" | "gold";
export type DeliveryZone = "city" | "remote";

export type OrderPricingInput = Readonly<{
  customerTier: CustomerTier;
  deliveryZone: DeliveryZone;
  subtotalVnd: number;
}>;

export type PriceBreakdown = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  shippingFeeVnd: number;
  taxVnd: number;
  totalVnd: number;
}>;
~~~

## 5. Trước refactor: một class gom nhiều lý do thay đổi

~~~ts
class CommerceService {
  calculateDiscountVnd(order: OrderPricingInput): number {
    if (order.subtotalVnd < 100_000) return 0;
    const rate = order.customerTier === "gold" ? 0.05 : 0;
    return Math.min(
      Math.floor(order.subtotalVnd * rate),
      50_000
    );
  }

  calculateShippingFeeVnd(
    order: OrderPricingInput,
    discountVnd: number
  ): number {
    if (order.subtotalVnd - discountVnd >= 600_000) return 0;
    return order.deliveryZone === "city" ? 25_000 : 45_000;
  }

  calculateTaxVnd(
    order: OrderPricingInput,
    discountVnd: number,
    shippingFeeVnd: number
  ): number {
    return Math.floor(
      (order.subtotalVnd - discountVnd + shippingFeeVnd) * 0.08
    );
  }

  calculateTotalVnd(breakdown: Omit<PriceBreakdown, "totalVnd">): number {
    return breakdown.subtotalVnd - breakdown.discountVnd
      + breakdown.shippingFeeVnd + breakdown.taxVnd;
  }

  async reserveStock(orderId: string): Promise<void> {
    // Gọi inventory adapter.
  }

  async chargePayment(orderId: string, amountVnd: number): Promise<void> {
    // Gọi payment adapter.
  }

  async sendReceipt(orderId: string): Promise<void> {
    // Gọi notification adapter.
  }
}
~~~

Class này có thể bắt đầu nhỏ, nhưng nó đang kết hợp:

- Quyết định discount.
- Quyết định shipping.
- Quyết định tax.
- Cách tổng hợp breakdown.
- Điều phối I/O inventory/payment/notification.

Nếu các chính sách do các nhóm/stakeholder khác nhau quản lý, class có nhiều reason-to-change. Nếu chỉ cần test discount, test phải tạo CommerceService cùng các dependency khác khi chúng được thêm vào. Đây là dấu hiệu **cohesion yếu** và nguy cơ *Divergent Change*.

## 6. Phản ứng quá mức: tách từng thao tác thành một class

Một refactor có thể đi quá xa:

~~~ts
class GoldTierRateLookup {
  getRate(tier: CustomerTier): number {
    return tier === "gold" ? 0.05 : 0;
  }
}

class MinimumSubtotalChecker {
  isEligible(subtotalVnd: number): boolean {
    return subtotalVnd >= 100_000;
  }
}

class DiscountAmountCalculator {
  calculate(subtotalVnd: number, rate: number): number {
    return Math.floor(subtotalVnd * rate);
  }
}

class DiscountCapApplier {
  apply(amountVnd: number): number {
    return Math.min(amountVnd, 50_000);
  }
}

class ShippingThresholdChecker {
  isFree(amountAfterDiscountVnd: number): boolean {
    return amountAfterDiscountVnd >= 600_000;
  }
}

class ShippingZoneFeeLookup {
  feeFor(zone: DeliveryZone): number {
    return zone === "city" ? 25_000 : 45_000;
  }
}
~~~

Các class trên không sai cú pháp hay tự động sai về thiết kế. Chúng trở nên đáng nghi khi:

- Không có consumer độc lập nào cần thay thế hoặc sử dụng chúng riêng.
- Chúng chỉ đóng gói một biểu thức không có invariant hay lifecycle riêng.
- Mỗi thay đổi discount phải mở nhiều class và cập nhật constructor/wiring.
- Việc đọc luồng tính giá buộc người bảo trì lần theo nhiều object chỉ để hiểu một policy.
- Test phải mock các helper thuần thay vì kiểm tra kết quả policy.

**Tách một method khỏi class lớn không đồng nghĩa phải tạo một class mới.** Có thể dùng private function hoặc module function; một module policy có thể giữ các helper liên quan ở cùng nơi.

### Đo chi phí của tách quá vụn

| Chi phí | Câu hỏi kiểm chứng |
| --- | --- |
| Indirection | Muốn hiểu một quyết định phải mở bao nhiêu file? |
| Wiring | Có bao nhiêu constructor/interface chỉ để nối các helper? |
| Test setup | Test policy có phải mock helper thuần không? |
| Co-change | Các class mới có luôn thay đổi cùng commit không? |
| Ownership | Có ai thực sự sở hữu một class helper độc lập không? |
| Reuse | Có consumer thứ hai với cùng semantics, hay chỉ dự đoán sẽ có? |

## 7. Thiết kế cân bằng: module theo policy có cohesion

Một phương án cân bằng là nhóm các quy tắc liên quan theo **chủ đề nghiệp vụ**, giữ các helper nội bộ ở cùng module, và để một hàm điều phối giá gọi các policy.

### 7.1. Discount policy giữ một quyết định hoàn chỉnh

~~~ts
export type DiscountPolicyConfig = Readonly<{
  version: string;
  minimumSubtotalVnd: number;
  goldRate: number;
  standardRate: number;
  maximumDiscountVnd: number;
}>;

export type DiscountQuote = Readonly<{
  amountVnd: number;
  eligible: boolean;
  reason: "below_minimum" | "no_discount" | "discount_applied";
}>;

export const DEFAULT_DISCOUNT_POLICY: DiscountPolicyConfig = {
  version: "discount-v1",
  minimumSubtotalVnd: 100_000,
  goldRate: 0.05,
  standardRate: 0,
  maximumDiscountVnd: 50_000,
};

export function quoteDiscount(
  input: Pick<OrderPricingInput, "customerTier" | "subtotalVnd">,
  policy: DiscountPolicyConfig
): DiscountQuote {
  if (input.subtotalVnd < policy.minimumSubtotalVnd) {
    return {
      amountVnd: 0,
      eligible: false,
      reason: "below_minimum",
    };
  }

  const rate = input.customerTier === "gold"
    ? policy.goldRate
    : policy.standardRate;

  const uncappedVnd = Math.floor(input.subtotalVnd * rate);
  const amountVnd = Math.min(
    uncappedVnd,
    policy.maximumDiscountVnd
  );

  return {
    amountVnd,
    eligible: amountVnd > 0,
    reason: amountVnd > 0 ? "discount_applied" : "no_discount",
  };
}
~~~

Một module discount có thể giữ thêm các hàm nội bộ về eligibility, cap và giải thích kết quả nếu chúng cùng thuộc **quyết định giảm giá**. Không cần tạo GoldTierRateLookup, MinimumSubtotalChecker, DiscountAmountCalculator và DiscountCapApplier thành bốn class.

### 7.2. Shipping policy giữ ngưỡng và biểu phí theo vùng

~~~ts
export type ShippingPolicyConfig = Readonly<{
  version: string;
  freeThresholdVnd: number;
  cityFeeVnd: number;
  remoteFeeVnd: number;
}>;

export const DEFAULT_SHIPPING_POLICY: ShippingPolicyConfig = {
  version: "shipping-v1",
  freeThresholdVnd: 600_000,
  cityFeeVnd: 25_000,
  remoteFeeVnd: 45_000,
};

export function quoteShippingFee(
  amountAfterDiscountVnd: number,
  zone: DeliveryZone,
  policy: ShippingPolicyConfig
): number {
  if (amountAfterDiscountVnd >= policy.freeThresholdVnd) return 0;
  return zone === "city" ? policy.cityFeeVnd : policy.remoteFeeVnd;
}
~~~

Ngưỡng miễn phí và giá theo vùng cùng trả lời **một câu hỏi: phí vận chuyển cho đơn này là bao nhiêu?** Nếu logistics thay đổi ngưỡng hoặc biểu phí, chúng thường cần được review cùng nhau. Đó là một nhóm có cohesion tốt trong ca giả định.

### 7.3. Tax policy giữ base, rate và rounding

~~~ts
export type TaxPolicyConfig = Readonly<{
  version: string;
  rate: number;
}>;

export const DEFAULT_TAX_POLICY: TaxPolicyConfig = {
  version: "tax-v1",
  rate: 0.08,
};

export function quoteTaxVnd(
  taxableAmountVnd: number,
  policy: TaxPolicyConfig
): number {
  return Math.floor(taxableAmountVnd * policy.rate);
}
~~~

Trong một hệ thống thực, base chịu thuế, nhiều mức thuế, exempt status, jurisdiction và rounding có thể cần mô hình phong phú hơn. Ở đây chúng cùng thuộc **một contract tính thuế đơn giản**, nên được giữ trong tax module thay vì rải công thức ở caller.

### 7.4. Một hàm phối hợp giá, không chứa lại các công thức

~~~ts
export function priceOrder(
  input: OrderPricingInput,
  discountPolicy: DiscountPolicyConfig,
  shippingPolicy: ShippingPolicyConfig,
  taxPolicy: TaxPolicyConfig
): PriceBreakdown {
  const discount = quoteDiscount(input, discountPolicy);
  const amountAfterDiscountVnd = input.subtotalVnd - discount.amountVnd;
  const shippingFeeVnd = quoteShippingFee(
    amountAfterDiscountVnd,
    input.deliveryZone,
    shippingPolicy
  );
  const taxableAmountVnd = amountAfterDiscountVnd + shippingFeeVnd;
  const taxVnd = quoteTaxVnd(taxableAmountVnd, taxPolicy);
  const totalVnd = taxableAmountVnd + taxVnd;

  return {
    subtotalVnd: input.subtotalVnd,
    discountVnd: discount.amountVnd,
    shippingFeeVnd,
    taxVnd,
    totalVnd,
  };
}
~~~

priceOrder có một mục đích: **phối hợp các policy để tạo breakdown giá**. Nó không trực tiếp biết cách tính từng policy, không gọi payment/inventory và không render email. Nếu use case chỉ cần một breakdown, một hàm điều phối như vậy có thể đủ; chưa cần tạo PricingCoordinatorFactory hay interface cho từng phép tính.

## 8. Cohesion tốt không có nghĩa mọi thứ phải ở cùng một class

Ở ví dụ trên, ba policy có các lý do thay đổi khác nhau nhưng cùng được phối hợp để tính một breakdown. Chúng có thể nằm trong một package pricing với ba module con, hoặc trong các package riêng tùy quy mô và ownership của tổ chức.

Điều quan trọng là phân biệt:

- **Package/module cohesion:** các thành phần được nhóm vì cùng một khái niệm hoặc trách nhiệm.
- **Class cohesion:** method/field trong class phối hợp quanh state hoặc invariant chung.
- **Use-case cohesion:** các bước tạo nên một workflow có mục tiêu rõ.
- **Team/domain ownership:** ai có quyền thay đổi policy và chịu trách nhiệm kết quả.

Một package có nhiều file không tự động thiếu cohesion. Một class có ít method cũng không tự động gắn kết. **Ranh giới được đánh giá ở mức abstraction phù hợp**, không chỉ ở class.

### Ví dụ phân nhóm hợp lý

| Nhóm | Có thể chứa | Không nên tự động kéo vào |
| --- | --- | --- |
| discount | Eligibility, tier rate, cap, reason/result | Gọi payment gateway, gửi email |
| shipping | Zone fee, free threshold, tariff version | Tính tax, kiểm tra inventory |
| tax | Taxable base, rate, rounding theo contract | Chọn notification provider |
| pricing | Kết hợp discount/shipping/tax thành breakdown | Điều phối reserve/charge |
| confirm-order | Reserve, charge, save, notify theo thứ tự | Tự triển khai lại công thức domain |

Nếu discount và shipping được quản lý bởi cùng một chính sách thương mại và thay đổi cùng nhau, có thể giữ chung một module giá. Nếu có chủ sở hữu và vòng đời độc lập, tách chúng ra. Bảng là **giả thuyết để điều tra**, không phải kiến trúc bắt buộc.

## 9. Kiểm chứng cohesion bằng bốn loại bằng chứng

### 9.1. Lý do thay đổi (reason-to-change)

Ghi lại các PR gần đây và hỏi mỗi method/field thay đổi vì lý do nào. Nếu một class thay đổi thường xuyên do nhiều yêu cầu không liên quan, có dấu hiệu Divergent Change.

### 9.2. Dữ liệu và invariant chung

Các method có đọc/ghi cùng nhóm field hoặc cùng bảo vệ một invariant không? Nếu method A chỉ dùng inventory, method B chỉ dùng tax config, method C chỉ dùng notification provider, chúng có thể không thuộc một class chỉ vì cùng phục vụ checkout.

Ngược lại, các method eligibility, cap và calculation của Discount cùng dùng một policy config và tạo một kết quả thống nhất; đây là bằng chứng cohesion.

### 9.3. Luồng use case và consumer

Xem các caller có dùng một nhóm method cùng nhau không. Nếu consumer chỉ cần policy giảm giá, nó không nên kéo theo dependency thanh toán và gửi thông báo. Nếu một application service điều phối các bước ấy cho **một use case xác nhận đơn**, việc nó gọi nhiều collaborator là bình thường.

### 9.4. Lịch sử co-change

Dùng Git để tìm những method/file thường cùng thay đổi. Co-change có thể gợi ý một nhóm cần gom; nhưng phải đọc nội dung commit vì hai file có thể cùng thay đổi do một public contract, migration hoặc feature release.

Các lệnh minh họa dưới đây giúp điều tra trong repository thực tế; đường dẫn là placeholder, không phải kết quả đã chạy trên module này:

~~~bash
# Xem các nhóm file thường thay đổi trong lịch sử.
git log --oneline --stat -- path/to/pricing

# Tìm commit làm thay đổi số lần xuất hiện của một ngưỡng.
git log -S600_000 -p -- path/to/pricing

# Tìm patch thay đổi các dòng liên quan tới policy.
git log -G'freeThreshold|shippingFee|discountPercent' -p -- path/to/pricing

# Xem file bị ảnh hưởng bởi một commit cụ thể.
git show --name-only --format=fuller <commit-id>
~~~

Tùy chọn -S tìm thay đổi về số lần xuất hiện của chuỗi; -G tìm những dòng thay đổi khớp biểu thức chính quy. Tìm kiếm tĩnh có thể bỏ sót rule được tạo từ config, rename hoặc biểu thức khác. **Không tìm thấy bằng grep không chứng minh không có rule trùng**; hãy đọc caller và lý do của commit.

**Bốn bằng chứng bổ trợ nhau.** Không có một chỉ số duy nhất xác định ranh giới đúng.

## 10. Các chỉ số cohesion và coupling: đọc đúng giới hạn

| Chỉ số/khái niệm | Nó có thể cho thấy gì? | Hạn chế |
| --- | --- | --- |
| **LCOM (Lack of Cohesion in Methods)** | Một số biến thể xem method có dùng chung field hay không; ít liên hệ có thể gợi ý class chứa nhiều nhóm trách nhiệm. | Có nhiều định nghĩa/biến thể; kết quả phụ thuộc cách tính, getter/setter và kiểu lập trình. |
| **LCOM4** | Thường đếm số thành phần liên thông trong graph method kết nối qua field; nhiều nhóm tách biệt là tín hiệu cần xem. | Hàm thuần không dùng state chung có thể bị đánh giá thấp dù module cohesion theo domain tốt. |
| **TCC (Tight Class Cohesion)** | Đo mức liên kết trực tiếp giữa các cặp method theo field chung trong một số định nghĩa. | Không đo đầy đủ lý do thay đổi hoặc quan hệ nghiệp vụ; ngưỡng phụ thuộc codebase. |
| **CBO (Coupling Between Objects)** | Số lượng kiểu/class khác mà một class phụ thuộc. | Dependency nhiều có thể hợp lý với application orchestrator; cần xét direction và loại dependency. |
| **Fan-in / Fan-out** | Số nơi gọi vào và số dependency gọi ra. | Fan-in cao có thể là policy ổn định; fan-out cao có thể là workflow hợp lệ. |
| **RFC (Response For a Class)** | Ước lượng tập method có thể được gọi khi class nhận message. | Không tự đo cohesion; dynamic dispatch và framework có thể làm số đo khó diễn giải. |
| **Change coupling / co-change** | File/module thường được sửa cùng nhau. | Co-change không chứng minh cùng owner; có thể do migration hoặc contract xuyên tầng. |
| **Test setup size** | Số fixture/mock cần để kiểm tra một trách nhiệm. | Test có thể nặng vì hạ tầng; số lượng mock không phải phán quyết tuyệt đối. |

### Lưu ý khi dùng LCOM

LCOM không phải một chuẩn duy nhất với một công thức thống nhất trong mọi công cụ. Một số biến thể dựa vào **field được method sử dụng**, vì thế:

- Class domain có state và invariant có thể được đánh giá khá hữu ích.
- Module hàm thuần theo functional style có thể không có shared instance fields, nhưng vẫn có cohesion theo khái niệm.
- Một class dùng chung field mutable không nhất thiết cohesion tốt; tất cả method có thể chạm cùng field nhưng phục vụ các lý do thay đổi khác nhau.
- Getter/setter và method kỹ thuật có thể làm thay đổi điểm số mà không phản ánh ý nghĩa domain.

**Không refactor chỉ để làm LCOM thấp hơn hoặc cao hơn.** Dùng chỉ số như tín hiệu chọn nơi đọc kỹ, rồi xác minh bằng ownership, use case, data flow và test.

## 11. Ma trận cohesion theo lý do thay đổi

Một kỹ thuật thực dụng là tạo ma trận giữa **thành phần** và **loại yêu cầu thay đổi**. Dấu ✓ chỉ nơi chịu trách nhiệm chính; không phải mọi nơi có thể bị tác động kỹ thuật.

| Thành phần | Marketing đổi tier/cap | Logistics đổi tariff | Finance đổi tax | Workflow đổi thứ tự reserve/charge | Email đổi template |
| --- | --- | --- | --- | --- | --- |
| Discount policy | ✓ |  |  |  |  |
| Shipping policy |  | ✓ |  |  |  |
| Tax policy |  |  | ✓ |  |  |
| Pricing composition | Có thể đổi nếu breakdown contract đổi | Có thể đổi nếu output đổi | Có thể đổi nếu output đổi |  |  |
| Confirm-order use case |  |  |  | ✓ | Có thể đổi nếu notify workflow đổi |
| Notification adapter/renderer |  |  |  |  | ✓ |

Nếu một class có dấu ✓ ở hầu hết cột, cần hỏi nó đang **điều phối** hay **sở hữu tất cả** quyết định. Nếu mỗi hàng chỉ có một method và mọi hàng luôn thay đổi cùng một PR vì cùng owner, có thể các module đang bị tách quá vụn.

## 12. Khi nào nên giữ các thao tác cùng nhau?

Một nhóm thao tác có thể ở chung module/class khi có nhiều dấu hiệu:

- Chúng cùng phục vụ **một khái niệm domain hoặc policy**.
- Chúng dùng chung dữ liệu/invariant và tạo ra một kết quả thống nhất.
- Cùng một stakeholder hoặc nhóm chịu trách nhiệm thay đổi.
- Consumer thường cần chúng cùng nhau hoặc một thao tác là bước nội bộ của thao tác khác.
- Tách chúng ra sẽ tạo forwarding, interface hoặc dependency chỉ để nối lại.
- Test ở cấp module có thể xác nhận một contract hoàn chỉnh mà không dựng hệ thống ngoài.

Ví dụ Discount policy có thể chứa các helper nội bộ:

~~~ts
function rateForTier(
  tier: CustomerTier,
  policy: DiscountPolicyConfig
): number {
  return tier === "gold" ? policy.goldRate : policy.standardRate;
}

function isAboveMinimum(
  subtotalVnd: number,
  policy: DiscountPolicyConfig
): boolean {
  return subtotalVnd >= policy.minimumSubtotalVnd;
}

function applyDiscountCap(
  amountVnd: number,
  policy: DiscountPolicyConfig
): number {
  return Math.min(amountVnd, policy.maximumDiscountVnd);
}
~~~

Các hàm này có thể là private helper trong cùng module discount-policy. Không cần class riêng nếu không có lifecycle, dependency hoặc consumer độc lập.

### Cẩn trọng với class stateful

Nếu một class có mutable state, các method cùng chạm state chưa đủ chứng minh cohesion. Ví dụ class CheckoutSession có thể chứa giỏ hàng, trạng thái payment, notification retries và report export; nhiều method dùng chung sessionId nhưng lý do thay đổi khác nhau. **Cohesion theo dữ liệu phải được kết hợp với cohesion theo trách nhiệm.**

## 13. Khi nào cần tách thành phần?

Tách khi một nhóm có **lý do thay đổi độc lập**, dữ liệu/invariant riêng hoặc lifecycle khác. Ví dụ:

- Discount thay đổi theo campaign, trong khi tax thay đổi theo jurisdiction.
- Notification adapter thay provider mà policy tính giá không đổi.
- Payment workflow cần idempotency và retry, không thuộc hàm tính toán thuần.
- Báo cáo lịch sử chỉ đọc snapshot, không nên sở hữu logic ước tính giá hiện tại.
- Một nhóm method có consumer độc lập và contract rõ, không cần kéo cả module khác vào.

### Không nên tách chỉ vì

- Method dài hơn vài dòng.
- Một phép tính có một điều kiện if.
- Có thể nghĩ ra một cái tên class cho helper.
- Muốn giảm LCOM theo một công cụ mà chưa đọc ngữ nghĩa.
- Dự đoán một ngày nào đó có thể có implementation khác.
- Một method được dùng ở một nơi nhưng vẫn là phần nội bộ hợp lý của policy.

**Tách vì ranh giới trách nhiệm, không vì hình dạng cú pháp.**

## 14. Test để xác nhận cohesion và phát hiện over-fragmentation

Test không đo cohesion trực tiếp, nhưng có thể cho thấy module có contract rõ và caller không cần biết quá nhiều chi tiết.

### 14.1. Test policy độc lập

~~~ts
import { expect, it } from "vitest";

it("discount policy áp dụng minimum, tier và cap trong cùng một quyết định", () => {
  const belowMinimum = quoteDiscount(
    { customerTier: "gold", subtotalVnd: 99_999 },
    DEFAULT_DISCOUNT_POLICY
  );
  expect(belowMinimum).toEqual({
    amountVnd: 0,
    eligible: false,
    reason: "below_minimum",
  });

  const capped = quoteDiscount(
    { customerTier: "gold", subtotalVnd: 2_000_000 },
    DEFAULT_DISCOUNT_POLICY
  );
  expect(capped).toEqual({
    amountVnd: 50_000,
    eligible: true,
    reason: "discount_applied",
  });
});
~~~

Test kiểm tra **một contract discount hoàn chỉnh**, không phải ba class helper mock lẫn nhau. Nếu một thay đổi cap làm test này và test policy liên quan đổi cùng nhau, đó là co-change có ý nghĩa bên trong module.

### 14.2. Test composition ở cấp pricing

~~~ts
it("priceOrder phối hợp các policy mà không tự định nghĩa lại công thức", () => {
  const result = priceOrder(
    {
      customerTier: "gold",
      deliveryZone: "remote",
      subtotalVnd: 700_000,
    },
    DEFAULT_DISCOUNT_POLICY,
    DEFAULT_SHIPPING_POLICY,
    DEFAULT_TAX_POLICY
  );

  expect(result).toEqual({
    subtotalVnd: 700_000,
    discountVnd: 35_000,
    shippingFeeVnd: 0,
    taxVnd: 53_200,
    totalVnd: 718_200,
  });
});
~~~

Test này kiểm tra phối hợp và thứ tự áp dụng: discount trước, shipping theo tiền sau discount, tax theo base đã gồm phí giao. Nếu business thay đổi thứ tự, test cần đổi theo acceptance criteria được duyệt.

### 14.3. Đừng mock mọi private helper

Nếu test quoteDiscount phải mock rateForTier, isAboveMinimum và applyDiscountCap dù chúng chỉ là hàm thuần trong cùng module, test có thể đang bám vào cấu trúc nội bộ. Thường nên test **contract công khai của policy**; chỉ test helper riêng nếu nó có thuật toán độc lập đủ quan trọng.

### 14.4. Test không phải lý do để gom mọi thứ

Không nên tạo MegaPricingFixture dựng cả inventory, payment, email và database chỉ để test discount. Ngược lại, không nên mock cả ba policy khi test priceOrder nếu muốn xác minh công thức phối hợp thực tế. Chọn scope test theo **trách nhiệm được kiểm tra**.

## 15. Quy trình kiểm chứng cohesion trước khi refactor

~~~mermaid
flowchart TD
    A["Thấy class quá lớn hoặc nhiều class helper"] --> B["Viết trách nhiệm và change reasons"]
    B --> C["Lập bản đồ methods, data, invariants và callers"]
    C --> D{"Các phần cùng phục vụ một quyết định?"}
    D -- "Có" --> E["Giữ/gom thành module policy có cohesion"]
    D -- "Không" --> F{"Có owner và consumer độc lập?"}
    F -- "Có" --> G["Tách theo policy/use case/lifecycle"]
    F -- "Không" --> H["Giữ helper nội bộ; tránh abstraction sớm"]
    E --> I["Viết test contract của module"]
    G --> I
    H --> I
    I --> J["Đọc change history và dependency graph"]
    J --> K{"Cohesion tốt hơn, coupling không tăng vô lý?"}
    K -- "Chưa" --> L["Điều chỉnh ranh giới hoặc hoàn tác"]
    L --> B
    K -- "Có" --> M["Review diff và dừng"]
~~~

### Các bước thực tế

1. **Nêu trách nhiệm hiện tại bằng một câu.** Nếu câu có nhiều “và” thuộc các domain khác nhau, điều tra tiếp.
2. **Liệt kê method và field.** Ghi method nào dùng dữ liệu nào, method nào gọi I/O, method nào bảo vệ invariant.
3. **Nhóm theo lý do thay đổi.** Ghi stakeholder, policy, contract và lifecycle.
4. **Vẽ use case/caller.** Ai cần từng method? Họ thường dùng nhóm nào cùng nhau?
5. **Đọc lịch sử co-change.** Những phần nào hay được sửa cùng nhau, và vì lý do gì?
6. **Xem metric như tín hiệu.** LCOM, CBO, fan-out, test setup size không tự quyết định refactor.
7. **Thử ranh giới nhỏ nhất có ý nghĩa.** Module/hàm thuần trước; class/interface khi có state, dependency hoặc consumer thật.
8. **Viết test trước/sau.** Bảo vệ kết quả, lỗi, rounding, side effect và version.
9. **So sánh tổng chi phí.** Số caller hiểu nội bộ, số abstraction, wiring, test setup và change blast radius.
10. **Dừng khi ownership rõ.** Không tách tiếp chỉ vì có thể tạo một class mới.

## 16. Bài tập: phân chia một NotificationService

Một ứng dụng có service:

~~~ts
type NotificationInput = Readonly<{
  recipientId: string;
  subject: string;
  body: string;
}>;

class NotificationService {
  formatSubject(subject: string): string {
    return subject.trim();
  }

  formatBody(body: string): string {
    return body.trim();
  }

  async sendEmail(input: NotificationInput): Promise<void> {
    // Tra địa chỉ và gọi email provider.
  }

  async storeInInbox(input: NotificationInput): Promise<void> {
    // Ghi vào inbox database.
  }

  async retryFailedNotifications(): Promise<void> {
    // Tìm job lỗi và retry.
  }

  async exportDeliveryReport(): Promise<string> {
    // Đọc dữ liệu giao và tạo báo cáo.
    return "report";
  }
}
~~~

Giả định: format subject/body theo quy tắc chuẩn hóa dùng chung cho cả email và inbox; hai transport có provider và lifecycle riêng; retry thuộc worker; export report thuộc use case báo cáo.

### Câu hỏi

1. Những method nào có thể cùng thuộc **một trách nhiệm trình bày/nội dung**?
2. Vì sao sendEmail và storeInInbox có thể là hai adapter/capability khác nhau dù cùng nhận NotificationInput?
3. retryFailedNotifications có nên là method của cùng service không? Nó thuộc lifecycle nào?
4. exportDeliveryReport có chung lý do thay đổi với việc gửi thông báo không?
5. Nếu tách formatSubject và formatBody thành hai class riêng, có consumer độc lập hay chỉ thêm indirection?
6. Đề xuất một thiết kế cân bằng với module formatter, sender adapters, retry worker và report query.
7. Viết test chứng minh formatter không gọi transport và mỗi sender chỉ thực hiện đúng side effect của nó.

### Gợi ý lời giải

Một hướng có thể là:

~~~ts
export type NotificationInput = Readonly<{
  recipientId: string;
  subject: string;
  body: string;
}>;

export type NormalizedNotification = Readonly<{
  recipientId: string;
  subject: string;
  body: string;
}>;

export function normalizeNotification(
  input: NotificationInput
): NormalizedNotification {
  return {
    recipientId: input.recipientId,
    subject: input.subject.trim(),
    body: input.body.trim(),
  };
}

export interface NotificationSender {
  send(input: NormalizedNotification): Promise<void>;
}

export async function sendNotification(
  input: NotificationInput,
  sender: NotificationSender
): Promise<void> {
  const normalized = normalizeNotification(input);
  await sender.send(normalized);
}
~~~

Ở đây **normalizeNotification** là một hàm/module thuần có cohesion: chuẩn hóa toàn bộ nội dung của một notification. Không cần SubjectFormatterClass và BodyFormatterClass nếu chúng không có policy độc lập. NotificationSender là capability chung cho hành vi gửi; các adapter Email/In-app triển khai nó. Retry worker sở hữu xử lý job lỗi và policy retry; report query sở hữu dữ liệu báo cáo. Nếu retry cần gửi lại, nó có thể phụ thuộc vào sender port và job repository.

### Test minh họa

~~~ts
import { expect, it, vi } from "vitest";

it("chuẩn hóa nội dung trước khi gọi sender đúng một lần", async () => {
  const send = vi.fn(async () => {});
  const sender: NotificationSender = { send };

  await sendNotification({
    recipientId: "U-01",
    subject: "  Welcome  ",
    body: "  Your account is ready  ",
  }, sender);

  expect(send).toHaveBeenCalledOnce();
  expect(send).toHaveBeenCalledWith({
    recipientId: "U-01",
    subject: "Welcome",
    body: "Your account is ready",
  });
});
~~~

Test xác minh contract chuẩn hóa và một lần gửi. Integration tests riêng cần kiểm tra Email adapter gọi provider đúng địa chỉ, In-app adapter ghi đúng recipient, worker retry đúng trạng thái và report query chỉ đọc dữ liệu. **Không cần mock từng helper thuần bên trong formatter**.

## 17. Các bẫy khi áp dụng chỉ số và sơ đồ phụ thuộc

### LCOM thấp không bảo đảm module tốt

Một class có mọi method cùng dùng field config có thể có chỉ số liên kết method cao, nhưng vẫn thay đổi vì tax, shipping và email độc lập. Shared field chỉ là **liên hệ cấu trúc**, không chứng minh cùng reason-to-change.

### LCOM cao không luôn yêu cầu tách

Một module hàm thuần chứa các function liên quan theo domain có thể không có shared instance fields. Metric dành cho class stateful có thể đánh giá không đúng phong cách functional.

### CBO cao có thể là đặc điểm của orchestrator

Use case xác nhận đơn phải gọi inventory, payment, repository và notification. Điều này có thể hợp lệ nếu nó điều phối **một workflow**. Hãy xem có policy logic nào bị kéo vào use case hay không, và dependency có hướng vào port rõ ràng không.

### Fan-in cao có thể là dấu hiệu của policy tốt

Nhiều caller dùng quoteDiscount có thể là điều mong muốn: policy có một contract rõ và các consumer không tự tính. Cần theo dõi độ ổn định, versioning và trách nhiệm của module, không tìm cách giảm fan-in bằng cách nhân bản policy.

### Sơ đồ package không thay thế hiểu biết domain

Một sơ đồ không có cycle vẫn có thể có cohesion thấp; một module có vài dependency ngược có thể là do plugin boundary hoặc contract có chủ đích. Phải xem **hướng dependency, quyền sở hữu và luồng thay đổi**.

## 18. Checklist: đủ gắn kết hay đã tách quá vụn?

1. **Trách nhiệm có thể mô tả bằng một câu rõ không?** Có đang liệt kê nhiều stakeholder và lý do thay đổi độc lập?
2. **Các method dùng chung dữ liệu/invariant nào?** Shared field có mang ý nghĩa nghiệp vụ hay chỉ là config tiện dụng?
3. **Các phần có thay đổi cùng nhau vì cùng một lý do không?** Đã đọc commit và yêu cầu thay đổi thật?
4. **Consumer cần nhóm method nào?** Có phải tạo object chỉ để chuyển tiếp một method?
5. **Tách ra có tạo lifecycle/dependency độc lập không?** Hay chỉ thêm interface, constructor và mock?
6. **Module có owner và contract rõ không?** Ai phê duyệt rule và chịu trách nhiệm kết quả?
7. **Có nhầm application orchestration với domain policy không?** Một workflow nhiều dependency chưa chắc là God Service.
8. **Có nhầm code giống nhau với lý do thay đổi giống nhau không?** Kiểm tra semantics, thời điểm và phiên bản.
9. **Metric nào đang được dùng?** LCOM, CBO, TCC, fan-in/out có được diễn giải theo đúng giới hạn?
10. **Test có xác minh contract ở scope phù hợp không?** Policy unit test, composition test và integration test tách rõ?
11. **Test setup có phản ánh coupling không?** Có đang mock helper thuần vì tách quá nhỏ?
12. **Có một class trung tâm đang chứa nhiều reason-to-change không?** Có thể tách policy theo ownership?
13. **Có quá nhiều class một method không?** Chúng có consumer/lifecycle/capability riêng không?
14. **Có một abstraction rộng hoặc utility chung vô nghĩa không?** Tránh đổi God Service thành CommonUtils.
15. **Một thay đổi tiếp theo sẽ tác động đâu?** Một owner chịu quyết định, consumer dùng contract, các tầng trình bày/persistence làm đúng vai trò?
16. **Điểm dừng đã rõ chưa?** Khi cohesion đủ tốt và dependency dễ hiểu, không tiếp tục tách chỉ để giảm số dòng.

**Kết luận:** Cohesion không phải việc làm cho class nhỏ nhất hay gom mọi thứ vào một service. Hãy kiểm chứng **lý do thay đổi, dữ liệu/invariant chung, consumer, use case và lịch sử co-change** để tìm nhóm trách nhiệm thực sự gắn kết. Một policy có thể chứa nhiều thao tác nội bộ; một module hàm thuần có thể tốt hơn nhiều class helper; một application service có thể gọi nhiều collaborator nếu nó điều phối một workflow rõ. Dùng LCOM, coupling và test setup như **tín hiệu điều tra**, không phải luật cứng. Refactor tốt làm cho **mỗi nhóm thay đổi có owner dễ nhận ra**, đồng thời tránh cả God Service lẫn một mạng lưới abstraction quá vụn.
