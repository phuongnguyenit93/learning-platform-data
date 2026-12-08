# Loại bỏ hằng số, điều kiện và quy tắc bị sao chép

Một cửa hàng trực tuyến có chương trình **miễn phí giao hàng nội địa tiêu chuẩn khi đơn đạt 300.000 đồng**. Điều kiện này xuất hiện trong phần xem trước giỏ hàng, checkout, banner khuyến mại và email xác nhận. Mỗi nơi có một đoạn `if` riêng. Khi doanh nghiệp đổi ngưỡng lên 350.000 đồng, nhóm phải tìm và sửa nhiều file; một nơi bị bỏ sót khiến banner báo miễn phí nhưng checkout vẫn tính phí.

Đây là biểu hiện điển hình của **Shotgun Surgery** (*thay đổi phân tán*): một thay đổi nghiệp vụ nhỏ buộc phải sửa nhiều vị trí trong hệ thống. Hằng số, điều kiện và quy tắc bị sao chép thường là nguyên nhân khiến thay đổi lan rộng. Vấn đề không chỉ là có dòng code giống nhau; vấn đề là **một quyết định có cùng ý nghĩa đang có nhiều nơi cùng sở hữu**.

Bài học thuộc chương **Thay đổi phân tán** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện các code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số trước khi chọn refactoring phù hợp.

Trọng tâm của bài:

> **Hãy tìm chủ sở hữu có thẩm quyền của mỗi quy tắc, tập trung quyết định tại nơi phù hợp và để các bên sử dụng nhận kết quả qua một hợp đồng rõ. Không phải mọi con số giống nhau đều là cùng một quy tắc, và không phải mọi nơi cần hiển thị đều nên tự tính lại quy tắc.**

Ta sẽ dùng ví dụ miễn phí giao hàng để phân biệt **Duplicate Code** với **Shotgun Surgery**, xác định hằng số và điều kiện nào thực sự cần gom, refactor bằng TypeScript, kiểm chứng bằng test và xử lý snapshot lịch sử để thay đổi chính sách hiện tại không làm sai dữ liệu giao dịch cũ.

## 1. Shotgun Surgery khác Duplicate Code như thế nào?

Hai code smell thường xuất hiện cùng nhau nhưng mô tả hai góc nhìn khác nhau:

- **Duplicate Code** nói về việc cùng một logic hoặc cấu trúc bị lặp ở nhiều nơi.
- **Shotgun Surgery** nói về **chi phí của một thay đổi**: sửa một quy tắc khiến nhiều file, module hoặc tầng phải sửa theo.

Ví dụ, ba hàm có cùng biểu thức:

~~~ts
subtotalVnd >= 300_000
~~~

đó là dấu hiệu sao chép. Khi ngưỡng đổi thành 350.000 đồng, ba file phải chỉnh sửa; nếu một file bị bỏ sót, hành vi lệch nhau. Đó là **Shotgun Surgery được bộc lộ qua một thay đổi cụ thể**.

### 1.1. Phân biệt theo bằng chứng

| Dấu hiệu | Duplicate Code | Shotgun Surgery |
| --- | --- | --- |
| Điều quan sát | Nhiều đoạn code giống hoặc tương tự | Một yêu cầu thay đổi chạm nhiều vị trí |
| Câu hỏi chính | Có cùng một logic bị lặp không? | Một lý do thay đổi buộc sửa bao nhiêu nơi? |
| Bằng chứng | AST/text similarity, cùng điều kiện, cùng công thức | PR history, co-change, danh sách file sửa cho một rule |
| Rủi ro | Logic phân kỳ theo thời gian | Bỏ sót, sửa không đồng bộ, test phân tán |
| Hướng xử lý | Extract Function, shared policy, value object khi semantics giống | Đưa ownership về đúng module, gom quyết định, thu hẹp boundary |

Không phải mọi đoạn code giống nhau đều phải hợp nhất. Hai module có thể cùng dùng `isEmpty()` nhưng khác lý do thay đổi hoặc khác ngữ nghĩa. Ngược lại, hai đoạn code trông khác nhau vẫn có thể cùng hiện thực một quy tắc và gây Shotgun Surgery.

### 1.2. Hằng số, điều kiện và quy tắc là ba thứ khác nhau

| Loại | Ví dụ | Cần làm rõ |
| --- | --- | --- |
| **Hằng số** | `FREE_SHIPPING_THRESHOLD_VND = 300_000` | Đơn vị, phạm vi áp dụng, nguồn quyết định và thời điểm hiệu lực |
| **Điều kiện** | `zone === "local" && speed === "standard"` | Có cùng ý nghĩa trong mọi caller hay chỉ giống cú pháp? |
| **Quy tắc** | Miễn phí nếu nội địa, tiêu chuẩn và subtotal đạt ngưỡng | Ai sở hữu quyết định, trường hợp biên, ngoại lệ và phiên bản? |

Chuyển một con số vào `constants.ts` có thể giảm lặp **hằng số**, nhưng nếu mỗi caller vẫn tự viết điều kiện và tự quyết định miễn phí, quy tắc vẫn bị phân tán. Mục tiêu là **tập trung quyết định**, không chỉ tập trung chữ số.

## 2. Xác định phạm vi quy tắc trước khi gom

Trong ví dụ, quy tắc được xác nhận cho một loại tiền và một chính sách:

- Tiền dùng đơn vị **đồng Việt Nam (VND)**, lưu bằng số nguyên.
- Giao nội địa tiêu chuẩn (`local`, `standard`) được miễn phí nếu subtotal **lớn hơn hoặc bằng 300.000 VND**.
- Nếu không miễn phí: local standard là 15.000 VND; local express là 35.000 VND; remote standard là 45.000 VND; remote express là 80.000 VND.
- Ngưỡng chỉ áp dụng cho **subtotal hàng hóa**, không cộng phí giao hàng vào chính subtotal để xét điều kiện.
- Subtotal hợp lệ là số nguyên không âm trong giới hạn an toàn của JavaScript.
- Không xét thuế, giảm giá khác, khối lượng, mã vùng, ngày lễ, tenant, cấp hội viên hay phí hải quan.

Đây là **chính sách minh họa**. Dự án thật phải xác nhận quy tắc với chủ sở hữu nghiệp vụ và dữ liệu sản xuất được phép sử dụng.

### 2.1. Hỏi "cùng một con số" hay "cùng một khái niệm"?

Giả sử hai nơi cùng có số `300_000`:

- Một nơi dùng làm **ngưỡng miễn phí giao hàng**;
- Một nơi dùng làm **giá trị tối thiểu để áp dụng voucher**.

Hai số có thể bằng nhau hôm nay nhưng có **owner, lý do thay đổi và thời điểm hiệu lực khác nhau**. Gom thành `MINIMUM_ORDER_AMOUNT` có thể tạo coupling giả: thay chính sách voucher sẽ vô tình đổi điều kiện giao hàng.

Ngược lại, cùng quy tắc miễn phí giao hàng có thể được biểu diễn một nơi bằng `300_000`, nơi khác bằng `300` (nghìn đồng), hoặc `300000` trong JSON. Khác cú pháp nhưng cùng semantics; cần một nguồn có thẩm quyền và chuyển đổi đúng đơn vị.

### 2.2. Bảng kiểm tra tính tương đương

| Câu hỏi | Nếu giống nhau | Nếu khác nhau |
| --- | --- | --- |
| Ai sở hữu quyết định? | Có cơ sở dùng chung policy | Giữ các policy riêng |
| Điều kiện áp dụng? | Cùng zone, speed, subtotal | Tách theo scope hoặc capability |
| Đơn vị và phép làm tròn? | Chuẩn hóa value type/đơn vị | Chuyển đổi tại boundary, không gộp tùy tiện |
| Thời điểm hiệu lực? | Có thể dùng cùng version | Lưu version/snapshot riêng |
| Kết quả có cùng ý nghĩa? | Dùng chung kiểu kết quả | Dùng union hoặc contract khác |
| Ai được quyền thay đổi? | Một owner có thể quản lý | Không tạo một module chung giả tạo |

Chỉ hợp nhất khi **ngữ nghĩa và quyền sở hữu tương thích**, không phải vì tên biến giống nhau.

## 3. Trước refactoring: cùng một quy tắc bị sao chép ở nhiều nơi

Giả sử codebase có bốn nơi cùng quyết định miễn phí giao hàng:

1. **Cart preview** tính phí để hiển thị trước checkout.
2. **Checkout** tính khoản phí cần chốt.
3. **Banner** quyết định có hiển thị thông điệp "đơn này được miễn phí" hay không.
4. **Email xác nhận** tự tính lại khoản phí để hiển thị cho khách.

Các snippet dưới đây minh họa một codebase đã sao chép quy tắc. Chúng không phải bốn implementation được khuyến nghị.

### 3.1. Cart preview

~~~ts
// cart-preview-before.ts
type DeliveryZone = "local" | "remote";
type DeliverySpeed = "standard" | "express";

export function cartShippingFee(
  subtotalVnd: number,
  zone: DeliveryZone,
  speed: DeliverySpeed
): number {
  const FREE_SHIPPING_THRESHOLD = 300_000;

  if (
    zone === "local" &&
    speed === "standard" &&
    subtotalVnd >= FREE_SHIPPING_THRESHOLD
  ) {
    return 0;
  }
  if (zone === "local" && speed === "standard") return 15_000;
  if (zone === "local" && speed === "express") return 35_000;
  if (zone === "remote" && speed === "standard") return 45_000;
  return 80_000;
}
~~~

### 3.2. Checkout

~~~ts
// checkout-before.ts
export function checkoutShippingFee(
  subtotalVnd: number,
  zone: "local" | "remote",
  speed: "standard" | "express"
): number {
  if (
    zone === "local" &&
    speed === "standard" &&
    subtotalVnd >= 300_000
  ) {
    return 0;
  }
  if (zone === "local" && speed === "standard") return 15_000;
  if (zone === "local" && speed === "express") return 35_000;
  if (zone === "remote" && speed === "standard") return 45_000;
  return 80_000;
}
~~~

### 3.3. Banner

~~~ts
// cart-banner-before.ts
export function shouldShowFreeShippingBanner(
  subtotalVnd: number,
  zone: "local" | "remote",
  speed: "standard" | "express"
): boolean {
  return (
    zone === "local" &&
    speed === "standard" &&
    subtotalVnd >= 300_000
  );
}
~~~

### 3.4. Email xác nhận

~~~ts
// confirmation-email-before.ts
export function emailShippingFee(
  subtotalVnd: number,
  zone: "local" | "remote",
  speed: "standard" | "express"
): number {
  const threshold = 300_000;
  const free = zone === "local" &&
    speed === "standard" &&
    subtotalVnd >= threshold;
  return free ? 0 : (
    zone === "local"
      ? (speed === "standard" ? 15_000 : 35_000)
      : (speed === "standard" ? 45_000 : 80_000)
  );
}
~~~

Bốn đoạn code đang diễn tả **một quy tắc** nhưng có bốn điểm quyết định. Khi đổi ngưỡng, phí hoặc điều kiện, nhóm phải nhớ cập nhật mọi nơi. Chỉ cần một nơi sai là cùng một đơn có thể được báo giá khác nhau giữa cart, checkout và email.

### 3.5. Sơ đồ tác động trước thay đổi

~~~mermaid
flowchart TD
    R["Yêu cầu đổi ngưỡng miễn phí giao hàng"] --> C["cart-preview-before.ts"]
    R --> K["checkout-before.ts"]
    R --> B["cart-banner-before.ts"]
    R --> E["confirmation-email-before.ts"]
    C --> D["Quy tắc 300.000 VND"]
    K --> D
    B --> D
    E --> D
~~~

Sơ đồ biểu diễn **bốn bản sao của cùng một quyết định**. Khi thay đổi, mỗi node đều là nơi có thể bị bỏ sót.

## 4. Chẩn đoán: không phải mọi consumer đều nên tính lại quy tắc

Trước khi refactor, hãy phân biệt **nơi quyết định chính sách** với **nơi cần dùng kết quả**.

| Consumer | Nhu cầu thật | Trách nhiệm phù hợp |
| --- | --- | --- |
| Cart preview | Cho biết phí dự kiến theo lựa chọn hiện tại | Gọi use case báo giá có thẩm quyền |
| Checkout | Chốt phí cho giao dịch | Tính/kiểm tra lại trên server ở thời điểm xác nhận |
| Banner | Hiển thị có đạt điều kiện hay không | Dùng kết quả eligibility từ báo giá |
| Email xác nhận | Hiển thị phí đã chốt trong đơn | Đọc snapshot của đơn đã xác nhận |

Điểm đặc biệt quan trọng: **email xác nhận không nên chạy lại chính sách hiện hành**. Nếu khách đặt đơn hôm nay theo ngưỡng 300.000 đồng, ngày mai ngưỡng đổi thành 350.000 đồng, email của đơn cũ phải phản ánh khoản phí đã chốt, không tính lại theo ngưỡng mới.

### 4.1. Vẽ đường đi dữ liệu

~~~text
Cart / Checkout
   → Request báo giá
      → Shipping policy (nguồn quyết định)
         → ShippingQuote

Checkout
   → xác nhận giao dịch
      → lưu phí + kết quả + policy version vào Order

Banner
   → đọc eligibility từ ShippingQuote

Confirmation email
   → đọc phí đã lưu trong Order snapshot
~~~

### 4.2. Đừng chuyển quy tắc vào frontend làm nguồn chân lý

Một shared package TypeScript có thể giúp tránh lặp code giữa frontend và backend, nhưng **không biến frontend thành nguồn có thẩm quyền**. Người dùng có thể sửa JavaScript hoặc gửi request trực tiếp. Backend vẫn phải xác thực subtotal, zone, speed và tính phí khi chốt giao dịch.

Frontend có thể dùng cùng hợp đồng để hiển thị kết quả do server trả về; hoặc gọi API báo giá. Nếu có một thư viện thuần được chia sẻ cho preview, nó vẫn chỉ là **trải nghiệm dự kiến**; checkout cần xác nhận lại theo trạng thái và chính sách có hiệu lực tại thời điểm chốt.

### 4.3. Hằng số nên nằm ở đâu?

| Loại dữ liệu | Nơi có thể sở hữu | Ví dụ |
| --- | --- | --- |
| Ngưỡng thuộc quy tắc miền ổn định | Domain policy/value object | Ngưỡng miễn phí giao hàng |
| Giá trị do nghiệp vụ thay đổi theo ngày/tenant | Cấu hình có schema, version và owner | Biểu phí theo vùng có hiệu lực từ ngày |
| Biến cấu hình hạ tầng | Config của ứng dụng/adapter | Timeout gọi nhà vận chuyển |
| Giá trị chỉ phục vụ trình bày | UI/presentation | Nhãn "Miễn phí giao hàng" đã dịch |
| Dữ liệu đã chốt của giao dịch | Snapshot trên Order/Shipment | Phí và policy version đã áp dụng |

Không đưa tất cả vào một `constants.ts` toàn hệ thống. **Một nguồn chân lý** nghĩa là có đúng chủ sở hữu của một khái niệm, không có nghĩa mọi con số trong dự án phải ở cùng một file.

## 5. Sau refactoring: tập trung quyết định trong ShippingPolicy

Ta tạo một module miền có trách nhiệm tính **một báo giá vận chuyển** từ input đã xác thực. Module này sở hữu ngưỡng và biểu phí trong phạm vi ví dụ; caller nhận kết quả có tên thay vì tự viết điều kiện.

### 5.1. Hợp đồng đầu vào và đầu ra

~~~ts
// shipping-policy.ts
export type DeliveryZone = "local" | "remote";
export type DeliverySpeed = "standard" | "express";

export type ShippingRequest = Readonly<{
  subtotalVnd: number;
  zone: DeliveryZone;
  speed: DeliverySpeed;
}>;

export type ShippingQuote = Readonly<{
  feeVnd: number;
  freeShippingApplied: boolean;
  reason:
    | "local-standard-threshold"
    | "regular-rate";
  policyVersion: "shipping-v1";
}>;

const FREE_SHIPPING_THRESHOLD_VND = 300_000;
const MAX_SUBTOTAL_VND = 1_000_000_000;

const SHIPPING_FEES = {
  local: {
    standard: 15_000,
    express: 35_000,
  },
  remote: {
    standard: 45_000,
    express: 80_000,
  },
} as const;

function assertValidRequest(request: ShippingRequest): void {
  if (
    !Number.isSafeInteger(request.subtotalVnd) ||
    request.subtotalVnd < 0 ||
    request.subtotalVnd > MAX_SUBTOTAL_VND
  ) {
    throw new Error("Invalid subtotalVnd");
  }
  if (
    request.zone !== "local" &&
    request.zone !== "remote"
  ) {
    throw new Error("Invalid delivery zone");
  }
  if (
    request.speed !== "standard" &&
    request.speed !== "express"
  ) {
    throw new Error("Invalid delivery speed");
  }
}

export function quoteShipping(
  request: ShippingRequest
): ShippingQuote {
  assertValidRequest(request);

  const isEligibleForFreeShipping =
    request.zone === "local" &&
    request.speed === "standard" &&
    request.subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND;

  if (isEligibleForFreeShipping) {
    return {
      feeVnd: 0,
      freeShippingApplied: true,
      reason: "local-standard-threshold",
      policyVersion: "shipping-v1",
    };
  }

  return {
    feeVnd: SHIPPING_FEES[request.zone][request.speed],
    freeShippingApplied: false,
    reason: "regular-rate",
    policyVersion: "shipping-v1",
  };
}
~~~

Những quyết định quan trọng được đặt cùng nhau:

- **Một ngưỡng** có tên và đơn vị `VND`.
- **Một điều kiện eligibility** duy nhất.
- **Một biểu phí** có cấu trúc theo vùng và hình thức giao.
- **Một kết quả** nêu rõ miễn phí có được áp dụng hay không, lý do và version.
- **Validation** ở boundary miền, để caller không âm thầm truyền chuỗi, số âm hoặc giá trị ngoài phạm vi.

Trong TypeScript, kiểu `ShippingRequest` giúp kiểm tra ở compile time; validation runtime vẫn cần khi dữ liệu đến từ HTTP/JSON, database hoặc hệ thống ngoài. `as const` giữ kiểu literal cho biểu phí; nó không phải cơ chế bảo mật hay kiểm tra cấu hình từ xa.

### 5.2. Checkout dùng policy làm nguồn quyết định

~~~ts
// checkout-after.ts
import {
  quoteShipping,
  type ShippingRequest,
  type ShippingQuote,
} from "./shipping-policy";

export type ConfirmedOrder = Readonly<{
  orderId: string;
  subtotalVnd: number;
  shippingQuote: ShippingQuote;
  payableShippingVnd: number;
}>;

export function prepareOrder(
  orderId: string,
  request: ShippingRequest
): ConfirmedOrder {
  const quote = quoteShipping(request);
  return {
    orderId,
    subtotalVnd: request.subtotalVnd,
    shippingQuote: quote,
    payableShippingVnd: quote.feeVnd,
  };
}
~~~

`prepareOrder` minh họa bước tạo dữ liệu đơn hàng từ báo giá. Hệ thống thật còn cần **xác thực người dùng, lấy dữ liệu subtotal từ nguồn có thẩm quyền, kiểm tra địa chỉ và trạng thái giỏ hàng, transaction và lưu bền vững**. Không tin `subtotalVnd` do client tự gửi như một giá trị đã được xác nhận.

### 5.3. Cart preview gọi cùng use case báo giá

~~~ts
// cart-preview-after.ts
import {
  quoteShipping,
  type ShippingRequest,
} from "./shipping-policy";

export function previewShipping(request: ShippingRequest) {
  return quoteShipping(request);
}
~~~

Đây là lời gọi nội bộ minh họa. Nếu cart chạy ở browser trong khi policy có thẩm quyền ở backend, browser nên **gọi API báo giá** và nhận `ShippingQuoteDto`, thay vì import module miền server. Hai bên có thể chia sẻ schema/contract thuần khi phù hợp, nhưng backend vẫn tính và kiểm tra ở bước chốt.

### 5.4. Banner dùng kết quả eligibility, không tự sao chép điều kiện

~~~ts
// cart-banner-after.ts
import { type ShippingQuote } from "./shipping-policy";

export function shouldShowFreeShippingBanner(
  quote: ShippingQuote
): boolean {
  return quote.freeShippingApplied;
}
~~~

Banner không cần biết ngưỡng là 300.000 hay 350.000 đồng, cũng không cần biết zone và speed được kết hợp thế nào. Nó chỉ cần **kết quả của chính sách**.

### 5.5. Email đọc snapshot giao dịch, không chạy lại policy

~~~ts
// confirmation-email-after.ts
import { type ConfirmedOrder } from "./checkout-after";

export function shippingLineForEmail(
  order: ConfirmedOrder
): string {
  return order.shippingQuote.feeVnd === 0
    ? "Phí giao hàng: Miễn phí"
    : "Phí giao hàng: " +
      order.shippingQuote.feeVnd + " VND";
}
~~~

Email dùng **kết quả đã lưu cùng đơn**. Nếu chính sách đổi trong tương lai, đơn cũ vẫn giữ phí đã áp dụng. Trong sản phẩm thật, snapshot cần được persist và version hóa; `ConfirmedOrder` ở snippet là kiểu minh họa, không tự tạo transaction hoặc bảo đảm dữ liệu đã lưu.

### 5.6. Sơ đồ sau refactoring

~~~mermaid
flowchart TD
    A["Cart preview / API"] --> P["ShippingPolicy.quoteShipping"]
    B["Checkout use case"] --> P
    P --> Q["ShippingQuote: fee + eligibility + version"]
    Q --> C["Banner hiển thị kết quả"]
    Q --> D["Checkout lưu snapshot vào Order"]
    D --> E["Confirmation email đọc snapshot"]
~~~

Một nơi **quyết định chính sách hiện hành**; các nơi khác dùng kết quả đúng theo vòng đời của mình. Đó là cách loại bỏ hằng số, điều kiện và quy tắc sao chép mà không làm mọi thành phần phụ thuộc trực tiếp vào một file cấu hình toàn cục.

## 6. Kiểm thử: chứng minh chỉ còn một quyết định

Refactor cần test hai việc:

1. **Policy cho kết quả đúng** ở các ngưỡng và biến thể.
2. **Consumer không tự tái hiện quy tắc**, mà dùng kết quả từ policy hoặc snapshot.

Các đoạn Vitest dưới đây là **mẫu kiểm thử minh họa, chưa được thực thi trong dự án**. Khi tích hợp cần dùng đúng phiên bản thư viện, fixture và hợp đồng của module thực tế.

### 6.1. Test policy tại biên ngưỡng

~~~ts
// shipping-policy.test.ts
import { describe, expect, it } from "vitest";
import { quoteShipping } from "./shipping-policy";

describe("shipping policy", () => {
  it("miễn phí ở đúng ngưỡng nội địa tiêu chuẩn", () => {
    expect(quoteShipping({
      subtotalVnd: 300_000,
      zone: "local",
      speed: "standard",
    })).toEqual({
      feeVnd: 0,
      freeShippingApplied: true,
      reason: "local-standard-threshold",
      policyVersion: "shipping-v1",
    });
  });

  it("chưa miễn phí ngay dưới ngưỡng", () => {
    expect(quoteShipping({
      subtotalVnd: 299_999,
      zone: "local",
      speed: "standard",
    }).feeVnd).toBe(15_000);
  });

  it("không áp dụng miễn phí cho giao nhanh", () => {
    expect(quoteShipping({
      subtotalVnd: 500_000,
      zone: "local",
      speed: "express",
    })).toMatchObject({
      feeVnd: 35_000,
      freeShippingApplied: false,
      reason: "regular-rate",
    });
  });

  it("không áp dụng ngưỡng nội địa cho vùng remote", () => {
    expect(quoteShipping({
      subtotalVnd: 900_000,
      zone: "remote",
      speed: "standard",
    }).feeVnd).toBe(45_000);
  });

  it("giữ đúng biểu phí bốn trường hợp", () => {
    const cases = [
      ["local", "standard", 15_000],
      ["local", "express", 35_000],
      ["remote", "standard", 45_000],
      ["remote", "express", 80_000],
    ] as const;

    for (const [zone, speed, expected] of cases) {
      const quote = quoteShipping({
        subtotalVnd: 100_000,
        zone,
        speed,
      });
      expect(quote.feeVnd).toBe(expected);
      expect(quote.freeShippingApplied).toBe(false);
    }
  });

  it("từ chối subtotal âm hoặc không phải số nguyên an toàn", () => {
    expect(() => quoteShipping({
      subtotalVnd: -1,
      zone: "local",
      speed: "standard",
    })).toThrow("Invalid subtotalVnd");

    expect(() => quoteShipping({
      subtotalVnd: Number.NaN,
      zone: "local",
      speed: "standard",
    })).toThrow("Invalid subtotalVnd");
  });
});
~~~

Các ca **299.999 và 300.000** phân biệt rõ `>` với `>=`. Test đủ bốn tổ hợp zone/speed giúp tránh việc thay điều kiện miễn phí nhưng vô tình đổi biểu phí thường.

### 6.2. Test consumer dùng kết quả chung

~~~ts
// shipping-consumers.test.ts
import { describe, expect, it } from "vitest";
import { quoteShipping } from "./shipping-policy";
import { shouldShowFreeShippingBanner } from "./cart-banner-after";
import { shippingLineForEmail } from "./confirmation-email-after";
import { prepareOrder } from "./checkout-after";

describe("các consumer dùng cùng một kết quả chính sách", () => {
  it("banner phản ánh eligibility của quote", () => {
    const quote = quoteShipping({
      subtotalVnd: 300_000,
      zone: "local",
      speed: "standard",
    });
    expect(shouldShowFreeShippingBanner(quote)).toBe(true);
  });

  it("checkout lưu phí và version đã áp dụng", () => {
    const order = prepareOrder("order-1", {
      subtotalVnd: 300_000,
      zone: "local",
      speed: "standard",
    });
    expect(order.payableShippingVnd).toBe(0);
    expect(order.shippingQuote.policyVersion).toBe("shipping-v1");
  });

  it("email đọc phí từ snapshot của đơn", () => {
    const order = prepareOrder("order-2", {
      subtotalVnd: 100_000,
      zone: "remote",
      speed: "standard",
    });
    expect(shippingLineForEmail(order))
      .toBe("Phí giao hàng: 45000 VND");
  });
});
~~~

Test này chứng minh các hàm ví dụ nhận **cùng kết quả policy**, nhưng chưa chứng minh DB persist, API auth hoặc browser không tính lại. Các boundary đó cần integration/contract tests riêng.

### 6.3. Test snapshot không đổi khi chính sách hiện hành thay đổi

Một nguyên tắc quan trọng: **policy version mới không được tính lại đơn lịch sử**. Để minh họa, giả sử version tiếp theo tăng ngưỡng lên 350.000 đồng:

~~~ts
// policy-version.test.ts
import { expect, it } from "vitest";
import { quoteShipping } from "./shipping-policy";

const quoteWithV1 = quoteShipping({
  subtotalVnd: 320_000,
  zone: "local",
  speed: "standard",
});

it("quote đã tạo giữ version và kết quả tại thời điểm áp dụng", () => {
  expect(quoteWithV1).toEqual({
    feeVnd: 0,
    freeShippingApplied: true,
    reason: "local-standard-threshold",
    policyVersion: "shipping-v1",
  });
});
~~~

Test trên chỉ chứng minh **giá trị snapshot trong bộ nhớ** giữ nguyên sau khi được tạo. Nó không thực sự triển khai `shipping-v2`; không nên coi snippet là test migration hoàn chỉnh. Khi có nhiều version thật, cần test đọc đơn v1 sau khi v2 đã được triển khai và xác nhận email/report vẫn dùng phí đã chốt.

### 6.4. Test characterization cho code cũ

Nếu hệ thống đang có bốn bản sao, trước khi xóa cần ghi nhận output cho các trường hợp đại diện và so với policy mới. Tuy nhiên, **đừng chỉ so bốn hàm cũ với nhau**: chúng có thể cùng chứa một bug hoặc đã phân kỳ. Test kỳ vọng độc lập từ yêu cầu nghiệp vụ mới là căn cứ cuối cùng.

## 7. Hợp nhất hằng số và quy tắc mà không tạo God Module

Một refactor thường gặp là chuyển mọi giá trị sang:

~~~ts
// Anti-pattern: constants.ts toàn cục
export const FREE_SHIPPING = 300_000;
export const VOUCHER_MINIMUM = 300_000;
export const VIP_MINIMUM = 300_000;
export const REPORT_PAGE_SIZE = 300_000;
~~~

Đoạn mã này cố tình minh họa một file gom số theo **giá trị trùng nhau**, không theo ý nghĩa. Nếu ngưỡng voucher đổi thành 400.000 đồng, người sửa có thể vô tình tác động giao hàng. Một file constants khổng lồ có thể trở thành **God Module** và không rõ ai có quyền thay đổi.

### 7.1. Gom theo ownership và semantics

Thay vì:

~~~text
shared/constants.ts
  FREE_SHIPPING = 300000
  VOUCHER_MINIMUM = 300000
  VIP_MINIMUM = 300000
~~~

có thể đặt:

~~~text
shipping/
  shipping-policy.ts
  shipping-policy.test.ts

promotion/
  voucher-eligibility.ts
  voucher-eligibility.test.ts

membership/
  vip-policy.ts
  vip-policy.test.ts
~~~

Các module có thể dùng cùng **value object** như `Money` hoặc hàm kiểm tra số nguyên, nhưng không chia sẻ một business constant chỉ vì số bằng nhau.

### 7.2. Khi quy tắc là cấu hình thay đổi thường xuyên

Nếu ngưỡng giao hàng được đội vận hành điều chỉnh mà không triển khai code, có thể lưu trong cấu hình có version:

~~~ts
type ShippingPolicyConfig = Readonly<{
  version: string;
  effectiveFrom: string;
  freeShippingThresholdVnd: number;
  fees: Readonly<{
    localStandardVnd: number;
    localExpressVnd: number;
    remoteStandardVnd: number;
    remoteExpressVnd: number;
  }>;
}>;
~~~

Cấu hình cần:

- Schema và validation khi nạp, không chỉ tin JSON;
- Đơn vị và phạm vi áp dụng rõ;
- Version, thời điểm hiệu lực và người/nguồn phê duyệt;
- Chính sách cache/refresh và hành vi khi config lỗi;
- Khả năng truy vết config version đã áp dụng cho đơn.

**Không đưa config thô vào mọi caller** để họ tự viết điều kiện. Policy vẫn là nơi diễn giải cấu hình và tạo kết quả nghiệp vụ.

### 7.3. Không phải quy tắc nào cũng nên cấu hình hóa

Nếu một điều kiện ổn định, có owner rõ và chỉ thay đổi cùng phiên bản phần mềm, constant nội bộ của domain policy có thể là lựa chọn đơn giản, dễ review hơn một config server. Thêm hệ thống cấu hình có thể tạo rủi ro versioning, cache, quyền chỉnh sửa và rollback.

Chỉ đưa quy tắc ra config khi **nhu cầu thay đổi độc lập và cách quản trị** đã được xác nhận.

## 8. Các loại dữ liệu có vòng đời khác nhau: hiện hành và lịch sử

Shotgun Surgery có thể được giải quyết bằng một policy duy nhất, nhưng không có nghĩa **mọi nơi đều đọc policy hiện hành tại mọi thời điểm**.

### 8.1. Preview cần chính sách hiện hành

Khi người dùng thay vùng giao hoặc tốc độ, cart preview cần báo giá theo **lựa chọn mới nhất** và policy đang có hiệu lực. Gọi quote use case để nhận kết quả mới là hợp lý.

### 8.2. Checkout cần xác thực lại trước khi chốt

Giữa lúc xem preview và lúc xác nhận, giá có thể hết hạn hoặc cấu hình thay đổi. Checkout cần:

1. Lấy subtotal và thông tin giao hàng từ nguồn có thẩm quyền;
2. Kiểm tra version/expiry hoặc tạo báo giá mới theo hợp đồng;
3. Tính/đối chiếu phí tại thời điểm chốt;
4. Lưu snapshot của phí, loại giao, policy version và dữ kiện cần audit.

Không nên tin `feeVnd` do browser gửi lại như một giá trị cuối cùng.

### 8.3. Email và báo cáo lịch sử cần snapshot

Một đơn đã chốt dưới `shipping-v1` với phí 0 đồng phải tiếp tục hiển thị 0 đồng, ngay cả khi `shipping-v2` tăng ngưỡng. Email, hóa đơn và báo cáo không nên tự chạy lại policy hiện tại để tái tạo kết quả cũ.

~~~ts
type ConfirmedShippingSnapshot = Readonly<{
  zone: "local" | "remote";
  speed: "standard" | "express";
  feeVnd: number;
  freeShippingApplied: boolean;
  policyVersion: string;
  quotedAt: string;
}>;
~~~

Snapshot cần đủ dữ liệu theo yêu cầu audit, nhưng tránh lưu tràn lan dữ liệu cá nhân không cần thiết. Khi schema snapshot đổi, phải có migration và cách đọc phiên bản cũ.

### 8.4. Đừng nhầm centralization với tính lại mọi thứ ở runtime

**Một nơi sở hữu logic** không có nghĩa **mọi consumer phải gọi nó trong cùng thời điểm**. Cart có thể gọi policy hiện hành; order history đọc kết quả đã chốt. Đó là hai nhu cầu khác nhau, dù cùng một policy từng tạo ra kết quả.

## 9. Khi các điều kiện giống nhau nhưng thực ra khác semantics

Một nhóm có thể thấy hai nơi cùng viết:

~~~ts
if (subtotalVnd >= 300_000) {
  // ...
}
~~~

Nhưng một nơi kiểm tra **subtotal trước voucher**, nơi khác kiểm tra **số tiền sau voucher**. Cùng con số, cùng toán tử, khác đối tượng đo. Nếu gom thành `isEligible(subtotalVnd)` mà không ghi rõ, lỗi nghiệp vụ có thể tăng.

### 9.1. Đặt tên theo đại lượng và thời điểm

Không dùng tên mơ hồ như `amount`, `total`, `minimum`. Ưu tiên:

- `itemsSubtotalBeforeDiscountVnd`;
- `payableItemsSubtotalVnd`;
- `shippingFeeVnd`;
- `freeShippingThresholdVnd`.

Tên dài hơn nhưng làm rõ **đơn vị, nguồn và thời điểm**. Nếu các đại lượng khác nhau được gom vào một type, hãy dùng value object hoặc trường tách biệt.

### 9.2. Điều kiện nên được gom theo ý nghĩa

~~~ts
type FreeShippingEligibilityInput = Readonly<{
  itemsSubtotalBeforeDiscountVnd: number;
  zone: "local" | "remote";
  speed: "standard" | "express";
}>;

function qualifiesForLocalStandardFreeShipping(
  input: FreeShippingEligibilityInput,
  thresholdVnd: number
): boolean {
  return (
    input.zone === "local" &&
    input.speed === "standard" &&
    input.itemsSubtotalBeforeDiscountVnd >= thresholdVnd
  );
}
~~~

Hàm có tên diễn tả **một quyết định cụ thể**, không phải một `isEligible` dùng cho mọi loại promotion. Trong policy hoàn chỉnh, `thresholdVnd` được lấy từ nguồn cấu hình/constant có thẩm quyền và được validate; không để caller truyền giá trị tùy ý rồi tự coi kết quả là chính sách chính thức.

## 10. Di chuyển từng nơi sử dụng và loại bỏ bản sao an toàn

Không nên xóa tất cả điều kiện cùng lúc nếu hệ thống lớn. Có thể chuyển theo từng consumer, nhưng phải tránh giai đoạn hai nguồn quyết định cùng hoạt động không kiểm soát.

### Bước 1 — Lập danh sách bản sao

Tìm các biểu thức, tên biến và điều kiện liên quan:

- `FREE_SHIPPING`, `MINIMUM_SHIPPING`, `shippingThreshold`;
- `zone === "local"` kết hợp `speed === "standard"`;
- Các mức phí `15_000`, `35_000`, `45_000`, `80_000`;
- Các test fixture và tài liệu vận hành nhắc đến ngưỡng.

Search text/AST chỉ giúp tìm **ứng viên**; có thể còn rule được cấu hình ở database, template, SQL hoặc API ngoài.

### Bước 2 — Xác nhận owner và đặc tả

Ghi lại đơn vị, điều kiện, ngưỡng biên, loại giao, thời điểm áp dụng, exception và ai phê duyệt. Không lấy một bản sao đang sai làm chuẩn chỉ vì nó nằm ở checkout.

### Bước 3 — Viết test policy trước khi chuyển caller

Khóa các trường hợp dưới ngưỡng, đúng ngưỡng, trên ngưỡng, khác zone/speed, input sai và phí thường. Với dữ liệu lịch sử, viết test xác nhận snapshot không thay đổi theo policy mới.

### Bước 4 — Tạo một policy có tên

Đưa **cả constant, điều kiện và phép chọn biểu phí** về đúng module. Giữ API đầu vào có nghĩa và kết quả nêu rõ eligibility, phí, lý do và version khi cần.

### Bước 5 — Chuyển caller theo đúng vai trò

- Cart preview dùng kết quả báo giá.
- Checkout tính/kiểm tra lại phía server và lưu snapshot.
- Banner chỉ đọc `freeShippingApplied`.
- Email đọc snapshot đã chốt.

Không chuyển logic từ backend sang UI chỉ vì hai bên muốn chia sẻ cùng một function.

### Bước 6 — Giữ compatibility nếu API đã công bố

Nếu package khác đang dùng hàm cũ, có thể giữ wrapper tạm thời:

~~~ts
// Compatibility wrapper trong giai đoạn migration.
export function checkoutShippingFeeLegacy(
  request: ShippingRequest
): number {
  return quoteShipping(request).feeVnd;
}
~~~

Wrapper này chỉ bảo toàn hợp đồng **trả phí** của hàm cũ trong phạm vi tương ứng. Nếu hàm cũ có side effect, quyền, lỗi hoặc tham số khác, cần giữ đầy đủ behavior thay vì copy snippet này máy móc. Đánh dấu deprecated, đo usage và có điều kiện loại bỏ rõ ràng.

### Bước 7 — Xóa bản sao và xác minh không còn nguồn thứ hai

Sau khi caller đã chuyển, search lại tên cũ, literal cũ và các điều kiện. Xem các SQL/view/template hoặc cấu hình khác có còn giữ cùng business decision không. Một bản sao trong tài liệu giải thích hoặc fixture có thể cần giữ như ví dụ lịch sử; không phải mọi chuỗi `300_000` đều là logic production.

### Bước 8 — Review phạm vi thay đổi thực tế

Đối chiếu số nơi sửa trong lần đổi ngưỡng tiếp theo. Nếu chỉ thay policy/config và test tương ứng mà không phải sửa bốn consumer, có bằng chứng rằng trách nhiệm đã được tập trung.

## 11. Những bẫy khi gom quy tắc

### 11.1. Tạo một `constants.ts` khổng lồ

Gom số theo giá trị giống nhau có thể trộn các chính sách không cùng owner. Hãy gom theo **ngữ nghĩa và lý do thay đổi**, không theo số học.

### 11.2. Chỉ gom hằng số mà không gom điều kiện

~~~ts
const FREE_SHIPPING_THRESHOLD_VND = 300_000;

// Ba nơi vẫn tự quyết định:
const a = zone === "local" && speed === "standard" &&
  subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND;
const b = zone === "local" && speed === "standard" &&
  itemsTotalVnd >= FREE_SHIPPING_THRESHOLD_VND;
const c = zone === "local" && speed === "standard" &&
  amountAfterVoucherVnd >= FREE_SHIPPING_THRESHOLD_VND;
~~~

Hằng số đã có một nơi, nhưng **đại lượng dùng để xét** khác nhau. Cần xác định đây là bug hay ba quy tắc khác nhau; không ép về một helper chung chỉ để giảm số dòng.

### 11.3. Dồn mọi policy vào một manager

`PricingManager` có thể dần chứa shipping, voucher, membership, tax, loyalty, payment và campaign. Khi đó thêm một policy lại phải sửa class lớn, tạo **Large Class** và tiếp tục Shotgun Surgery bên trong module.

Tách theo **bounded context/owner** và cung cấp interface rõ; chỉ chia sẻ value type hoặc utility thực sự chung.

### 11.4. Để client tự tính rồi tin kết quả

Nếu frontend gửi `shippingFeeVnd: 0` và backend lưu trực tiếp, người dùng có thể sửa request. Server cần xác minh bằng policy có thẩm quyền, trạng thái đơn và dữ liệu nguồn.

### 11.5. Tính lại lịch sử bằng quy tắc hiện tại

Email/biên nhận cũ có thể sai nếu policy thay đổi. Snapshot đã chốt phải được lưu đúng thời điểm và version, không tái tạo từ constant hiện hành.

### 11.6. Chia sẻ code qua package nhưng không chia sẻ ownership

Một thư viện `shared-pricing` được frontend, backend, báo cáo và batch cùng import có thể trở thành nguồn thay đổi khó kiểm soát. Hãy xem **ai có quyền phát hành/version**, dữ liệu nào được tin cậy và backend có xác minh lại không. Shared package chỉ là phương tiện phân phối code, không tự quyết định nơi sở hữu business rule.

### 11.7. Dùng remote config nhưng không version hóa

Nếu config được đổi trong khi checkout đang chạy, cart preview có thể dùng ngưỡng cũ còn checkout dùng ngưỡng mới. Cần xác định **thời điểm chụp config**, version của quote và cách xử lý khi policy hết hạn. Không để một request đọc cùng config nhiều lần ở các thời điểm khác nhau mà không có semantics.

### 11.8. Tự động hóa một quy tắc chưa ổn định

Nếu các đội đang thử hai chương trình miễn phí khác nhau cho từng vùng, việc gom thành một rule toàn cục có thể xóa khác biệt hợp lệ. Trước khi centralize, cần thống nhất owner, scope và version. **Tập trung một quyết định không có nghĩa ép các quyết định độc lập thành một.**

## 12. Chọn kỹ thuật refactoring theo loại trùng lặp

| Triệu chứng | Kỹ thuật cân nhắc | Khi nào phù hợp | Điều cần tránh |
| --- | --- | --- | --- |
| Cùng một điều kiện nghiệp vụ xuất hiện ở nhiều caller | **Extract Function / Move Function** vào policy có owner | Cùng semantics, cùng thời điểm và cùng nguồn dữ liệu | Hàm chung quá tổng quát, tên mơ hồ |
| Một con số lặp với cùng ý nghĩa | **Replace Magic Number with Symbolic Constant** | Cùng đơn vị, owner và lifecycle | Gom các số trùng giá trị nhưng khác nghĩa |
| Cùng quy tắc nhưng dữ liệu thay đổi theo version | **Introduce Parameter Object / Policy Snapshot** | Cần chụp input/config một lần cho use case | Global mutable config đọc tùy lúc |
| Nhiều caller tự tính và hiển thị kết quả | **Centralize Decision + DTO/Projection** | Caller chỉ cần kết quả | Cho UI trở thành nguồn quyết định |
| Quy tắc phụ thuộc dữ liệu nhiều aggregate | **Domain Service/Policy** | Không thuộc riêng một entity | God Service hoặc service biết mọi thứ |
| Các điều kiện cùng cú pháp nhưng khác semantics | **Giữ tách biệt, đặt tên theo domain** | Khác owner, đơn vị, thời điểm hoặc scope | Hợp nhất chỉ để giảm dòng code |
| Bản sao trong nhiều tầng legacy | **Compatibility Adapter + Migration** | API public cần chuyển dần | Giữ wrapper vô thời hạn |
| Một policy có nhiều phiên bản | **Versioned Policy/Configuration** | Cần audit, effective date và rollback | Không lưu version của kết quả đã chốt |

Không có yêu cầu mọi logic phải nằm trong một class. Một **pure function** có thể là nơi quyết định tốt nhất; một **domain service** phù hợp khi cần phối hợp nhiều dữ kiện; một **policy config** phù hợp khi nghiệp vụ cần thay đổi độc lập. Kỹ thuật nên theo ownership, không theo sở thích tạo class.

## 13. Đo mức giảm Shotgun Surgery

Sau refactor, không nên chỉ báo "đã xóa 40 dòng duplicate". Hãy đánh giá bằng **phạm vi thay đổi và lỗi do phân tán**.

| Chỉ số/bằng chứng | Trước refactor | Mục tiêu sau refactor | Giới hạn |
| --- | --- | --- | --- |
| Số nơi quyết định miễn phí giao hàng | Nhiều caller | Một policy có thẩm quyền | UI có thể có bản hiển thị dự kiến, nhưng không được là nguồn cuối |
| Số file production phải sửa khi đổi ngưỡng | Cart, checkout, banner, email | Policy/config và boundary cần thiết | Có thể cần docs/migration |
| Số nhánh `if` lặp theo consumer | Nhiều nơi | Consumer dùng kết quả | Không cần xóa mọi điều kiện trình bày |
| Số lỗi do giá giữa cart/checkout lệch | Có thể có | Giảm nhờ một policy/version | Phải quan sát dữ liệu thực |
| Co-change giữa các file | Cùng sửa theo một rule | Co-change tập trung ở owner | Tương quan không chứng minh nguyên nhân |
| Test fixture lặp rule | Nhiều test tự dựng ngưỡng | Test policy tập trung, consumer test hợp đồng | Vẫn cần integration test |
| Trường policy version trong order | Có thể thiếu | Có snapshot/version khi cần audit | Không phải mọi rule cần lưu version |
| Số nơi đọc config động | Nhiều nơi | Một nơi resolve policy snapshot | Cache/refresh vẫn cần kiểm thử |

### 13.1. Dùng lịch sử thay đổi

Chọn một số PR gần đây liên quan đến ngưỡng hoặc biểu phí:

- Những file nào cùng đổi?
- Có nơi nào bị bỏ sót và phải sửa hotfix?
- Test nào lặp cùng điều kiện?
- Một thay đổi policy có làm UI/backend/report phát hành đồng bộ không?
- Có sự cố do preview và checkout dùng version khác nhau không?

Sau khi centralize, quan sát vài thay đổi tiếp theo để xác nhận **số nơi phải sửa thật sự giảm**. Đừng kết luận từ một PR refactor duy nhất.

### 13.2. Đừng tối ưu số file bằng mọi giá

Một thay đổi chính sách có thể hợp lý khi sửa policy, test, API schema và migration. Mục tiêu không phải ép mọi PR chỉ có một file. Mục tiêu là **không buộc các consumer sửa lại cùng một quyết định** hoặc tự đồng bộ nhiều bản sao.

## 14. Tình huống thực hành

### Tình huống A — Ngưỡng miễn phí giao hàng bị lặp bốn nơi

Cart, checkout, banner và email đều có `subtotal >= 300_000`. Đổi ngưỡng, một file vẫn giữ số cũ.

**Gợi ý:** tập trung quyết định vào shipping policy, cho cart/checkout dùng quote, banner đọc eligibility và email đọc snapshot đã chốt. Test đúng ngưỡng và ngay dưới ngưỡng.

### Tình huống B — Hai con số bằng nhau nhưng khác owner

Miễn phí giao hàng và điều kiện áp voucher cùng là 300.000 VND. Team đề nghị tạo `MINIMUM_ORDER_VND` dùng chung.

**Gợi ý:** xác minh owner, subtotal trước/sau voucher, scope và thời điểm. Nếu khác semantics, giữ constant riêng dù giá trị hiện tại bằng nhau.

### Tình huống C — Chỉ constant đã được gom

Mọi module import `FREE_SHIPPING_THRESHOLD`, nhưng mỗi module vẫn tự viết `zone`, `speed` và điều kiện subtotal.

**Gợi ý:** duplication của literal đã giảm, nhưng business decision vẫn phân tán. Đưa cả điều kiện và lựa chọn biểu phí vào policy có thẩm quyền; caller dùng kết quả.

### Tình huống D — Email cũ đổi phí khi config thay đổi

Email được tạo lại từ order ID sau vài tháng, chạy policy mới và hiển thị khoản phí khác với đơn đã thanh toán.

**Gợi ý:** đọc snapshot đã chốt gồm fee, policy version và dữ kiện cần audit. Nếu snapshot thiếu, migration cần có quy tắc được phê duyệt; không tự lấy policy hiện tại để đoán lịch sử.

### Tình huống E — UI và backend cùng import một package

Frontend và backend đều gọi `quoteShipping()`; người dùng sửa request để gửi fee bằng 0.

**Gợi ý:** backend phải tự lấy subtotal có thẩm quyền và tính lại/kiểm tra báo giá. Shared package có thể hỗ trợ preview và consistency của contract, nhưng không thay thế validation phía server.

### Tình huống F — Policy thay đổi theo tenant

Tenant A miễn phí từ 300.000 VND; tenant B từ 500.000 VND. Team đề nghị một constant toàn cục.

**Gợi ý:** đây là cấu hình theo scope. Tạo policy config có tenant, version, effective date, validation và owner; snapshot policy đã áp dụng vào quote/order. Không giữ `currentTenant` mutable trên singleton.

### Tình huống G — Cùng điều kiện nhưng khác đại lượng

Một module xét subtotal trước voucher, module khác xét số tiền sau voucher. Cả hai đều dùng `>= 300_000`.

**Gợi ý:** xác định đặc tả chính xác, đặt tên đại lượng rõ. Không hợp nhất hàm cho đến khi xác nhận hai đại lượng và thời điểm tương đương.

### Tình huống H — Một policy manager quá lớn

`PricingManager` chứa shipping, voucher, tax, membership, loyalty và payment; mọi thay đổi phải sửa cùng class.

**Gợi ý:** centralize theo bounded context và owner. Tách shipping policy khỏi voucher/tax; chỉ chia sẻ value type hoặc utility thực sự chung.

### Tình huống I — Biểu phí thay đổi theo effective date

Giá giao hàng mới áp dụng từ ngày đầu tháng; đơn tạo trước đó vẫn phải giữ biểu phí cũ.

**Gợi ý:** policy version/effective date phải được resolve theo thời điểm nghiệp vụ. Lưu snapshot trong đơn và test cả đơn trước/sau mốc hiệu lực.

### Tình huống J — Một điều kiện giống nhau chỉ để trình bày

Banner muốn hiển thị "Mua thêm 50.000 VND để được miễn phí", nhưng không được tự tính threshold vì có thể thay đổi theo tenant.

**Gợi ý:** API có thể trả thêm `remainingAmountVnd` hoặc eligibility facts được tính bởi policy. UI chỉ định dạng và hiển thị. Đảm bảo số tiền tính dựa trên đúng subtotal và version.

### Tình huống K — Hai chương trình khuyến mại thật sự độc lập

Shipping miễn phí cho nội địa tiêu chuẩn; campaign riêng miễn phí cho hội viên VIP ở mọi vùng, có ngân sách và ngày hết hạn khác.

**Gợi ý:** không ép thành một điều kiện tổng quát khó hiểu. Có thể có hai policy độc lập rồi một use case áp dụng theo thứ tự/ưu tiên được nghiệp vụ xác nhận. Test xung đột và cộng dồn rõ ràng.

## 15. Checklist review trước khi loại bỏ bản sao

- [ ] Đã liệt kê các vị trí chứa **hằng số, điều kiện và quy tắc** liên quan.
- [ ] Đã xác minh các bản sao có **cùng ngữ nghĩa, đơn vị, scope và thời điểm** không.
- [ ] Đã xác định owner có thẩm quyền và nguồn dữ liệu của quy tắc.
- [ ] Đã phân biệt **Duplicate Code** với **Shotgun Surgery** qua một kịch bản thay đổi cụ thể.
- [ ] Đã xác định consumer cần **quyết định** hay chỉ cần **kết quả để hiển thị/ghi nhận**.
- [ ] Đã đặt quy tắc vào domain policy, service hoặc config đúng trách nhiệm.
- [ ] Đã tránh gom các con số bằng nhau nhưng khác lý do thay đổi vào một constant chung.
- [ ] Đã xác định đơn vị, phạm vi hợp lệ, điều kiện biên và cách làm tròn.
- [ ] Đã có test dưới ngưỡng, đúng ngưỡng, trên ngưỡng và các biến thể zone/speed.
- [ ] Đã kiểm tra caller không tự tái hiện điều kiện sau khi constant được gom.
- [ ] Đã giữ backend là nguồn có thẩm quyền khi chốt giao dịch.
- [ ] Đã phân biệt policy hiện hành với snapshot lịch sử và version đã áp dụng.
- [ ] Đã kiểm tra config version, effective date, cache/refresh nếu policy thay đổi động.
- [ ] Đã bảo toàn public API hoặc có compatibility/migration plan rõ ràng.
- [ ] Đã kiểm tra không tạo God Module, God Service, global mutable state hoặc Middle Man.
- [ ] Đã xem co-change, số file phải sửa và lỗi thực tế sau một số thay đổi tiếp theo.

### Ghi nhớ

**Shotgun Surgery xảy ra khi một quyết định thay đổi ở một nơi nhưng trách nhiệm cập nhật bị phân tán ở nhiều nơi khác.** Hãy tìm những hằng số, điều kiện và quy tắc đang bị sao chép; xác nhận chúng thật sự cùng ngữ nghĩa, cùng owner và cùng thời điểm; rồi tập trung **quyết định** trong một policy có thẩm quyền. Cart và checkout có thể dùng báo giá chung, banner hiển thị eligibility, còn email lịch sử đọc snapshot đã chốt. Đừng chỉ chuyển số vào một file constants, đừng gộp các quy tắc khác owner và đừng để frontend trở thành nguồn chân lý. Kiểm chứng bằng **test ngưỡng, contract, version snapshot, lịch sử co-change và số nơi phải sửa khi thay đổi tiếp theo**. Refactoring tốt làm thay đổi nghiệp vụ dễ quản lý hơn mà vẫn giữ đúng hợp đồng của từng consumer.
