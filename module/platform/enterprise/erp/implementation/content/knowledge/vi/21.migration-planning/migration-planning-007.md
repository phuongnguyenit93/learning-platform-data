# Delta load, thời điểm chốt và ngăn thay đổi nguồn ngoài kiểm soát

## 1. Mục tiêu của bài học

Trong dự án **ERP_IMPLEMENTATION**, dữ liệu thường được chuyển từ một hoặc nhiều hệ thống cũ sang ERP mới. Việc trích xuất toàn bộ dữ liệu một lần có thể kéo dài, trong khi doanh nghiệp vẫn cần tiếp tục bán hàng, mua hàng, nhận hàng, xuất kho, thanh toán và ghi sổ. Dữ liệu nguồn vì vậy tiếp tục thay đổi trong lúc nhóm dự án làm sạch, mapping, nạp thử và kiểm thử.

**Delta load** là cách chuyển các thay đổi phát sinh sau một mốc dữ liệu nền (*baseline/snapshot*) sang hệ thống đích. Để delta load đáng tin cậy, nhóm dự án phải xác định:

- Mốc dữ liệu nền được chụp tại thời điểm nào và bao gồm những thay đổi nào.
- Cách nhận biết bản ghi mới, bản ghi được sửa và bản ghi bị xóa.
- Cách lấy các thay đổi phát sinh sau snapshot mà không bỏ sót hoặc nạp trùng.
- Thời điểm chốt nghiệp vụ và thời điểm kỹ thuật để ngừng nhận thay đổi.
- Ai được phép sửa dữ liệu nguồn trong giai đoạn migration, sửa theo quy trình nào và lưu bằng chứng ở đâu.
- Cách xử lý giao dịch đến muộn, giao dịch đang xử lý và thay đổi khẩn cấp.
- Cách đối soát dữ liệu trước/sau nạp và xác nhận điều kiện cutover.

Bài học thuộc chương **Kế hoạch di chuyển**, trong phạm vi lập kế hoạch và triển khai ERP từ khảo sát chênh lệch, thiết kế giải pháp, di chuyển dữ liệu, kiểm thử liên phòng ban đến chuyển đổi và hỗ trợ vận hành. Nội dung liên kết trực tiếp với migration rehearsal, data cleansing, data ownership, cutover, SIT/UAT, đối soát và quản trị thay đổi nguồn.

Sau bài học, người học có thể:

1. Phân biệt full load, baseline snapshot, incremental load và change data capture (CDC).
2. Thiết kế watermark, checkpoint, tombstone và cơ chế chống bỏ sót/nạp trùng.
3. Xác định business cutoff, extraction cutoff, source freeze và final delta.
4. Thiết lập kiểm soát thay đổi nguồn trong thời gian migration.
5. Tổ chức nạp delta có thể chạy lại, theo dõi trạng thái và phục hồi sau lỗi.
6. Đối soát dữ liệu, xử lý ngoại lệ và quyết định go/no-go theo bằng chứng.

**Nguyên tắc:** Delta load chỉ đáng tin khi nhóm dự án chứng minh được quan hệ giữa snapshot, chuỗi thay đổi tiếp theo và trạng thái cuối ở hệ thống đích. Một lần chạy job thành công hoặc tổng số bản ghi bằng nhau chưa đủ chứng minh dữ liệu đúng.

## 2. Vì sao cần delta load?

Giả sử doanh nghiệp có 500.000 mã hàng, khách hàng, nhà cung cấp và giao dịch mở cần chuyển sang ERP. Nhóm dự án trích xuất dữ liệu, làm sạch, mapping và nạp thử trong nhiều ngày. Trong thời gian đó, hệ thống cũ vẫn phát sinh:

- Nhà cung cấp mới, thay đổi địa chỉ hoặc điều khoản thanh toán.
- Mã hàng mới, thay đổi đơn vị tính hoặc trạng thái ngừng sử dụng.
- PO mới, PO thay đổi, nhận hàng một phần và PO bị hủy.
- Hóa đơn AP/AR mới, thanh toán, điều chỉnh và bù trừ.
- Tồn kho thay đổi do nhập, xuất, chuyển kho, kiểm kê và điều chỉnh.
- Giao dịch bị xóa, hủy hoặc đánh dấu không còn hiệu lực theo nghiệp vụ.

Nếu chỉ nạp snapshot ban đầu, ERP sẽ thiếu các thay đổi sau thời điểm trích xuất. Nếu nạp lại toàn bộ nhiều lần mà không có quy tắc, hệ thống có thể tạo trùng giao dịch, ghi đè dữ liệu mới hơn hoặc làm mất liên kết giữa master và transaction.

Delta load giúp thu hẹp lượng dữ liệu phải chuyển ở mỗi lần chạy. Nó cũng cho phép diễn tập nhiều lần và rút ngắn thời gian khóa nguồn tại cutover. Tuy nhiên, delta load làm tăng yêu cầu về định danh, thứ tự thay đổi, lịch sử xóa, watermark, xử lý giao dịch đến muộn và đối soát.

### 2.1. Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Vai trò trong migration |
| --- | --- | --- |
| **Full load** | Nạp toàn bộ tập dữ liệu trong phạm vi | Tạo nền dữ liệu ban đầu hoặc làm mới tập dữ liệu theo chiến lược được duyệt |
| **Baseline/snapshot** | Ảnh chụp nhất quán của dữ liệu tại một ranh giới xác định | Mốc tham chiếu để xác định thay đổi sau đó |
| **Incremental/delta load** | Chỉ lấy các bản ghi/thay đổi mới kể từ checkpoint trước | Cập nhật đích qua các lần chạy |
| **CDC** | Thu nhận thay đổi từ log, event hoặc cơ chế theo dõi thay đổi được hỗ trợ | Ghi nhận insert/update/delete theo thứ tự nguồn |
| **Watermark** | Vị trí hoặc mốc đã xử lý an toàn đến đâu | Xác định điểm bắt đầu của lần lấy delta tiếp theo |
| **Checkpoint** | Trạng thái tiến trình đã hoàn thành và có thể tiếp tục | Hỗ trợ chạy lại, phục hồi và kiểm toán |
| **Cutoff** | Mốc thời gian/nghiệp vụ dùng để phân định dữ liệu | Xác định giao dịch thuộc kỳ/hệ thống nào |
| **Source freeze** | Kiểm soát hoặc tạm dừng loại thay đổi nguồn đã xác định | Giảm thay đổi ngoài kế hoạch quanh cutover |
| **Final delta** | Lần lấy thay đổi cuối cùng theo quy tắc chốt | Đồng bộ các thay đổi còn lại trước khi mở hệ mới |

Delta load không nhất thiết là CDC. Một truy vấn theo trường updated_at có thể là incremental extraction, nhưng không tự động bảo đảm bắt được mọi thay đổi, đặc biệt là hard delete hoặc bản ghi được cập nhật với timestamp không đáng tin cậy.

## 3. Xác định phạm vi và đơn vị dữ liệu trước khi thiết kế delta

Không nên thiết kế một cơ chế delta chung cho mọi bảng hoặc mọi nghiệp vụ. Trước tiên phải phân loại dữ liệu theo miền, chủ sở hữu, mức độ quan trọng và cách xử lý.

| Nhóm dữ liệu | Ví dụ | Đặc điểm migration |
| --- | --- | --- |
| Master data | Customer, supplier, item, UOM, warehouse, chart of accounts | Thường có cập nhật thuộc tính, trạng thái, mapping và quan hệ cha/con |
| Open transactions | PO/SO mở, GR chưa invoice, AP/AR chưa thanh toán | Cần giữ trạng thái, số lượng/số tiền còn lại và tham chiếu |
| Opening balances | GL, tồn kho, công nợ, tài sản | Cần chốt số liệu tại cutoff và đối soát với sổ |
| Reference/history | Giao dịch đã đóng, lịch sử đơn, chứng từ cũ | Có thể chuyển, lưu trữ hoặc truy cập read-only theo phạm vi |
| Configuration | Payment term, tax code, workflow, role, mapping | Thay đổi phải qua phê duyệt và quản lý phiên bản |
| Attachments/documents | Hợp đồng, chứng từ scan, file đính kèm | Cần giữ liên kết, quyền truy cập, retention và checksum |

### 3.1. Xác định grain và khóa dữ liệu

Với từng đối tượng, ghi rõ một dòng đại diện cho điều gì và khóa nào xác định duy nhất bản ghi:

- Customer: một khách hàng theo mã và phạm vi pháp nhân hay một hồ sơ toàn tập đoàn?
- Item: một mã hàng toàn cục hay mã hàng riêng theo tổ chức/kho?
- PO: một header, một line hay một schedule/delivery line?
- Inventory: theo item, warehouse, bin, lot, serial, owner và trạng thái chất lượng?
- AP/AR: theo chứng từ, dòng, khoản thanh toán hay open item?

Nếu snapshot đếm theo header nhưng delta đếm theo line, tổng bản ghi sẽ không có ý nghĩa đối chiếu. Phải thống nhất grain, business key, source key và target key trước khi chạy.

### 3.2. Phân biệt khóa nghiệp vụ và khóa kỹ thuật

Giữ cả:

- **Source primary key:** ID nội bộ ở hệ thống cũ.
- **Business key:** Mã nghiệp vụ được người dùng nhận diện, ví dụ PO number.
- **Target key:** ID do ERP mới cấp.
- **Cross-reference key:** Quan hệ giữa ID cũ và ID mới.
- **Change/event ID:** Định danh thay đổi hoặc thông điệp delta.

Không giả định mã nghiệp vụ luôn duy nhất giữa các pháp nhân hoặc hệ thống. Nếu PO-1008 xuất hiện ở hai company code, khóa ghép có thể cần company code + source system + PO ID.

## 4. Mô hình snapshot và delta

Một mô hình cơ bản gồm:

1. Chọn ranh giới snapshot và tạo baseline nhất quán.
2. Lưu watermark/position của nguồn tại hoặc ngay sau snapshot.
3. Trích xuất, làm sạch, mapping và nạp baseline vào staging/ERP.
4. Thu nhận thay đổi kể từ watermark bằng CDC hoặc incremental extraction.
5. Chuẩn hóa và sắp thứ tự thay đổi theo khóa/phiên bản.
6. Nạp delta có chống trùng và lưu checkpoint.
7. Đối soát, xử lý lỗi và tiếp tục các batch kế tiếp.
8. Chạy final delta tại cutoff đã phê duyệt trước khi mở hệ mới.

~~~mermaid
flowchart TD
    A["Chọn phạm vi và cutoff"] --> B["Tạo snapshot nhất quán"]
    B --> C["Ghi snapshot ID và source watermark"]
    C --> D["Extract / profile / cleanse / map"]
    D --> E["Load baseline vào staging/ERP"]
    E --> F["Đối soát baseline"]
    F -->|Đạt| G["Thu nhận delta từ watermark"]
    F -->|Không đạt| D
    G --> H["Validate / deduplicate / order"]
    H --> I["Apply delta và lưu checkpoint"]
    I --> J["Đối soát từng batch"]
    J -->|Còn thay đổi| G
    J -->|Đạt cutoff| K["Final delta và sign-off"]
    K --> L["Chuyển quyền vận hành / mở ERP"]
~~~

Sơ đồ là quy trình logic. Nền tảng thực tế có thể dùng database snapshot, export file, API, CDC connector hoặc công cụ migration do nhà cung cấp hỗ trợ. Không tự đọc/ghi trực tiếp database nội bộ ERP nếu đó không phải giao diện được hỗ trợ.

## 5. Chọn phương pháp thu nhận thay đổi

### 5.1. Timestamp-based incremental extraction

Nguồn có trường created_at hoặc updated_at. Job lấy bản ghi có timestamp sau watermark:

\[
\text{updated\_at} > W_{\text{previous}}
\]

Phương pháp này dễ triển khai nhưng chỉ đáng tin khi:

- Mọi thay đổi cần chuyển đều cập nhật timestamp.
- Timestamp không bị sửa lùi hoặc ghi theo đồng hồ lệch không kiểm soát.
- Có cách xử lý nhiều bản ghi cùng timestamp.
- Có lịch sử xóa hoặc soft delete nếu cần chuyển xóa.
- Có thể truy vấn ổn định khi dữ liệu thay đổi trong lúc đọc.

Không dùng riêng timestamp nếu hệ thống cũ có cập nhật không ghi updated_at, import trực tiếp bỏ qua trigger, hoặc hard delete không để lại dấu vết.

### 5.2. Composite watermark

Nếu nhiều bản ghi có cùng timestamp, dùng watermark kết hợp timestamp và khóa duy nhất:

\[
(updated\_at, source\_id) > (W_t, W_{id})
\]

Ví dụ job đã xử lý đến timestamp 10:00:00 và source ID 500. Lần sau lấy các bản ghi có timestamp lớn hơn 10:00:00 hoặc cùng timestamp nhưng ID lớn hơn 500. Điều kiện chính xác cần phù hợp kiểu sắp xếp, collation và khả năng truy vấn của nguồn.

### 5.3. Overlap window

Một cách giảm rủi ro timestamp đến muộn là đọc lặp lại một khoảng thời gian trước watermark:

\[
W_{\text{query}}=W_{\text{previous}}-\Delta
\]

Trong đó \(\Delta\) là overlap window đã chọn. Các bản ghi trong khoảng lặp phải được deduplicate/upsert theo khóa và phiên bản. Overlap không thay thế CDC hoặc deletion log; nó chỉ giúp bắt một số cập nhật đến muộn trong giới hạn đã định.

### 5.4. Change Data Capture (CDC)

CDC có thể lấy thay đổi từ transaction log, change table, trigger/audit log hoặc cơ chế event được nguồn hỗ trợ. CDC thường có lợi thế:

- Theo dõi insert/update/delete theo khả năng của nguồn.
- Có vị trí tuần tự như log sequence/commit position.
- Giảm việc quét lại toàn bộ bảng.
- Có thể giữ thứ tự commit trong phạm vi connector/partition.

Nhưng CDC cần kiểm tra retention của log, khả năng snapshot ban đầu, schema evolution, quyền truy cập, transaction boundary, delete event, replay và hỗ trợ của nhà cung cấp. Nếu log bị hết retention trước khi job bắt kịp, có thể phải tạo snapshot mới hoặc thực hiện recovery theo quy trình.

### 5.5. Event/outbox hoặc change log ứng dụng

Nếu ứng dụng nguồn có cơ chế phát sự kiện hoặc outbox được hỗ trợ, có thể dùng để thu nhận thay đổi nghiệp vụ. Cần bảo đảm event được tạo cùng ranh giới transaction phù hợp, có event ID, version và khả năng replay. Một audit log chỉ ghi người sửa không mặc nhiên là change feed đầy đủ cho migration.

### 5.6. Chọn phương pháp theo khả năng nguồn

| Điều kiện nguồn | Phương pháp có thể xem xét | Rủi ro cần xử lý |
| --- | --- | --- |
| Có transaction log/CDC được hỗ trợ | Log-based CDC | Log retention, schema, restart và snapshot coordination |
| Có change table hoặc audit đầy đủ | Change-table incremental | Thiếu event, retention và cleanup |
| Có updated_at đáng tin và soft delete | Timestamp + composite watermark/overlap | Timestamp trùng, clock skew và late update |
| Chỉ có file export định kỳ | Batch delta theo manifest/version | File trùng, file thiếu, thứ tự và delete marker |
| Không có lịch sử thay đổi đáng tin | Snapshot lặp có kiểm soát hoặc source freeze + final extract | Cửa sổ dừng, khối lượng và rủi ro bỏ sót |

Phương pháp phải được chứng minh bằng dữ liệu thử và tài liệu hệ thống nguồn, không chọn chỉ vì công cụ ETL có sẵn một connector.

## 6. Watermark, checkpoint và thứ tự xử lý

### 6.1. Watermark là gì?

Watermark là vị trí nguồn cho biết tiến trình đã thu nhận thay đổi đến đâu. Nó có thể là:

- Timestamp và khóa phụ.
- Sequence number hoặc monotonically increasing ID.
- CDC log position/LSN/SCN/offset.
- Change version hoặc token do API nguồn cấp.
- Batch ID và thời điểm snapshot trong trao đổi file.

Watermark phải được lưu cùng source system, dataset, schema version và snapshot ID. Không dùng một watermark chung cho các bảng có nguồn hoặc cơ chế thay đổi khác nhau.

### 6.2. Phân biệt extracted, applied và reconciled watermark

Nên phân biệt:

- **Extracted watermark:** Thay đổi đã được lấy khỏi nguồn.
- **Applied watermark:** Thay đổi đã được áp dụng thành công vào hệ đích.
- **Reconciled watermark:** Phạm vi đã được đối soát và chấp nhận.

Nếu job cập nhật watermark ngay sau khi extract nhưng trước khi load, lỗi ở bước load có thể khiến lần sau bỏ qua dữ liệu chưa được áp dụng. Checkpoint cần thể hiện trạng thái từng chặng, không chỉ lưu một timestamp last run.

### 6.3. Checkpoint theo batch

Một batch cần lưu:

| Trường | Ý nghĩa |
| --- | --- |
| Migration run ID | Định danh lần chạy |
| Dataset/object ID | Bảng/đối tượng đang chuyển |
| Snapshot ID | Baseline mà delta phụ thuộc |
| From/to watermark | Khoảng thay đổi của batch |
| Batch ID | Định danh batch |
| Record counts | Insert/update/delete/ignored/rejected |
| Payload/file checksum | Kiểm tra tính toàn vẹn nếu phù hợp |
| Extract/load status | Trạng thái từng giai đoạn |
| Reconciliation status | Chưa chạy/đạt/lệch/ngoại lệ được duyệt |
| Retry count/error reference | Lịch sử lỗi và xử lý lại |
| Approved by/time | Phê duyệt ngoại lệ hoặc checkpoint nếu yêu cầu |

Chỉ tiến watermark áp dụng sau khi batch đã được lưu bền vững và có thể khôi phục. Quy tắc cụ thể phụ thuộc kiến trúc staging và transaction của công cụ migration.

### 6.4. Thứ tự và phụ thuộc dữ liệu

Ví dụ customer master phải tồn tại trước khi nạp sales order; supplier và item phải có trước PO; PO line phải có trước GR tham chiếu. Delta cần xử lý theo dependency graph hoặc staging để trì hoãn bản ghi có tham chiếu chưa sẵn sàng.

Với nhiều thay đổi cùng một đối tượng, phải xác định thứ tự theo source commit/version. Không để update cũ đến sau ghi đè update mới. Nếu hệ thống nguồn không cung cấp thứ tự đáng tin, cần chiến lược so sánh version, timestamp đáng tin hoặc lấy lại trạng thái mới nhất từ nguồn.

## 7. Xử lý insert, update và delete

### 7.1. Insert

Khi một bản ghi mới xuất hiện:

1. Xác thực khóa và dữ liệu bắt buộc.
2. Kiểm tra mapping và quan hệ tham chiếu.
3. Kiểm tra bản ghi đã tồn tại ở đích chưa.
4. Tạo mới hoặc xử lý như upsert theo contract.
5. Lưu source key, target key, batch ID và trạng thái.

Không coi mọi insert event là tạo mới nếu cùng source key đã được nạp ở baseline hoặc batch trước.

### 7.2. Update

Update cần xác định:

- Cập nhật toàn bộ bản ghi hay chỉ field thay đổi?
- Trường nào do nguồn sở hữu và trường nào được người dùng ERP quản trị sau migration?
- Có cần giữ lịch sử thay đổi hoặc effective date?
- Nếu target đã có thay đổi mới hơn thì xử lý conflict thế nào?
- Update có tác động tới giao dịch đã phát sinh hoặc báo cáo đã chốt không?

Nếu ERP đã trở thành nguồn chuẩn cho một thuộc tính sau cutover, không tiếp tục cho delta từ legacy ghi đè thuộc tính đó. Phải có mốc chuyển quyền sở hữu và quy tắc phân vùng.

### 7.3. Delete và tombstone

Hard delete thường làm bản ghi biến mất khỏi truy vấn timestamp, vì vậy delta có thể không biết bản ghi đã bị xóa. Cần một trong các cách:

- Soft delete với cờ trạng thái và ngày xóa.
- CDC delete event.
- Deletion audit/change table.
- Danh sách khóa bị xóa theo batch.
- Đối chiếu snapshot theo phạm vi nếu nguồn không có log xóa.

**Tombstone** là bản ghi/dấu sự kiện cho biết khóa đã bị xóa hoặc ngừng hiệu lực. Nó giúp consumer biết phải vô hiệu hóa, đóng hoặc xử lý bản ghi đích theo chính sách.

Không tự động xóa dữ liệu ERP chỉ vì bản ghi nguồn không còn xuất hiện. Việc xóa có thể bị hạn chế bởi lịch sử kế toán, chứng từ, quan hệ giao dịch, retention hoặc yêu cầu kiểm toán. Nhiều trường hợp phải chuyển trạng thái inactive/blocked thay vì xóa vật lý.

## 8. Snapshot nhất quán và ranh giới dữ liệu

Snapshot phải đại diện cho một trạng thái dữ liệu có thể giải thích. Nếu extract nhiều bảng vào các thời điểm khác nhau trong khi nguồn vẫn thay đổi, dữ liệu có thể không còn quan hệ nhất quán: PO đã được cập nhật nhưng GR chưa được lấy, hoặc customer đã bị đổi mã nhưng order vẫn giữ tham chiếu cũ.

### 8.1. Các cách tạo snapshot

Tùy khả năng hệ thống nguồn:

- Database-consistent snapshot hoặc transactionally consistent export.
- Snapshot token/SCN/LSN kết hợp CDC position.
- Export theo batch có mốc thời gian và quy tắc khóa dữ liệu.
- Snapshot theo từng miền có dependency và đối soát riêng.

Không giả định một file export lớn tự động là snapshot nhất quán. Cần biết cách công cụ tạo file và có bao gồm thay đổi phát sinh trong lúc export hay không.

### 8.2. Snapshot ID và high watermark

Lưu:

- Snapshot ID và thời điểm bắt đầu/kết thúc.
- Source system/database/tenant và phạm vi tổ chức.
- High watermark hoặc commit position gắn với snapshot.
- Bộ lọc, điều kiện trạng thái và phiên bản schema.
- Số bản ghi, control total và checksum nếu áp dụng.
- Công cụ/phiên bản, người chạy và bằng chứng.

Nếu snapshot được tạo từ nhiều bảng ở các thời điểm khác nhau, phải ghi rõ quan hệ thời điểm và cách bảo đảm tính nhất quán xuyên bảng.

## 9. Thời điểm chốt: business cutoff và technical cutoff

**Cutoff** phải được định nghĩa bằng quy tắc nghiệp vụ, không chỉ bằng ngày trên lịch.

### 9.1. Business cutoff

Business cutoff xác định giao dịch nào thuộc kỳ hoặc hệ thống cũ/mới. Ví dụ:

- Giao dịch phát sinh trước thời điểm T và đã đủ điều kiện ghi nhận thuộc hệ cũ.
- Giao dịch mới sau T thuộc ERP theo quy tắc cutover.
- Giao dịch bắt đầu trước T nhưng hoàn tất sau T được xử lý theo nhóm open transactions đã được phê duyệt.

Không phải mọi giao dịch đều dùng cùng một mốc. PO, GR, invoice, payment, inventory movement và GL posting có thể có ngày nghiệp vụ khác nhau. Process owner và Finance phải chốt cách phân loại từng loại giao dịch.

### 9.2. Technical cutoff

Technical cutoff là vị trí nguồn cuối cùng mà migration đã thu nhận và áp dụng trước khi mở hệ mới. Nó có thể là CDC log position, sequence, timestamp hoặc batch ID. Technical cutoff phải liên kết được với business cutoff và snapshot.

Nếu business cutoff là 23:59 giờ Việt Nam nhưng technical job dùng UTC, cần chuyển đổi rõ múi giờ và xử lý ngày giờ mùa hè nếu hệ thống có liên quan. Tránh so sánh timestamp không có timezone.

### 9.3. Quy tắc giao dịch ở ranh giới

Đối với mỗi loại giao dịch, ghi:

- Event date nào quyết định hệ sở hữu?
- Accounting/posting date có được phép khác event date không?
- Giao dịch tạo trước cutoff nhưng duyệt sau cutoff thuộc luồng nào?
- Giao dịch đã gửi nhưng chưa có ACK cuối được xác minh ở đâu?
- Giao dịch phát sinh trong thời gian khóa được ghi nhận tạm thế nào?
- Ai duyệt ngoại lệ và cách đưa vào ERP sau mở?

Không dùng một điều kiện kiểu created_at < cutoff cho tất cả nếu quy trình có nhiều mốc và trạng thái.

## 10. Source freeze và ngăn thay đổi ngoài kiểm soát

Source freeze không nhất thiết có nghĩa dừng toàn bộ hoạt động doanh nghiệp. Đây là **cơ chế kiểm soát loại thay đổi, phạm vi và thời điểm** để dữ liệu nguồn có thể được chốt, trích xuất và đối soát an toàn.

### 10.1. Phân biệt các mức freeze

| Mức | Nội dung | Ví dụ |
| --- | --- | --- |
| **Configuration freeze** | Dừng thay đổi cấu hình nguồn có thể ảnh hưởng mapping/logic | Không tự sửa chart of accounts, tax code, UOM hoặc workflow |
| **Master-data freeze** | Hạn chế tạo/sửa/xóa master data trong phạm vi migration | Thay đổi supplier/item phải qua ticket và phê duyệt |
| **Transaction freeze** | Tạm dừng hoặc giới hạn một loại giao dịch trong cửa sổ cutover | Tạm khóa nhận hàng tại một kho để chốt tồn |
| **Interface freeze** | Kiểm soát thay đổi endpoint, schema, mapping và lịch đồng bộ | Không deploy interface mới trong cửa sổ cuối |
| **Code/release freeze** | Hạn chế triển khai phần mềm và thay đổi cấu hình | Chỉ cho phép release khẩn cấp theo quy trình |

Phạm vi freeze phải dựa trên rủi ro và lịch vận hành. Có thể tiếp tục giao dịch thường ngày nhưng kiểm soát thay đổi master/configuration chặt hơn; một số quy trình cần cửa sổ dừng riêng.

### 10.2. Những thay đổi cần kiểm soát

- Tạo/sửa/xóa customer, supplier, item, UOM, warehouse và account.
- Đổi mapping, trạng thái, nhóm thuế, payment term hoặc chart of accounts.
- Sửa PO/SO đang mở, GR, invoice, payment và tồn kho.
- Import hàng loạt hoặc chạy job cập nhật dữ liệu.
- Thay đổi interface, schema, API credential và lịch batch.
- Thay đổi code, extension, report hoặc cấu hình có ảnh hưởng extract.
- Sửa dữ liệu trực tiếp bằng quyền quản trị hoặc script ngoài quy trình.

### 10.3. Change control trong thời gian freeze

Mỗi thay đổi phải có:

1. Change ID và người yêu cầu.
2. Lý do nghiệp vụ, mức khẩn cấp và phạm vi dữ liệu.
3. Bản ghi/đối tượng bị ảnh hưởng và source key.
4. Giá trị trước/sau hoặc phiên bản trước/sau.
5. Người phê duyệt nghiệp vụ và IT/data owner theo thẩm quyền.
6. Thời điểm thực hiện, người thực hiện và bằng chứng.
7. Tác động đến snapshot, watermark, delta batch và mapping.
8. Cách xác nhận thay đổi đã được thu nhận vào migration.

Thay đổi khẩn cấp không bị cấm tuyệt đối, nhưng phải được ghi nhận và đưa vào delta/reconciliation. Không chấp nhận sửa ngoài kiểm soát rồi chỉ thông báo miệng sau đó.

## 11. Quy trình phê duyệt thay đổi khẩn cấp

Khi doanh nghiệp cần tạo nhà cung cấp mới, điều chỉnh tài khoản ngân hàng hoặc xử lý giao dịch quan trọng trong freeze window:

1. Người yêu cầu tạo ticket theo luồng emergency change.
2. Process owner xác nhận tác động nghiệp vụ và tính khẩn cấp.
3. Data owner/Finance/IT đánh giá tác động đến mapping, kiểm soát và migration.
4. Người có thẩm quyền phê duyệt phạm vi và thời điểm.
5. Người được phân quyền thực hiện trên nguồn.
6. Lưu before/after, source key, timestamp, change ID và người thực hiện.
7. Đưa thay đổi vào delta queue hoặc extraction bổ sung.
8. Xác nhận target đã nhận đúng và đối soát.
9. Đóng ticket chỉ khi có bằng chứng migration và nghiệp vụ.

Nếu thay đổi xảy ra sau final extraction nhưng trước khi mở ERP, phải đánh giá xem cần final delta bổ sung, sửa staging/target có kiểm soát hay trì hoãn go-live. Không tự chọn cách xử lý theo sự tiện lợi của đội kỹ thuật.

## 12. Thiết kế delta pipeline có thể chạy lại

Một pipeline tốt phải hỗ trợ restart sau lỗi mà không làm mất hoặc nhân đôi dữ liệu.

### 12.1. Các bước pipeline

1. **Discover:** Xác định source, phạm vi, watermark và schema version.
2. **Extract:** Thu nhận thay đổi vào landing/staging có batch ID.
3. **Persist:** Lưu payload gốc, metadata, checkpoint và checksum nếu phù hợp.
4. **Validate:** Kiểm tra schema, key, reference, quyền và miền giá trị.
5. **Normalize/map:** Chuẩn hóa mã, đơn vị, trạng thái và quan hệ.
6. **Order/deduplicate:** Sắp thứ tự và loại bỏ event trùng theo contract.
7. **Apply:** Upsert/inactivate/adjust theo quy tắc đích.
8. **Reconcile:** So sánh source, staging và target.
9. **Commit checkpoint:** Chỉ tiến watermark áp dụng khi batch đã được xử lý an toàn.
10. **Report:** Ghi kết quả, lỗi, owner và bằng chứng.

### 12.2. Trạng thái batch

| Trạng thái | Ý nghĩa | Hành động tiếp |
| --- | --- | --- |
| CREATED | Batch đã được tạo | Kiểm tra phạm vi và watermark |
| EXTRACTED | Dữ liệu đã lấy từ nguồn | Validate và lưu staging |
| VALIDATED | Qua kiểm tra cấu trúc/nghiệp vụ | Mapping và apply |
| APPLIED | Đã nạp vào đích | Reconcile |
| RECONCILED | Đã đối soát đạt | Có thể commit checkpoint |
| PARTIAL | Một phần bản ghi thành công | Xử lý lỗi và quyết định replay |
| FAILED | Batch lỗi | Điều tra, khôi phục từ checkpoint |
| APPROVED_EXCEPTION | Có chênh lệch được duyệt | Lưu phê duyệt và phạm vi ngoại lệ |

Không cập nhật batch thành RECONCILED chỉ vì số dòng bằng nhau. Cần kiểm tra khóa, nội dung, trạng thái, tổng số lượng/giá trị và ngoại lệ.

### 12.3. Idempotent apply

Khi chạy lại một batch:

- Dùng batch ID, source key và change/event ID để nhận diện.
- Update có điều kiện theo source version/sequence để không ghi đè dữ liệu mới hơn.
- Insert lặp phải được nhận diện như đã xử lý.
- Delete/tombstone lặp không tạo thêm tác động.
- Giữ kết quả lần chạy trước để có thể xác định bản ghi nào đã thành công.

Không tạo ID mới cho cùng một thay đổi chỉ vì job được khởi động lại.

## 13. Xử lý thay đổi đến muộn và thay đổi ngoài thứ tự

Một bản ghi có thể được sửa sau khi watermark đã đi qua vì:

- Hệ nguồn cập nhật chậm timestamp.
- Batch nguồn ghi dữ liệu trễ.
- Job đồng bộ chạy không đúng lịch.
- Đồng hồ giữa các hệ thống lệch.
- Một giao dịch được duyệt sau khi đã tạo.
- CDC consumer bị ngừng và phục hồi từ vị trí cũ.

### 13.1. Cách phát hiện

- Theo dõi source commit time và ingestion time riêng.
- Có overlap window hoặc late-arrival window được thiết kế.
- So sánh source version/sequence nếu có.
- Chạy periodic reconciliation hoặc snapshot comparison theo phạm vi.
- Theo dõi tuổi bản ghi thay đổi và độ trễ từ source đến target.

### 13.2. Cách xử lý

1. Xác định thay đổi thuộc batch/watermark nào và có bị bỏ sót không.
2. Kiểm tra target đã có version mới hơn chưa.
3. Nếu thay đổi còn hợp lệ, đưa vào late-delta batch với tham chiếu gốc.
4. Nếu target đã là nguồn chuẩn, không ghi đè; chuyển sang quy trình conflict resolution.
5. Đối soát tác động tới giao dịch và báo cáo phụ thuộc.
6. Lưu nguyên nhân và cập nhật quy tắc extraction nếu lỗi có tính hệ thống.

Không dùng ingestion timestamp thay cho source event time mà không lưu cả hai. Nếu chỉ biết lúc dữ liệu đến, sẽ khó phân biệt giao dịch cũ đến muộn với giao dịch mới.

## 14. Quản lý thay đổi master data sau khi chuyển quyền

Khi một miền dữ liệu đã chuyển sang ERP và ERP trở thành system of record, hệ thống cũ không còn được phép ghi đè dữ liệu đó ngoài phạm vi chuyển tiếp đã duyệt.

Ví dụ:

- Trước cutover, legacy quản lý supplier master.
- Sau cutover, ERP/MDM được chỉ định là nguồn chuẩn.
- Một thay đổi supplier mới phát sinh ở ERP sau cutover không được đưa ngược về target bằng delta legacy cũ.
- Nếu hệ thống legacy vẫn cần bản sao, ERP phải phát luồng đồng bộ ngược theo contract riêng; quyền sở hữu vẫn thuộc ERP.

### 14.1. Phân vùng ownership theo thời gian và đơn vị

Có thể chuyển từng pháp nhân, kho hoặc nhóm dữ liệu. Vì vậy, SoR cần gắn với:

- Data domain và attribute.
- Legal entity/site/warehouse.
- Effective date/time.
- Migration wave/cutover ID.
- Source system và target system.
- Read/write permission.

Một kho chưa chuyển có thể tiếp tục sở hữu tồn kho trong WMS, trong khi kho đã chuyển thuộc ERP Inventory. Routing và delta phải lọc đúng phạm vi, không áp dụng toàn cục.

## 15. Đối soát delta load

Đối soát cần được thực hiện ở nhiều lớp, từ số lượng bản ghi đến trạng thái nghiệp vụ và số dư tài chính.

### 15.1. Đối soát số lượng

- Tổng insert/update/delete theo batch.
- Số bản ghi được extract, validate, apply, reject và ignore.
- Số khóa duy nhất ở source, staging và target.
- Số bản ghi bị trùng hoặc không có mapping.
- Số tombstone và bản ghi bị inactive.

### 15.2. Đối soát nội dung

- So sánh key và thuộc tính trọng yếu.
- So sánh trạng thái, ngày hiệu lực và version.
- Kiểm tra quan hệ header/line, parent/child và reference.
- So sánh checksum/hash theo tập field được chuẩn hóa nếu phù hợp.
- Lấy mẫu theo rủi ro và truy vết đến chứng từ nguồn.

Hash chỉ có ý nghĩa khi hai bên chuẩn hóa cùng cách biểu diễn, thứ tự trường, null, encoding và precision. Không dùng checksum toàn file để kết luận các trường nghiệp vụ đã mapping đúng.

### 15.3. Đối soát số lượng và giá trị nghiệp vụ

Đối với tồn kho, kiểm tra item/warehouse/bin/lot/serial/UOM, số lượng và trạng thái chất lượng. Đối với AP/AR, kiểm tra số tiền gốc, đồng tiền, số còn mở, hạn thanh toán và tổng theo tài khoản. Đối với GL, kiểm tra debit/credit, ledger, kỳ và tổng số dư.

Không cộng số tiền của nhiều đồng tiền vào một tổng nếu chưa quy đổi theo chính sách đã xác nhận.

### 15.4. Reconciliation exception

Mỗi sai lệch cần:

- Exception ID và batch ID.
- Source key/target key.
- Loại sai lệch: missing, duplicate, mapping, value, status, relationship, timing.
- Giá trị nguồn, staging và đích.
- Owner, mức độ, hạn xử lý.
- Quyết định sửa, bỏ qua có phê duyệt hoặc chuyển kỳ.
- Bằng chứng chạy lại và xác nhận đóng.

Không sửa trực tiếp target để làm số khớp mà không lưu nguyên nhân, người duyệt và đường truy vết.

## 16. Xử lý giao dịch đang chạy qua thời điểm chốt

Giao dịch đang xử lý (*in-flight transaction*) có thể bắt đầu trước cutoff nhưng hoàn tất sau cutoff. Ví dụ PO đã phát hành, WMS đang nhận hàng; payment đã gửi ngân hàng nhưng chưa có trạng thái cuối; batch POS đã đóng ca nhưng chưa gửi ERP.

### 16.1. Phân loại

| Trạng thái tại cutoff | Ví dụ | Quyết định |
| --- | --- | --- |
| Đã tạo, chưa duyệt | PR/PO draft | Hủy, hoàn tất ở legacy hoặc chuyển trạng thái sang ERP |
| Đã duyệt, chưa thực hiện | PO đã phát hành, chưa nhận | Chuyển open quantity và tham chiếu |
| Đang thực hiện một phần | PO nhận một phần | Chuyển phần đã nhận và lượng còn lại |
| Đã thực hiện, chưa ghi nhận tài chính | GR có nhưng invoice chưa về | Chuyển GR/open item và liên kết |
| Đã gửi interface, chưa có ACK cuối | PO/GR đang chờ phản hồi | Tra cứu trạng thái trước replay |
| Đã gửi ngân hàng, chưa có kết quả | Payment pending | Xác nhận với ngân hàng/đầu nhận trước khi gửi lại |
| Có dispute/hold | Invoice đang tranh chấp | Gán owner và phương án xử lý sau cutover |

### 16.2. Quy tắc phân loại theo event

Không quyết định chỉ theo ngày tạo. Cần xem:

- Giao dịch đã được phê duyệt chưa?
- Có phát sinh quyền/nghĩa vụ hoặc thay đổi tồn kho chưa?
- Đã gửi sang hệ thống ngoài chưa?
- Có trạng thái xác nhận cuối không?
- Có thể hoàn tất ở legacy trước freeze không?
- Nếu chuyển sang ERP, dữ liệu nào phải giữ để tiếp tục?

### 16.3. Không ghi kép trong thời gian chuyển tiếp

Mỗi giao dịch phải có một hệ thống chịu trách nhiệm xử lý tiếp tại một thời điểm. Nếu cần chuyển giao, ghi source transaction ID, target reference, trạng thái cũ/mới, lượng/số tiền còn lại và mốc hiệu lực. Không tạo chứng từ mới độc lập nếu nó đại diện cho phần còn lại của giao dịch cũ.

## 17. Kế hoạch freeze và final delta

Một kế hoạch cutover cần có lịch rõ, owner và điều kiện dừng.

| Giai đoạn tham khảo | Công việc | Bằng chứng |
| --- | --- | --- |
| T-30 đến T-14 | Xác định scope, nguồn, watermark, mapping, loại thay đổi cần freeze | Migration strategy, source inventory, change policy |
| T-14 đến T-7 | Diễn tập snapshot/delta, test delete, late change, replay và đối soát | Rehearsal result, exception log |
| T-7 đến T-1 | Thông báo freeze, chốt quyền, lịch giao dịch và trực hỗ trợ | Freeze notice, access review, runbook |
| T0 trước khóa | Hoàn tất giao dịch có thể đóng ở legacy, ghi nhận in-flight list | Open transaction register |
| T0 freeze window | Khóa loại thay đổi theo phạm vi, chụp snapshot/delta cuối | Freeze log, source watermark, extract manifest |
| T0 final delta | Nạp delta cuối, xử lý late changes và đối soát | Final delta report, reconciliation sign-off |
| T0 go/no-go | Xác nhận dữ liệu, quyền, interface và sẵn sàng vận hành | Go/no-go record |
| T+1/hypercare | Theo dõi giao dịch đầu tiên, sai lệch và thay đổi phát sinh | Daily reconciliation, issue log |

Mốc T-30/T0 chỉ là ví dụ. Lịch thực tế phụ thuộc khối lượng, khả năng dừng, chu kỳ kinh doanh, hệ thống ngoài và thời gian phục hồi.

### 17.1. Các bước final delta

1. Xác nhận source freeze có hiệu lực cho đúng phạm vi.
2. Chụp danh sách thay đổi và giao dịch đang xử lý.
3. Ghi high watermark cuối cùng và timestamp/timezone.
4. Extract final delta, bao gồm insert/update/delete/tombstone và thay đổi được phê duyệt.
5. Kiểm tra batch manifest, số lượng, checksum và schema.
6. Apply theo thứ tự dependency, chống trùng và lưu checkpoint.
7. Reconcile record-level, business-level và control totals.
8. Xử lý exception hoặc xin chấp thuận ngoại lệ có phạm vi rõ.
9. Process owner/data owner/Finance ký xác nhận.
10. Chuyển quyền ghi và routing sang ERP theo runbook.

### 17.2. Khi phát hiện thay đổi sau final delta

Nếu có thay đổi hợp lệ phát sinh sau final extraction:

- Dừng bước mở hệ mới nếu thay đổi ảnh hưởng dữ liệu trọng yếu chưa được chuyển.
- Xác định source key, thời điểm, change ID và tác động.
- Chọn final delta bổ sung hoặc xử lý ngoại lệ có phê duyệt.
- Chạy lại đối soát và cập nhật sign-off.
- Chỉ mở khi owner xác nhận rủi ro còn lại nằm trong ngưỡng được chấp thuận.

Không âm thầm bỏ qua thay đổi chỉ vì đã qua thời điểm cutover dự kiến.

## 18. Kiểm soát quyền và audit trong giai đoạn migration

Quyền truy cập nguồn thường là nguyên nhân khiến dữ liệu thay đổi ngoài kế hoạch. Cần kiểm soát:

- Ai được tạo/sửa/xóa master data trong freeze window?
- Ai được chạy import hàng loạt hoặc job cập nhật?
- Ai được thay đổi mapping, schema và interface?
- Ai có quyền truy cập database hoặc công cụ quản trị nguồn?
- Tài khoản dịch vụ nào tiếp tục ghi dữ liệu?
- Quyền nào cần thu hồi hoặc chuyển read-only sau cutover?

### 18.1. Kiểm soát tối thiểu

1. Rà soát danh sách user, role và service account trước freeze.
2. Thu hẹp quyền theo phạm vi; tạm khóa quyền không cần thiết.
3. Bắt buộc ticket/approval cho thay đổi được phép.
4. Ghi log before/after, user, timestamp, source key và change ID.
5. Theo dõi import, script, batch và cập nhật hàng loạt.
6. Rà soát audit log định kỳ trong freeze window.
7. Sau cutover, thu hồi quyền ghi legacy theo phạm vi đã chuyển.

Nếu hệ thống nguồn không có audit log đủ chi tiết, phải có biện pháp bù như change register, snapshot comparison hoặc freeze chặt hơn. Cần nêu rõ giới hạn bằng chứng.

## 19. RACI và quyền quyết định

| Hoạt động | Process owner | Data owner | IT/Migration | Source system owner | Finance/Control | PM/Steering |
| --- | --- | --- | --- | --- | --- | --- |
| Chốt phạm vi và grain dữ liệu | A | R | C | C | C | I |
| Chọn snapshot/delta/CDC | C | C | A/R | R | I | I |
| Xác nhận mapping và quality rule | C | A | R | C | C | I |
| Phê duyệt source freeze | A (nghiệp vụ) | C | R | R | C | A (nếu vượt thẩm quyền) |
| Duyệt emergency change | A/C | R/C | C | R | C | Theo ma trận quyền |
| Đối soát opening balance | C | R | R | C | A | I |
| Xác nhận final delta | A | R | R | C | A theo dữ liệu tài chính | I |
| Go/no-go cutover | C | C | R | C | C | A |
| Thu hồi quyền legacy | C | C | R | A/R | I | I |

RACI này là mẫu. Cần xác định một A duy nhất cho từng quyết định theo governance thực tế; nếu quyết định liên quan số dư tài chính, quyền phê duyệt của Finance/Controller phải được thể hiện rõ.

### 19.1. Decision log

Ghi lại các quyết định:

- Chọn CDC hay timestamp incremental.
- Chọn business cutoff và technical cutoff.
- Các nhóm dữ liệu được freeze và ngoại lệ được phép.
- Cách xử lý delete/tombstone và late-arriving changes.
- Cách xử lý open transactions và payment pending.
- Mức sai lệch chấp nhận được và ai có quyền chấp thuận.
- Điều kiện chạy lại snapshot hoặc rollback migration.

Mỗi quyết định có ID, ngày, phạm vi, phương án, lý do, bằng chứng, người đề xuất/phê duyệt và điều kiện xem xét lại.

## 20. Ví dụ thực hành: baseline và hai lần delta

### 20.1. Bối cảnh và giả định

Doanh nghiệp chuyển danh mục customer từ hệ cũ sang ERP mới. Dữ liệu được quản lý theo một pháp nhân và một phạm vi danh mục trong ví dụ. Các giả định:

- Snapshot S-001 được chụp lúc **18:00 ngày 10/12/2026** theo múi giờ **UTC+07:00**.
- Snapshot có **1.000 customer đang hiệu lực**.
- CDC position tại ranh giới snapshot là **LSN 880000**; chỉ các thay đổi sau vị trí này thuộc delta.
- Mỗi customer có source key ổn định.
- Các insert/delete trong từng batch dưới đây là các khóa khác nhau; không có cùng bản ghi vừa insert vừa delete trong cùng tập đếm.
- Update không làm thay đổi số lượng bản ghi đang hiệu lực.
- Delete được truyền bằng tombstone; không xóa vật lý target nếu chính sách yêu cầu lưu lịch sử.

### 20.2. Delta batch 1

Từ LSN 880001 đến 882500:

| Loại thay đổi | Số bản ghi | Xử lý |
| --- | ---: | --- |
| Insert | 40 | Tạo customer mới sau validate/mapping |
| Update | 25 | Cập nhật thuộc tính được nguồn sở hữu |
| Delete/tombstone | 5 | Chuyển inactive theo chính sách |
| **Tổng change event** | **70** |  |

Số customer đang hiệu lực sau batch 1:

\[
1.000+40-5=\mathbf{1.035}
\]

25 update làm thay đổi nội dung, không làm thay đổi số lượng customer đang hiệu lực.

### 20.3. Delta batch 2

Từ LSN 882501 đến 883200:

| Loại thay đổi | Số bản ghi | Xử lý |
| --- | ---: | --- |
| Insert | 12 | Tạo mới |
| Update | 8 | Cập nhật theo version nguồn |
| Delete/tombstone | 2 | Inactive theo chính sách |
| **Tổng change event** | **22** |  |

Số customer đang hiệu lực sau batch 2:

\[
1.035+12-2=\mathbf{1.045}
\]

Tổng cộng từ baseline đến sau batch 2 có 52 insert, 33 update và 7 delete event. Nếu các tập insert/delete thỏa giả định không giao nhau nêu trên, số customer active cuối là:

\[
1.000+52-7=\mathbf{1.045}
\]

### 20.4. Kiểm tra watermark và xử lý lỗi

Giả sử batch 2 được apply thành công nhưng job chết trước khi ghi checkpoint. Khi chạy lại:

1. Job đọc lại phạm vi LSN 882501–883200.
2. Event ID/source version được đối chiếu với inbox/checkpoint ở target.
3. 12 insert đã tồn tại được nhận diện là đã xử lý, không tạo customer trùng.
4. 8 update chỉ áp dụng nếu source version mới hơn target version.
5. 2 tombstone đã áp dụng không tạo tác động lặp.
6. Sau đối soát, checkpoint được xác nhận ở LSN 883200.

Nếu một event có cùng ID nhưng payload khác, đưa vào exception thay vì ghi đè. Nếu CDC log đã hết retention trước khi khôi phục, không tự nhảy watermark; cần recovery plan, có thể phải tạo snapshot mới và đối soát lại.

### 20.5. Đối soát cuối

- Source snapshot + insert - delete = số customer active ở target.
- Update được kiểm tra theo source key và version.
- Không còn event trong khoảng LSN đã chọn chưa được apply hoặc có exception owner.
- Tombstone được phản ánh đúng trạng thái inactive.
- Customer đã được ERP sở hữu sau cutover không bị legacy delta ghi đè.
- Báo cáo số lượng theo trạng thái, pháp nhân và batch khớp.

Đây là ví dụ dữ liệu master. Đối soát tài chính, tồn kho và giao dịch mở phải có control totals và quy tắc riêng; không dùng phép đếm customer thay cho đối soát sổ cái.

## 21. Bài tập độc lập: final delta và thay đổi khẩn cấp

**Bối cảnh:** Một doanh nghiệp đang chuyển supplier master và PO còn mở sang ERP. Snapshot baseline đã được nạp và đối soát. Trong ngày cuối trước cutover:

- Delta batch D-04 đã lấy các thay đổi đến watermark W-9000.
- Sau D-04, người dùng được phê duyệt tạo mới 3 supplier và sửa 2 supplier do thay đổi tài khoản ngân hàng.
- Có 1 PO đã phát hành được sửa ngày giao và 1 PO khác bị hủy.
- Một batch nhận hàng đã gửi sang ERP nhưng chưa có ACK cuối.
- Freeze notice quy định mọi thay đổi master phải qua emergency change; giao dịch thường ngày ở các kho chưa cutover vẫn tiếp tục.
- ERP dự kiến mở cho phạm vi đã chuyển lúc 06:00 ngày hôm sau.

**Nhiệm vụ:**

1. Phân loại các thay đổi phát sinh sau W-9000 thành master, transaction, cancellation và in-flight integration.
2. Nêu dữ liệu/bằng chứng phải có cho 5 thay đổi supplier.
3. Đề xuất cách thu nhận PO sửa/hủy mà không làm mất lịch sử phiên bản.
4. Nêu cách xác minh batch nhận hàng chưa có ACK trước khi retry.
5. Xác định điều kiện để chạy final delta và các điều kiện có thể khiến go-live phải hoãn.
6. Lập báo cáo đối soát cần có trước khi chuyển quyền ghi.

### 21.1. Gợi ý tự đối chiếu

**Phân loại:**

- 3 supplier mới và 2 supplier sửa tài khoản ngân hàng: master-data changes, phải có emergency change ID, before/after, owner và phê duyệt theo kiểm soát dữ liệu/tài chính.
- 1 PO sửa ngày giao: transaction update; cần PO ID, version trước/sau và xác định hệ thống nào còn sở hữu PO.
- 1 PO hủy: cancellation event/tombstone nghiệp vụ; không xóa lịch sử PO.
- Batch nhận hàng chưa có ACK cuối: unknown integration outcome; tra cứu theo event ID/GR ID/correlation ID ở ERP trước khi replay.

**Điều kiện final delta:**

1. Emergency changes có đủ phê duyệt và log.
2. Các thay đổi supplier/PO nằm trong phạm vi và được đưa vào delta sau W-9000.
3. PO update/cancel được xử lý theo đúng version và trạng thái.
4. GR pending được xác minh; không phát lại khi chưa biết ERP đã xử lý hay chưa.
5. Source freeze có hiệu lực và không còn thay đổi ngoài kiểm soát chưa được ghi nhận.
6. Delta load, mapping và reconciliation đạt; ngoại lệ có owner và phê duyệt.
7. Process owner, Data owner, Finance và cấp go/no-go ký xác nhận.

**Có thể hoãn go-live** nếu không xác định được trạng thái GR, supplier bank change chưa phê duyệt, PO bị sửa nhưng target không thể xác định version, source tiếp tục thay đổi ngoài kiểm soát hoặc số liệu đối soát trọng yếu chưa đạt.

**Báo cáo trước mở:** supplier insert/update và bank detail change; PO open/update/cancel; GR sent/pending/processed/rejected; batch/watermark coverage; duplicate/missing key; AP/AR/open balance nếu liên quan; exception aging và sign-off theo owner.

## 22. Kiểm thử delta, freeze và cutover

### 22.1. Bộ test case mẫu

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **MIG-D01** | Tạo baseline snapshot và lưu source position | Snapshot ID, phạm vi, count và watermark có thể truy vết |
| **MIG-D02** | Insert sau snapshot | Bản ghi được nạp đúng một lần |
| **MIG-D03** | Update nhiều lần cùng khóa | Target nhận trạng thái/version mới nhất theo thứ tự |
| **MIG-D04** | Hard delete/soft delete | Delete được phát hiện qua cơ chế đã chọn và xử lý đúng policy |
| **MIG-D05** | Nhiều bản ghi cùng timestamp | Composite watermark/CDC không bỏ sót bản ghi |
| **MIG-D06** | Thay đổi đến muộn | Overlap/late delta phát hiện và không ghi đè dữ liệu mới hơn |
| **MIG-D07** | Job lỗi sau apply nhưng trước checkpoint | Rerun không tạo duplicate hoặc bỏ sót |
| **MIG-D08** | Event cùng ID nhưng payload khác | Conflict được ghi nhận, không ghi đè |
| **MIG-D09** | CDC log hết retention | Quy trình recovery được kích hoạt, không tự nhảy watermark |
| **MIG-D10** | Emergency master-data change trong freeze | Có approval/audit và được đưa vào delta |
| **MIG-D11** | User không có quyền sửa dữ liệu nguồn | Bị từ chối và audit được lưu |
| **MIG-D12** | Giao dịch in-flight tại cutoff | Được phân loại và xử lý theo runbook |
| **MIG-D13** | Final delta sau source freeze | Không còn thay đổi ngoài phạm vi chưa được giải quyết |
| **MIG-D14** | Đối soát sau batch | Count, key, status, value và control total đạt tiêu chí |
| **MIG-D15** | Thay đổi sau final extraction | Go/no-go dừng hoặc final delta bổ sung theo phê duyệt |

### 22.2. Rehearsal nhiều vòng

Một kế hoạch migration thường cần:

- **Mock 1:** Kiểm tra khả năng extract, mapping, lỗi dữ liệu và thời gian chạy.
- **Mock 2:** Chạy baseline + nhiều delta, xử lý delete, late change, replay và đối soát.
- **Mock 3:** Diễn tập gần giống production gồm freeze, final delta, in-flight transactions, go/no-go và recovery.

Không chỉ đo tổng thời gian job. Cần đo thời gian chờ phê duyệt, xử lý exception, đối soát, quyết định và mở quyền vận hành.

## 23. Chỉ số theo dõi migration

| Metric | Ý nghĩa | Hành động khi bất thường |
| --- | --- | --- |
| Delta lag | Khoảng cách từ source position/time đến applied position | Kiểm tra throughput, connector, backlog |
| Watermark age | Tuổi watermark cuối đã apply/reconcile | Cảnh báo khi quá SLA |
| Extract/apply throughput | Tốc độ lấy và nạp thay đổi | Điều chỉnh batch/concurrency theo giới hạn |
| Insert/update/delete count | Cơ cấu thay đổi mỗi batch | Phát hiện spike hoặc thiếu delete |
| Duplicate/rejected count | Trùng và bản ghi bị từ chối | Điều tra idempotency, mapping và quality |
| Late-arriving changes | Thay đổi đến sau watermark dự kiến | Điều chỉnh overlap/CDC recovery |
| Reconciliation mismatch | Sai lệch giữa source/staging/target | Tạo exception và owner |
| Freeze violations | Thay đổi không có change ID/phê duyệt | Escalate, đánh giá lại cutoff |
| Open transactions | Giao dịch chưa hoàn tất tại cutoff | Xác minh owner và phương án chuyển |
| Final delta duration | Thời gian hoàn tất lần delta cuối | Đánh giá cửa sổ dừng và readiness |

Metric phải có định nghĩa, đơn vị, nguồn, khoảng đo, ngưỡng và người nhận cảnh báo. Ví dụ delta lag tính theo commit position có thể không quy đổi trực tiếp thành phút nếu nguồn không cung cấp tốc độ commit ổn định.

## 24. Vai trò và trách nhiệm vận hành

| Vai trò | Trách nhiệm |
| --- | --- |
| **Migration lead** | Điều phối strategy, batch, checkpoint, rehearsal và cutover |
| **Source system owner** | Cung cấp nguồn, quyền, log thay đổi, lịch freeze và xác nhận trạng thái |
| **Data owner** | Xác nhận định nghĩa, mapping, chất lượng và ngoại lệ dữ liệu |
| **Process owner** | Xác nhận cutoff nghiệp vụ, giao dịch mở và quy trình tiếp tục |
| **Finance/Controller** | Đối soát GL/AP/AR, tồn kho có ảnh hưởng tài chính và số dư |
| **IT/Integration** | CDC/ETL, watermark, retry, monitoring, security và recovery |
| **Security/IAM** | Quyền nguồn/đích, audit, tài khoản dịch vụ và thu hồi quyền |
| **Đối tác ERP** | Hỗ trợ công cụ, interface, mapping, defect và runbook theo SOW |
| **QA/Test lead** | Quản lý test, evidence, defect và sign-off |
| **PM/PMO** | Lịch, phụ thuộc, RAID, freeze communication và go/no-go |
| **Sponsor/Steering** | Quyết định ngoại lệ hoặc chấp nhận rủi ro theo thẩm quyền |

## 25. Sai lầm thường gặp khi triển khai delta load

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ dựa vào updated_at | Bỏ sót delete, timestamp trùng hoặc cập nhật đến muộn | CDC/change log, composite watermark, overlap và reconciliation |
| Không ghi snapshot position | Không biết delta bắt đầu từ đâu | Snapshot ID và high watermark được lưu cùng nhau |
| Cập nhật watermark sau extract | Load lỗi nhưng lần sau bỏ qua dữ liệu | Tách extracted/applied/reconciled checkpoint |
| Không có tombstone | Bản ghi xóa ở nguồn vẫn tồn tại ở đích | CDC delete, soft delete hoặc deletion log |
| Retry bằng ID mới | Tạo trùng | Idempotency key và source change ID ổn định |
| Update không có version/order | Bản cũ ghi đè bản mới | Source sequence/version và conflict handling |
| Chỉ so tổng record count | Nội dung hoặc quan hệ vẫn sai | Đối soát key, field, status, value và reference |
| Freeze chỉ thông báo qua email | Thay đổi nguồn vẫn xảy ra ngoài kiểm soát | Change register, quyền, audit và emergency workflow |
| Không phân biệt business/technical cutoff | Giao dịch ranh giới bị thiếu hoặc ghi kép | Quy tắc theo từng loại event và timestamp |
| Bỏ qua giao dịch in-flight | PO, GR, payment hoặc invoice không tiếp tục được | Open transaction register và quyết định xử lý |
| Không lưu before/after | Không điều tra được ai thay đổi dữ liệu | Audit, change ID và evidence |
| Mở ERP khi final delta chưa reconcile | Số liệu đầu ngày không đáng tin | Go/no-go theo tiêu chí và sign-off |
| Không có recovery khi CDC log hết retention | Watermark không còn khả năng tiếp tục | Recovery snapshot và đối soát lại |
| Cho legacy ghi sau khi ERP đã sở hữu dữ liệu | Hai nguồn chuẩn xung đột | Chuyển ownership, thu hồi quyền và routing |

## 26. Checklist phê duyệt delta load và source freeze

- [ ] Phạm vi dữ liệu, pháp nhân, hệ nguồn/đích và grain được xác định.
- [ ] Source key, business key, target key và cross-reference được quản lý.
- [ ] Baseline snapshot có ID, timestamp/timezone, scope, count và source watermark.
- [ ] Phương pháp delta/CDC được chọn dựa trên khả năng nguồn và được kiểm chứng.
- [ ] Watermark, checkpoint, extracted/applied/reconciled state được lưu riêng.
- [ ] Insert, update, delete/tombstone và late-arriving change có quy tắc.
- [ ] Thứ tự dữ liệu và dependency giữa master/transaction được kiểm soát.
- [ ] Delta pipeline có staging, validation, mapping, dedup, idempotent apply và replay.
- [ ] Business cutoff và technical cutoff được xác định theo từng loại giao dịch.
- [ ] Source freeze nêu rõ phạm vi, loại thay đổi, thời gian và người chịu trách nhiệm.
- [ ] Emergency change có ticket, before/after, approval, audit và cách đưa vào delta.
- [ ] Quyền user, service account, import job và direct admin được rà soát.
- [ ] Open transactions/in-flight events có danh sách và quyết định xử lý.
- [ ] Final delta có watermark cuối, manifest, batch status và reconciliation evidence.
- [ ] Đối soát bao gồm count, key, status, relationship, quantity/value và control totals.
- [ ] Exception có ID, owner, severity, due date, decision và evidence đóng.
- [ ] Rehearsal bao phủ rerun, timeout, duplicate, late update, delete và CDC recovery.
- [ ] Go/no-go có sign-off của process owner, data owner, Finance/Control, IT và cấp có thẩm quyền.
- [ ] Sau cutover, SoR và quyền ghi được chuyển; legacy không còn sửa dữ liệu ngoài phạm vi.
- [ ] Hypercare theo dõi delta lag, freeze violation, open transaction và reconciliation.

**Kết quả mong đợi:** Kế hoạch delta load tốt giúp doanh nghiệp biết dữ liệu nền được chụp ở đâu, thay đổi nào đã được thu nhận, nguồn được kiểm soát ra sao, giao dịch nào nằm ở ranh giới cutoff và bằng chứng nào chứng minh ERP đã nhận đủ dữ liệu. Khi snapshot, watermark, source freeze, final delta và reconciliation được quản trị cùng nhau, nhóm dự án có thể giảm thời gian dừng, ngăn thay đổi ngoài kiểm soát và chuyển sang ERP với trạng thái dữ liệu có thể truy vết.
