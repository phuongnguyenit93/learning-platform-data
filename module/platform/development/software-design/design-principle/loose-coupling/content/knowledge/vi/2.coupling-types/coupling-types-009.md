# Liên kết ngữ nghĩa qua ý nghĩa ngầm của giá trị và hành vi

Hai thành phần có thể trao đổi dữ liệu mà không phụ thuộc vào cấu trúc lớp hoặc mã nguồn của nhau, nhưng vẫn khó thay đổi độc lập vì chúng cùng dựa vào một cách hiểu không được nói rõ. Chẳng hạn, một hàm gửi giá trị **10** và hàm nhận hiểu đó là phần trăm giảm giá, trong khi bên gửi lại nghĩ đó là số tiền tính bằng nghìn đồng. Cả hai phía đều chấp nhận một số nguyên, chương trình có thể chạy bình thường, nhưng kết quả nghiệp vụ sai.

Đây là một dạng **liên kết ngữ nghĩa (semantic coupling)**: các thành phần phụ thuộc vào ý nghĩa, quy ước hoặc hành vi được ngầm hiểu của nhau. Phụ thuộc đó có thể không xuất hiện trong chữ ký hàm, kiểu dữ liệu, schema hay giao diện công khai. Nó nằm trong những điều mà bên gửi và bên nhận cùng giả định.

Trong thiết kế liên kết lỏng, ta cần làm cho ý nghĩa quan trọng trở nên tường minh và có thể kiểm tra. Bài học này tập trung vào ý nghĩa ngầm của giá trị và hành vi, cách nhận diện liên kết ngữ nghĩa, cách thể hiện hợp đồng rõ ràng và cách kiểm thử để thay đổi triển khai không làm các thành phần hiểu sai nhau.

## 1. Liên kết ngữ nghĩa là gì?

Một hợp đồng kỹ thuật thường cho biết dữ liệu có hình dạng gì và thao tác được gọi như thế nào. Hợp đồng ngữ nghĩa còn phải giải thích dữ liệu **có nghĩa gì**, thao tác **đảm bảo điều gì**, trạng thái **được chuyển đổi ra sao** và bên sử dụng **có thể dựa vào hành vi nào**.

Ví dụ, một API nhận yêu cầu:

~~~json
{
  "amount": 100,
  "status": 2,
  "active": true
}
~~~

Schema có thể xác nhận **amount** là số, **status** là số nguyên và **active** là boolean. Nhưng schema chưa trả lời được:

- **amount** là 100 đồng, 100 nghìn đồng hay 100 đơn vị tiền tệ nhỏ nhất?
- **status = 2** có nghĩa là đã thanh toán, đang xử lý hay đã hủy?
- **active = true** có nghĩa là tài khoản đang được phép đăng nhập, đăng ký còn hiệu lực hay bản ghi chưa bị xóa?

Nếu các câu trả lời chỉ tồn tại trong trí nhớ của người viết hoặc trong một đoạn mã ở nơi khác, các thành phần đang liên kết với nhau qua quy ước ẩn.

Liên kết ngữ nghĩa khác với liên kết cấu trúc:

| Loại phụ thuộc | Bên sử dụng phải biết | Ví dụ |
|---|---|---|
| Cấu trúc | Tên trường, kiểu dữ liệu, chữ ký, lớp hoặc định dạng | Bên gọi cần trường **customer_id** kiểu chuỗi |
| Ngữ nghĩa | Ý nghĩa, đơn vị, phạm vi hợp lệ, quy tắc chuyển trạng thái hoặc bảo đảm của thao tác | Bên gọi phải hiểu **amount** là VND và thao tác **reserve** giữ hàng trong một khoảng thời gian |

Hai loại có thể xuất hiện cùng lúc. Một API có schema ổn định vẫn có thể thay đổi ý nghĩa của trường mà không làm chương trình báo lỗi. Ngược lại, việc đổi tên một trường có thể là thay đổi cấu trúc dù ý nghĩa không đổi.

Không thể loại bỏ mọi chia sẻ ngữ nghĩa giữa các thành phần. Chúng phải thống nhất một số khái niệm để cộng tác. Mục tiêu là đưa các quy ước quan trọng vào hợp đồng có chủ sở hữu, có phạm vi rõ và có thể kiểm thử, thay vì để chúng tồn tại dưới dạng giả định không được kiểm soát.

## 2. Ý nghĩa ngầm trong giá trị

### 2.1. Số và chuỗi mang nhiều nghĩa

Giá trị nguyên thủy như số, chuỗi và boolean rất tiện trao đổi, nhưng bản thân kiểu dữ liệu thường không thể hiện đủ ý nghĩa nghiệp vụ.

~~~python
def apply_discount(total, value):
    return total - value

final_total = apply_discount(500_000, 10)
~~~

Người đọc không thể biết **10** là 10 đồng, 10 phần trăm hay 10 điểm giảm giá. Nếu bên gọi và bên nhận chọn hai cách hiểu khác nhau, lỗi không nhất thiết xuất hiện ở thời điểm chạy.

Một ví dụ khác là dùng chuỗi tự do để biểu diễn trạng thái:

~~~python
if order.status == "paid":
    ship_order(order)
~~~

Ở một mô-đun khác, trạng thái tương tự có thể được viết là **PAID**, **payment_complete** hoặc **2**. Mỗi nơi tự chọn cách viết sẽ tạo ra nhiều quy ước khó đồng bộ. Ngay cả khi tất cả cùng dùng một chuỗi, các thành phần vẫn có thể bất đồng về thời điểm được phép chuyển sang trạng thái đó.

**Cách xử lý:** đặt tên cho giá trị có ý nghĩa, tập trung các giá trị trạng thái vào một tập lựa chọn có kiểm soát và mô tả đơn vị hoặc phạm vi hợp lệ. Hằng số có tên giúp loại bỏ số hoặc chuỗi khó hiểu, nhưng chỉ đổi **2** thành **PAID** vẫn chưa giải thích được chính sách nào cho phép một đơn hàng trở thành đã thanh toán.

### 2.2. Đơn vị và quy ước biểu diễn

Hai giá trị có cùng kiểu số có thể biểu diễn các đại lượng khác nhau:

- mét và kilomet;
- giây và mili giây;
- đồng và nghìn đồng;
- phần trăm và điểm cơ bản (basis point);
- nhiệt độ Celsius và Fahrenheit.

Nếu một hàm nhận **timeout=5000**, bên gọi có thể hiểu là 5.000 giây trong khi bên nhận hiểu là 5.000 mili giây. Nếu một dịch vụ gửi **discount=15**, bên kia có thể áp dụng 15% hoặc 15 điểm cơ bản.

Hãy đưa đơn vị vào tên hoặc kiểu dữ liệu, ví dụ **timeout_ms**, **distance_km**, **discount_percent**. Với đại lượng quan trọng, có thể tạo kiểu giá trị riêng để tránh truyền nhầm:

~~~python
from dataclasses import dataclass
from decimal import Decimal

@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str

@dataclass(frozen=True)
class Percentage:
    value: Decimal

def apply_percentage_discount(
    price: Money,
    discount: Percentage,
) -> Money:
    discounted = price.amount * (
        Decimal("1") - discount.value / Decimal("100")
    )
    return Money(
        amount=discounted,
        currency=price.currency,
    )
~~~

Ở đây, kiểu **Money** buộc dữ liệu tiền có cả số tiền và loại tiền; **Percentage** cho biết giá trị được hiểu theo phần trăm. Ví dụ minh họa này giả định mức giảm nằm trong khoảng hợp lệ và hai số tiền cùng loại tiền; hệ thống thực tế cần kiểm tra các điều kiện đó tại nơi tạo hoặc sử dụng giá trị.

Kiểu dữ liệu riêng làm hợp đồng dễ đọc và giúp phát hiện một số lỗi sớm. Tuy nhiên, tên kiểu không thay thế quy tắc nghiệp vụ. Hợp đồng vẫn cần nói rõ cách làm tròn, số chữ số thập phân, cách xử lý tiền tệ khác nhau và giới hạn của phần trăm.

### 2.3. Giá trị đặc biệt và trạng thái thiếu

Một số hệ thống dùng **0**, **-1**, chuỗi rỗng hoặc **null** để biểu diễn nhiều tình huống:

- chưa có dữ liệu;
- không tìm thấy;
- không áp dụng;
- giá trị hợp lệ bằng không;
- thao tác thất bại.

Những ý nghĩa này không tương đương. Ví dụ, số lượng hàng bằng **0** có thể là kết quả hợp lệ, trong khi **-1** có thể được dùng làm dấu hiệu lỗi. Nếu bên nhận không biết quy ước, nó có thể coi lỗi là dữ liệu hợp lệ hoặc bỏ qua một trường hợp cần xử lý.

~~~python
def get_available_stock(sku):
    stock = inventory_lookup(sku)
    if stock is None:
        return -1
    return stock
~~~

Người gọi phải biết **-1** nghĩa là không tìm thấy SKU. Một bên tiêu thụ khác có thể hiển thị **-1** như số lượng tồn kho thực tế.

Hãy biểu diễn các kết quả khác nhau bằng trạng thái hoặc kiểu kết quả tường minh:

~~~python
from dataclasses import dataclass
from enum import Enum

class LookupStatus(Enum):
    FOUND = "found"
    NOT_FOUND = "not_found"

@dataclass(frozen=True)
class StockLookup:
    status: LookupStatus
    quantity: int | None
~~~

Hợp đồng cần quy định rằng **quantity** có giá trị khi **status** là **FOUND**, và không có giá trị khi **status** là **NOT_FOUND**. Trong ngôn ngữ có kiểu đại số hoặc kiểu **Result**/**Option**, có thể dùng các kiểu đó để biểu đạt điều kiện này trực tiếp hơn. Dù chọn cách nào, không nên để một giá trị đặc biệt mang nhiều ý nghĩa mà không có quy ước kiểm soát.

### 2.4. Boolean và cờ điều khiển mơ hồ

Một tham số boolean thường ngắn gọn nhưng có thể che giấu ý nghĩa:

~~~python
create_invoice(order, True)
~~~

**True** có nghĩa là gửi email, tự động ghi nhận thanh toán, phát hành hóa đơn ngay hay bỏ qua bước xác nhận? Khi một hàm có nhiều boolean, người gọi khó đọc được ý định:

~~~python
process_order(order, True, False, True)
~~~

Đặt tên tham số khi gọi hoặc thay boolean bằng một lựa chọn có ý nghĩa:

~~~python
process_order(
    order,
    send_receipt_email=True,
    reserve_stock=True,
)
~~~

Nếu các lựa chọn thực sự là những chế độ loại trừ nhau, hãy dùng enum hoặc kiểu cấu hình chuyên biệt. Nếu một hàm có quá nhiều cờ điều khiển độc lập, đó có thể là dấu hiệu hàm đang gánh nhiều trách nhiệm. Việc đặt tên giúp ý định rõ hơn, nhưng cần xem lại thiết kế khi các cờ làm thay đổi đáng kể quy trình nghiệp vụ.

## 3. Ý nghĩa ngầm trong hành vi

Liên kết ngữ nghĩa không chỉ nằm trong dữ liệu. Hai thành phần còn có thể dựa vào những điều không được nói rõ về cách thao tác hoạt động.

### 3.1. Thứ tự và thời điểm thực hiện

Giả sử một quy trình gọi ba thao tác:

~~~python
validate_order(order)
reserve_stock(order)
confirm_order(order)
~~~

Nếu **confirm_order** chỉ hợp lệ sau khi giữ chỗ hàng thành công, thứ tự gọi là một phần của hợp đồng. Nếu điều kiện này chỉ nằm trong đầu người viết, một nhóm khác có thể gọi **confirm_order** trước hoặc gọi lại nhiều lần.

Hãy thể hiện điều kiện chuyển trạng thái trong API và mô hình nghiệp vụ. Ví dụ, thay vì cung cấp nhiều thao tác khiến bên gọi phải tự điều phối trạng thái nội bộ, có thể cung cấp một thao tác cấp cao **place_order** chịu trách nhiệm kiểm tra và thực hiện quy trình. Nếu quy trình cần nhiều bước riêng, hợp đồng phải nêu rõ trạng thái trước, trạng thái sau và điều kiện để chuyển bước.

Thời điểm cũng quan trọng. Một thao tác **schedule_delivery** có thể tạo lịch giao trong tương lai, còn **dispatch_delivery** có thể yêu cầu giao ngay. Tên gần giống nhau không đủ để suy ra hành vi. Cần nói rõ thao tác bắt đầu công việc, hoàn tất công việc hay chỉ tiếp nhận yêu cầu.

### 3.2. Tác dụng phụ và tính lặp an toàn

Tên hàm **charge_customer** có thể khiến bên gọi nghĩ rằng mỗi lần gọi sẽ thu tiền một lần. Trong thực tế, mạng có thể mất phản hồi sau khi nhà cung cấp thanh toán đã xử lý yêu cầu. Bên gọi thử lại và vô tình thu tiền hai lần nếu thao tác không hỗ trợ tính lặp an toàn.

Một hợp đồng cộng tác cần làm rõ:

- thao tác có thay đổi trạng thái hay chỉ đọc dữ liệu;
- thao tác có thể được gọi lại với cùng yêu cầu hay không;
- nếu gọi lại thì có tạo thêm hiệu ứng hay trả về kết quả đã có;
- khi nào thao tác được coi là hoàn tất;
- bên gọi phải xử lý timeout và kết quả không xác định như thế nào.

Với thao tác có thể được gửi lặp, có thể dùng mã yêu cầu duy nhất hoặc khóa idempotency để nhận diện cùng một ý định nghiệp vụ. Bên cung cấp phải định nghĩa phạm vi và thời gian lưu khóa, cũng như cách xử lý khi cùng khóa được gửi với payload khác. Chỉ thêm trường **request_id** mà không quy định hành vi của bên nhận chưa tạo ra bảo đảm idempotency.

### 3.3. Ý nghĩa của lỗi và kết quả

Một phản hồi HTTP **200** chỉ cho biết yêu cầu được xử lý ở mức giao thức; nó không nhất thiết có nghĩa nghiệp vụ đã hoàn tất. Tương tự, **false** có thể có nghĩa là không đủ hàng, đơn hàng đã bị hủy, người dùng không có quyền hoặc hệ thống tạm thời không thể xử lý.

Nếu mọi thất bại đều bị gộp thành một giá trị, bên gọi không biết nên thử lại, yêu cầu người dùng sửa dữ liệu hay dừng quy trình. Hợp đồng nên phân biệt các kết quả có ý nghĩa và chỉ ra cách xử lý:

| Kết quả | Ý nghĩa | Hành động thường phù hợp |
|---|---|---|
| **INSUFFICIENT_STOCK** | Không đủ số lượng tại thời điểm xử lý | Thông báo hoặc yêu cầu chọn số lượng khác |
| **INVALID_REQUEST** | Dữ liệu yêu cầu không hợp lệ | Sửa dữ liệu; không thử lại nguyên trạng |
| **TEMPORARILY_UNAVAILABLE** | Thành phần chưa thể xử lý tạm thời | Có thể thử lại theo chính sách giới hạn |
| **ALREADY_PROCESSED** | Ý định nghiệp vụ đã được xử lý trước đó | Trả về hoặc truy vấn kết quả hiện có |

Mã lỗi chỉ hữu ích khi ý nghĩa và điều kiện phát sinh được thống nhất. Đừng để bên gọi phải phân tích câu thông báo tự do để quyết định logic nghiệp vụ.

### 3.4. Sự kiện và ngữ nghĩa nghiệp vụ

Trong kiến trúc hướng sự kiện, tên sự kiện cần mô tả điều đã xảy ra. **OrderCreated**, **OrderSubmitted** và **OrderConfirmed** có thể tương ứng với ba thời điểm khác nhau. Nếu một bên phát **OrderCreated** ngay khi nhận biểu mẫu, bên nhận lại hiểu đó là đơn hàng đã được kiểm tra và chấp nhận, các quy trình phía sau có thể chạy quá sớm.

Một hợp đồng sự kiện nên nêu:

- điều kiện nghiệp vụ để phát sự kiện;
- thời điểm sự kiện được coi là đã xảy ra;
- định danh đối tượng và định danh sự kiện;
- thời gian sự kiện và quy ước múi giờ;
- phiên bản schema và ý nghĩa các trường;
- khả năng giao trùng, giao trễ hoặc sai thứ tự;
- trách nhiệm của bên tiêu thụ khi không xử lý được.

Tên sự kiện ở dạng quá chung như **OrderUpdated** thường buộc bên tiêu thụ phải so sánh nhiều trường để đoán thay đổi có ý nghĩa gì. Sự kiện biểu đạt rõ sự kiện nghiệp vụ như **PaymentCaptured** hoặc **OrderCancelled** giúp bên nhận hiểu ý định tốt hơn, miễn là điều kiện phát sự kiện được định nghĩa nhất quán.

## 4. Làm cho ý nghĩa trở nên tường minh

Không có một kỹ thuật duy nhất xử lý mọi dạng liên kết ngữ nghĩa. Chọn cách biểu đạt phù hợp với rủi ro và phạm vi sử dụng của giá trị hoặc hành vi.

### 4.1. Dùng tên có nghĩa và hằng số có chủ đích

Thay số hoặc chuỗi khó hiểu bằng tên mô tả ý nghĩa:

~~~python
# Khó hiểu
if retry_count > 3:
    stop_request()

# Dễ đọc hơn
MAX_RETRY_ATTEMPTS = 3

if retry_count > MAX_RETRY_ATTEMPTS:
    stop_request()
~~~

Hằng số đặt tên giúp người đọc hiểu con số đại diện cho điều gì và tập trung nơi cần thay đổi. Nếu giá trị có phạm vi hoặc đơn vị, hãy đưa thông tin đó vào tên hoặc tài liệu, ví dụ **REQUEST_TIMEOUT_MS**. Không gom các hằng số không liên quan vào một nơi chỉ để tập trung chúng; nên đặt chúng gần chính sách hoặc thành phần sở hữu ý nghĩa.

### 4.2. Dùng enum và kiểu miền nghiệp vụ

Enum phù hợp với tập lựa chọn hữu hạn, có tên rõ:

~~~python
from enum import Enum

class OrderStatus(Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
~~~

Enum giảm lỗi gõ sai và giúp tập giá trị được nhận diện trong mã nguồn. Tuy nhiên, enum không tự định nghĩa được mọi chuyển trạng thái hợp lệ. Ví dụ, một đơn hàng đã hủy có được xác nhận lại hay không là quy tắc nghiệp vụ cần được mô tả và thực thi ở nơi sở hữu đơn hàng.

Với khái niệm quan trọng, dùng value object hoặc kiểu miền nghiệp vụ để gom dữ liệu cùng quy tắc hợp lệ. **Money**, **EmailAddress**, **PositiveQuantity**, **DistanceKm** có thể bảo vệ người dùng khỏi nhầm lẫn giữa các giá trị cùng kiểu nguyên thủy. Kiểu nên nhỏ, bất biến khi phù hợp và kiểm tra điều kiện tại điểm tạo.

Không cần tạo một kiểu mới cho mọi chuỗi hoặc số. Hãy ưu tiên những giá trị có đơn vị, quy tắc, vòng đời hoặc ý nghĩa khác biệt đủ quan trọng để việc nhầm lẫn gây lỗi.

### 4.3. Thể hiện kết quả và trạng thái một cách rõ ràng

Thay vì trả về **None**, **-1** hoặc **False** với nhiều ý nghĩa, hãy định nghĩa kết quả có thể phân biệt:

~~~python
from dataclasses import dataclass
from enum import Enum

class ReservationStatus(Enum):
    RESERVED = "reserved"
    INSUFFICIENT_STOCK = "insufficient_stock"
    UNKNOWN_SKU = "unknown_sku"

@dataclass(frozen=True)
class ReservationResult:
    status: ReservationStatus
    reservation_id: str | None
~~~

Hợp đồng cần nêu rằng **reservation_id** chỉ có khi trạng thái là **RESERVED**, đồng thời quy định kết quả khi yêu cầu bị gửi lặp hoặc dịch vụ không thể xác định trạng thái. Kiểu kết quả tốt giúp bên gọi xử lý theo nhánh rõ ràng thay vì suy luận từ giá trị đặc biệt.

### 4.4. Đặt tên hành vi theo bảo đảm thực tế

Tên thao tác nên mô tả điều mà bên cung cấp thực sự bảo đảm:

| Tên chung hoặc dễ hiểu sai | Tên cụ thể hơn | Điều cần ghi trong hợp đồng |
|---|---|---|
| **save_order** | **create_order_draft** hoặc **submit_order** | Lưu bản nháp hay tiếp nhận đơn để xử lý? |
| **send_payment** | **authorize_payment** hoặc **capture_payment** | Chỉ giữ hạn mức hay thực sự thu tiền? |
| **get_stock** | **get_available_to_sell_quantity** | Số lượng vật lý, số lượng khả dụng hay số lượng sau khi trừ phần đã giữ? |
| **process_request** | **reserve_stock** | Có giữ chỗ ngay không, giữ trong bao lâu, và có thể gọi lại an toàn không? |

Tên cụ thể giảm khả năng hiểu sai nhưng không thay thế hợp đồng. Nếu thao tác có tác dụng phụ, thời gian xử lý hoặc điều kiện thất bại quan trọng, hãy mô tả chúng tại API và kiểm thử.

### 4.5. Chuẩn hóa thời gian, tiền tệ và dữ liệu miền

Các miền như thời gian và tiền tệ thường có quy tắc dễ bị bỏ sót:

- **Thời gian:** phân biệt thời điểm tuyệt đối với ngày lịch; quy định múi giờ, định dạng và độ chính xác; lưu hoặc truyền timestamp theo quy ước rõ ràng. **2026-12-11** là một ngày, còn **2026-12-11T09:00:00Z** là một thời điểm UTC.
- **Tiền tệ:** luôn gắn số tiền với mã tiền tệ; quy định số chữ số thập phân, cách làm tròn và cách xử lý chuyển đổi. Không giả định mọi loại tiền có cùng số chữ số thập phân.
- **Định danh:** phân biệt ID nội bộ, mã hiển thị, mã bên ngoài và khóa idempotency. Hai chuỗi trông giống nhau có thể có phạm vi duy nhất và vòng đời khác nhau.
- **Đơn vị đo:** thể hiện đơn vị trong kiểu hoặc tên trường; quy định cách chuyển đổi và làm tròn.
- **Dữ liệu thiếu:** phân biệt không được cung cấp, không biết, không áp dụng và giá trị rỗng hợp lệ.

Khi dữ liệu đi qua nhiều mô-đun hoặc dịch vụ, nên chuẩn hóa cách biểu diễn tại ranh giới và giữ quy tắc chuyển đổi ở adapter hoặc thành phần sở hữu miền dữ liệu. Tránh để từng bên tự chuyển đổi theo giả định riêng.

## 5. Viết hợp đồng ngữ nghĩa giữa các thành phần

Một hợp đồng cộng tác đầy đủ nên trả lời cả câu hỏi về hình dạng lẫn ý nghĩa. Với một thao tác quan trọng, hãy mô tả:

1. **Mục đích:** thao tác giải quyết nhu cầu nghiệp vụ nào?
2. **Đầu vào:** từng trường có ý nghĩa, đơn vị, phạm vi và điều kiện hợp lệ ra sao?
3. **Đầu ra:** kết quả biểu thị điều gì; trường nào luôn có, trường nào chỉ có trong một trạng thái?
4. **Chuyển trạng thái:** trạng thái trước và sau thao tác là gì; điều kiện nào cho phép chuyển?
5. **Tác dụng phụ:** dữ liệu nào được ghi, thông điệp nào được phát, bên thứ ba nào được gọi?
6. **Thời gian:** thao tác đồng bộ hay bất đồng bộ; khi nào có thể coi là hoàn tất?
7. **Lỗi và thử lại:** lỗi nào có thể thử lại; thao tác có idempotent không; timeout để lại trạng thái xác định hay chưa xác định?
8. **Tương thích:** thay đổi nào có thể được thêm vào mà không làm bên tiêu thụ cũ hiểu sai?

Ví dụ, hợp đồng **reserve_stock** có thể mô tả ngắn như sau:

~~~text
Mục đích:
    Giữ chỗ số lượng hàng được yêu cầu cho một đơn hàng.

Đầu vào:
    sku: mã hàng do Inventory sở hữu.
    quantity: số nguyên dương, tính theo đơn vị bán của SKU.
    request_id: định danh duy nhất cho một ý định giữ chỗ.

Kết quả:
    RESERVED: đã giữ chỗ; trả về reservation_id và expires_at.
    INSUFFICIENT_STOCK: không đủ hàng tại thời điểm xử lý.
    UNKNOWN_SKU: không tồn tại mã hàng.

Bảo đảm:
    Cùng request_id và cùng nội dung yêu cầu không tạo thêm lần giữ chỗ.
    reservation_id có hiệu lực đến expires_at theo UTC.
    Timeout không khẳng định thao tác thất bại; bên gọi cần truy vấn
    trạng thái theo request_id trước khi quyết định gửi yêu cầu mới.
~~~

Đoạn hợp đồng này làm rõ đơn vị của quantity, ý nghĩa của kết quả, tính lặp an toàn và cách hiểu timeout. Khi triển khai thay đổi, các bên có thể đối chiếu hành vi thực tế với những bảo đảm đã thống nhất.

### 5.1. Đặt quyền sở hữu ngữ nghĩa đúng chỗ

Thành phần sở hữu một khái niệm nghiệp vụ nên chịu trách nhiệm định nghĩa và duy trì ý nghĩa của khái niệm đó. Ví dụ, Inventory định nghĩa thế nào là số lượng có thể bán; Checkout không nên tự tính lại bằng cách đọc các bảng nội bộ của Inventory.

Một thành phần tiêu thụ có thể tạo mô hình riêng để phục vụ nhu cầu của mình, nhưng cần chuyển đổi rõ ràng qua adapter hoặc lớp chống ăn mòn (anti-corruption layer) khi hai miền dùng từ hoặc quy tắc khác nhau. Không nên ép mọi hệ thống dùng chung một mô hình chỉ vì chúng có vài trường dữ liệu giống nhau.

Nếu hai nhóm dùng cùng tên **Customer**, hãy kiểm tra xem họ có đang nói về cùng một khái niệm không. Bộ phận bán hàng có thể quan tâm đến người mua; bộ phận thanh toán quan tâm đến chủ thể chịu trách nhiệm trả tiền; hệ thống hỗ trợ có thể quan tâm đến người liên hệ. Một tên chung không bảo đảm ngữ nghĩa chung.

### 5.2. Quản lý thay đổi hợp đồng

Khi ý nghĩa của một trường hoặc hành vi thay đổi, đó là thay đổi hợp đồng ngay cả khi schema không đổi. Ví dụ, trước đây **available_quantity** đã trừ hàng giữ chỗ; sau thay đổi, trường này trả về tổng số lượng vật lý. Tên và kiểu dữ liệu vẫn giống nhau nhưng bên tiêu thụ có thể tính sai số hàng được phép bán.

Để quản lý thay đổi:

- ưu tiên bổ sung trường hoặc giá trị theo cách bên tiêu thụ cũ có thể xử lý an toàn;
- không âm thầm đổi đơn vị, phạm vi, thời điểm hoặc điều kiện của một giá trị;
- nếu không thể giữ ngữ nghĩa cũ, tạo phiên bản hoặc trường mới và công bố lộ trình chuyển đổi;
- xác định bên tiêu thụ đang dựa vào những bảo đảm nào trước khi loại bỏ hành vi cũ;
- ghi nhận thay đổi ngữ nghĩa trong tài liệu phát hành và kiểm thử hợp đồng.

Một thay đổi có thể tương thích về cú pháp nhưng không tương thích về ngữ nghĩa. Đánh giá tương thích phải xem bên tiêu thụ cũ có tiếp tục diễn giải đúng dữ liệu và hành vi hay không.

## 6. Kiểm thử liên kết ngữ nghĩa

Kiểm thử hình dạng dữ liệu chỉ xác nhận cấu trúc. Để phát hiện liên kết ngữ nghĩa, cần kiểm tra ý nghĩa và bảo đảm tại nơi các thành phần cộng tác.

| Phạm vi | Cách kiểm thử | Ví dụ cần xác nhận |
|---|---|---|
| Hàm hoặc value object | Unit test | Phần trăm được áp dụng đúng; tiền tệ không bị bỏ mất; giá trị ngoài phạm vi bị từ chối |
| Đối tượng cộng tác | Unit test với fake tuân thủ hợp đồng | Khi giữ chỗ thất bại, đơn hàng không chuyển sang trạng thái đã xác nhận |
| Mô-đun | Kiểm thử API công khai và chuyển đổi mô hình | Mô-đun tiêu thụ nhận đúng ý nghĩa khi adapter đổi kiểu dữ liệu nội bộ |
| Dịch vụ | Contract test giữa bên cung cấp và bên tiêu thụ | Đơn vị, mã lỗi, trạng thái, tính idempotent và ngữ nghĩa sự kiện được diễn giải giống nhau |
| Quy trình xuyên dịch vụ | Integration hoặc end-to-end test có chọn lọc | Timeout, giao lặp hoặc sự kiện đến trễ không làm quy trình tạo hiệu ứng nghiệp vụ sai |

Ví dụ kiểm thử hợp đồng cần xác nhận **reserve_stock** không tạo thêm lần giữ chỗ khi cùng một yêu cầu được gửi lại. Một kiểm thử chỉ xác nhận phản hồi có trường **reservation_id** sẽ không phát hiện việc dịch vụ tạo hai bản ghi cho cùng ý định.

~~~python
def test_repeated_request_does_not_create_second_reservation(
    inventory,
):
    first = inventory.reserve_stock(
        sku="BOOK-01",
        quantity=2,
        request_id="checkout-739",
    )
    second = inventory.reserve_stock(
        sku="BOOK-01",
        quantity=2,
        request_id="checkout-739",
    )

    assert first.reservation_id == second.reservation_id
    assert inventory.reservation_count("BOOK-01") == 1
~~~

Đây là ví dụ kiểm thử cho một hợp đồng idempotency cụ thể; cách triển khai thực tế cần bảo đảm tính nguyên tử khi có nhiều yêu cầu đồng thời. Kiểm thử hợp đồng nên được chạy với phiên bản bên cung cấp mà bên tiêu thụ thực sự sử dụng, hoặc trong quy trình tích hợp tự động giữa hai nhóm.

Fake và mock cũng phải giữ đúng ý nghĩa. Nếu mock luôn trả về **True** cho thao tác **reserve**, kiểm thử của Checkout có thể bỏ qua tình huống không đủ hàng. Hãy tạo fake có hành vi phù hợp hoặc bổ sung các trường hợp lỗi quan trọng để xác nhận bên gọi phản ứng đúng.

## 7. Nhận diện liên kết ngữ nghĩa trong mã nguồn và hệ thống

Khi xem xét một API, hàm hoặc thông điệp, hãy chú ý những dấu hiệu sau:

- Nhiều số hoặc chuỗi cố định xuất hiện ở các mô-đun mà không có tên hay tài liệu chung.
- Cùng một trường được gọi bằng một tên nhưng mỗi bên áp dụng đơn vị, phạm vi hoặc thời điểm khác nhau.
- Một giá trị boolean, **null**, chuỗi rỗng hoặc số âm đại diện cho nhiều trạng thái nghiệp vụ.
- Bên gọi phải biết thứ tự thao tác nội bộ hoặc tự đoán trạng thái nào cho phép hành động tiếp theo.
- Tên hàm hoặc sự kiện chung chung buộc bên tiêu thụ phải suy luận tác dụng phụ.
- Bên gọi phải phân tích thông báo lỗi tự do hoặc kiểm tra một chuỗi không ổn định để quyết định nghiệp vụ.
- Một thay đổi giữ nguyên schema nhưng làm các bên tiêu thụ xử lý khác trước.
- Kiểm thử chỉ kiểm tra trường và kiểu dữ liệu mà không xác nhận ý nghĩa hoặc bảo đảm.

Một cách rà soát hữu ích là chọn một giá trị đi qua ranh giới và lần theo toàn bộ hành trình: nơi tạo, nơi chuyển đổi, nơi lưu, nơi tiêu thụ và nơi hiển thị. Ở mỗi bước, hỏi “Giá trị này có nghĩa chính xác là gì?”, “Đơn vị nào được dùng?”, “Ai có quyền thay đổi nó?” và “Điều gì xảy ra nếu nó thiếu, trễ hoặc được gửi lại?”.

## 8. Ví dụ tổng hợp: ý nghĩa của số lượng hàng

Giả sử Inventory trả về:

~~~json
{
  "sku": "BOOK-01",
  "quantity": 12
}
~~~

Checkout hiểu **quantity** là số lượng có thể bán. Inventory lại hiểu đó là tổng số lượng vật lý trong kho. Nếu đã có 5 sản phẩm được giữ chỗ, Checkout có thể nhận thêm đơn hàng vượt quá lượng thực sự có thể bán.

Vấn đề nằm ở ý nghĩa của **quantity**, không phải kiểu dữ liệu hay tên trường. Có một số cách xử lý:

1. Định nghĩa rõ **quantity** là gì và thống nhất với tất cả bên tiêu thụ. Cách này phù hợp nếu khái niệm thực sự dùng chung.
2. Tách các khái niệm thành trường có tên cụ thể như **on_hand_quantity**, **reserved_quantity** và **available_to_sell_quantity**. Chỉ công bố những trường cần thiết cho bên tiêu thụ.
3. Nếu Checkout chỉ cần biết có thể giữ chỗ hay không, cung cấp thao tác **reserve_stock** để Inventory tự áp dụng quy tắc tồn kho. Điều này giữ quy tắc sở hữu tại Inventory và tránh để Checkout tự tính từ nhiều trường.

Ví dụ hợp đồng rõ hơn:

~~~json
{
  "sku": "BOOK-01",
  "on_hand_quantity": 12,
  "reserved_quantity": 5,
  "available_to_sell_quantity": 7,
  "unit": "item"
}
~~~

Hợp đồng cũng phải nói rõ các trường được tính tại cùng một thời điểm hay chỉ là ảnh chụp gần nhất. Nếu dữ liệu có thể thay đổi ngay sau khi đọc, Checkout không nên coi **available_to_sell_quantity** là lời hứa giữ chỗ. Thao tác giữ chỗ mới là nơi xác nhận khả năng đáp ứng một yêu cầu cụ thể.

Ví dụ cho thấy tên trường rõ hơn làm giảm sự mơ hồ, còn hành vi nghiệp vụ được đặt tại đúng nơi sở hữu giúp giảm liên kết ngữ nghĩa giữa các mô-đun.

## 9. Nguyên tắc thực hành

Khi thiết kế hoặc sửa một ranh giới cộng tác, hãy thực hiện các bước sau:

1. Xác định các giá trị và hành vi mà bên sử dụng đang phải tự diễn giải.
2. Làm rõ ý nghĩa, đơn vị, phạm vi hợp lệ, trạng thái và tác dụng phụ.
3. Chọn cách biểu đạt phù hợp: tên rõ ràng, enum, value object, kiểu kết quả hoặc hợp đồng thao tác.
4. Đặt quyền sở hữu quy tắc tại thành phần chịu trách nhiệm nghiệp vụ; chuyển đổi giữa các mô hình qua ranh giới có chủ đích.
5. Ghi nhận các bảo đảm quan trọng trong tài liệu API hoặc schema sự kiện.
6. Viết kiểm thử xác nhận ý nghĩa và hành vi, bao gồm trường hợp lỗi, thử lại và thay đổi trạng thái.
7. Khi thay đổi ý nghĩa, đánh giá tương thích với mọi bên tiêu thụ và cung cấp lộ trình chuyển đổi.

Không cần biến mọi giá trị thành một lớp riêng hoặc tạo tài liệu dài cho mọi hàm. Hãy ưu tiên các quy ước có khả năng gây lỗi nghiệp vụ, ảnh hưởng đến nhiều thành phần hoặc khó phát hiện qua kiểm thử cấu trúc. Trừu tượng hóa chỉ hữu ích khi nó làm ý nghĩa rõ hơn và đặt trách nhiệm ở đúng nơi.

## 10. Ghi nhớ

- Liên kết ngữ nghĩa xuất hiện khi các thành phần dựa vào cùng một cách hiểu ngầm về giá trị hoặc hành vi.
- Số, chuỗi, boolean, giá trị thiếu, đơn vị, thời gian và trạng thái đều có thể che giấu ý nghĩa nghiệp vụ.
- Thứ tự gọi, tác dụng phụ, tính idempotent, thời điểm hoàn tất và ý nghĩa lỗi là một phần của hợp đồng hành vi.
- Tên rõ, enum, value object, kiểu kết quả và API có ngữ nghĩa giúp làm lộ các giả định quan trọng.
- Thành phần sở hữu một khái niệm nên định nghĩa quy tắc của khái niệm đó; bên tiêu thụ dựa vào hợp đồng công khai.
- Kiểm thử cần xác nhận ý nghĩa và bảo đảm, không chỉ kiểm tra tên trường và kiểu dữ liệu.

Khi một thành phần thay đổi mà các thành phần khác vẫn nhận đúng ý nghĩa của dữ liệu và hành vi, ranh giới cộng tác đã bảo vệ được hệ thống khỏi một nguồn tác động dây chuyền khó nhận ra.
