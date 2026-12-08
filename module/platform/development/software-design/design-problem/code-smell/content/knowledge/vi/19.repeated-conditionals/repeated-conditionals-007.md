# Giữ cấu trúc điều kiện khi các trường hợp ít, rõ và ổn định

Trong một buổi review, lập trình viên thấy `switch (deliveryMode)` gồm ba nhánh `PICKUP`, `STANDARD` và `EXPRESS`. Họ đề xuất thay bằng `DeliveryStrategy`, ba class con, factory và dependency injection vì đã nghe rằng “nhiều điều kiện là code smell”. Nhưng các lựa chọn giao hàng đó đã ổn định, mỗi nhánh chỉ mô tả vài giá trị và mọi hành vi nằm gọn trong một hàm dễ đọc. Thay thế toàn bộ bằng hệ thống đa hình có thể khiến người bảo trì phải mở nhiều file hơn chỉ để sửa một mức phí.

Đó là lý do cần chẩn đoán **Repeated Conditionals** (*điều kiện lặp lại*) có ngữ cảnh. Cấu trúc `if/else` hay `switch` **không tự nó là vấn đề**. Rủi ro xuất hiện khi **cùng một quyết định về loại/trạng thái bị lặp ở nhiều nơi, các nhánh lớn dần, quy tắc phân tán hoặc mỗi biến thể phải sửa ở hàng loạt file**. Ngược lại, với **ít trường hợp, dễ hiểu, chung một chỗ và ít thay đổi**, giữ điều kiện tường minh có thể là thiết kế đơn giản và đúng nhất.

Bài thuộc chương **Điều kiện lặp lại** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module rèn nhận diện **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, kiểm chứng bằng **ngữ cảnh, test và chỉ số** rồi chọn refactoring thay vì sửa máy móc. Bài này tập trung vào khả năng **quyết định khi nào nên giữ cấu trúc điều kiện**, khi nào chỉ cần tập trung hóa một quy tắc và khi nào mới cần Strategy, State hoặc polymorphism.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **một điều kiện rõ ràng** với **một quyết định bị lặp lại và phân tán**.
2. Đánh giá số lượng nhánh, sự ổn định, quyền sở hữu, sự thay đổi cùng nhau và chi phí đọc hiểu.
3. Viết `if`/`switch` theo cách **tường minh, đầy đủ nhánh, có kiểm chứng đầu vào**, không rơi vào default âm thầm.
4. Giữ một chính sách có ít trường hợp trong **một hàm hoặc bảng ánh xạ nhỏ** khi đó là thiết kế phù hợp.
5. Dùng test đặc tả, test biên, lịch sử thay đổi và bằng chứng bảo trì để **bảo vệ quyết định không refactor**.
6. Nhận biết tín hiệu cần đánh giá lại: nhiều nơi cùng sửa, nhánh chứa side effect, biến thể có vòng đời độc lập hoặc extension point thật.

## 1. Điều kiện là công cụ diễn đạt quyết định, không phải lỗi thiết kế

`if` và `switch` là cấu trúc điều khiển bình thường. Chúng diễn đạt trực tiếp một lựa chọn hữu hạn:

~~~typescript
function isEligibleForWelcomeGift(orderCount: number): boolean {
  return orderCount === 0;
}

function greetingForLocale(locale: "vi" | "en"): string {
  if (locale === "vi") return "Xin chào";
  return "Hello";
}
~~~

Không có lợi ích hiển nhiên khi tạo `GreetingStrategyFactory` và hai class chỉ để trả hai chuỗi. Nếu hợp đồng của hàm là hai ngôn ngữ đã được cố định và nhánh dễ hiểu, `if` hiện rõ **ý định và toàn bộ lựa chọn** ngay nơi gọi.

Trong cùng lúc, câu điều kiện có thể đáng điều tra nếu những quy tắc của nó **bị chép lại**:

~~~typescript
// Một nơi xác định phí.
if (mode === "EXPRESS") feeVnd = 60_000;

// Một nơi khác tự kiểm tra mode để suy luận cùng phí.
if (mode === "EXPRESS") expectedFeeVnd = 60_000;

// Một job nữa cũng lưu bản sao bảng phí.
if (mode === "EXPRESS") reportFeeVnd = 60_000;
~~~

Ở ví dụ này, câu hỏi không phải “có ba `if` không?”, mà là: **ba nơi có đang triển khai cùng biểu phí, theo cùng phiên bản hiệu lực và phải thay đổi đồng bộ không?** Nếu đúng, vấn đề là **trùng tri thức nghiệp vụ và phân tán trách nhiệm**. Kỹ thuật sửa đầu tiên có thể chỉ là **một hàm tính phí chung**, chưa cần đa hình.

### 1.1. Phân biệt ba hình thức thường bị lẫn

| Tình huống | Quan sát | Câu hỏi trọng tâm |
| --- | --- | --- |
| **Một điều kiện cục bộ** | Một `if` hoặc `switch` ngay trong một thao tác | Người đọc có hiểu toàn bộ quyết định tại chỗ không? |
| **Điều kiện giống nhau ở nhiều nơi** | Nhiều `switch` cùng xét `mode`/`type` | Chúng có cùng **quy tắc** hay chỉ cùng dữ liệu phân loại? |
| **Các biến thể có hành vi độc lập** | Mỗi nhánh có workflow, dependency và lỗi riêng | Những hành vi ấy có nên được cô lập theo loại không? |

Không có quy tắc nào bắt buộc chuyển **mọi `switch`** thành Strategy. Cũng không có quy tắc rằng **ít hơn ba nhánh** thì luôn an toàn: hai nhánh nhưng chứa hàng trăm dòng và transaction khác nhau vẫn có thể cần tách trách nhiệm.

## 2. Tiêu chí để giữ `if`/`switch` thay vì thay bằng abstraction

Giữ cấu trúc điều kiện là một **quyết định thiết kế tích cực**, khi các tín hiệu sau đã được xác nhận:

| Tiêu chí | Dấu hiệu nghiêng về **giữ điều kiện** | Dấu hiệu cần **đánh giá refactoring** |
| --- | --- | --- |
| **Số trường hợp** | Tập nhỏ, được định nghĩa hữu hạn và dễ đọc | Biến thể tăng nhanh, được đăng ký động |
| **Kích thước nhánh** | Mỗi nhánh ngắn và gần như không có side effect | Nhánh dài, có nhiều bước IO/lỗi riêng |
| **Quyền sở hữu quy tắc** | Cùng một nhóm và một hợp đồng rõ | Các loại có owner, lịch phát hành hoặc dependency khác nhau |
| **Tần suất thay đổi** | Ít đổi theo lịch sử và yêu cầu đã biết | Mỗi sprint thêm/sửa nhiều nhánh |
| **Phạm vi phân tán** | Một nơi quyết định và những nơi khác gọi nó | Nhiều module phải nhớ sửa cùng một `switch` |
| **Tính đầy đủ nhánh** | Có union/enum rõ và xử lý hết các trường hợp | Chuỗi `if` dựa trên magic string, fallback khó đoán |
| **Ranh giới hạ tầng** | Hàm thuần hoặc quyết định nhỏ trong một use case | Mỗi loại có gateway/transaction/handler riêng |
| **Hợp đồng mở rộng** | Không có plugin hay caller ngoài yêu cầu runtime selection | Có plugin API, nhiều implementation được nạp động |
| **Chi phí điều hướng** | Một file đủ hiểu quy tắc | Abstraction giúp tách những khối hành vi thật sự lớn |

Chỉ số “ít, rõ, ổn định” mang tính **ngữ nghĩa**. “Ít” là đủ ít để người đọc kiểm tra toàn bộ trong một chỗ. “Rõ” là các trường hợp có tên và điều kiện không mâu thuẫn. “Ổn định” là có bằng chứng về phạm vi và lý do thay đổi, **không phải lời hứa rằng nghiệp vụ sẽ không bao giờ đổi**.

### 2.1. Ba câu hỏi ngắn trước review

1. Nếu thêm một trường hợp mới, nhóm phải sửa **một vị trí có thể dự đoán** hay phải tìm nhiều bản sao?
2. Nếu giữ `switch`, test có thể dễ dàng chứng minh **mọi nhánh và các điều kiện biên** không?
3. Nếu thay bằng Strategy/hierarchy, ta có giảm rủi ro thực tế nào, hay chỉ tạo thêm file, factory và wiring?

Nếu một `switch` đơn giản có một người sở hữu, một nguồn đặc tả, test đầy đủ và không có extension point thật, việc giữ nó thường là phương án có chi phí thấp và minh bạch.

## 3. Ví dụ xuyên suốt: ba phương thức nhận hàng cố định

Giả sử một cửa hàng có đúng ba lựa chọn trong hợp đồng giao hàng hiện tại:

- `PICKUP`: khách tự lấy; phí **0 VND**, không có số ngày giao hàng, không cần địa chỉ giao.
- `STANDARD`: giao thông thường; phí **30.000 VND**, dự kiến **3 ngày**, cần địa chỉ.
- `EXPRESS`: giao nhanh; phí **60.000 VND**, dự kiến **1 ngày**, cần địa chỉ.

Đây là **đặc tả minh họa của bài**, không phải quy tắc của sản phẩm có thật. Phí thuộc một **phiên bản chính sách cố định** trong ví dụ, không phụ thuộc tenant, trọng lượng, khu vực hoặc ngày. Nếu ứng dụng thật có thêm các yếu tố đó, phải đưa chúng vào hợp đồng và cách chọn dữ liệu, chứ không dùng nguyên bảng này.

### 3.1. Mục tiêu của mô hình

Hệ thống cần một hàm cung cấp thông tin của lựa chọn nhận hàng, để màn hình báo giá và bước tạo đơn sử dụng **cùng chính sách**. Chúng ta không cần factory cho nhà cung cấp dịch vụ giao hàng, không cần plugin và không cần một object được tạo mới cho từng loại. Một `switch` tường minh có thể đủ.

~~~typescript
type DeliveryMode = "PICKUP" | "STANDARD" | "EXPRESS";

type DeliveryTerms = Readonly<{
  feeVnd: number;
  estimatedDeliveryDays: number | null;
  requiresAddress: boolean;
}>;

function assertNever(value: never): never {
  throw new Error("Unsupported delivery mode: " + String(value));
}

function deliveryTermsFor(mode: DeliveryMode): DeliveryTerms {
  switch (mode) {
    case "PICKUP":
      return {
        feeVnd: 0,
        estimatedDeliveryDays: null,
        requiresAddress: false
      };
    case "STANDARD":
      return {
        feeVnd: 30_000,
        estimatedDeliveryDays: 3,
        requiresAddress: true
      };
    case "EXPRESS":
      return {
        feeVnd: 60_000,
        estimatedDeliveryDays: 1,
        requiresAddress: true
      };
    default:
      return assertNever(mode);
  }
}
~~~

Hàm này có ba nhánh **không chồng lấn**, mỗi nhánh trả về một record cùng kiểu. Người đọc thấy ngay bảng chính sách. `estimatedDeliveryDays: null` có nghĩa **không áp dụng giao hàng** cho `PICKUP`, khác với số 0 có thể bị hiểu là giao tức thì. `requiresAddress` nói rõ một quyết định khác của chính phương thức nhận hàng.

### 3.2. Vì sao giữ điều kiện ở đây là hợp lý?

- **Số loại hữu hạn:** ba lựa chọn được khai báo bằng union.
- **Hành vi là dữ liệu/logic đơn giản:** không có ba workflow hạ tầng tách biệt.
- **Một nguồn quy tắc:** phí, thời gian và yêu cầu địa chỉ của cùng `DeliveryMode` nằm trong một hàm có chủ sở hữu rõ.
- **Không có biến thể được nạp động:** không cần registry để tìm một class bằng tên.
- **Đầu ra thống nhất:** mọi caller nhận `DeliveryTerms`, không phụ thuộc implementation của một loại cụ thể.
- **Dễ test:** một fixture cho mỗi mode, thêm test cho dữ liệu không hợp lệ ở biên.

Một phiên bản dùng **bảng ánh xạ có kiểu** cũng có thể phù hợp với chính sách chỉ gồm dữ liệu; xem mục 7. Chọn `switch` ở đây vì đề bài muốn làm rõ trường hợp **giữ cấu trúc điều kiện**.

### 3.3. Hàm báo giá dùng lại đúng một nguồn chính sách

~~~typescript
type OrderQuote = Readonly<{
  subtotalVnd: number;
  deliveryFeeVnd: number;
  totalVnd: number;
  estimatedDeliveryDays: number | null;
  requiresAddress: boolean;
}>;

function quoteOrder(
  subtotalVnd: number,
  mode: DeliveryMode
): OrderQuote {
  if (!Number.isSafeInteger(subtotalVnd) || subtotalVnd < 0) {
    throw new Error("Invalid subtotal in VND");
  }

  const terms = deliveryTermsFor(mode);
  const totalVnd = subtotalVnd + terms.feeVnd;
  if (!Number.isSafeInteger(totalVnd)) {
    throw new Error("Total exceeds safe integer range");
  }

  return {
    subtotalVnd,
    deliveryFeeVnd: terms.feeVnd,
    totalVnd,
    estimatedDeliveryDays: terms.estimatedDeliveryDays,
    requiresAddress: terms.requiresAddress
  };
}
~~~

`quoteOrder` không mở thêm ba nhánh để tự tính phí. Nó **gọi một hàm chính sách** đã được kiểm chứng. Hàm này chỉ cộng tiền hàng và phí; không lưu đơn, không gọi hãng vận chuyển, không bảo đảm tồn kho. Việc xác thực đơn giá và số lượng để ra `subtotalVnd` là ranh giới khác; ví dụ chỉ kiểm tra miền số nguyên được đưa vào hàm.

**Điểm cần kiểm tra trong sản phẩm thật:** tổng tiền và phí có được snapshot vào đơn khi tạo không, hay checkout được phép tính lại theo biểu phí hiện hành? Nếu chính sách có version và cam kết giữ giá, việc chỉ gọi `deliveryTermsFor(mode)` tại hai thời điểm khác nhau chưa đủ để bảo toàn báo giá.

## 4. Exhaustive switch: rõ ràng không đồng nghĩa bỏ mặc trường hợp mới

Giữ điều kiện không có nghĩa dùng `default: return 0` để mọi input lạ rơi vào một lựa chọn ngầm. Với dữ liệu miền có tập trường hợp hữu hạn, cần thể hiện **tính đầy đủ**.

### 4.1. `never` giúp phát hiện khi thêm loại trong source code

Ở ví dụ trên, `assertNever(mode)` ở nhánh `default` nhận tham số kiểu `never`. Trong điều kiện TypeScript typecheck đúng và union chỉ có ba giá trị, compiler xác nhận ba case đã xử lý hết.

Nếu mở rộng union:

~~~typescript
type DeliveryMode =
  | "PICKUP"
  | "STANDARD"
  | "EXPRESS"
  | "SAME_DAY";

// Nếu switch deliveryTermsFor() vẫn chỉ có ba case cũ,
// mode tại default sẽ còn khả năng là "SAME_DAY".
// Gọi assertNever(mode) sẽ gây lỗi typecheck.
~~~

Đó là **báo động có chủ đích**: khi thêm một lựa chọn hợp lệ mới, người sửa buộc xem lại logic liên quan. Nó không tự sinh chính sách cho `SAME_DAY`, cũng không tự đảm bảo những dữ liệu đầu vào runtime là hợp lệ.

### 4.2. Đầu vào API là dữ liệu runtime chưa đáng tin cậy

Một HTTP request có thể gửi `"DRONE"` dù TypeScript không khai báo giá trị đó. `as DeliveryMode` chỉ là ép kiểu compile-time, **không** validate JSON.

~~~typescript
function parseDeliveryMode(raw: unknown): DeliveryMode {
  if (
    raw === "PICKUP" ||
    raw === "STANDARD" ||
    raw === "EXPRESS"
  ) {
    return raw;
  }
  throw new Error("Invalid delivery mode");
}

const body: unknown = { delivery_mode: "EXPRESS" };
if (
  typeof body === "object" &&
  body !== null &&
  "delivery_mode" in body
) {
  const mode = parseDeliveryMode(body.delivery_mode);
  const quote = quoteOrder(200_000, mode);
  // quote.totalVnd === 260_000
}
~~~

Ví dụ trên chỉ minh họa parser; handler HTTP thật còn cần schema validation, xác thực, error mapping và kiểu đầu vào rõ. Nếu API V1 đã có định dạng lỗi cụ thể, thêm parser phải **giữ cách trả lỗi của hợp đồng** hoặc dùng lộ trình versioning có chủ đích.

### 4.3. Không lạm dụng default trong nghiệp vụ

~~~typescript
function deliveryFeeUnsafe(mode: string): number {
  switch (mode) {
    case "STANDARD":
      return 30_000;
    case "EXPRESS":
      return 60_000;
    default:
      return 0; // Mode mới hoặc typo tự biến thành nhận hàng miễn phí.
  }
}
~~~

Một `default` âm thầm có thể biến dữ liệu lỗi thành quyết định nghiệp vụ sai. Trong ví dụ, `PICKUP` miễn phí phải là **case tường minh**, còn mode lạ cần được xử lý theo hợp đồng. Không nhất thiết mọi switch đều phải throw: fallback có thể là **chính sách cố ý** (ví dụ ngôn ngữ UI dự phòng), nhưng phải được đặt tên, kiểm chứng và test.

## 5. Điều kiện rõ ràng cũng cần đúng thứ tự và đúng ưu tiên

Với `if/else if`, thứ tự nhánh có thể mang ý nghĩa. Nếu các điều kiện **chồng lấn**, chỉ diễn đạt bằng các `if` mà không nêu thứ tự ưu tiên rất dễ gây hiểu nhầm.

~~~typescript
type Customer = Readonly<{
  active: boolean;
  tier: "STANDARD" | "GOLD";
  points: number;
}>;

function qualifiesForGoldBenefit(customer: Customer): boolean {
  return (
    customer.active &&
    customer.tier === "GOLD" &&
    customer.points >= 500
  );
}
~~~

Ba điều kiện tạo **một khái niệm eligibility**, chưa cần Strategy. Một hàm có tên theo chính sách giúp caller đọc được ý định. Nhưng tên phải đúng: nếu còn giới hạn theo kênh bán hoặc ngày hiệu lực, `qualifiesForGoldBenefit` có thể thiếu điều kiện và cần xác minh đặc tả.

### 5.1. Guard clause giảm lồng nhau

~~~typescript
function allowedDiscountPercent(customer: Customer): number {
  if (!customer.active) return 0;
  if (customer.tier !== "GOLD") return 0;
  if (customer.points < 500) return 0;
  return 10;
}
~~~

Guard clauses phù hợp khi mọi nhánh bị loại sớm có **cùng kết quả hợp đồng**. Nó có thể dễ hiểu hơn:

~~~typescript
function discountPercentNested(customer: Customer): number {
  if (customer.active) {
    if (customer.tier === "GOLD") {
      if (customer.points >= 500) {
        return 10;
      }
    }
  }
  return 0;
}
~~~

Hai ví dụ tương đương với **đặc tả minh họa**. Nhưng nếu mỗi nhánh từ chối phải trả **mã lỗi riêng** hoặc ghi audit, việc gộp chúng thành `return 0` có thể làm mất thông tin. Đổi hình thức điều kiện vẫn phải bảo toàn hợp đồng thực tế.

### 5.2. Đừng biến nhánh độc lập thành `else if` sai

~~~typescript
// Hai tác động có thể cùng xảy ra; không phải hai lựa chọn loại trừ nhau.
if (order.requiresInvoice) {
  scheduleInvoice(order);
}
if (order.sendReceipt) {
  scheduleReceipt(order);
}
~~~

Đổi `if` thứ hai thành `else if` để “chỉ có một đường đi” sẽ **thay đổi hành vi** khi cả hai cờ đều đúng. Khi giữ hoặc đơn giản hóa điều kiện, phải phân biệt **lựa chọn loại trừ nhau** và **nhiều điều kiện độc lập**.

## 6. Repeated Conditionals thực sự có rủi ro khi nào?

Hãy xét một hệ thống có ba nơi **tự triển khai cùng bảng phí**:

~~~typescript
function feeInPreview(mode: DeliveryMode): number {
  if (mode === "PICKUP") return 0;
  if (mode === "STANDARD") return 30_000;
  return 60_000;
}

function feeInCheckout(mode: DeliveryMode): number {
  switch (mode) {
    case "PICKUP": return 0;
    case "STANDARD": return 30_000;
    case "EXPRESS": return 60_000;
  }
}

function feeInReport(mode: DeliveryMode): number {
  return mode === "EXPRESS"
    ? 60_000
    : mode === "STANDARD" ? 30_000 : 0;
}
~~~

Mỗi hàm ngắn và chỉ có ba trường hợp. Tuy nhiên, nếu **cả ba đang biểu diễn cùng biểu phí của một kỳ hiệu lực**, khi phí EXPRESS tăng từ 60.000 lên 65.000 VND, người sửa phải tìm ba nơi. Bỏ sót một nơi làm báo giá, checkout và báo cáo không nhất quán.

Chẩn đoán ở đây là **một quy tắc được sao chép**, không phải “mọi điều kiện đều xấu”. Giải pháp nhỏ nhất có thể là:

~~~typescript
function feeInPreview(mode: DeliveryMode): number {
  return deliveryTermsFor(mode).feeVnd;
}

function feeInCheckout(mode: DeliveryMode): number {
  return deliveryTermsFor(mode).feeVnd;
}

function feeInReport(mode: DeliveryMode): number {
  return deliveryTermsFor(mode).feeVnd;
}
~~~

Nếu các wrapper chỉ dùng nội bộ, không có contract riêng, có thể cho caller gọi `deliveryTermsFor()` trực tiếp và bỏ lớp chuyển tiếp thừa. Nếu ba tên đã là API ổn định, giữ wrapper như adapter có thể hợp lý. **Không cần tạo một class con cho từng mode** để giải quyết vấn đề một bảng phí bị sao chép.

### 6.1. Khi nào ba điều kiện giống nhau không cùng một quy tắc?

Một ví dụ khác:

~~~typescript
function grantsFreeShipping(subtotalVnd: number): boolean {
  return subtotalVnd >= 500_000;
}

function needsPurchaseApproval(amountVnd: number): boolean {
  return amountVnd >= 500_000;
}
~~~

Hai `if` có thể có cùng ngưỡng nhưng thuộc **khuyến mãi** và **phê duyệt mua sắm** do các bộ phận khác nhau quản lý. Chúng có thể thay đổi độc lập. Gom thành `isImportantAmount()` chỉ vì giống biểu thức sẽ tạo coupling không đúng.

Vì thế, **đừng gom mọi câu điều kiện trông giống nhau**. Hãy xem chúng có cùng **nguồn đặc tả, mục đích, phiên bản và lý do thay đổi** hay không.

## 7. Giữ switch hay dùng bảng tra cứu?

Với số ít trường hợp thuần dữ liệu, một **lookup table có kiểu** cũng có thể rõ. Hai cách là những lựa chọn ngang hàng, không phải thứ bậc “table luôn sạch hơn switch”.

~~~typescript
const deliveryTermsByMode: Record<DeliveryMode, DeliveryTerms> = {
  PICKUP: {
    feeVnd: 0,
    estimatedDeliveryDays: null,
    requiresAddress: false
  },
  STANDARD: {
    feeVnd: 30_000,
    estimatedDeliveryDays: 3,
    requiresAddress: true
  },
  EXPRESS: {
    feeVnd: 60_000,
    estimatedDeliveryDays: 1,
    requiresAddress: true
  }
};

function deliveryTermsFromTable(
  mode: DeliveryMode
): DeliveryTerms {
  return deliveryTermsByMode[mode];
}
~~~

`Record<DeliveryMode, DeliveryTerms>` giúp TypeScript yêu cầu key cho toàn bộ union ở thời điểm typecheck. Nhưng bảng trên là object có thể bị sửa ở runtime nếu được expose không đúng; `Readonly` cho giá trị của `DeliveryTerms` không tự **deep-freeze** toàn bộ cấu trúc. Một triển khai thật có thể giới hạn quyền export, dùng `Object.freeze` khi cần hoặc tạo bản snapshot phù hợp.

### 7.1. Chọn công cụ theo bản chất quyết định

| Hình thức | Phù hợp khi | Cần cảnh giác |
| --- | --- | --- |
| **`if` / guard clause** | Vài điều kiện trực tiếp, có ưu tiên hoặc loại sớm | Điều kiện chồng lấn, side effect, trật tự thay đổi |
| **`switch` exhaustive** | Phân loại một union/enum hữu hạn, các case dễ liệt kê | `default` nuốt lỗi, cùng switch bị copy ở nhiều nơi |
| **Bảng ánh xạ** | Mỗi loại ứng với giá trị hoặc cấu hình nhỏ, cấu trúc đồng nhất | Bảng mutable, key thiếu, chính sách thực tế phức tạp hơn data |
| **Hàm chính sách có tên** | Cùng một quy tắc dùng ở nhiều luồng | Tên quá chung, gom hai quy tắc độc lập |
| **Strategy/State/polymorphism** | Biến thể có hành vi, dependency hoặc vòng đời độc lập thật | Boilerplate cho biến thể chưa có; khó tìm logic trong nhiều file |

Đối với ví dụ giao hàng, `deliveryTermsFor` bằng switch hoặc một bảng tĩnh đều hợp lý. Việc chuyển switch sang map **không tự giải quyết một code smell mới**, nếu cả hai cách đều chỉ nằm trong một nơi, rõ ràng và được test.

### 7.2. Đừng biến dữ liệu tĩnh thành hệ thống plugin

~~~typescript
// Một thiết kế có thể quá mức đối với ba record cố định:
interface DeliveryStrategy {
  calculateFeeVnd(): number;
  estimatedDays(): number | null;
}

// Sau đó thêm ba class, factory, registry và dependency injection...
~~~

Nếu chưa có handler thay thế ở runtime hoặc workflow riêng, abstraction mới chỉ làm tăng **chi phí điều hướng và wiring**. Đây có thể là **Speculative Generality/Premature Generalization**, không phải bằng chứng code “tuân OOP hơn” nên tốt hơn.

## 8. Bằng chứng về sự ổn định: không chỉ đếm số case hôm nay

Đánh giá “ít, rõ, ổn định” nên dựa trên dữ kiện từ yêu cầu và lịch sử. Một `switch` ba nhánh nhưng mỗi tuần thay policy có thể khó bảo trì hơn một switch tám nhánh đã không đổi nhiều năm.

### 8.1. Bản ghi nghiên cứu ngắn

~~~text
Thành phần: deliveryTermsFor(DeliveryMode)
Trường hợp: PICKUP / STANDARD / EXPRESS

Nguồn quy tắc:
- Biểu phí giao hàng thuộc một nhóm vận hành
- Cùng phiên bản áp dụng cho quote và checkout theo hợp đồng

Hiện trạng:
- 3 nhánh ngắn, hàm thuần, không IO
- Không có plugin hoặc biến thể đăng ký động
- Các caller dùng một nguồn chính sách

Cần xác minh:
- Trong kỳ đã xem, biểu phí thay bao nhiêu lần, do yêu cầu nào?
- Có trường hợp phụ thuộc khu vực, khối lượng, tenant không?
- Quote có khóa snapshot hay checkout được tính theo phí mới?
- Client ngoài có phụ thuộc định dạng response hiện tại không?

Quyết định dự kiến:
- Giữ switch có exhaustive check và test từng mode
- Xem lại nếu xuất hiện nhiều workflow/nhánh phân tán
~~~

Đừng biến ghi chép này thành lời khẳng định nếu chưa thực sự thu thập bằng chứng. Khi thông tin chưa đủ, reviewer có thể ghi **“giữ cấu trúc hiện tại; cần xác minh các điều kiện mở rộng trước khi thiết kế Strategy”** thay vì vội kết luận loại nào cũng ổn định.

### 8.2. Tín hiệu từ lịch sử thay đổi và vận hành

| Bằng chứng | Giá trị khi đánh giá | Giới hạn |
| --- | --- | --- |
| PR gần đây về cùng chính sách | Có thường phải sửa nhiều switch cùng lúc không? | PR format hoặc rename không chứng minh thay quy tắc |
| Lỗi do bỏ sót một case | Dấu hiệu mạnh của thay đổi phân tán | Không có bug được ghi lại không có nghĩa an toàn |
| Yêu cầu từ domain owner | Có dự định thêm phương thức hoặc bỏ loại cũ không? | Ý tưởng chưa cam kết không tự đòi plugin framework |
| Tần suất mở rộng loại | Tập lựa chọn thật có tăng đều không? | Đừng dự đoán từ hai ví dụ hiếm |
| Số caller và vị trí switch | Chi phí thay đổi một chính sách | Nhiều caller một hàm chung không đồng nghĩa nhiều nguồn quy tắc |
| Độ dài/tính phức tạp nhánh | Hành vi có lớn đến mức cần cô lập không? | Ngắn vẫn có thể quan trọng nếu xử lý quyền/transaction |
| Tài liệu API hoặc integration | Biến thể có contract công khai không? | Search trong một repo có thể bỏ sót consumer ngoài |
| Test coverage nhánh và biên | Có giữ được các lựa chọn đã cam kết không? | Test xanh không chứng minh hai quy tắc cùng ownership |

Không cần một ngưỡng định lượng cố định để được phép dùng `switch`. Chỉ số là **đầu mối để điều tra**, không phải verdict.

## 9. Khi nào nhiều nhánh là lý do tái đánh giá?

Có những tình huống hợp lý để chuyển từ điều kiện sang một cấu trúc khác. Điều quan trọng là **dựa trên vấn đề đã xuất hiện**, không chỉ áp dụng pattern.

### 9.1. Mỗi loại bắt đầu có workflow riêng

Giả sử hệ thống thông báo ban đầu chỉ chọn một chuỗi hiển thị theo `EMAIL` hay `SMS`. Một `if` là đủ. Sau đó, `EMAIL` cần render HTML và retry theo nhà cung cấp, `SMS` cần segment, hạn mức và quy tắc lỗi khác, `PUSH` cần token lifecycle. Các nhánh nay có **dependency và side effect riêng**.

~~~typescript
type Notification = {
  recipient: string;
  message: string;
};

type NotificationChannel = "EMAIL" | "SMS";

interface Sender {
  send(notification: Notification): Promise<void>;
}

type SenderByChannel = Readonly<{
  EMAIL: Sender;
  SMS: Sender;
}>;

class NotificationDispatcher {
  constructor(private readonly senders: SenderByChannel) {}

  send(
    channel: NotificationChannel,
    notification: Notification
  ): Promise<void> {
    return this.senders[channel].send(notification);
  }
}
~~~

Đây là ví dụ **có lý do** tách implementation nếu các sender đã có workflow độc lập. `NotificationDispatcher` vẫn dùng một lựa chọn ngắn qua map; abstraction nằm ở **hành vi thực sự khác nhau**, không phải ở một khẩu hiệu “xóa tất cả điều kiện”. Phải bảo đảm cách khởi tạo sender, error mapping và retry giữ đúng hợp đồng.

### 9.2. Quy tắc phân tán qua nhiều hệ thống

Khi pricing, báo cáo và checkout mỗi nơi có cùng `switch`, điều chỉnh bảng phí có thể dẫn đến **Shotgun Surgery**. Trước khi xây polymorphism, cân nhắc **tập trung nguồn chính sách hoặc cấu hình có version**. Việc đưa switch về một nơi có thể đã giải quyết nguyên nhân.

### 9.3. Các loại có vòng đời phát hành độc lập

Nếu mỗi loại có đội sở hữu, plugin bên ngoài hoặc được triển khai mà không cần sửa core, một registry/port/interface có thể có giá trị thực. Khi đó việc phải sửa union và switch core mỗi lần thêm loại **trái với yêu cầu mở rộng**. Nhưng điều này chỉ đúng khi hợp đồng plugin hoặc nhu cầu deploy độc lập **đã tồn tại**.

### 9.4. Số lượng điều kiện che lấp ý định

Một switch có ba case nhưng mỗi case chứa nhiều bước, nhiều điều kiện lồng nhau và thao tác IO có thể gây **Long Method**. Có thể dùng **Extract Function/Method** cho từng luồng mà vẫn giữ switch điều phối:

~~~typescript
async function fulfill(
  mode: DeliveryMode,
  order: Order
): Promise<void> {
  switch (mode) {
    case "PICKUP":
      return prepareStorePickup(order);
    case "STANDARD":
      return scheduleStandardDelivery(order);
    case "EXPRESS":
      return scheduleExpressDelivery(order);
    default:
      return assertNever(mode);
  }
}
~~~

Đoạn mã minh họa này giả định `Order` và ba hàm xử lý đã tồn tại. Chúng có thể khác nhau về side effect, transaction và lỗi; vì vậy chỉ **trích hàm** chưa chứng minh có thể thay bằng Strategy. Khi đã tách, nếu các luồng thực sự cần inject handler riêng, khi đó mới đánh giá mức abstraction tiếp theo.

### 9.5. Khi nhánh theo trạng thái vi phạm invariant

Một entity có `DRAFT`, `ISSUED`, `CANCELLED` không nhất thiết cần State pattern. Nhưng nếu logic chuyển trạng thái rải ở nhiều service, cho phép `CANCELLED → ISSUED` ở một nơi và từ chối nơi khác, vấn đề là **bất biến trạng thái bị phân tán**. Có thể đặt `invoice.issue()` trong entity, dùng state-transition table hoặc State pattern khi phức tạp; chọn cách ít phức tạp nhất vẫn bảo vệ hợp đồng.

## 10. Phân biệt điều kiện lặp lại với các code smell khác

| Smell | Dấu hiệu có thể xuất hiện cùng điều kiện | Cần chẩn đoán riêng |
| --- | --- | --- |
| **Duplicate Code** | Nhiều hàm copy cùng bảng case và giá trị phí | Có phải cùng một chính sách/version bị sao chép không? |
| **Shotgun Surgery** | Mỗi lần thêm loại phải sửa nhiều controller, worker và report | Có nhiều điểm sửa bắt buộc, dễ bỏ sót không? |
| **Long Method** | Một switch có case dài, chứa nhiều pha xử lý | Những bước nào nên tách theo ý định và side effect? |
| **Large Class** | Một class chứa hàng loạt switch cho các trách nhiệm không liên quan | Có nhiều lý do thay đổi, nhóm field/method thiếu cohesion không? |
| **Feature Envy** | Logic một nhánh liên tục đọc dữ liệu của đối tượng khác | Hành vi nên thuộc entity, policy hay application service nào? |
| **Primitive Obsession** | Điều kiện dùng magic string, số tiền không đơn vị | Có cần enum/union/value object để diễn đạt bất biến không? |
| **Speculative Generality** | Một `switch` đơn giản bị thay bằng factory/registry/plugin giả định | Có nhu cầu mở rộng thật đủ biện minh chi phí không? |
| **Divergent Change** | Một class phải sửa vì nhiều nhóm yêu cầu khác nhau | Có đang trộn nhiều trách nhiệm dù chỉ ít nhánh không? |

Hai hiện tượng có thể xảy ra đồng thời nhưng không chứng minh lẫn nhau. Ví dụ, một `switch` có sáu case vẫn có thể dễ hiểu, trong khi hai `if` ngắn cùng kiểm tra quyền ở nhiều endpoint đã có thể gây lỗi nghiêm trọng khi một nơi quên cập nhật.

## 11. Kiểm thử giúp biện minh cho lựa chọn giữ điều kiện

Một quyết định “giữ cấu trúc đơn giản” có sức thuyết phục hơn khi mỗi case và các bất biến quan trọng **được bảo vệ bằng expected behavior**.

### 11.1. Contract test cho ba phương thức giao hàng

Ví dụ Vitest; giả định `deliveryTermsFor`, `quoteOrder` và các type từ mục 3 được import từ module ứng dụng:

~~~typescript
import { describe, expect, it } from "vitest";

describe("deliveryTermsFor", () => {
  it("PICKUP không có phí hoặc ngày giao hàng", () => {
    expect(deliveryTermsFor("PICKUP")).toEqual({
      feeVnd: 0,
      estimatedDeliveryDays: null,
      requiresAddress: false
    });
  });

  it("STANDARD dùng phí 30.000 và 3 ngày", () => {
    expect(deliveryTermsFor("STANDARD")).toEqual({
      feeVnd: 30_000,
      estimatedDeliveryDays: 3,
      requiresAddress: true
    });
  });

  it("EXPRESS dùng phí 60.000 và 1 ngày", () => {
    expect(deliveryTermsFor("EXPRESS")).toEqual({
      feeVnd: 60_000,
      estimatedDeliveryDays: 1,
      requiresAddress: true
    });
  });
});
~~~

Ba test kiểm tra **dữ liệu đặc tả đã nêu** chứ không so sánh `deliveryTermsFor()` với một hàm khác gọi chính nó. Nếu chỉ viết `previewFee(mode) === checkoutFee(mode)`, cả hai vẫn có thể sai giống nhau.

### 11.2. Test tích hợp logic quote, đơn vị và biên

~~~typescript
describe("quoteOrder", () => {
  it("cộng phí STANDARD đúng một lần", () => {
    expect(quoteOrder(200_000, "STANDARD")).toEqual({
      subtotalVnd: 200_000,
      deliveryFeeVnd: 30_000,
      totalVnd: 230_000,
      estimatedDeliveryDays: 3,
      requiresAddress: true
    });
  });

  it("PICKUP giữ nguyên subtotal", () => {
    expect(quoteOrder(200_000, "PICKUP").totalVnd)
      .toBe(200_000);
  });

  it("từ chối subtotal không hợp lệ", () => {
    expect(() => quoteOrder(-1, "EXPRESS")).toThrow();
    expect(() => quoteOrder(Number.NaN, "EXPRESS")).toThrow();
    expect(() => quoteOrder(1.5, "EXPRESS")).toThrow();
    expect(() => quoteOrder(
      Number.MAX_SAFE_INTEGER, "EXPRESS"
    )).toThrow();
  });
});
~~~

Trường hợp `Number.MAX_SAFE_INTEGER` giúp phát hiện overflow khi cộng phí. Mức `0` không phải là “chưa có phí” mà là **một giá trị hợp lệ** cho `PICKUP`. Với dữ liệu tiền vượt phạm vi số nguyên an toàn, hệ thống thật có thể cần decimal string, `bigint` hoặc thư viện tiền phù hợp; đổi representation là thay đổi hợp đồng riêng.

### 11.3. Test parser ở ranh giới runtime

~~~typescript
describe("parseDeliveryMode", () => {
  it("chấp nhận mọi giá trị đã công bố", () => {
    expect(parseDeliveryMode("PICKUP")).toBe("PICKUP");
    expect(parseDeliveryMode("STANDARD")).toBe("STANDARD");
    expect(parseDeliveryMode("EXPRESS")).toBe("EXPRESS");
  });

  it("không hiểu nhầm giá trị lạ thành PICKUP", () => {
    expect(() => parseDeliveryMode("DRONE")).toThrow(
      "Invalid delivery mode"
    );
    expect(() => parseDeliveryMode(null)).toThrow();
    expect(() => parseDeliveryMode(1)).toThrow();
  });
});
~~~

Nếu API công khai cam kết mã lỗi cụ thể, contract test HTTP nên kiểm tra mã và response body thay vì dựa vào `Error` trong ví dụ. Cũng cần bảo vệ kiểu dữ liệu của field `delivery_mode` và quy tắc fallback nếu sản phẩm chủ đích hỗ trợ fallback.

### 11.4. Khi sửa một nhánh, test gì trước?

| Kiểu thay đổi | Test/kiểm tra nên có | Rủi ro nếu thiếu |
| --- | --- | --- |
| Thay một mức phí | Fixture cho mode đó, quote và snapshot giá nếu có | Báo giá, checkout và hóa đơn lệch nhau |
| Thêm một mode | Parser, exhaustive switch, API schema và mọi consumer | Mode mới bị fallback hoặc bỏ qua ở nơi khác |
| Đổi điều kiện ưu đãi | Biên ngay dưới/đúng/trên ngưỡng, active/inactive | `>` và `>=` bị dùng nhầm |
| Tách case thành helper | Giá trị trả về, lỗi và thứ tự side effect | Đổi thời điểm tính, bỏ mất `await` |
| Chuyển sang Strategy | Routing đúng handler, lỗi, DI scope và contract | Sai selection, lệch behavior giữa các variant |
| Bỏ code lặp | Test cùng policy version ở các caller liên quan | Chuyển logic chung làm hỏng một ngoại lệ hợp lệ |

Typecheck và test có giá trị, nhưng **không thể tự chứng minh quy tắc nghiệp vụ đúng** nếu expected fixture cũng được suy ra từ implementation. Cần đối chiếu với yêu cầu và owner của chính sách.

## 12. Kiểm chứng khả năng bảo trì thay vì chạy theo số dòng

So sánh hai thiết kế:

| Khía cạnh | Giữ switch nhỏ | Đổi sang Strategy/hierarchy |
| --- | --- | --- |
| Nơi đọc toàn bộ trường hợp | Một function | Interface + từng class + factory/registration |
| Thêm một trường hợp | Thêm case, cập nhật union/validator/test | Thêm implementation, đăng ký handler, cập nhật contract/test |
| Đổi một mức phí | Sửa một case và fixture chính sách | Sửa một class và fixture, có thể kèm wiring |
| Mỗi loại cần dependency riêng | Đường switch có thể phình ra | Tách dependency theo handler có thể có lợi |
| Plugin/consumer ngoài | Thường phải đổi code core | Registry có thể cho mở rộng mà không sửa core nếu contract có thật |
| Chi phí nhận thức hôm nay | Thấp nếu ít nhánh và thuần dữ liệu | Có thể cao hơn nếu abstraction chưa có nhu cầu |

Bảng là **so sánh định tính**, không phải số đo của dự án cụ thể. Mục đích là làm rõ **đổi lấy điều gì**. Số dòng code giảm hoặc tăng không đủ kết luận thiết kế tốt hơn. Một `switch` dễ đọc nhưng vi phạm phân quyền vẫn sai; một interface chỉ một implementation nhưng bảo vệ nhà cung cấp thanh toán thực vẫn có thể đúng.

### 12.1. Một mô hình chi phí đơn giản

Có thể nghĩ theo hai phía:

\[
C_{\text{giữ điều kiện}} =
C_{\text{đọc case}} +
C_{\text{sửa case}} +
C_{\text{nguy cơ phân tán}} +
C_{\text{test}}
\]

\[
C_{\text{đa hình}} =
C_{\text{điều hướng}} +
C_{\text{wiring}} +
C_{\text{thay hợp đồng}} +
C_{\text{test biến thể}}
\]

Nếu có plugin thật hoặc dependency riêng theo từng loại, thiết kế đa hình còn mang **lợi ích cô lập hành vi** cần tính đến. Không gán xác suất hoặc điểm số tùy tiện rồi kết luận toán học. Hãy dùng mô hình để buộc nhóm nêu **nguồn chi phí và bằng chứng**.

### 12.2. Một vài phép đo có ngữ cảnh

- **Số điểm sửa cho một yêu cầu thật:** một PR phải cập nhật một policy hay năm bản sao `switch`?
- **Số bước đi tìm hành vi:** một người mới có xác định được công thức ở một vị trí rõ không?
- **Số nhánh có hành vi khác nhau thực chất:** tất cả chỉ trả record, hay mỗi nhánh có transaction/IO riêng?
- **Số lỗi do thiếu case hoặc cập nhật không đồng bộ:** có lịch sử nào cho thấy rủi ro thật?
- **Số plugin hoặc consumer độc lập:** việc không sửa core để thêm biến thể có thực sự là yêu cầu?
- **Số fixture/hợp đồng phải duy trì:** Strategy mới có giúp test độc lập hơn, hay chỉ nhân mock và wiring?

Không áp ngưỡng “ba nhánh trở lên bắt buộc Strategy”. Một review tốt giải thích bằng **trách nhiệm, thay đổi và test**, không bằng một con số tùy ý.

## 13. Phản ví dụ: ít case nhưng không nên giữ một khối điều kiện lớn

Giả sử chỉ có `CARD` và `BANK_TRANSFER`, nhưng hai phương thức thanh toán có **quy trình và lỗi khác nhau**:

~~~typescript
async function pay(
  method: "CARD" | "BANK_TRANSFER",
  order: Order
): Promise<PaymentResult> {
  if (method === "CARD") {
    // Nhiều bước gọi PSP, xác minh kết quả và xử lý idempotency.
    return processCardPayment(order);
  }

  // Quy trình chuyển khoản và đối soát bất đồng bộ.
  return initiateBankTransfer(order);
}
~~~

Đoạn minh họa giả định các kiểu `Order`, `PaymentResult` và handlers đã được định nghĩa. Dù chỉ **hai nhánh**, giá trị của việc tách `processCardPayment` và `initiateBankTransfer` là cô lập **trách nhiệm và dependency hạ tầng**. Một `if` điều phối ngắn vẫn có thể hợp lý. Nếu loại thanh toán được nạp động, mỗi handler do một đội độc lập triển khai hoặc có nhiều consumer, một registry/port/strategy có thể đáng cân nhắc.

**Điểm quan trọng:** Tách hành vi lớn ra khỏi nhánh không nhất thiết đồng nghĩa xóa nhánh điều phối. Và hai quy trình thanh toán không được gộp thành một hàm khổng lồ chỉ vì chúng đều “trả `PaymentResult`”.

## 14. Những bẫy khi cố chữa Repeated Conditionals

### Bẫy A — “Có switch là phải dùng polymorphism”

Một switch ba nhánh thuần dữ liệu có thể dễ hiểu hơn ba class và một factory. Chọn abstraction sau khi tìm thấy **hành vi biến thiên thật**, không phải vì thích một pattern.

### Bẫy B — Giữ nhiều bản sao vì mỗi bản đều ngắn

Ba hàm cùng triển khai biểu phí có thể gây **Duplicate Code** và **Shotgun Surgery** ngay cả khi mỗi hàm chỉ ba dòng. Hãy tập trung **nguồn quy tắc chung** nếu các caller phải dùng cùng version.

### Bẫy C — Gom hai chính sách chỉ vì công thức giống nhau

Ngưỡng miễn phí giao hàng và hạn mức duyệt mua sắm đều có thể bằng 500.000 VND nhưng đổi độc lập. Trích một helper chung không phù hợp có thể khiến marketing thay điều kiện phê duyệt của finance.

### Bẫy D — Default âm thầm chấp nhận loại mới

`default: return 0` cho mode lạ có thể tạo phí sai. Union, exhaustive check và runtime parser giúp tách **loại đã công bố** khỏi **input không hợp lệ**. Fallback chỉ dùng khi hợp đồng chủ ý yêu cầu.

### Bẫy E — Che điều kiện vào tên hàm chung chung

`handleCase()` hoặc `processMode()` không bộc lộ ý định. Đặt tên theo chính sách `deliveryTermsFor()`, `qualifiesForGoldBenefit()` hay thao tác cụ thể, rồi giữ phần code dễ đọc bên trong.

### Bẫy F — Đưa mọi branch vào một “God Service”

Tập trung hóa một bảng phí không có nghĩa đưa cả thanh toán, thuế, vận chuyển, email và báo cáo vào một class. Đó có thể tạo **Large Class** và **Feature Envy**. Giữ chính sách tại module có quyền sở hữu.

### Bẫy G — Thay code bằng config động không có nhu cầu

Đưa ba trường hợp tĩnh vào registry cấu hình phức tạp có thể làm runtime chấp nhận các tổ hợp chưa được test. Chỉ đầu tư cấu hình động khi có **nhu cầu vận hành và hợp đồng thật**.

### Bẫy H — Đổi business rule cùng lúc refactor

Khi tách switch thành helper, không đồng thời đổi phí, cách làm tròn, timestamp hoặc cách xử lý lỗi mà thiếu test và phê duyệt. Một bước refactoring nên ưu tiên **giữ behavior** rồi để thay đổi nghiệp vụ thành việc riêng.

### Bẫy I — Chỉ chạy test của mode phổ biến

Một nhánh ít dùng vẫn có thể quan trọng cho quyền truy cập, thanh toán hoặc đơn hàng lịch sử. Test phải bảo vệ **mọi mode được cam kết**, bao gồm thiếu/không hợp lệ ở biên.

### Bẫy J — Coi không có bug là bằng chứng ổn định

Lịch sử không thấy incident chưa đủ kết luận an toàn. Cần nhìn **ai sở hữu quy tắc, các yêu cầu thay đổi, các đường tích hợp và phạm vi test**. Một tính năng mới triển khai chưa có bug đơn giản vì chưa có tải.

## 15. Bài luyện ra quyết định: giữ, gộp hay tách?

Với mỗi tình huống, hãy trả lời ba câu: **(1)** các case có rõ và ổn định không, **(2)** logic có bị nhân bản hay có dependency độc lập không, **(3)** thay đổi nhỏ nhất nào giảm rủi ro thực?

### Tình huống A — Hai ngôn ngữ trong UI

`greetingForLocale()` dùng `if (locale === "vi")`, còn lại `"en"`; dự án chỉ hỗ trợ hai locale theo sản phẩm hiện tại, test có fixture cho cả hai.

**Gợi ý:** Giữ điều kiện là hợp lý. Nếu đầu vào runtime có locale lạ, phải xác định fallback theo hợp đồng thay vì ngầm chấp nhận mọi chuỗi. Không cần Strategy cho hai chuỗi cố định.

### Tình huống B — Ba mức phí trong một switch

`deliveryTermsFor()` có ba case, chỉ trả fee/estimated days/requirements, cùng người sở hữu chính sách và test đầy đủ.

**Gợi ý:** Có thể **giữ switch exhaustive**. Đổi sang bảng dữ liệu cũng có thể được, nhưng không bắt buộc. Chỉ tái đánh giá khi chính sách phụ thuộc nhiều chiều hoặc các mode bắt đầu có workflow riêng.

### Tình huống C — Bảng phí giống nhau ở bốn module

Preview, checkout, email và report đều tự kiểm tra `mode` để tính cùng phí. Khi phí EXPRESS đổi, đã từng có một module không được cập nhật.

**Gợi ý:** Bằng chứng của **trùng quy tắc** và nguy cơ **Shotgun Surgery**. Tập trung nguồn chính sách, giữ snapshot/version nếu nghiệp vụ yêu cầu; chưa cần Strategy chỉ vì nhiều `switch`.

### Tình huống D — Hai loại thanh toán, mỗi loại có API ngoài khác

Hai nhánh `CARD` và `BANK_TRANSFER` mỗi nhánh dài hàng chục dòng với retry, reconciliation, transaction và lỗi riêng.

**Gợi ý:** Dù chỉ hai case, có lý do tách handler để giảm **Long Method** và cô lập dependency. Vẫn có thể giữ một điều kiện ngắn để điều phối; cân nhắc interface/strategy nếu có nhu cầu thay provider hoặc triển khai độc lập thật.

### Tình huống E — Điều kiện trùng cú pháp, khác chính sách

Marketing dùng `amount >= 500_000` cho free shipping; bộ phận mua sắm dùng cùng ngưỡng cho phê duyệt nhưng hai quy tắc do hai chủ sở hữu độc lập.

**Gợi ý:** Không gộp business rule thành `isOverThreshold()` chung chỉ vì giống code. Giữ hai tên/chính sách và test riêng; có thể chia sẻ type tiền hoặc validation thuần kỹ thuật khi hợp đồng giống nhau.

### Tình huống F — Plugin báo cáo đã công bố

Core hiện chỉ có `CSV`, nhưng khách hàng bên ngoài đã viết exporter theo interface và đăng ký runtime. Đội muốn bỏ registry vì “chưa có nhiều case trong repo”.

**Gợi ý:** Nhu cầu **extension point có thật**. Không thể thay bằng switch nội bộ mà không xét public API và consumer migration. Giữ ranh giới plugin hoặc xây lộ trình versioning.

### Tình huống G — Đổi một enum tạo lỗi silent fallback

Đội thêm `SAME_DAY` nhưng một hàm phí có `default: return 0`, khiến giao nhanh trong ngày miễn phí ngoài ý muốn.

**Gợi ý:** Cần union/enum exhaustive, parser runtime, test cho mode mới và hợp đồng tiền. Không nhất thiết cần polymorphism; một `switch` đúng còn tốt hơn framework lớn có fallback sai.

### Tình huống H — Một switch nhiều trường hợp nhưng ít thay đổi

Một parser nội bộ có tám ký hiệu token được đặc tả cố định, mỗi case chỉ trả một mã và bộ test đầy đủ; chưa có extension point.

**Gợi ý:** Số lượng tám không tự là smell. Nếu switch ngắn, rõ và ổn định, có thể giữ. Đo chi phí đọc hiểu và thay đổi; chỉ chuyển bảng/polymorphism khi mang lại giá trị.

### Tình huống I — Hai điều kiện độc lập bị đổi thành else-if

Một đơn hàng vừa cần hóa đơn vừa cần biên nhận. Refactor đổi hai `if` thành `if...else if` để nhìn “ít nhánh hơn”.

**Gợi ý:** Sai semantics. Hai hành động có thể cùng xảy ra. Test trường hợp cả hai cờ đều `true`; không đổi ý nghĩa nghiệp vụ để đơn giản hóa hình thức.

### Tình huống J — Switch bị lặp vì version nghiệp vụ khác nhau

Báo giá theo policy `2026-12` và hóa đơn lịch sử theo policy `2025-01`; cả hai dùng `switch (mode)` nhưng phí có thể khác.

**Gợi ý:** Không gộp thành hàm luôn lấy “giá hiện hành”. Có thể dùng **policy snapshot/version** và một phép tính chung nhận phiên bản, nếu thực sự cùng mô hình. Giữ kết quả lịch sử đúng contract; xem hai quy tắc có độc lập về thời điểm hay không.

## 16. Quy trình review một switch đáng nghi

Một quy trình có thể kiểm chứng và không gây refactor thừa:

1. **Khoanh vùng quyết định:** switch/if kiểm tra giá trị nào, thuộc domain nào, có những case nào?
2. **Đọc đặc tả và call site:** trường hợp nào hợp lệ, có caller ngoài hoặc giá trị lịch sử không?
3. **Phân loại các nhánh:** dữ liệu nhỏ, phép tính thuần, hay workflow có side effect?
4. **Tìm nơi lặp lại cùng quy tắc:** tìm quyết định tương đương, nhưng phân biệt với các chính sách chỉ tình cờ giống nhau.
5. **Xem bằng chứng thay đổi:** PR, bug, yêu cầu mở rộng, consumer, chủ sở hữu, policy version.
6. **Đánh giá chi phí hai hướng:** giữ điều kiện có dễ đọc/test hơn không; abstraction mới cô lập biến thể thật hay chỉ thêm wiring?
7. **Chọn thay đổi nhỏ nhất:** giữ switch và thêm exhaustive check/test; hoặc Extract Function, tập trung policy, hoặc tách handler khi cần.
8. **Bảo vệ behavior và contract:** test case, biên, lỗi, side effect, API/schema và lịch sử theo phạm vi bị chạm.
9. **Ghi điều kiện xem lại:** nếu có biến thể mới, branch phình ra hoặc nhiều nơi bắt đầu sửa cùng nhau, đánh giá lại.

### 16.1. Mẫu review có thể áp dụng

~~~text
Đối tượng: deliveryTermsFor(DeliveryMode)

Quan sát:
- Ba mode PICKUP, STANDARD, EXPRESS.
- Mỗi case chỉ trả record; không có IO hay workflow riêng.
- Các caller dùng chung một nguồn phí theo kỳ hiệu lực.

Bằng chứng/giả định:
- Chưa có plugin hoặc runtime provider selection.
- Policy owner xác nhận tập loại hiện hành.
- Test kiểm tra cả ba case và input không hợp lệ.

Quyết định:
- Giữ switch exhaustive.
- Không tạo DeliveryStrategyFactory ở thời điểm này.

Rủi ro còn lại:
- Nếu thêm SAME_DAY, phải sửa union, parser và policy.
- Nếu báo giá khóa giá, cần snapshot/version thay vì tính lại.

Điều kiện tái đánh giá:
- Nhánh phát sinh IO/dependency riêng theo mode.
- Chính sách bị sao chép ở nhiều dịch vụ.
- Có yêu cầu plugin/deploy biến thể độc lập.
~~~

Quyết định **giữ nguyên** có thể là kết quả review hợp lệ khi nó có lý do và phạm vi. Không tạo một refactor chỉ để PR “có thay đổi” hoặc để thỏa một tỷ lệ số dòng.

## 17. Checklist khi quyết định giữ cấu trúc điều kiện

- [ ] Tôi đã xác định **nguồn đặc tả, chủ sở hữu và phiên bản** của các trường hợp chưa?
- [ ] Các case có **ít, rõ, hữu hạn và ổn định theo bằng chứng hiện có** không?
- [ ] Một người đọc có thể hiểu toàn bộ quyết định ở **một nơi** không?
- [ ] Các điều kiện có **loại trừ nhau** hay được phép đồng thời đúng? Thứ tự ưu tiên có rõ không?
- [ ] Có `default` nào âm thầm che input sai hoặc loại mới không?
- [ ] Với TypeScript, union/enum có `assertNever` hoặc cách kiểm tra exhaustive tương đương không?
- [ ] Dữ liệu HTTP/DB/event đi vào đã được **runtime validation** phù hợp chưa?
- [ ] Logic có bị **chép lại ở nhiều nơi cần đồng bộ** không? Nếu có, có thể chỉ cần một hàm chính sách chung không?
- [ ] Hai đoạn điều kiện giống nhau có **cùng lý do thay đổi** hay thuộc hai quy tắc độc lập?
- [ ] Mỗi nhánh chỉ tính/tra cứu dữ liệu đơn giản, hay có workflow và dependency riêng?
- [ ] Có nhu cầu **plugin, provider runtime hoặc consumer ngoài** đã được xác nhận không?
- [ ] Test có expected value từ **đặc tả**, bao gồm case biên, unknown input và mọi mode không?
- [ ] Khi thêm một case mới, compiler/test có giúp tìm những nơi phải xem lại không?
- [ ] Nếu refactor, công thức, rounding, lỗi, side effect và contract bên ngoài có được bảo toàn không?
- [ ] Phương án được chọn có giảm **chi phí hiểu và thay đổi** thực tế, thay vì chỉ giảm số câu `if`?

**Điều cần nhớ:** **Repeated Conditionals** đáng điều tra khi quyết định theo loại hoặc trạng thái bị **nhân bản, phân tán hoặc mở rộng đến mức khó bảo trì**. Nhưng **một `if` hoặc `switch` nhỏ, tường minh, đầy đủ nhánh và ổn định** có thể là thiết kế tốt hơn một hệ thống Strategy chưa có nhu cầu. Hãy giữ cấu trúc điều kiện khi nó giúp người đọc thấy trọn quy tắc, tập trung hóa tri thức bị sao chép khi cần, và chỉ trả chi phí abstraction lớn hơn khi có **hành vi biến thiên, ranh giới và bằng chứng thay đổi thực sự**.
