# Đặt tên theo ý định nghiệp vụ thay vì chỉ mô tả thao tác kỹ thuật

Trong một hệ thống đặt hàng, hai phương thức **processData** và **checkValue** có thể chạy đúng, được kiểm thử và đáp ứng tất cả yêu cầu hiện tại. Tuy nhiên, người bảo trì vẫn phải đọc toàn bộ phần thân để biết: dữ liệu nào được xử lý, giá trị nào được kiểm tra và **vì sao** việc kiểm tra ấy quan trọng. Nếu phương thức thực chất dùng để quyết định đơn hàng có được miễn phí vận chuyển hay không, tên **isEligibleForFreeShipping** thường truyền đạt nhiều ý nghĩa hơn **checkValue**.

Đặt tên là một phần của thiết kế. Tên giúp người đọc suy ra **trách nhiệm**, **ý định nghiệp vụ**, **điều kiện đúng/sai** và **hành vi được hứa hẹn**. Một tên tốt không thể cứu một cấu trúc sai trách nhiệm, nhưng một tên mơ hồ thường che khuất ranh giới giữa chính sách nghiệp vụ, điều phối và thao tác kỹ thuật. Vì thế, học cách đặt tên cũng là học cách đọc những dấu hiệu như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery một cách có căn cứ.

Bài học thuộc chương **Tên gọi và ý định** tập trung vào việc chọn tên theo hành vi và ngữ cảnh thật, kiểm chứng với yêu cầu, test và lịch sử thay đổi, rồi mới quyết định có cần Rename, Extract Function, Move Method hay Extract Class.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận ra tên chỉ kể thao tác kỹ thuật nhưng không thể hiện mục đích của mã.
- Viết tên biến, hàm, lớp và API phản ánh đúng khái niệm, điều kiện và kết quả nghiệp vụ.
- Phân biệt tên của **truy vấn không gây tác dụng phụ** với tên của **lệnh thay đổi trạng thái**.
- Phát hiện tình huống đổi tên đơn thuần che giấu trách nhiệm sai chỗ hoặc hành vi không nhất quán.
- Đổi tên an toàn dựa trên hợp đồng, ví dụ phản chứng, kiểm thử và phạm vi tương thích.

## 1. Tên kỹ thuật trả lời “làm thế nào”; tên theo ý định trả lời “để làm gì”

Tên có thể mô tả một thao tác đúng nhưng chưa cho thấy mục tiêu. Chẳng hạn, **setValue** cho biết chương trình đang gán một giá trị; nó không cho biết đây là việc **áp dụng ưu đãi**, **khóa tài khoản** hay **xác nhận đơn hàng**. Hai thao tác đều là phép gán nhưng có hậu quả nghiệp vụ và điều kiện cho phép hoàn toàn khác nhau.

| Tên chỉ thiên về thao tác | Điều còn chưa rõ | Tên theo ý định, nếu đúng với hành vi |
| --- | --- | --- |
| **checkOrder** | Kiểm tra gì, trả kết quả hay ném lỗi? | **isEligibleForCancellation** nếu chỉ trả lời điều kiện hủy đơn. |
| **updateStatus** | Trạng thái nào, trong hoàn cảnh nào? | **markOrderAsDispatched** nếu ghi nhận việc đơn đã bàn giao vận chuyển. |
| **processPayment** | Ủy quyền, thu tiền, hoàn tiền hay đối soát? | **authorizePayment**, **capturePayment** hoặc **refundPayment** theo thao tác thật. |
| **handleUser** | Xử lý điều gì về người dùng? | **suspendAccountForPolicyViolation** nếu thực sự đình chỉ tài khoản do vi phạm. |
| **calculate** | Tính đại lượng nào, theo quy tắc gì? | **calculateRefundableAmount** nếu trả về số tiền còn có thể hoàn. |
| **flag** | Cờ thể hiện điều kiện nào? | **hasExceededLoginAttemptLimit** nếu biểu diễn việc vượt giới hạn đăng nhập. |
| **data** | Dữ liệu thuộc khái niệm nào? | **shippingAddress**, **outstandingBalanceCents**, **refundDecision** theo vai trò. |

Đây là **ví dụ tên ứng viên**, không phải bảng thay thế máy móc. Một hàm **checkOrder** có thể đang kiểm tra nhiều bất biến và ném lỗi; đổi thẳng thành **isEligibleForCancellation** sẽ gây hiểu lầm nếu thực chất không trả về boolean. Muốn chọn tên, phải đọc hành vi và xác minh yêu cầu.

### 1.1. Đặt tên theo ý định không có nghĩa cấm tên kỹ thuật

Ở đúng tầng kỹ thuật, các tên **serialize**, **parseJson**, **save**, **decodeUtf8**, **mapToDto** hay **retryRequest** là chính xác vì trách nhiệm của chúng chính là thao tác đó. Một repository có **saveOrder** là dễ hiểu; một domain policy có **saveOrder** dù chỉ tính quyền được hủy đơn mới là đáng nghi.

Nguyên tắc hữu ích là: **tên nên bộc lộ lý do tồn tại của thành phần ở mức trừu tượng mà thành phần chịu trách nhiệm**.

- Tầng nghiệp vụ: tên gần hành vi và chính sách như **approveRefund**, **calculateLateFee**, **isEligibleForFreeDomesticShipping**.
- Tầng ứng dụng/điều phối: tên gần ca sử dụng như **confirmOrder**, **issueRefund**, **registerCustomer**.
- Tầng tích hợp/hạ tầng: tên gần hợp đồng kỹ thuật như **loadPaymentById**, **publishOrderConfirmedEvent**, **serializeInvoiceToCsv**.
- Bên trong một thuật toán: tên kỹ thuật như **currentIndex**, **visitedNodes**, **bufferOffset** hoàn toàn có thể chính xác.

Lỗi không nằm ở việc dùng từ “xử lý” hay “cập nhật” trong mọi trường hợp; lỗi xuất hiện khi tên quá chung khiến người đọc không biết **trách nhiệm cụ thể** hoặc tên hứa một hành vi khác với điều mã thật sự làm.

## 2. Tên là lời hứa về hành vi, không chỉ là nhãn

Người gọi thường đọc **tên + tham số + kiểu trả về**, ít khi mở phần thân từng hàm. Vì thế, tên cần tạo kỳ vọng đúng về bốn khía cạnh:

1. **Mục đích:** Hàm giải quyết câu hỏi hoặc nghiệp vụ nào?
2. **Kết quả:** Hàm trả về điều gì, hay thay đổi trạng thái nào?
3. **Tác dụng phụ:** Hàm chỉ đọc hay còn lưu dữ liệu, gửi sự kiện, gọi dịch vụ ngoài?
4. **Điều kiện:** Hành vi xảy ra vô điều kiện hay chỉ khi thỏa một chính sách?

| Tên | Kỳ vọng hợp lý của người đọc | Điều cần tránh |
| --- | --- | --- |
| **isPaymentRefundable(payment)** | Trả về boolean thể hiện một điều kiện; không thay đổi payment. | Tự gửi yêu cầu hoàn tiền hoặc ghi database. |
| **calculateRefundableAmount(payment)** | Tính và trả về một số tiền theo quy tắc hiện hành. | Âm thầm cập nhật số dư hoàn tiền. |
| **assertCanCancelOrder(order)** | Kết thúc bình thường nếu hợp lệ; báo lỗi nếu không hợp lệ. | Trả về boolean mà người gọi tưởng có thể bỏ qua. |
| **reserveInventory(order)** | Thực hiện thao tác giữ tồn kho, có thể thất bại. | Chỉ kiểm tra xem còn hàng rồi không giữ gì. |
| **publishOrderConfirmedEvent(order)** | Phát một sự kiện theo hợp đồng đã định. | Tự thay đổi trạng thái đơn trong lúc gọi mà không được nêu trong hợp đồng. |
| **getOrderById(id)** | Lấy thông tin đơn hàng. | Tự xác nhận đơn hàng trong quá trình đọc. |

Các quy ước như **is**, **has**, **can**, **should**, **calculate**, **ensure**, **reserve**, **approve** chỉ hữu ích nếu hành vi tuân theo kỳ vọng. **shouldRetryPayment** thường nói về *quyết định có thử lại hay không*, trong khi **retryPayment** là *hành động thực hiện thử lại*. Việc gắn tiền tố **is** vào một hàm có tác dụng phụ không làm nó trở thành truy vấn an toàn.

Tính chính xác còn nằm trong danh từ: **totalCents** khác **totalDollars**; **paidAt** khác **createdAt**; **eligibleForRefund** khác **refundCompleted**. Một số tên tưởng gần nghĩa nhưng khác giai đoạn, đơn vị hoặc điều kiện nghiệp vụ. Việc ghi đơn vị vào tên khi kiểu dữ liệu chưa biểu diễn được đơn vị giúp tránh lỗi tiền tệ và thời gian.

## 3. Ví dụ xuyên suốt: từ processData đến chính sách miễn phí vận chuyển

Giả sử có yêu cầu nghiệp vụ sau:

> Đơn giao **trong Việt Nam** được miễn phí vận chuyển nếu tổng tiền hàng trước phí vận chuyển đạt **500.000 đồng**, hoặc khách hàng thuộc hạng **GOLD**. Đơn giao ngoài Việt Nam không được áp dụng chính sách này.

Trong ví dụ, tiền được biểu diễn bằng **VND nguyên** và ngưỡng **500_000** là tiền hàng trước phí vận chuyển. Giả sử **subtotalVnd** luôn là giá trị đã được kiểm tra hợp lệ bởi thành phần tạo đơn; phạm vi minh họa ở đây là cách đặt tên và tách trách nhiệm.

### 3.1. Mã chạy được nhưng khó đọc ý định

~~~typescript
type Order = {
  destinationCountryCode: string;
  subtotalVnd: number;
  customerTier: "STANDARD" | "GOLD";
  shippingFeeVnd: number;
};

function processData(o: Order): void {
  const a = o.destinationCountryCode === "VN";
  const b = o.subtotalVnd >= 500_000;
  const c = o.customerTier === "GOLD";

  if (a && (b || c)) {
    o.shippingFeeVnd = 0;
  }
}
~~~

**processData** cho người đọc rất ít thông tin. **a**, **b**, **c** che khuất cả chính sách lẫn quan hệ giữa điều kiện. Người bảo trì muốn đổi ngưỡng phải suy luận lại ý nghĩa phép so sánh.

Đổi hàm này thành **isEligibleForFreeDomesticShipping** ngay sẽ **sai**, vì hàm không trả về boolean và còn **thay đổi shippingFeeVnd**. Tên theo ý định không được phép nói dối về hành vi chỉ để nghe có vẻ “đúng domain”.

### 3.2. Đặt tên cho điều kiện nghiệp vụ trước

Có thể bắt đầu bằng cách diễn đạt mỗi phần của điều kiện:

~~~typescript
function isDomesticDelivery(order: Order): boolean {
  return order.destinationCountryCode === "VN";
}

function meetsFreeShippingThreshold(order: Order): boolean {
  return order.subtotalVnd >= 500_000;
}

function hasGoldShippingBenefit(order: Order): boolean {
  return order.customerTier === "GOLD";
}

function isEligibleForFreeDomesticShipping(order: Order): boolean {
  return isDomesticDelivery(order)
    && (
      meetsFreeShippingThreshold(order)
      || hasGoldShippingBenefit(order)
    );
}
~~~

Từ đó, quy tắc đọc gần giống lời mô tả nghiệp vụ: **đơn giao nội địa** và (**đạt ngưỡng miễn phí** hoặc **có quyền lợi GOLD**). Các tên **meetsFreeShippingThreshold** và **hasGoldShippingBenefit** chưa phải chân lý vĩnh viễn; chúng cần đồng nhất với thuật ngữ và đặc tả của sản phẩm.

Để hạn chế số “ma thuật”, có thể đặt tên cho ngưỡng ở nơi sở hữu chính sách:

~~~typescript
const FREE_DOMESTIC_SHIPPING_THRESHOLD_VND = 500_000;
~~~

Khi dùng hằng số ấy trong **meetsFreeShippingThreshold**, nguồn quy tắc rõ hơn. Nhưng không phải cứ trùng giá trị **500_000** ở mọi nghiệp vụ thì phải dùng chung một hằng số: hai chính sách có thể trùng ngưỡng hôm nay nhưng có ngày hiệu lực và người quản lý riêng.

### 3.3. Tách câu hỏi “có đủ điều kiện?” khỏi lệnh “áp dụng ưu đãi”

Nếu phần còn lại của hệ thống cần biết đơn có được miễn phí vận chuyển hay không mà **không muốn thay đổi đơn**, hãy để truy vấn thuần trả về boolean và giao thao tác cập nhật cho hàm khác:

~~~typescript
function waiveShippingFee(order: Order): void {
  order.shippingFeeVnd = 0;
}

function applyDomesticShippingBenefit(order: Order): void {
  if (isEligibleForFreeDomesticShipping(order)) {
    waiveShippingFee(order);
  }
}
~~~

Trong ví dụ, **waiveShippingFee** thực hiện thay đổi, **isEligibleForFreeDomesticShipping** trả lời câu hỏi, còn **applyDomesticShippingBenefit** điều phối chúng. Cách đặt tên phản ánh rõ khác biệt giữa *quyết định* và *tác động*.

Đây vẫn chỉ là ví dụ thao tác trên đối tượng trong bộ nhớ. Trong hệ thống thật, chính sách hoàn phí vận chuyển có thể cần tính lại báo giá, lưu dữ liệu, phát sự kiện hoặc giữ tính nhất quán với hợp đồng vận chuyển. Khi đó, tên và điểm sở hữu mỗi thao tác phải thể hiện đúng nghĩa vụ thật; không được âm thầm thêm tác dụng phụ vào hàm **isEligible...**.

### 3.4. Bằng chứng nào chứng minh tên mới đúng?

Bản thân đoạn code chỉ chứng minh **điều kiện hiện có**, không chứng minh điều kiện ấy là quy tắc đúng. Cần đối chiếu đặc tả, ví dụ nghiệp vụ và test biên:

| Đơn hàng | Phí vận chuyển miễn? | Ý nghĩa được bảo vệ |
| --- | --- | --- |
| Giao tại Việt Nam, STANDARD, 499.999 VND | Không | Chưa đạt ngưỡng, không có quyền lợi GOLD. |
| Giao tại Việt Nam, STANDARD, 500.000 VND | Có | Tại ngưỡng biên, đã đủ điều kiện. |
| Giao tại Việt Nam, GOLD, 100.000 VND | Có | GOLD được ưu đãi không phụ thuộc ngưỡng. |
| Giao ngoài Việt Nam, GOLD, 900.000 VND | Không | Chính sách chỉ áp dụng giao nội địa. |

Nếu nghiệp vụ thực tế nói “GOLD được miễn phí cả quốc tế”, tên **FreeDomesticShipping** và điều kiện hiện tại đều cần xem lại. Đừng sửa tên để che một bất đồng giữa mã và yêu cầu.

## 4. Đặt tên cho từng loại thành phần

### 4.1. Biến: phản ánh vai trò, điều kiện và đơn vị

~~~typescript
// Khó xác định ý nghĩa và đơn vị.
const n = 500_000;
const result = amount - discount;

// Thể hiện ý định của dữ liệu.
const freeShippingThresholdVnd = 500_000;
const payableSubtotalVnd = subtotalVnd - discountVnd;
~~~

**result** không phải lúc nào cũng sai: trong một hàm ba dòng, vai trò của nó có thể rõ ngay. Nhưng trong hàm dài hoặc khi có nhiều loại tổng tiền, danh từ cụ thể sẽ giảm công suy luận. Tên **amount** cần rõ là số tiền *gốc*, *còn lại*, *đã thanh toán* hay *được hoàn* nếu những khái niệm đó cùng tồn tại.

Tên boolean nên trả lời một câu hỏi:

~~~typescript
const isOrderCancelled = order.status === "CANCELLED";
const hasUnpaidBalance = order.outstandingBalanceVnd > 0;
const shouldNotifyCustomer = notificationPolicy.allowsEmail(order);
~~~

Tránh tên phủ định kép như **isNotIneligible** hoặc cờ mơ hồ như **ok**, **flag**, **active** khi hệ thống có nhiều khái niệm “đang hoạt động”.

### 4.2. Hàm: dùng động từ cho hành động, câu hỏi cho truy vấn

Tên **approveRefund** và **isRefundAllowed** khác nhau về hợp đồng. Hàm đầu thể hiện **hành động phê duyệt**; hàm sau thể hiện **đánh giá điều kiện**. Nếu **approveRefund** chỉ trả về boolean mà không phê duyệt gì, tên đang gây hiểu nhầm.

| Trường hợp | Tên có thể phù hợp | Lưu ý |
| --- | --- | --- |
| Trả về số tiền có thể hoàn | **calculateRefundableAmount** | Cần thể hiện rõ đơn vị tiền hoặc kiểu tiền. |
| Kiểm tra điều kiện hủy đơn, không thay đổi dữ liệu | **canCancelOrder** | Kỳ vọng một kết quả boolean hoặc decision có giải thích. |
| Không hợp lệ thì ném lỗi | **assertOrderCanBeCancelled** | Người gọi phải biết có thể có ngoại lệ. |
| Đánh dấu đơn đã giao cho hãng vận chuyển | **markOrderAsHandedToCarrier** | Không nên dùng nếu mới gửi lệnh nhưng chưa xác nhận thành công. |
| Bắt đầu yêu cầu hoàn tiền với nhà cung cấp | **requestRefund** | Không hứa hoàn tiền đã hoàn thành khi chỉ yêu cầu. |
| Ghi nhận nhà cung cấp đã xác nhận hoàn tiền | **recordRefundCompleted** | Phân biệt trạng thái hoàn tất với trạng thái yêu cầu. |

Một tên cụ thể giúp phân biệt *bắt đầu tác vụ*, *chấp nhận yêu cầu* và *hoàn thành tác vụ*. Đây là điểm rất quan trọng trong hệ thống bất đồng bộ.

### 4.3. Lớp/module: thể hiện trách nhiệm ổn định

Tên chung chung như **OrderManager**, **BusinessHelper** hay **CommonUtils** thường đáng xem xét khi bên trong chứa nhiều chính sách không liên quan. Một lớp phụ trách chính sách tính phí vận chuyển có thể đặt tên **ShippingFeePolicy**; thành phần điều phối xác nhận đơn có thể là **OrderConfirmationService**; thành phần truy cập lưu trữ là **OrderRepository**.

Tuy nhiên, đổi **OrderManager** thành **OrderConfirmationService** không làm lớp trở thành một trách nhiệm nếu nó vẫn đồng thời xử lý đăng nhập, xuất báo cáo và gửi email. Tên mới chỉ tốt khi khớp phạm vi công việc thực tế.

### 4.4. API, sự kiện và trạng thái: tên là hợp đồng liên hệ nhiều bên

Các tên **OrderConfirmed**, **PaymentAuthorized**, **RefundRequested**, **RefundCompleted** phản ánh **những sự kiện khác nhau**. Gộp tất cả thành **OrderUpdated** hoặc **PaymentChanged** làm các consumer phải đoán mục đích và thời điểm.

Khi API công khai dùng tên trường **isPaid**, cần xác định đó là *đã ghi nhận thanh toán thành công* hay *đã bắt đầu một yêu cầu thanh toán*. Việc đổi tên hợp đồng công khai đòi hỏi cân nhắc tương thích, phiên bản và lộ trình chuyển đổi; một IDE Rename đơn thuần không cập nhật được mọi client nằm ngoài codebase.

## 5. Một chuỗi Long Method: tên bước tốt giúp lộ cấu trúc

Xét phương thức xác nhận đơn có nhiều bước: kiểm tra điều kiện, giữ hàng, ủy quyền thanh toán, ghi nhận trạng thái và phát sự kiện. Khi toàn bộ logic được viết trong **doEverything**, người đọc khó phân biệt *chính sách* với *điều phối*.

Một bản tách bước có thể trông như sau:

~~~typescript
async function confirmOrder(orderId: string): Promise<void> {
  const order = await orderRepository.load(orderId);

  assertOrderCanBeConfirmed(order);
  await inventoryGateway.reserveItemsForOrder(order);
  await paymentGateway.authorizePaymentForOrder(order);

  await orderRepository.recordConfirmation(orderId);
  await eventPublisher.publishOrderConfirmed(orderId);
}
~~~

**Ví dụ minh họa ý định, chưa phải mã giao dịch sẵn sàng sản xuất.** Trong sản phẩm thật, cần bảo đảm xử lý lỗi giữa giữ hàng và ủy quyền thanh toán, idempotency, tính nhất quán ghi nhận và khả năng phát sự kiện không bị mất. Việc đổi tên hoặc trích xuất hàm không tự giải quyết các ràng buộc này.

Điểm chính là các tên cho phép đọc luồng nghiệp vụ mà không cần mở ngay từng bước. Nhưng nếu **assertOrderCanBeConfirmed** vừa kiểm tra vừa lưu dữ liệu, tên **assert** đang giấu tác dụng phụ. Nếu **publishOrderConfirmed** chỉ ghi bản ghi sự kiện chờ phát, tên và hợp đồng cần làm rõ mức bảo đảm đã hứa.

Đặt tên theo ý định giúp ta *nhìn thấy* thiết kế; nó không thay thế kiểm chứng hành vi.

## 6. Tên mơ hồ có thể che giấu code smell nào?

| Dấu hiệu | Tên thường che vấn đề | Cách chẩn đoán |
| --- | --- | --- |
| **Long Method** | **process**, **execute**, **handleData**, **step1** | Phương thức gồm một quy trình thống nhất hay nhiều chính sách đổi vì lý do khác nhau? Các bước tách ra có tên nghiệp vụ rõ ràng không? |
| **Large Class** | **Manager**, **Helper**, **Utils**, **Core** | Có nhiều nhóm phương thức sở hữu những lý do thay đổi riêng không? Một tên trách nhiệm duy nhất có mô tả trung thực cả lớp không? |
| **Duplicate Code** | **calc1**, **calc2**, **commonMethod** | Hai đoạn đang nhân bản cùng một quy tắc hay hai chính sách độc lập tình cờ có cùng công thức? |
| **Feature Envy** | **getInfo**, **readFields**, **updateObject** | Hàm đang biểu diễn dữ liệu cho một adapter hay đang thực thi bất biến thuộc đối tượng khác? |
| **Shotgun Surgery** | **updateFlag**, **syncStatus**, **applyRule** rải nhiều nơi | Một thay đổi nghiệp vụ có buộc sửa cùng một quyết định ở nhiều tầng không? Có thành phần nào thực sự sở hữu quy tắc ấy không? |

**Đặt tên chính xác có thể giúp chẩn đoán**, chẳng hạn sau khi đổi **check** thành **isEligibleForCancellation** ở ba nơi, nhóm nhận ra cùng một chính sách đang bị sao chép. Nhưng cái tên mới **không tự hợp nhất chính sách**. Ngược lại, nếu hai điều kiện giống nhau thuộc hai hợp đồng khác nhau, tên **isEligibleForPartnerDiscount** và **isEligibleForLoyaltyDiscount** có thể chỉ ra rằng chúng nên được quản lý độc lập.

### 6.1. Chỉ trích xuất hàm khi tên thể hiện một khái niệm có thật

Một cách tách hàm máy móc:

~~~typescript
function step1(order: Order): boolean { /* ... */ return true; }
function step2(order: Order): void { /* ... */ }
~~~

Việc tạo thêm hàm chưa giúp ai hiểu “step1” quyết định điều gì. Hãy thử viết tên phản ánh nghiệp vụ trước. Nếu không thể đặt tên vì đoạn mã trộn nhiều trách nhiệm, đó có thể là tín hiệu cần **tách theo khái niệm**. Nếu không thể đặt tên vì chưa hiểu yêu cầu, hãy **điều tra** thay vì tự bịa một nhãn nghe hợp lý.

### 6.2. Rename không thay thế Move Method hoặc Extract Class

Nếu hàm **calculateLoyaltyPoints** nằm trong bộ xuất CSV, đổi tên không giải quyết việc **quy tắc điểm thưởng** đang nằm ở tầng trình bày. Khi đã xác nhận logic thuộc chính sách điểm thưởng, có thể chuyển nó về một thành phần sở hữu nghiệp vụ và để bộ xuất CSV chỉ gọi kết quả.

Ngược lại, **renderLoyaltyPointsAsCsv** đọc dữ liệu từ đối tượng điểm thưởng để định dạng đầu ra có thể là trách nhiệm chính đáng của bộ xuất CSV. Không nên chuyển nó vào domain model chỉ vì nhiều lần truy cập thuộc tính.

### 6.3. Tên chung không chứng minh phải dùng chung mã

Hai hàm có cùng biểu thức hiện tại:

~~~typescript
function isEligibleForLoyaltyDiscount(totalVnd: number): boolean {
  return totalVnd >= 1_000_000;
}

function isEligibleForPartnerDiscount(totalVnd: number): boolean {
  return totalVnd >= 1_000_000;
}
~~~

Nếu chính sách ưu đãi khách hàng thân thiết và ưu đãi đối tác thuộc hai hợp đồng độc lập, giữ hai tên nghiệp vụ riêng có thể là đúng. Việc trích xuất một **isEligibleForDiscount** dùng chung có nguy cơ khiến hai chính sách bị ràng buộc thay đổi cùng nhau.

Nếu tài liệu nghiệp vụ xác nhận chúng chia sẻ **một điều kiện duy nhất**, lịch sử cho thấy thường phải cập nhật đồng bộ và đã có lỗi bỏ sót, lúc ấy việc gom chính sách có cơ sở. **Tên thể hiện quyền sở hữu và lý do thay đổi**, không chỉ phản ánh sự giống nhau của cú pháp.

## 7. Từ vựng nghiệp vụ: thống nhất trước khi đặt tên

Một tên rõ với đội backend có thể mơ hồ với sản phẩm hoặc đội vận hành. Ví dụ, “complete order” có thể nghĩa là **đã thanh toán**, **đã bàn giao vận chuyển** hoặc **đã giao thành công**, tùy cách định nghĩa của sản phẩm.

Hãy tạo một từ vựng dùng chung tối thiểu cho vùng nghiệp vụ đang làm:

| Thuật ngữ | Định nghĩa cần xác nhận | Những tên dễ gây nhầm |
| --- | --- | --- |
| **OrderConfirmed** | Đơn đã qua điều kiện chấp nhận nào và được ghi nhận ở thời điểm nào? | “OrderCompleted” nếu hoàn thành thực ra là đã giao hàng. |
| **PaymentAuthorized** | Khoản tiền được đơn vị thanh toán chấp thuận ủy quyền, chưa chắc đã thu. | “PaymentPaid” nếu chưa capture hoặc ghi nhận thành công. |
| **RefundRequested** | Đã gửi yêu cầu hoàn; kết quả cuối chưa được xác nhận. | “RefundCompleted” khi mới bắt đầu xử lý. |
| **AvailableStock** | Số lượng có thể bán theo quy tắc giữ hàng. | “Stock” nếu bao gồm cả tồn kho đã được đặt giữ. |
| **FreeShippingEligibility** | Điều kiện được nhận miễn phí vận chuyển, theo khu vực nào? | “ShippingStatus” nếu chỉ là điều kiện ưu đãi, không phải trạng thái giao vận. |

Khi chưa có định nghĩa chính thức, tránh đoán tên rồi dùng nó để điều khiển refactoring lớn. Hỏi người sở hữu yêu cầu hoặc đọc đặc tả đáng tin; dùng các ví dụ chấp nhận để kiểm tra ranh giới nghĩa. Thuật ngữ có thể khác nhau giữa các ngữ cảnh nghiệp vụ, vì vậy **một từ giống nhau không bắt buộc có một kiểu hoặc một class toàn hệ thống**.

### 7.1. Chọn mức cụ thể vừa đủ

- **calculateTotal** có thể đủ rõ trong lớp **Invoice**, nhưng mơ hồ trong hệ thống đồng thời xử lý giỏ hàng, phí vận chuyển và hoàn tiền.
- **invoice.calculatePayableTotal()** thường rõ hơn **invoice.calculateTotalAmountAfterApplyingAllPossibleDiscountAndTaxes()** nếu các bước đã là bất biến của Invoice.
- **order.status** dễ đọc trong ngữ cảnh Order; **order.orderStatusValueField** là dài nhưng không thêm nghĩa.
- **createdAt** là tốt nếu đối tượng có một sự kiện tạo rõ ràng; khi cần phân biệt, dùng **requestedAt**, **authorizedAt**, **capturedAt**, **completedAt**.

Tên cần **đủ chính xác để không gây đoán sai**, đồng thời **đủ ngắn để dễ đọc**. Không có công thức số từ bắt buộc; ngữ cảnh và độ tin cậy của tên mới là thước đo.

## 8. Đặt tên theo hợp đồng hành vi và kiểm thử

Một cách kiểm chứng tên là xem test có thể đọc như phát biểu nghiệp vụ hay không. Với ví dụ miễn phí vận chuyển:

~~~typescript
describe("free domestic shipping eligibility", () => {
  it("accepts a domestic standard order exactly at the threshold", () => {
    const order = makeOrder({
      destinationCountryCode: "VN",
      subtotalVnd: 500_000,
      customerTier: "STANDARD"
    });

    expect(isEligibleForFreeDomesticShipping(order)).toBe(true);
  });

  it("rejects international orders even for GOLD customers", () => {
    const order = makeOrder({
      destinationCountryCode: "SG",
      subtotalVnd: 900_000,
      customerTier: "GOLD"
    });

    expect(isEligibleForFreeDomesticShipping(order)).toBe(false);
  });
});
~~~

Ở đây **makeOrder**, **describe**, **it** và **expect** thuộc môi trường test giả định; đoạn này tập trung mô tả ca kiểm thử, không đại diện một tệp chạy độc lập. Ngoài đầu ra đúng/sai, hãy thêm test **không thay đổi trạng thái** nếu tên hàm hứa là một truy vấn thuần.

Test giúp xác minh *lời hứa* của tên, nhưng không chứng minh ngôn ngữ nghiệp vụ đã đúng. Ví dụ, test “GOLD được miễn toàn quốc tế” khác đặc tả thì phải làm rõ yêu cầu; sửa tên cho khớp test sai không giải quyết vấn đề.

### 8.1. Kiểm tra bằng trường hợp phản chứng

Đặt tên **isEligibleForRefund**? Hãy tìm tình huống sau:

- Khoản thanh toán đúng hạn nhưng đã hoàn hết: hàm trả gì?
- Khoản thanh toán đã ủy quyền nhưng chưa thu: có thể hoàn không?
- Trạng thái là “đã yêu cầu hoàn” nhưng nhà cung cấp chưa hoàn tất: trả về “đã hoàn” có đúng không?
- Cùng một kết quả có áp dụng cho mọi kênh thanh toán không?

Nếu tên chỉ đúng cho một số trường hợp nhưng nghe như áp dụng cho tất cả, hoặc phải thêm nhiều ngoại lệ không được nêu trong hợp đồng, hãy làm rõ phạm vi hoặc tách chính sách. Đôi khi tên dài hơn là cần thiết; đôi khi thiết kế cần một kiểu **RefundEligibilityDecision** với lý do từ chối thay vì boolean đơn giản.

## 9. Quy trình đổi tên an toàn trong mã đang hoạt động

### Bước 1 — Xác minh hành vi hiện tại

Đọc phần thân, kiểu trả về, các caller chính và những tác dụng phụ quan trọng. Xác định hàm đang trả lời một câu hỏi, thực hiện một lệnh, hay vừa làm cả hai. Không suy nghĩa hoàn toàn từ tên cũ.

### Bước 2 — Tìm thuật ngữ và phạm vi nghiệp vụ

Đối chiếu mô tả yêu cầu, ví dụ chấp nhận, quy tắc biên và các tình huống phản chứng. Xác định “xác nhận”, “hoàn thành”, “đủ điều kiện” hay “đã xử lý” có nghĩa gì tại thời điểm này.

### Bước 3 — Chọn tên phản ánh hợp đồng đang có

Nếu hành vi hợp lệ, chỉ Rename cho đúng. Nếu hành vi trộn quyết định và tác dụng phụ, cân nhắc **Extract Function** để có hai hàm với lời hứa riêng, trước khi đặt tên. Không đổi cách tính, đơn vị tiền hay thứ tự I/O một cách tình cờ khi chỉ định sửa tên.

### Bước 4 — Kiểm tra mọi nơi sử dụng

Dùng công cụ Rename symbol của IDE/compiler khi có thể; rà soát callback, reflection, chuỗi định danh, serialization, database schema, tên event, API route và tài liệu công khai nếu tên có thể xuất hiện ngoài mã được compiler phân tích. Đổi tên phương thức private thường đơn giản hơn đổi tên field JSON hoặc event đã có consumer.

### Bước 5 — Bảo vệ hành vi bằng test thích hợp

Chạy test đơn vị của quy tắc và test tích hợp/hợp đồng liên quan đến bề mặt đổi tên. Nếu đây chỉ là đổi tên nội bộ, test hồi quy thường đủ. Nếu đổi tên hợp đồng public, cần kiểm tra tương thích và lộ trình chuyển tiếp.

### Bước 6 — Đánh giá tác động lên khả năng đọc và ranh giới

Sau thay đổi, người bảo trì có đoán đúng mục tiêu mà không đọc toàn bộ hàm không? Tên có cho thấy quyền sở hữu chính sách và tác dụng phụ không? Các caller có phải hiểu chi tiết không liên quan không? Nếu tên vẫn phải giải thích bằng bình luận dài, có thể vấn đề nằm ở chia trách nhiệm chứ không ở từ ngữ.

## 10. Khi nào chỉ cần Rename, khi nào phải refactor sâu hơn?

| Quan sát và bằng chứng | Hành động hợp lý | Tránh kết luận vội |
| --- | --- | --- |
| Hàm thuần trả boolean, tên **checkX** mơ hồ, tất cả caller dùng đúng kết quả. | **Rename** thành truy vấn nghiệp vụ cụ thể. | Không cần tạo class mới chỉ vì tên cũ kém. |
| Hàm **isValidOrder** vừa trả boolean vừa lưu trạng thái. | Xác định hành vi mong muốn; cân nhắc tách **canConfirmOrder** và **confirmOrder**. | Chỉ đổi tên để che tác dụng phụ. |
| Một phương thức dài chứa các bước nghiệp vụ rõ nhưng đang gọi helper tên **step1/step2**. | **Rename** các bước; **Extract Function** thêm nếu thực sự giúp đọc/kiểm thử. | Số dòng dài chưa chứng minh nhiều trách nhiệm. |
| **CommonHelper** chứa tính phí, điểm thưởng và email, mỗi nhóm có lý do thay đổi riêng. | Xác nhận ranh giới, có thể **Extract Class** và **Move Method** theo trách nhiệm. | Đổi thành **BusinessHelper** không cải thiện kiến trúc. |
| Cùng chính sách giảm giá được kiểm tra ở nhiều tầng; từng có lỗi cập nhật lệch. | Đặt tên thống nhất cho chính sách, đưa quyền quyết định về nơi sở hữu. | Rename từng bản sao không loại bỏ Duplicate Code/Shotgun Surgery. |
| Hai chính sách độc lập cùng trả boolean theo biểu thức giống nhau. | Giữ tên gắn với từng chính sách; chỉ dùng chung cơ chế thuần nếu có lợi. | Gộp chính sách chỉ vì code giống nhau. |

Một **code smell** chỉ gợi ý nơi cần xem xét. Mức refactor phải theo **vấn đề được kiểm chứng**, không phải theo sự hấp dẫn của một tên hoặc độ dài của tên ấy.

## 11. Các lỗi đặt tên thường gặp và cách suy xét

### 11.1. Tên hứa quá nhiều

**completeOrder** có thể khiến người đọc nghĩ đơn đã giao, trong khi thực tế hàm chỉ gửi lệnh xác nhận. Nếu hành động chưa chắc thành công, cân nhắc tên phản ánh giai đoạn như **requestOrderConfirmation**. Đừng dùng hậu tố **Completed** khi mới tạo yêu cầu bất đồng bộ.

### 11.2. Tên mô tả cơ chế nhưng không nêu mục đích

**setFlagTrue** không cho biết lý do trạng thái thay đổi. Nếu đó là quy tắc khóa tài khoản, tên như **lockAccountAfterFailedAttempts** gợi ý điều kiện nghiệp vụ; nhưng chỉ dùng khi hàm thực sự đảm nhận hành vi và điều kiện tương ứng.

### 11.3. Tên nghiệp vụ nhưng hành vi còn mang kỹ thuật ngoài dự đoán

**calculateShippingFee** mà tự lưu database hoặc gửi email vi phạm kỳ vọng về một phép tính. Có thể tách phần tính thuần và phần điều phối. Một cái tên “đẹp” không thay thế thiết kế có tác dụng phụ rõ ràng.

### 11.4. Tên quá chung khiến trộn nhiều trách nhiệm

Một lớp tên **PaymentService** có thể đang vừa ủy quyền, vừa hoàn tiền, vừa tạo báo cáo, vừa định dạng hóa đơn. Hãy xem các phương thức có thực sự thay đổi cùng lý do không, rồi mới quyết định tách. Không nên phân chia tùy tiện chỉ dựa vào số phương thức.

### 11.5. Tên dài nhưng vẫn thiếu ngữ nghĩa

**performAllRequiredDataChecksForOrder** dài hơn **checkOrder**, nhưng vẫn không chỉ ra kiểm tra điều kiện *nào*. **assertOrderCanBeConfirmed** mang nội dung và kỳ vọng rõ hơn khi đúng hành vi thực tế.

### 11.6. Tên trùng từ nhưng khác nghĩa trong nhiều ngữ cảnh

**settlement** ở cổng thanh toán và **settlement** ở nghiệp vụ đối tác có thể không phải cùng một khái niệm. Ép một tên chung cho các mô hình khác nhau có thể tạo phụ thuộc khó bảo trì. Giữ từ vựng nhất quán **trong từng ngữ cảnh** và dịch nghĩa rõ ở ranh giới tích hợp.

## 12. Bài tập tự kiểm tra

### Tình huống A — Đặt tên cho một điều kiện

~~~typescript
function check(o: Order): boolean {
  return o.destinationCountryCode === "VN"
    && o.subtotalVnd >= 500_000;
}
~~~

**Câu hỏi:** Có nên đổi ngay thành **isEligibleForFreeDomesticShipping**?

**Hướng phân tích:** Chưa chắc. Điều kiện này thiếu nhánh quyền lợi GOLD trong yêu cầu đã nêu. Đổi tên theo chính sách đầy đủ sẽ khiến lời hứa sai. Cần xác minh hàm này chỉ đại diện “đạt ngưỡng nội địa” hay đang triển khai thiếu quy tắc; tên như **meetsDomesticFreeShippingThreshold** có thể chính xác hơn cho đúng điều kiện hiện tại.

### Tình huống B — Truy vấn hay lệnh?

~~~typescript
function isOrderConfirmed(order: OrderRecord): boolean {
  order.confirmedAt = Date.now();
  return true;
}
~~~

**Câu hỏi:** Tên có phù hợp không?

**Hướng phân tích:** Không. Tiền tố **is** khiến người gọi kỳ vọng chỉ kiểm tra trạng thái, nhưng hàm lại cập nhật trạng thái. Cần xác định yêu cầu: nếu mục tiêu chỉ đọc, dùng dữ liệu hiện có để trả boolean; nếu mục tiêu ghi nhận xác nhận, đặt tên hành động và bảo vệ điều kiện thay đổi bằng test. Đừng sửa tên đơn thuần mà bỏ qua hành vi sai hợp đồng.

### Tình huống C — Hai hàm giống nhau

Hai hàm **calculatePartnerDiscount** và **calculateMemberDiscount** hiện đều nhân số tiền với 0,05. Nhóm đề xuất đổi cả hai thành **calculateDiscount** và dùng chung một hàm.

**Hướng phân tích:** Hãy kiểm tra hợp đồng, người chịu trách nhiệm, ngày hiệu lực và lịch sử thay đổi. Nếu chúng là hai chính sách độc lập, giữ tên riêng giúp mô tả đúng lý do thay đổi. Chỉ chia sẻ tính toán cơ bản nếu có lợi và không gộp nhầm quyền quyết định về tỷ lệ.

### Tình huống D — Hàm trong sai tầng

Một bộ xuất CSV có hàm **calculateCustomerTier** dựa trên tổng chi tiêu, sau đó mới ghi dữ liệu ra CSV. Quy tắc xếp hạng cũng xuất hiện trong API.

**Hướng phân tích:** Tên **calculateCustomerTier** rõ hơn **processUser**, nhưng việc tính hạng trong bộ xuất CSV có thể là trách nhiệm đặt sai chỗ. Nếu đúng là một quy tắc nghiệp vụ chung, hãy đưa phép quyết định về thành phần sở hữu hạng thành viên, để API và CSV cùng dùng kết quả; cần test các ngưỡng hạng và hợp đồng xuất dữ liệu.

### Tình huống E — Tên kỹ thuật có phải luôn xấu?

Một adapter chuyển **Order** thành JSON dùng tên **serializeOrder**, còn repository dùng **saveOrder**. Reviewer yêu cầu đổi thành các tên nghiệp vụ phức tạp hơn.

**Hướng phân tích:** Không cần nếu tên hiện tại thể hiện chính xác trách nhiệm kỹ thuật của adapter và repository. Đặt tên theo ý định là chọn từ **phù hợp với trách nhiệm tại ranh giới đó**, không phải cấm động từ kỹ thuật.

## 13. Mẫu đánh giá nhanh trong code review

Khi đề xuất đổi tên hoặc refactor vì tên mơ hồ, có thể ghi ngắn:

> **Tên hiện tại:** processData.  
> **Hành vi quan sát:** kiểm tra điều kiện miễn phí vận chuyển nội địa rồi đặt phí vận chuyển bằng 0.  
> **Ý định đã xác nhận:** áp dụng quyền lợi giao nội địa cho đơn đạt ngưỡng hoặc khách GOLD.  
> **Vấn đề:** tên không nói rõ mục đích; hàm trộn quyết định với cập nhật.  
> **Can thiệp:** tách isEligibleForFreeDomesticShipping (truy vấn) và applyDomesticShippingBenefit (lệnh); giữ nguyên quy tắc nghiệp vụ hiện tại.  
> **Bằng chứng:** yêu cầu nghiệp vụ, test tại ngưỡng và test đơn quốc tế.  
> **Điều kiện hoàn thành:** người gọi hiểu đúng hợp đồng, test giữ nguyên hành vi, không thêm tác dụng phụ ẩn.

Mẫu này cũng có thể kết thúc bằng quyết định **chỉ Rename** hoặc **giữ nguyên tên kỹ thuật** nếu đã kiểm tra và nó phản ánh đúng trách nhiệm.

## Kết luận

Tên tốt giúp mã nói rõ **vì sao một hành vi tồn tại**, **nó quyết định điều gì**, **nó tạo ra thay đổi nào** và **ai chịu trách nhiệm**. Để đặt tên theo ý định nghiệp vụ, hãy hiểu hợp đồng và các trường hợp biên trước; phân biệt truy vấn với lệnh, dùng từ vựng nghiệp vụ nhất quán, kiểm chứng bằng test và chỉ refactor sâu hơn khi bằng chứng cho thấy ranh giới trách nhiệm thực sự sai. Rename giúp mã dễ đọc hơn; Extract Function, Move Method hay Extract Class chỉ có giá trị khi chúng giải quyết được nguyên nhân bảo trì đã được xác nhận.
