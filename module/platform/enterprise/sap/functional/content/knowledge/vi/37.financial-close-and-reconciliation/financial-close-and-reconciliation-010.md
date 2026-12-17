# Lưu bằng chứng đối chiếu cùng giải thích các chênh lệch còn tồn tại

> **Phạm vi:** Bài thuộc **SAP_FUNCTIONAL**, chương **Đối chiếu và khóa sổ**. Trọng tâm là cách lập, lưu và phê duyệt **bộ bằng chứng đối chiếu** giữa FI/GL và các phân hệ SAP như SD, MM, PP, CO, AR/AP, ngân hàng; cách mô tả **chênh lệch còn tồn tại ở thời điểm khóa sổ** sao cho người kiểm tra độc lập có thể tái dựng kết quả, hiểu nguyên nhân, biết ai chịu trách nhiệm và hành động tiếp theo. Tên transaction, ứng dụng Fiori, quyền dữ liệu, cấu trúc ledger và quy trình khóa sổ phụ thuộc SAP ECC/S/4HANA và chính sách từng doanh nghiệp.

## 1. Mục tiêu và đầu ra của bài học

Sau bài học, người thực hiện SAP Functional có thể:

1. Xác định **đối tượng cần đối chiếu, cùng phạm vi dữ liệu và ngày chốt** trước khi so số.
2. Truy ngược số dư tổng hợp đến **chứng từ nguồn, dòng hạch toán, lịch sử thay đổi và trạng thái xử lý** để giải thích từng chênh lệch.
3. Tạo **evidence package** đầy đủ: nguồn dữ liệu, snapshot, số liệu tính lại, chứng từ, phương pháp đối chiếu, biến động, người lập–soát xét–phê duyệt.
4. Phân loại **reconciling items** thành khác biệt phạm vi, thời điểm, số lượng/giá trị, định khoản, master data, tích hợp, đánh giá ngoại tệ và sai lệch chưa xác định.
5. Duy trì **danh sách chênh lệch còn mở** có mã duy nhất, số tiền, tuổi nợ, mức độ rủi ro, chủ sở hữu, nguyên nhân hoặc giả thuyết, thời hạn, biện pháp kiểm soát và bằng chứng đóng.
6. Phân biệt **chênh lệch đã giải thích**, **chênh lệch đã điều chỉnh trên sổ**, **chênh lệch chờ xử lý** và **chênh lệch chưa tìm được nguyên nhân**; không tùy ý gộp các trạng thái này.
7. Thiết kế kiểm thử UAT, quy trình phê duyệt ngoại lệ và bàn giao hồ sơ phục vụ đóng kỳ, đối soát liên phân hệ và kiểm toán.

**Thông điệp nghiệp vụ:** đối chiếu thành công không nhất thiết đồng nghĩa **chênh lệch bằng 0 ngay tại kỳ đóng**. Nếu chênh lệch còn tồn tại, cần chứng minh đã xác định/đang xác định được nguyên nhân, đánh giá ảnh hưởng, có người chịu trách nhiệm và kiểm soát thích hợp. Việc chấp nhận một khoản còn mở phải theo thẩm quyền/chính sách, đặc biệt với khoản trọng yếu hoặc dấu hiệu sai phạm.

## 2. Các thuật ngữ cần phân biệt

| Thuật ngữ | Ý nghĩa khi khóa sổ | Điều không được suy diễn |
| --- | --- | --- |
| **Reconciliation / đối chiếu** | So hai hoặc nhiều nguồn số liệu cùng phạm vi để tìm sai khác | Hai tổng bằng nhau không chứng minh từng dòng đều chính xác |
| **Supporting evidence** | Chứng cứ có thể kiểm tra lại: báo cáo, log, tài liệu gốc, chứng từ SAP, phép tính | Ảnh màn hình một tổng số không thay thế danh sách dòng và tiêu chí lọc |
| **Reconciliation difference** | Sai khác giữa hai kết quả sau khi đã định nghĩa chung đơn vị/phạm vi | Không phải mọi khác biệt đều là lỗi cần hạch toán |
| **Reconciling item** | Một khoản mục cụ thể dùng giải thích toàn bộ hoặc một phần sai khác | Không được đưa cùng một khoản vào hai nhóm để làm báo cáo khớp |
| **Timing / cut-off item** | Hai nguồn ghi nhận ở mốc thời gian khác nhau hoặc một báo cáo chạy thiếu ngày | Không được tự động dời posting date để xóa chênh |
| **Accounting adjustment** | Bút toán/sửa chứng từ được phê duyệt và có reference | Chỉ được ghi khi có căn cứ kế toán, không phải vì muốn ép bảng bằng 0 |
| **Open difference** | Chênh lệch vẫn tồn tại sau đối chiếu hoặc chưa được xử lý/giải thích đủ ở thời điểm chốt | “Đã giao xử lý” chưa phải “đã đóng” |
| **Explained open item** | Nguyên nhân, chứng cứ và phương án xử lý đã xác định, tác động vẫn còn | Đã giải thích không đồng nghĩa được phép bỏ qua |
| **Unexplained difference** | Chưa đủ bằng chứng để kết luận nguyên nhân | Không đặt tên “do thời gian” khi chưa có chứng từ chứng minh |
| **Sign-off / phê duyệt** | Người được ủy quyền xác nhận phạm vi, chất lượng bằng chứng và ngoại lệ | Không phải đồng ý rằng mọi chênh lệch còn mở đều đúng |
| **Reopen / reopen reconciliation** | Mở lại hồ sơ vì có posting, tài liệu hoặc phát hiện mới | Không xóa phiên bản bằng chứng đã phê duyệt trước đó |

Một hồ sơ tốt phải tách được **status của công việc** (đang điều tra, chờ phê duyệt, đã hoàn tất) và **tình trạng kế toán** (đã điều chỉnh, chưa điều chỉnh, khoản thời gian hợp lệ, chưa rõ nguyên nhân). Hai chiều này không thay thế nhau.

## 3. Những đối tượng thường phải đối chiếu trong SAP

| Luồng / đối tượng | Nguồn A | Nguồn B | Khóa nối và điểm dễ lệch |
| --- | --- | --- | --- |
| **FI tổng hợp ↔ AR** | G/L reconciliation account và journal lines | Customer open/cleared items | Company code, ledger, fiscal year, BP, special G/L, posting/clearing date |
| **FI tổng hợp ↔ AP** | Supplier reconciliation G/L và FI postings | Vendor open/cleared items | Supplier, company code, account, special G/L, credit memo, payment |
| **GR/IR MM ↔ FI** | PO history, goods receipts/invoices/returns và số còn unmatched | G/L GR/IR balance và FI lines | PO/item, material document, invoice document, company, posting date |
| **Inventory MM ↔ FI** | Stock quantity/value hoặc material ledger theo valuation | Inventory G/L và accounting journal | Material, plant, valuation area/type, quantity/UoM, period |
| **SD billing ↔ FI** | Billing list, cancellation/credit memo, accounting transfer status | Revenue, tax, AR lines trong FI | Billing number/item, accounting reference, payer, company, currency |
| **SD delivery/PGI ↔ FI/CO** | Outbound delivery, material document, goods issue/reversal | Inventory/COGS postings và cost assignment | Delivery/item, movement, valuation, date, profit center |
| **PP/CO production ↔ FI** | Production order, confirmations, GI/GR, WIP/variance | Actual postings, WIP/settlement và G/L | Order number, cost element/G/L, settlement period, ledger |
| **Bank statement ↔ FI** | Sao kê ngân hàng theo account, value date | Bank G/L, bank clearing, payment postings | Bank reference, amount, currency, posting date, uncleared items |
| **Intercompany** | AR/revenue hoặc intercompany billing của công ty A | AP/cost hoặc invoice của công ty B | Đối tác IC, document reference, company pair, tỷ giá, kỳ |
| **Tax** | Báo cáo thuế, invoice tax, credit memo, điều chỉnh | G/L thuế đầu vào/đầu ra và tài khoản liên quan | Tax code, tax date, posting date, tax jurisdiction, kỳ |
| **Foreign currency valuation** | Open items/monetary G/L balances tại valuation key date | FI valuation postings, reversal/delta, FX G/L | Currency type, ledger, rate type, date, valuation run |

**Không dùng một báo cáo duy nhất làm “nguồn đúng” cho tất cả đối tượng.** Với SAP S/4HANA, dữ liệu FI và CO có thể được phản ánh trong Universal Journal, nhưng vẫn phải kiểm tra ngữ nghĩa và phạm vi của từng báo cáo ứng dụng. Với hệ thống ECC, có thể có khác biệt về cấu trúc lưu và luồng tích hợp. Người học cần xác định **mục tiêu đối chiếu và authoritative source** cho từng assertion: số lượng, giá trị, kỳ hoặc trạng thái clearing.

### 3.1. Các khóa chứng từ cần giữ để truy vết

- **FI:** company code, fiscal year, accounting document, line item, ledger, G/L, posting date, document currency, local/parallel currency, debit/credit indicator.
- **AR/AP:** customer/vendor, reconciliation G/L, special G/L indicator nếu có, invoice reference, assignment, clearing document/date và open-item status **tại ngày chốt**.
- **MM:** material document + fiscal year + item, purchase order/item, goods movement, plant, valuation area, batch nếu có, invoice verification document, posting date.
- **SD:** sales order/item, delivery/item, goods issue status, billing/item, cancellation/reference và accounting transfer.
- **PP/CO:** production order, cost object, confirmations, material movements, WIP/variance và settlement reference.
- **Bank:** company code, house bank/account, statement number, bank reference, value date, posting document, clearing/reference và số tiền.
- **Valuation/period close:** valuation run ID, accounting principle/ledger, currency type, key date, posting date, document number, reversal hoặc delta history.

Khi một hóa đơn có nhiều dòng hoặc một order tạo nhiều delivery/billing, phải so ở **cấp item và quan hệ tham chiếu** trước khi cộng tổng. Chỉ dùng mã chứng từ không kèm company code/năm tài chính có thể dẫn đến ghép sai.

## 4. Quy trình lập hồ sơ đối chiếu và quản lý chênh lệch

```mermaid
flowchart TD
  A["Chốt scope: company, ledger, period, currency, account, entity"] --> B["Trích nguồn A/B tại cut-off đã thống nhất"]
  B --> C["Lưu snapshot, variant, timestamp, row count và tổng kiểm soát"]
  C --> D["Chuẩn hóa khóa, dấu Nợ/Có, currency, UoM, phạm vi"]
  D --> E["So total và đối chiếu theo từng chứng từ/item"]
  E --> F{"Có chênh lệch?"}
  F -- "Không" --> G["Lưu chứng cứ khớp và review độc lập"]
  F -- "Có" --> H["Ghi từng reconciling item: amount, reference, nguyên nhân"]
  H --> I{"Đã có bằng chứng xác định nguyên nhân?"}
  I -- "Có" --> J["Xác định xử lý: sửa báo cáo, cut-off, posting, tiếp tục theo dõi"]
  I -- "Chưa" --> K["Gán owner, SLA, rủi ro, phương án kiểm soát và điều tra"]
  J --> L["Kiểm tra lại số sau xử lý hoặc xác nhận tồn đọng"]
  K --> L
  L --> M["Phê duyệt ngoại lệ, sign-off và lưu version hồ sơ"]
  G --> M
  M --> N["Theo dõi aging, kỳ sau, đóng khi chứng cứ đầy đủ"]
```

Quy trình nên có một **record/ID đối chiếu** duy nhất cho mỗi tổ hợp kỳ–company–account–ledger–scope. Đối chiếu lại do đổi báo cáo hoặc bổ sung posting phải mang **version mới**, không âm thầm thay số của bản đã được review.

## 5. Khóa phạm vi đối chiếu trước khi xuất dữ liệu

### 5.1. Bộ tham số tối thiểu

| Tham số | Ví dụ cho thực hành | Tại sao phải ghi |
| --- | --- | --- |
| **Company code** | 1000 | Tránh trộn hai pháp nhân |
| **Fiscal year / period** | 2027 / 03 | Xác định kỳ báo cáo |
| **Cut-off posting date** | 31/03/2027 | Phân biệt giao dịch phát sinh trước/sau ngày khóa |
| **Ledger / accounting principle** | Ledger chính theo thiết kế | Tránh cộng hai ledger/đồng tiền song song |
| **Currency** | VND, local currency | Bắt buộc so cùng loại tiền và cách làm tròn |
| **Account / đối tượng** | GR/IR G/L, PO scope theo plant/company | Chỉ so những nguồn có cùng ngữ nghĩa |
| **Report/variant** | Tên báo cáo, biến thể và điều kiện lọc | Cùng một nguồn có thể trả số khác khi variant đổi |
| **Run timestamp** | Ngày/giờ chạy và múi giờ được ghi rõ | Phát hiện báo cáo chạy trước khi batch posting hoàn tất |
| **Posting status** | Posted, reversed, parked hoặc chưa post | Không tính chứng từ chưa ghi sổ như đã vào FI |
| **Open as of date** | Open items tại 31/03/2027 | Không suy open tại ngày chốt từ trạng thái hiện tại |

**Thống nhất dấu:** trong bảng đối soát GR/IR, có thể quy ước **số dư Có biểu diễn bằng số dương** để thuận đọc nghĩa vụ. Trong AR có thể quy ước **số dư Nợ là số dương**. Ghi rõ quy ước này cho từng báo cáo; nếu một bên theo credit-positive, bên kia theo debit-positive, phải chuẩn hóa trước khi tính chênh.

### 5.2. Các bẫy phổ biến của phạm vi

- Báo cáo **FI** chạy theo posting date 31/03 nhưng báo cáo **MM** chỉ đến 30/03.
- Một nguồn dùng **document date** thay cho posting date, làm số cuối kỳ khác dù chứng từ cùng tháng.
- So **local currency** của FI với **document currency** của invoice mà không quy đổi; bỏ qua parallel currency hoặc tỷ giá đánh giá cuối kỳ.
- Lọc **chứng từ chưa đảo** ở nguồn A nhưng nguồn B đã cộng cả reversal, credit memo hoặc return.
- Báo cáo AR/AP không bao gồm **special G/L** trong khi tổng G/L bao gồm cả tài khoản đặc biệt, hoặc ngược lại.
- So **stock quantity** ở MM với **inventory value** ở FI mà không có đơn giá/valuation scope tương ứng.
- Dùng open-item report của **ngày chạy** để khẳng định trạng thái **ngày chốt**, dù invoice đã được cleared ở kỳ sau.
- Ghép PO/item sai khi một GR hoặc invoice được chia làm nhiều dòng, làm mất cặp đối ứng.

**Quy tắc:** trước khi ghi “chênh lệch 5 triệu”, hồ sơ phải nêu rõ **A là gì, B là gì, cùng phạm vi nào, đơn vị nào, dấu nào, thời điểm nào**.

## 6. Bằng chứng nào phải lưu và lưu đến mức chi tiết nào?

### 6.1. Bộ bằng chứng có thể tái dựng

| Nhóm bằng chứng | Nội dung tối thiểu | Ví dụ |
| --- | --- | --- |
| **Định nghĩa scope** | Mục tiêu, company, kỳ, ledger, account, currency, variant và loại trạng thái | Thẻ đối chiếu GR/IR company 1000, period 03 |
| **Nguồn A gốc** | Kết quả chạy báo cáo/danh sách chứng từ, filters, timestamp, tổng và số dòng | PO history với key và posting dates |
| **Nguồn B gốc** | Kết quả FI G/L/open-item hoặc account journal, cùng tiêu chí | G/L line-item list cho GR/IR |
| **Mapping/logic** | Các khóa join, chuẩn hóa dấu, quy đổi UoM/currency, exclude/include và lý do | Map PO/item ↔ FI reference, signs |
| **Working paper** | Tính tổng A/B, từng khoản sai lệch, giải thích/các phép tính | Bảng tổng 120 – 110 = 10 triệu |
| **Source documents** | Hóa đơn, PO, GR, accounting documents, clearing, statement, log | Material document có ngày 31/03 |
| **Exception register** | Chênh lệch còn mở, owner, status, aging, risk, hành động và hạn | EX-2027-03-002 |
| **Approval evidence** | Người lập, reviewer độc lập, người phê duyệt ngoại lệ, thời điểm, quyết định | Reviewer sign-off và condition |
| **Follow-up** | Nhật ký cập nhật sau khóa sổ, ảnh hưởng kỳ sau và chứng cứ đóng | Re-extract và journal reference khi đã xử lý |

Chứng cứ gốc nên đủ để người soát xét kiểm tra **từ tổng đến từng dòng**, nhưng phải cân bằng với quyền truy cập và bảo mật. Đối với dữ liệu chứa tên khách hàng, số tài khoản ngân hàng hoặc thông tin nhạy cảm, sử dụng kho lưu có phân quyền và chỉ thu thập trường thực sự phục vụ đối chiếu.

### 6.2. Cách đặt tên, phiên bản và liên kết file

Dùng quy ước nhất quán, chẳng hạn:

```text
<period>_<company>_<recon-id>_<source>_<scope>_<version>.<ext>

2027-03_1000_GRIR-R01_FI-GL_asof-20270331_v01.csv
2027-03_1000_GRIR-R01_MM-POHIST_asof-20270331_v01.csv
2027-03_1000_GRIR-R01_WORKPAPER_v01.xlsx
2027-03_1000_GRIR-R01_EXCEPTION-REGISTER_v01.xlsx
2027-03_1000_GRIR-R01_REVIEW-SIGNOFF_v01.pdf
```

Các tên trên chỉ là minh họa **quy ước đặt tên**, không bắt buộc dùng đúng các định dạng. Với hệ thống quản lý tài liệu, có thể lưu file theo **document ID** và liên kết record thay vì dùng tên dài. Điều quan trọng là **ID ổn định, phiên bản, dữ liệu đầu vào và quyết định phê duyệt** có thể truy vết.

**Bảo toàn tính toàn vẹn:** nếu công cụ lưu trữ hỗ trợ, ghi checksum/hash, lịch sử phiên bản, audit log và chế độ chỉ đọc sau phê duyệt. Nếu không có hash, dùng các cơ chế kiểm soát sẵn có: versioning, retention, quyền chỉnh sửa, timestamp và liên kết đến báo cáo gốc. Không tuyên bố ảnh chụp màn hình có tính bất biến nếu người dùng vẫn có thể sửa file sau đó.

### 6.3. Một ảnh màn hình như thế nào là đủ?

Ảnh có **số tổng** thường chỉ là bằng chứng phụ. Muốn tái dựng, cần kèm **điều kiện lọc**, **ngày–giờ**, **company/ledger**, **số dòng** và bản xuất danh sách chi tiết hoặc tham chiếu truy cập có thể kiểm chứng. Nếu giao diện chỉ hiển thị một phần dữ liệu vì phân trang, chụp trang đầu không thể chứng minh toàn bộ số dư.

## 7. Sổ theo dõi chênh lệch còn tồn tại (Exception Register)

Mỗi khoản chênh lệch phải có **mã riêng** và không bị xóa khi qua kỳ mới. Nếu nguyên nhân chưa rõ, ghi “chưa xác định” cùng **giả thuyết** và kế hoạch điều tra, không thay bằng giải thích chắc chắn chưa có chứng cứ.

### 7.1. Các trường dữ liệu tối thiểu

| Trường | Mục đích | Ví dụ |
| --- | --- | --- |
| **Exception ID** | Khóa chính không đổi qua version và kỳ carry-forward | EX-2027-03-002 |
| **Recon ID / period / company / ledger** | Biết khoản thuộc hồ sơ/kỳ/pháp nhân nào | GRIR-R01 / 2027-03 / 1000 |
| **Nguồn A/B và tham số** | Tái dựng chênh từ 2 nguồn | FI GL và MM PO history |
| **Amount, sign, currency** | Giá trị theo quy ước và exposure | +2.000.000 VND credit-positive |
| **Original source document keys** | Truy vết từng giao dịch | FI doc/year/item, PO/item nếu có |
| **Category** | Timing, scope, master, posting, interface, FX, unresolved | Chưa xác định |
| **Root cause / hypothesis** | Kết luận có chứng cứ hoặc nghi vấn tạm thời | “Chưa tìm được PO reference” |
| **Evidence reference / version** | Liên kết chứng cứ hỗ trợ | FI-GL-v02, line 125 |
| **Owner và reviewer** | Người điều tra và người thẩm định | FI-GL owner / MM lead |
| **Materiality/risk rating** | Xác định mức ưu tiên và quyết định tiếp tục đóng kỳ | Medium theo policy |
| **Opened date, due date, aging** | Theo dõi tồn đọng | 01/04/2027, due 03/04 |
| **Status, next action, blocking reason** | Biết công việc đang ở đâu | Investigating / truy nguồn posting |
| **Decision / approver** | Chấp nhận ngoại lệ hay yêu cầu sửa | Đang chờ review |
| **Resolution doc, closed date** | Bằng chứng đã xử lý | Chỉ điền khi có kết quả |
| **Carry-forward reference** | Giữ lịch sử qua tháng nếu còn open | Liên kết kỳ 04/2027 |

Nếu khoản chênh lệch gồm **nhiều chứng từ độc lập**, ưu tiên mở các line items riêng với nguồn gốc từng dòng; chỉ gộp theo quy tắc có chứng cứ và reviewer đồng ý. Cấm bù một khoản dương và một khoản âm từ hai nguyên nhân khác nhau rồi trình bày số ròng 0 để che rủi ro.

### 7.2. Bộ trạng thái đề xuất

| Trạng thái | Nghĩa | Khi nào chuyển |
| --- | --- | --- |
| **New** | Mới phát hiện chênh | Đã lưu được số A, B, delta và phạm vi |
| **Investigating** | Đang kiểm tra, chưa kết luận | Có owner, timeline và giả thuyết |
| **Explained – Pending Action** | Đã chứng minh nguyên nhân, chưa xử lý xong | Đã có reference và phương án được review |
| **Pending Approval** | Cần phê duyệt bút toán/ngoại lệ hoặc kéo dài hạn | Đã có tác động, lựa chọn và bằng chứng |
| **Adjustment Posted – Pending Recheck** | Đã có chứng từ điều chỉnh nhưng chưa xác minh hiệu quả | Có FI/MM/reversal document thực tế |
| **Accepted Open for Close** | Ngoại lệ được người có thẩm quyền chấp nhận có điều kiện trong kỳ | Có đánh giá rủi ro, thời hạn, owner và approval |
| **Resolved** | Không còn chênh sau xử lý, hoặc đã chứng minh hai nguồn khớp với scope đúng | Re-run số liệu, delta 0 và reviewer xác nhận |
| **Carried Forward** | Chênh vẫn mở sang kỳ tiếp theo | Giữ ID, age và approval reference kỳ trước |

**“Resolved” khác “Accepted Open for Close”.** Khoản được chấp nhận giữ mở trong báo cáo kỳ này vẫn phải tồn tại trong register, tiếp tục tăng aging và có ngày xem xét lại cho đến khi giải quyết theo tiêu chí đã phê duyệt.

## 8. Viết giải thích chênh lệch sao cho kiểm tra độc lập được

Một lời giải thích phải trả lời: **chênh bao nhiêu, vì sao, chứng cứ nào chứng minh, đã hoặc sẽ làm gì, ảnh hưởng ở kỳ nào, ai chịu trách nhiệm, khi nào xác nhận lại?**

### 8.1. Khung giải trình chuẩn

```text
Exception ID: <mã>
Scope/key date: <company, ledger, account, currency, as-of date>
Observed difference: <A, B, A-B, dấu, đơn vị>
Classification: <scope / timing / posting / master / integration / unresolved>
Verified cause: <mô tả ngắn + chứng từ và dấu thời gian>; hoặc "chưa đủ bằng chứng"
Supporting evidence: <report version, filters, document IDs, FI/MM/SD keys>
Financial/operational impact: <balance sheet, P&L, tax, inventory, cash, kỳ>
Decision: <điều chỉnh / re-extract / tiếp tục theo dõi / nâng cấp>
Owner + due date: <người chịu trách nhiệm, hạn theo policy>
Approval: <người/cấp phê duyệt, ngày, quyết định>
Recheck: <ngày chạy lại, số mới, bằng chứng đóng nếu có>
```

### 8.2. So sánh hai cách viết

**Không đủ căn cứ:** “Sai 2 triệu do hệ thống SAP lệch, đợi kiểm tra.”

**Có thể kiểm chứng:** “Tại 31/03/2027, GR/IR G/L credit 120 triệu, PO history đủ ngày credit 118 triệu; còn **2 triệu credit** tại company 1000, ledger chính, account GR/IR. Dòng FI 2 triệu chưa truy được PO/item, chưa xác định nguyên nhân. FI GL owner phối hợp MM kiểm tra reference, manual/interface posting và reversal trước 03/04; chưa đề xuất bút toán. Reviewer xem xét mức trọng yếu và biện pháp khóa sổ; exception EX-2027-03-002 giữ trạng thái Investigating.”

Cách thứ hai **không tự kết luận nguyên nhân**, nhưng cho biết chứng cứ và trách nhiệm cụ thể; do đó giúp quản trị rủi ro tốt hơn.

### 8.3. Phân biệt ba loại kết luận

1. **Khác biệt do phạm vi được giải thích:** cùng dữ liệu nhưng hai báo cáo lọc khác nhau; cần chuẩn hóa scope, re-extract và lưu bằng chứng so lại. **Không tự ghi bút toán**.
2. **Khác biệt thời gian được chứng minh:** có chứng từ ở kỳ/ngày khác; xác minh cut-off, quyết định liệu cần điều chỉnh kế toán hay carry-forward. **Không tự đổi ngày posting**.
3. **Khác biệt sổ sách/nghiệp vụ thực sự:** có chứng cứ ghi sai/thiếu hoặc trùng, cần sửa nguồn, reversal hoặc journal đúng quyền và đúng kỳ, sau đó tái đối chiếu. **Không xóa lịch sử**.

Nếu chưa đủ dữ liệu để xếp vào ba loại, giữ **unexplained**; không dùng nhãn “timing difference” như lý do mặc định.

## 9. Ví dụ A — GR/IR đối chiếu FI và lịch sử PO

### 9.1. Dữ kiện đầu vào

Đây là **bài toán học tập**, không phải số liệu từ một hệ thống SAP cụ thể. Company code **1000**, kỳ **03/2027**, local currency **VND**, account GR/IR theo cấu hình thực tế của doanh nghiệp, ledger chính. Để thuận tính, quy ước **số dư Có GR/IR biểu diễn bằng số dương**. Hai báo cáo đều thuộc cùng tài khoản/phạm vi nghiệp vụ và không có khác biệt tỷ giá hay valuation trong ca.

| Nguồn dữ liệu | Ngày dữ liệu | Số dư Có GR/IR | Ghi chú |
| --- | --- | ---: | --- |
| FI G/L line item/balance | Tới **31/03/2027** | **120.000.000 VND** | Tổng đã post đúng scope |
| MM PO history bản xuất đầu | Chỉ tới **30/03/2027** | **110.000.000 VND** | Báo cáo thiếu ngày chốt cuối tháng |
| Material document GR bổ sung | Posted ngày **31/03/2027** | **8.000.000 VND credit** | Có PO/item và FI reference phù hợp |
| MM PO history bản xuất lại | Tới **31/03/2027** | **118.000.000 VND** | Đã gồm khoản 8 triệu và các chứng từ đủ kỳ |

Dòng GR ngày 31/03 là **khoản có bằng chứng**, không phải khoản “ghi thêm” để tạo cân đối. Giả định số dư trong MM là **GR chưa được invoice sau khi đã chuẩn hóa debit/credit** và mapping PO history–GR/IR theo thiết kế đối chiếu.

### 9.2. Phép tính và phân loại từng phần

```text
Chênh lệch ban đầu = FI GL - MM PO history đầu
                   = 120.000.000 - 110.000.000
                   = +10.000.000 VND

Khoản chứng minh do báo cáo thiếu ngày 31/03
                   = +8.000.000 VND

MM PO history sau re-extract
                   = 110.000.000 + 8.000.000
                   = 118.000.000 VND

Chênh lệch còn tồn tại
                   = 120.000.000 - 118.000.000
                   = +2.000.000 VND
```

| Khoản | Giá trị | Trạng thái | Chứng cứ/hành động |
| --- | ---: | --- | --- |
| Khoản 8 triệu bản xuất bỏ sót | **8.000.000 VND** | Resolved – phạm vi thời gian | FI material/accounting document ngày 31/03, PO history v02 |
| Khoản 2 triệu còn lại | **2.000.000 VND** | Investigating – chưa đủ chứng cứ nguyên nhân | Truy dòng FI/reference đến PO/GR/IR, assignment, reversals và interface |
| **Tổng chênh lệch ban đầu** | **10.000.000 VND** | Tách thành 8 triệu resolved + 2 triệu open | Không gộp cả 10 triệu vào loại “timing” |

**Ý nghĩa:** việc re-extract chứng minh **8 triệu** là khác biệt phạm vi báo cáo. Điều này **không** chứng minh **2 triệu** còn lại là lỗi sổ FI. Chưa được tự tạo bút toán Nợ/Có 2 triệu vào GR/IR để xóa sai khác; cần tìm chứng từ nguồn, kiểm tra định khoản và xin phê duyệt xử lý sau khi xác định nguyên nhân.

### 9.3. Mẫu exception còn mở

| Trường | Giá trị tại lúc chốt |
| --- | --- |
| Exception ID | **EX-2027-03-002** |
| Scope | Company 1000 / GRIR-R01 / kỳ 03-2027 / VND / ledger chính |
| Difference | **+2.000.000 VND**, FI credit lớn hơn MM |
| Current status | **Investigating**, chưa đóng |
| Verified evidence | FI GL v01: 120 triệu; PO history v02: 118 triệu; FI/PO detail references |
| Root cause | **Chưa xác định**; đang kiểm tra một số FI line không ghép được PO |
| Hypotheses | Sai reference/PO mapping, posting thiếu thông tin hoặc đảo chứng từ khác kỳ; chưa xác nhận |
| Owner | FI GL phối hợp MM Purchasing/Invoice Verification |
| Target | **03/04/2027**, theo thời hạn minh họa của ca |
| Interim control | Reviewer xem xét mức trọng yếu và khả năng ảnh hưởng cutoff, ghi rõ quyết định tiếp tục đóng kỳ hay escalate |
| Close condition | Có nguyên nhân/chứng từ xử lý, re-run FI/MM cùng scope; reviewer xác nhận kết quả |

Nếu chính sách không cho phép giữ chênh lệch 2 triệu ở kỳ này, hồ sơ phải được **escalate** và quyết định điều chỉnh/đóng kỳ thuộc người có thẩm quyền. Mẫu bài học không mặc định 2 triệu là “không trọng yếu”; materiality phải được lấy từ chính sách doanh nghiệp và đánh giá định tính.

## 10. Ví dụ B — Chênh do định nghĩa phạm vi AR

Tình huống này **độc lập** với GR/IR ở mục 9. Company code **1000**, kỳ **03/2027**, currency VND.

| Nguồn/bước | Số dư phải thu |
| --- | ---: |
| Tổng hợp FI nhóm tài khoản AR, gồm tài khoản reconciliation thường và special G/L thuộc phạm vi đã chọn | **640.000.000 VND** |
| Customer line-item report ban đầu chỉ lấy AR thông thường | **635.000.000 VND** |
| Open special G/L items thuộc cùng phạm vi, bị loại do variant | **5.000.000 VND** |
| Customer report sau khi mở rộng scope đúng | **640.000.000 VND** |

```text
Sai khác ban đầu = 640.000.000 - 635.000.000 = 5.000.000 VND
Khoản bị lọc     = 5.000.000 VND special G/L items
Sau chuẩn hóa    = 640.000.000 - (635.000.000 + 5.000.000)
                 = 0 VND
```

Nếu chứng từ special G/L thật sự nằm trong nhóm tài khoản FI được chọn, trường hợp này là **scope/selection mismatch** và được giải quyết bằng **điều kiện lọc đúng**, không bằng bút toán bổ sung. Cần lưu variant trước/sau, danh sách special G/L items và chữ ký reviewer. Nếu tài khoản special G/L thực tế **không** thuộc phạm vi đối chiếu AR thông thường, phải đổi cả **định nghĩa nguồn FI**, thay vì tự cộng bất kỳ tài khoản đặc biệt nào cho khớp.

**Thông điệp:** dấu hiệu **FI ≠ AR subledger** thường cần rà dữ liệu/chọn scope trước khi kết luận có journal sai. SAP thường có cơ chế kiểm soát posting trực tiếp vào reconciliation accounts; không mặc định người dùng có thể hoặc nên ghi journal thủ công vào đó.

## 11. Ví dụ C — Chênh ngân hàng cuối kỳ vẫn còn mở

Tình huống **độc lập** khác: tại 31/03/2027, sau khi quy đổi đúng VND và cùng bank account, **sao kê ngân hàng** ghi nhận số dư **100.000.000 VND**, trong khi **bank G/L trên FI** ghi nhận **98.000.000 VND**.

Chênh **+2.000.000 VND (statement − G/L)** được tìm thấy ở một khoản tiền vào tài khoản ngân hàng có **value date 31/03** nhưng **posting vào FI ngày 01/04**. Đây là bằng chứng cho khác biệt theo ngày; **không** khẳng định khoản tiền thuộc kỳ nào cho mục đích kế toán chỉ từ value date. Reviewer và FI phải đối chiếu bank statement line, transfer reference, posting date, bank clearing và chính sách cut-off để quyết định có cần adjustment hay thuyết minh/tạm giữ khoản mở.

| Nội dung | Bằng chứng cần lưu |
| --- | --- |
| Bank statement 31/03 | Statement ID, account, currency, balance và dòng +2 triệu |
| FI bank G/L as of 31/03 | Company, bank G/L, ledger, period, balance 98 triệu |
| Chứng từ FI 01/04 | Posting date, amount, bank reference, tài khoản đối ứng |
| Chênh cuối kỳ | 100 triệu − 98 triệu = **+2 triệu VND** |
| Quyết định | Theo cut-off policy và người phê duyệt; nếu chưa xử lý, ghi exception và target |
| Rà soát kỳ sau | Đối chiếu khi FI đã ghi đúng kỳ/quyết định, không ghi nhận thu tiền lần hai |

**Không tự coi khoản tiền đã vào bank statement là đã clear công nợ phải thu khách hàng.** Ghi nhận bank G/L, bank clearing và customer AR clearing là các bước có thể khác ngày/chứng từ.

## 12. Khi nào được ghi bút toán điều chỉnh?

| Kết quả điều tra | Hành động phù hợp | Hành động không phù hợp |
| --- | --- | --- |
| **Chênh vì report selection** | Sửa variant/mapping hoặc thống nhất scope, xuất lại và review | Ghi FI để ép báo cáo khớp |
| **Chênh do cutoff/timing thật** | Đánh giá chính sách kỳ, xem adjustment/accrual hợp lệ; carry-forward có phê duyệt nếu được phép | Đổi tùy tiện posting date hoặc sửa dữ liệu nguồn |
| **Sai master/account determination** | Sửa master/config có phê duyệt, xác định chứng từ ảnh hưởng, reversal/repost theo quy trình | Sửa account trong data table hoặc ghi journal chắp vá không xét nguồn |
| **Missing/duplicate MM/SD document** | Kiểm tra document flow, hoàn tất hoặc đảo chứng từ theo thẩm quyền | Tạo thêm material/billing document giả để “bù” |
| **Lệch tỷ giá/valuation** | Xem currency type, rate, valuation run, reversal/delta và FI journal | Hạch toán lại lãi/lỗ tỷ giá khi chưa kiểm tra prior valuation |
| **Intercompany mismatch** | Hai bên cùng xác nhận partner/period/reference, xử lý IC settlement theo quy trình | Một bên tự xóa số dư đối ứng |
| **Không xác định được nguyên nhân** | Giữ exception open, assign owner, đánh giá materiality/risk, escalate | Đánh dấu resolved hoặc mô tả chung chung “do SAP” |

Một adjustment hợp lệ cần có **mã yêu cầu, lý do, chứng từ nguồn, số tiền, account, kỳ, người lập/duyệt, journal/reversal reference và bằng chứng recheck**. Nếu posting được thực hiện sau kỳ đóng, cần ghi rõ **tác động đến số liệu đã báo cáo và quy trình điều chỉnh**. Việc đăng một journal vào G/L không tự chứng minh subledger/chi tiết MM–SD đã được sửa tương ứng.

## 13. Quản trị mức trọng yếu, aging và phê duyệt ngoại lệ

### 13.1. Materiality không chỉ là số tiền

Đánh giá rủi ro thường dựa trên **quy mô so với ngưỡng chính sách**, tuổi chênh, khả năng lặp lại, tài khoản nhạy cảm, tác động thuế, báo cáo quản trị, dấu hiệu fraud, nhiều company, kỳ đã khóa hoặc mức độ chắc chắn của chứng cứ. Không tự chọn ngưỡng 1 triệu hoặc 5 triệu làm chuẩn chung: mỗi doanh nghiệp cần xác nhận policy.

Ví dụ một khoản **50.000 VND** liên quan chứng từ ngân hàng có dấu hiệu sửa/xóa không được phép vẫn có thể cần escalation ngay vì **rủi ro định tính**, dù giá trị nhỏ.

### 13.2. Aging và bước kế tiếp

| Tuổi tồn đọng minh họa | Mục tiêu quản trị | Ví dụ hành động |
| --- | --- | --- |
| **0–2 ngày** | Xác minh scope, nguồn và owner | Thu thập báo cáo, match chứng từ, đăng exception |
| **3–5 ngày** | Kiểm tra nguyên nhân và phương án | FI/MM/SD đối chiếu log, đề xuất adjustment khi đủ căn cứ |
| **6–10 ngày** | Nâng cấp cho trưởng nhóm khi quá hạn | Cập nhật risk, tần suất theo dõi và kế hoạch xử lý |
| **Trên 10 ngày** | Xem xét ảnh hưởng kỳ sau và kiểm soát bù trừ | Kế hoạch khắc phục tận gốc, exception review cấp cao hơn |

Các mốc ở bảng chỉ để **minh họa workflow**, không phải SLA SAP hay yêu cầu kiểm toán phổ quát. Hệ thống thật phải áp dụng hạn và escalation theo mức trọng yếu, kỳ đóng sổ và chính sách phê duyệt.

### 13.3. Điều kiện chấp nhận “open for close”

Một exception chỉ được đánh dấu **Accepted Open for Close** nếu có đủ:

1. **Số tiền, dấu, đơn vị, phạm vi và ngày chốt** đã xác nhận.
2. **Evidence** xác định nguyên nhân hoặc mức độ chưa rõ và cuộc điều tra đã làm; không che thông tin thiếu.
3. Đánh giá **ảnh hưởng B/S, P&L, tax, inventory, AR/AP hoặc cash**, kể cả định tính và tính lặp lại.
4. Chủ sở hữu, **deadline**, biện pháp giảm rủi ro/kiểm soát tạm thời và escalation nếu quá hạn.
5. **Người có thẩm quyền** ghi quyết định rõ ràng: chấp nhận tạm thời, cần adjustment, hay không cho đóng kỳ.
6. Hồ sơ được lưu với **version, audit trail và liên kết carry-forward**. Khoản vẫn mở không bị ẩn khỏi dashboard aging.

Không nhầm **sign-off kỹ thuật của người soát xét** với quyết định **cho phép khóa sổ** của người chịu trách nhiệm kế toán/tài chính. Chữ ký chỉ có giá trị trong phạm vi trách nhiệm được giao.

## 14. Vai trò, kiểm soát độc lập và quy trình đóng kỳ

| Vai trò | Công việc | Bằng chứng |
| --- | --- | --- |
| **FI/GL owner** | Chốt số FI, chạy đối chiếu, tạo register, đề xuất điều chỉnh | G/L report, journal, working paper, exception list |
| **AR/AP owner** | Giải thích invoice, payment, clearing, special G/L và công nợ | BP line items, clearing docs, bank references |
| **MM/Inventory owner** | Cung cấp GR/IR, material documents, stock/valuation | PO history, GR/IR analysis, stock reports |
| **SD/Billing owner** | Đối soát giao hàng, billing, revenue, tax và FI transfer | Document flow, billing status, references |
| **PP/CO owner** | Giải thích WIP, actual cost, variances, settlement | Order history, cost/settlement docs |
| **Bank/Treasury** | Sao kê, bank clearing, payment matching | Statement, bank journal, cash positions |
| **Independent reviewer** | Tái tính tổng, test nguồn, challenge nguyên nhân, soat variance và risk | Review comments, sign-off hoặc yêu cầu bổ sung |
| **Finance close approver** | Quyết định chấp nhận ngoại lệ, adjustment và close gate | Approval record có thời gian/điều kiện |
| **SAP Functional/Security** | Phân tích mapping/config, log tích hợp, quyền và các biến thể báo cáo | Cấu hình/version, change request, UAT |

Người **chuẩn bị** không nên tự đóng và tự phê duyệt exception rủi ro cao. Đối với kế toán cuối kỳ, tính độc lập/SoD thực tế phụ thuộc tổ chức, nhưng phải kiểm soát xung đột quyền **tạo chứng từ, sửa nguồn và phê duyệt**.

### 14.1. Quy trình khi xuất hiện phát sinh sau sign-off

Nếu có **late posting, reversal, clearing hoặc credit memo** làm thay đổi số đến ngày chốt, cần:

1. Xác định chứng từ và **posting date** có thuộc kỳ đã chốt hay không; lưu bằng chứng phát sinh sau.
2. Tạo **version mới** của recon hoặc mở lại hồ sơ có tham chiếu version trước.
3. Chạy lại **cả nguồn A và B** cùng phạm vi và ngày mới/cut-off phù hợp; không sửa số đầu ra bằng tay.
4. Cập nhật exception amount, root cause, review conclusion và financial impact.
5. Xin **re-approval** nếu chênh/điều chỉnh ảnh hưởng quyết định đóng kỳ; lưu cả approval cũ và mới.

Không thay âm thầm file v01 đã ký bằng bản v02 có số khác. Nếu SAP period lock được mở lại, cần bằng chứng thẩm quyền mở và các posting bổ sung.

## 15. Tự động hóa và kiểm soát chất lượng hồ sơ

Có thể dùng báo cáo SAP, BW/SAC, CDS views, workflow hoặc công cụ được doanh nghiệp phê duyệt để tự động **thu thập report–match–tạo exception–gửi review**. Tuy nhiên, các bước định nghĩa scope, phê duyệt adjustment và xử lý exception chưa rõ vẫn cần quyết định nghiệp vụ.

### 15.1. Mã giả cho một phép đối soát có thể kiểm tra

```text
reconcile(scope, cutoff):
    fi_rows = extract_fi(scope, cutoff)
    source_rows = extract_subledger(scope, cutoff)

    assert same_company_ledger_currency_and_posting_basis(fi_rows, source_rows)
    assert extract_has_filters_timestamp_and_row_count(fi_rows, source_rows)

    normalized_fi = normalize_signs_and_keys(fi_rows)
    normalized_source = normalize_signs_and_keys(source_rows)

    fi_total = sum(normalized_fi.signed_amount)
    source_total = sum(normalized_source.signed_amount)
    difference = fi_total - source_total

    matched, unmatched = match_by_document_reference_and_amount(
        normalized_fi, normalized_source
    )
    save_evidence(fi_rows, source_rows, matched, unmatched, difference)

    for each reconciling_item in unmatched:
        register_exception_with_owner_evidence_and_due_date(reconciling_item)

    request_independent_review()
```

Đây là logic mô tả, không phải API/ABAP/SQL có thể chạy trực tiếp. Khi dùng dữ liệu FI, phải phân biệt **amount in local currency, transaction currency, debit/credit sign** và chiều kế toán. Một automated match theo số tiền duy nhất có thể ghép sai nhiều invoice cùng giá; nên dùng **reference, item, currency, date, posting direction** và log các cặp bị mơ hồ để người có quyền xác nhận.

### 15.2. Các kiểm soát chất lượng có thể tự động hóa

- Báo cáo A/B có cùng **company, ledger, currency, posting date filter**, kiểm tra variant thay đổi bất ngờ.
- Kiểm tra **row count, signed total và file hash/version** (nếu hệ thống cho phép) giữa lần xuất và lần lưu.
- So tổng **đầu kỳ + phát sinh Nợ/Có = cuối kỳ** ở G/L và subledger với cùng logic.
- Cảnh báo **unmatched line items, duplicate references, reversals chưa được xem xét, cut-off mismatch**.
- Hiển thị **delta gốc, khoản đã giải thích, khoản đã điều chỉnh, residual**, tránh chỉ một số net.
- Kiểm tra **aging, exception quá hạn, owner trống, approval thiếu, evidence link hỏng**.
- Khóa điều kiện **không cho đánh dấu Resolved** khi chưa có evidence recheck.
- Tạo nhật ký **run ID, người chạy, thời gian, phạm vi và version** của mỗi vòng đối chiếu.

## 16. Ma trận kiểm thử UAT

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **TC01** | Xuất FI và MM cùng cutoff, ledger, company, currency | Có đầy đủ scope/variant/row count và report totals tương ứng |
| **TC02** | FI 120 triệu, MM 110 triệu do report MM thiếu ngày 31/03 | Phát hiện delta 10 triệu và timestamp/cut-off khác nhau |
| **TC03** | Re-extract MM đầy đủ ngày 31/03 có thêm 8 triệu | Residual 2 triệu, không tự ghi điều chỉnh 8 triệu |
| **TC04** | Không tìm được nguồn của 2 triệu còn lại | Giữ exception Investigating, owner, due date, risk và next step |
| **TC05** | FI AR tổng 640 triệu, subledger standard 635 triệu, special G/L 5 triệu bị lọc | Xác định scope mismatch; re-extract đúng thành 640 triệu, delta 0 |
| **TC06** | AR open-item report chạy ngày sau khi payment đã clear | Tái dựng open as-of key date; không dùng trạng thái hiện tại làm số cuối kỳ |
| **TC07** | FI và MM dùng dấu Nợ/Có đảo nhau | Chuẩn hóa dấu trước khi tính delta, ghi quy ước |
| **TC08** | Hai currency types hoặc hai ledgers khác nhau | Không cộng hai số như cùng một balance; cảnh báo mismatch |
| **TC09** | Số lượng KG ở MM và EA ở báo cáo khác | Yêu cầu conversion factor được phê duyệt trước khi so |
| **TC10** | Một PO có nhiều GR và invoice items | Match theo PO/item và chứng từ, không lấy một-to-one theo số tiền |
| **TC11** | Mã billing có cancellation/reversal | Chỉ cộng giá trị ròng đúng scope; giữ reference đảo |
| **TC12** | Một journal có chứng từ cùng amount xuất hiện hai lần trong nguồn | Detect duplicate/extract lỗi, không bỏ ngầm một dòng |
| **TC13** | Bank statement 100 triệu, FI 98 triệu, khoản 2 triệu post FI kỳ sau | Ghi đối chiếu timing/cut-off có chứng cứ, review quyết định kỳ |
| **TC14** | GR/IR chênh vì posting không ghép được PO item | Không tự kết luận nguyên nhân; điều tra reference/interface |
| **TC15** | Đã đăng journal điều chỉnh đúng quyền | Status Pending Recheck; chỉ Resolved sau re-run và reviewer |
| **TC16** | Người chuẩn bị tự ấn phê duyệt exception trọng yếu | Kiểm soát SoD/authorization từ chối hoặc báo cảnh báo |
| **TC17** | Chênh dương và âm khác nguyên nhân tổng net bằng 0 | Register vẫn giữ hai reconciling items và rủi ro riêng |
| **TC18** | Exception đã qua hạn xử lý | Tự tăng aging và escalation theo chính sách |
| **TC19** | Exception Accepted Open for Close kỳ 03 | Tiếp tục hiển thị kỳ sau, giữ owner/ID và approval reference |
| **TC20** | Reviewer phát hiện sai report variant sau sign-off | Tạo v02, lưu v01, tái đối chiếu và tái phê duyệt |
| **TC21** | FI period đã khóa, adjustment phát hiện muộn | Xử lý đúng quy trình period/reopen hoặc kỳ sau, giữ audit |
| **TC22** | Valuation/reversal ngoại tệ xuất hiện giữa hai nguồn | Xác định ledger, currency, valuation run và reversal trước khi gọi “lệch” |
| **TC23** | Link evidence hoặc file snapshot thiếu quyền/đã mất | Không đạt hồ sơ sign-off; bổ sung nguồn kiểm chứng truy cập được |
| **TC24** | Chỉ còn tổng số nhưng thiếu FI/MM line details | Reviewer yêu cầu bằng chứng dòng; không mặc định audit-ready |
| **TC25** | Khoản chênh nhỏ nhưng nghi vấn gian lận/quyền | Escalate theo rủi ro định tính, không chỉ theo ngưỡng tiền |
| **TC26** | Hai report khớp tổng nhưng item-level mismatch | Vẫn phát hiện unmatched/reversed/duplicate item và điều tra |
| **TC27** | Exception có nguyên nhân nhưng chưa thực hiện corrective action | “Explained – Pending Action” thay vì Resolved |
| **TC28** | Nhập sai ngày chốt hoặc local currency vào working paper | Tự phát hiện mismatch bằng validation, không cho phê duyệt |
| **TC29** | FI adjustment làm thay đổi AR/AP reconciliation G/L | Kiểm tra subledger consistency, không xóa lệch bằng GL manual posting |
| **TC30** | Backlog còn mở được phê duyệt chấp nhận kỳ 03 | Báo cáo close có số lượng/giá trị open, owner, due và approval đầy đủ |

Mỗi test nên lưu **Test ID, dữ liệu đầu vào, company/ledger/currency, kỳ, expected, actual, danh sách chứng từ và bằng chứng, kết quả Pass/Fail, defect ID, người kiểm thử/reviewer**. Đây là kiểm thử chức năng và quy trình; STEP kiểm tra chất lượng học thuật chi tiết có thể thực hiện riêng sau khi phát hành tài liệu.

### 16.1. Mẫu phiếu kiểm thử cho trường hợp còn chênh

```text
Test case: TC03 / TC04
Recon ID: GRIR-R01             Period: 2027-03
Company: 1000                 Currency: VND
Convention: Credit-positive

FI G/L (as of 31/03):        +120.000.000
MM PO history v01 (to 30/03): +110.000.000
Initial delta:               +10.000.000

Verified timing/extract item: +8.000.000
MM PO history v02 (to 31/03): +118.000.000
Remaining delta:             +2.000.000

Exception ID: EX-2027-03-002
Root cause: Unconfirmed
Status: Investigating
Owner: FI GL / MM Purchasing
Next action: Trace unmatched FI posting, PO reference, reversal, interface
Reviewer decision: <Điền theo phê duyệt thực tế>
Evidence links: <FI doc, MM doc, report variants, review log>
Result: PASS if correctly registered/explained to extent supported by evidence
```

**Tiêu chí PASS ở TC04** là **chênh lệch chưa rõ được quản lý trung thực và đầy đủ**, không phải bút toán đã bị xóa hoặc số chênh đã tự hết. Nếu hệ thống không đủ chứng cứ để chấp nhận đóng kỳ theo chính sách, phải ghi BLOCKED/escalated thay vì cố báo đã hoàn tất close.

## 17. Bài thực hành và đáp án tự đối chiếu

**Đề bài độc lập:** công ty **2000**, kỳ **04/2027**, local currency **VND**, có hai nguồn FI và báo cáo nghiệp vụ cùng phạm vi tài khoản/ledger. FI balance tính theo **số Có dương** là **250.000.000 VND**, nguồn nghiệp vụ ban đầu **237.000.000 VND**. Người kiểm tra tìm được:

- Một chứng từ có giá trị **9.000.000 VND** đã post đúng ngày cuối kỳ vào FI nhưng bị bỏ khỏi báo cáo nguồn do variant chỉ lấy đến ngày trước đó; có đủ ID và reference.
- Sau khi xuất lại đúng ngày, vẫn còn một khoản **4.000.000 VND** mà không match được chứng từ chi tiết.
- Không có bằng chứng để kết luận khoản 4 triệu là sai posting hay là khác biệt kỳ; bộ phận chủ quản chưa phê duyệt một adjustment.

Hãy tính delta gốc, nguồn sau khi sửa phạm vi, residual; viết một exception ngắn và quyết định có được đánh dấu Resolved hay không.

### 17.1. Đáp án

```text
Delta gốc:          250.000.000 - 237.000.000 = +13.000.000 VND
Sửa phạm vi:        237.000.000 + 9.000.000   = 246.000.000 VND
Residual còn mở:    250.000.000 - 246.000.000 = +4.000.000 VND
```

**Giải thích đạt yêu cầu:** “Khoản 9 triệu đã giải thích và resolved bằng chứng từ cuối kỳ, variant sửa và re-extract. Khoản 4 triệu vẫn unmatched, chưa đủ evidence để kết luận nguyên nhân, cần exception ID, owner, due date, risk và điều tra chi tiết. Không hạch toán tùy tiện hoặc đánh dấu toàn bộ reconciliation Resolved. Reviewer/approver quyết định liệu được chấp nhận tạm thời khi khóa kỳ theo chính sách.”

Nếu người học gộp **13 triệu** vào “timing difference” thì thiếu bằng chứng cho **4 triệu** còn lại. Nếu ghi một journal 4 triệu chỉ để tạo số khớp thì chưa đạt kiểm soát nghiệp vụ.

## 18. Tiêu chí nghiệm thu và hồ sơ bàn giao

Một bộ đối chiếu cuối kỳ đủ điều kiện review khi:

1. Mục tiêu, phạm vi, ngày chốt, version, nguồn và cách chuẩn hóa **được định nghĩa rõ và có thể chạy lại**.
2. Có thể truy từng số dư/tổng số về **dòng chứng từ FI và nguồn MM/SD/PP/AR/AP/bank/CO** phù hợp.
3. Working paper có **A, B, delta gốc, khoản đã giải thích, khoản đã điều chỉnh, chênh còn mở**, cùng dấu và currency.
4. Mỗi open difference có **ID, amount, source documents, status, root cause đã kiểm chứng hoặc chưa rõ, risk, owner, next action, due date và approval**.
5. Bút toán/reversal có chứng từ được phép, **soát lại sau posting**, không được dùng journal thủ công để che sai khác report/scope.
6. Sign-off tách rõ **preparer, independent reviewer, finance close approver** và quyết định chấp nhận các ngoại lệ còn mở.
7. Hồ sơ có **audit trail, quyền truy cập, version, retention**, chứng cứ kỳ sau và quy trình xử lý các phát sinh sau sign-off.
8. Các khoản **Accepted Open for Close** vẫn hiện trong exception register và dashboard aging đến khi thật sự giải quyết.

**Hồ sơ đầu ra cần lưu cho SAP_FUNCTIONAL:** bản định nghĩa scope/variant, nguồn FI và nguồn phân hệ tại cut-off, bảng mapping chứng từ, working paper, exception register, chứng từ nguồn và chứng từ điều chỉnh, bảng đánh giá rủi ro, sign-off, danh sách carry-forward và kết quả UAT. Giá trị của bộ hồ sơ nằm ở **khả năng tái dựng số liệu và trách nhiệm xử lý các khoản chênh còn tồn**, phục vụ khóa sổ có kiểm soát và kiểm toán liên phân hệ.
