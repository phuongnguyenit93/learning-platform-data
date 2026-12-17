# Kiểm tra pricing, thuế, điều khoản thanh toán và đối tượng trả tiền

Invoice có tổng tiền đúng vẫn có thể sai payer hoặc ngày đến hạn. Một discount hiển thị trên màn hình có thể không tham gia net value vì inactive/statistical; tax rate đúng vẫn có thể tính trên base sai. Kiểm chứng billing cần đi từ từng điều kiện giá, dữ liệu thuế và partners đến customer line item trong FI, rồi mới kết luận chứng từ đúng.

Bài hướng dẫn công việc đó trong SAP Functional: đối chiếu dữ liệu chủ, order/delivery, billing và bút toán để xác định sai lệch. Mục tiêu không phải ép invoice bằng một con số mong muốn, mà giải thích được **mỗi amount đến từ đâu, ai chịu nghĩa vụ trả và khi nào khoản phải thu đến hạn**.

## 1. Phạm vi và mục tiêu

### 1.1. Kết quả học tập

Người học có thể:

1. Đọc condition rate, pricing unit, base, value, currency và UoM.
2. Phân biệt discounts/surcharges thực với statistical/inactive conditions.
3. Xác minh pricing procedure, condition records và pricing type khi billing.
4. Tách pricing date, tax/service date, billing date, posting date và baseline date.
5. Đối chiếu tax classification, relevant countries, tax code, tax base/rate/amount.
6. Phân biệt sold-to, ship-to, bill-to và payer.
7. Kiểm payment terms từ source đến FI customer line item và due date.
8. Tách trade discount trên invoice khỏi cash discount khi settlement.
9. Lập bridge net/tax/gross/AR và phân loại lỗi SD, tax, FI, output.
10. Ghi evidence và đề xuất correction theo document status.

### 1.2. Mô hình áp dụng

Main dùng SAP S/4HANA Sales Billing và FI Accounts Receivable, regular delivery-related customer invoice, cùng currency, không có withholding tax, installment, external tax engine hoặc revenue-deferral process.

Các nhánh multicurrency, cash discount, external tax, credit/cancellation và split billing là extensions độc lập. Product/deployment/release phải được chốt trước khi dùng field codes, apps hoặc customizing.

Không có PRACTICE_CONTEXT riêng được cung cấp. **BR224** và các clones là fixtures học tập tự chứa; không lấy dữ kiện từ bài khác.

Bài kiểm tra logic và dữ liệu SAP. Tax rates/classifications của fixture không đại diện cho luật thuế của một quốc gia hoặc giao dịch thật. Expected tax thực tế phải do owner xác nhận theo country solution và business facts.

### 1.3. Phiếu scope

~~~text
Product/deployment/release:
Company/sales area/plant:
Billing/reference types và item categories:
Document currency/condition currency/FI currencies:
Quantity/UoM/pricing unit/conversion:
Pricing procedure/access records/manual conditions:
Copy path và pricing type:
Pricing/billing/service-tax/posting dates:
Tax country/departure/destination/classifications/code:
Internal hoặc external tax calculation:
Sold-to/ship-to/bill-to/payer và partner levels:
Payment terms/baseline/fixed value date/additional days:
Cash-discount/withholding/installment scope:
FI transfer/account determination:
Output/eDocument/version:
Roles/cutoff/correction authority:
~~~

Thiếu dữ liệu phải được ghi thành assumption hoặc BLOCKED cho bước phụ thuộc. Không sửa tax class hoặc payer để invoice save được khi business facts chưa thay đổi.

## 2. Chuỗi dữ liệu cần đối chiếu

### 2.1. Năm lớp

~~~text
Master/configuration
→ order/delivery và source conditions/partners
→ billing item/header conditions, taxes và terms
→ FI customer/revenue/tax line items
→ output/eDocument và payment/clearing nếu có.
~~~

Master hiện tại không tự là bằng chứng source cũ dùng values đó. Dữ liệu có thể đã được copy, override hoặc redetermine theo process.

SAP mô tả sales documents lấy dữ liệu từ customer/product/customer-material records; payment terms thường được default từ payer trong sales-area context, còn ship-to cung cấp destination. Existing document vẫn cần được đọc thực tế. [Data from Master Records — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b964b65334e6b54ce10000000a174cb4.html?q=Change+Billing+documents).

### 2.2. Bốn kết luận độc lập

| Khía cạnh | Câu hỏi quyết định |
|---|---|
| Pricing | Đúng quantity, rate/unit, discounts, freight và rules chưa? |
| Tax | Đúng tax facts, code/base/rate/rounding và accounting chưa? |
| Payment | Đúng terms, baseline, due/cash-discount dates chưa? |
| Payer | Đúng partner chịu phải thu và FI customer account chưa? |

Một kết luận FAIL có thể tồn tại dù ba phần còn lại PASS. Gross đúng nhưng AR post vào payer sai là fail; payer đúng nhưng due date sai cũng là fail.

### 2.3. Created, posted, sent và paid

Billing saved không đồng nghĩa FI posted. FI posted không đồng nghĩa invoice đã được gửi hoặc khách đã trả.

Nếu có error sau save, tra target ID/document flow trước retry create. Không tạo invoice thứ hai để sửa output hoặc FI transfer của invoice đã tồn tại.

## 3. Case BR224: invoice hai triệu không chỉ có base price

### 3.1. Dữ kiện

| Nội dung | Giá trị giả lập |
|---|---|
| Company/sales area |C224 / S224-D20-V20 |
| Plant/storage location |P224 / L224 |
| Material/order/item |MAT224 / SO224/item10 |
| Delivery |D224A,10 EA đã GI |
| Quantity/UoM |10 EA; sales/base/pricing1:1 |
| Currency |VND, fixture làm tròn0 decimal |
| Base price |200.000 VND cho1 EA, tax exclusive |
| Trade discount |10% trên base price value |
| Freight charge |100.000 VND cho toàn invoice main |
| Tax base |Base−trade discount+freight |
| Output tax giả lập |10% trên tax base |
| Statistical cost |1.200.000 VND toàn item, chỉ phân tích |
| Sold-to/ship-to/bill-to/payer |ST224 / SH224 / BT224 / PY224 |
| Physical/tax countries |X→X theo fixture đã xác nhận |
| Tax class nguồn |Taxable theo setup; nguồn partner được cấu hình và kiểm là PY224 trong fixture |
| Payment terms |ZN30:net 30 calendar days, không cash discount |
| Baseline rule main |2027-01-10, không additional/fixed-date adjustment |
| Pricing date |2027-01-05 |
| Date of services/tax relevance |2027-01-08 theo fixture |
| Billing/posting date |2027-01-10, kỳ mở |
| Prior invoice/payment/returns |Không có |
| Price/tax changes trong main |Không có |

Các mã countries/terms/conditions là aliases lab, không phải keys chuẩn bắt buộc. Cần configuration hợp lệ tương đương khi chạy.

### 3.2. Condition ledger mong muốn

| Step | Condition minh họa | Base/rate | Value VND | Vai trò |
|---|---|---|---:|---|
| 10 |BASE224 |10 EA×200.000/1 EA |2.000.000 |Base price active |
| 20 |DISC224 |10%×2.000.000 |−200.000 |Trade discount active |
| 30 |FRT224 |Fixed document freight |100.000 |Charge active |
| 40 |NET224 subtotal |2.000.000−200.000+100.000 |1.900.000 |Subtotal, không cộng thêm như charge |
| 50 |TAX224 |10%×1.900.000 |190.000 |Tax active |
| 60 |COST224 |Statistical cost |1.200.000 |Không tăng customer payable |

Tên conditions là minh họa, không cần tạo custom keys như bảng. Nếu tenant dùng standard types, map business meaning đúng.

### 3.3. Bridge amounts

~~~text
Base value =10×200.000=2.000.000.
Trade discount =2.000.000×10%=200.000.
Net before tax =2.000.000−200.000+100.000=1.900.000.
Tax =1.900.000×10%=190.000.
Gross customer receivable =1.900.000+190.000=2.090.000.
~~~

Không cộng subtotal 1.900.000 thêm một lần. Không cộng statistical cost 1.200.000 vào payable. Không trừ cash discount vì main ZN30 không có cash discount.

### 3.4. Expected partners và dates

| Measure | Expected |
|---|---|
| Người đặt hàng |ST224 |
| Nơi nhận hàng |SH224 |
| Người nhận invoice theo process |BT224 |
| Payer/customer account cần đối chiếu |PY224 |
| Terms |ZN30 |
| FI baseline |2027-01-10 |
| Net due date |2027-02-09 |
| Outstanding AR trước payment |2.090.000 VND |

Ngày đến hạn là2027-01-10+30 calendar days dưới rule đơn giản của fixture. Không suy ngày due từ text “30 ngày” nếu actual baseline/configuration có fixed day, months hoặc value date khác.

### 3.5. Accounting minh họa

Nếu invoice đã posted FI thành công:

~~~text
Debit customer AR của PY224:2.090.000.
Credit net revenue/charge accounts theo account keys:1.900.000.
Credit output tax payable:190.000.
~~~

Phân tách doanh thu gross sales/discount/freight theo account determination có thể tạo nhiều lines. Điều cần đối chiếu là economic sum và exact account assignments, không bắt buộc revenue chỉ có một line.

Statistical cost trên pricing không tự tạo thêm posting1.200.000 khi invoice được save. Goods issue/COGS thuộc logistics/accounting flow; không cộng statistical display vào AR.

### 3.6. Checkpoints

| Mốc | Action | Evidence mong muốn |
|---|---|---|
| P0 |Đọc source/config/master liên quan |Conditions/partners/terms và dates ban đầu |
| P1 |Billing proposal/simulation nếu hỗ trợ |10 EA, expected conditions/tax/partners |
| P2 |Save billing |Target ID, amounts/terms/partners đọc lại |
| P3 |FI transfer/readback |AR đúng PY224,2.090.000, baseline/due đúng |
| P4 |Output/eDocument theo scope |Net/tax/gross/recipient/terms đúng source |
| P5 |Payment branch nếu thực hành |Ngoài main, dùng clone có assumptions riêng |

Expected table không phải log tenant đã chạy. Chỉ đánh PASS khi có actual/evidence.

## 4. Kiểm tra pricing từ quantity đến net value

### 4.1. Đừng bắt đầu từ tổng cuối

Đọc mỗi relevant condition:

~~~text
Condition type và business meaning:
Active/inactive/statistical:
Rate, sign và calculation type:
Condition currency:
Pricing unit và UoM:
Condition base và value:
Scale basis:
Record/access/validity:
Manual hoặc automatic:
Header/item allocation:
Requirement/formula/subtotal:
Origin/reference và change history:
~~~

SAP billing apps hiển thị condition amount/ratio, pricing unit, basis, value và partner/payment information; các fields này giúp nối source với invoice thay vì chỉ so total. [Functional Details: Manage Billing Documents — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html).

### 4.2. Rate khác value

BASE224 rate 200.000 VND cho1 EA với quantity 10 tạo value 2.000.000. Rate 200.000 cho100 EA chỉ tạo20.000 cho10 EA khi không có conversions/rules khác.

Không đọc rate rồi nhân quantity mà bỏ pricing unit. UoM conversion phải theo document context;10 BOX khác10 EA.

Clone UNIT224:

~~~text
Quantity 10 EA.
Rate 200.000 VND/100 EA.
Expected base value 20.000 VND.
~~~

Clone độc lập, không cộng vào main. Nếu actual base 2.000.000, kiểm pricing unit/conversion trước khi sửa rate.

### 4.3. Discount base và dấu

Main discount 10% trên2.000.000, value−200.000. Nếu discount base bao gồm freight, tax hoặc subtotal khác, amount sẽ đổi.

Không trừ discount hai lần nếu condition value đã negative. Tính bridge bằng signed values hoặc business signs nhất quán.

Text “10% discount” chưa đủ; cần base, calculation type, active flag và sequence. Một condition có description discount nhưng sign positive phải được điều tra theo configuration/business intent.

### 4.4. Active, inactive và statistical

| Trạng thái | Ý nghĩa cần kiểm |
|---|---|
| Active value relevant |Tham gia calculation/posting theo procedure |
| Inactive |Không tham gia như condition active; cần reason như exclusion/requirements |
| Statistical |Dùng phân tích/hiển thị; treatment phụ thuộc setup, không tự cộng payable |
| Subtotal |Kết quả trung gian; không phải charge độc lập để SUM |
| Header condition |Có thể phân bổ xuống items theo rule; không cộng lại cả header/detail |

Clone INACTIVE224:discount−200.000 hiển thị nhưng inactive; các conditions khác main, tax base theo active values.

~~~text
Base 2.000.000+freight 100.000=net 2.100.000.
Tax 10%=210.000.
Gross 2.310.000.
~~~

Chênh220.000 so main gồm discount 200.000 và tax effect20.000. Không sửa tax rate để bù gross sai do discount inactive.

### 4.5. Access/validity/scale

Pricing analysis cần trả lời record nào được tìm, keys nào được dùng và tại pricing date nào. Customer/material/sales area/currency/UoM hoặc access sequence khác có thể dẫn đến record khác.

Record hiện tại không tự chứng minh order cũ đã dùng record đó. Chụp condition origin và dates của document.

Scale quantity có thể là item quantity, group/cumulative basis hoặc logic khác. Với partial billing, đừng giả định rate của order quantity tự giữ nguyên; kiểm pricing type và scale basis.

### 4.6. Manual conditions

Manual discount/surcharge cần business authority và evidence. Repricing có thể copy hoặc redetermine manual/automatic elements khác nhau.

Không xóa manual condition vì thấy invoice khác master nếu condition là override hợp lệ. Ngược lại, đừng giữ manual override chỉ vì nó làm total bằng expected khi không có approval.

### 4.7. Freight và fixed charges

FRT224100.000 là fixed charge của main invoice. Khi chia billing thành hai invoices, freight mỗi invoice 100.000, proportional50.000 hoặc chỉ charge một lần là ba policies khác nhau.

Không tự prorate hoặc duplicate charge theo intuition. Chốt business rule, allocation/copy behavior và rounding; kiểm cả tổng source→targets.

### 4.8. Header/item aggregation

Invoice có nhiều items có thể có header discount/freight allocation. So header value với tổng item allocations, không SUM cả hai cấp.

Nếu pricing lines có nhiều currencies hoặc bases, không cộng tất cả numeric values thành invoice net. Chọn only relevant signed condition values theo procedure và subtotal semantics.

## 5. Pricing type và thời điểm xác định

### 5.1. Order giống invoice hay khác có thể đều đúng

Billing có thể copy conditions hoặc redetermine theo copying control. SAP cung cấp pricing types với behavior như new pricing, giữ manual elements, redetermine scales hoặc taxes. Không áp một default cho mọi source/target/item/release. [Pricing — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e86fb6535fe6b74ce10000000a174cb4.html?advAll=Returns+and+CBAR+Process+).

Trước khi kết luận amount khác order là lỗi, cần:

1. Exact source→target copy path.
2. Pricing type của relevant item context.
3. Source và target pricing dates.
4. Conditions được copy, recalculate hay redetermine.
5. Manual overrides, scales và header allocations.
6. Expected business agreement.

Không đổi pricing type để force total đúng mà chưa biết effects lên tax, freight và items khác.

### 5.2. PRICE224: new pricing

Clone độc lập:base rate mới210.000/EA có hiệu lực tại pricing date billing; requirement của clone là new pricing dùng record mới. Discount vẫn10%, freight 100.000, tax fixture10%.

~~~text
Base 10×210.000=2.100.000.
Discount 210.000.
Net 2.100.000−210.000+100.000=1.990.000.
Tax 199.000.
Gross 2.189.000.
~~~

Nếu agreement của một clone khác yêu cầu giữ price200.000, expected lại là main2.090.000. Cùng master record mới không tự quyết định outcome cho mọi billing.

### 5.3. TAXDATE224: giữ commercial prices, tax thay

Clone giữ net 1.900.000 nhưng tax setup hợp lệ trong lab cho rate 20% tại tax-relevant date, và pricing behavior redetermine tax.

~~~text
Net 1.900.000.
Tax 380.000.
Gross 2.280.000.
~~~

Đây là rate giả lập để thấy effect, không là thay đổi luật thực. Không full-reprice commercial conditions nếu business chỉ yêu cầu tax redetermination theo supported setup.

### 5.4. Các dates không đồng nghĩa

| Date | Dùng để kiểm |
|---|---|
| Order date |Thời điểm giao dịch nguồn, chưa đủ xác định mọi condition |
| Pricing date |Validity/condition determination theo procedure |
| GI date |Logistics actual posting, có thể liên quan tax/service date theo scenario |
| Date of services rendered |Tax/service relevance theo country/process |
| Billing date |Billing document và accounting integration |
| Posting date |Fiscal period của FI/material posting tương ứng |
| Baseline date |Mốc tính payment due/cash-discount windows |
| Entry/creation time |Thời điểm hệ thống ghi nhận, không tự là tax/due date |

Chốt meanings đúng product; không đổi tất cả sang billing date chỉ vì dễ so report.

### 5.5. Preliminary document và final billing

Preliminary/simulation values có thể được redetermine khi tạo final billing. Phải đọc final tax/pricing/partners/terms, không dùng preview như proof final FI đúng.

Nếu một source hiển thị manual tax nhưng final billing redetermine, tra supported behavior/copy path; không kết luận data lost chỉ vì final khác preliminary.

## 6. Kiểm tra thuế theo facts và calculation

### 6.1. Tách tax facts khỏi phép nhân

Tax rate 10% không đủ chứng minh tax đúng. Cần xác nhận:

~~~text
Tax-relevant country/jurisdiction:
Physical departure/destination và tax departure/destination:
Customer/material classifications trong đúng country/category:
Nguồn partner/VAT ID được configuration dùng:
Tax-relevant date:
Tax condition/procedure/access hoặc external engine:
Tax code và validity:
Taxable/exempt/out-of-scope business reason:
Tax base, rate, amount, rounding:
FI tax account/reporting data:
~~~

SAP giải thích tax determination trong Sales Billing có các inputs như countries, customer/material tax classifications, VAT IDs và condition data; physical và tax countries có thể khác trong scenarios đặc biệt. [KBA 3308072 — SAP Support](https://userapps.support.sap.com/sap/support/knowledge/en/3308072).

Không coi payer là tax-source partner trong mọi process. BR224 chốt PY224 chỉ cho fixture; tenant phải chứng minh source derivation theo configuration.

### 6.2. Tax matrix của main

| Field nhóm | Expected fixture | Evidence |
|---|---|---|
| Physical flow |P224/X→SH224/X |Source/delivery/addresses |
| Tax flow |X→X theo approved lab rule |Billing tax data/config |
| Customer classification |Taxable từ source đã chốt |Effective classification/origin |
| Material classification |Taxable cho MAT224 trong country/category phù hợp |Master và document context |
| Tax code/rate |Fixture output-tax code,10% |Condition/access và FI tax data |
| Tax base |1.900.000 |Net conditions và base formula |
| Amount |190.000 |Calculation và rounding |
| Posting |190.000 vào output-tax payable theo setup |FI tax lines/account keys |

Không dùng literal countryX khi tạo live business partner. Cần lab country setup thật được owner chuẩn bị; aliases chỉ giúp bài không ngầm đưa tax-law claims.

### 6.3. Thuế trên freight và discount

Main giả định freight taxable và trade discount giảm tax base. Nếu tenant có charge tax treatment khác, expected base phải thay theo approved rule.

Clone FREIGHTEX224 độc lập, chỉ để so số học, chốt freight 100.000 không nằm trong tax base:

~~~text
Commercial net vẫn1.900.000.
Tax base 1.800.000.
Tax 10%=180.000.
Gross 2.080.000.
~~~

Không lấy2.080.000 thay main khi chưa có rule. Sửa condition base/formula/classification phải dựa business/tax requirement, không dựa số total muốn đạt.

### 6.4. Zero rate không là thiếu thuế

Phân biệt:

| Quan sát | Cần xác minh |
|---|---|
| Rate 0% active, code/reason hợp lệ |Có thể đúng theo approved tax treatment |
| Không tìm được condition |Có thể thiếu record/keys/date |
| Tax condition inactive |Kiểm requirement/exclusion và intended behavior |
| Tax amount 0 do base 0 |Kiểm actual base và rounding |
| Exempt/out-of-scope |Giữ reason/classification/reporting requirement riêng |

Không gán cùng tax code cho zero-rated, exempt và missing-tax chỉ vì amount đều0. Không sửa gross bằng manual tax 0 để invoice post được.

### 6.5. Country và partner changes

Ship-to address change có thể ảnh hưởng destination facts. Payer/VAT ID/source changes có thể ảnh hưởng tax determination theo configuration. Business partner giống tên không chứng minh tax context giống.

Nếu partner thay sau order creation, đọc effective data trên source và billing. Master mới không tự sửa old invoice đã posted.

### 6.6. Rounding

Chốt currency decimal, item/header rounding, group conditions và external-engine rounding nếu có.

Main10%×1.900.000 ra190.000 không có rounding ambiguity. Với nhiều items, tổng rounded item taxes có thể khác rounded tax trên header base; expected phải theo supported procedure đã chốt.

Không tạo một manual adjustment “cho khớp máy tính” trước khi biết quy tắc. Record cả unrounded basis nếu tool cho và rounded target amounts.

### 6.7. External tax engine

Nếu có external engine, giữ request/response/correlation, jurisdictions, tax dates, exemptions và status. ERP document amount và engine response phải nối cùng business event/version.

Không manual calculate tax rồi retry cùng request nếu chưa biết final posting đã xảy ra. Một response error có thể khác timeout/ack delay; tra target tax data trước correction.

### 6.8. SD tax và FI tax

Tax condition code/rate/amount cần map đúng FI tax information/account. Billing tax 190.000 nhưng FI sai account/reporting data vẫn fail.

Ngược lại, FI transfer fail không tự có nghĩa SD tax calculation sai. Đọc message, tax procedure/account determination và posting date/country context.

Tax owner xác nhận legal treatment; functional owner cung cấp exact derivation/evidence. Không đổi classification của cả customer/material để sửa một document đặc biệt nếu source override/process đúng mới là giải pháp.

## 7. Payer, bill-to, sold-to và ship-to

### 7.1. Bốn vai trò chính

| Vai trò | Câu hỏi | Main |
|---|---|---|
| Sold-to |Ai đặt hàng/đối tác thương mại của order? |ST224 |
| Ship-to |Hàng được giao tới đâu/cho ai? |SH224 |
| Bill-to |Invoice được gửi tới partner nào theo process? |BT224 |
| Payer |Partner nào chịu settlement và phải đối chiếu AR? |PY224 |

Một partner có thể giữ nhiều vai trò, nhưng không vì thế các vai trò đồng nghĩa. Gửi invoice cho BT224 không tự làm BT224 là payer.

### 7.2. Kiểm ở header và item

Partner ở item có thể khác header theo process. Kiểm effective partners của từng item và rules đưa chúng vào billing header/item.

Một payer khác có thể gây split hoặc cần process riêng. Đừng ép một header payer bằng cách bỏ item partner để invoice gộp được.

Partner function codes có thể hiển thị khác theo language/interface. Dùng business meaning và exact field/code list của tenant, không suy từ abbreviation tự dịch.

### 7.3. Đối chiếu FI customer account

Tại P3:

~~~text
Billing payer=PY224.
Accounting document reference đúng billing ID.
Customer line item thuộc expected customer/account của PY224.
Company/currency/amount đúng.
AR 2.090.000 chưa cleared.
~~~

Nếu có head-office/branch, alternative payer hoặc account-management configuration, cần chốt expected mapping trước; không tự coi billing payer ID luôn bằng displayed FI account trong mọi scenario.

Main không có mapping đặc biệt. Wrong customer account là fail dù gross đúng và PDF gửi đúng BT224.

### 7.4. PAYER224:amount đúng, party sai

Clone invoice tính đúng2.090.000 nhưng payer actualPY-OTHER224. Checklist:

1. Tra partner origin và source order/item.
2. Tra payer master/sales-area defaults và overrides.
3. Kiểm copy/data-transfer/partner rules.
4. Tra FI customer posted hoặc posting pending.
5. Chặn release/output/payment actions tiếp theo trong correction scope phù hợp.
6. Lập correction plan theo document status/authorization.

Không sửa PDF payer để thay FI correction. Không tạo payment allocation vào PY224 khi receivable sai còn nằm ở account khác mà chưa có kế hoạch.

### 7.5. Output recipient khác AR

Output recipient có thể là bill-to/contact/email configured, trong khi AR ở payer. Kiểm recipient/channel/addresses theo business requirement riêng.

Đổi email không đổi receivable. Đổi payer không tự bảo đảm mọi output/eDocument đã gửi tới đúng người.

### 7.6. Master change và document history

Nếu PY224 terms master đổi từ30 sang45 sau khi SO224 đã tạo, old order/invoice có thể vẫn giữ copied30 hoặc bị redetermine theo rules.

Phải kiểm actual source/billing/FI values và change history. Không đánh old invoice sai chỉ vì current master khác; cũng không dùng “copy từ trước” để bỏ qua một required approved update.

## 8. Điều khoản thanh toán, baseline và ngày đến hạn

### 8.1. Payment terms là bộ quy tắc

Terms có thể quy định cash-discount periods/rates, net days và baseline logic. Baseline là mốc để tính dates; nó có thể bị điều chỉnh bởi configuration hoặc document data.

SAP phân biệt defaults theo nơi tạo invoice và các segment master liên quan; terms từ Sales có thể được chuyển sang FI invoice. [Configuring Payment Terms and Cash Discounts — SAP Learning](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/configuring-payment-terms-and-cash-discounts).

Không so FI company-code master rồi kết luận SD invoice phải dùng đúng terms đó khi actual source là sales-area document context.

### 8.2. Ba lớp cần đọc

| Layer | Values |
|---|---|
| Master/config |Sales-area/company-code terms và definition của term |
| SD source/billing |Effective terms, additional value days/fixed value date và dates |
| FI customer item |Terms/days/percent, baseline, due dates, payment/block state |

Terms key giống nhau chưa đủ nếu baseline khác. Text “Net 30” trên PDF không đủ chứng minh FI due date đúng.

### 8.3. Main date calculation

~~~text
TermsZN30=net 30 calendar days.
Baseline 2027-01-10.
Không fixed day/additional months/value-days adjustment.
Net due 2027-02-09.
~~~

Đọc actual FI baseline/due date và compare. Không dùng entry date2027-01-12 để tính lại nếu baseline vẫn2027-01-10.

### 8.4. Fixed value date

Clone VALUE224 giữ terms 30 nhưng supported billing data đặt fixed value date2027-01-15 làm baseline theo fixture.

~~~text
Baseline 2027-01-15.
Due2027-02-14.
~~~

SAP có hướng dẫn riêng về baseline trong Sales Billing:additional value days và fixed value date có thể ảnh hưởng mốc sử dụng. Phải đọc exact fields/product behavior. [KBA 3734647 — SAP Support](https://userapps.support.sap.com/sap/support/knowledge/en/3734647).

Không gọi due 2027-02-14 sai chỉ vì billing date2027-01-10. Cần xác nhận fixed-date setting hợp lệ hay bị nhập nhầm.

### 8.5. Fixed day, day limit và additional months

Terms có thể phức tạp hơn “date+N”. Một term có day-limit branches hoặc fixed calendar day có thể tạo due date khác net-days arithmetic đơn giản.

Nếu gặp, ghi definition và branch chọn theo input date; test hai phía boundary. Không sửa due date manual trước khi biết term definition đúng hay sai.

Main tránh các branches này để học basic bridge; không dùng main để phủ nhận legitimate fixed-day terms.

### 8.6. Trade discount khác cash discount

DISC22410% làm net invoice giảm200.000 trước tax trong main. Cash discount là incentive settlement theo terms, không tự là trade discount phải trừ vào invoice gross ngay.

Clone CASH224 độc lập, không tax, invoice 1.000.000, terms 2% nếu thanh toán đủ điều kiện trong10 ngày, net 30; discount base chốt1.000.000:

~~~text
Eligible cash discount 20.000.
Cash settlement980.000 nếu conditions đạt.
Gross invoice ban đầu1.000.000.
~~~

Không trừ20.000 vào AR lúc invoice creation trừ khi scenario/net procedure cụ thể yêu cầu và được chốt. Không áp discount base/tax adjustment của clone vào main2.090.000.

### 8.7. Cash-discount base và tax effects

Trong case có taxes, discount base có thể gồm/exclude tax theo configuration/country. Settlement có thể tạo tax adjustments theo process.

Phải chốt base, eligibility dates, partial payment behavior, tolerance và posting treatment. Không dùng gross×2% như công thức chung.

Main không cash discount; bất kỳ discount settlement nào ở main là dữ kiện mới cần clone/plan riêng.

### 8.8. Payment method và blocks

Payment terms, payment method, payment block và billing block là fields/process khác nhau.

- Terms quyết định due/discount conditions.
- Payment method nói cách xử lý thanh toán theo setup.
- Payment block có thể hạn chế payment process.
- Billing block ảnh hưởng billing eligibility theo scenario.
- FI posting block/transfer suppression có thể giữ accounting transfer.

Đừng xóa billing block để sửa due date. Đừng đổi payment method để sửa payer sai.

### 8.9. Installments, credit memos và due dates

Installment terms có thể tạo nhiều receivable items/dates. Invoice-related credit memo có thể kế thừa due-date context khác non-reference credit.

Nếu scope có các branches đó, đối chiếu từng customer item/reference, không chỉ header amount hoặc một due date. Main một item AR, không installments/credits.

## 9. Bridge sang FI và output

### 9.1. Gross không phải revenue

BR224:

~~~text
Customer AR 2.090.000.
Net revenue/charges1.900.000.
Output tax liability190.000.
~~~

Tax payable không là revenue của fixture. Cash received vẫn0 trước payment, dù AR đã posted.

Không báo “doanh thu2.090.000” chỉ vì đó là total invoice nếu mục đích report là net revenue.

### 9.2. So signed amounts và currency views

Actual FI có thể tách sales, discounts, freight và taxes thành nhiều lines. Tổng signed economic effect phải khớp bridge; đọc account keys/accounts và currency.

Multicurrency cần tách document currency, condition currency, local/group currency và exchange-rate dates/types. Không so VND billing với một local-currency number rồi gọi lệch.

Main một currency; rate differences ngoài main phải có fixture riêng. Không dùng exchange-rate change để bù tax/pricing sai.

### 9.3. Accounting not posted

Nếu billing saved2.090.000 nhưng FI blocked/error:

1. Giữ billing ID và source references.
2. Đọc posting status/log.
3. Tra target accounting document có hay chưa.
4. Kiểm payer/account/tax/period data.
5. Release/reprocess đúng document khi prerequisites đạt.
6. Đọc lại AR, taxes, baseline/due.

Không create invoice mới vì chưa thấy customer open item. Document đã saved có thể đã làm source không còn eligible bill lại.

### 9.4. Output reconciliation

Output phải thể hiện đúng quantity/UoM, net/discount/charges/tax/gross, recipient, payer information và terms/due text theo requirement.

Nếu PDF sai nhưng source/FI đúng, sửa output mapping/version theo process. Không sửa source amounts để khớp một template bị lỗi.

Nếu source sai, editing PDF không là correction. Cần sửa business documents theo statuses và phát lại/change/cancel output có history.

### 9.5. eDocument và external acceptance

Country-specific eDocument có thể có additional identifiers/statuses. Source billing, FI và external acceptance là các facts riêng.

Chốt country solution và owner trước correction. Bài không quy định một cancellation sequence pháp lý dùng cho mọi quốc gia.

## 10. Chẩn đoán sai lệch theo từng lớp

### 10.1. Định nghĩa discrepancy trước

Một issue cần có expected từ agreement/configuration/tax owner và actual của exact document:

~~~text
Object/item:
Expected value và business basis:
Actual value:
Currency/UoM/dates/cutoff:
Source→target references:
Manual changes/config/master history:
FI/output state:
Evidence:
~~~

Không ghi “invoice sai” chỉ vì khác order. Không coi master hiện tại là expected cho mọi document lịch sử.

### 10.2. Gross sai

Tách theo bridge:

1. Quantity/pricing unit/conversion.
2. Base price/rate/scale.
3. Active discount/surcharge values.
4. Fixed/header charges và allocations.
5. Net subtotal.
6. Tax base/rate/code/rounding.
7. Gross và FI transfer.

Ví dụ actual gross 2.310.000 có thể do discount inactive trong clone INACTIVE224; không bắt đầu bằng sửa tax rate 10% vì tax 210.000 đúng trên actual base 2.100.000 của clone.

### 10.3. Net đúng, tax sai

Kiểm:

- Departure/destination và tax countries.
- Tax-relevant partner/classifications/VAT IDs.
- Tax code/condition record/date.
- Tax base formula và freight/discount treatment.
- Pricing type/redetermination.
- External-engine request/response nếu có.
- Rounding và FI tax data.

Net 1.900.000 đúng không tự chứng minh tax 190.000 phải đúng. Nếu authorized clone rate 20%, expected tax 380.000.

### 10.4. Gross đúng, payer sai

Tra header/item partners và origin, copy/data-transfer rules, source overrides và FI customer mapping.

Không giảm hoặc tăng invoice để thử tạo lại payer. Payer là party/account question; cùng total không bù được customer receivable sai.

Khi invoice đã posted, correction plan phải cân nhắc billing/FI/output/clearing state. Không sửa một customer line bằng journal riêng mà bỏ SD history nếu process yêu cầu source correction.

### 10.5. Terms key đúng, due date sai

So baseline trước khi kết luận term definition sai.

| Check | Ví dụ |
|---|---|
| Billing date |2027-01-10 |
| Additional value days |Có/không và số ngày |
| Fixed value date |Có thể override baseline theo supported rule |
| FI baseline |Actual value dùng tính due |
| Term branch |Day limit/fixed day/additional months/net days |
| FI days/percent |Actual line-item conditions |
| Output due date |Có lấy đúng baseline/rule/source không? |

Nếu FI due đúng nhưng PDF due sai, investigate output mapping. Nếu FI baseline sai do source fixed date nhập nhầm, sửa đúng origin/process; không chỉ edit PDF.

### 10.6. FI và billing khác

So cùng context:

~~~text
Exact billing→accounting reference?
Document/local currencies có cùng không?
Gross/net/tax đang so measure nào?
Accounting posted đầy đủ hay còn errors?
Có cancellation/credit/payment/clearing ngoài scope?
Customer item có split/installments không?
Cutoff khác nhau không?
~~~

Không tự tạo manual journal chỉ vì một dashboard đọc cũ. Không gọi “revenue missing” nếu billing type non-FI/pro forma hoặc process dùng deferred revenue chưa được chốt.

### 10.7. Condition hiển thị nhưng không ảnh hưởng amount

Đọc inactive/statistical/subtotal và requirement. Một condition line có value không có nghĩa nó phải cộng vào final net.

Ngược lại, một condition hidden trên output có thể vẫn tham gia pricing; PDF không phải full pricing analysis. Đọc billing conditions và procedure để giải thích.

### 10.8. Partner/master được sửa nhưng old invoice không đổi

Xác định object nào đã copy defaults và object nào redetermine. Có thể cần supported update/repricing/recreation theo status; không assume global master save retroactively sửa tất cả.

Giữ change history để biết invoice dùng data version nào. Nếu correction requirement áp dụng old documents, đó là task riêng với impacted population và process rõ.

## 11. Correction theo trạng thái chứng từ

### 11.1. Chưa tạo billing

Sửa nguồn/master/configuration trong scope được phép, sau đó refresh/reprice/redetermine bằng supported action nếu cần và đọc lại proposal.

Không xóa valid manual agreement để thay bằng master default. Sửa tax classification chỉ khi source fact thực sự sai và owner xác nhận.

### 11.2. Billing proposal hoặc preliminary

Proposal chưa save không là final invoice. Preliminary có thể hỗ trợ chỉnh sửa business data tùy app nhưng final billing vẫn có determination rules riêng.

Sau correction, kiểm final target conditions/tax/terms/partners. Không đem preliminary preview làm evidence FI.

### 11.3. Billing saved chưa FI

Xác định fields/actions còn editable theo product/status. Nếu allowed change/repricing, ghi before/after và readback. Nếu phải cancel/recreate, dùng supported process với exact references.

Không assume chưa FI là được sửa mọi field. Output/eDocument có thể đã phát sinh; document đã có number/history.

### 11.4. Billing đã FI posted

Các sửa pricing/tax/payer trọng yếu thường cần correction process có cancellation/credit/debit/rebilling hoặc process chuyên biệt theo case.

Plan cần ghi:

~~~text
Business error và expected final entitlement:
Original/correction documents:
FI posting/clearing/payment dependencies:
Tax/eDocument/output dependencies:
Source billing-open/status effects:
Automation tránh rebill trùng:
Owner/dates/reasons:
Readback cuối:
~~~

Không dùng generic cancellation cho mọi country/status. Không force reversal/clearing bằng direct updates.

### 11.5. Invoice đã paid/cleared

Payment thật không tự biến mất vì invoice sai. FI owner phải xác định credit/refund/reallocation/reset clearing tùy business facts.

Nếu payer sai, customer accounts và cash allocation có thể cùng bị ảnh hưởng. Giữ original bank receipt và correction chain; không hủy payment mặc định chỉ để chạy lại main.

### 11.6. Pricing sai nhưng GI đúng

Nếu quantity/logistics đúng, không mặc định reverse GI vì invoice rate sai. Correction commercial/billing có thể đủ theo process.

Nếu quantity 10 billed nhưng actual shipment8, phải phân tích logistics, quantity, tax và commercial corrections cùng nhau. Credit2 chỉ sửa tiền có thể không sửa stock/COGS/source status.

### 11.7. Không sửa bằng template hoặc master-wide workaround

Thay output text, hardcode payer, tax rate hoặc due date trong template chỉ che source issue nếu source/FI thực sự sai.

Sửa một global condition record để bù một document ngoại lệ có thể tác động orders khác. Ưu tiên correct origin/process và scope change dựa requirement.

## 12. Reporting và reconciliation

### 12.1. Grain của pricing ledger

Một dòng pricing cần keys:

~~~text
Billing document/item:
Condition step/counter/type:
Active/inactive/statistical:
Condition origin và record:
Rate/currency/pricing unit/UoM:
Base/value:
Pricing/date context:
Reference document/item:
Snapshot/version/cutoff:
~~~

Nếu một item có5 conditions, parent net 1.900.000 lặp5 lần không thành9.500.000. Aggregate pricing values theo semantics, không SUM mọi numeric column.

### 12.2. Grain của partner và payment ledger

Partner records có thể nhiều functions/levels; join billing→partner rồi SUM header gross có thể nhân bốn lần. Terms/FI customer items cũng có thể one-to-many do installments/clearing.

Tách measures tại header/item/customer-item grain và link bằng keys. DISTINCT không chữa mọi trường hợp vì legitimate rows có thể cùng amount.

### 12.3. Measure definitions

| Measure | Main BR224 |
|---|---:|
| Base price value |2.000.000 |
| Trade discount magnitude |200.000 |
| Net charges/revenue basis |1.900.000 |
| Tax base |1.900.000 |
| Output tax |190.000 |
| Gross billing amount |2.090.000 |
| Posted AR trước payment |2.090.000 |
| Cash received main |0 |
| Statistical cost display |1.200.000 |

Tax base bằng net trong main nhưng không universal. Cash received0 không có nghĩa invoice chưa posted. Statistical cost không là amount payable.

### 12.4. Cutoff và cancellations

Không cộng original invoice, cancellation và corrected invoice như ba positive sales. Dùng document categories/signs/references và reporting purpose.

Không SUM snapshots trước/sau repricing. Giữ event history nếu cần audit, hoặc chọn current state tại cutoff cho operational report.

Nếu billing lúc10:00 và FI extract lúc09:59, mismatch có thể do timing. Tra target posting trước manual correction.

### 12.5. Control totals

Controls tối thiểu:

~~~text
Tổng active commercial condition values → net.
Net+tax → gross theo fixture.
Gross → posted customer debit theo scope.
Tax condition → FI tax amount/account data.
Payer → expected FI customer mapping.
Terms+actual baseline/rule → FI due/discount dates.
Output → source/FI values và recipient/version.
~~~

Control total pass chưa chứng minh classification/legal facts đúng; cần evidence tax/partner origin. Total2.090.000 có thể xuất phát từ hai errors bù nhau.

### 12.6. Tolerances

Nếu dùng tolerance cho rounding, ghi amount/currency và lý do. Không dùng tolerance lớn để bỏ qua wrong rate, payer hoặc due date.

Quantity/currency decimal khác cần rounding rules đúng. Main amounts nguyên VND không có chênh rounding để tự cho qua.

## 13. Runbook kiểm tra BR224

### 13.1. Chuẩn bị P0

1. Chốt scope và authorities của lab.
2. Xác minh SO224/item10, D224A10 EA GI và source references.
3. Đọc quantity/UoM/pricing unit/conversion.
4. Đọc source conditions, dates và manual changes.
5. Kiểm tax facts/classifications/code/rate với approved fixture.
6. Đọc ST224/SH224/BT224/PY224 và partner origin.
7. Kiểm termsZN30, baseline expectation và no fixed/additional adjustments.
8. Đọc prior billing để không có duplicate ngoài fixture.
9. Lập expected condition/payment/FI ledgers.
10. Lưu P0 evidence.

Nếu current source khác fixture, không sửa expected tùy actual chỉ để pass. Chốt clone/preconditions trước actions.

### 13.2. Proposal P1

~~~text
Quantity 10 EA.
Base 2.000.000.
Discount−200.000 active.
Freight 100.000 active.
Net 1.900.000.
Tax base 1.900.000/rate 10%/amount 190.000.
Gross 2.090.000.
PayerPY224, bill-toBT224.
TermsZN30 và expected dates.
~~~

Nếu proposal sai, đọc root layer trước save. Simulation không chứng minh final saved/FI values; phải tiếp readback.

### 13.3. Billing saved P2

1. Lưu target invoice và exact ID.
2. Đọc lại header/item partners, conditions và amounts.
3. Kiểm inactive/statistical indicators và source references.
4. Đọc terms, dates, fixed-value/additional-day fields.
5. Ghi posting/output state thật.
6. Nếu timeout, tra target trước create lại.

Không chỉ so PDF preview với expected gross rồi đánh pricing/tax/payer/terms cùng PASS.

### 13.4. FI P3

1. Tra billing→accounting link, company/document/year.
2. Kiểm customer account mapping của PY224.
3. So AR 2.090.000.
4. So net revenue/charges1.900.000 và output tax 190.000 theo signed effects.
5. Kiểm tax code/account/reporting fields trong scope.
6. Đọc terms/days/percent/baseline actual.
7. Kiểm due 2027-02-09 theo main.
8. Xác nhận no payment/clearing ngoài fixture.
9. Ghi evidence FI và deviations.

Nếu FI chưa posted, ghi BLOCKED/FAIL theo expected/action thực tế; không pretend amounts đã hiện ở accounting.

### 13.5. Output P4

1. Kiểm correct invoice/version/recipient/channel.
2. So quantity, currency, net, discount/charge display, tax và gross.
3. Kiểm bill-to/payer/address/tax identifiers theo requirement.
4. So terms/due text và source rule.
5. Kiểm output/eDocument sent/accepted/error state theo scope.
6. Giữ obsolete/reprint/change history theo policy.
7. Ghi P4 result.

Recipient đúng không thay payer check; total đúng không thay tax-code/condition check.

### 13.6. Handoff khi dừng giữa chuỗi

| Điểm dừng | State phải ghi | Owner tiếp theo |
|---|---|---|
| Proposal tax thiếu |Source chưa save target, tax facts/log |SD tax/master/tax owner |
| Invoice saved, payer sai |Billing ID, output/FI state |SD billing/FI theo status |
| FI error |Invoice tồn tại, message/target check |FI/account determination |
| Baseline khác expected |Terms/fixed-value/day fields và FI actual |SD/FI payment terms |
| Output due sai, FI due đúng |Template/version/source mapping |Output owner |
| External tax timeout |Request/response/target existence |Tax integration owner |
| Payment đã allocated ngoài main |Invoice/customer/clearing/payment refs |FI AR |

Không restart toàn runbook bằng invoice mới khi target đã tồn tại. Resume từ state đã xác minh.

## 14. Evidence và mẫu kết quả

### 14.1. Evidence index

| Mã | Nội dung |
|---|---|
| E01-SCOPE |Product/release, lab facts, dates/currencies/UoM, roles/cutoff |
| E02-SOURCE |Order/delivery/item references, quantity/GI/prior billing |
| E03-PRICE |Procedure, condition lines, status, unit/base/value/origin |
| E04-COPY |Source→target pricing behavior và date/data transfer |
| E05-TAX |Country/classification/partner source/code/base/rate/amount |
| E06-PARTNER |Header/item partners, origin và effective addresses |
| E07-TERMS |Master/source/billing terms và baseline/value-day settings |
| E08-BILL |Saved ID, amounts/partners/terms/statuses readback |
| E09-FI |Accounting link, AR/revenue/tax lines, baseline/due/clearing |
| E10-OUTPUT |Version/recipient/amount/terms/eDocument state |
| E11-INTEGRATION |Tax/message/job correlation và target posting khi có |
| E12-RESULT |Expected/actual, reason, owner và PASS/FAIL/BLOCKED |

Evidence cần object keys/context, không chỉ ảnh một rate 10%. Mỗi clone có case ID; không trộn rate 20% clone với expected main10%.

### 14.2. Execution record

~~~text
Case/clone:
Environment/deployment/release:
Executor/role:
Timestamp/cutoff:

Source/order/delivery/item:
Billing type và target ID:
Quantity/UoM/pricing unit/conversion:
Currency và dates:
Pricing/copy behavior:
Condition active/statistical/inactive ledger:
Tax facts/code/base/rate/amount:
Sold-to/ship-to/bill-to/payer:
Terms, baseline rule và actual due date:
FI reference/account/amount/tax data:
Output/eDocument/recipient:
Payment/clearing nếu scope có:

Action:
Expected:
Actual:
Evidence IDs:
Result:
Deviation/root cause confirmed hay hypothesis:
Owner/next action:
~~~

Không điền hypothesis thành root cause. Ví dụ “tax source partner sai” cần derivation evidence; tax amount khác chưa đủ chứng minh.

### 14.3. Defect template:pricing unit

~~~text
Title:
Invoice base value sai vì rate unit 100 EA bị hiểu như1 EA.

Scope:
Exact source/target item, product/release, pricing condition.

Preconditions:
Quantity 10 EA, rate 200.000 VND/100 EA,
conversion1:1, no scale/override.

Expected:
Base value 20.000 VND theo clone UNIT224.

Actual:
Ghi rate/unit/base/value và source/target UoM.

Evidence:
Condition analysis/origin, copy behavior và target readback.

Impact:
Net/tax/gross sai theo quantity basis.

Owner:
Pricing/master/copy owner theo evidence.
Không sửa rate trước khi xác nhận unit source sai hay target sai.
~~~

### 14.4. Defect template:due date

~~~text
Title:
FI due date khác expected dù terms keyZN30 giống nhau.

Expected:
Theo main baseline 2027-01-10, net 30 →2027-02-09.

Actual:
Terms/days/percent, baseline, fixed value date,
additional days và due date thật.

Evidence:
Billing accounting data, terms definition và FI customer item.

Analysis:
Nếu baseline bị legitimate fixed date override,
cần xác nhận expected main không còn đúng trước khi gọi defect.

Owner:
SD/FI terms hoặc output nếu chỉ PDF sai.
~~~

### 14.5. Kết quả và giới hạn

- PASS: có actual/evidence đáp ứng expected trong scope.
- FAIL: discrepancy được xác minh so expected đã chốt.
- BLOCKED: thiếu prerequisite/capability/role/data cho action.
- NOT RUN: chưa thực hiện hoặc ngoài scope.
- UNKNOWN: chưa đủ readback để biết state; không đồng nghĩa no posting.

Main pass không thay external-tax/payment/installment tests chưa chạy. Expected cases trong bài không là tenant results.

## 15. Ma trận kiểm chứng đề xuất

Bảng là thiết kế test cho lab, chưa có actual execution. Mỗi negative case cần reaction của tenant, không bịa message code chung.

| ID | Tình huống | Expected trọng tâm |
|---|---|---|
| T01 |Preflight BR224 |10 EA, prices/rules/dates/partners/terms đúng fixture |
| T02 |Pricing unit 1 EA |Base 10×200.000=2.000.000 |
| T03 |UNIT224 unit 100 EA |Base 20.000, không2.000.000 |
| T04 |Discount active |−200.000, net 1.900.000 sau freight |
| T05 |INACTIVE224 |Discount không giảm net; gross 2.310.000 theo clone |
| T06 |Statistical cost |Không cộng1.200.000 vào payable |
| T07 |Subtotal row |Không cộng NET224 thêm lần nữa |
| T08 |Header/item freight |Tổng allocations khớp100.000, không double count |
| T09 |Manual discount |Có origin/authority và behavior khi repricing |
| T10 |Condition record validity |Đúng keys/date/record, không dùng current master thay history |
| T11 |PRICE224 new pricing |Net 1.990.000, tax 199.000, gross 2.189.000 |
| T12 |Copy unchanged clone |Commercial values theo approved rule, không tự dùng rate mới |
| T13 |TAXDATE224 |Giữ net 1.900.000, tax 380.000, gross 2.280.000 theo clone |
| T14 |Tax facts main |Country/classification/partner origin đúng fixture |
| T15 |Tax base main |1.900.000, gồm taxable freight theo assumption |
| T16 |FREIGHTEX224 |Tax base 1.800.000, tax 180.000, gross 2.080.000 |
| T17 |Zero/exempt/missing |Không gộp mọi amount 0 thành cùng tax treatment |
| T18 |Tax rounding |Theo currency/procedure, không manual bù không căn cứ |
| T19 |External tax timeout |Tra request/target trước retry/manual tax posting |
| T20 |Partner roles |ST/SH/BT/PY khác nghĩa và effective values đúng |
| T21 |PAYER224 wrong payer |Fail dù gross đúng; kiểm FI mapping và origin |
| T22 |Bill-to/output recipient |Đúng recipient không thay AR payer check |
| T23 |Item partner khác header |Xác định effect/split/process, không bỏ dữ liệu để ép gộp |
| T24 |Master change sau order |Đọc actual copied/redetermined/history |
| T25 |Main termsZN30 |Baseline 2027-01-10, due 2027-02-09 |
| T26 |VALUE224 fixed date |Baseline 2027-01-15, due 2027-02-14 |
| T27 |Day-limit/fixed-day branch |Test input boundaries theo definition, không date+N đơn giản |
| T28 |CASH224 |Invoice 1.000.000; eligible discount 20.000, cash980.000 theo clone |
| T29 |Trade/cash discount |Không trừ cash discount vào invoice gross của main |
| T30 |Payment method/block |Không nhầm với terms/billing/posting block |
| T31 |FI bridge main |AR PY224 2.090.000; net 1.900.000/tax 190.000 |
| T32 |FI pending/error |Không tạo invoice mới; tra/reprocess original |
| T33 |Multicurrency branch |So đúng currency/rate/date, không bù pricing bằng FX |
| T34 |Output values |Net/tax/gross/terms/recipient/version đúng source |
| T35 |Output due khác FI |Phân loại template/source mapping riêng |
| T36 |Invoice paid/cleared |Correction theo FI/payment facts, không hủy cash mặc định |
| T37 |Cancellation/rebill report |Signed reference chain, không SUM ba docs positive |
| T38 |Pricing/partner join |Không nhân amount theo condition/partner rows |
| T39 |Cutoff mismatch |Tra posting/message times trước correction |
| T40 |Final acceptance |Pricing/tax/terms/payer có evidence riêng, không chỉ gross |

### 15.1. Positive và negative có ý nghĩa

T04 và T05 dùng fixtures khác; không làm inactive discount trong main rồi sửa expected main thành clone mà không ghi case.

T17 không yêu cầu mọi tax 0 bị chặn. Một zero rate hợp lệ có thể PASS; missing condition mới cần investigation. Expected phải có approved treatment, không chỉ phép nhân.

T21 không dùng amount tolerance để cho qua payer sai. T25 không cho due date lệch vì gross đúng.

### 15.2. Tests thay state

Các tests cancel/rebill/reprice/master/config/payment cần fixture ownership và cleanup được quản lý. Tests đọc có thể dùng cùng checkpoint khi không đổi state.

Không chạy CANCEL branch rồi dùng original AR 2.090.000 của main để so closing balance. Đừng cộng payment 980.000 của CASH224 vào BR224.

## 16. Bài tập tự làm

Giải trước khi xem phần tự đối chiếu. Mỗi bài là độc lập hoặc main checkpoint như đề; rates/countries chỉ là lab assumptions.

### A. Bridge main

BR224 có10 EA, base 200.000/EA, discount 10% trên base, freight 100.000 taxable, tax 10%, statistical cost 1.200.000.

Tính base, discount, net, tax base, tax, gross và amount AR trước payment. Những rows nào không được cộng thêm vào payable?

### B. Pricing unit

Clone UNIT224 chỉ có quantity 10 EA, rate 200.000 VND/100 EA, conversion1:1; chưa tính discount/freight/tax.

Tính base value. Nếu người dùng báo2.000.000 là expected vì “đơn giá200.000”, cần chỉ ra thiếu dữ kiện nào trong cách đọc?

### C. Discount inactive

Clone INACTIVE224 giữ main nhưng discount−200.000 inactive. Tax tính10% trên active commercial net có freight.

Tính net/tax/gross và chênh gross so main. Có nên giảm tax rate để đưa gross về2.090.000 không?

### D. New pricing

PRICE224 dùng approved new price210.000/EA tại billing pricing date, discount 10%, freight 100.000, tax 10%.

Tính gross. Nếu order cũ dùng200.000, invoice khác order có tự là defect không? Nêu evidence cần để chốt.

### E. Tax redetermination

TAXDATE224 giữ commercial net 1.900.000 nhưng approved lab tax rate 20% tại relevant date; pricing behavior redetermine tax.

Tính tax/gross. Có cần redetermine toàn bộ commercial prices chỉ vì tax thay không?

### F. Freight ngoài tax base

FREIGHTEX224 giữ base/discount/freight main nhưng approved clone rule không đưa freight 100.000 vào tax base.

Tính commercial net, tax base, tax và gross. Có thể dùng kết quả đó cho main taxable freight không?

### G. Đúng tiền, sai payer

Invoice gross 2.090.000 đúng, bill-toBT224 đúng, nhưng payerPY-OTHER224 và FI customer line post cho account không thuộc expected PY224. Chưa payment.

Pricing/tax đúng có đủ PASS không? Nêu origin/target evidence và correction scope cần trước khi gửi output hoặc xử lý settlement.

### H. Ngày đến hạn

Hai clones có terms net 30 calendar days:

1. Main baseline 2027-01-10, không adjustment.
2. VALUE224 baseline từ fixed value date2027-01-15 theo supported rule.

Tính due dates. Nếu cả hai cùng billing date2027-01-10, có được gọi clone2 sai chỉ vì due khác không?

### I. Cash discount

CASH224 không tax:invoice 1.000.000, cash discount 2% trên base 1.000.000 trong10 ngày nếu đủ điều kiện, net 30.

Tính eligible discount và payment nếu settlement đạt điều kiện. Invoice gross ban đầu là bao nhiêu? Có tự áp20.000 discount đó vào main BR224 không?

### J. FI transfer lỗi

BR224 billing đã saved đúng amounts/partners, FI transfer error, chưa xác minh target journal. Người vận hành muốn tạo lại invoice vì chưa thấy AR.

Nêu checks trước action và recovery hướng đúng. Có được ghi FI PASS vì pricing preview đúng không?

### K. Report nhân dòng

Invoice 2.090.000 có6 pricing rows và4 partner rows. Report join hai child tables vào header rồi SUM header gross cho mọi joined rows.

Giả định full Cartesian join24 rows, report ra bao nhiêu? Sửa bằng cách nào để không biến legitimate detail thành demand/AR thêm?

### L. Output và source

FI customer item đúng PY224, baseline 2027-01-10/due 2027-02-09, nhưng PDF hiển thị due 2027-02-14. Các source amounts/terms đều đúng main.

Có cần đổi FI baseline để khớp PDF không? Phân loại owner/evidence và action phù hợp.

### M. Zero tax

Hai invoices cùng tax amount 0:

- Doc1 có active zero-rate code, approved tax reason/classification và base đúng.
- Doc2 không tìm được condition vì thiếu key trong access.

Có thể cho cả hai PASS vì tax 0 giống nhau không? Cần evidence khác nhau thế nào?

### N. Hóa đơn đã paid

Invoice bị xác định payer sai sau khi payment đã allocated/cleared. Người vận hành đề nghị sửa PDF và hủy bank receipt để bắt đầu lại.

Nêu business facts/objects cần FI owner xác minh và vì sao hai action đó không là correction mặc định.

## 17. Tự đối chiếu

| Bài | Kết quả và lập luận |
|---|---|
| A |Base 2.000.000; discount 200.000; net/tax base 1.900.000; tax 190.000; gross/AR 2.090.000. Không cộng subtotal hoặc statistical cost thêm. |
| B |20.000 VND. Rate phải đọc cùng pricing unit 100 EA, UoM/conversion và quantity; “đơn giá200.000” thiếu basis. |
| C |Net 2.100.000; tax 210.000; gross 2.310.000; cao hơn main220.000. Sửa discount cause nếu sai requirement, không chỉnh tax rate để bù. |
| D |Base 2.100.000−discount 210.000+freight 100.000=net 1.990.000; tax 199.000; gross 2.189.000. Cần pricing type/date/record/agreement trước kết luận defect. |
| E |Tax 380.000; gross 2.280.000. Chỉ redetermine parts theo approved behavior; tax change không tự đòi full commercial repricing. |
| F |Net 1.900.000; tax base 1.800.000; tax 180.000; gross 2.080.000. Main có taxable freight nên không dùng clone result thay main. |
| G |Không PASS. Kiểm source/billing partner origin, item/header rules, FI mapping/reference và status/output; lập correction đúng document state. |
| H |Main2027-02-09; VALUE2242027-02-14. Cùng billing date không chứng minh baseline/rule giống nhau; xác minh fixed date hợp lệ hay nhập nhầm. |
| I |Discount 20.000; payment 980.000 nếu đủ conditions; gross invoice 1.000.000. Không áp clone discount/base vào main ZN30. |
| J |Tra saved billing ID/source flow, posting status/log, target journal, payer/tax/period data và retry state. Reprocess/release correct document khi supported; FI chưa có evidence thì chưa PASS. |
| K |2.090.000×24=50.160.000 sai aggregation. Aggregate measures tại header grain, detail ở grain riêng và join bằng keys; không SUM repeated parent. |
| L |Không đổi FI đúng để khớp template sai. Tra output version/data source/baseline mapping và sửa/reissue theo process, giữ evidence source/FI/PDF. |
| M |Không. Doc1 có thể PASS theo approved treatment; Doc2 cần missing-condition investigation.0 amount không thay tax code/reason/access evidence. |
| N |Tra original billing/FI, payer mapping, payment/clearing/bank facts và customer entitlement. PDF edit không sửa receivable; cash thật không tự phải hủy vì payer sai. |

### 17.1. Giải thích bài A bằng signed values

~~~text
Commercial active values:
+2.000.000 base
−200.000 trade discount
+100.000 freight
=1.900.000 net.

Tax:
1.900.000×10%=190.000.

Customer payable:
1.900.000+190.000=2.090.000.
~~~

Subtotal chỉ trình bày kết quả1.900.000. Statistical cost 1.200.000 thuộc phân tích cost, không là charge.

Nếu report cộng base 2.000.000, discount−200.000, freight 100.000, subtotal 1.900.000, tax 190.000 và cost 1.200.000 sẽ ra5.190.000; đó là SUM các đại lượng khác semantics, không là invoice gross.

### 17.2. Giải thích bài C theo causal chain

~~~text
Discount inactive → net tăng200.000.
Tax base tăng200.000 → tax tăng20.000.
Gross tăng220.000.
~~~

Tax 210.000 không tự là tax configuration error trong clone vì actual taxable base 2.100.000. Root question là discount inactive có đúng requirement không.

Nếu requirement main yêu cầu discount active, investigate exclusion/requirement/manual/pricing-copy behavior. Không đổi approved tax rate để tổng quay lại2.090.000.

### 17.3. Giải thích bài H theo date chain

~~~text
Billing date
→ additional/fixed value-date determination theo supported setup
→ actual baseline
→ term branch/days/fixed-day/month rules
→ net/cash-discount due dates.
~~~

Main đơn giản bỏ các adjustments, nên billing date bằng baseline. VALUE224 có explicit fixed baseline, nên không dùng date equality của main.

### 17.4. Giải thích bài K theo grain

24 rows không là24 invoices. Header gross là một measure tại billing document level; pricing rows và partner functions chỉ là details.

Report có thể trình bày detail24 rows nhưng không SUM parent gross trên từng row. Một cách là aggregate header totals trước, hoặc render header measure một lần theo unique key. Chọn method phù hợp report, không dùng DISTINCT amount như universal fix vì hai invoices khác có thể cùng gross.

## 18. Các ca mở rộng cần thiết kế riêng

### 18.1. Partial billing và fixed charge

Clone PART224 order10 EA được bill6 rồi4; business fixed freight 100.000 cho toàn order. Cần xác định:

~~~text
Freight bill lần đầu toàn100.000 hay allocate60.000/40.000?
Discount base/scale dùng order10 hay invoice portions?
Tax base từng invoice và rounding?
Already-billed charge tracking và residual?
Cancellation/rebill một phần có nhân freight không?
~~~

Bài không áp main charge100.000 cho mỗi invoice nếu requirement chỉ charge một lần. Expected tổng freight across targets phải được chốt.

### 18.2. Multiple tax rates

Nếu invoice có items chịu rates khác, giữ tax code/base/rate/amount từng item hoặc tax group. Không dùng average rate để suy legal classification.

Header total tax bằng sum theo supported rounding groups, không nhất thiết một header net×một rate. Tax owner chốt treatment từng item.

### 18.3. Multicurrency

Clone FX224 cần dữ liệu riêng:

- Document currency và condition currency.
- Exchange-rate type/date/rate và conversion direction.
- FI local/group currencies.
- Price conversion versus accounting conversion.
- Rounding và exchange differences khi settlement.

Không lấy một rate “hiện tại” từ bên ngoài để thay document rate lịch sử. Bài không yêu cầu currency market lookup vì fixture một currency và rates là configuration facts.

### 18.4. Tax-inclusive price

Nếu price agreed inclusive tax, không cộng tax thêm như main exclusive price. Cần pricing procedure tách net/tax từ gross và rounding đúng.

Ví dụ số học độc lập gross 1.100.000 với approved tax 10% inclusive có net 1.000.000 và tax 100.000 khi không có charges khác. Không dùng phép chia đó cho mọi multi-tax/country formula.

Cần chứng minh rate inclusive flag/formula và output representation, không chỉ total giống agreement.

### 18.5. Withholding và deductions

Withholding tax hoặc customer deductions có accounting timing/base riêng; không trừ vào output tax hoặc trade discount tùy ý.

Nếu scope có, ghi tax types, business partner data, invoice/payment treatment và FI postings. Main không withholding, nên AR 2.090.000 không được giảm vì một assumption mới.

### 18.6. Installment terms

Terms có thể phân invoice thành nhiều AR items/dates. Aggregate AR vẫn cần khớp gross theo scope nhưng due schedule khác một date.

Kiểm percentages/amounts/rounding, baseline, each item due và clearing. Không dùng một header due date để kết luận toàn receivable overdue hoặc paid.

### 18.7. Head-office/branch hoặc alternative payer

Billing payer và FI account mapping có thể có supported business rules. Chốt organizational relationship và expected customer items trước test.

Không auto-fail ID khác nếu mapping hợp lệ; cũng không auto-pass vì tên company gần giống. Evidence cần exact mapping và business authority.

### 18.8. Credit memo với invoice reference

Credit terms/tax dates/pricing signs có thể tham chiếu original invoice. Nối references và accounting effect để không dùng current master/rate sai context.

Nếu credit không reference invoice, rules có thể khác. Không áp main net 30 dates hoặc tax 10% cho mọi credit.

### 18.9. Revenue-accounting integration

Net pricing1.900.000 là invoice commercial net trong main. Nếu process có deferred/event-based/revenue-accounting integration, recognized revenue có thể khác invoice posting timing.

Dựng bridge riêng giữa billing, contract/performance events và revenue postings. Không gọi gross 2.090.000 hoặc net 1.900.000 là recognized revenue universal.

### 18.10. Mass correction

Nếu nhiều invoices bị sai condition record/tax data/payer default, cần impacted-population query theo keys/date/status và controlled correction plan.

Không sửa một master rồi nói mọi old documents đã corrected. Đối chiếu existing documents, posted/cleared/output states và exceptions; owner xác nhận action scope.

Bài chỉ cung cấp phương pháp phân tích một fixture. Mass changes/publishing/customer communications là tasks riêng, không tự thực hiện từ một test discrepancy.

## 19. Triage nhanh và handoff

### 19.1. Ma trận triệu chứng

| Triệu chứng | Kiểm trước | Hướng tiếp theo |
|---|---|---|
| Base value gấp100 |Pricing unit/UoM/conversion |Sửa source/rule đúng context |
| Discount thấy nhưng net không giảm |Active/statistical/exclusion/requirements |Giải thích condition status |
| Net đúng, gross sai |Tax base/rate/code/rounding |Tax derivation và FI tax check |
| Freight bị charge hai lần |Header/item/partial-target allocation |Tổng source→targets |
| Invoice khác order |Pricing type/dates/manual/scale |Expected agreement trước root cause |
| Tax 0 không rõ lý do |Active code/classification/access |Phân biệt valid zero và missing condition |
| Gross đúng, AR sai customer |Payer origin/FI mapping |Correction party/account |
| Terms key đúng, due khác |Baseline/fixed value/day-limit branch |SD/FI date chain |
| PDF due sai, FI đúng |Output version/mapping |Output correction |
| Invoice saved, AR chưa có |FI status/target/log |Reprocess original, no duplicate create |
| Cash discount nhầm trade discount |Condition versus settlement terms/base |Tách invoice và payment bridge |
| Report gross nhân nhiều lần |Condition/partner joins |Chỉnh grain/aggregation |
| ERP/external tax lệch |Event/version/cutoff/target |Reconcile rồi reprocess supported |
| Invoice canceled nhưng payment còn |Cash/clearing facts |FI allocation/refund decision |
| Master đúng nhưng old invoice sai |Copied data/history/redetermination |Document correction theo status |

### 19.2. Câu hỏi trước khi sửa

~~~text
Expected đến từ agreement/config/tax owner nào?
Actual thuộc source, billing, FI hay output?
Đang so cùng quantity/UoM/currency/date/cutoff chưa?
Condition active/statistical/subtotal có bị hiểu sai không?
Partner và payment baseline origin đã biết chưa?
Document đã saved/posted/sent/cleared tới đâu?
Action proposed sẽ sửa origin hay chỉ che display?
Có risk duplicate khi retry/rebill không?
Readback nào sẽ chứng minh final state đúng?
~~~

Nếu không biết invoice đã posted hay chưa, chưa đủ cơ sở tạo lại. Nếu không biết tax facts, chưa đủ cơ sở đổi tax rate.

### 19.3. Handoff ngắn có thể hành động

~~~text
Issue:
Invoice BR224 gross đúng nhưng payer sai.

Observed:
BillingID/item, payer actual, FI customer actual,
amount/currency và posting/output/clearing state.

Expected:
PY224 theo source agreement và approved mapping.

Evidence:
Partner origin, copy/source data, billing→FI references.

Unknown:
Chưa xác minh specific rule hoặc external acceptance.

Request:
Owner kiểm/correct đúng object theo status;
không thay PDF hoặc post journal rời để che discrepancy.

Final readback:
Billing/party/account chain, amounts,
terms/baseline và outputs theo correction scope.
~~~

Handoff không cần kể mọi tool step. Nó cần exact business effect, evidence và next owner.

## 20. Acceptance và kết quả cần bàn giao

### 20.1. Main BR224 đạt khi

- Base price, pricing unit/UoM và active discount/freight đúng.
- Net 1.900.000 được giải thích từ conditions, không double count subtotal/cost.
- Tax facts/code/base/rate/amount được xác minh theo fixture, amount 190.000.
- Gross 2.090.000 đúng và FI customer debit khớp scope.
- PayerPY224, bill-toBT224 và other partners đúng meanings/effective levels.
- TermsZN30, baseline 2027-01-10 và due 2027-02-09 được đọc từ FI.
- Output/source/FI amounts và recipient/version khớp requirement.
- No payment trong main; không suy cash received từ invoice.
- Không có duplicate targets/postings hoặc unresolved messages ngoài dự kiến.
- Mỗi phần pricing/tax/terms/payer có evidence riêng.

Chỉ gross đúng chưa đủ pass. Wrong payer, wrong tax reporting code hoặc wrong due date đều là material deviations của bài.

### 20.2. Bàn giao cuối

~~~text
Scope và product/release:
Source→billing→FI IDs:
Approved pricing/tax/payment/partner assumptions:
Condition ledger và origin:
Net/tax/gross/AR bridge:
Payer/bill-to và FI mapping:
Terms/baseline/due-date chain:
Output/eDocument/payment scope:
Tests actual/pass/fail/blocked/not-run:
Root cause confirmed và hypotheses còn lại:
Correction/owner/next action:
Evidence index và cutoff:
~~~

Không ghi external-tax/installment/cash-discount branch PASS nếu chưa chạy. Main expected values chỉ là fixture, không là chứng nhận tenant.

### 20.3. Năng lực sau bài

Người học cần đi từ một con số invoice đến dữ kiện tạo ra nó, rồi đi tiếp đến party/account và due dates. Khi discrepancy xuất hiện, xác định đúng layer giúp chọn correction có thể kiểm chứng và tránh sửa một phần làm sai phần khác.

Một lời giải đầy đủ trả lời được:quantity/rate/base nào tạo net, tax facts nào tạo tax, partner nào giữ receivable, rule/date nào tạo hạn trả và documents nào chứng minh kết quả.

## 21. Nguồn tham khảo

Các nguồn hỗ trợ behavior SAP; expected tax treatment của giao dịch thật phải do owner xác nhận đúng jurisdiction/process.

1. [Data from Master Records — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/b964b65334e6b54ce10000000a174cb4.html?q=Change+Billing+documents): defaults từ partner/product data vào sales documents.
2. [Functional Details: Manage Billing Documents — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html): pricing elements, partners và billing details.
3. [Pricing — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e86fb6535fe6b74ce10000000a174cb4.html?advAll=Returns+and+CBAR+Process+): copy/redetermination behavior của pricing types.
4. [KBA 3308072 — SAP Support](https://userapps.support.sap.com/sap/support/knowledge/en/3308072): output-tax determination trong Sales Billing.
5. [Analyzing the Determination of Taxes — SAP Learning](https://learning.sap.com/courses/configuring-pricing-in-sap-s-4hana-sales/analyzing-the-determination-of-taxes_bc2ea09a-670d-4fb5-8866-11c17e698e39): criteria và partner/classification context.
6. [Configuring Payment Terms and Cash Discounts — SAP Learning](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/configuring-payment-terms-and-cash-discounts): terms, baseline và discount rules.
7. [Terms of Payment (Accounts Receivable) — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/4e4bd953189a424de10000000a174cb4.html): AR terms và discount/net-date fields.
8. [KBA 3734647 — SAP Support](https://userapps.support.sap.com/sap/support/knowledge/en/3734647): baseline determination phía Sales Billing.
9. [KBA 3792481 — SAP Support](https://userapps.support.sap.com/sap/support/knowledge/en/3792481): fixed value date và due date trên billing output.

BR224, các condition aliases, rates, dates, amounts, clones và tests là dữ liệu minh họa. Khi thực hành, điền actual documents/configuration của lab và evidence; không coi bảng expected là execution result hoặc quy tắc thuế áp dụng chung.
