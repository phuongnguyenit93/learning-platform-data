# Đối chiếu tồn kho định giá với tài khoản vật tư và các tài khoản trung gian

## 1. Bối cảnh, phạm vi và mục tiêu

Khi khóa sổ tháng, bộ phận kho có thể báo cáo **500 triệu VND hàng tồn kho**, còn bảng cân đối tài khoản FI hiển thị **503 triệu VND** ở các tài khoản tồn kho. Ở cùng kỳ, tài khoản **GR/IR** có số dư Có **20 triệu VND**. Câu hỏi không phải là cộng 20 triệu vào 500 triệu cho đủ 503 triệu, mà là xác định:

- **Giá trị tồn kho định giá trong MM** được tính theo vật tư, valuation area, loại tồn, kỳ và loại tiền tệ nào?
- **Tài khoản tồn kho trên FI** có chứa đầy đủ những nghiệp vụ đã làm tăng/giảm giá trị vật tư hay có bút toán thủ công, chuyển sai tài khoản hoặc lệch kỳ?
- **Các tài khoản trung gian**, đặc biệt **GR/IR**, đang phản ánh nghĩa vụ/chứng từ chưa khớp nào và có cần xử lý trước khóa sổ không?
- Các nghiệp vụ liên quan **mua hàng MM**, **sản xuất PP/CO**, **bán hàng SD**, **đánh giá giá và ngoại tệ FI/Material Ledger** đã hoàn tất, cùng ngày chốt chưa?

Bài này thuộc chương **Đối chiếu và khóa sổ** của **SAP_FUNCTIONAL**. Người học sử dụng kỹ năng cấu hình và kiểm chứng quy trình SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ vật tư và bút toán liên phân hệ để giải thích chênh lệch. Trọng tâm là **đối chiếu giá trị tồn kho định giá với các tài khoản kiểm soát tồn kho, GR/IR và những tài khoản đối ứng liên quan**, từ đó xây dựng bằng chứng khóa sổ.

Sau bài học, người học có thể:

1. Phân biệt **số lượng tồn kho**, **giá trị tồn kho MM/Material Ledger**, **số dư G/L tồn kho FI** và **số dư tài khoản trung gian**.
2. Xác định phạm vi so sánh thống nhất: company code, valuation area, fiscal period, posting date, ledger, currency, valuation class, special stock và stock type.
3. Truy các tài khoản qua khóa hạch toán **BSX**, **WRX**, **GBB**, **PRD** và các nghiệp vụ FI/MM/PP/SD tương ứng, không nhầm khóa transaction với mã tài khoản G/L.
4. Tính được cầu đối chiếu tồn đầu kỳ đến cuối kỳ và phân tích **GR đã nhận nhưng chưa hóa đơn** hoặc **hóa đơn đã ghi nhưng chưa nhận hàng**.
5. Đề xuất cách xử lý sai lệch dựa trên chứng từ nguồn, xác định đúng điểm khóa kỳ và lưu hồ sơ có thể kiểm toán.

> **Nguyên tắc:** Giá trị **stock** và số dư **GR/IR** là hai đối tượng đối chiếu riêng. GR/IR khác 0 không tự chứng minh tồn kho MM lệch FI. Ngược lại, báo cáo số lượng tồn khớp không chứng minh giá trị tồn đã đúng.

## 2. Ba lớp số liệu cần đối chiếu

| Lớp | Đối tượng trả lời câu hỏi | Nguồn thông tin thường dùng | Rủi ro khi đọc sai |
|---|---|---|---|
| **MM – số lượng tồn** | Còn bao nhiêu EA, kg, lít… theo material, plant, storage location, batch, stock type? | Stock overview/stock reports, material documents, báo cáo lịch sử phù hợp | Lấy unrestricted stock so với tổng tồn; nhầm on-hand với hàng đang vận chuyển |
| **MM/Material Ledger – giá trị tồn kho định giá** | Vật tư được định giá bao nhiêu tại valuation area, kỳ và currency tương ứng? | Báo cáo stock value/stock balances, valuation data, Material Ledger khi dùng | Nhân quantity × giá hiện tại cho tất cả kỳ và coi là số dư thực |
| **FI – sổ cái G/L** | Những tài khoản tồn kho và trung gian còn số dư bao nhiêu tại company code, ledger, kỳ, currency? | G/L line items, trial balance và accounting documents | Gộp GR/IR, price difference hoặc chi phí vào tài khoản tồn kho mà không có căn cứ mapping |

**Số lượng vật tư** và **giá trị của nó** có quan hệ nhưng không đồng nhất. Với price control **S**, giá tiêu chuẩn có thể là cơ sở cho nhiều nghiệp vụ; với **V**, giá bình quân biến động theo các giao dịch định giá. Việc có **price unit**, tỷ lệ hao hụt, làm tròn, chuyển kỳ, tồn âm, split valuation hoặc **Material Ledger/Actual Costing** khiến cách kiểm chứng giá trị phức tạp hơn phép nhân một con số ở thời điểm hiện tại.

**FI G/L** lưu bút toán theo tài khoản và các chiều kế toán. Báo cáo tồn kho MM có thể chi tiết theo material và valuation area; báo cáo FI có thể chứa nhiều vật tư gộp vào cùng một G/L. Đối chiếu phải dùng **bảng ánh xạ valuation class → G/L tồn kho**, rồi cộng về cùng phạm vi.

### 2.1. Sơ đồ từ luồng nghiệp vụ tới sổ

~~~mermaid
flowchart LR
    A["Goods receipt PO / MM"] --> B["Material document"]
    B --> C["Tồn kho, giá trị vật tư"]
    B --> D["FI accounting document"]
    D --> E["BSX – inventory G/L"]
    D --> F["WRX – GR/IR G/L"]
    G["Supplier invoice / MM-IV"] --> H["FI accounting document"]
    H --> F
    H --> I["Payable / tax / price difference nếu có"]
    J["GI 261, GR 101 sản xuất, PGI 601"] --> K["Material & FI documents"]
    K --> C
    K --> E
    K --> L["GBB / order / COGS và CO"]
    M["Valuation / closing adjustments"] --> N["FI / Material Ledger"]
    N --> C
    N --> E
~~~

Sơ đồ nêu **các luồng điển hình**, không bảo đảm mọi chứng từ vật tư đều phát sinh FI document. Chuyển stock type trong cùng đối tượng định giá hoặc chuyển vị trí kho không thay đổi giá trị có thể chỉ cập nhật số lượng/phân loại tồn. Ngược lại, bút toán điều chỉnh giá trị tồn khi đánh giá cuối kỳ có thể xuất hiện theo cơ chế định giá mà không phải một GR mới.

## 3. Khóa phạm vi trước khi so sánh

Một kết luận lệch **3 triệu VND** chỉ hợp lệ khi hai vế thực sự là cùng tập dữ liệu.

| Chiều dữ liệu | Cần thống nhất | Dấu hiệu sai phạm vi |
|---|---|---|
| **Company code / legal entity** | Tài khoản FI và valuation areas thuộc cùng company code | G/L tổng của hai company code so với tồn một plant |
| **Valuation area** | Plant hoặc company code tùy thiết kế định giá | Tổng tồn của plant 1000 so với FI cho cả company code |
| **Material và valuation class** | Vật tư thuộc đúng valuation class, account determination và tài khoản | Gộp thành phẩm với vật tư thương mại nhưng bỏ một tài khoản BSX |
| **Split valuation / valuation type** | Phân loại hàng được định giá riêng nếu áp dụng | So lượng tổng batch với giá chỉ của valuation type A |
| **Stock type / special stock** | Unrestricted, QI, blocked, returns, stock in transit; hàng ký gửi, sales order stock, project stock… | Cộng hàng không thuộc sở hữu công ty vào giá trị FI hoặc bỏ tồn được định giá đặc biệt |
| **Fiscal year, period và cutoff** | Cùng ngày hạch toán kết thúc kỳ và cùng thời điểm snapshot | MM chốt cuối tháng, FI đã nhận bút toán hạch toán lùi kỳ |
| **Ledger / accounting principle** | G/L theo ledger, valuation view/accounting principle và kỳ đóng sổ thích hợp | So số dư ledger nhóm với giá trị valuation theo sổ địa phương |
| **Currency và số thập phân** | Local currency / company code currency hoặc currency type khác được chọn nhất quán | MM là VND, FI là USD; nhầm giá trị gốc với giá trị quy đổi |
| **Trạng thái posting** | Chỉ tính chứng từ đã hạch toán theo cut-off, loại trừ bản nháp/chưa post | Lấy purchase order/planned order như thể đã tạo tồn giá trị |

Nếu sử dụng **SAP S/4HANA với Universal Journal và Material Ledger**, cần phân biệt số liệu theo **currency type, ledger, kỳ và valuation view**, nhất là khi có actual costing hoặc parallel valuation. Các phương pháp xem chi tiết có thể khác SAP ERP cổ điển; kiểm tra ứng dụng, release và cấu hình của hệ thống đang vận hành.

### 3.1. Vì sao chênh thời điểm có thể tạo “lệch giả”?

Giả sử vật tư có GR giá trị **10 triệu VND**, posting date **ngày 31/03**, nhưng người kiểm tra chụp báo cáo MM lúc **18:00 ngày 31/03** trước khi chứng từ được post lúc **20:00**, rồi lấy FI balance sau thời điểm 20:00. FI thể hiện giá trị +10 triệu, MM snapshot cũ chưa có. Cần lập lại số liệu tại **cùng cutoff với dữ liệu đã chốt**, thay vì hạch toán thêm phiếu để ép hai báo cáo đồng nhất.

Phải phân biệt **document date**, **posting date**, thời điểm chứng từ được lưu và **ngày hệ thống cập nhật/report được chạy**. Khi kiểm tra số dư quá khứ, dùng báo cáo stock/value lịch sử thích hợp thay vì mặc định stock overview hiện tại chính là tồn tại ngày chốt.

## 4. Tài khoản vật tư và các tài khoản đối ứng

Trong cấu hình **automatic account determination** của SAP MM, những khóa như **BSX**, **WRX**, **GBB**, **PRD** biểu thị loại bút toán cần xác định tài khoản; chúng **không phải số hiệu G/L account**. Tài khoản thực tế còn phụ thuộc chart of accounts, valuation grouping, valuation class, account modifier, nghiệp vụ và các thiết lập liên quan. Trong hệ thống cổ điển, có thể tra cứu bằng **OBYC**; phương thức cấu hình cụ thể thay đổi theo phiên bản SAP.

| Khóa/nhóm tài khoản | Vai trò thường gặp | Phải đối chiếu với |
|---|---|---|
| **BSX – Inventory Posting** | Tài khoản G/L phản ánh giá trị hàng tồn kho được định giá | Stock valuation theo material–valuation area, valuation class và currency |
| **WRX – GR/IR Clearing** | Tài khoản trung gian cho chênh thời điểm/số lượng/giá giữa nhận hàng và nhận hóa đơn | PO item, GR, invoice receipt, credit memo, subsequent debit/credit và open items |
| **GBB – Offsetting Entry for Inventory Posting** | Tài khoản đối ứng của các movement không dùng WRX, với account modifier tùy nghiệp vụ (ví dụ xuất cho lệnh, GR thành phẩm, điều chỉnh tồn) | Material document, movement type, object/CO receiver, FI entry |
| **PRD – Price Difference** | Chênh lệch giá trong các điều kiện hạch toán thích hợp | Giá đặt hàng, giá định giá, invoice, price control, material ledger/closing |
| **Các tài khoản khác nếu có** | Chênh ngoại tệ, chi phí nhập hàng, tồn đang đi đường, kiểm kê, GR/IR đặc thù hoặc đánh giá cuối kỳ | Bản chất business process, transaction key thực tế và policy kế toán |

**Không** gom mọi GBB hoặc PRD vào giá trị BSX khi tính stock. Cũng **không** coi GBB là một tài khoản trung gian cần xóa số dư về 0 trong mọi trường hợp: nó có thể là chi phí sản xuất, chi phí bán hàng hoặc tài khoản khác theo thiết lập. **WRX** mới là trường hợp cần phân tích GR/IR theo *chứng từ đối ứng* và xử lý tồn đọng theo quy tắc clearing.

### 4.1. Những chuyển động phổ biến qua phân hệ

| Nghiệp vụ minh họa | Số lượng/giá trị tồn | Bút toán Nợ/Có điển hình đối với hàng được định giá | Góc đối chiếu |
|---|---|---|---|
| **101 – GR từ PO** | Tồn tăng khi nhập vào stock được định giá | Nợ inventory (**BSX**), Có GR/IR (**WRX**) | GR/MM ↔ G/L tồn ↔ WRX |
| **MIRO – supplier invoice** | Không mặc định làm tăng quantity; có thể ảnh hưởng giá trị stock theo price control | Nợ WRX, Nợ tax/price difference hoặc stock adjustment nếu áp dụng, Có AP | Invoice ↔ PO/GR ↔ WRX/AP/tax |
| **261 – GI vật tư cho production order** | Vật tư nguyên liệu giảm | Nợ chi phí production order/đối ứng (**GBB** phù hợp), Có inventory (**BSX**) | MM material doc ↔ PP/CO order ↔ FI |
| **101 – GR thành phẩm từ production order** | Thành phẩm tăng | Nợ inventory (**BSX**), Có đối ứng production order (**GBB/AUF** trong luồng thường gặp) | Finished goods stock ↔ production order credit |
| **601 – PGI từ outbound delivery** | Thành phẩm/hàng thương mại giảm | Nợ giá vốn/đối ứng thích hợp, Có inventory (**BSX**) | SD delivery ↔ MM/FI ↔ COGS |
| **321 – QI → unrestricted cùng valuation** | Tổng lượng và giá trị tồn cùng đối tượng định giá thường không đổi | Có thể không có bút toán FI giá trị mới | Kiểm tra stock type và material doc |
| **Scrap/physical inventory difference** | Có thể giảm/tăng lượng và giá trị | Bút toán vào tài khoản chi phí/chênh lệch và BSX theo cấu hình | Biên bản kiểm kê ↔ MM document ↔ FI/CO |

Các bút toán là **mô hình minh họa**, không phải công thức bắt buộc cho mọi setup. Special stock, non-valuated stock, split valuation, Material Ledger, movement tùy chỉnh hoặc các tình huống mua hàng không có inventory posting có thể cho đường tài khoản khác.

## 5. Phương pháp đối chiếu giá trị tồn MM với sổ FI

Tại cùng **kỳ kế toán, valuation area, currency/ledger và phạm vi tài khoản**, xây dựng hai vế độc lập:

~~~text
A = Giá trị tồn kho định giá theo MM/Material Ledger tại cutoff

B = Tổng số dư Nợ thuần của tất cả G/L inventory liên quan
    theo FI tại cùng cutoff (đã xét mapping và phạm vi)

Chênh lệch MM–FI = B - A

Nếu B - A = 0: số dư giá trị cân đối theo phạm vi đã kiểm.
Nếu B - A ≠ 0: phân tích chứng từ, mapping, kỳ, currency
               và hạch toán trực tiếp; không tự chỉnh BSX.
~~~

**Hai bước phân tích bổ trợ:**

1. **Phân tích theo biến động (roll-forward):** lấy giá trị đầu kỳ cộng các biến động định giá đã được post trong kỳ, đối chiếu với giá trị cuối kỳ.
2. **Phân tích theo tài khoản/valuation class:** xem vật tư nào kết vào G/L nào, chênh nào tập trung ở account, valuation area hoặc loại nghiệp vụ nào.

Không thể kết luận “MM-FI khớp” nếu chỉ so một G/L inventory trong khi doanh nghiệp có nhiều valuation classes, nhiều loại tồn được định giá hoặc nhiều tài khoản inventory khác nhau.

### 5.1. Công thức roll-forward

\[
\begin{aligned}
\text{Giá trị tồn cuối kỳ}
= {} & \text{Giá trị tồn đầu kỳ}\\
& +\text{Nhập kho có định giá}\\
& -\text{Xuất kho có định giá}\\
& \pm\text{Chuyển/điều chỉnh có ảnh hưởng giá trị}\\
& \pm\text{Chênh lệch định giá/Material Ledger theo kỳ}.
\end{aligned}
\]

**Không** tự điền mọi **planned receipt**, **purchase order**, **open warehouse task** vào roll-forward vì đó chưa chắc là stock posting đã hạch toán. Với giao dịch dùng **moving average price V**, cần lấy **giá trị giao dịch thực tế** từ hệ thống, không dùng một đơn giá cuối kỳ nhân toàn bộ quantity của từng chứng từ.

### 5.2. Vì sao số lượng khớp nhưng giá trị lệch?

Các trường hợp có thể gồm:

- FI có bút toán điều chỉnh trực tiếp vào account inventory mà MM không có thay đổi định giá tương ứng.
- **Price control, valuation class, valuation type**, price unit hoặc ngày hiệu lực của giá được chọn sai.
- Một phần stock là **non-valuated special stock** hoặc nằm ngoài phạm vi owner/valuation area đang lấy.
- **Invoice price differences, exchange rate differences**, credit memo, subsequent debit/credit, stock revaluation hoặc Material Ledger closing làm thay đổi giá trị nhưng không đổi quantity.
- Báo cáo MM và FI lấy **khác ledger/currency/kỳ**; có bút toán lùi ngày hay chưa hoàn tất closing.
- Manual journal hoặc migration balance được đưa vào G/L, nhưng chưa được đối chiếu với số dư vật tư ban đầu.

Ngược lại, số lượng lệch vẫn có thể do GR/GI sai hoặc stock type/plant không đúng mà báo cáo tổng G/L nhất thời vẫn tình cờ có cùng số dư. Cần kiểm tra **quantity và value** như hai trục riêng.

## 6. GR/IR: tài khoản trung gian cần phân tích độc lập

Trong mua hàng có định giá, **GR/IR** là tài khoản nối nghiệp vụ **nhận hàng** với **ghi nhận hóa đơn nhà cung cấp**. Số dư chưa về 0 tại cutoff thường biểu thị các **trường hợp chưa khớp**, không mặc nhiên là sai sót.

### 6.1. Ví dụ PO nhận đủ 80 chiếc, hóa đơn mới đến cho 60 chiếc

Giả sử vật tư **RM-100** mua ở company code **VN01**, plant **1000**, PO item ghi **80 EA × 500.000 VND/EA**, không có thuế, phí, tỷ giá, chênh giá, trả hàng hoặc nghiệp vụ khác. GR 101 đã post đủ 80 EA; nhà cung cấp mới lập hóa đơn được ghi nhận cho 60 EA, đúng đơn giá PO. Giả định giao dịch được cấu hình với GR/IR như sơ đồ thường gặp:

| Nghiệp vụ | Nợ | Có | Giá trị |
|---|---|---|---:|
| GR 101: nhận **80 EA** | Inventory/BSX | GR/IR/WRX | **40.000.000 VND** |
| Invoice receipt: **60 EA** | GR/IR/WRX | Vendor/AP | **30.000.000 VND** |

Sau hai chứng từ, chưa có giao dịch khác:

~~~text
Quantity đã GR                 = 80 EA
Quantity đã ghi nhận invoice   = 60 EA
Quantity GR chưa có invoice    = 20 EA
Giá trị inventory tăng từ GR   = 40.000.000 VND
WRX Có do GR                   = 40.000.000 VND
WRX Nợ do invoice              = 30.000.000 VND
Số dư WRX Có còn mở            = 10.000.000 VND
                                 (= 20 EA x 500.000 VND)
~~~

**Đọc đúng kết quả:** tồn kho tăng **40 triệu VND** theo GR đã post; **WRX còn Có 10 triệu VND** vì còn phần hàng đã nhận chưa hóa đơn. Không trừ 10 triệu khỏi inventory cho “khớp”. Thay vào đó, liên hệ Accounts Payable/Purchasing xác định hóa đơn còn thiếu, trạng thái giao hàng, credit memo hoặc điều kiện cần xử lý.

### 6.2. Trường hợp hóa đơn đến trước nhận hàng

Một **PO item khác**, độc lập với ví dụ trên, có invoice đã ghi nhận **10 EA × 500.000 = 5.000.000 VND**, nhưng **chưa có GR**. Giả định hệ thống **cho phép invoice before goods receipt** cho item đó (ví dụ không bị điều kiện GR-based invoice verification chặn), bút toán minh họa:

| Nghiệp vụ | Nợ | Có | Giá trị |
|---|---|---|---:|
| Invoice before GR | GR/IR/WRX | Vendor/AP | **5.000.000 VND** |

WRX của item này còn **số dư Nợ 5 triệu VND**. Chứng từ AP đã phát sinh, nhưng **không có tồn kho 10 EA mới chỉ từ việc ghi invoice**. Khi GR hợp lệ được post sau đó, WRX Có có thể đối ứng phần Nợ đang mở theo quy trình clearing.

Nếu hai PO item trên cùng hạch toán vào **một tài khoản WRX**, số dư G/L **Có thuần 5 triệu VND** (10 triệu Có trừ 5 triệu Nợ) **che mất hai ngoại lệ riêng**: một item GR chưa invoice, một item invoice chưa GR. Do đó **phải đối chiếu theo PO/item và chứng từ**, không dùng số dư net để kết luận cả hai đã được xử lý.

### 6.3. Những biến số khiến số dư GR/IR không bằng số lượng × giá PO

| Tình huống | Cần kiểm tra |
|---|---|
| Giá trên invoice khác giá trên PO/GR | Price difference, price control S/V, tolerance, quy tắc GR/IR và tài khoản PRD/stock adjustment |
| Partial receipt / partial invoice | Đối chiếu theo PO item, quantity, amount, UoM và chứng từ đảo |
| Planned delivery costs / freight | Condition types, accruals, tài khoản trung gian riêng và actual charges |
| Return delivery, credit memo, subsequent debit/credit | Chứng từ nguồn, reference và số dư WRX sau đối ứng |
| GR-based invoice verification | Invoice phải tham chiếu GR cụ thể theo cấu hình; không gộp tùy tiện các GR khác nhau |
| Ngoại tệ | Document/PO currency, local currency, rate date, difference accounts và tỷ giá khi invoice/payment |
| Khác biệt làm tròn, exchange rate/price unit | Số tiền chứng từ thực và số thập phân của material/currency |
| Chứng từ tồn từ kỳ trước | Open item age, lịch sử PO, trạng thái đã nhận/đã invoiced, mức độ cần dự phòng/điều chỉnh |

Với hệ thống có giao dịch cổ điển, **MB5S** có thể hỗ trợ phân tích số dư GR/IR theo purchasing document; ứng dụng Fiori/báo cáo tương đương tùy release. **MR11** là nghiệp vụ *GR/IR account maintenance* trong những trường hợp phù hợp và có phê duyệt, không phải công cụ “xóa mọi số dư WRX” khi chưa xác minh chứng từ. Một số trường hợp khớp số dư thực hiện theo **automatic/manual clearing** đã cấu hình; việc xóa số dư bằng hạch toán thiếu chứng từ có thể che việc còn hàng chưa invoiced.

## 7. Bút toán PP và SD cũng làm thay đổi số dư tồn kho

Đối chiếu tồn kho chỉ theo PO là chưa đủ. Xuất vật tư cho sản xuất và nhập thành phẩm từ production order thay đổi tài khoản stock; giao hàng cho khách làm giảm tồn, trong khi **chứng từ kế toán có thể gắn với cả MM và CO**.

| Nghiệp vụ | Ví dụ Nợ/Có khi hàng được định giá | Tác động lên stock valuation |
|---|---|---|
| GI **261** cho lệnh sản xuất | Nợ chi phí/order qua account assignment phù hợp; Có inventory nguyên vật liệu | Nguyên vật liệu giảm |
| GR **101** thành phẩm từ production order | Nợ inventory thành phẩm; Có đối ứng ghi Có production order | Thành phẩm tăng theo giá trị GR được xác định |
| PGI **601** của outbound delivery | Nợ cost of goods sold; Có inventory thành phẩm/hàng thương mại | Thành phẩm/hàng thương mại giảm |
| Đảo các nghiệp vụ tương ứng | Hạch toán ngược tùy chứng từ tham chiếu và cấu hình | Tồn và giá trị có thể phục hồi/đổi |

Ở một số tình huống GR thành phẩm theo **standard price S**, credit lệnh có thể thấp hơn tổng chi phí thực tế đã ghi Nợ trên production order. Chênh lệch được phân tích qua **WIP/variance/settlement** theo quy trình đóng kỳ, và có thể chịu tác động **Material Ledger/Actual Costing**. Không gán phần dư của production order thành “MM–FI stock difference” chỉ vì hai số bằng nhau về độ lớn.

### 7.1. Những tài khoản nào **không** cộng thẳng vào tồn?

- **COGS (giá vốn)**: thông thường là tài khoản chi phí; xuất kho làm **Có** inventory và **Nợ** COGS, không cộng cả hai vào cùng stock balance.
- **GR/IR (WRX)**: phản ánh trạng thái nhận hàng và hóa đơn, không phải một phần của stock balance chỉ để đối chiếu bằng cộng/trừ.
- **Production order cost/GBB**: tập hợp hoặc đối ứng chi phí/sản lượng; phải đối chiếu riêng với order, WIP, settlement.
- **PRD/FX differences**: phản ánh chênh lệch theo logic hạch toán; chỉ ảnh hưởng giá trị tồn khi hệ thống thực sự có stock revaluation/adjustment phù hợp.

## 8. Ví dụ tổng hợp: MM stock 107 triệu, FI inventory 109 triệu

### 8.1. Giả định

Xét **company code VN01**, plant **1000**, số liệu **VND**, cùng valuation area và ledger được chỉ định để đối chiếu. Các hàng tồn được định giá, không có split valuation, special stock, VAT, ngoại tệ, Material Ledger revaluation hoặc biến động khác ngoài bảng. Số dư **tồn kho định giá đầu tháng = 70.000.000 VND** và **số dư các G/L inventory đầu tháng cũng = 70.000.000 VND**.

Trong tháng có các **material documents đã post**:

| STT | Nghiệp vụ | Biến động giá trị tồn (VND) | Giải thích |
|---|---|---:|---|
| 1 | GR 101 từ PO | **+40.000.000** | Nhận nguyên vật liệu có định giá; đối ứng GR/IR |
| 2 | GI 261 cho production order | **−10.000.000** | Xuất nguyên vật liệu cho sản xuất |
| 3 | GR 101 thành phẩm từ production order | **+15.000.000** | Nhận thành phẩm có định giá |
| 4 | PGI 601 cho đơn bán | **−8.000.000** | Giảm thành phẩm xuất giao khách |

Sau khi kiểm tra danh sách G/L inventory, nhóm khóa sổ phát hiện thêm một **journal Nợ trực tiếp vào một tài khoản inventory 2.000.000 VND**, với tài khoản đối ứng ở FI, **không có chứng từ vật tư hay nghiệp vụ định giá hợp lệ đi kèm**. Đây là dữ kiện giả định để học cách xác định nguyên nhân, chưa kết luận được phép đảo bút toán trước khi kiểm tra tham chiếu và phê duyệt.

### 8.2. Cầu từ tồn đầu tháng đến giá trị MM cuối tháng

~~~text
MM stock valuation đầu kỳ      = 70.000.000 VND
GR nguyên vật liệu             = 40.000.000 VND
GI nguyên vật liệu cho lệnh    = -10.000.000 VND
GR thành phẩm                  = 15.000.000 VND
PGI thành phẩm                 = -8.000.000 VND
-------------------------------------------------
MM stock valuation cuối kỳ     = 107.000.000 VND
~~~

Đối chiếu tổng FI inventory:

~~~text
Số dư FI inventory đầu kỳ      = 70.000.000 VND
Biến động inventory từ MM      = 37.000.000 VND
Journal Nợ inventory trực tiếp =  2.000.000 VND
-------------------------------------------------
FI inventory cuối kỳ           = 109.000.000 VND

Chênh lệch FI - MM             = 109.000.000 - 107.000.000
                               = 2.000.000 VND
~~~

**Kết luận điều tra:** phải truy bút toán **2 triệu VND** theo số document, GL, posting date, user, nguồn nghiệp vụ và lý do. Nếu bút toán là posting sai tài khoản và đã được xác nhận, Finance có thể quyết định **reversal/reclassification** thích hợp theo quy trình kiểm soát để FI inventory khớp lại **107 triệu**. Nếu đó là điều chỉnh định giá hợp lệ nhưng thiếu cập nhật giá trị MM, cần dùng đúng quy trình định giá/Material Ledger tương ứng; **không đảo tự động chỉ vì số dư không khớp**.

### 8.3. Đối chiếu GR/IR trong cùng ví dụ, theo một mục tiêu khác

Giả sử **40 triệu VND GR từ PO** ở trên tương ứng **80 EA × 500.000 VND/EA**; invoice hợp lệ đã post cho **60 EA = 30 triệu VND**; không có hóa đơn hoặc GR khác:

| Đối tượng | Số tiền (VND) | Trạng thái |
|---|---:|---|
| GR vào inventory/BSX | 40.000.000 | Stock đã nhận |
| GR vào WRX (Có) | 40.000.000 | Đã ghi nợ nghĩa vụ trung gian |
| Invoice vào WRX (Nợ) | 30.000.000 | Đã đối ứng phần nhận hóa đơn |
| **WRX còn Có** | **10.000.000** | 20 EA nhận nhưng chưa hóa đơn |

**Không** lấy 10 triệu WRX cộng hoặc trừ với 107 triệu MM để giải thích 2 triệu lệch FI inventory. Chúng là **hai phép đối chiếu khác nhau**: 2 triệu đến từ journal FI trực tiếp ở inventory; 10 triệu từ GR/IR chưa nhận hóa đơn.

### 8.4. Ma trận chứng từ kiểm toán cho ví dụ

| Nguồn | Khóa đối chiếu | Bằng chứng |
|---|---|---|
| MM stock valuation | Valuation area, material/valuation class, kỳ, VND | Giá trị đầu 70 triệu, cuối 107 triệu và biến động có chứng từ |
| FI inventory | Company code VN01, G/L từ BSX, ledger, kỳ, VND | Số dư 109 triệu, chi tiết giao dịch tạo 2 triệu khác biệt |
| P2P GR/IR | PO item, GR 80 EA, invoice 60 EA | WRX Có mở 10 triệu, nguyên nhân 20 EA còn thiếu invoice |
| PP/SD integration | Production order, GI 261, GR FG 101, delivery/PGI 601 | Đúng các biến động −10, +15, −8 triệu |
| Closing/change control | FI document gốc, owner phê duyệt, posting/reversal document nếu có | Có căn cứ xử lý chênh lệch, không sửa số lượng tồn ảo |

## 9. Chênh lệch giá hóa đơn và valuation: tránh đối chiếu sai

Đây là **ví dụ riêng**, không cộng với ví dụ 107 triệu ở mục 8. Giả sử vật tư có **price control S**, giá tiêu chuẩn **100.000 VND/EA** và PO nhận đủ **100 EA**. Không có thuế, chi phí giao hàng, ngoại tệ, Material Ledger adjustment hoặc bút toán khác. GR được định giá theo standard price, invoice lại có giá **110.000 VND/EA**.

| Giai đoạn | Nợ | Có | VND |
|---|---|---|---:|
| **GR 101, 100 EA** | Inventory/BSX | GR/IR/WRX | **10.000.000** |
| **Invoice 100 EA** | GR/IR/WRX | Vendor/AP | **10.000.000** |
| **Invoice price difference** (nếu dùng PRD theo cấu hình này) | Price difference/PRD | Vendor/AP | **1.000.000** |

Hai dòng invoice tạo **tổng Có AP 11.000.000 VND**; có thể hiển thị là một accounting document nhiều line items. Khi đó:

~~~text
WRX Có từ GR              = 10.000.000 VND
WRX Nợ từ invoice         = 10.000.000 VND
WRX còn mở                =          0 VND

Inventory increase       = 10.000.000 VND theo giá S
Price difference         =  1.000.000 VND ở PRD trong giả định
AP invoice balance       = 11.000.000 VND
~~~

**Không** kết luận “thiếu 1 triệu tồn kho” vì invoice lớn hơn inventory. Với price control **S**, phần 1 triệu có thể là **chênh lệch giá** chứ không phải giá trị stock phải tăng ngay lúc MIRO. Nếu dùng **V**, có tồn khả dụng và các điều kiện phù hợp, một phần hoặc toàn bộ chênh giá có thể điều chỉnh giá trị tồn/MAP; nếu không đủ tồn hoặc có hoàn cảnh đặc biệt, có thể hạch toán khác. **Material Ledger/Actual Costing** cũng có thể phân bổ chênh lệch về tồn/giá vốn ở cuối kỳ. Phải xem chứng từ và cách định giá thực tế trước khi đánh giá chênh.

**Trường hợp ngoại tệ:** Số liệu PO, invoice, WRX và tồn có thể được ghi ở những loại tiền tệ và tỷ giá khác nhau; một số chênh lệch là FX difference chứ không phải inventory quantity difference. Đối chiếu luôn tại cùng currency type và xác minh exchange rate type, date, tiền tệ document/local/group cùng chính sách FI.

## 10. Quy trình đối chiếu trên SAP từ đầu đến cuối

### Bước 1. Chốt phạm vi và phiên bản báo cáo

Lập một **reconciliation header** với: company code, fiscal year/period, valuation area(s), material groups/valuation classes, account list, ledger, currency type, posting date cutoff, thời gian xuất báo cáo, người lập và người soát xét. Đánh dấu trường hợp có **Material Ledger/Actual Costing**, split valuation, special stocks hay stock in transit. Chốt snapshot sau các bước posting thuộc phạm vi, hoặc ghi rõ những posting còn mở.

### Bước 2. Lấy giá trị tồn kho định giá từ MM/ML

Trong hệ thống dùng SAP GUI, có thể gặp **MB5L** (danh sách giá trị tồn kho và đối chiếu với số dư tài khoản theo phạm vi hỗ trợ), **MB5B** (tồn tại ngày hạch toán), **MMBE/MB52** (stock overview), **MM03** (master/valuation view) và công cụ **Material Ledger** như **CKM3N** khi phù hợp. Trong S/4HANA, dùng báo cáo/Fiori app được hỗ trợ bởi release đang vận hành; không suy rằng mỗi giao dịch cổ điển đều có cùng phạm vi ở mọi hệ thống.

Xác nhận báo cáo MM sử dụng **giá trị** cần so với FI chứ không chỉ **số lượng**, cùng valuation area, currency, period và loại định giá. Với stock được định giá theo batch/split valuation, lấy đủ từng valuation type và các tồn đặc biệt được định giá theo phạm vi tài khoản.

### Bước 3. Lấy số dư và line items FI

Từ G/L balance hoặc line item display (chẳng hạn **FAGLL03**, **FBL3N** nếu hệ thống hỗ trợ, hoặc ứng dụng Fiori tương đương), xuất:

- Danh sách **G/L tồn kho** xác định bởi **BSX** và account determination thực tế.
- Số dư đầu kỳ/cuối kỳ, tổng Nợ/Có và từng accounting document tại cùng **company code, ledger, kỳ, currency**.
- Reference đến material document, PO, production order, delivery hoặc chứng từ đối ứng nếu có.
- Posting date, document type, người tạo, reversal reference và mô tả để nhận diện journal thủ công.

Không dùng **tổng mọi G/L có chữ “inventory” trong tên** như một proxy đáng tin cậy: phải xuất phát từ mapping được phê duyệt, valuation class và chính sách kế toán.

### Bước 4. Lập bảng đối chiếu theo account và valuation class

Ví dụ cấu trúc:

| Valuation area | Valuation class | G/L BSX | MM stock value | FI inventory balance | Difference |
|---|---|---|---:|---:|---:|
| 1000 | VC-RM | GL-RM | 60.000.000 | 60.000.000 | 0 |
| 1000 | VC-FG | GL-FG | 47.000.000 | 49.000.000 | +2.000.000 |
| **Tổng** | | | **107.000.000** | **109.000.000** | **+2.000.000** |

Các tên **VC-RM, VC-FG, GL-RM, GL-FG** chỉ là ký hiệu của ví dụ, không phải mã định danh SAP chuẩn. Nếu một G/L nhận nhiều valuation classes hoặc nhiều plants, báo cáo chi tiết và khóa phân bổ phải đủ để tránh **đếm G/L balance lặp lại cho mỗi material**.

### Bước 5. Truy số liệu qua chứng từ vật tư

Dùng **MB51** hoặc ứng dụng material document tương đương để tìm các movement liên quan như **101**, **102**, **261**, **262**, **601**, **602**, kiểm kê, chuyển kho và scrap. Với mỗi nghi vấn:

1. Xác minh material, valuation area, movement type, quantity, UoM và **posting date**.
2. Mở accounting document liên kết, kiểm tra **G/L, Nợ/Có, currency và value**.
3. Nếu không có accounting document FI, xác minh đó là chuyển động không có ảnh hưởng định giá hay có exception cần điều tra.
4. Đối chiếu reversal, cancellation và chứng từ đến sau cutoff; không tính đồng thời bản dự thảo hoặc lệnh chưa post.

### Bước 6. Phân tích GR/IR theo chứng từ mua hàng

Tách **WRX** khỏi nhóm tài khoản inventory. Sử dụng công cụ phân tích GR/IR theo PO item, chẳng hạn **MB5S** khi được hỗ trợ, để kiểm tra:

- PO, item, vendor, GR quantity/value, invoice quantity/value, UoM, currency, GR-based IV.
- Nhóm **GR chưa invoice** (WRX Có), **invoice chưa GR** (WRX Nợ) và khoản lệch giá/quantity hoặc khác biệt chứng từ.
- Độ tuổi của số dư và lịch sử return, credit memo, cancellation, subsequent debit/credit.
- Những khoản thực sự đã được đối ứng nhưng còn open item do quy tắc clearing; kiểm tra clearing status/matching criteria.

Những trường hợp không còn khả năng nhận hóa đơn, không còn hàng hoặc đã kết thúc PO cần **điều tra và xin phê duyệt trước khi thực hiện GR/IR maintenance hoặc điều chỉnh**. Không chạy MR11 hay clearing chỉ để đưa WRX về 0 trước audit.

### Bước 7. Đối chiếu PP/CO, SD, đánh giá cuối kỳ

Truy **production orders** (GI vật tư, confirmations, GR thành phẩm, order cost/credit, settlement), **SD deliveries/PGI** và các posting price differences, FX/valuation, ML/actual costing nếu có. Nếu stock value sau actual costing khác stock value trước close, phải dùng **đúng mốc hoàn tất quy trình** và kiểm tra các adjustment documents đã được phản ánh trong FI.

### Bước 8. Lập sổ theo dõi chênh lệch và khóa sổ

Mỗi khoản lệch có: **mã issue, account/valuation area, material/PO/order, trị số, nguyên nhân, nguồn chứng từ, owner, đề xuất xử lý, chứng từ chỉnh sửa, bằng chứng sau sửa và trạng thái phê duyệt**. Thực hiện lại đối chiếu sau mỗi lần sửa và trước khi đóng kỳ. Nếu cần điều chỉnh kỳ đã đóng, phải qua chính sách mở kỳ/bút toán điều chỉnh phù hợp và duyệt kế toán; không tự lùi posting date.

## 11. Chẩn đoán nguyên nhân gốc

| Triệu chứng | Nhóm nguyên nhân khả dĩ | Bằng chứng/đối chiếu ưu tiên |
|---|---|---|
| **FI inventory lớn hơn MM value** | Direct FI debit inventory, material valuation thiếu, lệch currency/ledger/period | GL line items không có material doc; MM/ML balances và cutoff |
| **FI inventory nhỏ hơn MM value** | Direct FI credit inventory, bỏ G/L inventory trong mapping, lệch định giá | Danh sách BSX accounts, journal, valuation class |
| **MM quantity khớp, stock value khác FI** | Price changes, price unit, price control, PRD/ML, split valuation | Valuation data, Material Ledger, FI posting references |
| **WRX còn Có** | Hàng đã nhận chưa invoice, phần invoice thiếu, credit/return chưa đối ứng | PO item, GR/IR report, aging và các invoice liên quan |
| **WRX còn Nợ** | Invoice trước receipt, invoice vượt GR hoặc GR/return đảo sau invoice | PO GR-based IV, invoice, GR reversal, receipt status |
| **WRX net gần 0 nhưng open items lớn** | Các số dư Nợ và Có bù trừ giữa nhiều PO items | Phân tích từng open item theo PO/item/aging |
| **Có 101 nhưng không thấy FI tăng inventory** | Stock không được định giá, đặc thù special stock, hoặc báo cáo sai valuation/period | Material document, accounting document, valuation setup |
| **Có 321 nhưng FI không có journal** | Chuyển QI → unrestricted trong cùng đối tượng định giá | Stock type before/after; không bắt buộc có FI amount |
| **PP production order còn số dư** | Chưa GR đủ, chi phí chưa hoàn tất, WIP/variance/settlement chưa chạy | Order cost, GR credit, trạng thái và closing logs |
| **Inventory valuation đổi sau close** | Material Ledger/Actual Costing, price change/revaluation, FX policy | ML costing run, chứng từ revaluation, G/L theo currency |
| **Báo cáo MM/FI chỉ lệch ở tháng trước** | Backposting, reversal sau cutoff, period mismatch, snapshot không đồng nhất | Posting dates, document history, reopen period/change logs |
| **Stock tổng cân, nhưng nguyên vật liệu/thành phẩm lệch nhau** | Valuation class mapping, chuyển account sai, manual reclassification | BSX account mapping và từng material/value movement |
| **Chênh kỳ đầu sau migration** | Số dư vật tư và GL opening load không đồng nhất | Migration reconciliation, opening material/GL postings, approval |

Khi xác định nguyên nhân, **đừng nhảy ngay sang điều chỉnh G/L**. Nếu gốc là material document sai quantity, sửa đúng nghiệp vụ vật tư có chứng từ và tác động accounting. Nếu gốc là financial journal sai account, xử lý bằng FI theo thẩm quyền. Nếu gốc là cấu hình account determination, sửa có kiểm soát và kiểm thử lại các scenario chịu tác động.

## 12. Kiểm soát kỳ và tài khoản trung gian trước khi khóa sổ

| Điểm kiểm soát | Điều kiện xác nhận | Owner điển hình |
|---|---|---|
| **Goods movements cutoff** | GR/GI, return, transfer, scrap và kiểm kê thuộc kỳ đã được post hoặc ghi nhận pending rõ ràng | Warehouse/MM/PP |
| **Invoice verification cutoff** | Supplier invoices, credit memo, subsequent debit/credit đã xử lý đúng kỳ; invoice blocked có lý do | AP/MM |
| **GR/IR ageing** | Số dư WRX theo PO item được giải thích; ngoại lệ lâu ngày có owner và quyết định | AP/Purchasing/Finance |
| **Production order closing** | GI/GR, confirmations, WIP/variance/settlement phù hợp đã hoàn tất | PP/CO/Finance |
| **Inventory valuation / Material Ledger** | Phương pháp giá, price changes, actual costing và currency valuation đã chạy đúng trình tự nếu áp dụng | Cost Accounting/FI |
| **FI account reconciliation** | MM valuation và FI BSX khớp theo ledger/currency; khác biệt có bằng chứng và phê duyệt | GL Accounting |
| **Manual journal review** | Mọi direct posting vào inventory/GRIR được phân tích theo policy, reference và authorization | GL Controller |
| **Lock period / audit package** | Kỳ MM/FI được đóng phù hợp sau khi chốt chứng từ, bằng chứng và phê duyệt | Finance Closing Owner |

Không có yêu cầu phổ quát rằng **mọi tài khoản WRX phải bằng 0 cuối mỗi tháng**. Hàng đã nhận nhưng chưa có hóa đơn hợp lệ có thể tạo accrual/công nợ trung gian chính đáng. Mục tiêu là **số dư có thể giải thích và có khả năng đối ứng**, cùng chính sách ghi nhận rủi ro/cắt kỳ phù hợp.

## 13. Thực hành: đối chiếu một kỳ có WRX và journal sai tài khoản

### Đề bài

Company code **VN20**, valuation area **plant 2000**, cùng một ledger và tiền tệ **VND**, có giá trị tồn kho định giá đầu tháng **24.000.000 VND**, trùng số dư FI inventory đầu tháng. Trong tháng có các nghiệp vụ MM đã post:

| Nghiệp vụ | Giá trị ảnh hưởng inventory (VND) |
|---|---:|
| GR nguyên vật liệu từ PO | +30.000.000 |
| GI 261 nguyên vật liệu cho production order | −6.000.000 |
| GR thành phẩm 101 từ production order | +9.000.000 |
| PGI 601 thành phẩm | −7.000.000 |

Không có giá trị điều chỉnh khác ở MM/ML. Kiểm tra G/L cuối kỳ phát hiện thêm một **FI journal Nợ inventory trực tiếp 1.000.000 VND**, không có chứng từ material hoặc định giá liên quan; bút toán đang chờ Finance xác minh.

PO tạo GR **30.000.000 VND** tương ứng **60 EA × 500.000 VND**, invoice mới ghi cho **45 EA**, đúng giá và không thuế. Ở một PO item **khác**, invoice cho **5 EA × 500.000 VND = 2.500.000 VND** đã được hạch toán trước GR, theo quy trình cho phép invoice before GR, nhưng chưa nhận hàng. Không có chứng từ WRX, PRD, ngoại tệ hoặc chi phí giao hàng khác; giả sử tất cả các item này dùng **cùng một tài khoản WRX** và chưa có clearing khác.

**Yêu cầu:**

1. Tính **MM inventory value cuối kỳ**, **FI inventory balance cuối kỳ** và chênh lệch FI−MM.
2. Xác định **WRX còn Có ở PO đầu**, **WRX còn Nợ ở PO thứ hai** và **số dư Có/Nợ thuần** trên G/L WRX. Giải thích vì sao số dư thuần không thay được đối chiếu theo item.
3. Có được cộng số dư WRX vào tồn MM để “sửa” chênh inventory không? Giải thích bằng bản chất tài khoản.
4. Nêu quy trình xác minh journal 1 triệu trước khi sửa, và bằng chứng để công nhận khoản WRX còn mở là hợp lệ.
5. Giả sử journal 1 triệu đã được xác định ghi sai inventory và **Finance phê duyệt đảo đầy đủ, không có posting khác**: số dư FI inventory sau đảo là bao nhiêu?

<details>
<summary><strong>Đáp án và tự đối chiếu</strong></summary>

**1. Giá trị tồn kho:**

~~~text
MM cuối kỳ = 24.000.000 + 30.000.000 - 6.000.000
           + 9.000.000 - 7.000.000
           = 50.000.000 VND

FI inventory cuối kỳ = 50.000.000 + 1.000.000
                     = 51.000.000 VND
Chênh lệch FI - MM   = +1.000.000 VND
~~~

**2. GR/IR theo PO item:**

- PO thứ nhất: GR 60 EA = **30.000.000 VND Có WRX**; invoice 45 EA = **22.500.000 VND Nợ WRX**; còn **15 EA tương ứng 7.500.000 VND Có WRX**.
- PO thứ hai: invoice trước GR **5 EA = 2.500.000 VND Nợ WRX**.
- Tổng G/L WRX nếu gộp hai item: **7.500.000 Có − 2.500.000 Nợ = 5.000.000 VND Có thuần**. Con số 5 triệu không thể hiện được nguyên nhân và trách nhiệm theo từng PO item.

**3.** Không cộng/trừ 5 triệu WRX để sửa 1 triệu lệch inventory. **BSX/inventory** phản ánh giá trị hàng tồn đã được định giá; **WRX/GRIR** là tài khoản trung gian ghép nhận hàng với hóa đơn. Chúng cần được giải thích bằng hai phép đối chiếu khác nhau.

**4.** Kiểm tra số chứng từ journal, G/L, posting date, reference và người phê duyệt; xác minh có underlying stock valuation adjustment hợp lệ hay không, đối chiếu material/valuation/ML và chính sách posting. Đối với WRX, lưu PO/item, material documents GR, supplier invoices, UoM/quantity, open item amounts, trạng thái nhận/invoice và lý do còn mở có owner; không xóa số dư chỉ vì kết thúc tháng.

**5.** Sau khi đảo đúng **1.000.000 VND** journal sai đã được phê duyệt, **FI inventory balance = 50.000.000 VND**, bằng MM inventory value; WRX vẫn có hai khoản mở riêng như phần 2 cho tới khi nghiệp vụ nguồn được hoàn tất và clearing phù hợp.

</details>

## 14. Checklist bàn giao hồ sơ đối chiếu và khóa sổ

- [ ] Có **cutoff, company code, plant/valuation area, ledger, currency type, fiscal period** và người phê duyệt thống nhất.
- [ ] Đã đối chiếu **MM/ML stock valuation** với **danh sách G/L inventory từ account determination**, không bỏ/multiply valuation class.
- [ ] Đã kiểm tra **quantity** và **value** riêng; stock type, split valuation, special stock, stock in transit được xử lý đúng phạm vi.
- [ ] Có **stock roll-forward đầu–cuối kỳ** theo các material documents và các valuation adjustments đã post.
- [ ] Đã tìm các **manual FI journals, backpostings, reversals, price changes** có thể làm MM và FI khác nhau.
- [ ] Đã phân tích **WRX/GRIR theo PO/item, độ tuổi, từng bên Nợ/Có và chứng từ nguồn**, không chỉ theo số dư net.
- [ ] Đã kiểm tra **PRD, GBB, production order, COGS, FX difference và Material Ledger** khi những nghiệp vụ này có mặt.
- [ ] Mọi chênh lệch có **issue ID, owner, nguyên nhân, chứng từ nguồn, phương án xử lý, phê duyệt và readback sau sửa**.
- [ ] Không tự post journal vào inventory/WRX hoặc chạy GR/IR maintenance khi chưa có nghiệp vụ/bằng chứng hợp lệ.
- [ ] Bằng chứng khóa sổ lưu **báo cáo MM/ML, FI balances & line items, PO/GR/IR analysis, chứng từ vật tư, accounting document và closing sign-off**.

**Kết luận nghiệp vụ:** Muốn khóa sổ tồn kho đáng tin cậy, phải đối chiếu **giá trị tồn được định giá trong MM/Material Ledger với đúng các tài khoản inventory FI**, rồi **giải thích riêng từng khoản trung gian như WRX theo PO item**, đồng thời lần ngược bút toán từ **MM–PP–SD–FI/CO**. Một số dư GR/IR có căn cứ không phải lỗi inventory, còn sai lệch inventory không được che bằng cách cộng GR/IR hoặc tạo journal không có chứng từ nguồn. Chỉ khi phép đối chiếu có **cùng phạm vi, cùng kỳ, cùng currency và đầy đủ bằng chứng**, kết luận khóa sổ mới có thể kiểm toán.
