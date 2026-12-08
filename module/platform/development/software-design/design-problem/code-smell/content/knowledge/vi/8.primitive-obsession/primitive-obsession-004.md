# Phát hiện số và chuỗi mang ý nghĩa ngầm (magic numbers / magic strings)

> **Chương:** Ám ảnh kiểu nguyên thủy (Primitive Obsession)  
> **Trọng tâm:** Nhận ra khi một con số hoặc chuỗi trong mã nguồn đang âm thầm đại diện cho quy tắc, trạng thái, đơn vị hay khái niệm nghiệp vụ. Kiểm chứng ý nghĩa và phạm vi thay đổi trước khi quyết định đặt tên hằng, tạo kiểu miền, value object hoặc tách chính sách.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện **magic number** và **magic string** dựa trên việc thiếu ngữ nghĩa tại nơi sử dụng, không chỉ dựa trên việc một literal xuất hiện bao nhiêu lần.
2. Phân biệt literal thuộc **nghiệp vụ**, **giao thức/tích hợp**, **thuật toán** và **cấu trúc dữ liệu**; giải thích vì sao không phải mọi giá trị trực tiếp đều cần thay bằng hằng.
3. Xác định rủi ro của giá trị mang ý nghĩa ngầm: sai đơn vị, điều kiện không thống nhất, lỗi chính tả, giá trị không hợp lệ, thay đổi sót nhiều nơi.
4. Dùng ngữ cảnh, test, lịch sử thay đổi và việc rà soát caller để quyết định giữa **Replace Magic Number with Symbolic Constant**, **Replace Type Code**, **Introduce Value Object**, **Extract Method** và chính sách/cấu hình phù hợp.
5. Refactor từng bước, giữ nguyên hành vi hiện có, bảo vệ điều kiện biên và không biến một giá trị đơn giản thành mô hình lớp phức tạp không cần thiết.

## 1. Literal trong mã: dữ liệu đơn thuần hay quy tắc bị giấu?

Xét ba đoạn TypeScript:

~~~typescript
const retryCount = 3;
const pageIndex = 0;

if (order.totalVnd >= 500_000) {
  enableFreeShipping();
}

if (order.status === "PAID") {
  issueReceipt();
}
~~~

Các literal **3**, **0**, **500_000** và **"PAID"** đều được viết trực tiếp, nhưng không cùng mức rủi ro:

- **0** dùng làm chỉ số đầu của một mảng có thể là giá trị hiển nhiên trong ngữ cảnh.
- **3** là giới hạn số lần retry, nhưng chưa rõ do đặc tính hệ thống, một thỏa thuận vận hành hay chọn tạm; cần xem nơi dùng.
- **500_000** có thể là ngưỡng miễn phí vận chuyển theo chính sách, mang đơn vị và lý do thay đổi riêng. Nếu không có tên giải thích, người đọc phải đoán.
- **"PAID"** có thể là một trạng thái của vòng đời đơn hàng hoặc giá trị giao thức từ API. Nếu viết tự do ở nhiều nơi, sai chính tả hay thay đổi hợp đồng có thể làm các nhánh lệch nhau.

**Magic number** là một literal số mà ý nghĩa quan trọng không được diễn đạt đủ rõ tại nơi dùng. **Magic string** là một literal chuỗi có vai trò tương tự, thường thể hiện trạng thái, loại, khóa cấu hình, mã nghiệp vụ hoặc sự kiện.

Tên **magic** không có nghĩa bản thân con số hoặc chuỗi “xấu”; nó mô tả tình trạng **người đọc cần kiến thức ngầm mới hiểu tại sao giá trị ấy đúng**. Hai lập trình viên có thể cùng nhìn thấy số **30**, nhưng một người hiểu là *30 ngày*, người khác nghĩ là *30 phút*. Đây là vấn đề thiết kế và khả năng bảo trì.

### 1.1. Primitive Obsession rộng hơn magic literals

**Primitive Obsession** là khuynh hướng dùng các kiểu nguyên thủy như **string**, **number**, **boolean** để biểu diễn khái niệm có quy tắc hoặc bất biến riêng, trong khi không có cấu trúc nào bảo vệ ngữ nghĩa đó.

Ví dụ, cả mã tiền tệ và số tiền đều có thể là string/number:

~~~typescript
function transfer(amount: number, currency: string) {
  // amount đang là đồng, xu hay giá trị thập phân?
  // currency nhận "VND", "USD" hay chuỗi tùy ý?
}
~~~

Thay **"VND"** bằng một hằng giúp giảm sai chính tả, nhưng chưa ngăn việc truyền tiền USD vào hàm mong đợi VND, hoặc dùng số tiền ở hai đơn vị khác nhau. Khi vấn đề là **bất biến và quan hệ giữa các giá trị**, một kiểu miền hoặc **value object** có thể phù hợp hơn.

Vì vậy, hãy phân biệt:

| Tình huống | Triệu chứng | Vấn đề cần xem |
| --- | --- | --- |
| Số/chuỗi viết trực tiếp, thiếu tên nói rõ ý nghĩa. | Magic number / magic string. | Không biết *vì sao* giá trị đó được dùng. |
| Một giá trị nghiệp vụ lặp ở nhiều nơi độc lập. | Duplicate Code hoặc Shotgun Surgery có thể đi kèm. | Một lần thay quy tắc dễ bị cập nhật sót. |
| Nhiều string/number có thể hoán đổi nhưng không cùng ý nghĩa. | Primitive Obsession. | Hợp đồng kiểu không đủ để ngăn các giá trị không hợp lệ. |
| Hàm có nhiều điều kiện so sánh với mã trạng thái. | Có thể đi kèm Long Method. | Thiếu mô hình trạng thái, nhánh khó theo dõi. |
| Một lớp lấy nhiều mã từ object khác để tự quyết định chính sách. | Có thể đi kèm Feature Envy. | Quyền sở hữu quyết định nghiệp vụ đang ở đâu? |

Những nhãn này chỉ giúp đặt câu hỏi. Một literal đơn lẻ không tự chứng minh các code smell liên quan.

## 2. Những nhóm magic numbers cần tìm

### 2.1. Ngưỡng nghiệp vụ

~~~typescript
if (cart.subtotalVnd >= 500_000) {
  // Miễn phí giao tiêu chuẩn trong nước.
}

if (student.progressPercent >= 80) {
  // Đủ điều kiện hoàn thành.
}
~~~

Số **500_000** và **80** khó hiểu nếu không biết chúng là ngưỡng gì, được áp dụng ở thị trường hay khóa học nào, tính trên đại lượng nào và có bao gồm giá trị bằng ngưỡng hay không.

Đặt tên theo ý nghĩa:

~~~typescript
const FREE_STANDARD_SHIPPING_THRESHOLD_VND = 500_000;
const MIN_REQUIRED_PROGRESS_PERCENT = 80;

const isEligibleForFreeShipping =
  cart.subtotalVnd >= FREE_STANDARD_SHIPPING_THRESHOLD_VND;

const hasEnoughProgress =
  student.progressPercent >= MIN_REQUIRED_PROGRESS_PERCENT;
~~~

Một hằng có tên nói rõ **mục đích và đơn vị**, nhưng không tự làm chính sách đúng. Cần xác nhận thêm nơi định nghĩa ngưỡng, thời điểm áp dụng và các ngoại lệ.

### 2.2. Đơn vị đo bị giấu

~~~typescript
setTimeout(sendReminder, 30_000);
const expiration = createdAt + 86_400_000;
~~~

Số **30_000** đang là 30 giây theo millisecond; **86_400_000** là 24 giờ theo millisecond. Người đọc có thể đoán bằng phép tính, nhưng nên làm lộ đơn vị:

~~~typescript
const MILLISECONDS_PER_SECOND = 1_000;
const REMINDER_DELAY_SECONDS = 30;
const reminderDelayMs = REMINDER_DELAY_SECONDS * MILLISECONDS_PER_SECOND;

setTimeout(sendReminder, reminderDelayMs);
~~~

**Cẩn trọng:** “24 giờ” không luôn tương đương “một ngày theo lịch địa phương” trong mọi múi giờ và thời điểm đổi giờ mùa hè. Nếu nghiệp vụ nói **hết hạn vào cuối ngày địa phương**, phép cộng đúng 86.400.000 ms có thể sai. Tên hằng giúp đọc rõ hơn nhưng không thay thế việc mô hình hóa **thời điểm, khoảng thời gian và múi giờ** đúng nghĩa.

### 2.3. Phí, tỷ lệ, hạn mức và phép làm tròn

~~~typescript
const discount = Math.floor(subtotalVnd * 0.1);
const shipping = isExpress ? 50_000 : 25_000;
~~~

**0.1** có thể là 10% giảm giá VIP, thuế hoặc phí dịch vụ. **50_000** và **25_000** có thể là mức phí giao hàng. Nên dùng tên mô tả vai trò, ví dụ **VIP_DISCOUNT_RATE**, **DOMESTIC_EXPRESS_FEE_VND**, **DOMESTIC_STANDARD_FEE_VND**.

Đừng vội dùng một hằng **TEN_PERCENT = 0.1** cho tất cả chính sách 10%. Hai quy tắc hiện cùng tỷ lệ nhưng có **lý do thay đổi khác nhau** không nên bị gắn với một nguồn dữ liệu chung. Hãy đặt tên theo **nghĩa nghiệp vụ**, không chỉ theo giá trị số.

Với tiền tệ, thêm vấn đề về kiểu biểu diễn:

- **500_000 VND** thường có thể biểu diễn bằng số nguyên đồng trong hệ thống minh họa.
- **USD** thường có phần nhỏ của tiền tệ, nhưng việc quy đổi, làm tròn và giới hạn độ chính xác phải theo yêu cầu sản phẩm.
- **JavaScript number** không bảo đảm biểu diễn chính xác mọi số nguyên lớn hoặc mọi phân số thập phân. Chọn đơn vị nhỏ nhất, giới hạn hợp lệ, hoặc kiểu decimal phù hợp trước khi thiết kế phép tính quan trọng.

### 2.4. Mã thuật toán, bit flag và giao thức

Không phải số nào có tên ngầm cũng là quy tắc nghiệp vụ:

~~~typescript
const first = values[0];
const next = currentIndex + 1;
const maxByte = 255;
~~~

**0** và **1** trong các thao tác chỉ số cơ bản có thể hoàn toàn rõ. **255** có thể là giá trị tối đa của byte, nhưng trong bộ xử lý ảnh hoặc giao thức, một tên như **MAX_UINT8_VALUE** sẽ giúp tránh nhầm với mã màu hay giới hạn khác.

Với các giao thức đã có định nghĩa chính thức, ưu tiên dùng **hằng/enum tiêu chuẩn của thư viện đang dùng** khi nó diễn đạt đúng hợp đồng. Không tự tạo nhiều hằng nghiệp vụ cho những con số chuẩn có thể đã được thư viện cung cấp.

## 3. Những nhóm magic strings thường gặp

### 3.1. Mã trạng thái và loại nghiệp vụ

~~~typescript
if (order.status === "PAID") { /* ... */ }
if (order.status === "PADI") { /* lỗi gõ, nhưng TypeScript vẫn chấp nhận nếu status là string */ }
if (shipment.type === "EXPRESS") { /* ... */ }
~~~

Khi trường **status** chỉ có kiểu **string**, compiler không biết đâu là giá trị hợp lệ. Một lỗi gõ **"PADI"** có thể khiến nhánh không bao giờ chạy, và lỗi chỉ xuất hiện khi runtime gặp dữ liệu liên quan.

Giải pháp nhẹ trong TypeScript có thể là một **union type**:

~~~typescript
type OrderStatus = "DRAFT" | "PAID" | "CANCELLED";

function canIssueReceipt(status: OrderStatus): boolean {
  return status === "PAID";
}
~~~

Đoạn này ràng buộc giá trị ở **thời điểm kiểm tra kiểu**. Nó không tự xác thực dữ liệu JSON từ bên ngoài: payload nhận qua HTTP hoặc đọc database vẫn phải kiểm tra ở ranh giới nhập nếu có thể chứa dữ liệu không tin cậy hoặc dữ liệu cũ.

### 3.2. Chuỗi sự kiện và khóa tích hợp

~~~typescript
eventBus.publish("OrderPaid", payload);
eventBus.subscribe("OrderPaId", handler); // Lệch chữ hoa/thường.
~~~

Ở đây chuỗi là một **hợp đồng tích hợp**. Đặt tên tập trung có thể tránh lỗi gõ:

~~~typescript
const DOMAIN_EVENT = {
  ORDER_PAID: "OrderPaid",
  ORDER_CANCELLED: "OrderCancelled"
} as const;

eventBus.publish(DOMAIN_EVENT.ORDER_PAID, payload);
eventBus.subscribe(DOMAIN_EVENT.ORDER_PAID, handler);
~~~

Tuy vậy, đồng bộ tên sự kiện **chưa đủ**: payload, phiên bản, tính idempotent, thời điểm phát và chính sách xử lý lỗi cũng là một phần contract. Nếu hai hệ thống có bản phát hành độc lập, một file constants dùng chung có thể cần quản lý tương thích phiên bản; không nên gộp mã giữa các hệ thống chỉ để xóa mọi chuỗi lặp.

### 3.3. Mã quốc gia, tiền tệ, vai trò, khóa cấu hình

~~~typescript
if (customer.countryCode === "VN") { /* ... */ }
if (user.role === "ADMIN") { /* ... */ }
const apiKey = environment["PAYMENT_API_KEY"];
~~~

**"VN"** là mã quốc gia, **"ADMIN"** là vai trò, **"PAYMENT_API_KEY"** là tên khóa cấu hình. Chúng thuộc **ba loại khái niệm khác nhau**:

| Chuỗi | Rủi ro chính | Cách tổ chức có thể phù hợp |
| --- | --- | --- |
| **"VN"** | Gõ sai, nhầm mã với tên hiển thị, quên phạm vi quốc gia hỗ trợ. | Kiểu hoặc constant theo mã quốc gia; tách chính sách theo thị trường nếu cần. |
| **"ADMIN"** | Viết khác chữ hoa, thiếu danh sách vai trò hợp lệ, phân quyền rải rác. | Kiểu vai trò/permission và logic phân quyền tập trung có test. |
| **"PAYMENT_API_KEY"** | Khóa cấu hình bị gõ lệch hoặc thiếu khi triển khai. | Một lớp/hàm đọc cấu hình có validation ở lúc khởi động. |

Một hằng tên **ADMIN_ROLE** không thay thế được kiểm tra quyền truy cập. Tương tự, tên **API_KEY** không nên được nhầm với **giá trị bí mật**: khóa cấu hình có thể viết trong code, nhưng bí mật phải được cung cấp và bảo vệ theo cơ chế triển khai phù hợp.

### 3.4. Chuỗi hiển thị không tự động là magic string

~~~typescript
return "Không tìm thấy đơn hàng";
~~~

Chuỗi này có thể là thông báo cho người dùng, không phải mã điều khiển logic. Nếu cần đa ngôn ngữ, hãy đưa nội dung vào cơ chế localization theo nhu cầu. Không cần tạo một constant riêng cho mọi câu văn chỉ vì nó là literal, đặc biệt khi chuỗi ngắn và chỉ dùng một nơi.

Ngược lại, **"Không tìm thấy đơn hàng"** không nên được dùng làm điều kiện so sánh lỗi: ngôn ngữ hiển thị có thể thay đổi, trong khi **mã lỗi** cần hợp đồng ổn định.

## 4. Phân biệt literal hiển nhiên với literal mang nghĩa ngầm

Một cuộc review tốt tránh biến mọi **0**, **1** hoặc **""** thành hàng loạt constant:

| Đoạn mã | Có khả năng magic? | Câu hỏi quan trọng |
| --- | --- | --- |
| **items.length === 0** | Thường không. | **0** biểu diễn danh sách rỗng rất rõ. |
| **index + 1** | Thường không. | **1** chỉ bước kế tiếp trong phép tăng chỉ số. |
| **score >= 80** | Thường có. | **80** là ngưỡng qua môn, cấp độ hay cấu hình từng chương trình? |
| **timeoutMs = 30_000** | Tùy ngữ cảnh. | Tên đã có đơn vị, nhưng vì sao 30 giây và có phải quy tắc vận hành không? |
| **Math.round(value * 100) / 100** | Có thể. | **100** tượng trưng hai chữ số thập phân; liệu cách làm tròn này có đúng cho tiền hay chỉ là hiển thị? |
| **order.status === "PAID"** | Có thể. | **"PAID"** là mã trạng thái trong hợp đồng nào, được kiểm soát ở đâu? |
| **headers["Content-Type"]** | Thường là giao thức tiêu chuẩn. | Framework có cung cấp API hoặc constant phù hợp không? |
| **user.email === ""** | Thường không, nhưng đáng xem validation. | Có cần phân biệt chuỗi rỗng, khoảng trắng và null không? |
| **priority === 3** | Thường có. | **3** có nghĩa ưu tiên cao, mức cảnh báo hay số thứ tự? |
| **slice(0, 10)** | Tùy ngữ cảnh. | **10** là giới hạn sản phẩm, số ký tự định dạng hay tham số giao diện? |

**Tiêu chí thực dụng:** nếu người đọc cần biết một quy tắc **không được thể hiện ở nơi dùng**, literal đó đáng xem xét; nếu literal đã hiển nhiên về nghĩa trong phép toán đơn giản, việc thêm tên có thể làm mã dài và khó đọc hơn.

## 5. Ví dụ xuyên suốt: phát hiện magic numbers và magic strings trong tính phí giao hàng

Giả sử nền tảng bán hàng có **chính sách minh họa**:

1. Chỉ báo phí cho đơn ở trạng thái **PAID**.
2. Giao trong nước (mã quốc gia **VN**) bằng phương thức **STANDARD** có phí **25.000 VND**.
3. Đơn trong nước, phương thức STANDARD, giá trị hàng **từ 500.000 VND trở lên** được miễn phí.
4. Giao trong nước **EXPRESS** có phí **50.000 VND**, không được miễn theo ngưỡng trên.
5. Giao quốc tế có phí cố định **150.000 VND**, bất kể phương thức trong ví dụ.

Đây là dữ liệu giả định để phân tích thiết kế, không phải bảng phí kinh doanh thực tế. Trong sản phẩm thật, định nghĩa subtotal, thuế, khoản giảm giá và phí áp dụng khi nào phải được xác nhận.

### 5.1. Code ban đầu: giá trị vừa giấu ý nghĩa vừa bị duy trì lặp

~~~typescript
type ShippingInputBefore = {
  status: string;
  countryCode: string;
  method: string;
  subtotalVnd: number;
};

function shippingFeeBefore(order: ShippingInputBefore): number {
  if (order.status !== "PAID") {
    throw new Error("NOT_PAID");
  }

  if (order.countryCode === "VN") {
    if (order.method === "EXPRESS") return 50_000;
    if (order.subtotalVnd >= 500_000) return 0;
    return 25_000;
  }

  return 150_000;
}

function showFreeShippingBadgeBefore(
  order: ShippingInputBefore
): boolean {
  return order.status === "PAID"
    && order.countryCode === "VN"
    && order.method !== "EXPRESS"
    && order.subtotalVnd >= 500_000;
}
~~~

Những quan sát có thể kiểm tra:

- **500_000** là ngưỡng chính sách, bị biểu diễn hai lần ở phép tính phí và điều kiện hiển thị badge.
- **25_000**, **50_000**, **150_000** có đơn vị là VND và ứng với ba trường hợp khác nhau; không thể đọc ý nghĩa từ con số.
- **"PAID"**, **"VN"**, **"EXPRESS"** là các mã mang ý nghĩa miền hoặc giao thức, nhưng kiểu **string** chấp nhận cả lỗi gõ và giá trị không hợp lệ.
- Hai nơi đang tự trả lời câu hỏi **“phí có bằng 0 không?”**. Nếu thêm ngoại lệ miễn phí, badge có thể lệch với kết quả báo phí.
- Trong phiên bản này, mọi giá trị **method** không bằng **"EXPRESS"** bị coi là giao tiêu chuẩn ở nội địa. Đổi sang kiểu chỉ nhận STANDARD/EXPRESS có thể làm thay đổi cách xử lý input sai; đó cần được nhận diện khi refactor.

**Giả thuyết nguyên nhân:** chính sách phí vận chuyển chưa có một nơi sở hữu rõ. Việc tách các số thành hằng chỉ giải quyết một phần; nếu badge tiếp tục tính lại điều kiện, nguy cơ sai lệch vẫn tồn tại.

### 5.2. Bước nhỏ: đặt tên cho trạng thái, phương thức và chính sách

~~~typescript
const ORDER_STATUS = {
  DRAFT: "DRAFT",
  PAID: "PAID",
  CANCELLED: "CANCELLED"
} as const;

type OrderStatus =
  typeof ORDER_STATUS[keyof typeof ORDER_STATUS];

const SHIPPING_METHOD = {
  STANDARD: "STANDARD",
  EXPRESS: "EXPRESS"
} as const;

type ShippingMethod =
  typeof SHIPPING_METHOD[keyof typeof SHIPPING_METHOD];

const COUNTRY_CODE_VN = "VN";

const SHIPPING_RULES = {
  FREE_STANDARD_THRESHOLD_VND: 500_000,
  DOMESTIC_STANDARD_FEE_VND: 25_000,
  DOMESTIC_EXPRESS_FEE_VND: 50_000,
  INTERNATIONAL_FLAT_FEE_VND: 150_000
} as const;
~~~

Các tên cho biết **giá trị này đại diện cho điều gì**, và hậu tố **VND** tránh nhầm đơn vị. Các tập giá trị còn giúp TypeScript phát hiện lỗi gõ trong mã đã được kiểm tra kiểu.

**Lưu ý kỹ thuật:** **as const** giữ các literal type và khiến thuộc tính của object không được gán lại trong TypeScript. Nó **không tự đóng băng dữ liệu sâu ở runtime**, cũng không xác minh JSON nhận từ API. Khi code có đầu vào ngoài hệ thống, phải đặt validation ở ranh giới nhập.

### 5.3. Bước tiếp: tập trung quyết định phí ở một hàm

Dưới đây là một thiết kế tối thiểu cho đúng chính sách được mô tả. Nó dùng các hằng, kiểu vừa định nghĩa và trả về một **kết quả đã quyết định**, để các nơi hiển thị không tự lập lại điều kiện:

~~~typescript
type ShippingInput = {
  status: OrderStatus;
  countryCode: string;
  method: ShippingMethod;
  subtotalVnd: number;
};

type ShippingQuote = {
  feeVnd: number;
  isFree: boolean;
};

function quoteShipping(order: ShippingInput): ShippingQuote {
  if (order.status !== ORDER_STATUS.PAID) {
    throw new Error("NOT_PAID");
  }

  let feeVnd: number;

  if (order.countryCode !== COUNTRY_CODE_VN) {
    feeVnd = SHIPPING_RULES.INTERNATIONAL_FLAT_FEE_VND;
  } else if (order.method === SHIPPING_METHOD.EXPRESS) {
    feeVnd = SHIPPING_RULES.DOMESTIC_EXPRESS_FEE_VND;
  } else if (
    order.subtotalVnd >= SHIPPING_RULES.FREE_STANDARD_THRESHOLD_VND
  ) {
    feeVnd = 0;
  } else {
    feeVnd = SHIPPING_RULES.DOMESTIC_STANDARD_FEE_VND;
  }

  return { feeVnd, isFree: feeVnd === 0 };
}

function showFreeShippingBadge(order: ShippingInput): boolean {
  if (order.status !== ORDER_STATUS.PAID) return false;
  return quoteShipping(order).isFree;
}
~~~

Trong hàm này, **0** không nhất thiết cần tên hằng riêng: ở ngữ cảnh **feeVnd = 0**, nó diễn đạt trực tiếp “không thu phí”. **isFree** là thông tin được suy ra từ **feeVnd**, nên không thêm một điều kiện chính sách mới.

So với code đầu, phiên bản này cải thiện cả ba khía cạnh:

| Khía cạnh | Trước | Sau |
| --- | --- | --- |
| **Số và đơn vị** | **500_000**, **25_000** không có tên. | Tên chính sách và hậu tố VND nói rõ ý nghĩa. |
| **Chuỗi trạng thái/loại** | Mọi thuộc tính là **string**. | TypeScript dùng tập giá trị hợp lệ cho status/method ở code được kiểm tra kiểu. |
| **Nguồn quyết định** | Hàm tính phí và badge tự kiểm tra cùng ngưỡng. | Một hàm **quoteShipping** quyết định phí; badge dùng kết quả. |
| **Thay đổi ngưỡng** | Dễ sót một trong nhiều chỗ so sánh. | Chỉnh ngưỡng ở chính sách, kiểm tra một bộ quy tắc. |
| **Test** | Phải kiểm tra công thức bị sao chép. | Test policy theo các nhánh và test tích hợp các nơi tiêu thụ. |

### 5.4. Hai hạn chế cần nói rõ

**Thứ nhất: chuẩn hóa input là công việc riêng.** Trong code ban đầu, một method không phải EXPRESS vẫn được tính theo phí STANDARD. Sau khi dùng kiểu **ShippingMethod**, ý định là chỉ cho phép hai giá trị. Nếu nguồn JSON có **"FAST"**, không được lặng lẽ ép kiểu bằng **as ShippingMethod** rồi giả vờ input hợp lệ. Cần xác định hợp đồng: từ chối giá trị không hỗ trợ, hoặc giữ hành vi cũ có chủ đích trong giai đoạn chuyển đổi. Đây có thể là **thay đổi hành vi**, không được gộp âm thầm vào refactoring.

**Thứ hai: quy tắc có thể có thời điểm hiệu lực.** Nếu đơn đã được chốt phí 25.000 VND, đổi hằng thành 30.000 VND sau đó không có nghĩa mọi hóa đơn lịch sử phải tính lại. Trong hệ thống thật có thể cần lưu **ShippingQuote đã được chấp thuận**, mã phiên bản chính sách hoặc thời điểm hiệu lực. Không nên luôn tính lại từ giá trị hằng hiện tại khi xuất lại hóa đơn cũ.

## 6. Kiểm thử để bảo vệ ý nghĩa và điều kiện biên

Một tên hằng đẹp không đủ chứng minh refactor đúng. Hãy bắt đầu từ hành vi hiện có đã được xác nhận. Với chính sách minh họa, các ca quan trọng gồm:

| Ca | Input chính | Kết quả kỳ vọng |
| --- | --- | --- |
| Nội địa tiêu chuẩn dưới ngưỡng | VN, STANDARD, **499.999 VND**, PAID. | Phí **25.000 VND**, không miễn. |
| Nội địa tiêu chuẩn đúng ngưỡng | VN, STANDARD, **500.000 VND**, PAID. | Phí **0 VND**, miễn. |
| Nội địa tiêu chuẩn trên ngưỡng | VN, STANDARD, **500.001 VND**, PAID. | Phí **0 VND**, miễn. |
| Nội địa nhanh dù đạt ngưỡng | VN, EXPRESS, **700.000 VND**, PAID. | Phí **50.000 VND**, không miễn. |
| Quốc tế dù đạt ngưỡng | US, STANDARD, **700.000 VND**, PAID. | Phí **150.000 VND**, không miễn. |
| Đơn chưa trả tiền | VN, STANDARD, **700.000 VND**, DRAFT. | **quoteShipping** từ chối; badge trả false. |

Ví dụ test bằng Jest hoặc Vitest. Đoạn test giả định những khai báo **ShippingInput**, **ORDER_STATUS**, **SHIPPING_METHOD** và **quoteShipping** của mục 5 đã có trong phạm vi import:

~~~typescript
const paidDomesticStandard = (
  subtotalVnd: number
): ShippingInput => ({
  status: ORDER_STATUS.PAID,
  countryCode: COUNTRY_CODE_VN,
  method: SHIPPING_METHOD.STANDARD,
  subtotalVnd
});

describe("shipping policy", () => {
  it.each([
    [499_999, 25_000, false],
    [500_000, 0, true],
    [500_001, 0, true]
  ])("subtotal %i -> fee %i", (subtotal, fee, isFree) => {
    expect(quoteShipping(paidDomesticStandard(subtotal))).toEqual({
      feeVnd: fee,
      isFree
    });
  });

  it("does not waive express shipping at the threshold", () => {
    expect(quoteShipping({
      ...paidDomesticStandard(700_000),
      method: SHIPPING_METHOD.EXPRESS
    }).feeVnd).toBe(50_000);
  });

  it("uses international flat fee", () => {
    expect(quoteShipping({
      ...paidDomesticStandard(700_000),
      countryCode: "US"
    }).feeVnd).toBe(150_000);
  });

  it("rejects an unpaid order and hides its badge", () => {
    const draft: ShippingInput = {
      ...paidDomesticStandard(700_000),
      status: ORDER_STATUS.DRAFT
    };

    expect(() => quoteShipping(draft)).toThrow("NOT_PAID");
    expect(showFreeShippingBadge(draft)).toBe(false);
  });
});
~~~

**Phạm vi test:** Các ca trên chứng minh những ví dụ cụ thể, chưa chứng minh mọi input. Trước khi áp dụng thật, cần test thêm subtotal âm, giá trị vượt giới hạn biểu diễn, dữ liệu JSON không hợp lệ, quốc gia chưa được hỗ trợ, chính sách ưu đãi chồng lấn và thời điểm chốt phí nếu các tình huống đó thuộc hợp đồng.

### 6.1. Test trước/sau để phân biệt refactoring với đổi quy tắc

Với input hợp lệ cho cả hai phiên bản, có thể viết **characterization test** so sánh kết quả:

~~~typescript
const input = paidDomesticStandard(500_000);

const before = shippingFeeBefore({
  status: input.status,
  countryCode: input.countryCode,
  method: input.method,
  subtotalVnd: input.subtotalVnd
});

const after = quoteShipping(input).feeVnd;
expect(after).toBe(before);
~~~

Nếu trước đây giá trị không hợp lệ được chấp nhận còn phiên bản mới sẽ từ chối, hãy ghi thành thay đổi hợp đồng **riêng**, có test và quyết định nghiệp vụ rõ ràng. Không nên coi mọi thay đổi từ **string** sang **union type** là một refactor vô hại ở ranh giới runtime.

## 7. Chọn mức trừu tượng phù hợp: từ hằng có tên đến value object

Một nhóm có thể làm quá tay khi gặp magic literals: thay vì đặt tên một ngưỡng, họ tạo nhiều lớp với factory, registry và inheritance. Cần chọn mức bảo vệ **tương xứng với vấn đề đang có**.

| Vấn đề đã kiểm chứng | Giải pháp vừa đủ thường hợp lý | Khi nào cân nhắc mức cao hơn? |
| --- | --- | --- |
| Một số cố định khó hiểu trong một phép tính. | **Hằng có tên** hoặc biến giải thích ý nghĩa. | Khi số thuộc chính sách thay đổi theo ngữ cảnh hoặc cần nguồn cấu hình riêng. |
| Cùng một quy tắc số bị tính ở nhiều nơi. | Tập trung **policy function** có tên, input và output rõ. | Khi có nhiều biến thể nghiệp vụ thực sự thay đổi độc lập. |
| Trường string chứa tập trạng thái cố định. | **String union**, enum hoặc object **as const** theo phong cách dự án. | Khi có luật chuyển trạng thái và hành vi riêng, cân nhắc state machine/đối tượng miền. |
| Giá trị phải có bất biến (ví dụ phần trăm trong 0–100). | Hàm tạo có validation, hoặc **value object**. | Khi nhiều phép toán miền cần bảo toàn bất biến và đơn vị. |
| Bộ giá trị thường đi cùng nhau theo một ý nghĩa. | **Parameter object** hoặc record có tên trường rõ. | Khi chúng có hành vi, bất biến hoặc vòng đời riêng, tạo value object. |
| Ngưỡng thay đổi theo thị trường, ngày hoặc hợp đồng. | **Chính sách cấu hình có kiểu, validation và nguồn quyền quyết định rõ**. | Khi có phiên bản hiệu lực và nhiều policy, cân nhắc mô hình quản lý rule/version. |

### 7.1. Khi hằng số là đủ

~~~typescript
const MAX_LOGIN_ATTEMPTS = 5;

function shouldLockAccount(failedAttempts: number): boolean {
  return failedAttempts >= MAX_LOGIN_ATTEMPTS;
}
~~~

Đoạn này rõ nếu hệ thống hiện tại có một giới hạn đăng nhập chung đã được xác nhận. Không cần tạo **AttemptLimitFactory** hoặc **SecurityRuleRegistry** chỉ vì muốn “linh hoạt”. Nhưng nếu giới hạn thực sự khác theo loại tài khoản hay chính sách chống gian lận, một hằng cố định sẽ chưa đủ diễn đạt yêu cầu.

### 7.2. Khi value object giúp giữ bất biến

Giả sử tỷ lệ giảm giá được truyền qua nhiều hàm. Dùng **number** tự do cho phép -0.5 hoặc 7.5 nếu không kiểm tra:

~~~typescript
type DiscountRate = Readonly<{ fraction: number }>;

function createDiscountRate(fraction: number): DiscountRate {
  if (!Number.isFinite(fraction) || fraction < 0 || fraction > 1) {
    throw new Error("Discount rate must be between 0 and 1");
  }
  return Object.freeze({ fraction });
}

function calculateDiscountVnd(
  subtotalVnd: number,
  rate: DiscountRate
): number {
  return Math.floor(subtotalVnd * rate.fraction);
}

const vipRate = createDiscountRate(0.1);
const discountVnd = calculateDiscountVnd(500_000, vipRate);
~~~

Trong ví dụ, đối tượng này đảm bảo tỷ lệ nằm trong **[0, 1]** tại lúc tạo và không bị sửa qua thuộc tính **fraction** sau đó. **Object.freeze** áp dụng ở mức nông; do object chỉ chứa number nên đủ cho cấu trúc minh họa.

Nhưng **DiscountRate** chưa bảo đảm subtotal là số tiền VND hợp lệ; việc nhập số âm, quá lớn, không nguyên hoặc trộn ngoại tệ vẫn cần giải quyết theo hợp đồng riêng. Chỉ tạo **Money** value object khi nó giúp bảo vệ đơn vị, tính chính xác, phép toán và bất biến có thật, không vì nguyên tắc “mọi number đều phải được bọc lại”.

### 7.3. Khi có nhiều đơn vị: lỗi không nằm ở magic number duy nhất

~~~typescript
function estimateArrival(duration: number, startedAtMs: number): number {
  return startedAtMs + duration;
}
~~~

**duration** là giây hay mili giây? Có thể cải thiện bằng tên:

~~~typescript
function estimateArrival(
  durationSeconds: number,
  startedAtMs: number
): number {
  const MILLISECONDS_PER_SECOND = 1_000;
  return startedAtMs + durationSeconds * MILLISECONDS_PER_SECOND;
}
~~~

Nếu hệ thống trao đổi nhiều đơn vị giữa nhiều module, cân nhắc **Duration**, **Instant** hoặc kiểu đơn vị rõ ràng để tránh cộng nhầm. Hãy chọn giải pháp theo phạm vi sử dụng: đổi tên và một phép chuyển đổi có thể đủ cho hàm nhỏ; thư viện thời gian chuyên biệt có thể cần khi xử lý timezone và lịch.

## 8. Hằng trong code, cấu hình hay dữ liệu nghiệp vụ?

Một câu hỏi quan trọng sau khi đặt tên giá trị là: **Ai có quyền đổi nó và khi nào nó có hiệu lực?**

| Bản chất giá trị | Ví dụ | Vị trí thường phù hợp |
| --- | --- | --- |
| Quy tắc ổn định, áp dụng chung trong phiên bản hiện tại. | Mức retry mặc định của một tác vụ đơn giản. | Hằng có tên trong module có trách nhiệm. |
| Chính sách thay đổi theo thị trường, sản phẩm hoặc chương trình. | Ngưỡng miễn phí vận chuyển theo quốc gia. | Module chính sách với tham số/cấu hình đã được validation. |
| Giá trị vận hành khác theo môi trường triển khai. | Timeout của kết nối, tên endpoint, số worker. | Cấu hình môi trường có kiểm tra kiểu và giới hạn. |
| Hợp đồng bên ngoài. | Mã trạng thái API, mã quốc gia hoặc tên sự kiện. | Kiểu/hằng theo hợp đồng và adapter ánh xạ ở ranh giới. |
| Giá trị cần lưu theo từng giao dịch hoặc thời điểm. | Thuế suất đã áp dụng, tỷ giá đã chốt, phí vận chuyển đã duyệt. | Bản ghi giao dịch hoặc snapshot chính sách phù hợp, không chỉ đọc hằng hiện hành. |
| Dữ liệu người dùng nhập. | Số lượng sản phẩm, địa chỉ, tên khách hàng. | Dữ liệu có validation; không biến thành hằng. |

**Không phải mọi magic number nên chuyển sang file config.** Một file cấu hình với hàng trăm khóa không có validation có thể chỉ **chuyển sự mơ hồ khỏi code**. Việc cho phép đổi runtime còn có chi phí: quản lý nguồn sự thật, kiểm soát quyền thay đổi, lịch sử, test theo phiên bản và chính sách rollback.

Khi một giá trị cần cấu hình, hãy ghi rõ **đơn vị**, **kiểu**, **giới hạn hợp lệ**, **mặc định nếu thiếu**, **nguồn chủ quản** và **thời điểm hiệu lực**. Không chỉ biến **500_000** thành khóa **shipping.threshold** rồi coi vấn đề đã xong.

## 9. Quy trình phát hiện và chẩn đoán magic literals

### Bước 1 — Tìm ứng viên bằng quan sát

Trong code review hoặc tìm kiếm mã nguồn, chú ý:

- Các số trực tiếp ở **if**, **switch**, phép tính phí, giới hạn, timeout và so sánh điều kiện biên.
- Các chuỗi trực tiếp biểu thị status, role, loại thanh toán, event, routing hoặc khóa cấu hình.
- Cùng một số/chuỗi xuất hiện ở nhiều module có trách nhiệm khác nhau.
- Giá trị khó giải thích nếu bỏ comment bên cạnh.
- Các phép tính lẫn **giây/mili giây**, **đồng/xu**, **phần trăm/phân số**.

Đây mới là **ứng viên**. Một phép tìm **500000** không bắt được **500_000**, giá trị tính qua công thức hoặc bản sao ngữ nghĩa khác chữ. Công cụ phát hiện trùng literal hỗ trợ tìm vị trí, nhưng không thể tự xác nhận ý nghĩa nghiệp vụ.

### Bước 2 — Hỏi literal này thực sự đại diện cho điều gì

Với mỗi giá trị, ghi:

| Câu hỏi | Ví dụ với **500_000** |
| --- | --- |
| **Ý nghĩa** | Ngưỡng miễn phí giao hàng tiêu chuẩn nội địa. |
| **Đơn vị** | VND, số nguyên đồng. |
| **Phạm vi** | Chỉ đơn nội địa, phương thức STANDARD. |
| **Thời điểm** | Được áp dụng khi tạo/chốt báo giá, theo hợp đồng đã xác nhận. |
| **Nguồn quyền quyết định** | Chính sách vận chuyển của đội phụ trách sản phẩm. |
| **Ranh giới** | Đúng bằng 500.000 được miễn hay chưa? |
| **Lý do thay đổi** | Quy định ưu đãi vận chuyển, không phải thay giao diện. |

Nếu chưa thể trả lời, cần hỏi chủ sở hữu domain hoặc tìm test, tài liệu và lịch sử thay đổi. Tên hằng tự đoán có thể đóng đinh **ý nghĩa sai** vào mã.

### Bước 3 — Truy các nơi sử dụng và phân biệt trùng ý nghĩa với trùng chữ

Ví dụ cả **tỷ lệ thuế** và **giảm giá VIP** đều có giá trị **0.1**. Chúng không có cùng lý do thay đổi. Ngược lại, ngưỡng miễn phí vận chuyển có thể xuất hiện dưới dạng **subtotal >= 500_000**, **subtotal > 499_999**, hoặc **subtotal / 1_000 >= 500**. Các biểu thức khác chữ có thể cùng đại diện cho **một quyết định** và cần kiểm tra để tránh lệch.

Phân biệt **trùng cú pháp** với **trùng tri thức** là trọng tâm của DRY và giúp xác định nơi cần policy chung.

### Bước 4 — Đặt giả thuyết nguyên nhân và phản chứng

| Giả thuyết | Bằng chứng ủng hộ | Phản chứng hoặc giải thích thay thế |
| --- | --- | --- |
| Một chính sách bị sao chép. | Nhiều nơi đổi cùng ngưỡng theo một yêu cầu; từng có bug do sửa sót. | Các ngưỡng chỉ tình cờ cùng giá trị, có chủ quản và lịch hiệu lực khác. |
| Magic string tạo lỗi trạng thái. | Có bug từ sai chữ hoa/thường hoặc giá trị không hỗ trợ. | Chuỗi là nhãn hiển thị đơn lẻ, không tham gia quyết định. |
| Một number không đủ diễn đạt đơn vị. | Các bug do cộng giây với ms hoặc dùng VND thay cho đơn vị khác. | Tên tham số và API đã biểu diễn đơn vị rõ, không có đường truyền nhầm. |
| Cần value object. | Có nhiều bất biến, phép toán miền và trường hợp truyền sai loại giá trị. | Chỉ một hằng đơn giản, không có hành vi hay bất biến đáng trừu tượng hóa. |
| Cần cấu hình thay vì constant. | Giá trị khác theo thị trường, phiên bản hợp đồng, môi trường hoặc thời điểm. | Chỉ có một quy tắc cố định, chưa có nhu cầu đổi linh hoạt. |

### Bước 5 — Kiểm tra test và điều kiện biên

Với ngưỡng **500_000**, test ít nhất **499_999**, **500_000**, **500_001**, cùng các ngoại lệ phương thức giao hàng. Với chuỗi trạng thái, test mỗi mã hợp lệ, giá trị thiếu, giá trị không hỗ trợ và hành vi runtime tại ranh giới API.

Không nên chỉ đổi literal thành constant rồi bỏ qua test: **thứ tự điều kiện**, **dấu >= so với >**, **làm tròn tiền**, **thời điểm chốt** và **giá trị mặc định** có thể ảnh hưởng hành vi.

### Bước 6 — Chọn giải pháp nhỏ nhất giải quyết nguyên nhân

~~~mermaid
flowchart TD
  A["Phát hiện literal khó hiểu"] --> B["Xác minh ý nghĩa, đơn vị, chủ sở hữu"]
  B --> C{"Chỉ thiếu tên rõ?"}
  C -- "Có" --> D["Đặt tên hằng hoặc biến"]
  C -- "Không" --> E{"Đang lặp một quyết định?"}
  E -- "Có" --> F["Tập trung policy và kết quả"]
  E -- "Không" --> G{"Có bất biến hoặc loại giá trị cần bảo vệ?"}
  G -- "Có" --> H["Kiểu miền / value object / validation"]
  G -- "Không" --> I["Giữ literal nếu đã rõ, hoặc cải thiện ngữ cảnh"]
  D --> J["Test ranh giới và rà soát caller"]
  F --> J
  H --> J
  I --> J
~~~

Trong sơ đồ, nhánh **“chỉ thiếu tên rõ”** giả định đã kiểm tra rằng không có vấn đề trùng chính sách hoặc bất biến sâu hơn. Khi một giá trị cần cấu hình theo thời điểm, cần bổ sung nhánh quản lý chính sách và version theo yêu cầu thực tế.

### Bước 7 — Đo lại chi phí bảo trì

Sau refactor, giả lập yêu cầu “đổi ngưỡng miễn phí giao tiêu chuẩn nội địa”. Nếu mọi nơi hiển thị phí chỉ dùng cùng kết quả báo giá, thay đổi đã trở nên cục bộ hơn. Nếu đổi constant nhưng ba chỗ vẫn có điều kiện riêng, lỗi phân tán quyết định có thể còn nguyên.

Không đo thành công bằng **số literal được thay thế** duy nhất. Đánh giá khả năng tìm đúng chính sách, phạm vi sửa, lỗi sót, test và số phụ thuộc mới.

## 10. Một số cách refactor sai và nguyên nhân

### 10.1. Gộp mọi số giống nhau vào một constant chung

~~~typescript
const TEN_PERCENT = 0.1;

const vipDiscount = subtotalVnd * TEN_PERCENT;
const serviceFee = bookingPriceVnd * TEN_PERCENT;
~~~

Nếu tỷ lệ khuyến mãi và phí dịch vụ có **vòng đời độc lập**, thay một quy tắc sẽ vô tình làm đổi quy tắc còn lại. Đúng hơn là **VIP_DISCOUNT_RATE** và **SERVICE_FEE_RATE** trong hai chính sách, ngay cả khi cả hai đang bằng **0.1**.

### 10.2. Tạo enum cho mọi chuỗi chỉ xuất hiện một lần

Một chuỗi hiển thị **"Đã lưu"** không mặc nhiên cần enum hay class. Việc thêm trừu tượng không mang trách nhiệm thật có thể làm khó theo dõi. Với thông điệp hiển thị, ưu tiên giải pháp localization khi nhu cầu đa ngôn ngữ, tái sử dụng hoặc nội dung do nhóm quản trị quản lý đã xuất hiện.

### 10.3. Dùng hằng có tên nhưng để nhiều nơi tự quyết định

~~~typescript
const FREE_SHIPPING_THRESHOLD_VND = 500_000;

// Controller
const free = subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND;

// Email
const showFreeBadge =
  countryCode === "VN" && subtotalVnd >= FREE_SHIPPING_THRESHOLD_VND;
~~~

Hằng được chia sẻ, nhưng **phạm vi chính sách** không thống nhất: controller quên điều kiện nội địa, cả hai đều chưa xét giao nhanh. Nên tập trung **câu trả lời nghiệp vụ** qua hàm quote hoặc dữ liệu đã chốt, thay vì chỉ tập trung một số.

### 10.4. Đưa mọi giá trị vào config để tránh magic numbers

Nếu mọi phép tính có thể bị thay đổi qua file config mà không có validation, một cấu hình sai có thể làm hỏng nhiều hành vi; test cũng khó biết phiên bản quy tắc nào đang chạy. Chỉ tạo cấu hình cho **những giá trị thực sự cần thay đổi theo môi trường/ngữ cảnh** và bảo vệ bằng kiểu, giới hạn, kiểm toán và test.

### 10.5. Dùng TypeScript type để giả định input runtime an toàn

~~~typescript
type Tier = "BASIC" | "GOLD";

const tier = payload.tier as Tier;
~~~

Phép ép kiểu **as Tier** không kiểm tra nội dung **payload.tier**. Nếu payload là **"GLOD"**, runtime vẫn chứa giá trị sai. Với dữ liệu ngoài hệ thống, dùng parser/validator thực sự hoặc ánh xạ trạng thái được kiểm chứng.

### 10.6. “Xóa” magic number bằng tính toán không rõ nghĩa

~~~typescript
const threshold = 5 * 100_000;
~~~

Biểu thức này vẫn không diễn đạt **vì sao ngưỡng là 500.000 VND**. Tách thành phép nhân không tự làm code dễ hiểu. Hãy đặt tên theo chính sách và, khi có ràng buộc, ghi rõ nguồn quyết định.

## 11. Magic literals trong hệ thống có nhiều nhóm phát triển

Một magic string trong một hàm nhỏ có thể gây khó đọc cục bộ. Khi đi qua nhiều service, nó còn trở thành vấn đề **hợp đồng liên hệ thống**:

~~~text
Order Service -- "OrderPaid" --> Message Broker --> Billing Service
                                              --> Notification Service
~~~

Nếu mỗi nhóm tự viết tên sự kiện, thay **"OrderPaid"** sang **"order.paid.v2"** có thể khiến bên phát và bên nhận không đồng bộ. Dùng schema, version hoặc thư viện hợp đồng chung **khi có quy trình phối hợp rõ** sẽ giảm rủi ro. Nhưng việc dùng chung một gói constants không giải quyết các khác biệt về payload, thứ tự sự kiện hay triển khai độc lập.

**Phân biệt hai loại thay đổi:**

- **Refactoring nội bộ:** thay literal thành constant hoặc làm rõ tên mà không làm đổi chuỗi trên wire.
- **Thay đổi hợp đồng bên ngoài:** sửa tên event, mã trạng thái hoặc tên trường JSON. Đây là thay đổi hành vi/tích hợp có thể cần migration, tương thích ngược và phối hợp các bên.

Tương tự với mã quốc gia, phương thức giao hàng, mã lỗi và nhãn vai trò: **chuỗi literal có thể là một phần của dữ liệu lưu trữ và giao thức**, không chỉ là văn bản trong source code.

## 12. Dùng chỉ số và bằng chứng để ưu tiên

| Nguồn bằng chứng | Cách dùng | Giới hạn |
| --- | --- | --- |
| **Static analysis** báo magic numbers/strings. | Tìm ứng viên thiếu ngữ nghĩa để review. | Có false positive với chỉ số mảng, toán học, literal tiêu chuẩn; cũng bỏ sót trùng chính sách khác chữ. |
| **Tìm kiếm literal trong code**. | Xem phạm vi dùng giá trị, tên method và caller liên quan. | Một giá trị xuất hiện nhiều lần không chứng minh cùng ý nghĩa. |
| **Lịch sử Git/PR**. | Tìm các lần đổi quy tắc phải sửa nhiều nơi hoặc bỏ sót. | Một commit thay nhiều file chưa chắc là Shotgun Surgery. |
| **Bug report/incident**. | Tìm sai đơn vị, lỗi chính tả trạng thái, lệch kết quả và lỗi ngưỡng. | Một bug chưa đại diện cho toàn bộ thiết kế. |
| **Test và coverage**. | Kiểm tra điều kiện biên, trường hợp sai kiểu, contract và tính nhất quán. | Coverage cao không bảo đảm assertions đúng hoặc đủ. |
| **Tài liệu nghiệp vụ, người sở hữu chính sách**. | Xác nhận tên, đơn vị, phạm vi và thời điểm hiệu lực. | Tài liệu có thể cũ; cần đối chiếu hệ thống đang chạy. |
| **Churn/co-change**. | Ưu tiên khu vực đổi nhiều, dễ bỏ sót; kiểm tra lý do của từng thay đổi. | Chỉ số tần suất không cho biết literal có sai hay cần trừu tượng hóa. |

Ưu tiên cao hơn cho những giá trị **có tác động nghiệp vụ lớn**, thường xuyên thay đổi, đã gây lỗi hoặc có nhiều bản sao. Các literal trong thuật toán ổn định, rõ nghĩa và được test đầy đủ có thể không cần refactor ngay.

## 13. Tình huống chẩn đoán thực tế

### Tình huống A — Hằng phí được dùng cho hai loại quyết định

**Quan sát:** ứng dụng có hai nơi dùng **25_000**: phí giao nội địa và phí xử lý trả hàng. Người review đề xuất **DEFAULT_FEE_VND = 25_000** dùng chung.

**Chẩn đoán:** cùng giá trị không đồng nghĩa cùng chính sách. Nếu đội vận hành vận chuyển và đội trả hàng được phép thay phí độc lập, gộp sẽ tạo coupling sai. Dùng hai tên theo hai trách nhiệm hoặc hai policy; có thể trùng giá trị mà không vi phạm DRY về ngữ nghĩa.

### Tình huống B — String "CANCELLED" xuất hiện ở bảy module

**Quan sát:** controller, xuất báo cáo và batch job đều so sánh **"CANCELLED"**. Một số nơi dùng **"CANCELED"**.

**Chẩn đoán:** cần xác nhận giá trị chính thức trong dữ liệu lưu trữ và API. Kiểu trạng thái và validation tại ranh giới giúp tránh lỗi gõ. Nếu các module cùng **tự quyết định điều kiện được hủy**, cần xem lại quyền sở hữu policy. Nhưng báo cáo chỉ lọc theo trạng thái có thể vẫn hợp lệ khi dùng chung một contract.

### Tình huống C — 86.400.000 ms có vẻ là “một ngày”

**Quan sát:** API cho phép hủy trước 24 giờ, còn email thông báo “hủy trước một ngày lịch địa phương”. Hai cách hiểu có thể khác khi qua mốc giờ mùa hè hoặc thời điểm cắt theo ngày.

**Chẩn đoán:** trước khi đặt tên **ONE_DAY_MS**, xác nhận yêu cầu là **24 giờ trôi qua** hay **một ngày theo lịch**. Nếu là ngày theo lịch, cần xử lý timezone và ngày địa phương, không chỉ đổi literal thành hằng.

### Tình huống D — Mười trạng thái với nhiều if

**Quan sát:** một Long Method so sánh string với mười mã trạng thái. Nhóm đề xuất tạo một enum rồi giữ nguyên chuỗi **if** dài.

**Chẩn đoán:** enum/union giúp kiểm soát mã hợp lệ nhưng không tự làm rõ **chuyển trạng thái**. Nếu rủi ro đến từ luật chuyển trạng thái phức tạp, cân nhắc bảng chuyển trạng thái hoặc state machine có test. Refactoring phải theo nguyên nhân đã xác nhận.

### Tình huống E — Một mã lỗi HTTP được viết trực tiếp

**Quan sát:** trong adapter HTTP, có **response.status === 404**.

**Chẩn đoán:** **404** là mã chuẩn của giao thức, người có kinh nghiệm có thể hiểu ngay. Dùng hằng tiêu chuẩn của thư viện nếu có thể giúp đọc và tránh nhầm, nhưng không nên lập một class **Error404NumberValueObject** chỉ để loại literal. Quan trọng hơn là ánh xạ lỗi HTTP sang lỗi miền đúng trách nhiệm của adapter.

## 14. Bài tập tự kiểm tra

### Bài 1 — Magic number hay số hiển nhiên?

Cho các biểu thức **list.length === 0**, **quantity + 1**, **score >= 70**, **setTimeout(fn, 15_000)**.

**Hỏi:** Những số nào cần điều tra trước và vì sao?

**Gợi ý:** **70** có thể là ngưỡng đạt và **15_000** là thời gian tính bằng ms; cần xác định ý nghĩa và nguồn quy định. **0** trong kiểm tra rỗng và **1** trong tăng số lượng thường đã rõ, trừ khi có quy tắc đặc biệt quanh chúng.

### Bài 2 — Hai chính sách cùng tỷ lệ

Thuế tiêu thụ và giảm giá VIP hiện cùng tỷ lệ **10%**. Một developer tạo **RATE_10_PERCENT** dùng cho cả hai.

**Hỏi:** Điều gì sẽ xảy ra khi chỉ thay tỷ lệ VIP?

**Gợi ý:** Nếu đổi hằng chung sẽ làm thuế thay theo, sai trách nhiệm. Cần đặt tên và sở hữu theo chính sách **VAT_RATE** và **VIP_DISCOUNT_RATE** hoặc tên tương ứng được nghiệp vụ xác nhận, dù hiện có thể cùng giá trị.

### Bài 3 — TypeScript union có đủ không?

API nhận **status: string** từ JSON. Nhóm đổi thành **status: "PAID" | "DRAFT"** trong interface rồi ép **payload.status as Status**.

**Hỏi:** Điều gì chưa được bảo vệ?

**Gợi ý:** Runtime vẫn có thể nhận chuỗi tùy ý. Cần parser/validator hoặc ánh xạ dữ liệu ngoài tại ranh giới, quy định xử lý giá trị không hợp lệ hoặc chưa hỗ trợ và test tương ứng.

### Bài 4 — Thay ngưỡng nhưng badge sai

Ngưỡng miễn phí giao hàng đổi từ **500.000** lên **600.000 VND**. Hàm tính phí đã dùng **FREE_SHIPPING_THRESHOLD_VND**; badge vẫn có điều kiện riêng tính miễn phí cho giao nhanh.

**Hỏi:** Chỉ dùng chung hằng đã giải quyết đủ chưa?

**Gợi ý:** Chưa. Badge còn tự **quyết định** miễn phí theo logic riêng. Cần một nguồn policy hoặc kết quả báo giá được chốt rồi truyền cho badge. Kiểm thử cùng các trường hợp nội địa/quốc tế, STANDARD/EXPRESS và ngưỡng biên.

### Bài 5 — Cấu hình hay hằng trong code?

Giới hạn retry bằng **3** cho một tác vụ nền đã ổn định. Một người muốn đưa giới hạn vào database cùng UI chỉnh runtime mặc dù chưa có yêu cầu.

**Hỏi:** Hướng nào cân bằng KISS/YAGNI?

**Gợi ý:** Hằng có tên trong module và test với các tình huống retry có thể đủ. Nếu vận hành cần chỉnh theo môi trường hoặc đối tác, khi đó dùng cấu hình có validation, audit và cách xử lý thay đổi rõ. Không xây cả hệ thống quản trị từ giả định chưa có.

### Bài 6 — Giá trị hợp lệ theo thời điểm

Một hóa đơn năm trước đã chốt phí vận chuyển **25.000 VND**. Hôm nay chính sách trong code đổi sang **30.000 VND**, hệ thống xuất lại hóa đơn bằng cách tính lại từ constant hiện tại.

**Hỏi:** Vấn đề nằm ở đâu và cần mô hình hóa gì?

**Gợi ý:** Giá trị đã chốt thuộc **dữ liệu giao dịch lịch sử**, không phải chỉ một constant toàn cục. Cần lưu số tiền đã duyệt (và phiên bản/thời điểm chính sách nếu nghiệp vụ yêu cầu), tách logic tính giá mới khỏi việc hiển thị giao dịch cũ.

### Bài 7 — Một giá trị bị đổi đơn vị

API yêu cầu thời gian hết hạn **tính bằng giây**, trong khi thư viện timeout dùng **mili giây**. Hàm hiện truyền nguyên số **30** từ API vào **setTimeout**.

**Hỏi:** Tên hằng có đủ ngăn lỗi không?

**Gợi ý:** Cần biểu diễn và chuyển đổi đơn vị rõ ràng, ví dụ **timeoutSeconds × MILLISECONDS_PER_SECOND**, thêm test cho giá trị biên và thời gian mong muốn. Nếu nhiều module cùng làm việc với Duration, có thể cân nhắc kiểu riêng.

## 15. Mẫu ghi chú cho code review

Trước khi đề xuất refactor một literal, ghi rõ:

| Trường | Nội dung cần xác minh |
| --- | --- |
| **Literal và vị trí** | Số/chuỗi nào, xuất hiện ở đâu, trong điều kiện hoặc phép tính nào? |
| **Ý nghĩa nghiệp vụ/kỹ thuật** | Nó đại diện cho ngưỡng, mã trạng thái, đơn vị, khóa cấu hình hay giá trị cấu trúc? |
| **Đơn vị và miền hợp lệ** | VND hay USD, giây hay ms, tỷ lệ 0–1 hay phần trăm 0–100, danh sách mã hợp lệ nào? |
| **Chủ sở hữu và thời điểm hiệu lực** | Ai quyết định thay đổi, có thay theo thị trường hoặc phiên bản hay không? |
| **Tác động hiện tại** | Đã có bug, trùng chính sách, sai đơn vị, sửa nhiều chỗ hoặc nhầm giá trị chưa? |
| **Giả thuyết thay thế** | Literal có thể hiển nhiên, chuẩn giao thức hoặc thuộc hai chính sách độc lập không? |
| **Bằng chứng** | Test, requirement, lịch sử PR, contract API, log/incident và ý kiến người hiểu miền. |
| **Lựa chọn tối thiểu** | Giữ literal, đặt tên hằng, tách policy, thêm union/enum, value object hay cấu hình? |
| **Hành vi cần giữ** | Dấu so sánh, điều kiện biên, đơn vị, rounding, trường hợp input sai và dữ liệu lịch sử. |
| **Tiêu chí thành công** | Một quyết định có một nguồn rõ, caller dễ hiểu, đổi chính sách ít rủi ro và test vẫn đúng. |

## Ghi nhớ

- **Magic number/magic string là dấu hiệu thiếu ngữ nghĩa**, không đơn thuần là mọi số hoặc chuỗi viết trực tiếp. Cần phân biệt literal hiển nhiên với ngưỡng, mã và hợp đồng quan trọng.
- **Tên hằng phải diễn đạt vai trò và đơn vị**. Hai giá trị giống nhau không nên tự động dùng chung nếu thuộc hai chính sách có lý do thay đổi khác nhau.
- **Hằng có tên không thay thế một nguồn quyết định thống nhất**. Nếu nhiều nơi đang tự áp cùng chính sách, cân nhắc tập trung logic và truyền kết quả.
- **Union type/enum giúp hạn chế lỗi trong mã được kiểm tra kiểu**, nhưng dữ liệu ngoài hệ thống vẫn cần validation runtime.
- **Value object, policy hoặc cấu hình chỉ nên thêm khi có bất biến, biến thể hoặc nhu cầu thực tế**. Một hằng rõ nghĩa có thể là giải pháp tốt nhất cho tình huống đơn giản.
- **Refactoring phải giữ hành vi**: kiểm tra điều kiện biên, đơn vị, làm tròn, trạng thái không hợp lệ và kết quả đã chốt theo thời điểm.

Khi gặp một con số hoặc chuỗi khó hiểu, hãy bắt đầu bằng ba câu hỏi: **“Giá trị này có ý nghĩa gì?”, “Ai được quyền thay đổi nó và theo phạm vi nào?”, “Nếu nó đổi, còn nơi nào phải đổi vì cùng một quyết định?”**. Những câu trả lời đó quan trọng hơn việc thay mọi literal thành một tên constant chỉ để làm hài lòng công cụ phân tích tĩnh.
