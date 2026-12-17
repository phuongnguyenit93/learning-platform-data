# Kiểm thử giá có thuế, chưa thuế và các trường hợp điều chỉnh

## 1. Bối cảnh nghiệp vụ và mục tiêu học tập

Một khách hàng đặt hàng với giá niêm yết “**1.100.000 VND đã gồm thuế**”; nhân viên bán hàng lại nhập **1.100.000 VND** như giá chưa thuế, khiến hóa đơn có tổng tiền cao hơn kỳ vọng. Ở chiều mua hàng, nhà cung cấp gửi hóa đơn **11.000.000 VND gồm thuế**, nhưng nhân viên hạch toán nhầm toàn bộ số đó làm giá trị vật tư. Những vấn đề tương tự xuất hiện khi có **giảm giá, trả hàng, credit memo/debit memo, đổi thuế suất, làm tròn, chênh tỷ giá** hoặc khi đơn hàng và hóa đơn dùng chính sách giá khác nhau.

Bài học thuộc chương **Thuế và ngoại tệ** của **SAP_FUNCTIONAL**. Vai trò SAP Functional là cấu hình và kiểm chứng quy trình nghiệp vụ trên SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đồng thời đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Bài này tập trung vào **thiết kế và kiểm thử giá có thuế/giá chưa thuế cùng các điều chỉnh**, kết nối **SD (bán hàng), MM (mua hàng), FI (kế toán thuế)** và lưu ý ảnh hưởng ngoại tệ.

Sau bài, người học có thể:

1. Phân biệt **giá chưa thuế (net of tax)**, **tiền thuế**, **giá có thuế (tax-inclusive/gross payable)** và các subtotal trong SAP.
2. Xác định vị trí cấu hình **pricing procedure, condition type, tax procedure, tax code, tax determination** và tác động đến kết quả.
3. Thiết kế ca kiểm thử **gross → net** và **net → gross**, kể cả chiết khấu, phụ phí, nhiều thuế suất, hàng trả lại và điều chỉnh sau hóa đơn.
4. Đối chiếu giá trị **sales order → billing → FI** và **PO → supplier invoice → FI**, không lẫn trạng thái chứng từ với nghiệp vụ hạch toán.
5. Phát hiện sai lệch do **ngày tính thuế, rounding, currency/exchange rate, copy control** và lập bằng chứng đủ để tái hiện.

**Phạm vi áp dụng:** khái niệm SAP ERP/ECC và SAP S/4HANA. Tên giao dịch/app, điều kiện giá chuẩn, cách xác định thuế, tính tiền và posting phụ thuộc **quốc gia, phiên bản, pricing/tax procedure, hệ thống thuế nội bộ hay external tax engine**. Các ví dụ dùng **thuế giả định 10% hoặc 7%** chỉ để tính toán, **không khẳng định thuế suất pháp định hiện hành tại Việt Nam hay bất kỳ quốc gia nào**. Không dùng các giá trị ví dụ để thay tax code thực tế.

## 2. Làm rõ thuật ngữ trước khi cấu hình

### 2.1. Công thức cơ bản

Khi chỉ có **một thuế suất phần trăm**, không có khoản điều chỉnh đặc biệt, cùng cơ sở thuế và chưa xét làm tròn:

~~~text
Ký hiệu:
N = giá trị chưa thuế, đã tính các khoản điều chỉnh ảnh hưởng cơ sở thuế
r = thuế suất dạng thập phân (10% = 0,10)
T = số tiền thuế
G = tổng phải trả đã gồm thuế

Từ giá CHƯA thuế:
    T = N × r
    G = N + T = N × (1 + r)

Từ giá ĐÃ gồm thuế:
    N = G / (1 + r)
    T = G - N = G × r / (1 + r)
~~~

Ví dụ với **r = 10%** (giả định):

| Bài toán | Giá chưa thuế N | Thuế T | Tổng có thuế G |
|---|---:|---:|---:|
| Nhập N = **1.000.000 VND**, cộng thuế | 1.000.000 | 100.000 | **1.100.000** |
| Nhập G = **1.100.000 VND** đã gồm thuế, tách thuế | **1.000.000** | **100.000** | 1.100.000 |
| Nhập G = **1.210.000 VND** đã gồm thuế, tách thuế | **1.100.000** | **110.000** | 1.210.000 |

**Sai lầm phổ biến:** với giá có thuế 1.100.000 VND, lấy 10% × 1.100.000 = 110.000 VND rồi trừ ra. Khi đó thuế bị tính trên **giá đã bao gồm thuế**, không phải trên cơ sở chưa thuế. Công thức đúng trong ví dụ là **1.100.000 × 10/110 = 100.000 VND**.

### 2.2. “Gross price” trong SAP không luôn là “giá có VAT”

Từ **gross** có nhiều nghĩa tùy màn hình:

| Vị trí | Cách hiểu có thể gặp | Quy tắc khi kiểm thử |
|---|---|---|
| **Báo giá thương mại** | Giá công bố trước khi trừ chiết khấu, **có thể chưa bao gồm thuế** | Hỏi rõ hợp đồng/đơn giá đã gồm VAT hay chưa. |
| **SD pricing conditions** | Base price và một số khoản discount/surcharge; subtotal “gross/net” theo pricing procedure | Kiểm **condition type**, **calculation base**, điều kiện nào cộng thuế, điều kiện nào thống kê. |
| **SD billing** | Giá trị hàng trước thuế, thuế đầu ra và **tổng phải thu** | Không đồng nhất trực tiếp trường *net value* với tổng tiền phải thu. |
| **MM purchase order** | Gross price condition có thể là giá ban đầu **trước chiết khấu**, chưa gồm VAT | Kiểm item conditions và tax code; không suy “gross” trên PO chính là tiền nhà cung cấp phải thu. |
| **Supplier invoice / MIRO** | Header invoice amount thường là **tổng hóa đơn**, bao gồm thuế theo chứng từ nhà cung cấp | So tổng header với tổng item net + tax + chi phí liên quan theo cấu hình. |
| **FI journal entry** | Cơ sở tính thuế, tax item, customer/vendor open item | Đối chiếu tổng debit/credit theo chứng từ; xem rõ tax code và account. |

Vì thế, trước khi ghi bug “SAP lấy gross sai”, phải ghi tên **trường đang xem** và định nghĩa mà pricing procedure/tax procedure của hệ thống gán cho nó.

### 2.3. Không phải mọi khoản tăng/giảm tiền đều thay đổi cơ sở thuế

| Khoản mục | Câu hỏi cần xác định |
|---|---|
| Giảm giá thương mại trước lập hóa đơn | Giảm **tax base** hay chỉ chiết khấu thông tin? Condition được tính **trước** hay **sau** tax? |
| Cước vận chuyển/phí đóng gói | Phí này **chịu thuế cùng hàng, thuế khác, không chịu thuế** hay là khoản được xử lý riêng theo luật? |
| Chiết khấu thanh toán (*cash discount*) | Cơ sở thuế có được điều chỉnh theo cash discount tại thời điểm hóa đơn/thanh toán theo quốc gia và tax procedure không? |
| Trả hàng/giảm giá sau billing | Là điều chỉnh giảm **doanh thu/cơ sở thuế** hay bồi thường/chiết khấu không làm giảm thuế phải nộp? |
| Lệ phí, phụ thu hoặc nhiều thành phần thuế | Có cùng tax base, thuế tính trên thuế khác, hay mức cố định theo đơn vị? |
| Thuế khấu trừ tại nguồn (*withholding tax*) | Là thuế khấu trừ khi thanh toán/hạch toán theo cấu hình, **không thay thế** VAT/sales tax trong công thức trên. |

Chỉ dùng các công thức đơn giản khi đã xác định rõ **tax base và thuế suất**. Với nhiều thành phần thuế, tax jurisdiction, giá trị miễn giảm hoặc cách làm tròn khác, kết quả phải được kiểm theo **tax calculation procedure** thực tế.

## 3. Các lớp SAP quyết định giá và thuế

### 3.1. Chuỗi xác định giá ở bán hàng (SD)

~~~mermaid
flowchart TD
    A["Sales order / billing item: material, customer, quantity, sales area"] --> B["Pricing procedure + condition records"]
    B --> C["Base price, discounts, surcharges, freight"]
    C --> D["Tax condition + tax determination theo dữ liệu và cấu hình"]
    D --> E["Net / tax base / tax amount / total payable"]
    E --> F["Billing document"]
    F --> G["Accounting interface: AR, revenue, output tax"]
    G --> H["FI journal entry và đối chiếu hóa đơn"]
~~~

Trong SD, **pricing procedure** tổ chức thứ tự và quy tắc tính **condition types**, ví dụ:

- **PR00** thường là một loại giá cơ sở chuẩn trong nhiều thiết lập SD; tên và loại condition có thể khác.
- Các điều kiện **discount/surcharge** có thể là condition chuẩn hoặc **Z\*** do doanh nghiệp định nghĩa.
- **MWST** thường là condition thuế đầu ra trong các mẫu cấu hình SD phổ biến. Không giả định mọi quốc gia/khách hàng đều dùng MWST với cùng cách tính.
- **Statistical condition** có thể hiển thị để phân tích nhưng không cộng trực tiếp vào một subtotal nhất định.
- **Pricing date, condition record validity, access sequence, requirement, condition base value, calculation type, account key** ảnh hưởng tỷ lệ, cơ sở và kết quả.

Ví dụ **pricing procedure giả định** của một dòng hàng:

| Thứ tự | Condition (minh họa) | Calculation base | Thành tiền (VND) | Vai trò |
|---|---|---:|---:|---|
| 10 | PR00 – Giá cơ sở | 4 EA × 250.000 | +1.000.000 | Giá ban đầu chưa VAT. |
| 20 | ZDIS – Chiết khấu thương mại 10% | 1.000.000 | −100.000 | Giảm giá chịu thuế. |
| 30 | Subtotal net/tax base | 1.000.000 − 100.000 | **900.000** | Cơ sở tính VAT của ví dụ. |
| 40 | MWST – Thuế giả định 10% | 900.000 | +90.000 | Thuế đầu ra. |
| 50 | Tổng hóa đơn có thuế | 900.000 + 90.000 | **990.000** | Khách phải trả. |

Đây là **thứ tự tính minh họa**, không phải định nghĩa mặc định của một pricing procedure SAP cụ thể. Người kiểm thử cần mở **Conditions → Analysis/Details**, xác định điều kiện thực nào đã được hệ thống chọn và vì sao.

**Bán giá gồm VAT** không có một “nút bật chung” áp cho toàn bộ SD: tùy thiết kế, hệ thống có thể lưu giá điều kiện **chưa thuế**, hoặc nhận **giá thương mại đã thuế** rồi xử lý **back calculation/alternative formula** để tách cơ sở và thuế. Nếu nhập giá gồm thuế vào condition đang được hiểu là **giá chưa thuế**, SAP có thể hợp lệ theo cấu hình nhưng kết quả **thuế bị cộng thêm một lần**. Cần kiểm yêu cầu nghiệp vụ trước khi thay quy trình tính.

### 3.2. Tầng xác định thuế của SD

Tùy mô hình triển khai và quốc gia, thuế trong bán hàng có thể dựa vào **departure/destination country, customer tax classification, material tax classification, ship-to/plant, jurisdiction, tax determination condition** hoặc dịch vụ thuế ngoài.

**Các câu hỏi cốt lõi:**

1. Khi đổi khách hàng, ship-to hoặc quốc gia, **tax code/tax rate** có thay đổi đúng không?
2. Khi đổi **material tax classification** hay bán hàng miễn thuế, điều kiện thuế có được thay bằng nhánh đúng không?
3. Có cùng vật tư nhưng nhiều loại dòng chịu thuế/không chịu thuế không?
4. Billing có sao chép đúng **pricing/tax determination** từ sales order/delivery hay tính lại theo quy tắc **copy control/pricing type**?
5. Tax rate thay đổi theo thời điểm: hệ thống lấy **tax date, date of services rendered, billing date hay ngày khác** theo thiết kế nào?

Không nên gán một mức thuế cố định vào bài test mà bỏ qua **tax date**. Một credit memo lập hôm nay có thể điều chỉnh hóa đơn của kỳ trước; xử lý thuế có thể cần bám thời điểm giao dịch gốc theo quy định và logic SAP.

### 3.3. Tầng thuế của FI

**Tax code** là khóa nghiệp vụ điều khiển cách SAP tính và hạch toán thuế tại tài liệu FI hoặc tích hợp từ SD/MM. Trong hệ thống SAP GUI, có thể dùng **FTXP** để xem tax code/tax rates theo **country và tax procedure** nếu được cấp quyền. Khi triển khai:

- **Tax calculation procedure** xác định **tax condition types**, loại tính thuế (bao gồm trong cơ sở/được cộng ngoài), thứ tự, tax base và account key.
- **Input tax** thường gắn nghiệp vụ mua hàng; **output tax** gắn nghiệp vụ bán hàng. Ví dụ account keys thường gặp **VST** và **MWS** trong một số tax procedure.
- **Tax account determination** xác định G/L tax accounts; trong SAP ERP/S/4HANA có thể xem cấu hình gắn account key với tài khoản, thường qua **OB40** hoặc hoạt động SPRO tương ứng.
- **Deductible vs non-deductible input tax** có thể làm cùng hóa đơn có tổng phải trả bằng nhau nhưng **phân bổ hạch toán khác**: phần thuế không được khấu trừ có thể vào giá trị vật tư/chi phí theo thiết lập.
- Hệ thống có thể cho **Calculate Tax** hoặc nhập tax amount thủ công với kiểm tra/tolerance, nhưng việc SAP cho post không tự chứng minh hóa đơn tuân thủ pháp luật.

**Không dùng giao dịch thay đổi cấu hình tax code trên hệ thống vận hành chỉ để “đạt” một ca test.** Thuế suất và tình trạng chịu thuế phải đến từ quyết định nghiệp vụ, pháp lý và cấu hình đã phê duyệt.

### 3.4. Tầng giá và hóa đơn mua hàng (MM)

Ở **PO**, đơn giá và các khoản điều chỉnh được xác định qua **purchase calculation schema** (ví dụ điều kiện giá mua thường gặp **PB00**, discounts, freight). **Tax code của PO item** có thể được đề xuất cho **invoice verification**, nhưng cần kiểm tra lại số thuế trên hóa đơn nhận từ nhà cung cấp.

Ở **Logistics Invoice Verification**:

1. Chọn PO/GR hoặc tài liệu liên quan để SAP đề xuất **invoice items**.
2. Nhập **header invoice amount** (thường là tổng phải trả nhà cung cấp), **tax code, tax amount** hoặc bật **Calculate Tax** theo thiết kế.
3. Kiểm **balance** giữa tổng header, các item và thuế/chi phí trước khi post.
4. Sau khi post, có **invoice document** và các **FI postings** liên quan; PO history cập nhật invoice receipt.

**Không gán thẳng tổng invoice có thuế vào net value của PO.** Cũng không mặc nhiên coi toàn bộ VAT đầu vào là giá trị tồn kho nếu đây là **thuế được khấu trừ**.

~~~mermaid
flowchart LR
    A["Purchase order: net conditions + tax code"] --> B["Goods receipt / GR-IR nếu có"]
    B --> C["Supplier invoice: header total + item net + tax"]
    C --> D["MIRO / Create Supplier Invoice: Calculate Tax + Balance"]
    D --> E["MM invoice document + FI journal entry"]
    E --> F["Vendor payable, GR/IR, input tax hoặc phân bổ không khấu trừ"]
~~~

## 4. Bộ dữ liệu và quy tắc kiểm thử

Để mọi phép tính có thể đối chiếu, dùng một bộ giả định **chỉ cho mục đích học tập**:

| Thuộc tính | Giá trị giả định |
|---|---|
| Hệ thống | SAP S/4HANA ở môi trường **QA**; quy trình SD billing và MM invoice verification tiêu chuẩn đã cấu hình. |
| Company code / plant | **VN01 / VN01** (mã giả định); currency chính **VND**. |
| Sales tax code | **A10** – giả sử output VAT **10%**, đã cấu hình tính thuế trên net sau discount chịu thuế. |
| Purchase tax code | **V10** – giả sử input VAT **10%**, được khấu trừ 100% trong các ca nêu rõ. |
| Thuế suất khác trong kiểm thử | **0%**, **7%** chỉ dùng khi bài chỉ rõ; không đại diện mức thuế pháp định. |
| Làm tròn | Ví dụ VND làm tròn đến đồng; USD đến **0,01 USD**, theo giả định phép tính ở từng ca. |
| Dữ liệu chứng từ | Các mã **SO-.../PO-.../INV-...** là mã mô phỏng, không phải số thực của hệ thống. |
| Giới hạn | Chưa xét withholding tax, environmental levy, compound tax, retention hoặc thuế nhiều jurisdiction trừ nơi bài ghi rõ. |

**Điều cần nhất quán:** mỗi ca là một **tình huống riêng**, không cộng chung doanh thu, VAT hay PO của các ca độc lập. Khi sửa một điều kiện, giữ nguyên các dữ liệu khác và ghi **trước/sau** để biết biến nào gây khác biệt.

### 4.1. Checklist đầu vào

| Nhóm | Trường cần ghi |
|---|---|
| Nghiệp vụ | SD order/billing hay MM PO/invoice hay FI journal; loại chứng từ, company code, plant, sales area, purchasing org. |
| Vật tư/đối tác | Material, customer/vendor, tax classification, ship-to/bill-to, địa điểm cung ứng, trạng thái miễn thuế. |
| Giá | Price condition, unit price, quantity, UoM, loại discount/surcharge, freight, pricing date và currency. |
| Thuế | Tax code, country/procedure, tax rate, tax base, condition sequence, tax date và phương pháp làm tròn. |
| Hóa đơn | Item net, item tax, invoice gross, reference document, payment terms và trạng thái accounting. |
| Ngoại tệ (nếu có) | Document currency, company code currency, exchange rate type/date, rate và decimal places. |
| Điều chỉnh | Original invoice, quantity/value đang điều chỉnh, loại credit/debit/return/cancellation, pricing/tax redetermination. |

## 5. Ca A – Giá chưa thuế, giảm giá trước thuế và thuế đầu ra

**Tình huống SD độc lập:** khách mua vật tư **FG-A**, số lượng **4 EA**, giá chưa thuế **250.000 VND/EA**. Chiết khấu thương mại **10%** làm giảm tax base. VAT giả định **10%**. Không có freight hoặc phụ thu.

~~~text
Giá gốc                = 4 EA × 250.000 = 1.000.000 VND
Giảm giá trước thuế    = 1.000.000 × 10% =   100.000 VND
Net và tax base        = 1.000.000 - 100.000 = 900.000 VND
Output tax             = 900.000 × 10% = 90.000 VND
Gross invoice          = 900.000 + 90.000 = 990.000 VND
~~~

### 5.1. Kỳ vọng trên chứng từ và bút toán

| Bước | Cần kiểm tra | Kỳ vọng |
|---|---|---|
| **Sales order** | Item conditions: base price, discount 10%, tax condition | Tax base **900.000 VND**, VAT **90.000 VND**, tổng phải trả **990.000 VND**. |
| **Outbound delivery/PGI** | Quantity 4 EA, GI document | Tồn kho/giá vốn theo nghiệp vụ GI; **không lấy số này làm thuế đầu ra**. |
| **Billing invoice** | Billing item, condition analysis, pricing date, tax code | Net **900.000**, VAT **90.000**, tổng **990.000** nếu không phát sinh biến động/copy pricing khác. |
| **FI document** | A/R, revenue, output tax, account determination | Hạch toán minh họa theo ca đơn giản: **Nợ phải thu 990.000; Có doanh thu 900.000; Có VAT đầu ra 90.000**. |

Đó là **mẫu bút toán minh họa**. Giá vốn, công nợ nhận trước, các khoản phí, nhiều G/L hoặc hạch toán theo chuẩn quốc gia có thể tạo thêm dòng; không gộp posting PGI vào posting hóa đơn.

### 5.2. Test lỗi thường gặp: giảm giá sau khi đã tính thuế

Nếu discount 10% nằm **sai vị trí trong pricing procedure** hoặc được cấu hình **không giảm tax base**, hệ thống có thể cho VAT **100.000 VND** trên giá 1.000.000 và total **1.000.000 VND** sau trừ discount 100.000. Điều này **khác yêu cầu thiết kế** của ca A (**990.000 VND**).

Khi gặp lệch **10.000 VND**, hãy xem **tax condition base 1.000.000 hay 900.000**, condition sequence và thuộc tính của discount trước khi sửa thuế suất hoặc tự điều chỉnh manual tax.

## 6. Ca B – Giá đã bao gồm thuế và điều chỉnh giảm sau hóa đơn

**Tình huống độc lập:** giá thương mại khách chấp nhận là **1.210.000 VND đã gồm VAT 10%**, không có discount ban đầu. Hệ thống được thiết kế để **tách thuế từ gross**, không cộng thêm VAT lần nữa.

~~~text
Gross cam kết            = 1.210.000 VND
Tax-inclusive rate       = 10%
Net trước thuế           = 1.210.000 / 1,10 = 1.100.000 VND
VAT đầu ra               = 1.210.000 - 1.100.000 = 110.000 VND
~~~

**Kỳ vọng:** SAP pricing/billing phản ánh đúng **net 1.100.000**, **VAT 110.000**, **receivable 1.210.000**. Nếu một nhân viên nhập **1.210.000** vào condition được cấu hình là net rồi hệ thống cộng **121.000 VAT**, tổng ra **1.331.000** — đó là **đầu vào bị hiểu sai**, chưa đủ căn cứ kết luận công thức thuế SAP lỗi.

### 6.1. Điều chỉnh sau khi đã xuất hóa đơn

Giả sử khách được chấp thuận giảm thêm **121.000 VND đã gồm VAT**, và quy định cùng thiết kế cho phép điều chỉnh này **giảm cơ sở thuế**:

~~~text
Giá trị credit memo có thuế     = 121.000 VND
Giá trị credit memo chưa thuế   = 121.000 / 1,10 = 110.000 VND
VAT điều chỉnh giảm             = 121.000 - 110.000 = 11.000 VND

Sau điều chỉnh:
Net còn lại         = 1.100.000 - 110.000 =   990.000 VND
VAT còn lại         =   110.000 -  11.000 =    99.000 VND
Gross còn phải thu  = 1.210.000 - 121.000 = 1.089.000 VND
Kiểm tra: 990.000 + 99.000 = 1.089.000 VND
~~~

**Trong SAP:** có thể dùng **credit memo request → credit memo** hoặc phương thức credit memo tham chiếu billing theo thiết kế, và kiểm **copy control/pricing type/tax date**. Không bắt buộc mọi credit memo tự lấy đúng 10% của hóa đơn gốc nếu cấu hình/tax date làm hệ thống xác định lại tax rate; đây là điểm phải thiết kế test.

**Bút toán minh họa** cho credit memo độc lập được chấp nhận và hạch toán: **Nợ giảm doanh thu/điều chỉnh doanh thu 110.000; Nợ giảm VAT đầu ra 11.000; Có giảm phải thu khách hàng 121.000** (diễn giải chiều giảm doanh thu/thuế theo tài khoản và posting signs thực tế). Cách dùng tài khoản giảm trừ doanh thu và các bút toán phụ thuộc cấu hình doanh nghiệp.

### 6.2. Một điều chỉnh thương mại không làm giảm tax base

Nếu khoản **121.000 VND** là bồi thường, chi phí dịch vụ, chênh lệch tài chính hoặc ưu đãi **không được pháp luật/thiết kế cho điều chỉnh VAT**, không được máy móc chia cho 1,10 và hạch toán giảm VAT. Người kiểm thử phải làm rõ **bản chất điều chỉnh, thuế áp dụng, chứng từ gốc và tax date**, sau đó mới viết expected result.

## 7. Ca C – Thuế đầu vào trong PO, supplier invoice và subsequent credit

**Tình huống MM độc lập:** PO mua **10 EA** vật tư **RM-C**, giá chưa thuế **100.000 VND/EA**, input VAT giả định **10% được khấu trừ**, nhận đủ 10 EA và nhà cung cấp xuất hóa đơn phù hợp.

~~~text
PO net value           = 10 × 100.000 = 1.000.000 VND
Input VAT được khấu trừ = 1.000.000 × 10% = 100.000 VND
Supplier invoice gross = 1.000.000 + 100.000 = 1.100.000 VND
~~~

Sau **GR** và **invoice verification** trong một ví dụ được cấu hình đầy đủ, có thể kiểm các bút toán chính:

| Nghiệp vụ | Bút toán khái niệm | Điều cần lưu ý |
|---|---|---|
| **GR** | Nợ tồn kho 1.000.000 / Có GR-IR 1.000.000 | Giá trị thực tế có thể khác do price control, freight, exchange rate, account assignment. |
| **Invoice receipt** | Nợ GR-IR 1.000.000; Nợ VAT đầu vào 100.000 / Có phải trả nhà cung cấp 1.100.000 | Minh họa trường hợp VAT **khấu trừ toàn bộ** và không có chênh lệch giá. |

### 7.1. Giá hóa đơn đầu vào đã có VAT

Trong **MIRO**, header amount **1.100.000** là tổng invoice (trường hợp minh họa), còn **invoice items net 1.000.000** và tax **100.000**. Nếu nhập **1.100.000** làm item net rồi tính thêm 10% VAT, supplier total sẽ trở thành **1.210.000**. Kiểm **Balance/Tax Data** và nguyên nhân trước khi post.

### 7.2. Nhà cung cấp gửi subsequent credit theo **giá trị**, không trả hàng

Sau khi hóa đơn đầu đã được post, nhà cung cấp xác nhận trước đây đã tính giá cao hơn **200.000 VND chưa thuế** cho cùng 10 EA; phát hành chứng từ giảm giá **220.000 VND đã gồm VAT**. Giả định đây là khoản giảm **cơ sở thuế** ở cùng mức 10%.

~~~text
Subsequent credit net  = 200.000 VND
VAT giảm tương ứng     =  20.000 VND
Supplier credit gross = 220.000 VND

Net mua sau điều chỉnh   = 1.000.000 - 200.000 = 800.000 VND
Input VAT sau điều chỉnh =   100.000 -  20.000 =  80.000 VND
Tổng phải trả ròng       = 1.100.000 - 220.000 = 880.000 VND
~~~

Trong nghiệp vụ **subsequent debit/credit** của Logistics Invoice Verification, hệ thống điều chỉnh **giá trị của PO item đã invoiced**; **không coi đó là trả lại 2 EA hoặc giảm quantity đã nhận**. Bút toán đối ứng có thể ảnh hưởng **stock, price difference, consumption hoặc GR-IR** theo lượng đã nhận, price control và account assignment. Đây là lý do không suy diễn một credit giá trị thành **goods return**.

### 7.3. Phân biệt credit memo cho hàng trả lại

Nếu thực sự **trả lại 2 EA**, có thêm nghiệp vụ logistics/stock (ví dụ return delivery hoặc movement được hỗ trợ) cùng với **credit memo từ nhà cung cấp**. Giá trị tương đương 200.000 + 20.000 chỉ đúng khi **đơn giá và thuế suất giả định** giữ nguyên. Cần kiểm **movement stock, PO history, invoice quantity, debit/credit amount và FI**; không dùng một subsequent credit giá trị để thay thế thao tác trả hàng vật lý.

## 8. Ca D – Nhiều mức thuế, phí vận chuyển và trường hợp VAT 0%

### 8.1. Hai item có tax code khác nhau

Một hóa đơn bán hàng giả định có:

| Item | Tax base (VND) | Tax code giả định | VAT | Gross |
|---|---:|---|---:|---:|
| 10 – FG-D1 | 750.000 | 10% | 75.000 | 825.000 |
| 20 – FG-D2 | 400.000 | 0% | 0 | 400.000 |
| **Tổng** | **1.150.000** | Hai mã thuế | **75.000** | **1.225.000** |

Hai trường hợp **thuế suất 0%**, **miễn thuế**, **không thuộc đối tượng chịu thuế** và **không xác định thuế do thiếu dữ liệu** có thể cho **tax amount = 0**, nhưng **không tương đương về bản chất và báo cáo thuế**. Trong kiểm thử phải xem **tax code, tax category, tax base, reporting classification**, không chỉ so VAT bằng 0.

### 8.2. Phí vận chuyển có hoặc không trong tax base

Giả định item net **1.000.000 VND**, VAT 10%. Thêm **freight 50.000 VND**:

| Thiết kế tax base | Cơ sở thuế | VAT 10% | Tổng có thuế |
|---|---:|---:|---:|
| Freight **chịu thuế cùng hàng** | 1.050.000 | 105.000 | **1.155.000** |
| Freight **không nằm trong cơ sở chịu VAT này**, vẫn cộng vào tổng thanh toán | 1.000.000 | 100.000 | **1.150.000** |

**Chênh 5.000 VND** xuất phát từ định nghĩa tax base, không phải lỗi làm tròn. Tuy nhiên phân loại freight chịu thuế hay không phải theo **quy định áp dụng và thiết kế được phê duyệt**; bảng chỉ trình bày hai khả năng để kiểm thử.

### 8.3. Thuế đầu vào không được khấu trừ

Với một hóa đơn mua hàng **net 1.000.000 + VAT 100.000 = gross 1.100.000 VND**:

- Nếu **100% khấu trừ**, bút toán có thể tách **100.000 vào input VAT account**, phần net vào stock/expense/GR-IR.
- Nếu **không được khấu trừ**, toàn bộ hoặc một phần thuế có thể được **phân bổ vào giá trị mua/chi phí** theo account determination và pháp luật.

Trong hai trường hợp, **tổng nhà cung cấp được thanh toán vẫn là 1.100.000 VND** theo giả định. Vì vậy chỉ so vendor balance là **chưa đủ** để chứng minh SAP hạch toán input VAT đúng.

## 9. Ca E – Làm tròn thuế ở mức item hay tổng hóa đơn

Với đồng tiền có **hai chữ số thập phân**, thuế tính theo từng dòng có thể chênh với thuế tính trên **tổng tax base**. Trong ví dụ dùng **USD**, thuế giả định **7%**:

| Item | Net (USD) | Thuế thô 7% (USD) | Thuế nếu làm tròn từng item đến 0,01 USD |
|---|---:|---:|---:|
| 10 | 0,05 | 0,0035 | 0,00 |
| 20 | 0,05 | 0,0035 | 0,00 |
| 30 | 0,05 | 0,0035 | 0,00 |
| **Tổng** | **0,15** | **0,0105** | **0,00** |

Nếu **gộp cùng tax code/tax base rồi mới làm tròn**, thuế là **ROUND(0,15 × 7%, 2) = 0,01 USD**. Hai hướng cho kết quả khác **0,01 USD**.

**Không có một quy tắc làm tròn duy nhất cho mọi SAP application và quốc gia.** Cấu hình pricing condition, group conditions, tax calculation, currency decimal settings, FI posting và external tax engine có thể xử lý chênh lệch khác nhau. Ví dụ không khẳng định SAP SD luôn trả 0,01 hay luôn trả 0,00; đây là ca kiểm thử để **đọc quy tắc đang dùng**.

Khi chênh 0,01:

1. Ghi net/tax base của **từng item**, rate, **raw unrounded amount** nếu giao diện/log cung cấp và currency decimal places.
2. So tính thuế **theo item** với **theo nhóm cùng tax code**. Kiểm **group condition** và tax calculation procedure.
3. Xem trên billing và FI có **rounding difference** hoặc phân phối số lẻ vào một dòng/account nào không.
4. Kiểm **gross = net + tax** theo logic được chọn; đừng “sửa” bằng cách điều chỉnh 1 xu ở price condition nếu chưa tìm đúng nguyên nhân.

Riêng với VND, cơ chế rounding của hệ thống phải theo currency decimals và các quy tắc áp dụng trong tax/billing; không suy từ ví dụ USD sang VND.

## 10. Ca F – Giá và thuế bằng ngoại tệ

Giả sử bán hàng có **document currency USD**, **company code currency VND**. Cơ sở tính thuế của hóa đơn là **100 USD**, thuế giả định **10%**, không có điều chỉnh:

~~~text
Invoice currency USD:
Net  = 100,00 USD
VAT  =  10,00 USD
Gross= 110,00 USD

Tỷ giá minh họa tại thời điểm hóa đơn: 1 USD = 25.000 VND
Net local (ví dụ)   = 100 × 25.000 = 2.500.000 VND
VAT local (ví dụ)   =  10 × 25.000 =   250.000 VND
Gross local (ví dụ) = 110 × 25.000 = 2.750.000 VND
~~~

**Bốn câu hỏi tách riêng khi kiểm ngoại tệ:**

1. **Thuế suất và tax base trong document currency đúng chưa?** So **100 USD + 10 USD = 110 USD** trước khi quy đổi.
2. **Tỷ giá lấy ở đâu và ngày nào?** FI/SD/MM có thể dùng exchange rate type, document/posting/tax date, rate cố định từ PO hoặc giá trị thủ công theo quy trình.
3. **Tax amount bằng local currency** có dùng cùng exchange rate với net/receivable không? Có những cấu hình tax exchange rate riêng; đọc trường amount trong document/functional/local currency và FI tax lines.
4. **Có chênh lệch thanh toán sau này không?** Chênh tỷ giá do thanh toán/clearing có thể xuất hiện **dù net và VAT của hóa đơn gốc đều đúng**.

Nếu khoản phải thu **110 USD** được thanh toán đầy đủ khi tỷ giá xử lý là **25.200 VND/USD**, giá trị quy đổi khoản thanh toán là **2.772.000 VND**. So với **2.750.000 VND** của receivable lúc lập hóa đơn, chênh **22.000 VND** có thể được ghi nhận là **realized exchange difference** theo quy trình clearing và tài khoản FI đã cấu hình. Đây là **minh họa số học**, không khẳng định mọi trường hợp tax item đều được quy đổi bằng một tỷ giá và hạch toán chênh lệch đúng một dòng G/L.

**Không sửa VAT 10 USD thành 10,xx USD chỉ vì giá trị VND ở ngày thanh toán khác ngày hóa đơn.** Khi có credit memo bằng USD, phải kiểm cả **tax date, exchange rate trong chứng từ điều chỉnh, original invoice reference** và phần hạch toán chênh lệch local currency.

## 11. Các tình huống điều chỉnh phải phân biệt trong SAP

### 11.1. Ma trận nghiệp vụ điều chỉnh

| Tình huống | Chứng từ/đường xử lý phổ biến | Câu hỏi kiểm thử trọng tâm |
|---|---|---|
| **Thay đổi giá/discount trước billing** | Sửa sales order hoặc điều kiện giá theo quyền và quy tắc | Pricing date, repricing, tax base và gross mới có đúng không? |
| **Tăng giá sau billing** | **Debit memo request / debit memo** hoặc quy trình điều chỉnh được hỗ trợ | Tăng net bao nhiêu? VAT tăng có tương ứng và dùng đúng tax date không? |
| **Giảm giá sau billing** | **Credit memo request / credit memo** | Có reference đến billing gốc, copy control, tax code/tax date và chênh FI không? |
| **Trả hàng bán** | Return order/delivery/GR, credit memo cho khách theo quy trình | Có **hai luồng**: hàng quay về kho và công nợ/doanh thu/thuế được điều chỉnh; hai luồng có thể lệch thời điểm. |
| **Hủy hóa đơn xuất sai** | **Billing cancellation** và lập hóa đơn mới nếu được phép | Có cancellation billing document, reversal FI và tham chiếu đúng chứng từ gốc không? |
| **Invoice đầu vào sai giá trị, không trả hàng** | **Subsequent debit/credit** trong MM invoice verification | Điều chỉnh value, **không mặc nhiên thay invoiced quantity**; tính lại input tax đúng không? |
| **Trả hàng cho nhà cung cấp** | Return delivery/stock movement + supplier credit memo | Lượng hàng trả có khớp credit amount và VAT không? |
| **Phí vận chuyển bổ sung** | Pricing condition, unplanned delivery cost, subsequent debit | Phí chịu thuế nào? Vào inventory, expense hay price variance? |
| **Chiết khấu thanh toán (cash discount)** | Payment terms/clearing trong FI | Theo tax procedure/country, tax base có giảm theo cash discount thực nhận không? |
| **Thay đổi tax rate theo thời gian** | Tax condition record/tax code và tax date hiệu lực | Hóa đơn gốc và credit/debit memo phải dùng mức nào theo chính sách pháp lý? |
| **Hóa đơn nhiều currency/tỷ giá** | SD/MM/FI exchange rate settings; billing/clearing | Chênh tax amount do exchange rate hay sai tax base? |
| **Thuế đầu vào không khấu trừ một phần** | Tax code/account determination | Tổng phải trả đúng nhưng input VAT, stock/expense posting có sai không? |

### 11.2. Credit memo, debit memo và cancellation có mục đích khác nhau

**Credit memo/debit memo:** ghi **phần giảm/tăng** giá trị của giao dịch theo quy trình được hỗ trợ. Hóa đơn gốc thường vẫn còn trong document flow; có thêm chứng từ điều chỉnh. Nếu copy control cho phép **repricing**, phải kiểm **tax condition, original tax date và lượng tham chiếu** trước khi đối chiếu.

**Cancellation:** dùng khi cần **hủy hóa đơn gốc**, thường tạo một **cancellation billing document** và bút toán đối ứng phù hợp; sau đó có thể lập lại hóa đơn đúng. Không nên biến một sai sót nhỏ thành chuỗi **invoice gốc + credit memo giảm đủ + invoice mới** nếu nghiệp vụ/cơ quan thuế yêu cầu quy trình hủy/điều chỉnh khác. Quy trình chứng từ thuế điện tử và hóa đơn hợp pháp ở mỗi quốc gia có thể hạn chế thao tác, nên cần đối chiếu chính sách và pháp luật.

**Return:** là một **sự kiện vật lý** có thể tạo goods movement; credit memo là **sự kiện thương mại/kế toán**. Không dùng việc có credit memo để suy rằng hàng đã nhập lại kho, hoặc có return movement để suy rằng công nợ đã giảm.

### 11.3. Ca G – Trả một phần hàng sau hóa đơn

Quay lại các số của **ca A** nhưng xét đây là **một nhánh điều chỉnh riêng sau hóa đơn**, không phải một hóa đơn mới: ban đầu bán 4 EA với net sau discount **900.000 VND**, VAT **90.000 VND**, gross **990.000 VND**. Khách trả **1 EA**, doanh nghiệp chấp nhận hoàn tiền và điều chỉnh **theo đúng đơn giá ròng 225.000 VND/EA cùng VAT 10%**, không có phí xử lý.

~~~text
Net của 1 EA trả lại       = 900.000 / 4 = 225.000 VND
VAT điều chỉnh giảm        = 225.000 × 10% = 22.500 VND
Credit memo gross         = 225.000 + 22.500 = 247.500 VND

Phần bán còn giữ:
Net còn lại               = 900.000 - 225.000 = 675.000 VND
VAT còn lại               =  90.000 -  22.500 =  67.500 VND
Gross còn phải thu        = 990.000 - 247.500 = 742.500 VND
Kiểm tra: 675.000 + 67.500 = 742.500 VND
~~~

**Kiểm thử đúng:** document flow từ invoice gốc tới return/credit memo; lượng trả **1 EA** trong nghiệp vụ logistics, amount credit **247.500 VND**, tax code và tax date phù hợp, FI giảm phải thu và output VAT theo điều kiện được phê duyệt. Chỉ cần một **short quantity = 1 EA** có thể dẫn tới việc credit theo đơn giá sau discount **khác** đơn giá niêm yết 250.000 VND nếu discount được phân bổ đúng.

### 11.4. Ca H – Debit memo điều chỉnh tăng

Một invoice gốc độc lập có net **1.500.000 VND**, VAT giả định **10% = 150.000 VND**, gross **1.650.000 VND**. Phát hiện thiếu phụ phí chịu thuế **200.000 VND chưa thuế**. Nếu quy định cho phép tính phụ phí cùng VAT 10%:

~~~text
Debit memo net         = 200.000 VND
VAT tăng               =  20.000 VND
Debit memo gross       = 220.000 VND

Net ròng sau điều chỉnh   = 1.700.000 VND
VAT ròng sau điều chỉnh   =   170.000 VND
Gross ròng sau điều chỉnh = 1.870.000 VND
~~~

Phân biệt **debit memo tăng công nợ** với **hóa đơn mới độc lập**: người kiểm thử cần kiểm **reference document, pricing copy control, thuế/tax date và tài khoản**. Nếu phụ phí không chịu VAT hoặc chịu mức khác, expected result phải đổi theo tax base được duyệt.

## 12. Quy trình kiểm chứng trên SAP

**Nguyên tắc:** chạy trong **DEV/QA/training** với dữ liệu test và quyền được cấp. Tại mỗi bước ghi **bằng chứng trước/sau**, không chỉnh thuế suất/tax code của production chỉ để làm passing test.

### 12.1. SD: sales order → billing → FI

| Bước | Giao dịch SAP GUI thường gặp / app tương đương | Nội dung kiểm |
|---|---|---|
| 1. Xem hợp đồng/yêu cầu giá | CRM/quotation/contract và master price records theo quy trình | Giá được thỏa thuận là **net** hay **tax-inclusive**, currency, UoM, ngày hiệu lực. |
| 2. Xem sales order | **VA03** (đọc), **VA01/VA02** khi được phép tạo/sửa ở test | Item quantity, base price, discount, surcharge, conditions, pricing analysis, tax classification. |
| 3. Kiểm giao/PGI khi có | **VL03N**, document flow | Số lượng giao; **PGI và thuế billing là hai bước khác nhau**. |
| 4. Tạo/xem billing | **VF01/VF03** hoặc Fiori **Create Billing Documents / Manage Billing Documents** | Pricing condition, net, tax amount, gross, tax code, billing date, reference, status FI. |
| 5. Xem chứng từ hạch toán | Từ billing document → accounting document, **FB03** hoặc app journal entries | A/R, revenue, output tax, document currency/local currency, posting date, reference. |
| 6. Điều chỉnh sau billing | Credit/debit memo request, **VF01/VF03**, billing cancellation khi phù hợp | Giá trị tăng/giảm, tax base/tax code/tax date, document flow, reversal/accounting lines. |

**Tìm nguyên nhân nếu SD lệch gross:** trước hết xem điều kiện **PR00/price**, **discount**, **tax** trong **pricing analysis**; ghi từng **condition base, rate, value**, rồi kiểm **pricing procedure và copy control**. Chỉ xem tổng tiền cuối cùng không giải thích được vì sao thiếu đúng **10.000 VND** như ca A.

### 12.2. MM: PO → GR → supplier invoice → FI

| Bước | Giao dịch/app | Bằng chứng |
|---|---|---|
| 1. Kiểm PO | **ME23N** hoặc app PO | Quantity, price conditions, freight, tax code, currency, PO history. |
| 2. Kiểm GR nếu có | **MIGO** hoặc xem material document | Đã nhập bao nhiêu, stock/GR-IR theo định giá thực tế. |
| 3. Nhập supplier invoice trong QA | **MIRO** / **Create Supplier Invoice – Advanced** | Header total, item net, tax code, Calculate Tax, tax data, balance trước post. |
| 4. Kiểm chứng từ sau post | **MIR4**, PO history, FI document display | Invoice document, supplier payable, GR-IR, input VAT/expense/stock, amount và currency. |
| 5. Giá trị điều chỉnh | MIRO chọn **Subsequent Debit/Credit** hoặc app hỗ trợ | Giá trị điều chỉnh, tax amount, không thay quantity ngoài mong đợi; PO history và FI đúng. |
| 6. Hóa đơn trả hàng | Return delivery/GR reversal theo nghiệp vụ, supplier credit memo | Phân biệt **số lượng hàng** và **giá trị công nợ/thuế** của từng tài liệu. |

Trước khi kết luận lỗi hệ thống, kiểm **invoice date, posting date, tax code từ PO hay sửa tay, company code currency, tỷ giá**, và có nhiều tax code trên cùng hóa đơn hay không.

### 12.3. FI: kiểm cơ sở thuế, posting và account determination

1. Xem **tax code** và các tax condition liên quan trong **FTXP** hoặc cấu hình/app tương ứng; ghi **country, tax procedure, rate, calculation type, account key**. Không sửa khi chưa có thay đổi được phê duyệt.
2. Xem **pricing/tax document lines** cùng **tax base, tax rate, tax amount, document currency và local currency**.
3. Đối chiếu G/L tax account, vendor/customer open item và doanh thu/expense/stock/GR-IR. Với **nondeductible input tax**, kiểm nơi nhận phần không khấu trừ.
4. Nếu có rounding/tolerance, ghi **difference amount**, check indicator và cách SAP phân bổ chênh giữa item/tax lines; không giả định sai lệch một đơn vị nhỏ nhất luôn được chấp nhận.
5. Nếu có chứng từ hủy/credit/debit, đối chiếu **original document, reference, posting signs, tax date và reversals**.
6. Khi hóa đơn ngoại tệ, so **document currency**, **company code currency** và exchange rate được chứng từ áp dụng ở từng thời điểm.

## 13. Bộ kiểm thử UAT: positive, negative và adjustment

Mỗi test là một **ca độc lập** và phải chỉ rõ **net/gross input, tax base, tax rate, currency, rounding, expected posting**. Những ca cần thay tax code, condition hoặc tax procedure chỉ thực hiện trên môi trường **QA** có dữ liệu riêng.

| ID | Đầu vào / biến thay đổi | Kết quả cần xác minh |
|---|---|---|
| **T01 – Net → gross** | Net 1.000.000 VND, VAT giả định 10% | Tax 100.000, gross 1.100.000; output tax FI phù hợp. |
| **T02 – Gross → net** | Gross 1.100.000 VND đã có 10% VAT | Net 1.000.000, tax 100.000; không cộng thuế lần hai. |
| **T03 – Nhập nhầm gross làm net** | Condition net nhập 1.100.000, rate 10% | Gross hệ thống 1.210.000 theo cấu hình; test **phát hiện sai đầu vào**, không tùy ý thay expected. |
| **T04 – Discount giảm base** | Ca A: 4 × 250.000; discount 10%, VAT 10% | Net 900.000, VAT 90.000, gross 990.000. |
| **T05 – Discount không giảm base** | Giữ giá ca A, điều kiện/thuế khác theo thiết kế độc lập | So net và tax base; VAT có thể 100.000 nếu base vẫn là 1.000.000; xác nhận cấu hình hợp pháp. |
| **T06 – Gross credit memo** | Ca B: credit 121.000 VND gồm VAT 10% | Net credit 110.000, VAT credit 11.000, reference và FI giảm phải thu đúng. |
| **T07 – Debit memo** | Phụ phí chịu thuế 200.000 VND, VAT 10% | Debit gross 220.000; tax +20.000, reference invoice gốc. |
| **T08 – SD return 1 EA** | Ca A trả lại 1 trong 4 EA đã giao, giá ròng tỷ lệ | Credit net 225.000, VAT 22.500, gross 247.500; hàng và công nợ là hai luồng. |
| **T09 – Mixed tax code** | Item 750.000 @10% và item 400.000 @0% | Tổng net 1.150.000, tax 75.000, gross 1.225.000; tax lines/tax categories đúng. |
| **T10 – Freight chịu thuế** | Net 1.000.000, freight 50.000 trong base, rate 10% | Tax 105.000, gross 1.155.000. |
| **T11 – Freight không chịu cùng thuế** | Cùng giá/phí, freight ngoài base tax 10% | Tax 100.000, gross 1.150.000 theo giả định. |
| **T12 – Input VAT khấu trừ** | PO 1.000.000 + 100.000 VAT | Vendor gross 1.100.000; input VAT G/L và GR-IR đúng. |
| **T13 – Input VAT không khấu trừ** | Cùng gross với T12 nhưng tax code loại không được khấu trừ | Tổng vendor vẫn 1.100.000, phân bổ tax vào stock/expense theo cấu hình. |
| **T14 – Subsequent credit giá trị** | Ca C: credit 200.000 net + 20.000 VAT | Vendor payable giảm 220.000, PO invoiced quantity không tự giảm. |
| **T15 – Purchase return** | Trả 2 EA của PO 10 EA theo thiết kế | Có stock movement/return document và supplier credit; không chỉ subsequent credit value. |
| **T16 – Currency rounding** | 3 item 0,05 USD, VAT 7% | So kết quả tính theo item 0,00 với tổng raw 0,0105 → 0,01; xác định rule của release. |
| **T17 – Ngoại tệ** | Net 100 USD, VAT 10%, tỷ giá ví dụ 25.000 VND/USD | Gross 110 USD; 2.750.000 VND theo giả định dùng một tỷ giá; FI tax amount ở local currency cần kiểm. |
| **T18 – Tax date thay đổi** | Giá/quantity giữ nguyên, tax date rơi hai kỳ có điều kiện thuế khác | Kiểm tax rate theo tax date và copy control; không mặc nhiên dùng rate ngày tạo credit memo. |
| **T19 – Billing cancellation** | Hủy hóa đơn test sau khi transfer FI rồi lập lại đúng | Cancellation billing document và FI reversal/reference hợp lệ; không có doanh thu/thuế bị nhân đôi. |
| **T20 – Multiple tax codes trong MIRO** | Supplier invoice có 2 item với hai tax codes | Cơ sở và tax amount theo từng code; header balance đúng; không dồn nhầm toàn bộ vào một code. |
| **T21 – Manual tax difference** | Nhập tax amount khác tính toán | Kiểm warning/error, tolerance và điều kiện cho post; báo rõ chính sách hệ thống thay vì tự bỏ kiểm tra. |
| **T22 – Cash discount** | Invoice và payment terms cho hưởng discount | Xác định tax base có điều chỉnh khi thực nhận discount theo country/tax config không; không ép một công thức chung. |

### 13.1. Tiêu chí PASS

Một ca **chỉ PASS** khi có:

- **Giá trị đầu vào được mô tả rõ**: gồm/chưa thuế, quantity, currency, tax base, tax rate, discount và phụ phí.
- **Kết quả số đúng** theo **quy tắc làm tròn và tax procedure đang kiểm thử**; tổng trên billing/invoice hợp lệ.
- **Tax code và condition** đúng đối tượng, ngày hiệu lực, reference và phạm vi tax classification.
- **Chứng từ FI** phản ánh chính xác doanh thu/chi phí/GR-IR, thuế và phải thu/phải trả; với ngoại tệ có cả document currency và local currency.
- **Sự kiện điều chỉnh** có document flow và không làm phát sinh **duplicate billing/posting** ngoài mong đợi.

Một ca negative có thể **PASS khi SAP báo lỗi hoặc không cho post** đúng thiết kế, ví dụ tax code không hợp lệ, tax difference vượt ngưỡng hoặc invoice imbalance. PASS không đồng nghĩa mọi test đều phải tạo thành công hóa đơn.

### 13.2. Mẫu biên bản UAT

~~~text
Case ID / Test scenario:
SAP release / client / company code / sales area hoặc purchasing org:
Material / customer hoặc vendor / ship-to / country:
Source document number + item:
Billing/invoice/credit/debit/cancellation document + item:
Currency / base UoM / quantity / pricing date / tax date:
Base price and calculation base:
Discount / surcharge / freight and tax relevance:
Tax code / tax procedure / tax condition / tax rate:
Net before adjustment / net after adjustment:
Tax base / tax amount / gross total:
Rounding level / currency decimal settings / exchange rate (nếu có):
Pricing or tax analysis evidence:
FI journal document / posting date / revenue-expense / tax / AR-AP:
Original invoice reference + document flow (nếu điều chỉnh):
Expected / actual / delta / PASS-FAIL:
Root cause / owner / approved action / retest evidence:
~~~

## 14. Chẩn đoán lỗi theo triệu chứng

| Triệu chứng | Những nguyên nhân cần kiểm | Phép thử phân biệt |
|---|---|---|
| Gross cao hơn kỳ vọng đúng **một phần VAT** | Giá có thuế nhập vào condition hiểu là **net**; VAT cộng hai lần | So giá cam kết với **price condition** và tax-inclusive design. |
| VAT tính trên giá trước discount | Discount condition nằm sau tax hoặc không tham gia tax base | So **condition base value** và sequence trong pricing analysis. |
| Giá order đúng, billing khác | **Repricing/copy control**, billing date, tax date, condition validity | So pricing condition ở order và billing từng item, ghi loại sao chép. |
| Tax rate sai theo khách/vật tư | Customer/material tax classification, country/jurisdiction, condition records | So master data và tax determination analysis. |
| VAT = 0 nhưng không rõ miễn hay thuế suất 0 | Tax code/classification chưa đúng hoặc bị bỏ trống | Xem mã và category thuế, tax line, reporting classification. |
| PO item net đúng, MIRO chênh đúng VAT | Header amount nhập net thay vì gross hoặc ngược lại | So header invoice amount, item net, Calculate Tax và Balance. |
| Vendor payable đúng, input VAT G/L sai | **Deductible/non-deductible tax code**, account determination | Kiểm VAT account và stock/expense posting, không chỉ tổng vendor. |
| FI chênh 0,01 so bảng tính | Rounding theo item/group, currency decimals, tax summarization | So raw tax, item tax, header tax và tax G/L. |
| Tax gross trên credit memo khác hóa đơn gốc | Tax date hoặc pricing copy control tính lại rate | Kiểm invoice reference, service date, pricing date và tax condition. |
| Return không giảm stock hoặc không giảm phải thu | Chỉ có **credit memo** hoặc chỉ có **return movement** | Truy hai luồng logistics và billing/AR. |
| Supplier subsequent credit làm thay quantity ngoài ý muốn | Chọn nhầm **credit memo cho return** hoặc nhập sai transaction type | So MIRO transaction type, PO history, quantity/value. |
| Total USD đúng nhưng tổng VND sai | Exchange rate type/date, tax exchange rate, currency rounding | So document/local amount, rate ở billing và FI. |
| Hủy hóa đơn nhưng doanh thu/thuế còn dương | Chưa tạo FI reversal, cancellation blocked hoặc có invoice mới nhân đôi | Truy original billing → cancellation → FI reversal → replacement. |
| Chênh do phí vận chuyển | Freight nằm trong/ngoài taxable base hoặc hai tax code khác | So tax base từng charge và tax calculation procedure. |
| Manual tax override ra kết quả không hợp lệ | Check indicator/tolerance chỉ warning, người dùng vẫn post | Phân biệt **kỹ thuật cho post** với **quy định thuế và phê duyệt**. |

### 14.1. Thứ tự xác định nguyên nhân

~~~mermaid
flowchart TD
    A["Gross/tax không khớp kỳ vọng"] --> B{"Giá đầu vào đã gồm thuế hay chưa?"}
    B --> C["Đối chiếu hợp đồng, price condition, net và gross"]
    C --> D{"Tax base đúng sau discount/freight?"}
    D --> E["Mở pricing/tax condition analysis, xem base và rate"]
    E --> F{"Tax code, rate và tax date đúng?"}
    F --> G["Kiểm master data, country/procedure, pricing date"]
    G --> H{"Sai chỉ sau billing/credit?"}
    H --> I["Xem copy control, reference, repricing và cancellation"]
    I --> J{"Chỉ khác local currency/0,01?"}
    J --> K["Kiểm tỷ giá, rounding, FI tax lines"]
    K --> L["Đối chiếu chứng từ nguồn → invoice → FI và chốt nguyên nhân"]
~~~

**Không sửa bằng cách thay thủ công tax amount chỉ để cân hóa đơn**. Một sai lệch ở pricing condition, master data hoặc copy control có thể tái phát ở hàng loạt invoice, ảnh hưởng báo cáo thuế và báo cáo tài chính.

## 15. Đối chiếu liên phân hệ từ chứng từ đến bút toán

| Trục đối chiếu | SD bán hàng | MM mua hàng | FI/CO và rủi ro |
|---|---|---|---|
| **Giá** | Sales order, billing pricing conditions | PO calculation schema, supplier invoice items | Doanh thu hoặc giá trị mua/chi phí bị sai nếu lấy gross làm net. |
| **Thuế** | Output tax condition, tax classification, tax date | Input tax code, deductible status, Calculate Tax | Tax base và tax G/L không đúng dù tổng thanh toán có thể khớp. |
| **Tồn kho** | Delivery/PGI | GR, return goods, GR-IR | Credit memo không thay thế stock movement; giá vốn/tồn kho cần đối chiếu riêng. |
| **Điều chỉnh** | Credit/debit memo, billing cancellation | Subsequent debit/credit, supplier credit memo | Reference/reversal, double posting, chênh kỳ thuế hoặc công nợ. |
| **Ngoại tệ** | Order/billing document currency và local amounts | PO/GR/IR exchange rates, fixed rate nếu có | Realized/unrealized FX differences, tax local amount, price differences. |
| **Thời gian** | Pricing date, billing date, tax fulfillment/reporting date | PO date, invoice date, posting/tax date | Thay rate theo ngày, kỳ hạch toán và hạn khóa sổ. |

**Bằng chứng ưu tiên** gồm: số chứng từ và item nguồn; dòng pricing/tax condition có **base, rate, amount**; hóa đơn có net/tax/gross; số **accounting document**, G/L, posting date; credit/debit/cancellation reference; số **material document** nếu có return/GR/PGI. Không xem riêng screenshot một dòng gross làm bằng chứng đủ để kết luận.

## 16. Bài thực hành tự kiểm tra

### 16.1. Đề bài 1 – Giá gồm thuế và giảm giá sau hóa đơn

Khách hàng mua **3 EA** thành phẩm **FG-T1**, giá cam kết **1.320.000 VND/EA đã gồm VAT giả định 10%**. Hệ thống được cấu hình để tách VAT từ giá gross. Sau billing, doanh nghiệp được phê duyệt giảm **5% trên tổng net trước thuế** của hóa đơn; khoản giảm làm giảm tax base và có **credit memo** tham chiếu hóa đơn gốc, dùng cùng rate 10%.

Yêu cầu:

1. Tính **net, VAT, gross** trên hóa đơn gốc cho 3 EA.
2. Tính **net credit, VAT credit, gross credit** của điều chỉnh 5%.
3. Tính **net, VAT, gross còn lại** sau credit memo.
4. Nêu ba bằng chứng trong SAP để xác minh việc tách thuế và credit memo đã post đúng.

### 16.2. Đề bài 2 – Giá mua chưa thuế và giảm giá trị

Một PO mua vật tư **RM-T2**, tổng giá chưa thuế **2.500.000 VND**, input VAT giả định **8% được khấu trừ**. Nhà cung cấp xuất hóa đơn đúng giá. Sau đó xác nhận giảm giá mua tương đương **20% giá trị net**, là **subsequent credit** (không trả hàng, không đổi quantity), và giảm VAT cùng tỷ lệ theo chính sách áp dụng.

Yêu cầu:

1. Tính **VAT, supplier invoice gross** ban đầu.
2. Tính **subsequent credit net, VAT, gross**.
3. Tính **giá trị mua net, VAT, vendor liability ròng** còn lại.
4. Giải thích vì sao không nên tạo return goods movement trong ca này.

### 16.3. Gợi ý tự đối chiếu

**Đề bài 1:**

~~~text
Gross invoice gốc = 3 × 1.320.000 = 3.960.000 VND
Net invoice gốc   = 3.960.000 / 1,10 = 3.600.000 VND
VAT invoice gốc   = 3.960.000 - 3.600.000 = 360.000 VND

Net credit 5%     = 3.600.000 × 5% = 180.000 VND
VAT credit        = 180.000 × 10% = 18.000 VND
Gross credit      = 180.000 + 18.000 = 198.000 VND

Net còn lại       = 3.600.000 - 180.000 = 3.420.000 VND
VAT còn lại       =   360.000 -  18.000 =   342.000 VND
Gross còn lại     = 3.960.000 - 198.000 = 3.762.000 VND
Kiểm tra          = 3.420.000 + 342.000 = 3.762.000 VND
~~~

**Bằng chứng:** pricing condition/analysis thể hiện gross price đã được tách về net và VAT; billing gốc, credit memo có **reference + tax date**; accounting documents ghi doanh thu/VAT đầu ra/phải thu và phần giảm đúng số.

**Đề bài 2:**

~~~text
Input VAT ban đầu      = 2.500.000 × 8% = 200.000 VND
Supplier gross ban đầu = 2.500.000 + 200.000 = 2.700.000 VND

Subsequent credit net  = 2.500.000 × 20% = 500.000 VND
Credit VAT             = 500.000 × 8% = 40.000 VND
Credit gross           = 500.000 + 40.000 = 540.000 VND

Giá mua net ròng       = 2.500.000 - 500.000 = 2.000.000 VND
Input VAT ròng         =   200.000 -  40.000 =   160.000 VND
Vendor liability ròng  = 2.700.000 - 540.000 = 2.160.000 VND
Kiểm tra               = 2.000.000 + 160.000 = 2.160.000 VND
~~~

**Bằng chứng:** PO history/invoice verification có **subsequent credit về value**, tax code 8% giả định và FI giảm payable/input VAT; **không tạo goods return** vì không có vật tư thực tế trả nhà cung cấp.

### 16.4. Câu hỏi mở

1. Nếu credit memo được lập sau khi thuế suất thay đổi, **được dùng tax rate của ngày hóa đơn gốc hay ngày mới**? Cần xác định **tax fulfillment/date of services rendered**, luật hiện hành tại thời điểm điều chỉnh và copy/pricing control của hệ thống; không kết luận từ một công thức số.
2. Nếu khách hàng đòi tổng tiền **đúng 1.000.000 VND đã có thuế**, hệ thống bán hàng thiết kế input **gross** hay **net**? Người kiểm thử phải xác nhận **điểm giữ cố định**: gross thương mại, net hay tax amount; điều đó quyết định cách back calculate và rounding.
3. Nếu supplier invoice total khớp nhưng input tax G/L thấp hơn, nguyên nhân có thể là **nondeductible tax**, khác tax code, quy tắc làm tròn hoặc tax posting khác. Bằng chứng nào giúp phân biệt?

## 17. Ghi nhớ cho SAP Functional

- **Net → gross:** xác định đúng **tax base** trước rồi mới nhân rate; **gross → net:** phải tách thuế bằng \(G/(1+r)\) khi thỏa điều kiện một rate và không có ngoại lệ.
- Chữ **gross** ở PO, pricing conditions và invoice header có thể **khác nghĩa**; chỉ kết luận sau khi biết trường, procedure và nguồn giá.
- Tham số quan trọng: **pricing procedure, condition type, tax condition, tax code, tax calculation procedure, master tax classification, tax date, currency và rounding**.
- **Discount, freight, cash discount, credit/debit memo, return và cancellation** có bản chất khác nhau; kiểm **chứng từ và bút toán tương ứng**.
- **Subsequent debit/credit** của nhà cung cấp điều chỉnh **giá trị**, không tự thay quantity; **return** cần nghiệp vụ logistics riêng.
- **Rounding và tỷ giá** có thể tạo chênh sau khi thuế trong **document currency** đã đúng. Xác định dòng FI và local amount trước khi điều chỉnh thuế.
- Một test chỉ hoàn tất khi **order/PO, invoice/billing và FI documents** khớp theo tax code, amount, posting date và document flow, với sai lệch được phân loại, giải thích và lưu bằng chứng.

## Tài liệu tham khảo

Các tài liệu sau là nguồn **SAP Help Portal / SAP Learning** để tra cứu khái niệm và cách SAP xử lý. Đọc đúng **release, deployment model, localization và cấu hình doanh nghiệp** khi đối chiếu thực tế:

1. [SAP Help – Condition Technique and Pricing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/d69fbe532789b44ce10000000a174cb4.html): pricing procedure, condition type, discount, surcharge và tax trong SD.
2. [SAP Help – Pricing and Conditions](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f340785101c548c9beeda9284efd18a0/5e49b753128eb44ce10000000a174cb4.html): cấu trúc condition records và cách xác định giá.
3. [SAP Help – The Condition Type (Tax)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8fbeed5f2046489696a50ac7fd76f9c6/dffdc65375b31e4be10000000a174cb4.html): cách tính percentage included/separate và điều kiện thuế.
4. [SAP Help – Taxes in Purchasing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/9980b65334e6b54ce10000000a174cb4.html): tax code của PO, tax base và non-deductible tax.
5. [SAP Help – Entering Tax Data](https://help.sap.com/docs/SAP_S4HANA_CLOUD/af9ef57f504840d2b81be8667206d485/0370b6531de6b64ce10000000a174cb4.html): nhập tax trong invoice verification, Calculate Tax và kiểm balance.
6. [SAP Help – Maintaining Tax Code Properties](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8999cee59b7c44fdb53fbbb4d703f8e6/0e6bd0531d8b4208e10000000a174cb4.html): tax code, input/output tax và FTXP.
7. [SAP Help – Maintaining Tax Accounts for Tax Codes](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8999cee59b7c44fdb53fbbb4d703f8e6/146bd0531d8b4208e10000000a174cb4.html): account key và G/L tax determination.
8. [SAP Learning – Using the Advanced Transaction for Invoice Verification](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-procurement/using-the-advanced-transaction-for-invoice-verification): MIRO header gross, tax amount và invoice items.
9. [SAP Learning – Entering Subsequent Debits/Credits](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-subsequent-debits-credits): điều chỉnh giá trị invoice theo PO, sự khác nhau giữa quantity và value.
10. [SAP Help – Creating a Credit Memo / Debit Memo](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/f603b953495bb44ce10000000a174cb4.html): reference và yêu cầu thời điểm tính thuế của credit/debit memo.
11. [SAP Help – Canceling Billing Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/2a70b6535fe6b74ce10000000a174cb4.html): cancellation billing document, FI reversal và tạo lại hóa đơn.
12. [SAP Help – Summarization of Tax Lines](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/895bd0531d8b4208e10000000a174cb4.html): tổng hợp tax lines và rounding differences.
13. [SAP Learning – Entering Invoices in Foreign Currencies](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-invoices-in-foreign-currencies): tỷ giá PO/GR/IR, fixed rate và ảnh hưởng chênh tỷ giá.
14. [SAP Learning – Managing Exchange Rate Differences](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/managing-exchange-rate-differences): chênh tỷ giá đã và chưa thực hiện trong FI.
15. [SAP Learning – Maintaining Taxes and Tax Codes](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/maintaining-taxes-and-tax-codes): cấu hình G/L tài khoản thuế và tác động tỷ giá thuế.
16. [SAP Help – Check Indicator](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/ff46d953189a424de10000000a174cb4.html): xử lý sai khác khi người dùng nhập tax amount thủ công.

> **Lưu ý:** Toàn bộ mã tax A10/V10, tỷ lệ 10%/8%/7%, tên chứng từ và số tiền trong bài là giả định đào tạo. Việc ghi nhận VAT, chứng từ điều chỉnh và thuế theo ngoại tệ phải tuân theo **quy định pháp lý áp dụng, localization và thiết kế đã được phê duyệt** của từng doanh nghiệp.
