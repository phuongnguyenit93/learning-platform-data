# Phân tích sai giá, sai thuế, sai tiền tệ hoặc sai account assignment

## 1. Bối cảnh và mục tiêu học tập

Trong quy trình SAP, một sai lệch tiền trên báo cáo có thể bắt đầu từ **điều kiện giá** của đơn mua/đơn bán, **tax code** của hóa đơn, **tỷ giá** tại ngày hạch toán hoặc **đối tượng nhận chi phí** trên chứng từ. Triệu chứng thường chỉ xuất hiện ở bước cuối: hóa đơn có tổng tiền không khớp PO, FI ghi Nợ/Có sai tài khoản, CO không thấy chi phí, doanh thu trên SD khác sổ cái, hoặc giá trị tồn kho khác dự kiến. Chỉ nhìn vào tổng tiền hoặc sửa trực tiếp một bút toán FI chưa đủ để kết luận.

Đây là bài thuộc chương **Chẩn đoán sai lệch**, trong phạm vi **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu **dữ liệu chủ, chứng từ và bút toán giữa các phân hệ** để xác định nguyên nhân. Mục tiêu là phân biệt **sai giá (pricing/valuation)**, **sai thuế (tax)**, **sai tiền tệ (currency/FX)** và **sai account assignment (G/L hoặc đối tượng CO)** bằng chứng từ và phép tính có thể tái hiện.

Sau bài học, người học có thể:

1. Xác định **đúng giá trị nào đang lệch**: unit price, net amount, tax base, tax amount, gross amount, local currency amount, hoặc G/L/CO receiver.
2. Đọc đường đi của chứng từ từ **MM/SD/PP** đến **FI/CO**, phân biệt lỗi dữ liệu chủ, cấu hình và thao tác giao dịch.
3. Tính lại số tiền theo cùng **quantity, UoM, pricing unit, discount, tax, currency, rate, date và rounding** với hệ thống.
4. Nhận diện sự khác biệt hợp lệ giữa **giá mua và giá tồn kho**, **giá bán và doanh thu kế toán**, **document currency và local/group currency**.
5. Chọn phương án sửa ở **chứng từ nguồn hoặc cấu hình/dữ liệu chủ**, giữ chứng cứ và kiểm thử hồi quy, thay vì tạo một journal “bù” không kiểm soát.

> **Phạm vi và lưu ý:** Ví dụ chủ yếu theo nghiệp vụ phổ biến trên SAP S/4HANA, có tham khảo cách gọi truyền thống của SAP GUI. Giao dịch, ứng dụng Fiori, condition type, movement type, tax procedure, account determination, Material Ledger và các thuộc tính dữ liệu phụ thuộc phiên bản và thiết kế doanh nghiệp. **Thuế suất trong bài chỉ là số giả định tính toán** (không phải khẳng định mức thuế pháp lý đang có hiệu lực tại Việt Nam). Không sử dụng ví dụ để tự thay đổi thuế/tỷ giá hoặc mở kỳ hạch toán trên hệ thống thật.

## 2. Bốn loại sai lệch: cùng một hóa đơn nhưng khác nguyên nhân

### 2.1. Bóc tách tổng tiền thành các lớp

Một hóa đơn mua/bán đơn giản có thể được diễn giải:

\[
\text{Giá trị trước thuế (Net)}
=\sum_i\left(Q_i\times P_i-\text{chiết khấu}_i+\text{phụ phí}_i\right)
\]

\[
\text{Tax Amount}
=\sum_j\left(\text{Tax Base}_j\times\text{Tax Rate}_j\right)
\quad\text{(sau quy tắc làm tròn/thuế áp dụng)}
\]

\[
\text{Gross Amount}=\text{Net Amount}+\text{Tax Amount}.
\]

Đó là **công thức minh họa**, không phải quy định xử lý tất cả loại thuế. Trong thực tế, chiết khấu có thể được tính trước/sau một số điều kiện, thuế có thể được tính theo nhiều cơ sở hoặc công thức đặc thù, planned delivery costs có thể làm thay đổi giá trị định khoản, và chứng từ hủy/hoàn có dấu ngược. Phải truy **pricing/tax procedure và từng condition thực được chọn** thay vì chỉ dùng công thức tổng quát.

| Loại sai lệch | Triệu chứng | Nguồn dữ liệu và điểm kiểm tra |
|---|---|---|
| **PRICE** | Unit price/net amount khác PO, contract, sales quotation, invoice hoặc inventory value | Pricing conditions, validity, price unit, scale, discount/surcharge, quantity/UoM, vật tư valuation |
| **TAX** | Tax code, tax base, rate, tax amount hoặc tài khoản thuế sai | Country/tax procedure, tax code, BP/material tax classification, tax determination, posting |
| **CURRENCY** | Đúng USD nhưng sai VND, khác group currency, tỷ giá/ngày khác dự kiến | Document/local/group currency, rate type/date, quotation factor, exchange rate, ledger/currency type |
| **ACCOUNT_ASSIGNMENT** | Số tiền đúng nhưng vào sai G/L, cost center, internal order, asset, WBS, profit center | Account assignment category, master object, OBYC/VKOA/other account determination, substitutions/validations |

**Một giao dịch có thể mắc nhiều lỗi đồng thời.** Chẳng hạn sai đơn giá khiến **net amount** sai, từ đó **tax base và tax amount** sai theo; nhưng điều này **không chứng minh tax rate sai**. Một chứng từ USD được post theo tỷ giá khác có thể làm **VND amount** khác trong khi **USD net và tax amount vẫn đúng**. Phải bóc tách *nguyên nhân gốc* với *hệ quả*.

### 2.2. Đừng gộp các khái niệm giá

| Giá trị | Định nghĩa nghiệp vụ | Không được đánh đồng với |
|---|---|---|
| **PO net price** | Giá đơn mua sau điều kiện mua hàng theo pricing unit/UoM | Giá nhập kho cuối cùng hoặc giá invoice bất kỳ |
| **Invoice net price** | Giá trên hóa đơn nhà cung cấp theo invoice item | Giá PO nếu có thương lượng, debit/credit memo hoặc phụ phí |
| **Standard price / moving average price** | Phương pháp định giá vật tư theo material master và dữ liệu tồn | Giá mua mới nhất |
| **Sales net price** | Giá bán theo pricing procedure với discount/surcharge | FI revenue nếu billing chưa post hoặc có điều chỉnh khác |
| **Document currency amount** | Số tiền ghi theo ngoại tệ chứng từ | Company code currency hoặc group currency |
| **CO actual cost** | Chi phí ghi vào cost object theo khoản phát sinh đủ điều kiện | Tổng PO commitment hoặc planned cost |

Khi báo “sai giá”, phải viết rõ: **giá gì**, **trên chứng từ nào**, **tại thời điểm nào**, **theo đơn vị nào**, **so với chuẩn nào**.

### 2.3. Cùng số lượng nhưng khác thời điểm và phạm vi

Ví dụ PO 100 EA, GR 80 EA, invoice 80 EA: **80 EA là hoàn toàn hợp lý** nếu nhà cung cấp mới giao 80. So **invoice amount 80 EA** với **PO total 100 EA** rồi kết luận sai giá là phép so sai cơ sở lượng. Tương tự, SD có 100 EA trên sales order nhưng billing mới 60 EA, không được so net value billing với toàn order khi chưa kiểm tra phần giao còn mở.

Các trục cần chốt khi đối chiếu: **company code, plant/SLoc, sales/purchasing organization, document + item, posting/billing date, fiscal period, currency/ledger, UoM, quantity, trạng thái cancel/reversal, tax code, account assignment**.

## 3. Quy trình chẩn đoán: đi từ yêu cầu đến bút toán

### 3.1. Sơ đồ checkpoint

```mermaid
flowchart TD
    A["D0: Chốt KPI/giá trị kỳ vọng + phạm vi"] --> B["D1: Chứng từ nguồn và trạng thái"]
    B --> C["D2: Master + condition + tax + currency"]
    C --> D["D3: Xác định tài khoản/đối tượng CO"]
    D --> E["D4: Giao dịch được hạch toán / truyền sang đích"]
    E --> F["D5: FI/CO/MM/SD actual posting"]
    F --> G{"So đúng basis đã khớp?"}
    G -->|Có| H["Lưu bằng chứng, đóng phân tích"]
    G -->|Không| I["Cô lập dòng và quy tắc đầu tiên sai"]
    I --> J["Sửa đúng nguồn theo phê duyệt"]
    J --> K["Retest + reconciliation"]
    K --> G
```

Lưu ý: không phải mọi luồng có **interface bất đồng bộ**. MM–FI hoặc SD–FI trong cùng S/4HANA có thể cập nhật khi post; khi có EWM, middleware, IDoc hoặc API mới cần tra message/queue tại checkpoint liên quan. **Không đồng nhất “đã tạo chứng từ nguồn” với “đã hạch toán FI/CO”**.

| Bước | Câu hỏi | Bằng chứng cần chụp |
|---|---|---|
| **D0 – Baseline** | Giá trị chuẩn được phê duyệt và metric có cùng quantity/date/currency? | Hợp đồng, PO/quotation, sales conditions, rate/tax policy |
| **D1 – Transaction** | Đúng document, item, quantity, status, posting period, tham chiếu? | PO, goods receipt, invoice, sales order, delivery, billing, cancellation |
| **D2 – Determination** | Hệ thống đã chọn price condition, tax code, rate và master nào? | Condition analysis, pricing/tax trace, material/BP master, exchange rate |
| **D3 – Account** | G/L và receiver được xác định từ key nào? | Account determination log, account assignment category, CO object |
| **D4 – Posting** | Bút toán đã post hay mới parked/blocked? Có đảo, clearing, job lỗi? | Material/FI document, status, application log |
| **D5 – Reconciliation** | Giá trị Nợ/Có, tax, local currency, CO có khớp cùng kỳ/ledger? | FI line items, CO actual, inventory/AR/AP reports, posting references |

### 3.2. Quy tắc cô lập nguyên nhân

1. **Đối chiếu item trước tổng**: xác định chính xác dòng nào lệch, rồi mới tính chênh tổng.
2. **Giữ nguyên một biến** khi đối chứng: cùng material/valuation class, company, tax classification hoặc rate date; thay một tham số để tìm phạm vi.
3. **Phân biệt rule với input**: thiếu entry OBYC cho valuation class hợp lệ là cấu hình; valuation class được nhập sai ở material master là dữ liệu chủ; chọn sai movement/PO item là thao tác.
4. **Phân biệt amount với posting**: số tiền đúng nhưng account assignment sai là lỗi phân loại, không phải lỗi giá.
5. **Phân biệt kế toán với logistics**: đã picking nhưng chưa PGI thì chưa có giá vốn theo GI; invoice đã tạo nhưng chưa FI transfer thì chưa có khoản phải thu được post.
6. **Đối chiếu số tiền sau khi chuẩn hóa** currency, UoM, dấu debit/credit và date. Không dùng tỷ giá hiện tại để tính ngược journal lịch sử nếu chính sách dùng tỷ giá theo posting date.
7. **Không sửa đại trà trên production** chỉ vì thử đổi một trường làm chứng từ post thành công; mọi correction cần owner, approval, reference và retest.

## 4. Sai giá: condition, quantity, pricing unit và inventory valuation

### 4.1. Giá mua trong MM

Một PO item có thể lấy giá từ **purchasing info record, contract, quotation, điều kiện mua hàng hoặc giá do người dùng nhập**, theo thứ tự/điều kiện được cấu hình. Giá hiển thị có thể kèm **discount, surcharge, planned delivery costs, condition scales** hoặc giá theo **pricing unit** khác base UoM.

| Câu hỏi | Dữ liệu cần xem | Chênh lệch thường gặp |
|---|---|---|
| Giá trên PO từ đâu? | Source document, purchasing info record, condition record, validity date | Record hết hạn hoặc giá cũ được chọn |
| Giá tính cho bao nhiêu đơn vị? | Pricing unit, order unit, base unit, conversion factor | 2.000 VND/100 EA bị hiểu là 2.000 VND/EA |
| Có discount/surcharge? | Condition type, condition value, base, sequence | Thiếu chiết khấu hoặc tính phụ phí hai lần |
| Hàng đã GR đủ? | GR quantity, material document, reversal 101/102 theo nghiệp vụ | So invoice 60 EA với PO 100 EA |
| Invoice theo giá nào? | MIRO/supplier invoice, PO history, tolerance/log, credit memo | Invoice price khác PO gây variance hoặc invoice block |
| Material valuation theo gì? | Price control S/V, standard/moving average price, stock quantity/value | Giá mua khác giá ghi tăng inventory/price difference |

**PO price ≠ inventory price** trong mọi trường hợp. Với vật tư dùng **standard price (S)**, giá trị tồn kho khi GR thường theo standard valuation; phần chênh giữa giá mua liên quan và giá chuẩn có thể hạch toán vào **price difference** theo account determination và từng bước GR/IR. Với **moving average price (V)**, chênh có thể tác động đến giá tồn nếu điều kiện số lượng/giá trị tồn và cấu hình cho phép; tùy kịch bản một phần vẫn vào price difference. Không gộp hai cơ chế và không tuyên bố mọi chênh lệch giá phải được sửa bằng cách đổi standard price.

### 4.2. Giá bán trong SD

Trong SD, giá bán thường được xác định bởi **pricing procedure** gồm condition base price, discount, freight, surcharge, tax hoặc condition đặc thù. Các tên ví dụ truyền thống như **PR00** (base price) và **MWST** (tax) thường gặp trong kịch bản chuẩn, nhưng không mặc định luôn được dùng.

Phải xem:

- **Pricing procedure determination** theo sales area, document pricing procedure, customer pricing procedure và các rule đã cấu hình.
- **Condition type/sequence**: condition có được tìm thấy, active/inactive, manual/automatic, validity, exclusion hay scale không?
- **Base quantity và pricing unit**: giá theo 1 EA, 100 KG, pallet hay UoM khác; scale tính theo tổng order hay item?
- **Discount logic**: fixed discount, percentage discount, header condition phân bổ xuống item, rounding.
- **Copy-control/repricing** giữa sales order → delivery/billing: giá ở sales order có thể khác billing do quy tắc copy/recalculate và thời điểm pricing.
- **Billing/cancellation/credit memo**: signed net amount và invoice item đã post hay chưa.

Một chứng từ **billing đúng net value** nhưng **FI revenue vào sai G/L** cần điều tra **VKOA/account determination hoặc account assignment groups**, không tự đổi giá bán.

### 4.3. Phân biệt lỗi giá và lỗi tỷ giá

Nếu PO ghi **1.000 USD**, invoice cũng ghi **1.000 USD**, nhưng một báo cáo FI trình bày VND khác dự kiến, **giá ngoại tệ không đổi**; kiểm tra exchange rate, quotation, posting date, currency type trước. Ngược lại, nếu PO **1.000 USD** nhưng invoice **1.100 USD** và cùng quy ước UoM, đây là chênh lệch giá hoặc phụ phí/quantity cần làm rõ, dù VND amount còn bị ảnh hưởng thêm bởi tỷ giá.

## 5. Sai thuế: tax code, tax base, tax determination và bút toán

### 5.1. Thuế khác giá nhưng phụ thuộc cơ sở tính

Với một invoice giả định **net 10.000.000 VND** và một mức **VAT 8%** được phê duyệt riêng cho ví dụ:

\[
\text{VAT}=10.000.000\times8\%=800.000\ \text{VND};
\qquad
\text{Gross}=10.800.000\ \text{VND}.
\]

Nếu giá trị net **tăng lên 11.000.000** mà rate 8% không đổi, VAT thành **880.000 VND**. Không kết luận thuế suất sai chỉ vì VAT tăng **80.000 VND**; nguyên nhân đầu tiên có thể là **giá trị chịu thuế tăng**. Nếu rate bị nhập **10%** trên cùng base 10.000.000, VAT thành **1.000.000 VND**, chênh **200.000 VND** do rate.

### 5.2. Các lớp xác định thuế cần kiểm tra

| Lớp | Thành phần | Câu hỏi |
|---|---|---|
| **Pháp lý và nghiệp vụ** | Country, tax jurisdiction, thời điểm chịu thuế, loại hàng/dịch vụ, loại giao dịch | Mức/đối tượng chịu thuế nào được FI/Tax owner xác nhận? |
| **Dữ liệu chủ** | Customer/BP tax classification, material tax classification, vendor country, ship-from/to hoặc dữ liệu liên quan | Bản master tại sales/purchasing area có đúng và còn hiệu lực không? |
| **Cấu hình** | Tax procedure, tax condition, tax code, tax account determination | Rule có chọn đúng tax code/condition/tài khoản không? |
| **Giao dịch** | Tax code trên PO/invoice/FI line, pricing date, amount, discount, exemption | Người dùng/chương trình có chọn sai code hoặc ngày không? |
| **Kết quả** | Tax base, tax rate, deductible/non-deductible tax, G/L line, invoice gross | Có phân loại thuế đầu vào/đầu ra đúng, tổng Nợ/Có cân bằng? |

Trong môi trường SAP GUI phù hợp, có thể gặp **FTXP** (quản lý tax codes) và **OB40** (tax account determination). **Tên transaction không bảo đảm tồn tại** ở mọi bản S/4HANA, đặc biệt Public Edition. Quy tắc thuế cụ thể tại Việt Nam phải được bộ phận thuế xác nhận theo ngày nghiệp vụ, không suy từ ví dụ.

### 5.3. Thuế đầu vào được khấu trừ và thuế không được khấu trừ

Hai hóa đơn có cùng net amount và tax code hiển thị nhưng có thể hạch toán giá trị tồn/chi phí khác nhau nếu chính sách **khấu trừ hay không khấu trừ** khác. Với thuế **được khấu trừ**, ví dụ mua dịch vụ 10 triệu + VAT 0,8 triệu có thể tạo **Nợ chi phí 10 triệu, Nợ VAT đầu vào 0,8 triệu, Có AP 10,8 triệu**. Với thuế **không được khấu trừ**, giá trị thuế có thể được đưa vào chi phí/tài sản theo rule áp dụng. Không kết luận “expense sai 800.000” nếu chưa xác minh điều kiện recoverability.

Tương tự, **SD output tax** không phải doanh thu: sales invoice net 10 triệu + VAT 0,8 triệu tạo gross receivable 10,8 triệu theo ví dụ, nhưng **revenue chưa thuế vẫn 10 triệu**, thuế là nghĩa vụ phù hợp. Nếu dashboard lấy **gross billing** rồi so với **revenue G/L**, chênh 0,8 triệu có thể là khác biệt về **định nghĩa KPI**, không phải lỗi kế toán.

### 5.4. Kiểm tra tax calculation theo từng dòng

1. Xác định **tax code được chọn tại document item**, không chỉ trên master.
2. Xác định **tax base sau các discount/surcharge chịu thuế** và loại khoản không chịu thuế.
3. Kiểm tra **tax procedure, condition active/inactive**, jurisdiction và ngày hiệu lực.
4. Tính lại tax amount với **rounding theo document/line/currency**, phân bổ và tax reporting logic thực tế.
5. Đối chiếu **tax account postings** với total invoice và tax report, tách tax input/output, deductible/non-deductible.
6. Kiểm tra invoice đã **posted hay parked/blocked/reversed**, vì một chứng từ chưa post không được tính là tax G/L đã ghi nhận.

**Cảnh báo:** Một số nghiệp vụ sử dụng **external tax engine**, withholding tax, reverse charge, nhiều loại thuế hoặc nhiều jurisdictions. Khi đó phải truy đúng nguồn rule và log tính, không ép phép tính vào một tỷ lệ VAT tuyến tính.

## 6. Sai tiền tệ: document currency, local currency, rate type và ngày tỷ giá

### 6.1. Phân biệt đồng tiền và loại giá trị

Một giao dịch mua hàng có thể có **PO currency USD**, **invoice currency USD**, **company code currency VND**, và **group currency** khác. Trong môi trường song song kế toán, các dòng giá trị còn có thể gắn với **ledger, currency type và valuation view**. Khi so sánh số tiền phải ghi rõ cả hai trường: **amount + currency**.

| Giá trị | Ý nghĩa | Điều không được suy diễn |
|---|---|---|
| **Document/transaction currency amount** | Giá trị trong đồng tiền chứng từ | Không nhất thiết bằng số VND trong GL |
| **Company code/local currency amount** | Giá trị quy đổi theo cấu hình tại thời điểm hạch toán | Không nhất thiết dùng tỷ giá ngày hiện tại |
| **Group currency amount** | Giá trị theo đồng tiền báo cáo nhóm và phương pháp chuyển đổi tương ứng | Không cộng với local amount như hai giao dịch |
| **Exchange rate type** | Bộ tỷ giá mà quy tắc chuyển đổi lựa chọn | Không mặc định luôn dùng loại M |
| **Exchange rate date** | Ngày dùng để tìm tỷ giá được quy định bởi giao dịch | Không luôn trùng document date |
| **Direct/indirect quotation, rate factors** | Quy ước nhân/chia và quy mô đơn vị tỷ giá | Không nhân thẳng trường raw rate nếu chưa hiểu quotation |
| **Posting period/ledger** | Kỳ và sổ ghi nhận giá trị | Không dùng cùng bút toán ở hai ledger để nhân đôi doanh thu |

Ví dụ minh họa độc lập: một invoice **USD 1.000**, tỷ giá dùng lúc post **25.000 VND/USD** tạo giá trị quy đổi **25.000.000 VND**; người phân tích lại dùng **25.200** và tính **25.200.000 VND**. **Chênh 200.000 VND** không chứng minh hệ thống sai. Cần xác định tỷ giá nào được policy và hệ thống áp dụng ở **posting date/exchange-rate date** thực tế, có tỷ giá cố định do nghiệp vụ cho phép hay không.

### 6.2. Vì sao PO, GR, invoice và thanh toán có thể khác tỷ giá?

Trong quy trình mua ngoại tệ:

1. **PO** ghi điều kiện giá bằng USD và có thể chứa exchange rate/điều khoản tỷ giá tùy thiết kế.
2. **GR** ghi nhận hàng và giá trị vật tư theo quy tắc valuation, thời điểm và tỷ giá liên quan.
3. **Supplier invoice** được post với ngày và tỷ giá phù hợp; có thể phát sinh **exchange rate difference** hoặc price difference tùy nghiệp vụ và cấu hình.
4. **Thanh toán/clearing** ở ngày khác có thể phát sinh **realized exchange difference**.
5. **Đánh giá cuối kỳ** của open items ngoại tệ chưa tất toán có thể sinh **unrealized exchange difference** theo phương pháp được phê duyệt.

Do đó, **PO USD 1.000**, **GR VND 25 triệu**, **invoice VND 25,1 triệu** không tự kết luận là “sai giá 100.000”. Một phần chênh có thể do tỷ giá; phải xem **document currency amount, exchange rate, price/quantity variance, clearing và account determination**. Không trộn **realized/unrealized** với **purchase price variance**.

### 6.3. Lỗi phổ biến ở tỷ giá và cách chứng minh

| Triệu chứng | Nguyên nhân có thể | Bằng chứng |
|---|---|---|
| Chênh đúng tỷ lệ tăng/giảm USD/VND | Dùng rate ngày khác, rate type khác | Exchange rate date/type của FI document và rate source |
| Chênh lớn gấp 100 hoặc 1.000 | Sai quotation factor, price unit hoặc định dạng decimal | Currency quotation, factors, UoM và giá được lưu |
| USD đúng, VND sai riêng một document | Rate override, posting date khác, conversion rule khác | Header FI và line currency amounts |
| Chỉ khác ở group currency | Currency type/ledger translation không giống local | Ledger, currency type, group exchange rate |
| Chênh sau payment | Realized FX difference; phí ngân hàng hoặc clearing amount | Payment, clearing và bank documents |
| Chênh sau close | Unrealized FX valuation/reversal | Valuation run, adjustment account, reversal docs |
| Sai vài đồng | Rounding, decimal/currency precision, line vs total calculation | Đối chiếu theo item và quy tắc làm tròn |

**Một sai lệch không nên được “sửa” bằng cách đổi tỷ giá gốc trong tài liệu chủ hoặc OB08 khi chưa xác định nguồn rate sai**. Thay đổi tỷ giá có thể tác động hàng loạt giao dịch khác. Nếu bút toán đã post, cần quyết định correction/reversal theo quy trình FI thay vì chỉnh thẳng kết quả kế toán.

### 6.4. Dấu và bút toán ngoại tệ

Với **AP USD là nghĩa vụ**, nếu USD tăng giá so VND thì giá trị nợ quy đổi tăng, xét về kinh tế là **lỗ tỷ giá**; với **AR USD là tài sản**, USD tăng giá có thể sinh **lãi tỷ giá**. Phải phân biệt:

- **Thay đổi giá trên invoice bằng USD**: sai giá hoặc điều kiện thương mại.
- **Chênh lệch tỷ giá khi ghi nhận invoice, GR hoặc khi clearing**: phụ thuộc các thời điểm, phương pháp chuyển đổi và giá trị sổ.
- **FCV cuối kỳ**: bút toán đánh giá khoản mục tiền tệ chưa tất toán hoặc số dư G/L theo chính sách; có thể dùng tài khoản điều chỉnh và reversal, không đồng nhất với payment.

Không chỉ đọc dấu số tiền dương/âm trên màn hình; cần biết **bên Nợ/Có**, account type, posting key/indicator và business document type.

## 7. Sai account assignment: tài khoản và đối tượng nhận giá trị

### 7.1. Hai câu hỏi khác nhau

**G/L account determination** trả lời “giá trị được hạch toán **vào tài khoản nào**?”. **CO/account assignment** trả lời “chi phí/doanh thu được gắn **với đối tượng nào**?”. Một FI document có thể cân bằng và đúng G/L nhưng **cost center hoặc WBS sai**, khiến báo cáo CO hoặc báo cáo quản trị bị lệch.

| Cấp | Ví dụ | Nếu sai sẽ thấy gì? |
|---|---|---|
| **Tài khoản FI** | Inventory G/L, GR/IR, expense, input/output tax, revenue, COGS | Kết quả Balance Sheet/P&L sai phân loại |
| **CO object** | Cost center, internal order, WBS/project, profitability segment | Ngân sách/cost-center report sai dù tổng G/L đúng |
| **Tổ chức** | Company code, controlling area, plant, profit center, segment | Số liệu không nằm ở đơn vị chịu trách nhiệm |
| **Subledger** | Vendor, customer, asset master, material | AP/AR/AA/MM đối chiếu sai nếu journal không đi đúng nghiệp vụ |
| **Đối tượng sản xuất/logistics** | Production order, sales order, stock account assignment | Chi phí không vào lệnh, hoặc tồn kho bị hạch toán như tiêu dùng |

### 7.2. MM: account assignment category trên PO

Một PO mua nguyên vật liệu **nhập kho (stock material)** khác PO mua **tiêu dùng trực tiếp**. Với PO tiêu dùng, **account assignment category** có thể chỉ ra cost center, internal order, asset, project/WBS hoặc đối tượng khác. Trong các hệ thống SAP truyền thống, các mã thường gặp gồm **K** (cost center), **F** (order), **A** (asset), **P** (project/WBS), nhưng phải xác nhận cấu hình và meaning thực tế trên client.

Nếu người dùng dự định **nhập kho RM-200** nhưng chọn PO item cho **direct consumption** và account assignment K, bút toán có thể đi theo **expense/cost center** thay vì tồn kho, tùy loại vật tư và quy trình. Đây trước tiên là sai lựa chọn **nghiệp vụ/transaction**, không phải “OBYC sai” chỉ vì inventory G/L không tăng.

Ngược lại, nếu PO consumable được tạo đúng account assignment K, nhưng **cost center thiếu hiệu lực** hoặc thuộc controlling area không phù hợp, đó có thể là **master data** của đối tượng CO. Nếu G/L được xác định sai từ tổ hợp customizing cho một giao dịch đúng, phải kiểm tra **account determination**.

### 7.3. OBYC, VKOA và các lớp tài khoản khác

| Vùng nghiệp vụ | Cơ chế/cấu hình thường gặp | Đầu vào cần xác định |
|---|---|---|
| **MM–FI goods movement** | Automatic account determination, **OBYC** trong các hệ thống hỗ trợ | Transaction key (ví dụ BSX/WRX/PRD), valuation class, grouping code, chart of accounts, account modifier nếu áp dụng |
| **SD–FI billing revenue** | Revenue account determination, **VKOA** trong các hệ thống hỗ trợ | Sales org, chart of accounts, customer/material account assignment groups, pricing account key |
| **Tax G/L** | Tax account determination, ví dụ cấu hình **OB40** | Tax procedure, tax code, account key, jurisdiction và chart of accounts |
| **CO expense allocation** | Cost element/G/L + assignment validation/substitution | Company/controlling area, cost center/order/WBS, hiệu lực và bắt buộc trường |
| **Asset/subledger** | Account determination theo asset class, posting type và master | Asset master, transaction type, company, G/L mapping |
| **Manufacturing** | GI/GR, activity allocation, settlement | Material/order, work center/activity type, settlement rule/receiver |

Phải phân biệt **điều kiện đầu vào của rule** với **rule**. Ví dụ material được gán **valuation class 3000 sai** là lỗi master; material class 3000 đúng nhưng **OBYC thiếu G/L cho đúng tổ hợp** là lỗi cấu hình; chọn **movement type không đúng** là lỗi transaction. Tương tự, customer/material account assignment group sai ở master khác với entry VKOA thiếu cho một tổ hợp hợp lệ.

### 7.4. Những rủi ro khi dùng manual FI journal để “sửa” account assignment

- Ghi thẳng vào **reconciliation account** có thể làm GL và AP/AR subledger không còn khớp; cần dùng đúng invoice, credit memo, clearing hoặc reversal.
- Ghi expense vào sai **cost center** rồi chuyển tiền bằng một journal thiếu object có thể tạo báo cáo CO sai hoặc phát sinh double-count.
- Chỉnh G/L của inventory bằng journal trong khi **MM material document** chưa đúng làm lệch số lượng/giá trị kho.
- Sửa tiêu hao PP bằng journal FI không thay được **GI 261, confirmation hoặc backflush**; production order actual cost có thể vẫn thiếu.
- Sửa giá trị billing bằng journal FI không sửa **SD billing document** và các tham chiếu tax/AR.

Hãy xác định **document of origin và đối tượng chịu trách nhiệm** trước. Nếu cần sửa sau khi post, tuân thủ reversal/credit memo/adjustment được phê duyệt; đừng che chênh lệch bằng bút toán không có tham chiếu.

## 8. Ma trận chẩn đoán nhanh và đối chứng

| Triệu chứng ở báo cáo/chứng từ | Lỗi giá | Lỗi thuế | Lỗi tiền tệ | Lỗi account assignment | Bằng chứng tách nguồn |
|---|---|---|---|---|---|
| Invoice gross lớn hơn PO | Unit price, surcharge, quantity | Tax rate/base | Currency conversion | Ít khi là nguyên nhân trực tiếp của gross | So quantity, net, tax, document currency, local currency |
| USD invoice đúng, VND invoice lệch | Giá USD thường không phải nguồn | Tax tính theo VND có thể khác do rounding | **Ưu tiên xem rate/date/type** | Có thể hạch toán đúng amount vào sai G/L | Document/local currency fields và rate log |
| Net đúng, tax amount cao | Không phải sai unit price nếu net/base cùng | **Code, base, rate, tax procedure** | Kiểm tra nếu đang so tiền thuế khác currency | Tax account sai chỉ làm phân loại G/L | Tax condition trace, tax base/rate, posting |
| Net, tax, gross đều đúng nhưng expense sai | Phải xác định đang so inventory price hay expense | Non-deductible VAT có thể tăng expense | Local currency/currency type khác | **G/L hoặc CO receiver sai** | FI lines, CO assignment, OBYC/VKOA/PO assignment |
| Giá vốn ở PGI khác giá bán invoice | Hai chỉ tiêu khác bản chất | Thuế không thuộc giá vốn trong ví dụ thông thường | Cùng/cross currency khác | COGS G/L/valuation sai nếu so cùng kỳ | Material valuation, PGI document, billing FI |
| Chỉ một material lỗi, material khác cùng plant đúng | Material info/condition | Material tax classification | Currency master/price unit | Valuation class/material master | So master và item điều kiện tại thời điểm |
| Cùng một lỗi trên mọi material cùng class | Pricing procedure có thể sai | Tax procedure shared | Rate type shared | Account determination key shared | Phân tích key thực tế và rule; không kết luận từ tần suất |
| FI có bút toán nhưng không thấy CO cost | Giá/quantity cost vẫn có thể đúng | Không tự suy thuế | Không tự suy FX | **Cost element/CO object cần kiểm tra** | G/L line, cost center/order/WBS, CO actual |

**Cách dùng:** chọn một triệu chứng rồi tìm **điểm phân biệt** có thể kiểm tra, không thay đổi cấu hình để xem “có hết lỗi không” khi chưa có baseline.

### 8.1. Một số giao diện SAP thường dùng để điều tra

| Phân hệ | Công cụ/đối tượng ví dụ | Nhiệm vụ |
|---|---|---|
| **MM Purchasing** | PO display, PO history, condition details; ví dụ ME23N nếu hệ thống có | Giá PO, pricing unit, discount, GR/IR history và account assignment |
| **MM Invoice** | Supplier invoice/MIRO hoặc app Fiori tương ứng | Giá invoice, quantity, tax code, currency, payment block, variance/tolerance |
| **MM Goods Movement** | Material document/MIGO và báo cáo tồn | 101/102, 261/262 theo nghiệp vụ, giá trị và reversal |
| **SD Sales** | Sales order/billing display, pricing condition analysis; ví dụ VA03/VF03 nếu hỗ trợ | Condition determination, copy control, billing status |
| **FI-GL/AP/AR** | Journal entry display/FB03, G/L line item, BP open items | G/L, amount, currency, tax, account assignment, clearing |
| **CO/PP** | Cost object/production order actual reports | Chi phí theo cost element, order/center, GI/confirm/settlement |
| **Config/master** | Pricing/tax/account determination screens; material/BP/cost center | Rule được chọn và các key nguồn |
| **Log và tích hợp** | Application log; IDoc/queue/API monitor nếu có | Lỗi truyền/validation, chứng từ đích, retry/duplicate |

Tên màn hình và transaction là **ví dụ định hướng**; trong S/4HANA Cloud Public Edition phải kiểm tra ứng dụng Fiori và quyền được cấp. Không truy cập cấu hình production để sửa trực tiếp khi chưa có change request.

## 9. Tình huống xuyên suốt A: mua hàng có chênh lệch giá và thuế

### 9.1. Dữ kiện chuẩn đã được duyệt

Company code **C001**, plant **VN01**, PO **4500006100**, item **10**, material **RM-500**, số lượng **20 EA**. Đơn giá PO được duyệt **1.200.000 VND/EA**, không có discount, phụ phí, vận chuyển hay ngoại tệ. Giả định hàng thuộc phạm vi chịu **thuế 8%**, được bộ phận thuế phê duyệt riêng trong bài; VAT được khấu trừ toàn bộ, không tính vào inventory/expense. PO và invoice dùng VND; supplier đã giao đủ 20 EA.

| Giá trị chuẩn | Phép tính | VND |
|---|---|---:|
| Net amount | 20 × 1.200.000 | **24.000.000** |
| VAT (8%) | 24.000.000 × 0,08 | **1.920.000** |
| Gross/AP invoice | 24.000.000 + 1.920.000 | **25.920.000** |

Các tình huống dưới đây là **biến thể độc lập của cùng chuẩn**, không cộng chênh lệch giữa chúng như thể đều xảy ra trên một invoice.

### 9.2. Biến thể A1 — Sai đơn giá, tax rate vẫn đúng

Invoice được nhập **1.250.000 VND/EA** thay vì **1.200.000 VND/EA**, với **20 EA**, VAT **8%**:

| Giá trị | Invoice sai | Chuẩn | Chênh lệch |
|---|---:|---:|---:|
| Net | **25.000.000** | 24.000.000 | **+1.000.000 VND** |
| VAT 8% | **2.000.000** | 1.920.000 | **+80.000 VND** |
| Gross | **27.000.000** | 25.920.000 | **+1.080.000 VND** |

**Root cause ưu tiên:** **PRICE**, vì rate thuế không đổi; VAT tăng **80.000** là **hệ quả** của tăng base. Điều tra PO conditions, pricing unit, invoice item, debit/credit memo và tolerance log trước khi phê duyệt sửa invoice. Không chỉnh tax code từ 8% sang mức khác để giảm gross về đúng.

### 9.3. Biến thể A2 — Sai tax rate, giá và net đúng

Invoice đúng 20 EA × 1.200.000 = 24.000.000 nhưng dùng rate **10%** thay vì **8%** đã phê duyệt trong giả định:

| Giá trị | Invoice sai | Chuẩn | Chênh lệch |
|---|---:|---:|---:|
| Net | 24.000.000 | 24.000.000 | 0 |
| VAT | **2.400.000** | 1.920.000 | **+480.000 VND** |
| Gross | **26.400.000** | 25.920.000 | **+480.000 VND** |

**Root cause ưu tiên:** **TAX**, khi đã chứng minh base/rate và tính hợp lệ của tax code. Cần kiểm tra tax code nhập ở invoice/PO, ngày áp dụng, tax determination và tax account; **không** tạo credit memo 480.000 chỉ nhằm khớp tổng khi chưa biết phương án thuế được phép.

### 9.4. Biến thể A3 — Đúng gross nhưng sai định khoản

Giả sử net 24 triệu, VAT 1,92 triệu, gross 25,92 triệu đều đúng; tuy nhiên PO được tạo cho **direct expense K/cost center** trong khi chủ vật tư xác nhận mục tiêu là **mua hàng nhập tồn kho**, hoặc G/L/valuation class được chọn sai. Đây không phải **PRICE/TAX** chỉ vì số tiền nằm ở tài khoản expense thay vì inventory.

**Hướng điều tra:** xác nhận loại PO, account assignment category, vật tư/valuation area, GR material document, asset/cost center và tài khoản FI. Nếu phát sinh sai vì chọn loại PO không đúng, xử lý ở **transaction/source document** theo chính sách; nếu master valuation class sai, sửa **master**; nếu rule OBYC thiếu/sai cho key hợp lệ, sửa **config** có phê duyệt.

**Một kết luận quan trọng:** gross và tổng Nợ/Có cân bằng **không đủ chứng minh chứng từ đúng**. Phải đọc **G/L line items, material stock value và CO receiver**.

## 10. Tình huống xuyên suốt B: hóa đơn USD, tỷ giá và account assignment

### 10.1. Dữ kiện độc lập

PO mua dịch vụ cho **cost center CC-420** ở company code C001, invoice hợp lệ **1.000 USD** trước thuế, tỷ giá được FI xác nhận cho posting **25.000 VND/USD**. Để chỉ minh họa **CURRENCY**, ví dụ này **không có thuế**, không có chiết khấu, thanh toán hoặc điều chỉnh cuối kỳ.

| Loại giá trị | Kỳ vọng |
|---|---:|
| Document currency | **1.000 USD** |
| Company code currency | **25.000.000 VND** |
| G/L expense debit | Theo cấu hình account determination/PO assignment; **25.000.000 VND** trong ví dụ |
| AP credit | **1.000 USD**, quy đổi **25.000.000 VND** trong ví dụ |
| Cost center | **CC-420** nếu được duyệt là receiver |

### 10.2. Trường hợp B1 — Lệch VND do tỷ giá

Người kiểm thử lấy tỷ giá **25.200 VND/USD** từ một ngày khác để tính **25.200.000 VND**, rồi báo hệ thống thiếu **200.000 VND**. Cần hỏi: **rate date/type nào được hợp đồng và kế toán quy định cho chứng từ**, trong FI actual đã lưu tỷ giá bao nhiêu? Nếu đúng phải là **25.000**, số 25 triệu là đúng và không cần tạo journal.

Nếu source thực sự dùng sai rate do **exchange-rate date hoặc type sai**, thì phân loại **CURRENCY** và truy ngược **CONFIG/MASTER/TRANSACTION**: selection/rule sai, rate master sai, người dùng nhập override sai hoặc posting date khác. Giá dịch vụ **1.000 USD** có thể vẫn đúng.

### 10.3. Trường hợp B2 — Tiền đúng, cost center sai

Nếu bút toán **Nợ chi phí 25 triệu/Có AP 25 triệu** đúng nhưng actual được gán **CC-421** thay vì **CC-420**, đây là **ACCOUNT_ASSIGNMENT**. Báo cáo FI expense theo G/L có thể đúng; báo cáo CO theo CC-420 thiếu 25 triệu và CC-421 thừa 25 triệu.

Các kiểm tra: PO item/account assignment, G/L account, internal order/WBS nếu có, cost center master validity, substitution/validation, CO line item và journal text. **Không đổi tỷ giá hoặc tăng expense thêm 25 triệu** để “điền” vào CC-420; cần điều chỉnh nguồn hoặc bút toán phân bổ/repost được phê duyệt đúng chức năng và kỳ.

### 10.4. Trường hợp B3 — Khác source vì nhiều loại tiền

Nếu dashboard cộng **1.000 USD** và **25.000.000 VND** thành “25.001.000 revenue/expense”, lỗi nằm ở **định nghĩa measure/currency model**, không phải invoice. Một nghiệp vụ có nhiều **currency types** là nhiều cách biểu diễn của cùng giá trị, không phải nhiều giao dịch kinh tế.

## 11. Tình huống xuyên suốt C: SD billing, doanh thu và thuế đầu ra

### 11.1. Dữ kiện hợp lệ

Sales order **SO-70001** ở công ty C001 gồm **12 EA** thành phẩm **FG-800** với **base price 2.000.000 VND/EA**. Giả định pricing procedure áp dụng một **discount 5% tính trên base net**, không có surcharge/freight và áp dụng **VAT 8%** theo xác nhận riêng cho tình huống này. Billing document **BIL-70001** được phép tạo sau khi giao hàng theo kịch bản đã định; toàn bộ số lượng được billed. Đây là dữ liệu giả định để học tính toán, **không khẳng định quy định thuế suất**.

| Giá trị theo pricing | Công thức | VND |
|---|---|---:|
| Base amount | 12 × 2.000.000 | **24.000.000** |
| Discount 5% | 24.000.000 × 5% | **−1.200.000** |
| Net amount | 24.000.000 − 1.200.000 | **22.800.000** |
| Output VAT 8% | 22.800.000 × 8% | **1.824.000** |
| Gross receivable | 22.800.000 + 1.824.000 | **24.624.000** |

Trong mô hình bán chịu với hóa đơn hạch toán thành công, một bút toán **minh họa kinh tế** là **Nợ AR 24.624.000 / Có Revenue 22.800.000 / Có Output Tax 1.824.000 VND**. Tài khoản/điều kiện giá, thời điểm ghi nhận doanh thu và các line bổ sung tùy chính sách thực tế. **PGI** là bước giảm tồn và hạch toán giá vốn theo valuation; không phải nguyên nhân để cộng **revenue** lần thứ hai.

### 11.2. Ba triệu chứng cùng hóa đơn

**C1 — Discount không được áp dụng:** Nếu 5% discount bị inactive hoặc condition record chưa được chọn, **net = 24.000.000**, VAT 8% = **1.920.000**, gross = **25.920.000**. Chênh **gross +1.296.000**, gồm **net +1.200.000** và **VAT +96.000 là hệ quả**. Kiểm tra pricing analysis, condition validity, exclusion, copy/repricing khi billing và approval về discount; không sửa thuế suất để bù.

**C2 — Net đúng nhưng output tax account sai:** Billing vẫn **22.800.000 net + 1.824.000 tax = 24.624.000 gross**; nếu thuế được post vào G/L không đúng, đó là **account determination/tax account mapping** cần kiểm tra. Tổng invoice đúng không bảo đảm báo cáo thuế và GL đúng.

**C3 — Revenue G/L sai:** Revenue net 22,8 triệu, AR gross đúng, nhưng FI revenue nằm ở tài khoản không phù hợp. Kiểm tra **account key từ pricing procedure**, customer/material account assignment group, **VKOA** cho tổ hợp áp dụng, company/chart of accounts và tình trạng accounting transfer. Sửa giá bán không giải quyết sai revenue account nếu price conditions đã đúng.

### 11.3. So billing với FI và tax report

Với cùng sales org/company, ngày billing/posting, currency và status:

1. Đối chiếu **billing item net** với FI **revenue** theo tài khoản/phân loại có liên quan, loại credit/cancel theo quy tắc dấu.
2. Đối chiếu **billing tax amount** với **output tax line**, không cộng output tax vào revenue.
3. Đối chiếu **gross** với **AR/customer open item** theo nghiệp vụ và payment/clearing.
4. Kiểm tra **PGI/COGS** riêng theo document flow, standard/moving average valuation và kỳ post của GI.
5. Nếu FI/SD không cùng số do **billing chưa chuyển FI**, phải xử lý accounting transfer, không tự kết luận pricing sai.

## 12. Phân loại gốc: CONFIG, MASTER_DATA, TRANSACTION hay khác?

### 12.1. Một số đối chứng có thể quyết định

| Phạm vi lỗi đã quan sát | Nghi vấn | Đối chứng cần có |
|---|---|---|
| Tất cả material cùng valuation class tại cùng plant lỗi xác định account BSX | **CONFIG** MM–FI | Key OBYC thực tế, entry cần theo thiết kế, material master hợp lệ |
| Chỉ một material khác biệt giá, các material cùng condition chạy đúng | **MASTER_DATA hoặc điều kiện giá** | Purchasing info record/material master, price unit, condition validity, PO history |
| Chỉ invoice mới nhập tay bị sai VAT code | **TRANSACTION** | Tax code trên source item, code đề xuất, tax procedure và approval |
| Chỉ một sales area mất discount | **CONFIG hoặc condition master** | Pricing procedure/access sequence, condition record validity, sales organization |
| Chỉ một document USD khác tỷ giá | **TRANSACTION hoặc rate/master** | Exchange rate date/type/override so với đối chứng |
| Cùng PO đúng nhưng invoice thay quantity/amount | **TRANSACTION** hoặc thương mại cần xác minh | PO history, GR/IR, supplier invoice và tolerance |
| FI expense đúng nhưng CO sai object | **ACCOUNT_ASSIGNMENT**, nguồn có thể là master hoặc transaction | PO/CO assignment, validation/substitution, object master |
| Bút toán đúng trong GL, dashboard báo sai | **REPORTING** | Ledger/currency/period/sign/status, duplicate join và quyền lọc |
| Giao tiếp báo timeout nhưng target đã post | **TECHNICAL/INTEGRATION** | Message ID, target document, idempotency/retry; tránh post trùng |

**Lưu ý về CONFIG vs MASTER:** điều kiện giá/thuế và valuation class có thể được duy trì như master/condition records, trong khi định nghĩa rule và determination key nằm ở customizing. **Lỗi “không tìm thấy điều kiện” không tự động là CONFIG**; có thể vì thiếu condition record có hiệu lực. Ngược lại, condition record tồn tại đúng nhưng access sequence không xét nó là vấn đề rule cần phân tích.

### 12.2. Sơ đồ phân loại từ dữ liệu

```mermaid
flowchart TD
    A["Giá trị bị báo sai"] --> B{"Đã cùng doc/item, UoM, currency, period?"}
    B -->|Chưa| C["Chuẩn hóa scope; chưa kết luận sai"]
    B -->|Rồi| D{"Net amount có khớp?"}
    D -->|Không| E["Kiểm tra giá, quantity, discount, pricing unit"]
    D -->|Có| F{"Tax base/rate/amount khớp?"}
    F -->|Không| G["Kiểm tra tax code, base, condition, rounding"]
    F -->|Có| H{"Local/group currency khớp?"}
    H -->|Không| I["Kiểm tra FX date/type/quotation/ledger"]
    H -->|Có| J{"G/L và CO receiver khớp?"}
    J -->|Không| K["Kiểm tra account assignment, OBYC/VKOA, object master"]
    J -->|Có| L["Kiểm tra status, report filters, reversal, source/target"]
    E --> M["Tách CONFIG / MASTER / TRANSACTION từ bằng chứng"]
    G --> M
    I --> M
    K --> M
    L --> M
```

Trình tự này ưu tiên **net → tax → currency → assignment** để đơn giản hóa phép điều tra. Trong thực tế, nếu **sai ngay account assignment** hoặc **hạch toán bị chặn do missing G/L**, có thể kiểm tra D3 trước mà không cần mọi nhánh. **Một chứng từ có nhiều lỗi** cần ghi nhiều nguyên nhân độc lập cùng quan hệ nhân quả, thay vì ép một nhãn.

### 12.3. Dấu hiệu phải nâng cấp thành vấn đề chuyên môn khác

| Nhóm ngoài bốn sai lệch | Khi nào cần tách riêng? |
|---|---|
| **AUTHORIZATION** | Người dùng không được phép post, sửa tax hoặc chọn account assignment |
| **PERIOD/CUT-OFF** | Posting period đã đóng; document date, valuation date và posting date bị dùng lẫn |
| **MASTER REPLICATION** | Material/BP đã đúng ở hệ thống nguồn nhưng chưa được mở rộng/đồng bộ tới hệ thống đích |
| **INTERFACE/QUEUE** | Message chưa xử lý hoặc failed; không có target posting dù payload được gửi |
| **DUPLICATE/REVERSAL** | Chứng từ đã đảo, retry tạo trùng hoặc báo cáo cộng source và target cùng nghiệp vụ |
| **ROUNDING/REPORTING** | Chênh vài đồng, sai sign/currency format, điều kiện lọc, ledger, exchange rate display |

Các trường hợp này có thể **đồng hiện** với sai giá/thuế/FX/account assignment. Bảo toàn **incident history, timestamps, owner** và không tự quy lỗi cho người dùng nếu chưa xác định nguồn sai.

## 13. Runbook xử lý sai lệch end-to-end

### 13.1. Bước 1 — Định nghĩa kết quả đúng trước khi chạm chứng từ

Lập bảng đối chiếu theo **reference + item + company code + period + currency type**, với các trường:

| Nhóm | Trường tối thiểu |
|---|---|
| Transaction | System/client, document number/year/item, doc type, status, source reference, posting date |
| Lượng/đơn vị | Quantity, PO/invoice/billing unit, pricing unit, conversion to base UoM |
| Giá | Base price, discount, surcharge, scale, net, condition value, validity |
| Thuế | Tax code, tax classification, base, rate, amount, input/output indicator |
| Tiền tệ | Document currency/amount, company currency/amount, group currency, rate type/date/factor |
| Định khoản | G/L account, transaction/account key, valuation class, account assignment category, cost center/order/WBS/asset |
| Kết quả | Material document, FI document, CO actual, GR/IR, vendor/customer item, reversal/clearing |
| Quản trị | Exception code, source screenshot/log, owner, approval, proposed fix, retest status |

**Không phải tất cả trường đều áp dụng cho mọi nghiệp vụ.** Với một manual FI journal không có quantity/price unit, cần tập trung G/L, currency, tax, period và CO object; với GR vật tư, cần quantity/movement/valuation.

### 13.2. Bước 2 — Tách số chênh lệch ra thành các thành phần

Đối với giao dịch có giá, lượng và thuế đơn giản, một cách kiểm soát nguyên nhân:

1. So **quantity chuẩn và quantity đã post**; nếu khác, quy đổi cùng UoM.
2. So **net amount** sau cùng điều kiện; nếu khác, xác định **price/discount/surcharge** và không quy VAT tăng theo thành “lỗi VAT”.
3. Tính lại **tax amount** trên **tax base thực tế** và rate đã được duyệt; phân biệt base sai với code/rate sai.
4. So **document currency amounts** trước; sau đó so **local/group currency** theo đúng rate date/type và ledger.
5. Đọc FI/CO **G/L/receiver**; số tiền có thể đúng mà hạch toán sai account.
6. Xác minh **reversal, credit memo, payment, clearing, material valuation và price difference** trước khi kết luận tổng residual.

Khi nhiều biến cùng khác, nên trình bày **waterfall reconciliation** theo phương pháp doanh nghiệp phê duyệt. Phép phân rã cần giữ đúng **thứ tự tính/rounding**; không cộng các chênh lệch đơn lẻ được tính trên base khác nhau như thể độc lập.

### 13.3. Bước 3 — Xác định nguyên nhân và trách nhiệm

- **MM Purchasing:** PO/contract/condition record, pricing unit, delivery costs, account assignment category.
- **MM Logistics/Valuation:** GI/GR, movement type, material valuation, reversal, price control, tồn.
- **SD:** pricing procedure, condition determination, billing, credit memo, sales account assignment groups.
- **FI/Tax:** tax code/rate/basis, withholding/non-deductible tax, exchange rate type/date, FI posting, G/L account.
- **CO/PP:** cost center, internal order, WBS, production order, activity allocation, settlement, actual vs plan.
- **Integration/Basis/Security:** master replication, IDoc/queue/API, authorization, technical errors nếu thực sự có.

**Một owner không nhất thiết trực tiếp sửa mọi dữ liệu:** business owner xác nhận mức giá/thuế và người có thẩm quyền nghiệp vụ, functional owner sửa rule khi được phê duyệt, master data steward sửa bản ghi chủ và FI duyệt ảnh hưởng hạch toán.

### 13.4. Bước 4 — Chọn cơ chế sửa có kiểm soát

| Nguồn lỗi được xác nhận | Hướng xử lý được cân nhắc | Tránh |
|---|---|---|
| PO price/condition sai và chưa có chứng từ sau | Sửa PO/condition theo quyền, duyệt lại nếu cần | Sửa FI thủ công thay cho quy trình mua |
| Supplier invoice sai giá/thuế | Cancel/correct invoice, credit memo/debit memo theo chính sách thuế và AP | Đổi thuế suất chỉ để có gross mong muốn |
| SD billing sai pricing | Correct nguồn, cancel/rebill hoặc credit/debit memo theo quy trình SD | Ghi revenue bù không gắn billing |
| FX rate/date sai trên chứng từ đã post | Đánh giá FI về reversal/repost/correction phù hợp | Đổi rate table tùy tiện hoặc thêm journal che sai |
| OBYC/VKOA/tax account customizing thiếu | Change request, kiểm thử ở môi trường thích hợp, transport theo quản trị | Thêm G/L entry tùy tiện không có mapping chuẩn |
| Material/BP/CO master thiếu/sai | Master owner cập nhật và xác minh hiệu lực/replication | Sửa rule để hợp thức hóa master sai |
| G/L/CO assignment sai ở chứng từ đã post | Reversal/repost, CO repost/adjustment được duyệt tùy nghiệp vụ | Manual journal không để lại liên kết nguồn |
| Báo cáo sai do filter/duplicate join | Sửa semantic model, ledger/currency/scope và retest | Post thêm bút toán kinh tế không tồn tại |

### 13.5. Bước 5 — Readback, retest và tiêu chí đóng

Sau sửa phải kiểm tra **tính đúng nghiệp vụ**, không chỉ thông báo “success”:

1. **Chứng từ nguồn** hợp lệ: amount, quantity, UoM, price, tax code, currency, document reference, status đúng.
2. **Chứng từ đích** được post một lần, đúng tài khoản, tax line, currency type, ledger, posting date.
3. **CO hoặc subledger** có dữ liệu đối ứng phù hợp; không tạo lệch AP/AR–GL, MM–FI hoặc PP–CO.
4. **Số dư/chênh** về mức kỳ vọng theo cùng selection; có giải thích residual do rounding, outstanding quantity, open item hoặc standard cost.
5. **Cấu hình/master thay đổi** có test đối chứng và hồi quy, không gây lỗi cho material/customer/plant khác dùng cùng rule.
6. **Hồ sơ** có before/after, approval, document IDs, date, owner, giải thích root cause, cách ngăn tái diễn.

### 13.6. Mẫu biên bản phân tích

| Trường | Ví dụ A1 sai đơn giá |
|---|---|
| Incident ID | SAP-INC-202701-PRC-006 |
| Process/Boundary | MM PO → supplier invoice → FI |
| Company/Plant/Document | C001/VN01/PO 4500006100 item 10 |
| Expected scope | 20 EA, 1.200.000 VND/EA, VAT 8% giả định |
| Actual item | 20 EA, 1.250.000 VND/EA, VAT 8% |
| Expected net/tax/gross | 24.000.000 / 1.920.000 / 25.920.000 VND |
| Actual net/tax/gross | 25.000.000 / 2.000.000 / 27.000.000 VND |
| Discrepancy | Price/net +1.000.000; derived VAT +80.000; gross +1.080.000 VND |
| Root cause to verify | Invoice entry price, PO/condition change, pricing unit hoặc supplier agreement |
| Primary category | **PRICE**; không kết luận TAX rate sai |
| Action/Owner | Purchasing + AP/Tax phối hợp kiểm tra và điều chỉnh theo phê duyệt |
| Validation evidence | PO history, invoice condition, corrected FI/tax postings, document references |
| Close status | Chỉ hoàn tất sau retest và đối chiếu cùng kỳ |

**Lưu ý:** Mã incident và chứng từ trong bảng là dữ liệu giả định. Nếu không có bằng chứng cho nguồn sai cụ thể, root cause vẫn là **UNDETERMINED** và phải tiếp tục điều tra.

## 14. Bộ kiểm thử chức năng và phòng ngừa tái diễn

### 14.1. Kiểm thử theo bốn chiều độc lập

| Test case | Dữ kiện đầu vào | Kết quả mong đợi |
|---|---|---|
| **T01 – Đúng giá** | PO 20 EA × 1.200.000 VND, không discount | Net đúng **24.000.000 VND** |
| **T02 – Sai unit price** | Invoice 20 EA × 1.250.000 | Phát hiện net lệch **+1.000.000**, tax tăng theo nếu rate không đổi |
| **T03 – Sai pricing unit** | Condition 120.000 VND/100 EA, quantity 200 EA | Net price contribution **240.000 VND**, không phải 24.000.000 |
| **T04 – Discount theo base** | Gross base 24 triệu, discount 5% | Net sau discount **22.800.000 VND** |
| **T05 – Sai tax rate** | Net 24 triệu, code 10% thay 8% giả định | Chênh VAT **480.000 VND**, net giữ nguyên |
| **T06 – Sai tax base** | Net tăng 1 triệu, code 8% không đổi | VAT tăng **80.000 VND** là hệ quả của base |
| **T07 – Nhiều item, rounding** | Item có tax nhỏ lẻ theo currency precision | Total có thể khác nếu method line-level vs document-level; phải theo rule thực |
| **T08 – Document vs local currency** | USD 1.000, rate 25.000 | Local **25.000.000 VND**; giữ nguyên 1.000 USD |
| **T09 – Sai rate date/type** | USD 1.000, rate 25.200 thay 25.000 | Local chênh **200.000 VND**, phải xác nhận nguồn rate |
| **T10 – GL account đúng amount, sai account** | Invoice gross đúng, revenue G/L khác thiết kế | Phân loại ACCOUNT_ASSIGNMENT, không sửa pricing |
| **T11 – CO receiver sai** | Expense 25 triệu đúng G/L nhưng gán CC-421 thay CC-420 | CO CC-420 thiếu 25 triệu, phải sửa object assignment |
| **T12 – Material valuation** | Standard price khác PO price | Kiểm tra inventory/price difference đúng method, không kết luận GR sai |
| **T13 – Canceled/reversed document** | Có invoice gốc và credit/reversal | Net báo cáo theo sign/status, không tính trùng |
| **T14 – Different UoM** | 1 BOX = 10 EA, giá theo BOX | Quantity và price đã được chuẩn hóa trước khi so |
| **T15 – Multiple currencies/ledgers** | Cùng giao dịch có document/local currency và hai ledger | Một KPI chỉ dùng cơ sở đã chọn, không cộng chồng |
| **T16 – Chặn chứng từ** | Invoice parked/blocked, chưa post | Không xem là FI actual; truy status/log và xử lý theo quyền |

**Kiểm thử âm (negative test)** cũng quan trọng: nhập tax code không hợp lệ, chọn cost center hết hiệu lực, material thiếu valuation class, rate date không có tỷ giá, kỳ đã đóng. Cần xác minh hệ thống **chặn đúng** hoặc sinh cảnh báo/workflow đúng thiết kế, chứ không sửa cấu hình để mọi trường hợp sai đều post được.

### 14.2. Kiểm soát phòng ngừa ở đầu nguồn

- **Dữ liệu chủ:** quy trình duyệt và kiểm tra material valuation class, BP tax/customer groups, currency, cost center hiệu lực, UoM conversion và account assignment.
- **Điều kiện giá:** owner của purchasing/sales condition record, validity date, scale, phê duyệt thay đổi và phân biệt bản contract với giá nhập tay.
- **Tax và FX:** chính sách có hiệu lực theo ngày, người có quyền duyệt/nhập tỷ giá, kiểm tra rate type và code, tránh thay đổi retroactive không kiểm soát.
- **Chứng từ:** validation của quantity, price tolerance, posting date, invoice block và ủy quyền chọn account assignment.
- **Đối chiếu:** kiểm soát ngày/tuần/tháng theo giá trị và số lượng, báo cáo exception theo invoice/PO/billing item, kiểm tra những giá trị gần ngưỡng tolerance.
- **Audit trail:** số chứng từ gốc/đảo, mã thay đổi master/customizing, approval, reason code và kết quả retest.

### 14.3. Chỉ số theo dõi sai lệch

Có thể quản trị theo **số tiền lệch theo root cause**, **số chứng từ bị chặn vì price tolerance**, **số tax codes cần sửa**, **số sai assignment được phát hiện trước posting**, **tỷ lệ chứng từ phải đảo/repost**, **thời gian giải quyết**. Chỉ tính các sự cố **có root cause được xác minh** vào tỷ lệ lỗi CONFIG/MASTER/TRANSACTION; tách **pending investigation** để không khuyến khích đoán nhanh.

Không dùng đơn thuần **tỷ lệ chênh lệch gross** làm thước đo chất lượng: một lỗi giá nhỏ có thể tác động hàng nghìn hóa đơn, còn một sai cost center không tạo chênh tổng tiền nhưng gây sai ngân sách cả bộ phận.

## 15. Bài luyện tập

Các ca sau **độc lập** với nhau. Không cộng các giá trị giữa các bài như một giao dịch tổng. Với mỗi ca, xác định **lớp sai lệch, phép tính, bằng chứng cần tra và hướng xử lý đúng quyền** trước khi xem đáp án.

### Ca A — Sai giá kéo theo sai thuế

PO mua **15 EA × 800.000 VND/EA**, thuế **8%** theo giả định; invoice được nhập **15 EA × 840.000 VND/EA**, rate thuế vẫn 8%, không có discount hay phụ phí. Tính net, VAT và gross theo chuẩn và thực tế; xác định **root cause đầu tiên**.

### Ca B — Sai tax code trên net đúng

Invoice mua hàng có net **18.000.000 VND**. Tax rule được duyệt trong ca dùng **8%**, nhưng invoice post theo **10%**, không có các loại thuế khác. Tính chênh VAT và gross; có được gọi là sai giá không?

### Ca C — Currency display khác, USD không khác

Hóa đơn hợp lệ **2.500 USD**, tỷ giá được duyệt cho chứng từ **25.000 VND/USD**. Báo cáo kiểm thử lấy một tỷ giá khác **25.160 VND/USD**. Tính hai giá trị VND và chênh; nêu điều kiện để kết luận giao dịch sai.

### Ca D — Pricing unit bị hiểu sai

Một PO condition đặt **240.000 VND cho 100 KG**, số lượng **250 KG**. Người kiểm tra nhầm mức 240.000 thành giá **mỗi KG**. Tính net đúng và net theo cách nhầm; sai lệch thuộc lớp nào?

### Ca E — Giá bán và VAT

Sales invoice **10 EA × 1.500.000 VND/EA** có discount **10%** trên base; thuế giả định 8% trên net sau discount. Không có các điều kiện khác. Tính base, net, VAT và gross. Nếu FI revenue bằng net nhưng AR bằng gross, có chênh về bản chất không?

### Ca F — Expense đúng tiền nhưng cost center sai

Supplier invoice dịch vụ **30.000.000 VND** chưa thuế, FI ghi expense đúng G/L và AP đúng số tiền; tuy nhiên cost center trên FI/CO line là **CC-901**, trong khi PO và phê duyệt chi phí chỉ định **CC-900**. Báo cáo CO CC-900 thiếu 30 triệu. Tên lỗi là gì và vì sao không được post thêm một expense 30 triệu?

### Ca G — Material valuation khác giá PO

PO mua 10 EA vật tư được định giá theo **standard price 90.000 VND/EA**; PO net price **100.000 VND/EA**, không có thuế/chi phí phụ, toàn bộ hàng đã GR. Báo cáo inventory value ở GR là **900.000 VND**, trong khi PO net amount **1.000.000 VND**. Có đủ căn cứ kết luận sai giá GR không? Nêu nguồn chênh lệch có thể hợp lệ và nơi kiểm tra.

### Ca H — Multiple problems on one invoice

Một invoice được duyệt ở **20 EA × 500.000 VND**, VAT **8%**. Người nhập thực tế ghi **21 EA × 500.000 VND**, rate VAT **10%**. Tính net, tax và gross chuẩn so với thực tế. Phân biệt **lỗi quantity** và **lỗi tax rate**, tránh quy toàn bộ delta gross vào một nguyên nhân.

### Ca I — Billing FI vào sai tài khoản

Billing item net **12.000.000 VND**, VAT giả định **960.000 VND**, gross AR **12.960.000 VND**. Pricing đúng nhưng FI revenue post vào G/L không thuộc nhóm doanh thu theo thiết kế. Customer/material account assignment groups và account key đã được xác nhận hợp lệ, còn entry account determination tương ứng sai. Root cause và nhóm chủ quản là gì?

### Ca J — PO expense hay stock?

Một nhân viên đặt mua vật tư để nhập kho nhưng chọn PO item **direct consumption với account assignment category K**, rồi thấy FI ghi expense vào cost center. Cần kiểm tra gì trước khi khẳng định OBYC sai, và vì sao không được chỉ ghi Nợ Inventory/Có Expense bằng journal để làm báo cáo khớp?

## 16. Đáp án tự đối chiếu

**A — PRICE và VAT là hệ quả.** Net chuẩn = 15 × 800.000 = **12.000.000 VND**; VAT chuẩn = **960.000 VND**, gross chuẩn = **12.960.000 VND**. Invoice thực tế net = 15 × 840.000 = **12.600.000 VND**; VAT = **1.008.000 VND**, gross = **13.608.000 VND**. Delta net **+600.000**, VAT **+48.000**, gross **+648.000 VND**. Ưu tiên kiểm tra unit price, PO condition/invoice amount; không đổi tax rate 8%.

**B — TAX.** VAT chuẩn = 18.000.000 × 8% = **1.440.000 VND**; VAT sai 10% = **1.800.000 VND**, chên **360.000 VND**. Gross chuẩn **19.440.000**, gross sai **19.800.000 VND**. Net không đổi nên không có bằng chứng sai giá; kiểm tra code/rate, tax procedure, ngày và tài liệu thuế được duyệt.

**C — CURRENCY cần xác minh.** VND theo rate được duyệt = 2.500 × 25.000 = **62.500.000 VND**. Theo rate dùng kiểm thử = 2.500 × 25.160 = **62.900.000 VND**. Delta **400.000 VND**. Vì USD **2.500** không đổi, không kết luận sai giá USD. Xem FI exchange rate/date/type, quotation, approval và ledger; chỉ lỗi nếu rate thực post trái quy định cho chứng từ đó.

**D — PRICE/PRICING UNIT.** Giá đúng = 240.000 / 100 = **2.400 VND/KG**; net đúng = 250 × 2.400 = **600.000 VND**. Nếu nhầm 240.000 VND/KG, net thành **60.000.000 VND**, cao hơn **59.400.000 VND**. Kiểm tra order unit, pricing unit, conversion factor và condition record; không sửa gross/tax trước khi sửa base.

**E — SD PRICING/TAX.** Base = 10 × 1.500.000 = **15.000.000 VND**. Discount 10% = **1.500.000**; net = **13.500.000**; VAT 8% = **1.080.000**; gross = **14.580.000 VND**. Revenue bằng net và AR bằng gross là **bản chất đúng**, phần chênh **1.080.000** thuộc output tax theo giả định. Kiểm tra FI tax line và account determination.

**F — ACCOUNT_ASSIGNMENT.** **G/L và tổng expense đã đúng**, nhưng receiver CO sai CC-901/CC-900. Cần truy PO assignment, cost center master, validation/substitution và posting. Ghi thêm 30 triệu sẽ **nhân đôi chi phí**; sửa/repost object bằng chức năng và phê duyệt phù hợp, đối chiếu CO cả hai cost centers.

**G — Chưa đủ căn cứ báo sai.** Standard price 10 × 90.000 = **900.000 VND**; PO price 10 × 100.000 = **1.000.000 VND**. Chên **100.000 VND** có thể được hạch toán theo **price difference**/GR-IR ở cơ chế định giá chuẩn theo cấu hình; kiểm tra material price control, movement/material doc, PO price, FI lines và invoice status. Không đổi standard price tùy tiện để khớp PO.

**H — Hai nguồn độc lập: quantity và tax rate.** Chuẩn: net = 20 × 500.000 = **10.000.000 VND**; tax 8% = **800.000**; gross = **10.800.000 VND**. Thực tế: net = 21 × 500.000 = **10.500.000**; tax 10% = **1.050.000**; gross = **11.550.000 VND**. Tổng delta gross = **750.000**. Nếu phân tích theo **thứ tự quantity trước, tax sau**: quantity tăng 1 EA làm net **+500.000** và VAT ở 8% **+40.000**; sau đó rate tăng từ 8% đến 10% trên net mới 10,5 triệu làm VAT tăng tiếp **+210.000**. Tổng **500.000 + 40.000 + 210.000 = 750.000 VND**. Không gọi toàn bộ 250.000 chênh VAT là lỗi thuế suất; **40.000** do quantity/base.

**I — ACCOUNT_ASSIGNMENT/CONFIG.** Price/tax/gross đều đúng; entry xác định revenue account sai cho một **tổ hợp được duyệt** là lỗi **revenue account determination**, ví dụ VKOA ở hệ thống hỗ trợ. SD–FI Functional phối hợp FI GL owner theo change control; retest billing/accounting transfer và tài khoản doanh thu đúng, không sửa giá hoặc tax.

**J — TRANSACTION trước, chưa đủ căn cứ CONFIG.** Kiểm tra material type/valuation, PO item, account assignment category K, quyết định mua tồn hay mua tiêu dùng, GR và FI account assignment. Nếu nghiệp vụ đáng ra là **stock procurement** nhưng người dùng chọn **direct consumption**, cần sửa source transaction theo quyền và xử lý chứng từ đã post nếu có. Journal Nợ Inventory/Có Expense không tự tạo **MM stock quantity/value** hoặc sửa PO/GR, có thể làm MM–FI không khớp.

## 17. Tài liệu tham khảo và thuật ngữ

Khi áp dụng ở dự án, tra **SAP Help Portal và tài liệu cấu hình của đúng SAP release/edition** để xác nhận quy trình và ứng dụng hỗ trợ:

- **Purchasing Conditions / Price Determination**: nguồn giá mua, pricing unit, scale, discount, planned delivery costs và PO history.
- **Logistics Invoice Verification**: kiểm tra supplier invoice, price/quantity variance, tolerance, invoice block, debit/credit memo.
- **Sales Pricing and Billing**: pricing procedure, access sequence, base/discount/tax condition, copy control và revenue accounting transfer.
- **Tax Determination and Tax Posting**: tax procedure/code, tax classification, input/output tax, non-deductible tax và account determination.
- **Currency Translation and Exchange Rate Differences**: currency types, rate type/date, direct/indirect quotation, clearing/realized FX và period-end valuation.
- **Automatic Account Determination and Controlling Integration**: MM–FI valuation class/transaction key, SD–FI revenue account, CO cost center/order/WBS và account assignment validation.
- **SAP S/4HANA Universal Journal, Inventory Management, AP/AR**: truy vết actual journal, material document, reconciliation, ledger và posting date.

**Thuật ngữ:** **Net amount** = giá trị trước thuế; **gross amount** = giá trị gồm thuế theo quy tắc; **tax base** = cơ sở chịu thuế; **pricing unit** = số đơn vị mà một mức giá áp dụng; **UoM** = đơn vị tính; **OBYC** = điểm vào cấu hình xác định tài khoản MM–FI trong môi trường hỗ trợ; **VKOA** = xác định tài khoản doanh thu SD–FI trong môi trường hỗ trợ; **GR/IR** = hàng đã nhận/hóa đơn đã nhận; **PPV/PRD** = price variance/price difference theo cơ chế phù hợp; **CO object** = đối tượng nhận chi phí/quản trị; **FX** = foreign exchange/tỷ giá; **FCV** = foreign currency valuation; **reversal** = bút toán đảo; **source of truth** = nguồn chứng từ/định nghĩa được phê duyệt.

**Nguyên tắc cốt lõi:** Trước khi kết luận sai giá, thuế, tiền tệ hoặc account assignment, hãy **so cùng chứng từ–item, lượng/UoM, kỳ, đồng tiền, tài khoản và trạng thái**; truy **condition/tax/rate/account determination thực tế**, rồi mới phân loại nguyên nhân **CONFIG, MASTER_DATA hoặc TRANSACTION**. Một **net amount đúng** không chứng minh **VAT, FX và CO receiver** đúng; một **gross amount đúng** không chứng minh **G/L, tồn kho và sổ phụ** đúng. Chỉ đóng sai lệch khi có **chứng từ nguồn–đích, bút toán, phê duyệt và kết quả đối chiếu sau xử lý**.
