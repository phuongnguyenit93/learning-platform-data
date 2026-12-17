# Đối chiếu billing document, khoản phải thu, doanh thu và thuế

Invoice tổng5.170.000 không có nghĩa doanh thu5.170.000 hoặc khách vẫn còn nợ5.170.000 ở mọi thời điểm. Thuế nằm trong gross nhưng có account/treatment riêng; payment làm giảm phải thu mà không giảm invoice history; credit memo có thể giảm entitlement và thuế mà không có hàng trả về.

Bài hướng dẫn đối chiếu **billing, FI customer items, revenue và output tax bằng references, signs, currency và cutoff nhất quán**. Trong SAP Functional, mục tiêu là xác định mỗi sai lệch nằm ở source, posting, settlement, reporting hay business treatment, rồi bàn giao correction có thể kiểm chứng.

## 1. Mục tiêu và phạm vi

### 1.1. Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt net, tax, gross, invoiced receivable, outstanding AR và cash.
2. Nối billing items với journal entries/customer items đúng company/year.
3. Đọc entry view và G/L reporting view mà không tính trùng document splitting.
4. Đối chiếu revenue có sales deductions/freight và tax lines riêng.
5. Dựng roll-forward AR sau payment, credit, cancellation và settlement.
6. Phân biệt partial payment, residual item và invoice clearing.
7. Chọn currency, ledger, date và cutoff phù hợp.
8. Tách billing revenue của main khỏi recognized revenue của mô hình chuyên biệt.
9. Phân loại missing posting, wrong account/customer/tax, timing và report grain errors.
10. Ghi evidence, expected/actual và acceptance cho từng checkpoint.

### 1.2. Mô hình áp dụng

Main dùng SAP S/4HANA Sales Billing, FI Accounts Receivable và G/L trong cùng system. Regular delivery-related sale, cùng document/local currency, simple immediate revenue posting, không có withholding, cash discount, special G/L, external tax hoặc Central Finance replication.

Các nhánh multicurrency, installment, invoice list, returns, revenue recognition và tax reporting là extensions độc lập cần facts/configuration riêng.

Không có PRACTICE_CONTEXT riêng được cung cấp. **BR229** và clones là dữ liệu học tập tự chứa, không phải tenant execution hoặc dữ kiện của bài khác.

Tax rates trong fixture phục vụ số học. Không dùng chúng làm tax-law guidance cho một giao dịch thật; tax owner chốt code/base/date/reporting treatment của tenant.

### 1.3. Scope cần chốt

~~~text
Product/deployment/release:
Company/sales area/payer:
Source/billing types và accounting relevance:
Order/delivery/item references:
Company/fiscal year/accounting document keys:
Document/local/group currency và ledger/view:
Pricing conditions/account keys/revenue/deduction/charge accounts:
Tax codes/base/rates/accounts/reporting context:
Billing/posting/service-tax/reporting dates:
Payment terms/baseline/clearing method:
Payment/credit/cancellation/residual/write-off scope:
Special G/L/reconciliation mapping:
Revenue-recognition model:
Output/eDocument/integration state:
Roles/cutoff/baseline/selection filters:
~~~

Thiếu read access không chứng minh target posting không có. Ghi UNKNOWN/BLOCKED cho phần chưa xác minh.

## 2. Định nghĩa measures trước khi so số

### 2.1. Các đại lượng chính

| Measure | Ý nghĩa |
|---|---|
| Billing base value |Giá trị trước relevant discounts/charges theo pricing |
| Billing net |Giá trị commercial chưa output tax theo procedure |
| Tax base |Base dùng tính tax; không luôn bằng net |
| Output tax |Tax amount theo code/base/rate/rounding |
| Billing gross |Customer invoice total theo scope |
| Posted invoiced AR |Customer debit/credit tạo từ relevant billing postings |
| Outstanding AR |Net obligations còn mở sau payment/credit/clearing/differences |
| Cash received |Tiền đã nhận theo bank/payment process, không bằng invoice amount tự động |
| Net revenue effect |Revenue/charges trừ relevant sales deductions theo scope |
| Recognized revenue |Revenue theo recognition model; có thể khác billing timing/amount |
| COGS |Cost of goods sold từ logistics/costing process, không là output tax |

Không đặt cùng nhãn “doanh thu” cho invoice gross, net, billed-revenue analytical column và recognized revenue.

### 2.2. Hai bridges khác nhau

Commercial bridge cho main:

~~~text
Base−trade discount+charge=net.
Net+output tax=gross.
~~~

AR roll-forward:

~~~text
Closing AR
= opening AR
+ posted invoice/debit amounts
− posted credits/cancellations
− payments applied/posted trong scope
± other customer-account movements.
~~~

Bridge thứ hai cần dùng đúng signs và include scope. Cash-on-account, partial/residual, FX, write-offs và clearing có thể thay presentation; không suy outstanding chỉ từ invoice total.

### 2.3. Billing status khác payment status

Invoice posted chưa paid. Customer item cleared không có nghĩa invoice canceled. Source billing complete không có nghĩa AR 0.

Một pro forma có amount nhưng không tạo regular FI receivable. Một saved invoice chưa FI có billing amount nhưng chưa có invoice journal. Phải đọc type/relevance/status và target.

### 2.4. Journal entry và các views

Journal có header/line items; FI có thể bổ sung ledger-specific assignments, currencies và document-splitting lines. Entry view và G/L view có thể khác line counts nhưng cùng business chain. [Journal Entries — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/b050d7531a4d424de10000000a174cb4.html?locale=en-US).

Không dùng “invoice có một item nên journal phải có đúng ba lines” như rule chung. Chốt view/ledger/grain trước SUM.

## 3. Case BR229: từ invoice tới settlement

### 3.1. Dữ kiện

| Dữ kiện | Giá trị giả lập |
|---|---|
| Company/sales area |C229 / S229-D20-V20 |
| Sold-to/ship-to/bill-to/payer |ST229 / SH229 / BT229 / PY229 |
| Material/plant/storage location |MAT229 / P229 / L229 |
| Order/item |SO229/item10,10 EA |
| Delivery |D229A 10 EA, GI completed |
| Opening stock/cost |20 EA;300.000 VND/EA, fixed trong fixture |
| Currency |VND, same FI currency |
| Base selling price |500.000 VND/EA |
| Trade discount |10% trên base value |
| Freight charge |200.000 VND toàn invoice, taxable trong fixture |
| Output tax giả lập |10% net including freight |
| Invoice |INV229A, regular FI-relevant |
| Invoice/billing/posting date |2027-03-10, open period |
| Initial payment |PAY229A 2.000.000 VND, partial payment với reference |
| Price credit |CM229A net 200.000 + tax 20.000 = gross 220.000 |
| Credit reason |Approved value rebate, không hàng trả về/không đổi physical quantity |
| Credit posting date |2027-03-15, cùng kỳ trong main |
| Final payment |PAY229B 2.950.000 VND, sau credit |
| Cash discount/FX/write-off/withholding |Không có |
| Opening customer balance |0 trong fixture |
| Other documents/movements |Không có ngoài sequence |

Các IDs là aliases; điền exact lab keys khi thực hành. Dates là fixture, không calendar/schedule claim từ nguồn bên ngoài.

### 3.2. Invoice amounts

~~~text
Base 10×500.000=5.000.000.
Trade discount 10%=500.000.
Freight 200.000.
Net 5.000.000−500.000+200.000=4.700.000.
Tax 10%×4.700.000=470.000.
Gross 5.170.000.
~~~

Tax base bằng net chỉ do assumptions main. Statistical cost hoặc subtotal nếu hiển thị không được cộng thêm vào gross.

### 3.3. Logistics boundary

~~~text
GI 10.
Stock 20−10=10 EA.
COGS 10×300.000=3.000.000.
Closing inventory value 3.000.000.
~~~

Invoice posting, payment và value-only credit của main không làm stock thay đổi. Credit200.000 không có nghĩa nhận lại0,4 EA hay giảm original GI 10.

### 3.4. Event sequence

| Mốc | Event | Expected trọng tâm |
|---|---|---|
| R0 |GI 10 đã post, chưa invoice |Stock 10/COGS 3.000.000; no invoice AR/revenue |
| R1 |INV229A saved, chưa FI theo checkpoint |Billing gross 5.170.000 có; invoice journal chưa có |
| R2 |Invoice FI posted |AR 5.170.000, net revenue 4.700.000, tax 470.000 |
| R3 |Partial payment 2.000.000 posted |Net customer balance 3.170.000; invoice history không đổi |
| R4 |Value credit gross 220.000 posted |Net billed entitlement 4.950.000; AR 2.950.000; net revenue 4.500.000/tax 450.000 |
| R5 |Final payment 2.950.000 và clearing |AR 0; total cash 4.950.000; revenue/tax vẫn4.500.000/450.000 |

R1 là checkpoint để thấy billing save khác FI posting, không claim app luôn tách automatic posting như vậy. Lab có thể disable auto theo plan hoặc đọc actual state tương đương.

### 3.5. Amount ledger theo cutoff

| Cutoff | Original invoice gross | Posted credit gross | Cash posted | Net billed entitlement | Net AR balance | Net revenue effect | Net output tax |
|---|---:|---:|---:|---:|---:|---:|---:|
| R1 |5.170.000 saved |0 |0 |5.170.000 commercial |0 invoice FI effect |0 |0 |
| R2 |5.170.000 |0 |0 |5.170.000 |5.170.000 |4.700.000 |470.000 |
| R3 |5.170.000 |0 |2.000.000 |5.170.000 |3.170.000 |4.700.000 |470.000 |
| R4 |5.170.000 |220.000 |2.000.000 |4.950.000 |2.950.000 |4.500.000 |450.000 |
| R5 |5.170.000 |220.000 |4.950.000 |4.950.000 |0 |4.500.000 |450.000 |

“Net billed entitlement” ở đây là invoice−value credit, không phải net-before-tax. Dùng label này để tránh gọi4.950.000 là revenue net.

R1 AR 0 là effect của fixture chưa posted, không có nghĩa customer commercial obligation không tồn tại. Operational billing và accounting views phải giữ riêng.

### 3.6. Invoice journal layout của main

| Direction | Account meaning | Amount |
|---|---|---:|
| Debit |Customer AR PY229 |5.170.000 |
| Debit |Trade sales deduction |500.000 |
| Credit |Gross goods revenue |5.000.000 |
| Credit |Freight revenue/charge account |200.000 |
| Credit |Output tax payable |470.000 |

~~~text
Debit total5.670.000 = credit total5.670.000.
Net revenue 5.000.000+200.000−500.000=4.700.000.
Customer gross 5.170.000=net 4.700.000+tax 470.000.
~~~

Tenant có thể post net hoặc khác line layout; expected accounts/keys phải được chốt. Main tách deductions/charges để luyện reconciliation, không hardcode line count.

### 3.7. Payment và credit effects

PAY229A:

~~~text
Debit bank/bank-clearing account2.000.000.
Credit customer AR 2.000.000.
Không post sales revenue/tax lại.
~~~

CM229A:

~~~text
Debit value-rebate/sales-deduction account200.000.
Debit output tax payable20.000.
Credit customer AR 220.000.
Không goods movement hoặc quantity return trong main.
~~~

PAY229B:

~~~text
Debit bank/bank-clearing account2.950.000.
Credit customer AR 2.950.000.
Clearing đúng invoice/payment/credit items theo process.
~~~

Bank-clearing debit chưa luôn là final bank statement reconciled cash; main dùng payment posted measure, bank reconciliation ngoài scope.

## 4. Nối documents trước khi SUM

### 4.1. Exact keys

~~~text
Billing document/item/type:
Source order/delivery/item:
Accounting company/document/fiscal year:
Reference document type/original reference:
Customer line item:
Credit/cancellation original references:
Payment/clearing document/year/item:
Ledger/currency/view:
Posting/document/billing/tax dates:
~~~

Document number đơn lẻ có thể chưa unique ngoài company/year context. Reference/assignment có thể hỗ trợ tìm nhưng không thay technical relation nếu values không unique.

### 4.2. Navigation từ billing

Dùng process/document flow hoặc journal navigation được supported. Kiểm target type/company/year và source reference, không chỉ một FI document cùng amount.

SAP mô tả assignment/reference numbers có thể giúp nối related billing/credit/cancellation transactions và tìm payment references; values phụ thuộc copying-control rules. [KBA 3334115 — SAP Support](https://userapps.support.sap.com/sap/support/knowledge/en/3334115).

Không join bằng customer PO text alone:hai invoices có thể chung PO, một invoice có thể gộp nhiều orders.

### 4.3. Navigation từ customer item

Customer item view phục vụ financial operations; không phải mọi revenue figure ở đó là exact posted revenue breakdown. SAP khuyến nghị mở journal entry để xem revenue items; multiple orders có thể nằm trong một invoice nên sales-order field không luôn đủ. [Manage Customer Line Items: FAQ — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/3b675ddaf93a47f395e64dfbcd2b03b3.html).

Không lấy một analytical Billed Revenue column thay G/L revenue ledger khi cần reconcile exact accounts.

### 4.4. One-to-many là bình thường

Một billing có nhiều items, conditions, tax groups và FI lines. Một payment có thể clear nhiều invoices; một invoice có nhiều payments/credit/residuals.

Dựng mapping thay vì kỳ vọng one-to-one number. Main đơn giản một invoice nhưng full chain vẫn gồm several accounting events.

### 4.5. Completeness trước amounts

Trước khi totals khớp, phải biết population đủ:

1. Regular FI-relevant billing documents trong scope.
2. Credit/debit/cancellation documents liên quan.
3. FI postings của chúng.
4. Customer movements/payment/clearing cần cho AR view.
5. Exclusions như pro forma/preliminary/other companies.
6. Cutoff và statuses.

Một missing invoice có thể bị một duplicate invoice khác bù total; total match chưa đủ completeness proof.

## 5. Billing sang FI: net, tax và gross

### 5.1. Relevance và posting state

| State | Measure có thể dùng |
|---|---|
| Proposal/preliminary |Planned values, chưa final posted billing |
| Saved regular invoice chưa FI |Billing amounts/source status, no assumed journal |
| Posted regular invoice |Billing↔customer/revenue/tax bridge |
| Pro forma/non-FI |Không kỳ vọng regular receivable |
| Canceled |Original/cancellation chain theo actual FI state |
| Grouped/special route |Mapping theo architecture, không ép main one-journal expectation |

Lifecycle Completed có exceptions. Đọc type/relevance/target; no open AR cũng không tự là unposted vì item có thể đã cleared.

### 5.2. Invoice posting không tự bảo đảm

SAP có supported release/post action và error diagnosis khi billing chưa FI. Kiểm exact document/target thay vì tạo invoice mới. [Posting Billing Documents to Financial Accounting — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html).

Clone PENDING229:invoice saved 5.170.000 nhưng account-determination error, target journal absence đã verified. Billing amount có, FI invoice AR/revenue/tax effect0 tại cutoff; stock 10/COGS 3.000.000 từ GI vẫn có.

Không manual post AR/revenue để bù. Sửa origin và release existing invoice theo process, rồi đọc target.

### 5.3. Revenue lines không bằng net từng dòng

Main có goods revenue 5.000.000, freight 200.000 và deduction 500.000, tổng net 4.700.000.

Lấy only goods-revenue account5.000.000 rồi so invoice net 4.700.000 tạo difference300.000 do scope trong main. Cần account set đúng: goods+charges−deductions.

Accounts có thể được phân nhiều profit centers/segments. Đọc account keys/determination và signed values, không chỉ one G/L line.

### 5.4. Tax không phải revenue

AR 5.170.000 gồm net 4.700.000 và tax 470.000. Không journal “chênh470.000” vào sales để AR bằng revenue.

Tax treatment thực tế có cash-basis/deferred/exempt/withholding branches cần model riêng. Main chỉ output-tax fixture đơn giản.

### 5.5. Sign conventions

Chọn business signs:customer balance positive khi debit còn phải thu; revenue positive magnitude khi credit income; deduction positive magnitude được trừ; tax payable positive khi liability; cash received positive amount trong scope.

Nếu extract debit-positive/credit-negative, transform có tài liệu. Không trộn raw signed amounts với magnitudes rồi trừ hai lần.

### 5.6. Balance 0 chưa đủ

Journal balance không chứng minh correct customer, revenue/deduction/charge G/Ls, tax data, company/currency/ledger/dates, assignments, references hoặc no duplicate event.

Wrong account vẫn balance. Không thêm suspense line tùy ý để ép reconciliation.

### 5.7. Entry view và G/L view

Document splitting có thể thêm lines/assignments trong G/L view. Customer entry và reconciliation G/L presentation không là hai receivables để cộng.

Chọn view/ledger cho câu hỏi. Khi đối chiếu customer subledger với reconciliation G/L, so corresponding totals cùng company/currency/cutoff; không SUM cả hai.

### 5.8. Reconciliation account

Customer postings cập nhật assigned reconciliation accounts. SAP mô tả đây là accounts nhận postings từ subledger, không phải regular G/L để post manual trực tiếp. [Maintaining General Ledger Accounts — SAP Learning](https://learning.sap.com/courses/basics-of-customizing-for-financial-accounting-gl-ap-ar-in-sap-s-4hana/maintaining-general-ledger-g-l-accounts).

Nếu totals lệch, kiểm population/special G/L/alternative accounts/currency/view/integration trước correction. Không post trực tiếp reconciliation account để bù dashboard.

## 6. Khoản phải thu sau payments và credits

### 6.1. Invoice amount giữ lịch sử

R3 vẫn có original invoice 5.170.000, payment 2.000.000 và net customer balance 3.170.000. Revenue 4.700.000/tax 470.000 không giảm chỉ vì khách trả một phần.

Không sửa invoice total thành3.170.000. Statement outstanding phải label khác original invoice amount.

### 6.2. Partial payment

Main dùng partial payment reference invoice. Original invoice và payment có thể vẫn open riêng, dù net customer balance giảm.

SAP phân biệt partial payment giữ original invoice/payment open; residual method clear chúng và tạo remaining open item. Hai phương pháp có thể cùng balance nhưng khác line-item states. [Partial Payments Versus Residual Items — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/279bad94d6414e05aab0cacf42eb3803.html?locale=en-US).

Đừng nói invoice đã partly cleared nếu actual giữ full invoice open và payment credit riêng. Dùng exact customer-item evidence.

### 6.3. Residual clone

RESIDUAL229 độc lập, chỉ invoice 5.170.000 và payment 2.000.000, không main credit. Original invoice/payment được cleared; new residual item3.170.000 có reference.

Balance bằng partial clone nhưng keys/count khác. Original invoice không open không chứng minh customer đã trả đủ5.170.000.

Residual terms/baseline/reason codes phải đọc theo configuration. Không mặc định mọi dates tự giữ nguyên.

### 6.4. Payment on account

Payment chưa allocated có thể giảm net customer balance nhưng invoice-specific outstanding/link khác. Chốt câu hỏi là customer exposure hay invoice allocation.

Không subtract on-account cash khỏi từng invoice tùy ý. Main partial payment có reference; on-account cần clone/rule riêng.

### 6.5. Value credit

CM229A là rebate net 200.000/tax 20.000/gross 220.000, không return. R4:

- Net billed entitlement 5.170.000−220.000=4.950.000.
- Net revenue 4.700.000−200.000=4.500.000.
- Tax 470.000−20.000=450.000.
- AR 5.170.000−2.000.000−220.000=2.950.000.

GI vẫn10 EA. Không chia credit 200.000 cho price500.000 để báo return0,4 EA khi credit không quantity-relevant.

### 6.6. Credit posted khác cleared

Credit có thể chưa cleared against invoice tại R4. Net customer balance 2.950.000, nhưng original invoice line vẫn có thể5.170.000 open.

Nêu cả account net và item/clearing view. Invoice-specific question cần applicable credit/payment references; customer total không được gán vào một invoice bất kỳ.

### 6.7. Final settlement

R5 customer debit 5.170.000 và credits2.000.000+220.000+2.950.000=5.170.000. Relevant items được cleared; AR 0.

Total payments4.950.000 bằng net billed entitlement 4.950.000. Clearing không post sales revenue/tax thêm trong main no-FX/no-discount/no-write-off.

### 6.8. Reason codes và write-offs

Reason codes có thể điều khiển differences/residual/write-off. Không coi mọi short payment là credit memo hoặc trade discount.

Nếu có write-off, thêm account/amount/authority vào bridge. Main không có; không tự đóng2.950.000 bằng tolerance.

### 6.9. Cash discount

Cash discount theo terms/base/dates khác trade discount 500.000 của invoice. Tax adjustments có thể phụ thuộc country/configuration.

CASH229 no-tax độc lập:invoice 1.000.000, approved2% discount trên base 1.000.000, eligible payment 980.000. Cash 980.000+discount 20.000=AR 1.000.000.

Không dùng clone20.000 giảm main AR hoặc tax. Main không cash discount.

### 6.10. Refund/overpayment

Payment/credits vượt receivable có thể tạo customer credit/on-account balance. Negative AR không tự là missing revenue.

Refund là cash event riêng cần authorization/reference. Cancellation không tự trả tiền thật; giữ billing/customer/payment/bank chain.

## 7. Tax reconciliation từ billing tới reporting

### 7.1. Không chỉ amount

Tax control cần country/jurisdiction/company, departure/destination/classifications, code/rate/reason, base/rounding, relevant date, billing tax group, FI tax lines/account và reporting period.

Billing tax 470.000 bằng FI470.000 nhưng wrong code/country vẫn fail. Tax owner xác nhận treatment, functional owner trình bày derivation.

### 7.2. Tax roll-forward main

| Event | Tax base change | Tax payable effect |
|---|---:|---:|
| Invoice |+4.700.000 |+470.000 |
| Payment 2.000.000 |0 |0 |
| Value credit |−200.000 |−20.000 |
| Final payment |0 |0 |
| Net |4.500.000 |450.000 |

Không tính tax từ remaining AR 2.950.000 bằng10%. Payment không làm tax base main giảm theo cash. Cash-basis/deferred-tax branch cần model riêng.

### 7.3. Multiple rates

Group theo tax code/rate/country/base và compare từng group. Header total tax chưa đủ chứng minh classifications.

Không dùng average rate thay tax code. Expected rounding theo supported item/header/group rule, không manual adjustment tùy ý cho máy tính khớp.

### 7.4. Dates của correction

Credit date/tax reporting date có thể khác original invoice theo country/process. Không assume correction luôn kỳ gốc hoặc luôn kỳ hiện tại.

SAP nêu tax reporting date có rules và country dependencies. Chọn relevant configuration/local documentation. [Tax Reporting Date — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/052b9c8012254d7c9c98462524b44b5c.html?q=time+dependent+tax).

Main cùng kỳ để học bridge. Reporting compliance cần owner xác nhận; không copy dates fixture.

### 7.5. Whole tax account khác invoice tax

Tax G/L có nhiều transactions/tax settlements ngoài invoice. Không so whole closing balance với470.000 của một invoice.

Chọn exact population hoặc roll-forward opening+movements−settlements. Giải thích other movements/exclusions; không post adjustment ép whole account bằng main.

### 7.6. Output/eDocument và FI

External accepted invoice chưa chứng minh FI tax/reporting đúng. FI tax posted chưa chứng minh eDocument sent/accepted.

Kiểm từng layer và correction theo country solution/status. Không edit PDF để thay tax-code correction.

## 8. Cancellation, debit và returns

### 8.1. Cancellation clone

CANCEL229 độc lập:invoice 5.170.000 đã FI, không payment/credit. Full supported cancellation posted offset original.

Net invoice/customer/revenue/tax effects0. GI 10/stock 10/COGS 3.000.000 vẫn có nếu chưa logistics reversal.

SAP mô tả cancellation tạo related billing document, offset FI khi original posted và có thể mở source billing lại; original chưa FI có treatment khác. [Canceling Billing Documents — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/2a70b6535fe6b74ce10000000a174cb4.html).

Giữ history; không SUM cancellation như positive sales hoặc xóa original rows khỏi audit.

### 8.2. Cancellation không là return

Commercial credit/cancellation không tự là physical receipt. Returns cần delivery/receipt/stock category evidence riêng.

Main value credit không inventory movement. CANCEL229 không GI reversal. Nếu hàng thực nhận lại, bổ sung logistics facts thay vì suy từ amount.

### 8.3. Debit memo

Approved debit tăng entitlement/revenue/tax theo process. Giữ source/reason/signs/accounts.

API có thể show positive magnitude cùng document category; không map signs chỉ từ printed amount. Dùng documented sign transformation và references.

### 8.4. RETURN229

Clone customer trả1 EA cần facts về credited price/discount/freight/tax, return valuation/category và policy. Không assume credit 500.000+50.000 vì original invoice có discount/charge allocation.

Quantity return và credit amount có thể khác timing/semantics. Read both chains; không auto-call defect trước approved agreement.

### 8.5. Cancellation sau payment

Invoice canceled không làm bank receipt biến mất. Customer credit có thể cần reallocation/refund/clearing correction theo FI.

Không hủy payment/reset clearing mặc định. Giữ full original/cancellation/payment/clearing/refund refs và final entitlement.

### 8.6. Negative postings

Actual reversals có thể opposite debit-credit hoặc negative posting theo configuration/country. So economic signed effect và source reference, không absolute turnovers.

Main dùng business-direction representation; extract transformation phải documented.

## 9. Billed revenue và recognized revenue

### 9.1. Main immediate posting

Main invoice net revenue 4.700.000, sau credit 4.500.000. COGS 3.000.000 không được trừ để báo revenue 1.500.000.

Gross margin simplified sau credit là1.500.000, với label riêng và không service/other costs. Không trộn revenue/margin/AR.

### 9.2. Deferred/event-based/RAR

Các processes đó có contract/performance/events và additional postings. Invoice journal không luôn là final recognized revenue.

SAP mô tả event-based recognition có recognition/adjustment postings tích hợp G/L theo events. Scope này cần bridge riêng. [Event-Based Revenue Recognition — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f63dd39a28bb4b90adbf9e608aff58ea/7fd9ad1108b94403a2871cf348d4b891.html).

Không lấy billing net hoặc AR thay recognized revenue khi chưa chốt model.

### 9.3. DEFER229 illustration

Clone no-tax invoice 1.200.000 cho service12 periods; approved simplified design ban đầu deferred và recognize100.000 mỗi period.

Sau1 period:AR invoice 1.200.000, recognized100.000, remaining deferred1.100.000. Đây là số học minh họa, không rule/configuration universal.

Không gọi1.100.000 là missing billing journal. Cần revenue-event/schedule/account evidence của solution thực.

### 9.4. Revenue population

Period G/L revenue có manual adjustments/accruals/other billing types ngoài selected invoices. Bridge cần source transaction/references và business account set.

Không đòi whole-period revenue bằng selected billing net khi populations khác. Nêu other transactions/recognition adjustments/exclusions/cutoff.

### 9.5. Analytical measures

Operational Billed Revenue measure có thể theo allocation/financial-operations definition. Khi task là exact posted revenue/tax, mở journal lines và documented measure.

Dashboard card tên gần giống không thay account-level evidence. Nếu definition không đáp question, sửa report mapping thay posting bù.

## 10. Currency, ledger, dates và cutoff

### 10.1. Currency basis

Main cùng VND. Real scope cần document currency, condition currency, company-code/group currency, exchange-rate type/date/direction và rounding.

Không so billing 5.170.000 VND với local amount khác currency rồi kết luận missing posting. Không dùng current external rate thay historical document rate.

### 10.2. FX229

Clone invoice 100 FCY, invoice local rate 25.000 tạo AR 2.500.000 local; full payment 100 FCY tại rate 25.100 tạo cash 2.510.000 local. Approved settlement có FX gain10.000 theo simplified clone.

AR document currency có thể0 sau clearing, revenue original local không tự đổi thành2.510.000. FX gain là separate account/effect.

Đây là configured-rate fixture, không market exchange-rate recommendation. Actual currency translation/valuation cần supported rules.

### 10.3. Ledger/view

Chọn ledger/accounting principle và entry/G/L view. Một invoice có lines trong multiple ledgers không phải several sales để cộng.

Nếu cần group/legal comparison, reconcile từng view trước. Không SUM ledger0L với another ledger để tạo combined revenue không có business definition.

### 10.4. Dates

Billing date, posting date, service/tax date, tax reporting date, entry timestamp, payment value date, clearing date và baseline due date có meanings khác.

Posting date quyết định FI period theo setup. Some billing apps hỗ trợ deviating posting date, nên billing-period selection và FI-period selection có thể khác hợp lệ; phải đọc actual dates. [Functional Details: Manage Billing Documents — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html?locale=en-US&q=Change+Billing+documents).

Không sửa dates chỉ để totals cùng tháng nếu authorized accounting/tax process khác.

### 10.5. Cutoff R3 và R4

FI report trước credit posting sẽ show AR 3.170.000/revenue 4.700.000/tax 470.000. Report sau R4 show2.950.000/4.500.000/450.000.

Hai totals khác không tự là discrepancy nếu cutoff khác. Ghi timestamps/status và rerun common cutoff trước correction.

### 10.6. Snapshot khác movement ledger

Không cộng R2+R3+R4 balances để tìm total AR. Snapshots là states của cùng population.

Event ledger ghi invoice/payment/credit/difference signs; balance report chọn cutoff. Nếu cần opening→closing, dùng events giữa cutoffs chứ không SUM snapshots.

### 10.7. Historical open items

Current open-item list có thể không tái hiện open position ngày trước nếu không dùng supported key-date view/clearing-date logic. Chốt report capability.

Một invoice cleared sau month-end có thể vẫn phải được tính open tại month-end. Đọc posting/clearing dates và relevant selection; không dùng current cleared status alone cho historical AR.

## 11. Phương pháp đối chiếu ba chiều

### 11.1. Từ billing tới FI

Cho mỗi relevant billing document:

1. Xác định type, category, source và FI relevance.
2. Đọc net/tax/gross, currency, dates và pricing data.
3. Tra posting state và accounting links.
4. Nếu posted, đọc exact customer/revenue/tax lines.
5. Nếu chưa posted, giữ pending difference có cause/owner.
6. Nếu canceled/credit, nối original references và signs.
7. Ghi row-level match/deviation và evidence.

Không bỏ unposted documents khỏi population chỉ để billing=FI. Tách commercial amount chưa posted để giải thích completeness.

### 11.2. Từ FI ngược về billing

Cho customer/revenue/tax entries trong selected scope, xác định source transaction/reference, billing source, company/year/item, correction/payment category và special route.

Reverse check tìm extra/manual postings hoặc orphan links ngoài billing selection. Không gán journal cùng amount cho invoice để đủ match khi technical/business reference chưa chứng minh.

### 11.3. Customer roll-forward

Opening0 của main:

| Event | Customer debit | Customer credit | Net balance |
|---|---:|---:|---:|
| Invoice |5.170.000 |0 |5.170.000 |
| Partial payment |0 |2.000.000 |3.170.000 |
| Value credit |0 |220.000 |2.950.000 |
| Final payment |0 |2.950.000 |0 |

Nếu có other customer transactions, thêm rows. Whole customer balance không được gán vào main invoice khi customer có invoices khác.

### 11.4. Revenue/tax roll-forward

| Event | Net revenue effect | Tax payable effect |
|---|---:|---:|
| Invoice |+4.700.000 |+470.000 |
| Partial payment |0 |0 |
| Value credit |−200.000 |−20.000 |
| Final payment |0 |0 |
| Closing net |4.500.000 |450.000 |

AR 0 ở R5 không nghĩa revenue 0. Thu đủ tiền đóng receivable, không hủy sale.

### 11.5. Final gross bridge

Net commercial value 4.500.000+tax 450.000=net billed gross entitlement 4.950.000. Total payments4.950.000, closing AR 0.

Original invoice 5.170.000 vẫn có trong history; credit 220.000 giải thích difference. Không sửa original amount để final cash khớp.

### 11.6. Revenue account set

Goods revenue credits5.000.000+freight credits200.000−original discount debits500.000−rebate debits200.000=net 4.500.000.

Không gọi deductions700.000 là AR payments. Không trừ credit gross 220.000 lần nữa khỏi net revenue vì tax 20.000 thuộc separate tax bridge.

Nếu accounts netted/split khác, map full economic effects theo approved setup; không force line count giống main.

## 12. Thiết kế report và tránh nhân số

### 12.1. Grain của mỗi ledger

| Ledger | Grain cần chốt | Measure |
|---|---|---|
| Billing |Document/item |Quantity/UoM, net/tax/gross contribution |
| Pricing |Document/item/condition step-counter |Rate/base/value/status |
| Journal |Company/year/document/line/ledger-view |Debit-credit/account/currency |
| Customer |Company/customer/document/year/item |AR/open-cleared/reference |
| Payment |Payment document/item/bank context |Cash/allocated amount |
| Clearing |Clearing group/item relationship |State/allocation |
| Tax |Document/tax group/code/country/view |Base/amount |
| Mapping |Source→target relationship |References/contribution |

Có thể dùng linked extracts. Không bắt buộc một bảng phẳng có mọi child row.

### 12.2. Header amount bị lặp

Gross 5.170.000 join với5 journal lines thành5 rows; SUM(header gross)=25.850.000 là aggregation sai, không tự là duplicate invoice.

Thêm conditions/partners/tax details có thể nhân tiếp. Aggregate measure tại đúng grain và dùng unique keys, không SUM repeated parent values.

### 12.3. DISTINCT amount không chữa mọi case

Hai invoices legitimate cùng gross 5.170.000 không được gộp thành một vì amount bằng nhau.

Dùng document keys/relationship model hoặc aggregate từng side trước join. Chọn method theo business grain, không theo số hiện tại trông khớp.

### 12.4. Subledger và reconciliation G/L

Cùng receivable được thể hiện hai views; không cộng thành10.340.000 tại R2.

Khi kiểm equality, so hai bên cùng scope. Alternative reconciliation/special G/L/migration/integration cần population riêng; không post trực tiếp reconciliation account để bù report.

### 12.5. Clearing/residual không là sales mới

Original invoice+residual không được cộng gross như hai sales. Payment/clearing rows không tạo invoice quantity mới.

Biết item cleared date, replacement residual reference và key-date selection. Current open-list không thay lịch sử balance tại prior cutoff.

### 12.6. Purpose của report

- Audit activity:giữ original/correction events riêng.
- Current receivable:customer/open-item position tại cutoff.
- Net billed entitlement:invoice/debit−credit/cancellation theo signs.
- Revenue:account set và recognition model.
- Tax:code/date/reporting population.

Một report có thể chứa nhiều measures nhưng phải label rõ. Không gọi mọi cột amount là revenue.

### 12.7. Logic tổng hợp

Classify mỗi billing event, resolve original references, apply documented signs, giữ currency/posting state, aggregate commercial measures ở intended grain.

Classify FI events thành customer/revenue/deduction/tax/payment/difference. Compare company/currency/ledger/cutoff. Dựng AR roll-forward riêng với revenue/tax roll-forward.

Đây là business logic, không table recipe cho mọi deployment. Dùng released data sources/APIs và field meanings đã xác minh.

### 12.8. Tolerance

Tolerance cần currency/measure/reason. Không cho qua wrong payer/account/tax code vì amount difference nhỏ.

Main nguyên VND không rounding ambiguity. Multi-item/multi-currency cần supported rounding evidence; không manual adjustment tùy ý.

## 13. Triage sai lệch

### 13.1. Billing có, FI chưa có

Kiểm relevance, auto/manual release, posting hold, determination/pricing/tax/period/authorization và target existence.

Nếu no target verified, ghi known pending amount với cause. Sửa origin/release existing billing; không tạo invoice hoặc journal song song.

### 13.2. FI có, billing chưa match

Kiểm source transaction/company/year/reference, grouped/IDoc/external route, cancellation/manual posting, filters và role.

Không match by amount alone. Orphan mapping cần evidence/owner, không guess từ text.

### 13.3. AR lớn hơn billing gross

Có thể do opening/other invoices, duplicate postings, wrong population, credits/payments chưa include, repeated header rows, FX/residual/difference hoặc cutoff.

Không giảmAR bằng manual credit trước khi biết event tạo difference.

### 13.4. AR nhỏ hơn billing gross

Có thể đúng sau payment/credit hoặc do missing posting/filter/currency/customer mapping. R3 difference2.000.000 là payment; R4 thêm220.000 credit.

Không hủy invoice để AR bằng original gross. Reconcile signed chain trước correction.

### 13.5. Revenue khác invoice net

Kiểm account set/deductions/charges/corrections, dates/currency, manual/recognition postings và analytics definition.

Goods account5.000.000 khác net 4.700.000 nhưng full set main đúng. Không reverse correct journal vì selection thiếu accounts.

### 13.6. Tax khác expected

Kiểm code/base/rate/date/rounding/country/account và credits/cancellations. Không tính tax từ remaining AR.

Nếu FI tax đúng mà tax report excluded, inspect reporting-date/rule/selection. Không đổi approved rate để bù filter problem.

### 13.7. Payment/clearing mismatch

Tra partial/residual/on-account, reason codes, allocated amount, bank/payment refs và key date.

No original open invoice chưa proof paid full nếu residual mới còn. Customer net 0 chưa proof bank-statement reconciliation xong.

### 13.8. Totals đúng, semantics sai

Wrong payer/G/L/tax code/profit assignment vẫn fail. Errors có thể bù nhau.

Handoff semantic mismatch và correction theo status, không chỉ debit=credit/gross equality.

### 13.9. Timing hoặc replication

Source FI posted nhưng downstream analytics/replication pending khác missing source journal. Tra times/refs và state từng layer.

Main cùng system, không assumed queue. Architecture khác cần correct owner recovery, không re-release source đã posted để sửa target mapping.

## 14. Runbook BR229

### 14.1. Chuẩn bị R0/R1

1. Chốt scope/currency/ledger/view/cutoff.
2. Đọc SO229/D229A 10 EA, GI 10, stock 10/COGS 3.000.000.
3. Chốt pricing/tax facts.
4. Xác nhận PY229 và opening customer balance 0.
5. Đọc prior billing/payment/credits để không có ngoài fixture.
6. Đọc saved INV229A/exact references theo lab plan.
7. Ghi net 4.700.000/tax 470.000/gross 5.170.000.
8. Ghi actual posting state.

Nếu auto-post ngay, checkpoint R1 chưa FI có thể NOT RUN; vẫn reconcile actual R2. Không giả missing-journal result.

### 14.2. R2:invoice FI

1. Post/release existing invoice khi authorized.
2. Đọc company/year/document links.
3. Kiểm PY229 debit 5.170.000.
4. Map revenue 5.000.000/freight 200.000/deduction 500.000/tax 470.000.
5. So signed totals/accounts/assignments.
6. Kiểm tax code/base/date.
7. Đọc customer items/no payment.
8. Confirm billing 10/GI 10/stock 10.
9. Lưu population/evidence.

Nếu netted hoặc split lines, document transformation/map full effects; line count khác không tự fail.

### 14.3. R3:partial payment

Xác minh payment 2.000.000/reference, post đúng method, đọc payment/customer credit và invoice/payment open states.

Net customer 3.170.000; revenue/tax unchanged, original invoice 5.170.000. Ghi cutoff/no differences.

Nếu actual dùng residual, chuyển clone với expected states riêng, không pass partial chỉ vì balance giống.

### 14.4. R4:value credit

Xác nhận approved rebate không return; tạo/post đúng credit process/reference. Read net 200.000/tax 20.000/gross 220.000 và accounting effects.

Reconcile AR 2.950.000/revenue 4.500.000/tax 450.000; GI 10/stock 10 giữ. Ghi clearing state của credit riêng.

Tax treatment khác expected cần owner xác nhận trước correction, không edit amount tay cho khớp.

### 14.5. R5:final settlement

Xác minh payment 2.950.000/no differences. Post/apply/clear relevant items. Đọc all items/clearing refs và AR 0.

Cash total4.950.000=net billed entitlement 4.950.000. Revenue 4.500.000/tax 450.000/stock 10/COGS 3.000.000 unchanged.

Ghi bank-reconciliation scope limit; payment posted không tự nghĩa bank statement matched.

### 14.6. Dừng giữa chuỗi

| State | Evidence/next action |
|---|---|
| Billing saved chưa FI |Target/log; sửa/release original |
| Payment chưa allocated |Account vs invoice view; FI allocation |
| Wrong payment method |Item states; chốt partial/residual expected |
| Credit saved chưa FI |Keep commercial/accounting distinction; release original credit |
| Credit tax error |Code/base/date/log; tax/FI owner |
| Final payment short |Actual cash/difference; authorized treatment |
| Output error |FI result riêng; output owner |
| Replication pending |Source/target/correlation/cutoff; correct layer |

Không restart bằng invoice mới khi target đã có.

## 15. Evidence và handoff

### 15.1. Evidence index

| Mã | Nội dung |
|---|---|
| E-SCOPE |Product/release/company/currency/ledger/view/cutoff |
| E-SOURCE |Order/delivery/GI/quantities/UoM/stock boundary |
| E-BILL |ID/type/item/conditions/net/tax/gross/status |
| E-MAP |Source↔journal keys/reference origins |
| E-JOURNAL |Customer/revenue/deduction/charge/tax lines |
| E-AR |All/open/cleared items/method/key date |
| E-PAY |Amounts/payment/bank-clearing/allocation refs |
| E-CREDIT |Credit/debit/cancellation/sign/reference |
| E-TAX |Code/base/rate/account/reporting dates |
| E-REVENUE |Account set/recognition scope/adjustments |
| E-REPORT |Filters/population/grain/sign/rounding |
| E-RESULT |Expected/actual/deviation/owner/result |
| E-OUTPUT |Version/recipient/external state nếu scope |

Screenshots cần keys/context; exports cần filters/definitions. Dùng lab data, không credentials/production customer details ngoài scope chia sẻ.

### 15.2. Execution record

Ghi case/environment/release; company/payer/currency/ledger/view/cutoff; source/billing/journal keys; credit/payment/clearing refs; amounts; outstanding item method; dates; mapping; expected/actual bridges; exclusions; evidence; result; cause confirmed/hypothesis; next owner.

Một record ngắn vẫn phải có facts quyết định kết luận. Test AR sau payment cần item/reference evidence, không chỉ invoice gross.

### 15.3. Defect mẫu:revenue scope

Title:report chỉ lấy gross-sales account, bỏ freight/deductions.

Expected R2 net 4.700.000 từ5.000.000+200.000−500.000. Actual report5.000.000; journal full chain đúng.

Evidence gồm invoice pricing/account mapping/journal/report filters. Impact overstated300.000. Owner reporting sửa population; không journal adjustment khi postings đúng.

### 15.4. Defect mẫu:credit chưa FI

Credit220.000 saved/reference đúng nhưng posting error và no target verified. Expected sau success:customer credit 220.000/deduction 200.000/tax debit 20.000.

Current AR/revenue/tax vẫn pre-credit. Fix cause/release existing credit, không create duplicate hoặc report như effect đã posted.

### 15.5. Results

PASS có actual/evidence đạt expected; FAIL discrepancy confirmed; BLOCKED thiếu prerequisite/capability/role/data; NOT RUN chưa thực hiện/out of scope; UNKNOWN chưa xác minh state, không nghĩa no posting.

Main pass không thay multicurrency/revenue-recognition/tax-reporting branches chưa chạy.

## 16. Ma trận kiểm chứng đề xuất

Bảng là thiết kế cho lab, không phải tenant execution log. Chỉ điền PASS sau khi có actual/evidence.

| ID | Tình huống | Expected trọng tâm |
|---|---|---|
| T01 |Preflight BR229 |Quantity 10, commercial rules, opening balance 0 và scope đúng |
| T02 |R0 logistics |GI 10/stock 10/COGS 3.000.000, chưa invoice effect |
| T03 |R1 saved chưa FI |Billing gross có, không assume journal posted |
| T04 |R2 invoice posting |Customer5.170.000, net revenue 4.700.000, tax 470.000 |
| T05 |Revenue account set |Goods+freight−discount, không only goods 5.000.000 |
| T06 |Tax vs revenue |Tax 470.000 không cộng vào net revenue |
| T07 |Payer/customer |PY229 và expected FI mapping đúng |
| T08 |Source→FI references |Company/year/document/item/context traceable |
| T09 |Reverse FI→billing |Extra/manual/orphan postings được phát hiện |
| T10 |Entry/G/L view |Không double receivable qua views/splitting |
| T11 |Subledger↔reconciliation |So cùng scope, không SUM hai bên |
| T12 |PENDING229 |Known unposted amount có log/target check, không manual bù |
| T13 |Pro forma/non-FI |Không xếp như missing regular AR/revenue |
| T14 |R3 partial payment |Customer net 3.170.000; original/payment item states đúng |
| T15 |RESIDUAL229 |Balance 3.170.000 với new residual; original cleared không paid-full proof |
| T16 |On-account payment |Không tự allocate vào từng invoice thiếu reference |
| T17 |R4 value credit |AR 2.950.000/revenue 4.500.000/tax 450.000 |
| T18 |Credit no return |GI 10/stock 10 giữ, không invent quantity return |
| T19 |Credit saved chưa FI |Commercial/accounting effects tách rõ |
| T20 |R5 final settlement |Cash 4.950.000/AR 0/relevant items cleared |
| T21 |Clearing khác revenue |Không post sales/tax lại trong main |
| T22 |Write-off reason branch |Chỉ thêm differences theo authority/rule, main không write-off |
| T23 |CASH229 |Cash 980.000+discount 20.000=AR 1.000.000 no-tax clone |
| T24 |Refund/overpayment |Credit balance không tự missing revenue |
| T25 |Tax roll-forward |470.000−20.000=450.000; payments không giảm tax main |
| T26 |Tax code/base/date |Amount match chưa đủ nếu classification/reporting sai |
| T27 |Multiple rates |Group theo code/base/rate/rounding, không average rate |
| T28 |Tax report period |Selection theo dates/rules đúng, không assume billing month |
| T29 |CANCEL229 |Net commercial/FI effects0, GI vẫn nếu chưa reverse |
| T30 |Debit/cancel signs |Document category/reference và economic signs đúng |
| T31 |RETURN229 |Physical return và credit treatment có facts riêng |
| T32 |DEFER229 |Invoice AR khác recognized revenue, không missing-journal assumption |
| T33 |FX229 |AR cleared và FX gain riêng, không reprice sales revenue |
| T34 |Ledger selection |Không SUM multiple ledgers thành thêm sales |
| T35 |Historical open items |Key-date/clearing date đúng, không current state alone |
| T36 |Header/journal join |Gross không nhân theo FI lines |
| T37 |Conditions/partners join |Không Cartesian SUM hoặc DISTINCT amount mù |
| T38 |Snapshot/cutoff |Không SUM balances R2/R3/R4 hoặc so khác cutoff |
| T39 |Wrong account balance 0 |Fail semantics dù totals balance |
| T40 |Output/eDocument |Source/FI/recipient/status có evidence riêng |
| T41 |Final report bridge |Population/signs/currency/ledger/owner/exclusions đầy đủ |
| T42 |Timeout/replication |Tra target/layer trước retry/posting mới |

### 16.1. Negative tests có expected đúng

T12 không yêu cầu một error message string chung cho mọi release. Expected là no target verified, known cause/log và recovery existing document đúng.

T15 không đòi một open item count universal nếu configuration tạo additional lines; phải xác nhận method và actual business references. T29 không coi mọi cancellation luôn tự FI-posted ngay; đọc actual state.

T40 không đánh eDocument PASS chỉ vì invoice posted. Output branch ngoài capability hoặc quyền là NOT RUN/BLOCKED rõ ràng.

### 16.2. Quản lý fixture và clones

Không cộng CASH229/FX229/DEFER229 hoặc CANCEL229 vào main balances. Chúng dùng assumptions/processes khác để học một distinction.

Tests chỉ đọc có thể dùng chung checkpoint nếu không đổi state. Tests payment/credit/cancel/reprice/release cần fixture management và supported cleanup; không sửa technical status để reset.

## 17. Bài tập tự làm

Giải trước khi xem phần tự đối chiếu. Dùng main no-FX/no-discount/no-write-off assumptions, trừ clone được nêu.

### A. Invoice gross khác revenue

BR229 có10 EA×500.000, trade discount 10%, freight 200.000 taxable, tax 10% net.

Tính base, trade discount, net, tax, gross. Có được báo revenue 5.170.000 không? Tại sao customer debit khác revenue net?

### B. Journal nhiều accounts

Invoice journal có customer debit 5.170.000, deduction debit 500.000, goods revenue credit 5.000.000, freight credit 200.000 và tax credit 470.000.

Tính debit total, credit total và net revenue. Nếu report chỉ lấy goods-revenue account5.000.000, difference với net invoice là bao nhiêu và root-cause direction đầu tiên là gì?

### C. Saved invoice chưa FI

Ở R1 invoice saved 5.170.000 nhưng target journal absence đã verified, GI 10 đã posted.

Tính invoice FI effect tại cutoff, stock và COGS. Có nên post manual AR 5.170.000 rồi để invoice release sau không? Source có tự chưa billed chỉ vì chưa FI không?

### D. Partial payment

R2 invoice đã FI; PAY229A 2.000.000 posted bằng partial-payment method, không credit khác.

Tính original invoice amount, net customer balance, revenue và tax tại R3. Original invoice line có bắt buộc giảm amount hiển thị còn3.170.000 không?

### E. Residual item

Clone RESIDUAL229 có cùng invoice 5.170.000/payment 2.000.000 nhưng dùng residual method, không credit.

Tính remaining balance. Original invoice đã cleared có chứng minh khách trả đủ5.170.000 không? Cần tìm object/reference nào tiếp?

### F. Value credit

Nối main R3, approved value credit net 200.000/tax 20.000/gross 220.000 đã FI, không physical return.

Tính net billed entitlement gross, AR, net revenue, net tax, stock và GI quantity tại R4. Có được suy credit 200.000 tương đương return0,4 EA không?

### G. Final settlement

Nối main R4, payment 2.950.000 posted và relevant items cleared không differences.

Tính AR, total payments, original invoice gross, net billed entitlement, net revenue và tax. AR 0 có nghĩa revenue 0 không?

### H. Tax từ số dư nợ?

Người dùng tính tax 10%×remaining AR 2.950.000=295.000 ở R4 và cho rằng tax 450.000 trong FI sai.

Giải thích chỗ nhầm và dựng tax base/tax roll-forward đúng của main. Khi nào cần một model tax khác thay vì main?

### I. Cancellation

CANCEL229 độc lập:invoice 5.170.000 đã FI, không payments/credits, full cancellation posted offset thành công; chưa GI reversal.

Tính net invoice AR/revenue/tax effects và stock/COGS. Có thể xóa original invoice khỏi audit history hoặc nhận hàng trở lại chỉ dựa cancellation không?

### J. Grain nhân số

Invoice header gross 5.170.000 join với5 journal lines; report SUM gross trên tất cả5 rows.

Report sai ra bao nhiêu? Nếu hai invoices legitimate cùng gross 5.170.000, SUM(DISTINCT gross) có sửa đúng không? Nêu method dựa keys/grain.

### K. Subledger và G/L

R2 customer subledger balance 5.170.000 và corresponding reconciliation G/L balance 5.170.000 cùng scope.

Có được cộng thành receivable10.340.000 không? Nếu hai views khác nhau, nêu scope checks trước khi posting correction.

### L. FX và deferred revenue

Hai clones độc lập:

1. FX229 invoice 100 FCY local2.500.000, payment 100 FCY local2.510.000, approved FX gain10.000. Sau full clearing, AR document currency còn bao nhiêu? Revenue original có tự tăng10.000 không?
2. DEFER229 no-tax invoice 1.200.000, approved recognition100.000 sau1 period, deferred còn1.100.000. Có gọi difference1.100.000 là missing invoice accounting không?

### M. Cutoff

Report A lấy R3 trước credit, report B lấy R4 sau credit; same currency/accounts.

Tính differences AR/revenue/tax có thể giải thích do timing. Có nên journal adjustment để hai reports cùng total ngay không?

### N. Open-item query

Ở residual clone, original invoice không còn trong current open-items list nhưng residual3.170.000 có reference. Một dashboard chỉ filter original invoice ID báo outstanding0.

Kết luận dashboard đúng cho remaining obligation không? Cần traversal/key-date/method logic nào?

### O. Wrong accounts, same totals

Journal balance 0 và amounts khớp main nhưng customer account sai PY229 hoặc tax code/reporting context sai.

Có đủ PASS không? Nêu evidence và correction dependencies trước mutation.

### P. Credit chưa posted

Credit220.000 saved/reference đúng nhưng FI transfer lỗi. Invoice/payment effects giống R3; dashboard commercial credit đã hiển thị.

Tính accounting AR/revenue/tax tại cutoff. Có được báo R4 accounting values chỉ vì credit saved không? Next action ưu tiên là gì?

## 18. Tự đối chiếu

| Bài | Kết quả và lập luận chính |
|---|---|
| A |Base 5.000.000; discount 500.000; net 4.700.000; tax 470.000; gross 5.170.000. Revenue main net 4.700.000, tax là liability riêng nên customer debit gồm phần đó. |
| B |Debit=credit 5.670.000; net revenue 4.700.000. Only-goods report cao hơn net 300.000; kiểm account set/freight/deductions trước gọi posting defect. |
| C |Invoice FI effect0 tại verified cutoff; stock 10/COGS 3.000.000 từ GI. Không manual journal song song; existing saved billing có thể đã giữ source billed, phải sửa/release đúng document. |
| D |Original5.170.000; customer net 3.170.000; revenue 4.700.000/tax 470.000. Partial method có thể giữ original full debit và payment credit open riêng; không phải rewrite invoice amount. |
| E |Remaining3.170.000. Original cleared chưa paid-full proof; tìm new residual item/reference và actual terms/state. |
| F |Net billed gross 4.950.000; AR 2.950.000; revenue 4.500.000; tax 450.000; stock 10/GI 10. Credit là value-only, không return0,4 EA. |
| G |AR 0; payments4.950.000; original gross 5.170.000; net entitlement 4.950.000; revenue 4.500.000/tax 450.000. Settlement không hủy sale. |
| H |Remaining AR gồm settlement, không là tax base. Invoice base 4.700.000−credit base 200.000=4.500.000; tax 470.000−20.000=450.000. Cash-basis/deferred/country-specific process cần model riêng. |
| I |Net invoice/customer/revenue/tax effects0; stock 10/COGS 3.000.000 vẫn nếu chưa logistics reversal. Giữ history; cancellation không tự physical receipt. |
| J |25.850.000 sai. DISTINCT amount bỏ mất legitimate invoices cùng value. Aggregate đúng document/item keys hoặc side-specific grain trước join. |
| K |Không; cùng asset thể hiện hai views. Kiểm company/currency/ledger/cutoff/population/special G/L/alternative accounts/mapping trước correction. |
| L |FX:AR 0 FCY sau clearing; gain10.000 riêng, không tăng original sales revenue tự động. DEFER:difference thuộc approved recognition schedule, chưa là missing invoice FI. |
| M |R4 thấp hơn R3:AR 220.000, revenue 200.000, tax 20.000. Align cutoff/known credit event; không posting bù timing. |
| N |Không đủ. Dashboard cần follow residual chain/references, method và key-date states; original ID open0 không là obligation0. |
| O |Không PASS. Correct customer/accounts/tax context là acceptance; mutation theo posted/cleared/output/tax dependencies với full refs/evidence. |
| P |Accounting vẫn AR 3.170.000/revenue 4.700.000/tax 470.000 đến khi credit FI successful. Fix/release existing credit và target readback, không duplicate create. |

### 18.1. Hai roll-forwards đầy đủ

Customer:

- Opening0.
- Invoice+5.170.000.
- Partial payment−2.000.000→3.170.000.
- Credit−220.000→2.950.000.
- Final payment−2.950.000→0.

Revenue/tax:

- Invoice net 4.700.000/tax 470.000.
- Payments không đổi hai measures trong main.
- Credit giảm net 200.000/tax 20.000.
- Final net revenue 4.500.000/tax 450.000.

Cash posted4.950.000 bằng final gross entitlement, không bằng original invoice 5.170.000 vì rebate220.000. Không có unexplained difference khi references/effects đúng.

### 18.2. Lời giải chức năng cho bài D

“Khách đã trả2.000.000, customer net còn3.170.000. Original invoice vẫn5.170.000; phương pháp partial payment có thể giữ invoice và payment open riêng, nên phải đọc signed item chain thay vì chỉ invoice amount.”

Câu này không gọi invoice original cleared nếu actual chưa cleared. Nó cũng không đổi revenue theo cash.

### 18.3. Lời giải chức năng cho bài F

“Credit220.000 điều chỉnh entitlement và tax theo approved value rebate. Nó không có logistics receipt, nên GI 10 và stock 10 vẫn giữ. Muốn báo return quantity cần returns evidence riêng.”

Không lấy amount/unit price để invent quantity. Commercial credit và physical return không luôn một-to-one.

### 18.4. Lời giải chức năng cho bài P

“Credit đã có ở billing nhưng chưa có effect trong FI tại cutoff, nên accounting reconciliation vẫn ở R3. Cần sửa lỗi và post existing credit, đồng thời giữ commercial versus posted measures riêng.”

Một dashboard chọn saved commercial documents có thể đúng theo definition của nó; sai là dùng nó như posted FI measure mà không nêu pending bridge.

## 19. Các nhánh cần kế hoạch riêng

### 19.1. Multiple billing sources và collective invoice

Một invoice có thể gộp nhiều orders/deliveries. Customer line gross thường ở header-level obligation, không phân full gross cho từng order.

Nếu cần allocation, dùng billing item contributions/copy/pricing/tax allocation rules. Không join customer line tới mỗi source order rồi SUM repeated full debit.

### 19.2. Installment terms

Một invoice có thể thành nhiều AR items/due dates. Tổng customer effect vẫn cần bridge gross theo scope, nhưng item count và due schedule khác main.

Reconcile từng installment/reference/clearing, không yêu cầu one customer item per invoice universal.

### 19.3. Alternative payer/head-office branch

Billing payer và FI customer mapping có thể có supported organizational rules. Chốt expected mapping trước.

Tên/ID khác không tự fail nếu mapping hợp lệ, cũng không tự pass chỉ vì cùng group company. Evidence cần exact master/config/document origins.

### 19.4. Special G/L/down payments

Down payments có alternative reconciliation accounts và settlement effects. Không subtract toàn bộ special-G/L balance khỏi regular invoice AR nếu chưa có clearing/settlement relation.

Dựng separate opening/movements/settlement bridge và presentation requirement. Main không down payment.

### 19.5. Withholding, deductions và disputes

Customer deduction có thể là dispute, withholding hoặc payment difference, không tự là SD credit memo.

Tax/base/timing/accounts và legal treatment cần owner xác nhận. Main không các effects này, nên remaining2.950.000 không tự đóng bằng deduction tolerance.

### 19.6. Chargebacks, write-offs và bad debt

Write-off/impairment có account/approval/period riêng. Nó làm AR carrying amount/reporting khác invoices nhưng không tự reverse billing revenue/tax.

Chốt gross obligation, allowance/write-off effect và net carrying value theo accounting scope. Không gọi mọi reductionAR là payment received.

### 19.7. Tax settlement và tax return

Tax account closing balance có remittances/settlements khác invoice tax events. Tax-return amounts có report dates/rules/exclusions riêng.

Nối tax line population→report→settlement. Không expect whole tax G/L cuối kỳ bằng sum selected invoice taxes nếu đã remitted hoặc có other transactions.

### 19.8. External billing và Central Finance

Source billing→source FI và source FI→target replication là stages khác. Missing target analytics không tự missing source posting.

Giữ source/target IDs/correlation/mapping errors/cutoffs. Reprocess correct layer; không create invoice hoặc source journal mới để target có dữ liệu.

### 19.9. Margin/cost reporting

Main GI cost 3.000.000 giữ qua payment/value credit. Net revenue sau credit 4.500.000 cho simplified gross margin1.500.000.

Freight cost/service cost/returns/valuation adjustments ngoài scope có thể đổi margin. Revenue reconciliation không tự complete margin analysis; cần cost population riêng.

### 19.10. Cross-period correction

Invoice tháng3, credit tháng4 tạo period revenue/tax differences hợp lệ theo dates/rules. Whole-chain net khác each-period movement view.

Giữ posting/tax-reporting dates, fiscal year/period và business baseline. Không backdate hoặc shift report rows để tất cả vào kỳ gốc mà không approved policy.

### 19.11. Mass reconciliation

Với nhiều invoices, define population/currency/ledger/cutoff và row-level mapping trước totals. Tách matched, pending, orphan, semantic mismatch và known timing differences.

Không coi unmatched count0 là đủ nếu joins many-to-many hoặc wrong accounts vẫn match amount. Sample evidence cần phản ánh material branches; all exceptions có owner/action.

## 20. Triage và handoff cuối

### 20.1. Triệu chứng và hướng kiểm

| Triệu chứng | Kiểm trước | Hướng tiếp |
|---|---|---|
| Gross cao hơn revenue |Tax/deductions/charges |Bridge commercial và account set |
| AR thấp hơn original invoice |Payments/credits/clearing |Customer roll-forward |
| Invoice không open |Residual/clearing/key date |Follow referenced remaining items |
| Payment có nhưng invoice còn open |Partial/on-account method |Read signed customer chain |
| Credit amount thấy nhưng FI chưa giảm |Posting state/target |Fix/release existing credit |
| Revenue report5.000.000 thay4.700.000 |Account population |Include freight/deductions đúng measure |
| Tax báo theo remaining AR |Tax model/base |Invoice-credit tax roll-forward |
| Whole tax G/L không bằng invoice tax |Other population/settlements |Opening/movement/closing scope |
| Header gross bị nhân |One-to-many joins |Correct grain/keys |
| Same amount nhưng customer sai |Partner/account mapping |Semantic correction theo status |
| FI balance 0 nhưng wrong G/L |Account keys/determination |Owner plan, không auto-pass |
| Source FI có/target thiếu |Replication refs/timing |Correct integration layer |
| Net billing khác recognized revenue |Recognition model/events |Separate revenue bridge |
| Report khác nhau theo thời điểm |Cutoff/credit/payment events |Align before mutation |

### 20.2. Câu hỏi trước correction

Expected đến từ agreement/accounting/tax/report definition nào? Actual thuộc billing, journal, customer item hay output? Cùng currency/ledger/cutoff chưa?

Document chain đầy đủ credits/cancellations/payments chưa? Target posting tồn tại không? Proposed action sửa origin hay chỉ che display? Readback nào chứng minh final đúng?

Nếu chưa biết exact event tạo difference, chưa đủ cơ sở manual journal. Nếu accounts đúng và report grain sai, correction thuộc report.

### 20.3. Handoff có thể hành động

Ghi business question và impact; scope/currency/ledger/cutoff; exact billing/FI/customer/credit/payment refs; expected/actual bridge; known timing/pending/exclusions; confirmed cause hay hypothesis; owner/action; final readback required.

Ví dụ issue R4:“Commercial credit 220.000 saved nhưng FI pending; customer balance 3.170.000 hiện đúng với posted population. Cần fix transfer của exact credit, expected customer reduction220.000/tax 20.000/revenue 200.000 sau success.”

Câu này rõ state và next step, không kết luận accounting sai vì dashboard commercial đã subtract credit.

### 20.4. Permission/read-access blocker

Nếu không có quyền xem FI target/customer clearing hoặc tax data, vẫn hoàn thành source mapping/expected bridge có thể đọc, rồi ghi giới hạn chính xác.

Không gọi missing-data view là no posting. Không dùng alternate API/admin route để vượt scope. Owner có quyền cung cấp target evidence hoặc thực hiện authorized action.

## 21. Acceptance và kết quả cần bàn giao

### 21.1. Main BR229 đạt khi

- Source order/delivery/GI 10 và invoice references đúng.
- Billing base/discount/freight/net/tax/gross đúng fixture.
- FI invoice customer/revenue/deduction/charge/tax mapping được readback.
- PayerPY229/company/currency/ledger/cutoff đúng.
- R3 partial-payment states và net 3.170.000 được giải thích.
- R4 value credit net 200.000/tax 20.000/gross 220.000 posted, no invented return.
- R4 AR 2.950.000/revenue 4.500.000/tax 450.000 traceable.
- R5 payments4.950.000/AR 0/relevant items cleared, no differences ngoài main.
- GI 10/stock 10/COGS 3.000.000 không bị đổi bởi settlement/value credit.
- Không double count customer↔G/L views, child rows, snapshots hoặc corrections.
- Pending/unknown/not-run branches có owner và evidence giới hạn.

Status Complete, balance 0 hoặc total match riêng lẻ chưa đủ. Correct accounts/partners/tax semantics là acceptance cần thiết.

### 21.2. Deliverable chức năng

Bàn giao:

1. Scope/definitions/cutoff và relevant product/release.
2. Source→billing→journal→customer/credit/payment/clearing map.
3. Billing net/tax/gross bridge.
4. Revenue/tax account roll-forward.
5. Customer AR roll-forward và item-method states.
6. Currency/ledger/date/report transformations.
7. Expected/actual deviations, confirmed causes và pending items.
8. Tests/results/evidence/owners/next actions.
9. Output/payment-bank/revenue-recognition scope limits.

Một người khác cần tái dựng được mỗi event và totals mà không đọc lại toàn bộ thao tác của executor.

### 21.3. Năng lực cần giữ

Đối chiếu bắt đầu bằng định nghĩa measure và population, rồi mới so amounts. Billing, AR, revenue và tax liên kết qua cùng business chain nhưng mỗi phần có state, sign, date và grain riêng.

Khi biết invoice gốc, corrections, cash và remaining obligations đang được đại diện ở đâu, người học có thể phân biệt discrepancy thật với một phép so sai scope và chọn đúng owner/process để xử lý.

## 22. Nguồn tham khảo

Áp dụng đúng product/deployment/release và country scope:

1. [Journal Entries — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/b050d7531a4d424de10000000a174cb4.html?locale=en-US): journal structure, ledger-specific data và views.
2. [KBA 3334115 — SAP Support](https://userapps.support.sap.com/sap/support/knowledge/en/3334115): billing→FI reference/assignment information.
3. [Manage Customer Line Items: FAQ — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/3b675ddaf93a47f395e64dfbcd2b03b3.html): customer-line perspective và journal revenue navigation.
4. [Posting Billing Documents to Financial Accounting — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b170b6535fe6b74ce10000000a174cb4.html): posting/release và error readback.
5. [Maintaining General Ledger Accounts — SAP Learning](https://learning.sap.com/courses/basics-of-customizing-for-financial-accounting-gl-ap-ar-in-sap-s-4hana/maintaining-general-ledger-g-l-accounts): subledger/reconciliation-account relationship.
6. [Partial Payments Versus Residual Items — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/279bad94d6414e05aab0cacf42eb3803.html?locale=en-US): balance và item-state differences.
7. [Tax Reporting Date — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/052b9c8012254d7c9c98462524b44b5c.html?q=time+dependent+tax): reporting-date rules và country dependencies.
8. [Canceling Billing Documents — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/2a70b6535fe6b74ce10000000a174cb4.html): cancellation/reference/accounting effects.
9. [Event-Based Revenue Recognition — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f63dd39a28bb4b90adbf9e608aff58ea/7fd9ad1108b94403a2871cf348d4b891.html): recognition/adjustment process riêng.
10. [Functional Details: Manage Billing Documents — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html?locale=en-US&q=Change+Billing+documents): billing/accounting dates và document details.

BR229, clones, rates, dates, amounts, tests và expected checkpoints là fixtures minh họa. Khi thực hành, thay aliases bằng actual lab documents và ghi evidence; không coi bảng expected là tenant results hoặc tax treatment chung.
