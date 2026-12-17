# Liên kết thông tin thuế của đối tác, vật tư và giao dịch

## 1. Bối cảnh và mục tiêu

Một giao dịch trong SAP có thể sử dụng cùng một mã hàng và cùng giá bán nhưng cho ra **mức thuế khác nhau** khi thay đổi khách hàng, quốc gia giao hàng, loại giao dịch, thời điểm phát sinh, quyền khấu trừ hoặc chính sách thuế. Ngược lại, cùng một khách hàng và mã hàng vẫn có thể xuất hiện hai mã thuế khác nhau ở **hóa đơn mua hàng** và **hóa đơn bán hàng** vì chuỗi nghiệp vụ, vai trò đối tác và quy tắc xác định thuế khác nhau.

Bài thuộc chương **Thuế và ngoại tệ**, phạm vi **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ trên SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Nội dung tập trung vào mối quan hệ giữa **business partner (BP)**, **material master**, **điều kiện và mã thuế trên chứng từ**, và bút toán kế toán liên quan trong SAP ERP/SAP S/4HANA.

Người học cần phân biệt được:

1. **Định danh thuế của đối tác** (tax number/tax ID) với **phân loại thuế của khách hàng** (customer tax classification) và các thông tin thuế riêng của nhà cung cấp.
2. **Phân loại thuế vật tư** với **tax code**, **tax condition** và **thuế suất** của giao dịch.
3. Cách thông tin thuế đi từ dữ liệu chủ/thiết lập nghiệp vụ đến chứng từ **SD, MM, FI**, và khi nào dữ liệu có thể được xác định lại.
4. Cách đối soát **tax base, tax amount, account key/G/L, document currency, local currency** và báo cáo thuế.
5. Cách truy nguồn sai lệch giữa dữ liệu chủ, chứng từ mua/bán và bút toán; thiết kế ca kiểm thử thay đổi phân loại, loại giao dịch và ngày hiệu lực.

**Phạm vi pháp lý:** Thuế suất, đối tượng chịu thuế, miễn thuế, khấu trừ, hóa đơn điện tử và thời điểm ghi nhận khác nhau theo **quốc gia, ngành, hàng hóa, kỳ hiệu lực và điều kiện của từng giao dịch**. Tất cả mã, thuế suất và số liệu trong bài chỉ là **giả định đào tạo**; không dùng làm kết luận về luật thuế đang áp dụng. SAP là công cụ tính và ghi nhận theo cấu hình; quyết định pháp lý cần được bộ phận thuế/tài chính xác nhận.

## 2. Mô hình ba lớp dữ liệu và một lớp cấu hình

### 2.1. Ba lớp thông tin trong giao dịch

| Lớp | Đối tượng thường gặp | Dữ liệu liên quan | Ý nghĩa |
|---|---|---|---|
| **Đối tác** | Customer, supplier, BP và các role liên quan | Tax number/tax ID, quốc gia, địa chỉ, customer tax classification, withholding tax data khi áp dụng | Ai mua/bán, tình trạng và vai trò thuế của họ |
| **Vật tư/dịch vụ** | Material master, service item, product tax classification | Loại sản phẩm, phân loại thuế theo quốc gia/điều kiện, material group, các thuộc tính dùng xác định thuế | Hàng/dịch vụ nào đang được giao dịch |
| **Giao dịch** | Sales order, billing, PO, supplier invoice, FI document | Công ty bán/mua, nơi giao/nhận, ngày giao dịch, điều kiện giao hàng, tax code, tax condition, tax base, currency | Tại thời điểm đó giao dịch phải chịu cách xử lý thuế nào |

Lớp thứ tư là **cấu hình và dữ liệu điều kiện**: tax procedure theo quốc gia, condition type/access sequence/condition record, tax codes, tax rates và account determination. Thiếu lớp này, dữ liệu BP và material không tự biến thành tỷ lệ thuế.

~~~mermaid
flowchart LR
    A[Business partner: tax ID, phân loại/địa điểm] --> D[Ngữ cảnh chứng từ]
    B[Material/service: phân loại thuế] --> D
    C[Ngày, công ty, nơi giao, loại giao dịch] --> D
    E[Tax procedure / condition records / tax code / account mapping] --> F[Xác định và tính thuế]
    D --> F
    F --> G[Tax base, rate, amount trên chứng từ]
    G --> H[Billing / Supplier invoice / FI posting]
    H --> I[Tax G/L, sổ chi tiết, báo cáo đối soát]
~~~

Sơ đồ cho thấy **tax rate không thể kết luận chỉ từ mã số thuế của đối tác hoặc một trường trên material**. Với SAP SD, thuế có thể được tìm thông qua pricing condition và tổ hợp các tax classifications, quốc gia, điều kiện và dữ liệu định giá. Với mua hàng hoặc FI, tax code của dòng chứng từ thường đóng vai trò trung tâm; cơ chế đề xuất tax code tùy cấu hình và nguồn dữ liệu của doanh nghiệp.

### 2.2. Phân biệt các trường thường bị gọi chung là “mã thuế”

| Tên | Chức năng | Ví dụ minh họa | Nhầm lẫn hay gặp |
|---|---|---|---|
| **Tax number / Tax ID** | Định danh người nộp thuế hoặc mã đăng ký theo cơ quan thuế | MST đối tác trong BP | Không phải mã hai ký tự để nhập ở FI |
| **Customer tax classification** | Chỉ báo cách phân loại khách hàng trong xác định thuế bán hàng | Nhóm chịu thuế/miễn theo quy tắc quốc gia | Không tự mang một thuế suất cố định |
| **Material tax classification** | Phân loại hàng/dịch vụ phục vụ xác định thuế | Nhóm hàng chịu thuế/không chịu thuế | Không thay được condition record hay luật hiệu lực |
| **Tax code** | Mã nghiệp vụ thuế được dùng khi ghi nhận/tính thuế trong FI/MM và nhiều luồng tích hợp | V1 – mã giả định cho VAT đầu vào; O1 – mã giả định cho VAT đầu ra | Không phải tax ID của công ty hay supplier |
| **Tax condition** | Điều kiện trong pricing, ví dụ điều kiện thuế đầu ra ở SD | MWST trong quy trình SD thường gặp | Không mặc nhiên là một dòng FI đã ghi sổ |
| **Tax procedure** | Tập quy tắc xác định cơ sở thuế, tính thuế và account keys theo cấu hình địa phương | Procedure được gán cho quốc gia | Không đồng nghĩa thuế suất ở mọi loại chứng từ |
| **Withholding tax** | Thuế khấu trừ tại nguồn theo đối tác và nghiệp vụ thanh toán/hóa đơn | Khấu trừ theo type/code đã cấu hình | Không thay trực tiếp VAT đầu vào/đầu ra |

Trong SAP S/4HANA, BP là đối tượng trung tâm quản lý thông tin đối tác; dữ liệu cụ thể còn gắn **role** và cấp tổ chức như **company code**, **sales area** hoặc **purchasing organization**. Một BP có thể vừa là customer vừa là supplier; phải kiểm tra **đúng role và đúng organizational view**, không suy chỉ từ màn hình tổng quan BP.

## 3. Thiết lập dữ liệu chủ đối tác liên quan thuế

### 3.1. Customer / BP trong luồng bán hàng SD

Người làm SAP Functional nên kiểm tra ít nhất:

- **Định danh pháp lý:** tax numbers/tax registration, loại số thuế, quốc gia, địa chỉ có hiệu lực, tổ chức/pháp nhân liên quan. Hãy xác thực với nguồn hồ sơ hợp lệ; không chỉnh tax ID chỉ để tạo ra tax rate mong muốn.
- **Partner functions:** sold-to, ship-to, bill-to và payer có thể khác nhau. Nơi gửi/nhận hàng và đối tác được dùng xác định thuế phụ thuộc logic pricing/tax determination đã thiết lập.
- **Sales area view:** customer tax classification theo sales organization, distribution channel, division và quốc gia áp dụng khi hệ thống dùng cơ chế đó.
- **Company code view:** reconciliation account, payment terms, hạch toán và các thuộc tính FI liên quan; không trộn với sales tax classification.
- **Tình trạng miễn/ưu đãi nếu có:** tài liệu, ngày hiệu lực và quy tắc phê duyệt nghiệp vụ; một giấy xác nhận hết hạn không nên làm thay đổi thuế suất một cách âm thầm.

**Ví dụ:** cùng material M-01, khách hàng C-DOM có classification chịu thuế còn C-EX có classification phục vụ giao dịch thuộc trường hợp miễn/thuế suất khác theo điều kiện hợp lệ. Kết quả thuế chỉ được xác định khi biết **loại giao dịch, quốc gia, nơi giao, chứng từ và condition records**. Không được kết luận “khách hàng nước ngoài luôn có thuế suất 0%”.

### 3.2. Supplier / BP trong mua hàng MM và FI

Với supplier, nên đối chiếu tax ID, địa chỉ, nước cư trú, thông tin thanh toán, role nhà cung cấp, company code và purchasing organization. **Thuế VAT đầu vào của hóa đơn mua thường được kiểm soát bởi tax code, tax base và quy tắc invoice verification/FI**, không đơn giản là lấy customer tax classification của supplier.

Thuế khấu trừ tại nguồn (*withholding tax*) có thể đòi **withholding tax type/code**, trạng thái subject to withholding, thông tin miễn/giảm và thời điểm khấu trừ trên các cấp dữ liệu supplier/company code và chứng từ. Đây là **chuỗi xác định riêng**; một supplier có tax ID đầy đủ vẫn có thể bị áp dụng withholding tax tùy luật và cấu hình.

**Kiểm soát dữ liệu chủ:** định nghĩa rõ ai có quyền thay tax ID, tax classification, withholding tax status và cần những bằng chứng nào. Khi đổi master, lưu lịch sử thay đổi và kiểm tra chứng từ đang mở; không tự giả định thay đổi master sẽ cập nhật lại tất cả chứng từ đã tạo.

## 4. Phân loại thuế ở vật tư và dịch vụ

Trong quy trình bán hàng, material master có thể mang **tax classification theo quốc gia và loại thuế**, được dùng cùng dữ liệu khách hàng và logic pricing để xác định tax condition. Người dùng nên kiểm tra **sales-related tax data** đúng material, sales organization/cấu hình liên quan và ngày hiệu lực của thông tin.

| Trường hợp | Câu hỏi kiểm chứng | Rủi ro |
|---|---|---|
| Vật tư thành phẩm | Phân loại thuế theo thị trường có khớp loại sản phẩm thực tế? | Billing xác định sai điều kiện thuế |
| Dịch vụ | Item được quản lý bằng material/service master hay text/item category khác? | Giả định sai rằng mọi dịch vụ dùng cùng material tax class |
| Hàng khuyến mại/trả lại | Giao dịch dùng item category/pricing khác hay tham chiếu chứng từ gốc? | Tax base và điều kiện thuế không theo chính sách |
| Vật tư mới/đổi công năng | Đã gán đúng classification cho nước bán và tổ chức liên quan? | Giá bán đúng nhưng thuế chưa xác định/ra 0 bất thường |
| Bộ hàng/composite/kit | Thuế tính ở header hay item; các cấu phần có chính sách riêng? | Nhầm thuế trên bộ hàng với thuế của thành phần |
| Mua vật tư | Tax code PO/IR được đề xuất từ nguồn nào (info record, chứng từ tham chiếu, cấu hình)? | Dùng tax classification của SD để suy tax code mua hàng |

**Điểm phân biệt:** material tax classification có thể tham gia **xác định điều kiện thuế đầu ra ở SD**, nhưng **tax code trên hóa đơn nhà cung cấp** thường cần được kiểm tra riêng theo loại thuế đầu vào, công ty và quy định nghiệp vụ. Việc nhập một giá trị “chịu thuế” trong material **không đảm bảo** toàn bộ PO và invoice tự dùng tax code đúng.

## 5. Chuỗi xác định thuế ở bán hàng: SD → FI

### 5.1. Trước khi phát hành hóa đơn

Quy trình minh họa:

~~~mermaid
flowchart TD
    A[Customer master & partner functions] --> D[Sales order item + pricing]
    B[Material master & tax classification] --> D
    C[Sales org, ship-from/ship-to, date, tax condition records] --> D
    D --> E[Pricing xác định tax condition]
    E --> F[Delivery / Goods issue khi có]
    F --> G[Billing document]
    G --> H[FI: doanh thu, phải thu, thuế đầu ra]
~~~

1. **Sales order:** người bán tạo đơn, hệ thống xác định pricing (giá, chiết khấu, phụ phí, tax condition) theo dữ liệu và điều kiện tại thời điểm tính. Một số tình huống tax condition có thể được xác định lại ở billing tùy **pricing type, copy control, ngày định giá và cấu hình**.
2. **Delivery/PGI:** thể hiện logistics và có thể ghi giá vốn/tồn kho; **PGI đơn thuần không đồng nghĩa đã xuất hóa đơn hoặc phát sinh thuế đầu ra**.
3. **Billing:** xác định tax base/tax amount của hóa đơn và chuyển sang hạch toán FI khi billing được post/transfer thành công theo cấu hình. Cần đọc cả billing và accounting document.

Tên condition tax thường gặp ở SD là **MWST** trong những cấu hình sử dụng condition technique; tên condition type, access sequence, tax condition records, calculation schema và việc tính ở header/item **có thể khác theo hệ thống**. Doanh nghiệp phải dùng cấu hình thực tế thay vì giả định mọi môi trường đều có cùng khóa truy xuất.

### 5.2. Những trường cần kiểm ở billing

| Nhóm | Thông tin tối thiểu | Ý nghĩa |
|---|---|---|
| Header | Billing type, sales organization, company code, billing date, currency, payer | Xác định pháp nhân, kỳ, chứng từ và tiền tệ |
| Parties | Sold-to, ship-to, bill-to, payer, quốc gia/địa chỉ liên quan | Tránh đọc nhầm BP và điều kiện giao dịch |
| Item | Material, quantity, UoM, sales unit, item category | Kiểm tra đối tượng, lượng, giao dịch chịu thuế |
| Pricing | Net value, discounts, surcharges, freight, tax condition/rate/value | Đối soát **tax base** và cách tính |
| Tax | Tax code khi có, tax classification, tax jurisdiction theo cấu hình | Truy quy tắc và điều kiện xác định |
| Accounting | Accounting document, A/R, revenue G/L, output tax G/L, tax amount | Chứng minh thuế đã vào FI |

**Ví dụ kiểm soát:** sales order dự kiến thuế 10% nhưng billing ra 0% thì không sửa số thuế ở dòng FI trước. Hãy kiểm tra billing có tính lại pricing hay không, BP/ship-to/material/condition record tại **thời điểm hóa đơn**, sau đó mới xác định đây là nghiệp vụ hợp lệ hay lỗi cấu hình/dữ liệu.

### 5.3. Chiết khấu, vận chuyển và trả hàng

Thuế dựa trên **cơ sở tính thuế** theo luật và cấu hình, có thể chịu tác động của discount, freight hoặc phụ phí. Công thức minh họa khi các khoản đều thuộc cùng mức thuế:

~~~text
Tax base = Giá trị hàng chịu thuế - Chiết khấu được phép trừ
           + Phụ phí/vận chuyển phải tính vào cơ sở thuế
Tax amount = Tax base × Thuế suất áp dụng
Gross receivable = Tax base + Tax amount + Khoản khác theo chính sách
~~~

Không gán mặc định mọi freight vào VAT base; phải xét điều kiện pháp lý và pricing procedure. Với **returns/credit memo**, đối chiếu chứng từ gốc, lý do điều chỉnh, quantity/value và tax treatment trong kỳ, không mặc nhiên dùng tax classification của master hiện tại để “ghi đè” thuế lịch sử.

## 6. Chuỗi xác định thuế ở mua hàng: MM → FI

### 6.1. Từ purchase order đến supplier invoice

| Bước | Dữ liệu cần xem | Tác động thuế và kế toán |
|---|---|---|
| **Purchase requisition/PO** | Supplier, company code, plant, item, tax code khi có, giá, currency, account assignment | Tax code có thể được đề xuất/nhập và dùng để dự kiến thuế; chưa chứng minh thuế đầu vào thực tế |
| **Goods receipt (GR)** | PO reference, material, quantity, stock type, posting date | Thường ghi hàng tồn/chi phí và GR/IR; việc ghi VAT tại GR phụ thuộc thiết kế, không mặc định |
| **Supplier invoice (IR)** | Invoice date, tax date khi áp dụng, tax code từng dòng, tax base, tax amount, supplier tax ID | Xác nhận hạch toán invoice, VAT input theo quy tắc; xử lý chênh lệch |
| **Payment** | Clearing, discount, withholding tax khi áp dụng | Thanh toán và thuế khấu trừ tại nguồn có thể phát sinh theo cấu hình |

Trong môi trường GUI có thể gặp **ME21N/ME23N** cho PO, **MIGO** cho goods movement, **MIRO** cho logistics invoice verification, hoặc app Fiori tương đương. Với hóa đơn FI trực tiếp không theo PO có thể có chức năng nhập supplier invoice khác. Đường dẫn và trường của từng ứng dụng phụ thuộc phiên bản.

**Lưu ý:** Để xác định thuế đầu vào có được khấu trừ, không chỉ xem dòng VAT của invoice. Phải xét **quy định, chứng từ hợp lệ, tính chất sử dụng của đầu vào, trạng thái hóa đơn và kỳ ghi nhận**. Tax code không khấu trừ (*non-deductible*) có thể khiến một phần/toàn bộ thuế được cộng vào chi phí hoặc nguyên giá theo cấu hình.

### 6.2. Đối chiếu PO với hóa đơn nhà cung cấp

Checklist cho mỗi dòng:

1. **Supplier ID và tax ID:** hóa đơn có đúng đối tác hợp đồng, tên pháp nhân và thông tin thuế bắt buộc không?
2. **Material/service và account assignment:** đối tượng mua và loại chi phí có làm thay đổi chính sách thuế/khấu trừ?
3. **PO tax code vs. invoice tax code:** nếu khác, nguyên nhân là thay đổi luật, data entry, điều chỉnh hợp lệ hay lỗi?
4. **Tax base:** giá trị net theo đơn giá × số lượng, phụ phí/chiết khấu, chi phí không chịu thuế và rounding có được tính đúng?
5. **Document/posting/tax date và currency:** ngày có dẫn đến tax rate/FX rule khác không?
6. **FI document:** input tax G/L và vendor line có khớp invoice hay không? Có khoản non-deductible/withholding riêng không?

**Đối soát không chỉ bằng tax rate.** Hai hóa đơn cùng 10% có thể có tax base khác nhau do freight/discount hoặc dòng không được khấu trừ; cần xem **tax code, base và tax amount** ở từng item.

## 7. Thuế ở chứng từ FI trực tiếp và tác động ngoại tệ

Với chứng từ tài chính không qua SD/MM (chẳng hạn nhập chi phí dịch vụ trực tiếp), người dùng có thể nhập **tax code** trên dòng G/L hoặc dòng liên quan; hệ thống sử dụng **tax procedure, cấu hình tax code, account determination, tax base và phương pháp tính** để tính và ghi thuế theo nghiệp vụ. Tính năng nhập/tự tính thuế phụ thuộc transaction và cấu hình.

| Dữ liệu | Điểm cần đối soát |
|---|---|
| Company code/country | Tax procedure và cơ chế báo cáo thuế nào đang áp dụng? |
| G/L account và tax category | Tài khoản có cho phép/đòi tax code và có phù hợp chiều input/output? |
| Tax code | Loại đầu vào/đầu ra, tax rate/conditions, được khấu trừ hay không? |
| Tax base/amount | Có đúng giá trị net/gross và quy tắc làm tròn? |
| Posting date/tax date | Thuộc kỳ nào; chứng từ đến muộn có cần điều chỉnh? |
| Document/local/reporting currencies | Đã quy đổi số tax base và tax amount theo tỷ giá/ngày hợp lệ chưa? |
| Tax G/L và báo cáo | Tax line được ghi tài khoản nào; có nằm đúng phạm vi báo cáo? |

### 7.1. Không trộn tax code và tỷ giá

Thuế suất 10% là **tỷ lệ thuế**, còn tỷ giá 27.000 VND/EUR là **hệ số quy đổi tiền tệ**; hai dữ liệu có vai trò khác nhau. Một dòng taxable base **1.000 EUR**, tax rate giả định **10%**, và **tỷ giá minh họa 27.000 VND/EUR** cho kết quả trước làm tròn:

| Chỉ số | EUR, transaction currency | VND, local currency minh họa |
|---|---:|---:|
| Tax base | 1.000 | 27.000.000 |
| Tax amount | 100 | 2.700.000 |
| Gross amount | 1.100 | 29.700.000 |

Đây chỉ là ví dụ số học **1.000 × 10% = 100 EUR; 100 × 27.000 = 2.700.000 VND**. Hệ thống thực tế có thể áp dụng **ngày tỷ giá, exchange rate type, tax currency/reporting currency, cách tính net/gross và rounding** khác nhau theo country localization. Chênh lệch do quy đổi phải phân loại riêng với chênh lệch **tax classification/tax code**. Không kết luận “thuế suất sai” khi phần trăm đúng mà số VND khác vì hệ thống dùng ngày hoặc tỷ giá khác.

### 7.2. VAT và withholding tax là hai phép kiểm tra độc lập

Trong một hóa đơn dịch vụ có thể đồng thời có VAT và withholding tax. Nghiệp vụ và cơ sở tính của hai loại thuế cần kiểm tra riêng; withholding tax có thể được tính tại invoice hoặc payment tùy cấu hình và luật. Không lấy một tax code VAT làm bằng chứng chắc chắn rằng supplier đã được xử lý withholding tax đúng.

## 8. Ví dụ xuyên suốt: dữ liệu BP, material và thuế trên chứng từ mua–bán

### 8.1. Giả định và dữ liệu dùng chung

Công ty giả định **VN01** có plant **P01**, hạch toán và báo cáo quản trị bằng **VND**. Doanh nghiệp mua material **MAT-A** từ **SUP-10** và bán lại cho **CUS-20**. Hai BP có mã số thuế hợp lệ theo hồ sơ nội bộ; CUS-20 có phân loại khách hàng và MAT-A có phân loại sản phẩm tương ứng **giao dịch chịu thuế** theo condition records giả định. Hai mã **V1** (đầu vào) và **O1** (đầu ra) dưới đây chỉ là ký hiệu nội bộ minh họa.

Các giả định học tập:

- Thuế suất giả định **10%** cho cả giao dịch mua và bán; **không khẳng định đây là thuế suất pháp lý hiện hành** của bất kỳ hàng hóa, địa phương hoặc kỳ thuế nào.
- Toàn bộ thuế đầu vào trong ví dụ **đủ điều kiện khấu trừ**, không có VAT không được khấu trừ, withholding tax, chiết khấu, freight, return, import duty hoặc điều chỉnh thuế.
- Giá mua và giá bán là **giá chưa thuế**; các chứng từ phát sinh trong **cùng kỳ minh họa** và cùng đồng tiền VND; không có chênh lệch tỷ giá.
- Giá vốn hàng tồn kho được minh họa bằng **100.000 VND/EA**; giả định không có stock cũ, chênh lệch giá, chi phí mua bổ sung hoặc phương pháp đánh giá khác làm đổi giá đơn vị.
- PO nhập **100 EA MAT-A** giá **100.000 VND/EA**; bán **60 EA** giá **200.000 VND/EA**. Các lượng trên là độc lập giữa một **invoice mua đủ 100** và một **invoice bán 60**; không nhân VAT đầu vào theo 60 đã bán.

| Lớp | Giá trị minh họa | Bằng chứng cần xem |
|---|---|---|
| BP supplier | SUP-10; tax ID đã xác thực; purchasing/company-code views đầy đủ | Supplier master, invoice header |
| BP customer | CUS-20; customer tax classification phù hợp | Sales area/BP data, partner functions |
| Material | MAT-A; material tax classification phù hợp tại thị trường bán | Material sales-related tax data |
| Điều kiện tính thuế bán | Điều kiện xác định output tax giả định 10% | SD pricing/tax condition và bản ghi điều kiện |
| Giao dịch mua | Tax code giả định **V1**, input tax 10% | PO/MIRO, tax line |
| Giao dịch bán | Tax code giả định **O1** hoặc mapping tương đương từ condition, output tax 10% | Billing item/pricing, accounting transfer |

Một **tax ID đầy đủ không tự chứng minh BP được phép dùng 10%**, và **tax classification vật tư không chứng minh PO tự mang V1**. Chỉ khi đọc đủ dòng chứng từ và quy tắc điều kiện mới xác minh được kết quả.

### 8.2. PO → GR → supplier invoice → FI

Giá trị hóa đơn mua:

~~~text
Purchase quantity = 100 EA
Unit net price     = 100.000 VND
Net amount         = 100 × 100.000 = 10.000.000 VND
Input VAT giả định = 10% × 10.000.000 = 1.000.000 VND
Gross payable      = 10.000.000 + 1.000.000 = 11.000.000 VND
~~~

Các bút toán dưới đây là **sơ đồ hạch toán điển hình** khi nhận tồn và hóa đơn riêng, VAT được khấu trừ và tax posting tại supplier invoice. Tài khoản, thời điểm và debit/credit có thể khác khi thiết kế giá, hàng dịch vụ, mua theo tiêu thụ trực tiếp hoặc posting tự động khác:

| Sự kiện | Nợ (Dr) | Có (Cr) | Số tiền (VND) |
|---|---|---|---:|
| GR cho PO | Inventory | GR/IR clearing | 10.000.000 |
| Supplier invoice | GR/IR clearing | — | 10.000.000 |
| Supplier invoice | Input VAT | — | 1.000.000 |
| Supplier invoice | — | Vendor payable | 11.000.000 |

Kiểm tra cân bằng ở invoice: tổng **Nợ = 10.000.000 + 1.000.000 = 11.000.000**, tổng **Có = 11.000.000**. GR/IR của giao dịch này được đối ứng hết nếu hàng/hóa đơn khớp và không có điều chỉnh khác.

Với phần hạch toán input VAT, cần xác định FI tax item **1.000.000**, tax base **10.000.000**, mã V1, supplier và kỳ báo cáo. Nếu invoice đến thiếu mã thuế hoặc sử dụng mã non-deductible, số ghi Input VAT có thể khác; không chép sơ đồ trên thành bút toán bắt buộc.

### 8.3. Sales order → delivery/PGI → billing → FI

Giá trị bán:

~~~text
Sold quantity       = 60 EA
Unit net selling    = 200.000 VND
Net billing value   = 60 × 200.000 = 12.000.000 VND
Output VAT giả định = 10% × 12.000.000 = 1.200.000 VND
Gross receivable    = 12.000.000 + 1.200.000 = 13.200.000 VND
COGS minh họa       = 60 × 100.000 = 6.000.000 VND
~~~

| Sự kiện | Nợ (Dr) | Có (Cr) | Số tiền (VND) |
|---|---|---|---:|
| PGI 60 EA | Cost of goods sold | Inventory | 6.000.000 |
| Billing vào FI | Customer receivable | — | 13.200.000 |
| Billing vào FI | — | Revenue | 12.000.000 |
| Billing vào FI | — | Output VAT | 1.200.000 |

Hóa đơn bán phải cân bằng: **Nợ 13.200.000 = Có 12.000.000 + 1.200.000**. Kho còn lại **100 − 60 = 40 EA**, giá trị minh họa **40 × 100.000 = 4.000.000 VND**. Tổng giá trị hàng từ GR **10.000.000** được phân bổ thành COGS **6.000.000** và tồn cuối **4.000.000**, trước các điều chỉnh chi phí khác.

### 8.4. Đối soát thuế đầu vào–đầu ra nhưng không nhầm với nghĩa vụ thuế thực tế

| Chỉ số cho đúng ví dụ, cùng kỳ | VND |
|---|---:|
| Input tax trên supplier invoice (đủ điều kiện giả định) | 1.000.000 |
| Output tax trên sales billing | 1.200.000 |
| **Chênh lệch đầu ra trừ đầu vào** | **200.000** |

Phép tính **1.200.000 − 1.000.000 = 200.000 VND** chỉ là **chênh lệch minh họa từ hai giao dịch riêng lẻ**, chưa phải số thuế phải nộp cuối kỳ của pháp nhân. Kết quả thực tế còn phụ thuộc các giao dịch khác, điều chỉnh/credit memo, thời điểm ghi nhận, chứng từ hợp lệ, điều kiện khấu trừ, số dư chuyển kỳ và quy tắc luật áp dụng.

Điểm kiểm chứng liên phân hệ:

1. Mã vật tư/đối tác trên PO, GR, supplier invoice, sales order, delivery và billing khớp với nghiệp vụ gốc; **không yêu cầu cùng một BP ở đầu mua và đầu bán**.
2. Tax ID của SUP-10 và CUS-20 là **định danh**, còn V1/O1 là **mã thuế chứng từ**; hai loại dữ liệu phải được xác nhận riêng.
3. Input VAT thuộc hóa đơn **100 EA mua**, output VAT thuộc hóa đơn **60 EA bán**; không phân bổ 1.000.000 đầu vào thành 600.000 chỉ vì đã bán 60 EA khi kiểm tra tax document.
4. Giá vốn/tồn kho và thuế là hai lớp đối soát khác nhau; 6.000.000 COGS **không phải tax base của doanh thu** 12.000.000.
5. Các bút toán chỉ xuất hiện sau **posting** phù hợp; tạo PO hoặc sales order không đồng nghĩa đã phát sinh đầu vào/đầu ra trên FI.

## 9. Quy trình điều tra sai lệch thông tin thuế

Giả sử khách hàng khiếu nại hóa đơn đầu ra tính **0 VND** thay vì **1.200.000 VND** của ví dụ ở mục 8. Người làm SAP Functional cần **truy nguồn dữ liệu và nghiệp vụ**, không sửa ngay tax rate trên chứng từ đã post.

### 9.1. Chốt chứng từ và xác định sai ở lớp nào

Thu thập: company code, sales organization/purchasing organization, material/service, customer/supplier, business partner roles, tax ID, billing/invoice number, tax code, tax condition, tax base, document/posting date, currency, FI document number và trạng thái phát hành. Phân biệt:

| Kết quả quan sát | Điều có thể sai | Kiểm tra đầu tiên |
|---|---|---|
| Tax ID trên hóa đơn không đúng | BP tax number, role đối tác, địa chỉ xuất hóa đơn, mapping e-invoice | BP master, bill-to/payer và invoice partner snapshot |
| Sales order tính 10%, billing ra 0% | Repricing/copy control, tax classification, địa điểm, condition records, date | Pricing analysis ở order **và** billing |
| Cùng customer/material nhưng hai hóa đơn có thuế khác | Khác ship-to, quốc gia, loại giao dịch, ngày, item category, thay đổi rule | So từng yếu tố transaction context, không chỉ customer/material |
| Không tìm thấy điều kiện thuế | Thiếu condition record hoặc khóa truy xuất không khớp; tax classification sai | Pricing log/access sequence và validity |
| Condition tax đúng nhưng FI tax line thiếu | Lỗi chuyển accounting, posting block, cấu hình account determination | Billing accounting status, posting log, FI document |
| Tax amount đúng, G/L thuế sai | Account key/tax account determination hoặc mapping báo cáo | FI tax line, G/L, tax account customizing |
| PO đề xuất mã thuế khác invoice | Mã đề xuất sai, invoice line bị thay, thay đổi nghiệp vụ hoặc kỳ | PO item, invoice tax code, source/default logic |
| Tax base nhỏ hơn net price × quantity | Discount, freight treatment, item không chịu thuế, rounding | Pricing elements, invoice item detail |
| Tax amount VND khác dù 10% đúng | Exchange rate/date, rounding, currency fields | Document/local currency tax lines và exchange configuration |
| Hóa đơn bị hủy nhưng báo cáo còn thuế | Chứng từ đảo, ngày kế toán/kỳ thuế, báo cáo chưa lọc reversal | Original and reversal documents, report cutoff |
| VAT đầu vào không nằm ở tài khoản khấu trừ | Non-deductible code, tài khoản hạch toán, mức phân bổ | Tax code/procedure, FI tax line, asset/expense posting |

### 9.2. Truy vết đầy đủ theo hai chuỗi

**Nếu sai ở bán hàng:**

1. Kiểm tra **BP customer**, sold-to/ship-to/bill-to/payer, tax number, customer tax classification và org view có hiệu lực.
2. Kiểm tra **material sales tax classification** theo quốc gia/sales org và item category.
3. Xem **pricing analysis** tại sales order và billing: điều kiện thuế nào được tìm, theo trường khóa nào, thời hạn và rate/value ra sao.
4. Kiểm tra thay đổi từ order sang billing: repricing type, billing date, địa điểm giao hàng, returns/credit memo reference.
5. Đọc billing posting status, accounting document, tax base, tax code, output tax G/L và kỳ kế toán.

**Nếu sai ở mua hàng hoặc FI:**

1. Kiểm tra **supplier BP/tax ID**, company code, purchasing organization, withholding tax data khi có.
2. So tax code **PO item → supplier invoice item → FI tax line**; xác minh sự thay đổi có phê duyệt.
3. Đối chiếu amount net, tax base, tax rate, gross, discount, freight và currency/FX.
4. Kiểm tra input VAT deductible/non-deductible, tax account và account determination.
5. Đối chiếu GR/IR, vendor balance, FI document và báo cáo thuế; xử lý dấu hiệu đảo hoặc post sai kỳ.

### 9.3. Phân loại nguyên nhân và xử lý đúng phạm vi

| Nguyên nhân gốc | Hướng xử lý phù hợp | Không nên làm |
|---|---|---|
| Tax ID BP bị sai | Cập nhật master sau xác minh pháp lý, xem nhu cầu điều chỉnh hóa đơn theo quy trình | Đổi tax classification để che tax ID |
| Classification customer/material sai | Chỉnh master có hiệu lực được duyệt, kiểm thử xác định lại thuế | Đổi trực tiếp chứng từ đã post mà không có trail |
| Condition record thiếu/sai | Điều chỉnh record/rate/date/combination theo phê duyệt cấu hình và nghiệp vụ thuế | Dùng một condition toàn cục 0% để hết lỗi |
| PO/IR tax code sai | Sửa chứng từ chưa post hợp lệ hoặc xử lý reversal/correction cho chứng từ đã post | Tạo bút toán thuế rời không truy ngược invoice |
| G/L/account determination sai | Phân tích FI tax posting và cấu hình tài khoản, quy trình chuyển đổi/bút toán điều chỉnh được phê duyệt | Thay tax code cho toàn bộ vật tư khi lỗi chỉ là G/L |
| Tax base sai do pricing | Sửa giá/chiết khấu/điều kiện nghiệp vụ và chứng từ theo quy trình | Sửa phần trăm thuế để bù sai giá |
| Lỗi currency/rounding | Chốt exchange rate/date và rounding logic, xử lý delta theo chính sách | Coi tỷ giá là một tax classification mới |
| Thiếu hồ sơ miễn/khấu trừ | Làm rõ quyền lợi pháp lý, thời hạn, chứng từ hợp lệ rồi xác định treatment | Giả định mã master “exempt” đủ căn cứ pháp lý |

**Nguyên tắc sửa chứng từ đã ghi sổ:** cần giữ lịch sử, reference của hóa đơn gốc/credit/cancel/reversal, quyết định người có thẩm quyền và tác động đến kê khai hoặc hóa đơn điện tử theo quy định. Thay master data **không tự động sửa số thuế và G/L của FI document đã hạch toán**.

## 10. Bộ ca kiểm thử chức năng (UAT) cho liên kết thuế

Các ca test dưới đây cần một **tax matrix giả định được bộ phận thuế duyệt** và có dữ liệu test nhất quán. Đừng dùng thuế suất hoặc mã tax code của bảng ví dụ như luật pháp hay cấu hình chuẩn của mọi SAP landscape.

| ID | Dữ kiện thiết lập | Hành động | Kết quả cần kiểm tra |
|---|---|---|---|
| **TAX-01** | BP CUS-20 và MAT-A thuộc trường hợp chịu thuế, condition hợp lệ | Tạo sales order, billing | Tax condition/rate/base xác định đúng, accounting tax line khớp |
| **TAX-02** | Thay customer tax classification được duyệt, tạo chứng từ **mới** | Tạo order mới sau thay đổi | Tax determination theo trạng thái master/condition có hiệu lực, có change log |
| **TAX-03** | Material bán ở hai thị trường có phân loại khác | Tạo hai giao dịch theo địa điểm hợp lệ | Điều kiện thuế tương ứng; xác minh ship-to, country, date |
| **TAX-04** | Thiếu condition record cho tổ hợp áp dụng | Pricing order/billing | Log cho biết thiếu điều kiện; cơ chế block/cảnh báo đúng policy |
| **TAX-05** | Supplier invoice 100 EA, net 10 triệu, mã V1 giả định | Post invoice | VAT đầu vào 1 triệu và vendor gross 11 triệu; FI cân bằng |
| **TAX-06** | Mua item không đủ điều kiện khấu trừ theo ma trận test | Nhập supplier invoice | Tax amount và phân bổ chi phí/asset/input tax theo non-deductible tax code |
| **TAX-07** | Dòng G/L FI trực tiếp, tax code hợp lệ | Post FI invoice | Tính đúng tax base/tax amount, tài khoản và balancing |
| **TAX-08** | Hai chứng từ có cùng rate nhưng khác ngày tỷ giá | Post ngoại tệ trong môi trường test | Tax in document/local currency theo rate/date/rounding thiết lập |
| **TAX-09** | Hóa đơn đã post rồi có credit memo/cancellation hợp lệ | Tạo chứng từ tham chiếu/hủy | Accounting reversal, tax lines và báo cáo kỳ tương ứng |
| **TAX-10** | BP supplier có withholding tax data theo ma trận test | Invoice và payment theo configured trigger | VAT và withholding tax được xác định/ghi nhận độc lập, không đếm đôi |
| **TAX-11** | Dữ liệu BP thay đổi sau khi hóa đơn cũ đã post | Xem invoice cũ và tạo invoice mới | Chứng từ cũ giữ historical data; chứng từ mới theo effective configuration |
| **TAX-12** | Billing có condition thuế đúng nhưng lỗi accounting transfer | Xem billing/accounting status | Lỗi được phát hiện; không đánh dấu “tax FI đã ghi nhận” khi chưa có chứng từ FI |

Với mỗi ca lưu **BP/material snapshot, org scope, transaction date, effective condition/tax code, expected tax base/rate/amount, actual pricing/FI tax line, document IDs, log và người xác nhận**. Một kết quả “tax amount đúng” chưa đủ PASS nếu **mã thuế, tài khoản, kỳ, đối tác hoặc chứng từ tham chiếu** sai.

## 11. Bài thực hành tự đối chiếu

Doanh nghiệp giả định **VN02** nhập **50 EA MAT-M** từ supplier **S-01** với giá net **80.000 VND/EA** và bán **30 EA** cho customer **C-01** với giá net **150.000 VND/EA**. BP có thông tin định danh hợp lệ, C-01 và MAT-M có tax classifications theo chính sách giả định. Tại thời điểm giao dịch, tax matrix test áp dụng **10% VAT đầu vào và 10% VAT đầu ra**, **toàn bộ VAT đầu vào được phép khấu trừ**, không có stock cũ, chiết khấu, freight, phí bổ sung, chênh lệch tỷ giá, scrap hoặc thuế khác. Các giao dịch ở **cùng một kỳ minh họa**, đồng tiền VND; giá vốn minh họa bằng 80.000 VND/EA.

**Yêu cầu:**

1. Tính **net purchase, input VAT, gross supplier invoice** và các dòng đối ứng chủ yếu ở hạch toán invoice theo giả định GR/IR.
2. Tính **net billing, output VAT, gross receivable, COGS và ending inventory** sau bán 30 EA.
3. Tính **chênh lệch output tax − input tax** trong đúng hai chứng từ và giải thích vì sao đây **chưa chắc là nghĩa vụ thuế thực tế**.
4. Nếu sales order có tax condition 10% nhưng billing tính 0%, nêu ít nhất **bốn vị trí** cần đối soát trước khi yêu cầu sửa chứng từ.
5. Việc customer có tax ID và material được gán một tax classification có đủ để suy ra tax rate của mọi giao dịch không? Vì sao?

<details>
<summary>Đáp án và phép đối chiếu</summary>

1. Mua 50 × 80.000 = **4.000.000 VND** net; input VAT = **400.000 VND**; payable gross = **4.400.000 VND**. Sau GR minh họa Dr Inventory 4.000.000 / Cr GR/IR 4.000.000; invoice Dr GR/IR 4.000.000, Dr Input VAT 400.000 / Cr Vendor 4.400.000.
2. Bán 30 × 150.000 = **4.500.000 VND** net; output VAT = **450.000 VND**; gross receivable = **4.950.000 VND**. Giá vốn = 30 × 80.000 = **2.400.000 VND**; tồn cuối = (50 − 30) × 80.000 = **1.600.000 VND**. Billing Dr A/R 4.950.000 / Cr Revenue 4.500.000, Cr Output VAT 450.000.
3. Chênh minh họa = 450.000 − 400.000 = **50.000 VND**. Số thực tế còn các giao dịch/điều chỉnh khác, điều kiện chứng từ, thời điểm khấu trừ và quy định pháp lý.
4. Kiểm tra **(i)** customer BP/classification và partner functions; **(ii)** material tax classification; **(iii)** pricing condition records, tax procedure, hiệu lực và pricing log; **(iv)** khác biệt từ order sang billing như copy control, pricing date, ship-to/transaction context; **(v)** tax code và billing accounting/FI status nếu áp dụng.
5. **Không.** Tax ID là định danh, classification chỉ là một yếu tố đầu vào. Tax determination cần loại giao dịch, nơi giao, quốc gia, ngày hiệu lực, tax condition/tax code và cấu hình liên quan; các trường hợp miễn, xuất khẩu, chuyển hàng, dịch vụ hoặc non-deductibility có quy tắc riêng.

</details>

## 12. Checklist kiểm soát dữ liệu thuế đầu cuối

- [ ] **Business partner** đúng role và org view; tax ID, địa chỉ và trạng thái pháp lý đã được xác nhận.
- [ ] **Customer tax classification** và partner functions dùng trong SD được kiểm tra ở đúng sales area và giao dịch.
- [ ] **Material/service tax classification** đúng quốc gia, sản phẩm và hiệu lực; item/category đặc biệt được xem xét.
- [ ] **Tax procedure, condition records, tax code và account determination** được quản lý theo phân quyền và thời gian hiệu lực.
- [ ] **PO/IR** có mã thuế, tax base, input tax, vendor line và trạng thái khấu trừ nhất quán.
- [ ] **Sales order/billing** có pricing và tax conditions phù hợp; billing truyền accounting thành công.
- [ ] **FI tax line** đối soát được với VAT input/output G/L và tài khoản A/R, A/P, revenue, inventory, expense.
- [ ] **Tax amount = tax base × rate** theo cách làm tròn và trường hợp không áp dụng khác được cấu hình; không suy thuế suất chỉ từ tax ID.
- [ ] **Document/local currency**, tỷ giá/ngày quy đổi và kỳ kê khai được kiểm riêng với phân loại thuế.
- [ ] Các giao dịch **exempt/zero/reverse charge/withholding/non-deductible** chỉ được dùng khi đúng điều kiện pháp lý đã xác nhận.
- [ ] Sau thay đổi master hoặc rule, có **change log, UAT và kiểm tra chứng từ đang mở**; chứng từ đã post giữ vết correction/reversal.
- [ ] Chênh lệch liên phân hệ **SD–MM–FI/CO** truy được bằng document flow, pricing analysis, material/accounting documents và báo cáo thuế.

Một thiết kế thuế SAP tốt cho phép giải thích được **vì sao đối tác này, mặt hàng này, trong giao dịch này và tại thời điểm này lại có mức thuế, cơ sở tính và tài khoản thuế tương ứng**. Khi thông tin thuế sai, người làm SAP Functional cần tìm đúng lớp **BP, material, transaction hay cấu hình**, rồi xác minh chứng từ và bút toán FI trước khi xác nhận kết quả sửa.
