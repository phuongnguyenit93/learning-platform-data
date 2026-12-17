# Kiểm tra tác động đến chứng từ mở, số dư và dữ liệu chủ hiện hữu

## 1. Mục tiêu và tình huống nghiệp vụ

Trong một đợt **thay đổi cấu hình SAP** hoặc **cutover** sang quy trình/hệ thống mới, đội dự án có thể kiểm tra thành công việc tạo chứng từ *mới* nhưng vẫn phát sinh lỗi khi xử lý những chứng từ **đã tồn tại trước ngày chuyển đổi**. Ví dụ: một purchase order (PO) còn nhận hàng dở dang, một goods receipt (GR) chưa được hóa đơn hóa, một sales order đang giao từng phần, hoặc một internal order chưa quyết toán có thể tiếp tục mang dữ liệu và trạng thái của thiết kế cũ. Nếu logic mới định khoản sang tài khoản khác hoặc dữ liệu chủ đã đổi, phần phát sinh tiếp theo có nguy cơ không đối ứng đúng với số dư cũ.

Bài học nằm trong chương **Thay đổi và chuyển đổi** thuộc phạm vi **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trọng tâm là **đánh giá tác động trước thay đổi, giữ liên tục dòng chứng từ và đối soát dữ liệu trước–sau cutover**, không chỉ kiểm tra một transport hoặc một màn hình cấu hình.

Kết thúc bài học, người học có thể:

1. Phân loại **thay đổi cấu hình, thay đổi dữ liệu chủ, thay đổi logic tích hợp và chuyển đổi dữ liệu** theo phạm vi ảnh hưởng.
2. Lập danh sách **chứng từ mở** cần quyết định: hoàn tất trước cutover, mang sang hệ thống mới, chuyển đổi hay hủy hợp lệ.
3. Chụp và đối chiếu **số dư FI/CO, subledger, GR/IR, tồn kho, công nợ, WIP và tài sản** mà không đếm hai lần.
4. Kiểm tra **dữ liệu chủ hiện hữu** (BP, material, G/L, cost center, asset, BOM/routing...) cùng quan hệ, hiệu lực và tham chiếu từ chứng từ cũ.
5. Thiết lập **cutover rehearsal, test cases, reconciliation controls, go/no-go gate và phương án khắc phục** có bằng chứng.

> **Giới hạn áp dụng:** Quy trình SAP ERP, SAP S/4HANA on-premise/private cloud/public cloud, LE-WM/EWM và các giải pháp tích hợp có chức năng, giao diện, cách tổ chức transport/cấu hình và migration khác nhau. Các ví dụ là **giả định đào tạo**; loại tài khoản, số chứng từ, tính năng đổi tổ chức và các hành vi xác định lại dữ liệu phụ thuộc thiết kế thực tế. Không thực hiện thay đổi dữ liệu hoặc khóa kỳ trên production chỉ theo bài minh họa.

## 2. Đọc đúng đối tượng bị ảnh hưởng

### 2.1. Bốn lớp cần xem đồng thời

| Lớp | Ví dụ | Câu hỏi bắt buộc |
|---|---|---|
| **Configuration/customizing** | Account determination, movement type control, pricing/tax procedure, document type, field status, posting period, settlement profile | Thay đổi có hiệu lực ở cấp tổ chức, thời gian, loại chứng từ và bước nào? |
| **Master data** | Business Partner (BP), customer/supplier role, material, plant/SLoc, G/L, cost center, asset, BOM, work center | Giá trị/quan hệ mới có hợp lệ với các đối tượng và chứng từ đang tồn tại không? |
| **Transactional/in-flight data** | Open PO/SO, delivery, GR/IR, supplier invoice, production order, WT, WBS/internal order | Bước đã post, chưa post, đã đảo hay đang chờ xác nhận? Bước kế tiếp dùng dữ liệu cũ hay mới? |
| **Financial/analytical balances** | G/L, AP/AR, GR/IR, stock value, fixed assets, WIP, order cost, settlement, báo cáo KPI | Tổng và chi tiết trước–sau còn khớp theo company, ledger, kỳ, currency, đối tượng không? |

**Không đồng nhất các lớp.** Đổi cost center trên material hoặc asset master không tự chuyển các khoản chi phí đã ghi vào cost center trước đó. Đổi tax code mặc định không tự sửa hóa đơn đã post. Đổi account determination không bảo đảm tất cả chứng từ chưa hoàn tất sẽ dùng lại đúng tài khoản cũ; phải kiểm tra **từng điểm posting tiếp theo**.

### 2.2. “Chứng từ mở” không phải một trạng thái chung

| Nhóm | Ý nghĩa “mở” thường gặp | Cách kết thúc hoặc mang sang |
|---|---|---|
| **FI AP/AR open item** | Khoản phải trả/phải thu chưa được clearing theo quy tắc tài khoản | Thanh toán/clearing hợp lệ hoặc chuyển số dư item-level có reference |
| **PO item** | Còn quantity chưa GR, hoặc còn phần đã GR chưa invoice; các cờ final delivery/final invoice có ngữ nghĩa riêng | Nhận/IR hết, đóng hợp lệ hoặc migrate trạng thái từng item |
| **Sales order / schedule line** | Còn quantity chưa giao hoặc chưa billing, có thể có confirmed quantities | Hoàn tất, hủy theo quy trình hoặc chuyển order và mối liên kết delivery/billing |
| **Outbound delivery** | Có thể pick/pack chưa đủ, PGI chưa post hoặc post rồi nhưng billing chưa tạo | Phân biệt trạng thái logistics với billing/AR |
| **Production order** | Chưa release, còn GI/confirmation/GR hoặc chi phí/WIP chưa settle | Hoàn tất kỹ thuật/kế toán hợp lệ hoặc bảo toàn dữ liệu order đang chạy |
| **Internal order / WBS** | Có actual costs, commitment, settlement rule và residual theo kỳ | Tiếp tục theo rule, settle phần hợp lệ hoặc migrate đối tượng cùng history |
| **Warehouse WT/TO** | Lượng pick/putaway chưa được confirm đầy đủ | Hoàn tất/chuyển tiếp task theo năng lực hệ thống; bảo toàn stock nguồn–đích–transit |
| **Accounting period** | Kỳ vẫn được phép post hoặc có posting tạm/parked | Kiểm soát cut-off, số dư, late postings; không xem “kỳ mở” như chứng từ mở |

Một PO có thể đã **GR đủ** nhưng vẫn còn **IR chưa đủ**. Một sales order có thể đã giao đủ nhưng **chưa billing**. Một production order có thể **TECO** nhưng vẫn có bước kết toán cuối kỳ; không nên lọc toàn bộ “open documents” bằng duy nhất một trạng thái chung.

### 2.3. Tình huống đổi cấu hình chỉ áp dụng cho giao dịch mới

Đặc biệt cần phân biệt ba kiểu hiệu lực:

1. **Thiết lập chỉ được đọc khi tạo chứng từ**: chứng từ cũ có thể giữ các trường/điều kiện đã được sao chép từ master và customizing tại thời điểm tạo.
2. **Thiết lập được xác định lại ở bước tiếp theo**: invoice, billing, settlement hay goods movement có thể đọc quy tắc mới tùy chức năng và cấu hình.
3. **Thiết lập ảnh hưởng cách báo cáo/điều hướng dữ liệu hiện hữu**: số liệu gốc không đổi nhưng classification, authorization, mapping hoặc logic phân nhóm mới làm báo cáo khác đi.

Không áp một giả định cho mọi trường SAP. **Phải thiết kế ca thử trên chứng từ được tạo trước thay đổi nhưng hoàn tất sau thay đổi.** Đây là điểm thường bị bỏ sót khi chỉ chạy kiểm thử “new document to new document”.

## 3. Ma trận tác động theo phân hệ

| Phân hệ / thay đổi điển hình | Chứng từ hoặc số dư cần bảo vệ | Dữ liệu chủ / cấu hình trọng tâm | Rủi ro sau cutover |
|---|---|---|---|
| **FI–GL / account mapping** | Journal entries đã post, open/clearing accounts, TB theo ledger | G/L master, chart of accounts, posting keys/rules, account determination | Posting mới vào G/L mới nhưng dư cũ còn ở G/L cũ; lệch báo cáo phân loại |
| **AP/AR / BP** | Vendor/customer open items, down payments, credit memos, payment blocks | BP role, reconciliation account, payment terms, tax/withholding, bank data | Mất tham chiếu đối tác, trùng BP, clearing sai hoặc báo cáo công nợ sai |
| **MM purchasing / GR–IR** | PO open qty, GR not invoiced, IR without corresponding GR | Material, supplier, purchasing info, valuation, account determination, invoice verification | Quantity hoặc GR/IR cũ không được đối ứng bởi invoice/movement sau đổi |
| **Inventory / logistics** | Stock quantities/value theo plant/SLoc/batch/stock type, stock in transfer | Material UoM, valuation type, plant/SLoc, batch/HU, movement type, WM/EWM mapping | Tồn bị nhân đôi hoặc bị bỏ sót trong kho trung gian; giá trị không bằng sổ |
| **SD order-to-cash** | Open SO/delivery/billing, credit memos và AR | Customer sales area, pricing/tax classification, shipping, revenue account determination | Giá/thuế ở billing khác expected, delivery không nối đúng order |
| **PP manufacturing** | Production order, open reservations, confirmation/GI/GR, WIP | BOM, routing, production version, work center, order type và cost object | Lệnh đang chạy dùng component/routing lệch; cost hoặc WIP rơi sai đối tượng |
| **CO allocation/settlement** | Cost center balance, internal order/WBS costs, unsettled amounts | Cost center validity, profit center, settlement rule/profile, tracing factor | Sender/receiver không hợp lệ, allocation/settlement bỏ sót hoặc đếm đôi |
| **FI-AA assets** | Acquisition value, accumulated depreciation, NBV, AuC | Asset master/class, depreciation areas/keys, assignment, capitalization date | Sai kỳ khấu hao hoặc bỏ sót AuC/asset balances |
| **Tax/foreign currency** | Input/output tax items, VAT accounts, open foreign-currency AR/AP | Tax codes/conditions, rates/effective date, exchange rate type, currencies | Sai tax base hoặc FX do đổi logic giữa chứng từ gốc và chứng từ hoàn tất |
| **Interface / reporting** | IDoc/API/queue pending, KPI/report historical/current | Mapping versions, external IDs, interface sequencing, analytical source | Replay trùng message, ghi chứng từ trùng hoặc báo cáo thiếu dữ liệu do refresh lag |

Ma trận này là **khung gợi ý**, không chứng minh công ty sử dụng đủ mọi phân hệ. Đối với từng thay đổi thực tế, chọn đúng đối tượng chịu tác động và ghi **business owner**, test scope, điểm kiểm chứng và mức ưu tiên.

## 4. Xác định phạm vi thay đổi, baseline và phạm vi cut-off

### 4.1. Hồ sơ thay đổi tối thiểu

Trước khi nhập một transport hay chạy migration, lập phiếu đánh giá có thể truy vết:

| Trường | Nội dung |
|---|---|
| **Change ID / business requirement** | Yêu cầu nghiệp vụ và lý do thay đổi |
| **As-is → to-be** | Giá trị cấu hình/logic/master mapping cũ và mới, nơi sử dụng |
| **System/tenant/client** | DEV/QAS/PROD, edition, release, integration endpoints liên quan |
| **Organizational scope** | Company code, controlling area, sales/purchasing org, plant, SLoc, warehouse, ledger, fiscal period |
| **Effective point** | Ngày/giờ bắt đầu, timezone, posting date hay document date quyết định hiệu lực, restart/cache khi liên quan |
| **Object population** | Số master records, open documents, stock/balances và interfaces chịu tác động |
| **Dependency** | Những bước phải làm xong trước/sau; hệ thống liên quan và người chịu trách nhiệm |
| **Evidence/approval** | Config snapshot, impact list, test IDs, người duyệt và phương án chuyển đổi |
| **Rollback/forward-fix decision** | Khi nào có thể hoàn nguyên, khi nào phải xử lý bằng chứng từ đảo/điều chỉnh |

**Ngày hiệu lực cấu hình khác ngày hạch toán.** Một thay đổi có thể được triển khai lúc 22:00 nhưng doanh nghiệp chọn kỳ kế toán bắt đầu ngày hôm sau; một chứng từ mở đã tạo tháng trước vẫn được invoice tháng sau. Cần nói rõ bộ quy tắc nào được dùng ở **mỗi bước tiếp theo**.

### 4.2. Chụp baseline trước khi thao tác

Mọi lượng tồn và số dư cần chụp ở **một cut-off có timestamp**, thống nhất company/ledger/currency/status và có khả năng dựng lại từ chứng từ:

1. **Configuration baseline:** thiết lập có liên quan, transport/build, giá trị khóa, ngày hiệu lực và system/client.
2. **Master baseline:** khóa BP/material/asset/cost center, số lượng bản ghi, quan hệ/cấp tổ chức, mapping cũ–mới, trạng thái active/blocked.
3. **Open-document baseline:** document/item, ordered/delivered/received/invoiced/cleared/remaining quantity, references, user status, fiscal period, currency và giá trị đang mở.
4. **Financial baseline:** trial balance theo G/L/ledger/currency, AP/AR open items, GR/IR, inventory value, asset reconciliation, CO balances, WIP/settlement residual.
5. **Interface baseline:** message/queue IDs chưa xử lý, last successful timestamp, retry status, số lượng theo từng trạng thái; nếu dùng warehouse/MES thì lưu thêm task/confirmation đang mở.

Lưu **nguồn báo cáo, filter variant, ngày/giờ, user role và bản xuất có kiểm soát**. Một ảnh số tổng trên dashboard không đủ cho kiểm tra sau chuyển đổi nếu không truy được dòng gốc.

### 4.3. Công thức bảo toàn và phạm vi so sánh

Đối với một lớp sổ tại cùng currency, ledger, công ty và bộ lọc:

~~~text
Closing balance
  = Opening balance + Net valid postings during interval
    + Approved conversion adjustments

Open item balance
  = Brought-forward open amount + New items
    - Valid clearings/reversals/adjustments in the defined scope

Physical/book stock (per material, plant, SLoc, batch, stock type)
  = Opening stock + Receipts - Issues
    + Net transfers/conversion adjustments

Inventory value as of cutoff
  = Reconciled valuation by material/valuation segment
    (không suy đơn giản bằng số lượng × giá PO khi còn valuation differences)
~~~

Trong các phép so sánh, phải tách **debit/credit**, **document/local/group currency**, **số lượng theo base UoM**, **posting date và document date**, **reversed/canceled/parked/posted**. Không cộng báo cáo MM stock value với số dư inventory G/L như hai tài sản khác nhau; đó là hai **góc nhìn cần đối chiếu** trên cùng đối tượng.

**Reconciliation delta** được định nghĩa là số hệ thống sau chuyển đổi trừ số kỳ vọng theo roll-forward. Nếu delta bằng 0 ở cấp tổng nhưng từng BP, PO item hoặc G/L sai, **chưa đạt**; phải drill xuống cấp tối thiểu theo business key.

## 5. Đánh giá chứng từ mở theo trạng thái và điểm kế tiếp

### 5.1. Tạo danh sách open document đúng bản chất

Để tránh bỏ sót, người làm SAP Functional phân loại từng đối tượng theo **đã tạo, đã phê duyệt, đã ghi sổ một phần, bị chặn, đã hủy/đảo, còn cần xử lý**. Những cặp cần đối chiếu cụ thể:

| Luồng | Chứng từ hiện tại | Bước có thể diễn ra sau cutover | Câu hỏi bắt buộc |
|---|---|---|---|
| **P2P** | PO chưa GR đủ | GR mới, thay lịch, close item | Mapping material/plant/SLoc, valuation/account determination mới có hợp lệ? |
| **P2P** | GR đã post nhưng chưa IR đủ | Supplier invoice, invoice block, clearing GR/IR | Có giữ được tham chiếu PO/GR và đối ứng tài khoản/giá trị đã post? |
| **AP/AR** | FI open items | Payment, clearing, credit memo | BP/reconciliation account, due date, payment method và original ID có còn khớp? |
| **O2C** | SO đã tạo, giao chưa đủ | Delivery, PGI, repricing, cancellation | Ship-to/material/pricing, delivery dates và stock mới có phù hợp? |
| **O2C** | Delivery đã PGI, chưa billing | Billing, returns, revenue/tax posting | Tax/pricing có bị xác định lại? Còn document flow và posting references? |
| **PP** | Production order đã release nhưng GI/confirmation/GR còn mở | GI, backflush, confirmation, GR và costing | BOM/order components, master UoM, plant/work center, CO receiver còn hợp lệ? |
| **CO/PS/PM** | Internal order/WBS/maintenance order còn chi phí | Allocation, WIP, settlement | Settlement rule, receiver, cost element và trạng thái có dùng được sau thay đổi? |
| **FI-AA** | AuC, asset tăng/giảm chưa hoàn tất | Capitalization, transfer, depreciation | Asset class/area/key và ngày bắt đầu khấu hao có được bảo toàn? |
| **WM/EWM** | WT/TO và HU đang ở transit | Confirm/removal/putaway, retry | Bin và stock identity mới có gây mất task hoặc hạch toán trùng không? |

Đối với mỗi dòng **open document**, tối thiểu giữ:

~~~text
Object type / document ID / item / fiscal year (khi phù hợp)
System-client / company-plant-SLoc / currency-UoM
BP/material / source & destination / account assignment
Status hiện tại / confirmed quantity / open quantity
Giá trị và chứng từ đã post / phần chưa post
Ngày và kỳ gốc / expected next action
Rule hoặc mapping mới có liên quan / owner / quyết định xử lý
~~~

Không lấy **cờ delivery completed/final invoice** làm phép cộng số lượng duy nhất. Có trường hợp item hoàn tất theo chính sách tolerance hoặc thao tác đóng sớm dù ordered quantity không bằng received/invoiced quantity; phải đọc **document history, quantity, value và business reason**.

### 5.2. Quyết định theo bốn nhóm xử lý

| Quyết định | Khi phù hợp | Điểm kiểm soát |
|---|---|---|
| **Hoàn tất trước cutover** | Có thể post GR/IR, billing, settlement hợp lệ trước freeze mà không ảnh hưởng giao nhận | Đảm bảo chứng từ cuối cùng được đối chiếu và không phát sinh muộn |
| **Mang nguyên tham chiếu và xử lý tiếp** | Hệ thống mới hỗ trợ open item/transaction cùng định danh và logic được kiểm chứng | Mapping object/key, trạng thái, account determination, next posting, UAT end-to-end |
| **Chuyển đổi/migrate có kiểm soát** | Đổi system, org structure hoặc object không thể dùng nguyên dạng | Mapping old→new, lượng/giá trị, document lineage, migration log, reconciliations |
| **Hủy/đóng theo nghiệp vụ** | Giao dịch không còn nhu cầu hoặc không còn đủ điều kiện xử lý | Phê duyệt business owner, đúng loại reversal/closure, không xóa lịch sử FI/stock |

Không **đóng hết PO/SO cho gọn cutover** khi nhu cầu kinh doanh vẫn tồn tại. Nếu cần tạo chứng từ thay thế, cần xử lý cam kết cũ, giữ tham chiếu cũ–mới và kiểm tra không bị double procurement/delivery hoặc double payable.

### 5.3. Các kiểm tra “giao dịch bắc cầu”

Một bộ kiểm thử tối thiểu nên gồm **ba trường hợp** cho mỗi thay đổi trọng yếu:

1. **Giao dịch cũ đã hoàn tất trước cutover:** không thay đổi số dư/chứng từ lịch sử ngoài những bút toán điều chỉnh được duyệt.
2. **Giao dịch cũ còn mở và hoàn tất sau cutover:** chứng từ tiếp theo chạy được, giữ quan hệ nguồn và định khoản/thuế/chi phí đúng thiết kế.
3. **Giao dịch mới hoàn toàn sau cutover:** áp dụng cấu hình mới đúng business rule.

Chỉ test trường hợp (3) là **không đủ**. Rủi ro đặc biệt lớn ở GR/IR, open AP/AR, SD billing sau PGI, CO settlement của chi phí cũ và asset depreciation sau master conversion.

## 6. Đối soát số dư và kiểm tra không đếm hai lần

### 6.1. FI–GL, AP/AR và GR/IR

Với FI, cần so sánh **trial balance theo company/ledger/fiscal period/G/L/currency** với tổng chi tiết các subledgers. AP/AR reconciliation accounts phản ánh tổng các open/cleared items theo cấu hình; **không cộng tổng AP/AR open items lên trial balance một lần nữa**.

| Kiểm soát | Điều cần so | Lỗi phổ biến |
|---|---|---|
| **AP** | Total vendor open items so với reconciliation G/L trong cùng scope, sau khi xét clearing và các postings liên quan | BP được map thành hai ID, một item bị migrate hai lần |
| **AR** | Customer open items, down payments/credit notes, A/R reconciliation G/L | Đơn hàng/billing cũ không nối customer mới, khoản thanh toán clearing sai |
| **GR/IR** | Net và chi tiết **PO/item**, các posting DR/CR và open mismatches | Số dư net = 0 nhưng nhiều PO items lệch ngược chiều; GL mới không bù GL cũ |
| **Inventory** | MM valuation quantity/value vs inventory G/L theo valuation/ledger | Cộng sai stock transfer, batch/special stock hoặc material document chưa post FI |
| **Fixed assets** | Acquisition cost, accumulated depreciation, NBV vs G/L/ledger/area | Cộng lặp nhiều depreciation areas hoặc mất asset subnumber |
| **CO/WIP** | Cost center/order balances, WIP/variance/settlement postings vs ledger | Đếm CO allocation như một chi phí mới; thiếu receiver/cost object |

### 6.2. Các công thức kiểm soát độc lập

Ví dụ đối chiếu **GR/IR cho một PO item**, cùng đơn giá/đồng tiền, chưa có price variance, freight, FX, credit memo, reversal:

~~~text
GR value posted (net of reversals) = GR quantity × đơn giá phù hợp
IR value posted (net of reversals) = Invoice quantity × đơn giá phù hợp

GR/IR outstanding value = GR posted value - IR posted value
  Dương: credit GR/IR theo quy ước minh họa
  Âm: debit GR/IR theo quy ước minh họa

Open PO quantity = PO ordered quantity - net GR quantity
Received-not-invoiced quantity = GR quantity - IR quantity
  (có thể âm nếu invoice vượt GR theo chính sách hợp lệ)
~~~

Trong SAP thực tế, cần đọc **posted GR/IR values** từ material/accounting/invoice documents vì price differences, exchange rates, GR-based invoice verification, account assignment và tax có thể thay đổi giá trị. Không ép giá trị chứng từ theo phép nhân đơn giá PO nếu chúng có cơ sở định giá khác.

**Ví dụ ngụy an toàn:** một PO item GR/IR credit **3 triệu** và một item khác debit **3 triệu** tạo **số dư G/L ròng bằng 0**. Nhưng hai item vẫn cần quyết toán hoặc xử lý riêng; không thể ký “không còn GR/IR open” dựa vào net G/L.

### 6.3. Roll-forward thay vì chỉ so hai ảnh chụp

Nếu số dư tại D0 trước cutover là **10 triệu VND**, sau D0 có posting tăng hợp lệ **3 triệu**, posting giảm/clearing hợp lệ **2 triệu**, và không có conversion adjustment, kỳ vọng sau là **11 triệu VND**, không phải 10 triệu.

~~~text
Expected post-cutover balance
  = 10.000.000 + 3.000.000 - 2.000.000
  = 11.000.000 VND

Reconciliation delta
  = Actual post-cutover balance - 11.000.000 VND
~~~

Khi dùng số có dấu, thống nhất hướng debit/credit; “tăng/giảm” trong ví dụ là **tăng/giảm theo hướng quy ước của số dư đang xem**, không phải quy tắc chung cho mọi tài khoản. Với tài khoản reconciliation/clearing, phải theo **business key**, không chỉ số tổng.

### 6.4. Sai lệch hợp lệ và sai lệch không chấp nhận

| Loại delta | Có thể hợp lệ? | Điều kiện |
|---|---|---|
| Rounding, FX revaluation | Có thể | Đã được tính bằng rule/kỳ/currency được duyệt, có tài khoản và chứng từ |
| Late posting sau cut-off | Có thể | Có log, posting date, approval và được đưa vào roll-forward |
| Phân loại lại G/L được phê duyệt | Có thể | Có journal/migration entry liên kết old→new, không mất giá trị |
| Chênh giữa report snapshot và GL real-time | Chưa kết luận | Xác định thời điểm refresh, scope và reference |
| Item cũ mất khỏi báo cáo nhưng không có clearing/migration evidence | **Không** | Phải truy document ID, mapping và nguồn gốc biến động |
| Tồn MM bị tăng hai lần khi migrate và replay GR | **Không** | Phải dừng xử lý lặp, truy posting/reversal và sửa theo quy trình |

## 7. Dữ liệu chủ hiện hữu: từ mapping đến tính toàn vẹn tham chiếu

### 7.1. Master data không được xem như danh sách mã độc lập

| Đối tượng | Dữ liệu và quan hệ cần giữ | Trường hợp dễ lỗi |
|---|---|---|
| **BP customer/supplier** | ID cũ–mới, role, company code, sales/purchasing org, tax ID, payment terms, reconciliation account | Merge BP làm hai supplier trùng một; open invoices không map đủ role |
| **Material** | Old/new material, base/alternative UoM, plant, valuation, batch/serial profile, purchasing/sales views | Một PO item quy đổi BOX→EA sai hoặc material mới thiếu plant view |
| **G/L** | Chart of accounts, account type, posting control, reconciliation/clearing status, old/new mapping | Mã G/L mới chưa active hoặc không cho post cùng loại nghiệp vụ |
| **Cost center/profit center** | Controlling area, company code, validity, hierarchy và time-dependent assignment | Cost center cũ hết hạn khi internal/production order còn open |
| **Asset** | Asset/subnumber, class, depreciation areas/keys, start date, accumulated depreciation, NBV | Tài sản được chuyển nhưng thiếu accumulated depreciation hoặc sai kỳ |
| **BOM/routing/work center** | Validity, alternative BOM, production version, capacity, operation, component quantity | Production order cũ dùng copied components khác master mới; backflush sai |
| **Warehouse** | Plant/SLoc/warehouse, storage type/bin, HU/batch/stock type, stock owner | Có vật tư nhưng stock nằm sai segment, WT open không thể confirm |
| **Settlement/costing** | Settlement profile/rule, receiver category, cost element/G/L, allocation cycle | Order có actual cost nhưng receiver bị thay/hết hiệu lực |

**Đếm bản ghi chưa đủ.** Nếu số lượng material master trước và sau bằng nhau nhưng hai material bị swap mapping, document item có thể gắn sai hàng hóa. Cần đối soát **business key, organizational extension, trạng thái, quan hệ và những chứng từ đang tham chiếu**.

### 7.2. Ma trận mapping và kiểm tra toàn vẹn

Mẫu cho mỗi object:

~~~text
Object type / old system / old key
Target system / new key / target organizational level
Effective date / validity interval / status active-blocked
Mapping rule / approved business owner / reference data source
Dependent open document count / quantity / amount (nếu có)
Validation result / collision-unmapped-duplicate indicator
Migration batch ID / log / exception owner
~~~

Các nguyên tắc quan trọng:

1. **Không có duplicate hoặc collision không được giải thích:** hai mã cũ cùng trỏ một mã mới chỉ hợp lệ nếu đã được phê duyệt nghiệp vụ và có chiến lược bảo toàn lịch sử/clearing.
2. **Không có orphan references:** PO item, invoice, production order, WBS/asset, open FI items đều phải có BP/material/G/L/cost object/receiver hợp lệ trong hệ thống đích.
3. **Đúng cấp tổ chức:** BP còn hoạt động ở company code và purchasing/sales area cần thiết; material được extend sang plant/SLoc hoặc warehouse được sử dụng.
4. **Đúng thời gian hiệu lực:** tax, pricing condition, cost center, settlement rule và asset depreciation start phải phù hợp ngày xử lý sau cutover.
5. **Đúng đơn vị:** nếu quy đổi từ BOX sang EA, số lượng, giá theo đơn vị, outstanding commitments và inventory phải dùng conversion factor được xác nhận.

Không có yêu cầu mọi field cũ phải được chuyển nguyên trạng: có trường bị thay thế bởi mô hình dữ liệu mới. Nhưng phải có **mapping rule, bằng chứng kiểm tra và cách truy lại giá trị gốc**, tránh “mất dữ liệu” không thể giải thích.

### 7.3. Thay master không tự sửa mọi dữ liệu cũ

Trong SAP, nhiều chứng từ đã **copy** dữ liệu khách hàng, địa chỉ, giá, tax condition hoặc BOM components khi tạo. Việc đổi BP/material master có thể **không tác động trở lại** chứng từ đã tạo; các bước downstream có thể lấy giá trị từ chứng từ gốc, master hiện hành hoặc tính lại theo rule tùy quy trình.

Vì vậy cần kiểm thử rõ:

- PO trước cutover vẫn nhận đúng material, UoM, giá trị và supplier sau khi master đổi?
- Sales order trước cutover khi billing có dùng tax/pricing cũ hay xác định lại; kết quả có theo chính sách hiệu lực?
- Production order đã release có giữ components/reservations đúng hay cần thay đổi order một cách có kiểm soát?
- Asset master đổi cost center giữa kỳ ảnh hưởng khấu hao kỳ nào; các bút toán đã post có giữ reference?
- Internal order/WBS có settlement rule trỏ đến receiver hết hiệu lực sau thay đổi không?

**Không trực tiếp sửa field trong bảng SAP** để buộc chứng từ cũ hợp lệ. Sử dụng chức năng nghiệp vụ/migration được hỗ trợ, có traceability và phê duyệt; bảo toàn những chứng từ đã post.

## 8. Điều phối cutover: rehearsal, freeze, go/no-go và fallback

### 8.1. Một lịch minh họa theo mốc D0

| Mốc | Công việc | Điều kiện hoàn tất |
|---|---|---|
| **D−14 đến D−7** | Chốt inventory of changes, master mapping, open-document inventory, UAT bridging | Có owners, số lượng và rủi ro được phân loại |
| **D−6 đến D−3** | Dry run migration/cutover trên môi trường test có dữ liệu đại diện | Logs, các phép đếm, tài chính/stock reconciliation có kết quả |
| **D−2** | Chốt danh sách defects, runbooks, quyết định chứng từ nào hoàn tất/migrate | Defects trọng yếu đã xử lý hoặc có quyết định kiểm soát |
| **D−1** | Business freeze theo phạm vi, chụp baseline, xác nhận interface queues | Cut-off và người duyệt được ghi rõ |
| **D0** | Triển khai change/migration theo thứ tự phụ thuộc, kiểm soát posting | Từng batch có execution ID và restart logic |
| **D+1** | Reconcile open documents, balances, master and interfaces; chạy smoke tests | Đạt gates hoặc kích hoạt contingency |
| **D+2 đến D+N** | Hypercare, theo dõi late postings, xử lý exception và xác nhận business sign-off | Các điều chỉnh có reference và tài liệu đóng sự cố |

Các mốc là **ví dụ quản trị**, không phải ngày bắt buộc trong SAP. Nếu chuyển đổi được thực hiện cuối tuần, cần quy ước **timezone, thời gian dừng giao dịch và posting date** cụ thể. Nếu không thể dừng toàn bộ đơn vị, sử dụng delta capture/cut-off sequencing đã được kiểm thử.

### 8.2. Sơ đồ cutover gate

~~~mermaid
flowchart TD
    A[Đăng ký thay đổi & impact assessment] --> B[Chụp baseline: config, master, open docs, balances]
    B --> C[Mapping và rehearsal]
    C --> D{Rehearsal đạt gate?}
    D -->|Không| E[Fix defects / re-test / cập nhật runbook]
    E --> C
    D -->|Có| F[Freeze/cut-off theo phạm vi]
    F --> G[Transport / conversion / tích hợp theo trình tự]
    G --> H[Smoke test: old-open + new-doc scenarios]
    H --> I[Reconcile master, docs, balances, queues]
    I --> J{Business + FI/CO owners sign-off?}
    J -->|Có| K[Go-live và hypercare]
    J -->|Không| L[Quyết định hold, corrective posting hoặc fallback]
    L --> I
~~~

Không gọi **rollback** đơn giản là trả transport về phiên bản trước. Sau khi hệ thống mới đã post giao dịch thật, rollback configuration **không tự đảo goods movements, supplier invoices, FI entries hoặc interface messages**. Phải tách:

- **Technical rollback:** trả lại phiên bản cấu hình/code nếu được hỗ trợ và kiểm soát dependency.
- **Data restoration:** phục hồi dữ liệu từ backup/snapshot theo khả năng và chính sách, có đánh giá mất mát giao dịch sau snapshot.
- **Business reversal/correction:** đảo/điều chỉnh chứng từ đã post bằng chức năng chuẩn, có reference.
- **Forward fix:** giữ dữ liệu đã post, sửa mapping/config và chạy lại phần còn lỗi có kiểm soát.

**Go/no-go** phải dựa trên dữ liệu và chủ sở hữu phê duyệt; không thể lấy thông báo “transport import successful” làm chứng cứ rằng tài chính, tồn kho và chứng từ mở đã an toàn.

### 8.3. Phân vai trong cutover

| Vai trò | Trách nhiệm quyết định |
|---|---|
| Functional owner FI/CO | Ledger, G/L, AP/AR, GR/IR, WIP/settlement, reconciliation và kỳ hạch toán |
| Functional owner MM/SD/PP/Logistics | PO/SO/order đang mở, stock, delivery, warehouse tasks, quy tắc vận hành |
| Data migration/master owner | Mapping, completeness, duplicates, dependent references, dữ liệu chuyển đổi và exception |
| Technical/integration owner | Transport, jobs, queue/messages, restart/retry logic và evidence kỹ thuật |
| Test/UAT lead | Test matrix old/new, bridges, defect severity và bằng chứng retest |
| Cutover manager/business approver | Freeze, trình tự, escalation, go/no-go, contingency và sign-off |

Mỗi bước nên có **start/end timestamp, command/app, người thực hiện, run ID, expected output, actual, bằng chứng và cách dừng an toàn**. Tránh lịch cutover chỉ gồm tên nhiệm vụ mà không có tiêu chí kiểm soát.

## 9. Ví dụ xuyên suốt: thay đổi tài khoản GR/IR khi còn PO mở

### 9.1. Dữ kiện tại cut-off D0

Đây là **tình huống giả định độc lập để học kiểm tra tác động**. Công ty **VN01**, plant **P01**, SLoc **0001**, supplier **SUP-10**, material **MAT-A**. Một PO có **100 EA**, đơn giá chưa thuế **100.000 VND/EA**. Trước D0 đã post:

- **GR 60 EA**, giá trị **6.000.000 VND** theo đơn giá được giả định cố định.
- **Supplier invoice cho 40 EA**, giá trị net **4.000.000 VND**, VAT đầu vào **10%** giả định được khấu trừ hoàn toàn: **400.000 VND**.
- Chưa thanh toán; không có giá chênh, ngoại tệ, freight, reversals, tồn đầu kỳ hoặc chứng từ khác của đúng scope này.
- PO dùng **PO-based invoice verification** và các invoice theo lượng trong ví dụ được hệ thống chấp nhận. Toàn bộ số tiền minh họa bằng **VND**; tax rate không đại diện cho luật thuế đang áp dụng.
- Dữ liệu BP/material, plant, valuation, G/L và quyền thao tác đều hợp lệ trong hệ thống trước D0.

Kỳ vọng chứng từ theo sơ đồ định khoản giản lược:

| Sự kiện đã post trước D0 | Debit (Nợ) | Credit (Có) | Giá trị |
|---|---|---|---:|
| GR 60 EA | Inventory | GR/IR **A** | 6.000.000 |
| Invoice 40 EA | GR/IR **A** | — | 4.000.000 |
| Invoice 40 EA | Input VAT | — | 400.000 |
| Invoice 40 EA | — | Supplier payable | 4.400.000 |

Trong bảng, **GR/IR A** là tên tài khoản giả định, không phải mã G/L chuẩn SAP.

### 9.2. Chụp số dư và hai kiểu open quantity

| Chỉ tiêu ở D0 | Công thức | Kết quả |
|---|---|---:|
| Giá trị PO đầy đủ | 100 × 100.000 | **10.000.000 VND** |
| Lượng PO chưa GR | 100 − 60 | **40 EA** |
| Giá trị GR đã post | 60 × 100.000 | **6.000.000 VND** |
| Lượng đã GR nhưng chưa invoice | 60 − 40 | **20 EA** |
| GR/IR outstanding credit | 6.000.000 − 4.000.000 | **2.000.000 VND** |
| Inventory increase theo scope | 60 × 100.000 | **6.000.000 VND** |
| Input VAT posted | 4.000.000 × 10% | **400.000 VND** |
| AP open item (chưa trả) | 4.000.000 + 400.000 | **4.400.000 VND** |

Kiểm tra cân bằng ledger **chỉ trong các postings minh họa**:

~~~text
Debit balances = Inventory 6.000.000 + Input VAT 400.000
               = 6.400.000 VND

Credit balances = GR/IR A 2.000.000 + AP 4.400.000
                = 6.400.000 VND

Debit - Credit = 0
~~~

**Hai lượng còn mở không giống nhau:** PO còn 40 EA chưa nhận; đồng thời đã nhận 20 EA chưa invoice. Số dư GR/IR 2 triệu gắn với **20 EA đã nhận nhưng chưa hóa đơn hóa**, không đại diện cho 40 EA chưa giao.

### 9.3. Change request: phân định khoản tương lai sang G/L B

Giả định doanh nghiệp muốn các **giao dịch mới** sau D0 dùng G/L clearing **B** thay vì **A**. Đây là thay đổi mapping/account determination hoặc logic tùy chỉnh, nhưng **không yêu cầu sửa các FI postings lịch sử** đã nằm ở A.

**Nguy cơ cần kiểm thử:** invoice 20 EA tiếp theo (tham chiếu **GR cũ 60 EA**) được xử lý theo một quy tắc mới hoặc mapping sai và ghi **Debit B 2 triệu** thay vì đối ứng số dư đã post **Credit A 2 triệu**. Đây là một **tình huống lỗi giả định**; không khẳng định SAP chuẩn sẽ tự động ghi sai như vậy. Kết quả thực tế phụ thuộc transaction/account determination và cách hệ thống xác định tài khoản trên từng bước.

Nếu invoice bổ sung 20 EA được post:

~~~text
Invoice net   = 20 × 100.000 = 2.000.000 VND
Input VAT     = 2.000.000 × 10% = 200.000 VND
Gross payable = 2.200.000 VND
~~~

**Trường hợp được kiểm soát đúng cho chứng từ cũ** (giả định rule yêu cầu bù trừ tại A):

| Chứng từ mới sau D0 | Debit (Nợ) | Credit (Có) | Giá trị |
|---|---|---|---:|
| Invoice 20 EA | GR/IR **A** | — | 2.000.000 |
| Invoice 20 EA | Input VAT | — | 200.000 |
| Invoice 20 EA | — | Supplier payable | 2.200.000 |

Khi đó **GR/IR A = 0** cho chuỗi PO/GR này; Inventory vẫn **Debit 6.000.000**; Input VAT lũy kế **Debit 600.000**; AP lũy kế **Credit 6.600.000**. **PO vẫn còn 40 EA chưa GR** và không bị tự đóng vì invoice của 20 EA đã hoàn tất.

**Trường hợp mapping sai sang B**:

| Chỉ tiêu sau invoice 20 EA | Kết quả |
|---|---:|
| GR/IR A, từ GR và invoice cũ | **Credit 2.000.000** |
| GR/IR B, từ invoice bổ sung | **Debit 2.000.000** |
| Net gộp A và B (theo dấu) | **0** |
| PO/GR còn thiếu invoice? | **Không**, 60 EA GR = 60 EA invoiced |
| PO còn chưa nhận? | **Có**, 40 EA |

FI vẫn có thể **cân Debit/Credit toàn sổ** dù A còn credit và B còn debit đối ứng nhau. Sau invoice mới, nếu chỉ xét các tài khoản của ví dụ:

~~~text
Debit: Inventory 6.000.000 + Input VAT 600.000 + GR/IR B 2.000.000
     = 8.600.000 VND

Credit: AP 6.600.000 + GR/IR A 2.000.000
      = 8.600.000 VND

Document/ledger balanced, nhưng clearing theo account và document reference
không đạt yêu cầu xử lý số dư GR/IR A cũ.
~~~

**Kết luận nghiệp vụ:** “Tổng G/L cân” là cần thiết nhưng **chưa đủ**. Đội FI/MM phải truy **PO/item, GR document, supplier invoice, account determination áp dụng, G/L lines** và chứng minh rằng open balance A đã được xử lý đúng. Cách sửa có thể là **giữ mapping phù hợp với chứng từ cũ**, **đổi quy tắc chuyển tiếp**, hoặc **reclassification/clearing được phê duyệt có tham chiếu** tùy thiết kế. Không tự tạo bút toán đảo trống thông tin để làm A và B bằng 0 trên báo cáo.

### 9.4. Quyết định phải có trước D0

| Nội dung cần phê duyệt | Câu hỏi thực hiện |
|---|---|
| Phạm vi cũ–mới | G/L B áp dụng ngay cho open PO/GR cũ hay chỉ cho giao dịch tạo sau D0? |
| Mapping và tài khoản | Những transaction events nào đọc account determination mới; có tương thích với history A không? |
| Chứng từ mở | Có thể hoàn tất invoice 20 EA trước D0 hay phải carry forward? |
| Reconciliation | Sau xử lý, GR/IR theo **PO/item/G/L** còn số dư gì? Có PO chưa GR 40 EA? |
| Master và reference | Supplier/material/plant, tax code, company và PO reference còn đúng? |
| Freeze/cut-off | Có invoice hoặc material movement nào post chen giữa snapshot và migration? |
| Contingency | Nếu kết quả sai thì hold posting, reverse/correct hay forward-fix theo quy trình nào? |

Đừng thay đổi hàng loạt tài khoản ở **material master hoặc BP** rồi kết luận mọi posting FI sẽ tự chuyển sang G/L mới: account determination có thể phụ thuộc nhiều trường cấu hình và chứng từ nghiệp vụ, cần xác nhận bằng test tracing của hệ thống.

### 9.5. Bộ bằng chứng phải lưu

~~~text
CHG-ID: [change request được duyệt]
CUTOVER-D0: [ngày/giờ + timezone]
CFG-OLD / CFG-NEW: [mapping A và B, org scope, hiệu lực]
MASTER-SNAPSHOT: [material, supplier, company, plant, tài khoản]
OPEN-DOC: [PO / item / GR doc-year-item / IR doc-year-item]
BALANCE-D0: [GR/IR A credit 2m; AP credit 4,4m; Inventory debit 6m]
POST-D0: [invoice 20 EA và accounting document thực tế]
RECON: [GR/IR theo PO item và A/B; AP; VAT; open PO qty]
DECISION: [go/no-go, xử lý mapping, owner, reviewer sign-off]
~~~

Những mã/số trong dấu ngoặc vuông là **cấu trúc hồ sơ cần lấy sau khi chạy**; không coi đó là chứng từ đã tồn tại trong hệ thống.

## 10. Xử lý sai lệch thường gặp sau thay đổi

| Quan sát | Khả năng nguyên nhân | Cách kiểm tra đúng |
|---|---|---|
| PO cũ GR được nhưng invoice không post | Invoice verification rule/tolerance, BP, G/L, tax hoặc posting period mới | PO item history, invoice log, tax/config, company/period |
| GR/IR net bằng 0 nhưng A và B đều còn dư | Mapping post mới không bù trừ tài khoản cũ | GRIR balance theo PO/item/G/L và full FI document reference |
| AP tăng bất thường sau migration | Supplier open item duplicate, interface replay, merge BP sai | Open items trước/sau, batch IDs, clearing history |
| Inventory quantity đúng nhưng inventory value khác | Valuation method/price control, currency, material mapping, price difference | Material document, valuation segment và inventory G/L cùng cut-off |
| Stock bên kho nguồn không giảm sau chuyển bin | Warehouse task chưa confirm, interim stock hoặc báo cáo khác thời điểm | WT/TO, source/dest/transit, MM vs WM/EWM scope |
| SO mở không thể tạo delivery | Ship-to, shipping point, material/plant/SLoc extension, ATP, authorizations | SO/delivery data, partner roles, stock và rule mới |
| Billing của SO cũ cho tax rate khác | Repricing, tax condition validity, date/ship-to, master tax classification | Pricing logs ở order và billing, tax base và FI posting |
| Production order lỗi backflush | Component/UoM, stock category, BOM/order components, mapping SLoc | Actual order components, GI 261/262, confirmation error |
| Cost center hoặc receiver không còn hợp lệ | Validity changed, mapping sai, settlement rule chưa cập nhật | CO object, time dependency, settlement run log |
| Asset không khấu hao sau chuyển đổi | Depreciation start/key/area, asset balance hoặc capitalized value thiếu | Asset master/values, posted depreciation, FI ledger |
| KPI trước và sau khác số nhưng GL đúng | Query mapping, filter/cut-off, user authorization, refresh lag | Source query, posting dates, security scope, source docs |
| Interface tiếp tục gửi chứng từ cũ | Pending queue chưa đóng, replay không kiểm soát | Correlation ID, status history, posted documents, deduplication |

### 10.1. Runbook xử lý một exception

1. **Đóng băng phạm vi sự cố**, không nhất thiết toàn hệ thống: ví dụ một PO/item, một G/L hay một batch migration. Lưu ảnh/report trước sửa.
2. **Truy từ số dư khác biệt đến chứng từ:** ghi system/client, company, fiscal period, currency, old/new key, posting date, document numbers và các dòng FI/MM/CO.
3. **Phân loại nguyên nhân:** dữ liệu chủ thiếu, mapping sai, cấu hình sai hiệu lực, nghiệp vụ còn mở, reporting lag, lỗi queue, post trùng hoặc dữ liệu nguồn sai.
4. **Xác định business owner và hướng sửa:** fix master/config, xử lý delta, reversal/correction chính thức, hoặc migrate lại phần lỗi có kiểm soát.
5. **Phân tích downstream impact** trước sửa: GR/IR ảnh hưởng AP/GL; billing ảnh hưởng AR/revenue/tax; GI/GR ảnh hưởng tồn và production cost; CO settlement ảnh hưởng WIP/AuC.
6. **Retest trên chứng từ bắc cầu** và so lại balances/item references theo cùng cut-off; lưu evidence sau sửa và quyết định đóng.

Nếu hệ thống đang sử dụng, không tự **xóa postings, ghi trực tiếp vào bảng dữ liệu, reset document status** hoặc retry lại giao tiếp mà không biết server đã commit hay chưa. Những việc đó có thể tạo sai lệch nghiêm trọng hơn vấn đề ban đầu.

## 11. Bộ ca kiểm thử chức năng trước và sau cutover

| ID | Điều kiện đầu vào | Hành động | Bằng chứng bắt buộc và expected result |
|---|---|---|---|
| **CUT-01** | Config old/new mapping A→B đã duyệt | Đối chiếu before/after transport | Đúng system/client, company, hiệu lực, không thiếu dependency |
| **CUT-02** | PO cũ đã GR 60, IR 40 | Invoice tiếp 20 EA sau D0 | FI/GRIR bù trừ đúng rule chuyển tiếp, PO vẫn open GR 40 |
| **CUT-03** | PO mới hoàn toàn sau D0 | PO→GR→invoice | Account determination mới áp dụng đúng, FI cân và references khớp |
| **CUT-04** | AP/AR open items chuyển đổi | Chạy clearing/payment test | Item-level BP, amount, currency, due date, reconciliation account đúng |
| **CUT-05** | Supplier cũ map sang BP mới | Tra master và open invoice | Không duplicate, no orphan references, đúng company role |
| **CUT-06** | Material thay UoM hoặc mã | Đối chiếu PO/stock trước–sau | Base UoM, conversion, quantity, valuation và PO item references đúng |
| **CUT-07** | SO cũ chưa giao hết | Tạo delivery/PGI sau D0 | Open quantity, ATP, inventory, document flow và FI COGS đúng |
| **CUT-08** | Delivery cũ đã PGI, chưa billing | Tạo billing sau D0 | Pricing/tax theo rule được duyệt, A/R/revenue/output tax đúng |
| **CUT-09** | Production order cũ còn 1 công đoạn | GI/confirm/GR sau D0 | Components, backflush, yield/scrap, stock/CO đúng, không post trùng |
| **CUT-10** | WM/EWM task còn open | Confirm/move theo thiết kế | Nguồn–đích–transit cân, không lặp warehouse task/stock |
| **CUT-11** | Internal order/WBS có cost trước D0 | Settlement sau D0 | Rule/receiver hợp lệ, residual và FI/CO postings đúng |
| **CUT-12** | AuC/asset đang có số dư | Chuyển dữ liệu và chạy depreciation | Acquisition/depreciation/NBV khớp ledger/area/period |
| **CUT-13** | Stock value chuyển đổi | Reconcile MM inventory vs GL | Quantity, stock type, batch, valuation area, value khớp |
| **CUT-14** | Source interface còn 1 pending message | Phục hồi/retry có kiểm soát | Một business event chỉ post đúng một lần, queue log/ID đầy đủ |
| **CUT-15** | Snapshot D0 và delta postings có kiểm soát | Run balance roll-forward | Expected = opening + net changes + adjustments; delta=0 từng scope |
| **CUT-16** | User có role giới hạn công ty | Xem KPI/recon reports | Không đọc dữ liệu ngoài quyền; không kết luận thiếu số vì role |
| **CUT-17** | Tax/FX rule thay sau D0 | Invoice/billing cũ và mới | Rate/effective date/tax base/currency được giải thích, không sửa lịch sử tùy ý |
| **CUT-18** | Trigger lỗi mapping/batch migration trong rehearsal | Thực hiện stop/fallback hoặc forward-fix được duyệt | Không sinh double postings, giữ chứng từ gốc và audit trail |

**Pass criteria:** không chỉ job/transport “success” mà **config effective, master references, open-document next action, stock/financial balances và document flow** đều đáp ứng expected results theo từng case. Trường hợp blocked vì môi trường/dữ liệu thì phải ghi owner và lý do; không tự đổi tiêu chí để đạt PASS.

Với mỗi case, lưu **test execution ID, requirement/change ID, user/role, tenant, org scope, test data, before/after snapshot, actual document IDs, message/status, FI/CO lines, phép tính delta và reviewer**. Đối với lỗi đã sửa, lưu riêng retest version thay vì ghi đè evidence lần chạy ban đầu.

## 12. Bài thực hành: kiểm tra dữ liệu cũ khi đổi tài khoản clearing

### 12.1. Đề bài độc lập

Công ty giả định **VN02** có một PO của **SUP-X**, material **MAT-X**, số lượng **80 EA**, đơn giá chưa thuế **150.000 VND/EA**, currency VND. Tại D0, warehouse đã GR **50 EA** và kế toán đã post supplier invoice **30 EA**. Giả định:

- Tất cả lượng GR vào unrestricted stock theo đúng SLoc, không có stock trước đó hoặc nghiệp vụ xuất khác.
- Giá trị GR và IR theo đơn giá cố định; không có price variance, freight, withholding tax, exchange differences hoặc reversal.
- VAT đầu vào **10%** chỉ là **thuế suất giả định của bài thực hành**, được phép khấu trừ toàn bộ và chỉ post ở invoice.
- Chưa thanh toán; open AP là toàn bộ gross supplier invoice.
- Trước D0, GR/IR post vào **G/L A**. Sau D0, thiết kế mong muốn giao dịch mới dùng **G/L B**, nhưng **invoice bù cho GR cũ phải được đối ứng hoặc chuyển tiếp theo rule được phê duyệt**, không để open balance A không giải thích.
- Cho phép invoice verification như đã mô tả; toàn bộ numbers thuộc cùng company/ledger/period scope, không có chứng từ khác.

Sau D0, supplier gửi tiếp hóa đơn hợp lệ cho **20 EA** đã GR. Functional tester chạy cutover rehearsal và phải kiểm tra toàn bộ số dư; không được điền “PASS” chỉ vì invoice được post.

**Câu hỏi:**

1. Tính PO net, GR value, invoice net, VAT, AP open và **GR/IR credit còn mở** tại D0. Xác nhận một phép cân bằng Debit/Credit trên các tài khoản của phạm vi đề.
2. Tính **open PO quantity** và **received-not-invoiced quantity** ở D0. Hai số này có phải cùng một chỉ tiêu?
3. Nếu invoice bổ sung 20 EA được post đúng để đối ứng G/L A, tính VAT/AP mới, GR/IR A còn lại và PO open quantity.
4. Nếu invoice mới bị mapping **Debit G/L B** thay vì A, tài khoản nào sẽ còn dư, bao nhiêu? Net của A+B có thể về 0 không, và tại sao kết luận chỉ bằng net là sai?
5. Liệt kê tối thiểu **sáu bằng chứng** cần thu từ trước và sau D0 để một reviewer chứng minh giao dịch bắc cầu được xử lý đúng.
6. Một cost center đang dùng trong open internal order bị đổi thành mã mới từ D0, nhưng actual costs trước D0 vẫn còn ở order. Trước khi settlement, cần kiểm gì ngoài việc master cost center mới tồn tại?

<details>
<summary>Đáp án và các bước tự đối chiếu</summary>

**1. Trước D0:**

~~~text
PO net total       = 80 × 150.000 = 12.000.000 VND
GR value           = 50 × 150.000 =  7.500.000 VND
Old invoice net    = 30 × 150.000 =  4.500.000 VND
Input VAT          = 4.500.000 × 10% = 450.000 VND
AP open (gross)    = 4.500.000 + 450.000 = 4.950.000 VND
GR/IR A credit     = 7.500.000 - 4.500.000 = 3.000.000 VND
~~~

Giả định GR **Dr Inventory 7.500.000 / Cr GR/IR A 7.500.000**, invoice **Dr GR/IR A 4.500.000 + Dr Input VAT 450.000 / Cr AP 4.950.000**. Số dư trong scope: Debit **Inventory 7.500.000 + Input VAT 450.000 = 7.950.000**; Credit **GR/IR A 3.000.000 + AP 4.950.000 = 7.950.000 VND**.

**2. Hai lượng còn mở:** PO chưa GR = **80 − 50 = 30 EA**; đã GR chưa IR = **50 − 30 = 20 EA**. Chúng đại diện cho các bước khác nhau; GR/IR credit **3 triệu** phát sinh từ phần **20 EA đã nhận nhưng chưa invoice**, không phải 30 EA chưa nhận.

**3. Invoice tiếp 20 EA, đối ứng đúng A:**

~~~text
Invoice mới net = 20 × 150.000 = 3.000.000 VND
VAT mới         = 300.000 VND
AP tăng thêm    = 3.300.000 VND
GR/IR A cuối    = credit 3.000.000 - debit 3.000.000 = 0
AP lũy kế       = 4.950.000 + 3.300.000 = 8.250.000 VND
VAT lũy kế      = 450.000 + 300.000 = 750.000 VND
PO chưa GR      = 30 EA (không thay đổi vì invoice không phải GR)
~~~

Khi không có giao dịch khác, Debit cuối **Inventory 7.500.000 + Input VAT 750.000 = 8.250.000** và Credit cuối **AP 8.250.000**.

**4. Sai mapping:** G/L **A còn Credit 3.000.000**, G/L **B có Debit 3.000.000**. Gộp A+B theo dấu bằng **0** nhưng các line items vẫn nằm ở hai tài khoản khác nhau và chưa chứng minh việc đối ứng theo PO/GR reference. Tổng FI vẫn có thể cân, song chức năng clearing và phân loại báo cáo **không đúng mục tiêu chuyển tiếp**. Phải xử lý rule hoặc correction có phê duyệt, không ghi adjustment không có reference.

**5. Bằng chứng:** (i) change request và cấu hình A/B kèm effective point; (ii) PO/item và supplier/material master mapping; (iii) GR material document/year/item, source stock và FI Inventory/GRIR; (iv) invoice cũ và FI/tax lines; (v) snapshot GR/IR, AP, VAT, inventory ở D0 theo ledger/currency; (vi) invoice mới và FI account lines A/B; (vii) document flow PO–GR–IR; (viii) reconciliation theo PO/item/G/L, tester/reviewer sign-off; (ix) log interface/cutover nếu có. Chỉ điền số chứng từ **thực sự từ QAS** khi hoàn thành UAT.

**6. Open CO object:** xác định actual costs, period/cost elements, cost center validity và assignment theo thời gian, settlement profile/rule, receiver category/ID/valid-from, đối tượng có active/locked không, account determination và tác động lên G/L/CO sau settlement. Việc cost center mới tồn tại **không tự bảo đảm rule của internal order được cập nhật hoặc costs cũ đã chuyển**.

</details>

### 12.2. Bảng assertion để dùng khi chạy trên hệ thống test

| Assertion ID | Expected | Actual từ hệ thống | Reference/evidence | Kết quả |
|---|---|---|---|---|
| CT-01 | PO 80 EA × 150.000, net 12.000.000 | [chưa chạy] | PO ID/item, master | [chưa đánh giá] |
| CT-02 | GR 50 EA; Inventory debit 7.500.000 | [chưa chạy] | GR material doc + FI | [chưa đánh giá] |
| CT-03 | Invoice cũ net 4.500.000, VAT 450.000, AP 4.950.000 | [chưa chạy] | Invoice + FI docs | [chưa đánh giá] |
| CT-04 | GR/IR A credit 3.000.000 ở D0 | [chưa chạy] | G/L + PO/item reconciliation | [chưa đánh giá] |
| CT-05 | Invoice mới 20 EA, net 3.000.000, VAT 300.000 | [chưa chạy] | Invoice + tax + FI | [chưa đánh giá] |
| CT-06 | Theo rule đúng: GR/IR A residual 0; AP 8.250.000 | [chưa chạy] | FI lines/clearing, open AP | [chưa đánh giá] |
| CT-07 | Open PO vẫn 30 EA | [chưa chạy] | PO history | [chưa đánh giá] |
| CT-08 | Không có G/L B debit không được giải thích từ chứng từ cũ | [chưa chạy] | G/L mapping và documents | [chưa đánh giá] |

Bảng ghi **expected**, không phải tuyên bố hệ thống đã chạy đạt. Nếu ở hệ thống thực tế quy tắc được duyệt là **reclassifying old A sang B trước khi invoice**, thay đổi assertion CT-06/CT-08 theo **thiết kế chuyển đổi đã phê duyệt**, giữ bằng chứng reclassification và kiểm tra không còn dư sai ở cả hai tài khoản.

## 13. Checklist đánh giá tác động và nghiệm thu cutover

- [ ] Có **change ID, yêu cầu nghiệp vụ, phạm vi tổ chức, cấu hình as-is/to-be, ngày hiệu lực và owner**.
- [ ] Đã phân loại **open PO/GRIR, SO/delivery/billing, AP/AR, production order, WBS/internal order, asset/AuC và warehouse tasks** theo tình trạng thực.
- [ ] Chụp snapshot ở **cut-off D0** gồm document/item/status, balances, stock, currency/UoM, fiscal period và source report.
- [ ] Có quyết định cho từng loại chứng từ: **hoàn tất trước, carry forward, migrate hoặc cancel/close hợp lệ**.
- [ ] Dữ liệu chủ hiện hữu có **old→new mapping, org extension, validity, no duplicates/orphans** và mối liên hệ với chứng từ cũ.
- [ ] Đã kiểm tra những transaction bước sau có thể **đọc cấu hình/master mới** thay vì giả định chứng từ cũ giữ nguyên mọi rule.
- [ ] Trial balance, AP/AR, GR/IR, MM stock/value, FI-AA và CO balances **được đối soát cùng ledger/currency/cut-off**.
- [ ] Có roll-forward và **reconciliation theo business key**, không chỉ net total; các conversion adjustments có chứng từ/approval.
- [ ] **Open document bridging tests** đã chạy bên cạnh test chứng từ hoàn toàn mới và test lịch sử đã hoàn tất.
- [ ] Posting periods, interface queues, EWM/MES/WMS tasks và batch processing đã được kiểm tra để **không mất/trùng posting**.
- [ ] Rehearsal có **execution log, sai lệch, owner, retest evidence và kết quả go/no-go**.
- [ ] Fallback phân biệt **config rollback, data restoration, business reversal và forward fix**; không coi transport rollback là đảo FI documents.
- [ ] Sau D0 có **smoke tests và hypercare** theo những business flows trọng yếu; mỗi late posting có reference và reconciliation update.
- [ ] FI/CO, MM/SD/PP/Logistics, Data, Integration và Business owner đã ký đúng phạm vi trách nhiệm trước khi kết luận chuyển đổi đạt.

**Kết luận:** Kiểm tra tác động của một thay đổi SAP không dừng ở việc **transport được import** hay **chứng từ mới tạo thành công**. Chất lượng cutover được chứng minh khi **chứng từ đã mở trước thay đổi vẫn hoàn tất đúng**, số dư và lượng tồn được bảo toàn theo các biến động có chứng từ, master hiện hữu còn liên kết chính xác, và mỗi sai lệch đều truy được từ cấu hình/nguồn dữ liệu tới bút toán SAP FI/CO. Khi có đủ baseline, phép đối soát và phê duyệt, doanh nghiệp mới có cơ sở quyết định go-live an toàn.
