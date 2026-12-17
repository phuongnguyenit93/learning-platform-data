# Đối chiếu doanh thu, giá vốn và các giao dịch nội bộ

## 1. Mục tiêu và bối cảnh khóa sổ

Khi khóa sổ tháng, báo cáo doanh thu từ **SD Billing**, doanh thu trong **FI**, giá vốn từ **goods issue**, số liệu lợi nhuận trong **CO-PA/Margin Analysis** và các khoản giao dịch giữa công ty thành viên có thể khác nhau. Khác biệt có thể hợp lệ vì **thời điểm hạch toán**, **nguồn dữ liệu**, **cách phân loại tài khoản**, **loại tiền**, **trạng thái chứng từ** hoặc **quy tắc hợp nhất**. Cũng có thể đó là lỗi: chứng từ chưa chuyển FI, xuất kho trùng, giá vốn sai valuation, thiếu hóa đơn nội bộ hoặc loại trừ lợi nhuận nội bộ chưa thực hiện.

Bài thuộc chương **Đối chiếu và khóa sổ** trong phạm vi **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trọng tâm là thiết kế đối soát có thể tái lập từ **sự kiện SD/MM/PP → chứng từ FI/CO → báo cáo pháp nhân → báo cáo tập đoàn**.

Sau bài học, bạn có thể:

1. Xác định **doanh thu ghi sổ** và **giá vốn ghi sổ** từ chứng từ nguồn, tài khoản, kỳ hạch toán và ledger phù hợp.
2. Kiểm tra chênh lệch giữa **billing, post goods issue (PGI), FI-AR, FI-GL, CO-PA/Margin Analysis**, kể cả credit memo, return và nghiệp vụ kỳ sau.
3. Phân biệt **giao dịch nội bộ cùng pháp nhân** với **giao dịch liên công ty (intercompany)**; biết khi nào cần đối soát công nợ và khi nào cần loại trừ khi hợp nhất.
4. Tính **lợi nhuận nội bộ chưa thực hiện trong hàng tồn kho cuối kỳ** bằng ví dụ có số liệu đầy đủ.
5. Xây dựng ma trận kiểm soát khóa sổ, thử nghiệm các tình huống lệch kỳ và lưu dấu vết điều chỉnh/đảo.

> **Phạm vi kỹ thuật:** Các điểm ghi nhận doanh thu, giá vốn, COGS split, profitability analysis, actual costing và consolidation tùy phiên bản SAP ERP/ECC, SAP S/4HANA, phương pháp định giá, chuẩn mực kế toán và cấu hình thực tế. Các mã chứng từ, tài khoản và bút toán trong bài là **dữ liệu đào tạo giả định**, không phải mẫu bắt buộc cho mọi triển khai. Không được lấy đơn thuần thời điểm billing làm ngày ghi nhận doanh thu nếu quy trình có revenue recognition hoặc deferral riêng.

## 2. Sơ đồ quan hệ giữa sự kiện và số liệu ghi sổ

~~~mermaid
flowchart TD
    A["SD: Sales order"] --> B["SD/LE: Delivery / picking"]
    B --> C["PGI: giảm hàng tồn, giá vốn khi áp dụng"]
    A --> D["SD: Billing"]
    C --> E["MM material document"]
    E --> F["FI/CO: tồn kho, COGS, profitability"]
    D --> G["FI: AR, revenue, output tax khi post"]
    G --> H["Báo cáo doanh thu theo kỳ/ledger"]
    F --> I["Báo cáo giá vốn theo kỳ/ledger"]
    H --> J{"Đối soát khóa sổ"}
    I --> J
    K["Credit memo / return / reversal / accrual"] --> J
    L["Intercompany AR/AP, sale/purchase"] --> M["Đối chiếu hai pháp nhân"]
    M --> N["Loại trừ giao dịch nội bộ khi hợp nhất"]
    J --> N
~~~

Một **sales order** tạo nghĩa vụ giao hàng nhưng không mặc định tạo doanh thu FI; **picking** không đồng nghĩa PGI; **PGI** và **billing** thường là hai sự kiện có thời điểm khác nhau. FI ghi sổ theo **posting date/period** và ledger thích hợp. Chứng từ CO/Margin Analysis có thể dùng cùng giá trị FI hoặc có các điều chỉnh/phân bổ khác tùy phương pháp.

### 2.1. Ba tầng đối chiếu cần giữ riêng

| Tầng | Đối tượng | Câu hỏi chính |
|---|---|---|
| **Nghiệp vụ logistics và bán hàng** | Order, delivery, PGI, billing, return | Đã giao bao nhiêu, đã xuất kho bao nhiêu, đã lập hóa đơn bao nhiêu? |
| **Sổ kế toán pháp nhân** | FI accounting document, ledger, GL, AR, COGS, inventory | Đã ghi bao nhiêu theo **company code, kỳ và tiền tệ**? |
| **Quản trị và hợp nhất** | CO-PA/Margin Analysis, profit center, intercompany, consolidation | Lợi nhuận theo thị trường/đối tượng và **tập đoàn** là bao nhiêu sau phân bổ/loại trừ? |

Không cộng dữ liệu cùng nghiệp vụ từ ba tầng để ra một “tổng doanh thu”: chúng là những **góc nhìn của cùng các sự kiện**.

## 3. Chốt phạm vi đối soát trước khi lấy số

| Chiều đối soát | Cần khóa/ghi nhận | Sai lệch nếu bỏ qua |
|---|---|---|
| **Pháp nhân** | Company code, business partner, đối tác nội bộ | Gộp bán ngoài với bán nội bộ |
| **Ledger và chuẩn kế toán** | Leading/non-leading ledger hoặc reporting view | So số IFRS với số local GAAP khác nguyên tắc |
| **Kỳ** | Fiscal year, posting period, posting date, cutoff | PGI tháng trước, billing tháng sau bị xem là thất thoát |
| **Đồng tiền** | Document currency, local/group currency, currency type | Cộng VND với USD/EUR hoặc quy đổi lại sai tỷ giá |
| **Khóa chứng từ** | Sales order/item, delivery/item, material doc/year/item, billing/item, FI doc/year/item | Đếm trùng khi một order có nhiều deliveries/billings |
| **Trạng thái** | Posted, cancelled, reversed, blocked, parked, cleared | Đếm cả hóa đơn hủy hoặc invoice chưa vào FI |
| **Tài khoản và phân loại** | Revenue, sales deduction, COGS, inventory, accrual, AR/AP | Nhầm doanh thu gộp với doanh thu thuần |
| **Vật tư/kênh** | Material, plant, valuation area, profit center, segment | Lệch margin do mapping tổ chức |
| **Nguồn số** | Chứng từ logistics, accounting document, profitability report, consolidation entry | Phép đối chiếu giữa hai tập dữ liệu khác bản chất |
| **Ngày chụp** | Snapshot/as-of timestamp và thời điểm job cập nhật | Số sau điều chỉnh đem so với báo cáo đã khóa trước điều chỉnh |

Ví dụ, khi so **SD billed net value** với **FI revenue**, cần quyết định rõ: có gồm thuế không, có trừ chiết khấu hay credit memo không, có billing document không chuyển FI không, có doanh thu ghi tay/dồn tích trong FI không và có nghiệp vụ cần phân bổ doanh thu qua kỳ không.

## 4. Đối chiếu doanh thu: từ SD Billing đến FI

### 4.1. Những sự kiện tạo ra khác biệt

| Sự kiện hoặc trạng thái | Ảnh hưởng thông thường | Điều cần xác minh |
|---|---|---|
| Sales order đã xác nhận | Theo dõi nhu cầu/doanh số dự kiến | Chưa mặc nhiên tạo doanh thu hay AR |
| Delivery/Picking | Tiến độ giao hàng | Chưa mặc nhiên là PGI hoặc doanh thu |
| Billing document được tạo | Tạo dữ liệu tính tiền ở SD | Phải kiểm tra trạng thái **release to accounting** |
| Billing post thành công vào FI | Có thể tạo AR, doanh thu, thuế theo account determination | Accounting document, company code, posting date, GL và số tiền |
| Billing bị block/lỗi chuyển kế toán | SD có billing nhưng FI chưa có số tương ứng | Kiểm tra lỗi chuyển FI, thuế, tài khoản, kỳ mở |
| Credit memo/cancellation | Giảm hoặc đảo giá trị theo loại nghiệp vụ và kỳ | Chứng từ gốc–điều chỉnh, giá trị âm/dương và thời điểm |
| Revenue recognition/deferral | Doanh thu có thể không được ghi toàn bộ ngay tại billing | Quy tắc nghĩa vụ thực hiện, kết chuyển, accrual hoặc RAR nếu áp dụng |
| Bút toán FI thủ công | Điều chỉnh hoặc dồn tích ngoài SD | GL source, lý do, chứng từ phê duyệt và dấu vết hoàn nhập |

Trong môi trường SAP GUI hỗ trợ, có thể tra **VF03** để xem billing, **VF05** để xem danh sách, **FB03** để xem accounting document, báo cáo FI line items và các ứng dụng Fiori tương đương. Chỉ dùng transaction code như điểm định hướng: chứng từ/kỳ/tài khoản thật phụ thuộc hệ thống và quyền.

### 4.2. Công thức đối soát có điều kiện

Với một tập billing **đã chuyển FI**, cùng company code, ledger, kỳ, loại tiền, tax treatment và các mapping tài khoản được xác định:

\[
\text{Doanh thu thuần FI}
= \text{Doanh thu bán hàng FI}
- \text{Giảm trừ doanh thu FI}
\pm \text{Điều chỉnh kế toán hợp lệ}
\]

Để đi từ **billed net value** sang FI revenue, cần **bridge** rõ các khoản giảm giá, credit memo, chứng từ chưa post, bút toán dồn tích, revenue deferral, rounding và khác biệt kỳ. **Không tự mặc định tổng SD billing bằng tổng tài khoản revenue trong mọi hoàn cảnh**.

### 4.3. Phát hiện sai lệch theo chứng từ

1. Truy từ billing number + item về sales order, delivery và customer; xác minh company code, sales organization và currency.
2. Xác định billing status, cancellation indicator, liên kết accounting document và ngày hạch toán.
3. So **net value chưa thuế**, tax amount và FI line-item amounts theo đúng đơn vị tiền; chỉ dùng gross amount khi mục tiêu là AR tổng phải thu.
4. Tách sales reduction, rebates, return, credit memo và loại trừ khoản **bán nội bộ** nếu báo cáo mục tiêu chỉ gồm khách hàng ngoài tập đoàn.
5. So các dòng FI trực tiếp vào revenue/deferral/accrual và quy tắc recognition khác với SD billing.
6. Lưu danh sách các billing chưa được FI post, FI adjustments không có SD origin và các chênh lệch thời gian để xử lý.

## 5. Đối chiếu giá vốn: từ PGI đến FI/CO

### 5.1. Tại sao giá vốn không phải đơn giá bán?

Trong bán hàng tồn kho thông thường, **PGI** cập nhật movement hàng hóa, thường làm giảm inventory và ghi **cost of goods sold (COGS)** theo valuation/account determination; tuy nhiên phương thức ghi giá vốn có thể thay đổi theo sản phẩm, loại item, movement, price control, valuation view hoặc cấu hình. Giá vốn phản ánh **giá trị hàng xuất** theo chính sách kế toán, không phải doanh thu, giá niêm yết hay đơn giá trên billing.

| Nguồn | Cần lấy | Rủi ro |
|---|---|---|
| Delivery và PGI | Delivery/item, material doc/year/item, movement, quantity, posting date | Đếm picking như xuất kho hoặc bỏ PGI đảo |
| Material master và valuation | Material/plant, valuation class, standard/moving average price, price control | Lấy giá trên sales order làm COGS |
| FI document | Inventory account, COGS account, local/group values, ledger | Thiếu FI posting hoặc phân loại GL sai |
| CO-PA/Margin Analysis | Profitability segment, cost components, margin adjustment | So trường hợp COGS split với tổng giá vốn FI chưa mapping |
| Material Ledger/actual costing nếu có | Chênh lệch giá, actual cost, revaluation | Không phản ánh điều chỉnh cuối kỳ dẫn đến margin sai |
| Returns/reversal | Movement đảo, customer returns, credit memo | Ghi giảm kho đã đảo nhưng COGS chưa được bù phù hợp |

Ví dụ môi trường bán hàng SD thông thường có movement **601** khi PGI; movement đảo thường có loại tương ứng khi hủy goods issue. **Không áp dụng cứng 601** cho mọi loại giao hàng/dịch vụ hoặc hệ thống EWM. Khi kiểm chứng, đọc movement type của **material document đã post**, không chỉ trạng thái giao hàng.

### 5.2. Công thức đối soát giá vốn

Trên một phạm vi đã xác định, có thể lập:

\[
\text{COGS cuối kỳ theo FI}
= \text{COGS từ các PGI hợp lệ}
- \text{COGS của PGI đã đảo}
\pm \text{Điều chỉnh giá vốn được duyệt}
\]

Điều chỉnh có thể đến từ return, giá chênh lệch, actual costing/revaluation, phân bổ hoặc bút toán sửa có tham chiếu. Cần biết **tài khoản nào được xem là COGS** và mapping account-to-reporter của ledger, tránh cộng giá vốn **hai lần** từ FI và CO.

Một delivery có thể có nhiều item, nhiều batch hoặc nhiều lần post/reverse; vì vậy, đối chiếu nên giữ **material document + year + item + reversal reference** rồi tổng hợp ròng theo delivery item. Nếu chỉ so tổng quantity giữa SD và FI, có thể bỏ sót chênh lệch giá trị do valuation.

### 5.3. Margin và cut-off

\[
\text{Lợi nhuận gộp} = \text{Doanh thu thuần} - \text{Giá vốn}
\]

Để so biên gộp cùng kỳ, phải xét **ngày và chính sách ghi nhận** của revenue và COGS. Ví dụ PGI ngày 31/01 nhưng billing được post vào FI ngày 01/02: tháng 01 có thể có chi phí giá vốn trước khi có doanh thu tương ứng; cần kiểm tra chính sách cutoff/accrual/recognition và điều chỉnh được duyệt. Không tự sửa posting date chỉ để hai báo cáo “khớp”.

## 6. Phân biệt giao dịch nội bộ cùng pháp nhân và liên công ty

### 6.1. Giao dịch nội bộ trong cùng company code

**Stock transfer giữa storage locations, plant hoặc cost centers** có thể diễn ra trong cùng pháp nhân. Tùy valuation area, transfer pricing view và cấu hình, nghiệp vụ có thể tạo material documents, FI/CO entries hoặc phân bổ chi phí; **không được mặc định đó là doanh thu bán hàng bên ngoài**.

Ví dụ chuyển 50 EA cùng vật tư giữa hai storage locations của cùng plant, cùng company code, không thay đổi quyền sở hữu pháp lý: đây chủ yếu là **di chuyển tồn**. Không tạo doanh thu khách hàng chỉ vì một kho “giao” và kho khác “nhận”. Với **CO internal activity allocation**, chi phí có thể chuyển từ cost center cung cấp sang cost center nhận mà tổng chi phí ở cấp phạm vi kiểm soát không tạo doanh thu bán hàng pháp lý.

### 6.2. Giao dịch giữa các company codes (*intercompany*)

Khi công ty A bán hàng cho công ty B là hai pháp nhân trong cùng tập đoàn, A và B có thể có **báo cáo pháp nhân riêng**:

- **Bên bán A:** ghi doanh thu bán nội bộ, phải thu nội bộ và giá vốn từ xuất hàng theo điều kiện giao dịch đã được ghi nhận.
- **Bên mua B:** ghi hàng tồn/chi phí mua theo giá chuyển giao, khoản phải trả nội bộ và các chứng từ nhận hàng/hóa đơn tương ứng.
- **Báo cáo hợp nhất:** cần đối chiếu hai bên, loại trừ doanh thu/chi phí nội bộ, AR/AP nội bộ và phần **lãi chưa thực hiện** nằm trong hàng tồn còn giữ trong tập đoàn, theo chính sách hợp nhất.

Với **intercompany sales trong SD**, có thể có billing cho khách hàng cuối và billing nội bộ giữa selling/delivering company codes trong cùng quy trình. Với **intercompany stock transport order (STO)**, chứng từ cung ứng, giao hàng, GR, giá chuyển giao và billing giữa các company codes phụ thuộc thiết kế. **Không giả định** mọi STO hoặc cross-company movement luôn ghi doanh thu hay luôn có intercompany invoice.

| Kiểm soát | Nội bộ cùng company code | Giữa các company codes |
|---|---|---|
| Đối tác | Cost center, plant, kho hoặc profit center | Company code, intercompany customer/vendor |
| Bằng chứng nguồn | Transfer posting, CO allocation, movement | STO/PO, delivery, goods movement, invoice/billing, FI-AR/AP |
| Doanh thu pháp nhân | Thường không tạo doanh thu khách hàng theo di chuyển nội bộ | Có thể có doanh thu nội bộ nếu giao dịch mua bán pháp lý |
| Công nợ nội bộ | Không bắt buộc phát sinh AR/AP giữa pháp nhân | AR/AP nội bộ nếu có hóa đơn công nợ theo thiết kế |
| Đối soát cuối kỳ | Stock, cost center, profit center, valuation | Two-sided AR/AP, doanh thu–chi phí, hàng đang đi đường, tỷ giá |
| Hợp nhất | Phân loại lại/gộp tùy góc nhìn quản trị | Loại trừ giao dịch nội bộ và lợi nhuận chưa thực hiện khi áp dụng |

**Lưu ý về thuế và kế toán pháp nhân:** loại trừ khi hợp nhất không đồng nghĩa hủy hóa đơn pháp lý, chứng từ thuế hoặc bút toán đã ghi sổ của A/B. Chính sách VAT, thuế chuyển giá, IFRS/local GAAP và phạm vi hợp nhất phải được quyết định bởi bộ phận có thẩm quyền.

## 7. Thiết kế ma trận đối soát cuối kỳ

| ID kiểm soát | Nguồn thứ nhất | Nguồn thứ hai | Điều kiện so và bằng chứng |
|---|---|---|---|
| **REV-01** | SD billing đã chuyển FI | FI revenue, AR và tax line items | Cùng company code, ledger, kỳ, currency; phân rã net/tax/credit |
| **REV-02** | SD billing chưa chuyển FI | Danh sách blocked/error | Có ticket/owner, lý do, ngày dự kiến sửa, không báo đã post |
| **COGS-01** | Delivery PGI hợp lệ, material documents | FI inventory/COGS lines | Movement, valuation, item, ngày post; xét reversal |
| **COGS-02** | Material Ledger/actual costing, valuation adjustments | FI/CO COGS và kho | Nguồn và kỳ của giá trị điều chỉnh, không cộng trùng |
| **MARG-01** | FI revenue/COGS | CO-PA/Margin Analysis | Phân loại account và profitability dimensions; bridge các khoản phân bổ |
| **IC-01** | Bên bán A: intercompany billing/AR | Bên mua B: invoice/AP | Partner company, reference, amount, currency, tax, status, cutoff |
| **IC-02** | A: GI, intercompany revenue/COGS | B: GR, inventory/consumption | Quantity, material, batch, UoM, transfer price, in-transit |
| **IC-03** | A/B legal ledgers | Consolidation ledger/elimination entries | Loại trừ revenue/expense và AR/AP, không xóa FI legal |
| **IC-04** | B: closing inventory intercompany goods | Group cost basis | Tính unrealized profit theo lượng tồn, lịch sử giá chuyển giao |
| **PER-01** | Posting dates FI/MM/SD | Calendar close, adjustment/reversal log | Sự kiện khác kỳ, accrual/deferral có phê duyệt |

Mỗi dòng thực tế nên có **company code, fiscal year/period, ledger, currency type, GL range, document key, partner company, rule ID, tolerance, owner, job timestamp, trạng thái exception và bằng chứng kết thúc**. Với một nghĩa vụ có nhiều giao nhận hoặc hóa đơn, phải quản lý quan hệ **1:n** theo item/reference thay vì ép khớp 1:1.

~~~mermaid
flowchart LR
    A["SD Billing & Credit Memo"] --> D["Bridge Revenue"]
    B["PGI / Material Documents"] --> E["Bridge COGS"]
    C["FI/CO-PA & Adj. Journals"] --> D
    C --> E
    D --> F["Margin pháp nhân"]
    E --> F
    G["Intercompany A ↔ B"] --> H["AR/AP + doanh thu/chi phí đối ứng"]
    H --> I["Consolidation eliminations"]
    F --> I
    J["Ending Inventory từ nội bộ"] --> K["Unrealized profit elimination"]
    K --> I
    I --> L["Margin hợp nhất + audit trail"]
~~~

## 8. Tình huống thực hành A: đối chiếu doanh thu và giá vốn bán ngoài

Giả định độc lập cho company code **C001**, local currency **VND**, không thuế, không chiết khấu, không returns, không vận chuyển bổ sung và cùng ledger hạch toán:

| Dữ kiện | Giá trị |
|---|---|
| Material/plant | **FG-100 / VN01** |
| Sales order và delivery | **SO-100 / DL-100** |
| Số lượng khách mua | **10 EA** |
| Giá bán chưa thuế | **300.000 VND/EA** |
| Giá vốn hàng xuất | **180.000 VND/EA** |
| PGI và FI posting | PGI 10 EA trong **01/2027**, material document có bút toán giá vốn |
| Billing và FI posting | Billing 10 EA cũng trong **01/2027**, đã chuyển FI |
| Giả định | Không có bút toán điều chỉnh hoặc actual-costing revaluation khác |

### 8.1. Tính và đối chiếu

~~~text
Doanh thu ghi sổ        = 10 EA x 300.000 VND/EA = 3.000.000 VND
Giá vốn ghi sổ          = 10 EA x 180.000 VND/EA = 1.800.000 VND
Lợi nhuận gộp           = 3.000.000 - 1.800.000   = 1.200.000 VND
Biên lợi nhuận gộp      = 1.200.000 / 3.000.000   = 40%
~~~

Các định khoản minh họa theo bản chất:

| Sự kiện | Nợ | Có | Bằng chứng |
|---|---|---|---|
| PGI | COGS 1.800.000 | Inventory 1.800.000 | Material document và FI accounting document theo cấu hình |
| Billing vào FI | AR 3.000.000 | Revenue 3.000.000 | Billing document đã post FI |

**Đối soát yêu cầu hai chiều:** tổng billed quantity 10 EA và delivery đã PGI 10 EA; FI revenue 3.000.000 và COGS 1.800.000; cùng kỳ và cùng company code. Nếu billing đến tháng 02, hãy giữ giá trị ở đúng tháng hạch toán và lập **cutoff bridge**; không ngầm chuyển 3.000.000 vào tháng 01.

### 8.2. Ví dụ bridge chênh lệch kỳ

Giả sử **chỉ thay đổi** rằng PGI post ngày **31/01/2027** còn billing post FI ngày **01/02/2027**:

| Kỳ | Revenue từ billing theo giả định | COGS từ PGI theo giả định | Margin kế toán thô theo kỳ |
|---|---:|---:|---:|
| 01/2027 | 0 | 1.800.000 | −1.800.000 |
| 02/2027 | 3.000.000 | 0 | +3.000.000 |
| **Hai kỳ cộng lại** | **3.000.000** | **1.800.000** | **+1.200.000** |

Đây là phép trình bày **trước điều chỉnh cutoff/revenue recognition**. Nếu chính sách yêu cầu ghi doanh thu hoặc điều chỉnh giá vốn khi quyền kiểm soát hàng chuyển giao, kế toán phải xử lý theo chứng từ dồn tích/hoàn nhập có phê duyệt. Không suy từ bảng này rằng ghi nhận lệch kỳ luôn được chấp nhận về mặt chuẩn mực.

## 9. Tình huống thực hành B: bán nội bộ, hàng tồn và loại trừ khi hợp nhất

Tình huống dưới đây **độc lập với tình huống A**. Tập đoàn có hai công ty:

- **C001 – Công ty A:** sản xuất/giữ hàng **FG-200**, giá vốn của A **100.000 VND/EA**.
- **C002 – Công ty B:** mua hàng từ A với **giá chuyển giao 150.000 VND/EA**, sau đó bán một phần cho khách ngoài tập đoàn.
- Hai công ty ghi sổ bằng **VND**, không thuế, không tỷ giá, không chiết khấu, không trả hàng, không hao hụt; ghi nhận mua bán và chuyển quyền sở hữu trong **cùng kỳ 01/2027**. B dùng chi phí nhập kho 150.000 VND/EA; không có phí phát sinh khác.
- A bán **20 EA** cho B; B bán **12 EA** cho khách ngoài với **220.000 VND/EA**, còn **8 EA** tại cuối kỳ. Hai bên chưa thanh toán hóa đơn nội bộ tại thời điểm chụp số liệu.
- Giả sử giao dịch giữa A/B đủ điều kiện được ghi nhận là **mua bán pháp lý trong sổ từng công ty** và được **loại trừ khi hợp nhất**; không có lợi nhuận nội bộ đầu kỳ, không có other comprehensive income hoặc inventory write-down.

### 9.1. Chứng từ và sự kiện phải truy

| Bước | Pháp nhân nguồn | Chứng từ/kết quả cần kiểm chứng |
|---|---|---|
| **IC01 – A giao 20 EA cho B** | C001, kho/SD | Delivery/PGI, material document, hàng giảm 20 EA, COGS của A |
| **IC02 – A lập hóa đơn nội bộ** | C001, SD/FI | Intercompany billing 20 × 150.000 = 3.000.000 VND, revenue và AR đối với B |
| **IC03 – B nhận 20 EA** | C002, MM | GR 20 EA, inventory ghi giá trị 3.000.000 VND theo giả định, tham chiếu nguồn |
| **IC04 – B ghi nhận hóa đơn A** | C002, MM/FI | AP 3.000.000 VND đối với A, đối soát GR/IR nếu kịch bản có |
| **IC05 – B bán 12 EA ra ngoài** | C002, SD/MM/FI | PGI 12 EA, COGS 12 × 150.000; billing 12 × 220.000 và FI revenue |
| **IC06 – B còn tồn 8 EA** | C002, MM/valuation | Kiểm tra tồn cuối kỳ 8 EA, giá sổ 150.000 VND/EA |
| **IC07 – Hợp nhất** | Reporting/consolidation | Loại trừ revenue/COGS nội bộ, AR/AP và lãi nội bộ trong 8 EA tồn |

### 9.2. Đối soát trong sổ **pháp nhân A**

~~~text
Doanh thu nội bộ A:      20 EA x 150.000 = 3.000.000 VND
COGS sổ A:              20 EA x 100.000 = 2.000.000 VND
Lãi gộp nội bộ A:                         1.000.000 VND
AR nội bộ A, chưa thu:                   3.000.000 VND
~~~

Đây là lợi nhuận **theo sổ riêng của A** trong tình huống bán hàng hợp lệ. Không được xóa nghiệp vụ khỏi sổ pháp nhân chỉ vì tập đoàn sau đó cần loại trừ.

### 9.3. Đối soát trong sổ **pháp nhân B**

~~~text
GR mua nội bộ:           20 EA x 150.000 = 3.000.000 VND
Doanh thu bán ngoài B:   12 EA x 220.000 = 2.640.000 VND
COGS của B đã bán:       12 EA x 150.000 = 1.800.000 VND
Lãi gộp B với khách ngoài:                 840.000 VND
Tồn cuối kỳ B:             8 EA x 150.000 = 1.200.000 VND
AP nội bộ B, chưa trả:                    3.000.000 VND
~~~

Đối soát quantity: **20 EA nhận − 12 EA bán ngoài = 8 EA còn tồn**. Nếu B bán 12 EA từ nhiều lô/đơn giá khác nhau, cần theo batch/valuation và lịch sử tồn để xác định lãi chưa thực hiện thực tế; phép tính giá đơn nhất trên đây chỉ đúng theo giả định đã nêu.

### 9.4. Lợi nhuận nội bộ chưa thực hiện

Lãi nội bộ **trên mỗi EA** nằm trong giá trị mua của B:

\[
150.000 - 100.000 = 50.000\ \text{VND/EA}
\]

Vì B vẫn còn **8 EA** trong tập đoàn ở cuối kỳ:

\[
\text{Lãi nội bộ chưa thực hiện}
= 8\ \text{EA} \times 50.000\ \text{VND/EA}
= \boxed{400.000\ \text{VND}}
\]

Giá trị hàng tồn ở B theo sổ pháp nhân **1.200.000 VND**; giá trị nhóm theo giả định cơ sở giá vốn của A là **8 × 100.000 = 800.000 VND**. Khoản **400.000 VND** cần được loại khỏi lợi nhuận và giá trị hàng tồn ở góc nhìn **hợp nhất**, theo chính sách kế toán tập đoàn.

### 9.5. Đối soát kết quả **hợp nhất**

| Chỉ tiêu (VND) | Pháp nhân A | Pháp nhân B | Cộng riêng lẻ | Sau loại trừ hợp nhất |
|---|---:|---:|---:|---:|
| Doanh thu | 3.000.000 nội bộ | 2.640.000 bán ngoài | 5.640.000 | **2.640.000** |
| Giá vốn | 2.000.000 | 1.800.000 | 3.800.000 | **1.200.000** |
| Lãi gộp | 1.000.000 | 840.000 | 1.840.000 | **1.440.000** |
| Tồn cuối kỳ liên quan 8 EA tại B | — | 1.200.000 | 1.200.000 | **800.000** |
| Phải thu/phải trả nội bộ tương ứng | AR 3.000.000 | AP 3.000.000 | Hai số dư đối ứng | **Loại trừ theo phạm vi hợp nhất** |

**Giải thích bridge giá vốn hợp nhất:**

~~~text
COGS tổng hợp trước loại trừ:                    3.800.000 VND
Trừ giá chuyển giao nội bộ đã loại doanh thu:  - 3.000.000 VND
Cộng lãi nội bộ chưa thực hiện trong 8 EA tồn: +   400.000 VND
COGS hợp nhất sau điều chỉnh:                    1.200.000 VND

Revenue hợp nhất:                                2.640.000 VND
Gross profit hợp nhất: 2.640.000 - 1.200.000 =  1.440.000 VND
Ending inventory group basis: 8 x 100.000 =       800.000 VND
~~~

Một dạng **bút toán loại trừ minh họa trong consolidation layer**, khi cùng tiền tệ và các điều kiện của bài được thỏa:

| Mục đích | Nợ | Có |
|---|---|---|
| Loại trừ doanh thu bán nội bộ và giá chuyển giao ở COGS tổng hợp | Doanh thu nội bộ 3.000.000 | COGS 3.000.000 |
| Loại lãi chưa thực hiện trong hàng tồn cuối kỳ | COGS 400.000 | Inventory 400.000 |
| Loại công nợ nội bộ còn mở | AP nội bộ 3.000.000 | AR nội bộ 3.000.000 |

**Điểm đọc quan trọng:** hai dòng đầu khiến **COGS hợp nhất = 3.800.000 − 3.000.000 + 400.000 = 1.200.000**. Nếu chỉ loại doanh thu 3.000.000 mà quên tồn kho, giá vốn hợp nhất 800.000 sẽ bị thấp 400.000 và lợi nhuận bị cao tương ứng. Nếu B đã bán hết 20 EA ra ngoài trong kỳ và không còn hàng, **lãi chưa thực hiện cuối kỳ bằng 0** (theo giả định không còn hàng trong tập đoàn).

Trong triển khai thật, hệ thống hợp nhất có thể dùng **SAP S/4HANA Group Reporting**, công cụ consolidation khác hoặc các journal xử lý riêng; cách tạo elimination entries, partner unit và account mapping tùy giải pháp. Bài tập mô tả **logic kế toán hợp nhất**, không hướng dẫn ghi các bút toán loại trừ trực tiếp vào sổ pháp nhân C001/C002.

### 9.6. Không bỏ qua thời gian và ngoại tệ

Nếu A PGI ngày 31/01 nhưng B GR ngày 01/02, A đã ghi xuất còn B chưa ghi nhận hàng: xuất hiện chênh lệch **cutoff/in-transit**, phải kiểm tra Incoterms, thời điểm chuyển quyền sở hữu, chứng từ vận chuyển và nguyên tắc ghi nhận theo từng pháp nhân. Không tự tạo GR ngược ngày để ép AR/AP và inventory khớp.

Nếu A/B dùng tiền tệ địa phương khác nhau, AR của A và AP của B có thể bằng nhau trong **transaction currency** nhưng không khớp khi quy đổi thẳng local currency. Khi đó cần xác định **currency type, group currency, tỷ giá, ngày ghi sổ, FX valuation và translation adjustment**; đối chiếu theo cặp tiền và phương pháp tập đoàn trước khi kết luận lỗi.

## 10. Quy trình khóa sổ và xử lý sai lệch

### Bước 1 — Chuẩn bị cut-off và khóa tập dữ liệu

Chốt **company codes, kỳ, ledger, currency, sales organizations, plants, tài khoản, account groups và phạm vi consolidation**. Ghi snapshot timestamp; xác nhận các posting cần hoàn tất, kỳ còn mở, tồn material/billing đã cập nhật tới mốc chốt. Quản lý late postings bằng danh sách riêng.

### Bước 2 — Kiểm tra completeness của chứng từ

- Liệt kê delivery **đã PGI chưa billing**, billing **chưa chuyển FI**, credit memo chưa post và các chứng từ reversal.
- Liệt kê material documents PGI/return theo movement, date, document year/item và FI doc liên quan.
- Kiểm tra bút toán revenue/COGS trực tiếp trong FI không có reference tới SD/MM; phân loại adjustment, manual correction hoặc nghiệp vụ đặc thù.
- Kiểm tra company code, partner, document currency, ledger và posting date ở các chứng từ dùng làm nguồn.

### Bước 3 — Reconcile doanh thu và giá vốn pháp nhân

Đối chiếu **billing net amount sau các điều chỉnh** với FI revenue theo mapping tài khoản; so PGI cost với FI COGS theo movement/valuation; sau đó tính margin. Điều tra từng exception: missing, duplicate, different period, different amount, wrong profit center/segment và rounding. Nếu có **COGS split, revenue recognition hoặc actual costing**, thêm bridge riêng.

### Bước 4 — Đối soát giao dịch nội bộ hai chiều

Tập hợp theo **partner company code, agreement/reference ID, document/item, currency, amount, posting date, transaction type, status**. Ghép A's intercompany AR/revenue/quantity với B's AP/inventory/consumption. Cho phép quan hệ 1:n nếu nhận hàng từng phần hoặc nhiều invoice; đánh dấu item còn in transit hoặc chênh lệch thuế/tỷ giá có nguyên nhân.

### Bước 5 — Tính elimination và unrealized profit

Xác định hàng nhận từ các công ty trong tập đoàn **còn tồn tại ngày khóa sổ**, lot/valuation source, transfer price, **group cost basis**, số lượng tồn, đồng tiền và ownership chain. Tính lãi/lỗ nội bộ chưa thực hiện theo chính sách. Ghi bút toán loại trừ tại **tầng hợp nhất** được triển khai và đối chiếu AR/AP cùng revenue/COGS; không làm mất chứng từ pháp lý.

### Bước 6 — So sổ và phê duyệt kết quả

Sau adjustments/eliminations, so tổng FI theo **GL/ledger/currency**, tổng profitability report và consolidated statements. Mỗi chênh lệch cần **owner, nguyên nhân, chứng từ gốc–đích, amount, kỳ, hành động, bằng chứng chạy lại** và người phê duyệt. Khóa period theo quyền và quy trình công ty sau khi kiểm soát đã hoàn tất.

## 11. Ma trận nguyên nhân thường gặp

| Triệu chứng | Giả thuyết | Bằng chứng cần lấy |
|---|---|---|
| SD báo billed sales cao hơn FI revenue | Billing chưa release FI, billing khác kỳ, FI revenue deferred hoặc credit memo | Billing status, FI link, revenue recognition postings |
| FI revenue cao hơn SD billing | Manual GL, accrual, billing khác phạm vi, mapping account sai | FI line items nguồn không phải SD, ledger và company code |
| Sales order tăng nhưng revenue không tăng | Mới tạo order, chưa đến bước ghi nhận | Delivery, billing, accounting status |
| PGI 10 EA nhưng COGS bằng 0 hoặc bất thường | Non-valuated movement, wrong material valuation, posting/account determination | Material doc, FI doc, price control, valuation area |
| Giá vốn FI khác report CO-PA | Cost component split, phân bổ CO, actual costing, profitability characteristic | Mapping GL/account, CO line item, actual costing runs |
| Margin âm cuối tháng nhưng dương tháng sau | PGI trước billing hoặc accrual/recognition khác kỳ | Posting date từng event, cutoff log, adjustment |
| Intercompany AR có nhưng AP đối ứng thiếu | B chưa invoice/GR hoặc lệch reference/kỳ | Seller billing/FI AR, buyer invoice/FI AP, in-transit |
| Doanh thu nội bộ còn trong doanh thu tập đoàn | Thiếu partner tagging/elimination | Partner company, consolidation journal, account mapping |
| Lợi nhuận tập đoàn cao dù đã loại doanh thu nội bộ | Chưa loại lãi còn trong ending inventory | Closing stock theo batch, transfer margin, consolidated inventory |
| Số nội bộ lệch sau quy đổi | Khác currency type, rate date, FX valuation/translation | Transaction/group/local currency, rate và translation evidence |
| Chứng từ bị double count | Lấy cả original và reversal hoặc join 1:n sai | Original–reversal reference, invoice items, unique keys |
| Đã post journal sửa nhưng report không đổi | Sai ledger/period/GL, report snapshot cũ hoặc job chưa hoàn tất | Accounting doc, ledger, timestamp báo cáo, ETL status |

Đừng “sửa” bằng cách viết bút toán tổng hợp chỉ để số bằng nhau khi chưa biết sự kiện nguồn đầu tiên bị lệch. Xác định **lỗi dữ liệu**, **lỗi tích hợp**, **khác biệt cutoff hợp lệ** hay **loại trừ hợp nhất còn thiếu** trước khi chọn cách khắc phục.

## 12. Ma trận kiểm thử đối chiếu và khóa sổ

| Test | Điều kiện | Kết quả mong đợi |
|---|---|---|
| **RC01 – Billing đã post FI** | Billing 10 EA × 300.000, cùng kỳ | Revenue 3.000.000 VND, link accounting document và AR đúng |
| **RC02 – Billing bị block** | Có SD billing nhưng chưa vào FI | Liệt kê exception, không tính là FI revenue đã post |
| **RC03 – PGI hợp lệ** | 10 EA × 180.000, material valuation đúng | COGS 1.800.000 VND, stock giảm và có FI evidence nếu áp dụng |
| **RC04 – PGI reversal** | Đã hủy một PGI theo nghiệp vụ | Net quantity/cost sau reversal đúng, không double count |
| **RC05 – Credit memo/return** | Đổi trả hàng hoặc giảm giá | Revenue và stock/COGS điều chỉnh đúng từng chứng từ/kỳ |
| **RC06 – Billing khác kỳ PGI** | PGI 31/01, billing 01/02 | Nêu rõ cutoff difference, xử lý theo chính sách, không sửa ngầm ngày |
| **RC07 – FI manual adjustment** | FI revenue posting không có SD source | Chỉ rõ loại và người phê duyệt, bridge FI–SD |
| **RC08 – COGS actual-costing** | Có chênh lệch valuation cuối kỳ | FI/CO margin phản ánh chính sách và tránh cộng giá hai lần |
| **RC09 – Intercompany AR/AP** | A AR 3.000.000, B AP 3.000.000 | Hai bên đối soát theo reference/currency; loại trừ khi hợp nhất |
| **RC10 – Intercompany inventory** | A bán 20 EA, B bán 12 EA, còn 8 EA | Unrealized profit = 400.000; closing group inventory = 800.000 |
| **RC11 – Consolidated margin** | Theo tình huống B | Revenue 2.640.000; COGS 1.200.000; gross profit 1.440.000 |
| **RC12 – Internal stock move** | Chuyển kho cùng company code | Không tự ghi nhận revenue ngoài, so đúng stock/CO |
| **RC13 – Intercompany cutoff** | A GI trong kỳ, B GR kỳ sau | Nhận diện in-transit, quyền sở hữu và điều chỉnh hợp lệ |
| **RC14 – Intercompany FX** | A/B khác local currencies | So theo transaction/group currency và FX translation, không so thẳng local |
| **RC15 – Multiple deliveries** | Một sales order có hai deliveries | Join theo document/item, không nhân đôi billed value hoặc GI |
| **RC16 – Consolidation vs legal** | Đã post elimination | Sổ pháp nhân giữ nguyên giao dịch; báo cáo hợp nhất loại đúng |

## 13. Tự kiểm tra và đáp án

### Đề bài

**Câu 1.** Trong tình huống A, tính doanh thu, giá vốn và margin theo FI nếu PGI và billing đều được post trong 01/2027. Vì sao tổng sales order không đủ làm bằng chứng doanh thu?

**Câu 2.** Nếu PGI ngày 31/01 và billing ngày 01/02, báo cáo riêng tháng 01 có thể phản ánh gì? Nêu hai loại chứng từ và hai loại ngày phải kiểm tra.

**Câu 3.** A bán nội bộ 20 EA cho B với transfer price 150.000 VND/EA, group cost basis 100.000 VND/EA; B bán ra ngoài 12 EA. Hãy tính số EA còn tồn, lãi chưa thực hiện và giá trị hàng tồn hợp nhất.

**Câu 4.** Trong tình huống B, tính doanh thu, COGS và gross profit sau loại trừ. Vì sao tổng lợi nhuận riêng của A và B cao hơn lợi nhuận gộp hợp nhất?

**Câu 5.** Nếu A có AR 3.000.000 VND nội bộ nhưng B chưa ghi AP, có thể ghi bút toán loại trừ rồi coi đối soát hai bên đã hoàn tất không?

**Câu 6.** Một kho chuyển 50 EA giữa hai storage locations cùng company code. Đây có tự động là doanh thu nội bộ cần loại ở hợp nhất không?

<details>
<summary>Đáp án tự đối chiếu</summary>

1. Revenue **3.000.000 VND**, COGS **1.800.000 VND**, gross profit **1.200.000 VND** (40%). Sales order chỉ ghi yêu cầu/đơn hàng; cần billing được post FI và kiểm tra recognition/cutoff.
2. Trước điều chỉnh, tháng 01 có thể ghi **1.800.000 VND COGS** và **0 revenue** từ billing; tháng 02 mới có doanh thu 3.000.000. Kiểm tra **material document PGI**, **billing/FI accounting document**, **posting date** và **document/actual event date**; xác định chính sách dồn tích.
3. B tồn **8 EA**; profit per unit (150.000-100.000=50.000) VND; unrealized profit **400.000 VND**; group ending inventory **800.000 VND**.
4. Consolidated revenue **2.640.000 VND**, COGS **1.200.000 VND**, gross profit **1.440.000 VND**. Tổng riêng A + B là **1.840.000 VND** vì còn **400.000 VND** lãi nội bộ gắn với 8 EA chưa bán ra ngoài.
5. **Không.** Phải tìm nguyên nhân B chưa ghi GR/invoice hoặc khác kỳ, kiểm tra reference, material in transit và nghĩa vụ đã phát sinh; elimination chỉ là bước consolidation sau khi nhận diện chênh lệch.
6. **Không.** Di chuyển stock cùng company code thường không tạo doanh thu bán hàng pháp lý. Kiểm tra movement, valuation area và CO/internal transfer pricing theo cấu hình; không tự coi là intercompany sale.

</details>

## 14. Checklist bàn giao khóa sổ

- [ ] Thống nhất phạm vi **company code, ledger, kỳ, currency, GL, material/plant, customer/partner và timestamp**.
- [ ] Có bridge **SD Billing ↔ FI Revenue/AR**, nêu riêng billing chưa post, credit memo, doanh thu dồn tích/hoãn lại.
- [ ] Có bridge **PGI/Material Docs ↔ FI COGS/Inventory**, xét valuation, return, reversal và actual costing nếu có.
- [ ] Đã đối chiếu margin trong FI với **CO-PA/Margin Analysis** theo mapping và nguồn chi phí nhất quán.
- [ ] Đã kiểm tra **posting date, tax, exchange rate, cutoff và manual journals** cho ngoại lệ khác kỳ.
- [ ] Đã phân biệt **nội bộ trong cùng company code** và **intercompany giữa company codes**.
- [ ] Các khoản **intercompany AR/AP, revenue/expense và hàng đang vận chuyển** có partner reference và đối soát hai chiều.
- [ ] Đã tính và loại trừ **lợi nhuận chưa thực hiện trong ending inventory** theo quantity/transfer price/group basis.
- [ ] Các **consolidation eliminations** được ghi ở tầng báo cáo thích hợp; không xóa chứng từ pháp nhân.
- [ ] Mỗi khoản mismatch có owner, nguyên nhân, amount/kỳ/currency, chứng từ bằng chứng, hành động và người phê duyệt.
- [ ] Báo cáo sau điều chỉnh đã được refresh, đối chiếu lại và lưu snapshot trước khi khóa kỳ.

**Kết luận nghiệp vụ:** đối chiếu doanh thu và giá vốn có ý nghĩa khi cả hai được nối với **sự kiện thực thi, chứng từ FI và kỳ ghi nhận**. Với các giao dịch nội bộ, thêm **đối tác trong tập đoàn, nguồn giá vốn của hàng đang giữ và bút toán loại trừ hợp nhất**. Một con số bằng nhau trên báo cáo chỉ là kết quả; sự đúng đắn nằm ở chuỗi chứng từ, quy tắc kế toán và dấu vết xử lý có thể kiểm chứng.
