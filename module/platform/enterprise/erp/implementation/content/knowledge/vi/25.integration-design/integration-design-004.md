# Hợp đồng payload, khóa đối chiếu và quy tắc mapping

## 1. Vì sao tích hợp ERP cần hợp đồng dữ liệu rõ ràng?

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. ERP thường trao đổi dữ liệu với CRM, WMS, MES, e-commerce, ngân hàng, hóa đơn điện tử, HRIS, nền tảng dữ liệu và các ứng dụng của đối tác. Mỗi hệ thống có cấu trúc, mã định danh, cách biểu diễn trạng thái và nhịp xử lý riêng.

Nếu hai bên chỉ thống nhất “gửi JSON” hoặc “gửi file CSV” mà chưa thống nhất ý nghĩa từng trường, khóa nhận diện, quy tắc mapping và cách xử lý lỗi, tích hợp có thể chạy thành công về kỹ thuật nhưng vẫn tạo dữ liệu sai. Ví dụ:

- Một đơn hàng được gửi lại sau timeout và ERP tạo hai đơn giống nhau.
- Mã khách hàng nguồn bị dùng làm mã khách hàng đích dù hai hệ thống có quy tắc cấp mã khác nhau.
- Giá trị 0, chuỗi rỗng và null bị hiểu giống nhau, khiến dữ liệu cũ bị xóa hoặc bị ghi đè.
- Một sự kiện cập nhật đến muộn ghi đè trạng thái mới hơn.
- Mã kho được ánh xạ đúng tên nhưng sai pháp nhân hoặc loại tồn.
- Hệ thống gửi nhận được HTTP 200 nhưng nghiệp vụ phía đích chưa hoàn tất.
- Khi đối soát, hai bên không thể xác định bản ghi nào ở nguồn tương ứng với bản ghi nào ở đích.

**Hợp đồng tích hợp (integration contract)** là thỏa thuận có kiểm soát giữa bên cung cấp và bên tiêu thụ dữ liệu về cấu trúc, ý nghĩa, định danh, quy tắc xử lý, giao thức, bảo mật, phiên bản, lỗi, thời gian đáp ứng và trách nhiệm vận hành. **Payload** là phần dữ liệu được truyền trong một thông điệp hoặc request. **Mapping** là quy tắc chuyển đổi dữ liệu từ mô hình nguồn sang mô hình đích.

Một hợp đồng tốt phải giúp hai bên trả lời được:

1. Ai gửi, ai nhận và sự kiện/giao dịch nào đang được trao đổi?
2. Mỗi trường có ý nghĩa gì, kiểu dữ liệu nào, bắt buộc hay tùy chọn?
3. Khóa nào dùng để nhận diện đối tượng, khóa nào dùng để truy vết thông điệp?
4. Khi mã nguồn khác mã đích, mapping được tra cứu và quản lý ra sao?
5. Nếu gửi lặp, sai thứ tự, thiếu trường hoặc hệ thống đích lỗi, hai bên xử lý thế nào?
6. Làm sao chứng minh dữ liệu đã được nhận, xử lý đúng và đối soát được?

**Nguyên tắc:** Hợp đồng phải mô tả cả cấu trúc lẫn ngữ nghĩa và hành vi khi có lỗi. Không dùng một mã định danh cho mọi mục đích; không coi việc gửi thành công là hoàn tất nghiệp vụ; mọi mapping quan trọng phải có owner, phiên bản và bằng chứng kiểm thử.

## 2. Các thành phần của một hợp đồng tích hợp

Một integration contract nên bao gồm các nhóm thông tin sau:

| Thành phần | Nội dung cần thống nhất |
|---|---|
| **Business purpose** | Mục đích, quy trình, sự kiện hoặc giao dịch được hỗ trợ. |
| **Producer/consumer** | Hệ thống gửi, hệ thống nhận, owner nghiệp vụ và đầu mối kỹ thuật. |
| **Interaction pattern** | API đồng bộ, event bất đồng bộ, message queue, batch file, CDC hoặc cơ chế khác. |
| **Payload schema** | Cấu trúc envelope/body, trường, kiểu, độ dài, required/optional, enum và ràng buộc. |
| **Business semantics** | Định nghĩa trường, đơn vị, tiền tệ, trạng thái, thời điểm và quy tắc nghiệp vụ. |
| **Identifiers/keys** | Source key, target key, global ID, business key, message ID, correlation ID và idempotency key. |
| **Mapping/transformation** | Crosswalk, công thức, điều kiện, default, null handling và quy tắc ngoại lệ. |
| **Validation** | Kiểm tra schema, tham chiếu, nghiệp vụ, quyền và tính nhất quán. |
| **Delivery/reliability** | ACK, retry, timeout, thứ tự, duplicate, replay và xử lý lỗi. |
| **Security** | Xác thực, phân quyền, mã hóa, phân loại dữ liệu và lưu log. |
| **Versioning/compatibility** | Phiên bản schema/API, quy tắc thay đổi và thời gian hỗ trợ. |
| **Operations/SLA** | Throughput, latency, availability, monitoring, escalation và hỗ trợ. |
| **Reconciliation** | Cách đối chiếu số lượng, trạng thái, giá trị và khóa hai phía. |
| **Acceptance/evidence** | Test cases, kết quả SIT/UAT, owner sign-off và tài liệu bàn giao. |

Không nhất thiết mỗi hợp đồng phải là một tài liệu dài riêng. Có thể dùng OpenAPI cho API, AsyncAPI hoặc schema registry cho event/message, đặc tả file cho batch và một business mapping specification dùng chung. Tuy nhiên, phải có một nơi quản lý chính thức để người gửi, người nhận và đội vận hành tra cứu cùng một phiên bản.

## 3. Chọn kiểu trao đổi và ranh giới giao dịch

### 3.1. API đồng bộ (request-response)

Bên gọi gửi yêu cầu và chờ phản hồi trong cùng phiên tương tác. Phù hợp khi cần xác nhận nhanh, ví dụ:

- Tra cứu trạng thái đơn hàng.
- Kiểm tra khách hàng hoặc hạn mức trước khi tiếp tục thao tác.
- Tạo một đối tượng và nhận mã đích nếu thời gian xử lý ngắn.

Hợp đồng cần quy định timeout, mã phản hồi, cấu trúc lỗi, retry an toàn và điều kiện phản hồi chỉ xác nhận đã tiếp nhận hay đã hoàn tất nghiệp vụ. Không giữ request mở quá lâu cho một tác vụ xử lý nền.

### 3.2. Event/message bất đồng bộ

Bên gửi phát thông điệp vào broker hoặc endpoint tiếp nhận; bên nhận xử lý sau và có thể phản hồi qua event/status riêng. Phù hợp với:

- Đơn bán đã xác nhận cần chuyển sang WMS.
- Hàng đã nhập kho cần cập nhật trạng thái ERP.
- Hóa đơn điện tử được phát hành hoặc bị từ chối.
- Thay đổi master data cần phân phối đến nhiều hệ thống.

Hợp đồng cần quy định ACK có nghĩa là broker đã nhận, consumer đã nhận hay nghiệp vụ đã hoàn tất; thời gian xử lý; thứ tự; retry; dead-letter; replay và cách tra cứu trạng thái.

### 3.3. Batch file

Trao đổi theo lô qua tệp CSV, XML, JSON, Excel theo mẫu được kiểm soát hoặc định dạng chuyên dụng. Phù hợp với dữ liệu lớn, đối tác chỉ hỗ trợ file hoặc quy trình chạy theo lịch.

Hợp đồng cần nêu schema, encoding, delimiter, header, decimal/date format, tên file, checksum, mã lô, số dòng, control totals, quy tắc file rỗng, file đến muộn, file trùng và xác nhận xử lý.

### 3.4. CDC và đồng bộ thay đổi

Change Data Capture ghi nhận thay đổi từ log hoặc cơ chế của hệ thống nguồn. Cần quy định checkpoint, thứ tự, delete/tombstone, snapshot ban đầu, replay, schema evolution và cách khôi phục khi mất checkpoint. CDC truyền thay đổi kỹ thuật; consumer vẫn phải hiểu ý nghĩa nghiệp vụ và xử lý quan hệ phụ thuộc.

### 3.5. Chọn mẫu trao đổi theo nhu cầu

| Nhu cầu | Kiểu trao đổi có thể phù hợp | Điểm quyết định |
|---|---|---|
| Người dùng cần kết quả ngay | API đồng bộ | Latency, timeout, khả năng xử lý nhanh và tính sẵn sàng. |
| Một giao dịch cần được xử lý nền | Event/message | ACK, retry, idempotency và trạng thái cuối. |
| Khối lượng lớn theo lịch | Batch | Snapshot, file integrity, control totals và cửa sổ xử lý. |
| Đồng bộ thay đổi liên tục | CDC/event | Ordering, checkpoint, replay và xử lý thay đổi/xóa. |
| Tra cứu dữ liệu không tạo giao dịch | API/query hoặc read model | Quyền đọc, freshness và tải hệ thống. |

Không chọn event chỉ vì kiến trúc đang có message broker, cũng không chọn API đồng bộ cho một quy trình cần xử lý hàng giờ. Kiểu trao đổi phải phản ánh SLA và ranh giới nghiệp vụ.

## 4. Thiết kế cấu trúc payload

### 4.1. Tách envelope và business payload

**Envelope** chứa thông tin điều khiển để định tuyến, truy vết, xác định phiên bản và xử lý thông điệp. **Business payload** chứa dữ liệu nghiệp vụ của đối tượng hoặc sự kiện.

Ví dụ envelope khái niệm:

~~~~json
{
  "messageId": "MSG-20261001-000045",
  "eventId": "EVT-20261001-000045",
  "eventType": "purchase-order.created",
  "schemaVersion": "1.0",
  "producer": "ERP",
  "consumer": "WMS",
  "occurredAt": "2026-10-01T09:15:00+07:00",
  "sentAt": "2026-10-01T09:15:02+07:00",
  "correlationId": "COR-PO-100045",
  "causationId": null,
  "idempotencyKey": "ERP:PO:1000:4500001234",
  "payload": {
    "purchaseOrder": {}
  }
}
~~~~

Các giá trị ID trên chỉ là ví dụ. Hợp đồng thực tế cần quy định namespace, độ dài, ký tự hợp lệ, tính duy nhất và nơi tạo từng ID.

### 4.2. Ý nghĩa các trường envelope

| Trường | Mục đích | Quy tắc cần xác định |
|---|---|---|
| messageId | Định danh lần truyền/thông điệp. | Duy nhất theo producer hoặc phạm vi được thỏa thuận; dùng truy vết và phát hiện lặp. |
| eventId | Định danh sự kiện nghiệp vụ. | Không đổi khi cùng một sự kiện được phát lại; có thể khác messageId nếu đóng gói lại. |
| eventType | Tên loại sự kiện hoặc hành động. | Có quy tắc đặt tên và định nghĩa rõ thời điểm phát sinh. |
| schemaVersion | Phiên bản cấu trúc/contract. | Consumer biết schema nào cần áp dụng. |
| producer/consumer | Hệ thống gửi/nhận. | Dùng mã hệ thống đã đăng ký, không dựa vào tên hiển thị tự do. |
| occurredAt | Thời điểm nghiệp vụ xảy ra ở nguồn. | Có timezone/offset hoặc quy tắc UTC rõ ràng. |
| sentAt | Thời điểm thông điệp được gửi. | Hỗ trợ đo độ trễ và phân tích queue. |
| correlationId | Liên kết nhiều thông điệp trong cùng một quy trình. | Giữ nguyên xuyên suốt các bước liên quan. |
| causationId | Tham chiếu thông điệp/sự kiện gây ra sự kiện hiện tại. | Hỗ trợ truy vết chuỗi nguyên nhân. |
| idempotencyKey | Nhận diện cùng một yêu cầu nghiệp vụ khi gửi lặp. | Phải ổn định trong các lần retry của cùng thao tác. |

Không đồng nhất messageId, eventId, correlationId và idempotencyKey. Một message có thể được gửi lại với cùng idempotency key; nhiều message khác nhau có thể thuộc cùng correlation; một sự kiện có thể được đóng gói trong nhiều message khi replay hoặc chuyển tiếp.

### 4.3. Thiết kế business payload

Payload nghiệp vụ nên:

- Dùng tên trường rõ nghĩa, nhất quán và có định nghĩa.
- Nhóm dữ liệu theo đối tượng, tránh lặp lại thông tin không cần thiết.
- Dùng kiểu dữ liệu phù hợp, không gửi mọi giá trị dưới dạng chuỗi.
- Có khóa tham chiếu rõ ràng đến đối tượng liên quan.
- Biểu diễn số tiền, tiền tệ, số lượng và đơn vị một cách tường minh.
- Có ngày nghiệp vụ, thời điểm hiệu lực và trạng thái khi cần.
- Phân biệt trường vắng mặt, null, chuỗi rỗng và giá trị mặc định.
- Tránh đưa dữ liệu nhạy cảm không cần thiết vào payload.

Ví dụ business payload cho một đơn mua:

~~~~json
{
  "purchaseOrder": {
    "sourceDocumentId": "4500001234",
    "companyCode": "1000",
    "supplier": {
      "sourceSystem": "ERP",
      "sourceId": "SUP-0088",
      "globalId": "G-SUP-00088"
    },
    "documentDate": "2026-10-01",
    "currency": "VND",
    "status": "RELEASED",
    "items": [
      {
        "sourceLineId": "00010",
        "material": {
          "sourceId": "MAT-220"
        },
        "quantity": 8,
        "unit": "BOX",
        "netPrice": 180000,
        "priceUnit": 1,
        "plant": "P100",
        "storageLocation": "RM01"
      }
    ]
  }
}
~~~~

Ví dụ minh họa này chưa phải schema sản phẩm cụ thể. Contract cần xác định netPrice là giá trước hay sau thuế, giá theo một priceUnit hay theo một đơn vị, cách biểu diễn decimal, số tiền có bao gồm phí/chiết khấu không, và liệu status có phải trạng thái phát hành hay trạng thái xử lý WMS.

### 4.4. Định nghĩa trường và kiểu dữ liệu

Mỗi trường trong schema nên có:

- Tên kỹ thuật và tên nghiệp vụ.
- Định nghĩa và ví dụ.
- Kiểu, độ dài, precision/scale.
- Required, optional, nullable và default.
- Enum/code list hoặc pattern.
- Đơn vị, tiền tệ, timezone và độ chính xác nếu liên quan.
- Nguồn sở hữu và bên được phép cập nhật.
- Quy tắc validation và lỗi khi không đạt.
- Mức phân loại dữ liệu và quyền truy cập.

JSON Schema, OpenAPI Schema, XML Schema hoặc schema registry có thể diễn đạt nhiều ràng buộc kỹ thuật. Tuy nhiên, các quy tắc nghiệp vụ như “ngày giao không trước ngày đặt” hoặc “kho phải thuộc plant” vẫn cần mô tả và kiểm thử riêng.

## 5. Quy tắc biểu diễn giá trị, thời gian và trạng thái

### 5.1. Null, thiếu trường và giá trị rỗng

Ba trường hợp sau có thể mang ý nghĩa khác nhau:

| Biểu diễn | Ý nghĩa có thể có | Hợp đồng phải quy định |
|---|---|---|
| Không có trường | Không gửi thuộc tính; có thể hiểu là không thay đổi trong PATCH. | Consumer giữ giá trị hiện tại hay dùng default? |
| Trường có giá trị null | Giá trị không biết, không áp dụng hoặc yêu cầu xóa tùy contract. | Null có được phép và có nghĩa gì? |
| Chuỗi rỗng | Chuỗi có độ dài 0. | Có hợp lệ không, có được chuẩn hóa thành null không? |

Không coi các trường hợp này tương đương. Với API cập nhật một phần, trường bị bỏ qua thường có nghĩa “giữ nguyên”; null có thể mang nghĩa “xóa giá trị” nếu contract quy định. Với batch full snapshot, trường vắng mặt có thể là lỗi schema.

### 5.2. Số lượng và tiền tệ

Số lượng cần đi kèm đơn vị. Số tiền cần đi kèm currency code và quy tắc decimal. Tránh dùng dấu phân cách theo locale trong payload máy đọc.

Ví dụ:

~~~~json
{
  "quantity": 12.5,
  "unit": "KG",
  "amount": 32400000,
  "currency": "VND"
}
~~~~

Hợp đồng phải nói rõ amount là số tiền tổng, giá đơn vị, số tiền trước/sau thuế hay số tiền đã quy đổi. Với số lớn hoặc yêu cầu độ chính xác tài chính cao, cân nhắc biểu diễn số tiền bằng decimal string hoặc kiểu decimal được hỗ trợ, tránh sai số dấu phẩy động nhị phân. Cách biểu diễn phải thống nhất giữa hai bên.

### 5.3. Ngày và thời gian

Phân biệt:

- **Date:** ngày nghiệp vụ không gắn giờ, ví dụ ngày chứng từ hoặc ngày đến hạn.
- **Local date-time:** giờ địa phương có ý nghĩa theo múi giờ cụ thể.
- **Timestamp:** thời điểm tuyệt đối, nên có timezone/offset hoặc quy ước UTC.
- **Effective date/time:** thời điểm giá trị hoặc mapping bắt đầu có hiệu lực.

Không tự chuyển ngày nghiệp vụ thành UTC rồi làm lệch ngày. Ví dụ ngày hạch toán 01/10/2026 phải được giữ là ngày kế toán theo lịch của pháp nhân; thời điểm event phát ra có thể là timestamp kèm +07:00 hoặc UTC.

### 5.4. Trạng thái và enum

Trạng thái phải có business definition, không chỉ mã và nhãn:

| Thuộc tính | Nội dung |
|---|---|
| Code | Mã ổn định được truyền. |
| Meaning | Ý nghĩa nghiệp vụ và điều kiện vào trạng thái. |
| Allowed transition | Trạng thái nào có thể chuyển đến trạng thái nào. |
| Terminal/non-terminal | Trạng thái kết thúc hay còn xử lý tiếp. |
| Owner | Hệ thống nào có quyền quyết định trạng thái. |
| Effective time | Thời điểm trạng thái có hiệu lực. |
| Unknown handling | Consumer xử lý mã mới/không nhận diện ra sao. |

Không dùng một trường status để trộn trạng thái phê duyệt, giao hàng, hóa đơn và thanh toán nếu các chiều đó có vòng đời riêng. Có thể cần các trường riêng như approvalStatus, fulfillmentStatus, invoiceStatus và paymentStatus.

## 6. Thiết kế khóa đối chiếu và định danh

Khóa là nền tảng để liên kết bản ghi giữa các hệ thống. Cần phân biệt khóa nhận diện đối tượng, khóa nghiệp vụ, khóa kỹ thuật và khóa thông điệp.

### 6.1. Các loại khóa thường dùng

| Loại khóa | Mục đích | Ví dụ |
|---|---|---|
| **Source key** | Định danh bản ghi trong hệ thống nguồn. | ERP cũ có CUST-0091. |
| **Target key** | Định danh bản ghi trong hệ thống đích. | ERP mới có BP-000781. |
| **Global ID/canonical ID** | Định danh thống nhất nếu tổ chức có cơ chế ID dùng chung. | G-CUST-00123. |
| **Business/natural key** | Khóa có ý nghĩa nghiệp vụ, có thể ghép từ nhiều thuộc tính. | Company code + fiscal year + document number. |
| **Surrogate key** | Khóa kỹ thuật do hệ thống sinh, không mang ý nghĩa nghiệp vụ. | UUID hoặc sequence nội bộ. |
| **External reference** | Lưu khóa của hệ thống đối tác để truy ngược. | externalOrderId. |
| **Message ID** | Định danh thông điệp. | MSG-... |
| **Correlation ID** | Liên kết nhiều message trong một quy trình. | COR-PO-... |
| **Idempotency key** | Phát hiện cùng một yêu cầu được gửi lại. | ERP:PO:1000:4500001234. |

Không dùng số thứ tự dòng hoặc tên hiển thị làm khóa ổn định. Tên khách hàng, địa chỉ và mô tả vật tư có thể thay đổi; mã kỹ thuật có thể được cấp lại nếu không có quy tắc quản trị. Một khóa chỉ đáng tin khi có phạm vi duy nhất, vòng đời và chính sách không tái sử dụng rõ ràng.

### 6.2. Khóa tự nhiên và khóa tổng hợp

Một số đối tượng cần khóa tổng hợp để phân biệt:

- Chứng từ kế toán: company code + fiscal year + document number.
- Dòng chứng từ: document key + line/item number.
- Tồn kho: material + plant + storage location + batch/serial + stock status (tùy mô hình).
- Khoản công nợ: company code + partner + document + line + currency (tùy đối tượng).

Khóa tổng hợp phải được đặc tả thứ tự trường, cách chuẩn hóa, ký tự phân cách và cách xử lý null. Không ghép chuỗi mơ hồ như AB + 12 thành AB12 nếu có thể trùng với A + B12. Có thể dùng cấu trúc JSON, delimiter có escape, length-prefix hoặc hash có nguồn gốc rõ ràng; vẫn cần lưu các thành phần gốc để kiểm tra.

### 6.3. Khóa nguồn không phải khóa đích

Khi migration hoặc tích hợp, không giả định mã nguồn sẽ trở thành mã đích. Cần lưu cross-reference:

| Source system | Source key | Target system | Target key | Global ID | Status |
|---|---|---|---|---|---|
| LEGACY_ERP | CUST-0091 | NEW_ERP | BP-000781 | G-CUST-00123 | Active |
| LEGACY_ERP | CUST-0102 | NEW_ERP | BP-000792 | G-CUST-00124 | Active |

Bảng trên chỉ minh họa. Cross-reference thực tế cần unique constraint theo namespace nguồn, thời gian hiệu lực, lịch sử thay đổi và quyền cập nhật. Nếu nhiều hệ thống cùng gửi đối tượng, namespace là bắt buộc để tránh hai mã giống nhau bị coi là một.

### 6.4. Khóa nghiệp vụ có thể thay đổi

Một mã khách hàng, số hợp đồng hoặc số chứng từ có thể thay đổi theo pháp nhân, năm tài chính hoặc hệ thống. Khi khóa nghiệp vụ thay đổi:

- Giữ khóa kỹ thuật ổn định nếu nền tảng hỗ trợ.
- Lưu bí danh/alternate key và thời gian hiệu lực.
- Không xóa khóa cũ khỏi lịch sử giao dịch.
- Cập nhật cross-reference theo workflow có phê duyệt.
- Đánh giá tác động đến báo cáo, API consumer và tích hợp đang chạy.

Không lấy một thuộc tính dễ thay đổi như tên hoặc địa chỉ làm global ID.

## 7. Phân biệt correlation, idempotency và deduplication

Ba cơ chế này thường bị nhầm lẫn:

- **Correlation:** giúp theo dõi các thông điệp và bước xử lý thuộc cùng một quy trình.
- **Idempotency:** bảo đảm một yêu cầu được gửi lặp không tạo thêm hiệu ứng nghiệp vụ ngoài dự kiến.
- **Deduplication:** phát hiện hoặc xử lý các bản ghi/sự kiện trùng theo quy tắc nhận diện.

Ví dụ một hệ thống e-commerce gửi yêu cầu tạo đơn sang ERP. Bên gửi timeout và retry. Nếu ERP đã tạo đơn nhưng phản hồi bị mất, lần retry phải trả về kết quả của yêu cầu trước hoặc chỉ ra trạng thái hiện tại, không tạo đơn thứ hai.

### 7.1. Thiết kế idempotency key

Idempotency key cần:

- Đại diện cho một thao tác nghiệp vụ cụ thể, không chỉ một lần gửi mạng.
- Ổn định qua các lần retry của cùng thao tác.
- Khác nhau giữa hai thao tác hợp lệ khác nhau.
- Có phạm vi duy nhất được xác định, ví dụ producer + operation + business reference.
- Được lưu cùng payload fingerprint hoặc thông tin đủ để phát hiện cùng key nhưng payload khác.
- Có thời hạn lưu phù hợp với cửa sổ retry/replay và yêu cầu kiểm toán.

Nếu cùng idempotency key được gửi với payload khác nội dung, không âm thầm coi đó là retry hợp lệ. Phải trả lỗi conflict hoặc đưa vào xử lý ngoại lệ theo contract.

### 7.2. Quy trình xử lý yêu cầu lặp

1. Nhận request/message và xác thực producer.
2. Tra idempotency key trong phạm vi đã định nghĩa.
3. Nếu chưa tồn tại, ghi nhận key và trạng thái xử lý một cách an toàn.
4. Thực hiện nghiệp vụ và lưu kết quả gắn với key.
5. Nếu nhận lại cùng key và cùng nội dung, trả kết quả/trạng thái trước hoặc xác nhận đã tiếp nhận.
6. Nếu cùng key nhưng payload khác, từ chối hoặc cách ly theo chính sách.
7. Ghi log để truy vết lần gửi đầu và các lần retry.

Thực tế phân tán thường không bảo đảm “exactly once” xuyên suốt mọi hệ thống. Mô hình phổ biến là giao nhận ít nhất một lần kết hợp idempotency, deduplication, trạng thái xử lý và reconciliation.

## 8. Quy tắc mapping source-to-target

### 8.1. Mapping specification

Mỗi trường hoặc đối tượng cần có một dòng mapping đủ thông tin:

| Thành phần | Nội dung |
|---|---|
| Mapping ID | Mã quy tắc duy nhất. |
| Source field/object | Hệ thống, đối tượng và trường nguồn. |
| Target field/object | Đối tượng và trường đích. |
| Business definition | Ý nghĩa nghiệp vụ hai bên. |
| Data type/format | Kiểu, độ dài, precision, format và enum. |
| Transformation | Copy, lookup, derive, split, merge, convert hoặc normalize. |
| Condition | Điều kiện theo loại giao dịch, pháp nhân, tổ chức, ngày hoặc đối tượng. |
| Null/default rule | Xử lý thiếu, null, blank và giá trị mặc định. |
| Reference/crosswalk | Danh mục hoặc bảng mã được tra cứu. |
| Validation | Quy tắc trước và sau mapping. |
| Owner/approver | Người chịu trách nhiệm và người phê duyệt. |
| Version/effective date | Phiên bản và thời gian hiệu lực. |
| Test evidence | Dữ liệu thử, kết quả và biên bản. |

Mapping phải mô tả ý nghĩa chứ không chỉ ghi tên cột. Ví dụ trường nguồn AMOUNT có thể là tổng trước thuế, còn trường đích netAmount cũng có thể là số tiền sau chiết khấu nhưng trước thuế. Hai tên gần nhau không chứng minh cùng định nghĩa.

### 8.2. Các kiểu mapping

| Kiểu | Mô tả | Kiểm soát |
|---|---|---|
| **1:1** | Một trường/mã nguồn sang một trường/mã đích. | Kiểm tra định nghĩa, format và phạm vi. |
| **N:1** | Nhiều mã nguồn gom về một mã đích. | Xác nhận không mất khác biệt nghiệp vụ, quyền hoặc báo cáo. |
| **1:N** | Một mã nguồn tách thành nhiều mã đích. | Phải có thuộc tính/điều kiện xác định nhánh. |
| **Derived** | Tính giá trị từ một hoặc nhiều trường. | Công thức, precision, đơn vị, nguồn và test biên. |
| **Conditional** | Mapping phụ thuộc ngữ cảnh. | Thứ tự ưu tiên và điều kiện không được chồng lấn mơ hồ. |
| **No mapping** | Không có giá trị đích tương đương. | Quarantine, archive, reject hoặc quyết định owner. |

### 8.3. Ví dụ mapping có điều kiện

Giả sử hệ thống nguồn gửi mã trạng thái đơn mua:

| Mã nguồn | Điều kiện | Mã đích minh họa | Ý nghĩa cần giữ |
|---|---|---|---|
| OPEN | Còn số lượng phải nhận | OPEN | Còn nghĩa vụ nhận hàng. |
| PART | Đã nhận một phần, còn số lượng mở | PARTIALLY_RECEIVED | Giữ số đặt, đã nhận và còn lại. |
| RCVD | Nhận đủ, có thể còn hóa đơn | RECEIVED | Hoàn tất nhận hàng, chưa mặc định hoàn tất tài chính. |
| CLOSE | Đã hoàn tất mọi điều kiện đóng | CLOSED | Không còn nghĩa vụ theo rule. |
| CANCEL | Hủy hợp lệ | CANCELLED | Giữ lý do và lịch sử hủy. |

Đây là crosswalk minh họa. ERP đích có thể dùng nhiều trường riêng cho approval, receipt, invoice và payment. Nếu trạng thái CLOSE ở nguồn không bảo đảm đã xử lý hóa đơn, không được map thẳng sang trạng thái hoàn tất mọi nghĩa vụ.

### 8.4. Không dùng default để che mapping thiếu

Default chỉ được dùng khi:

- Có căn cứ nghiệp vụ.
- Owner phê duyệt và xác định phạm vi.
- Có thể phân biệt giá trị mặc định với giá trị thực.
- Không làm sai pháp nhân, quyền, kế toán, tiền tệ, đơn vị hoặc trạng thái.
- Có log và khả năng truy ngược.

Nếu không tìm được mapping cho company code, currency, UOM, warehouse hoặc trạng thái chứng từ, nên reject/quarantine thay vì gán về một mã chung. Một mã OTHER có thể phù hợp cho báo cáo phân loại, nhưng không mặc nhiên hợp lệ để ghi giao dịch ERP.

## 9. Validation và quy tắc nhất quán giữa hai hệ thống

### 9.1. Các lớp validation

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **Schema validation** | Payload có đúng cấu trúc và kiểu không? | Trường số tiền không được gửi thành object. |
| **Format validation** | Giá trị đúng định dạng không? | Currency code, ngày, email hoặc mã định danh. |
| **Reference validation** | Mã tham chiếu có tồn tại và đang hiệu lực không? | Supplier, material, plant, UOM. |
| **Semantic validation** | Giá trị có đúng ý nghĩa không? | Net amount không bao gồm thuế theo định nghĩa contract. |
| **Business validation** | Quy tắc nghiệp vụ có được đáp ứng không? | Đơn mua phải có nhà cung cấp được phép giao dịch. |
| **Authorization validation** | Producer có quyền gửi/thay đổi đối tượng này không? | Hệ thống chi nhánh không được sửa dữ liệu pháp nhân khác. |
| **Consistency validation** | Quan hệ giữa các trường có nhất quán không? | Storage location thuộc plant; currency được phép cho company code. |

Schema hợp lệ chưa chứng minh dữ liệu hợp lệ về nghiệp vụ. Ví dụ quantity: 10 là số hợp lệ nhưng có thể sai đơn vị hoặc sai vật tư.

### 9.2. Kiểm tra tính nhất quán xuyên trường

Hợp đồng cần mô tả các invariant, tức điều kiện phải luôn đúng trong phạm vi áp dụng:

- lineAmount tương ứng với quantity × unit price theo quy tắc chiết khấu/thuế.
- remainingQuantity không âm và phù hợp với ordered, received, cancelled.
- Storage location phải thuộc plant được chỉ định.
- Supplier phải được mở rộng cho company code/purchasing organization cần dùng.
- Currency code và rate type phải phù hợp loại chứng từ.
- Một document line phải tham chiếu đúng document header.
- Một trạng thái terminal không được quay lại trạng thái mở nếu không có quy trình reopen được duyệt.

Các công thức phải nêu rõ thứ tự tính, precision và làm tròn. Không so sánh số thập phân bằng phép so sánh nhị phân tuyệt đối nếu hệ thống dùng kiểu dữ liệu có sai số; dùng decimal hoặc tolerance được phê duyệt.

### 9.3. Validation và đối soát sau xử lý

Consumer nên trả lại hoặc công bố:

- Message/event đã được nhận hay chưa.
- Đối tượng đích và khóa đích nếu đã tạo.
- Trạng thái xử lý và thời điểm.
- Số dòng nhận, chấp nhận, từ chối và quarantine.
- Mã lỗi, trường lỗi và hướng khắc phục.
- Reference đến log hoặc trạng thái chi tiết nếu cần.

Producer lưu kết quả này để đối chiếu với số lượng message đã gửi. Với batch, hai bên cần đối chiếu số dòng và control totals; với event, đối chiếu event ID và trạng thái consumer; với API tạo giao dịch, đối chiếu source key với target key.

## 10. ACK, lỗi, retry và thứ tự thông điệp

### 10.1. Phân biệt ACK kỹ thuật và hoàn tất nghiệp vụ

Một ACK có thể chỉ có nghĩa:

- Gateway đã nhận request.
- Broker đã lưu message.
- Consumer đã đọc message.
- Consumer đã validate và chấp nhận xử lý.
- Giao dịch nghiệp vụ đã hoàn tất.

Hợp đồng phải chỉ rõ mức ACK. Nếu API trả 202 Accepted, điều đó thường chỉ xác nhận yêu cầu được tiếp nhận xử lý bất đồng bộ; producer cần tra cứu trạng thái hoặc nhận callback/event hoàn tất. Không hiển thị “đã tạo đơn thành công” cho người dùng chỉ vì gateway trả 202.

### 10.2. Phân loại lỗi

| Loại lỗi | Ví dụ | Hành động |
|---|---|---|
| **Transport/network** | Timeout, DNS, mất kết nối. | Retry có backoff nếu thao tác an toàn/idempotent. |
| **Authentication/authorization** | Token hết hạn, producer không có quyền. | Làm mới credential hoặc sửa quyền; không retry vô hạn. |
| **Schema/format** | Thiếu trường bắt buộc, sai kiểu, enum không hợp lệ. | Reject và yêu cầu sửa payload/contract. |
| **Reference/mapping** | Không tìm thấy supplier, currency hoặc mã kho. | Quarantine, xử lý crosswalk hoặc master data. |
| **Business rule** | Đơn bị khóa, hạn mức không đủ, trạng thái không cho phép. | Trả lỗi nghiệp vụ; cần hành động người dùng/owner. |
| **Conflict/concurrency** | Cùng key nhưng nội dung khác, version cũ ghi đè version mới. | Trả conflict, đọc trạng thái hiện tại và xử lý theo rule. |
| **Downstream dependency** | WMS/Tax/Bank service không sẵn sàng. | Queue/retry theo SLA và trạng thái; có escalation. |

### 10.3. Quy tắc retry

Retry nên có:

- Danh sách lỗi được retry và lỗi không được retry.
- Exponential backoff hoặc lịch retry có giới hạn.
- Jitter để tránh nhiều hệ thống retry cùng lúc.
- Số lần tối đa và thời gian hết hạn message.
- Idempotency key và trạng thái xử lý trước đó.
- Dead-letter queue hoặc vùng quarantine cho lỗi không tự phục hồi.
- Cảnh báo khi vượt ngưỡng hoặc tồn đọng tăng.

Không retry lỗi nghiệp vụ vĩnh viễn như mã currency không hợp lệ hoặc thiếu quyền cho đến khi có thay đổi. Retry vô hạn có thể làm đầy queue và che nguyên nhân gốc.

### 10.4. Thứ tự và sự kiện đến muộn

Không phải mọi broker đều bảo đảm thứ tự toàn cục. Nếu thứ tự quan trọng, cần chọn partition key hoặc sequence theo đối tượng nghiệp vụ. Ví dụ các sự kiện của cùng một đơn hàng có thể dùng order ID làm partition key.

Consumer cần kiểm tra:

- Event version/sequence hoặc aggregate version.
- occurredAt và sentAt theo đúng mục đích.
- Sự kiện đã xử lý hay chưa.
- Sự kiện có đến trước sự kiện phụ thuộc không.
- Có cần giữ message chờ master data hoặc trạng thái trước đó không.

Không dùng timestamp đơn lẻ để quyết định phiên bản mới nhất nếu đồng hồ các hệ thống không đồng bộ hoặc sự kiện được phát lại. Sequence/version do nguồn có thẩm quyền cấp thường đáng tin hơn để phát hiện cập nhật cũ.

### 10.5. Replay và dead-letter

Replay là gửi lại message đã lưu để xử lý lại sau khi sửa lỗi. Trước replay:

1. Xác định nguyên nhân và sửa mapping/schema/quyền hoặc dịch vụ phụ thuộc.
2. Chọn đúng message/event và phạm vi replay.
3. Xác nhận consumer idempotent và không tạo giao dịch trùng.
4. Lưu replay ID, người yêu cầu, lý do và thời điểm.
5. Kiểm tra kết quả và reconciliation sau replay.

Không replay hàng loạt dead-letter vào production mà chưa đánh giá phụ thuộc, thứ tự và trạng thái hiện tại của đối tượng.

## 11. Versioning và quản lý thay đổi hợp đồng

### 11.1. Vì sao cần version?

Producer và consumer có thể không được triển khai cùng lúc. Một bên thay đổi payload mà bên kia chưa sẵn sàng có thể làm gián đoạn giao dịch. Versioning cho phép hai bên biết cấu trúc nào đang được dùng và thời gian tương thích.

### 11.2. Thay đổi tương thích và không tương thích

| Thay đổi | Mức ảnh hưởng thường gặp | Hướng xử lý |
|---|---|---|
| Thêm trường optional có default rõ | Có thể tương thích nếu consumer bỏ qua trường chưa biết. | Kiểm tra consumer và cập nhật schema version theo chính sách. |
| Thêm enum value | Có thể làm consumer cũ reject nếu không hỗ trợ mã mới. | Thông báo trước, quy định unknown handling và kiểm thử. |
| Đổi tên/xóa trường | Breaking change. | Version mới hoặc giai đoạn chuyển tiếp có dual field. |
| Đổi kiểu dữ liệu/precision | Breaking hoặc thay đổi ngữ nghĩa. | Version mới, migration plan và contract test. |
| Đổi ý nghĩa trường nhưng giữ tên | Rủi ro cao, khó phát hiện. | Không tái sử dụng tên cho ngữ nghĩa mới; tạo trường/version mới. |
| Thay khóa hoặc quy tắc uniqueness | Ảnh hưởng đối soát và idempotency. | Change approval, crosswalk và migration/reconciliation. |
| Thay trạng thái hoặc transition | Ảnh hưởng workflow và downstream. | Cập nhật state model, consumer mapping và test end-to-end. |

Không coi thêm một trường enum là luôn backward-compatible. Consumer có thể dùng switch exhaustive hoặc từ chối mã chưa biết. Contract phải quy định hành vi khi gặp field/enum mới.

### 11.3. Chính sách versioning

Một chính sách có thể gồm:

- Version schema/API trong payload hoặc endpoint.
- Quy tắc semantic versioning hoặc quy tắc major/minor nội bộ.
- Thời gian hỗ trợ song song phiên bản cũ.
- Lịch thông báo, sandbox và migration guide.
- Contract test cho producer và consumer.
- Quy trình phê duyệt và thông báo deprecation.
- Thời điểm ngừng phiên bản và kế hoạch rollback.

Version phải gắn với schema được quản lý. Không chỉ đổi chuỗi version trong payload mà không lưu schema, mapping và test evidence tương ứng.

## 12. Bảo mật và quyền truy cập trong hợp đồng payload

### 12.1. Xác thực và phân quyền

Hợp đồng cần xác định:

- Danh tính hệ thống gọi và cách xác thực.
- Cấp quyền theo API, event, đối tượng và phạm vi tổ chức.
- Quyền tạo, đọc, sửa, hủy hoặc chỉ nhận thông báo.
- Cơ chế quản lý, luân chuyển và thu hồi secret/certificate.
- Quyền của tài khoản dịch vụ và đối tác.
- Cách audit thao tác và người chịu trách nhiệm.

Không cấp quyền toàn hệ thống cho một tài khoản tích hợp chỉ vì việc cấu hình thuận tiện. Một interface WMS có thể chỉ cần đọc đơn giao hàng của các plant được giao và cập nhật xác nhận kho trong phạm vi đó.

### 12.2. Tối thiểu hóa dữ liệu

Chỉ truyền trường cần thiết cho mục đích tích hợp. Ví dụ WMS cần mã đơn, vật tư, số lượng, plant, kho và điều kiện giao nhận; không cần toàn bộ hồ sơ tín dụng hoặc thông tin cá nhân không liên quan.

Phân loại trường nhạy cảm, che/mask log, mã hóa khi truyền và lưu, giới hạn thời hạn lưu payload, và kiểm soát tải xuống. Không ghi token, mật khẩu, số tài khoản đầy đủ hoặc dữ liệu cá nhân nhạy cảm vào log thông thường.

### 12.3. Bảo vệ tính toàn vẹn

Tùy mức rủi ro, có thể dùng TLS, chữ ký số, HMAC, checksum, allowlist, private network hoặc cơ chế bảo vệ message của nền tảng. Checksum phát hiện thay đổi ngoài dự kiến; chữ ký/xác thực nguồn giúp xác minh thông điệp đến từ bên được phép. Cần quản lý khóa và quy trình xoay vòng.

## 13. Observability và đối soát tích hợp

### 13.1. Khả năng truy vết đầu-cuối

Mỗi thông điệp nên có đủ ID để truy vết từ producer qua middleware đến consumer:

- Message ID, event ID và correlation ID.
- Source key và target key nếu đã xác định.
- Producer/consumer, interface name và schema version.
- Thời điểm phát, nhận, bắt đầu xử lý và hoàn tất.
- Batch/run ID hoặc partition/offset nếu áp dụng.
- Trạng thái, mã lỗi, retry count và dead-letter reference.

Không dùng một correlation ID mới cho từng lần retry nếu muốn theo dõi cùng một quy trình; có thể có message ID riêng cho lần truyền và giữ correlation ID xuyên suốt.

### 13.2. Chỉ số vận hành

| Chỉ số | Ý nghĩa |
|---|---|
| Message sent/received/processed/rejected | Đối chiếu số lượng giữa hai phía. |
| Success/error rate | Tỷ lệ xử lý thành công và lỗi theo interface. |
| End-to-end latency | Thời gian từ sự kiện nguồn đến trạng thái hoàn tất ở đích. |
| Queue depth/age | Số lượng và tuổi message đang chờ. |
| Retry/dead-letter count | Mức lỗi lặp và backlog cần xử lý. |
| Duplicate/idempotency hit | Số yêu cầu gửi lặp được nhận diện. |
| Mapping/validation failure | Lỗi crosswalk, schema và rule nghiệp vụ. |
| Reconciliation variance | Chênh lệch giữa số gửi, số nhận, số tạo và số hoàn tất. |

Chỉ số cần có ngưỡng cảnh báo, người nhận, SLA và hướng xử lý. Một dashboard chỉ hiển thị “API up” không đủ cho vận hành tích hợp ERP.

### 13.3. Đối soát theo message và theo nghiệp vụ

Đối soát kỹ thuật:

- Số message gửi so với số message nhận.
- Số message đã xử lý, đang chờ, reject, retry và dead-letter.
- Message ID bị lặp hoặc thiếu.

Đối soát nghiệp vụ:

- Số đơn nguồn so với số đối tượng đích được tạo/cập nhật.
- Source key–target key có liên kết đúng không.
- Tổng số lượng, tiền, trạng thái và thời điểm có khớp không.
- Bản ghi nào đã nhận nhưng chưa hoàn tất downstream.
- Bản ghi nào bị loại trừ, hủy hoặc cách ly và lý do.

Hai lớp này bổ trợ nhau. Message có thể được consumer nhận nhưng giao dịch bị từ chối do thiếu master data; ngược lại, giao dịch có thể đã tạo ở đích nhưng ACK bị mất và producer nghĩ rằng chưa thành công.

## 14. Quản trị hợp đồng và trách nhiệm các bên

| Vai trò | Trách nhiệm |
|---|---|
| **Business process owner** | Xác nhận mục đích, trạng thái nghiệp vụ, quy tắc và tiêu chí chấp nhận. |
| **Data owner** | Xác nhận định nghĩa, nguồn chuẩn, khóa nghiệp vụ, mapping và chất lượng dữ liệu. |
| **Data steward** | Duy trì data dictionary, crosswalk, rule, issue và bằng chứng. |
| **Producer/system owner** | Tạo payload đúng contract, cấp ID, lưu trạng thái gửi và hỗ trợ replay. |
| **Consumer/system owner** | Validate, xử lý idempotent, phản hồi trạng thái và quản lý lỗi. |
| **Integration architect** | Thiết kế pattern, contract, API/event, versioning và ranh giới hệ thống. |
| **Integration developer** | Xây adapter, mapping, retry, logging và xử lý lỗi. |
| **Security/IAM** | Xác thực, phân quyền, secret, audit và bảo vệ dữ liệu. |
| **Operations/service owner** | Monitoring, SLA, incident, escalation, runbook và hỗ trợ. |
| **QA/test manager** | Contract test, integration test, regression, performance và bằng chứng. |
| **Đối tác ERP** | Cung cấp API/schema được hỗ trợ, giới hạn sản phẩm và tài liệu kỹ thuật. |

Mỗi interface cần có owner nghiệp vụ, owner kỹ thuật ở hai đầu và đầu mối tích hợp. Thay đổi contract phải được quản lý qua version/change process; không để một bên tự đổi field, khóa hoặc ý nghĩa trạng thái trong production.

### 14.1. Hồ sơ tối thiểu cho mỗi interface

- Interface ID, mục đích và sơ đồ luồng.
- Producer, consumer, owner và người trực.
- Interaction pattern, endpoint/topic/file channel.
- Payload schema và business dictionary.
- Key strategy và cross-reference.
- Mapping specification, rule, version và effective date.
- Validation, ACK/error, retry, ordering và replay.
- Security, data classification và access matrix.
- SLA, monitoring, alert và reconciliation.
- Test evidence, release/deprecation plan và runbook.

## 15. Kiểm thử hợp đồng và nghiệm thu tích hợp

### 15.1. Các lớp kiểm thử

| Loại kiểm thử | Mục tiêu |
|---|---|
| **Schema/contract test** | Payload tuân thủ schema, required, type, enum và version. |
| **Producer test** | Bên gửi tạo đúng trường, ID, timestamp, mapping và trạng thái. |
| **Consumer test** | Bên nhận validate, xử lý trường lạ, null, duplicate và lỗi. |
| **Contract compatibility test** | Producer/consumer tương thích với phiên bản được hỗ trợ. |
| **Integration/SIT** | Kiểm tra luồng đầu-cuối qua middleware và hệ thống thật/tích hợp. |
| **Negative test** | Thiếu khóa, sai mã, không đủ quyền, payload hỏng hoặc trạng thái không hợp lệ. |
| **Retry/idempotency test** | Timeout, gửi lặp, ACK mất và chạy lại không tạo tác động trùng. |
| **Ordering/replay test** | Message đến sai thứ tự, đến muộn và replay sau khi sửa lỗi. |
| **Security test** | Xác thực, phân quyền, lộ dữ liệu, secret và audit. |
| **Performance/resilience test** | Throughput, latency, queue backlog, downstream outage và recovery. |
| **Reconciliation/UAT** | Người dùng xác nhận số lượng, khóa, giá trị, trạng thái và kết quả nghiệp vụ. |

### 15.2. Ca kiểm thử tối thiểu

- Payload đúng schema và đầy đủ trường bắt buộc.
- Trường optional vắng mặt, null, chuỗi rỗng và default.
- Mã nguồn không có mapping hoặc mapping hết hiệu lực.
- Cùng business key nhưng khác source namespace.
- Cùng idempotency key và cùng payload.
- Cùng idempotency key nhưng payload khác.
- Consumer nhận message nhưng xử lý nghiệp vụ thất bại.
- Producer timeout sau khi consumer đã tạo đối tượng.
- Event cũ đến sau event mới.
- Enum mới hoặc schema version không được hỗ trợ.
- Token hết hạn hoặc producer vượt phạm vi quyền.
- Batch có số dòng/control total không khớp.
- Replay dead-letter sau khi sửa mapping.

### 15.3. Điều kiện nghiệm thu

Interface chỉ được nghiệm thu khi:

- Business owner và system owner thống nhất contract.
- Schema và mapping có version, owner và phê duyệt.
- Khóa nguồn/đích truy vết được; không có duplicate ngoài kiểm soát.
- Validation và lỗi được xử lý theo rule.
- Retry/replay không tạo giao dịch trùng.
- Dữ liệu và trạng thái được đối soát theo phạm vi.
- Security, performance và vận hành đáp ứng yêu cầu.
- Có dashboard, alert, runbook, support contact và tài liệu bàn giao.
- Các lỗi nghiêm trọng đã đóng hoặc được chấp thuận theo thẩm quyền.

## 16. Ví dụ xuyên suốt: ERP gửi đơn mua sang WMS

### 16.1. Bối cảnh giả định

ERP là hệ thống tạo và quản lý đơn mua; WMS quản lý tiếp nhận hàng tại kho. Khi đơn mua được phát hành, ERP gửi thông tin cần thiết cho WMS để chuẩn bị nhận hàng. WMS phản hồi xác nhận nhận hàng theo từng lần/đợt.

Hai bên thống nhất:

- ERP là nguồn chuẩn của PO và thông tin thương mại.
- WMS là nguồn chuẩn của xác nhận thực nhận tại kho.
- Mã PO nguồn và dòng PO là khóa tham chiếu nghiệp vụ; WMS lưu source key cùng target reference.
- Message ID định danh lần truyền; correlation ID liên kết PO với các message nhận hàng.
- Idempotency key dùng cho từng thao tác tạo/cập nhật nghiệp vụ, không thay thế khóa PO.
- Mọi số lượng có UOM; mã kho phải ánh xạ theo plant và loại hàng.

### 16.2. Payload gửi từ ERP

~~~~json
{
  "messageId": "MSG-PO-4500001234-01",
  "eventType": "purchase-order.released",
  "schemaVersion": "1.0",
  "producer": "ERP",
  "consumer": "WMS",
  "occurredAt": "2026-10-01T09:15:00+07:00",
  "correlationId": "PO-4500001234",
  "idempotencyKey": "ERP:PO:1000:4500001234:RELEASE:1",
  "payload": {
    "sourceDocumentId": "4500001234",
    "companyCode": "1000",
    "supplierSourceId": "SUP-0088",
    "plant": "P100",
    "storageLocation": "RM01",
    "currency": "VND",
    "items": [
      {
        "sourceLineId": "00010",
        "materialSourceId": "MAT-220",
        "orderedQuantity": 8,
        "unit": "BOX",
        "expectedDeliveryDate": "2026-10-05"
      }
    ]
  }
}
~~~~

WMS không được tự suy đoán mã nhà cung cấp, vật tư, plant hoặc storage location nếu crosswalk chưa có. Nếu một mã chưa tồn tại hoặc không có quyền sử dụng, message phải được reject/quarantine theo contract.

### 16.3. Mapping và khóa đối chiếu

| Trường nguồn ERP | Trường/đối tượng WMS | Quy tắc |
|---|---|---|
| sourceDocumentId | externalPoNumber | Giữ nguyên trong namespace ERP; không dùng làm message ID. |
| companyCode | legalEntity | Tra crosswalk theo pháp nhân và hiệu lực. |
| supplierSourceId | supplierId | Tra supplier cross-reference; kiểm tra trạng thái được phép giao dịch. |
| plant | siteId | Mapping theo tổ chức và ngày hiệu lực. |
| storageLocation | warehouseArea | Mapping theo plant và loại hàng. |
| materialSourceId | itemId | Tra material cross-reference, không ghép theo mô tả. |
| orderedQuantity + unit | expectedQty + uom | Giữ đơn vị hoặc quy đổi theo hệ số đã duyệt; ghi rõ chiều. |
| expectedDeliveryDate | expectedReceiptDate | Giữ ngày nghiệp vụ, không tự chuyển timezone. |
| currency | documentCurrency | Tra danh mục tiền tệ và xác nhận WMS có cần trường này không. |

Khóa đối chiếu dòng PO nên gồm source system + source document ID + source line ID hoặc một external line ID ổn định. Khi WMS tạo receipt, cần tham chiếu lại PO và dòng PO; mỗi receipt có khóa riêng để không nhầm nhiều lần nhận hàng của cùng một dòng.

### 16.4. Phản hồi nhận hàng từ WMS

WMS gửi event receipt với:

- Message/event ID riêng.
- Correlation ID hoặc tham chiếu PO nguồn.
- Receipt ID của WMS.
- Source PO ID và source line ID.
- Mã vật tư, plant, warehouse/location, batch/serial nếu có.
- Số lượng thực nhận, UOM, stock status và thời điểm nhận.
- Trạng thái kiểm tra chất lượng nếu áp dụng.

ERP kiểm tra source PO/line có tồn tại, trạng thái có cho phép nhận, UOM và kho có hợp lệ, số lượng nhận có vượt giới hạn hay cần quy trình over-delivery. ERP phản hồi ACK tiếp nhận và trạng thái ghi nhận; WMS không coi message đã gửi là bằng chứng ERP đã hạch toán thành công.

### 16.5. Xử lý timeout và gửi lặp

Giả sử ERP đã gửi PO release nhưng không nhận được ACK vì mạng gián đoạn. ERP retry với idempotency key như lần đầu. WMS tra key:

- Nếu đã xử lý và payload giống nhau, trả lại trạng thái/kết quả hiện có.
- Nếu đang xử lý, trả trạng thái pending hoặc mã tiếp nhận đã có.
- Nếu chưa từng xử lý, tiếp tục xử lý.
- Nếu cùng key nhưng payload khác, trả conflict và yêu cầu kiểm tra; không ghi đè âm thầm.

Khi WMS gửi xác nhận nhận hàng, mỗi receipt có ID riêng. Nếu cùng receipt event được gửi lại, ERP nhận diện duplicate bằng event/idempotency key và không tăng tồn kho hai lần.

### 16.6. Đối soát

Hai hệ thống đối chiếu:

- Số PO release gửi từ ERP so với số PO được WMS chấp nhận/reject.
- Source PO/line key so với WMS reference.
- Số lượng đặt, số lượng đã nhận, số lượng còn lại theo UOM.
- Receipt ID và event ID đã ghi nhận.
- Plant, warehouse, stock status, batch/serial và ngày nhận.
- Message đang pending, retry, dead-letter hoặc đã hoàn tất.

Chỉ số lượng đã được ERP ghi nhận theo quy tắc mới được coi là số lượng đã nhận trong ERP. Nếu WMS đã nhận hàng nhưng ERP chưa ghi nhận do lỗi interface, cần một issue có owner và quy trình đối soát; không tạo thêm receipt thủ công mà không kiểm tra sự kiện gốc.

## 17. KPI và sai lầm thường gặp

### 17.1. KPI theo dõi interface

| KPI | Cách đo | Ý nghĩa |
|---|---|---|
| Contract validation pass rate | Message đạt schema/semantic rule / tổng message kiểm tra. | Đo chất lượng payload. |
| Mapping coverage | Trường/mã trong phạm vi có mapping được duyệt / tổng trường/mã cần mapping. | Đo mức sẵn sàng crosswalk. |
| Key resolution rate | Source key được liên kết đúng target key / tổng bản ghi cần liên kết. | Đo khả năng truy vết đối tượng. |
| Duplicate side-effect count | Số giao dịch phát sinh trùng do retry/replay. | Chỉ số rủi ro cần hướng về 0. |
| End-to-end success rate | Giao dịch hoàn tất nghiệp vụ / tổng giao dịch gửi. | Đo kết quả thực tế, không chỉ ACK. |
| p95/p99 latency | Phân vị thời gian xử lý đầu-cuối. | Đánh giá trải nghiệm và SLA. |
| Dead-letter backlog/age | Số lượng và tuổi message lỗi tồn đọng. | Phát hiện sự cố kéo dài. |
| Reconciliation variance | Chênh lệch giữa số gửi, số nhận, số tạo và số hoàn tất. | Đo độ tin cậy dữ liệu tích hợp. |
| Contract version adoption | Consumer/producer đang dùng version được hỗ trợ. | Quản lý deprecation và nâng cấp. |

Mỗi KPI cần định nghĩa mẫu số, phạm vi, kỳ đo, ngưỡng cảnh báo, owner và hành động khi vượt ngưỡng. Không báo cáo success rate chỉ dựa trên HTTP 2xx nếu nghiệp vụ chưa hoàn tất.

### 17.2. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ định nghĩa cấu trúc JSON, không định nghĩa ngữ nghĩa. | Hai hệ thống hiểu khác nhau về số tiền, trạng thái hoặc ngày. | Có business dictionary và invariant. |
| Dùng source ID như target ID. | Trùng khóa, ghi nhầm hoặc không truy vết được. | Namespace và cross-reference source-target. |
| Dùng message ID làm khóa nghiệp vụ. | Retry tạo đối tượng mới hoặc không nhận diện cập nhật. | Tách business key, event/message ID và idempotency key. |
| Không định nghĩa null/omitted/default. | Dữ liệu bị xóa hoặc ghi đè ngoài ý muốn. | Quy định patch/full replace và semantics từng trường. |
| Không có idempotency. | Retry tạo đơn, receipt hoặc thanh toán trùng. | Key ổn định, lưu trạng thái và kiểm tra payload fingerprint. |
| Retry mọi lỗi. | Queue đầy và che lỗi nghiệp vụ không thể tự phục hồi. | Phân loại retryable/non-retryable và dead-letter. |
| Không xử lý event đến muộn. | Trạng thái cũ ghi đè trạng thái mới. | Version/sequence, ordering key và transition rule. |
| Thêm enum mà không thông báo consumer. | Consumer cũ reject hoặc xử lý sai. | Versioning, unknown handling và compatibility test. |
| Log toàn bộ payload nhạy cảm. | Lộ dữ liệu và tăng phạm vi rủi ro. | Data minimization, masking và access control. |
| Chỉ theo dõi API up/HTTP 200. | Giao dịch có thể chưa hoàn tất hoặc đang treo. | Theo dõi trạng thái nghiệp vụ, queue và reconciliation. |
| Không có owner hai đầu. | Lỗi bị chuyển qua lại, không ai quyết định. | Chỉ định business/technical owner và escalation. |

## 18. Checklist và bài tập áp dụng

### 18.1. Checklist trước khi đưa interface vào vận hành

- [ ] Mục đích nghiệp vụ, producer, consumer và owner hai đầu đã được xác định.
- [ ] Kiểu trao đổi API/event/batch/CDC phù hợp SLA và khối lượng.
- [ ] Envelope và business payload được phân tách, có schema version.
- [ ] Từng trường có định nghĩa, kiểu, required/null/default và quy tắc format.
- [ ] Ngày, thời gian, timezone, tiền tệ, số lượng và đơn vị được quy định.
- [ ] Trạng thái có business meaning, transition và unknown handling.
- [ ] Source key, target key, business key, message ID, correlation ID và idempotency key được phân biệt.
- [ ] Cross-reference và crosswalk có namespace, version, owner và effective date.
- [ ] Mapping 1:1/N:1/1:N/derived/conditional có điều kiện và kiểm thử.
- [ ] Có schema, reference, semantic, business và authorization validation.
- [ ] ACK, timeout, retry, idempotency, ordering, replay và dead-letter được mô tả.
- [ ] Có chính sách versioning, backward compatibility và deprecation.
- [ ] Security, least privilege, data minimization, encryption và log masking được xác nhận.
- [ ] Có correlation/trace ID, dashboard, alert, runbook và SLA.
- [ ] Có đối soát kỹ thuật và nghiệp vụ theo khóa, số lượng, giá trị và trạng thái.
- [ ] Contract test, negative test, retry, replay, performance và SIT/UAT đã đạt.
- [ ] Tài liệu, test evidence và sign-off được lưu theo interface/version.

### 18.2. Bài tập

Một doanh nghiệp tích hợp ERP với WMS và nền tảng bán hàng. Khi đơn bán được xác nhận, ERP gửi thông tin giao hàng cho WMS. WMS gửi xác nhận xuất kho về ERP; nền tảng bán hàng nhận trạng thái giao hàng để cập nhật cho khách.

Trong kiểm thử phát hiện:

1. ERP gửi lại cùng một thông điệp sau timeout và WMS tạo hai phiếu xuất.
2. WMS dùng mã vật tư nội bộ khác ERP nhưng hai bên chỉ đối chiếu theo mô tả vật tư.
3. Sự kiện “đã xuất kho” đến ERP sau sự kiện “đã giao cho hãng vận chuyển”.
4. Nền tảng bán hàng nhận HTTP 202 và hiển thị “đã giao hàng” dù ERP chưa ghi nhận phiếu xuất.
5. Một trường deliveryStatus đang được dùng chung cho trạng thái pick, goods issue và carrier handover.

Hãy trả lời:

1. Những ID nào cần có trong envelope và ID nào dùng để đối chiếu đơn/dòng đơn?
2. Thiết kế idempotency cho thao tác tạo phiếu xuất như thế nào để retry không tạo phiếu thứ hai?
3. Cần crosswalk nào để WMS và ERP nhận diện cùng vật tư? Vì sao mô tả vật tư không đủ?
4. Làm thế nào xử lý sự kiện đến sai thứ tự mà không để trạng thái cũ ghi đè trạng thái mới?
5. HTTP 202 nên được hiểu và hiển thị ra sao?
6. Có nên giữ một trường deliveryStatus duy nhất không? Đề xuất mô hình trạng thái phù hợp.
7. Nêu các phép đối soát và test case trước khi nghiệm thu interface.

### 18.3. Gợi ý tự đối chiếu

1. Envelope có message ID, event ID, event type, schema version, producer/consumer, occurredAt/sentAt, correlation ID, causation ID và idempotency key. Đối chiếu nghiệp vụ dùng source order ID + source line ID có namespace; receipt/shipment ID riêng cho từng đối tượng phát sinh.
2. Idempotency key đại diện cho thao tác tạo phiếu xuất, ví dụ producer + warehouse + source delivery ID + version/action. WMS lưu key cùng fingerprint và kết quả; cùng key/cùng payload trả kết quả cũ; cùng key/khác payload trả conflict. Mỗi shipment/receipt mới hợp lệ có key riêng.
3. Crosswalk gồm source system, mã vật tư ERP, mã vật tư WMS, global ID nếu có, plant/site, UOM, ngày hiệu lực và trạng thái. Mô tả có thể trùng, đổi tên hoặc khác ngôn ngữ nên không phải khóa ổn định.
4. Dùng version/sequence hoặc trạng thái chuyển tiếp được kiểm soát theo delivery/shipment aggregate; sự kiện có version cũ không được ghi đè trạng thái mới. Nếu thiếu sự kiện phụ thuộc, giữ pending/quarantine và đối soát.
5. HTTP 202 chỉ xác nhận yêu cầu được tiếp nhận xử lý bất đồng bộ theo contract. Hiển thị “đã tiếp nhận/đang xử lý”; chỉ hiển thị “đã xuất kho/đã giao” khi nhận trạng thái nghiệp vụ tương ứng đã được xác nhận.
6. Nên tách trạng thái chuẩn bị/picking, goods issue/ship confirmation và carrier handover/delivery. Mỗi trạng thái có owner và nguồn chuẩn; có thể xây trạng thái tổng hợp cho UI nhưng không làm mất các chiều gốc.
7. Đối soát số đơn/dòng, source-target key, số lượng theo UOM, shipment/receipt ID, plant/warehouse, stock status, message state, retry/dead-letter và trạng thái nghiệp vụ. Test gửi lặp, payload khác cùng key, event sai thứ tự, mapping thiếu, HTTP 202, consumer outage, replay và quyền truy cập.

**Điểm cần ghi nhớ:** Hợp đồng payload phải thống nhất cấu trúc, ngữ nghĩa và hành vi xử lý; khóa phải phân biệt định danh đối tượng với định danh thông điệp và yêu cầu retry; mapping phải có điều kiện, phiên bản, owner và validation. Khi bổ sung ACK rõ nghĩa, idempotency, retry có kiểm soát, versioning, bảo mật, monitoring và reconciliation, tích hợp ERP mới có thể truy vết được từ yêu cầu nguồn đến kết quả nghiệp vụ ở hệ thống đích.
