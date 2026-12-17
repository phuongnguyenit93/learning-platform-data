# Truy nguyên chênh lệch tồn kho giữa số lượng, định giá và tài khoản kế toán

> **Bài thực hành cấu hình và đối chiếu SAP_FUNCTIONAL — chương Thực hành cấu hình.** Mục tiêu là truy vết một tình huống tồn kho “lệch số” qua ba góc nhìn: **số lượng trong Inventory Management (MM-IM)**, **giá trị định giá vật tư (MM/Material Ledger nếu áp dụng)** và **số dư tài khoản tồn kho trong FI/Universal Journal**, có xét giao dịch từ mua hàng, sản xuất, bán hàng, kiểm nghiệm và logistics. Đây là bài thực hành trên **môi trường QA/sandbox được phân quyền**; mọi mã và số tiền bên dưới là dữ liệu giả định, không phải kết quả từ một hệ thống thật. Transaction, app, account key và cách ghi sổ cần xác minh theo SAP ECC/S/4HANA, valuation area, ledger, cấu hình ML và chính sách kế toán của doanh nghiệp.

## 1. Mục tiêu và tiêu chí hoàn thành

Sau bài học, người học có thể:

1. Phân biệt **lượng tồn theo stock type**, **tổng lượng thuộc quyền sở hữu/định giá**, **giá trị material valuation** và **số dư G/L tồn kho**; biết khi nào không được so trực tiếp.
2. Khóa **company code, plant/valuation area, material, valuation type, batch, special stock, ngày chốt, posting period, currency, ledger và accounting principle** trước khi đối chiếu.
3. Dùng chứng từ **goods movement → material document → accounting document** để lần theo lượng và giá trị, bao gồm reversal, stock transfer, GR/IR, PGI, tiêu dùng cho cost center và inventory adjustment.
4. Giải thích ảnh hưởng của **price control S (standard price)**, **V (moving average price)**, price unit, split valuation, Material Ledger/actual costing và chênh lệch giá.
5. Kiểm tra điểm cấu hình liên quan **MM–FI automatic account determination**, ví dụ **BSX, WRX, GBB, PRD** trong thiết kế phù hợp, thay vì sửa bút toán thủ công để ép báo cáo khớp.
6. Thực hiện một **lab có dữ kiện số**: 100 EA đầu kỳ, GR 40 EA, chuyển stock type 30 EA, xuất tiêu dùng 20 EA; giải thích cả chênh **10 EA** và chênh **500.000 VND** trên G/L.
7. Lập **reconciliation bridge, danh sách reconciling items, root cause, evidence và ca UAT** để nhóm MM, FI/CO, kho, QM và Basis/ABAP xác nhận.
8. Biết **không sửa trực tiếp bảng MATDOC/MBEW/ACDOCA**, không mở khóa quyền/posting period hay tạo adjustment FI trái thẩm quyền khi chưa tìm được nguyên nhân.

**Đầu ra:** một báo cáo xác định **số lượng đúng**, **giá trị định giá đúng**, **FI balance đúng hoặc sai ở đâu**, bằng chứng chứng từ/setting hỗ trợ, phương án điều chỉnh có phê duyệt và kết quả kiểm thử lại.

## 2. Ba “con số tồn kho” không đồng nghĩa

| Góc nhìn | Nó trả lời điều gì? | Ví dụ lỗi so sánh |
| --- | --- | --- |
| **Stock quantity** | Bao nhiêu EA/KG đang ở unrestricted, quality inspection, blocked, stock in transfer, special stock…? | Chỉ lấy unrestricted 110 EA rồi kết luận tổng tồn là 110 EA |
| **Material valuation** | Giá trị kế toán của **các stock quantity thuộc phạm vi định giá** tại valuation area/valuation type, với price control/currency tương ứng | Lấy đơn giá PO thay standard price, hoặc nhân cùng một giá cho nhiều valuation type |
| **FI inventory G/L** | Tổng postings vào **tài khoản tồn kho** của công ty/ledger/currency theo ngày ghi sổ | So một material với G/L chứa hàng trăm materials; đưa GR/IR hoặc PRD vào inventory G/L |

Trong luồng mẫu, một vật tư có **110 EA unrestricted + 10 EA quality inspection = 120 EA** có thể có **120 EA thuộc stock valuation**, nếu cả hai stock types đều thuộc sở hữu và được định giá như nhau. Một chứng từ kế toán ghi vào G/L inventory nhưng **không có goods movement tương ứng** có thể làm **FI G/L lệch material valuation**; ngược lại, một báo cáo FI chọn thiếu account/ledger cũng tạo chênh do phạm vi.

### 2.1. Cân đối lượng và giá trị — với các giả định cần thiết

```text
Số lượng cuối kỳ
= Số lượng đầu kỳ
  + Receipts hợp lệ trong phạm vi
  - Issues hợp lệ trong phạm vi
  ± Transfers vào/ra phạm vi
  ± Adjustments có chứng từ

Giá trị material valuation cuối kỳ
= Giá trị đầu kỳ
  + Giá trị tăng theo material accounting postings
  - Giá trị giảm theo material accounting postings
  ± Các valuation/revaluation hợp lệ liên quan

Số dư FI inventory G/L cuối kỳ
= FI opening balance
  + FI debits vào inventory G/L
  - FI credits khỏi inventory G/L
  (nếu quy ước Nợ là số dương)
```

**Không tự đặt** “value = quantity × một đơn giá” trong mọi tình huống. Công thức đó chỉ đúng khi price control, valuation type, price unit, valuation price và rounding được xác định đồng nhất; Material Ledger actual costing, moving average price, price changes và tồn đặc biệt có thể khiến phép nhân đơn giản không khớp giá trị cuối kỳ trên báo cáo.

## 3. Sơ đồ truy vết sai lệch MM–FI

```mermaid
flowchart TD
    A["Xác định scope/cutoff: company, plant, material, currency, ledger"] --> B["Đọc quantity theo stock type, batch, special stock"]
    B --> C["Đối chiếu đầu kỳ + material movements đến key date"]
    C --> D["Xác định valuation area/type, S/V, price unit, ML"]
    D --> E["Đọc material valuation và history, phân tích price differences"]
    E --> F["Lần accounting documents từ material documents"]
    F --> G["Đọc FI inventory G/L: ledger, account, period, currency"]
    G --> H{"Quantity, valuation, FI khớp đúng scope?"}
    H -- "Có" --> I["Lưu evidence + xác nhận reconciliation"]
    H -- "Không" --> J["Tách stock type/scope/timing, valuation, account mapping"]
    J --> K["Truy material doc + FI doc + OBYC/ML + external postings"]
    K --> L["Đánh giá root cause, impact và adjustment theo quyền"]
    L --> M["Re-run, kiểm tra net quantities/value/FI và regression"]
    M --> I
```

**Tư duy then chốt:** khi thấy chênh, đừng chạy ngay bút toán tăng/giảm tồn. Hãy xác định nó thuộc **lớp quantity**, **valuation**, **FI G/L**, hoặc chỉ là **khác biệt về selection**; mỗi lớp có nguồn dữ liệu và người chịu trách nhiệm khác nhau.

## 4. Preflight: cố định phạm vi đối chiếu

### 4.1. Mẫu scope dùng cho bài

| Trường | Giá trị minh họa | Tại sao cần |
| --- | --- | --- |
| Company code | **1000** | FI balance thuộc đúng pháp nhân |
| Plant / valuation area | **1000 / 1000** | Giả định valuation level là plant; dự án có thể valuation theo company |
| Storage location | **0001** | Theo dõi stock; cần cộng đủ SLoc khi so tổng plant |
| Material | **RM-INV01** | Tránh nhầm tài khoản tồn kho chung với một vật tư |
| Base UoM | **EA** | Không trộn EA/BOX/KG chưa quy đổi |
| Batch / valuation type | Không split valuation, không batch trong ca cơ sở | Có split thì phải đối chiếu từng type |
| Price control | **S** | Standard price trong ca chính |
| Standard price / price unit | **50.000 VND / 1 EA** | Căn cứ tính FI inventory khi movement |
| Currency | **VND** local currency | Không cộng foreign/document currency như VND |
| Ledger | Ledger chính theo hệ thống QA | Tránh cộng ledger phụ hoặc delta khác principle |
| Cut-off | **31/03/2027**, theo **posting date** | Khóa kỳ và phục dựng stock at key date |
| Stock scope | Company-owned valuated stock, cả unrestricted và QI | Không lấy một stock type đại diện toàn bộ |
| Special stock | Không có trong ca chính | Không trộn consignment do supplier sở hữu |
| Vốn hóa/ML | Không có price change/ML settlement trong ca chính | Đơn giản hóa phép tính và phân loại PRD |

Các con số ngày và mã là **dữ liệu luyện tập**. Mỗi môi trường có thể có company, valuation area, currency/ledger và account determination khác. Người thực hành cần **chụp lại cấu hình thực tế trước khi chạy**, không sửa cấu hình production cho giống bài.

### 4.2. Đồng bộ as-of date và thời gian chạy

- **Quantity report hiện tại** không mặc nhiên cho số lượng **ngày khóa sổ** nếu sau ngày đó đã xuất/nhập thêm; phải chọn báo cáo **historical stock tại posting date** hoặc tái dựng bằng material documents.
- Material document có **document date, posting date và thời điểm hệ thống ghi nhận** khác nhau. Đối chiếu cuối kỳ thường dùng **posting date**, kèm quy tắc cut-off chính thức.
- FI G/L có thể được chạy theo **fiscal year/period, ledger, company, account, currency type**. Chỉ so với material valuation đúng cùng scope, không lấy balance ở một tháng khác.
- Material valuation có thể thay đổi sau **Material Ledger close, price change hoặc backdated posting**; phải ghi **thời điểm report được lấy**, trạng thái chốt kỳ và policy của dự án.
- Nếu một chứng từ được **reversed**, tính cả chứng từ gốc và reversal hợp lệ khi xác định movement ròng; không xóa một dòng thủ công khỏi dữ liệu xuất.

### 4.3. Bảng lỗi phạm vi hay gặp

| So sánh sai | Vì sao sai | Cách sửa |
| --- | --- | --- |
| MMBE unrestricted so với toàn bộ inventory G/L | G/L có thể gồm QI, blocked, stock ở nhiều SLoc/material | Cộng đúng valuated stock types và account/material scope |
| MMBE quantity hiện tại so FI balance cuối tháng | Hai mốc thời gian khác | Dùng stock at posting date và FI kỳ tương ứng |
| Một material so G/L inventory tổng của plant | Inventory G/L thường dùng chung nhiều materials | Dùng inventory valuation report theo account/valuation class hoặc isolate test |
| GR/IR số dư 2,16 triệu cộng vào stock G/L | GR/IR là clearing/liability chứ không là stock inventory | Tách WRX khỏi BSX inventory |
| Giá PO 54.000 thay standard 50.000 | Với price control S, chênh có thể vào PRD | Đọc FI accounting và valuation price |
| FI company currency so document currency invoice USD | Lệch tiền tệ/tỷ giá | Thống nhất currency type, exchange rate/period |
| Stock có batch/split valuation gộp một giá | Mỗi valuation type có price riêng | Cộng value từng valuation type |
| Warehouse stock từ EWM so SAP IM chưa post | Putaway/picking khác ERP goods movement | Theo dõi interface/queue và document posting |

## 5. Kiểm tra master data và configuration trước lab

### 5.1. Material master: tài sản định giá ở đâu?

Đọc **MM03** hoặc ứng dụng Fiori material/product master phù hợp. Với RM-INV01, kiểm tra:

1. **Basic data:** base UoM EA; nếu purchasing UoM là BOX phải biết conversion.
2. **Plant/storage views:** plant 1000, storage location 0001, khả năng quản lý batch và QM.
3. **Accounting 1/2 views:** valuation class, price control **S/V**, standard/moving price, price unit, currency, valuation type và trạng thái giá.
4. **Valuation area:** theo plant hoặc company code trong thiết kế; nếu vật tư xuất hiện ở nhiều plant thì phải phân biệt.
5. **Stock type/inspection setup:** nếu QM active, GR có thể vào **quality inspection stock**; cần xác minh inspection lot, stock posting và usage decision.
6. **Material Ledger:** kiểm tra có active/actual costing hay chưa và trạng thái kỳ; phương pháp actual price có thể tạo các posting bổ sung.

Không đọc trực tiếp bảng MBEW rồi kết luận mọi SAP S/4HANA đều dùng một nguồn tồn kho vật lý. Có thể đọc dữ liệu qua **giao diện/báo cáo có hỗ trợ**, trong đó S/4HANA dùng cấu trúc inventory như MATDOC và journal ACDOCA theo triển khai; không tự sửa các bảng đó.

### 5.2. MM–FI account determination: bản đồ bút toán

| Transaction key thường gặp | Công dụng thường gặp | Trong ca chính |
| --- | --- | --- |
| **BSX** | Inventory posting cho hàng có định giá | GR tăng inventory và 201 giảm inventory |
| **WRX** | GR/IR clearing | GR có Cr GR/IR, invoice về sau có Dr GR/IR |
| **GBB** | Offsetting entry cho inventory posting như consumption/issue, tùy account modifier | 201 cost center có Dr consumption account |
| **PRD** | Price differences | PO price cao hơn standard price ở GR tạo Dr price difference trong điều kiện ca |
| Các key khác | Ví dụ inventory revaluation, freight, account assignment đặc thù | Không tự suy từ ca chính nếu không dùng |

**OBYC** là transaction tham khảo phổ biến cho automatic account determination trong các hệ ECC/S/4HANA on-premise; mapping thực tế phụ thuộc **chart of accounts, valuation grouping code, valuation class, transaction key, account modifier** và quy trình. **OMJJ** là chỗ tham khảo/kiểm tra movement type và screen/account grouping trong hệ phù hợp. **Không sửa OBYC hoặc OMJJ chỉ để lab cho ra số mong đợi**; cần change request/transport và kiểm thử toàn diện nếu muốn đổi thực tế.

Đối với goods issue **201**, account assignment đến cost center/CO object có thể quyết định chi phí và profit center. Đối với movement **321** quality inspection → unrestricted trong cùng valuation area, **thông thường không có FI value change** khi giá trị định giá không đổi. Nếu hệ thống hoặc đặc thù stock có logic khác, đối chiếu material/accounting documents thực tế, không ép một bút toán bất biến.

### 5.3. Những cấu hình có thể làm kết quả lab khác đi

- Vật tư **không định giá**, valuation class/price control khác, price unit không bằng 1.
- GR vào **GR blocked stock** theo movement khác với GR vào **quality inspection stock**; thời điểm quyền sở hữu/valuation khác.
- **Split valuation**, batch-specific valuation hoặc special stock thuộc chủ khác.
- **Consignment** từ vendor: stock vật lý có thể hiện nhưng thường chưa là stock thuộc sở hữu được định giá của công ty cho đến khi withdrawal/theo policy.
- **Material Ledger/actual costing**, periodic actual price và revaluation cuối kỳ.
- **Negative stock**, transfer between plants/valuation areas, stock in transit và cross-company STO.
- **S/4HANA Universal Journal** với ledgers/currency types khác nhau, FI postings manual/adjustment và posting periods.
- **EWM**: putaway, warehouse task và ERP inventory posting có thể khác thời điểm.

## 6. Chuẩn bị dữ liệu để có thể tái lập

### 6.1. Dữ liệu lab S — standard price

Giả định inventory được định giá theo **standard price 50.000 VND/EA**, không có biến động giá, ML close, receipts/issues khác hoặc foreign currency. Dữ liệu nền QA được chuẩn bị/approved trước; không tự tạo opening balance bằng adjustment thiếu chứng từ.

| Thuộc tính | Giá trị |
| --- | --- |
| Company / plant / SLoc | **1000 / 1000 / 0001** |
| Material | **RM-INV01**, valuated material |
| Valuation class | **3000** — chỉ là mã minh họa; class thực phụ thuộc hệ thống |
| Price control | **S** |
| Standard price | **50.000 VND cho 1 EA** |
| Opening unrestricted stock | **100 EA** |
| Opening QI/blocked/special stock | **0 EA** |
| Opening material valuation | **5.000.000 VND** |
| Opening FI inventory G/L của **phạm vi cô lập** | **5.000.000 VND Nợ** |
| PO / GR quantity | **40 EA** |
| PO net price | **54.000 VND/EA** |
| GR stock type | **Quality inspection**; giả định được phép chuyển 30 EA sang unrestricted trong test |
| Transfer QI → unrestricted | **30 EA** |
| Consumption to cost center | **20 EA** từ unrestricted |
| Input VAT / invoice / freight | **Không xét** trong ca cơ sở |
| FI G/L inventory mock | **156100** — mã minh họa, không quy định bắt buộc |

**Cách cô lập tài khoản:** không mặc định G/L 156100 chỉ chứa RM-INV01. Khi chạy trong SAP QA thật, người kiểm thử phải đối chiếu **toàn bộ material/valuation classes liên kết account** hoặc có **dataset/scoping riêng được chấp thuận**. Giá trị opening FI 5 triệu ở bảng là giả định phạm vi cô lập của bài, không phải yêu cầu dùng tài khoản stock riêng cho một vật tư trong production.

### 6.2. Quy tắc chính của ca học

1. **Opening**: 100 EA unrestricted, 5 triệu valuation và FI inventory.
2. **Goods receipt 101** của 40 EA có định giá vào **QI stock**, không qua GR blocked kiểu chưa định giá; PO price 54.000 nhưng standard price 50.000.
3. **Transfer 321** chuyển 30 EA từ QI sang unrestricted trong **cùng valuation area**; không đổi tổng valuated quantity/value.
4. **Goods issue 201** đưa 20 EA unrestricted đến cost center hợp lệ, ghi consumption theo standard price.
5. **Không ghi supplier invoice** trong ca chính, nên GR/IR còn số dư theo GR.
6. Không có giao dịch giá, FI adjustment hoặc ML settlement cho đến cuối bước chuẩn, nên **quantity, material valuation, FI inventory G/L phải khớp** theo đúng scope.

**Quan trọng:** movement type trong bài là **ví dụ luồng chuẩn thường gặp**, có thể khác hoặc bị giới hạn bởi cấu hình thực tế, QM/EWM và quy trình của tenant. Khi test dùng QA, lấy movement type được solution design phê duyệt.

## 7. Lab S — chạy chứng từ từng bước và tính kỳ vọng

### 7.1. Bước 0: chụp baseline

Trước mọi posting, lưu **stock overview, stock history, material accounting view, material valuation, FI inventory account balance**, company, ledger, date, user, report filter và timestamp.

```text
Số lượng đầu kỳ:
  Unrestricted = 100 EA
  Quality inspection = 0 EA
  Total valuated stock = 100 EA

Giá trị đầu kỳ:
  100 × 50.000 = 5.000.000 VND
  FI inventory account Dr balance = 5.000.000 VND
```

Nếu baseline đã có chênh lệch, **không thực hiện tiếp rồi quy toàn bộ sai khác cho test**. Cần cô lập một material/stock set mới hoặc có working paper giải thích opening difference, vì công thức của bài phụ thuộc starting point.

### 7.2. Bước 1: GR 40 EA vào quality inspection stock

Theo quy trình purchase order, post goods receipt với quantity 40 EA và movement phù hợp, ví dụ **101**, có QM inspection assignment làm hàng vào QI. Sau post, tìm **material document** và nếu vật tư định giá thì tìm **accounting document** liên kết.

```text
PO net = 40 × 54.000 = 2.160.000 VND
Tăng inventory theo standard price
        = 40 × 50.000 = 2.000.000 VND
Price difference so với PO net trong mô hình giả định
        = 2.160.000 - 2.000.000 = 160.000 VND

Ví dụ bút toán GR dưới các giả định:
  Nợ Inventory (BSX)             2.000.000
  Nợ Price difference (PRD)        160.000
      Có GR/IR (WRX)                         2.160.000
```

**Expected sau bước 1:**

| Chỉ tiêu | Giá trị |
| --- | ---: |
| Unrestricted | **100 EA** |
| Quality inspection | **40 EA** |
| Total valuated stock | **140 EA** |
| Material valuation | **7.000.000 VND** |
| FI inventory G/L từ MM | **7.000.000 VND Nợ** |
| GR/IR riêng của ca | **2.160.000 VND Có** |
| PRD riêng của ca | **160.000 VND Nợ** |

**Giải thích:** khoản **160.000 VND** là **price difference**, không cộng vào inventory valuation 7 triệu trong ca **S** này. Nếu actual costing/ML đang áp dụng, price difference có thể được xử lý/reallocate về sau theo kỳ; bài cơ sở giả định chưa thực hiện bước đó.

### 7.3. Bước 2: chuyển 30 EA QI → unrestricted

Trong hệ có QM và stock posting được phép, sau các kết quả/usage decision phù hợp chuyển **30 EA** từ QI sang unrestricted, ví dụ movement **321**. Không bypass QA release chỉ để tạo đủ dữ liệu. Hàng còn **10 EA QI** theo giả định.

```text
Unrestricted mới = 100 + 30 = 130 EA
QI còn lại = 40 − 30 = 10 EA
Total valuated stock = 130 + 10 = 140 EA
Material valuation = 140 × 50.000 = 7.000.000 VND
```

Theo giả định cùng valuation area/valuation type, đây là **stock type transfer không đổi tổng value**, thường không có FI inventory value posting mới. Nếu UI sinh một chứng từ accounting khác do cấu hình/đặc thù, phải đọc thực tế và giải thích, không tự xóa nó.

### 7.4. Bước 3: GI 20 EA từ unrestricted đến cost center

Post goods issue consumption theo movement phù hợp, ví dụ **201**, có cost center hợp lệ và quyền. Quantity tiêu dùng **20 EA** với standard price **50.000 VND/EA**.

```text
GI cost = 20 × 50.000 = 1.000.000 VND

Ví dụ bút toán goods issue:
  Nợ Consumption expense (GBB)  1.000.000
      Có Inventory (BSX)                   1.000.000

Unrestricted còn = 130 − 20 = 110 EA
QI còn = 10 EA
Total = 110 + 10 = 120 EA
Material valuation = 120 × 50.000 = 6.000.000 VND
FI inventory G/L = 5.000.000 + 2.000.000 − 1.000.000
                 = 6.000.000 VND Nợ
```

**Expected sau bước 3:**

| Stock / value | Đầu kỳ | GR 40 | Transfer QI 30 | GI 20 | Cuối kỳ |
| --- | ---: | ---: | ---: | ---: | ---: |
| Unrestricted (EA) | 100 | 0 | +30 | −20 | **110** |
| QI (EA) | 0 | +40 | −30 | 0 | **10** |
| **Total valuated (EA)** | **100** | **+40** | **0** | **−20** | **120** |
| **Material valuation (VND)** | 5.000.000 | +2.000.000 | 0 | −1.000.000 | **6.000.000** |
| **FI inventory from MM (VND)** | 5.000.000 | +2.000.000 | 0 | −1.000.000 | **6.000.000** |

Khoản **GR/IR Có 2.160.000** và **PRD Nợ 160.000** phải được xem **trên G/L khác**, không thêm vào inventory 6 triệu. Việc chưa post invoice là một giả định phục vụ lab, không phải chứng cứ sai AP.

## 8. Lab S — chèn hai dấu hiệu chênh lệch để thực hành chẩn đoán

Giả định người đối chiếu nhận được hai kết quả sau sau bước 3:

- **Stock report A** chỉ lấy **unrestricted 110 EA**, rồi nhân **50.000 VND/EA** để suy “tồn kế toán là **5.500.000 VND**”.
- **FI G/L report B** hiện **6.500.000 VND** cho tài khoản inventory đã được cô lập trong case: ngoài opening, GR và GI đúng, còn có **một dòng FI bổ sung Nợ inventory 500.000 VND** không tìm được material document tương ứng trong scope và cutoff.

Đây là **tình huống điều tra giả định**, không yêu cầu người học thực hiện một bút toán sai vào inventory G/L. Trong nhiều cấu hình, tài khoản inventory bật kiểm soát **post automatically only** hoặc có quy tắc chặn direct FI posting; nếu hệ QA không cho phép, **không mở khóa để tạo dữ liệu lỗi**. Hãy dùng **fixture chứng từ do người quản trị QA cung cấp có phê duyệt** hoặc bảng FI line items mô phỏng để thực hành phân tích nguyên nhân. Nếu khoản 500.000 thực tế là posting hợp lệ của material khác/account scope khác, phải phân loại là **report selection mismatch**, không khẳng định gian lận hay lỗi FI.

### 8.1. Tách lớp chênh lệch, không trừ tổng rồi đoán

```text
Người dùng A tính:
  110 EA unrestricted × 50.000 = 5.500.000 VND

Giá trị vật tư theo total valuated stock:
  (110 EA unrestricted + 10 EA QI) × 50.000
    = 120 × 50.000
    = 6.000.000 VND

FI inventory G/L trên report B:
    = 6.500.000 VND

Tổng chênh giữa FI và phép tính A:
  6.500.000 - 5.500.000 = +1.000.000 VND

Bóc tách:
  +500.000 VND = QI 10 EA bị loại khỏi phép tính A
  +500.000 VND = FI journal/selection ngoài luồng material valuation
  ---------------------------------------------------------------
  +1.000.000 VND = tổng chênh hiển thị ban đầu
```

| Khoản | Quantity effect | Value effect | Bản chất/owner |
| --- | ---: | ---: | --- |
| QI stock chưa được chọn | **10 EA** | **+500.000 VND** | Report selection hoặc stock-type misunderstanding; MM/QM |
| Dòng FI Nợ inventory không nối material doc | **0 EA trong MM** | **+500.000 VND** | Cần xác minh company/ledger/G/L/source; FI/CO hoặc tích hợp |
| **Tổng sai khác so sánh ban đầu** | Không thể biểu diễn một con số lượng hợp lệ cho cả hai khoản | **+1.000.000 VND** | Hai vấn đề khác tầng |

**Điểm học thuật:** không tính “1000.000 / 50.000 = 20 EA thiếu” rồi yêu cầu kho nhập thêm 20 EA. Chỉ có **10 EA stock type QI** là chênh quantity selection; **500.000 VND FI** có thể không liên quan số lượng vật lý.

### 8.2. Cách chứng minh khoản QI 500.000

1. Mở **stock overview** và lọc đúng material/plant/SLoc; lưu cả unrestricted và quality inspection.
2. Tìm **GR 40 EA** và **transfer 321 30 EA** trong material document list.
3. Nếu hệ có QM inspection lot/usage decision, đối chiếu **lot, stock posting và remaining QI 10 EA**.
4. Chứng minh stock tổng **120 EA**, cùng valuation area/price control; material valuation **6 triệu VND**.
5. Chạy lại phép so quantity với **total valuated stock**, không tự chuyển 10 EA QI sang unrestricted nếu chưa được QA phê duyệt.

**Kết luận:** khoản này có thể được giải thích và đóng bằng **sửa scope/report**, không cần bút toán FI.

### 8.3. Cách chứng minh khoản FI 500.000

1. Lấy FI inventory **line items** và accounting documents trong đúng **company 1000, ledger, kỳ, currency, G/L**.
2. Trace **2 triệu GR** và **1 triệu GI** đến **material documents**; kiểm tra 500.000 bổ sung có material reference, source document type hay posting origin nào.
3. Nếu G/L dùng chung nhiều material, kiểm tra dòng 500.000 có thuộc **material khác** hoặc valuation class khác; chuẩn hóa account scope trước khi gọi sai.
4. Nếu thực sự là **FI-only journal vào inventory G/L** không có nguồn MM và bị policy cấm, giữ FI document/year/item, người ghi, ngày, lý do, approval; đánh giá tác động tới báo cáo tồn và audit.
5. Kiểm tra **automatic-posting-only restriction, OBYC/BSX, movement/account determination**, transport gần nhất và các điều chỉnh cuối kỳ.
6. **Không reverse ngay** nếu chưa xác nhận bút toán đó là sai và chưa kiểm tra period, ledger, revaluation, financial statement policy, các chứng từ phụ thuộc.
7. Nếu được FI approver xác nhận cần reverse/adjust, thực hiện **chứng từ hợp lệ** và lưu reference; sau đó đối chiếu lại FI inventory và material valuation.

Ví dụ minh họa **nếu khoản FI 500.000 được phê duyệt đảo vì hạch toán nhầm** (không áp dụng cho adjustment hợp lệ):

```text
FI inventory trước xử lý = 6.500.000 VND Nợ
Reverse/correct FI-only posting = −500.000 VND ở inventory
FI inventory sau xử lý = 6.000.000 VND Nợ

Material valuation = 6.000.000 VND
Reconciled difference = 6.000.000 − 6.000.000 = 0 VND
Total quantity = 120 EA; 110 unrestricted + 10 QI
```

**Điều kiện đóng:** phải có FI reversal/adjustment document đúng quyền, material valuation report, stock report và reviewer sign-off. Nếu hóa ra đây chỉ là **FI reporting scope mismatch**, cách sửa là **sửa filter/mapping**, không được reverse posting đúng.

## 9. Bảng đối chiếu theo giai đoạn và evidence

| Mốc | Unrestricted EA | QI EA | Total EA | Material valuation VND | FI inventory đúng từ MM VND |
| --- | ---: | ---: | ---: | ---: | ---: |
| Opening | 100 | 0 | 100 | 5.000.000 | 5.000.000 |
| Sau GR 40 vào QI | 100 | 40 | 140 | 7.000.000 | 7.000.000 |
| Sau 321 chuyển 30 | 130 | 10 | 140 | 7.000.000 | 7.000.000 |
| Sau 201 issue 20 | **110** | **10** | **120** | **6.000.000** | **6.000.000** |
| Report B có FI-only 500.000 | 110 | 10 | 120 | 6.000.000 | **6.500.000** |
| Sau xử lý đúng khoản FI 500.000, nếu được duyệt | 110 | 10 | 120 | **6.000.000** | **6.000.000** |

**Không nhân đôi PRD**: 160.000 VND thuộc tài khoản price difference trong ca S, không là inventory valuation 6 triệu. **Không nhân đôi GR/IR**: credit 2.160.000 VND là số dư công nợ tạm của receipt với invoice chưa ghi nhận, không là phần tồn bổ sung.

### 9.1. Bản mẫu working paper

```text
RECON_ID: INV-FI-1000-RM-INV01-2027-03
Environment: SAP QA; company 1000; plant 1000; SLoc 0001
Material: RM-INV01; base UoM EA; valuation area 1000
Price control S; standard 50.000 VND/EA; price unit 1
Ledger: <đọc từ hệ>; local currency VND
Cutoff posting date: 31/03/2027

Opening total quantity: 100 EA
  GR 40 EA / material document: <số thực>
  QI to unrestricted 30 EA / material document: <số thực>
  GI to cost center 20 EA / material document: <số thực>

Ending unrestricted: 110 EA
Ending QI: 10 EA
Ending company-owned valuated stock: 120 EA
Material valuation: 6.000.000 VND

FI opening inventory G/L: 5.000.000 VND Dr
FI GR posting: +2.000.000 VND
FI GI posting: −1.000.000 VND
FI-only/other-scope posting under investigation: +500.000 VND
FI reported closing: 6.500.000 VND Dr

Initial naive gap: 6.500.000 − 5.500.000 = 1.000.000
Stock scope QI correction: +500.000
Remaining G/L-to-valuation difference: +500.000
Exception ID/status/owner: <ghi khi điều tra>
Root cause: <chỉ xác nhận khi có chứng từ và approval>
Evidence: <stock, material docs, accounting docs, G/L, OBYC, approval>
Recheck: <same scopes/variant and key date>
```

## 10. Từng loại sai lệch cần bắt đầu ở báo cáo nào?

| Câu hỏi | Công cụ/báo cáo tham khảo | Đọc gì? |
| --- | --- | --- |
| Tồn từng stock type là bao nhiêu? | **MMBE** hoặc Fiori Stock Overview | Plant/SLoc, unrestricted, QI, blocked, batch, special stock |
| Tồn tại ngày quá khứ? | **MB5B** nếu được hỗ trợ, báo cáo stock at posting date phù hợp | Date/period, opening/receipts/issues/closing, special stock scope |
| Movement nào đã tăng/giảm quantity? | **MB51**, Material Document List, Display Material Document | Movement type, qty/UoM, plant/SLoc, posting date, reversal, reference |
| Giá trị stock và G/L có khớp không? | **MB5L** nếu khả dụng, inventory valuation/reconciliation reports | Valuation area, inventory accounts và value |
| Material price control/price unit? | **MM03** hoặc Display Material | S/V, standard/MAP, price unit, valuation class/type |
| Material Ledger/actual cost? | **CKM3N** hoặc app price analysis/Material Ledger | Receipts/issues, price differences, ML closing/currency layers |
| FI inventory G/L chứa gì? | **FAGLL03**, **FBL3N**, Display G/L Line Items hoặc Journal Entry Analyzer | Company, ledger, G/L, posting dates, amount, document source |
| Accounting document của movement? | **FB03** hoặc Display Journal Entries | BSX/GBB/WRX/PRD, accounting keys, debit/credit, reference |
| GR/IR mua hàng? | **ME23N/PO history**, invoice documents, GR/IR monitor | Receipt vs invoice và WRX balance; không nhầm inventory |
| QM stock/lot? | Inspection lot/UD apps, các giao diện QA phù hợp | GR QI, posting decision và batch/inspection status |
| Account determination? | **OBYC** trong hệ phù hợp, configuration display | Valuation class, key BSX/GBB/PRD/WRX, account modifier |
| Movement-account influence? | **OMJJ** trong hệ phù hợp, design specs | Movement type, quantity/value update, account grouping |
| Không có FI doc dù movement đã tạo? | Material document accounting reference, posting status và logs | Non-valuated stock, update error, accounting-relevant logic |

Transaction mã cũ có thể không khả dụng hoặc được thay bằng **SAP Fiori apps** trong S/4HANA. Khi không có MB5L/MB5B, dùng **report có scope và reconciliation logic tương đương** trong hệ được triển khai; không dùng kết quả một truy vấn bảng tùy tiện làm thay thế kế toán.

### 10.1. Bằng chứng tối thiểu của một ca inventory–FI

- Material number, company/plant/valuation area, date, stock type, valuation type, batch, base UoM và report filters.
- Opening/closing quantity, material movement list với **material document/year/item** và **reversal links**.
- Material price control, price/price unit và valuation data theo kỳ.
- Inventory G/L list cùng company, ledger, currency, fiscal period, account, posting date và FI document/year/line.
- **Join table** mapping material document → accounting document và phân loại BSX/GBB/WRX/PRD.
- Chênh theo từng lớp (quantity scope, valuation, FI-only), owner, root cause verified/unverified và approved correction.
- Snapshot trước/sau, timestamps, proof of reviewer/close sign-off.

## 11. Truy nguyên theo source-to-posting với từng movement type

| Movement type thường gặp | Tình huống | Tác động thông dụng | Điều cần kiểm chứng |
| --- | --- | --- | --- |
| **101** | GR cho PO hoặc sản xuất theo ngữ cảnh | Tăng stock; có thể tạo FI valuation | Stock type, account assignment, price control, GR/IR nếu mua |
| **102** | Reversal 101 | Đảo lượng/value theo chứng từ gốc | Đúng reversal reference và kỳ |
| **201** | GI cho cost center | Giảm valuated stock; tăng consumption expense | Cost center, GBB/BSX, giá trị issue |
| **261** | GI cho production/process order | Giảm component stock; actual cost vào order | Production order, quantity, cost object |
| **262** | Reversal 261 | Đảo component issue | Trace original order/movement |
| **321** | QI → unrestricted | Thường đổi stock type cùng valuation, không đổi tổng value | QM decision, material doc, account postings nếu có |
| **322** | Unrestricted → QI | Tăng QI, giảm unrestricted | Không nhầm stock block với mất quantity |
| **343/344** | Blocked ↔ unrestricted | Chuyển stock status | Valuated stock scope và ảnh hưởng movement thực tế |
| **311** | SLoc transfer trong plant | Đổi vị trí, tổng plant thường không đổi | Đừng đếm 1 lần xuất + 1 lần nhập như double movement tổng plant |
| **301** | Transfer plant-to-plant | Có thể đổi valuation area và FI theo thiết kế | Plant ownership, price, currencies |
| **601** | Goods issue bán hàng | Giảm inventory, thường ghi COGS | Delivery PGI, FI, sales flow |
| **602** | Reversal 601 | Đảo PGI/COGS trong điều kiện được phép | Billing dependencies và reversal status |
| **701/702** | Physical inventory difference | Tăng/giảm stock và FI theo định khoản phù hợp | Count document, approval, difference reason |
| **561** | Initial stock entry khi triển khai | Tạo số lượng/giá trị đầu theo quy trình | Không dùng làm giải pháp tùy tiện cho lệch hiện hữu |

**Lưu ý về blocked stock:** **blocked stock trong inventory management** khác **GR blocked stock theo luồng movement 103/105**, và khác **restricted batch status** trong batch management. Quyền sở hữu và thời điểm valuation có thể khác nhau. Không lấy tất cả blocked quantity nhân standard price nếu scope chưa xác nhận.

## 12. Lab V — moving average price và ảnh hưởng tới định giá

Đây là **ca độc lập** với Lab S; không gộp dữ liệu vào RM-INV01. Material **RM-MAP01**, company/plant **1000**, price control **V**, price unit 1, local VND, không có ML settlement/negative stock/invoice differences/freight/foreign currency khác.

### 12.1. Dữ kiện và expected

| Diễn biến | Quantity | Value VND | Moving average price VND/EA |
| --- | ---: | ---: | ---: |
| Opening | 100 EA | 5.000.000 | 50.000 |
| GR 20 EA @55.000 VND/EA | +20 EA | +1.100.000 | Tính lại |
| Sau GR | **120 EA** | **6.100.000** | **50.833,333…** |
| GI tiêu dùng 30 EA | −30 EA | **−1.525.000** theo mô hình | Giá MAP x quantity, có rounding nếu có |
| Sau GI | **90 EA** | **4.575.000** | **50.833,333…** trước các điều chỉnh khác |

```text
MAP sau GR
= (100 × 50.000 + 20 × 55.000) / (100 + 20)
= (5.000.000 + 1.100.000) / 120
= 6.100.000 / 120
= 50.833,333333... VND/EA

Issue value 30 EA theo MAP giả định không làm tròn trung gian
= 30 × 6.100.000 / 120 = 1.525.000 VND

Closing quantity = 120 − 30 = 90 EA
Closing material value = 6.100.000 − 1.525.000 = 4.575.000 VND
```

**Điểm khác S:** nếu người kiểm thử giữ nguyên opening standard **50.000** và nhân closing 90 EA thì ra **4.500.000 VND**, tức thấp hơn material valuation đúng **75.000 VND**. Đây là **lỗi dùng sai giá**, không phải thất thoát 1,5 EA. Trong SAP thực tế, phải đọc actual MAP/local value và rounding/price unit; nếu invoice verification cập nhật moving price, cần tính lại sau mỗi giao dịch liên quan.

### 12.2. Đối chiếu FI cho V

Ở mô hình đơn giản không có price differences/ML settlement:

```text
FI inventory opening = 5.000.000
GR inventory debit = +1.100.000
GI inventory credit = −1.525.000
FI closing inventory = 4.575.000 VND

Material valuation closing = 4.575.000 VND
Difference = 0 VND
```

Đừng áp dụng cấu trúc **PRD 160.000** của Lab S cho Lab V một cách cơ học. Với MAP, chênh giữa giá nhập và giá hiện tại thường điều chỉnh value/MAP theo điều kiện; khi stock âm, thiếu quantity, có invoice price differences hoặc Material Ledger, cách posting phụ thuộc config và phải đọc FI docs.

## 13. Lab split valuation — quantity bằng nhau nhưng value khác

**Ca độc lập khác:** cùng material có hai valuation types hợp lệ tại plant 1000:

| Valuation type | Quantity | Unit valuation | Stock value |
| --- | ---: | ---: | ---: |
| Type A | **50 EA** | **50.000 VND/EA** | **2.500.000 VND** |
| Type B | **50 EA** | **60.000 VND/EA** | **3.000.000 VND** |
| **Tổng** | **100 EA** | **Không có một unit price chung bắt buộc** | **5.500.000 VND** |

Nếu người dùng nhìn **100 EA × 50.000 = 5.000.000 VND**, sẽ báo chênh **500.000 VND** dù material valuation **5.500.000** và FI stock đúng. Cần **cộng giá trị từng valuation type**, rồi so với G/L accounts liên quan. Trong triển khai có split valuation, mỗi valuation type có thể được liên kết với valuation class/price riêng. Nếu không có hỗ trợ split valuation trong tenant, dùng case này làm bài tính và phân tích scope, không bật split valuation production để thử.

## 14. Vị trí của Material Ledger, actual costing và price change

### 14.1. Vì sao cuối tháng lại lệch so với giá GR ban đầu?

Với thiết kế dùng Material Ledger/actual costing, **price differences** phát sinh trong mua hàng, sản xuất hoặc invoice có thể được phân bổ/revaluated theo quy tắc **periodic unit price** và settlement cuối kỳ. Khi ấy:

- Tổng stock value tại ngày sau closing **có thể khác số quantity × standard price trước closing**.
- Có posting vào **inventory, consumption, price differences** và ledger/currency theo nguyên tắc đang áp dụng.
- Báo cáo **CKM3N/material price analysis** giúp theo dấu opening, receipts, consumption, differences và closing/actual price.
- FI balance và Material Ledger valuation phải đối chiếu **cùng ledger, currency type, valuation view và kỳ**.
- Không loại mọi FI revaluation posting vì “không có material document mới” — có thể có **posting hợp lệ từ ML closing**. Phải đọc source/reference và chính sách hạch toán.

**Không gán mọi lệch FI-only vào lỗi manual posting.** Các journal hợp lệ như inventory revaluation, valuation allowance hoặc closing adjustment có thể được hạch toán ở **tài khoản/phạm vi riêng** theo policy; việc ghép sai tài khoản vào inventory reconciliation cũng tạo ra sai khác báo cáo.

### 14.2. Price change trong kỳ

Nếu material price được điều chỉnh hợp lệ, ví dụ qua **MR21** trong một số hệ (nếu có quyền), có thể tạo điều chỉnh valuation/FI. Người thực hành phải ghi **valid-from, posting date, accounting document, price unit và impact**. Không sửa giá định mức/moving average trực tiếp để “sửa lỗi tồn”. Trong các dự án sử dụng actual costing hay standard cost release, có thể cần quy trình **cost estimate release/period closing** riêng.

### 14.3. Multi-currency/parallel ledgers

Một material có local VND nhưng group currency khác; cùng một lượng **120 EA** có thể có **nhiều giá trị currency**. So sánh G/L thuộc ledger A/currency type 10 với Material Ledger report currency type khác sẽ sai dù không có defect. Chỉ so after **scope/valuation view alignment**, rồi mới đánh giá exchange rate differences hoặc account mismatch.

## 15. Ngoại lệ liên phân hệ tác động đến tồn và FI

| Nguồn | Triệu chứng | Kiểm tra theo lớp |
| --- | --- | --- |
| **MM Purchasing** | GR có, invoice chưa có, GR/IR còn credit | Không tự coi GR/IR là inventory mismatch; đối chiếu GR và IR |
| **MM Invoice Verification** | Invoice price cao hơn PO hoặc price differences | Price control S/V, MAP/PRD, tax, freight và FI docs |
| **SD Delivery/PGI** | Delivery có nhưng SAP stock chưa giảm | PGI status/material doc, không suy từ picking |
| **PP Production** | Reservation/confirmation có nhưng component stock chưa giảm | 261/262, order actual costs và backflush job |
| **QM** | Vật tư còn QI, blocked hoặc restricted | Stock type/inspection lot/UD/batch vs usable stock |
| **EWM/WM** | EWM putaway xong nhưng ERP stock khác | Warehouse tasks, ERP goods movements, queue/application logs |
| **Inter-plant STO** | Xuất tại plant A, plant B chưa nhận | Stock in transit, movement chain, valuation area |
| **Physical inventory** | Biên bản đếm khác số ERP, có adjustment | Count document, 701/702 hoặc movement tương ứng, FI adjustments |
| **FI/CO** | G/L thay đổi mà quantity không thay đổi | Valuation/ML/price change, FI journal source và account selection |
| **Bank/payment** | Supplier invoice chưa trả nhưng hàng đã có | AP payment là luồng khác; không dùng bank reconciliation thay stock valuation |
| **Custom enhancement/integration** | Movement post không đồng bộ, account/valuation bị derivation sai | Application logs, queue, IDoc/API, BAdI, ABAP và document references |

Để đánh giá **root cause**, phân biệt **điểm gây sai khác** với **biểu hiện**: stock thiếu trên MMBE do chưa GI/GR từ EWM có thể bắt nguồn từ queue, không phải từ OBYC. Ngược lại, material movement đầy đủ nhưng FI account sai có thể do account determination/valuation setup, không phải do kho nhập nhầm quantity.

## 16. Quy trình chẩn đoán từng bước với quyền và bằng chứng

### 16.1. Pha A — Số lượng

1. Xác minh **vật tư, plant/SLoc, posting date và stock type**, gồm batch/valuation type/special stock có liên quan.
2. Lấy **opening stock** theo key date, movement history và closing; tính `opening + receipts − issues ± transfers`.
3. Ghép từng movement với **material document/year/item**, movement type, quantity, base UoM, reversal và tham chiếu PO/delivery/order.
4. Nếu số lượng bị lệch, xác định **chứng từ nào chưa có, chờ interface hoặc đã reverse**, rồi kiểm tra EWM/QM/PP/SD theo nguồn.
5. Không tự tạo 701/702 hoặc 561 để làm báo cáo khớp trước khi có **physical inventory document/approval**.

### 16.2. Pha B — Material valuation

1. Đọc accounting view: price control, valuation class/type, valuation area, price unit và **price áp dụng tại thời điểm**.
2. Lấy material valuation theo đúng stock scope/key date, kiểm tra **standard vs MAP vs ML actual costing**.
3. Tìm transaction tạo price differences hoặc price changes; không lẫn **WRX/PRD** với inventory value.
4. Với split valuation, tính **từng valuation type**, không lấy một unit price bình quân tự suy.
5. Lưu kết quả value bridge: opening value, GR/GI/transfer/revaluation, ending value và các posting differences.

### 16.3. Pha C — FI inventory G/L

1. Xác định **tập tài khoản G/L tồn kho** theo valuation class/account determination, company/ledger và policy; không lấy một tài khoản có material khác nếu bài yêu cầu material-specific.
2. Lấy FI opening + line items đến key date, cùng currency type và quy ước Nợ/Có.
3. Map các FI entries đến **material documents** và phân nhóm **inventory, consumption, GRIR, PRD, ML/revaluation, FI-only/unknown**.
4. So **FI stock-account balance** với **material valuation** sau khi đã kiểm chứng scope. Ghi **reconciling items** từng chứng từ, không chỉ một delta tổng.
5. Với entry không có material reference, xác định có **revaluation hợp lệ, posting khác nguồn, chart of accounts mapping hoặc manual journal**; không gán ngay là lỗi.
6. Thực hiện correction theo quyền nếu kết luận cần sửa; recheck cả **quantity, material value, FI GL và account allocation**.

### 16.4. Pha D — Kết luận

```text
Recon layer 1: Material quantity
  Unrestricted + QI + blocked/other in-scope stock
  vs. movement roll-forward at same key date

Recon layer 2: Material valuation
  In-scope valuated quantity × correct price/method
  vs. material stock value / ML value

Recon layer 3: FI inventory
  FI beginning + inventory postings ± approved revaluations
  vs. material valuation in same scope/ledger/currency

Reconciling item:
  ID, difference sign/value, source/target keys,
  verified cause OR hypothesis, owner, due date, risk,
  action/approval, proof of recheck and closure
```

## 17. Phân loại root cause và hướng xử lý

| Loại chênh | Dấu hiệu | Bằng chứng cần | Hướng xử lý hợp lệ |
| --- | --- | --- | --- |
| **Stock type selection** | Chỉ unrestricted khác total | Stock report QI/blocked/batch, material docs | Chỉnh scope báo cáo; không thay stock khi không có QA authorization |
| **Unit conversion** | Lệch đúng hệ số EA/BOX hoặc KG | Material master alternative UoM và movement UoM | Chuẩn hóa về base UoM; sửa master theo change control nếu sai |
| **Timing / cutoff** | Chứng từ xuất hiện kỳ sau hoặc backdate | Posting date, document date, FI period, movement history | Re-run cùng cutoff; FI close adjustment chỉ theo policy |
| **Missing/reversed movement** | Kho vật lý có nhưng SAP chưa GR hoặc đã reverse | EWM/WM log, material document, movement status | Hoàn tất/đảo theo chứng từ có quyền; tránh double posting |
| **Price control S/V mismatch** | Quantity khớp nhưng value khác đơn giá người dùng tính | Accounting view, PO/IR/PRD, MAP/price changes | Sửa phép tính hoặc cấu hình theo approved design |
| **Split valuation** | Cùng material nhưng nhiều giá | Valuation types, price/value từng type | Cộng đúng type, account scope |
| **ML actual costing** | Value thay đổi sau closing | CKM3N/ML run, valuation/ledger, FI docs | Đối chiếu closing postings; không đảo posting hợp lệ |
| **OBYC/account determination** | FI journal vào inventory G/L sai | Valuation class, BSX/GBB/PRD/WRX mapping, transport | Change request/config fix + corrections có quyền |
| **FI-only item** | Stock value 6 triệu, G/L 6,5 triệu | FI doc, posting origin, approval, journal line | Xác minh hợp lệ; reverse/adjust nếu sai và được duyệt |
| **G/L report scope** | G/L có các material/tài khoản khác | GL details, valuation class/account map | So đúng nhóm account/material, không post journal |
| **Foreign currency/ledger** | Cùng quantity, khác currency value | Currency type, ledger, FX rate, ML | Chuẩn hóa báo cáo và giải thích currency valuation |
| **Special stock ownership** | Hàng consignment hiện ở kho nhưng không thuộc valuation | Special stock indicator, owner, movement | Tách non-owned vs owned stock |
| **Integration/queue** | WM/EWM khác SAP IM, missing FI | Queue/log, material doc, FI reference | Technical RCA, reprocess an toàn, idempotency |

**Root cause chỉ được xác nhận khi chứng cứ hỗ trợ.** Nếu chưa biết vì sao có FI-only 500.000, ghi **Investigating** với owner, deadline, hypotheses và evidence; không “giải thích” bằng một nguyên nhân chưa được chứng minh.

## 18. Mẫu defect/exception liên phân hệ

```text
Issue ID: INV-RECON-2027-03-001
Scope: Company 1000, plant 1000, material RM-INV01,
       valuation area 1000, ledger <thực tế>, local VND
Cutoff: 31/03/2027
Observed:
  Stock overview unrestricted = 110 EA
  Stock overview QI = 10 EA
  Total valuated stock = 120 EA
  Material valuation = 6.000.000 VND
  FI inventory G/L = 6.500.000 VND
  Naive difference = +1.000.000 VND
Analysis:
  +500.000: QI excluded from naive stock estimate — verified by stock docs
  +500.000: FI line without in-scope material doc — under investigation
Evidence:
  Stock report variant, GR/321/201 docs, FI journal list,
  MM03 price control S, account mapping, timestamps
Risk:
  Potential inventory G/L overstatement 500.000 if posting is invalid
Owner: FI GL + MM Inventory; secondary: CO/ABAP if needed
Next action:
  Trace FI journal source and chart-of-accounts mapping,
  assess ML/revaluation and other materials, obtain approval before correction
Status: Investigating; not Resolved
Recheck:
  Expected after valid correction / scope alignment: material valuation
  6.000.000 = in-scope inventory FI 6.000.000; total stock 120 EA
```

Một **exception còn mở** có thể được quản lý qua kỳ kế tiếp nếu có chủ sở hữu và phê duyệt risk; không đánh dấu `Resolved` chỉ vì đã biết “sai 500.000” nhưng chưa xác minh nguồn và quyết định xử lý.

## 19. Ma trận kiểm thử/UAT cho cấu hình và truy nguyên sai lệch

| ID | Ca kiểm thử | Expected theo phạm vi và giả định |
| --- | --- | --- |
| **TC01** | Baseline RM-INV01 100 EA @50.000 | Quantity 100 EA, material valuation/FI stock 5 triệu |
| **TC02** | GR 40 EA @PO 54.000 vào QI, price control S | Stock +40 QI, inventory Dr 2 triệu, PRD Dr 160.000, GRIR Cr 2,16 triệu |
| **TC03** | Sau GR chỉ đọc unrestricted | Thấy 100 EA nhưng total 140; không kết luận thiếu 40 EA |
| **TC04** | Transfer 321 QI→unrestricted 30 EA | Unrestricted 130, QI 10, total 140, valuation 7 triệu |
| **TC05** | GI 201 20 EA to cost center | Unrestricted 110, QI 10, total 120, consumption Dr 1 triệu / inventory Cr 1 triệu |
| **TC06** | Sau GR+321+201 đối chiếu full scope | Material valuation và FI inventory từ MM đều 6 triệu |
| **TC07** | PO price 54.000 so standard 50.000 | PRD 160.000 tách riêng; không cộng PRD vào inventory ca S |
| **TC08** | GR/IR chưa invoice | GRIR còn credit 2,16 triệu, không gọi là stock discrepancy |
| **TC09** | Stock overview chỉ lấy unrestricted 110 EA | Phát hiện thiếu 10 EA QI trong selected scope |
| **TC10** | So naive value 5,5 triệu với FI 6,5 triệu | Tổng gap 1 triệu tách thành stock selection 500k và FI 500k |
| **TC11** | Có extra FI posting 500k giả định trong fixture | Xác minh accounting source và policy; không tự tạo manual stock journal |
| **TC12** | Extra FI 500k thuộc material khác/account chung | Phân loại report scope mismatch, không reverse FI posting hợp lệ |
| **TC13** | Extra FI 500k được xác nhận là sai và duyệt reverse | Fi stock trở về 6 triệu, có reversal/evidence và reviewer sign-off |
| **TC14** | Một báo cáo dùng date hiện tại, một báo cáo dùng 31/03 | Phát hiện cutoff mismatch, re-extract thống nhất |
| **TC15** | GR 101 bị reversal 102 có reference | Material quantity/value và FI ròng điều chỉnh đúng kỳ |
| **TC16** | GI 201 không có cost center hợp lệ | Validation/account assignment theo cấu hình, không post FI sai |
| **TC17** | QM chưa release 10 EA | Không tự chuyển QI thành unrestricted để làm số khớp |
| **TC18** | Blocked stock và GR blocked stock được so cùng một nhãn | Phân biệt valuation/ownership, không định giá theo tên gọi |
| **TC19** | Price unit khác 1 | Tính đúng value = price/price unit × qty, có rounding |
| **TC20** | Purchasing UoM BOX, base UoM EA | Conversion phù hợp, không cộng BOX với EA trực tiếp |
| **TC21** | RM-MAP01 100@50k + 20@55k | MAP 50.833,333..., total 120 EA/6,1 triệu |
| **TC22** | RM-MAP01 xuất 30 EA | Consumption 1,525 triệu, cuối 90 EA/4,575 triệu theo giả định |
| **TC23** | Người dùng nhân MAP stock 90 × 50k | Chênh 75k do dùng sai price; không tạo stock adjustment |
| **TC24** | Split valuation 50@50k + 50@60k | Quantity 100 EA, material valuation 5,5 triệu |
| **TC25** | Consignment vendor stock trong kho | Chỉ tính inventory thuộc sở hữu/valuation của company theo policy |
| **TC26** | Stock chuyển 311 giữa SLoc cùng plant | Tổng plant không đổi; không tính double issue/receipt |
| **TC27** | Stock transfer qua valuation area/plant | Check FI postings, valuation area và stock in transit theo movement chain |
| **TC28** | SD delivery trước PGI | Không giảm inventory/COGS chỉ vì delivery được tạo |
| **TC29** | SD PGI movement 601, rồi 602 hợp lệ | Net inventory/COGS khớp sau reversal, đúng dependencies |
| **TC30** | PP order confirmation nhưng chưa 261 GI | Không tự giảm component inventory khi GI chưa post, trừ backflush đã diễn ra |
| **TC31** | EWM putaway xong, ERP inventory posting còn kẹt | Lấy queue/material document; không post GR lần hai khi chưa rõ commit |
| **TC32** | ML/actual costing close tạo revaluation | Reconcile value theo ML/ledger/currency, không gán ngay FI-only là lỗi |
| **TC33** | FI account mapping BSX/GBB/PRD/WRX sai sau transport | Chứng minh origin và impact, sửa config có approval + regression |
| **TC34** | Inventory valuation report khác G/L vì 2 ledgers | Không cộng hai ledgers; chuẩn hóa company/accounting principle/currency |
| **TC35** | Physical count lệch 5 EA | Chỉ post difference theo count document, movement/approval đúng |
| **TC36** | Material giá S nhưng actual FI issue giá khác do config | Xác minh FI doc, price unit, ML/revaluation trước khi báo defect |
| **TC37** | Inventory G/L có journal không có material reference | Xác minh adjustment policy, ML, manual posting, other source và approvals |
| **TC38** | FI period đã khóa nhưng backdated movement được đề nghị | Không lách khóa kỳ; xử lý theo finance close approval |
| **TC39** | Một material doc có nhiều accounting lines | Tổng FI theo BSX/GBB/PRD/WRX đúng, không lấy một line làm toàn bộ value |
| **TC40** | Exception còn 500k chưa rõ nguồn | Giữ Investigating, owner/risk/due, chưa sign-off Resolved |

**Lưu ý:** các giá trị cụ thể của TC01–TC13 dựa trên **Lab S**, TC21–TC23 trên **Lab V**, TC24 trên **split valuation case**. Các ca là **độc lập khi có dữ liệu riêng**; không cộng dồn các phép tính giữa các lab.

### 19.1. Mẫu biên bản UAT cho TC10–TC13

```text
Test cycle: UAT-INVENTORY-01
Test case(s): TC10, TC11, TC12, TC13
Environment: SAP QA
Scope: company 1000, plant 1000, SLoc 0001
Material: RM-INV01; valuation area 1000; price control S
Currency/ledger: VND / <ledger actual>
Key date: 31/03/2027

EXPECTED
- Unrestricted = 110 EA; QI = 10 EA; total = 120 EA
- Material valuation = 6.000.000 VND
- FI inventory from MM = 6.000.000 VND
- If report has FI-only +500.000:
  FI reported = 6.500.000 VND
- Naive unrestricted value = 5.500.000 VND
- Initial visible difference = 1.000.000 VND
- Scope correction for QI = 500.000 VND
- Remaining FI-vs-material difference = 500.000 VND

ACTUAL
- Stock report IDs/filters: <record>
- Material docs + fiscal years/items: <record>
- Material valuation report/date: <record>
- FI journal entries/ledger/currency: <record>
- PRD/WRX/GBB mappings: <record>
- Approved correction/reversal: <if applicable>
- Retest numbers and delta: <record>

DECISION
- TC10: PASS when variance bridge is reproduced
- TC11: PASS when source of FI line is properly investigated/documented
- TC12: PASS only if other-material scope is proven by source documents
- TC13: PASS only if approved correction/reversal posted and recheck is valid
- Evidence/reviewer/date: <record>
```

## 20. Bài thực hành độc lập và đáp án

### 20.1. Đề bài

**Không sử dụng số liệu Lab S hoặc V** cho bài này. Một material thành phẩm **FG-LAB02** ở plant 2000, local currency VND, được định giá theo **standard price 80.000 VND/EA**, price unit 1, không có split valuation/ML close/price change. Đầu kỳ có **200 EA unrestricted**, không có QI. Trong kỳ:

- GR sản xuất **50 EA** vào unrestricted và đã post với valuation 80.000 VND/EA.
- GI bán hàng **120 EA** qua PGI hợp lệ, COGS theo standard price.
- Cuối kỳ QM chuyển **30 EA** từ unrestricted sang quality inspection bằng movement phù hợp và không đổi tổng valuation.
- Báo cáo FI inventory G/L của **phạm vi đã cô lập** có opening **16.000.000 VND Nợ**, GR **+4.000.000**, GI **−9.600.000**, **không có FI posting khác**.
- Người đối chiếu chỉ nhìn unrestricted và báo số lượng tồn “thiếu 30 EA”.

Yêu cầu:

1. Tính unrestricted, QI, total valuated quantity cuối kỳ.
2. Tính material valuation cuối kỳ.
3. Tính FI inventory closing và reconciliation delta.
4. Trình bày lý do “thiếu 30 EA” không phải tự động là mất hàng hoặc thiếu FI.
5. Chỉ rõ ít nhất ba chứng cứ cần lưu trước khi đóng issue.

### 20.2. Đáp án

```text
Unrestricted before QI transfer
= 200 + 50 − 120 = 130 EA

QI transfer = 30 EA
Unrestricted closing = 130 − 30 = 100 EA
QI closing = 30 EA
Total valuated closing = 100 + 30 = 130 EA

Material valuation
= 130 × 80.000 = 10.400.000 VND

FI inventory closing
= 16.000.000 + 4.000.000 − 9.600.000
= 10.400.000 VND Nợ

FI vs material valuation delta = 10.400.000 − 10.400.000 = 0
```

**Chẩn đoán:** nếu người dùng chỉ đọc **100 EA unrestricted**, trong khi hệ thống còn **30 EA QI**, thiếu 30 EA là **khác biệt stock type/report selection**. Hệ không thiếu hàng nếu QI có nguồn gốc hợp lệ và 130 EA total khớp roll-forward. Không cần FI journal để ép số; phải giữ trạng thái QI cho đến khi QM quyết định.

**Evidence:** stock overview tại cut-off theo stock type; production GR material/accounting document; SD PGI material/accounting document và COGS; QI transfer/material document và nếu có inspection lot/UD; FI inventory line-item report; material price view và report scope. Reviewer chỉ đóng issue khi document flow và FI value cùng scope đã được kiểm chứng.

## 21. Quyền, phân công xử lý và bảo toàn audit trail

| Vai trò | Việc phụ trách | Bằng chứng đóng |
| --- | --- | --- |
| **Warehouse / MM Inventory** | Xác định actual quantity, movement, SLoc, batch, special stock và count | Material docs, stock report, physical count |
| **QM** | Inspection status, QI posting, blocked/restricted batch release | Inspection lot, results, UD, stock posting |
| **MM Purchasing / AP** | PO GR/IR, invoice, price differences | PO history, invoice/FI, GR/IR reconciliations |
| **FI/GL** | G/L inventory, ledger, accounting docs, journals, cutoff và approval | FI line items, reversal, close policy |
| **CO/Costing** | Price control, cost objects, actual costing/ML, variance | Material price analysis, order costs, settlement |
| **SD / PP** | PGI/return và production movements | Delivery/order flow, GI/GR docs |
| **ABAP / Basis / Integration** | Material–FI document link, logs/queues, enhancement và update errors khi có dấu hiệu | Technical logs, fix, retest, job/queue evidence |
| **Independent reviewer** | Chấp nhận nguyên nhân, kiểm chứng số và phê duyệt hoặc escalations | Signed working paper, approved corrections |

Không cho phép một người vừa **tạo movement giả**, vừa **điều chỉnh FI**, vừa **duyệt reconciliation** đối với khoản trọng yếu nếu chính sách SoD yêu cầu tách quyền. Không dùng adjustment stock/G/L để che sự khác biệt ở **kho vật lý, data entry, QM status** hoặc **tài khoản sai**.

## 22. Tiêu chí nghiệm thu và hồ sơ nộp lab

Bài thực hành được xem là hoàn tất khi có thể chứng minh:

1. **Quantity roll-forward** khớp: đầu 100 + GR 40 − GI 20 = **120 EA**, gồm **110 unrestricted + 10 QI** trong Lab S; có material docs và trạng thái stock.
2. **Price control S** được kiểm chứng: inventory **6.000.000 VND** ở cuối ca, **PRD 160.000** và **GR/IR 2.160.000** là các tài khoản/luồng khác, không cộng nhầm.
3. FI stock G/L **6.500.000** trên report tình huống được bóc tách thành **6.000.000 valuation** cộng **500.000 pending FI source**; khoản cuối chỉ được reverse nếu chứng minh sai và có approval.
4. **Ảnh hưởng do stock type** được giải quyết bằng báo cáo/selection; **không chuyển 10 EA QI sang unrestricted** chỉ để “sửa” số.
5. Có mapping **material document ↔ accounting document**, OBYC/valuation class, ledger/currency và kỳ hạch toán.
6. Có testcase **MAP 90 EA = 4.575.000 VND** và split valuation **100 EA = 5.500.000 VND**, thể hiện hiểu sự khác nhau giữa quantity và unit valuation.
7. Mọi difference có **ID, owner, verified cause hoặc hypothesis, risk, due date, action và proof of recheck**.
8. Evidence được lưu theo kỳ/scope/version, có reviewer độc lập; không phát sinh sửa database hoặc FI/MM posting thiếu phê duyệt.

**Hồ sơ nộp:** setup/master/config baseline; report stock theo stock type và key date; movement roll-forward; material valuation/price analysis; FI inventory G/L line items; tài khoản BSX/GBB/WRX/PRD theo mapping thực; bảng bridge giải thích chênh 1 triệu (500k QI + 500k FI source) và tình trạng xử lý; chứng từ reversal/adjustment nếu có; bảng UAT và sign-off. Giá trị cốt lõi của lab không nằm ở việc làm mọi báo cáo **bằng nhau bằng mọi giá**, mà ở **khả năng chứng minh từng chênh lệch thuộc số lượng, định giá hay kế toán, và sửa đúng nguyên nhân với chứng từ hợp lệ**.
