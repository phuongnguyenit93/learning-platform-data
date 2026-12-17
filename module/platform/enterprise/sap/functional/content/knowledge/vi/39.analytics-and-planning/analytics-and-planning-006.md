# Thiết lập lịch tài chính, tiền tệ, đơn vị đo và calculated measure rồi kiểm chứng tổng cộng hoặc tỷ lệ

## 1. Mục tiêu và bối cảnh SAP Analytics & Planning

Một dashboard có thể cộng số rất nhanh nhưng vẫn **sai nghiệp vụ** nếu tổng hợp doanh thu của các loại tiền khác nhau, cộng số lượng `BOX` với `EA`, lấy trung bình các tỷ suất không trọng số, hoặc dùng lịch dương thay cho **năm tài chính**. Trong lập kế hoạch, những lỗi này còn lan sang ngân sách, dự báo và quyết định phân bổ nguồn lực.

Với người làm **SAP_FUNCTIONAL**, nhiệm vụ là **cấu hình và kiểm chứng** quy trình phân tích/kế hoạch dựa trên dữ liệu chủ và chứng từ nguồn FI/CO, SD, MM, PP, kho và logistics. Bài tập trung vào bốn nhóm:

1. **Lịch tài chính (fiscal calendar):** xác định năm, kỳ, YTD, kỳ điều chỉnh và ranh giới so sánh.
2. **Tiền tệ (currency):** nhận diện tiền gốc/tiền báo cáo, tỷ giá, ngày lấy tỷ giá, hệ số và làm tròn.
3. **Đơn vị đo (unit of measure – UoM):** biết quantity đang đo gì, theo đơn vị nào, quy đổi và cộng ra sao.
4. **Calculated measure:** tạo tỷ lệ, số chênh và giá trị suy ra từ measure nền với phép tổng hợp đúng cấp.

Sau bài học, người học có thể thiết kế **đặc tả KPI và semantic model**, cấu hình/kiểm tra bốn nhóm trên, lập dữ liệu thử, chứng minh số liệu tại cấp dòng–tổng nhóm–tổng toàn bộ, phân tích chênh lệch và xây dựng UAT.

**Phạm vi hệ thống:** các khái niệm áp dụng cho **SAP S/4HANA Embedded Analytics**, **SAP Analytics Cloud (SAC)** phục vụ phân tích hoặc kế hoạch, **SAP Datasphere** hay mô hình tích hợp khác. Tên chức năng, kiểu measure, cách hỗ trợ fiscal time/currency conversion và cú pháp công thức khác nhau theo sản phẩm, release và loại model. **Công thức dưới đây là mã giả nghiệp vụ**, không mặc định chạy nguyên văn trong SAC/CDS/SQL. Các mã và số đều là **giả lập**, không phải tỷ giá thực tế hay dữ liệu của doanh nghiệp.

## 2. Chốt ngữ nghĩa và nguồn dữ liệu trước khi dựng báo cáo

Một measure có tên `Revenue` chưa đủ để kiểm chứng. Doanh thu từ **SD billing** có thể khác doanh thu ghi nhận trong **FI**, do thời điểm hạch toán, chứng từ đảo, điều chỉnh hoặc account determination. `Quantity` từ sales order không đồng nghĩa lượng giao hoặc lượng đã xuất kho. Phải định nghĩa **grain** (cấp chi tiết có một bản ghi đo) và nguồn có thẩm quyền.

| Thuộc tính đặc tả | Phải xác định | Nếu thiếu sẽ xảy ra |
| --- | --- | --- |
| **KPI definition** | Doanh thu thuần, giá vốn, lượng giao, tỷ suất lợi nhuận, độ lệch ngân sách… | Cùng tên nhưng khác công thức |
| **Nguồn nghiệp vụ** | FI/Universal Journal, SD billing, MM material document, PP confirmation, CO actual/plan | Trộn số đã hạch toán với số chưa thực hiện |
| **Grain** | Ví dụ company + fiscal period + document + item + material | Join nhiều-nhiều, nhân đôi amount/quantity |
| **Các dimensions** | Company, plant, material, customer, profit center, fiscal time, version, currency, UoM | Bộ lọc khác nhau ở tử và mẫu |
| **Aggregation behavior** | SUM, cuối kỳ, distinct count hoặc ratio of sums | SUM tồn kho snapshots, AVG margin không phù hợp |
| **Currency** | Transaction/local/group, target currency, rate type/date, factor | Tổng tiền không cùng loại |
| **UoM** | Sales/order/base UoM và tỷ lệ quy đổi theo material | Cộng BOX với EA hoặc KG |
| **Fiscal time** | Fiscal variant, mapping year/period, special periods, YTD | Lũy kế và so năm trước lệch kỳ |
| **Version/approval** | Actual, budget, forecast, public/private, thời điểm phê duyệt | Trộn dữ liệu kế hoạch chưa được chốt |
| **Precision** | Currency decimals, rounding, tỷ lệ hiển thị, test tolerance | Kết luận nhầm chênh do cách làm tròn |
| **Security/audit** | Owner, data access, snapshot, nguồn đối chiếu, kỳ refresh | Người xem khác nhau không giải thích được |

### 2.1. Xác định đúng nguồn cho từng measure

| Measure | Nguồn ví dụ | Kiểm tra đặc thù |
| --- | --- | --- |
| **Revenue actual** | Các dòng FI thuộc tài khoản doanh thu hợp lệ | Dấu Nợ/Có, credit memo, reversal, posting period |
| **Billing amount** | SD billing items | Không tự coi là revenue đã ghi FI |
| **COGS** | FI/CO theo định nghĩa giá vốn | PGI, chênh giá, settlement và điều chỉnh cuối kỳ |
| **Material consumption** | Goods movements | Movement type, quantity sign, batch, base UoM, reversal |
| **Production output** | PP confirmations/GR | Quantity confirmed có thể khác GR đủ chất lượng |
| **Actual versus budget** | FI/CO actual và model kế hoạch/SAC | Account mapping, version, fiscal period và granularity |

**Không nối một SD billing item với nhiều dòng FI rồi SUM cả hai bên không kiểm soát.** Một hóa đơn có thể đi kèm nhiều dòng doanh thu, VAT, công nợ và điều chỉnh. Chọn đúng khóa item và kiểm tra quan hệ một–nhiều trước khi hợp nhất datasets.

## 3. Lịch tài chính: từ ngày phát sinh đến fiscal period

### 3.1. Calendar date không mặc định bằng fiscal period

- **Document date:** ngày trên hóa đơn hoặc chứng từ nghiệp vụ.
- **Posting date:** ngày ghi sổ, quan trọng cho actual FI.
- **Calendar year/month:** năm, tháng dương lịch.
- **Fiscal year/period:** kỳ theo fiscal year variant được sử dụng cho sổ và báo cáo.
- **Planning period:** kỳ mà số liệu budget/forecast được nhập; phải map theo lịch đã duyệt.

Một công ty có thể đóng năm tài chính vào cuối tháng 3, một công ty khác cuối tháng 12. Ngoài 12 kỳ thông thường còn có thể có **kỳ đặc biệt** cho điều chỉnh cuối năm hoặc lịch dạng 4-4-5. Không tự tạo fiscal period bằng `MONTH(posting date)` trừ khi fiscal variant thực tế xác nhận điều đó. Trong tích hợp S/4HANA–SAC, cần đối chiếu fiscal mapping của lớp báo cáo với **fiscal year và period của nguồn kế toán**, đặc biệt khi nguồn đã có kỳ rõ ràng.

### 3.2. Ví dụ lịch giả lập tháng 4 đến tháng 3

Trong bài tập này, **FY2026** được định nghĩa từ **01/04/2026** đến **31/03/2027**, gồm 12 kỳ thường; **FY2027** bắt đầu **01/04/2027**. Đây là **quy ước đặt nhãn FY được nêu rõ**, không khẳng định SAP có mặc định fiscal year variant tương ứng.

| Posting date | Calendar month | Fiscal year | Fiscal period | Ý nghĩa |
| --- | --- | --- | --- | --- |
| 15/04/2026 | 04/2026 | **FY2026** | **P01** | Kỳ đầu |
| 31/12/2026 | 12/2026 | **FY2026** | **P09** | Không phải P12 |
| 28/03/2027 | 03/2027 | **FY2026** | **P12** | Kỳ cuối |
| 03/04/2027 | 04/2027 | **FY2027** | **P01** | Sang năm tài chính mới |

Nếu có **special periods** (ví dụ P13–P16 tùy cấu hình), chúng có thể dùng ngày posting cuối năm nhưng là kỳ hạch toán điều chỉnh. Quy tắc báo cáo phải nêu **gộp hay tách các kỳ này**, đồng thời tránh cộng một snapshot closing đã bao gồm điều chỉnh với chính các posting điều chỉnh đó lần nữa.

### 3.3. PTD, QTD, YTD và closing balance

| Measure thời gian | Logic | Điểm kiểm tra |
| --- | --- | --- |
| **PTD** | Phát sinh của một kỳ tài chính | Đúng fiscal year/period và posting status |
| **QTD** | Từ đầu quý tài chính đến kỳ xem | Quý tài chính có thể lệch quý dương |
| **YTD** | Tổng dòng phát sinh từ P01 đến kỳ được chọn | Không khởi đầu 01/01 khi FY bắt đầu 01/04 |
| **Prior fiscal period/year** | Kỳ tương ứng theo fiscal calendar | Không chỉ trừ 12 tháng nếu lịch thay đổi |
| **Closing balance** | Giá trị tại thời điểm cuối kỳ hoặc opening + movements | Không SUM nhiều số dư cuối tháng |
| **Period movements** | Các phát sinh thuần của kỳ | Không SUM các YTD balances tích lũy sẵn |

Ví dụ dữ liệu doanh thu chỉ có `P01=8.000.000`, `P09=10.000.000`, `P12=12.000.000 VND`: **FY2026 YTD tại P12 = 30.000.000 VND**. Calendar Year 2026 trong cùng bộ số chỉ có **18.000.000 VND**; dòng ngày 28/03/2027 vẫn thuộc FY2026. Thêm dòng **03/04/2027 = 7.000.000 VND** sẽ thuộc FY2027 P01, không được cộng vào FY2026.

## 4. Currency semantics, tỷ giá và chuyển đổi

### 4.1. Phân biệt các currency

| Currency | Bản chất | Ví dụ |
| --- | --- | --- |
| **Document/transaction currency** | Tiền giao dịch với khách/NCC | Bán 4.000 USD |
| **Company-code/local currency** | Tiền ghi sổ của đơn vị | VN01 ghi VND, SG01 giả lập ghi USD |
| **Group/reporting currency** | Tiền dùng để tổng hợp báo cáo | Dashboard dùng VND |
| **Planning currency** | Tiền nhập hoặc trình bày kế hoạch | Budget local, forecast target VND |

Một số nguồn FI đã có **parallel currency/group currency** ở Universal Journal. Phải kiểm tra currency type của measure, không chuyển đổi lần nữa amount đã nằm ở VND target. Trong môi trường planning, currency conversion rule của model có thể khác quy tắc hạch toán FI; cần chốt **mục đích báo cáo** trước khi khẳng định đó là sai lệch.

### 4.2. Những tham số cần cấu hình/kiểm tra

1. **From currency và target currency** trên từng measure.
2. **Exchange-rate type**, nguồn tỷ giá, ngày lấy tỷ giá, độ hiệu lực, quyền override.
3. **Quotation và conversion factor**: ví dụ `100 JPY = 17.900 VND`, phải chia cho 100.
4. **Rule theo chỉ tiêu**: transaction date, average rate, closing rate, historical rate… tùy chính sách.
5. **Precision** theo currency; làm tròn theo item, kỳ hay tổng đã được phê duyệt.
6. **Missing rate behavior**: báo lỗi/cảnh báo hoặc fallback có căn cứ; không tự lấy tỷ giá 1.
7. **Currency type/ledger**: không trộn local và group currency thành một measure.

Các cấu hình và dữ liệu tỷ giá của S/4HANA có thể liên quan exchange-rate types, rate records, conversion factors và currency decimals (ví dụ những cấu trúc tương đương `TCURR`, `TCURF`, `TCURX`). Trong SAC hoặc lớp dữ liệu trung gian cần xem **rate table và conversion method đang thực dùng**; không mặc nhiên kế thừa tỷ giá từ chứng từ FI. Tránh sửa trực tiếp bản ghi bảng để làm khớp một testcase.

### 4.3. Chuyển từng giao dịch hay đổi tổng?

Giả định tỷ giá **được duyệt cho bài tập** áp dụng theo ngày giao dịch:

| Giao dịch | USD nguồn | Tỷ giá VND/USD | VND đã quy đổi |
| --- | ---: | ---: | ---: |
| D01 | 100 | 25.000 | **2.500.000** |
| D02 | 200 | 25.200 | **5.040.000** |
| **Tổng** | **300** | Không có một rate duy nhất | **7.540.000** |

Nếu cộng **300 USD** rồi nhân rate cuối kỳ **25.200**, sẽ thành **7.560.000 VND**, sai **20.000 VND** so với chính sách chuyển đổi theo giao dịch. Đây là **sai cấp áp tỷ giá**, không phải rounding error.

Ngược lại, nếu chính sách dashboard yêu cầu **average rate theo tháng** cho doanh thu, expected result phải dùng rate tháng đó. Không thể kết luận đúng/sai nếu chưa biết chính sách tỷ giá của từng measure.

### 4.4. Làm tròn khác nhau khi đổi theo dòng và theo tổng

Giả định có **ba dòng**, mỗi dòng **0,01 USD**, rate **1 USD = 25.137 VND**; quy tắc mẫu làm tròn số VND tới đơn vị nguyên gần nhất:

- **Mỗi dòng:** `0,01 × 25.137 = 251,37 VND` → **251 VND**; cộng ba dòng = **753 VND**.
- **Sau tổng:** `0,03 × 25.137 = 754,11 VND` → **754 VND**.

Chênh **1 VND** chỉ là minh họa **thứ tự làm tròn**. Kết quả SAP có thể khác do cấu hình tiền tệ, phương pháp tính từng dòng, bút toán cân chênh và nơi phép tính được thực hiện. Cần so **giá trị gốc, giá trị chưa làm tròn, dữ liệu đã post và quy tắc của hệ thống**.

## 5. Đơn vị đo: khi nào quantity mới có thể SUM?

Một material có **base UoM** và alternative/sales/purchasing units. Hệ số quy đổi có thể được định nghĩa **theo material**; `1 BOX = 12 EA` với material A không có nghĩa với material B. Bản thân quantity cũng có ý nghĩa: **ordered**, **delivered**, **billed**, **stock**, **consumed** hoặc **confirmed**.

### 5.1. Ví dụ BOX sang EA

Vật tư `FG-A100` có **1 BOX = 12 EA** theo dữ liệu master giả lập:

| Dòng | Quantity gốc | UoM | Quy đổi |
| --- | ---: | --- | ---: |
| D10 | 120 | BOX | `120 × 12 = 1.440 EA` |
| D20 | 20 | EA | `20 EA` |
| **Tổng đúng** | Không thể cộng raw 120 + 20 | EA | **1.460 EA** |

Nếu dashboard hiển thị `120 + 20 = 140 EA`, đó là sai quy đổi. Nếu `FG-B200` có `1 BOX = 24 EA`, phải chuyển đổi **theo từng material trước** khi SUM.

Không tự chuyển **EA sang KG** bằng một hệ số chung. `KG ↔ G` có quan hệ đơn vị chuẩn (`1 KG = 1.000 G`), còn `EA ↔ KG` yêu cầu trọng lượng/đặc tính sản phẩm được phê duyệt. Các đại lượng không tương thích cần được báo cáo tách biệt.

### 5.2. Đơn vị của KPI phái sinh

`Average selling price` có ý nghĩa `VND/EA` chỉ khi revenue và quantity thuộc **cùng phạm vi hàng hóa** và quantity đã về **EA hợp lệ**. Nếu trộn dịch vụ, tấn hàng rời và sản phẩm đếm chiếc, mẫu số `SUM(Quantity)` không còn mang ý nghĩa nhất quán. Công cụ có thể cho cộng số, nhưng người làm SAP Functional phải bảo đảm measure không sai nghĩa.

Nếu lớp analytics hỗ trợ khai báo **semantic currency/unit**, cần gắn đúng các thuộc tính đó. Nếu không hỗ trợ tự quy đổi, chuẩn hóa upstream và đặt tên measure rõ ràng như `DeliveredQty_EA`, `ConsumedWeight_KG`.

## 6. Calculated measure và nguyên tắc tổng hợp

### 6.1. Phân loại measure

| Loại | Ví dụ | Phép tổng hợp phù hợp |
| --- | --- | --- |
| **Additive** | Revenue VND, COGS VND, delivered quantity EA | `SUM` sau chuẩn hóa currency/UoM và xử lý reversal |
| **Semi-additive** | Tồn kho cuối kỳ, số dư AR cuối tháng | Có thể cộng theo kho/công ty, **không cộng nhiều snapshot theo thời gian** |
| **Non-additive** | Gross margin %, yield %, average unit price | Tính lại từ **SUM tử số / SUM mẫu số** tại cấp xem |
| **Distinct count** | Số khách, số đơn hàng duy nhất | Đếm distinct tại cấp báo cáo; không cộng distinct của nhóm chồng lấn |
| **Rate/index** | Exchange rate, efficiency index | Không SUM; áp dụng period/rule/weight được duyệt |

`SUM` chỉ phù hợp khi dữ liệu cùng **currency type, unit, period/measure semantics và sign**. FI có dấu Nợ/Có hoặc bút toán credit memo; KPI cần chính sách dấu tường minh thay vì đảo tất cả các số âm không phân biệt.

### 6.2. Restricted measure và calculated measure

**Restricted measure** lấy một measure cơ sở có áp điều kiện như version `ACT`, nhóm G/L doanh thu hợp lệ hoặc product group đã chọn. **Calculated measure** tính ra số mới từ các measure đã chuẩn hóa.

```text
Revenue_VND       = SUM(Revenue with approved VND conversion)
COGS_VND          = SUM(COGS with approved VND conversion)
GrossProfit_VND   = Revenue_VND - COGS_VND
GrossMarginPct    = IF(Revenue_VND = 0, NULL,
                       GrossProfit_VND / Revenue_VND)
AvgPrice_VND_EA   = IF(DeliveredQty_EA = 0, NULL,
                       Revenue_VND / DeliveredQty_EA)
BudgetVariance    = Revenue_ACT_VND - Revenue_BUD_VND
BudgetVariancePct = IF(Revenue_BUD_VND = 0, NULL,
                       BudgetVariance / ABS(Revenue_BUD_VND))
```

Đây là **mã giả**; tên hàm và phương pháp thực thi phải được chuyển đổi theo SAC/CDS/Datasphere cụ thể. Công thức `BudgetVariancePct` dùng **ABS(budget)** theo giả định minh họa; chính sách thực có thể chọn mẫu số, quy ước dấu và cách diễn giải khác.

### 6.3. Không SUM hoặc AVG tỷ lệ con

Giả sử hai company có biên lợi nhuận **25%** và **30%**, với quy mô doanh thu khác nhau:

- **Sai:** `SUM(25%, 30%) = 55%`.
- **Có thể sai:** `AVG(25%, 30%) = 27,5%` nếu KPI là margin tổng.
- **Đúng theo định nghĩa margin:** `SUM(Revenue - COGS) / SUM(Revenue)` sau chuyển tiền đồng nhất.

Một số công cụ hỗ trợ công thức tính ở cấp item, một số tính ở cấp aggregation. Phải cấu hình để **tỷ lệ ở grand total được tính lại từ total numerator/denominator**, không cộng hoặc trung bình thẳng các tỷ lệ dòng. Kiểm tra cả **drill-down, drill-up, subtotal, hierarchy và filter**.

### 6.4. Trường hợp mẫu số đặc biệt

| Tình huống | Quy tắc cần chốt |
| --- | --- |
| **Denominator = 0** | Hiện `N/A`/blank/NULL hoặc cách xử lý được duyệt, không hiển thị vô cực |
| **Không có dữ liệu** | Phân biệt missing với giá trị 0 hợp lệ |
| **Mẫu số âm** | Kiểm tra credit memo/reversal, sign và định nghĩa KPI |
| **Tử và mẫu khác filters** | Áp cùng company, period, product, version, currency/measure scope |
| **Parent subtotal + children** | Không cộng cả tổng cha và các dòng con thành hai lần |
| **Currency conversion thiếu** | Chặn/cảnh báo, không tính ratio từ amount khác currency |

## 7. Quy trình cấu hình và kiểm chứng theo SAP Functional

### Bước 1 — Định nghĩa và khóa nguồn

Thu thập danh sách KPI, owner, nguồn chuẩn, dimensions và cấp chi tiết. Ví dụ `Revenue_ACT` từ FI line items đã post của những G/L doanh thu được phê duyệt, truy vết bằng `company code + fiscal year + document + item + currency type`. Với SD billing phải có đối chiếu về FI và quy tắc xử lý hủy/thuế/chiết khấu.

### Bước 2 — Thiết lập fiscal time dimension

Xác nhận fiscal variant ở source company code và mapping dùng ở báo cáo. Đảm bảo **year/quarter/period**, special periods, YTD, prior period và carryforward đúng. Khi công ty con có nhiều fiscal calendars, chốt **reporting calendar chung hoặc transformation** trước khi tính KPI tập đoàn. Không chỉ đổi nhãn cột tháng để che lỗi time dimension.

### Bước 3 — Thiết lập currency semantics

Tách source amount và target amount. Khai báo rate type, exchange-rate date, conversion factor, quotation, decimals, currency type và missing-rate handling. Kiểm tra amount đã có group currency tại nguồn để không chuyển đổi lần thứ hai. Với tỷ giá theo từng ngày, chuẩn hóa ở đúng cấp trước khi SUM.

### Bước 4 — Chuẩn hóa UoM

Đọc material master và document quantity. Chuyển đổi tại **cấp item/material** theo đúng đơn vị tham chiếu, lưu source quantity/UoM và converted quantity/UoM. Nếu quantity không cùng đại lượng hoặc thiếu factor, đánh dấu không hợp lệ thay vì SUM im lặng.

### Bước 5 — Xây base, restricted và calculated measures

Thiết lập sign/aggregation cho measure nền; restricted measures theo actual/budget/forecast, G/L hoặc điều kiện nghiệp vụ; calculated measures theo quy tắc **ratio of sums**. Nếu dùng SAC Planning, lưu rõ **public/private versions, planning lock, data action và trạng thái duyệt**; measure trong story không mặc định ghi lại ngân sách vào model.

### Bước 6 — Kiểm chứng ba cấp và ba trạng thái

- **Leaf item:** một item có document date, fiscal period, currency/UoM và amount đúng chứng từ.
- **Subtotal:** theo company, month, material, profit center, đúng SUM/conversion/mapping.
- **Grand total:** tỷ lệ tính lại từ tổng và vẫn hợp lệ khi drill-up.
- **Kế hoạch–thực tế:** cùng account mapping, version, fiscal period, company, currency và granularity.
- **Dữ liệu đổi trạng thái:** refresh, import, reversal, data action và approval có audit trail.

### Bước 7 — Đối chiếu với FI/CO/MM/SD/PP

Đối chiếu số liệu theo từng lớp: **document flow → source ledger/operational dataset → semantic layer → planning/analytics model → report/export**. Với actual vs budget, nếu budget ở cấp tháng–cost center còn actual cấp transaction–product, phải có quy tắc phân bổ hoặc so ở **common grain**; không join và nhân plan theo từng transaction.

### Bước 8 — Nghiệm thu và lưu bằng chứng

Lưu model/query, version, source, fiscal variant, rate/date, UoM factors, calculated formula, filter, expected/actual tại leaf–subtotal–grand total và quyền người dùng. Sau khi sửa, so sánh lại các kỳ và các measure bị ảnh hưởng, không chỉ testcase vừa thất bại.

## 8. Tình huống A — Revenue, COGS và Gross Margin nhiều company

### 8.1. Đề bài

Một mô hình giả lập tổng hợp **hai company codes**, cùng fiscal period, cùng nhóm sản phẩm được đo bằng **EA**. Chính sách thử quy định `1 USD = 25.000 VND` với cả hai measure USD của ca. Dữ liệu đã phản ánh nghiệp vụ đúng, không có thuế, credit memo hay chênh kỳ trong bài toán.

| Company | Currency nguồn | Revenue nguồn | COGS nguồn | DeliveredQty |
| --- | --- | ---: | ---: | ---: |
| `VN01` | VND | **120.000.000** | **90.000.000** | **1.500 EA** |
| `SG01` | USD | **4.000** | **2.800** | **200 EA** |

**Yêu cầu:** chuyển sang VND, tính gross profit, gross margin % tại company và toàn báo cáo, tính average selling price VND/EA; đối chiếu với cách lấy bình quân phần trăm.

### 8.2. Tự đối chiếu

| Company | Revenue VND | COGS VND | GrossProfit VND | Margin |
| --- | ---: | ---: | ---: | ---: |
| `VN01` | **120.000.000** | **90.000.000** | **30.000.000** | **25,00%** |
| `SG01` | `4.000 × 25.000 =` **100.000.000** | `2.800 × 25.000 =` **70.000.000** | **30.000.000** | **30,00%** |
| **Tổng** | **220.000.000** | **160.000.000** | **60.000.000** | **27,27%** |

Phép tính:

`GrossProfit_total = 220.000.000 − 160.000.000 = 60.000.000 VND`.

`GrossMargin_total = 60.000.000 / 220.000.000 = 27,272727...%`.

`AVG(25%, 30%) = 27,5%` là **không đúng** với gross margin tổng; chênh khoảng **0,2273 điểm phần trăm**. `SUM(25%,30%) = 55%` càng không đúng.

Vì cả hai dòng cùng đo **EA** của nhóm sản phẩm hợp lệ: `DeliveredQty_total = 1.500 + 200 = 1.700 EA`.

`AvgPrice = 220.000.000 / 1.700 = 129.411,7647... VND/EA`, làm tròn hiển thị thành **129.412 VND/EA**. Không AVG trực tiếp giá bán bình quân của hai công ty vì lượng khác nhau.

**Kiểm thử bắt lỗi:** hiển thị margin company 25% và 30%; ẩn company dimension; grand total phải là **27,27%**. Drill xuống product/month rồi quay lại cùng filter phải giữ nguyên tổng. Nếu `SG01` bán theo **KG** thay vì EA, `AvgPrice_VND_EA` phải được giới hạn phạm vi hoặc không xác định, không lấy tổng quantity thiếu đồng nhất.

## 9. Tình huống B — Fiscal year khác năm dương

**Ca độc lập, không cộng với A.** Lịch giả lập FY2026 từ **01/04/2026 đến 31/03/2027**, và dữ liệu VND như sau:

| Posting date | Revenue | Fiscal mapping |
| --- | ---: | --- |
| 15/04/2026 | **8.000.000** | FY2026 P01 |
| 31/12/2026 | **10.000.000** | FY2026 P09 |
| 28/03/2027 | **12.000.000** | FY2026 P12 |
| 03/04/2027 | **7.000.000** | FY2027 P01 |

FY2026 total/YTD tại P12 = **30.000.000 VND**; FY2027 P01 = **7.000.000 VND**. Nếu chỉ lấy Calendar Year 2026 thì trong bộ dữ liệu này chỉ có **18.000.000 VND**.

Nếu dashboard đưa dòng 28/03/2027 vào FY2027 chỉ vì năm dương, nó làm FY2026 thiếu **12.000.000 VND**. Cần sửa **calendar mapping**, không tạo bút toán doanh thu bù. Kỳ đặc biệt cuối năm phải có testcase riêng theo thực tế source và cách gộp closing.

## 10. Tình huống C — UoM và ảnh hưởng tới tổng

**Ca độc lập:** `FG-A100`, base UoM **EA**, `1 BOX = 12 EA` theo master được duyệt. Dữ liệu giao hàng `120 BOX` và `20 EA` cho cùng vật tư.

`DeliveredQty_EA = 120 × 12 + 20 = 1.460 EA`.

Nếu cộng raw: `120 + 20 = 140`, hiển thị **140 EA** là sai. Nếu hệ số bị nhập nhầm thành 10, kết quả sẽ `120 × 10 + 20 = 1.220 EA`, lệch **240 EA**; phải xác minh master/conversion và dòng chứng từ, không chỉnh tay số tổng.

Có thêm `FG-B200` với `1 BOX = 24 EA` thì phải dùng **đúng factor theo từng material** trước khi SUM. Không có factor hợp lệ để cộng số lượng **EA với KG** thành một đơn vị vật lý chung theo cách mặc định.

## 11. Sai lệch thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm chứng |
| --- | --- | --- |
| YTD thiếu dữ liệu tháng 3 | Dùng calendar year thay vì FY tháng 4–3 | Đối chiếu posting date, FI fiscal period và time model |
| Tồn kho cuối năm bị phóng đại | SUM nhiều month-end snapshots | Dùng closing/last valid balance, kiểm tra opening/movement |
| Tổng VND bất thường | SUM khác currency, convert hai lần | So currency type, source/target và rule |
| Tổng USD quy đổi khác sum item | Chọn sai ngày/rate hoặc convert sau aggregate | Tính từng item theo policy; so daily/average rate |
| Sai gấp 100 | Currency factor/decimal scale hoặc UoM factor | Đọc rate quotation, TCURX và material conversion |
| Quantity không khớp MM/SD | Khác UoM, reversal, movement type, item bị join trùng | Truy document item và sign |
| Margin grand total thành 27,50% | Dùng AVG phần trăm dòng thay ratio of sums | Tính profit total / revenue total |
| Margin total thành 55% | SUM ratio | Đổi aggregation semantics ở cấp tổng |
| Ratio lỗi khi denominator=0 | Chưa xử lý 0, NULL hoặc dữ liệu thiếu | Kiểm tra công thức và quy tắc hiển thị N/A |
| Actual/budget chênh vô cớ | Lệch fiscal period, version, currency, grain | Reconcile common dimensions trước tính variance |
| Grand total lớn hơn subtotal | Parent subtotal bị cộng lại với children | Kiểm tra hierarchy và detail rows |
| Actual bị nhân số khi join | SD item × nhiều FI/CO lines | Sửa grain, aggregation và relationship |
| Số export khác UI | Format/rounding, filter, precision hoặc currency scaling | So raw data và display/export settings |
| Người dùng xem KPI khác nhau | Role filters, planning private/public version | So quyền, version, prompts và snapshot |
| Dữ liệu mới chưa thấy | Refresh/import/data action chưa hoàn tất, planning lock | Kiểm tra job, refresh time và version state |

**Trình tự điều tra:** định nghĩa KPI → nguồn và grain → fiscal calendar → currency/UoM → sign → calculation/aggregation → filter/version → visualization/export. Không chỉnh số hiển thị để che lỗi ở dữ liệu nền.

## 12. Bộ kiểm thử UAT

| Test | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| **T01 – Fiscal start** | Posting date 15/04/2026 | FY2026 P01 theo lịch giả lập |
| **T02 – Fiscal end** | Posting date 28/03/2027 | FY2026 P12 |
| **T03 – New FY** | Posting date 03/04/2027 | FY2027 P01 |
| **T04 – YTD** | 8m + 10m + 12m VND FY2026 | YTD P12 = 30m |
| **T05 – Special periods** | Điều chỉnh cuối FY | Không double-count trong closing/YTD |
| **T06 – Closing balance** | Month-end stock snapshots | Không SUM các snapshots theo thời gian |
| **T07 – Mixed currencies** | VND + USD chưa convert | Không SUM trực tiếp |
| **T08 – Target VND** | Dữ liệu ca A, 25.000 VND/USD | Revenue 220m, COGS 160m |
| **T09 – Gross margin** | Ca A | Total 27,27%, không AVG 27,50% |
| **T10 – Average price** | 220m VND / 1.700 EA | 129.412 VND/EA khi hiển thị nguyên |
| **T11 – Transaction rates** | USD 100@25.000 và 200@25.200 | Tổng 7,54m VND, không 7,56m |
| **T12 – Rounding** | 3 dòng 0,01 USD @25.137 | Phân biệt 753/754 VND theo quy tắc duyệt |
| **T13 – Missing FX** | Không có tỷ giá hợp lệ | Chặn/cảnh báo hoặc fallback đã được duyệt |
| **T14 – FX factor** | Tỷ giá trên 100 đơn vị nguồn | Không sai gấp 100 |
| **T15 – BOX→EA** | `FG-A100` 120 BOX + 20 EA | 1.460 EA |
| **T16 – Per-material factor** | A có 12 EA/BOX, B có 24 EA/BOX | Quy đổi riêng từng material |
| **T17 – Incompatible units** | Có EA và KG | Không tự SUM thành một physical quantity |
| **T18 – Denominator zero** | Revenue=0 | Margin hiện N/A/NULL theo thiết kế |
| **T19 – Credit/reversal** | Hóa đơn bị đảo/ghi có | KPI theo số ròng và sign đúng |
| **T20 – Filter parity** | Đổi company/product/time | Tử/mẫu cùng filter |
| **T21 – ACT/BUD** | Cùng kỳ, version khác | So sau khi đồng nhất currency/grain |
| **T22 – Hierarchy** | Drill company→group, product→category | Total không double-count, ratio tính lại |
| **T23 – Multi-source join** | SD item liên kết FI nhiều dòng | Không nhân amount/quantity |
| **T24 – User/version scope** | Hai role hoặc private/public versions | Phân biệt scope, không gán nhầm là lỗi actual |

**Bằng chứng UAT:** model/query, nguồn và document IDs, fiscal variant, dimension filters, currency type, rate/date, UoM factor, planning version, original/converted amount, công thức, expected/actual ở ba cấp và người xác nhận. Giữ **giá trị chính xác** và **giá trị đã format** khi kiểm thử tỷ lệ/làm tròn.

## 13. Checklist và câu hỏi tự kiểm tra

- [ ] KPI được duyệt về ý nghĩa, nguồn, grain và dấu số.
- [ ] Fiscal year/period, YTD, special period và so năm trước khớp sổ nguồn.
- [ ] Source/target currency, exchange-rate type/date/factor và số lẻ đúng chính sách.
- [ ] Quantity có UoM đúng; quy đổi ở item/material trước khi SUM.
- [ ] Additive, semi-additive và non-additive measures được phân loại đúng.
- [ ] Calculated ratio dùng **tổng tử / tổng mẫu**, không SUM/AVG tỷ lệ con khi không phù hợp.
- [ ] Xử lý denominator bằng 0, missing/NULL, số âm, reversal và credit memo.
- [ ] Actual/budget so sánh cùng kỳ, version, currency, scope, common grain.
- [ ] Đã đối chiếu leaf, subtotal, grand total, hierarchy, filter và export.
- [ ] Có log refresh/plan version, snapshot và phê duyệt nghiệm thu.

**Tự kiểm tra:**

1. Vì sao ngày **28/03/2027** thuộc FY2026 P12 trong ví dụ chứ không phải FY2027?
2. Vì sao `100 USD × 25.000 + 200 USD × 25.200` khác `300 USD × 25.200`?
3. Nếu 1 BOX của vật tư A chứa 12 EA nhưng vật tư B chứa 24 EA, phải quy đổi ở cấp nào?
4. Vì sao hai margin 25% và 30% không thể lấy AVG thành 27,5% để làm total trong tình huống A?
5. Vì sao SUM các stock snapshots cuối tháng không đại diện cho closing stock năm?
6. Tại sao số measure ở story có thể đúng tại dòng nhưng sai khi drill-up cấp group?

**Điểm cốt lõi:** một tổng hoặc tỷ lệ chỉ đáng tin khi **nguồn và grain đúng, fiscal calendar đúng, tiền tệ/đơn vị đo được chuẩn hóa, và công thức được tính ở cấp aggregation phù hợp**. Người làm SAP_FUNCTIONAL phải truy được từ chứng từ FI/CO/MM/SD/PP đến dashboard và mô hình kế hoạch; không chỉ kiểm tra con số hiển thị.
