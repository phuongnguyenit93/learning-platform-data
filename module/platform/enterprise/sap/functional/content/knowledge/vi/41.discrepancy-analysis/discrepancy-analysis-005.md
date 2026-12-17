# Kiểm tra account determination, field status và dữ liệu ảnh hưởng ghi sổ

## 1. Bối cảnh và mục tiêu

Trong **SAP Functional**, một giao dịch mua hàng, xuất kho, bán hàng hoặc nhập chứng từ FI có thể đi đến bước **ghi sổ (posting)** nhưng bị từ chối, ghi vào tài khoản không mong muốn, thiếu chiều kế toán hoặc có bút toán khác kỳ vọng. Ba nhóm nguyên nhân thường liên quan chặt chẽ:

1. **Account determination (xác định tài khoản):** Hệ thống chọn G/L nào cho một loại giao dịch, dựa trên quy tắc cấu hình và dữ liệu trên chứng từ?
2. **Field status (trạng thái trường nhập):** Khi một G/L được chọn, các trường như cost center, profit center, business area, assignment hoặc text được **bắt buộc, cho phép nhập, ẩn hay hiển thị** thế nào?
3. **Dữ liệu ảnh hưởng ghi sổ:** Những thuộc tính nào của material, valuation class, business partner, tax code, movement type, document type, posting key, sales account assignment group, controlling object, kỳ và organization khiến kết quả ghi sổ khác nhau?

Ví dụ, cùng một vật tư có thể được nhập về **tồn kho** khi PO mua cho stock, nhưng vào **chi phí cost center** khi PO có account assignment phù hợp. Hai nghiệp vụ đều “mua vật tư” nhưng **đối tượng nhận chi phí, account determination và trường bắt buộc** có thể khác. Nếu sửa G/L trong FI một cách tùy tiện khi lỗi thật nằm ở valuation class hay cost center, có thể khiến bút toán cân nhưng **sai bản chất kế toán**.

Bài thuộc chương **Chẩn đoán sai lệch** của dịch vụ **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu master data, chứng từ và bút toán giữa FI/CO/MM/SD/PP để xác định nguyên nhân gốc. Sau bài này, người học có thể:

- Truy **chứng từ nguồn → quy tắc chọn tài khoản → chứng từ kế toán** bằng khóa tham chiếu và các chiều tổ chức.
- Phân biệt **account determination** với **account assignment**, **field status** và **validation/substitution**.
- Phân tích account determination điển hình của **MM-IM/MM Purchasing, SD billing, FI AR/AP, tax và CO**.
- Chẩn đoán lỗi **G/L không tìm thấy, cost center bắt buộc, trường bị suppress, profit center thiếu** mà không phá dữ liệu nguồn.
- Lập **test matrix** và bộ bằng chứng trước/sau điều chỉnh cấu hình, master data hoặc chứng từ.

**Lưu ý phiên bản:** Nội dung dùng khái niệm phổ biến của SAP ERP/ECC và SAP S/4HANA. Transaction như **OBYC, VKOA, FS00, OBC4, OB40** là các điểm kiểm tra thường gặp trong hệ thống tương ứng; SAP S/4HANA có thể cung cấp **Fiori apps**, cách hiển thị Universal Journal và tùy chọn cấu hình khác. Điều kiện thực thi phụ thuộc release, scope item, localization, document type, valuation và tài khoản. Không giả định một mã giao dịch/tên bảng hoặc một mẫu hạch toán đúng với mọi doanh nghiệp.

## 2. Tách bốn câu hỏi trước khi chẩn đoán

| Câu hỏi | Bản chất | Ví dụ | Không được nhầm với |
| --- | --- | --- | --- |
| **G/L nào được chọn?** | Account determination | GI 261 ghi vào tài khoản tiêu hao nguyên liệu, GR 101 ghi vào tồn kho và GR/IR | Việc nhập cost center, profit center |
| **Chi phí được gán cho ai?** | Account assignment / CO object | Cost center C100, production order OR1001, WBS element | G/L là một đối tượng CO |
| **Trường nào được phép/bắt buộc?** | Field status, screen control | G/L chi phí yêu cầu cost center; G/L khác ẩn cost center | Account determination tự điền cost center |
| **Có được post không, có bị bổ sung giá trị không?** | Validation, substitution, derivation, authorization và business rules | Validation từ chối company code–profit center sai; substitution điền assignment | Field status hoặc account mapping là cơ chế duy nhất |

### 2.1. Account determination không tự giải quyết account assignment

Một tài khoản chi phí có thể được chọn **đúng G/L** nhưng vẫn cần **cost center/production order/WBS** để ghi nhận trong CO. Trong SAP S/4HANA, các tài khoản P&L thích hợp thường gắn với cấu trúc **G/L/cost element** và yêu cầu đối tượng CO; với ERP/ECC cổ điển có các cấu hình cost element riêng tùy release. **Default account assignment** chỉ được dùng nếu có quy tắc hợp lệ, chẳng hạn **OKB9** trong các tình huống hỗ trợ, hoặc cơ chế tự suy dẫn phù hợp; không nên dùng default để che thiếu thông tin nghiệp vụ từ chứng từ gốc.

### 2.2. Field status không chọn G/L

**Field status group** nằm trên master G/L ở phạm vi company code và được cấu hình trong **field status variant** gán cho company code. Khi kết hợp với **posting key** và các kiểm soát theo giao dịch, nó quyết định trạng thái trường trên dòng hạch toán. Field status không thay thế mapping G/L của MM hay SD, dù kết quả chọn G/L sẽ dẫn đến **bộ quy tắc nhập trường khác nhau**.

### 2.3. Dữ liệu nguồn có thể làm kết quả hạch toán thay đổi

Một thay đổi nhỏ như **valuation class**, **account assignment category**, **movement type**, **customer/material account assignment group**, **tax code**, **posting date** hoặc **company code** có thể kích hoạt tài khoản khác. Khi điều tra, trước tiên cần giữ bản chụp **giá trị thực tế trong chứng từ**; đừng tự điền lại theo ký ức hoặc thông số ở master hiện tại nếu chứng từ đã được post trước khi master thay đổi.

## 3. Toàn cảnh luồng xác định tài khoản

~~~mermaid
flowchart TD
    A["Chứng từ nguồn: PO, material movement, billing, FI invoice"] --> B["Ngữ cảnh: company code, chart of accounts, plant, valuation area"]
    B --> C["Đối tượng & dữ liệu: material/BP, movement, tax, account assignment"]
    C --> D{"Bước xác định G/L theo nghiệp vụ"}
    D -->|"MM"| E["Transaction/account key, valuation class, modifier..."]
    D -->|"SD"| F["Revenue account key + access sequence + account assignment groups..."]
    D -->|"FI/AR/AP/Tax"| G["G/L nhập trực tiếp hoặc master/reconciliation/tax mapping"]
    E --> H["G/L và accounting line đề xuất"]
    F --> H
    G --> H
    H --> I["Field status + posting key + account assignment/derivation"]
    I --> J{"Đầy đủ dữ liệu, validation, period, quyền?"}
    J -->|"Không"| K["Log lỗi: xác định cơ chế nào chặn"]
    J -->|"Có"| L["Material/accounting/CO documents theo thiết kế"]
    K --> M["Sửa đúng dữ liệu hoặc cấu hình, kiểm thử lại"]
    M --> C
    L --> N["Đối chiếu tài khoản, kỳ, số tiền, CO object và chứng từ nguồn"]
~~~

Sơ đồ là **luồng phân tích nghiệp vụ**, không có nghĩa trong SAP mọi nghiệp vụ phải qua đúng một trình tự màn hình. Trong nhiều giao dịch MM/SD, G/L được suy ra từ quy tắc; trong FI manual posting, người dùng có thể nhập G/L nhưng vẫn chịu field status và validations. Những tài khoản reconciliation như AR/AP thường được dẫn từ **master của customer/vendor** và không được xử lý giống G/L chi phí nhập thủ công.

### 3.1. Các khóa tổ chức phải ghi trong phiếu điều tra

| Chiều | Vai trò | Nếu bỏ qua |
| --- | --- | --- |
| **Company code** | Sổ pháp nhân, chart of accounts được dùng, kỳ và tiền tệ | Cùng G/L nhưng kiểm soát FI khác giữa công ty |
| **Chart of accounts** | Tập tài khoản và quy tắc account determination liên quan | Tra cấu hình của chart không dùng tại company code |
| **Plant / valuation area** | Phạm vi định giá vật tư; có thể gắn với valuation grouping code | Không hiểu vì sao plant khác chọn G/L khác |
| **Storage location / stock type** | Phạm vi lượng tồn và nghiệp vụ movement | Nhầm chuyển kho số lượng với ghi sổ giá trị |
| **Controlling area / cost center / order / WBS** | Đối tượng chi phí, hiệu lực và phân quyền CO | G/L đúng nhưng lỗi thiếu hoặc không hợp lệ CO object |
| **Sales organization / distribution channel / division** | Dữ liệu giá và doanh thu từ SD | Truy nhầm account determination hoặc billing context |
| **Fiscal year / posting period / document date** | Kỳ ghi sổ và hiệu lực dữ liệu/tỷ giá | Đổ lỗi vào tài khoản trong khi kỳ đóng |
| **Currency / valuation method** | Đơn vị tiền và cách đánh giá | Chênh số tiền bị kết luận nhầm là chọn sai G/L |

## 4. Kiểm tra account determination trong MM (mua hàng và tồn kho)

### 4.1. Khi nào MM tự xác định tài khoản?

Trong SAP MM/Inventory Management, các **goods movements** có tác động giá trị có thể tạo **material document** và **accounting document**. Hệ thống dựa trên movement type, tính chất cập nhật giá trị, valuation area, valuation class, chart of accounts, valuation grouping, transaction/event key và các **account modifiers** liên quan. Các yếu tố cấu hình account determination thường được khảo sát trong **OBYC** trên hệ thống dùng cơ chế này.

| Transaction/event key thường gặp | Ý nghĩa tổng quát | Điểm cần kiểm |
| --- | --- | --- |
| **BSX** | Inventory posting (tồn kho được định giá) | G/L inventory theo valuation class/valuation grouping khi áp dụng |
| **WRX** | GR/IR clearing | G/L clearing của nhập hàng từ PO theo quy tắc |
| **GBB** | Offset posting for inventory (các loại xuất/chuyển/điều chỉnh) | Account modifier, movement type, valuation class và bối cảnh nghiệp vụ |
| **PRD** | Price difference | Giá chuẩn/price variance và điều kiện post chênh |
| **KBS** | Account-assigned goods movements theo quy tắc hỗ trợ | Có thể phản ánh account assignment từ PO; không tự coi là G/L tồn kho |

**Không suy luận** rằng mỗi movement type luôn dùng một G/L duy nhất hoặc mọi GI 261 đều đi qua cùng account modifier. Ví dụ, xuất vật tư cho production order, cost center, sales order stock hoặc special stock có thể kích hoạt logic khác. Cần kiểm tra **movement type, transaction key, account grouping code, PO/account assignment** và master data thực tế. Một movement không có giá trị hoặc chỉ chuyển bin nội bộ có thể không sinh bút toán FI.

### 4.2. Valuation class và material master

**Valuation class** (trên dữ liệu định giá vật tư tại valuation area thích hợp) thường giúp phân loại vật tư vào G/L. Hai vật tư cùng plant nhưng valuation class khác nhau có thể tạo tài khoản tồn kho/tiêu hao khác. Một vật tư cùng mã nhưng valuation type/split valuation hoặc định giá khác có thể cần kiểm tra dữ liệu cụ thể theo kỳ và phân loại.

| Vật tư minh họa | Valuation class giả lập | Kỳ vọng theo cấu hình dự án |
| --- | --- | --- |
| RM-STEEL | 3000 | Nhập tồn nguyên liệu ở G/L tồn kho nguyên liệu |
| FG-BOX | 7920 | Nhập tồn thành phẩm ở G/L tồn kho thành phẩm |
| SVC-MAINT | Không phải luồng stock material thông thường | Chi phí dịch vụ đi theo account assignment/PO và invoice |

Mã valuation class **3000/7920** trong bảng chỉ là **dữ liệu giả lập**; ý nghĩa và G/L thực tế phải đọc từ cấu hình doanh nghiệp. Nếu G/L tồn kho bị chọn nhầm, hãy hỏi **vật tư nào, valuation area nào, class nào, transaction key nào**, không đổi trực tiếp tài khoản BSX chỉ vì thấy một chứng từ sai.

### 4.3. Stock PO khác account-assigned PO

**Stock PO:** Hàng nhập vào tồn kho được định giá; mô hình minh họa thường có **Nợ inventory / Có GR-IR** tại GR, nếu nghiệp vụ và giá trị thỏa điều kiện. **Account-assigned PO:** Mua dùng trực tiếp cho cost center/order/asset/project; hạch toán có thể vào **expense/asset hoặc đối tượng assignment** thay vì inventory, tùy category và nghiệp vụ. Các dòng tài khoản trên invoice còn phụ thuộc GR-based invoice verification, invoice difference, thuế và các thiết lập khác.

| Đầu vào PO | Kết quả mong đợi cần xác minh |
| --- | --- |
| Category stock, material có valuation class hợp lệ | G/L inventory được suy ra qua định giá/movement |
| Category **K** cho cost center theo mô hình hỗ trợ | Chi phí và cost center bắt buộc hoặc được dẫn đúng; không giả định tăng tồn |
| Category **F** cho order theo quy trình hỗ trợ | Chi phí gắn đối tượng order hợp lệ, không nhầm với lệnh mua |
| Category **A** hoặc account assignment cho asset | Quy tắc asset accounting, loại chi phí vốn hóa và hạch toán phù hợp |

Chữ **K/F/A** là mã thường gặp trong nhiều hệ thống SAP; tài liệu dự án phải kiểm tra danh mục account assignment categories và quyền chọn G/L/CO object đã triển khai. Không dùng ví dụ này để suy ra một movement type duy nhất cho mọi account-assigned PO.

### 4.4. Ví dụ GI 261 và lỗi gán đối tượng

Một lệnh sản xuất **PRD-DEMO-01** xuất **100 KG RM-STEEL** giá chuẩn giả lập **40.000 VND/KG**. Giả sử hệ thống có hạch toán giá trị theo chuẩn và G/L tiêu hao phù hợp đã được cấu hình:

- **Số lượng xuất ròng:** 100 KG, theo material document GI hợp lệ.
- **Giá trị tiêu hao minh họa:** 100 × 40.000 = **4.000.000 VND**.
- **Ảnh hưởng nghiệp vụ:** giảm inventory vật tư **4.000.000 VND**, ghi nhận tiêu hao/actual cost vào production order **4.000.000 VND**, qua G/L và đối tượng CO theo cấu hình.

Nếu G/L được xác định đúng nhưng **production order reference không hợp lệ**, hệ thống vẫn có thể từ chối ghi sổ. Ngược lại, nếu order đúng mà valuation class hoặc account key sai, tài khoản tiêu hao có thể bị chọn sai. Cần truy **material document, movement, valuation class, G/L, order, posting date và CO actual** sau khi post, không kết luận từ thông báo lỗi chung.

## 5. Kiểm tra account determination trong SD (bán hàng và ghi nhận doanh thu)

### 5.1. Nguồn xác định G/L doanh thu

Trong các luồng **SD billing → FI accounting**, hệ thống có thể chọn G/L doanh thu thông qua **revenue account determination**. Điểm kiểm tra cấu hình thường gặp là **VKOA** đối với kiến trúc sử dụng cơ chế này. Logic account determination liên quan đến **condition technique**, các **account determination keys/account keys** gắn với pricing conditions, chart of accounts, sales organization, **account assignment group của customer và material** cùng các trường trong access sequence được cấu hình.

**Cần tách rõ** việc xác định *doanh thu* khỏi các cơ chế khác:

- **Revenue account:** thường được suy ra qua SD account determination; có thể phân biệt theo loại doanh thu/hàng hóa/khách hàng.
- **Customer reconciliation account:** thuộc master customer/business partner theo company code, không phải đơn thuần là kết quả VKOA.
- **Output tax:** có tax code/condition và **tax account determination** theo localization và cấu hình FI/SD liên quan.
- **Chi phí giá vốn (COGS) khi PGI:** thường đi qua MM goods movement/account determination của nghiệp vụ xuất tồn, không chọn từ revenue account determination.
- **Pricing condition không post FI:** không phải mọi condition hiển thị trên pricing đều có dòng G/L độc lập; cần kiểm tra account key, statistical status và cấu hình.

### 5.2. Chuỗi kiểm tra từ sales order đến FI

| Bước | Dữ liệu/cấu hình cần xác minh | Vấn đề điển hình |
| --- | --- | --- |
| **Sales order** | Customer, material, sales area, pricing, account assignment groups | Chọn nhóm tài khoản của khách hàng/vật tư không đúng |
| **Outbound delivery/PGI** | Movement, stock valuation, plant và item category liên quan | Giá vốn sai tài khoản dù doanh thu FI đúng |
| **Billing** | Billing type, pricing conditions, revenue account key, tax determination | Account key thiếu hoặc điều kiện không được ghi sổ |
| **Revenue account determination** | Chart, account determination group, access sequence, account key, VKOA mapping | Không tìm thấy G/L hoặc chọn G/L doanh thu ngoài kỳ vọng |
| **Accounting transfer** | Company code, document status, posting date, G/L, reconciliation/tax line | Billing tạo thành công nhưng FI chưa được post |

Ví dụ, doanh nghiệp muốn doanh thu **hàng nội địa** và **xuất khẩu** về hai G/L khác nhau. Không phải chỉ thay customer material ID là đủ: phải xem **tax/classification, account assignment group, pricing/account key, sales area và bảng mapping** mà doanh nghiệp đã dùng. Cùng một customer group có thể vẫn tạo tài khoản khác nếu các access keys khác nhau.

### 5.3. Ví dụ doanh thu và giá vốn là hai luồng quyết định khác nhau

Giả sử công ty bán **10 EA FG-BOX**, giá bán chưa thuế **150.000 VND/EA**, thuế đầu ra **10% giả định**; giá vốn theo tồn được định giá **80.000 VND/EA**, không có phụ phí hay điều chỉnh khác.

| Sự kiện | Số tiền VND | Nơi xác định G/L chính |
| --- | ---: | --- |
| Billing: net revenue = 10 × 150.000 | **1.500.000** | **SD revenue account determination** |
| Billing: output tax giả định | **150.000** | Tax determination/account mapping |
| Billing: customer receivable | **1.650.000** | Customer reconciliation account |
| PGI: inventory giảm = 10 × 80.000 | **800.000** | MM valuation/account determination |
| PGI: COGS ghi nhận | **800.000** | Offset posting/account determination theo hàng xuất |

Đây là **hai sự kiện**: PGI làm giảm tồn và thường tạo chi phí giá vốn; billing tạo khoản phải thu/doanh thu/thuế khi được chuyển FI hợp lệ. Nếu doanh thu vào tài khoản sai nhưng COGS đúng, ưu tiên điều tra **SD mapping**. Nếu doanh thu đúng nhưng giá vốn vào tài khoản sai, ưu tiên **MM movement/valuation**. Không đổi VKOA để chữa lỗi BSX/GBB hoặc thay đổi tài khoản COGS để sửa lỗi VAT.

## 6. FI/AR/AP, thuế và các tài khoản trực tiếp

### 6.1. Tài khoản do người dùng nhập và tài khoản hệ thống dẫn

| Loại dòng | Cách chọn G/L điển hình | Bằng chứng cần đối chiếu |
| --- | --- | --- |
| **Manual G/L posting** | Người dùng chọn G/L, subject to field status/authorization/validation | G/L company-code segment, posting key, assignment và document |
| **Customer receivable** | Reconciliation account từ customer/BP company-code data | Customer master, FI document, posting key và G/L tổng hợp |
| **Vendor payable** | Reconciliation account từ supplier/BP company-code data | Supplier master, invoice, reconciliation account |
| **Input/output tax** | Tax code, tax procedure và tax account determination, thường kiểm tra **OB40** trong cơ chế phù hợp | Tax base/amount, tax lines, tax G/L và posting date |
| **Bank clearing/payment** | House bank/account symbol, payment program hoặc account mapping tùy quy trình | Payment/clearing reference, G/L bank, FX difference |
| **CO cost object postings** | G/L/cost element cùng cost center/order/WBS và derivation | CO actual, account assignment và FI/Universal Journal |

**Reconciliation account** là tài khoản tổng hợp liên kết subledger AR/AP; không xử lý một khoản khách hàng bằng cách post thủ công lên reconciliation G/L thông thường. Nếu master customer/vendor thiếu hoặc sai reconciliation account, cần xác định **company code segment, business partner role, thời điểm chứng từ** và sửa theo quy trình dữ liệu chủ. Không tự cập nhật trực tiếp G/L reconciliation để bỏ qua đối tượng công nợ.

### 6.2. Thuế đúng số nhưng sai tài khoản

Một hóa đơn có **tax base = 1.000.000 VND**, thuế đầu vào giả định **10% = 100.000 VND**. Nếu tax code phù hợp và cho phép khấu trừ, tài khoản thuế được xác định theo cấu hình. Trường hợp tax amount **100.000 VND** nhưng vào G/L thuế đầu ra thay vì đầu vào, số học tổng hóa đơn có thể vẫn cân; tuy vậy **account determination thuế sai**.

Cần kiểm tra **tax code, tax procedure, input/output tax indicator, tax account key, G/L được mapping, country/company code và tax date**. Trường hợp **non-deductible input tax**, phần thuế có thể được phân bổ vào chi phí hoặc giá trị tài sản tùy nghiệp vụ; không mặc định toàn bộ thuế luôn hiện thành một dòng G/L thuế được khấu trừ. **Withholding tax** có cơ chế loại và thời điểm xử lý riêng, không cộng lẫn một cách cơ học vào VAT.

### 6.3. Lý do chọn đúng G/L nhưng không post được

Một G/L có thể **bị chặn ghi sổ**, không được phép dùng ở company code, có thiết lập chỉ dành cho loại nghiệp vụ nhất định hoặc chịu kiểm soát từ **tax category, open item management, reconciliation setting, posting period, authorization, CO object hoặc document splitting**. Chẩn đoán cần tách **“account not determined”** khỏi **“account determined but not postable”**; việc thấy mã tài khoản trong simulation chưa đủ chứng minh posting sẽ thành công.

## 7. Field status: bắt buộc, tùy chọn, ẩn và hiển thị

### 7.1. Field status group và field status variant

Trong FI, **field status group** được gán cho G/L ở segment theo company code; các nhóm được định nghĩa trong **field status variant**, còn variant được gán cho company code. Một điểm khảo sát cấu hình điển hình là **OBC4**; có thể kiểm tra nhóm được gán trong **FS00** hoặc công cụ quản lý G/L tương ứng. Hệ thống còn xét **posting key field status** và các cơ chế kiểm soát khác.

Các trạng thái thường gặp:

| Trạng thái | Ý nghĩa | Biểu hiện |
| --- | --- | --- |
| **Required entry** | Trường bắt buộc có giá trị hợp lệ | Nếu trống, hệ thống báo lỗi hoặc từ chối post |
| **Optional entry** | Trường được phép nhập nhưng có thể bỏ trống | Người dùng có thể cung cấp nếu nghiệp vụ cần |
| **Suppress** | Trường không được nhập theo logic field status | Có thể không hiển thị trên màn hình nhập hoặc bị từ chối nếu giá trị xuất hiện |
| **Display** khi cơ chế hỗ trợ | Xem giá trị nhưng không thay đổi theo giao diện/quy tắc | Không tương đương bắt buộc nhập |

Việc field hiển thị thế nào còn tùy **app, posting interface và tình huống giao dịch**. Không suy rằng một trường “không nhìn thấy” trên Fiori là do G/L suppress; có thể do layout/UI, account assignment derivation hoặc role. Cần truy trạng thái trường ở **G/L, posting key và giao dịch thực tế**.

### 7.2. Kết hợp posting key và G/L field status

**Posting key** điều khiển một số đặc tính của line item, như loại account, debit/credit và field control. Khi field status từ posting key và G/L được kết hợp, có thể phát sinh xung đột:

- Một nguồn yêu cầu **Required**, nguồn kia yêu cầu **Suppress**: không thể đồng thời bắt buộc điền và cấm nhập; giao dịch có thể bị lỗi field status.
- Một nguồn **Optional**, nguồn kia **Required**: phải thỏa yêu cầu bắt buộc theo cơ chế tổng hợp.
- Một nguồn **Suppress**, nguồn kia **Optional**: không được suy người dùng có thể nhập chỉ vì một nguồn cho phép.

**Không tự đưa ra một “bảng mức ưu tiên” tuyệt đối cho mọi loại trường** vì SAP còn có trường đặc biệt/kiểm soát khác, cách nhập qua giao dịch cụ thể và giao diện lập chứng từ. Với lỗi thực, phải so **cặp posting key + G/L field status group** trên đúng company code, xác minh message và dữ liệu dẫn xuất.

### 7.3. Cost center, profit center và CO object không chỉ do field status

Trong sổ chi phí, **cost center** có thể được yêu cầu bởi cơ chế CO/cost element và nguyên tắc account assignment chứ không đơn giản chỉ bởi G/L field status. **Profit center** có thể được dẫn từ cost center, vật tư, sales order hoặc các đối tượng khác; ở môi trường kích hoạt **document splitting**, yêu cầu phân bổ profit center hoặc balancing segment có thể tạo lỗi sau khi line item tưởng như đầy đủ.

Ví dụ:

| Ngữ cảnh | Quan sát | Cách chẩn đoán |
| --- | --- | --- |
| G/L thuê văn phòng yêu cầu cost center | Nhập G/L đúng nhưng cost center rỗng | Kiểm tra field status, CO object requirement, account assignment nguồn |
| G/L expense suppress cost center trong khi CO yêu cầu | Người dùng không nhập được cost center, post lỗi | Xác định nguồn yêu cầu, giải quyết cấu hình mâu thuẫn hoặc luồng account assignment phù hợp |
| Profit center trống dù cost center có | Profit center derivation/master data không phù hợp | Kiểm tra cost center master, derivation, document splitting và kỳ |
| G/L asset/reconciliation không cho nhập cost center tự do | Field bị ẩn hoặc không hợp lệ | Xác minh bản chất G/L và quy trình, không mở trường tùy tiện |

### 7.4. Field status khác field selection ở chứng từ nguồn

Một PO có thể bắt buộc **account assignment category hoặc cost center** theo thiết lập của MM; còn FI line sau đó có **field status theo G/L/posting key**. Nếu MM source chưa có cost center, việc mở trường tại FI **không tự điền được dữ liệu nguồn**. Ngược lại, dữ liệu nguồn đã có cost center hợp lệ nhưng G/L đích suppress hoặc validation từ chối thì lỗi nằm ở lớp kiểm soát khi ghi sổ.

## 8. Dữ liệu chủ và cấu hình ảnh hưởng đến ghi sổ

| Dữ liệu/cấu hình | Thuộc lớp | Tác động thường gặp | Bằng chứng |
| --- | --- | --- | --- |
| **Material valuation class / price control** | MM master/valuation | G/L inventory/consumption, giá trị movement, price difference | Material valuation data, material doc, accounting doc |
| **Movement type, stock type, special stock** | MM transaction/config | Transaction key/modifier, số lượng và có/không tác động giá trị | Material document item và movement customizing |
| **Valuation grouping / chart of accounts** | Organizational/config | Chọn tập account determination phù hợp | Company/plant/valuation-area mapping |
| **PO account assignment category** | MM purchasing | Stock vs consumption/asset/order; CO object cần có | PO item/account assignment, GR/IR |
| **BP customer/supplier reconciliation account** | FI master | G/L AR/AP được dùng | BP company code data và invoice FI |
| **Customer/material account assignment group** | SD master | Revenue account determination | Sales area/material sales data, billing/pricing |
| **Tax code / tax account key** | FI/SD/MM tax | Dòng thuế và tài khoản thuế/chi phí | Tax condition, document tax lines |
| **G/L field status group, tax category, posting block** | FI G/L master | Required/suppress, tính được phép post | G/L company-code data |
| **Posting key/document type** | FI document/config | Debit/credit, account type và kiểm soát trường, loại chứng từ | FI posting line/document header |
| **Cost center, order, WBS validity** | CO master | Cho phép ghi nhận cost tại đối tượng đúng kỳ | CO master, status và actual postings |
| **Default account assignment / derivation** | FI/CO rules | Tự dẫn đối tượng thiếu theo thiết kế | Default/derivation configuration và kết quả dòng |
| **Validation/substitution** | FI/CO logic | Chặn sai dữ liệu hoặc bổ sung assignment | Rules, activation, error logs |
| **Posting period, currency, exchange rate** | FI controls | Không cho post, hoặc khác số tiền/kỳ | Posting date, period open, rate/factor |
| **Document splitting/profit center** nếu áp dụng | FI ledger/organizational logic | Yêu cầu segment/profit center và balancing | Ledger settings, derived fields, splitting log |

### 8.1. Không lấy số tiền sai làm bằng chứng duy nhất của account determination

Nếu G/L đúng nhưng amount khác dự kiến, xem **quantity × valuation price**, price control **S/V**, GR/IR differences, exchange-rate/date, tax base, rounding, reversal và material ledger/actual costing (nếu có). Account determination xác định **địa chỉ ghi sổ**; nó không quyết định toàn bộ **số tiền**. Ví dụ vật tư có standard price 40.000 VND/kg nhưng invoice price 42.000 VND/kg, chênh có thể được xử lý theo valuation/price difference đúng thiết kế chứ không phải luôn do BSX hoặc WRX sai.

### 8.2. Một master data đã đổi sau khi chứng từ post

Khi material chuyển valuation class hoặc customer đổi reconciliation account, các chứng từ lịch sử **không tự được diễn giải lại** theo master hiện tại. Với discrepancy đã phát sinh, phải so dữ liệu/hiệu lực **tại thời điểm posting**, kết quả tài khoản trên chứng từ đã post và lịch sử thay đổi được phép xem. Không chạy lại kết luận về chứng từ tháng trước chỉ dựa trên master data đã sửa hôm nay.

## 9. Quy trình chẩn đoán từ lỗi đến nguyên nhân gốc

### Bước 1 — Ghi bằng chứng trước khi thay đổi

Lưu nguyên văn **message class/number**, nội dung lỗi, transaction/app, người thực hiện, thời điểm, **company code, posting date, source document/item, transaction type, target G/L nếu có, cost object và currency**. Nếu chứng từ đã post, lưu **accounting document/fiscal year và material/billing document reference**; nếu chưa post, lưu mô phỏng (simulation) và trạng thái.

Phải phân biệt rõ **không tạo được chứng từ FI** với **đã tạo nhưng vào sai tài khoản**. Hai sự cố có cách khôi phục khác nhau. Không thử post đi post lại trên hệ thống sản xuất khi chưa biết tác động tạo chứng từ trùng.

### Bước 2 — Phân loại lỗi bằng câu hỏi quyết định

~~~mermaid
flowchart TD
    A["Sự cố khi ghi sổ hoặc đối chiếu FI"] --> B{"Đã có accounting document hợp lệ?"}
    B -->|"Chưa"| C{"Thông báo nói thiếu G/L/account determination?"}
    C -->|"Có"| D["Truy source fields và mapping MM/SD/Tax/AR-AP"]
    C -->|"Không"| E["Kiểm field status, CO object, validation, period, authorization"]
    B -->|"Có"| F{"G/L trên FI có sai so với thiết kế?"}
    F -->|"Có"| G["So source transaction, material/BP, account key, mapping"]
    F -->|"Không"| H{"Chiều CO/profit center hoặc số tiền sai?"}
    H -->|"Chiều sai"| I["Account assignment, derivation, master validity, splitting"]
    H -->|"Số tiền sai"| J["Valuation, price, UoM, tax, FX, rounding, reversal"]
    H -->|"Không"| K["Đối chiếu đã khớp; đóng hồ sơ"]
    D --> L["Sửa có kiểm soát và retest"]
    E --> L
    G --> L
    I --> L
    J --> L
    L --> M["Readback chứng từ nguồn + FI/CO + audit"]
~~~

**Quy tắc:** Một thông báo thiếu cost center **không chứng minh** account determination sai. Một chứng từ vào G/L sai **không chứng minh** field status sai. Phải xác định bước nào đã chạy thành công và bước nào từ chối/sửa đổi dữ liệu.

### Bước 3 — Truy khóa từ nguồn sang FI

Với **MM**, lấy PO/item (nếu có), material document/year/item, movement type, material/plant/valuation class, accounting document, FI line và cost object. Với **SD**, lấy sales order/delivery/billing/item, pricing conditions/account key, customer/material account assignment groups, accounting transfer status, FI revenue/AR/tax lines và PGI/COGS riêng. Với **FI trực tiếp**, lấy accounting document, document type, posting key, G/L, subledger BP, tax code, CO assignment.

Lưu cả **dấu Nợ/Có, currency, posting period và số tiền**. Không ghép theo số tiền trùng nhau: một invoice nhiều dòng hoặc một material document nhiều items có thể tạo nhiều accounting lines, một FI document có thể bao gồm tax và rounding/price differences.

### Bước 4 — Kiểm tra account determination đúng loại nghiệp vụ

| Nếu lỗi nằm ở… | Kiểm tra theo thứ tự |
| --- | --- |
| **GR/GI inventory** | Movement và account assignment → valuation area/valuation class/price control → transaction key/account modifier → account mapping/validity |
| **Invoice mua hàng** | PO/GR-IR/account assignment → invoice price/quantity → tax code → difference accounts → vendor reconciliation |
| **SD revenue** | Billing condition/account key → customer/material account assignment groups → sales context/chart → revenue account mapping |
| **AR/AP** | BP/customer/vendor master company-code data → reconciliation G/L → posting status và special G/L nếu có |
| **Tax** | Tax code/base/rate → tax account key/procedure → G/L/account determination → posting currency |
| **Manual FI/CO** | G/L master, posting key → field status → CO object/derivation/validation → authorization và period |

Nếu **account mapping thực sự thiếu**, lập thay đổi có phê duyệt bằng luồng cấu hình (transport/change control) theo kiến trúc triển khai. Không sửa bảng tài khoản bằng thao tác trực tiếp ngoài quy trình, và không dùng một **G/L mặc định chung** cho nhiều loại nghiệp vụ chỉ để vượt lỗi.

### Bước 5 — Kiểm tra G/L field status và account assignment

Khi đã biết G/L, mở đúng **company code segment** để xác minh field status group, posting block, tax category và thuộc tính thích hợp. Tra field status variant của company code, rồi so với **posting key** và tình huống nhập thực tế. Kiểm tra cost center/order/WBS có tồn tại, có hiệu lực, phù hợp controlling area, đã bị khóa hoặc có trạng thái không cho post không. Nếu có **default account assignment, substitution, validation**, đọc điều kiện kích hoạt và thứ tự kiểm soát có liên quan theo cấu hình.

### Bước 6 — Loại trừ lỗi không thuộc account determination

Nếu G/L và field status đều hợp lệ mà vẫn không ghi được, kiểm tra:

- **Posting period** đóng, ledger hoặc accounting principle không cho phép nghiệp vụ đang thực hiện.
- **Authorization** theo company code, G/L, cost center, posting action và business role.
- **Currency/rate/valuation** sai hoặc chưa xác định.
- **Document balancing**, document splitting, mandatory profit center/segment và các lỗi tích hợp.
- **Master data validity/status** của BP, material, cost center, asset, order, WBS.
- **Bút toán đã tồn tại**, reversal, duplicate interface hoặc message đã post một phần.

Đây là những lỗi “ảnh hưởng ghi sổ” nhưng **không được chữa bằng cách đổi account determination** nếu bản chất nguyên nhân khác.

### Bước 7 — Retest và so chứng từ sau sửa

Chạy lại **đúng ca đầu vào** trên môi trường kiểm soát; giữ bản chụp **trước/sau**, transaction, user, nguồn dữ liệu, số lượng, tiền, kỳ và accounting document. Nếu một giao dịch cũ đã post sai, phải theo quy trình **reversal/correction/repost** hợp lệ; thay đổi cấu hình **không tự viết lại chứng từ FI quá khứ**. Đảm bảo kiểm tra **các nghiệp vụ liên quan khác** vì thay đổi field status hoặc mapping dùng chung có thể ảnh hưởng nhiều quy trình.

## 10. Ví dụ xuyên phân hệ: từ PO đến FI và chi phí

### 10.1. Giả định bài học

Một công ty **C100**, plant **P100**, dùng tiền tệ **VND**. Với vật tư tồn kho **RM-A**, dữ liệu và cấu hình giả lập:

- PO mua **100 EA × 80.000 VND/EA** = **8.000.000 VND** trước thuế.
- Valuation class của RM-A được cấu hình để ghi **inventory G/L 15xxxx**; account key GR/IR chọn **G/L 33xxxx**. Các mã G/L dạng **xx** chỉ mang tính tượng trưng.
- Giả định nghiệp vụ có GR 101 được định giá đúng bằng PO net, không có split valuation, freight, material ledger adjustment hoặc chênh giá ở thời điểm GR.
- Supplier invoice cùng giá, **thuế đầu vào 10% giả định = 800.000 VND**, cho phép khấu trừ, nên **gross payable 8.800.000 VND**. G/L thuế **13xxxx**, vendor reconciliation **33yyyy** theo cấu hình minh họa.
- Chứng từ hạch toán được phép post trong cùng kỳ, không có payment hoặc reversal.

### 10.2. Hạch toán minh họa và nguồn account determination

| Bước | Nợ VND | Có VND | G/L/nguồn quyết định |
| --- | ---: | ---: | --- |
| GR 101: tăng inventory RM-A | **8.000.000** | – | Inventory G/L từ valuation class + transaction key BSX |
| GR 101: ghi GR/IR | – | **8.000.000** | GR/IR G/L theo key WRX và cấu hình |
| Supplier invoice: clear GR/IR | **8.000.000** | – | G/L GR/IR của luồng MM IV |
| Supplier invoice: input tax | **800.000** | – | Tax G/L theo tax code/điều kiện thuế |
| Supplier invoice: vendor payable | – | **8.800.000** | Reconciliation account của vendor |

Sau GR và invoice hợp lệ, **tổng Nợ = tổng Có theo từng chứng từ**; hàng tồn tăng giá trị **8.000.000 VND** và vendor payable là **8.800.000 VND** (chưa thanh toán), còn tài khoản GR/IR của phần đã đối chiếu theo giả định có số dư ròng **0 VND**. Không cộng Nợ GR và Nợ invoice như hai lần nhập kho. Thuế **800.000 VND** là một dòng riêng, không tính vào inventory trong giả định thuế được khấu trừ.

### 10.3. Ba lỗi có số tiền giống nhau nhưng cách sửa khác nhau

| Tình huống | Quan sát | Nguyên nhân phải kiểm trước | Không nên làm |
| --- | --- | --- | --- |
| **A — chọn sai inventory G/L** | GR Nợ **15yyyy** thay vì 15xxxx nhưng số tiền vẫn 8 triệu | Valuation class, plant/valuation area, BSX/account mapping, thay đổi master | Bỏ qua vì hai tài khoản đều là tài sản |
| **B — lỗi bắt buộc cost center** | PO account-assigned cho expense G/L **64xxxx**, FI báo thiếu cost center | Category K, PO cost center, G/L field status, CO requirement, default/derivation | Đổi sang G/L inventory để tránh nhập cost center |
| **C — vendor payable đúng nhưng tax sai** | AP 8,8 triệu đúng, input tax post nhầm vào output tax G/L | Tax code, tax account determination, tax category và chứng từ invoice | Bù trực tiếp vào G/L thuế không có tham chiếu |

Trong **B**, PO account-assigned là **một biến thể nghiệp vụ khác** với stock PO của ví dụ, không được đồng thời coi cả hai là cùng một chứng từ GR. Hệ thống có thể yêu cầu chi phí vào cost center ngay ở PO/GR/invoice, tùy cấu hình. Nếu G/L expense 64xxxx đang **Suppress** cost center nhưng cơ chế CO bắt buộc đối tượng, cần điều tra cấu hình xung đột **và** đầu vào PO; không chỉ mở tùy chọn Optional vô điều kiện.

### 10.4. Biến thể giá mua không bằng giá tại GR

Giả sử vẫn là stock PO mua 100 EA nhưng invoice có giá **82.000 VND/EA**, tức **net invoice 8.200.000**, thuế 10% giả định = **820.000**, vendor payable **9.020.000 VND**. So với GR/IR **8.000.000**, phát sinh **chênh 200.000 VND** trên giá net.

Với **price control S** và **giả định đầy đủ điều kiện ghi phần chênh vào price-difference G/L**, một cách minh họa là: **Nợ GR/IR 8.000.000; Nợ price difference 200.000; Nợ input tax 820.000; Có vendor 9.020.000**. Tuy nhiên kết quả thật phụ thuộc price control **S/V**, tồn kho, valuation/account determination, material ledger/actual costing và invoice verification. **Chênh 200.000 VND không tự là lỗi WRX hoặc BSX**; trước hết phải xác nhận giá hóa đơn và quy tắc định giá.

## 11. Bảng triệu chứng, kiểm tra và hành động đúng

| Triệu chứng / thông điệp theo nghĩa nghiệp vụ | Nhóm nguyên nhân ưu tiên | Cách truy kiểm | Hướng xử lý phù hợp |
| --- | --- | --- | --- |
| **Account determination not possible** khi GR | Chưa đủ mapping cho transaction key/valuation class/valuation grouping | Material valuation, movement, key, account assignment, OBYC setup | Sửa master hoặc cấu hình phù hợp theo change control |
| GR post vào **inventory G/L** không mong muốn | Valuation class/area hoặc account mapping khác thiết kế | So chứng từ nguồn, valuation class tại posting, G/L FI và bảng quyết định | Sửa nguyên nhân; chứng từ đã post xử lý bằng luồng điều chỉnh hợp lệ |
| GI tiêu hao vào G/L khác giữa hai plant | Valuation grouping, valuation class, account modifier hoặc plant context | Đặt hai material movements cạnh nhau, so keys và account mapping | Phân biệt khác biệt có chủ đích với lỗi cấu hình |
| **GR/IR** còn dư dù PO/GR/invoice tưởng đã hoàn tất | Thiếu lượng hóa đơn, invoice khác giá, reversal hoặc sai tham chiếu | PO history, GR/IR amounts, invoice lines, posting dates | Đối soát từng item/lượng/giá, thực hiện quy trình clearing thích hợp |
| **No revenue account found** trên billing | VKOA/revenue mapping, account key, customer/material group hoặc sales context thiếu | Billing pricing/account determination analysis và FI transfer status | Hoàn thiện dữ liệu/mapping đúng phạm vi, thử lại billing |
| Revenue vào đúng G/L nhưng **tax G/L sai** | Tax code/account determination hoặc condition | Tax base, tax code, tax line, OB40/procedure theo hệ thống | Sửa tax mapping/nguồn, xử lý chứng từ hợp lệ |
| FI báo **cost center is required** | G/L field status, CO assignment requirement, document source thiếu | G/L, posting key, cost element, cost center, PO account assignment | Bổ sung đúng CO object hoặc sửa quy tắc mâu thuẫn |
| **Field status inconsistency** hoặc field đã suppress nhưng hệ thống yêu cầu | G/L FSG và posting key xung đột, hoặc CO/validation yêu cầu | So trạng thái tại G/L, variant, posting key và posting interface | Giải quyết cấu hình/tài khoản phù hợp, không bỏ bắt buộc tùy tiện |
| Profit center không có dù cost center đã nhập | Master validity/derivation, document splitting | Cost center master, CO assignment, splitting/validation logs | Sửa nguồn dẫn profit center hoặc quy tắc đúng nghiệp vụ |
| G/L không cho post thủ công | Reconciliation account, posting block, account type hoặc quyền | G/L master, loại document/posting key, user role | Sử dụng đúng subledger/quy trình, không bypass reconciliation |
| FI amount đúng nhưng sai company code/period | Organization/document/posting date sai | Document header, posting date, source company/sales/plant mapping | Sửa dữ liệu nguồn và reversal/repost theo phê duyệt |
| FI/CO amount khác nhau | Cost object, cost element/G/L, scope, kỳ, internal allocation | Accounting/CO line items, assignment, currency | Đối soát theo cost object, xác nhận nguồn và post trùng |
| Một báo cáo có tax hoặc expense gấp đôi | Join nhiều FI lines vào một source item, duplicate import hoặc document reversal không loại | Grain dữ liệu, reference, reversal, extraction logic | Sửa báo cáo/tích hợp hoặc giao dịch trùng theo chứng từ |
| Sau sửa master, các chứng từ cũ vẫn có tài khoản trước đó | Tài khoản ghi sổ được xác định tại thời điểm posting | Accounting documents gốc và lịch sử thay đổi | Không yêu cầu master hiện tại tự cập nhật chứng từ đã post |

**Điểm chung:** Thông điệp lỗi mang tính định hướng; nguyên nhân gốc phải được xác nhận bằng **dữ liệu thực tế trên source/FI document, cấu hình có hiệu lực và test tái hiện được**. Khi lỗi phát sinh tại một chương trình tự động hoặc tích hợp, tìm thêm **message log, ID giao dịch nguồn, số lần retry và trạng thái đồng bộ** trước khi thử post lại.

## 12. Mẫu hồ sơ phân tích sai lệch và quyết định sửa

### 12.1. Biểu mẫu điều tra

| Trường trong hồ sơ | Ví dụ hoặc cách ghi | Mục đích |
| --- | --- | --- |
| Incident ID, user, timestamp, tenant/client | INC-DEMO-01 / môi trường kiểm thử | Truy vết lần tái hiện |
| Process, source document/item | MM GR / PO-EX-100 / item 10 | Giữ đúng nghiệp vụ |
| Company code, plant, valuation area | C100 / P100 / theo config | So đúng tổ chức |
| Movement/billing/document type & posting key | 101 hoặc 261; type thực tế | Tìm đúng nhánh định tài khoản |
| Material, valuation class, BP / account assignment group | Giá trị được chụp tại thời điểm lỗi | Tái hiện nguồn định G/L |
| Transaction/account key, modifier, chart | Từ cấu hình đã xác minh | Giải thích account determination |
| G/L expected / actual | 15xxxx / 15yyyy | Mô tả chênh cụ thể |
| G/L FSG, field status variant, posting key status | Nhóm và các field bị chặn | Giải thích lỗi input |
| CO object, profit center, tax code | Từ chứng từ và master | Kiểm chứng đối tượng/thuế |
| Currency, net/tax/gross, debit/credit | Đơn vị và số cụ thể | Tránh nhầm lỗi tiền với lỗi tài khoản |
| Error/message class, log, document status | Có FI doc chưa? Đã reverse chưa? | Phân biệt chưa post / post sai |
| Suspected root cause và evidence | “Valuation class sai” với trích dẫn dữ liệu | Không kết luận bằng trực giác |
| Change request, owner, approver | Dữ liệu chủ hoặc customizing | Kiểm soát quyền thay đổi |
| Before/after docs, UAT result, regression | FI/CO balance và test case | Đóng vòng xử lý |

### 12.2. Cách phân loại mức độ ảnh hưởng

- **Blocking:** Chứng từ không post được; có thể ảnh hưởng GR, invoice, billing, closed period hoặc giao hàng. Kiểm tra tình trạng những giao dịch treo và xử lý dứt điểm.
- **Wrong G/L:** Chứng từ đã post nhưng sai tài khoản; ảnh hưởng báo cáo FI, phân loại chi phí và có thể thuế/CO. Cần xem phạm vi chứng từ khác dùng cùng mapping.
- **Missing/wrong CO object:** Tổng FI có thể cân nhưng cost center/order/profit center bị sai; ảnh hưởng cost reporting và đối chiếu quản trị.
- **Wrong amount/currency:** Tài khoản đúng nhưng định giá, thuế hoặc tỷ giá sai; cần xem dữ liệu/logic amount.
- **Reporting-only:** Source và accounting document đúng, báo cáo tổng hợp sai do join/mapping/selection; không tạo bút toán sửa FI.

Sự cố có thể thuộc **nhiều nhóm**; phải ghi nguyên nhân cụ thể của từng chênh lệch. Một thay đổi cấu hình dùng chung cần **impact assessment** cho nhiều plant, company code, movement types, sales contexts và tax codes, chứ không chỉ cho một chứng từ đang lỗi.

### 12.3. Phân công xử lý và kiểm soát thay đổi

| Vấn đề | Vai trò nghiệp vụ thường tham gia | Điểm phê duyệt |
| --- | --- | --- |
| Valuation class/material master | MM master data + FI inventory | Hợp lệ phân loại tồn/định giá |
| MM transaction keys/valuation grouping/GBB | MM Functional + FI G/L | Mapping tài khoản/ảnh hưởng nhiều movement types |
| SD revenue mapping/VKOA | SD Functional + FI AR/Revenue | Phân loại doanh thu và thuế |
| Vendor/customer reconciliation | BP master + FI AP/AR | Quyền quản lý tài khoản công nợ |
| G/L FSG, posting key và validation | FI Functional + CO + kiểm soát nội bộ | Mức field control có bảo vệ thông tin bắt buộc không |
| Cost center/order/WBS/profit center | CO/PS/PP master owners | Hiệu lực, trạng thái và đối tượng nhận chi phí |
| Tax code/account determination | FI Tax + chuyên trách thuế | Quy tắc kế toán/thuế theo thời kỳ áp dụng |
| Accounting reversal/repost | FI AP/AR/GL và bộ phận nghiệp vụ | Chứng từ gốc, kỳ, phân quyền, audit trail |

**Không sử dụng quyền admin để xóa validation, mở tất cả field status hoặc gỡ posting block trên production chỉ để xác minh một lỗi.** Thử nghiệm có kiểm soát ở môi trường phù hợp, đánh giá regression và vận chuyển thay đổi bằng cơ chế triển khai được phê duyệt.

## 13. Bài thực hành độc lập

### 13.1. Đề bài

Trong một môi trường thực hành, company code **D100** có plant **P200**, tiền tệ **VND**. Nhóm kiểm thử có hai nghiệp vụ **độc lập**:

**Nghiệp vụ A – mua hàng stock:** PO cho vật tư **RM-B**, **50 EA × 90.000 VND/EA**, GR hợp lệ được định giá **4.500.000 VND**. Material có valuation class được cấu hình đúng, inventory G/L và GR/IR G/L đều hợp lệ. Supplier invoice được nhận với giá **94.000 VND/EA**, thuế đầu vào giả định **10%**, hoàn toàn được khấu trừ, và giá vật tư dùng **price control S**. Giả định quy tắc đã cấu hình cho phép **toàn bộ chênh net invoice so với GR/IR vào price-difference G/L**; không có freight, rounding hoặc material ledger adjustment khác.

**Nghiệp vụ B – chi phí bảo trì trực tiếp:** Một dòng expense **1.200.000 VND** vào G/L **64xxxx** với cost center **CC-MAINT** phải có. G/L được chọn đúng nhưng hiện **Suppress** cost center theo field status group; cơ chế CO của nghiệp vụ yêu cầu cost center và báo lỗi không thể post. Giả định CC-MAINT có hiệu lực, đúng controlling area và người dùng có quyền hợp lệ.

**Yêu cầu:**

1. Với nghiệp vụ A, tính **net invoice**, **thuế**, **gross vendor payable**, **chênh giá** và minh họa đối ứng FI theo giả định.
2. Số dư GR/IR của item này sau invoice sẽ ra sao nếu toàn bộ lượng/giá trị GR-IR liên quan được clear đầy đủ?
3. Với nghiệp vụ B, hãy phân loại lỗi: chọn sai G/L hay mâu thuẫn field status/account assignment? Nêu những đối tượng cấu hình phải kiểm.
4. Nêu vì sao không nên đổi G/L 64xxxx sang G/L tồn kho hoặc tắt yêu cầu CO chỉ để post.
5. Liệt kê ba bằng chứng tối thiểu cần lưu để kết luận sau sửa.

### 13.2. Đáp án tự đối chiếu

| Khoản mục nghiệp vụ A | Phép tính | Kết quả |
| --- | --- | ---: |
| GR/IR từ GR | 50 × 90.000 | **4.500.000 VND** |
| Net supplier invoice | 50 × 94.000 | **4.700.000 VND** |
| Input tax | 4.700.000 × 10% | **470.000 VND** |
| Gross vendor payable | 4.700.000 + 470.000 | **5.170.000 VND** |
| Price difference minh họa | 4.700.000 − 4.500.000 | **200.000 VND** |

Với đúng **giả định** ghi toàn bộ chênh vào G/L price difference, bút toán invoice có thể gồm **Nợ GR/IR 4.500.000; Nợ price difference 200.000; Nợ input tax 470.000; Có vendor reconciliation 5.170.000**. Tổng Nợ **5.170.000** bằng tổng Có **5.170.000**. Sau khi clear đủ chứng từ item tương ứng, **GR/IR có số dư 0 VND** trong bài. Không tự kết luận kết quả tài khoản PRD tương tự trong hệ thống price control V/actual costing mà chưa khảo sát.

**Nghiệp vụ B** có **G/L đã chọn đúng** và **CO object hợp lệ** nhưng quy tắc **Suppress** ở FSG xung đột với yêu cầu cost center. Cần xem **G/L field status group, field status variant của company code, posting key status và CO requirement/validation/derivation**, cùng nguồn account assignment của chứng từ. Cách sửa phải bảo vệ quy tắc kế toán: nếu cost center là bắt buộc, không bỏ yêu cầu chỉ để post; cần thiết kế lại field status phù hợp **sau khi đánh giá các G/L/giao dịch cùng dùng nhóm**.

**Bằng chứng sau sửa:** (i) log và transaction/document nguồn trước–sau; (ii) cấu hình/master ảnh hưởng đã được phê duyệt, cùng user/company/G/L/FSG; (iii) FI/CO document thành công, đúng G/L, cost center, currency, period và amount. Ngoài ra cần chạy regression cho dòng expense khác dùng FSG nếu có.

## 14. Bộ ca kiểm thử nghiệp vụ/UAT

Mỗi ca cần **test data đã chốt**, kỳ cho phép post, môi trường có cấu hình liên quan và expected G/L/CO object theo **thiết kế dự án**. Ghi lại source document/item, material/billing/FI/CO document, error number, trạng thái trước/sau, user, currency, quantity và posting date. Với test lỗi, tiêu chí thành công có thể là **hệ thống ngăn post sai**, không phải bắt buộc luôn tạo được accounting document.

| Mã ca | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **DISC-01** | GR 101 stock material với valuation class hợp lệ | Inventory G/L và GR/IR G/L được xác định đúng; FI số tiền khớp material doc |
| **DISC-02** | Material có valuation class khác, cùng movement/plant | Có thể chọn inventory G/L khác đúng mapping; không chọn nhầm do default |
| **DISC-03** | Account mapping BSX hoặc WRX thiếu trong phạm vi test | Posting bị chặn có message rõ; không sinh FI sai hoặc hạch toán sang G/L tùy tiện |
| **DISC-04** | GI 261 cho production order, vật tư giá chuẩn | GI số lượng ròng và chi phí theo order/G/L/valuation khớp dữ liệu nguồn |
| **DISC-05** | GI cho cost center với movement/account modifier hợp lệ | Expense G/L và cost center được ghi theo nghiệp vụ, khác luồng tồn kho |
| **DISC-06** | Stock PO so với PO account assignment K | Stock PO vào inventory; account-assigned PO vào chi phí/đối tượng phù hợp |
| **DISC-07** | Invoice PO có giá khác GR 200.000 VND | GR/IR, price difference hoặc inventory adjustment theo valuation/price control đã cấu hình |
| **DISC-08** | Supplier invoice có thuế đầu vào được khấu trừ | Vendor reconciliation/tax G/L đúng; tax không bị cộng vào inventory trong giả định test |
| **DISC-09** | Supplier invoice có tax code non-deductible | Tax/cost/asset phản ánh đúng quy tắc; không giả định mọi tax vào input tax recoverable |
| **DISC-10** | SD billing với customer/material account assignment groups hợp lệ | Revenue G/L được chọn theo mapping, AR/tax lines đúng tài khoản khác nhau |
| **DISC-11** | SD billing thiếu revenue account determination | Hệ thống không chuyển FI sai; log xác định tổ hợp key/condition thiếu |
| **DISC-12** | PGI và billing của cùng đơn bán hàng | COGS và revenue được xác định từ các luồng khác nhau; không tráo G/L |
| **DISC-13** | BP customer/vendor có reconciliation account sai | Nhận diện G/L từ BP company-code segment và sửa master theo quyền |
| **DISC-14** | Manual FI expense G/L yêu cầu cost center, user bỏ trống | Hệ thống từ chối hoặc yêu cầu nhập, không cho post thiếu đối tượng |
| **DISC-15** | G/L field status Suppress nhưng posting key/CO logic Required | Nhận diện xung đột, có giải pháp được phê duyệt trước khi post |
| **DISC-16** | G/L field status Optional và người dùng nhập đúng cost center | Post thành công nếu nghiệp vụ cho phép, không bị ngầm suppress |
| **DISC-17** | Cost center tồn tại nhưng hết hiệu lực tại posting date | Validation/CO master chặn đúng; không tùy tiện đổi G/L để bypass |
| **DISC-18** | Profit center không được dẫn, hệ thống có document splitting yêu cầu | Lỗi được khoanh vào derivation/splitting; FI không post thiếu dữ liệu bắt buộc |
| **DISC-19** | G/L bị block cho posting hoặc loại reconciliation không cho manual posting | Hệ thống bảo vệ đúng; dùng quy trình subledger/cho phép hợp lệ |
| **DISC-20** | Posting vào kỳ đã đóng dù account determination đúng | Hệ thống từ chối theo period control; không sửa mapping tài khoản |
| **DISC-21** | Cùng G/L expense được dùng bởi hai company codes/FSG khác nhau | Field requirements và kết quả đúng theo từng company code, không áp nhầm variant |
| **DISC-22** | Thay đổi valuation class/master sau khi FI đã post | Chứng từ lịch sử giữ nguyên G/L; nghiệp vụ mới theo master/config có hiệu lực |
| **DISC-23** | Reverse/repost chứng từ sai G/L theo quy trình | Có tham chiếu reversal, không ghi trùng giá trị; FI và nguồn đối chiếu ròng |
| **DISC-24** | User thiếu quyền post một G/L hoặc cost center | Hệ thống từ chối vì authorization, không bị báo nhầm là missing account determination |
| **DISC-25** | Interface retry gửi lại một invoice đã post | Kiểm soát không tạo accounting document trùng; truy được original ID và log |
| **DISC-26** | Báo cáo phân tích FI join nhiều invoice lines với tax lines | Không nhân số tiền do join sai grain; document totals khớp nguồn |

**Tiêu chí nghiệm thu:** Kết quả account determination đúng theo **transaction + organizational context + master data**; field status và CO requirements đủ để chặn sai; FI/CO postings cân, đúng G/L, đúng kỳ và đối tượng; các trường hợp negative không tạo chứng từ sai; sửa đổi có log, chứng từ tham chiếu và regression để bảo vệ nghiệp vụ khác.

## 15. Checklist kiểm tra trước khi đóng sai lệch

- [ ] Đã ghi **mã lỗi, transaction/app, thời điểm, user, company code, posting date và chứng từ nguồn/item**.
- [ ] Đã xác nhận **FI accounting document có tồn tại hay chưa**, có reversal hoặc duplicate nào không.
- [ ] Đã phân biệt lỗi **missing/wrong G/L**, **missing/invalid CO object**, **field status**, **authorization/period**, **amount/valuation** hoặc **reporting-only**.
- [ ] Đối với **MM**, đã so movement, valuation class/area, chart/valuation grouping, transaction key, modifier và account assignment.
- [ ] Đối với **SD**, đã so billing, pricing/account key, customer/material account assignment groups, revenue mapping, AR/tax và PGI/COGS riêng.
- [ ] Đối với **FI/AR/AP/tax**, đã so BP reconciliation, tax code/tax account, G/L master, posting key và loại document.
- [ ] Đã kiểm tra **field status variant, field status group, trạng thái theo posting key, Required/Optional/Suppress** và cơ chế kiểm soát bổ sung.
- [ ] Đã xác minh **cost center/order/WBS, profit center, CO validity, derivation, validation/substitution và document splitting** khi có.
- [ ] Đã đối chiếu **document currency, local currency, số tiền Nợ/Có, tax, price difference, posting period** trên đúng chứng từ.
- [ ] Chứng từ đã post sai được sửa qua **reversal/correction/repost được phê duyệt**; không tự sửa lịch sử bằng thay master hiện tại.
- [ ] Thay đổi dữ liệu chủ/cấu hình có **owner, approval, impact assessment, test evidence và transport/change record**.
- [ ] Đã chạy **positive, negative và regression UAT** cho các company codes, plants, account groups và giao dịch liên quan.
- [ ] Sau xử lý, chứng từ nguồn, FI/CO amount và tài khoản/đối tượng **khớp số liệu thực tế**, có log và dấu vết.

**Nguyên tắc cốt lõi:** **Account determination** quyết định ghi vào **G/L nào**; **account assignment** quyết định **đối tượng chi phí hoặc nghiệp vụ nhận giá trị**; **field status và kiểm soát FI/CO** quyết định **dữ liệu nào bắt buộc, được phép hay bị từ chối**. Tất cả cùng chịu ảnh hưởng của **material/BP/G/L master, movement, pricing, thuế, tổ chức, kỳ và cấu hình**. Chẩn đoán đúng cần đi từ **chứng từ nguồn đến rule xác định tài khoản, field status, accounting line và CO object**, rồi kiểm thử lại sau sửa, thay vì thay G/L hoặc bỏ trường bắt buộc chỉ để giao dịch qua bước posting.




