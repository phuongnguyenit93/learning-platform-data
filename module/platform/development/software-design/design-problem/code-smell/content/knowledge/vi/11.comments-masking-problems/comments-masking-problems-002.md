# Phân biệt bình luận về lý do với bình luận lặp lại thao tác của mã

> **Chương:** Bình luận che vấn đề (Comments Masking Problems)  
> **Trọng tâm:** Đọc bình luận như một nguồn giả thuyết về ý định thiết kế, không mặc định nó đúng. Dùng mã, yêu cầu và test để phân biệt bình luận giải thích **vì sao** với bình luận chỉ đọc lại **mã đang làm gì**, từ đó cải thiện cách đặt tên, trách nhiệm và khả năng bảo trì mà không đánh mất kiến thức quan trọng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt bình luận về **ý định, lý do, bất biến, ràng buộc và đánh đổi** với bình luận tường thuật từng dòng hoặc từng bước đã hiển nhiên từ mã.
2. Nhận diện bình luận đang **che một code smell** như Long Method, Large Class, Duplicate Code, Feature Envy hoặc Shotgun Surgery thay vì giúp giải thích quyết định.
3. Xác minh bình luận bằng **ngữ cảnh nghiệp vụ, test, lịch sử thay đổi và hợp đồng tích hợp**, tránh tin vào bình luận lỗi thời hoặc tự ý xóa ghi chú cần thiết.
4. Quyết định khi nào dùng **Rename**, **Extract Method**, **Introduce Explaining Variable**, cấu trúc dữ liệu rõ hơn hoặc một bình luận ngắn có bằng chứng.
5. Refactor từng bước và dùng test để bảo vệ hành vi, đặc biệt với những dòng có thứ tự thực thi, trường hợp tương thích ngược hoặc lý do vận hành khó nhìn từ code.

## 1. Bình luận hữu ích trả lời điều gì?

Trong đa số tình huống, mã tốt nên cho người đọc biết **nó thực hiện việc gì và như thế nào** thông qua tên, kiểu, cấu trúc và luồng điều khiển. Bình luận thường mang giá trị nhất khi giúp trả lời câu hỏi **“Vì sao phải làm như vậy?”** mà bản thân mã khó biểu diễn đầy đủ.

So sánh:

~~~typescript
// Tăng số lần thử lên 1.
attempts += 1;

// Kiểm tra trạng thái đã thanh toán.
if (order.status === "PAID") {
  sendReceipt(order);
}
~~~

Hai bình luận trên chỉ chuyển ký hiệu thành lời. Chúng không giải thích vì sao số lần thử được tăng ở thời điểm ấy, hoặc vì sao hệ thống chỉ được gửi hóa đơn ở trạng thái đã thanh toán. Nếu code được đổi mà comment không được cập nhật, bình luận còn có thể gây hiểu lầm.

Trong khi đó:

~~~typescript
// Giữ thuế suất tại thời điểm phát hành: việc xuất lại hóa đơn
// phải tái hiện tổng tiền đã chốt, kể cả khi chính sách hiện tại thay đổi.
const taxVnd = Math.floor(
  invoice.subtotalVnd * invoice.taxRateAtIssue
);
~~~

Bình luận thứ hai giải thích **một ràng buộc nghiệp vụ của ví dụ**: không được tính lại hóa đơn lịch sử bằng thuế suất hiện hành. Nhìn riêng biểu thức nhân, người đọc không thể tự suy ra lý do chọn **taxRateAtIssue** thay vì **currentTaxRate**.

**Nguyên tắc thực dụng:** Khi một comment chỉ nói “lấy danh sách”, “lặp qua phần tử”, “kiểm tra lỗi”, hãy thử làm tên hoặc cấu trúc rõ hơn. Khi comment nói về một **quyết định có vẻ bất thường**, **ràng buộc**, **ngoại lệ hợp đồng** hoặc **bài học từ sự cố**, hãy xác minh và giữ lại thông tin không thể suy ra an toàn từ mã.

### 1.1. “What / How / Why” không phải luật cấm tuyệt đối

| Loại thông tin | Câu hỏi được trả lời | Ví dụ | Đánh giá theo ngữ cảnh |
| --- | --- | --- | --- |
| **What – tường thuật hiển nhiên** | Dòng này đang làm gì? | **// Tăng count** ngay trên **count++**. | Thường không thêm giá trị; dễ lỗi thời. |
| **How – giải thích thao tác khó** | Cơ chế này hoạt động thế nào? | Diễn giải một phép dịch bit hoặc cấu trúc dữ liệu đặc thù. | Có ích khi logic khó thể hiện chỉ bằng tên và được kiểm chứng. |
| **Why – lý do thiết kế** | Vì sao dùng giải pháp này hoặc thứ tự này? | Giữ snapshot thuế suất do yêu cầu tái phát hành. | Thường rất có giá trị nếu đúng và còn hiệu lực. |
| **Contract – điều kiện sử dụng** | Caller phải bảo đảm gì, có tác dụng phụ nào? | API yêu cầu thời gian ở UTC và retry an toàn theo key. | Có thể cần tài liệu công khai ngay cả khi code tự rõ. |
| **Warning – điều không nên làm** | Thay đổi nào sẽ phá bất biến hoặc tương thích? | Không đảo thứ tự ghi trạng thái và phát sự kiện. | Hữu ích khi cụ thể, có cơ sở và đi kèm thiết kế/test. |
| **Provenance – nguồn quyết định** | Ràng buộc này đến từ đâu? | Mã phiên bản giao thức, ADR hoặc issue đã xác minh. | Có ích nếu nguồn ổn định và liên kết còn truy cập được. |

Không nên dùng khẩu hiệu **“comment chỉ được nói why”** để xóa tài liệu API, mô tả thuật toán khó, giấy phép, ghi chú tương thích hoặc hướng dẫn vận hành cần thiết. Mấu chốt là **bình luận có mang thông tin không được thể hiện đủ ở nơi khác không, và thông tin ấy có đúng không?**

## 2. Vì sao bình luận lặp lại mã có thể gây hại?

Một bình luận tường thuật không luôn gây lỗi ngay. Rủi ro nằm ở **chi phí duy trì thêm một bản mô tả** cho cùng hành vi.

### 2.1. Hai nguồn thông tin có thể lệch nhau

~~~typescript
// Miễn phí vận chuyển khi đơn hàng từ 500.000 VND.
if (order.subtotalVnd >= 600_000) {
  shippingFeeVnd = 0;
}
~~~

Người đọc phải lựa chọn tin **500.000** hay **600.000**. Comment có thể cũ, code có thể sai, hoặc cả hai cùng khác chính sách hiện hành. **Không thể suy ra đáp án chỉ bằng nhìn đoạn mã.**

Cách điều tra là đối chiếu yêu cầu, test tại ngưỡng, lịch sử commit và người sở hữu chính sách. Sau khi xác nhận, làm rõ tên và nguồn sở hữu ngưỡng:

~~~typescript
const FREE_STANDARD_SHIPPING_THRESHOLD_VND = 600_000;

const qualifiesForFreeStandardShipping =
  order.subtotalVnd >= FREE_STANDARD_SHIPPING_THRESHOLD_VND;
~~~

Trong ví dụ đã xác nhận ngưỡng là 600.000 VND, comment đọc lại giá trị không còn cần thiết. Nhưng nếu ngưỡng khác theo thị trường hoặc thời điểm, phải mô hình hóa chính sách thay vì dùng một hằng duy nhất cho mọi trường hợp.

### 2.2. Bình luận “dịch từng dòng” làm gián đoạn việc đọc

~~~typescript
// Tạo biến tổng.
let totalVnd = 0;

// Lặp qua từng sản phẩm.
for (const item of order.items) {
  // Nhân đơn giá với số lượng.
  const lineTotalVnd = item.unitPriceVnd * item.quantity;
  // Cộng vào tổng.
  totalVnd += lineTotalVnd;
}

// Trả về tổng.
return totalVnd;
~~~

Người đọc phải đi qua rất nhiều văn bản nhưng không nhận thêm kiến thức nào về **đơn vị, bất biến, trường hợp biên hoặc lý do dùng thuật toán**. Bản gọn hơn vẫn diễn đạt cùng phép tính:

~~~typescript
function calculateSubtotalVnd(items: readonly OrderItem[]): number {
  return items.reduce(
    (subtotalVnd, item) =>
      subtotalVnd + item.unitPriceVnd * item.quantity,
    0
  );
}
~~~

Sự cải thiện ở đây là **tên hàm và tên giá trị mô tả ý nghĩa**, không phải việc đổi **for** sang **reduce**. Vòng **for** rõ ràng cũng là lựa chọn tốt nếu nó phù hợp phong cách dự án. Không cần thay cách tính chỉ để bỏ comment.

### 2.3. Bình luận có thể che một vấn đề lớn hơn

~~~typescript
// Kiểm tra đơn hàng.
// Tính phí.
// Lưu database.
// Gửi email.
function completeOrder(order: Order): Promise<void> {
  // Hàng trăm dòng xử lý nhiều trách nhiệm...
}
~~~

Các comment như tiêu đề mục có thể giúp định hướng tạm thời trong một hàm dài. Nhưng nếu cùng một hàm vừa kiểm tra bất biến, tính giá, thao tác database và gửi email, đây có thể là **Long Method** hoặc **Large Class** do trách nhiệm bị trộn. Thêm comment không tự cải thiện **khả năng test**, **độ kết dính** hay **thứ tự tác dụng phụ**.

Phương án tốt hơn có thể là đặt tên cho các bước hoặc tách nơi sở hữu chính sách, **sau khi** kiểm tra các ràng buộc giao dịch và hành vi cần bảo toàn. Không nên xem việc bỏ comment là mục tiêu duy nhất.

## 3. Bình luận về lý do: loại thông tin mã thường không tự chứng minh

### 3.1. Lý do của một ràng buộc nghiệp vụ

~~~typescript
function calculateReissuedInvoiceTaxVnd(
  invoice: IssuedInvoice
): number {
  // Hóa đơn phát hành lại phải giữ số tiền đã được chốt.
  // Không dùng thuế suất hiện hành để tính lại chứng từ lịch sử.
  return Math.floor(
    invoice.subtotalVnd * invoice.taxRateAtIssue
  );
}
~~~

Tên **taxRateAtIssue** cho thấy đây là tỷ lệ tại thời điểm phát hành, nhưng comment giải thích **vì sao** cần bảo toàn nó. Đây là quy tắc giả định của ví dụ, không phải tuyên bố pháp lý áp dụng cho mọi loại hóa đơn.

Nếu hóa đơn đã lưu cả số tiền thuế thực tế được chốt, có thể thiết kế tốt hơn là dùng trực tiếp **taxAmountAtIssueVnd**, tùy hợp đồng làm tròn và dữ liệu lưu trữ. Bình luận giúp phơi bày quyết định cần kiểm tra, **không làm thiết kế hiện tại mặc nhiên đúng**.

### 3.2. Lý do của thứ tự tác dụng phụ

~~~typescript
async function confirmOrder(order: Order): Promise<void> {
  // Những bên nhận sự kiện có thể đọc trạng thái đơn ngay khi nhận thông báo.
  // Trạng thái bền vững phải được ghi trước khi xuất bản sự kiện.
  await orders.saveConfirmed(order);
  await events.publish("OrderConfirmed", { orderId: order.id });
}
~~~

Comment giải thích **thứ tự** cần được giữ. Tuy nhiên, hai lời gọi theo thứ tự như trên **chưa bảo đảm** độ tin cậy: lưu có thể thành công rồi publish thất bại, hoặc publish bị gửi lặp. Trong hệ thống có yêu cầu giao dịch và phát sự kiện đáng tin, cần cân nhắc **transactional outbox**, retry và idempotency theo ngữ cảnh.

Bình luận **không thay thế kiến trúc đúng**. Nếu lời giải thích cho thấy một bất biến chưa được bảo vệ, phải xử lý rủi ro đó bằng thiết kế và test thích hợp, không chỉ bổ sung văn bản.

### 3.3. Lý do của một workaround hoặc tương thích ngược

~~~typescript
function readLegacyCustomerId(
  payload: { customerId?: string; customer_id?: string }
): string | undefined {
  // Adapter vẫn nhận customer_id cho các bản xuất dữ liệu cũ.
  // Bỏ nhánh này chỉ sau khi nguồn dữ liệu legacy đã được migration.
  return payload.customerId ?? payload.customer_id;
}
~~~

Nhìn riêng mã, người đọc có thể nghĩ nhánh **customer_id** là sự trùng lặp nên xóa. Comment giải thích vì sao nhánh tồn tại và điều kiện để loại bỏ. Để comment duy trì giá trị, nên có **bằng chứng cụ thể** như phiên bản schema, test dữ liệu cũ, mốc migration hoặc liên kết tài liệu còn truy cập được.

### 3.4. Lý do của một giới hạn hiệu năng

~~~typescript
// Giữ batch <= 200 phần tử vì upstream giới hạn payload ở 200 record.
// Thay số này cần kiểm tra lại giới hạn API và test tích hợp.
const MAX_UPSTREAM_BATCH_SIZE = 200;
~~~

Comment nêu **nguồn ràng buộc** và **hành động cần kiểm tra khi thay đổi**. Tuy nhiên, nếu giới hạn thực tế thuộc hợp đồng nhà cung cấp, tốt hơn là liên kết đến tài liệu/phiên bản hoặc test hợp đồng để tránh biến comment thành sự thật vô căn cứ.

**Không viết “tối ưu hiệu năng” như lời biện minh chung** khi chưa có số đo hoặc giới hạn xác nhận. Nếu một vòng lặp đặc biệt tồn tại vì benchmark, ghi tóm tắt giả định, phạm vi đo và nguồn kết quả; khi điều kiện thay đổi, đo lại.

### 3.5. Lý do của một biện pháp bảo vệ an toàn

~~~typescript
// Không ghi token thô vào log: log được sao chép tới hệ thống giám sát
// và có phạm vi người đọc rộng hơn kho bí mật.
logger.info("Payment request received", {
  requestId,
  tokenPresent: Boolean(paymentToken)
});
~~~

Comment ghi rõ rủi ro bảo mật, không tường thuật lệnh **logger.info**. Tuy nhiên, ràng buộc này nên được bảo vệ bằng cấu hình log, review dữ liệu nhạy cảm và test nếu có thể. **Bình luận cảnh báo không phải một cơ chế ngăn rò rỉ thông tin**.

## 4. Bình luận “what” vẫn có chỗ đứng

Một số thông tin mô tả **hành vi công khai** hoặc **cơ chế khó đọc** vẫn cần được ghi bằng văn bản.

### 4.1. Tài liệu API và hợp đồng sử dụng

~~~typescript
type TimeInterval = Readonly<{
  startMs: number;
  endMs: number;
}>;

/**
 * Kiểm tra một thời điểm thuộc khoảng bán mở [startMs, endMs).
 *
 * Đầu vào dùng số mili giây kể từ Unix epoch.
 * Trả về false nếu khoảng không hợp lệ (startMs >= endMs).
 */
function containsInstant(
  interval: TimeInterval,
  instantMs: number
): boolean {
  if (interval.startMs >= interval.endMs) return false;

  return interval.startMs <= instantMs
    && instantMs < interval.endMs;
}
~~~

Comment mô tả **hợp đồng**, **đơn vị** và **điều kiện biên** mà caller cần biết. Một phần được thể hiện trong mã, nhưng việc ghi rõ khoảng bán mở giúp tránh nhầm lẫn khi dùng API. Mã cũng kiểm tra đúng trường hợp **startMs >= endMs** đã nêu; tài liệu API phải nhất quán với hành vi và được kiểm chứng bằng test.

Trong thiết kế chặt chẽ hơn, có thể chọn kiểm tra **startMs < endMs** lúc tạo interval hoặc ngay tại hàm, tùy hợp đồng. Ví dụ trên chưa kiểm tra mọi giá trị số bất thường như **NaN** hoặc **Infinity**; những yêu cầu validation đó cần được xác nhận tại ranh giới dữ liệu.

### 4.2. Giải thích công thức, bit manipulation hoặc thuật toán khó

~~~typescript
// Mask 0xff giữ đúng 8 bit thấp của giá trị đầu vào
// theo định dạng field một byte của giao thức đang đọc.
const lowByte = rawValue & 0xff;
~~~

Với lập trình viên chưa quen giao thức, comment giải thích ý nghĩa phép **& 0xff** là hữu ích. Nên dùng tên và kiểu rõ, nhưng có những thuật toán, biểu diễn nhị phân và công thức không thể giải thích hoàn toàn chỉ bằng tên biến.

Với thuật toán phức tạp, comment nên mô tả **bất biến vòng lặp**, **điều kiện dừng**, **ý tưởng chứng minh** hoặc **nguồn thuật toán**, thay vì đọc lại từng phép gán.

### 4.3. Trích dẫn chuẩn, giấy phép và dữ liệu được sinh

Thông báo bản quyền bắt buộc, mô tả nguồn sinh file, phiên bản chuẩn giao thức và giấy phép là những thông tin có lý do tồn tại ngoài độ dễ đọc của một phép tính. Không nên xóa chỉ vì chúng không bắt đầu bằng “vì sao”.

Nếu file được sinh tự động, giải pháp đúng có thể là sửa **generator** hoặc cấu hình sinh, không chỉnh tay bình luận trong sản phẩm đầu ra.

### 4.4. TODO có chủ sở hữu và điều kiện hoàn thành

So sánh:

~~~typescript
// TODO: Fix this later.
~~~

với:

~~~typescript
// TODO(PROJ-214): Bỏ nhánh nhận customer_id sau khi số bản ghi legacy
// được migration về 0 và test tương thích được cập nhật.
~~~

Comment thứ hai có **lý do**, **công việc cụ thể** và **điều kiện xóa**. Mã ticket chỉ là ví dụ; trong dự án thật cần dùng nguồn đang tồn tại và có thể tra cứu. Một TODO không thay thế issue tracking, lịch triển khai hoặc biện pháp bảo vệ hành vi hiện tại.

## 5. Nhận diện bình luận che code smell

Một dấu hiệu đáng điều tra là những comment lặp lại cùng cấu trúc để giúp người đọc “tìm đường” trong đoạn mã vốn có ranh giới trách nhiệm mờ.

| Triệu chứng quan sát | Bình luận thường gặp | Smell có thể liên quan | Cần kiểm chứng trước khi sửa |
| --- | --- | --- | --- |
| Một hàm dài gồm nhiều bước độc lập. | **// Validate**, **// Calculate**, **// Save**, **// Notify**. | **Long Method**. | Các bước có trách nhiệm, dữ liệu và tác dụng phụ độc lập thật không? |
| Một lớp có nhiều vùng tính năng rất khác nhau. | **// Email methods**, **// Pricing methods**, **// DB methods**. | **Large Class**. | Các nhóm có lý do thay đổi độc lập và ranh giới dữ liệu phù hợp không? |
| Cùng quy tắc được viết ở nhiều nơi, kèm cùng một giải thích. | **// VIP discount is 10%** lặp lại. | **Duplicate Code**. | Hai nơi có cùng chính sách và thời điểm hiệu lực không? |
| Một phương thức lấy nhiều dữ liệu từ object khác để tự quyết định. | **// Read customer fields then compute eligibility**. | **Feature Envy**. | Đâu là chủ sở hữu quyết định và bất biến nghiệp vụ? |
| Một thay đổi phải cập nhật nhiều class, mỗi nơi có comment tương tự. | **// Keep in sync with X**. | **Shotgun Surgery**. | Các nơi có đang giữ **cùng quyết định** hay chỉ tiêu thụ nó? |
| Một đoạn tính giá chứa số khó hiểu. | **// 500000 means free shipping threshold**. | **Primitive Obsession / magic number**. | Có đơn vị, phạm vi, chính sách và nơi sở hữu rõ chưa? |
| Nhiều tham số đi cùng, comment giải thích vị trí từng đối số. | **// first is city, second is postal code**. | **Data Clumps / Long Parameter List**. | Chúng có tạo cùng khái niệm để đặt kiểu hoặc parameter object không? |

**Không có ánh xạ tự động “comment dài → refactor”.** Có những hàm dài vì thuật toán thống nhất, lớp lớn vì cùng bảo vệ một bộ bất biến, hoặc các đoạn giống nhau nhưng thuộc hai chính sách thay đổi độc lập. Bình luận có thể là dấu vết của một vấn đề, không phải bằng chứng đủ về nguyên nhân.

### 5.1. Vì sao comment không thay thế tên tốt?

~~~typescript
// Kiểm tra khách có đủ điều kiện nhận hoàn tiền không.
if (o.s === "PAID" && o.h >= 24 && !o.r) {
  // ...
}
~~~

Đổi thành:

~~~typescript
const isPaid = order.status === "PAID";
const isWithinRefundWindow = order.hoursUntilEvent >= 24;
const hasNotBeenRefunded = !order.refunded;

if (isPaid && isWithinRefundWindow && hasNotBeenRefunded) {
  // ...
}
~~~

Tên tốt khiến **điều kiện hiện tại** rõ hơn và giảm nhu cầu comment mô tả. Tuy nhiên, người đọc vẫn chưa biết **vì sao giới hạn là 24 giờ**. Nếu nghiệp vụ yêu cầu giới hạn này do một ràng buộc xác thực, đối soát hoặc hợp đồng, nên lưu lý do **đã được xác minh** tại nơi sở hữu chính sách, thay vì chỉ ghi “24h rule” không giải thích.

### 5.2. Bình luận “đừng sửa chỗ này” thường là tín hiệu cần test

~~~typescript
// DO NOT CHANGE THIS ORDER!
updateState();
publishEvent();
~~~

Comment truyền đạt một cảnh báo, nhưng còn quá mơ hồ: điều gì sẽ hỏng, có đường lỗi nào, hậu quả là gì? Hãy tìm bằng chứng trong thiết kế và test. Có thể viết lại thành ghi chú lý do cụ thể sau khi xác nhận, và bổ sung test đảm bảo điều kiện quan trọng. Nếu thứ tự hai lời gọi không bảo đảm tính nguyên tử, phải giải quyết ở kiến trúc chứ không dừng ở lời cảnh báo.

## 6. Ví dụ xuyên suốt: từ comment tường thuật sang ý định rõ

Giả sử hệ thống lưu hóa đơn đã phát hành. Hợp đồng **minh họa** của ví dụ:

1. Hóa đơn có các dòng hàng, đơn giá và số lượng đã được chốt tại thời điểm phát hành.
2. Thuế của chứng từ được tính từ **taxRateAtIssue**, không từ thuế suất hiện hành.
3. Tổng cuối là **subtotal + tax** với thuế làm tròn xuống số nguyên VND theo ví dụ.
4. Xuất lại hóa đơn phải cho **cùng kết quả với cùng dữ liệu đã chốt**.
5. Dữ liệu đầu vào đã được chuẩn hóa; ví dụ không triển khai toàn bộ validation, số âm, số quá lớn hoặc chính sách tính thuế thực tế.

Các quy tắc này chỉ phục vụ bài học; thuế, làm tròn và hóa đơn thực tế phải tuân theo hợp đồng nghiệp vụ và quy định áp dụng cho hệ thống cụ thể.

### 6.1. Trước: nhiều comment mô tả, nhưng lý do quan trọng lại thiếu

~~~typescript
type InvoiceLine = {
  unitPriceVnd: number;
  quantity: number;
};

type IssuedInvoice = {
  id: string;
  lines: InvoiceLine[];
  taxRateAtIssue: number;
};

type InvoiceAmounts = {
  subtotalVnd: number;
  taxVnd: number;
  totalVnd: number;
};

function calculateAmountsBefore(
  invoice: IssuedInvoice
): InvoiceAmounts {
  // Tạo biến subtotal.
  let subtotal = 0;

  // Duyệt qua các dòng.
  for (const line of invoice.lines) {
    // Nhân đơn giá với số lượng.
    subtotal += line.unitPriceVnd * line.quantity;
  }

  // Tính thuế.
  const tax = Math.floor(subtotal * invoice.taxRateAtIssue);

  // Tính tổng.
  const total = subtotal + tax;

  // Trả về các khoản tiền.
  return {
    subtotalVnd: subtotal,
    taxVnd: tax,
    totalVnd: total
  };
}
~~~

**Điểm khó:** phần lớn comment chỉ đọc lại thao tác; chúng không cho biết tại sao lại lấy **taxRateAtIssue**. Khi một developer nhìn thấy một module khác có **currentTaxRate**, họ có thể nghĩ hàm đang dùng dữ liệu cũ và “sửa lỗi” bằng cách thay sang thuế suất hiện hành, làm thay đổi kết quả hóa đơn lịch sử.

**Tín hiệu thiết kế:** các tên **subtotal**, **tax**, **total** tương đối rõ, nhưng chưa có đơn vị trong tên biến cục bộ. Việc tách phép tính subtotal có thể hữu ích nếu đó là bước được dùng lại hoặc cần kiểm tra riêng; không bắt buộc phải tạo class mới.

### 6.2. Sau: để code nói “what”, comment nói “why”

~~~typescript
function calculateSubtotalVnd(
  lines: readonly InvoiceLine[]
): number {
  return lines.reduce(
    (sumVnd, line) => sumVnd + line.unitPriceVnd * line.quantity,
    0
  );
}

function calculateAmountsAfter(
  invoice: IssuedInvoice
): InvoiceAmounts {
  const subtotalVnd = calculateSubtotalVnd(invoice.lines);

  // Theo hợp đồng xuất lại, phải dùng thuế suất đã chốt cùng hóa đơn.
  // Không thay bằng thuế suất hiện hành vì sẽ làm đổi tổng tiền lịch sử.
  const taxVnd = Math.floor(
    subtotalVnd * invoice.taxRateAtIssue
  );

  const totalVnd = subtotalVnd + taxVnd;
  return { subtotalVnd, taxVnd, totalVnd };
}
~~~

Những điều thay đổi:

| Khía cạnh | Trước | Sau |
| --- | --- | --- |
| **Tường thuật thao tác** | Nhiều comment nói “duyệt”, “tính”, “trả về”. | Tên hàm và biến cho thấy cách tính; loại comment không tăng hiểu biết. |
| **Lý do dùng thuế suất cũ** | Không được nói rõ. | Một comment ngắn nêu ràng buộc xuất lại và điều không được thay. |
| **Đơn vị của kết quả** | Biến cục bộ không nói VND. | **subtotalVnd**, **taxVnd**, **totalVnd** làm lộ đơn vị. |
| **Khả năng kiểm tra** | Các phép tính nằm cùng hàm. | Subtotal có hợp đồng riêng, có thể test độc lập khi cần. |
| **Hành vi** | Tính subtotal, thuế và tổng. | Giữ cùng phép tính và thứ tự làm tròn với đầu vào hợp lệ. |

**Lưu ý:** Nếu vấn đề chỉ là comment thừa, cách đơn giản nhất có thể là **xóa các comment tường thuật và đổi tên biến** mà không đổi vòng **for** hay tách helper. Ở đây dùng Extract Method để minh họa một lựa chọn có thể làm rõ trách nhiệm; không phải mọi comment lặp đều cần refactor cấu trúc.

### 6.3. Có nên biến comment “why” thành tên hàm thật dài?

Có thể nghĩ đến:

~~~typescript
calculateTaxUsingRateCapturedAtIssuanceToKeepHistoricalTotal();
~~~

Tên này cố nhồi toàn bộ lý do vào API, khiến mã khó đọc và đặt tên không còn ổn định. Một tên như **calculateIssuedInvoiceTaxVnd** cùng kiểu **taxRateAtIssue** là đủ để thể hiện thao tác; comment ngắn giữ phần **động cơ và ngoại lệ lịch sử**.

Tên và comment nên **bổ trợ**, không lặp lại nhau. Khi quy tắc là một bất biến quan trọng, còn có thể biểu diễn bằng API không cung cấp đường tính lại từ current rate và test bảo vệ nó.

## 7. Kiểm thử: cách bảo vệ ý định khỏi comment lỗi thời

Nếu comment nói “xuất lại không được dùng thuế suất hiện hành”, một test nên biểu diễn kết quả quan sát được khi thuế suất hiện tại thay đổi. Với ví dụ:

~~~typescript
// Ví dụ Jest/Vitest; các kiểu và hàm đã định nghĩa ở mục 6.
describe("reissued invoice amounts", () => {
  const issuedInvoice: IssuedInvoice = {
    id: "inv-42",
    lines: [
      { unitPriceVnd: 120_000, quantity: 2 },
      { unitPriceVnd: 50_000, quantity: 1 }
    ],
    taxRateAtIssue: 0.08
  };

  it("preserves the calculation when refactoring", () => {
    expect(calculateAmountsAfter(issuedInvoice))
      .toEqual(calculateAmountsBefore(issuedInvoice));
  });

  it("uses the tax rate captured on the issued invoice", () => {
    expect(calculateAmountsAfter(issuedInvoice)).toEqual({
      subtotalVnd: 290_000,
      taxVnd: 23_200,
      totalVnd: 313_200
    });
  });

  it("does not depend on an unrelated current tax rate", () => {
    const currentTaxRate = 0.1;
    expect(currentTaxRate).not.toBe(issuedInvoice.taxRateAtIssue);

    const reissued = calculateAmountsAfter(issuedInvoice);
    expect(reissued.totalVnd).toBe(313_200);
  });
});
~~~

Test thứ ba chỉ cho thấy hàm không nhận và không đọc biến **currentTaxRate** trong ví dụ; nó **chưa mô phỏng việc hệ thống thực sự đổi cấu hình**. Trong sản phẩm thật cần kiểm tra nơi tính hóa đơn dùng đúng snapshot, đường xuất lại không phụ thuộc cấu hình mới và dữ liệu đã chốt được lưu/khôi phục đúng. Với tiền tệ, còn phải kiểm tra quy tắc làm tròn và biểu diễn số theo yêu cầu.

### 7.1. Test và comment làm hai việc khác nhau

- **Comment** giải thích **tại sao** một quyết định tồn tại, có thể nêu điều kiện vận hành, lịch sử hoặc quy định.
- **Test** kiểm tra **hành vi có thể quan sát**, ví dụ kết quả khi cấu hình thay đổi, có retry hoặc input nằm ở biên.
- **Kiểu dữ liệu và API** giới hạn những trạng thái/cách dùng được phép, nếu được thiết kế đúng.
- **Tài liệu nghiệp vụ/ADR** ghi lại những lựa chọn lớn, phương án bị loại và điều kiện cần xem xét lại.

Không nên nói “đã có test thì không cần comment” khi test chỉ chứng minh đầu ra mà không giải thích nguồn gốc chính sách. Ngược lại, “comment đã ghi” không đủ thay thế test bảo vệ hành vi.

### 7.2. Bình luận và test có thể cùng lỗi thời

Nếu yêu cầu nghiệp vụ đổi, test và comment cùng phải được xem lại. Một test xanh có thể đang khóa hành vi sai so với yêu cầu mới; một comment đẹp có thể trích dẫn tài liệu đã hết hiệu lực. Quyết định về chính sách cần được xác minh qua nguồn có thẩm quyền, không suy từ code hoặc comment đơn độc.

## 8. Chẩn đoán một bình luận nghi vấn theo quy trình

Thay vì phán “comment thừa, xóa”, hãy thử quy trình:

~~~mermaid
flowchart TD
  A["Đọc comment và đoạn mã liên quan"] --> B{"Thông tin có hiển nhiên từ tên, kiểu, cấu trúc?"}
  B -- "Có" --> C["Ứng viên comment tường thuật"]
  B -- "Không" --> D["Tìm lý do, hợp đồng, bất biến hoặc cảnh báo"]
  C --> E{"Comment đang bù cho mã khó đọc?"}
  E -- "Có" --> F["Cân nhắc Rename / Extract Method / tổ chức trách nhiệm"]
  E -- "Không" --> G["Có thể xóa nếu không mất thông tin"]
  D --> H["Xác minh với yêu cầu, test, lịch sử, chủ sở hữu"]
  H --> I{"Đúng và còn hiệu lực?"}
  I -- "Có" --> J["Giữ, viết ngắn, đúng vị trí, thêm test nếu cần"]
  I -- "Không/chưa rõ" --> K["Không suy đoán: điều tra và làm rõ hợp đồng"]
  F --> L["Refactor nhỏ, kiểm thử, đọc lại"]
  G --> L
  J --> L
  K --> L
~~~

### Bước 1 — Tách sự thật quan sát khỏi nhận định

Ghi rõ:

- **Mã đang làm gì:** đọc snapshot thuế suất, nhân subtotal rồi làm tròn.
- **Comment tuyên bố gì:** tổng tiền hóa đơn lịch sử phải được giữ nguyên.
- **Bằng chứng hiện có:** test, quyết định sản phẩm, hợp đồng lưu dữ liệu, incident hoặc ADR.
- **Điểm chưa rõ:** thuế suất hay số tiền thuế đã được chốt? Điều gì xảy ra với dữ liệu từ phiên bản cũ?

Đừng tự điền lý do nghe hợp lý nhưng không có nguồn. Một comment “vì pháp luật yêu cầu” có thể gây hiểu nhầm nghiêm trọng nếu chưa được xác minh.

### Bước 2 — Xem comment có lặp thông tin không

Đặt câu hỏi: **Nếu xóa comment, người đọc vẫn hiểu được cùng ý nghĩa từ tên, kiểu và mã không?** Nếu có, comment có thể không mang giá trị. Nếu không, hỏi tiếp **thông tin thiếu nên nằm trong tên, API, test, tài liệu hay comment?**

Ví dụ:

~~~typescript
// Chỉ cho phép đơn đã thanh toán.
if (order.status !== "PAID") return false;
~~~

Nếu đó chỉ là một phép kiểm tra hiện tại, tên hàm **canIssueReceipt** hoặc **isPaidOrder** có thể làm rõ. Nếu còn một yêu cầu **không được phát chứng từ trước khi thanh toán để tránh gửi tài liệu không hợp lệ**, phần lý do ấy có thể đáng giữ gần quyết định quan trọng, sau khi xác minh.

### Bước 3 — Kiểm tra đúng nơi sở hữu kiến thức

Nếu comment về **ngưỡng miễn phí giao hàng** lặp ở controller, email và job, vấn đề có thể là **cùng chính sách đang bị sao chép**. Đưa policy về một nơi rồi để các nơi hiển thị nhận kết quả có thể giảm nguy cơ lệch. Nhưng hai ngưỡng trông giống nhau vẫn có thể thuộc **hai chính sách độc lập**; cần phân biệt lý do thay đổi.

Nếu comment về **thuật toán sắp xếp** trong một helper thuần, một đoạn giải thích invariant có thể nằm ngay trên thuật toán. Nếu comment về **quyết định kiến trúc** gồm nhiều module, có thể cần ADR hoặc tài liệu tổng thể; comment tại điểm gọi giữ một câu tóm tắt và liên kết ổn định.

### Bước 4 — Xem mối liên hệ với code smell

Nếu comment liên tục bù cho:

- Tên mơ hồ (**x**, **tmp2**, **flag**): ưu tiên **Rename/Introduce Explaining Variable**.
- Hàm nhiều đoạn trách nhiệm: cân nhắc **Extract Method**, sau khi bảo vệ thứ tự và tác dụng phụ.
- Lớp gom chính sách, I/O và giao diện: xem ranh giới trách nhiệm trước khi **Extract Class**.
- Nhiều nơi duy trì một quyết định: xem **Duplicate Code/Shotgun Surgery**, xác minh cùng ngữ nghĩa trước khi hợp nhất.
- Các chuỗi/số có ý nghĩa ngầm: dùng tên hoặc kiểu miền phù hợp; không cần comment giải thích từng literal mãi mãi.

Không nên “sửa smell theo bảng tra”. Hãy chọn bước nhỏ nhất giải quyết nguyên nhân đã có bằng chứng.

### Bước 5 — Cập nhật comment cùng hành vi được bảo vệ

Sau refactor, xem lại comment có còn đúng vị trí và còn mô tả đúng logic không. Comment quá cụ thể về biến, dòng hoặc thứ tự cũ rất dễ bị bỏ quên khi tách hàm.

Nếu comment chứa cảnh báo quan trọng, giữ nó **gần ranh giới quyết định** mà người sau có khả năng sửa, và thêm test/contract check phù hợp. Nếu bình luận chỉ còn lặp tên hàm đã được đặt lại, bỏ nó để tránh hai nguồn thông tin trùng lặp.

## 9. Cách viết comment “why” rõ và có trách nhiệm

Một bình luận có ích không chỉ khác loại “what”; nó cũng cần **đúng, cụ thể, ngắn gọn và có phạm vi rõ**.

| Đặc điểm | Chưa tốt | Tốt hơn |
| --- | --- | --- |
| **Đối tượng/ràng buộc** | “Phải làm vậy.” | “Giữ taxRateAtIssue khi xuất lại để không thay số tiền đã chốt.” |
| **Nguyên nhân** | “Fix strange bug.” | “Không retry yêu cầu này bằng ID mới: gateway có thể xử lý lặp.” |
| **Điều kiện hiệu lực** | “Không bao giờ xóa.” | “Chỉ bỏ nhánh legacy sau khi toàn bộ bản ghi v1 đã migrate.” |
| **Nguồn kiểm chứng** | “Theo yêu cầu.” | “Theo hợp đồng v2 của adapter; test contract kiểm tra trường này.” |
| **Phạm vi thay đổi** | “Do not touch!” | “Đổi thứ tự phát event phải cập nhật bảo đảm transaction/outbox.” |
| **Tính cụ thể** | “For performance.” | “Duy trì batching vì upstream giới hạn 200 record/request.” |

Các ví dụ trong cột “tốt hơn” vẫn cần được **xác nhận trong dự án thực tế**. Câu rõ ràng nhưng bịa ra vẫn là comment xấu.

### 9.1. Đặt comment gần quyết định mà nó bảo vệ

Nếu lý do liên quan đến việc dùng snapshot thay vì cấu hình hiện tại, đặt ngay cạnh phép chọn nguồn giá trị. Nếu lý do liên quan đến **hợp đồng công khai**, đặt tại API hoặc tài liệu phù hợp. Nếu là đánh đổi kiến trúc ảnh hưởng nhiều thành phần, ghi quyết định ở tài liệu có thể tra cứu và dùng comment ngắn dẫn chiếu.

Tránh đặt lý do chỉ ở một vị trí xa khiến khi người khác sửa logic họ không nhìn thấy cảnh báo. Nhưng cũng tránh sao chép nguyên văn một comment dài qua hàng chục file — đây là một dạng tri thức bị phân tán có thể lỗi thời.

### 9.2. Viết về bất biến, không tường thuật từng bước

Ví dụ với idempotency:

~~~typescript
// Khóa idempotency gắn với yêu cầu gốc, không gắn với mỗi lần retry.
// Nếu tạo khóa mới khi retry, gateway có thể coi đó là giao dịch khác.
const key = paymentRequest.idempotencyKey;
~~~

Comment làm rõ mối quan hệ cần giữ. Thực thi đúng vẫn phải có kiểm soát tại gateway/hệ thống, timeout, retry và xử lý các trạng thái chưa biết. Không nên dùng comment để tuyên bố an toàn thanh toán khi chưa có test hoặc contract xác nhận.

### 9.3. Tránh ghi tri thức có thời hạn như chân lý vĩnh viễn

Một câu như **“API X luôn giới hạn 100 record”** có thể sai sau khi nhà cung cấp thay hợp đồng. Nên ghi phiên bản, ngày hoặc nguồn khi chúng thực sự cần để hiểu quyết định, và có test hợp đồng hay kiểm tra định kỳ nếu mức rủi ro đòi hỏi.

Nếu comment nói về **lựa chọn tạm thời**, mô tả điều kiện cần để xóa/chuyển đổi, không chỉ thêm TODO vô thời hạn.

## 10. Bình luận phải được xem như dữ liệu có thể sai

Với một pull request, comment có thể:

- **Cũ hơn mã:** logic đã đổi nhưng lời giải thích chưa cập nhật.
- **Cũ hơn yêu cầu:** policy có hiệu lực mới nhưng comment vẫn ghi mức cũ.
- **Đúng ở một môi trường, sai ở nơi khác:** có khác biệt thị trường, phiên bản hợp đồng, múi giờ hoặc cấu hình.
- **Đúng mục tiêu nhưng sai cơ chế:** comment nói “bảo đảm một lần” trong khi code chỉ gửi event theo thứ tự, không có idempotency.
- **Bảo vệ nhầm lỗi:** comment “đừng sửa” tồn tại vì test thiếu hoặc workaround chưa được kiểm chứng.
- **Không còn nguồn kiểm chứng:** issue hoặc tài liệu bị xóa, người viết không còn trong nhóm.

Đừng tự động xóa comment bị nghi là sai và cũng đừng tự động sửa mã cho khớp comment. Hãy kiểm tra **nguồn có thẩm quyền và hành vi yêu cầu**. Trong hệ thống nội bộ, ưu tiên test, ADR, hợp đồng tích hợp, lịch sử PR và người sở hữu nghiệp vụ; nếu nguồn chưa đủ, nêu rõ giả thuyết và rủi ro thay vì khẳng định.

### 10.1. “Comment nói một đằng, code làm một nẻo”: ba khả năng

Với **// threshold 500000** cạnh **>= 600000**, có ít nhất ba khả năng:

1. **Code đúng, comment cũ:** chỉ cần sửa/bỏ comment và giữ test đúng.
2. **Comment đúng, code lỗi:** cần sửa bug, test ngưỡng và xem dữ liệu đã bị ảnh hưởng.
3. **Cả hai đều thiếu bối cảnh:** chính sách khác theo thị trường/thời điểm, cần mô hình hóa quy tắc đúng rồi cập nhật hai bên.

Việc “đồng bộ comment với code” chỉ xử lý khả năng thứ nhất. Nó không tự đảm bảo đáp ứng yêu cầu.

### 10.2. Có nên đo chất lượng code bằng tỷ lệ comment?

Không nên dùng **comment-to-code ratio** như mục tiêu chất lượng đơn lẻ:

- Tỷ lệ cao có thể là tài liệu API và giải thích thuật toán quan trọng; cũng có thể là hàng trăm comment tường thuật vô nghĩa.
- Tỷ lệ thấp có thể là code tự mô tả rõ, nhưng cũng có thể là thiết kế thiếu lý do và hợp đồng quan trọng.
- Tăng comment không bảo đảm **cohesion**, giảm **coupling** hay tăng test.
- Xóa comment không tự sửa **Long Method**, **Duplicate Code** hoặc sai chính sách.

Một phép đánh giá thiết thực hơn là: **Khi sửa một yêu cầu thực tế, người bảo trì có tìm đúng nơi quyết định, hiểu ràng buộc và kiểm chứng thay đổi mà không phải đoán không?**

## 11. Những tình huống code review cần phân biệt tinh tế

### Tình huống A — Comment dài mô tả một hàm dài

Một hàm **checkout()** dài vài trăm dòng có các đoạn:

~~~typescript
// Check inventory
// Calculate discount
// Charge payment
// Send email
~~~

**Chẩn đoán:** comment giúp phân đoạn nhưng không giải quyết việc trộn nghiệp vụ và I/O. Cần xác minh những bước nào có thể tách thành hàm thuần, phần nào là điều phối, transaction và ràng buộc retry. **Extract Method** theo tên rõ có thể giúp đọc; không được di chuyển tác dụng phụ để giảm độ lồng mà làm hỏng hành vi.

### Tình huống B — Comment giải thích một số “magic”

~~~typescript
// 86400000 là số mili giây của một ngày.
expiresAt = createdAt + 86_400_000;
~~~

**Chẩn đoán:** comment giải thích phép đổi đơn vị nhưng chưa giải thích **yêu cầu là 24 giờ trôi qua hay một ngày theo lịch địa phương**. Nếu mục tiêu là TTL 24 giờ, tên **EXPIRATION_TTL_MS** có thể đủ và comment thừa. Nếu mục tiêu là ngày theo lịch, phép cộng mili giây có thể sai qua chuyển giờ mùa hè; cần mô hình hóa thời gian đúng nghĩa. Đổi tên hằng không sửa được sai nghiệp vụ.

### Tình huống C — Workaround cho một lỗi API cũ

~~~typescript
// Giữ bước loại bỏ bản ghi trùng để tránh xử lý lại webhook
// từ phiên bản tích hợp cũ; xem test giao dịch nhận lặp.
deduplicateByEventId(events);
~~~

**Chẩn đoán:** đây là comment về **lý do** và một điều kiện hệ thống quan trọng; không xóa chỉ vì hàm **deduplicateByEventId** đã mô tả thao tác. Tuy vậy, phải kiểm tra cơ chế dedup có đủ trong điều kiện đồng thời và thời hạn lưu khóa; một comment không chứng minh idempotency.

### Tình huống D — Comment giải thích quyết định đang bị lặp

Controller, job và UI đều có **// Khách VIP được giảm 10%** và tự tính tỷ lệ. Khi chính sách đổi, nhóm phải sửa cả ba nơi.

**Chẩn đoán:** vấn đề không nằm chủ yếu ở comment; đây có thể là **Duplicate Code** và **Shotgun Surgery** do cùng chính sách được biểu diễn nhiều lần. Sau khi xác minh ba nơi dùng cùng hợp đồng VIP, nên tập trung quyết định và để những thành phần khác dùng kết quả, thay vì chỉ thay comment thành constant chung.

### Tình huống E — Một thuật toán có comment về invariant

Một bộ phân tích cú pháp có nhiều nhánh, với comment giải thích:

> Tại đầu mỗi vòng lặp, con trỏ đang ở ký tự chưa được tiêu thụ đầu tiên.

**Chẩn đoán:** đây là **bất biến của thuật toán** có thể rất hữu ích, dù nó nói về cách hoạt động. Chỉ nên thay đổi khi chứng minh được comment sai hoặc có cấu trúc khác biểu diễn invariant rõ hơn; không xóa theo quy tắc “comment about how is bad”.

### Tình huống F — Comment nhắc đến rủi ro pháp lý không có nguồn

~~~typescript
// Luật bắt buộc giữ mọi hóa đơn 10 năm.
archive(invoice);
~~~

**Chẩn đoán:** ràng buộc pháp lý cần được xác minh theo quốc gia, loại chứng từ, thời kỳ hiệu lực và chính sách của tổ chức. Không nên biến một nhận định thiếu nguồn thành yêu cầu kỹ thuật. Có thể giữ một ghi chú tạm về **việc cần xác minh** nhưng không được khẳng định tính đúng đắn hay xóa dữ liệu theo suy đoán.

## 12. Bài tập tự kiểm tra

### Bài 1 — Bình luận nào chỉ nói lại mã?

~~~typescript
// Cộng 1 vào số lần thử.
attempts++;

// Không dùng thuế suất mới khi phát hành lại vì hóa đơn phải giữ tổng cũ.
const taxVnd = Math.floor(subtotalVnd * taxRateAtIssue);
~~~

**Câu hỏi:** Bình luận nào có giá trị về ý định? Cần làm gì với bình luận còn lại?

**Gợi ý:** Comment thứ nhất chỉ tường thuật **attempts++** và thường có thể xóa. Comment thứ hai nêu lý do dùng snapshot; giữ nếu yêu cầu được xác minh, đồng thời bảo vệ hành vi bằng test và dữ liệu đã chốt.

### Bài 2 — Comment mâu thuẫn với code

Hàm kiểm tra ngưỡng **>= 600_000**, comment vẫn ghi **500.000**.

**Câu hỏi:** Có nên đổi code về 500.000 ngay để khớp comment không?

**Gợi ý:** Không. Cần kiểm tra yêu cầu, test tại ngưỡng, lịch sử thay đổi và người sở hữu chính sách. Có thể code đúng hoặc comment đúng hoặc cả hai thiếu bối cảnh. Chỉ sửa theo hành vi đã xác nhận.

### Bài 3 — Xóa comment có giải quyết Long Method?

Một method có 200 dòng với 12 comment phân đoạn: **// validate**, **// calculate**, **// save**...

**Câu hỏi:** Xóa 12 comment có cải thiện thiết kế không?

**Gợi ý:** Không đủ. Nếu method trộn nhiều trách nhiệm, cần tìm nơi sở hữu quy tắc, ranh giới I/O và khả năng test; có thể **Extract Method**, đổi tên hoặc tách trách nhiệm khi có bằng chứng. Nhưng cũng không nên tách một thuật toán thống nhất thành hàng chục lớp nhỏ chỉ để giảm LOC.

### Bài 4 — “Không đổi thứ tự” có phải bình luận tốt?

~~~typescript
// DO NOT REORDER!
await saveOrder();
await publishEvent();
~~~

**Câu hỏi:** Bình luận này thiếu gì và nên xử lý ra sao?

**Gợi ý:** Thiếu ràng buộc cụ thể, hậu quả và nguồn kiểm chứng. Cần hiểu liệu subscriber có đọc state ngay không, rủi ro lỗi một phần, outbox/transaction và test tương ứng. Sau đó viết comment lý do ngắn gọn nếu còn cần, đồng thời đảm bảo thiết kế đủ tin cậy.

### Bài 5 — Comment về một phép bit

Một hàm decoder có **value & 0xff** và comment giải thích trường byte trong giao thức.

**Câu hỏi:** Xóa bình luận vì nó mô tả “how” có đúng không?

**Gợi ý:** Không nhất thiết. Bình luận về biểu diễn nhị phân, field protocol hoặc invariant giúp người đọc hiểu điều khó suy ra từ tên. Xác minh chuẩn và viết gọn; ưu tiên tên rõ khi có thể nhưng đừng loại bỏ thông tin hợp đồng quan trọng.

### Bài 6 — Nhiều comment giống nhau

Ba service có cùng comment **// VIP discount = 10%**, nhưng một service dùng **0.1**, hai service dùng **0.08**.

**Câu hỏi:** Vấn đề cần điều tra đầu tiên là gì?

**Gợi ý:** Khả năng cùng quy tắc bị duy trì phân tán và lệch nhau. Phải xác nhận các service có thực sự cùng chính sách VIP, thị trường và thời điểm hiệu lực không. Nếu cùng một quyết định, tập trung policy và test; không chỉ sửa comment cho khớp từng con số.

### Bài 7 — TODO có nghĩa khi nào?

So sánh **// TODO fix legacy someday** với comment nêu rõ branch còn cần cho schema v1, mã issue, điều kiện dữ liệu cũ đã được migration và test cần cập nhật.

**Câu hỏi:** Comment nào có thể hành động được?

**Gợi ý:** Comment thứ hai chỉ rõ lý do, phạm vi và điều kiện kết thúc, nhưng vẫn phải xác minh issue/sơ đồ dữ liệu. TODO mơ hồ thường nên được làm rõ thành nhiệm vụ có chủ hoặc bỏ nếu không còn mục đích.

### Bài 8 — Xóa bình luận bảo mật

Một developer thấy comment cảnh báo không log token nên xóa vì “mã đã có tên **safeLogger**”.

**Câu hỏi:** Có đủ cơ sở chưa?

**Gợi ý:** Tên hàm không chứng minh dữ liệu nhạy cảm không bị ghi. Cần xem implementation, ranh giới dữ liệu, test và cơ chế lọc. Nếu comment còn diễn đạt threat model cần thiết, có thể giữ ở điểm phù hợp; không dùng comment thay cho biện pháp kỹ thuật.

### Bài 9 — Comment và test cùng khẳng định một quy tắc cũ

Chính sách hoàn tiền đã được chủ sản phẩm xác nhận đổi từ 24 giờ xuống 12 giờ, nhưng mã, comment và test vẫn dùng 24 giờ.

**Câu hỏi:** Có nên giữ hành vi cũ vì test xanh không?

**Gợi ý:** Không. Test bảo vệ hành vi cũ nhưng không quyết định yêu cầu mới. Cần cập nhật đặc tả, code, test và comment theo chính sách mới, đồng thời kiểm tra thời điểm hiệu lực, giao dịch lịch sử và các kênh sử dụng quyết định.

## 13. Mẫu ghi chú chẩn đoán comment trong code review

| Trường | Câu hỏi cần trả lời |
| --- | --- |
| **Comment hiện tại** | Nguyên văn comment đang giải thích điều gì? |
| **Hành vi quan sát** | Mã bên dưới làm gì và có tác dụng phụ nào? |
| **Loại thông tin** | Tường thuật hiển nhiên, lý do, hợp đồng, thuật toán, cảnh báo hay TODO? |
| **Thông tin thiếu nếu xóa** | Tên/kiểu/test đã đủ làm rõ chưa? Có bất biến hoặc ràng buộc nào sẽ mất? |
| **Nguồn kiểm chứng** | Requirement, ADR, test, PR cũ, sự cố, chủ sở hữu chính sách hay hợp đồng đối tác? |
| **Dấu hiệu code smell** | Có Long Method, Large Class, Duplicate Code, Feature Envy hoặc Shotgun Surgery cần điều tra không? |
| **Giả thuyết thay thế** | Comment có thể sai/cũ, hoặc mã có thể đúng nhưng thiếu lý do? |
| **Thay đổi tối thiểu** | Xóa comment thừa, đặt tên, Extract Method, bổ sung test, cập nhật tài liệu hoặc tách trách nhiệm? |
| **Bảo vệ hành vi** | Test nào cần để giữ thứ tự, điều kiện biên, dữ liệu lịch sử, retry và tương thích? |
| **Tiêu chí thành công** | Người đọc hiểu **ý định** và **hành vi** chính xác hơn; giảm chỗ phải đoán và rủi ro thay đổi. |

## Ghi nhớ

- **Bình luận chỉ đọc lại code** thường tạo thêm một bản mô tả dễ lỗi thời. Ưu tiên tên, kiểu và cấu trúc rõ thay vì tường thuật từng dòng.
- **Bình luận về lý do** hữu ích khi giải thích lựa chọn không hiển nhiên, bất biến, giới hạn, ngoại lệ tương thích, đánh đổi hoặc quyết định có nguồn.
- **“Chỉ viết why” không phải lệnh cấm**: tài liệu API, invariant thuật toán, chú thích giao thức, giấy phép và cảnh báo thực sự có thể rất cần.
- **Comment có thể che code smell**, nhưng bản thân comment không chứng minh phải Extract Class hoặc Extract Method. Phải xác minh trách nhiệm, ngữ cảnh, lịch sử thay đổi và test.
- **Comment có thể sai**. Khi văn bản mâu thuẫn với mã, đừng tự chọn một bên; đối chiếu yêu cầu và nguồn có thẩm quyền.
- **Refactoring tốt giữ hành vi và làm ý định dễ hiểu hơn**. Test bảo vệ kết quả; comment bảo tồn lý do đã được xác nhận; thiết kế hạn chế những đường sử dụng sai.

Khi gặp một bình luận, hãy tự hỏi: **“Nếu bỏ câu này, người đọc có mất một lý do, ràng buộc hoặc hợp đồng quan trọng không?”** Nếu không, có thể để mã tự diễn đạt. Nếu có, hãy **xác minh điều được nói**, viết nó đúng vị trí và bảo vệ hành vi liên quan bằng test hoặc ranh giới thiết kế phù hợp.
