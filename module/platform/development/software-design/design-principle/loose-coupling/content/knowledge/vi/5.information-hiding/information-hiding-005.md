# Nhận diện kiểu triển khai và ngoại lệ nội bộ bị lộ qua API

Một API có thể có tên phương thức rõ ràng và tài liệu đầy đủ nhưng vẫn khiến bên sử dụng phụ thuộc chặt vào cách triển khai bên trong. Điều này xảy ra khi API công bố những kiểu dữ liệu chỉ có ý nghĩa với framework hoặc thư viện cụ thể, trả về đối tượng lưu trữ nội bộ, yêu cầu người gọi biết cấu trúc của nhà cung cấp, hoặc để ngoại lệ nội bộ thoát ra ngoài ranh giới.

Khi các chi tiết đó trở thành một phần của API, bên sử dụng có thể bắt đầu dựa vào chúng. Đổi ORM, thay SDK, chuyển thư viện HTTP hoặc tổ chức lại tầng lưu trữ khi ấy có thể buộc nhiều nơi sửa theo, dù nhu cầu nghiệp vụ không thay đổi. Đây là vấn đề về **che giấu thông tin (information hiding)** và **liên kết lỏng (loose coupling)**.

Bài học này tập trung nhận diện hai nhóm rò rỉ thường gặp: kiểu triển khai và ngoại lệ nội bộ. Ta sẽ tìm hiểu cách phát hiện chúng trong chữ ký API, kiểu trả về, tham số, lỗi và tài liệu; cách thiết kế hợp đồng công khai ổn định; cách chuyển đổi lỗi ở ranh giới; và cách kiểm thử để chi tiết nội bộ không vô tình trở thành cam kết công khai.

## 1. API công khai nên thể hiện điều gì?

API là ranh giới mà qua đó một thành phần cho phép thành phần khác yêu cầu hành vi hoặc sử dụng dữ liệu. API có thể là:

- phương thức công khai của một lớp;
- interface hoặc package được module khác sử dụng;
- thư viện được công bố cho ứng dụng khác;
- endpoint HTTP hoặc RPC;
- thông điệp và sự kiện trao đổi giữa các dịch vụ.

Một API tốt thể hiện những gì người sử dụng cần biết để cộng tác: mục đích thao tác, đầu vào, đầu ra, điều kiện hợp lệ, kết quả nghiệp vụ và các lỗi mà bên gọi có thể xử lý. API nên bảo vệ người sử dụng khỏi những chi tiết không thuộc hợp đồng mà họ cần.

Ví dụ, Checkout cần yêu cầu giữ chỗ một mặt hàng. Nó cần biết mã hàng, số lượng và kết quả giữ chỗ. Nó thường không cần biết Inventory dùng ORM nào, bảng được đặt tên ra sao, driver cơ sở dữ liệu là gì hoặc thư viện kết nối có kiểu ngoại lệ nào.

Hãy phân biệt:

| Phần của hợp đồng | Bên sử dụng cần biết | Chi tiết thường nên được che giấu |
|---|---|---|
| Tham số | Dữ liệu và ý nghĩa nghiệp vụ cần truyền | Đối tượng session, connection hoặc request nội bộ của framework |
| Kiểu trả về | Kết quả có ý nghĩa và cấu trúc ổn định | ORM entity, cursor, response object của SDK hoặc model nội bộ |
| Ngoại lệ | Các tình huống thất bại có thể xử lý theo hợp đồng | Stack trace, exception class của driver, tên bảng và lỗi nội bộ |
| Hành vi | Bảo đảm, tác dụng phụ, điều kiện và thời điểm hoàn tất | Trình tự câu lệnh, thuật toán hoặc cơ chế lưu trữ riêng |

Che giấu thông tin không có nghĩa là API phải mơ hồ hoặc không cung cấp đủ thông tin để xử lý lỗi. Mục tiêu là công bố đúng mức thông tin ổn định và có ý nghĩa đối với bên sử dụng.

## 2. Kiểu triển khai bị lộ qua API

Một kiểu triển khai bị lộ khi chữ ký hoặc dữ liệu mà API công bố buộc người sử dụng phải biết một công nghệ, thư viện, framework hoặc cấu trúc nội bộ cụ thể.

### 2.1. Lộ kiểu của framework hoặc thư viện

Ví dụ, một service nghiệp vụ nhận trực tiếp session của ORM:

~~~python
from sqlalchemy.orm import Session

class InventoryService:
    def __init__(self, session: Session):
        self._session = session

    def reserve(self, sku: str, quantity: int):
        ...
~~~

Nếu InventoryService là API mà các module nghiệp vụ khác sử dụng, chữ ký trên làm lộ SQLAlchemy. Người gọi phải biết cách tạo session, quản lý transaction và vòng đời session. Khi thay ORM hoặc cách quản lý giao dịch, các bên sử dụng có thể phải thay đổi theo.

Nếu session chỉ là chi tiết của adapter lưu trữ, hãy giữ nó bên trong adapter:

~~~python
class InventoryRepository:
    def __init__(self, session_factory):
        self._session_factory = session_factory

    def find_stock(self, sku):
        with self._session_factory() as session:
            ...
~~~

Lớp nghiệp vụ có thể phụ thuộc vào một hợp đồng lưu trữ theo nhu cầu của nó:

~~~python
from typing import Protocol

class StockStore(Protocol):
    def get_available_quantity(self, sku: str) -> int:
        ...

    def save_reservation(self, reservation) -> None:
        ...
~~~

Trong ví dụ này, session và cách truy vấn thuộc về adapter. StockStore công bố những thao tác mà chính sách nghiệp vụ cần.

Không phải mọi kiểu framework đều phải bị loại khỏi mọi API. Một API nội bộ của adapter có thể dùng kiểu của framework nếu đó là phạm vi phù hợp. Vấn đề xuất hiện khi kiểu đó vượt qua ranh giới mà lẽ ra phải độc lập với framework.

### 2.2. Lộ ORM entity hoặc mô hình lưu trữ

Một repository có thể trả về trực tiếp entity của ORM:

~~~python
class UserRepository:
    def find_by_id(self, user_id) -> UserOrmModel:
        return self._session.query(UserOrmModel).get(user_id)
~~~

Nếu API này được nhiều module sử dụng, các bên có thể bắt đầu:

- truy cập trường chỉ phục vụ lưu trữ như trạng thái session hoặc metadata ORM;
- dựa vào lazy loading và quan hệ được ORM tải tự động;
- sửa thuộc tính rồi mong transaction được ghi tự động;
- kiểm tra trạng thái entity hoặc kiểu proxy do ORM tạo;
- dùng cấu trúc bảng như mô hình nghiệp vụ.

Khi entity hoặc mapping thay đổi, nhiều bên sử dụng có thể bị ảnh hưởng. Đặc biệt, lazy loading có thể khiến một thao tác đọc tưởng như đơn giản lại phát sinh truy vấn hoặc lỗi khi session đã đóng.

Có thể chuyển entity nội bộ sang một mô hình công khai phù hợp với nhu cầu:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class UserProfile:
    user_id: str
    display_name: str
    email: str

class UserRepository:
    def find_profile(self, user_id: str) -> UserProfile | None:
        entity = self._load_user_entity(user_id)
        if entity is None:
            return None

        return UserProfile(
            user_id=str(entity.id),
            display_name=entity.display_name,
            email=entity.email_address,
        )
~~~

UserProfile biểu đạt dữ liệu mà bên gọi cần. Entity vẫn có thể thay đổi cách ánh xạ, quan hệ hoặc cơ chế lưu trữ mà không bắt người sử dụng biết các chi tiết đó.

Việc tạo DTO hoặc mô hình riêng cũng có chi phí chuyển đổi và bảo trì. Chỉ cần tách khi có ranh giới thực sự cần bảo vệ, ví dụ khi nhiều module sử dụng dữ liệu, mô hình lưu trữ thay đổi độc lập với nghiệp vụ, hoặc entity đang làm lộ hành vi không thuộc API.

### 2.3. Lộ kiểu trả về của SDK hoặc client bên ngoài

Một lớp thanh toán có thể trả nguyên response của nhà cung cấp:

~~~python
class PaymentGateway:
    def capture(self, payment_id: str):
        return stripe_client.PaymentIntent.capture(payment_id)
~~~

Bên gọi khi đó phải hiểu kiểu PaymentIntent, trường trạng thái, cấu trúc lỗi và quy ước của SDK. Nếu đổi nhà cung cấp, mọi nơi đọc response có thể phải sửa.

API nghiệp vụ nên trả kết quả có ý nghĩa ổn định:

~~~python
from dataclasses import dataclass
from enum import Enum

class CaptureStatus(Enum):
    CAPTURED = "captured"
    DECLINED = "declined"
    PENDING = "pending"

@dataclass(frozen=True)
class CaptureResult:
    status: CaptureStatus
    transaction_id: str | None = None

class PaymentService:
    def __init__(self, provider):
        self._provider = provider

    def capture(self, payment_id: str) -> CaptureResult:
        response = self._provider.capture(payment_id)
        return self._map_provider_response(response)
~~~

Adapter chuyển response của nhà cung cấp thành CaptureResult. Bên gọi dựa vào trạng thái nghiệp vụ thay vì kiểu SDK.

### 2.4. Lộ kiểu cấu hình, kết nối và đối tượng điều khiển

Các tham số như **HttpServletRequest**, **DbConnection**, **RequestContext**, **FrameworkContext** hoặc đối tượng cấu hình lớn có thể kéo nhiều chi tiết vào API.

Ví dụ:

~~~python
def create_order(request, database_connection, app_context):
    ...
~~~

Chữ ký này không nói rõ thao tác thực sự cần gì. Bên gọi phải dựng các đối tượng framework hoặc hạ tầng dù ca sử dụng chỉ cần mã khách hàng, danh sách sản phẩm và một khả năng lưu đơn.

Hãy xác định dữ liệu và khả năng cụ thể mà thao tác cần:

~~~python
def create_order(command: CreateOrderCommand) -> OrderResult:
    ...
~~~

Nếu thao tác cần lưu dữ liệu, có thể nhận một port hẹp qua constructor. Nếu cần thông tin người dùng hiện tại, truyền một định danh hoặc ngữ cảnh nghiệp vụ đã được chuẩn hóa. Tránh truyền một đối tượng request khổng lồ chỉ để đọc một trường.

### 2.5. Lộ cấu trúc dữ liệu nội bộ

API cũng có thể làm lộ cách biểu diễn nội bộ dù không dùng kiểu của thư viện ngoài. Ví dụ:

~~~json
{
  "stock_table_row": {
    "warehouse_fk": 7,
    "qty_reserved_col": 3,
    "qty_total_col": 15,
    "row_version": 18
  }
}
~~~

Các tên trường phản ánh schema lưu trữ. Bên sử dụng có thể dựa vào chúng và tự tính lượng khả dụng. Nếu schema đổi hoặc quy tắc tồn kho thay đổi, nhiều bên có thể phải sửa.

Một API phù hợp hơn có thể công bố:

~~~json
{
  "sku": "BOOK-01",
  "available_to_sell_quantity": 12,
  "unit": "item"
}
~~~

Nếu bên gọi chỉ cần yêu cầu giữ chỗ, một thao tác **reserve_stock** có thể còn phù hợp hơn việc công bố số lượng để bên gọi tự tính. Hãy chọn hợp đồng theo nhu cầu thực tế và giữ quy tắc sở hữu dữ liệu tại thành phần chịu trách nhiệm.

## 3. Ngoại lệ nội bộ bị lộ qua API

Ngoại lệ là một phần của hành vi API. Khi một phương thức có thể phát sinh lỗi, bên gọi cần biết các loại lỗi nào có ý nghĩa và cách xử lý chúng.

Ngoại lệ nội bộ bị lộ khi lỗi từ tầng dưới thoát qua ranh giới mà không được chuyển đổi. Chúng có thể là:

- exception của driver cơ sở dữ liệu;
- exception của ORM;
- exception của SDK thanh toán hoặc dịch vụ ngoài;
- lỗi phân tích cú pháp hoặc giải mã;
- exception của framework web;
- exception tùy biến chỉ có ý nghĩa bên trong một module.

### 3.1. Trả nguyên ngoại lệ của tầng lưu trữ

~~~python
class UserRepository:
    def get_user(self, user_id):
        try:
            return self._session.query(UserOrmModel).filter_by(
                id=user_id
            ).one()
        except NoResultFound:
            raise
~~~

Nếu caller phải import **NoResultFound** từ ORM để bắt trường hợp không có người dùng, API repository đang làm lộ thư viện lưu trữ.

Khi đổi ORM, caller cũng phải đổi kiểu exception. Ngoài ra, cùng một exception của ORM có thể phát sinh từ nhiều thao tác khác nhau và không thể hiện ý nghĩa nghiệp vụ mà caller cần.

Hãy chuyển lỗi tại ranh giới:

~~~python
class UserNotFoundError(Exception):
    pass

class UserRepository:
    def get_user(self, user_id):
        try:
            return self._load_user(user_id)
        except NoResultFound as exc:
            raise UserNotFoundError(user_id) from exc
~~~

Trong thực tế, nếu UserNotFound là kết quả bình thường của truy vấn, API có thể chọn trả về **None** hoặc một kiểu **Option** thay vì dùng exception. Hãy chọn một quy ước nhất quán và mô tả rõ.

### 3.2. Lộ exception của nhà cung cấp

Một dịch vụ thanh toán có thể gọi SDK:

~~~python
def capture_payment(payment_id):
    return provider.capture(payment_id)
~~~

Nếu SDK phát **CardDeclinedError**, **RateLimitError**, **AuthenticationError** hoặc exception khác, những kiểu này có thể thoát đến bên gọi. Khi đó, nghiệp vụ Checkout phải biết danh sách lỗi riêng của nhà cung cấp và tự quyết định lỗi nào có thể thử lại.

Hãy ánh xạ lỗi kỹ thuật thành các lỗi hoặc kết quả thuộc hợp đồng của module:

~~~python
class PaymentDeclinedError(Exception):
    pass

class PaymentProviderUnavailableError(Exception):
    pass

class PaymentService:
    def __init__(self, provider):
        self._provider = provider

    def capture(self, payment_id):
        try:
            return self._provider.capture(payment_id)
        except ProviderCardDeclined as exc:
            raise PaymentDeclinedError(
                "Payment was declined"
            ) from exc
        except (ProviderTimeout, ProviderUnavailable) as exc:
            raise PaymentProviderUnavailableError(
                "Payment provider is temporarily unavailable"
            ) from exc
~~~

Caller chỉ cần hiểu hai tình huống thuộc hợp đồng thanh toán. Exception gốc được giữ làm nguyên nhân để phục vụ chẩn đoán nội bộ, nhưng không bắt caller phụ thuộc vào kiểu của SDK.

### 3.3. Lộ exception chứa thông tin nội bộ

Thông báo lỗi hoặc stack trace có thể chứa:

- đường dẫn tệp và tên lớp nội bộ;
- câu lệnh SQL hoặc tên bảng;
- endpoint nội bộ và địa chỉ máy chủ;
- dữ liệu đầu vào, định danh hoặc thông tin nhạy cảm;
- tên thư viện, phiên bản và cấu trúc triển khai;
- chi tiết xác thực hoặc thông tin cấu hình.

Nếu trả nguyên exception qua API HTTP hoặc RPC, thông tin triển khai có thể bị công bố ra ngoài và tạo rủi ro bảo mật. Nó cũng khiến bên tiêu thụ dựa vào thông báo lỗi vốn không ổn định.

Ví dụ phản hồi không phù hợp:

~~~json
{
  "error": "sqlalchemy.exc.IntegrityError",
  "message": "duplicate key value violates constraint users_email_key",
  "trace": "File /srv/app/repositories/user.py, line 82 ..."
}
~~~

Phản hồi công khai nên dùng mã lỗi và thông điệp phù hợp với hợp đồng:

~~~json
{
  "code": "EMAIL_ALREADY_REGISTERED",
  "message": "Email address is already registered",
  "request_id": "req-7f92"
}
~~~

Chi tiết kỹ thuật có thể được ghi vào log nội bộ có kiểm soát, gắn với request_id để đội vận hành tra cứu. Không nên đưa stack trace hoặc dữ liệu nhạy cảm vào phản hồi công khai.

### 3.4. Ngoại lệ không phải lúc nào cũng cần chuyển thành một exception mới

Không cần bọc mọi exception một cách máy móc. Nếu một module nội bộ nhỏ và ổn định được thiết kế để chia sẻ cùng kiểu lỗi, việc dùng chung exception có thể hợp lý.

Nên chuyển đổi khi:

- kiểu lỗi thuộc thư viện hoặc nhà cung cấp mà bên sử dụng không nên biết;
- cùng một lỗi kỹ thuật cần được diễn giải thành một kết quả nghiệp vụ;
- lỗi chứa thông tin nội bộ không nên công khai;
- bên gọi cần chính sách thử lại hoặc xử lý khác với tầng bên dưới;
- API cần giữ ổn định khi thay công nghệ.

Không nên chuyển tất cả lỗi thành một exception chung như **OperationFailed** nếu caller cần phân biệt các tình huống quan trọng. Việc làm mất ngữ nghĩa lỗi cũng là một dạng hợp đồng kém.

## 4. Cách thiết kế hợp đồng công khai ổn định

### 4.1. Chọn kiểu dữ liệu thuộc về API

Kiểu công khai nên mô tả khái niệm mà bên sử dụng cần, không phản chiếu cấu trúc của framework hoặc database.

Ví dụ, thay vì trả ORM entity:

~~~python
def get_order(order_id) -> OrderOrmEntity:
    ...
~~~

Có thể trả DTO hoặc value object:

~~~python
from dataclasses import dataclass
from decimal import Decimal

@dataclass(frozen=True)
class OrderSummary:
    order_id: str
    total: Decimal
    currency: str
    status: str
~~~

Kiểu dữ liệu công khai nên có phạm vi rõ. Chỉ đưa trường cần thiết cho mục đích sử dụng; tránh trả cả đối tượng nội bộ rồi trông chờ caller không truy cập những trường không được hỗ trợ.

### 4.2. Giữ API hẹp và theo nhu cầu

Một interface nên công bố các thao tác cần thiết cho một trách nhiệm. Nếu API có hàng chục phương thức quản lý session, transaction, query, cache và cấu hình, có thể nó đang phản ánh hạ tầng thay vì nhu cầu nghiệp vụ.

Ví dụ, Checkout có thể cần:

~~~python
class InventoryPort:
    def reserve(self, sku: str, quantity: int):
        ...

    def release(self, reservation_id: str):
        ...
~~~

Nó không nhất thiết cần API tổng quát **execute_sql**, **get_session**, **commit** hoặc **load_entity**. Những thao tác đó có thể thuộc adapter hoặc một ranh giới khác.

### 4.3. Công bố kết quả và lỗi có ý nghĩa

Hợp đồng nên phân biệt:

- dữ liệu không tìm thấy;
- dữ liệu đầu vào không hợp lệ;
- xung đột nghiệp vụ;
- thao tác bị từ chối;
- lỗi tạm thời có thể thử lại;
- lỗi không xác định hoặc lỗi hệ thống.

Có thể dùng kiểu kết quả, enum, exception công khai hoặc mã lỗi API. Điều quan trọng là mỗi kết quả có ý nghĩa rõ và có quy tắc xử lý.

Ví dụ:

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
    reservation_id: str | None = None
~~~

Hợp đồng cần mô tả khi nào **reservation_id** có giá trị và thao tác có thể được gọi lại an toàn hay không. Enum giúp nhận diện các trạng thái nhưng không thay thế tài liệu về ngữ nghĩa.

### 4.4. Chuyển đổi ở đúng ranh giới

Adapter hoặc lớp chống ăn mòn (anti-corruption layer) có thể chuyển đổi:

- kiểu SDK thành DTO hoặc value object của ứng dụng;
- ORM entity thành mô hình mà bên sử dụng cần;
- mã phản hồi của nhà cung cấp thành trạng thái nghiệp vụ;
- exception của driver thành lỗi công khai;
- đơn vị hoặc quy ước dữ liệu bên ngoài thành quy ước nội bộ đã thống nhất.

Chuyển đổi nên nằm ở nơi biết cả hai phía của hợp đồng. Không nên bắt mọi caller tự chuyển đổi vì mỗi nơi có thể diễn giải khác nhau.

Ví dụ:

~~~text
Caller / module nghiệp vụ
          |
          v
    API công khai
          |
          v
   Adapter / mapper
      |         |
      v         v
    SDK       ORM
      |         |
      +----+----+
           |
     Nhà cung cấp / DB
~~~

Caller biết API công khai. Adapter biết kiểu và lỗi của SDK hoặc ORM, sau đó chuyển đổi thành dữ liệu và lỗi thuộc hợp đồng ứng dụng.

## 5. Xử lý ngoại lệ theo từng loại ranh giới

Không phải mọi ranh giới có cùng cách công bố lỗi. Cần chọn cơ chế phù hợp với caller.

| Ranh giới | Cách biểu đạt lỗi phù hợp | Chi tiết cần giữ nội bộ |
|---|---|---|
| Hàm hoặc đối tượng | Kết quả, exception miền hoặc exception công khai có ý nghĩa | Exception thư viện không thuộc hợp đồng |
| Module hoặc package | Tập lỗi công khai có tài liệu, hoặc kiểu kết quả | Lỗi nội bộ của module con và stack trace |
| Thư viện | Exception công khai ổn định, có phân loại rõ | Exception của dependency bên trong |
| HTTP API | Mã trạng thái, error code và thông điệp công khai | Stack trace, SQL, đường dẫn và thông tin hạ tầng |
| Dịch vụ RPC hoặc message | Mã lỗi hoặc trạng thái theo schema và giao thức | Kiểu exception của runtime hoặc SDK nội bộ |

### 5.1. Lỗi có thể xử lý và lỗi không thể xử lý

Một lỗi nên được công bố nếu caller có thể đưa ra quyết định có ý nghĩa dựa trên nó. Ví dụ:

- **INSUFFICIENT_STOCK:** người dùng có thể chọn số lượng khác;
- **PAYMENT_DECLINED:** người dùng có thể chọn phương thức thanh toán khác;
- **INVALID_INPUT:** caller có thể sửa dữ liệu;
- **TEMPORARY_UNAVAILABLE:** có thể thử lại theo chính sách;
- **NOT_FOUND:** caller có thể thông báo tài nguyên không tồn tại.

Các lỗi như lỗi cú pháp SQL, mất kết nối socket hoặc lỗi nội bộ của ORM thường không cần xuất hiện nguyên dạng trong API nghiệp vụ. Chúng có thể được chuyển thành lỗi hệ thống có ý nghĩa ở ranh giới và được ghi lại nội bộ để chẩn đoán.

### 5.2. Giữ nguyên nguyên nhân để chẩn đoán

Chuyển đổi ngoại lệ không đồng nghĩa xóa bỏ nguyên nhân gốc. Trong Python, dùng **raise ... from exc** để giữ chuỗi nguyên nhân trong log hoặc công cụ chẩn đoán nội bộ:

~~~python
try:
    provider.capture(payment_id)
except ProviderTimeout as exc:
    raise PaymentProviderUnavailableError(
        "Payment provider did not respond in time"
    ) from exc
~~~

Ở biên HTTP, bộ xử lý lỗi có thể ánh xạ PaymentProviderUnavailableError thành một phản hồi ổn định. Stack trace và exception gốc được ghi vào hệ thống log có kiểm soát, không gửi cho client.

### 5.3. Không bắt lỗi quá rộng rồi giả vờ thành công

Mẫu sau che giấu mọi lỗi:

~~~python
def save_profile(profile):
    try:
        repository.save(profile)
    except Exception:
        return True
~~~

Caller nhận **True** dù thao tác có thể đã thất bại. Hợp đồng khi ấy không còn đáng tin cậy và lỗi khó điều tra.

Chỉ bắt những exception mà thành phần biết cách xử lý hoặc chuyển đổi. Với lỗi không dự kiến, hãy để nó đi đến bộ xử lý lỗi ở ranh giới phù hợp, ghi log và trả phản hồi hệ thống chung mà không tiết lộ nội bộ.

### 5.4. Không dùng thông điệp lỗi làm hợp đồng máy đọc

Caller không nên kiểm tra chuỗi:

~~~python
try:
    payment.capture(payment_id)
except Exception as exc:
    if "card declined" in str(exc).lower():
        show_payment_error()
~~~

Thông điệp có thể đổi theo phiên bản, ngôn ngữ hoặc nhà cung cấp. Hãy dùng exception type công khai hoặc error code ổn định:

~~~python
try:
    payment.capture(payment_id)
except PaymentDeclinedError:
    show_payment_error()
except PaymentProviderUnavailableError:
    show_retry_message()
~~~

Thông điệp dành cho người dùng có thể được bản địa hóa riêng; mã lỗi dành cho chương trình cần ổn định và có tài liệu.

## 6. Ví dụ tổng hợp: API người dùng

Giả sử module hồ sơ người dùng dùng ORM để truy vấn dữ liệu và một thư viện gửi email.

### 6.1. API làm lộ kiểu và lỗi nội bộ

~~~python
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

class ProfileService:
    def __init__(self, session: Session, mail_client):
        self._session = session
        self._mail_client = mail_client

    def create_profile(self, data):
        profile = UserOrmModel(**data)
        try:
            self._session.add(profile)
            self._session.commit()
            self._mail_client.send_welcome(profile.email)
            return profile
        except IntegrityError:
            self._session.rollback()
            raise
~~~

API này làm lộ:

- kiểu Session của SQLAlchemy;
- entity UserOrmModel;
- exception IntegrityError;
- kiểu và hành vi của mail_client;
- khả năng transaction và gửi email được phối hợp ra sao.

Caller có thể phải biết ORM để tạo service, đọc entity và bắt exception. Nếu gửi email thất bại sau khi commit, caller cũng cần hiểu rằng hồ sơ đã được lưu dù thao tác tổng thể phát sinh lỗi.

### 6.2. Thiết kế lại ranh giới

Hãy công bố lệnh và kết quả theo ngôn ngữ của module:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class CreateProfileCommand:
    email: str
    display_name: str

@dataclass(frozen=True)
class Profile:
    profile_id: str
    email: str
    display_name: str

class EmailAlreadyRegisteredError(Exception):
    pass

class ProfileServiceUnavailableError(Exception):
    pass
~~~

Service nhận các port cần thiết:

~~~python
class ProfileService:
    def __init__(self, profiles, welcome_sender):
        self._profiles = profiles
        self._welcome_sender = welcome_sender

    def create_profile(self, command: CreateProfileCommand) -> Profile:
        try:
            profile = self._profiles.create(
                email=command.email,
                display_name=command.display_name,
            )
        except DuplicateEmailRecord as exc:
            raise EmailAlreadyRegisteredError(
                "Email address is already registered"
            ) from exc

        self._welcome_sender.send(profile.email)
        return Profile(
            profile_id=str(profile.id),
            email=profile.email,
            display_name=profile.display_name,
        )
~~~

Đây là phác thảo về ranh giới; trong hệ thống thực tế, việc gửi email thường cần được điều phối qua outbox hoặc quy trình bất đồng bộ để xử lý trường hợp lưu hồ sơ thành công nhưng gửi thông báo thất bại. Điểm chính là API công khai dùng command, Profile và lỗi thuộc module. ORM entity, DuplicateEmailRecord và client gửi thư nằm phía sau adapter.

Caller có thể dùng:

~~~python
try:
    profile = profile_service.create_profile(command)
except EmailAlreadyRegisteredError:
    show_duplicate_email()
except ProfileServiceUnavailableError:
    show_temporary_error()
~~~

Caller không cần import SQLAlchemy hoặc biết loại lỗi của thư viện gửi email.

## 7. Kiểm tra API để phát hiện rò rỉ

Khi review API, hãy kiểm tra chữ ký, kiểu trả về, ngoại lệ và tài liệu. Các dấu hiệu sau đáng được xem xét:

- Tham số hoặc kiểu trả về thuộc package framework, ORM hoặc SDK mà caller không nên biết.
- API trả trực tiếp entity, query, cursor, session, response object hoặc object cấu hình nội bộ.
- Caller phải gọi phương thức riêng của thư viện để hoàn tất thao tác.
- Caller cần kiểm tra thuộc tính nội bộ hoặc trạng thái proxy của một đối tượng.
- Tài liệu yêu cầu caller bắt exception của driver, ORM hoặc nhà cung cấp.
- Lỗi công khai chứa tên bảng, câu SQL, stack trace, đường dẫn hoặc endpoint nội bộ.
- Logic nghiệp vụ phân nhánh theo mã lỗi hoặc chuỗi thông báo riêng của SDK.
- Thay một thư viện buộc phải sửa nhiều module không sử dụng trực tiếp thư viện đó.

Một số câu hỏi giúp đánh giá:

1. Nếu thay ORM hoặc SDK, chữ ký API có phải đổi không?
2. Caller có thể sử dụng API mà không cài hoặc import framework nội bộ không?
3. Kiểu trả về có mô tả nhu cầu của caller hay phản ánh cách dữ liệu được lưu?
4. Caller cần bắt những exception nào, và chúng thuộc về ai?
5. Lỗi nào có thể được caller xử lý; lỗi nào chỉ có ý nghĩa cho người vận hành?
6. API có cung cấp đủ thông tin để xử lý mà không tiết lộ chi tiết nhạy cảm không?
7. Các kiểu và exception được công bố có được tài liệu hóa và kiểm thử như hợp đồng không?

Không phải mọi xuất hiện của tên framework trong toàn bộ mã nguồn đều là lỗi. Hãy kiểm tra phạm vi ranh giới: kiểu ORM trong adapter lưu trữ có thể hợp lý; kiểu ORM trong API nghiệp vụ dùng bởi nhiều module có thể là rò rỉ.

## 8. Kiểm thử để ngăn kiểu và ngoại lệ bị lộ

Kiểm thử cần xác nhận cả API công khai lẫn cách adapter chuyển đổi chi tiết triển khai.

| Loại kiểm thử | Điều cần xác nhận | Ví dụ |
|---|---|---|
| Unit test | Caller xử lý đúng DTO, kết quả và lỗi công khai | Checkout xử lý INSUFFICIENT_STOCK đúng |
| Contract test | API chỉ công bố kiểu và lỗi đã định nghĩa | Không trả ORM entity hoặc exception của SDK |
| Adapter test | Lỗi và dữ liệu bên ngoài được chuyển đổi đúng | IntegrityError được ánh xạ thành EmailAlreadyRegisteredError |
| Architecture test | Module nghiệp vụ không phụ thuộc package nội bộ | Domain không import SQLAlchemy hoặc SDK |
| API compatibility test | Thay đổi không phá hợp đồng đã công bố | Schema phản hồi và error code giữ tương thích |

Có thể viết một kiểm thử đơn giản xác nhận module nghiệp vụ không import một số package hạ tầng:

~~~python
def test_profile_domain_does_not_import_orm():
    imports = collect_imports("src/profile/domain")

    forbidden = (
        "sqlalchemy",
        "stripe",
        "framework.web",
    )

    assert not any(
        imported.startswith(prefix)
        for imported in imports
        for prefix in forbidden
    )
~~~

Đây là mã giả minh họa; dự án cần dùng công cụ phân tích import phù hợp với ngôn ngữ và cấu trúc thực tế. Danh sách cấm phải phản ánh ranh giới kiến trúc đã thống nhất.

Contract test cho API có thể xác nhận kiểu trả về chỉ gồm DTO được công bố và lỗi nằm trong tập đã định nghĩa. Với HTTP API, có thể kiểm tra schema phản hồi, mã lỗi, trường dữ liệu và việc không có stack trace hoặc thông tin nội bộ.

Kiểm thử không nên chỉ xác nhận rằng một exception đã được đổi tên. Nó cần kiểm tra ý nghĩa: caller có phân biệt được lỗi đầu vào, xung đột nghiệp vụ và lỗi tạm thời hay không; có thể quyết định thử lại đúng lúc không; phản hồi có giữ thông tin cần thiết để xử lý không.

## 9. Thay đổi API mà không làm lộ thêm chi tiết

Một API công khai có thể đã lộ kiểu hoặc exception nội bộ trong thời gian dài. Loại bỏ chúng cần có lộ trình nếu đã có caller phụ thuộc vào hành vi cũ.

### 9.1. Xác định phạm vi sử dụng

Tìm những nơi đang:

- import kiểu của framework hoặc SDK từ API;
- đọc trường nội bộ của entity hoặc response;
- bắt exception riêng của thư viện;
- phân tích thông báo lỗi;
- gọi các phương thức phụ trợ chỉ tồn tại để hỗ trợ kiểu triển khai cũ.

Mục tiêu là xác định caller nào thực sự phụ thuộc vào chi tiết đó trước khi thay hợp đồng.

### 9.2. Công bố kiểu và lỗi ổn định

Tạo DTO, value object, enum hoặc exception công khai theo nhu cầu của caller. Viết tài liệu về ý nghĩa, điều kiện phát sinh và cách xử lý. Đặt mapper tại ranh giới để chuyển dữ liệu và lỗi nội bộ sang hợp đồng mới.

### 9.3. Chuyển caller theo từng bước

Nếu API cũ đã được sử dụng rộng rãi:

1. Bổ sung API mới với kiểu dữ liệu và lỗi ổn định.
2. Chuyển từng caller sang API mới.
3. Theo dõi và cảnh báo các lần sử dụng API cũ nếu có cơ chế phù hợp.
4. Đánh dấu API cũ là deprecated và công bố thời điểm ngừng hỗ trợ.
5. Xóa API cũ sau khi đã chuyển đổi và xác nhận không còn caller hợp lệ.

Không nên âm thầm đổi kiểu hoặc thay exception mà không thông báo. Đó vẫn là thay đổi hợp đồng và có thể phá vỡ caller ngay cả khi nghiệp vụ không đổi.

### 9.4. Giữ log nội bộ hữu ích

Khi chuyển lỗi, hãy giữ nguyên nhân và thông tin tương quan cần thiết trong log nội bộ. Ghi nhận request ID, mã lỗi, loại thao tác và thành phần liên quan. Tránh ghi dữ liệu nhạy cảm hoặc toàn bộ payload nếu không cần thiết.

API công khai cần ổn định và an toàn; log nội bộ cần đủ thông tin để chẩn đoán. Hai mục tiêu này có thể cùng được đáp ứng bằng cách tách lỗi công khai khỏi chi tiết kỹ thuật nội bộ.

## 10. Những sai lầm thường gặp

### 10.1. Bọc mọi kiểu bằng một DTO nhưng vẫn lộ cấu trúc nội bộ

Tạo một lớp DTO không tự bảo đảm che giấu thông tin. Nếu DTO có các trường như **orm_state**, **database_row_id**, **provider_response** hoặc **sdk_error_code**, caller vẫn phụ thuộc vào triển khai. Kiểu công khai phải được thiết kế theo mục đích sử dụng.

### 10.2. Đổi tên exception nhưng giữ nguyên sự phụ thuộc

Nếu một exception công khai chỉ kế thừa và phơi toàn bộ thuộc tính riêng của SDK, caller vẫn có thể phụ thuộc vào SDK. Hãy công bố mã lỗi và dữ liệu có ý nghĩa, đồng thời giữ exception gốc trong nguyên nhân nội bộ.

### 10.3. Chuyển mọi lỗi thành Internal Server Error

Điều này có thể che giấu chi tiết, nhưng làm mất thông tin cần thiết cho caller. Các lỗi nghiệp vụ có thể xử lý được nên có mã hoặc kết quả riêng; lỗi không dự kiến mới được ánh xạ thành lỗi hệ thống chung.

### 10.4. Trả stack trace để hỗ trợ debug

Stack trace hữu ích trong môi trường chẩn đoán nội bộ nhưng thường không phù hợp với API công khai. Dùng request ID để liên kết phản hồi với log thay vì gửi đường dẫn, câu SQL hoặc dữ liệu nội bộ cho client.

### 10.5. Tạo lớp chuyển tiếp không có hợp đồng riêng

Một wrapper chỉ đổi tên phương thức nhưng trả nguyên SDK response và exception không tạo ra ranh giới hữu ích. Hãy chuyển đổi kiểu dữ liệu, ý nghĩa và lỗi theo nhu cầu của caller.

### 10.6. Giấu lỗi đến mức caller không thể xử lý

Che giấu thông tin không phải là xóa mọi khác biệt. Nếu caller cần phân biệt không đủ hàng với lỗi tạm thời, hợp đồng phải giữ được khác biệt đó. Ẩn chi tiết kỹ thuật nhưng bảo toàn ngữ nghĩa nghiệp vụ.

## 11. Checklist review API

Trước khi công bố hoặc thay đổi một API, hãy kiểm tra:

- [ ] Tên thao tác mô tả hành vi và mục đích nghiệp vụ.
- [ ] Tham số chỉ chứa dữ liệu hoặc khả năng mà caller thực sự cần.
- [ ] Không lộ session, connection, entity, cursor hoặc kiểu SDK qua ranh giới không phù hợp.
- [ ] Kiểu trả về là DTO, value object hoặc kết quả có ý nghĩa ổn định.
- [ ] Các trường không phản ánh trực tiếp cấu trúc bảng hoặc trạng thái nội bộ.
- [ ] Ngoại lệ công khai thuộc hợp đồng và có tài liệu về ý nghĩa.
- [ ] Exception của ORM, driver, framework hoặc SDK được chuyển đổi tại ranh giới phù hợp.
- [ ] Phản hồi công khai không chứa stack trace, SQL, đường dẫn hoặc thông tin nhạy cảm.
- [ ] Caller có đủ mã lỗi hoặc trạng thái để chọn cách xử lý và thử lại.
- [ ] Có unit test, contract test và kiểm thử adapter bảo vệ hợp đồng.
- [ ] Có lộ trình tương thích nếu loại bỏ kiểu hoặc exception đã được caller sử dụng.

Checklist này giúp review tập trung vào điều bên ngoài phải biết và những gì API đang vô tình cam kết.

## 12. Ghi nhớ

- Kiểu triển khai bị lộ khi API buộc caller phụ thuộc vào framework, ORM, SDK, schema hoặc cấu trúc nội bộ.
- Ngoại lệ nội bộ bị lộ khi lỗi của driver, ORM, framework hoặc nhà cung cấp thoát qua ranh giới mà không được diễn giải theo hợp đồng.
- DTO và value object nên thể hiện nhu cầu của caller, không phản chiếu nguyên trạng entity hoặc response nội bộ.
- Chuyển đổi dữ liệu và ngoại lệ tại adapter hoặc ranh giới sở hữu hợp đồng; giữ nguyên nguyên nhân để chẩn đoán nội bộ.
- Lỗi công khai cần đủ ý nghĩa để caller xử lý, nhưng không nên chứa stack trace hoặc chi tiết nhạy cảm.
- Unit test, contract test, adapter test và architecture test giúp ngăn rò rỉ tái xuất hiện.
- Khi API cũ đã được sử dụng, hãy chuyển đổi có lộ trình thay vì âm thầm thay đổi kiểu hoặc ngoại lệ.

Một API che giấu tốt cho phép bên sử dụng tập trung vào điều họ cần làm. Khi framework, SDK, ORM hoặc cơ chế lưu trữ thay đổi, các thành phần chỉ dựa vào hợp đồng ổn định vẫn có thể tiếp tục cộng tác mà không cần biết chi tiết triển khai mới.
