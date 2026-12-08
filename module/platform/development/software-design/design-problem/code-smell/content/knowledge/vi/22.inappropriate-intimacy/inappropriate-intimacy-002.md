# Phát hiện truy cập trực tiếp trường, cấu trúc con và quy tắc nội bộ

Một service muốn hủy đơn hàng nên cần biết **đơn có được hủy hay không** và **cách yêu cầu hủy**. Nhưng trong nhiều codebase, thay vì gọi một hành vi có tên, service đó đọc sâu vào `order.payment.capture.status`, `order.fulfillment.shipment.state`, tự ghép điều kiện, rồi thay `order.status` hoặc `order.payment.refundState`. Một service khác dùng cùng dữ liệu nhưng kiểm tra thiếu một điều kiện. Khi trạng thái thanh toán hoặc vận chuyển thay đổi, nhiều nơi đồng thời cần sửa.

Đây là dấu hiệu của **Inappropriate Intimacy** — các thành phần biết quá nhiều về cấu trúc và quy tắc nội bộ của nhau. Dấu hiệu không chỉ nằm ở chuỗi dấu chấm dài. Vấn đề quan trọng hơn là **một thay đổi thuộc trách nhiệm của thành phần A buộc thành phần B phải hiểu và sửa chi tiết triển khai của A**.

Bài thuộc chương **Phụ thuộc chi tiết nội bộ** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Trong quá trình nhận diện các code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, ta sẽ học cách thu thập bằng chứng từ luồng sử dụng, test và lịch sử thay đổi, rồi chọn kỹ thuật refactoring phù hợp thay vì chỉ xóa mọi biểu thức `object.child.field`.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện mức độ **phụ thuộc vào biểu diễn nội bộ**, không chỉ đếm số dấu chấm hoặc từ khóa `public`.
- Phân biệt các hiện tượng gần nhau: **Inappropriate Intimacy**, **Feature Envy**, **Message Chains**, **Data Class** và **Duplicate Code**.
- Tìm những nơi caller **đọc hoặc ghi trực tiếp trường**, duyệt cấu trúc con và tự suy ra quy tắc nghiệp vụ của object khác.
- Phân biệt thao tác đọc DTO/read model có chủ đích với việc vượt ranh giới của **domain entity**, aggregate hoặc adapter.
- Phân tích tác động của đổi cấu trúc dữ liệu, bất biến, version API, transaction, idempotency và trạng thái lịch sử.
- Cân nhắc **Move Method, Encapsulate Field, Hide Delegate, Extract Class, Introduce Parameter Object** hoặc một domain policy có interface hẹp.
- Viết test bảo vệ quyết định nghiệp vụ, trạng thái trước/sau, contract của consumer và những side effect quan trọng.
- Tránh phản tác dụng: tạo **God Object**, setter được bọc hình thức hoặc một facade chỉ làm tăng tầng chuyển tiếp.

## 2. “Thân mật không phù hợp” trong thiết kế là gì?

Hai thành phần cần phối hợp với nhau là điều bình thường. Inappropriate Intimacy xuất hiện khi **một thành phần phụ thuộc sâu vào những chi tiết mà thành phần kia nên có quyền thay đổi độc lập**.

Ví dụ minh họa:

~~~typescript
const canCancel =
  order.status === "PLACED" &&
  order.fulfillment.shipment.state === "NOT_DISPATCHED" &&
  order.payment.capture.state !== "REFUNDED";
~~~

Đoạn này có thể chạy đúng trong một giai đoạn. Nhưng nó làm lộ một loạt giả định:

1. Trạng thái đơn có tên `PLACED`.
2. Object `fulfillment` chứa `shipment`.
3. Trạng thái giao hàng có tên `NOT_DISPATCHED`.
4. Object `payment` chứa `capture`.
5. Nếu đã hoàn tiền, đơn không được yêu cầu hủy lần nữa.
6. Caller có quyền tự quyết định các điều kiện trên, dù chính sách hủy đơn có thể còn kiểm tra khác.

Nếu cấu trúc vận chuyển đổi từ `shipment.state` thành `dispatchInfo.handedOverAt`, tất cả caller biết chuỗi truy cập cũ phải sửa. Nếu chính sách hủy thay đổi, các caller tự ghép điều kiện có nguy cơ lệch nhau. **Phụ thuộc vào biểu diễn dữ liệu** đã trở thành **phụ thuộc vào quy tắc nghiệp vụ**.

### 2.1. Một truy cập trực tiếp không tự là smell

~~~typescript
type OrderResponseDto = Readonly<{
  id: string;
  totalVnd: number;
  status: string;
}>;

function formatOrderTitle(order: OrderResponseDto): string {
  return order.id + " — " + order.status;
}
~~~

Một DTO được thiết kế để consumer **đọc các field công khai**. Đọc `order.id` hoặc `order.status` trong phần trình bày không tự sai. Ta cần biết **object đóng vai trò gì** và **consumer có đang tự nắm quyền quyết định nghiệp vụ** hay không.

### 2.2. Một lời gọi method cũng có thể xâm nhập sâu

~~~typescript
order.getPayment()
  .getCapture()
  .setRefundedAmountVnd(100_000);
~~~

Dù toàn bộ dùng getter/setter, service bên ngoài vẫn trực tiếp thao tác trạng thái con. Getter và setter **không tự tạo encapsulation có ý nghĩa**. Nếu chỉ đổi truy cập field thành chuỗi method mà không xác định ai sở hữu bất biến, smell vẫn còn.

### 2.3. Ba tầng phụ thuộc cần phân biệt

| Kiểu phụ thuộc | Ví dụ | Rủi ro chính |
| --- | --- | --- |
| **Cấu trúc** | `order.payment.capture.transactionId` | Caller lệ thuộc cách object được lồng |
| **Hành vi/quy tắc** | `if (capture.state === "CAPTURED") refund(...)` | Caller tự quyết thay thành phần sở hữu nghiệp vụ |
| **Quyền ghi** | `order.fulfillment.shipment.state = "CANCELLED"` | Caller bỏ qua chuyển trạng thái hoặc bất biến |
| **Vòng đời** | Giữ tham chiếu con mutable sau khi object gốc được cập nhật | Đọc/ghi dữ liệu lỗi thời, mâu thuẫn |
| **Hợp đồng ngoài** | API trả thẳng entity chứa field nội bộ | Refactor nội bộ thành breaking change cho consumer |

Chúng thường đi cùng nhau, nhưng cách refactoring không phải lúc nào cũng giống nhau. Chuỗi truy cập chỉ để hiển thị có thể sửa bằng DTO/mapping. Một caller đang sửa trạng thái thanh toán lại cần **domain operation và ranh giới giao dịch**, chứ không chỉ đổi kiểu trả về.

## 3. Ví dụ xuyên suốt: hủy đơn trước khi bàn giao vận chuyển

Giả sử hệ thống bán hàng có quy tắc minh họa:

- Chỉ đơn `PLACED` mới có thể **yêu cầu hủy**.
- Không được yêu cầu hủy nếu hàng đã `DISPATCHED` hoặc `DELIVERED`.
- Nếu đã thu tiền (`CAPTURED`), hệ thống phải **lên kế hoạch hoàn tiền**.
- Nếu chưa thu tiền (`UNPAID`), không cần hoàn tiền.
- Đơn đã ở trạng thái thanh toán `REFUNDED` không được đi qua luồng yêu cầu hủy này.
- Chuyển trạng thái ban đầu là `CANCEL_REQUESTED`, **không** mặc định đã hoàn tất hủy hoặc hoàn tiền.
- Nếu hủy không hợp lệ, không cập nhật đơn và không phát lệnh hoàn tiền.

Đây là policy giả định cho bài học, không áp đặt lên mọi nền tảng bán hàng. Hệ thống thực tế có thể có nhiều giai đoạn vận chuyển, hoàn tiền từng phần, COD, voucher, quyền nhân viên, yêu cầu thời gian, giao dịch phân tán và bản ghi lịch sử.

### 3.1. Mô hình dữ liệu ban đầu phơi chi tiết nội bộ

~~~typescript
type OrderStatus =
  | "PLACED"
  | "CANCEL_REQUESTED"
  | "CANCELLED";

type PaymentState = "UNPAID" | "CAPTURED" | "REFUNDED";

type ShipmentState =
  | "NOT_DISPATCHED"
  | "DISPATCHED"
  | "DELIVERED";

type LegacyOrder = {
  id: string;
  status: OrderStatus;
  version: number;
  payment: {
    capture: {
      state: PaymentState;
      transactionId: string | null;
      amountVnd: number;
    };
  };
  fulfillment: {
    shipment: {
      state: ShipmentState;
      trackingCode: string | null;
    };
  };
};
~~~

Nếu đây chỉ là record từ ORM hoặc JSON, việc có field công khai có thể là yêu cầu của hạ tầng. **Vấn đề xảy ra khi tầng nghiệp vụ trực tiếp sử dụng record này như đối tượng có thể tự sửa không kiểm soát**, thay vì coi nó là dữ liệu cần chuyển qua một boundary rõ.

### 3.2. Service đầu tiên tự kiểm tra quy tắc

~~~typescript
interface LegacyOrderRepository {
  findById(orderId: string): Promise<LegacyOrder | null>;
  save(order: LegacyOrder): Promise<void>;
}

interface RefundGateway {
  refund(transactionId: string, amountVnd: number): Promise<void>;
}

class LegacyCancellationService {
  constructor(
    private readonly orders: LegacyOrderRepository,
    private readonly refunds: RefundGateway
  ) {}

  async cancel(orderId: string): Promise<void> {
    const order = await this.orders.findById(orderId);
    if (!order) throw new Error("Order not found");

    if (order.status !== "PLACED") {
      throw new Error("Order cannot be cancelled");
    }

    if (order.fulfillment.shipment.state !== "NOT_DISPATCHED") {
      throw new Error("Order has been dispatched");
    }

    if (order.payment.capture.state === "REFUNDED") {
      throw new Error("Payment already refunded");
    }

    const needsRefund =
      order.payment.capture.state === "CAPTURED";

    order.status = "CANCEL_REQUESTED";
    await this.orders.save(order);

    if (needsRefund) {
      const capture = order.payment.capture;
      if (!capture.transactionId) {
        throw new Error("Missing capture transaction");
      }

      await this.refunds.refund(
        capture.transactionId,
        capture.amountVnd
      );
    }
  }
}
~~~

Đoạn trên **cố tình thiếu bảo vệ transaction/concurrency**, không phải mẫu hủy đơn production. Nếu `save` thành công nhưng refund lỗi, trạng thái đã được cập nhật trong khi hoàn tiền chưa hoàn tất. Nếu hai yêu cầu cùng đọc `PLACED`, cả hai có thể cố hoàn tiền. Vấn đề đó cần xử lý ở ranh giới giao dịch và idempotency riêng, không được che giấu bởi việc di chuyển một method.

### 3.3. Service thứ hai sao chép nhưng thiếu một điều kiện

~~~typescript
class CustomerSupportPresenter {
  canShowCancelButton(order: LegacyOrder): boolean {
    return order.status === "PLACED" &&
      order.fulfillment.shipment.state === "NOT_DISPATCHED";
  }
}
~~~

`CustomerSupportPresenter` không kiểm tra `order.payment.capture.state === "REFUNDED"`. Vì vậy UI có thể hiển thị nút hủy cho một đơn mà service hủy từ chối. Đây là **bằng chứng quy tắc bị phân tán**, không chỉ một chuỗi truy cập dài.

UI vẫn có thể chỉ đưa ra **dự đoán ở thời điểm đọc**: sau đó shipment có thể được bàn giao. Hành động hủy cuối cùng luôn phải kiểm tra lại ở ranh giới ghi. Việc đưa cùng policy về một nguồn không đồng nghĩa cho phép UI thay thế kiểm tra nghiệp vụ khi commit.

### 3.4. Dấu hiệu lộ chi tiết trong ví dụ

| Dấu hiệu | Đường code | Rủi ro |
| --- | --- | --- |
| Biết cấu trúc lồng | `order.fulfillment.shipment.state` | Thay model fulfillment buộc sửa caller |
| Biết chi tiết thanh toán | `order.payment.capture.state` | Caller có thể suy sai ngữ nghĩa hoàn tiền |
| Tự ghép điều kiện | `status === PLACED && ...` | Các caller giữ rule không đồng nhất |
| Ghi trạng thái trực tiếp | `order.status = CANCEL_REQUESTED` | Bỏ qua domain transition |
| Tự điều phối refund | `refunds.refund(capture.transactionId, ...)` | Phụ thuộc chi tiết gateway, retry và số tiền |
| Ghi rồi mới gọi external API | `save` trước `refund` | Trạng thái trung gian khi external API lỗi |
| Nhiều nơi diễn giải cùng policy | Cancellation service và presenter | Duplicate Code, nguy cơ Shotgun Surgery |

Không phải mọi hàng đều phải được sửa bằng cùng một kỹ thuật. Có hàng cần **encapsulation**, có hàng cần **domain policy**, và có hàng cần **thiết kế reliable workflow**.

## 4. Tại sao Inappropriate Intimacy làm code khó thay đổi?

### 4.1. Một thay đổi cấu trúc kéo theo nhiều caller

Giả sử đội fulfillment thay:

~~~typescript
order.fulfillment.shipment.state
~~~

bằng một model version mới:

~~~typescript
order.dispatch.handedOverAtEpochMs
~~~

Đội hủy đơn, UI hỗ trợ khách hàng, batch hoàn tiền và báo cáo có thể phải sửa vì đều phụ thuộc cách lưu trạng thái lồng nhau. Nếu các caller chỉ cần hỏi **“đã bàn giao cho đơn vị vận chuyển chưa?”**, hợp đồng hẹp như `isDispatched()` hoặc `CancellationFacts.shippingState` sẽ giảm phần chi tiết cần biết.

Tuy nhiên, nếu schema của API công khai **đã cam kết** field `shipment.state`, thay đổi cấu trúc nội bộ không có nghĩa được phép xóa field API đó. Cần mapper/adapter để giữ contract bên ngoài khi cần.

### 4.2. Quy tắc bị sao chép và dần lệch nhau

Một nơi kiểm tra `order.status` và `shipment.state`; nơi khác còn kiểm tra `payment.capture.state`; nơi thứ ba dùng thứ tự ưu tiên khác. Sau vài lần đổi yêu cầu, cùng một đơn có thể được đánh giá **đủ điều kiện ở UI nhưng không đủ điều kiện ở backend**.

Dấu hiệu quan trọng là **cùng một tri thức nghiệp vụ phải được duy trì ở nhiều nơi**, không chỉ cùng dòng code.

### 4.3. Dữ liệu mutable bị ghi xuyên ranh giới

Nếu caller được phép làm:

~~~typescript
order.payment.capture.state = "REFUNDED";
order.fulfillment.shipment.state = "NOT_DISPATCHED";
~~~

thì ai xác nhận tiền thật đã hoàn? Ai đảm bảo hàng đã quay lại kho? Những assignment này có thể **làm trạng thái nội bộ khẳng định điều chưa xảy ra**. Một operation có tên và contract rõ phải chịu trách nhiệm bảo vệ chuyển trạng thái thích hợp.

### 4.4. Test gắn chặt vào cấu trúc giả lập

Một test cần tạo `order.payment.capture.transactionId`, `order.payment.capture.amountVnd`, `order.fulfillment.shipment.trackingCode` chỉ để xác minh “nút hủy có hiện không?” đang phụ thuộc quá nhiều vào nội bộ dữ liệu. Điều đó không tự chứng minh smell, nhưng cho thấy **bề mặt thông tin consumer cần đang lớn hơn câu hỏi của nó**.

### 4.5. Đọc stack trace khó xác định nơi quyết định

Khi một điều kiện nghiệp vụ bị chép trong nhiều service, người bảo trì phải tìm tất cả nơi chứa chuỗi truy cập, không biết “luật hủy nằm ở đâu”. Việc tập trung **trách nhiệm quyết định** thường mang lại lợi ích lớn hơn giảm số dấu chấm.

## 5. Law of Demeter: chỉ là dấu hiệu cảnh báo, không phải luật đếm dấu chấm

Một quy tắc hướng dẫn thường được gọi là **Law of Demeter** (nguyên tắc “nói chuyện với người quen gần”) khuyến nghị hạn chế việc một object phải biết sâu cấu trúc bên trong của object khác.

Ví dụ đáng nghi:

~~~typescript
const city =
  order.customer.profile.deliveryAddress.city;
~~~

Nhưng không thể chỉ đếm `.` rồi kết luận. Cần phân biệt:

| Tình huống | Có thể hợp lý? | Câu hỏi cần đặt |
| --- | --- | --- |
| Đọc `dto.customer.name` để render response | Có | DTO có chủ đích phơi cấu trúc này không? |
| Đọc `order.payment.capture.state` để tự quyết hoàn tiền | Đáng điều tra | Quyết định có thuộc domain payment/order không? |
| Gọi `order.getPayment().setState(...)` | Đáng điều tra | Getter có đang làm lộ khả năng sửa state? |
| Đọc `money.currency` từ immutable value object | Thường có | Có làm lộ bất biến hay contract ngoài ý muốn không? |
| Truy cập `response.data.items[0]` trong adapter API | Có thể | Adapter có đang bảo vệ domain khỏi schema ngoài không? |
| Truy cập `context.db.connection.transaction.user.id` | Rủi ro cao | Phụ thuộc có vòng đời/quyền hạn bị lộ không? |
| Truy cập `logger.child(...).info(...)` | Có thể | Đây là API fluent được thiết kế để chain không? |

Cách hiểu hữu ích: **người sử dụng có biết những thứ mà đối tượng được sử dụng lẽ ra phải tự quản lý không?** Nếu có, hãy xem xét ranh giới và hợp đồng thay vì cấm mọi chain.

### 5.1. “Train wreck” và Message Chains

Dạng `a.getB().getC().getD().doSomething()` thường bị gọi là *train wreck* hoặc **Message Chains**. Nó có thể là dấu hiệu caller đang bước qua nhiều object chỉ để tìm đối tượng cuối cùng.

Tuy nhiên, một API builder/fluent được thiết kế rõ ràng:

~~~typescript
query.where("status", "=", "PLACED").orderBy("createdAt");
~~~

có thể hoàn toàn hợp lý. Kết luận dựa trên **chi tiết triển khai bị phụ thuộc** và **quyền thực hiện hành vi**, không dựa vào hình thức nối method.

## 6. Phân biệt Inappropriate Intimacy với những code smell gần nhau

| Code smell | Câu hỏi trọng tâm | Mối quan hệ với bài |
| --- | --- | --- |
| **Inappropriate Intimacy** | Hai thành phần có biết quá sâu nội bộ của nhau không? | Vấn đề trung tâm |
| **Feature Envy** | Một method có dùng dữ liệu của object khác nhiều hơn dữ liệu của chính mình không? | Có thể là biểu hiện tại một method |
| **Message Chains** | Caller có đi qua nhiều object chỉ để lấy thông tin/hành vi ở sâu không? | Dấu hiệu nhìn thấy ở cú pháp |
| **Data Class** | Object chủ yếu giữ dữ liệu còn hành vi gắn với nó ở ngoài không? | Có thể là nguồn của quyền truy cập sâu |
| **Duplicate Code** | Cùng quy tắc nghiệp vụ có bị sao chép không? | Hậu quả khi mỗi caller tự ghép điều kiện |
| **Shotgun Surgery** | Một thay đổi nhỏ buộc sửa nhiều nơi không cần thiết không? | Hậu quả phụ thuộc vào chi tiết |
| **Large Class** | Class có quá nhiều trách nhiệm và lý do thay đổi không? | Nguy cơ sau khi dồn mọi method vào một object |
| **Long Method** | Method có nhiều bước và trách nhiệm khó đọc không? | Có thể chứa rất nhiều truy cập cấu trúc con |

**Không cần gắn tất cả nhãn cho cùng đoạn code.** Tập trung mô tả lỗi thiết kế **có bằng chứng và có tác động**: “Hai service cùng tự đọc trạng thái shipment để quyết định hủy, và một service thiếu điều kiện thanh toán”.

## 7. Thu thập bằng chứng: tìm nơi nào biết chi tiết của ai

Một cách điều tra là dựng bản đồ “người gọi → dữ liệu được đọc → quyết định được thực hiện”.

| Consumer | Đường truy cập | Việc consumer quyết định | Cần phụ thuộc sâu vậy không? |
| --- | --- | --- | --- |
| Cancellation service | `order.fulfillment.shipment.state` | Có được yêu cầu hủy? | Nên có policy/operation rõ |
| Support UI | `order.payment.capture.state` | Hiện nút hủy? | Chỉ cần assessment DTO |
| Refund worker | `order.payment.capture.transactionId` | Gửi lệnh hoàn tiền | Cần payment adapter/port tin cậy |
| Shipment adapter | `provider.response.tracking.code` | Map response đối tác | Có thể hợp lý trong adapter |
| Order reporting | `order.payment.capture.amountVnd` | Báo cáo đã chốt | Có thể đọc read model/snapshot |
| JSON serializer | `orderDto.status` | Tạo response API | Có thể là trách nhiệm hợp lệ |

### 7.1. Đọc code từ luồng sử dụng thực tế

Ví dụ ticket:

> “Khách không được hủy đơn đã bàn giao cho hãng vận chuyển. Giao diện hỗ trợ và API hủy phải áp cùng điều kiện. Khi cần hoàn tiền, hệ thống không được gọi hai lần do request lặp.”

Lần theo:

1. API hủy gọi controller/use case nào?
2. Support UI lấy cờ `canCancel` từ đâu?
3. Domain hoặc service nào hiện quyết định điều kiện hủy?
4. Nơi nào đọc trực tiếp trạng thái shipment/payment?
5. Nơi nào ghi trạng thái đơn hoặc gọi refund?
6. Shipment state được lưu ở đâu, có thể lỗi thời không?
7. Các hợp đồng bên ngoài, consumer và test nào phải giữ?

**Không tìm import tĩnh** không chứng minh một API cũ không còn người gọi: code động, DI, job, event consumer và client ngoài repo có thể tồn tại. Khi đổi interface, cần xác minh consumer phù hợp phạm vi sản phẩm.

### 7.2. Đọc lịch sử thay đổi

Một chuỗi thay đổi giả định:

| Ticket | File phải sửa | Tín hiệu |
| --- | --- | --- |
| Đổi điều kiện sau bàn giao | Cancellation service và Support UI | Cùng rule phân tán |
| Đổi model shipment | Nhiều service đọc `shipment.state` | Phụ thuộc biểu diễn |
| Thêm hoàn tiền từng phần | Cancellation và Refund worker cùng sửa cấu trúc payment | Thiếu contract nghiệp vụ rõ |
| Đổi email hủy đơn | Notification presenter | Có thể độc lập; không tự là smell |
| Thay thư viện ORM | Mapper/persistence | Nếu domain UI cũng bị sửa, boundary có thể rò |

Không phải mọi lần nhiều file cùng đổi là **Shotgun Surgery**. Đổi public contract hoặc một quy trình nghiệp vụ trải nhiều bounded context có thể thật sự cần thay nhiều nơi. Hỏi: **phần nào sửa chỉ vì biết cấu trúc nội bộ cũ?**

### 7.3. Dấu hiệu từ test

- Unit test phải dựng cả graph object sâu chỉ để kiểm tra một quyết định.
- Một thay đổi tên field khiến hàng chục test ở nhiều module lỗi, dù hành vi nghiệp vụ không đổi.
- Test đều assert trên `order.payment.capture.state` thay vì hành vi “có yêu cầu hoàn tiền”.
- Có test UI nhưng không có test use case xác nhận backend kiểm tra cùng rule.
- Test dùng mock để can thiệp field mutable ở giữa quá trình hủy.

Các dấu hiệu này **giúp ưu tiên điều tra**, không đủ để kết luận refactoring nhất định cần làm.

## 8. Hợp đồng mục tiêu: consumer hỏi điều gì, không hỏi object được lưu thế nào

Với trường hợp hủy đơn, consumer thường cần:

- **Assessment**: đơn *hiện tại* có vẻ đủ điều kiện yêu cầu hủy không? Nếu không thì vì sao?
- **Command**: thực hiện yêu cầu hủy với kiểm tra lại trạng thái và cơ chế ghi nhất quán.
- **Read model**: hiển thị trạng thái hiện tại, lịch sử thanh toán hoặc vận chuyển theo quyền truy cập.
- **Adapter integration**: gọi gateway/đối tác bằng token hoặc transaction reference được quản lý đúng.

Không phải mọi consumer đều cần object `Order` với toàn bộ `payment`, `shipment` và `customer`.

### 8.1. Dùng input theo khái niệm, không truyền nguyên graph

~~~typescript
type CancellationFacts = Readonly<{
  orderStatus: OrderStatus;
  shipmentState: ShipmentState;
  paymentState: PaymentState;
}>;

type CancellationAssessment =
  | Readonly<{
      allowed: true;
      requiresRefund: boolean;
    }>
  | Readonly<{
      allowed: false;
      reason:
        | "ORDER_NOT_PLACED"
        | "ALREADY_DISPATCHED"
        | "ALREADY_REFUNDED";
    }>;
~~~

`CancellationFacts` là một **ảnh chụp dữ liệu tối thiểu** để trả lời một câu hỏi. Nó không chứa database client, payment gateway, token bí mật hay cấu trúc `order.payment.capture.transactionId` của persistence. Cách nhóm này có **ngữ nghĩa nghiệp vụ**; không phải một `EverythingContext` chứa tất cả dữ liệu của ứng dụng.

### 8.2. Policy quyết định điều kiện tại một nơi

~~~typescript
function assessCancellation(
  facts: CancellationFacts
): CancellationAssessment {
  if (facts.orderStatus !== "PLACED") {
    return {
      allowed: false,
      reason: "ORDER_NOT_PLACED"
    };
  }

  if (facts.shipmentState !== "NOT_DISPATCHED") {
    return {
      allowed: false,
      reason: "ALREADY_DISPATCHED"
    };
  }

  if (facts.paymentState === "REFUNDED") {
    return {
      allowed: false,
      reason: "ALREADY_REFUNDED"
    };
  }

  return {
    allowed: true,
    requiresRefund: facts.paymentState === "CAPTURED"
  };
}
~~~

Hàm này **thuần** với input giả định hợp lệ: không ghi database, không gọi refund, không đổi trạng thái. Caller không cần biết payment nằm ở cấp `capture` hoặc shipment nằm dưới `fulfillment.shipment`.

Lợi ích:

- Thay một quy tắc có **một nguồn quyết định** trong module domain tương ứng.
- Presenter có thể hiển thị lý do, không tự ghép lại điều kiện.
- Unit test dùng ba field phẳng thay vì khởi tạo toàn bộ entity.
- Khi đổi persistence schema, mapper thay đổi nhưng contract policy có thể giữ.

**Không đặt tất cả rules vào một `CommonPolicyUtils` chung toàn ứng dụng.** Chính sách hủy có owner và lý do thay đổi riêng; tránh biến giải pháp thành class tiện ích khổng lồ.

## 9. Di chuyển hành vi vào domain object khi đối tượng sở hữu bất biến

Nếu quy tắc chuyển trạng thái thực sự thuộc vòng đời của đơn, ta có thể cung cấp operation trên domain entity thay vì để caller gán field.

Ví dụ một aggregate tối giản:

~~~typescript
class Order {
  private status: OrderStatus;

  constructor(
    public readonly id: string,
    initialStatus: OrderStatus,
    private readonly shipmentState: ShipmentState,
    private readonly paymentState: PaymentState
  ) {
    this.status = initialStatus;
  }

  cancellationAssessment(): CancellationAssessment {
    return assessCancellation({
      orderStatus: this.status,
      shipmentState: this.shipmentState,
      paymentState: this.paymentState
    });
  }

  requestCancellation(): Readonly<{
    orderId: string;
    requiresRefund: boolean;
  }> {
    const assessment = this.cancellationAssessment();
    if (!assessment.allowed) {
      throw new Error(assessment.reason);
    }

    this.status = "CANCEL_REQUESTED";

    return {
      orderId: this.id,
      requiresRefund: assessment.requiresRefund
    };
  }

  get statusSnapshot(): OrderStatus {
    return this.status;
  }
}
~~~

Ví dụ này minh họa một **operation có tên**:

- Caller không thể tự gán `order.status` vì đó là trường private.
- Điều kiện chuyển trạng thái được hỏi qua `cancellationAssessment`.
- `requestCancellation` kiểm tra lại và chuyển trạng thái **trong bộ nhớ của object**, trả một ý định cần xử lý.
- Không chuyển payment gateway, repository hoặc email sender vào `Order` chỉ vì chúng liên quan tới hủy.

**Giới hạn:** `shipmentState` và `paymentState` là ảnh chụp lúc object được tạo. Chúng có thể không còn đúng khi một request khác bàn giao hàng hoặc hoàn tiền. Code thực phải giải quyết tính nhất quán, quyền truy cập, idempotency và nguồn dữ liệu mới nhất trong transaction/workflow. Operation trên entity **không tự bảo vệ khỏi race giữa các process**.

### 9.1. Không xóa nguyên tắc giao dịch khi di chuyển method

Một hành động `order.requestCancellation()` trong bộ nhớ không có nghĩa refund đã thực hiện, đơn đã commit hay shipment đã bị dừng. Nếu cần hoàn tiền, command/workflow có thể:

1. Xác thực actor có quyền yêu cầu hủy.
2. Mở ranh giới transaction thích hợp.
3. Đọc trạng thái order/payment/fulfillment đủ tin cậy.
4. Đánh giá policy tại thời điểm ghi và kiểm soát version/concurrency.
5. Ghi `CANCEL_REQUESTED` và **refund intent** có định danh idempotent.
6. Commit; worker/adapter thực hiện refund theo policy riêng, retry an toàn.
7. Chuyển sang `CANCELLED` khi các bước thực sự đáp ứng điều kiện.

Một số hệ thống dùng **transactional outbox/saga**, một số dùng lệnh đồng bộ có cơ chế bù trừ. Không có một thuật toán duy nhất cho mọi hạ tầng. Điều quan trọng là **đóng gói quyết định và ghi trạng thái**, không thay mọi hệ thống bằng một setter bên trong entity.

### 9.2. Sơ đồ ranh giới trách nhiệm

~~~mermaid
flowchart TD
    UI["Support UI / API"] --> Q["Cancellation preview<br/>assessment DTO"]
    Q --> P["Cancellation policy"]
    U["CancelOrderUseCase"] --> R["Repository / transaction boundary"]
    R --> D["Order aggregate<br/>requestCancellation"]
    D --> P
    R --> O["Ghi trạng thái + refund intent<br/>nếu cần"]
    O --> W["Refund worker / payment adapter"]
    W --> G["Payment gateway"]
~~~

Sơ đồ không đòi mọi ứng dụng phải có worker. Nó cho thấy **caller không cần chạm thẳng `payment.capture` hoặc sửa `order.status`** để yêu cầu hủy, còn bước hoàn tiền được thực hiện ở một boundary có trách nhiệm rõ.

## 10. Assessment cho UI chỉ là dự đoán, không phải quyền hủy vĩnh viễn

Một presentation layer có thể gọi:

~~~typescript
interface CancellationFactsReader {
  loadFacts(orderId: string): Promise<CancellationFacts | null>;
}

class CancellationPreviewQuery {
  constructor(private readonly reader: CancellationFactsReader) {}

  async execute(orderId: string): Promise<CancellationAssessment> {
    const facts = await this.reader.loadFacts(orderId);
    if (!facts) {
      return {
        allowed: false,
        reason: "ORDER_NOT_PLACED"
      };
    }

    return assessCancellation(facts);
  }
}
~~~

Để ví dụ ngắn, khi không tìm thấy đơn ta dùng lý do `ORDER_NOT_PLACED`; một contract thực tế **nên phân biệt `NOT_FOUND`, `FORBIDDEN` và không đủ điều kiện** nếu yêu cầu. Không được dùng lý do chi tiết làm lộ thông tin đơn của người khác. Authorization cần được xác minh tại boundary.

Điểm then chốt: assessment đọc snapshot và có thể **lỗi thời** vài mili giây sau đó. Nút hủy được hiển thị **không thay thế** kiểm tra trong command.

### 10.1. Command có ranh giới ghi rõ

~~~typescript
type CancelOrderCommand = Readonly<{
  orderId: string;
  actorId: string;
  idempotencyKey: string;
}>;

type CancellationCommandResult =
  | Readonly<{ accepted: true; state: "CANCEL_REQUESTED" }>
  | Readonly<{
      accepted: false;
      reason: "NOT_FOUND" | "FORBIDDEN" | "NOT_ELIGIBLE";
    }>;

interface CancellationCommandPort {
  requestAtomically(
    command: CancelOrderCommand
  ): Promise<CancellationCommandResult>;
}

class CancelOrderUseCase {
  constructor(
    private readonly cancellations: CancellationCommandPort
  ) {}

  execute(
    command: CancelOrderCommand
  ): Promise<CancellationCommandResult> {
    return this.cancellations.requestAtomically(command);
  }
}
~~~

Port trên là **hợp đồng**, không phải implementation database đã được chứng minh. `requestAtomically` cần:

- Xác thực actor và quyền với order.
- Đọc lại dữ liệu và đánh giá cùng policy trong một ranh giới nhất quán.
- Chống cập nhật đồng thời không hợp lệ.
- Ghi một yêu cầu hủy có định danh, bảo vệ retry/idempotency.
- Lưu refund intent nếu cần theo một cơ chế bền vững.
- Trả kết quả thể hiện đúng trạng thái, không khẳng định hoàn tiền đã hoàn tất.

Tách preview/command là một cải tiến **ngữ nghĩa và ownership**, không tự sửa độ tin cậy của workflow nếu adapter vẫn dùng các lời gọi ghi rời rạc.

## 11. Hide Delegate: giảm phụ thuộc cấu trúc khi consumer cần một câu hỏi

Một biểu hiện đơn giản hơn:

~~~typescript
class OrderReceiptViewBefore {
  constructor(
    public readonly shipment: {
      tracking: { code: string | null };
    }
  ) {}
}

function showTracking(view: OrderReceiptViewBefore): string {
  return view.shipment.tracking.code ?? "Chưa có mã vận đơn";
}
~~~

Nếu presenter chỉ cần “mã theo dõi là gì?”, có thể thiết kế một method hoặc projection có contract rõ:

~~~typescript
type TrackingView = Readonly<{
  trackingCode: string | null;
}>;

function showTracking(view: TrackingView): string {
  return view.trackingCode ?? "Chưa có mã vận đơn";
}
~~~

Đây là cách **không phơi cấu trúc lồng** qua ranh giới UI. Một adapter chịu trách nhiệm map dữ liệu nguồn sang `TrackingView`; khi đối tác đổi từ `tracking.code` sang `trackingNumber`, chỉ mapper cần đổi.

Nếu object domain thực sự sở hữu thông tin này, một phương thức kiểu `order.trackingCodeSnapshot()` cũng có thể hợp lý. Nhưng không nên tạo hàng chục getter chuyển tiếp vô nghĩa chỉ để “hết dấu chấm”. **Hide Delegate** hữu ích khi nó bảo vệ một ranh giới có giá trị, không phải khi thêm một tầng alias không ai cần.

### 11.1. Rủi ro tạo Middle Man

~~~typescript
class OrderFacade {
  constructor(private readonly order: Order) {}

  getId(): string { return this.order.id; }
  getStatus(): string { return this.order.statusSnapshot; }
  // Nếu mọi method chỉ chuyển tiếp, chưa chắc facade đem lại giá trị.
}
~~~

Nếu facade đang giữ public API ổn định, nó có thể có giá trị. Nếu chỉ chuyển tiếp không có hợp đồng riêng, có thể tạo **Middle Man** và làm luồng code khó theo. Chọn refactoring theo trách nhiệm thật.

## 12. Encapsulate Field: khác biệt giữa che thuộc tính và bảo vệ bất biến

Đổi:

~~~typescript
order.status = "CANCELLED";
~~~

thành:

~~~typescript
order.setStatus("CANCELLED");
~~~

chưa chắc cải thiện thiết kế. Nếu setter chấp nhận mọi giá trị không cần kiểm tra, caller vẫn quyết định vòng đời đơn.

Một operation có nghĩa hơn:

~~~typescript
const intent = order.requestCancellation();
~~~

Operation thể hiện **hành động nghiệp vụ** và có thể bảo vệ điều kiện trước khi đổi trạng thái. Nó hạn chế số nơi có quyền tự ghép điều kiện.

### 12.1. Getter trả reference mutable cũng làm lộ quyền ghi

~~~typescript
class CustomerProfileBefore {
  private readonly preferences = {
    locale: "vi-VN",
    notifications: { email: true }
  };

  getPreferences() {
    return this.preferences;
  }
}

const profile = new CustomerProfileBefore();
profile.getPreferences().notifications.email = false;
// Trạng thái nội bộ đã bị đổi qua getter.
~~~

Dù trường `preferences` private, caller đã nhận một tham chiếu tới object con mutable. Một hướng khác:

~~~typescript
type PreferenceSnapshot = Readonly<{
  locale: string;
  emailEnabled: boolean;
}>;

class CustomerProfile {
  private locale = "vi-VN";
  private emailEnabled = true;

  getPreferenceSnapshot(): PreferenceSnapshot {
    return {
      locale: this.locale,
      emailEnabled: this.emailEnabled
    };
  }

  changeEmailPreference(enabled: boolean): void {
    this.emailEnabled = enabled;
  }
}
~~~

Ở đây snapshot chỉ có primitive nên không lộ object con mutable. Với object phức tạp, cần immutable representation hoặc defensive copying phù hợp. `Readonly` trong TypeScript **chủ yếu là kiểm tra ở compile time**, không phải bảo vệ runtime của toàn bộ object graph.

### 12.2. Đừng đưa mọi validation lên mọi setter

Đối với dữ liệu hạ tầng, mapper có thể cần gán field khi deserialize. Thay mọi phép gán bằng method domain có thể làm ORM/hydration khó hiểu. Nên phân biệt **đường rehydrate dữ liệu** và **đường thực hiện hành vi nghiệp vụ**.

## 13. Move Method và Extract Class: đặt hành vi theo lý do thay đổi

Một method có thể đang “ghen tị dữ liệu” với `Order` vì chỉ đọc nhiều field của order để ra một quyết định. **Move Method** là ứng viên khi:

- Hành vi dựa chủ yếu vào state và bất biến của chính `Order`.
- `Order` có đủ thông tin để quyết định mà không phải tự gọi database/gateway.
- Chuyển method vào entity làm giảm những nơi có thể bỏ qua quy tắc.
- Hành vi có cùng lý do thay đổi với vòng đời của order.

Nhưng nếu một phương thức cần dữ liệu của nhiều thành phần như quyền actor, chính sách hoàn tiền, loại payment gateway và trạng thái carrier hiện hành, không nên nhồi hết vào `Order`.

### 13.1. Khi nên có domain policy riêng

Một `CancellationPolicy` hoặc hàm `assessCancellation` phù hợp khi:

- Quy tắc được dùng ở cả preview và command.
- Cần mô tả input tối thiểu theo khái niệm.
- Muốn test điều kiện độc lập với persistence.
- Có những biến thể policy theo sản phẩm/đất nước/version.

Trong code ghi, command vẫn phải đánh giá lại theo trạng thái nhất quán. Việc chia sẻ rule không cho phép dùng **kết quả preview cũ** như chứng cứ lúc commit.

### 13.2. Khi nên Extract Class

Nếu `Order` cùng lúc có shipping calculations, loyalty points, PDF invoice rendering, payment gateway, email notification và cancellation state, chuyển tiếp mọi phương thức xâm nhập vào entity có thể biến nó thành **Large Class**. Cần phân định:

| Trách nhiệm | Vị trí có thể hợp lý |
| --- | --- |
| Chuyển trạng thái yêu cầu hủy | Order domain/aggregate |
| Điều kiện hoàn tiền theo hợp đồng phức tạp | RefundPolicy/domain service |
| Mapping trạng thái hãng vận chuyển | CarrierAdapter |
| Lấy trạng thái giao mới nhất | Application use case/fulfillment port |
| Thực hiện refund qua API | Payment gateway adapter |
| Ghi đơn và outbox | Transactional repository/workflow |
| Hiển thị nút hủy | Read model/presenter dựa trên assessment |
| Email thông báo hủy | Notification handler |

Tách trách nhiệm không có nghĩa tách thành microservice. Nhiều thành phần có thể cùng nằm trong một module với interface rõ.

## 14. Giới hạn của Tell, Don't Ask

Nguyên tắc **Tell, Don't Ask** thường gợi ý: thay vì lấy hàng loạt state rồi quyết định thay object khác, hãy yêu cầu object thực hiện hành vi có nghĩa.

So sánh:

~~~typescript
if (order.statusSnapshot === "PLACED") {
  // Caller muốn tự sửa trạng thái.
}
~~~

với:

~~~typescript
order.requestCancellation();
~~~

Trường hợp thứ hai có thể tốt hơn **nếu Order thực sự sở hữu chuyển trạng thái**.

Nhưng không nên hiểu “không được hỏi dữ liệu”:

- UI cần đọc state để hiển thị.
- Analytics cần read model có schema rõ.
- Đối tác tích hợp cần DTO/event version.
- Hàm thuần trong data-oriented programming có thể nhận immutable record và quyết định qua một policy tập trung.

**Một mô hình immutable data + pure functions không tự là Inappropriate Intimacy.** Rủi ro nằm ở việc nhiều nơi có thể tự quyết định hoặc chỉnh sửa cùng một bất biến mà không có nguồn trách nhiệm rõ.

## 15. Thế nào là ranh giới dữ liệu hợp lệ?

| Loại object | Truy cập field có thường hợp lý? | Điều cần bảo vệ |
| --- | --- | --- |
| **DTO / API request-response** | Có, vì mục đích là truyền dữ liệu | Schema, versioning, validation |
| **Persistence row / ORM record** | Có ở repository/mapper | Không làm schema hạ tầng rò vào domain |
| **Event payload** | Có ở event consumer | Event version, semantics, backward compatibility |
| **CQRS read model** | Có ở query/presenter | Không biến read model thành nơi ghi domain |
| **Immutable value object** | Có thể, nếu field công khai là contract | Bất biến và ý nghĩa giá trị |
| **Domain entity / aggregate** | Cần cẩn thận với state mutable | Quy tắc chuyển trạng thái, identity, consistency |
| **Adapter response bên ngoài** | Có ở adapter mapping | Không để schema đối tác lan tới mọi service |
| **Composition root** | Có thể biết nhiều dependency để lắp ráp | Không cho domain tự truy cập service locator mọi nơi |

### 15.1. DTO không cần hành vi domain

~~~typescript
type CancelOrderResponseDto = Readonly<{
  orderId: string;
  cancellationState: "REQUESTED" | "REJECTED";
  reason: string | null;
}>;
~~~

Một DTO như vậy có thể chỉ có field và vẫn có trách nhiệm rõ ràng. Không nên thêm `executeRefund` vào response DTO để tránh một nhãn “Data Class”.

### 15.2. Nguy cơ trả thẳng persistence entity qua API

Nếu controller serialize trực tiếp `LegacyOrder`, client có thể nhìn thấy `capture.transactionId`, `amountVnd`, `trackingCode` và các trường sau này chưa từng định công khai. Refactor schema persistence có thể trở thành breaking change, thậm chí lộ thông tin không cần thiết.

Dùng DTO/map có chủ đích giúp chỉ xuất dữ liệu và quyền mà client thực sự cần. Điều đó không thay thế authorization và kiểm soát dữ liệu nhạy cảm; nó chỉ làm **bề mặt contract rõ hơn**.

## 16. Hạn chế phụ thuộc khi tích hợp hệ thống bên ngoài

Không nên để domain service đọc sâu response của payment gateway:

~~~typescript
function wasCaptured(rawGatewayResponse: any): boolean {
  return rawGatewayResponse.payment.details.capture.result.code === "OK";
}
~~~

Đoạn `any` và schema lồng là minh họa một dependency mong manh. Khi đối tác đổi tên field hoặc mã trạng thái, nhiều service có thể phải sửa.

Adapter nên chuyển về một khái niệm domain rõ:

~~~typescript
type CaptureResult = Readonly<
  | { state: "CAPTURED"; transactionId: string; amountVnd: number }
  | { state: "DECLINED"; reason: string }
>;

function mapCaptureResult(raw: unknown): CaptureResult {
  // Ví dụ adapter: validate những trường được dùng.
  // Schema thực tế phải khớp hợp đồng từng nhà cung cấp.
  if (
    typeof raw !== "object" ||
    raw === null ||
    !("resultCode" in raw)
  ) {
    throw new Error("Invalid gateway response");
  }

  const code = raw.resultCode;
  if (code === "DECLINED") {
    return {
      state: "DECLINED",
      reason: "Provider declined payment"
    };
  }

  if (code !== "OK") {
    throw new Error("Unknown capture result");
  }

  if (
    !("transactionId" in raw) ||
    typeof raw.transactionId !== "string" ||
    raw.transactionId.length === 0 ||
    !("amountVnd" in raw) ||
    typeof raw.amountVnd !== "number" ||
    !Number.isSafeInteger(raw.amountVnd) ||
    raw.amountVnd < 0
  ) {
    throw new Error("Invalid captured payment data");
  }

  return {
    state: "CAPTURED",
    transactionId: raw.transactionId,
    amountVnd: raw.amountVnd
  };
}
~~~

Mapper minh họa chuyển hai mã trạng thái đã biết thành **CaptureResult** có nghĩa nghiệp vụ, từ chối response thiếu dữ liệu thay vì tự đoán `transactionId` hoặc `amountVnd`. Với sản phẩm thật, vẫn cần kiểm chứng hợp đồng nhà cung cấp, kết quả chưa xác định, những giá trị tiền hợp lệ, chữ ký và test contract cho các phiên bản API.

Một adapter có thể phải biết sâu cấu trúc provider vì **nó chịu trách nhiệm chuyển đổi schema của provider**. Inappropriate Intimacy phát sinh khi mọi use case cùng biết những cấu trúc ấy thay vì đi qua adapter.

## 17. Bảo vệ contract khi refactor giữa các module

Refactoring nội bộ không tự cho phép thay:

- JSON API hoặc tên field đã cam kết.
- Event schema và version đang được consumer khác đọc.
- Dependency injection token, plugin registry hoặc dynamic import.
- Database column/schema đã có dữ liệu lịch sử.
- Exception/error code mà client dựa vào.
- Thứ tự tác dụng phụ liên quan tới trạng thái giao dịch.

Ví dụ, nếu `LegacyOrderRepository` hiện được dùng trong nhiều module, có thể chuyển dần:

1. Tạo `CancellationFactsReader`/domain policy với contract hẹp.
2. Đổi một caller có test sang assessment mới.
3. Giữ API cũ qua adapter nếu vẫn còn consumer hợp lệ.
4. Chuyển các caller tiếp theo.
5. Đổi đường ghi sang domain command sau khi kiểm tra transaction.
6. Chỉ loại bỏ kiểu/field cũ khi dữ liệu, consumer và cam kết tương thích đã được xác minh.

Không nên giữ wrapper mãi nếu không còn lý do; nhưng cũng không xóa API public chỉ vì lớp mới đã xuất hiện.

## 18. Dữ liệu lịch sử và version của trạng thái nội bộ

Giả sử dữ liệu cũ lưu:

~~~json
{
  "id": "order-old",
  "status": "PLACED",
  "payment": {
    "capture": {
      "state": "CAPTURED",
      "transactionId": "txn-old",
      "amountVnd": 250000
    }
  },
  "fulfillment": {
    "shipment": {
      "state": "NOT_DISPATCHED",
      "trackingCode": null
    }
  }
}
~~~

Sau khi đổi model, hệ thống có thể lưu `dispatch.handedOverAtEpochMs` thay cho `shipment.state`. Không được đơn giản xóa bộ đọc định dạng cũ nếu còn archive, replay, refund, audit hoặc job nhập dữ liệu lịch sử.

### 18.1. Tách dữ liệu đã ghi với chính sách hiện hành

- **Schema version**: bản ghi được lưu theo định dạng nào?
- **Policy version**: đơn được tạo hoặc được quyết định theo quy tắc nào?
- **Snapshot tại thời điểm ghi**: tổng tiền, trạng thái vận chuyển, phí đã chốt có được lưu không?
- **Migration rule**: khi đọc bản cũ, mapper chuyển nghĩa như thế nào mà không bịa dữ liệu?

Ví dụ, một bản ghi có `trackingCode = null` không chứng minh chắc chắn đơn **chưa được bàn giao** nếu mô hình cũ có các trạng thái khác. Đừng suy trạng thái nghiệp vụ từ sự vắng mặt của một field mà chưa kiểm chứng.

### 18.2. DTO, mapper và version giúp giảm intimacy

Domain có thể dùng `ShipmentStatus` với tên mang nghĩa nghiệp vụ, trong khi adapter nhận `shipment_state` hoặc `handed_over_at` từ schema khác nhau. Bên ngoài domain, mapper biết chi tiết; bên trong domain, policy dùng khái niệm đã chuẩn hóa.

Đây không phải mục tiêu “không ai được biết schema”, mà là **mỗi chi tiết được biết tại ranh giới có trách nhiệm phù hợp**.

## 19. Kiểm thử policy: xác nhận một nguồn quyết định

Với `assessCancellation` ở trên, Jest có thể kiểm tra ma trận cốt lõi:

~~~typescript
describe("assessCancellation", () => {
  const base: CancellationFacts = {
    orderStatus: "PLACED",
    shipmentState: "NOT_DISPATCHED",
    paymentState: "UNPAID"
  };

  it("allows cancellation before dispatch without refund", () => {
    expect(assessCancellation(base)).toEqual({
      allowed: true,
      requiresRefund: false
    });
  });

  it("requires refund when captured", () => {
    expect(assessCancellation({
      ...base,
      paymentState: "CAPTURED"
    })).toEqual({
      allowed: true,
      requiresRefund: true
    });
  });

  it("rejects a dispatched order", () => {
    expect(assessCancellation({
      ...base,
      shipmentState: "DISPATCHED"
    })).toEqual({
      allowed: false,
      reason: "ALREADY_DISPATCHED"
    });
  });

  it("rejects an already-refunded order", () => {
    expect(assessCancellation({
      ...base,
      paymentState: "REFUNDED"
    })).toEqual({
      allowed: false,
      reason: "ALREADY_REFUNDED"
    });
  });

  it("rejects an already-cancelled order", () => {
    expect(assessCancellation({
      ...base,
      orderStatus: "CANCELLED"
    })).toEqual({
      allowed: false,
      reason: "ORDER_NOT_PLACED"
    });
  });
});
~~~

Test không cần dựng `order.fulfillment.shipment.trackingCode` hoặc mock payment gateway. Đó là dấu hiệu **contract của policy đủ hẹp cho nhiệm vụ**. Nó không tự chứng minh toàn bộ workflow hủy đơn an toàn.

### 19.1. Test transition trên domain object

~~~typescript
describe("Order.requestCancellation", () => {
  it("transitions to requested and returns refund intent", () => {
    const order = new Order(
      "o-1",
      "PLACED",
      "NOT_DISPATCHED",
      "CAPTURED"
    );

    const intent = order.requestCancellation();

    expect(intent).toEqual({
      orderId: "o-1",
      requiresRefund: true
    });
    expect(order.statusSnapshot).toBe("CANCEL_REQUESTED");
  });

  it("does not mutate an ineligible order", () => {
    const order = new Order(
      "o-2",
      "PLACED",
      "DISPATCHED",
      "UNPAID"
    );

    expect(() => order.requestCancellation())
      .toThrow("ALREADY_DISPATCHED");

    expect(order.statusSnapshot).toBe("PLACED");
  });

  it("does not accept a second request on the same object", () => {
    const order = new Order(
      "o-3",
      "PLACED",
      "NOT_DISPATCHED",
      "UNPAID"
    );

    order.requestCancellation();
    expect(() => order.requestCancellation())
      .toThrow("ORDER_NOT_PLACED");
  });
});
~~~

Test bảo vệ trạng thái **trong một instance**. Nó không kiểm tra hai process cùng load `PLACED` rồi lưu. Muốn chống cập nhật cạnh tranh, cần test repository/transaction với version/locking tương ứng.

### 19.2. Đừng khóa chặt test vào private field

Thay vì assert rằng entity đã đặt `_status` ở một địa chỉ nội bộ hoặc mock mọi getter, hãy kiểm tra behavior quan sát được như `statusSnapshot`, kết quả assessment và intent. Những test quá gắn vào cấu trúc dễ bị vỡ dù behavior không đổi — đúng điều bài học muốn giảm.

## 20. Integration test: còn những thứ method đơn lẻ không bảo đảm

Ma trận kiểm chứng cho đường ghi:

| Tình huống | Hành vi cần giữ/đạt | Tầng test |
| --- | --- | --- |
| Đơn `PLACED`, chưa dispatch, chưa thu tiền | Ghi yêu cầu hủy; không tạo refund intent | Domain + transaction |
| Đơn đã thu tiền | Ghi yêu cầu hủy và refund intent đúng một lần | Transaction/outbox |
| Đơn đã dispatch | Từ chối, không ghi thay đổi | Transaction |
| Hai request hủy cùng đơn | Không tạo hai yêu cầu hoặc hai refund | Concurrency + idempotency |
| Shipment đổi sang dispatched ngay trước commit | Không hủy bằng assessment cũ | Concurrency/integration |
| Refund gateway timeout sau commit | Có thể retry an toàn theo idempotency | Failure integration |
| Outbox publish thất bại | Trạng thái và intent còn được phục hồi/retry | Reliability integration |
| Không có quyền hủy | Không lộ trạng thái nhạy cảm hoặc cho phép ghi | Auth/API |
| Dữ liệu đơn phiên bản cũ | Mapper đọc đúng và không bịa trạng thái | Migration/contract |
| Client API cũ đang sử dụng | Hợp đồng được giữ hoặc chuyển version có kế hoạch | Consumer contract |

**Một bộ unit test policy xanh không thay thế test transaction và consumer.** Đóng gói chi tiết nội bộ giúp hệ thống dễ hiểu hơn, nhưng sự nhất quán xuyên hệ thống vẫn là bài toán riêng.

## 21. Thước đo và dấu hiệu: dùng để tìm, không dùng để kết án

| Tín hiệu | Điều có thể gợi ý | Giới hạn |
| --- | --- | --- |
| Số chuỗi truy cập kiểu `a.b.c.d` | Consumer biết nhiều tầng object | Fluent API/DTO có thể chủ đích |
| Số service ghi vào field của entity khác | Bất biến có thể bị bỏ qua | ORM/mapper có thể có quyền ghi hợp lệ |
| Số bản sao điều kiện nghiệp vụ | Rule bị phân tán | Điều kiện giống cú pháp chưa chắc cùng nghĩa |
| Fan-out của một service | Service biết nhiều dependency | Orchestrator có thể cần nhiều port |
| Change coupling | Một đổi field kéo theo nhiều module | Đổi contract công khai có thể hợp lệ |
| Churn của cấu trúc domain | Nội bộ đổi thường xuyên, caller khó ổn định | Churn tự nó chưa chứng minh smell |
| Số fixture dựng graph sâu | Test lệ thuộc cấu trúc nội bộ | Test integration có thể cần data thật |
| Lỗi UI/backend bất đồng | Điều kiện được diễn giải ở nhiều nơi | Cũng có thể do stale read |
| Số direct setter trên state nhạy cảm | Quyền ghi rộng | Setter có validation/đường mapping có thể hợp lệ |
| Vùng ảnh hưởng của đổi schema | Boundary có được cô lập không? | Migration/contract thật vẫn cần cập nhật |

Không có ngưỡng phổ quát kiểu “trên ba dấu chấm là vi phạm Law of Demeter”. Một mã mapper có thể có nhiều truy cập sâu **vì nó đang chuyển đổi schema bên ngoài**; một câu `order.status = "PAID"` ngắn lại có thể bỏ qua bất biến quan trọng.

### 21.1. Mẫu phiếu chẩn đoán

| Trường | Ví dụ |
| --- | --- |
| Use case | Hủy đơn chưa bàn giao |
| Đường truy cập nghi vấn | `order.fulfillment.shipment.state` |
| Consumer đang đọc/ghi | Cancellation service và support presenter |
| Tri thức đang bị phân tán | Điều kiện hủy theo đơn, shipment, payment |
| Dấu hiệu lỗi | UI cho hủy nhưng backend từ chối |
| Tác động khi model đổi | Nhiều caller phải sửa cùng cấu trúc |
| Refactoring ứng viên | Assessment policy + operation requestCancellation |
| Cần giữ | Kết quả đánh giá, lỗi, hợp đồng API, trạng thái lịch sử |
| Rủi ro còn lại | Race với bàn giao, retry refund, authorization |
| Test kiểm chứng | Policy matrix, domain transition, command transaction |
| Quyết định tạm | Chuyển một luồng có test, giữ adapter cũ khi cần |

## 22. Quy trình refactoring từng phần

### Bước 1 — Xác định quyết định đang bị đưa ra ở đâu

Chọn một ticket hoặc lỗi cụ thể. Ví dụ: “UI và backend phải có cùng chính sách cho phép yêu cầu hủy”. Đừng bắt đầu bằng việc cấm `public` toàn repository.

### Bước 2 — Liệt kê người gọi và mức hiểu biết nội bộ

Tìm nơi đọc `payment.capture`, `fulfillment.shipment` và nơi gán `order.status`. Đọc cả truy cập tĩnh, ORM mapping, serializer, plugin, job hoặc consumer ngoài khi liên quan. Phân biệt caller **cần hiển thị** và caller **ra quyết định/ghi trạng thái**.

### Bước 3 — Ghi hành vi và bất biến hiện tại

Lập bảng case: trạng thái đơn, shipment, payment, kết quả cho phép hủy và refund intent. Ghi lỗi và side effect; đặt characterization tests nếu hành vi chưa có tài liệu. Nếu phát hiện bug, tách điều kiện sửa bug khỏi refactoring bảo toàn hành vi.

### Bước 4 — Chọn chủ sở hữu hợp lý

- Chuyển trạng thái đơn → domain entity/aggregate.
- Chính sách hủy theo thông tin nghiệp vụ → domain policy/transition function.
- Trạng thái hãng giao hàng → adapter/fulfillment boundary.
- Gọi payment/refund → payment adapter và workflow.
- Hiển thị → DTO/read model từ assessment.

Chỉ di chuyển những hành vi thật sự thuộc trách nhiệm được chọn.

### Bước 5 — Giới thiệu contract hẹp

Tạo `CancellationFacts`, `CancellationAssessment` hoặc operation có tên. Không đưa toàn bộ `EverythingContext` vào policy rồi tiếp tục đọc sâu hơn ở đó. Nếu thực sự cần thêm một dữ liệu, làm rõ lý do.

### Bước 6 — Chuyển một consumer có test

Cho support presenter dùng assessment thay vì tự ghép điều kiện. Xác minh UI chỉ dùng assessment như trạng thái tham khảo; command vẫn kiểm tra lại trong transaction.

### Bước 7 — Đóng đường ghi trực tiếp

Khi use case hủy đã dùng operation/command đúng, hạn chế setter/gán trực tiếp trong domain. Đảm bảo mapper và dữ liệu cũ vẫn có đường rehydrate hợp lệ, không âm thầm từ chối bản ghi lịch sử.

### Bước 8 — Cố định transaction và idempotency theo nghĩa vụ

Kiểm tra request trùng, refund trùng, shipment đổi trạng thái, outbox và actor permissions. Không giả định chỉ vì entity có private field mà hệ thống phân tán đã nhất quán.

### Bước 9 — Đọc lại diff và tác động thay đổi

Một thay đổi trong model shipment còn buộc UI sửa không? Policy thay có làm payment adapter bị ảnh hưởng ngoài ý muốn không? Test có bảo vệ behavior thay vì private field không? **Đánh giá chất lượng theo quyền sở hữu trách nhiệm và phạm vi ảnh hưởng**, không theo số getter bị xóa.

## 23. Những sai lầm thường gặp

### Sai lầm 1 — Cấm mọi chuỗi nhiều dấu chấm

DTO, JSON, fluent API và adapter có thể cần truy cập cấu trúc con. Đánh giá ý nghĩa hợp đồng và quyền quyết định, không chỉ cú pháp.

### Sai lầm 2 — Đổi field thành getter/setter nhưng không thay quyền điều khiển

`order.getPayment().getCapture().setState(...)` vẫn cho caller quyết định thay model nội bộ. Đóng gói chỉ có ý nghĩa khi bảo vệ bất biến và giảm phụ thuộc.

### Sai lầm 3 — Dời mọi logic vào một God Object

Đưa pricing, shipping, payment gateway, email và report vào `Order` để “Tell, Don't Ask” có thể biến nó thành Large Class. Đặt trách nhiệm theo lý do thay đổi.

### Sai lầm 4 — Giấu phụ thuộc trong Service Locator hoặc AppContext

Một `CancellationPolicy` gọi `AppContext.getPayment()`, `getShipping()` và `getDb()` vẫn biết quá nhiều, chỉ khác cú pháp. Dùng input và port hẹp.

### Sai lầm 5 — Trả mutable nested object rồi nghĩ đã encapsulate

Getter có thể trả tham chiếu cho caller chỉnh dữ liệu. Cân nhắc snapshot, immutable value hoặc operation đổi state có kiểm tra.

### Sai lầm 6 — Chỉ kiểm tra ở UI rồi tin kết quả khi ghi

Assessment có thể lỗi thời do shipment/payment thay. Command cần xác minh lại với state nhất quán và kiểm soát concurrency.

### Sai lầm 7 — Chuyển rule nhưng đổi thứ tự side effect

Ghi `CANCEL_REQUESTED`, gọi refund và phát event ở các thứ tự khác nhau có thể tạo các trạng thái lỗi khác nhau. Refactoring không tự cho phép đổi workflow; cần test/thiết kế riêng khi thay.

### Sai lầm 8 — Bỏ qua consumer của field cũ

Client/API, event, báo cáo và dữ liệu lịch sử có thể dựa vào field. Dùng versioned DTO/mapper và migration khi thay schema có cam kết.

### Sai lầm 9 — Tạo facade chỉ chuyển tiếp cho mọi getter

Nếu mỗi accessor chỉ gọi accessor sâu khác mà không bảo vệ contract, ta có thể tạo **Middle Man** khó hiểu. Chọn projection hoặc method có ngữ nghĩa thật.

### Sai lầm 10 — Gộp hai policy tình cờ giống nhau

Chính sách hủy đơn mới và hoàn tiền đơn lịch sử có thể khác phiên bản/hợp đồng. Không gộp chỉ vì cùng kiểm tra `payment.state`; cần hiểu nghĩa nghiệp vụ.

### Sai lầm 11 — Dùng `private` như bằng chứng đã an toàn

`private` giúp giới hạn truy cập ở TypeScript, nhưng snapshot stale, transaction, quyền người dùng và dữ liệu bị ghi qua đường khác vẫn có thể gây lỗi. Cần test ở ranh giới thực.

### Sai lầm 12 — Refactor chỉ dựa vào số file cùng thay đổi

Nhiều bounded context có thể chính đáng đổi khi thêm quy trình nghiệp vụ mới. Phân biệt phần đổi vì **hợp đồng mới** với phần đổi do **caller biết chi tiết nội bộ không cần thiết**.

### Sai lầm 13 — Biến domain model thành bản sao của schema đối tác

Nếu domain dùng tên field `gateway.details.capture.result.code`, mỗi lần nhà cung cấp đổi API có thể lan tới toàn bộ hệ thống. Adapter nên map sang khái niệm domain rõ.

### Sai lầm 14 — Chỉ test giá trị trả về, quên quyền ghi và side effect

Một test `canCancel === true` không chứng minh rằng cancel command không hoàn tiền hai lần hoặc không hủy đơn đã giao. Cần test transition và integration/failure modes.

## 24. Bài tập thực hành

### Bài A — Chuỗi getter vẫn thân mật không phù hợp?

~~~typescript
const refunded = order.getPayment()
  .getCapture()
  .getRefund()
  .isComplete();
~~~

**Câu hỏi:** Có thể kết luận smell chỉ vì ba getter không?

**Gợi ý:** Không. Xác định consumer đang làm gì. Nếu chỉ trình bày DTO/read model, có thể là API được định nghĩa. Nếu dùng kết quả để tự quyết hoàn tiền hoặc hủy đơn, cần xem policy/operation sở hữu quy tắc và khả năng giấu cấu trúc nội bộ.

### Bài B — Support UI thiếu điều kiện

UI hiện nút hủy khi order `PLACED` và shipment chưa dispatch, nhưng backend còn từ chối khi payment đã refunded.

**Gợi ý:** Có cùng chính sách nhưng hai nguồn quyết định lệch. Dùng assessment policy chung theo input tối thiểu; backend phải đánh giá lại khi commit, không tin UI.

### Bài C — Getter trả object con mutable

`order.getShipment()` trả nguyên object, và caller gán `shipment.state = "NOT_DISPATCHED"`.

**Gợi ý:** Getter làm lộ khả năng ghi, dù field gốc private. Trả snapshot hoặc expose operation có kiểm tra; xem ai thật sự sở hữu transition của shipment.

### Bài D — DTO có nhiều field

Controller nhận JSON `order.customer.address.city` và đưa vào mapper tạo response.

**Gợi ý:** Không tự là smell. DTO và mapper có thể được thiết kế để đọc schema. Cần xem trường dữ liệu có đúng hợp đồng không, validation/authorization và liệu schema ngoài có lan tới domain.

### Bài E — Đổi schema shipment làm nhiều file lỗi

Fulfillment team đổi `shipment.state` sang `dispatch.handedOverAt`, khiến cancellation, reporting, notification, support UI và refund worker đều sửa.

**Gợi ý:** Điều tra nơi nào phụ thuộc vào chi tiết không cần thiết. Domain có thể dùng trạng thái chuẩn hóa; mapper/adapter chứa biến đổi schema, read model bảo vệ contract consumer.

### Bài F — Move Method hay domain policy?

Một hàm đánh giá hủy cần trạng thái order, shipment, payment và cả quyền actor từ hệ thống IAM.

**Gợi ý:** Đặt bất biến vòng đời đơn ở entity/policy; quyền actor thuộc authorization boundary. Không nhất thiết di chuyển toàn bộ hàm vào `Order` rồi cho entity gọi IAM.

### Bài G — Policy đánh giá đúng nhưng hai request hủy cùng lúc

Hai process cùng đọc order `PLACED` và gọi `requestCancellation` trong hai object riêng.

**Gợi ý:** Entity bảo vệ mỗi object trong bộ nhớ, không ngăn ghi trùng giữa process. Cần version/lock/unique/idempotency và integration test transaction.

### Bài H — Facade chỉ forward

Nhóm tạo `OrderFacade.getPaymentState()` và `getShipmentState()` để thay chuỗi field, nhưng mọi caller vẫn tự ghép rule.

**Gợi ý:** Chưa tập trung trách nhiệm quyết định. Có thể vẫn là Inappropriate Intimacy qua một Middle Man. Nên expose operation/assessment có nghĩa theo use case.

### Bài I — Historical event payload

Consumer phải đọc event v1 có `payment.capture.state` và event v2 có `payment.status`.

**Gợi ý:** Dùng event-version adapter/mapper với contract domain chung; không tự xóa parser v1 nếu dữ liệu còn được replay. Việc adapter đọc sâu field là trách nhiệm hợp lệ.

### Bài J — Mutable value trong getter

`getPreferences()` trả object có `notifications.email` mutable. Caller chỉnh trực tiếp.

**Gợi ý:** Có alias làm lọt quyền ghi. Dùng snapshot có primitive/defensive copy thích hợp và operation `changeEmailPreference` hoặc hàm chuyển trạng thái có policy.

### Bài K — Dùng chỉ số đếm dấu chấm

Analyzer báo 120 biểu thức có hơn ba dấu chấm; team dự định tạo getter cho tất cả.

**Gợi ý:** Chỉ số giúp tìm ứng viên. Phân loại DTO/mapper/fluent API với domain logic; ưu tiên nơi có lỗi, change coupling, state mutation hoặc cùng rule bị sao chép. Không refactor toàn bộ chỉ để giảm metric.

### Bài L — Domain entity biết payment gateway

`Order.cancel()` trực tiếp gọi REST API đối tác, ghi database rồi gửi email vì đội muốn “mọi logic hủy trong Order”.

**Gợi ý:** Có nguy cơ God Object và transaction/I/O sai ranh giới. Để entity/policy bảo vệ quyết định và state transition; use case/adapter điều phối side effect với retry/idempotency.

## 25. Checklist chẩn đoán và refactoring

- [ ] Tôi mô tả được **trách nhiệm thật** của hai thành phần đang phụ thuộc nhau.
- [ ] Tôi biết truy cập field là để **đọc DTO**, **chuyển schema**, **quyết định domain** hay **ghi state**.
- [ ] Tôi không kết luận Inappropriate Intimacy chỉ từ số dấu chấm hoặc số getter.
- [ ] Tôi đã tìm những nơi đọc `object.child.field` và **những nơi tự ghép cùng quy tắc**.
- [ ] Tôi kiểm tra đường gán field, nested mutable reference và setter không bảo vệ bất biến.
- [ ] Tôi biết schema/logic nào có quyền thay đổi độc lập mà consumer không cần biết.
- [ ] Tôi phân biệt Feature Envy, Message Chains, Data Class và Duplicate Code theo ngữ cảnh.
- [ ] Tôi có test đặc trưng cho hành vi hiện tại, kể cả đường lỗi và trạng thái lịch sử.
- [ ] Tôi chọn đúng chủ sở hữu: domain entity, domain policy, read model, adapter hoặc application use case.
- [ ] Tôi cân nhắc Move Method, Encapsulate Field, Hide Delegate hay Extract Class theo trách nhiệm.
- [ ] Tôi không thay mọi field bằng getter/setter hình thức rồi cho caller tiếp tục quyết định.
- [ ] Tôi không nhồi mọi logic liên quan entity vào một God Object.
- [ ] API và event schema công khai được bảo vệ bằng mapper/version/contract test khi cần.
- [ ] Tôi bảo đảm assessment đọc không thay thế validation tại thời điểm command ghi.
- [ ] Tôi xét transaction, concurrency, idempotency và side effect ngoài domain model.
- [ ] Tôi kiểm tra các client, job, plugin và consumer ngoài repository nếu interface đã phát hành.
- [ ] Tôi phân biệt refactoring giữ hành vi với việc sửa bug hoặc đổi chính sách nghiệp vụ.
- [ ] Sau thay đổi, mỗi consumer biết **ít chi tiết nội bộ hơn**, không chỉ ít dấu chấm hơn.
- [ ] Kết quả được đánh giá theo tính đúng, phạm vi sửa, khả năng test và lý do thay đổi.

## 26. Tổng kết

**Inappropriate Intimacy là vấn đề về ranh giới tri thức và quyền thay đổi**, không phải một cuộc thi loại bỏ dấu chấm. Một consumer cần đọc DTO công khai có thể truy cập field hoàn toàn hợp lý; một service tự sửa `order.status` hoặc tự ghép điều kiện từ `order.payment.capture.state` và `order.fulfillment.shipment.state` có thể đang lấn sang trách nhiệm của đối tượng khác.

Cách giải quyết có căn cứ là **xác định ai sở hữu bất biến, tập trung quyết định vào operation/policy có hợp đồng rõ, chỉ phơi thông tin tối thiểu cần thiết và bảo vệ transaction/consumer liên quan bằng test**. Tránh chuyển trách nhiệm lung tung thành God Object hoặc facade vô nghĩa. Mục tiêu cuối cùng là khi một thành phần đổi cấu trúc nội bộ, những thành phần không chịu trách nhiệm về thay đổi ấy **không phải cùng sửa chỉ vì biết quá nhiều**.
