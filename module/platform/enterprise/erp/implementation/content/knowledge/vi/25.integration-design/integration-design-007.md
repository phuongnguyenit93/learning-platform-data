# Retry, hàng đợi lỗi và quy trình xử lý thủ công

> **Chương:** Thiết kế tích hợp  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt lỗi tạm thời, lỗi dữ liệu/nghiệp vụ và lỗi cấu hình trong luồng tích hợp ERP.
2. Thiết kế chính sách retry có giới hạn, backoff, jitter, timeout và retry budget.
3. Giải thích vì sao retry có thể tạo giao dịch trùng và áp dụng idempotency/deduplication.
4. Thiết kế retry queue, dead-letter queue (DLQ), error queue và quy tắc phân loại/định tuyến.
5. Xây dựng quy trình xử lý thủ công, sửa dữ liệu, replay, phê duyệt và đối soát có audit.
6. Kiểm soát thứ tự thông điệp, poison message, batch failure và lỗi không rõ kết quả.
7. Thiết lập giám sát, cảnh báo, SLA và bộ kiểm thử phục hồi cho tích hợp liên phân hệ.

## 2. Vì sao tích hợp ERP cần retry và hàng đợi lỗi?

ERP thường trao đổi dữ liệu với CRM, WMS, MES, ngân hàng, cổng hóa đơn điện tử, hệ thống nhân sự, thương mại điện tử và nền tảng dữ liệu. Một giao dịch nghiệp vụ có thể đi qua nhiều thành phần: tạo PO, gửi WMS, nhận xác nhận hàng, ghi nhận AP invoice rồi cập nhật GL.

Trong môi trường phân tán, không thể giả định mọi lời gọi luôn thành công. Có thể xảy ra:

- Mạng chập chờn hoặc kết nối timeout.
- Hệ thống đích bảo trì hoặc quá tải.
- API giới hạn tốc độ và trả HTTP 429.
- Dịch vụ tạm thời trả lỗi 5xx.
- Payload sai schema, thiếu trường hoặc dùng mã tham chiếu không tồn tại.
- Quy tắc nghiệp vụ từ chối giao dịch.
- Thông điệp được gửi lại do publisher không nhận được ACK.
- Consumer đã xử lý nhưng ACK bị mất, khiến producer gửi lại.
- Người dùng sửa dữ liệu trong khi thông điệp cũ vẫn đang chờ xử lý.

Nếu không có cơ chế phục hồi, thông điệp có thể mất, bị bỏ qua hoặc cần xử lý bằng cách truy vấn và nhập tay. Nếu retry vô hạn hoặc không kiểm soát, một lỗi có thể tạo tải lặp, gây nghẽn queue hoặc ghi nhận giao dịch ERP nhiều lần.

**Retry** là việc thử xử lý lại một thông điệp hoặc thao tác sau khi lần xử lý trước không hoàn tất theo cách có thể phục hồi. **Error queue** lưu các thông điệp không xử lý thành công để phân loại và điều tra. **Dead-letter queue (DLQ)** là nơi chuyển các thông điệp đã vượt chính sách retry hoặc không thể tiếp tục xử lý tự động. **Manual handling** là quy trình con người xem xét, sửa nguyên nhân, phê duyệt và quyết định replay hoặc đóng lỗi.

Retry, DLQ và xử lý thủ công phải được thiết kế như một phần của luồng nghiệp vụ, không phải chỉ là thao tác kỹ thuật khi có sự cố.

## 3. Phân loại lỗi trước khi retry

Không phải lỗi nào cũng nên retry. Quyết định đầu tiên là xác định lỗi có khả năng tự hết hay cần sửa dữ liệu/cấu hình.

### 3.1. Lỗi tạm thời (transient)

Ví dụ:

- Timeout kết nối hoặc gateway tạm thời không phản hồi.
- DNS/network interruption.
- HTTP 429 do rate limit.
- HTTP 502, 503 hoặc 504 từ dịch vụ trung gian/đích.
- Database deadlock hoặc lỗi lock tạm thời.
- Broker tạm thời không khả dụng.
- Hệ thống đích đang trong cửa sổ bảo trì ngắn.

Các lỗi này có thể retry sau khoảng chờ. Cần phân biệt timeout ở phía client với kết quả nghiệp vụ ở phía server: request có thể đã được xử lý dù client không nhận được response.

### 3.2. Lỗi vĩnh viễn hoặc cần sửa dữ liệu (permanent/data error)

Ví dụ:

- Payload không đúng schema hoặc thiếu trường bắt buộc.
- Mã supplier/customer/item không tồn tại.
- Currency, UoM hoặc legal entity không hợp lệ.
- Trạng thái chứng từ không cho phép chuyển bước.
- Một invoice đã được ghi nhận và bị từ chối vì duplicate.
- Người dùng không có quyền thực hiện nghiệp vụ.
- Dữ liệu vượt quy tắc kiểm soát đã được phê duyệt.

Retry cùng payload thường không giải quyết được lỗi. Cần đưa thông điệp vào error/DLQ với mã lỗi, owner và hướng dẫn sửa.

### 3.3. Lỗi cấu hình hoặc lỗi hệ thống kéo dài

Ví dụ:

- Credential hết hạn hoặc quyền API bị thu hồi.
- Endpoint sai hoặc certificate hết hạn.
- Mapping phiên bản cũ không còn tương thích.
- Queue subscription bị cấu hình sai.
- Consumer bị deploy lỗi hoặc schema registry không đồng bộ.

Có thể retry sau khi cấu hình được sửa, nhưng không nên để mọi message liên tục retry và tạo tải. Cần circuit breaker, pause consumer hoặc chuyển queue sang trạng thái chờ khôi phục.

### 3.4. Ma trận quyết định

| Loại lỗi | Retry tự động? | Hành động |
|---|---|---|
| Timeout/network tạm thời | Có, có giới hạn | Backoff, jitter, idempotency |
| HTTP 429 | Có, theo Retry-After hoặc policy | Giảm tốc độ, backoff |
| HTTP 5xx | Thường có, có giới hạn | Retry có kiểm soát, circuit breaker |
| HTTP 400/schema invalid | Không với payload hiện tại | Error queue, sửa payload/schema |
| HTTP 401/403 | Không retry liên tục | Sửa credential/permission, rồi replay |
| Master data missing | Không retry dày | Chờ master data, xác nhận dependency rồi replay |
| Business rule rejection | Không tự retry | Owner nghiệp vụ quyết định |
| Duplicate/idempotency conflict | Không tạo giao dịch mới | Tra cứu trạng thái giao dịch gốc |
| Unknown outcome sau timeout | Chỉ retry an toàn nếu có idempotency/reconciliation | Kiểm tra trạng thái trước hoặc gửi lại cùng idempotency key |

Mã HTTP chỉ là tín hiệu. Cần đọc error code/body của hệ thống đích và quy tắc API contract; cùng một mã 400 có thể chứa lỗi có thể sửa hoặc lỗi nghiệp vụ không được phép retry.

## 4. Phân loại và mã hóa lỗi nhất quán

### 4.1. Error taxonomy

Nên chuẩn hóa lỗi theo nhóm:

| Error category | Ví dụ code | Ý nghĩa |
|---|---|---|
| TRANSPORT | NET_TIMEOUT, DNS_FAILURE | Không liên lạc được |
| THROTTLING | RATE_LIMITED | Đích yêu cầu giảm tốc độ |
| REMOTE_SERVICE | REMOTE_5XX, SERVICE_UNAVAILABLE | Dịch vụ đích lỗi tạm thời |
| AUTHENTICATION | TOKEN_EXPIRED, CERT_INVALID | Xác thực thất bại |
| AUTHORIZATION | SCOPE_DENIED, ROLE_MISSING | Thiếu quyền |
| SCHEMA | REQUIRED_FIELD, INVALID_FORMAT, VERSION_UNSUPPORTED | Payload không hợp lệ |
| REFERENCE | BP_NOT_FOUND, ITEM_NOT_FOUND, UOM_UNKNOWN | Thiếu hoặc sai master/reference data |
| BUSINESS_RULE | PERIOD_CLOSED, CREDIT_HOLD, DUPLICATE_INVOICE | Bị quy tắc nghiệp vụ từ chối |
| CONCURRENCY | VERSION_CONFLICT, LOCK_TIMEOUT | Xung đột cập nhật hoặc lock |
| INTEGRITY | HASH_MISMATCH, SIGNATURE_INVALID | Không bảo đảm tính toàn vẹn |
| UNKNOWN | UNCLASSIFIED | Chưa xác định được nguyên nhân |

Mã lỗi cần ổn định, có định nghĩa, owner và cách xử lý. Không phân loại mọi lỗi thành FAILED hoặc ERROR vì vận hành sẽ không biết cần retry, sửa dữ liệu hay chuyển đội nào.

### 4.2. Error envelope

Mỗi lần xử lý lỗi nên tạo một error envelope có cấu trúc:

~~~json
{
  "messageId": "MSG-ERP-000184",
  "correlationId": "CORR-PO-2027-00421",
  "sourceSystem": "ERP",
  "targetSystem": "WMS",
  "businessObject": "PurchaseOrder",
  "businessKey": "PO-00421",
  "eventType": "PurchaseOrderReleased",
  "errorCategory": "TRANSPORT",
  "errorCode": "NET_TIMEOUT",
  "retryable": true,
  "attempt": 2,
  "firstFailedAt": "2027-01-10T09:00:00Z",
  "lastAttemptAt": "2027-01-10T09:02:00Z",
  "payloadReference": "secure://payload/MSG-ERP-000184",
  "schemaVersion": "2.1",
  "ownerQueue": "integration-operations"
}
~~~

Đây là ví dụ minh họa. Không đưa password, token, thông tin ngân hàng đầy đủ hoặc dữ liệu cá nhân không cần thiết vào error envelope/log. Có thể lưu payload gốc ở kho an toàn và chỉ giữ reference cùng hash.

### 4.3. Tách lỗi kỹ thuật và lỗi nghiệp vụ

Thông điệp có thể tới được ERP nhưng bị business validation từ chối. Đây là lỗi nghiệp vụ, không phải lỗi truyền tải. Error envelope nên giữ cả:

- Transport status: request đã tới đích hay chưa.
- Technical processing status: API/consumer đã parse và xử lý tới đâu.
- Business status: chứng từ được tạo, từ chối, giữ chờ hay đã post.
- Retryability: có được thử lại với cùng nội dung không.
- Required action: retry, repair data, approval, reconcile hoặc close.

Tách các trạng thái này giúp tránh gửi lại một giao dịch đã được ghi nhận chỉ vì một bước downstream chưa hoàn tất.

## 5. Chính sách retry

### 5.1. Retry có giới hạn

Mỗi integration flow phải quy định:

- Lỗi nào được retry.
- Số lần thử tối đa hoặc retry budget theo thời gian.
- Khoảng chờ giữa các lần thử.
- Timeout của từng lần gọi.
- Tổng thời gian message được phép ở trạng thái retry.
- Hành vi khi hết retry: DLQ/error queue, alert và owner.
- Điều kiện mở lại retry sau khi dịch vụ phục hồi.

Không retry vô hạn. Retry không giới hạn có thể làm queue tăng không kiểm soát, tạo tải lên hệ thống đang gặp sự cố và làm chậm các giao dịch mới.

### 5.2. Exponential backoff

Một chiến lược phổ biến là tăng thời gian chờ theo cấp số nhân:

\[
d_n=\min(d_{\max},d_0\times 2^{n-1})
\]

Trong đó:

- \(d_0\): khoảng chờ ban đầu.
- \(n\): số lần retry (bắt đầu từ 1).
- \(d_{\max}\): giới hạn khoảng chờ.
- \(d_n\): thời gian chờ trước lần thử tiếp theo.

Ví dụ cấu hình minh họa: chờ 5 giây, 10 giây, 20 giây, 40 giây, rồi tối đa 60 giây. Các con số thực tế phải dựa trên SLA, rate limit, độ trễ và khả năng phục hồi của hệ thống đích.

### 5.3. Jitter

Nếu hàng nghìn message cùng retry sau 30 giây, chúng có thể tạo một đợt tải dồn (thundering herd). Jitter thêm yếu tố ngẫu nhiên vào thời gian chờ:

\[
d'_n=U(0,d_n)
\]

hoặc dùng full/equal/decorrelated jitter theo thư viện và nền tảng. Mục tiêu là phân tán các lần thử, giảm tải đồng thời.

### 5.4. Tôn trọng Retry-After và rate limit

Khi API đích trả HTTP 429 hoặc header Retry-After, consumer nên tuân thủ giá trị đó nếu contract quy định. Không cố retry nhanh hơn giới hạn. Có thể áp dụng token bucket, concurrency limit hoặc queue rate để kiểm soát lưu lượng.

### 5.5. Timeout và retry budget

Timeout của request phải nhỏ hơn hoặc phù hợp với timeout của tầng gọi phía trên, tránh nhiều tầng retry chồng nhau. Nếu API gateway, integration platform và consumer đều tự retry, số lần gọi thực tế có thể tăng theo cấp số nhân.

Nên xác định một tầng chịu trách nhiệm retry chính, các tầng khác trả lỗi rõ ràng. Retry budget có thể giới hạn số lần thử trong một khoảng thời gian hoặc tổng thời gian message ở trạng thái pending.

## 6. Idempotency và chống giao dịch trùng

### 6.1. Vì sao retry có thể tạo duplicate?

Giả sử ERP gửi yêu cầu tạo goods receipt tới WMS hoặc một hệ thống nhận thông điệp:

1. Consumer nhận request và tạo chứng từ thành công.
2. Response/ACK bị mất do mạng.
3. ERP không biết giao dịch đã hoàn tất, đánh dấu timeout.
4. ERP gửi lại request.
5. Consumer tạo chứng từ lần thứ hai nếu không có kiểm soát duplicate.

Đây là tình huống **unknown outcome**. Timeout không chứng minh thao tác thất bại.

### 6.2. Idempotent operation

Một thao tác idempotent bảo đảm thực hiện nhiều lần với cùng định danh/yêu cầu không làm thay đổi kết quả nghiệp vụ ngoài dự kiến. Cách triển khai phổ biến:

- Producer tạo idempotency key duy nhất cho một ý định nghiệp vụ.
- Consumer lưu key và kết quả xử lý.
- Khi nhận lại key đã xử lý, trả kết quả cũ hoặc trạng thái hiện tại, không tạo giao dịch mới.
- Nếu key giống nhưng payload khác, báo conflict thay vì âm thầm dùng kết quả cũ.

### 6.3. Thiết kế idempotency key

Key nên gắn với ý định nghiệp vụ ổn định, ví dụ:

~~~text
SourceSystem
  + LegalEntity
  + BusinessObjectType
  + SourceDocumentID
  + EventType
  + BusinessVersion
~~~

Không chỉ dùng timestamp hoặc random ID mới cho mỗi lần retry; làm vậy mỗi lần thử sẽ bị xem là một yêu cầu mới. Cần phân biệt một business event mới với việc gửi lại cùng event.

### 6.4. Inbox/deduplication store

Consumer có thể lưu:

- Idempotency key.
- Payload hash.
- First received timestamp.
- Processing status.
- Target transaction ID.
- Response/result reference.
- Last updated timestamp.

Việc ghi inbox/dedup key và tạo transaction cần có ranh giới nhất quán (transactional boundary) hoặc cơ chế khôi phục tương đương. Nếu lưu key trước nhưng tạo chứng từ thất bại, phải có trạng thái để retry tiếp; nếu tạo chứng từ trước nhưng không lưu key, retry có thể tạo duplicate.

### 6.5. Exactly-once cần được diễn giải cẩn thận

Trong hệ thống phân tán, không nên hứa “exactly once” chỉ vì broker có tính năng dedup hoặc consumer có ACK. Thực tế thường là at-least-once delivery kết hợp idempotent processing và reconciliation để đạt hiệu quả nghiệp vụ như xử lý một lần.

Phải xác định rõ:

- Message có thể được giao lại bao nhiêu lần?
- Consumer deduplicate theo key nào và lưu bao lâu?
- Business transaction và inbox record được commit thế nào?
- Khi kết quả không rõ, tra cứu trạng thái ở đâu?
- Có cách đối soát độc lập để phát hiện giao dịch thiếu/trùng không?

## 7. Retry queue, error queue và dead-letter queue

### 7.1. Phân biệt các queue

| Thành phần | Mục đích | Trạng thái thông điệp |
|---|---|---|
| **Main/processing queue** | Nhận message mới để xử lý | Chưa xử lý hoặc đang xử lý |
| **Retry queue** | Chờ tới thời điểm được phép thử lại | Lỗi transient, còn retry budget |
| **Error queue** | Lưu lỗi cần phân loại/điều tra | Có thể cần sửa dữ liệu hoặc cấu hình |
| **Dead-letter queue (DLQ)** | Cách ly message hết retry hoặc không thể xử lý tự động | Không tự quay lại main queue |
| **Manual review queue** | Chờ người có thẩm quyền xem xét | Có owner, trạng thái và SLA xử lý |
| **Success/audit store** | Lưu kết quả xử lý và truy vết | Đã xử lý, có target reference |

Một nền tảng có thể chỉ cung cấp một DLQ; khi đó metadata/error category và workflow phải phân biệt các nhóm công việc. Không cần tạo quá nhiều queue nếu chúng không có owner và quy trình rõ.

### 7.2. Luồng xử lý tổng quát

~~~mermaid
flowchart TD
    A[Producer publish message] --> B[Main queue / consumer]
    B --> C[Validate and process]
    C --> D{Result}
    D -->|Success| E[Commit business result and ACK]
    D -->|Transient failure| F{Retry budget còn?}
    F -->|Có| G[Retry queue with backoff and jitter]
    G --> B
    F -->|Không| H[DLQ / error queue]
    D -->|Data or business error| H
    D -->|Unknown outcome| I[Reconcile target status]
    I -->|Đã xử lý| E
    I -->|Chưa xử lý và an toàn| G
    I -->|Không xác định| H
    H --> J[Manual triage and ownership]
    J --> K[Repair / approve / close]
    K --> L{Replay approved?}
    L -->|Có| M[Replay with original idempotency key]
    M --> B
    L -->|Không| N[Close with reason and evidence]
~~~

### 7.3. Retry queue

Retry queue nên quản lý:

- Message ID và idempotency key.
- Attempt count và retry schedule.
- First failure/last failure.
- Error category/code.
- Next retry time.
- Expiry/deadline.
- Correlation ID và owner.

Không giữ consumer lock trong lúc chờ backoff dài nếu nền tảng có delayed queue hoặc scheduled retry. Cần bảo đảm message không bị ACK mất trước khi được lưu bền vững vào retry queue.

### 7.4. DLQ

DLQ là vùng cách ly, không phải thùng chứa bị quên. Mỗi message trong DLQ cần:

- Lý do chuyển vào DLQ.
- Lần thử cuối và lỗi cuối.
- Payload reference/hash.
- Business key và target reference nếu đã có.
- Owner xử lý, thời hạn và mức ưu tiên.
- Trạng thái: New, Investigating, Waiting for Data, Ready to Replay, Replayed, Closed.

DLQ cần dashboard, alert và quy trình review định kỳ. Message critical không được nằm ở DLQ mà không có owner.

### 7.5. Poison message

Poison message là thông điệp liên tục làm consumer lỗi hoặc không thể xử lý, ví dụ payload hỏng, schema không tương thích hoặc một dữ liệu gây exception không được bắt. Nếu message luôn được đưa về đầu queue, nó có thể chặn các message khác.

Giải pháp:

- Có max delivery count/attempt count.
- Cách ly message sau ngưỡng.
- Ghi exception và payload reference.
- Không để một message lỗi chặn toàn bộ partition/queue nếu không cần bảo toàn thứ tự.
- Sửa schema/consumer hoặc dữ liệu, sau đó replay có kiểm soát.

Không xóa poison message mà không lưu bằng chứng và quyết định.

## 8. Quy trình xử lý thủ công

### 8.1. Manual handling không phải sửa trực tiếp message tùy ý

Khi message vào DLQ, người xử lý cần xác định nguyên nhân gốc và chọn hành động có kiểm soát:

- Chờ dịch vụ phục hồi rồi replay.
- Sửa master/reference data ở nguồn chuẩn, sau đó replay.
- Sửa payload bằng quy trình được phê duyệt nếu lỗi nằm ở dữ liệu và nguồn không thể phát lại.
- Chuyển sang xử lý nghiệp vụ khác theo quyết định owner.
- Đóng message nếu giao dịch không còn cần thiết hoặc bị từ chối hợp lệ.

Không chỉnh trực tiếp payload trong broker console rồi bấm replay mà không lưu giá trị cũ/mới, người sửa, lý do và phê duyệt. Với dữ liệu tài chính hoặc chứng từ ERP, việc sửa phải tuân theo nguồn chuẩn và audit.

### 8.2. Các bước triage

1. **Nhận việc:** gán DLQ message cho queue/owner phù hợp.
2. **Xác minh định danh:** kiểm tra message ID, correlation ID, business key, source system và idempotency key.
3. **Kiểm tra trạng thái đích:** xác định transaction đã tạo, đã post, bị từ chối hay chưa nhận.
4. **Phân loại lỗi:** transient, schema, reference, business, security, configuration hoặc unknown.
5. **Đánh giá tác động:** xác định chứng từ, tài khoản, tồn kho, khách hàng/nhà cung cấp và các message liên quan.
6. **Chọn hành động:** retry, sửa dữ liệu, reprocess, compensation hoặc close.
7. **Phê duyệt:** lấy xác nhận từ business owner/control khi có tác động nghiệp vụ.
8. **Thực hiện:** replay bằng idempotency key và payload/version đã xác định.
9. **Đối soát:** kiểm tra target transaction ID, trạng thái, số tiền/số lượng và downstream effects.
10. **Đóng:** lưu evidence, người thực hiện/kiểm tra và cập nhật runbook nếu cần.

### 8.3. Trạng thái xử lý thủ công

| Status | Ý nghĩa | Chuyển tiếp được phép |
|---|---|---|
| New | Vừa vào DLQ | Assigned / Investigating |
| Assigned | Đã có owner | Investigating |
| Investigating | Đang xác định nguyên nhân | Waiting for Source / Waiting for Approval / Ready to Replay / Closed |
| Waiting for Source | Chờ master/reference/payload nguồn | Investigating |
| Waiting for Approval | Chờ business/control approval | Ready to Replay / Closed |
| Ready to Replay | Đã sửa và có phê duyệt cần thiết | Replaying |
| Replaying | Đang chạy lại | Replayed / Failed Again |
| Failed Again | Replay lại vẫn lỗi | Investigating / Closed |
| Replayed | Đã xử lý và đối soát đạt | Closed |
| Closed | Đã hoàn tất, có lý do và evidence | Không mở lại nếu không có quy trình riêng |

Không cho phép chuyển thẳng New → Replayed với message có tác động tài chính nếu chưa xác minh trạng thái đích và quyền phê duyệt.

### 8.4. Manual replay record

Một replay record cần có:

| Trường | Nội dung |
|---|---|
| Replay ID | Mã lần replay |
| Original Message ID | Message gốc |
| Original Idempotency Key | Giữ nguyên key của cùng ý định nghiệp vụ |
| Payload version/hash | Payload và phiên bản đã xác định |
| Error/Root cause | Lỗi cuối và nguyên nhân |
| Correction reference | Ticket/master data/change ID nếu có |
| Target status before replay | Trạng thái đã tra cứu ở đích |
| Approval | Người duyệt và thời điểm |
| Replay by/time | Người thực hiện và thời điểm |
| Target transaction ID | ID đích sau xử lý |
| Reconciliation result | Kết quả đối chiếu |
| Final status | Replayed/Closed/Failed Again |

## 9. Sửa dữ liệu và replay an toàn

### 9.1. Sửa ở nguồn chuẩn

Nếu lỗi do mã supplier/customer/item không tồn tại, cần sửa hoặc tạo master data ở hệ thống được chỉ định là source of truth. Sau khi consumer nhận master record và xác nhận đã sẵn sàng, mới replay message giao dịch.

Không sửa target ID trong payload thành một mã gần giống để vượt lỗi. Điều đó có thể ghi giao dịch vào sai pháp nhân, đối tác hoặc tài khoản.

### 9.2. Khi payload cần hiệu chỉnh

Nếu cần sửa payload, phải:

- Giữ bản gốc immutable hoặc lưu reference/hash.
- Ghi rõ trường nào thay đổi, giá trị trước/sau và lý do.
- Liên kết correction ticket và phê duyệt.
- Tạo payload version/correction envelope mới.
- Giữ business key và idempotency semantics đúng với cùng giao dịch.
- Xác minh target chưa xử lý hoặc xác định cách điều chỉnh nếu đã xử lý.
- Chạy validation và test trước khi replay.

Không thay đổi payload rồi tái sử dụng cùng key nếu consumer sẽ hiểu đây là cùng nội dung đã xử lý và trả kết quả cũ. Cần quy định contract cho corrected replay: cùng business intent với payload hash mới, hoặc một amendment event mới có version/sequence riêng.

### 9.3. Phân biệt replay, resubmit và compensation

| Hành động | Ý nghĩa | Ví dụ |
|---|---|---|
| **Retry** | Tự động thử lại cùng thao tác/message sau lỗi tạm thời | Gọi lại API sau timeout |
| **Replay** | Đưa lại message đã cách ly vào luồng xử lý sau triage | Replay DLQ sau khi master data đã sẵn sàng |
| **Resubmit** | Nguồn tạo và gửi một submission mới theo contract | Người dùng sửa chứng từ rồi gửi phiên bản mới |
| **Compensation** | Tạo hành động nghiệp vụ bù/đảo cho giao dịch đã hoàn tất | Reverse receipt hoặc credit memo theo policy |

Không dùng replay để thay thế compensation. Nếu transaction đã post hoặc đã phát sinh tác động bên ngoài, gửi lại message không thể tự động đảo giao dịch trước.

### 9.4. Kiểm tra trạng thái trước khi replay

Với timeout không rõ kết quả:

1. Tra cứu bằng idempotency key/business key ở hệ thống đích.
2. Nếu giao dịch đã tồn tại và đúng, ghi nhận target transaction ID, đối soát rồi đóng message.
3. Nếu chưa tồn tại và contract cho phép retry an toàn, replay cùng key.
4. Nếu tồn tại nhưng sai nội dung/trạng thái, chuyển business owner quyết định điều chỉnh/compensation.
5. Nếu không xác định được trạng thái, không tạo giao dịch mới; tiếp tục điều tra.

## 10. Thứ tự thông điệp và xử lý đồng thời

### 10.1. Vì sao thứ tự quan trọng?

Một quy trình có thể phát các event:

1. SupplierCreated.
2. SupplierBankUpdated.
3. SupplierBlocked.

Nếu consumer nhận SupplierBlocked trước rồi event SupplierCreated cũ đến muộn, trạng thái có thể bị ghi đè thành Active nếu không có version/sequence control.

### 10.2. Cơ chế bảo toàn thứ tự

- Partition theo business key khi cần thứ tự trong một đối tượng.
- Gắn aggregate version/sequence number.
- Consumer từ chối hoặc cách ly event có version cũ hơn trạng thái đã xử lý.
- Với event thiếu version trước đó, chờ, retry hoặc lấy snapshot hiện tại từ source of truth.
- Không yêu cầu thứ tự toàn cục nếu chỉ cần thứ tự theo một business aggregate.

### 10.3. Khi một message lỗi chặn các message sau

Nếu các event của cùng một PO phải theo thứ tự, có thể cần giữ các event sau ở trạng thái pending cho tới khi event trước được giải quyết. Tuy nhiên, không để một poison message chặn toàn bộ queue hoặc partition không liên quan.

Thiết kế cần xác định:

- Ordering key.
- Phạm vi partition.
- Event nào có thể xử lý độc lập.
- Timeout chờ event trước.
- Cách xử lý gap hoặc version mismatch.
- Cách replay mà không đảo thứ tự.

### 10.4. Concurrent update và optimistic locking

Nếu hai hệ thống cùng cập nhật một master record, cần version/ETag hoặc cơ chế conflict resolution. Không để update đến sau ghi đè update mới hơn chỉ vì nó tới muộn. Khi có version conflict, chuyển owner hoặc lấy lại canonical state; không retry vô hạn cùng một payload cũ.

## 11. Giao dịch nhiều bước và transactional outbox

### 11.1. Vấn đề dual write

Một ứng dụng có thể vừa ghi dữ liệu ERP vào database vừa publish event ra broker. Nếu database commit thành công nhưng publish thất bại, hệ thống có dữ liệu mà không có event. Nếu publish thành công nhưng database rollback, consumer nhận event cho giao dịch không tồn tại.

Transactional outbox là một pattern: ghi business transaction và outbox event trong cùng transaction database; một publisher riêng đọc outbox và gửi message, đánh dấu trạng thái đã publish. Consumer vẫn phải idempotent vì publish có thể lặp.

~~~text
Business transaction
       |
       v
Database transaction
  - update business record
  - insert outbox event
       |
       v
      Commit
       |
       v
Outbox publisher -> Message broker -> Consumer inbox/dedup
                                      |
                                      v
                              Target transaction
~~~

### 11.2. Consumer inbox

Inbox pattern lưu message ID/idempotency key và kết quả consumer đã xử lý. Nó giúp phát hiện message giao lại, theo dõi trạng thái và tránh tạo transaction trùng. Inbox và business update cần có ranh giới commit nhất quán hoặc cơ chế recovery.

### 11.3. Saga và compensation

Một quy trình liên hệ thống có thể gồm nhiều bước không thể nằm trong một transaction phân tán duy nhất. Ví dụ:

- ERP tạo sales order.
- WMS giữ hàng.
- Carrier nhận lệnh giao.
- ERP phát hành invoice.

Nếu một bước thất bại sau khi bước trước đã hoàn tất, cần xác định có thể retry, chờ hay phải compensation. Compensation là nghiệp vụ bù trừ được thiết kế rõ; không phải xóa dấu vết hoặc giả định rollback toàn bộ như database transaction.

### 11.4. Trạng thái nghiệp vụ trung gian

Nên dùng trạng thái như Pending Integration, Awaiting WMS Confirmation, Partially Completed, Failed/Needs Review hoặc Compensating. Không hiển thị giao dịch là Completed ngay khi chỉ publish thành công; publish/ACK không chứng minh downstream đã hoàn tất nghiệp vụ.

## 12. Tình huống ERP: P2P, O2C và master data

### 12.1. P2P: gửi PO sang WMS/nhà cung cấp

Khi ERP phát hành PO và gửi sang hệ thống nhận:

1. ERP commit PO và outbox event.
2. Integration publisher gửi event PurchaseOrderReleased.
3. WMS hoặc supplier portal xác nhận nhận message.
4. Nếu timeout, consumer tra cứu theo idempotency key/PO version trước khi tạo lại.
5. Nếu WMS chưa có PO, retry theo policy.
6. Nếu WMS từ chối vì warehouse/item không hợp lệ, chuyển error queue và giao Warehouse/Procurement Owner.
7. Sau khi sửa master data/mapping, replay đúng PO version.
8. Đối chiếu PO number, line, quantity, UoM, warehouse, delivery date và target reference.

Không replay một PO version cũ nếu PO đã được sửa và phát hành version mới. Consumer phải kiểm tra document version hoặc event sequence để không ghi đè trạng thái mới.

### 12.2. O2C: gửi shipment/receipt và cập nhật ERP

WMS gửi GoodsIssue/ShipmentConfirmed về ERP. Nếu ERP timeout sau khi post goods issue:

- WMS không được tạo shipment mới chỉ vì không nhận ACK.
- Gửi lại cùng event ID/idempotency key hoặc truy vấn trạng thái ERP.
- ERP kiểm tra shipment ID, delivery ID và event version.
- Nếu goods issue đã post, trả lại target material document/reference cũ.
- Nếu chưa post, xử lý lại theo trạng thái delivery hiện tại.
- Nếu shipment đã thay đổi hoặc bị hủy, cần event correction/cancellation riêng, không sửa payload cũ một cách âm thầm.

### 12.3. Master data: supplier/customer/item

Khi ERP publish SupplierBlocked hoặc ItemChanged:

- Dùng global/local ID và version của master record.
- Consumer từ chối event cũ hơn version đã áp dụng.
- Nếu consumer chưa có master record, xử lý dependency hoặc lấy snapshot từ source of truth.
- Nếu update xung đột, không tự chọn một bên; đưa vào conflict queue.
- Khi replay, kiểm tra consumer đã nhận version mới và audit có đầy đủ.

### 12.4. Ngân hàng và thanh toán

Gửi payment instruction có rủi ro cao vì timeout có thể xảy ra sau khi ngân hàng đã nhận lệnh. Không gửi lệnh thanh toán mới với payment ID mới chỉ vì không nhận được response.

Quy trình phải:

- Dùng payment instruction ID/reference duy nhất theo contract.
- Tra cứu trạng thái với ngân hàng hoặc kênh xác nhận chính thức.
- Phân biệt Accepted, Pending, Rejected, Settled và Unknown.
- Retry chỉ theo quy tắc ngân hàng và trạng thái idempotency đã xác minh.
- Nếu đã thanh toán, không gửi lại; cập nhật ERP bằng bank statement/confirmation.
- Nếu không xác định, chuyển Treasury/Finance xử lý, không tự suy đoán.

### 12.5. Hóa đơn điện tử/Tax service

Khi gửi invoice lên dịch vụ hóa đơn:

- Giữ invoice ID, invoice version, tax identity và submission reference.
- Nếu dịch vụ trả lỗi schema, sửa dữ liệu nguồn hoặc mapping rồi tạo submission version theo contract.
- Nếu timeout, tra cứu trạng thái theo submission reference trước khi gửi lại để tránh phát hành trùng.
- Lưu acknowledgement, mã cơ quan/dịch vụ trả về, timestamp và payload hash.
- Nếu invoice đã phát hành, điều chỉnh theo quy trình hóa đơn hợp lệ; không replay create invoice để thay đổi nội dung đã phát hành.

## 13. Ví dụ chính sách retry theo loại tích hợp

Các con số dưới đây chỉ minh họa cách thiết kế; cần hiệu chỉnh theo SLA, contract và năng lực hệ thống.

| Luồng | Lỗi transient | Chính sách retry minh họa | Hết retry |
|---|---|---|---|
| ERP → WMS PO event | Timeout, 503, 429 | Tối đa 5 lần, backoff 5s/10s/20s/40s/60s có jitter | DLQ + Procurement/Integration Ops |
| WMS → ERP shipment | Timeout, lock conflict | Tối đa 4 lần; kiểm tra trạng thái ERP trước retry | Error queue + Warehouse/IT |
| ERP → Bank payment | Timeout/unknown response | Không gửi lại mù; query status trước, retry theo contract | Manual review Treasury |
| ERP → Tax/e-invoice | 429, 5xx, network | Theo Retry-After và submission reference; giới hạn theo SLA | DLQ + Tax/Finance |
| MDM → ERP master | Service unavailable | Retry có backoff; version-aware consumer | DLQ + Data Steward |

Không áp một retry policy cho tất cả luồng. Payment, invoice issuance, goods movement và master data có mức rủi ro và khả năng bù trừ khác nhau.

## 14. Quan sát vận hành (observability)

### 14.1. Correlation và tracing

Mỗi business transaction nên có correlation ID xuyên suốt:

- Source system và target system.
- Business object/key.
- Message ID và idempotency key.
- Event type/version.
- Parent/causation ID nếu có nhiều bước.
- Trace ID/span ID khi dùng distributed tracing.
- Run ID/batch ID nếu xử lý theo lô.

Correlation ID giúp tìm toàn bộ log của một giao dịch; message ID nhận diện một lần gửi; idempotency key nhận diện cùng một ý định nghiệp vụ. Không dùng ba khái niệm này thay thế nhau.

### 14.2. Metrics cần theo dõi

| Metric | Ý nghĩa |
|---|---|
| Messages published/consumed | Lưu lượng và chênh lệch producer/consumer |
| Processing success rate | Tỷ lệ xử lý thành công |
| Retry count/rate | Số lần và tỷ lệ retry |
| Retry age | Thời gian message nằm trong retry |
| DLQ depth | Số lượng message trong DLQ |
| Oldest message age | Tuổi message cũ nhất chưa xử lý |
| Processing latency | Thời gian từ publish tới business completion |
| Duplicate detected | Số lần phát hiện message/giao dịch trùng |
| Unknown outcome count | Số thao tác chưa xác định trạng thái đích |
| Error category distribution | Phân bố lỗi theo taxonomy |
| Replay success/failure | Kết quả xử lý thủ công |
| Reconciliation variance | Chênh lệch giữa source và target |

Không chỉ giám sát queue depth. Queue có thể ít message nhưng một message critical đã chờ nhiều giờ; oldest message age và business criticality thường quan trọng hơn số lượng đơn thuần.

### 14.3. Alert và ngưỡng

Thiết kế alert theo:

- DLQ xuất hiện message critical.
- Oldest message age vượt SLA.
- Retry rate tăng bất thường.
- 429/5xx vượt baseline.
- Consumer lag tăng liên tục.
- Payment/invoice/shipment có unknown outcome.
- Duplicate detected tăng.
- Reconciliation variance khác 0 ở control total hoặc key-level.
- Error queue không có owner hoặc quá hạn xử lý.

Ngưỡng số cụ thể cần đo baseline và được service owner phê duyệt. Tránh alert quá nhạy gây cảnh báo giả và khiến vận hành bỏ qua cảnh báo thật.

### 14.4. Dashboard theo business process

Dashboard nên hiển thị theo luồng:

- P2P: PO pending acknowledgement, GR mismatch, AP invoice error.
- O2C: shipment confirmation pending, invoice submission error, cash receipt mismatch.
- Inventory: movement retry, quantity mismatch, lot/serial validation error.
- Finance: posting failure, unknown payment, subledger/GL variance.
- Master data: event lag, version conflict, missing reference.

Nhóm vận hành cần biết lỗi ảnh hưởng chứng từ và nghiệp vụ nào, không chỉ biết tên queue kỹ thuật.

## 15. Bảo mật và kiểm soát dữ liệu trong error queue

Error queue và DLQ thường chứa payload thật hoặc tham chiếu đến dữ liệu khách hàng, nhà cung cấp, nhân sự và tài chính. Vì vậy:

- Hạn chế quyền xem payload theo role và scope.
- Mask bank details, personal data, token và thông tin xác thực.
- Không ghi secret hoặc payload nhạy cảm đầy đủ vào application log.
- Mã hóa queue, payload store và đường truyền.
- Ghi audit cho view, download, edit, replay, delete và purge.
- Dùng secure payload reference nếu message quá nhạy cảm.
- Thiết lập retention cho error/DLQ theo chính sách đã xác nhận.
- Có quy trình legal hold nếu thông điệp liên quan điều tra/tranh chấp.
- Xóa hoặc purge sau khi hết mục đích theo phê duyệt; giữ audit tối thiểu cần thiết.

Không cho mọi integration operator quyền replay mọi message. Replay payment, tax invoice, master bank detail hoặc journal cần quyền riêng và phê duyệt theo rủi ro.

### 15.1. Quyền theo hành động

| Hành động | Quyền tham khảo |
|---|---|
| View metadata | Integration Support theo scope |
| View sensitive payload | Data Owner/authorized specialist |
| Classify/assign | Integration Operations |
| Repair source data | Data Steward/Business Owner |
| Approve replay | Process Owner/Finance/Control theo luồng |
| Execute replay | Authorized Operator hoặc service account |
| Close with reason | Owner + reviewer theo chính sách |
| Purge | Records/Security/authorized admin sau retention approval |

Tách người phê duyệt với người thực hiện replay khi giao dịch có rủi ro tài chính hoặc pháp lý.

## 16. Runbook xử lý sự cố tích hợp

### 16.1. Khi phát hiện backlog hoặc DLQ tăng

1. Xác định luồng, consumer, queue/partition và thời điểm bắt đầu.
2. Đánh giá phạm vi: message count, oldest age, business object và mức criticality.
3. Kiểm tra sức khỏe hệ thống đích, rate limit, credential, certificate và schema.
4. Tạm dừng retry hoặc giảm concurrency nếu đang gây quá tải.
5. Phân loại lỗi theo taxonomy và xác định có unknown outcome không.
6. Kiểm tra giao dịch đích để phát hiện đã xử lý nhưng ACK bị mất.
7. Chọn sửa service/config, sửa source data, replay hoặc compensation.
8. Phê duyệt và replay theo batch nhỏ, theo dõi kết quả.
9. Đối soát source/target và xử lý message còn lỗi.
10. Ghi incident, root cause, timeline, quyết định và preventive action.

### 16.2. Khi hệ thống đích phục hồi

Không mở toàn bộ retry backlog cùng lúc nếu có thể gây quá tải. Cần:

- Kiểm tra capacity và rate limit đích.
- Replay message critical theo thứ tự/priority.
- Tăng concurrency dần theo quan sát.
- Theo dõi DLQ, duplicate, latency và error rate.
- Giữ các message chưa rõ kết quả ở manual review.
- Chỉ đóng incident khi business reconciliation đạt.

### 16.3. Điều kiện kết thúc sự cố

- Không còn backlog quá SLA hoặc đã có kế hoạch/owner rõ.
- Message critical đã được xử lý, từ chối hoặc đóng có quyết định.
- Không có duplicate business transaction.
- Source/target reconciliation đạt hoặc variance được chấp thuận theo quy trình.
- Người dùng nghiệp vụ xác nhận giao dịch tiếp tục đúng.
- Root cause, timeline, evidence và action items được ghi nhận.
- Alert, retry policy hoặc runbook được cập nhật nếu cần.

## 17. Circuit breaker, bulkhead và kiểm soát tải

### 17.1. Circuit breaker

Circuit breaker tạm ngừng gọi dịch vụ đích khi tỷ lệ lỗi vượt điều kiện đã định, nhằm tránh tiếp tục gửi request vào một dịch vụ đang không khỏe.

Ba trạng thái thường gặp:

- **Closed:** request được phép đi qua; theo dõi lỗi.
- **Open:** tạm chặn request mới và đưa message vào retry/delayed queue hoặc trả trạng thái có thể retry.
- **Half-open:** cho phép một số request thăm dò; nếu thành công thì đóng circuit, nếu thất bại thì mở lại.

Circuit breaker không thay thế retry. Retry quyết định thử lại một message; circuit breaker quyết định có nên gửi thêm request tới dependency đang lỗi hay không.

### 17.2. Bulkhead và concurrency limit

Bulkhead cô lập tài nguyên giữa các luồng để một tích hợp lỗi không chiếm hết thread, connection pool hoặc worker của luồng khác.

Ví dụ:

- Payment integration có worker pool riêng.
- WMS movement có giới hạn concurrency riêng.
- Master data event có queue/partition và quota riêng.
- DLQ replay chạy với tốc độ thấp hơn consumer bình thường.

Không để replay hàng chục nghìn message chiếm hết worker xử lý giao dịch mới. Cần quota, priority và rate limit theo business criticality.

### 17.3. Retry budget và circuit state

Khi circuit đang Open, không tăng attempt count liên tục cho mọi message nếu chưa thực sự gửi request. Có thể giữ message trong delayed queue, ghi trạng thái deferred và tính retry budget theo policy. Khi Half-open, chỉ một số message thử nghiệm được gửi để kiểm tra dịch vụ.

### 17.4. Giảm tải và backpressure

Khi producer tạo message nhanh hơn consumer xử lý:

- Giới hạn producer rate nếu nghiệp vụ cho phép.
- Tăng consumer capacity có kiểm soát.
- Ưu tiên message critical.
- Giảm concurrency khi đích báo throttling.
- Tách batch lớn thành đơn vị xử lý nhỏ.
- Dùng backpressure để tránh queue và storage tăng vô hạn.

Không xóa message cũ chỉ để giảm queue depth. Nếu cần loại bỏ hoặc coalesce event, phải có quy tắc nghiệp vụ, audit và bảo đảm trạng thái cuối vẫn chính xác.

## 18. Bộ kiểm thử retry, DLQ và manual replay

### 18.1. Test phân loại và retry

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| INT-RET-01 | Timeout kết nối tạm thời | Retry theo backoff/jitter và giới hạn |
| INT-RET-02 | HTTP 429 có Retry-After | Tôn trọng thời gian chờ và rate limit |
| INT-RET-03 | HTTP 503 nhiều lần | Retry, sau ngưỡng chuyển DLQ |
| INT-RET-04 | Payload thiếu required field | Không retry dày; error queue có mã lỗi |
| INT-RET-05 | Credential 401/403 | Không lặp vô hạn; cảnh báo owner bảo mật |
| INT-RET-06 | Timeout sau khi đích đã commit | Tra cứu trạng thái/idempotency trước khi gửi lại |
| INT-RET-07 | Nhiều message lỗi đồng thời | Jitter phân tán thời điểm retry |
| INT-RET-08 | Circuit breaker Open | Request bị defer; không tiếp tục gây tải đích |

### 18.2. Test idempotency và thứ tự

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| INT-IDM-01 | Cùng message được gửi hai lần | Chỉ một business transaction |
| INT-IDM-02 | Cùng key, payload hash khác | Conflict; không âm thầm bỏ qua thay đổi |
| INT-IDM-03 | ACK bị mất sau khi tạo chứng từ | Retry trả target transaction ID cũ |
| INT-IDM-04 | Hai event cùng business key nhưng version khác | Consumer áp dụng đúng version |
| INT-IDM-05 | Event version cũ đến muộn | Không ghi đè trạng thái mới |
| INT-IDM-06 | Consumer crash giữa xử lý và ghi inbox | Recovery không tạo duplicate |
| INT-ORD-01 | Event Block đến trước Create cũ | Trạng thái cuối không bị mở lại sai |

### 18.3. Test DLQ và manual handling

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| INT-DLQ-01 | Message vượt max attempts | Chuyển DLQ với attempt/error metadata |
| INT-DLQ-02 | Poison message lặp exception | Bị cách ly, không chặn queue không liên quan |
| INT-DLQ-03 | User không có quyền replay | Bị từ chối và audit |
| INT-DLQ-04 | Sửa master data rồi replay | Replay đúng key, consumer xử lý thành công |
| INT-DLQ-05 | Replay khi target đã xử lý | Đóng theo target result, không tạo lại |
| INT-DLQ-06 | Payload sửa nhưng không có approval | Không cho replay |
| INT-DLQ-07 | Replay thất bại lần nữa | Trở về Investigating/Failed Again, giữ lịch sử |
| INT-DLQ-08 | Đóng message | Bắt buộc reason, owner và evidence |

### 18.4. Test nghiệp vụ và reconciliation

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| INT-BIZ-01 | PO gửi WMS, timeout và retry | Một PO version ở WMS, đúng line/quantity |
| INT-BIZ-02 | Shipment confirmation bị gửi lặp | Một goods issue/target reference |
| INT-BIZ-03 | Payment response không rõ | Tra cứu trạng thái ngân hàng trước retry |
| INT-BIZ-04 | Tax invoice đã phát hành, response timeout | Không phát hành hóa đơn mới trùng |
| INT-BIZ-05 | Supplier block event đến consumer chậm | Cảnh báo lag và kiểm soát giao dịch trong SLA |
| INT-BIZ-06 | Reconciliation phát hiện thiếu message | Có exception, owner và hành động phục hồi |

### 18.5. Test bảo mật và vận hành

- Operator chỉ xem được payload trong scope được cấp.
- Search/log không làm lộ token, bank details hoặc personal data.
- Bulk replay cần approval và rate limit.
- Purge DLQ tuân thủ retention/legal hold.
- Alert phát hiện oldest message age và DLQ critical.
- Restore broker/inbox/outbox không làm mất idempotency state.
- Runbook có người trực, escalation và tiêu chí kết thúc incident.

## 19. Tình huống thực hành: PO gửi WMS bị timeout

> **Tình huống giả định:** ERP phát hành PO-00421 cho pháp nhân C01 và gửi sang WMS. WMS đã tạo inbound reference nhưng ACK bị mất. ERP đánh dấu timeout và retry. Lần retry thứ hai WMS báo duplicate. Sau đó, một event PO version cũ tiếp tục tới WMS khi PO đã được sửa ở ERP.

### 19.1. Dữ kiện và câu hỏi

| Mốc | Sự kiện |
|---|---|
| T0 | ERP phát hành PO-00421, version 3 |
| T1 | ERP publish message MSG-184 với idempotency key PO-00421/C01/RELEASE/v3 |
| T2 | WMS tạo inbound reference WMS-IN-992, nhưng ACK bị mất |
| T3 | ERP timeout và retry cùng message/key |
| T4 | WMS trả duplicate/idempotency hit |
| T5 | ERP nhận được target reference hoặc tra cứu trạng thái |
| T6 | Buyer sửa PO, phát hành version 4 |
| T7 | Event version 3 đến muộn sau event version 4 |

### 19.2. Cách xử lý đúng

1. Không tạo message/key mới chỉ để retry version 3.
2. WMS tra inbox/dedup store theo idempotency key và trả WMS-IN-992.
3. ERP cập nhật trạng thái tích hợp và đối soát PO number, line, quantity, warehouse và version.
4. Version 4 được phát hành như một business change event mới theo contract.
5. WMS kiểm tra aggregate version; nếu version 4 đã áp dụng thì event version 3 đến muộn không được ghi đè.
6. Nếu version 4 làm thay đổi inbound reference đã tạo, xử lý amendment/cancel theo quy trình nghiệp vụ được duyệt.
7. Lưu correlation ID, message IDs, idempotency key, target references và audit.

### 19.3. Các hành vi sai cần tránh

- Tạo idempotency key mới cho mỗi lần retry.
- Xóa WMS inbound reference rồi tạo lại mà không có quyết định.
- Đánh dấu ERP integration complete chỉ vì broker đã ACK publish.
- Replay version 3 sau khi version 4 đã có hiệu lực.
- Chỉ kiểm tra số lượng message, không kiểm tra số chứng từ WMS.

## 20. Bài tập thực hành

### Đề bài

Một luồng ERP → ngân hàng gửi payment instruction PAY-900. Client nhận timeout. Operator thấy không có response nên đề xuất gửi lại với payment ID mới. Cùng lúc, một luồng ERP → WMS có 200 message đang retry do HTTP 503; 12 message vào DLQ vì vượt số lần thử. Một trong 12 message có mã item không tồn tại.

1. Vì sao không nên gửi lại PAY-900 với payment ID mới ngay sau timeout?
2. Thiết kế các bước xác định trạng thái thanh toán trước khi retry.
3. Với 200 message WMS, cần áp dụng backoff, jitter, circuit breaker và rate limit thế nào?
4. Message có item không tồn tại nên được retry hay chuyển manual handling? Vì sao?
5. Nêu các thông tin cần có trước khi replay một message DLQ.
6. Nếu WMS đã tạo chứng từ nhưng ACK bị mất, làm sao bảo đảm không tạo duplicate?
7. Nêu tối thiểu năm metrics/alerts cần theo dõi trong incident.

### Gợi ý tự đối chiếu

1. Timeout không chứng minh ngân hàng chưa nhận lệnh; payment ID mới có thể tạo lệnh thanh toán thứ hai.
2. Tra cứu theo payment instruction reference/idempotency key qua kênh chính thức; phân biệt Accepted/Pending/Rejected/Settled/Unknown; nếu settled thì cập nhật ERP, nếu chưa nhận và contract cho phép thì retry cùng key; nếu unknown thì manual review Treasury.
3. Tạm giảm concurrency nếu đích đang quá tải; retry transient theo exponential backoff có jitter, tôn trọng Retry-After; mở circuit khi lỗi vượt ngưỡng; tăng tải dần khi half-open/healthy.
4. Chuyển error queue/manual handling vì thiếu master/reference data không tự hết. Data Steward xác minh/tạo item ở source of truth, sau đó replay.
5. Message ID, correlation ID, idempotency key, payload version/hash, error/root cause, target status, correction reference, approval, replay operator/time và reconciliation result.
6. WMS lưu idempotency key/inbox record và target transaction ID; khi nhận lại cùng key, trả kết quả cũ thay vì tạo chứng từ mới.
7. DLQ depth, oldest message age, retry rate, 503/429 rate, consumer lag, duplicate detected, unknown payment outcome, replay success/failure và reconciliation variance.

## 21. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Retry mọi loại lỗi | Tạo tải và lặp lỗi dữ liệu | Error taxonomy và retryability |
| Retry vô hạn | Queue backlog và hệ thống đích quá tải | Max attempts, retry budget, DLQ |
| Backoff không có jitter | Nhiều message retry đồng loạt | Jitter và rate control |
| Retry sau timeout mà không tra trạng thái | Tạo duplicate business transaction | Idempotency và reconciliation |
| Tạo key mới mỗi lần retry | Consumer coi là giao dịch mới | Giữ idempotency key theo business intent |
| ACK ngay khi chỉ publish | Người dùng tưởng downstream đã hoàn tất | Theo dõi business completion |
| Xóa DLQ để giảm backlog | Mất message và audit | Triage, owner và close reason |
| Sửa payload trực tiếp không lưu vết | Không truy vết được quyết định | Correction record, approval và payload version |
| Replay trước khi kiểm tra target | Tạo giao dịch trùng | Target status lookup |
| Không kiểm soát ordering | Event cũ ghi đè trạng thái mới | Version/sequence và ordering key |
| Dùng chung worker cho mọi luồng | Một tích hợp lỗi ảnh hưởng luồng khác | Bulkhead, quota và priority |
| Không có owner DLQ | Message bị bỏ quên | Assignment, SLA và escalation |
| Không đối soát sau replay | Có thể thành công kỹ thuật nhưng sai nghiệp vụ | Source/target reconciliation |

## 22. Checklist thiết kế và nghiệm thu

- [ ] Mỗi integration flow có error taxonomy và owner cho từng nhóm lỗi.
- [ ] Retry chỉ áp dụng cho lỗi transient hoặc trạng thái được xác định an toàn.
- [ ] Có max attempts, retry budget, timeout, backoff và jitter.
- [ ] Tôn trọng Retry-After, rate limit và concurrency của hệ thống đích.
- [ ] Có idempotency key ổn định theo business intent và deduplication ở consumer.
- [ ] Unknown outcome được tra cứu trước khi retry.
- [ ] Có retry queue, error queue/DLQ, poison-message handling và owner.
- [ ] DLQ lưu message metadata, payload reference/hash, lỗi cuối và thời gian.
- [ ] Manual handling có trạng thái, triage, correction, approval, replay và close evidence.
- [ ] Replay, resubmit và compensation được phân biệt.
- [ ] Payload correction giữ bản gốc, version, lý do và phê duyệt.
- [ ] Ordering key, sequence/version và concurrent update được kiểm soát.
- [ ] Outbox/inbox hoặc cơ chế tương đương xử lý dual-write và duplicate delivery.
- [ ] Circuit breaker, bulkhead, backpressure và rate control được thiết kế.
- [ ] Correlation ID, message ID, idempotency key và trace ID được phân biệt.
- [ ] Dashboard/alert theo dõi retry, DLQ, oldest age, latency, duplicate và reconciliation.
- [ ] Error queue/DLQ bảo vệ dữ liệu nhạy cảm, quyền replay và retention.
- [ ] Có runbook incident, escalation, service recovery và tiêu chí kết thúc.
- [ ] SIT/UAT có test transient/permanent, unknown outcome, duplicate, ordering, DLQ và manual replay.
- [ ] Reconciliation chứng minh business transaction được xử lý đúng một lần về mặt nghiệp vụ.

**Điểm cốt lõi:** Retry giúp phục hồi lỗi tạm thời; hàng đợi lỗi giúp cách ly thông điệp cần điều tra; quy trình thủ công giúp con người sửa đúng nguyên nhân và replay có kiểm soát. Ba cơ chế chỉ an toàn khi có idempotency, tra cứu trạng thái đích, phân quyền, audit và đối soát nghiệp vụ. Thành công của tích hợp được xác nhận bằng kết quả ở hệ thống đích và dữ liệu ERP đúng, không chỉ bằng việc message đã được gửi hoặc broker đã ACK.
