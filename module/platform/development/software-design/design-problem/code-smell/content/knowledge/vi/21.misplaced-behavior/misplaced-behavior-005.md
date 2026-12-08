# Cân nhắc chuyển dữ liệu thay vì chỉ di chuyển phương thức

Một phương thức dùng rất nhiều trường của đối tượng khác thường bị nghi ngờ là **Feature Envy**: hành vi đang "quan tâm" dữ liệu ở nơi khác hơn dữ liệu của lớp sở hữu nó. Phản xạ phổ biến là **Move Method** — chuyển phương thức sang lớp chứa những trường bị đọc nhiều nhất. Nhưng cách đó có thể sai: phương thức có thể thuộc một **chính sách độc lập**, cần dữ liệu của nhiều đối tượng, hoặc thực hiện I/O không nên đưa vào entity. Trong những trường hợp ấy, **chuyển dữ liệu về đúng chủ sở hữu**, **truyền một snapshot có nghĩa** hoặc **điều chỉnh ranh giới dữ liệu** có thể rõ ràng và an toàn hơn việc di chuyển phương thức.

Bài học thuộc chương **Hành vi đặt sai chỗ** trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện các code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc. Ở bài này, câu hỏi trọng tâm là:

> **Khi hành vi cần nhiều dữ liệu từ một nơi khác, liệu hành vi đang ở sai chỗ, hay chính dữ liệu, vòng đời và giao diện cung cấp dữ liệu mới đang được đặt sai chỗ?**

Ta sẽ phân biệt **Move Method**, **Move Field**, **đưa dữ liệu thành value object/snapshot**, **truyền dữ liệu qua boundary** và **giữ domain service hoặc adapter** khi phù hợp. Mục tiêu không phải dồn mọi công thức vào một class, mà là đặt đúng nơi sở hữu **bất biến, quyết định và nguồn chân lý**.

## 1. Vì sao số lần truy cập trường không đủ để quyết định Move Method?

Xét một phép tính phí vận chuyển nhận đơn hàng:

~~~ts
function shippingFeeCents(
  order: Order,
  speed: DeliverySpeed
): number {
  const subtotal = order.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
  if (
    order.destinationZone === "local" &&
    speed === "standard" &&
    subtotal >= 10_000
  ) {
    return 0;
  }
  return speed === "express" ? 1_800 : 500;
}
~~~

Hàm đọc nhiều trường của `Order`, nhưng **không thể kết luận** ngay rằng nên chuyển toàn bộ nó thành `Order.shippingFeeCents()`. Có thể:

- Phí vận chuyển thay đổi theo **chính sách của nhà vận chuyển**, không theo vòng đời dữ liệu đơn hàng.
- Một đơn cần tính nhiều phương án giao hàng; đặt công thức và bảng giá trong `Order` sẽ khiến entity phải biết nhiều chiến lược.
- Phí có thể phụ thuộc cấu hình vùng, phiên bản chính sách, thời điểm hiệu lực hoặc dịch vụ ngoài.
- Hành vi tại đây cần dữ liệu đơn hàng nhưng **chủ sở hữu quyết định giá** có thể là `ShippingPolicy`.

Đoạn ví dụ ngắn chỉ minh họa sự phân biệt về nơi sở hữu hành vi; mức phí trong nhánh cuối chưa mô tả đầy đủ mọi vùng và phương thức vận chuyển. Ví dụ hoàn chỉnh sẽ được xây ở các mục tiếp theo.

### 1.1. Nhìn vào "lý do thay đổi", không chỉ số trường được đọc

| Câu hỏi | Nếu câu trả lời thiên về đối tượng dữ liệu | Nếu câu trả lời thiên về policy/service |
| --- | --- | --- |
| Ai sở hữu bất biến được kiểm tra? | Entity/aggregate tự phải bảo vệ trạng thái | Quy tắc phụ thuộc chính sách hoặc dữ liệu ngoài |
| Khi nào quy tắc thay đổi? | Khi vòng đời/khái niệm của entity thay đổi | Khi giá, thuế, chương trình hay hệ thống ngoài thay đổi |
| Có cần nhiều đối tượng để quyết định? | Chủ yếu dữ liệu nội tại của một entity | Nhiều aggregate, phiên bản chính sách, cấu hình hoặc port |
| Có I/O, retry, transaction hoặc quyền truy cập? | Thường không đưa trực tiếp vào entity | Điều phối tại application/integration layer |
| Method có thể chạy trên snapshot bất biến? | Có thể là domain method hoặc pure function | Có thể là domain service/policy nhận value object |
| Nếu chuyển method, coupling thay đổi thế nào? | Giảm nơi sửa trạng thái và làm rõ invariant | Có nguy cơ buộc entity import framework, bảng giá hoặc SDK |

Một phép đếm "7 lần đọc `order`, 1 lần đọc `this`" có thể giúp phát hiện ứng viên Feature Envy, **không phải luật tự động để di chuyển phương thức**.

### 1.2. Ba câu hỏi cần tách riêng

**(1) Dữ liệu thuộc về ai?** Ví dụ địa chỉ giao hàng của đơn đã xác nhận phải thuộc snapshot đơn hàng, hay chỉ đọc từ hồ sơ khách hàng hiện tại?

**(2) Ai quyết định?** Ví dụ bảng phí có thuộc chính sách giao vận độc lập hay bất biến nội tại của đơn?

**(3) Ai điều phối?** Ví dụ khi phí đã được tính, ai lưu báo giá, thực hiện thanh toán và phát event?

Một thiết kế tốt có thể có ba chủ thể khác nhau. Chỉ vì `ShippingPolicy` đọc `Order.destinationZone` không có nghĩa cần chuyển cả chính sách vào `Order`.

## 2. "Chuyển dữ liệu" có nhiều ý nghĩa khác nhau

Thuật ngữ chuyển dữ liệu trong refactoring dễ bị dùng lẫn. Cần xác định rõ **chuyển quyền sở hữu**, **chuyển giá trị qua ranh giới** hay **chụp dữ liệu tại một thời điểm**.

| Kỹ thuật hoặc hướng thay đổi | Thay đổi chính | Ví dụ | Cần kiểm tra |
| --- | --- | --- | --- |
| **Move Field** | Đổi lớp sở hữu một trường | `destinationZone` rời calculator để vào `ShippingQuote` | Vòng đời, bất biến và caller cũ |
| **Introduce Parameter Object** | Gom các tham số cùng một ngữ cảnh thành đối tượng có tên | `ShippingQuoteInput` chứa vùng, loại giao, giá trị đơn | Không tạo "túi dữ liệu" mơ hồ và coupling mới |
| **Preserve Whole Object** | Truyền object có ý nghĩa thay vì tách từng primitive | Truyền `ShippingAddress` thay vì `country, region, postalCode` | Chỉ truyền những gì đúng boundary, tránh lộ quá nhiều state |
| **Snapshot / Value Object** | Chụp giá trị cần dùng và giữ nhất quán trong một use case | Vùng giao hàng đã chọn cho báo giá v3 | Khác hành vi nếu trước kia đọc dữ liệu "live" |
| **Data Transfer / Adapter** | Chuyển dữ liệu đã được xác thực vào domain/policy | Từ API DTO sang `ShippingQuote` | Đúng đơn vị, chuẩn hóa, privacy và version |
| **Move Method** | Chuyển logic thực thi sang chủ thể sở hữu hành vi | `order.confirm()` bảo vệ trạng thái | Không kéo I/O và phụ thuộc sai hướng vào entity |
| **Extract Domain Service / Policy** | Giữ quyết định ở thành phần độc lập | `ShippingPolicy.feeFor(quote)` | Ai giữ phiên bản, state và nguồn chân lý |

**Move Field** là thay đổi về **nơi sở hữu dữ liệu**. **Truyền một DTO hoặc snapshot** không nhất thiết đổi quyền sở hữu gốc; có thể chỉ tạo **bản sao phục vụ một phép quyết định**. Hai việc này tác động đến hợp đồng và khả năng bảo trì theo các cách khác nhau.

### 2.1. Chuyển dữ liệu không đồng nghĩa sao chép vô hạn

Một tình huống:

~~~ts
function calculateFee(
  zone: string,
  tier: string,
  subtotalCents: number,
  delivery: string
): number {
  // Quy tắc phí...
  return 0;
}
~~~

Bốn tham số primitive có thể khiến caller truyền sai thứ tự hoặc đơn vị. Một `ShippingQuoteInput` có tên trường và kiểu có thể giúp. Nhưng tạo thêm `ShippingContextManager`, `ShippingContextFacade`, `ShippingInputWrapper` chỉ chuyển tiếp nhau lại là **cấu trúc ít giá trị**, không phải cải thiện ownership.

Nếu policy chỉ cần `destinationZone` và `subtotalCents`, không nên chuyển toàn bộ object `Customer` với email, số điện thoại và hồ sơ nhạy cảm vào policy chỉ để tránh gõ hai tham số.

## 3. Chẩn đoán: chuyển phương thức hay chuyển dữ liệu?

Giả sử `OrderManager` đọc `order.status`, `order.lines` và `order.paymentState` để tự gán `status = "confirmed"`. Nếu quy tắc "đơn chỉ được xác nhận khi thỏa điều kiện" là **bất biến của đơn**, `Move Method` hoặc tạo `Order.confirm()` có thể đúng. Đặc biệt khi nhiều caller đang tự gán `status`, đây còn là dấu hiệu Data Class.

Ngược lại, một `ShippingPolicy` đọc `order.destinationZone`, `order.lines` và một bảng phí theo vùng. Nếu bảng phí được quản lý độc lập, có thể nên:

1. Đặt **dữ liệu giao hàng** tại `Order` hoặc `ShippingQuote` đúng vòng đời.
2. Truyền **snapshot có nghĩa** tới `ShippingPolicy`.
3. Giữ **phương thức quyết định phí** trong policy.
4. Giữ việc lưu đơn, gọi nhà vận chuyển và gửi thông báo trong use case phù hợp.

### 3.1. Ma trận quyết định ban đầu

| Dấu hiệu | Hướng ưu tiên điều tra | Vì sao |
| --- | --- | --- |
| Method ngoài trực tiếp sửa nhiều trường của một entity để bảo vệ cùng invariant | **Move Method / Encapsulate Field** | Entity cần kiểm soát đường thay đổi trạng thái |
| Một field được giữ ở service chung nhưng có vòng đời theo từng đơn hoặc request | **Move Field / đưa vào context riêng** | Dữ liệu đang sống lâu hơn chủ thể sở hữu thật |
| Nhiều primitive luôn đi cùng một use case | **Introduce Parameter Object** | Diễn đạt đầu vào rõ và giảm nhầm đơn vị/thứ tự |
| Phép tính phụ thuộc chính sách thay đổi độc lập | **Giữ domain service/policy**, truyền input có tên | Tránh gắn phụ thuộc policy vào entity |
| Method vừa quyết định vừa ghi DB/gọi mạng | **Tách decision khỏi orchestration/I/O** | Không đẩy side effect sang đối tượng chỉ nên giữ invariant |
| Giá trị thuộc giao dịch lịch sử bị đọc từ hồ sơ khách hàng hiện tại | **Chụp snapshot thuộc giao dịch** | Tránh dữ liệu "trôi" theo thay đổi sau này |
| Hai miền nghiệp vụ chỉ có cấu trúc dữ liệu giống nhau | **Giữ ownership độc lập** | Cùng hình dạng không có nghĩa cùng lý do thay đổi |

Đây là **heuristic**, không phải thuật toán có đáp án sẵn. Cần đối chiếu caller, contract, lịch sử sửa lỗi và test trước khi đổi thiết kế.

## 4. Ví dụ xuyên suốt: vùng giao hàng nằm nhầm trong calculator

Giả sử ứng dụng bán hàng có **dự thảo đơn hàng** `OrderDraft` với ID và các dòng sản phẩm. Phí vận chuyển được tính theo:

- **Vùng**: `local` hoặc `remote`.
- **Hình thức**: `standard` hoặc `express`.
- **Tổng hàng**: số cent của các dòng.
- Nội địa (`local`) giao tiêu chuẩn được miễn phí nếu tổng hàng **từ 10.000 cent**.
- Các trường hợp còn lại: local standard **500 cent**, local express **1.800 cent**, remote standard **2.500 cent**, remote express **4.200 cent**.

Đơn giá là số nguyên không âm, số lượng là số nguyên dương; tất cả phép cộng/nhân trong ví dụ nằm trong miền số nguyên an toàn của JavaScript. Dữ liệu được xác thực ở boundary trước khi đi vào phép tính minh họa. Ta không bàn về thuế, nhiều đơn vị tiền, phụ phí khối lượng hay mức phí theo thời gian ở đoạn này.

### 4.1. Kiểu dữ liệu ban đầu

~~~ts
// shipping-types.ts
export type ShippingZone = "local" | "remote";
export type DeliverySpeed = "standard" | "express";

export type OrderLine = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

export type OrderDraft = Readonly<{
  id: string;
  lines: readonly OrderLine[];
}>;

export function subtotalCents(
  lines: readonly OrderLine[]
): number {
  return lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
}
~~~

`OrderDraft` không chứa vùng giao hàng. Thay vào đó, một calculator được khởi tạo với vùng, như thể đó là cấu hình của chính calculator.

### 4.2. Trước: dữ liệu theo báo giá bị giữ trong đối tượng tính toán

~~~ts
// shipping-before.ts
import {
  type DeliverySpeed,
  type OrderDraft,
  type ShippingZone,
  subtotalCents,
} from "./shipping-types";

export class ShippingCalculatorBefore {
  constructor(
    private readonly destinationZone: ShippingZone
  ) {}

  feeFor(
    draft: OrderDraft,
    speed: DeliverySpeed
  ): number {
    const subtotal = subtotalCents(draft.lines);

    if (
      this.destinationZone === "local" &&
      speed === "standard" &&
      subtotal >= 10_000
    ) {
      return 0;
    }

    if (this.destinationZone === "local") {
      return speed === "express" ? 1_800 : 500;
    }
    return speed === "express" ? 4_200 : 2_500;
  }
}

export function quoteShippingBefore(
  draft: OrderDraft,
  zone: ShippingZone,
  speed: DeliverySpeed
): number {
  // API công khai trong ví dụ nhận vùng riêng ở mỗi lời gọi.
  return new ShippingCalculatorBefore(zone).feeFor(
    draft,
    speed
  );
}
~~~

Đây là thiết kế **có thể chạy đúng** khi mỗi calculator được tạo cho đúng một báo giá. Tuy nhiên, `destinationZone` có **vòng đời theo báo giá/đơn hàng**, không phải thuộc tính bền vững của một *loại thuật toán tính phí*.

Nếu một developer tái sử dụng instance calculator ở nhiều đơn:

~~~ts
const localCalculator = new ShippingCalculatorBefore("local");

const orderA: OrderDraft = {
  id: "A",
  lines: [{ unitPriceCents: 4_000, quantity: 1 }],
};
const orderB: OrderDraft = {
  id: "B",
  lines: [{ unitPriceCents: 12_000, quantity: 1 }],
};

localCalculator.feeFor(orderA, "standard"); // 500.
localCalculator.feeFor(orderB, "standard"); // 0.
~~~

Nếu đơn B thực sự giao `remote`, phép tính ở dòng cuối **sai ngữ cảnh**: người gọi không có cách truyền vùng đúng cho B, vì zone bị gắn vào instance. Đây là tín hiệu sai ranh giới **dữ liệu**, không nhất thiết là lý do để di chuyển `feeFor` vào `OrderDraft`.

### 4.3. Cách chẩn đoán trách nhiệm

| Thành phần | Điều đang giữ hoặc làm | Nên sở hữu gì? |
| --- | --- | --- |
| `OrderDraft` | ID và các dòng hàng | Dữ liệu hiện hành của dự thảo đơn |
| `ShippingCalculatorBefore` | Vùng của một báo giá + công thức phí | Quy tắc phí; **không nên tự giữ vùng theo từng báo giá** nếu calculator có thể tái sử dụng |
| Entry function `quoteShippingBefore` | Nhận `draft`, `zone`, `speed` | Ranh giới truyền dữ liệu và giữ chữ ký đang được caller dùng |
| Chính sách vận chuyển | Ngưỡng và các mức phí | Một nguồn chân lý có version/owner khi quy tắc phức tạp hơn |

**Khả năng sai của thiết kế hiện tại:** constructor trộn một dữ liệu có vòng đời theo **báo giá** vào object có thể được hiểu là **policy dùng lại**. Một refactoring tốt có thể chuyển vùng vào **`ShippingQuote`**, giữ phương thức tính phí trong policy.

## 5. Sau refactoring: chuyển dữ liệu vào snapshot, giữ phương thức ở policy

Thay vì một calculator giữ `destinationZone`, ta tạo **giá trị đầu vào có nghĩa** cho một quyết định phí, gồm ID đơn, vùng giao và các dòng hàng được chụp tại lúc tạo báo giá. `ShippingPolicy` nhận giá trị này và loại giao hàng.

### 5.1. TypeScript: một nguồn dữ liệu rõ và một policy thuần

~~~ts
// shipping-after.ts
import {
  type DeliverySpeed,
  type OrderDraft,
  type OrderLine,
  type ShippingZone,
  subtotalCents,
} from "./shipping-types";

export type ShippingQuote = Readonly<{
  orderId: string;
  destinationZone: ShippingZone;
  lines: readonly OrderLine[];
}>;

export function createShippingQuote(
  draft: OrderDraft,
  destinationZone: ShippingZone
): ShippingQuote {
  // Dữ liệu phẳng: tạo bản sao từng dòng và mảng;
  // không giữ tham chiếu mutable từ caller.
  const copiedLines = Object.freeze(
    draft.lines.map((line) => Object.freeze({ ...line }))
  );
  return Object.freeze({
    orderId: draft.id,
    destinationZone,
    lines: copiedLines,
  });
}

export class ShippingPolicy {
  feeFor(
    quote: ShippingQuote,
    speed: DeliverySpeed
  ): number {
    const subtotal = subtotalCents(quote.lines);

    if (
      quote.destinationZone === "local" &&
      speed === "standard" &&
      subtotal >= 10_000
    ) {
      return 0;
    }

    if (quote.destinationZone === "local") {
      return speed === "express" ? 1_800 : 500;
    }
    return speed === "express" ? 4_200 : 2_500;
  }
}

// Adapter tương thích: vẫn ba đối số và kết quả là number.
export function quoteShippingAfter(
  draft: OrderDraft,
  zone: ShippingZone,
  speed: DeliverySpeed
): number {
  const quote = createShippingQuote(draft, zone);
  return new ShippingPolicy().feeFor(quote, speed);
}
~~~

Ở đây **phương thức `feeFor` vẫn thuộc `ShippingPolicy`** vì các mức phí và ngưỡng thuộc chính sách vận chuyển. Điều đã được chuyển là **vùng giao hàng**, từ trạng thái của calculator sang một phần của **đầu vào của quyết định**.

`ShippingQuote` đồng thời trả lời câu hỏi: "phép tính này dùng **vùng nào** và **những dòng hàng nào**?" Đó là một giá trị có nghĩa, không phải một class trung gian chỉ để tăng số đối tượng.

### 5.2. Lợi ích về ownership và khả năng tái sử dụng

- Một instance `ShippingPolicy` **không mang trạng thái vùng của request trước**, nên có thể được dùng cho các báo giá khác nhau mà không giữ ngữ cảnh sai.
- `destinationZone` xuất hiện ngay trên **`ShippingQuote`**, nơi mô tả một quyết định có đầu vào cụ thể.
- Bản sao các dòng làm dữ liệu của báo giá **không bị thay đổi từ ngoài qua alias đầu vào** trong phạm vi kiểu dữ liệu phẳng ở ví dụ.
- `quoteShippingAfter` giữ chữ ký vào/ra tương đương `quoteShippingBefore` cho consumer đang dùng một lời gọi đồng bộ.
- Nếu sau này cần thử hai cách giao hàng cho cùng báo giá, cùng một `ShippingQuote` có thể được đưa vào policy với `"standard"` hoặc `"express"`.

### 5.3. Phần nào **chưa** được chứng minh?

Bản mới chưa tự động chứng minh:

- Phí vận chuyển luôn đúng nghiệp vụ ở mọi quốc gia/tiền tệ;
- Bảng giá được version hóa và cập nhật đúng thời điểm;
- `ShippingQuote` được hydrate chỉ từ nguồn đáng tin và được phân quyền;
- Không có consumer cũ nào phụ thuộc vào class `ShippingCalculatorBefore` như một API đã xuất bản;
- Vùng chụp trong báo giá luôn là vùng cuối cùng khi đơn được xác nhận;
- Dữ liệu bất biến tại mọi runtime nếu caller ép kiểu hoặc dùng object có cấu trúc lồng sâu.

Trong ví dụ, `Readonly` giúp ở compile time; `Object.freeze` được áp dụng nông trên quote, mảng và từng dòng, vốn chỉ chứa primitive. `Object.freeze` không phải giải pháp tổng quát cho `Date`, `Map`, class instance hoặc dữ liệu lồng sâu.

### 5.4. Luồng sau khi đặt đúng data và policy

~~~mermaid
flowchart TD
    A["Caller / Checkout"] -->|"draft + zone đúng scope"| B["createShippingQuote"]
    B -->|"snapshot: zone + lines"| C["ShippingQuote"]
    C --> D["ShippingPolicy.feeFor"]
    E["deliverySpeed"] --> D
    D --> F["feeCents"]
    F --> G["Application use case: hiển thị hoặc chốt phí"]
    G --> H["Lưu snapshot khi giao dịch được xác nhận"]
~~~

Điểm phân biệt quan trọng là **policy có quyền đọc dữ liệu** để ra quyết định, nhưng **không sở hữu dữ liệu thuộc từng đơn**, và **use case** quyết định có chốt, lưu hoặc xuất bản kết quả không.

## 6. Kiểm thử bảo toàn hành vi trước và sau

Khi chuyển nơi dữ liệu được giữ, phải bảo vệ **đầu ra, nguồn dữ liệu, phiên bản và các tác dụng phụ** mà consumer quan sát. Với công thức thuần ở ví dụ, có thể viết bảng ca kiểm thử theo cả miền giá trị và ngưỡng.

### 6.1. Test Vitest cho các mức phí

Ví dụ các file `shipping-types.ts`, `shipping-before.ts` và `shipping-after.ts` ở trên đã được lưu cạnh nhau:

~~~ts
// shipping.test.ts
import { describe, expect, it } from "vitest";
import { quoteShippingBefore } from "./shipping-before";
import {
  ShippingPolicy,
  createShippingQuote,
  quoteShippingAfter,
} from "./shipping-after";
import {
  type DeliverySpeed,
  type OrderDraft,
  type ShippingZone,
} from "./shipping-types";

const draft: OrderDraft = {
  id: "order-1",
  lines: [{ unitPriceCents: 1_000, quantity: 5 }],
};

const scenarios: Array<{
  zone: ShippingZone;
  speed: DeliverySpeed;
  subtotalCents: number;
  expectedFeeCents: number;
}> = [
  {
    zone: "local",
    speed: "standard",
    subtotalCents: 9_999,
    expectedFeeCents: 500,
  },
  {
    zone: "local",
    speed: "standard",
    subtotalCents: 10_000,
    expectedFeeCents: 0,
  },
  {
    zone: "local",
    speed: "express",
    subtotalCents: 20_000,
    expectedFeeCents: 1_800,
  },
  {
    zone: "remote",
    speed: "standard",
    subtotalCents: 20_000,
    expectedFeeCents: 2_500,
  },
  {
    zone: "remote",
    speed: "express",
    subtotalCents: 20_000,
    expectedFeeCents: 4_200,
  },
];

describe("phí giao hàng sau khi chuyển dữ liệu", () => {
  for (const scenario of scenarios) {
    it(
      "giữ phí với vùng " + scenario.zone +
      ", hình thức " + scenario.speed +
      ", tổng " + scenario.subtotalCents,
      () => {
        const input: OrderDraft = {
          id: "test",
          lines: [{
            unitPriceCents: scenario.subtotalCents,
            quantity: 1,
          }],
        };

        expect(
          quoteShippingAfter(
            input,
            scenario.zone,
            scenario.speed
          )
        ).toBe(scenario.expectedFeeCents);

        expect(
          quoteShippingBefore(
            input,
            scenario.zone,
            scenario.speed
          )
        ).toBe(scenario.expectedFeeCents);
      }
    );
  }

  it("một policy tính các vùng khác nhau không lẫn state", () => {
    const policy = new ShippingPolicy();
    const local = createShippingQuote(draft, "local");
    const remote = createShippingQuote(draft, "remote");

    expect(policy.feeFor(local, "standard")).toBe(500);
    expect(policy.feeFor(remote, "standard")).toBe(2_500);
    expect(policy.feeFor(local, "standard")).toBe(500);
  });
});
~~~

Test các ngưỡng giúp tránh thay sai điều kiện `>=`; test local → remote → local chứng minh một policy dùng lại không giữ vùng từ lời gọi trước. Tuy nhiên, kiểm tra cùng kết quả giữa hai bản **không chứng minh chính sách gốc đúng** — ta vẫn cần kỳ vọng độc lập từ yêu cầu được xác nhận.

### 6.2. Test ownership: thay dữ liệu đầu vào không ảnh hưởng snapshot

~~~ts
import { expect, it } from "vitest";
import {
  ShippingPolicy,
  createShippingQuote,
} from "./shipping-after";
import { type OrderDraft } from "./shipping-types";

it("báo giá đã tạo không đổi khi caller sửa dòng hàng", () => {
  const lines = [
    { unitPriceCents: 1_000, quantity: 5 },
  ];
  const original: OrderDraft = {
    id: "order-2",
    lines,
  };
  const quote = createShippingQuote(original, "local");
  const policy = new ShippingPolicy();

  expect(policy.feeFor(quote, "standard")).toBe(500);

  // Bên ngoài thay đổi dữ liệu của dự thảo đơn.
  lines[0].quantity = 20;
  lines.push({ unitPriceCents: 1_000, quantity: 1 });

  expect(policy.feeFor(quote, "standard")).toBe(500);
  expect(quote.lines).toHaveLength(1);
});
~~~

Đây là kiểm thử **ngữ nghĩa snapshot** của `ShippingQuote`. Nó không tự chứng minh một giao dịch khác ở database không thể thay giá/địa chỉ; khi chốt phí, hệ thống có thể cần **version token, transaction, optimistic locking hoặc kiểm tra lại chính sách**.

### 6.3. Test hợp đồng các bên gọi

Khi API `quoteShippingBefore` là một hàm **public đã được các package khác sử dụng**, không thể chỉ xóa tên hàm và thay bằng `quoteShippingAfter` rồi gọi là refactor nội bộ. Cần giữ adapter với **đúng tên export, kiểu, thứ tự tham số, đồng bộ/bất đồng bộ và hành vi lỗi** cho tới khi có kế hoạch versioning.

Bảng kiểm tra:

| Bề mặt hợp đồng | Trước | Sau mong muốn |
| --- | --- | --- |
| Đầu vào | `draft, zone, speed` | Giữ nguyên ở facade cũ |
| Đầu ra | Số cent đồng bộ | Số cent đồng bộ, không tự đổi sang Promise |
| Trường hợp dưới/tại ngưỡng | Theo chính sách hiện tại | Bảo toàn kết quả |
| Phương thức class được export | `ShippingCalculatorBefore` có thể bị caller dùng trực tiếp | Kiểm tra consumer trước khi loại bỏ/deprecate |
| Snapshot thuộc miền | Trước không có object `ShippingQuote` | Thêm ranh giới nội bộ có tên, không ép caller cũ biết |
| Validation và lỗi | Phụ thuộc boundary hiện tại | Không âm thầm thêm hoặc đổi contract |

Trong đoạn `quoteShippingAfter`, cái tên được dùng để dễ so sánh hai bản. Ở codebase thật, một facade tương thích thường **giữ tên public cũ** và thay implementation bên trong; test hợp đồng nên gọi đúng entry point của consumer.

## 7. Hai kiểu thay đổi rất khác: truyền snapshot và chuyển quyền sở hữu trường

Ví dụ ở trên chuyển `destinationZone` từ calculator sang một **giá trị báo giá tạm thời**. Nhưng có một quyết định lớn hơn: **đơn hàng đã xác nhận nên lưu vùng giao hàng ở đâu?**

### 7.1. Trước: luôn đọc vùng đang có trong hồ sơ khách hàng

~~~ts
type CustomerProfile = {
  id: string;
  currentShippingZone: ShippingZone;
};

function quoteForCustomer(
  draft: OrderDraft,
  customer: CustomerProfile,
  speed: DeliverySpeed
): number {
  return quoteShippingAfter(
    draft,
    customer.currentShippingZone,
    speed
  );
}
~~~

Nếu `customer.currentShippingZone` đổi giữa hai lời gọi, kết quả có thể đổi. Với **báo giá hiện hành**, điều này có thể đúng nếu nghiệp vụ yêu cầu đọc lựa chọn mới nhất.

### 7.2. Khi xác nhận đơn: vùng giao cần là snapshot của đơn

~~~ts
type ConfirmedShipment = Readonly<{
  orderId: string;
  destinationZone: ShippingZone;
  shippingFeeCents: number;
  policyVersion: string;
}>;
~~~

Một đơn đã xác nhận có thể cần lưu **vùng giao hàng đã chốt, mức phí đã chốt và phiên bản chính sách**. Sau này khách sửa hồ sơ thì không được âm thầm thay dữ liệu giao hàng lịch sử.

Đưa `destinationZone` từ `CustomerProfile` sang **bản ghi giao hàng đã xác nhận** có thể là quyết định đúng về ownership, nhưng **không hoàn toàn bảo toàn hành vi** so với việc luôn đọc `currentShippingZone`. Đây là một thay đổi **ngữ nghĩa thời điểm/snapshot**, cần phê duyệt hợp đồng và test lịch sử.

**Phân biệt rõ:**

- **Refactoring giữ hành vi ở lời gọi hiện tại:** chuyển giá trị zone qua input `ShippingQuote` nhưng vẫn chọn zone từ nguồn hiện hành vào thời điểm gọi.
- **Thay đổi nghiệp vụ có chủ đích:** sau khi xác nhận, đọc zone đã lưu trên shipment thay vì zone đang thay đổi trong hồ sơ khách hàng.

Đừng gọi cả hai là "Move Field không đổi hành vi" chỉ vì công thức tính phí giống nhau.

### 7.3. Các câu hỏi cho Move Field thật sự

Trước khi chuyển một field giữa hai lớp:

1. **Dữ liệu tồn tại với vòng đời nào?** Theo khách hàng, đơn, shipment, giao dịch hay request?
2. **Ai tạo và sửa giá trị?** Có setter công khai nào đang được caller dùng?
3. **Ai chịu trách nhiệm validate?** Field có bất biến phụ thuộc trạng thái khác không?
4. **Bản sao hay tham chiếu?** Có cần snapshot để tránh aliasing không?
5. **Có cần duy trì một nguồn chân lý trong lúc migration?** Nếu field tồn tại ở cả hai nơi, chúng đồng bộ thế nào?
6. **Dữ liệu đã lưu và serializer thay đổi không?** ORM/JSON/DB schema và event consumer có phụ thuộc trường cũ?
7. **Có phiên bản hoặc thời điểm hiệu lực không?** Đặc biệt với giá, thuế, địa chỉ và chính sách.

Nếu hai trường ở hai lớp có cùng tên nhưng **khác ý nghĩa và vòng đời**, việc hợp nhất chỉ để xóa Duplicate Code có thể gây lỗi dữ liệu lịch sử.

## 8. Một ví dụ khác: chuyển tiền tệ về hóa đơn, không chuyển formatter vào domain

Xét một `ReceiptFormatter` dùng để biến số tiền thành chuỗi hiển thị. Nó nhận `Invoice` nhưng giữ `currency` trong constructor:

~~~ts
// receipt-before.ts
type Currency = "USD" | "VND";

type InvoiceBefore = Readonly<{
  id: string;
  totalMinorUnits: number;
}>;

class ReceiptFormatterBefore {
  constructor(private readonly currency: Currency) {}

  render(invoice: InvoiceBefore): string {
    return invoice.totalMinorUnits.toString() +
      " " + this.currency;
  }
}
~~~

Nếu mỗi hóa đơn đã phát hành có **đơn vị tiền được chốt riêng**, currency là **dữ liệu của hóa đơn**, không phải dữ liệu ổn định của một formatter dùng lại. Chuyển phương thức `render` vào `Invoice` có thể làm domain phụ thuộc quy tắc trình bày, locale, font, xuất PDF hoặc UI. Một lựa chọn khác:

~~~ts
// receipt-after.ts
type Currency = "USD" | "VND";

type Invoice = Readonly<{
  id: string;
  totalMinorUnits: number;
  currency: Currency;
}>;

class ReceiptFormatter {
  render(invoice: Invoice): string {
    return invoice.totalMinorUnits.toString() +
      " " + invoice.currency;
  }
}
~~~

Hành vi **trình bày** vẫn ở formatter; **đơn vị tiền của chứng từ** đi cùng invoice. Đây là ví dụ rõ về **Move Field thay vì Move Method**.

Các đoạn render dùng `toString` và nối ký hiệu đơn vị để minh họa nơi sở hữu; **không phải bộ định dạng tiền tệ hoàn chỉnh**. USD và VND có cách biểu diễn minor unit khác nhau, nên ứng dụng thực phải dùng mô hình `Money` phù hợp, quy tắc làm tròn và locale được kiểm chứng.

### 8.1. Tại sao "currency ở đâu" lại quan trọng?

Nếu renderer bị dùng lại để in một hóa đơn USD rồi một hóa đơn VND, constructor giữ currency của lần đầu có thể khiến lần sau hiển thị sai. Nếu hóa đơn cũ không lưu currency mà luôn lấy currency mặc định hôm nay, một thay đổi cấu hình có thể làm lịch sử không còn chính xác.

Nhưng nếu `currency` thực ra chỉ là **tuỳ chọn định dạng hiển thị của người dùng** (chẳng hạn chọn đơn vị quy đổi tạm thời trong một dashboard), nó có thể thuộc `PresentationPreferences` hoặc `CurrencyConversionContext`, **không phải field cố định của invoice**. Một cách giải đúng cho "currency của chứng từ" có thể sai cho "currency người xem muốn hiển thị".

Đây là lý do **ngữ nghĩa dữ liệu và lý do thay đổi** quan trọng hơn vị trí cú pháp của phép đọc.

## 9. Trường hợp Move Method đúng hơn Move Field

Không nên đi đến cực đoan "cứ chuyển data, đừng bao giờ chuyển method". Có những hành vi rõ ràng thuộc **bất biến của đối tượng sở hữu trạng thái**.

~~~ts
type OrderStatus = "draft" | "confirmed" | "cancelled";

class OrderData {
  constructor(
    public status: OrderStatus,
    public readonly lineCount: number
  ) {}
}

class ConfirmOrderServiceBefore {
  confirm(order: OrderData): void {
    if (order.status !== "draft" || order.lineCount === 0) {
      throw new Error("Cannot confirm order");
    }
    order.status = "confirmed";
  }
}
~~~

Nếu caller khác có thể trực tiếp `order.status = "confirmed"`, bất biến bị vượt qua. Một entity có phương thức `confirm()` và che field trạng thái có thể tốt hơn:

~~~ts
class Order {
  private status: OrderStatus = "draft";

  constructor(private readonly lineCount: number) {
    if (!Number.isSafeInteger(lineCount) || lineCount < 0) {
      throw new Error("Invalid line count");
    }
  }

  getStatus(): OrderStatus {
    return this.status;
  }

  confirm(): void {
    if (this.status !== "draft" || this.lineCount === 0) {
      throw new Error("Cannot confirm order");
    }
    this.status = "confirmed";
  }
}
~~~

Ở đây **Move Method/Encapsulate Field** phù hợp vì `confirm` trực tiếp bảo vệ trạng thái và bất biến của `Order`. Chuyển dữ liệu `status` vào `ConfirmOrderService` sẽ khiến trạng thái của đơn bị tách khỏi chủ sở hữu thật.

Tuy nhiên, `confirm()` chỉ bảo vệ một instance trong bộ nhớ. Khi hai request cập nhật cùng đơn ở database, còn cần **transaction, optimistic locking hoặc cơ chế đồng thời tương ứng** tại ranh giới lưu trữ.

### 9.1. Phân biệt domain method và application orchestration

Nếu quá trình xác nhận còn gọi cổng thanh toán, trừ tồn kho, ghi đơn và phát sự kiện, phần **điều phối I/O** vẫn nên ở application service hoặc workflow; không chuyển toàn bộ vào `Order.confirm()` chỉ vì có thể gọi từ một chỗ.

Một cách chia:

~~~text
ConfirmOrderUseCase
  ├─ load Order từ repository
  ├─ xác định dữ kiện ngoài cần thiết
  ├─ order.confirm()             # bất biến nội tại
  ├─ repository.save(order)      # persistence
  └─ publish event theo hợp đồng # integration
~~~

Trong hệ thống thật, cần thiết kế tính nguyên tử, outbox, idempotency và chính sách lỗi thích hợp. Sơ đồ chỉ phân trách nhiệm, không tự bảo đảm giao dịch xuyên nhiều hệ thống.

## 10. Khi nào nên chỉ chuyển dữ liệu qua boundary, không đổi chủ sở hữu?

Đôi khi một hàm tính toán được đặt đúng trong policy, nhưng nhận quá nhiều dữ liệu vì caller liên tục gọi getter trên entity khác:

~~~ts
// Phiên bản truyền primitive rời rạc.
function deliveryEstimate(
  zone: ShippingZone,
  speed: DeliverySpeed,
  weightGrams: number,
  subtotalCents: number
): number {
  // Phép tính minh họa...
  return 0;
}
~~~

Một `DeliveryEstimateInput` có tên trường và đơn vị có thể rõ hơn:

~~~ts
type DeliveryEstimateInput = Readonly<{
  zone: ShippingZone;
  speed: DeliverySpeed;
  weightGrams: number;
  subtotalCents: number;
}>;

function deliveryEstimate(
  input: DeliveryEstimateInput
): number {
  // Áp dụng chính sách được định nghĩa riêng.
  return 0;
}
~~~

Hai đoạn trên chỉ minh họa **định dạng API**, nên `return 0` không phải thuật toán phí vận chuyển. Điểm quan trọng là **dữ liệu cần cho quyết định được đặt tên và chuyển tường minh**, không phải toàn bộ hành vi bị di chuyển sang object giữ các trường.

### 10.1. Khi nào Introduce Parameter Object có giá trị?

- Một nhóm đầu vào luôn được dùng cùng nhau theo cùng một use case.
- Các trường có ý nghĩa và đơn vị cần thể hiện rõ: `weightGrams`, `subtotalCents`.
- Nhiều phương thức dùng cùng một **ngữ cảnh quyết định**, và việc truyền riêng lẻ dễ nhầm.
- Cần version hoặc snapshot dữ liệu đầu vào cho audit và test.
- Cần validate các trường theo một hợp đồng thống nhất.

**Rủi ro:** một `GenericContext` chứa 40 trường, cho mọi service đọc tùy ý, có thể trở thành một **global data object được truyền tay**. Parameter object nên **nhỏ, có ý nghĩa miền và có phạm vi**.

### 10.2. Preserve Whole Object không phải truyền cả aggregate vô điều kiện

Nếu một policy cần `ShippingAddress` với quốc gia, vùng và mã bưu chính, truyền cả value object đó có thể tốt hơn tách ba chuỗi. Nhưng truyền **toàn bộ `Customer`** với hồ sơ thanh toán và thông tin cá nhân có thể làm tăng coupling và bề mặt dữ liệu không cần thiết.

Một câu hỏi thực dụng: **caller của policy có thực sự cần biết danh tính khách hàng, hay chỉ cần các dữ kiện giao vận đã được chuẩn hóa?** Truyền đúng một value object có nghĩa thường giảm phụ thuộc hơn truyền cả entity.

## 11. Tác động tới tính kết dính, coupling và lý do thay đổi

Một thay đổi vị trí field hoặc method nên được đánh giá qua **độ kết dính (cohesion)** và **mức phụ thuộc (coupling)**, không chỉ số dòng code.

### 11.1. Nhóm dữ liệu và hành vi theo vòng đời

| Dữ liệu/hành vi | Vòng đời hợp lý thường gặp | Nơi sở hữu nên điều tra |
| --- | --- | --- |
| Email mặc định, địa chỉ liên lạc hiện tại | Hồ sơ khách hàng | `CustomerProfile` |
| Địa chỉ đã chọn cho giao dịch | Báo giá/đơn/shipments cụ thể | `ShippingQuote` hoặc `Shipment` |
| Số tiền hóa đơn đã phát hành | Lịch sử chứng từ bất biến | `Invoice`/snapshot lưu trữ |
| Bảng phí vận chuyển hiện hành | Phiên bản chính sách | `ShippingPolicy` |
| Format ngày/tiền theo locale người xem | Yêu cầu hiển thị | Presenter/formatter |
| Kiểm tra chuyển trạng thái của đơn | Vòng đời đơn | `Order`/domain module |
| Gọi SDK thanh toán | Tương tác nhà cung cấp | Adapter/payment port |
| Thứ tự load → quyết định → save | Use case/giao dịch | Application service |

Khi các thành phần có **lý do thay đổi khác nhau** bị dồn chung, thường xuất hiện:

- **Large Class**: entity chứa cả bảng phí, HTML rendering, email và SQL.
- **Feature Envy**: service ngoài truy cập sâu trạng thái của entity để làm thay bất biến.
- **Shotgun Surgery**: đổi chính sách buộc sửa nhiều lớp vì dữ liệu/logic bị phân tán.
- **Duplicate Code**: các caller tự tính cùng công thức.
- **Data Class**: entity chỉ còn getter/setter còn mọi quyết định nằm ngoài.

Chuyển dữ liệu đúng nơi có thể **giảm hai loại coupling**: policy không phải giữ một field theo request, và caller không phải biết nhiều chi tiết nội bộ để lắp được phép tính.

### 11.2. Chỉ giảm tham chiếu không đủ chứng minh thiết kế tốt

Ví dụ xóa `ShippingPolicy` rồi đặt phí vào `Order.shippingFeeCents()` có thể khiến method chỉ truy cập trường cùng lớp. Nhưng nếu mỗi lần bảng giá đổi phải triển khai lại domain entity và cập nhật hàng chục đối tượng, ta có thể đã **giảm Feature Envy cục bộ nhưng tăng coupling kiến trúc**.

Tương tự, chuyển mọi field từ `Order` sang `QuoteCalculator` để method chỉ đọc `this` là một chiến thắng giả: calculator có thể biến thành **data holder theo request** và phá vòng đời dữ liệu đơn hàng.

## 12. Quy trình chẩn đoán và lựa chọn refactoring

~~~mermaid
flowchart TD
    A["Phương thức đọc nhiều dữ liệu từ lớp khác"] --> B["Xác định trách nhiệm, invariant và lý do thay đổi"]
    B --> C{"Hành vi bảo vệ trạng thái nội tại của entity?"}
    C -- "Có" --> D["Cân nhắc Move Method + Encapsulate Field"]
    C -- "Không" --> E{"Phương thức là policy, presenter hoặc I/O boundary?"}
    E -- "Có" --> F["Giữ đúng owner của hành vi"]
    E -- "Chưa rõ" --> G["Phân tích dữ liệu, side effect, consumer và lịch sử"]
    G --> F
    F --> H{"Dữ liệu đang có owner/vòng đời sai?"}
    H -- "Có" --> I["Move Field hoặc snapshot đúng scope"]
    H -- "Không" --> J["Introduce Parameter Object/Preserve Whole Object khi có ích"]
    I --> K["Kiểm tra schema, alias, version và hợp đồng"]
    J --> K
    D --> K
    K --> L["Viết test behavior, invariant, caller và side effect"]
    L --> M{"Bảo toàn hợp đồng và giảm coupling?"}
    M -- "Có" --> N["Chấp nhận; ghi chủ sở hữu rõ ràng"]
    M -- "Không" --> O["Điều chỉnh hoặc tách bug fix/migration"]
~~~

### Bước 1 — Mô tả triệu chứng bằng ví dụ cụ thể

Ví dụ: "`ShippingCalculator` giữ `destinationZone` trong constructor dù đó là dữ liệu của từng báo giá; có caller muốn dùng lại calculator cho nhiều đơn, khiến vùng sai được áp dụng". Câu này có thể kiểm chứng, tốt hơn nhận xét "đọc quá nhiều trường của lớp khác".

### Bước 2 — Vẽ đường đi dữ liệu và hành vi

Xác định nơi **tạo, cập nhật, lưu và đọc** từng trường. Đánh dấu nơi nào **quyết định nghiệp vụ**, nơi nào **điều phối**, nơi nào chỉ **chuyển đổi dữ liệu**. Đọc cả caller và các ranh giới runtime, không chỉ thân method.

### Bước 3 — Hỏi field có thuộc vòng đời của nơi đang giữ không

Nếu một biến là trạng thái của **yêu cầu hiện tại** nhưng được giữ trong **singleton sống cả tiến trình**, đó là một dấu hiệu ownership sai. Nếu một trường là **snapshot chứng từ** nhưng lấy lại từ **profile hiện tại**, đó là dấu hiệu nhầm thời điểm. Nếu một field là bảng giá có version chung cho nhiều đơn, không nên copy cả bảng vào mọi entity mà không có yêu cầu rõ.

### Bước 4 — Xác định ranh giới thay đổi được phép

Một thay đổi có thể tác động tới **public API, DB schema, JSON DTO, event payload, reflection, identity** hoặc consumer cũ. Cần phân biệt:

- Refactoring nội bộ, giữ đầu ra và side effect;
- Chuyển quyền sở hữu dữ liệu nhưng giữ adapter tương thích;
- Thay đổi nghiệp vụ có chủ đích khi chụp snapshot hoặc đổi nguồn chân lý;
- Migration dữ liệu và phiên bản contract.

Không gộp các loại trên thành một nhãn "Move Field" nếu chúng có rủi ro khác nhau.

### Bước 5 — Chọn kỹ thuật nhỏ nhất tạo giá trị thật

| Vấn đề đã xác nhận | Kỹ thuật cân nhắc | Nguy cơ khi áp dụng |
| --- | --- | --- |
| Method ngoài tự sửa state entity | Move Method, Encapsulate Field | Kéo I/O hoặc policy độc lập vào entity |
| Trường theo đơn bị giữ ở service dùng chung | Move Field sang quote/order/snapshot | Nhầm dữ liệu live với dữ liệu đã chốt |
| Nhiều primitive của một quyết định | Introduce Parameter Object | Tạo bag/context quá rộng |
| Thao tác cần các trường có cùng bất biến | Preserve Whole Object / value object | Truyền entity quá rộng, lộ PII |
| Policy cần dữ liệu từ nhiều aggregate | Domain Service / Policy + input snapshot | Tạo service "God" và phân tán quy tắc |
| Format/persistence đọc nhiều trường | Giữ adapter/formatter đúng lớp | Gắn presentation/ORM vào domain |
| Nhiều caller tự xây quyết định | Extract policy chung, test semantics | Gộp hai chính sách có lý do thay đổi khác nhau |

### Bước 6 — Chuyển caller từng bước, giữ boundary khi cần

Nếu field cũ được public và consumer ngoài dùng, có thể giữ adapter/deprecated accessor trong giai đoạn di chuyển. Nhưng nếu cùng một dữ liệu bị giữ ở **hai nơi có quyền ghi**, phải xác định **nguồn chân lý** và cách đồng bộ; không để hai bản copy mutable "tạm thời" tồn tại vô hạn.

### Bước 7 — Kiểm tra lại sau refactor

Người bảo trì nên trả lời được:

- Vùng giao hàng được lấy từ đâu và chụp vào lúc nào?
- Bảng phí thay đổi ở nơi nào?
- Nếu địa chỉ khách đổi, báo giá chưa chốt và hóa đơn đã chốt có đổi không?
- Ai được phép thay trạng thái đơn?
- Khi policy/SDK thay đổi, có phải sửa domain entity không?

Nếu không trả lời rõ hơn trước, thay đổi vị trí data/method có thể chưa mang lại lợi ích thực.

## 13. Những rủi ro kỹ thuật khi chuyển dữ liệu

### 13.1. Aliasing và dữ liệu khả biến

Nếu `ShippingQuote` giữ trực tiếp `draft.lines` mà không sao chép, caller có thể thay số lượng sau khi báo giá được tạo, làm kết quả tính lại đổi ngoài ý muốn. Một `readonly OrderLine[]` trong TypeScript chỉ hạn chế thao tác qua tham chiếu được gõ kiểu, **không ngăn một alias mutable khác sửa dữ liệu**.

Với dòng hàng chỉ gồm primitive, sao chép từng dòng đủ cho ví dụ. Với danh sách lồng các options hoặc object đặc biệt như `Date`/`Map`, cần thiết kế value object hoặc defensive copy phù hợp. Không dùng `JSON.parse(JSON.stringify(...))` như deep clone tổng quát cho dữ liệu miền nghiệp vụ.

### 13.2. Tính đồng thời và giao dịch

Chụp snapshot trong một request giữ phép tính ổn định về mặt dữ liệu **trong bộ nhớ**, nhưng không tự giải quyết xung đột với dữ liệu trong database. Một request có thể đọc địa chỉ phiên bản v1, request khác cập nhật địa chỉ phiên bản v2, và request đầu vẫn cố lưu dựa trên dữ liệu cũ. Cần version check, optimistic locking, transaction hoặc cơ chế nhất quán được xác nhận.

### 13.3. Mapping và serialization

Move Field từ `Customer` sang `Order` có thể đòi hỏi migration cột, cập nhật schema JSON, event và ORM mapping. Một báo giá cũ thiếu zone có thể cần chiến lược rõ: lấy từ snapshot lịch sử, áp dụng default được phê duyệt hoặc từ chối vì không đủ dữ liệu. **Không tự điền địa chỉ hiện tại vào dữ liệu lịch sử** nếu nó có thể làm sai nghĩa giao dịch.

### 13.4. Bảo mật và quyền riêng tư

Đừng truyền toàn bộ hồ sơ khách hàng vào policy chỉ để lấy `destinationZone`. Chuyển dữ liệu nhiều hơn cần thiết có thể làm tăng nơi truy cập PII và chi phí tuân thủ. Ranh giới tốt cho policy có thể là `ShippingZone` đã được chuẩn hóa và được xác định bằng nguồn đáng tin.

### 13.5. Hiệu năng và số bản sao

Tạo snapshot mới cho mọi lần xem phí có thể có chi phí O(n) theo số dòng. Với giỏ nhỏ, chi phí này thường hợp lý; với dữ liệu khổng lồ hoặc hot path, cần đo CPU, bộ nhớ và số cấp phát. Có thể dùng **immutable shared value**, copy-on-write hoặc cache đúng phiên bản thay vì deep-copy toàn bộ ở mọi lời gọi.

Tuy nhiên, bỏ snapshot để dùng tham chiếu mutable chung có thể tạo lỗi khó phát hiện. Quyết định nên dựa trên **quyền sở hữu + benchmark**, không trên giả định "copy luôn chậm" hay "immutable luôn miễn phí".

## 14. Bằng chứng và chỉ số để đánh giá thiết kế

| Bằng chứng | Nó giúp trả lời gì? | Hạn chế |
| --- | --- | --- |
| **Method–field affinity** | Method dùng dữ liệu của class nào nhiều hơn? | Không suy ra ownership và chính sách độc lập |
| **Số nơi ghi trực tiếp một field** | Có đường đi vòng qua bất biến không? | Mapper và migration có thể có quyền ghi hợp lệ |
| **Co-change/commit history** | Một thay đổi policy có thường sửa nhiều class không? | Tương quan không tự chứng minh trách nhiệm sai |
| **Số field truyền tiếp giữa các tầng** | Có dữ liệu đang bị chuyền qua nhiều wrapper không? | Ranh giới bảo mật/I/O vẫn có thể cần adapter |
| **Số lần cấu hình lại shared service** | Có state theo request bị giữ ở instance sống lâu không? | Cần phân tích scope DI thực tế |
| **Test tính nhất quán A → B → A** | Dữ liệu request B có làm đổi hành vi A không? | Chưa bao phủ mọi interleaving và storage |
| **Số lỗi liên quan dữ liệu lịch sử** | Snapshot có bị trộn với dữ liệu live không? | Cần xác định nguyên nhân, không chỉ đếm lỗi |
| **Kích thước/độ phức tạp class** | Move Method có gây Large Class/God Object không? | Dòng code đơn lẻ không đánh giá chất lượng |
| **Chi phí test/fixture** | Một phép tính thuần có phải dựng ORM, HTTP hoặc DI container không? | Integration test vẫn cần cho boundary thật |
| **Latency/memory khi tạo snapshot** | Có ảnh hưởng hot path thật không? | Không đo được khả năng hiểu thiết kế |

Một chỉ số đáng quan tâm là **số nơi phải thay đổi vì một lý do nghiệp vụ**. Nếu đổi phí vận chuyển chỉ cần sửa `ShippingPolicy` và test chính sách, thay vì sửa `Order`, `Customer`, formatter và controller, ta có bằng chứng thực dụng về ranh giới tốt hơn.

## 15. Các ngộ nhận cần tránh

**"Method đọc nhiều field của class khác thì chắc chắn Move Method."** Không. Có thể method là formatter, mapper hoặc policy đang đứng đúng chỗ.

**"Cứ chuyển field sang class đang đọc nó nhiều nhất."** Không. Class đọc có thể là service dùng chung; field theo request đưa vào đó sẽ tạo shared mutable data hoặc sai vòng đời.

**"Chuyển dữ liệu không đổi logic nên luôn bảo toàn hành vi."** Không nếu ta đổi nguồn sống sang snapshot, đổi thời điểm đọc, validation, cách serialize hoặc aliasing. Các thay đổi này cần test và đôi khi là bug fix/feature change có chủ đích.

**"Đưa cả entity vào policy luôn tiện hơn truyền vài field."** Có thể tạo coupling rộng và lộ dữ liệu không cần thiết; hãy chọn value object hoặc input snapshot đúng nhu cầu.

**"DTO có nhiều field thì phải có thật nhiều phương thức."** Không. DTO ở boundary có thể cố ý thụ động. Data Class smell xuất hiện khi bất biến miền **không có chủ sở hữu đáng tin**.

**"Move Field nghĩa là giữ hai bản copy và đồng bộ sau."** Hai nguồn ghi dễ lệch; nếu cần giai đoạn chuyển đổi, phải có nguồn chân lý rõ và cơ chế migration/compatibility.

**"Immutable snapshot tự giải quyết concurrency."** Không. Nó chỉ cố định giá trị trong một phép tính; xung đột giữa giao dịch vẫn cần giải quyết ở storage.

**"Method nằm cùng class với field là thiết kế tốt nhất."** Không nếu việc đó làm entity phụ thuộc API bên ngoài hoặc policy không cùng lý do thay đổi.

**"Refactoring tốt là giảm số class."** Không. Có khi thêm một `ShippingQuote` value object giúp diễn đạt ownership rõ hơn; có khi bỏ một wrapper trống mới là đúng.

## 16. Tình huống thực hành

### Tình huống A — Quy tắc xác nhận đơn đang nằm ở controller

Controller đọc `order.status`, `order.lineCount` và tự gán `order.status = "confirmed"`. Một batch job khác có phép gán tương tự và từng quên kiểm tra đơn rỗng.

**Câu hỏi:** chuyển dữ liệu hay chuyển phương thức?

**Gợi ý:** đây là **bất biến của đơn hàng**; ưu tiên tạo hành vi `Order.confirm()` hoặc module domain có một điểm bảo vệ, đồng thời encapsulate field. Không chuyển `status` về controller để "gần method". Giữ orchestration DB/transaction ở use case.

### Tình huống B — Formatter giữ tiền tệ trong constructor

`ReceiptFormatter` được dùng lại để hiển thị hóa đơn USD và VND, nhưng currency nằm trên instance formatter; kết quả phụ thuộc hóa đơn nào được render trước.

**Gợi ý:** nếu currency là dữ liệu đã chốt của chứng từ, chuyển nó vào `Invoice` hoặc invoice snapshot và để formatter đọc `invoice.currency`. Không chuyển format HTML/locale vào domain chỉ vì formatter đọc nhiều field.

### Tình huống C — ShippingPolicy dùng hồ sơ khách hàng đầy đủ

`ShippingPolicy` nhận `Customer`, đọc `customer.profile.contact.address.region` và `customer.addressOverride` chỉ để tính vùng. Nó cũng nhìn thấy email, số điện thoại và token khác không liên quan.

**Gợi ý:** boundary hoặc một adapter có trách nhiệm xác định `ShippingZone` đã được xác thực; đưa `ShippingZone` hoặc `ShippingQuoteInput` vào policy. Không cần Move Method sang `Customer`; điều đó có thể gắn bảng phí với hồ sơ.

### Tình huống D — Địa chỉ hiện tại khác địa chỉ đã chốt

Hệ thống hiển thị đơn năm ngoái bằng địa chỉ giao mặc định hiện tại của khách hàng. Khách đổi địa chỉ, hóa đơn và nhãn giao hàng lịch sử đổi theo.

**Gợi ý:** cần phân biệt **live profile** với **order/shipment snapshot**. Chuyển dữ liệu sang nơi có vòng đời giao dịch là lựa chọn hợp lý, nhưng thay nguồn dữ liệu lịch sử có thể là **sửa bug và migration**, không chỉ refactoring giữ hành vi. Test dữ liệu cũ và thời điểm xác nhận.

### Tình huống E — Thuế thay đổi theo phiên bản policy

`Invoice` đang chứa `TaxCalculator` và gọi trực tiếp API thuế mỗi khi hiển thị. Developer muốn đưa mọi bảng thuế vào `Invoice` vì nó dùng nhiều trường hóa đơn.

**Gợi ý:** hóa đơn nên giữ **số thuế đã chốt và policy version** theo hợp đồng; chính sách tính thuế có thể nằm ở policy/domain service riêng. Đừng đưa I/O vào entity chỉ để giảm Feature Envy.

### Tình huống F — Một generic context có 45 field

Team thay nhiều tham số bằng `EverythingContext` rồi truyền nó qua mọi service. Kết quả: service vận chuyển có thể tự đọc dữ liệu thẻ và payment service có thể sửa zone.

**Gợi ý:** đó là một **data bag quá rộng**, dễ tạo coupling và rủi ro privacy. Tách `ShippingQuoteInput`, `PaymentInput` theo use case và chủ sở hữu dữ liệu. Parameter Object có giá trị khi **mang một khái niệm rõ**, không phải gom toàn bộ application state.

### Tình huống G — Một service giữ tenantId mutable

`ShippingPolicyService` được inject dạng singleton; trước mỗi request, controller gọi `service.setTenant(tenantId)`. Hai request xen kẽ làm policy đọc tenant sai.

**Gợi ý:** tenant context theo request không thuộc singleton. Truyền context được xác thực hoặc policy snapshot theo scope; kiểm thử A → B → A và async interleaving. Move Method vào tenant cũng không tự giải quyết vòng đời/DI.

### Tình huống H — Move Field gây lệch API

`Customer.currentZone` được chuyển sang `Order.destinationZone`, nhưng consumer cũ vẫn gọi `customer.currentZone` để làm báo giá mới, và ORM chưa được cập nhật.

**Gợi ý:** có thể **cả hai field đều có ý nghĩa khác nhau**: mặc định hiện tại của khách và vùng đã chọn cho đơn. Không nhất thiết xóa một trong hai. Cần adapter, migration, cập nhật schema/contract và xác định rõ lúc copy zone từ profile sang order.

### Tình huống I — Code smell Feature Envy chỉ là mapper

`InvoiceDtoMapper.toJson(invoice)` đọc 12 trường của `Invoice`, nhưng không ra quyết định nghiệp vụ; nó biến dữ liệu thành JSON API v2.

**Gợi ý:** mapper đọc nhiều field là hợp lý ở boundary, không phải lý do Move Method sang `Invoice`. Nếu có nhiều mapper lặp cùng một quy tắc tiền tệ, có thể chia sẻ phép chuyển đổi thuần hoặc value object, nhưng vẫn giữ serialization ở tầng adapter.

## 17. Checklist đánh giá Move Data hay Move Method

- [ ] Đã xác định **vì sao phương thức bị xem là đặt sai chỗ**, không chỉ đếm getter.
- [ ] Đã ghi rõ **bất biến, nguồn dữ liệu, chủ sở hữu hành vi và lý do thay đổi**.
- [ ] Đã phân biệt **Move Field thật sự** với **truyền snapshot/DTO** qua một ranh giới.
- [ ] Đã kiểm tra dữ liệu có **vòng đời theo entity, request, tenant, policy hay chứng từ lịch sử**.
- [ ] Đã xem có nên giữ method ở **domain service, adapter, formatter hoặc application layer** không.
- [ ] Đã kiểm tra chuyển method có kéo **I/O, SDK, UI, persistence** vào domain không.
- [ ] Đã tránh chuyển cả entity chứa dữ liệu nhạy cảm khi policy chỉ cần vài value object.
- [ ] Đã test các ca biên và kết quả độc lập của policy trước/sau.
- [ ] Đã thử **local → remote → local** hoặc trường hợp nhiều scope để phát hiện context bị giữ sai.
- [ ] Đã kiểm tra snapshot không bị sửa qua alias, đồng thời không tự ngộ nhận rằng snapshot giải quyết transaction.
- [ ] Đã đánh giá caller, public API, serialization, ORM, event schema và dữ liệu lịch sử.
- [ ] Đã phân biệt **refactoring bảo toàn hành vi** với thay đổi nghiệp vụ do đổi thời điểm đọc dữ liệu.
- [ ] Đã đo hoặc quan sát ảnh hưởng hiệu năng khi copy dữ liệu lớn.
- [ ] Đã so sánh mức coupling, cohesion, số nơi sửa và khả năng test sau thay đổi.

### Ghi nhớ

**Khi một phương thức dùng nhiều dữ liệu của nơi khác, đừng mặc định di chuyển phương thức.** Hãy hỏi dữ liệu có thực sự thuộc đối tượng đang giữ nó không, dữ liệu và hành vi có cùng vòng đời/lý do thay đổi không, và quyết định đó có thuộc chính sách độc lập hoặc ranh giới I/O không. Đôi khi **Move Method** giúp bảo vệ bất biến; đôi khi **Move Field**, một **value object/snapshot** hay đầu vào có tên giúp đặt đúng trách nhiệm mà không kéo sai phụ thuộc. Quyết định tốt nhất phải được kiểm chứng bằng **hợp đồng, test, lịch sử thay đổi và chi phí bảo trì thực tế** — không chỉ bằng số lượng phương thức và trường của từng class.
