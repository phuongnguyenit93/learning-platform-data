# Tránh tạo hệ thống phân cấp chỉ để loại bỏ từ khóa switch

**Repeated Conditionals** (điều kiện lặp lại) là dấu hiệu đáng điều tra khi nhiều vị trí trong hệ thống cùng phân nhánh theo một loại, một trạng thái hoặc một tập giá trị: mỗi lần thêm biến thể, lập trình viên phải tìm và sửa nhiều khối `if/else` hoặc `switch`. Điều có thể gây khó bảo trì là **tri thức về các biến thể bị rải rác**, không phải bản thân từ khóa `switch`.

Một phản ứng thường gặp là tạo lớp cha trừu tượng, rồi thêm một lớp con cho mỗi `case` để “code hướng đối tượng hơn”. Cách này đôi khi đúng, nhưng cũng có thể biến ba nhánh dữ liệu đơn giản thành hàng loạt lớp, factory, interface và phụ thuộc không cần thiết. **Xóa `switch` khỏi một file không chứng minh thiết kế đã tốt hơn.**

Trong chương **Điều kiện lặp lại** thuộc học phần Code Smell, ta học cách xác định nguyên nhân thay đổi, trách nhiệm và hợp đồng giữa các biến thể, so sánh giải pháp ở mức phù hợp, rồi kiểm chứng bằng test. Tư duy này liên hệ trực tiếp tới Duplicate Code, Large Class, Feature Envy và Shotgun Surgery: một thay đổi nghiệp vụ nên tác động tới những nơi có trách nhiệm rõ ràng, thay vì bị buộc đi qua nhiều module chỉ vì cách tổ chức cú pháp.

Sau bài này, bạn có thể:

- Phân biệt một `switch` hợp lý với nhiều nhánh lặp lại gây phân tán quy tắc.
- Xác định **điều gì thay đổi**: vài giá trị cấu hình, một phép tính thuần, quy trình nghiệp vụ hay thuật toán có phụ thuộc riêng.
- Chọn giữa `switch` với kiểm tra exhaustive, bảng tra cứu, hàm thuần, discriminated union, composition/Strategy hoặc polymorphism.
- Giải thích vì sao một hệ thống lớp kế thừa chỉ để “khử `switch`” có thể là **Speculative Generality** hoặc **Lazy Class**.
- Đối chiếu hành vi trước/sau ở các giá trị biên, đầu vào không hợp lệ và hợp đồng công khai.

## 1. Mùi mã nằm ở đâu: `switch` hay tri thức bị phân tán?

Một `switch` đơn giản có thể là cách biểu đạt trực tiếp và dễ kiểm tra:

```ts
type JobStatus = "queued" | "running" | "completed";

function statusLabel(status: JobStatus): string {
  switch (status) {
    case "queued":
      return "Đang chờ";
    case "running":
      return "Đang xử lý";
    case "completed":
      return "Hoàn tất";
  }
}
```

Hàm này ngắn, rõ ý định, không có trạng thái ẩn, không cần tạo ba lớp chỉ để trả về ba chuỗi. Với union type ở ví dụ, TypeScript có thể theo dõi các case đã xử lý. Nếu hệ thống nhận dữ liệu JSON chưa được kiểm tra, vẫn phải **parse và validate ở runtime**; khai báo `JobStatus` không tự giới hạn chuỗi do mạng gửi tới.

Vấn đề lớn hơn là khi nhiều nơi cùng liệt kê loại giá trị **vì cùng một lý do nghiệp vụ**:

```ts
// Module A: tính phí theo hình thức giao hàng.
switch (method) { /* pickup / standard / express */ }

// Module B: ước lượng thời gian theo cùng hình thức.
switch (method) { /* pickup / standard / express */ }

// Module C: đặt nhãn theo cùng hình thức.
switch (method) { /* pickup / standard / express */ }
```

Khi thêm một hình thức mới, đội ngũ có thể quên cập nhật một trong ba nơi, làm phí đúng nhưng thời gian hoặc nhãn sai. Đây là tín hiệu **Repeated Switches** và có thể kéo theo **Shotgun Surgery**. Tuy nhiên, nếu cả ba chỉ lấy dữ liệu cố định, tạo ba subclass chưa chắc cải thiện. Bảng tra cứu có thể mô tả sự khác biệt ngắn gọn và kiểm tra tính đầy đủ hiệu quả hơn.

| Quan sát | Cần hỏi thêm điều gì? | Kết luận thận trọng |
| --- | --- | --- |
| Một `switch` tại một ranh giới vào hệ thống | Nó có gom lựa chọn biến thể về một nơi không? | Có thể rất hợp lý |
| Nhiều `switch` cùng theo một enum | Các nhánh cùng một quy tắc hay chỉ cùng loại dữ liệu? | Điều tra lý do thay đổi |
| Mỗi `case` chỉ trả hằng số | Có thể mô tả bằng dữ liệu không? | Bảng tra cứu thường đủ |
| Mỗi `case` gọi I/O, thuật toán và phụ thuộc khác | Biến thể có trách nhiệm riêng, cần test riêng không? | Cân nhắc Strategy/composition |
| Đã có hierarchy, nhiều subclass chỉ trả về getter | Lớp con có hành vi hoặc hợp đồng độc lập thật không? | Có thể là trừu tượng hóa quá mức |
| Một `switch` xử lý sự kiện với trạng thái union | Nó thể hiện toàn bộ tình huống tại đúng nơi điều phối không? | Giữ `switch` có thể rõ hơn đa hình |

**Tiêu chí chính:** những thay đổi cùng ý nghĩa có cần sửa tại nhiều nơi không; ranh giới mới có giảm chi phí hiểu, kiểm tra và sửa quy tắc mà không tạo coupling mới không?

## 2. Hợp đồng ví dụ: ba hình thức giao hàng

Ta xây dựng một phần checkout đơn giản bằng TypeScript. Hệ thống hỗ trợ:

| Phương thức | Mã | Phí cơ bản | Sẵn sàng sau | Miễn phí khi |
| --- | --- | ---: | ---: | --- |
| Nhận tại cửa hàng | `pickup` | 0 VND | 0 ngày | Luôn miễn phí |
| Giao tiêu chuẩn | `standard` | 25.000 VND | 3 ngày | Tiền hàng từ 300.000 VND |
| Giao hỏa tốc | `express` | 50.000 VND | 1 ngày | Không áp dụng |

`leadTimeDays` ở đây là **số ngày ước tính theo quy ước của ví dụ**, không phải cam kết giao hàng hoặc phép cộng vào ngày lịch thực tế. Với `pickup`, giá trị 0 biểu diễn “có thể nhận trong ngày” theo giả định đơn giản. Hệ thống thực cần xét thời gian mở cửa, địa bàn, lịch nghỉ và SLA.

Hợp đồng đã thống nhất cho ví dụ:

1. `subtotalVnd` là số nguyên không âm, thuộc miền số nguyên an toàn của JavaScript; đơn vị là **đồng VND**.
2. `standard` được miễn phí tại **đúng 300.000 VND trở lên**, không chỉ lớn hơn ngưỡng.
3. `pickup` luôn 0 VND; `express` vẫn 50.000 VND dù tiền hàng cao.
4. Phí, nhãn và thời gian ước tính không tự thay đổi theo lượt gọi trước đó.
5. Loại phương thức không hỗ trợ phải bị từ chối ở **ranh giới nhận dữ liệu**, không âm thầm dùng giá trị mặc định.
6. Refactoring chỉ được thay **cách tổ chức mã**; phí, nhãn, ngày ước tính, ngoại lệ với subtotal và định dạng kết quả đã biết phải được giữ nguyên.

Quy ước về tiền và thời gian có thể khác khi áp dụng vào sản phẩm thật. Không nên xem các số 25.000, 50.000 hay 300.000 là chuẩn chung.

Các kiểu và helper được dùng xuyên suốt:

```ts
type ShippingMethod = "pickup" | "standard" | "express";

type ShippingQuote = Readonly<{
  method: ShippingMethod;
  feeVnd: number;
  leadTimeDays: number;
  label: string;
}>;

function requireSubtotalVnd(subtotalVnd: number): void {
  if (!Number.isSafeInteger(subtotalVnd) || subtotalVnd < 0) {
    throw new Error("INVALID_SUBTOTAL");
  }
}

function assertNever(value: never): never {
  throw new Error("UNSUPPORTED_SHIPPING_METHOD");
}

function parseShippingMethod(raw: unknown): ShippingMethod {
  if (raw === "pickup" || raw === "standard" || raw === "express") {
    return raw;
  }
  throw new Error("UNSUPPORTED_SHIPPING_METHOD");
}
```

`parseShippingMethod` xác thực dữ liệu ở runtime, ví dụ từ HTTP, message hoặc JSON. `assertNever` dùng tại những nơi phân nhánh trên **union đã hợp lệ**; nếu sau này bổ sung `"same-day"` vào type mà không xử lý trong `switch`, compiler có thể phát hiện đường gọi `assertNever` không còn nhận `never`. Đây là hai mục đích **khác nhau**: kiểm tra kiểu tại compile time và kiểm tra dữ liệu không tin cậy ở runtime.

## 3. Trước refactoring: cùng ba case xuất hiện ở nhiều hàm

Phiên bản ban đầu dùng `switch` để chọn phí, thời gian và tên hiển thị:

```ts
function shippingFeeBefore(
  method: ShippingMethod,
  subtotalVnd: number
): number {
  requireSubtotalVnd(subtotalVnd);
  switch (method) {
    case "pickup":
      return 0;
    case "standard":
      return subtotalVnd >= 300_000 ? 0 : 25_000;
    case "express":
      return 50_000;
    default:
      return assertNever(method);
  }
}

function leadTimeBefore(method: ShippingMethod): number {
  switch (method) {
    case "pickup":
      return 0;
    case "standard":
      return 3;
    case "express":
      return 1;
    default:
      return assertNever(method);
  }
}

function shippingLabelBefore(method: ShippingMethod): string {
  switch (method) {
    case "pickup":
      return "Nhận tại cửa hàng";
    case "standard":
      return "Giao tiêu chuẩn";
    case "express":
      return "Giao hỏa tốc";
    default:
      return assertNever(method);
  }
}

function quoteShippingBefore(
  method: ShippingMethod,
  subtotalVnd: number
): ShippingQuote {
  return {
    method,
    feeVnd: shippingFeeBefore(method, subtotalVnd),
    leadTimeDays: leadTimeBefore(method),
    label: shippingLabelBefore(method),
  };
}
```

Ví dụ điểm gọi:

```ts
const method = parseShippingMethod("standard");
console.log(quoteShippingBefore(method, 299_999));
// {
//   method: "standard",
//   feeVnd: 25000,
//   leadTimeDays: 3,
//   label: "Giao tiêu chuẩn"
// }

console.log(quoteShippingBefore("standard", 300_000).feeVnd);
// 0
```

**Chẩn đoán đúng:** Không có bằng chứng mã ban đầu đang trả sai giá. Nó đã kiểm tra subtotal và xử lý đủ ba case. Điều đáng xem là **cấu trúc của tri thức**: người thêm một phương thức mới phải nhớ cập nhật ba hàm. Nếu những giá trị này luôn được quy định cùng nhau trong một bảng sản phẩm, chúng đang bị phân tán.

Hãy phân biệt với trường hợp khác: nếu `shippingFeeBefore` do nhóm tài chính sở hữu, `leadTimeBefore` do hệ thống logistics độc lập cập nhật và `shippingLabelBefore` do localization quản lý, **đưa tất cả vào một bảng chung** có thể ghép các lý do thay đổi không liên quan. Cần đọc yêu cầu và trách nhiệm thực tế trước khi gom.

## 4. Phản ví dụ: ba subclass chỉ để khỏi viết `switch`

Một refactoring hấp tấp có thể tạo một lớp cơ sở, ba lớp con và một factory. Mỗi lớp con trả về một vài hằng số hoặc biểu thức ngắn:

```ts
abstract class ShippingMethodBase {
  abstract readonly method: ShippingMethod;
  abstract readonly label: string;
  abstract readonly leadTimeDays: number;
  abstract feeVnd(subtotalVnd: number): number;

  quote(subtotalVnd: number): ShippingQuote {
    return {
      method: this.method,
      feeVnd: this.feeVnd(subtotalVnd),
      leadTimeDays: this.leadTimeDays,
      label: this.label,
    };
  }
}

class PickupShipping extends ShippingMethodBase {
  readonly method = "pickup" as const;
  readonly label = "Nhận tại cửa hàng";
  readonly leadTimeDays = 0;

  feeVnd(subtotalVnd: number): number {
    requireSubtotalVnd(subtotalVnd);
    return 0;
  }
}

class StandardShipping extends ShippingMethodBase {
  readonly method = "standard" as const;
  readonly label = "Giao tiêu chuẩn";
  readonly leadTimeDays = 3;

  feeVnd(subtotalVnd: number): number {
    requireSubtotalVnd(subtotalVnd);
    return subtotalVnd >= 300_000 ? 0 : 25_000;
  }
}

class ExpressShipping extends ShippingMethodBase {
  readonly method = "express" as const;
  readonly label = "Giao hỏa tốc";
  readonly leadTimeDays = 1;

  feeVnd(subtotalVnd: number): number {
    requireSubtotalVnd(subtotalVnd);
    return 50_000;
  }
}

function createShippingObject(
  method: ShippingMethod
): ShippingMethodBase {
  switch (method) {
    case "pickup":
      return new PickupShipping();
    case "standard":
      return new StandardShipping();
    case "express":
      return new ExpressShipping();
    default:
      return assertNever(method);
  }
}
```

Phương án này có thể cho đúng **các kết quả số học**, nhưng đổi lại:

1. Ba lớp mới mang vài hằng số, một công thức ngắn và nhiều boilerplate; phần lớn không có state, identity hoặc vòng đời độc lập.
2. Cần một factory để chuyển `ShippingMethod` đầu vào thành object. **`switch` không biến mất**, nó chỉ được đẩy sang ranh giới tạo instance.
3. Khi thêm một loại giao hàng, phải thêm class, đăng ký factory, cập nhật type và test. Số file/tầng phụ thuộc tăng trong khi khác biệt thật chỉ là các giá trị cấu hình.
4. Subclass có thể override `quote` và bỏ qua những kiểm tra mong đợi của base; hợp đồng thay thế cần được bảo vệ thêm.
5. Người đọc phải mở nhiều lớp để nhìn toàn bộ bảng chính sách vốn có thể đọc trên một màn hình.

Đây **không phải bằng chứng inheritance luôn sai**. Nếu các loại vận chuyển thực sự là những thuật toán khác nhau, có phụ thuộc riêng, tự quản lý một phần vòng đời và được sử dụng qua một hợp đồng ổn định, các đối tượng Strategy hoặc subtype có thể hữu ích. Nhưng trong hợp đồng hiện tại, lập hệ thống phân cấp chỉ vì chữ `switch` làm chi phí thiết kế lớn hơn lợi ích được chứng minh.

Một tiêu chí hữu ích là **tính thay thế theo hành vi** (*Liskov Substitution Principle*): có thể dùng mọi subclass ở nơi chấp nhận `ShippingMethodBase` mà không làm yếu đi những cam kết chung như kiểm tra subtotal, kết quả không âm và định dạng hợp đồng hay không? Chữ ký giống nhau không tự bảo đảm những điều đó.

## 5. Phương án phù hợp hơn: bảng cấu hình và hàm chung

Vì khác biệt giữa `pickup`, `standard`, `express` chỉ nằm ở **các giá trị chính sách được công bố cùng nhau**, ta đưa chúng về một bảng kiểu rõ ràng, còn công thức tính giữ trong hàm chung.

```ts
type ShippingConfig = Readonly<{
  label: string;
  leadTimeDays: number;
  baseFeeVnd: number;
  freeFromSubtotalVnd: number | null;
}>;

const SHIPPING_CONFIG = {
  pickup: {
    label: "Nhận tại cửa hàng",
    leadTimeDays: 0,
    baseFeeVnd: 0,
    freeFromSubtotalVnd: null,
  },
  standard: {
    label: "Giao tiêu chuẩn",
    leadTimeDays: 3,
    baseFeeVnd: 25_000,
    freeFromSubtotalVnd: 300_000,
  },
  express: {
    label: "Giao hỏa tốc",
    leadTimeDays: 1,
    baseFeeVnd: 50_000,
    freeFromSubtotalVnd: null,
  },
} as const satisfies Record<ShippingMethod, ShippingConfig>;

function shippingConfig(method: ShippingMethod): ShippingConfig {
  return SHIPPING_CONFIG[method];
}

function shippingFeeAfter(
  method: ShippingMethod,
  subtotalVnd: number
): number {
  requireSubtotalVnd(subtotalVnd);
  const config = shippingConfig(method);

  if (
    config.freeFromSubtotalVnd !== null &&
    subtotalVnd >= config.freeFromSubtotalVnd
  ) {
    return 0;
  }
  return config.baseFeeVnd;
}

function leadTimeAfter(method: ShippingMethod): number {
  return shippingConfig(method).leadTimeDays;
}

function shippingLabelAfter(method: ShippingMethod): string {
  return shippingConfig(method).label;
}

function quoteShippingAfter(
  method: ShippingMethod,
  subtotalVnd: number
): ShippingQuote {
  return {
    method,
    feeVnd: shippingFeeAfter(method, subtotalVnd),
    leadTimeDays: leadTimeAfter(method),
    label: shippingLabelAfter(method),
  };
}
```

Ví dụ gọi:

```ts
console.log(quoteShippingAfter("standard", 299_999));
// { method: "standard", feeVnd: 25000,
//   leadTimeDays: 3, label: "Giao tiêu chuẩn" }

console.log(quoteShippingAfter("standard", 300_000).feeVnd); // 0
console.log(quoteShippingAfter("express", 900_000).feeVnd);  // 50000
console.log(quoteShippingAfter("pickup", 0).feeVnd);        // 0
```

**Ưu điểm cụ thể:**

- Một hàng của bảng chứa **các thuộc tính cùng thuộc một phương thức** và có thể được đối chiếu với bảng yêu cầu sản phẩm.
- Một hàm sở hữu chính sách “miễn phí nếu đạt ngưỡng”; không phải sao chép điều kiện vào mỗi lớp.
- `Record<ShippingMethod, ShippingConfig>` kết hợp `satisfies` giúp TypeScript kiểm tra bảng có các khóa theo union type. Nếu thêm một giá trị vào `ShippingMethod` mà quên bảng, compiler sẽ báo sai.
- Không tạo object và hierarchy cho mỗi lần tính một phí cố định.
- Giữ nguyên chữ ký các hàm `shippingFee...`, `leadTime...` và `shippingLabel...` theo một cách có thể đối chiếu với phiên bản cũ.

**Giới hạn:** `as const` và `satisfies` bảo vệ khai báo ở mức TypeScript, không làm mọi giá trị bất biến ở runtime JavaScript. Nếu bảng là tài nguyên mutable dùng chung hoặc được export để nhiều nơi sửa, cần thiết kế quyền sở hữu, cập nhật cấu hình, validate và snapshot rõ ràng. Ở ví dụ, bảng là **hằng số nội bộ của module**; không có nhu cầu chỉnh ở runtime.

### Vì sao không dùng một `if (method === "standard")` cũng được?

Hoàn toàn có thể, nếu quy tắc chỉ có một ngoại lệ dễ đọc và không bị nhân bản. Bảng không phải giải pháp tối ưu tuyệt đối. Lợi ích của bảng ở đây đến từ việc **tập trung ba thông số đang được quy định cùng nhau** và giới hạn số nơi liệt kê tất cả phương thức.

Nếu thời gian giao hàng phải lấy từ hệ thống logistics thời gian thực, còn nhãn phải dịch theo locale, ép cả hai vào bảng giá cố định sẽ sai. Khi đó tách API theo đúng nguồn dữ liệu/thời gian sống có thể tốt hơn; việc một số phương thức vẫn dùng `switch` không phải vấn đề tự thân.

## 6. Giữ `switch` khi nó thể hiện một quyết định rõ ràng

Một `switch` ở **composition root** (nơi chọn hoặc lắp ghép implementation) thường rõ ràng. Ví dụ một service dùng nhiều provider có cấu hình riêng, sau khi validate method có thể chọn một adapter:

```ts
interface ShippingGateway {
  createShipment(orderId: string): Promise<string>;
}

type ShippingGateways = Readonly<{
  standard: ShippingGateway;
  express: ShippingGateway;
}>;

function selectGateway(
  method: ShippingMethod,
  gateways: ShippingGateways
): ShippingGateway | null {
  switch (method) {
    case "pickup":
      return null; // Nhận tại cửa hàng không gọi nhà vận chuyển.
    case "standard":
      return gateways.standard;
    case "express":
      return gateways.express;
    default:
      return assertNever(method);
  }
}
```

`switch` này lựa chọn một **phụ thuộc cụ thể ở một ranh giới duy nhất**. Nó không lặp thuật toán trong ba nơi; ý nghĩa của `pickup` không có gateway được diễn đạt trực tiếp. Thay nó bằng ba subclass chỉ để loại bỏ từ khóa sẽ không tự làm luồng rõ hơn.

Một `switch` cũng hữu ích với **discriminated union**, nơi mỗi case có cấu trúc dữ liệu riêng:

```ts
type ShippingEvent =
  | { type: "shipment-created"; trackingId: string }
  | { type: "shipment-delivered"; deliveredAtMs: number }
  | { type: "pickup-ready"; storeId: string };

function eventSummary(event: ShippingEvent): string {
  switch (event.type) {
    case "shipment-created":
      return "Đã tạo vận đơn " + event.trackingId;
    case "shipment-delivered":
      return "Đã giao lúc " + event.deliveredAtMs;
    case "pickup-ready":
      return "Sẵn sàng nhận tại cửa hàng " + event.storeId;
    default:
      return assertNever(event);
  }
}
```

Trong mỗi nhánh, TypeScript thu hẹp đúng cấu trúc sự kiện. Đưa chúng vào một hierarchy chỉ để tránh một `switch` có thể làm mất khả năng nhìn toàn bộ giao thức sự kiện ở một nơi. Nếu mỗi loại sự kiện sau này có hành vi lớn, phụ thuộc khác nhau hoặc cần chạy độc lập, ta mới đánh giá lại.

## 7. Khi nào composition hoặc Strategy tạo ra giá trị thật?

Giả sử yêu cầu thay đổi: phí giao hàng không còn cố định. `standard` và `express` phải gọi API nhà vận chuyển, có cơ chế xác thực, lỗi mạng và retry ở tầng tích hợp; `pickup` vẫn không cần gửi yêu cầu đến provider. Khi ấy **biến thể không còn chỉ là vài hằng số**. Việc đặt một hợp đồng cho hành vi có thể thay thế bắt đầu có ý nghĩa.

Một thiết kế theo composition:

```ts
type Shipment = Readonly<{
  orderId: string;
  weightGrams: number;
  destinationCode: string;
}>;

interface RateQuoteStrategy {
  quoteVnd(shipment: Shipment): Promise<number>;
}

interface CourierRatePort {
  requestRateVnd(
    service: "standard" | "express",
    shipment: Shipment
  ): Promise<number>;
}

function requireShipment(shipment: Shipment): void {
  if (shipment.orderId.trim().length === 0 ||
      shipment.destinationCode.trim().length === 0 ||
      !Number.isSafeInteger(shipment.weightGrams) ||
      shipment.weightGrams <= 0) {
    throw new Error("INVALID_SHIPMENT");
  }
}

class PickupRateStrategy implements RateQuoteStrategy {
  async quoteVnd(shipment: Shipment): Promise<number> {
    requireShipment(shipment);
    return 0;
  }
}

class CourierRateStrategy implements RateQuoteStrategy {
  constructor(
    private readonly service: "standard" | "express",
    private readonly port: CourierRatePort
  ) {}

  async quoteVnd(shipment: Shipment): Promise<number> {
    requireShipment(shipment);
    const fee = await this.port.requestRateVnd(this.service, shipment);
    if (!Number.isSafeInteger(fee) || fee < 0) {
      throw new Error("INVALID_PROVIDER_RATE");
    }
    return fee;
  }
}

function chooseRateStrategy(
  method: ShippingMethod,
  courier: CourierRatePort
): RateQuoteStrategy {
  switch (method) {
    case "pickup":
      return new PickupRateStrategy();
    case "standard":
      return new CourierRateStrategy("standard", courier);
    case "express":
      return new CourierRateStrategy("express", courier);
    default:
      return assertNever(method);
  }
}
```

**Phần có giá trị ở đây không phải việc mất một `switch`:** một `switch` ở điểm chọn chiến lược vẫn có mặt. Giá trị là luồng gọi mạng được giới hạn trong `CourierRatePort`, hợp đồng tính phí có thể test bằng fake port và `pickup` không cần phụ thuộc vào API bên ngoài. Nếu quy tắc nghiệp vụ phát sinh khác biệt thật giữa standard và express, hai Strategy riêng có thể hợp lý; hiện tại ta **chưa** tạo hai lớp con chỉ khác một tham số `service`.

Ví dụ này là **tình huống yêu cầu mới**, không phải refactoring bảo toàn hành vi của ví dụ phí cố định ở phần trước. Thay phí 25.000/50.000 bằng kết quả của provider là thay đổi nghiệp vụ và tích hợp cần test riêng. Không lấy mã Strategy ở đây thay vào checkout cũ rồi tuyên bố các kết quả tương đương.

### Vì sao dùng interface không đồng nghĩa phải dùng inheritance?

Một implementation có thể **thỏa interface** mà không kế thừa mã từ lớp cha. `PickupRateStrategy` và `CourierRateStrategy` ở trên có chung hợp đồng `RateQuoteStrategy`, nhưng không cần tạo `AbstractRateCalculator` chứa state `protected` hoặc chuỗi override. Đây là polymorphism qua interface và composition.

**Inheritance** chỉ nên cân nhắc khi có một quan hệ is-a hữu ích và một khung thuật toán ổn định có các điểm mở rộng được thiết kế cẩn thận; chẳng hạn một quy trình chuẩn được yêu cầu giữ thứ tự và các subtype chỉ thay đúng một bước có hợp đồng rõ. Ngay cả khi đó, Template Method vẫn phải được so sánh với việc truyền Strategy hoặc function vào một service điều phối.

```mermaid
flowchart TD
    A["Loại giao hàng đã validate"] --> B{"Biến thể thuộc loại nào?"}
    B -- "Giá trị cố định / config" --> C["Bảng cấu hình + hàm"]
    B -- "Một quyết định nhỏ" --> D["switch/if với exhaustive check"]
    B -- "Thuật toán hoặc I/O thay thế" --> E["Composition + Strategy/port"]
    B -- "Khung thuật toán ổn định, is-a thật" --> F["Cân nhắc inheritance/Template Method"]
    E --> G["Chọn implementation tại composition root"]
    F --> H["Kiểm tra hợp đồng subtype và override"]
```

Sơ đồ là công cụ gợi mở, không phải luật thiết kế. Có hệ thống vừa dùng bảng dữ liệu cho thuộc tính tĩnh, vừa dùng Strategy cho cách tính phí động, và một `switch` nhỏ ở điểm chọn provider. Các lựa chọn bổ sung cho nhau nếu trách nhiệm được tách rõ.

## 8. So sánh các kỹ thuật trước khi refactor

| Kỹ thuật | Khi phù hợp | Lợi ích | Rủi ro khi áp dụng sai |
| --- | --- | --- | --- |
| **Giữ `switch`/`if`** | Tập case nhỏ, một nơi ra quyết định, dễ đọc | Trực tiếp, ít abstraction, dễ debug | Nếu sao chép ở nhiều nơi, thêm biến thể dễ bỏ sót |
| **Extract Function** | Một predicate/công thức giống nhau ở nhiều nơi | Tập trung đúng một tri thức | Dùng chung nhầm hai chính sách chỉ tình cờ giống |
| **Bảng `Record` / lookup** | Case khác nhau chủ yếu ở tham số cố định | Một danh sách cấu hình, exhaustiveness kiểu, ít lớp | Biến thành bảng khổng lồ chứa logic không cùng owner |
| **Discriminated union + `switch`** | Các sự kiện/trạng thái hữu hạn có payload khác | Narrowing và kiểm tra tất cả case | Không thay validation runtime; có thể thành function quá dài |
| **Composition / Strategy** | Thuật toán khác, cần thay runtime hoặc tích hợp riêng | Tách dependency, test bằng fake, thay implementation | Nhiều interface/lớp rỗng cho logic quá nhỏ |
| **Inheritance / Template Method** | Có is-a thật, khung xử lý ổn định, hook giới hạn | Tái dùng trình tự bắt buộc | Fragile base class, phá LSP, mở rộng khó và phụ thuộc sâu |
| **State machine** | Chuyển trạng thái hợp lệ là nghiệp vụ cốt lõi | Quy tắc chuyển pha rõ ràng | Quá mức nếu chỉ chọn một nhãn từ enum |

**Hai phép kiểm tra cần tách:** (1) Những biến thể có **cùng lý do thay đổi** không? (2) Chúng có **hành vi thật sự khác nhau** hay chỉ mang những giá trị khác nhau? “Có cùng lý do thay đổi” giúp chọn nơi tập trung quy tắc. “Hành vi khác nhau” giúp chọn giữa bảng dữ liệu và những đối tượng thực thi có trách nhiệm riêng.

Một bảng cũng có thể chứa callback function theo từng key. Tuy nhiên, nếu callback lớn, mang nhiều dependency, state hay async side effect, đưa tất cả vào một object literal sẽ làm ranh giới test và ownership mờ đi. Lúc đó dùng Strategy hoặc module hàm riêng có thể rõ ràng hơn. Đừng xem **số từ khóa `switch` bằng 0** là mục tiêu cuối cùng.

## 9. Characterization test: chứng minh kết quả không đổi

Với code smell liên quan nhiều case, bộ test phải đối chiếu **tất cả biến thể hiện có**, ngưỡng phí và lỗi dữ liệu. Một cách là tạo một contract chung cho hàm trước và sau, rồi chạy các kịch bản như nhau:

```ts
import { describe, expect, it } from "vitest";

type ShippingFunctions = Readonly<{
  fee: (method: ShippingMethod, subtotalVnd: number) => number;
  days: (method: ShippingMethod) => number;
  label: (method: ShippingMethod) => string;
  quote: (method: ShippingMethod, subtotalVnd: number) => ShippingQuote;
}>;

const variants: Array<{ name: string; api: ShippingFunctions }> = [
  {
    name: "trước: nhiều switch",
    api: {
      fee: shippingFeeBefore,
      days: leadTimeBefore,
      label: shippingLabelBefore,
      quote: quoteShippingBefore,
    },
  },
  {
    name: "sau: bảng chính sách",
    api: {
      fee: shippingFeeAfter,
      days: leadTimeAfter,
      label: shippingLabelAfter,
      quote: quoteShippingAfter,
    },
  },
];

const expectedMethods: Array<{
  method: ShippingMethod;
  subtotalVnd: number;
  feeVnd: number;
  leadTimeDays: number;
  label: string;
}> = [
  {
    method: "pickup",
    subtotalVnd: 0,
    feeVnd: 0,
    leadTimeDays: 0,
    label: "Nhận tại cửa hàng",
  },
  {
    method: "standard",
    subtotalVnd: 299_999,
    feeVnd: 25_000,
    leadTimeDays: 3,
    label: "Giao tiêu chuẩn",
  },
  {
    method: "standard",
    subtotalVnd: 300_000,
    feeVnd: 0,
    leadTimeDays: 3,
    label: "Giao tiêu chuẩn",
  },
  {
    method: "express",
    subtotalVnd: 900_000,
    feeVnd: 50_000,
    leadTimeDays: 1,
    label: "Giao hỏa tốc",
  },
];

for (const variant of variants) {
  describe(variant.name, () => {
    for (const expected of expectedMethods) {
      it(
        expected.method + " / " + expected.subtotalVnd,
        () => {
          const { method, subtotalVnd, feeVnd, leadTimeDays, label } =
            expected;
          expect(variant.api.fee(method, subtotalVnd)).toBe(feeVnd);
          expect(variant.api.days(method)).toBe(leadTimeDays);
          expect(variant.api.label(method)).toBe(label);
          expect(variant.api.quote(method, subtotalVnd)).toEqual({
            method, feeVnd, leadTimeDays, label,
          });
        }
      );
    }

    it("không chấp nhận subtotal âm, thập phân hoặc NaN", () => {
      for (const invalid of [-1, 0.5, NaN, Infinity]) {
        expect(() => variant.api.fee("standard", invalid))
          .toThrow("INVALID_SUBTOTAL");
        expect(() => variant.api.quote("express", invalid))
          .toThrow("INVALID_SUBTOTAL");
      }
    });

    it("pickup vẫn miễn phí ở ngưỡng cao", () => {
      expect(variant.api.fee("pickup", 800_000)).toBe(0);
    });

    it("express không tự miễn phí dù subtotal cao", () => {
      expect(variant.api.fee("express", 800_000)).toBe(50_000);
    });
  });
}
```

Các kỳ vọng là **giá trị độc lập theo đặc tả**, không chỉ so sánh đầu ra trước/sau. Bởi vì hai cách cài đặt có thể cùng mang một bug, test cần khẳng định trước rằng `standard` dưới 300.000 có phí 25.000, tại đúng 300.000 miễn phí, còn `express` luôn thu 50.000 trong phạm vi ví dụ.

### Test việc kiểm tra đầu vào ở runtime

```ts
describe("ranh giới nhận shipping method", () => {
  it("chỉ nhận ba giá trị hợp lệ", () => {
    expect(parseShippingMethod("pickup")).toBe("pickup");
    expect(parseShippingMethod("standard")).toBe("standard");
    expect(parseShippingMethod("express")).toBe("express");
  });

  it("từ chối phương thức không hỗ trợ", () => {
    for (const raw of ["overnight", "", null, 42, {}]) {
      expect(() => parseShippingMethod(raw))
        .toThrow("UNSUPPORTED_SHIPPING_METHOD");
    }
  });
});
```

Đây là điểm dễ bị bỏ sót khi chuyển sang bảng tra cứu: nếu bỏ bước parse và dùng `SHIPPING_CONFIG[raw as ShippingMethod]` với dữ liệu JSON, giá trị chưa hỗ trợ có thể dẫn đến `undefined` rồi lỗi truy cập property không chủ đích. Type assertions không phải là validation. Bảo vệ **ranh giới dữ liệu** và **exhaustiveness của code** là hai công việc bổ sung cho nhau.

### Test khi thêm biến thể mới

Ví dụ tương lai thêm `"same-day"`. Không nên viết test duy nhất “factory tạo được lớp mới”. Cần xác nhận phí, thời gian, nhãn, lỗi, dữ liệu hợp lệ và những tích hợp liên quan của phương thức mới. `satisfies Record<ShippingMethod, ShippingConfig>` là hàng rào compile time cho bảng; `assertNever` là hàng rào exhaustive cho `switch`; **cả hai không thay thế kiểm thử nghiệp vụ**.

Nếu checkout thật có JSON, DB, cache, cổng vận chuyển hoặc locale, phải bổ sung contract/integration tests tương ứng. Bộ test minh họa ở đây chỉ kiểm tra hàm thuần; không chứng minh toàn bộ hệ thống chạy đúng trong mọi tình huống.

## 10. Quy trình chọn refactoring theo bằng chứng

Khi một công cụ phân tích hoặc reviewer chỉ ra nhiều `switch` trên cùng một trường, có thể đi theo quy trình sau:

1. **Tìm toàn bộ vị trí rẽ nhánh.** Liệt kê các hàm/class sử dụng loại giá trị đang xét; xác định nơi nhận dữ liệu từ bên ngoài, nơi tính toán, nơi điều phối và nơi hiển thị.
2. **Lập bảng case theo hành vi.** Với từng phương thức, ghi kết quả và phụ thuộc của mỗi nhánh. Đừng bỏ qua giá trị `null`, dữ liệu không hỗ trợ, trạng thái mặc định và kết quả lỗi.
3. **Phân tích lý do thay đổi.** Các nhánh có được sửa theo **cùng một quyết định sản phẩm** không? Lịch sử commit, sự cố và hợp đồng của từng nhóm là bằng chứng; số lần xuất hiện `switch` chỉ là tín hiệu ban đầu.
4. **Tách dữ liệu khỏi hành vi.** Những case nào chỉ khác hằng số, nhãn, cấu hình? Những case nào có phép toán, I/O, state hoặc quy trình xử lý riêng?
5. **Đánh giá thay đổi nhỏ nhất đủ dùng.** Một `switch` tập trung, Extract Function hay bảng `Record` có giải quyết được không? Nếu có, không cần hierarchy. Nếu thuật toán/port phải thay thế độc lập, thử composition/Strategy; inheritance chỉ là một phương án khi thực sự có hợp đồng subtype ổn định.
6. **Chốt hợp đồng cần giữ.** Ghi lại API, phí, đơn vị, ngưỡng, nhãn, giá trị thời gian, thứ tự validation và cách báo lỗi. Xác định rõ đâu là sửa cấu trúc, đâu là thay đổi chính sách.
7. **Viết characterization tests.** Với mã chưa có test, tạo các ca đại diện cho mọi case, biên và lỗi. Nếu thực tế có hành vi khác nhau theo tenant, cần test riêng cho những nhóm được hỗ trợ.
8. **Di chuyển và loại bỏ bản sao.** Tập trung quy tắc ở ranh giới mới, chuyển lần lượt caller, kiểm tra public API và DI, rồi xóa `switch`/helper cũ đã không còn nhiệm vụ. Không để bảng cấu hình và subclass cùng chứa hai bản chính sách có thể lệch.
9. **Xác minh hệ thống đúng phạm vi.** Chạy các test/unit/integration phù hợp khi triển khai vào dự án; xem nơi gọi động, input parser, persistence, serialization, provider và cập nhật cấu hình.
10. **Đánh giá kết quả sau refactor.** Thêm một phương thức mới cần sửa ở đâu? Người đọc có nhìn thấy đủ policy, biết owner và hiểu luồng mà không phải mở hàng loạt class không? Số nơi sửa cùng một quy tắc, số bug do thiếu case và chi phí test có giảm không?

### Nhận diện hai loại thay đổi khi thêm một case

Giả sử sản phẩm thêm `"same-day"` và quy định một mức phí cố định. Với mô hình **bảng cấu hình**, cần mở rộng union type, cập nhật parser, thêm cấu hình, test và những điểm tích hợp thật sự có liên quan. Đây là thay đổi được giới hạn theo trách nhiệm, nhưng không có nghĩa “chỉ sửa một dòng”: API, hiển thị và đầu vào vẫn có hợp đồng riêng.

Nếu `"same-day"` cần thuật toán định giá theo GPS và trạng thái tài xế, việc thêm một hàng chứa các hằng số không đủ. Có thể thiết kế Strategy và port cho định giá động, cùng các ranh giới xác thực/timeout. Không nên nhồi callback và kết nối mạng vào bảng tĩnh chỉ để giữ một lời hứa hình thức là “không tạo class mới”.

### Chỉ số giúp định hướng, không tự quyết định giải pháp

| Tín hiệu | Điều có thể suy ra | Điều chưa thể kết luận |
| --- | --- | --- |
| Số lượng `switch` lặp theo cùng enum | Có thể có tri thức rải rác | Mọi nhánh đều cùng trách nhiệm |
| Số module phải sửa khi thêm case | Có nguy cơ Shotgun Surgery | Đổi sang inheritance chắc chắn giảm số module |
| Nhiều subclass có 1–3 dòng getter | Có thể đang dùng class chỉ để bọc dữ liệu | Mọi lớp nhỏ đều vô ích |
| Nhiều điều kiện theo `method` trong một superclass | Có thể biến thể chưa được cô lập | Mọi `if` trong base đều sai |
| Test chỉ thay object factory giữa các case | Có thể có hợp đồng đa hình thật | Có đủ giá trị để chấp nhận hierarchy |
| Nhiều nơi nhận sai mã loại từ JSON | Ranh giới runtime validation có vấn đề | Đổi `switch` thành bảng sẽ tự khắc phục |
| Kết quả policy khác nhau giữa các module | Có thể có Duplicate Code phân kỳ | Tất cả đều phải dùng một owner chung |

## 11. Những cách “loại bỏ điều kiện” dễ tạo vấn đề mới

### 11.1. Một lớp con cho mỗi giá trị enum

Nếu mỗi subclass chỉ trả phí, ngày và nhãn cố định, những lớp đó chủ yếu biểu diễn **dữ liệu dưới dạng mã nguồn**. Khi yêu cầu đổi một mức phí, việc đi qua factory, lớp cha và nhiều file không tạo giá trị rõ ràng. Một cấu trúc bảng thường minh bạch hơn.

### 11.2. Dời `switch` từ service sang factory rồi tuyên bố đã hết mùi mã

Việc giữ một `switch` ở factory **không phải lỗi**. Nhưng chỉ di chuyển nhánh mà không thay đổi quyền sở hữu quy tắc, số nơi cần sửa hoặc mức dễ hiểu thì không chứng minh refactoring có tác dụng. Hãy đánh giá luồng dữ liệu và trách nhiệm, không chỉ đếm từ khóa.

### 11.3. Dùng subclass để biểu diễn hai chiều thay đổi độc lập

Nếu có ba phương thức giao hàng và ba vùng giá, việc tạo `PickupNorth`, `PickupSouth`, `ExpressNorth`... có thể dẫn tới bùng nổ tổ hợp. Các chiều **method**, **region**, **customerTier** có thể thuộc các chính sách hoặc cấu hình độc lập. Composition hoặc bảng dữ liệu nhiều chiều đôi khi phù hợp hơn thừa kế mọi tổ hợp.

### 11.4. Đổi `switch` thành chuỗi hàm nhưng vẫn lặp mọi case

```ts
function isPickup(method: ShippingMethod): boolean {
  return method === "pickup";
}

function isExpress(method: ShippingMethod): boolean {
  return method === "express";
}

function isStandard(method: ShippingMethod): boolean {
  return method === "standard";
}
```

Đây chỉ là ví dụ minh họa. Nếu mọi caller vẫn gọi liên tiếp ba predicate để quyết định một chính sách, tri thức về toàn bộ bộ biến thể **vẫn phân tán**. Một vài predicate có tên có ích cho điều kiện đơn lẻ, nhưng đừng coi việc thay từ khóa bằng hàm wrapper là đã giải quyết Repeated Conditionals.

### 11.5. Một `default` “an toàn” âm thầm nuốt loại mới

```ts
// Cách nguy hiểm nếu hợp đồng không cho fallback:
function unsafeFee(method: string): number {
  switch (method) {
    case "pickup":
      return 0;
    case "standard":
      return 25_000;
    default:
      return 0; // "express" hoặc mã lạ bị coi như miễn phí.
  }
}
```

`default` không luôn sai. Nó hợp lý nếu hệ thống **thật sự có chính sách fallback** được xác nhận. Nhưng với phí giao hàng của bài, loại lạ phải bị từ chối, không thể mặc định miễn phí. Dùng union type, `assertNever` và parser runtime giúp phát hiện trường hợp thiếu. Lỗi “không có phí” ở ví dụ này chỉ là kết quả của một chính sách mặc định sai, không phải đặc tính vốn có của `switch`.

### 11.6. Nhồi mọi callback vào một bảng khổng lồ

Bảng là một lựa chọn tốt cho **dữ liệu tương đối ổn định**. Nếu mỗi dòng bắt đầu chứa permission checks, gọi API ngoài, retry, đọc database và xử lý hàng chục trạng thái, tính dễ đọc và test độc lập sẽ giảm. Khi hành vi trở nên phức tạp, module hàm chuyên trách hoặc Strategy tách phụ thuộc có thể có ích hơn.

### 11.7. Một superclass phải biết mọi subclass

Nếu base chứa `if (this instanceof ExpressShipping)` hoặc kiểm tra `this.method` liên tục để quyết định quy trình, nhiều khác biệt chưa được đặt đúng nơi. Nhánh điều kiện chỉ di chuyển từ lớp ngoài vào lớp cha, thường khiến base phình to. Nên xác định phần chung và biến thiên thực sự; đừng cố dùng inheritance nếu hợp đồng không ổn định.

### 11.8. Chia sẻ nhầm hai chính sách giống cú pháp

Một `switch` về giá giao hàng và một `switch` về loại thông báo vận hành có thể cùng chứa tên `"express"` nhưng không cùng nghĩa. Gom vì tên case trùng nhau có thể tạo coupling giữa hai miền. Chỉ hợp nhất khi đã chứng minh cùng tri thức, cùng nguồn sự thật và cùng lý do thay đổi.

### 11.9. Xóa điều kiện nhưng bỏ ranh giới dữ liệu

Bảng `SHIPPING_CONFIG` nhận `ShippingMethod` đã hợp lệ **theo type**. Nếu HTTP route nhận chuỗi bất kỳ và dùng `as ShippingMethod`, TypeScript sẽ không kiểm tra nội dung runtime; lỗi có thể thành `Cannot read properties of undefined` thay vì `UNSUPPORTED_SHIPPING_METHOD`. Refactoring không được bỏ parse/validation vốn có.

### 11.10. Thêm hierarchy để “dễ test” nhưng test chỉ kiểm getter

Nếu test cho từng subclass chỉ xác nhận `label === "Giao hỏa tốc"` và `leadTimeDays === 1`, bạn đang kiểm **dữ liệu cấu hình** qua nhiều file. Một test bảng dễ đối chiếu hơn. Nếu subclass chứa thuật toán thật, test contract chung và test biến thể mới có ý nghĩa: hãy để **hành vi** quyết định mức trừu tượng.

## 12. Bài tập lựa chọn thiết kế

**Tình huống A — chỉ khác hằng số.** Hệ thống có năm mức độ ưu tiên với năm nhãn, màu hiển thị và thời gian xử lý mặc định; hiện có ba `switch` giống nhau. Một developer đề xuất `PriorityBase` và năm subclass. Bạn sẽ hỏi gì?

Gợi ý: các giá trị có cùng owner và lý do thay đổi không? Nếu chỉ là dữ liệu cấu hình, một bảng có kiểm tra đủ khóa sẽ đơn giản hơn. Nếu thời gian phụ thuộc tải hệ thống hoặc vùng, có thể phải tách chính sách động khỏi nhãn hiển thị.

**Tình huống B — một `switch` trong reducer.** UI xử lý ba event `started`, `succeeded`, `failed` trong một reducer duy nhất. Mỗi case tạo một state mới hợp lệ. Có phải Repeated Conditionals không?

Gợi ý: chưa. Một `switch` tập trung các biến thể ở đúng ranh giới có thể giúp theo dõi state machine. Đánh giá bằng hợp đồng, exhaustive check và test chuyển trạng thái, không bằng số case.

**Tình huống C — provider thực sự khác nhau.** Thanh toán bằng thẻ cần kết nối cổng thẻ; chuyển khoản cần đối soát bank webhook; ví điện tử dùng SDK riêng. Cả ba đang nằm trong một `switch` dài ở checkout service. Giải pháp gì hợp lý?

Gợi ý: có thể cân nhắc interface `PaymentMethodHandler` và implementation có dependency riêng, được chọn tại composition root. Nhưng còn phải kiểm tra idempotency, xác thực, lỗi và transaction. Đây là bài toán có hành vi khác nhau thật, không chỉ ba hằng số.

**Tình huống D — base class có nhiều `instanceof`.** Nhóm đã tạo `ShippingMethodBase` và subclass, nhưng mỗi lần thêm method mới base vẫn phải thêm `if (this instanceof ...)`. Điều này nói lên điều gì?

Gợi ý: subclass chưa thực sự sở hữu biến thể hoặc base đang biết chi tiết quá nhiều. Có thể chuyển hành vi về đúng subtype nếu is-a là hợp lệ, hoặc bỏ phân cấp để dùng bảng và service nhỏ. Cần đọc trách nhiệm trước khi áp dụng Move Method.

**Tình huống E — thêm phương thức mới bị bỏ sót.** Sau khi thêm `"same-day"`, frontend có nhãn nhưng checkout tính phí 0 vì một `default` không được cập nhật. Cần có các lớp kiểm soát nào?

Gợi ý: parser runtime cho giá trị mới, kiểu union và exhaustive table/switch, characterization tests cho phí/nhãn/lead time, review các đường tích hợp. Nếu chính sách không cho miễn phí, không dùng default 0.

**Tình huống F — hai chiều biến thiên.** Giá giao hàng phụ thuộc `method` và `region`. Team muốn class cho mỗi tổ hợp. Rủi ro chính là gì?

Gợi ý: bùng nổ số lớp, nhiều logic trùng và khó thay độc lập theo từng chiều. Cân nhắc dữ liệu cấu hình, Strategy cho một chiều có thuật toán thật, hoặc hai policy phối hợp có hợp đồng rõ. Không phải mọi ma trận đều phải là một hierarchy.

**Tình huống G — tăng tốc bằng cache.** Một developer muốn giữ singleton `ShippingMethodBase` mutable để cache phí theo subtotal, nhưng giá thay đổi theo chương trình khuyến mãi và tenant. Có nên mặc định chia sẻ singleton không?

Gợi ý: không. Cần xét cache key, vòng đời cấu hình, invalidation, tenant isolation và khả năng cập nhật đồng thời. Tạo đối tượng chiến lược không tự giải quyết cache; bảng tĩnh cũng không tự mô hình hóa giá động.

**Tình huống H — một switch dài nhưng một owner.** Một parser đọc 15 mã thông điệp từ thiết bị, mỗi case có payload khác nhau và thuộc cùng một protocol version. Đã có bộ test đầy đủ và mọi chỉnh sửa giao thức được thực hiện tại parser. Có cần tạo 15 subclass không?

Gợi ý: không mặc định. Một parser có `switch` exhaustive, helper cho từng cấu trúc và validation phù hợp có thể dễ kiểm tra hơn. Khi các thuật toán độc lập thật hoặc cần plugin, mới cân nhắc các handler/module thay thế.

## 13. Checklist review trước khi tạo hierarchy

- Có chứng cứ **nhiều điều kiện đang lặp cùng tri thức** hay chỉ là một `switch` rõ ràng ở đúng ranh giới?
- Những case khác nhau bởi **giá trị cấu hình** hay **hành vi, phụ thuộc và vòng đời** thật sự?
- Các trường dữ liệu có cùng owner và cùng lý do thay đổi để đặt vào một bảng không?
- Một hàm thuần, bảng `Record` hoặc một `switch` exhaustive có giải quyết đủ vấn đề không?
- Nếu đề xuất inheritance, quan hệ **is-a** có ý nghĩa không, subclass có giữ tiền/hậu điều kiện và hành vi của base không?
- Nếu dùng Strategy/composition, interface có trách nhiệm đủ nhỏ, dependency có được tách và việc chọn implementation có ở một nơi rõ không?
- Có chỗ nào vẫn nhân bản danh sách case hoặc kiểm `instanceof` trên mọi lớp con không?
- Input từ JSON/HTTP đã được **validate runtime** trước khi truy cập bảng hoặc gọi Strategy chưa?
- Test đã bảo vệ tất cả phương thức, ngưỡng, trường hợp lỗi và đặc điểm trả về trước/sau chưa?
- Việc thêm một biến thể có cần sửa tại những nơi **thực sự chịu trách nhiệm**, hay vẫn phải cập nhật hàng loạt file forwarding?
- Cấu trúc mới có đơn giản hơn với người đọc, test và maintain không, hay chỉ giảm số từ khóa `switch`?

**Điểm cần nhớ:** Repeated Conditionals đáng quan tâm vì **sự phân tán của quyết định nghiệp vụ**, không phải vì JavaScript hoặc TypeScript có câu lệnh `switch`. Khi biến thể chủ yếu khác dữ liệu, bảng cấu hình và hàm chung thường đủ. Khi có các thuật toán, state hoặc cổng tích hợp khác nhau thật sự, composition và Strategy có thể cô lập trách nhiệm tốt hơn; inheritance chỉ nên được chọn với hợp đồng subtype hợp lệ và lợi ích cụ thể. Hãy kiểm chứng hành vi rồi mới xóa các nhánh thừa, thay vì xây cả một phân cấp chỉ để tránh nhìn thấy từ khóa `switch`.
