# Kiểm tra account assignment của chi phí vào cost center, order hoặc dự án

## 1. Mục tiêu và bối cảnh liên phân hệ

Khi doanh nghiệp mua dịch vụ bảo trì, xuất vật tư để sửa máy, thuê chuyên gia cho dự án hoặc ghi một hóa đơn chi phí trực tiếp, SAP cần trả lời **chi phí thuộc tài khoản kế toán nào và bộ phận/đối tượng nghiệp vụ nào chịu chi phí**. Phần thứ nhất liên quan **G/L account** trong FI; phần thứ hai liên quan **account assignment** tới đối tượng kiểm soát chi phí của CO hoặc Project System (PS), chẳng hạn **cost center**, **order** hoặc **WBS element** của dự án.

Với vai trò **SAP_FUNCTIONAL**, nhiệm vụ là cấu hình và kiểm chứng luồng giữa MM, PP/PM, FI, CO và PS: kiểm tra dữ liệu chủ, chứng từ yêu cầu mua/đơn mua, nhập hoặc xuất vật tư, xác nhận dịch vụ, hóa đơn nhà cung cấp, bút toán thực tế và báo cáo chi phí theo đối tượng. Một chứng từ hạch toán đúng G/L nhưng sai cost center hoặc WBS vẫn có thể làm báo cáo quản trị, ngân sách và trách nhiệm chi phí sai lệch.

Sau bài học, người học có thể:

- Phân biệt **G/L expense account**, **account assignment category** và **cost object**.
- Xác định khi nào dùng **cost center**, **order** hay **WBS element** theo mục đích nghiệp vụ.
- Đọc và kiểm tra account assignment trên PR/PO, material document, service entry, invoice và FI/CO journal.
- Giải thích khác biệt giữa **commitment**, **actual cost**, **statistical posting**, **settlement** và **capitalization**.
- Truy vết được sai lệch từ chứng từ nguồn đến tài khoản chi phí và đối tượng nhận chi phí; viết kịch bản UAT có kết quả kỳ vọng.

Bài dùng các cách gọi phổ biến trong SAP ECC và SAP S/4HANA. Tên ứng dụng, transaction, trường giao diện, account assignment category và quy tắc posting có thể thay đổi theo cấu hình của doanh nghiệp. **Các mã vật tư, tài khoản, đối tượng và số tiền trong ví dụ đều là giả lập**, không phải dữ liệu của hệ thống cụ thể.

## 2. Hiểu đúng account assignment và đối tượng chịu chi phí

Một khoản chi cần được phân loại trên ít nhất hai chiều:

| Chiều dữ liệu | Câu hỏi trả lời | Ví dụ | Ý nghĩa kiểm tra |
| --- | --- | --- | --- |
| **G/L account** | Đây là loại chi phí hoặc tài sản gì? | Tài khoản chi phí bảo trì, dịch vụ tư vấn, vật tư tiêu hao | Quyết định phân loại FI và cách ghi nhận, tùy sơ đồ tài khoản |
| **CO account assignment / cost object** | Bộ phận hoặc hoạt động nào chịu chi phí? | Cost center `CC-OPS-10`, internal order `IO-MAINT-25`, WBS `PRJ-EXP-01-01` | Đối chiếu trách nhiệm, kế hoạch, ngân sách, báo cáo và settlement |
| **Organizational context** | Giao dịch thuộc đơn vị và kỳ nào? | Company code `C100`, controlling area `A100`, plant `P100`, fiscal period 11/2026 | Ngăn nhầm tổ chức, sai kỳ hoặc thiếu quyền ghi chi phí |
| **Business source** | Giao dịch nào tạo ra phát sinh? | PO item, goods issue, service entry, supplier invoice | Là bằng chứng cho số lượng, thời điểm và số tiền |

**Account assignment category** trong chứng từ mua hàng xác định *kiểu đối tượng* được gán và các trường bắt buộc; còn mã cost center, order hoặc WBS là *đối tượng cụ thể*. G/L account là một trường khác. **Profit center** thường phục vụ phân tích trách nhiệm lợi nhuận và có thể được hệ thống suy ra; profit center **không mặc định thay thế** cho một cost object thật cần ghi nhận chi phí.

### 2.1. Ba đích gán chi phí thường gặp

| Đích | Ý nghĩa | Tình huống điển hình | Những điều phải kiểm tra |
| --- | --- | --- | --- |
| **Cost center** | Đơn vị chịu chi phí hoạt động thường xuyên | Vật tư dùng cho văn phòng, thuê vệ sinh, chi phí phòng ban | Mã cost center, hiệu lực theo ngày, controlling area, trách nhiệm và trạng thái khóa posting |
| **Order** | Đối tượng tập hợp chi phí theo công việc/đợt thực hiện; có thể là internal order, maintenance order hoặc loại order phù hợp | Sửa chữa máy, sự kiện marketing, công việc nội bộ cần theo dõi riêng | Loại order, mã order, trạng thái cho phép posting, real/statistical, settlement rule |
| **WBS element (PS)** | Cấu phần công việc của một dự án được quản lý bằng Project System | Triển khai nhà máy, lắp đặt dây chuyền, dự án tư vấn | Project/WBS, account assignment indicator, trạng thái, controlling area, ngân sách/availability control nếu áp dụng |

Một dự án có thể sử dụng **WBS**, **network/activity/order** hoặc cấu trúc kết hợp. Nếu doanh nghiệp dùng network làm đối tượng hạch toán chính, không được ép mọi khoản dự án vào WBS chỉ vì người dùng gọi chung là “project”. Cần kiểm tra object thực tế và đường quan hệ về WBS.

### 2.2. Account assignment category trên PR/PO

Trong quy trình MM Purchasing, các mã thường thấy gồm:

| Category thường gặp | Đích gán | Trường hay gặp ở PO item |
| --- | --- | --- |
| **K** | Cost center | G/L account và cost center |
| **F** | Order | G/L account và order |
| **P** | Project/WBS element | G/L account và WBS element |
| **A** | Asset | Asset master; khi đó là nhánh tài sản cố định, không nên gộp tùy tiện vào expense |
| **U** | Unknown | Gán chi phí có thể được hoàn thiện ở bước sau theo cấu hình/quy trình |

Mã và ý nghĩa cần xác nhận tại **Customizing của hệ thống đang sử dụng**. **Category K/F/P là cách phân loại chứng từ mua**, không phải giá trị được ghi vào trường G/L account. Với hàng mua để nhập tồn kho thông thường, PO có thể không cần account assignment tới cost center/order/WBS tại thời điểm mua; chi phí có thể phát sinh sau, khi xuất vật tư từ tồn cho đối tượng sử dụng.

## 3. Hai con đường tạo phát sinh chi phí

### 3.1. Mua trực tiếp cho đối tượng chi phí

Ví dụ phòng vận hành mua dịch vụ bảo dưỡng dùng ngay cho cost center; một đơn hàng mua có category **K**, mã cost center và tài khoản chi phí liên quan. Khi chứng từ nghiệp vụ được ghi nhận theo quy trình, giá trị được phản ánh trên đối tượng đó.

```mermaid
flowchart LR
    PR["Purchase requisition / account assignment"] --> PO["Purchase order: K/F/P, G/L, object"]
    PO --> GR["Goods receipt hoặc service entry/acceptance"]
    GR --> IR["Supplier invoice / invoice verification"]
    GR --> FI["FI / CO actual posting nếu cấu hình ghi tại GR"]
    IR --> FI
    FI --> R["Báo cáo line items theo cost object"]
    R --> S["Settlement hoặc capitalization nếu áp dụng"]
```

**PO thường tạo cam kết (commitment) khi cấu hình liên quan cho phép**, chưa mặc định là actual expense. Điểm sinh actual cost có thể là **valuated GR/accepted service entry**, hoặc **invoice receipt** nếu quy trình sử dụng non-valuated GR hay những điều kiện khác. Không tính PO, GR và invoice thành ba khoản chi phí riêng của cùng một dịch vụ.

Khi hạch toán invoice sau valuated GR, nhiều hệ thống dùng khoản **GR/IR clearing** để tránh ghi Nợ chi phí lần thứ hai. Chênh lệch số lượng/giá giữa GR và IR có thể phát sinh chi phí điều chỉnh, price difference hoặc posting khác; phải kiểm tra line items thay vì giả định số tiền CO luôn bằng PO ban đầu.

### 3.2. Nhập tồn kho rồi xuất sử dụng

Vật tư dùng chung có thể được mua và nhập kho trước, chưa gán chi phí cuối cùng cho bộ phận sử dụng:

```mermaid
flowchart LR
    A["PO tồn kho"] --> B["GR và inventory valuation"]
    B --> C["Tồn kho khả dụng"]
    C --> D{"Goods issue cho ai?"}
    D -->|"Cost center"| E["GI tới cost center"]
    D -->|"Order"| F["GI tới production/maintenance/order"]
    D -->|"Project"| G["GI cho dự án/WBS theo quy trình"]
    E --> H["FI/CO actual expense hoặc giá trị lên cost object"]
    F --> H
    G --> H
```

Các movement type SAP thường gặp để tham chiếu là **201** (goods issue cho cost center), **261** (goods issue cho order) và **221** (goods issue cho project). Việc được phép dùng chúng và cách định khoản còn phụ thuộc cấu hình, special stock, loại order, plant và cách doanh nghiệp thiết kế quy trình. **Đừng đổi category của PO tồn kho sang K chỉ để có báo cáo chi phí cost center** nếu nghiệp vụ đúng là mua nhập kho rồi mới cấp phát.

Đối với giao dịch xuất kho có định giá, số lượng và giá trị thường được xác định từ material document, material valuation và account determination. **Giá trị xuất** có thể khác đơn giá ghi trên PO do standard price, moving average, price differences và Material Ledger; cần đối chiếu giá tại ngày posting.

### 3.3. Ghi chi phí trực tiếp trong FI hoặc các phân hệ khác

Không phải khoản chi nào cũng có PO. Hóa đơn nhà cung cấp nhập trực tiếp, bút toán G/L, expense claim hoặc posting từ phân hệ khác có thể mang trường cost center/order/WBS ngay trên **dòng expense**. Khi này cần so sánh coding block trên FI với chứng từ nguồn và quy tắc validation/default assignment. Phân hệ PP/PM có thể ghi chi phí trước vào order rồi **settlement** về đối tượng nhận; PS có thể tập hợp chi phí trên WBS và đưa vào tài sản đang xây dựng (AuC) nếu là dự án đầu tư.

## 4. Dữ liệu chủ và cấu hình cần xác nhận trước khi thử

### 4.1. Đối tượng CO và PS có hợp lệ?

| Nhóm | Điểm kiểm tra | Hậu quả có thể xảy ra nếu sai |
| --- | --- | --- |
| **Company code / controlling area** | Thuộc đúng tổ chức, quan hệ được duy trì, kỳ posting phù hợp | Không ghi được CO hoặc chi phí vào tổ chức không mong đợi |
| **Cost center master** | Hiệu lực theo thời gian, controlling area, khóa actual posting, quản lý chịu trách nhiệm | Lỗi gán cost center không hợp lệ/đã hết hiệu lực |
| **Order master** | Order type, company code, trạng thái, actual posting permitted, real hay statistical | Chi phí bị từ chối, được ghi thống kê hoặc đi sai object |
| **WBS master** | Project profile, WBS account assignment, trạng thái cho phép actual cost, organizational data | Không gán được WBS hoặc không thể hạch toán vào WBS |
| **G/L / cost element** | Đúng tài khoản theo loại chi phí; cho phép input CO assignment; cost element category phù hợp | Đã có FI nhưng thiếu/khác đối tượng CO hoặc lỗi validation |
| **Posting/approval controls** | Posting period, authorization, budget availability control theo đối tượng | Chứng từ bị chặn hoặc ghi sai kỳ |
| **Source master** | Supplier, material valuation, service master, purchasing data, thuế | Sai tài khoản tự xác định hoặc sai giá trị |

Trong **SAP S/4HANA**, cost element được tích hợp vào dữ liệu chủ **G/L account**; trường hợp chi phí thực tế có thể yêu cầu nhóm/tính chất primary costs phù hợp. Trong hệ thống ECC, primary cost element có thể được quản lý riêng. Không thể chỉ suy từ số hiệu tài khoản “6xxxxx” rằng hệ thống đã có cost element hợp lệ hoặc mọi posting đều bắt buộc có cùng loại CO object.

### 4.2. Cấu hình và cơ chế tự đề xuất đối tượng

- **Account assignment category** quyết định loại gán, trường bắt buộc, chi tiết cho phép nhiều account assignments và đường kiểm soát trong Purchasing.
- **G/L account determination** có thể dựa trên loại giao dịch, material valuation, movement và cấu hình MM/FI; tài khoản cũng có thể được nhập trực tiếp trong PO/FI tùy loại chứng từ.
- **Field status**, validation/substitution, screen control và quyền người dùng có thể buộc hoặc giới hạn các trường cost center/order/WBS.
- **Default account assignment**, chẳng hạn logic tương đương `OKB9` trong hệ thống có sử dụng, có thể tự gán cost center cho một tài khoản/đơn vị cụ thể. Đây là cơ chế cần kiểm tra, **không bảo đảm mỗi giao dịch sẽ dùng đúng default đó**.
- **Order settlement rule**, dự án đầu tư/AuC, điều kiện vốn hóa và thiết lập ngân sách quyết định cách xử lý về sau; chúng không thay thế việc kiểm tra posting ban đầu.

Một tài khoản có thể cho phép **real CO posting** vào một đối tượng chính và đồng thời mang trường khác để phân tích hoặc thống kê theo quy tắc SAP. **Order thống kê (statistical order)** và **order thật (real order)** có hành vi khác nhau. Không kết luận “đã ghi chi phí hai lần” chỉ vì trên một dòng journal hiển thị cả cost center và order; phải xác định đối tượng nào là **real receiver**, đối tượng nào chỉ là thông tin thống kê hoặc được suy ra.

## 5. Kiểm tra account assignment từ chứng từ mua hàng

### Bước 1 — Xác định khoản chi và chọn đối tượng phù hợp

Phỏng vấn chủ khoản chi: hoạt động phòng ban hay công việc riêng, chi phí thường xuyên hay dự án, có cần tập hợp/settlement hoặc vốn hóa không? Ghi rõ **G/L**, cost object được duyệt, người chịu trách nhiệm, budget/approval nếu có. Ví dụ:

- Thuê vệ sinh nhà xưởng thường gắn **cost center vận hành**.
- Thay ổ trục một máy theo lệnh bảo trì có thể gắn **maintenance/internal order**, để tổng hợp chi phí của công việc.
- Mua dịch vụ khảo sát cho dự án xây dựng có thể gắn **WBS** hoặc network của dự án, để theo dõi dự toán và chi phí.

### Bước 2 — Đọc PR và PO ở cấp *item*

Mở các chứng từ trong ứng dụng mua hàng tương ứng (ví dụ **ME53N/ME52N** đối với PR, **ME23N/ME22N** đối với PO khi hệ thống sử dụng SAP GUI):

1. Xác minh supplier, company code/plant, item, quantity, UoM, đơn giá, currency, tax code, item category và điều kiện hàng hóa/dịch vụ.
2. Vào phần **Account Assignment** của từng item: category `K`, `F`, `P` hoặc loại khác được duyệt.
3. Kiểm tra **G/L account**, **cost center/order/WBS** thực tế, và các trường bắt buộc khác theo cấu hình.
4. Nếu có **multiple account assignments**, kiểm tra tỷ lệ, quantity/amount split, rounding và cách phân bổ ở GR/IR theo tùy chọn đang dùng.
5. Kiểm tra lịch sử thay đổi và người phê duyệt nếu object bị sửa sau khi PR/PO tạo.

**Một PO có nhiều dòng** và mỗi dòng có thể có category/đích khác nhau. Bản ghi cấp header không đủ xác nhận account assignment. Những kỹ thuật kiểm tra dữ liệu phổ biến gồm quan hệ PO **EKKO/EKPO** với phân bổ account assignment **EKKN**; tuy nhiên việc xem qua ứng dụng và document flow là cơ sở nghiệp vụ ưu tiên. Không lấy một dòng EKKN rồi áp dụng cho toàn PO.

### Bước 3 — Đối chiếu GR/service entry hoặc goods issue

Đối với vật tư/dịch vụ mua trực tiếp, xem chứng từ nhận hàng hoặc **service entry sheet** được chấp nhận. Kiểm tra số lượng thực nhận, ngày posting, item tham chiếu PO và trường account assignment thực sự được ghi nhận. Với **non-valuated GR**, không tự kỳ vọng bút toán expense xuất hiện ngay khi nhận; cần theo tiếp invoice.

Đối với vật tư cấp phát từ kho, tìm **material document** GI theo order/cost center/WBS. Mã đối tượng ở goods movement có thể khác đối tượng trên PO nhập kho vì đích chịu chi phí được xác định **khi xuất vật tư**. Không lấy PO của đợt nhập hàng làm bằng chứng duy nhất cho việc tiêu dùng nội bộ.

### Bước 4 — Đối chiếu invoice và FI/CO actual

Kiểm tra invoice verification (ví dụ **MIRO** khi phù hợp) hoặc posting FI trực tiếp. Từ invoice/GR/GI tra **accounting document** (ví dụ FB03 hoặc ứng dụng journal phù hợp); đọc từng dòng expense/stock/GR-IR/tax/AP:

- G/L account đã dùng đúng chưa, với amount/currency, debit/credit và posting date?
- Chi phí actual đã phát sinh ở **GR/SES, IR hay GI**? Tránh cộng cùng khoản nhiều lần.
- Dòng nào mang cost center/order/WBS; số actual cost thuộc đối tượng nào?
- Có variance, tax không được khấu trừ, exchange difference hoặc phí phát sinh làm lệch số so với PO không?
- Có chứng từ reversal, subsequent debit/credit hoặc cancellation làm thay đổi giá trị ròng không?

Trong S/4HANA, có thể sử dụng ứng dụng **Display Line Items in General Ledger** và dữ liệu Universal Journal (**ACDOCA**) khi được cấp quyền; trong hệ thống ECC, có thể cần kết hợp tài liệu FI với báo cáo CO. Các trường kỹ thuật thường gặp để tra cứu gồm **KOSTL** (cost center), **AUFNR** (order) và định danh WBS (ví dụ **PS_PSP_PNR** ở dạng nội bộ trong nhiều cấu trúc). **WBS external ID** và số nội bộ có thể khác; phải giải mã trước khi so dữ liệu.

### Bước 5 — Xem chi phí ở đối tượng nhận

Đối chiếu với báo cáo **cost center actual line items** (ví dụ KSB1/ứng dụng tương ứng), **order actual line items** (ví dụ KOB1) và **project/WBS actual line items** (ví dụ CJI3 hoặc app PS phù hợp). Chỉ dẫn mã transaction là ví dụ thường gặp, không bảo đảm khả dụng trong mọi S/4HANA release.

Với order hoặc WBS, tiếp tục kiểm tra **settlement** và **budget/availability control** nếu được kích hoạt. **Actual cost trên order/WBS và khoản settlement sang receiver** là hai giai đoạn phân bổ của cùng chi phí; báo cáo tổng công ty không được cộng gộp hai giai đoạn thành chi phí mới.

## 6. So sánh cost center, order và WBS khi nhận chi phí

| Tiêu chí | Cost center | Order | WBS / dự án |
| --- | --- | --- | --- |
| Mục đích | Chi phí thường xuyên của bộ phận | Tập hợp theo công việc, chiến dịch, bảo trì/sản xuất | Tập hợp theo cấu trúc dự án và giai đoạn |
| Tham chiếu MM thường gặp | PO category **K**, GI tới cost center | PO category **F**, GI tới order | PO category **P**, GI cho WBS theo quy trình |
| Trường phân biệt trên chứng từ | Mã cost center | Mã order và order type | Project/WBS element, có thể network |
| Điểm kiểm tra hiệu lực | Ngày hiệu lực, khóa cost center | Trạng thái order và quyền actual posting | Trạng thái PS, indicator, organizational data |
| Theo dõi actual | Báo cáo line item theo cost center | Actual/plan trên order, settlement | Actual/commitment/budget trên WBS |
| Xử lý cuối kỳ | Phân bổ/phân phối theo quy trình CO | Settlement tới cost center, tài sản, WBS hoặc receiver khác nếu cấu hình | Settlement tới AuC/tài sản/CO receiver hoặc cách khác theo project profile |
| Kiểm soát ngân sách | Planning/controlling theo cơ chế doanh nghiệp | Budget/availability control nếu kích hoạt | Project budget/availability control nếu kích hoạt |

**WBS có thể thuộc dự án chi phí hoặc đầu tư.** Không phải mọi khoản ghi vào WBS đều là expense trên P&L ngay tại thời điểm đó: nếu quy trình dự án vốn hóa, kết quả cuối có thể là **asset under construction** hoặc tài sản cố định. Tương tự, một order sản xuất có thể tập hợp chi phí lên giá thành sản phẩm, khác với internal order chi phí hoạt động. Muốn kiểm chứng “chi phí thuộc dự án”, phải nói rõ **chi phí phát sinh tại WBS/order nào** và **cuối kỳ được kết chuyển tới đâu**.

## 7. Bài thực hành có số liệu: một PO, ba đích account assignment

### 7.1. Dữ liệu tình huống

Giả lập công ty **C100**, controlling area **A100**, plant **P100**, đồng tiền **VND**, mua dịch vụ theo PO `PO-4500770`. Giả định đơn giá trước thuế, thuế giá trị gia tăng **10% khấu trừ toàn bộ**, không có chênh lệch giá, phí ngoài hay ngoại tệ. Ba dòng đều đã được chấp thuận dịch vụ và ghi nhận actual cost đúng một lần; mọi đối tượng đều cho phép posting.

| PO item | Dịch vụ | Account assignment | Object và G/L giả lập | Số lượng × giá | Giá trị trước thuế |
| --- | --- | --- | --- | --- | ---: |
| **10** | Vệ sinh nhà xưởng | **K — Cost Center** | `CC-OPS-10`; G/L `GL-EXP-CLEAN` | 12 giờ × 400.000 | **4.800.000 VND** |
| **20** | Sửa chữa máy | **F — Order** | `IO-MAINT-25`; G/L `GL-EXP-REPAIR` | 5 giờ × 700.000 | **3.500.000 VND** |
| **30** | Khảo sát dự án | **P — WBS** | `PRJ-EXP-01-01`; G/L `GL-EXP-CONSULT` | 2 buổi × 1.100.000 | **2.200.000 VND** |
| **Tổng** | | | | | **10.500.000 VND** |

Các mã `GL-EXP-*` là **mã minh họa**, không phải tài khoản SAP chuẩn hay định dạng số bắt buộc. Chi phí ở WBS trong ví dụ giả định được ghi nhận là **chi phí dự án hoạt động**, không vốn hóa; nếu đây là dự án đầu tư, cần kiểm tra logic capitalization/settlement riêng.

### 7.2. Yêu cầu người học

1. Xác định category/đích cho từng item; không nhầm category **F** với G/L và không nhầm mã WBS với project definition.
2. Tính số actual cost cần nhìn thấy trên cost center, order và WBS trước các bước phân bổ/settlement.
3. Tính tổng tiền phải trả nhà cung cấp, thuế đầu vào giả định và giá trị chi phí trước thuế.
4. Mô tả các chứng từ dùng để chứng minh từng khoản đã ghi nhận actual, thay vì chỉ có PO.
5. Xử lý tình huống item 20 bị ghi nhầm vào `CC-OPS-10` nhưng order `IO-MAINT-25` không có actual.

### 7.3. Tự đối chiếu kết quả

Theo giả định chi phí đã được ghi nhận đúng:

| Đối tượng | Actual cost dự kiến | Điểm kiểm chứng |
| --- | ---: | --- |
| `CC-OPS-10` | **4.800.000 VND** | G/L chi phí vệ sinh, FI/CO line item có cost center |
| `IO-MAINT-25` | **3.500.000 VND** | G/L sửa chữa, actual order line item; trạng thái order hợp lệ |
| `PRJ-EXP-01-01` | **2.200.000 VND** | G/L khảo sát, actual project/WBS line item |
| **Tổng actual trước thuế** | **10.500.000 VND** | Cộng đúng ba khoản phát sinh nguồn, không cộng lại settlement |

Thuế đầu vào minh họa = `10.500.000 × 10% = 1.050.000 VND`; khoản phải trả nhà cung cấp = **11.550.000 VND**. Trong giả định VAT được khấu trừ toàn bộ, **actual expense ở ba đối tượng vẫn là 10.500.000 VND**, không tự cộng thêm 1.050.000 VND thuế vào CO. Nếu có thuế không khấu trừ, cần kiểm tra cách đưa khoản đó vào expense/asset theo cấu hình.

**Sơ đồ bút toán tổng quát để đối chiếu bản chất**, không cố định thời điểm:

| Bên | Nhóm tài khoản | Số tiền theo ví dụ |
| --- | --- | ---: |
| Nợ | Chi phí thực tế ở 3 dòng/đích được nêu | **10.500.000 VND** |
| Nợ | VAT đầu vào được khấu trừ (giả định) | **1.050.000 VND** |
| Có | Nhà cung cấp / FI-AP | **11.550.000 VND** |

Nếu **valuated service entry/GR** đã ghi Nợ expense và Có **GR/IR**, invoice có thể ghi Nợ GR/IR + VAT và Có AP; bảng trên chỉ thể hiện **tác động ròng khi hoàn tất chuỗi**, không yêu cầu toàn bộ phải nằm trong cùng một FI document. Đọc posting thực tế để kiểm tra khi nào actual cost được tạo.

**Sai lệch ở item 20:** PO/SES ghi `IO-MAINT-25` nhưng actual order = **0** và cost center tăng thêm **3.500.000 VND**. Trước khi sửa, đọc invoice, FI/CO document, coding block, account assignment trên PO tại thời điểm post, quy tắc default/substitution và việc order là real hay statistical. Nếu xác minh là hạch toán nhầm, lập chứng từ sửa/đảo hoặc repost theo quy trình được phê duyệt; không chỉ sửa tên order trên báo cáo. Nếu order là statistical theo thiết kế, cost center có thể là **real receiver** còn order chỉ nhận thông tin thống kê; trường hợp này cần đối chiếu **mục đích thiết kế** trước khi gọi là lỗi.

## 8. Ví dụ bổ sung: phân bổ nhiều đối tượng trên một item

Đây là **tình huống độc lập** với PO ở mục 7, không cộng tổng vào ví dụ trước.

Một PO item mua dịch vụ **10.000.000 VND** trước thuế được cho phép **multiple account assignments** theo tỷ lệ: **60%** cho `CC-A`, **40%** cho `CC-B`. Giả định hệ thống đang phân bổ ở cơ sở số tiền, không có rounding đáng kể, mọi lượng dịch vụ đã hoàn tất và không có khác biệt tại invoice.

| Đích | Tỷ lệ | Số tiền cần đối chiếu |
| --- | ---: | ---: |
| `CC-A` | 60% | **6.000.000 VND** |
| `CC-B` | 40% | **4.000.000 VND** |
| **Tổng** | **100%** | **10.000.000 VND** |

Kiểm tra **tổng tỷ lệ phải hợp lệ**, cách phân bổ theo **quantity hoặc percentage** của quy trình, kết quả phân bổ ở GR/IR và chênh lệch làm tròn khi có số lẻ. Nếu một item hiển thị hai dòng EKKN, **không lấy nguyên tổng 10.000.000 VND nhân vào từng cost center**. Khi chứng từ thực tế khác giá trị PO, xác minh hệ thống phân bổ **giá trị đã ghi** như thế nào, không mặc định luôn bằng kế hoạch.

## 9. Những nguyên nhân thường khiến account assignment sai

| Dấu hiệu | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| PO category K nhưng thiếu cost center | Trường bắt buộc chưa điền, field control khác cấu hình, dữ liệu bị nhập sai | Mở account assignment item; kiểm tra validation và lỗi khi lưu |
| PO category F nhưng posting không vào order kỳ vọng | Sai order, trạng thái khóa, order statistical, substitution/default, hoặc chọn order type khác | Đọc order master, trạng thái, journal/coding block và actual line items |
| WBS không nhận chi phí dù PO category P | WBS không được phép account assignment, WBS bị khóa/chưa release, wrong organization | Kiểm tra WBS master/status/indicator, PO và FI/CO actual |
| Có FI expense nhưng không thấy trên báo cáo CO | G/L/cost element không phù hợp, báo cáo lọc sai kỳ, object là statistical/receiver khác, dữ liệu chưa cập nhật | Kiểm tra journal line item, cost object, posting period, cost element |
| Chi phí hiển thị ở cost center lạ | Default account assignment, validation/substitution, nhập tay, mapping sai từ app nguồn | So coding block trên chứng từ nguồn và FI cùng logic tự gán |
| Order có actual rồi cost center cũng có khoản settlement tương ứng | Settlement chuyển chi phí; báo cáo cộng cả sender và receiver | Phân biệt original actual và settlement line, không cộng trùng |
| PO có commitment nhưng actual = 0 | Chưa GR/SES/IR theo điểm phát sinh actual của quy trình | Kiểm tra PO history, chứng từ nhận, invoice và quy tắc valuated GR |
| Actual tại invoice khác PO | Giá/quantity variance, thuế không khấu trừ, ngoại tệ, subsequent debit/credit | So PO/GR/IR, FI journal và chứng từ điều chỉnh |
| G/L đúng nhưng order/WBS sai | Sai coding block từ đầu, default/substitution, order được đổi khi ghi hóa đơn | So change history PO, invoice, FI/CO và object master |
| Goods issue cost center không khớp số tiền mua vật tư | Giá tồn kho tại GI khác giá PO, valuation class hoặc Material Ledger | So material document, FI amount, material price và ngày GI |
| Bị chặn ở bước posting WBS/order | Budget AVC được bật, trạng thái đối tượng không cho actual, thiếu quyền, posting period đóng | Đọc error message, trạng thái, budget và organizational settings |
| Thay account assignment trên PO nhưng chi phí cũ vẫn ở object trước | Posting lịch sử đã hoàn tất, PO sửa không tự đảo FI/CO | Truy posting ban đầu; xử lý correction/reversal riêng theo thẩm quyền |

### 9.1. Phân biệt lỗi thực với kết quả đúng theo thiết kế

Một kết quả khác kỳ vọng có thể **hợp lệ**, ví dụ:

- **Non-valuated GR:** GR có chứng từ nhưng actual expense đợi tới invoice.
- **Real versus statistical order:** cost center là real receiver, order chỉ thể hiện thống kê.
- **Project capitalization:** actual tập hợp trên WBS rồi settlement sang AuC; đây là quá trình vốn hóa, không phải expense trực tiếp trên P&L.
- **Inventory procurement:** PO nhập kho chưa ghi chi phí cost center; expense xuất hiện khi GI cho bộ phận dùng.
- **FI tax:** thuế đầu vào được khấu trừ không phải actual expense trên CO object trong giả định thông thường.
- **Budget/commitment:** số đã cam kết và số actual là hai chỉ tiêu khác nhau.

Cần ghi **expected behavior theo thiết kế**, rồi đối chiếu từng chứng từ; không sửa cấu hình chỉ để làm một báo cáo tình cờ khớp số.

## 10. Bộ kiểm thử chức năng UAT

| Ca | Điều kiện/đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| **T01 — PO K hợp lệ** | Dịch vụ gắn cost center đang hiệu lực | PO lưu được, actual vào cost center khi đến bước posting thích hợp |
| **T02 — Cost center hết hiệu lực** | Dùng cost center ngoài thời gian hiệu lực | Hệ thống cảnh báo/chặn theo validation; không lặng lẽ ghi sai |
| **T03 — PO F real order** | Order cho phép actual, category F | Actual đi vào order theo chứng từ và báo cáo CO |
| **T04 — Order thống kê** | Có statistical order và real receiver theo thiết kế | Không cộng thống kê thành actual thứ hai |
| **T05 — Order bị khóa** | Order không cho phép posting | Posting bị kiểm soát hoặc lỗi được phát hiện |
| **T06 — PO P WBS** | WBS account assignable và trạng thái phù hợp | Actual tập hợp đúng WBS, có FI/PS line items |
| **T07 — WBS không hợp lệ** | WBS chưa cho phép actual hoặc sai controlling area | Chặn/cảnh báo đúng, không chuyển âm thầm sang WBS khác |
| **T08 — Multiple account assignments** | Một item phân bổ 60/40 tới hai cost centers | Tổng tỷ lệ = 100%, tổng actual không vượt/thiếu số đã post vì join |
| **T09 — Inventory rồi GI** | PO mua tồn, GI 201 tới cost center | PO/GR định giá tồn; expense phát sinh theo GI đúng đích |
| **T10 — GI order** | GI 261 cho lệnh hợp lệ | Lượng, giá trị và order CO actual khớp |
| **T11 — Valuated GR** | PO expense đã ghi nhận tại GR/SES | Invoice đối trừ GR/IR theo quy trình; không nhân đôi actual |
| **T12 — Non-valuated GR** | GR không định giá, invoice sau đó | Không ép actual tại GR; kiểm tra posting tại IR |
| **T13 — Invoice direct FI** | G/L expense với coding block cost center/order/WBS | Journal thể hiện đúng expense, object và kỳ |
| **T14 — Default account assignment** | Chứng từ thiếu object và hệ thống có default phù hợp | Object được tự gán theo quy tắc đã thiết kế; audit được nguyên nhân |
| **T15 — Variance/thuế/ngoại tệ** | PO khác giá trị invoice | Giải thích chênh lệch actual, GR/IR, tax, exchange difference |
| **T16 — Order/WBS settlement** | Actual được settlement sang receiver | Không coi receiver posting là chi phí mới; báo cáo net hợp lệ |
| **T17 — Credit/reversal** | Invoice credit memo hoặc FI document bị đảo | Chi phí ròng theo original/reversal đúng; audit trail đầy đủ |
| **T18 — Khác kỳ** | GR cuối tháng, invoice đầu tháng sau | Phân biệt commitment/GR-IR/expense theo posting period |
| **T19 — PO nhiều item K/F/P** | Ba item như ví dụ mục 7 | Mỗi item đúng đối tượng, tổng actual trước thuế 10.500.000 VND |
| **T20 — Project investment** | WBS dự án đầu tư có AuC/settlement | Phát sinh vào WBS và vốn hóa theo cấu hình, không nhầm expense hoạt động |

**Biên bản UAT tối thiểu** ghi: company code, controlling area, plant, fiscal period, PO/PR và item, category K/F/P, G/L account, cost center/order/WBS, số lượng, tiền tệ, GR/SES/GI, invoice, accounting document, CO actual, trạng thái đối tượng, expected/actual result và bằng chứng màn hình. Khi test có khác biệt, cần phân loại **sai chứng từ nguồn**, **sai dữ liệu chủ/cấu hình**, **khác biệt thời điểm hạch toán** hay **sai cách đọc báo cáo**.

## 11. Quy trình xử lý sai lệch và checklist nghiệm thu

Khi số liệu vào sai cost object, thực hiện theo thứ tự:

1. **Định danh khoản chi:** company code, G/L, posting period, amount/currency, chứng từ nguồn và số dòng.
2. **Kiểm tra assignment ban đầu:** category, object đã được duyệt, PO item/coding block, change history, quy tắc tự gán.
3. **Kiểm tra actual:** điểm posting thực tế, FI/CO document, receiver thật, statistical fields, reversal/settlement.
4. **Xác định nguyên nhân:** sai master, trạng thái, default/substitution, sai dữ liệu nhập, sai mapping tích hợp hoặc cách tổng hợp báo cáo.
5. **Đề xuất khắc phục theo quyền hạn:** sửa master/cấu hình cho giao dịch tương lai, hoặc reversal, reposting, manual cost allocation và settlement correction cho chứng từ đã hạch toán nếu được phê duyệt. Giữ đường dẫn chứng từ gốc và chứng từ điều chỉnh.
6. **Kiểm tra lại:** chi phí ròng tại object đúng, object sai không còn actual không phù hợp, G/L/company code/period và báo cáo FI-CO-PS cân đối; không phát sinh ghi trùng.

Checklist dùng để chốt bài:

- [ ] G/L expense/asset và CO cost object được xác định **riêng**, đúng mục đích nghiệp vụ.
- [ ] Cost center/order/WBS hợp lệ theo organizational data, hiệu lực và trạng thái tại ngày posting.
- [ ] PR/PO account assignment category được kiểm tra theo **item**; nhiều assignments có tổng phân bổ hợp lệ.
- [ ] Với vật tư nhập kho, điểm phát sinh expense được kiểm chứng ở GI hoặc nghiệp vụ tương ứng.
- [ ] Với dịch vụ/expense PO, phân biệt **commitment** với **actual tại GR/SES hoặc IR**.
- [ ] FI journal và CO/PS actual line items có đúng G/L, object, số tiền, tiền tệ, kỳ và reference.
- [ ] Phân biệt **real order**, **statistical order**, profit center, settlement và project capitalization.
- [ ] Thuế, price variance, tỷ giá, reversal và khác kỳ được giải thích.
- [ ] Chứng từ chỉnh sửa có phê duyệt, giữ audit trail và không làm tăng tổng expense vì đếm lặp.

**Điểm cốt lõi:** account assignment đúng nghĩa là **chi phí có tài khoản FI phù hợp, được ghi vào đối tượng CO/PS đúng ngay tại nghiệp vụ thực sự phát sinh, và có thể truy từ chứng từ nguồn đến báo cáo actual**. Cost center thể hiện đơn vị chịu chi phí thường xuyên; order tập hợp chi phí công việc; WBS tập hợp chi phí dự án. Mọi kết luận phải dựa trên **dòng chứng từ và đường hạch toán thực tế**, đặc biệt khi có GI từ kho, non-valuated GR, statistical posting, settlement hoặc vốn hóa.
