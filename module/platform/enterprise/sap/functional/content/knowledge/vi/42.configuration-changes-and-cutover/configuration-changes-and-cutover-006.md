# Lập trình tự cutover theo các mốc khóa giao dịch, nạp dữ liệu và xác nhận

> **Chương:** Thay đổi và chuyển đổi  
> **Phạm vi:** SAP_FUNCTIONAL — cấu hình và kiểm chứng quy trình nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch.

## 1. Cutover là gì và vì sao phải lập trình tự?

**Cutover** là chuỗi hoạt động có kiểm soát để chuyển hoạt động nghiệp vụ từ trạng thái/hệ thống cũ sang môi trường SAP đích ở thời điểm go-live được phê duyệt. Công việc không chỉ là “upload dữ liệu” mà bao gồm **đóng băng giao dịch theo phạm vi**, xác lập **ảnh chụp dữ liệu nguồn (snapshot)**, **nạp dữ liệu có thứ tự phụ thuộc**, **đối chiếu số dư và chứng từ**, **kiểm thử vận hành**, **quyết định go/no-go** và **mở lại giao dịch có giám sát**.

Sau bài này, người học có thể:

1. Lập một **cutover runbook** theo thứ tự phụ thuộc thay vì liệt kê những việc làm độc lập.
2. Phân biệt **configuration/transport freeze**, **business transaction freeze**, **data freeze**, **period close** và **go-live unlock**.
3. Chọn thứ tự nạp **organizational/master data → dữ liệu giao dịch mở → số dư/tồn đầu kỳ → kiểm tra và xác nhận**, đồng thời nhận ra những trường hợp thứ tự phải điều chỉnh theo migration approach.
4. Thiết kế **checkpoint, owner, bằng chứng PASS/FAIL, tiêu chí go/no-go, cách xử lý delta và phương án fallback**.
5. Đối chiếu **số lượng tồn**, **open PO/SO**, **AR/AP**, **GR/IR**, **G/L trial balance** và tác động MM–SD–FI/CO để phát hiện nạp thiếu, trùng hoặc sai kỳ.

**Nguyên tắc:** “Một giao dịch kinh tế chỉ được phản ánh một lần trong trạng thái mở đầu của SAP đích.” Ví dụ, nếu việc nạp tồn kho đã phát sinh hạch toán FI theo thiết kế migration, không được nạp lại cùng giá trị tồn kho vào G/L như một khoản cộng thêm độc lập. Tương tự, nếu nạp open AR/AP đã cập nhật reconciliation accounts, không ghi thêm cùng số dư qua G/L opening journal.

Các mã, ngày, mốc thời gian, số liệu, tiêu chí minh họa dưới đây là **giả định học tập**. Phương pháp migration, đối tượng nạp, phần mềm chuyển đổi dữ liệu và cơ chế hạch toán tùy phiên bản SAP ECC/SAP S/4HANA, cách triển khai, quốc gia và chính sách kế toán; không có một thứ tự hay một movement type cố định dùng được cho mọi dự án.

## 2. Các loại “khóa” không được đánh đồng

| Loại khóa/mốc | Mục tiêu | Phạm vi thường gặp | Bằng chứng cần có |
|---|---|---|---|
| **Configuration/transport freeze** | Không thay đổi tùy ý customizing, enhancement, interface, form và quyền của bản release | Danh sách transport/release, system/client, thông số cấu hình trọng yếu | Baseline transport, danh sách thay đổi cho phép, phê duyệt change control |
| **Master data freeze** | Cố định dữ liệu chủ dùng để lấy delta cuối và kiểm tra mapping | Material, Business Partner/customer/vendor, tài khoản, BOM, routing, condition records, asset master... theo phạm vi | Snapshot/time stamp, bản delta, bảng đối chiếu key |
| **Business transaction freeze** | Tạm dừng những nghiệp vụ có thể làm thay đổi snapshot hoặc số dư chuyển đổi | PO/SO mới, GR/GI, billing, invoice posting, production confirmations, stock transfer, payment... theo kế hoạch từng luồng | Thông báo freeze, danh sách user/role, chứng từ cuối, kiểm tra không còn phát sinh ngoài ngoại lệ được duyệt |
| **Data cut-off/snapshot** | Khóa mốc nguồn để có thể đối chiếu một tập dữ liệu xác định | Hệ thống cũ, extract files/batches, timestamp, company code/plant/period | Extract run ID, số dòng, hash/checksum nếu có, số tổng và ngày chốt |
| **FI/MM posting period control** | Kiểm soát kỳ được phép ghi sổ theo chính sách và tiến độ khóa sổ | Company code, fiscal period, loại nghiệp vụ hoặc kỳ vật tư tùy cấu hình | Báo cáo kỳ đang mở/đóng và người có quyền điều chỉnh |
| **Go-live unlock** | Cho phép nhóm người dùng thực hiện nghiệp vụ trên SAP đích theo trình tự an toàn | User roles, interface, jobs, tích hợp kho, bán hàng và kế toán | Biên bản go/no-go, smoke test, giám sát giao dịch đầu tiên |

**Business freeze không nhất thiết là đóng kỳ kế toán.** Khi có các bước nạp số dư hoặc posting được kiểm soát, tài khoản/movement hoặc kỳ tương ứng phải được xử lý theo thiết kế cutover. Không đóng kỳ FI chỉ vì đã thông báo dừng nhập chứng từ và cũng không tự mở kỳ/khóa quyền production khi chưa có phê duyệt.

**Freeze có thể theo từng quy trình:** ví dụ dừng tạo đơn mua trước, cho phép hoàn tất giao nhận đã phát sinh đến một giờ khác, dừng posting FI sau bước đối chiếu cuối. Mọi ngoại lệ phải có người cho phép, mã chứng từ và phương án đưa vào hoặc loại khỏi snapshot.

## 3. Tại sao thứ tự có quan hệ phụ thuộc?

Một runbook tốt có đồ thị phụ thuộc, không đơn thuần danh sách thời gian:

~~~mermaid
flowchart TD
    A[Phê duyệt scope, mapping, rehearsal và plan] --> B[Đóng băng cấu hình và baseline release]
    B --> C[Khóa nghiệp vụ nguồn theo từng luồng]
    C --> D[Chốt snapshot và extract cuối]
    D --> E[Đối chiếu nguồn và phân loại delta]
    E --> F[Load organizational/master data và delta hợp lệ]
    F --> G[Load open transactional objects theo dependency]
    G --> H[Load hoặc ghi nhận opening stock, subledger và balances]
    H --> I[Reconcile lượng, giá trị, FI/CO và references]
    I --> J{Reconciliation gate PASS?}
    J -- Không --> K[Sửa hoặc reload có kiểm soát]
    K --> I
    J -- Có --> L[Smoke test, phân quyền, tích hợp]
    L --> M{Go / No-Go phê duyệt?}
    M -- No-Go --> N[Fallback theo decision tree và giới hạn rollback]
    M -- Go --> O[Mở giao dịch từng đợt và hypercare]
~~~

Ba mối phụ thuộc quan trọng:

1. **Chứng từ giao dịch cần đối tượng chủ/tổ chức có trước.** Không thể trông chờ PO mở được nạp đúng nếu vendor/BP, material, plant, purchasing organization, UoM hoặc account assignment chưa sẵn sàng và được kiểm chứng.
2. **Số dư phải có ranh giới với chi tiết subledger và inventory.** AR/AP, tồn kho, tài sản cố định, công nợ nội bộ, GR/IR và G/L có thể liên quan nhau; phải thiết kế **cơ chế posting hoặc bridge account** từ trước để tránh double count.
3. **Đối chiếu phải dựa trên một thời điểm nguồn chính thức.** Nếu nguồn thay đổi sau snapshot, phải giải quyết delta bằng quy trình riêng; nạp nối tiếp các file trích tại nhiều giờ khác nhau mà không ghi phạm vi sẽ làm số lượng và sổ cái không còn chung mốc.

Thứ tự giữa **open PO/SO, hàng tồn, open AR/AP, G/L balance, tài sản cố định, dữ liệu sản xuất** không phải lúc nào cũng giống nhau. Nó phụ thuộc migration object và cách posting mà SAP đích hỗ trợ. Điều bắt buộc là **xác định dependency, bước tạo FI, điều kiện nạp, cách kiểm tra và owner** cho từng đối tượng.

## 4. Lập danh mục đối tượng và đường kiểm chứng

| Nhóm dữ liệu | Đối tượng cần chuẩn bị | Điều kiện phụ thuộc | Bằng chứng/đối chiếu sau nạp |
|---|---|---|---|
| **Organization/configuration** | Company code, plant, storage location, sales/purchasing organization, controlling area, posting period | Đã chuyển transport, kiểm organizational assignment | Đúng company/plant/currency/valuation và quyền ứng dụng |
| **Material master** | Material, UoM, valuation, batch/serial, MRP, purchasing/sales views | Organizational structure và mapping material | Count theo plant/material, key mapping, UoM và valuation |
| **Business Partner & FI master** | Customer, supplier, BP roles, bank, payment terms, G/L, cost center/profit center | Company/sales/purchasing assignment và authorization | Số lượng hợp lệ, không duplicate, đúng đối tác và tài khoản |
| **Sản xuất** | BOM, routing, work center, production versions và open orders theo scope | Material/work center/plant và hiệu lực có trước | Component/quantity/version, remaining operation, WIP/CO reconciliation |
| **Open purchasing** | PO/STO items, open schedule, giá và lượng chưa xử lý | Vendor, material, plant, purchasing setup, pricing | Item count, open quantity/value, trạng thái PO; không tự post GR |
| **Open sales** | SO items, open delivery quantity, pricing/credit và partner | Customer, material, plant, sales area, item category | Item count, remaining delivery/billing logic và status |
| **Opening inventory** | Stock theo material/plant/storage location/batch/stock type và giá trị | Material/UoM, valuation, batch/serial và phương án posting | Quantity và value bằng snapshot theo từng chiều; FI impact nếu có |
| **Open AR/AP** | Customer/vendor open invoices, debit/credit, due date, clearing/ref | BP, G/L reconciliation account, company/currency | Open item count và amounts theo đối tác/kỳ; FI subledger/GL khớp |
| **GR/IR và nghiệp vụ dở dang** | Goods received not invoiced và các tình trạng giao nhận chưa hoàn tất | PO/GR references hoặc phương án carry-forward/accrual được phê duyệt | Số dư GR/IR và khả năng đối chiếu hóa đơn sau go-live |
| **Fixed assets và balances** | Asset master, APC/depreciation nếu có, GL opening/clearing | FI/AA customizing, depreciation area, account assignment | Asset ledger vs G/L, debit/credit, kỳ, bridge clearing |
| **Intercompany** | Open transactions, AR/AP pair, transfer stock, internal partner | Company code và counterparty ở cả hai đầu | Hai bên đối chiếu partner/quantity/currency và ngoại lệ còn mở |

Đối với **open PO** hoặc **open SO** được tái tạo, cần giữ đúng **số lượng còn mở**, không mặc nhiên tải toàn bộ số lượng ban đầu rồi cho hệ thống ghi nhận lần nữa những phần đã hoàn tất ở legacy. Nếu một chứng từ cần giữ lịch sử hoặc reference bên ngoài, xác định cách map ID cũ–mới; không tự tạo giả lập GR/PGI cũ chỉ để “có document flow” nếu điều đó gây hạch toán sai.

**GR/IR** là trường hợp cần thiết kế sớm: nếu legacy đã nhận hàng và ghi tồn, nhưng hóa đơn sẽ đến sau go-live, hệ thống đích cần phương án đối chiếu hoặc hạch toán khoản chưa có hóa đơn. Phương án có thể là chuyển chi tiết, duy trì reference legacy, hoặc xử lý qua cơ chế accrual/clearing được phê duyệt. Không mặc định cứ nạp PO mở là có thể tự động tái tạo toàn bộ PO history và GR/IR cũ trong SAP đích.

## 5. Runbook mẫu theo mốc khóa, nạp và xác nhận

Giả định cutover cho company code **C100**, plant **P100**, kỳ cuối legacy **12/2026** và mở giao dịch trên SAP đích ngày **01/01/2027**. Thời gian trong bảng là **lịch minh họa**, không phải cam kết tốc độ migration. Nhóm dự án phải thay mốc bằng kết quả rehearsal, lịch khóa sổ và múi giờ thực tế.

| ID | Mốc minh họa | Công việc và thứ tự | Owner chủ trì | Checkpoint/điều kiện chuyển bước |
|---|---|---|---|---|
| **C00** | Trước cutover | Chốt scope, business owner, migration objects, mapping, transport baseline, rehearsal và fallback | Cutover manager / leads | Có runbook version được phê duyệt và thử đủ nhóm dữ liệu |
| **C01** | 31/12 17:00 | Xác nhận các bước nguồn đã hoàn tất: GR/GI, hóa đơn, job, interface, settlement dự kiến | MM/SD/FI/CO và operations | Danh sách open/blocked đã phân loại, không có lệnh chưa rõ owner |
| **C02** | 31/12 18:00 | **Business transaction freeze** cho các nghiệp vụ trong phạm vi; kiểm chặn tạo/post mới ngoài ngoại lệ | Business owners + IT security | Có thông báo, xác nhận quyền và timestamp của chứng từ cuối |
| **C03** | 31/12 18:30 | **Chốt cut-off**; trích dữ liệu cuối từ legacy, giữ batch ID và file manifest | Data migration lead | Extract cùng mốc, row counts, tổng quantity/value, checksum nếu có |
| **C04** | 31/12 19:30 | **Source reconciliation gate**: đối chiếu kho, AR/AP, GR/IR, trial balance, open PO/SO | Finance + MM/SD owners | Snapshot nguồn đã ký; delta muộn vào danh sách riêng |
| **C05** | 31/12 21:00 | Xác minh transports/configuration/roles và nạp master data delta | Basis + functional/data leads | Master keys, UoM, BP roles, G/L và plant mappings PASS |
| **C06** | 31/12 23:00 | Nạp **open PO/SO** và các đối tượng giao dịch còn mở theo dependency của dự án | MM/SD/data leads | Item counts, open quantity, tài liệu liên kết và validation log PASS |
| **C07** | 01/01 00:30 | Nạp tồn đầu kỳ, open subledger, các số dư và dữ liệu sản xuất/asset theo posting strategy | Finance + logistics/data leads | Không double count; postings/bridge đúng, không duplicate |
| **C08** | 01/01 03:00 | **Target reconciliation gate**: kho, AR/AP, GR/IR, G/L/CO, trial balance, nguồn↔đích | Finance controllers + functional leads | Sai lệch trong ngưỡng được phê duyệt, critical exceptions = 0 |
| **C09** | 01/01 05:00 | Smoke test giao dịch đầu cuối, phân quyền, batch, interface và báo cáo | Key users + integration lead | Có chứng từ test/đường đi và trạng thái FI/CO đúng; không phá baseline |
| **C10** | 01/01 06:30 | **Go/No-Go** và xác nhận release theo ma trận phê duyệt | Steering/cutover manager + process owners | Biên bản quyết định, action list, mức chấp nhận rủi ro |
| **C11** | 01/01 08:00 | Nếu GO: mở transaction và interface theo từng đợt, điều phối giao dịch đầu tiên | Business ops + IT support | Giao dịch đầu tiên PASS, monitoring và hypercare đang trực |

**Chú ý:** các giờ mẫu thể hiện quan hệ thứ tự, không buộc đội ngũ chạy mọi bước trong vài giờ. Nếu rehearsal chứng minh C07 cần nhiều thời gian hơn cửa sổ dự kiến, phải điều chỉnh lịch/go-live hoặc lựa chọn phương án đã được phê duyệt. Không dùng “làm nốt sau khi unlock” với dữ liệu nền tảng hoặc đối chiếu trọng yếu chưa đạt.

### 5.1. Thực hiện từng mốc với điều kiện vào/ra rõ ràng

| Gate | Điều kiện vào | Điều kiện ra/điều kiện chặn |
|---|---|---|
| **G1 — Freeze** | Owners xác nhận phạm vi giao dịch và ngoại lệ | Chứng từ cuối đã ghi nhận, tác vụ bất đồng bộ được phân loại; không có giao dịch lén sau freeze |
| **G2 — Source sign-off** | Snapshot/extract C03 hoàn tất | Số tổng nguồn khớp báo cáo được duyệt; chênh lệch có mã, owner, disposition |
| **G3 — Load readiness** | Config/roles/master data đã PASS | Các khóa tham chiếu hợp lệ, staging sạch, không có mapping critical còn lỗi |
| **G4 — Financial & operational reconciliation** | Tất cả object trọng yếu đã load và trạng thái job ổn định | Tồn, subledger, G/L và mở đơn nghiệp vụ hòa giải; mọi exception trọng yếu được xử lý |
| **G5 — Go/No-Go** | G4 PASS, smoke test PASS, business owners ký | Phê duyệt GO hoặc quyết định fallback/no-go kèm bằng chứng |
| **G6 — Post-go-live control** | Mở quyền/interface theo từng đợt | Các giao dịch đầu tiên và số dư không tạo sai lệch mới, hypercare tiếp tục theo dõi |

Nếu một gate không đạt, **không tự nhảy qua** chỉ vì mốc giờ đã đến. Cutover manager ghi ảnh hưởng đến critical path, phương án khắc phục, thời điểm ra quyết định và người có quyền chấp thuận.

## 6. Freeze giao dịch: cách tránh dữ liệu nguồn thay đổi

### 6.1. Lập danh sách giao dịch được dừng và giao dịch phải giám sát

| Phân hệ/luồng | Hoạt động có thể cần freeze | Câu hỏi cần chốt |
|---|---|---|
| **MM/Purchasing** | Tạo/sửa PO, GR, return, invoice receipt, stock transfer | PO/item nào mở? GR đang transit hay đã hạch toán? |
| **SD/O2C** | SO, delivery creation, PGI, billing, credit memo, return | Lượng nào đã giao/đã billing, còn open bao nhiêu? |
| **PP/Manufacturing** | Production order confirmation, GI vật tư, GR thành phẩm, backflush | WIP, thành phẩm và nguyên vật liệu tại cut-off là bao nhiêu? |
| **Warehouse/Logistics** | Picking, put-away, stock movement, batch/serial changes | Có lô hàng đang đi đường/chờ kho nhận không? |
| **FI/AP/AR** | Journal posting, payment run, clearing, invoice posting, asset postings | Số dư và open items tại cut-off nằm ở kỳ nào? |
| **CO** | Settlement, allocation, WIP/variance, revaluation | Số chi phí chuyển đổi đã chốt hay còn job chờ? |
| **Tích hợp** | IDoc, API, middleware, EDI, jobs tự động gửi giao dịch | Queue nào còn message in-flight và cách chặn retry trùng? |

Không áp một quyền khóa duy nhất cho mọi phân hệ nếu nó cản trở chính bước cutover. Có thể cần tài khoản migration được kiểm soát, role chỉ đọc cho người vận hành nguồn và một danh sách *approved exception users*; việc kiểm soát phải dựa trên security/change management của tổ chức.

### 6.2. Xử lý giao dịch “trôi qua ranh giới” cut-off

Một giao dịch có thể được **khởi tạo trước freeze** nhưng chưa hạch toán xong. Ví dụ:

- Outbound delivery đã tạo trước 18:00, **PGI chưa post**.
- Mua hàng đã **GR 40 chiếc** trước freeze nhưng hóa đơn nhà cung cấp chưa đến.
- Interface gửi message 17:59 nhưng tài liệu đích chỉ post lúc 18:04.
- Payment proposal đã chạy nhưng payment run chưa post/clear.

Với mỗi giao dịch, cần ghi **business reference, system source/target, trạng thái thật, quantity/value, posting date, owner và disposition**: *hoàn tất trên legacy trước snapshot*, *chuyển open item sang target*, *hủy/correction*, hoặc *theo dõi kỳ sau* theo phê duyệt. Không để hai hệ thống cùng tự xử lý vì cùng message có thể tạo hai bộ chứng từ.

Phân biệt **technical acknowledgment** với **business posting complete**. Một interface ACK thành công không bảo đảm GR, FI document hoặc invoice đích đã được post; phải kiểm business status và số tài liệu đích.

## 7. Nạp dữ liệu: thứ tự kỹ thuật so với thứ tự kế toán

### 7.1. Staging và tiền kiểm

Trước khi import, mỗi extract nên có:

- **Data object, batch ID, source system, extraction timestamp, company/plant/currency, mapping version**.
- **Record count**, tổng quantity/value có cùng đơn vị và sign, danh sách dòng lỗi/duplicate.
- Quy tắc định dạng: ngày hiệu lực, decimal separator, UoM conversion, currency decimals, customer/vendor/BP keys, material numbers, batch/serial.
- Dấu hiệu *valid, rejected, corrected, reloaded* và reference tới bản gốc; không chỉnh trực tiếp file snapshot đã được ký rồi mất lịch sử.
- **Phương án chống nạp trùng:** idempotent key hoặc unique reference theo data object; đối chiếu target records trước khi rerun.

Không dùng một tổng tiền duy nhất để xác nhận file đúng khi dữ liệu gồm nhiều currency, plant, stock type hoặc nhiều company code. Phải tách và quy đổi theo chính sách nếu cần.

### 7.2. Các lớp nạp và điểm xác nhận

**Lớp 1 — Master và cấu hình sẵn sàng.** Xác nhận company/plant, G/L và account determination, material/valuation, BP/customer/vendor, UoM, các view liên quan và phân quyền. Một lỗi material–plant có thể khiến cả open PO, stock và nghiệp vụ PP thất bại.

**Lớp 2 — Open transaction objects.** Nạp open PO/SO, hợp đồng/chứng từ còn mở, production orders hoặc các trạng thái được phép migrate. Đối chiếu **remaining quantity** và status; không mặc nhiên cần khôi phục lịch sử đã hoàn tất.

**Lớp 3 — Opening inventory và balances.** Áp dụng migration posting strategy: tồn theo material/plant/stock type/batch, open AR/AP theo từng đối tác, fixed assets, GR/IR, G/L còn lại và khoản CO thích hợp. Kiểm những object nào **tự sinh FI postings** để điều chỉnh phương án G/L opening, thay vì post hai lần.

**Lớp 4 — Reconciliation và kiểm thử.** Xác nhận số tổng, line-item mapping, G/L và subledger, tồn vật lý/giá trị, trạng thái hạch toán, tài khoản trung gian và intercompany. Chỉ sau gate này mới chạy smoke test và xét GO.

Trình tự thực tế giữa lớp 2 và 3 có thể đảo hoặc xen kẽ theo từng đối tượng (ví dụ open PO phải có trước việc xử lý GR/IR historical reference, hoặc asset master phải có trước nạp số dư asset). Cần dùng **ma trận dependency được thử trong rehearsal**, không coi mô tả trên là lệnh thao tác cố định.

## 8. Ví dụ kiểm chứng cutover: tồn kho, AR/AP và trial balance

### 8.1. Dữ liệu tại cut-off được phê duyệt

Giả sử công ty **C100**, plant **P100** đóng băng tại **31/12/2026 18:00**, đơn vị tiền VND. Không có VAT, chi phí vận chuyển, tỷ giá, phân bổ hoặc giao dịch điều chỉnh ngoài các dòng đã liệt kê. Giá trong ví dụ là giá trị mang sang theo chính sách chuyển đổi được phê duyệt, không phải kết luận về phương pháp định giá mặc định của SAP.

**Tồn kho tại cut-off:**

| Vật tư | Số lượng | Đơn giá mang sang | Giá trị |
|---|---:|---:|---:|
| **RM-100** tại P100/S001 | **120 chiếc** | **100.000 VND/chiếc** | **12.000.000 VND** |
| **FG-200** tại P100/S002 | **40 chiếc** | **250.000 VND/chiếc** | **10.000.000 VND** |
| **Tổng tồn** | **160 chiếc** (chỉ là tổng minh họa của hai vật tư khác nhau) | — | **22.000.000 VND** |

Khi nghiệm thu, phải đối chiếu **từng material/plant/storage location/batch/stock type**; không xem tổng 160 chiếc là một chỉ tiêu đủ ý nghĩa nghiệp vụ vì hai vật tư có thể có đơn vị tính hoặc đặc tính khác nhau. Dữ liệu ví dụ dùng cùng đơn vị để dễ tính.

**Các số dư và khoản mở khác tại cùng cut-off:**

| Khoản | Chi tiết giả định | Số tiền |
|---|---|---:|
| Cash/bank | Số dư có thể đối chiếu tại kỳ đóng | **Nợ 5.000.000 VND** |
| Accounts receivable (AR) | Hai invoice chưa thu: 8.000.000 + 3.000.000 | **Nợ 11.000.000 VND** |
| Accounts payable (AP) | Hai invoice chưa trả: 7.000.000 + 5.000.000 | **Có 12.000.000 VND** |
| GR/IR | Hàng đã nhận, giá trị nằm trong tồn, hóa đơn chưa post | **Có 4.000.000 VND** |
| Equity/retained balance | Số dư vốn/chênh lệch vốn đã chốt để cân dữ liệu ví dụ | **Có 22.000.000 VND** |
| Open PO chưa nhận | Một PO item **30 chiếc × 100.000 = 3.000.000 VND**; chưa GR | **Không ghi FI chỉ vì PO mở** |
| Open SO chưa giao | Một SO item **20 chiếc × 250.000 = 5.000.000 VND**; chưa delivery/PGI/billing | **Không ghi AR/doanh thu chỉ vì SO mở** |

Trong ví dụ, **GR/IR 4.000.000 VND** liên quan các đơn vị hàng **đã nhận và đã tính trong 22.000.000 VND tồn**. Nó **không phải** open PO 30 chiếc chưa nhận ở dòng sau; hai khoản tình cờ dùng chung loại giá vật tư nhưng **có reference nghiệp vụ khác nhau**.

**Trial balance nguồn giả định:**

| Tài khoản/nhóm | Nợ VND | Có VND |
|---|---:|---:|
| Cash/bank | 5.000.000 | — |
| Inventory | 22.000.000 | — |
| AR reconciliation/control | 11.000.000 | — |
| AP reconciliation/control | — | 12.000.000 |
| GR/IR clearing | — | 4.000.000 |
| Equity/retained | — | 22.000.000 |
| **Tổng** | **38.000.000** | **38.000.000** |

Số liệu cân bằng không có nghĩa mapping và chứng từ đúng. Ví dụ, nếu 12.000.000 VND AP được ghi nhầm sang tài khoản doanh thu đối ứng, trial balance vẫn có thể cân Nợ/Có nhưng báo cáo kế toán sai.

### 8.2. Kết quả cần đạt trên SAP đích

| Đối tượng | Target expected | Điều phải truy |
|---|---|---|
| Inventory RM-100 | 120 chiếc; 12.000.000 VND theo giá trị đã chốt | Material/plant/storage/stock type, FI impact theo posting |
| Inventory FG-200 | 40 chiếc; 10.000.000 VND | Cùng các chiều và valuation |
| AR open items | Hai item 8.000.000 và 3.000.000; tổng 11.000.000 | Customer/reconciliation account, due date, original reference |
| AP open items | Hai item 7.000.000 và 5.000.000; tổng 12.000.000 | Vendor/BP, payment terms, reconciliation account |
| GR/IR | Có 4.000.000 VND và phương án xử lý invoice đến sau | Historical PO/GR reference hoặc migration clearing solution đã duyệt |
| Open PO | Còn đúng 30 chiếc; chưa sinh GR khống | PO item/schedule, material, giá, status |
| Open SO | Còn đúng 20 chiếc; chưa tự sinh billing | SO item/schedule, partner, giá, status |
| Target trial balance | Nợ = Có = 38.000.000 VND theo giả định sau khi hoàn tất toàn bộ posting strategy | Ledger, company, kỳ, G/L/subledger, clearing và journal |

**Chống ghi trùng:** giả sử nạp opening stock bằng phương án có **FI debit tồn kho 22.000.000 VND**, rồi lại dùng journal opening G/L ghi **Nợ tồn 22.000.000 VND** lần nữa thì tổng giá trị tồn trên FI có thể lên **44.000.000 VND**, dù material stock overview vẫn chỉ hiện giá trị theo dữ liệu kho đã nạp. Đây là lỗi reconciliation **MM ↔ FI** cần phát hiện tại G4, không phải xử lý bằng cách sửa tồn vật lý. Tương tự, nếu nạp AR open items đã tạo 11.000.000 VND ở tài khoản đối chiếu thì không nạp trùng số này vào G/L.

**Nguyên tắc posting strategy:** các bút toán counterpart/migration clearing, account determination và phương án mở sổ phải được xác định trong tài liệu thiết kế, tránh suy rằng một lần import từng đối tượng sẽ tự tạo đúng mọi bút toán. Bảng trial balance chỉ xác định **trạng thái kinh tế đích phải đạt**, không chỉ định một bộ journal entry kỹ thuật cố định áp cho mọi hệ thống.

### 8.3. Tình huống giao dịch phát sinh sau freeze

Lúc **18:07**, một người dùng legacy vô tình post thêm GR **10 chiếc RM-100 × 100.000 = 1.000.000 VND**, chưa có invoice. Nếu chính sách cut-off **vẫn cố định ở 18:00**, snapshot đã ký không được âm thầm sửa; giao dịch này là **post-freeze exception** phải có disposition và chứng từ tham chiếu.

Hai hướng minh họa, **chỉ chọn một theo quyết định được phê duyệt**:

1. **Giữ cut-off 18:00:** xử lý/reverse hoặc chuyển giao dịch phát sinh ngoài phạm vi theo quy trình, bảo đảm không đưa đồng thời nó vào snapshot gốc và delta target. Lưu đầy đủ audit trail.
2. **Chuyển cut-off có phê duyệt:** cập nhật snapshot, recon và baseline toàn bộ các đối tượng liên quan, không chỉ sửa riêng số tồn. Với giả định GR đã làm tăng tồn và GR/IR, số nguồn mới là **tồn 23.000.000 VND**, **GR/IR Có 5.000.000 VND**; tổng Nợ và Có của trial balance đều tăng từ **38.000.000 lên 39.000.000 VND**. Không được dùng số 23 triệu ở báo cáo kho và số 4 triệu ở GR/IR như thể chúng cùng snapshot.

Nếu có posting khác sau 18:00 (billing, payment, GI, reversal), phải đánh giá cả tác động và bên giao dịch liên quan. **Delta có thể vừa thay đổi số lượng, vừa thay đổi công nợ, định giá hoặc tài khoản**; điều kiện kiểm tra không chỉ là row count.

## 9. Thiết kế đối chiếu ba chiều: nguồn, đích và chứng từ phát sinh

### 9.1. Đối chiếu theo từng đối tượng

| Đối chiếu | Cách kiểm | Sai lệch thường gặp |
|---|---|---|
| **Master counts** | Source key → target key, số record hợp lệ theo company/plant và mandatory fields | Duplicates, thiếu plant view/BP role, UoM mapping sai |
| **Inventory quantity** | Nguồn = target theo material, plant, storage, batch/stock type và UoM | Hàng đang chuyển, tồn kiểm định, batch split, data cut-off khác |
| **Inventory value** | Tổng valuation tại target ↔ stock values nguồn ↔ G/L theo phương án accounting | Nhầm standard/moving average price, double posting, rounding, currency |
| **AR/AP items** | Item count, đối tác, số tiền còn mở, tiền tệ, ngày đến hạn; đối chiếu reconciliation account | Invoices đã cleared nhưng vẫn nạp, ghi trùng opening G/L |
| **GR/IR** | Số dư nguồn ↔ target clearing ↔ kế hoạch đối chiếu invoice sau go-live | Không đủ reference, open PO không phản ánh GR lịch sử |
| **Open PO/SO** | Đúng item/remaining quantity/status, không nhầm original quantity | Tạo lại toàn bộ số PO/SO dẫn đến giao/nhận lại |
| **FI trial balance** | Nợ = Có và từng G/L, company code, currency, period | Mapping G/L sai, missing postings, migration clearing chưa cân |
| **CO/PP và assets** | Cost objects, WIP/variance, asset values, production orders theo scope | WIP double count, asset ledger khác G/L |
| **Intercompany** | Hai company code theo partner/reference, amount/currency và cut-off | Một bên đã cut over, bên kia vẫn nhận hàng/invoice ở legacy |

### 9.2. Công thức kiểm tra cơ bản

Với vật tư và đơn vị tính đã chuẩn hóa:

\[
\Delta Q_{\text{material,plant,stock}}=
Q_{\text{target}}-Q_{\text{source snapshot}}
\]

Với số dư, giữ **cùng accounting sign, currency, company code, kỳ và phạm vi**:

\[
\Delta V_{\text{account}}=
V_{\text{target opening}}-V_{\text{approved source opening}}
\]

Đối với trial balance:

\[
\sum \text{Debits}_{\text{target}}
-\sum \text{Credits}_{\text{target}}=0
\]

Phương trình Nợ−Có = 0 là **kiểm tra cân số học**, chưa chứng minh hạch toán đúng account, posting period, cost object hoặc subledger. Phải thêm kiểm **subledger ↔ G/L**, **inventory ↔ FI**, **business object ↔ open quantities**.

### 9.3. Quy ước ngưỡng nghiệm thu

Các ví dụ về tiêu chí **do dự án định nghĩa trước**:

- **0 sai lệch quantity** cho các stock items trọng yếu theo material/plant/batch nếu yêu cầu kiểm kê chính xác.
- **0 duplicate** ở customer/vendor open items, material stock load và migration run.
- **G/L debit/credit cân** và **subledger reconciliation accounts** khớp theo đơn vị tiền, ngoại lệ đã được phê duyệt và ghi rõ.
- Các sai lệch làm tròn nếu có phải có **ngưỡng cho từng currency, loại tài khoản và tổng tác động**, cùng owner; không tự “bỏ qua chênh nhỏ”.
- Không còn **critical blocker** như không thể ghi nhận GR/GI, billing, invoice, payment hoặc journal trong luồng phải mở ngày go-live.

Không đặt một ngưỡng “cho phép thiếu 1%” cho mọi tài khoản hoặc kho: tiền mặt, công nợ và tồn theo batch có mức độ trọng yếu/kiểm soát khác nhau; yêu cầu nghiệm thu phải gắn với business risk, audit và pháp lý.

## 10. Kiểm tra sau nạp: từ màn hình đến bút toán thật

Trong SAP GUI/Fiori hoặc công cụ migration được doanh nghiệp triển khai, cần kiểm:

1. **Migration job/import status:** số đối tượng processed, failed, rejected, retried; reference từ source ID sang target ID. Kết quả “upload completed” không tự chứng minh đã tạo đủ chứng từ nghiệp vụ.
2. **Material master và tồn:** đúng view/plant, base UoM, valuation, batch/serial, stock type; dùng stock overview/material document để kiểm phần đã được post.
3. **Purchasing và sales:** open PO/SO tại đúng item, remaining quantity và các indicator; không tạo tồn/AP/AR ngoài thiết kế chỉ từ việc nạp open order.
4. **FI/AP/AR:** accounting document của các migration postings, G/L, reconciliation accounts, open items, period và local/group currency nếu liên quan.
5. **FI/CO và sản xuất:** cost center/profit center, WIP hoặc asset balance theo phạm vi; đối chiếu đối tượng đã được load và quá trình settlement sau go-live.
6. **Interfaces và business roles:** kiểm sender/receiver, message queues, retry protection, user approvals và permissions trên build dự kiến go-live.

Một số giao diện SAP GUI phổ biến có thể hỗ trợ tra cứu như **ME23N** (PO), **VA03** (SO), **MIGO** hoặc ứng dụng hiển thị material document, **MMBE** (stock overview), **FB03** (FI document), các báo cáo G/L và open item theo quyền. Tuy nhiên phương tiện kiểm thực tế tùy edition; không giả định migration object nào cũng sinh document flow hoặc kế toán theo đúng một mã transaction.

### 10.1. Smoke test sau reconciliation

Chọn ít case **có rủi ro cao, đủ chứng từ đối chiếu và không phá dữ liệu cutover**:

| Luồng | Thao tác smoke test có kiểm soát | Kết quả bắt buộc |
|---|---|---|
| **P2P** | PO mới → GR mẫu → logistics invoice theo design | Material, stock, FI/AP/GRIR, quantity/value và quyền PASS |
| **O2C** | SO → delivery/PGI → billing → FI | Document flow, inventory/COGS, AR/revenue/tax, period đúng |
| **Inventory** | Một movement hợp lệ trên material đã migrate | Stock source/destination, material/FI documents nếu có định giá |
| **PP/CO** | Confirmation hoặc settlement thử theo phạm vi | Status, goods movements, cost postings đúng process |
| **Interface** | Một message mới có idempotency/reference rõ | Target business document tồn tại, không duplicate, log không lỗi |
| **Security/approval** | Key user thao tác và approver phê duyệt theo vai trò | Không sử dụng superuser để che vấn đề phân quyền |

Để bảo vệ số dư opening, các smoke test giao dịch có thể dùng **đối tượng/batch test đã phê duyệt và chứng từ đảo có kiểm soát**, hoặc tách rõ ảnh hưởng trong reconciliation baseline trước/sau. Không thực hiện các giao dịch “test thử” trên production mà không có kịch bản, owner và phương án xử lý tác động số dư.

## 11. Go/No-Go, fallback và giới hạn của rollback

### 11.1. Điều kiện quyết định GO

Mọi điều kiện trọng yếu nên có trạng thái **PASS/FAIL/ACCEPTED WITH APPROVAL**, bằng chứng và người quyết:

| Điều kiện | Chứng từ xác nhận | Người ký thường gặp |
|---|---|---|
| Freeze và source snapshot đúng cut-off | Timestamp, final source document, migration manifest, source reconciliation | Business owners và data owner |
| Master/transaction load hoàn tất | Load logs, rejected records đã xử lý, record counts, target references | Data migration lead / functional owners |
| MM/SD/PP/FI/CO reconciliation đạt | Inventory, AP/AR, GR/IR, G/L, CO/asset và intercompany tie-out | Finance controller và process leads |
| Luồng trọng yếu chạy được | Smoke test evidence và các interface/business statuses | Key users và integration lead |
| Security/operations sẵn sàng | Roles, backup, job schedule, support rotation và monitoring | Security/Basis/IT operations |
| Business chấp nhận rủi ro còn lại | Defect list, owner, workaround và signed exception | Business sponsor/cutover manager |

**NO-GO** khi có lỗi nghiêm trọng chưa có biện pháp và phê duyệt phù hợp, như không cân G/L, stock migration thiếu hàng trọng yếu, AP/AR duplicated, interface posting chưa an toàn, không thể xuất hóa đơn hoặc chính sách kiểm soát vi phạm. Hạn chót go-live không phải lý do hợp lệ để che lỗi.

### 11.2. Fallback khác “khôi phục dữ liệu”

Phải phân biệt ba thời điểm:

- **Trước khi target được mở cho người dùng:** có thể lựa chọn dừng, xóa/reload theo phương án kỹ thuật được phê duyệt hoặc quay về bước load trước, với backup và audit trail.
- **Sau khi GO nhưng chưa phát sinh giao dịch trọng yếu:** phạm vi rollback có thể còn nhưng phải bảo đảm interface, quyền, dữ liệu nhập mới và trạng thái nguồn được đồng bộ.
- **Sau khi production đã ghi nhận giao dịch thật ở target:** restore snapshot đơn thuần có nguy cơ **mất PO/GR/GI/billing/payments** mới tạo. Thường cần kế hoạch forward-fix, reversal/compensating entries hoặc chuyển về nguồn có kiểm soát hai chiều; quyết định thuộc governance, không phải lựa chọn tùy ý của tester.

Runbook nên xác định **latest safe rollback point**, thời gian và điều kiện kích hoạt no-go, phương án liên lạc, người phê duyệt, xử lý in-flight transactions, backup/restore verification và cách bảo vệ audit trail. Không đưa ra cam kết RTO/RPO khi chưa rehearsal và chưa có năng lực hệ thống được xác nhận.

### 11.3. Hypercare sau GO

Theo dõi trong các ca đầu và các kỳ kế toán đầu:

- Chứng từ đầu tiên của P2P/O2C/PP được post đúng reference và kỳ.
- Sai lệch stock, giá vốn, GR/IR, AR/AP hoặc asset giữa báo cáo nghiệp vụ với FI/CO.
- Interface queues, batch jobs, lỗi authorization, workflow và duplicate messages.
- Open items legacy chưa giải quyết, invoice đến cho GR trước cutover, returns liên quan sales cũ.
- Kết quả khóa sổ đầu tiên, đối chiếu subledger/G/L, các khoản migration clearing còn treo và reconciliation của hai pháp nhân.

Mỗi lỗi hypercare phải có **owner, severity, chứng từ nguồn, nguyên nhân xác định, workaround được phê duyệt, fix và retest**. Chỉ chuyển sang vận hành bình thường khi các tiêu chí exit hypercare được business/IT chấp nhận.

## 12. Ma trận tình huống kiểm thử cutover

| Test | Đầu vào/điều kiện | Kỳ vọng |
|---|---|---|
| **CT-01 — Freeze source** | Sau C02 user thường cố post GR không nằm trong exception | Bị ngăn hoặc được điều phối đúng quy trình; không làm thay đổi snapshot ngoài kiểm soát |
| **CT-02 — In-flight message** | IDoc/API gửi trước C02 nhưng business posting sau C02 | Được phân loại vào đúng nguồn/đích; không post trùng, có business reference |
| **CT-03 — Master dependency** | Open PO tham chiếu material/BP chưa load | Bước nạp bị chặn đúng hoặc tiền kiểm phát hiện lỗi; không tạo dữ liệu mồ côi |
| **CT-04 — Inventory load** | RM-100 120 × 100.000; FG-200 40 × 250.000 | Target có 120 và 40 ở đúng kho; tổng giá trị 22.000.000 VND theo giả định |
| **CT-05 — AR/AP open items** | AR 8m + 3m; AP 7m + 5m | Đúng 2 open items mỗi nhóm, tổng AR 11m/AP 12m; không duplicates |
| **CT-06 — GR/IR** | 4m hàng đã nhận nhưng chưa invoice | Được xử lý theo migration design và có đường đối chiếu invoice sau go-live |
| **CT-07 — Open PO/SO** | PO 30 chiếc chưa GR; SO 20 chiếc chưa giao | Remaining quantity đúng; không tự phát sinh tồn, AP, AR ngoài thiết kế |
| **CT-08 — Trial balance** | Nợ 38m, Có 38m; inventory đã load theo posting strategy | Target cân; đúng từng account, reconciliation và clearing; không nạp trùng stock |
| **CT-09 — Duplicate import** | Chạy lại cùng batch open invoice | Không tạo thêm bản sao; có kết quả skip/reject/update đúng phương án |
| **CT-10 — Post-freeze GR** | Legacy xuất hiện GR thêm 10 chiếc lúc 18:07 | Exception có owner; không âm thầm đổi snapshot 18:00 |
| **CT-11 — Delta rebaseline** | Nếu duyệt cut-off mới sau GR 18:07 | Stock 23m, GR/IR 5m, trial balance 39m Nợ = 39m Có theo giả định |
| **CT-12 — Intercompany** | Hai company có công nợ/nội bộ chưa đối ứng | Xác định đúng bên, currency, kỳ và delta; không đánh dấu PASS khi một phía thiếu |
| **CT-13 — Period control** | User cố post vào kỳ ngoài phạm vi sau freeze | Hành vi chặn/cho phép đúng design và quyền, không đổi posting date tùy tiện |
| **CT-14 — Smoke P2P/O2C** | Giao dịch thử theo kịch bản sau reconciliation | Document flow, FI/CO và role PASS; tác động test không làm lệch baseline |
| **CT-15 — No-Go trigger** | Critical reconciliation chưa giải thích | Không unlock; có go/no-go decision và fallback owner |
| **CT-16 — First live transaction** | GO được duyệt, mở từng chức năng | Chứng từ thật đầu tiên theo dõi xuyên MM/SD/FI/CO và không duplicate |

Một test FAIL có thể khiến **gate tạm dừng** mà không đồng nghĩa toàn bộ cutover phải hủy ngay. Tùy mức nghiêm trọng, nhóm có thể sửa/retest trong cửa sổ có dư thời gian hoặc kích hoạt no-go. Điều cần chứng minh là **sự phân loại, thẩm quyền quyết định và ảnh hưởng lên critical path**.

## 13. Mẫu runbook và biên bản sign-off có thể tái sử dụng

~~~text
CUTOVER ID:          <mã release/go-live>
System source:       <legacy/client>; System target: <SAP/client>
Business scope:      <company codes, plants, modules và countries>
Last approved build: <transports/config versions>
Official cut-off:    <timezone, ngày giờ>
Owner:               <cutover manager>; Approver: <business sponsor>

TASK ID:             <Cxx hoặc object subtask>
Dependency:          <task phải PASS trước>
Planned/actual start:<date time>
Planned/actual end:  <date time>
Owner/executor:      <người và backup>
Inputs:              <batch ID, extract, mapping, reconciliation>
Action:              <freeze/extract/load/check/approve>
Expected:            <counts, quantity, value, reference, status>
Actual:              <số thực tế và chứng từ tạo>
Evidence:            <run ID, log, report, screenshot, sign-off>
Result:              PASS / FAIL / BLOCKED / N/A
Exception ID:        <mã nếu có>
Recovery action:     <owner, phê duyệt, thời hạn>

GATE Gx:
  Prerequisites met:           Y/N
  Source baseline signed:      Y/N
  Reconciliation signed:       Y/N
  Critical defects resolved:   Y/N
  Risks accepted:              <danh sách, phê duyệt>
  Decision:                    GO / NO-GO / CONDITIONAL GO
  Decision timestamp:          <ngày giờ>
  Signatures:                  <Finance, Operations, IT, Sponsor>
~~~

**Khi chuyển từ một gate sang gate tiếp theo**, không chỉ cập nhật trạng thái “done”. Cần lưu số liệu đầu vào/đầu ra, chứng từ hoặc báo cáo nhận diện, chữ ký xác nhận và thời điểm. Nếu phải chạy lại một batch, giữ dấu vết bản chạy cũ và trạng thái các bản ghi đã được tạo trong target.

## 14. Những sai lầm cutover cần phòng ngừa

1. **Khóa nhầm phạm vi:** dừng người dùng nhưng quên job tự động hoặc interface, dẫn đến post-freeze transaction.
2. **Không thống nhất cut-off:** trích tồn lúc 18:00, AR/AP lúc 20:00 và GR/IR lúc 22:00 rồi so như cùng kỳ.
3. **Chạy load trước khi master data sẵn sàng:** tạo PO/SO lỗi partner, UoM hoặc material view.
4. **Nạp toàn bộ PO/SO lịch sử:** gây tái giao/nhận hoặc bill lại phần đã hoàn tất tại legacy.
5. **Double count stock hoặc AR/AP:** import subledger/material đã post FI rồi ghi thêm G/L opening balance cùng khoản.
6. **Bỏ qua GR/IR và chứng từ đang dở:** invoice đến sau go-live không có reference để clearing.
7. **Coi row count là đủ:** có thể đủ dòng nhưng sai company code, tax, plant, stock type, currency hoặc amount.
8. **Nhầm snapshot với bản mới nhất:** file có thời gian trích muộn có thể chứa giao dịch sau freeze không được chấp thuận.
9. **Không kiểm tài liệu FI/CO:** nhìn tồn vật lý khớp nhưng G/L valuation hoặc WIP sai.
10. **Rerun không chống trùng:** tạo thêm open items, inventory, billing hoặc journal.
11. **Chạy smoke test trên production không kiểm soát:** làm thay đổi số dư opening mà không có kế hoạch tách số.
12. **GO theo giờ mà bỏ gate:** business owner chưa ký, critical defect còn tồn.
13. **Rollback sau khi phát sinh giao dịch thật bằng restore tùy ý:** có thể làm mất chứng từ mới và gây mất đối soát giữa hai hệ thống.
14. **Không theo dõi kỳ đầu:** bỏ sót invoice/return liên quan chứng từ legacy, settlement hoặc migration clearing.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Tại cut-off 18:00, tồn RM-100 là 120 chiếc × 100.000 VND và FG-200 là 40 chiếc × 250.000 VND. Tổng giá trị tồn là bao nhiêu? Có thể chỉ dùng tổng 160 chiếc để nghiệm thu kho không?

**Câu 2.** Dữ liệu nguồn có AR 11 triệu, AP 12 triệu, GR/IR Có 4 triệu, cash 5 triệu, inventory 22 triệu, equity Có 22 triệu. Tổng Nợ/Có bằng bao nhiêu?

**Câu 3.** Đội migration đã nạp stock và phát sinh FI tăng tồn 22 triệu. Nhóm FI lại chuẩn bị journal opening G/L ghi Nợ tồn thêm 22 triệu. Rủi ro chính là gì?

**Câu 4.** Open PO còn 30 chiếc chưa GR và open SO còn 20 chiếc chưa giao. Hai object này có làm phát sinh ngay tồn, AR/AP hay doanh thu chỉ bởi việc tải lên không?

**Câu 5.** Legacy có GR 10 chiếc, giá trị 1 triệu, phát sinh sau freeze lúc 18:07. Tại sao không được chỉ sửa file tồn từ 22 lên 23 triệu rồi tiếp tục?

**Câu 6.** Trước quyết định GO, dữ liệu đã nạp đủ số dòng nhưng AR/AP bị trùng open items và G/L không đối chiếu với kho. Có thể ký GO vì tiến độ không?

**Câu 7.** Đã mở target và ghi nhiều giao dịch production thật. Có thể đơn giản restore snapshot trước GO mà không xử lý các chứng từ mới?

**Đáp án tự đối chiếu:**

1. **22.000.000 VND** = 120 × 100.000 + 40 × 250.000. **Không**: phải kiểm material/plant/storage/stock type, quantity và valuation riêng.
2. **Nợ 38.000.000 VND = Có 38.000.000 VND**; đồng thời phải kiểm mapping/account/subledger.
3. **Double count tài sản/tồn trên G/L**: cùng giá trị được ghi hai lần. Phải đối chiếu posting strategy và bridge entries để chỉ giữ một tác động kinh tế.
4. **Không mặc nhiên.** Open order thể hiện cam kết/nghiệp vụ chưa hoàn tất, không tự thay thế GR/PGI/billing/invoice posting.
5. Vì **cut-off đã ký là 18:00**. Cần xử lý ngoại lệ hoặc phê duyệt rebaseline toàn bộ các đối tượng liên quan, gồm GR/IR và trial balance, không chỉ sửa stock.
6. **Không.** G4/G5 chưa đạt vì có sai lệch hạch toán trọng yếu; phải sửa/retest hoặc theo quy trình no-go.
7. **Không.** Phải đánh giá giao dịch phát sinh sau GO, interface/queue, rollback limit và phương án forward-fix/correction có phê duyệt để không làm mất dữ liệu.

**Ghi nhớ khi làm SAP Functional:** cutover an toàn là chuỗi **khóa đúng phạm vi → snapshot có kiểm soát → xác minh nguồn → nạp theo phụ thuộc → đối chiếu số lượng và giá trị đến FI/CO → ký gate → mở giao dịch có giám sát**. Không coi “load thành công” là go-live thành công nếu thiếu đối chiếu sổ, chứng từ, ngoại lệ và người chịu trách nhiệm xác nhận.
