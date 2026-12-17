# Danh mục interface với chủ sở hữu hai phía

## 1. Vì sao dự án ERP cần danh mục interface?

Trong dự án **ERP_IMPLEMENTATION**, ERP thường trao đổi dữ liệu với WMS, MES, CRM, hệ thống bán hàng, ngân hàng, hóa đơn điện tử, cổng thương mại điện tử, nền tảng nhân sự, hệ thống quản lý hợp đồng và kho dữ liệu báo cáo. Mỗi kết nối có thể phục vụ một bước nghiệp vụ khác nhau, dùng giao thức khác nhau và có nhóm vận hành khác nhau.

Nếu chỉ lưu danh sách tên hệ thống hoặc sơ đồ kết nối, dự án vẫn chưa trả lời được các câu hỏi quan trọng:

- Hệ thống nào gửi dữ liệu, hệ thống nào nhận?
- Ai chịu trách nhiệm về ý nghĩa và chất lượng dữ liệu ở phía gửi?
- Ai xác nhận dữ liệu đã được nhận, xử lý và sử dụng đúng ở phía nhận?
- Ai xử lý khi message bị lỗi, gửi lặp, đến muộn hoặc sai thứ tự?
- Ai phê duyệt thay đổi payload, API, lịch chạy hoặc endpoint?
- Ai đối soát kết quả nghiệp vụ và quyết định khi hai hệ thống không khớp?

**Danh mục interface (Interface Inventory)** là hồ sơ có cấu trúc mô tả từng luồng trao đổi dữ liệu giữa các hệ thống, gồm mục đích nghiệp vụ, chiều truyền, dữ liệu, cơ chế kỹ thuật, phụ thuộc, kiểm soát, SLA, cách xử lý lỗi và người chịu trách nhiệm ở cả hai phía.

Mỗi interface phải có chủ sở hữu phía gửi và phía nhận. Hai bên cùng chịu trách nhiệm về một hợp đồng trao đổi, nhưng mỗi bên có phạm vi trách nhiệm riêng: bên gửi bảo đảm dữ liệu được phát ra đúng theo hợp đồng; bên nhận bảo đảm dữ liệu được tiếp nhận, kiểm tra và xử lý đúng. Một người hoặc nhóm có thể kiêm nhiệm nhiều vai trò, nhưng trách nhiệm phải được ghi rõ.

Sau bài học, người học có thể:

1. Xác định ranh giới và mức chi tiết cần quản lý trong danh mục interface.
2. Ghi nhận đầy đủ hệ thống gửi/nhận, chiều dữ liệu và mục đích nghiệp vụ.
3. Phân công owner hai phía và một đầu mối chịu trách nhiệm end-to-end.
4. Mô tả data contract, khóa định danh, mapping, tần suất, SLA và phụ thuộc.
5. Xác định cơ chế bảo mật, giám sát, retry, chống trùng và đối soát.
6. Dùng danh mục để lập kế hoạch thiết kế, kiểm thử, cutover, hỗ trợ và quản lý thay đổi.

## 2. Interface là gì và cần quản lý ở mức nào?

### 2.1. Phân biệt hệ thống, tích hợp và interface

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **System** | Ứng dụng hoặc nền tảng tham gia quy trình. | ERP, WMS, MES, CRM. |
| **Integration** | Cơ chế hoặc giải pháp kết nối một hay nhiều hệ thống. | API gateway, middleware, message broker, ETL. |
| **Interface** | Một hợp đồng trao đổi cụ thể giữa bên gửi và bên nhận cho một mục đích. | ERP gửi lệnh xuất kho sang WMS. |
| **Message/API operation** | Một thao tác, message type hoặc endpoint cụ thể thuộc interface. | ShipmentOrderCreated, POST /shipments. |
| **Data flow** | Dòng dữ liệu theo chiều, sự kiện và vòng đời. | WMS gửi xác nhận xuất kho về ERP. |

Một integration có thể chứa nhiều interface. Ví dụ, kết nối ERP–WMS có thể gồm luồng gửi lệnh nhập, gửi lệnh xuất, nhận xác nhận nhập, nhận xác nhận xuất và nhận kết quả kiểm kê. Mỗi luồng có payload, trigger, owner và xử lý lỗi riêng; không nên gộp tất cả thành một dòng “ERP kết nối WMS”.

### 2.2. Quy tắc xác định một dòng danh mục

Tạo một interface record riêng khi có khác biệt đáng kể về:

- Chiều dữ liệu hoặc hệ thống nguồn/đích.
- Mục đích nghiệp vụ hoặc loại đối tượng trao đổi.
- Trigger, tần suất hoặc yêu cầu thời gian.
- Data contract, schema, khóa định danh hoặc mapping.
- Cơ chế truyền, xác nhận, retry hoặc bảo đảm giao nhận.
- SLA, mức độ quan trọng hoặc người chịu trách nhiệm.
- Môi trường, endpoint hoặc chính sách bảo mật.

Ví dụ, ERP → WMS gửi lệnh xuất và WMS → ERP gửi xác nhận xuất là hai interface khác nhau. Chúng có quan hệ với cùng một quy trình nhưng có chiều, payload, thời điểm và tiêu chí hoàn tất khác nhau.

### 2.3. Các kiểu interface thường gặp

| Kiểu | Đặc điểm | Lưu ý quản lý |
|---|---|---|
| **Synchronous API** | Bên gọi chờ phản hồi trong cùng request. | Timeout, latency, rate limit và trạng thái khi response mất. |
| **Asynchronous message** | Bên gửi phát message; bên nhận xử lý sau. | Queue, acknowledgment, retry, thứ tự và dead-letter. |
| **Event-driven** | Phát sự kiện khi trạng thái nghiệp vụ thay đổi. | Event schema, version, consumer và khả năng phát lại. |
| **Batch/file** | Trao đổi theo lịch qua file hoặc object storage. | Naming, checksum, encoding, file arrival và xử lý một phần. |
| **Database/data replication** | Đồng bộ dữ liệu qua cơ chế replication hoặc CDC. | Quyền truy cập, transaction boundary, độ trễ và ownership dữ liệu. |
| **Manual/controlled upload** | Người dùng chuyển file hoặc nhập dữ liệu qua bước kiểm soát. | Người thực hiện, phê duyệt, kiểm tra file và audit trail. |

Không mặc định interface nào cũng là API. Danh mục phải phản ánh cách trao đổi thực tế, kể cả file batch, message broker hoặc thao tác thủ công có kiểm soát.

## 3. Mô hình chủ sở hữu hai phía

### 3.1. Các vai trò cần phân biệt

| Vai trò | Phạm vi trách nhiệm |
|---|---|
| **Sending system owner** | Chịu trách nhiệm hệ thống nguồn và khả năng phát dữ liệu theo hợp đồng. |
| **Sending business/data owner** | Xác nhận ý nghĩa, chất lượng, tính đầy đủ và thời điểm dữ liệu được phát. |
| **Receiving system owner** | Chịu trách nhiệm hệ thống đích, khả năng tiếp nhận và xử lý dữ liệu. |
| **Receiving business/data owner** | Xác nhận dữ liệu nhận được đúng, được áp dụng đúng vào quy trình và kết quả nghiệp vụ. |
| **End-to-end interface owner** | Điều phối hợp đồng, phụ thuộc, SLA, sự cố và thay đổi xuyên hai hệ thống. |
| **Integration/platform owner** | Vận hành middleware, API gateway, broker, scheduler, credential và monitoring của lớp tích hợp. |
| **Security owner** | Xác nhận xác thực, ủy quyền, mã hóa, dữ liệu nhạy cảm và audit. |
| **Process owner** | Chịu trách nhiệm quy trình đầu-cuối và quyết định nghiệp vụ khi có sai lệch. |

Một interface có thể có một end-to-end owner duy nhất, nhưng không được làm mờ owner của bên gửi và bên nhận. Nếu mỗi bên cho rằng bên kia chịu trách nhiệm, sự cố sẽ bị chuyển qua lại mà không ai điều phối.

### 3.2. Trách nhiệm của bên gửi

Bên gửi cần:

- Xác định nguồn dữ liệu chuẩn và thời điểm dữ liệu đủ điều kiện phát.
- Tạo payload theo schema và version đã thỏa thuận.
- Bảo đảm khóa định danh, mã tham chiếu và đơn vị dữ liệu đúng.
- Kiểm tra dữ liệu bắt buộc trước khi gửi.
- Gắn message ID, correlation ID hoặc business reference phù hợp.
- Ghi nhận thời điểm phát, trạng thái gửi và phản hồi nhận.
- Không phát lặp ngoài chính sách; nếu retry phải giữ định danh idempotency thích hợp.
- Thông báo thay đổi schema, mapping, lịch hoặc volume trước khi triển khai.

### 3.3. Trách nhiệm của bên nhận

Bên nhận cần:

- Công bố schema, trường bắt buộc, miền giá trị và quy tắc validation.
- Xác nhận message/file đã đến và ghi nhận trạng thái xử lý.
- Kiểm tra định dạng, tham chiếu, quyền và điều kiện nghiệp vụ.
- Xử lý duplicate, message đến muộn, sai thứ tự hoặc không hợp lệ.
- Ghi kết quả, mã lỗi, lý do từ chối và correlation ID.
- Không báo thành công nếu chỉ nhận được payload nhưng chưa áp dụng nghiệp vụ.
- Đối soát dữ liệu đã xử lý với bên gửi theo lịch và tiêu chí đã thống nhất.
- Thông báo lỗi dữ liệu, thay đổi contract hoặc gián đoạn có ảnh hưởng.

### 3.4. Trách nhiệm chung

Hai bên cùng thống nhất:

1. Data contract và chủ sở hữu từng trường.
2. Định nghĩa acknowledgment: đã nhận, đã validate hay đã xử lý thành công.
3. Khóa định danh, chống trùng và quy tắc xử lý retry.
4. SLA, cửa sổ bảo trì, lịch batch và thời gian khôi phục.
5. Quy trình đối soát, escalation và xử lý sai lệch.
6. Quy trình thay đổi, versioning và thông báo ngừng interface.

## 4. Trường thông tin bắt buộc trong Interface Inventory

### 4.1. Định danh và mục đích

| Trường | Mô tả |
|---|---|
| Interface ID | Mã duy nhất, ổn định trong suốt vòng đời. |
| Interface name | Tên ngắn, mô tả chiều và đối tượng trao đổi. |
| Business purpose | Vì sao luồng tồn tại và quy trình nào sử dụng. |
| Process / module | P2P, O2C, inventory, production, finance hoặc master data. |
| Criticality | Mức độ quan trọng và tác động nếu gián đoạn. |
| Lifecycle status | Proposed, designed, built, tested, live, suspended hoặc retired. |
| Related interfaces | Các luồng trước/sau hoặc hai chiều có liên quan. |

### 4.2. Hệ thống và owner hai phía

| Trường | Mô tả |
|---|---|
| Source system | Hệ thống gửi dữ liệu. |
| Source system owner | Owner kỹ thuật/hệ thống phía gửi. |
| Source business/data owner | Người xác nhận dữ liệu và ý nghĩa phía gửi. |
| Target system | Hệ thống nhận dữ liệu. |
| Target system owner | Owner kỹ thuật/hệ thống phía nhận. |
| Target business/data owner | Người xác nhận dữ liệu và kết quả phía nhận. |
| End-to-end owner | Đầu mối chịu trách nhiệm điều phối interface. |
| Integration/platform owner | Owner middleware, API gateway, broker hoặc ETL. |
| Support contact/escalation | Nhóm trực, kênh liên hệ và cấp escalation. |

Không chỉ ghi tên phòng ban chung chung. Cần ghi role hoặc nhóm chịu trách nhiệm, người thay thế, kênh liên hệ và thời gian hỗ trợ. Thông tin cá nhân có thể được lưu ở hệ thống quản lý owner thay vì nhân bản vào nhiều tài liệu.

### 4.3. Hướng truyền và trigger

- Direction: source → target.
- Trigger: sự kiện nghiệp vụ, API call, lịch chạy, file arrival hoặc thao tác người dùng.
- Frequency: real-time, near-real-time, theo phút/giờ/ngày hoặc theo kỳ.
- Schedule/timezone: lịch, múi giờ, cửa sổ và ngày nghỉ.
- Expected latency: thời gian từ phát đến nhận/xử lý.
- Ordering: có yêu cầu thứ tự message không.
- Volume: số message/bản ghi trung bình, đỉnh và kích thước payload.
- Peak window: thời điểm tải cao như đóng sổ, cuối tháng hoặc cao điểm đơn hàng.

### 4.4. Data contract và mapping

- Object/message type và schema version.
- Trường dữ liệu, kiểu, độ dài, đơn vị và miền giá trị.
- Required/optional, nullable và default rule.
- Business key, technical ID, external reference và idempotency key.
- Mapping nguồn–đích và chuyển đổi code list.
- Quy tắc ngày giờ, timezone, currency, rounding và UOM.
- Quyền sở hữu dữ liệu và nguồn chuẩn cho từng trường.
- Quy tắc validation, reject, quarantine và warning.

### 4.5. Kỹ thuật và vận hành

- Protocol, endpoint/service, middleware và authentication pattern.
- Môi trường DEV/SIT/UAT/PRE-PROD/PROD và endpoint tương ứng.
- Timeout, retry, backoff, rate limit và dead-letter/replay.
- Acknowledgment và trạng thái xử lý.
- SLA, RTO/RPO nếu áp dụng, support window.
- Monitoring, log, metric, alert và correlation ID.
- Security classification, encryption, secret owner và retention.
- Dependency, certificate expiry, firewall/network và service account.
- Runbook, reconciliation procedure, release/version và deprecation plan.

## 5. Mẫu Interface Record

Mỗi dòng danh mục nên đủ thông tin để người khác hiểu luồng, liên hệ đúng owner và biết cách xác minh. Mẫu dưới đây là cấu trúc tham khảo; tên trường có thể điều chỉnh theo công cụ quản lý của dự án.

~~~yaml
interface_id: IF-WMS-ERP-OUT-001
name: ERP to WMS shipment order
business_purpose: Send approved shipment requests for warehouse execution
process: Order-to-Cash / Warehouse
direction: ERP -> WMS
source:
  system: ERP
  system_owner: ERP application team
  business_data_owner: Order management
target:
  system: WMS
  system_owner: WMS application team
  business_data_owner: Warehouse operations
end_to_end_owner: Supply chain integration owner
integration_owner: Integration platform team
trigger: Shipment order released
pattern: Asynchronous message
frequency: Event-driven
data_contract:
  message_type: ShipmentOrder
  schema_version: "1.2"
  business_key: company + shipment_id
  idempotency_key: source_system + shipment_id + revision
acknowledgement:
  received: Message accepted by WMS gateway
  processed: WMS validates and creates executable shipment
error_handling:
  retry: Transient technical errors only
  dead_letter: Invalid or repeatedly failing messages
security:
  authentication: Managed service identity
  transport: Encrypted channel
monitoring:
  correlation_id: Required
  reconciliation: Compare released ERP shipments with WMS accepted/processed status
lifecycle_status: Designed
~~~

Các giá trị trong mẫu chỉ minh họa. Không dùng tên endpoint, credential, SLA hoặc schema giả định làm cấu hình production. Hồ sơ thực tế phải dẫn đến tài liệu contract và cấu hình đã được phê duyệt.

## 6. Thiết kế danh mục theo quy trình nghiệp vụ

Danh mục nên được tổ chức sao cho process owner có thể thấy các luồng tạo nên quy trình đầu-cuối. Một số nhóm phổ biến:

| Quy trình | Luồng điển hình | Chủ sở hữu nghiệp vụ hai phía |
|---|---|---|
| **Procure-to-Pay** | ERP gửi PO tới nhà cung cấp/portal; WMS nhận thông tin dự kiến; WMS gửi GR về ERP; hóa đơn điện tử gửi invoice vào ERP. | Mua hàng, kho, AP và đối tác/đơn vị nhận. |
| **Order-to-Cash** | CRM/Commerce gửi đơn vào ERP; ERP gửi lệnh giao sang WMS; WMS gửi xác nhận giao; ERP gửi hóa đơn sang e-invoice. | Bán hàng, kho, AR và dịch vụ khách hàng. |
| **Plan-to-Produce** | ERP gửi lệnh sản xuất/BOM tới MES; MES gửi tiến độ, tiêu hao, sản lượng và phế phẩm về ERP. | Kế hoạch, sản xuất, kho và costing. |
| **Record-to-Report** | ERP gửi bút toán/số liệu sang consolidation hoặc BI; hệ thống ngoài gửi tỷ giá hoặc sao kê. | Kế toán, tài chính, treasury và BI. |
| **Hire-to-Retire** | HR gửi nhân viên, tổ chức và thay đổi trạng thái sang ERP; ERP trả thông tin chi phí hoặc phân bổ theo hợp đồng. | Nhân sự, payroll, finance và ERP master data. |
| **Master Data** | MDM phát hành BP/item; ERP phản hồi ID, trạng thái hoặc lỗi validation. | Data steward phía nguồn và owner master phía ERP. |

Mỗi luồng hai chiều cần tách thành các interface record riêng. Ví dụ, HR → ERP gửi hồ sơ nhân viên và ERP → HR trả trạng thái xử lý là hai hợp đồng khác nhau.

## 7. Ví dụ: ERP và WMS trao đổi lệnh xuất kho

### 7.1. Luồng đi và luồng về

**IF-WMS-ERP-OUT-001 – ERP gửi lệnh xuất sang WMS**

- Trigger: đơn giao hàng đã được giải phóng theo quy trình.
- Dữ liệu: company, shipment ID, customer, warehouse, item, UOM, quantity, lot/serial, requested ship date và shipping instruction.
- Bên gửi: ERP application team; business/data owner là Order Management.
- Bên nhận: WMS application team; business/data owner là Warehouse Operations.
- Kết quả mong đợi: WMS nhận, validate và tạo tác vụ kho hoặc trả lỗi có cấu trúc.

**IF-WMS-ERP-IN-001 – WMS trả xác nhận xuất về ERP**

- Trigger: WMS hoàn tất picking/packing/shipping hoặc phát sinh trạng thái ngoại lệ.
- Dữ liệu: shipment ID, WMS task ID, item, actual quantity, lot/serial, thời điểm, trạng thái và lý do sai lệch.
- Bên gửi: WMS application team; business/data owner là Warehouse Operations.
- Bên nhận: ERP application team; business/data owner là Order Management/Inventory.
- Kết quả mong đợi: ERP cập nhật đúng trạng thái giao hàng, tồn kho và bước nghiệp vụ tiếp theo.

Không gộp hai interface thành một dòng vì bên gửi, bên nhận, payload, trigger và trách nhiệm khác nhau.

### 7.2. Trách nhiệm hai phía khi dữ liệu sai

| Tình huống | Trách nhiệm bên gửi | Trách nhiệm bên nhận | Owner điều phối |
|---|---|---|---|
| ERP gửi thiếu warehouse | Kiểm tra master/mapping và payload trước phát. | Từ chối với mã lỗi rõ, không tự gán kho mặc định. | End-to-end interface owner |
| WMS nhận lệnh nhưng chưa tạo task | Xác minh ERP đã phát đúng và lưu message ID. | Kiểm tra validation, queue và log xử lý. | WMS/Integration owner |
| WMS gửi xác nhận trùng | Kiểm tra cơ chế phát lại và event ID. | Deduplicate theo business key/event ID, không trừ tồn hai lần. | Hai system owner |
| Xác nhận đến muộn | Cung cấp trạng thái và thời điểm phát ở nguồn. | Kiểm tra shipment còn hiệu lực, xử lý đúng trạng thái và thứ tự. | Process owner |
| Số lượng thực tế khác lệnh | Cung cấp quantity đã yêu cầu và lịch sử thay đổi. | Gửi actual quantity và exception reason; không sửa âm thầm. | Warehouse + Order Management |

### 7.3. Data contract tối thiểu

Hai bên cần thống nhất:

- Shipment ID có duy nhất trong company hay toàn tenant?
- Có revision/version khi lệnh thay đổi không?
- UOM và quy đổi số lượng được quản lý ở hệ thống nào?
- Lot/serial bắt buộc ở mặt hàng nào?
- WMS có thể gửi partial shipment hoặc nhiều lần xác nhận không?
- ERP xử lý hủy lệnh sau khi WMS đã picking như thế nào?
- Message nào là acknowledgment nhận, message nào là xác nhận hoàn tất?
- Khi cùng event được gửi lại, khóa nào ngăn cập nhật tồn kho hai lần?

Không dùng một trạng thái chung “Success” nếu không phân biệt nhận message, tạo task, hoàn tất xuất và ERP đã cập nhật nghiệp vụ.

## 8. Quản lý data contract và ownership từng trường

### 8.1. Nguồn chuẩn (system of record)

Với mỗi trường, ghi rõ hệ thống nào là nguồn chuẩn. Ví dụ:

| Trường | Nguồn chuẩn có thể là | Hệ thống sử dụng |
|---|---|---|
| Customer master | ERP hoặc MDM | CRM, Commerce, WMS |
| Item/UOM | ERP hoặc MDM | WMS, MES, Commerce |
| Shipment request | ERP | WMS |
| Actual picked/shipped quantity | WMS | ERP, BI |
| Production actual | MES | ERP costing/inventory |
| Bank statement | Ngân hàng/statement gateway | ERP Treasury |

Không có quy tắc một hệ thống là nguồn chuẩn cho mọi trường. Có thể ERP sở hữu item master nhưng WMS sở hữu vị trí bin hoặc trạng thái picking. Danh mục phải chỉ rõ ranh giới này để tránh ghi đè dữ liệu của nhau.

### 8.2. Schema và quy tắc dữ liệu

Data contract cần xác định:

- Tên trường, mô tả nghiệp vụ và kiểu dữ liệu.
- Required, optional, nullable và default.
- Độ dài, miền giá trị, enum/code list và format.
- Đơn vị đo, tiền tệ, precision và rounding.
- Ngày/giờ, timezone và ý nghĩa timestamp.
- Khóa chính, business key, foreign key và external reference.
- Quy tắc mapping, transform và version.
- Validation rule và phản hồi khi dữ liệu không hợp lệ.

### 8.3. Versioning và tương thích

Khi thay schema:

1. Xác định trường thêm/bỏ/đổi kiểu hoặc đổi ngữ nghĩa.
2. Đánh giá consumer nào bị ảnh hưởng.
3. Thỏa thuận backward compatibility và thời gian hỗ trợ version cũ.
4. Cập nhật contract, mapping, test và tài liệu.
5. Thông báo hai phía trước khi triển khai.
6. Chỉ ngừng version cũ sau khi xác nhận không còn consumer sử dụng.

Đổi tên trường hoặc đổi đơn vị từ chiếc sang thùng có thể phá hợp đồng dù JSON vẫn hợp lệ. Phải xem cả ngữ nghĩa, không chỉ schema syntax.

## 9. SLA, tần suất và tiêu chí hoàn tất

Mỗi interface cần có mục tiêu dịch vụ phù hợp với quy trình:

| Thuộc tính | Câu hỏi |
|---|---|
| Availability | Interface cần sẵn sàng trong khung giờ nào? |
| Latency | Bao lâu từ phát đến nhận hoặc xử lý? |
| Throughput | Số message/bản ghi tối đa trong một khoảng thời gian? |
| Batch window | File/batch phải hoàn tất trước thời điểm nào? |
| Recovery time | Khi lỗi, thời gian khôi phục mục tiêu là bao lâu? |
| Data loss tolerance | Có chấp nhận mất message không; nếu không, cơ chế lưu/khôi phục nào? |
| Support window | Có hỗ trợ ngoài giờ, cuối tuần hoặc đóng sổ không? |
| Acknowledgment | Thành công nghĩa là đã nhận, validate hay cập nhật nghiệp vụ? |

Không đặt SLA chỉ dựa trên năng lực kỹ thuật. Ví dụ, lệnh xuất kho có thể cần near-real-time trong giờ hoạt động, trong khi báo cáo BI có thể chạy theo batch sau giờ đóng cửa. Process owner hai phía phải xác nhận mức độ trễ có chấp nhận được không.

## 10. Xử lý lỗi, retry và đối soát

### 10.1. Phân loại lỗi

| Loại lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Kết nối | Endpoint không truy cập, DNS/network lỗi. | Kiểm tra platform, network và trạng thái dịch vụ. |
| Xác thực/ủy quyền | Token hết hạn, service identity thiếu quyền. | Owner bảo mật/platform xử lý; không retry vô hạn. |
| Schema | Thiếu trường, kiểu sai, version không hỗ trợ. | Bên gửi sửa payload hoặc hai bên thống nhất contract. |
| Tham chiếu | Item, customer, warehouse không tồn tại ở đích. | Data owner xác minh mapping/master; quarantine bản ghi. |
| Nghiệp vụ | Shipment đã hủy, kỳ đóng, số lượng vượt giới hạn. | Process owner quyết định; không coi là lỗi kết nối. |
| Tạm thời | Timeout, rate limit, dịch vụ ngoài gián đoạn. | Retry có giới hạn, backoff và idempotency. |
| Không rõ kết quả | Request đã gửi nhưng response bị mất. | Tra cứu trạng thái theo business key/correlation ID trước retry. |

### 10.2. Acknowledgment theo nhiều trạng thái

Nên phân biệt:

1. **Transport received:** message đã đến gateway/broker.
2. **Technical accepted:** payload qua kiểm tra schema và được hệ thống đích tiếp nhận.
3. **Business accepted:** tham chiếu và điều kiện nghiệp vụ hợp lệ.
4. **Processed:** dữ liệu đã cập nhật đối tượng hoặc trạng thái nghiệp vụ.
5. **Rejected/Quarantined:** không xử lý được, có reason code và owner.

Nếu bên gửi chỉ nhận được transport acknowledgment, không được hiểu rằng giao dịch đã hoàn tất ở bên nhận.

### 10.3. Retry và idempotency

- Retry chỉ áp dụng cho lỗi có thể phục hồi.
- Giữ message ID/business key/idempotency key theo hợp đồng.
- Dùng backoff và giới hạn retry.
- Không gửi key mới chỉ để thử lại một request chưa rõ kết quả.
- Consumer phải chống xử lý lặp khi broker redeliver.
- Cùng key nhưng payload khác phải bị chặn hoặc đưa review.
- Có dead-letter queue và quy trình replay có phê duyệt.

### 10.4. Đối soát định kỳ

Đối soát giữa hai phía cần so:

- Số lượng message/bản ghi đã phát, đã nhận, đã xử lý, reject và pending.
- Business key, document ID, message ID và correlation ID.
- Trạng thái nghiệp vụ ở nguồn và đích.
- Tổng số lượng/giá trị nếu interface chuyển dữ liệu có số liệu kiểm soát.
- Thời điểm phát, nhận, xử lý và độ trễ.
- Bản ghi thiếu, thừa, trùng hoặc xử lý một phần.

Hai owner phải thống nhất ai tạo báo cáo, ai xác nhận chênh lệch và thời hạn đóng sai lệch. Không để một bên chỉ gửi log rồi mặc định bên kia tự đối soát.

## 11. Bảo mật và quyền truy cập

Danh mục interface cần ghi mức phân loại dữ liệu và cơ chế bảo vệ:

- Xác thực giữa hệ thống bằng service identity hoặc cơ chế được tổ chức phê duyệt.
- Quyền tối thiểu theo interface và hành động; không dùng tài khoản quản trị chung.
- Mã hóa khi truyền và khi lưu theo chính sách.
- Quản lý secret/certificate, owner, ngày hết hạn và quy trình xoay vòng.
- Hạn chế trường dữ liệu cá nhân/tài chính được truyền.
- Log có masking/redaction, không ghi token hoặc payload nhạy cảm không cần thiết.
- Kiểm soát network, allowlist và môi trường sandbox/production.
- Audit truy cập, thay đổi cấu hình và replay message.

Không ghi password, private key hoặc token trực tiếp trong Interface Inventory. Chỉ tham chiếu tới nơi quản lý secret và owner được phép truy cập.

## 12. Monitoring, support và vận hành hai phía

### 12.1. Monitoring tối thiểu

Theo dõi:

- Availability/health của endpoint, broker và connector.
- Message throughput và queue depth.
- Tỷ lệ success, reject, retry và dead-letter.
- Latency từ phát đến nhận và từ nhận đến xử lý.
- Tuổi của message pending lâu nhất.
- Số bản ghi chưa đối soát.
- Certificate/token sắp hết hạn.
- Batch trễ, thiếu file hoặc sai checksum.

### 12.2. Quy trình xử lý incident

1. Xác định Interface ID, môi trường và thời điểm bắt đầu lỗi.
2. Dùng correlation ID/message ID để truy vết hai phía.
3. Xác định lỗi nằm ở sender, network/middleware hay receiver.
4. Đánh giá số giao dịch bị ảnh hưởng và có request nào đã commit chưa.
5. Dừng hoặc giới hạn retry nếu có nguy cơ tạo trùng.
6. Thông báo owner hai phía và process owner theo mức độ.
7. Khôi phục, replay hoặc xử lý thủ công theo runbook.
8. Đối soát kết quả và xác nhận đóng incident.
9. Ghi nguyên nhân gốc và hành động phòng ngừa.

### 12.3. RACI tham khảo

| Hoạt động | Sending owner | Receiving owner | E2E interface owner | Integration/platform |
|---|---|---|---|---|
| Định nghĩa dữ liệu nguồn | A/R | C | C | I |
| Định nghĩa schema nhận | C | A/R | C | C |
| Thống nhất contract | R | R | A | C |
| Kiểm tra payload phía gửi | A/R | C | I | C |
| Validate và xử lý phía nhận | C | A/R | I | C |
| Giám sát luồng xuyên suốt | R | R | A | R |
| Điều phối incident | R | R | A | R |
| Thay đổi schema/version | R | R | A | C |
| Đối soát hai phía | R | R | A | C |

RACI phải được điều chỉnh theo cơ cấu dự án. Mỗi hoạt động chỉ có một vai trò Accountable; nếu có yêu cầu phê duyệt bảo mật hoặc nghiệp vụ riêng, ghi thành điều kiện bắt buộc bổ sung.

## 13. Quy trình xây dựng và duy trì Interface Inventory

### Bước 1 – Thu thập interface

Thu thập từ process design, solution architecture, danh sách API, sơ đồ middleware, yêu cầu nghiệp vụ, nhà cung cấp và hệ thống hiện hữu. Đối chiếu cả luồng inbound, outbound, đồng bộ hai chiều và file batch.

### Bước 2 – Chốt granularity và định danh

Tách các luồng có chiều, contract, trigger, SLA hoặc owner khác nhau. Cấp Interface ID ổn định và liên kết các luồng cùng quy trình.

### Bước 3 – Workshop với hai phía

Mời sending owner, receiving owner, data owner, process owner và integration owner. Xác nhận trường dữ liệu, trách nhiệm, điều kiện lỗi và tiêu chí hoàn tất.

### Bước 4 – Hoàn thiện contract và vận hành

Ghi schema, mapping, key, security, schedule, SLA, acknowledgment, retry, monitoring, reconciliation và support.

### Bước 5 – Review và phê duyệt

Hai system owner xác nhận phần của mình; data owner xác nhận ngữ nghĩa; process owner xác nhận luồng nghiệp vụ; integration/security owner xác nhận phần kỹ thuật và kiểm soát.

### Bước 6 – Gắn với test và release

Mỗi interface record liên kết tới API contract, mapping, test case, defect, release version, runbook và sign-off. Trạng thái chỉ chuyển Live khi điều kiện triển khai và hỗ trợ đạt.

### Bước 7 – Rà soát vòng đời

Rà soát owner, endpoint, schema, chứng thư, SLA, consumer và dependency theo lịch. Khi retire, xác nhận không còn consumer, lưu archive và tắt kết nối theo change control.

## 14. Liên kết danh mục với kiểm thử tích hợp

Danh mục interface là đầu vào của SIT và UAT:

| Nội dung test | Kiểm tra | Owner tham gia |
|---|---|---|
| Contract/schema | Required fields, data type, version, code list. | Sender + Receiver |
| Mapping | Source-to-target, UOM, currency, date/time, key. | Data owner hai phía |
| Connectivity/security | Endpoint, authentication, authorization, encryption. | System + Security + Platform |
| Happy path | Luồng dữ liệu hợp lệ được xử lý đầu cuối. | Business owner hai phía |
| Negative path | Thiếu trường, sai tham chiếu, quyền bị từ chối. | Receiver + Data owner |
| Retry/duplicate | Timeout, redelivery, idempotency, cùng key khác payload. | Integration + hai system owner |
| Ordering/timing | Message đến muộn, sai thứ tự, batch trễ. | Process + Integration owner |
| Volume/performance | Peak load, batch size, queue backlog. | Platform + System owner |
| Reconciliation | Count, key, status, quantity/value giữa hai phía. | Business/data owner hai phía |
| Recovery | Replay, dead-letter, manual correction và đối soát sau phục hồi. | Operations + End-to-end owner |

Một interface chỉ được nghiệm thu khi có bằng chứng từ cả phía gửi và phía nhận. Log gửi thành công ở sender không chứng minh receiver đã cập nhật nghiệp vụ.

## 15. Quản lý thay đổi và ngừng interface

### 15.1. Khi nào cần change request?

- Thêm/bỏ trường hoặc đổi kiểu/đơn vị.
- Đổi business key, message ID hoặc quy tắc idempotency.
- Đổi endpoint, protocol, authentication hoặc certificate.
- Đổi lịch, SLA, volume hoặc trigger.
- Đổi mapping, code list hoặc nguồn dữ liệu chuẩn.
- Thêm consumer, thay system owner hoặc thay process.
- Nâng phiên bản ERP, WMS, middleware hoặc API.

Mọi thay đổi phải đánh giá consumer bị ảnh hưởng, backward compatibility, test, migration, lịch triển khai, rollback và thông báo.

### 15.2. Ngừng interface

Trước khi retire:

1. Xác định producer, consumer và các luồng phụ thuộc còn dùng.
2. Xác nhận process owner không còn cần dữ liệu.
3. Chốt thời điểm dừng phát và xử lý message tồn.
4. Đối soát hết bản ghi pending/reject/dead-letter.
5. Lưu contract, mapping, log và hồ sơ theo retention.
6. Thu hồi credential, endpoint, firewall rule và scheduler.
7. Cập nhật danh mục sang Retired cùng ngày và người phê duyệt.

Không xóa record khỏi inventory chỉ vì endpoint đã tắt. Giữ trạng thái Retired để truy vết lịch sử và kiểm toán.

## 16. Chỉ số quản trị danh mục interface

| Chỉ số | Cách đo gợi ý | Ý nghĩa |
|---|---|---|
| Coverage owner hai phía | Interface có sender owner và receiver owner / tổng interface. | Đo mức rõ trách nhiệm. |
| Coverage data contract | Interface có schema/mapping/key được duyệt / tổng interface cần contract. | Đo mức sẵn sàng thiết kế. |
| Coverage reconciliation | Interface có đối soát và owner hai phía / tổng interface trọng yếu. | Đo khả năng phát hiện mất/trùng dữ liệu. |
| Interface availability | Thời gian hoạt động / thời gian cam kết. | Theo dõi độ ổn định. |
| Processing latency | Thời gian từ phát đến xử lý thành công. | Đo khả năng đáp ứng nghiệp vụ. |
| Error/retry rate | Số lỗi hoặc retry / tổng message. | Phát hiện chất lượng contract và vận hành. |
| Dead-letter backlog | Số message và tuổi message chưa xử lý. | Đo rủi ro tồn đọng. |
| Reconciliation variance | Số bản ghi/giá trị chưa khớp giữa hai phía. | Đo chất lượng dữ liệu xuyên hệ thống. |
| Owner review freshness | Tỷ lệ record được rà soát đúng chu kỳ. | Đảm bảo owner và thông tin còn hiệu lực. |

Không chỉ đo số interface đã lập. Một danh mục có nhiều dòng nhưng thiếu owner, contract và cơ chế đối soát vẫn chưa đủ để quản trị.

## 17. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ ghi tên hai hệ thống | Không biết luồng nào, ai chịu trách nhiệm và dữ liệu gì được trao đổi. | Mỗi interface có ID, mục đích, chiều, contract và owner hai phía. |
| Gộp luồng đi và về | Nhầm payload, trigger, trạng thái và trách nhiệm. | Tách mỗi chiều thành record riêng. |
| Chỉ ghi owner bên gửi | Không ai chịu trách nhiệm xác nhận và xử lý dữ liệu phía nhận. | Bắt buộc có sender và receiver owner. |
| Không có end-to-end owner | Incident bị chuyển qua lại giữa hai đội. | Chỉ định một đầu mối điều phối. |
| Không phân biệt received và processed | Sender tưởng nghiệp vụ hoàn tất khi receiver mới nhận message. | Định nghĩa acknowledgment theo trạng thái. |
| Không có business key/idempotency | Retry hoặc redelivery tạo giao dịch trùng. | Thống nhất key và test đồng thời/retry. |
| Không quản lý schema version | Một bên đổi payload làm bên kia lỗi. | Versioning, compatibility và change notice. |
| Không có đối soát hai phía | Message mất hoặc xử lý một phần không được phát hiện. | So count, key, status và giá trị theo lịch. |
| Đưa secret vào inventory | Lộ thông tin xác thực. | Chỉ tham chiếu secret manager và owner. |
| Không retire có kiểm soát | Consumer cũ tiếp tục gọi endpoint đã thay. | Xác nhận dependency, drain message và thu hồi quyền. |

## 18. Bài tập thực hành

Doanh nghiệp triển khai ERP kết nối WMS để xử lý giao hàng. Có hai luồng:

- ERP gửi shipment order sang WMS khi đơn giao được giải phóng.
- WMS gửi xác nhận xuất kho về ERP khi picking/shipping hoàn tất hoặc có ngoại lệ.

Trong SIT, nhóm phát hiện:

- ERP gửi cùng một shipment order hai lần sau timeout.
- WMS đã nhận message nhưng chưa tạo task vì warehouse code không tồn tại.
- Một xác nhận xuất kho được WMS gửi lại sau khi broker redeliver.
- Nhóm ERP cho rằng WMS phải tự sửa warehouse code; nhóm WMS cho rằng ERP phải gửi mã hợp lệ.
- Chưa có người chịu trách nhiệm đối soát shipment đã phát với shipment đã xử lý.

**Yêu cầu:**

1. Tạo hai Interface ID riêng và ghi chiều, trigger, payload, owner hai phía.
2. Phân định trách nhiệm sender, receiver và end-to-end owner cho lỗi warehouse code.
3. Xác định khóa nghiệp vụ và idempotency cần dùng để chống shipment trùng.
4. Định nghĩa các mức acknowledgment từ nhận message đến cập nhật nghiệp vụ.
5. Thiết kế đối soát và test case cho timeout, warehouse không hợp lệ và redelivery.
6. Nêu bằng chứng cần có trước khi chuyển interface sang Live.

### 18.1. Hướng tự đối chiếu

| Luồng | Sender owner | Receiver owner | Business owner |
|---|---|---|---|
| ERP → WMS shipment order | ERP application/integration owner | WMS application owner | Order Management → Warehouse Operations |
| WMS → ERP shipment confirmation | WMS application/integration owner | ERP application owner | Warehouse Operations → Order Management/Inventory |

Với warehouse code không hợp lệ, ERP/sender phải kiểm tra mapping và phát mã hợp lệ theo data contract; WMS/receiver phải validate, từ chối có reason code và không tự gán kho khác. Data owner hai phía xác nhận mã chuẩn; end-to-end owner điều phối sửa và kiểm thử lại.

Shipment order cần business key duy nhất trong phạm vi đã thống nhất, ví dụ company + shipment ID + revision. Retry kỹ thuật giữ nguyên idempotency key; cùng key nhưng payload khác phải được chặn hoặc đưa review. Xác nhận xuất kho cần event/message ID riêng, liên kết shipment ID và chống áp dụng lặp ở ERP.

Acknowledgment cần phân biệt transport received, technical accepted, business accepted, processed và rejected/quarantined. Đối soát định kỳ so shipment được ERP release với WMS accepted/processed/rejected, theo shipment ID, revision, quantity và status.

Test tối thiểu: gửi lặp sau timeout; warehouse không tồn tại; WMS nhận nhưng xử lý lỗi; broker redeliver confirmation; hai confirmation đồng thời; partial shipment; shipment bị hủy; đối soát record count và trạng thái hai phía.

## 19. Checklist hoàn thiện Interface Inventory

### Định danh và owner

- [ ] Mỗi luồng có Interface ID duy nhất và tên rõ chiều.
- [ ] Có mục đích nghiệp vụ, process/module và criticality.
- [ ] Có source system, source system owner và source business/data owner.
- [ ] Có target system, target system owner và target business/data owner.
- [ ] Có end-to-end interface owner và integration/platform owner.
- [ ] Có support contact, escalation và owner thay thế.

### Contract và vận hành

- [ ] Trigger, direction, frequency, timezone, volume và peak window rõ.
- [ ] Schema/version, trường bắt buộc, business key và mapping được duyệt.
- [ ] Acknowledgment phân biệt nhận, validate và xử lý.
- [ ] Timeout, retry, idempotency, duplicate, ordering và dead-letter được định nghĩa.
- [ ] SLA, monitoring, log, correlation ID và reconciliation có owner.
- [ ] Security, secret reference, encryption, quyền và retention được xác nhận.
- [ ] Dependency, endpoint từng môi trường, runbook và release version được lưu.

### Kiểm thử và vòng đời

- [ ] Có test contract, mapping, happy path, negative path và retry.
- [ ] Có test volume, security, recovery và đối soát hai phía theo rủi ro.
- [ ] Có bằng chứng từ cả sender và receiver.
- [ ] Change request có impact analysis, versioning và thông báo hai bên.
- [ ] Trạng thái Live chỉ được đặt sau nghiệm thu và readiness.
- [ ] Interface retired có phê duyệt, drain message, thu hồi credential và archive.

**Đầu ra cần đạt:** một Interface Inventory có định danh riêng cho từng luồng, owner rõ ở cả phía gửi và phía nhận, một đầu mối chịu trách nhiệm end-to-end, data contract và mapping được duyệt, cùng quy tắc bảo mật, SLA, retry, monitoring, đối soát, kiểm thử và quản lý thay đổi. Danh mục này trở thành hồ sơ chung để các đội ERP, hệ thống liên quan và nghiệp vụ phối hợp trong suốt vòng đời tích hợp.
