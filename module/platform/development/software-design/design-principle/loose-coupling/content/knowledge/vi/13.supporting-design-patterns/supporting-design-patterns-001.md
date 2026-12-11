# Adapter để cách ly hợp đồng ứng dụng với API bên ngoài

Một ứng dụng thường phải cộng tác với hệ thống bên ngoài như cổng thanh toán, dịch vụ vận chuyển, nền tảng gửi email, API định danh hoặc nhà cung cấp lưu trữ. Mỗi hệ thống có giao thức, kiểu dữ liệu, thuật ngữ, trạng thái và cách biểu diễn lỗi riêng. Nếu mã nghiệp vụ gọi trực tiếp API đó, những khác biệt kỹ thuật sẽ lan vào quy trình của ứng dụng.

Ví dụ, Checkout cần biết khoản thanh toán đã được thu hay chưa. API của nhà cung cấp lại trả về một response lớn với nhiều trạng thái, mã lỗi và trường riêng. Nếu Checkout tự đọc response, chuyển đổi đơn vị tiền, bắt exception SDK và xử lý retry, nó đang phụ thuộc vào cách nhà cung cấp triển khai thanh toán.

**Adapter Pattern** tạo một thành phần chuyển đổi giữa hợp đồng mà ứng dụng cần và giao diện của hệ thống bên ngoài. Adapter nhận yêu cầu theo ngôn ngữ ứng dụng, chuyển thành request của nhà cung cấp, gọi API, rồi chuyển response hoặc lỗi trở lại thành kết quả mà ứng dụng hiểu. Nhờ đó, quy tắc nghiệp vụ có thể cộng tác qua hợp đồng ổn định trong khi chi tiết tích hợp được giới hạn tại ranh giới.

Bài học này trình bày vai trò của adapter, cách xác định hợp đồng ứng dụng, thiết kế chuyển đổi request/response và lỗi, quản lý xác thực, timeout, retry, idempotency, pagination và webhook, cũng như kiểm thử adapter để bảo đảm việc tích hợp trung thực với hợp đồng.

## 1. Adapter giải quyết vấn đề gì?

Adapter là một thành phần chuyển đổi một giao diện hoặc mô hình cộng tác thành giao diện mà bên sử dụng mong đợi. Trong tích hợp hệ thống, nó giúp ứng dụng sử dụng một API bên ngoài mà không phải để mọi module nghiệp vụ biết chi tiết của API đó.

Giả sử Checkout cần thực hiện thanh toán. Nhà cung cấp có thể yêu cầu:

- tạo một PaymentIntent;
- truyền amount theo đơn vị nhỏ nhất của tiền tệ;
- truyền mã khách hàng do nhà cung cấp cấp;
- gửi cờ confirm;
- đọc một tập trạng thái riêng;
- bắt exception của SDK hoặc xử lý mã HTTP.

Checkout chỉ cần biết:

- đơn hàng nào cần thanh toán;
- số tiền và loại tiền;
- định danh khách hàng trong ứng dụng;
- kết quả là đã ủy quyền, đã thu tiền, bị từ chối hay đang chờ;
- cách xử lý khi chưa xác định được kết quả.

Adapter đặt giữa hai phía:

~~~mermaid
flowchart LR
    A["Checkout / chính sách nghiệp vụ"]
    P["PaymentPort / hợp đồng ứng dụng"]
    D["Payment Adapter"]
    S["SDK hoặc HTTP client"]
    E["API nhà cung cấp"]
    A --> P
    P --> D
    D --> S
    S --> E
    E --> S
    S --> D
    D --> P
~~~

Trong mã nguồn, phần lõi phụ thuộc vào hợp đồng ứng dụng. Adapter thực hiện hợp đồng đó và phụ thuộc vào SDK hoặc giao thức bên ngoài. Khi đổi nhà cung cấp, adapter có thể được thay hoặc viết lại nếu hợp đồng ứng dụng vẫn đáp ứng được.

### 1.1. Những gì adapter nên cách ly

Adapter thường chịu trách nhiệm chuyển đổi:

- tên trường và cấu trúc request;
- kiểu dữ liệu và đơn vị;
- mã định danh nội bộ với mã định danh của nhà cung cấp;
- trạng thái response thành trạng thái nghiệp vụ;
- lỗi HTTP, exception SDK hoặc lỗi giao thức thành lỗi của hợp đồng;
- cách xác thực, refresh token và cấu hình kết nối;
- cursor phân trang và continuation token;
- webhook bên ngoài thành sự kiện nội bộ;
- chi tiết retry và rate limit theo chính sách đã thống nhất.

Không phải mọi trách nhiệm đều phải nằm trong một adapter duy nhất. Có thể tách HTTP client, mapper, credential provider, webhook verifier hoặc retry policy thành các thành phần hỗ trợ. Nhưng bên sử dụng nghiệp vụ nên chỉ thấy hợp đồng cần thiết, không phải các chi tiết đó.

### 1.2. Adapter không tự tạo ra hợp đồng tốt

Một wrapper chỉ chuyển tiếp lời gọi không đủ để tạo liên kết lỏng:

~~~python
class PaymentAdapter:
    def __init__(self, sdk):
        self._sdk = sdk

    def create_payment_intent(self, **params):
        return self._sdk.PaymentIntent.create(**params)
~~~

Caller vẫn phải biết tham số, kiểu response và trạng thái của SDK. Adapter hiện tại chỉ đổi vị trí lời gọi, chưa chuyển đổi hợp đồng.

Adapter hữu ích khi nó thực hiện một hợp đồng do ứng dụng định nghĩa và chuyển đổi hai phía một cách có ý nghĩa.

## 2. Phân biệt hợp đồng ứng dụng với API bên ngoài

Trước khi viết adapter, cần hiểu hai giao diện mà nó kết nối.

### 2.1. Hợp đồng ứng dụng

Hợp đồng ứng dụng diễn đạt khả năng mà một ca sử dụng cần. Nó nên dùng thuật ngữ, kiểu dữ liệu và kết quả thuộc về ứng dụng.

Ví dụ:

~~~python
class PaymentPort(Protocol):
    def authorize(self, request: PaymentAuthorization) -> AuthorizationResult:
        ...

    def capture(
        self,
        authorization_id: AuthorizationId,
        amount: Money,
    ) -> CaptureResult:
        ...
~~~

Checkout hoặc Order có thể phụ thuộc vào PaymentPort. Nó không cần biết nhà cung cấp dùng PaymentIntent, Charge, Transaction hay một resource khác.

Hợp đồng cần định nghĩa ngữ nghĩa của authorize và capture, trạng thái nào được trả về, điều kiện hợp lệ, thời điểm hoàn tất, cách nhận diện yêu cầu lặp và những lỗi mà caller cần xử lý.

### 2.2. API bên ngoài

API bên ngoài được thiết kế theo mô hình và giới hạn của nhà cung cấp. Nó có thể dùng:

- REST, GraphQL, RPC hoặc giao thức riêng;
- tên resource và trường khác với ứng dụng;
- mã trạng thái và cấu trúc lỗi riêng;
- kiểu tiền tệ hoặc đơn vị thời gian riêng;
- quy tắc phân trang và giới hạn request riêng;
- cách xác thực và vòng đời token riêng.

Những chi tiết này hợp lý trong tích hợp, nhưng không nhất thiết phù hợp để trở thành hợp đồng nội bộ.

### 2.3. Bảng ánh xạ trách nhiệm

| Mối quan tâm | Hợp đồng ứng dụng | Adapter và API bên ngoài |
|---|---|---|
| Thao tác | authorize, capture, refund | endpoint, resource, HTTP method |
| Định danh | OrderId, PaymentId | provider reference, customer token |
| Tiền | Money gồm amount và currency | minor units, mã tiền tệ theo API |
| Trạng thái | AUTHORIZED, CAPTURED, DECLINED, PENDING | chuỗi trạng thái của provider |
| Lỗi | PaymentDeclined, PaymentUnavailable | HTTP 4xx/5xx, SDK exception |
| Phân trang | page request hoặc token opaque | cursor, offset, next URL |
| Xác thực | danh tính hoặc tenant theo ứng dụng | API key, OAuth token, account header |
| Sự kiện | PaymentCaptured, PaymentDeclined | webhook payload và chữ ký provider |

Adapter là nơi biết cả hai phía và chịu trách nhiệm chuyển đổi. Nếu caller phải tự làm một phần trong bảng bên phải, ranh giới đã bị rò rỉ.

## 3. Thiết kế port mà adapter sẽ thực hiện

Port là hợp đồng mà phần lõi hoặc bên sử dụng cần. Adapter là một implementation của port. Thiết kế port trước giúp adapter có mục tiêu rõ ràng.

### 3.1. Bắt đầu từ ca sử dụng

Giả sử Checkout cần ủy quyền thanh toán cho một đơn hàng. Hãy hỏi:

1. Caller cần gửi những dữ liệu nào?
2. Caller cần biết những kết quả nào để tiếp tục?
3. Điều gì được bảo đảm khi thao tác thành công?
4. Điều gì xảy ra khi nhà cung cấp không phản hồi?
5. Caller có thể gửi lại yêu cầu an toàn không?
6. Có khác biệt năng lực nào giữa các nhà cung cấp ảnh hưởng đến quy trình không?

Không bắt đầu bằng việc sao chép toàn bộ phương thức của SDK. Hãy chọn khả năng tối thiểu mà ca sử dụng cần.

### 3.2. Dùng kiểu dữ liệu thuộc ứng dụng

Ví dụ:

~~~python
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Protocol, NewType

OrderId = NewType("OrderId", str)
CustomerId = NewType("CustomerId", str)
PaymentId = NewType("PaymentId", str)
AuthorizationId = NewType("AuthorizationId", str)
RequestId = NewType("RequestId", str)

@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str

@dataclass(frozen=True)
class PaymentAuthorization:
    order_id: OrderId
    customer_id: CustomerId
    amount: Money
    request_id: RequestId

class AuthorizationStatus(Enum):
    AUTHORIZED = "authorized"
    DECLINED = "declined"
    PENDING = "pending"

@dataclass(frozen=True)
class AuthorizationResult:
    status: AuthorizationStatus
    authorization_id: AuthorizationId | None = None

class PaymentPort(Protocol):
    def authorize(
        self,
        request: PaymentAuthorization,
    ) -> AuthorizationResult:
        ...
~~~

Các kiểu này mô tả dữ liệu mà ứng dụng cần. NewType giúp công cụ phân tích tĩnh phân biệt định danh nhưng không tự xác thực runtime. Money cũng cần kiểm tra amount, currency và quy tắc độ chính xác ở constructor hoặc parser nếu dữ liệu đi từ bên ngoài.

### 3.3. Không công bố kiểu SDK

Tránh chữ ký như:

~~~python
def authorize(request: ProviderPaymentIntentCreateParams) -> ProviderPaymentIntent:
    ...
~~~

Nếu kiểu request và response của nhà cung cấp xuất hiện trong port, caller phải phụ thuộc vào SDK. Adapter nên nhận PaymentAuthorization, tạo ProviderPaymentIntentCreateParams bên trong, rồi ánh xạ response thành AuthorizationResult.

### 3.4. Hợp đồng nên nhỏ theo vai trò

Không phải mọi caller đều cần toàn bộ khả năng thanh toán. Một ca sử dụng chỉ cần ủy quyền có thể phụ thuộc vào AuthorizationPort; một quy trình khác cần hoàn tiền có thể dùng RefundPort.

Tách port theo vai trò giúp:

- giới hạn quyền và phạm vi phụ thuộc;
- giảm số phương thức fake phải triển khai;
- giảm tác động khi một nhóm thao tác thay đổi;
- làm rõ mục đích của mỗi caller.

Đừng chia interface thành nhiều mảnh chỉ để có nhiều file. Hãy nhóm các thao tác có cùng bên sử dụng và cùng lý do thay đổi.

## 4. Adapter chuyển đổi request như thế nào?

Request mapping là quá trình chuyển dữ liệu từ mô hình ứng dụng sang cấu trúc mà API bên ngoài yêu cầu.

### 4.1. Chuyển tên trường

Ứng dụng có thể dùng:

~~~python
PaymentAuthorization(
    order_id=OrderId("ORD-42"),
    customer_id=CustomerId("CUS-8"),
    amount=Money(Decimal("125.50"), "USD"),
    request_id=RequestId("PAY-REQ-42"),
)
~~~

API bên ngoài có thể yêu cầu:

~~~json
{
  "customer": "cus_ext_91",
  "amount": 12550,
  "currency": "usd",
  "confirm": true,
  "metadata": {
    "order_reference": "ORD-42"
  }
}
~~~

Adapter chịu trách nhiệm ánh xạ customer_id sang định danh provider, amount thành minor units, currency sang quy ước chữ thường và request_id sang cơ chế idempotency mà API hỗ trợ.

Caller không nên tự xây payload này vì cấu trúc có thể thay đổi theo phiên bản API.

### 4.2. Chuyển đơn vị và độ chính xác

Đơn vị là một phần quan trọng của hợp đồng. Nếu ứng dụng dùng Decimal theo đơn vị tiền tệ, provider có thể yêu cầu số nguyên theo đơn vị nhỏ nhất.

Không nên giả định mọi loại tiền có cùng số chữ số thập phân. Hàm chuyển đổi phải dựa trên quy tắc tiền tệ được xác định:

~~~python
def to_provider_minor_units(money: Money, currency_rules) -> int:
    scale = currency_rules.minor_unit_scale(money.currency)
    multiplier = Decimal(10) ** scale
    scaled = money.amount * multiplier

    if scaled != scaled.to_integral_value():
        raise UnsupportedMoneyPrecision(money.currency)

    return int(scaled)
~~~

Đây là mã minh họa. Triển khai thật cần quy định rõ làm tròn hay từ chối độ chính xác dư, mã tiền tệ được hỗ trợ và giới hạn số tiền. Không dùng float cho phép tính tiền nếu có nguy cơ sai số biểu diễn.

### 4.3. Ánh xạ định danh

Ứng dụng có thể dùng CustomerId, trong khi provider chỉ biết provider_customer_id. Adapter hoặc thành phần tích hợp có thể tra bảng ánh xạ:

~~~python
provider_customer_id = customer_reference_store.get_provider_reference(
    request.customer_id
)
~~~

Nếu không tìm thấy ánh xạ, cần trả lỗi theo hợp đồng, chẳng hạn CustomerNotLinkedToPaymentProvider. Không nên yêu cầu mọi caller tự lưu và truyền provider_customer_id.

Định danh ngoài vẫn có thể cần cho đối soát hoặc hỗ trợ. Hãy công bố nó qua mô hình tích hợp chuyên biệt nếu có nhu cầu thực sự, và xác định rõ ai sở hữu vòng đời của tham chiếu.

### 4.4. Không chuyển mọi trường một cách máy móc

Không nên serialize toàn bộ object miền rồi gửi sang provider. Mô hình miền có thể chứa dữ liệu nội bộ, thông tin nhạy cảm hoặc trường không có ý nghĩa với API bên ngoài.

Hãy xây request từ danh sách trường được phép, theo hợp đồng tích hợp. Cách này giúp giảm lộ dữ liệu và tránh caller phụ thuộc vào schema bên ngoài.

## 5. Adapter chuyển đổi response như thế nào?

Response mapping chuyển cấu trúc bên ngoài thành kết quả có ý nghĩa với ứng dụng.

### 5.1. Chỉ công bố dữ liệu caller cần

Một response provider có thể chứa hàng chục trường: trạng thái, charge, payment method, fee, risk assessment, metadata và thông tin kỹ thuật. Caller có thể chỉ cần:

- trạng thái thanh toán;
- định danh PaymentId của ứng dụng hoặc tham chiếu ủy quyền;
- số tiền đã xử lý;
- thời điểm hoàn tất nếu có.

Adapter ánh xạ những trường đó sang AuthorizationResult hoặc CaptureResult. Không trả nguyên response SDK hoặc nhúng toàn bộ nó vào một trường provider_data trong DTO nghiệp vụ.

### 5.2. Ánh xạ trạng thái theo ý nghĩa

Ví dụ API bên ngoài trả:

~~~json
{
  "id": "pi_ext_123",
  "status": "requires_capture",
  "amount": 12550,
  "currency": "usd"
}
~~~

Adapter có thể ánh xạ requires_capture thành AUTHORIZED nếu hợp đồng của provider xác nhận rằng hạn mức đã được giữ và chưa thu tiền.

Không nên ánh xạ chỉ bằng cách so sánh chuỗi tên. Cần đọc ngữ nghĩa của trạng thái và xác định nó cho phép ứng dụng thực hiện bước tiếp theo nào.

### 5.3. Trạng thái chưa biết

API có thể thêm trạng thái mới. Nếu adapter gặp trạng thái chưa biết, không nên mặc định thành thành công hoặc thất bại.

Các lựa chọn có thể là:

- trả một trạng thái UNKNOWN có chủ đích nếu hợp đồng cho phép;
- phát lỗi giao thức không thể diễn giải;
- đưa response vào luồng xử lý thủ công hoặc đối soát;
- ghi log có kiểm soát và phát cảnh báo.

Quyết định phụ thuộc vào rủi ro nghiệp vụ. Với thanh toán, một trạng thái không hiểu không được tự chuyển thành PAID.

### 5.4. Bảo toàn dữ liệu cần cho đối soát

Một số thông tin ngoài như provider transaction reference, mã đối soát hoặc mã sự kiện có thể cần thiết. Có thể lưu chúng trong mô hình tích hợp thuộc quyền sở hữu của module Payment.

Không nên làm lộ toàn bộ SDK object cho caller chỉ để giữ lại một vài trường. Tách dữ liệu nghiệp vụ khỏi dữ liệu tích hợp và công bố đúng API cho từng mục đích.

## 6. Chuyển đổi lỗi tại adapter

API bên ngoài có thể trả lỗi mạng, xác thực, giới hạn tần suất, dữ liệu sai, trạng thái xung đột hoặc lỗi hệ thống. Caller nghiệp vụ không nên phải biết exception riêng của SDK hoặc mã lỗi HTTP của provider.

### 6.1. Phân loại lỗi theo ý nghĩa ứng dụng

| Lỗi bên ngoài | Cách diễn giải có thể phù hợp | Caller cần biết |
|---|---|---|
| HTTP 401 do credential tích hợp hết hạn | IntegrationAuthenticationFailed | Cần xử lý cấu hình/tích hợp; không yêu cầu khách nhập lại mật khẩu |
| HTTP 429 | PaymentTemporarilyUnavailable hoặc RateLimited | Có thể thử lại theo giới hạn |
| Timeout sau khi gửi yêu cầu | PaymentResultUnknown | Không được mặc định thất bại; cần truy vấn trước khi gửi lại |
| Thẻ bị từ chối | PaymentDeclined | Khách có thể chọn phương thức khác |
| Payload không hợp lệ do lỗi tích hợp | ProviderProtocolError | Cần sửa adapter hoặc hợp đồng |
| HTTP 5xx | ProviderTemporarilyUnavailable | Có thể thử lại nếu thao tác an toàn |

Ánh xạ phải dựa trên ngữ nghĩa thực tế, không chỉ mã số. Cùng một HTTP status có thể mang ý nghĩa khác nhau tùy endpoint và nội dung response.

### 6.2. Giữ exception gốc cho chẩn đoán

Adapter có thể chuyển exception:

~~~python
try:
    response = self._client.capture(...)
except ProviderTimeout as exc:
    raise PaymentResultUnknown() from exc
except ProviderRateLimit as exc:
    raise PaymentTemporarilyUnavailable() from exc
~~~

Caller bắt lỗi theo hợp đồng ứng dụng. Exception gốc được giữ làm nguyên nhân để log và chẩn đoán nội bộ. Không gửi stack trace, URL nội bộ, header xác thực hoặc response nhạy cảm ra API công khai.

### 6.3. Không gộp mọi lỗi thành một lỗi chung

Nếu adapter đổi mọi exception thành IntegrationFailed, caller không thể phân biệt:

- lỗi dữ liệu cần sửa;
- giao dịch bị từ chối;
- lỗi tạm thời có thể thử lại;
- kết quả chưa xác định;
- cấu hình tích hợp bị sai.

Ngược lại, không nên công bố mọi exception của SDK. Hãy chọn tập lỗi đủ để caller quyết định đúng và giữ phần còn lại ở log hoặc lớp xử lý lỗi hệ thống.

### 6.4. Không bắt lỗi rồi giả vờ thành công

Adapter không nên bỏ qua lỗi provider và trả kết quả mặc định. Nếu không biết thao tác đã thành công hay chưa, phải biểu diễn trạng thái chưa xác định. Nếu lỗi không thể diễn giải, cần báo lỗi giao thức hoặc đưa vào quy trình xử lý phù hợp.

## 7. Timeout, retry và idempotency

Đây là những chủ đề cần được thiết kế cùng adapter vì hệ thống bên ngoài có thể xử lý yêu cầu ngay cả khi caller không nhận được phản hồi.

### 7.1. Timeout không có nghĩa là thất bại

Một request có thể đi theo trình tự:

1. Ứng dụng gửi yêu cầu thanh toán.
2. Nhà cung cấp nhận và xử lý.
3. Nhà cung cấp hoàn tất thu tiền.
4. Phản hồi bị mất hoặc đến sau thời hạn chờ.
5. Adapter nhận timeout.

Nếu adapter trả PaymentFailed và caller gửi một yêu cầu mới, khách hàng có thể bị thu tiền hai lần.

Khi timeout xảy ra sau khi request đã được gửi, kết quả có thể là chưa xác định. Adapter cần dùng cơ chế idempotency, truy vấn trạng thái hoặc đối soát theo request reference.

### 7.2. Idempotency

Một thao tác idempotent bảo đảm việc gửi lại cùng một ý định không tạo thêm tác dụng phụ ngoài kết quả đã xác định theo hợp đồng.

Ứng dụng có thể tạo RequestId và adapter chuyển nó thành idempotency key theo cách provider hỗ trợ:

~~~python
response = self._client.create_payment(
    ...,
    idempotency_key=str(request.request_id),
)
~~~

Hợp đồng cần quy định:

- request_id có phạm vi duy nhất nào;
- cùng request_id và cùng payload được xử lý ra sao;
- cùng request_id nhưng payload khác phải bị từ chối hay xử lý thế nào;
- thời gian provider lưu khóa chống trùng;
- cách truy vấn kết quả khi timeout;
- điều gì xảy ra nếu provider không hỗ trợ idempotency.

Chỉ truyền một key không tự tạo ra bảo đảm. Adapter phải xác nhận provider hỗ trợ cách dùng đó và xử lý các giới hạn.

### 7.3. Retry có điều kiện

Không retry mọi lỗi:

- lỗi kết nối trước khi request được gửi có thể an toàn để thử lại;
- timeout sau khi gửi có thể tạo kết quả chưa xác định;
- lỗi dữ liệu không được giải quyết bằng retry;
- lỗi xác thực cần sửa credential;
- lỗi rate limit cần tôn trọng thời gian chờ và giới hạn;
- thao tác không idempotent có thể gây tác dụng phụ trùng.

Chính sách retry có thể nằm trong adapter nếu đó là chi tiết kỹ thuật và hợp đồng bảo đảm caller không phải điều khiển. Nếu việc thử lại là một quyết định nghiệp vụ hoặc thuộc quy trình dài, application có thể điều phối. Cần tránh retry ở nhiều tầng cùng lúc khiến số lần gọi tăng ngoài dự kiến.

### 7.4. Backoff và giới hạn

Khi retry lỗi tạm thời, thường cần khoảng chờ tăng dần, có jitter và giới hạn số lần hoặc tổng thời gian. Nếu provider trả Retry-After, adapter nên tôn trọng theo hợp đồng.

Caller chỉ cần nhận lỗi tạm thời hoặc trạng thái đang chờ nếu nó phải quyết định tiếp. Nó không nên phải phân tích header hoặc mã lỗi riêng của provider.

## 8. Xác thực và cấu hình tích hợp

Credential và endpoint là chi tiết tích hợp. Không để quy tắc nghiệp vụ tự đọc secret hoặc khởi tạo SDK.

### 8.1. Đặt credential ở rìa hệ thống

Một composition root có thể tạo client:

~~~python
def build_payment_adapter(config, secret_store):
    api_key = secret_store.get(config.payment_secret_name)
    client = ProviderClient(
        api_key=api_key,
        base_url=config.payment_base_url,
        timeout=config.payment_timeout,
    )
    return ProviderPaymentAdapter(client)
~~~

Checkout chỉ nhận PaymentPort. Nó không cần biết tên secret, API key hoặc URL.

### 8.2. Không để credential đi qua hợp đồng nghiệp vụ

Tránh:

~~~python
payment.authorize(
    request,
    api_key=os.environ["PAYMENT_API_KEY"],
    account_header=provider_account,
)
~~~

Caller không nên truyền credential cho mỗi thao tác. Adapter quản lý credential, refresh token và header xác thực theo cấu hình được cấp.

Nếu ứng dụng có nhiều tenant hoặc tài khoản thanh toán và việc lựa chọn tài khoản là yêu cầu nghiệp vụ, hợp đồng có thể nhận một TenantId hoặc PaymentAccountId thuộc ứng dụng. Adapter ánh xạ nó sang account context của provider và kiểm tra quyền phù hợp.

### 8.3. Quản lý vòng đời client

SDK client có thể giữ connection pool, token cache hoặc session. Adapter hoặc thành phần hạ tầng nên quản lý vòng đời client, đóng tài nguyên khi ứng dụng dừng và tránh tạo client mới cho từng request nếu không cần.

Đây là chi tiết triển khai. Port nghiệp vụ không nên phơi kiểu client hoặc yêu cầu caller tự đóng connection.

## 9. Adapter cho pagination và truy vấn

API bên ngoài có thể phân trang theo offset, page number, cursor hoặc URL tiếp theo. Caller không nên bị buộc biết cơ chế đó nếu nhu cầu chỉ là truy vấn theo hợp đồng ứng dụng.

### 9.1. Chuyển cursor thành token của ứng dụng

Ví dụ port:

~~~python
@dataclass(frozen=True)
class PageRequest:
    page_size: int
    continuation_token: str | None = None

@dataclass(frozen=True)
class CustomerPage:
    customers: tuple[CustomerSummary, ...]
    next_token: str | None

class CustomerDirectory(Protocol):
    def list_customers(self, request: PageRequest) -> CustomerPage:
        ...
~~~

Adapter chuyển continuation_token sang cursor mà provider yêu cầu. Token công khai nên được coi là opaque; caller lưu và gửi lại, không giải mã hoặc tự tạo.

### 9.2. Chuẩn hóa quy tắc phân trang

Adapter cần xử lý:

- giới hạn page size;
- response không có trang tiếp theo;
- cursor hết hạn hoặc không hợp lệ;
- dữ liệu trùng giữa các trang;
- thứ tự kết quả nếu provider không bảo đảm ổn định;
- giới hạn số trang hoặc thời gian truy vấn.

Nếu caller cần một snapshot nhất quán hoặc thứ tự cụ thể, hợp đồng phải nêu điều đó. Không phải provider nào cũng bảo đảm dữ liệu không thay đổi giữa các trang.

### 9.3. Không tải tất cả chỉ để che cursor

Đôi khi adapter có thể tự lặp qua tất cả trang và trả về một danh sách duy nhất. Điều này đơn giản cho caller nhưng có thể tốn bộ nhớ, thời gian và request. Hãy chọn iterator, stream hoặc page token theo nhu cầu và giới hạn dữ liệu thực tế.

## 10. Adapter cho webhook và sự kiện bên ngoài

Webhook là chiều giao tiếp từ nhà cung cấp về ứng dụng. Adapter ở ranh giới nhận webhook chịu trách nhiệm xác minh và chuyển đổi payload thành sự kiện ứng dụng.

### 10.1. Quy trình nhận webhook

Một adapter webhook thường thực hiện:

1. Nhận request thô và header.
2. Xác minh chữ ký hoặc cơ chế xác thực theo tài liệu provider.
3. Kiểm tra timestamp, định danh sự kiện và khả năng phát lại.
4. Parse payload theo schema/phiên bản được hỗ trợ.
5. Ánh xạ thành sự kiện ứng dụng như PaymentCaptured.
6. Chuyển sự kiện vào application handler hoặc hàng đợi nội bộ.
7. Trả phản hồi theo yêu cầu giao thức sau khi đã tiếp nhận theo chính sách.

Không chuyển payload chưa xác minh thành sự kiện nghiệp vụ đáng tin cậy.

### 10.2. Sự kiện trùng và sai thứ tự

Provider có thể gửi lại webhook nếu không nhận được phản hồi. Sự kiện có thể đến trùng hoặc không theo thứ tự. Adapter hoặc lớp xử lý sự kiện cần:

- dùng event ID để nhận diện trùng;
- ghi nhận sự kiện đã xử lý theo cách an toàn;
- kiểm tra trạng thái hiện tại trước khi áp dụng chuyển trạng thái;
- không giả định thứ tự nhận là thứ tự nghiệp vụ;
- xử lý sự kiện cũ hoặc không còn phù hợp.

Nếu webhook PaymentCaptured đến sau PaymentRefunded do thứ tự truyền tải, ứng dụng không được đơn giản ghi đè trạng thái thành captured. Quy tắc chuyển trạng thái thuộc module sở hữu Payment.

### 10.3. Không để mô hình webhook của provider lan vào domain

Domain không nên nhận ProviderWebhookEvent hoặc kiểu request của framework. Adapter chuyển payload thành một sự kiện thuộc hợp đồng ứng dụng:

~~~python
@dataclass(frozen=True)
class PaymentCaptured:
    payment_id: PaymentId
    transaction_id: TransactionId
    amount: Money
    occurred_at: datetime
~~~

Sự kiện chỉ chứa dữ liệu cần cho quy tắc ứng dụng. Các header, chữ ký và trường đặc thù vẫn nằm ở adapter.

## 11. Adapter và Anti-Corruption Layer

Adapter Pattern và Anti-Corruption Layer (ACL) có liên quan nhưng không hoàn toàn đồng nghĩa.

- Adapter tập trung chuyển đổi giao diện hoặc mô hình để một bên sử dụng được bên cung cấp.
- ACL là một ranh giới chuyển đổi rộng hơn, bảo vệ mô hình miền khỏi ngôn ngữ, quy tắc và giả định của một hệ thống bên ngoài.

Một adapter đơn giản có thể chỉ đổi tên trường và kiểu dữ liệu. ACL có thể cần thêm:

- chuyển đổi khái niệm giữa hai miền;
- chuẩn hóa mã trạng thái và đơn vị;
- áp dụng quy tắc xác thực hoặc làm giàu dữ liệu;
- xử lý khác biệt vòng đời;
- cô lập các quy tắc và giả định của hệ thống cũ.

Ví dụ, hệ thống vận chuyển bên ngoài dùng các trạng thái label_created, manifested, in_transit và exception. Mô hình Shipping của ứng dụng có thể cần các trạng thái READY_FOR_HANDOFF, IN_TRANSIT, DELIVERY_DELAYED và DELIVERED. ACL ánh xạ trạng thái, kiểm tra ý nghĩa và xử lý giá trị không biết.

Không nên chuyển đổi máy móc nếu hai mô hình có khác biệt nghiệp vụ thực sự. Nếu hệ thống ngoài không cung cấp đủ thông tin để suy ra một trạng thái nội bộ, cần giữ trạng thái chưa xác định hoặc yêu cầu bổ sung dữ liệu.

## 12. Một adapter hay nhiều lớp tích hợp?

Adapter không nhất thiết phải là một lớp lớn. Khi tích hợp có nhiều trách nhiệm, có thể tách:

~~~text
PaymentPort
    |
ProviderPaymentAdapter
    |-- PaymentRequestMapper
    |-- PaymentResponseMapper
    |-- ProviderErrorTranslator
    |-- ProviderCustomerReferenceStore
    |-- ProviderClient
    |-- RetryPolicy
~~~

Phân tách có ích khi các phần có lý do thay đổi hoặc kiểm thử riêng. Nhưng không nên tạo nhiều lớp chỉ để chuyển tiếp một lời gọi mà không có logic, trách nhiệm hoặc ranh giới rõ.

### 12.1. Request mapper

Chuyển kiểu miền thành payload bên ngoài. Nó có thể kiểm tra đơn vị, trường bắt buộc và ánh xạ định danh.

### 12.2. Response mapper

Chuyển response bên ngoài thành kiểu kết quả công khai. Nó cần xử lý trạng thái không biết và dữ liệu thiếu.

### 12.3. Error translator

Chuyển lỗi kỹ thuật thành lỗi hoặc kết quả mà caller có thể xử lý. Giữ nguyên nguyên nhân để chẩn đoán nội bộ.

### 12.4. Client

Quản lý HTTP/SDK, timeout, connection pool và serialization. Client không nên chứa quy tắc nghiệp vụ của ứng dụng.

### 12.5. Retry policy

Quy định lỗi nào được thử lại, giới hạn số lần, backoff và jitter. Chính sách cần phối hợp với idempotency và thời hạn nghiệp vụ.

## 13. Kiểm thử adapter

Adapter là ranh giới có nhiều rủi ro: dữ liệu được chuyển đổi, lỗi bị diễn giải và các bảo đảm của provider cần được xác nhận. Một unit test của domain không chứng minh tích hợp bên ngoài hoạt động đúng.

| Loại kiểm thử | Mục đích | Ví dụ |
|---|---|---|
| Request mapping test | Payload đúng cấu trúc và đơn vị | Money 125.50 USD được chuyển đúng minor units |
| Response mapping test | Trạng thái ngoài thành kết quả nội bộ chính xác | requires_capture thành AUTHORIZED theo hợp đồng |
| Error translation test | Lỗi kỹ thuật thành lỗi công khai phù hợp | Timeout thành PaymentResultUnknown |
| Contract test | Adapter tuân thủ port | Cùng hành vi cho các trường hợp hợp đồng |
| Integration test | Giao tiếp với API thử nghiệm thật | Gửi yêu cầu và đọc kết quả từ sandbox |
| Webhook test | Xác minh chữ ký và xử lý sự kiện | Từ chối chữ ký sai, xử lý event trùng an toàn |
| Compatibility test | Hỗ trợ schema/version được công bố | Response phiên bản được hỗ trợ được parse đúng |
| Architecture test | Caller không import SDK | Domain/application không phụ thuộc package provider |

### 13.1. Kiểm thử request mapping

~~~python
def test_payment_request_maps_to_provider_units():
    request = PaymentAuthorization(
        order_id=OrderId("ORD-42"),
        customer_id=CustomerId("CUS-8"),
        amount=Money(Decimal("125.50"), "USD"),
        request_id=RequestId("REQ-42"),
    )

    payload = mapper.to_provider_request(
        request,
        provider_customer_id="cus_ext_91",
    )

    assert payload["customer"] == "cus_ext_91"
    assert payload["amount"] == 12550
    assert payload["currency"] == "usd"
    assert payload["idempotency_key"] == "REQ-42"
~~~

Test này xác nhận quy tắc chuyển đổi ở adapter. Cần bổ sung các loại tiền có số chữ số thập phân khác nhau, số tiền biên và độ chính xác không được hỗ trợ.

### 13.2. Kiểm thử response mapping

~~~python
def test_provider_authorized_response_maps_to_authorized():
    response = {
        "id": "pi_ext_123",
        "status": "requires_capture",
    }

    result = mapper.to_authorization_result(response)

    assert result.status is AuthorizationStatus.AUTHORIZED
    assert result.authorization_id is not None
~~~

Đây là ví dụ minh họa. Test thực tế phải dựa trên ngữ nghĩa được xác nhận của provider và phải có trường hợp trạng thái lạ hoặc dữ liệu thiếu.

### 13.3. Contract test cho nhiều implementation

Nếu ứng dụng có nhiều adapter thực hiện cùng một port, dùng chung bộ contract test:

- đầu vào hợp lệ được xử lý theo hợp đồng;
- dữ liệu không hợp lệ bị từ chối;
- các kết quả nghiệp vụ được phân biệt;
- timeout không bị giả định thành thất bại;
- request lặp có hành vi đúng;
- lỗi kỹ thuật không rò rỉ ra caller;
- các bảo đảm về tính nhất quán được thực hiện.

Fake cũng có thể chạy contract test để tránh fake mô phỏng sai ngữ nghĩa. Tuy nhiên, fake không thay thế integration test với nhà cung cấp thật.

### 13.4. Kiểm thử kiến trúc

Có thể đặt quy tắc rằng package nghiệp vụ không được import:

- SDK thanh toán;
- HTTP client của provider;
- model hoặc enum của nhà cung cấp;
- webhook framework hoặc lớp request ngoài.

Adapter được phép import các package đó. Quy tắc có thể được kiểm tra trong CI bằng công cụ phân tích dependency phù hợp.

## 14. Quản lý thay đổi API bên ngoài

Nhà cung cấp có thể thay phiên bản, thêm trạng thái, đổi trường, ngừng endpoint hoặc thay chính sách xác thực. Adapter là điểm tập trung để đánh giá tác động.

### 14.1. Thêm trường hoặc trạng thái mới

Khi response có trường mới:

- xác định trường có ảnh hưởng đến hợp đồng nội bộ không;
- bỏ qua nếu không cần và việc bỏ qua an toàn;
- ánh xạ nếu nó cung cấp thông tin nghiệp vụ cần thiết;
- kiểm thử để parser không âm thầm diễn giải sai.

Khi xuất hiện trạng thái mới, không tự coi là thành công. Hãy đánh giá ngữ nghĩa, bổ sung mapping hoặc chuyển sang trạng thái không xác định theo hợp đồng.

### 14.2. Đổi schema hoặc phiên bản API

Adapter có thể hỗ trợ nhiều phiên bản trong thời gian chuyển đổi:

~~~text
PaymentPort
    |
    +-- ProviderV1Adapter
    |
    +-- ProviderV2Adapter
~~~

Caller vẫn dùng cùng hợp đồng ứng dụng nếu cả hai adapter thực hiện cùng bảo đảm. Nếu phiên bản mới thay đổi năng lực hoặc ngữ nghĩa, cần đánh giá lại port và quy trình nghiệp vụ.

### 14.3. Thay nhà cung cấp

Quy trình thay provider:

1. Kiểm tra hợp đồng ứng dụng và các bảo đảm cần thiết.
2. Đối chiếu khả năng provider mới với từng thao tác.
3. Xác định khác biệt không thể chuyển đổi.
4. Viết adapter mới và mapping riêng.
5. Chạy contract test chung và integration test.
6. Chuyển cấu hình tại composition root.
7. Theo dõi kết quả, lỗi và đối soát trong giai đoạn chuyển đổi.

Không phải mọi thay provider đều chỉ là thay adapter. Nếu năng lực khác nhau làm thay đổi chính sách hoặc trải nghiệm, hợp đồng hoặc quy trình có thể cần thay đổi có chủ đích.

## 15. Những sai lầm thường gặp

### 15.1. Adapter chỉ đổi tên phương thức

Một wrapper chuyển tiếp nguyên request/response không cách ly hợp đồng. Hãy chuyển đổi kiểu, ngữ nghĩa và lỗi để caller không phải biết provider.

### 15.2. Trả nguyên response SDK

Caller sẽ sớm phụ thuộc vào trường hoặc trạng thái riêng. Hãy trả DTO hoặc kết quả thuộc ứng dụng, chỉ chứa thông tin cần thiết.

### 15.3. Đưa quy tắc nghiệp vụ vào adapter

Adapter chuyển đổi giao thức và dữ liệu. Nó không nên tự quyết định đơn hàng có được xác nhận hoặc hoàn tiền có được phép theo chính sách hay không.

### 15.4. Gộp mọi lỗi thành một lỗi chung

Caller mất khả năng phân biệt lỗi có thể sửa, lỗi có thể thử lại, kết quả chưa xác định và thao tác bị từ chối. Hãy công bố các tình huống có ý nghĩa.

### 15.5. Retry không có idempotency

Retry một thao tác tạo tác dụng phụ có thể gây giao dịch trùng. Hãy thiết kế request identity, truy vấn kết quả và giới hạn retry.

### 15.6. Giả định các provider tương đương

Một provider có thể không hỗ trợ bảo đảm mà nghiệp vụ cần. Adapter không được giả vờ thành công; phải công bố capability, giới hạn hoặc từ chối implementation.

### 15.7. Để caller quản lý credential hoặc cursor

Caller không nên phải biết cách refresh token hoặc phân tích cursor riêng của provider. Giữ những chi tiết này ở adapter trừ khi hợp đồng ứng dụng có lý do rõ ràng để công bố một khái niệm tương đương.

### 15.8. Adapter trở thành một lớp quá lớn

Nếu một adapter vừa quản lý HTTP, mapping, retry, webhook, nghiệp vụ, logging và lưu dữ liệu, nó có thể đang gánh quá nhiều trách nhiệm. Tách các phần có lý do thay đổi và kiểm thử độc lập, nhưng tránh phân mảnh không cần thiết.

## 16. Quy trình thiết kế adapter

Khi tích hợp một API bên ngoài, hãy thực hiện:

1. **Xác định caller:** ca sử dụng nào cần khả năng từ hệ thống ngoài?
2. **Viết hợp đồng ứng dụng:** thao tác, kiểu dữ liệu, kết quả, lỗi và bảo đảm cần thiết.
3. **Đọc API bên ngoài:** xác định request, response, trạng thái, lỗi, xác thực, giới hạn và phiên bản.
4. **Lập bảng chuyển đổi:** ánh xạ trường, đơn vị, định danh, trạng thái và lỗi.
5. **Thiết kế adapter:** giữ mọi chi tiết giao thức và SDK tại ranh giới.
6. **Xử lý vận hành:** định nghĩa timeout, retry, idempotency, pagination và webhook nếu có.
7. **Xử lý khác biệt năng lực:** không giả định provider đáp ứng cùng bảo đảm.
8. **Lắp ráp qua DI:** tạo client và adapter tại composition root.
9. **Kiểm thử:** mapping, error translation, contract, integration và architecture.
10. **Quản lý thay đổi:** theo dõi phiên bản API và chuyển đổi adapter khi cần.

## 17. Checklist review

Trước khi chấp nhận một adapter, hãy hỏi:

- [ ] Port được thiết kế theo nhu cầu của caller?
- [ ] Caller chỉ phụ thuộc vào kiểu và kết quả thuộc ứng dụng?
- [ ] Adapter chuyển đổi request và response thay vì chuyển tiếp nguyên trạng?
- [ ] Đơn vị, tiền tệ, thời gian và định danh được ánh xạ chính xác?
- [ ] Trạng thái và lỗi của provider được diễn giải theo ngữ nghĩa?
- [ ] Trạng thái không biết không bị mặc định thành thành công?
- [ ] Timeout và retry có xử lý kết quả chưa xác định và idempotency?
- [ ] Credential và cấu hình được quản lý tại rìa?
- [ ] Pagination và webhook không làm lộ giao thức riêng?
- [ ] Khác biệt năng lực được công bố trung thực?
- [ ] Adapter có unit/mapping test, contract test và integration test phù hợp?
- [ ] Module nghiệp vụ không import SDK hoặc kiểu của provider?
- [ ] Adapter có tập trung đúng trách nhiệm và dễ thay thế không?

## 18. Ghi nhớ

- Adapter chuyển đổi giữa hợp đồng ứng dụng và API bên ngoài, giữ chi tiết tích hợp tại ranh giới.
- Hợp đồng cần được thiết kế theo nhu cầu của caller; adapter thực hiện hợp đồng bằng SDK hoặc giao thức cụ thể.
- Request, response, đơn vị, định danh, trạng thái và lỗi đều có thể cần chuyển đổi.
- Timeout không chứng minh thao tác thất bại; retry phải gắn với idempotency và khả năng truy vấn kết quả.
- Credential, pagination, rate limit và webhook thường thuộc adapter hoặc các thành phần tích hợp hỗ trợ.
- Adapter phải phản ánh trung thực khác biệt năng lực của nhà cung cấp, không tạo ra bảo đảm giả.
- Contract test xác nhận adapter tuân thủ hợp đồng; integration test xác nhận tích hợp thật; architecture test bảo vệ hướng phụ thuộc.

Khi adapter giữ đúng vai trò, ứng dụng có thể thay đổi SDK, giao thức hoặc nhà cung cấp mà các quy tắc nghiệp vụ vẫn cộng tác qua cùng một hợp đồng rõ ràng.
