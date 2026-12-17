# Chủ sở hữu, lịch thực hiện và tiêu chí chấp nhận mỗi lần chuyển

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định chủ sở hữu nghiệp vụ, chủ sở hữu dữ liệu, nhóm kỹ thuật và người có quyền chấp nhận cho từng miền dữ liệu di chuyển.
2. Lập lịch migration theo các lần chuyển thử, diễn tập tổng thể, tải cuối và cutover; xác định đầu vào, phụ thuộc, thời lượng, người thực hiện và người phê duyệt.
3. Xây dựng runbook cho từng lần chuyển, từ trích xuất, làm sạch, biến đổi, nạp, đối soát đến xử lý ngoại lệ.
4. Viết tiêu chí chấp nhận đo được cho dữ liệu chủ, giao dịch mở, số dư đầu kỳ, tồn kho, tài liệu và tích hợp.
5. Tổ chức cổng go/no-go, xử lý sai lệch, quyết định chạy lại hoặc rollback và lưu bằng chứng ký nhận.
6. Theo dõi tiến độ, rủi ro, quyết định và trách nhiệm trong toàn bộ thời gian chuyển đổi ERP.

Bài thuộc chương **Kế hoạch di chuyển** của module **ERP_IMPLEMENTATION**. Triển khai ERP bao gồm khảo sát, chuẩn hóa dữ liệu, tích hợp, phân quyền, kiểm thử liên phòng ban, chuyển đổi và hỗ trợ vận hành. Di chuyển dữ liệu không phải một thao tác kỹ thuật diễn ra vào cuối dự án; đó là chuỗi lần chuyển có kế hoạch, có chủ sở hữu và có tiêu chí nghiệm thu. Mỗi lần tải thử giúp kiểm tra mapping và chất lượng; lần diễn tập tổng thể kiểm tra thời lượng, phụ thuộc và khả năng phối hợp; lần tải cuối đưa dữ liệu đã được phê duyệt vào hệ thống đích. Nếu không chỉ rõ ai chịu trách nhiệm và điều kiện nào được coi là đạt, nhóm dự án dễ hoàn tất một lệnh nạp dữ liệu nhưng chưa chứng minh được doanh nghiệp có thể vận hành.

## 1. Vì sao mỗi lần chuyển phải có owner, lịch và tiêu chí riêng?

Một dự án có thể chạy nhiều lần migration:

- **Initial load:** tải bộ dữ liệu ban đầu để cấu hình và kiểm thử.
- **Mock migration:** tải thử theo quy trình gần giống lần thật để phát hiện lỗi và đo thời gian.
- **Dress rehearsal:** diễn tập tổng thể theo lịch cutover, gồm cả các nhóm liên quan và quyết định go/no-go.
- **Final migration:** tải dữ liệu cuối cùng theo kế hoạch đã duyệt.
- **Delta migration:** chuyển phần thay đổi kể từ lần trích xuất trước hoặc từ thời điểm freeze.
- **Wave migration:** chuyển theo pháp nhân, địa điểm, phân hệ hoặc nhóm nghiệp vụ.

Mỗi lần chuyển có thể khác về nguồn, phạm vi, khối lượng, dữ liệu mới phát sinh, mapping, phiên bản chương trình và mục tiêu. Vì vậy, kết quả của mock lần trước không tự động chứng minh lần sau đã đạt. Cần có hồ sơ cho từng lần chạy để trả lời:

1. Lần này chuyển dữ liệu nào, từ nguồn nào, đến môi trường nào?
2. Ai sở hữu tính đúng của dữ liệu và ai thực hiện kỹ thuật?
3. Lịch chạy và các phụ thuộc đã được xác nhận chưa?
4. Đã nạp đủ, đúng và không trùng chưa?
5. Sai lệch nào còn tồn tại, ai chấp nhận và khi nào xử lý?
6. Có đủ điều kiện để chuyển sang bước tiếp theo hoặc mở giao dịch không?

**Hoàn tất job không đồng nghĩa hoàn tất migration.** Job có thể chạy thành công nhưng nạp thiếu bản ghi, sai quan hệ, lệch số dư hoặc dùng dữ liệu chưa được owner xác nhận.

## 2. Xác định phạm vi và chia miền dữ liệu

### 2.1. Lập danh mục các miền chuyển

Trước khi giao owner, lập danh mục phạm vi theo đối tượng và quy trình:

| Miền dữ liệu | Ví dụ | Chủ sở hữu nghiệp vụ thường gặp |
|---|---|---|
| Pháp nhân và tổ chức | Công ty, chi nhánh, đơn vị kinh doanh | Finance/Legal/Corporate operations |
| Khách hàng | Hồ sơ, địa chỉ, điều khoản, hạn mức | Sales/Customer data owner |
| Nhà cung cấp | Hồ sơ, điều khoản, thông tin thanh toán | Procurement/AP |
| Hàng hóa và dịch vụ | Mã hàng, đơn vị, nhóm, thuộc tính kho | Product owner/Supply chain |
| Kho và vị trí | Kho, bin, trạng thái, quy tắc tồn | Warehouse/Operations |
| Giá và điều kiện thương mại | Bảng giá, hợp đồng, chiết khấu | Sales/Pricing/Finance |
| Số dư tài chính | GL opening balance, AR, AP, tài sản | Finance/Chief Accountant |
| Tồn kho | Số lượng, giá trị, lô, serial | Inventory/Warehouse/Finance |
| Giao dịch mở | PO, SO, đơn giao dở, hóa đơn chưa thu | Process owner từng phân hệ |
| Nhân sự và quyền | Nhân viên, cơ cấu, role mapping | HR/IAM/Security |
| Tệp và chứng từ | Hợp đồng, chứng từ đính kèm, scan | Owner nghiệp vụ và Records management |
| Dữ liệu tham chiếu | Tiền tệ, quốc gia, đơn vị tính, mã thuế | Owner của từng danh mục |

Không phải mọi dự án đều chuyển toàn bộ lịch sử. Với mỗi miền, quyết định rõ:

- Chuyển toàn bộ, chỉ chuyển dữ liệu đang hoạt động, số dư/mở đầu kỳ hay một khoảng lịch sử?
- Giữ giao dịch lịch sử trong ERP mới hay lưu ở kho tra cứu cũ?
- Dữ liệu nào phải có để tiếp tục quy trình ngày đầu?
- Dữ liệu nào có thể nạp sau go-live mà không ảnh hưởng kiểm soát?
- Dữ liệu nào không được chuyển vì hết mục đích, sai chất lượng hoặc không có cơ sở sử dụng?

### 2.2. Chia phạm vi thành các nhóm có thể nghiệm thu

Một miền lớn nên được chia thành các gói chuyển có ranh giới rõ. Ví dụ, customer master có thể chia theo pháp nhân hoặc khu vực; giao dịch mở có thể chia theo đơn mua, đơn bán và công nợ. Mỗi gói cần mã riêng, ví dụ:

- MIG-CUS-01: khách hàng pháp nhân A.
- MIG-ITEM-01: hàng hóa dùng chung.
- MIG-INV-01: tồn kho kho miền Bắc.
- MIG-AR-01: công nợ phải thu mở tại ngày chốt.
- MIG-GL-01: số dư sổ cái đầu kỳ.

Mã minh họa chỉ giúp theo dõi. Quy tắc thực tế cần thống nhất trong dự án để tránh hai nhóm dùng cùng một ID cho hai phạm vi khác nhau.

### 2.3. Lập bản đồ phụ thuộc

Thứ tự chuyển thường phụ thuộc vào khóa tham chiếu và quy trình:

1. Pháp nhân, đơn vị tổ chức và danh mục tham chiếu.
2. Khách hàng, nhà cung cấp, hàng hóa, đơn vị tính, kho.
3. Giá, điều khoản, cấu hình liên quan và mapping mã.
4. Tồn kho, tài sản và số dư tài chính.
5. Giao dịch mở như PO, SO, hóa đơn chưa thanh toán, lệnh giao dở.
6. Tệp, liên kết chứng từ và dữ liệu lịch sử được chọn.

Đây là thứ tự gợi ý, không phải trình tự bắt buộc cho mọi sản phẩm. Ví dụ, một số hệ thống cần nạp cấu hình tài chính trước master data; một số cần tải số dư tồn kho sau khi hoàn thành lô/serial. Phải dựa trên mô hình đích và dependency thực tế.

### 2.4. Chọn chiến lược chuyển

| Chiến lược | Cách thực hiện | Khi phù hợp | Rủi ro cần kiểm soát |
|---|---|---|---|
| **Big bang** | Chuyển các miền trong một cửa sổ và chuyển toàn tổ chức cùng thời điểm | Quy trình liên kết chặt, có thể khóa nguồn trong một cửa sổ | Cửa sổ dài, nhiều phụ thuộc và tác động rộng nếu lỗi |
| **Phased by module** | Chuyển theo phân hệ | Các phân hệ có thể vận hành độc lập có kiểm soát | Tích hợp tạm thời giữa hệ cũ và mới phức tạp |
| **Phased by entity/site** | Chuyển theo pháp nhân hoặc địa điểm | Tập đoàn nhiều đơn vị, có thể cô lập vận hành | Dữ liệu dùng chung, báo cáo hợp nhất và giao dịch liên công ty |
| **Parallel operation** | Chạy hai hệ thống trong thời gian giới hạn để so sánh/đối chiếu | Cần xác minh kết quả hoặc giảm rủi ro chuyển đổi | Ghi nhận hai nơi, lệch số liệu, tăng tải và cần quy tắc system of record |
| **Hybrid** | Kết hợp nhiều chiến lược | Dự án có miền dữ liệu và mức rủi ro khác nhau | Cần quản lý ranh giới, thời điểm và owner rất rõ |

Không chọn chiến lược chỉ theo tốc độ nạp. Cần đánh giá tính liên kết của dữ liệu, năng lực đội dự án, thời gian downtime, yêu cầu báo cáo hợp nhất, khả năng quay lại và mức chấp nhận rủi ro của sponsor.

## 3. Chủ sở hữu và trách nhiệm cho mỗi lần chuyển

### 3.1. Phân biệt owner, executor và approver

- **Data/Business Owner:** chịu trách nhiệm cuối cùng về ý nghĩa, phạm vi và tính đúng nghiệp vụ của miền dữ liệu; quyết định ngoại lệ trong thẩm quyền.
- **Migration Lead:** điều phối lịch, phạm vi, dependency, runbook, trạng thái và các nhóm.
- **Source System Owner:** xác nhận dữ liệu trích xuất từ hệ thống nguồn, thời điểm chốt và các giới hạn.
- **Target System Owner:** xác nhận cấu trúc đích, mapping, validation và khả năng tiếp nhận.
- **Data Steward/SME:** rà soát chất lượng, làm sạch, xử lý ngoại lệ và hỗ trợ đối soát.
- **ETL/Data Engineer/DBA:** trích xuất, biến đổi, nạp, log, hiệu năng và khôi phục kỹ thuật.
- **Process Owner/Key User:** xác nhận quy trình sau nạp chạy đúng trên dữ liệu đã chuyển.
- **Finance Controller:** xác nhận số dư, tồn kho, AR/AP, GL và đối soát tài chính.
- **Security/IAM:** xác nhận quyền, dữ liệu nhạy cảm, tài khoản dịch vụ và audit.
- **Cutover Manager/PM:** điều phối cửa sổ, theo dõi quyết định go/no-go và truyền thông.

Người chạy job không mặc nhiên có quyền chấp nhận dữ liệu. Owner nghiệp vụ phải xác nhận kết quả theo tiêu chí đã thống nhất; kỹ thuật cung cấp bằng chứng và giải thích sai lệch.

### 3.2. Ma trận RACI mẫu

RACI là cách làm rõ ai thực hiện (R), ai chịu trách nhiệm cuối cùng/phê duyệt (A), ai được tham vấn (C) và ai được thông báo (I). Mỗi đầu việc chỉ nên có một A rõ ràng.

| Công việc | Data Owner | Migration Lead | ETL/DBA | Steward/SME | Process Owner/Finance | Security |
|---|---|---|---|---|---|---|
| Chốt phạm vi và mục đích | A | R | C | C | C | C |
| Xác nhận nguồn và snapshot | A | C | R | C | I | C |
| Duyệt mapping nghiệp vụ | A | C | C | R | C | I |
| Làm sạch và xử lý ngoại lệ | A | C | C | R | C | I |
| Chạy extract/transform/load | I | A | R | C | I | C |
| Đối soát kỹ thuật | C | A | R | R | C | I |
| Đối soát nghiệp vụ/tài chính | C | C | C | R | A | I |
| Xác nhận quyền và bảo mật | C | C | R | I | I | A |
| Ký nghiệm thu miền dữ liệu | A | R | C | C | C | C |
| Quyết định go/no-go toàn cutover | C | R | C | I | C | C |

Ma trận này chỉ là mẫu. Dự án phải thay bằng chức danh/người thật, chỉ định người thay thế, xác định người phê duyệt từng miền và phân biệt ký nghiệm thu dữ liệu với quyết định go/no-go toàn hệ thống.

### 3.3. Owner phải xác nhận điều gì?

Data Owner hoặc người được ủy quyền cần xác nhận bằng văn bản:

- Phạm vi và thời điểm dữ liệu được lấy.
- Định nghĩa dữ liệu và mapping quan trọng.
- Các quy tắc làm sạch/loại bỏ đã áp dụng.
- Các ngoại lệ còn lại và mức ảnh hưởng.
- Kết quả đối soát và ngưỡng sai lệch được chấp nhận.
- Dữ liệu đã sẵn sàng cho quy trình đích.
- Điều kiện sử dụng và kế hoạch xử lý sau cutover.

Không nên ký “đã kiểm tra” chung chung. Chữ ký phải gắn với mã lần chuyển, miền dữ liệu, phiên bản mapping, báo cáo đối soát và danh sách ngoại lệ.

## 4. Lập lịch migration

### 4.1. Lịch phải thể hiện cả phụ thuộc và người chịu trách nhiệm

Một dòng lịch migration nên có:

| Trường lịch | Nội dung |
|---|---|
| Migration ID | Mã lần chuyển hoặc gói dữ liệu |
| Môi trường | DEV/TEST/UAT/Pre-prod/Production |
| Miền/phạm vi | Đối tượng, pháp nhân, kho, kỳ hoặc loại giao dịch |
| Loại lần chạy | Initial, Mock 1, Mock 2, Dress rehearsal, Final, Delta |
| Ngày/giờ bắt đầu và kết thúc | Theo múi giờ thống nhất, có thời lượng dự phòng |
| Freeze window | Khi nào ngừng thay đổi dữ liệu nguồn hoặc kiểm soát delta |
| Tiền điều kiện | Mapping, master data, quyền, môi trường, script, backup |
| Phụ thuộc | Job hoặc miền nào phải hoàn thành trước |
| Executor | Người/nhóm chạy |
| Owner/Approver | Người xác nhận kết quả |
| Tiêu chí hoàn tất | Điều kiện định lượng và bằng chứng |
| Dự phòng | Buffer, phương án chạy lại, cửa sổ rollback |
| Trạng thái | Planned, Ready, Running, Reconcile, Accepted, Failed |

Lịch không chỉ ghi “ETL chạy 2 giờ”. Cần bao gồm thời gian trích xuất, biến đổi, nạp, kiểm tra, đối soát, xử lý ngoại lệ, ký nhận và quyết định chuyển bước. Nếu owner chỉ rảnh sau khi job chạy xong một ngày, lịch phải phản ánh khoảng chờ đó.

### 4.2. Lịch mẫu theo mốc tương đối

Ví dụ một dự án có cutover cuối tuần tại mốc **T0**:

| Mốc | Hoạt động | Owner chính | Kết quả bắt buộc |
|---|---|---|---|
| T-10 đến T-8 tuần | Chốt phạm vi, owner, nguồn, chiến lược và tiêu chí | Migration Lead + Data Owners | Migration inventory, RACI, acceptance matrix |
| T-8 đến T-6 tuần | Profiling, mapping, làm sạch vòng đầu | Data Stewards + ETL | Data quality report, mapping được duyệt |
| T-6 tuần | Initial/mock load | ETL/DBA | Log nạp, lỗi và đối soát sơ bộ |
| T-5 đến T-4 tuần | Sửa mapping, chuẩn hóa, xử lý lỗi | Owner + Steward + ETL | Defect list giảm, mapping phiên bản mới |
| T-4 tuần | Mock migration 2 | Migration Lead | Đo thời lượng, reconciliation và sign-off theo miền |
| T-3 đến T-2 tuần | UAT, kiểm thử quy trình và delta | Process Owners + QA | UAT pass, lỗi nghiêm trọng đã đóng |
| T-1 tuần | Dress rehearsal toàn bộ cutover | Cutover Manager | Runbook đã đo thời gian, người trực và quyết định go/no-go mô phỏng |
| T-2 ngày đến T-1 ngày | Freeze, backup, chốt dữ liệu cuối và chuẩn bị | Source Owners + IT | Snapshot, delta manifest, xác nhận sẵn sàng |
| T0 | Final load, đối soát, smoke test và go/no-go | Cutover Manager + Owners | Sign-off, quyết định mở hệ thống |
| T+1 đến T+10 ngày | Hypercare và xử lý tồn đọng | Operations + Data Owners | Issue log, reconciliation cuối và bàn giao |

Mốc trên là khung tham khảo, không phải thời lượng cố định. Thời gian thực tế phụ thuộc khối lượng dữ liệu, số pháp nhân, cửa sổ downtime, chất lượng nguồn, khả năng chạy song song và quy trình phê duyệt.

### 4.3. Lập lịch theo nhiều lần chuyển

Mỗi lần chuyển cần có mục tiêu riêng:

| Lần chuyển | Mục tiêu | Phạm vi thường gặp | Quyết định sau lần chạy |
|---|---|---|---|
| **Mock 1** | Kiểm chứng mapping và phát hiện vấn đề dữ liệu | Dữ liệu mẫu hoặc phần lớn miền dữ liệu | Chấp nhận mapping sơ bộ hay mở defect |
| **Mock 2** | Kiểm chứng chất lượng và hiệu năng sau sửa | Phạm vi gần đầy đủ | Xác nhận tiêu chí và thời lượng |
| **Dress rehearsal** | Kiểm tra toàn bộ trình tự, người trực và quyết định | Full scope, gần giống final | Go/no-go mô phỏng; cập nhật runbook |
| **Final migration** | Chuyển dữ liệu đã chốt vào production | Phạm vi go-live được phê duyệt | Ký nghiệm thu từng miền và mở hệ thống |
| **Delta load** | Chuyển thay đổi phát sinh sau snapshot | Bản ghi/thay đổi theo watermark hoặc log | Đối soát phần tăng/giảm và xác nhận không trùng |

Không dùng cùng một acceptance checklist nhưng bỏ qua mục tiêu của từng lần chạy. Mock 1 có thể cho phép lỗi mapping được ghi nhận để sửa; final migration không được mở giao dịch khi còn lỗi trọng yếu chưa được xử lý hoặc chấp nhận hợp lệ.

### 4.4. Quản lý thời gian và đường găng

Các yếu tố thường tạo đường găng:

- Owner chưa duyệt mapping hoặc dữ liệu nguồn chưa chốt.
- Mã tham chiếu/master chưa được tạo trước giao dịch.
- Job nạp chậm hơn cửa sổ cutover.
- Đối soát tài chính cần nhiều vòng hoặc chờ chứng từ.
- Phụ thuộc tích hợp, quyền và endpoint chưa sẵn sàng.
- Người ký nghiệm thu không có mặt trong cửa sổ.

Phải lập buffer cho xử lý lỗi và ký nhận, không chỉ cho thời gian ETL. Khi một phụ thuộc trễ, đánh giá tác động đến miền sau và mốc go/no-go; không âm thầm dồn thời gian kiểm thử vào cuối.

## 5. Quy trình chuẩn cho mỗi lần chuyển

### Bước 1 — Tạo migration run record

Gán ID duy nhất, ví dụ MIG-RUN-2026-03. Ghi loại lần chạy, môi trường, nguồn, snapshot, phạm vi, phiên bản mapping/script, owner, executor và lịch. Không tái sử dụng ID của một lần chạy khác.

### Bước 2 — Xác nhận đầu vào và điều kiện sẵn sàng

Trước khi chạy:

- Mapping và quy tắc biến đổi được duyệt.
- Dữ liệu nguồn đã được freeze hoặc có watermark/delta strategy.
- Môi trường đích, dung lượng, quyền và kết nối sẵn sàng.
- Script/job đúng phiên bản, đã được kiểm thử và có log.
- Backup/snapshot và phương án khôi phục đã được xác nhận.
- Các miền phụ thuộc đã hoàn thành hoặc có quyết định cho phép chạy song song.
- Owner và người đối soát có lịch tham gia.

Nếu thiếu một tiền điều kiện trọng yếu, đánh dấu **Not Ready** và không bắt đầu job.

### Bước 3 — Extract và lập manifest

Ghi nhận:

- Nguồn, thời điểm trích xuất, timezone và watermark.
- Số bản ghi, số tệp, kích thước và checksum nếu áp dụng.
- Bộ lọc, phạm vi pháp nhân, trạng thái và khoảng thời gian.
- Các bản ghi bị loại và lý do.
- Mã snapshot, mã batch và quyền truy cập vùng lưu.

Manifest cho phép biết chính xác bộ dữ liệu nào đã được xử lý. Không chỉ lưu tên file hoặc thời gian chạy chung chung.

### Bước 4 — Transform và validate

Chạy chuẩn hóa, mapping mã, chuyển đơn vị/tiền tệ, làm sạch, xử lý null và kiểm tra quy tắc. Lưu phiên bản chương trình, số bản ghi đầu vào/đầu ra, lỗi, cảnh báo và ngoại lệ. Các thay đổi quy tắc giữa hai lần chạy phải có version và impact assessment.

### Bước 5 — Load theo dependency

Nạp dữ liệu theo thứ tự đã duyệt. Dùng batch ID, khóa chống trùng và cơ chế restart an toàn. Nếu job dừng giữa chừng, xác định rõ batch nào đã commit; không chạy lại toàn bộ theo cách có thể tạo bản ghi hoặc số dư trùng.

### Bước 6 — Đối soát kỹ thuật và nghiệp vụ

Đối soát số bản ghi, khóa, quan hệ, số lượng, tổng tiền, số dư, trạng thái và báo cáo. Kỹ thuật xác nhận job và integrity; steward/owner xác nhận ý nghĩa nghiệp vụ; finance xác nhận số dư và giá trị tài chính.

### Bước 7 — Xử lý exception và chạy lại

Mỗi exception cần mã, miền, bản ghi, mô tả, mức nghiêm trọng, owner, quyết định, thời hạn và bằng chứng. Khi sửa mapping/script hoặc dữ liệu nguồn, tạo phiên bản mới và chạy lại phạm vi ảnh hưởng. Không sửa trực tiếp dữ liệu đích mà không ghi dấu vết.

### Bước 8 — Ký nghiệm thu và đóng run

Owner xem báo cáo và exception register, xác nhận Pass/Conditional Pass/Fail theo chính sách. Lưu chữ ký hoặc phê duyệt điện tử, thời điểm, phiên bản dữ liệu và điều kiện còn mở. Chỉ sau đó migration lead mới cập nhật trạng thái lần chuyển.

## 6. Tiêu chí chấp nhận cho từng miền dữ liệu

### 6.1. Nguyên tắc viết acceptance criteria

Một tiêu chí tốt phải có:

- **Đối tượng đo:** bản ghi, số dư, số lượng, quan hệ, trường bắt buộc hay chức năng.
- **Phạm vi:** pháp nhân, kho, kỳ, loại giao dịch và trạng thái.
- **Ngưỡng:** 100%, bằng 0, hoặc sai lệch tối đa được owner duyệt.
- **Nguồn so sánh:** file nguồn đã freeze, sổ cái, báo cáo kiểm kê, hồ sơ chuẩn.
- **Phương pháp:** count, checksum, aggregate, sample, drill-down hoặc test nghiệp vụ.
- **Bằng chứng:** báo cáo, log, danh sách exception, biên bản ký nhận.
- **Người chấp nhận:** owner hoặc người có thẩm quyền.

Tránh các tiêu chí như “dữ liệu đúng”, “không có lỗi lớn” hoặc “đối soát cơ bản”. Cần định nghĩa thế nào là đúng, lỗi nào là trọng yếu và ai có quyền chấp nhận sai lệch.

### 6.2. Tiêu chí theo miền

| Miền | Tiêu chí kỹ thuật/chất lượng | Tiêu chí nghiệp vụ/đối soát |
|---|---|---|
| **Master data** | Mã duy nhất; trường bắt buộc đủ; không có khóa tham chiếu mồ côi ngoài exception được duyệt | Owner xác nhận mẫu bản ghi, phân nhóm, trạng thái và khả năng dùng trong quy trình |
| **Reference data** | Mã hợp lệ, không trùng, mapping đầy đủ | Quy tắc và ngày hiệu lực được process owner xác nhận |
| **Khách hàng/nhà cung cấp** | Số lượng nguồn–đích đối chiếu; mã ngoài map đúng; hồ sơ trùng được xử lý | Sales/Procurement/Finance xác nhận giao dịch có thể tiếp tục |
| **Tồn kho** | Mã hàng, kho, bin, lot/serial và đơn vị hợp lệ | Số lượng và giá trị đối chiếu với kiểm kê/sổ kho tại cùng thời điểm |
| **AR/AP** | Chứng từ mở, due date, currency, partner và số tiền được nạp | Tổng theo khách/nhà cung cấp và tuổi nợ đối chiếu với nguồn |
| **GL opening balance** | Tài khoản, pháp nhân, kỳ, tiền tệ và chiều Nợ/Có hợp lệ | Tổng Nợ = tổng Có; số dư từng tài khoản đối chiếu trial balance đã duyệt |
| **Tài sản cố định** | Mã tài sản, nguyên giá, khấu hao lũy kế, ngày bắt đầu và trạng thái hợp lệ | Tổng giá trị còn lại đối chiếu sổ tài sản và GL |
| **Giao dịch mở** | Trạng thái, số lượng còn lại, tham chiếu và ngày đúng | Quy trình tiếp tục từ đúng điểm dở dang, không tạo lại phần đã hoàn tất |
| **Tệp/chứng từ** | Số tệp, định dạng, checksum/liên kết và quyền truy cập đúng | Người dùng mở được chứng từ thuộc hồ sơ và không nhìn thấy tài liệu sai chủ thể |
| **Quyền người dùng** | Tài khoản/role mapping đủ, không có quyền dư ngoài phê duyệt | User kiểm thử đúng tác vụ; SoD và quyền nhạy cảm được xác nhận |

### 6.3. Ngưỡng phải được owner phê duyệt

Không có một tỷ lệ sai lệch dùng chung cho mọi miền. Có thể yêu cầu:

- 100% mã định danh trọng yếu duy nhất.
- 100% quan hệ tài chính trọng yếu hợp lệ.
- Tổng Nợ/Có bằng nhau và số dư tài chính khớp báo cáo nguồn đã duyệt.
- Tồn kho theo SKU/kho/lot/serial không lệch ngoài ngưỡng được finance và warehouse owner chấp nhận.
- Không có thiếu sót ở trường bắt buộc để vận hành ngày đầu.
- Lỗi định dạng không trọng yếu có thể được chấp nhận tạm thời nếu không ảnh hưởng giao dịch, có owner, hạn xử lý và workaround.

Nếu chấp nhận sai lệch, ghi rõ số lượng/giá trị, nguyên nhân, tác động, biện pháp kiểm soát tạm thời, người phê duyệt và hạn đóng. Không dùng một tỷ lệ tổng thể để che khuất lỗi ở một nhóm nhỏ nhưng trọng yếu.

## 7. Ví dụ đối soát và quyết định chấp nhận

### 7.1. Ví dụ số dư sổ cái

Giả sử file nguồn đã được Finance freeze có số dư đầu kỳ:

| Chỉ tiêu | Nguồn | ERP đích | Sai lệch |
|---|---:|---:|---:|
| Tổng Nợ | 8.420.000.000 | 8.420.000.000 | 0 |
| Tổng Có | 8.420.000.000 | 8.420.000.000 | 0 |
| Tổng số tài khoản có số dư | 145 | 145 | 0 |

Điều kiện chấp nhận: tổng Nợ bằng tổng Có ở cả nguồn và đích; từng tài khoản, pháp nhân và loại tiền đối chiếu đúng; các tài khoản có số dư bất thường được Finance xác minh; owner ký báo cáo đối soát theo phiên bản snapshot. Tổng bằng nhau là điều kiện cần nhưng chưa đủ nếu số dư bị chuyển nhầm tài khoản.

### 7.2. Ví dụ master data khách hàng

Giả sử nguồn có 12.500 hồ sơ trong phạm vi chuyển:

- 12.420 hồ sơ hợp lệ được nạp.
- 60 hồ sơ trùng được owner duyệt hợp nhất vào hồ sơ chuẩn.
- 20 hồ sơ thiếu thông tin bắt buộc được đưa vào exception list và chưa kích hoạt giao dịch.

Tổng phân loại: 12.420 + 60 + 20 = **12.500 hồ sơ**.

Không thể kết luận pass chỉ vì 12.420 hồ sơ đã được nạp. Owner phải xác nhận 60 hồ sơ trùng đã có mapping và không mất tham chiếu; 20 hồ sơ còn lại có quyết định rõ rằng chúng không cần cho go-live hoặc được xử lý trước khi phát sinh giao dịch. Nếu một trong 20 hồ sơ là khách hàng có đơn mở cần tiếp tục, đây là blocker cho phạm vi đó.

### 7.3. Phân loại kết quả

| Kết quả | Điều kiện | Hành động |
|---|---|---|
| **PASS** | Tất cả tiêu chí bắt buộc đạt; không còn exception trọng yếu chưa xử lý | Owner ký nghiệm thu; cho phép chuyển bước theo kế hoạch |
| **CONDITIONAL PASS** | Chỉ còn sai lệch không trọng yếu; có owner, workaround, hạn xử lý và phê duyệt | Ghi điều kiện, hạn và người theo dõi; không mở rộng phạm vi ngoài phê duyệt |
| **FAIL** | Sai lệch trọng yếu, thiếu bằng chứng, sai nguồn, mất quan hệ hoặc không đạt ngưỡng | Dừng, sửa dữ liệu/mapping/job và chạy lại |
| **NOT RUN / BLOCKED** | Chưa đủ đầu vào, môi trường hoặc người phê duyệt | Không ký nghiệm thu; xử lý tiền điều kiện |

Conditional Pass không được dùng để chấp nhận mất cân đối GL, sai tài khoản ngân hàng, sai pháp nhân, mất chứng từ trọng yếu hoặc lỗi có thể làm phát sinh giao dịch sai nếu chưa có quyết định kiểm soát đặc biệt của cấp có thẩm quyền.

## 8. Runbook và cổng go/no-go

### 8.1. Cấu trúc runbook

Runbook cho mỗi lần chuyển cần có:

1. Mã run, mục tiêu, phạm vi, môi trường và thời gian.
2. Danh sách owner, executor, approver và đầu mối liên lạc.
3. Tiền điều kiện, dependency và trạng thái freeze.
4. Snapshot/source manifest và phiên bản mapping/script.
5. Các bước chạy theo thứ tự, thời lượng dự kiến và lệnh/job ID.
6. Checkpoint sau từng batch và tiêu chí dừng.
7. Báo cáo đối soát, exception register và cách ký nhận.
8. Kế hoạch chạy lại, rollback hoặc forward fix.
9. Kế hoạch truyền thông, người trực và escalation.
10. Điều kiện đóng run và lưu trữ bằng chứng.

### 8.2. Cổng Ready-to-Run

Chỉ bắt đầu khi:

- Phạm vi, mapping và acceptance criteria được duyệt.
- Source snapshot/freeze/watermark đã xác nhận.
- Job và môi trường đã kiểm thử.
- Target capacity, quyền, secret và kết nối sẵn sàng.
- Backup và phương án khôi phục đã kiểm tra.
- Người thực hiện, owner và người ký nghiệm thu có mặt theo lịch.
- Runbook và phương án truyền thông đã được duyệt.

### 8.3. Cổng Accept-to-Next-Step

Sau khi chạy, chỉ chuyển bước khi:

- Job hoàn tất và log có thể truy vết.
- Số bản ghi đầu vào/đầu ra/loại trừ được giải thích đầy đủ.
- Các kiểm tra khóa, quan hệ, định dạng và dữ liệu nhạy cảm đạt.
- Đối soát nghiệp vụ/tài chính đạt tiêu chí.
- Exception có owner và quyết định.
- Owner đã ký PASS hoặc CONDITIONAL PASS đúng thẩm quyền.
- Migration Lead cập nhật trạng thái và lưu bằng chứng.

### 8.4. Go/no-go toàn cutover

Go/no-go là quyết định cấp dự án, dựa trên bằng chứng từ tất cả miền liên quan. Một số điều kiện **No-go** điển hình:

- Miền tài chính hoặc tồn kho trọng yếu chưa đối soát.
- Dữ liệu bắt buộc cho giao dịch ngày đầu chưa được nạp hoặc chưa được owner duyệt.
- Lỗi tích hợp/permission có thể gây ghi nhận sai hoặc rò rỉ dữ liệu.
- Thời gian chạy vượt cửa sổ và không còn đủ thời gian kiểm thử.
- Không có backup/restore hoặc rollback khả thi theo kế hoạch.
- Owner, người trực hoặc người có quyền quyết định không sẵn sàng.
- Có lỗi nghiêm trọng chưa có workaround được phê duyệt.

Không quyết định go chỉ vì job cuối cùng báo thành công hoặc vì đã đến giờ mở hệ thống.

## 9. Cutover, delta load và rollback

### 9.1. Freeze và delta

Nếu nguồn vẫn phát sinh giao dịch sau mock hoặc snapshot ban đầu, phải có cơ chế delta:

- Chọn thời điểm freeze hoặc watermark cuối.
- Ghi nhận giao dịch mới, cập nhật và hủy kể từ snapshot.
- Xác định khóa ổn định để nhận biết bản ghi đã chuyển.
- Nạp phần thay đổi theo thứ tự phụ thuộc.
- Đối soát số phát sinh, số hủy và trạng thái.
- Chặn bản tin cũ ghi đè bản mới; dùng batch ID, version và idempotency.

Không chỉ lấy các bản ghi mới tạo. Một khách hàng hoặc đơn hàng cũ có thể được cập nhật sau snapshot; delta cần bao gồm cả insert, update và delete/tombstone theo thiết kế.

### 9.2. Quyết định rollback

Trước cutover phải xác định:

- Điểm nào là thời điểm không thể quay lại dễ dàng (point of no return)?
- Có thể khôi phục database, cấu hình và file trong thời gian bao lâu?
- Giao dịch nào đã phát sinh ở ERP mới và cần đối soát/chuyển ngược nếu rollback?
- Hệ thống nguồn còn được giữ ở trạng thái nào?
- Ai có quyền ra lệnh rollback và ai thông báo?
- Khi nào nên rollback, khi nào forward fix an toàn hơn?

Rollback không chỉ là restore database. Nếu đã có đơn hàng, hóa đơn, thanh toán hoặc tích hợp gửi ra bên ngoài, phải có kế hoạch xử lý các giao dịch phát sinh sau cutover để không mất hoặc ghi nhận hai lần.

### 9.3. Trigger rollback/no-go

Ví dụ trigger cần được dự án định lượng:

- Sai lệch số dư GL vượt ngưỡng bằng 0 hoặc ngưỡng đã được Finance phê duyệt.
- Thiếu dữ liệu giao dịch trọng yếu khiến không thể giao/nhận hàng hoặc thu tiền.
- Không xác định được trạng thái commit của một batch và nguy cơ nạp trùng.
- Lỗi phân quyền cho phép người không có thẩm quyền xem/sửa dữ liệu trọng yếu.
- Hệ thống không thể hoàn thành quy trình ngày đầu trong cửa sổ vận hành.
- Không thể khôi phục hoặc đối soát trong thời gian downtime tối đa.

Nếu lỗi cục bộ có thể cô lập, dữ liệu có thể sửa bằng quy trình an toàn và owner chấp nhận, forward fix có thể phù hợp hơn. Quyết định phải dựa trên tác động và bằng chứng, không dựa trên áp lực thời gian.

## 10. Theo dõi tiến độ, rủi ro và truyền thông

### 10.1. Migration dashboard

Dashboard theo dõi tối thiểu:

- Tổng số migration package, số Ready/Running/Reconcile/Accepted/Failed.
- Tỷ lệ bản ghi được nạp và tỷ lệ exception theo miền.
- Số lượng/giá trị sai lệch đối soát.
- Thời gian thực tế so với thời lượng dự kiến.
- Các phụ thuộc quá hạn và owner chưa phản hồi.
- Số lỗi nghiêm trọng/cao/trung bình/thấp còn mở.
- Các quyết định Conditional Pass và hạn xử lý.
- Trạng thái backup, freeze, delta, sign-off và go/no-go.

Không chỉ dùng phần trăm hoàn thành. Một miền có thể đạt 99,9% bản ghi nhưng 0,1% còn lại là tài khoản ngân hàng hoặc khách hàng trọng yếu; cần hiển thị mức độ quan trọng.

### 10.2. Quản lý issue và escalation

Mỗi issue nên có:

| Trường | Nội dung |
|---|---|
| Issue ID | Mã duy nhất |
| Migration ID | Lần chuyển liên quan |
| Data domain | Miền dữ liệu |
| Severity | Mức ảnh hưởng và tiêu chí phân loại |
| Mô tả/sai lệch | Expected vs actual, số lượng/giá trị bị ảnh hưởng |
| Owner | Người quyết định nghiệp vụ |
| Executor | Nhóm sửa dữ liệu/script |
| Due date | Hạn xử lý trước checkpoint nào |
| Workaround | Có/không, phạm vi và người duyệt |
| Evidence | Log, file, query, report, ảnh hoặc biên bản |
| Decision | Fix/reload/accept/rollback và người phê duyệt |

Escalate khi issue ảnh hưởng dữ liệu tài chính, quyền truy cập, pháp nhân, dữ liệu ngày đầu, thời gian cutover hoặc không có owner quyết định. Không để lỗi trôi trong nhóm chat mà không có mã và người chịu trách nhiệm.

## 11. Mẫu hồ sơ cho từng lần chuyển

### 11.1. Migration run sheet

| Trường | Ví dụ điền |
|---|---|
| Migration Run ID | MIG-RUN-2026-03 |
| Data package | MIG-AR-01 |
| Loại lần chạy | Mock 2 |
| Nguồn/snapshot | Legacy ERP, snapshot đã freeze, ghi timestamp và timezone |
| Đích | UAT-ERP |
| Phạm vi | Công nợ phải thu mở theo pháp nhân A tại ngày chốt |
| Mapping/script version | MAP-AR v1.4 / ETL-AR v2.1 |
| Executor | Data migration team |
| Data Owner | AR Manager |
| Approver | Finance Controller |
| Lịch | Ngày/giờ extract, load, reconcile và sign-off |
| Dependencies | Customer master, currency, payment terms, GL account |
| Acceptance criteria | Tổng AR, số chứng từ, tiền tệ, khách hàng, due date, không trùng |
| Kết quả | PASS / CONDITIONAL PASS / FAIL / BLOCKED |
| Bằng chứng | Manifest, load log, reconciliation, exception register, sign-off |

### 11.2. Biên bản nghiệm thu mỗi lần chuyển

Biên bản nên ghi:

- Migration ID và phiên bản dữ liệu/script.
- Phạm vi đã chạy và phạm vi không chạy.
- Kết quả từng tiêu chí, số nguồn, số đích, số loại trừ.
- Tổng giá trị/số dư nguồn và đích, sai lệch.
- Danh sách exception và quyết định.
- Rủi ro còn mở, workaround, owner và due date.
- Kết luận Pass/Conditional Pass/Fail.
- Tên, vai trò, thời điểm và chữ ký của người thực hiện, owner, approver.
- Điều kiện cho phép chạy lần tiếp theo hoặc mở hệ thống.

### 11.3. Checklist trước khi đóng một migration run

- [ ] Đúng migration ID, môi trường, snapshot và phạm vi đã duyệt.
- [ ] Đã dùng đúng phiên bản mapping, script và cấu hình.
- [ ] Số bản ghi/tệp nguồn, đích và loại trừ được giải thích.
- [ ] Không có khóa trùng/mồ côi trọng yếu chưa xử lý.
- [ ] Tổng số lượng, số dư và giá trị đã đối soát theo tiêu chí.
- [ ] Các test nghiệp vụ sau nạp đã chạy.
- [ ] Exception có owner, quyết định, hạn và bằng chứng.
- [ ] Owner và approver đã ký đúng thẩm quyền.
- [ ] Runbook, log, manifest và report được lưu ở vị trí dự án quy định.
- [ ] Quyết định cho bước tiếp theo được ghi nhận.

## 12. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ có một owner chung cho toàn bộ dữ liệu | Không ai chịu trách nhiệm về sai lệch của từng miền | Chỉ định owner theo domain và package |
| Lịch chỉ ghi thời gian ETL | Thiếu thời gian đối soát, xử lý lỗi và ký nhận | Lập lịch đầy đủ từ freeze đến sign-off |
| Dùng kết quả mock làm bằng chứng final | Dữ liệu và phiên bản final đã thay đổi | Acceptance riêng cho từng run |
| Tiêu chí chỉ ghi “dữ liệu chính xác” | Không đo được và dễ tranh luận khi nghiệm thu | Định nghĩa số lượng, giá trị, quan hệ, ngưỡng và bằng chứng |
| Kỹ thuật tự ký nghiệm thu nghiệp vụ | Không có xác nhận của người sở hữu quy trình | Tách executor khỏi owner/approver |
| Không quản lý dependency | Nạp giao dịch trước master/reference data | Dependency graph và cổng Ready-to-Run |
| Chạy lại toàn bộ job sau lỗi | Tạo trùng hoặc ghi đè dữ liệu đã commit | Batch ID, idempotency và restart checkpoint |
| Không có delta strategy | Bỏ sót giao dịch cập nhật sau snapshot | Watermark và delta insert/update/delete |
| Go-live vì áp lực lịch | Mở hệ thống khi lỗi trọng yếu còn tồn tại | Go/no-go theo tiêu chí và quyền quyết định |
| Rollback chỉ là restore database | Mất hoặc trùng giao dịch phát sinh sau cutover | Kế hoạch xử lý giao dịch, tích hợp và đối soát hai chiều |

## 13. Bài tập thực hành và tự đối chiếu

### Bài 1 — Phân công owner

Một lần chuyển gồm customer master, tồn kho và số dư GL. Đội ETL có thể chạy tất cả job, nhưng chưa chỉ định người ký nghiệm thu.

**Yêu cầu:** Đề xuất owner và approver cho từng miền; giải thích vì sao ETL không nên tự ký nghiệm thu nghiệp vụ.

**Tự đối chiếu:** Customer Data Owner/Sales xác nhận hồ sơ và mapping khách; Warehouse/Inventory Owner cùng Finance xác nhận số lượng và giá trị tồn; Finance Controller/Chief Accountant xác nhận GL opening balance. ETL là executor, cung cấp log và reconciliation; không thay thế người chịu trách nhiệm nghiệp vụ.

### Bài 2 — Lập lịch mock migration

Dự án có cutover tại T0. Customer master cần hoàn tất trước giao dịch mở; tồn kho phụ thuộc item master và warehouse; GL phụ thuộc chart of accounts và mapping tài khoản. Mock 2 cần hoàn tất trước dress rehearsal.

**Yêu cầu:** Sắp xếp thứ tự các gói và nêu tối thiểu ba dependency cần ghi trong lịch.

**Tự đối chiếu:** Hoàn tất chart of accounts/reference data và item/customer/warehouse master trước các gói phụ thuộc; nạp tồn kho sau item/warehouse; GL sau chart of accounts và mapping tài khoản. Mock 2 phải có thời gian đối soát và owner sign-off trước dress rehearsal, không chỉ kết thúc job.

### Bài 3 — Đánh giá kết quả master data

Nguồn có 12.500 khách hàng. Kết quả: 12.420 hồ sơ nạp thành công, 60 hồ sơ trùng đã đề xuất hợp nhất, 20 hồ sơ thiếu trường bắt buộc.

**Yêu cầu:** Có thể kết luận PASS không? Cần bằng chứng và quyết định nào?

**Tự đối chiếu:** Chưa thể kết luận chỉ từ số nạp thành công. Cần xác nhận 60 hồ sơ trùng đã có survivor/mapping và tham chiếu không mất; 20 hồ sơ thiếu trường được phân loại, owner quyết định có cần cho go-live hay không, có kế hoạch xử lý và không được tạo giao dịch nếu chưa đủ điều kiện. Tổng phân loại phải khớp 12.500.

### Bài 4 — Đối soát GL

Nguồn có tổng Nợ 8.420.000.000 đồng, tổng Có 8.420.000.000 đồng. ERP đích có tổng Nợ 8.420.000.000 đồng và tổng Có 8.419.500.000 đồng.

**Yêu cầu:** Tính sai lệch và xác định kết quả nghiệm thu.

**Tự đối chiếu:** Nguồn cân bằng. Đích lệch Nợ/Có **500.000 đồng** và không cân bằng. Đây là FAIL đối với tiêu chí GL; phải tìm nguyên nhân theo tài khoản, pháp nhân, loại tiền và batch, sửa và chạy lại/đối soát. Không được dùng tổng Nợ của nguồn khớp tổng Nợ đích để bỏ qua lệch tổng Có.

### Bài 5 — Delta và chạy lại sau timeout

Sau snapshot, một đơn hàng cũ được cập nhật địa chỉ giao và số lượng; đồng thời một đơn mới được tạo. Job delta bị timeout sau khi một phần batch đã commit.

**Yêu cầu:** Xác định dữ liệu cần chuyển và cách chạy lại không tạo trùng.

**Tự đối chiếu:** Delta cần có insert cho đơn mới và update cho đơn cũ, dùng khóa ổn định/version/watermark. Trước khi retry, tra trạng thái batch và checkpoint; dùng batch ID/idempotency để chỉ tiếp tục phần chưa commit hoặc upsert an toàn. Đối soát số lượng và trạng thái trước/sau; không chỉ trích bản ghi mới tạo.

## Ghi nhớ

Mỗi lần migration phải có **một phạm vi, một mã run, một lịch, một owner, một executor, tiêu chí đo được và bằng chứng nghiệm thu**. Owner nghiệp vụ xác nhận dữ liệu và ngoại lệ; nhóm kỹ thuật thực hiện và cung cấp log; Migration Lead điều phối phụ thuộc, thời gian và quyết định chuyển bước. Lịch cần bao gồm mock, dress rehearsal, freeze, delta, final load, đối soát và ký nhận. Chỉ chuyển tiếp khi đạt tiêu chí theo từng miền; mọi Conditional Pass phải có owner, workaround và hạn xử lý. Go/no-go và rollback phải được quyết định theo rủi ro và bằng chứng, không chỉ theo trạng thái job. **Một lần chuyển chỉ hoàn tất khi dữ liệu được nạp, đối soát, chấp nhận và có người chịu trách nhiệm.**
