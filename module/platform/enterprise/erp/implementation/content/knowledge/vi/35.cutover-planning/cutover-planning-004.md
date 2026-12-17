# Sao lưu, trích xuất cuối, delta load và đối soát

## 1. Mục tiêu: chuyển trạng thái dữ liệu có kiểm soát trước khi mở hệ thống

Cutover là giai đoạn chuyển hoạt động từ hệ thống nguồn sang hệ thống đích tại một thời điểm đã được phê duyệt. Dữ liệu đang thay đổi trong hệ thống nguồn phải được chốt, trích xuất, chuyển đổi, nạp vào đích và đối soát. Nếu một giao dịch bị bỏ sót, nạp trùng, sai đối tượng hoặc ghi nhận sai kỳ, doanh nghiệp có thể mở hệ thống với số dư, công nợ, tồn kho hoặc quyền truy cập không chính xác.

Một kế hoạch cutover cần trả lời được:

- Khi nào dừng giao dịch và dừng các tác vụ/interface?
- Bản sao lưu nào được tạo và ai xác nhận có thể phục hồi?
- Dữ liệu cuối cùng được trích xuất ở thời điểm nào?
- Giao dịch phát sinh sau lần trích xuất trước được nhận diện và nạp ra sao?
- Nạp dữ liệu theo thứ tự phụ thuộc nào?
- Làm sao chứng minh dữ liệu đích khớp dữ liệu nguồn?
- Ai quyết định tiếp tục, hoãn hoặc quay lui?
- Giao dịch ngoại tuyến và giao dịch đang xử lý được tiếp nhận thế nào?

Trong module **ERP_IMPLEMENTATION**, bài học này tập trung vào bốn thành phần liên kết:

1. **Backup và recovery:** bảo vệ trạng thái nguồn và khả năng khôi phục.
2. **Final extraction:** chốt và trích xuất dữ liệu cuối cùng có thể kiểm chứng.
3. **Delta load:** chuyển các thay đổi phát sinh sau snapshot hoặc lần tải trước.
4. **Reconciliation:** chứng minh khóa, số lượng, giá trị, trạng thái và số dư khớp trước khi mở hệ thống.

Sau bài học, người học có thể:

- Lập runbook cutover theo mốc thời gian, owner và điều kiện dừng.
- Xác định loại backup, kiểm tra tính nhất quán và diễn tập restore.
- Thiết kế freeze window, final extract, delta capture và kiểm soát giao dịch đang xử lý.
- Nạp master data, opening balances và open items theo dependency.
- Quản lý crosswalk source-to-target, lỗi mapping và tính idempotent.
- Đối soát record-level, control totals, subledger và GL.
- Xác định thời điểm quyết định rollback dựa trên cửa sổ phục hồi.
- Quản lý giao dịch offline, tác vụ nền và interface sau khi mở hệ thống.

**Đầu ra cần có** là cutover plan/runbook, backup/restore evidence, freeze confirmation, extraction manifest, mapping/crosswalk, load log, delta register, reconciliation pack, rollback decision record và post-open monitoring checklist.

## 2. Phân biệt backup, snapshot, extract và delta

### 2.1. Backup

Backup là bản sao dữ liệu hoặc hệ thống được tạo để phục hồi khi có lỗi hoặc sự cố. Tùy kiến trúc, backup có thể bao gồm database, file, object storage, cấu hình, integration artifacts và các thành phần cần thiết để khôi phục dịch vụ.

Backup cần xác định:

- Phạm vi dữ liệu/thành phần.
- Thời điểm và timezone.
- Phương pháp full/incremental/differential/log backup nếu nền tảng hỗ trợ.
- Mã backup, vị trí lưu và người chịu trách nhiệm.
- Mã hóa, quyền truy cập và retention.
- Dependency giữa các bản backup.
- Cách kiểm tra tính toàn vẹn.
- Kết quả restore test và thời gian thực tế.

Thông báo “backup completed” chỉ xác nhận tác vụ đã chạy theo công cụ. Nó không tự chứng minh bản backup có thể phục hồi thành một hệ thống nhất quán.

### 2.2. Snapshot/cutoff baseline

Snapshot là trạng thái dữ liệu được chụp tại một thời điểm tham chiếu. Trong diễn tập CD-09, nguồn được chốt lúc **20:00 ngày 30/09/2026**, giờ Việt Nam. Snapshot này là baseline cho số dư và giao dịch tại cutoff.

Snapshot có thể là bản trích xuất logic hoặc bản sao dữ liệu, tùy kiến trúc. Cần lưu snapshot ID, thời điểm, filter, số dòng, tổng số lượng/giá trị và trạng thái các batch.

### 2.3. Final extract

Final extract là dữ liệu được trích xuất tại hoặc sau khi doanh nghiệp đã kiểm soát việc phát sinh giao dịch mới. Đây là đầu vào cho lần chuyển đổi cuối cùng.

Final extract phải có:

- Source system và source environment.
- Extract run ID và timestamp.
- Phạm vi pháp nhân, kỳ, đối tượng và trạng thái.
- Bộ lọc và quy tắc bao gồm/loại trừ.
- Record count và control totals.
- Danh sách rejected/held/in-flight records.
- File checksum/hash hoặc cơ chế xác nhận file integrity.

### 2.4. Delta

Delta là tập thay đổi phát sinh sau snapshot hoặc sau lần extract/load trước. Delta có thể gồm:

- Bản ghi mới.
- Bản ghi được sửa.
- Bản ghi bị hủy/xóa theo cơ chế có thể truy vết.
- Thay đổi trạng thái.
- Giao dịch phát sinh muộn hoặc được gửi lại.

Delta cần xác định watermark, event timestamp, change sequence hoặc cơ chế CDC. Không chỉ lấy các dòng có ngày chứng từ lớn hơn cutoff vì một bản ghi cũ có thể được sửa sau cutoff.

### 2.5. Reconciliation

Reconciliation là đối chiếu dữ liệu nguồn và đích ở nhiều mức:

- Khóa và quan hệ đối tượng.
- Số lượng record, quantity và amount.
- Trạng thái, hạn thanh toán và ngày hiệu lực.
- Subledger với control account/GL.
- Báo cáo và bằng chứng độc lập.

Một bảng cân đối thử cân không đủ để chứng minh từng khách hàng, nhà cung cấp, chứng từ hoặc tài sản đã được chuyển đúng.

## 3. Kiến trúc kiểm soát cutover

~~~mermaid
flowchart TD
    A["Phê duyệt cutover plan"] --> B["Freeze: dừng giao dịch/job/interface"]
    B --> C["Backup và xác nhận restore"]
    C --> D["Final extract + snapshot manifest"]
    D --> E["Normalize keys / validate / map"]
    E --> F["Load master data"]
    F --> G["Load balances và open items theo dependency"]
    G --> H["Delta load / replay có kiểm soát"]
    H --> I["Record-level + control total reconciliation"]
    I --> J{"Go/no-go checkpoint"}
    J -->|Pass và đủ cửa sổ| K["Mở hệ thống đích"]
    J -->|Fail / hết cửa sổ rollback| L["Quay lui và khôi phục nguồn"]
    K --> M["Theo dõi giao dịch, interface và offline register"]
    L --> N["Xác minh nguồn phục hồi và thông báo hoãn"]
~~~

Mỗi bước phải có người thực hiện, người kiểm tra, thời gian bắt đầu/kết thúc, đầu vào, đầu ra, điều kiện pass/fail và bằng chứng. Không chuyển sang bước kế tiếp chỉ vì lịch trình đã đến giờ.

## 4. Lập kế hoạch và governance cutover

### 4.1. Cutover plan

Kế hoạch cần ghi:

- Phạm vi hệ thống, pháp nhân, site và quy trình.
- Ngày giờ freeze, cutoff, mở lại và timezone.
- Các workstream và dependency.
- Runbook theo thứ tự thao tác.
- Người thực hiện và người phê duyệt từng bước.
- Thời lượng ước tính và thời lượng dự phòng.
- Checkpoint và điều kiện dừng.
- Phương án rollback và thời hạn quyết định cuối.
- Kênh liên lạc, escalation và incident command.
- Kế hoạch tiếp nhận giao dịch phát sinh trong thời gian đóng.

### 4.2. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Cutover manager | Điều phối runbook, thời gian và checkpoint |
| Business owner | Xác nhận số liệu và khả năng vận hành nghiệp vụ |
| Data/migration lead | Extract, transform, load và reconciliation |
| Source system owner | Freeze, backup, source extract và recovery |
| Target system owner | Load, cấu hình, quyền và trạng thái hệ thống đích |
| Finance Controller | Ký số dư, công nợ và GL |
| Warehouse/Inventory owner | Ký số lượng, vị trí và giá trị tồn |
| IT/integration lead | Dừng/mở interface, job, queue và monitoring |
| Operations lead | Xác nhận thời gian, nhân sự trực và khả năng phục hồi |
| Steering committee | Quyết định go, defer hoặc rollback |

Người thực hiện không tự xác nhận độc lập kết quả của chính mình đối với dữ liệu trọng yếu. Phải chỉ định người review và người có thẩm quyền ký.

### 4.3. Go/no-go checkpoints

Các checkpoint thường gồm:

1. Readiness trước freeze.
2. Freeze và backup đã xác nhận.
3. Final extract hoàn tất.
4. Load hoàn tất và không còn batch lỗi chưa xử lý.
5. Reconciliation đạt theo tiêu chí.
6. Access, interface, recovery và staffing sẵn sàng.
7. Business owner và steering committee ký quyết định.

### 4.4. Điều kiện dừng

Ví dụ trigger dừng:

- Backup không kiểm chứng được.
- Source không được freeze hoặc có giao dịch không kiểm soát.
- Extract thiếu hoặc trùng record.
- Sai khóa, sai partner, sai quantity/amount.
- Control totals hoặc subledger/GL không khớp.
- Interface/queue có thể ghi giao dịch vào cả hai hệ thống.
- Không còn đủ thời gian rollback.
- Owner nghiệp vụ không ký số liệu.
- Không đủ nhân sự trực hoặc không có khả năng phục hồi.

## 5. Backup và kiểm chứng khả năng phục hồi

### 5.1. Xác định backup cần thiết

Tùy kiến trúc, kế hoạch có thể cần:

- Database backup nhất quán.
- Transaction log hoặc point-in-time recovery chain.
- File/document/attachment backup.
- Cấu hình, integration mapping và scheduler settings.
- Identity/role configuration cần thiết để phục hồi vận hành.
- Bản export logic của master data và giao dịch.
- Artifact của migration và mapping version.

Không mặc định backup database đã bao gồm file đính kèm, cấu hình interface hoặc secret vault. Xác nhận phạm vi với system owner.

### 5.2. Backup full và backup gia tăng

- Full backup tạo bản sao đầy đủ trong phạm vi được chọn.
- Incremental backup lưu thay đổi kể từ backup phù hợp trước đó.
- Differential backup lưu thay đổi kể từ full backup gần nhất.
- Transaction log backup hỗ trợ phục hồi đến thời điểm cụ thể nếu nền tảng cho phép.

Khi sử dụng chuỗi backup phụ thuộc, phải bảo đảm đủ các thành phần và thứ tự để restore. Nếu thiếu một mắt xích, thời điểm phục hồi có thể không đạt yêu cầu.

### 5.3. Restore test

Kiểm tra bằng cách phục hồi vào môi trường cô lập hoặc quy trình diễn tập được phê duyệt:

1. Chọn backup ID và recovery point.
2. Khôi phục database/file/configuration cần thiết.
3. Kiểm tra tính nhất quán và khả năng đăng nhập.
4. Chạy truy vấn/đối chiếu control totals.
5. Kiểm tra các service và dependency.
6. Ghi thời gian phục hồi thực tế.
7. Xác nhận người review và kết quả.

Chỉ khi restore test đạt mới có bằng chứng về khả năng khôi phục. Không thử restore trực tiếp lên hệ thống nguồn đang vận hành nếu chưa có phê duyệt và kế hoạch an toàn.

### 5.4. RPO và RTO

- **RPO (Recovery Point Objective):** mức dữ liệu có thể chấp nhận mất tính theo thời gian.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ.

Cutover cần thời hạn quyết định và cửa sổ rollback dựa trên khả năng phục hồi thực tế, không chỉ dựa trên RTO trên tài liệu. Cần cộng thời gian restore, xác minh, mở lại kết nối và dự phòng.

### 5.5. Bảo vệ backup

Giới hạn quyền truy cập, mã hóa khi lưu/truyền, quản lý retention, lưu bản sao ở vùng phù hợp và theo dõi truy cập. Backup chứa dữ liệu tài chính/khách hàng/nhân sự nên phải tuân theo phân loại dữ liệu và chính sách bảo mật.

## 6. Freeze window và kiểm soát giao dịch đang mở

### 6.1. Xác định freeze

Freeze window là khoảng thời gian giới hạn hoặc dừng thay đổi dữ liệu nguồn để có thể trích xuất cuối và chuyển đổi nhất quán. Cần thông báo:

- Ngày giờ bắt đầu/kết thúc.
- Giao dịch nào bị dừng.
- Giao dịch nào được phép theo ngoại lệ.
- Kênh tiếp nhận giao dịch khẩn cấp.
- Người có quyền phê duyệt ngoại lệ.
- Cách ghi nhận và nhập lại giao dịch sau cutover.

### 6.2. Dừng tác vụ và interface

Trước final extract:

- Dừng scheduler/job tạo giao dịch.
- Dừng inbound/outbound interface theo thứ tự.
- Chờ hoặc xử lý queue đang chạy.
- Ghi nhận message đang retry/dead-letter.
- Xác nhận không còn batch chưa hoàn tất ngoài danh sách cho phép.
- Chụp trạng thái cuối và log.

Không chỉ tắt kết nối mà bỏ qua message đang nằm trong queue. Khi mở lại, cần tránh gửi lại message đã được ghi nhận ở đích.

### 6.3. Giao dịch đang xử lý

Phân loại giao dịch:

- Đã hoàn tất và đã post.
- Đã tạo nhưng chưa duyệt.
- Đã duyệt nhưng chưa post/execute.
- Đang chạy batch hoặc interface.
- Đang giao nhận/di chuyển vật lý.
- Chưa nhập hệ thống nhưng đã phát sinh ngoài thực tế.

Mỗi loại phải có quyết định: hoàn tất trước freeze, hủy/đảo theo quy trình, chuyển trạng thái mở sang đích, hoặc đưa vào offline register. Không tự chuyển mọi giao dịch chưa hoàn tất thành giao dịch hoàn tất.

### 6.4. Giao dịch ngoại lệ

Nếu buộc phải tiếp tục nhận đơn, giao hàng hoặc thanh toán trong freeze window, cần:

- Sổ đăng ký ngoại tuyến có ID duy nhất.
- Người phê duyệt và người ghi nhận.
- Thời điểm phát sinh và bằng chứng.
- Hệ thống sẽ nhập giao dịch sau khi mở.
- Kiểm tra duplicate trước khi nhập.
- Đối chiếu sau nhập và đánh dấu đã xử lý.

## 7. Final extraction và manifest

### 7.1. Thứ tự trích xuất

Trình tự thường theo dependency:

1. Tổ chức, legal entity, currency và calendar.
2. Chart of accounts, cost center, profit center và dimensions.
3. Business partner/customer/vendor và master data liên quan.
4. Item/material, warehouse, location, lot/serial và UoM.
5. Tài sản cố định và dữ liệu depreciation.
6. Bank account và cấu hình cần thiết.
7. Opening balances.
8. Open items AR/AP và giao dịch mở.
9. Tồn kho theo item/location/lot/status.
10. Các tham chiếu và dữ liệu bổ sung theo thiết kế.

Thứ tự thực tế tùy kiến trúc và công cụ, nhưng đối tượng tham chiếu phải tồn tại trước khi nạp bản ghi phụ thuộc.

### 7.2. Extraction manifest

Mỗi file hoặc dataset cần manifest:

| Trường | Ví dụ/nội dung |
|---|---|
| Extract ID | Mã lần trích xuất |
| Source system | Hệ thống nguồn |
| Entity/object | AR open items, AP, stock, assets… |
| Snapshot/cutoff | 20:00 30/09/2026, giờ Việt Nam |
| Filter/version | Phạm vi, trạng thái, filter version |
| Record count | Số dòng trích xuất |
| Control totals | Tổng quantity/amount theo currency |
| File/hash | Tên file và checksum |
| Extracted by | Người/tài khoản chạy |
| Reviewed by | Người kiểm tra |
| Status | Complete/Rejected/Partial |

### 7.3. Kiểm tra completeness

So sánh:

- Số dòng theo source query và file export.
- Tổng amount/quantity theo từng legal entity/account/currency.
- Số bản ghi bị loại và lý do.
- Số dòng thiếu trường bắt buộc.
- Số khóa trùng hoặc không duy nhất.
- Snapshot timestamp và cutoff.

Không chấp nhận file “đủ dung lượng” làm bằng chứng dữ liệu đầy đủ.

### 7.4. Bảo toàn nguồn

Giữ bản extract gốc bất biến, tách khỏi file đã chuẩn hóa. Mọi transform phải tạo output mới, có version, mapping rule và log. Khi có lỗi, cần tái lập được từ input gốc.

## 8. Delta capture và delta load

### 8.1. Vì sao cần delta

Trong nhiều dự án, dữ liệu được trích xuất thử hoặc nạp thử trước cutoff. Sau thời điểm đó, nguồn vẫn phát sinh thay đổi. Delta bảo đảm các thay đổi hợp lệ được chuyển sang đích mà không phải nạp lại toàn bộ dataset và không bỏ sót giao dịch.

Delta có thể chứa:

- Master data mới hoặc thay đổi.
- Invoice, receipt, payment và credit note mới.
- Thay đổi trạng thái chứng từ.
- Goods receipt, goods issue, transfer và inventory adjustment.
- Giao dịch bị hủy hoặc đảo.
- Giao dịch được sửa sau khi đã xuất hiện trong snapshot.

### 8.2. Chọn cơ chế bắt delta

Các cách phổ biến:

- Timestamp cập nhật cuối cùng.
- Sequence number hoặc change version.
- Change Data Capture (CDC).
- Transaction log/event stream.
- Danh sách thay đổi được hệ thống nguồn ghi nhận.

Timestamp đơn thuần có thể bỏ sót thay đổi nếu đồng hồ không đồng bộ, độ chính xác thời gian thấp hoặc bản ghi bị sửa nhưng không cập nhật trường timestamp được chọn. Cần kiểm chứng cơ chế với source owner.

### 8.3. Watermark và cửa sổ chồng lấn

Watermark là mốc xác định đến đâu dữ liệu đã được xử lý. Lưu:

- Watermark bắt đầu và kết thúc.
- Event time và ingestion time.
- Sequence ID cuối cùng đã nhận.
- Extract/load run ID.
- Số dòng mới, sửa, hủy và rejected.

Có thể dùng cửa sổ chồng lấn để lấy lại các thay đổi gần watermark, nhưng phải có business key và idempotency để không tạo bản ghi trùng. Cửa sổ chồng lấn không thay thế kiểm soát duplicate.

### 8.4. Xử lý delete, cancel và reversal

Không bỏ qua giao dịch bị hủy hoặc đảo. Nếu chỉ extract record đang active, cần biết record nào đã bị hủy sau snapshot. Tùy mô hình đích, delta có thể cần:

- Tạo trạng thái cancelled.
- Tạo reversal document.
- Cập nhật trạng thái mở/đóng.
- Giữ lịch sử nhưng không đưa vào số dư.

Không xóa vật lý record đích nếu cần giữ audit trail.

### 8.5. Idempotency và replay

Một delta load có thể phải chạy lại sau lỗi. Mỗi record/event cần khóa ổn định, source system, object type và sequence/message ID. Chạy lại cùng một input phải không tạo thêm giao dịch hoặc cộng thêm số dư lần nữa.

Kiểm tra:

- Cùng file/run ID chạy lại.
- Cùng message ID được gửi lại.
- Một phần batch thành công, phần còn lại thất bại.
- Retry sau timeout khi chưa rõ đích đã commit hay chưa.
- Payload trùng khóa nhưng nội dung khác.

Nếu cùng khóa nhưng payload khác, đưa vào exception để điều tra. Không âm thầm ghi đè dữ liệu đã nạp.

### 8.6. Late-arriving data

Giao dịch có event time trước cutoff nhưng đến hệ thống sau cutoff cần được đánh giá theo policy. Xác định:

- Nó thuộc snapshot hay delta?
- Nguồn đã ghi nhận tại thời điểm chốt chưa?
- Có ảnh hưởng số dư đã ký không?
- Cần điều chỉnh kỳ hay ghi nhận sau mở hệ thống?
- Có phải giao dịch ngoại tuyến hoặc interface trễ?

Không đưa giao dịch phát sinh sau cutoff vào snapshot cũ mà không ghi nhận quyết định và ảnh hưởng.

## 9. Chuẩn hóa khóa và mapping source-to-target

### 9.1. Khóa nguồn và khóa đích

Mỗi đối tượng cần khóa nghiệp vụ ổn định. Không chỉ dùng tên, hậu tố hoặc một đoạn mã dễ trùng. Mapping phải bảo toàn:

- Source system và source object type.
- Source ID đầy đủ.
- Target ID đầy đủ.
- Legal entity/tenant hoặc namespace.
- Loại đối tượng và quan hệ.
- Ngày hiệu lực/version mapping.
- Trạng thái xác minh và người phê duyệt.

### 9.2. Crosswalk

Crosswalk là bảng liên kết khóa nguồn và khóa đích. Một crosswalk cần:

| Trường | Ý nghĩa |
|---|---|
| Source system | Hệ thống tạo khóa nguồn |
| Source object/ID | Loại và mã nguồn đầy đủ |
| Target object/ID | Loại và mã đích |
| Mapping rule/version | Quy tắc và phiên bản |
| Effective date | Ngày hiệu lực |
| Validation status | Valid/Rejected/Pending |
| Owner/approver | Người quản lý và phê duyệt |
| Evidence | Tài liệu xác minh |

Nếu một source ID có thể map sang nhiều target ID, phải có điều kiện phân biệt. Nếu nhiều source ID hợp nhất vào một target ID, cần có quy tắc hợp nhất và kiểm soát không làm mất lịch sử.

### 9.3. Không rút gọn khóa làm mất định danh

Trong CD-09, hai khách hàng A-09 và B-09 bị rút thành cùng hậu tố 09. Điều này làm mất thông tin định danh và khiến khoản phải thu bị hoán đổi. Chuẩn hóa khóa phải bảo toàn mã đầy đủ hoặc dùng bảng crosswalk đã được xác minh.

### 9.4. Validation trước khi load

Kiểm tra:

- Source key không rỗng và duy nhất trong namespace.
- Target key tồn tại và đúng loại đối tượng.
- Không có mapping trùng hoặc mâu thuẫn.
- Partner, account, currency và legal entity hợp lệ.
- Quan hệ parent/child tồn tại.
- Các trường bắt buộc đầy đủ.
- Tổng record và amount không thay đổi ngoài quy tắc được duyệt.

Không sửa tay file đã trích xuất gốc. Mọi sửa đổi mapping phải có version và audit.

## 10. Thứ tự load và quản lý các phương án chuyển đổi

### 10.1. Thứ tự theo dependency

Một trình tự tham chiếu:

1. Cấu trúc tổ chức, company/legal entity và calendar.
2. Chart of accounts, ledger, currency và dimensions.
3. Business partners, customer, vendor và bank details đã xác minh.
4. Item/material, UoM, plant, warehouse, location, lot và stock status.
5. Fixed asset classes, asset master và account determination.
6. Opening balances và control accounts theo thiết kế.
7. AR/AP open items, tồn kho chi tiết và asset register.
8. Các tham chiếu, trạng thái và giao dịch mở còn lại.
9. Delta và reconciliation.

Thứ tự chính xác phải dựa trên công cụ, kiến trúc và cách hệ thống đích sinh posting. Ghi rõ dependency và điều kiện trước/sau cho từng object.

### 10.2. Không nạp cùng số dư hai lần

Nếu nạp AR/AP open items và hệ thống tự tạo số dư tài khoản đối chiếu, không nạp thêm tổng AR/AP vào control account lần nữa. Nếu phương án nạp GL opening balance riêng, phải có cơ chế không tạo posting trùng từ open items. Chọn một cách thiết kế rõ ràng và kiểm tra bằng số dư sau load.

### 10.3. Phân biệt các phương án/công cụ

Một dự án có thể có nhiều phương án chuyển đổi hoặc nhiều công cụ:

- Migration tool tải dữ liệu chủ và giao dịch theo template.
- API/interface tải object qua dịch vụ tích hợp.
- Journal/opening balance upload cho số dư kế toán.
- Công cụ riêng cho chuyển đổi một số domain.

Nếu hai phương án có công cụ và nhật ký riêng, phải giữ run ID, input, log và reconciliation riêng. Không nạp lại bằng Migration Cockpit vào chính hệ thống đã chuyển đổi bằng phương án khác nếu điều đó có thể tạo posting hoặc object trùng. Không trộn dữ liệu của hai lần chạy vào cùng một bộ kết quả để che nguồn gốc.

### 10.4. Load control

Mỗi load run cần:

- Run ID và mapping version.
- Source file/snapshot ID.
- Target environment và client/tenant.
- Người chạy và người review.
- Số dòng đọc, accepted, rejected và skipped.
- Tổng quantity/amount theo currency.
- Thời gian bắt đầu/kết thúc.
- Log lỗi và cách xử lý.
- Trạng thái commit/rollback.

Không đánh dấu load hoàn tất chỉ vì công cụ báo job success nếu còn record bị reject hoặc chưa được đối chiếu.

## 11. Nạp opening balances và open items

### 11.1. Phân biệt số dư tổng và khoản mở

Opening balance là số dư tại cutoff của tài khoản hoặc domain. Open item là chi tiết từng nghĩa vụ/giao dịch còn mở như invoice phải thu, invoice phải trả hoặc khoản chưa thanh toán. Cả hai phải khớp nhưng không được tạo posting hai lần.

Ví dụ:

- AR control account 130 triệu.
- AR-01 80 triệu và AR-02 50 triệu.
- Tổng open items = 130 triệu.

Nếu load open items đã tự sinh AR control balance 130, không nạp thêm 130 vào GL control account. Nếu dùng GL opening balance độc lập, open item load phải được cấu hình không tạo số dư lần hai.

### 11.2. Dữ liệu open item cần giữ

- Source document ID và target document ID.
- Customer/vendor.
- Invoice/document date và due date.
- Original amount, residual amount và currency.
- Payment/credit application nếu có.
- Dispute/hold/status.
- Legal entity, account và dimensions.
- Aging bucket hoặc dữ liệu cần để tính lại aging.

### 11.3. Kiểm tra hạn thanh toán

Không chỉ so tổng phải thu. Đối chiếu từng đối tác và chứng từ, ngày đến hạn, trạng thái quá hạn và số tiền còn mở. Nếu mapping sai khách hàng, tổng AR vẫn có thể cân nhưng aging, collection và trách nhiệm chăm sóc bị sai.

### 11.4. Tồn kho

Nạp tồn theo item, plant, storage location, lot/serial, stock status, ownership và UoM. Kiểm tra quantity, valuation và account mapping. Một tổng giá trị đúng không chứng minh vị trí, lot hoặc trạng thái hàng đúng.

### 11.5. Tài sản cố định

Phân biệt gross cost, accumulated depreciation, impairment và net book value. Asset register phải có asset ID, class, acquisition date, useful life, depreciation key và accumulated depreciation. Không cộng NBV thêm vào GL nếu GL đã có gross cost và accumulated depreciation.

## 12. Đối soát nhiều lớp sau load

### 12.1. Record-level reconciliation

Đối chiếu từng bản ghi theo:

- Source ID và target ID.
- Partner/item/asset/bank account.
- Số lượng, amount, currency.
- Document date, due date và status.
- Legal entity, ledger, account và dimensions.
- Quan hệ giữa chứng từ nguồn và đích.

### 12.2. Control totals

Tính tổng theo domain và nhóm:

- Record count.
- Quantity theo UoM.
- Amount theo currency.
- Tổng theo partner/account/legal entity.
- Tổng theo trạng thái và kỳ.

Control totals giúp phát hiện thiếu/trùng ở cấp nhóm, nhưng không thay thế kiểm tra khóa và quan hệ từng record.

### 12.3. Subledger với GL

Đối chiếu AR, AP, inventory và fixed assets với control accounts. Nếu tổng GL cân nhưng subledger không khớp, cần điều tra journal trực tiếp, mapping, duplicate hoặc cách load. Trial balance cân chỉ chứng minh tổng Nợ bằng tổng Có.

### 12.4. Đối soát tài sản

Asset register có thể hiển thị net book value; GL có gross cost và accumulated depreciation. Đối chiếu theo công thức:

\[
\text{Net book value} = \text{Gross cost} - \text{Accumulated depreciation} - \text{Impairment}
\]

Không so một số NBV với một tài khoản GL gross cost rồi kết luận sai lệch nếu chưa xét tài khoản hao mòn.

### 12.5. Đối soát theo trạng thái và tuổi khoản

Ngoài amount, cần kiểm tra:

- AR/AP đã đến hạn và chưa đến hạn.
- Khoản bị hold/dispute.
- Giao dịch đang chờ duyệt hoặc chưa post.
- Tồn khả dụng, chờ kiểm và bị khóa.
- Tài sản đang xây dựng hoặc đã ngừng khấu hao.

Một bản ghi đúng giá trị nhưng sai trạng thái có thể làm hoạt động sau cutover sai.

## 13. Quản lý exception và điều chỉnh

### 13.1. Phân loại lỗi

| Loại | Ví dụ | Hành động |
|---|---|---|
| Missing | Source có nhưng target không có | Kiểm tra reject/log và nạp bổ sung có kiểm soát |
| Duplicate | Một source key tạo nhiều target record | Chặn, xác định bản đúng và reset/reverse hợp lệ |
| Mapping | Sai partner/account/location | Sửa crosswalk, version và nạp lại |
| Amount/quantity | Sai số tiền hoặc số lượng | Kiểm tra transform/UoM/rounding |
| Date/status | Sai due date hoặc trạng thái | Kiểm tra mapping và cutoff |
| Referential | Thiếu parent/master | Nạp dependency trước hoặc reject |
| Currency | Sai currency/rate | Kiểm tra source và rule quy đổi |
| Posting | GL/subledger bị ghi hai lần | Kiểm tra load method và reversal |

### 13.2. Exception log

Mỗi exception cần:

- Exception ID.
- Source/target key.
- Run ID và mapping version.
- Loại lỗi và mô tả.
- Số tiền/số lượng ảnh hưởng.
- Owner, severity và due date.
- Quyết định sửa, bỏ, defer hoặc rollback.
- Approver và evidence.
- Kết quả retest/reconciliation.

### 13.3. Sửa mapping và nạp lại

Trình tự:

1. Giữ nguyên source extract và log gốc.
2. Xác định chính xác record sai.
3. Đánh dấu mapping sai và record đích liên quan.
4. Chọn reset/reverse procedure được phê duyệt.
5. Xác minh trạng thái sau reset/reverse.
6. Sửa crosswalk và tăng version.
7. Nạp lại bằng run ID mới hoặc cơ chế replay được kiểm soát.
8. Kiểm tra idempotency và record count.
9. Đối soát lại từng record và control totals.
10. Reviewer độc lập xác nhận.

Không nạp chồng khoản mới lên dữ liệu sai. Không xóa log R1 hoặc ghi đè bằng log R2; phải giữ lịch sử để chứng minh lỗi được phát hiện và sửa thế nào.

### 13.4. Khi nào phải rollback

Rollback khi:

- Sai lệch trọng yếu không thể sửa và xác minh trong cửa sổ còn lại.
- Không còn đủ thời gian để phục hồi nếu lần sửa tiếp theo thất bại.
- Dữ liệu nguồn/đích không còn trạng thái có thể đối chiếu.
- Không thể xác nhận quyền, kết nối hoặc khả năng vận hành.
- Business owner không chấp nhận số liệu.

Quyết định rollback phải dựa trên thời gian thực tế, không đợi đến khi hết cửa sổ phục hồi.

## 14. Tình huống CD-09: dữ liệu nguồn và khóa đích

### 14.1. Phạm vi diễn tập

Công ty CT09 dùng VND. Giờ Việt Nam, chốt nguồn lúc **20:00 ngày 30/09/2026**. Đích là môi trường thử có thể đặt lại. Các giá trị trong bảng tính bằng **triệu đồng**. Bộ dữ liệu dùng để kiểm tra di chuyển đối tượng và đối chiếu trước/sau chuyển đổi.

Hai phương án chuyển đổi có công cụ và nhật ký riêng. Không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi bằng phương án khác. Mỗi phương án phải giữ input, run ID, mapping version và reconciliation riêng.

### 14.2. Bảng khóa nguồn và đích

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

Giá trị tồn kho là 60 triệu đồng, tương ứng 100 chiếc nhân 600.000 đồng/chiếc. Tài sản FA-01 có nguyên giá 120 triệu, hao mòn lũy kế 30 triệu và giá trị còn lại 90 triệu. Số 90 là net book value, không phải một khoản tài sản GL thứ hai cần nạp thêm.

### 14.3. Bảng cân đối thử tại cutoff

| Bên Nợ | Giá trị (triệu) | Bên Có | Giá trị (triệu) |
|---|---:|---|---:|
| Phải thu | 130 | Hao mòn lũy kế | 30 |
| Tồn kho | 60 | Phải trả | 70 |
| Nguyên giá TSCĐ | 120 | Vốn | 250 |
| Tiền gửi | 40 | | |
| **Tổng Nợ** | **350** | **Tổng Có** | **350** |

Tổng Nợ: 130 + 60 + 120 + 40 = 350.

Tổng Có: 30 + 70 + 250 = 350.

AR 130 gồm AR-01 80 và AR-02 50. AP 70 gồm AP-01. Nếu nạp open items đã tạo số dư tài khoản đối chiếu, không nạp thêm số dư tổng AR/AP tương ứng. Nếu dùng GL opening balance độc lập, phải cấu hình open-item load không tạo posting lần hai.

## 15. Lỗi mapping R1: tổng vẫn cân nhưng sai khách hàng

### 15.1. Nguyên nhân

Ở lượt R1, bước chuẩn hóa rút hai mã khách hàng A-09 và B-09 thành cùng khóa hậu tố 09. Bảng ánh xạ sau đó ghép nhầm:

- AR-01 của khách A-09, giá trị 80, sang BP-B.
- AR-02 của khách B-09, giá trị 50, sang BP-A.

Đây là lỗi mất định danh khi rút gọn khóa. Tổng phải thu vẫn là 130 và bảng cân đối thử vẫn cân, nhưng số dư theo khách hàng bị hoán đổi.

### 15.2. Tính chênh lệch theo từng đối tác

Quy ước: Variance = Số dư đích - Số dư nguồn kỳ vọng.

| Đối tác đích | Số dư kỳ vọng | R1 đã nạp | Variance |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| **Tổng AR** | **130** | **130** | **0** |

BP-A thiếu 30 triệu và BP-B thừa 30 triệu. Tổng bằng 0 không có nghĩa mapping đúng.

### 15.3. Tác động nghiệp vụ

AR-01 là khoản đã quá hạn ngày 25/09. Khi bị chuyển sang BP-B, tình trạng quá hạn bị gắn sai khách hàng. AR-02 của BP-B có hạn 12/10, chưa đến hạn, nhưng lại bị gán cho BP-A. Điều này làm sai:

- Aging và collection priority.
- Dunning/nhắc nợ và đánh giá tín dụng.
- Báo cáo theo customer.
- Quyền truy cập dữ liệu công nợ theo đối tác.
- Đối soát xác nhận số dư với khách hàng.

Đây là lỗi trọng yếu dù GL vẫn cân.

### 15.4. Tiêu chí không được thỏa hiệp

Không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong bài thử. Mỗi open item phải đúng partner, source document, due date, currency, amount và trạng thái. Không dùng tolerance tổng để bỏ qua sai lệch theo từng đối tượng.

## 16. Xử lý R1, reset và chạy lại R2

### 16.1. Giữ nguyên bằng chứng R1

Khi phát hiện lỗi:

1. Giữ log R1, input extract và crosswalk đã dùng.
2. Đánh dấu hai dòng sai và liên kết defect/exception ID.
3. Chụp báo cáo chênh lệch BP-A âm 30 và BP-B dương 30.
4. Xác định các target record/posting được tạo từ hai dòng sai.
5. Không xóa log hoặc sửa file input gốc.

### 16.2. Reset hoặc reverse trước R2

Sửa bảng ánh xạ nhưng không nạp chồng hai khoản mới lên hai khoản sai. Dùng thủ tục đặt lại hoặc đảo hợp lệ trong môi trường thử:

- Xác định object/ledger/document bị ảnh hưởng.
- Kiểm tra có phát sinh posting hay open-item reference không.
- Thực hiện reset/reversal đúng phương pháp của phương án chuyển đổi.
- Xác nhận trạng thái đích trở về baseline.
- Đối chiếu count và amount trước khi chạy lại.

Nếu không chứng minh được trạng thái sau reset/reversal, không bắt đầu R2.

### 16.3. Sửa crosswalk

Mapping đúng:

| Source key | Target key | Amount | Due date | Trạng thái |
|---|---|---:|---|---|
| AR-01 | BP-A | 80 | 25/09/2026 | Quá hạn |
| AR-02 | BP-B | 50 | 12/10/2026 | Chưa đến hạn |

Không dùng hậu tố 09 làm khóa duy nhất. Giữ mã đầy đủ A-09/B-09 hoặc định danh nguồn ổn định và crosswalk được owner xác nhận.

### 16.4. R2 và kiểm tra chạy lại

R2 dùng input đã kiểm tra và mapping version mới. Kết quả cần:

- Một dòng cho AR-01 tại BP-A.
- Một dòng cho AR-02 tại BP-B.
- Không có bản ghi trùng do R1 còn sót.
- Tổng AR vẫn 130.
- BP-A 80 và BP-B 50.
- Due date và aging đúng từng khách hàng.
- GL và control account vẫn khớp.

Chạy lại cùng đầu vào R2 phải giữ đúng một dòng cho từng khóa nguồn. Đây là kiểm tra idempotency. Không cộng thêm lần thứ hai khi retry.

### 16.5. Nhánh thử thiếu trường bắt buộc

Trong một nhánh thử riêng, bỏ trường bắt buộc của BP-B để kiểm tra:

- Đối tượng bị từ chối có lý do cụ thể.
- Không tạo partner hoặc open item thiếu dữ liệu.
- Các record hợp lệ khác được xử lý theo cơ chế batch đã định nghĩa.
- Reject log giữ source key và lỗi.
- Sau khi bổ sung dữ liệu, record có thể được nạp lại đúng một lần.

Không gộp nhánh thử lỗi dữ liệu vào kết quả R2 đã xác minh.

## 17. Thử giao dịch sau R2 và bảo vệ snapshot cutoff

### 17.1. Thu thử 20 triệu trong bản sao

Trong bản sao sau R2, thử thu 20 triệu cho AR-01:

- BP-A ban đầu 80, sau thu còn 60.
- BP-B vẫn còn 50.
- Tiền gửi tăng từ 40 lên 60.
- Tổng AR sau giao dịch thử là 110.

Phép thử xác nhận payment application đúng invoice/partner và bank balance tăng đúng. Không thay đổi AR-02 hoặc BP-B.

### 17.2. Loại giao dịch thử khỏi biên bản cutoff

Giao dịch thu 20 triệu chỉ là test trong bản sao sau R2. Không cộng giao dịch thử vào biên bản số dư tại 20:00 ngày 30/09/2026. Snapshot cutoff vẫn ghi:

- BP-A: 80.
- BP-B: 50.
- AR tổng: 130.
- Bank NH-01: 40.

Nếu muốn kiểm tra số dư sau giao dịch thử, lập report/run riêng với timestamp và test ID riêng. Không ghi đè baseline hoặc trộn kết quả thử vào báo cáo số dư mở hệ thống.

## 18. Đồng hồ diễn tập CD-09 và quyết định rollback

### 18.1. Các mốc thực tế

| Thời gian | Công việc/bằng chứng |
|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và interface, chụp số dư nguồn, xác nhận bản phục hồi |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo dependency |
| 21:40–22:10 | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút, kiểm chứng lại mất 20 phút |
| 23:10 | Thời điểm dự kiến hoàn tất R2 và verification theo ước lượng ban đầu |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ |

### 18.2. Tính cửa sổ rollback

Quay lui cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng. Tổng thời gian cần là 75 phút. Hạn đưa hệ thống phục vụ lại là 00:00. Vì vậy mốc quyết định cuối để bắt đầu rollback là **22:45 ngày 30/09**.

00:00 trừ 75 phút bằng 22:45.

### 18.3. Vì sao không chờ đến 23:10

Lúc 22:10, sửa và chạy R2 mất 40 phút, verification mất 20 phút; dự kiến chỉ xác nhận lúc 23:10. Trưởng vận hành báo không còn đủ cửa sổ dự phòng. Chủ nghiệp vụ không ký số liệu R1. Ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại 22:45.

Không chờ đến 23:10 để mới quyết định. Khi đó chỉ còn 50 phút đến hạn 00:00, ít hơn 75 phút cần cho restore, verification và dự phòng. Chờ thêm sẽ làm mất khả năng quay lui an toàn.

### 18.4. Trình tự quyết định

1. 22:10: ghi nhận lỗi R1 và ước lượng R2.
2. Trưởng vận hành đánh giá thời gian còn lại và khả năng phục hồi.
3. Chủ nghiệp vụ từ chối ký số liệu R1 vì sai partner/aging.
4. Cutover manager trình bày thời gian R2 và rollback.
5. Ban chỉ đạo quyết định hoãn.
6. Bắt đầu rollback trước hoặc tại 22:45.
7. Khôi phục nguồn 45 phút, xác minh 15 phút, giữ 15 phút dự phòng.
8. Xác nhận hệ thống nguồn và thông báo lịch diễn tập lại.

Quyết định và thời điểm phải được ghi vào decision log, có người quyết định và người thực thi.

## 19. Lần diễn tập độc lập tiếp theo và điều kiện phê duyệt

Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và giao dịch thử hoàn tất trước **22:35**. Đây là lần diễn tập riêng, không được cộng vào log hoặc số dư của lượt R1 đã hoãn.

Chỉ phê duyệt khi tất cả điều kiện sau được xác nhận:

- **Số dư:** AR/AP, tồn kho, tài sản, tiền gửi và GL khớp theo từng đối tượng và control totals.
- **Mapping:** source-to-target đúng, không trùng, không thiếu và có owner xác nhận.
- **Phân quyền:** người dùng có đúng role, data scope và quyền phê duyệt.
- **Kết nối:** interface, queue, scheduler và endpoint hoạt động; không có message chưa phân loại.
- **Khả năng phục hồi:** backup/restore và rollback window đã được kiểm chứng.
- **Nhân sự trực:** đủ owner nghiệp vụ, IT, Finance, Warehouse và support theo ca.
- **Giao dịch ngoại tuyến:** có register, người nhập và quy tắc chống duplicate.
- **Bằng chứng:** run ID, timestamp, reconciliation, người thực hiện/reviewer và quyết định được lưu.

Hoàn tất R2 trước 22:35 là điều kiện thời gian của diễn tập; bản thân mốc này không thay thế các xác nhận về số dư, quyền, kết nối, phục hồi và nhân sự.

## 20. Giao dịch ngoại tuyến OFF-09 và mở lại hoạt động

### 20.1. Bản chất giao dịch

OFF-09 là đơn ngoại tuyến phát sinh lúc **21:55**, sau snapshot nguồn 20:00. Vì vậy, OFF-09 không thuộc ảnh chốt 20:00 và không được cộng vào opening snapshot.

### 20.2. Tiếp nhận sau khi mở

Sau khi hệ thống được chọn để tiếp tục xử lý giao dịch đã mở:

1. Đối chiếu OFF-09 trong offline register.
2. Xác minh đơn đã được ghi nhận ở hệ thống nào.
3. Kiểm tra customer, item, quantity, price và thời điểm.
4. Kiểm tra không tồn tại giao dịch đích cùng external ID.
5. Nhập OFF-09 đúng một lần vào hệ thống được chọn.
6. Lưu source reference, target document ID và người nhập.
7. Đối chiếu đơn, tồn khả dụng, giao hàng và công nợ liên quan.
8. Đánh dấu offline register đã xử lý và reviewer xác nhận.

Không nhập đồng thời ở cả nguồn và đích sau khi đã chọn hệ thống tiếp tục vận hành. Không coi OFF-09 là một phần của snapshot cutoff; theo dõi riêng như giao dịch phát sinh trong thời gian đóng.

### 20.3. Theo dõi sau mở

Sau khi mở lại, theo dõi:

- OFF-09 và các giao dịch offline khác.
- Tác vụ nền và queue.
- Inbound/outbound interface.
- Giao dịch bị retry hoặc dead-letter.
- Số dư và open items sau giao dịch đầu tiên.
- Báo cáo và dashboard.
- Quyền truy cập và log.

Mọi chênh lệch phát sinh sau mở cần có owner, severity, thời hạn và quyết định xử lý.

## 21. Runbook cutover mẫu

### 21.1. Trước ngày cutover

- Chốt scope, cutoff, timezone và owner.
- Kiểm tra mapping, master data và dependency.
- Chạy mock migration và reconciliation.
- Diễn tập backup/restore và rollback.
- Xác nhận dung lượng, quyền, endpoint và scheduler.
- Chốt danh sách user, support roster và escalation.
- Thông báo freeze window cho nội bộ và đối tác.
- Chuẩn bị offline register và hướng dẫn nhập lại giao dịch.
- Chốt điều kiện go/no-go và mốc quyết định cuối.

### 21.2. Tại thời điểm freeze

1. Cutover manager tuyên bố bắt đầu freeze.
2. Business owner xác nhận dừng nhập giao dịch theo phạm vi.
3. IT dừng job và interface theo runbook.
4. Kiểm tra queue, batch và giao dịch in-flight.
5. Source owner xác nhận trạng thái cuối.
6. Tạo backup/snapshot và ghi ID.
7. Xác nhận restore point và khả năng phục hồi.
8. Chạy final extract và tạo manifest.

Mỗi bước ghi timestamp thực tế, người làm, người review và bằng chứng. Nếu một bước kéo dài hơn dự kiến, cập nhật thời gian còn lại cho load, verify và rollback.

### 21.3. Load và đối soát

1. Validate file, checksum, count và control totals.
2. Chuẩn hóa khóa bằng crosswalk có version.
3. Nạp master data và kiểm tra reference.
4. Nạp opening balances/open items theo thiết kế.
5. Nạp tồn kho và asset register.
6. Chạy delta/replay nếu có.
7. Kiểm tra reject, duplicate và batch chưa hoàn tất.
8. Đối chiếu record-level.
9. Đối chiếu control totals, subledger và GL.
10. Finance, Warehouse và Operations ký phần trách nhiệm.

### 21.4. Go/no-go

Cutover manager tổng hợp:

- Kết quả từng workstream.
- Số exception và mức độ trọng yếu.
- Thời gian đã dùng và thời gian rollback còn lại.
- Trạng thái backup/restore.
- Quyền, interface, nhân sự và support.
- Chữ ký của business owner.

Steering committee quyết định go, defer hoặc rollback. Quyết định phải ghi thời điểm, lý do, người tham gia và điều kiện tiếp theo.

### 21.5. Sau khi mở hệ thống

- Mở interface/job theo thứ tự.
- Kiểm tra message đầu tiên và idempotency.
- Xác nhận user đăng nhập đúng role.
- Nhập và đối chiếu offline register.
- Theo dõi số dư, đơn hàng, tồn và giao dịch phát sinh.
- Chạy reconciliation sau giao dịch đầu tiên.
- Theo dõi lỗi và ticket trong hypercare.

## 22. Ma trận kiểm thử cutover và migration

| Test ID | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| CUT-01 | Tạo backup tại cutoff | Có backup ID, timestamp, scope và integrity check |
| CUT-02 | Restore test vào môi trường cô lập | Phục hồi được, dữ liệu nhất quán, thời gian được ghi |
| CUT-03 | Freeze giao dịch và dừng job/interface | Không phát sinh giao dịch ngoài kiểm soát |
| CUT-04 | Kiểm tra queue/in-flight | Mọi message/batch có trạng thái và owner |
| CUT-05 | Final extract | Manifest, count, control totals và hash khớp |
| CUT-06 | Delta capture | Lấy đủ bản ghi mới/sửa/hủy sau watermark |
| CUT-07 | Replay cùng delta run | Không tạo duplicate hoặc cộng số dư lần hai |
| CUT-08 | Source key bị trùng sau normalize | Validation phát hiện collision trước load |
| CUT-09 | Thiếu trường bắt buộc BP-B | Record bị reject có log; không tạo object thiếu dữ liệu |
| CUT-10 | Load master và reference | Parent/object tham chiếu tồn tại trước record phụ thuộc |
| CUT-11 | AR open items | BP-A 80, BP-B 50, tổng 130 và due date đúng |
| CUT-12 | AP opening | BP-C 70, không duplicate GL control balance |
| CUT-13 | Inventory opening | 100 chiếc tại PL1/K01/M01/L01, giá trị 60 triệu |
| CUT-14 | Fixed asset opening | Gross 120, accumulated depreciation 30, NBV 90 |
| CUT-15 | Bank opening | NH-01 40 khớp statement |
| CUT-16 | Trial balance | Tổng Nợ 350 và Tổng Có 350 |
| CUT-17 | R1 mapping swap | Phát hiện BP-A -30, BP-B +30 dù tổng AR bằng 130 |
| CUT-18 | Reset/reverse R1 | Target trở về baseline, không còn duplicate |
| CUT-19 | R2 corrected crosswalk | AR-01→BP-A 80, AR-02→BP-B 50, một dòng mỗi source key |
| CUT-20 | Receipt thử 20 triệu sau R2 | BP-A 60, BP-B 50, bank 60 trong bản sao |
| CUT-21 | Cutoff snapshot | Giao dịch receipt thử không thay đổi snapshot 20:00 |
| CUT-22 | Rollback decision timer | Quyết định trước/đúng 22:45 để giữ 75 phút phục hồi |
| CUT-23 | OFF-09 phát sinh 21:55 | Không nằm trong snapshot 20:00; nhập đúng một lần sau mở |
| CUT-24 | Mở interface và job | Message đầu tiên được đối chiếu, không xử lý lại event đã commit |
| CUT-25 | Post-open reconciliation | Số dư, offline register, interface và báo cáo được review |

### 22.1. Evidence cho mỗi test

Lưu tối thiểu:

- Test ID và run ID.
- Environment, source/target version và timestamp.
- Backup ID, snapshot ID, extract ID hoặc load ID liên quan.
- Source key, target key và mapping version.
- Expected result và actual result.
- Record count, quantity, amount và control totals.
- Log, report và exception ID.
- Người thực hiện, reviewer và quyết định.

## 23. Tiêu chí nghiệm thu và bàn giao cutover

### 23.1. Data integrity

- Không thiếu hoặc trùng khóa nguồn.
- Không sai partner, account, item, asset hoặc bank account.
- Không sai amount, quantity, currency, due date và status.
- Các quan hệ source-to-target được truy vết.
- Delta đã được xử lý đến watermark được duyệt.
- Không có batch/reject trọng yếu chưa xử lý.

### 23.2. Financial and operational reconciliation

- Trial balance cân.
- AR/AP open items khớp theo đối tác và chứng từ.
- Inventory khớp theo item/location/lot/status và valuation.
- Fixed asset register khớp gross cost/accumulated depreciation/NBV.
- Bank balance khớp statement tại cutoff.
- Không nạp trùng GL control balance và open-item generated balance.

### 23.3. Technical and operational readiness

- Backup/restore đã kiểm chứng.
- Interface/job/queue được mở theo kế hoạch.
- Quyền truy cập và SoD đạt.
- Có nhân sự trực và support/escalation.
- Offline register và quy tắc chống duplicate hoạt động.
- Có thời gian phục hồi và trigger rollback được phê duyệt.

### 23.4. Evidence and sign-off

Finance Controller ký công nợ và GL; Warehouse/Inventory owner ký lượng và giá trị tồn; Fixed Asset owner ký tài sản; Treasury/Bank owner ký tiền gửi; Operations lead xác nhận thời gian và khả năng phục hồi; IT/integration lead xác nhận kết nối và tác vụ; Steering Committee ký quyết định cuối.

Lưu run ID, thời điểm, khóa sai/đúng, báo cáo variance trước/sau, người thực hiện, reviewer và quyết định. Phân biệt biên bản quyết định của dự án với nhật ký kỹ thuật và xác nhận nghiệp vụ.

## 24. Bài tập tự thực hành

**Tình huống:** Công ty CT09 dùng VND, giờ Việt Nam. Nguồn được chốt lúc 20:00 ngày 30/09/2026; đích là môi trường thử có thể đặt lại. Giá trị dưới đây tính bằng triệu đồng.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Chi tiết |
|---|---|---|---:|---|
| AR-01 | BP-A | AR | 80 | Khách A-09, hạn 25/09, quá hạn |
| AR-02 | BP-B | AR | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | AP | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 |
| FA-01 | TS-01 | Tài sản | 90 | Gross 120, hao mòn 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Đã đối chiếu sao kê |

Bảng cân đối thử: Nợ gồm AR 130, tồn kho 60, nguyên giá 120 và tiền gửi 40. Có gồm hao mòn lũy kế 30, AP 70 và vốn 250. Tổng mỗi bên 350. Giá trị còn lại của tài sản 90 không được ghi thêm vào GL.

Ở lượt R1, chuẩn hóa sai rút A-09 và B-09 thành cùng hậu tố 09, rồi ghép AR-01 sang BP-B và AR-02 sang BP-A. Tổng AR vẫn 130, GL vẫn cân, nhưng BP-A có variance -30 và BP-B +30 theo quy ước đích trừ nguồn; khoản quá hạn thuộc sai khách hàng.

Giữ log R1, đánh dấu hai dòng sai, sửa mapping và reset/reverse hợp lệ trước R2. Không nạp chồng hai khoản mới. Trong nhánh riêng, bỏ trường bắt buộc BP-B để kiểm tra reject. Sau R2, trong bản sao, thử thu 20 triệu cho AR-01: BP-A còn 60, BP-B còn 50, tiền gửi tăng từ 40 lên 60. Loại giao dịch thử khỏi biên bản số dư cutoff 20:00.

**Đồng hồ diễn tập:**

- 20:00–20:30: khóa giao dịch, dừng tác vụ/interface, chụp số dư và xác nhận bản phục hồi.
- 20:30–21:40: chuẩn hóa khóa, nạp master data, số dư và open items.
- 21:40–22:10: đối chiếu R1 và phát hiện hai khóa khách hàng bị hoán đổi.
- 22:10: ước lượng sửa và chạy R2 mất 40 phút, kiểm chứng lại mất 20 phút.
- 00:00 ngày 01/10: hạn đưa hệ thống đã xác minh trở lại phục vụ.

Quay lui cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng. Mốc quyết định cuối là 22:45. Trưởng vận hành báo không còn đủ cửa sổ dự phòng, chủ nghiệp vụ không ký số liệu R1, ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại 22:45. Không chờ tới 23:10.

Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và thử giao dịch hoàn tất trước 22:35. Chỉ phê duyệt khi số dư, phân quyền, kết nối, khả năng phục hồi và nhân sự trực được xác nhận. Đơn ngoại tuyến OFF-09 phát sinh lúc 21:55 phải được nhập đúng một lần trên hệ thống được chọn sau khi mở; không cộng vào snapshot 20:00.

**Yêu cầu:**

1. Thiết kế backup, restore test, freeze và final extract.
2. Xây extraction manifest và control totals.
3. Thiết kế crosswalk để không rút gọn khóa khách hàng.
4. Tính lại bảng cân đối thử và xác định cách nạp open items không tạo số dư trùng.
5. Tính variance BP-A/BP-B của R1 và giải thích vì sao tổng AR vẫn cân.
6. Đề xuất reset/reverse và tiêu chí chạy R2.
7. Tính mốc rollback cuối và giải thích vì sao không chờ 23:10.
8. Thiết kế xử lý OFF-09 sau mở và cách giữ snapshot cutoff.
9. Nêu bằng chứng và người ký cho từng workstream.

### 24.1. Gợi ý tự đối chiếu

- Tổng Nợ = 130 + 60 + 120 + 40 = 350; Tổng Có = 30 + 70 + 250 = 350.
- TSCĐ: 120 gross - 30 accumulated depreciation = 90 NBV; không nạp thêm 90 vào GL.
- R1: BP-A target 50 so với expected 80, variance -30; BP-B target 80 so với expected 50, variance +30. Tổng variance bằng 0 nhưng từng đối tác sai.
- R2 đúng: AR-01→BP-A 80, AR-02→BP-B 50; không có duplicate.
- Sau receipt thử 20 trong bản sao: BP-A 60, BP-B 50, bank 60; cutoff snapshot vẫn BP-A 80, BP-B 50, bank 40.
- Rollback window = 45 + 15 + 15 = 75 phút; 00:00 trừ 75 phút là 22:45.
- OFF-09 phát sinh sau 20:00 nên không thuộc snapshot. Nhập một lần sau mở, đối chiếu external ID và ghi target reference.

## 25. Checklist nghiệm thu backup, final extract, delta load và đối soát

### Backup và freeze

- [ ] Phạm vi backup bao gồm các thành phần cần phục hồi.
- [ ] Backup ID, timestamp, integrity và restore test được lưu.
- [ ] RPO/RTO và cửa sổ rollback được xác nhận.
- [ ] Freeze window và giao dịch ngoại lệ được thông báo.
- [ ] Job/interface/queue/in-flight transactions được kiểm soát.

### Final extract và delta

- [ ] Cutoff, timezone, snapshot ID và filter rõ ràng.
- [ ] Extraction manifest có count, amount, quantity và hash.
- [ ] Source extract gốc được giữ bất biến.
- [ ] Watermark/event time/sequence được ghi nhận.
- [ ] Delta gồm record mới, sửa, hủy và late-arriving theo policy.
- [ ] Retry/replay có idempotency và duplicate control.

### Mapping và load

- [ ] Crosswalk giữ khóa đầy đủ, namespace và version.
- [ ] Validation phát hiện khóa trùng, sai loại và thiếu trường.
- [ ] Master data được nạp trước đối tượng phụ thuộc.
- [ ] Open items và GL opening balances không tạo posting trùng.
- [ ] Công cụ và log của các phương án chuyển đổi được tách biệt.
- [ ] Load run có accepted/rejected/skipped count và owner review.

### Reconciliation và quyết định

- [ ] Record-level kiểm tra key, partner, amount, due date và status.
- [ ] Control totals theo domain/currency/legal entity khớp.
- [ ] Subledger/GL và asset register được đối chiếu đúng bản chất.
- [ ] Exception có owner, due date, approval và retest evidence.
- [ ] R1 được giữ log; reset/reverse trước R2; không nạp chồng.
- [ ] Rollback decision được đưa ra trước mốc hết cửa sổ phục hồi.
- [ ] Offline transaction được nhập đúng một lần sau mở.
- [ ] Finance, Warehouse, Operations, IT và Steering ký đúng trách nhiệm.

**Kết quả cần đạt** là dữ liệu nguồn được bảo vệ và có thể phục hồi; snapshot và final extract có cutoff rõ; delta không bỏ sót hoặc tạo trùng; mapping bảo toàn định danh; số dư và open items khớp theo từng đối tượng lẫn tổng kiểm soát; quyết định go/rollback được đưa ra khi vẫn còn đủ thời gian và có bằng chứng. Chỉ mở hệ thống khi số liệu, quyền, kết nối, khả năng phục hồi và nhân sự trực đều được xác nhận.

