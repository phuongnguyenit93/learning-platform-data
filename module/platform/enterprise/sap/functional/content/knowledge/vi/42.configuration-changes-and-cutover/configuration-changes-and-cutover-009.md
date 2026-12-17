# Theo dõi sau triển khai để phát hiện sai lệch liên phân hệ hoặc cấu hình còn thiếu

> **Chương:** Thay đổi và chuyển đổi  
> **Học phần:** SAP_FUNCTIONAL — Cấu hình và kiểm chứng quy trình nghiệp vụ trên SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch.  
> **Phạm vi:** Giám sát sau go-live/cutover trên SAP S/4HANA, phát hiện sớm lỗi quy trình, thiếu cấu hình, sai dữ liệu chủ, sai luồng tích hợp và chênh lệch kế toán. Cách làm áp dụng cho on-premise, private edition và public cloud **sau khi điều chỉnh theo các app, quyền, dịch vụ hỗ trợ và quy trình vận chuyển cấu hình thực tế**.

## 1. Mục tiêu học tập: giám sát để chứng minh giao dịch đã đi đúng hết chuỗi

Khi chuyển sang môi trường sản xuất, người dùng thao tác với dữ liệu và tình huống phong phú hơn UAT. Bài kiểm thử trước go-live có thể đã PASS, nhưng doanh nghiệp vẫn có thể gặp tài khoản chưa xác định, master data thiếu thuộc tính, giao diện thất bại, batch job không chạy, hoặc bản báo cáo chưa cập nhật. Trong **hypercare** (giai đoạn ổn định ngay sau triển khai), SAP Functional cần **phát hiện, khoanh vùng, điều tra, sửa đúng nguồn và kiểm chứng kết quả**.

Sau bài này, người học có thể:

1. Lập danh mục kiểm soát hậu go-live theo chuỗi **MM–FI/AP, SD–FI/AR, PP–MM–CO, QM–MM, FI-AA và báo cáo**.
2. Thiết kế monitoring dựa trên **business event, thời hạn dự kiến có kết quả, trạng thái chứng từ, bút toán, exception log và số liệu đối soát**.
3. Phân biệt **configuration gap** với **thiếu dữ liệu chủ**, **lỗi xử lý/giao diện**, **khác biệt thời điểm**, **lỗi thao tác**, **lỗi định giá/thuế** và **lỗi báo cáo**.
4. Xây bộ KPI, alert thresholds, danh sách giao dịch bất thường, sổ incident và quy trình phối hợp giữa business owner, key user, SAP Functional, Basis/integration và FI/CO.
5. Kiểm tra việc sửa lỗi bằng **retest đầu-cuối và đối chiếu tài chính**, tránh sửa trực tiếp dữ liệu sản xuất hoặc chạy lại làm phát sinh chứng từ trùng.
6. Đánh giá tiêu chí **chuyển từ hypercare sang hỗ trợ thường xuyên (steady state)** theo bằng chứng, không chỉ theo số ngày kể từ go-live.

**Tư duy cốt lõi:** “Không có job lỗi” **không chứng minh** toàn bộ quy trình đúng. Một billing document đã tạo nhưng **chưa release to accounting** có thể khiến báo cáo doanh thu thiếu giá trị, dù sales order, delivery và invoice preview vẫn hiển thị. Ngược lại, một sales order chưa tới bước billing **không bắt buộc** tạo doanh thu FI; phân loại trường hợp này là “missing FI posting” sẽ tạo cảnh báo giả.

## 2. Bối cảnh hypercare, phạm vi và định nghĩa cần thống nhất

### 2.1. Các giai đoạn kiểm soát

| Giai đoạn | Mục tiêu | Bằng chứng/đầu ra |
|---|---|---|
| **Trước cutover** | Baseline cấu hình, master data, nghiệp vụ đang mở, số dư và kế hoạch đối chiếu đã được phê duyệt | Sign-off UAT/cutover rehearsal, mapping và reconciliation baseline |
| **Cutover/go-live** | Chuyển số dư, danh mục, open documents và kích hoạt giao dịch theo thứ tự | Cutover log, tải dữ liệu, số dư opening, transport/import status |
| **Hypercare** | Theo dõi giao dịch thật, phát hiện sai lệch, xử lý nhanh và ổn định liên phân hệ | Dashboard, daily exceptions, incident log, root cause, regression evidence |
| **Đóng kỳ đầu tiên** | Xác nhận bút toán và số dư sau các ngày giao dịch thật | FI reconciliation, inventory/subledger, revenue, tax, CO/settlement, báo cáo |
| **Steady state** | Bàn giao giám sát, vận hành theo lịch và cơ chế cải tiến | Runbook, ownership, monitoring coverage, SLA, hồ sơ handover |

**Thời lượng hypercare không phải một mốc SAP cố định.** Một số dự án duy trì hỗ trợ tăng cường theo lịch vài tuần; quyết định kết thúc phải dựa trên **độ ổn định, mức độ nghiêm trọng của incident còn mở, chất lượng dữ liệu và khả năng tiếp quản của vận hành**. Không dùng “hết 14 ngày” thay cho acceptance criteria.

### 2.2. Bốn nhóm kết quả cần đối chiếu

1. **Tiến trình nghiệp vụ:** đơn mua đã được duyệt chưa, goods receipt đã post chưa, invoice có bị block không, PGI có hoàn thành chưa, production order đã settle chưa?
2. **Bút toán và số dư:** nghiệp vụ nào **đáng lẽ phát sinh FI/CO**; có journal entry đúng G/L, cost object, ledger, currency, kỳ và giá trị không?
3. **Giao diện, job và log:** message có đến đủ đích, xử lý thành công ở mức **ứng dụng**, số records đúng, job đúng lịch và không có trùng sau retry không?
4. **Báo cáo:** tổng, phân nhóm, thời điểm refresh, nguồn dữ liệu và tiêu chí tổng hợp có đúng so với chứng từ nguồn không?

**Cảnh báo giả** thường xuất hiện khi hệ thống giám sát không phân biệt: *created vs posted*, *posted vs cleared*, *released vs approved*, *technical success vs business success*, *current report vs frozen report snapshot*, *not due yet vs overdue*. Phải định nghĩa từng trạng thái theo nghiệp vụ trước khi đặt alert.

### 2.3. Khóa dữ liệu bắt buộc cho post-go-live trace

| Cấp | Khóa / thuộc tính | Mục đích |
|---|---|---|
| Phạm vi | Company code, plant, purchasing/sales org, controlling area, ledger, fiscal period | Không trộn công ty, kỳ hoặc sổ kế toán |
| Chứng từ nguồn | PO/SO/billing/production order, item, document type, partner, material, batch | Theo dõi đúng nghiệp vụ có đủ điều kiện |
| Vật tư và logistics | Material document + year + item, movement type, stock type, warehouse reference | Truy số lượng và giá trị phát sinh |
| FI/CO | Company code + fiscal year + journal entry + line, G/L, debit/credit, cost center/order/WBS/asset | Chứng minh hạch toán, tránh nhầm document number |
| Interface | Source document ID, correlation/message ID, receiving ID, retry count, status, timestamp | Nối hệ thống đầu–cuối và chống duplicate |
| Báo cáo | Report ID, filters, refresh time, currency, version, mapping/version hierarchy | So cùng population và cut-off |
| Incident | Ticket ID, impacted documents, severity, owner, root cause, transport/correction ID, evidence | Tái kiểm và kiểm toán sau sửa |

**Không nối chứng từ chỉ bằng số tiền hoặc mô tả.** Hai supplier invoices có thể cùng 22 triệu, hoặc hai công ty có cùng FI document number. Đường liên kết phải có reference/document flow, khóa nguồn và thời gian hợp lệ.

## 3. Khung giám sát bốn lớp và vòng phản hồi

~~~mermaid
flowchart TD
    A["Giao dịch thật sau go-live<br/>PO, GR, Invoice, SO, PGI, Billing, PP, Asset"] --> B["Business process checkpoints<br/>Trạng thái, thiếu bước, quá hạn"]
    B --> C["FI/CO journal & stock reconciliation<br/>Value, period, G/L, object, currency"]
    C --> D["Interfaces/jobs & data pipeline<br/>Messages, retries, app logs, batch"]
    D --> E["Reporting checks<br/>Control totals, cutoff, refresh, mapping"]
    E --> F{"Phát hiện sai lệch vượt ngưỡng?"}
    F -- "Không" --> G["Lưu monitoring snapshot + trend<br/>Tiếp tục chu kỳ"]
    F -- "Có" --> H["Incident + impact + owner<br/>Khoanh vùng sự kiện"]
    H --> I{"Loại nguyên nhân"}
    I --> J["Master/config/role/interface/<br/>process/timing/reporting"]
    J --> K["Phê duyệt remediation<br/>Transport hoặc data correction"]
    K --> L["Retest nguyên nhân và downstream<br/>Đối chiếu chứng từ + số tiền"]
    L --> E
~~~

Giám sát cần có **cả hai chiều**:

- **Forward:** Từ sự kiện nguồn đến FI/CO và báo cáo. Tìm các giao dịch **bị bỏ sót**.
- **Backward:** Từ bút toán/báo cáo trở về chứng từ gốc. Tìm các khoản **không chứng minh được nguồn**, ghi trùng, posting sai tài khoản hoặc sai đối tượng.

Nếu chỉ lấy “số lượng invoice đã post” mà không lập tập **invoice đủ điều kiện phải post**, hệ thống không phát hiện được invoice đang kẹt ở bước release. Nếu chỉ so tổng G/L, hai lỗi đối ứng có thể vô tình triệt tiêu nhau khiến **số tổng vẫn đúng**.

## 4. Danh mục cảnh báo liên phân hệ trong giai đoạn ổn định

Các ngưỡng dưới đây là **ví dụ khởi đầu cho runbook**, phải được chỉnh theo mức trọng yếu, volume, lịch batch, SLA và mô hình nghiệp vụ. Không phải KPI bắt buộc của SAP hay tiêu chí kế toán chuẩn.

| Luồng | Đối tượng cần giám sát | Dấu hiệu | Đối chiếu xác nhận |
|---|---|---|---|
| **P2P MM→FI/AP** | PO có GR nhưng invoice chưa đến | GR/IR quá hạn theo điều khoản hợp đồng, hàng đã nhận nhưng chứng từ thuế chưa có | PO history, material document, GR/IR open items, AP |
| **P2P MM-IV→FI** | Supplier invoice blocked/parked hoặc lỗi posting | Invoice đã được ghi nhận nghiệp vụ nhưng chưa FI posted | Invoice status, tolerance/price variance, tax code, journal |
| **Inventory MM→FI** | Stock quantity/valuation lệch | Stock report và G/L inventory khác theo cùng valuation scope/period | Material documents, valuation, FI journal, material ledger khi dùng |
| **O2C SD→FI/AR** | Billing document chưa accounting-released dù đã đến hạn | Doanh thu/AR báo cáo thiếu trong khi billing hiển thị | Billing status, accounting log, G/L account determination, FI journal |
| **O2C PGI→FI/CO** | PGI đã post nhưng thiếu dòng COGS hoặc sai G/L | Giá vốn hoặc tồn kho sai | Delivery, material doc, journal, account determination |
| **PP→MM/CO** | GI/backflush/GR hoặc settlement chưa hoàn tất | Order actual, WIP/variance, inventory thành phẩm khác kỳ vọng | Production order, confirmations, material docs, CO actuals, settlement |
| **QM→MM** | Inspection lot/UD/stock posting còn treo | Hàng chờ kiểm lâu, available stock không khớp quyết định sử dụng | Inspection lot, usage decision, stock type, material document |
| **FI-AA→FI/CO** | Acquisition và depreciation không như dự kiến | APC chưa ghi, asset cost center sai hoặc depreciation job chưa post | Asset master, asset transactions, G/L, period, CO receiver |
| **Tax/currency→FI** | Tax code/FX mapping thiếu hoặc sai | Tax account, VAT base, ngoại tệ và local currency sai | Source doc tax, exchange-rate type/date, FI lines |
| **Group Reporting** | Release FI→ACDOCU, validation, elimination trễ/lỗi | Group report thiếu FI late postings hoặc intercompany không match | Data Monitor, Consolidation Monitor, ACDOCA/ACDOCU, IC logs |
| **Interfaces** | Message lỗi, kẹt, thiếu hoặc trùng | Source success nhưng receiving application không ghi | Correlation IDs, sent/received counts, application results |
| **Jobs/reporting** | Job chạy trễ, kết thúc warning, dữ liệu chưa refresh | Dashboard trống/số cũ dù FI mới post | Job execution + application status, ETL run, report timestamp |

### 4.1. Bắt buộc phân biệt các trạng thái không lỗi

- **PO đã tạo, chưa GR:** không bắt buộc có FI inventory/AP chỉ vì có PO.
- **GR đã post, invoice chưa đến hạn:** GR/IR có số dư là đúng; chỉ cảnh báo khi vượt **ageing policy** hoặc phát sinh bất thường.
- **Sales order đã tạo, chưa PGI/billing:** không có doanh thu FI là bình thường.
- **Billing tạo nhưng đang chờ bước release được thiết kế:** chỉ báo lỗi khi đủ điều kiện hạch toán và **quá hạn/failed**.
- **Production order chưa TECO/settlement theo lịch:** WIP và order balance có thể hợp lệ; đánh giá theo cut-off.
- **Asset mua dùng non-valuated GR:** có GR nhưng chưa tăng APC cho đến khi invoice theo thiết kế.
- **Hóa đơn/công nợ đã được clearing:** số AP/AR open bằng 0 không có nghĩa giao dịch chưa từng phát sinh.
- **Báo cáo qua batch ETL:** số liệu nguồn mới chưa thấy trên dashboard có thể đúng trước **SLA refresh**, nhưng không thể dùng snapshot cũ cho báo cáo đóng kỳ cuối nếu chưa được xác nhận.

### 4.2. Mức độ ưu tiên theo hậu quả, không theo số lỗi đơn thuần

Một lỗi có thể chỉ tác động **một** hóa đơn nhưng làm sai VAT, nghĩa vụ pháp lý hoặc báo cáo tài chính trọng yếu; trường hợp này nghiêm trọng hơn 100 cảnh báo kỹ thuật không ảnh hưởng business. Mọi rule nên có **impact dimension**: số tiền, số lượng, thời gian kẹt, số khách hàng/supplier, deadline pháp lý, ảnh hưởng đóng kỳ và mức độ lan truyền sang module khác.

## 5. Lịch giám sát đề xuất trong hypercare

| Nhịp giám sát tham chiếu | Việc làm | Đầu ra / ai xem |
|---|---|---|
| **Gần thời gian thực hoặc theo sự kiện** | Critical posting errors, API failures, duplicate requests, interface queue tồn lâu, bán hàng không post doanh thu | Alert đến trực vận hành, functional owner |
| **Đầu và cuối ca làm việc** | Billing/accounting backlog, GR/IR exceptions, stock/warehouse status, production postings | Daily exception register và business key user |
| **Hàng ngày** | Run jobs, đối chiếu số lượng document nguồn/đích, FI vs subledger, tax errors, top ageing, opening/migration exceptions | Hypercare dashboard + incident triage |
| **Sau mỗi batch quan trọng** | Dữ liệu incoming từ WMS, MES, EDI, e-invoice, bank, analytics; kiểm row counts và business posting | Run IDs, reconciliation control totals |
| **Trước khóa kỳ** | GR/IR, AP/AR, stock/GL, open production orders, depreciation, asset acquisitions, tax/FX, group reporting | Checklist closing và sign-off FI/CO |
| **Cuối tuần / end of hypercare** | Incident trend, lỗi lặp, coverage, documentation, knowledge transfer | Rủi ro còn mở và quyết định bàn giao |

Ví dụ **15 phút để phản hồi alert P1** hoặc **24 giờ cho giao diện batch** chỉ là ngưỡng vận hành **do dự án chọn**. Không khẳng định đó là SLA SAP mặc định; mốc phải dựa vào thời gian hoạt động thực, tài nguyên hỗ trợ và quy định doanh nghiệp.

### 5.1. Hành động mỗi vòng monitoring

1. **Chọn scope:** client/tenant, company code, plant, sales organization, thời gian theo timezone, ledger và reporting date.
2. **Đóng băng tập eligible:** chỉ những giao dịch tới bước cần hạch toán hoặc truyền dữ liệu, đủ điều kiện theo lịch và không bị loại trừ được phê duyệt.
3. **Lấy trạng thái nguồn:** quantity/value/status và timestamps cho từng document/item.
4. **Lấy trạng thái đích:** journal/posting, receiving message, settlement và bản báo cáo cùng kỳ/refresh.
5. **Phân nhóm exception:** chưa tới hạn, đang xử lý, lỗi kỹ thuật, lỗi nghiệp vụ/cấu hình, cảnh báo đã được chấp nhận.
6. **Tạo incident:** chỉ khi có sai khác thực sự; gắn source IDs, business impact, owner và severity.
7. **Khoanh vùng và xử lý:** theo mức rủi ro, không sửa trong production khi chưa được phê duyệt.
8. **Retest + đối soát:** cả chứng từ nguồn/đích, G/L/CO, report và các downstream jobs bị ảnh hưởng.
9. **Lưu snapshot:** tổng population, số lỗi, ageing, alert đã đóng, remaining risk và người chấp thuận.

## 6. Phương pháp đối chiếu: số lượng, giá trị và tính kịp thời

### 6.1. Kiểm soát theo từng chặng

| Chặng | Kỳ vọng | Phép đo |
|---|---|---|
| **Document flow** | Mọi chứng từ đủ điều kiện có bước tiếp theo, trừ trường hợp N/A hợp lệ | Expected eligible IDs − actual reached IDs |
| **Message delivery** | Mỗi business event gửi đúng đích, đúng số lần được chấp nhận | Sent IDs vs received IDs vs acknowledged IDs, duplicates |
| **Application posting** | Message received phải được ứng dụng xử lý thành công | Business document/posting status, error messages |
| **FI/CO entry** | Số tiền đúng tài khoản/đối tượng/kỳ/ledger | Journal line count + debit/credit + G/L + cost object |
| **Inventory/AP/AR** | Subledger và G/L khớp theo control account/valuation rule | Balance and movement reconciliation |
| **Report** | Report reflect đúng posted data theo refresh SLA | Same filters, run ID, report amount − expected |
| **Closure** | Incident đã sửa và không phát lại | Evidence before/after, retest scope và signer |

**Nguyên tắc số học:** Chỉ so các tổng có **cùng business meaning**. PO value không phải AP; invoice **gross** không phải inventory **net** nếu VAT được khấu trừ; doanh thu net không phải AR gross; production order actuals không phải ngay lập tức thành phẩm đã nhập.

### 6.2. KPI phải có mẫu số xác định

Đặt:

- **N** = số sự kiện/chứng từ **đủ điều kiện** phải hoàn tất một bước theo ngưỡng thời gian đã chốt;
- **P** = số trong N có kết quả **business posted/thành công** tại đích;
- **L** = số trong N hoàn tất đúng **SLA**;
- **D** = số business events bị ghi **trùng không hợp lệ** ở đích;
- **U** = số exceptions đang mở có tuổi vượt hạn cam kết;
- **V** = số cặp giá trị cần đối soát đã đạt **đúng số, đúng kỳ và account**;
- **M** = tổng cặp reconciliation bắt buộc theo danh sách đã khóa.

~~~text
Business completion rate (%) = P / N * 100
Within-SLA completion (%)    = L / N * 100
Unposted backlog (count)     = N - P
Duplicate event rate (%)     = D / N * 100
Reconciliation pass (%)      = V / M * 100
Open overdue exceptions      = U
Amount difference (VND)      = actual_amount - expected_amount
~~~

Nếu **N=0** trong một ca đo, tỷ lệ P/N và D/N là **N/A**, không tự đặt bằng 100% để làm đẹp dashboard. Nếu **M=0**, reconciliation pass là N/A. Thêm chỉ số **missing monitoring coverage**: số quy trình quan trọng chưa có rule/collector; không dùng “không có alert” làm proxy cho độ tin cậy khi monitoring chưa được cấu hình hoặc dữ liệu không được thu thập.

### 6.3. Chênh lệch tài chính phải có dimension

Một dòng kiểm tra nên ghi:

~~~text
control_id          = O2C-BILLING-POSTING
source_doc_key      = company + fiscal_year + billing_doc + item
expected_object     = FI revenue / AR / output VAT lines
business_event      = billing eligible for accounting
scope               = C100 | 0L | 2026-11 | VND
expected_net        = 16_000_000
expected_tax        =  1_600_000
expected_gross      = 17_600_000
actual_posted_net   = 0
actual_posted_gross = 0
delta_net           = -16_000_000
status              = FAILED_ACCOUNTING_RELEASE
ticket              = INC-SD-FI-001
~~~

Đây là **ví dụ cấu trúc kiểm soát**, không phải schema SAP tiêu chuẩn hay file có thể import trực tiếp. Phải xác định trước quy tắc chọn **eligible billing**: hóa đơn đã tạo, có điều kiện tạo bút toán, không phải pro forma, không bị loại trừ hợp lệ, và đã đến hạn theo lịch phát hành.

## 7. Ca thực hành: phát hiện cấu hình SD–FI bị thiếu sau go-live

### 7.1. Dữ kiện giả lập liên phân hệ MM–PP–SD–FI

Doanh nghiệp giả lập vận hành **C100** tại plant **P100**, sử dụng ledger **0L**, kỳ **11/2026**, đơn vị tiền **VND**. Giả sử không có tồn đầu kỳ, chưa phát sinh chênh lệch tỷ giá, giá mua, thuế không được khấu trừ hoặc giao dịch khác. Ví dụ VAT **10% chỉ là dữ kiện bài tập** cho các mặt hàng giả định, không phải hướng dẫn áp thuế cho sản phẩm thực tế.

| Chặng | Sự kiện và dữ kiện | Chứng từ tham chiếu giả lập |
|---|---|---|
| **MM–FI** | Mua **100 EA** nguyên liệu RM-01 giá **200.000 VND/EA**, GR đầy đủ | PO 4500001001/10; GR 5000001001 |
| **MM-IV–FI** | Supplier invoice net **20.000.000 VND**, VAT **2.000.000**, AP **22.000.000** | Invoice IV-1001 |
| **PP–MM–CO** | GI vào production order **60 EA RM-01**, cost **12.000.000**; activity actual **3.000.000** | Order PP-1001; GI 261 |
| **PP–MM** | Hoàn thành **30 EA FG-01**, GR với giá trị kế hoạch/standard giả định **500.000/EA** = **15.000.000 VND** | Order PP-1001; FG GR 101 |
| **SD–MM–FI** | Bán và PGI **20 EA FG-01**, cost **500.000/EA**, COGS **10.000.000** | SO 1000002001; delivery 8000003001 |
| **SD billing–FI/AR** | Billing **20 EA × 800.000 VND/EA** ⇒ revenue **16.000.000**, output VAT **1.600.000**, AR **17.600.000** | Billing 9000004001 |

Giả định production order chỉ có **12 triệu nguyên liệu + 3 triệu activity**, được ghi Có **15 triệu** khi nhận thành phẩm. Bởi vậy **production order net balance = 0** trong ca được thiết kế; **không** suy ra mọi production order ngoài đời có variance/WIP bằng 0. Giả định này giúp tách **lỗi SD–FI** khỏi biến động giá thành.

### 7.2. Bút toán kỳ vọng theo chuỗi

| Bước | Debit — Nợ | Credit — Có | Kiểm tra |
|---|---|---|---|
| GR mua RM-01 | Inventory RM **20.000.000** | GR/IR **20.000.000** | 100 × 200.000 |
| Supplier invoice | GR/IR **20.000.000** + input VAT **2.000.000** | AP **22.000.000** | VAT tách riêng, GR/IR còn **0** |
| GI vào PP order | Production order material cost **12.000.000** | Inventory RM **12.000.000** | 60 × 200.000 |
| Activity actual | Production order activity cost **3.000.000** | Cost center/activity allocation **3.000.000** (CO theo cấu hình) | Không coi mọi CO allocation như FI AP invoice |
| GR thành phẩm | Inventory FG **15.000.000** | Production order output credit **15.000.000** | 30 × 500.000 |
| PGI bán hàng | COGS **10.000.000** | Inventory FG **10.000.000** | 20 × 500.000 |
| Billing/accounting | AR **17.600.000** | Revenue **16.000.000** + output VAT **1.600.000** | Chỉ khi billing đã post FI hợp lệ |

**Số đối chiếu khi mọi bước đã post thành công:**

- **RM tồn cuối:** (100 − 60) × 200.000 = **8.000.000 VND**.
- **FG tồn cuối:** (30 − 20) × 500.000 = **5.000.000 VND**.
- **Tổng tồn kho RM+FG:** **13.000.000 VND**.
- **Production order net theo giả định:** 12.000.000 + 3.000.000 − 15.000.000 = **0 VND**.
- **GR/IR của PO:** 20.000.000 Có − 20.000.000 Nợ = **0**.
- **AP open:** **22.000.000 VND** nếu chưa thanh toán.
- **AR open:** **17.600.000 VND** nếu chưa thu tiền.
- **Doanh thu thuần từ billing:** **16.000.000 VND**; **COGS = 10.000.000 VND**; gross margin (trước chi phí khác) = **6.000.000 VND**.
- **Input VAT = 2.000.000 VND; output VAT = 1.600.000 VND**; không tự kết luận thuế phải nộp chỉ từ hai con số khi chưa xét kỳ, điều kiện khấu trừ và nghiệp vụ khác.

**Đừng so số 13 triệu tồn kho với 22 triệu supplier invoice.** Một phần nguyên liệu đã được dùng để sản xuất, một phần thành phẩm đã bán, và supplier invoice còn chứa VAT; đây là những giá trị khác bản chất.

### 7.3. Triệu chứng sau go-live: billing có số nhưng báo cáo revenue không có

Tại ngày giám sát, hệ thống ghi nhận:

- PO/GR/IV, GI/GR production và PGI đều đã post thành công, với chứng từ và giá trị khớp.
- Billing **9000004001** đã tạo được với net **16 triệu VND**, VAT **1,6 triệu**, gross **17,6 triệu**.
- Nhưng **accounting status của billing cho biết chưa post vào FI**, log hiển thị **account determination không tìm được revenue G/L** cho tổ hợp dữ liệu tổ chức và account assignment thực tế.
- Journal ở **C100/0L/11-2026** chưa có credit revenue **16 triệu** và debit AR **17,6 triệu** từ billing này. Báo cáo doanh thu vì thế đang thiếu **16 triệu**.
- Hệ thống monitor phát hiện **1 eligible billing chưa accounting-released**. Đây là **lỗi cấu hình hoặc thiếu dữ liệu dẫn xuất cần điều tra**, không được kết luận ngay thiếu cấu hình nếu chưa xác nhận tax/account key/customer-material account assignment.

| Chỉ tiêu | Expected nếu billing đã hạch toán | Actual tại thời điểm lỗi | Chênh Actual − Expected |
|---|---:|---:|---:|
| Inventory RM | 8.000.000 | 8.000.000 | 0 |
| Inventory FG | 5.000.000 | 5.000.000 | 0 |
| COGS | 10.000.000 | 10.000.000 | 0 |
| **Revenue** | **16.000.000** | **0** | **−16.000.000** |
| **AR from billing** | **17.600.000** | **0** | **−17.600.000** |
| **Output VAT from billing** | **1.600.000** | **0** | **−1.600.000** |
| GR/IR | 0 | 0 | 0 |

**Lưu ý:** Ba chênh lệch revenue, AR và VAT là **ba khía cạnh bút toán của cùng một billing**, không được cộng thành “thiệt hại 35,2 triệu”. Tổng nghĩa vụ chưa hạch toán ở phía phải thu là **17,6 triệu**; revenue và VAT giải thích các tài khoản đối ứng. Đồng thời, **COGS 10 triệu đã có trong FI** vì PGI xảy ra trước billing; điều đó có thể khiến báo cáo P&L tạm thời có giá vốn mà chưa có doanh thu trong cùng kỳ.

### 7.4. Chuỗi kiểm tra nguyên nhân và cách xử lý

1. **Xác định điều kiện cần FI posting:** billing type không phải pro forma/không được miễn trừ; chứng từ đủ điều kiện accounting release theo quy trình; không bị hủy hoặc đang chờ approval hợp lệ.
2. **Xem billing accounting status và application log**, ghi số billing, sales organization, company code, item, pricing account key, revenue account assignment group của customer/material và tax determination; xác định dòng thông điệp thất bại.
3. **Đối chiếu với một billing thành công tương đương** theo cùng phạm vi phân loại. Nếu chỉ một material group/account assignment thiếu mapping, nguyên nhân có thể là **config/account determination gap**; nếu customer master thiếu account assignment group thì có thể là **master data gap**.
4. Với SAP S/4HANA on-premise/private edition, kiểm tra thiết lập **SD revenue account determination** (thường liên quan **VKOA** và account keys như ERL trong thiết kế tiêu chuẩn, **tùy pricing procedure và cấu hình**). Với public cloud, dùng cấu hình được SAP hỗ trợ trong tenant, không khẳng định T-code VKOA luôn dùng được.
5. Tạo change/incident, đánh giá rủi ro và scope. **Không post thủ công Nợ AR/Có revenue/VAT chỉ để dashboard đẹp** vì dễ phát sinh ghi trùng khi billing được release về sau.
6. Sửa master data hoặc cấu hình **qua môi trường và luồng phê duyệt hợp lệ**, có peer review và regression tests trên các revenue account groups khác.
7. Khi bản sửa sẵn sàng, **release billing to accounting bằng chức năng hỗ trợ** theo quyền; đọc lại accounting reference. Trước khi retry, kiểm tra chứng từ có FI document chưa để tránh post trùng.
8. Retest **billing → FI → AR/revenue/output VAT → báo cáo**; đối chiếu từng dòng, company/ledger/period/currency và return/reversal không bị ảnh hưởng.
9. Ghi rõ root cause đã được chứng minh, correction/transport ID, người duyệt, giờ triển khai, before/after logs và số giao dịch được xử lý lại.

**Điểm phân biệt:** Nếu hệ thống không cấp quyền xem thông điệp hoặc thiếu integration mapping, owner có thể thuộc authorization/integration; nếu G/L chưa được xác định do tổ hợp account assignment mới, đó là cấu hình/master data; nếu billing chưa đến thời điểm được hạch toán theo quy trình duyệt, đó là timing/process. Chỉ sửa khi có bằng chứng, không “đổ lỗi cho FI” từ số doanh thu bằng 0.

### 7.5. Retest cuối: tác động nào được phép thay đổi?

Sau remediation và accounting release thành công:

| Kiểm tra | Expected |
|---|---|
| Billing 9000004001 | Accounting status hoàn tất; **một** bộ journal reference hợp lệ |
| Revenue/AR/VAT | Credit revenue 16.000.000; debit AR 17.600.000; credit VAT 1.600.000 |
| COGS/FG inventory | Vẫn COGS 10.000.000; FG ending 5.000.000, không PGI thêm lần nữa |
| RM/inventory | RM ending 8.000.000; tổng inventory 13.000.000 |
| FI document count | Không có billing journal trùng hoặc manual compensation chưa reversal |
| Report refresh | Đúng snapshot/cut-off; revenue xuất hiện **16 triệu** trong report đã refresh |
| Regression | Một billing cũ đã post đúng và một billing khác cùng nhóm tài khoản vẫn hoạt động |

Retest phải đọc **posted journal lines**, không chỉ tình trạng giao diện chuyển màu xanh. Nếu sự cố ảnh hưởng hàng loạt billing, lập danh sách tất cả document keys bị kẹt, giải quyết theo batch với cơ chế **idempotent/retry** được kiểm chứng; không xử lý cùng một số invoice hai lần vì người dùng nhấn lại hoặc job tự retry.

## 8. Phân loại gốc lỗi: thiếu cấu hình hay sai trạng thái?

| Loại root cause | Dấu hiệu thường thấy | Chứng cứ quyết định | Hành động phù hợp |
|---|---|---|---|
| **Configuration gap** | Chỉ lỗi với tổ hợp company/plant/sales org/tax/account group mới | Customizing/table/config object phù hợp bị thiếu và reproducible test | Design approval → config đúng nơi → transport/deploy → retest |
| **Master data gap** | Đối tượng cụ thể không có tax/account/valuation/partner field | Master record tại ngày giao dịch, template migration và field validation | Sửa master có kiểm soát; rà dữ liệu tương tự |
| **Transaction status** | Parked/blocked/pending, chưa phải posted | Workflow approval, release eligibility, document status | Tiếp tục bước hợp lệ hoặc xử lý lỗi nghiệp vụ |
| **Interface/integration** | Sender success nhưng receiver missing/error/duplicate | Correlation ID, mapping payload, receiver application log | Sửa mapping/config/timing và reprocess có idempotency |
| **Job/scheduler** | Không chạy, chạy trễ, run OK nhưng app error | Job execution vs business processing logs, schedule và dependency | Sửa lịch/role/variant, xử lý rejected items, rerun có kiểm soát |
| **Cutover data issue** | Chênh số dư đầu kỳ/open documents, sai scope tải | Migration reconciliation, count/control totals, cutover sign-off | Correction theo migration/posting policy; đối chiếu lại |
| **Authorization/SoD** | Một role không thể thao tác hoặc trái phân quyền | Authorization trace, business role, approval policy | Điều chỉnh quyền qua security governance, không chia tài khoản |
| **Posting date/currency** | Số đúng nhưng kỳ/ledger/local currency khác | Posting date, valuation/currency rule, exchange rate và report filter | Sửa rule hoặc giải thích cut-off; không ép kỳ tùy tiện |
| **Reporting/ETL** | FI posted đúng nhưng dashboard thiếu hoặc sai dimension | Refresh ID, mapping/hierarchy, cache, dataset lineage | Sửa model/run, đối chiếu lại report; không tạo FI bút toán giả |
| **Quy trình người dùng** | Thiếu bước nhận hàng/UD/PGI/confirmation, nhập không đúng tình huống | User action log, document flow, training/SOP | Hướng dẫn/thao tác nghiệp vụ có kiểm soát, bổ sung kiểm soát phòng ngừa |

### 8.1. Một lỗi có thể có nhiều nguyên nhân tầng sâu

Ví dụ **“GR/IR chưa cleared”** có thể do invoice chưa đến, invoice bị block bởi price variance, material master thiếu valuation class, tax code sai khiến invoice posting thất bại, hoặc đơn giản invoice là của kỳ sau. Chỉ dùng nhãn **“MM–FI mismatch”** không đủ để giao đúng owner. Điều tra đến **document item, business state, field gây lỗi và posting/log message**.

### 8.2. Không sửa trực tiếp trong sản xuất trước khi xác định điểm đứt

Một giao diện message có **technical status = delivered** nhưng **business status = rejected** là một sự cố ở xử lý ứng dụng hoặc dữ liệu; người vận hành cần đọc receiver log. Nếu “message failed”, cần xem retry có đảm bảo không xử lý trùng hay không. Không chỉnh trực tiếp các bảng giao dịch FI, inventory, ACDOCA hoặc dữ liệu kế toán hệ thống để ép chênh lệch về 0.

## 9. Kiểm soát thay đổi cấu hình trong lúc hệ thống đang hoạt động

Đây là khác biệt quan trọng giữa **sửa lỗi trong dự án UAT** và **sửa lỗi sau go-live**: hệ thống sản xuất có người dùng, dữ liệu kế toán, các giao dịch đang mở và batch jobs thật. Một thay đổi nhỏ ở account determination hoặc field status có thể tác động nhiều pháp nhân, nghiệp vụ cũ và nghĩa vụ báo cáo. Vì vậy, **hypercare không miễn trừ change governance**.

### 9.1. Một change request tối thiểu cần gì?

| Thuộc tính | Ví dụ đối với lỗi billing 9000004001 |
|---|---|
| Incident/change IDs | INC-SD-FI-001 / CHG-0042 |
| Vấn đề và triệu chứng | Billing đã tạo nhưng chưa FI post vì revenue G/L không xác định |
| Business impact | 1 billing, revenue net thiếu 16 triệu, AR gross thiếu 17,6 triệu |
| Root cause dự kiến/đã xác nhận | Mapping revenue account chưa bao phủ tổ hợp mới; phải đọc log và cấu hình thực tế |
| Phạm vi ảnh hưởng | Sales organization, company code, chart of accounts, customer/material account assignment groups, account key |
| Chỉnh sửa đề xuất | Bổ sung/điều chỉnh quy tắc xác định account theo thiết kế FI–SD đã duyệt |
| Alternatives | Sửa master record nếu master sai; xử lý status nếu là approval, không thay customizing sai mục đích |
| Regression scope | Billing khác tổ hợp, credit memo, tax, returns, clearing, account mapping và reporting |
| Kế hoạch triển khai | Đúng landscape DEV→TEST→PROD, thời điểm low-impact, transport/config ID và approver |
| Kế hoạch quay lui/tiếp tục | Cách khôi phục thiết lập cũ nếu được hỗ trợ; cách xử lý các documents đã post sau thay đổi |
| Bằng chứng cuối | Before/after log, accounting reference, FI lines, report reconciliation, reviewer sign-off |

**Quay lui cấu hình không đồng nghĩa đảo bút toán đã post.** Nếu change đã dẫn tới chứng từ FI/MM thật, cần đánh giá **business reversal/adjustment** theo thẩm quyền và period riêng. Không hứa “rollback là mọi dữ liệu trở lại như cũ” khi production transactions đã phát sinh trong cửa sổ triển khai.

### 9.2. Luồng phê duyệt và triển khai an toàn

1. **Triage nghiệp vụ:** đánh giá mức độ ảnh hưởng, có cần dừng một phần giao dịch hay dùng workaround được phê duyệt. Nếu ảnh hưởng thuế/sổ cái trọng yếu, nâng cấp escalation.
2. **Xác nhận root cause:** tái hiện trong non-production với master/config và scenario tương đương; chứng minh lỗi phát sinh tại đâu bằng log.
3. **Design approval:** FI/CO process owner duyệt account determination, tax treatment, valuation/CO assignment; security duyệt role nếu liên quan.
4. **Build/config:** thực hiện thay đổi trong môi trường và công cụ được dự án cho phép; peer review các tổ hợp dữ liệu liên quan.
5. **Functional + regression test:** test lại lỗi gốc và ít nhất một positive/negative case ở các nhánh lân cận; so bút toán và báo cáo, không chỉ xem UI success.
6. **Change authorization:** ghi change ID, package/software collection hoặc transport/config change reference phù hợp edition; phê duyệt cửa sổ triển khai và kế hoạch kiểm tra sau release.
7. **Production deployment:** thực hiện theo lịch/cơ chế SAP được hỗ trợ; kiểm tra job/interface đang chạy để giảm khả năng dữ liệu giữa chừng.
8. **Post-deployment verification:** kiểm tra config version, releasable documents, downstream reports, task queues và số dư; lập danh sách xử lý lại các giao dịch lỗi một cách kiểm soát.
9. **Closure:** incident chỉ đóng khi có bằng chứng nghiệp vụ và FI/CO, không chỉ vì transport/import “successful”.

### 9.3. Những điểm khác nhau giữa các edition

- **SAP S/4HANA on-premise/private edition:** các giao dịch customizing và transport có thể được sử dụng tùy quyền/thiết kế, ví dụ nghiệp vụ SD revenue account determination thường gắn với cấu hình tương ứng. **Không chỉnh customizing trực tiếp trên production** ngoài quy trình được phép.
- **SAP S/4HANA Cloud Public Edition:** thay đổi cấu hình theo công cụ và phạm vi được SAP cung cấp, như các hoạt động cấu hình trong **SAP Central Business Configuration / configuration apps** và cơ chế đưa thay đổi giữa tenants phù hợp. Không giả định có quyền truy cập SPRO/VKOA, sửa bảng DB hoặc sử dụng tất cả T-code của hệ thống on-premise.
- **Ứng dụng/đối tác bên ngoài:** mapping của middleware, API, e-invoice hoặc warehouse có thể được quản lý ở nền tảng khác; cần đồng bộ version nguồn và đích, contract/transport và thủ tục triển khai.

**Nguyên tắc versioning:** Lưu **effective date và config artifact version** cùng incident, vì cùng một tình huống ở trước và sau change có thể chạy theo hai tập thiết lập khác nhau. Phải biết trường hợp nào cần **reprocess**; thay cấu hình chỉ ảnh hưởng giao dịch tương lai không đảm bảo các document bị lỗi trước đó tự động được ghi lại.

### 9.4. Quyết định data correction, document reprocessing hay config change

| Nguyên nhân được chứng minh | Hành động ưu tiên | Không làm |
|---|---|---|
| Customer master thiếu revenue account assignment group | Sửa master với phê duyệt, kiểm các khách hàng cùng lớp, thử lại billing | Thêm rule tùy tiện cho mọi customer để che master thiếu |
| Thiếu account determination rule cho tổ hợp hợp lệ | Bổ sung rule được FI–SD duyệt, regression, deploy, release lại các billing mắc lỗi | Tạo một FI journal thủ công thay tài liệu SD có thể được release |
| Billing đang chờ phê duyệt theo quy trình | Thực hiện bước workflow hợp lệ | Phá quy trình/chỉnh trạng thái trực tiếp để bỏ chờ |
| Message đã nhận nhưng dữ liệu receiver không hợp lệ | Sửa mapping/data, reprocess đúng correlation IDs | Gửi lại nguyên batch nhiều lần khi chưa biết có đích nào đã post |
| Source đúng nhưng report chưa refresh | Sửa/đợi ETL theo SLA, reload đúng scope | Ghi thêm FI để ép dashboard khớp |
| Sai kỳ/ledger trong report filter | Chỉnh filter/report logic và xác nhận báo cáo mục tiêu | Đổi posting date trong nghiệp vụ thật nếu posting đã đúng |

## 10. Công cụ giám sát và kiểm tra tình trạng collector

### 10.1. SAP Cloud ALM for Operations khi đã triển khai

SAP Cloud ALM có thể cung cấp các chức năng vận hành sau; **chỉ sử dụng nếu hệ thống được đăng ký, cấu hình managed components, data collection và quyền phù hợp**.

| Khả năng | Dùng để phát hiện | Bằng chứng cần lấy |
|---|---|---|
| **Business Process Monitoring** | KPI quy trình đầu-cuối, exceptions theo Source to Pay, Lead to Cash, Design to Operate và các process được hỗ trợ | KPI definition, business object scope, threshold, ảnh hưởng, object drilldown |
| **Integration & Exception Monitoring** | Message, exception, timeouts, error status, anomaly volume và luồng trao đổi giữa components | Sender/receiver, message/correlation ID, status, processing time, retry và log |
| **Job & Automation Monitoring** | Job execution failed, runtime lạ, delayed start, **application status error** dù job kết thúc | Job definition/run ID, start/end time, execution vs application status |
| **Alerting / Events** | Phát hiện theo điều kiện cảnh báo, ngưỡng lưu lượng/lỗi và gọi hành động theo thiết lập | Event threshold, alert creation time, assignee, status, acknowledgement |
| **Operations Setup/Health** | Monitoring chưa được cấu hình hoặc không có dữ liệu thu thập | Managed-component configuration status, collector/data quality, last received data |

**Rủi ro nghiêm trọng:** Nếu connector/collector chưa được bật, dashboard có thể không nhận dữ liệu. **0 alerts không có nghĩa 0 errors** khi giám sát thiếu scope hoặc data source đang “Not Configured”. Trước khi tin KPI, kiểm tra **collection coverage, component scope và time frame**; giữ bài test “tạo một event giả lập có kiểm soát trong non-production” để xác nhận đường đi alert.

SAP Cloud ALM **Integration & Exception Monitoring** phân biệt message details, category views và managed components; có thể cấu hình cảnh báo theo số thông điệp lỗi, độ trễ hoặc bất thường số lượng messages. Nhưng **business completion** vẫn cần kiểm ở ứng dụng nhận, không được thay bằng trạng thái “sent”.

**Job & Automation Monitoring** phân biệt **execution status** và **application status**: một job kết thúc về mặt kỹ thuật chưa chắc các document đã được post thành công. Khi job liên quan postings, đọc application log và list failed records, không chỉ màu trạng thái runtime.

### 10.2. Công cụ kiểm tra tại SAP S/4HANA

| Lớp | Giao diện/transaction tham chiếu ở môi trường hỗ trợ | Thực tế cần xác nhận |
|---|---|---|
| SD document flow và billing | Sales/delivery/billing Fiori apps; **VA03, VL03N, VF03** trong GUI khi có | PGI, billing status, accounting reference, blocked docs |
| MM/IV và FI | Purchase order history, Material Documents, Supplier Invoices, Journal Entries; **ME23N, MIGO, MIR4** khi có | GR/IR, stock, invoice/tolerance errors, FI posting |
| FI G/L/AP/AR | Journal Entry/line-item apps, trial balance, ageing; **FBL1N/FBL5N** ở hệ thống phù hợp | Debit/credit, business partner, clearing, ledger, period |
| Production/QM/Asset | Production Order/confirmation, inspection lot, asset transactions, FI/CO reports | Material postings, QM UD, settlement, capitalization/khấu hao |
| Jobs/logs | Application Jobs Fiori; **SM37, SLG1, ST22** và các monitor kỹ thuật nơi được hỗ trợ | Job run vs app log, dump, business exception |
| Messaging | Integration Suite monitoring, SAP AIF, IDoc/queue/web-service monitors nếu dùng | Payload references, duplicate detection, receiver state |
| Group/report | Data Monitor, Consolidation Monitor, Group Data Analysis, analytics report logs | Latest release, translation/elimination, report refresh |

**Lưu ý edition:** Không khẳng định các T-code GUI, monitor AIF, log hay khả năng debug đều tồn tại trong **SAP S/4HANA Cloud Public Edition**. Với cloud, ưu tiên app/API/monitor được SAP công bố cho release/role. Cũng không mặc định Cloud ALM luôn được công ty sử dụng: nếu không có, phải triển khai **monitoring tương đương có kiểm soát** bằng công cụ đã được phê duyệt.

### 10.3. Theo dõi chương trình và giao diện sao cho có đủ dữ liệu

Với một interface chuyển thông tin GR từ warehouse sang S/4HANA:

~~~text
event_id             = WH-GR-2026-00081
source_status        = SENT
message_transport    = DELIVERED
receiver_app_status  = REJECTED
receiver_error       = UNKNOWN_STORAGE_LOCATION
business_doc_posted  = NO
retry_count          = 0
incident_id          = INC-IF-003
~~~

Không được tính là **successful business GR** chỉ vì message_transport = DELIVERED. Hệ thống warehouse có thể đã giao hàng thực tế, nhưng stock chưa post trong SAP; rủi ro phát sinh khi người dùng thao tác nhập kho thủ công trong khi job retry lại đang chờ. Xử lý cần đối chiếu **event ID, SAP material document có/không, stock location, config/master và nguyên tắc idempotency** trước khi retry.

## 11. Quản lý incident: từ cảnh báo đến RCA và revalidation

### 11.1. Sổ incident tối thiểu

| Trường | Giá trị cần lưu |
|---|---|
| Incident ID + liên kết change request | Mã duy nhất và trạng thái hiện hành |
| Detection timestamp + monitoring source | Khi nào nhận alert và từ system/app/collector nào |
| Business owner + technical owner | Ai chịu trách nhiệm tác động và ai sửa |
| Company/plant/process + IDs | C100/P100, billing 9000004001, source/FI/flow/correlation IDs |
| Severity + impact | Số người/chứng từ, doanh thu/tồn kho/thuế, cut-off, hạn phản hồi |
| Expected vs actual | Số tiền, quantity, posting status, ledger/currency/period |
| Root-cause classification | Config/master/process/interface/job/role/reporting và chứng cứ |
| Containment | Đã dừng job, khoanh billing batch, ngăn retry trùng, thông báo người dùng? |
| Fix + approval + deployment | Change/transport, test result, người duyệt, cửa sổ release |
| Retest + reconciliation | Before/after documents, journal entries, report, regression coverage |
| Closure/knowledge transfer | Người xác nhận, ngày hoàn tất, SOP/monitor rule được cập nhật |

**Trạng thái incident** nên tách ít nhất: *New → Triaged → Investigating → Fix Ready → Approved → Deployed → Retesting → Resolved/Closed*. Một issue được “resolved” về kỹ thuật nhưng chưa **business verified** vẫn cần theo dõi; không loại khỏi báo cáo hypercare như đã đóng.

### 11.2. Định nghĩa mức độ ưu tiên tham khảo

| Severity giả định | Ví dụ | Hành động quản trị |
|---|---|---|
| **P1 — Critical** | Nhiều billing không vào FI, lỗi ảnh hưởng đóng kỳ/tax trọng yếu hoặc interface tạo duplicate financial postings | Incident commander, functional + FI ngay, containment, đánh giá dừng giao dịch theo phê duyệt |
| **P2 — High** | Một nhóm suppliers không ghi GR/IR, depreciation job không chạy, tồn kho/value mismatch đáng kể | Owner xử lý ưu tiên, giám sát tiến độ thường xuyên |
| **P3 — Medium** | Một số records fail có workaround kiểm soát, không tác động báo cáo trọng yếu hiện tại | Giao SLA, kế hoạch regression và đào tạo nếu cần |
| **P4 — Low** | UI text, training question, báo cáo hiển thị định dạng chưa nhất quán nhưng số gốc đúng | Theo dõi cải tiến, phân loại request/change |

Ngưỡng số tiền và thời gian cần do doanh nghiệp quyết định. Không thể áp dụng “một hóa đơn < 10 triệu luôn P4” khi giao dịch thuộc khách hàng trọng yếu hoặc liên quan tuân thủ pháp luật.

### 11.3. Bốn câu hỏi trước khi đóng sự cố

1. **Root cause có bằng chứng không?** Log đã chỉ đúng key/config/mapping sai; không chỉ dùng nhận định “SAP glitch”.
2. **Có hết đối tượng bị ảnh hưởng không?** Một ticket có thể tác động 100 invoices; không đóng sau khi sửa đúng một chứng từ mẫu.
3. **Hạch toán và báo cáo đã đúng chưa?** Truy source → FI/CO → report cùng scope, kiểm duplicate/reversals, period/currency/tax và cost object.
4. **Có kiểm soát phòng ngừa không?** Thêm catalog mapping coverage, master data validation, alert hoặc training để lỗi không lặp lại trong tổ hợp tương tự.

## 12. Dashboard hypercare: chỉ số, tính toán và quyết định

### 12.1. Bộ KPI giám sát độc lập với ca kế toán ở mục 7

Giả sử trong một khoảng thời gian giám sát cố định, có **200 sự kiện đủ điều kiện** phải hoàn tất bước business posting, độc lập với ca nghiệp vụ một billing ở mục 7. Danh sách IDs đã được khóa; trong số đó **196** hoàn tất, **195** hoàn tất trong SLA; **1** event bị post trùng không hợp lệ (một event trong danh sách N); **3** exception đang quá hạn. Có **40 cặp số đối soát** bắt buộc, **37** cặp đạt.

| KPI | Công thức | Kết quả | Target giả định | Đánh giá |
|---|---|---:|---:|---|
| Business completion | 196 / 200 × 100 | **98%** | ≥ 99,5% | **FAIL** |
| Within-SLA completion | 195 / 200 × 100 | **97,5%** | ≥ 99% | **FAIL** |
| Unposted backlog | 200 − 196 | **4 sự kiện** | 0 tại cut-off cuối | **FAIL** |
| Duplicate event rate | 1 / 200 × 100 | **0,5%** | 0% | **FAIL** |
| Reconciliation pass | 37 / 40 × 100 | **92,5%** | 100% với cặp critical | **FAIL** |
| Overdue exceptions | Số ticket quá hạn | **3 tickets** | 0 P1/P2 quá hạn | **Cần đối chiếu severity** |

**Lưu ý đo lường:** Số **195 events đúng SLA** phải là **tập con của 196 events hoàn tất**; không tính giao dịch chưa hoàn tất là “đúng hạn” chỉ vì còn thời gian xử lý. Một event có thể đồng thời **duplicate** và **business completed**; do đó không cộng backlog 4 với duplicate 1 để suy ra 5 sự kiện phân biệt. Độ chính xác kế toán của 196 events vẫn cần đối soát độc lập.

### 12.2. Biểu đồ/overview nên cho thấy những gì?

Không chỉ hiển thị “tickets opened/closed”. Dashboard tốt cần bốn góc nhìn:

1. **Transaction funnel** — eligible → source completed → received/acknowledged → business posted → report visible; với object counts theo process và từng bước.
2. **Quality of postings** — amount mismatches theo G/L, inventory/AP/AR/CO, tax, period/currency; phân tách ảnh hưởng của **một** nghiệp vụ lên nhiều tài khoản.
3. **Operational health** — job delay, application-level failures, integration queues, oldest unresolved item, duplicates và collector coverage.
4. **Incident lifecycle** — open P1/P2, tuổi issue, root-cause distribution, repeat incidents, remediation deployed nhưng chưa verified.

Các số phải hiển thị **scope, timestamp, last refresh và filters**. Nếu screenshot từ hai lần cập nhật khác nhau, ghi rõ snapshot để người nghiệm thu không so sai mốc. Với monitoring theo ngày, biết **độ phủ collector** quan trọng không kém số alert: “100% technical success trên 50% interfaces được giám sát” không phải thành công toàn cảnh.

### 12.3. Hướng dẫn phát hiện các tổ hợp cấu hình còn thiếu

Một cách kiểm soát chủ động là lập **configuration coverage matrix** từ **các tổ hợp nghiệp vụ thực sự sẽ dùng**, không phải chỉ từ các tổ hợp đã chạy thành công:

| Loại quy tắc | Chiều dữ liệu tạo tổ hợp | Negative test |
|---|---|---|
| SD revenue account determination | Company/sales org, chart of accounts, account key, customer/material assignment groups | Tổ hợp khách hàng hoặc vật tư mới không tìm được G/L |
| MM automatic account determination | Valuation area/grouping, valuation class, transaction key, movement/special stock | Valuation class mới gây error khi GR/PGI |
| Tax determination | Company/country, tax classification, tax code, document date, transaction type | Một tổ hợp tax code tạo sai VAT base/rate/account |
| Asset Accounting | Asset class, company code, depreciation area, account determination, cost center validity | Mua asset có master nhưng không thể post/depreciate |
| CO/PP | Plant, order type, cost center/activity type, cost element, settlement rule | Order GI/GR xong nhưng không xác định cost/settlement receiver |
| Interfaces | Source system, receiver, message type, master data IDs, unit/currency mapping | Payload lạ bị reject dù sender báo success |

**Bộ test không cần chạy mọi tích Descartes lý thuyết nếu quá lớn**; chọn các tổ hợp có **dữ liệu thật, nguy cơ cao, mới đưa vào sử dụng và ranh giới công ty/plant**. Với change làm thay đổi phạm vi rộng, cần regression matrix được FI/CO và process owner phê duyệt.

## 13. Bộ ca kiểm thử hậu go-live (UAT/Operational Acceptance)

| ID | Given — điều kiện | When — kiểm tra | Then — expected và bằng chứng |
|---|---|---|---|
| **CUT-MON-01** | 200 eligible events đã đóng băng scope | Tính completion/SLA | 98% / 97,5% theo mẫu; mẫu số 200 không thay tùy ý |
| **CUT-MON-02** | 196/200 events completed | Tìm backlog | **4** chưa post, xác định đúng document keys và due time |
| **CUT-MON-03** | Một event bị post trùng | Truy correlation/source ID tới receiver | Duplicate rate 0,5%; xác định hai postings và quy trình xử lý hợp lệ |
| **CUT-MON-04** | Có 40 reconciliation pairs, 37 đạt | Chạy đối soát | Pass 92,5%; có 3 cặp còn lệch với owner |
| **CUT-MON-05** | PO tạo nhưng chưa GR | Kiểm tra FI inventory/AP | Không cảnh báo missing FI vì chưa có business event ghi giá trị |
| **CUT-MON-06** | GR 100 EA × 200.000 | Truy MM → FI | Inventory +20 triệu; GR/IR credit 20 triệu |
| **CUT-MON-07** | Supplier invoice net 20 triệu, VAT 2 triệu | Truy MM-IV → FI/AP | GR/IR cleared; AP +22 triệu, input VAT +2 triệu |
| **CUT-MON-08** | PP GI 60 EA, activity 3 triệu | Kiểm tra order actual | Material cost 12 triệu + activity 3 triệu |
| **CUT-MON-09** | Production GR 30 EA × 500.000 | Kiểm tra order và FG stock | FG +15 triệu, order net 0 theo giả định |
| **CUT-MON-10** | PGI 20 FG × 500.000 | Truy delivery → FI | COGS +10 triệu; FG inventory giảm 10 triệu |
| **CUT-MON-11** | Billing 20 FG × 800.000 chưa accounting release | Truy billing → FI/AR | Missing revenue 16 triệu, VAT 1,6 triệu, AR 17,6 triệu; alert đúng |
| **CUT-MON-12** | Billing chưa FI vì account determination log lỗi | Phân tích customer/material mapping/config | Chỉ ra root cause được chứng minh, không sửa FI thủ công |
| **CUT-MON-13** | Đã phê duyệt config correction | Deploy theo landscape, release lại billing | Một journal đúng, report revenue +16 triệu, AR +17,6 triệu |
| **CUT-MON-14** | Billing đã post, người dùng thử retry | Chạy cơ chế reprocess an toàn | Không tạo FI journal trùng, original và retry IDs khớp |
| **CUT-MON-15** | Một billing trước change đã post đúng | Test regression | Accounting determination cũ còn đúng account/amount |
| **CUT-MON-16** | GR từ WMS message delivered, receiver rejected | Kiểm tra Integration & Exception Monitoring và SAP | Không coi business completed; có error, no material document |
| **CUT-MON-17** | Job status technical success, application error | So job run + app logs | Incident dựa vào failed business records; không báo PASS giả |
| **CUT-MON-18** | Monitoring chưa thu thập được một managed component | Kiểm tra config/collection coverage | Không kết luận zero defects; ghi coverage gap |
| **CUT-MON-19** | Non-valuated GR của asset, invoice chưa post | Kiểm FI-AA | Không báo missing APC tại GR khi thiết kế vốn hóa tại invoice |
| **CUT-MON-20** | QM inspection lot chưa UD và còn trong quality inspection stock | Theo dõi stock readiness | Phân biệt hàng chờ kiểm hợp lệ với bị kẹt quá SLA |
| **CUT-MON-21** | FI late posting sau batch báo cáo/group release | So last posting vs last refresh/release | Tạo exception cut-off và rerun downstream nếu cần |
| **CUT-MON-22** | Production order chưa settle vào ngày chốt | Xem WIP/variance/settlement | Đúng công đoạn và thời điểm, báo lỗi nếu quá lịch/thiếu rule |
| **CUT-MON-23** | Tax code hoặc exchange rate mapping mới | Chạy negative và positive postings | G/L/tax/currency đúng và không ảnh hưởng trường hợp cũ |
| **CUT-MON-24** | Incident sửa được thông qua change đã phê duyệt | Đối chiếu lại document, GL, CO, báo cáo | Business owner ký xác nhận, log trước/sau và regression lưu |
| **CUT-MON-25** | Có P1/P2 open ảnh hưởng sổ cái cuối kỳ | Đánh giá chuyển hypercare → steady state | **NO-GO** theo exit criteria của bài |
| **CUT-MON-26** | Các KPI đạt ngưỡng và mọi issue critical đóng | Thực hiện handover drill | Runbook, alert ownership, SLA, access và escalation được tiếp quản |

**Cách chấm UAT:** Không chỉ ghi “pass/fail”. Lưu **test ID, company/plant, dates, source + target document keys, expected/actual quantity/value/status, ledger/currency, error logs, ticket/change IDs, result, reviewer**. Mỗi case có thể chạy trên dữ liệu test riêng và không cộng số giữa ca 200 events với ca MM–PP–SD ở mục 7.

## 14. Bài tập tự kiểm tra

### Phần A — Tính toán và nhận diện tác động bút toán

Với dữ liệu mục 7, hãy trả lời trước khi mở đáp án:

1. Đã GR **100 EA nguyên liệu × 200.000 VND**, supplier invoice thuế giả định 10%. Giá trị inventory ban đầu, GR/IR và AP gross là bao nhiêu?
2. GI **60 EA nguyên liệu**, sản xuất **30 EA thành phẩm** với activity 3 triệu. Production order net balance theo giả định bằng bao nhiêu?
3. PGI **20 EA FG**, giá vốn 500.000 VND/EA. Tính RM closing, FG closing, COGS và tổng tồn kho.
4. Billing net **20 × 800.000**, VAT 10%. Tính AR gross, revenue, output VAT và gross margin nếu đã post FI.
5. Nếu billing chưa được release, doanh thu và AR thực đã post cho giao dịch này bằng bao nhiêu? Ba khoản sai khác Revenue, VAT và AR có cộng chồng thành một “tổn thất” không?
6. Sau khi sửa account determination, có được post một FI journal mới bằng tay và đồng thời release billing không? Vì sao?

### Phần B — Đo monitoring

1. Với N=200, P=196, L=195, D=1, M=40, V=37, U=3, tính completion, SLA, backlog, duplicate rate, reconciliation pass.
2. Một dashboard hiện “0 messages failed” nhưng collector đã ngừng hoạt động hai ngày. Có được kết luận interface ổn định không?
3. Một PO mới chưa GR và một billing đã accounting-released nhưng report qua ETL chưa refresh trong SLA khác nhau thế nào khi tạo alert?
4. Làm thế nào phân biệt lỗi **thiếu master** và **thiếu config** từ cùng triệu chứng billing chưa vào FI?
5. Sau một transport sửa mapping, giao dịch lỗi cũ có tự động tạo FI journal không? Chứng cứ nào cần xem?
6. Khi nào mới được đóng hypercare dù một số tickets P3/P4 vẫn mở?

### Phần C — Chọn owner và phép kiểm

| Triệu chứng | Câu hỏi học viên |
|---|---|
| A. GR received nhưng supplier invoice không post do tolerance | Ai chủ trì, log nào và báo cáo nào cần so? |
| B. Cloud ALM I&EM “delivered”, SAP S/4HANA không có material document | Kiểm lớp nào trước khi retry? |
| C. FI journal đúng nhưng báo cáo management vẫn thiếu | Có nên tạo FI adjustment không? |
| D. Production GR có số lượng đúng nhưng actual/WIP sai | Kiểm master, cost, order và settlement theo thứ tự nào? |
| E. ACDOCU khác ACDOCA sau một FI late posting | Rerun và sign-off thế nào? |

<details>
<summary><strong>Đáp án và cách đối chiếu</strong></summary>

**Phần A**

1. Inventory tại GR **20.000.000 VND**, Có GR/IR **20.000.000 VND**; khi invoice post Nợ GR/IR 20 triệu, input VAT 2 triệu, Có AP **22.000.000 VND**. GR/IR sau invoice đủ điều kiện = **0**.
2. Chi phí material **60 × 200.000 = 12.000.000**; cộng activity **3.000.000**; GR 30 FG × 500.000 = **15.000.000**; order balance giả định **12 + 3 − 15 = 0 triệu**.
3. RM **40 × 200.000 = 8.000.000**, FG **10 × 500.000 = 5.000.000**, COGS **20 × 500.000 = 10.000.000**, tổng inventory **13.000.000 VND**.
4. Revenue **16.000.000 VND**, output VAT **1.600.000**, AR gross **17.600.000**, gross margin **16 − 10 = 6 triệu VND**.
5. Với riêng billing đang lỗi, **FI revenue 0 và AR 0**, còn thiếu revenue **16 triệu**, VAT **1,6 triệu** và AR **17,6 triệu**. Đây là cùng một nghiệp vụ, không cộng thành 35,2 triệu tổn thất.
6. **Không.** Manual FI journal bù có thể trùng khi release billing. Sửa nguyên nhân, chạy nghiệp vụ tích hợp được cho phép, kiểm journal một lần và ghi evidence.

**Phần B**

1. Completion **98%**, within-SLA **97,5%**, backlog **4**, duplicate event rate **0,5%**, reconciliation pass **92,5%**, **3** exceptions quá hạn.
2. **Không.** Phải xác nhận collectors, managed components, scope, last received message và dữ liệu thực tế. Không có dữ liệu đo không phải bằng chứng không có lỗi.
3. PO chưa GR chưa tới bước tạo FI inventory/AP ⇒ không cảnh báo missing FI. Billing đã accounting-released nhưng report batch chưa refresh ⇒ xét **last successful refresh và SLA**, đánh lỗi nếu quá hạn hoặc bản final cần số mới.
4. Kiểm billing log và các field account assignment; so cùng tổ hợp với một billing đúng; tra master record và configuration rule. **Thiếu master** nếu trường BP/material bắt buộc rỗng/sai; **thiếu config** nếu master hợp lệ nhưng không có rule xác định G/L cho tổ hợp được duyệt.
5. **Không chắc.** Phải release/reprocess từng document theo chức năng hỗ trợ, kiểm accounting status, reference FI, retry logs, idempotency và không double post.
6. Khi không còn critical/high issue chưa có giải pháp ảnh hưởng trọng yếu, monitoring coverage và KPI/closed-period reconciliations đạt, owner/support team có SLA, runbook và người có thẩm quyền **ký chấp thuận ngoại lệ còn lại**. Không kết thúc chỉ vì hết lịch.

**Phần C**

- **A:** MM-IV + FI/AP kiểm invoice tolerance/blocking reason, PO history, GR/IR, vendor invoice và FI journal. Sửa nguyên nhân theo quyền, không tự clear GR/IR.
- **B:** Integration/Basis cùng MM kiểm **receiver application status và message ID**, error storage location/master, material document tồn tại hay chưa; quyết định retry có kiểm soát.
- **C:** Reporting/Analytics cùng FI kiểm **filters, refresh ID, ETL/mapping và snapshot**, không post FI adjustment nếu source đúng.
- **D:** PP/CO/MM kiểm BOM/routing/production version, GI/confirmation/GR, activity rates, order actuals, settlement rules và WIP/variance theo giai đoạn.
- **E:** Group Reporting/FI kiểm last source posting vs release ACDOCU, unblock/release delta, rerun validations/translation/eliminations bị ảnh hưởng, block và business sign-off lại.

</details>

## 15. Exit criteria và bàn giao hypercare sang steady state

### 15.1. Điều kiện ra khỏi hypercare

| Gate | Câu hỏi nghiệm thu | Bằng chứng |
|---|---|---|
| **H01 — Monitoring coverage** | Mọi quy trình critical và interfaces có rule, owner, collector đang hoạt động? | Scope inventory, data collection checks, alert test |
| **H02 — Business completion** | Event đủ điều kiện đã post đúng, đạt SLA và không có backlog critical? | KPI theo population khóa, ageing và docs |
| **H03 — Cross-module reconciliation** | Inventory/AP/AR/GRIR, revenue/COGS, CO/WIP, asset và tax có giải trình? | Reconciliation packs và FI/CO sign-off |
| **H04 — Data migration/cutover** | Opening balances, open orders, master data và migration exceptions đã xử lý? | Cutover baseline vs actual, issue list và approval |
| **H05 — Incident quality** | Không có P1/P2 chưa giải quyết hoặc không có phương án phê duyệt phù hợp? | Severity register, RCA, retrospective, accepted-risk log |
| **H06 — Change control** | Mọi emergency fix đã có transport/config trace, regression và evidence? | Change register, approvals, test results |
| **H07 — Operational readiness** | Support team có quyền, tài liệu, lịch trực, SLA và escalation? | Runbook, access test, shadowing/handover checklist |
| **H08 — Closing/reporting** | Báo cáo kỳ đầu được tái lập đúng cut-off, ledger/currency, reconciliation và ký duyệt? | Final report pack, posting/cutover logs, sign-off |
| **H09 — Ownership transfer** | Có người và thời điểm nhận trách nhiệm từng monitor/incident? | RACI, acceptance record và support calendar |

Một dự án có thể cho phép **P3/P4 đã được duyệt** chuyển qua backlog steady state. Nhưng với **P1/P2 đang làm sai sổ cái, gây thất thoát giao dịch hoặc rủi ro tuân thủ lớn**, mặc định là **NO-GO** theo tiêu chí ví dụ; mọi ngoại lệ phải có owner, mitigation, business approval và thời hạn rõ ràng. Đây là **quy tắc gợi ý**, không phải tiêu chuẩn SAP áp đặt cho mọi tổ chức.

### 15.2. Runbook tối thiểu cần bàn giao

- **Danh mục quy trình và dữ liệu:** process maps, company/plant scope, source–target references, report/filter/ledger/currency.
- **Monitor inventory:** tên app/job, alert rule, data source/collector status, thời điểm chạy, retention, owner.
- **Daily controls:** dữ liệu cần tải, phép đối chiếu, công thức KPI, nguồn expected, threshold và hướng xử lý N/A.
- **Incident playbooks:** ví dụ billing không FI, GR/IR aging, WMS rejected, PP settlement error, report stale; các bước triage và escalation.
- **Change process:** cách request/approve/test/deploy/config rollback và ai kiểm journal sau thay đổi.
- **Reprocessing controls:** queue/message IDs, cách kiểm processed IDs, duplicate prevention, cancellation/reversal rules.
- **Data reconciliation:** cutover baselines, first-closing evidence, xử lý late postings, audit trail.
- **Security and separation of duties:** quyền production, không dùng tài khoản chung để bypass, audit logs.
- **Training:** key users và support team phải tự xử lý được ca giả lập từ alert tới root cause và retest, không chỉ biết tìm dashboard.

### 15.3. Mẫu RACI rút gọn

| Hoạt động | Process owner | SAP Functional | Integration/Basis | FI/CO controller | Support lead |
|---|---|---|---|---|---|
| Xác định business threshold/SLA | **A** | R | C | C | C |
| Theo dõi job/interface | C | C | **R** | I | **A** |
| Phân tích sai G/L/CO/tax | C | **R** | C | **A** | I |
| Duyệt remediation ảnh hưởng kế toán | C | R | C | **A** | I |
| Deploy change đúng landscape | C | **R** | **R** | C | **A** theo governance |
| Chứng thực dữ liệu sau sửa | **R** | R | C | **A** | I |
| Bàn giao hypercare | **A** | R | R | C | **R** |

Ký hiệu **R = Responsible**, **A = Accountable**, **C = Consulted**, **I = Informed**. Trong bảng, A có thể khác nhau theo quy chế doanh nghiệp và loại thay đổi; trước khi dùng vào production, phải xác nhận **một owner cuối** cho mỗi quyết định, không dùng RACI giả lập này thay quyền phê duyệt chính thức.

## 16. Checklist SAP Functional và tài liệu SAP tham khảo

### 16.1. Checklist trước mỗi buổi kiểm tra hypercare

- [ ] Khóa đúng **tenant/company/plant, fiscal year/period, ledger, currency, source refresh**.
- [ ] Biết rõ tập **eligible business events**; loại N/A theo quy tắc, không che các docs đã đủ điều kiện post.
- [ ] Có bản trạng thái và account documents cho **PO→GR→invoice→FI**, **SO→delivery→PGI→billing→FI**, **PP GI→GR→CO settlement** và các luồng critical khác.
- [ ] Đã so **quantity/value/tax/currency** theo cùng ý nghĩa kinh tế; không nhầm net/gross và không cộng double postings.
- [ ] Đã xác minh collector/managed components, job **execution status** và **application status**, đúng scope và time window.
- [ ] Mọi thông điệp lỗi có source ID, correlation ID, receiver status và quyết định reprocessing không trùng.
- [ ] Lỗi ở **master, config, interface, period, reporting hay process** được phân loại bằng log, không phán đoán theo triệu chứng bề mặt.
- [ ] Mọi sửa production có incident/change ID, approval, regression, release record và kế hoạch post-deployment checks.
- [ ] Sau fix, truy từ **source tới FI/CO và báo cáo**; lưu before/after documents và người xác nhận.
- [ ] Dashboard có KPI với mẫu số, SLA, severity và **monitoring coverage**, không biến “không có data” thành “mọi thứ OK”.
- [ ] Các kết quả closing đầu tiên đã đối chiếu, exception trọng yếu có chủ sở hữu và phê duyệt.
- [ ] Support team có đủ quyền, runbook, backup owner và escalation để hoạt động sau hypercare.

### 16.2. Nguồn chính thức tham khảo

1. [SAP Help — Business Process Monitoring, SAP Cloud ALM](https://help.sap.com/docs/cloud-alm/applicationhelp/business-process-monitoring): monitoring các KPIs của quy trình đầu-cuối, anomalies và cảnh báo.
2. [SAP Help — Integration & Exception Monitoring](https://help.sap.com/docs/cloud-alm/applicationhelp/integration-exception-monitoring?locale=en-US): theo dõi messages, exceptions, alerts và drilldown across managed components.
3. [SAP Help — Integration & Exception Monitoring: Configuration](https://help.sap.com/docs/cloud-alm/applicationhelp/configuring-integration-monitoring): thiết lập scope, time frame, collector và data retention.
4. [SAP Help — Integration & Exception Monitoring: Events](https://help.sap.com/docs/cloud-alm/applicationhelp/configuring-events): phát hiện erroneous messages, high processing time và processing-count anomalies với thresholds.
5. [SAP Help — Job & Automation Monitoring](https://help.sap.com/docs/cloud-alm/applicationhelp/job-automation-monitoring?locale=en-US): phân biệt execution status và application status, giám sát run duration và job anomalies.
6. [SAP Help — Operations Setup](https://help.sap.com/docs/cloud-alm/applicationhelp/operations-setup): kiểm tra trạng thái cấu hình và runtime của dữ liệu monitoring.
7. [SAP Learning — Managing Hypercare and Transitioning to Support](https://learning.sap.com/courses/managing-human-capital-management-implementations-with-sap-activate/managing-hypercare-and-transitioning-to-support_f7d4240b-8ed5-41bf-aad3-24ab31f3d41b): nguyên tắc ổn định production, handover, quality gates và sign-off trong SAP Activate.
8. [SAP Help Portal](https://help.sap.com/): tìm tài liệu chính xác theo **SAP S/4HANA edition/release**, quy trình, app, account determination và khả năng monitor hiện được triển khai.

> **Giới hạn áp dụng:** Các số tiền, ngày, status, company codes, thresholds, severity và RACI trong bài là **tình huống học tập**, không phải thông số mặc định hoặc báo cáo thật. Khi cấu hình giám sát trên production phải dùng policy hiện hành, bảo đảm phân quyền, chấp thuận thay đổi và tránh ảnh hưởng các chứng từ kế toán đang vận hành.

**Kết luận:** Theo dõi sau triển khai chỉ có ý nghĩa khi **chuyển một alert thành nguyên nhân có chứng cứ và một bản sửa đã được đối chiếu xuyên phân hệ**. Giám sát không dừng ở màn hình báo “Success”, mà phải chứng minh **giao dịch đúng, bút toán đúng, báo cáo đúng, không trùng, đúng thời hạn và có chủ sở hữu chịu trách nhiệm**.

