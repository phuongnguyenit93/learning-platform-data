# Mô hình hóa vòng đời và chuyển trạng thái tường minh

Trong một hệ thống phần mềm, nhiều thao tác chỉ hợp lệ tại một thời điểm nhất định trong vòng đời của đối tượng. Một đơn hàng chỉ được giao sau khi đã xác nhận; một khoản thanh toán chỉ được hoàn sau khi đã thu; một lượt giữ chỗ chỉ được giải phóng khi còn hiệu lực; một yêu cầu chỉ được đóng sau khi đã xử lý hoặc bị từ chối.

Nếu các điều kiện về thứ tự thao tác chỉ nằm trong trí nhớ của người gọi hoặc trong các câu lệnh điều kiện rải rác, các thành phần sẽ phụ thuộc vào nhau theo thời gian. Caller phải biết gọi phương thức nào trước, chờ bao lâu, khi nào được gọi lại và trạng thái nào cho phép thực hiện bước tiếp theo. Đây là một dạng **liên kết thời gian (temporal coupling)**.

Mô hình hóa vòng đời và chuyển trạng thái tường minh giúp đưa những quy tắc này vào hợp đồng. Đối tượng hoặc thành phần sở hữu vòng đời sẽ công bố các trạng thái hợp lệ, điều kiện chuyển trạng thái, tác dụng phụ và kết quả. Các bên cộng tác có thể dựa vào trạng thái và sự kiện rõ ràng thay vì tự suy đoán trình tự nội bộ.

Bài học này trình bày cách mô hình hóa vòng đời bằng state machine, thiết kế transition có điều kiện, bảo vệ bất biến, xử lý thời gian chờ và hết hạn, phối hợp thao tác bất đồng bộ, kiểm soát yêu cầu lặp và cập nhật đồng thời, đồng thời kiểm thử các đường đi hợp lệ và không hợp lệ.

## 1. Vòng đời là gì?

Vòng đời (lifecycle) mô tả các giai đoạn mà một đối tượng, quy trình hoặc tài nguyên trải qua từ khi được tạo đến khi hoàn tất, bị hủy hoặc hết hiệu lực. Mỗi giai đoạn biểu thị điều hệ thống biết về đối tượng và những hành động nào còn được phép.

Ví dụ:

- Đơn hàng được tạo, chờ thanh toán, xác nhận, chuẩn bị, giao và hoàn tất.
- Thanh toán được khởi tạo, chờ ủy quyền, được ủy quyền, đã thu tiền, hoàn một phần hoặc hoàn toàn.
- Lượt giữ chỗ được tạo, còn hiệu lực, được xác nhận, được giải phóng hoặc hết hạn.
- Phiên đăng nhập được tạo, hoạt động, hết hạn hoặc bị thu hồi.
- Tác vụ nền được lên lịch, đang chờ, đang chạy, hoàn thành, thất bại hoặc bị hủy.

Vòng đời không chỉ là một trường status trong database. Nó bao gồm:

- tập trạng thái mà đối tượng có thể ở;
- điều kiện để đi từ trạng thái này sang trạng thái khác;
- hành động được phép trong từng trạng thái;
- tác nhân có quyền yêu cầu transition;
- thời điểm và sự kiện kích hoạt transition;
- tác dụng phụ cần thực hiện;
- cách xử lý lỗi, timeout, retry và cạnh tranh;
- điều kiện kết thúc hoặc lưu trữ đối tượng.

### 1.1. Vì sao cần mô hình hóa tường minh?

Nếu vòng đời không được thể hiện rõ, caller thường phải tự ghi nhớ trình tự:

~~~python
order.create()
payment.authorize()
inventory.reserve()
order.confirm()
shipping.create_label()
~~~

Đoạn mã có thể chạy trong một luồng đơn giản, nhưng các câu hỏi quan trọng vẫn chưa được trả lời:

- Nếu thanh toán bị từ chối thì lượt giữ chỗ có được tạo không?
- Nếu giữ chỗ thất bại sau khi thanh toán đã được ủy quyền thì xử lý thế nào?
- Nếu request timeout sau khi provider đã xử lý thì có được gửi lại không?
- Nếu người dùng hủy đơn trong lúc đang xác nhận thì transition nào thắng?
- Nếu cùng một lệnh được gửi hai lần thì có tạo hai đơn hoặc hai khoản thanh toán không?
- Nếu một bước hoàn tất nhưng bước tiếp theo thất bại thì quy trình ở trạng thái nào?

Một mô hình vòng đời rõ ràng trả lời các câu hỏi này bằng quy tắc có thể kiểm thử, thay vì để từng caller tự quyết định.

### 1.2. Vòng đời của đối tượng và vòng đời của quy trình

Hai phạm vi này có liên quan nhưng không giống nhau:

- **Vòng đời đối tượng:** trạng thái hợp lệ của một thực thể hoặc aggregate, ví dụ Order từ PENDING_PAYMENT sang CONFIRMED.
- **Vòng đời quy trình:** tiến trình phối hợp nhiều thành phần, ví dụ đặt hàng gồm giữ chỗ, thanh toán, xác nhận đơn và tạo yêu cầu vận chuyển.

Một Order có thể ở trạng thái CONFIRMED trong khi quy trình gửi email thông báo vẫn đang chờ. Không nên ép tất cả trạng thái của các hệ thống phụ vào một trường status duy nhất của Order.

Hãy xác định đúng chủ sở hữu cho từng vòng đời. Order sở hữu trạng thái đơn hàng; Payment sở hữu trạng thái thanh toán; Inventory sở hữu lượt giữ chỗ; một workflow hoặc process manager có thể điều phối tiến trình nhiều bước.

## 2. Liên kết thời gian xuất hiện như thế nào?

Temporal coupling xảy ra khi một thao tác chỉ có thể được gọi sau một thao tác khác hoặc trong một khoảng thời gian nhất định, nhưng yêu cầu đó không được thể hiện rõ trong hợp đồng.

### 2.1. Phụ thuộc vào thứ tự gọi

Ví dụ một lớp yêu cầu caller gọi initialize trước khi execute:

~~~python
processor = PaymentProcessor()
processor.configure(credentials)
processor.load_order(order_id)
processor.authorize()
processor.capture()
~~~

Nếu gọi authorize trước load_order, lớp có thể lỗi hoặc xử lý sai. Chữ ký từng phương thức không thể hiện rõ trạng thái chuẩn bị mà nó yêu cầu. Caller phải biết trình tự ngầm.

Có thể giảm sự phụ thuộc này bằng cách:

- nhận dữ liệu bắt buộc ngay trong constructor hoặc command;
- tạo một thao tác cấp cao thực hiện chuỗi bước cần thiết;
- mô hình hóa trạng thái và kiểm tra transition;
- dùng kiểu dữ liệu khác nhau cho các giai đoạn nếu phù hợp;
- trả kết quả tường minh để caller biết bước tiếp theo.

### 2.2. Phụ thuộc vào thời điểm

Ví dụ:

~~~python
reservation = inventory.reserve(sku, quantity)
sleep(2)
order.confirm()
~~~

Caller giả định rằng chờ hai giây là đủ để thao tác giữ chỗ hoàn tất. Đây là giả định mong manh vì độ trễ mạng, tải hệ thống và cách triển khai có thể thay đổi.

Hợp đồng nên trả về kết quả hoặc định danh có thể truy vấn, phát sự kiện khi hoàn tất, hoặc cung cấp thao tác chờ có timeout rõ ràng. Caller không nên dựa vào một khoảng ngủ cố định để suy đoán trạng thái.

### 2.3. Phụ thuộc vào trạng thái ngầm

Một lớp có thể có nhiều boolean:

~~~python
class Order:
    is_paid = False
    is_cancelled = False
    is_shipped = False
    is_refunded = False
~~~

Các cờ có thể tạo ra tổ hợp mâu thuẫn: is_cancelled và is_shipped cùng true; is_refunded true trong khi chưa từng thu tiền; hoặc is_paid và is_refunded cùng false nhưng đơn đã hoàn tất.

Một trạng thái tường minh hoặc mô hình trạng thái có phân loại giúp hạn chế tổ hợp vô nghĩa. Nếu các khía cạnh thực sự độc lập, hãy mô hình hóa chúng thành các state machine riêng thay vì ép tất cả vào một enum khổng lồ.

### 2.4. Phụ thuộc vào việc caller nhớ gọi bước dọn dẹp

Ví dụ:

~~~python
lock = repository.acquire_lock(resource_id)
try:
    perform_work()
finally:
    repository.release_lock(lock)
~~~

Nếu mọi caller phải tự nhớ giải phóng lock, một nhánh lỗi hoặc return sớm có thể làm tài nguyên bị khóa lâu. Có thể dùng context manager, transaction scope hoặc một abstraction quản lý vòng đời tài nguyên để bảo đảm cleanup.

Không phải mọi temporal coupling đều được giải quyết bằng state machine. Một số trường hợp cần quản lý tài nguyên theo phạm vi, transaction, cancellation hoặc cấu trúc async. Điều quan trọng là đưa yêu cầu về thứ tự và thời điểm vào hợp đồng có thể nhìn thấy và kiểm tra.

## 3. State machine: mô hình trạng thái và transition

State machine là mô hình gồm các trạng thái hữu hạn và các chuyển đổi được cho phép giữa chúng. Một transition thường được mô tả bởi:

- trạng thái hiện tại;
- sự kiện hoặc lệnh yêu cầu;
- điều kiện bảo vệ (guard);
- hành động thực hiện;
- trạng thái đích;
- kết quả hoặc sự kiện phát ra.

Có thể biểu diễn một transition:

\[
(S_{current}, E, G) \rightarrow (S_{next}, A)
\]

Trong đó:

- \(S_{current}\): trạng thái hiện tại;
- \(E\): event hoặc command;
- \(G\): điều kiện cần thỏa mãn;
- \(S_{next}\): trạng thái mới;
- \(A\): hành động hoặc tác dụng phụ cần thực hiện.

### 3.1. Ví dụ vòng đời đơn hàng

Một mô hình đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT
    PENDING_PAYMENT --> CONFIRMED: PaymentCaptured
    PENDING_PAYMENT --> CANCELLED: CancelRequested
    PENDING_PAYMENT --> PAYMENT_FAILED: PaymentDeclined
    PAYMENT_FAILED --> PENDING_PAYMENT: RetryPaymentAllowed
    CONFIRMED --> FULFILLING: FulfillmentStarted
    FULFILLING --> SHIPPED: ShipmentDispatched
    SHIPPED --> COMPLETED: DeliveryConfirmed
    CONFIRMED --> CANCEL_REQUESTED: CancelRequested
    FULFILLING --> CANCEL_REQUESTED: CancelRequested
    CANCEL_REQUESTED --> CANCELLED: CancellationCompleted
    COMPLETED --> [*]
    CANCELLED --> [*]
~~~

Đây là một mô hình minh họa. Quy trình thực tế có thể cần thêm trạng thái như PARTIALLY_FULFILLED, RETURN_REQUESTED hoặc REFUND_PENDING. Không nên thêm trạng thái chỉ để phản ánh mọi thao tác kỹ thuật; trạng thái nên biểu thị sự thật có ý nghĩa đối với chủ sở hữu và caller.

### 3.2. Transition hợp lệ và không hợp lệ

Một đơn hàng PENDING_PAYMENT có thể được xác nhận khi thanh toán đã được thu theo chính sách. Đơn hàng CANCELLED không được chuyển ngược sang CONFIRMED chỉ vì một webhook cũ đến muộn.

Ví dụ bảng transition:

| Trạng thái hiện tại | Lệnh/sự kiện | Điều kiện | Trạng thái đích |
|---|---|---|---|
| PENDING_PAYMENT | PaymentCaptured | Khoản thanh toán khớp đơn | CONFIRMED |
| PENDING_PAYMENT | PaymentDeclined | Thanh toán bị từ chối | PAYMENT_FAILED |
| PENDING_PAYMENT | CancelRequested | Chưa có tác dụng phụ không thể đảo ngược | CANCELLED |
| PAYMENT_FAILED | RetryPayment | Chính sách cho phép thử lại | PENDING_PAYMENT |
| CONFIRMED | FulfillmentStarted | Hàng đã sẵn sàng | FULFILLING |
| SHIPPED | DeliveryConfirmed | Có xác nhận giao hàng hợp lệ | COMPLETED |
| CANCELLED | PaymentCaptured | Không được chấp nhận tự động | Không đổi; xử lý ngoại lệ |

Bảng này là một phần của hợp đồng. Nó giúp người viết, người review và người kiểm thử thấy rõ những đường đi được phép.

### 3.3. Trạng thái cuối (terminal state)

Một số trạng thái biểu thị vòng đời đã kết thúc, ví dụ COMPLETED hoặc CANCELLED. Cần xác định:

- trạng thái đó có thể bị thay đổi nữa không;
- có cho phép thao tác bù trừ như refund hoặc reopen không;
- thao tác bù trừ tạo vòng đời mới hay sửa lịch sử cũ;
- sự kiện đến muộn được ghi nhận hoặc bỏ qua như thế nào.

Không nên xóa lịch sử để làm trạng thái trông như chưa từng xảy ra. Với các nghiệp vụ cần kiểm toán, transition bù trừ nên được ghi nhận thành hành động mới có liên kết tới giao dịch trước.

## 4. Chọn trạng thái có ý nghĩa

Trạng thái tốt thể hiện một sự thật mà caller có thể dựa vào. Trạng thái quá kỹ thuật hoặc quá mơ hồ làm hợp đồng khó hiểu.

### 4.1. Tránh trạng thái chung chung

Các trạng thái như ACTIVE, DONE, ERROR hoặc PROCESSING có thể không đủ ngữ nghĩa:

- ACTIVE là đơn hàng còn hiệu lực, thanh toán đang hoạt động hay tài khoản chưa bị khóa?
- DONE là đã tiếp nhận, đã xử lý, đã giao hay đã đối soát?
- ERROR có thể là dữ liệu sai, provider từ chối hay timeout chưa rõ kết quả?
- PROCESSING có nghĩa là đang chạy trong tiến trình nào và ai chịu trách nhiệm tiếp theo?

Hãy chọn tên gắn với khái niệm miền, ví dụ PAYMENT_AUTHORIZED, PAYMENT_CAPTURED, AWAITING_FULFILLMENT hoặc DELIVERY_CONFIRMED.

### 4.2. Không biến mọi thao tác thành trạng thái

Trạng thái không phải nhật ký sự kiện. Nếu đối tượng đã được CONFIRMED, việc gửi email xác nhận là một event hoặc tác dụng phụ, không nhất thiết tạo trạng thái EMAIL_SENT trên cùng Order.

Nếu trạng thái gửi email có vòng đời riêng, hãy mô hình hóa NotificationDelivery riêng. Điều này tránh một enum Order chứa trạng thái của nhiều thành phần không cùng quyền sở hữu.

### 4.3. Tách các vòng đời độc lập

Một đơn hàng có thể có:

- vòng đời đơn hàng;
- vòng đời thanh toán;
- vòng đời fulfillment;
- vòng đời giao hàng;
- vòng đời hoàn tiền.

Không nên tạo một enum kết hợp mọi tổ hợp, chẳng hạn ORDER_PAID_AND_SHIPPED, ORDER_PAID_NOT_SHIPPED, ORDER_REFUNDED_AND_RETURNED. Số trạng thái sẽ tăng theo tích của các chiều.

Hãy mô hình hóa từng vòng đời theo chủ sở hữu, rồi dùng sự kiện hoặc quy trình điều phối để phối hợp chúng.

### 4.4. Khi nào dùng enum, khi nào dùng kiểu trạng thái riêng?

Enum phù hợp khi:

- tập trạng thái hữu hạn và được biết;
- các trạng thái có cùng cấu trúc dữ liệu;
- chuyển đổi có thể được kiểm tra bằng bảng hoặc hàm.

Kiểu phân biệt (discriminated union) phù hợp khi mỗi trạng thái có dữ liệu riêng. Ví dụ, PAYMENT_CAPTURED cần transaction_id; PAYMENT_DECLINED cần reason; PAYMENT_PENDING có thể có retry_after.

Trong cả hai trường hợp, dữ liệu nhận từ bên ngoài vẫn cần xác thực runtime.

## 5. Đặt transition ở nơi sở hữu trạng thái

Thành phần sở hữu đối tượng phải kiểm soát các transition và bất biến của vòng đời đó. Caller có thể gửi command hoặc thông báo event, nhưng không nên tự ghi trường status.

### 5.1. Không cho caller gán trạng thái tùy ý

Thiết kế rủi ro:

~~~python
order.status = "confirmed"
repository.save(order)
~~~

Caller có thể bỏ qua kiểm tra thanh toán, tồn kho hoặc quyền. Một module khác có thể ghi "cancelled" sau khi đơn đã giao. Trạng thái khi ấy chỉ là một chuỗi có thể bị sửa từ bất kỳ nơi nào.

Hãy cung cấp hành vi:

~~~python
order.confirm(payment_confirmation)
~~~

Order kiểm tra điều kiện và thực hiện transition. Nếu trạng thái hiện tại không cho phép xác nhận, nó từ chối rõ ràng.

### 5.2. Đóng gói trạng thái

Ví dụ:

~~~python
from enum import Enum

class OrderStatus(Enum):
    PENDING_PAYMENT = "pending_payment"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"

class Order:
    def __init__(self, order_id, status=OrderStatus.PENDING_PAYMENT):
        self.order_id = order_id
        self._status = status

    @property
    def status(self):
        return self._status

    def confirm(self, payment):
        if self._status is not OrderStatus.PENDING_PAYMENT:
            raise InvalidOrderTransition(self._status, "confirm")
        if payment.order_id != self.order_id:
            raise PaymentDoesNotMatchOrder()
        if payment.status is not PaymentStatus.CAPTURED:
            raise PaymentNotCaptured()

        self._status = OrderStatus.CONFIRMED

    def cancel(self):
        if self._status is not OrderStatus.PENDING_PAYMENT:
            raise InvalidOrderTransition(self._status, "cancel")
        self._status = OrderStatus.CANCELLED
~~~

Ví dụ cho thấy trạng thái được đọc qua property và chỉ thay đổi qua hành vi. Trong hệ thống thực tế, việc xác minh thanh toán và cập nhật Order cần phối hợp với transaction hoặc quy trình phân tán phù hợp; không nên giả định hai hệ thống có thể thay đổi nguyên tử chỉ vì cùng một hàm gọi.

### 5.3. Guard và invariant

Guard là điều kiện phải đúng để transition được thực hiện. Invariant là điều kiện phải luôn đúng đối với trạng thái hợp lệ.

Ví dụ:

- chỉ đơn hàng đã thanh toán mới được xác nhận;
- chỉ reservation còn hiệu lực mới được giải phóng theo thao tác release thông thường;
- tổng tiền hoàn không vượt số tiền đã thu trừ các khoản đã hoàn;
- phiên đã hết hạn không thể được gia hạn bằng một request cũ;
- tác vụ đã bị hủy không được chuyển thành RUNNING do worker cũ tiếp tục.

Guard kiểm tra điều kiện cụ thể của transition. Invariant bảo vệ trạng thái qua mọi transition. Có thể cần cả hai.

### 5.4. Không để adapter tự quyết định transition miền

Adapter có thể ánh xạ trạng thái provider sang PaymentCaptured hoặc PaymentDeclined. Nhưng Order hoặc Payment sở hữu quy tắc có được chuyển trạng thái hay không.

Ví dụ, adapter webhook xác minh chữ ký và ánh xạ payload. Payment module kiểm tra sự kiện có khớp payment_id, amount và trạng thái hiện tại không. Điều này giữ quyền sở hữu vòng đời ở đúng nơi.

## 6. Phân biệt command, event và state

Ba khái niệm này thường bị trộn lẫn:

- **Command:** yêu cầu hệ thống thực hiện một hành động, có thể bị từ chối.
- **Event:** thông báo một điều đã xảy ra, thường được xem là sự thật đã được ghi nhận.
- **State:** trạng thái hiện tại được suy ra hoặc lưu lại của đối tượng.

Ví dụ:

| Loại | Ví dụ | Ý nghĩa |
|---|---|---|
| Command | ConfirmOrder | Yêu cầu xác nhận đơn |
| Event | OrderConfirmed | Đơn đã được xác nhận |
| State | CONFIRMED | Trạng thái hiện tại của đơn |

### 6.1. Command có thể bị từ chối

ConfirmOrder có thể bị từ chối nếu đơn đã hủy, thanh toán chưa hoàn tất hoặc người gọi không có quyền. Không nên phát OrderConfirmed trước khi transition thực sự thành công.

### 6.2. Event mô tả điều đã xảy ra

OrderConfirmed nên được phát sau khi trạng thái xác nhận được lưu bền vững theo chính sách. Các bên khác có thể nghe event để gửi email, cập nhật read model hoặc khởi tạo fulfillment.

### 6.3. State là kết quả hiện tại

Một query có thể trả:

~~~json
{
  "order_id": "ORD-42",
  "status": "confirmed",
  "version": 8
}
~~~

Caller dùng state để biết điều đang đúng tại thời điểm đọc. Event cho biết một thay đổi đã xảy ra. Command yêu cầu thay đổi.

Không nên dùng một event như một command ngầm hoặc coi việc nhận event là bảo đảm rằng state đã được cập nhật ở mọi consumer.

## 7. Quản lý thời gian, hạn dùng và deadline

Vòng đời thường có điều kiện theo thời gian: giữ chỗ hết hạn, phiên đăng nhập hết hạn, đơn hàng phải thanh toán trước một thời điểm, tác vụ phải hoàn thành trước deadline.

### 7.1. Biểu diễn thời điểm có ý nghĩa

Thay vì để caller tự tính:

~~~python
if datetime.now() - reservation.created_at > timedelta(minutes=15):
    reservation.release()
~~~

hãy mô hình hóa expires_at hoặc thời hạn thuộc hợp đồng:

~~~python
reservation.expires_at
~~~

Chủ sở hữu Reservation định nghĩa điều kiện hết hạn. Caller có thể đọc thời điểm hết hạn để hiển thị, nhưng không tự suy ra rằng reservation đã hết hạn nếu chưa kiểm tra theo nguồn có thẩm quyền.

### 7.2. Dùng đồng hồ được kiểm soát

Một domain object gọi trực tiếp đồng hồ hệ thống làm kiểm thử khó dự đoán. Có thể cung cấp Clock:

~~~python
class Clock(Protocol):
    def now(self) -> datetime:
        ...

class ReservationPolicy:
    def __init__(self, clock: Clock):
        self._clock = clock

    def is_expired(self, reservation):
        return self._clock.now() >= reservation.expires_at
~~~

Trong production, SystemClock trả thời gian UTC hiện tại. Trong test, FakeClock trả thời điểm cố định hoặc cho phép tiến thời gian có kiểm soát.

### 7.3. Phân biệt thời điểm và khoảng thời gian

Một timestamp biểu diễn thời điểm; duration biểu diễn khoảng thời gian. Không nên nhầm:

- expires_at là thời điểm tuyệt đối;
- ttl_seconds là khoảng thời gian;
- created_at là thời điểm tạo;
- timeout là thời gian tối đa chờ một thao tác.

Nếu dữ liệu được trao đổi qua API, hãy xác định múi giờ và định dạng. Với thời điểm tuyệt đối, dùng timestamp có timezone, thường chuẩn hóa về UTC. Với thời gian lịch địa phương, cần giữ múi giờ hoặc quy tắc lịch phù hợp.

### 7.4. Hết hạn là một transition

Một reservation không tự đổi trạng thái chỉ vì đồng hồ đã qua expires_at. Hệ thống cần một cơ chế ghi nhận transition:

- worker định kỳ tìm các reservation hết hạn;
- thao tác đọc/ghi kiểm tra thời hạn và chuyển trạng thái khi cần;
- scheduler phát lệnh ExpireReservation;
- database hoặc cơ chế lưu trữ hỗ trợ TTL nhưng vẫn cần đồng bộ trạng thái nghiệp vụ nếu có.

Hợp đồng cần xác định trạng thái hết hạn được ghi khi nào và điều gì xảy ra nếu một thao tác xác nhận đến cùng lúc với thao tác hết hạn.

## 8. Xử lý thao tác bất đồng bộ và quy trình nhiều bước

Một quy trình có thể kéo dài qua nhiều request hoặc nhiều dịch vụ. Không thể giữ một hàm đồng bộ mở trong suốt thời gian chờ nhà cung cấp hoặc con người.

### 8.1. Trạng thái chờ tường minh

Thay vì trả về thành công ngay khi một yêu cầu mới được gửi:

~~~python
result = payment.submit(request)
order.confirm()
~~~

hãy phân biệt:

- yêu cầu đã được tiếp nhận;
- đang chờ xử lý;
- đã hoàn tất;
- bị từ chối;
- kết quả chưa xác định.

Ví dụ response:

~~~json
{
  "payment_id": "PAY-42",
  "status": "pending",
  "status_url": "/payments/PAY-42"
}
~~~

Caller biết thao tác đang chờ và có thể truy vấn hoặc nhận event khi kết quả thay đổi. Không coi PENDING là CAPTURED hoặc CONFIRMED.

### 8.2. Process manager hoặc saga

Khi một quy trình phối hợp nhiều dịch vụ, một process manager hoặc saga có thể lưu trạng thái điều phối và phát command tiếp theo khi nhận event.

Ví dụ:

~~~mermaid
flowchart TD
    A["OrderCreated"] --> B["RequestStockReservation"]
    B --> C{"Reservation result"}
    C -->|Reserved| D["RequestPayment"]
    C -->|Rejected| X["OrderRejected"]
    D --> E{"Payment result"}
    E -->|Captured| F["ConfirmOrder"]
    E -->|Declined| G["ReleaseReservation"]
    G --> H["PaymentFailed"]
    F --> I["StartFulfillment"]
~~~

Đây là luồng minh họa. Trong thực tế, mỗi bước có thể thất bại, timeout hoặc trả kết quả chưa xác định. Saga cần lưu tiến trình, định danh từng hành động và các thao tác bù trừ phù hợp.

### 8.3. Compensation không phải rollback nguyên tử

Trong một transaction database, rollback có thể hoàn tác thay đổi chưa commit. Trong quy trình nhiều dịch vụ, một bước đã hoàn tất ở dịch vụ khác thường không thể bị xóa như chưa từng xảy ra.

Ví dụ:

- Inventory đã giữ chỗ;
- Payment đã thu tiền;
- bước tạo vận đơn thất bại.

Hệ thống có thể cần hoàn tiền và giải phóng hàng. Đây là các hành động bù trừ (compensation), có thể thất bại và cần retry hoặc xử lý thủ công. Không nên mô tả chúng như một rollback tức thời và chắc chắn.

### 8.4. Lưu trạng thái điều phối

Một process manager có thể lưu:

- process_id;
- order_id;
- trạng thái quy trình;
- bước hiện tại;
- command đã gửi và request_id;
- event đã xử lý;
- deadline và số lần thử;
- hành động bù trừ đã hoàn tất;
- lỗi cần can thiệp.

Lưu trạng thái giúp quy trình tiếp tục sau khi process restart. Caller không phải giữ toàn bộ tiến trình trong bộ nhớ hoặc dựa vào thứ tự request đến.

## 9. Idempotency và xử lý sự kiện trùng

Hệ thống phân tán có thể gửi lại command hoặc event. Một transition cần xác định hành vi khi cùng một yêu cầu được nhận nhiều lần.

### 9.1. Command lặp

Ví dụ client gửi ConfirmOrder, server xử lý thành công nhưng phản hồi bị mất. Client gửi lại cùng request.

Nếu lần thứ hai trả lỗi InvalidTransition chỉ vì đơn đã CONFIRMED, client khó biết lần đầu đã thành công hay một tác nhân khác đã xác nhận.

Hợp đồng có thể quy định:

- cùng command_id được xem là cùng ý định;
- kết quả đã ghi nhận được trả lại khi nhận lại cùng command;
- cùng command_id nhưng payload khác bị từ chối;
- command_id được lưu đủ lâu theo thời hạn retry.

Idempotency không có nghĩa mọi lệnh lặp đều trả thành công. Nó có nghĩa hệ thống không thực hiện tác dụng phụ trùng và trả kết quả phù hợp với cùng ý định.

### 9.2. Event trùng

Consumer có thể nhận cùng PaymentCaptured nhiều lần. Cần dùng event_id hoặc khóa nghiệp vụ để nhận diện trùng và tránh:

- xác nhận đơn hai lần;
- phát hai email không mong muốn;
- tăng bộ đếm hai lần;
- tạo hai lượt fulfillment.

Việc ghi nhận event đã xử lý và cập nhật trạng thái cần được phối hợp nguyên tử hoặc có cơ chế phục hồi nếu consumer bị dừng giữa chừng.

### 9.3. Sự kiện sai thứ tự

Không giả định sự kiện đến đúng thứ tự phát. Một PaymentPending cũ có thể đến sau PaymentCaptured. Transition guard phải kiểm tra trạng thái hiện tại và version hoặc sequence phù hợp trước khi áp dụng.

Nếu event cũ không còn hợp lệ, có thể bỏ qua, ghi nhận để kiểm toán hoặc đưa vào dead-letter queue theo chính sách. Không ghi đè trạng thái mới chỉ vì event đến sau.

## 10. Cập nhật đồng thời và transition nguyên tử

Hai caller có thể cùng yêu cầu transition trên một đối tượng. Ví dụ, người dùng hủy đơn cùng lúc webhook thanh toán báo đã thu tiền.

### 10.1. Race condition

Giả sử Order đang PENDING_PAYMENT:

1. Request A đọc trạng thái PENDING_PAYMENT.
2. Request B cũng đọc trạng thái PENDING_PAYMENT.
3. A chuyển sang CANCELLED.
4. B dựa trên bản đọc cũ chuyển sang CONFIRMED.

Nếu không kiểm soát đồng thời, cả hai transition có thể ghi đè nhau và tạo trạng thái không hợp lệ.

### 10.2. Optimistic concurrency

Lưu version cùng trạng thái:

~~~json
{
  "order_id": "ORD-42",
  "status": "pending_payment",
  "version": 7
}
~~~

Transition chỉ thành công nếu version vẫn là 7:

~~~sql
UPDATE orders
SET status = 'confirmed',
    version = version + 1
WHERE order_id = :order_id
  AND status = 'pending_payment'
  AND version = :expected_version;
~~~

Nếu không có dòng nào được cập nhật, dữ liệu đã thay đổi hoặc điều kiện không còn đúng. Caller cần tải lại trạng thái và quyết định theo hợp đồng, không lặp mù quáng.

### 10.3. Transaction và khóa

Nếu transition cần kiểm tra nhiều dữ liệu và cập nhật trong cùng một database, dùng transaction phù hợp để bảo vệ tính nhất quán. Với cạnh tranh cao, có thể cần khóa hoặc cập nhật nguyên tử.

Không giữ khóa database trong lúc chờ một API bên ngoài phản hồi. Điều đó có thể giữ transaction lâu, gây nghẽn và deadlock. Với quy trình nhiều dịch vụ, thường cần tách thành các bước có trạng thái và bù trừ.

### 10.4. Chọn chính sách cho xung đột

Hợp đồng nên xác định:

- transition nào được ưu tiên nếu hai lệnh cạnh tranh;
- lệnh cũ có thể bị từ chối với Conflict không;
- caller cần tải lại state hay gửi command mới;
- event đến muộn được xử lý thế nào;
- có cần audit cả lệnh bị từ chối không.

Không có một chính sách thắng chung cho mọi miền. Ví dụ, hủy đơn và thanh toán có thể cần một quy tắc quyết định dựa trên thời điểm thu tiền, khả năng hoàn tiền và cam kết với khách hàng.

## 11. Transition cần ghi nhận lịch sử và tác dụng phụ

Một thay đổi trạng thái có thể cần phát event, gửi thông báo hoặc gọi thành phần khác. Những tác dụng phụ này cần được phối hợp với việc lưu state.

### 11.1. Không phát event trước khi trạng thái được lưu

Nếu hệ thống phát OrderConfirmed trước khi transaction commit, consumer có thể nhận event trong khi Order vẫn chưa được xác nhận hoặc transaction bị rollback.

### 11.2. Transactional outbox

Một cách phổ biến là lưu thay đổi trạng thái và bản ghi outbox trong cùng transaction database. Worker đọc outbox rồi phát event. Khi phát thành công, bản ghi được đánh dấu đã xử lý.

~~~mermaid
flowchart TD
    A["Command / transition"]
    B["Database transaction"]
    C["Update aggregate state"]
    D["Insert outbox event"]
    E["Commit"]
    F["Outbox publisher"]
    G["Message broker"]
    H["Consumer"]
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
~~~

Outbox thường cung cấp giao ít nhất một lần, vì publisher có thể phát event rồi bị dừng trước khi đánh dấu đã gửi. Consumer vẫn cần idempotency.

### 11.3. Lịch sử transition

Với nghiệp vụ cần kiểm toán, có thể ghi:

- trạng thái trước và sau;
- command hoặc event kích hoạt;
- actor hoặc hệ thống khởi tạo;
- thời điểm;
- lý do hoặc metadata cần thiết;
- version;
- correlation_id và causation_id.

Không phải mọi module cần event sourcing. Một bảng lịch sử transition hoặc audit log có thể đủ. Hãy chọn cách lưu theo nhu cầu truy vết và khả năng phục hồi.

### 11.4. Phân biệt state hiện tại và lịch sử

State hiện tại giúp truy vấn nhanh. Lịch sử cho biết quá trình thay đổi. Chỉ lưu state hiện tại có thể làm mất thông tin cần điều tra; chỉ lưu event rồi dựng lại mọi truy vấn có thể tăng độ phức tạp.

Có thể duy trì cả state hiện tại và lịch sử transition. Hợp đồng cần xác định nguồn nào có thẩm quyền nếu chúng không khớp và cách tái tạo hoặc đối soát.

## 12. Thiết kế API để thể hiện transition

API nên công bố hành động theo ý nghĩa, không cho caller tùy ý ghi trạng thái.

### 12.1. Tránh endpoint cập nhật status tự do

Thiết kế rộng:

~~~http
PATCH /orders/ORD-42
Content-Type: application/json

{
  "status": "confirmed"
}
~~~

Caller có thể bỏ qua điều kiện xác nhận. Endpoint này cũng làm lộ trạng thái nội bộ như một trường có thể sửa.

Một API theo ý định:

~~~http
POST /orders/ORD-42/confirm
Content-Type: application/json

{
  "command_id": "CMD-882",
  "payment_id": "PAY-42"
}
~~~

Order module kiểm tra trạng thái hiện tại, quyền và bằng chứng thanh toán trước khi transition. Caller yêu cầu hành động; chủ sở hữu quyết định hành động có hợp lệ không.

### 12.2. Mã phản hồi và trạng thái

API có thể trả:

- 200 hoặc 201 khi transition hoàn tất đồng bộ;
- 202 khi yêu cầu được tiếp nhận và xử lý bất đồng bộ;
- 409 khi trạng thái hiện tại xung đột với yêu cầu;
- 404 khi đối tượng không tồn tại hoặc không được hiển thị theo chính sách;
- 422 khi dữ liệu hoặc điều kiện nghiệp vụ không hợp lệ.

Mã HTTP chỉ là biểu diễn giao thức. Payload nên chứa mã lỗi và trạng thái nghiệp vụ ổn định để caller xử lý.

Ví dụ:

~~~json
{
  "order_id": "ORD-42",
  "status": "confirmation_pending",
  "operation_id": "OP-882",
  "status_url": "/operations/OP-882"
}
~~~

Caller biết lệnh đã được tiếp nhận nhưng transition chưa hoàn tất.

### 12.3. Không để caller suy đoán từ thời gian chờ

Nếu endpoint trả 202, caller nên truy vấn status_url hoặc nhận event theo hợp đồng. Không dùng sleep một khoảng cố định rồi giả định thao tác đã hoàn tất.

## 13. Kiểm thử vòng đời và transition

State machine cho phép xây dựng test có hệ thống theo từng trạng thái, lệnh và kết quả.

### 13.1. Kiểm thử transition hợp lệ

Với mỗi transition được phép, kiểm tra:

- trạng thái hiện tại;
- điều kiện guard;
- trạng thái đích;
- dữ liệu được cập nhật;
- event hoặc tác dụng phụ được phát;
- version tăng đúng;
- kết quả trả về đúng hợp đồng.

### 13.2. Kiểm thử transition không hợp lệ

Với mỗi trạng thái, thử các command không được phép. Ví dụ:

- xác nhận đơn đã hủy;
- thu tiền một khoản đã bị void;
- giải phóng reservation đã được xác nhận;
- chạy lại tác vụ đã hoàn tất;
- gia hạn phiên đã bị thu hồi.

Kiểm thử phải xác nhận trạng thái và tác dụng phụ không bị thay đổi ngoài ý muốn.

### 13.3. Transition table test

Có thể biểu diễn các trường hợp thành bảng:

~~~python
import pytest

@pytest.mark.parametrize(
    "current, command, expected",
    [
        (OrderStatus.PENDING_PAYMENT, "confirm", OrderStatus.CONFIRMED),
        (OrderStatus.PENDING_PAYMENT, "cancel", OrderStatus.CANCELLED),
        (OrderStatus.CANCELLED, "confirm", InvalidOrderTransition),
        (OrderStatus.COMPLETED, "cancel", InvalidOrderTransition),
    ],
)
def test_order_transitions(current, command, expected):
    order = make_order(status=current)

    if isinstance(expected, type) and issubclass(expected, Exception):
        with pytest.raises(expected):
            apply_command(order, command)
    else:
        apply_command(order, command)
        assert order.status is expected
~~~

Đây là ví dụ minh họa. Test thực tế cần cung cấp dữ liệu và guard phù hợp, chẳng hạn payment confirmation, actor permission hoặc inventory reservation.

### 13.4. Kiểm thử thời gian

Dùng FakeClock để kiểm tra:

- ngay trước thời điểm hết hạn;
- đúng thời điểm hết hạn;
- ngay sau thời điểm hết hạn;
- đồng hồ thay đổi theo múi giờ hoặc daylight saving nếu nghiệp vụ liên quan;
- worker xử lý lại cùng một lệnh hết hạn.

Không dùng sleep thật trong unit test nếu có thể điều khiển đồng hồ. Sleep làm test chậm và dễ không ổn định.

### 13.5. Kiểm thử cạnh tranh và lặp

Kiểm thử integration hoặc concurrency cần xác nhận:

- hai command cạnh tranh không cùng tạo transition loại trừ nhau;
- version cũ không ghi đè trạng thái mới;
- command lặp không tạo tác dụng phụ trùng;
- event lặp không áp dụng transition hai lần;
- event sai thứ tự không đưa đối tượng về trạng thái cũ;
- worker bị dừng giữa chừng có thể tiếp tục an toàn.

### 13.6. Kiểm thử property và đường đi

Với state machine lớn, có thể dùng property-based testing hoặc model-based testing để sinh chuỗi command. Một số bất biến có thể kiểm tra trên mọi đường đi:

- trạng thái terminal không quay lại trạng thái trước nếu không có transition bù trừ rõ;
- tổng tiền hoàn không vượt số tiền đã thu;
- reservation không được xác nhận sau khi đã giải phóng;
- một command_id không tạo nhiều hiệu ứng;
- trạng thái hiện tại luôn nằm trong tập trạng thái được định nghĩa.

Không nhất thiết kiểm tra mọi chuỗi có thể xảy ra bằng brute force. Hãy ưu tiên các bất biến, đường đi quan trọng và tình huống cạnh tranh.

## 14. Những sai lầm thường gặp

### 14.1. Dùng nhiều boolean thay cho trạng thái có ý nghĩa

Các boolean độc lập có thể tạo tổ hợp mâu thuẫn. Nếu các trạng thái loại trừ nhau, dùng enum hoặc kiểu phân biệt. Nếu nhiều chiều thực sự độc lập, tách state machine theo chủ sở hữu.

### 14.2. Cho phép sửa status trực tiếp

Caller có thể bỏ qua guard và bất biến. Hãy cung cấp command hoặc hành vi có ý nghĩa để chủ sở hữu kiểm soát transition.

### 14.3. Trạng thái chỉ phản ánh kỹ thuật

Trạng thái như HTTP_200 hoặc SDK_PENDING không phải lúc nào cũng có ý nghĩa nghiệp vụ. Hãy ánh xạ sang trạng thái mà caller cần để ra quyết định.

### 14.4. Một enum khổng lồ cho nhiều vòng đời

Trộn Order, Payment, Inventory và Shipping tạo ra số lượng tổ hợp lớn và quyền sở hữu mơ hồ. Mỗi thành phần nên quản lý vòng đời của dữ liệu mình sở hữu.

### 14.5. Dùng sleep để điều phối

Chờ một khoảng thời gian cố định không bảo đảm thao tác đã hoàn tất. Dùng event, query trạng thái, callback hoặc cơ chế chờ có deadline và kết quả tường minh.

### 14.6. Coi timeout là thất bại

Timeout có thể xảy ra sau khi tác dụng phụ đã hoàn tất. Biểu diễn RESULT_UNKNOWN và truy vấn bằng request identity trước khi thử lại.

### 14.7. Retry không giới hạn

Retry có thể gây tải tăng, tác dụng phụ trùng hoặc vượt deadline. Đặt giới hạn, backoff, jitter và điều kiện idempotency.

### 14.8. Không xử lý event trùng hoặc sai thứ tự

Message broker và webhook thường có thể giao lặp. Dùng event ID, version, guard và xử lý idempotent.

### 14.9. Coi saga như transaction phân tán

Saga không tự tạo rollback nguyên tử. Compensation là hành động mới, có thể thất bại và cần được theo dõi.

### 14.10. Mô hình hóa quá nhiều trạng thái

Mỗi trạng thái cần có ý nghĩa, điều kiện vào/ra và caller thực sự cần biết. Trạng thái chỉ phục vụ một bước kỹ thuật nội bộ có thể thuộc workflow hoặc adapter riêng, không nhất thiết đưa vào mô hình miền công khai.

## 15. Quy trình mô hình hóa vòng đời

Khi thiết kế một đối tượng hoặc quy trình có thứ tự thao tác, hãy thực hiện:

1. **Xác định chủ sở hữu:** thành phần nào chịu trách nhiệm về trạng thái và bất biến?
2. **Xác định phạm vi:** đang mô hình hóa vòng đời một đối tượng hay một quy trình nhiều dịch vụ?
3. **Liệt kê trạng thái:** chọn các trạng thái có ý nghĩa và trạng thái kết thúc.
4. **Liệt kê command/event:** điều gì yêu cầu hoặc thông báo thay đổi?
5. **Vẽ transition:** trạng thái hiện tại, guard, trạng thái đích và hành động.
6. **Bảo vệ bất biến:** không cho caller ghi trạng thái tùy ý; cập nhật qua hành vi hoặc command.
7. **Xác định thời gian:** deadline, expiry, timeout và clock source.
8. **Xử lý phân tán:** pending, retry, idempotency, event trùng, sai thứ tự và compensation.
9. **Kiểm soát đồng thời:** version, transaction hoặc khóa phù hợp.
10. **Thiết kế hợp đồng:** trả state, result, operation ID và lỗi rõ ràng.
11. **Kiểm thử:** transition hợp lệ/không hợp lệ, thời gian, cạnh tranh và đường đi.
12. **Rà soát phạm vi:** tách các vòng đời độc lập và bỏ trạng thái kỹ thuật không cần công bố.

## 16. Checklist review

Trước khi chấp nhận một thiết kế vòng đời, hãy hỏi:

- [ ] Chủ sở hữu trạng thái đã được xác định?
- [ ] Tập trạng thái có tên rõ và ý nghĩa cụ thể?
- [ ] Mọi transition có trạng thái nguồn, command/event và điều kiện guard?
- [ ] Caller có thể sửa status trực tiếp hoặc bỏ qua hành vi miền không?
- [ ] Các trạng thái cuối và hành động bù trừ được định nghĩa?
- [ ] Vòng đời đối tượng có bị trộn với vòng đời dịch vụ khác?
- [ ] Command, event và state được phân biệt?
- [ ] Deadline, expiry và timeout có ý nghĩa riêng và được kiểm soát?
- [ ] Có cơ chế xử lý kết quả bất đồng bộ và trạng thái pending?
- [ ] Command/event lặp có được xử lý idempotent?
- [ ] Event sai thứ tự và cập nhật đồng thời có được bảo vệ?
- [ ] Việc lưu state và phát event có cơ chế nhất quán phù hợp?
- [ ] Có test cho transition hợp lệ, không hợp lệ, thời gian và cạnh tranh?
- [ ] Caller nhận đủ thông tin để quyết định bước tiếp theo mà không suy đoán?

## 17. Ghi nhớ

- Vòng đời mô tả trạng thái và những hành động hợp lệ trong từng giai đoạn.
- Temporal coupling xuất hiện khi caller phải biết thứ tự, thời điểm hoặc trạng thái ngầm để gọi thao tác đúng.
- State machine làm rõ trạng thái, command/event, guard, transition và tác dụng phụ.
- Thành phần sở hữu dữ liệu phải kiểm soát transition và bất biến; caller yêu cầu hành động qua hợp đồng.
- Tách các vòng đời độc lập như Order, Payment, Inventory và Shipping thay vì trộn thành một enum lớn.
- Deadline, expiry, timeout và thời gian chờ cần được biểu diễn rõ; không dùng sleep để suy đoán hoàn tất.
- Quy trình nhiều dịch vụ cần trạng thái pending, idempotency, xử lý event lặp/sai thứ tự và compensation.
- Version hoặc transaction bảo vệ transition trước cập nhật đồng thời.
- Kiểm thử cả đường đi hợp lệ, không hợp lệ, thời gian, retry và cạnh tranh để bảo đảm vòng đời không bị phá vỡ.

Khi vòng đời và transition được mô hình hóa tường minh, các thành phần có thể cộng tác dựa trên trạng thái và hợp đồng rõ ràng. Caller không phải ghi nhớ trình tự nội bộ hoặc đoán thời điểm thao tác đã hoàn tất; thành phần sở hữu chịu trách nhiệm bảo vệ tính hợp lệ của từng bước.
