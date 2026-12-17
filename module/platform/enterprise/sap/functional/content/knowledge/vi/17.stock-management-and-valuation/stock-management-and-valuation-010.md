# Đối chiếu material document, accounting document và báo cáo định giá tồn kho

Một material document chứng minh giao dịch vật tư; accounting document giải thích tác động tài chính; báo cáo tồn kho/định giá tổng hợp một phạm vi dữ liệu tại thời điểm hoặc kỳ được chọn. Ba nguồn này liên quan nhưng không có cùng số dòng, cùng loại giá trị hoặc cùng khóa định danh.

Mục tiêu của bài là **nối đúng chứng từ nguồn, dựng bridge lượng và giá trị, rồi giải thích mọi chênh lệch có căn cứ**. Không ép các tổng bằng nhau bằng cách bỏ dòng, dùng giá hiện tại thay giá lịch sử hoặc post một journal chưa rõ nguyên nhân.

Bài thuộc SAP Functional, phần tồn kho và định giá. Người học cần nối mua hàng, logistics, tài chính và controlling bằng dữ liệu chủ, source documents và bút toán. Case RC10 là dữ liệu học tập tự chứa; các mã, ngày và tài khoản phải map vào môi trường thử. Bài không xác nhận đã chạy trên tenant thật.

## 1. Ba câu hỏi phải trả lời riêng

| Lớp | Câu hỏi | Nguồn chính |
|---|---|---|
| Lượng | Nhận/xuất/chuyển/đảo bao nhiêu và tồn ở đâu? | Material documents, current/historical stock |
| Định giá vật tư | Value và valuation price thay đổi vì giao dịch nào? | Material valuation/price analysis và documents liên quan |
| Sổ tài chính | Inventory, clearing, expense và payable đã ghi bao nhiêu? | Accounting journal entries, G/L balances/line items |

Quantity đúng không bảo đảm value đúng. G/L balanced không bảo đảm inventory account đúng. Report material value đúng không bảo đảm có cùng scope với toàn G/L account.

Ví dụ invoice price difference có thể thay đổi inventory value nhưng không thêm stock quantity. Transfer giữa hai locations trong cùng valuation context có thể thay đổi lượng từng nơi nhưng không đổi tổng value. Một journal FI trực tiếp có thể làm account balance khác material valuation mà không có goods movement tương ứng.

### 1.1. Kết luận đối chiếu tốt

Một hồ sơ cần nêu:

~~~text
Phạm vi cần so:
Nguồn và basis của từng số:
Opening quantity/value/account balance:
Movements và value-only events:
Closing quantity/value/account balance:
Reference links:
Các bridge adjustments có căn cứ:
Residual difference:
PASS / FAIL / BLOCKED / NOT RUN:
Owner phần chưa giải thích:
~~~

Không kết luận “chênh do SAP” chỉ vì hai app hiện hai số khác nhau. Trước hết kiểm ngày, ledger, currency, stock ownership, account scope và cách app tính measure.

### 1.2. Các tổng không nên đem cộng

- Inventory debit và GR/IR credit của cùng GR là hai phía bút toán, không phải hai lần inventory cost.
- Material-document quantity không được cộng với FI quantity của cùng source để tăng tổng stock.
- Report subtotal và detail rows không được cộng cùng lúc.
- Số dư cuối mỗi ngày không được cộng thành số dư tháng.
- Một source có nhiều FI lines/ledgers không làm quantity vật tư tăng theo số lines.
- Opening balance được biết không cần post lại để “tạo đầu vào” cho bài.

## 2. Document concept và khóa liên kết

### 2.1. Material document

Material document có header và items, lưu bằng chứng goods movement: material, quantity/UoM, plant/location, movement/context, batch/special stock khi có, dates và references.

Khóa cần giữ gồm document number, material document year và item. Số document đơn lẻ không đủ giữa các years/systems.

Material document không tự là supplier invoice, delivery invoice hoặc một journal tài chính. Có thể có references tới chúng; phải phân biệt loại đối tượng.

### 2.2. Accounting document

Accounting document có company code, document number, fiscal year và line items; các báo cáo ledger còn cần ledger/ledger group, currency type và valuation view liên quan.

SAP nêu material document được nhận diện bằng number/year, accounting document bằng company/number/fiscal year; các số thường khác nhau. Nếu movement ảnh hưởng FI, accounting document được tạo, và có trường hợp một material document liên quan nhiều accounting documents. [The Document Concept — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/b19bce0a4e5f4256b101ed2be62fa94b.html).

Không join bằng giả định:

~~~text
material_document_number = accounting_document_number.
~~~

Dùng process flow/reference navigation hoặc nguồn dữ liệu được hỗ trợ có mapping đúng. Nếu làm report, giữ source object type và composite key; không cắt số để hai IDs trông giống nhau.

### 2.3. Không áp quan hệ một–một cứng

| Quan hệ | Điều cần nhớ |
|---|---|
| Material document → FI | Có thể không có nếu không accounting-relevant; có thể có nhiều documents/lines |
| FI document → material movement | Có thể từ invoice/price/closing hoặc FI-origin khác, không nhất thiết là GR/GI mới |
| PO item → history | Có nhiều GR/IR/reversal/return theo thời gian |
| Material → account | Nhiều materials có thể dùng chung inventory account |
| Accounting line → quantity | Không phải mọi line đều có quantity vật tư cần cộng |
| Report row → source | Có thể là tổng hợp nhiều documents, materials hoặc currencies |

Không tạo FI document giả cho movement không định giá để làm tỷ lệ “100% material documents có FI”. Tiêu chí là **mọi event có tác động tài chính cần thiết đã có posting đúng**, và mọi absence có lý do đúng scenario.

### 2.4. Source reference phải đi cùng scope

Mẫu dữ liệu:

~~~text
System/client:
Material document/year/item:
Source object type/reference:
Company code/FI document/fiscal year/line:
Ledger/currency type:
Material/valuation area/type:
PO/item hoặc order/delivery:
Original/reversal references:
Posting/document/entry dates:
~~~

Không chỉ giữ PO number rồi nối toàn bộ FI lines của mọi receipts vào một material item. Với batch/serial, thêm identity nhưng không nhân amount theo số serial rows.

## 3. Chốt phạm vi trước khi lấy dữ liệu

### 3.1. Mẫu phạm vi đối chiếu

~~~text
Company code:
Plant/valuation area:
Materials/valuation types/classes:
Inventory G/L accounts:
Ledger và accounting principle/valuation view:
Currency type/display currency:
Reporting key date hoặc fiscal period:
Posting-date cutoff:
Extraction timestamp/timezone:
Stock ownership/special stocks:
Stock types/in-transit scope:
Quantity units/price units:
Actual costing/closing status:
Các filters và quyền truy cập:
~~~

Hai reports có cùng company nhưng khác ledger/currency/period chưa phải một cặp có thể so trực tiếp.

### 3.2. Cấp lượng khác cấp valuation

Quantity có thể xem đến storage location/batch/stock type, trong khi valuation quản lý ở valuation area/type theo thiết kế. Một giá trị hiển thị theo location có thể là phân bổ tính toán, không phải account balance tách riêng location.

Không sum value lặp ở từng location nếu measure đang là total valuation-area value. Đọc grain/measure definition trước export.

Own stock và supplier consignment cùng nằm trong cơ sở không có cùng ownership/valuation. Không lấy tổng physical quantity nhân own-stock price rồi so với inventory G/L.

### 3.3. Currency và ledger

Giữ riêng:

- Transaction/document currency.
- Company code currency.
- Group/global currency và currency type liên quan.
- Display currency và cách quy đổi của report.
- Ledger/valuation view được chọn.
- Fiscal year/period variant và special periods nếu có.

Không cộng VND với USD. Không lấy tỷ giá hiện tại đổi lại document cũ rồi gọi chênh là posting error. Parallel currencies/ledgers có thể cần bridge riêng và source amounts đã lưu.

### 3.4. Quantity và price unit

Quantity phải cùng base/entry UoM hoặc có conversion được xác nhận. Giá 100.000 cho 1 EA khác 100.000 cho 10 EA.

Một invoice 50 EA có thể tạo FI quantity theo cách report biểu diễn; không mặc định tất cả quantity columns là goods movement tăng stock 50. Đọc semantic của measure.

Nếu có catch weight/batch-specific conversion, cần dữ liệu conversion tại giao dịch; không dùng current conversion mù quáng cho lịch sử.

## 4. Báo cáo không có cùng basis

### 4.1. Chọn report theo câu hỏi

| Câu hỏi | Nhóm công cụ tham khảo | Điều phải kiểm |
|---|---|---|
| Tồn hiện tại theo stock dimensions | Stock overview/single/multiple materials | Current timestamp, ownership/type, quantity |
| Lượng tại posting date | Stocks for Posting Date hoặc chức năng tương ứng | Posting date khác entry/document date |
| Material movement history | Material Documents Overview/list | Source items, signs, reversals, value fields |
| Giá trị inventory tại key date | Material Inventory Values/valuation reports | Measure, ledger/currency và coverage |
| Value/price evolution | Material Price Analysis | Period, price determination, closing status |
| Inventory account balance | G/L balances/line items | Opening, period, ledger/currency, FI-origin entries |

Tên/app IDs và khả năng phụ thuộc release. Không dùng một bảng tên transaction làm cam kết mọi tenant đều có cùng app.

### 4.2. Lượng ngày quá khứ không bảo đảm giá ngày quá khứ

SAP mô tả Stocks for Posting Date sử dụng posting date và material documents để xác định stock; entry/document date có thể khác. SAP cũng lưu ý một số operational stock-value displays là phép tính đơn giản, không đại diện actual stock value. [Reporting in Inventory Management — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/5863bd534f22b44ce10000000a174cb4.html?locale=en-us).

Tài liệu Inventory Management overview còn nêu value có thể được tính bằng quantity ở reporting date nhân current material price. Không dùng measure đó làm historical book value nếu basis chưa khớp. [Overview Inventory Management — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/9d688de41e684f2c9c6b467ef8e0ba6f.html?locale=en-US&source=redirect).

Phải ghi công thức/measure của app cụ thể trong release đang dùng. Không khái quát rằng mọi report SAP dùng current price, cũng không khẳng định mọi app có key date đều dùng historical price.

### 4.3. Material inventory value report

Material Inventory Values – Balance Summary được SAP mô tả dùng phân tích quantities/values theo key date, với dimensions như company, G/L, plant, valuation area, material và các measures. [Material Inventory Values – Balance Summary — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/ed83861d4d8c4813b95a726a5303c401.html).

Dùng in-app help để biết exactly measure nào đang so, currency type và key-date behavior. Không chỉ nhìn chữ “Balance” rồi coi mọi tổng bằng G/L balance by period.

### 4.4. Material Price Analysis

Material Price Analysis giúp xem valued transactions và price/difference history theo material/plant/period; structure và actual-costing key figures phụ thuộc price determination và trạng thái Actual Costing. [Material Price Analysis — SAP Help](https://help.sap.com/docs/PRODUCT_ID/7f47a6d9441c46ac86c96fd27f6015f0/1d7f44a78b884a99b951956320ff2980.html?locale=en-US&state=PRODUCTION&version=latest).

Giá actual sau closing khác preliminary valuation. Khi so before/after closing, giữ status/timestamp và closing references. Không gọi một run mới tính toán là đã post closing.

### 4.5. G/L account bao phủ gì?

Một inventory G/L có thể nhận nhiều materials/plants/classes hoặc FI-origin adjustments. Report một material không thể tự bằng toàn account.

Lập scope bridge:

~~~text
G/L inventory balance cùng ledger/currency/cutoff
  = material inventory values thuộc scope phù hợp
  + các materials/valuation areas ngoài query nếu còn
  + postings/adjustments chưa phản ánh ở measure material được chọn
  ± các khác biệt basis đã xác minh.
~~~

Không dùng bridge như nơi nhét một số “other” để residual về 0. Mỗi adjustment cần source/reference và owner.

SAP KBA về chênh hai apps khuyến nghị kiểm FI-origin entries và Reference Document Type; một journal từ Finance có thể không nằm trong MM stock balance. [KBA 3694753 — Difference between Material Inventory Values and Display G/L Account Balances](https://userapps.support.sap.com/sap/support/knowledge/en/3694753).

## 5. Bridge lượng và bridge giá trị

### 5.1. Bridge lượng

~~~text
Closing quantity
  = opening quantity
  + receipts
  - issues
  ± transfers làm đổi scope quantity
  ± returns/reversals/adjustments hợp lệ.
~~~

Transfer cùng plant làm tổng plant không đổi nhưng đổi location. Cross-plant/special stock có thể làm scope khác; đọc source/target.

Invoice-only price variance thường không thêm physical stock quantity. Không cộng invoice quantity vào receipt quantity để làm quantity ledger.

### 5.2. Bridge inventory value

~~~text
Closing material inventory value
  = opening material inventory value
  + inventory debits từ receipts
  - inventory credits từ issues
  ± inventory value corrections từ invoices
  ± price/revaluation/closing effects liên quan
  ± transfer valuation effects trong scope.
~~~

Không dùng toàn invoice amount làm inventory increase nếu invoice còn clearing GR/IR, tax hoặc price difference account. Chỉ lấy phần thực sự tác động inventory trong scope.

### 5.3. Bridge G/L

~~~text
Closing inventory G/L debit balance
  = opening debit balance
  + debits inventory account
  - credits inventory account,
theo cùng company/ledger/currency/period/cutoff.
~~~

Expense, GR/IR, payable và tax được đối chiếu riêng. Chúng giải thích posting nhưng không cộng toàn bộ vào inventory account.

### 5.4. Ba bước nghiệm thu

1. **Document level:** mỗi event source đúng quantity, account, amount và reference.
2. **Material level:** bridge quantity/value đúng theo valuation context.
3. **Account level:** tổng material scope nối với inventory G/L, mọi khác biệt có source.

Một source-level pass không tự đủ account-level pass; một aggregate-level match có thể che hai lỗi bù trừ. Kiểm chi tiết các differences và samples/processes được yêu cầu.
## 6. Case RC10-V: một chuỗi có invoice value-only effect

### 6.1. Fixture và phạm vi

Không có PRACTICE_CONTEXT riêng được cung cấp; RC10 là case giả lập của bài.

| Dữ kiện | Giá trị |
|---|---|
| Company | C810 |
| Plant/valuation area | P810, valuation tại plant trong fixture |
| Locations | L01 và L02 |
| Material | MAT-V10 |
| Base UoM/price unit | EA, giá cho 1 EA |
| Price control | V |
| Currency | VND, cùng currency trong mọi bảng chính |
| Ledger | L10, nhãn lab cho ledger được map |
| Inventory account | INV-10 |
| GR/IR account | GRIR-10 |
| Consumption account/cost center | CONS-10 / CC-10 |
| Supplier/AP | SUP-10 / AP-10 theo master FI |
| Opening tại 01/06/2027 | 100 EA, inventory value 10.000.000 |
| Opening location | L01 có 100 EA, L02 có 0 |
| Opening inventory G/L | Debit 10.000.000, chỉ scope material này |
| Opening GR/IR/AP/consumption của case | 0 |
| Tax/FX/freight/discount | Không có |
| Special stock/split valuation/other materials | Không có |
| Actual Costing closing/revaluation | Chưa có trong nhánh chính |
| Negative stock/other movements | Không có |
| Cutoff | Hết 30/06/2027, extraction sau mọi events chính đã post |

Tài khoản là nhãn chức năng, không phải số G/L có sẵn. Map chart/account determination và account masters phù hợp. Opening được coi là số dư đã xác minh, không phải yêu cầu post lại.

### 6.2. Sequence

| Nhãn | Posting date | Event |
|---|---|---|
| GR-10 | 05/06/2027 | Receipt 50 EA theo PO giá 120.000/EA vào L01 |
| GI-10 | 10/06/2027 | Issue 30 EA từ L01 cho CC-10 |
| TR-10 | 12/06/2027 | Transfer 20 EA L01→L02, cùng material/valuation context |
| IR-10 | 20/06/2027 | Invoice đủ 50 EA, giá 124.000/EA |
| CUT-10 | 30/06/2027 | Chốt quantity/value/GL sau các events |

Document date, posting date và entry date của nhánh chính cùng ngày event. Nhánh nhập trễ được xét riêng.

Giả định price/amount precision của fixture cho các checkpoint tiền như dưới đây. Giá MAP hiển thị có thể được làm tròn; khi chạy SAP phải giữ total value và price unit thực tế. Không tự nhân giá hiển thị làm tròn rồi gọi chênh nhỏ là lỗi posting.

### 6.3. GR-10

Tính:

~~~text
Opening:100 EA /10.000.000.
Receipt:50 EA × 120.000 = 6.000.000.

Sau GR:
Quantity 150 EA.
Inventory value 16.000.000.
MAP lý thuyết 16.000.000 /150 = 106.666,666666... VND/EA.
~~~

Expected posting:

~~~text
Nợ INV-10:  6.000.000
    Có GRIR-10:6.000.000
~~~

Material document giữ 50 EA, PO/item, plant/location và source context. Accounting document ghi stock/clearing effects. Giữ reference navigation thật, không dùng nhãn GR-10 làm số SAP.

### 6.4. GI-10

Fixture issue tại MAP sau GR:

~~~text
30 EA × (16.000.000 /150) =3.200.000.

Nợ CONS-10 / CC-10:3.200.000
    Có INV-10:     3.200.000
~~~

Sau GI:

| Chỉ tiêu | Expected |
|---|---:|
| Quantity plant | 120 EA |
| Inventory value | 12.800.000 |
| Consumption debit | 3.200.000 |
| GR/IR credit | 6.000.000 |
| AP từ case | 0 trước invoice |

Giá trị GI đã post là historical event. Invoice sau không tự viết lại GI-10 thành một số tiền mới trong nhánh không có revaluation/closing của case.

### 6.5. TR-10

Chuyển 20 EA từ L01 sang L02 trong cùng valuation context, không đổi material/type/ownership, không có special valuation effects.

Expected:

~~~text
L01 sau transfer:100 EA.
L02:20 EA.
Tổng plant:120 EA.
Inventory value plant:12.800.000.
Không tạo inventory value delta chỉ do transfer nội bộ này.
~~~

Có material movement/reference. Việc không có FI effect phù hợp fixture; không coi đó là missing accounting document phải “chữa”.

Nếu tenant transaction đổi valuation type/area hoặc có cấu hình khác, đó không còn đúng preconditions. Đọc source/target và supported process trước khi áp expected.

### 6.6. IR-10

Invoice:

~~~text
50 EA × 124.000 = 6.200.000.
GR/IR scope cần clearing:6.000.000.
Invoice price variance:200.000.
~~~

Tại invoice, stock còn 120 EA, đủ coverage cho invoiced quantity 50 EA trong fixture. Variance được đưa vào inventory:

~~~text
Nợ GRIR-10:6.000.000
Nợ INV-10:   200.000
    Có AP-10:6.200.000
~~~

SAP mô tả với MAP, price difference có thể được ghi vào stock khi đủ stock coverage; nếu thiếu coverage, phần phù hợp có thể đi difference account. [Invoices for Purchase Orders — SAP Help](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/be5eb6531de6b64ce10000000a174cb4.html).

Không dùng con số 120 EA để nói đúng 50 EA receipt cụ thể còn nguyên ở kho. Stock coverage là điều kiện valuation của scenario, không phải chứng minh physical lot identity.

### 6.7. Sau invoice

~~~text
Quantity không tăng do IR:120 EA.
Inventory value:12.800.000 + 200.000 = 13.000.000.
MAP lý thuyết:13.000.000 /120 = 108.333,333333... VND/EA.
GR/IR net:0.
AP credit:6.200.000.
Consumption GI-10:3.200.000, giữ như đã post.
~~~

IR-10 có invoice/FI references và inventory value effect, không phải goods receipt bổ sung 50 EA. Nếu chỉ lấy material movement quantities, sẽ không tìm được một quantity increase để giải thích 200.000; phải có value-only bridge.

Không hạch toán thêm 200.000 vào consumption để “đưa GI về invoice price” nếu chưa có quy trình revaluation/closing được xác định. Case chính không có action đó.

## 7. Ba bảng đối chiếu tại CUT-10

### 7.1. Material quantity

| Thành phần | L01 | L02 | Tổng plant |
|---|---:|---:|---:|
| Opening | 100 | 0 | 100 |
| GR-10 | +50 | 0 | +50 |
| GI-10 | −30 | 0 | −30 |
| TR-10 | −20 | +20 | 0 |
| IR-10 physical quantity delta | 0 | 0 | 0 |
| **Closing EA** | **100** | **20** | **120** |

Invoice quantity 50 không cộng thêm vào tổng received. Transfer có hai phía theo location nhưng tổng plant không tăng 40 hoặc giảm 20.

### 7.2. Material inventory value

| Thành phần | Inventory value delta |
|---|---:|
| Opening | 10.000.000 |
| GR-10 inventory debit | +6.000.000 |
| GI-10 inventory credit | −3.200.000 |
| TR-10 value delta | 0 |
| IR-10 inventory variance debit | +200.000 |
| **Closing material inventory value** | **13.000.000** |

Nếu chỉ dùng opening+GR−GI sẽ ra 12.800.000, thiếu invoice effect 200.000. Chênh này không tự chứng minh quantity sai hoặc thiếu GR.

### 7.3. Inventory G/L

| Posting vào INV-10 | Debit | Credit |
|---|---:|---:|
| Opening |10.000.000 |0 |
| GR-10 |6.000.000 |0 |
| GI-10 |0 |3.200.000 |
| IR-10 |200.000 |0 |
| **Closing debit balance** | **13.000.000** | |

Ở cùng ledger/currency/scope, inventory G/L và material value đều 13.000.000. Giữ actual account line references; không chỉ tổng từ Excel tự tính.

### 7.4. Các accounts khác

~~~text
GRIR-10:
  Credit GR 6.000.000.
  Debit IR 6.000.000.
  Net 0.

CONS-10:
  Debit 3.200.000.

AP-10:
  Credit 6.200.000 trước payment.
~~~

Không cộng AP 6.200.000 vào inventory 13.000.000. AP giải thích nguồn nghĩa vụ, không phải stock còn tại cutoff.

Một bridge kiểm tổng principal trong fixture:

~~~text
Inventory 13.000.000 +consumption 3.200.000
  =opening inventory 10.000.000 +invoice 6.200.000.
~~~

Đây là balance trong scope nhỏ, không phải trial balance toàn company. Không dùng nó khi có tax/FX/other materials/closing mà chưa bổ sung dữ kiện.

### 7.5. Matrix source và effect

| Source | Quantity delta | Inventory delta | FI/documents cần giữ |
|---|---:|---:|---|
| GR-10 | +50 EA | +6.000.000 | Material source và accounting inventory/GRIR |
| GI-10 | −30 EA | −3.200.000 | Material source và accounting inventory/consumption |
| TR-10 | 0 plant, đổi locations | 0 | Material transfer và source/target; FI absence có lý do |
| IR-10 | 0 physical | +200.000 | Supplier invoice, FI inventory/GRIR/AP và price/value source |

Nhìn bảng để thấy không thể nghiệm thu bằng tỷ lệ mỗi movement có đúng một FI document hoặc mỗi value event có quantity mới.

## 8. Nhánh RC10-S: cùng procurement, standard valuation

### 8.1. Fixture độc lập

Clone riêng, không cộng vào MAT-V10:

- Material MAT-S 10, S 100.000/EA.
- Opening 100 EA/value 10.000.000.
- Receipt 50 EA theo PO 120.000.
- Issue 30 EA.
- Transfer 20 EA trong cùng valuation context.
- Invoice 50 EA giá 124.000.
- Không price change/Actual Costing closing, tax/FX/other events.

Dùng PRD-10 làm nhãn price difference account. Các accounts khác được map phù hợp; không tự dùng cùng G/L nếu policy phân biệt materials.

### 8.2. Expected postings

GR:

~~~text
Nợ Inventory:5.000.000
Nợ PRD-10:   1.000.000
    Có GR/IR:6.000.000
~~~

GI:

~~~text
Nợ Consumption:3.000.000
    Có Inventory:3.000.000
~~~

IR:

~~~text
Nợ GR/IR:6.000.000
Nợ PRD-10: 200.000
    Có AP:6.200.000
~~~

Transfer không thêm value delta trong fixture.

### 8.3. Closing và so sánh S/V

| Chỉ tiêu | RC10-V | RC10-S |
|---|---:|---:|
| Closing quantity |120 EA |120 EA |
| Closing inventory |13.000.000 |12.000.000 |
| Consumption đã post |3.200.000 |3.000.000 |
| PRD debit trong fixture |0 |1.200.000 |
| AP credit |6.200.000 |6.200.000 |
| GR/IR |0 |0 |

Inventory khác 1.000.000 là có thể giải thích, không phải vì report một bên bị thiếu 10 EA. V/S có valuation behavior khác; cần giữ price control trong đối chiếu.

SAP mô tả standard price giữ stock valuation theo fixed price và đưa variances vào difference account; MAP có thể cập nhật stock value khi điều kiện phù hợp. [Posting Price Variances — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/5a70b6531de6b64ce10000000a174cb4.html).

Không kết luận “V không bao giờ có PRD”. Thiếu coverage hoặc scenario khác cần expected khác.

## 9. Nhánh PRICE-DATE: quantity quá khứ và current-price display

### 9.1. Dữ kiện nối có chủ đích

Bắt đầu từ closing RC10-V ngày 30/06:

~~~text
120 EA/value 13.000.000.
~~~

Ngày 05/07 có price/value change được phép trong fixture, làm inventory value thành 13.200.000 và current valuation price 110.000/EA. Không có goods receipt/issue mới, quantity vẫn 120 EA.

Giữ price-change/material valuation/Material Ledger/accounting documents do process thực tế tạo. Không khẳng định chỉ có hoặc không có một loại document cụ thể khi chưa đọc app/release. Mục tiêu là đây **không phải receipt thêm quantity**.

Inventory value delta tháng 7:

~~~text
13.200.000 -13.000.000 = 200.000.
~~~

### 9.2. Hai số cùng đúng ở hai basis

Sau ngày 05/07, một operational report được xác nhận tính value bằng historical quantity × current price:

~~~text
Quantity tại 30/06:120 EA.
Current price:110.000.
Displayed calculated value:13.200.000.
~~~

Historical booked material/GL value tại 30/06 của fixture vẫn 13.000.000 trước July effect, nếu query và history basis đúng.

Bridge:

~~~text
Operational calculated 13.200.000
  -current-price effect 200.000
  =June historical 13.000.000.
~~~

Đây là mismatch report basis, không tự là mất/chậm FI posting. Không sửa historical June value lên 13.200.000 chỉ để hai app bằng nhau.

### 9.3. Không nhân current price cho mọi mục đích

Với transaction history, dùng actual amounts đã post. Với current valuation display, dùng measure thật. Với period-end actual costing, dùng status/currency/valuation và closing results phù hợp.

Không lấy price 110.000 hiện tại nhân GI 30 đã post để “sửa” GI-10 từ 3.200.000 thành 3.300.000 trong báo cáo lịch sử. Nếu có revaluation consumption thật, phải có process/posting/reference riêng.

## 10. Nhánh FI-ONLY: G/L có phần không cập nhật material stock

### 10.1. Dữ kiện giả lập quan sát

Clone closing RC10-V, không cộng PRICE-DATE:

- Material quantity 120/value 13.000.000.
- Inventory G/L trước adjustment 13.000.000 debit.
- Có một journal FI-origin đã được đưa vào dataset lab: inventory debit 500.000, offset riêng.
- Journal không cập nhật quantity hoặc material inventory value của query.
- Cùng ledger/currency/cutoff.

Đây là dữ kiện phân tích, không phải yêu cầu tự post manual journal vào inventory. Các accounts có thể hạn chế direct posting; phải giữ source/reference và policy.

### 10.2. Bridge

~~~text
Material inventory value:13.000.000.
FI-origin inventory debit:500.000.
G/L closing:13.500.000.
Difference:500.000, có journal reference.
~~~

Chênh đã được giải thích chưa đồng nghĩa journal là đúng nghiệp vụ hoặc được phép. FI owner phải đánh giá classification/approval/correction riêng.

Không tạo material receipt 500.000 để ép stock value khớp FI. Không xóa journal khỏi report GL mà không ghi scope change. Không tự gọi journal này là một goods movement thất lạc.

### 10.3. Drilldown hợp lý

Từ G/L line items, lấy reference document type/source, user, posting date, ledger/currency, account assignment và journal references. So với material-origin population.

Phân loại:

~~~text
Material-origin sources đã nối được.
Invoice/price/closing sources có value effect.
FI-origin sources ngoài material quantity ledger.
Unresolved sources cần owner phân tích.
~~~

Giữ unresolved riêng; đừng gán hết vào “manual FI” chỉ vì chưa tìm được material document.
## 11. Cutoff, nhập trễ và hai lần trích xuất

### 11.1. Các mốc cần giữ

| Mốc | Dùng để kiểm |
|---|---|
| Document date | Ngày chứng từ nguồn theo ý nghĩa business field |
| Posting date | Kỳ/ngày hạch toán và lựa chọn report |
| Entry date/time | Khi dữ liệu thực sự được ghi vào hệ thống |
| Event time ngoài hệ thống | Thời điểm vật lý/nghiệp vụ từ nguồn kho |
| Extraction time | Khi report/dataset được lấy |
| Closing status/time | Trạng thái period-end tại lần quan sát |

Không tự cho các ngày bằng nhau. Posting date khác entry date có thể hợp lệ theo quy trình kỳ, nhưng phải được giải thích.

### 11.2. Nhánh LATE độc lập

Dữ kiện:

- MAT-L10, S 100.000/EA.
- Stock trước event:100 EA/value 10.000.000.
- Kho issue 10 EA ngày 30/06 lúc 16:00.
- Interface chưa post tại snapshot 30/06 lúc 23:00.
-01/07 lúc 09:00: owner xử lý thành công với posting date 30/06 theo quy trình kỳ được phép.
- Fixture posting value 1.000.000, cost center CC-L10.
- Không events khác.

| Quan sát | Expected |
|---|---|
| Snapshot 30/06 lúc 23:00 trước entry |100 EA/value 10.000.000; nguồn kho có event pending |
| Chạy lại 01/07 sau 09:00, lọc posting date đến 30/06 |90 EA/value 9.000.000; issue thuộc kỳ 6 theo posting date |
| Entry timestamp của issue |Tháng 7, giải thích late posting |

Report month-end chạy lại có thể thay đổi vì late entry vào kỳ cũ. Không kết luận dữ liệu bị sửa sai chỉ từ tổng khác nhau; kiểm entry/logs và quyền.

### 11.3. Khi kỳ cũ không được phép

Không mở kỳ hoặc backdate tự động để giống fixture. Owner MM–FI xác định cách xử lý và bridge nguồn kho–hệ thống–kỳ báo cáo.

Nếu chưa có quyết định, ghi BLOCKED cho posting kỳ cũ, vẫn báo pending quantity/value/source. Không đổi ngày event vật lý hoặc xóa interface error.

Accrual/correction ngoài MM, nếu cần, là branch có owner và references riêng; phải tránh ghi trùng khi interface được reprocess.

### 11.4. Snapshot context

~~~text
Posting cutoff:
Fiscal year/period:
Extraction timestamp/timezone:
Ledger/currency:
Closing status:
Source records included:
Pending/late records known:
Report/app/release/measure:
~~~

Không gọi report lúc 23:00 là số cuối cùng nếu còn events chờ và cửa sổ posting chưa chốt.

## 12. Reversal, return và net/gross views

### 12.1. Reversal không xóa source

Issue và reversal có thể net về 0 nhưng gross history giữ cả hai documents và references. FI originals/reversals cũng cần được đối chiếu.

Không loại original khỏi extract chỉ vì reversed rồi vẫn giữ reversal âm. Cũng không giữ original mà bỏ reversal.

### 12.2. Nhánh REV độc lập trước invoice

Clone RC10-V đến sau GI-10, chưa TR/IR:

~~~text
Sau GR:150 EA/value 16.000.000.
Issue 30/value 3.200.000 ->120 EA/value 12.800.000.
~~~

Giả định reversal được phép, source amount và context của fixture cho phép đảo đúng issue trước khi có value event khác:

~~~text
Reversal quantity:+30 EA.
Inventory debit:+3.200.000.
Consumption credit:3.200.000.
~~~

Sau cặp issue/reversal:150 EA/value 16.000.000; net consumption 0; GR/IR credit 6.000.000 chưa invoice.

Trong tenant khác thời điểm/price/scope, đọc supported reversal valuation thay vì mặc định current price × quantity. Correction khác kỳ cần bridge period totals và cumulative totals riêng.

### 12.3. Return khác cancellation

Return phản ánh hàng quay lại/đi về supplier hoặc customer theo process. Cancellation có thể sửa posting sai; mục đích và documents khác nhau.

Supplier return sau invoice không tự chứng minh AP đã giảm hoặc tiền đã hoàn. Cần credit/correction và payment/clearing khi thuộc scope.

Bài không yêu cầu hủy payment, mở kỳ cũ hoặc receipt giả để lấy đủ stock cho reversal.

### 12.4. Sign convention

~~~text
Receipts dương, issues âm?
Debit/credit là hai cột hay amount có dấu?
Reversal dùng movement khác hay flag?
Credit memo amount có dấu gì?
Quantity là base hay entry unit?
~~~

Không đổi dấu hai lần. Credit đã âm thì không trừ thêm chỉ vì cột debit/credit ghiC. Net GR đã trừreturn thì không trừ lại ở cuối bridge.

## 13. Material Ledger, price change và closing

### 13.1. Material Ledger và Actual Costing

Ghi price determination, currencies/valuations và Actual Costing scope/status. Một material hiện trong Material Price Analysis không tự chứng minh đã có actual price sau closing.

Trước và sau closing có thể là hai snapshots khác basis. Giữ run status và documents, không chỉ tên kỳ.

### 13.2. Value-only events cần source riêng

Invoice variance, price change, order settlement hoặc revaluation có thể đổi inventory value mà không có GR/GI physical quantity tương ứng.

Tìm source thực tế: invoice, material valuation/price, Material Ledger hoặc accounting references. Không gọi mọi residual là “Material Ledger” khi chưa có run/document để chứng minh.

### 13.3. Chưa post và đã post closing

| Trạng thái | Cần kiểm |
|---|---|
| Calculated/test | Đã có postings hiệu lực chưa? |
| Post closing thành công | Documents, ledger/currency được cập nhật |
| Error/not distributed | Phần chưa phân bổ và impact |
| Reversed/repeated | Gốc/đảo/lần mới và status cuối |

SAP mô tả Material Price Analysis có beginning inventory, receipts, consumption, ending inventory, revaluation và differences chưa phân bổ tùy trường hợp. [Material Price Analysis — SAP Help](https://help.sap.com/docs/PRODUCT_ID/7f47a6d9441c46ac86c96fd27f6015f0/1d7f44a78b884a99b951956320ff2980.html?locale=en-US&state=PRODUCTION&version=latest).

Không lấy actual price sau closing nhân mọi historical issues rồi thay amount gốc. Nếu consumption revaluation có thật, giữ original và revaluation postings riêng.

### 13.4. Bridge mở rộng cho closing

~~~text
Pre-close inventory value:
Closing inventory adjustment đã post:
Consumption adjustment đã post:
Difference accounts cleared/remaining:
Ledger/currency/period:
Run status và documents:
Post-close inventory value:
~~~

Case chính không cho một run để tính periodic unit price. Không tự thêm tỷ lệ actual cost rồi tuyên bố đã closing. Thiếu fixture thì NOT RUN/BLOCKED.

### 13.5. Previous period

Backposting, previous-period price changes và period shift có quy tắc cập nhật theo process. SAP FAQ giải thích các trường hợp backposting/revaluation trong Material Price Analysis. [Actual Costing: FAQ — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/7983787263a7480483f3ae8b88d438da.html).

Truy source dates, periods và valuation status; không dùng current opening cộng một delta tùy ý để sửa báo cáo kỳ cũ.

## 14. Quy trình từ tổng đến chi tiết

### 14.1. Chuẩn bị nguồn

Dùng supported apps/reports trong tenant. Ghi scope, filters, measure/sign/UoM, grain, keys, key-date basis, extraction time và quyền.

Không sửa source exports để totals bằng nhau. Nếu chuẩn hóa dữ liệu, giữ nguồn và transformation trace trong quy trình thực hành được phép.

### 14.2. Lượng trước

1. Chốt opening.
2. Lấy material events cùng posting cutoff.
3. Chuẩn hóa UoM/sign.
4. Giữ source/target transfers đúng scope.
5. Áp returns/reversals một lần.
6. So closing reconstructed với stock report cùng basis.
7. Tách late/pending/out-of-scope.

Không đưa invoice quantity vào quantity increase nếu không có physical delta.

### 14.3. Value tiếp theo

1. Chốt opening valuation cùng area/type/currency.
2. Lấy inventory effects từ GR/GI.
3. Bổ sung invoice adjustments.
4. Bổ sung price/settlement/closing effects thuộc scope.
5. Đọc price/precision tại từng event.
6. So material ending value cùng basis.
7. Giữ calculated operational values ở bridge riêng.

Quantity bridge × current price không phải phương pháp duy nhất để reconstruct historical value.

### 14.4. Nối G/L

1. Chốt opening G/L cùng company/ledger/currency/period.
2. Lấy inventory debit/credit lines.
3. Nối material-origin sources bằng references.
4. Phân loại invoice/price/closing/FI-origin.
5. Kiểm materials/areas khác dùng chung account.
6. So closing account balance.
7. Mọi residual chưa giải thích có owner.

GR/IR, expense và AP giải thích case nhưng không được cộng tất cả vào inventory balance.

### 14.5. Grain và many-to-many join

~~~text
Material item M1:quantity 10.
FI source có 3 lines:inventory,GRIR,variance.
Material item có 10 serial rows.
Join thẳng có thể tạo 30 rows.
Không cộng quantity 10 trên 30 rows thành 300.
~~~

Tổ chức dữ liệu:

- Material events giữ grain document/year/item/context phù hợp.
- FI giữ line key, ledger và currency.
- Batch/serial details là identity bridge riêng.
- Source links dùng quan hệ đã biết, không nối tùy ý theo amount.
- Aggregate mỗi measure ở grain của nó trước khi combine.

Không dùng distinct amount để chữa duplication: hai postings khác nhau có thể cùng số tiền và đều cần tính.

### 14.6. Match amount chỉ là dấu hiệu

Hai documents cùng 1.000.000 không chứng minh là một cặp. Reference/process flow là căn cứ; amount/date/material dùng kiểm bổ sung.

Thiếu reference thì ghi exception và tìm bằng supported navigation. Không điền FI number bằng material number hoặc đoán theo dãy liền kề.

## 15. Triage differences

| Triệu chứng | Kiểm trước | Tránh chữa sai |
|---|---|---|
| Quantity lệch | Cutoff/UoM/locations/transfers/reversals | Post value adjustment |
| RC10-V thiếu 200.000 value | Invoice inventory effect | Tạo GR quantity giả |
| GL cao 500.000, material đúng | FI-origin journal/scope | Sửa MAP để khớp |
| Historical display value khác | Current-price measure/key date | Sửa historical FI |
| Movement không có FI | Value relevance/ownership/context | Tạo journal để đủ cặp |
| Material document có nhiều FI docs | Process/company/ledger/references | Chỉ giữ một |
| Amount sai nhưng account đúng | Price control/unit/coverage | Thêm account row |
| Account sai nhưng amount đúng | Transaction key/dimensions | Đổi quantity |
| GR/IR chưa về 0 | Partial scope/timing/reversal/status | Ép clearing bằng journal |
| AP khác invoice net | Tax/FX/credit/payment/scope | Cộng AP vào inventory |
| Chạy lại month-end thay đổi | Entry time/late posting | Xóa entries mới |
| Pre/post closing khác | Posted adjustments/run status | Gọi là missing GR |
| Parallel currency lệch | Currency type/ledger/basis | Dùng tỷ giá hôm nay |
| Report tổng gấp đôi | Grain/serial/FI/history joins | Sửa source postings |
| Net 0 nhưng còn open items | Clearing status/references | Ghi cleared chỉ từ tổng |
| Một material không bằng account | Scope materials/areas chung G/L | Gán chênh vào rounding |

### 15.1. Explained khác resolved

- **Explained:** có source/basis chứng minh difference.
- **Resolved:** root cause/correction đã được xử lý, readback đạt.
- **Accepted exception:** owner chấp nhận theo quy trình, có scope/reason.
- **Unresolved:** chưa đủ evidence; không được che bằng plug value.

FI-ONLY 500.000 có thể explained nhưng chưa resolved nếu journal sai. PRICE-DATE 200.000 có thể không cần correction vì basis đúng; cần dùng report phù hợp.

### 15.2. Rounding

MAP hiển thị 108.333,33 × 120 = 12.999.999,60, khác total 13.000.000 là 0,40 do phép nhân giá hiển thị trong ví dụ. Đọc total value, price unit và precision.

Không gán 500.000 vào rounding. Tolerance phải chốt theo currency/measure/mục tiêu, không chọn sau khi nhìn residual.

### 15.3. Mẫu defect

~~~text
Title:[scope][layer] Sai lệch cụ thể
Environment/product/release/app:
Company/plant/material/valuation type:
Ledger/currency/key date/extraction:
Source document references:
Expected quantity/value/account:
Actual:
Report measure/basis:
Opening/movements/closing bridge:
Residual và items đã giải thích:
Evidence:
Owner và bước kiểm tiếp:
~~~

“MM/FI không khớp” thiếu currency/ledger/date chưa đủ để owner tái hiện.
## 16. Evidence và runbook thực hành

### 16.1. Gói bằng chứng

| Nhãn học tập | Nội dung |
|---|---|
| E-SCOPE | Company, plant, material, accounts, ledger, currency, ngày và measure |
| E-OPEN | Opening quantity, valuation value và G/L balance |
| E-MASTER | Price control, price unit, valuation data và mapping |
| E-MAT | Material document/year/item, quantity, sign, location và references |
| E-FI | Accounting keys, ledger, currency, account và amount |
| E-INV | Invoice, source giá và inventory/GRIR/AP effects |
| E-VALUE | Valuation/price analysis và value-only sources |
| E-REPORT | Parameters, measure definition, extraction time và totals |
| E-LINK | Source-to-accounting links, cardinality và exceptions |
| E-RECON | Quantity/value/account bridges và residual |
| E-CLOSE | Closing/price change status khi thuộc scope |
| E-RESULT | Expected/actual, kết luận và owner |

Các E-* là labels quản lý hồ sơ, không phải SAP object types. Không cần một ảnh duy nhất chứa mọi dữ liệu.

### 16.2. Roles lab

| Nhãn | Công việc |
|---|---|
| WH-10 | Receipt/issue/transfer thử |
| BUY-10 | PO, purchase price và units |
| AP-10 | Invoice và supplier account scope |
| MD-10 | Material valuation master |
| MMFI-10 | Account determination và document linkage |
| CTRL-10 | Consumption/CO và inventory analysis |
| GL-10 | G/L, ledger/currency và FI-origin sources |
| AUD-10 | Đối chiếu và exception log |

Map accounts thật trong môi trường thử. Không dùng admin user đại diện mọi role. Bài không yêu cầu post production journal hoặc gửi chứng từ ra ngoài.

### 16.3. Một vòng kiểm

1. Chốt E-SCOPE và basis các reports.
2. Chụp opening quantity/value/G/L cùng master.
3. Chạy RC10-V trong sandbox hoặc dùng bộ chứng từ thử được giao.
4. Sau mỗi event, đọc material/accounting/source references.
5. Bổ sung invoice inventory delta 200.000; không cộng invoice quantity vào stock.
6. Lập quantity bridge theo plant và locations.
7. Lập material value bridge bằng actual amounts.
8. Lập inventory G/L bridge cùng ledger/currency.
9. Kiểm GR/IR, consumption và AP riêng.
10. Drill down residual theo source/reference.
11. Chạy branches độc lập cần thiết.
12. Bàn giao kết quả và evidence.

Quyền read vẫn đủ để đối chiếu bộ chứng từ có sẵn. Không cần tạo thêm postings chỉ để một báo cáo có dữ liệu.

### 16.4. Khi phát hiện lỗi

Giữ evidence trước sửa, xác định lớp sai, giao đúng owner và dùng correction được hỗ trợ. Trước reversal phải kiểm dependencies, kỳ và stock. Sau correction đọc lại cả quantity, value và G/L, giữ original references.

Một phép tính trong bài không tự cấp quyền post. FI-ONLY là dữ kiện phân tích giả lập, không phải yêu cầu tạo journal thật.

## 17. Ma trận kiểm thử đề xuất

Đây là **kế hoạch**, không phải kết quả đã chạy. Các nhánh độc lập, trừ sequence RC10-V và PRICE-DATE được nêu rõ.

| ID | Ca kiểm | Expected trọng tâm | Evidence |
|---|---|---|---|
| T01 | Scope | Cùng company, area, ledger, currency và cutoff | E-SCOPE |
| T02 | Opening V | 100 EA, value/G/L 10.000.000 | E-OPEN |
| T03 | GR-10 | +50 EA; inventory +6.000.000; GRIR credit 6.000.000 | E-MAT/E-FI |
| T04 | Link GR→FI | References/composite keys, không so số bằng nhau | E-LINK |
| T05 | GI-10 | −30 EA; inventory −3.200.000; đúng CC-10 | E-MAT/E-FI |
| T06 | TR-10 | L01−20/L02 + 20; plant/value không đổi | E-RECON |
| T07 | Transfer không có FI effect | Absence đúng fixture, không tạo journal giả | Context/readback |
| T08 | IR-10 | Quantity không đổi; inventory +200.000 | E-INV |
| T09 | Quantity cuối | L01 100, L02 20, total 120 EA | E-RECON |
| T10 | Material value cuối | 13.000.000, gồm invoice effect | E-VALUE |
| T11 | Inventory G/L cuối | 13.000.000 cùng scope | E-FI/E-RECON |
| T12 | GRIR/CONS/AP | 0; debit 3.200.000; credit 6.200.000 | Line items |
| T13 | RC10-S | 120 EA/value 12.000.000, PRD 1.200.000 | Master/FI |
| T14 | S/V cùng lượng | Giải thích value khác, không sửa quantity | E-VALUE |
| T15 | PRICE-DATE July | 120 EA/value 13.200.000 sau change | Price/valuation docs |
| T16 | June quantity × current price | Calculated 13.200.000 khác historical 13.000.000 | Measure |
| T17 | FI-ONLY | G/L 13.500.000, material 13.000.000 | Journal refs |
| T18 | Explained và resolved | Có source chưa tự chứng minh journal đúng policy | Owner/decision |
| T19 | LATE trước entry | SAP 100 EA/value 10.000.000, event pending | Snapshot |
| T20 | LATE sau entry | 90 EA/value 9.000.000 ở posting kỳ 6, entry kỳ 7 | Dates/docs |
| T21 | REV | Gốc/đảo net 0, giữ gross history | Reversal links |
| T22 | Return sau invoice | Inventory/AP/payment kiểm riêng | Return/credit refs |
| T23 | Nhiều accounting documents | Giữ source links cần thiết, không ép một–một | E-LINK |
| T24 | Materials dùng chung account | Population đầy đủ trước so G/L | Account detail |
| T25 | Currency mismatch | Phát hiện trước khi tổng | E-SCOPE |
| T26 | Ledger/valuation mismatch | Cùng basis trước kết luận | Ledger/measure |
| T27 | Price unit/UoM | Chuẩn hóa đúng, giữ conversion phù hợp | Source/master |
| T28 | Quantity-only/special stock | Value relevance và ownership đúng scenario | Context |
| T29 | MAP không đủ coverage | Expected inventory/PRD split riêng | Stock/price/docs |
| T30 | Closing chưa post | Không đưa unposted delta vào G/L bridge | Run status |
| T31 | Closing đã post | Bridge đúng adjustments/ledger/currency | E-CLOSE |
| T32 | Previous-period posting | Giải thích posting/entry và valuation views | Source periods |
| T33 | Many-to-many join | Không nhân quantity/value | Grain/keys |
| T34 | Hai documents cùng amount | Không match chỉ theo tiền | E-LINK |
| T35 | Rounding display price | Total value/price unit và tolerance chốt trước | Precision |
| T36 | G/L/master lỗi | Giao đúng lớp, không sửa quantity | Mapping/master |
| T37 | Quyền/filter thiếu | Nêu coverage, không suy mất posting | User/filter |
| T38 | Timeout/retry | Readback trước retry, không post trùng | Request refs |
| T39 | Correction | Đọc lại quantity/value/G/L và original link | Correction docs |
| T40 | Historical/current config | Giữ account/amount đã post và change trace | Change/docs |

T22, T28–T32 cần fixture bổ sung khi mở rộng. Chưa có dữ liệu thì NOT RUN/BLOCKED; không dùng case chính làm bằng chứng cho mọi variant.

## 18. Bài tập độc lập và tự đối chiếu

### 18.1. Quy ước

Các câu A–I độc lập. Dùng VND, EA, giá cho 1 EA; không tax, FX, freight, discount, payment hoặc events ngoài đề.

MAP giả định đủ coverage cho invoice và precision phù hợp các totals. Không có closing/revaluation trừ khi đề nói. Opening đã được xác minh, không post lại.

### 18.2. Đề bài

**A — Bridge V.** Opening 100 EA/value 10.000.000. GR 50 EA giá 120.000; GI 30 EA trước invoice; IR đủ 50 EA giá 124.000. Tính quantity/value sau GR, amount GI, invoice inventory delta và closing. IR có thêm 50 EA vào stock không?

**B — Bridge S.** Cùng sequence A nhưng material S 100.000. Tính inventory/PRD tại GR, expense GI, PRD tại IR và closing quantity/value. Tổng variance bao nhiêu?

**C — Transfer.** L01 có 120 EA; plant value 13.000.000. Chuyển 20 EA sang L02, cùng valuation context, không đổi price/type/ownership. Tính locations/plant quantity/value. Không có FI effect có tự là missing document không?

**D — Report basis.** Tại 30/06, historical quantity 120 EA, booked value 13.000.000. Sau price change có source ngày 05/07, current price là 110.000. Report được xác nhận lấy June quantity × current price. Tính display value và bridge. Có cần post June journal để khớp không?

**E — FI-only.** Material value 13.000.000, G/L 13.500.000. Có FI-origin debit 500.000 vào inventory, không cập nhật material query. Giải thích difference. Bridge khớp có chứng minh journal đúng policy không?

**F — Cutoff.** Material S có 100 EA/value 10.000.000. Kho issue 10 EA ngày 30/06, SAP entry 01/07 với posting date 30/06 theo quy trình được phép, value 1.000.000. So snapshot trước entry với report chạy sau entry theo June posting cutoff. Giữ mốc nào?

**G — Duplication.** GR item 10 EA/value 1.000.000 nối với 3 FI lines và 10 serial rows thành 30 rows. Report cộng quantity thành 300 và inventory amount thành 30.000.000. Có cần sửa source MM/FI không? Grain nào đúng?

**H — Thiếu coverage.** Invoice variance 100.000; supported trace xác nhận inventory chỉ nhận 20.000, PRD 80.000. Quantity không đổi. Analyst yêu cầu toàn 100.000 vào inventory để giống A. Có đúng không? Bridge thế nào?

**I — Net/gross.** Issue 5 EA/value 500.000 rồi reversal đầy đủ cùng scope theo fixture. Net issue 0. Có được xóa hai events khỏi audit không? Bỏ original, giữ reversal âm làm bridge sai thế nào?

### 18.3. Đáp án

**A:**

~~~text
Sau GR:150 EA/value 16.000.000.
MAP =16.000.000 /150.
GI 30 = 3.200.000.
Sau GI:120 EA/value 12.800.000.
IR delta =50 × (124.000−120.000) =200.000 vào inventory.
Closing:120 EA/value 13.000.000.
IR không thêm physical quantity.
~~~

**B:**

~~~text
GR:inventory 5.000.000 +PRD 1.000.000 / GRIR 6.000.000.
GI:consumption 3.000.000 / inventory 3.000.000.
IR:GRIR 6.000.000 +PRD 200.000 / AP 6.200.000.
Closing:120 EA/value 12.000.000.
PRD debit lũy kế 1.200.000.
~~~

| Câu | Checkpoint |
|---|---|
| C | L01 100/L02 20, total 120 EA; value 13.000.000. FI absence đúng fixture. |
| D | 120 × 110.000 = 13.200.000; basis difference 200.000. Không post June journal chỉ để khớp display. |
| E | Material 13.000.000+FI-only 500.000=G/L13.500.000. Explained, còn đánh giá policy/correction. |
| F | Trước entry 100/value 10.000.000; sau entry 90/value 9.000.000 ở June cutoff. Giữ event/posting/document/entry/extraction và timezone. |
| G | Material item, FI line/ledger/currency và serial bridge giữ grain riêng. Không sửa source vì report join sai. |
| H | Inventory 20.000+PRD 80.000=variance 100.000. Không ép toàn bộ vào inventory khi conditions khác A. |
| I | Giữ gross events/references. Bỏ original làm reversal tạo tăng quantity/value giả trong net bridge. |

### 18.4. Viết bảng source-to-account

~~~text
Source label:
Real source object type/key:
Physical quantity delta:
Inventory value delta:
Other accounts:
Material/FI/ML references:
Ledger/currency/dates:
Report measures chứa event:
Expected/actual:
Exceptions:
~~~

Checkpoint của RC10-V:

| Event | Physical quantity | Inventory value | Other effects |
|---|---:|---:|---|
| GR-10 | +50 EA | +6.000.000 | GRIR credit 6.000.000 |
| GI-10 | −30 EA | −3.200.000 | Consumption debit 3.200.000 |
| TR-10 | 0 plant | 0 | Locations−20/+20 |
| IR-10 | 0 | +200.000 | GRIR debit 6.000.000, AP credit 6.200.000 |

Không gán source object type của IR là goods receipt. Đọc IDs thật và giữ cardinality thực tế.

### 18.5. Câu hỏi giải thích

1. Vì sao material document có thể không có FI document?
2. Vì sao một material document có thể liên quan nhiều accounting documents?
3. Vì sao invoice variance đổi value nhưng không đổi physical quantity?
4. Vì sao quantity quá khứ × current price chưa chắc là historical book value?
5. Vì sao một material không bằng toàn inventory account?
6. Vì sao GR/IR, AP và expense không cộng vào inventory?
7. Vì sao ledger/currency phải chốt trước?
8. Vì sao explained difference chưa đồng nghĩa resolved error?
9. Vì sao net 0 chưa đồng nghĩa cleared hoặc chưa từng có event?
10. Vì sao closing calculated chưa đủ làm G/L adjustment?

Trả lời bằng source, basis, keys và posting effects; tên transactions chưa đủ chứng minh reconciliation.

## 19. Tiêu chí nghiệm thu và bàn giao

### 19.1. Điều kiện đạt

1. Scope company/area/material/account/ledger/currency/date thống nhất.
2. Measure/report logic được ghi rõ.
3. Opening quantity/value/G/L có nguồn.
4. Material events đúng sign, UoM, source và transfer context.
5. Accounting links dùng references/composite keys, không ép một–một.
6. Inventory effects gồm các invoice/price/closing events cần thiết.
7. Ba bridges khớp hoặc differences được chứng minh.
8. GRIR/AP/expense/PRD được phân tích riêng.
9. Cutoff/reversal/current price/closing được giải thích đúng.
10. Reports không nhân amounts/quantities do joins.
11. Correction có owner, source links và readback.
12. Residual không bị plug; phần chưa chạy ghi đúng trạng thái.

Không bắt mọi reports đều bằng nhau. Cùng basis cần khớp; khác basis cần bridge/evidence.

### 19.2. Trạng thái

- **PASS:** preconditions đủ, actual đạt expected và evidence đủ.
- **FAIL:** đủ điều kiện nhưng posting/report/control sai.
- **BLOCKED:** thiếu điều kiện để chạy hoặc đánh giá.
- **NOT RUN:** chưa thực hiện.

Aggregate match do hai errors bù trừ không đạt. Report basis difference đúng không cần sửa FI, nhưng cần chọn measure đúng câu hỏi.

### 19.3. Mẫu bàn giao

~~~text
Case/branch:
Environment/product/release/apps:
Company/valuation area/material/type:
Inventory accounts:
Ledger/currency/valuation:
Key date/period/posting cutoff:
Extraction timestamp/timezone:
Closing status:

Quantity opening/events/closing:
Material value opening/events/closing:
G/L opening/debits/credits/closing:
Source-to-account links:
Invoice/price/closing/FI-origin effects:
GRIR/expense/PRD/AP checkpoints:
Explained differences:
Unresolved residuals:
Correction references:
PASS / FAIL / BLOCKED / NOT RUN:
Evidence:
Owner and remaining actions:
~~~

Kho cần lượng/vị trí/source; buyer/AP cần giá/units/invoice scope; FI/controlling cần ledger/currency/value effects; report owner cần measure/grain/filter. Một ảnh ending balance không thay cả hồ sơ.

## 20. Tài liệu tham khảo

Chọn đúng product/deployment/release trên nguồn. RC10, accounts, sequence và branches là fixture học tập.

- [The Document Concept — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/b19bce0a4e5f4256b101ed2be62fa94b.html): document types, keys và quan hệ material–accounting.
- [Reporting in Inventory Management — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/5863bd534f22b44ce10000000a174cb4.html?locale=en-us): posting-date stock và value displays.
- [Overview Inventory Management — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/9d688de41e684f2c9c6b467ef8e0ba6f.html?locale=en-US&source=redirect): current-price calculation trong phạm vi app.
- [Material Inventory Values – Balance Summary — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/ed83861d4d8c4813b95a726a5303c401.html): key-date analysis và dimensions.
- [Material Price Analysis — SAP Help](https://help.sap.com/docs/PRODUCT_ID/7f47a6d9441c46ac86c96fd27f6015f0/1d7f44a78b884a99b951956320ff2980.html?locale=en-US&state=PRODUCTION&version=latest): value/price history và Actual Costing context.
- [Invoices for Purchase Orders — SAP Help](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/be5eb6531de6b64ce10000000a174cb4.html): GR/IR, standard/MAP và stock coverage.
- [Posting Price Variances — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/5a70b6531de6b64ce10000000a174cb4.html): variance vào inventory hoặc difference accounts.
- [Actual Costing: FAQ — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c56f622a2edf491b9f1b596b55587009/7983787263a7480483f3ae8b88d438da.html): closing/backposting và analysis.
- [KBA 3694753 — Difference between Material Inventory Values and Display G/L Account Balances](https://userapps.support.sap.com/sap/support/knowledge/en/3694753): khác report logic và kiểm FI-origin entries.

Nguồn giải thích cơ chế, không thay bằng chứng tenant. Kết luận thực hành dựa trên readback, source references và bridges cùng scope; bài chưa xác nhận đã post hoặc close kỳ nào.
