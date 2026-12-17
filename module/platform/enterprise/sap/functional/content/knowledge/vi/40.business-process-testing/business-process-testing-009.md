# Ghi bằng chứng gồm dữ liệu cấu hình, số chứng từ, thông báo và kết quả đối chiếu

## 1. Vì sao bằng chứng quyết định chất lượng kiểm thử nghiệp vụ?

Khi kiểm thử một quy trình SAP, ghi “Đã tạo PO thành công” hoặc “Kết quả PASS” **chưa đủ** để chứng minh hệ thống vận hành đúng. Đội mua hàng có thể tạo được purchase order (PO) nhưng goods receipt (GR) không cập nhật đúng tồn kho; supplier invoice có thể ghi nhận thành công nhưng GR/IR clearing hoặc thuế đầu vào bị định khoản sai. Người kiểm thử phải có **bằng chứng có thể lần theo** từ quy tắc cấu hình đến chứng từ, thông báo, số liệu và bút toán.

Bài học thuộc chương **Kiểm thử nghiệp vụ** trong phạm vi **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình trên SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trọng tâm là kỹ năng **thiết kế, ghi lại, kiểm tra và bàn giao evidence package** cho SIT (System Integration Testing), UAT (User Acceptance Testing), kiểm thử hồi quy hoặc xác minh sau sửa lỗi.

Sau bài này, người học có thể:

1. Nêu tối thiểu **bốn nhóm bằng chứng cốt lõi**: dữ liệu/cấu hình, số chứng từ, thông báo/trạng thái và kết quả đối chiếu.
2. Ghi được **điều kiện đầu vào, kịch bản, kết quả kỳ vọng, kết quả thực tế, người thực hiện và thời điểm** mà người thứ hai có thể tái hiện.
3. Phân biệt một **thông báo thành công trên giao diện** với **giao dịch đã ghi sổ** và **chứng từ liên phân hệ thực sự khớp**.
4. Đối chiếu đúng **quantity, value, tax, G/L, cost object, posting period, currency và reversal** trên chuỗi chứng từ.
5. Xử lý ca lỗi bằng evidence before/after, defect ID, retest và regression mà không sửa bừa chứng từ hoặc làm lộ dữ liệu nhạy cảm.

> **Giới hạn triển khai:** Tên SAP GUI transaction, Fiori app, màn hình customizing, message class/number và cấu trúc accounting document thay đổi theo SAP ERP/S/4HANA, edition, localization và cấu hình. Những mã trong bài chỉ là **điểm tìm hiểu thường gặp**, không phải danh sách giao diện được bảo đảm có trên hệ thống. Dữ liệu tình huống đều là **giả định đào tạo**.

## 2. Các thuật ngữ và nguyên tắc kiểm thử

| Thuật ngữ | Ý nghĩa | Ngộ nhận cần tránh |
|---|---|---|
| **Test case** | Một tình huống có điều kiện, bước thực hiện, dữ liệu, expected/actual và kết luận | Một danh sách thao tác thiếu tiêu chí PASS |
| **Test scenario** | Luồng end-to-end gồm nhiều test cases hoặc quy trình tích hợp | Một ảnh chụp màn hình |
| **Test evidence** | Tài liệu/thông tin xác minh được những hành động và kết quả cụ thể | Chỉ một câu “đã test xong” |
| **Configuration evidence** | Thông tin cho thấy quy tắc SAP nào áp dụng tại thời điểm test | Chỉ ảnh customizing không có client, effective date và object key |
| **Document evidence** | ID chứng từ và liên kết nghiệp vụ, có thể bao gồm fiscal year, company code và item | Ghi mỗi số 10 chữ số rồi không biết nó thuộc hệ thống/kỳ nào |
| **System message evidence** | Message ID/class/number, loại S/W/E/I/A khi áp dụng, nội dung và ngữ cảnh | Cứ thấy message màu xanh là mọi bước liên phân hệ đều PASS |
| **Reconciliation evidence** | Công thức, phạm vi, số liệu nguồn–đích, chênh lệch và tài liệu tham chiếu | Chỉ nhìn hai báo cáo có số tổng gần bằng nhau |
| **Traceability** | Liên kết yêu cầu → test case → cấu hình/data → document flow → evidence → defect → retest | File bằng chứng rời rạc không biết phục vụ yêu cầu nào |
| **SIT/UAT** | SIT xác nhận tích hợp kỹ thuật/nghiệp vụ; UAT xác nhận mức độ đáp ứng vận hành do người dùng nghiệp vụ đánh giá | Xem SIT PASS là thay cho chấp thuận UAT |

### 2.1. Quy tắc bốn nhóm bằng chứng

Mỗi test case có thể kiểm chứng nghiệp vụ phải trả lời được:

| Nhóm | Câu hỏi | Bằng chứng nên giữ |
|---|---|---|
| **A. Cấu hình và dữ liệu** | Vì sao SAP xử lý giao dịch theo cách này? | Process variant, company/plant, order type, movement/account determination, tax code, relevant master data và effective values |
| **B. Số chứng từ và luồng tham chiếu** | Đã tạo/post thực sự những object nào? | PO/item, material document/year/item, invoice document, FI journal entry, production order, delivery/billing ID, liên kết |
| **C. Thông báo và trạng thái** | Hệ thống xác nhận, cảnh báo hoặc chặn gì? | Message text, ID/class/number nếu hiển thị, severity, timestamp, before/after status, job/interface log |
| **D. Đối chiếu số liệu** | Số lượng, giá trị, bút toán và trạng thái có phù hợp tiêu chí? | Bộ tính độc lập, FI/CO lines, stock/GRIR/order balances, kỳ/currency và delta |

**Không phải test case nào cũng phát sinh chứng từ.** Khi test tình huống negative (ví dụ hệ thống chặn post do thiếu thông tin bắt buộc), bằng chứng đúng là **thông báo lỗi + trạng thái không có posting**, kèm dữ liệu đầu vào và cấu hình. Không điền một số chứng từ giả chỉ để bảng evidence đủ cột.

### 2.2. Nguyên tắc ba lớp xác minh

1. **Hành động trên giao diện:** người kiểm thử nhập dữ liệu đúng, chọn thao tác và nhận response.
2. **Trạng thái đối tượng:** SAP lưu thay đổi trên document/order/master; số chứng từ tồn tại và trạng thái có ý nghĩa đúng.
3. **Tác động nghiệp vụ/liên phân hệ:** tồn kho, công nợ, G/L, giá vốn, chi phí, thuế hoặc cost object phản ánh đúng và có khả năng truy vết.

Một thông báo như “Document saved” chỉ trực tiếp chứng minh **một hành động lưu đã được xử lý** trong phạm vi message đó. Để kết luận **“GR đã ghi FI đúng”**, còn phải mở **material document/accounting document** và kiểm giá trị/tài khoản tương ứng. Ngược lại, có luồng chỉ lưu một order hoặc warning nhưng không hạch toán ở bước đó; phải viết expected behavior chính xác theo nghiệp vụ.

## 3. Từ yêu cầu nghiệp vụ đến hồ sơ bằng chứng

### 3.1. Sơ đồ traceability

~~~mermaid
flowchart TD
    A[Business requirement / control ID] --> B[Test scenario & test case]
    B --> C[Environment + config baseline + master data]
    C --> D[Test inputs và thao tác thực hiện]
    D --> E[UI message / API / job log]
    D --> F[Document IDs và trạng thái]
    F --> G[Document flow, MM/SD/PP và FI/CO]
    E --> H[Actual vs expected / reconciliation]
    G --> H
    H --> I{Đạt tiêu chí PASS?}
    I -->|Có| J[Reviewer sign-off và evidence pack]
    I -->|Không| K[Defect ID, impact, reproduction steps]
    K --> L[Fix + retest + regression]
    L --> C
~~~

Một test case phải tham chiếu **business requirement** và có **expected result được chốt trước khi chạy**. Người kiểm thử không nên nhìn số thực tế rồi thay expected result cho khớp. Nếu yêu cầu thay đổi hợp lệ, cập nhật version của test case kèm phê duyệt, không ghi đè âm thầm lịch sử.

### 3.2. Khung test case nên dùng

| Trường | Nội dung cần ghi | Ví dụ |
|---|---|---|
| Test case ID | Mã duy nhất, liên kết requirement và scenario | BPT-P2P-009-01 |
| Requirement/control | Quy tắc cần chứng minh | Nhập hàng làm tăng stock và credit GR/IR đúng giá |
| Priority/risk | Critical/high/medium theo tiêu chí dự án | High – tác động tồn kho và tài chính |
| Environment | Tenant/system, client, release, test company/plant, ngày run | QAS client test, VN01/P01 |
| Config baseline | Object key, thông số có hiệu lực, transport/build/version | PO doc type, valuation/account determination snapshot |
| Test data | BP/material/UoM, số lượng, giá, currency, tax, loại chứng từ | MAT-01, 80 EA, 100.000 VND/EA |
| Precondition | Master active, stock/period, quyền, PO approval, không có posting trùng | PO được phát hành và posting period mở |
| Steps | Thao tác tuần tự, input, expected riêng từng bước | Tạo PO → GR → invoice → xem FI |
| Expected result | Dạng kiểm được: status, message, document, quantity, account, amount | GR 80 EA và Dr Inventory/Cr GRIR 8 triệu |
| Actual result | Số liệu đọc từ hệ thống, message, docs thật | Document ID + dòng FI + tồn trước/sau |
| Evidence references | Mã ảnh/log/export và kiểm soát quyền | EVD-01..EVD-08 |
| Outcome | PASS/FAIL/BLOCKED/NOT RUN theo quy tắc | PASS khi đủ cả bốn nhóm evidence |
| Defect/retest | Defect ID, root cause, fix, retest version | DEF-042, retest R2 |
| People/timing | Tester, reviewer, date/time/timezone, approval | Test at YYYY-MM-DD HH:mm ICT |

**Ranh giới dữ liệu:** thông tin cấu hình và master chỉ dùng để **giải thích kết quả**; expected output phải được xác lập từ yêu cầu/đặc tả nghiệp vụ đã duyệt. Một cấu hình đang tồn tại nhưng trái yêu cầu vẫn phải báo **FAIL**, không suy rằng “SAP làm đúng cấu hình” nghĩa là test đạt nghiệp vụ.

### 3.3. Điều kiện đầu vào có thể ảnh hưởng kết quả

| Vùng SAP | Precondition có thể tác động | Cách chứng minh |
|---|---|---|
| FI | Company code, ledger, open posting period, tax code, exchange rate, G/L validity | Document header, FI configuration snapshot, posting date |
| MM | Plant/SLoc, valuation, PO item category/account assignment, GR-based invoice verification, movement type | PO item, material master, stock before, IV setting |
| SD | Sales area, partner functions, pricing/tax classification, billing relevance, delivery status | Sales order/master snapshot, pricing, document flow |
| PP | BOM, routing, production version, order type, release control, component availability | Production order, components, order statuses |
| CO | Cost center/order/WBS validity, settlement rule, period and account mapping | CO object details, allocation/settlement configuration |
| Logistics | Batch/serial/HU, stock category, WM/EWM task confirmation, interface state | Warehouse task, bin/stock and integration log |

Một test chạy **cùng thao tác** nhưng khác company code, posting date, stock category hoặc tax code có thể cho kết quả khác hợp lệ. Vì vậy không ghi duy nhất “trên QAS” mà bỏ company/plant/period.

## 4. Thu thập bằng chứng cấu hình sao cho chứng minh được kết quả

### 4.1. Cấu hình nào phải ghi lại?

Người kiểm thử không cần chụp mọi màn hình customizing của SAP. Chỉ giữ **cấu hình có quan hệ nhân quả** với expected behavior:

| Business control | Ví dụ cấu hình/dữ liệu tác động | Expected behavior cần kiểm |
|---|---|---|
| PO approval/release | Document type, release/flexible workflow rules theo hệ thống | Chưa duyệt thì không được thực hiện bước bị kiểm soát |
| Goods movement | Movement type, update control, valuation area, account determination | GR tăng đúng stock/value, sinh FI khi nghiệp vụ có hạch toán |
| Invoice verification | GR-based IV flag, tolerance keys, invoice block/payment status | Hóa đơn vượt quantity/price được xử lý theo policy |
| SD tax/pricing | Customer/material tax classification, condition records, pricing procedure | Tax condition, base, rate đúng trường hợp test |
| Production order | Order type, release check, scheduling, backflush/automatic GR | Status và goods movements đúng cơ chế; không double post |
| CO allocation | Sender/receiver, cycle version, tracing factor, period | Receiver debit, sender credit, total balanced |
| Settlement | Settlement profile/rule, eligible cost, receiver | Order/WBS settlement và residual đúng |
| FI period/authorization | Posting period, role, account type | Post được/chặn theo ngày và quyền đúng policy |

**Không coi dữ liệu chủ là customizing:** BP, material master, asset master và cost center master là **master data**; document type, tax procedure và account determination thuộc lớp **configuration/customizing**; PO, GR, billing và FI journal là **transactional data**. Trong evidence package nên tách rõ cả ba để dễ xác định nguyên nhân.

### 4.2. Bằng chứng cấu hình tối thiểu

Lưu đủ: **tên chức năng/màn hình, system/client, company code/plant/sales org hoặc controlling area, object key, giá trị tham số, hiệu lực, ảnh hoặc report xuất, thời điểm chụp và tên người kiểm**. Khi phù hợp, liên kết transport/change request hoặc release configuration để chứng minh test đã chạy trên bản nào.

Ở môi trường dùng SAP GUI có thể truy các hoạt động cấu hình qua **SPRO**/IMG theo quyền; trong S/4HANA Cloud có thể dùng các chức năng configuration được cung cấp theo edition. Không coi ảnh chụp từ một client khác hoặc từ bản blueprint chưa áp dụng là chứng cứ về **cấu hình đang hoạt động tại thời điểm test**.

**Cảnh báo bảo mật:** không chụp password, API keys, chuỗi token, dữ liệu nhân sự nhạy cảm hoặc toàn bộ supplier bank accounts. Nếu phải lưu ảnh/log, che hoặc hạn chế truy cập các trường không cần thiết; vẫn giữ **khóa kiểm chứng** mà nhóm kiểm thử có quyền sử dụng.

### 4.3. Gắn bằng chứng cấu hình với kết quả, không chỉ lưu ảnh

Ví dụ kiểm thử invoice vượt giá trị PO 5%:

1. **Requirement:** hóa đơn chênh lệch vượt giới hạn phải bị chặn thanh toán hoặc xử lý theo loại block được doanh nghiệp phê duyệt.
2. **Config evidence:** tolerance key/threshold/điều kiện áp dụng cho company code và loại invoice trong kỳ test.
3. **Input:** giá PO, invoice price, quantity, currency, tax và điều kiện item đúng.
4. **Actual:** system message, invoice document nếu được post có block, payment block status; hoặc error nếu nghiệp vụ chặn posting.
5. **Reconciliation:** delta price × quantity, giá trị net và các bút toán hợp lệ.

**Phân biệt blocking posting và payment blocking:** một số quy trình invoice verification có thể vẫn **post invoice** nhưng đặt **payment block**. Nếu expected là “không được trả tiền trước khi duyệt”, việc hệ thống tạo invoice document **không tự động là FAIL**. Phải đọc đúng status và yêu cầu kiểm soát.

## 5. Số chứng từ và thông báo: ghi thế nào để truy được?

### 5.1. Khóa chứng từ phải đủ cấp

| Đối tượng | Khóa nên lưu khi phù hợp | Đường đối chiếu |
|---|---|---|
| **PO** | Purchasing document + item, company/purchasing org/plant | PO history, schedule lines, receipts/invoices |
| **Material document** | Document number + fiscal year + item, movement type, posting date, material/batch/plant/SLoc | Stock change, FI accounting reference khi có |
| **Supplier invoice** | Invoice document + fiscal year + item/PO reference | Vendor/AP, tax line, GR/IR |
| **FI journal entry** | Accounting document + company code + fiscal year + line item/ledger khi liên quan | Debit/credit, G/L, tax, CO objects |
| **Sales order** | Sales document + item, sales area | Delivery, billing, partner/pricing |
| **Delivery/billing** | Delivery/billing document + item, accounting status/reference | Goods issue, customer AR, revenue, tax |
| **Production order** | Order number, material, plant, operations/components | GI/confirmation/GR, order costs, status |
| **WM/EWM** | Warehouse, WT/TO ID, item, HU, confirmation status | Bin-level stock, physical handling |
| **CO allocation/settlement** | Run/job ID, sender/receiver, period, FI/CO document refs | Amount transfer and residual |

Một số ứng dụng Fiori có đường **“Related Documents”**, **“Document Flow”** hoặc điều hướng theo semantic object; nơi khác dùng SAP GUI để xem lịch sử. Việc mở được PO **không chứng minh invoice là của đúng PO item**: phải đối chiếu item-level reference và amount.

### 5.2. Mẫu chuỗi chứng từ có thể kiểm toán

~~~text
Requirement ID       -> BPT-REQ-004
Test case            -> BPT-P2P-009-01
Environment          -> QAS / client test / VN01 / P01
Configuration        -> CFG-PO-01; CFG-GR-02; CFG-INV-03
Test data snapshot   -> DATA-001
PO number/item       -> [số thực tế]/10
GR material doc      -> [số thực tế]/[năm]/[item]
Invoice doc          -> [số thực tế]/[năm]/[item]
FI journal entry     -> [số thực tế]/[company]/[năm]/[line]
Messages/logs        -> MSG-01 .. MSG-04
Reconciliation       -> REC-001 (quantity, GR/IR, VAT, A/P, GL)
Defect               -> NONE hoặc DEF-[ID]
Reviewer status      -> PASS/FAIL/BLOCKED theo bằng chứng
~~~

Các giá trị trong ngoặc vuông là **chỗ điền sau khi lấy từ môi trường test**, không phải chứng từ giả định đã tồn tại. Trong tài liệu đào tạo có thể dùng số minh họa, nhưng **biên bản SIT/UAT thật** phải ghi ID thực và source environment để người khác mở lại.

### 5.3. Ghi thông báo đúng ngữ cảnh

| Trường | Cần thu thập | Vì sao |
|---|---|---|
| Message text | Nội dung đầy đủ ở UI hoặc log | Xác định kết quả hệ thống truyền đạt |
| Message class/number | Mã kỹ thuật khi truy xuất được | Hỗ trợ phân loại lỗi, tái lập bằng ngôn ngữ giao diện khác |
| Severity | Success, warning, error, information/abort theo ngữ cảnh | Không đồng nhất warning với hard block |
| Timestamp/timezone | Thời điểm SAP server và client/thiết bị | Tách lần chạy và tránh nhầm response cũ |
| Screen/function | App hoặc t-code, action đã nhấn, object number | Phân biệt Save, Post, Release, Confirm, Simulate |
| Status/result | Draft, saved, posted, blocked, reversed, released... | Tìm trạng thái thực tế sau message |
| Job/interface correlation | Job ID, queue/log correlation nếu có | Phân biệt bước đồng bộ, bất đồng bộ |

Nếu test kỳ vọng **bị từ chối**, cần ghi **input gây lỗi, text/severity, object status và xác minh không có posting/ID mới hợp lệ**. Nếu test kỳ vọng **warning nhưng được post**, cần thu cả warning lẫn accounting document và trạng thái downstream. Không dùng thông điệp cũ hoặc ảnh đã cắt mất context làm bằng chứng cho lần chạy mới.

## 6. Bằng chứng đối chiếu: từ công thức đến chứng từ FI/CO

### 6.1. Khóa phạm vi trước khi tính

Một phép đối soát được chấp nhận cần thống nhất ít nhất:

| Khóa | Cách chốt | Sai lệch nếu bỏ qua |
|---|---|---|
| **Company/plant/SLoc** | Pháp nhân và địa điểm nhận/giao đúng test case | Lấy tồn hoặc G/L của đơn vị khác |
| **Fiscal year/period/posting date** | Kỳ kế toán cần kiểm và ngày chốt | GR ngày cuối tháng nhưng invoice sang tháng sau |
| **Object/item** | PO item, sales item, production order và các reference tương ứng | Nhân đôi hoặc gộp sai các item khác nhau |
| **Currency/UoM** | Document/local currency, base/alternative UoM, conversion và rounding | Cộng EUR với VND; nhầm box với EA |
| **Document status** | Posted, parked, blocked, reversed, canceled hoặc open | Đếm chứng từ chưa hạch toán hoặc chưa đảo |
| **Valuation/accounting scope** | Price control, valuation area, ledger/G/L, tax input/output | So gross invoice với net GR/IR hoặc so sai ledger |
| **Data freshness** | Cùng thời điểm báo cáo và response của interface/job | Số ở MM đã mới nhưng FI report còn snapshot cũ |

Chỉ đối soát **giá trị có cùng định nghĩa**. Ví dụ tổng giá trị PO chưa nhận (*open PO value*) khác với **GR/IR chưa đối ứng**, và lượng vật tư có trên kho khác lượng vật tư **khả dụng sau các cam kết**.

### 6.2. Một số công thức đối soát thực dụng

~~~text
Goods receipt quantity (net)
  = Tổng lượng GR hợp lệ - tổng lượng GR bị đảo/hủy liên quan

Open PO quantity (đơn giản, không tính thay đổi/đóng hàng)
  = PO ordered quantity - net GR quantity

GR/IR open value tại đúng PO item (giá trị trước thuế)
  = Net GR value - Net IR value
  (quy ước dương = số dư Có của GR/IR)

Stock roll-forward ở đúng plant/SLoc/batch/stock type
  = Opening book stock + Inbound net - Outbound net
    + Chuyển loại/điều chỉnh hợp lệ có dấu

Document balance
  = Total debit - Total credit = 0

Reconciliation delta
  = Actual value - Expected value
~~~

**Giới hạn:** các công thức là khung kiểm chứng với giả định đơn giản; thực tế còn partial receipts, returns, price differences, valuation, special stock, cancellations, service entry, multiple invoices, FX, freight, discounts, tax không khấu trừ và rounding. Không lấy một công thức đơn giản để thay **posted amount** từ chứng từ nếu điều kiện không phù hợp.

### 6.3. Khi nào dùng từng loại chứng từ?

| Claim cần xác nhận | Chứng từ và báo cáo cần đối chiếu |
|---|---|
| “Hàng đã nhập đủ 80 EA” | PO item/PO history, material document movement/quantity, stock theo plant/SLoc, batch/UoM |
| “GR ghi đúng tồn và GR/IR” | Material document, FI accounting document/reference, Inventory/GRIR G/L, valuation |
| “Supplier invoice đã post đúng” | Supplier invoice, tax code/base, vendor line, GR/IR line, FI accounting document và invoice block status |
| “Bán hàng đã giao và ghi doanh thu” | Sales order, delivery/PGI, billing và accounting posting, customer A/R, revenue/output tax |
| “Lệnh sản xuất đã hoàn tất” | Order statuses, GI/confirmation/GR và CO order costs; không kết luận chỉ từ REL/CNF |
| “Phân bổ CO đúng” | Cycle/trace factor, sender credit, receiver debit, G/L/cost element, residual |
| “Settlement đúng” | Sender object, eligible balance, settlement rule, receiver, FI/CO document, residual |
| “Chuyển kho đã xác nhận” | WM/EWM task/TO status, source/dest/interim stock và IM movement nếu phát sinh |

**Chụp kết quả đối soát, không chỉ chụp dữ liệu thô:** bảng bằng chứng nên có expected, actual, delta, reference và kết luận trên từng assertion. Một test case có thể **đạt quantity nhưng fail G/L**; không gộp thành PASS vì một số đã đúng.

## 7. Ví dụ end-to-end P2P: PO → GR → hóa đơn → FI

### 7.1. Đề bài và dữ liệu cấu hình giả định

Doanh nghiệp giả định **company code VN01**, plant **P01**, storage location **0001**, material **MAT-P2P**, supplier **SUP-100**, mua **100 EA** giá **100.000 VND/EA**, chưa thuế. Test được thực hiện trong kỳ **03/2027**. PO đã được phê duyệt. Mô hình kiểm thử:

- Material sử dụng định giá thống nhất **100.000 VND/EA**; không có chi phí mua bổ sung, price variance, nhập/xuất khác, special stock hoặc quantity reversal.
- GR thông thường vào unrestricted-use stock, tạo posting tồn kho/GRIR; không có yêu cầu QM/WM thay đổi thời điểm ghi giá trị.
- PO-based invoice verification cho phép nhập hóa đơn theo lượng đã nhận hoặc theo PO trong phạm vi giả định; **tax code V1 và 10% VAT đầu vào** là dữ liệu *giả định học tập*, toàn bộ VAT được khấu trừ và post ở invoice.
- Cùng VND, không có ngoại tệ, rounding, withholding tax hay tài khoản tạm khác. Hạch toán theo sơ đồ đơn giản: GR Dr Inventory/Cr GRIR; invoice Dr GRIR/Dr Input VAT/Cr Vendor.

**Dữ liệu cấu hình cần chụp trước khi chạy** là PO document type và trạng thái approval; movement/account determination theo plant/material valuation; PO item category và invoice verification setting; tax code V1; company code/posting period; material/vendor master và UoM. Những thông số này phải được đọc từ **hệ thống test**, không dùng bảng giá trị minh họa dưới đây làm bằng chứng cấu hình thật.

### 7.2. Bước A — Tạo PO

| Kiểm soát | Expected | Evidence bắt buộc |
|---|---|---|
| PO item | MAT-P2P, 100 EA × 100.000 = **10.000.000 VND** net | PO document/item, quantity, unit, net price, supplier |
| Phê duyệt | Trạng thái phù hợp để tiến hành GR | Workflow/release status và lịch sử khi có |
| G/L/FI | **Chưa mặc nhiên ghi tăng tồn/AP/GRIR chỉ vì tạo PO** | Test ghi rõ bước chưa kỳ vọng material/FI posting |

Ví dụ mã trên màn hình SAP GUI có thể dùng **ME21N/ME23N** để tạo/xem PO; app Fiori tương đương tùy tenant. Ghi PO ID thực sự hệ thống trả về, *không dùng một số PO cũ đã tồn tại* vì người khác không thể biết đó là kết quả của test lần này.

### 7.3. Bước B — Post GR 80 EA

Tại bước này nhận **80/100 EA**; nhận thiếu 20 EA so với PO nhưng không có lỗi. Theo các giả định trên:

~~~text
Giá trị PO đầy đủ = 100 × 100.000 = 10.000.000 VND
GR quantity       = 80 EA
GR amount         = 80 × 100.000 = 8.000.000 VND
Open PO quantity  = 100 - 80 = 20 EA
~~~

| Bằng chứng | Kỳ vọng |
|---|---|
| Material document | Được post, có document/year/item, movement type và PO item reference đúng; movement type thường gặp **101** trong ví dụ |
| Stock P01/0001 | Tồn tăng **80 EA** so với snapshot ban đầu theo đúng stock identity |
| FI accounting document | **Dr Inventory 8.000.000 / Cr GR/IR 8.000.000 VND** |
| Message/status | Message thành công với GR ID; PO history thể hiện received quantity **80 EA** |
| Calculation evidence | GR 80 × 100.000 = 8.000.000, FI cân; delta quantity/value = 0 so expected |

**Đừng đánh dấu PASS chỉ dựa trên GR message.** Sau post cần mở material document, stock report đúng SLoc/batch/UoM, rồi xem accounting document để chứng minh **G/L và giá trị**. Nếu nghiệp vụ GR không định giá hoặc tài khoản khác theo cấu hình, expected phải được thiết kế phù hợp trước khi test.

### 7.4. Bước C — Post supplier invoice cho 60 EA

Hóa đơn supplier đến cho **60 EA** với đơn giá như PO. Giả định invoice đủ điều kiện, không vượt tolerance, không bị block và VAT đầu vào tính ở invoice:

~~~text
Invoice net  = 60 × 100.000 = 6.000.000 VND
Input VAT    = 6.000.000 × 10% = 600.000 VND
Invoice gross payable         = 6.600.000 VND
Uninvoiced received quantity  = 80 - 60 = 20 EA
GR/IR remaining credit value  = 8.000.000 - 6.000.000
                             = 2.000.000 VND
~~~

| Bằng chứng | Kỳ vọng |
|---|---|
| Supplier invoice | Document number/year, SUP-100, PO item reference và **60 EA** |
| Invoice tax | Code V1 giả định, base **6.000.000**, VAT **600.000** |
| FI accounting document | **Dr GR/IR 6.000.000; Dr Input VAT 600.000; Cr Vendor 6.600.000 VND** |
| GR/IR line items | Credit từ GR **8.000.000** và debit từ invoice **6.000.000**, còn **credit 2.000.000 VND** |
| Supplier open item | Nếu chưa thanh toán/clearing và không có chứng từ khác: payable **6.600.000 VND** |
| PO history | GR **80 EA**, IR **60 EA**, chưa đối ứng 20 EA đã nhận |

Bút toán invoice cân: tổng Nợ **6.600.000** bằng tổng Có **6.600.000**. **Input VAT 600.000 không phải GR/IR open value**; GR/IR được đối soát theo **giá trị trước thuế**. Ở GUI thường có thể dùng **MIRO** cho invoice và **FB03** để xem FI; transaction thật tùy ứng dụng triển khai.

### 7.5. Bộ đối chiếu 4 lớp để nghiệm thu

| Lớp kiểm chứng | Expected tại sau bước C | Actual phải đọc ở đâu |
|---|---:|---|
| PO ordered/GR/IR quantities | **100 / 80 / 60 EA** | PO item/history và source docs |
| Open PO quantity | **20 EA** | Ordered trừ net received, theo chính sách PO |
| Received but uninvoiced quantity | **20 EA** | PO history + GR/IR matching |
| Inventory increase | **+80 EA; +8.000.000 VND** | Stock + inventory G/L/material docs |
| GR/IR net balance cho giao dịch | **Cr 2.000.000 VND** | FI G/L/item reference, GR/IR report |
| Input VAT tại invoice | **Dr 600.000 VND** | Supplier invoice tax và FI tax line |
| Vendor payable, chưa thanh toán | **Cr 6.600.000 VND** | AP open item và FI journal |

**Hai lượng 20 EA cuối bảng là hai khái niệm khác nhau:** còn **20 EA của PO chưa được GR**, đồng thời **20 EA trong 80 đã GR chưa được invoice**. Hai số chỉ **tình cờ bằng nhau** ở ví dụ này; không được dùng open PO quantity để tính GR/IR.

Nếu test tiếp tục bằng một invoice hợp lệ **20 EA** ở cùng giá và tax code, trước khi có GR thêm:

~~~text
Invoice bổ sung (net) = 20 × 100.000 = 2.000.000 VND
VAT bổ sung            = 200.000 VND
Gross bổ sung          = 2.200.000 VND
GR/IR: credit 8.000.000 - debit 6.000.000 - debit 2.000.000 = 0
Net GR đã nhận         = 80 EA (không đổi)
Open PO chưa nhận      = 20 EA (không đổi)
IR cộng dồn            = 80 EA
~~~

Sau hai invoices, nếu chưa thanh toán và không có chứng từ khác, vendor gross payable cộng dồn **6.600.000 + 2.200.000 = 8.800.000 VND**, input VAT cộng dồn **800.000 VND**. Bằng chứng phải chỉ rõ **document của invoice bổ sung** để tránh nhầm với invoice đầu. GR/IR có thể về 0 trong khi PO vẫn **chưa giao đủ**; đó không phải mâu thuẫn vì hai chỉ tiêu đo hiện tượng khác nhau.

### 7.6. Ví dụ log bằng chứng của lần chạy

| Evidence ID | Nội dung phải thu | Assertion được chứng minh |
|---|---|---|
| CFG-001 | PO type/approval, plant, valuation, invoice verification và tax code baseline | Hệ thống chạy theo quy tắc được phê duyệt |
| DATA-001 | Master MAT-P2P/SUP-100; stock trước; kỳ mở; price/currency | Input không bị nhầm vật tư/ngày/đơn vị |
| EVD-001 | PO header/item và release status, có ID thật | PO 100 EA × 100.000 hợp lệ |
| EVD-002 | GR success message và material document/year/item | GR được xử lý trên server |
| EVD-003 | Stock after GR + FI goods movement accounting document | Tồn +80 EA, Dr/Cr 8 triệu |
| EVD-004 | Invoice message + supplier invoice document/year | Invoice post 60 EA |
| EVD-005 | Invoice tax fields và FI journal | GRIR 6 triệu, VAT 600 nghìn, AP 6,6 triệu |
| REC-001 | Sheet/bảng đối soát 7 assertions ở mục 7.5 | Delta = 0 theo scope |
| SIGN-001 | Người test và người review ký cùng kết quả | Kết luận test có trách nhiệm |

Đối với các evidence từ giao diện, ảnh cần đủ **số chứng từ, trường/giá trị và system context** để tìm lại, nhưng chỉ giới hạn thông tin theo **quyền truy cập**. Khi dùng export, lưu tên report, variant/filters, cut-off và reference đến chứng từ; một file Excel độc lập không có nguồn gốc không đủ làm bằng chứng đáng tin cậy.

## 8. Kịch bản âm và thông báo: chặn, cảnh báo, lỗi tích hợp

### 8.1. Kiểm thử invoice lệch giá theo tolerance

Tiếp tục dùng PO ở mục 7 nhưng **coi đây là một test case độc lập**, không post invoice lệch giá đè lên bộ chứng từ đã kiểm chứng:

- PO net unit price **100.000 VND/EA**.
- Invoice thử **108.000 VND/EA** cho **60 EA**.
- Chênh lệch giá đơn vị: **8.000 VND/EA** = **8%** so với giá PO.
- Chênh tổng net: **60 × 8.000 = 480.000 VND**.
- Giả định nghiệp vụ test matrix quy định **tolerance 5%** và yêu cầu xử lý invoice vượt ngưỡng theo policy. Điều này chỉ là **giả định của test**, không phải giới hạn mặc định SAP.

| Trường hợp cấu hình | Kết quả có thể được thiết kế | Bằng chứng cần thu |
|---|---|---|
| Policy chặn **posting** | Không được post; không có invoice/FI document hợp lệ | Message code/text, input, config threshold, xác minh chưa post |
| Policy cho **post nhưng block payment** | Invoice/FI có thể tồn tại, payment block được áp dụng | Invoice ID, blocking reason/status, AP/FI docs và approval |
| Policy chỉ **warning** theo quy tắc hiện hành | Người có quyền có thể tiếp tục xử lý | Warning, quyết định override, posting/status và audit trail |

Test case phải ghi rõ **trường hợp nào là expected** theo cấu hình/đặc tả đã duyệt. Không suy rằng mọi hệ thống SAP sẽ luôn chặn ở 5%, và không coi **invoice document được tạo** là lỗi nếu yêu cầu thật là **payment block**.

### 8.2. Âm tính khác: không phát sinh bút toán là kết quả đúng

| Test negative | Expected theo quy tắc ví dụ | Evidence quan trọng |
|---|---|---|
| Người không có quyền post FI thử hạch toán | SAP từ chối thao tác theo authorization | User/role context, message, không có document mới |
| Kỳ FI đã đóng, không có quyền mở kỳ | Posting bị chặn theo posting period control | Company, period, date, message và absence of posting |
| Chưa đáp ứng material check với chính sách block release | Production order không sang REL | Order status before/after, availability log, thông báo |
| WT/TO còn thiếu confirmation | Warehouse task vẫn open, stock chưa chuyển theo quy trình một bước | Task/item status, source/dest stock, RF response |
| Missing mandatory field trong invoice | Không thể hoàn tất bước save/post theo validation | Field validation, message ID/text và chứng từ không được tạo |

Không xác minh “absence of posting” chỉ bằng cách nhìn màn hình nhập liệu: phải kiểm tra **object/document list hoặc status ở hệ thống** với bộ lọc và cut-off phù hợp. Một lần timeout có thể khiến server đã post thành công nhưng client chưa nhận message; kiểm tra server trước khi thử lại để tránh **duplicate posting**.

### 8.3. Lỗi bất đồng bộ và thông báo success giả định

Trong quy trình có **EWM, MES, IDoc, API, middleware hoặc job**, một thông báo “request accepted” có thể chỉ chứng minh **yêu cầu đã được nhận vào hàng đợi**. Bằng chứng thực hiện cuối cùng phải gồm:

1. **Correlation ID / message ID** liên kết request đầu vào với job/queue hoặc integration document.
2. **Processing status** (accepted, in process, posted, error, retry/canceled) theo công cụ đã triển khai.
3. **Business document created** nếu nghiệp vụ kỳ vọng có chứng từ.
4. **Reconciliation downstream** khi thông điệp đã hoàn tất, không lấy response API 200/202 làm bằng chứng FI đã post.

Khi có lỗi mạng, không tự resend cùng giao dịch cho đến khi đối chiếu được **idempotency key, server-side document, queue state và retry history**. Mọi lần retry phải ghi lại để phát hiện posting trùng.

## 9. Mở rộng bằng chứng sang SD, PP, tồn kho và CO/FI

Bài tập P2P làm rõ quy tắc chung, nhưng mục tiêu SAP Functional là **đối chiếu nhiều phân hệ**. Mỗi luồng có những cổng kiểm chứng riêng; không đòi tất cả đều sinh bút toán FI ở mọi bước.

### 9.1. Bán hàng: sales order → delivery/PGI → billing → FI

**Tình huống giả định độc lập với P2P**: company VN01 bán **50 EA** thành phẩm giá chưa thuế **200.000 VND/EA**; giao và xuất hóa đơn **45 EA**. Thuế đầu ra giả định **10%**, giá vốn đơn vị theo mô hình test là **100.000 VND/EA**, không có chiết khấu, vận chuyển, hàng trả, tỷ giá hoặc partial valuation.

~~~text
Sales order quantity = 50 EA; ordered net value = 10.000.000 VND
Delivered/PGI       = 45 EA; open order quantity đơn giản = 5 EA
Billed net          = 45 × 200.000 = 9.000.000 VND
Output VAT           = 9.000.000 × 10% = 900.000 VND
Gross A/R            = 9.000.000 + 900.000 = 9.900.000 VND
COGS giả định        = 45 × 100.000 = 4.500.000 VND
~~~

| Bước | Cấu hình/dữ liệu cần giữ | Chứng từ và thông báo | Kết quả đối chiếu |
|---|---|---|---|
| Tạo sales order | Customer/master, material, pricing/tax classification, sales area | SO/item, save status, pricing log | Ordered quantity **50 EA**, giá trị net **10 triệu** |
| Delivery/PGI | Shipping point, plant/SLoc, stock type, item relevance | Delivery/item, PGI message, material document | GI thuần **45 EA**, stock giảm đúng theo scope |
| Accounting từ PGI | Material valuation và account determination | Accounting document khi nghiệp vụ có hạch toán | Dr COGS/Cr Inventory **4,5 triệu** theo giả định |
| Billing | Billing relevance/copy control, pricing date, tax rule | Billing document, tax condition, posting status | Net **9 triệu**, VAT **0,9 triệu**, gross **9,9 triệu** |
| FI AR/revenue | Customer reconciliation account, revenue/output tax G/L | Accounting document, A/R open item | Dr A/R **9,9 triệu**; Cr Revenue **9 triệu**, Cr Output VAT **0,9 triệu** |

**Không ghi PASS “doanh thu 10 triệu đã post” chỉ vì sales order 50 EA đã lưu.** Doanh thu FI trong ví dụ là **9 triệu** từ billing 45 EA; 5 EA chưa giao không tự ghi doanh thu. Trong mô hình ghi nhận doanh thu chuyên biệt, phải dùng chính sách và chứng từ kế toán tương ứng của hệ thống.

### 9.2. Sản xuất: production order → cấp vật tư → xác nhận → nhập thành phẩm

Với production order, bộ evidence phải phân biệt:

- **Configuration/master:** BOM/version, routing, work center, order type, availability check, backflush, automatic goods receipt, posting periods.
- **Document/status:** order ID, CRTD/REL/PCNF/CNF/PDLV/DLV/TECO theo cách vận hành thực tế, reservation, GI/confirmation/GR document IDs.
- **Message:** thông báo material shortage, backflush error, confirmation error, posting error hoặc trạng thái interface.
- **Reconciliation:** required components vs **net GI 261/262**, yield/scrap/confirmation, **net GR 101/102**, actual CO costs và WIP/variance/settlement khi liên quan.

Ví dụ cần GI cho 100 sản phẩm, định mức **2 A + 1 B** mỗi sản phẩm, không có hao hụt. Nếu sản xuất **80 sản phẩm** và chỉ cấp vật tư tương ứng, expected GI là **160 A + 80 B**, GR thành phẩm **80** nếu đã post. Một message confirmation thành công chỉ chứng minh confirmation; **không chứng minh GR đã phát sinh**, trừ khi automatic GR đã được thiết kế và thực sự post.

### 9.3. Chuyển vị trí kho: bin movement và chứng cứ vật lý

Với LE-WM/EWM, dữ liệu cấu hình quyết định **one-step/two-step confirmation** và stock level nào được cập nhật. Nếu task chuyển **30 EA** từ bin A-01 sang B-05, với tồn ban đầu A-01=120 và B-05=15, expected sau **một chuyển bin đơn bước đã xác nhận thành công** là **90 + 45 = 135 EA**.

Nếu màn hình RF chỉ hiển thị **destination B-05** nhưng task còn open và tồn vẫn **120 + 15**, kết quả này **chưa phải xác nhận di chuyển đã post**. Bộ evidence cần warehouse task/TO ID, status, confirmation log, HU/batch và snapshot nguồn/đích/trung gian. Chuyển bin cùng storage location thường không làm thay đổi tổng MM-IM và có thể không phát sinh chứng từ FI mới.

### 9.4. Phân bổ và quyết toán CO

Khi kiểm thử cycle phân bổ chi phí **12.000.000 VND** từ một cost center dịch vụ cho hai receiver theo tỷ lệ 75%/25%, kết quả minh họa:

| Bằng chứng | Expected |
|---|---:|
| Cấu hình cycle | Sender, receivers, period, base/tracing factor và tỷ lệ hợp lệ |
| Run/job status | Test mode được phân biệt với post mode; posted document refs có thật |
| Sender credit | **12.000.000 VND** |
| Receiver 1 debit | **9.000.000 VND** |
| Receiver 2 debit | **3.000.000 VND** |
| Net transfer | **9 + 3 − 12 = 0 triệu VND** |

Không kết luận “chi phí tăng 12 triệu” vì receiver có thêm debit: phải xem **sender credit**, cả G/L/cost elements và net balance. Nếu sau đó có settlement internal order/WBS, thêm **settlement rule, sender eligible costs, receiver, posted settlement document và residual**; phân bổ và settlement là hai bước khác nhau.

## 10. Quản trị evidence package và xử lý defect

### 10.1. Cấu trúc evidence pack khuyến nghị

Ví dụ cấu trúc **mang tính quy ước quản lý**, không phải thư mục bắt buộc của SAP:

~~~text
BPT-P2P-009-01/
  00_test-case-and-requirement.md
  01_environment-and-configuration/
    CFG-001-company-plant-period.png
    CFG-002-po-and-invoice-rules.png
  02_inputs-and-baseline/
    DATA-001-master-and-price-summary.csv
    DATA-002-stock-before.csv
  03_execution/
    EVD-001-PO.png
    EVD-002-GR-message-and-document.png
    EVD-003-stock-and-accounting-reference.png
    EVD-004-IR-message-and-document.png
    EVD-005-FI-lines.png
  04_reconciliation/
    REC-001-expected-vs-actual.csv
  05_review-defects/
    SIGN-001-review-record.md
    DEF-xxx-if-failed.md
~~~

Đây chỉ là **mẫu mô tả** để chuẩn hóa tên và traceability. Người sử dụng lưu vào hệ thống quản lý kiểm thử/tài liệu mà doanh nghiệp cho phép; không mặc định được xuất dữ liệu SAP ra máy cá nhân. Với log hoặc ảnh có thông tin nhạy cảm, áp dụng mã hóa, phân quyền, che dữ liệu, retention và yêu cầu kiểm toán của tổ chức.

### 10.2. Kiểm soát độ tin cậy của bằng chứng

| Tiêu chí | Cần có | Khi nào bằng chứng không đạt |
|---|---|---|
| **Authenticity** | Nguồn hệ thống, ID chứng từ hoặc log xác minh lại được | Ảnh chỉnh sửa số nhưng không có link/ID |
| **Completeness** | Input, expected, actual và document flow đủ để tái hiện | Chỉ chụp trạng thái “Success” |
| **Consistency** | Cùng system/client, company, period, currency/UoM và test run | Ảnh QAS nhưng FI report lấy ở PROD |
| **Timeliness** | Timestamp và version sau transport/fix rõ ràng | Dùng screenshot trước khi sửa làm evidence PASS sau sửa |
| **Traceability** | Có requirement, test case, step, object ID, evidence ID | Các file không liên hệ nhau |
| **Integrity** | Không sửa nội dung gốc; có version/metadata, checksum nếu chính sách yêu cầu | Ghi đè log lỗi bằng ảnh đã hết lỗi |
| **Confidentiality** | Chỉ người có quyền truy cập, dữ liệu nhạy cảm được xử lý | Công khai thông tin nhà cung cấp, tài khoản ngân hàng, nhân sự |
| **Reproducibility** | Điều kiện môi trường và dữ liệu đủ để người khác chạy lại | Thiếu ngày, tax code, trạng thái stock trước chạy |

Số chứng từ có thể hợp lệ nhưng **sai test run** nếu được lấy từ lần chạy trước. Cần liên kết document IDs với **thời điểm thao tác, tester, input đặc trưng và test execution ID**. Một evidence pack tốt không phụ thuộc trí nhớ người thực hiện.

### 10.3. Khi test FAIL: ghi defect thay vì thay expected

| Trường defect | Mô tả nên ghi |
|---|---|
| Defect ID, severity, priority | Mã duy nhất và tác động tới quy trình/kỳ khóa sổ |
| Affected requirement/test | Requirement, test case, version và execution ID |
| Environment/build/transport | Client, release, build/transport ảnh hưởng |
| Reproduction steps | Precondition, test data, thao tác và sequence đủ để lặp lại |
| Expected vs actual | Kết quả kỳ vọng cụ thể, actual cùng quantity/value/status |
| Document/message references | PO/GR/IR/FI ID, message code/text, job/interface error |
| Business impact | Tồn sai, invoice bị block, FI sai tài khoản, số liệu kỳ lệch... |
| Suspected root cause | **Giả thuyết**, chưa coi là kết luận khi chưa kiểm chứng |
| Fix and retest | Change/transport, người sửa, test R2 và các regression cases |
| Closure approval | Người review ký khi có evidence đối soát sau sửa |

Một defect có thể phát sinh ở **master data, configuration, code/integration, data quality, quyền, hoặc quy trình thao tác**. Nhãn lỗi chỉ nên được chốt sau khi có bằng chứng. Nếu lỗi **BLOCKED vì thiếu dữ liệu/môi trường**, không nên chấm FAIL nghiệp vụ ngay; ghi lý do blocked, owner cung cấp điều kiện và thời điểm retest.

### 10.4. Retest và regression phải có lịch sử riêng

~~~mermaid
flowchart LR
    A[R1 FAIL + evidence gốc] --> B[Defect triage và root cause]
    B --> C[Fix / transport / master data correction]
    C --> D[Chụp lại config baseline + reset test data]
    D --> E[R2 retest cùng assertions]
    E --> F{Tất cả đúng?}
    F -->|Không| G[Cập nhật defect + evidence R2]
    G --> B
    F -->|Có| H[Regression các luồng bị ảnh hưởng]
    H --> I[Review và đóng defect]
~~~

Nếu lỗi account determination gây sai FI posting sau GR, retest không chỉ xem **GR message** đã hết lỗi. Phải đối chiếu **Inventory G/L, GR/IR G/L, material document, PO history và các case movement liên quan**. Nếu sửa tax code cho một invoice, regression nên kiểm cả trường hợp đầu vào khấu trừ/không khấu trừ, công ty/kỳ/thuế suất thuộc phạm vi ảnh hưởng.

**Không sửa xóa chứng từ UAT đã post để tái sử dụng số ID.** Dùng chức năng reversal/correction và dữ liệu test mới theo policy; lưu cả **original và reversal references**, hoặc reset qua cơ chế test environment được phê duyệt. Mục tiêu là không tạo **sai lệch tồn và G/L** khi người khác đang dùng chung QAS.

## 11. Bộ ca UAT/SIT tập trung vào bằng chứng

Mỗi case bên dưới cần được triển khai trong môi trường test có **business requirement, expected behavior theo cấu hình được phê duyệt, input dataset, execution ID và reviewer**. Cột evidence là **điều kiện nghiệm thu**, không phải chỉ dẫn dùng một màn hình cố định trên mọi bản SAP.

| ID | Tình huống | Kết quả nghiệp vụ kỳ vọng | Bằng chứng tối thiểu |
|---|---|---|---|
| **EVD-01** | Tạo PO và gửi qua approval | PO đúng item/price, đúng trạng thái duyệt | Config workflow, PO ID/item, status/message/history |
| **EVD-02** | GR một phần 80/100 EA | Tồn và accounting cập nhật theo giá trị GR | Stock before/after, GR ID/year/item, FI Inventory–GRIR, reconciliation |
| **EVD-03** | Supplier invoice 60/80 EA đã GR | Input VAT và GRIR/AP đúng | IV config, invoice ID/year, tax, FI doc, GRIR balance |
| **EVD-04** | Price tolerance vượt ngưỡng test | Block posting, block payment hoặc warning **đúng policy** | Threshold config, delta calculation, message, doc/status hoặc xác minh không post |
| **EVD-05** | Reversal GR hoặc invoice có tham chiếu | Tồn/GRIR/FI net trở lại theo nghiệp vụ đảo được duyệt | Original+reversal docs, stock/G/L before/after |
| **EVD-06** | Hủy hoặc thay đổi PO sau khi có chứng từ | Hệ thống áp dụng đúng control hiện hành | PO history, allowed/blocked status, messages và không tạo sai lệch |
| **EVD-07** | SO → delivery/PGI → billing | Quantity, revenue, tax, COGS theo nguồn chính xác | SO/delivery/billing IDs, material doc, FI A/R/revenue/COGS |
| **EVD-08** | Invoice bán có credit memo/returns | Reversal/credit document và số tiền thuần đúng | Original/credit/billing doc flow, FI tax and revenue lines |
| **EVD-09** | Production order release khi thiếu component | Chặn/cảnh báo theo release policy | Order type config, availability check, message, REL/no REL |
| **EVD-10** | Production GI + confirmation + GR | Thực tế vật tư/FG/CO không double post | BOM/backflush config, order and movement refs, net GI/GR, status/cost |
| **EVD-11** | Chuyển bin trong WM/EWM | Task status, source–dest–interim stock đúng | WT/TO and confirmation logs, bin stock snapshots |
| **EVD-12** | CO allocation 75/25 | Sender 12m credit, receivers 9m/3m debit; net 0 | Cycle/rule, job IDs, postings, sender/receiver comparison |
| **EVD-13** | Settlement internal order/WBS | Eligible cost → receiver đúng rule, residual hợp lệ | Settlement rule, run log, doc, AuC/receiver and sender balance |
| **EVD-14** | FI posting kỳ đã khóa hoặc thiếu quyền | Bị từ chối theo policy; không có document mới | Period/role evidence, error, system status and doc search |
| **EVD-15** | Interface timeout/retry | Không mất hoặc đăng trùng giao dịch | Queue/correlation ID, retry history, downstream docs, reconciliation |
| **EVD-16** | Analytics tile so source lines | KPI phản ánh document scope, time/currency và aggregation | KPI definition/query, filters, journal/material refs, independent calculation |

### 11.1. Pass criteria phải có điều kiện rõ ràng

Một **PASS** chỉ hợp lý khi các assertion bắt buộc đã được chứng minh: cấu hình đúng phạm vi, document IDs có thật hoặc chứng minh không tạo chứng từ khi expected negative, message/status đúng, và **reconciliation trong tolerance được duyệt**.

**FAIL** khi kết quả thực tế trái expected hoặc chứng từ/bút toán sai, kể cả UI có message xanh. **BLOCKED** khi thiếu quyền, test data hoặc môi trường khiến chưa thể thực hiện/đánh giá; không dùng BLOCKED để che lỗi nghiệp vụ đã xác nhận. **NOT RUN** khi chưa thực thi. Với những môi trường có trạng thái khác, sử dụng taxonomy của dự án nhưng định nghĩa phải thống nhất.

Tuyệt đối không lấy **PASS của một test case** làm bằng chứng kết luận **toàn bộ end-to-end scenario PASS** nếu còn bước billing/accounting, interface hoặc close chưa kiểm.

## 12. Bài thực hành: dựng hồ sơ bằng chứng từ một chuỗi chứng từ

### 12.1. Dữ liệu đầu bài

Tại **VN02 / plant P02 / SLoc 0002**, trong một kỳ M giả định, supplier **S-02** cung cấp material **M-02** theo PO **120 EA**, đơn giá chưa thuế **150.000 VND/EA**. Sau approval, warehouse đã GR **90 EA** và AP đã post invoice **70 EA**. Giả định:

- VND là currency duy nhất; không có price variance, freight, discount, forex hoặc hàng trả.
- Kho trước giao dịch không có MAT-02 cùng stock identity; không phát sinh chuyển kho/xuất kho khác.
- Movement GR được định giá đúng theo đơn giá PO; bút toán **Dr Inventory/Cr GRIR**. Invoice có VAT đầu vào giả định **10%**, được khấu trừ và ghi **Dr GRIR/Dr Input VAT/Cr Vendor**.
- PO-based invoice verification, các chứng từ đã post; chưa thanh toán. Không có invoice block hay posting errors.
- Số PO/GR/IR/FI thực tế **chưa được cho**, người học phải nêu bằng chứng cần lấy thay vì tự bịa ID.

Một tester mới gửi câu báo cáo: “PO đã tạo, GR và hóa đơn đều báo Success, nên end-to-end PASS.” Người review yêu cầu chứng minh **config, document flow, message và reconciliation**, đồng thời kiểm tra một **negative case** khác có kỳ FI bị khóa.

**Yêu cầu:**

1. Tính giá trị PO, GR, invoice trước thuế, VAT đầu vào, vendor payable, tồn kho sau GR và số dư GR/IR của riêng chuỗi này.
2. Tính lượng PO **chưa GR** và lượng GR **chưa invoice**; giải thích vì sao không dùng hai lượng đó thay thế nhau.
3. Viết ít nhất **bốn nhóm evidence** kèm khóa chứng từ cần lấy từ QAS; chỉ rõ loại message/status cần ghi.
4. Nêu các dòng FI debit/credit và kết quả phép kiểm tra tài khoản sau khi post invoice.
5. Nếu tester cố post thêm một invoice khi **posting period bị đóng** và requirement yêu cầu **từ chối**, cần bằng chứng gì để PASS negative case?
6. Reviewer có được duyệt PASS chỉ với ba message Success hay không? Nêu ít nhất ba rủi ro nếu không đối chiếu.

<details>
<summary>Đáp án và bảng tự đối chiếu</summary>

**1. Số liệu giao dịch:**

~~~text
PO net total        = 120 × 150.000 = 18.000.000 VND
GR quantity         = 90 EA
GR value            = 90 × 150.000 = 13.500.000 VND
Invoice quantity    = 70 EA
Invoice net         = 70 × 150.000 = 10.500.000 VND
Input VAT giả định  = 10.500.000 × 10% = 1.050.000 VND
Vendor payable      = 10.500.000 + 1.050.000 = 11.550.000 VND
GRIR net credit     = 13.500.000 - 10.500.000 = 3.000.000 VND
Stock after GR      = 90 EA, giá trị 13.500.000 VND theo giả định
~~~

**2. Các lượng còn mở:** PO chưa GR = **120 − 90 = 30 EA**. GR chưa invoice = **90 − 70 = 20 EA**. Hai lượng đo **hai bước khác nhau** của P2P; chỉ lượng nhận đã hóa đơn hóa mới liên quan trực tiếp phần GR/IR chưa đối ứng theo giả định.

**3. Bằng chứng:**

| Nhóm | Tập evidence cần lấy từ hệ thống |
|---|---|
| Cấu hình/dữ liệu | VN02/P02/0002, PO type/approval, movement/account determination, IV setting, tax code và material/supplier/UoM |
| Chứng từ | PO ID/item; GR material document/year/item và PO reference; supplier invoice ID/year; FI accounting document/company/year/lines |
| Message/status | Save/approval/GR/post invoice messages, posting status, timestamp, severity, document IDs xuất hiện |
| Đối chiếu | Stock **90 EA**, Inventory **Dr 13,5m**, GRIR **Cr 3m** net, VAT **Dr 1,05m**, A/P **Cr 11,55m**, các công thức và reference |

**4. Bút toán kỳ vọng:** GR **Dr Inventory 13.500.000 / Cr GRIR 13.500.000**. Invoice **Dr GRIR 10.500.000; Dr Input VAT 1.050.000 / Cr Vendor 11.550.000**. Invoice debit = **11.550.000** và credit = **11.550.000**; GRIR còn credit **3.000.000**. Những thông tin này là expected values; **actual phải đọc từ FI documents**.

**5. Negative case:** ghi rõ company code, posting period, date, quyền user và cấu hình kiểm soát; chụp **input**, error/message ID+text, xác minh **không có FI posting mới** sau lần test bằng object search/report có cut-off; lưu execution ID và người review. Không bịa accounting document ID cho thao tác bị từ chối.

**6. Không được duyệt PASS ngay.** Ít nhất còn rủi ro **hàng được post ở sai SLoc/stock type**, **FI account determination hoặc tax sai**, **invoice không tham chiếu đúng PO item**, **document chỉ ở trạng thái parked/blocked**, hoặc **số tiền bị biến đổi vì giá/thuế/FX**. Chỉ kết luận khi đủ evidence và các assertions đạt theo spec.

</details>

### 12.2. Kiểm tra độ đầy đủ bằng bảng assertion

Người học có thể điền kết quả thực tế sau khi chạy trên môi trường SAP thử nghiệm:

| Assertion ID | Expected | Actual từ SAP | Delta | Evidence ID | PASS/FAIL |
|---|---|---|---|---|---|
| AS-01 | PO 120 EA, net 18.000.000 VND | [chưa có] | [chưa có] | PO doc/item | [chưa đánh giá] |
| AS-02 | GR 90 EA, stock +90 EA | [chưa có] | [chưa có] | Material doc/stock report | [chưa đánh giá] |
| AS-03 | Inventory Dr/GRIR Cr 13.500.000 | [chưa có] | [chưa có] | GR FI doc | [chưa đánh giá] |
| AS-04 | Invoice net 10.500.000; VAT 1.050.000 | [chưa có] | [chưa có] | Supplier invoice/tax | [chưa đánh giá] |
| AS-05 | FI Dr GRIR 10.500.000, VAT 1.050.000; Cr AP 11.550.000 | [chưa có] | [chưa có] | Invoice FI doc | [chưa đánh giá] |
| AS-06 | GRIR credit residual 3.000.000 | [chưa có] | [chưa có] | G/L/PO history | [chưa đánh giá] |
| AS-07 | Open PO 30 EA; received-uninvoiced 20 EA | [chưa có] | [chưa có] | PO history | [chưa đánh giá] |

**Bảng này không được tự động ghi PASS trước khi có actual evidence.** Đây là bài thực hành thiết kế kiểm thử, không phải chứng nhận một hệ thống cụ thể đã hoạt động đúng.

## 13. Checklist bàn giao bằng chứng kiểm thử SAP Functional

- [ ] Test case gắn **requirement, scenario, execution ID, system/client, build/transport, tester và reviewer**.
- [ ] **Expected result** được chốt trước test, có nguồn từ yêu cầu nghiệp vụ được duyệt.
- [ ] Dữ liệu master, cấu hình và chứng từ được **phân loại đúng**; thông số quan trọng có organization key và ngày hiệu lực.
- [ ] Có **test data snapshot** gồm company code, plant/SLoc, material/BP, quantity, price, tax, UoM, currency và posting period khi liên quan.
- [ ] Đã ghi **số chứng từ thực** với đủ ID, fiscal year, company/item và tham chiếu; không điền chứng từ giả vào evidence của ca negative.
- [ ] Thông báo có **text, severity, code khi có, timestamp, user/action và trạng thái thực tế**.
- [ ] Positive case kiểm **document posted** và hậu quả MM/SD/PP/FI/CO; negative case kiểm **không phát sinh posting ngoài ý muốn**.
- [ ] Có bảng đối soát **expected, actual, delta, currency/UoM, thời điểm, document reference** cho từng assertion.
- [ ] Đã kiểm tra **reversals, partial posting, stock category, price variance, tax, rounding, exchange rate và account assignment** nếu ảnh hưởng.
- [ ] Các luồng có tích hợp kiểm **server commit, queue/message, correlation ID và trạng thái downstream**, không chỉ dựa vào UI/HTTP success.
- [ ] Reviewer có thể **đi từ requirement → config → input → documents → messages → FI/CO reconciliation** mà không cần hỏi lại tester.
- [ ] FAIL có **defect ID, reproduction, root-cause evidence, fix reference, retest và regression**; BLOCKED có lý do và owner.
- [ ] Bằng chứng giữ đúng **quyền truy cập, bảo mật, nguyên vẹn, phiên bản và retention** của tổ chức.
- [ ] Kết luận PASS/FAIL chỉ được ký khi mọi assertion trọng yếu có chứng cứ và chênh lệch nằm trong tolerance được phê duyệt.

**Kết luận:** Bằng chứng kiểm thử SAP không đơn thuần là ảnh màn hình thành công. Một hồ sơ đạt chất lượng phải giải thích được **vì sao quy tắc cấu hình tạo ra hành vi đó, giao dịch đã sinh chứng từ nào, hệ thống đã thông báo và ghi nhận trạng thái gì, và số lượng–giá trị–bút toán có đối chiếu được với nguồn hay không**. Khi bốn nhóm bằng chứng liên kết chặt chẽ, đội SAP Functional có thể xác nhận chính xác kết quả, phát hiện sai lệch liên phân hệ và bàn giao cho người kiểm toán hoặc chủ quy trình một cách rõ ràng.
