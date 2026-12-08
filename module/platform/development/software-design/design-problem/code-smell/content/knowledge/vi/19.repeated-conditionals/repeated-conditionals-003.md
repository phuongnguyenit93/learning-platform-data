# Phân biệt bảng quyết định tập trung với quy tắc bị phân tán

Trong một hệ thống bán hàng, màn hình xem trước đơn, bước thanh toán và công cụ hỗ trợ khách hàng có thể cùng chứa các nhánh `if/else` để quyết định phí vận chuyển. Ban đầu ba nơi áp dụng cùng chính sách. Vài tháng sau, điều kiện miễn phí vận chuyển cho khách VIP được sửa ở checkout nhưng không được cập nhật ở màn hình xem trước. Hai đường đi hiện đưa ra hai số tiền khác nhau cho cùng một đơn.

Đây là dấu hiệu thường gặp của **Repeated Conditionals** (*điều kiện lặp lại*): cùng một quyết định có thể đang được **mã hóa và duy trì ở nhiều nơi**. Tuy nhiên, giải pháp không nhất thiết là dồn mọi `if` vào một hàm khổng lồ. Cần xác định liệu các nhánh có biểu diễn **một quy tắc nghiệp vụ với một nguồn chân lý** hay là **những quyết định độc lập** chỉ tình cờ giống nhau.

Bài học thuộc chương **Điều kiện lặp lại** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module rèn cách nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, sử dụng ngữ cảnh, test và chỉ số để kiểm chứng rủi ro bảo trì rồi lựa chọn refactoring hợp lý thay vì sửa máy móc. Chủ đề ở đây là phân biệt:

> **Bảng quyết định tập trung:** một tập quy tắc được đặt tại nơi sở hữu rõ ràng, có thứ tự ưu tiên, độ bao phủ, phiên bản và test nhất quán.
>
> **Quy tắc bị phân tán:** cùng một quyết định được lặp ở nhiều caller, controller, service hoặc cấu hình; mỗi nơi có thể lệch khi thay đổi chính sách.

Mục tiêu là giúp **mỗi quyết định được duy trì đúng nơi**, các bên gọi sử dụng cùng kết quả khi hợp đồng yêu cầu, và những khác biệt nghiệp vụ hợp lệ vẫn được giữ rõ ràng.

## 1. Repeated Conditionals là gì?

Một điều kiện riêng lẻ không phải code smell. `if`, `switch`, guard clause và pattern matching đều là cấu trúc bình thường. Dấu hiệu đáng quan tâm là **cùng một kiến thức về quyết định** xuất hiện lặp lại và cần được đồng bộ thủ công.

Ví dụ:

~~~ts
// Ở checkout:
if (customer.tier === "vip" && subtotalCents >= 5_000) {
  shippingFeeCents = 0;
}

// Ở preview, sao chép từ phiên bản chính sách cũ:
if (customer.tier === "vip" && subtotalCents >= 7_500) {
  shippingFeeCents = 0;
}
~~~

Cùng một ý tưởng "khách VIP đạt ngưỡng được miễn phí vận chuyển" nhưng hai ngưỡng không khớp. Nếu chính sách hiện hành quy định ngưỡng 5.000 cent, preview đang có lỗi. Nếu hai luồng cố ý tính theo **hai thời điểm chính sách khác nhau**, khác biệt có thể hoàn toàn hợp lệ; cần biết phiên bản, phạm vi áp dụng và chủ sở hữu quyết định.

### 1.1. Khi điều kiện lặp lại tạo rủi ro

- **Duplicate Code:** cùng một quy tắc được diễn đạt bằng các biểu thức giống hoặc gần giống nhau.
- **Shotgun Surgery:** đổi một chính sách phải sửa ở nhiều file, dễ bỏ sót một caller.
- **Long Method / Large Class:** một luồng chứa nhiều quyết định về giá, tồn kho, vận chuyển, quyền truy cập và lỗi.
- **Feature Envy:** service ngoài tự đọc nhiều thuộc tính của đối tượng khác để quyết định thay cho nơi sở hữu quy tắc.
- **Conditional complexity:** nhiều nhánh và cờ làm khó xác định các trường hợp biên hoặc thứ tự áp dụng.

Tín hiệu mạnh nhất không phải "**có nhiều `if`**" mà là "**một thay đổi chính sách buộc phải nhớ sửa các `if` ở nhiều nơi**".

### 1.2. Những trường hợp không nên gộp ngay

| Tình huống | Trông giống nhau | Lý do có thể phải tách |
| --- | --- | --- |
| Kiểm tra quyền ở API và gợi ý bật nút ở UI | Cùng xem vai trò và trạng thái | UI chỉ hỗ trợ trải nghiệm; server phải thực thi quyền có thẩm quyền |
| Phí vận chuyển hiện hành và phí hóa đơn cũ | Cùng công thức/nhánh giảm giá | Hóa đơn lịch sử dùng snapshot hoặc policy version đã chốt |
| Hai chiến dịch cùng khuyến mại 10% | Cùng hằng số và phép nhân | Chủ sở hữu, mốc thời gian và lý do thay đổi có thể khác nhau |
| Validation tại HTTP boundary và bất biến miền | Cùng kiểm tra số lượng dương | Một bên kiểm tra định dạng dữ liệu; một bên bảo vệ trạng thái miền |
| Quy tắc vận chuyển ở checkout và preview | Cùng quyết định và cùng policy hiện hành | Đây thường là ứng viên **chia sẻ một nguồn chân lý** |

**Quy tắc có cùng cú pháp chưa chắc cùng nghĩa; quy tắc cùng nghĩa có thể khác cú pháp.** Phải đối chiếu chính sách, đầu vào, đầu ra và lý do thay đổi.

## 2. Bảng quyết định tập trung là gì?

**Decision table** (*bảng quyết định*) trình bày mối quan hệ giữa các **điều kiện đầu vào** và **hành động hoặc kết quả**. Mỗi hàng thường mô tả một tập trường hợp. Với chính sách có nhiều chiều, bảng có thể dễ xem xét hơn các nhánh được chép ra nhiều service.

Ví dụ chính sách vận chuyển minh họa:

- Giao **quốc tế**: phí cố định theo hình thức giao, không miễn phí theo hạng khách.
- Giao **nội địa nhanh**: phí cố định 1.800 cent.
- Giao **nội địa tiêu chuẩn**: khách VIP được miễn phí từ 5.000 cent; khách thường từ 7.500 cent.
- Đơn nội địa tiêu chuẩn chưa đạt ngưỡng: phí 500 cent.

| Thứ tự | Khu vực | Hình thức | Hạng khách | Tổng hàng tối thiểu (cent) | Phí (cent) |
| --- | --- | --- | --- | ---: | ---: |
| 1 | Quốc tế | Nhanh | Bất kỳ | 0 | 4.500 |
| 2 | Quốc tế | Tiêu chuẩn | Bất kỳ | 0 | 2.500 |
| 3 | Nội địa | Nhanh | Bất kỳ | 0 | 1.800 |
| 4 | Nội địa | Tiêu chuẩn | VIP | 5.000 | 0 |
| 5 | Nội địa | Tiêu chuẩn | Thường | 7.500 | 0 |
| 6 | Nội địa | Tiêu chuẩn | Bất kỳ | 0 | 500 |

**Ngữ nghĩa áp dụng:** duyệt từ trên xuống và lấy **hàng khớp đầu tiên**. Hàng 6 là trường hợp mặc định có chủ đích cho giao nội địa tiêu chuẩn, không phải fallback cho mọi dữ liệu không hợp lệ. Khi khách VIP có tổng hàng 10.000 cent, cả hàng 4 và hàng 6 đều khớp; **hàng 4 thắng vì đứng trước**.

### 2.1. Thành phần của một bảng quyết định đúng nghĩa

| Thành phần | Vai trò | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Điều kiện** | Xác định miền đầu vào: khu vực, hình thức, hạng khách, ngưỡng | Các giá trị hợp lệ và đơn vị đo là gì? |
| **Kết quả/hành động** | Phí, quyền xử lý, trạng thái hoặc chính sách được chọn | Có tác dụng phụ hay chỉ là phép tính thuần? |
| **Độ ưu tiên** | Giải quyết khi nhiều hàng khớp | Ưu tiên là ý định nghiệp vụ hay chỉ tình cờ từ thứ tự code? |
| **Độ bao phủ** | Mọi đầu vào hợp lệ đều được xử lý hoặc báo lỗi rõ | Có trường hợp không khớp, tạo giá trị mặc định nguy hiểm không? |
| **Phiên bản/thời điểm** | Phân biệt chính sách hiện hành và chính sách đã chốt | Sửa chính sách có làm đổi giao dịch lịch sử không? |
| **Nguồn sở hữu** | Điểm có thẩm quyền thay đổi quyết định | Ai phê duyệt và test sự thay đổi? |
| **Khả năng truy vết** | Có thể biết hàng nào quyết định kết quả | Khi xảy ra lỗi, tìm đúng rule có dễ không? |

Một bảng không cần nằm trong database hoặc một rule engine phức tạp. Với chính sách nhỏ, bảng `const` trong một module và một hàm quyết định thuần là đủ. Điều quan trọng là **một nguồn sở hữu** và **hợp đồng rõ**, không phải định dạng lưu trữ.

### 2.2. Bảng quyết định không tự động tốt hơn `if/else`

Nếu một quy tắc chỉ là `isExpired = now >= expiresAt`, một hàm thuần có tên đủ rõ có thể dễ bảo trì hơn việc tạo một bảng một hàng. Nếu xử lý phức tạp phụ thuộc tuần tự I/O, transaction hay máy trạng thái, mô hình state machine hoặc application workflow có thể phù hợp hơn bảng điều kiện.

Bảng quyết định đặc biệt hữu ích khi **nhiều chiều đầu vào tạo thành các tổ hợp cần kiểm tra**, các trường hợp có thể được liệt kê hoặc nhóm rõ ràng, và một tập chính sách cần được đồng bộ giữa các caller.

## 3. Chẩn đoán: một quyết định hay nhiều quyết định độc lập?

Trước khi trích chung các điều kiện, hãy lập **bản đồ quyết định**.

| Câu hỏi | Bằng chứng cần tìm | Nếu câu trả lời khác nhau thì sao? |
| --- | --- | --- |
| Hai caller quyết định **cùng điều gì**? | Tên nghiệp vụ, tài liệu policy, kỳ vọng từ sản phẩm | Không gộp chỉ vì biểu thức tương tự |
| Dùng **cùng miền đầu vào**? | Hạng khách, vùng, thời điểm, đơn vị, dữ liệu đã chuẩn hóa | Cần adapter hoặc hợp đồng riêng |
| Đầu ra có **cùng ý nghĩa**? | Phí hiển thị, phí chốt, quyền thao tác, thông báo gợi ý | Có thể dùng cùng core decision nhưng khác orchestration |
| Cùng **phiên bản chính sách**? | Policy version, thời điểm hiệu lực, feature flag | Có thể cần snapshot/versioned policy |
| Cùng **chủ sở hữu**? | Đội nghiệp vụ, kiến trúc, yêu cầu đã phê duyệt | Chia sẻ có thể tạo coupling sai |
| Khi quy tắc đổi, **cả hai phải đổi cùng nhau**? | PR co-change, bug do sửa lệch, đặc tả | Nếu không, nên giữ chính sách riêng |
| Có **tác dụng phụ** khác nhau? | Audit, email, DB, payment, lỗi | Chia sẻ phần quyết định thuần; để side effect ở đúng caller |

Mệnh đề quan trọng:

> **Hai biểu thức trả cùng giá trị hôm nay chưa chắc có cùng lý do thay đổi ngày mai.**

Ví dụ, `isAdmin` để hiển thị nút trên UI và kiểm tra `isAdmin` để phân quyền thực sự có thể sử dụng **cùng dữ liệu quyền được xác thực**, nhưng không nên biến việc ẩn nút ở UI thành cơ chế bảo mật. Một bảng quyết định có thể tính *khả năng thao tác*, còn backend vẫn phải kiểm tra authorization đúng lúc trên dữ liệu có thẩm quyền.

## 4. Ví dụ trước refactoring: checkout và preview giữ quy tắc rời rạc

Giả sử nhóm xác nhận **chính sách vận chuyển hiện hành v3** đúng như bảng ở mục 2. Hệ thống chỉ dùng một loại tiền được biểu diễn bằng cent; tổng tiền là số nguyên không âm trong dải số an toàn của JavaScript.

Hai luồng trước đây có logic riêng:

~~~ts
// shipping-before.ts
export type Destination = "domestic" | "international";
export type Delivery = "standard" | "express";
export type CustomerTier = "regular" | "vip";

export type ShippingInput = Readonly<{
  destination: Destination;
  delivery: Delivery;
  tier: CustomerTier;
  subtotalCents: number;
}>;

export function checkoutShippingFee(
  input: ShippingInput
): number {
  if (input.destination === "international") {
    return input.delivery === "express" ? 4_500 : 2_500;
  }
  if (input.delivery === "express") return 1_800;

  if (
    (input.tier === "vip" && input.subtotalCents >= 5_000) ||
    (input.tier === "regular" && input.subtotalCents >= 7_500)
  ) {
    return 0;
  }
  return 500;
}

export function previewShippingFee(
  input: ShippingInput
): number {
  if (input.destination === "international") {
    return input.delivery === "express" ? 4_500 : 2_500;
  }
  if (input.delivery === "express") return 1_800;

  // Mã cũ quên cập nhật ngưỡng VIP sau khi chính sách đổi.
  if (input.subtotalCents >= 7_500) return 0;
  return 500;
}
~~~

Với trường hợp:

~~~ts
const example: ShippingInput = {
  destination: "domestic",
  delivery: "standard",
  tier: "vip",
  subtotalCents: 6_000,
};

checkoutShippingFee(example); // 0 cent — theo policy v3.
previewShippingFee(example);  // 500 cent — lệch policy v3.
~~~

Đây không chỉ là hai khối code giống nhau; đây là **hai nơi sở hữu cùng tri thức nghiệp vụ nhưng đã lệch**. Nếu cứ giữ hai implementation độc lập, mỗi lần điều chỉnh chính sách phải nhớ sửa cả hai và chạy test riêng.

### 4.1. Không gọi việc "sửa preview" là refactoring thuần túy

Trong ví dụ, `previewShippingFee` trước đây thật sự trả 500 cent cho VIP có tổng 6.000 cent. Đổi giá trị đó thành 0 là **thay đổi hành vi quan sát được**, dù nó nhằm sửa một bug.

Quy trình minh bạch:

1. Dùng **characterization test** ghi nhận sự khác biệt hiện tại.
2. Đối chiếu yêu cầu đã xác nhận: policy v3 miễn phí cho VIP từ 5.000 cent.
3. Viết test **kỳ vọng nghiệp vụ** và sửa preview để khớp v3; review như bug fix.
4. Sau đó chuyển cả hai caller sang **một nguồn quyết định** trong thay đổi cấu trúc có test bảo vệ.

Không nên gộp bug fix và di chuyển API một cách khó truy vết. Trong dự án thật, có thể dùng các commit/PR liên tiếp hoặc phân định rõ phần behavior change và phần refactoring.

### 4.2. Điều gì có thể đang bị ẩn trong những nhánh?

Với mã thật, cần kiểm tra thêm:

- `subtotalCents` là tổng **trước** hay **sau** giảm giá, trước hay sau thuế?
- Khu vực `domestic` xác định theo địa chỉ giao, kho hàng hay địa chỉ thanh toán?
- `tier` là hạng khách hiện tại hay snapshot khi đặt hàng?
- Giao nhanh có áp dụng miễn phí trong chiến dịch riêng không?
- Có phí phụ thu vùng xa hoặc đơn nặng không?
- Có chính sách cũ dành cho đơn đã chốt không?

Nếu các chiều trên ảnh hưởng quyết định, bảng v3 phải được mở rộng **có chủ đích**. Không tự điền một quy tắc mặc định cho trường hợp chưa hiểu.

## 5. Refactoring: bảng quyết định có thứ tự, tên và phiên bản rõ ràng

Ví dụ dưới đây tạo một hàm `decideShipping` không thực hiện I/O, nhận đầu vào đã được xác định và trả **phí, mã hàng quy tắc và phiên bản chính sách**. Bảng là nội bộ của module; caller không được sửa nội dung bảng khi đang tính.

~~~ts
// shipping-policy.ts
export type Destination = "domestic" | "international";
export type Delivery = "standard" | "express";
export type CustomerTier = "regular" | "vip";

export type ShippingInput = Readonly<{
  destination: Destination;
  delivery: Delivery;
  tier: CustomerTier;
  subtotalCents: number;
}>;

export type ShippingDecision = Readonly<{
  feeCents: number;
  ruleId: string;
  policyVersion: string;
}>;

type ShippingRule = Readonly<{
  id: string;
  destination: Destination;
  delivery: Delivery;
  tier: CustomerTier | "any";
  minSubtotalCents: number;
  feeCents: number;
}>;

const POLICY_VERSION = "shipping-v3";

// Thứ tự hàng là một phần của chính sách:
// các trường hợp cụ thể đứng trước hàng mặc định.
const RULES: readonly ShippingRule[] = [
  {
    id: "international-express",
    destination: "international",
    delivery: "express",
    tier: "any",
    minSubtotalCents: 0,
    feeCents: 4_500,
  },
  {
    id: "international-standard",
    destination: "international",
    delivery: "standard",
    tier: "any",
    minSubtotalCents: 0,
    feeCents: 2_500,
  },
  {
    id: "domestic-express",
    destination: "domestic",
    delivery: "express",
    tier: "any",
    minSubtotalCents: 0,
    feeCents: 1_800,
  },
  {
    id: "domestic-standard-vip-free",
    destination: "domestic",
    delivery: "standard",
    tier: "vip",
    minSubtotalCents: 5_000,
    feeCents: 0,
  },
  {
    id: "domestic-standard-regular-free",
    destination: "domestic",
    delivery: "standard",
    tier: "regular",
    minSubtotalCents: 7_500,
    feeCents: 0,
  },
  {
    id: "domestic-standard-base",
    destination: "domestic",
    delivery: "standard",
    tier: "any",
    minSubtotalCents: 0,
    feeCents: 500,
  },
];

export function decideShipping(
  input: ShippingInput
): ShippingDecision {
  // TypeScript không thay thế validation ở runtime/HTTP.
  if (
    input.destination !== "domestic" &&
    input.destination !== "international"
  ) {
    throw new Error("Unsupported destination");
  }
  if (
    input.delivery !== "standard" &&
    input.delivery !== "express"
  ) {
    throw new Error("Unsupported delivery method");
  }
  if (input.tier !== "regular" && input.tier !== "vip") {
    throw new Error("Unsupported customer tier");
  }
  if (
    !Number.isSafeInteger(input.subtotalCents) ||
    input.subtotalCents < 0
  ) {
    throw new Error("Invalid subtotal in cents");
  }

  // Chính sách: hàng khớp đầu tiên thắng.
  const matched = RULES.find((rule) =>
    rule.destination === input.destination &&
    rule.delivery === input.delivery &&
    (rule.tier === "any" || rule.tier === input.tier) &&
    input.subtotalCents >= rule.minSubtotalCents
  );

  if (!matched) {
    // Không âm thầm dùng một phí mặc định không được phê duyệt.
    throw new Error("Shipping policy does not cover input");
  }
  return {
    feeCents: matched.feeCents,
    ruleId: matched.id,
    policyVersion: POLICY_VERSION,
  };
}
~~~

### 5.1. Lợi ích khác biệt so với hai khối `if` độc lập

- **Một chủ sở hữu:** checkout và preview không tự giữ riêng các ngưỡng.
- **Có thể duyệt và review:** bảng hiển thị được toàn bộ các trường hợp trong phạm vi chính sách.
- **Thứ tự được công bố:** tránh ẩn ưu tiên trong các điều kiện rải rác.
- **Có thể truy vết:** `ruleId` giúp giải thích vì sao phí bằng 0 hay 1.800 cent.
- **Có phiên bản:** `policyVersion` giúp biết báo giá được tính theo quy tắc nào.
- **Có lỗi khi không bao phủ:** đầu vào mới không bị lặng lẽ gán một khoản phí tùy tiện.

Bảng này phù hợp vì **các nhánh đều trả một giá trị phí và không có I/O**. Nếu kết quả cần gọi dịch vụ vận chuyển, lấy tỷ giá, lưu transaction hoặc phát event, nên tách **phần ra quyết định thuần** khỏi **phần thực thi tác dụng phụ**. Không đưa các callback network tùy ý vào mỗi hàng chỉ để biến bảng thành một "engine" tổng quát.

### 5.2. Một điểm giới hạn kỹ thuật cần nhớ

`readonly ShippingRule[]` ở TypeScript chủ yếu ngăn việc sửa bảng **qua những tham chiếu được khai báo readonly tại compile time**. Nó không tự tạo tính bất biến runtime tuyệt đối. Trong ví dụ, `RULES` là hằng nội bộ, không export, và hàm chỉ đọc. Nếu chính sách được nạp từ file/DB hoặc có API cập nhật runtime, cần thêm **validation, đóng gói quyền ghi, snapshot và cơ chế phiên bản** trước khi nhiều request dùng chung.

Giữ bảng dữ liệu bất biến trong module còn giúp tránh việc một request vô tình thay luật của request khác. Nếu thay chính sách động, phải xác định **khi nào snapshot v3 chuyển sang v4** và cách giữ nhất quán trong một giao dịch.

## 6. Kết nối các bên gọi với quyết định tập trung

Mỗi caller vẫn sở hữu nhiệm vụ riêng, nhưng không tự viết lại **điều kiện quyết định phí**.

~~~ts
// shipping-entry.ts
import {
  decideShipping,
  type ShippingInput,
  type ShippingDecision,
} from "./shipping-policy";

// Checkout dùng cùng chính sách để tính tổng phí thực.
export function checkoutShippingFee(
  input: ShippingInput
): number {
  return decideShipping(input).feeCents;
}

// Preview dùng cùng policy; có thể cần hiển thị lý do.
export function previewShippingDecision(
  input: ShippingInput
): ShippingDecision {
  return decideShipping(input);
}
~~~

Nếu một API preview cũ trả `number`, có thể **giữ nguyên chữ ký đó** bằng một adapter gọi `decideShipping(input).feeCents` trong lúc di chuyển consumer. Không đổi kiểu trả về hoặc thay đồng bộ bằng bất đồng bộ chỉ vì muốn tập trung điều kiện.

Tương tự, API checkout **phải thực hiện quyết định có thẩm quyền** dựa trên dữ liệu đã xác thực; không được tin khoản phí mà frontend gửi lên chỉ vì frontend gọi cùng bảng.

### 6.1. Đường đi trước và sau

~~~mermaid
flowchart TD
    subgraph Before["Trước: quy tắc bị phân tán"]
      A["Checkout"] --> A1["if/else phí vận chuyển A"]
      B["Preview"] --> B1["if/else phí vận chuyển B"]
      C["Support tool"] --> C1["if/else phí vận chuyển C"]
    end
    subgraph After["Sau: một nguồn quyết định"]
      D["Checkout"] --> P["Shipping Policy v3 / Decision Table"]
      E["Preview"] --> P
      F["Support tool"] --> P
      P --> O["ShippingDecision<br/>fee, ruleId, version"]
    end
~~~

Đường đi sau giúp mọi caller **dùng chung một quy tắc** khi chúng thực sự cùng hợp đồng. Các bước hiển thị, lưu đơn, audit, kiểm tra quyền hoặc gửi thông báo vẫn được đặt ở đúng bên gọi. Mục tiêu là giảm **nơi quyết định**, không phải tạo một class làm tất cả.

## 7. Kiểm thử bảng quyết định: không chỉ kiểm tra một trường hợp

Bảng quyết định mạnh ở khả năng chuyển những hàng đã được xác nhận thành **test có cấu trúc**. Bộ test cần kiểm tra **ngưỡng, thứ tự ưu tiên, độ bao phủ, trường hợp không hợp lệ và nhất quán giữa caller**.

### 7.1. Test những ca độc lập từ đặc tả nghiệp vụ

Ví dụ Vitest cho `shipping-policy.ts`:

~~~ts
// shipping-policy.test.ts
import { describe, expect, it } from "vitest";
import {
  decideShipping,
  type ShippingInput,
} from "./shipping-policy";

const scenarios: Array<{
  name: string;
  input: ShippingInput;
  feeCents: number;
  ruleId: string;
}> = [
  {
    name: "VIP nội địa thường dưới ngưỡng",
    input: {
      destination: "domestic",
      delivery: "standard",
      tier: "vip",
      subtotalCents: 4_999,
    },
    feeCents: 500,
    ruleId: "domestic-standard-base",
  },
  {
    name: "VIP nội địa thường tại ngưỡng",
    input: {
      destination: "domestic",
      delivery: "standard",
      tier: "vip",
      subtotalCents: 5_000,
    },
    feeCents: 0,
    ruleId: "domestic-standard-vip-free",
  },
  {
    name: "khách thường dưới ngưỡng",
    input: {
      destination: "domestic",
      delivery: "standard",
      tier: "regular",
      subtotalCents: 7_499,
    },
    feeCents: 500,
    ruleId: "domestic-standard-base",
  },
  {
    name: "khách thường tại ngưỡng",
    input: {
      destination: "domestic",
      delivery: "standard",
      tier: "regular",
      subtotalCents: 7_500,
    },
    feeCents: 0,
    ruleId: "domestic-standard-regular-free",
  },
  {
    name: "VIP giao nhanh không được miễn phí",
    input: {
      destination: "domestic",
      delivery: "express",
      tier: "vip",
      subtotalCents: 20_000,
    },
    feeCents: 1_800,
    ruleId: "domestic-express",
  },
  {
    name: "quốc tế tiêu chuẩn vẫn tính phí",
    input: {
      destination: "international",
      delivery: "standard",
      tier: "vip",
      subtotalCents: 20_000,
    },
    feeCents: 2_500,
    ruleId: "international-standard",
  },
  {
    name: "quốc tế giao nhanh",
    input: {
      destination: "international",
      delivery: "express",
      tier: "regular",
      subtotalCents: 0,
    },
    feeCents: 4_500,
    ruleId: "international-express",
  },
];

describe("Shipping Policy v3", () => {
  for (const row of scenarios) {
    it(row.name, () => {
      const result = decideShipping(row.input);
      expect(result.feeCents).toBe(row.feeCents);
      expect(result.ruleId).toBe(row.ruleId);
      expect(result.policyVersion).toBe("shipping-v3");
    });
  }

  it("từ chối tổng tiền sai", () => {
    expect(() => decideShipping({
      destination: "domestic",
      delivery: "standard",
      tier: "vip",
      subtotalCents: -1,
    })).toThrow("Invalid subtotal in cents");

    expect(() => decideShipping({
      destination: "domestic",
      delivery: "standard",
      tier: "vip",
      subtotalCents: Number.NaN,
    })).toThrow("Invalid subtotal in cents");
  });
});
~~~

Test này xác minh **mã hàng quyết định**, không chỉ số phí. Với một thay đổi ưu tiên làm phí vẫn bằng 0 nhưng khớp hàng khác, phép kiểm tra `ruleId` có thể báo thay đổi semantics hoặc nguồn giải thích cần review.

### 7.2. Test độ bao phủ trên tích Descartes của các chiều hợp lệ

Nếu tập `destination`, `delivery` và `tier` hữu hạn, có thể kiểm tra mọi tổ hợp với các điểm đại diện quanh ngưỡng:

~~~ts
import { expect, it } from "vitest";
import { decideShipping } from "./shipping-policy";

it("mọi tổ hợp hợp lệ đều có hàng chính sách", () => {
  const destinations = ["domestic", "international"] as const;
  const deliveries = ["standard", "express"] as const;
  const tiers = ["regular", "vip"] as const;
  const subtotals = [0, 4_999, 5_000, 7_499, 7_500, 20_000];

  for (const destination of destinations) {
    for (const delivery of deliveries) {
      for (const tier of tiers) {
        for (const subtotalCents of subtotals) {
          const result = decideShipping({
            destination, delivery, tier, subtotalCents,
          });
          expect(Number.isSafeInteger(result.feeCents)).toBe(true);
          expect(result.feeCents).toBeGreaterThanOrEqual(0);
          expect(result.ruleId.length).toBeGreaterThan(0);
        }
      }
    }
  }
});
~~~

Bộ kiểm tra bao phủ này có **2 × 2 × 2 × 6 = 48** tổ hợp đại diện. Nó giúp phát hiện thiếu hàng hoặc exception bất ngờ trong miền đã chọn, **không chứng minh phí của mọi trường hợp đúng nghiệp vụ**. Cần giữ các test có kỳ vọng độc lập như mục 7.1, nhất là ca tại ngưỡng.

### 7.3. Test các bên gọi cùng dùng một quyết định

~~~ts
import { describe, expect, it } from "vitest";
import { decideShipping } from "./shipping-policy";
import {
  checkoutShippingFee,
  previewShippingDecision,
} from "./shipping-entry";

describe("checkout và preview dùng cùng Shipping Policy v3", () => {
  it("cùng kết quả cho VIP 6.000 cent", () => {
    const input = {
      destination: "domestic",
      delivery: "standard",
      tier: "vip",
      subtotalCents: 6_000,
    } as const;

    const expected = decideShipping(input);
    expect(expected.feeCents).toBe(0);
    expect(checkoutShippingFee(input)).toBe(expected.feeCents);
    expect(previewShippingDecision(input)).toEqual(expected);
  });
});
~~~

Đây là **test nhất quán của adapter/caller**. Nếu cả hai gọi cùng một hàm đang sai công thức, test này có thể vẫn pass; vì vậy phải kết hợp với **test nghiệp vụ độc lập**, contract test và đánh giá chính sách. Không dùng "hai đường trả giống nhau" làm bằng chứng duy nhất rằng cả hai đều đúng.

## 8. Những lỗi thiết kế ngay trong bảng quyết định

Bảng quyết định không tự động loại bỏ code smell. Nó có thể tạo một nơi tập trung **rất khó hiểu** nếu thiếu kỷ luật về điều kiện, ưu tiên và phiên bản.

### 8.1. Hàng trùng/đè nhau không có ưu tiên rõ

Ví dụ:

~~~text
Hàng A: domestic + standard + VIP + subtotal >= 5000 → phí 0
Hàng B: domestic + standard + any + subtotal >= 0   → phí 500
~~~

Ở 6.000 cent, **cả A và B đều khớp**. Nếu engine duyệt từ dưới lên hoặc dùng cấu trúc không giữ thứ tự, kết quả có thể thay đổi. Trong ví dụ mục 5, thứ tự từ trên xuống được quy định rõ, nên A thắng B.

Cần quyết định rõ một trong hai mô hình:

- **First match wins:** thứ tự/priority là một phần hợp đồng và cần test.
- **Các hàng không được giao nhau:** hệ thống từ chối hoặc báo lỗi khi hai hàng cùng khớp.
- **Nhiều rule có thể áp dụng:** có thuật toán kết hợp kết quả (ví dụ cộng phụ phí, chọn mức cao nhất), được định nghĩa tường minh.

**Không được vô tình kết hợp cả ba mô hình.** Khi bảng được nạp từ DB, thứ tự truy vấn không có `ORDER BY` không nên được xem là độ ưu tiên ổn định.

### 8.2. Fallback quá rộng che khoảng trống nghiệp vụ

~~~ts
// Anti-pattern: trả phí miễn phí cho mọi trường hợp không nhận diện.
return { feeCents: 0, ruleId: "default" };
~~~

Khi thêm khu vực `remote-island` mà quên cập nhật bảng, fallback này có thể miễn phí ngoài ý muốn. Tùy nghiệp vụ, fallback nên là **một hàng cụ thể được phê duyệt** hoặc một lỗi có thể xử lý. Ví dụ module đang throw khi không hàng nào khớp.

### 8.3. Hàng chết bị che bởi hàng đứng trước

Nếu hàng `domestic + standard + any + min=0` đứng **trước** hàng VIP miễn phí, mọi đơn nội địa tiêu chuẩn sẽ khớp hàng mặc định và **hàng VIP không bao giờ được chọn**. Đây là một dạng **unreachable rule** dù file bảng trông rất đầy đủ.

Giải pháp: test ở ngưỡng và mã `ruleId`, kiểm tra độ ưu tiên/độ che phủ khi thêm hàng, và review những hàng cùng điều kiện tổng quát. Có thể viết static validator cho bảng nếu cấu trúc đủ lớn.

### 8.4. Quá nhiều hàng do nhân chéo các chiều không độc lập

Nếu có 10 hạng khách, 12 vùng, 4 hình thức giao và 6 trạng thái đơn, một bảng phẳng với mọi tổ hợp có thể bùng nổ. Khi đó nên:

- Tách các **quyết định thực sự độc lập** (ví dụ tính vùng, xác định ưu đãi, tính phụ phí);
- Dùng các rule có điều kiện được nhóm rõ với ý nghĩa "bất kỳ";
- Dùng policy object/strategy với tên nghiệp vụ cho những biến thể có hành vi riêng;
- Xác định bước xử lý và dữ liệu trung gian thay vì nhồi mọi điều kiện vào một bảng.

Không dùng một **God Table** chứa phân quyền, thuế, vận chuyển, hoàn tiền và email chỉ vì chúng đều có điều kiện. Đó có thể là **Large Class/Speculative Generality** dưới hình thức dữ liệu.

### 8.5. Quy tắc dữ liệu và quy tắc có tác dụng phụ

Bảng quyết định ở ví dụ trả **giá trị thuần**. Nếu mỗi hàng lại chứa một callback ghi DB, gửi mail hoặc trừ tồn kho, thứ tự khớp và retry trở nên liên quan giao dịch. Khi đó cần xác định nơi **quyết định** và nơi **thực hiện hành động**, cùng hợp đồng lỗi và idempotency. Một rule engine không tự giải quyết transaction hay bảo mật.

## 9. Phiên bản, thời điểm và tính nhất quán của chính sách

Một bảng có thể là nguồn chân lý cho **báo giá hiện hành**, nhưng không được tự động dùng lại để tính số tiền cho mọi **giao dịch lịch sử**.

### 9.1. Current decision và snapshot đã chốt

| Tình huống | Dữ liệu có thẩm quyền | Cách xử lý |
| --- | --- | --- |
| Xem trước phí cho đơn chưa chốt | Policy hiện hành được chọn cho request | Tính mới bằng bảng và ghi `policyVersion` |
| Checkout sắp xác nhận | Policy được chọn theo hợp đồng tại bước chốt | Có thể phải tính lại và kiểm tra giá đã hiển thị |
| Đơn đã phát hành | Phí và policy version đã ghi nhận | Hiển thị snapshot; không tính lại bằng bảng hiện hành |
| Thay đổi chính sách v3 → v4 | Quyết định phê duyệt, thời điểm hiệu lực | Chỉ áp dụng theo quy tắc migration/time đã thống nhất |
| Kiểm toán hóa đơn cũ | Snapshot đầu vào, version và kết quả đã chốt | Tái hiện khi đủ thông tin; không tùy tiện ghi đè |

Một thay đổi từ VIP 5.000 sang 4.000 cent có thể hợp lệ cho đơn **mới**, nhưng không nên làm thay số tiền lịch sử trên hóa đơn đã phát hành. Đây không phải lý do để quay lại viết `if/else` rải rác; có thể cần **bảng theo phiên bản** hoặc các value object snapshot được lưu phù hợp.

### 9.2. Chính sách phụ thuộc tenant hoặc chiến dịch

Nếu mỗi tenant có ngưỡng riêng, không nên thay một biến global `currentThreshold` khi xử lý từng tenant. Thay vào đó, ranh giới ứng dụng xác định **policy snapshot của tenant đã được xác thực** và chuyển nó cho bộ quyết định phù hợp.

Trong trường hợp ấy, có thể có:

- Một **hợp đồng chung về dạng rule** và một thuật toán đánh giá;
- Nhiều **bộ rule có phiên bản riêng** theo tenant/chiến dịch;
- Test chung cho tính đúng đắn của engine và test đặc tả cho từng bộ rule.

Chia sẻ cách *đánh giá* không nhất thiết là chia sẻ cùng *dữ liệu chính sách*. Không đưa tất cả các mức ngưỡng của nhiều tenant vào một hằng số toàn cục dễ bị ghi đè.

### 9.3. Bảng trong DB không phải nguồn chân lý nếu mọi caller còn override

Một bảng tập trung trong database chưa giải quyết được gì nếu checkout có `if (vip) overrideFee = 0`, preview vẫn tự tính phí khác và worker hoàn tiền dùng một file JSON riêng. Phải tìm **mọi điểm ra quyết định** và xác định ngoại lệ nào thật sự là hợp đồng riêng.

Điều nên tập trung là **chỗ sở hữu chính sách**. Database chỉ là một cách lưu chính sách; mọi consumer phải có cách dùng đúng version và tránh tự diễn giải lại điều kiện.

## 10. Từng bước chuyển từ điều kiện phân tán sang nguồn quyết định

~~~mermaid
flowchart TD
    A["Thấy các if/switch tương tự ở nhiều nơi"] --> B["Lập bản đồ caller, policy và lý do thay đổi"]
    B --> C{"Thật sự cùng quyết định và cùng version?"}
    C -- "Không" --> D["Giữ policy độc lập; có thể chia sẻ phép toán thuần"]
    C -- "Có" --> E["Viết bảng ca biên và characterization tests"]
    E --> F{"Hành vi hiện tại có lệch yêu cầu?"}
    F -- "Có" --> G["Xác nhận policy và sửa bug có chủ đích"]
    F -- "Không" --> H["Giữ hợp đồng hiện hành"]
    G --> I["Đặt quyết định thuần ở một nguồn sở hữu"]
    H --> I
    I --> J["Khai báo ưu tiên, độ bao phủ và version"]
    J --> K["Chuyển từng caller qua adapter nếu cần"]
    K --> L["Test nghiệp vụ, caller, API và các trường hợp không khớp"]
    L --> M{"Giảm nơi sửa, không tạo coupling sai?"}
    M -- "Có" --> N["Chấp nhận và theo dõi thay đổi"]
    M -- "Không" --> O["Điều chỉnh ranh giới/hoàn tác"]
~~~

**Bước 1 — Lập danh mục các điều kiện liên quan.** Đọc những nơi tính phí, điều kiện miễn phí, cấu hình, SQL, frontend và batch. Ghi owner, version, đầu vào, đầu ra, side effect và consumer. Không suy từ vài dòng giống nhau rằng tất cả cùng một luật.

**Bước 2 — Xác định policy có thẩm quyền.** Tìm tài liệu yêu cầu, quyết định nghiệp vụ, lịch sử PR và các test được phê duyệt. Nếu các caller đang cho kết quả khác nhau, làm rõ trường hợp nào đúng trước.

**Bước 3 — Tạo bảng quyết định trên giấy.** Liệt kê các chiều và các hàng với điều kiện, kết quả, ưu tiên, fallback và các trường hợp không hợp lệ. Đừng vội viết engine.

**Bước 4 — Tạo lưới test.** Ghi nhận hành vi cũ, bổ sung test kỳ vọng từ chính sách độc lập. Với ngưỡng số, kiểm tra **ngay dưới, tại, trên ngưỡng**; với rule overlap, kiểm tra rõ hàng thắng.

**Bước 5 — Tách decision khỏi effect.** Đặt phép quyết định thuần vào module có tên nghiệp vụ; để caller tiếp tục sở hữu lưu đơn, audit, hiển thị và xử lý lỗi theo hợp đồng của mình.

**Bước 6 — Chuyển dần các bên gọi.** Có thể dùng adapter để giữ API cũ. Không thay tất cả chữ ký công khai hoặc thay sync thành async trong một đợt dọn điều kiện nếu chưa có kế hoạch tương thích.

**Bước 7 — Đánh giá bằng chi phí thay đổi.** Một yêu cầu đổi ngưỡng cần sửa bao nhiêu nơi sở hữu quyết định? Có phát sinh một `RuleEngineManager` quá tổng quát hay hàng loạt cờ mới không? Test có chỉ rõ tại sao một hàng khớp không?

## 11. Chọn giữa bảng quyết định, hàm thuần và đa hình

| Cấu trúc | Khi nào thích hợp | Rủi ro nếu lạm dụng |
| --- | --- | --- |
| **Hàm thuần với guard clause** | Ít nhánh, quy tắc đơn giản, dễ đọc trực tiếp | Các caller có thể sao chép hàm hoặc viết lại logic |
| **Bảng quyết định** | Nhiều tổ hợp, điều kiện và kết quả có thể liệt kê rõ | Ưu tiên mơ hồ, hàng bị che, bảng quá lớn |
| **Value object / domain method** | Quyết định liên quan bất biến của một đối tượng | Đặt I/O hoặc chính sách ngoài phạm vi vào entity |
| **Policy/Strategy** | Có các biến thể thực sự độc lập hoặc hành vi khác nhau | Speculative Generality, quá nhiều lớp và factory |
| **State machine** | Trọng tâm là chuyển trạng thái và trình tự hợp lệ | Nhầm quyết định trạng thái với bảng cấu hình phí |
| **Rule engine chuyên dụng** | Có số lượng rule lớn, thay đổi động, cần quản trị/giải thích | Chi phí vận hành, debug, phiên bản và quyền cập nhật |
| **Giữ riêng** | Các chính sách có chủ sở hữu/lý do thay đổi độc lập | Có thể lặp một phép toán nhỏ nhưng tránh coupling sai |

**Đừng dùng bảng chỉ để giảm số lượng `if`.** Nếu bảng yêu cầu một ngôn ngữ điều kiện tự chế, callback tùy ý, reflection và nhiều loại priority nhưng chỉ có ba dòng nghiệp vụ, chi phí thiết kế có thể lớn hơn lợi ích. Chọn abstraction nhỏ nhất có thể được mô tả, kiểm tra và thay đổi dễ dàng.

### 11.1. Một phần chung, một phần khác biệt

Hai luồng có thể cùng dùng **kết quả tính phí**, nhưng checkout cần chốt số tiền và ghi giao dịch, còn preview chỉ cần hiển thị. Thay vì gộp toàn bộ hai use case, chia sẻ:

~~~text
Input hợp lệ + PolicySnapshot
             |
             v
  decideShipping(input) — hàm thuần
             |
      ShippingDecision
          /       \
         v         v
 Checkout flow   Preview flow
 (lưu/chốt)      (hiển thị)
~~~

Hai use case vẫn có trách nhiệm riêng. Đây là cách giảm trùng lặp **tri thức quyết định** mà không biến mọi hành vi thành một class lớn hoặc khiến frontend sở hữu quyền tính phí cuối cùng.

## 12. Chỉ số và bằng chứng khi đánh giá kết quả refactoring

| Bằng chứng/chỉ số | Giúp đánh giá điều gì? | Giới hạn |
| --- | --- | --- |
| **Số nơi duy trì một điều kiện nghiệp vụ** | Quy tắc đã có một nguồn chân lý hay vẫn lặp? | Không tính những adapter hiển thị không tự quyết định |
| **Co-change của các file** | Một thay đổi ngưỡng có thường kéo theo sửa nhiều nơi? | Nhiều adapter vẫn có thể cần đổi vì protocol hợp lệ |
| **Bug do quyết định lệch** | Có lịch sử preview/checkout tính khác nhau không? | Bug có thể do dữ liệu đầu vào hoặc policy version khác |
| **Số hàng và số chiều của bảng** | Độ lớn/độ phức tạp của chính sách | Không có ngưỡng chuẩn "bao nhiêu hàng là xấu" |
| **Overlap, shadowed và uncovered rules** | Có luật bị che hoặc trường hợp không khớp? | Validator tự động cần hiểu đúng semantics priority |
| **Boundary test coverage** | Các ngưỡng và ưu tiên quan trọng có được bảo vệ? | Coverage cao không chứng minh kỳ vọng nghiệp vụ đúng |
| **Contract tests giữa consumer** | Caller cũ dùng đúng API, lỗi, kết quả và version không? | Không thay test đặc tả độc lập của policy |
| **Thời gian review/change** | Developer tìm đúng nơi sửa và hiểu nguyên nhân dễ hơn? | Phụ thuộc độ quen codebase và loại yêu cầu |
| **Số mode/cờ của engine** | Abstraction có đang ôm nhiều chính sách không liên quan? | Có thể cần nhiều biến thể thật sự trong miền lớn |

Ví dụ đánh giá trước/sau:

- **Trước:** đổi ngưỡng VIP phải cập nhật ba đoạn `if` trong checkout, preview, support; đã có một bug khi một nơi bị quên.
- **Sau:** sửa một hàng trong policy và một tập test nghiệp vụ; mỗi caller dùng cùng kết quả theo hợp đồng.

Đó là bằng chứng về **giảm phạm vi tri thức phải đồng bộ**, không phải chỉ giảm số dòng code. Nếu sau thay đổi mỗi caller vẫn override bảng bằng nhiều nhánh riêng, vấn đề phân tán chưa được giải quyết.

## 13. Bài tập phân biệt tập trung và phân tán

### Tình huống A — Ba nơi tính phí, một nơi lệch ngưỡng

Checkout miễn phí nội địa tiêu chuẩn cho VIP từ 5.000 cent, preview từ 7.500 cent và support từ 5.000 cent. Tài liệu policy v3 xác nhận 5.000 cent.

**Câu hỏi:** nên sửa thế nào để vừa chữa lỗi vừa ngăn tái phát?

**Gợi ý:** ghi nhận khác biệt, bổ sung test VIP 4.999/5.000/6.000 cent, sửa lỗi preview theo policy được xác nhận và chuyển mọi consumer dùng một hàm quyết định. Gắn version và mã rule nếu cần truy vết. Không gọi việc đổi 500 thành 0 ở preview là "refactor không đổi hành vi".

### Tình huống B — Hai chính sách cùng mức 10%

Chương trình tích điểm và chương trình hoàn phí đều dùng `Math.round(amount * 0.1)`. Marketing quản lý tích điểm; bộ phận tài chính quản lý hoàn phí.

**Câu hỏi:** có nên tạo `SHARED_RATE = 0.1` cho cả hai?

**Gợi ý:** chưa. Hai chính sách có thể tình cờ cùng mức và đổi độc lập. Có thể chia sẻ một hàm toán học tính tỷ lệ với hợp đồng làm tròn rõ, nhưng giữ **nguồn chính sách và tỷ lệ** độc lập.

### Tình huống C — Bảng có default đứng đầu

Bảng duyệt từ trên xuống, hàng đầu là `domestic + standard + any + min 0 → 500`, hàng tiếp theo là `domestic + standard + VIP + min 5.000 → 0`.

**Câu hỏi:** lỗi là gì, test nào phát hiện?

**Gợi ý:** hàng chung che hàng VIP, khiến hàng VIP không được chọn. Test VIP tại 5.000 cent với `ruleId`/phí mong đợi sẽ fail. Cần sửa ưu tiên hoặc dùng hệ thống phát hiện rule shadowing.

### Tình huống D — Giao diện hiển thị quyền và backend kiểm tra quyền

UI ẩn nút xóa đối với user không phải admin. Backend cũng kiểm tra quyền xóa theo vai trò, trạng thái tài nguyên và tenant. Một người đề nghị chỉ để UI kiểm tra quyền để tránh duplication.

**Gợi ý:** UI không phải ranh giới bảo mật. Backend phải kiểm tra quyền trên dữ liệu đáng tin, vào đúng thời điểm thao tác. Có thể dùng cùng mô tả khả năng thao tác để hỗ trợ UX nhưng không bỏ enforcement. Test cả request trực tiếp không qua UI.

### Tình huống E — Một bảng quyết định cho mọi công việc

Team tạo một bảng lớn chứa quy tắc thuế, vận chuyển, gửi email và đổi trạng thái đơn. Để dùng chung, mỗi hàng có các cờ `performPayment`, `notifyUser`, `applyTax` và callback I/O.

**Gợi ý:** một bảng duy nhất có thể trộn nhiều lý do thay đổi và tác dụng phụ. Phân theo quyết định có chủ sở hữu thực, giữ orchestration và transaction boundary ở use case. Nhiều hàm/bảng nhỏ đúng miền thường rõ hơn một generic engine.

### Tình huống F — Chính sách lịch sử khác chính sách hiện hành

Ngày phát hành đơn, khách VIP được miễn phí từ 7.500 cent. Hôm nay policy v3 áp dụng 5.000 cent. Bộ phận báo cáo muốn tính lại mọi đơn bằng bảng v3 để "thống nhất".

**Gợi ý:** hóa đơn đã chốt phải dùng phí lịch sử hoặc đủ dữ liệu và phiên bản policy đúng thời điểm. Không đưa mọi bản ghi vào quy tắc hiện hành. Tập trung policy không đồng nghĩa xóa thông tin phiên bản và snapshot.

### Tình huống G — Thêm một giá trị enum nhưng có fallback

Ứng dụng thêm `destination = "remote-island"` nhưng rule engine trả `feeCents = 0` cho mọi trường hợp không khớp.

**Gợi ý:** fallback miễn phí có thể che chính sách chưa xác định. Validate tập giá trị và buộc có rule/đặc tả cho khu vực mới trước khi mở tính năng. Test coverage với mọi enum và trường hợp không khớp.

### Tình huống H — Phí động từ dịch vụ vận chuyển

Phí giao hàng phụ thuộc phản hồi của nhà vận chuyển, thời hạn báo giá và trọng lượng hàng. Developer muốn viết mọi thứ thành hàng bảng với một biểu thức truy vấn HTTP trong mỗi hàng.

**Gợi ý:** bảng có thể quyết định **nhà vận chuyển/chiến lược** cần hỏi hoặc tiêu chí chọn, nhưng lời gọi HTTP, timeout, retry, thời điểm hiệu lực và lưu snapshot cần có ranh giới riêng. Không giấu I/O trong một bảng tưởng như thuần.

## 14. Checklist khi review điều kiện lặp lại

- [ ] Đã xác định **quy tắc nghiệp vụ nào** bị lặp, không chỉ đếm các `if` giống nhau.
- [ ] Đã kiểm tra các caller có thực sự cùng **đầu vào, kết quả, thời điểm và lý do thay đổi**.
- [ ] Đã phân biệt **phép quyết định thuần** với orchestration, validation, audit và tác dụng phụ.
- [ ] Đã xác định **nguồn có thẩm quyền** và chủ sở hữu chính sách trước khi gộp.
- [ ] Đã viết bảng gồm các chiều đầu vào, hàng điều kiện, kết quả, ưu tiên, fallback và version.
- [ ] Đã kiểm tra hàng **overlap, shadowed, uncovered** và trường hợp không hợp lệ.
- [ ] Đã test ngưỡng **ngay dưới / tại / trên**, rule thắng và `policyVersion`.
- [ ] Đã có **test kỳ vọng nghiệp vụ độc lập** thay vì chỉ so sánh hai caller dùng chung một implementation.
- [ ] Đã phân biệt **bug fix** với refactoring giữ nguyên hành vi và kế hoạch thay đổi public API.
- [ ] Đã bảo vệ dữ liệu lịch sử, phiên bản chính sách, quyền tenant và nguồn đầu vào đáng tin.
- [ ] Đã tránh tạo God Table, rule engine quá tổng quát hoặc chia sẻ hai chính sách độc lập.
- [ ] Đã đánh giá số nơi phải sửa, lỗi lệch quy tắc và khả năng đọc/kiểm thử sau thay đổi.

### Ghi nhớ

**Điều kiện lặp lại trở thành code smell khi cùng một quyết định nghiệp vụ được duy trì phân tán và các bên gọi có thể cho kết quả khác nhau sau một lần đổi chính sách.** Bảng quyết định tập trung giúp thể hiện đầy đủ các trường hợp, thứ tự ưu tiên, phiên bản và một nguồn chân lý; nhưng chỉ thích hợp khi các hàng thực sự thuộc cùng trách nhiệm. Hãy kiểm chứng ngữ nghĩa và các ca biên trước khi gộp, tách bug fix khỏi refactoring, giữ tác dụng phụ ở đúng use case và dùng test độc lập để bảo đảm bảng đang thực hiện **đúng quy tắc**, không chỉ cho mọi caller cùng một kết quả.
