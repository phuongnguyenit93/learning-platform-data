# Thiết kế abstraction phản ánh nhu cầu nghiệp vụ

Một interface chỉ tạo ra liên kết lỏng khi nó mô tả đúng điều bên sử dụng cần. Nếu interface chỉ đổi tên các phương thức của một SDK, ORM hoặc framework nhưng vẫn giữ nguyên kiểu dữ liệu, thuật ngữ và quy trình riêng của công nghệ đó, bên sử dụng vẫn phụ thuộc vào chi tiết triển khai.

Ví dụ, một quy trình Checkout cần giữ chỗ hàng, nhưng API được đưa cho nó lại yêu cầu tạo HTTP request, truyền tên endpoint, mã trạng thái và payload theo định dạng của nhà cung cấp kho. Checkout vẫn phải hiểu cách nhà cung cấp hoạt động. Interface khi đó là một lớp vỏ mỏng quanh SDK, chưa phải một abstraction bảo vệ nghiệp vụ.

**Abstraction tốt bắt đầu từ nhu cầu của bên sử dụng.** Nó diễn đạt khả năng mà bên sử dụng cần, bằng khái niệm và kết quả có ý nghĩa trong ngữ cảnh của bên đó. Thành phần triển khai chịu trách nhiệm chuyển đổi hợp đồng này sang công nghệ cụ thể.

Bài học này trình bày cách tìm nhu cầu thật sự của một ca sử dụng, thiết kế port nhỏ và có ngữ nghĩa, chọn kiểu đầu vào/đầu ra, thể hiện lỗi và bảo đảm hành vi, tránh abstraction phản chiếu nhà cung cấp, đồng thời kiểm thử để hợp đồng vẫn hữu ích khi công nghệ thay đổi.

## 1. Abstraction tồn tại để phục vụ ai?

Abstraction là một mô hình đơn giản hóa, chỉ giữ lại những đặc điểm cần thiết cho một mục đích. Trong thiết kế phần mềm, interface, protocol, kiểu dữ liệu hoặc API có thể đóng vai trò abstraction.

Một abstraction không thể được đánh giá chỉ bằng số lượng phương thức hoặc việc nó có dùng từ khóa interface hay không. Câu hỏi quan trọng là: **nó giúp bên sử dụng thực hiện trách nhiệm của mình mà không cần biết những gì?**

Giả sử Checkout cần hoàn tất việc đặt hàng. Nó cần:

- yêu cầu Inventory giữ chỗ một số lượng hàng;
- biết kết quả giữ chỗ có thành công hay không;
- nhận mã giữ chỗ và thời điểm hết hạn nếu thành công;
- xử lý trường hợp không đủ hàng hoặc SKU không tồn tại;
- biết cách kiểm tra trạng thái khi phản hồi bị mất và kết quả chưa rõ.

Checkout không cần biết:

- nhà cung cấp kho dùng endpoint nào;
- payload của họ đặt tên trường là product_code hay sku;
- SDK dùng class nào để tạo request;
- phản hồi thành công được biểu diễn bằng mã số nào;
- hệ thống kho dùng PostgreSQL, Redis hay một nền tảng khác.

Những nhu cầu đầu tiên thuộc hợp đồng mà Checkout cần. Những chi tiết sau thuộc adapter tích hợp với nhà cung cấp.

### 1.1. Abstraction theo bên sử dụng

Cùng một hệ thống có thể có nhiều abstraction khác nhau cho cùng một dịch vụ bên dưới, vì mỗi bên sử dụng có nhu cầu khác nhau.

Ví dụ, Inventory có thể phục vụ:

- Checkout cần giữ chỗ và giải phóng hàng.
- Trang sản phẩm cần đọc lượng hàng có thể bán để hiển thị.
- Báo cáo cần tổng hợp lượng hàng theo kho và theo ngày.
- Quy trình nhập hàng cần ghi nhận hàng nhận được và điều chỉnh tồn kho.

Không nhất thiết tạo một interface Inventory tổng quát chứa tất cả thao tác. Mỗi bên có thể cần một hợp đồng nhỏ:

| Bên sử dụng | Khả năng cần | Abstraction phù hợp |
|---|---|---|
| Checkout | Giữ chỗ, giải phóng giữ chỗ | ReservationPort |
| Trang sản phẩm | Đọc lượng có thể bán | AvailabilityQuery |
| Báo cáo | Truy vấn số liệu theo khoảng thời gian | InventoryReportingQuery |
| Nhập hàng | Ghi nhận hàng nhận và điều chỉnh | StockReceivingPort |

Các abstraction này có thể được thực hiện bởi cùng một module hoặc cùng một dịch vụ. Chúng không cần cùng một interface chỉ vì cùng liên quan đến Inventory.

### 1.2. Abstraction không phải bản sao của implementation

Một interface có thể tồn tại nhưng vẫn không bảo vệ được bên sử dụng:

~~~python
class WarehouseSdkPort:
    def post(self, path, json, headers=None):
        ...

    def get(self, path, params=None, headers=None):
        ...
~~~

Đây chỉ là abstraction cho HTTP client hoặc SDK. Caller vẫn phải biết endpoint, payload, header và cách diễn giải phản hồi.

Một hợp đồng theo nhu cầu của Checkout rõ hơn:

~~~python
class ReservationPort:
    def reserve(self, sku, quantity, request_id):
        ...

    def release(self, reservation_id):
        ...
~~~

Hợp đồng thứ hai diễn đạt hành vi nghiệp vụ. Nó có thể được thực hiện qua HTTP, message broker, SDK hoặc lời gọi trong cùng tiến trình.

## 2. Bắt đầu từ ca sử dụng, không bắt đầu từ công nghệ

Khi thiết kế abstraction, hãy bắt đầu bằng việc mô tả công việc mà bên sử dụng phải hoàn thành. Tránh bắt đầu bằng câu hỏi “SDK này có những phương thức nào?”.

### 2.1. Mô tả quyết định mà bên sử dụng cần đưa ra

Ví dụ, Checkout cần xác định có thể tiếp tục xác nhận đơn hay không. Để đưa ra quyết định, nó cần kết quả giữ chỗ:

- đã giữ chỗ;
- không đủ hàng;
- SKU không tồn tại;
- yêu cầu đang được xử lý hoặc kết quả chưa xác định;
- dịch vụ tạm thời không thể đáp ứng.

Những kết quả này có ý nghĩa đối với quy trình Checkout. Chúng không nên phụ thuộc vào mã trạng thái của nhà cung cấp.

### 2.2. Xác định dữ liệu tối thiểu cần trao đổi

Checkout có thể cần gửi:

- SKU;
- số lượng;
- mã nhận diện ý định giữ chỗ để hỗ trợ gửi lại an toàn.

Kết quả có thể cần:

- trạng thái nghiệp vụ;
- mã giữ chỗ khi thành công;
- thời điểm hết hạn;
- thông tin lỗi đủ để quyết định bước tiếp theo.

Không nên truyền toàn bộ đối tượng đơn hàng nếu Inventory chỉ cần SKU, quantity và request_id. Truyền một object lớn làm hợp đồng rộng hơn và có thể khiến Inventory phụ thuộc vào cấu trúc nội bộ của Checkout.

### 2.3. Xác định những điều bên sử dụng không cần biết

Hãy liệt kê chi tiết có thể thay đổi độc lập:

- URL và phiên bản API;
- SDK hoặc thư viện HTTP;
- tên trường trong payload của nhà cung cấp;
- cơ chế xác thực và làm mới token;
- mã lỗi riêng của nhà cung cấp;
- schema bảng và ORM entity;
- cơ chế retry nội bộ của client.

Những chi tiết này nên được giữ trong adapter hoặc thành phần tích hợp. Nếu chúng xuất hiện trong chữ ký port, cần kiểm tra xem abstraction có đang phản chiếu implementation hay không.

### 2.4. Viết hợp đồng bằng ngôn ngữ của bên sử dụng

Một hợp đồng ban đầu có thể được mô tả bằng lời:

~~~text
Khả năng: giữ chỗ hàng

Đầu vào:
    SKU đã biết trong Catalog.
    Số lượng nguyên dương theo đơn vị bán của SKU.
    Mã yêu cầu duy nhất cho một ý định giữ chỗ.

Kết quả:
    RESERVED: đã giữ chỗ, có mã reservation và thời điểm hết hạn.
    INSUFFICIENT_STOCK: không đủ lượng khả dụng.
    UNKNOWN_SKU: SKU không tồn tại hoặc không được phép giữ.
    PENDING: chưa có kết quả cuối cùng.

Bảo đảm:
    Cùng mã yêu cầu và cùng nội dung không tạo thêm lượt giữ chỗ.
    Timeout không đồng nghĩa với thất bại.
    Bên gọi có thể truy vấn trạng thái theo mã yêu cầu.
~~~

Mô tả này giúp nhóm thống nhất ý nghĩa trước khi chọn interface hoặc công nghệ.

## 3. Thiết kế port nhỏ theo nhu cầu

Port là hợp đồng của phần lõi hoặc của bên sử dụng, mô tả khả năng cần từ bên ngoài hoặc khả năng được cung cấp cho bên ngoài.

### 3.1. Interface theo vai trò

Thay vì một interface lớn:

~~~python
class InventoryService:
    def get_stock(self, sku): ...
    def reserve(self, sku, quantity): ...
    def release(self, reservation_id): ...
    def receive(self, sku, quantity): ...
    def adjust(self, sku, quantity, reason): ...
    def export_report(self, start_date, end_date): ...
    def rebuild_search_index(self): ...
~~~

hãy chia theo vai trò sử dụng:

~~~python
class ReservationPort(Protocol):
    def reserve(self, request: ReserveStock) -> ReservationResult:
        ...

    def release(self, reservation_id: ReservationId) -> None:
        ...

class AvailabilityQuery(Protocol):
    def get_availability(self, sku: Sku) -> Availability:
        ...

class StockReceivingPort(Protocol):
    def receive(self, command: ReceiveStock) -> ReceiptResult:
        ...
~~~

Checkout có thể nhận ReservationPort mà không nhìn thấy thao tác nhập kho hoặc xuất báo cáo. Interface hẹp giúp caller chỉ có thể dựa vào những khả năng nó thực sự cần.

### 3.2. Interface Segregation Principle

Interface Segregation Principle (ISP) khuyến khích tạo các interface nhỏ theo nhóm client, để bên sử dụng không phải phụ thuộc vào phương thức mà nó không dùng.

Một interface quá lớn có thể gây ra:

- thay đổi một phương thức làm nhiều caller phải biên dịch hoặc kiểm thử lại;
- fake trong unit test phải triển khai nhiều thao tác không liên quan;
- bên sử dụng có quyền truy cập rộng hơn nhu cầu;
- một module phải biết nhiều khái niệm thuộc các trách nhiệm khác nhau.

Tuy nhiên, không nên chia interface đến mức mỗi phương thức có một interface riêng nếu không có lý do thay đổi hoặc quyền truy cập độc lập. Mục tiêu là nhóm các thao tác theo vai trò và nhu cầu thực tế.

### 3.3. Đừng dùng tên kỹ thuật thay cho vai trò

Tên như HttpClient, DatabaseGateway hoặc GenericRepository thường mô tả phương tiện. Tên như ReservationPort, OrderReader hoặc RefundAuthorizer mô tả khả năng mà bên sử dụng cần.

Tên theo vai trò giúp người đọc hiểu interface tồn tại để phục vụ quyết định nào. Nó cũng giảm nguy cơ biến abstraction thành bản sao của SDK.

## 4. Thiết kế kiểu dữ liệu của abstraction

Một hợp đồng tốt không chỉ có phương thức phù hợp. Kiểu đầu vào và đầu ra cũng cần diễn đạt ý nghĩa, phạm vi và các trường hợp hợp lệ.

### 4.1. Tránh kiểu nguyên thủy mơ hồ

Một phương thức:

~~~python
def reserve(code: str, count: int, key: str) -> dict:
    ...
~~~

không cho biết:

- code là SKU, mã kho hay mã sản phẩm bên ngoài;
- count là số lượng theo hộp hay từng món;
- key là mã idempotency hay khóa xác thực;
- dictionary trả về có những trạng thái nào.

Có thể dùng kiểu có tên:

~~~python
from dataclasses import dataclass
from typing import NewType

Sku = NewType("Sku", str)
ReservationId = NewType("ReservationId", str)
RequestId = NewType("RequestId", str)

@dataclass(frozen=True)
class ReserveStock:
    sku: Sku
    quantity: int
    request_id: RequestId
~~~

Tên kiểu giúp công bố ý nghĩa và hỗ trợ công cụ phân tích tĩnh. NewType của Python không tự kiểm tra dữ liệu lúc chạy; nếu cần xác thực định dạng SKU hoặc số lượng dương, hãy dùng parser hoặc value object có kiểm tra.

### 4.2. Kết quả có trạng thái rõ ràng

Không nên trả một boolean:

~~~python
if inventory.reserve(sku, quantity):
    confirm_order()
else:
    show_error()
~~~

False có thể là không đủ hàng, SKU không tồn tại, lỗi tạm thời hoặc kết quả chưa xác định. Caller không thể chọn cách xử lý đúng.

Dùng kiểu kết quả phân biệt:

~~~python
from dataclasses import dataclass
from enum import Enum

class ReservationStatus(Enum):
    RESERVED = "reserved"
    INSUFFICIENT_STOCK = "insufficient_stock"
    UNKNOWN_SKU = "unknown_sku"
    PENDING = "pending"

@dataclass(frozen=True)
class ReservationResult:
    status: ReservationStatus
    reservation_id: str | None = None
    expires_at: str | None = None
~~~

Hợp đồng cần quy định trường nào có giá trị ở mỗi trạng thái. Chẳng hạn, reservation_id và expires_at bắt buộc khi RESERVED; PENDING có thể cần một request_id để truy vấn tiếp.

Trong ngôn ngữ hỗ trợ discriminated union, có thể mô tả từng trạng thái với các trường bắt buộc riêng để giảm tổ hợp dữ liệu không hợp lệ.

### 4.3. Value Object và đơn vị

Nếu số lượng phải là số nguyên dương, có thể dùng PositiveQuantity. Nếu tiền cần loại tiền và quy tắc làm tròn, dùng Money. Nếu thời điểm cần múi giờ, dùng kiểu thời gian có timezone.

Kiểu miền nên biểu đạt:

- ý nghĩa;
- đơn vị;
- phạm vi hợp lệ;
- quy tắc so sánh hoặc tính toán;
- cách chuyển đổi tại ranh giới.

Không cần tạo kiểu riêng cho mọi chuỗi hoặc số. Ưu tiên những khái niệm dễ bị truyền nhầm hoặc có quy tắc quan trọng.

### 4.4. Tránh trả kiểu của nhà cung cấp

Nếu port trả trực tiếp một SDK response, caller vẫn phụ thuộc vào nhà cung cấp:

~~~python
class PaymentPort(Protocol):
    def capture(self, payment_id: str) -> ProviderPaymentIntent:
        ...
~~~

Hãy ánh xạ về kiểu thuộc hợp đồng ứng dụng:

~~~python
@dataclass(frozen=True)
class CaptureReceipt:
    transaction_id: str
    amount: Money
    captured_at: datetime

class PaymentPort(Protocol):
    def capture(self, authorization: AuthorizationId) -> CaptureReceipt:
        ...
~~~

Adapter biết ProviderPaymentIntent và chuyển nó thành CaptureReceipt. Bên sử dụng chỉ dựa vào dữ liệu cần thiết cho quy trình.

## 5. Thiết kế ngữ nghĩa hành vi, không chỉ chữ ký

Hai implementation có cùng chữ ký vẫn có thể hành xử khác nhau. Abstraction cần quy định các bảo đảm mà caller được phép dựa vào.

### 5.1. Điều kiện trước và sau

Với thao tác reserve, hợp đồng nên nêu:

- điều kiện trước: SKU hợp lệ, quantity dương, request_id có định dạng và phạm vi phù hợp;
- kết quả thành công: một lượt giữ chỗ được tạo và có mã nhận diện;
- điều kiện sau: lượng đã giữ tăng đúng quantity, không vượt khả năng giữ;
- thất bại: trạng thái tồn kho không bị thay đổi ngoài quy tắc được công bố.

Đây là phần ngữ nghĩa của abstraction. Nếu một adapter trả RESERVED nhưng không thực sự giữ hàng, nó không tuân thủ hợp đồng dù chữ ký hoàn toàn khớp.

### 5.2. Tính lặp an toàn

Trong hệ thống phân tán, bên gọi có thể mất phản hồi sau khi thao tác đã được thực hiện. Nếu gửi lại cùng yêu cầu tạo thêm tác dụng phụ, hợp đồng chưa đáp ứng nhu cầu của caller.

Nếu yêu cầu idempotency, port cần biểu đạt một định danh yêu cầu:

~~~python
class ReservationPort(Protocol):
    def reserve(self, command: ReserveStock) -> ReservationResult:
        ...

    def get_by_request_id(self, request_id: RequestId):
        ...
~~~

Hợp đồng phải quy định cùng request_id và cùng nội dung được xem là cùng ý định; cùng request_id nhưng payload khác phải được xử lý thế nào; khóa được lưu trong bao lâu; và caller truy vấn trạng thái sau timeout ra sao.

Chỉ thêm tham số request_id mà không có bảo đảm ở phía thực hiện chưa tạo ra idempotency.

### 5.3. Đồng bộ, bất đồng bộ và thời điểm hoàn tất

Tên phương thức có thể che giấu khác biệt về thời gian:

- reserve trả về sau khi đã giữ hàng;
- submit_reservation chỉ tiếp nhận yêu cầu và xử lý sau;
- schedule_reservation tạo lịch giữ hàng trong tương lai.

Caller cần biết thao tác đã hoàn tất hay chỉ được tiếp nhận. Nếu bất đồng bộ, hợp đồng cần cho biết cách theo dõi kết quả, nhận sự kiện hoặc truy vấn trạng thái.

Không nên đổi implementation từ đồng bộ sang bất đồng bộ mà giữ nguyên chữ ký và ngầm thay đổi thời điểm hoàn tất. Đó là thay đổi ngữ nghĩa có thể phá quy trình caller.

### 5.4. Tính nhất quán và độ mới của dữ liệu

Một query có thể trả bản chiếu cập nhật chậm; một command có thể cần xác nhận từ nguồn dữ liệu có thẩm quyền. Hợp đồng nên nói rõ:

- dữ liệu có thể trễ bao lâu hoặc chỉ mang tính gần đúng;
- kết quả đọc có thể được dùng để ra quyết định ghi hay không;
- thao tác ghi có bảo đảm nguyên tử không;
- khi nào thay đổi được nhìn thấy bởi các truy vấn khác.

Ví dụ, AvailabilityQuery có thể trả số lượng để hiển thị. Checkout không nên coi con số đó là lời hứa giữ hàng. ReservationPort mới là nơi xác nhận một yêu cầu giữ chỗ cụ thể.

## 6. Thiết kế lỗi theo khả năng xử lý của caller

Một abstraction nên công bố những lỗi hoặc kết quả mà caller cần để quyết định bước tiếp theo. Nó không nên bắt caller biết exception của database, framework hoặc nhà cung cấp.

### 6.1. Phân loại lỗi có ý nghĩa

Với ReservationPort, có thể phân biệt:

| Kết quả/lỗi | Ý nghĩa với caller | Phản ứng có thể phù hợp |
|---|---|---|
| INSUFFICIENT_STOCK | Không đủ hàng tại thời điểm xử lý | Yêu cầu chọn số lượng khác |
| UNKNOWN_SKU | Mã hàng không được nhận diện | Báo mặt hàng không hợp lệ |
| INVALID_REQUEST | Dữ liệu yêu cầu không hợp lệ | Sửa dữ liệu, không thử lại nguyên trạng |
| TEMPORARILY_UNAVAILABLE | Thành phần tạm thời không đáp ứng | Thử lại theo chính sách giới hạn |
| RESULT_UNKNOWN | Không xác định được thao tác đã hoàn tất chưa | Truy vấn theo request_id trước khi gửi ý định mới |

Caller không cần biết provider trả HTTP 429 hay SDK phát RateLimitError. Adapter chuyển đổi các lỗi kỹ thuật thành kết quả theo hợp đồng.

### 6.2. Không gộp mọi lỗi thành một kết quả

Một abstraction chỉ trả False hoặc OperationFailed làm mất thông tin. Caller không biết có thể thử lại hay phải yêu cầu người dùng sửa dữ liệu.

Ngược lại, công bố hàng chục exception riêng của một nhà cung cấp cũng làm hợp đồng phụ thuộc quá nhiều chi tiết. Hãy chọn mức phân loại đủ để caller đưa ra quyết định đúng.

### 6.3. Giữ nguyên nguyên nhân kỹ thuật nội bộ

Adapter có thể chuyển lỗi:

~~~python
try:
    provider.reserve(...)
except ProviderTimeout as exc:
    raise ReservationResultUnknown() from exc
~~~

Exception gốc được giữ làm nguyên nhân để log và chẩn đoán. Caller bắt lỗi theo hợp đồng của ứng dụng, không cần import ProviderTimeout.

### 6.4. Lỗi miền hay kết quả?

Không phải mọi tình huống đều cần exception. Nếu không đủ hàng là một kết quả dự kiến trong quy trình đặt hàng, ReservationResult có thể biểu diễn trạng thái đó. Nếu quantity âm là vi phạm đầu vào, có thể trả lỗi xác thực hoặc phát exception miền theo quy ước.

Chọn một cách nhất quán dựa trên ý nghĩa:

- kết quả dự kiến mà caller cần phân nhánh có thể là kiểu kết quả;
- điều kiện đầu vào không hợp lệ có thể là lỗi xác thực;
- lỗi hạ tầng cần được chuyển đổi ở adapter;
- trạng thái chưa xác định cần được biểu diễn rõ để caller không suy diễn thành thất bại.

## 7. Tránh abstraction phản chiếu SDK hoặc database

Một cách kiểm tra hữu ích là đặt hai thiết kế cạnh nhau và hỏi thiết kế nào diễn đạt nhu cầu của caller.

### 7.1. Interface phản chiếu SDK

~~~python
class ProviderPaymentPort(Protocol):
    def payment_intents_create(self, **params): ...
    def payment_intents_confirm(self, intent_id, **params): ...
    def payment_intents_capture(self, intent_id, **params): ...
    def payment_intents_cancel(self, intent_id, **params): ...
~~~

Dấu hiệu:

- tên phương thức theo API nhà cung cấp;
- tham số dạng dictionary tự do;
- caller phải biết các field và mã trạng thái của SDK;
- kiểu trả về có thể là object của SDK;
- lỗi của SDK có thể đi qua abstraction.

### 7.2. Interface theo nghiệp vụ

~~~python
class PaymentPort(Protocol):
    def authorize(self, request: PaymentRequest) -> AuthorizationResult:
        ...

    def capture(
        self,
        authorization_id: AuthorizationId,
        amount: Money,
    ) -> CaptureResult:
        ...

    def void(
        self,
        authorization_id: AuthorizationId,
    ) -> VoidResult:
        ...
~~~

Hợp đồng theo nghiệp vụ diễn đạt điều mà Checkout hoặc Order cần. Adapter chuyển đổi yêu cầu sang API nhà cung cấp, ánh xạ phản hồi và xử lý lỗi.

### 7.3. Interface phản chiếu database

~~~python
class SqlRepository(Protocol):
    def execute(self, sql: str, params: dict):
        ...

    def commit(self):
        ...

    def rollback(self):
        ...
~~~

Nếu caller nghiệp vụ phải tự viết SQL và điều khiển transaction, abstraction vẫn để lộ database.

Hợp đồng theo nhu cầu có thể là:

~~~python
class OrderStore(Protocol):
    def get(self, order_id: OrderId) -> Order | None:
        ...

    def save(self, order: Order) -> None:
        ...
~~~

Nếu ca sử dụng cần một transaction bao trùm nhiều thao tác, hãy công bố một UnitOfWork hoặc transaction boundary có ý nghĩa với ứng dụng. Đừng buộc mọi caller tự điều khiển connection hoặc transaction của ORM.

### 7.4. Interface quá tổng quát

Một abstraction như:

~~~python
class Service(Protocol):
    def execute(self, action: str, payload: dict) -> object:
        ...
~~~

có thể che giấu mọi ràng buộc thay vì làm rõ chúng. Caller không biết action nào hợp lệ, payload có cấu trúc gì hoặc kết quả thuộc kiểu nào. Mọi quy tắc lại bị đẩy về runtime.

Hãy ưu tiên các thao tác và kiểu dữ liệu cụ thể theo nhu cầu. Sự linh hoạt chỉ có giá trị khi miền thực sự cần một tập hành động mở và hợp đồng của tập đó được xác định.

## 8. Chọn nơi đặt abstraction

Hợp đồng nên được đặt ở phía có nhu cầu sử dụng hoặc trong một module API ổn định phục vụ nhu cầu đó. Không nên đặt nó ở package của nhà cung cấp rồi bắt phần lõi import ngược vào.

### 8.1. Đặt port gần ca sử dụng

Ví dụ cấu trúc:

~~~text
src/
    checkout/
        application/
            place_order.py
            ports/
                reservation_port.py
        domain/
            order.py
    inventory_adapters/
        warehouse_http_adapter.py
    bootstrap/
        application.py
~~~

Checkout định nghĩa ReservationPort vì Checkout biết mình cần gì. WarehouseHttpAdapter thực hiện port. Bootstrap nối hai thành phần.

Trong một số hệ thống, port có thể nằm trong module application hoặc một module contracts riêng. Điều quan trọng là quyền sở hữu hợp đồng rõ ràng và nó không phụ thuộc vào adapter.

### 8.2. Không gom mọi interface vào common

Một thư mục common/contracts có thể hữu ích nếu các hợp đồng thực sự dùng chung và có chủ sở hữu rõ. Nhưng nếu mọi interface đều được chuyển vào đó chỉ để tránh import vòng, module common dễ trở thành nơi chứa mô hình của tất cả miền.

Hãy hỏi:

- Ai cần abstraction này?
- Ai quyết định ý nghĩa và thay đổi của nó?
- Có phải nhiều bên cùng cần đúng một khái niệm hay chỉ có kiểu dữ liệu giống nhau?
- Nếu đổi hợp đồng, bên nào cần được xem xét và kiểm thử?

Đặt hợp đồng ở nơi phản ánh quyền sở hữu giúp thay đổi có kiểm soát.

### 8.3. Phân biệt port đầu vào và port đầu ra

Port đầu vào thể hiện cách bên ngoài yêu cầu ứng dụng thực hiện một ca sử dụng, chẳng hạn PlaceOrder hoặc RefundPayment.

Port đầu ra thể hiện khả năng mà ứng dụng cần từ bên ngoài, chẳng hạn ReservationPort, PaymentPort hoặc OrderRepository.

Hai loại port có thể dùng cùng kiểu command hoặc result nhưng phục vụ hai hướng cộng tác khác nhau. Tên và vị trí của chúng nên giúp người đọc nhận ra bên nào đang yêu cầu và bên nào đang cung cấp khả năng.

## 9. Adapter thực hiện abstraction như thế nào?

Adapter chuyển đổi giữa hợp đồng của ứng dụng và công nghệ cụ thể. Nó có thể chuyển đổi:

- kiểu miền thành payload của nhà cung cấp;
- đơn vị nội bộ thành đơn vị API bên ngoài;
- response của SDK thành kết quả công khai;
- exception của SDK thành lỗi hợp đồng;
- mô hình lưu trữ thành domain object;
- giao thức đồng bộ thành thông điệp bất đồng bộ nếu hợp đồng cho phép.

Ví dụ:

~~~python
class WarehouseHttpAdapter:
    def __init__(self, client):
        self._client = client

    def reserve(self, command: ReserveStock) -> ReservationResult:
        response = self._client.post(
            "/v2/stock/reservations",
            json={
                "product_code": str(command.sku),
                "reserve_count": command.quantity,
                "idempotency_key": str(command.request_id),
            },
        )

        return self._map_response(response)

    def _map_response(self, response):
        if response["result"] == "OK":
            return ReservationResult(
                status=ReservationStatus.RESERVED,
                reservation_id=response["reservation_ref"],
            )
        if response["result"] == "NO_STOCK":
            return ReservationResult(
                status=ReservationStatus.INSUFFICIENT_STOCK,
            )
        if response["result"] == "UNKNOWN_PRODUCT":
            return ReservationResult(
                status=ReservationStatus.UNKNOWN_SKU,
            )
        raise WarehouseProtocolError()
~~~

Caller chỉ nhìn thấy ReservationPort và ReservationResult. Tên trường product_code, reserve_count và reservation_ref được giữ trong adapter.

Adapter phải thực hiện trung thực hợp đồng. Nếu nhà cung cấp không hỗ trợ idempotency hoặc không thể bảo đảm giữ chỗ nguyên tử, adapter không được giả vờ rằng bảo đảm đó vẫn tồn tại. Cần báo giới hạn hoặc điều chỉnh giải pháp nghiệp vụ.

## 10. Lắp ráp abstraction bằng Dependency Injection

Sau khi có port và adapter, ứng dụng cần nối chúng lại. Dependency Injection (DI) cung cấp implementation từ bên ngoài cho thành phần sử dụng.

Ví dụ:

~~~python
class PlaceOrder:
    def __init__(self, reservations: ReservationPort):
        self._reservations = reservations

    def execute(self, command):
        result = self._reservations.reserve(command.reservation)
        ...

# Composition root
http_client = WarehouseHttpClient(configuration.warehouse_url)
reservation_adapter = WarehouseHttpAdapter(http_client)
place_order = PlaceOrder(reservation_adapter)
~~~

PlaceOrder không tự tạo WarehouseHttpClient và không đọc URL từ biến môi trường. Composition root là nơi biết implementation cụ thể và cấu hình để lắp ráp ứng dụng.

### 10.1. Constructor injection

Constructor injection làm phụ thuộc bắt buộc hiển thị:

~~~python
class RefundOrder:
    def __init__(
        self,
        orders: OrderRepository,
        payments: PaymentPort,
        clock: Clock,
    ):
        self._orders = orders
        self._payments = payments
        self._clock = clock
~~~

Người đọc có thể nhận ra RefundOrder cần dữ liệu đơn hàng, khả năng hoàn tiền và thời gian. Trong test, mỗi phụ thuộc có thể được thay bằng fake phù hợp.

### 10.2. DI không sửa được hợp đồng sai

Tiêm một SDK client qua constructor vẫn làm chính sách phụ thuộc vào SDK nếu chữ ký của chính sách nhận trực tiếp kiểu SDK. Tiêm một interface tổng quát nhưng chứa các tham số riêng của nhà cung cấp cũng chưa tạo ra abstraction tốt.

Thứ tự hợp lý là:

1. Xác định nhu cầu của bên sử dụng.
2. Thiết kế hợp đồng theo nhu cầu đó.
3. Viết adapter thực hiện hợp đồng.
4. Lắp ráp adapter qua DI.

DI là cơ chế cung cấp phụ thuộc, còn chất lượng của abstraction đến từ việc thiết kế hợp đồng.

## 11. Kiểm thử abstraction bằng fake và contract test

Một abstraction có ích khi caller có thể được kiểm thử độc lập với implementation. Tuy nhiên, fake chỉ hữu ích nếu nó tuân thủ cùng ngữ nghĩa hợp đồng.

### 11.1. Fake theo hợp đồng

~~~python
class FakeReservationPort:
    def __init__(self, result):
        self.result = result
        self.requests = []

    def reserve(self, command):
        self.requests.append(command)
        return self.result

    def release(self, reservation_id):
        return None
~~~

Unit test của Checkout có thể kiểm tra phản ứng trước các kết quả:

~~~python
def test_place_order_stops_when_stock_is_insufficient():
    reservations = FakeReservationPort(
        ReservationResult(
            status=ReservationStatus.INSUFFICIENT_STOCK
        )
    )
    use_case = PlaceOrder(reservations)

    result = use_case.execute(sample_order_command())

    assert result.status == "rejected"
    assert len(reservations.requests) == 1
~~~

Test không cần kết nối tới nhà cung cấp kho. Nó xác nhận chính sách Checkout dựa trên hợp đồng ReservationPort.

### 11.2. Contract test cho adapter

Fake không chứng minh adapter thật tuân thủ hợp đồng. Cần kiểm thử adapter để xác nhận:

- payload gửi đi có đúng ý nghĩa và đơn vị;
- phản hồi của nhà cung cấp được ánh xạ chính xác;
- timeout và lỗi giao thức được chuyển thành kết quả/lỗi công khai;
- request_id được chuyển đúng để bảo vệ tính lặp an toàn;
- adapter không trả kiểu SDK hoặc entity nội bộ ra ngoài.

Có thể dùng bộ kiểm thử hợp đồng chung cho nhiều adapter. Cùng một bộ test chạy với fake, adapter HTTP hoặc adapter khác để xác nhận mọi implementation có cùng hành vi quan sát được.

### 11.3. Kiểm thử tương thích và hướng phụ thuộc

Ngoài hành vi, có thể kiểm tra:

- module nghiệp vụ không import package SDK hoặc ORM;
- port không tham chiếu kiểu của nhà cung cấp;
- kiểu trả về chỉ gồm kiểu công khai;
- thay implementation không yêu cầu sửa caller;
- thay đổi hợp đồng được đánh giá với các bên tiêu thụ.

Architecture test có thể tự động hóa một phần quy tắc import. Contract test bảo vệ ngữ nghĩa. Hai loại kiểm thử bổ sung cho nhau.

## 12. Đánh giá một abstraction có đúng mức không

Một abstraction quá hẹp có thể buộc caller thực hiện nhiều thao tác nội bộ. Một abstraction quá rộng có thể phơi nhiều khả năng không cần thiết. Một abstraction phản chiếu công nghệ làm lộ chi tiết. Cần chọn mức vừa đủ cho trách nhiệm.

### 12.1. Quá hẹp: caller phải tự điều phối

Nếu Inventory chỉ công bố:

~~~python
def get_available(sku): ...
def increase_reserved(sku, quantity): ...
~~~

Checkout có thể phải đọc trước rồi tăng reserved sau. Giữa hai thao tác, dữ liệu có thể thay đổi; caller cũng phải biết thứ tự và điều kiện thực hiện.

Một thao tác reserve có thể phù hợp hơn vì Inventory tự kiểm tra và thay đổi trạng thái trong một đơn vị nhất quán.

### 12.2. Quá rộng: caller có quyền không cần thiết

Một interface quản lý mọi hoạt động của Inventory có thể cho Checkout khả năng nhận hàng, điều chỉnh tồn kho và xuất báo cáo. Điều này làm hợp đồng khó hiểu và mở rộng phạm vi phụ thuộc.

Hãy tách theo vai trò sử dụng và cấp đúng quyền cần thiết.

### 12.3. Quá tổng quát: mất kiểu và ngữ nghĩa

Một phương thức execute nhận chuỗi action và dictionary payload có thể có vẻ linh hoạt nhưng chuyển lỗi từ thời điểm biên dịch hoặc parse sang lúc chạy. Nếu tập hành động đã biết, hãy biểu diễn chúng bằng thao tác và kiểu cụ thể.

### 12.4. Quá giống công nghệ: không che giấu được implementation

Một interface tên ProviderClientPort với các phương thức giống SDK không bảo vệ caller. Hãy đổi sang ngôn ngữ của nghiệp vụ, dùng kiểu kết quả riêng và chuyển đổi tại adapter.

### 12.5. Quá nhiều abstraction: tăng chi phí không cần thiết

Nếu một hàm thuần, ổn định và chỉ dùng trong một module không có khả năng thay đổi độc lập, thêm nhiều interface, factory và adapter có thể làm hệ thống khó đọc hơn. Hãy tạo abstraction khi nó bảo vệ ranh giới, làm rõ hợp đồng hoặc giúp thay đổi và kiểm thử độc lập.

## 13. Ví dụ tổng hợp: từ SDK thanh toán đến hợp đồng nghiệp vụ

Giả sử Checkout cần thu tiền cho một đơn hàng.

### 13.1. API phản chiếu SDK

~~~python
class CheckoutService:
    def __init__(self, stripe):
        self._stripe = stripe

    def pay(self, order):
        intent = self._stripe.PaymentIntent.create(
            amount=int(order.total * 100),
            currency="usd",
            customer=order.customer_provider_id,
            confirm=True,
        )
        if intent.status == "succeeded":
            order.status = "paid"
        return intent
~~~

Checkout đang biết:

- tên resource PaymentIntent;
- cách chuyển tiền sang đơn vị nhỏ;
- mã tiền tệ theo quy ước nhà cung cấp;
- định danh khách hàng riêng của provider;
- trạng thái succeeded;
- kiểu response của SDK.

Nếu đổi nhà cung cấp hoặc thay cách biểu diễn tiền, quy tắc Checkout phải thay đổi.

### 13.2. Thiết kế hợp đồng theo nhu cầu

~~~python
@dataclass(frozen=True)
class PaymentRequest:
    order_id: OrderId
    customer_id: CustomerId
    amount: Money
    request_id: RequestId

class PaymentStatus(Enum):
    AUTHORIZED = "authorized"
    DECLINED = "declined"
    PENDING = "pending"

@dataclass(frozen=True)
class PaymentResult:
    status: PaymentStatus
    authorization_id: str | None = None

class PaymentPort(Protocol):
    def authorize(self, request: PaymentRequest) -> PaymentResult:
        ...
~~~

Hợp đồng thể hiện:

- khoản tiền và loại tiền;
- khách hàng và đơn hàng theo định danh của ứng dụng;
- request_id để nhận diện ý định thanh toán;
- các trạng thái mà Checkout cần xử lý.

Hợp đồng cần nói rõ AUTHORIZED có nghĩa là đã giữ hạn mức hay đã thu tiền. Nếu bước thu tiền là thao tác riêng, nên có port hoặc phương thức capture với ngữ nghĩa rõ ràng.

### 13.3. Adapter chuyển đổi sang provider

~~~python
class StripePaymentAdapter:
    def __init__(self, stripe_client):
        self._client = stripe_client

    def authorize(self, request: PaymentRequest) -> PaymentResult:
        response = self._client.PaymentIntent.create(
            amount=to_minor_units(request.amount),
            currency=request.amount.currency.lower(),
            customer=lookup_provider_customer(request.customer_id),
            confirm=True,
            idempotency_key=str(request.request_id),
        )

        if response.status == "requires_capture":
            return PaymentResult(
                status=PaymentStatus.AUTHORIZED,
                authorization_id=response.id,
            )
        if response.status == "succeeded":
            return PaymentResult(
                status=PaymentStatus.AUTHORIZED,
                authorization_id=response.id,
            )
        if response.status == "processing":
            return PaymentResult(status=PaymentStatus.PENDING)
        return PaymentResult(status=PaymentStatus.DECLINED)
~~~

Đoạn code chỉ minh họa vị trí chuyển đổi. Mapping thực tế phải dựa trên hợp đồng và tài liệu của nhà cung cấp; không được ánh xạ hai trạng thái khác nhau thành cùng một kết quả nếu chúng có ý nghĩa nghiệp vụ khác nhau. Nếu provider đã thu tiền trong trạng thái succeeded còn requires_capture mới chỉ ủy quyền, hợp đồng PaymentResult cần phân biệt AUTHORIZED và CAPTURED thay vì gộp chúng.

Checkout chỉ phụ thuộc PaymentPort. Adapter chịu trách nhiệm hiểu SDK và ánh xạ trạng thái. Khi đổi provider, một adapter mới có thể thực hiện cùng hợp đồng nếu nó đáp ứng được các bảo đảm cần thiết.

### 13.4. Kiểm tra khác biệt năng lực

Nếu nhà cung cấp mới không hỗ trợ idempotency hoặc chỉ hỗ trợ capture ngay, không thể giả định nó tương đương với provider cũ. Hãy:

1. xác định bảo đảm nào là bắt buộc với nghiệp vụ;
2. kiểm tra khả năng thực tế của provider;
3. thiết kế cơ chế bổ sung nếu có thể bảo đảm an toàn;
4. nếu không thể đáp ứng, báo rõ giới hạn và xem lại quy trình;
5. kiểm thử các trường hợp timeout, gửi lặp và trạng thái chưa xác định.

Abstraction tốt không che giấu sự thật quan trọng. Nó che giấu chi tiết không cần thiết, đồng thời giữ lại những khác biệt ảnh hưởng đến quyết định của caller.

## 14. Quy trình thiết kế abstraction phản ánh nhu cầu nghiệp vụ

Khi tạo hoặc cải thiện một port, hãy thực hiện:

1. **Chọn bên sử dụng:** xác định ca sử dụng hoặc module sẽ phụ thuộc vào abstraction.
2. **Mô tả trách nhiệm:** bên sử dụng phải đưa ra quyết định hoặc hoàn thành công việc gì?
3. **Liệt kê nhu cầu:** dữ liệu, hành vi, kết quả và bảo đảm nào thực sự cần?
4. **Loại chi tiết thừa:** bỏ endpoint, kiểu SDK, ORM entity, tên bảng và cấu hình không thuộc nhu cầu.
5. **Thiết kế kiểu:** dùng command, DTO, value object, enum hoặc result type có ngữ nghĩa rõ.
6. **Định nghĩa hành vi:** điều kiện trước/sau, tính lặp, thời gian hoàn tất, tính nhất quán và lỗi.
7. **Đặt quyền sở hữu:** đặt hợp đồng ở phía có nhu cầu hoặc module API ổn định thuộc về nhu cầu đó.
8. **Viết adapter:** chuyển đổi giữa hợp đồng và công nghệ; giữ trung thực các bảo đảm.
9. **Lắp ráp bằng DI:** cung cấp implementation tại composition root.
10. **Kiểm thử:** dùng fake cho chính sách, contract test cho adapter và architecture test cho hướng phụ thuộc.
11. **Đánh giá chi phí:** bỏ abstraction chỉ chuyển tiếp hoặc quá tổng quát mà không bảo vệ ranh giới.

## 15. Checklist review

Trước khi chấp nhận một abstraction, hãy hỏi:

- [ ] Abstraction phục vụ rõ bên sử dụng nào?
- [ ] Nó mô tả khả năng mà bên sử dụng cần hay chỉ sao chép API của nhà cung cấp?
- [ ] Tên thao tác và kiểu dữ liệu dùng ngôn ngữ của nghiệp vụ?
- [ ] Tham số có chứa kiểu SDK, ORM, HTTP request hoặc schema lưu trữ không cần thiết không?
- [ ] Kết quả có phân biệt các trạng thái mà caller cần xử lý không?
- [ ] Lỗi công khai có ý nghĩa ổn định, không làm lộ exception nội bộ không?
- [ ] Hợp đồng có định nghĩa thời điểm hoàn tất, retry, idempotency và tính nhất quán nếu cần không?
- [ ] Interface có nhỏ theo vai trò và không trao quyền ngoài nhu cầu không?
- [ ] Adapter có chuyển đổi dữ liệu, đơn vị, trạng thái và lỗi ở đúng ranh giới không?
- [ ] Adapter có thực hiện trung thực các bảo đảm của hợp đồng không?
- [ ] Caller có thể dùng fake để kiểm thử mà không cần công nghệ thật không?
- [ ] Có contract test xác nhận implementation và fake cùng tuân thủ hợp đồng không?
- [ ] Abstraction có tạo lợi ích rõ ràng so với chi phí thêm lớp không?

## 16. Ghi nhớ

- Abstraction nên bắt đầu từ nhu cầu của bên sử dụng, không bắt đầu từ danh sách phương thức của SDK hoặc database.
- Port diễn đạt khả năng cần thiết bằng ngôn ngữ và kiểu dữ liệu thuộc về ứng dụng.
- Interface nhỏ theo vai trò giúp bên sử dụng không phụ thuộc vào thao tác không cần thiết.
- Hợp đồng cần thể hiện ngữ nghĩa hành vi, kết quả, lỗi, tính lặp và thời điểm hoàn tất khi những điều đó ảnh hưởng đến caller.
- Adapter chuyển đổi kiểu, đơn vị, trạng thái và lỗi của công nghệ bên ngoài sang hợp đồng công khai.
- Dependency Injection lắp ráp implementation; nó không tự sửa một abstraction được thiết kế sai.
- Fake và contract test xác nhận caller có thể hoạt động độc lập và adapter thực hiện đúng bảo đảm.
- Abstraction tốt che giấu chi tiết không cần thiết nhưng không che giấu khác biệt có ý nghĩa đối với nghiệp vụ.

Khi một hợp đồng được thiết kế theo đúng nhu cầu nghiệp vụ, công nghệ có thể thay đổi ở phía adapter mà caller vẫn làm việc với cùng khái niệm, thao tác và bảo đảm mà nó cần.
