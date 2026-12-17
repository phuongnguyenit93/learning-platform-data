# Tích hợp CRM, thương mại điện tử, kho, sản xuất, ngân hàng hoặc hệ thống khác

## 1. Vai trò của tích hợp trong kiến trúc ERP

ERP thường là hệ thống lõi quản lý tài chính, mua hàng, bán hàng, tồn kho, sản xuất và các dữ liệu dùng chung. Tuy nhiên, doanh nghiệp vẫn cần những ứng dụng chuyên biệt cho bán hàng, chăm sóc khách hàng, thương mại điện tử, quản lý kho, điều hành sản xuất, ngân hàng, vận chuyển, hóa đơn điện tử, nhân sự và phân tích dữ liệu. **Tích hợp hệ thống (system integration)** kết nối các ứng dụng này để dữ liệu và trạng thái nghiệp vụ được trao đổi đúng, đủ, kịp thời và có thể truy vết.

Tích hợp không chỉ là truyền một thông điệp từ hệ thống A sang hệ thống B. Một luồng tích hợp hoàn chỉnh cần xác định hệ thống nào sở hữu dữ liệu, sự kiện nào khởi tạo, cấu trúc và ý nghĩa dữ liệu, cách xác thực, cách xử lý lỗi, chống ghi trùng, đồng bộ trạng thái, đối soát và người chịu trách nhiệm khi giao dịch không hoàn tất.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — thiết kế tích hợp phải gắn với blueprint quy trình, mô hình dữ liệu, phân quyền, kiến trúc giải pháp, kiểm thử liên phòng ban và kế hoạch cutover.

Một thiết kế tốt giúp doanh nghiệp:

- Tránh nhập lại cùng dữ liệu ở nhiều ứng dụng và giảm sai sót thủ công.
- Đồng bộ đơn hàng, tồn kho, giao nhận, sản xuất, công nợ và thanh toán theo đúng trình tự.
- Bảo đảm mỗi hệ thống chỉ tạo hoặc sửa dữ liệu thuộc quyền sở hữu đã thống nhất.
- Phát hiện giao dịch thiếu, trùng, sai trạng thái hoặc chưa đối soát.
- Hạn chế ảnh hưởng khi một ứng dụng, đường truyền hoặc dịch vụ bên ngoài gián đoạn.
- Có log, mã tương quan, báo cáo và người chịu trách nhiệm để xử lý sự cố.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân tích nhu cầu và ranh giới tích hợp giữa ERP với CRM, e-commerce, WMS, MES, ngân hàng và dịch vụ bên ngoài.
2. Chọn mẫu tích hợp phù hợp: API đồng bộ, sự kiện, hàng đợi, file/batch hoặc nền tảng trung gian.
3. Xác định source of truth, data contract, mapping và quy tắc đồng bộ trạng thái.
4. Thiết kế xác thực, phân quyền, mã hóa, idempotency, retry và dead-letter handling.
5. Xây dựng đối soát đầu-cuối, giám sát, kiểm thử và kế hoạch cutover.
6. Phân định ownership, SLA, vận hành và xử lý lỗi giữa các bên.

## 2. Bắt đầu từ quy trình nghiệp vụ, không bắt đầu từ endpoint

Trước khi chọn API hay middleware, cần xác định luồng nghiệp vụ nào cần được nối. Một tích hợp có thể liên quan nhiều phòng ban và nhiều hệ thống. Ví dụ, đơn bán tạo trên website có thể cần kiểm tra khách hàng, giá, khuyến mại, tồn khả dụng, hạn mức tín dụng, giao hàng, hóa đơn và thanh toán.

### 2.1. Câu hỏi khảo sát

| Chủ đề | Câu hỏi cần trả lời |
|---|---|
| Business trigger | Sự kiện nào bắt đầu luồng: tạo đơn, xác nhận thanh toán, xuất kho hay hoàn tất sản xuất? |
| Business outcome | Kết quả cuối cùng cần đạt là gì và ai xác nhận? |
| System of record | Hệ thống nào có quyền tạo/sửa từng loại dữ liệu? |
| Data ownership | Ai chịu trách nhiệm về khách hàng, giá, tồn, lệnh sản xuất, hóa đơn và thanh toán? |
| Volume | Bao nhiêu giao dịch mỗi giờ/ngày, có đỉnh theo mùa hoặc chiến dịch không? |
| Latency | Cần phản hồi tức thời, vài phút hay chạy theo lô? |
| Availability | Hệ thống nào phải sẵn sàng để giao dịch tiếp tục? |
| Failure impact | Nếu một hệ thống dừng, giao dịch được giữ, từ chối hay chuyển sang quy trình dự phòng? |
| Security | Dữ liệu nào nhạy cảm, ai được gọi, xác thực và audit ra sao? |
| Reconciliation | Làm sao chứng minh số gửi, số nhận, số thành công và số tiền khớp? |
| Ownership | Ai hỗ trợ L1/L2/L3 và nhà cung cấp nào tham gia? |

### 2.2. Lập danh mục tích hợp

Mỗi luồng cần có Integration ID ổn định và tối thiểu các trường:

| Trường | Nội dung |
|---|---|
| Integration ID/name | Mã và tên luồng |
| Business process | O2C, P2P, Inventory, Manufacturing, R2R, Treasury… |
| Source / target | Hệ thống nguồn và hệ thống đích |
| Trigger | API request, event, schedule, file arrival hoặc thao tác người dùng |
| Data objects | Customer, product, order, shipment, inventory, payment… |
| Direction | Inbound, outbound hoặc bidirectional |
| Pattern | Synchronous API, asynchronous event, queue, batch/file |
| Frequency/volume | Tần suất, số lượng bình thường và đỉnh |
| Latency target | Mục tiêu thời gian xử lý |
| Criticality | Critical, High, Medium, Low |
| Security classification | Dữ liệu công khai, nội bộ, mật hoặc nhạy cảm |
| Owner | Business, application, integration và support owner |
| Reconciliation | Control total, key, status và lịch đối soát |
| Recovery | Retry, replay, compensation, manual fallback |

Không tạo một dòng chung như “ERP tích hợp CRM”. Nếu có luồng customer master, lead/opportunity, sales order, invoice status và payment status với chiều dữ liệu, tần suất và owner khác nhau, cần mô tả riêng để kiểm soát được.

## 3. Mô hình kiến trúc tích hợp

### 3.1. Point-to-point

Hai hệ thống kết nối trực tiếp qua API, file hoặc connector. Mẫu này đơn giản khi số lượng luồng ít và ranh giới rõ. Khi số hệ thống tăng, kết nối chéo có thể tạo nhiều mapping trùng lặp, credential, retry logic và điểm giám sát riêng.

**Phù hợp:** một vài luồng ổn định, ít hệ thống, yêu cầu đơn giản, hai đội có thể phối hợp vận hành.

**Rủi ro:** phụ thuộc trực tiếp, khó thay hệ thống, logic mapping phân tán và khó có một góc nhìn tổng thể.

### 3.2. Hub-and-spoke hoặc integration platform

Các hệ thống kết nối qua một nền tảng trung gian, chẳng hạn integration platform, API management hoặc middleware. Nền tảng có thể quản lý routing, mapping, orchestration, queue, retry, monitoring và bảo mật.

**Phù hợp:** nhiều hệ thống, nhiều luồng, cần chuẩn hóa và quản lý tập trung.

**Rủi ro:** nền tảng trở thành thành phần quan trọng; cần capacity, HA, DR, quản trị phiên bản, kỹ năng vận hành và kế hoạch tránh phụ thuộc nhà cung cấp.

### 3.3. Event-driven architecture

Hệ thống phát sự kiện khi một thay đổi nghiệp vụ xảy ra; các consumer đăng ký nhận sự kiện và xử lý độc lập. Ví dụ, khi đơn bán được xác nhận, ERP phát sự kiện SalesOrderConfirmed để WMS chuẩn bị xử lý và hệ thống phân tích cập nhật dữ liệu.

Mô hình sự kiện giúp giảm phụ thuộc thời gian thực giữa các ứng dụng và hỗ trợ nhiều consumer. Tuy nhiên, cần thiết kế event schema, versioning, ordering, replay, duplicate handling và eventual consistency.

### 3.4. Kiến trúc tham khảo

~~~mermaid
flowchart LR
    CRM[CRM] --> APIM[API Management]
    WEB[E-commerce] --> APIM
    WMS[WMS] --> APIM
    MES[MES] --> APIM
    BANK[Bank / Payment] --> APIM
    APIM --> INT[Integration Platform]
    INT --> Q[Event Bus / Queue]
    INT --> ERP[ERP Core]
    Q --> ERP
    Q --> WMS
    Q --> MES
    Q --> BI[Analytics / Data Platform]
    INT --> OBS[Logs / Metrics / Traces]
    ERP --> OBS
    OBS --> OPS[Integration Operations]
~~~

Sơ đồ là mô hình khái niệm. Kiến trúc as-built phải chỉ rõ hệ thống, môi trường, giao thức, ranh giới mạng, owner, phiên bản và điểm lưu trữ dữ liệu thực tế. Không đưa secret hoặc thông tin truy cập nhạy cảm vào sơ đồ chia sẻ rộng.

## 4. Chọn mẫu trao đổi dữ liệu

Không có một mẫu duy nhất phù hợp cho mọi luồng. Cần cân bằng độ trễ, khối lượng, độ tin cậy, khả năng phục hồi, trải nghiệm người dùng và chi phí vận hành.

| Mẫu | Đặc điểm | Phù hợp | Lưu ý |
|---|---|---|---|
| Synchronous API | Bên gọi chờ phản hồi trong cùng request | Tra cứu giá, kiểm tra trạng thái, xác nhận thao tác ngắn | Timeout, latency, dependency availability |
| Asynchronous API/job | Gửi yêu cầu, nhận mã tiếp nhận rồi truy vấn trạng thái | Tác vụ dài, xử lý nhiều bước | Cần correlation ID và trạng thái job |
| Event/message | Phát sự kiện, consumer xử lý sau | Đồng bộ thay đổi, fan-out, giảm coupling | Eventual consistency, duplicate, ordering |
| Queue | Giữ thông điệp đến khi consumer xử lý | Chống mất thông điệp, điều tiết tải | Backlog, retry, dead-letter |
| File/batch | Trao đổi file theo lịch hoặc khi file sẵn sàng | Sao kê, bảng giá, dữ liệu khối lượng lớn | Cutoff, file naming, checksum, duplicate file |
| Database replication | Sao chép dữ liệu giữa kho hoặc hệ thống | Một số nhu cầu phân tích/đồng bộ được kiểm soát | Coupling schema, quyền và tính nhất quán |

### 4.1. Khi nào dùng API đồng bộ?

Dùng khi người dùng hoặc hệ thống cần phản hồi ngay để quyết định bước tiếp theo, ví dụ kiểm tra mã khách hàng hoặc tra cứu tình trạng đơn. Không dùng request đồng bộ kéo dài cho tác vụ có thể mất nhiều phút, tải lớn hoặc phụ thuộc nhiều hệ thống không ổn định.

API cần timeout hữu hạn, giới hạn payload, xác thực, quota/rate limit, version và mã lỗi có ý nghĩa. Nếu thao tác có thể tạo giao dịch, phải có idempotency hoặc cơ chế kiểm tra trạng thái trước khi gửi lại.

### 4.2. Khi nào dùng event/queue?

Dùng khi không cần phản hồi hoàn tất ngay, khi một sự kiện cần nhiều consumer hoặc khi muốn tách thời gian hoạt động giữa nguồn và đích. Ví dụ ERP phát sự kiện GoodsReceiptPosted để WMS, hệ thống chất lượng và data platform xử lý độc lập.

Consumer cần chịu được message đến trễ, lặp hoặc sai thứ tự trong phạm vi kiến trúc. Không mặc định queue bảo đảm exactly-once ở mọi lớp; thường phải thiết kế xử lý idempotent ở consumer và lưu trạng thái đã xử lý.

### 4.3. Khi nào dùng file/batch?

Dùng cho sao kê ngân hàng, bảng giá, dữ liệu lịch sử hoặc giao dịch số lượng lớn theo cửa sổ. Cần quy định encoding, delimiter, schema, file name, checksum, encryption, chữ ký nếu áp dụng, số dòng, control total, cutoff, xử lý file lặp và lưu trữ.

Không coi file đã được chuyển lên thư mục đích là đã được xử lý. Cần acknowledgement hoặc processing report thể hiện số dòng accepted/rejected và trạng thái cuối.

## 5. Data contract và mô hình dữ liệu tích hợp

**Data contract** là thỏa thuận có phiên bản giữa producer và consumer về cấu trúc, ý nghĩa, điều kiện, quyền và cách xử lý dữ liệu. Một API có schema hợp lệ nhưng không thống nhất ý nghĩa trường vẫn có thể gây sai nghiệp vụ.

### 5.1. Thành phần data contract

- Tên interface và mục đích nghiệp vụ.
- Producer, consumer và data owner.
- Schema, field name, data type, format và đơn vị.
- Required/optional theo điều kiện.
- Mã tham chiếu và quy tắc mapping.
- Semantics: ý nghĩa của trạng thái, ngày, số tiền, số lượng.
- Version và chính sách tương thích.
- Authentication/authorization và phân loại dữ liệu.
- Timeout, retry, idempotency và error response.
- Ordering, delivery guarantee và retention.
- Reconciliation key và cách xác nhận hoàn tất.

### 5.2. Ví dụ hợp đồng đơn bán

| Trường | Kiểu/định dạng | Bắt buộc | Ý nghĩa và quy tắc |
|---|---|---|---|
| sourceSystem | String | Có | Mã hệ thống gửi |
| sourceOrderId | String | Có | ID đơn duy nhất trong nguồn |
| idempotencyKey | String | Có | Khóa chống tạo trùng |
| legalEntity | String | Có | Pháp nhân ERP nhận đơn |
| customerSourceId | String | Có | Khóa khách hàng nguồn |
| customerErpId | String | Theo mapping | Mã business partner ERP |
| orderDate | Date/time | Có | Ngày tạo đơn, kèm timezone nếu là timestamp |
| currency | ISO currency code | Có | Đồng tiền giao dịch |
| lines | Array | Có | Dòng hàng, mã hàng, UoM, quantity, price |
| requestedDeliveryDate | Date | Theo điều kiện | Ngày yêu cầu giao |
| salesChannel | Code | Có | Kênh bán đã được mapping |
| status | Enum | Có | Trạng thái theo state model |
| correlationId | String | Có | Mã truy vết xuyên hệ thống |

Tên trường chỉ mang tính minh họa. Schema thật cần có quy tắc precision, timezone, rounding, nullability, enum values, max length và cách xử lý trường mới.

### 5.3. Ngày và múi giờ

Trong tích hợp ERP, ngày chứng từ, ngày hạch toán, ngày giao hàng và timestamp sự kiện có ý nghĩa khác nhau. Cần phân biệt:

- Date-only: ngày nghiệp vụ không mang giờ.
- Timestamp: thời điểm sự kiện cần timezone hoặc quy tắc chuẩn hóa.
- Posting date: ngày ghi sổ và chịu kiểm soát kỳ.
- Effective date: ngày hiệu lực của master/configuration.

Không chuyển một timestamp sang ngày địa phương mà không xác định timezone nguồn/đích; có thể làm sự kiện rơi sang ngày hoặc kỳ khác.

## 6. Source of truth và quyền sở hữu dữ liệu

Mỗi thuộc tính cần có nguồn có thẩm quyền. Một hệ thống có thể là nguồn customer legal identity, trong khi CRM là nguồn sales contact và ERP là nguồn số dư công nợ.

### 6.1. Ma trận ownership tham khảo

| Đối tượng/thuộc tính | Nguồn có thẩm quyền có thể chọn | Hệ thống tiêu thụ |
|---|---|---|
| Customer legal identity | Quy trình customer master được duyệt/ERP MDM | CRM, e-commerce, ERP |
| Lead/opportunity/contact | CRM | ERP khi chuyển thành khách hàng/đơn |
| Product catalog và nội dung web | PIM/e-commerce hoặc ERP theo thiết kế | Website, CRM, ERP |
| Giá bán và điều kiện thương mại | ERP/pricing engine theo chính sách | CRM, e-commerce |
| Inventory available-to-promise | ERP/WMS theo kiến trúc và thời điểm chốt | Website, CRM |
| Warehouse task/location | WMS | ERP, MES |
| Production order và BOM/routing | ERP/MES theo phân công ownership | MES, ERP |
| Quality result | QMS/MES theo quy trình | ERP, WMS |
| Payment settlement | Ngân hàng/payment provider và ERP ledger | ERP, e-commerce |
| Bank account master | Treasury/Finance theo quy trình xác minh | ERP, payment platform |

Đây là gợi ý; phải chốt ownership theo từng trường, không chỉ theo đối tượng. Nếu hai hệ thống cùng được phép sửa một trường, phải có quy tắc ưu tiên, version, conflict resolution và audit.

### 6.2. Đồng bộ một chiều và hai chiều

Một chiều phù hợp khi một hệ thống sở hữu dữ liệu và các hệ thống khác chỉ tiêu thụ. Hai chiều chỉ nên dùng khi cả hai phía thực sự cần cập nhật dữ liệu, có quy tắc xử lý xung đột và tránh vòng lặp đồng bộ.

Ví dụ, ERP gửi product price sang e-commerce; website không tự sửa giá chuẩn. Ngược lại, e-commerce gửi đơn hàng mới về ERP. Nếu website gửi lại trạng thái đơn đã nhận từ ERP, cần xác định đó là acknowledgement hay một cập nhật trạng thái độc lập.

### 6.3. Conflict resolution

Khi hai hệ thống cùng sửa một thuộc tính, cần chọn một trong các cách:

- Một nguồn có thẩm quyền ghi đè các nguồn khác.
- Dùng version hoặc timestamp có quy tắc rõ, kèm kiểm tra clock skew.
- Đưa xung đột vào hàng đợi steward xử lý.
- Dùng merge rule theo từng thuộc tính nếu có thể xác định nguồn đúng.

Không chọn “bản cập nhật đến sau cùng” một cách mặc định nếu hệ thống có thể gửi lại dữ liệu cũ hoặc timestamp không đồng bộ.

## 7. Tích hợp CRM với ERP

CRM quản lý lead, cơ hội, hoạt động bán hàng, thông tin liên hệ và pipeline. ERP quản lý khách hàng giao dịch, giá/điều kiện, đơn bán, giao hàng, hóa đơn, công nợ và ghi nhận tài chính. Ranh giới phải rõ để tránh tạo hai khách hàng hoặc hai đơn bán cho cùng một giao dịch.

### 7.1. Luồng dữ liệu thường gặp

- CRM gửi customer/prospect đã được duyệt sang ERP để tạo business partner.
- CRM gửi sales order hoặc yêu cầu báo giá sang ERP.
- ERP trả mã khách hàng, mã đơn ERP, trạng thái xác nhận và thông tin giao hàng.
- ERP gửi invoice, payment status và open balance phù hợp quyền truy cập về CRM.
- CRM gửi sales forecast hoặc opportunity data sang hệ thống planning/analytics nếu cần.

### 7.2. Kiểm soát quan trọng

1. Customer matching theo legal identifier và phạm vi pháp nhân.
2. Phân biệt prospect, customer active, blocked và customer đã ngừng giao dịch.
3. Mapping sales organization, channel, division, currency, payment term và tax context.
4. Không cho CRM tự tạo mã ERP mới nếu customer master workflow yêu cầu phê duyệt.
5. Xử lý credit block, price condition và tồn khả dụng theo nguồn chuẩn.
6. Đồng bộ trạng thái đơn theo state model đã thống nhất.
7. Không gửi dữ liệu công nợ hoặc thông tin cá nhân rộng hơn quyền người dùng CRM.

### 7.3. Ví dụ luồng đơn hàng

~~~mermaid
sequenceDiagram
    participant CRM
    participant INT as Integration
    participant ERP
    participant WMS
    CRM->>INT: Gửi sales order + sourceOrderId
    INT->>INT: Validate customer, mapping và idempotency
    INT->>ERP: Tạo sales order
    ERP-->>INT: ERP order ID / accepted hoặc rejected
    INT-->>CRM: Trả kết quả tiếp nhận
    ERP->>INT: Phát sự kiện order confirmed
    INT->>WMS: Yêu cầu thực hiện giao hàng
    WMS-->>INT: Pick/pack/ship status
    INT->>ERP: Cập nhật delivery/fulfillment
    INT-->>CRM: Cập nhật trạng thái giao hàng
~~~

Nếu ERP đã tạo đơn nhưng phản hồi về CRM bị mất, retry phải dùng cùng idempotency key. Integration cần tra cứu giao dịch đã tạo để trả lại ERP order ID thay vì tạo đơn thứ hai.

## 8. Tích hợp thương mại điện tử

E-commerce thường có lưu lượng biến động lớn, nhiều đơn nhỏ, khuyến mại, thanh toán trực tuyến và yêu cầu cập nhật tồn kho nhanh. ERP cần kiểm soát đơn hợp lệ, giá, thuế, khách hàng, tồn khả dụng và chứng từ kế toán.

### 8.1. Các luồng chính

| Luồng | Chiều thường gặp | Nội dung |
|---|---|---|
| Product/catalog | ERP/PIM → Website | Mã, mô tả, thuộc tính, trạng thái bán |
| Price/promotion | Pricing/ERP → Website | Giá, currency, điều kiện và thời gian hiệu lực |
| Availability | ERP/WMS → Website | ATP, stock status, thời điểm cập nhật |
| Customer/order | Website → ERP | Khách, địa chỉ, dòng hàng, thuế, vận chuyển |
| Payment authorization/capture | Payment provider ↔ E-commerce/ERP | Trạng thái thanh toán, mã tham chiếu |
| Shipment/return | ERP/WMS → Website | Giao hàng, tracking, hoàn hàng |
| Refund/settlement | Payment provider → ERP | Hoàn tiền, phí, đối soát thanh toán |

### 8.2. Giá và tồn khả dụng

Không nên để website tự tính giá bằng logic khác ERP nếu giá chuẩn và điều kiện thuế được quản lý ở ERP hoặc pricing engine. Cần xác định nguồn giá, currency, thuế đã gồm/chưa gồm, hiệu lực, promotion stacking và rounding.

Tồn kho có thể thay đổi nhanh giữa lúc website hiển thị và lúc đơn được xác nhận. Cần định nghĩa available-to-promise, safety stock, reservation, oversell policy và thời điểm xác nhận. Nếu website chỉ nhận snapshot tồn định kỳ, không trình bày nó như số lượng đảm bảo có thể giao ngay.

### 8.3. Thanh toán và đơn hàng

Tách rõ authorization, capture, settlement, refund và chargeback. Một trạng thái “Paid” ở website không luôn tương đương đã nhận tiền vào tài khoản ngân hàng hoặc đã hạch toán doanh thu. ERP cần mapping trạng thái theo quy tắc tài chính và đối soát settlement.

Đơn hàng có thể được tạo trước khi thanh toán hoàn tất, hoặc chỉ được release sau khi payment authorization thành công. Đây là quyết định nghiệp vụ phải được phê duyệt; không để integration tự suy luận.

## 9. Tích hợp WMS/kho với ERP

ERP thường quản lý tồn kho và giá trị kế toán; WMS quản lý vị trí, tác vụ kho, picking, packing, handling unit và hoạt động vật lý. Phân công ownership phụ thuộc kiến trúc: có doanh nghiệp để WMS sở hữu chi tiết bin/lot, trong khi ERP sở hữu valuation và sổ cái.

### 9.1. Luồng dữ liệu thường gặp

- ERP gửi inbound delivery hoặc purchase order đã được duyệt sang WMS.
- WMS xác nhận receipt, putaway, pick, pack, ship, transfer và count.
- WMS trả kết quả movement và số lượng thực tế về ERP.
- ERP gửi material, UoM, batch rules, plant, storage location và trạng thái master.
- WMS gửi inventory snapshot hoặc transaction feed để đối soát.

### 9.2. Kiểm soát tồn kho

- Material ID và UoM phải mapping đúng; conversion không được suy đoán.
- Plant, storage location, warehouse, bin và ownership phải rõ.
- Batch/serial, expiry date, quality status và blocked stock phải được giữ nếu quy trình yêu cầu.
- Mỗi movement cần event ID, source document, quantity, UoM và timestamp.
- Retry không được post movement hai lần.
- Reversal/return phải tham chiếu movement gốc và dùng quy tắc đảo hợp lệ.
- Quantity và value phải đối soát với valuation và GL theo thiết kế.

### 9.3. Ví dụ nhận hàng

~~~mermaid
sequenceDiagram
    participant ERP
    participant INT as Integration
    participant WMS
    ERP->>INT: Gửi inbound delivery
    INT->>WMS: Tạo nhiệm vụ nhận hàng
    WMS->>WMS: Nhận, kiểm đếm, kiểm tra chất lượng
    WMS-->>INT: Receipt event + quantity + lot
    INT->>ERP: Ghi nhận goods receipt
    ERP-->>INT: Material document ID
    INT-->>WMS: Xác nhận đã ghi sổ
~~~

Nếu WMS đã nhận hàng nhưng ERP tạm thời không khả dụng, WMS cần giữ trạng thái chờ ghi nhận và kiểm soát không phát lại như một receipt mới. Khi ERP phục hồi, consumer kiểm tra event ID và kết quả post trước khi retry.

## 10. Tích hợp MES/sản xuất

MES điều hành thực thi sản xuất ở tầng nhà máy; ERP thường quản lý kế hoạch, nhu cầu vật tư, lệnh sản xuất, định mức, costing và ghi nhận tài chính. Ranh giới cần xác định rõ để không có hai hệ thống cùng phát hành hoặc đóng lệnh theo quy tắc khác nhau.

### 10.1. Các luồng chính

- ERP gửi production order, BOM/routing reference, material và work center context sang MES.
- MES trả xác nhận bắt đầu/kết thúc, sản lượng tốt, phế phẩm, thời gian và tiêu hao thực tế.
- MES gửi quality result hoặc trạng thái hold/release theo quyền sở hữu đã thống nhất.
- ERP ghi nhận goods issue, confirmation, goods receipt và variance.
- ERP gửi thay đổi lệnh, priority hoặc ngày kế hoạch theo state model.

### 10.2. Kiểm soát

- Production order ID phải duy nhất trong phạm vi pháp nhân/plant.
- Version BOM/routing phải được xác định theo ngày hiệu lực hoặc order release.
- Đơn vị đo, scrap, yield và conversion phải thống nhất.
- MES không được xác nhận vượt số lượng hoặc trạng thái mà ERP cho phép nếu không có tolerance được duyệt.
- Reversal/partial confirmation cần giữ tham chiếu.
- Phân biệt planned quantity, started quantity, confirmed good quantity và scrap quantity.
- Kiểm soát thứ tự sự kiện khi start, pause, complete và close đến trễ.

### 10.3. Sự kiện đến sai thứ tự

Nếu sự kiện ProductionCompleted đến trước ProductionStarted do mạng hoặc queue, consumer không nên cập nhật trạng thái một cách mù quáng. Cần state machine, event sequence/version, timestamp có quy tắc và hàng đợi ngoại lệ để xử lý sự kiện thiếu hoặc sai thứ tự.

## 11. Tích hợp ngân hàng và thanh toán

Tích hợp ngân hàng liên quan trực tiếp tới tiền, tài khoản, quyền phê duyệt và dữ liệu nhạy cảm. Cần tách quy trình gửi lệnh thanh toán, xác nhận tiếp nhận, kết quả xử lý, sao kê và đối soát.

### 11.1. Luồng thanh toán đi

1. ERP tạo payment proposal theo công nợ đến hạn.
2. Người có thẩm quyền review và phê duyệt theo hạn mức/SoD.
3. Hệ thống tạo payment instruction theo định dạng ngân hàng hỗ trợ.
4. File hoặc API được ký/xác thực và gửi qua kênh bảo mật.
5. Ngân hàng trả acknowledgement, trạng thái accepted/rejected và mã tham chiếu.
6. Kết quả thanh toán được cập nhật vào ERP theo quy trình.
7. Sao kê được nhận, đối chiếu với payment và bank GL.

### 11.2. Luồng tiền vào

Ngân hàng hoặc payment provider gửi statement/transaction feed. ERP hoặc treasury system matching theo account, amount, currency, value date, reference, payer/payee và rule đã duyệt. Khoản không tự động match phải vào exception queue để kiểm tra; không tự gán vào khách hàng chỉ dựa trên số tiền.

### 11.3. Kiểm soát an toàn

- Dùng kênh và định dạng được ngân hàng chấp thuận.
- Mã hóa dữ liệu khi truyền và lưu; ký số hoặc xác thực thông điệp khi yêu cầu.
- Quản lý certificate, key, secret và rotation có owner.
- Phân tách người tạo, người duyệt và người phát hành thanh toán.
- Kiểm tra thay đổi bank account của nhà cung cấp theo quy trình độc lập.
- Chống gửi trùng bằng payment instruction ID và kiểm tra trạng thái.
- Đối soát tổng số lệnh, tổng tiền, currency, phí và giao dịch bị từ chối.
- Che/mask thông tin tài khoản trong log và báo cáo vận hành.

Không xem acknowledgement kỹ thuật là bằng chứng tiền đã được chuyển thành công. Phải phân biệt ngân hàng đã nhận file, chấp nhận lệnh, thực thi thanh toán và ghi nhận settlement.

## 12. Tích hợp hóa đơn điện tử, thuế và dịch vụ bên ngoài

Các dịch vụ hóa đơn điện tử, thuế, chữ ký số, vận chuyển, định danh và cổng thanh toán thường có quy trình trạng thái riêng. Cần xác định trạng thái nào được xem là tạo thành công, phát hành, ký, gửi cơ quan/đối tác, bị từ chối hoặc được thay thế/điều chỉnh.

### 12.1. Hóa đơn điện tử

- ERP gửi dữ liệu hóa đơn và tham chiếu chứng từ nguồn.
- Dịch vụ kiểm tra schema, mã số, thuế, chữ ký và điều kiện phát hành.
- Nhà cung cấp trả invoice ID, serial/number, trạng thái và lỗi.
- ERP lưu tham chiếu và trạng thái; xử lý phát hành lại, điều chỉnh hoặc thay thế theo quy trình hợp lệ.

Không tạo hóa đơn mới chỉ vì phản hồi bị timeout. Tra cứu theo request ID hoặc khóa nghiệp vụ để xác định hóa đơn đã phát hành chưa.

### 12.2. Vận chuyển

- ERP/WMS gửi shipment request, địa chỉ, kiện hàng, khối lượng và dịch vụ.
- Carrier trả tracking ID, pickup, in-transit, delivered, failed hoặc return status.
- Cần mapping trạng thái carrier về state model nội bộ; lưu timestamp, timezone và proof-of-delivery nếu áp dụng.

### 12.3. Quản lý phụ thuộc bên ngoài

Với mỗi provider, ghi API/version, quota, service window, support contact, certificate expiry, data retention, SLA, sandbox/test environment và kế hoạch khi dịch vụ gián đoạn. Không để một dịch vụ bên ngoài là điểm lỗi không có workaround hoặc phương án xử lý thủ công được phê duyệt.

## 13. Mapping dữ liệu và chuẩn hóa mã

Hai hệ thống có thể dùng mã khác nhau cho cùng đối tượng hoặc cùng một trường có ý nghĩa khác nhau. Mapping phải dựa trên data contract và source of truth.

### 13.1. Các loại mapping

- **Identifier mapping:** source customer/product/order ID sang ERP ID.
- **Code mapping:** payment term, tax code, country, currency, status, reason code.
- **Organizational mapping:** company, sales organization, plant, warehouse, cost center.
- **UoM/currency mapping:** đơn vị đo, hệ số quy đổi và đồng tiền.
- **Status mapping:** trạng thái nguồn sang state model đích.
- **Value transformation:** chuẩn hóa địa chỉ, định dạng ngày, decimal separator hoặc mã.

### 13.2. Crosswalk cần có

| Trường | Ý nghĩa |
|---|---|
| Mapping ID/version | Mã và phiên bản |
| Source system/entity | Hệ thống, đối tượng và phạm vi nguồn |
| Source value | Mã/giá trị nguồn |
| Target system/entity | Hệ thống và đối tượng đích |
| Target value | Mã/giá trị đích |
| Conditions | Pháp nhân, loại giao dịch, kênh hoặc ngày hiệu lực |
| Transformation | Chuẩn hóa hoặc công thức chuyển đổi |
| Effective from/to | Thời gian áp dụng |
| Owner/approver | Người chịu trách nhiệm và duyệt |
| Exception handling | Cách xử lý khi không tìm thấy mapping |

### 13.3. Không dùng default tùy tiện

Nếu không có mapping customer, product, tax code hoặc bank account, không tự gán giá trị chung để làm giao dịch qua. Tùy mức độ, từ chối, giữ pending hoặc chuyển exception có owner. Default chỉ hợp lệ khi đã có quy tắc, phạm vi, người duyệt và bằng chứng.

## 14. State model và đồng bộ trạng thái

Một lỗi thường gặp là hai hệ thống dùng cùng từ “Completed” nhưng có ý nghĩa khác nhau. Ví dụ, website coi đơn hoàn tất khi thanh toán thành công; ERP chỉ coi hoàn tất sau giao hàng và ghi nhận hóa đơn.

### 14.1. Xây dựng state model

Mỗi đối tượng cần xác định:

- Trạng thái và định nghĩa nghiệp vụ.
- Sự kiện được phép chuyển trạng thái.
- Trạng thái trước/sau và điều kiện.
- Hệ thống có quyền phát sinh chuyển đổi.
- Các trạng thái terminal, canceled, reversed hoặc reopened.
- Xử lý sự kiện đến trễ, lặp hoặc không hợp lệ.

### 14.2. Ví dụ state model đơn hàng

| Trạng thái nội bộ | Nguồn sự kiện | Hệ thống chịu trách nhiệm | Ý nghĩa |
|---|---|---|---|
| Draft | OrderCreated | E-commerce/CRM | Đơn mới, chưa xác nhận |
| Submitted | OrderSubmitted | E-commerce | Đã gửi ERP |
| Accepted | ERPOrderCreated | ERP | ERP đã tạo chứng từ |
| Confirmed | ERPOrderConfirmed | ERP | Đã qua kiểm tra và xác nhận |
| Allocated | StockAllocated | ERP/WMS theo thiết kế | Đã phân bổ hàng |
| Shipped | ShipmentDispatched | WMS/Carrier | Đã xuất giao |
| Delivered | DeliveryConfirmed | Carrier/WMS | Đã xác nhận giao |
| Invoiced | InvoiceIssued | ERP/e-invoice service | Đã phát hành hóa đơn |
| Closed | OrderClosed | ERP | Hoàn tất theo quy tắc |
| Rejected/Cancelled | Rejection/Cancel event | Hệ thống có thẩm quyền | Bị từ chối/hủy |

State model thực tế có thể có partial shipment, backorder, return, refund và nhiều invoice. Không ép mọi trường hợp vào một trạng thái tuyến tính nếu quy trình cho phép nhiều nhánh.

### 14.3. Event version và ordering

Mỗi event nên có event ID, aggregate/business key, version hoặc sequence, occurred-at timestamp và correlation ID. Consumer cần kiểm tra version để tránh áp dụng event cũ sau event mới. Nếu không thể bảo đảm ordering ở transport, phải thiết kế state transition có điều kiện.

## 15. Reliability: idempotency, retry, timeout và dead-letter

Tích hợp phân tán luôn có khả năng mất phản hồi, gửi lại, xử lý chậm hoặc một phía đã commit trong khi phía kia chưa biết kết quả. Thiết kế phải giả định các tình huống này sẽ xảy ra.

### 15.1. Idempotency

Một thao tác idempotent khi thực hiện lặp lại cùng yêu cầu không tạo thêm hiệu ứng nghiệp vụ ngoài dự kiến. Với tạo đơn, thanh toán hoặc goods receipt, cần khóa duy nhất ổn định:

- Source system.
- Source event/order/document ID.
- Entity hoặc phạm vi cần phân biệt.
- Operation type nếu cùng ID có nhiều hành động khác nhau.

Lưu trạng thái xử lý và target document ID. Khi nhận lại cùng khóa, trả trạng thái/kết quả đã có thay vì tạo giao dịch mới. Cần định nghĩa thời gian lưu idempotency key phù hợp vòng đời giao dịch.

### 15.2. Retry

Retry chỉ phù hợp với lỗi tạm thời như timeout, throttling hoặc dịch vụ tạm không khả dụng. Dùng exponential backoff, jitter, giới hạn số lần và phân loại lỗi:

- Transient: có thể retry tự động.
- Permanent/business validation: không retry cho tới khi dữ liệu được sửa.
- Authentication/authorization: dừng và escalation; không lặp vô hạn.
- Unknown outcome: tra cứu trạng thái bằng idempotency key trước khi retry.

Không retry liên tục với cùng tốc độ khi hệ thống đích đang quá tải; điều đó có thể làm sự cố nặng hơn.

### 15.3. Dead-letter và replay

Thông điệp vượt số lần retry hoặc không thể xử lý được chuyển vào dead-letter/quarantine queue kèm nguyên nhân, payload reference và correlation ID. Replay phải có:

- Người được phép thực hiện.
- Điều kiện trước khi replay.
- Kiểm tra trạng thái giao dịch đích.
- Idempotency và chống ghi trùng.
- Giới hạn số lượng và tốc độ replay.
- Audit người thao tác, thời gian và kết quả.

Không xóa dead-letter để làm giảm backlog; không replay hàng loạt khi chưa biết thông điệp nào đã được commit.

### 15.4. Timeout và trạng thái không xác định

Timeout không chứng minh giao dịch thất bại. Nếu ERP đã commit nhưng response bị mất, phía gọi chỉ thấy timeout. Cần query theo source key/idempotency key, kiểm tra target document và sau đó quyết định trả kết quả cũ hay gửi lại.

## 16. Xử lý lỗi và thiết kế bù trừ nghiệp vụ

Một workflow nhiều hệ thống không phải lúc nào cũng có distributed transaction để rollback tất cả cùng lúc. Thay vào đó, cần xác định các bước đã commit và hành động bù hợp lệ.

### 16.1. Phân loại lỗi

| Nhóm lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Validation | Customer không tồn tại, tax code sai | Reject, sửa dữ liệu và gửi lại |
| Connectivity | API/endpoint không phản hồi | Retry có giới hạn, kiểm tra trạng thái |
| Authentication | Token hết hạn, certificate lỗi | Dừng, xử lý credential theo quy trình |
| Capacity | Rate limit, queue backlog | Throttle, backoff, scale theo kế hoạch |
| Mapping | Không có target code | Exception, owner xác nhận mapping |
| Business conflict | Đơn đã hủy nhưng vẫn nhận shipment | Quarantine, xử lý theo state model |
| Duplicate | Event được gửi nhiều lần | Idempotency, trả kết quả đã xử lý |
| Partial completion | ERP tạo đơn, WMS chưa nhận | Resume từ bước còn thiếu hoặc compensation |

### 16.2. Saga/compensation

Với quy trình nhiều bước, mỗi bước có thể có hành động bù. Ví dụ đặt hàng, giữ tồn, thu tiền và tạo giao hàng:

1. Tạo đơn ERP.
2. Giữ hàng ở WMS.
3. Xác nhận thanh toán.
4. Tạo shipment.

Nếu thanh toán thất bại sau khi giữ hàng, hệ thống có thể release reservation theo quy tắc. Nếu hàng đã giao, không thể chỉ xóa đơn; có thể cần return, refund hoặc credit note. Hành động bù phải là nghiệp vụ hợp lệ, có audit và phê duyệt.

~~~mermaid
flowchart TD
    A[Create order] --> B[Reserve inventory]
    B --> C[Authorize payment]
    C --> D[Create shipment]
    D --> E[Complete]
    B -->|Payment failed| R1[Release reservation]
    C -->|Shipment creation failed| R2[Retry or cancel authorization]
    D -->|Delivery exception| R3[Return / reschedule workflow]
~~~

Không gọi mọi hành động bù là rollback. Một credit note hoặc return là giao dịch nghiệp vụ mới có tham chiếu tới giao dịch gốc, không xóa lịch sử.

## 17. Bảo mật và phân quyền tích hợp

Tích hợp thường dùng service account hoặc ứng dụng gọi API thay mặt một hệ thống. Quyền phải giới hạn theo chức năng, dữ liệu và pháp nhân.

### 17.1. Kiểm soát bảo mật

- Mã hóa đường truyền bằng giao thức an toàn; bảo vệ dữ liệu lưu trữ.
- Dùng cơ chế xác thực được tổ chức phê duyệt như OAuth2, mutual TLS, signed message hoặc cơ chế tương đương.
- Phân quyền least privilege theo API, resource, operation và entity.
- Tách service account theo luồng hoặc chức năng; không dùng chung tài khoản admin.
- Quản lý secret/certificate trong kho bảo mật, có rotation và revoke.
- Ghi audit log cho truy cập, thay đổi quyền, phát hành và replay.
- Mask dữ liệu nhạy cảm trong log, trace, ticket và môi trường test.
- Kiểm tra IP/network boundary, rate limit và chống abuse.
- Rà quyền vendor và thu hồi quyền tạm sau dự án.

### 17.2. Phân tách nhiệm vụ

Người tạo payment file không nên tự phê duyệt và phát hành cùng giao dịch nếu chính sách yêu cầu SoD. Người có quyền replay message không mặc nhiên được sửa master data hoặc cấu hình mapping. Quyền vận hành phải phù hợp runbook và được rà soát định kỳ.

### 17.3. Dữ liệu thử nghiệm

Dùng dữ liệu giả lập hoặc dữ liệu đã mask trong DEV/TEST. Không sao chép thông tin tài khoản ngân hàng, thông tin cá nhân hoặc secret từ PROD sang môi trường thử nếu chưa có phê duyệt và biện pháp bảo vệ phù hợp.

## 18. Hiệu năng, khả dụng và khả năng mở rộng

Thiết kế tích hợp cần tính cả tải bình thường và tải đỉnh. Một API hoạt động tốt với 10 request/phút có thể thất bại khi chiến dịch thương mại điện tử tạo hàng nghìn request trong vài phút.

### 18.1. NFR cần xác định

| Chỉ tiêu | Câu hỏi |
|---|---|
| Throughput | Số message/request mỗi giây, phút hoặc giờ? |
| Peak factor | Tải đỉnh cao gấp bao nhiêu lần bình thường? |
| Latency | P95/P99 và thời gian xử lý end-to-end? |
| Availability | Mục tiêu khả dụng và cửa sổ bảo trì? |
| Recovery | RTO/RPO của integration platform và queue? |
| Backlog tolerance | Queue có thể tích lũy bao lâu và bao nhiêu message? |
| Payload size | Kích thước tối đa và giới hạn batch? |
| Rate limit | Quota của ERP, ngân hàng hoặc provider? |
| Retention | Thời gian lưu message, log và audit? |

### 18.2. Điều tiết tải

- Queue và consumer concurrency có giới hạn.
- Backpressure để tránh đẩy quá tải sang ERP.
- Batch size và commit size được kiểm thử.
- Rate limit và retry policy phối hợp với provider.
- Bulkhead/circuit breaker để lỗi một dependency không làm sập toàn luồng.
- Cache chỉ dùng cho dữ liệu phù hợp và có TTL/invalidation rõ.

Không cache giá, tồn kho hoặc trạng thái tài chính mà không xác định độ trễ chấp nhận được và cách invalidation. Dữ liệu cũ có thể dẫn tới bán hàng vượt tồn hoặc hiển thị trạng thái thanh toán sai.

## 19. Monitoring, logging, tracing và reconciliation

Một luồng tích hợp cần quan sát được từ nguồn tới đích. Chỉ biết API trả HTTP 200 không chứng minh giao dịch đã hoàn tất ở ERP.

### 19.1. Trường log tối thiểu

- Integration ID và version.
- Environment và service/component.
- Correlation ID, event/message ID và idempotency key (không chứa secret).
- Source business key và target document ID khi có.
- Event type, status, error code và retry count.
- Timestamp, timezone và processing duration.
- Kết quả validation và mapping version.

Không log toàn bộ payload nếu có dữ liệu nhạy cảm; dùng reference ID và cơ chế truy cập có kiểm soát.

### 19.2. Metrics cần theo dõi

| Metric | Mục đích |
|---|---|
| Request/message count | Lưu lượng vào/ra |
| Success/reject/error rate | Chất lượng xử lý |
| End-to-end latency | Thời gian hoàn tất nghiệp vụ |
| Queue depth/oldest age | Tắc nghẽn và thông điệp tồn |
| Retry/dead-letter count | Lỗi lặp và message cần can thiệp |
| Duplicate suppression count | Số lần phát hiện yêu cầu trùng |
| Reconciliation mismatch | Chênh lệch giữa nguồn và đích |
| Provider availability | Sức khỏe hệ thống ngoài |
| Business completion rate | Tỷ lệ giao dịch đạt trạng thái cuối |

### 19.3. Đối soát đầu-cuối

Với mỗi luồng, đối chiếu:

1. Số giao dịch được nguồn phát.
2. Số giao dịch integration platform tiếp nhận.
3. Số giao dịch được chuyển tới đích.
4. Số giao dịch accepted, rejected, pending và dead-letter.
5. Số chứng từ đích được tạo.
6. Tổng số lượng/giá trị theo currency, UoM, entity và kỳ.
7. Số giao dịch đã hoàn tất trạng thái nghiệp vụ.

Ví dụ, 1.000 đơn được website gửi, 1.000 message được nhận, nhưng chỉ 990 ERP orders được tạo; 10 còn lại phải có trạng thái và owner. Không được báo cáo “100% tích hợp thành công” chỉ vì 1.000 message đã được nhận vào queue.

## 20. Versioning và quản lý thay đổi interface

Producer và consumer có thể được nâng cấp độc lập. Thay đổi schema hoặc semantics mà không quản lý version sẽ làm consumer cũ lỗi hoặc hiểu sai dữ liệu.

### 20.1. Phân loại thay đổi

- **Backward-compatible:** thêm trường optional, giữ nguyên ý nghĩa và behavior cũ theo quy tắc version.
- **Breaking change:** đổi kiểu dữ liệu, xóa trường, đổi semantics, enum hoặc requiredness.
- **Behavioral change:** schema giữ nguyên nhưng trạng thái, thời điểm hoặc logic nghiệp vụ thay đổi.

### 20.2. Quy trình release contract

1. Tạo change ID và mô tả tác động.
2. Liệt kê producer/consumer và version đang dùng.
3. Đánh giá schema, mapping, security, performance và semantics.
4. Công bố contract mới và thời gian chuyển đổi.
5. Duy trì compatibility window hoặc adapter nếu cần.
6. Kiểm thử consumer contract, SIT và regression.
7. Triển khai theo thứ tự có kiểm soát.
8. Theo dõi consumer lỗi và retire version cũ sau khi xác nhận.

Không xóa enum hoặc đổi nghĩa trạng thái mà không thông báo consumer. Consumer nên xử lý unknown enum theo chính sách an toàn thay vì tự coi nó là trạng thái thành công.

## 21. Kiểm thử tích hợp SIT, UAT và performance

Kiểm thử cần bao phủ đường đi thành công, dữ liệu lỗi, lỗi kết nối, xử lý lặp, trạng thái đến trễ và đối soát.

### 21.1. SIT

- Schema, required field, type, enum, date/time và currency/UoM.
- Authentication, authorization, certificate và secret rotation.
- Mapping master/reference và organizational scope.
- Timeout, retry, rate limit, duplicate, out-of-order và dead-letter.
- Partial failure và compensation.
- Correlation ID, log, trace và alert.
- Count/value/status reconciliation.

### 21.2. UAT

- Key user xác nhận luồng nghiệp vụ đầu-cuối.
- Chủ dữ liệu xác nhận source of truth và mapping.
- Tài chính xác nhận payment, invoice, posting và reconciliation.
- Kho/sản xuất xác nhận quantity, location, lot, order và confirmation.
- Vận hành xác nhận runbook, replay, escalation và dashboard.

### 21.3. Bộ test tham khảo

| Test ID | Luồng | Kịch bản | Kết quả mong đợi |
|---|---|---|---|
| INT-CRM-01 | CRM → ERP | Customer hợp lệ tạo mới | Một BP đích, trả ERP ID về CRM |
| INT-CRM-02 | CRM → ERP | Customer trùng legal ID | Chặn hoặc dùng BP hiện có theo rule |
| INT-CRM-03 | CRM → ERP | Timeout sau khi ERP commit | Retry không tạo đơn/BP thứ hai |
| INT-EC-01 | E-commerce → ERP | Đơn có giá, thuế, tồn hợp lệ | ERP order và trạng thái trả đúng |
| INT-EC-02 | E-commerce → ERP | Gửi lại cùng order ID | Idempotent, một ERP order |
| INT-EC-03 | Payment provider | Authorization thành công nhưng capture pending | Trạng thái không bị coi là settled |
| INT-WMS-01 | ERP ↔ WMS | Goods receipt đúng quantity/UoM | Một material document đúng kho/lô |
| INT-WMS-02 | WMS → ERP | Retry receipt sau timeout | Không post movement trùng |
| INT-WMS-03 | WMS → ERP | Sai plant hoặc UoM | Reject/exception, không ghi sai tồn |
| INT-MES-01 | ERP ↔ MES | Production order phát hành | MES nhận đúng version BOM/routing |
| INT-MES-02 | MES → ERP | Confirmation đến sai thứ tự | State validation giữ giao dịch chờ |
| INT-BANK-01 | ERP → Bank | Payment instruction được nhận | Acknowledgement và ID tham chiếu được lưu |
| INT-BANK-02 | Bank → ERP | Statement có khoản chưa match | Exception queue, không tự gán sai đối tác |
| INT-EXT-01 | ERP ↔ e-invoice | Timeout sau phát hành | Tra cứu trạng thái, không phát hành trùng |
| INT-REL-01 | Queue | Consumer dừng, backlog tăng | Message được giữ và xử lý sau phục hồi |
| INT-SEC-01 | API | Token/role không hợp lệ | Từ chối, audit và alert phù hợp |
| INT-REC-01 | End-to-end | Nguồn gửi 1.000 giao dịch, đích chỉ tạo 990 | 10 mismatch được xác định và giao owner |

### 21.4. Performance và resilience test

Kiểm tra tải bình thường, tải đỉnh, burst, provider throttling, queue backlog, consumer restart, network partition và phục hồi sau DR. Đo end-to-end latency và business completion, không chỉ throughput của middleware.

## 22. Cutover và vận hành sau go-live

Tích hợp cần kế hoạch chuyển đổi riêng vì có thể phát sinh giao dịch đang xử lý ở nhiều hệ thống cùng lúc.

### 22.1. Cutover checklist

1. Chốt endpoint, environment, DNS/certificate, credentials và firewall.
2. Xác nhận source/target ownership và mapping version.
3. Chốt queue state, batch schedule và giao dịch đang pending.
4. Dừng hoặc chuyển routing theo kế hoạch; tránh gửi cùng giao dịch sang cả nguồn và đích.
5. Chụp snapshot và control total trước cutover.
6. Bật integration theo thứ tự phụ thuộc.
7. Chạy smoke test với giao dịch có thể truy vết.
8. Đối soát count, amount, quantity, status và target document IDs.
9. Theo dõi queue, retry, dead-letter và business completion.
10. Thu hồi quyền tạm, cập nhật runbook và sign-off vận hành.

### 22.2. Hypercare

Trong giai đoạn hỗ trợ tăng cường, theo dõi backlog, độ trễ, tỷ lệ reject, giao dịch pending, mismatch và ticket theo pháp nhân/quy trình. Mỗi luồng critical cần owner trực, vendor escalation và workaround đã được duyệt.

### 22.3. Rollback và forward recovery

Nếu một hệ thống đã nhận giao dịch nhưng hệ thống kia chưa xử lý, không chỉ tắt connector rồi cho rằng dữ liệu quay về trạng thái cũ. Cần xác định:

- Message nào đã được gửi, nhận và commit?
- Chứng từ nào đã được tạo?
- Có side effect như payment, shipment hoặc e-invoice không?
- Có thể replay an toàn hay cần compensation?
- Giao dịch nào phải giữ lại để xử lý sau khi phục hồi?

Với thanh toán, giao hàng và hóa đơn đã phát sinh, thường cần hành động nghiệp vụ bù trừ hoặc forward recovery thay vì xóa lịch sử. Quyết định phải theo playbook và có người có thẩm quyền ký.

## 23. Ownership, SLA và mô hình hỗ trợ

Tích hợp có nhiều bên tham gia; nếu không có owner cho từng chặng, incident dễ bị chuyển qua lại giữa ERP, middleware và provider.

| Vai trò | Trách nhiệm |
|---|---|
| Business/process owner | Xác định quy tắc, trạng thái, ngoại lệ và chấp nhận kết quả |
| Source system owner | Chất lượng dữ liệu, trigger và khả năng phát message |
| ERP application owner | Cấu hình, target validation, chứng từ và vận hành ERP |
| Integration owner | Routing, mapping, retry, queue, contract và reconciliation |
| Data owner/steward | Định danh, reference, source of truth và xử lý dữ liệu |
| Security/IAM | Identity, secret, permission, audit và incident bảo mật |
| Infrastructure/operations | Network, runtime, database, backup, monitoring và DR |
| Service desk/L1 | Tiếp nhận, phân loại và thu thập thông tin |
| L2/L3 | Chẩn đoán ứng dụng, middleware, code và platform |
| External provider/vendor | Hỗ trợ theo hợp đồng và service commitment |

### 23.1. SLA/OLA cần định nghĩa

- Service hours, timezone và hỗ trợ ngoài giờ.
- Response, restore/workaround và resolution target.
- Severity theo impact/urgency.
- Availability, latency và business completion target.
- Provider maintenance window và quota.
- Escalation contact và thông tin cần gửi.
- Reconciliation frequency và hạn xử lý mismatch.
- Cách đo, báo cáo và xử lý vi phạm.

Không dùng một SLA chung cho mọi luồng. Payment instruction, đồng bộ tồn kho và cập nhật mô tả sản phẩm có criticality, latency và giờ hỗ trợ khác nhau.

## 24. KPI và quản trị danh mục tích hợp

| KPI | Cách đo | Mục đích |
|---|---|---|
| Integration availability | Thời gian luồng hoạt động / thời gian đo | Khả dụng |
| Message success rate | Message xử lý thành công / message đủ điều kiện | Chất lượng xử lý |
| Business completion rate | Giao dịch đạt trạng thái cuối / giao dịch nguồn | Kết quả nghiệp vụ |
| End-to-end latency | Thời gian từ trigger đến kết quả đích | Độ trễ |
| Duplicate suppression | Số yêu cầu trùng được nhận diện và chặn | Hiệu quả idempotency |
| Retry rate | Message phải retry / message nhận | Độ ổn định dependency |
| Dead-letter aging | Tuổi message chưa xử lý trong dead-letter | Nợ vận hành |
| Reconciliation variance | Số lượng/giá trị/trạng thái chênh lệch | Tính toàn vẹn |
| Change failure rate | Thay đổi gây lỗi/rollback trên tổng change | Chất lượng release |
| Contract adoption | Tỷ lệ consumer dùng version được hỗ trợ | Quản trị version |

Mỗi KPI cần định nghĩa mẫu số, thời điểm, nguồn đo, owner và cách loại trừ. Không dùng message accepted làm đại diện cho business completion.

## 25. Tình huống thực hành: thiết kế tích hợp đa hệ thống cho đơn bán

**Bối cảnh giả định:** Doanh nghiệp phân phối dùng CRM để quản lý khách hàng và cơ hội; website nhận đơn thương mại điện tử; ERP quản lý khách hàng giao dịch, giá, đơn bán, công nợ và hóa đơn; WMS quản lý picking/packing/ship; ngân hàng/payment provider xử lý thanh toán. Đội dự án phải thiết kế luồng từ lúc khách đặt hàng tới khi giao hàng, phát hành hóa đơn và đối soát tiền.

### Dữ kiện nghiệp vụ

- CRM là nguồn quản lý lead, opportunity và sales contact.
- Quy trình customer master đã duyệt trong ERP là nguồn cấp mã khách hàng giao dịch.
- ERP/pricing engine là nguồn giá bán và điều kiện thuế đã phê duyệt.
- Website là nguồn tạo đơn online và lưu payment session.
- ERP là nơi tạo sales order và chứng từ kế toán.
- WMS là nơi quản lý bin, picking, packing và xác nhận xuất kho.
- Payment provider trả authorization/capture/refund; ngân hàng cung cấp settlement/statement.
- Đơn hàng phải chống ghi trùng theo source order ID và idempotency key.
- Một số giao dịch có thể được gửi lại sau timeout; ERP có thể đã commit nhưng phản hồi chưa về website.
- Website cần hiển thị trạng thái có ý nghĩa, không coi authorization là settlement.

### Bài tập

1. Vẽ sơ đồ hệ thống và xác định các interface riêng cần xây dựng.
2. Lập ma trận source of truth cho customer, product, price, inventory, order, shipment, invoice và payment.
3. Chọn API đồng bộ, event/queue hoặc batch cho từng luồng; giải thích độ trễ và khả năng phục hồi.
4. Đề xuất data contract tối thiểu cho sales order và shipment event.
5. Thiết kế state model từ Submitted tới Delivered/Invoiced/Closed, bao gồm Rejected, Cancelled và Partial shipment.
6. Xử lý trường hợp ERP đã tạo đơn nhưng website timeout; làm sao tránh đơn thứ hai?
7. Xử lý trường hợp WMS đã pick hàng nhưng ERP không nhận goods issue; trạng thái và đối soát nào cần có?
8. Thiết kế payment reconciliation phân biệt authorization, capture, settlement, refund và chargeback.
9. Đề xuất dashboard, alert và KPI cho đội vận hành.
10. Nêu các test SIT/UAT và điều kiện cutover.

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. Có thể tách customer master, product/price, order inbound, order status outbound, inventory availability, shipment request/status, invoice status và payment/settlement. Mỗi luồng có Integration ID, owner, contract và reconciliation riêng.
2. CRM sở hữu lead/opportunity/contact; quy trình ERP/MDM sở hữu customer trading ID; ERP/pricing engine sở hữu giá và thuế; ERP/WMS phân công ownership tồn theo kiến trúc, WMS sở hữu bin/pick/pack; ERP sở hữu sales order/invoice/accounting; WMS/carrier sở hữu shipment execution; payment provider/ngân hàng sở hữu trạng thái xử lý và settlement bên ngoài.
3. Customer/price lookup có thể cần API đồng bộ; order creation có thể dùng API nhận yêu cầu rồi xử lý async; order/shipment/payment status dùng event/queue; bank statement có thể batch/file hoặc API theo ngân hàng. Lựa chọn cuối dựa trên latency, volume, provider capability và NFR.
4. Sales order cần sourceSystem, sourceOrderId, idempotencyKey, legalEntity, customer ID, currency, order date, line item, product ID, UoM, quantity, unit price, tax context, channel, requested delivery date và correlation ID. Shipment event cần shipment ID, ERP order/delivery reference, plant/warehouse, item/quantity/UoM, lot/serial nếu áp dụng, carrier/tracking ID, status, occurred-at và event ID.
5. State model phải phân biệt tiếp nhận, ERP accepted/confirmed, allocated, partial shipment, shipped, delivered, invoiced và closed; reject/cancel/return/refund là nhánh riêng. Mỗi chuyển trạng thái có producer, điều kiện và terminal rule.
6. Retry cùng idempotency key. Integration tra cứu sourceOrderId/key trong ERP; nếu đã commit, trả ERP order ID và trạng thái hiện có về website; chỉ tạo mới khi xác nhận chưa tồn tại.
7. Giữ shipment/pick state ở WMS, tạo event có ID và trạng thái pending ERP posting. Khi ERP phục hồi, kiểm tra event ID và document status trước retry. Đối soát picked/shipped quantity với ERP goods issue; không tạo movement thứ hai.
8. Duy trì các trạng thái độc lập: authorization, capture, settlement, refund, chargeback. Đối chiếu payment reference, order, amount, currency, fee, value date và bank statement; khoản không match vào exception queue.
9. Theo dõi request/message volume, success/reject, latency, queue depth/oldest age, retry/dead-letter, ERP order creation, shipment status lag, payment mismatch và end-to-end completion. Alert phải có owner/runbook.
10. Test positive/negative mapping, duplicate order, timeout-after-commit, WMS retry, partial shipment, payment authorization vs settlement, refund, provider outage, invalid customer/product, security failure và reconciliation. Cutover cần snapshot, queue control, endpoint/credential, smoke test, count/value/status reconciliation, support roster và rollback/forward recovery plan.

</details>

## 26. Checklist nghiệm thu thiết kế tích hợp

1. **Danh mục interface đầy đủ:** Integration ID, source/target, trigger, owner, criticality và môi trường.
2. **Quy trình nghiệp vụ được xác nhận:** trigger, outcome, ngoại lệ, trạng thái và người chấp nhận.
3. **Kiến trúc được duyệt:** point-to-point, hub, event, API, queue hoặc batch có lý do.
4. **Source of truth rõ:** ownership theo từng đối tượng và thuộc tính, quy tắc xung đột.
5. **Data contract có version:** schema, semantics, requiredness, enum, date/time, currency và UoM.
6. **Mapping có kiểm soát:** crosswalk, điều kiện, ngày hiệu lực, owner và exception.
7. **Reliability đầy đủ:** timeout, retry, idempotency, ordering, dead-letter và replay.
8. **Partial failure có phương án:** compensation/forward recovery, không xóa lịch sử nghiệp vụ.
9. **Security được phê duyệt:** authentication, authorization, encryption, secret, SoD và audit.
10. **NFR được kiểm thử:** throughput, latency, availability, peak load, backlog và DR.
11. **Observability sẵn sàng:** correlation ID, logs, metrics, traces, alerts và runbook.
12. **Reconciliation có thể thực hiện:** count, amount, quantity, status, source-target key và owner.
13. **SIT/UAT bao phủ:** positive, negative, duplicate, timeout, out-of-order, provider outage và business exception.
14. **Cutover có kiểm soát:** cutoff, queue state, snapshot, smoke test, rollback/forward recovery.
15. **Support model rõ:** L1/L2/L3, vendor, SLA/OLA, service hours và escalation.
16. **Tài liệu as-built và knowledge transfer:** sơ đồ, contract, mapping, deployment, runbook và người nhận.

Thiết kế tích hợp ERP đạt yêu cầu khi mỗi luồng có mục đích nghiệp vụ, nguồn dữ liệu có thẩm quyền, hợp đồng dữ liệu, cơ chế truyền phù hợp, kiểm soát bảo mật, khả năng phục hồi và đối soát đầu-cuối. Một thông điệp được gửi thành công chỉ là một bước trong chuỗi; doanh nghiệp cần chứng minh giao dịch đã tới đúng hệ thống, được xử lý đúng đối tượng và trạng thái, không bị trùng, và có người chịu trách nhiệm khi kết quả không như mong đợi.
