# Hợp đồng dữ liệu, xử lý lỗi và giới hạn hiệu năng

## 1. Mục tiêu của bài học

Trong dự án **ERP_IMPLEMENTATION**, phần mở rộng (*extension*), tùy chỉnh (*customization*) và tích hợp thường phải trao đổi dữ liệu với WMS, MES, CRM, POS, ngân hàng, dịch vụ hóa đơn hoặc ứng dụng nội bộ. Một giao diện có thể chạy tốt trong demo nhưng vẫn thất bại khi dữ liệu thiếu, hệ thống đích chậm, thông điệp được gửi lại, phiên bản schema thay đổi hoặc tải giao dịch tăng cao.

**Hợp đồng dữ liệu (data contract)** xác định hai bên trao đổi dữ liệu gì, theo cấu trúc và quy tắc nào, ai sở hữu ý nghĩa dữ liệu, cách xác nhận kết quả, cách báo lỗi và mức dịch vụ được cam kết. Hợp đồng này là cơ sở để thiết kế extension, phát triển adapter, kiểm thử liên hệ thống, theo dõi vận hành và xử lý thay đổi phiên bản.

Bài học thuộc chương **Mở rộng và tùy chỉnh**, tập trung vào ba nội dung liên kết:

- **Hợp đồng dữ liệu:** cấu trúc, ý nghĩa, khóa, trạng thái, mapping, phiên bản và trách nhiệm giữa bên gửi/bên nhận.
- **Xử lý lỗi:** phân loại lỗi, timeout, retry, chống trùng, xử lý ngoại lệ, phục hồi và đối soát.
- **Giới hạn hiệu năng:** tải, throughput, latency, concurrency, quota, payload, batch window và khả năng mở rộng.

Sau bài học, người học có thể:

1. Viết data contract cho API đồng bộ, event bất đồng bộ và trao đổi file/batch.
2. Phân biệt lỗi dữ liệu, lỗi nghiệp vụ, lỗi xác thực, lỗi tạm thời và lỗi hệ thống.
3. Thiết kế timeout, retry, idempotency, dead-letter queue và quy trình replay an toàn.
4. Xác định giới hạn hiệu năng theo yêu cầu nghiệp vụ và tài liệu sản phẩm, sau đó đo bằng kiểm thử.
5. Đưa hợp đồng, lỗi, hiệu năng, bảo mật và khả năng vận hành vào tiêu chí nghiệm thu extension.

**Nguyên tắc:** Một extension chỉ được xem là sẵn sàng khi nó xử lý đúng dữ liệu hợp lệ, từ chối dữ liệu không hợp lệ có giải thích, phục hồi an toàn khi có lỗi và đáp ứng mức tải đã được thống nhất. Thành công của một lần gọi API không chứng minh toàn bộ giao dịch nghiệp vụ đã hoàn tất.

## 2. Hợp đồng dữ liệu là gì và giải quyết vấn đề nào?

Data contract là thỏa thuận có phiên bản giữa **producer** (bên tạo/cung cấp dữ liệu) và **consumer** (bên nhận/sử dụng dữ liệu). Hợp đồng không chỉ mô tả tên trường. Nó còn quy định ý nghĩa, kiểu dữ liệu, miền giá trị, khóa, quan hệ, điều kiện bắt buộc, trạng thái, lỗi, bảo mật, thời điểm hiệu lực và cam kết vận hành.

Ví dụ ERP gửi đơn mua đã phát hành sang WMS. Nếu chỉ gửi item, qty và date, WMS có thể không biết:

- item là mã ERP hay mã WMS?
- qty dùng đơn vị chiếc, thùng hay pallet?
- Đơn mua đã được phê duyệt hay vẫn là bản nháp?
- Đây là lần phát hành đầu tiên hay phiên bản đã thay đổi?
- Nếu cùng thông điệp đến hai lần thì WMS tạo một hay hai đơn?
- Nếu WMS nhận dữ liệu nhưng chưa xử lý xong, phản hồi nào được trả về?
- Nếu ERP gửi một trường mới hoặc đổi kiểu dữ liệu, phiên bản cũ có tiếp tục hoạt động không?

Hợp đồng giải quyết các câu hỏi này trước khi hai đội phát triển độc lập.

### 2.1. Phân biệt các tài liệu liên quan

| Tài liệu | Mục đích | Phạm vi |
| --- | --- | --- |
| **Business requirement** | Nêu kết quả nghiệp vụ cần đạt | Vì sao cần trao đổi dữ liệu và ai sử dụng |
| **Interface specification** | Mô tả một giao diện cụ thể | Source, target, trigger, protocol, mapping, lỗi |
| **Data contract** | Thống nhất cấu trúc và ý nghĩa dữ liệu | Schema, semantics, validation, compatibility |
| **API specification** | Mô tả endpoint, method, request/response, auth | Cách gọi API và phản hồi |
| **Event schema** | Mô tả sự kiện và payload | Event type, ID, version, thời điểm, dữ liệu |
| **SLA/SLO** | Mô tả mức dịch vụ và mục tiêu vận hành | Availability, latency, throughput, support |
| **Test specification** | Chứng minh các điều kiện của hợp đồng | Happy path, lỗi, tải, bảo mật và đối soát |

Các tài liệu có thể được lưu chung trong một kho đặc tả, nhưng cần có chủ sở hữu và phiên bản. Không nên để API specification là tài liệu duy nhất nếu chưa có định nghĩa nghiệp vụ và quy tắc xử lý lỗi.

## 3. Nguyên tắc thiết kế data contract

### 3.1. Rõ nghĩa nghiệp vụ

Tên trường phải thể hiện đúng ý nghĩa. Trường amount cần nêu số tiền thuộc loại nào, đồng tiền nào, trước hay sau thuế; status cần có danh mục và điều kiện chuyển trạng thái. Tránh các trường mơ hồ như flag1, type2, date hoặc value.

### 3.2. Có khóa định danh ổn định

Một giao dịch cần khóa nghiệp vụ có thể truy vết qua các hệ thống, ví dụ purchase_order_id, purchase_order_line_id, event_id, correlation_id. Không dùng mô tả, tên hàng hoặc số tiền làm khóa ghép tùy tiện.

### 3.3. Kiểu dữ liệu và đơn vị phải tường minh

Ghi rõ chuỗi, số nguyên, số thập phân, ngày, thời điểm có múi giờ, mã đồng tiền, đơn vị tính, độ chính xác và giới hạn độ dài. Trường số lượng cần có UOM; số tiền cần có currency code.

### 3.4. Có quy tắc null, thiếu và mặc định

Phân biệt:

- Trường không được gửi.
- Trường được gửi với giá trị null.
- Trường được gửi với chuỗi rỗng.
- Trường được gửi với giá trị mặc định.

Bốn trường hợp có thể mang ý nghĩa khác nhau. Không tự thay dữ liệu thiếu bằng giá trị mặc định nếu có thể làm sai nghiệp vụ.

### 3.5. Có phiên bản và chính sách tương thích

Thay đổi schema phải được đánh giá tác động tới mọi consumer. Quy định rõ thay đổi nào tương thích, thay đổi nào phá vỡ hợp đồng, thời gian hỗ trợ phiên bản cũ và cách ngừng phiên bản.

### 3.6. Có thể kiểm chứng và vận hành

Hợp đồng phải có ví dụ hợp lệ/không hợp lệ, error code, correlation ID, cách retry, SLA, metric và test case. Một đặc tả không có cách xác nhận kết quả sẽ khó nghiệm thu và khó điều tra sự cố.

## 4. Thành phần bắt buộc của một data contract

| Nhóm | Nội dung |
| --- | --- |
| Identity | Contract ID, interface ID, schema version |
| Ownership | Producer, consumer, business owner, technical owner, data owner |
| Purpose | Mục đích nghiệp vụ, quy trình và requirement ID |
| Scope | Pháp nhân, đơn vị, loại giao dịch, wave, môi trường |
| Trigger | Sự kiện hoặc điều kiện phát dữ liệu |
| Schema | Field, type, format, length, precision, enum |
| Semantics | Định nghĩa nghiệp vụ, nguồn chuẩn, đơn vị và cách tính |
| Keys | Business key, primary key, event ID, correlation ID |
| Validation | Required, domain, cross-field, reference, duplicate |
| State model | Trạng thái gửi, nhận, xử lý và đối soát |
| Error contract | Error code, message, retryability, remediation owner |
| Delivery | Sync/async/batch, ordering, delivery guarantee |
| Performance | Payload limit, rate limit, concurrency, latency, throughput |
| Security | Authentication, authorization, encryption, classification |
| Operations | Logging, monitoring, alert, replay, support, retention |
| Compatibility | Versioning, deprecation, consumer migration |
| Acceptance | Test cases, expected result, evidence và sign-off |

Một interface có thể có nhiều contract theo loại thông điệp hoặc phiên bản. Cần tránh gom mọi luồng ERP vào một schema khổng lồ khó quản lý.

## 5. Thiết kế schema và ngữ nghĩa dữ liệu

### 5.1. Ví dụ từ điển dữ liệu cho đơn mua

| Field | Kiểu minh họa | Bắt buộc | Ý nghĩa/quy tắc |
| --- | --- | --- | --- |
| event_id | string | Có | Định danh duy nhất của sự kiện |
| correlation_id | string | Có | Liên kết các bước xử lý cùng một giao dịch |
| schema_version | string | Có | Phiên bản payload |
| purchase_order_id | string | Có | ID PO trong ERP |
| purchase_order_line_id | string | Có | ID dòng PO ổn định |
| company_code | string | Có | Pháp nhân/company code được phép |
| supplier_id | string | Có | Mã nhà cung cấp theo mapping được duyệt |
| warehouse_id | string | Có | Kho nhận hàng theo mapping |
| item_id | string | Có | Mã hàng chuẩn hoặc mã tham chiếu theo contract |
| ordered_quantity | decimal | Có | Số lượng đặt, phải đi cùng uom |
| uom | string | Có | Đơn vị tính theo danh mục đã thống nhất |
| currency_code | string | Theo loại giao dịch | Mã đồng tiền theo quy ước đã chốt |
| unit_price | decimal | Theo loại giao dịch | Giá đơn vị với precision đã quy định |
| requested_delivery_date | date | Theo nghiệp vụ | Ngày giao dự kiến, không phải timestamp |
| released_at | datetime with offset | Có | Thời điểm phát hành và múi giờ |
| po_version | integer/string | Có | Phiên bản nghiệp vụ của PO |

Schema cần phân biệt date với datetime. Ngày giao dự kiến thường là ngày lịch; thời điểm phát hành là một thời điểm cụ thể cần múi giờ/offset. Không tự chuyển một ngày lịch thành UTC timestamp nếu điều đó làm thay đổi ngày nghiệp vụ.

### 5.2. Tiền, số lượng và độ chính xác

- Số tiền phải mang currency code; không dùng chuỗi định dạng theo locale như 1.234,56 làm giá trị máy đọc nếu contract yêu cầu số.
- Số lượng và đơn giá cần precision, scale và giới hạn hợp lý.
- Không dùng kiểu số dấu phẩy động nhị phân cho tính toán tài chính nếu có thể gây sai số; dùng decimal phù hợp với nền tảng.
- Quy tắc làm tròn phải được thống nhất ở cấp dòng/tổng và có ví dụ.
- Đơn vị tính phải được kiểm tra theo item; nếu quy đổi UOM, ghi hệ số, chiều và ngày hiệu lực.

### 5.3. Enum và trạng thái

Danh mục trạng thái nên có mã ổn định, định nghĩa, điều kiện chuyển và khả năng mở rộng. Ví dụ:

| Code | Ý nghĩa | Consumer xử lý |
| --- | --- | --- |
| RELEASED | PO đã phát hành hợp lệ | Có thể tạo/cập nhật bản PO ở WMS |
| CANCELLED | PO đã hủy theo quy trình | Dừng xử lý phần chưa thực hiện theo quy tắc |
| PARTIALLY_RECEIVED | Đã nhận một phần | Theo dõi lượng còn nhận |
| CLOSED | Đã đóng theo điều kiện nghiệp vụ | Không tiếp tục nhận mới nếu không có ngoại lệ |

Không để consumer hiểu CLOSED là đã thanh toán nếu producer chỉ dùng nó cho trạng thái mua hàng. Trạng thái nghiệp vụ phải có ngữ nghĩa rõ và không tái sử dụng cùng một mã cho các ý nghĩa khác nhau.

## 6. Hợp đồng cho API đồng bộ

API đồng bộ phù hợp khi bên gọi cần kết quả ngay để quyết định bước tiếp theo. Hợp đồng phải xác định:

- Method và endpoint được hỗ trợ.
- Authentication/authorization và phạm vi dữ liệu.
- Request schema, response schema và content type.
- HTTP status code và business error code.
- Timeout, rate limit, concurrency và retry policy.
- Idempotency cho thao tác có thể tạo giao dịch.
- Pagination/filtering nếu trả tập dữ liệu.
- Versioning và thời gian hỗ trợ endpoint.

### 6.1. Ví dụ API tạo yêu cầu phát hành PO

~~~http
POST /integration/v1/purchase-orders
Content-Type: application/json
Authorization: Bearer <access-token>
Idempotency-Key: PO-1008-RELEASE-V3
X-Correlation-ID: CORR-PO-1008
~~~

Request body minh họa:

~~~json
{
  "schema_version": "1.0",
  "purchase_order_id": "PO-1008",
  "po_version": 3,
  "company_code": "VN01",
  "supplier_id": "SUP-00045",
  "warehouse_id": "WH-01",
  "currency_code": "VND",
  "lines": [
    {
      "purchase_order_line_id": "10",
      "item_id": "SKU-A",
      "ordered_quantity": 100,
      "uom": "EA"
    }
  ]
}
~~~

Response thành công đồng bộ chỉ nên khẳng định đúng điều đã thực hiện. Ví dụ 201 Created có thể trả external_order_id và trạng thái ACCEPTED nếu WMS đã tạo bản ghi. Nếu API chỉ đưa yêu cầu vào hàng đợi, nên trả 202 Accepted cùng operation ID và cách tra cứu trạng thái; không báo rằng đơn đã sẵn sàng nhận hàng.

### 6.2. API tra cứu trạng thái

Một API tra cứu cần cho biết:

- ID nghiệp vụ và ID bên nhận.
- Phiên bản đã xử lý.
- Trạng thái hiện tại và thời điểm cập nhật.
- Lỗi gần nhất nếu có.
- Correlation ID và operation ID.
- Cách tiếp tục nếu đang chờ hoặc bị từ chối.

Đối với giao dịch quan trọng, có thể dùng API status để xác minh trước khi retry sau timeout.

## 7. Hợp đồng cho event/message bất đồng bộ

Event phù hợp khi producer cần thông báo một sự kiện đã xảy ra, consumer có thể xử lý sau và không cần giữ kết nối đồng bộ trong toàn bộ thời gian xử lý.

### 7.1. Cấu trúc event

Một event thường có:

- event_id: định danh duy nhất.
- event_type: tên sự kiện đã thống nhất.
- schema_version: phiên bản schema.
- source: hệ phát.
- occurred_at: thời điểm sự kiện nghiệp vụ xảy ra.
- published_at: thời điểm gửi lên broker nếu cần.
- aggregate_id hoặc business key: đối tượng nghiệp vụ.
- correlation_id: liên kết quy trình đầu cuối.
- causation_id: tham chiếu sự kiện/lệnh dẫn đến sự kiện hiện tại nếu cần.
- payload: dữ liệu nghiệp vụ.

### 7.2. Ví dụ event GR được xác nhận

~~~json
{
  "event_id": "EVT-GR-000781",
  "event_type": "GoodsReceiptAccepted",
  "schema_version": "1.0",
  "source": "LEGACY_WMS",
  "occurred_at": "2026-12-15T09:30:00+07:00",
  "published_at": "2026-12-15T09:30:02+07:00",
  "correlation_id": "CORR-PO-1008",
  "aggregate_id": "GR-001",
  "payload": {
    "company_code": "VN01",
    "purchase_order_id": "PO-1008",
    "purchase_order_line_id": "10",
    "goods_receipt_id": "GR-001",
    "goods_receipt_line_id": "10",
    "item_id": "SKU-A",
    "accepted_quantity": 60,
    "uom": "EA"
  }
}
~~~

Consumer cần biết event biểu thị sự kiện đã xảy ra hay chỉ là yêu cầu xử lý. GoodsReceiptAccepted là thông báo về kết quả đã được xác nhận; CreateGoodsReceiptRequested lại là một lệnh/yêu cầu. Không đặt tên event như thể nghiệp vụ đã hoàn tất nếu producer mới chỉ gửi yêu cầu.

### 7.3. Delivery semantics

- **At-most-once:** Có thể bỏ mất thông điệp nhưng không gửi lặp theo cơ chế giao nhận.
- **At-least-once:** Có thể nhận lặp; consumer phải xử lý duplicate an toàn.
- **Effectively-once business outcome:** Kết hợp định danh, idempotency, lưu trạng thái xử lý và đối soát để tránh hiệu ứng nghiệp vụ lặp trong phạm vi thiết kế.

Không nên hứa exactly once end-to-end chỉ vì broker có tính năng exactly-once trong một phạm vi kỹ thuật. Giao dịch xuyên ERP, middleware và WMS còn có ranh giới lưu trữ và lỗi độc lập.

## 8. Hợp đồng cho file và batch

File/batch thường phù hợp với dữ liệu khối lượng lớn, hệ cũ không có API phù hợp hoặc quy trình trao đổi theo lịch. Hợp đồng cần quy định:

| Thành phần | Nội dung cần chốt |
| --- | --- |
| File identity | Tên file, batch ID, ngày nghiệp vụ, phiên bản |
| Format | CSV, XML, JSON, fixed-width hoặc format được hỗ trợ |
| Encoding | UTF-8 hoặc encoding được thống nhất |
| Delimiter/escaping | Dấu phân cách, quote, newline, ký tự đặc biệt |
| Header/trailer | Tổng số record, checksum hoặc control total nếu áp dụng |
| Schema | Tên cột, thứ tự nếu phụ thuộc, kiểu, độ dài, null, format |
| Delivery | SFTP/managed transfer/storage được duyệt, thư mục staging |
| Completion | Quy tắc file hoàn chỉnh, marker hoặc manifest |
| Duplicate | Batch ID/file ID và cách nhận diện file gửi lại |
| Error handling | Reject toàn file hay từng dòng, error file và cách sửa |
| Retention | Lưu file gốc, file lỗi, file đã xử lý và thời hạn |
| Reconciliation | Số dòng gửi/nhận/đạt/lỗi, tổng lượng/giá trị |

### 8.1. Tránh đọc file chưa hoàn tất

Không để consumer đọc file khi producer vẫn đang ghi. Có thể dùng cơ chế staging rồi đổi tên nguyên tử, marker file hoặc manifest theo khả năng nền tảng. Consumer chỉ xử lý khi file đã được xác nhận hoàn tất và checksum/control total hợp lệ.

### 8.2. Xử lý lỗi từng dòng

Nếu một file có 10.000 dòng và 3 dòng sai mã hàng, cần thống nhất:

- Reject toàn file hay chấp nhận các dòng hợp lệ?
- Nếu chấp nhận một phần, cách ghi nhận batch partial và danh sách dòng lỗi?
- File sửa lại được gửi toàn bộ hay chỉ các dòng lỗi?
- Làm thế nào tránh nạp lặp 9.997 dòng đã thành công?
- Ai duyệt việc tiếp tục khi dữ liệu sai có tác động tài chính?

Quyết định này phải theo tính chất giao dịch. Không phải mọi batch đều nên cho phép partial success.

## 9. Versioning và tương thích schema

Schema thay đổi theo thời gian khi ERP nâng cấp, thêm trường hoặc mở rộng quy trình. Cần có chính sách versioning để producer và consumer không bị hỏng bất ngờ.

### 9.1. Phân loại thay đổi

| Loại thay đổi | Ví dụ | Mức tác động thường gặp |
| --- | --- | --- |
| **Additive optional field** | Thêm delivery_note không bắt buộc | Thường tương thích nếu consumer bỏ qua trường chưa biết |
| **Additive enum value** | Thêm trạng thái ON_HOLD | Có thể phá vỡ consumer giả định enum đóng |
| **Field becomes required** | Trường optional thành required | Breaking change với producer cũ |
| **Rename/remove field** | Đổi item_id thành product_id | Breaking change |
| **Type/format change** | Integer thành string hoặc đổi precision | Có thể phá vỡ mapping và phép tính |
| **Semantic change** | quantity từ ordered quantity thành remaining quantity | Rất nguy hiểm dù schema không đổi |
| **State transition change** | Thay điều kiện từ RELEASED sang APPROVED | Thay đổi nghiệp vụ cần kiểm thử lại |

**Thay đổi ý nghĩa dữ liệu có thể nghiêm trọng hơn thay đổi cấu trúc.** Không giữ nguyên tên trường nhưng đổi định nghĩa mà không tăng phiên bản hoặc thông báo consumer.

### 9.2. Chính sách version

Có thể quản lý phiên bản ở URL (/v1/), header, media type hoặc trường schema_version trong payload. Chọn một cách nhất quán và ghi:

- Phiên bản hiện hành và phiên bản được hỗ trợ.
- Quy tắc backward/forward compatibility.
- Thời gian thông báo và deprecation.
- Consumer nào đang sử dụng phiên bản nào.
- Test contract và kế hoạch chuyển đổi.
- Ngày ngừng phiên bản cũ và owner phê duyệt.

Không tạo version mới cho mọi thay đổi nhỏ nếu không cần, nhưng không được ép consumer chấp nhận breaking change không có thời gian chuẩn bị.

### 9.3. Consumer-driven contract testing

Consumer có thể mô tả các trường và hành vi mà nó phụ thuộc; producer kiểm thử rằng phiên bản mới vẫn đáp ứng. Cách này giúp phát hiện sớm thay đổi làm hỏng consumer, đặc biệt khi có nhiều hệ thống vệ tinh. Kết quả contract test không thay thế SIT toàn luồng, nhưng là lớp kiểm soát hữu ích trước khi phát hành.

## 10. Phân loại lỗi và error contract

Một hợp đồng tốt phân loại lỗi theo **nguyên nhân và hành động tiếp theo**, không chỉ trả một chuỗi failed.

| Nhóm lỗi | Ví dụ | Có retry tự động? | Owner xử lý |
| --- | --- | --- | --- |
| **Validation/data error** | Thiếu supplier ID, UOM không hợp lệ | Không, trừ khi dữ liệu đã được sửa | Data owner/producer |
| **Business rule rejection** | PO đã đóng, lượng nhận vượt giới hạn | Không tự retry; cần xử lý nghiệp vụ | Process owner |
| **Authentication/authorization** | Token hết hạn, tài khoản không đủ quyền | Có thể lấy credential mới theo cơ chế; không lặp vô hạn | IAM/IT security |
| **Transient infrastructure** | Timeout, mất kết nối ngắn, service unavailable | Có điều kiện, theo retry policy | IT/integration |
| **Rate limiting/quota** | HTTP 429 hoặc vượt quota | Có, tôn trọng Retry-After/backoff | Platform owner |
| **Conflict/concurrency** | Phiên bản PO đã thay đổi, optimistic lock conflict | Thường cần đọc trạng thái mới và xử lý lại có kiểm soát | Producer/consumer owner |
| **Duplicate/idempotency conflict** | Cùng key nhưng payload không giống lần trước | Không retry mù; điều tra xung đột | Integration + process owner |
| **Permanent configuration** | Mapping kho chưa tồn tại, endpoint sai | Không retry liên tục; sửa cấu hình trước | Application/integration owner |
| **Unknown/internal error** | Lỗi không phân loại hoặc lỗi code | Giới hạn retry, tạo incident và điều tra | Đội hỗ trợ hệ thống |

### 10.1. Cấu trúc error response

Một lỗi máy đọc nên có:

- error_code: mã ổn định để hệ thống phân loại.
- message: mô tả ngắn, không chứa secret hoặc dữ liệu nhạy cảm.
- details: trường/lỗi cụ thể nếu được phép trả.
- retryable: gợi ý kỹ thuật; consumer vẫn phải tuân theo policy.
- correlation_id: liên kết log hai đầu.
- occurred_at: thời điểm lỗi.
- source_system: hệ phát lỗi.
- operation_id hoặc event_id: tham chiếu giao dịch.

Ví dụ:

~~~json
{
  "error_code": "WMS_ITEM_MAPPING_NOT_FOUND",
  "message": "Item mapping is not available for the requested warehouse.",
  "retryable": false,
  "correlation_id": "CORR-PO-1008",
  "operation_id": "OP-000781",
  "occurred_at": "2026-12-15T09:31:00+07:00",
  "source_system": "WMS"
}
~~~

Không đưa access token, mật khẩu, số tài khoản đầy đủ hoặc dữ liệu cá nhân không cần thiết vào thông báo lỗi. Error code cần ổn định; nội dung message có thể thay đổi nhưng không nên là khóa logic duy nhất của consumer.

## 11. Retry, backoff và chống lặp

### 11.1. Khi nào retry?

Retry phù hợp với lỗi tạm thời mà cùng yêu cầu có khả năng thành công sau một khoảng chờ, ví dụ timeout mạng, HTTP 503 hoặc rate limit. Retry không giải quyết lỗi nghiệp vụ hoặc dữ liệu sai.

Không retry tự động vô hạn cho:

- Mã hàng hoặc mã pháp nhân không tồn tại.
- PO đã đóng hoặc trạng thái không cho phép nhận.
- Payload sai schema.
- Tài khoản bị thu hồi quyền.
- Cùng idempotency key nhưng payload không giống lần trước.

### 11.2. Exponential backoff và jitter

Một chính sách minh họa:

\[
t_n=\min(t_{\max},t_0\times2^n)+J
\]

Trong đó:

- \(t_0\) là thời gian chờ ban đầu.
- \(n\) là số lần retry.
- \(t_{\max}\) là mức chờ tối đa.
- \(J\) là jitter ngẫu nhiên trong giới hạn được thiết kế.

Backoff giúp giảm áp lực lên dịch vụ đang lỗi; jitter tránh nhiều client retry đồng loạt cùng một thời điểm. Giá trị thực tế phải dựa vào SLA, timeout, quota và khả năng của nền tảng, không lấy một con số cố định áp dụng cho mọi API.

### 11.3. Idempotency

Một thao tác có tính idempotent khi gửi cùng một yêu cầu nhiều lần không tạo thêm hiệu ứng nghiệp vụ ngoài kết quả đã định. Với thao tác tạo PO/GR/invoice, có thể dùng:

- Idempotency key duy nhất cho một ý định nghiệp vụ.
- Event ID hoặc source transaction ID.
- Bảng inbox/deduplication lưu key đã xử lý và kết quả.
- Unique constraint phù hợp ở ranh giới dữ liệu được kiểm soát.
- API tra cứu trạng thái để xác minh trước khi phát lại.

**Không tạo idempotency key mới cho mỗi lần retry.** Key phải đại diện cho cùng một ý định nghiệp vụ qua các lần gửi lại.

### 11.4. Xử lý cùng key nhưng payload khác

Nếu Idempotency-Key = PO-1008-RELEASE-V3 đã được xử lý với payload A, nhưng producer gửi lại cùng key với payload B khác lượng hoặc nhà cung cấp, consumer không được trả kết quả cũ một cách mù quáng hoặc ghi đè. Phải trả conflict, giữ log và yêu cầu xác minh phiên bản/giao dịch.

### 11.5. Outbox/inbox và ranh giới giao dịch

Khi ERP vừa ghi nhận PO vừa phải phát event, có rủi ro ERP commit thành công nhưng việc gửi message thất bại. Mẫu **transactional outbox** có thể ghi business transaction và bản ghi outbox trong cùng transaction nội bộ; tiến trình riêng phát event sau commit. Consumer dùng **inbox/deduplication** để lưu event đã xử lý cùng kết quả.

Các mẫu này chỉ áp dụng khi nền tảng hỗ trợ và kiến trúc được phê duyệt. Không giả định có thể can thiệp trực tiếp database ERP đóng gói; dùng extension point, event/API hoặc cơ chế được nhà cung cấp hỗ trợ.

## 12. Timeout, circuit breaker và backpressure

### 12.1. Timeout theo từng chặng

Một giao dịch có thể qua ERP, API gateway, middleware và WMS. Cần xác định timeout từng chặng và tổng thời gian nghiệp vụ chấp nhận được. Nếu timeout ở client nhưng server vẫn xử lý, gửi lại ngay có thể tạo duplicate.

Vì vậy:

- Timeout phải phù hợp với SLA và latency thực tế của dịch vụ.
- Sau timeout của thao tác tạo giao dịch, tra cứu trạng thái bằng business key/idempotency key trước khi retry.
- Không để client chờ vô hạn hoặc giữ kết nối quá lâu.
- Ghi nhận operation ID để người dùng tra cứu giao dịch đang xử lý.

### 12.2. Circuit breaker

Circuit breaker có thể tạm ngừng gọi dịch vụ đang lỗi liên tục để tránh làm cạn connection/thread và tạo thêm tải. Các trạng thái thường gồm:

- **Closed:** Cho phép gọi bình thường.
- **Open:** Tạm chặn lời gọi sau khi đạt ngưỡng lỗi.
- **Half-open:** Cho phép một số lời gọi thử để đánh giá dịch vụ đã phục hồi.

Ngưỡng lỗi, thời gian mở và cách phục hồi phải được đo/kiểm thử; không dùng circuit breaker để che giấu lỗi dữ liệu hoặc lỗi nghiệp vụ.

### 12.3. Backpressure và bulkhead

- **Backpressure:** Giảm tốc độ producer hoặc giới hạn lượng công việc đẩy vào khi consumer không xử lý kịp.
- **Bulkhead:** Tách tài nguyên/luồng quan trọng để lỗi ở một tích hợp không làm nghẽn toàn bộ hệ thống.
- **Queue limit:** Giới hạn độ dài hàng đợi và cảnh báo trước khi hết dung lượng.
- **Concurrency limit:** Giới hạn số xử lý đồng thời theo năng lực consumer.
- **Load shedding:** Từ chối hoặc trì hoãn công việc không trọng yếu khi hệ thống quá tải theo chính sách.

Trong ERP, không nên để một job đồng bộ dữ liệu phân tích chiếm hết worker cần cho giao dịch bán hàng hoặc ghi nhận tài chính. Cần phân loại criticality và ưu tiên theo nghiệp vụ.

## 13. Dead-letter queue và quy trình replay

Thông điệp không thể xử lý sau số lần retry hữu hạn có thể được đưa vào **dead-letter queue (DLQ)** hoặc hàng đợi lỗi tương đương.

### 13.1. DLQ phải có quy trình vận hành

1. Ghi nguyên nhân, error code, event ID và correlation ID.
2. Phân loại lỗi có thể sửa dữ liệu, cấu hình, quyền hay code.
3. Gán owner và hạn xử lý theo mức độ nghiệp vụ.
4. Sửa tại hệ thống sở hữu dữ liệu; không sửa payload tùy tiện trong queue nếu làm mất nguồn gốc.
5. Kiểm tra trạng thái nghiệp vụ trước replay.
6. Replay có kiểm soát với cùng business key/idempotency key khi phù hợp.
7. Xác nhận kết quả ở consumer và báo cáo đối soát.
8. Lưu bằng chứng, nguyên nhân gốc và hành động ngăn tái diễn.

### 13.2. Khi nào không replay?

- Giao dịch đã được xử lý thành công ở đích nhưng ACK bị mất.
- Trạng thái nguồn đã bị hủy/đảo và event cũ không còn hợp lệ.
- Payload chứa dữ liệu nhạy cảm hoặc không đúng schema cần xử lý theo quy trình bảo mật.
- Giao dịch có thể tạo hậu quả tài chính/chứng từ không thể tự đảo.
- Chưa xác định được owner hoặc system of record.

Trong các trường hợp này, cần tra cứu và quyết định nghiệp vụ trước, không chỉ nhấn reprocess.

## 14. Giới hạn hiệu năng: cần phân biệt các đại lượng

Hệ thống nhanh không phải một tiêu chí đo được. Cần định nghĩa các đại lượng:

| Chỉ số | Ý nghĩa | Đơn vị thường dùng |
| --- | --- | --- |
| **Latency/response time** | Thời gian từ yêu cầu đến phản hồi | ms, s |
| **Throughput** | Số giao dịch/thông điệp xử lý trong một khoảng thời gian | requests/s, messages/min, records/hour |
| **Concurrency** | Số yêu cầu/worker đang xử lý đồng thời | requests, threads, consumers |
| **Queue depth/backlog** | Số việc đang chờ | messages, records |
| **Payload size** | Kích thước request/message/file | bytes, KB, MB |
| **Error rate** | Tỷ lệ yêu cầu thất bại theo định nghĩa | % |
| **Resource utilization** | Mức sử dụng CPU, memory, connection, I/O | % hoặc đơn vị tài nguyên |
| **P50/P95/P99** | Phân vị thời gian phản hồi | ms, s |
| **Recovery time** | Thời gian phục hồi và xử lý hết backlog | phút, giờ |

### 14.1. Định nghĩa SLA/SLO theo nghiệp vụ

Ví dụ yêu cầu có thể là:

- PO đã phát hành phải được WMS nhận trong một khoảng thời gian đã thống nhất.
- GR được xác nhận phải được ERP ghi nhận hoặc trả lỗi rõ trong SLA.
- Báo cáo tồn kho được cập nhật theo lịch và thể hiện timestamp dữ liệu mới nhất.
- Batch hóa đơn phải hoàn tất trước thời điểm chốt nghiệp vụ.

Không dùng một SLA chung cho mọi luồng. Một event cập nhật dashboard có thể chấp nhận trễ hơn giao dịch cần xác nhận để tiếp tục xuất hàng.

### 14.2. Phân vị quan trọng hơn chỉ nhìn trung bình

Latency trung bình thấp có thể che giấu một nhóm giao dịch rất chậm. Nên đo P50, P95 và khi cần P99, đồng thời nêu rõ:

- Khoảng thời gian và số lượng mẫu.
- Tải đồng thời, payload và loại giao dịch.
- Môi trường, phiên bản và cấu hình.
- Tỷ lệ timeout/error.
- Thời gian xử lý tại producer, middleware và consumer nếu có trace.

Không so sánh hai kết quả benchmark nếu tải, dữ liệu, môi trường hoặc định nghĩa latency khác nhau.

## 15. Giới hạn API, batch và tài nguyên nền tảng

Các giới hạn hiệu năng có thể đến từ ERP, WMS, middleware, gateway, database, license hoặc nhà cung cấp cloud.

### 15.1. Những giới hạn cần xác minh

- API rate limit/quota theo tenant, endpoint, user hoặc client.
- Giới hạn request/response payload.
- Số lượng record tối đa trong một batch hoặc file.
- Số request đồng thời và connection pool.
- Giới hạn consumer/worker và kích thước message broker.
- Thời gian timeout của gateway, client và server.
- Giới hạn pagination, filter, query complexity và export.
- Cửa sổ batch, thời gian bảo trì và lịch nâng cấp.
- Giới hạn license theo user, transaction, API call hoặc module nếu hợp đồng có quy định.
- Giới hạn lưu log, message retention và DLQ.

Không suy đoán quota của sản phẩm. Phải kiểm tra tài liệu phiên bản, hợp đồng, tenant thực tế và kết quả thử tải; ghi nguồn, ngày xác nhận và owner.

### 15.2. Batch size và xử lý phân trang

Batch lớn giảm overhead nhưng có thể tăng memory, lock, thời gian retry và nguy cơ timeout. Batch nhỏ dễ phục hồi nhưng tạo nhiều request và tăng overhead. Chọn kích thước bằng thử nghiệm với dữ liệu đại diện.

Với API pagination:

- Dùng cursor/continuation token nếu API hỗ trợ.
- Không giả định page number ổn định khi dữ liệu thay đổi trong lúc đọc.
- Ghi watermark hoặc snapshot time để tránh bỏ sót/trùng bản ghi.
- Có checkpoint để tiếp tục từ trang cuối thành công.
- Đối soát tổng bản ghi và khóa duy nhất sau khi đọc xong.

### 15.3. Rate limit

Nếu API trả HTTP 429 hoặc thông tin quota, client cần tuân thủ Retry-After hoặc policy được công bố. Không tăng concurrency để cố vượt quota. Cần có rate limiter phía client và phân bổ quota giữa các luồng theo mức quan trọng.

## 16. Ước lượng năng lực và thiết kế capacity

Capacity planning bắt đầu từ số liệu nghiệp vụ, không bắt đầu bằng việc chọn số worker.

### 16.1. Các đầu vào cần khảo sát

- Số giao dịch trung bình/ngày và giờ cao điểm.
- Hệ số burst: một thời điểm có thể cao gấp bao nhiêu lần mức trung bình.
- Số dòng trên mỗi chứng từ và kích thước payload.
- Số pháp nhân, kho, user và consumer.
- Tỷ lệ retry/lỗi dự kiến và thời gian backlog cần xử lý sau outage.
- Cửa sổ batch và thời hạn nghiệp vụ.
- Tăng trưởng dự kiến trong thời gian thiết kế.

### 16.2. Công thức ước lượng ban đầu

Nếu có N thông điệp trong một cửa sổ T giây, throughput trung bình cần thiết là:

\[
\lambda_{\text{avg}}=\frac{N}{T}
\]

Nếu có hệ số burst B, tải đỉnh ước lượng ban đầu:

\[
\lambda_{\text{peak}}=\lambda_{\text{avg}}\times B
\]

Nếu thời gian xử lý trung bình là W giây, số tác vụ đồng thời sơ bộ theo quan hệ Little:

\[
L=\lambda\times W
\]

Đây là ước lượng định hướng; phải tính thêm overhead, phân phối latency, retry, giới hạn tài nguyên và mức dự phòng. Không lấy kết quả công thức làm capacity cam kết nếu chưa benchmark.

## 17. Ví dụ tính tải cho giao diện ERP–WMS

**Giả định học tập:** ERP cần gửi **12.000 dòng PO** sang WMS trong cửa sổ **2 giờ**. Mỗi request mang tối đa **20 dòng** theo giới hạn thử nghiệm được giả định cho bài. Tải có hệ số burst **2,5** trong giờ cao điểm. Latency trung bình của request thành công trong benchmark giả định là **0,4 giây**. Bỏ qua retry khi tính baseline.

### 17.1. Số request và throughput trung bình

\[
\text{Số request}=\frac{12.000}{20}=600
\]

Hai giờ có \(2\times60\times60=7.200\) giây:

\[
\lambda_{\text{avg}}=\frac{600}{7.200}
=0,0833\ \text{request/giây}
\]

Tương đương khoảng:

\[
0,0833\times60\approx5\ \text{request/phút}
\]

### 17.2. Tải đỉnh và concurrency sơ bộ

\[
\lambda_{\text{peak}}=0,0833\times2,5
\approx0,2083\ \text{request/giây}
\]

Với latency trung bình W=0,4 giây:

\[
L=0,2083\times0,4\approx0,0833
\]

Kết quả này cho thấy tải trung bình của ví dụ không đòi hỏi nhiều request đồng thời, nhưng **không đủ để kết luận hệ thống chỉ cần một worker**. Cần xét burst ngắn, thời gian đuôi P95/P99, giới hạn API, thời gian xử lý thực tế, retry và các luồng khác dùng chung tài nguyên.

### 17.3. Nếu dịch vụ ngừng 15 phút

Trong giờ cao điểm, lượng request tích lũy trong 15 phút theo tải đỉnh:

\[
0,2083\times15\times60\approx187,5
\]

Tức khoảng **188 request** đang chờ nếu không xử lý được trong khoảng đó. Khi dịch vụ phục hồi, hệ thống phải có capacity dư để vừa xử lý backlog vừa tiếp nhận tải mới mà không vượt quota hoặc gây nghẽn. Cần kiểm thử thời gian drain backlog, không chỉ benchmark khi hệ thống hoàn toàn khỏe.

Toàn bộ số liệu ở đây là giả định để minh họa cách tính, không phải giới hạn hay hiệu năng của ERP/WMS cụ thể.

## 18. Thiết kế kiểm thử hiệu năng và độ bền

Một kế hoạch performance test nên gắn với use case và NFR đã được duyệt.

| Loại test | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Baseline** | Đo hành vi ở tải thông thường | Gửi PO/GR với số dòng đại diện |
| **Load test** | Kiểm tra tải dự kiến | Tải giờ cao điểm đã khảo sát |
| **Stress test** | Xác định điểm suy giảm hoặc giới hạn | Tăng dần concurrency đến khi vượt ngưỡng |
| **Spike test** | Kiểm tra burst ngắn | Nhiều đơn được phát hành cùng thời điểm |
| **Soak/endurance** | Phát hiện rò rỉ tài nguyên hoặc suy giảm lâu dài | Chạy tải ổn định trong thời gian đủ dài |
| **Resilience/failure** | Kiểm tra phục hồi khi thành phần lỗi | Ngắt WMS, broker hoặc gateway |
| **Recovery/backlog drain** | Đo thời gian xử lý tồn đọng sau phục hồi | Phát lại hàng đợi sau outage |
| **Data-volume test** | Kiểm tra payload và số dòng lớn | PO nhiều dòng, batch lớn, pagination |

### 18.1. Điều kiện thử phải được ghi lại

- Phiên bản ERP, extension, middleware và WMS.
- Môi trường, cấu hình, dữ liệu, số user và trạng thái cache.
- Tải đầu vào, phân phối giao dịch, payload và concurrency.
- Rate limit/quota và giới hạn tài nguyên đã biết.
- P50/P95/P99, throughput, error rate, queue depth, CPU/memory/connection.
- Kết quả đối soát sau test, không chỉ số request thành công.

Không chạy performance test gây ảnh hưởng production nếu chưa có kế hoạch, quyền và cửa sổ thử được phê duyệt. Dùng môi trường có cấu hình đủ đại diện hoặc ghi rõ giới hạn khi kết quả không thể suy rộng.

### 18.2. Tiêu chí đạt

Một tiêu chí có thể có dạng:

> Với tập dữ liệu và tải đã được phê duyệt, ít nhất mức throughput mục tiêu phải đạt trong cửa sổ xử lý; P95 latency không vượt ngưỡng đã ký; error rate nằm trong giới hạn; không phát sinh giao dịch trùng hoặc mất; backlog được xử lý trong thời gian phục hồi cho phép; đối soát nguồn/đích khớp.

Các ngưỡng số phải do business owner, IT và nhà cung cấp thống nhất từ khảo sát và NFR. Không lấy con số minh họa trong bài làm SLA mặc định.

## 19. Bảo mật và bảo vệ dữ liệu trong contract

Data contract phải xác định dữ liệu được phép trao đổi và ai có quyền truy cập.

### 19.1. Authentication và authorization

- Xác định service identity hoặc client identity riêng cho mỗi tích hợp.
- Dùng cơ chế xác thực được nền tảng hỗ trợ; quản lý secret/certificate và thời hạn.
- Cấp quyền tối thiểu theo API, pháp nhân, kho, loại giao dịch và hành động.
- Tách quyền tạo, sửa, duyệt và phát hành theo chính sách.
- Có quy trình rotate credential, thu hồi quyền và xử lý credential bị lộ.

### 19.2. Data classification và minimization

- Chỉ gửi trường cần thiết cho mục đích nghiệp vụ.
- Phân loại dữ liệu nhạy cảm, dữ liệu cá nhân, dữ liệu tài chính và dữ liệu bí mật thương mại.
- Mask dữ liệu thật trong môi trường thử khi phù hợp.
- Mã hóa khi truyền/lưu theo kiến trúc và chính sách.
- Không đưa secret hoặc dữ liệu nhạy cảm vào URL, log và error message.
- Quy định retention, quyền xuất dữ liệu và chia sẻ với vendor.

### 19.3. Kiểm soát đầu vào

Không tin payload chỉ vì nó đến từ một hệ thống nội bộ. Consumer vẫn cần xác minh schema, quyền, miền giá trị, reference, trạng thái và giới hạn kích thước. Điều này giúp ngăn lỗi dữ liệu lan từ hệ nguồn hoặc tài khoản tích hợp bị lạm dụng.

## 20. Observability: log, metric, trace và cảnh báo

Một tích hợp cần được quan sát xuyên suốt từ producer đến consumer. Nếu mỗi hệ chỉ có log riêng và không có ID liên kết, việc điều tra lỗi sẽ mất thời gian.

### 20.1. Log

Ghi các thông tin cần thiết:

- Timestamp và timezone.
- Interface ID, schema version, source/target.
- Business ID, event ID, operation ID, correlation ID.
- Kết quả, trạng thái, error code và retry count.
- Thời gian xử lý và kích thước payload.
- Phiên bản extension/configuration.

Không ghi toàn bộ payload nếu có dữ liệu nhạy cảm; dùng log đã masking hoặc tham chiếu đến bản ghi được kiểm soát.

### 20.2. Metrics

| Metric | Dùng để theo dõi |
| --- | --- |
| Request/message count | Lượng giao dịch theo interface và loại |
| Success/error/rejection rate | Chất lượng xử lý và loại lỗi |
| P50/P95/P99 latency | Thời gian phản hồi/hoàn tất |
| Throughput | Số giao dịch xử lý mỗi đơn vị thời gian |
| Queue depth/oldest age | Backlog và tuổi thông điệp chờ |
| Retry count | Mức độ lỗi tạm thời và áp lực phát lại |
| Duplicate/idempotency conflict | Nguy cơ ghi trùng hoặc xung đột |
| DLQ count | Giao dịch cần can thiệp |
| Reconciliation mismatch | Sai lệch giữa nguồn và đích |

### 20.3. Distributed tracing

Trace có thể nối các span ở gateway, middleware và dịch vụ đích. Correlation ID giúp ghép log nghiệp vụ; trace ID giúp quan sát đường đi kỹ thuật. Hai loại ID có thể liên kết nhưng không nên thay thế ý nghĩa cho nhau.

### 20.4. Cảnh báo theo tác động nghiệp vụ

Ưu tiên cảnh báo khi:

- PO đã phát hành nhưng WMS chưa nhận quá SLA.
- GR đã xác nhận nhưng ERP chưa ghi nhận.
- DLQ có giao dịch ảnh hưởng tồn kho/công nợ.
- Tỷ lệ lỗi mapping tăng đột biến.
- Backlog vượt ngưỡng hoặc thông điệp cũ nhất quá thời hạn.
- P95 latency vượt mục tiêu trong khoảng quan sát đủ lớn.
- Đối soát cuối ca/kỳ có chênh lệch chưa giải thích.

Không tạo alert cho mọi lỗi đơn lẻ nếu không có hành động; cần phân mức độ, người nhận và runbook tương ứng.

## 21. Thiết kế extension trong giới hạn được hỗ trợ

Hợp đồng dữ liệu và yêu cầu hiệu năng cần được dùng để quyết định **nên mở rộng ở đâu và bằng cách nào**.

### 21.1. Ưu tiên extension point được hỗ trợ

- Dùng API, event, business object, workflow hook, user exit hoặc SDK chính thức mà nhà cung cấp hỗ trợ.
- Xác minh extension có chạy trong transaction nghiệp vụ hay ở tiến trình bất đồng bộ.
- Ghi rõ giới hạn gọi API, thời gian thực thi, quyền, lifecycle và tương thích nâng cấp.
- Không sửa trực tiếp bảng lõi hoặc can thiệp cơ chế nội bộ không được hỗ trợ.
- Tránh giữ transaction ERP mở trong khi gọi dịch vụ ngoài chậm; cân nhắc event/outbox hoặc xử lý async phù hợp.

### 21.2. Không để extension làm chậm giao dịch lõi

Ví dụ khi người dùng phát hành PO:

- Kiểm tra điều kiện nội bộ cần thiết trong luồng đồng bộ.
- Ghi nhận PO và tạo sự kiện theo cơ chế được hỗ trợ.
- Đẩy tích hợp WMS qua tiến trình bất đồng bộ nếu nghiệp vụ không cần WMS phản hồi tức thì để commit PO.
- Theo dõi trạng thái gửi/nhận riêng, cho phép tra cứu và xử lý lỗi.

Nếu quy trình bắt buộc WMS xác nhận trước khi PO được coi là phát hành, cần thiết kế rõ trạng thái chờ, timeout, hủy và bù trừ. Không để một API call bên ngoài giữ khóa dữ liệu ERP không giới hạn.

### 21.3. Đánh giá chi phí tùy chỉnh

Một extension cần được đánh giá trên:

- Chi phí phát triển và kiểm thử.
- Tác động tới thời gian giao dịch và tài nguyên ERP.
- Tính tương thích với bản nâng cấp.
- Năng lực vận hành, monitoring và support.
- Chi phí API/license/connector.
- Khả năng thay thế hoặc gỡ bỏ.
- Rủi ro dữ liệu, bảo mật và phụ thuộc nhà cung cấp.

Phần mở rộng phải có owner, tài liệu, test, version, tiêu chí nghiệm thu và hướng dẫn vận hành trong phạm vi đối tác/SOW.

## 22. Ví dụ xuyên suốt: hợp đồng PO–WMS và xử lý lỗi

### 22.1. Bối cảnh

ERP Purchasing là nguồn chuẩn của PO. WMS là hệ thống thực hiện nhận hàng. Khi PO được phát hành, ERP gửi event hoặc API request sang WMS. WMS trả kết quả tiếp nhận, sau đó gửi event GR khi nhận hàng được xác nhận.

**Yêu cầu nghiệp vụ đã giả định cho ví dụ:**

- PO chỉ được gửi khi ở trạng thái RELEASED.
- Mỗi PO và mỗi dòng có ID ổn định.
- WMS không tạo bản PO thứ hai khi cùng event được gửi lại.
- GR phải tham chiếu PO line và không vượt lượng còn nhận nếu chưa có ngoại lệ được duyệt.
- ERP phải biết WMS đã nhận, xử lý, từ chối hay chưa phản hồi.
- Mọi lỗi phải truy vết bằng correlation ID và có owner.

### 22.2. Luồng xử lý

~~~mermaid
sequenceDiagram
    participant ERP as ERP Purchasing
    participant INT as Integration Service
    participant WMS as WMS
    participant OPS as Support/Monitoring
    ERP->>INT: POReleased + event_id + version
    INT->>INT: Validate contract and persist delivery state
    INT->>WMS: Deliver PO with idempotency key
    WMS->>WMS: Deduplicate and validate PO
    WMS-->>INT: Accepted / Rejected / Pending
    INT-->>ERP: Business delivery status
    WMS->>INT: GoodsReceiptAccepted
    INT->>ERP: Validate PO line and remaining quantity
    ERP-->>INT: Processed / Rejected
    INT-->>WMS: Business acknowledgement
    INT-->>OPS: Metrics, logs and exceptions
~~~

### 22.3. Bảng lỗi và hành động

| Tình huống | Phân loại | Hành động |
| --- | --- | --- |
| Thiếu warehouse_id | Validation/configuration | Không retry; owner mapping bổ sung và gửi lại phiên bản hợp lệ |
| WMS trả 503 | Transient | Retry có giới hạn, backoff và jitter |
| WMS timeout sau khi có thể đã tạo PO | Unknown outcome | Tra cứu theo idempotency key/PO version trước khi gửi lại |
| WMS trả 429 | Rate limit | Tuân thủ Retry-After, giảm tốc độ producer |
| PO đã đóng | Business rejection | Không retry; process owner quyết định |
| Cùng event ID nhưng payload khác | Idempotency conflict | Chặn, tạo exception và xác minh phiên bản |
| GR tham chiếu dòng PO không tồn tại | Data/business validation | Đưa hàng đợi lỗi; kiểm tra mapping và nguồn |
| GR vượt lượng còn nhận | Business rule | Chặn hoặc workflow ngoại lệ theo chính sách |

### 22.4. Điều kiện đóng một giao dịch

Giao dịch chỉ được coi là hoàn tất theo quy trình khi:

1. PO đã được ERP phát hành đúng trạng thái và phiên bản.
2. WMS đã xác nhận tiếp nhận nghiệp vụ hoặc có trạng thái từ chối rõ.
3. GR đã được ERP xử lý đúng một lần với tham chiếu hợp lệ.
4. Số lượng còn nhận và tồn kho khớp theo quy tắc.
5. Không còn thông điệp chưa xác định trạng thái hoặc lỗi chưa có owner.
6. Báo cáo đối soát phản ánh đúng cùng tập giao dịch và thời điểm.

Không dùng HTTP 200, file uploaded hoặc message published làm tiêu chí hoàn tất nghiệp vụ nếu consumer chưa xác nhận kết quả.

## 23. Bộ kiểm thử hợp đồng, lỗi và hiệu năng

### 23.1. Contract tests

| Test ID | Nội dung | Expected |
| --- | --- | --- |
| **CON-01** | Payload hợp lệ theo schema hiện hành | Được chấp nhận và mapping đúng |
| **CON-02** | Thiếu trường bắt buộc | Trả error code rõ, không tạo giao dịch |
| **CON-03** | Sai kiểu/precision/format | Từ chối có chỉ rõ trường |
| **CON-04** | Enum mới/không được hỗ trợ | Xử lý theo chính sách compatibility, không âm thầm gán mặc định |
| **CON-05** | Payload phiên bản cũ còn trong thời gian hỗ trợ | Được xử lý theo contract đã công bố |
| **CON-06** | Breaking schema không được hỗ trợ | Từ chối/định tuyến phiên bản đúng, có log |
| **CON-07** | Trường tùy chọn bị null/không gửi | Khác biệt được xử lý đúng định nghĩa |
| **CON-08** | ID tham chiếu không tồn tại | Trả lỗi tham chiếu, không tạo dữ liệu mồ côi |

### 23.2. Reliability tests

| Test ID | Kịch bản | Expected |
| --- | --- | --- |
| **ERR-01** | Timeout trước khi consumer xử lý | Retry có giới hạn, không mất giao dịch |
| **ERR-02** | Consumer xử lý xong nhưng ACK bị mất | Retry không tạo duplicate |
| **ERR-03** | Gửi cùng key và cùng payload nhiều lần | Trả kết quả đã xử lý hoặc không tạo hiệu ứng lặp |
| **ERR-04** | Cùng key nhưng payload khác | Conflict, không ghi đè |
| **ERR-05** | Lỗi dữ liệu vĩnh viễn | Không retry vô hạn; chuyển DLQ/exception |
| **ERR-06** | Dịch vụ đích ngừng rồi phục hồi | Queue được xử lý lại, backlog drain và đối soát đạt |
| **ERR-07** | Event đến sai thứ tự | Phát hiện version/sequence và xử lý theo contract |
| **ERR-08** | Consumer restart trong khi xử lý | Trạng thái xử lý được khôi phục, không ghi lặp |

### 23.3. Performance tests

| Test ID | Kịch bản | Chỉ số cần đo |
| --- | --- | --- |
| **PERF-01** | Tải trung bình theo khảo sát | Throughput, P50/P95, error rate |
| **PERF-02** | Burst giờ cao điểm | Peak throughput, queue depth, timeout |
| **PERF-03** | Payload/batch lớn | Memory, processing time, giới hạn kích thước |
| **PERF-04** | Chạy kéo dài | Suy giảm latency, memory leak, backlog |
| **PERF-05** | Vượt quota có kiểm soát | 429, backoff, không retry storm |
| **PERF-06** | Dịch vụ đích gián đoạn | Circuit breaker, queue retention, recovery |
| **PERF-07** | Drain backlog sau phục hồi | Thời gian xử lý hết tồn đọng và ảnh hưởng tải mới |

### 23.4. Tiêu chí nghiệm thu

- Contract được phê duyệt bởi business owner, data owner và technical owner.
- Schema/version/mapping và error code được tài liệu hóa.
- Happy path, validation, retry, duplicate, conflict và DLQ đã được kiểm tra.
- NFR có mục tiêu định lượng, tải và phương pháp đo được phê duyệt.
- Security test, quyền và masking đạt yêu cầu.
- Monitoring, alert, dashboard, runbook và support owner đã sẵn sàng.
- Reconciliation xác nhận không mất/trùng giao dịch trong tập thử.
- Defect trọng yếu đã đóng hoặc có ngoại lệ được phê duyệt đúng thẩm quyền.

## 24. Vận hành, SLA và quản lý thay đổi

### 24.1. Runbook cho một interface

Runbook nên có:

1. Mục đích, phạm vi, owner và mức criticality.
2. Dashboard/log/trace cần mở để điều tra.
3. Cách tra cứu bằng business ID, event ID và correlation ID.
4. Mã lỗi thường gặp và cách phân loại.
5. Quy trình retry/replay/DLQ và điều kiện phải xin phê duyệt.
6. Cách đối soát sau xử lý.
7. Escalation path, SLA và đầu mối vendor.
8. Hành động khi credential hết hạn, quota cạn hoặc dịch vụ ngừng.
9. Quy trình rollback/disable extension nếu gây ảnh hưởng hệ lõi.

### 24.2. SLA, SLO và KPI

Phân biệt:

- **SLA:** Cam kết dịch vụ giữa các bên, có phạm vi và trách nhiệm.
- **SLO:** Mục tiêu vận hành nội bộ cho một chỉ số dịch vụ.
- **SLI:** Chỉ số thực tế được đo, ví dụ tỷ lệ xử lý đúng hạn hoặc P95 latency.

Ví dụ SLI cho interface PO–WMS có thể là tỷ lệ PO được WMS xử lý trong cửa sổ thời gian đã thống nhất. SLO và SLA cần quy định cách loại trừ bảo trì, dữ liệu lỗi từ nguồn, sự cố bên thứ ba và thời điểm bắt đầu/kết thúc đo.

### 24.3. Quản lý thay đổi contract

Khi một bên muốn thêm trường, đổi trạng thái, tăng payload hoặc nâng version:

1. Tạo change request/contract change ID.
2. Đánh giá producer, mọi consumer, báo cáo và quy trình liên quan.
3. Phân loại additive hay breaking change.
4. Cập nhật schema, ví dụ, mapping, error contract và test.
5. Thông báo thời hạn, môi trường thử và kế hoạch chuyển phiên bản.
6. Chạy contract test, SIT và performance/security test nếu thay đổi ảnh hưởng.
7. Phê duyệt phát hành, theo dõi sau triển khai và ngừng phiên bản cũ theo kế hoạch.

Không thay đổi schema production chỉ vì một consumer yêu cầu riêng nếu chưa đánh giá tác động tới các consumer khác. Có thể cần version mới hoặc adapter riêng.

## 25. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| **Business/process owner** | Xác nhận ý nghĩa dữ liệu, điều kiện nghiệp vụ và trạng thái hoàn tất |
| **Data owner** | Định nghĩa dữ liệu chuẩn, mapping, chất lượng và quyền sử dụng |
| **Producer owner** | Phát dữ liệu đúng contract, ID và version |
| **Consumer owner** | Validate, xử lý, phản hồi trạng thái và chống trùng |
| **Solution architect** | Chọn pattern, ranh giới extension, versioning và NFR |
| **Integration/API owner** | Quản lý gateway, broker, mapping, retry, queue và monitoring |
| **Security/IAM** | Xác nhận identity, quyền, secret, network và audit |
| **Performance/Platform owner** | Capacity, quota, latency, availability và recovery |
| **Đối tác ERP** | Phát triển/cấu hình, tài liệu, test, defect và bàn giao theo SOW |
| **QA/Test lead** | Contract/SIT/performance/resilience test và evidence |
| **Service owner/Support** | Runbook, incident, problem, alert và SLA sau go-live |
| **PM/PMO** | Quản lý phạm vi, phụ thuộc, quyết định và nghiệm thu |

Một người có thể kiêm nhiều vai trò ở dự án nhỏ, nhưng trách nhiệm và quyền phê duyệt phải được nêu rõ. Người phát triển extension không nên tự là người duy nhất xác nhận nghiệp vụ và hiệu năng của chính phần mình làm.

## 26. Bài tập thực hành độc lập

**Bối cảnh:** Doanh nghiệp dùng ERP Purchasing và WMS. ERP gửi **2.400 dòng PO** trong một cửa sổ batch **60 phút**. Hệ thống tích hợp gom tối đa **12 dòng/request**. Trong lần chạy thử, WMS xử lý thành công **190 request**, từ chối **5 request** do mã kho chưa mapping và còn **5 request** chưa có phản hồi cuối. Trong số request chưa phản hồi, có 2 request đã được WMS tạo dữ liệu nhưng ACK bị mất. Một request bị gửi lại với cùng idempotency key nhưng payload thay đổi số lượng.

Các giả định khác:

- Tải phân bố đều trong cửa sổ 60 phút để tính throughput trung bình.
- Không tính retry vào số request ban đầu.
- Mỗi request có cùng mức ưu tiên trong phép tính.
- WMS là nguồn chuẩn cho kết quả tạo PO ở WMS; ERP là nguồn chuẩn PO và số lượng đặt.
- Mục tiêu nghiệp vụ là không tạo trùng PO, không mất request và mọi giao dịch phải có trạng thái cuối hoặc exception có owner.

**Nhiệm vụ:**

1. Tính tổng số request cần gửi và throughput trung bình theo request/phút.
2. Tính số request đã có phản hồi cuối và tỷ lệ xử lý thành công tại thời điểm báo cáo.
3. Nêu cách xử lý 2 request đã tạo dữ liệu nhưng mất ACK.
4. Nêu cách xử lý request cùng idempotency key nhưng payload thay đổi.
5. Thiết kế error code/owner cho 5 request bị từ chối do mapping.
6. Đề xuất ít nhất bốn metric cần theo dõi và bốn test case trước go-live.

### 26.1. Gợi ý tự đối chiếu

**Số request ban đầu:**

\[
\frac{2.400\ \text{dòng}}{12\ \text{dòng/request}}=200\ \text{request}
\]

**Throughput trung bình:**

\[
\frac{200}{60}=\mathbf{3,33\ request/phút}
\]

Tương đương khoảng \(3,33/60=\mathbf{0,0556}\) request/giây. Đây là throughput trung bình theo giả định phân bố đều, chưa bao gồm burst hoặc retry.

**Phản hồi cuối tại thời điểm báo cáo:**

- Thành công: 190 request.
- Từ chối: 5 request.
- Chưa có phản hồi cuối: 5 request.
- Tổng đã phân loại: 200 request.

Tỷ lệ đã xử lý thành công theo phản hồi cuối:

\[
\frac{190}{200}\times100\%=\mathbf{95\%}
\]

Tỷ lệ chưa có phản hồi cuối là \(5/200=\mathbf{2,5\%}\); tỷ lệ bị từ chối cũng là **2,5%**. Hai request đã được WMS tạo nhưng mất ACK vẫn thuộc nhóm chưa có phản hồi cuối ở báo cáo tích hợp cho tới khi tra cứu xác nhận. Không được cộng chúng thành hai PO mới.

**Xử lý hai request mất ACK:** tra cứu WMS bằng idempotency key/business key, xác nhận external PO ID và trạng thái đã tạo; cập nhật kết quả cho ERP bằng correlation ID. Nếu đã tồn tại, trả kết quả cũ và không tạo lại.

**Cùng key nhưng payload khác:** trả lỗi conflict, ví dụ IDEMPOTENCY_PAYLOAD_MISMATCH; giữ payload hash/metadata, không ghi đè, chuyển owner Purchasing/Integration xác minh PO version và yêu cầu phát hành mới với key mới nếu đó là một ý định nghiệp vụ mới.

**Năm request mapping lỗi:** dùng mã như WAREHOUSE_MAPPING_NOT_FOUND, không retry liên tục; data owner/master data owner bổ sung và phê duyệt mapping, integration owner kiểm tra rồi replay có kiểm soát. Giữ nguyên source transaction ID và đối soát sau replay.

Metric cần theo dõi: request throughput; success/rejection/unknown outcome rate; P95 latency; queue depth/oldest age; retry count; duplicate/idempotency conflict; reconciliation mismatch. Test case: payload hợp lệ; mapping thiếu; timeout sau khi WMS đã tạo; cùng key payload khác; retry sau phục hồi; đối soát đủ 200 request. Người học cần nêu expected, actual và bằng chứng cho từng ca.

## 27. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ mô tả tên trường, không mô tả ý nghĩa | Hai hệ hiểu khác nhau | Data dictionary và business semantics |
| Không có ID/correlation | Không truy vết được giao dịch | Business key, event ID và correlation ID |
| Không định nghĩa null/default | Dữ liệu thiếu bị diễn giải sai | Quy tắc required/optional/null/default |
| Đổi schema không báo consumer | Extension hoặc tích hợp bị hỏng | Versioning, compatibility và contract test |
| Retry mọi lỗi | Tạo retry storm hoặc lặp lỗi vĩnh viễn | Error taxonomy và retryability |
| Timeout rồi gửi lại ngay | Tạo giao dịch trùng nếu đích đã xử lý | Status lookup và idempotency |
| Dùng key mới mỗi lần retry | Không chống được duplicate | Key gắn với ý định nghiệp vụ |
| Không có DLQ/exception owner | Giao dịch lỗi bị bỏ quên | Queue, owner, SLA và replay runbook |
| Chỉ đo latency trung bình | Che giấu giao dịch chậm | P50/P95/P99 và điều kiện tải |
| Không kiểm tra quota/license | Vượt giới hạn vendor hoặc phát sinh chi phí | Xác minh tài liệu và benchmark |
| Chạy batch quá lớn | Timeout, memory pressure và retry khó | Benchmark batch size và checkpoint |
| Không kiểm tra payload lớn | API hoặc consumer lỗi ở dữ liệu thực | Boundary/data-volume test |
| Không có backpressure | Queue tăng không giới hạn, cạn tài nguyên | Queue cap, rate control và alert |
| Dùng direct DB access không được hỗ trợ | Hỏng toàn vẹn và nâng cấp | Extension point/API/event chính thức |
| Chỉ test happy path | Lỗi vận hành không được phát hiện | Contract, resilience, security và performance test |
| Nghiệm thu extension nhưng không có runbook | Không thể hỗ trợ sau go-live | Monitoring, owner, SLA và hướng dẫn vận hành |

## 28. Checklist nghiệm thu hợp đồng dữ liệu và extension

- [ ] Contract ID, interface ID, owner, consumer, producer và phạm vi pháp nhân/quy trình đã rõ.
- [ ] Schema có kiểu dữ liệu, ý nghĩa, required/optional/null/default, precision, enum và đơn vị.
- [ ] Business key, event ID, idempotency key và correlation ID được định nghĩa.
- [ ] Có ví dụ payload hợp lệ, không hợp lệ và trường hợp biên.
- [ ] Trigger, trạng thái, ACK kỹ thuật và xác nhận nghiệp vụ được phân biệt.
- [ ] Versioning, backward/forward compatibility và deprecation có kế hoạch.
- [ ] Error code có phân loại, retryability, message an toàn và remediation owner.
- [ ] Timeout, retry/backoff/jitter, idempotency, deduplication và conflict đã được thử.
- [ ] DLQ, replay, status lookup và đối soát có runbook.
- [ ] Payload size, batch size, pagination, quota, concurrency và rate limit đã được xác minh.
- [ ] SLA/SLO/SLI có định nghĩa, tải thử, percentile và nguồn số liệu.
- [ ] Performance, stress, spike, soak, resilience và backlog recovery test đạt ngưỡng được duyệt.
- [ ] Security/IAM, quyền tối thiểu, secret, encryption, masking và audit đạt yêu cầu.
- [ ] Log, metric, trace, dashboard, alert và correlation ID hoạt động xuyên hệ thống.
- [ ] Extension sử dụng điểm mở rộng được hỗ trợ; không can thiệp trái phép vào dữ liệu lõi.
- [ ] Tác động nâng cấp, license, vendor dependency và chi phí vận hành được đánh giá.
- [ ] SIT/UAT bao phủ quy trình đầu cuối, dữ liệu lỗi, timeout, duplicate, retry và báo cáo đối soát.
- [ ] Tài liệu contract, mapping, test evidence, runbook và owner được bàn giao.
- [ ] Defect trọng yếu được đóng hoặc có ngoại lệ được phê duyệt.
- [ ] Có tiêu chí go-live, hypercare, SLA support và kế hoạch thay đổi contract sau triển khai.

**Kết quả mong đợi:** Hợp đồng dữ liệu tốt giúp producer và consumer hiểu thống nhất dữ liệu, trạng thái và trách nhiệm. Xử lý lỗi có kiểm soát giúp giao dịch không bị mất hoặc nhân đôi; giới hạn hiệu năng được xác minh bằng tải và chỉ số thực tế giúp extension không làm suy giảm quy trình ERP. Khi ba nội dung này được đưa vào thiết kế, SOW, SIT/UAT và runbook, doanh nghiệp có cơ sở nghiệm thu và vận hành phần mở rộng một cách an toàn, có thể đo lường và bảo trì.
