# Nhận diện abstraction vẫn làm lộ chi tiết của nhà cung cấp

Thêm một interface hoặc wrapper quanh SDK chưa chắc đã tạo ra ranh giới liên kết lỏng. Một abstraction có thể có tên trung lập nhưng vẫn buộc bên sử dụng biết nhà cung cấp đang dùng endpoint nào, mã trạng thái nào, kiểu response nào, cách phân trang nào hoặc quy tắc retry nào. Khi đó, chi tiết của nhà cung cấp đã được chuyển qua một lớp trung gian nhưng chưa thực sự được che giấu.

Ví dụ, Checkout gọi PaymentGateway thay vì gọi SDK trực tiếp. Tuy nhiên, PaymentGateway lại trả nguyên ProviderPaymentIntent, yêu cầu caller truyền providerCustomerId, và phát các exception riêng của SDK. Caller vẫn phụ thuộc vào nhà cung cấp dù chữ ký đã mang tên PaymentGateway.

Một abstraction tốt cần được đánh giá theo **những hiểu biết mà nó buộc bên sử dụng phải có**. Nếu caller phải hiểu khái niệm, kiểu dữ liệu hoặc hành vi chỉ tồn tại vì một nhà cung cấp cụ thể, abstraction vẫn làm lộ chi tiết triển khai. Bài học này giúp nhận diện các dạng rò rỉ đó, phân biệt chúng với khác biệt nghiệp vụ thực sự, thiết kế hợp đồng theo nhu cầu của caller và kiểm thử để adapter giữ toàn bộ kiến thức đặc thù của nhà cung cấp ở đúng ranh giới.

## 1. Khi nào abstraction vẫn làm lộ nhà cung cấp?

Abstraction là một hợp đồng được tạo ra để bên sử dụng phụ thuộc vào khả năng cần thiết thay vì một implementation cụ thể. Nhưng một interface chỉ hữu ích nếu nó loại bỏ được hiểu biết không cần thiết.

Hãy xét một interface:

~~~python
class PaymentGateway(Protocol):
    def create_payment_intent(
        self,
        amount,
        currency,
        customer,
        confirm=True,
    ):
        ...
~~~

Tên lớp có vẻ chung, nhưng phương thức vẫn mang dấu ấn của một SDK cụ thể:

- payment intent là khái niệm do nhà cung cấp đặt ra;
- caller phải biết amount được tính theo đơn vị nhỏ nhất của tiền tệ;
- customer có thể phải là định danh trong hệ thống nhà cung cấp;
- confirm có thể kích hoạt một quy trình riêng của SDK;
- kết quả có thể là kiểu response và trạng thái của provider.

Nếu thay nhà cung cấp và phải sửa mọi caller vì các khái niệm này thay đổi, abstraction chưa bảo vệ được chính sách nghiệp vụ.

### 1.1. Dấu hiệu cốt lõi

Một abstraction có thể đang làm lộ chi tiết nhà cung cấp nếu:

- caller phải import package hoặc kiểu dữ liệu của SDK;
- tên phương thức, tham số hoặc trường kết quả trùng với thuật ngữ riêng của API bên ngoài;
- caller phải tự tạo URL, endpoint, header, query parameter hoặc payload theo giao thức của provider;
- caller phải hiểu mã trạng thái, mã lỗi hoặc exception riêng của provider;
- caller phải tự phân trang, retry, làm mới token hoặc xử lý rate limit theo cách của SDK;
- caller phải lưu định danh nội bộ của provider như thể đó là định danh nghiệp vụ;
- thay provider khiến nhiều module nghiệp vụ phải sửa dù yêu cầu nghiệp vụ không đổi;
- fake của abstraction phải mô phỏng cấu trúc response hoặc hành vi riêng của SDK để test caller.

Một cái tên chung như PaymentGateway, StorageClient hoặc NotificationService không đủ để chứng minh abstraction đã độc lập. Cần đọc toàn bộ chữ ký, kiểu dữ liệu, lỗi và ngữ nghĩa hành vi.

### 1.2. Câu hỏi kiểm tra nhanh

Hãy tưởng tượng thay nhà cung cấp hiện tại bằng một giải pháp khác. Nếu bên sử dụng phải thay đổi vì:

- một enum của provider đổi tên;
- kiểu response không còn giống trước;
- mã lỗi hoặc exception khác;
- cách phân trang hoặc retry khác;
- định danh khách hàng hoặc tài nguyên khác;
- một tham số kỹ thuật không còn tồn tại;

thì abstraction đang để lộ kiến thức thuộc về provider. Nếu thay đổi chỉ cần sửa adapter trong khi hợp đồng nghiệp vụ vẫn đáp ứng được, ranh giới đã bảo vệ tốt hơn.

## 2. Các lớp rò rỉ thường gặp

Chi tiết nhà cung cấp có thể xuất hiện ở nhiều vị trí, không chỉ trong tên lớp.

| Vị trí | Dấu hiệu rò rỉ | Điều caller buộc phải biết |
|---|---|---|
| Tên và chữ ký | createPaymentIntent, bucketVersion, providerCustomerId | Thuật ngữ và mô hình của provider |
| Kiểu đầu vào/đầu ra | SDK request, response, entity hoặc enum | Package và cấu trúc dữ liệu bên ngoài |
| Lỗi | ProviderTimeout, SdkRateLimitError | Exception và mã lỗi riêng |
| Giao thức | URL, endpoint, header, query, HTTP status | Cách gọi API của provider |
| Vận hành | retry token, cursor, backoff, webhook secret | Cơ chế vận hành riêng của tích hợp |
| Định danh | ID do provider cấp được dùng ở mọi module | Cách provider quản lý tài nguyên |
| Ngữ nghĩa | trạng thái thành công hoặc hoàn tất theo định nghĩa riêng | Vòng đời và bảo đảm của provider |
| Cấu hình | SDK client, credential, region, account object | Cách khởi tạo và xác thực của provider |

Các nhóm này có thể xuất hiện đồng thời. Một wrapper có thể che kiểu response nhưng vẫn làm lộ mã lỗi, hoặc che endpoint nhưng vẫn buộc caller điều khiển cursor.

## 3. Rò rỉ trong tên phương thức và chữ ký

Tên phương thức thường là nơi dễ nhận ra nhất. Nếu tên của abstraction phản ánh chính xác API bên ngoài, cần kiểm tra xem nó có đang mô tả nhu cầu của caller hay chỉ chuyển tiếp lời gọi.

### 3.1. Tên phương thức mang dấu ấn SDK

Ví dụ:

~~~python
class PaymentPort(Protocol):
    def payment_intents_create(self, **params): ...
    def payment_intents_confirm(self, intent_id, **params): ...
    def payment_intents_capture(self, intent_id, **params): ...
~~~

Caller vẫn phải biết resource PaymentIntent, thứ tự thao tác và cách truyền tham số của SDK. Tên lớp đã đổi nhưng mô hình tương tác chưa đổi.

Một hợp đồng theo nhu cầu có thể là:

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

    def void(self, authorization_id: AuthorizationId) -> VoidResult:
        ...
~~~

Tên mới mô tả hành vi mà ứng dụng cần. Hợp đồng vẫn phải định nghĩa rõ authorize là giữ hạn mức hay thu tiền, capture là thu khoản đã ủy quyền hay một hành vi khác, và void có thể thực hiện ở trạng thái nào.

### 3.2. Tham số của provider xuất hiện trong interface

Các tham số như expand, connected_account, idempotency_key_header, payment_intent_id hoặc provider_region có thể là chi tiết riêng của API.

Không phải mọi tham số kỹ thuật đều phải bị loại bỏ. Nếu một yêu cầu như mã idempotency hoặc khu vực xử lý có ý nghĩa đối với nghiệp vụ hay bảo đảm của hệ thống, abstraction có thể cần biểu đạt nó. Nhưng tên, kiểu và ý nghĩa nên thuộc hợp đồng của ứng dụng.

Ví dụ:

~~~python
@dataclass(frozen=True)
class PaymentAuthorization:
    order_id: OrderId
    customer_id: CustomerId
    amount: Money
    request_id: RequestId
~~~

Adapter có thể chuyển request_id thành header hoặc tham số mà provider yêu cầu. Caller chỉ biết đây là định danh cho một ý định thanh toán và hợp đồng phải nêu bảo đảm chống xử lý trùng.

### 3.3. Chữ ký tổng quát nhưng vẫn rò rỉ

Một wrapper có thể nhận dictionary để tránh công bố kiểu SDK:

~~~python
class PaymentPort(Protocol):
    def execute(self, operation: str, params: dict) -> dict:
        ...
~~~

Cách này không làm caller độc lập hơn. Caller vẫn phải biết operation nào được hỗ trợ, key nào cần truyền và response nào sẽ nhận. Ràng buộc chỉ bị đẩy sang runtime và tài liệu bên ngoài.

Nếu các hành vi đã biết, hãy biểu diễn bằng phương thức và kiểu dữ liệu cụ thể. Một abstraction tổng quát chỉ phù hợp khi miền thực sự cần một tập thao tác mở và có hợp đồng rõ cho phần mở rộng đó.

## 4. Rò rỉ qua kiểu dữ liệu và định danh

Ngay cả khi tên phương thức trung lập, kiểu đầu vào và đầu ra vẫn có thể làm lộ nhà cung cấp.

### 4.1. Trả nguyên response của SDK

~~~python
class PaymentGateway:
    def capture(self, payment_id) -> ProviderPaymentIntent:
        return self._client.PaymentIntent.capture(payment_id)
~~~

Caller có thể bắt đầu đọc:

- response.status;
- response.latest_charge;
- response.payment_method;
- response.last_payment_error;
- thuộc tính hoặc method chỉ có trong SDK.

Khi SDK đổi cấu trúc hoặc provider khác dùng mô hình khác, caller phải sửa theo.

Hãy chuyển response thành kết quả mà caller cần:

~~~python
@dataclass(frozen=True)
class CaptureResult:
    status: CaptureStatus
    transaction_id: TransactionId | None
    captured_amount: Money | None
~~~

Adapter chịu trách nhiệm đọc response của SDK, xác định ý nghĩa và tạo CaptureResult. Chỉ công bố trường mà caller cần để tiếp tục quy trình.

### 4.2. Định danh của provider bị dùng như định danh nghiệp vụ

Một hệ thống có thể lưu provider_customer_id hoặc provider_payment_intent_id rồi truyền các giá trị đó qua nhiều module. Điều này làm các module phụ thuộc vào cách provider định danh tài nguyên.

Hãy phân biệt:

- CustomerId: định danh khách hàng thuộc ứng dụng;
- PaymentId: định danh khoản thanh toán trong miền của ứng dụng;
- ProviderReference: tham chiếu cần thiết để adapter tìm tài nguyên bên ngoài.

ProviderReference có thể được lưu trong adapter hoặc mô hình tích hợp thuộc quyền sở hữu của Payment. Caller nghiệp vụ thường nên làm việc với PaymentId hoặc AuthorizationId của ứng dụng.

Không cần che giấu mọi mã do provider cấp. Nếu mã đó là dữ liệu cần cho đối soát, kiểm toán hoặc hỗ trợ khách hàng, nó có thể được công bố như một tham chiếu ngoài có tên và mục đích rõ. Nhưng không nên để nó trở thành khóa chính của toàn bộ miền nếu ứng dụng không sở hữu vòng đời của nó.

### 4.3. Kiểu dữ liệu lồng của provider

Một response trung lập có thể vẫn chứa trường kiểu:

~~~json
{
  "status": "authorized",
  "provider_data": {
    "payment_intent": {
      "latest_charge": "ch_123",
      "capture_method": "manual"
    }
  }
}
~~~

Trường provider_data mở một đường vòng để caller tiếp tục phụ thuộc vào cấu trúc nhà cung cấp. Nếu dữ liệu đặc thù cần cho vận hành hoặc đối soát, hãy cung cấp qua API tích hợp chuyên biệt có chủ sở hữu rõ, thay vì nhúng nó vào mọi kết quả nghiệp vụ.

## 5. Rò rỉ qua trạng thái, lỗi và ngữ nghĩa

Đây là nhóm rò rỉ khó phát hiện vì kiểu dữ liệu có thể đã trung lập nhưng ý nghĩa vẫn phụ thuộc provider.

### 5.1. Enum trạng thái của nhà cung cấp

Ví dụ:

~~~python
class PaymentStatus(Enum):
    REQUIRES_PAYMENT_METHOD = "requires_payment_method"
    REQUIRES_ACTION = "requires_action"
    REQUIRES_CONFIRMATION = "requires_confirmation"
    REQUIRES_CAPTURE = "requires_capture"
    PROCESSING = "processing"
    SUCCEEDED = "succeeded"
~~~

Nếu đây là các trạng thái nguyên bản của một SDK, caller đang phụ thuộc vào vòng đời thanh toán của provider. Một provider khác có thể dùng các trạng thái khác hoặc gộp chúng.

Hãy xác định những quyết định nghiệp vụ mà caller thực sự cần:

- chưa thể tiếp tục vì thiếu thông tin hoặc xác thực;
- đã được ủy quyền;
- đã thu tiền;
- đang chờ kết quả;
- bị từ chối;
- đã hủy hoặc hoàn tất theo một điều kiện cụ thể.

Tạo trạng thái thuộc hợp đồng ứng dụng và ánh xạ từ từng provider. Không nên gộp các trạng thái nếu chúng có ý nghĩa khác nhau đối với quy trình.

### 5.2. Mã lỗi và exception riêng

Nếu caller phải bắt ProviderCardError, SdkRateLimitError hoặc đọc mã lỗi của API, abstraction chưa che giấu lỗi.

Hợp đồng có thể công bố:

- PaymentDeclined: khoản thanh toán bị từ chối;
- PaymentActionRequired: cần thêm hành động từ khách hàng;
- PaymentTemporarilyUnavailable: có thể thử lại theo chính sách;
- PaymentResultUnknown: chưa xác định được thao tác đã hoàn tất chưa.

Adapter chuyển lỗi kỹ thuật sang các lỗi hoặc kết quả này, đồng thời giữ exception gốc làm nguyên nhân nội bộ để chẩn đoán.

### 5.3. Cùng một từ nhưng bảo đảm khác nhau

Một provider có thể trả trạng thái succeeded khi tiền đã được thu; provider khác có thể dùng completed khi chỉ hoàn tất bước ủy quyền. Nếu adapter ánh xạ cả hai sang PAID, ứng dụng có thể xác nhận đơn trước khi tiền thực sự được thu.

Cần phân biệt các khái niệm:

| Khái niệm nghiệp vụ | Ý nghĩa cần xác nhận |
|---|---|
| Authorized | Nhà cung cấp đã chấp thuận hoặc giữ hạn mức theo hợp đồng |
| Captured | Khoản tiền đã được thu theo bảo đảm đã thống nhất |
| Settled | Giao dịch đã được đối soát hoặc chuyển tiền theo nghĩa cụ thể của hệ thống |
| Pending | Chưa có kết quả cuối cùng |
| Declined | Yêu cầu bị từ chối |

Tên trung lập không đủ. Hợp đồng cần mô tả điều kiện và thời điểm để caller biết có thể tiếp tục bước nào.

### 5.4. Timeout và kết quả chưa xác định

Một timeout không chứng minh thao tác thất bại. Provider có thể đã xử lý yêu cầu nhưng phản hồi không đến được caller. Nếu abstraction chỉ trả lỗi chung và khuyến khích gọi lại, caller có thể tạo tác dụng phụ trùng.

Nếu nghiệp vụ cần gửi lại an toàn, hợp đồng phải định nghĩa:

- định danh yêu cầu duy nhất;
- cùng định danh và cùng nội dung được xử lý ra sao;
- cùng định danh nhưng nội dung khác được xử lý thế nào;
- cách truy vấn kết quả của ý định trước;
- khoảng thời gian bảo đảm chống trùng;
- trạng thái nào được xem là chưa xác định.

Adapter chuyển các cơ chế idempotency riêng của provider thành bảo đảm mà ứng dụng cần. Nếu provider không hỗ trợ bảo đảm đó, không được giả vờ rằng abstraction vẫn đáp ứng.

## 6. Rò rỉ qua cơ chế vận hành

Abstraction có thể giấu API request nhưng vẫn yêu cầu caller tự điều khiển các cơ chế vận hành của nhà cung cấp.

### 6.1. Phân trang

Một API có thể trả:

~~~python
class CustomerDirectory(Protocol):
    def list_customers(self, starting_after: str, limit: int):
        ...
~~~

starting_after có thể là cursor của một provider. Nếu caller phải giữ cursor, hiểu quy tắc next page và xử lý response riêng, chi tiết phân trang đã rò rỉ.

Hợp đồng có thể dùng một mô hình trang thuộc ứng dụng:

~~~python
@dataclass(frozen=True)
class PageRequest:
    page_size: int
    continuation_token: str | None = None

@dataclass(frozen=True)
class Page:
    items: tuple[CustomerSummary, ...]
    next_token: str | None
~~~

Adapter chuyển continuation token của ứng dụng sang cursor của provider và ngược lại. Nếu caller không cần điều khiển phân trang mà chỉ cần duyệt toàn bộ dữ liệu, có thể cung cấp iterator hoặc thao tác truy vấn phù hợp hơn.

Continuation token nên được coi là giá trị opaque: caller lưu và gửi lại theo hợp đồng, không phân tích cấu trúc nội bộ. Nếu token có thể chứa thông tin nhạy cảm hoặc ràng buộc với provider, adapter cần quản lý việc mã hóa, thời hạn và khả năng tương thích.

### 6.2. Retry và rate limit

Nếu caller phải kiểm tra ProviderRateLimit, đọc header Retry-After, tự tính backoff hoặc biết mã lỗi 429, logic vận hành đã thoát khỏi adapter.

Hãy xác định chính sách retry thuộc về ai:

- adapter có thể retry lỗi kết nối tạm thời khi thao tác an toàn;
- application có thể điều phối retry khi đó là quyết định nghiệp vụ hoặc quy trình dài;
- caller cần nhận thông tin retry chỉ khi nó phải đưa ra quyết định phù hợp.

Không retry mù quáng mọi lỗi. Thao tác không idempotent có thể gây tác dụng phụ trùng; lỗi xác thực hoặc dữ liệu không hợp lệ thường không được giải quyết bằng retry. Hợp đồng cần mô tả điều kiện và giới hạn.

### 6.3. Webhook và chữ ký

Một abstraction nghiệp vụ không nên yêu cầu Checkout tự xác minh chữ ký webhook theo thuật toán riêng của provider hoặc phân tích header đặc thù.

Adapter nhận webhook, xác minh chữ ký bằng secret phù hợp, kiểm tra nguồn gửi và chuyển payload thành sự kiện thuộc hợp đồng ứng dụng. Phần lõi nhận PaymentCaptured hoặc PaymentDeclined theo ngữ nghĩa đã định nghĩa.

Nếu sự kiện không xác thực được hoặc không thể ánh xạ an toàn, adapter phải từ chối hoặc đưa vào quy trình xử lý lỗi. Không chuyển payload chưa xác minh thành sự kiện nghiệp vụ đáng tin cậy.

### 6.4. Cấu hình và xác thực

Nếu constructor của service nghiệp vụ nhận ProviderSdkClient, ProviderCredentials hoặc ProviderRegion, abstraction đang làm lộ cơ chế tích hợp.

Credential, endpoint, region, account context và client lifecycle thường thuộc composition root hoặc adapter. Caller nghiệp vụ chỉ cần khả năng như PaymentPort. Nếu một tenant hoặc tài khoản là khái niệm nghiệp vụ cần lựa chọn, hãy biểu diễn bằng định danh thuộc ứng dụng rồi để adapter ánh xạ sang account của provider.

## 7. Phân biệt chi tiết provider với khác biệt nghiệp vụ thực sự

Không phải mọi khác biệt giữa nhà cung cấp đều nên bị che giấu. Một abstraction không được làm mất thông tin mà nghiệp vụ cần để quyết định đúng.

### 7.1. Chi tiết kỹ thuật có thể chuyển đổi

Thông thường có thể giữ trong adapter:

- URL, HTTP method, header và query parameter;
- tên trường JSON của provider;
- SDK request/response class;
- exception và mã lỗi kỹ thuật;
- cursor phân trang;
- cách xác thực và refresh token;
- định dạng timestamp hoặc đơn vị truyền tải có thể chuyển đổi;
- cơ chế kết nối, pool và serialization.

### 7.2. Khác biệt năng lực ảnh hưởng đến nghiệp vụ

Một số khác biệt có thể làm thay đổi quyết định hoặc bảo đảm:

- provider A hỗ trợ authorize rồi capture sau, provider B chỉ thu tiền ngay;
- provider A hỗ trợ idempotency cho thao tác hoàn tiền, provider B không có;
- provider A cung cấp kết quả đồng bộ, provider B chỉ gửi kết quả qua webhook;
- provider A có thể hủy ủy quyền, provider B không hỗ trợ sau một trạng thái nhất định;
- provider A bảo đảm giữ chỗ nguyên tử, provider B chỉ trả số lượng gần đúng.

Những khác biệt này không thể bị giấu bằng một adapter nếu chúng ảnh hưởng đến quy trình. Có ba lựa chọn:

1. Chọn một hợp đồng chung ở mức bảo đảm thấp nhất mà mọi implementation thực sự đáp ứng.
2. Công bố capability tùy chọn hoặc một hợp đồng riêng cho quy trình cần tính năng đặc biệt.
3. Không hỗ trợ provider không đáp ứng yêu cầu bắt buộc.

Không nên định nghĩa một interface có vẻ thống nhất nhưng implementation này trả bảo đảm mạnh hơn implementation khác mà caller không thể nhận biết.

### 7.3. Capability không nên biến thành cờ provider

Một thiết kế dễ rò rỉ:

~~~python
if gateway.provider_name == "ProviderA":
    gateway.capture_later(...)
else:
    gateway.charge_now(...)
~~~

Caller phải biết tên provider và phân nhánh theo nhà cung cấp. Nếu khả năng capture sau là yêu cầu nghiệp vụ, hãy biểu diễn khả năng đó bằng hợp đồng riêng:

~~~python
class DeferredCapturePort(Protocol):
    def capture_authorized(
        self,
        authorization_id: AuthorizationId,
        amount: Money,
    ) -> CaptureResult:
        ...
~~~

Ứng dụng có thể kiểm tra capability ở điểm lắp ráp hoặc chọn quy trình phù hợp. Không nên rải điều kiện provider_name trong nhiều module.

## 8. Ví dụ tổng hợp: abstraction thanh toán còn rò rỉ

### 8.1. Wrapper có tên trung lập nhưng vẫn phụ thuộc SDK

~~~python
class PaymentGateway:
    def __init__(self, sdk):
        self._sdk = sdk

    def create_payment(self, order):
        try:
            return self._sdk.PaymentIntent.create(
                amount=int(order.total * 100),
                currency="usd",
                customer=order.provider_customer_id,
                confirm=True,
            )
        except ProviderRateLimitError:
            raise
~~~

Caller:

~~~python
intent = gateway.create_payment(order)
if intent.status == "succeeded":
    order.mark_paid(intent.id)
~~~

Các dấu hiệu rò rỉ:

- trả nguyên SDK response;
- caller đọc status theo provider;
- caller lưu intent.id;
- số tiền được chuyển đổi trong lớp gateway nhưng quy tắc đơn vị không được mô tả;
- lỗi rate limit riêng của provider thoát ra ngoài;
- thao tác create có thể đã thu tiền ngay, nhưng tên create_payment không làm rõ thời điểm và bảo đảm.

### 8.2. Xác định nhu cầu thực sự của Checkout

Checkout cần:

- yêu cầu ủy quyền hoặc thu tiền theo chính sách đơn hàng;
- dùng định danh khách hàng thuộc ứng dụng;
- truyền số tiền cùng loại tiền;
- biết khoản thanh toán được ủy quyền, đã thu, bị từ chối hay đang chờ;
- nhận một định danh thanh toán thuộc ứng dụng;
- biết kết quả chưa xác định cần truy vấn hoặc xử lý tiếp thế nào.

Checkout không cần biết PaymentIntent, status string của SDK hoặc exception rate limit.

### 8.3. Thiết kế hợp đồng

~~~python
@dataclass(frozen=True)
class PaymentRequest:
    order_id: OrderId
    customer_id: CustomerId
    amount: Money
    request_id: RequestId

class PaymentOutcome(Enum):
    AUTHORIZED = "authorized"
    CAPTURED = "captured"
    DECLINED = "declined"
    PENDING = "pending"
    RESULT_UNKNOWN = "result_unknown"

@dataclass(frozen=True)
class PaymentResult:
    payment_id: PaymentId | None
    outcome: PaymentOutcome

class PaymentPort(Protocol):
    def execute(self, request: PaymentRequest) -> PaymentResult:
        ...

    def get_result(self, request_id: RequestId) -> PaymentResult:
        ...
~~~

Đây là ví dụ hợp đồng minh họa. Trong một hệ thống có các bước authorize và capture riêng, nên công bố hai thao tác thay vì gộp thành execute. Hợp đồng phải nêu rõ trạng thái nào có payment_id, khi nào có thể gọi get_result và bảo đảm của request_id.

### 8.4. Adapter ánh xạ provider

~~~python
class ProviderPaymentAdapter:
    def __init__(self, sdk, customer_mapper):
        self._sdk = sdk
        self._customer_mapper = customer_mapper

    def execute(self, request):
        try:
            response = self._sdk.PaymentIntent.create(
                amount=to_provider_minor_units(request.amount),
                currency=to_provider_currency(request.amount.currency),
                customer=self._customer_mapper.to_provider_id(
                    request.customer_id
                ),
                confirm=True,
                idempotency_key=str(request.request_id),
            )
        except ProviderRateLimitError as exc:
            raise PaymentTemporarilyUnavailable() from exc
        except ProviderTimeout as exc:
            return PaymentResult(
                payment_id=None,
                outcome=PaymentOutcome.RESULT_UNKNOWN,
            )

        return map_provider_payment(response)
~~~

Adapter chịu trách nhiệm về SDK, đơn vị tiền, mã tiền tệ, định danh khách hàng bên ngoài và exception. Hàm map_provider_payment chuyển trạng thái response sang PaymentOutcome theo hợp đồng đã thống nhất.

Đoạn minh họa không khẳng định mọi timeout đều có thể trả RESULT_UNKNOWN ngay mà không lưu tham chiếu. Triển khai thật cần lưu request_id, kiểm tra khả năng provider đã nhận yêu cầu và cung cấp cơ chế truy vấn hoặc đối soát. Nếu adapter không thể xác định trạng thái, caller phải nhận một kết quả chưa xác định rõ ràng và không được tự coi đó là thất bại.

### 8.5. Caller sau khi refactor

~~~python
result = payment_port.execute(
    PaymentRequest(
        order_id=order.id,
        customer_id=order.customer_id,
        amount=order.total,
        request_id=order.payment_request_id,
    )
)

if result.outcome is PaymentOutcome.CAPTURED:
    order.mark_paid(result.payment_id)
elif result.outcome is PaymentOutcome.DECLINED:
    order.record_payment_declined()
elif result.outcome in (
    PaymentOutcome.PENDING,
    PaymentOutcome.RESULT_UNKNOWN,
):
    order.await_payment_result()
~~~

Checkout sử dụng khái niệm của ứng dụng. Khi thay provider, adapter được thay hoặc cập nhật. Nếu provider mới có khác biệt năng lực ảnh hưởng đến quy trình, nhóm phải đánh giá hợp đồng và luồng nghiệp vụ thay vì che giấu sự khác biệt.

## 9. Quy trình rà soát abstraction đang dùng

Khi một abstraction đã tồn tại, không nên chỉ đổi tên interface ngay. Hãy lần theo cách caller đang sử dụng nó.

### 9.1. Lập bản đồ rò rỉ

Đọc:

- chữ ký và generic type của phương thức;
- import trong caller;
- kiểu trả về và các trường caller truy cập;
- exception được bắt;
- mã trạng thái được so sánh;
- tham số cấu hình và định danh được truyền;
- quy tắc retry, phân trang và webhook được caller thực hiện.

Ghi lại từng chi tiết và nơi nó thuộc về. Ví dụ, cursor của provider có thể chỉ cần được lưu và trả lại như token opaque; caller không cần giải mã nó.

### 9.2. Phân loại từng chi tiết

Với mỗi chi tiết, hỏi:

1. Nó có ý nghĩa nghiệp vụ đối với caller không?
2. Nó có thể thay đổi khi provider đổi mà yêu cầu nghiệp vụ không đổi không?
3. Caller có cần ra quyết định dựa trên nó không?
4. Có thể chuyển đổi ở adapter mà không mất bảo đảm quan trọng không?
5. Nếu không thể chuyển đổi, có phải công bố capability hoặc hợp đồng riêng không?

Nếu chi tiết chỉ phục vụ giao tiếp với provider, hãy giữ trong adapter. Nếu nó thể hiện một bảo đảm nghiệp vụ, hãy đưa vào hợp đồng bằng ngôn ngữ của ứng dụng.

### 9.3. Thiết kế hợp đồng mục tiêu

Viết hợp đồng từ góc nhìn caller:

- thao tác cần thực hiện;
- dữ liệu và kiểu miền cần truyền;
- kết quả và lỗi có ý nghĩa;
- điều kiện trước/sau;
- tính lặp và thời điểm hoàn tất;
- tính nhất quán và cách xử lý kết quả chưa xác định;
- capability bắt buộc.

Đừng thiết kế hợp đồng chỉ bằng cách đổi tên lớp và phương thức hiện có.

### 9.4. Chuyển đổi caller theo từng bước

Nếu đã có nhiều caller phụ thuộc vào chi tiết provider:

1. Bổ sung kiểu và thao tác theo hợp đồng mới.
2. Tạo mapper trong adapter để chuyển response và lỗi.
3. Chuyển từng caller sang kiểu công khai.
4. Loại bỏ import SDK, enum provider và nhánh xử lý provider trong caller.
5. Đánh dấu API cũ là deprecated nếu cần lộ trình chuyển đổi.
6. Xóa phương thức hoặc trường cũ sau khi xác nhận không còn caller hợp lệ.
7. Chạy contract test và kiểm thử tích hợp cho từng implementation.

Không âm thầm thay kiểu hoặc ngữ nghĩa của API đã được sử dụng. Thay đổi abstraction cũng là thay đổi hợp đồng nếu caller đã dựa vào nó.

## 10. Kiểm thử để phát hiện rò rỉ

Một abstraction cần được kiểm tra cả về cấu trúc lẫn hành vi.

| Loại kiểm thử | Điều cần xác nhận | Ví dụ |
|---|---|---|
| API surface test | Kiểu công khai không tham chiếu SDK | Không có ProviderPaymentIntent trong chữ ký |
| Architecture test | Caller không import package provider | Domain và application không import SDK |
| Unit test | Caller chỉ phân nhánh theo kết quả nghiệp vụ | Checkout xử lý CAPTURED và DECLINED |
| Contract test | Adapter thực hiện cùng ngữ nghĩa port | Mọi adapter trả cùng kết quả cho cùng tình huống hợp đồng |
| Mapping test | Trạng thái và lỗi provider được ánh xạ đúng | Timeout thành RESULT_UNKNOWN theo chính sách |
| Compatibility test | Hợp đồng không thay đổi ngoài dự kiến | Schema và enum công khai được kiểm tra |
| Integration test | Tích hợp thật đáp ứng bảo đảm | Gửi lặp cùng request_id không tạo khoản thu trùng |

### 10.1. Kiểm tra import của caller

Một quy tắc kiến trúc có thể cấm package nghiệp vụ import SDK:

~~~python
def test_payment_domain_does_not_import_provider_sdk():
    imports = collect_imports("src/payment/domain")
    forbidden = ("provider_sdk", "provider_http", "provider_models")

    assert not any(
        name.startswith(prefix)
        for name in imports
        for prefix in forbidden
    )
~~~

Đây là mã giả minh họa. Dự án thực tế cần dùng parser hoặc công cụ kiểm tra kiến trúc phù hợp với ngôn ngữ. Adapter là nơi hợp lệ để import SDK.

### 10.2. Kiểm thử contract trên nhiều adapter

Nếu có nhiều implementation của PaymentPort, hãy dùng chung một bộ contract test. Mỗi adapter cần đáp ứng các trường hợp:

- khoản thanh toán được ủy quyền;
- khoản tiền được thu;
- bị từ chối;
- đang chờ;
- timeout hoặc kết quả chưa xác định;
- request_id được gửi lặp;
- lỗi không được hỗ trợ hoặc response không hợp lệ.

Contract test giúp phát hiện implementation giả vờ hỗ trợ một bảo đảm mà provider không thực sự có.

### 10.3. Kiểm thử không chỉ dựa trên tên trung lập

Một interface có tên PaymentPort vẫn có thể rò rỉ nếu:

- kiểu đầu ra là SDK object;
- caller phải đọc status string của provider;
- exception riêng vẫn thoát ra;
- caller tự xử lý cursor hoặc retry header;
- hành vi đồng bộ/bất đồng bộ khác nhau nhưng không được công bố.

Vì vậy, review và test cần kiểm tra cách sử dụng thực tế, không chỉ tìm tên provider trong chữ ký.

## 11. Những sai lầm thường gặp

### 11.1. Đổi tên wrapper nhưng giữ nguyên API bên ngoài

Đổi StripeClient thành PaymentGateway nhưng vẫn giữ các phương thức PaymentIntent và kiểu response không làm caller độc lập. Hãy thay cả ngữ nghĩa, kiểu và lỗi theo nhu cầu của ứng dụng.

### 11.2. Dùng dictionary để che kiểu provider

Trả dict thay cho SDK object chỉ làm mất hỗ trợ kiểu. Nếu các khóa vẫn là latest_charge, payment_intent hoặc provider_status, caller vẫn phụ thuộc vào provider và còn phải tự kiểm tra cấu trúc lúc chạy.

### 11.3. Chuyển mã lỗi nhưng không chuyển ngữ nghĩa

Ánh xạ mã 400 thành INVALID_REQUEST không đủ nếu lỗi đó có thể là sai dữ liệu, thiếu quyền hoặc trạng thái không hợp lệ. Cần xác định ý nghĩa thực tế mà caller cần.

### 11.4. Che khác biệt năng lực

Nếu một provider không hỗ trợ thao tác mà nghiệp vụ cần, adapter không nên giả vờ thành công hoặc tạo kết quả tương đương giả tạo. Hãy công bố capability, điều chỉnh quy trình hoặc từ chối implementation đó.

### 11.5. Đưa toàn bộ xử lý provider vào caller

Nếu caller tự refresh token, phân trang, retry, xác minh webhook và ánh xạ trạng thái, abstraction đã không giữ được kiến thức tích hợp ở đúng nơi.

### 11.6. Tạo abstraction quá tổng quát

Một execute(operation, payload) chung có thể làm mờ kiểu và điều kiện. Khi tập thao tác có ý nghĩa đã biết, hãy công bố thao tác cụ thể.

### 11.7. Che giấu thông tin cần cho vận hành

Một số tham chiếu provider cần thiết cho đối soát, hỗ trợ hoặc kiểm toán. Có thể công bố chúng qua mô hình tích hợp chuyên biệt, có tên và quyền truy cập rõ ràng. Không nên nhúng toàn bộ response provider vào kết quả nghiệp vụ chỉ để giữ lại vài trường vận hành.

## 12. Checklist review abstraction

Trước khi chấp nhận một interface hoặc wrapper, hãy hỏi:

- [ ] Abstraction phục vụ caller nào và công việc nào?
- [ ] Tên phương thức có diễn đạt hành vi nghiệp vụ hay sao chép endpoint/resource của provider?
- [ ] Tham số có chứa kiểu, định danh hoặc cờ riêng của SDK không?
- [ ] Kiểu trả về có phải DTO/value object thuộc hợp đồng hay response của provider?
- [ ] Caller có phải biết enum, mã trạng thái hoặc exception riêng không?
- [ ] URL, header, cursor, token, retry và rate limit có bị đẩy ra caller không?
- [ ] Ngữ nghĩa authorize, capture, settle, complete và pending có được phân biệt rõ?
- [ ] Timeout và gửi lặp có bảo đảm hoặc kết quả chưa xác định rõ ràng không?
- [ ] Khác biệt năng lực giữa các provider có được công bố trung thực không?
- [ ] Adapter có chuyển đổi kiểu, đơn vị, trạng thái và lỗi không?
- [ ] Caller có thể kiểm thử bằng fake không cần SDK thật không?
- [ ] Contract test có xác nhận adapter tuân thủ bảo đảm không?
- [ ] Việc thay provider có chỉ cần sửa adapter nếu hợp đồng vẫn đáp ứng được không?

## 13. Quy trình thực hành

Khi phát hiện một abstraction có dấu hiệu rò rỉ, hãy:

1. **Chọn một caller cụ thể:** xác định module đang dùng abstraction và quyết định nó phải đưa ra.
2. **Lần theo mọi điểm sử dụng:** xem tham số, kiểu trả về, lỗi, trạng thái, cursor và cấu hình.
3. **Đánh dấu chi tiết provider:** phân loại tên, kiểu, hành vi và cơ chế vận hành chỉ tồn tại do provider.
4. **Giữ lại nhu cầu nghiệp vụ:** xác định dữ liệu, kết quả và bảo đảm caller thật sự cần.
5. **Thiết kế lại hợp đồng:** dùng thuật ngữ, kiểu và thao tác thuộc ứng dụng.
6. **Chuyển đổi ở adapter:** ánh xạ request, response, đơn vị và lỗi.
7. **Công bố khác biệt năng lực:** không giả vờ các provider tương đương nếu bảo đảm khác nhau.
8. **Chuyển caller:** loại bỏ việc import SDK và xử lý chi tiết provider khỏi phần nghiệp vụ.
9. **Kiểm thử:** dùng unit, contract, mapping, architecture và integration test phù hợp.
10. **Loại bỏ đường cũ:** xóa API chuyển tiếp sau khi caller đã chuyển và hợp đồng mới được xác nhận.

## 14. Ghi nhớ

- Một interface có tên trung lập vẫn có thể làm lộ provider qua chữ ký, kiểu dữ liệu, lỗi, trạng thái và ngữ nghĩa hành vi.
- Rò rỉ còn xuất hiện trong cursor, retry, rate limit, webhook, credential, cấu hình và định danh ngoài.
- Hãy đánh giá abstraction theo hiểu biết mà caller buộc phải có, không theo việc nó có dùng interface hay wrapper hay không.
- Port nên mô tả khả năng và bảo đảm mà caller cần bằng ngôn ngữ của ứng dụng.
- Adapter giữ kiến thức đặc thù, chuyển đổi dữ liệu và lỗi, đồng thời thực hiện trung thực hợp đồng.
- Khác biệt năng lực có ý nghĩa nghiệp vụ phải được công bố; không được che bằng một kết quả giả tương đương.
- Unit test, contract test, mapping test và architecture test giúp phát hiện rò rỉ tái xuất hiện.

Abstraction thực sự hữu ích khi bên sử dụng có thể tập trung vào quyết định nghiệp vụ của mình. Khi thay nhà cung cấp, adapter có thể thay đổi; caller chỉ cần thay đổi nếu nhu cầu hoặc bảo đảm mà nó dựa vào thực sự thay đổi.
