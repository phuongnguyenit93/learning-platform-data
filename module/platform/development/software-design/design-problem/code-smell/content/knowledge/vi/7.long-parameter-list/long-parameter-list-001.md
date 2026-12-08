# Nhận diện danh sách tham số dài (Long Parameter List) và khó sử dụng

Một lời gọi như `calculateCheckoutTotal(600_000, "gold", 10, "city", true, false, 8, 25_000, 500_000)` có thể chạy đúng nhưng buộc người đọc phải nhớ ý nghĩa của chín đối số. Giá trị `true` thứ nhất làm gì? Số `8` là phần trăm thuế hay phí? Hai số tiền cuối có thể đổi chỗ mà trình biên dịch vẫn chấp nhận không? Khi cần thêm một lựa chọn mới, bao nhiêu caller và test phải được sửa?

Đó là những câu hỏi cốt lõi khi nhận diện **Long Parameter List** (danh sách tham số dài). Trong chương **Danh sách tham số dài** thuộc mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, chúng ta dùng dấu hiệu này để tìm rủi ro về khả năng hiểu, sử dụng và bảo trì API. Giống *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* hay *Shotgun Surgery*, đây là **code smell cần điều tra bằng ngữ cảnh, test và bằng chứng**; không phải quy tắc “hễ hơn một số lượng tham số nhất định thì phải sửa”.

Sau bài học, người học có thể xác định khi nào danh sách tham số thực sự gây khó sử dụng, tìm lỗi tiềm ẩn ở vị trí và kiểu dữ liệu, đọc caller để kiểm chứng, và chọn bước refactoring phù hợp như **Introduce Parameter Object**, **Preserve Whole Object**, hoặc loại bỏ tham số suy ra được mà không thay đổi hành vi nghiệp vụ một cách vô thức.

## 1. Long Parameter List là gì?

Long Parameter List là dấu hiệu một hàm/method nhận **nhiều tham số đến mức người gọi hoặc người bảo trì khó hiểu và sử dụng chúng một cách chính xác**. Vấn đề quan trọng nhất là **độ phức tạp của hợp đồng**, không phải một ngưỡng đếm cứng.

Ví dụ:

```ts
function searchOrders(
  customerId: string,
  status: string,
  createdAfter: Date | undefined,
  createdBefore: Date | undefined,
  page: number,
  pageSize: number,
  includeArchived: boolean,
  sortDescending: boolean
): Promise<Order[]> {
  // ...
}
```

Danh sách trên khiến người đọc phải:

1. Nhớ **thứ tự** của tám đối số và vị trí có thể truyền `undefined`.
2. Phân biệt hai cờ `boolean` khi chúng nằm cạnh nhau.
3. Hiểu quan hệ giữa `createdAfter` và `createdBefore`, `page` và `pageSize`.
4. Tìm nơi bảo đảm `createdAfter <= createdBefore`, `page >= 1`, `pageSize > 0`.
5. Sửa nhiều lời gọi nếu API phải thêm một điều kiện lọc.

Không phải mọi API tám tham số đều sai. Một hàm nội bộ xử lý một bản ghi có thứ tự trường cố định và được công cụ sinh code có thể vẫn rõ ràng. Ngược lại, một hàm chỉ có ba số `transfer(amount, fromAccountId, toAccountId)` vẫn có rủi ro nghiêm trọng nếu hai ID bị đảo mà không có lớp kiểm tra.

### Ba loại độ dài cần phân biệt

| Khía cạnh | Dấu hiệu | Hệ quả |
| --- | --- | --- |
| **Số lượng** | Nhiều tham số phải đọc cùng lúc | Caller cần ghi nhớ nhiều thông tin để gọi đúng. |
| **Độ khó phân biệt** | Nhiều `string`, `number`, `boolean` liền nhau | Truyền nhầm vị trí có thể vẫn biên dịch và chỉ lộ lỗi khi chạy. |
| **Độ phức tạp quan hệ** | Tham số phụ thuộc nhau, có nhóm bắt buộc đi kèm hoặc loại trừ nhau | Có thể tạo các tổ hợp không hợp lệ, khó kiểm tra và khó mở rộng. |

Một API có nhiều tham số nhưng tự mô tả rõ, ổn định và được dùng trong một vùng hẹp có thể ít rủi ro hơn API ít tham số nhưng chứa cờ khó hiểu và hợp đồng mơ hồ.

## 2. Nhìn vào lời gọi: dấu hiệu khó sử dụng

**Chữ ký hàm** chỉ cho thấy danh sách tham số; **caller** mới cho thấy người dùng API phải vất vả đến đâu. Hãy đánh giá cả hai.

### 2.1. Boolean blindness: không biết `true` và `false` có nghĩa gì

```ts
exportReport(reportId, true, false, true);
```

Không có tên tham số đi kèm, người đọc khó biết các cờ tương ứng với `includeDrafts`, `compress` hay `sendEmail`. Một lỗi đảo cờ cũng khó phát hiện qua review:

```ts
exportReport(reportId, false, true, true);
```

*Boolean blindness* không phụ thuộc danh sách phải rất dài: chỉ hai cờ ở một hàm được dùng rộng cũng có thể đủ gây nhầm. Ngược lại, `setEnabled(true)` có một mục đích rõ ràng, nên không có lý do tự động đổi nó thành một đối tượng cấu hình.

### 2.2. Nhiều tham số cùng kiểu có thể đảo vị trí

```ts
function moveFunds(amountVnd: number, fromAccountId: string, toAccountId: string) {
  // ...
}

moveFunds(100_000, "A-01", "A-02");
moveFunds(100_000, "A-02", "A-01"); // Vẫn hợp lệ về kiểu, nhưng ngược chiều.
```

Một lỗi kiểu này có thể được ngăn thêm bằng **kiểu dữ liệu phân biệt vai trò**, đối tượng tham số có tên trường hoặc kiểm tra nghiệp vụ. Đổi vị trí tham số là nguy cơ do **ngữ nghĩa giống nhau về kiểu**, không đơn thuần do số lượng nhiều.

### 2.3. “Magic values” và đơn vị không rõ ràng

```ts
scheduleJob(jobId, 30, 5, 1, true);
```

`30` là giây hay phút? `5` là số lần thử hay độ ưu tiên? Tham số không có tên rõ tại caller khiến việc đọc code phụ thuộc vào IDE hoặc tài liệu. Nếu đơn vị có ảnh hưởng lớn, tên trường như `timeoutMs` và `retryCount` cùng type phù hợp sẽ bảo vệ tốt hơn một dãy số cùng kiểu.

### 2.4. Giá trị `null` và `undefined` như “miếng đệm” vị trí

```ts
searchOrders("cus-01", "paid", undefined, undefined, 1, 20, false, true);
```

Hai `undefined` ở giữa chỉ nhằm nhảy qua điều kiện không dùng. Nếu caller liên tục phải điền giá trị giả, API đang phơi bày quá nhiều tùy chọn vào danh sách vị trí. Tuy nhiên, việc chuyển sang tùy chọn optional không được làm mất phân biệt giữa **không cung cấp**, **cung cấp rỗng** và **cung cấp giá trị rõ ràng** nếu đó là một phần hợp đồng.

### 2.5. Nhóm tham số luôn xuất hiện cùng nhau

Nếu nhiều hàm đều nhận `street`, `city`, `postalCode`, `country` và luôn truyền cùng nhau, đó có thể là **Data Clumps**: một nhóm dữ liệu có ý nghĩa nghiệp vụ như `Address` chưa được mô hình hóa. Nhưng hai trường cùng xuất hiện vài lần chưa đủ để kết luận phải tạo class; cần xem chúng có **bất biến, vòng đời và mục đích chung** hay không.

## 3. Ca ví dụ: tính tiền checkout với chín tham số

Xét một hệ thống bán hàng cần tính tiền đặt hàng. Quy tắc giả định để chúng ta kiểm tra được:

- Tổng tiền hàng đã được tính sẵn, biểu diễn bằng số nguyên VND.
- Hội viên `gold` giảm 5% trên tổng tiền hàng; mã giảm giá giảm `couponPercent` phần trăm trên số tiền **sau giảm hội viên**. Mỗi mức giảm làm tròn xuống đến đồng.
- Nếu tiền sau giảm đạt ngưỡng miễn phí giao hàng, phí nền bằng 0; ngược lại giao trong thành phố là 25.000đ, vùng xa là 45.000đ.
- Giao nhanh luôn cộng **20.000đ phụ phí**, kể cả khi được miễn phí nền. Gói quà cộng 10.000đ.
- Thuế được tính trên tiền sau giảm **cộng phí giao hàng và phí gói quà**, làm tròn xuống. Sau thuế mới trừ tín dụng cửa hàng; tổng phải trả không âm.
- Đầu vào đã được kiểm tra tại ranh giới hệ thống: các số tiền và phần trăm hợp lệ, phép toán trong miền số nguyên an toàn.

### 3.1. Cách viết với danh sách tham số dài

```ts
type CustomerTier = "regular" | "gold";
type DeliveryZone = "city" | "remote";

function calculateCheckoutTotalVnd(
  subtotalVnd: number,
  customerTier: CustomerTier,
  couponPercent: number,
  deliveryZone: DeliveryZone,
  express: boolean,
  giftWrap: boolean,
  taxPercent: number,
  storeCreditVnd: number,
  freeShippingThresholdVnd: number
): number {
  const tierDiscountVnd =
    customerTier === "gold" ? Math.floor(subtotalVnd * 0.05) : 0;
  const afterTierVnd = subtotalVnd - tierDiscountVnd;
  const couponDiscountVnd =
    Math.floor(afterTierVnd * couponPercent / 100);
  const afterDiscountVnd = afterTierVnd - couponDiscountVnd;

  const baseShippingVnd = afterDiscountVnd >= freeShippingThresholdVnd
    ? 0
    : deliveryZone === "remote" ? 45_000 : 25_000;
  const shippingVnd = baseShippingVnd + (express ? 20_000 : 0);
  const giftWrapVnd = giftWrap ? 10_000 : 0;

  const taxableVnd = afterDiscountVnd + shippingVnd + giftWrapVnd;
  const taxVnd = Math.floor(taxableVnd * taxPercent / 100);
  return Math.max(0, taxableVnd + taxVnd - storeCreditVnd);
}
```

Và một caller:

```ts
const amountVnd = calculateCheckoutTotalVnd(
  600_000, "gold", 10, "city", true, false, 8, 25_000, 500_000
);
```

Lời gọi không tự nói rõ `true` bật giao nhanh hay gói quà, `8` là phần trăm thuế hay mã ưu đãi, và hai số ở cuối có thể bị đảo mà code vẫn chấp nhận. Tên của từng tham số khá tốt, nhưng thông tin đó **không hiện diện ở caller** khi không có hỗ trợ IDE.

### 3.2. Phân tích rủi ro thay vì chỉ đếm tham số

| Quan sát | Bằng chứng có thể thu thập | Giả thuyết rủi ro |
| --- | --- | --- |
| Hai cờ `express` và `giftWrap` cạnh nhau | Các lần sửa nhầm cờ, comment giải thích vị trí, review khó | Caller đảo cờ mà không có lỗi kiểu. |
| Ba số phần trăm/ngưỡng/credit cùng dạng `number` | Diff sửa quy tắc, lỗi ở giá trị biên | Ngữ nghĩa hoặc đơn vị dễ bị nhầm lẫn. |
| Các tham số liên quan giao hàng ở giữa tham số chiết khấu | Lời gọi ở checkout, hóa đơn, màn xem trước | Chữ ký buộc caller hiểu nhiều trách nhiệm cùng lúc. |
| Nhiều caller luôn truyền cùng một ngưỡng chính sách | Lịch sử sửa đồng thời nhiều file | Có thể sinh *Shotgun Surgery* khi cập nhật chính sách. |
| Một tham số luôn suy ra được từ dữ liệu khác | Kiểm tra phép tính và cách caller chuẩn bị đối số | Hai nguồn dữ liệu có thể mâu thuẫn nếu cả hai đều được truyền. |

Không thể khẳng định mọi giả thuyết đều đúng chỉ bằng đoạn code. Phải xem **lịch sử bug, caller, test và quy tắc nghiệp vụ**. Chẳng hạn, `freeShippingThresholdVnd` có thể là tham số hợp lý nếu chương trình thực sự cần tính theo nhiều chính sách, nhưng có thể là chi tiết không nên truyền khắp nơi nếu luôn lấy từ một nguồn chính sách thống nhất.

## 4. Thử một thay đổi nhỏ: dùng đối tượng tham số có tên

Kỹ thuật **Introduce Parameter Object** thường có ích khi một nhóm tham số mô tả một ý nghĩa chung hoặc lời gọi đang dễ nhầm vị trí. Với ví dụ này, ta thử một **đối tượng đầu vào duy nhất** có tên thuộc tính rõ ràng.

```ts
type CheckoutQuoteInput = Readonly<{
  subtotalVnd: number;
  customerTier: CustomerTier;
  couponPercent: number;
  deliveryZone: DeliveryZone;
  express: boolean;
  giftWrap: boolean;
  taxPercent: number;
  storeCreditVnd: number;
  freeShippingThresholdVnd: number;
}>;

function calculateCheckoutTotalVnd(input: CheckoutQuoteInput): number {
  const {
    subtotalVnd,
    customerTier,
    couponPercent,
    deliveryZone,
    express,
    giftWrap,
    taxPercent,
    storeCreditVnd,
    freeShippingThresholdVnd,
  } = input;

  const tierDiscountVnd =
    customerTier === "gold" ? Math.floor(subtotalVnd * 0.05) : 0;
  const afterTierVnd = subtotalVnd - tierDiscountVnd;
  const couponDiscountVnd =
    Math.floor(afterTierVnd * couponPercent / 100);
  const afterDiscountVnd = afterTierVnd - couponDiscountVnd;

  const baseShippingVnd = afterDiscountVnd >= freeShippingThresholdVnd
    ? 0
    : deliveryZone === "remote" ? 45_000 : 25_000;
  const shippingVnd = baseShippingVnd + (express ? 20_000 : 0);
  const giftWrapVnd = giftWrap ? 10_000 : 0;

  const taxableVnd = afterDiscountVnd + shippingVnd + giftWrapVnd;
  const taxVnd = Math.floor(taxableVnd * taxPercent / 100);
  return Math.max(0, taxableVnd + taxVnd - storeCreditVnd);
}
```

Đoạn mới sử dụng **cùng công thức, cùng thứ tự, cùng cách làm tròn**. Ý định trước mắt chỉ là đổi cách biểu diễn tham số. Caller trở thành:

```ts
const amountVnd = calculateCheckoutTotalVnd({
  subtotalVnd: 600_000,
  customerTier: "gold",
  couponPercent: 10,
  deliveryZone: "city",
  express: true,
  giftWrap: false,
  taxPercent: 8,
  storeCreditVnd: 25_000,
  freeShippingThresholdVnd: 500_000,
});
```

Lời gọi dài hơn về số ký tự nhưng **dễ đọc và ít phụ thuộc vị trí hơn**. Tên thuộc tính giúp phát hiện ý nghĩa từng giá trị và IDE/type checker hỗ trợ phát hiện viết sai tên hoặc thiếu trường bắt buộc.

Đây không tự động làm hàm “ít trách nhiệm” hơn: `calculateCheckoutTotalVnd` vẫn xử lý nhiều quy tắc, chỉ có **giao diện truyền dữ liệu** rõ hơn. Nếu bản thân hàm có dấu hiệu *Long Method* hoặc *Feature Envy*, cần đánh giá trách nhiệm bằng một bước riêng.

### 4.1. Kiểm chứng tính tương đương

Với đầu vào ở trên:

1. 600.000đ giảm `gold` 5% còn 570.000đ.
2. Coupon 10% trừ 57.000đ, còn 513.000đ.
3. Đạt ngưỡng 500.000đ nên phí nền 0đ; giao nhanh cộng 20.000đ.
4. Gói quà tắt, giá trị tính thuế là 533.000đ.
5. Thuế 8% là 42.640đ; trừ 25.000đ tín dụng còn **550.640đ**.

Ta nên kiểm thử cả trường hợp biên và sự khác nhau giữa hai cờ:

```ts
import { expect, it } from "vitest";
import { calculateCheckoutTotalVnd } from "./pricing";

const baseInput = {
  subtotalVnd: 600_000,
  customerTier: "gold",
  couponPercent: 10,
  deliveryZone: "city",
  express: true,
  giftWrap: false,
  taxPercent: 8,
  storeCreditVnd: 25_000,
  freeShippingThresholdVnd: 500_000,
} as const;

it("giữ kết quả tính tiền với nhiều loại phí", () => {
  expect(calculateCheckoutTotalVnd(baseInput)).toBe(550_640);
});

it("giữ ngưỡng miễn phí giao hàng khi không có giảm giá", () => {
  const withoutDiscount = {
    ...baseInput,
    customerTier: "regular" as const,
    couponPercent: 0,
    express: false,
    taxPercent: 0,
    storeCreditVnd: 0,
  };

  expect(calculateCheckoutTotalVnd({
    ...withoutDiscount,
    subtotalVnd: 500_000,
  })).toBe(500_000);

  expect(calculateCheckoutTotalVnd({
    ...withoutDiscount,
    subtotalVnd: 499_999,
  })).toBe(524_999);
});

it("phân biệt rõ giao nhanh và gói quà", () => {
  expect(calculateCheckoutTotalVnd({
    ...baseInput,
    subtotalVnd: 100_000,
    customerTier: "regular",
    couponPercent: 0,
    deliveryZone: "remote",
    express: true,
    giftWrap: true,
    taxPercent: 0,
    storeCreditVnd: 0,
  })).toBe(175_000);
});
```

Đoạn test giả định hàm được `export` từ module `pricing`; thêm export khi sử dụng trong dự án thực. Để xác minh refactoring, nên chạy cùng bộ test trên bản cũ và bản mới hoặc có adapter so sánh kết quả trên dữ liệu đại diện. Unit test trên ví dụ chỉ là minh họa; **test xanh không chứng minh toàn bộ hành vi tương đương**, nhất là với lỗi, side effect, làm tròn hoặc trường hợp chưa được mô tả.

### 4.2. Thay giao diện có thể ảnh hưởng các caller

Đổi từ chín đối số sang một object là **thay đổi chữ ký hàm**. Với helper nội bộ và tất cả caller do cùng nhóm quản lý, có thể cập nhật đồng bộ và test. Với public API, thư viện hoặc nhiều client chưa nâng phiên bản, đổi trực tiếp có thể phá tương thích ngay cả khi công thức giữ nguyên.

Một cách chuyển dần:

```ts
// Phác thảo adapter: implementation với object ở trong.
function calculateCheckoutTotalLegacy(
  subtotalVnd: number,
  customerTier: CustomerTier,
  couponPercent: number,
  deliveryZone: DeliveryZone,
  express: boolean,
  giftWrap: boolean,
  taxPercent: number,
  storeCreditVnd: number,
  freeShippingThresholdVnd: number
): number {
  return calculateCheckoutTotalVnd({
    subtotalVnd,
    customerTier,
    couponPercent,
    deliveryZone,
    express,
    giftWrap,
    taxPercent,
    storeCreditVnd,
    freeShippingThresholdVnd,
  });
}
```

Trong hệ thống thực, cần giữ đúng **tên public cũ** hoặc có lớp tương thích với chữ ký cũ theo ràng buộc triển khai, đánh dấu deprecation khi thích hợp và chuyển từng caller. Ví dụ trên dùng tên `Legacy` để làm rõ hai giao diện trong bài học, không tự thực hiện chiến lược tương thích đầy đủ.

## 5. Không phải cứ tạo một object là đã giải quyết smell

Việc gói chín giá trị vào `options` có thể chỉ **che độ phức tạp** nếu các giá trị không liên quan hoặc trở thành một “túi dữ liệu” truyền qua mọi lớp. Hãy phân biệt ba hướng thường được nhắc đến.

| Hướng | Phù hợp khi | Rủi ro |
| --- | --- | --- |
| **Named options / Parameter Object** | Caller phải truyền nhiều giá trị và tên trường giúp làm rõ một thao tác cụ thể; có nhóm dữ liệu gắn kết. | Object phình to, chứa nhiều field không dùng hoặc có trạng thái không hợp lệ. |
| **Preserve Whole Object** | Caller đã có một đối tượng chứa những dữ liệu hàm thật sự cần, và hàm thuộc đúng ranh giới trách nhiệm. | Truyền toàn bộ `User` hoặc `Order` có thể che phụ thuộc, tăng coupling và khó test. |
| **Replace Parameter with Query / loại bỏ dữ liệu suy ra được** | Hàm có thể lấy giá trị từ một nguồn ổn định đã sẵn có, không cần caller truyền lặp. | Tính lại dữ liệu động, I/O hoặc thay thời điểm đọc có thể đổi hành vi và hiệu năng. |

### 5.1. Group tham số khi chúng có quan hệ thật

Ví dụ trong chức năng giao hàng, `zone` và `speed` có thể tạo thành một khái niệm `DeliverySelection`:

```ts
type DeliverySelection = Readonly<{
  zone: DeliveryZone;
  speed: "standard" | "express";
}>;

function calculateShippingVnd(
  afterDiscountVnd: number,
  selection: DeliverySelection,
  freeShippingThresholdVnd: number
): number {
  const base = afterDiscountVnd >= freeShippingThresholdVnd
    ? 0
    : selection.zone === "remote" ? 45_000 : 25_000;

  return base + (selection.speed === "express" ? 20_000 : 0);
}
```

`DeliverySelection` có thể tái sử dụng trong tính phí, giao diện và kiểm tra lựa chọn. Tên `speed` với union type giải thích giá trị rõ hơn `express: boolean`. Tuy nhiên, đây là **một bước thiết kế khác** so với chỉ đổi cách truyền chín đối số; cần test phù hợp trước khi tách công thức từ hàm gốc.

### 5.2. Đừng biến mọi nhóm thành class

Nếu `formatLabel(text, color, fontSize)` là một helper nhỏ với ba đối số rõ ràng và ít caller, tạo `LabelFormattingConfigurationFactoryBuilder` có thể làm việc đọc mã khó hơn. Chọn record/object khi nó giảm rủi ro hoặc diễn đạt một khái niệm thực, không vì muốn giảm con số tham số trên công cụ static analysis.

Nếu một `options` chỉ chứa vài tùy chọn độc lập dùng trong một lần gọi, một type/interface đơn giản đủ dùng. Class với trạng thái, method, constructor hoặc builder chỉ nên xuất hiện khi có **bất biến, vòng đời hoặc chuỗi thiết lập** thực sự cần được quản lý.

### 5.3. Tránh truyền quá nhiều đối tượng chỉ để lấy vài trường

```ts
// Dấu hiệu coupling nếu hàm chỉ cần hai giá trị:
function calculateDiscount(customer: Customer, order: Order): number {
  return order.subtotalVnd * customer.discountRate;
}
```

Nếu trách nhiệm hàm chỉ là phép tính thuần, chữ ký `calculateDiscount(subtotalVnd, discountRate)` có thể dễ kiểm chứng hơn. Ngược lại, nếu quy tắc giảm giá thuộc chính sách khách hàng và cần nhiều bất biến của `Customer`, truyền đối tượng có thể hợp lý. **Không có hướng đúng cho mọi trường hợp**: cần nhìn vào ownership, dữ liệu hàm thật sự dùng và mức độ phụ thuộc.

### 5.4. Đừng thay tham số bằng global state

Giảm chín tham số xuống một tham số bằng cách đưa mọi cấu hình vào biến toàn cục hoặc singleton mutable thường không phải cải thiện. Điều đó khiến dependency bị giấu, test phụ thuộc vào thứ tự chạy, và hai request có thể dùng nhầm dữ liệu.

```ts
// Khó kiểm chứng nếu pricingContext có thể đổi giữa các request.
function calculateTotal(subtotalVnd: number): number {
  return subtotalVnd + pricingContext.shippingFeeVnd;
}
```

Tham số dài có thể khó đọc, nhưng **phụ thuộc tường minh** thường an toàn hơn một chữ ký ngắn với trạng thái ẩn. Nếu cần chính sách chung, truyền một `PricingPolicy` có nguồn gốc và vòng đời rõ; tránh giữ thông tin từng người dùng trong service dùng chung.

## 6. Nhận diện quan hệ giữa các tham số

Độ dài nguy hiểm hơn khi các tham số **không độc lập**:

| Mối quan hệ | Ví dụ | Thiết kế và test cần cân nhắc |
| --- | --- | --- |
| **Phải đi cùng nhau** | `startDate` và `endDate` | Gom thành `DateRange` nếu có bất biến `start <= end`; test biên. |
| **Loại trừ nhau** | `pickup=true` nhưng vẫn có `deliveryZone` bắt buộc | Dùng mô hình lựa chọn riêng như union type khi nghiệp vụ cần. |
| **Một giá trị suy ra từ giá trị khác** | `subtotal` và `totalBeforeTax` luôn được tính trực tiếp từ cùng dữ liệu | Tránh hai nguồn sự thật nếu không cần, nhưng đừng tự đổi công thức khi refactor. |
| **Có đơn vị khác nhau nhưng cùng kiểu** | `timeoutMs` và `retryDelaySeconds` đều là `number` | Dùng tên trường có đơn vị, value type hoặc validate rõ. |
| **Nhóm tham số theo một chính sách** | `minAge`, `maxAge`, `allowGuest` | Cân nhắc policy object nếu có ownership/bất biến thực. |

Ví dụ mô hình hóa lựa chọn nhận hàng:

```ts
type Fulfillment =
  | { kind: "pickup"; storeId: string }
  | {
      kind: "delivery";
      zone: DeliveryZone;
      speed: "standard" | "express";
    };
```

So với bộ ba `pickup: boolean`, `deliveryZone: DeliveryZone | null`, `express: boolean`, union type giúp biểu diễn **chỉ những cấu hình được phép**. Đây là hướng refactoring đáng xem xét nếu đã xác nhận hợp đồng nghiệp vụ. Nó có thể thay đổi kiểu dữ liệu public và caller, nên không mặc định là bước đổi tên hoặc gom tham số đơn thuần.

## 7. Khi nào danh sách tham số dài có thể chấp nhận được?

Một mùi mã là **gợi ý chẩn đoán**, không phải lỗi tự động. Cân nhắc để nguyên khi:

- Hàm nằm ở **ranh giới dữ liệu có schema xác định** (ví dụ adapter hoặc mã được sinh) và cách sắp xếp đã có quy ước ổn định. Dù vậy, code gọi bằng vị trí vẫn cần đủ dễ kiểm tra.
- Hàm ở **đường chạy hiệu năng nhạy cảm**, có dữ liệu benchmark cho thấy cách đóng gói khác làm tăng chi phí đáng kể. Cần đo thay vì đoán rằng object luôn chậm.
- API chỉ có **ít caller, tên tham số rõ, ít thay đổi**, mỗi đối số có ý nghĩa độc lập; tạo nhiều abstraction sẽ làm tăng công sức bảo trì.
- Hợp đồng **công khai ổn định** đang có nhiều người phụ thuộc; lợi ích đổi chữ ký chưa đủ bù chi phí chuyển đổi hoặc rủi ro tương thích.
- Một số framework hoặc giao thức yêu cầu chữ ký đặc biệt. Không nên phá quy ước và khả năng tích hợp chỉ để đạt chuẩn số lượng tham số.

Ngược lại, nếu một hàm thường xuyên có lỗi “đảo cờ”, caller phải thêm comment giải thích số thứ tự, hoặc mỗi lần thêm tùy chọn phải sửa hàng chục file, các bằng chứng đó mạnh hơn con số tham số đơn lẻ.

## 8. Quy trình chẩn đoán và chọn refactoring

Quy trình dưới đây phù hợp với tinh thần **quan sát → ngữ cảnh → bằng chứng → thay đổi nhỏ → kiểm chứng**:

```mermaid
flowchart TD
    A["Nhìn thấy danh sách tham số khó đọc"] --> B["Đọc chữ ký và các caller thực tế"]
    B --> C["Tìm nhầm thứ tự, boolean, giá trị giả và nhóm dữ liệu"]
    C --> D["Xác nhận hợp đồng và test hiện có"]
    D --> E{"Có rủi ro đáng giải quyết?"}
    E -- "Không" --> F["Giữ nguyên, ghi nhận lý do"]
    E -- "Có" --> G["Chọn thay đổi nhỏ nhất và test bảo toàn hành vi"]
    G --> H["Đổi sang tham số có tên hoặc mô hình phù hợp"]
    H --> I["Cập nhật caller và kiểm tra tương đương"]
    I --> J{"Đạt mục tiêu?"}
    J -- "Chưa" --> D
    J -- "Rồi" --> K["Dừng, tài liệu hóa hợp đồng"]
```

### Bước 1 — Quan sát nơi dùng API

Không chỉ đọc chín tham số ở hàm định nghĩa. Hãy xem vài caller đại diện cho các mục đích khác nhau: checkout, báo cáo, test, batch. Chú ý caller truyền nhầm cờ, các giá trị `undefined`, comment ghi thứ tự, hoặc chuẩn bị nhiều dữ liệu trung gian chỉ để gọi một hàm.

### Bước 2 — Tách rủi ro từ số lượng

Ghi ngắn gọn: “Hai boolean cạnh nhau dễ đảo; ngưỡng vận chuyển thường được truyền lặp; caller khó biết `8` là thuế.” Đó là giả thuyết có thể kiểm tra qua bug report, code review và test. Đừng tuyên bố “phải thay vì vượt ngưỡng bảy tham số” nếu không có bằng chứng.

### Bước 3 — Phân loại loại dữ liệu

Tìm những trường có ý nghĩa chung, những giá trị có thể suy ra, và các biến thuộc **bối cảnh request** so với **chính sách ổn định**. Xác định bất biến: hai ngày phải đúng thứ tự, phí không âm, kiểu giao hàng phải hợp lệ, trạng thái `pickup` không cần `deliveryZone`.

### Bước 4 — Viết test mô tả hành vi cần giữ

Thực hiện các tình huống nghiệp vụ đại diện, đặc biệt biên, các tổ hợp boolean, thiếu dữ liệu và lỗi. Nếu đang chỉ đổi cách truyền tham số, kết quả và side effect phải **tương đương**. Nếu muốn sửa hành vi sai, tách thành mục tiêu **bug fixing** với acceptance test riêng.

### Bước 5 — Thay đổi nhỏ, có thể review

Chuyển một API nội bộ sang object có tên, cập nhật caller trong phạm vi kiểm soát, rồi kiểm tra. Sau đó mới cân nhắc thêm type cho `DeliverySelection` hoặc loại bỏ dữ liệu trùng lặp. Thực hiện quá nhiều bước một lần khiến khó biết điều gì tạo sai khác.

### Bước 6 — Đánh giá lợi ích và điểm dừng

So sánh lời gọi trước/sau: người review có hiểu giá trị mà không phải tra vị trí không? Lỗi đảo cờ có khó xảy ra hơn không? Các thay đổi chính sách có ít điểm chỉnh sửa hơn không? Nếu chỉ chuyển một danh sách dài thành object dài mà không giảm nhầm lẫn, có thể cần xem lại **ranh giới trách nhiệm** hơn là tiếp tục bọc object.

## 9. Rủi ro khi refactor danh sách tham số dài

**Thay đổi thứ tự nhưng không cập nhật hết caller.** Ngay cả khi hai tham số có cùng kiểu, kết quả có thể sai âm thầm. Dùng công cụ refactor có nhận biết kiểu và test theo caller; không chỉ tìm và thay chuỗi ký tự.

**Đổi optional thành default khác nghĩa.** Bỏ trống `couponPercent`, truyền `0` hoặc truyền `undefined` có thể mang ý nghĩa khác nhau ở API cũ. Chỉ thêm default sau khi hợp đồng và trường hợp thiếu được xác nhận.

**Gom nhóm dữ liệu không liên quan.** `RequestContext` với hàng chục trường có thể đi xuyên các tầng, che dependencies và khiến test phải khởi tạo nhiều thứ vô ích. Một object làm lời gọi rõ hơn không đồng nghĩa là đối tượng domain tốt.

**Giữ nguyên quá nhiều cờ boolean.** Chín đối số chuyển thành chín property có tên đã cải thiện call site, nhưng vẫn có thể cho phép tổ hợp trạng thái không hợp lệ. Với các lựa chọn loại trừ nhau, union type/enum có thể biểu diễn hợp đồng tốt hơn.

**Thay kiểu public mà không xét tương thích.** Đổi từ đối số vị trí sang object có thể phá các client chưa được cập nhật, kể cả khi bên trong cùng phép tính. Cần kế hoạch chuyển đổi hoặc adapter.

**Trộn sửa nghiệp vụ vào đổi chữ ký.** Ví dụ, thay `>= 500_000` bằng `> 500_000` trong lúc đổi sang `options` sẽ thay đổi hành vi biên. Đó không còn là refactoring bảo toàn hành vi; cần xác nhận đặc tả và test riêng.

**Đoạn code ngắn hơn nhưng phụ thuộc ẩn hơn.** Việc giấu tham số trong singleton, biến global hoặc truy cập thông tin request từ ambient context có thể làm test và concurrency khó hơn. Ưu tiên làm dependency rõ ràng.

## 10. Bài tập thực hành: API tạo báo cáo

Xét đoạn TypeScript:

```ts
function generateSalesReport(
  fromDate: Date,
  toDate: Date,
  currency: "VND" | "USD",
  includeRefunds: boolean,
  includePending: boolean,
  groupByMonth: boolean,
  sortDescending: boolean,
  pageSize: number
): Promise<ReportPage> {
  // Gọi dịch vụ báo cáo...
}

const report = generateSalesReport(
  new Date("2026-01-01"),
  new Date("2026-02-01"),
  "VND",
  true,
  false,
  true,
  false,
  100
);
```

**Câu hỏi 1:** Chỉ ra ít nhất ba điều khiến lời gọi khó đọc hoặc dễ dùng sai. Có cần biết hàm dài bao nhiêu dòng để phát hiện smell này không?

**Câu hỏi 2:** Chọn một bước refactoring đầu tiên làm caller rõ ý định hơn, giữ nguyên quy tắc hiện hành. Đừng đổi cách tính hoàn tiền hay cách nhóm báo cáo trong cùng bước.

**Câu hỏi 3:** Nếu hai ngày có bất biến `fromDate <= toDate`, nên xác thực ở đâu? Nếu API dùng mốc `toDate` loại trừ (exclusive), đổi thành bao gồm (inclusive) trong lúc tạo object có còn là refactoring không?

**Câu hỏi 4:** Trong trường hợp chỉ có ba caller, API được framework sinh ra và chưa từng gây lỗi, liệu nhất thiết phải tạo class `ReportQueryBuilder` không?

### Gợi ý lời giải

Các cờ `includeRefunds`, `includePending`, `groupByMonth` và `sortDescending` dễ bị đảo. Hai ngày cần có quan hệ thứ tự; `pageSize` cần kiểm tra miền giá trị. Người đọc phải tra chữ ký mới biết mỗi boolean diễn tả gì. Đây là dấu hiệu **khó sử dụng tại call site**, không phụ thuộc độ dài thân hàm.

Bước đầu là cho phép một `ReportQuery` có trường đặt tên:

```ts
type ReportQuery = Readonly<{
  fromDate: Date;
  toDate: Date;
  currency: "VND" | "USD";
  includeRefunds: boolean;
  includePending: boolean;
  groupByMonth: boolean;
  sortDescending: boolean;
  pageSize: number;
}>;

function generateSalesReport(query: ReportQuery): Promise<ReportPage> {
  // Gọi cùng dịch vụ và giữ nguyên cách tính hiện có...
}

const report = generateSalesReport({
  fromDate: new Date("2026-01-01"),
  toDate: new Date("2026-02-01"),
  currency: "VND",
  includeRefunds: true,
  includePending: false,
  groupByMonth: true,
  sortDescending: false,
  pageSize: 100,
});
```

Ở đây `ReportPage` và dịch vụ báo cáo được giả định đã có; ví dụ nhấn vào **giao diện gọi hàm**, không cung cấp implementation báo cáo. Cần duy trì các test về khoảng ngày, refund, trạng thái pending, thứ tự và phân trang. Bất biến ngày tháng nên được xác thực tại ranh giới nhận input hoặc ở value object phù hợp, với thông báo lỗi có nghĩa. Nếu đổi `toDate` từ exclusive sang inclusive, đó là **thay đổi hành vi/hợp đồng**, không chỉ gom tham số.

Không bắt buộc dùng builder. Nếu các option đã rõ và caller ít, một object có tên hoặc thậm chí giữ nguyên hàm hiện tại có thể là quyết định hợp lý. Chỉ thêm class hoặc builder khi nó giúp quản lý trạng thái thiết lập, cấu hình phức tạp hay bất biến thực sự.

## 11. Checklist khi review Long Parameter List

Trước khi quyết định giữ hoặc refactor một API, hãy trả lời:

1. **Caller có hiểu được lời gọi nếu không mở chữ ký không?** Các số, chuỗi, boolean có ngữ nghĩa rõ?
2. **Có tham số cùng kiểu dễ truyền nhầm vị trí không?** Lỗi đảo vị trí có thể vượt qua type checker?
3. **Có tổ hợp bất hợp lệ không?** Các tham số đi kèm, loại trừ nhau hoặc có bất biến chưa được thể hiện?
4. **Có nhóm dữ liệu thật sự gắn kết không?** Có giá trị xuất hiện cùng nhau ở nhiều nơi do cùng một khái niệm?
5. **Có dữ liệu dư thừa hoặc nguồn sự thật kép không?** Giá trị nào suy ra được từ đầu vào khác, trong điều kiện nào?
6. **Có bằng chứng về chi phí bảo trì không?** Bug do đảo cờ, nhiều caller phải sửa, khó test hoặc nhiều comment giải thích thứ tự?
7. **Refactoring dự định có làm rõ hợp đồng không?** Dùng named options, value object hay type phù hợp, thay vì giấu phụ thuộc?
8. **Có rủi ro tương thích không?** API nội bộ hay public, ai sở hữu các caller và phiên bản đang dùng?
9. **Đã kiểm chứng đúng hành vi chưa?** Test kết quả, biên, lỗi, default, side effect và các trường hợp dùng đặc biệt?
10. **Đã biết khi nào nên dừng chưa?** Không cần tạo thêm lớp hoặc object nếu lợi ích so với độ phức tạp mới không rõ.

**Ghi nhớ:** *Long Parameter List* đáng quan tâm khi API khiến con người dễ truyền sai, khó dự đoán quan hệ giữa đối số hoặc khó thay đổi một cách an toàn. **Đọc caller và hợp đồng trước, dùng test và ngữ cảnh để xác nhận rủi ro, rồi chọn thay đổi nhỏ nhất làm rõ ý định.** Mục tiêu là giúp code dễ sử dụng và bảo trì hơn, chứ không phải đạt một con số tham số “đẹp” bằng mọi giá.
