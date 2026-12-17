# Liên kết mua sắm tài sản với asset accounting và đối tượng chi phí

> **Chương:** Tích hợp liên phân hệ  
> **Phạm vi học phần:** SAP_FUNCTIONAL — Cấu hình và kiểm chứng quy trình nghiệp vụ trên SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch.  
> **Trọng tâm:** luồng mua sắm tài sản qua SAP S/4HANA MM Purchasing và Invoice Verification, ghi nhận tài sản cố định trong FI-AA, kiểm soát đối tượng chi phí/đầu tư trong CO/PS và đối chiếu sang FI-GL/AP. Các mã, số tiền, đối tượng và ví dụ trong bài là dữ liệu học tập, không phải dữ liệu thực tế của doanh nghiệp.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **mua tài sản ghi tăng trực tiếp** với **chi phí vận hành** và **chi phí đầu tư tập hợp trên internal order hoặc WBS element rồi kết chuyển vào tài sản đang xây dựng (AuC)**.
2. Chọn đúng cách phân bổ đối tượng trên purchase requisition (PR)/purchase order (PO): **A — Asset**, **K — Cost center**, **F — Order**, **P — Project/WBS element** trong mô hình SAP MM tham chiếu, và hiểu các ngoại lệ do cấu hình/phiên bản.
3. Giải thích ảnh hưởng của **valuated goods receipt** và **non-valuated goods receipt** đến thời điểm ghi tăng tài sản, tài khoản GR/IR, công nợ nhà cung cấp và các bút toán FI-AA.
4. Lần theo bằng chứng từ yêu cầu mua → PO → nhận hàng → hóa đơn → tài sản/đối tượng chi phí → khấu hao/kết chuyển; tìm nguyên nhân sai lệch giữa MM, FI-AA, FI-GL, AP và CO/PS.
5. Thiết kế kịch bản kiểm thử tích hợp có số tiền, thời điểm, tài khoản, khóa đối tượng và tiêu chí nghiệm thu rõ ràng.

**Nguyên tắc cần nhớ:** Một PO có ghi “mua máy” chưa chứng minh đã phát sinh tài sản. **Account assignment**, loại tài sản/đối tượng nhận chi phí, chế độ đánh giá goods receipt và chứng từ hạch toán quyết định cách ghi nhận. **Cost center trong asset master** thường phục vụ hạch toán khấu hao và trách nhiệm quản lý tài sản; nó **không đồng nghĩa** với chi phí mua tài sản được ghi thẳng vào cost center khi phát sinh PO.

## 2. Bốn lớp thông tin trong một giao dịch mua tài sản

| Lớp | Đối tượng điển hình | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|---|
| **Nghiệp vụ mua hàng (MM)** | PR, PO/item, goods receipt, invoice receipt | Mua gì, từ ai, giá và điều kiện nào; đã nhận/hạch toán hóa đơn chưa? | PO history, material document, supplier invoice |
| **Kế toán tài sản (FI-AA)** | Asset master, asset/subnumber, asset class, transaction type, depreciation area | Giá trị nào được vốn hóa, vào tài sản nào, ngày giá trị và phương pháp khấu hao nào? | Asset Explorer, asset transactions, các giá trị APC/khấu hao |
| **Tài chính (FI-GL/AP)** | Journal entry, G/L account, vendor open item, GR/IR, thuế | Giá trị đã lên sổ cái và công nợ chưa? Dư GR/IR nằm ở đâu? | Accounting document/journal entry, vendor items, G/L balances |
| **Kiểm soát chi phí/đầu tư (CO/PS)** | Cost center, internal order, WBS, investment measure, AuC | Bộ phận/dự án nào chịu trách nhiệm? Chi phí tạm tập hợp hay đã được kết chuyển vốn hóa? | Line items, budget/actual/commitments, settlement documents |

Mỗi lớp có **khóa, thời điểm và quy tắc ghi nhận** khác nhau. Ví dụ: PO được phê duyệt và hàng đã giao là tình trạng mua hàng; tài sản có thể chỉ được vốn hóa khi ghi nhận hóa đơn nếu PO dùng **non-valuated GR**. Trái lại, PO dùng **valuated GR** có thể ghi tăng tài sản ngay khi nhận hàng.

### 2.1. Ba cách gọi “đối tượng chi phí” dễ gây nhầm

- **PO account assignment category** trả lời **hàng mua được gán vào đối tượng nào**: asset, cost center, internal order hoặc WBS. Đây là khóa quy trình MM, không phải tên nhóm tài khoản G/L.
- **Cost center hoặc internal order trên asset master** dùng cho **phân bổ bút toán khấu hao/đối tượng quản trị tài sản** theo cấu hình; không mặc định là nơi ghi nợ toàn bộ giá mua.
- **Investment measure (internal order/WBS có investment profile)** tập hợp chi phí đầu tư trong CO/PS, rồi **settle phần cần vốn hóa** sang AuC/tài sản. Một internal order/WBS thông thường không có cấu hình đầu tư phù hợp **không tự động sinh AuC**.

## 3. Chọn luồng mua sắm phù hợp

| Nhu cầu thực tế | Cách hạch toán tham chiếu | Thường chọn trên PO | Ảnh hưởng chính | Điểm phải xác minh |
|---|---|---|---|---|
| Mua máy đã sẵn sàng ghi tăng trực tiếp | **Direct asset acquisition** | **A — Asset**, asset/subnumber | MM cập nhật nhận hàng/hóa đơn; FI-AA ghi APC khi phát sinh bước ghi giá trị | Asset master hợp lệ; chế độ GR có/không định giá |
| Mua vật tư/dịch vụ phục vụ hoạt động thường xuyên | **Expense to cost center** | **K — Cost center** | Giá trị vào tài khoản chi phí và cost center theo sự kiện ghi sổ | G/L expense, cost center, cost element, kỳ ghi nhận |
| Mua để thực hiện hạng mục đầu tư dài kỳ | **Investment order** | **F — Order** (theo cách gán được phép) | Giá trị tập hợp trên internal order; định kỳ phân loại và settle sang AuC/đối tượng nhận | Investment profile, AuC, rule, budget, capitalizable share |
| Mua cho dự án xây dựng/lắp đặt nhiều giai đoạn | **Investment project/WBS** | **P — Project/WBS** | Chi phí/commitment vào WBS; phần đủ điều kiện vốn hóa được settle sang AuC, cuối cùng sang tài sản hoàn thành | WBS có khả năng account assignment, investment profile, settlement |
| Mua tài sản không đi qua PO | **FI-AA integrated acquisition with AP**, hoặc hình thức được cho phép | Không có PO | Ghi nhận tài sản và công nợ bằng nghiệp vụ FI phù hợp | Chống ghi trùng với chứng từ MM, đủ phê duyệt ngoài hệ thống |

Các ký hiệu **A/K/F/P** là danh mục account assignment category thường gặp của SAP Purchasing. Một doanh nghiệp có thể tùy biến kiểm soát trường, cách phân bổ nhiều đối tượng, chứng từ và cách xử lý theo phiên bản. **Không suy ra chỉ vì mô tả mặt hàng là “máy móc” mà tự động chọn A**: cần xác nhận chính sách vốn hóa, mục đích sử dụng và quy trình được phê duyệt.

### 3.1. Cách xác định một khoản có được vốn hóa

Phân loại theo **chính sách kế toán/chuẩn áp dụng**, bản chất lợi ích kinh tế, quyền kiểm soát, ngưỡng ghi nhận, thời điểm đưa vào trạng thái sẵn sàng sử dụng và các chi phí trực tiếp cần thiết. Ví dụ thiết bị, vận chuyển tới nơi lắp, lắp đặt và chạy thử trước khi sẵn sàng sử dụng có thể thuộc nguyên giá khi đáp ứng tiêu chí. Đào tạo vận hành, vận hành thường xuyên, bảo trì và một số chi phí hành chính thường xử lý khác; **không được mặc nhiên vốn hóa hay loại trừ** nếu chưa đối chiếu quy định và hợp đồng.

**Thuế đầu vào được khấu trừ** về nguyên tắc không được gộp vào nguyên giá trong ví dụ của bài; thuế không được khấu trừ, chiết khấu, chênh lệch tỷ giá và phí bổ sung phải xử lý theo quy tắc kế toán, thiết lập SAP và sự kiện thực tế. SAP Functional cần phối hợp FI-AA/tax để thống nhất nguyên giá trước khi cấu hình.

## 4. Dữ liệu chủ và khóa liên kết

| Đối tượng | Trường/thuộc tính cần xét | Nếu sai sẽ dẫn đến |
|---|---|---|
| **Supplier/Business Partner** | Company code, purchasing data, payment terms, tax, reconciliation account | Sai công nợ, thanh toán hoặc thuế |
| **Company code, plant, purchasing org** | Công ty ghi sổ, đơn vị mua/nhận, valuation area | Lẫn công ty/đơn vị hoặc không cho phép liên kết tài sản |
| **Asset master** | Company code, asset class, asset number/subnumber, status/lock, description, account determination, cost center, useful life, depreciation key/areas | Sai APC G/L, khấu hao, cost center hoặc tài sản không được nhận ghi tăng |
| **PO item** | Account assignment category, asset hoặc order/WBS/cost center, item quantity/price/currency, GR/IR indicators, tax code, planned delivery cost | Ghi nhận sai đối tượng hoặc thời điểm |
| **Material/service master** | Material group, valuation settings, đơn vị, item type; có thể không cần material number cho một tài sản mua dạng service/text | Sai lượng/đơn vị, account determination và luồng nhận |
| **Internal order/WBS** | Object status, controlling area, company code, investment profile, settlement rule, budget/availability control | Không tập hợp được chi phí hoặc không vốn hóa đúng |
| **AuC / completed asset** | AuC class, liên kết investment measure, rule phân loại chi phí, asset nhận cuối | Giữ chi phí trên dự án không đưa vào tài sản hoặc vốn hóa hai lần |
| **FI/AA customizing** | Depreciation areas, asset class account determination, technical clearing, acquisition transaction types, fiscal periods | Journal lỗi, số giá trị ở sổ cái và subledger không cân |

**Khóa truy vết tối thiểu:** company code + PO number/item + asset number/subnumber **hoặc** order/WBS + goods receipt material document (nếu có) + supplier invoice + accounting document + posting date. Kèm **ledger/depreciation area** và **currency** khi so số liệu; cùng một chứng từ có thể có cách định giá khác nhau theo accounting principle.

### Asset class, account determination và depreciation areas

**Asset class** giúp phân loại loại tài sản và thường tham gia xác định account determination; tài khoản nguyên giá (APC), hao mòn lũy kế, chi phí khấu hao và các tài khoản phụ thuộc được xác định theo thiết lập FI-AA. **Depreciation area** thể hiện các cách định giá/khấu hao và có thể liên kết với ledger/GAAP khác nhau. Do vậy, FI-AA cần kiểm chứng **đúng company code, asset class, depreciation area, accounting principle** trước khi kết luận một bút toán chưa ghi nhận.

**Asset value date**, **capitalization date**, **depreciation start date** và **posting date** có ý nghĩa khác nhau. Thời điểm bắt đầu khấu hao được tính theo asset value date, depreciation key, period control và dữ liệu trong depreciation area. Không dùng ngày PO hoặc ngày nhà cung cấp giao hàng làm ngày khấu hao mặc định cho mọi trường hợp.

## 5. Luồng A: Mua tài sản trực tiếp qua PO account assignment A

~~~mermaid
flowchart TD
    A["Phê duyệt nhu cầu CAPEX"] --> B["Tạo asset master<br/>Company code + class + depreciation terms"]
    B --> C["PR (nếu dùng) / PO<br/>Account assignment A → asset/subnumber"]
    C --> D{"GR có định giá?"}
    D -- "Valuated" --> E["Goods receipt<br/>Ghi giá trị mua vào FI-AA/GL theo giá PO"]
    D -- "Non-valuated" --> F["Goods receipt<br/>Cập nhật nhận hàng, chưa ghi APC"]
    E --> G["Supplier invoice<br/>GR/IR, thuế, AP và điều chỉnh chênh lệch"]
    F --> H["Supplier invoice<br/>Ghi APC theo giá invoice và AP"]
    G --> I["Đối soát MM–FI-AA–GL–AP"]
    H --> I
    I --> J["Thanh toán AP, quản trị tài sản<br/>và khấu hao theo thời điểm áp dụng"]
~~~

### 5.1. Trước PO: tạo và kiểm tra asset master

Trong quy trình mua tài sản trực tiếp, thường cần **asset master hợp lệ trước khi gán PO account assignment A**. Asset number có thể được tạo qua bộ phận FI-AA hoặc từ màn hình hỗ trợ của quy trình được cấu hình. Xác minh:

- Asset thuộc **đúng company code** và asset class (máy móc, phương tiện, công cụ đủ tiêu chuẩn vốn hóa...).
- **Asset number/subnumber** phân biệt tài sản chính và bộ phận cần theo dõi riêng. Không ghép nhiều tài sản độc lập vào một mã nếu chính sách yêu cầu theo dõi riêng.
- Gán đúng **responsible cost center** theo thời gian để chi phí khấu hao sau này đi đến đối tượng phù hợp; kiểm tra thêm order/WBS/statistical assignment nếu doanh nghiệp dùng.
- Cập nhật depreciation key, useful life, depreciation areas và các thuộc tính bắt buộc. Nếu chưa sẵn sàng sử dụng trong thời gian dài, cân nhắc mô hình **AuC**/quy tắc đưa vào sử dụng thay vì suy đoán khấu hao sẽ không phát sinh.

### 5.2. Lập PO: A không phải K

Trên PO item, chọn account assignment **A — Asset**, gán asset/subnumber; kiểm tra company code, tổng giá trị, thuế, điều khoản GR/IR. Asset master được gán chịu trách nhiệm phần giá trị vốn hóa theo cấu hình. **Account assignment K** nghĩa là mua để ghi vào cost center và G/L expense theo thiết kế; dù hàng vật chất là một cái máy, chọn K có thể dẫn đến hạch toán chi phí thay vì tăng giá trị tài sản.

Nhiều tài sản trên một PO có thể được biểu diễn bằng **nhiều PO item** hoặc multiple account assignment nếu luồng và cấu hình cho phép. Phải chỉ rõ phần giá trị mỗi asset, tránh cộng nguyên tổng PO vào từng mã tài sản. Asset master cũng có thể chứa cost center; đó **không phải** chứng cứ PO đã được hạch toán vào chi phí cost center.

### 5.3. Valuated goods receipt: có ghi giá trị tại GR

Nếu PO item **không bật Non-Valuated GR**, SAP có thể ghi nhận một giao dịch asset acquisition khi **post goods receipt**:

- Logistics ghi nhận số lượng đã nhận và PO history.
- FI-AA/GL ghi tăng APC theo **giá trị của phần hàng đã nhận** ở PO; đối ứng với **GR/IR clearing** theo luồng hạch toán.
- Khi supplier invoice được post, GR/IR được đối chiếu, AP và thuế được ghi; nếu net invoice khác giá trị đã dùng ở GR thì có thể phát sinh **asset value adjustment** và/hoặc chênh lệch theo cấu hình.

Trong S/4HANA New Asset Accounting, các nghiệp vụ tích hợp còn có **technical clearing account for integrated asset acquisitions** và phần định giá theo ledger/accounting principle. Do đó, sơ đồ Dr Asset/Cr GR/IR dưới đây là **hiệu ứng kinh tế ròng được đơn giản hóa**, không cam kết mọi dòng bút toán nằm trong một FI document hay thiếu các dòng technical clearing.

### 5.4. Non-valuated goods receipt: chỉ ghi giá trị khi invoice

Nếu PO item bật **Non-Valuated GR**:

- Goods receipt cập nhật việc giao/nhận (và chứng từ vật tư/PO history theo quy trình), nhưng **không tạo bút toán định giá vào FI-AA tại GR**.
- Khi supplier invoice được ghi, hệ thống mới ghi giá trị mua vào asset và công nợ, theo giá trị net invoice, thuế và cấu hình.
- Không được báo “tài sản thiếu 100% giá trị sau GR” là lỗi nếu PO chủ ý dùng non-valuated GR và invoice chưa được post.

Khác biệt này có ý nghĩa ở **cut-off cuối kỳ**: hàng đã nhận trước ngày khóa sổ nhưng invoice đến kỳ sau có thể khiến trạng thái MM và FI-AA ở cuối kỳ khác nhau một cách **đúng thiết kế**.

## 6. Ví dụ đối soát bút toán cho hai chế độ GR

### 6.1. Dữ kiện chung

Doanh nghiệp mua **một máy đóng gói** cho plant **P100**, company code **C100**, asset **FA-0001**, asset class Machinery. Hai phương án dưới đây là **hai kịch bản độc lập cho cùng một tình huống**, không cộng số tiền hai phương án.

| Thuộc tính | Giá trị giả lập |
|---|---|
| PO item | 1 máy, account assignment **A** |
| PO net price | **120.000.000 VND** |
| Supplier invoice net amount | **125.000.000 VND** |
| Thuế GTGT giả định được khấu trừ | **10% = 12.500.000 VND** |
| Tổng phải trả nhà cung cấp | **137.500.000 VND** |
| Chênh lệch net invoice so PO | **+5.000.000 VND** |
| Chi phí khác và thuế không được khấu trừ | Giả định bằng 0 |
| Cách xử lý chênh lệch | Giả định chênh lệch net được **vốn hóa vào FA-0001** nếu đáp ứng điều kiện kế toán/cấu hình |

### 6.2. Phương án 1 — Valuated GR

| Thời điểm | Nghiệp vụ | Bên Nợ (minh họa ròng) | Bên Có (minh họa ròng) |
|---|---|---|---|
| Tạo PO | Cam kết mua 120 triệu | **Chưa phải bút toán ghi tăng asset** | **Chưa phát sinh công nợ AP** |
| GR 1 máy | Ghi giá trị ở GR | Asset APC **120.000.000** | GR/IR **120.000.000** |
| Invoice 125 triệu net | Ghi invoice và điều chỉnh tăng APC | GR/IR **120.000.000**; Asset APC adjustment **5.000.000**; Input VAT **12.500.000** | Vendor/AP **137.500.000** |
| Thanh toán đủ | Xử lý công nợ | Vendor/AP **137.500.000** | Bank **137.500.000** |

**Kiểm tra tổng:** 120.000.000 + 5.000.000 = **125.000.000 VND APC**; VAT đầu vào **12.500.000 VND** tách riêng; vendor invoice **137.500.000 VND**. Nếu không còn chênh lệch/GR khác, phần GR/IR của PO item được đối trừ **120.000.000 VND**. Bút toán thực tế có thể được tách theo ledger và technical clearing account như đã nêu.

### 6.3. Phương án 2 — Non-valuated GR

| Thời điểm | Nghiệp vụ | Bên Nợ (minh họa) | Bên Có (minh họa) |
|---|---|---|---|
| Tạo PO | Cam kết mua 120 triệu | Chưa có APC | Chưa có AP |
| GR 1 máy | Xác nhận nhận hàng | **Không phát sinh bút toán FI-AA do non-valuated GR** | **Không ghi GR/IR có giá trị ở GR** |
| Invoice 125 triệu net | Ghi tài sản/công nợ | Asset APC **125.000.000**; Input VAT **12.500.000** | Vendor/AP **137.500.000** |
| Thanh toán | Thanh toán supplier | Vendor/AP **137.500.000** | Bank **137.500.000** |

**Cả hai phương án** cho **APC cuối cùng = 125.000.000 VND** theo các giả định trên, nhưng **thời điểm ghi tăng khác nhau**. Nếu chưa có invoice tại ngày khóa kỳ, valued GR có thể đã ghi APC **120.000.000 VND**, còn non-valuated GR chưa có APC từ giao dịch này. Tùy tình huống, doanh nghiệp cần đánh giá nghĩa vụ dồn tích/cut-off theo chính sách kế toán; không tự ý tạo thêm asset acquisition chỉ để khớp tổng hai báo cáo.

### 6.4. Giá trị 125 triệu có tạo chi phí khấu hao ngay không?

Giả sử công ty áp dụng phương pháp **đường thẳng**, thời gian hữu ích **5 năm**, giá trị còn lại cuối đời bằng **0**, không có điều chỉnh khác. Khi tài sản **đủ điều kiện bắt đầu khấu hao theo depreciation key và period control**:

- Khấu hao cả năm theo mô hình đều tháng = **125.000.000 / 5 = 25.000.000 VND**.
- Bình quân tháng đủ điều kiện = **25.000.000 / 12 ≈ 2.083.333,33 VND/tháng**.
- Bút toán khái quát kỳ khấu hao: **Nợ chi phí khấu hao** (gắn cost center hoặc CO object hợp lệ), **Có hao mòn lũy kế**. Mã G/L thực tế do FI-AA account determination xác định.

Đây chỉ là **mô phỏng tính tay**. Tháng đầu/tháng cuối, ngày bắt đầu khấu hao, accounting principle, phương pháp và làm tròn có thể khiến lịch tính của SAP khác giá trị trung bình trên. **Thanh toán invoice không phải điều kiện bắt đầu khấu hao**; phải kiểm tra asset value date, capitalization date, depreciation key, useful life và trạng thái sử dụng.

## 7. Luồng B: Mua cho dự án đầu tư — internal order, WBS và AuC

### 7.1. Khi nào dùng investment measure?

Một dự án xây dựng nhà kho, lắp dây chuyền hoặc chế tạo tài sản nội bộ thường có nhiều PO, nhân công, chi phí dịch vụ và kéo dài qua nhiều kỳ. Gán trực tiếp từng PO cho một tài sản hoàn thành chưa đưa vào sử dụng có thể làm khó kiểm soát **ngân sách, chi phí vốn hóa theo từng hạng mục, thời điểm hoàn thành**. Doanh nghiệp có thể dùng **investment order** hoặc **WBS element của investment project** để tập hợp chi phí và gắn với **asset under construction (AuC)**.

~~~mermaid
flowchart TD
    A["Phê duyệt CAPEX, mở investment order/WBS"] --> B["Investment profile + settlement setup<br/>Tạo/gán AuC theo cấu hình"]
    B --> C["PR / PO account assignment F hoặc P"]
    C --> D["GR, invoice, activity allocation, chi phí khác"]
    D --> E["Chi phí/actuals tập hợp trên order/WBS"]
    E --> F{"Phân loại chi phí vốn hóa?"}
    F -- "Đủ điều kiện" --> G["Periodic/event-based settlement sang AuC"]
    F -- "Không đủ điều kiện" --> H["Xử lý vào đối tượng chi phí<br/>theo capitalization structure/rule"]
    G --> I["Tài sản hoàn thành, đủ điều kiện đưa vào sử dụng"]
    I --> J["Final settlement/transfer AuC → completed asset"]
    J --> K["Depreciation → cost center/order/WBS theo cấu hình"]
~~~

**Investment profile** và **settlement profile/rules** quyết định mối liên kết và phương pháp settle. SAP S/4HANA có khác biệt đáng kể giữa on-premise/private edition, public cloud, dự án dùng **event-based settlement** hay **periodic settlement**, và đối tượng **independent AuC**. Trong một số cấu hình, một WBS đầu tư có thể gắn một hoặc nhiều AuC; không cố định quan hệ một-một.

### 7.2. Phân biệt account assignment F/P với A

- Khi dùng **investment measure**, đối tượng nhận giá trị ở PO/actual posting là **internal order (F)** hoặc **WBS element (P)**, theo mô hình SAP Purchasing áp dụng.
- Giá trị sau đó được phân loại và settle theo **capitalization structure và settlement rules**; **AuC liên kết với investment measure không nhất thiết là đối tượng phải gán trực tiếp trên PO**. Với investment measure chuẩn, không tự ghi PO vào asset number của AuC để né bước settlement.
- Khi lắp đặt hoàn thành và đáp ứng điều kiện vốn hóa, phần AuC cần chuyển sang **completed fixed asset** được chỉ định trong settlement/distribution rule. Chi phí không đủ tiêu chuẩn vốn hóa phải được xử lý vào đối tượng chi phí thích hợp.

**Không nhầm:** Asset class thuộc FI-AA, còn WBS/internal order thuộc quản trị dự án/chi phí. Dùng mã WBS trên PO **không tự bảo đảm mọi khoản chi đều đủ điều kiện vốn hóa**. Cần xác định WBS có chức năng đầu tư, investment profile, trạng thái cho phép nhận chi phí và settlement rule.

### 7.3. Ví dụ dự án lắp đặt dây chuyền

Giả sử investment project **WBS-PLANT-01** nhận ba khoản, được FI-AA/CO xác nhận phân loại:

| Khoản | Giá trị net (VND) | Phân loại đã phê duyệt | Đối tượng cuối |
|---|---:|---|---|
| Máy chính | **80.000.000** | Đủ điều kiện vốn hóa | AuC → completed asset |
| Chi phí lắp đặt trực tiếp | **12.000.000** | Đủ điều kiện vốn hóa | AuC → completed asset |
| Đào tạo vận hành sau lắp đặt | **5.000.000** | Giả định **không** đủ điều kiện vốn hóa | Cost center hoặc đối tượng chi phí được duyệt |
| **Tổng chi phí tập hợp** | **97.000.000** | | |

**Bước tính:** Phần vốn hóa = 80.000.000 + 12.000.000 = **92.000.000 VND**; phần không vốn hóa = **5.000.000 VND**. Khi các điều kiện settlement đã đáp ứng, tổng phần xử lý khỏi WBS theo hai nhánh = 92.000.000 + 5.000.000 = **97.000.000 VND**. Không được settle cả 97 triệu lên completed asset nếu 5 triệu đào tạo đã được xác định là chi phí kỳ.

Ở kỳ đầu, có thể thực hiện settlement **92 triệu sang AuC**; khi dây chuyền hoàn thành, chuyển **92 triệu từ AuC sang tài sản hoàn thành** theo quy tắc. Không được cộng **92 triệu AuC + 92 triệu completed asset = 184 triệu** khi báo cáo tài sản cuối cùng sau khi đã transfer toàn bộ; phải giảm AuC tương ứng. Nếu còn khoản chưa settle hoặc một phần dự án chưa hoàn thành, bảng đối chiếu phải tách số chưa xử lý.

**Tác động sổ sách thực tế** của WBS/settlement có thể gồm nhiều bút toán CO, FI-GL và FI-AA (đặc biệt theo ledger/period). Người kiểm tra phải đọc **settlement document + asset transactions + G/L journal**; không suy ra cách hạch toán từ tổng số kế hoạch WBS.

### 7.4. Direct AuC và trường hợp không có đầu tư qua CO/PS

FI-AA cũng có cơ chế quản lý **independent AuC** trong một số edition/triển khai, trong đó khoản đủ tiêu chuẩn được ghi trực tiếp lên AuC rồi phân bổ về final asset khi hoàn thành. SAP S/4HANA Cloud có định hướng ưu tiên đầu tư với WBS theo năng lực release gần đây. Cần xác nhận **edition, phạm vi license, configuration và khuyến nghị SAP của phiên bản đang dùng** trước khi chọn giải pháp.

## 8. Luồng C: Chi phí vận hành và đối tượng CO

### 8.1. PO account assignment K — Cost center

Ví dụ doanh nghiệp mua dịch vụ bảo trì máy đã đưa vào sử dụng, giá **6.000.000 VND**, theo chính sách là **chi phí kỳ**:

- PO item account assignment **K**, chỉ rõ cost center **CC-MAINT-01** và G/L expense theo cách hệ thống yêu cầu.
- Khi giao dịch phát sinh tại điểm ghi giá trị (GR/service entry/invoice, theo cấu hình), giá trị được ghi nợ **chi phí bảo trì**, gắn với CC-MAINT-01.
- Công nợ supplier, VAT và GR/IR (nếu áp dụng) được đối chiếu qua FI/AP.

**Không tăng APC của máy** chỉ vì máy được bảo trì. Tùy bản chất giao dịch, một hoạt động nâng cấp làm tăng lợi ích kinh tế có thể được đánh giá vốn hóa riêng; phân loại phải do chính sách kế toán và dữ kiện kỹ thuật quyết định.

### 8.2. PO account assignment F/P — Cost collection

Nếu mua cho **internal order** hoặc **WBS** chưa được thiết kế là investment measure, khoản chi có thể được quản trị như **chi phí dự án/đơn nội bộ**, sau đó settle đến cost center hoặc receiver khác theo rule. **Không tự chuyển thành AuC** nếu thiếu investment profile và cấu hình vốn hóa. Với đối tượng đầu tư, phần chi phí đủ điều kiện mới chuyển sang AuC/tài sản theo quy trình đã nêu.

### 8.3. Cost center của asset master và chi phí khấu hao

Một tài sản có **responsible cost center** và các CO assignments khác được cấu hình trong phần dữ liệu phụ thuộc thời gian. Khấu hao ghi theo thời gian vào cost center/order/WBS được phép. Nếu máy được chuyển sang bộ phận khác, cần quản lý **thời điểm có hiệu lực** của thay đổi cost center để tránh phân bổ khấu hao sai kỳ.

**Lỗi phổ biến:** Người dùng thấy cost center CC-MAINT-01 trên asset master rồi kết luận **125 triệu mua máy đã hạch toán vào CC-MAINT-01**. Đó là kết luận sai nếu đường mua đi qua account assignment A và asset APC được vốn hóa. Có thể chỉ **chi phí khấu hao kỳ sau** thuộc cost center đó. Muốn xác nhận, cần xem **tài khoản G/L, cost element, dòng journal, asset transaction và debit/credit**.

## 9. Vai trò của FI-AA, FI-GL/AP và chứng từ trung gian

### 9.1. Vì sao không chỉ có một bút toán?

SAP S/4HANA New Asset Accounting phân biệt **operational part** và **valuating part** khi ghi nhận asset acquisition tích hợp. Đối với nhiều nghiệp vụ, có thể xuất hiện **technical clearing account for integrated asset acquisitions** để cân bằng phần ghi nhận công nợ và phần ghi nhận tài sản theo accounting principle. Đây là tài khoản kỹ thuật được hệ thống sử dụng theo cấu hình, không nên hạch toán tay tùy ý.

Ngoài technical clearing, giao dịch MM có thể đi qua **GR/IR clearing** vì goods receipt và invoice receipt không cùng thời điểm. Hai loại clearing này **khác vai trò**:

| Tài khoản/cơ chế | Chức năng | Kiểm tra gì? |
|---|---|---|
| **GR/IR clearing** | Đối chiếu giá trị hàng/dịch vụ đã nhận với hóa đơn tương ứng | PO history, GR quantity/value, invoice quantity/value và open GR/IR items |
| **Technical clearing for integrated asset acquisition** | Cầu nối phần operational và phần định giá tài sản theo accounting principles | Tài khoản xác định đúng, bút toán cùng nguyên tắc kế toán triệt tiêu như yêu cầu |
| **Asset APC account** | Thể hiện nguyên giá trên sổ cái theo asset class/account determination | Asset transaction, depreciation area, G/L balance |
| **Supplier reconciliation/AP** | Ghi nghĩa vụ phải trả và khoản thanh toán | Vendor open/cleared items, invoice, payment document |
| **Input tax** | Phản ánh thuế theo điều kiện khấu trừ/phương pháp khai thuế | Tax code, base/tax amount, tài khoản thuế |
| **Depreciation expense/accumulated depreciation** | Ghi chi phí sử dụng tài sản qua kỳ | Asset depreciation, receiver cost center/order và journal |

Không nên cộng **số dư GR/IR + số dư technical clearing** như hai phần chi phí tài sản. Cần xác định một giao dịch đang ở bước nào và khoản nào là tài khoản đối ứng kỹ thuật.

### 9.2. Invoice receipt, price difference và điều chỉnh APC

Nếu invoice vượt PO 5 triệu, SAP có thể phân bổ chênh lệch lên **asset value adjustment** hoặc xử lý khác tùy cấu hình và kế toán. Một tài sản đã ghi nhận có thể được điều chỉnh nguyên giá sau invoice, credit memo, subsequent debit/credit, thay đổi chi phí trực tiếp hoặc giao dịch riêng. Mỗi trường hợp phải xác định:

- Có tham chiếu đúng PO item, asset hoặc investment measure không?
- Số tiền chênh lệch là giá hàng, tỷ giá, thuế, freight, phụ phí hay chiết khấu?
- Có được vốn hóa theo quy định không, và vào **depreciation area/ledger** nào?
- Đã chạy khấu hao trước đó chưa; có phát sinh điều chỉnh khấu hao theo quy tắc của hệ thống?
- Trị giá FI-AA/AP/GL có được so tại **cùng ngày khóa kỳ** không?

### 9.3. Chứng từ thanh toán không làm tăng nguyên giá lần hai

Thanh toán invoice thường **giảm công nợ nhà cung cấp và tiền**, theo nghiệp vụ AP/Bank. Asset đã được ghi nhận tại GR hoặc IR theo đường mua; thanh toán không phải một asset acquisition mới. Trường hợp cash discount, ngoại tệ và các điều chỉnh khác có thể ảnh hưởng giá trị theo cấu hình; phải kiểm tra chứng từ thực tế chứ không mặc định.

## 10. Chuỗi truy vết và phương pháp đối soát

~~~mermaid
flowchart LR
    A["PR / PO item<br/>A, K, F, P"] --> B["Goods receipt<br/>PO history + material document"]
    B --> C["Supplier invoice<br/>MM-IV / AP"]
    C --> D["FI journal<br/>G/L, AP, tax, clearing"]
    A --> E["Asset number<br/>hoặc order/WBS"]
    D --> F["Asset APC / CO actuals"]
    E --> F
    F --> G["Settlement AuC/final asset<br/>nếu là investment measure"]
    G --> H["Depreciation, cost center<br/>period-end reconciliation"]
    F --> H
~~~

### 10.1. Xem bằng chứng theo từng lớp

| Khóa kiểm tra | Nơi có thể xem ở hệ thống có SAP GUI/Fiori tương ứng | Bằng chứng cần lưu |
|---|---|---|
| **PR/PO** | ME53N/ME23N, app quản lý purchase order | PO number/item, account assignment, asset/order/WBS, GR indicator, amount/currency |
| **Goods receipt** | MIGO, display material document, PO history | Document/posting date, quantity, value, stock/plant nếu có |
| **Invoice receipt** | MIRO/MIR4, supplier invoice apps | Invoice number, PO link, net/tax/gross, FI document, blocking/approval status |
| **Asset master** | AS03, Manage Fixed Assets | Asset class, company code, cost center, depreciation key, useful life |
| **Asset transactions** | AW01N (Asset Explorer), Asset Accounting apps | Acquisition transaction, APC, depreciation, value date, area/ledger |
| **FI journal/AP** | Display Journal Entries, line-item apps, vendor items | G/L account, debit/credit, AP, GR/IR/technical clearing, posting period |
| **Order/WBS/settlement** | CO/PS project/order display, line items và settlement apps | Investment profile, actual cost, capitalizable split, receiver, settlement docs |
| **Periodic depreciation** | Depreciation posting job/asset reports | Planned vs posted depreciation, receiver, accounting period |

Tên T-code là **tham chiếu SAP GUI** thường gặp; không phải mọi app hay transaction đều tồn tại/được phép dùng trong SAP S/4HANA Cloud Public Edition hoặc trong từng role.

### 10.2. Bảy phép đối soát quan trọng

1. **PO → asset/object:** Cùng PO item có đúng account assignment category và đúng asset/subnumber, order hoặc WBS không? Có nhiều dòng phân bổ không?
2. **PO → GR → invoice:** Số lượng, đơn vị, đơn giá, net, tax, tiền tệ và dates có logic không? Hàng nhận chưa hóa đơn hoặc hóa đơn chưa nhận hàng có đang được quản lý đúng?
3. **GR mode → FI-AA/AP:** Nếu non-valuated GR, **không đòi bút toán APC tại GR**; nếu valued GR, phải kiểm tra tài sản và clearing.
4. **FI-AA → G/L:** Ghi tăng nguyên giá theo đúng asset class/depreciation area và accounting principle, tránh nhầm technical clearing thành giá trị bổ sung.
5. **CO/PS → AuC:** Tổng chi phí đã tập hợp, phần vốn hóa và không vốn hóa có cộng đúng không; settlement period/receiver ra sao?
6. **AuC → completed asset:** Giá trị ghi giảm AuC và ghi tăng final asset có khớp; phần chưa chuyển có giải thích được?
7. **Khấu hao → cost object:** G/L depreciation expense, receiver cost center/order, thay đổi gán theo thời gian và kỳ khấu hao đã post có đúng?

**Khuyến nghị cách trình bày đối chiếu:** thêm cột **nguồn chứng từ, số tiền, currency, posting date, company code, receiver, trạng thái, cách tính chênh lệch**. Không chỉ so tổng “PO 125 triệu” với “asset 120 triệu” khi invoice hoặc settlement chưa được post.

## 11. Chẩn đoán sai lệch qua năm tình huống

### 11.1. PO đã đặt 120 triệu nhưng FI-AA vẫn bằng 0

Kiểm tra PO còn chưa GR/IR hay không; account assignment là A hay K/F/P; nếu A, GR có **non-valuated** và invoice chưa post không; nếu F/P, chưa settlement sang AuC không; asset master có đúng company code không. **PO value/commitment không nhất thiết là APC actual.**

### 11.2. Có GR rồi mà asset chỉ ghi 120 triệu, invoice 125 triệu

Xem invoice đã post thành công hay đang parked/blocked, invoice item tham chiếu PO nào, xử lý chênh lệch giá 5 triệu, thuế và ledger. Nếu invoice đã post, cần xem **asset value adjustments** và tài khoản chênh lệch; không tự ghi thêm manual 5 triệu để làm tròn.

### 11.3. Chi phí WBS 97 triệu nhưng AuC chỉ 92 triệu

Nếu 5 triệu đã được xác định là **non-capitalizable** và xử lý vào cost object phù hợp, khác biệt **đúng nghiệp vụ**. Kiểm tra WBS actuals, capitalization structure và settlement documents. Ngược lại, nếu 5 triệu lắp đặt đáng vốn hóa bị phân loại sai, cần chỉnh rule/số liệu với FI-AA/CO theo quy trình.

### 11.4. Mua máy đúng nhưng chi phí khấu hao vào sai cost center

Đối chiếu **time-dependent assignment** của asset, cost center trong asset master theo ngày áp dụng, depreciation posting period và CO assignments. Không sửa PO account assignment để chữa hồi tố chi phí khấu hao nếu nguyên nhân là thay đổi cost center có hiệu lực sai.

### 11.5. AuC không về completed asset hoặc bị ghi tăng gấp đôi

Kiểm tra investment profile, settlement rules, asset receiving object, period-end job, status WBS/order, AuC value transfer và những lần manual asset acquisition đã được tạo. Không chạy lại settlement/post transfer khi chưa xác định bút toán đã ghi ở kỳ nào và việc reverse có cần thiết không.

### 11.6. GR/IR còn số dư nhưng vendor invoice đã thanh toán

Kiểm tra PO/item/số lượng/giá trị được IR, GR/IR account, timing, partial GR, invoice variance, giá trị chưa nhận và clearing job. **Vendor paid** chỉ chứng minh AP được thanh toán, không tự chứng minh toàn bộ GR/IR đã được đối trừ.

### 11.7. Asset Explorer và G/L số khác nhau

Xác định so cùng **company code, accounting principle/ledger, depreciation area, posting period, currency và transaction type**. Kiểm tra cả technical clearing, unposted depreciation, posted adjustments, incomplete/reversed documents. Không lấy số khấu hao mô phỏng và so thẳng với số đã hạch toán trên G/L.

## 12. Cấu hình tích hợp cần kiểm chứng

| Thành phần | Nhóm cấu hình / kiểm soát | Test chính |
|---|---|---|
| **MM account assignment** | Allowed account assignment categories; mandatory asset/order/WBS/cost center; default G/L; multiple account assignment | PO A/K/F/P đi tới đúng object |
| **PO GR/IR behavior** | Valuated/non-valuated GR flag; GR-based invoice verification nếu dùng; tolerance keys | Thời điểm xuất hiện FI journal và số GR/IR |
| **Asset class & number range** | Asset class, master field status, tài khoản FI-AA, subnumber | Không gán sai lớp tài sản, định danh nhất quán |
| **FI-AA integration with GL** | Account determination, reconciliation/technical clearing, transaction types, depreciation areas | APC/ledger/clearing có quy tắc, journal cân |
| **Depreciation** | Depreciation key, useful life, period control, posting rule, CO assignments | Đúng ngày bắt đầu và receiver của chi phí |
| **Investment measures** | Internal order/WBS status, investment profile, AuC class/creation | Có AuC và tập hợp chi phí đúng đối tượng |
| **Capitalization structure & settlement** | Capitalizable/noncapitalizable cost elements, settlement profile/rules/receiver, periodic/event-based method | 92 triệu về AuC, 5 triệu xử lý expense theo ví dụ |
| **Budget/approval** | CAPEX approval, commitment management, budget availability control nếu bật | Không vượt quyền duyệt hoặc ngân sách được phép |
| **FI/AP/tax** | Supplier BP, reconciliation account, tax code, payment terms, invoice tolerance | AP, tax, vendor invoice và payment đúng |
| **Authorization & periods** | Roles MM/FI-AA/CO, open periods, document type and reversal | Người đúng role, kỳ đúng, audit trail đầy đủ |

Không thể thiết kế đủ quy trình chỉ bằng **một transaction customizing**. Xác định đúng các cặp khóa như **company code–asset class–depreciation area**, **PO item–account assignment**, **investment profile–AuC–settlement**; sự khác nhau giữa pháp nhân, ledger và mô hình đánh giá có thể làm một ví dụ đúng ở công ty này nhưng sai ở công ty khác.

## 13. Kịch bản kiểm thử tích hợp (UAT)

| ID | Điều kiện đầu vào | Thao tác | Kết quả mong đợi và bằng chứng |
|---|---|---|---|
| **INT-AA-01** | Asset FA-0001 hợp lệ tại C100 | Tạo PO account assignment **A** | PO item liên kết đúng asset/subnumber; không có nhầm cost center expense |
| **INT-AA-02** | PO A **valuated GR**, net 120 triệu | Post GR đủ 1 máy | Có GR và asset value **120 triệu** theo giả định; FI clearing và journal liên kết |
| **INT-AA-03** | PO A **non-valuated GR**, net 120 triệu | Post GR đủ 1 máy | Có chứng từ nhận, **chưa có FI-AA APC từ GR** |
| **INT-AA-04** | GR valued 120 triệu, invoice 125 triệu + VAT | Post invoice | Asset adjustment **5 triệu** theo cấu hình giả định, VAT 12,5 triệu, AP 137,5 triệu, GR/IR đúng |
| **INT-AA-05** | GR non-valuated, invoice 125 triệu + VAT | Post invoice | Ghi asset 125 triệu và AP 137,5 triệu tại invoice; không ghi 120 triệu trước đó |
| **INT-AA-06** | Invoice đã ghi, vendor open item 137,5 triệu | Thanh toán | AP cleared, bank giảm; asset APC không ghi tăng lần hai |
| **INT-AA-07** | Asset APC 125 triệu, key straight-line và đời 5 năm | Chạy mô phỏng + posting khấu hao ở kỳ phù hợp | Kết quả theo period control; khấu hao vào đúng cost center/ledger |
| **INT-AA-08** | PO mua dịch vụ bảo trì 6 triệu, category K | GR/service entry và invoice | Chi phí được ghi cho cost center, không làm tăng APC |
| **INT-AA-09** | WBS đầu tư WBS-PLANT-01 có investment profile | Ghi nhận chi phí 80 + 12 + 5 triệu | Actual trên WBS = 97 triệu; định nghĩa vốn hóa/expense được kiểm soát |
| **INT-AA-10** | Phân loại 92 triệu vốn hóa, 5 triệu không vốn hóa | Settlement theo phương án | AuC tăng 92 triệu; 5 triệu đi receiver phù hợp, không vốn hóa trùng |
| **INT-AA-11** | Dự án hoàn thành và AuC 92 triệu | Final settlement/transfer | AuC giảm phần chuyển; completed asset tăng 92 triệu, chứng từ truy vết |
| **INT-AA-12** | PO invoice đã post nhưng GR/IR còn dư | Đối chiếu PO history và GR/IR items | Xác định đúng missing/mismatch quantity/price, không ghi bút toán tùy tiện |
| **INT-AA-13** | Asset chuyển cost center có hiệu lực tháng kế tiếp | Post depreciation trước/sau ngày hiệu lực | Chi phí vào receiver đúng kỳ, nguyên giá không chuyển thành expense |
| **INT-AA-14** | Hai depreciation areas/ledgers theo GAAP khác nhau | Xem asset transaction và FI journal | Không so trực tiếp hai số liệu khác basis; tổng khớp theo từng principle |
| **INT-AA-15** | Invoice bị reverse hoặc goods receipt bị hủy | Thực hiện reversal theo quyền | Reference, APC, AP, GR/IR, asset balances và CO amounts xử lý theo reversal thực tế |

**Bộ chứng cứ tối thiểu:** hình/ghi nhận màn hình PO assignment, số PO/item, material document, supplier invoice, FI journal number, asset/subnumber, WBS/order, settlement document, asset value date, depreciation area/ledger, posting date, currency, số tiền và status. **Expected values phải được tính trước khi chạy test**; sai lệch được phân tích theo chứng từ đầu tiên khác nhau trong chuỗi.

## 14. Bài thực hành tự kiểm tra

### Bài A — Chọn đúng account assignment

Đối với từng nhu cầu, hãy chọn **A, K, F hoặc P** theo mô hình tham chiếu và giải thích vì sao:

1. Mua máy tính chuyên dụng đủ điều kiện vốn hóa, đã có asset master và không có giai đoạn xây dựng.
2. Mua vật tư sửa chữa thường kỳ, hạch toán chi phí trực tiếp cho phòng bảo trì.
3. Mua thiết bị để lắp dây chuyền mới, quản lý dự án đầu tư qua WBS có investment profile.
4. Mua thiết bị phục vụ một investment internal order, sẽ settle phần capitalizable vào AuC.
5. Mua dịch vụ nghiên cứu trên một WBS **không** được thiết lập là investment measure; doanh nghiệp xác nhận là chi phí kỳ.

### Bài B — Tính toán và kiểm tra kết luận

Sử dụng dữ liệu các mục 6 và 7, trả lời:

1. Valuated GR đã post, invoice chưa post: asset APC từ giao dịch mua máy trong ví dụ là bao nhiêu? AP và GR/IR ròng theo mô hình đơn giản ở bước này là bao nhiêu?
2. Non-valuated GR đã post, invoice chưa post: asset APC từ giao dịch này là bao nhiêu? Vì sao chưa thể kết luận “lỗi tích hợp FI-AA”?
3. Invoice giá 125 triệu net, VAT 10% được khấu trừ, nhà cung cấp phải thu tổng bao nhiêu? Phần tăng APC so PO là bao nhiêu trong giả định?
4. WBS tập hợp 97 triệu; 5 triệu không được vốn hóa. Giá trị AuC trước khi chuyển completed asset là bao nhiêu? Sau khi chuyển toàn bộ, tổng **giá trị mới của hai tài sản AuC và completed asset cộng lại** là bao nhiêu, giả định không có khoản khác?
5. Khấu hao bình quân tháng của một tài sản 125 triệu, hữu ích 60 tháng, không giá trị còn lại là bao nhiêu? Có mặc nhiên áp vào tháng nhận hàng không?
6. Nếu asset master gán cost center CC-MAINT-01, có thể khẳng định công ty đã ghi **125 triệu chi phí mua** vào cost center này không?

<details>
<summary><strong>Đáp án và giải thích</strong></summary>

**Bài A**

1. **A — Asset**, gắn asset/subnumber để vốn hóa trực tiếp theo luồng MM–FI-AA.
2. **K — Cost center**, gắn G/L expense và cost center cho chi phí bảo trì.
3. **P — Project/WBS**, tập hợp chi phí trên WBS đầu tư rồi settle phần vốn hóa sang AuC.
4. **F — Order**, nếu luồng internal order investment đã được cấu hình phù hợp và dùng tài khoản assignment F.
5. **P** vẫn có thể dùng để tập hợp chi phí dự án, nhưng **không mặc định được vốn hóa** vì WBS không có thiết lập đầu tư; final receiver theo CO rule.

**Bài B**

1. **Asset APC 120.000.000 VND**; phần PO/GR chưa có invoice tạo **GR/IR credit 120.000.000 VND** theo mô hình ròng; **AP 0** từ giao dịch mua này ở bước này. FI journal thực tế có thể có dòng technical clearing.
2. **Asset APC từ GR bằng 0**, vì PO cố ý chọn **non-valuated GR**; việc ghi giá trị chờ invoice theo đúng thiết kế.
3. **AP 137.500.000 VND**; phần net tăng giá trị so PO = **5.000.000 VND** nếu được vốn hóa.
4. Trước chuyển: AuC **92.000.000 VND**. Sau chuyển toàn bộ: AuC giảm **92.000.000**, completed asset tăng **92.000.000**, tổng hai tài sản **92.000.000 VND**, không phải 184 triệu.
5. **125.000.000 / 60 ≈ 2.083.333,33 VND/tháng** theo giả định đủ tháng; ngày bắt đầu và số tháng khấu hao thực tế phụ thuộc key, period control và asset value date.
6. **Không.** Cost center của asset master thường là receiver của depreciation; cần xem PO assignment, asset APC transaction, FI journal và CO lines để kết luận.

</details>

## 15. Checklist nghiệm thu cho SAP Functional

Một quy trình mua sắm tài sản liên phân hệ được đánh giá có khả năng kiểm chứng khi:

- [ ] Yêu cầu CAPEX/OPEX đã được phê duyệt và phân loại rõ theo chính sách; các khoản thuế, phí, đào tạo, bảo trì được xem riêng.
- [ ] PO account assignment category **A/K/F/P** phù hợp và reference object chính xác theo company code/plant.
- [ ] Asset master có asset class, account determination, depreciation areas, asset value date/terms và CO assignments hợp lệ.
- [ ] Chế độ **valuated/non-valuated GR** được ghi nhận; người kiểm thử giải thích chính xác bước nào làm phát sinh APC.
- [ ] PO history, goods receipt, invoice receipt, GR/IR và vendor/AP đối chiếu theo **cùng PO item, currency và posting period**.
- [ ] Số nguyên giá được vốn hóa phân biệt rõ với VAT khấu trừ, tax không khấu trừ, chi phí kỳ và price difference.
- [ ] Nếu dùng investment measure, có investment profile, AuC, capitalization structure, settlement rule và đầy đủ chứng từ periodic/final settlement.
- [ ] Tổng giá trị chưa/đã settle sang AuC và completed asset được đối chiếu **không đếm đôi**.
- [ ] Khấu hao thực tế và cost center/order nhận chi phí khớp asset master tại thời điểm có hiệu lực.
- [ ] Có bằng chứng FI-AA–FI-GL–AP–CO/PS theo ledger/depreciation area và cách xử lý các posting bị hủy, chỉnh giá hoặc ghi vào kỳ khác.
- [ ] Chủ sở hữu quy trình (MM, FI-AA, FI/AP, CO/PS) cùng xác nhận kết quả và lưu số chứng từ để kiểm toán.

**Kết luận nghiệp vụ:** Mua tài sản là một quy trình nối **mục đích chi tiêu → đối tượng nhận giá trị → thời điểm ghi nhận → chứng từ kế toán → quản trị chi phí và khấu hao**. Trước khi xử lý chênh lệch, SAP Functional phải xác định giao dịch đi theo đường **asset trực tiếp**, **chi phí cost center** hay **investment measure/AuC**, rồi đối chiếu từng sự kiện theo cùng khóa dữ liệu và kỳ ghi sổ.

## 16. Tài liệu SAP tham khảo

- [SAP Learning — Outlining the Procurement of Fixed Asset Process](https://learning.sap.com/courses/asset-accounting-integration-aspects/outlining-the-procurement-of-fixed-asset-process_c77b4006-112e-4ada-b980-bffef3b28802): purchase requisition/PO account assignment A, GR, IR và điểm khác biệt valuated/non-valuated GR.
- [SAP Learning — Executing Procurement of Fixed Asset Process for Valuated Goods Receipt](https://learning.sap.com/courses/asset-accounting-integration-aspects/executing-the-procurement-of-fixed-asset-process-for-valuated-goods-valuated-goods_fb1f621d-4b67-4de2-9ff3-1e0e64c3b703): tài sản được ghi giá trị tại GR và invoice adjustment.
- [SAP Learning — Executing Procurement of Fixed Asset Process for Non-Valuated Goods Receipt](https://learning.sap.com/courses/asset-accounting-integration-aspects/executing-the-procurement-of-fixed-asset-process-for-non-valuated-goods_e2eee1ef-63be-42e7-9ff2-5717603d9236): ghi giá trị tại invoice, GR không tạo FI-AA acquisition.
- [SAP Learning — Processing Acquisitions](https://learning.sap.com/courses/configuring-asset-accounting-in-sap-s4hana/processing-acquisitions): integrated acquisition, technical clearing account, asset value date và depreciation.
- [SAP Learning — Assigning Management Accounting Objects to Fixed Assets](https://learning.sap.com/courses/configuring-asset-accounting-in-sap-s4hana/assigning-management-accounting-objects-to-fixed-assets): cost center, internal order, WBS và cost allocation khi khấu hao.
- [SAP Learning — Making Changes to Asset Master Data](https://learning.sap.com/courses/asset-accounting-processes/making-changes-to-asset-master-data_ec0e32bb-535c-40f0-bd79-167d99a59273): time-dependent cost center assignment và vai trò trong khấu hao.
- [SAP Learning — Executing Period-End Closing Procedures for Investment Projects](https://learning.sap.com/courses/exploring-investment-projects-in-sap-s-4hana/executing-period-end-closing-activities_a362398a-e47c-45fd-b16f-39bce45fb32f): cost collection trên order/WBS và settlement sang AuC.
- [SAP Help — Acquisition (FI-AA)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/67e323b7117e4c91869c258933f47182/16d44e52ecbacc71e10000000a44176d.html): phân biệt direct capitalization với asset under construction.
- [SAP Help — Control Functions of the Investment Profile](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/a6bcb3e6679b4a31a9441939ec9430db/31a1c6535e601e4be10000000a174cb4.html): investment measures và cơ chế tạo/điều khiển AuC.
- [SAP Help — Assets Under Construction: Management and Settlement](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/894dbc43f6d34a7aaf23d5fed6794aad.html): lựa chọn investment project WBS/AuC và settlement tùy SAP S/4HANA Cloud edition.

> **Lưu ý triển khai:** Nội dung là mô hình nghiệp vụ và ví dụ kiểm thử. Không áp đặt mã tài khoản, asset class, phương pháp khấu hao, giới hạn vốn hóa hay settlement rule khi chưa có quyết định từ FI-AA/CO và tài liệu SAP đúng phiên bản/edition. Số liệu kế toán trình bày theo **hiệu ứng ròng minh họa**; hãy đọc chứng từ thực tế để kiểm chứng các dòng hạch toán theo ledger và technical clearing.
