# Đo khả năng truy xuất từ chứng từ nguồn đến báo cáo

> **Chương:** Kiểm thử nghiệp vụ  
> **Module:** SAP_FUNCTIONAL — Cấu hình và kiểm chứng quy trình nghiệp vụ trên SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch.  
> **Bối cảnh:** Kiểm thử nghiệp vụ liên phân hệ trên SAP S/4HANA và lớp báo cáo liên quan. Tên màn hình, app, kỹ thuật lưu trữ và luồng posting có thể khác theo edition, release và thiết kế doanh nghiệp. Mọi số chứng từ, công ty, tài khoản và số liệu trong bài là **giả lập cho học tập**.

## 1. Mục tiêu: đo được sự truy vết, không chỉ kể được quy trình

Sau bài học, người học có thể:

1. Định nghĩa **traceability/lineage** từ chứng từ nguồn → chứng từ logistics hoặc subledger → bút toán FI/CO → dòng/khoản mục báo cáo, đồng thời kiểm tra chiều ngược từ báo cáo về chứng từ gốc.
2. Tách **truy được liên kết** khỏi **số tiền đúng**, **kỳ đúng**, **thời điểm dữ liệu cập nhật** và **có đủ bằng chứng kiểm toán**.
3. Thiết kế bộ dữ liệu kiểm thử, mẫu số đo, tiêu chí loại trừ hợp lệ và **chỉ số định lượng**: coverage, accuracy, timeliness, reverse trace và evidence completeness.
4. Thực hiện đối chiếu SAP MM–FI, SD–FI, PP–FI/CO, FI-AA, ngoại tệ và Group Reporting, có xử lý quan hệ **một–nhiều/nhiều–một**, reversal, phân bổ và loại trừ nội bộ.
5. Phân tích một ca thực hành **procure-to-pay (P2P)** kết hợp **order-to-cash (O2C)**, tính được kỳ vọng sổ cái/báo cáo, nhận diện lỗi truy vết và quyết định GO/NO-GO.

**Câu hỏi nghiệm thu cốt lõi:** Với một dòng báo cáo có số tiền X ở kỳ T, người kiểm thử có thể chứng minh **X hình thành từ tập chứng từ hợp lệ nào, theo quy tắc gì, được hạch toán vào sổ và thời điểm nào, và có thể lần ngược từng đường dẫn không**?

### 1.1. Traceability không đồng nghĩa chứng từ có cùng số tiền

Trong SAP, một đơn mua **20 triệu VND** có thể dẫn đến goods receipt 20 triệu, supplier invoice **22 triệu gồm thuế**, các dòng inventory/GR-IR/AP/VAT khác nhau, và báo cáo tồn kho mang giá trị còn lại sau khi xuất bán. Do đó không kiểm tra **PO amount = inventory ending balance = vendor invoice gross** như một điều kiện chung. Phải xác định **business meaning** của từng số.

Tương tự, một doanh thu trên báo cáo nhóm có thể đến từ nhiều billing documents, được chuyển đổi ngoại tệ rồi loại trừ nội bộ. Truy vết đúng là **chứng minh đường tạo và biến đổi số liệu**, không ép mỗi dòng tổng hợp thành đúng một FI document.

## 2. Phạm vi các loại truy vết trong SAP

### 2.1. Hai chiều kiểm chứng

- **Forward trace (xuôi):** Lấy một chứng từ nguồn, đi theo các đối tượng phát sinh đến **journal entry**, báo cáo và số đã được xuất bản. Trả lời: “Chứng từ này đã được ghi nhận ở đâu, bao nhiêu và khi nào?”
- **Backward trace (ngược):** Bắt đầu từ số/cell báo cáo, lọc drilldown đến **FS item/G/L/CO object**, journal lines và chứng từ nghiệp vụ. Trả lời: “Số này lấy từ những sự kiện nào?”
- **Reconciliation:** Đối chiếu tổng của một tập chứng từ với số báo cáo theo **cùng population, kỳ, currency, ledger, trạng thái và công thức**. Đây là một loại kiểm soát bổ sung, không thay được bằng việc chỉ mở được màn hình chứng từ.

| Luồng | Nguồn nghiệp vụ | Điểm ghi giá trị | Báo cáo/đầu ra kiểm tra |
|---|---|---|---|
| **P2P** | Purchase order, goods receipt, supplier invoice, payment | Goods movement/invoice/payment journals theo thiết kế | Tồn kho, GR/IR, AP, VAT đầu vào, ngân hàng |
| **O2C** | Sales order, outbound delivery, PGI, billing, incoming payment | PGI và billing/accounting release; clearing khi thu tiền | Inventory, COGS, revenue, AR, VAT đầu ra, cash |
| **Production** | Planned/production order, GI, confirmation, GR | Material movements, activity postings, settlement | Inventory/WIP, production order actuals, variance, CO |
| **Fixed asset** | PO/asset, GR/IR, acquisition, depreciation | FI-AA integrated posting, depreciation/settlement | Asset APC, accumulated depreciation, expense theo cost center |
| **Group Reporting** | FI journal/ACDOCA hoặc nguồn ngoài, release/upload, adjustments | Consolidation journal ACDOCU, group postings/eliminations | FS item, group-level balances, consolidation reports |
| **Analytics ngoài SAP** | Data extract/CDS/OData, ETL, semantic layer | Dataset/cube/report snapshot | Dashboard, BW/SAC hoặc kho báo cáo doanh nghiệp |

**Quan trọng:** PO, sales order và planned order là **chứng từ cam kết/kế hoạch**, không mặc định tạo bút toán kế toán. Chỉ đòi **FI posting** khi sự kiện nghiệp vụ và cấu hình thực sự yêu cầu. Nếu không có FI document vì order chưa thực hiện, đó có thể là **đúng thiết kế**, không phải lỗi mất dấu.

### 2.2. Ranh giới dữ liệu nguồn và báo cáo

Đối với SAP S/4HANA, **Universal Journal (ACDOCA)** là nguồn dòng bút toán FI/CO trọng yếu. Báo cáo có thể đọc qua ứng dụng hoặc CDS analytical views đã định nghĩa sẵn; dòng báo cáo thường là kết quả **lọc, tổng hợp, ánh xạ hoặc chuyển đổi** từ nhiều journal lines. Những đối tượng logistics/material có khóa và chứng từ riêng; không nhầm **material document** với **journal entry**.

Đối với hợp nhất, dữ liệu từ ACDOCA có thể được **release sang ACDOCU**, bổ sung uploaded data, FX translation, adjustments và eliminations. Một khoản đã bị elimination ở group report có thể vẫn tồn tại hoàn toàn hợp lệ trong báo cáo pháp nhân. Phải đo đường trace **từ posted accounting → consolidation transformations → group report**, không báo lỗi vì hai cấp báo cáo vốn có số khác nhau.

## 3. Khóa liên kết và định nghĩa “một đường trace”

### 3.1. Không dùng số document đơn lẻ

Số FI document có thể chỉ duy nhất theo **company code + fiscal year + document number** trong phạm vi ứng dụng; journal entry line còn cần **line item**, ledger khi liên quan, và các đặc tính định danh khác. Một PO number có nhiều items; một material document có nhiều dòng; một invoice có thể tham chiếu nhiều GR/PO lines.

**Đơn vị kiểm chứng khuyến nghị** là một **trace assertion**: một sự kiện/chứng từ nguồn xác định cùng **report measure mục tiêu và các điều kiện lọc**. Một nghiệp vụ có thể tạo **nhiều assertions** (ví dụ VAT và AP là hai tác động khác nhau); không nhầm số assertions với số giao dịch.

| Lớp | Bộ khóa tối thiểu thường cần | Giới hạn/cạm bẫy |
|---|---|---|
| PO/PR | Purchasing document + item + company/plant liên quan | Một PO item có nhiều GR/IR và nhiều account assignments |
| Material document | Material document + year + item; movement type, plant, stock type, batch nếu dùng | Một GR/PGI có thể tạo nhiều dòng/tài khoản; reversal phải được xét |
| Supplier invoice | Supplier invoice/document key + fiscal year + item + PO/GR reference | Net, tax, gross không bằng cùng một số; invoice có thể blocked/parked |
| Sales order/delivery | Sales document + item; delivery + item; reference chain | Một SO item có partial deliveries và nhiều billing documents |
| Billing | Billing document + item + status + FI accounting reference | Billing không released to accounting thì chưa thể yêu cầu FI revenue |
| FI/CO journal | Company code + fiscal year + journal entry + line, G/L, debit/credit, ledger, currency | Dùng document reference/provenance được hỗ trợ; không ghép chỉ theo số tiền |
| Cost object | Cost center/order/WBS/asset + thời gian hiệu lực + settlement/posting reference | Một khoản có thể được phân bổ/settle nhiều bên, không bảo toàn một-một |
| Group report | Consolidation unit + group + version + period + FS item + posting level + currency | Có FX, adjustments/elimination và changed ownership |
| Analytical report | Report/dataset ID + filter set + measure + snapshot/refresh timestamp | Cùng báo cáo nhưng filter hoặc refresh khác có thể ra kết quả khác |

**Không đoán đường liên kết bằng cách ghép thủ công amount hoặc text field.** Phải dựa vào document flow, reference object, accounting document, clearing document, posting relationship, document lineage hoặc mapping/data model được hệ thống hỗ trợ. Kỹ thuật gắn source reference qua trường chứng từ FI có thể khác nhau theo nghiệp vụ và release; kiểm tra **nguồn tham chiếu thực tế** trong hệ thống thay vì giả định mọi quy trình đều ghi chung một trường.

### 3.2. Trường dữ liệu cần đối chiếu tại mỗi bước

| Trường | Vì sao cần? | Ví dụ lỗi nếu bỏ qua |
|---|---|---|
| **Company code / legal entity** | Xác định sổ và pháp nhân đúng | Truy sang FI document của công ty khác cùng số chứng từ |
| **Fiscal year / posting period** | Tách kỳ nghiệp vụ và kỳ ghi sổ | So GR tháng 11 với invoice tháng 12 như cùng kỳ |
| **Posting date / document date** | Phân biệt cut-off kế toán và ngày phát hành/nghiệp vụ | Báo cáo cuối kỳ khác dù chứng từ đã tồn tại |
| **Ledger / accounting principle** | Xác định basis ghi nhận và điều chỉnh | So 0L với extension ledger/GAAP khác |
| **Document status / reversal link** | Chỉ lấy posted/active theo rule | Đếm cả original và reversed document |
| **G/L/FS item/report mapping** | Chuyển tài khoản vào dòng báo cáo đúng | Giá trị có mặt nhưng ở sai FS item |
| **Profit center / cost center / WBS / asset** | Theo dõi trách nhiệm và tiêu chí phân đoạn | Tổng toàn công ty đúng nhưng báo cáo cost center sai |
| **Material/quantity/UoM/batch** | Đối chiếu hàng hóa vật chất | Giá trị đúng nhưng số lượng hoặc batch sai |
| **Transaction/document/company/group currency** | Kiểm tra đơn vị tiền và tỷ giá | Nhân nhầm tỷ giá hoặc gộp USD với VND |
| **Debit/credit sign** | Giữ đúng bản chất số dư và kết quả | Doanh thu hiển thị dương nhưng journal credit bị hiểu âm hai lần |
| **Tax base/tax amount** | Phân biệt giá chưa thuế với công nợ gross | Tưởng thiếu 10% do so inventory với invoice gross |
| **Report filters/refresh date** | Đảm bảo so cùng population và snapshot | Nguồn vừa post nhưng dashboard chưa refresh |

### 3.3. Quan hệ một–nhiều và nhiều–một

- **Một PO item → nhiều GR và invoice**: đối chiếu theo **lượng và giá trị tích lũy**, giữ từng reference; không coi một GR partial là lỗi.
- **Một delivery → nhiều movement/FI lines**: giá trị có thể chia theo batch/valuation/account determination; phải cộng theo đúng scope.
- **Nhiều FI journals → một dòng báo cáo**: cần truy qua **drilldown/query lineage và aggregation rule**. Giá trị tổng trùng không chứng minh chứng từ nguồn đều được bao phủ.
- **Một FI journal → nhiều analytics measures**: inventory, tax, AP, cost center có thể lên các báo cáo khác nhau; test assertion là theo measure.
- **Một source journal → group report có biến đổi**: dịch tỷ giá, reclass, IC elimination và consolidation adjustment là các **transformation nodes** cần bằng chứng riêng.

## 4. Kiến trúc kiểm thử trace 5 chặng

~~~mermaid
flowchart LR
    A["Chứng từ nguồn<br/>PO/SO/Production/Asset"] --> B["Sự kiện thực thi<br/>GR/PGI/Invoice/Confirmation"]
    B --> C["Journal/subledger<br/>FI/CO, ACDOCA"]
    C --> D["Transformation<br/>Mapping, CDS, ETL, ACDOCU"]
    D --> E["Dòng báo cáo<br/>Kỳ, ledger, currency, filters"]
    E --> F["Snapshot phát hành<br/>Version + người duyệt"]
    F -. "Trace ngược" .-> E
    E -. "Drilldown" .-> D
    D -. "Chứng từ gốc" .-> C
~~~

**Chặng 1 — Source:** Xác định business event, document ID, type, item, effective status, quantity/amount và trách nhiệm. Ví dụ một sales order đã lưu nhưng **chưa PGI/chưa billing** là cam kết; kỳ vọng trace tới revenue báo cáo lúc này là **N/A/not yet posting**, không phải giá trị bằng 0 với lỗi thiếu chứng từ.

**Chặng 2 — Execution:** Kiểm tra logistics/process documents phát sinh (GR, PGI, service entry, confirmation, receipt). Nêu quan hệ document flow hoặc reference; ghi rõ movement type và reversal/partial quantity.

**Chặng 3 — Accounting:** Tìm đúng FI/CO posting, ledger, account, amount, debit/credit, tax, currency, posting date. Phải chứng minh **đủ các dòng quan trọng**, không chỉ mở được một journal entry.

**Chặng 4 — Mapping/aggregation:** Chứng minh journal lines được lựa chọn vào report measure theo **chart of accounts/FS item, hierarchy, data extraction, filters, sign, ledger, data load, FX**. Nếu qua kho báo cáo, lưu batch/run ID và mapping version.

**Chặng 5 — Report/publication:** Mở **đúng report line/cell** và lưu filters, snapshot/refresh timestamp, drilldown reference, total calculation, version và sign-off. Report được export trước latest posting không cùng population với journal mới.

### Tối thiểu bốn phép kiểm độc lập

1. **Identity:** các khóa đối tượng và tham chiếu đi đúng chứng từ (không có link giả theo amount).
2. **Completeness:** mọi sự kiện đủ điều kiện phải được phản ánh, không mất/double count/reversed sai.
3. **Financial correctness:** số lượng, tax base, sign, G/L, value, currency và posting period đúng.
4. **Report reproducibility:** tái tạo được cùng result với **cùng filter, refresh, cut-off, hierarchy và transformation rules**.

## 5. Đo lường định lượng và định nghĩa mẫu số

### 5.1. Định nghĩa population trước khi chạy

Tập **eligible trace assertions** là các trường hợp đã đạt điều kiện phát sinh kết quả mục tiêu và nằm trong scope UAT tại thời điểm snapshot. Ví dụ:

- **Included:** PGI đã post và mục tiêu là COGS kỳ đó; supplier invoice đã post và mục tiêu là AP/tax; FI adjustment trong phạm vi report.
- **Excluded có lý do:** sales order chưa billing khi mục tiêu là revenue thực ghi nhận; planned order chưa tạo FI; chứng từ ở công ty khác ngoài scope, hoặc dữ liệu chưa đến cut-off được duyệt.
- **Không được tự loại trừ:** journal đã posted nhưng mất do mapping, stale ETL ngoài SLA, FI journal ở sai ledger, reversal bị xử lý sai.

Mẫu số phải được **đóng băng có danh sách ID**, kèm rule, người phê duyệt và snapshot. Nếu kiểm thử theo mẫu, kết quả là **tỷ lệ của mẫu**, không được nói đó là coverage toàn hệ thống.

### 5.2. Công thức các KPI

Đặt:

- **N** = số assertions đủ điều kiện trong mẫu.
- **C** = số assertions có đường trace nguồn → báo cáo **đầy đủ và xác thực về khóa**.
- **A** = trong số C, số assertions mà **số liệu/phân loại/kỳ/currency phù hợp expected**.
- **T** = trong số A, số assertions **đã đúng dữ liệu và xuất hiện trong báo cáo trong SLA cập nhật**; vì vậy T không vượt A.
- **R** = trong số C, số assertions đi **ngược** được từ report line đến source.
- **E** = trong số C, số assertions lưu **đủ bộ bằng chứng** theo test plan.

~~~text
Trace coverage (%)            = C / N * 100
Value accuracy among traced   = A / C * 100
End-to-end correct (%)        = A / N * 100
Timeliness against eligible   = T / N * 100
Reverse trace coverage (%)    = R / N * 100
Evidence completeness (%)     = E / N * 100
~~~

**Tại sao cần cả A/C và A/N?** Có thể truy được 8/10 trường hợp, cả 8 trường hợp đúng giá trị ⇒ **accuracy among traced = 100%** nhưng **end-to-end correct chỉ 80%**, vì 2 giao dịch không tìm ra đường trace. Một chỉ số “accuracy 100%” có thể che mất lỗ hổng coverage. Nếu C = 0, **A/C không xác định (N/A)**, không đặt mặc định 0% hay 100%. Đừng gán “PASS” cho KPI chỉ vì phân số không tính được.

**SLA** phải định nghĩa theo loại báo cáo: real-time journal display, nightly ETL, báo cáo closing batch hoặc consolidated group snapshot **có độ trễ hợp lệ khác nhau**. Đo **thời gian từ posted/released event cuối đủ điều kiện đến lần report refresh thể hiện chính xác**, tránh lấy thời gian tạo sales order làm mốc cho báo cáo doanh thu.

### 5.3. Bộ số liệu KPI giả lập có thể tính lại

Lấy **20 trace assertions đủ điều kiện**, phân tầng theo nghiệp vụ. Mỗi dòng bên dưới là số lượng assertions, không phải số tiền; trong từng nhóm, **A, T, R, E không vượt C**.

| Phân tầng | N eligible | C trace đủ | A đúng giá trị | T trong SLA | R truy ngược | E đủ evidence |
|---|---:|---:|---:|---:|---:|---:|
| P2P | 4 | 4 | 4 | 4 | 4 | 3 |
| O2C | 4 | 4 | 4 | 3 | 3 | 3 |
| PP/CO production | 3 | 2 | 2 | 2 | 1 | 2 |
| FI-AA/asset | 3 | 2 | 2 | 2 | 1 | 2 |
| Reversal/credit | 2 | 1 | 1 | 1 | 1 | 1 |
| Ngoại tệ/FX | 2 | 2 | 1 | 1 | 1 | 1 |
| Intercompany/reporting | 2 | 1 | 1 | 1 | 1 | 1 |
| **Tổng** | **20** | **16** | **15** | **14** | **12** | **13** |

Tính độc lập:

- **Coverage:** 16/20 = **80%**.
- **Accuracy among traced:** 15/16 = **93,75%**.
- **End-to-end correct:** 15/20 = **75%**.
- **SLA:** 14/20 = **70%**.
- **Truy ngược:** 12/20 = **60%**.
- **Evidence completeness:** 13/20 = **65%**.

Kết quả thể hiện hệ thống **còn thiếu 4 assertions không truy đủ**, **1 assertion có đường liên kết nhưng sai dữ liệu** (ở nhóm FX), và **1 assertion đã đúng dữ liệu nhưng trễ SLA** (15 − 14). Trong 16 assertions truy đủ, có 2 chưa đạt điều kiện **vừa đúng dữ liệu vừa kịp thời** (16 − 14), nhưng không được gọi cả hai là “trễ”: một case sai giá trị. Không cộng trừ tổng các nhóm lỗi này như những đối tượng độc lập: một assertion có thể vừa chậm vừa thiếu evidence hoặc không truy ngược được.

## 6. Ca tính toán P2P → O2C: chứng từ nguồn không bằng report total

### 6.1. Giả định của hai luồng liên kết

Doanh nghiệp giả lập **company code C100**, **plant P100**, fiscal year **2026**, kỳ **11**, ledger **0L**, currency **VND**. Chỉ có một vật tư **MAT-100**, không có tồn đầu kỳ, không có chi phí phụ, price variance, giá ngoại tệ hoặc giao dịch khác. Hàng tồn được định giá đúng **200.000 VND/EA** xuyên các bước của ví dụ. Thuế GTGT đầu vào và đầu ra đều **giả định 10%** và hạch toán **tách riêng, đủ điều kiện theo quy định của ca học tập**; không suy ra thuế suất này cho mọi sản phẩm thực tế.

**P2P:** Mua 100 EA với giá mua chưa thuế **200.000 VND/EA**; nhận đủ, nhận hóa đơn và thanh toán hết ngay trong kỳ.

**O2C:** Bán 60 EA cho khách hàng ngoài tập đoàn với đơn giá chưa thuế **350.000 VND/EA**; giao đủ, PGI, billing và thu tiền hết ngay trong kỳ.

Mục tiêu báo cáo mẫu: **Inventory balance**, **Revenue**, **COGS**, **AR**, **AP**, **GR/IR** tại cuối kỳ; đồng thời xem VAT đầu vào/đầu ra riêng theo đúng chính sách. Các biến động tiền mặt được nêu để minh họa luồng nhưng không xây toàn bộ báo cáo tài chính từ chỉ một giao dịch.

### 6.2. Bộ số chứng từ giả lập để thực hành

| Sự kiện | Chứng từ mẫu | Reference/khóa chính |
|---|---|---|
| PO mua nguyên vật liệu | **4500001001**, item 10 | Supplier S-100, MAT-100, C100/P100 |
| Goods receipt mua hàng | **5000001001/2026**, item 1 | PO 4500001001/10; movement **101** |
| Journal tại GR | **1900001001/2026/C100** | Giá trị inventory/GR-IR |
| Supplier invoice | **5100002001/2026** | PO 4500001001/10, GR nếu GR-based IV |
| Journal tại invoice | **1900001002/2026/C100** | GR/IR, input VAT, supplier AP |
| Payment supplier | **1900001003/2026/C100** | Clearing AP của supplier S-100 |
| Sales order | **1000002001**, item 10 | Customer CUST-100, MAT-100 |
| Outbound delivery | **8000003001**, item 10 | SO 1000002001/10 |
| PGI material document | **5000001002/2026**, item 1 | Delivery 8000003001; movement **601** |
| Journal tại PGI | **1900002001/2026/C100** | Inventory credit, COGS debit |
| Billing document | **9000004001**, item 10 | Delivery 8000003001/10 |
| Journal tại billing | **1900002002/2026/C100** | AR, revenue, output VAT |
| Incoming payment | **1900002003/2026/C100** | Clearing AR của customer CUST-100 |

Các số trên **không có thật trong SAP**; đây là dữ liệu để người học biết cần lưu khóa **company code + year + document + item**, không phải kỳ vọng hệ thống nào cũng cấp chính xác số này.

### 6.3. Chứng từ và bút toán P2P kỳ vọng

| Bước | Phép tính | Tác động kế toán giả lập (Nợ/Có) |
|---|---|---|
| Tạo PO | 100 × 200.000 = **20.000.000** | **Chưa** ghi inventory/AP chỉ vì tạo PO |
| GR 100 EA | Giá trị GR **20.000.000** | Nợ **Inventory 20.000.000** / Có **GR/IR 20.000.000** |
| Supplier invoice | Net **20.000.000**, input VAT **2.000.000**, gross **22.000.000** | Nợ **GR/IR 20.000.000**, Nợ **Input VAT 2.000.000** / Có **AP 22.000.000** |
| Thanh toán | **22.000.000** | Nợ **AP 22.000.000** / Có **Bank 22.000.000** |

Sau bước thanh toán đầy đủ:

- **GR/IR của giao dịch = 0**, vì 20 triệu Có tại GR đối ứng 20 triệu Nợ tại invoice.
- **AP của giao dịch = 0**, vì 22 triệu Có tại invoice đã được clearing bởi 22 triệu Nợ payment.
- Inventory trước xuất bán **20 triệu VND**, trong khi **giá trị hóa đơn nhà cung cấp 22 triệu** gồm thuế đầu vào. Không được coi chênh 2 triệu là thất thoát inventory.

### 6.4. Chứng từ và bút toán O2C kỳ vọng

| Bước | Phép tính | Tác động kế toán giả lập (Nợ/Có) |
|---|---|---|
| Tạo SO | 60 × 350.000 = **21.000.000** chưa VAT | **Chưa** ghi revenue/AR chỉ vì tạo SO |
| PGI 60 EA | 60 × cost 200.000 = **12.000.000** | Nợ **COGS 12.000.000** / Có **Inventory 12.000.000** |
| Billing được hạch toán | Net **21.000.000**, output VAT **2.100.000**, gross **23.100.000** | Nợ **AR 23.100.000** / Có **Revenue 21.000.000**, Có **Output VAT 2.100.000** |
| Thu tiền khách hàng | **23.100.000** | Nợ **Bank 23.100.000** / Có **AR 23.100.000** |

Sau bước thu tiền đầy đủ:

- **AR của giao dịch = 0** nhưng **doanh thu 21 triệu** vẫn xuất hiện trên P&L; clearing công nợ không xóa doanh thu.
- **COGS 12 triệu** phát sinh tại PGI theo quy trình giả định, không phải bằng giá bán hay giá invoice.
- **VAT đầu ra 2,1 triệu** được tách khỏi revenue; không lấy **23,1 triệu** làm net sales nếu report chỉ tiêu doanh thu thuần chưa VAT.

### 6.5. Đối chiếu báo cáo theo cùng ledger/kỳ

| Chỉ tiêu báo cáo 0L, C100, 11/2026 | Phép tính | Expected cuối kỳ (VND) |
|---|---|---:|
| **Ending inventory MAT-100** | (100 − 60) × 200.000 | **8.000.000** |
| **Revenue từ O2C** | 60 × 350.000 | **21.000.000** |
| **COGS từ PGI** | 60 × 200.000 | **12.000.000** |
| **Gross margin trước chi phí khác** | 21.000.000 − 12.000.000 | **9.000.000** |
| **Supplier AP open** | 22.000.000 − 22.000.000 | **0** |
| **Customer AR open** | 23.100.000 − 23.100.000 | **0** |
| **GR/IR open cho PO item** | 20.000.000 − 20.000.000 | **0** |
| **Input VAT** | 20.000.000 × 10% | **2.000.000** |
| **Output VAT** | 21.000.000 × 10% | **2.100.000** |
| **Thuần biến động bank do hai khoản thu/chi** | 23.100.000 − 22.000.000 | **+1.100.000** |

**Cảnh báo:** Thuần bank **+1,1 triệu** không bằng gross margin **9 triệu**, vì một phần hàng còn trong tồn kho và dòng tiền chứa VAT. Không tự dùng hai số này đối chiếu trực tiếp. VAT input/output chỉ được bù trừ hoặc kê khai theo quy định và quy trình thuế thực tế; bảng cố ý giữ riêng hai khoản.

**Số tổng bảng này là expected trong một tập dữ liệu cô lập.** Khi kiểm tra hệ thống thật có giao dịch khác, sử dụng **document-specific contribution** hoặc tài khoản/tập hợp được lọc đúng kỳ và scope; không mong đợi toàn bộ Balance Sheet của C100 chỉ còn 8 triệu inventory.

### 6.6. Các đường trace bắt buộc

| Assertion cần đo | Đi xuôi | Đi ngược |
|---|---|---|
| **Inventory +20 triệu tại GR** | PO 4500001001/10 → GR 5000001001 → FI 1900001001 → Inventory ledger measure | Inventory line item → FI 1900001001 → material GR → PO item |
| **Inventory −12 triệu và COGS +12 triệu tại PGI** | SO → delivery 8000003001 → PGI 5000001002 → FI 1900002001 → Inventory/COGS | COGS report 12 triệu → journal → PGI → delivery → SO |
| **Revenue 21 triệu tại billing** | SO → delivery → billing 9000004001 → FI 1900002002 → Revenue measure | Revenue drilldown → FI line → billing → SO/delivery |
| **AP 22 triệu được cleared** | Supplier invoice → FI 1900001002 → payment 1900001003 → AP cleared items | AP line item/clearing → invoice → PO/GR |
| **AR 23,1 triệu được cleared** | Billing → FI 1900002002 → incoming payment 1900002003 → AR cleared | AR line item/clearing → billing → delivery/SO |
| **Ending inventory 8 triệu** | GR +20 triệu và PGI −12 triệu → group theo material/company/period → inventory balance 8 triệu | Balance 8 triệu → opening 0 + receipt 20 − issue 12 → hai movement documents |

**Một report cell “Ending inventory 8 triệu” không trỏ về duy nhất một material document.** Cần tính **opening + sum(receipts) − sum(issues) ± adjustments** theo kỳ/valuation và chứng minh cả hai movement trong scope. Nếu đã có nhiều batch, stock type, valuation area hoặc material ledger period-end postings, cần điều chỉnh công thức theo kế toán thực tế.

## 7. Thiết kế bộ bằng chứng kiểm thử

Mỗi trace assertion nên có một **Trace ID** duy nhất và bộ trường dùng lại ở tất cả bước. Ví dụ:

| Trace ID | Source reference | Accounting reference | Report measure | Expected | Kết quả |
|---|---|---|---|---:|---|
| **TR-P2P-01** | PO 4500001001/10 → GR 5000001001/2026 | FI 1900001001/2026/C100 | Inventory GR effect | **+20.000.000** | Chưa chạy |
| **TR-P2P-02** | Invoice 5100002001/2026 | FI 1900001002/2026/C100 | Input VAT line | **+2.000.000** | Chưa chạy |
| **TR-O2C-01** | Delivery 8000003001 → PGI 5000001002 | FI 1900002001/2026/C100 | COGS contribution | **+12.000.000** | Chưa chạy |
| **TR-O2C-02** | Billing 9000004001 | FI 1900002002/2026/C100 | Revenue contribution | **+21.000.000** | Chưa chạy |
| **TR-GL-01** | GR 5000001001 + PGI 5000001002 | FI 1900001001 + 1900002001 | Ending inventory MAT-100 | **8.000.000** | Chưa chạy |

Một record đầy đủ cần có: **Trace ID, business owner, source doc/item/type, posting date, company code, year/period, ledger, account/FS item, currency, target report/query, filters, transformation/mapping version, expected formula, actual, status, evidence links, run timestamp, defect ID và reviewer**.

Không đưa thông tin thật nhạy cảm như thông tin ngân hàng cá nhân hoặc dữ liệu khách hàng chi tiết vào tệp đính kèm UAT không được bảo vệ. Ảnh chụp và export cần phân quyền phù hợp, che dữ liệu khi chia sẻ ngoài nhóm được phê duyệt.

### 7.1. Bằng chứng nào đủ mạnh?

| Bằng chứng | Mức chứng minh | Không chứng minh được |
|---|---|---|
| Ảnh PO/SO | Nguồn nghiệp vụ tồn tại và chi tiết giao dịch | Đã FI post hoặc đã lên báo cáo |
| Material document và document flow | Hàng hóa/sự kiện logistics đã post và có reference | Chắc chắn giá trị vào đúng G/L hoặc đúng report filter |
| FI journal lines | Journal đã post, account, amount, date, ledger | Báo cáo ngoài SAP đã refresh hoặc mapping vào report line đúng |
| Report drilldown + filter/snapshot | Report có số và đường đi về journal/group entries | Source data hợp pháp nếu master/logic sai |
| Reconciliation worksheet được duyệt | Quy tắc tổng hợp và chênh lệch có thể tái lập | Không thay đổi dữ liệu nguồn hay tự phát hành báo cáo |
| Job/CDS/ETL log | Đợt dữ liệu xử lý, lỗi/chạy lại và timestamp | Business value accuracy nếu input đã sai |
| Sign-off | Người có thẩm quyền đã chấp thuận kết quả | Không thay thế các chứng cứ kỹ thuật và toán học |

### 7.2. Thực hiện drilldown trên các giao diện thường gặp

- **MM/P2P:** kiểm tra PO History trong **Manage Purchase Orders/ME23N**, goods receipt bằng màn hình **material documents/MIGO** khi hỗ trợ, supplier invoice qua **Manage Supplier Invoices/MIRO** và liên kết FI journal.
- **SD/O2C:** **Manage Sales Orders/VA03**, document flow qua delivery **VL03N** và billing **VF03/Manage Billing Documents**; từ billing hoặc PGI xem accounting documents.
- **FI/CO:** ứng dụng **Manage Journal Entries**, **Display Line Items in General Ledger**, cost center/WBS/order actual reports; so theo G/L, ledger, period, currency và references.
- **FI-AA:** asset transactions/Asset Explorer và journal entries, đặc biệt khi acquisition, depreciation hoặc settlement tạo nhiều postings.
- **Group Reporting:** CU/group/version/year-period, reported ACDOCU data, adjustments/eliminations, Task Logs và Group Data Analysis; không lấy số reported thay cho số consolidated.
- **BW/SAC hoặc kho phân tích:** xem semantic model, filter, transformation, refresh/batch ID và drill-to-detail nếu đã triển khai; khi không hỗ trợ direct drilldown phải có **lineage manifest/bridge table** được duy trì có kiểm soát.

Các T-code nêu trên là tham khảo **SAP GUI ở môi trường hỗ trợ**; SAP S/4HANA Cloud Public Edition và vai trò cụ thể có thể dùng Fiori apps khác. Người kiểm thử cần truy theo **đối tượng và bằng chứng**, không coi một T-code là điều kiện duy nhất để PASS.

## 8. Đo thời gian truy vết và độ trễ báo cáo

Một đường trace có thể **đầy đủ và đúng số tiền**, nhưng vẫn không đáp ứng thời hạn hỗ trợ điều hành hoặc kiểm toán. Hai loại thời gian khác nhau:

1. **Data visibility lag:** từ sự kiện đủ điều kiện (posted FI/released data) đến khi dòng báo cáo đầu tiên phản ánh chính xác. Đây là **timeliness**.
2. **Investigation time:** từ khi người kiểm thử/kiểm toán nhận Trace ID đến khi chứng minh được đường nguồn → report (và report → source nếu yêu cầu). Đây là **độ khó thực tế để truy xuất**, phụ thuộc quyền, UI, khả năng drilldown và chất lượng bằng chứng.

| Loại report | Mốc bắt đầu gợi ý | Mốc kết thúc hợp lệ | SLA ví dụ, không phải mặc định SAP |
|---|---|---|---|
| Operational FI report near real-time | FI document posted | Journal/report thể hiện line đúng | **≤ 5 phút** nếu hạ tầng hỗ trợ |
| Report qua data warehouse nightly | Bút toán post trước cutoff ETL | Batch ETL thành công và report đúng snapshot | **≤ 24 giờ** theo lịch batch |
| Group Reporting monthly | CU data release/adjustment được block cuối | Group consolidation hoàn tất và report version chốt | **Theo closing calendar đã duyệt** |
| Truy vết audit sample | Người kiểm thử nhận trace request hợp lệ | Có đủ keys, value bridge và evidence | **≤ 15 phút** cho case chuẩn, ví dụ UAT |

**Không áp SLA 5 phút** cho bảng tổng hợp báo cáo chạy qua ETL theo lịch ngày hay consolidation cuối tháng. Độ trễ “báo cáo chưa có ngay” chỉ là lỗi khi **vượt SLA đã được duyệt** hoặc một điều kiện có nghĩa vụ cập nhật đã không được đáp ứng.

### Quy tắc đo elapsed time

- Lưu **event timestamp**, **refresh timestamp**, timezone và clock source. Đối chiếu UTC/local timestamp đúng khi hệ thống khác múi giờ.
- Không coi một app page load nhanh là dữ liệu mới: xem **last successful refresh**, batch ID và validity time.
- Nếu 1 giao dịch có nhiều bước, lấy **sự kiện phát sinh measure**. COGS bắt đầu từ PGI; revenue bắt đầu từ billing/accounting release theo quy trình giả định.
- Nếu bị job failure rồi rerun, lưu **first eligible posting → first correct visibility**, không chỉ runtime của lần job chạy cuối.
- Với investigation time, bắt đầu từ lúc nhận **tập khóa đầu vào chuẩn**, kết thúc khi đã chụp **đủ bằng chứng**; không đo thời gian người dùng mở menu khác không liên quan nếu test plan yêu cầu đơn vị khác phối hợp.

## 9. Thiết kế mẫu thử: chọn giao dịch nào để phép đo có ý nghĩa?

Một mẫu chỉ gồm các giao dịch **happy path** dễ mở chứng từ sẽ tạo tỷ lệ coverage cao giả tạo. Phải bao gồm cả các ngã rẽ có nguy cơ đánh rơi source reference hoặc biến đổi số:

| Phân tầng | Các tình huống phải đại diện | Lý do kiểm tra |
|---|---|---|
| **P2P** | GR và invoice một lần; partial GR; GR-based IV; invoice variance | Một PO item sinh nhiều material/FI documents |
| **O2C** | PGI, billing, clearing; partial delivery và billing nhiều đợt | Revenue và COGS ở các sự kiện khác nhau |
| **PP/CO** | GI vào order, confirmation, GR thành phẩm, settlement | Chi phí và WIP có thể không lên cùng measure |
| **FI-AA** | Acquisition, capitalization, depreciation, asset transfer | APC khác depreciation expense và CO receiver |
| **Reversal/credit** | Goods movement reversal, credit memo, cancel billing, clearing reversal | Không đếm hai lần original + reversal |
| **FX/ledger** | Transaction currency khác company code currency; ledger khác | Không đánh đồng số nguyên tệ với số local currency |
| **Intercompany/group** | Hai công ty, partner CU, release, elimination | Group report có transformation ngoài FI source |
| **Reporting tech** | Batch refresh, đổi filter, hierarchy version, scheduled publish | Report cell phụ thuộc snapshot, không chỉ journal |

### 9.1. Bộ quy tắc chọn mẫu

1. Xác định **population thời điểm T**, cách chọn (toàn bộ hay lấy mẫu), điều kiện **posted và eligible**, cùng việc loại những sự kiện chưa đến bước ghi nhận kế toán.
2. **Stratified sampling:** bảo đảm mỗi nghiệp vụ/loại giao dịch có đủ mẫu, thêm các trường hợp giá trị lớn hoặc ngoại lệ có rủi ro cao. Kết quả của mẫu rủi ro cao **không suy rộng thống kê** nếu không dùng phương pháp chọn xác suất.
3. Chọn **số lượng trace assertions** chứ không chỉ số document; một invoice có thể được kiểm ở VAT, AP, purchase price difference và profitability measures.
4. Giữ cả **positive test** (luồng đúng) và **negative test** (thiếu link, sai mapping, reversal, wrong currency, stale data).
5. Ghi rõ **scope của báo cáo**: pháp nhân hay hợp nhất, số gốc hay sau điều chỉnh, kỳ đóng hay real-time, external hay intercompany.
6. Lưu danh sách Trace IDs và **expected outcomes** trước khi chạy; không thay mẫu số để loại các case fail sau khi thấy kết quả.

### 9.2. Nhiều mức “đủ” khác nhau

Một assertion được xếp **C (truy đủ)** khi hệ thống/bằng chứng trả về được **source → expected accounting → target report** bằng khóa có thể xác thực. Nếu chỉ tìm FI journal nhưng báo cáo không drilldown hay không có lineage bridge, **không đủ C**. Nếu trace đầy đủ nhưng số tiền sai vì mapping hoặc currency, assertion **nằm trong C nhưng không nằm trong A**.

Tương tự, **R** cần bắt đầu từ chính **report row/cell đang nghiệm thu**, đi ngược bằng đường được ghi nhận, không chỉ tìm lại chứng từ gốc từ danh sách do tester biết trước. Một worksheet thủ công có thể là lineage bridge hợp lệ **nếu được duy trì, version hóa, có đối chiếu và phê duyệt**; không tự gọi đó là chức năng drilldown của SAP.

## 10. Chẩn đoán sai lệch theo từng điểm đứt

| Mẫu lỗi | Dấu hiệu khi kiểm tra | Cách xác định nguyên nhân và owner |
|---|---|---|
| **Missing document link** | PO/GR/billing tồn tại nhưng không mở được FI reference hoặc report drilldown | Kiểm tra posting status, reference key, tích hợp, quyền; **MM/SD/FI** |
| **Missing FI posting** | Execution event đã hoàn tất nhưng không có accounting document khi nghiệp vụ yêu cầu | Kiểm tra error log, posting block, accounting release, account determination, kỳ; **FI + module nguồn** |
| **Wrong G/L/FS item** | Journal tồn tại nhưng nằm ở dòng báo cáo khác | Kiểm tra account determination, mapping, grouping, FS hierarchy; **FI/CO/Reporting** |
| **Wrong period** | Source document có nhưng báo cáo của kỳ T không có | Kiểm tra posting date so document date, fiscal variant, report filters và cutoff; **FI/Reporting** |
| **Wrong ledger/currency** | Tổng report khác source dù doc list đúng | So accounting principle, ledger, company currency/group currency, rates và sign; **FI/Group Reporting** |
| **Stale snapshot** | Sổ cái vừa ghi nhưng dashboard vẫn cũ | Xem batch ID, last successful refresh, caches, report snapshot; **Analytics/Integration** |
| **Partial document chain** | SO có 2 deliveries nhưng report chỉ truy được 1 | Kiểm tra document flow và mapping một–nhiều; **SD/Integration** |
| **Double counting** | Tổng report tăng gấp đôi sau rerun ETL, hoặc cả original và reversal đều cộng dương | Kiểm tra load mode, idempotency, reversal reference, sign; **Integration/FI** |
| **CO assignment mismatch** | Tổng company đúng nhưng cost center/WBS báo cáo sai | So cost object assignment, valid-from date, settlement/allocation; **CO/PP/FI-AA** |
| **Elimination mismatch** | FI đơn vị đúng nhưng group total khác kỳ vọng | Partner CU, currency translation, posting level, elimination tasks, group scope; **Group Accounting** |
| **Authorization gap** | Một tester không xem được drilldown, người khác xem được | Kiểm tra role/scope, dữ liệu nhạy cảm, audit policy; **Security + nghiệp vụ** |
| **Wrong published version** | Report pack khác màn hình hiện tại dù cả hai tính đúng | So report ID, version, timestamp, filters, hierarchy và publication approval; **Reporting owner** |

### 10.1. Đường phân tích sai số tiền

Khi gặp chênh lệch **D = actual − expected**:

1. **Khoanh measure**: revenue net, AR gross, inventory, COGS hay VAT? Không so hai số khác định nghĩa.
2. **Tách số theo key**: company code, period, G/L, material, customer/vendor, order, cost center, currency, ledger.
3. **Truy report → FI/CO**: lấy dòng tạo nên D, xác định journal lines thừa/thiếu.
4. **Truy FI/CO → source**: xem nguồn business event, item/quantity, account/tax determination và posting status.
5. **Kiểm transformations**: allocation, reclassification, FX, elimination, ETL aggregation và sign.
6. **Sửa đúng nơi**: chứng từ sai phải xử lý nghiệp vụ/reversal/adjustment theo quyền; mapping sai phải sửa mapping và refresh; không tạo journal bù tùy tiện để làm tổng report khớp.
7. **Rerun và readback**: xác nhận nguồn, journal, report và snapshot cuối, lưu before/after evidence.

### 10.2. Lỗi truy vết “có số nhưng không có đường”

Ví dụ một dashboard cho thấy **Revenue 21.000.000 VND** đúng tổng của ca O2C, nhưng ô báo cáo chỉ liên kết tới một aggregate dataset và không có đường nào xác nhận billing document **9000004001** đã nằm trong số đó. **Value check PASS nhưng trace coverage FAIL**. Phải bổ sung drilldown được hỗ trợ, hoặc bảng lineage có kiểm soát gồm **report row → dataset row → journal entry line → billing source**, với timestamp và mapping version.

Ngược lại, nếu SAP journal cho thấy revenue 21 triệu và dashboard 23,1 triệu, **link vẫn có thể đúng** nhưng phép map đang trộn revenue với output VAT. Trường hợp đó **C có thể PASS còn A FAIL**; không dùng một nhãn “trace failed” để bỏ qua phân loại nguyên nhân.

## 11. Tạo kịch bản âm tính và biện pháp phòng lỗi

### 11.1. Hủy, trả hàng và đảo chứng từ

Giả sử goods receipt 100 EA đã post **20 triệu** rồi sau đó **reversal toàn bộ 100 EA** theo quy trình được duyệt, trước khi có giao dịch nào khác trên lô. Nếu scope báo cáo bao gồm cả hai sự kiện:

- Nhận ban đầu: inventory **+20 triệu**.
- Reversal liên quan: inventory **−20 triệu**.
- **Net inventory từ cặp này = 0**.

Tìm cả **original và reversal reference**, so document status/sign/movement types và report total. Nếu bộ dữ liệu lọc chỉ lấy dòng movement type 101 mà bỏ dòng reversal, số report có thể bị **đội 20 triệu** dù original document vẫn truy ra được. Trong hệ thống thật, việc reverse có thể bị ràng buộc bởi invoice, consumption, kỳ hoặc stock; không coi ví dụ như hướng dẫn có thể đảo mọi chứng từ bất cứ lúc nào.

### 11.2. Phân kỳ và late postings

Một supplier invoice có document date **30/11/2026** nhưng posting date **02/12/2026** có thể nằm trên báo cáo FI **kỳ 12** (theo fiscal period/posting được cho phép), dù người mua nghĩ là giao dịch tháng 11. Bài test cần xác định **kỳ báo cáo và cut-off chính thức**; không chỉnh ngày từ báo cáo chỉ để tăng coverage.

Nếu báo cáo được export từ ETL chạy lúc **23:00 30/11**, một journal FI được post vào **23:30** có thể chưa nằm trong snapshot đó; đánh giá theo **SLA và yêu cầu final snapshot**. Khi kế toán phải đưa journal mới vào bản đã sign-off, cần change control, reload và re-approval.

### 11.3. Một–nhiều: partial delivery/invoice

SO 100 EA có thể giao **60 EA** và **40 EA** ở hai ngày. Nếu billing theo delivery và mới phát hành bill cho 60 EA, doanh thu hiện tại theo giả định unit price 350.000 là **21 triệu VND**, không phải **35 triệu** chỉ vì SO total 100 EA. Trace phải đi theo từng **delivery/billing item**, và expected của báo cáo chỉ tính các dòng đủ điều kiện đã post tại cut-off.

### 11.4. Ngoại tệ và dòng hợp nhất

Với một journal **100 USD**, company code currency VND và group currency cũng là VND trong ví dụ độc lập, giả sử tỷ giá đã được duyệt để tính group amount là **25.000 VND/USD** ⇒ **2.500.000 VND**. Nếu báo cáo dùng **25.300**, kết quả **2.530.000 VND**, sai **+30.000 VND**. Trường hợp này **truy đủ từ journal vào report** nhưng **sai transformation**, do đó C được tính, A không được tính.

Nếu nguồn là giao dịch **nội bộ**, doanh thu 21 triệu có thể được loại trừ khỏi báo cáo group dù vẫn còn trên FI pháp nhân. Trước khi đánh dấu thất lạc, kiểm tra **trading partner, elimination method, ACDOCU group posting và report consolidation level**. Truy vết phải đi **qua bút toán elimination**, không chỉ tìm revenue ròng bằng 0.

## 12. Bộ ca kiểm thử nghiệp vụ (UAT)

| ID | Given — điều kiện | When — thao tác | Then — kết quả phải chứng minh |
|---|---|---|---|
| **BPT-TR-01** | PO 4500001001/10 mới tạo, chưa GR | Truy tới FI inventory | Không yêu cầu FI journal từ PO thuần; **N/A/not yet posting** đúng |
| **BPT-TR-02** | GR 100 EA đã post, 200.000/EA | Theo PO History → material doc → FI → inventory | Truy đầy đủ **+20 triệu**, đúng journal/period |
| **BPT-TR-03** | Supplier invoice net 20 triệu, VAT 2 triệu | Theo PO/GR → invoice → AP | AP **+22 triệu**, GR/IR debit 20, input VAT 2 |
| **BPT-TR-04** | Supplier đã được thanh toán 22 triệu | Truy invoice → clearing/payment → AP report | AP open **0** cho giao dịch, không xóa lịch sử invoice |
| **BPT-TR-05** | Sales order 60 EA đã lưu, chưa PGI/billing | Tra Revenue report | Không gán 21 triệu revenue chỉ từ SO |
| **BPT-TR-06** | Delivery 8000003001 có PGI 60 EA | Truy delivery → material doc → FI → COGS | COGS **12 triệu**, inventory giảm 12 triệu |
| **BPT-TR-07** | Billing 9000004001 đã post | Truy billing → FI → Revenue | Revenue net **21 triệu**, AR gross **23,1 triệu**, output VAT 2,1 |
| **BPT-TR-08** | Incoming payment đã clearing AR | Đi ngược từ AR/cleared items | Thu được billing và payment refs; AR open **0** |
| **BPT-TR-09** | GR 100 EA, PGI 60 EA, opening 0 | Đối soát inventory cuối kỳ | **40 EA = 8 triệu**; có đủ 2 dòng nguồn cho aggregate |
| **BPT-TR-10** | Hai nguồn đối ứng GR 20 và invoice 20 | Xem GR/IR clearing | Net **0** đúng PO/item và period |
| **BPT-TR-11** | SO 100 EA, mới bill 60 EA | Truy expected revenue tại cut-off | Chỉ **60 × đơn giá** được post; không lấy full SO |
| **BPT-TR-12** | Material document có reversal đầy đủ | Truy original + reversal → report | Hiệu ứng ròng **0** cho cặp đảo giả định |
| **BPT-TR-13** | FI doc date tháng 11, posting date tháng 12 | Kiểm tra report theo fiscal period | Đúng kỳ posting theo rule, không ép vào tháng 11 |
| **BPT-TR-14** | Một journal ledger 0L, một khác ledger/sổ khác | So P&L view theo ledger | Không gộp nhầm ledger; filters được lưu |
| **BPT-TR-15** | Report qua ETL chưa refresh sau FI post | Xem batch timestamp và run result | Đánh giá **SLA**, không chỉ có document ở FI |
| **BPT-TR-16** | Report total đúng nhưng thiếu source reference | Drilldown từ report → source | **FAIL C** nếu không có chain/bridge đủ tin cậy |
| **BPT-TR-17** | Truy đủ nhưng FX dùng 25.300 thay 25.000 | So expected/actual group value | **C PASS, A FAIL**, chênh **30.000 VND** trên 100 USD |
| **BPT-TR-18** | Asset mua trực tiếp/đã capitalized | Từ asset APC report → asset doc → FI/MM | Về đúng asset/subnumber, area/ledger và source invoice/GR |
| **BPT-TR-19** | Production order có GI/GR/settlement | Từ order actual → FI/CO journals → report | Gán đúng order, không trộn plan cost với actual |
| **BPT-TR-20** | Một sale nội bộ đã được loại trừ | Từ group report → ACDOCU → ACDOCA/source | Có bằng chứng posting level, elimination và partner |
| **BPT-TR-21** | Document có số trùng ở 2 company codes | Truy bằng số document đơn lẻ rồi bộ khóa đầy đủ | Chỉ bộ khóa đầy đủ dẫn đúng journal; không nhầm pháp nhân |
| **BPT-TR-22** | Report measure gồm 5 FI line items | Drilldown/tái tính aggregate | Tất cả 5 dòng đúng population, không thiếu/duplicate |
| **BPT-TR-23** | Tester thiếu quyền xem một số company codes | Thử backward trace theo role | Phân biệt **authorization blocker** và lỗi missing data; owner/escalation rõ |
| **BPT-TR-24** | Bộ báo cáo đã sign-off bị post nguồn mới | Đo thay đổi snapshot và change control | Rerun/đối chiếu/re-signoff trước phát hành lại |

**Lưu ý:** Ca BPT-TR-11 là tình huống **độc lập** với bộ 60 EA được bán trong mục 6; số SO 100 EA là dữ liệu biên để kiểm quy trình partial delivery. Không cộng dồn lượng của hai ca hay thay số của ví dụ chính.

**Một UAT record phải có**: actual values, expected values, document IDs, target report filters và snapshot, thời điểm/độ trễ, người kiểm thử, kết quả C/A/T/R/E, defect (nếu có), screenshot/log/drilldown evidence và reviewer.

## 13. Tự động hóa kiểm tra mà không bỏ qua ngữ nghĩa kế toán

Không cần tự viết truy vấn trực tiếp vào bảng SAP sản xuất để chứng minh traceability. Khi được phép và có môi trường hỗ trợ, sử dụng **released CDS views, APIs, report exports, journal-entry apps hoặc nguồn BI đã có lineage**. Một job đối chiếu tự động nên làm rõ **định nghĩa nguồn và measure**, thay vì ghép mọi chứng từ bằng cùng số tiền.

### 13.1. Mô hình dữ liệu kiểm tra tối thiểu

~~~text
TraceAssertion {
  trace_id
  scenario, event_type, eligibility_rule, risk_level
  source_object_type, source_object_key, source_item_key
  expected_journal_keys[], expected_account_codes[]
  expected_report_id, expected_measure, expected_filters
  expected_amount, expected_currency, expected_period, expected_sign
  mapping_version, snapshot_timestamp, SLA
  actual_source_to_journal_links[], actual_journal_to_report_links[]
  actual_amount, actual_currency, actual_period, actual_report_timestamp
  reversed_document_refs[], evidence_links[]
  reviewer, status, defect_id
}
~~~

### 13.2. Pseudocode tính trạng thái

~~~text
eligible = freeze_population(assertions, scope, cutoff, approved_rules)

for case in eligible:
    path = resolve_supported_references(case.source_object_key,
                                        case.expected_report_id,
                                        case.snapshot_timestamp)
    case.C = path.has_valid_source_to_journal_edges
             and path.has_valid_journal_to_report_edges
             and path.matches_report_filters

    if case.C:
        case.A = compare_amount_currency_sign_period(
                     transform_expected(case.expected_amount,
                                        case.mapping_version,
                                        case.expected_filters),
                     case.actual_amount, case.actual_currency,
                     case.actual_period)
        case.T = first_correct_report_visibility(case) <= case.SLA
        case.R = reverse_trace_from_report(case).resolves_to_source
        case.E = evidence_is_complete_and_approved(case)
    else:
        case.A = false
        case.T = false
        case.R = false
        case.E = false

N = count(eligible)
C = count(case.C)
A = count(case.A)
T = count(case.T)
R = count(case.R)
E = count(case.E)
publish_metrics_with_denominators_and_defects(N, C, A, T, R, E)
~~~

Đây chỉ là **pseudocode thiết kế**, không phải chương trình SAP tiêu chuẩn hay truy vấn chạy trực tiếp được. Trong hiện thực, hàm **transform_expected** phải chứa công thức nghiệp vụ có version (sign convention, tax treatment, currency translation, allocation, settlement, elimination, balance carryforward). Lỗi ở hàm expected có thể tạo ra kết quả PASS giả; cần kiểm nghiệm phép tính với mẫu do FI/CO phê duyệt.

### 13.3. Phòng tránh ba sai số của phép đo tự động

1. **False positive do số tiền trùng:** Hai invoice 22 triệu cùng kỳ không phải một chứng từ. Nếu chỉ join theo amount/date, hệ thống có thể gán nhầm nguồn. Khóa phải có reference/provenance.
2. **False negative do phép biến đổi hợp lệ:** Một journal 100 USD chuyển thành 2,5 triệu VND ở group report không sai vì số không giống nhau; cần log tỷ giá và currency.
3. **False PASS do mẫu số bị lọc:** Một source line bị ETL bỏ hẳn không có trong report, nên nếu chỉ lấy mẫu **từ report rows** sẽ không bao giờ kiểm được trường hợp đó. Phải có **forward tests bắt đầu từ eligible source population** song song backward tests.

**Bảo vệ dữ liệu:** Không lấy thẳng số tài khoản ngân hàng, PII, thông tin giao dịch nhạy cảm vào BI testcase không có quyền. Lưu bằng chứng trong kho có retention policy và quyền truy cập đã được phê duyệt.

## 14. Chấm điểm và quyết định GO/NO-GO

**Ngưỡng dưới đây là ví dụ chính sách UAT, không phải tiêu chuẩn SAP mặc định.** Doanh nghiệp điều chỉnh theo materiality, độ phức tạp và tính pháp lý:

| Gate | Tiêu chí ví dụ | Bộ số ở mục 5 | Đánh giá |
|---|---|---:|---|
| **G01 — Eligible population** | Mẫu số có danh sách Trace IDs, không loại ca lỗi tùy tiện | 20 assertions | **PASS nếu danh sách được duyệt** |
| **G02 — Complete trace coverage** | ≥ 95% tổng mẫu và **100%** với chứng từ material/high-risk | **80%** | **FAIL** |
| **G03 — End-to-end accuracy** | ≥ 95% toàn mẫu; **không có lỗi trọng yếu** về số hoặc kỳ | **75%** | **FAIL** |
| **G04 — Timeliness** | ≥ 95% eligible assertions đáp ứng SLA theo report loại tương ứng | **70%** | **FAIL** |
| **G05 — Reverse trace** | ≥ 95% eligible assertions truy ngược được | **60%** | **FAIL** |
| **G06 — Audit evidence** | ≥ 95% assertions đủ bằng chứng | **65%** | **FAIL** |
| **G07 — Financial reconciliation** | Chênh lệch không giải trình trong các measure trọng yếu = **0** | Cần bổ sung actual report detail | **CHƯA CHỨNG MINH** |
| **G08 — Business sign-off** | FI/CO + chủ báo cáo duyệt kết quả và ngoại lệ theo quy trình | Chưa được cung cấp | **PENDING** |

Kết luận của mẫu minh họa: **NO-GO** theo các ngưỡng được lựa chọn vì coverage, accuracy, SLA, reverse trace và evidence đều dưới chuẩn. Không được tự biến **15/16 = 93,75%** thành “đạt 95%” bằng cách làm tròn thuận tiện, hoặc nói đã sign-off khi chưa có bằng chứng.

### 14.1. Xử lý exception có chủ sở hữu

Mỗi exception tối thiểu cần:

- **Defect ID, Trace ID, severity, expected/actual, ảnh hưởng định lượng, report ID/kỳ/ledger/currency**.
- Chặng bị lỗi: source, logistics, journal, integration, mapping, reporting hay publication.
- Người phụ trách xử lý, **root cause đã xác minh** hay đang điều tra, kế hoạch sửa, rủi ro tái diễn.
- Bằng chứng sau sửa (new journal/run ID, re-extraction, same filters/snapshot, recalculated values).
- Người có quyền chấp nhận ngoại lệ, **thời hạn xử lý** và quyết định GO/NO-GO.

**Không được chấp thuận ngoại lệ vì “số tổng tình cờ đúng”** nếu mất lineage hoặc sign, và không đóng defect chỉ vì một người có quyền cao hơn mở được màn hình mà không chứng minh quyền truy vết của vai trò được giao kiểm soát.

## 15. Bài tập tự đánh giá

### Phần A — Tính từ ca P2P/O2C

1. Trong ca mua 100 EA × 200.000 VND, net purchase, input VAT và gross AP phát sinh tại invoice là bao nhiêu? Khi nhà cung cấp được trả hết, **AP open** bằng bao nhiêu?
2. Tại sao không lấy giá trị **22 triệu VND** của supplier invoice gross để đối chiếu trực tiếp với inventory GR **20 triệu VND**?
3. SO bán 60 EA × 350.000 VND, giá vốn 200.000 VND/EA: tính net revenue, VAT output, AR gross, COGS, gross margin và ending inventory.
4. Vì sao net bank movement **+1,1 triệu** không phải lỗi dù gross margin bằng **9 triệu**?
5. Một report inventory cuối kỳ có **8 triệu**, nhưng người kiểm thử không thể đi từ report về **hai material documents**. Giá trị đúng có đủ để chấm reverse trace PASS không?

### Phần B — KPI và quyết định phát hành

1. Với N=20, C=16, A=15, T=14, R=12, E=13, tính coverage, accuracy among traced, end-to-end correct, timeliness, reverse trace và evidence completeness.
2. Nếu hệ thống chỉ truy được **8/10** case nhưng cả 8 case có số liệu đúng, ghi tỷ lệ accuracy **100%** có đủ để nghiệm thu không? Cần thêm chỉ số nào?
3. Report đang hiển thị một journal VND bằng 2.530.000 cho nguồn 100 USD, policy tính 25.000 VND/USD. Nếu trace đầy đủ, đánh giá C và A ra sao? Chênh bao nhiêu?
4. FI document được post sau snapshot cuối kỳ nhưng ETL batch tiếp theo nằm trong SLA; đây là lỗi dữ liệu tức thời hay tình huống cần kiểm theo timestamp?
5. Nếu P2P invoice được post ở kỳ 12 trong khi PO tạo kỳ 11, việc thiếu AP ở báo cáo kỳ 11 có mặc nhiên là lỗi không?
6. Với ngưỡng G02–G06 ≥ 95% trong bài, bộ số liệu mẫu có được phát hành ở chế độ GO không?

### Phần C — Tìm điểm đứt

1. **A:** Có FI journal đúng G/L và số tiền nhưng report hiển thị ở sai cost center.
2. **B:** Source SD billing đúng, FI posted nhưng warehouse dashboard chưa refresh.
3. **C:** Group report doanh thu thấp hơn tổng FI của các công ty do nội bộ đã được elimination đúng.
4. **D:** PO item có hai partial GR, tester chỉ kiểm tra GR đầu rồi kết luận thiếu hàng.
5. **E:** Bản journal gốc và reversal đều được report cộng dương.

Hãy chỉ ra **nguyên nhân cần kiểm tra trước** và nơi tìm chứng cứ, thay vì sửa ngay dữ liệu.

<details>
<summary><strong>Đáp án đối chiếu và lập luận</strong></summary>

**Phần A**

1. Net **20.000.000**, VAT đầu vào **2.000.000**, AP gross **22.000.000 VND**; sau thanh toán và clearing đúng, AP open = **0**.
2. Vì 2 triệu là VAT đầu vào, không nằm trong inventory value theo giả định; cần so **net 20 triệu** với GR inventory và **gross 22 triệu** với AP.
3. Revenue **21.000.000**, output VAT **2.100.000**, AR gross **23.100.000**, COGS **12.000.000**, gross margin **9.000.000** và ending inventory **(100−60) × 200.000 = 8.000.000 VND**.
4. Vì cash flow liên quan cả hàng tồn còn lại và thuế; tiền thu 23,1 triệu trừ tiền chi 22 triệu = **+1,1 triệu**, không cùng cơ sở với revenue − COGS.
5. **Không.** Value test có thể PASS nhưng **reverse trace FAIL** nếu không truy được tập nguồn góp phần tạo số, hoặc không có bridge evidence đủ tin cậy.

**Phần B**

1. Coverage **80%**, accuracy among traced **93,75%**, end-to-end correct **75%**, timeliness **70%**, reverse **60%**, evidence **65%**.
2. Không đủ. Accuracy among traced = **8/8 = 100%** nhưng **coverage = 8/10 = 80%** và end-to-end correct chỉ **80%**.
3. **C PASS** vì đường đầy đủ; **A FAIL** vì amount sai. Đúng **2.500.000 VND**, hiển thị **2.530.000**, chênh **+30.000 VND**.
4. Cần xem **cut-off, timestamp source, batch refresh và SLA**. Không tự kết luận lỗi nếu snapshot trước posting và batch kế tiếp vẫn trong SLA; bản report cuối đã sign-off có quy tắc riêng.
5. **Không mặc nhiên.** Kiểm tra posting period, thời điểm invoice đủ điều kiện và phạm vi báo cáo; PO kỳ 11 không tự tạo AP.
6. **NO-GO**, các tỷ lệ G02–G06 đều dưới ngưỡng ví dụ và G07/G08 chưa chứng minh.

**Phần C**

1. Kiểm tra **CO assignment**, cost center valid-from, allocation/settlement và report filter; xem journal/cost object.
2. Kiểm tra **last successful refresh, integration batch, cache, SLA**; source FI đúng không chứng minh dashboard đã cập nhật.
3. Kiểm tra **consolidation posting level, partner CU, elimination log và level báo cáo**; chênh có thể hoàn toàn hợp lệ.
4. Kiểm tra **PO history và tất cả material documents** trong kỳ; đối chiếu tổng quantity của các partial GR.
5. Kiểm tra **reversal reference, posting signs, original/reversal status và ETL mapping**; không cộng trị tuyệt đối hai giao dịch đảo.

</details>

## 16. Checklist thực thi và tài liệu tham khảo

### 16.1. Checklist nghiệm thu traceability

- [ ] Mỗi assertion có **Trace ID, source keys, eligible event, expected report measure, ledger/currency/period và filter** rõ ràng.
- [ ] Có forward trace **source → execution → FI/CO/ACDOCA → transformation → report cell**; các bước không áp dụng có lý do.
- [ ] Có backward trace từ **report row/cell → journal lines → source documents** hoặc lineage bridge được phê duyệt.
- [ ] Phép tính và hạch toán **gross/net/tax, COGS/inventory, debit/credit, FX, allocation và elimination** được FI/CO xác nhận.
- [ ] Không đếm trùng partial GR/delivery, settlement, original/reversal hoặc duplicate ETL loads.
- [ ] Có **số dư nguồn, tổng journal và report reconciliation** theo cùng company code/group, kỳ, ledger, currency, accounting principle và snapshot.
- [ ] Có KPI định lượng **C/N, A/C, A/N, T/N, R/N, E/N** với mẫu số đóng băng và N/A được định nghĩa đúng.
- [ ] Có log **posting date, run/refresh timestamp, mapping version, authorization** và xử lý các bản báo cáo xuất trước dữ liệu mới.
- [ ] Các lỗi root cause, remediation, retest và exception approval được ghi và liên kết tới Trace IDs.
- [ ] Chỉ kết luận **GO** nếu các control gates bắt buộc đạt và có người có thẩm quyền sign-off; không đổi population để đẹp tỷ lệ.

### 16.2. Nguồn SAP chính thức để học sâu

1. [SAP Help — Universal Journal: FAQ](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3eb1567cf97543c08087efb0936964e6/8b8e5695c4dc4749a706f9fa2f6bda92.html): vai trò ACDOCA làm cơ sở dòng bút toán FI và CO.
2. [SAP Help — Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/b050d7531a4d424de10000000a174cb4.html): cấu trúc header và line items, posting date, tài khoản và CO assignments.
3. [SAP Learning — Exploring the Procure-to-Pay Process](https://learning.sap.com/courses/explaining-payables-invoice-processing/exploring-the-procure-to-pay-process_d7a4061e-3d6a-44ff-bab5-e548bc258dfc): PO, GR, supplier invoice và GR/IR; phân biệt sự kiện logistics và kế toán.
4. [SAP Learning — Creating and Processing a Sales Order in Sell from Stock](https://learning.sap.com/courses/applying-business-processes-in-sap-s-4hana-sales-execution-and-order-management/creating-and-processing-a-sales-order-in-sell-from-stock_5b1c8e3a-d4f7-4c2e-9b0a-f3d6e8c1b2a5): document flow SO → delivery → billing → financial clearing.
5. [SAP Learning — Processing Delivery, Goods Issue, and Billing in Sell from Stock](https://learning.sap.com/courses/applying-business-processes-in-sap-s-4hana-sales-execution-and-order-management/processing-delivery-goods-issue-and-billing-in-sell-from-stock_1f5c7b3d-8a2e-4c9f-9b4d-3e6a1f8c2d0b): tác động PGI lên inventory/COGS, billing lên revenue/AR và cách drilldown.
6. [SAP Help — SAP Group Reporting Data Collection: Enter Package Data](https://help.sap.com/docs/SAP_Group_Reporting_Data_Collection/637f05a918e4402e965dfc719046fbc8/809afb0c0f074a61ab7c4199b788d1fc.html): ACDOCA được release vào ACDOCU và dữ liệu nguồn ngoài qua upload/mapping.
7. [SAP Help Portal](https://help.sap.com/): đối chiếu các app, CDS views được phát hành, luồng hạch toán và khả năng drilldown theo **đúng SAP S/4HANA edition/release**.

**Kết luận:** Khả năng truy xuất được chứng minh bằng **tập đường liên kết có bằng chứng, số liệu đúng, thời điểm đúng, chiều ngược hoạt động và KPI có mẫu số minh bạch**. Một report có tổng đúng nhưng không truy ra các chứng từ góp phần tạo số **chưa đạt mục tiêu của bài kiểm thử**; một đường trace thông suốt nhưng sai account, currency, kỳ hoặc thuế cũng **chưa đạt mục tiêu nghiệp vụ**.

