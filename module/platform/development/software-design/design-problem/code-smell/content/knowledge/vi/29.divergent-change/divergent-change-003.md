# Phân biệt Divergent Change với Shotgun Surgery

Một hệ thống bán hàng có lớp CheckoutCalculator tính giảm giá, thuế và phí vận chuyển. Mỗi khi bộ phận marketing đổi chiến dịch, lớp này phải sửa; khi quy định thuế thay đổi, cũng sửa lớp này; khi hãng vận chuyển đổi biểu phí, lại sửa chính lớp này. Một lớp đang chịu nhiều lý do thay đổi độc lập — đây là dấu hiệu Divergent Change.

Ở một phần khác của hệ thống, công thức phụ phí vùng xa được sao chép trong CheckoutController, InvoiceBuilder, OrderSummaryService và ExportJob. Khi chính sách vùng xa đổi, lập trình viên phải tìm và sửa cả bốn nơi. Một thay đổi nghiệp vụ lan ra nhiều lớp — đây là dấu hiệu Shotgun Surgery.

Hai code smell dễ bị nhầm vì đều khiến việc sửa đổi tốn công. Cách phân biệt nằm ở hướng lan truyền của thay đổi:

- Divergent Change: một module/lớp bị sửa vì nhiều nguyên nhân độc lập.
- Shotgun Surgery: một nguyên nhân thay đổi buộc phải sửa nhiều module/lớp ở nhiều nơi.

Đây là hai mẫu rủi ro về trách nhiệm và khả năng bảo trì trong học phần SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL. Học phần giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery bằng ngữ cảnh, test và chỉ số, rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc. Bài này tập trung vào phân biệt bằng lịch sử thay đổi và ví dụ có thể kiểm chứng, sau đó thực hành tách trách nhiệm và gom một quy tắc về đúng nơi sở hữu.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích Divergent Change và Shotgun Surgery theo hướng lan truyền của thay đổi.
2. Nhận diện một lớp có nhiều lý do thay đổi độc lập, ngay cả khi lớp chưa dài hoặc chưa có nhiều field.
3. Nhận diện một quy tắc bị phân tán, khiến một yêu cầu nghiệp vụ phải sửa nhiều module.
4. Phân biệt hai smell với Long Method, Large Class, Duplicate Code, Feature Envy và các thay đổi nhiều file hợp lý.
5. Dùng lịch sử commit/PR, bản đồ thay đổi, caller và test để xác minh thay vì kết luận từ một lần đọc code.
6. Refactor Divergent Change bằng Extract Class, Move Method, tách policy theo trách nhiệm và giữ application service ở vai trò điều phối.
7. Refactor Shotgun Surgery bằng Extract Function, Move Method, Replace Duplicated Logic with a Shared Policy/Module khi quy tắc thật sự giống nhau.
8. Đánh giá hiệu quả qua sự rõ trách nhiệm, phụ thuộc, phạm vi sửa và chi phí bảo trì sau refactoring.

## 2. Định nghĩa và hướng thay đổi

### 2.1. Divergent Change: một nơi, nhiều lý do sửa

Một class có thể chứa các method liên quan về mặt kỹ thuật nhưng thay đổi theo những trục nghiệp vụ khác nhau. Ví dụ một lớp CheckoutCalculator có:

- Quy tắc giảm giá do marketing sở hữu.
- Quy tắc tính thuế do chính sách tài chính/pháp lý sở hữu.
- Quy tắc phí vận chuyển do bộ phận vận hành logistics sở hữu.

Khi mỗi nhóm thay đổi chính sách của mình, cùng một lớp phải sửa vì nhiều lý do độc lập. Class có thể đang gánh nhiều trách nhiệm, dù tên gọi nghe có vẻ bao quát hợp lý.

Dấu hiệu cốt lõi: hỏi “Những yêu cầu nào khác nhau khiến tôi phải sửa lớp này?” Nếu câu trả lời là nhiều nhóm quy tắc không cùng lý do thay đổi, cần điều tra Divergent Change.

### 2.2. Shotgun Surgery: một lý do, nhiều nơi sửa

Một quy tắc duy nhất có thể bị lặp hoặc phân tán. Ví dụ chính sách phí vùng xa xuất hiện trong controller, invoice, báo cáo và batch export. Khi thay mức phụ phí hoặc cách xác định vùng, tất cả nơi đó đều cần cập nhật để hệ thống không tính ra kết quả mâu thuẫn.

Dấu hiệu cốt lõi: hỏi “Khi một quy tắc này thay đổi, tôi phải tìm và sửa những nơi nào?” Nếu một thay đổi buộc sửa nhiều lớp không cần thiết phải biết chi tiết của nhau, cần điều tra Shotgun Surgery.

### 2.3. Sơ đồ hướng thay đổi

~~~mermaid
flowchart TD
    subgraph DC["Divergent Change"]
      M1["Thay đổi chính sách giảm giá"]
      M2["Thay đổi quy định thuế"]
      M3["Thay đổi biểu phí vận chuyển"]
      C["CheckoutCalculator"]
      M1 --> C
      M2 --> C
      M3 --> C
    end
    subgraph SS["Shotgun Surgery"]
      R["Một thay đổi: phụ phí vùng xa"]
      A["CheckoutController"]
      B["InvoiceBuilder"]
      D["OrderSummaryService"]
      E["ExportJob"]
      R --> A
      R --> B
      R --> D
      R --> E
    end
~~~

Hình dung này là cách ghi nhớ:

| Tiêu chí | Divergent Change | Shotgun Surgery |
| --- | --- | --- |
| Điểm xuất phát | Một class/module | Một yêu cầu/quy tắc |
| Hướng lan truyền | Nhiều nguyên nhân → một nơi | Một nguyên nhân → nhiều nơi |
| Vấn đề chính | Trách nhiệm bị gom quá rộng | Trách nhiệm/tri thức bị phân tán |
| Câu hỏi | Vì sao lớp này phải sửa nhiều lần vì các lý do khác nhau? | Vì sao một quy tắc đổi mà phải sửa nhiều lớp? |
| Hướng refactor thường gặp | Tách trách nhiệm theo lý do thay đổi | Tập trung quy tắc chung ở nơi sở hữu |

## 3. Không kết luận chỉ từ số dòng hoặc số file

Một class 30 dòng có thể bị Divergent Change nếu nó chứa ba chính sách độc lập. Một class 600 dòng chưa chắc có Divergent Change nếu nó là một thuật toán có trách nhiệm thống nhất, dù vẫn có thể có smell khác.

Tương tự, một PR sửa 12 file chưa chắc là Shotgun Surgery. Thay đổi một API public có thể yêu cầu cập nhật caller, contract test, schema, tài liệu và cấu hình một cách hợp lý. Điều cần tìm là một quy tắc bị lặp hoặc phân tán không cần thiết, khiến mỗi thay đổi chính sách đều phải cập nhật nhiều nơi dễ lệch nhau.

### 3.1. Những câu hỏi chẩn đoán

| Câu hỏi | Nếu câu trả lời là “có” |
| --- | --- |
| Một lớp bị sửa bởi nhiều nhóm vì các chính sách không liên quan? | Nghi Divergent Change |
| Một quy tắc nghiệp vụ được triển khai ở nhiều lớp? | Nghi Shotgun Surgery |
| Các method trong lớp thay đổi cùng nhau theo một lý do? | Có thể lớp đang cohesive, chưa đủ bằng chứng Divergent Change |
| Nhiều file đổi vì một interface public đổi chữ ký? | Có thể là cập nhật hợp đồng bình thường |
| Nhiều nơi cùng tính một công thức nhưng có chính sách khác nhau? | Không nên vội gom; cần xác minh ngữ nghĩa |
| Một lớp dài nhưng chỉ một nhóm nghiệp vụ chịu trách nhiệm? | Có thể Long Method/Large Class, không tự động Divergent Change |

## 4. Ví dụ Divergent Change: CheckoutCalculator có nhiều lý do thay đổi

Giả sử hệ thống bán hàng tính một báo giá gồm:

- Subtotal: tổng tiền hàng trước ưu đãi.
- Discount: mức giảm theo mã chiến dịch.
- Tax: thuế tính trên cơ sở chịu thuế sau giảm giá.
- Shipping: phí vận chuyển theo vùng và ngưỡng miễn phí.
- Total: tổng cuối cùng.

Đây là chính sách minh họa bằng số nguyên xu. Ví dụ không đại diện cho luật thuế hay biểu phí của một doanh nghiệp cụ thể.

### 4.1. Phiên bản trước: một class sở hữu ba chính sách

~~~ts
type QuoteInput = Readonly<{
  subtotalCents: number;
  discountCode: string | null;
  taxRateBasisPoints: number;
  destinationZone: "local" | "remote";
  shippingThresholdCents: number;
}>;

type QuoteResult = Readonly<{
  subtotalCents: number;
  discountCents: number;
  taxCents: number;
  shippingCents: number;
  totalCents: number;
}>;

class CheckoutCalculator {
  calculate(input: QuoteInput): QuoteResult {
    let discountCents = 0;
    if (input.discountCode === "WELCOME10") {
      discountCents = Math.floor(input.subtotalCents * 10 / 100);
    }

    const taxableCents = input.subtotalCents - discountCents;
    const taxCents = Math.floor(
      taxableCents * input.taxRateBasisPoints / 10_000
    );

    let shippingCents = 0;
    if (input.subtotalCents < input.shippingThresholdCents) {
      shippingCents = input.destinationZone === "remote"
        ? 4_000
        : 2_000;
    }

    return {
      subtotalCents: input.subtotalCents,
      discountCents,
      taxCents,
      shippingCents,
      totalCents:
        taxableCents + taxCents + shippingCents
    };
  }
}
~~~

Class này tính được kết quả, nhưng đang chứa ba nhóm quy tắc:

1. Marketing: mã giảm giá và phần trăm giảm.
2. Tax: cơ sở chịu thuế và cách làm tròn.
3. Logistics: vùng giao hàng, ngưỡng miễn phí và phí vùng xa.

Nếu từng nhóm thay đổi độc lập, CheckoutCalculator phải sửa nhiều lần vì nhiều lý do. Đây là dấu hiệu Divergent Change. Không cần đợi class có hàng trăm dòng mới điều tra.

### 4.2. Lịch sử thay đổi minh họa

| Thời điểm | Yêu cầu | File phải sửa |
| --- | --- | --- |
| Tháng 1 | Marketing đổi mã giảm giá từ 10% sang 12% | CheckoutCalculator |
| Tháng 2 | Thuế thay đổi cách làm tròn | CheckoutCalculator |
| Tháng 3 | Phí vùng xa tăng và đổi ngưỡng miễn phí | CheckoutCalculator |
| Tháng 4 | Marketing thêm điều kiện khách hàng mới | CheckoutCalculator |

Bốn lần thay đổi có chủ sở hữu và lý do khác nhau, nhưng cùng tác động một class. Đây là bằng chứng mạnh hơn việc nhìn thấy ba method trong một file.

## 5. Refactor Divergent Change: tách policy theo lý do thay đổi

Không nên tách mọi dòng thành class riêng. Hãy gom các quy tắc có cùng chủ sở hữu, cùng lý do thay đổi và cùng khái niệm nghiệp vụ.

### 5.1. Tách DiscountPolicy, TaxPolicy và ShippingPolicy

~~~ts
type DiscountInput = Readonly<{
  subtotalCents: number;
  discountCode: string | null;
}>;

interface DiscountPolicy {
  discountCents(input: DiscountInput): number;
}

class CampaignDiscountPolicy implements DiscountPolicy {
  discountCents(input: DiscountInput): number {
    if (input.discountCode !== "WELCOME10") return 0;
    return Math.floor(input.subtotalCents * 10 / 100);
  }
}

interface TaxPolicy {
  taxCents(taxableCents: number, rateBasisPoints: number): number;
}

class PercentageTaxPolicy implements TaxPolicy {
  taxCents(taxableCents: number, rateBasisPoints: number): number {
    return Math.floor(taxableCents * rateBasisPoints / 10_000);
  }
}

interface ShippingPolicy {
  shippingCents(
    subtotalCents: number,
    zone: "local" | "remote",
    thresholdCents: number
  ): number;
}

class ZoneShippingPolicy implements ShippingPolicy {
  shippingCents(
    subtotalCents: number,
    zone: "local" | "remote",
    thresholdCents: number
  ): number {
    if (subtotalCents >= thresholdCents) return 0;
    return zone === "remote" ? 4_000 : 2_000;
  }
}
~~~

Ba policy có hợp đồng riêng, tập trung một nhóm quy tắc. Chúng không cần biết đến nhau hoặc biết về database/HTTP.

### 5.2. CheckoutQuoteService chỉ điều phối các chính sách

~~~ts
class CheckoutQuoteService {
  constructor(
    private readonly discounts: DiscountPolicy,
    private readonly taxes: TaxPolicy,
    private readonly shipping: ShippingPolicy
  ) {}

  calculate(input: QuoteInput): QuoteResult {
    const discountCents = this.discounts.discountCents({
      subtotalCents: input.subtotalCents,
      discountCode: input.discountCode
    });
    const taxableCents = input.subtotalCents - discountCents;
    const taxCents = this.taxes.taxCents(
      taxableCents,
      input.taxRateBasisPoints
    );
    const shippingCents = this.shipping.shippingCents(
      input.subtotalCents,
      input.destinationZone,
      input.shippingThresholdCents
    );

    return {
      subtotalCents: input.subtotalCents,
      discountCents,
      taxCents,
      shippingCents,
      totalCents: taxableCents + taxCents + shippingCents
    };
  }
}
~~~

Lớp điều phối vẫn có thể thay đổi khi thứ tự tính báo giá hoặc cấu trúc quy trình thay đổi. Điều đó là bình thường: nó sở hữu orchestration. Mục tiêu là các chính sách marketing, thuế và logistics có thể thay đổi độc lập mà không buộc sửa nội dung của cùng một class.

### 5.3. Không tạo một class cho mọi biểu thức

Không cần tạo SubtractDiscountFromSubtotal, AddTaxToTotal hoặc ShippingFeeNumberProvider chỉ để chuyển từng phép toán đơn giản. Một policy riêng đáng có khi nó sở hữu một quy tắc có tên, có khả năng thay đổi độc lập, có contract/test hoặc có nhiều implementation hợp lý.

### 5.4. Kiểm tra dữ liệu và đơn vị

Ví dụ trên dùng number cho số xu và basis points. Trong sản phẩm thật, phải kiểm tra:

- Subtotal là số nguyên an toàn, không âm.
- Discount không âm và không vượt subtotal.
- Tax rate nằm trong miền chính sách cho phép.
- Shipping threshold và phí là số nguyên an toàn.
- Tổng cuối không vượt giới hạn biểu diễn.
- Tiền tệ của các giá trị phải giống nhau.

Nếu cần xử lý số tiền lớn hoặc nhiều loại tiền, nên dùng Money value object/decimal strategy phù hợp. Refactor trách nhiệm không tự giải quyết sai số số học hoặc thay đổi quy tắc làm tròn.

## 6. Test cho Divergent Change sau khi tách

### 6.1. Unit test từng policy

~~~ts
import assert from "node:assert/strict";

const discount = new CampaignDiscountPolicy();
assert.equal(
  discount.discountCents({
    subtotalCents: 10_000,
    discountCode: "WELCOME10"
  }),
  1_000
);
assert.equal(
  discount.discountCents({
    subtotalCents: 10_000,
    discountCode: null
  }),
  0
);

const tax = new PercentageTaxPolicy();
assert.equal(tax.taxCents(9_000, 1_000), 900);

const shipping = new ZoneShippingPolicy();
assert.equal(shipping.shippingCents(20_000, "remote", 15_000), 0);
assert.equal(shipping.shippingCents(10_000, "remote", 15_000), 4_000);
assert.equal(shipping.shippingCents(10_000, "local", 15_000), 2_000);
~~~

Các test thể hiện mỗi policy có thể được kiểm tra riêng. Trong sản phẩm, cần bổ sung các biên và lỗi đầu vào, đặc biệt cách làm tròn, threshold đúng bằng giá trị giới hạn và mã giảm giá hết hạn.

### 6.2. Test kết quả tích hợp

~~~ts
const quoteService = new CheckoutQuoteService(
  new CampaignDiscountPolicy(),
  new PercentageTaxPolicy(),
  new ZoneShippingPolicy()
);

assert.deepEqual(
  quoteService.calculate({
    subtotalCents: 10_000,
    discountCode: "WELCOME10",
    taxRateBasisPoints: 1_000,
    destinationZone: "remote",
    shippingThresholdCents: 15_000
  }),
  {
    subtotalCents: 10_000,
    discountCents: 1_000,
    taxCents: 900,
    shippingCents: 4_000,
    totalCents: 13_900
  }
);
~~~

Test này xác nhận orchestration kết hợp đúng các policy. Nó không thay thế unit test từng policy và cũng không chứng minh các policy đã được phân chia theo đúng owner tổ chức; điều đó cần đối chiếu với cách các nhóm thực sự thay đổi chính sách.

### 6.3. Kiểm tra một thay đổi riêng không làm ảnh hưởng policy khác

Khi marketing đổi mức giảm từ 10% lên 12%, test của CampaignDiscountPolicy cần đổi theo chính sách mới. Test thuế và vận chuyển vẫn giữ nguyên nếu đầu vào và quy tắc của chúng không đổi. Nếu sửa một chiến dịch marketing buộc thay PercentageTaxPolicy, có thể còn coupling hoặc test fixture đang gộp quá nhiều trách nhiệm.

## 7. Ví dụ Shotgun Surgery: một quy tắc vận chuyển bị lặp

Giả sử cùng chính sách phí:

- Đơn có subtotal từ 500.000 xu trở lên được miễn phí vận chuyển.
- Dưới ngưỡng, phí nội thành là 20.000 xu.
- Dưới ngưỡng, phí vùng xa là 40.000 xu.

Đây là quy tắc minh họa. Trong sản phẩm, ngưỡng có thể thay đổi theo thời điểm, loại khách hàng, hợp đồng vận chuyển hoặc vùng cụ thể.

### 7.1. Trước: cùng công thức nằm trong nhiều module

~~~ts
type DeliveryZone = "local" | "remote";

function checkoutShippingCents(
  subtotalCents: number,
  zone: DeliveryZone
): number {
  if (subtotalCents >= 500_000) return 0;
  return zone === "remote" ? 40_000 : 20_000;
}

function invoiceShippingCents(
  subtotalCents: number,
  zone: DeliveryZone
): number {
  if (subtotalCents >= 500_000) return 0;
  return zone === "remote" ? 40_000 : 20_000;
}

function summaryShippingCents(
  subtotalCents: number,
  zone: DeliveryZone
): number {
  if (subtotalCents >= 500_000) return 0;
  return zone === "remote" ? 40_000 : 20_000;
}
~~~

Nếu ngưỡng miễn phí đổi thành 600.000 xu, cả ba hàm cần sửa. Nếu một nơi bị quên, checkout, hóa đơn và trang tóm tắt có thể hiển thị các số khác nhau. Đây là Shotgun Surgery: một thay đổi chính sách → nhiều điểm sửa.

### 7.2. Lịch sử thay đổi cho thấy cùng một nguyên nhân

| Yêu cầu | Nơi bị sửa |
| --- | --- |
| Tăng ngưỡng miễn phí vận chuyển | checkoutShippingCents |
| Cập nhật để hóa đơn khớp checkout | invoiceShippingCents |
| Sửa trang tóm tắt vì hiển thị phí cũ | summaryShippingCents |

Việc phải sửa cả ba không phải ba yêu cầu độc lập. Chúng là một thay đổi chính sách bị triển khai ở ba nơi.

## 8. Refactor Shotgun Surgery: tập trung quy tắc thực sự dùng chung

### 8.1. Tạo một module sở hữu chính sách

~~~ts
type DeliveryZone = "local" | "remote";

type ShippingFeeInput = Readonly<{
  subtotalCents: number;
  zone: DeliveryZone;
}>;

const FREE_SHIPPING_THRESHOLD_CENTS = 500_000;
const LOCAL_SHIPPING_CENTS = 20_000;
const REMOTE_SHIPPING_CENTS = 40_000;

function calculateShippingCents(
  input: ShippingFeeInput
): number {
  if (
    !Number.isSafeInteger(input.subtotalCents) ||
    input.subtotalCents < 0
  ) {
    throw new Error("INVALID_SUBTOTAL");
  }

  if (input.subtotalCents >= FREE_SHIPPING_THRESHOLD_CENTS) {
    return 0;
  }

  switch (input.zone) {
    case "local":
      return LOCAL_SHIPPING_CENTS;
    case "remote":
      return REMOTE_SHIPPING_CENTS;
    default:
      return assertNeverZone(input.zone);
  }
}

function assertNeverZone(value: never): never {
  throw new Error("UNSUPPORTED_DELIVERY_ZONE");
}
~~~

Một module có tên theo chính sách calculateShippingCents là nơi các consumer gọi đến. Các hằng số không rải rác, và đầu vào có kiểu rõ. Nếu chính sách có version theo vùng/tenant hoặc cần dữ liệu ngoài, có thể chuyển thành ShippingPolicy với dependency phù hợp, nhưng không nên thêm class chỉ để bọc ba hằng số.

### 8.2. Consumer chỉ điều phối dữ liệu cần thiết

~~~ts
function checkoutShippingCents(
  subtotalCents: number,
  zone: DeliveryZone
): number {
  return calculateShippingCents({ subtotalCents, zone });
}

function invoiceShippingCents(
  subtotalCents: number,
  zone: DeliveryZone
): number {
  return calculateShippingCents({ subtotalCents, zone });
}

function summaryShippingCents(
  subtotalCents: number,
  zone: DeliveryZone
): number {
  return calculateShippingCents({ subtotalCents, zone });
}
~~~

Các wrapper trong ví dụ này vẫn chỉ forward, nên nếu không có hợp đồng public hoặc logic khác, có thể inline chúng và gọi calculateShippingCents trực tiếp. Chúng được giữ ở đây để minh họa việc một thay đổi chính sách giờ có một nguồn sở hữu. Không được biến các wrapper này thành một tầng mới vĩnh viễn nếu chúng không thêm giá trị.

### 8.3. Không gom các công thức giống cú pháp nhưng khác chính sách

Nếu checkout có phí vận chuyển theo khuyến mãi, hóa đơn cần hiển thị phí đã chốt tại thời điểm mua, còn trang tóm tắt hiển thị ước tính theo biểu phí hiện tại, ba phép tính có thể cố ý khác nhau. Không nên ép chúng gọi một function chỉ vì hôm nay công thức trùng nhau.

Trước khi gom, hãy xác minh:

- Cùng chủ sở hữu chính sách?
- Cùng thời điểm áp dụng và version?
- Cùng đầu vào, đơn vị và cách làm tròn?
- Cùng quy tắc miễn phí, hoàn phí và vùng?
- Cùng ý nghĩa đối với người dùng và hệ thống lưu trữ?

Nếu không, hãy đặt tên cho các policy khác nhau và chỉ chia sẻ phần thật sự chung.

## 9. Test cho Shotgun Surgery sau khi gom quy tắc

~~~ts
assert.equal(
  calculateShippingCents({
    subtotalCents: 500_000,
    zone: "remote"
  }),
  0
);
assert.equal(
  calculateShippingCents({
    subtotalCents: 499_999,
    zone: "remote"
  }),
  40_000
);
assert.equal(
  calculateShippingCents({
    subtotalCents: 499_999,
    zone: "local"
  }),
  20_000
);
assert.throws(
  () => calculateShippingCents({
    subtotalCents: -1,
    zone: "local"
  }),
  /INVALID_SUBTOTAL/
);
~~~

Sau khi các caller được chuyển, có thể dùng cùng bộ test hợp đồng để xác nhận checkout, invoice và summary nhận kết quả theo chính sách chung. Nếu invoice cần phí đã chốt lịch sử, nó không nên tính lại theo chính sách hiện tại; thay vào đó đọc snapshot phí lúc tạo hóa đơn. Đây là một khác biệt nghiệp vụ cần được giữ rõ.

### 9.1. Thay đổi chính sách sau refactor

Nếu ngưỡng miễn phí đổi từ 500.000 lên 600.000 xu, chỉ sửa hằng số/chính sách trung tâm và cập nhật test biên. Các consumer không phải sao chép lại công thức. Nếu thay đổi buộc sửa nhiều consumer vì chữ ký đầu vào thay đổi, hãy phân biệt cập nhật contract có chủ đích với việc phải sửa nhiều bản sao logic.

## 10. Đối chiếu hai smell trong cùng một hệ thống

Một hệ thống có thể mắc cả hai smell:

- CheckoutCalculator chứa giảm giá, thuế và phí vận chuyển, nên bị sửa vì nhiều chính sách — Divergent Change.
- Phí vùng xa lại bị sao chép trong CheckoutCalculator, InvoiceBuilder và OrderSummaryService — Shotgun Surgery.

Điều đó có vẻ nghịch lý: cùng một quy tắc vừa nằm trong một lớp quá rộng, vừa xuất hiện ở nhiều lớp. Thực tế, class lớn có thể có một bản tính phí của riêng nó, trong khi các module khác vẫn sao chép phiên bản khác. Ta cần tách trách nhiệm độc lập và nguồn tri thức bị nhân bản theo hai bước có kiểm chứng.

### 10.1. Bản đồ thay đổi hai chiều

| Module | Giảm giá | Thuế | Phí vận chuyển |
| --- | --- | --- | --- |
| CheckoutCalculator | Có | Có | Có |
| InvoiceBuilder | Không | Có thể đọc snapshot | Có, đang tính lại |
| OrderSummaryService | Không | Không | Có, đang tính lại |
| ExportJob | Không | Không | Có, đang tính lại |

Một ô Có không tự động là smell: invoice có thể lưu tax snapshot hợp lệ. Điều cần điều tra là nơi nào ra quyết định, nơi nào chỉ đọc snapshot, và nơi nào sao chép công thức.

### 10.2. Thứ tự refactor gợi ý

1. Xác định chính sách nào có lý do thay đổi riêng trong CheckoutCalculator.
2. Tách DiscountPolicy, TaxPolicy và ShippingPolicy khi có owner riêng.
3. Xác định phí vận chuyển hiện tại có phải một chính sách duy nhất cho các consumer không.
4. Gom công thức tính phí vào một module/policy có contract rõ.
5. Với invoice, lưu snapshot đã chốt nếu cần lịch sử; không tính lại sai thời điểm.
6. Chuyển từng consumer và thêm test so sánh kết quả.
7. Xóa bản sao và wrapper thừa sau khi kiểm tra tất cả caller.

Không nên gộp hai công việc thành một PR khổng lồ nếu hệ thống thiếu test. Có thể tách theo từng policy để xác định lỗi và review dễ hơn.

## 11. Phân biệt với Long Method và Large Class

| Smell | Trọng tâm | Ví dụ |
| --- | --- | --- |
| Long Method | Một method dài, nhiều bước/nhánh làm khó hiểu luồng | calculate() vừa parse, validate, tính giá, ghi log |
| Large Class | Một class chứa nhiều dữ liệu/hành vi và nhiều lý do thay đổi | CheckoutManager quản lý giỏ, thanh toán, vận chuyển và email |
| Divergent Change | Một class bị sửa vì nhiều lý do độc lập | Một class tính giảm giá, thuế và vận chuyển |
| Shotgun Surgery | Một lý do thay đổi buộc sửa nhiều class | Công thức phụ phí vùng xa lặp trong nhiều module |

Long Method/Large Class có thể cùng xuất hiện với Divergent Change, nhưng không đồng nghĩa. Một class có thể không lớn mà vẫn có nhiều lý do thay đổi. Một method có thể dài nhưng vẫn là một thuật toán có trách nhiệm thống nhất.

## 12. Phân biệt với Duplicate Code và Feature Envy

### 12.1. Duplicate Code là bằng chứng có thể dẫn đến Shotgun Surgery

Nếu cùng một công thức được sao chép nhiều nơi, Duplicate Code có thể là cơ chế tạo ra Shotgun Surgery. Nhưng code trùng cú pháp chưa chắc trùng chính sách. Ví dụ phí 20.000 xu trong hai ngữ cảnh có thể mang ý nghĩa và thời điểm áp dụng khác nhau.

### 12.2. Feature Envy có thể là triệu chứng của trách nhiệm đặt sai

Một helper bên ngoài đọc nhiều field của Cart để tự tính subtotal có thể có Feature Envy. Nếu nhiều helper cùng làm điều đó, một thay đổi bất biến của Cart có thể tạo Shotgun Surgery. Cần xác minh subtotal thuộc Cart hay một policy khác trước khi Move Method.

### 12.3. Shotgun Surgery không phải cứ có nhiều caller là xấu

Một hàm public được gọi ở nhiều module có thể là nơi sở hữu quy tắc chung. Khi hợp đồng thay đổi, các caller cần cập nhật đúng là chuyện bình thường. Smell nằm ở việc một thay đổi nội dung quy tắc buộc sửa nhiều bản sao logic, không phải ở số caller gọi một API ổn định.

## 13. Lịch sử thay đổi là công cụ chẩn đoán quan trọng

Đọc code tại một thời điểm chỉ cho thấy cấu trúc hiện tại. Divergent Change và Shotgun Surgery liên quan đến cách hệ thống thay đổi theo thời gian, nên lịch sử PR/commit và ticket thường cung cấp bằng chứng tốt hơn.

### 13.1. Cách ghi nhận thay đổi

Với mỗi thay đổi trong khoảng thời gian phù hợp, ghi:

- Yêu cầu/chính sách: marketing, thuế, vận chuyển, dữ liệu hay giao diện.
- Module/class bị sửa: không chỉ file test, generated code hoặc rename.
- Lý do sửa: class bị chạm vì trách nhiệm của nó hay vì phải cập nhật một bản sao.
- Consumer/caller: có cần thay đổi vì hợp đồng mới không?
- Test bị tác động: test nghiệp vụ nào phải đổi, test nào chỉ cần giữ?
- Lỗi hồi quy: có nơi bị quên và tạo kết quả không nhất quán không?

### 13.2. Ma trận thay đổi

Ví dụ minh họa:

| Lần thay đổi | CheckoutCalculator | InvoiceBuilder | SummaryService | ExportJob |
| --- | --- | --- | --- | --- |
| Marketing đổi mã giảm giá | Sửa | — | — | — |
| Thuế đổi cách làm tròn | Sửa | Cập nhật snapshot | — | — |
| Phụ phí vùng xa đổi | Sửa | Sửa | Sửa | Sửa |
| Giao diện báo giá đổi | — | — | Sửa | — |

Hàng Marketing và thuế cho thấy CheckoutCalculator chịu nhiều lý do độc lập — nghi Divergent Change. Hàng phụ phí vùng xa cho thấy một quy tắc lan qua nhiều nơi — nghi Shotgun Surgery. Hàng cập nhật snapshot invoice có thể là hợp đồng dữ liệu cần thiết, không tự động là smell.

### 13.3. Chọn cửa sổ lịch sử phù hợp

Một PR lớn tái cấu trúc toàn module có thể chạm nhiều file vì lý do cơ học. Một bugfix khẩn cấp có thể tạm sửa nhiều nơi trước khi có refactor. Nên quan sát nhiều thay đổi tương tự qua thời gian, lọc rename/generated/test-only, và hỏi người sở hữu nghiệp vụ để hiểu lý do. Không dùng một thống kê git đơn lẻ để tự động kết luận.

## 14. Refactoring Divergent Change có kiểm soát

### 14.1. Bắt đầu từ trách nhiệm và chủ sở hữu

Với mỗi nhóm logic, trả lời:

1. Ai quyết định chính sách?
2. Chính sách thay đổi theo yêu cầu nào?
3. Dữ liệu nào cần để áp dụng?
4. Quy tắc có cần state hoặc dependency riêng không?
5. Có thể test độc lập không?

Nếu DiscountPolicy và TaxPolicy thay đổi bởi hai owner khác nhau, có hợp đồng riêng và có test riêng, tách chúng là hợp lý. Nếu hai method luôn đổi cùng nhau vì cùng một quy định, tách ra có thể chỉ tạo thêm lớp.

### 14.2. Extract Class không có nghĩa mỗi method một class

Extract Class phù hợp khi có một nhóm dữ liệu và hành vi tạo thành một trách nhiệm rõ. Không nên tách class chỉ để đạt số method tối đa nhỏ. Các policy có thể là pure function nếu không cần state/dependency; class/interface có giá trị khi cần thay thế implementation, inject dependency hoặc quản lý lifecycle.

### 14.3. Giữ application service ở đúng vai trò

CheckoutQuoteService vẫn phải phối hợp giảm giá, thuế và vận chuyển để tạo kết quả cuối. Nếu nó chỉ điều phối theo trình tự và không tự chứa chính sách chi tiết, đây không phải Divergent Change chỉ vì nó gọi ba policy. Nếu mỗi lần đổi policy vẫn phải sửa orchestration do các bước phụ thuộc lẫn nhau, đó có thể là trách nhiệm thực sự của quy trình.

### 14.4. Không tách quá sớm theo sơ đồ tổ chức

Marketing và Finance có thể là hai nhóm, nhưng điều đó chưa đủ để tạo hai module nếu quy tắc phụ thuộc chặt vào cùng một khái niệm. Lý do thay đổi và bất biến quan trọng hơn tên phòng ban. Tránh tạo hàng loạt service theo org chart khi không có boundary kỹ thuật.

## 15. Refactoring Shotgun Surgery có kiểm soát

### 15.1. Xác định một nguồn sự thật cho một quy tắc

Trước khi gom logic, liệt kê các phiên bản đang tồn tại, input, đơn vị, rounding, thời điểm và owner. Nếu chúng thực sự cùng chính sách, chọn một module/domain policy làm nguồn quyết định. Nếu chúng khác nhau, đặt tên riêng thay vì gộp.

### 15.2. Move Method hoặc Extract Function về nơi sở hữu

Một phép tính phí vận chuyển thuần có thể trở thành calculateShippingCents() trong module logistics. Nếu chính sách cần cấu hình vùng và version, một ShippingPolicy có hợp đồng rõ có thể phù hợp hơn. Không nên để controller tự quyết định mức phí chỉ vì nó đã có subtotal.

### 15.3. Tránh tạo một God Policy

Một class AllBusinessRules có mọi điều kiện giảm giá, thuế, phí, tồn kho và quyền có thể xóa duplicate code nhưng tạo Large Class mới. Hãy giữ từng policy theo lý do thay đổi, rồi để application service điều phối chúng.

### 15.4. Dùng snapshot khi lịch sử phải giữ nguyên

Hóa đơn phát hành hôm nay cần phản ánh chính sách và giá đã chốt tại thời điểm phát hành. Không nên tính lại phí bằng ShippingPolicy hiện tại mỗi lần đọc hóa đơn lịch sử nếu chính sách đã đổi. Có thể lưu shippingFeeCents, policyVersion hoặc snapshot thích hợp khi tạo hóa đơn.

### 15.5. Dùng contract test để giữ các consumer đồng bộ

Sau khi nhiều consumer gọi chung một policy, contract test xác nhận cùng input/version cho cùng kết quả. Integration test xác nhận các luồng checkout, invoice và summary sử dụng policy đúng thời điểm. Test phải phân biệt giá ước tính với giá đã chốt, không ép mọi consumer trả cùng kết quả khi hợp đồng khác nhau.

## 16. Các bẫy khi áp dụng refactoring

### 16.1. Gom logic quá khác nhau chỉ vì code giống nhau

Hai công thức có cùng phép cộng nhưng khác ngưỡng, version, đối tượng chịu phí hoặc chính sách hoàn tiền. Gộp chúng vào một helper tham số hóa quá nhiều có thể làm khó hiểu hơn. Trùng cú pháp không đồng nghĩa trùng tri thức.

### 16.2. Tách class nhưng vẫn để caller điều khiển chi tiết

Nếu tạo ShippingPolicy nhưng controller vẫn tự tính phí và chỉ gọi policy để lấy một hằng số, trách nhiệm chưa được chuyển. Cần xác định API mới có thực sự là nơi ra quyết định và caller đã loại bỏ bản sao hay chưa.

### 16.3. Thay một lớp lớn bằng nhiều Middle Man

Tách CheckoutCalculator thành DiscountFacade → DiscountService → DiscountPolicy → DiscountRuleProvider trong khi mỗi lớp chỉ forward có thể làm call graph dài hơn. Giữ abstraction có lý do thay đổi, contract hoặc dependency riêng; inline các tầng không có giá trị.

### 16.4. Tách theo từng team một cách cơ học

Team ownership có thể giúp hiểu lý do thay đổi, nhưng kiến trúc không nên phản chiếu org chart một cách cứng nhắc. Một policy có thể cần phối hợp nhiều nhóm nhưng vẫn có một nguồn quyết định. Cũng có thể một team sở hữu nhiều policy độc lập.

### 16.5. Refactor và đổi chính sách trong cùng một bước

Nếu vừa tách TaxPolicy vừa đổi cách làm tròn thuế, khi test thất bại khó xác định lỗi do cấu trúc hay do yêu cầu. Khi có thể, trước tiên bảo vệ hành vi cũ bằng test, sau đó tách trách nhiệm, rồi thay chính sách trong một thay đổi riêng.

## 17. Test chiến lược trước và sau

### 17.1. Characterization test

Ghi lại kết quả hệ thống đang tạo cho các input đại diện. Test giúp xác định refactor có làm đổi hành vi ngoài ý muốn không. Nếu code cũ có bug, đánh dấu rõ đó là hành vi sai cần sửa, không biến nó thành tiêu chuẩn nghiệp vụ.

### 17.2. Test theo trách nhiệm

- DiscountPolicy: mã hợp lệ, mã không tồn tại, giới hạn giảm, thời hạn.
- TaxPolicy: rate, taxable base, làm tròn và giới hạn số.
- ShippingPolicy: vùng, ngưỡng, giá trị đúng ngưỡng và snapshot.
- CheckoutQuoteService: thứ tự áp dụng policy và tổng cuối.

### 17.3. Test tính nhất quán giữa consumer

Nếu checkout và summary đều hiển thị phí ước tính, cùng policy/version phải cho kết quả tương ứng. Nếu invoice giữ phí đã chốt, test phải đảm bảo nó không bị tính lại theo chính sách mới khi đọc lịch sử.

### 17.4. Test thay đổi một lý do độc lập

Thử đổi tỷ lệ giảm giá trong fixture test. Những test thuế/vận chuyển không nên cần sửa nếu chính sách đó không thay đổi. Thử đổi phí vùng xa; tất cả consumer thực sự dùng cùng policy phải phản ánh thay đổi mà không cần sửa công thức riêng.

### 17.5. Test không chỉ kiểm tra số file

Đừng viết test buộc một policy phải nằm trong class có tên cố định nếu vị trí không phải hợp đồng. Hãy kiểm tra kết quả, lỗi, side effect, version và consistency. Architecture test có thể kiểm tra hướng dependency hoặc cấm controller import adapter database khi đó là quy tắc kiến trúc đã được thống nhất.

## 18. Đo lường và bằng chứng

| Bằng chứng | Hữu ích cho | Cách đọc |
| --- | --- | --- |
| Một class xuất hiện trong PR có nhiều nhãn yêu cầu khác nhau | Divergent Change | Có nhiều lý do độc lập cùng sửa một nơi? |
| Một ticket kéo theo nhiều file logic tương tự | Shotgun Surgery | Có bản sao quy tắc hoặc nguồn quyết định phân tán? |
| Tỷ lệ file logic phải sửa trên mỗi thay đổi policy | Shotgun Surgery | Phạm vi sửa có giảm sau khi gom đúng policy? |
| Số owner/nhóm nghiệp vụ sửa cùng một class | Divergent Change | Trách nhiệm có giao nhau quá rộng? |
| Fan-in/fan-out và dependency graph | Cả hai | Class có quá nhiều caller hoặc quá nhiều lý do bị phụ thuộc? |
| Số bản sao công thức | Shotgun Surgery/Duplicate Code | Các bản sao có cùng ngữ nghĩa không? |
| Số test phải cập nhật | Cả hai | Test phản ánh contract hay khóa implementation? |
| Thời gian review và tìm nơi sửa | Cả hai | Người sửa có tìm đúng owner nhanh hơn không? |
| Lỗi kết quả không nhất quán giữa consumer | Shotgun Surgery | Có nơi bị quên cập nhật hoặc dùng policy version khác? |
| Số module import hạ tầng | Sau refactor | Có vô tình kéo coupling sang tầng khác? |

Không có ngưỡng chung như “một class bị sửa năm lần là Divergent Change” hoặc “một PR chạm bảy file là Shotgun Surgery”. Hãy kết hợp lịch sử, lý do sửa, ngữ nghĩa và test.

## 19. Phân biệt thay đổi nhiều file hợp lý với Shotgun Surgery

Một thay đổi API OrderSummary thêm trường currency có thể cần sửa:

- DTO và mapper.
- API schema.
- Consumer type.
- Contract test.
- Tài liệu tích hợp.

Đó là thay đổi hợp đồng xuyên ranh giới, không tự động là Shotgun Surgery. Mỗi nơi có trách nhiệm riêng với schema/consumer. Ngược lại, nếu một chính sách phí vùng xa bị copy ở bốn module và mọi nơi đều phải đổi cùng một điều kiện nghiệp vụ, đó là dấu hiệu mạnh.

### 19.1. Kiểm tra cùng một lý do thay vì cùng một PR

Một PR có thể chứa nhiều thay đổi liên quan đến một tính năng mới nhưng thuộc nhiều owner hợp lệ. Một ticket có thể chia thành nhiều PR nhưng vẫn là một quy tắc phải sửa ở nhiều bản sao. Đơn vị phân tích là lý do thay đổi, không phải số PR hoặc số file.

### 19.2. Kiểm tra cùng một class thay vì cùng một module

Divergent Change thường được quan sát ở một class/module có nhiều trách nhiệm. Nhưng không phải toàn bộ module lớn bị sửa bởi nhiều team là smell; module có thể là một package điều phối nhiều thành phần độc lập. Hãy khoanh đơn vị sở hữu logic cụ thể và kiểm tra lý do thay đổi của nó.

## 20. Bài tập tình huống và gợi ý lời giải

### Bài 1. Một class, ba yêu cầu độc lập

InvoiceCalculator chứa logic tính VAT, chiết khấu khách hàng thân thiết và phí xử lý thanh toán. Ba nhóm nghiệp vụ thay đổi độc lập, mỗi lần đều sửa cùng class.

**Gợi ý:** Nghi Divergent Change. Xác định owner và bất biến từng chính sách; có thể tách TaxPolicy, LoyaltyDiscountPolicy, PaymentFeePolicy rồi để invoice calculator điều phối. Không tách nếu các quy tắc thực sự cùng thay đổi và không có boundary riêng.

### Bài 2. Một quy tắc ở nhiều nơi

Phí hoàn hàng được tính trong ReturnController, RefundService, CustomerPortal và BatchRefundJob. Mỗi nơi dùng một mức phí gần giống nhưng đã lệch sau vài lần sửa.

**Gợi ý:** Nghi Shotgun Surgery kết hợp Duplicate Code. Trước khi gom, xác nhận có cùng chính sách và thời điểm áp dụng không. Tạo một ReturnFeePolicy có contract/version rõ, chuyển từng caller và test kết quả lịch sử.

### Bài 3. Một PR sửa mười file

Nhóm thêm field currency vào public API, cập nhật schema, SDK, client, docs và contract test.

**Gợi ý:** Chưa đủ gọi Shotgun Surgery. Đây có thể là cập nhật contract có chủ đích. Cần phân biệt với việc một công thức tính tiền bị sao chép và phải sửa ở nhiều class.

### Bài 4. Một class 20 dòng nhưng nhiều lý do

NotificationSelector có ba method nhỏ: chọn kênh marketing, chọn kênh cảnh báo bảo mật và chọn kênh hóa đơn. Mỗi chính sách do một owner khác nhau và thay đổi độc lập.

**Gợi ý:** Có thể là Divergent Change dù class ngắn. Tách theo policy/owner có ý nghĩa; đừng dùng số dòng làm tiêu chí duy nhất.

### Bài 5. Hai công thức giống nhau nhưng khác version

Checkout tính phí vận chuyển hiện tại; Invoice hiển thị phí đã chốt tại thời điểm mua. Hai công thức hiện giống nhau nhưng invoice phải giữ lịch sử.

**Gợi ý:** Không tự gom thành một lời gọi tính lại. Checkout có thể dùng ShippingPolicy hiện hành; Invoice đọc snapshot đã chốt và policyVersion. Hai nơi có ngữ nghĩa thời gian khác nhau.

### Bài 6. Một class bị sửa bởi nhiều team

OrderApplicationService được sửa bởi đội API, đội database và đội vận hành, nhưng mọi thay đổi chỉ liên quan đến việc điều phối cùng một quy trình giao hàng.

**Gợi ý:** Chưa đủ kết luận Divergent Change. Kiểm tra các lý do có thật sự độc lập không; class điều phối có thể cần thay đổi khi workflow đổi. Nếu nó còn chứa rule thuế, quyền và mapping DB, mới có cơ sở tách trách nhiệm.

### Bài 7. Một policy chung nhưng nhiều wrapper

CheckoutFee, InvoiceFee và SummaryFee đều gọi cùng ShippingPolicy nhưng mỗi nơi giữ một class wrapper chỉ forward.

**Gợi ý:** Quy tắc đã tập trung, nhưng các wrapper có thể là Middle Man. Xác minh public contract/DI/interceptor; nếu không thêm giá trị, inline wrapper và gọi policy trực tiếp.

### Bài 8. Một lớp lớn và nhiều bản sao cùng lúc

CheckoutManager chứa tax, discount, shipping; đồng thời invoice và summary sao chép một phần shipping logic.

**Gợi ý:** Có thể đồng thời có Divergent Change và Shotgun Surgery. Tách policy theo lý do thay đổi, sau đó hợp nhất phần shipping thật sự chung. Giữ snapshot invoice và tránh tạo một GodPolicy.

## 21. Checklist review

Trước khi refactor, hãy trả lời:

1. Thay đổi nào đang được phân tích? Là một yêu cầu chính sách hay một thay đổi hợp đồng?
2. Một lớp có bao nhiêu lý do độc lập khiến nó phải sửa? Có bằng chứng từ PR/commit và owner không?
3. Một lý do có buộc sửa nhiều nơi? Những nơi đó đang lặp cùng tri thức hay có trách nhiệm riêng?
4. Các công thức có thật sự cùng ngữ nghĩa? Đơn vị, version, rounding, thời điểm và ngoại lệ có giống nhau không?
5. Ai sở hữu chính sách? Có nên tách policy, entity method hoặc domain service?
6. Có snapshot lịch sử cần giữ? Đừng tính lại dữ liệu đã chốt theo quy tắc hiện tại.
7. Test nào mô tả hành vi cũ và mong muốn? Có test biên, lỗi và consistency giữa consumer không?
8. Refactoring có tạo Middle Man, Large Class hoặc abstraction dự đoán không?
9. Phạm vi thay đổi sau refactor có hợp lý hơn không? Có thể thay một policy mà không sửa nơi không liên quan?
10. Bằng chứng sau refactor là gì? Số bản sao, thời gian review, lỗi lệch kết quả, dependency và test.

## 22. Tổng kết

Divergent Change và Shotgun Surgery là hai hướng lan truyền thay đổi khác nhau. Divergent Change xảy ra khi một lớp/module phải thay đổi vì nhiều lý do độc lập; Shotgun Surgery xảy ra khi một lý do thay đổi buộc phải sửa nhiều lớp/module. Một hệ thống có thể mắc cả hai, chẳng hạn class tính báo giá ôm nhiều chính sách trong khi một quy tắc phí lại bị sao chép ở nhiều consumer.

Hãy xác minh bằng lịch sử thay đổi, owner, ngữ nghĩa chính sách, call graph và test, không chỉ số dòng hay số file. Với Divergent Change, tách trách nhiệm theo lý do thay đổi bằng Extract Class, Move Method hoặc policy có contract rõ. Với Shotgun Surgery, tập trung một quy tắc thực sự chung bằng Extract Function/Move Method/module policy, đồng thời giữ snapshot và các khác biệt nghiệp vụ có chủ đích.

Refactoring tốt làm cho một lý do thay đổi chủ yếu tác động đúng nơi sở hữu nó, và những trách nhiệm độc lập có thể tiến hóa riêng mà không tạo ra một mạng lưới bản sao. Mục tiêu là giảm chi phí sửa đổi và lỗi không nhất quán, chứ không phải đạt số lớp hoặc số file tối thiểu.
