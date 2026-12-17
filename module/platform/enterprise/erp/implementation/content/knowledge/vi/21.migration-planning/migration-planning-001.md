# Xác định dữ liệu cần chuyển và dữ liệu giữ ở kho lưu trữ

## 1. Mục tiêu: chuyển đúng dữ liệu, giữ đúng lịch sử

Trong dự án ERP, không phải toàn bộ dữ liệu của hệ thống cũ đều cần được nạp vào hệ thống mới. Một phần dữ liệu phải chuyển để doanh nghiệp tiếp tục vận hành và ghi nhận giao dịch; một phần cần giữ để tra cứu, kiểm toán, xử lý tranh chấp hoặc đáp ứng nghĩa vụ lưu trữ; một phần đã hết giá trị sử dụng có thể được loại bỏ theo chính sách được phê duyệt. Quyết định sai có thể làm hệ thống mới quá tải, tăng chi phí, kéo dài cutover hoặc làm mất bằng chứng lịch sử.

Bài học này thuộc module **ERP_IMPLEMENTATION**, tập trung vào việc xác định phạm vi dữ liệu chuyển đổi và dữ liệu giữ trong kho lưu trữ (archive). Nội dung gắn với lập kế hoạch migration, khảo sát hệ thống cũ, làm sạch dữ liệu, thiết kế hệ thống đích, đối soát, kiểm thử, cutover, nghiệm thu và hỗ trợ vận hành.

Sau bài học, người học có thể:

1. Phân loại dữ liệu theo mục đích sử dụng, trạng thái nghiệp vụ, mức độ quan trọng và yêu cầu lưu trữ.
2. Quyết định dữ liệu nào cần migrate vào ERP mới, dữ liệu nào chỉ cần archive, dữ liệu nào giữ tạm ở nguồn cũ và dữ liệu nào có thể retire/dispose.
3. Phân biệt dữ liệu chủ, giao dịch mở, số dư đầu kỳ, lịch sử giao dịch, chứng từ và log kiểm toán.
4. Xây dựng tiêu chí lựa chọn theo giá trị nghiệp vụ, pháp lý, rủi ro, chất lượng, chi phí và khả năng truy xuất.
5. Thiết kế kho archive có khả năng tìm kiếm, bảo mật, kiểm soát retention và legal hold.
6. Lập inventory, mapping, lineage, reconciliation, migration rehearsal và tiêu chí cutover.
7. Thiết kế mô hình vận hành để người dùng tra cứu lịch sử mà không làm sai sổ hoặc tạo giao dịch trùng.

**Đầu ra cần có** là data inventory, data classification, migration/archive decision matrix, retention schedule, archive design, mapping và lineage, số kiểm soát, kế hoạch đối soát, test cases, cutover runbook và quyết định phê duyệt phạm vi dữ liệu.

> Tên hệ thống, số lượng bản ghi, mốc thời gian, thời hạn lưu trữ và quy tắc trong bài là giả định học tập. Thời hạn lưu hồ sơ, quyền truy cập, chuyển dữ liệu xuyên biên giới, xóa dữ liệu và legal hold phải được pháp lý, tuân thủ, chủ dữ liệu và kế toán xác nhận theo quy định áp dụng.

## 2. Bốn quyết định cho mỗi nhóm dữ liệu

Với từng nhóm dữ liệu, dự án cần chọn một trong bốn hướng xử lý chính. Một đối tượng có thể được chia nhỏ theo trạng thái, kỳ hoặc mục đích; không nhất thiết cả bảng dữ liệu chỉ có một quyết định.

| Quyết định | Ý nghĩa | Ví dụ |
|---|---|---|
| **Migrate to target ERP** | Chuyển dữ liệu vào ERP mới để tiếp tục vận hành hoặc cần truy vấn trực tiếp trong quy trình hiện tại | Khách hàng đang hoạt động, NCC đang dùng, PO chưa đóng, tồn kho cutover, số dư GL |
| **Archive** | Chuyển sang kho lưu trữ có kiểm soát để tra cứu lịch sử, bằng chứng, báo cáo hoặc nghĩa vụ lưu giữ | Hóa đơn đã thanh toán, PO đã đóng, chứng từ cũ, audit log cần lưu |
| **Retain in legacy read-only** | Giữ hệ thống cũ ở chế độ chỉ đọc trong thời hạn chuyển tiếp hoặc khi chưa thể archive an toàn | Ứng dụng cũ có logic tra cứu đặc thù, chưa có bộ trích xuất đủ metadata |
| **Retire/dispose** | Ngừng sử dụng và xóa/ẩn danh theo chính sách sau khi hết mục đích và nghĩa vụ lưu | Bản sao tạm, dữ liệu thử, log hết hạn không thuộc legal hold |

Một số trường hợp cần quyết định trung gian:

- **Migrate subset:** chỉ chuyển bản ghi đang hoạt động hoặc trong khoảng thời gian xác định.
- **Summarize:** chuyển số dư/tổng hợp theo kỳ, archive chi tiết giao dịch.
- **Transform:** chuyển dữ liệu sang cấu trúc đích khác, giữ ID nguồn và lineage.
- **Reference/link:** ERP mới giữ tham chiếu tới chứng từ archive, không sao chép toàn bộ file.
- **Dual access:** người dùng tra cứu dữ liệu mới ở ERP và dữ liệu cũ qua archive portal trong thời gian chuyển tiếp.

### 2.1. Không nhầm archive với backup

**Backup** phục vụ khôi phục hệ thống/dữ liệu sau sự cố; thường giữ ảnh chụp ở một thời điểm và không tối ưu cho tìm kiếm hồ sơ nghiệp vụ theo khách hàng, hóa đơn hay hợp đồng. **Archive** phục vụ lưu giữ lâu dài có tổ chức, có metadata, chỉ mục, quyền truy cập, retention, legal hold và khả năng xuất bằng chứng.

Backup không tự động đáp ứng yêu cầu archive. Archive cũng không thay thế backup: kho archive vẫn cần bảo vệ, sao lưu, kiểm tra tính toàn vẹn và phương án khôi phục.

### 2.2. Không nhầm archive với data warehouse

Data warehouse tối ưu cho phân tích, tổng hợp và truy vấn dữ liệu phục vụ BI. Archive tối ưu cho bảo toàn hồ sơ, tra cứu có kiểm soát và chứng minh tính toàn vẹn. Một nền tảng có thể hỗ trợ cả hai workload nhưng phải tách mục đích, retention, quyền và tiêu chuẩn bằng chứng.

## 3. Các lớp dữ liệu trong hệ thống ERP

### 3.1. Dữ liệu chủ (master data)

Ví dụ: khách hàng, nhà cung cấp, vật tư/SKU, đơn vị tính, tài khoản GL, cost center, profit center, nhân viên, tài sản, kho, mã thuế và điều khoản thanh toán.

Quyết định thường gặp:

- Chuyển dữ liệu chủ đang hoạt động và được xác nhận.
- Gộp bản ghi trùng, chuẩn hóa mã và xử lý trạng thái bị khóa.
- Archive hoặc giữ tham chiếu các bản ghi đã ngừng nhưng còn giao dịch lịch sử.
- Không tự động nạp toàn bộ danh mục thử, bản ghi trùng hoặc nhà cung cấp không còn quan hệ.

### 3.2. Giao dịch mở (open transactions)

Ví dụ: PR/PO chưa đóng, hàng đã nhận chưa có hóa đơn, SO chưa giao đủ, delivery chưa hóa đơn, AR/AP chưa thanh toán, lệnh sản xuất đang chạy, phiếu kiểm kê đang mở, tài sản đang khấu hao và dự án còn cam kết.

Đây thường là nhóm ưu tiên migrate vì hệ thống mới phải tiếp tục xử lý từ trạng thái hiện tại. Cần giữ:

- Số chứng từ nguồn và ID liên kết.
- Pháp nhân, đối tượng, dòng chứng từ, số lượng/giá trị còn mở.
- Trạng thái, lịch sử xử lý cần thiết và người chịu trách nhiệm.
- Ngày chứng từ, ngày ghi sổ, kỳ, hạn thanh toán/giao hàng.
- Quan hệ với chứng từ trước/sau và hệ thống liên quan.

Không chuyển toàn bộ chứng từ như thể chưa xử lý nếu một phần đã hoàn tất. Ví dụ PO đã nhận 70/100 đơn vị thì chỉ phần còn mở 30 đơn vị được chuyển thành nghĩa vụ còn lại theo thiết kế.

### 3.3. Số dư và dữ liệu tài chính

Ví dụ: số dư GL, open item AR/AP, số dư ngân hàng, tồn kho theo giá trị, tài sản cố định và khấu hao lũy kế, WIP, accrual, GR/IR, intercompany và số dư thuế.

Phải phân biệt:

- Số dư tổng hợp để mở sổ.
- Chi tiết subledger còn mở cần thanh toán/đối chiếu.
- Lịch sử bút toán đã khóa kỳ.
- Số dư ngoại tệ và giá trị ghi sổ chức năng.
- Số liệu báo cáo tập đoàn và số liệu pháp nhân.

Không nạp số dư tổng hợp và chi tiết subledger theo cách làm trùng GL. Chiến lược phải chỉ rõ thành phần nào tạo opening balance, thành phần nào tạo open item và cách reconcile.

### 3.4. Lịch sử giao dịch đã đóng

Ví dụ: hóa đơn đã thanh toán, PO đã đóng, phiếu xuất/nhập đã hoàn tất, journal kỳ cũ, đơn bán đã giao đủ, hợp đồng đã kết thúc. Nhóm này thường có thể archive, nhưng một số giao dịch gần đây có thể được chuyển vào ERP mới để phục vụ phân tích hoặc xử lý bảo hành/đổi trả.

Tiêu chí quyết định dựa trên:

- Có cần tiếp tục thao tác nghiệp vụ trong ERP mới không?
- Có cần hiển thị trực tiếp trong màn hình tra cứu không?
- Có quan hệ với giao dịch mở hoặc nghĩa vụ sau bán không?
- Có cần báo cáo so sánh nhiều năm trong ERP mới?
- Có thể truy vấn đầy đủ qua archive với thời gian đáp ứng phù hợp không?

### 3.5. Chứng từ, tệp đính kèm và bằng chứng

Ví dụ: hóa đơn điện tử, hợp đồng, báo giá, biên bản giao nhận, phiếu kiểm kê, chứng từ ngân hàng, hồ sơ tài sản, giấy phép và tài liệu phê duyệt.

Không chỉ lưu nội dung file. Cần giữ metadata để tìm kiếm và chứng minh file thuộc giao dịch nào:

- Document ID, document type, source system.
- Legal entity, customer/vendor, document number.
- Transaction ID, line ID, contract/project reference.
- Document date, posting date, created/approved timestamp.
- File format, size, checksum, version và trạng thái chữ ký nếu có.
- Retention class, access classification và legal hold status.

### 3.6. Log kỹ thuật và audit log

Phân biệt log ứng dụng phục vụ debug ngắn hạn với audit log ghi lại hành động nhạy cảm. Không cần archive mọi log debug vô thời hạn. Cần xác định log nào có giá trị kiểm toán, bảo mật, điều tra sự cố hoặc chứng minh giao dịch; retention và quyền phải phù hợp mục đích.

## 4. Khung phân loại dữ liệu để ra quyết định

Mỗi nhóm dữ liệu nên được đánh giá trên nhiều chiều, không chỉ theo tuổi bản ghi.

| Chiều đánh giá | Câu hỏi |
|---|---|
| Trạng thái nghiệp vụ | Đang mở, đang xử lý, đã đóng, bị hủy hay không hợp lệ? |
| Giá trị vận hành | Có cần dùng trong quy trình mới, tra cứu thường xuyên hoặc xử lý hậu mãi? |
| Nghĩa vụ pháp lý/kiểm toán | Có thời hạn lưu, yêu cầu bản gốc, audit trail hoặc legal hold? |
| Rủi ro và tranh chấp | Có khiếu nại, thanh tra, kiểm toán, điều tra hoặc tranh chấp đang diễn ra? |
| Chất lượng dữ liệu | Đầy đủ, đúng, duy nhất, có liên kết và có thể đối soát? |
| Mức độ nhạy cảm | Có dữ liệu cá nhân, lương, ngân hàng, bí mật kinh doanh hoặc dữ liệu hạn chế? |
| Khối lượng/chi phí | Bao nhiêu bản ghi/file, tăng trưởng ra sao, chi phí lưu và truy vấn? |
| Khả năng trích xuất | Có export được nội dung, metadata, quan hệ và lịch sử không? |
| Khả năng tra cứu | Người dùng cần tìm theo trường nào, trong bao lâu, với SLA nào? |
| Phụ thuộc hệ thống | Có cần ứng dụng cũ để diễn giải dữ liệu hoặc chạy logic không? |
| Chủ sở hữu | Ai xác nhận dữ liệu, ai phê duyệt migrate/archive/dispose? |
| Thời gian hiệu lực | Dữ liệu nào thuộc kỳ cutover, dữ liệu nào hết hiệu lực? |

### 4.1. Phân lớp theo mức độ quan trọng

Có thể chia:

- **Tier 1 – vận hành trọng yếu:** dữ liệu cần để tiếp tục giao dịch hoặc ghi nhận chính xác; ưu tiên migrate và đối soát.
- **Tier 2 – lịch sử có nhu cầu thường xuyên:** cần tra cứu nhanh, có thể migrate subset hoặc archive với chỉ mục tốt.
- **Tier 3 – lưu giữ theo nghĩa vụ:** ít truy cập nhưng phải bảo toàn, có retention và legal hold.
- **Tier 4 – hết mục đích:** đủ điều kiện dispose sau khi kiểm tra retention, legal hold và phê duyệt.

Đây là phân lớp quản trị, không thay thế phân loại bảo mật hoặc phân loại pháp lý.

### 4.2. Ma trận quyết định mẫu

| Nhóm | Trạng thái | Quyết định thường gặp | Điều kiện |
|---|---|---|---|
| Khách hàng/NCC | Active | Migrate | Làm sạch, deduplicate, owner xác nhận |
| Khách hàng/NCC | Inactive nhưng có open balance/claim | Migrate subset hoặc archive + reference | Giữ quan hệ chứng từ và người chịu trách nhiệm |
| SKU | Active/được bán hoặc mua | Migrate | UoM, tax, costing và mapping hợp lệ |
| SKU | Ngừng, không có tồn/giao dịch mở | Archive/retire | Kiểm tra bảo hành, truy xuất và nghĩa vụ lưu |
| PO/SO | Open/partially fulfilled | Migrate phần còn mở | Giữ số lượng/giá trị và link lịch sử |
| PO/SO | Closed | Archive hoặc migrate subset | Xét nhu cầu hậu mãi, báo cáo và retention |
| AR/AP | Open | Migrate open items | Đối soát đối tượng, tiền tệ và GL |
| AR/AP | Settled | Archive hoặc summarize | Giữ invoice/payment/audit evidence |
| GL | Số dư đầu kỳ | Migrate | Trial balance và subledger reconcile |
| GL | Bút toán kỳ cũ | Archive hoặc summarize | Báo cáo lịch sử và yêu cầu kiểm toán |
| Inventory | Tồn thực tại cutover | Migrate | Kiểm kê, owner, lot/serial, valuation |
| Inventory | Movement đã đóng | Archive hoặc summarize | Truy xuất theo SKU/kho/lô/ngày |
| Attachment | Gắn với giao dịch mở | Migrate/link | File và metadata đầy đủ |
| Attachment | Gắn với giao dịch đóng | Archive | Checksum, retention, quyền và tìm kiếm |
| Audit log | Còn trong retention/đang điều tra | Archive | Bảo toàn, truy xuất và legal hold |
| Debug log | Hết thời hạn, không có hold | Dispose | Owner và policy phê duyệt |

Các lựa chọn chỉ là điểm khởi đầu. Cần xác định rõ ngoại lệ theo loại nghiệp vụ và quốc gia.

## 5. Tiêu chí chọn migrate, archive hay giữ hệ thống cũ

### 5.1. Câu hỏi quyết định

Với từng data domain, hãy trả lời theo thứ tự:

1. Dữ liệu có cần để tiếp tục một giao dịch, nghĩa vụ hoặc quy trình đang mở không?
2. Dữ liệu có cần tồn tại trực tiếp trong ERP mới để tính toán, kiểm tra quyền hoặc tạo chứng từ tiếp theo không?
3. Có nghĩa vụ pháp lý, kiểm toán, tranh chấp hoặc legal hold yêu cầu giữ bản gốc và lịch sử không?
4. Có thể lưu trữ dữ liệu đầy đủ và tra cứu độc lập với ứng dụng cũ không?
5. Chất lượng và quan hệ dữ liệu có đủ để chuyển đổi an toàn không?
6. Chi phí migrate vào ERP mới có hợp lý so với archive và nhu cầu truy cập không?
7. Có hệ thống phụ thuộc nào cần dữ liệu đó qua API hoặc file không?

Nếu câu trả lời cho câu 1 hoặc 2 là có, dữ liệu thường cần migrate hoặc có một cơ chế liên kết đủ mạnh để quy trình mới tiếp tục. Nếu không cần vận hành nhưng phải giữ lịch sử, archive thường phù hợp hơn. Nếu chưa thể archive vì dữ liệu phụ thuộc logic độc quyền của ứng dụng cũ, có thể giữ legacy read-only trong một giai đoạn có thời hạn và kế hoạch thoát.

### 5.2. Migrate không có nghĩa là chuyển toàn bộ lịch sử

ERP mới thường cần:

- Master data active và các bản ghi inactive còn được tham chiếu.
- Giao dịch đang mở và phần nghĩa vụ còn lại.
- Số dư đầu kỳ và chi tiết subledger cần để tiếp tục thanh toán/đối soát.
- Tồn kho tại cutover theo đúng owner, lot/serial, vị trí và giá trị.
- Tài sản, khấu hao, WIP và các khoản accrual cần tiếp tục xử lý.
- Lịch sử tối thiểu cần để tính toán, bảo hành, đổi trả, tín dụng hoặc quy trình liên quan.

Các giao dịch đã đóng có thể archive nếu ERP mới vẫn tra cứu được hồ sơ cần thiết. Không chuyển hàng chục năm chi tiết chỉ vì hệ thống mới có đủ dung lượng; dữ liệu dư thừa làm tăng kiểm thử, làm sạch, đối soát, chi phí và rủi ro riêng tư.

### 5.3. Migrate subset theo thời gian và trạng thái

Có thể đặt cửa sổ lịch sử theo domain, ví dụ:

- Đơn bán và hóa đơn đã đóng trong 24 tháng gần nhất được migrate để hỗ trợ đổi trả; cũ hơn archive.
- PO đang mở migrate toàn bộ; PO đã đóng archive.
- Khách hàng active migrate; khách hàng inactive nhưng còn bảo hành/AR mở được migrate theo subset.
- GL chuyển số dư đầu kỳ; chi tiết journal lịch sử archive theo kỳ.

Các khoảng thời gian 24 tháng chỉ là ví dụ. Cửa sổ phải được quyết định theo nhu cầu vận hành, nghĩa vụ lưu giữ, báo cáo, chất lượng và chi phí.

### 5.4. Quyết định theo domain, không chỉ theo bảng

Một bảng có thể chứa nhiều trạng thái. Ví dụ bảng sales order có đơn draft, open, partially shipped, completed, cancelled và archived. Chọn toàn bảng để migrate hoặc archive có thể làm sai phạm vi. Cần phân loại theo trạng thái, ngày, pháp nhân, loại đơn, liên kết và mức độ rủi ro.

## 6. Xác định phạm vi dữ liệu cần migrate vào ERP mới

### 6.1. Dữ liệu chủ

Chỉ migrate bản ghi có mục đích sử dụng hoặc cần tham chiếu:

- Active master data.
- Inactive master data có giao dịch mở, lịch sử cần tra cứu trực tiếp hoặc được tham chiếu bởi dữ liệu chuyển đổi.
- Quan hệ cha–con, cross-reference, partner role và mapping.
- Thuộc tính pháp lý, thuế, tiền tệ, đơn vị tính, trạng thái và ngày hiệu lực.

Trước khi migrate cần deduplicate, chuẩn hóa mã, kiểm tra bắt buộc, loại bản ghi thử và xử lý các giá trị không hợp lệ. Với bản ghi inactive chỉ phục vụ lịch sử, có thể archive thay vì đưa vào danh mục giao dịch mới.

### 6.2. Giao dịch mở

Giao dịch mở phải được xác định theo trạng thái nghiệp vụ, không chỉ dựa vào trường status. Ví dụ:

| Domain | Điều kiện còn mở | Dữ liệu cần giữ |
|---|---|---|
| PR/PO | Chưa hoàn tất, còn cam kết hoặc còn lượng chưa nhận | Header/line, quantity ordered/received/open, price, supplier, delivery schedule, approval và contract link |
| SO/delivery | Còn lượng chưa giao hoặc chưa hóa đơn | Order/line, reserved/fulfilled/open qty, price, tax, customer, ship-to, status |
| AR | Còn số dư phải thu | Invoice, payment/adjustment đã áp, open amount, currency, due date, dispute/hold |
| AP | Còn số dư phải trả | Invoice, credit note, payment đã áp, open amount, bank/terms, due date |
| GR/IR | Hàng nhận chưa hóa đơn hoặc hóa đơn chưa nhận hàng | PO/GR/invoice reference, quantity/value mismatch, owner xử lý |
| Inventory transfer | Đang chuyển, chưa nhận đủ | Transfer ID, from/to plant, shipped/received qty, in-transit owner |
| Production order | Đang chạy hoặc còn WIP | Order, routing/BOM version, issued/confirmed qty, WIP và reservation |
| Fixed asset | Đang sử dụng/khấu hao | Asset ID, acquisition cost, accumulated depreciation, useful life, book, location |
| Project | Còn cam kết/chi phí/doanh thu | Project ID, budget, commitments, actuals, open PO, contract và billing |

### 6.3. Số dư đầu kỳ và open item

Chiến lược tài chính cần nêu:

- Ngày cutover và kỳ đầu tiên trên ERP mới.
- Số dư trial balance theo legal entity, ledger và currency.
- AR/AP open item theo từng invoice, payment, credit note và due date.
- Số dư ngân hàng và các giao dịch đang đối chiếu.
- Tồn kho theo SKU, warehouse, stock owner, lot/serial, trạng thái và valuation.
- Tài sản cố định, khấu hao lũy kế và giá trị còn lại.
- GR/IR, accrual, prepaid, WIP, intercompany và thuế.
- Tỷ giá, số tiền gốc và số tiền chức năng với open item ngoại tệ.

Số dư tổng hợp phải cân bằng; chi tiết subledger phải cộng khớp tài khoản kiểm soát GL. Nếu nạp opening balance qua journal, không nạp thêm cùng chi tiết subledger theo cách tạo trùng.

### 6.4. Lịch sử cần trong ERP mới

Một số lịch sử có thể cần chuyển để hỗ trợ nghiệp vụ:

- Serial/lot và lịch sử bảo hành của hàng còn trong vòng đời.
- Lịch sử giá hoặc điều kiện hợp đồng cần tính giá/chiết khấu.
- Credit history cần phục vụ quyết định tín dụng.
- Lịch sử tài sản cần tính khấu hao và theo dõi kiểm kê.
- Số liệu so sánh kỳ trước để lập báo cáo quản trị.
- Quan hệ đơn hàng–giao hàng–hóa đơn còn liên quan khiếu nại hoặc trả hàng.

Chỉ chuyển phần thực sự cần và xác định rõ read-only hay có thể cập nhật. Không nhập lịch sử cũ thành chứng từ mới có thể post lần nữa.

## 7. Xác định dữ liệu giữ ở kho lưu trữ

### 7.1. Khi nào archive là lựa chọn phù hợp?

Archive phù hợp khi dữ liệu:

- Không còn tham gia giao dịch vận hành hàng ngày.
- Vẫn cần tra cứu hoặc lưu bằng chứng trong một thời hạn.
- Có thể bảo toàn nội dung, metadata, quan hệ và lịch sử mà không cần chạy ứng dụng ERP cũ.
- Có nhu cầu truy cập thấp hơn dữ liệu hoạt động.
- Có thể áp dụng quyền, retention, legal hold và disposal độc lập.

### 7.2. Các nhóm thường archive

- Hóa đơn, chứng từ thanh toán và bút toán đã đóng kỳ.
- PO/SO đã hoàn tất, delivery/GR đã đóng.
- Hợp đồng hết hiệu lực nhưng còn thời hạn lưu hoặc nghĩa vụ.
- Tệp đính kèm, biên bản, phê duyệt và hồ sơ tài sản đã thanh lý.
- Lịch sử giá, mapping, master data cũ và quan hệ tổ chức theo thời gian.
- Audit trail, lịch sử thay đổi quyền/cấu hình và log phục vụ kiểm toán.
- Báo cáo kỳ đã phát hành, snapshot và số liệu đối soát.

### 7.3. Dữ liệu nào cần archive cùng nhau?

Không archive riêng header mà bỏ mất line hoặc chứng từ liên quan. Một hồ sơ nghiệp vụ có thể cần:

**PO → PO line → approval → GR → AP invoice → payment → bank reconciliation → journal.**

Tùy nhu cầu tra cứu và nghĩa vụ, cần giữ liên kết giữa các đối tượng, kể cả khi chúng ở nhiều hệ thống. Nếu chỉ giữ PDF của hóa đơn nhưng bỏ payment allocation, không thể trả lời hóa đơn đã thanh toán một phần hay toàn bộ.

### 7.4. Archive nguyên bản và bản biểu diễn

Với chứng từ quan trọng, có thể cần lưu:

- File gốc hoặc bản điện tử có chữ ký/metadata xác thực.
- Bản hiển thị PDF/A hoặc định dạng đọc lâu dài nếu được phép.
- Metadata để tìm kiếm.
- Checksum và thông tin tạo/nhận.
- Quan hệ tới transaction ID và các chứng từ liên quan.

Không chuyển đổi file làm mất chữ ký, dấu thời gian, cấu trúc hoặc bằng chứng xác thực mà không đánh giá và phê duyệt. Bản PDF hiển thị có thể hữu ích cho người dùng nhưng không nhất thiết thay thế file gốc có giá trị chứng minh.

## 8. Khi nào giữ legacy read-only?

Giữ hệ thống cũ chỉ đọc có thể là giải pháp chuyển tiếp khi:

- Chưa thể trích xuất đầy đủ dữ liệu/metadata hoặc quan hệ.
- Người dùng cần tra cứu logic đặc thù chưa được tái tạo trong archive.
- Một số báo cáo lịch sử chỉ có thể chạy từ ứng dụng cũ.
- Cần thời gian xác minh archive trước khi tắt hệ thống.
- Có phụ thuộc pháp lý/kiểm toán cần xác nhận.

Tuy nhiên, legacy read-only vẫn có chi phí và rủi ro:

- License, hạ tầng, backup, vá bảo mật và hỗ trợ.
- Tài khoản người dùng cũ và nguy cơ truy cập vượt quyền.
- Database/OS hết hỗ trợ.
- Kiến thức vận hành phụ thuộc một vài cá nhân.
- Khó khôi phục khi phần mềm hoặc license không còn.
- Dữ liệu bị sửa do quyền chưa thực sự read-only hoặc có job nền.

### 8.1. Điều kiện bắt buộc khi giữ legacy

1. Chỉ định owner và thời hạn giữ.
2. Chuyển sang chế độ read-only có kiểm tra cả UI, API, batch và tài khoản kỹ thuật.
3. Thu hồi quyền tạo/sửa/post, giữ quyền tra cứu theo vai trò.
4. Cô lập mạng, giới hạn truy cập và giám sát đăng nhập.
5. Duy trì backup/restore và kiểm tra license/vendor support.
6. Ghi rõ dữ liệu nào chỉ có ở legacy và cách người dùng truy cập.
7. Có kế hoạch archive/exit và tiêu chí đóng hệ thống.

### 8.2. Tránh duy trì song song vô thời hạn

Đặt mốc đánh giá, ví dụ sau mỗi quý hoặc sau khi hoàn tất archive một domain. Theo dõi số lượt truy cập, chức năng còn phụ thuộc, chi phí, incident và hồ sơ còn thiếu. Khi archive đáp ứng nhu cầu và owner ký xác nhận, có thể tắt ứng dụng cũ theo change plan.

## 9. Retention, legal hold và disposal

### 9.1. Retention không chỉ là số năm

Retention schedule cần xác định cho từng loại hồ sơ:

- Record class/document type.
- Mục đích lưu và căn cứ áp dụng.
- Sự kiện bắt đầu tính thời hạn (ngày chứng từ, kết thúc hợp đồng, đóng kỳ, chấm dứt quan hệ…).
- Thời hạn và ngày đủ điều kiện xem xét disposal.
- Đơn vị/địa bàn áp dụng và ngoại lệ.
- Owner chịu trách nhiệm.
- Quyền truy cập và yêu cầu bảo toàn bản gốc.
- Quy trình legal hold và cách gỡ hold.
- Cách xóa, ẩn danh hoặc tiêu hủy an toàn.

Không tự gán một thời hạn chung cho mọi dữ liệu ERP. Hóa đơn, hồ sơ nhân sự, chứng từ ngân hàng, dữ liệu cá nhân, hợp đồng và log có thể chịu yêu cầu khác nhau theo quốc gia, loại doanh nghiệp và tình huống.

### 9.2. Sự kiện kích hoạt thời hạn

Ví dụ:

| Record class | Sự kiện bắt đầu có thể áp dụng | Cần xác nhận |
|---|---|---|
| Hóa đơn đã phát hành | Ngày phát hành hoặc kết thúc kỳ liên quan | Quy định thuế/kế toán |
| Hợp đồng | Ngày hết hạn/chấm dứt hoặc hoàn tất nghĩa vụ | Hợp đồng, tranh chấp, pháp lý |
| Hồ sơ nhân sự | Ngày nghỉ việc hoặc kết thúc quan hệ | Luật lao động, dữ liệu cá nhân |
| Giao dịch kế toán | Ngày kết thúc kỳ/năm tài chính | Quy định kế toán/kiểm toán |
| Audit log | Ngày tạo hoặc sự kiện bảo mật | Chính sách kiểm soát và điều tra |
| Hồ sơ tài sản | Ngày thanh lý hoặc hết nghĩa vụ | Kế toán, thuế, bảo hành |

Các mốc trong bảng chỉ là ví dụ về cách xác định sự kiện. Người có thẩm quyền phải xác nhận mốc và thời hạn thực tế.

### 9.3. Legal hold

Legal hold là lệnh tạm dừng xóa/tiêu hủy một tập dữ liệu do tranh chấp, điều tra, kiểm toán, yêu cầu của cơ quan có thẩm quyền hoặc sự kiện pháp lý khác. Khi có hold:

1. Xác định phạm vi hồ sơ, hệ thống, cá nhân, pháp nhân, thời gian và đối tượng liên quan.
2. Đóng băng disposal/retention expiry trong phạm vi đó.
3. Bảo toàn dữ liệu gốc, metadata, log và chain of custody.
4. Giới hạn quyền truy cập và ghi lại mọi lần xem/xuất.
5. Thông báo cho owner và bộ phận liên quan theo quy trình.
6. Chỉ gỡ hold khi có phê duyệt của người có thẩm quyền.
7. Sau khi gỡ hold, tính lại ngày disposal theo retention policy và các hold khác còn hiệu lực.

Không cho phép job tự động xóa dữ liệu chỉ vì đã hết retention nếu bản ghi đang bị legal hold. Cần kiểm tra cả bản sao, attachment, export, backup và bản sao ở hệ thống phụ thuộc theo chính sách áp dụng.

### 9.4. Disposal có kiểm soát

Khi dữ liệu đủ điều kiện xóa:

- Tạo danh sách record/file dự kiến xóa và lý do.
- Kiểm tra retention, legal hold, tranh chấp và phụ thuộc.
- Owner dữ liệu và pháp lý/tuân thủ phê duyệt.
- Thực hiện xóa/ẩn danh theo phương pháp được duyệt.
- Xác minh bản sao ở hệ thống chính, archive index và các nơi liên quan.
- Lưu biên bản disposal, phạm vi, thời điểm, người thực hiện và kết quả.

Không xóa log hoặc chứng từ để giảm dung lượng nếu chưa có quyết định chính thức. Không dùng delete đơn giản trong một bảng khi file đính kèm, bản sao tìm kiếm hoặc dữ liệu ở hệ thống khác vẫn tồn tại.

## 10. Kiến trúc kho archive

### 10.1. Thành phần tham chiếu

Một archive phục vụ ERP có thể gồm:

- **Ingestion:** nhận dữ liệu/file từ legacy hoặc hệ thống khác.
- **Validation:** kiểm tra schema, số lượng, metadata, checksum và liên kết.
- **Immutable/object storage:** lưu bản gốc hoặc bản đã chuẩn hóa theo yêu cầu.
- **Metadata catalog/index:** lập chỉ mục theo legal entity, document ID, khách hàng/NCC, ngày, loại chứng từ và trạng thái.
- **Search/access portal:** cho người dùng tra cứu theo quyền.
- **Retention/legal hold service:** quản lý thời hạn, hold và disposal.
- **Audit service:** ghi lại tìm kiếm, xem, tải, xuất và thay đổi metadata.
- **Export/evidence service:** xuất hồ sơ, metadata, checksum và manifest.
- **Monitoring/backup/DR:** bảo vệ kho, kiểm tra toàn vẹn và khả năng khôi phục.

~~~mermaid
flowchart TD
    L["Legacy ERP / WMS / DMS"] --> E["Extract and ingestion"]
    E --> V["Validate schema, count, links, checksum"]
    V --> O["Archive object store"]
    V --> M["Metadata catalog / search index"]
    O --> P["Archive portal / controlled access"]
    M --> P
    P --> A["Audit log"]
    P --> X["Evidence export / manifest"]
    R["Retention and legal hold policy"] --> O
    R --> M
    A --> MON["Monitoring / security review"]
    O --> BK["Backup / DR / integrity checks"]
~~~

Đây là kiến trúc logic. Nền tảng có thể là archive solution chuyên dụng, document management, object storage kết hợp catalog, hoặc dịch vụ do ERP vendor cung cấp. Cần đánh giá khả năng bảo toàn, tra cứu, kiểm soát và xuất dữ liệu thay vì chọn chỉ theo tên sản phẩm.

### 10.2. Lưu bản gốc và metadata tách biệt nhưng liên kết

Object/file có thể lưu ở kho nội dung; metadata lưu trong catalog. Mỗi record phải có ID ổn định liên kết tới object. Nếu chỉ lưu đường dẫn file mà không có checksum, version và metadata, việc xác minh hồ sơ sau nhiều năm sẽ khó.

Ví dụ record archive:

~~~yaml
archive_record:
  archive_id: ARC-VN01-INV-2027-000184
  source_system: LEGACY_ERP
  source_record_id: INV-000184
  legal_entity: VN01
  document_type: SALES_INVOICE
  document_number: INV-000184
  customer_id: CUST-0098
  document_date: 2027-03-18
  currency: VND
  transaction_id: SO-000921
  object_key: vn01/2027/invoice/INV-000184.pdf
  checksum_algorithm: SHA-256
  checksum: generated-at-ingestion
  retention_class: FINANCIAL_RECORD
  legal_hold: false
  source_export_batch: ARC-BATCH-017
~~~

Các giá trị chỉ minh họa. Checksum phải được tính thực tế khi ingest và kiểm tra lại; không dùng chuỗi giả. Trường metadata phải tuân theo data classification và không đưa thông tin nhạy cảm vào index rộng hơn phạm vi được phép.

### 10.3. Giữ quan hệ giữa các hồ sơ

Archive nên có relationship index cho:

- Header–line.
- Order–delivery–invoice–payment.
- PO–GR–AP invoice–payment.
- Asset–acquisition–depreciation–disposal.
- Contract–amendment–approval–invoice.
- Journal–subledger–source document.
- Customer/vendor–legal entity–transaction.

Khi một hồ sơ tham chiếu bản ghi đã migrate vào ERP mới, lưu mapping ID nguồn–đích và archive ID. Không đổi ID gốc trong bản archive; nếu cần ID mới, lưu cả hai.

## 11. Metadata, tìm kiếm và trải nghiệm tra cứu

### 11.1. Metadata tối thiểu

Một record archive thường cần:

| Nhóm | Trường ví dụ |
|---|---|
| Định danh | Archive ID, source system, source record ID, document number |
| Tổ chức | Legal entity, branch, BU hoặc site nếu cần |
| Đối tượng | Customer/vendor/employee/asset/project ID |
| Thời gian | Document date, posting date, period, created/approved timestamp |
| Phân loại | Record class, document type, confidentiality level |
| Giá trị nghiệp vụ | Currency, amount, status, tax reference khi cần |
| Liên kết | Parent/child ID, related transaction, contract, order, payment |
| Bảo toàn | Checksum, format, size, version, signature metadata |
| Vòng đời | Retention class, retention start, expiry, legal hold |
| Truy cập | Owner, access group, classification, export restriction |

Không index mọi trường dữ liệu. Chọn metadata đủ để tìm kiếm và chứng minh, đồng thời giảm lộ thông tin cá nhân/nhạy cảm.

### 11.2. Kịch bản tìm kiếm cần hỗ trợ

- Tìm hóa đơn theo pháp nhân, số hóa đơn, khách hàng, ngày và số tiền.
- Tìm PO theo nhà cung cấp, số PO, project và trạng thái.
- Tìm payment theo invoice, bank reference và ngày thanh toán.
- Tra cứu journal theo số chứng từ, tài khoản, kỳ và nguồn nghiệp vụ.
- Tìm hồ sơ tài sản theo asset ID, địa điểm và ngày thanh lý.
- Mở từ giao dịch trong ERP mới sang archive theo source ID hoặc archive ID.
- Xuất toàn bộ hồ sơ liên quan cho kiểm toán/tranh chấp theo phạm vi được duyệt.

### 11.3. Đặt mục tiêu tra cứu

Định nghĩa SLA theo loại truy vấn:

- Tra cứu metadata và danh sách kết quả.
- Mở một file/chứng từ.
- Xuất một hồ sơ gồm nhiều file và quan hệ.
- Truy vấn khối lượng lớn theo kỳ/pháp nhân.

Không dùng một chỉ tiêu thời gian duy nhất cho mọi truy vấn. Người dùng cần biết khi nào dữ liệu ở ERP mới và khi nào phải mở archive; giao diện nên hiển thị nguồn, trạng thái và ngày cập nhật để tránh nhầm hồ sơ lịch sử với giao dịch đang hoạt động.

### 11.4. Tính dễ đọc lâu dài

Đánh giá định dạng file và khả năng đọc sau nhiều năm. Có thể lưu bản gốc cùng bản hiển thị hoặc định dạng chuẩn hóa được phê duyệt. Giữ schema/data dictionary và công cụ đọc phù hợp. Khi format hoặc nền tảng thay đổi, cần kiểm tra tính toàn vẹn và khả năng mở lại hồ sơ trước khi loại bỏ bản cũ.

## 12. Bảo mật, quyền riêng tư và kiểm soát truy cập archive

### 12.1. Phân loại trước khi trích xuất

Dữ liệu ERP có thể chứa thông tin khách hàng, nhân viên, lương, tài khoản ngân hàng, thuế, hợp đồng, giá mua, công thức sản xuất và bí mật kinh doanh. Trước khi copy dữ liệu khỏi legacy:

- Xác định classification và owner.
- Giới hạn trường cần chuyển.
- Mask/tokenize dữ liệu không cần nhận diện cá nhân ở môi trường thử.
- Mã hóa khi truyền và khi lưu.
- Dùng tài khoản dịch vụ riêng, scope tối thiểu.
- Ghi audit về extract, export, download và access.
- Kiểm soát vị trí lưu và nhà thầu phụ.

### 12.2. Quyền truy cập theo nguyên tắc tối thiểu

| Vai trò | Quyền có thể cấp | Hạn chế |
|---|---|---|
| Nhân viên nghiệp vụ | Tra cứu hồ sơ thuộc pháp nhân/đơn vị được giao | Không xem dữ liệu lương, ngân hàng hoặc hồ sơ hạn chế nếu không có nhiệm vụ |
| Kế toán/kiểm toán | Xem chứng từ và báo cáo thuộc phạm vi | Export hàng loạt cần kiểm soát và audit |
| Legal/compliance | Truy cập hồ sơ thuộc legal hold/điều tra được giao | Phạm vi, thời hạn và mục đích phải rõ |
| Archive administrator | Vận hành index, retention và storage | Không mặc nhiên được xem nội dung nhạy cảm |
| Data migration team | Extract/transform/load theo phạm vi | Quyền tạm thời, có thời hạn, log và thu hồi |
| Vendor/support | Truy cập có kiểm soát khi hỗ trợ | Phê duyệt, time-bound access, session logging |

Quản trị kho không đồng nghĩa quyền xem mọi tài liệu. Tách quyền vận hành nền tảng, quản lý metadata, đọc nội dung và phê duyệt legal hold/disposal.

### 12.3. Bảo vệ export và bản sao

File export cho kiểm toán hoặc migration có thể tập trung lượng lớn dữ liệu nhạy cảm. Cần:

- Phê duyệt mục đích, phạm vi và người nhận.
- Mã hóa file/đường truyền và quản lý khóa.
- Giới hạn thời gian tải và thời hạn xóa bản tạm.
- Watermark hoặc manifest nếu phù hợp.
- Ghi người xuất, truy vấn, record count, checksum và nơi lưu.
- Cấm lưu trên thiết bị cá nhân hoặc thư mục chia sẻ không kiểm soát.

### 12.4. Quyền riêng tư và tối thiểu hóa dữ liệu

Không giữ dữ liệu cá nhân chỉ vì “có thể sẽ cần”. Với từng trường, xác định mục đích, cơ sở xử lý, thời hạn và người truy cập. Nếu mục tiêu có thể đạt bằng dữ liệu ẩn danh hoặc tổng hợp, cân nhắc không lưu định danh cá nhân trong archive. Việc ẩn danh phải được đánh giá để tránh có thể tái nhận diện từ các trường kết hợp.

## 13. Khảo sát dữ liệu và lập data inventory

### 13.1. Nguồn khảo sát

Lập inventory từ:

- ERP legacy: bảng, module, trạng thái, số lượng, file và lịch sử.
- WMS/MES/POS/CRM/HR/PLM và hệ thống ngoài.
- Database, document repository, file share, email archive nếu thuộc phạm vi.
- Báo cáo, spreadsheet, data mart và bản extract thủ công.
- Interface queue, batch file, audit log và job scheduler.
- Hồ sơ giấy hoặc kho chứng từ số hóa.

Không chỉ hỏi IT “có những bảng nào”. Cần hỏi process owner “hồ sơ nào phải tra cứu”, Finance “số dư nào cần tiếp tục”, Legal “hồ sơ nào phải giữ”, Audit “bằng chứng nào cần truy xuất” và Operations “giao dịch nào còn mở”.

### 13.2. Data inventory template

| Trường inventory | Nội dung |
|---|---|
| Data domain/object | AR invoice, PO, customer, inventory movement… |
| Source system/table/API/file | Nguồn cụ thể |
| Business owner/steward | Người chịu trách nhiệm |
| Legal entity/site | Phạm vi tổ chức |
| Volume | Record count, file count, dung lượng |
| Date range | Từ ngày–đến ngày |
| Status profile | Active/open/closed/cancelled/duplicate |
| Data classification | Public/internal/confidential/restricted |
| Quality profile | Completeness, duplicates, invalid references |
| Relationships | Parent/child, source/target, attachment |
| Retention/legal hold | Class, expiry, hold status |
| Access frequency | Thường xuyên, định kỳ, hiếm |
| Decision | Migrate/archive/legacy read-only/dispose |
| Rationale/approval | Lý do, owner, approver, ngày |

### 13.3. Đo dung lượng và khối lượng

Không chỉ đếm số dòng. Cần đo:

- Số record theo domain, pháp nhân, trạng thái và năm.
- Số file, loại file, kích thước trung bình/lớn nhất.
- Số quan hệ giữa record và attachment.
- Tỷ lệ dữ liệu trùng, null, sai mã hoặc orphan.
- Tốc độ tăng dữ liệu và mức truy cập.
- Dung lượng index, replica, backup và export.

Ví dụ 10 triệu dòng journal nhỏ có thể nhẹ hơn 200.000 attachment scan dung lượng lớn. Archive sizing phải tính cả object, metadata, index, version, backup và tăng trưởng.

### 13.4. Data profiling

Chạy profiling để phát hiện:

- Bản ghi trùng theo business key.
- Thiếu legal entity, currency, UoM hoặc document date.
- Tham chiếu tới customer/vendor/SKU đã không tồn tại.
- Trạng thái không hợp lệ hoặc không nhất quán.
- Giao dịch có số lượng/giá trị âm bất thường.
- Attachment thiếu hoặc sai liên kết.
- Dữ liệu nằm ngoài khoảng ngày dự kiến.

Kết quả profiling cần gắn owner và quyết định xử lý. Không tự động xóa record chỉ vì không đạt rule; có thể đó là ngoại lệ hợp lệ hoặc hồ sơ cần archive nguyên trạng.

## 14. Làm sạch, chuẩn hóa và mapping dữ liệu

### 14.1. Phân biệt sửa dữ liệu và bảo toàn bằng chứng

Dữ liệu chuyển vào ERP mới cần đáp ứng chuẩn đích; dữ liệu archive phải bảo toàn tính nguyên gốc. Với record lịch sử sai hoặc thiếu, có thể:

- Giữ nguyên bản gốc trong archive.
- Gắn cờ chất lượng hoặc ghi chú về sai lệch.
- Tạo bản normalized/indexed để tìm kiếm nhưng liên kết về bản gốc.
- Chỉ sửa trong ERP mới khi có căn cứ và phê duyệt nghiệp vụ.

Không sửa file hóa đơn hoặc audit log cũ để làm dữ liệu “đẹp”. Nếu cần điều chỉnh, tạo chứng từ điều chỉnh hoặc metadata bổ sung có audit.

### 14.2. Mapping source-to-target

Mỗi field cần nêu:

- Source field và source system.
- Target field hoặc archive metadata.
- Transformation rule.
- Default/null handling.
- Lookup/reference mapping.
- Validation rule.
- Effective date và version.
- Owner xác nhận.

Ví dụ mapping customer:

| Source | Target | Quy tắc |
|---|---|---|
| OLD_CUST_ID | Customer external reference | Giữ nguyên ID nguồn để truy vết |
| OLD_CUST_NAME | Customer name | Chuẩn hóa khoảng trắng, không tự đổi tên pháp lý |
| OLD_TAX_NO | Tax registration | Validate theo rule quốc gia, ngoại lệ cần review |
| OLD_STATUS | Active/Blocked/Archived | Mapping theo trạng thái và hoạt động còn mở |
| OLD_COUNTRY | Country code | Map danh mục chuẩn, giữ giá trị gốc nếu cần |

### 14.3. Giữ lineage

Với mỗi record chuyển đổi, cần truy được:

**Source system + source ID + extract batch + transformation version + target ID/archive ID + load status.**

Nếu một source record được gộp vào một target record, lưu bảng cross-reference cho tất cả ID nguồn. Nếu một source record tách thành nhiều target records, lưu quan hệ one-to-many và lý do.

### 14.4. Không ép dữ liệu archive theo schema giao dịch mới

Schema ERP mới có thể không còn trường cũ hoặc dùng danh mục khác. Archive cần giữ cấu trúc gốc hoặc biểu diễn có thể tái lập, kèm data dictionary. Không loại bỏ trường chỉ vì ERP mới không có chỗ chứa. Ngược lại, không nạp trường cũ vào ERP mới nếu không có ý nghĩa vận hành và không có mapping được duyệt.

## 15. Đối soát migration và archive

### 15.1. Đối soát không chỉ bằng tổng số record

Một batch có thể đủ số dòng nhưng sai pháp nhân, sai số tiền hoặc mất liên kết attachment. Cần nhiều lớp kiểm soát:

1. **Completeness:** record/file có được trích xuất đầy đủ?
2. **Uniqueness:** có bản ghi bị nhân đôi hoặc mất ID?
3. **Validity:** giá trị có hợp lệ theo schema và rule?
4. **Referential integrity:** parent/child và cross-reference còn đúng?
5. **Financial reconciliation:** số dư, số lượng và giá trị có khớp?
6. **Content integrity:** file/checksum/chữ ký có nguyên vẹn?
7. **Access/retention:** quyền và retention class được gán đúng?
8. **Searchability:** người dùng có tìm được hồ sơ bằng metadata?

### 15.2. Số kiểm soát theo domain

| Domain | Số kiểm soát |
|---|---|
| Customer/vendor | Record count theo status/legal entity, duplicate count, số bản ghi có open balance |
| PO/SO | Header/line count, tổng quantity/value, open quantity/value, status distribution |
| AR/AP | Invoice count, open item count, open balance theo currency và due bucket |
| GL | Trial balance theo legal entity/ledger/account/currency; tổng Nợ = Có |
| Inventory | Quantity/value theo SKU, warehouse, stock owner, lot/serial và trạng thái |
| Fixed assets | Asset count, acquisition cost, accumulated depreciation, net book value |
| Attachments | File count, bytes, checksum pass/fail, orphan/missing link |
| Archive | Record count theo class/year/entity, index count, retention/hold assignment |

### 15.3. Reconciliation report

Một báo cáo đối soát nên có:

- Source batch ID, target batch ID và thời điểm.
- Record count nguồn, số hợp lệ, số nạp, số từ chối, số trùng.
- Số lượng/giá trị tổng hợp theo pháp nhân, kỳ, currency và trạng thái.
- Số liên kết bị thiếu hoặc sai.
- Checksum pass/fail cho file.
- Sai lệch, mức trọng yếu, nguyên nhân và owner.
- Quyết định xử lý, người duyệt và kết quả retest.

Không đóng migration batch khi còn chênh lệch trọng yếu chưa giải thích hoặc chưa có quyết định chấp nhận rủi ro đúng thẩm quyền.

## 16. Chiến lược migration theo đợt và theo domain

### 16.1. Big bang, phased hay wave-based?

| Cách triển khai | Mô tả | Khi phù hợp | Rủi ro |
|---|---|---|---|
| **Big bang** | Chuyển toàn bộ phạm vi cùng thời điểm | Phạm vi nhỏ, phụ thuộc ít, cutover ngắn và kiểm soát tốt | Rủi ro tập trung, rollback khó, nhiều dữ liệu phải sẵn sàng đồng thời |
| **Phased by domain** | Chuyển từng nhóm chức năng/dữ liệu theo giai đoạn | Có thể tách domain và giao diện rõ | Tồn tại tích hợp và đối soát giữa hệ cũ/mới trong thời gian dài |
| **Wave by entity/site** | Chuyển theo pháp nhân, nhà máy hoặc nhóm địa điểm | Nhiều đơn vị có thể triển khai tuần tự | Cần chuẩn hóa template, dữ liệu dùng chung và intercompany |
| **Hybrid approach** | Chuyển một số domain big bang, domain khác theo wave | ERP có nhiều hệ thống và ràng buộc khác nhau | Cần điều phối phức tạp và xác định hệ thống có thẩm quyền từng giai đoạn |

Lựa chọn phụ thuộc mức liên kết giữa dữ liệu, khả năng vận hành song song, độ sẵn sàng của đơn vị và yêu cầu pháp lý. Không nên chia wave chỉ theo cơ cấu tổ chức nếu dữ liệu giao dịch liên thông khiến một bên không thể hoạt động độc lập.

### 16.2. Xác định thứ tự phụ thuộc

Một thứ tự tham chiếu:

1. Legal entity, COA, calendar, currency, tổ chức và security baseline.
2. Master data chung: customer, vendor, item, UoM, tax code.
3. Cấu hình, mapping và opening reference.
4. Giao dịch mở theo domain.
5. Số dư tài chính và tồn kho tại cutover.
6. Lịch sử subset cần trong ERP mới.
7. Archive historical data, attachment và audit evidence.

Thứ tự thực tế có thể khác theo sản phẩm và phương pháp migration. Ví dụ số dư kho phải được nạp cùng valuation và stock owner; không thể nạp master item rồi coi tồn kho đã sẵn sàng.

### 16.3. Phân tách dữ liệu theo wave

Với mỗi wave, xác định:

- Legal entities/sites được chuyển.
- Domain và trạng thái dữ liệu trong phạm vi.
- Ngày chốt nguồn và cutover date.
- Data owner, technical owner và người đối soát.
- Batch ID, extract rule và transformation version.
- Hệ thống nào là nguồn giao dịch có thẩm quyền trong giai đoạn song song.
- Cách xử lý giao dịch phát sinh giữa các lần extract.
- Điều kiện hoàn tất, rollback và hỗ trợ.

### 16.4. Chọn cửa sổ lịch sử

Có thể chọn cửa sổ theo domain và trạng thái thay vì một ngày cắt chung. Ví dụ:

| Domain | Phạm vi migrate giả định | Archive |
|---|---|---|
| Customer/vendor | Active và inactive có giao dịch mở | Hồ sơ không còn hoạt động nhưng còn retention |
| Sales order | Open/partially fulfilled; lịch sử 12 tháng cần cho đổi trả | Đơn đã đóng cũ hơn |
| AP/AR | Open item và một số hóa đơn cần xử lý tiếp | Hóa đơn đã tất toán |
| GL | Opening balance và chi tiết cần cho đối soát | Journal đã khóa kỳ |
| Inventory | On-hand/in-transit tại cutover | Movement đã đóng |
| Attachments | Hồ sơ gắn giao dịch mở | Hồ sơ giao dịch đóng theo retention |

Các khoảng 12 tháng là ví dụ. Phải xác minh nghĩa vụ và nhu cầu của từng nghiệp vụ.

## 17. Quy trình ingest và xác minh archive

### 17.1. Pipeline archive ingestion

1. Chốt phạm vi và snapshot nguồn.
2. Trích xuất record, file và metadata theo batch.
3. Tạo manifest gồm số lượng, dung lượng, source ID và checksum.
4. Validate schema, định dạng, quan hệ và quyền.
5. Nạp object/file vào storage và metadata vào catalog.
6. Kiểm tra checksum sau khi lưu.
7. Kiểm tra chỉ mục, tìm kiếm và liên kết.
8. Áp retention class, legal hold và access policy.
9. Chạy thử truy vấn nghiệp vụ và export evidence.
10. Owner xác nhận batch; lưu biên bản và đóng batch.

### 17.2. Manifest cho một batch archive

~~~yaml
archive_batch:
  batch_id: ARC-BATCH-017
  source_system: LEGACY_ERP
  domain: SALES_INVOICE
  legal_entity: VN01
  extract_cutoff: 2027-03-31T23:59:59+07:00
  record_count: 125000
  file_count: 124800
  total_bytes: 8450000000
  checksum_manifest: manifest-sha256.txt
  schema_version: archive-schema-1.3
  transformation_version: transform-invoice-2.1
  retention_class: FINANCIAL_RECORD
  legal_hold_scope_checked: true
  validation_status: PENDING_OWNER_SIGNOFF
~~~

Các số liệu chỉ minh họa. Manifest thực tế phải được sinh từ kết quả extract, không nhập tay. Trạng thái pending chỉ được chuyển thành accepted sau khi validation và owner sign-off hoàn tất.

### 17.3. Kiểm tra tính toàn vẹn

- Tính checksum cho file gốc tại nguồn hoặc ngay khi extract.
- Kiểm tra checksum sau upload và theo lịch định kỳ.
- Lưu thuật toán, thời điểm, batch và kết quả.
- Định kỳ kiểm tra khả năng đọc file và metadata.
- Theo dõi lỗi bit rot, object missing, index inconsistency và lỗi quyền.
- Có bản sao/DR độc lập phù hợp với yêu cầu bảo toàn.

Checksum chứng minh nội dung không thay đổi so với giá trị đã tính; nó không tự chứng minh tài liệu là thật hoặc được ký hợp lệ. Với tài liệu điện tử có chữ ký, cần bảo toàn metadata/chứng thư/thời điểm và cơ chế xác minh theo yêu cầu áp dụng.

### 17.4. Kiểm tra khả năng tra cứu

Không chỉ kiểm tra archive có đủ file. Chủ nghiệp vụ cần thử các truy vấn thực tế:

- Tìm hóa đơn theo số, khách hàng, pháp nhân và ngày.
- Mở hợp đồng và tất cả phụ lục/phê duyệt liên quan.
- Tìm một payment từ invoice và xem phân bổ.
- Tra cứu journal và chứng từ nguồn.
- Tìm record bằng ID cũ từ ERP mới.
- Xuất hồ sơ theo yêu cầu kiểm toán và kiểm tra manifest.

Ghi kết quả, thời gian, quyền người dùng, file mở được và liên kết có đầy đủ không.

## 18. Rehearsal, cutover và kiểm soát delta

### 18.1. Migration rehearsal

Chạy rehearsal trên môi trường thử với dữ liệu đại diện và quy trình gần production:

1. Extract theo đúng điều kiện lọc.
2. Profile, clean và transform.
3. Load vào target hoặc archive test.
4. Đối soát số lượng, giá trị, quan hệ và checksum.
5. Đo thời gian từng bước và throughput.
6. Ghi lỗi, sửa mapping/script và chạy lại.
7. Đánh giá thời gian cutover có nằm trong cửa sổ được duyệt không.

Rehearsal phải có batch ID/version rõ; không dùng một bản extract khác nhưng báo kết quả như cùng lần thử.

### 18.2. Full load và delta load

- **Full load:** trích xuất toàn bộ phạm vi đã chọn tại một thời điểm.
- **Delta load:** trích xuất thay đổi kể từ snapshot trước, dựa trên timestamp, sequence, change log hoặc CDC được kiểm chứng.

Delta phải xử lý cập nhật, xóa, trạng thái, quan hệ và sự kiện đến trễ. Nếu source system không có change tracking đáng tin cậy, cần chiến lược snapshot/compare hoặc freeze period. Không giả định cột last_updated luôn được cập nhật cho mọi thay đổi.

### 18.3. Freeze và cut-off

Trước cutover:

- Xác định thời điểm dừng nhập giao dịch hoặc chuyển sang chế độ hạn chế.
- Đóng batch/job và xử lý queue đang chạy.
- Chụp snapshot cuối, delta cuối và số kiểm soát.
- Ghi rõ múi giờ và thời điểm cutoff.
- Phân biệt ngày chứng từ, ngày nghiệp vụ và ngày ghi sổ.
- Có quy trình cho giao dịch phát sinh sau cutoff nhưng trước khi hệ mới mở.

### 18.4. Cutover checklist

1. Xác nhận migration/archive batch đã được owner phê duyệt.
2. Đóng hoặc giới hạn giao dịch nguồn theo runbook.
3. Extract delta cuối và khóa snapshot.
4. Load open transactions, opening balances và inventory.
5. Nạp hoặc xác minh archive batch, index và link.
6. Reconcile GL, AR/AP, bank, inventory, asset và intercompany.
7. Kiểm tra role, access, legal hold và retention.
8. Smoke test các quy trình mua, bán, kho, kế toán và tra cứu archive.
9. Chủ nghiệp vụ, Finance, Legal/Compliance và IT ký go/no-go theo phạm vi.
10. Mở hệ thống mới, giám sát giao dịch đầu tiên và đối soát sau mở.

### 18.5. Rollback và giao dịch sau cutover

Nếu phải quay lại hệ thống cũ, cần biết giao dịch nào đã phát sinh ở ERP mới, đã gửi tới WMS/bank/customer chưa và cách bảo toàn. Không thể chỉ bật lại legacy mà không reconcile delta. Archive batch đã nạp cần giữ ID để tránh ingest trùng khi chạy lại. Nếu không thể rollback dữ liệu an toàn, có thể cần forward-fix và điều chỉnh theo quy trình nghiệp vụ.

## 19. SIT/UAT cho migration và archive

### 19.1. Ma trận kiểm thử mẫu

| Test ID | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| MIG-01 | Migrate master data active | Đủ bản ghi hợp lệ, không trùng, đúng mapping và owner |
| MIG-02 | Migrate master inactive có open transaction | Bản ghi được giữ để tham chiếu nhưng không mở giao dịch trái policy |
| MIG-03 | Chuyển PO/SO partially fulfilled | Chỉ phần còn mở được tiếp tục; lịch sử phần đã xử lý truy vết được |
| MIG-04 | Chuyển AR/AP open items | Invoice, payment allocation, due date và open amount khớp |
| MIG-05 | Chuyển opening GL | Trial balance cân bằng theo legal entity/ledger/currency |
| MIG-06 | Chuyển inventory snapshot | Quantity/value theo SKU, location, owner, lot/serial khớp |
| MIG-07 | Chuyển tài sản cố định | Cost, depreciation, net book value và asset assignment khớp |
| MIG-08 | Delta load sau snapshot | Không mất cập nhật, không nhân đôi và xử lý delete/status đúng |
| ARC-01 | Archive invoice và attachment | File, metadata, source ID và checksum được giữ |
| ARC-02 | Tra cứu từ ERP mới sang archive | Mở đúng hồ sơ bằng source/archive reference |
| ARC-03 | Tìm kiếm theo customer/vendor/date/entity | Kết quả đúng phạm vi và đúng quyền |
| ARC-04 | Legal hold trước disposal | Job disposal dừng với record thuộc hold |
| ARC-05 | Hết retention và được phê duyệt | Disposal đúng phạm vi, có audit evidence |
| ARC-06 | User không có quyền tải hồ sơ hạn chế | Truy cập bị từ chối và log được ghi |
| ARC-07 | Checksum mismatch/object missing | Cảnh báo, batch không được accepted |
| ARC-08 | Export evidence package | Có manifest, file, metadata, quan hệ và checksum |
| CUT-01 | Rehearsal theo cửa sổ cutover | Thời gian, throughput và đối soát đạt mục tiêu |
| CUT-02 | Giao dịch phát sinh sát cutoff | Được phân loại vào đúng hệ thống/kỳ, không mất/trùng |

### 19.2. Kiểm thử quyền và retention

Không chỉ kiểm thử người dùng có quyền. Phải kiểm thử:

- User thuộc VN01 không xem hồ sơ SG01 nếu không được ủy quyền.
- Archive administrator quản lý storage nhưng không mặc nhiên đọc nội dung hạn chế.
- Legal/compliance chỉ xem phạm vi legal hold được giao.
- Export hàng loạt cần quyền và lý do phù hợp.
- Record đang hold không bị xóa bởi retention job.
- Record hết retention nhưng chưa có phê duyệt disposal vẫn được giữ.
- Khi gỡ hold, disposal chỉ diễn ra theo schedule được tính lại.

### 19.3. Tiêu chí nghiệm thu

1. Data inventory bao phủ nguồn, domain, owner, volume, trạng thái, classification và quyết định.
2. Mọi quyết định migrate/archive/legacy/dispose có lý do và người phê duyệt.
3. Open transaction và opening balance chuyển đầy đủ, không nhân đôi.
4. GL/subledger/inventory/asset/intercompany reconcile theo ngưỡng được duyệt.
5. Archive giữ nội dung, metadata, quan hệ và checksum; tìm kiếm được theo kịch bản.
6. Retention, legal hold, access và disposal được kiểm thử cả ca cho phép lẫn từ chối.
7. Legacy read-only có owner, thời hạn, quyền và kế hoạch đóng.
8. Migration rehearsal đạt thời gian, throughput và chất lượng.
9. Cutover có delta, freeze, số kiểm soát, go/no-go và phương án rollback/forward-fix.
10. Người dùng nghiệp vụ, Finance, Legal/Compliance, Audit và IT xác nhận phần trách nhiệm của mình.

## 20. Tình huống tổng hợp: chuyển ERP, archive lịch sử

### 20.1. Bối cảnh giả định

Doanh nghiệp An Phú có hai pháp nhân VN01 và SG01, đang thay ERP cũ bằng ERP mới. Hệ thống legacy chứa:

- 18.000 khách hàng/nhà cung cấp, trong đó 6.000 bản ghi active.
- 420.000 PO, 1,2 triệu dòng PO trong 8 năm.
- 650.000 hóa đơn AR/AP, phần lớn đã thanh toán.
- 90.000 dòng journal theo tháng/kỳ.
- Tồn kho ở 4 kho, có lot/serial và hàng đang chuyển.
- 2,4 triệu file PDF/ảnh chứng từ và audit log.
- Một số hợp đồng đang tranh chấp; Legal đã phát hành legal hold cho phạm vi cụ thể.

Ban dự án muốn cutover vào cuối tháng 6/2027. Các con số là giả định, không phải dữ liệu doanh nghiệp thật.

### 20.2. Quyết định phạm vi minh họa

| Nhóm | Quyết định đề xuất | Lý do/điều kiện |
|---|---|---|
| Customer/vendor active | Migrate | Làm sạch, deduplicate, owner xác nhận |
| Customer/vendor inactive có AR/AP hoặc claim mở | Migrate subset | Cần tiếp tục thu/chi hoặc xử lý claim |
| PO/SO open/partially fulfilled | Migrate phần còn mở | ERP mới phải tiếp tục thực hiện |
| PO/SO closed | Archive | Giữ hồ sơ, link line, GR/delivery, invoice |
| AR/AP open | Migrate open items | Giữ invoice, payment allocation, due date và currency |
| AR/AP settled | Archive hoặc summarize | Không cần tiếp tục thanh toán nhưng phải tra cứu |
| GL | Migrate opening balance; archive journal lịch sử | Giữ sổ mới cân bằng và tra cứu kỳ cũ |
| Inventory on-hand/in-transit | Migrate snapshot | Cần tiếp tục xuất/nhập và valuation |
| Inventory movement đã đóng | Archive hoặc summarize | Truy xuất lịch sử theo SKU/kho/lô |
| Attachment | Migrate/link với giao dịch mở; archive phần đã đóng | Giữ hồ sơ gắn chứng từ và retention |
| Audit log | Archive theo classification/retention | Bảo toàn bằng chứng |
| Record hết mục đích, không hold | Dispose khi đủ điều kiện | Có owner và phê duyệt |

### 20.3. Xử lý legal hold

Các hợp đồng đang tranh chấp được gắn hold trước khi archive/disposal. Hệ thống phải:

- Xác định hợp đồng, phụ lục, hóa đơn, thanh toán, email/hồ sơ liên quan trong phạm vi hold.
- Bảo toàn bản gốc và metadata.
- Chặn job xóa và ghi audit mỗi lần truy cập/export.
- Cho phép Legal tìm và xuất bộ hồ sơ liên quan.
- Chỉ gỡ hold theo phê duyệt; sau đó đánh giá retention còn lại.

Không archive một mình hợp đồng mà bỏ các chứng từ giao dịch có liên quan nếu phạm vi hold yêu cầu bảo toàn toàn bộ chuỗi.

### 20.4. Đối soát cutover

Trước khi mở ERP mới, dự án cần:

- Trial balance VN01/SG01 cân bằng theo ledger/currency.
- AR/AP open item khớp tài khoản kiểm soát GL.
- Tồn kho theo SKU/kho/owner/lot/serial khớp kiểm kê và valuation.
- PO/SO open quantity/value khớp phần còn lại ở legacy.
- Tài sản, khấu hao, WIP và intercompany được xác nhận.
- Archive batch đủ file/metadata, checksum pass và tìm kiếm được.
- Legal hold không bị disposal job tác động.

### 20.5. Kết quả cần ký

Finance ký opening balances và subledger; Operations ký tồn và giao dịch mở; Procurement/Sales ký PO/SO còn lại; Legal/Compliance ký retention/hold; IT ký technical load, archive integrity và access; Steering Committee quyết định go/no-go theo tiêu chí đã duyệt.

## 21. Bài tập tự thực hành

**Tình huống giả định:** Công ty Minh Long thay ERP cho hai pháp nhân. Hệ thống cũ có:

- 12.000 customer/vendor records, 4.000 active.
- 75.000 PO, 9.000 PO còn mở hoặc nhận hàng một phần.
- 110.000 hóa đơn AP/AR, 8.000 hóa đơn còn số dư.
- 6 năm journal và trial balance.
- 3 kho có tồn theo lot; có hàng đang chuyển giữa hai kho.
- 400.000 tệp đính kèm, trong đó một phần liên quan hợp đồng đang tranh chấp.
- Một số dữ liệu log kỹ thuật và audit log được lưu chung một thư mục.

Ban dự án muốn chỉ giữ dữ liệu lịch sử trong 18 tháng trên ERP mới, còn dữ liệu cũ archive. Ngày cutover dự kiến 30/09/2027. Legal chưa xác nhận thời hạn lưu cho hợp đồng tranh chấp; Finance yêu cầu đối soát chi tiết công nợ và tồn.

**Yêu cầu:**

1. Phân loại từng nhóm dữ liệu thành migrate, archive, legacy read-only hoặc dispose; nêu rõ ngoại lệ theo trạng thái.
2. Xác định dữ liệu tối thiểu cần migrate cho customer/vendor, PO, AP/AR, GL, inventory và tài sản nếu có.
3. Đề xuất cách xử lý 18 tháng lịch sử trên ERP mới và các giao dịch đã đóng cũ hơn.
4. Nêu cách bảo toàn hợp đồng tranh chấp và các file/audit evidence liên quan.
5. Thiết kế metadata archive tối thiểu và 5 truy vấn người dùng cần thực hiện.
6. Lập số kiểm soát đối soát cho PO, AP/AR, GL, inventory và attachment.
7. Nêu 6 test SIT/UAT gồm quyền truy cập, legal hold, checksum, delta load và giao dịch sát cutoff.
8. Đề xuất tiêu chí go/no-go và cách xử lý nếu rehearsal không hoàn thành trong cửa sổ cutover.

### 21.1. Gợi ý tự đối chiếu

- Migrate 4.000 master active và các bản ghi inactive được tham chiếu bởi open item/PO; không nạp toàn bộ 12.000 nếu không cần.
- Migrate 9.000 PO mở/nhận một phần với số lượng/giá trị còn lại và lịch sử cần tiếp tục; PO đã đóng có thể archive.
- Migrate 8.000 invoice còn số dư với payment allocation và due date; hóa đơn đã tất toán archive theo retention.
- Migrate trial balance/opening balance và chi tiết AR/AP; archive journal lịch sử theo policy.
- Migrate tồn cutover theo SKU, kho, lot, owner, in-transit và valuation; movement đã đóng archive.
- Cửa sổ 18 tháng trên ERP mới là preference của dự án, phải kiểm tra nhu cầu đổi trả, bảo hành, báo cáo và pháp lý; không dùng nó để cắt dữ liệu bị hold hoặc còn nghĩa vụ.
- Hợp đồng tranh chấp và hồ sơ liên quan phải được legal hold; retention/disposal chỉ thực hiện sau khi Legal gỡ hold.
- Archive metadata gồm source ID, archive ID, pháp nhân, document type/number, ngày, customer/vendor, transaction reference, checksum, retention class, hold status và access classification.
- Số kiểm soát gồm count, quantity/value, open balance, trial balance, stock value/quantity, attachment count/bytes/checksum và orphan link.
- Nếu rehearsal không đạt cửa sổ cutover, phân tích bottleneck, tăng throughput/parallelization nếu an toàn, thu hẹp scope có phê duyệt hoặc đổi ngày cutover; không bỏ qua đối soát trọng yếu để giữ lịch.

## 22. Checklist quyết định migrate/archive và nghiệm thu

### Data discovery và phân loại

- [ ] Có inventory cho mọi nguồn dữ liệu thuộc phạm vi, gồm bảng, API, file, log và attachment.
- [ ] Mỗi domain có owner, steward, classification, volume, date range và status profile.
- [ ] Đã phân biệt master data, open transaction, opening balance, closed history, attachment và audit log.
- [ ] Có quyết định migrate/archive/legacy read-only/dispose theo trạng thái và mục đích.
- [ ] Cửa sổ lịch sử có căn cứ vận hành, báo cáo và pháp lý; không chỉ dựa trên sở thích.

### Retention và archive

- [ ] Retention schedule có record class, trigger event, owner và ngày xem xét disposal.
- [ ] Legal hold được nhận diện và chặn disposal.
- [ ] Archive giữ bản gốc, metadata, quan hệ và checksum theo yêu cầu.
- [ ] Có catalog/search, quyền truy cập và audit trail.
- [ ] Có backup/DR, integrity check và export evidence.
- [ ] Legacy read-only có thời hạn, owner, access control và kế hoạch đóng.
- [ ] Disposal có danh sách, phê duyệt, thực thi và biên bản.

### Migration và đối soát

- [ ] Mapping giữ source ID, target/archive ID, transformation version và lineage.
- [ ] Open transactions chuyển đúng phần còn mở, không nạp lại phần đã hoàn tất.
- [ ] Opening balances không bị trùng với subledger detail.
- [ ] AR/AP, GL, bank, inventory, asset, WIP và intercompany reconcile.
- [ ] Attachment và relationship không bị orphan/missing.
- [ ] Delta load, cutoff, timezone và late-arriving transaction được kiểm thử.
- [ ] Rehearsal đạt throughput và cửa sổ thời gian được duyệt.

### Nghiệm thu và vận hành

- [ ] SIT/UAT có ca positive, negative, access, legal hold, retention và integrity.
- [ ] Người dùng nghiệp vụ tìm được hồ sơ theo kịch bản thực tế.
- [ ] Finance, Operations, Legal/Compliance, Audit và IT ký phần trách nhiệm.
- [ ] Cutover có freeze, delta, số kiểm soát, go/no-go và rollback/forward-fix.
- [ ] Có owner, SLA, monitoring, incident runbook và lịch rà soát archive.

**Kết quả cần đạt** là ERP mới chỉ chứa dữ liệu cần cho hoạt động hiện tại và các quy trình được xác định; dữ liệu lịch sử được lưu ở nơi có thể tìm kiếm, bảo toàn và kiểm soát; mọi quyết định lưu/chuyển/xóa có owner, căn cứ và bằng chứng; và cutover có thể chứng minh dữ liệu đã chuyển đúng, đủ, không trùng và không làm mất nghĩa vụ hoặc lịch sử cần thiết.
