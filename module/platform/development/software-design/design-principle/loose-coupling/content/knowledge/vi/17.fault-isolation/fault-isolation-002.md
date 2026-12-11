# Thiết kế hợp đồng lỗi để bên sử dụng có thể quyết định phù hợp

**Chương:** Cô lập lỗi  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Khi một thành phần gọi dependency, kết quả không phải lúc nào cũng là thành công. Dependency có thể từ chối yêu cầu, không tìm thấy dữ liệu, hết hạn mức, tạm thời không sẵn sàng, trả dữ liệu sai hoặc không phản hồi trước deadline. Nếu mọi tình huống đều bị gộp thành một exception chung hoặc một giá trị `False`, bên sử dụng không thể quyết định nên sửa đầu vào, thử lại, dùng dữ liệu thay thế, dừng thao tác hay yêu cầu con người can thiệp.

**Hợp đồng lỗi** (*error contract*) mô tả những tình huống thất bại mà một thành phần có thể công bố, ý nghĩa của từng tình huống và cách bên sử dụng được phép phản ứng. Hợp đồng này là một phần của API cộng tác, tương tự hợp đồng về tham số và kết quả thành công. Nó giúp caller xử lý lỗi theo ngữ nghĩa ổn định mà không cần biết exception, mã trạng thái hoặc chi tiết SDK của implementation bên dưới.

Trong thiết kế liên kết lỏng, mục tiêu không phải là che giấu mọi lỗi. Mục tiêu là công bố đủ thông tin để caller đưa ra quyết định đúng, đồng thời giữ chi tiết công nghệ ở adapter. Bài học này trình bày cách phân loại lỗi, thiết kế kiểu lỗi và payload ổn định, phân biệt thất bại chắc chắn với kết quả chưa xác định, quyết định retry/fallback/escalate và kiểm thử hợp đồng lỗi.

## 1. Vì sao hợp đồng lỗi quan trọng?

Giả sử `CheckoutService` gọi `InventoryService.reserve()` để giữ chỗ hàng hóa. Một cách triển khai đơn giản có thể bắt mọi exception:

```python
try:
    inventory.reserve(order_id, items)
except Exception:
    return "Không thể đặt hàng"
```

Đoạn mã không phân biệt các tình huống:

- số lượng yêu cầu vượt tồn kho;
- mã sản phẩm không tồn tại;
- caller không có quyền giữ chỗ;
- Inventory đang quá tải;
- request timeout nhưng Inventory có thể đã giữ chỗ thành công;
- dữ liệu phản hồi từ Inventory không hợp lệ.

Các tình huống đó đòi hỏi quyết định khác nhau. Hết hàng thường không nên retry tự động. Quá tải có thể thử lại sau một khoảng thời gian. Timeout khi giữ chỗ có thể có kết quả chưa xác định, vì vậy gửi lại ngay có thể tạo reservation trùng. Dữ liệu phản hồi sai có thể là lỗi hợp đồng cần cảnh báo và điều tra.

Nếu mọi lỗi đều được biến thành `False`, caller mất thông tin. Nếu mọi exception nội bộ được truyền thẳng lên, caller bị gắn với công nghệ cụ thể. Hợp đồng lỗi nằm giữa hai cực đó: công bố các loại lỗi có ý nghĩa với caller, không làm lộ chi tiết triển khai.

## 2. Phân loại lỗi theo quyết định của bên sử dụng

Tên exception hoặc mã lỗi nên phản ánh điều caller cần biết. Một cách phân loại thực tế là dựa trên hành động tiếp theo có thể thực hiện.

| Nhóm lỗi | Ý nghĩa | Quyết định thường phù hợp |
|---|---|---|
| Lỗi đầu vào / validation | Yêu cầu vi phạm quy tắc hoặc thiếu dữ liệu | Không retry; trả lỗi cho caller để sửa đầu vào |
| Không tìm thấy | Tài nguyên được yêu cầu không tồn tại hoặc không hiển thị với caller | Dừng thao tác hoặc xử lý theo quy tắc nghiệp vụ |
| Không được phép | Caller không có quyền thực hiện | Không retry; từ chối và ghi nhận theo chính sách bảo mật |
| Xung đột nghiệp vụ | Trạng thái hiện tại không cho phép thao tác | Làm mới trạng thái hoặc yêu cầu quyết định khác |
| Giới hạn tốc độ / quota | Dependency yêu cầu giảm tốc độ | Chờ theo `retry_after` nếu thao tác còn hiệu lực và có thể lặp an toàn |
| Tạm thời không sẵn sàng | Dependency không thể xử lý ngay | Retry có giới hạn hoặc circuit breaker; có thể fallback nếu hợp đồng cho phép |
| Timeout, kết quả chưa xác định | Caller không biết thao tác đã được thực hiện hay chưa | Tra cứu trạng thái hoặc retry bằng cùng idempotency key |
| Lỗi hợp đồng / dữ liệu không hợp lệ | Response không tuân theo schema hoặc ngữ nghĩa đã cam kết | Không retry mù; cô lập, cảnh báo và điều tra |
| Lỗi nội bộ không dự kiến | Thành phần gặp lỗi không thuộc các trường hợp đã công bố | Trả lỗi tổng quát an toàn, ghi log/trace và điều tra |

Phân loại này không phải một danh sách bắt buộc cho mọi hệ thống. Chọn các nhóm mà caller thực sự cần phân biệt. Tránh tạo hàng chục mã lỗi khác nhau nhưng không dẫn đến quyết định khác nhau.

### 2.1. Lỗi nghiệp vụ và lỗi kỹ thuật

**Lỗi nghiệp vụ** phản ánh một điều kiện hợp lệ trong miền, ví dụ hết hàng, đơn hàng đã hủy hoặc thanh toán bị từ chối. Caller có thể cần hiển thị thông báo hoặc chuyển sang luồng khác.

**Lỗi kỹ thuật** phản ánh vấn đề trong giao tiếp hoặc thực thi, ví dụ connection refused, timeout, database unavailable hoặc response không parse được. Caller có thể retry, fallback hoặc báo tạm thời không khả dụng tùy theo thao tác.

Không nên biến mọi lỗi kỹ thuật thành lỗi nghiệp vụ như `OrderRejected`, vì như vậy caller có thể lưu một quyết định sai. Ngược lại, không nên dùng exception kỹ thuật như `HttpTimeoutError` làm hợp đồng công khai nếu caller không cần biết thư viện HTTP nào được dùng.

### 2.2. Lỗi có thể phục hồi và lỗi không nên thử lại

Khả năng retry phụ thuộc cả loại lỗi lẫn thao tác. `ServiceUnavailable` có thể tạm thời, nhưng retry một thao tác ghi không có idempotency có thể tạo tác dụng phụ lặp. `Conflict` có thể được giải quyết sau khi đọc trạng thái mới, nhưng gửi lại nguyên request cũ không nhất thiết có ích.

Vì vậy, một trường `retryable=true` đơn lẻ thường không đủ. Hợp đồng nên cung cấp nhóm lỗi, điều kiện retry, thời gian chờ gợi ý và cam kết về tác dụng phụ. Caller phải xét thêm deadline và tính idempotent của thao tác.

## 3. Phân biệt thất bại chắc chắn với kết quả chưa xác định

Đây là khác biệt quan trọng nhất khi gọi một dependency qua mạng.

Giả sử Checkout gửi yêu cầu giữ chỗ tới Inventory. Inventory đã ghi reservation thành công nhưng response bị mất trên mạng. Checkout hết timeout và không biết kết quả. Từ góc nhìn caller, thao tác không hoàn tất được trong thời gian chờ; nhưng từ góc nhìn Inventory, reservation có thể đã tồn tại.

Do đó cần phân biệt:

- **Thất bại chắc chắn:** hợp đồng cho biết thao tác chưa được thực hiện hoặc đã bị từ chối. Ví dụ validation thất bại trước khi thay đổi dữ liệu.
- **Kết quả chưa xác định:** caller không nhận được bằng chứng đủ để biết thao tác đã được thực hiện hay chưa. Ví dụ timeout sau khi request đã được gửi.
- **Thành công đã xác nhận:** caller nhận được kết quả thỏa điều kiện thành công mà hợp đồng định nghĩa.

Không được suy luận rằng “không nhận được response” đồng nghĩa với “không có tác dụng phụ”.

### 3.1. Ví dụ với reservation

```mermaid
sequenceDiagram
    participant C as Checkout
    participant I as Inventory
    C->>I: Reserve(order, items, idempotency_key)
    I->>I: Commit reservation
    I--xC: Response bị mất
    Note over C: Timeout - kết quả chưa xác định
    C->>I: GetReservationByKey(idempotency_key)
    I-->>C: Reservation đã được tạo
```

Trong tình huống này, Checkout nên tra cứu theo idempotency key hoặc gửi lại cùng key nếu hợp đồng của Inventory bảo đảm request lặp trả về cùng kết quả. Không nên tạo key mới và gửi một yêu cầu giữ chỗ khác.

### 3.2. Biểu diễn trạng thái chưa xác định

Có thể dùng một lỗi riêng như `OperationOutcomeUnknown` hoặc một kiểu kết quả tường minh. Điều quan trọng là caller hiểu rằng không được xem nó như thất bại chắc chắn.

Ví dụ:

```python
class OperationOutcomeUnknown(Exception):
    def __init__(self, operation_id: str, idempotency_key: str):
        self.operation_id = operation_id
        self.idempotency_key = idempotency_key
        super().__init__("operation outcome is not yet known")
```

Caller có thể dùng `operation_id` hoặc `idempotency_key` để truy vấn trạng thái. Không nên đưa dữ liệu bí mật hoặc payload đầy đủ vào exception message.

## 4. Thiết kế kiểu lỗi ổn định ở ranh giới

Hợp đồng lỗi nên thuộc ngôn ngữ của ứng dụng. Adapter chuyển lỗi cụ thể của database, HTTP client hoặc SDK thành các loại lỗi mà caller hiểu.

### 4.1. Định nghĩa các lỗi theo ngữ nghĩa

Ví dụ Python:

```python
class InventoryError(Exception):
    """Lỗi công khai của hợp đồng Inventory."""


class InvalidReservationRequest(InventoryError):
    pass


class ProductNotReservable(InventoryError):
    pass


class InventoryTemporarilyUnavailable(InventoryError):
    def __init__(self, retry_after_seconds: float | None = None):
        self.retry_after_seconds = retry_after_seconds
        super().__init__("inventory is temporarily unavailable")


class ReservationOutcomeUnknown(InventoryError):
    def __init__(self, idempotency_key: str):
        self.idempotency_key = idempotency_key
        super().__init__("reservation outcome is unknown")


class InventoryContractViolation(InventoryError):
    pass
```

Caller có thể bắt `InventoryTemporarilyUnavailable` hoặc `ReservationOutcomeUnknown` mà không biết Inventory dùng PostgreSQL, HTTP hay một nhà cung cấp khác.

### 4.2. Adapter chuyển đổi lỗi công nghệ

```python
class HttpInventoryAdapter:
    def __init__(self, client):
        self._client = client

    def reserve(self, request):
        try:
            response = self._client.post(
                "/reservations",
                json=request.to_payload(),
                headers={"Idempotency-Key": request.idempotency_key},
            )
        except NetworkTimeout as exc:
            raise ReservationOutcomeUnknown(
                request.idempotency_key
            ) from exc
        except ConnectionUnavailable as exc:
            raise InventoryTemporarilyUnavailable() from exc

        if response.status_code == 409:
            raise ProductNotReservable()
        if response.status_code == 429:
            raise InventoryTemporarilyUnavailable(
                retry_after_seconds=parse_retry_after(response.headers)
            )
        if response.status_code == 503:
            # Chỉ map thành retryable nếu API bảo đảm request chưa được thực hiện.
            if response_has_code(response, "REQUEST_NOT_ACCEPTED"):
                raise InventoryTemporarilyUnavailable()
            raise ReservationOutcomeUnknown(request.idempotency_key)
        if response.status_code >= 500:
            raise ReservationOutcomeUnknown(request.idempotency_key)
        if response.status_code == 400:
            raise InvalidReservationRequest()

        try:
            payload = response.json()
            return Reservation.from_payload(payload)
        except (ValueError, KeyError, TypeError) as exc:
            raise InventoryContractViolation(
                "inventory returned an invalid reservation response"
            ) from exc
```

Đây là ví dụ minh họa mapping; `response_has_code()` đại diện cho việc kiểm tra một mã lỗi ổn định được API provider công bố. Chỉ ánh xạ 503 thành lỗi tạm thời có thể retry khi provider bảo đảm request chưa được thực hiện. Với 429, cũng cần dựa vào hợp đồng rằng rate limit từ chối request trước tác dụng phụ. Một HTTP 5xx bất kỳ không chứng minh thao tác chưa xảy ra: nếu request đã tới server và server có thể commit trước khi lỗi, kết quả vẫn có thể chưa xác định. Tương tự, lỗi kết nối trước khi gửi request có thể là lỗi tạm thời chắc chắn, còn read timeout sau khi gửi thường cần xem là chưa xác định. Adapter phải phân biệt các giai đoạn vận chuyển nếu caller cần đưa ra quyết định khác nhau.

Không nên truyền exception gốc của SDK qua ranh giới công khai. Có thể giữ exception gốc làm `__cause__` để điều tra nội bộ, trong khi message công khai không tiết lộ URL nội bộ, token, query hoặc dữ liệu nhạy cảm.

### 4.3. Không biến mọi lỗi thành một mã tổng quát

Một adapter bắt tất cả exception rồi ném `DependencyFailed` sẽ làm caller mất khả năng phân biệt:

- đầu vào không hợp lệ;
- nghiệp vụ từ chối;
- dependency tạm thời không sẵn sàng;
- kết quả chưa xác định;
- response sai hợp đồng.

Ngược lại, không cần tạo một class cho từng mã lỗi của provider. Hãy ánh xạ các lỗi bên ngoài có cùng ý nghĩa và cùng quyết định xử lý vào một nhóm lỗi nội bộ.

## 5. Hợp đồng lỗi qua HTTP hoặc message

Khi lỗi đi qua ranh giới process, exception không thể truyền trực tiếp. Cần biểu diễn lỗi thành một payload ổn định.

### 5.1. Error response có cấu trúc

Ví dụ một API có thể trả:

```json
{
  "type": "https://api.example.test/problems/inventory-unavailable",
  "title": "Inventory temporarily unavailable",
  "status": 503,
  "code": "INVENTORY_TEMPORARILY_UNAVAILABLE",
  "detail": "The reservation service cannot process the request now.",
  "retry_after_seconds": 3,
  "correlation_id": "req-7f2a"
}
```

Các trường nên có mục đích rõ:

- `type` hoặc `code` là định danh ổn định cho loại lỗi;
- `title` là tên ngắn, không chứa chi tiết nội bộ;
- `status` là mã HTTP phù hợp với API;
- `detail` giải thích tình huống ở mức caller có thể hiểu;
- `retry_after_seconds` chỉ xuất hiện nếu có gợi ý retry có ý nghĩa;
- `correlation_id` giúp liên hệ với log và trace mà không đưa dữ liệu nhạy cảm vào response.

Nếu dùng chuẩn Problem Details, hãy tuân theo schema và semantics của chuẩn đó; các trường mở rộng cần được tài liệu hóa. Không nên đưa stack trace, SQL, hostname nội bộ, access token hoặc response thô của provider vào error response.

### 5.2. Mã HTTP không thay thế hợp đồng ngữ nghĩa

Mã HTTP là một phần của hợp đồng transport, nhưng caller vẫn cần mã lỗi ổn định và ý nghĩa cụ thể. Ví dụ:

| HTTP status thường dùng | Ý nghĩa transport | Mã lỗi ứng dụng ví dụ |
|---|---|---|
| 400 | Request không hợp lệ | `INVALID_RESERVATION_REQUEST` |
| 401 / 403 | Chưa xác thực / không được phép | `AUTHENTICATION_REQUIRED`, `RESERVATION_FORBIDDEN` |
| 404 | Không tìm thấy tài nguyên | `PRODUCT_NOT_FOUND` |
| 409 | Xung đột trạng thái hoặc tài nguyên | `PRODUCT_NOT_RESERVABLE` |
| 422 | Nội dung hợp lệ về cú pháp nhưng vi phạm quy tắc | `RESERVATION_RULE_VIOLATION` |
| 429 | Bị giới hạn tốc độ | `RATE_LIMITED` |
| 503 | Dịch vụ tạm thời không sẵn sàng | `INVENTORY_TEMPORARILY_UNAVAILABLE` |
| 500 | Lỗi nội bộ không dự kiến | `INTERNAL_ERROR` |

Đây là mapping tham khảo, không phải quy tắc cứng cho mọi API. Quan trọng là giữ semantics nhất quán. Một response 500 sau khi thao tác ghi đã commit vẫn có thể mang kết quả chưa xác định; caller không được suy ra rằng retry bằng một key mới là an toàn.

### 5.3. Error contract cho message consumer

Với consumer bất đồng bộ, lỗi thường quyết định message được acknowledge, retry hay đưa vào dead-letter queue.

- Lỗi tạm thời như broker/database unavailable có thể được retry theo giới hạn.
- Lỗi schema hoặc dữ liệu không hợp lệ thường cần cách ly message và cảnh báo owner.
- Lỗi nghiệp vụ có thể được ghi nhận là kết quả xử lý hợp lệ, tùy semantics của event và consumer.
- Lỗi không xác định sau tác dụng phụ cần idempotency và đối soát trước khi xử lý lại.

Không nên retry vô hạn mọi exception. Một poison message có thể giữ partition và ngăn các message khác tiến lên.

## 6. Hợp đồng lỗi cần nói rõ khả năng retry

Caller chỉ có thể retry an toàn khi biết thao tác có thể lặp và biết khi nào nên thử lại.

### 6.1. Điều kiện của một lần retry an toàn

Trước khi retry, caller cần kiểm tra:

1. Lỗi có khả năng tạm thời hay không?
2. Deadline của request hoặc nghiệp vụ còn đủ thời gian không?
3. Thao tác có idempotent hoặc có idempotency key không?
4. Kết quả lần trước có chắc chắn chưa xảy ra hay chưa?
5. Có `Retry-After` hoặc backoff phù hợp không?
6. Retry có làm tăng tải lên dependency đang quá tải không?

Nếu không thể xác nhận tính an toàn, hãy tra cứu trạng thái hoặc chuyển sang xử lý thủ công thay vì gửi lại một thao tác ghi không kiểm soát.

### 6.2. Idempotency key

Với thao tác tạo reservation hoặc thanh toán, caller tạo một key ổn định cho một ý định nghiệp vụ. Mọi lần retry của cùng ý định dùng lại key đó. Provider hoặc service nhận request cần bảo đảm cùng key không tạo nhiều tác dụng phụ độc lập và trả lại kết quả phù hợp.

Không tạo key mới mỗi lần timeout. Làm như vậy sẽ biến retry thành một thao tác mới và có thể tạo reservation hoặc khoản thanh toán trùng.

### 6.3. Backoff và jitter

Retry nhiều lần ngay lập tức có thể tạo bão request khi dependency đang phục hồi. Một chiến lược phổ biến là exponential backoff với jitter và số lần thử tối đa. Ví dụ, thời gian chờ tăng theo 0,2 giây, 0,4 giây, 0,8 giây, có thêm độ ngẫu nhiên và bị giới hạn bởi deadline.

Không retry đồng thời ở nhiều tầng một cách thiếu phối hợp. Nếu API gateway, application service và SDK đều tự retry ba lần, một thao tác có thể tạo nhiều request hơn dự kiến. Hãy xác định một tầng chịu trách nhiệm retry hoặc chia ngân sách retry rõ ràng.

### 6.4. Retry-After là gợi ý, không phải mệnh lệnh vô điều kiện

Nếu server trả `Retry-After`, caller cần kiểm tra deadline, giới hạn nghiệp vụ và idempotency trước khi chờ. Không giữ một request người dùng mở quá lâu chỉ vì server yêu cầu chờ. Với tác vụ nền, có thể đưa công việc trở lại queue với thời điểm xử lý tiếp theo.

## 7. Quyết định retry, fallback, fail fast hay escalate

Hợp đồng lỗi có ích khi giúp caller chọn hành động cụ thể.

| Tình huống | Hành động caller | Điều cần tránh |
|---|---|---|
| Validation thất bại | Trả lỗi cho người gọi để sửa | Retry cùng payload |
| Không đủ quyền | Từ chối, ghi nhận theo chính sách | Fallback sang quyền mặc định rộng hơn |
| Xung đột trạng thái | Đọc lại trạng thái hoặc yêu cầu thao tác phù hợp | Retry liên tục request cũ |
| Rate limit | Chờ theo gợi ý hoặc đưa vào queue | Retry dồn dập |
| Dependency tạm thời lỗi, thao tác idempotent | Retry có giới hạn hoặc mở circuit | Retry vô hạn |
| Dependency tạm thời lỗi, thao tác không idempotent | Tra cứu, dùng idempotency key hoặc yêu cầu đối soát | Gửi lại bằng key mới |
| Timeout với kết quả chưa xác định | Giữ trạng thái pending/unknown và tra cứu | Đánh dấu thất bại chắc chắn |
| Dependency tùy chọn lỗi | Dùng fallback đúng ngữ nghĩa hoặc bỏ phần bổ sung | Làm sai dữ liệu cốt lõi |
| Response vi phạm schema | Cách ly, cảnh báo và điều tra | Retry mù như lỗi mạng |
| Lỗi nội bộ không dự kiến | Fail safely, ghi trace và chuyển tới vận hành | Trả stack trace hoặc nuốt lỗi |

### 7.1. Fallback phải được hợp đồng cho phép

Fallback chỉ phù hợp nếu caller có thể tạo kết quả suy giảm nhưng vẫn đúng. Ví dụ, có thể hiển thị review summary cache kèm thời điểm cập nhật nếu nghiệp vụ chấp nhận dữ liệu trễ. Không nên dùng giá sản phẩm cũ để xác nhận thanh toán nếu quy tắc yêu cầu giá hiện tại.

Hợp đồng cần nêu rõ dữ liệu fallback có thể cũ bao lâu, cách đánh dấu degraded và khi nào phải từ chối. Nếu không có các điều kiện đó, fallback có thể biến sự cố kỹ thuật thành lỗi dữ liệu khó phát hiện.

### 7.2. Fail fast và circuit breaker

Fail fast giúp caller dừng chờ khi biết dependency không thể đáp ứng trong deadline hoặc circuit breaker đang mở. Nó bảo vệ tài nguyên caller và ngăn tiếp tục tạo tải lên dependency lỗi.

Circuit breaker thường có trạng thái closed, open và half-open. Khi open, lời gọi bị từ chối nhanh; sau thời gian chờ, một số probe được cho phép để kiểm tra phục hồi. Caller vẫn cần quyết định khi circuit open: trả lỗi tạm thời, dùng cache hay chuyển công việc vào queue.

### 7.3. Escalate và đối soát

Một số lỗi không thể giải quyết tự động. Ví dụ kết quả thanh toán không xác định sau nhiều lần tra cứu, dữ liệu response sai schema hoặc hai hệ thống ghi nhận trạng thái mâu thuẫn. Hợp đồng vận hành cần quy định khi nào tạo cảnh báo, queue đối soát, ticket hoặc yêu cầu con người xử lý.

Escalate không có nghĩa là bỏ qua lỗi. Cần giữ operation ID, correlation ID, idempotency key và trạng thái cuối cùng đã biết để điều tra mà không phải ghi lại dữ liệu nhạy cảm.

## 8. Ví dụ: caller xử lý hợp đồng lỗi của Inventory

Giả sử `CheckoutService` cần giữ chỗ sản phẩm. Hợp đồng công khai của port có thể là:

```python
from typing import Protocol


class InventoryPort(Protocol):
    def reserve(self, request: ReservationRequest) -> Reservation:
        """Giữ chỗ theo idempotency key đã cấp cho ý định đặt hàng."""
        ...

    def find_by_idempotency_key(self, key: str) -> Reservation | None:
        """Tra cứu kết quả đã được ghi nhận cho một ý định giữ chỗ."""
        ...
```

Caller phân loại lỗi:

```python
def reserve_for_checkout(inventory: InventoryPort, request):
    try:
        return inventory.reserve(request)
    except ProductNotReservable:
        raise CheckoutRejected("Sản phẩm không thể giữ chỗ")
    except InvalidReservationRequest:
        raise CheckoutInputError("Thông tin giữ chỗ không hợp lệ")
    except ReservationOutcomeUnknown as exc:
        existing = inventory.find_by_idempotency_key(exc.idempotency_key)
        if existing is not None:
            return existing
        raise CheckoutPending("Đang xác minh kết quả giữ chỗ")
    except InventoryTemporarilyUnavailable as exc:
        raise CheckoutTemporarilyUnavailable(
            retry_after_seconds=exc.retry_after_seconds
        )
```

Đoạn mã cho thấy caller đưa ra quyết định theo ngữ nghĩa:

- không retry khi sản phẩm không thể giữ chỗ;
- yêu cầu sửa dữ liệu khi request không hợp lệ;
- tra cứu khi kết quả chưa xác định;
- báo tạm thời không khả dụng khi dependency gặp lỗi có thể phục hồi.

Trong hệ thống thật, tra cứu có thể vẫn chưa tìm thấy vì request gốc còn đang xử lý hoặc dữ liệu chưa được đồng bộ. Khi đó cần trạng thái pending, polling có giới hạn hoặc callback. Không được coi “chưa tìm thấy ngay” là bằng chứng chắc chắn thao tác không xảy ra nếu hợp đồng không bảo đảm điều đó.

## 9. Thiết kế error contract ổn định nhưng không làm lộ nội bộ

Một hợp đồng lỗi cần đủ thông tin để caller quyết định, nhưng không nên công khai thông tin giúp tấn công hoặc làm caller phụ thuộc vào chi tiết triển khai.

### 9.1. Thông tin nên công bố

- mã lỗi ổn định;
- nhóm lỗi hoặc loại tình huống;
- mô tả ngắn hướng tới caller;
- có thể retry hay cần tra cứu, nếu semantics cho phép;
- thời điểm thử lại gợi ý nếu có;
- operation ID hoặc correlation ID để hỗ trợ đối soát;
- trường dữ liệu có thể dùng để xử lý nghiệp vụ.

### 9.2. Thông tin không nên công bố

- stack trace đầy đủ;
- SQL, tên bảng hoặc câu truy vấn;
- hostname, IP, đường dẫn file và topology nội bộ;
- access token, secret, cookie hoặc header xác thực;
- dữ liệu cá nhân hoặc payload nhạy cảm không cần thiết;
- message thô của provider nếu chứa thông tin nội bộ.

Log nội bộ có thể giữ exception gốc với quyền truy cập phù hợp. Response công khai nên có correlation ID để nhóm vận hành tìm log tương ứng. Không ghi secret hoặc toàn bộ payload nhạy cảm chỉ để thuận tiện debug.

### 9.3. Không dùng message để làm logic

Caller không nên kiểm tra chuỗi như `if "timeout" in error.message`. Message có thể được chỉnh sửa, dịch hoặc thay đổi theo phiên bản. Hãy dùng error code hoặc kiểu lỗi ổn định; message chỉ phục vụ giải thích.

## 10. Versioning và thay đổi hợp đồng lỗi

Error contract là API. Xóa mã lỗi, đổi ý nghĩa hoặc thay đổi điều kiện retry có thể phá vỡ caller dù schema thành công không đổi.

Một số nguyên tắc:

- Giữ mã lỗi đã công bố ổn định và không tái sử dụng cùng mã cho nghĩa khác.
- Thêm loại lỗi mới theo cách caller cũ có thể xử lý an toàn bằng nhóm tổng quát.
- Không âm thầm đổi lỗi tạm thời thành lỗi nghiệp vụ hoặc ngược lại.
- Nếu một thao tác trước đây trả thất bại chắc chắn nhưng nay có thể trả kết quả chưa xác định, xem đó là thay đổi hợp đồng quan trọng.
- Tài liệu hóa trường mở rộng, giá trị có thể có và hành vi khi caller gặp mã chưa biết.
- Có lộ trình deprecation khi xóa mã lỗi hoặc thay đổi schema.

Caller nên có nhánh xử lý mặc định cho lỗi chưa biết: không retry mù, trả thông báo an toàn, ghi correlation ID và chuyển tới luồng điều tra phù hợp.

## 11. Kiểm thử hợp đồng lỗi

Test cần chứng minh mỗi loại lỗi dẫn tới quyết định đúng và implementation không làm lộ exception riêng.

### 11.1. Unit test cho quyết định của caller

```python
def test_out_of_stock_is_not_retried(checkout, inventory_fake):
    inventory_fake.raise_on_reserve = ProductNotReservable()

    with pytest.raises(CheckoutRejected):
        checkout.place_order(valid_request())

    assert inventory_fake.reserve_calls == 1


def test_unknown_reservation_outcome_is_looked_up(checkout, inventory_fake):
    inventory_fake.raise_on_reserve = ReservationOutcomeUnknown("key-123")
    inventory_fake.reservation_by_key = existing_reservation()

    result = checkout.place_order(valid_request(idempotency_key="key-123"))

    assert result.reservation_id == inventory_fake.reservation_by_key.id
    assert inventory_fake.reserve_calls == 1
    assert inventory_fake.lookup_calls == 1
```

Test đầu xác nhận lỗi nghiệp vụ không kích hoạt retry. Test thứ hai xác nhận timeout chưa rõ kết quả dẫn tới tra cứu bằng key đã dùng.

### 11.2. Contract test cho adapter

Chạy cùng một bộ test trên các implementation của `InventoryPort` để kiểm tra:

- các lỗi provider được ánh xạ đúng loại lỗi công khai;
- response không hợp lệ trở thành lỗi hợp đồng;
- timeout của thao tác ghi không bị báo thành thất bại chắc chắn nếu outcome có thể chưa xác định;
- `retry_after` được parse theo hợp đồng và không nhận giá trị vô hạn hoặc sai định dạng;
- không rò exception hoặc payload riêng của provider qua API nội bộ.

### 11.3. Integration test cho retry và idempotency

Trong môi trường test, mô phỏng tình huống provider commit thao tác nhưng response bị mất. Gửi lại cùng idempotency key và xác nhận chỉ có một reservation. Kiểm tra cả trường hợp key hết hạn hoặc được dùng sai phạm vi theo chính sách của hệ thống.

### 11.4. Kiểm thử API error response

Kiểm tra status, code, schema và các trường tùy chọn. Đảm bảo response không chứa stack trace, secret, SQL hoặc hostname nội bộ. Kiểm tra caller có thể xử lý mã lỗi mới mà không crash hoặc retry vô hạn.

## 12. Quan sát và vận hành lỗi theo hợp đồng

Hợp đồng lỗi cần được hỗ trợ bởi telemetry để nhóm có thể phát hiện và xử lý vấn đề.

Theo dõi theo dependency và error code:

- số lần từng nhóm lỗi xảy ra;
- tỷ lệ lỗi tạm thời, lỗi nghiệp vụ và kết quả chưa xác định;
- số lần retry và tỷ lệ retry thành công;
- số operation pending quá thời hạn;
- số response vi phạm schema;
- số message vào dead-letter queue;
- circuit breaker open duration và tỷ lệ fallback;
- thời gian từ phát hiện đến đối soát hoặc phục hồi.

Dùng correlation ID, operation ID và idempotency key đã được bảo vệ để nối các log liên quan. Tránh đưa các ID có thể chứa thông tin cá nhân hoặc token bí mật vào metric label có cardinality cao.

Khi incident xảy ra, cần biết error contract nào đã được kích hoạt, caller đã chọn retry/fallback/escalate ra sao và dependency có thực hiện tác dụng phụ trước khi lỗi xuất hiện hay không. Điều đó giúp phân biệt lỗi thực thi với lỗi quyết định của caller.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Bắt mọi exception rồi trả `False` | Caller không phân biệt được hành động tiếp theo | Công bố nhóm lỗi có ý nghĩa |
| Truyền exception SDK qua nhiều tầng | Caller phụ thuộc công nghệ và phiên bản provider | Map lỗi tại adapter |
| Xem timeout là thất bại chắc chắn | Có thể lặp tác dụng phụ | Dùng trạng thái unknown, tra cứu và idempotency |
| Đánh dấu mọi lỗi là retryable | Retry lỗi nghiệp vụ và gây tải dây chuyền | Retry theo semantics, deadline và tính idempotent |
| Dùng message string để phân nhánh | Logic vỡ khi message đổi hoặc dịch | Dùng error code/typed error |
| Trả stack trace cho client | Rò thông tin nội bộ | Trả lỗi an toàn cùng correlation ID |
| Dùng một mã `INTERNAL_ERROR` cho mọi trường hợp | Mất khả năng quan sát và quyết định | Giữ nhóm lỗi công khai phù hợp, mã hóa chi tiết nội bộ trong log |
| Fallback bằng dữ liệu cũ không giới hạn | Trả kết quả sai nhưng có vẻ thành công | Công bố freshness và điều kiện fallback |
| Retry ở nhiều tầng không phối hợp | Khuếch đại tải và vượt deadline | Chọn tầng retry và ngân sách chung |

## 14. Quy trình thiết kế một hợp đồng lỗi

Khi tạo hoặc thay đổi một API, port hoặc event handler, hãy thực hiện:

1. **Liệt kê các cách thất bại.** Xem xét validation, quyền, trạng thái nghiệp vụ, quota, timeout, lỗi hạ tầng và response sai hợp đồng.
2. **Xác định ý nghĩa với caller.** Caller cần phân biệt trường hợp nào để quyết định khác nhau?
3. **Phân biệt known failure và unknown outcome.** Đặc biệt với thao tác ghi hoặc có tác dụng phụ.
4. **Định nghĩa error type/code ổn định.** Dùng ngôn ngữ ứng dụng, không sao chép exception của provider.
5. **Ghi điều kiện retry và fallback.** Nêu deadline, idempotency, retry-after, freshness và giới hạn số lần.
6. **Ánh xạ lỗi ở adapter.** Giữ chi tiết công nghệ bên ngoài hợp đồng nội bộ.
7. **Bảo vệ thông tin.** Công bố đủ ngữ cảnh nhưng không tiết lộ stack trace, secret hoặc topology.
8. **Viết contract test.** Kiểm tra mapping, hành vi caller, response schema và idempotency.
9. **Quản lý version và telemetry.** Theo dõi mức sử dụng, lỗi mới và tác động khi thay đổi.

Một hợp đồng lỗi tốt giúp caller trả lời được ba câu hỏi: *Điều gì đã xảy ra? Tôi có biết tác dụng phụ đã xảy ra hay chưa? Hành động tiếp theo an toàn là gì?* Nếu caller vẫn phải đọc message hoặc biết SDK cụ thể để trả lời, hợp đồng chưa đủ rõ.

## 15. Kết luận

Hợp đồng lỗi là một phần của hợp đồng cộng tác. Nó xác định các tình huống thất bại, ý nghĩa của chúng và thông tin cần thiết để caller quyết định sửa đầu vào, dừng, retry, fallback, tra cứu hay escalate. Phân biệt lỗi nghiệp vụ, lỗi kỹ thuật và kết quả chưa xác định đặc biệt quan trọng với thao tác có tác dụng phụ.

Hãy định nghĩa lỗi theo ngôn ngữ ổn định của ứng dụng, ánh xạ exception công nghệ tại adapter, công bố mã lỗi và điều kiện phục hồi rõ ràng, đồng thời bảo vệ thông tin nội bộ. Kết hợp idempotency, deadline, retry có giới hạn, fallback đúng ngữ nghĩa và contract test để bên sử dụng có thể phản ứng an toàn. Khi cả thành công lẫn thất bại đều có hợp đồng minh bạch, các thành phần có thể thay đổi implementation với ít liên kết dây chuyền hơn.
