# Đối chiếu PP đến MM, CO và FI qua tiêu hao, sản lượng và quyết toán

## 1. Mục tiêu nghiệp vụ và phạm vi

Trong **SAP Functional**, một lệnh sản xuất không chỉ là việc hoàn thành bao nhiêu thành phẩm. Nó nối **PP (Production Planning/Execution)** với **MM (Inventory Management)** qua xuất nguyên liệu và nhập sản phẩm, nối với **CO (Controlling)** qua chi phí phát sinh trên đối tượng sản xuất, và nối với **FI (Financial Accounting)** qua giá trị tồn kho, chênh lệch và bút toán cuối kỳ. Để kiểm chứng quy trình, cần trả lời đồng thời:

1. **Tiêu hao:** Nguyên vật liệu nào thực sự được xuất cho lệnh, bao nhiêu, ở plant/storage location, batch và kỳ nào?
2. **Sản lượng:** Lệnh đã xác nhận bao nhiêu sản phẩm tốt, phế phẩm, làm lại; thực tế đã **goods receipt (GR)** bao nhiêu thành phẩm?
3. **Chi phí:** Lệnh đã nhận bao nhiêu chi phí vật tư, hoạt động máy/nhân công, thuê ngoài và overhead; đã được ghi đúng đối tượng và kỳ chưa?
4. **Giá trị:** Giá trị hàng nhập, tồn kho và bút toán FI/CO có khớp chứng từ MM và phương pháp định giá không?
5. **Quyết toán (*settlement*):** Lệnh còn dở dang (*work in process – WIP*) hay đã hoàn tất; số dư còn lại được xử lý đúng kỳ, đúng receiver và đúng cấu hình chưa?

Bài thuộc chương **Tích hợp liên phân hệ**, phục vụ cấu hình và kiểm chứng SAP về sản xuất, mua hàng, tài chính và kiểm soát chi phí. Sau bài này, người học có thể lần theo chứng từ từ **BOM/production order → goods issue → confirmation → goods receipt → actual cost → WIP/variance → settlement**; phát hiện số lượng, ngày ghi sổ, tài khoản hoặc đối tượng nhận chi phí sai; thiết kế bộ đối chiếu và ca kiểm thử UAT.

**Phạm vi hệ thống:** Nội dung tập trung vào **production order rời rạc** theo cách tính giá thành **product cost by order**, có đối tượng CO tập hợp chi phí. Trong SAP ERP/ECC và SAP S/4HANA, kết cấu chứng từ, transaction/app, bút toán FI và thứ tự thao tác có thể khác theo phiên bản, loại lệnh, costing variant, **Material Ledger/Actual Costing**, định giá S/V, scope tích hợp, loại sản xuất và phương án **product cost by period** với product cost collector. Ví dụ minh họa dùng **giá chuẩn (standard price, price control S)** để phép đối chiếu rõ ràng; không được coi các bút toán này là mẫu áp dụng cứng cho mọi công ty.

## 2. Chuỗi quy trình tích hợp và điểm phát sinh chứng từ

~~~mermaid
flowchart TD
    A["BOM, routing, vật tư, cost center, production version"] --> B["Production order: số lượng và định mức kế hoạch"]
    B --> C["Release, reservation và kế hoạch cấp phát"]
    C --> D["MM: Goods issue nguyên liệu; có thể backflush"]
    B --> E["PP: Xác nhận công đoạn, yield, scrap, thời gian"]
    E --> F["CO: Actual activity allocation, chi phí khác"]
    D --> G["CO: Chi phí vật tư vào production order"]
    B --> H["MM: Goods receipt thành phẩm"]
    H --> I["Tồn thành phẩm và FI theo định giá"]
    G --> J["Tổng chi phí thực tế / đối tượng CO"]
    F --> J
    I --> K["Giá trị GR ghi Có production order"]
    J --> L{"Lệnh còn mở hay đã hoàn tất?"}
    K --> L
    L -->|"Còn dở dang"| M["Tính WIP theo phương pháp được cấu hình"]
    L -->|"Đã đủ điều kiện kết thúc"| N["Tính variance nếu áp dụng"]
    M --> O["Settlement / period-end closing"]
    N --> O
    O --> P["Kiểm tra FI/CO, Material Ledger và số dư order"]
~~~

Sơ đồ mô tả **quan hệ nghiệp vụ**, không ép thứ tự thao tác duy nhất. Chẳng hạn, confirmation có thể kích hoạt **backflush** tự động xuất nguyên liệu; hoạt động sản xuất có thể được phân bổ chi phí từ chính confirmation; GR có thể được post từng phần trước khi lệnh hoàn tất. Các bước WIP, variance và settlement phụ thuộc loại order, trạng thái và cấu hình kiểm soát kỳ.

### 2.1. Bằng chứng cần giữ ở mỗi bước

| Bước | Chứng từ hoặc dữ liệu nguồn | Đối tượng/câu hỏi kiểm tra |
| --- | --- | --- |
| Kế hoạch | Material master, BOM, routing, work center, production version, costing master | Có đúng linh kiện, định lượng, standard price, activity rate và hiệu lực? |
| Tạo production order | Order/header/item, components, operations, planned quantity, settlement rule | Đúng plant, loại lệnh, quantity, cost object, receiver, phiên bản sản xuất? |
| Cấp/tiêu hao NVL | Reservation, material document, movement type, số lượng GI/reversal | Đã xuất thực tế cho đúng order, material, batch, sloc, kỳ ghi sổ? |
| Xác nhận sản xuất | Operation confirmation, yield, scrap, rework, actual activity | Thực hiện bao nhiêu, có xác nhận trùng, có backflush tự động không? |
| GR thành phẩm | Material document, stock type, batch, delivery/GR status | Hàng nào thực nhập kho, số lượng/giá trị theo định giá bao nhiêu? |
| Actual cost CO | Dòng chi phí order, cost element, activity allocation, overhead, external processing | Chi phí phát sinh đúng nguồn, đối tượng nhận và kỳ? |
| WIP/variance | Kết quả tính cuối kỳ, trạng thái order, costing variant | Lệnh được phân loại là dở dang hay hoàn tất, có đủ điều kiện tính không? |
| Settlement | Settlement rule/receiver, settlement document, FI/CO/ML relevant postings | Số dư, đối tượng nhận, kỳ và số tiền đã xử lý hợp lệ? |

**Khóa đối soát xuyên phân hệ:** production order và item/operation → reservation/component → material document item (GI/GR/return) → confirmation/activity → CO actual line items → WIP/variance result → settlement document → FI/ML document. Không đối soát chỉ bằng ngày hoặc tổng chi phí plant vì nhiều lệnh có thể dùng chung material, work center và tài khoản.

## 3. Dữ liệu chủ quyết định phép đối chiếu

| Nhóm dữ liệu | Trường cần soát | Hậu quả khi sai |
| --- | --- | --- |
| **Material master** | Material, base UoM, plant, valuation class, price control S/V, standard/moving price, batch management | Sai số lượng quy đổi, sai tài khoản hoặc giá trị GI/GR |
| **BOM** | Component, quantity per assembly, scrap factor, hiệu lực, alternative BOM | Tiêu hao dự kiến sai hoặc cấp nhầm linh kiện |
| **Routing/recipe & work center** | Operations, work center, standard values, control key, activity type, cost center | Activity cost sai hoặc không cập nhật từ confirmation |
| **Production version** | Ánh xạ BOM/routing, lot-size range, thời gian hiệu lực | Chọn nhầm cách sản xuất, định mức và chi phí kế hoạch |
| **Order type & parameters** | Reservation, backflush, automatic GR, costing, status rules, settlement profile | Hạch toán thiếu/trùng hoặc không quyết toán được |
| **Pricing & costing** | Cost estimate, costing variant, valuation variant, activity price, overhead | Chênh lệch chi phí giữa plan và actual không giải thích được |
| **FI/CO configuration** | Account determination, cost elements, settlement rule, receiver, fiscal period, Material Ledger nếu có | Bút toán sai tài khoản/kỳ, lệnh còn số dư hoặc settlement lỗi |

Giá trị tiêu hao có thể phụ thuộc batch valuation/split valuation, moving average, standard price và cách xác định giá theo thời điểm xuất. Với price control **S**, chi phí GI của nguyên liệu thường theo **giá chuẩn đang áp dụng** tại thời điểm post; GR thành phẩm thường định giá theo giá chuẩn thành phẩm. Với **V** hoặc actual costing, không dùng máy móc giá chuẩn trong ví dụ để khẳng định số tiền thật.

Đối chiếu cũng phải thống nhất **đơn vị tính**, **currency**, **valuation area**, **ngày chứng từ và ngày hạch toán**, **kỳ kế toán**; trường hợp đa tiền tệ cần nhận diện loại tiền đang so. Một lệnh có physical movement ở ngày cuối tháng nhưng posting date sang tháng sau có thể tạo chênh kỳ dù số lượng cả hai kỳ cộng lại khớp.

## 4. PP → MM: đối chiếu tiêu hao và sản lượng

### 4.1. Nguyên liệu xuất cho production order

Trong luồng sản xuất rời rạc phổ biến, **goods issue 261** ghi xuất linh kiện cho production order; **262** thường dùng đảo GI 261. Những loại movement khác có thể áp dụng với nghiệp vụ đặc biệt, subcontracting, split stock hoặc thiết kế cụ thể. Kết quả phải xác định từ **material document thực tế**, không chỉ từ planned component quantity trên order.

Nguyên tắc kiểm tra theo từng component, batch và phạm vi:

> **Tiêu hao ròng đã ghi sổ = tổng goods issue hợp lệ − tổng reversal/return của cùng nghiệp vụ**, sau khi loại các chứng từ hủy và quy đổi đơn vị chính xác.

Ví dụ, lệnh có reservation 200 KG nguyên liệu nhưng actual GI 180 KG thì **200 KG chỉ là kế hoạch**, không được ghi nhận tự động là chi phí 200 KG. Nếu có GI 190 KG rồi đảo 10 KG hợp lệ, tiêu hao ròng là **180 KG**. Có thể có hàng đã staging ở khu sản xuất nhưng chưa GI; đó cũng chưa chắc là tiêu hao ghi sổ.

**Backflush** có thể tự post GI khi xác nhận công đoạn. Với hệ thống dùng backflush, việc nhân viên vừa làm manual 261 vừa xác nhận sinh GI tự động có thể làm tiêu hao tăng gấp đôi. Khi thấy lượng GI sai, phải kiểm tra cờ backflush, material documents từ confirmation, reprocessing records, lỗi posting và phép đảo trước khi điều chỉnh.

### 4.2. Xác nhận sản xuất: yield, scrap, rework

**Operation confirmation** ghi sản lượng thao tác và các số liệu hoạt động thực tế, có thể là nguồn tính activity cost. Cần phân biệt:

- **Yield / good quantity:** lượng thành phẩm tốt được báo cáo tại công đoạn.
- **Scrap:** lượng lỗi/phế phẩm ghi nhận trong quá trình làm, cần xem định nghĩa và phương án hạch toán cụ thể.
- **Rework:** lượng làm lại/giờ công bổ sung; tùy quy trình có thể có rework order hoặc xác nhận riêng.
- **Goods receipt:** lượng thành phẩm **thực sự được post nhập tồn**; không nhất thiết bằng tổng yield confirmation ở mọi thời điểm.

Một lệnh ghi confirmation **95 EA yield + 5 EA scrap** không chứng minh đã GR **95 EA**; phải mở material document nhập kho. Ngược lại, GR 95 EA có thể đã post dù một vài operation confirmations chưa hoàn chỉnh trong các quy trình cho phép. Nếu production order có GR tự động từ confirmation, cần kiểm tra automatic GR setup, reprocessing error và các chứng từ sinh ra.

### 4.3. Nhập thành phẩm và trạng thái lệnh

Trong luồng thông dụng, **goods receipt 101** vào production order ghi tăng tồn thành phẩm; **102** thường là reversal. GR có thể vào **unrestricted**, **quality inspection** hoặc loại stock khác theo quy trình. Số lượng nhập ròng phải xét GR, reversal, return/adjustment và những chứng từ cùng order; đừng cộng gross receipts khi có reversal.

Các trạng thái như **REL** (released), **CNF/PCNF** (confirmed/partially confirmed), **DLV/PDLV** (delivered/partially delivered) và **TECO** (technically completed) cho biết các khía cạnh xử lý khác nhau. **TECO không tự chứng minh đã settlement**, và **CNF không tự chứng minh GR đầy đủ**. Chỉ đối chiếu số lượng bằng chứng từ và cost bằng actual postings.

### 4.4. Bảng kiểm tra theo dòng

| Dữ liệu từ PP | Dữ liệu từ MM | Đối chiếu cần làm |
| --- | --- | --- |
| Planned BOM component 200 KG | GI 180 KG hợp lệ | So plan/actual, xem thiếu cấp phát hay tiêu hao hiệu quả |
| GI 190 KG, reversal 10 KG | Net movement 180 KG | Tránh tính cả chứng từ đảo vào actual |
| Confirmation yield 95 EA | GR 95 EA | Khớp số lượng nhưng vẫn phải kiểm tra stock type và batch |
| Confirmation scrap 5 EA | Không có GR 5 EA | Không coi scrap như sản phẩm tốt đã nhập |
| Order TECO | Chưa chạy settlement | Lệnh có thể còn số dư CO cần xử lý |

## 5. MM → CO/FI: giá trị thực tế của một lệnh sản xuất

### 5.1. Nhận diện các nguồn phát sinh actual cost

| Nguồn chi phí | Tác động lên production order | Chứng cứ đối chiếu |
| --- | --- | --- |
| **GI nguyên vật liệu** | Thường ghi Nợ chi phí/giá trị tiêu hao trên order và giảm tồn NVL | Material document item, giá trị movement, cost element/G/L |
| **Activity allocation** từ work center/cost center | Thường ghi Nợ order và ghi Có đối tượng cung cấp hoạt động trong CO | Confirmation, activity type, quantity, activity price, CO postings |
| **Overhead** theo costing sheet | Ghi thêm chi phí theo quy tắc phân bổ nếu đã tính và post | Base amount, rate, calculation run, overhead cost element |
| **External processing/subcontracting liên quan** | Có thể phát sinh chi phí qua service receipt/PO/invoice theo thiết kế | PO, goods/service receipt, vendor invoice, CO actual |
| **Rework, scrap, return/reversal** | Thay đổi lượng và/hoặc chi phí ròng | Order, confirmation, movement và cost postings có tham chiếu |
| **GR thành phẩm** | Thường **ghi Có order** theo giá trị được định giá tại GR | Material document GR, FI document, giá thành/giá vật tư |
| **Settlement** | Chuyển số dư giá trị đủ điều kiện đến receiver theo rule | Settlement document, order balance, FI/CO/ML liên quan |

**Không cộng activity confirmation như một bút toán FI độc lập nếu chỉ có phân bổ nội bộ trong CO.** Theo phiên bản và cấu hình, chuyển chi phí nội bộ được thể hiện trong hệ thống controlling/universal journal với tài khoản và đối tượng, nhưng không nhất thiết làm thay tổng tài sản hay tạo đối ứng nợ phải trả bên ngoài như hóa đơn mua hàng. Cần đối chiếu đúng loại journal/cost element, đừng lấy mỗi FI trial balance để thay sổ chi phí của order.

### 5.2. Điểm ghi sổ trong mô hình giá chuẩn

Ở một mô hình đơn giản với price control **S**, các bút toán tổng quát thường hiểu như sau:

| Sự kiện | Nơi giảm/tăng giá trị | Dòng chi phí trên production order |
| --- | --- | --- |
| GI linh kiện từ kho | Giảm tồn NVL theo giá hạch toán; ghi chi phí tiêu hao vào order | **Nợ order** |
| Phân bổ giờ máy/nhân công | Ghi Nợ order, ghi Có cost center/đối tượng cấp activity trong CO | **Nợ order** |
| Áp overhead hợp lệ | Ghi chi phí được phân bổ qua CO | **Nợ order** |
| GR thành phẩm | Tăng tồn thành phẩm theo giá chuẩn, ghi đối ứng với order | **Có order** |
| Settlement variance theo thiết kế | Chuyển phần chênh đủ điều kiện tới receiver/tài khoản phù hợp | **Có hoặc Nợ order** để xử lý số dư được settlement |

Đây là **logic bên Nợ/Có của đối tượng tập hợp chi phí**; không thay bút toán hạch toán chi tiết của doanh nghiệp. Tài khoản giá vốn/tồn/chênh giá do valuation class, account determination, account assignment và các quy tắc FI/CO quyết định. Trong SAP S/4HANA, giao dịch MM có thể lưu logistics data trong mô hình vật tư và ghi giá trị vào **Universal Journal (ACDOCA)**; không suy rằng mỗi dòng MM nhất thiết tạo một accounting document theo cùng mẫu nếu là giao dịch không định giá.

## 6. Ví dụ xuyên suốt: tiêu hao, sản lượng, chi phí và quyết toán

Đây là **ca mô phỏng độc lập**, chưa có VAT và chưa xét chi phí bán hàng, vận chuyển hoặc phân bổ khác. Dữ liệu chỉ phục vụ phép đối soát, không phải giá chuẩn SAP cố định. Giả sử:

- Production order **PRD-DEMO-1001**, plant **P100**, sản xuất kế hoạch **100 EA** thành phẩm **FG-A**.
- Thành phẩm **FG-A** sử dụng **standard price 120.000 VND/EA**. Lệnh thuộc đối tượng tính giá thành theo order và đủ điều kiện settlement sau khi hoàn tất.
- Định mức kế hoạch NVL **160 KG** vật tư **RM-X**, giá hạch toán **50.000 VND/KG**. Kế hoạch **40 giờ activity × 75.000 VND/giờ** và **1.000.000 VND overhead**. Tổng chi phí kế hoạch = **12.000.000 VND**, bằng 100 EA × 120.000 VND.
- Thực tế post **180 KG** GI ròng (đã loại mọi reversal), **40 giờ activity** được tính phí đúng rate 75.000 VND/giờ, và **1.000.000 VND overhead** đã được post vào order.
- Confirmation ghi **95 EA yield** và **5 EA scrap**; thực nhập kho **95 EA** thành phẩm theo GR hợp lệ.
- **Giả định quan trọng:** 5 EA scrap là tổn thất đã xác nhận, **không phải** 5 EA hàng còn dở dang; lệnh đã hoàn thành công việc, được chấp nhận kết thúc kỹ thuật và đủ điều kiện xử lý variance/settlement trong kỳ. Để minh họa, bỏ qua công việc dở dang khác, by-product, split valuation và actual costing adjustment.

### 6.1. Đối chiếu số lượng

| Chỉ tiêu | Kế hoạch | Thực tế hợp lệ | Chênh lệch/diễn giải |
| --- | ---: | ---: | --- |
| Số lượng production order | 100 EA | 100 EA được xử lý kết quả | Không tự đồng nghĩa 100 EA thành phẩm tốt |
| Tiêu hao RM-X | 160 KG | **180 KG** | Vượt định mức tuyệt đối **20 KG** |
| Activity | 40 giờ | **40 giờ** | Không lệch giờ trong dữ kiện |
| Yield | 100 EA kế hoạch | **95 EA** | Thiếu 5 EA thành phẩm tốt |
| Scrap | 0 EA trong giả định kế hoạch | **5 EA** | Phế phẩm cần bằng chứng confirmation |
| Goods receipt FG-A | 100 EA mục tiêu | **95 EA** | Chỉ 95 EA đã tăng stock |

Tỷ lệ đạt thành phẩm tốt (*good yield rate*) trong tình huống này = 95 / (95 + 5) = **95%**. Tỷ lệ scrap = **5%** theo tổng số lượng hoàn thành đã xác nhận. Mức tiêu hao RM-X trên mỗi EA tốt = 180 / 95 ≈ **1,8947 KG/EA tốt**, so với định mức tổng quát 160 / 100 = **1,6 KG/EA kế hoạch**. So sánh này giúp phân tích hiệu quả, nhưng phân loại *usage variance*, *scrap variance* chính thức phải theo thuật toán tính variance/costing do SAP cấu hình.

### 6.2. Đối chiếu giá trị theo từng dòng thực tế

| Dòng phát sinh | Phép tính | Nợ order (+) | Có order (−) |
| --- | --- | ---: | ---: |
| GI RM-X 261, ròng 180 KG | 180 × 50.000 | **9.000.000** | – |
| Activity thực tế 40 giờ | 40 × 75.000 | **3.000.000** | – |
| Overhead đã post | Giá trị giả định | **1.000.000** | – |
| GR FG-A 101, ròng 95 EA | 95 × 120.000 | – | **11.400.000** |
| **Tổng trước settlement** | | **13.000.000** | **11.400.000** |
| **Số dư order trước settlement** | 13.000.000 − 11.400.000 | **1.600.000** | |

Kết quả:

- **Actual production cost = 13.000.000 VND**, gồm vật tư 9.000.000, activity 3.000.000 và overhead 1.000.000.
- **Finished goods GR value = 11.400.000 VND**, theo **95 EA × 120.000 VND** dưới giả định giá chuẩn.
- **Số dư Nợ order = 1.600.000 VND** trước kết chuyển/quyết toán; trong ca **đã hoàn thành và không có WIP**, đây là khoản cần phân tích và xử lý theo variance/settlement.

**Không khẳng định toàn bộ 1.600.000 VND thuộc một variance category cụ thể.** Có thể thấy hiệu ứng minh họa: thực tế dùng nhiều hơn kế hoạch **20 KG × 50.000 = 1.000.000 VND** và chỉ có **95 EA** ghi Có order thay vì giá trị dự kiến 100 EA, chênh **5 × 120.000 = 600.000 VND**. Tuy nhiên, trong **target cost/variance calculation**, SAP có thể phân rã thành input quantity, scrap, output price, remaining variance... theo bộ cấu hình và cách tính target; phép phân tích số học này không thay kết quả báo cáo variance chính thức.

### 6.3. Minh họa bút toán và đối tượng ghi nhận

Để tránh nhầm **CO activity allocation** với chứng từ FI và tránh đoán tài khoản G/L, bảng ghi tên nhóm tài khoản/đối tượng, không gán mã G/L thực tế:

| Bước | Nguồn | Ý nghĩa đối ứng cần truy |
| --- | --- | --- |
| Xuất NVL 180 KG | GI 261 hợp lệ, material document | Giảm inventory RM-X **9.000.000**; ghi chi phí vật tư vào production order **9.000.000** |
| Xác nhận 40 giờ activity | Confirmation và CO allocation | Order nhận chi phí hoạt động **3.000.000**; cost center/đối tượng phát activity ghi đối ứng trong CO |
| Chạy overhead | Overhead calculation/CO posting | Order nhận thêm chi phí **1.000.000**; đối ứng theo thiết kế overhead |
| Nhập FG-A 95 EA | GR 101 hợp lệ, material/FI document | Tăng inventory FG-A **11.400.000**; order được ghi Có **11.400.000** |
| Tính và settlement cuối kỳ | Variance/settlement documents | Chuyển **1.600.000** số dư đủ điều kiện khỏi order tới receiver/tài khoản phù hợp **theo cấu hình** |

Trong **một cấu hình minh họa với standard price và settlement variance tới price difference**, giả sử bước settlement ghi **Có order 1.600.000 VND** và **Nợ đối tượng/tài khoản price difference 1.600.000 VND**. Sau khi xử lý đầy đủ, số dư order liên quan đến ca này là **0 VND**. Đây là ví dụ có điều kiện: receiver, việc ghi vào price difference hay Material Ledger, thời điểm ghi và tác động cuối cùng tới tồn/giá vốn **phụ thuộc settlement rule và actual costing của hệ thống**; không tự lập bút toán theo đúng mẫu này nếu chưa kiểm tra cấu hình.

### 6.4. Trường hợp gần giống nhưng kết luận khác: lệnh còn dở dang

Giả sử cũng có GR **95 EA**, nhưng **5 EA còn lại đang sản xuất**, **chưa xác nhận scrap**, operation chưa hoàn tất và order chưa đủ điều kiện final. Khi đó **không được tự gọi toàn bộ số dư order 1.600.000 VND là variance đã quyết toán**. Tùy status và phương pháp **WIP calculation**, hệ thống có thể ghi nhận một phần chi phí còn dở dang để kết chuyển cuối kỳ; các khoản variance chỉ tính khi điều kiện phù hợp được đáp ứng. Cần truy:

1. Order status, confirmed yield/scrap, delivery tolerance và phần hoạt động chưa hoàn tất.
2. Actual debit/credit đã post; phần component GI cho WIP; GR từng đợt.
3. Phương pháp WIP theo kế hoạch thực tế, kết quả calculation và số WIP đã settlement ở các kỳ.
4. Điều kiện chuyển từ WIP sang variance khi order đạt trạng thái tương ứng; kiểm tra các reversal WIP nếu kỳ sau hoàn tất.

**Cùng một số dư order không thể tự quyết định là WIP hay variance chỉ bằng phép trừ**. Quy trình cuối kỳ, status và cấu hình costing giải thích bản chất số dư.

## 7. CO → FI: WIP, variance và settlement cuối kỳ

### 7.1. Trình tự kiểm tra đóng kỳ

Với mô hình **product cost by order**, một chuỗi kiểm tra điển hình là:

1. **Chốt phát sinh nghiệp vụ:** xác minh GI/GR/reversal, confirmations, activity allocations, external processing, chi phí liên quan đã post đúng kỳ; xử lý lỗi backflush hoặc giao dịch chưa đồng bộ.
2. **Đánh giá trạng thái order:** xác định còn phần việc thực sự dở dang, đã giao hoàn tất, TECO hay đang có posting sau TECO; xác nhận theo tiêu chí doanh nghiệp.
3. **Tính chi phí còn thiếu:** kiểm tra activity rate, phân bổ lại chi phí theo quy trình, overhead, chi phí bên thứ ba và các hoạt động period-end khác trước khi chốt số dư.
4. **WIP calculation** đối với các order đủ điều kiện, theo results analysis/costing design thực tế; kiểm tra WIP phát sinh, WIP kỳ trước và khi nào phải reverse.
5. **Variance calculation** đối với order đủ điều kiện hoàn tất theo mô hình costing; so target/actual, xác minh nhóm chênh lệch và dấu.
6. **Settlement** theo kỳ và rule được duyệt; kiểm tra receiver, amount, currency, posting status, FI/CO/ML và balance order.
7. **Đối chiếu sau quyết toán:** so cost object, tài khoản tồn, price difference, WIP, chênh lệch trong FI/CO/Material Ledger; giải thích mọi order còn số dư và mọi lỗi chưa được xử lý.

Thứ tự chính xác và loại chương trình có thể khác theo giải pháp SAP, cách tính overhead, trạng thái, costing object và phương pháp actual costing. Không dùng một lệnh chạy settlement như giải pháp cho **dữ liệu nguồn sai**; nếu GI/GR sai, phải điều chỉnh chứng từ nguồn trước khi tái tính và settlement theo quy trình có kiểm soát.

### 7.2. Cách đọc WIP và variance

| Tình trạng nghiệp vụ | Trọng tâm kế toán chi phí | Dấu hiệu cần kiểm chứng |
| --- | --- | --- |
| Order đã bắt đầu nhưng còn sản phẩm/công việc chưa hoàn tất | **WIP** theo phương pháp tính phù hợp | Status, actual debit/credit, WIP calculated, WIP posted, reversal liên kỳ |
| Order hoàn tất và đủ điều kiện variance | **Production variance** theo target/actual costing | Confirmation, delivery/TECO, GR value, actual cost, variance calculated |
| Order đã tính variance nhưng chưa settlement | Khoản chênh vẫn cần xử lý trên đối tượng CO | Settlement rule, trạng thái run, receiver và period |
| Order đã settlement nhưng có posting bổ sung | Có thể cần tính lại và settlement tiếp | Bút toán phát sinh sau settlement, kỳ mở, documents mới |
| Giá trị tồn đã cập nhật nhưng GL/ML chưa phản ánh dự kiến | Sai đối chiếu kỳ hoặc định giá | Price control, valuation area, posting date, Material Ledger/actual costing |

**WIP không đồng nghĩa tổng số dư order** trong mọi trường hợp. Hệ thống có các phương pháp tính và quy tắc hạch toán WIP; đặc biệt với partial delivery, product cost collectors hay production cost by period, phép đo chi phí dở dang có thể khác ví dụ minh họa. **Variance cũng không phải lúc nào bằng actual cost trừ toàn bộ receipts**: target cost, scrap, price differences, settlement rule và các khoản khác ảnh hưởng kết quả chính thức.

### 7.3. Settlement rule và receiver

Khi rà soát quyết toán, đối chiếu **production order/type**, settlement profile, **settlement rule**, receiver hợp lệ, loại settlement (theo kỳ/toàn phần, tùy thiết lập), tỷ lệ phân bổ, kỳ hạch toán và log lỗi. Ví dụ receiver có thể liên quan vật tư, tài khoản/chênh lệch giá, đối tượng lợi nhuận, sales order hoặc cost object khác tùy kiểu sản xuất và cấu hình. Không suy rằng mọi production order đều settlement về một G/L hoặc luôn ghi hết vào giá vốn.

Với thành phẩm **standard price S**, hệ thống thường giữ giá trị nhập kho theo standard cost và xử lý chênh lệch sản xuất qua tài khoản/đối tượng chênh giá theo cấu hình. Nếu có **Material Ledger/Actual Costing**, điều chỉnh phân bổ chênh vào hàng tồn và hàng đã tiêu thụ có thể diễn ra theo quy trình định giá cuối kỳ. Do đó, cần phân biệt:

- **Số lượng tồn kho** và giá trị đã post ở GR ban đầu.
- **Giá trị inventory/price differences** sau settlement production order.
- **Giá trị cuối cùng** sau quy trình actual costing, nếu áp dụng.

Chỉ sử dụng số liệu cùng kỳ, cùng currency type và cùng bước đóng kỳ để đối chiếu; không so snapshot trước actual costing với báo cáo sau actual costing rồi coi chênh lệch là lỗi.

## 8. Cách lập báo cáo đối soát theo production order

### 8.1. Mẫu dữ liệu cần trích

| Nhóm | Trường tối thiểu | Kiểm tra |
| --- | --- | --- |
| Khóa order | Order ID, plant, order type, material FG, batch/valuation, period | Đúng đối tượng và thời gian |
| Kế hoạch | Planned order quantity, BOM components, routing, planned/target cost | Căn cứ giải thích chênh lệch |
| GI nguyên liệu | Material document/item, movement, component, batch, sloc, UoM, quantity, posting date, amount | Tính ròng sau reversal/return |
| PP confirmation | Confirmation ID, operation, yield, scrap, rework, activity qty, posting date, trạng thái hủy | So thực hiện và nguồn activity |
| GR thành phẩm | Material document/item, movement, FG material/batch, stock type, quantity, valuation, amount | Chỉ tính nhập kho thực và lượng ròng |
| CO actual | Cost element/G/L, business transaction, amount, currency, order receiver/source, period | Phân loại material, labor/machine, overhead, outside processing |
| WIP/variance | Run ID/status, calculated amount, posted amount, cost categories, prior-period reversal | Đúng đối tượng, đúng kỳ và trạng thái |
| Settlement | Receiver, settlement rule, amount, run log, FI/CO/ML document | Số dư sau settlement, lỗi chưa xử lý |

**Quy tắc kỹ thuật:** Giữ nguyên **document number + fiscal year + item + reversal reference** và order reference; xác định sign từ business transaction/movement type. Bản ghi hủy/đảo phải được phản ánh trong tổng ròng, không xóa khỏi dấu vết đối soát. Nếu dùng nhiều currency, tuyệt đối không cộng số giữa currency khác nhau.

### 8.2. Các phép kiểm tra số lượng

~~~text
Net component GI
  = hợp lệ 261 (hoặc movement issue tương ứng)
  - reversals/returns cùng phạm vi và kỳ

Net finished goods GR
  = hợp lệ 101 (hoặc movement GR tương ứng)
  - reversals/returns cùng phạm vi và kỳ

Confirmed quantity
  = các confirmations còn hiệu lực, phân tách yield / scrap / rework

Kiểm tra chéo:
  Net FG GR có phù hợp với confirmed yield và process design?
  Net material GI có phù hợp consumption dự kiến, batch/UoM và backflush?
~~~

Không ép mọi công đoạn trên routing có cùng yield, cũng không cộng yield của các operations liên tiếp để suy ra số lượng FG cuối. Chỉ so **đúng công đoạn, đúng đối tượng và đúng định nghĩa sản lượng**; một sản phẩm có thể đi qua nhiều operation confirmations nhưng chỉ GR một lần.

### 8.3. Các phép kiểm tra giá trị

~~~text
Total actual debit of order
  = vật tư + hoạt động + overhead + chi phí khác đã ghi ròng

Total credits of order before settlement
  = giá trị GR + credits khác (nếu có)

Order balance before period-end postings
  = total debits - total credits

Sau các bước WIP, variance và settlement hợp lệ:
  kiểm tra balance order và các receivers theo log, kỳ, currency,
  không tự kết luận mọi balance khác 0 đều sai.
~~~

Để đối chiếu FI, phân biệt **postings tác động inventory/value trên sổ cái** với **phân bổ hoạt động nội bộ CO**; đối chiếu theo accounting document, G/L/cost element, valuation class, posting period và cost object. Nếu giá trị GI material trên FI là 9.000.000 VND nhưng dòng vật tư trên CO của order chỉ 8.500.000 VND, cần kiểm tra **order assignment, movement/reference, reversal, kỳ, currency và nguồn chi phí** thay vì “bù tay” 500.000 VND vào order.

### 8.4. Truy theo thứ tự khi phát hiện sai lệch

1. **Số lượng sai:** bắt đầu từ reservation/BOM và material documents; kiểm tra batch, unit, movement, backflush, confirmation, GR, reversal và order status.
2. **Số lượng đúng, giá trị sai:** kiểm tra price control, valuation, valuation class, price change, activity price, overhead, invoice adjustment, actual cost của order.
3. **Order balance khác kỳ vọng:** phân tích WIP, scrap, target/actual, GR value, variance, settlement rule, period-end status.
4. **CO khớp nhưng FI/ML lệch:** kiểm tra FI document, account determination, posting period, receiver, Material Ledger và mức độ hoàn tất actual costing.
5. **Đã sửa nguồn:** chạy lại các bước liên quan trong đúng quy trình/kỳ và đối chiếu sau sửa; lưu chứng từ điều chỉnh, không xóa log.

## 9. Các lỗi thường gặp và cách kiểm chứng

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh và xử lý |
| --- | --- | --- |
| GI lớn gấp đôi dự kiến | Manual issue đồng thời backflush | So material document với confirmation/reprocessing; reverse chứng từ trùng theo quyền, sửa quy trình |
| Chi phí vật tư lớn dù số lượng đúng | Giá valuation, batch/split valuation, price change hoặc sai tài khoản/plant | Kiểm tra amount, price control, posting date và account determination |
| CO không ghi nhận chi phí GI | Goods movement gắn sai order, cost assignment hoặc không hoàn tất posting | Truy material doc item, accounting/CO document và reference |
| PP báo 95 EA tốt nhưng GR chỉ 80 EA | GR chưa post, auto-GR lỗi, stock type khác hoặc GR thiếu 15 EA | So confirmation, material GR, reprocessing và stock category |
| GR 95 EA nhưng inventory report hiển thị 90 EA | Có GI/transfer/quality/blocked stock sau GR hoặc lệch phạm vi báo cáo | Truy material movements sau GR, plant/sloc, batch và cutoff |
| Activity cost bằng 0 dù có 40 giờ | Activity type/rate/cost center, confirmation control key hoặc allocation chưa chạy | So work center, actual activity postings, activity price, log CO |
| Overhead không được tính | Base/rate/costing sheet hoặc chưa chạy calculation | Kiểm tra costing setup, run log và cost element |
| Order còn dư sau settlement | WIP/variance chưa tính, rule thiếu receiver, run lỗi, posting sau settlement | Xem detailed balance, settlement log, kỳ, status và posting bổ sung |
| Order bị quyết toán quá sớm | Lệnh còn dở dang nhưng bị phân loại final, status/costing sai | So DLV/TECO với confirmations, GR, WIP rule; sửa nguồn và tái xử lý được duyệt |
| Variance tăng đột biến | Scrap cao, component excess, activity lệch, GR thiếu hoặc target cost sai | So actual/plan/target theo quantity và period, sau đó xem variance categories |
| FI và CO khác kỳ | Posting dates, closing calendar, allocation và settlement chạy ở kỳ khác | Đối chiếu posting period/fiscal year của từng chứng từ |
| Chênh giá không khớp giá vốn | Price control S/V, Material Ledger/Actual Costing, settlement receiver | Xem configuration và bước close; phân biệt trước/sau actual costing |

**Điều tra theo bản ghi gốc**, không chỉ theo một số tổng. Chênh 1.000.000 VND có thể do nguyên liệu xuất vượt, giá nhập khác, phân bổ cost center hoặc GI hạch toán sai kỳ. Hướng xử lý khác nhau tùy nguyên nhân, không thay thế được bằng một journal entry không có tham chiếu.

## 10. Bài thực hành tự đối chiếu

### 10.1. Tình huống độc lập

Một production order giả lập **PRD-DEMO-2002**, plant **P200**, có kế hoạch nhập **50 EA** thành phẩm **FG-B**; vật tư và thành phẩm đều được định giá theo standard price, đơn vị tiền **VND**, chưa thuế. Trong kỳ:

- Giấy xuất vật tư ghi một GI **110 KG** nguyên liệu **RM-Y** giá chuẩn **40.000 VND/KG**; sau đó có chứng từ đảo hợp lệ **10 KG** cùng lệnh.
- Xác nhận công đoạn cuối ghi **48 EA yield** và **2 EA scrap**. Hệ thống chỉ có goods receipt ròng **48 EA**, giá chuẩn FG-B **110.000 VND/EA**.
- CO ghi **1.400.000 VND** activity allocation và **300.000 VND** overhead đúng order và đúng kỳ.
- Giả sử 2 EA scrap đã được xác nhận là tổn thất cuối cùng, order đã hoàn tất, không có WIP, các khoản phát sinh khác bằng 0 và hệ thống cho phép variance settlement.

**Yêu cầu:** (1) Tính net GI và giá trị vật tư vào order; (2) tính tổng actual debit, GR credit và order balance trước settlement; (3) nêu vì sao 48 EA yield và 48 EA GR khớp không có nghĩa giá thành khớp kế hoạch; (4) xác định các bằng chứng cần xem để settlement; (5) điều gì đổi khác nếu 2 EA còn lại là WIP thay vì scrap?

### 10.2. Tự kiểm tra đáp án

| Phép tính | Kết quả |
| --- | ---: |
| Net GI = 110 − 10 | **100 KG** |
| Giá trị vật tư = 100 × 40.000 | **4.000.000 VND** |
| Tổng actual debit = 4.000.000 + 1.400.000 + 300.000 | **5.700.000 VND** |
| Giá trị GR = 48 × 110.000 | **5.280.000 VND** |
| Số dư order trước settlement = 5.700.000 − 5.280.000 | **420.000 VND Nợ** |

48 EA **confirmed yield** trùng với 48 EA **GR** chỉ cho thấy lượng báo cáo thành phẩm tốt và lượng thực nhập phù hợp trong dữ kiện. Chi phí vẫn có thể khác chuẩn do **tiêu hao ròng, giá nguyên liệu, activity, overhead và scrap**. Để settlement, cần chứng từ GI/reversal, GR, confirmation, CO actual, status final, kết quả variance, settlement rule/receiver và posting period; sau đó đối chiếu bút toán FI/CO thực tế.

Nếu 2 EA còn lại **chưa hoàn thành**, phải thay giả định trạng thái và xem WIP calculation trước khi quyết định có variance hay chưa. **Không tự ghi nhận 420.000 VND là chênh lệch cuối cùng chỉ từ order balance**, vì đó có thể là tổng số dư liên quan sản xuất đang thực hiện.

## 11. Bộ ca kiểm thử SAP Functional/UAT

Chuẩn bị dữ liệu master và kỳ kế toán có kiểm soát; với từng ca, lưu **order ID, material document, confirmation, accounting/CO posting, status, settlement log**. Bảng là tiêu chí nghiệp vụ; transaction và ứng dụng được chọn sau khi xác nhận SAP release và cấu hình của môi trường kiểm thử.

| Mã ca | Tình huống | Kết quả cần kiểm chứng |
| --- | --- | --- |
| INT-01 | BOM dự kiến 160 KG, GI thực tế 180 KG | PP plan và MM actual phân biệt rõ; CO material cost theo GI ròng |
| INT-02 | GI 190 KG sau đó reversal 10 KG | Net GI = 180 KG; order actual cost phản ánh số ròng; không tính trùng |
| INT-03 | Manual GI cùng lúc confirmation backflush | Có kiểm soát phát hiện duplicate; reversal đúng chứng từ nguồn |
| INT-04 | Confirmation 95 EA yield, 5 EA scrap; GR 95 EA | Yield/scrap và GR được truy độc lập, không nhập scrap thành FG tốt |
| INT-05 | GR 95 EA, sau đó reversal GR 5 EA | GR ròng 90 EA; giá trị FG/order credit được cập nhật, trạng thái được tái đánh giá |
| INT-06 | Actual activity 40 giờ, activity rate 75.000 | Order nhận activity cost 3.000.000 VND theo rate/cấu hình hợp lệ |
| INT-07 | Overhead 1.000.000 VND chưa được post, sau đó chạy tính | Thấy đúng chi phí bổ sung và điều kiện period-end |
| INT-08 | Ca PRD-DEMO-1001 hoàn tất, không WIP, actual 13 triệu và GR 11,4 triệu | Số dư trước settlement 1,6 triệu; variance/receiver theo cấu hình |
| INT-09 | Lệnh GR từng phần, còn công việc đang thực hiện | Đánh giá WIP đúng phương pháp; không ép số dư vào variance |
| INT-10 | Order TECO nhưng settlement rule sai hoặc thiếu receiver | Hệ thống cho thông tin lỗi/không quyết toán sai; có quy trình sửa và chạy lại |
| INT-11 | Posting thêm GI sau khi đã settlement trong kỳ cho phép | Có kiểm soát tái tính và settlement bổ sung; không che chênh lệch |
| INT-12 | Material price control S so với V, có/không actual costing | Giá trị GI/GR và chênh giá được giải thích theo đúng phương pháp và thời điểm |
| INT-13 | GI cuối tháng, confirmation/GR sang tháng sau | Kiểm tra được chênh kỳ, WIP/variance và chứng từ hạch toán theo period |
| INT-14 | Sai plant, order assignment, batch hoặc đơn vị trên GI | Tìm được dòng gốc sai; sửa/reverse có tham chiếu và đối chiếu lại |
| INT-15 | Thành phẩm nhập quality stock, chưa được phát hành | Tồn và giá trị theo stock type được đối chiếu; không coi hàng này chắc chắn có thể xuất bán |
| INT-16 | Settlement hoàn tất, có Material Ledger/Actual Costing | Phân biệt kết quả trước/sau actual costing, không so trộn kỳ/currency |

**Tiêu chí nghiệm thu:** Có thể truy mọi cost line tới nguồn hợp lệ; net material movements phù hợp actual consumption; confirmation không bị coi như GR; order debits/credits có thể giải thích; WIP/variance phân loại theo status/configuration; settlement có receiver và chứng từ đúng; FI/CO được đối chiếu sau hoàn tất xử lý kỳ.

## 12. Checklist đóng hồ sơ đối chiếu PP–MM–CO–FI

- [ ] Đã chốt **production order, order type, plant, fiscal period, currency, valuation area** và dữ liệu master hiệu lực.
- [ ] Đã kiểm tra BOM/routing/work center, planned quantity, unit conversion và cost estimate.
- [ ] Đã đối chiếu GI ròng theo material/batch/sloc/UoM với component/reservation và chứng từ đảo.
- [ ] Đã kiểm tra backflush, lỗi reprocessing và mọi manual GI có thể phát sinh trùng.
- [ ] Đã đối chiếu confirmations (yield, scrap, rework, activity) theo đúng operation và phiên bản xác nhận.
- [ ] Đã đối chiếu GR thành phẩm ròng, stock type, giá trị và reference của material documents.
- [ ] Đã phân loại actual CO: vật tư, activity, overhead, chi phí ngoài và các credits, cùng nguồn của từng cost element.
- [ ] Đã so order debits/credits với vật tư/valuation và documents FI mà không cộng trùng cost allocations nội bộ.
- [ ] Đã xác định **order còn WIP hay đã final**, kết quả WIP/variance calculation và log cuối kỳ.
- [ ] Đã kiểm tra settlement rule/receiver/amount/period và FI/CO/ML documents, số dư order sau xử lý.
- [ ] Đã giải thích chênh lệch do thời điểm ghi sổ, tiền tệ, price control, actual costing hoặc chứng từ chưa hoàn tất.
- [ ] Đã lưu bảng đối soát, danh mục sai lệch, người chịu trách nhiệm, cách sửa và bằng chứng sau xử lý.

**Nguyên tắc trọng tâm:** **PP** xác định kế hoạch và xác nhận thực hiện; **MM** chứng minh lượng hàng thực xuất/nhập; **CO** tập hợp và xử lý chi phí của lệnh; **FI** ghi nhận tác động giá trị và các bút toán cuối kỳ theo cấu hình. Một lệnh có **sản lượng đúng** vẫn có thể **chi phí sai**, một lệnh có **chi phí đã post** vẫn có thể **chưa settlement**, và số dư sau GR **không tự đồng nghĩa variance** khi còn WIP. Đối chiếu đáng tin cậy phải nối các dòng chứng từ theo **order, material, quantity, giá trị, kỳ và trạng thái**.



