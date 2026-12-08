# Dùng tên rõ ràng và tách hàm để thay phần giải thích không cần thiết

Một đoạn code có thể có rất nhiều comment nhưng vẫn khó hiểu. Ví dụ: `// Tính tổng tiền` đứng trên một biến tên `x`, hoặc `// Kiểm tra xem khách có đủ điều kiện hay không` đứng trên chuỗi điều kiện dài với các con số không có tên. Comment chỉ đang **dịch từng dòng code sang tiếng Việt**, trong khi cấu trúc mã chưa tự bộc lộ ý định. Khi code thay đổi nhưng comment không đổi, lời giải thích cũ thậm chí có thể đánh lừa người đọc.

Đó là dấu hiệu của **Comments Masking Problems**: comment được dùng để **che lấp tên gọi mơ hồ, hàm làm quá nhiều việc, quy tắc không có ranh giới hoặc hợp đồng chưa rõ**. Cách xử lý không phải xóa hết comment. Hãy đặt tên theo ý định, tách hàm ở những ranh giới có nghĩa và **giữ những comment cung cấp thông tin mà bản thân code không thể hiện đủ**, đặc biệt là lý do, ràng buộc bên ngoài và các quyết định khó đoán.

Bài thuộc chương **Bình luận che vấn đề** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module hướng tới nhận diện code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, kiểm chứng bằng **ngữ cảnh, test và chỉ số**, rồi chọn refactoring phù hợp. Bài này tập trung vào một kỹ năng bổ trợ: dùng **tên rõ ràng và Extract Function/Method** để làm mã dễ đọc mà không biến việc “dọn comment” thành chỉnh sửa máy móc.

Sau bài này, bạn có thể:

1. Nhận diện comment đang bù cho **Mysterious Name**, **Long Method** hoặc ranh giới trách nhiệm chưa rõ.
2. Phân biệt comment diễn giải “**làm gì**” với comment hữu ích về “**vì sao**”, hợp đồng và trường hợp ngoại lệ.
3. Thay đoạn giải thích dư thừa bằng tên biến, hàm, hằng số và cấu trúc điều kiện thể hiện ý định.
4. Tách những nhóm lệnh có trách nhiệm rõ thành hàm con, đồng thời bảo toàn hành vi và thứ tự side effect.
5. Biết khi nào **không nên xóa comment** và cách kiểm chứng refactoring bằng test, review và ngữ cảnh nghiệp vụ.

## 1. Khi nào comment đang che vấn đề?

Comment là phương tiện giao tiếp cần thiết trong nhiều trường hợp. Nó trở thành dấu hiệu đáng điều tra khi **người đọc phải dựa vào comment để hiểu một thao tác mà tên và cấu trúc code có thể tự diễn đạt**.

~~~typescript
// Lấy tiền hàng.
let x = 0;
for (const i of cart.lines) {
  x += i.p * i.q;
}

// Kiểm tra khách đủ điều kiện nhận ưu đãi.
if (cart.customer.t === "G" && cart.customer.a && cart.customer.s >= 500) {
  // Giảm giá.
  x = Math.round(x * 0.9);
}

// Cộng phí vùng xa.
if (cart.z === "R") x += 50_000;
~~~

Người đọc phải giải mã `p`, `q`, `t`, `a`, `s`, `z`, `x` và `"G"`, `"R"`. Comment nói **diễn biến tổng quát**, nhưng chưa làm rõ khái niệm thuộc tính, đơn vị tiền, lý do ngưỡng 500 hay vị trí chính sách. Đây có thể là sự kết hợp của **tên khó hiểu (Mysterious Name)**, **magic values** và một cụm logic có thể trích thành hàm.

Hãy thử một phép kiểm đơn giản: **tạm che comment đi và đọc lại code**. Nếu gần như mọi hành vi đều trở nên không thể hiểu chỉ vì tên biến/hàm quá mơ hồ, đó là dấu hiệu nên cải thiện cách biểu đạt của code. Tuy nhiên, phép kiểm này **không có nghĩa mọi comment cần thay thế bằng code**; ràng buộc do luật, lý do tương thích và bối cảnh thiết kế thường không thể suy ra từ cú pháp.

### 1.1. Các loại comment và phản ứng phù hợp

| Loại comment | Ví dụ | Cách xử lý khi review |
| --- | --- | --- |
| **Kể lại lệnh** | `// Tăng i lên 1` trên `i++` | Thường bỏ nếu không có thông tin bổ sung |
| **Giải thích tên khó hiểu** | `// x là tổng tiền hàng` | Đổi `x` thành `subtotalVnd` nếu đúng ngữ nghĩa |
| **Giải thích một khối có ý định riêng** | `// Kiểm tra điều kiện ưu đãi` trước sáu điều kiện | Cân nhắc hàm `isEligibleForGoldDiscount()` |
| **Giải thích nhiều bước lẫn lộn** | `// Bước 1... Bước 2...` xuyên suốt hàm dài | Xem **Extract Function/Method** và độ gắn kết từng bước |
| **Giải thích lý do không hiển nhiên** | `// Giữ phiên bản giá gốc để tái hiện hóa đơn cũ` | Có thể cần **giữ**, bổ sung đặc tả/test nếu phù hợp |
| **Cảnh báo ràng buộc kỹ thuật** | `// Không retry vì bên nhận chưa hỗ trợ idempotency` | Giữ khi đúng; thêm liên kết quyết định/issue hoặc test |
| **Mô tả public API** | Hợp đồng tham số, lỗi, tương thích với consumer | Giữ và cập nhật theo API; không thay bằng tên hàm đơn thuần |
| **TODO/FIXME** | `// TODO: xử lý thất bại khi gửi mail` | Điều tra rủi ro, gắn issue nếu cần; không xóa chỉ để làm sạch |
| **Comment sai hoặc lỗi thời** | `// Không có IO` trên hàm đang ghi database | Xác minh code/đặc tả; sửa hoặc xóa comment sai, xử lý hành vi riêng |

**Một comment không phải smell chỉ vì nó dài hoặc có từ TODO.** Vấn đề là comment có đang che một rủi ro thật, làm người đọc phải đoán, hoặc đưa ra thông tin sai lệch hay không.

## 2. Thay lời giải thích bằng tên mang ý định

Tên tốt không chỉ dài hơn. Nó nói đúng **khái niệm nghiệp vụ, đơn vị, trạng thái và tác động** ở phạm vi mà người dùng mã cần biết.

### 2.1. Biến: đặt tên theo ý nghĩa, không theo vị trí

~~~typescript
// Trước: comment giải thích ý nghĩa của biến.
let n = 0; // n là số lần thanh toán thất bại.

// Sau: ý nghĩa nằm trong tên.
let failedPaymentAttemptCount = 0;
~~~

Không nên đổi mọi biến cục bộ `i` thành tên dài. Trong vòng lặp vài dòng, `i` có thể là chỉ số rất rõ. Nhưng một biến tiền truyền qua nhiều phép tính cần phân biệt **`subtotalVnd`**, **`discountedSubtotalVnd`** và **`totalVnd`** nếu những khái niệm này khác nhau.

Tên cũng phải **trung thực**: đổi `x` thành `finalAmountVnd` sẽ sai nếu hàm còn chưa cộng thuế hay phí giao. Cần tìm hiểu hợp đồng trước khi chọn tên.

### 2.2. Hằng số: thay “con số bí ẩn” bằng chính sách được gọi tên

~~~typescript
// Trước:
if (customer.points >= 500) { /* ... */ } // Mốc điểm cho GOLD.

// Sau:
const MIN_GOLD_DISCOUNT_POINTS = 500;
if (customer.points >= MIN_GOLD_DISCOUNT_POINTS) {
  /* ... */
}
~~~

Tên hằng số giúp người sửa biết số `500` **đại diện cho ngưỡng điểm gì**. Nhưng nó không giải thích **vì sao ngưỡng là 500**. Nếu con số được quy định trong một chính sách bên ngoài hoặc đổi theo kỳ, comment mô tả **nguồn và cách quản lý hiệu lực** vẫn có thể cần thiết.

Đừng trích mọi số thành hằng. Những giá trị có ý nghĩa hiển nhiên trong biểu thức đơn giản (`0` là tổng ban đầu, `1` khi tăng bộ đếm) thường không cần tên riêng. Ngưỡng nghiệp vụ và đơn vị đo có nhiều rủi ro nhầm lẫn hơn.

### 2.3. Boolean: gọi tên điều kiện thay vì giải thích biểu thức

~~~typescript
// Trước: phải đọc điều kiện dài hoặc comment.
if (
  customer.tier === "GOLD" &&
  customer.active &&
  customer.points >= 500
) {
  // Áp dụng ưu đãi cho khách GOLD đủ điều kiện.
}

// Sau: điều kiện có tên theo hợp đồng nghiệp vụ.
if (isEligibleForGoldDiscount(customer)) {
  // Thân nhánh thực hiện hành vi cần thiết.
}
~~~

Một hàm `isEligibleForGoldDiscount` chỉ tốt khi nó thực sự kiểm tra **toàn bộ điều kiện** theo chính sách. Nếu còn có điều kiện kênh bán, ngày hiệu lực hoặc loại sản phẩm, tên trên có thể trở nên quá rộng. Khi đó nên làm rõ tham số `policy`, tên chuyên biệt hoặc vị trí sở hữu hành vi.

Đặc biệt, không dùng tên `isValid()` chung cho cả kiểm tra quyền, kiểm tra input và quy tắc khuyến mãi. Các điều kiện khác nhau thường có cách báo lỗi và người sở hữu khác nhau.

### 2.4. Hàm: tên phải chỉ ra side effect

~~~typescript
// Tên và comment không khớp trách nhiệm.
async function getInvoice(id: string): Promise<Invoice> {
  const invoice = await repository.findById(id);
  await repository.markAsViewed(id); // Cập nhật thời điểm đã xem.
  return invoice;
}
~~~

`getInvoice()` thường gợi một phép đọc, trong khi ví dụ có **ghi trạng thái**. Nếu nghiệp vụ quy định phải đánh dấu đã xem khi đọc, một tên như `loadInvoiceAndMarkViewed()` có thể thể hiện rõ hợp đồng hơn. Nếu thao tác ghi là một trách nhiệm riêng, cân nhắc tách đọc và cập nhật khi được phép.

Không được xóa lời cảnh báo về side effect rồi để `getInvoice()` giữ nguyên hành vi gây bất ngờ. **Tên phải đúng với hành vi**, không chỉ thay comment bằng một cụm từ cho đẹp.

## 3. Ví dụ xuyên suốt: tính báo giá với quá nhiều comment

Giả sử use case báo giá có quy tắc minh họa:

1. Tiền hàng là tổng `unitPriceVnd × quantity` của các dòng.
2. Khách hạng **GOLD**, đang hoạt động và có từ **500 điểm** được giảm **10% tiền hàng**.
3. Chiết khấu được làm tròn thành số nguyên VND **trước khi** cộng phí giao.
4. Giao vùng **REMOTE** cộng **50.000 VND**; vùng LOCAL không cộng phí.
5. `quoteTotalVnd()` chỉ tính giá, **không** lưu đơn hoặc gửi thông báo.

Để tập trung vào refactoring, giả định đơn giá và số lượng đã được xác thực tại một ranh giới đáng tin cậy; sản phẩm thực cần xử lý quyền xem giá, nguồn dữ liệu và giá trị bất thường riêng. Những con số ở đây là quy tắc **giả định của bài**, không phải chính sách của dự án thực.

### 3.1. Phiên bản ban đầu: comment gánh trách nhiệm của tên

~~~typescript
type OldCart = {
  c: { t: "STD" | "G"; active: boolean; p: number };
  z: "L" | "R";
  lines: Array<{ p: number; q: number }>;
};

function calc(cart: OldCart): number {
  // Bước 1: tính tiền hàng.
  let x = 0;
  for (const i of cart.lines) {
    x += i.p * i.q;
  }

  // Bước 2: tính ưu đãi nếu khách GOLD còn hoạt động, có >= 500 điểm.
  if (cart.c.t === "G" && cart.c.active && cart.c.p >= 500) {
    x = Math.round(x * 0.9); // Giảm 10%.
  }

  // Bước 3: cộng phí giao nếu vùng xa.
  if (cart.z === "R") {
    x += 50_000;
  }

  // Bước 4: trả tổng tiền báo giá.
  return x;
}
~~~

Comment không nhất thiết sai; chúng giúp đoán ý định khi nhìn lần đầu. Nhưng người bảo trì phải liên tục **chuyển đổi giữa comment và ký hiệu mơ hồ**. Nếu thêm điều kiện phí giao theo mùa, rất dễ cập nhật câu lệnh mà quên sửa `// Bước 3`. Nếu một thay đổi làm phí giao được áp dụng trước ưu đãi, một comment lỗi thời có thể che lỗi làm tròn.

Trong ví dụ này, có ba hướng xử lý hợp lý:

- Đặt lại tên các field, biến và hàm để làm rõ **vai trò**.
- Tách các **khái niệm** có tên riêng: tổng tiền hàng, đủ điều kiện GOLD, phí giao, tổng báo giá.
- Giữ những giải thích không tự hiện ra từ biểu thức, ví dụ **vì sao phí giao không nằm trong cơ sở giảm giá** nếu đó là quy tắc quan trọng cần đối chiếu với đặc tả.

### 3.2. Xác định ý định và ranh giới trước khi tách

| Khối ban đầu | Ý định rõ hơn | Dữ liệu cần | Kết quả | Side effect |
| --- | --- | --- | --- | --- |
| Vòng lặp tính `x` | `calculateSubtotalVnd` | Các dòng hàng | Tổng tiền hàng | Không |
| Điều kiện GOLD | `isEligibleForGoldDiscount` | Khách hàng | Boolean đủ điều kiện | Không |
| Nhân `0.9` và làm tròn | `applyGoldDiscountVnd` | Tổng tiền, tư cách đủ điều kiện | Tiền hàng sau giảm | Không |
| Phí vùng xa | `calculateDeliveryFeeVnd` | Vùng giao hàng | Phí giao | Không |
| Kết hợp các giá trị | `calculateQuotedTotalVnd` | Giỏ hàng | Tổng báo giá | Không |

Việc tạo những hàm con này là **một lựa chọn minh họa**, không phải quy tắc “mỗi phép tính một hàm”. Trong codebase nhỏ, có thể giữ vài dòng tính phí ngay trong hàm báo giá nếu chúng đã rõ và không che khuất ý định.

### 3.3. Sau khi đặt tên và tách hàm

~~~typescript
type Customer = {
  tier: "STANDARD" | "GOLD";
  active: boolean;
  points: number;
};

type OrderLine = {
  unitPriceVnd: number;
  quantity: number;
};

type Cart = {
  customer: Customer;
  deliveryZone: "LOCAL" | "REMOTE";
  lines: OrderLine[];
};

const MIN_GOLD_DISCOUNT_POINTS = 500;
const GOLD_DISCOUNT_RATE = 0.1;
const REMOTE_DELIVERY_FEE_VND = 50_000;

function calculateSubtotalVnd(lines: OrderLine[]): number {
  return lines.reduce(
    (subtotalVnd, line) =>
      subtotalVnd + line.unitPriceVnd * line.quantity,
    0
  );
}

function isEligibleForGoldDiscount(customer: Customer): boolean {
  return (
    customer.tier === "GOLD" &&
    customer.active &&
    customer.points >= MIN_GOLD_DISCOUNT_POINTS
  );
}

function applyGoldDiscountVnd(
  subtotalVnd: number,
  customer: Customer
): number {
  if (!isEligibleForGoldDiscount(customer)) {
    return subtotalVnd;
  }
  return Math.round(subtotalVnd * (1 - GOLD_DISCOUNT_RATE));
}

function calculateDeliveryFeeVnd(
  deliveryZone: Cart["deliveryZone"]
): number {
  return deliveryZone === "REMOTE" ? REMOTE_DELIVERY_FEE_VND : 0;
}

function calculateQuotedTotalVnd(cart: Cart): number {
  const subtotalVnd = calculateSubtotalVnd(cart.lines);
  const discountedSubtotalVnd = applyGoldDiscountVnd(
    subtotalVnd,
    cart.customer
  );
  const deliveryFeeVnd = calculateDeliveryFeeVnd(
    cart.deliveryZone
  );

  return discountedSubtotalVnd + deliveryFeeVnd;
}
~~~

Phiên bản mới chủ yếu dùng tên để cho biết **đang tính gì** và mỗi bước nằm ở đâu. Người đọc `calculateQuotedTotalVnd()` không cần mở hàm con chỉ để nhận ra rằng có ba bước: cộng tiền hàng, áp dụng ưu đãi, cộng phí giao.

**Quan trọng:** Đây là ví dụ bảo toàn hành vi **theo phép tính và các điều kiện giả định đã nêu**. Việc đổi biểu thức `subtotal * 0.9` thành `subtotal * (1 - 0.1)` tương đương về ý nghĩa nghiệp vụ, nhưng với số thực IEEE 754, các cách biểu diễn/tính toán có thể dẫn đến khác biệt rất nhỏ khi làm tròn ở trường hợp biên. Trong một refactoring thực tế có yêu cầu bảo toàn đầu ra nghiêm ngặt, nên **giữ nguyên biểu thức số học ban đầu**, hoặc kiểm thử kỹ các giá trị sát mốc làm tròn trước khi đổi công thức. Việc thay thuật toán tính tiền cần được xem là quyết định riêng.

### 3.4. Giữ comment “vì sao” ở đúng vị trí nếu có căn cứ

Nếu đặc tả thực sự yêu cầu không giảm phí giao hàng, một comment mô tả **ràng buộc**, không chỉ nhắc lại phép cộng, có thể hữu ích:

~~~typescript
function calculateQuotedTotalVnd(cart: Cart): number {
  const subtotalVnd = calculateSubtotalVnd(cart.lines);
  const discountedSubtotalVnd = applyGoldDiscountVnd(
    subtotalVnd, cart.customer
  );
  const deliveryFeeVnd = calculateDeliveryFeeVnd(cart.deliveryZone);

  // Theo chính sách báo giá: ưu đãi GOLD chỉ giảm tiền hàng,
  // không giảm phí giao. Cần giữ thứ tự này khi đổi biểu phí.
  return discountedSubtotalVnd + deliveryFeeVnd;
}
~~~

Comment này có thể được thay bằng một test nghiệp vụ kèm tài liệu chính sách nếu tổ chức đã có nguồn đặc tả rõ. Nếu giữ, comment phải **đúng, dễ kiểm chứng, ở gần code liên quan và được cập nhật cùng quy tắc**. Không tự ghi “theo chính sách” khi chưa thực sự có chính sách được xác nhận.

## 4. Extract Function/Method: đổi một khối giải thích thành một lời gọi có nghĩa

Một comment mở đầu bằng câu như “kiểm tra tư cách đăng ký”, “chốt phí theo biểu giá”, “đảm bảo điều kiện đổi trả” có thể chỉ ra **ranh giới khái niệm** đáng tách. Nhưng một cụm `if` không tự động là hàm con cần tạo.

Ví dụ:

~~~typescript
// Trước: người đọc phải đọc điều kiện để hiểu "được phép phát hành".
function issueInvoice(invoice: Invoice): void {
  // Chỉ phát hành nếu hóa đơn đang ở bản nháp và có ít nhất một dòng.
  if (invoice.status !== "DRAFT" || invoice.lines.length === 0) {
    throw new Error("Invoice cannot be issued");
  }
  invoice.status = "ISSUED";
}
~~~

Trong ví dụ này, giả định `Invoice` là một domain object mutable có `status` và `lines`, và chính sách phát hành đúng như comment. Có thể tách:

~~~typescript
function canIssueInvoice(invoice: Invoice): boolean {
  return invoice.status === "DRAFT" && invoice.lines.length > 0;
}

function issueInvoice(invoice: Invoice): void {
  if (!canIssueInvoice(invoice)) {
    throw new Error("Invoice cannot be issued");
  }
  invoice.status = "ISSUED";
}
~~~

Tên `canIssueInvoice` nói lên **điều kiện miền**; `issueInvoice` giữ trách nhiệm cập nhật trạng thái. Có thể đặt điều kiện này vào chính entity `Invoice` nếu nó sở hữu bất biến phát hành. Việc chọn **Move Method** phải dựa vào thiết kế domain, không chỉ vì muốn xóa comment.

### 4.1. Kiểm tra hàm con có ý định thật hay không

Trước khi tách, tự hỏi:

1. Tôi có thể đặt tên theo **ngôn ngữ nghiệp vụ**, không dùng `part1`, `doThings` hay `helper`, không?
2. Hàm mới có hợp đồng đầu vào/đầu ra ngắn gọn và rõ ràng không?
3. Người đọc luồng chính có hiểu tốt hơn khi **không mở** hàm mới không?
4. Hàm mới có che một quy tắc quan trọng, làm thay đổi thứ tự hay đưa vào trạng thái ẩn không?
5. Có khiến logic cần sửa nằm gần **nơi sở hữu trách nhiệm** hơn không?

Một hàm `isEmptyCart(cart)` chỉ trả `cart.lines.length === 0` có thể quá vụn nếu gọi duy nhất một lần trong ngữ cảnh rõ ràng. Nhưng nếu định nghĩa “giỏ rỗng” bỏ qua sản phẩm đã hủy và có nhiều tình huống sử dụng, cùng tên ấy lại có giá trị vì **đóng gói một quy tắc**.

### 4.2. Đừng lấy tên hàm làm màn che mới

~~~typescript
// Tên nghe có vẻ tốt, nhưng phần triển khai vẫn chứa nhiều trách nhiệm.
async function completeCheckout(request: CheckoutRequest) {
  // 200 dòng tính giá, ghi database, gửi mail và cập nhật báo cáo.
}
~~~

Đổi tên `process` thành `completeCheckout` có thể cải thiện khả năng tìm kiếm, nhưng **không giải quyết Long Method hoặc Large Class** nếu trách nhiệm vẫn bị trộn lẫn. Nếu code có nhiều pha độc lập, hãy xem liệu có thể dùng các hàm với hợp đồng rõ và giữ một orchestration method cho use case không.

Không trích logic vào `CheckoutUtil.doEverything()` chỉ để phương thức gốc ngắn hơn. Việc chuyển độ phức tạp sang một lớp dùng chung không có quyền sở hữu rõ có thể tạo ra smell mới.

## 5. Phân biệt comment “what/how” với comment “why/constraint”

Không có quy tắc tuyệt đối theo từ khóa. Một comment bắt đầu bằng “vì” vẫn có thể vô nghĩa, còn comment mô tả “cách” đôi khi rất quan trọng với thuật toán khó. Hãy đánh giá **thông tin nó bổ sung so với code**.

| Câu hỏi khi đọc comment | Phần lớn có thể thay bằng code rõ hơn | Thường có lý do để giữ |
| --- | --- | --- |
| Chỉ giải thích tên `tmp`, `x`, `d`? | Đổi tên biến theo khái niệm | Khi có ràng buộc định danh bên ngoài không thể đổi |
| Chỉ nhắc lại `if (x > 0)`? | Đặt tên điều kiện hoặc giữ biểu thức nếu đủ rõ | Nếu **ngưỡng 0** có nguồn chính sách không hiển nhiên |
| Chỉ nói “gọi database rồi gửi email”? | Tách hàm và đặt tên đúng side effect | Khi thứ tự bắt buộc vì giao dịch hoặc hệ thống ngoài |
| Giải thích vì sao không dùng giải pháp đơn giản hơn? | Code không thể hiện hết đánh đổi thiết kế | Giữ decision rationale ngắn, có dẫn chứng |
| Mô tả ràng buộc phiên bản API/DB? | Không chỉ là code style | Giữ, kèm test tương thích và liên kết nguồn |
| Ghi chú cách hoạt động của thuật toán chuyên biệt? | Có thể cải thiện tên, tạo sơ đồ hoặc ví dụ | Giữ invariant, lý giải toán học hoặc độ phức tạp khó suy ra |

### 5.1. Ví dụ comment “why” nên giữ

~~~typescript
async function sendReceipt(orderId: string): Promise<void> {
  // Bên nhận chưa hỗ trợ khóa idempotency; không retry tự động
  // sau lỗi không rõ đã nhận hay chưa, để tránh gửi trùng.
  await receiptGateway.send(orderId);
}
~~~

Comment giải thích **một ràng buộc tích hợp** mà tên `sendReceipt` không thể truyền hết. Nếu hệ thống thật có retry an toàn hoặc outbox, lời giải thích phải được cập nhật; tốt hơn nữa, gắn với hợp đồng dịch vụ và test. Không nên giữ comment này như một nguyên lý vĩnh viễn, vì nó phụ thuộc khả năng của bên nhận.

Ví dụ khác:

~~~typescript
function calculateHistoricalTax(
  invoice: Invoice,
  policySnapshot: TaxPolicySnapshot
): number {
  // Dùng biểu thuế đã gắn với giao dịch, không dùng biểu thuế hiện tại:
  // hóa đơn đã phát hành phải tái hiện được sau khi chính sách đổi.
  return applyTaxPolicy(invoice, policySnapshot);
}
~~~

Đây là lý do **bảo toàn dữ liệu lịch sử**, rất khác với `// Gọi applyTaxPolicy`. Trong sản phẩm thật, quy tắc này cần được xác nhận với nghiệp vụ/pháp lý và có test chứng minh bản ghi cũ không đổi kết quả khi cập nhật biểu thuế.

### 5.2. Public documentation và comment gần mã có mục đích khác nhau

Tài liệu API như JSDoc có thể cần mô tả **đơn vị, điều kiện lỗi, side effect, versioning, backward compatibility**, ngay cả khi tên hàm rõ:

~~~typescript
/**
 * Trả tổng tiền báo giá bằng VND nguyên.
 * Không lưu đơn hàng hoặc giữ tồn kho.
 * Giá trị chỉ có hiệu lực theo chính sách và dữ liệu đầu vào của lời gọi.
 */
function calculateQuotedTotalVnd(cart: Cart): number {
  // Triển khai đã đặt tên rõ như ở ví dụ trước.
  return 0; // Giá trị giả chỉ để minh họa chữ ký API.
}
~~~

Đoạn trên chỉ là **ví dụ cú pháp tài liệu**; thân hàm giả lập `return 0` không phải triển khai nghiệp vụ và không được dùng thay hàm đã định nghĩa ở mục 3. Lưu ý comment tài liệu cũng phải **khớp hành vi thực tế**. Khi public contract được quản lý trong OpenAPI, schema hoặc tài liệu riêng, cần đồng bộ nơi đó thay vì để mỗi comment tự tạo một phiên bản hợp đồng khác.

## 6. Những dấu hiệu cho thấy comment đã lỗi thời hoặc làm sai lệch hiểu biết

### 6.1. Comment và code mâu thuẫn

~~~typescript
// Không có side effect; chỉ trả thông tin hóa đơn.
async function loadInvoice(id: string) {
  const invoice = await repository.findById(id);
  await auditRepository.recordInvoiceView(id);
  return invoice;
}
~~~

Comment đã sai: code ghi audit. Không đủ căn cứ để **xóa ghi audit** chỉ nhằm khớp lời bình luận. Trước tiên phải xác minh hợp đồng và side effect: audit có cần thiết không, có được phép thất bại không, người gọi có biết không? Sau đó sửa tên, comment hoặc kiến trúc cho phù hợp.

### 6.2. Comment bị bỏ quên sau thay đổi quy tắc

~~~typescript
const MIN_POINTS = 600;
// Khách đủ 500 điểm được giảm giá.
const eligible = customer.points >= MIN_POINTS;
~~~

Đây có thể là comment cũ, nhưng cũng có thể là code sai. **Không tự chọn một bên** khi chưa đối chiếu đặc tả và test. Kết luận “chỉ cần sửa comment thành 600” sẽ nguy hiểm nếu nghiệp vụ vẫn yêu cầu ngưỡng 500.

### 6.3. TODO che rủi ro chưa xử lý

~~~typescript
// TODO: nếu gửi biên nhận thất bại, đảm bảo không phát sinh gửi trùng.
await receiptGateway.send(orderId);
~~~

Xóa TODO không cải thiện thiết kế. Cần xác định nguy cơ thật, mức độ ảnh hưởng, chiến lược idempotency/retry hoặc cơ chế outbox phù hợp; ghi nhận issue và test nếu cần. **Phạm vi refactoring nhằm đổi tên/tách hàm không tự giải quyết giao dịch phân tán**.

### 6.4. Comment vô hiệu hóa code

~~~typescript
// await repository.save(order);
await queue.publish(order);
~~~

Đoạn code bị comment có thể là di tích sau migration hoặc một bước bảo trì dở dang. Không mặc định khôi phục cũng không mặc định xóa; xem lịch sử, hợp đồng hệ thống và cách xử lý lỗi hiện tại. Nếu quyết định xóa di tích, cần xác minh test và không còn đường cần rollback dùng nó. Đây là hoạt động dọn mã có kiểm chứng, không phải chỉ “giảm số dòng comment”.

## 7. Quy trình refactoring: từ comment sang cấu trúc tự giải thích

Một quy trình có kiểm soát nên tách **quan sát**, **xác minh**, **thay đổi**, **kiểm thử**. Đừng gom đổi tên, tách lớp, sửa bug và xóa tất cả comment trong một diff lớn nếu có thể tránh.

1. **Đọc toàn bộ hành vi:** đầu vào, đầu ra, trạng thái, side effect, lỗi và thứ tự các bước. Đọc thêm nơi gọi và đặc tả nếu cần.
2. **Phân loại comment:** cái nào chỉ diễn giải code; cái nào giải thích ràng buộc; cái nào có dấu hiệu sai hoặc chứa TODO quan trọng?
3. **Chẩn đoán nguyên nhân:** tên khó hiểu, điều kiện dài, hằng số bí ẩn, hàm quá nhiều trách nhiệm, hay quy tắc thuộc sai nơi?
4. **Ghi nhận hợp đồng cần giữ:** trường hợp biên, làm tròn, thứ tự IO, hành vi lỗi và điều kiện nghiệp vụ quan trọng.
5. **Bảo vệ bằng test trước thay đổi:** dùng test theo đặc tả khi có; characterization test nếu chỉ biết hành vi hiện hữu và còn cần xác minh sự đúng đắn.
6. **Đổi tên trước khi tách khi phù hợp:** dùng rename symbol có hiểu ngữ nghĩa để tránh sửa nhầm string, tên trùng và import.
7. **Extract Function/Method cho khối có ý định:** cho phép người đọc hiểu luồng chính mà không phải mở ngay hàm con; truyền dữ liệu cần thiết tường minh.
8. **Giữ/làm mới comment cần thiết:** nguồn quy tắc, quyết định về performance, tương thích, transaction và bất biến không hiện rõ; kiểm chứng nội dung comment.
9. **Đọc lại mã không có comment diễn giải:** tên có chính xác không, mỗi bước có đúng cấp trừu tượng không, có quá nhiều helper vụn không?
10. **Chạy test/typecheck/review diff:** so sánh hành vi, lỗi, thứ tự side effect và phạm vi API; xem liệu cấu trúc mới thực sự dễ sửa hơn.

### 7.1. Mẫu review có thể kiểm chứng

~~~text
Vị trí: quoteTotal(cart)
Quan sát:
- Các comment "Bước 1", "Bước 2", "Bước 3" giải thích biến x và field p/q.
- Hàm kết hợp tính subtotal, xét điều kiện GOLD, tính phí giao.

Giả thuyết:
- Tên mơ hồ là nguyên nhân phải dùng comment để dịch từng bước.
- Những phần tính toán có thể mang tên nghiệp vụ rõ hơn.

Cần xác minh:
- Điều kiện GOLD và thời điểm làm tròn đúng theo đặc tả?
- Phí giao có nằm trong cơ sở giảm giá không?

Refactoring ứng viên:
- Đổi tên dữ liệu và hằng số.
- Extract Function cho subtotal, điều kiện GOLD, phí giao.
- Giữ comment giải thích quy tắc không giảm phí giao nếu có căn cứ.

Kiểm chứng:
- Test STANDARD/GOLD, 499/500 điểm, LOCAL/REMOTE.
- Test các giá trị biên làm tròn; bảo đảm không có side effect.
~~~

Mẫu trên giúp reviewer thấy **lý do đổi mã**, không chỉ nhận yêu cầu “remove comments”. Nếu sau khi phân tích không có khối nào cần tách, đổi tên một vài biến có thể là bước đủ.

## 8. Kiểm thử: một refactor dễ đọc vẫn có thể làm đổi hành vi

Đổi tên đúng nghĩa thường ít tác động runtime, nhưng tách hàm có thể vô tình đổi thứ tự xử lý, điều kiện biên, lỗi được ném hoặc trạng thái được cập nhật. Với giá tiền, làm tròn cũng có thể làm kết quả khác.

### 8.1. Các trường hợp theo đặc tả minh họa

Giả sử một giỏ có hai món giống nhau, mỗi món 100.000 VND, tổng tiền hàng 200.000 VND:

| Khách | Điểm | Vùng giao | Tiền hàng | Giảm giá | Phí giao | Tổng dự kiến |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| STANDARD active | 600 | LOCAL | 200.000 | 0 | 0 | **200.000 VND** |
| GOLD active | 500 | LOCAL | 200.000 | 20.000 | 0 | **180.000 VND** |
| GOLD active | 500 | REMOTE | 200.000 | 20.000 | 50.000 | **230.000 VND** |
| GOLD active | **499** | REMOTE | 200.000 | 0 | 50.000 | **250.000 VND** |
| GOLD inactive | 800 | REMOTE | 200.000 | 0 | 50.000 | **250.000 VND** |

Điểm quan trọng là **`points >= 500`** và giảm giá **trước** phí giao. Test 499/500 giúp phát hiện một sai khác một ký tự `>` so với `>=`. Test GOLD inactive giúp bảo đảm không vô tình bỏ mất điều kiện `active` khi đặt tên `isEligibleForGoldDiscount`.

### 8.2. Ví dụ unit test cho hàm sau refactoring

Với Vitest, giả định `Cart` và `calculateQuotedTotalVnd` ở mục 3 đã được import từ module ứng dụng:

~~~typescript
import { describe, expect, it } from "vitest";

function sampleCart(
  points: number,
  active: boolean,
  tier: Customer["tier"],
  zone: Cart["deliveryZone"]
): Cart {
  return {
    customer: { tier, active, points },
    deliveryZone: zone,
    lines: [{ unitPriceVnd: 100_000, quantity: 2 }]
  };
}

describe("calculateQuotedTotalVnd", () => {
  it("giữ chính sách GOLD tại ngưỡng 500 điểm", () => {
    expect(calculateQuotedTotalVnd(
      sampleCart(500, true, "GOLD", "REMOTE")
    )).toBe(230_000);
    expect(calculateQuotedTotalVnd(
      sampleCart(499, true, "GOLD", "REMOTE")
    )).toBe(250_000);
  });

  it("không giảm giá cho GOLD không hoạt động", () => {
    expect(calculateQuotedTotalVnd(
      sampleCart(800, false, "GOLD", "REMOTE")
    )).toBe(250_000);
  });

  it("không thay đổi tổng của STANDARD vùng LOCAL", () => {
    expect(calculateQuotedTotalVnd(
      sampleCart(600, true, "STANDARD", "LOCAL")
    )).toBe(200_000);
  });
});
~~~

Các test này bảo vệ **giá trị nghiệp vụ kỳ vọng**, không derive expected từ chính implementation. Để kiểm soát tác động của `Math.round`, cần bổ sung số tiền lẻ nằm gần mốc làm tròn, và kiểm chứng thứ tự phép tính nếu có yêu cầu tương thích số học tuyệt đối.

### 8.3. Test phải phù hợp với loại refactor

| Refactor | Điều cần test/kiểm tra | Lỗi dễ bỏ sót |
| --- | --- | --- |
| **Rename Variable/Function** | Typecheck, call site, import/export, public API nếu có | Đổi nhầm symbol, bỏ sót dynamic access |
| **Extract Condition** | Các nhánh đúng/sai, giá trị biên, dữ liệu ngoại lệ | Bỏ mất một điều kiện hoặc đảo nhánh |
| **Extract Function** | Input/output, thay đổi trạng thái, exception, thứ tự | Closure ẩn, mất `await`, đổi thời điểm tính |
| **Move Method** | Quyền sở hữu state và invariant; hướng dependency | Tạo Feature Envy mới hoặc coupling vòng |
| **Xóa comment giải thích** | Review readability và kiểm tra không xóa cảnh báo quan trọng | Mất bối cảnh policy, nguyên nhân workaround |
| **Sửa comment sai** | Đối chiếu đặc tả, test và code thực tế | “Sửa” comment để hợp thức hóa bug |

**Test xanh không chứng minh chất lượng tên**, nhưng giúp ngăn refactoring thay đổi hành vi. Việc mã dễ hiểu hơn cần được đánh giá qua khả năng xác định nơi sửa, mức phụ thuộc và trải nghiệm review có ngữ cảnh.

## 9. Khi nào comment không thay được bằng tên hoặc hàm con?

### 9.1. Lý do bảo mật, tính nhất quán và tương thích

Một comment có thể mô tả:

- Vì sao không log thông tin nhạy cảm dù dữ liệu có sẵn trong đối tượng.
- Vì sao cần kiểm tra quyền ở ranh giới này thay vì chỉ ở giao diện.
- Vì sao một thứ tự transaction, lock hoặc retry là bắt buộc.
- Vì sao parser chấp nhận một định dạng legacy không còn phát sinh ở dữ liệu mới.
- Vì sao thay đổi một field JSON hoặc biểu diễn số tiền sẽ làm hỏng consumer cũ.

Những yếu tố này là **nguyên nhân, giả định hoặc giới hạn bên ngoài code**; một tên hàm thường không đủ truyền đạt. Khi có tài liệu kiến trúc/decision record hoặc tiêu chuẩn liên quan, comment ngắn có thể dẫn tới nguồn đó. Không nên viết comment khẳng định “bắt buộc theo pháp luật” nếu chưa có căn cứ được kiểm chứng.

### 9.2. Thuật toán không thể tự giải thích chỉ bằng tên

Với một thuật toán số học phức tạp, tên `calculateChecksum` không thể giải thích invariant, điều kiện chứng minh, lý do ổn định số hoặc nguồn công thức. Sơ đồ, chú giải toán học và ví dụ biên vẫn có thể giúp việc bảo trì an toàn. **Tách quá nhỏ** một thuật toán có thể khiến người đọc khó theo dõi luồng dữ liệu hơn.

### 9.3. Cảnh báo về một lựa chọn không hiển nhiên

~~~typescript
// Giữ snapshot chính sách đã áp dụng khi tạo hóa đơn.
// Không lấy chính sách mới nhất khi tải lại hóa đơn lịch sử.
const taxPolicy = invoice.taxPolicySnapshot;
~~~

Comment truyền đạt **một điều không được làm** mà code hiện tại không thể chứng minh chỉ bằng tên. Nếu có test về tái hiện hóa đơn cũ, kết hợp comment và test sẽ bảo vệ quy tắc tốt hơn.

### 9.4. Comment cần được bảo trì như hợp đồng

Comment không được compiler kiểm chứng. Do đó:

1. Đặt nó **gần đúng code liên quan** để tăng xác suất được cập nhật.
2. Tránh lặp lại cùng một quy tắc trong hàng chục nơi; nếu có nguồn chính sách trung tâm, dùng tên/đường dẫn ổn định để tham chiếu.
3. Khi đổi hành vi, tìm các comment có liên quan và kiểm tra chúng.
4. Đừng ghi comment kiểu “đừng bao giờ sửa đoạn này” mà không nói **điều kiện, hậu quả, bằng chứng**.
5. Với bug workaround, ghi rõ điều kiện còn hiệu lực và cách kiểm chứng khi bỏ workaround; tránh comment lỗi thời tồn tại vô thời hạn.

## 10. Các bẫy khi chữa Comments Masking Problems

| Sai lầm | Vì sao không giải quyết đúng vấn đề? | Phản ứng tốt hơn |
| --- | --- | --- |
| **Xóa mọi comment** | Làm mất lý do, contract, cảnh báo và bối cảnh khó suy ra | Phân loại trước khi xóa |
| **Đổi tên dài nhưng sai nghĩa** | `finalTotal` có thể chưa tính thuế hoặc phí | Đối chiếu nghiệp vụ, đơn vị và trạng thái |
| **Tạo helper cho từng lệnh** | Người đọc phải nhảy giữa nhiều hàm vô nghĩa | Trích khối có một ý định thực sự |
| **Tạo hàm tên `processData()`** | Chỉ chuyển comment vào một abstraction mơ hồ | Tìm tên theo kết quả hoặc hành vi miền |
| **Giấu side effect trong tên `get`/`calculate`** | Người gọi bất ngờ vì thao tác ghi | Tên đúng hành vi; tách đọc/ghi nếu phù hợp |
| **Đổi logic cùng lúc dọn comment** | Khó biết test thất bại do rename, extract hay sửa nghiệp vụ | Chia thay đổi nhỏ, khóa hành vi |
| **Xóa TODO chưa xử lý** | Rủi ro thực tế vẫn tồn tại, mất dấu vết | Ghi nhận và xử lý theo ưu tiên |
| **Giữ comment không đúng nữa** | Comment có thể gây hại hơn không có comment | Đối chiếu và sửa comment/hành vi theo hợp đồng |
| **Gom mọi quy tắc vào Utilities** | Chỉ di chuyển smell sang nơi không có chủ sở hữu | Đặt hành vi ở module/domain policy thích hợp |

Một refactor tốt khiến **ý định dễ thấy hơn và rủi ro thay đổi giảm**, không đơn thuần giảm số dòng comment hoặc tăng số phương thức.

## 11. Liên hệ với các code smell trong module

Comment giải thích quá nhiều có thể là một tín hiệu dẫn đến những smell khác; nhưng không nên tự động kết luận chỉ từ sự tồn tại của comment.

| Smell liên quan | Dạng comment thường xuất hiện | Cần kiểm chứng điều gì? |
| --- | --- | --- |
| **Mysterious Name** | `// x là tổng tiền hàng` | Đổi tên có làm ý nghĩa rõ mà không đổi hợp đồng không? |
| **Long Method** | `// Step 1`, `// Step 2` và nhiều khối điều kiện dài | Có nhiều ý định/ cấp trừu tượng trộn trong một phương thức không? |
| **Large Class** | Các vùng `// Pricing`, `// Reporting`, `// Notifications` trong một class | Các nhóm có lý do thay đổi độc lập, ít cohesion không? |
| **Duplicate Code** | Cùng một comment “áp dụng giảm 10%” ở nhiều luồng | Có phải cùng chính sách được sao chép hay hai quy tắc độc lập? |
| **Feature Envy** | Comment giải thích vì sao hàm phải truy cập nhiều field của đối tượng khác | Quy tắc thực sự nên thuộc entity hay policy nào? |
| **Shotgun Surgery** | Comment “nhớ sửa thêm ba module khác khi thay đổi giá” | Lịch sử có cho thấy một quy tắc bị phân tán và dễ bỏ sót không? |

Ví dụ, comment `// Khi đổi giảm giá, nhớ cập nhật báo giá, checkout và email` là tín hiệu có thể gặp **Shotgun Surgery**, nhưng chưa đủ để kết luận. Nếu email chỉ **hiển thị** giá mà không tự tính nó, việc cập nhật template có thể là phụ thuộc hợp lệ. Cần xem nơi nào thật sự **sở hữu tri thức tính giá**.

Tương tự, các vùng code được chia bằng comment `// Pricing`, `// Reporting`, `// Persistence` trong cùng lớp là lý do kiểm tra **Large Class**. Nếu lớp chỉ là facade điều phối các bước, việc chia thành vùng có thể đơn thuần là tổ chức mã; không nên tách lớp vì số comment lớn.

## 12. Bài luyện: giữ hay thay comment?

Với mỗi tình huống, hãy ghi **comment có bổ sung thông tin thật không**, **nguyên nhân khó đọc** và **hướng xử lý có kiểm chứng**.

### Tình huống A — Tên biến không nói đơn vị

~~~typescript
const t = 30_000; // t là timeout tính bằng millisecond.
await requestWithTimeout(t);
~~~

**Gợi ý:** Nếu API nhận milliseconds, tên `requestTimeoutMs` hoặc `timeoutMs` thường thay được comment. Xác minh contract của `requestWithTimeout`, vì `30_000` có thể là milliseconds hay một đơn vị khác tùy thư viện.

### Tình huống B — Comment giải thích quy tắc eligibility

~~~typescript
// Khách đủ điều kiện nhận ưu đãi khi GOLD, active và >= 500 điểm.
if (customer.tier === "GOLD" &&
    customer.active && customer.points >= 500) {
  applyDiscount();
}
~~~

**Gợi ý:** Nếu đây là một khái niệm miền ổn định, có thể dùng `isEligibleForGoldDiscount(customer)` và hằng `MIN_GOLD_DISCOUNT_POINTS`. Nhưng phải xác minh xem `applyDiscount()` có side effect nào không và chính sách GOLD còn điều kiện khác không.

### Tình huống C — Comment cảnh báo tương thích API

~~~typescript
// Field amount_vnd vẫn phải là JSON number trong API V1.
// Một số client cũ không đọc được object Money mới.
return { amount_vnd: moneyVnd.value };
~~~

**Gợi ý:** Giữ comment nếu phản ánh đúng hợp đồng hiện hành; có thể chuyển thông tin sang contract documentation và bổ sung serializer test. Đổi model nội bộ không cho phép đổi shape V1 tùy tiện.

### Tình huống D — Hàm được chia thành ba vùng bằng comment

`processOrder()` chứa các comment `// Validate`, `// Calculate`, `// Persist`, `// Notify`. Mỗi vùng gồm nhiều dòng; chỉ phần tính giá có thể test độc lập nhưng đang phải mock database.

**Gợi ý:** Đây là dấu hiệu cần điều tra **Long Method/trộn trách nhiệm**. Cân nhắc Extract Function cho tính giá thuần và các bước có tên rõ; giữ thứ tự IO. Không bắt buộc tách mọi bước thành class.

### Tình huống E — Comment về một quyết định khó đoán

~~~typescript
// Hóa đơn đã phát hành phải dùng biểu thuế tại thời điểm phát hành,
// không tính lại theo biểu thuế hiện hành.
const rate = invoice.issuedTaxRate;
~~~

**Gợi ý:** Comment bổ sung lý do quan trọng, có thể cần giữ và test hóa đơn lịch sử. Tên `issuedTaxRate` làm rõ dữ liệu nhưng không thay thế được toàn bộ bối cảnh tái hiện kết quả.

### Tình huống F — TODO sau một incident

`// TODO: thêm khóa idempotency cho webhook gửi đơn` xuất hiện sau lỗi gửi trùng; chưa có issue và test.

**Gợi ý:** Không xóa TODO khi dọn code. Điều tra yêu cầu tích hợp, tạo issue có người sở hữu, test tái hiện hoặc cơ chế xử lý phù hợp. Đây là nguy cơ hành vi/tính nhất quán, không chỉ là vấn đề comment.

### Tình huống G — Comment và code không khớp

`// Kiểm tra khách có ít nhất 500 điểm` nhưng code dùng `customer.points > 500`.

**Gợi ý:** Không quyết định ngay sửa comment hay toán tử. Kiểm tra đặc tả và test biên **500**. Nếu yêu cầu là `>= 500`, code có bug; nếu yêu cầu là `> 500`, comment sai. Sửa đúng vấn đề và bảo vệ bằng regression test.

## 13. Checklist review trước khi kết thúc

- [ ] Comment này chỉ nhắc lại **một biểu thức**, hay cung cấp **lý do/điều kiện** không suy ra được từ code?
- [ ] Tên biến, hàm và hằng số có diễn đạt đúng **ý định, đơn vị và tác động** không?
- [ ] Một comment đang mô tả **nhiều bước** có chỉ ra khối đáng Extract Function không?
- [ ] Ranh giới hàm mới có đầu vào/đầu ra rõ, không tạo phụ thuộc ẩn hay quá nhiều helper nhỏ?
- [ ] Những comment về **tương thích, lỗi, thuật toán, security, transaction** đã được kiểm chứng và giữ khi cần?
- [ ] Comment cũ có mâu thuẫn với code hoặc đặc tả không? Nếu có, đã điều tra thay vì đoán bên nào đúng?
- [ ] TODO/FIXME có biểu thị rủi ro chưa xử lý không, và rủi ro ấy đã có người sở hữu chưa?
- [ ] Đã phân biệt **refactor bảo toàn hành vi** với sửa bug hoặc đổi yêu cầu nghiệp vụ?
- [ ] Test có bảo vệ điều kiện biên, rounding, exception và side effect liên quan không?
- [ ] Nếu tên hàm mới thuộc public API, đã xem xét import, consumer và khả năng tương thích chưa?
- [ ] Sau khi thay lời giải thích dư thừa, người đọc có thể hiểu **luồng chính từ code** mà không cần đoán không?

**Điều cần nhớ:** Comment không phải kẻ thù của code sạch. **Comment dùng để dịch tên mơ hồ và những đoạn xử lý thiếu ranh giới** có thể che một vấn đề thiết kế: hãy đổi tên đúng ngữ nghĩa, tách hàm theo ý định và dùng test để giữ hành vi. Ngược lại, những comment mô tả **vì sao hệ thống phải tuân theo một ràng buộc không hiển nhiên** vẫn có giá trị. Mục tiêu không phải ít comment nhất, mà là **code tự bộc lộ phần có thể bộc lộ, còn comment bổ sung những thông tin code không tự nói rõ**.
