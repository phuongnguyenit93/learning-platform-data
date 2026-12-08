# Phân biệt tên quá ngắn với tên không thể hiện ý nghĩa trong bối cảnh

Khi review mã nguồn, nhận xét “tên này quá ngắn” và “tên này không nói được ý nghĩa” thường bị dùng như nhau. Thực tế, đây là **hai vấn đề khác nhau**. Biến **i** trong vòng lặp ba dòng có thể hoàn toàn dễ hiểu; tên dài **customerDataProcessingResult** vẫn có thể khiến người đọc không biết dữ liệu gì đã được xử lý và kết quả biểu thị điều gì.

Một tên tốt giúp người đọc nhận ra **vai trò, ý định và khái niệm nghiệp vụ** mà không phải liên tục đọc ngược toàn bộ chương trình. Điều đó quan trọng trong bảo trì hệ thống: tên mơ hồ có thể làm chậm việc tìm nơi cần sửa, gây nhầm đơn vị tiền, trạng thái hoặc tác dụng phụ. Tuy nhiên, kéo dài tên không tự động giải quyết các code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery. Muốn refactor đúng, cần phân biệt vấn đề về cách diễn đạt với vấn đề về trách nhiệm thiết kế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **tên quá ngắn** và **tên thiếu ý nghĩa trong bối cảnh**, nêu ví dụ cho cả hai.
2. Giải thích vì sao độ rõ ràng phụ thuộc vào phạm vi sử dụng, kiểu dữ liệu, đơn vị, thuật ngữ nghiệp vụ và kỳ vọng của người gọi.
3. Đánh giá tên của biến, tham số, boolean, hàm, lớp và mô-đun mà không chỉ đếm số ký tự.
4. Chọn tên thể hiện đúng ý định, hành vi và side effect sau khi kiểm chứng quy tắc nghiệp vụ.
5. Đổi tên an toàn bằng công cụ hỗ trợ, test và đánh giá tính tương thích của API/dữ liệu.

## 2. Hai vấn đề có liên quan nhưng không đồng nhất

### 2.1. Tên quá ngắn: thiếu thông tin so với phạm vi sử dụng

Một tên được xem là quá ngắn khi **người đọc không đủ thông tin để xác định vai trò của nó tại điểm sử dụng**. Các tên một chữ cái như **x**, **d**, **p**, **t** dễ là tín hiệu, nhưng cần kiểm tra ngữ cảnh:

~~~ts
// i là chỉ số của vòng lặp ngắn, có quy ước quen thuộc.
for (let i = 0; i < orderIds.length; i++) {
  console.log(orderIds[i]);
}

// d trong hợp đồng tính giá không nói rõ ý nghĩa và đơn vị.
function calculateTotal(d: number, amountCents: number): number {
  return amountCents - d;
}
~~~

Trong vòng lặp đầu, **i** sống trong phạm vi nhỏ và có vai trò thông dụng. Ở hàm thứ hai, **d** có thể là khoản giảm theo xu, số ngày, phí hoặc tỷ lệ. Người gọi từ file khác không có đủ ngữ cảnh để biết.

Nếu đã xác nhận **d** là số tiền chiết khấu theo xu, đổi thành **discountCents** làm rõ trách nhiệm. Nếu **d** là tỷ lệ giảm, tên đó lại sai. Vì thế, thay tên ngắn bằng từ dài **chỉ đúng sau khi hiểu ý nghĩa thật**.

### 2.2. Tên không thể hiện ý nghĩa: dài nhưng vẫn mơ hồ

Tên có thể khá dài mà vẫn không cho biết hành vi:

~~~ts
const customerAccountDataProcessingResult =
  await processCustomerAccountData(customerId);
~~~

Tên trên không nói rõ phương thức đã làm gì: xác minh tài khoản, mở tài khoản, cập nhật hạn mức, thu phí hay khóa tài khoản? **Result** là boolean, trạng thái, dữ liệu, hay lỗi? Số lượng từ nhiều không đồng nghĩa lượng thông tin hữu ích nhiều.

Nếu thực chất chỉ **kiểm tra một điều kiện rút tiền**, giao diện có thể được diễn đạt rõ hơn:

~~~ts
const canWithdraw = await withdrawalPolicy.canWithdraw(customerId);
~~~

Nhưng cách đặt tên này chỉ đúng nếu phương thức thực sự kiểm tra và trả về điều kiện. Nếu nó còn **thực hiện giao dịch rút tiền**, **canWithdraw** sẽ gây hiểu sai về side effect. Độ chính xác của tên quan trọng hơn vẻ gọn gàng.

### 2.3. Bảng so sánh

| Tiêu chí | Tên quá ngắn | Tên không thể hiện ý nghĩa |
| --- | --- | --- |
| Dấu hiệu bề mặt | Ít ký tự, chữ cái hoặc viết tắt | Có thể ngắn **hoặc dài**; thường chung chung, thiếu ý định |
| Vấn đề chính | Người đọc phải tự suy ra vai trò hoặc đơn vị | Người đọc không biết chính xác giá trị/hành vi là gì |
| Ví dụ cần xem xét | **d** trong API tính tiền, **x** trong hàm lớn | **processData**, **status**, **manageOrder**, **customerDataProcessingResult** |
| Câu hỏi chẩn đoán | “Trong phạm vi hiện tại, tên này có đủ thông tin không?” | “Tên này phân biệt được hành vi với các hành vi gần giống không?” |
| Sửa đúng hướng | Thêm danh từ, vai trò, đơn vị khi cần | Xác minh hợp đồng và thuật ngữ nghiệp vụ rồi đặt lại tên |
| Sửa sai hướng | Ép mọi chỉ số **i** thành tên rất dài | Đổi **processData** thành **processCustomerDataInSystem** mà vẫn không rõ việc làm |

Hai vấn đề có thể chồng lên nhau: tên **d** trong API tính giá vừa ngắn vừa thiếu ý nghĩa. Ngược lại, một tên ngắn theo quy ước có thể đủ tốt, trong khi một tên dài chưa chắc truyền đạt đúng hành vi.

## 3. Ngữ cảnh quyết định một tên đã đủ rõ hay chưa

Tên có ý nghĩa khi người đọc kết hợp được nó với **môi trường xuất hiện**. Các nguồn ngữ cảnh gồm những dòng lân cận, chữ ký hàm, kiểu dữ liệu, tên lớp, ranh giới mô-đun, kiến thức miền và các nơi gọi.

### 3.1. Phạm vi càng rộng, tên càng cần tự mô tả

~~~ts
// dx và dy quen thuộc trong ngữ cảnh chênh lệch tọa độ.
function distanceSquared(dx: number, dy: number): number {
  return dx * dx + dy * dy;
}

// Giá trị được trao đổi giữa nhiều thành phần cần rõ ý nghĩa.
type ShippingQuote = {
  distanceKm: number;
  shippingFeeCents: number;
  estimatedDeliveryMinutes: number;
};
~~~

Nếu các field trong **ShippingQuote** chỉ là **d**, **f**, **t**, những nơi đọc báo giá sẽ phải tra lại định nghĩa và dễ hiểu nhầm đơn vị. Với **dx**, **dy**, ý nghĩa thường sẵn có trong phạm vi một công thức toán ngắn. **Tên sống càng xa nơi khai báo hoặc qua nhiều ranh giới, càng cần tự chứa nhiều ngữ nghĩa quan trọng.**

Điều đó không có nghĩa phải tính số chữ của tên theo số dòng. Một tên ngắn là thuật ngữ chuẩn của miền nghiệp vụ vẫn có thể chính xác hơn một tên dài tự chế.

### 3.2. Kiểu dữ liệu giúp nhưng không thay thế được ý nghĩa

~~~ts
function schedulePayment(amount: number, at: Date): void {
  // ...
}
~~~

Kiểu **number** không nói đây là tiền xu, tiền đồng hay tỷ lệ; kiểu **Date** không nói đây là giờ tạo, giờ thanh toán hay giờ hết hạn.

~~~ts
function schedulePayment(
  paymentAmountCents: number,
  scheduledAt: Date
): void {
  // ...
}
~~~

Nếu dự án có type **Money** đóng gói tiền tệ và đơn vị, việc lặp lại hậu tố **Cents** ở mọi tên có thể không cần thiết. Hãy đặt tên kết hợp với **hợp đồng kiểu dữ liệu** để người sử dụng có đủ thông tin, tránh nhồi tất cả chi tiết vào một định danh.

### 3.3. Từ vựng chung của miền nghiệp vụ

Các thuật ngữ **order**, **invoice**, **payment**, **refund**, **shipment** đều liên quan đến giao dịch nhưng có trách nhiệm và vòng đời khác nhau. Không nên thay thế lẫn nhau chỉ để có tên nghe tự nhiên.

Một biến **status** trong một hàm chuyên xử lý **một đơn hàng** có thể đủ rõ nếu kiểu là **OrderStatus**. Nhưng trong đối tượng kết hợp trạng thái của thanh toán, đơn hàng và giao hàng, nên phân biệt **orderStatus**, **paymentStatus** và **shipmentStatus**. Tương tự, **id** là tên hợp lý khi chỉ tồn tại một ID trong phạm vi nhỏ, nhưng ở quy trình đối soát cần **orderId** và **paymentId**.

Các viết tắt như **id**, **URL**, **HTTP**, **SKU** có thể phổ biến trong nhóm và miền nghiệp vụ. Những viết tắt nội bộ như **ps**, **ca**, **zz** thường cần định nghĩa rõ hoặc viết đầy đủ, nhất là ở API công khai cho nhiều nhóm sử dụng.

### 3.4. Tên phải có nghĩa tại điểm gọi

~~~ts
// check() không cho biết đang kiểm tra điều kiện nào.
if (order.check()) {
  sendReceipt(order);
}

// Rõ hơn nếu nghiệp vụ thực sự kiểm tra điều kiện nhận biên nhận.
if (order.isEligibleForReceipt()) {
  sendReceipt(order);
}
~~~

Nếu quy tắc thực sự chỉ là “đơn đã thanh toán”, tên **isPaid()** có thể ngắn và chính xác hơn **isEligibleForReceipt()**. Mục tiêu không phải thêm càng nhiều từ càng tốt mà là **diễn đạt điều kiện nào đang được kiểm chứng**.

## 4. Ví dụ xuyên suốt: tính giá với các tên khó hiểu

Giả sử hệ thống bán hàng tính tiền hàng phải thanh toán. Khách **Gold** được giảm **10%** trên tổng tiền hàng; khách **Regular** không được giảm. Để tập trung vào cách đặt tên, ví dụ dùng **số nguyên đơn vị xu**; số lượng là số nguyên dương, các giá trị đã được xác thực và phép tính chưa bao gồm thuế hay phí giao hàng.

### 4.1. Trước khi đổi tên

~~~ts
type Item = { p: number; q: number };
type Customer = { t: "regular" | "gold" };

function calc(x: Item[], y: Customer): number {
  let s = 0;

  for (const z of x) {
    s += z.p * z.q;
  }

  const d = y.t === "gold" ? Math.round(s * 0.1) : 0;
  return s - d;
}
~~~

Mỗi chữ cái đều có ý nghĩa đối với người viết, nhưng người mới đọc phải giữ nhiều bản dịch trong đầu: **p** là giá từng đơn vị, **q** là số lượng, **t** là hạng khách, **s** là tổng trước giảm, **d** là **số tiền giảm** chứ không phải **tỷ lệ giảm**. **calc** không cho biết tính thứ gì hoặc kết quả có đơn vị gì.

Nếu chỉ đổi tên hàm thành **calculateCustomerOrderDataResult**, vấn đề chính vẫn còn. Tên mới dài nhưng không làm sáng tỏ hành vi.

### 4.2. Sau khi xác minh ý định

~~~ts
type OrderItem = {
  unitPriceCents: number;
  quantity: number;
};

type CustomerTier = "regular" | "gold";

function calculateDiscountedSubtotalCents(
  items: OrderItem[],
  customerTier: CustomerTier
): number {
  let subtotalCents = 0;

  for (const item of items) {
    subtotalCents += item.unitPriceCents * item.quantity;
  }

  const discountCents = customerTier === "gold"
    ? Math.round(subtotalCents * 0.1)
    : 0;

  return subtotalCents - discountCents;
}
~~~

Trong phiên bản này, tên hàm **calculateDiscountedSubtotalCents** được chọn vì kết quả là **tiền hàng sau chiết khấu**, trước thuế và phí vận chuyển. Tên **calculatePayableCents** có thể gây hiểu nhầm nếu hệ thống còn nhiều khoản phí phải cộng sau đó.

| Tên cũ | Tên mới | Ý nghĩa được đưa vào tên |
| --- | --- | --- |
| **Item**, **p**, **q** | **OrderItem**, **unitPriceCents**, **quantity** | Đối tượng, giá một đơn vị, số lượng |
| **Customer.t** | **customerTier** | Hạng khách hàng, không phải trạng thái hay kiểu giao dịch |
| **calc** | **calculateDiscountedSubtotalCents** | Hành vi, kết quả và đơn vị |
| **x**, **y** | **items**, **customerTier** | Vai trò hai đầu vào |
| **s**, **d** | **subtotalCents**, **discountCents** | Tổng tiền hàng trước giảm và số tiền giảm |
| **z** | **item** | Một dòng sản phẩm đang được duyệt |

Thay đổi trên **không đổi chính sách**. Nếu nghiệp vụ đổi mức Gold từ 10% thành 12%, đó là một yêu cầu chức năng riêng, không còn là chỉ đổi tên.

### 4.3. Kiểm chứng hành vi

~~~ts
import assert from "node:assert/strict";

const items: OrderItem[] = [
  { unitPriceCents: 2_500, quantity: 2 }
];

assert.equal(calculateDiscountedSubtotalCents(items, "regular"), 5_000);
assert.equal(calculateDiscountedSubtotalCents(items, "gold"), 4_500);
assert.equal(calculateDiscountedSubtotalCents([], "gold"), 0);
~~~

Đây là test minh họa cho một số trường hợp. Khi làm thật, cần kiểm thử chính sách làm tròn, giá trị biên, khả năng tràn số, dữ liệu sai và các khoản phí liên quan. Test hiện hành nên tiếp tục xanh sau **Rename Symbol**. Nếu công thức thay đổi mà test đổi theo, phải nêu rõ đó là thay đổi nghiệp vụ được phê duyệt.

## 5. Khi nào tên ngắn là phù hợp?

Tên ngắn có ích khi nó **được quy ước rõ**, **sử dụng trong phạm vi hẹp** và **không cạnh tranh ý nghĩa** với giá trị khác.

| Ngữ cảnh | Tên ngắn có thể đủ rõ | Khi nên dùng tên khác |
| --- | --- | --- |
| Vòng lặp nhỏ | **i**, **j** | Vòng lặp lồng nhau phức tạp hoặc chỉ số mang ý nghĩa nghiệp vụ, ví dụ **orderIndex** |
| Tọa độ/toán học | **x**, **y**, **dx**, **dy** | Nhiều hệ tọa độ hoặc đơn vị: **latitude**, **longitude**, **offsetX** |
| Callback đơn giản | **n** khi nhân một số; **item** khi lặp danh sách hàng | Callback dài có nhiều nhánh hoặc nhiều loại đối tượng |
| Tên chuẩn của domain | **id**, **SKU**, **URL** | Có nhiều ID khác nhau: **invoiceId**, **paymentId** |
| Phép cộng hoặc giới hạn cục bộ | **sum**, **min**, **max** | Có nhiều tổng hoặc ngưỡng: **subtotalCents**, **maxRetryCount** |

~~~ts
const squared = numbers.map(n => n * n);
const firstThreeOrders = orders.slice(0, 3);
~~~

Trong callback chỉ có một phép nhân, **n** dễ hiểu. Nếu callback trở thành chuỗi thao tác có điều kiện hoặc side effect, tên theo vai trò như **candidateOrder** hoặc một hàm đặt theo ý định có thể hữu ích hơn. **Chỉ thêm ký tự khi chúng mang thông tin mà người đọc thực sự cần.**

## 6. Tên đủ dài vẫn có thể che giấu ý định

### 6.1. Danh từ quá chung

~~~ts
const data = await repository.load(orderId);
const result = transform(data);
~~~

Trong một luồng xử lý đơn hàng, **data** và **result** che giấu loại giá trị. Nếu thực chất đang tạo nhãn vận chuyển:

~~~ts
const order = await repository.load(orderId);
const shippingLabel = createShippingLabel(order);
~~~

Tuy nhiên, tại thư viện tổng quát để thao tác trên dữ liệu bất kỳ, **data** hoặc **value** có thể là tên chính xác. Hãy xét **mức trừu tượng của thành phần** thay vì cấm từ khóa chung chung trong mọi hoàn cảnh.

### 6.2. Động từ không mô tả hành vi

Tên **processPayment** có thể chỉ ủy quyền, thu tiền, hoàn tiền hoặc điều phối các bước. Trong hệ thống thanh toán, đó là các hành vi khác nhau:

~~~ts
// Chữ ký chỉ minh họa tên hành vi và hợp đồng riêng.
type AuthorizationRequest = { paymentId: string; amountCents: number };
type Authorization = { authorizationId: string };
type Receipt = { transactionId: string };

declare function authorizePayment(
  request: AuthorizationRequest
): Promise<Authorization>;

declare function capturePayment(
  authorizationId: string
): Promise<Receipt>;
~~~

Đây là các khai báo hợp đồng minh họa, chưa có phần triển khai. **authorizePayment** thể hiện hành vi xin ủy quyền; **capturePayment** thể hiện hành vi thu tiền dựa trên ủy quyền. Nếu hàm thật sự điều phối toàn bộ quy trình thanh toán, tên **processPayment** vẫn có thể hợp lý, nhưng hợp đồng phải thể hiện các bước và tác dụng phụ. Đừng chọn từ cụ thể hơn nếu nó chỉ đúng với một phần hành vi.

### 6.3. Boolean mơ hồ hoặc biểu diễn quá nhiều trạng thái

~~~ts
// status là gì? check trả về được phép hay đã hoàn tất?
const status = customer.check(order);

// Rõ hơn nếu nghiệp vụ là xác định điều kiện hoàn tiền:
const canRefund = refundPolicy.isEligible(order);
~~~

Tên boolean có dạng **isPaid**, **hasActiveSubscription**, **canCancelOrder**, **shouldRetry** thường giúp biểu đạt một mệnh đề. Nếu có ba trạng thái **pending / approved / rejected**, một enum trạng thái có thể phù hợp hơn một cờ **isProcessed** vì boolean không biểu đạt đủ miền giá trị.

### 6.4. Thiếu đơn vị, thời điểm hoặc đối tượng

~~~ts
type UnclearQuote = {
  distance: number;
  cost: number;
  time: number;
};

type DeliveryQuote = {
  distanceKm: number;
  shippingFeeCents: number;
  estimatedDeliveryMinutes: number;
};
~~~

Tên rõ đơn vị tránh nhầm **km và mét**, **xu và đồng**, **phút và giây**. Nếu hệ thống xử lý nhiều loại tiền, dùng thêm **currencyCode** hoặc kiểu **Money**; chỉ hậu tố **Cents** có thể chưa đủ. Với thời điểm, phân biệt **createdAt**, **paidAt** và **expiresAt**, thay vì tất cả cùng tên **time**.

### 6.5. Tên hứa một điều, hàm làm điều khác

~~~ts
// getInvoice gây kỳ vọng truy xuất, nhưng còn ghi trạng thái.
async function getInvoice(invoiceId: string): Promise<Invoice> {
  const invoice = await database.loadInvoice(invoiceId);
  await database.markInvoiceAsViewed(invoiceId);
  return invoice;
}
~~~

Hàm này có side effect thay đổi trạng thái. Có thể cần tên nói rõ việc đọc và đánh dấu đã xem, hoặc tách hai hành vi nếu kiến trúc cho phép. Cần làm rõ nghiệp vụ về tính lặp lại, quyền truy cập, lỗi và giao dịch trước khi sửa; không nên tự ý tách các thao tác chỉ vì tiền tố **get**.

## 7. Tên ở các cấp biểu đạt trách nhiệm khác nhau

| Cấp | Câu hỏi cần trả lời | Ví dụ diễn đạt ý định |
| --- | --- | --- |
| Biến/tham số | Giá trị đang đại diện cho cái gì? | **discountCents**, **targetOrderId**, **retryCount** |
| Boolean | Mệnh đề nào đúng/sai? | **isPaymentOverdue**, **canCancelOrder** |
| Hàm | Hành vi gì được thực hiện, kết quả là gì? | **calculateShippingFee**, **sendReceipt**, **reserveInventory** |
| Lớp | Khái niệm hoặc trách nhiệm sở hữu là gì? | **Order**, **DiscountPolicy**, **PaymentGatewayAdapter** |
| Mô-đun | Nhóm quyết định nào được đóng gói? | **pricing**, **inventory**, **notification** |

Tên **Helper**, **Manager**, **Utils** không phải luôn sai; chúng đáng xem xét khi che giấu ranh giới trách nhiệm. Một **OrderManager** vẫn có thể hợp lý nếu quản lý các thao tác thuộc một trách nhiệm rõ. Nếu lớp vừa tính chiết khấu, vừa viết SQL, vừa gửi email, việc đổi thành **OrderCoordinator** không tự giải quyết tình trạng ôm đồm.

Tương tự, tên file **pricing.ts** không bảo đảm bên trong chỉ có quy tắc giá. **Ý định được diễn đạt bằng tên phải khớp hành vi và phạm vi sở hữu thực tế.**

## 8. Liên hệ với code smell và chi phí bảo trì

Tên khó hiểu có thể làm việc phát hiện và xử lý code smell tốn công hơn, nhưng **không tự chứng minh** cấu trúc mã có vấn đề:

| Code smell | Tên mơ hồ gây khó khăn gì? | Cách điều tra hoặc refactoring có thể phù hợp |
| --- | --- | --- |
| **Long Method** | Các biến **a**, **b**, **temp**, **result** có nhiều ý nghĩa; khó theo dấu từng giai đoạn | Đổi tên giá trị trung gian; nếu các bước có trách nhiệm riêng, cân nhắc **Extract Method** |
| **Large Class** | Các method **process**, **update**, **handle** che giấu nhiều lý do thay đổi | Đặt tên theo hành vi thật; xem lịch sử sửa và bất biến trước khi **Extract Class** |
| **Duplicate Code** | Hai đoạn **calc** trông giống nhau nhưng có thể thuộc hai chính sách khác nhau | Làm rõ thuật ngữ và nguồn sở hữu; chỉ trích xuất dùng chung nếu là cùng quy tắc |
| **Feature Envy** | Hàm **getDetails** truy cập sâu field của lớp khác, không cho biết trách nhiệm thuộc về đâu | Xác định ai sở hữu dữ liệu và quyết định; cân nhắc **Move Method** khi có bằng chứng |
| **Shotgun Surgery** | Một khái niệm bị gọi khác nhau ở nhiều nơi, dễ bỏ sót điểm sửa | Theo dấu một yêu cầu thực tế; tập trung nguồn quyết định nếu bị phân tán |

Ví dụ, khi ngưỡng miễn phí vận chuyển đổi, tìm một hàm tên **calculateShippingFeeCents** có thể dễ hơn truy vết các hàm **check**, **compute**, **updateData** và **handle**. Dù vậy, nếu cùng quy tắc còn bị sao chép ở nhiều nơi, đổi tên tất cả bản sao chỉ cải thiện khả năng đọc; **Duplicate Code** và **Shotgun Surgery** có thể vẫn tồn tại.

Chi phí thay đổi gồm đọc hiểu, xác định đúng nơi sửa, chỉnh sửa, review, kiểm thử và khắc phục lỗi. Không có công thức “tên dài hơn bao nhiêu ký tự thì tiết kiệm bấy nhiêu thời gian”. Có thể quan sát các câu hỏi lặp lại trong PR, các lỗi nhầm đơn vị, các lần sửa thiếu và thời gian tìm đúng hàm để đánh giá tác động thực tế của tên.

## 9. Quy trình đổi tên an toàn

**Rename Variable/Method/Class** là refactoring khi giữ nguyên hành vi quan sát được. Với public API, JSON, database, cấu hình hoặc code dùng reflection, đổi tên có thể làm thay đổi **hợp đồng với bên ngoài**, không còn chỉ là thay đổi nội bộ.

1. **Đọc và kiểm chứng ý nghĩa:** xem khai báo, các nơi sử dụng, kiểu dữ liệu, yêu cầu nghiệp vụ và test. Tên mới phải phản ánh đúng đơn vị, điều kiện, trạng thái và tác dụng phụ.
2. **Chọn tên theo điểm sử dụng:** cân bằng ngắn gọn và đủ rõ; ưu tiên thuật ngữ chung trong nhóm, tránh viết tắt chỉ cá nhân hiểu hoặc các từ dài mà vô nghĩa.
3. **Xác định phạm vi ảnh hưởng:** biến cục bộ, public function, key JSON, tên cột database, sự kiện, configuration, SQL và các client ngoài là những loại hợp đồng khác nhau.
4. **Dùng Rename Symbol từ IDE/language server:** công cụ cập nhật tham chiếu tĩnh. Tự rà soát thêm chuỗi literal, template, truy cập động, schema và mã tích hợp không thể suy ra bằng phân tích tĩnh.
5. **Đọc diff và chạy kiểm chứng phù hợp:** type-check, unit test, integration test và những phép thử tương thích liên quan. Tránh trộn đổi chính sách nghiệp vụ vào cùng bước rename.
6. **Review với người hiểu domain:** tên mới có phân biệt đúng các khái niệm gần nhau và thực sự giúp người đọc không cần suy đoán không?

### 9.1. Đổi tên biến cục bộ

~~~ts
// Trước: total là tổng số dòng hay tổng số sản phẩm?
const total = order.items.reduce(
  (sum, item) => sum + item.quantity, 0
);

// Sau: thể hiện phép tính đang làm.
const totalItemQuantity = order.items.reduce(
  (sum, item) => sum + item.quantity, 0
);
~~~

Nếu yêu cầu thực sự là **số dòng hàng**, kết quả phải là **order.items.length**, không phải phép cộng quantity. Đặt đúng tên đòi hỏi hiểu chính xác ý nghĩa của công thức.

### 9.2. Đổi tên field của hợp đồng công khai

~~~json
{
  "shippingFee": 300
}
~~~

Nếu API đang xuất **shippingFee** và muốn đổi thành **shippingFeeCents**, client cũ có thể không đọc được field mới. Trước tiên phải xác nhận **300** thực sự là số xu, rồi cân nhắc cách chuyển đổi: hỗ trợ tạm cả hai field, version API, mapping từ tên nội bộ sang key cũ hoặc phối hợp nâng cấp client. Một tên chính xác hơn không tự cho phép phá vỡ tương thích.

### 9.3. Khi không cần đổi tên

Không cần thay toàn bộ **i**, **n**, **id** trong mã chỉ vì chúng ngắn; không cần cấm **data** trong hàm generic nếu nó có hợp đồng tổng quát rõ ràng. Không nên đổi một thuật ngữ chuẩn của miền theo sở thích riêng. Nếu tên hiện tại đã đủ rõ tại điểm dùng, đổi tên không nhất thiết đáng công sửa các tài liệu và consumer liên quan.

## 10. Checklist review tên gọi và ý định

Khi gặp một tên đáng nghi, hãy trả lời những câu hỏi sau trước khi sửa:

1. **Tên này chỉ khái niệm nào?** Có trùng đúng thuật ngữ nghiệp vụ của nhóm không?
2. **Phạm vi sử dụng ra sao?** Tên tồn tại ba dòng, trên chữ ký hàm hay trong public API?
3. **Thiếu thông tin quan trọng nào?** Đơn vị, thời điểm, đối tượng, loại ID, trạng thái hay điều kiện?
4. **Tên có trung thực với hành vi?** Hàm bắt đầu bằng **get** có side effect không? **calculateTotal** đã tính thuế và phí chưa?
5. **Ngữ cảnh và kiểu dữ liệu đã đủ chưa?** Có đang lặp vô ích mọi thông tin vào tên?
6. **Đây là thuật ngữ hoặc viết tắt chuẩn?** Người mới vào nhóm có hiểu được không?
7. **Đổi tên là đủ hay còn vấn đề cấu trúc?** Logic có phân tán, lớp có nhiều lý do thay đổi hoặc boolean có che giấu nhiều trạng thái không?
8. **Đổi tên có ảnh hưởng hợp đồng bên ngoài?** Những test và kế hoạch tương thích nào phải đi kèm?

Nếu chưa xác định được ngữ nghĩa, **điều tra trước khi đổi tên**. Một tên dài nhưng được suy đoán sai nguy hiểm hơn tên ngắn mà cả nhóm biết cần giải thích thêm.

## 11. Bài tập phân tích

### Bài 1. Tên ngắn nhưng đủ dùng?

~~~ts
const count = items.length;

for (let i = 0; i < count; i++) {
  console.log(items[i].sku);
}
~~~

**Gợi ý:** **i** là chỉ số được dùng trong phạm vi rất hẹp, không nhất thiết phải đổi. **count** đủ rõ khi chỉ có một danh sách, nhưng có thể cần **lineItemCount** nếu hàm còn xử lý số lượng từng mặt hàng và tổng số loại hàng. **sku** thường là thuật ngữ chuẩn cho mã sản phẩm lưu kho, nên thống nhất cách hiểu trong nhóm.

### Bài 2. Tên dài nhưng thiếu ý nghĩa?

~~~ts
const customerTransactionProcessingStatus =
  await service.process(customerId);
~~~

**Gợi ý:** Trước khi đổi tên, phải tìm hiểu **process** làm việc gì và trả về loại giá trị nào. Nếu nó **chỉ kiểm tra khả năng đăng ký trả góp** và trả về boolean:

~~~ts
const isEligibleForInstallments =
  await installmentPolicy.isEligible(customerId);
~~~

Nếu lời gọi còn **tạo giao dịch trả góp**, cách đặt tên trên là sai vì che giấu side effect. Một đề xuất tên chưa đủ để chứng minh đã hiểu nghiệp vụ.

### Bài 3. Hai loại ID cần phân biệt

~~~ts
function link(source: string, target: string, id: string): void {
  // ...
}
~~~

**Gợi ý:** Không thể chắc **source**, **target**, **id** là thực thể nào nếu thiếu ngữ cảnh. Có thể cần **sourceOrderId**, **targetInvoiceId**, **linkId**, nhưng chỉ nên dùng các tên đó khi xác nhận đúng mô hình quan hệ. Nếu **id** là ID khách hàng thì **linkId** sẽ sai. Có thể dùng kiểu ID riêng để tránh truyền nhầm dữ liệu khi cả ba đều là chuỗi.

### Bài 4. Tên khó hiểu hay vấn đề thiết kế?

Một lớp có bốn phương thức **processOrder**, **updateOrder**, **handleOrder**, **finishOrder**. Tìm hiểu cho thấy một phương thức tính giảm giá, một phương thức gửi email, một phương thức thực thi SQL và một phương thức tạo báo cáo.

**Gợi ý:** Tên chung chung khiến khó tìm đúng hành vi. Đồng thời, lớp có thể chứa **Large Class** do nhiều trách nhiệm thay đổi độc lập. Hãy xác minh tác dụng từng phương thức, dùng tên theo ý định; sau đó mới cân nhắc tách chính sách giá, điều phối nghiệp vụ, lưu trữ và gửi thông báo nếu lịch sử thay đổi và test cho thấy đó là ranh giới hữu ích. **Đổi tên không tự loại bỏ vấn đề trách nhiệm.**

## 12. Ghi nhớ

**Tên quá ngắn** là vấn đề về lượng thông tin so với phạm vi và ngữ cảnh sử dụng. **Tên không thể hiện ý nghĩa** là vấn đề về độ chính xác của thông tin mà tên truyền đạt, bất kể tên dài hay ngắn. Một chỉ số vòng lặp **i** có thể đủ rõ; **customerDataProcessingResult** có thể vẫn hoàn toàn mơ hồ.

Chọn tên dựa trên hành vi thật, đơn vị, kiểu dữ liệu, từ vựng nghiệp vụ, tác dụng phụ và nhu cầu người đọc tại điểm sử dụng. Khi đổi tên, bảo vệ hành vi bằng test và chú ý hợp đồng công khai. Những tên rõ ràng giúp phát hiện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery hiệu quả hơn; quyết định refactoring cấu trúc vẫn cần **ngữ cảnh, trách nhiệm và bằng chứng**, không thể dựa vào độ dài của một định danh.
