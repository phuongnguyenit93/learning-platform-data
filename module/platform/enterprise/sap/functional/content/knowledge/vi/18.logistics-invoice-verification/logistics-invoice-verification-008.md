# Kiểm tra tác động của hóa đơn đến tồn kho, chênh lệch giá và công nợ

Cùng một invoice cao hơn PO 1.000.000 có thể làm tăng inventory, ghi vào price difference hoặc chia giữa hai nơi. Supplier payable vẫn được ghi theo invoice hợp lệ. Không thể kết luận bằng một câu “invoice tăng giá nên tồn kho tăng hết”.

Mục tiêu của bài là **kiểm riêng physical quantity, inventory value, price differences, GR/IR và supplier payable**, rồi nối chúng về source documents. Nội dung thuộc SAP Functional, kết nối mua hàng, kho, FI/AP, controlling và valuation.

Case IV08 là dữ liệu giả lập tự chứa. Mã tổ chức, vật tư, accounts, ngày và điều kiện phải map vào môi trường thử; không phải dữ liệu tenant đã thực thi. Bài không yêu cầu gửi chứng từ hoặc thanh toán thật.

## 1. Năm chỉ tiêu phải tách

| Chỉ tiêu | Câu hỏi |
| --- | --- |
| Physical stock quantity | Invoice có làm nhận/xuất vật tư thật không? |
| Inventory value | Bao nhiêu value đã được ghi trên material valuation/inventory account? |
| Price difference | Chênh lệch nào không vào inventory hoặc được phân loại theo process? |
| GR/IR | Giá trị nhận và invoice được đối ứng/clearing tới đâu? |
| Supplier payable | Creditor nào được ghi bao nhiêu, trong currency nào và trạng thái gì? |

Trong luồng invoice thông thường của bài, invoice cập nhật invoiced quantity/history nhưng không tự post một goods receipt. Quantity scope ở invoice không được cộng vào physical stock như lượng nhận mới.

Cùng quantity tồn có thể có value khác. Cùng AP amount có thể đi cùng inventory/PRD split khác. GR/IR net 0 không chứng minh invoice đã thanh toán hoặc được duyệt đúng.

### 1.1. Một dòng inventory, không phải toàn invoice

Nếu invoice net 11.000.000 gồm:

~~~text
GR/IR debit 10.000.000.
Inventory debit 200.000.
PRD debit 800.000.
AP credit 11.000.000.
~~~

Inventory effect của invoice là 200.000, không phải 11.000.000. GR/IR là phần đối ứng receipt đã ghi, còn PRD là phần khác biệt theo valuation.

Không cộng toàn invoice vào stock value sau GR vì sẽ ghi nhận chi phí mua hai lần.

### 1.2. Posted không đồng nghĩa paid

SAP phân biệt vendor account posting với payment: payable được ghi ở invoice, payment do FI xử lý riêng. Inventory/GRIR/tax/difference accounts có vai trò khác nhau. [Important Accounts for Invoice Verification — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/2d70b6531de6b64ce10000000a174cb4.html).

Một invoice posted-payment-blocked vẫn có accounting effects. Draft/parked không được coi như full posted invoice chỉ vì app cho xem proposal.

## 2. Điều kiện đầu vào quyết định expected

### 2.1. Checklist trước khi tính

~~~text
Company/plant/valuation area:
Material/valuation type:
Price control S/V:
Standard/MAP và price unit:
PO price/conditions/currency:
GR quantity/value và invoice sequence:
Stock quantity/value ngay trước IR:
Invoice quantity/net/tax/gross:
GR-based hay PO-based IV:
Account assignment/special stock:
Ledger/currency/valuation view:
Actual Costing/closing status:
Prior invoices/credits/subsequent adjustments:
Cutoff và entry timestamp:
~~~

Không dùng current stock hôm sau để suy coverage lúc invoice đã post. Không lấy một material ID ở plant khác rồi dùng price/class của plant hiện tại.

### 2.2. Standard price S

Với material S trong luồng stock đơn giản, receipt định giá theo standard; chênh PO/standard hoặc invoice/clearing có thể vào price difference account. Invoice không tự đổi standard price.

SAP mô tả fixed-price valuation và price variance postings của S. [Posting Price Variances — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/5a70b6531de6b64ce10000000a174cb4.html).

Không ghi inventory theo invoice unit price chỉ vì invoice đã được chấp nhận. Nếu có price change hoặc closing thật, đó là event riêng cần source/reference.

### 2.3. Moving average price V

MAP được giải thích bằng total valuation value/valuation quantity trong context phù hợp. GR, IR variance hoặc settlement có thể làm price/value thay đổi.

Với đủ stock coverage, invoice price variance có thể vào stock. Nếu stock thấp hơn quantity invoice theo điều kiện liên quan, phần variance cho stock còn lại vào inventory, phần khác vào price difference.

SAP mô tả GR/IR sequence, S/V và stock-coverage treatment. [Invoices for Purchase Orders — SAP Help](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/be5eb6531de6b64ce10000000a174cb4.html).

Không khẳng định V không bao giờ có PRD. Cũng không coi V là phương pháp tự hồi tố mọi consumption trước invoice.

### 2.4. Stock coverage không phải physical lot genealogy

Nếu valuation quantity đủ cho invoice, không có nghĩa chính lô receipt đang invoice vẫn nằm nguyên trong kho. Coverage là điều kiện valuation theo scope hệ thống kiểm.

Batch/serial trace trả lời nguồn/đơn vị vật lý; valuation scope có thể khác. Giữ hai đường evidence nếu cả identity và amount đều là mục tiêu.

### 2.5. Account determination khác valuation calculation

Expected cần hai phần:

~~~text
Amount và split được tính như thế nào?
Mỗi phần chọn G/L/cost object nào?
~~~

BSX, WRX, PRD và các modifiers/dimensions liên quan giúp chọn accounts. Số tiền còn phụ thuộc source, price control, price unit, stock và currency. G/L đúng nhưng amount sai vẫn FAIL; amount cân nhưng account sai cũng FAIL.

Supplier reconciliation account theo master/FI không được thay bằng inventory hoặc WRX mapping.

## 3. Thứ tự GR–IR và history

### 3.1. GR trước invoice

Receipt ghi lượng và value theo process. Invoice sau đối ứng GR/IR, ghi payable và phân bổ variance theo valuation.

Không dùng invoice date làm receipt date. Không đổi original GR value trên export vì invoice price khác; cần giữ historical posting và adjustment effect.

### 3.2. Invoice trước GR

PO-based scenario có thể cho invoice trước receipt. Khi đó GR/IR và valuation timing khác. GR-based IV có prerequisite source GR phù hợp; không dùng invoice-before-GR branch để nghiệm thu mọi mode.

Nếu invoice-before-GR được phép, payable có thể đã có dù stock 0. Không tạo physical stock từ invoice để làm bridge đẹp.

### 3.3. Partial receipt/invoice

GR 100 và IR 50 không cần GR/IR 0. Partial invoice chỉ đối ứng scope được invoice; phần received-uninvoiced còn lại có balance giải thích được.

Quantity variance và price variance là hai phép kiểm khác nhau. Một invoice vượt receipt có thể tạo block/error tùy controls; không dùng bút toán giả định posted nếu action thực tế bị chặn trước commit.

### 3.4. Điều chỉnh và reversals

Credit memo, subsequent debit/credit, cancellation hoặc material return có source/update behavior riêng. Chúng có thể đổi AP/value/quantity history khác nhau.

Không gộp tất cả amount âm thành “giảm inventory”. Phải đọc transaction type, quantity effect và source history.

## 4. Case IV08: tổ chức và baseline

### 4.1. Dữ kiện chung

Không có PRACTICE_CONTEXT riêng được cung cấp. Mọi branch độc lập trừ khi ghi rõ sequence.

| Dữ kiện | Giá trị |
| --- | --- |
| Company/plant | C808/P808 |
| Supplier/invoicing party | SUP-I08, cùng nhau trong fixture |
| Materials | MAT-V08 và MAT-S08 |
| Currency/UoM | VND/EA |
| Price unit | 1 EA |
| PO | 100 EA ×100.000 = 10.000.000 |
| Opening trước GR | 0 |
| GR | 100 EA/value 10.000.000 theo PO, trừ S branch |
| Invoice chính | 100 EA ×110.000 = 11.000.000 |
| Tax/FX/freight/discount | Không xét ở main branches |
| Special stock/split valuation | Không có |
| Actual Costing/price change | Chưa có trong main branches |
| Other events | Không có ngoài branch |
| Payment | Chưa có |

Account labels:

- INV: inventory.
- CONS: consumption theo cost object.
- PRD: price difference.
- GRIR: clearing GR/IR.
- AP: supplier payable.

Labels không phải số G/L chuẩn. Map master/account determination và supplier account trong sandbox. Ledger/currency/valuation view được chốt cho mọi readback của từng branch.

### 4.2. Roles

| Nhãn | Trách nhiệm |
| --- | --- |
| BUY-I08 | PO/price/conditions/units |
| WH-I08 | GR/GI thực tế |
| AP-I08 | Invoice/credit và source allocation |
| MD-I08 | Material valuation master |
| FI-I08 | G/L/AP/clearing |
| CTRL-I08 | Consumption, PRD và valuation analysis |
| REL-I08 | Approval/release theo policy |
| AUD-I08 | Đối chiếu evidence |

Không dùng technical admin để đại diện mọi role. App/transaction và quyền được map theo release, không giả định có cùng UI trên mọi system.

### 4.3. Các branches chính

| Branch | Material/stock tại invoice |
| --- | --- |
| V-FULL | V, chưa issue, stock 100 |
| V-LOW | V, issue80 trước invoice, stock 20 |
| V-ZERO | V, issue100 trước invoice, stock 0 |
| V-DOWN | V, stock 20, invoice 90.000 thay 110.000 |
| S-LOW | S 90.000, GR theo PO 100.000, issue80 |
| PARTIAL | V, GR 100, invoice 50 ở 110.000, stock còn đủ |
| IR-FIRST | Invoice trước GR trong PO-based fixture |
| TAX/UDC | Extensions với điều kiện riêng |

Không cộng PRD/AP của các branches với nhau. Không dùng kết quả của S branch để đổi expected V khi stock quantity giống.

## 5. V-FULL: invoice variance vào inventory

### 5.1. Sau GR

~~~text
GR 100 EA ×100.000 = 10.000.000.

Nợ INV: 10.000.000
    Có GRIR: 10.000.000

Stock 100 EA/value 10.000.000.
MAP 100.000/EA.
AP 0.
~~~

### 5.2. Invoice

~~~text
Invoice 100 × 110.000 = 11.000.000.
GRIR scope 10.000.000.
Variance 1.000.000.
Coverage đủ theo fixture.

Nợ GRIR: 10.000.000
Nợ INV: 1.000.000
    Có AP: 11.000.000
~~~

### 5.3. Closing

~~~text
Physical stock 100 EA.
Inventory value 11.000.000.
MAP 110.000/EA.
GRIR 0.
PRD 0 trong fixture.
AP credit 11.000.000 trước payment.
~~~

Invoice quantity 100 không làm stock thành 200. Inventory delta1.000.000 không cần GR vật lý mới.

Một report chỉ lấy material movements của GR sẽ thấy 10.000.000; cần invoice value effect để giải thích inventory 11.000.000.

## 6. V-LOW: invoice sau khi đã tiêu dùng phần lớn

### 6.1. Sequence riêng

Từ GR 100 EA, value 10.000.000 của MAT-V08:

- Issue 80 EA trước invoice, MAP lúc issue là 100.000.
- Stock trước IR: 20 EA, value 2.000.000.
- Invoice 100 EA, giá 110.000.
- Không có events khác.

GI:

~~~text
Nợ CONS: 8.000.000
    Có INV: 8.000.000
~~~

Invoice variance là 1.000.000 cho 100 EA. Fixture có coverage 20/100:

~~~text
Inventory portion: 1.000.000 × 20/100 = 200.000.
PRD portion: 800.000.

Nợ GRIR: 10.000.000
Nợ INV: 200.000
Nợ PRD: 800.000
    Có AP: 11.000.000
~~~

### 6.2. Expected cuối

| Chỉ tiêu | Expected |
|---|---:|
| Physical stock | 20 EA |
| Inventory value | 2.200.000 |
| MAP | 110.000/EA |
| Consumption lịch sử | 8.000.000 |
| PRD debit | 800.000 |
| GRIR | 0 |
| AP credit | 11.000.000 |

Không tự sửa GI 80 từ 8.000.000 thành 8.800.000. Trong branch chưa có closing/revaluation, invoice không viết lại original issue. Phần 800.000 nằm ở PRD, cần source riêng nếu sau này được phân bổ lại theo process.

### 6.3. Bridge chi phí

~~~text
Inventory 2.200.000
+ consumption 8.000.000
+ PRD 800.000
= supplier invoice 11.000.000.
~~~

Đây là fixture không có tax/FX/opening. PRD không phải payable mới ngoài AP 11.000.000. Không cộng AP và PRD để nói supplier được nhận 11.800.000.

## 7. V-ZERO và V-DOWN

### 7.1. V-ZERO

Clone độc lập:

- GR 100, value 10.000.000.
- Issue 100, value 10.000.000.
- Stock 0, value 0 trước invoice.
- IR 100 × 110.000 = 11.000.000.

Expected fixture:

~~~text
Nợ GRIR: 10.000.000
Nợ PRD: 1.000.000
    Có AP: 11.000.000

Stock 0, value 0.
Consumption 10.000.000.
PRD debit 1.000.000.
GRIR 0.
~~~

Không tạo tồn quantity 1 để có nơi ghi variance. Khi quantity bằng 0, MAP display không tự chứng minh mọi điều kiện valuation đều hợp lệ; cần đọc actual valuation và error conditions.

### 7.2. V-DOWN: invoice thấp hơn PO

Clone LOW trước IR:

- Stock 20, value 2.000.000 sau issue 80.
- Invoice 100 × 90.000 = 9.000.000.
- GRIR credit 10.000.000 trước IR.
- Variance −1.000.000.

Fixture split:

~~~text
Nợ GRIR: 10.000.000
    Có INV: 200.000
    Có PRD: 800.000
    Có AP: 9.000.000
~~~

Expected:

~~~text
Stock 20 EA, value 1.800.000.
MAP 90.000/EA.
Consumption 8.000.000.
PRD credit 800.000.
GRIR 0.
AP credit 9.000.000.
~~~

Price difference có thể là credit, không luôn là expense debit. Tài khoản debit/credit có thể được cấu hình khác; kiểm G/L thật theo rules.

### 7.3. Negative-value validation

Một credit/variance lớn có thể làm proposed valuation không hợp lệ. Phải kiểm source amount, price unit, stock và cumulative history; không tăng MAP thủ công để đẩy invoice qua.

Case DOWN dùng số liệu không tạo value âm. Không áp phép chia giản lược khi tenant có other events, negative stock hoặc special valuation.

## 8. S-LOW: standard giữ stock price, variances vào PRD

### 8.1. Dữ kiện độc lập

- MAT-S08, S 90.000/EA.
- PO 100 × 100.000 = 10.000.000.
- GR 100, issue 80 trước IR.
- IR 100 × 110.000 = 11.000.000.
- Không có closing/price change/tax.

### 8.2. GR

~~~text
Nợ INV: 9.000.000
Nợ PRD: 1.000.000
    Có GRIR: 10.000.000
~~~

Stock 100, value 9.000.000. Chênh lệch PO/standard 1.000.000 đã có từ GR; không chờ IR mới tạo toàn bộ difference.

### 8.3. Issue

~~~text
Nợ CONS: 7.200.000
    Có INV: 7.200.000
~~~

Stock 20, value 1.800.000. Standard vẫn là 90.000.

### 8.4. Invoice

~~~text
Nợ GRIR: 10.000.000
Nợ PRD: 1.000.000
    Có AP: 11.000.000
~~~

Invoice effect lên inventory là 0 trong fixture; PRD tăng thêm 1.000.000. PRD cumulative 2.000.000 gồm GR và IR, không chỉ variance của invoice.

### 8.5. Bridge cuối

~~~text
Inventory 1.800.000
+ consumption 7.200.000
+ PRD 2.000.000
= 11.000.000.
~~~

Không đổi standard 90.000 thành 110.000 vì invoice đã được chấp nhận. Nếu price release/closing thật được làm, giữ source/postings riêng.

### 8.6. So các branches tại cùng invoice net

| Branch | Stock EA | Inventory | Consumption | PRD net debit | AP credit |
|---|---:|---:|---:|---:|---:|
| V-FULL | 100 | 11.000.000 | 0 | 0 | 11.000.000 |
| V-LOW | 20 | 2.200.000 | 8.000.000 | 800.000 | 11.000.000 |
| V-ZERO | 0 | 0 | 10.000.000 | 1.000.000 | 11.000.000 |
| S-LOW | 20 | 1.800.000 | 7.200.000 | 2.000.000 | 11.000.000 |

Mỗi hàng độc lập. AP giống nhau không buộc inventory/PRD giống nhau. Quantity 20 giống ở V-LOW và S-LOW nhưng valuation khác có giải thích.

## 9. PARTIAL: nhận đủ, invoice một phần

### 9.1. Dữ kiện

Clone V-FULL sau GR, chưa issue:

- Stock 100, value 10.000.000.
- Invoice 50 EA × 110.000 = 5.500.000.
- GRIR basis cho 50 EA là 5.000.000.
- Coverage đủ; không có invoice khác.

Expected:

~~~text
Nợ GRIR: 5.000.000
Nợ INV: 500.000
    Có AP: 5.500.000
~~~

### 9.2. Closing

~~~text
Stock 100 EA, value 10.500.000.
MAP 105.000/EA.
Net received 100.
Net invoiced 50.
GRIR credit 5.000.000.
AP credit 5.500.000.
~~~

GRIR credit là received-uninvoiced portion, không phải lỗi cần ép về 0. Stock không còn 50 chỉ vì invoice 50; cũng không thêm 50 để ra 150.

Không lấy MAP 105.000 nhân invoice quantity 50 để giải thích AP 5.500.000. MAP là total valuation result; invoice unit price 110.000 là source thương mại.

### 9.3. Allocation và receipt references

Nếu có nhiều GR/price bases, invoice 50 cần đúng PO/GR allocation theo mode. Không gán toàn bộ variance tới receipt mới nhất chỉ vì cùng material.

Quantity/amount proposals là đầu vào kiểm tra, không tự chứng minh actual supplier invoice đúng.

## 10. IR-FIRST: payable có trước physical stock

### 10.1. Fixture PO-based

Clone S 100.000, PO 100 EA × 100.000. Chưa GR; scenario và controls cho phép invoice 100 EA giá 110.000 trước receipt. Không có tax/FX.

Invoice trước:

~~~text
Nợ GRIR: 11.000.000
    Có AP: 11.000.000
Stock 0.
~~~

Receipt 100 EA sau đó:

~~~text
Nợ INV: 10.000.000
Nợ PRD: 1.000.000
    Có GRIR: 11.000.000
~~~

Sau sequence: stock 100, value 10.000.000, PRD debit 1.000.000, GRIR 0 và AP credit 11.000.000.

### 10.2. MAP extension

Với clone V không có events khác, source invoice trước có thể làm GR được định giá theo invoice cho phần đã invoice. Dữ kiện tương đương có inventory 11.000.000 sau receipt, không có PRD 1.000.000 của S.

Đây là sequence khác GR-before-IR. Chốt mode/conditions và actual source amounts; không copy bút toán từ branch khác chỉ theo movement number.

GR-based chưa có GR không được giả định cho phép posted invoice như fixture này.

## 11. Tax, freight, FX và tiêu dùng

### 11.1. TAX: không đưa toàn gross vào inventory

Branch riêng từ V-FULL, giả định thuế đầu vào được khấu trừ tách riêng 10% trên net 11.000.000. Đây là giả định số học của lab, không khẳng định thuế suất hoặc điều kiện pháp lý thực tế.

~~~text
Net invoice 11.000.000.
Tax 1.100.000.
Gross/AP 12.100.000.

Nợ GRIR: 10.000.000
Nợ INV: 1.000.000
Nợ input-tax account: 1.100.000
    Có AP: 12.100.000
~~~

Inventory ending 11.000.000, không phải 12.100.000 trong fixture. Nonrecoverable tax có thể được xử lý khác; cần tax procedure/configuration riêng.

Khi thực hành, dùng tax code thử đúng scope và expected được xác nhận. Không lấy tỷ lệ trong bài áp vào nghiệp vụ thật.

### 11.2. Unplanned delivery costs

Nếu company cấu hình phân bổ unplanned costs vào invoice items, các phần được xử lý theo price variance và valuation. Nếu cấu hình separate G/L, total có thể vào account riêng.

SAP Learning mô tả hai hướng và transaction UPF khi dùng separate account. [Entering Delivery Costs — SAP Learning](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-delivery-costs-1).

Freight 300.000 không mặc định luôn capitalized hoặc luôn vào PRD. Ghi settings, allocation basis, materials/coverage và actual lines.

Planned delivery costs có conditions/accrual/clearing riêng. Không dùng GRIR goods thay freight clearing khi source process khác.

### 11.3. Foreign currency

Giữ document currency, company/group currencies, ledger và exchange-rate dates. FX difference không tự là price variance do đơn giá.

Không quy đổi invoice cũ bằng tỷ giá hôm nay để kết luận inventory sai. Main case VND bỏ FX; extension cần values/dates và calculation riêng.

### 11.4. Account-assigned PO/services

PO mua trực tiếp cho cost center/order/asset hoặc service có thể làm invoice tác động expense/cost object thay vì own inventory. Valuated/nonvaluated GR và acceptance model quyết định thời điểm.

Không đưa expense invoice vào inventory chỉ vì có material number. Chốt account assignment, GR/SES state, source G/L và controls trước test.

## 12. Công nợ, block, release và payment

### 12.1. Đọc creditor và gross amount

Invoice header cần đúng company, supplier/invoicing party, reference, date, currency, net/tax/gross và payment terms. Supplier giao hàng, invoicing party và payee có thể khác theo master/partner setup.

Bút toán AP đúng amount nhưng sai creditor vẫn là FAIL. Không sửa GR hoặc inventory account để chữa sai supplier account.

Main case không thuế nên net bằng gross. Branch TAX có AP 12.100.000, cần bridge tax 1.100.000 khi so với material cost 11.000.000.

### 12.2. Posted-payment-blocked

Invoice có price/quantity/quality variance có thể được post nhưng khóa payment theo controls. Khi đó inventory/PRD/GRIR/AP đã có tác động theo actual posting; block không làm liability biến mất.

Phải đọc:

~~~text
Invoice posting status:
Accounting document:
Item blocking reasons:
Header/AP payment block:
Workflow/release history:
Net/tax/gross và creditor:
~~~

Không bỏ payment-blocked invoice khỏi AP reconciliation. Không coi parked vendor preview là full accounting đã post.

### 12.3. Release chưa phải paid

Sau release, AP vẫn tồn tại cho tới payment/clearing phù hợp. Due date, payment method, supplier hold và payment parameters có thể còn ảnh hưởng eligibility.

Bài chỉ yêu cầu read-only/proposal trong môi trường thử nếu nằm trong scope. Không chạy payment medium hoặc ngân hàng thật để chứng minh invoice effect.

Nếu có credit sau payment, supplier credit balance không tự là cash refund. Giữ payment/offset/refund process riêng.

## 13. Credit, subsequent adjustment và reversal

### 13.1. Value-only adjustment

Subsequent debit/credit đổi invoice value của quantity đã invoice, không tạo physical stock. Inventory hoặc PRD/GRIR destination còn phụ thuộc source và valuation.

Nếu branch V-LOW có thêm subsequent debit, phải chốt stock tại lúc adjustment, không dùng coverage của invoice gốc. Có thể đã có issue mới giữa hai events.

Quantity scope của adjustment không được report như invoice quantity mới.

### 13.2. Quantity credit và return

Credit quantity có thể giảm net invoice quantity mà không làm physical stock đổi, ví dụ sửa over-invoice. Physical return cần material movement riêng.

Nếu GR 100/IR 100 rồi return10, inventory giảm theo return. AP không tự giảm nếu invoice credit chưa post. Đừng lấy credit amount làm bằng chứng hàng đã rời kho.

### 13.3. Cancellation

Invoice cancellation giữ original/cancellation references; physical GR không tự bị hủy theo.

MAP stock coverage có thể khác thời điểm posting gốc. Vì vậy, cancellation không được kiểm bằng yêu cầu mọi FI line phải đảo đúng cùng account trong mọi scenario.

Source amount/quantity, inventory/PRD/GRIR/AP net và clearing cần đọc lại. Không dùng journal FI trực tiếp để thay một LIV cancellation mà làm mất MM history.

### 13.4. Không sửa giá để né validation

Nếu invoice làm MAP/value không hợp lệ, xác minh source price unit, quantity, GR value và prior adjustments. Không tăng material price thủ công chỉ để post được.

Nếu source GR hoặc invoice sai, owner chọn supported correction phù hợp dependencies/kỳ. Giữ evidence trước sửa và tránh duplicate khi repost.

## 14. Material Ledger và period-end

### 14.1. Preliminary khác actual sau closing

Các branches chính chưa có Actual Costing closing. Consumption đã post và PRD còn ở accounts theo fixture là checkpoint trước closing.

Có Material Ledger không tự nghĩa đã chạy Actual Costing hoặc đã phân bổ mọi variance. Ghi price determination, run status, ledger/currency và valuation view.

SAP mô tả Material Price Analysis theo valued transactions, price history/price determination structure và trạng thái Actual Costing; actual prices chỉ có sau process tương ứng. [Material Price Analysis — SAP Help](https://help.sap.com/docs/PRODUCT_ID/7f47a6d9441c46ac86c96fd27f6015f0/a787d353c6244308e10000000a174cb4.html).

### 14.2. Không sửa historical GI bằng giá hiện tại

Trong V-LOW, original GI 80 là 8.000.000. Sau invoice MAP 110.000 không cho phép report tự thay GI thành 8.800.000.

Nếu closing revalues consumption, cần closing source riêng và bridge:

~~~text
Original consumption:
Closing consumption adjustment:
Post-close consumption:
Inventory adjustment:
PRD/differences allocated hoặc remaining:
Run/documents/ledger/currency:
~~~

Không cộng cả original variance và closing allocation nếu report đã net chúng. Một run calculated/test chưa phải posted effect.

### 14.3. Price analysis và G/L

Price analysis cho material/plant/period; G/L account có thể gồm nhiều materials/areas và FI-origin entries. So đúng population trước khi kết luận.

Nếu query một material mà account có nhiều materials, không gán phần còn lại vào rounding. Nếu manual journal vào inventory không cập nhật material valuation, giữ source FI và owner, không tạo GR giả để cân.

## 15. Cutoff và report basis

### 15.1. Ngày và thời điểm

Giữ document date, posting date, entry timestamp, extraction time và timezone. Invoice nhập tháng sau nhưng posting vào kỳ trước có thể làm report chạy lại khác snapshot cũ.

Stock coverage tại posting phải dựa trên sequence thực tế. Chỉ lọc theo document date có thể bỏ late/postdated events cần cho valuation analysis.

Không mở kỳ hoặc backdate tự động để giống bài. Nếu thiếu điều kiện kỳ, ghi BLOCKED cho posting phụ thuộc và tiếp tục đọc nguồn độc lập.

### 15.2. Quantity history và current-price value

Một operational stock report có thể hiển thị quantity tại key date nhân current price. Đó chưa chắc là historical book value.

Muốn nghiệm thu invoice delta, dùng actual value effects và report measure phù hợp. Giữ parameters và in-app help/definition; không lấy current MAP nhân mọi historical issues.

### 15.3. Precision

MAP có thể hiển thị ít decimal hơn total value/quantity dùng trong tính. Ưu tiên stored total value và price unit khi đối chiếu.

Chênh nhỏ phải có phép tính/precision evidence. Tolerance được chốt trước theo currency/measure, không đặt sau để residual nào cũng PASS.

### 15.4. Valuation scope

Batch, location hoặc serial có thể chi tiết hơn valuation area/type. Không phân bổ value theo từng chiếc rồi coi đó là ledger balance nếu hệ thống không ghi valuation ở granularity đó.

Own stock và supplier consignment cùng ở kho không được cộng lượng rồi nhân own MAP. Main case không special stock; extension cần ownership/source riêng.

## 16. Runbook đối chiếu invoice effect

### 16.1. Trước invoice

1. Chốt branch và organization/currency/ledger/cutoff.
2. Đọc price control, price unit và valuation type.
3. Đọc PO/GR/history, net quantities và GRIR.
4. Chụp stock/value ngay trước IR.
5. Xác định invoice quantity, net/tax/gross và creditor.
6. Viết expected inventory/PRD/GRIR/AP split.
7. Kiểm prior credits, delivery costs và other sources.
8. Xác định blocks/tolerances cần test.

Không chạy sequence branches trên cùng một material đang có giao dịch không kiểm soát rồi dùng opening của một clone khác.

### 16.2. Khi post

Dùng account AP được giao và app/transaction hỗ trợ. Kiểm proposal/allocation, simulate nếu có, giữ messages và expected.

Simulation chưa là posting. Sau action, đọc local invoice và accounting references trước retry; timeout không chứng minh chưa commit.

Không thay tolerance hoặc master trong lúc test mà không giữ before/after và scope thay đổi.

### 16.3. Sau invoice

1. Quantity stock không có receipt/issue mới ngoài source đã nêu.
2. Inventory value/MAP hoặc S phù hợp.
3. PRD debit/credit và cumulative total đúng.
4. GRIR còn/clear đúng quantity/value scope.
5. AP đúng creditor/gross/currency.
6. Block/release/payment tách rõ.
7. PO history và invoice references nối được.
8. Material price analysis/report cùng basis được đọc.
9. Differences có source hoặc owner.
10. Kết luận theo branch.

### 16.4. Bộ evidence

| Nhãn học tập | Nội dung |
| --- | --- |
| E-BASE | PO/GR/GI/history và balances trước IR |
| E-MASTER | Price control, valuation type, price/unit và mapping |
| E-INV | Invoice header/items/allocation và actual status |
| E-FI | G/L/AP lines, company/year/ledger/currency |
| E-STOCK | Quantity/value trước và sau IR |
| E-PRICE | Price/valuation analysis theo period/status |
| E-STATE | Blocks, release và payment/clearing |
| E-RECON | INV/CONS/PRD/GRIR/AP bridges |
| E-EXCEPTION | Late/manual/closing/integration sources |
| E-RESULT | Expected/actual và owner gaps |

Các labels không phải SAP object types.

### 16.5. Khóa và grain

~~~text
PO/item.
Material document/year/item.
Invoice/year/item và allocation.
Accounting company/document/fiscal year/line.
Ledger/currency type.
Material/valuation area/type.
Original/credit/reversal/closing references.
Posting/entry/extraction timestamps.
~~~

Không join toàn PO history với toàn FI lines chỉ bằng PO number. Một invoice có nhiều items và một material có nhiều FI lines; header amount không được cộng lặp.

Quantity invoiced100 nối với 3 FI lines vẫn là 100, không phải 300. Inventory delta200.000 phải lấy inventory line, không cộng cả GRIR/AP.

### 16.6. Mẫu actual

~~~text
Branch/environment/release/app:
Actor:
PO/GR/GI/invoice sources:
Material/plant/valuation type:
S/V, price và price unit:
Stock quantity/value trước:
Invoice quantity/net/tax/gross:
Expected inventory/PRD/GRIR/AP:
Actual accounting references/lines:
Stock quantity/value/price sau:
Consumption history:
Block/payment/clearing:
Ledger/currency/cutoff/extraction:
Differences:
PASS / FAIL / BLOCKED / NOT RUN:
Evidence:
Owner:
~~~

## 17. Chẩn đoán sai lệch

| Triệu chứng | Kiểm trước | Tránh chữa sai |
|---|---|---|
| IR làm report quantity tăng | Invoice quantity khác physical delta | Đảo GR đúng để cân report |
| V invoice variance vào PRD | Stock coverage, source quantity và valuation | Đổi G/L để ép toàn bộ vào INV |
| S inventory theo invoice price | Master/price change/closing có thật không? | Gọi mọi difference là missing GR |
| PRD cumulative lớn hơn invoice variance | Có PRD từ GR hoặc source khác không? | Xóa GR variance khỏi report |
| GRIR còn credit | Partial invoice/receipt scope, return/credit | Ép về 0 bằng journal |
| GRIR debit trước receipt | Invoice-before-GR/source sequence | Thêm receipt giả |
| AP cao hơn net hàng | Tax, freight, FX, credits và currency | Đưa toàn gross vào inventory |
| AP đúng amount, sai creditor | Supplier/invoicing party/master | Sửa stock value |
| Posted-blocked không có trong liability | Posting status và report filter | Coi chưa có nợ |
| Parked xuất hiện trong FI preview | Actual posted/full lines | Cộng cả parked và posted |
| Historical GI đổi theo current MAP trong report | Measure/price basis và closing sources | Sửa source document theo report |
| MAP/value âm khi credit | Price unit/source amount/coverage | Tăng price tùy ý để post |
| Simulation đẹp nhưng readback khác | Input/context/commit/status | Dùng simulation thay actual |
| Journal inventory không có material quantity | Source FI/price/closing có đúng scope? | Tạo quantity movement giả |
| Ledger/currency totals khác | Cùng basis/currency type chưa? | Đổi tỷ giá hiện tại cho lịch sử |
| Release xong chưa paid | Due date/payment method/proposal | Lặp invoice posting |
| Report value nhân theo items/serials | Grain/source keys | Sửa G/L postings |
| Run closing có số nhưng chưa post | Status và closing documents | Cộng unposted delta vào G/L |

### 17.1. Explained khác resolved

V-LOW có PRD 800.000 là explained result theo fixture. Không cần correction chỉ vì chủ doanh nghiệp muốn toàn bộ giá mua nằm trong inventory còn lại.

Một wrong price unit đã có nguyên nhân là explained nhưng chưa resolved nếu postings sai còn nguyên. Correction cần process, owner và readback.

Một journal có source không tự là đúng policy. Một residual không được đặt tên “other” để tổng bằng nhau mà thiếu reference.

### 17.2. PASS/FAIL/BLOCKED/NOT RUN

- **PASS:** preconditions đủ, actual quantity/value/accounts/state đạt expected và evidence đủ.
- **FAIL:** đủ điều kiện nhưng posting/report/control sai.
- **BLOCKED:** thiếu source, master, quyền, kỳ hoặc dữ kiện cần thiết.
- **NOT RUN:** chưa thực hiện.

Không đánh PASS chỉ vì nợ bằng có. Không đánh FAIL chỉ vì hai reports có basis khác nhưng bridge đã chứng minh đúng.

### 17.3. Mẫu defect

~~~text
Title: [branch][layer] Sai lệch cụ thể
Environment/product/release/app:
Material/plant/valuation type:
PO/GR/GI/invoice references:
Price control/price unit:
Stock/value tại IR:
Invoice net/tax/gross/currency:
Expected INV/PRD/GRIR/AP:
Actual lines và references:
Report measure/ledger/cutoff:
Block/payment/closing status:
Impact:
Evidence:
Owner:
~~~

Ví dụ: report V-LOW tính inventory increase 1.000.000 nhưng FI/source chỉ ghi 200.000 vào INV và 800.000 vào PRD. Kiểm report lấy invoice net variance thay actual inventory line trước khi sửa source.

## 18. Ma trận kiểm thử đề xuất

Đây là kế hoạch, không phải biên bản đã chạy. Các branches độc lập, dùng opening/source đúng từng dòng.

| ID | Ca kiểm | Expected trọng tâm |
|---|---|---|
| T01 | Master/scope | S/V, price unit, area/type và currency đúng |
| T02 | V-FULL GR | Stock 100, value 10.000.000, GRIR credit 10.000.000 |
| T03 | V-FULL IR | INV tăng 1.000.000, AP 11.000.000, physical quantity giữ 100 |
| T04 | V-FULL MAP | 110.000 theo fixture |
| T05 | V-LOW GI | Issue 80, value 8.000.000; stock 20, value 2.000.000 |
| T06 | V-LOW IR | INV 200.000 và PRD 800.000 |
| T07 | V-LOW checkpoint sau IR | Stock 20, value 2.200.000, consumption 8.000.000 |
| T08 | V-ZERO | Variance 1.000.000 vào PRD, không tạo stock giả |
| T09 | V-DOWN | INV credit 200.000, PRD credit 800.000, AP 9.000.000 |
| T10 | S-LOW GR | INV 9.000.000 / PRD 1.000.000 / GRIR 10.000.000 |
| T11 | S-LOW GI | Consumption 7.200.000; stock 20, value 1.800.000 |
| T12 | S-LOW IR | PRD thêm 1.000.000, inventory không đổi do IR |
| T13 | Cumulative PRD | S-LOW 2.000.000 gồm GR và IR |
| T14 | Same AP, different valuation | Không ép INV/PRD của mọi branch giống nhau |
| T15 | PARTIAL | IR 50; stock 100, value 10.500.000; GRIR credit 5.000.000 |
| T16 | Partial source allocation | PO/GR item scope đúng, không chọn theo total |
| T17 | IR-FIRST S | AP có trước stock; GR sau tạo INV/PRD và clear GRIR |
| T18 | IR-FIRST V | Expected riêng theo source sequence |
| T19 | GR-based chưa GR | Không dùng PO-based fixture để gọi PASS |
| T20 | TAX fixture | AP 12.100.000, input tax 1.100.000, INV 11.000.000 |
| T21 | Nonrecoverable tax extension | Có expected riêng, không reuse recoverable tax |
| T22 | UDC distributed | Theo settings/coverage/price control |
| T23 | UDC separate G/L | Amount vào account riêng, không mặc định capitalized |
| T24 | FX/parallel currency | Ledger/currency/date/basis được chốt |
| T25 | Account-assigned/service | Expense/acceptance model đúng scope |
| T26 | Subsequent adjustment | Quantity scope không thành physical receipt |
| T27 | Quantity credit/return | Invoice history và material movement tách rõ |
| T28 | MAP cancellation sau issue | Original/cancellation accounts có bridge |
| T29 | Posted-payment-blocked | AP và valuation vẫn được đọc/cộng đúng |
| T30 | Parked | Không cộng như actual posted |
| T31 | Release/payment | Released chưa tự paid |
| T32 | Consumption trước IR | Không tự ghi đè historical GI theo MAP mới |
| T33 | Closing/test vs posted | Chỉ posted effects vào G/L bridge |
| T34 | Late posting | Entry/posting/extraction được giải thích |
| T35 | Precision/price unit | Tolerance chốt trước, không dùng giá hiển thị sai basis |
| T36 | Inventory account population | Materials/areas khác cùng account được giữ |
| T37 | Report joins | Không nhân quantity/value theo FI/serial rows |
| T38 | Timeout/retry | Readback trước, không duplicate invoice |
| T39 | User quyền | Không dùng admin thay role AP để đánh PASS |
| T40 | Source correction | Original/correction references và readback đủ |

Các ca extension cần fixture, capability và controls riêng. Chưa chuẩn bị thì BLOCKED/NOT RUN, không dùng main case thay cho toàn bộ variants.

## 19. Bài tập độc lập

### 19.1. Quy ước

VND, EA, giá cho 1 EA; không có tax/FX/freight/payment hoặc events ngoài đề. Các câu độc lập. MAP coverage/allocation theo fixture ghi rõ trong câu; không có closing trừ khi nói.

### 19.2. Đề bài

**A — V đủ tồn.** GR 100 EA giá 100.000, stock 100 còn nguyên. IR 100 giá 110.000. Tính invoice INV/PRD/GRIR/AP và stock/MAP sau. Có nhận thêm 100 EA do invoice không?

**B — V tồn 20.** Cùng GR, issue 80 giá 100.000 trước IR. Invoice 100 giá 110.000. Tính variance split và ending INV/CONS/PRD/AP. Original issue có tự đổi 8.000.000 thành 8.800.000 không?

**C — V hết tồn.** GR 100, value 10.000.000; issue 100 trước IR. Invoice 100, value 11.000.000. Inventory delta và PRD là bao nhiêu trong fixture?

**D — Invoice giảm giá.** Stock 20, value 2.000.000 sau issue 80. IR 100 giá 90.000 so với PO 100.000. Tính inventory/PRD credits, MAP và AP.

**E — S.** S 90.000, PO 100 × 100.000, GR 100, issue 80, IR 100 × 110.000. Tính PRD tại GR/tại IR/cumulative, ending inventory và consumption. Vì sao inventory khác B?

**F — Partial.** V, GR 100 × 100.000, không issue; IR 50 × 110.000. Tính stock quantity/value, GRIR/AP và MAP. Có cần GRIR bằng 0 không?

**G — Gross.** Clone A có recoverable-tax fixture 10% trên net 11.000.000. Tính AP, tax và inventory value. Có đưa AP gross vào inventory không?

**H — Report.** IR có invoice variance 1.000.000; source FI ghi INV 200.000 và PRD 800.000. Export nối invoice header vào 3 FI lines, lặp 11.000.000 thành 33.000.000. Source posting hay report grain cần kiểm?

**I — State.** Invoice đã posted với AP 11.000.000 nhưng payment-blocked. Sau release, chưa có payment/clearing. Có thể ghi AP bằng 0 vì chưa được trả hoặc vì đã release không?

### 19.3. Tự đối chiếu

| Câu | Checkpoint |
|---|---|
| A | IR: Nợ GRIR 10.000.000, Nợ INV 1.000.000, Có AP 11.000.000. Stock 100, value 11.000.000, MAP 110.000; không thêm physical quantity. |
| B | INV 200.000 / PRD 800.000; ending INV 2.200.000, CONS 8.000.000, AP 11.000.000. GI gốc giữ 8.000.000. |
| C | Stock 0, value 0; IR variance 1.000.000 vào PRD trong fixture; AP 11.000.000. |
| D | INV credit 200.000 / PRD credit 800.000; stock 20, value 1.800.000, MAP 90.000; AP 9.000.000. |
| E | PRD tại GR 1.000.000 + tại IR 1.000.000 = 2.000.000. INV 1.800.000, CONS 7.200.000; S valuation khác V. |
| F | Stock 100, value 10.500.000, MAP 105.000; GRIR credit 5.000.000; AP 5.500.000. Balance được giải thích, chưa cần bằng 0. |
| G | Tax 1.100.000, AP 12.100.000, inventory 11.000.000 trong fixture recoverable tax. |
| H | Kiểm grain/key; inventory delta 200.000, không phải 1.000.000 hay 33.000.000. Không sửa source đúng để khớp report sai. |
| I | AP credit 11.000.000 vẫn cần đọc; block/release không xóa payable hoặc tự tạo payment. |

Biên bản actual cần ghi đầy đủ amount/currency và actual source references, không chỉ chép đáp án số học.

### 19.4. Viết một bridge cho B

~~~text
GR inventory: 10.000.000.
GI inventory credit: 8.000.000.
IR inventory debit: 200.000.
Ending inventory: 2.200.000.

Consumption: 8.000.000.
PRD: 800.000.
AP: 11.000.000.
GRIR: 0.

2.200.000 + 8.000.000 + 800.000 = 11.000.000.
~~~

Không cộng AP vào vế cost lần nữa. Không cộng GRIR credit gốc khi debit IR đã clear cùng scope.

### 19.5. Câu hỏi giải thích

1. Vì sao invoice đổi value nhưng không thêm physical stock?
2. Vì sao V có thể phát sinh PRD?
3. Vì sao S có PRD từ GR lẫn IR?
4. Vì sao cùng AP không buộc cùng inventory?
5. Vì sao stock coverage không phải genealogy?
6. Vì sao consumption gốc không tự đổi theo MAP sau IR?
7. Vì sao GRIR bằng 0 chưa đồng nghĩa paid?
8. Vì sao tax/freight cần bridge riêng?
9. Vì sao Material Ledger chưa đủ chứng minh closing đã post?
10. Vì sao current price không thay historical accounting?

Trả lời bằng source, valuation conditions và readback, không chỉ tên transaction.

## 20. Nghiệm thu và bàn giao

### 20.1. Điều kiện đạt

1. Scope organization/material/type/ledger/currency/date rõ.
2. S/V, price unit và stock trước IR được xác nhận.
3. Source PO/GR/GI/IR allocation đúng.
4. Physical quantity và invoice quantity được tách.
5. INV/PRD/GRIR/AP split có căn cứ.
6. Cumulative GR/IR differences không bị bỏ sót.
7. Creditor/net/tax/gross đúng scope.
8. Consumption history và closing adjustments tách rõ.
9. Block/park/release/payment/clearing đúng trạng thái.
10. Report measure/grain/precision không làm sai đối chiếu.
11. Correction có owner và source references.
12. Kết quả ghi đúng PASS/FAIL/BLOCKED/NOT RUN.

Không bắt mọi invoice variance vào inventory hoặc mọi GRIR về 0. Mục tiêu là actual đúng conditions và bridge giải thích được.

### 20.2. Mẫu bàn giao

~~~text
Case/branch:
Environment/product/release/apps:
Material/plant/valuation type:
Company/ledger/currency/cutoff:
Price control/price unit:
PO/GR/GI/invoice references:
Stock/value trước và sau IR:
Invoice net/tax/gross/creditor:
INV/CONS/PRD/GRIR/AP bridge:
Block/release/payment/clearing:
Price/closing/report basis:
Expected vs actual:
Unresolved exceptions:
PASS / FAIL / BLOCKED / NOT RUN:
Evidence:
Owner và việc còn lại:
~~~

Buyer giải thích price/units, kho giải thích quantity/source, AP giải thích invoice/creditor, FI/controlling giải thích valuation/PRD/liability. Một ảnh invoice posted không thay cả hồ sơ.

## 21. Tài liệu tham khảo

Chọn đúng product/deployment/release. IV08, accounts, amounts và tax fixture là dữ liệu học tập.

- [Invoices for Purchase Orders — SAP Help](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/be5eb6531de6b64ce10000000a174cb4.html): GR/IR sequence, valuation và stock coverage.
- [Posting Price Variances — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/5a70b6531de6b64ce10000000a174cb4.html): S/V và price variance destination.
- [Important Accounts for Invoice Verification — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/2d70b6531de6b64ce10000000a174cb4.html): vendor, stock, GRIR, tax/difference accounts.
- [Entering Delivery Costs — SAP Learning](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-delivery-costs-1): distributed/separate unplanned costs và valuation.
- [Material Price Analysis — SAP Help](https://help.sap.com/docs/PRODUCT_ID/7f47a6d9441c46ac86c96fd27f6015f0/a787d353c6244308e10000000a174cb4.html): price history/structure, Actual Costing và currencies/valuations.

Tài liệu mô tả cơ chế, không thay evidence của tenant. Kết luận thực hành cần source references, stock tại posting và accounting/valuation readback cùng scope.
