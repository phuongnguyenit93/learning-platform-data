# Kiểm chứng bút toán theo tài khoản, số tiền, tiền tệ và chiều phân tích

## 1. Vì sao cần kiểm chứng tới từng dòng bút toán?

Trong SAP, người dùng có thể thực hiện thành công một nghiệp vụ như ghi hóa đơn mua hàng, nhập kho, xuất thành phẩm, lập hóa đơn bán hoặc thanh toán. Tuy nhiên, thông báo **“Document posted”** chỉ chứng minh hệ thống chấp nhận giao dịch theo các kiểm tra đang hoạt động; nó không tự chứng minh bút toán thỏa **định khoản mong đợi của doanh nghiệp**.

Một bút toán có tổng Nợ bằng tổng Có vẫn có thể sai tài khoản, sai đơn vị tiền, sai tỷ giá hoặc sai **profit center, segment, cost center, internal order, WBS element, plant, trading partner**. Nếu chỉ so tổng trial balance, lỗi có thể bị che bởi các dòng đối ứng. Vì vậy, kiểm thử nghiệp vụ (Business Process Testing) phải so **kết quả FI/CO thực** với **oracle kế toán kỳ vọng** đã được phê duyệt, theo từng chiều quan trọng.

Bài thuộc chương **Kiểm thử nghiệp vụ** trong mô-đun **SAP_FUNCTIONAL**. Nội dung phù hợp với việc cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa **FI, CO, MM, SD, PP** để xác định sai lệch.

Sau bài học, người học có thể:

1. Thiết kế bảng kiểm thử **expected vs actual** theo G/L, hướng Debit/Credit, số tiền, currency và chiều phân tích.
2. Lấy chứng từ FI thực tế từ giao dịch nghiệp vụ, phân biệt **entry view**, **general ledger view**, ledger và currency type.
3. Kiểm tra account determination, tax, giá trị hàng tồn và lợi nhuận, tỷ giá cùng cách dẫn xuất đối tượng CO.
4. Truy từ một sai lệch về **master data, customizing, dữ liệu chứng từ, rule/substitution/document splitting hoặc giao diện tích hợp**.
5. Ghi bằng chứng, đánh giá PASS/FAIL và mô tả defect đủ để nhà phát triển hoặc SAP Functional tái hiện.

**Giới hạn triển khai:** các transaction SAP GUI như `FB03`, `FAGLL03`, `ME23N`, `MIGO`, `MIRO`, `VF03`, `OBYC`, `VKOA` và `OB40` là ví dụ điển hình cho SAP ERP/SAP S/4HANA on-premise hoặc private edition. Fiori/Public Edition có app và configuration activities tương đương nhưng không nhất thiết giống tên transaction. Mọi mã tài khoản, mã tổ chức, số tiền và tỷ lệ thuế trong bài đều là **dữ liệu thực hành giả định**; mức thuế 10% không đại diện cho một quy định pháp lý đang có hiệu lực.

## 2. Bốn trục kiểm thử và bối cảnh bút toán

| Trục kiểm thử | Cần xác nhận | Ví dụ lỗi dù Nợ/Có vẫn cân |
|---|---|---|
| **Tài khoản** | G/L account, reconciliation account, account key, posting key/transaction type, document type | Expense vào 642200 thay vì 642100; VAT đầu vào ghi vào tài khoản VAT đầu ra. |
| **Số tiền** | Debit/Credit, sign, taxable base, net/gross, valuation, rounding, quantity × price | G/L chi phí đúng nhưng lớn hơn 5.000.000 VND do UoM hoặc giá. |
| **Tiền tệ** | Document currency, company code currency, global/parallel currency, exchange rate/date | USD đúng nhưng số VND không đúng tỷ giá của ngày hạch toán. |
| **Chiều phân tích** | Company code, cost center, profit center, segment, order, WBS, plant, business area, trading partner... | Expense thuộc bộ phận Marketing nhưng chạy vào cost center sản xuất. |

Ngoài bốn trục, cần giữ cùng **hệ thống/client, fiscal year/period, ledger, ngày chứng từ và ngày hạch toán, company code, business transaction, authorization scope**. Nếu đang xem hai ledger khác nhau hoặc một bên đã post chứng từ đảo, so từng dòng sẽ tạo kết luận sai.

Trong FI/CO, một chứng từ có thể có **nhiều góc nhìn hợp lệ**:

- **Entry view:** phản ánh dữ liệu nhập/hình thành từ giao dịch nguồn và các dòng FI ban đầu.
- **General ledger view:** phản ánh các dòng theo ledger, có thể được mở rộng bằng **document splitting**, ledger-specific postings và các chiều phân tích khác.
- **Universal Journal:** trong SAP S/4HANA, nhiều dữ liệu FI/CO được hợp nhất tại **ACDOCA**; **BKPF** lưu header, **BSEG** vẫn có vai trò cho entry view và open item management. Các lớp này có thể khác số dòng; không coi khác nhau đơn thuần là lỗi.

**Điều kiện kiểm thử quan trọng:** chọn một view làm **đối tượng kiểm thử chính** và ghi rõ. Khi kiểm profit center/segment, thường cần **G/L view trong đúng ledger**; khi kiểm invoice và đối tượng AP/AR gốc, xem cả entry view và G/L view.

## 3. Mô hình chứng từ cần truy

```mermaid
flowchart TD
    B["Giao dịch nguồn: PO/GR/MIRO, Billing/PGI, PP, FI, Payment"]
    CALC["Quy tắc giá trị: quantity/price, tax, UoM, exchange rate"]
    ACC["Quy tắc tài khoản: OBYC, VKOA, OB40, account master"]
    DIM["Chiều phân tích: cost center, order, WBS, profit center, segment"]
    DOC["FI/CO journal entry: header + line items"]
    LED["Entry view / G/L view / ledger / currency types"]
    COMP["Expected vs Actual từng G/L, amount, currency, dimension"]
    PROOF["Chứng từ nguồn, FI number, test evidence, defect"]
    B --> CALC --> DOC
    B --> ACC --> DOC
    B --> DIM --> DOC
    DOC --> LED --> COMP --> PROOF
```

**Định danh cần lưu tối thiểu:**

| Loại đối tượng | Khóa truy vết | Chú ý |
|---|---|---|
| FI accounting document | **Company Code + Accounting Document Number + Fiscal Year** | Chỉ lưu mỗi document number dễ nhầm nhiều năm hoặc company codes. |
| Universal Journal line | Ledger + Company Code + Fiscal Year + Document + Journal Entry Item | Kiểm đúng ledger, không cộng line trên nhiều ledger làm một. |
| MM material document | Material Document Number + Material Document Year + Item | Cần để truy goods movement và FI documents liên quan. |
| MM invoice | Invoice Document Number + Fiscal Year, PO/item reference | Invoice logistics và FI document không nhất thiết cùng số. |
| SD billing/delivery | Billing/Delivery Number + Item, kế toán tham chiếu | Billing và PGI có thể là **hai accounting documents riêng**. |
| Production order | Order Number + Plant, movement/document reference | Với 261/101, kiểm cost object và material/valuation. |
| Clearing/payment | Payment/FI document + clearing document/date + bank reference | Phân biệt đã clear AP với đã nhận EBS. |

Với SAP S/4HANA, có thể đọc qua **Display Journal Entries**, **Display Line Items in General Ledger**, **Journal Entry Analyzer**, **Display G/L Account Balances** hoặc SAP GUI `FB03`/`FAGLL03` tùy quyền. Không chỉnh trực tiếp **ACDOCA/BSEG/BKPF** để “chữa” kết quả kiểm thử.

## 4. Tạo oracle bút toán trước khi chạy hệ thống

Một **test oracle** là bảng kỳ vọng được lập từ nghiệp vụ đã thống nhất và cấu hình thiết kế. Nó phải được ký xác nhận bởi **FI/CO process owner**, cộng với **MM/SD/PP** khi nghiệp vụ phát sinh từ phân hệ khác.

Không dựng kỳ vọng bằng cách **chép số từ journal entry hiện tại**; nếu hệ thống đã sai, cách này hợp thức hóa lỗi. Oracle cần dữ liệu gốc độc lập: giá, số lượng, thuế, đơn vị đo, tài khoản và các quy tắc xác định chiều phân tích.

### 4.1. Bộ dữ liệu bắt buộc

| Nhóm | Dữ liệu cần chốt | Nguồn phê duyệt |
|---|---|---|
| Nghiệp vụ | Loại giao dịch, điều kiện thực hiện, step và document reference | Test case / business process design. |
| Công ty và tổ chức | Company code, plant, sales org, purchasing org, controlling area | Enterprise structure và scenario. |
| Amount | Quantity, valuation price, invoice net, tax amount, discount/freight, UoM | PO/order, pricing, invoice, material master. |
| Currency | Document currency, local currency, parallel currencies, rate type, translation date, manual rate nếu cho phép | Company code/ledger currency settings, tỷ giá test. |
| G/L | Chart of accounts, transaction/account key, valuation class, account assignment, tax/revenue determination | Functional design và cấu hình đã phê duyệt. |
| CO/dimensions | Cost center, profit center, segment, internal order, WBS, functional area, trading partner | Master data, derivation/substitution rules. |
| Expected evidence | FI document/line items, subledger, controlling analysis, stock and tax data | Acceptance criteria trước khi run. |

Một dòng expected phải mô tả **Debit/Credit một cách tường minh**, không chỉ viết amount có dấu cộng/trừ mà bỏ qua sign convention. Với báo cáo SAP đã cấu hình hiển thị credit âm, kiểm tra quy tắc chuyển đổi trước khi ghép dữ liệu.

### 4.2. Khung bảng expected vs actual

| Key | Trường expected | Giá trị expected | Actual | Trạng thái |
|---|---|---|---|---|
| Header | Company code, posting date, period, document type | `C100 / 30.11.2026 / 011 / KR` | Từ FI header | PASS nếu khớp. |
| Line 1 | G/L + Debit/Credit | `642100 / Debit` | Từ journal line | PASS nếu đúng account và phía. |
| Line 1 | Amount document/local currency | `100.000.000 VND / 100.000.000 VND` | Từ journal amount | PASS trong tolerance được duyệt. |
| Line 1 | Cost center / profit center / segment | `CC-MKT / PC-N / SEG-CONS` | G/L view | PASS nếu phù hợp cơ chế dẫn xuất. |
| Line 2 | Input VAT account / amount | `133100 / Debit 10.000.000 VND` | Tax/FI lines | PASS nếu đúng. |
| Line 3 | Supplier reconciliation G/L / amount | `331100 / Credit 110.000.000 VND` | AP/FI lines | PASS nếu đúng. |
| Tổng | Tổng Debit = Credit | `110.000.000 = 110.000.000 VND` | FI totals | PASS nếu cân ở currency/view được kiểm. |

`KR`, `642100` và các mã tổ chức là **giả định**; document type có thể khác khi dùng Fiori hoặc localization. Với **document splitting**, account line có thể được tách thành nhiều journal items; khi đó so sau khi **group theo account + dimension + ledger + currency**, không đòi số dòng physical bằng đúng bảng oracle ba dòng nếu hệ thống hợp lệ sinh thêm clearing lines.

## 5. Kiểm chứng tài khoản theo cơ chế xác định nguồn

### 5.1. FI — dòng G/L nhập trực tiếp và tài khoản đối ứng

Với **manual FI posting**, chọn G/L từ chứng từ, kiểm tra:

1. **Chart of Accounts / Company Code**: tài khoản đã được duy trì, trạng thái post, G/L type và field status cho phép tổ hợp dữ liệu.
2. **Business partner AP/AR**: reconciliation account từ supplier/customer master, không ghi trực tiếp một tài khoản AP/AR tùy tiện thay BP khi luồng yêu cầu subledger.
3. **Document type/posting keys**: có cho phép tài khoản và hướng Debit/Credit đúng quy trình hay không.
4. **Tax code và tax G/L**: một tax item có thể được tính tự động, không phải người dùng nhập tay; kiểm tax procedure và account key.
5. **G/L substitution, validation, rules**: xem liệu G/L hoặc field khác bị thay đổi tự động theo điều kiện.

Dòng FI đúng tài khoản chi phí chưa đủ nếu account assignment thuộc cost center sai hoặc người dùng chọn cost center không hợp lệ cho kỳ hạch toán.

### 5.2. MM — goods movement, stock và GR/IR

Trong SAP GUI, **`OBYC`** là điểm cấu hình quan trọng cho automatic account determination của inventory management và invoice verification. Những yếu tố thường ảnh hưởng:

- Chart of accounts, company code/valuation area và valuation grouping code.
- Movement type, transaction/event key như **`BSX`** (inventory), **`WRX`** (GR/IR), **`GBB`** (offsetting entry) hoặc **`PRD`** (price differences) khi phù hợp.
- **Valuation class** trên vật tư theo valuation area; general modification/account modifier với một số movement types.
- Valuation type, price control **S/V**, giá material, stock quantity, account assignment category trên PO.
- GR **valuated** hay **non-valuated**, mua hàng stock hay tiêu hao trực tiếp, GR-based invoice verification và điều kiện giá.

**Ví dụ:** GR mua hàng tồn kho định giá ở standard/moving average có thể tạo **Debit Inventory / Credit GR/IR**, nhưng ở **PO account-assigned to cost center** có thể tạo **Debit Expense (kèm cost center) / Credit GR/IR**. Không dùng một oracle cho mọi loại PO mà bỏ qua **account assignment category**.

### 5.3. SD — revenue, tax, AR và giá vốn

Với SD Billing, account determination của doanh thu thường kiểm qua **`VKOA`** hoặc cấu hình tương đương, dựa vào **account determination procedure/condition, account keys, sales org, customer/material account assignment groups, chart**. **AR reconciliation** theo BP master; **thuế** theo tax code/tax procedure và `OB40` hoặc configuration tương đương.

Đối với **outbound delivery + post goods issue (PGI)**, **COGS và inventory** thường phát sinh từ goods movement **riêng** với billing document. Vì vậy test order-to-cash nên có **hai oracle**: một cho billing (AR/revenue/tax), một cho PGI (COGS/inventory). Bỏ mất PGI vẫn có thể khiến billing cân Nợ/Có.

### 5.4. PP và CO — tài khoản cùng cost object

Khi **261 goods issue** cho production order:

- Inventory giảm, các chi phí tiêu hao/vật tư được ghi cho **production order** (cost object) theo transaction/account determination tương ứng.
- Kiểm material, plant, movement, valuation class, production order, cost element/G/L, profit center và ảnh hưởng giá trị.
- Với **confirmation activities**, actual costs có thể phát sinh từ **internal activity allocation** theo activity type, rate và cost center; không suy rằng mọi confirmation đều tự tạo một FI accounting document độc lập giống 261.
- Khi thành phẩm **101** nhập từ order, kiểm giá trị hàng thành phẩm, order credit và WIP/variance tùy cấu hình; không lấy tổng cost posted vào order rồi mặc nhiên bằng GR valuation nếu tồn tại variance hoặc overhead.

Một đối tượng **production order** thường là account assignment chính của consumption, còn **cost center** có thể là đơn vị cung cấp hoạt động hoặc thuộc master/derivation; không được tùy tiện ép mọi dòng 261 mang cùng cost center.

## 6. Kiểm chứng số tiền, dấu và tính cân đối

### 6.1. Các phép kiểm cơ bản

Đối với một FI document thuộc cùng **company code, currency, ledger/view và phạm vi post**, kiểm tra:

```text
Gross       = Net + Tax + Charge - Discount   (khi các khoản cùng phạm vi)
Tax         = TaxableBase × TaxRate            (nếu thuế phần trăm đơn giản)
StockValue  = QuantityInBaseUoM × RelevantValuationPrice
Balance     = TotalDebit - TotalCredit
Expected Balance = 0                          (theo currency/view bắt buộc cân)
```

Các công thức trên mô tả **nghiệp vụ giả định**, không phải cú pháp SAP. Số thực tế còn chịu ảnh hưởng **tính thuế theo giá bao gồm thuế, discounts phân bổ, rounding, exchange differences, partial quantity, freight, account assignment split, price differences**.

**Một bút toán có Debit = Credit vẫn có thể FAIL** nếu tổng bằng nhau nhờ các khoản sai cùng phía: ví dụ Debit expense lớn hơn 1 triệu và Credit payable cũng lớn hơn 1 triệu.

### 6.2. Sai lệch số tiền điển hình

| Triệu chứng | Giả thuyết | Nguồn xác minh |
|---|---|---|
| GR account đúng, giá trị lệch | UoM conversion, valuation price, account assignment, quantity, posted date và material ledger | PO, material document, material valuation, FI/CO actuals. |
| Hóa đơn VAT khác phép tính | Tax code, taxable base, discount, price including tax, tax rounding | MIRO/FB60 tax simulation, procedure, FI tax lines. |
| Billing revenue khác net sales | Condition types, pricing date, freight/discount, canceled billing, item exclusion | Pricing analysis và billing-to-FI document flow. |
| Chỉ local currency lệch | Exchange rate type/date, currency conversion, parallel currency setting, decimal places | Journal header/rate, currency amounts. |
| Mỗi dòng bị nhân đôi trong xuất dữ liệu | Dùng nhiều ledgers, join 1:N hoặc cộng entry view cùng G/L view | Kiểm ledger/view và khóa line, tránh double count. |
| Tổng chứng từ đúng nhưng G/L phân bổ sai | Document splitting, allocation rule, account assignment khác | So line theo account + dimension; kiểm quy tắc chia. |

### 6.3. Tolerance và rounding

Khi so chứng từ tiền tệ, ghi **đơn vị nhỏ nhất của currency**, số decimal và chính sách làm tròn. Không mặc định mọi currency có 2 chữ số thập phân; **JPY** thường 0, một số đơn vị có 3 chữ số hoặc cách cấu hình SAP riêng. Nếu oracle kỳ vọng 10.005 USD và giao diện hiển thị 10.01 USD, cần kiểm **rounding at item/document**, không tự gắn tolerance vô hạn để test PASS.

Ví dụ test policy (giả định): chênh lệch chấp nhận **0 VND** với dữ liệu VND không có rounding; ngoại tệ có thể cho sai số tối đa **0,01 đơn vị** theo một rule đã được phê duyệt. Không đặt tolerance mới sau khi thấy actual sai.

## 7. Kiểm chứng tiền tệ và tỷ giá

### 7.1. Ba góc nhìn tiền tệ

| Loại tiền | Ý nghĩa | Lưu ý |
|---|---|---|
| **Document/Transaction Currency** | Đồng tiền trên chứng từ thương mại/giao dịch, ví dụ USD. | Không quy tất cả chứng từ có local VND về cùng số document amount. |
| **Company Code/Local Currency** | Đồng tiền công ty hạch toán, ví dụ VND. | Kiểm tỷ giá, ngày translation và posting logic. |
| **Global/Parallel Currency** | Đồng tiền phụ/nhóm cấu hình theo ledger và company code. | Tên “global” trong Universal Journal không tự đồng nghĩa reporting currency của Group Reporting; kiểm currency type thực tế. |

Với Universal Journal, tài liệu SAP thường mô tả những field như **WSL** (transaction currency), **HSL** (company code currency) và **KSL** (global currency theo cấu hình). Không áp dụng tên field như một quy tắc hiển thị bắt buộc ở mọi app/API; khi xuất báo cáo phải kèm **currency key** và xác định ledger.

### 7.2. Tỷ giá và ngày áp dụng

Kiểm đầy đủ:

1. Document currency và company code currency từ header.
2. **Exchange rate type**, translation/exchange rate date và tỷ giá có hiệu lực trong hệ thống; nếu có **manual exchange rate**, xác định người nhập và quy tắc ưu tiên.
3. Chiều báo giá **direct/indirect quotation**, đơn vị giá (ví dụ 100 JPY), currency decimal places.
4. Dòng tax, price differences, cash discount, gain/loss có thể dùng quy tắc tỷ giá khác base line.
5. Nếu có **open item clearing**, so **tỷ giá phát sinh** và **tỷ giá lúc clearing**; chênh lệch tỷ giá có thể post vào G/L riêng.
6. Nếu đã thực hiện **foreign currency valuation** tại cuối kỳ, kiểm cả revaluation/reversal trước khi tính realized/unrealized difference.

**Không sửa tỷ giá để ép bút toán khớp với phép tính Excel** nếu hệ thống đang áp dụng rate type/translation date được phê duyệt.

## 8. Kiểm chứng các chiều phân tích

### 8.1. Phân biệt chiều nguồn và chiều dẫn xuất

| Chiều | Nguồn thông dụng | Cần kiểm tra |
|---|---|---|
| **Company code** | Giao dịch / tổ chức nguồn | Đúng pháp nhân; không lẫn FI intercompany. |
| **Cost center** | Đơn hàng/chi phí nhập trực tiếp, HR, cost object, default/substitution | Đúng nhóm chi phí, hợp lệ theo ngày post và controlling area. |
| **Profit center** | Material/plant, cost center, order/WBS, sales object hoặc dẫn xuất | Đúng đơn vị lợi nhuận, thời gian hiệu lực, consistency với source. |
| **Segment** | Thường từ profit center master/derivation; có thể có quy tắc riêng | Đúng segment; nếu bật document splitting/zero balance cần xem thêm G/L view. |
| **Internal order** | Account assignment trong FI/CO, event/order master | Đúng order và trạng thái, không nhầm với production order. |
| **WBS element** | Project system/project account assignment | Đúng project/WBS và validity. |
| **Plant / valuation area** | MM material document, PO, delivery | Giá trị tồn vào đúng plant/valuation class. |
| **Trading partner** | Company code/BP, liên công ty, substitution | Giao dịch nội bộ vào đúng counterpart; hỗ trợ đối chiếu/hợp nhất. |
| **Functional area** | Cost center, G/L, substitution hoặc functional-area derivation | Đúng phân loại chức năng cho cost-of-sales accounting nếu dùng. |
| **Business area** | Enterprise structure/derivation khi được triển khai | Đúng business area trong phạm vi đã kích hoạt. |

**Không áp đặt mọi chiều lên mọi dòng.** Cost center bắt buộc trên chi phí dịch vụ có thể không xuất hiện ở dòng AP/tax. Ngược lại, ở **G/L view** có document splitting, profit center/segment có thể xuất hiện ở các dòng công nợ và tax do hệ thống **inherit/split** từ chi phí hay doanh thu. Oracle phải nói rõ **chiều nào bắt buộc, chiều nào có thể trống, chiều nào được dẫn xuất** theo cấu hình.

### 8.2. Kiểm document splitting và zero balancing

Khi doanh nghiệp bật **document splitting theo profit center/segment**, một invoice có hai cost centers có thể tạo nhiều dòng G/L cho AP, VAT hoặc các zero-balance clearing lines, dù entry view chỉ có một dòng payable. Cần:

- Kiểm **splitting characteristics** và **zero-balance characteristics** đã cấu hình.
- Đối chiếu tổng toàn company code **và** tổng theo profit center/segment nếu đó là yêu cầu cấu hình.
- Gộp dòng theo **G/L + profit center + segment + currency + ledger** rồi so, không ép số line physical.
- Nếu AP/tax bị chia theo tỷ lệ chi phí, lấy tỷ lệ phân bổ từ chính chứng từ nguồn/rule; không dùng tỷ lệ ngẫu nhiên chỉ vì tổng bằng.
- Với chứng từ nhiều profit centers, xem rule inheritance, passive splitting, active splitting và trường hợp default profit center; không giả định mọi tài khoản được split.

### 8.3. Phân biệt lỗi nguồn với lỗi dẫn xuất

Ví dụ dòng expense có **cost center `CC-MKT`** đúng nhưng **profit center `PC-PROD`** sai. Trước khi sửa một bút toán FI:

1. Kiểm master của `CC-MKT`: profit center assignment và validity vào ngày 30/11/2026.
2. Xem journal entry có nhập PC thủ công hay từ **substitution**; rule nào đang ưu tiên?
3. Kiểm có thêm account assignment object khác (internal order/WBS) dẫn xuất PC không.
4. Với MM/SD, xem material/plant, account assignment, sales order profitability segment.
5. Nếu sai từ master source, sửa master/rule qua quy trình; đối với chứng từ đã post phải đánh giá tác động reversal/repost/correction theo policy.

## 9. Quy trình kiểm thử đầu cuối

### Bước 1 — Chuẩn bị môi trường và dữ liệu

- Xác nhận tenant, client, company code, fiscal year, posting period **mở** cho scenario, ledger và currency settings.
- Có **test data độc lập**, business partner, material, tax code, G/L master, cost center/PC/segment, plant và các tài khoản yêu cầu.
- Chốt **test case ID, scenario, expected journal lines, nguồn tính tiền, tolerance, author/approver**.
- Đảm bảo không reuse một chứng từ test cũ nếu dễ tạo duplicate hoặc ảnh hưởng kết quả; với giao dịch có số lượng tồn, lập số dư ban đầu rõ ràng.
- Chọn **simulation/preview** khi có để xác nhận định khoản trước khi post tại tenant thử nghiệm.

### Bước 2 — Chạy đúng business transaction

Ví dụ:

- FI service supplier invoice → `FB60` / Create Supplier Invoice.
- Mua hàng vật tư tồn kho → PO `ME21N/ME23N` → GR `MIGO` → invoice `MIRO`.
- Sales order → delivery/PGI → billing `VF01/VF03` hoặc Fiori apps.
- PP production order → 261 goods issue → confirmation/101 receipt tùy scenario.
- Customer payment hoặc supplier payment → FI clearing và bank subaccount.

Ghi **thứ tự, posting date, document date, reference, item amount, người thao tác và số document kết quả**.

### Bước 3 — Lấy accounting document và các dòng

1. Từ màn hình nguồn, dùng **Document Flow / Accounting Documents / Follow-on Documents** để lấy FI journal number, company code, fiscal year.
2. Mở `FB03` hoặc **Display Journal Entries**; xem header, tax, currency và các dòng entry view.
3. Mở **G/L view**, chọn **ledger `0L`** nếu đó là leading ledger của tenant (không mặc định mọi hệ thống đều dùng `0L`); hiển thị company-code currency, document currency, PC, segment, cost center, order và WBS.
4. Nếu có extension ledger, ledger-group-specific journal hoặc currency valuation, xác định có cần test ledger khác nữa không.
5. Dùng **Display Line Items in General Ledger / `FAGLL03`** để lọc G/L, period và drill tới journal, kiểm G/L balance effect.
6. Với AP/AR, xem **Supplier/Customer Line Items** để xác nhận reconciliation account và open/cleared status nếu thuộc acceptance.
7. Với MM/SD/PP, quay lại PO history, material document, pricing/condition, order actual costs để đối chiếu nguồn.

### Bước 4 — Chuẩn hóa dữ liệu trước khi so

| Thuộc tính | Quy tắc chuẩn hóa |
|---|---|
| Document key | Company code + FI document + fiscal year; thêm ledger/journal item khi cần. |
| Debit/Credit | Quy về Debit/Credit riêng hoặc signed amount theo một convention duy nhất. |
| Currency | Giữ currency key cho mỗi amount; không so USD với VND. |
| UoM/valuation | Quy quantity, UoM conversion và price unit phù hợp trước tính tiền. |
| Dimension key | Dùng **mã ID**, không dùng short text bị đổi tên/translation; chuẩn hóa blank/null theo rule. |
| Document splitting | Tổng hợp theo account + dimensions + ledger trước khi so expected. |
| Reversal | Nhận diện canceled/reversed documents, chứng từ đảo; chỉ so phạm vi intended net/gross. |
| Rounding | Áp tolerance theo currency và chính sách test đã phê duyệt. |

### Bước 5 — Chấm từng assertion và ghi defect

Kiểm **account** trước, rồi **amount/sign**, tiếp đến **currency/rate**, cuối cùng **dimensions**. Tuy nhiên, nếu cùng lúc sai hai trục, vẫn ghi đủ những sai lệch đã chứng minh. Khi actual thiếu một dòng, không tự sinh một dòng 0 rồi coi là đúng; kiểm giao dịch có thực sự post accounting document hay không.

**Tiêu chí PASS:** tất cả các trường **mandatory** khớp, số tiền nằm trong tolerance, document cân ở những scope bắt buộc, đúng object/period/currency/ledger và document flow không thiếu nghiệp vụ. Nếu có **một assertion trọng yếu FAIL**, test case không được đánh PASS chỉ vì tổng Nợ/Có cân.

## 10. Bài thực hành A — hóa đơn nhà cung cấp dịch vụ trong nước

### 10.1. Dữ kiện

**Ca A độc lập**, mô phỏng tại company code `C100`, chart of accounts huấn luyện, posting date **30/11/2026**, document currency/local currency đều là **VND**, không có giảm giá, WHT, phí, revaluation hay FX. Bộ phận marketing mua một dịch vụ:

| Thuộc tính | Giá trị giả định |
|---|---|
| Net service fee | **100.000.000 VND** |
| Input VAT | **10% giả định**, được khấu trừ 100%, post tax line riêng |
| Supplier | `V-100`, reconciliation G/L `331100` |
| Expense G/L | `642100` |
| Input tax G/L | `133100`, account key `VST` giả định |
| Cost center | `CC-MKT`, thuộc `PC-N` theo validity 2026 |
| Segment | `SEG-CONS`, dẫn xuất từ `PC-N` |
| Currency / Rate | VND / VND, không cần quy đổi |

### 10.2. Tính độc lập và expected lines

```text
Net = 100.000.000
Tax = 100.000.000 × 10% = 10.000.000
Gross AP = 100.000.000 + 10.000.000 = 110.000.000 VND
```

| Line nghiệp vụ | G/L | Debit VND | Credit VND | Mandatory dimensions |
|---|---|---:|---:|---|
| Expense | `642100` | **100.000.000** | 0 | Cost center `CC-MKT`, PC `PC-N`, segment `SEG-CONS`. |
| Input VAT | `133100` | **10.000.000** | 0 | Tax code, tax account; PC/segment phụ thuộc rule G/L view. |
| Supplier AP | `331100` | 0 | **110.000.000** | Supplier `V-100`; PC/segment phụ thuộc splitting/inheritance. |
| **Tổng** | | **110.000.000** | **110.000.000** | Nợ/Có cân ở VND. |

**Các phép kiểm:**

1. Kiểm G/L 642100 đúng expense và cost center `CC-MKT`; sai cost center được coi FAIL dù GL/amount vẫn đúng.
2. G/L 133100 phải mang tax 10 triệu, không bị đưa sang 333xxx; kiểm tax code và `OB40` nếu không khớp.
3. G/L 331100 phải là reconciliation account của `V-100`, Credit 110 triệu.
4. Ở G/L view nếu có splitting, kiểm PC/segment từng dòng **theo chính sách cấu hình**, không tự áp cost center `CC-MKT` lên supplier/tax line.
5. Không ghi nhận expense/VAT/AP thêm lần nữa chỉ để thử nếu tài liệu đầu tiên đã được post; dùng document test mới với ID/reference riêng hoặc reset data có kiểm soát.

### 10.3. Ví dụ defect dù chứng từ cân

Giả sử actual:

| Trường | Expected | Actual | Kết luận |
|---|---|---|---|
| Expense G/L | `642100` | `642100` | PASS |
| Expense Debit | 100.000.000 | 100.000.000 | PASS |
| Cost center | `CC-MKT` | `CC-PROD` | **FAIL** |
| Profit center | `PC-N` | `PC-S` | **FAIL** |
| Input VAT | 10.000.000 | 10.000.000 | PASS |
| Supplier AP | Credit 110.000.000 | Credit 110.000.000 | PASS |
| Total Debit/Credit | 110.000.000 / 110.000.000 | 110.000.000 / 110.000.000 | PASS |

**Kết luận của test case: FAIL** vì hai chiều phân tích quan trọng sai. Điều tra input invoice, default account assignment, cost center master validity, substitution/derivation; không sửa account determination G/L khi G/L đã đúng.

## 11. Bài thực hành B — PO hàng tồn kho, GR và MIRO

### 11.1. Dữ kiện

**Ca B độc lập**: material `RM-100` tại plant `P100`, PO mua **20 EA × 500.000 VND/EA = 10.000.000 VND**, GR định giá, không chênh lệch giá, không freight/discount, không stock âm. Tax input giả định **10%**, được khấu trừ và post tại MIRO, không phát sinh VAT tại GR trong cấu hình giả định.

| Đối tượng | G/L huấn luyện |
|---|---|
| Inventory raw material | `152100` |
| GR/IR clearing | `191100`, key `WRX` theo rule MM |
| Input VAT | `133100` |
| Supplier AP | `331100` |
| Plant, Profit Center | `P100`, `PC-PLANT` theo material/plant |
| Currency | VND |

### 11.2. Expected FI document của GR

| Sự kiện | G/L | Debit VND | Credit VND |
|---|---|---:|---:|
| Inventory tăng | `152100` | **10.000.000** | |
| GR/IR có nghĩa vụ hóa đơn | `191100` | | **10.000.000** |
| **Tổng** | | **10.000.000** | **10.000.000** |

Kiểm **material document 101** trong MIGO, quantity 20 EA và storage location, valuation class, UoM và tài khoản qua `OBYC`. Nếu `RM-100` dùng price control/valuation khác, không ép giá trị 10 triệu khi điều kiện giả định không còn đúng.

### 11.3. Expected FI document của MIRO

| Sự kiện | G/L | Debit VND | Credit VND |
|---|---|---:|---:|
| GR/IR giảm | `191100` | **10.000.000** | |
| Input VAT | `133100` | **1.000.000** | |
| Supplier AP | `331100` | | **11.000.000** |
| **Tổng** | | **11.000.000** | **11.000.000** |

**Đối chiếu xuyên MM/FI:**

- GR/IR net từ hai accounting documents = **Credit 10 triệu − Debit 10 triệu = 0** trước các nghiệp vụ clearing; trạng thái open items có thể vẫn cần clearing.
- **Không** cho rằng một tài liệu FI “20 triệu Nợ/Có” thay thế được hai tài liệu GR và MIRO; phải xem từng business event.
- Material `RM-100`/plant `P100` là source của valuation/profit center; cost center không bắt buộc chỉ vì Inventory G/L đã ghi Debit.
- Nếu actual MIRO có giá trị chi phí/PRD do chênh giá, kiểm **price variance, quantity variance, price control, account assignment** trước khi báo lỗi.

## 12. Bài thực hành C — SD billing và PGI

### 12.1. Dữ kiện

**Ca C độc lập**: doanh nghiệp bán 10 EA thành phẩm `FG-200` từ plant `P200`, sales area test. Net sales **60.000.000 VND**, output VAT giả định **10%**, không discount/freight. Cost of goods sold tương ứng **20.000.000 VND** theo valuation tại thời điểm PGI; không chênh lệch khác. Customer `C-200`, profit center từ material/sales object `PC-SALES` và segment `SEG-CONS` theo cấu hình test.

| G/L | Vai trò |
|---|---|
| `131100` | Customer AR reconciliation |
| `511100` | Sales revenue |
| `333100` | Output VAT |
| `632100` | Cost of Goods Sold |
| `155100` | Finished Goods Inventory |

### 12.2. Billing FI document

```text
Output VAT = 60.000.000 × 10% = 6.000.000 VND
Gross AR   = 60.000.000 + 6.000.000 = 66.000.000 VND
```

| Account | Debit VND | Credit VND | Kiểm nguồn |
|---|---:|---:|---|
| `131100` AR | **66.000.000** | | Customer BP reconciliation |
| `511100` Revenue | | **60.000.000** | `VKOA`/Revenue account key |
| `333100` Output VAT | | **6.000.000** | Tax code/`OB40` hoặc config tương đương |
| **Tổng** | **66.000.000** | **66.000.000** | |

Dùng `VF03`/billing accounting document để xác nhận giá trị và G/L; không lấy invoice total ở SD thay cho FI document details. Profit center/segment cần xác nhận tại G/L view theo cấu hình revenue/AR/tax splitting.

### 12.3. PGI FI document riêng

| Account | Debit VND | Credit VND | Kiểm nguồn |
|---|---:|---:|---|
| `632100` COGS | **20.000.000** | | Delivery GI, valuation `P200` |
| `155100` FG Inventory | | **20.000.000** | Material document và valuation |
| **Tổng** | **20.000.000** | **20.000.000** | |

Tại **PGI**, kiểm movement type thực tế (thường **601** với outbound delivery bán hàng chuẩn), product/batch, số lượng 10 EA, plant và profit center. Nếu revenue đúng nhưng COGS G/L sai, ưu tiên **MM account determination `OBYC`/valuation** cho PGI thay vì sửa `VKOA`.

**Kiểm thử kết hợp:** có **hai** bút toán độc lập: Billing và PGI. Mỗi FI document phải cân trong ledger/currency tương ứng; tích hợp hai chứng từ trong test suite giúp xác nhận **doanh thu và giá vốn** trên cùng process.

## 13. Bài thực hành D — chứng từ ngoại tệ và chênh lệch tỷ giá

### 13.1. Dữ kiện

**Ca D độc lập**, công ty có local currency **VND**. Customer `C-USD` được lập hóa đơn dịch vụ **2.000 USD** (giả định không phát sinh VAT, discount hay phí), thuộc revenue G/L `511200`, AR reconciliation G/L `131200`. Không có revaluation trước khi clearing, không có phí ngân hàng và không có chênh tỷ giá khác. Tỷ giá được quy ước **direct quotation 1 USD = X VND**:

| Mốc | Tỷ giá giả định |
|---|---:|
| Invoice posting 01/11/2026 | **25.000 VND/USD** |
| Payment/clearing 10/11/2026 | **25.200 VND/USD** |

### 13.2. Invoice FI document kỳ vọng

| G/L | Debit USD | Credit USD | Debit VND | Credit VND |
|---|---:|---:|---:|---:|
| `131200` Customer AR | **2.000** | | **50.000.000** | |
| `511200` Service Revenue | | **2.000** | | **50.000.000** |
| **Tổng** | **2.000** | **2.000** | **50.000.000** | **50.000.000** |

### 13.3. Payment/clearing kỳ vọng

Tại tỷ giá mới, khách thanh toán **2.000 USD = 50.400.000 VND**. Giá trị AR đang ghi **50.000.000 VND**, doanh nghiệp có **lãi tỷ giá thực hiện 400.000 VND** theo giả định.

| G/L | Debit USD | Credit USD | Debit VND | Credit VND |
|---|---:|---:|---:|---:|
| `112200` Bank hoặc incoming cash account phù hợp | **2.000** | | **50.400.000** | |
| `131200` Customer AR cleared | | **2.000** | | **50.000.000** |
| `515100` Realized FX gain (minh họa) | 0 | 0 | | **400.000** |
| **Tổng** | **2.000** | **2.000** | **50.400.000** | **50.400.000** |

Trong SAP thực tế, tỷ giá tại **payment**, clearing, bank account, open item valuation và số tiền document currency của dòng **FX difference** phụ thuộc cấu hình; bảng trên là **diễn giải kế toán đơn giản hóa** và không đòi line gain phải hiển thị 0 USD trong mọi hệ thống. Nếu payment post qua **bank clearing subaccount**, account Debit là subaccount ở bước thanh toán, main bank G/L có thể chỉ ghi sau EBS. Phải kiểm chính **posting rule** của luồng đang dùng.

**Kiểm thử bắt buộc:** không chỉ kiểm USD 2.000 đã clear; phải kiểm giá trị VND AR 50 triệu, bank VND 50,4 triệu và lãi FX 400.000 trên G/L/ledger phù hợp, cùng clearing reference và currency type.

## 14. Bài thực hành E — sản xuất: kiểm cost object, account và quantity

**Ca E độc lập**, production order `100077` tại plant `P300` xuất **6 EA** nguyên liệu `RM-300` với giá trị thử nghiệm **100.000 VND/EA**, movement **261**. Order/plant đã mapping đến profit center `PC-PLANT`; không có VAT, landed cost, material price difference hay biến động tồn khác.

| Định khoản kỳ vọng | G/L | Debit VND | Credit VND | Đối tượng cần kiểm |
|---|---|---:|---:|---|
| Material consumption | `621100` | **600.000** | | Production order `100077`; PC `PC-PLANT` theo rule. |
| Raw material inventory | `152100` | | **600.000** | Material `RM-300`, plant `P300`. |
| **Tổng** | | **600.000** | **600.000** | |

Nếu actual có Debit 600.000 vào G/L `621100` nhưng **account assignment là order `100078`**, test vẫn **FAIL** vì chi phí bị đẩy sang lệnh sản xuất sai. Có thể kiểm ở `CO03`, material document, order actual costs và FI journal. Với SAP S/4HANA, cost line có thể thể hiện trên **ACDOCA/Universal Journal**; không yêu cầu một CO-only document độc lập nếu quy trình không tạo.

**Số học**: 6 × 100.000 = **600.000 VND**. Không dùng dữ kiện từ các ca A–D để cộng vào test E; mỗi ca là một phép thử riêng.

## 15. Kịch bản âm và các lỗi cần cố ý phát hiện

Trong môi trường test, nên thiết kế các tình huống **negative test** ở mức mô phỏng hoặc dữ liệu có kiểm soát. Không cần thao tác phá cấu hình production.

| ID | Biến thể cần kiểm | Hành vi kỳ vọng | Tiêu chí FAIL |
|---|---|---|---|
| `NEG-01` | Expense account tồn tại nhưng không cho loại cost center đúng | Hệ thống báo lỗi validation hoặc có rule mapping được phê duyệt | Chứng từ post vào đối tượng sai mà không có giải trình. |
| `NEG-02` | VAT code lệch với nghiệp vụ | Tax condition/calculation theo procedure phải được kiểm tra | Tax amount/account không khớp oracle. |
| `NEG-03` | Material có valuation class khác thiết kế | Account determination phản ánh đúng class hoặc chặn | Tồn kho/expense đi sai G/L. |
| `NEG-04` | Revenue condition không tìm thấy | Pricing analysis cho thấy condition missing/inactive | Post revenue khác quy định nhưng không có lỗi/giải thích. |
| `NEG-05` | USD invoice rate type/date khác thiết kế | Số VND và tỷ giá được giải thích bởi rate thực | Không trace được FX difference hoặc sai local currency. |
| `NEG-06` | Profit center dẫn xuất sai từ cost center | Validation/substitution/master data xử lý theo thiết kế | Tổng FI cân nhưng PC/segment sai. |
| `NEG-07` | Một dòng cost bị split sang hai segments | G/L view theo splitting rule, zero balancing nếu cấu hình yêu cầu | Segment totals không đúng rule dù G/L total đúng. |
| `NEG-08` | Chứng từ gốc bị đảo rồi test vẫn tính cả gốc và đảo như active | Báo cáo net đúng reference và period | G/L amount nhân đôi do không lọc reversal. |
| `NEG-09` | Một journal trong hai ledgers được export thành hai records | Lấy đúng ledger và key | Duplicate lượng do cộng hai ledgers như một. |

Khi phát hiện lỗi, ghi rõ **actual posting vẫn đã được chấp nhận** hay transaction bị **validation block**. Cả hai có thể là kết quả kiểm thử đúng, tùy oracle: nếu testcase âm mong hệ thống ngăn, việc bị chặn là PASS.

## 16. Thiết kế bộ kiểm tra expected/actual có thể tái sử dụng

### 16.1. Mẫu record chuẩn hóa

Dùng một schema đơn giản trong worksheet hoặc công cụ test tự động; không cần truy vấn database để kiểm thử thủ công:

```text
TestCaseId, ScenarioId, SourceDocumentRef
CompanyCode, FiscalYear, Period, AccountingDocument, Ledger
EntryOrGLView, DocumentCurrency, LocalCurrency, ParallelCurrencyType
LineGroupKey, GLAccount, DebitCredit, DocumentAmount, LocalAmount
CostCenter, ProfitCenter, Segment, InternalOrder, WBS, Plant
TaxCode, Partner, SourceLineRef, ReversalFlag
ExpectedValue, ActualValue, Tolerance, Result, EvidenceLink
```

**LineGroupKey** là khóa do test team thiết kế, không nhất thiết là technical field SAP. Ví dụ nhóm **G/L 642100 / PC-N / SEG-CONS / Ledger 0L / VND** sau splitting. Khi so, nhóm theo những chiều thực sự **mandatory** để không tạo false positives vì SAP tách nhiều dòng đúng quy tắc.

### 16.2. Logic đối chiếu gợi ý

```text
For each required assertion:
  1. Find actual record(s) with same
     company code + ledger + currency type +
     account + required dimensions + source reference.
  2. Normalize Debit/Credit sign and currency precision.
  3. Sum actual amounts within the intended comparison group.
  4. Compare with independently approved expected amount.
  5. Validate required dimension keys, period, reversal and status.
  6. Mark PASS only when all mandatory checks pass.
```

**Lưu ý kỹ thuật:** đây là pseudocode minh họa. Nếu app xuất ra **entry view và G/L view** trong cùng file, phải phân luồng trước khi aggregate. Nếu xuất **ACDOCA** bằng CDS/API chính thức, dùng khóa ledger/journal item và quyền đọc phù hợp; đừng join header–item thiếu điều kiện rồi nhân bội chứng từ. Với BSEG và ACDOCA, số dòng có thể khác do document splitting.

### 16.3. Mẫu test matrix tổng hợp

| Test case | G/L | Amount | Currency | Dimensions | Bằng chứng | Overall |
|---|---|---|---|---|---|---|
| `BPT-FI-001` – AP service | PASS | PASS | PASS | **FAIL**: CC sai | FI doc + master CC | **FAIL** |
| `BPT-MM-002` – GR/IR | PASS | PASS | PASS | PASS | PO history + MIGO/MIRO + FI | **PASS** |
| `BPT-SD-003` – Billing & PGI | PASS | PASS | PASS | PASS | Billing + Material + FI docs | **PASS** |
| `BPT-FX-004` – AR payment | PASS | PASS | PASS | PASS | AR/payment + FX G/L | **PASS** |
| `BPT-PP-005` – 261 order | PASS | PASS | PASS | **FAIL**: order sai | 261 doc + CO03 actuals | **FAIL** |

Các trạng thái ở bảng là **ví dụ cách ghi** khi có dữ liệu actual phù hợp. Bài không khẳng định hệ thống nào đã thật sự chạy và tạo kết quả như vậy.

## 17. Phân tích defect và truy nguyên nguyên nhân

### 17.1. Mẫu bug report đủ tái hiện

```text
Defect ID:             BPT-FI-001-D01
Environment:           TEST / client <ID> / SAP release <version>
Scenario:              Supplier Invoice - Domestic Service
Test case:             BPT-FI-001
Source document:       <supplier invoice / vendor / reference>
FI document:           <company code + number + fiscal year>
Ledger / View:         <0L hoặc ledger thực tế> / G/L view
Posting date / Period: <date> / <period>
Expected:              GL 642100, Dr 100,000,000 VND,
                       CC-MKT, PC-N, SEG-CONS
Actual:                GL 642100, Dr 100,000,000 VND,
                       CC-PROD, PC-S, SEG-PROD
Difference:            Cost center, profit center, segment
Evidence:              <FI line screenshot/export, source, master>
Repro steps:           <ordered steps + test data>
Suspected component:   <input/default/substitution/derivation> (not confirmed)
Business impact:       Wrong managerial profitability and cost attribution
Owner:                 <FI/CO functional or master-data team>
Retest result:         <PASS/FAIL + corrected FI doc>
```

Trong báo lỗi, **suspected component** phải tách khỏi **confirmed root cause**. Khi chứng từ đã post, việc sửa master data không nhất thiết tự sửa lại dòng FI/CO quá khứ; cần xác định biện pháp correction/reversal/reposting được phê duyệt và kiểm số kỳ trước/sau.

### 17.2. Bảng khoanh vùng

| Sai lệch | Nguồn kiểm tra đầu tiên | Tầng tiếp theo |
|---|---|---|
| G/L inventory/consumption sai | Material movement + valuation class + `OBYC` | Material master, price control, account modifier. |
| G/L revenue sai | Billing pricing/account key + `VKOA` | Sales area, customer/material account assignment. |
| G/L tax sai | Tax code/procedure + `OB40` | Tax account key và G/L master. |
| Supplier AP G/L sai | BP master reconciliation account | Company code, special G/L, document type. |
| Net/gross sai | Source price, tax base, discount, UoM | Calculation procedures, rounding. |
| Local currency sai | Document rate/date/type | Manual rate, local/parallel currency settings. |
| Cost center/order/WBS sai | Account assignment nguồn | Master validity, substitution/defaults, controlling object. |
| Profit center/segment sai | Cost object/material/PC derivation | Document splitting, substitution, profit center master. |
| Journal document không tìm thấy | Document flow và posting status | Interface errors, parked document, missing posting. |
| G/L total nhân đôi | Ledger/view/filter và join khóa | Export setup, reversal duplication, multiple period. |

Nếu không có journal entry vì **chứng từ mới ở trạng thái parked/held hoặc chỉ mô phỏng**, ghi đó là **business status**, không gọi “zero amount posting”. Nếu có lỗi tích hợp, đọc log interface/application và xác minh có thực sự post FI document trước khi reprocess.

## 18. Tiêu chí nghiệm thu và bộ chứng cứ

| Kiểm soát | Điều kiện PASS | Bằng chứng |
|---|---|---|
| Phạm vi | Đúng client, company code, fiscal year/period, ledger/view và cut-off | Test run header/report filters. |
| Chứng từ nguồn | Đúng input qty, price, currency, tax, BP/material/order | PO, MIRO, billing, PP document hoặc FI source. |
| Account determination | Từng tài khoản G/L/transaction key đúng thiết kế | FI journal + `OBYC/VKOA/OB40` hoặc cấu hình tương đương. |
| Debit/Credit | Đúng phía và không có extra line không giải thích | Journal lines, balance. |
| Amount | Số tiền và dấu khớp, rounding nằm trong tolerance | Calculation worksheet. |
| Currency | Document/local/parallel amounts và tỷ giá khớp theo rule | FI header và line currency columns. |
| Dimensions | Các trường mandatory đúng, validity/hierarchy hợp lệ | G/L view + CO/master-data evidence. |
| Reversal/net | Không đếm trùng chứng từ bị đảo hoặc dữ liệu nhiều ledgers | Document flow và reversal docs. |
| End-to-end | Subledger/stock/CO/revenue trace tới FI tương ứng | Line items, PO history, material docs, billing. |
| Audit | Test case, expected/actual, screenshot/export, owner, defect/retest | Test management repository. |

**Quy tắc nghiệm thu:** một tình huống chỉ PASS nếu đủ các assertion nghiệp vụ đã được thống nhất, không chỉ khi hệ thống báo lưu thành công hoặc Debit bằng Credit. Nếu **expected data chưa được phê duyệt**, đánh dấu **BLOCKED / NEEDS BASELINE** thay vì kết luận PASS hoặc sửa ngược hệ thống theo kết quả thực.

## 19. Câu hỏi ôn tập

1. Vì sao một journal entry cân tổng Nợ/Có vẫn có thể FAIL bài kiểm thử SAP Functional?
2. Sự khác nhau giữa **Entry View** và **General Ledger View** trong SAP S/4HANA là gì, và tại sao số physical lines có thể khác?
3. Khi một GR post vào G/L chi phí thay vì inventory, bạn sẽ kiểm tra **PO account assignment**, **valuation class** và **OBYC** theo thứ tự nào?
4. Billing revenue đúng nhưng COGS G/L sai; kiểm ở `VKOA` hay ở luồng PGI/valuation?
5. Với hóa đơn 2.000 USD tỷ giá 25.000 và thu tiền 2.000 USD tỷ giá 25.200, lãi tỷ giá đơn giản hóa là bao nhiêu VND?
6. Chi phí FI dòng `642100` đã đúng amount, nhưng cost center bị đổi và profit center dẫn xuất sai. Bạn ghi PASS hay FAIL?
7. Tại sao không cộng tổng journal của ledger `0L` và nonleading ledger như hai nghiệp vụ riêng?
8. Khi G/L view có document splitting thành nhiều dòng, cần so oracle theo nguyên tắc nào?
9. Nếu FI entry view chưa có cost center trên tax line, có luôn là lỗi không?
10. Những thông tin nào tối thiểu phải ghi để người khác tái hiện một sai lệch tiền tệ trên accounting document?

**Tự đối chiếu:** (1) sai tài khoản/dimension/currency; (2) entry là góc chứng từ nguồn, G/L phản ánh ledger/splitting; (3) xác định nghiệp vụ/PO loại stock hay expense trước, rồi valuation/account determination; (4) PGI/OBYC/valuation; (5) 2.000 × 200 = **400.000 VND**, nếu không có nghiệp vụ khác; (6) FAIL; (7) double count hai góc sổ khác nhau; (8) aggregate theo G/L + mandatory dimension + ledger + currency; (9) không, tùy rule; (10) company code, document/year, ledger, amount, currency keys, rate/date/type, source, expected/actual.

## 20. Nguồn tham khảo SAP

Các nguồn dưới đây mô tả cấu trúc chứng từ, công cụ phân tích và account determination. Khi áp dụng, chọn **đúng SAP release, deployment model, localization, chart of accounts, ledger và customizing** của doanh nghiệp:

- [SAP Help – Journal Entry: Operational View (ACDOCA, BSEG, BKPF; currencies and dimensions)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/6b356c79dea443c4bbeeaf0865e04207/8444cd578b90a856e10000000a44147b.html).
- [SAP Help – Universal Journal: FAQ (entry view và general ledger integration)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3eb1567cf97543c08087efb0936964e6/8b8e5695c4dc4749a706f9fa2f6bda92.html).
- [SAP Help – Journal Entry Item Browser (company code, G/L, profit center, segment)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/09f09ff897f14129a97ad16a2a81e4d7.html).
- [SAP Help – Display Journal Entries (line items, currencies and related documents)](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/4e69fcc869d94c348b4577291c7c1a09.html).
- [SAP Help – Display Line Items in General Ledger](https://help.sap.com/docs/r/0fa84c9d9c634132b7c4abb9ffdd8f06/latest/en-US/bd874158706b9144e10000000a4450e5.html).
- [SAP Learning – Recording Transactions in the General Ledger](https://learning.sap.com/courses/applying-business-processes-in-accounting-and-financial-close/recording-transactions-in-the-general-ledger_cb39e0fb-32b2-4950-83d4-f26ee2631535).
- [SAP Learning – Setting Up Account Determination for Goods Movements](https://learning.sap.com/courses/configuring-supply-chain-business-scenarios-in-sap-s4hana-cloud-public-edition/setting-up-account-determination_c2813e02-88a0-422f-af4a-28bc70b3179b).
- [SAP Help – Account Determination in SAP S/4HANA](https://help.sap.com/docs/s4hana-best-practices/ycoa/account-determination).
