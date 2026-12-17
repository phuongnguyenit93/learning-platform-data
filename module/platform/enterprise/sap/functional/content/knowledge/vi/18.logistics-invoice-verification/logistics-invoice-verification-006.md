# Xử lý subsequent debit, subsequent credit và credit memo theo tình huống

Một chứng từ nhà cung cấp có tên “credit note” chưa đủ để chọn transaction trong SAP. Giảm giá cho hàng vẫn giữ nguyên khác với giảm lượng đã invoice; hủy một invoice nhập sai lại khác trả hàng vật lý. Nếu chọn sai, số tiền có thể giảm đúng nhưng quantity history hoặc GR/IR bị sai.

Mục tiêu của bài là **chọn đúng loại điều chỉnh, phân bổ đúng source và kiểm lại quantity, value, accounting cùng công nợ**. Bài thuộc SAP Functional, kết nối mua hàng, tồn kho, Logistics Invoice Verification, FI/AP và controlling.

Case ADJ06 là fixture học tập tự chứa. Các mã, accounts, ngày và số liệu phải map vào môi trường thử; không phải cấu hình mặc định hoặc dữ liệu đã chạy trên tenant. Bài không yêu cầu gửi chứng từ cho đối tác, thực hiện payment thật hoặc sửa production configuration.

## 1. Bốn câu hỏi trước khi chọn transaction

1. Có invoice đã post cho transaction này chưa?
2. Điều chỉnh chỉ đổi value hay còn đổi cumulative invoiced quantity?
3. Hàng có thực sự được trả hoặc receipt gốc có sai không?
4. Muốn giảm/tăng một phần hay hủy toàn bộ document đã post sai?

Đọc supplier document, agreement, PO history, GR/IR và trạng thái payment trước thao tác. Không chỉ chọn theo dấu cộng/trừ của amount.

### 1.1. Bảng quyết định

| Tình huống | Hướng nghiệp vụ cần xem | Checkpoint quan trọng |
|---|---|---|
| Phụ thu cho quantity đã invoice, không thêm hàng | Subsequent debit | Value tăng, cumulative invoice quantity giữ nguyên |
| Giảm giá/chiết giảm cho quantity đã invoice, hàng giữ nguyên | Subsequent credit | Value giảm, cumulative invoice quantity giữ nguyên |
| Giảm lượng đã invoice vì over-invoice hoặc hàng được credit theo lượng | Credit memo có quantity effect | Net invoice quantity giảm; kiểm GR/IR/source |
| Invoice đã post sai và cần hủy cả document | Cancellation/reversal được hỗ trợ | Source amount/quantity, original/cancellation links |
| Hàng thực tế trả supplier | Logistics return theo flow | Stock/net GR đổi; AP correction là event riêng |
| Chỉ giảm nhu cầu chưa nhận/chưa invoice | PO change theo quyền/approval | Không tạo credit cho liability chưa phát sinh |
| Chưa có invoice nhưng có yêu cầu điều chỉnh giá | Sửa nguồn đúng giai đoạn hoặc invoice ban đầu | Không dùng subsequent debit trước invoice |

Bảng không thay thế kiểm document model. Services, delivery costs, consignment và non-PO invoices có nguồn và rules riêng.

### 1.2. “Subsequent” không chỉ có nghĩa nhập sau về thời gian

Một invoice mới cho lần giao thứ hai vẫn là invoice quantity mới, dù nhập sau invoice lần đầu. Subsequent debit là điều chỉnh value của transaction đã invoice, không phải tên chung cho mọi hóa đơn đến muộn.

Ví dụ:

~~~text
Đã invoice 40 EA; nay invoice tiếp 20 EA mới -> invoice thông thường theo source.
Đã invoice 40 EA; nay phụ thu 200.000 cho chính 40 EA -> subsequent debit.
~~~

Không dùng transaction value-only để giấu quantity mới cần được kiểm theo receipt.

### 1.3. Credit memo trong bài

“Credit memo có quantity effect” trong bài chỉ transaction Credit memo của LIV dùng để giảm quantity/value đã invoice theo source phù hợp. Nó có thể sửa over-invoice mà không có hàng trả thật, hoặc liên quan return nếu hàng đã được trả.

Một subsequent credit cũng có thể được nhà cung cấp gửi dưới hình thức credit memo thương mại. Vì vậy, cần phân biệt tên giấy tờ bên ngoài với transaction/update behavior trong SAP.

## 2. Subsequent debit và subsequent credit

### 2.1. Điều kiện và tác động

SAP mô tả subsequent debit/credit cho transaction đã invoice: cập nhật PO history và cumulative invoice value, giữ cumulative invoice quantity. Quantity áp dụng không được vượt quantity đã invoice; không thể post subsequent debit trước invoice. [Subsequent Debits / Subsequent Credits — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/e170b6531de6b64ce10000000a174cb4.html?version=LATEST).

Cần đọc riêng:

~~~text
Quantity đã invoice:
Quantity scope của adjustment:
Adjustment amount:
Cumulative invoice quantity sau:
Cumulative invoice value sau:
Physical stock quantity sau:
~~~

Quantity scope được nhập để xác định phần chi phí áp dụng và valuation. Nó không được cộng như một lần invoice quantity mới.

### 2.2. Tăng/giảm tiền không tạo hàng mới

~~~text
Invoice gốc:100 EA /10.000.000.
Subsequent debit:quantity scope 100 EA /500.000.

Cumulative invoice quantity:100 EA.
Cumulative invoice value:10.500.000.
Physical stock quantity:không tăng do adjustment này.
~~~

Không tạo invoice 5 EA × 100.000 để đủ 500.000 nếu không có 5 EA mới. Cách đó làm sai cumulative quantity và các kiểm soát matching.

Tương tự, giảm giá 200.000 cho 100 EA không được mặc định là credit quantity 2 EA. Hàng và invoice quantity vẫn là 100 nếu bản chất chỉ đổi giá.

### 2.3. Price check và payment block

Subsequent debit có thể được price-check theo cumulative value và expected PO basis/tolerances. Nó không bị quantity-variance block theo cùng cách invoice quantity mới, nhưng điều đó không miễn kiểm quyền, giá, thuế hoặc nguồn đã invoice.

Không kết luận “value-only nên luôn được trả”. Posted adjustment có thể bị payment block theo conditions thực tế. Parked/draft cũng phải được phân biệt với posted.

## 3. Credit memo có quantity effect

### 3.1. Kiểm quantity/value đã invoice

Credit memo giảm quantity đã invoice theo source, trong khi physical stock chỉ đổi khi có material movement riêng.

SAP mô tả các kiểm soát credit quantity/value và trường hợp credit toàn quantity đã invoice: hệ thống có thể đề xuất/điều chỉnh full reversal value thay vì chấp nhận số tiền nhỏ như một price-only adjustment. [Posting Credit Memos — SAP Help](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/3a71b6531de6b64ce10000000a174cb4.html?version=6.18.latest).

Đây là lý do không nhập Credit memo quantity 100 EA/value 200.000 để biểu diễn giảm giá 2.000/EA trên invoice 100 EA/value 10.000.000. Mục tiêu đúng là value-only subsequent credit nếu scenario và chứng từ phù hợp.

Các messages và proposed amounts phải được đọc theo release/app. Không bịa một message code cho mọi tenant.

### 3.2. Credit quantity không tự giảm physical stock

Hai nhánh khác nhau:

~~~text
Over-invoice:
GR thực tế 90 EA, invoice nhầm 100 EA.
Credit 10 EA có thể sửa net invoice về 90 mà không trả 10 EA vật lý.

Return:
GR 100 EA, invoice 100 EA.
Trả 10 EA thật và credit 10 EA là hai events cần nối.
~~~

Đừng tạo return cho over-invoice khi hàng thực tế không hề nhận. Đừng chỉ post credit rồi báo stock đã giảm nếu goods return chưa ghi.

### 3.3. GR/IR là mắt xích quan trọng

Credit memo thường tác động GR/IR; amount khác clearing basis có thể tạo inventory hoặc price difference theo valuation/context. Supplier amount đúng không có nghĩa GR/IR đã khớp.

SAP mô tả postings phụ thuộc credit quantity/amount, GR/IR quantities/values và price control. [Postings for Credit Memos — SAP Help](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/3d71b6531de6b64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.latest).

Không áp một bút toán hai dòng cho mọi credit trước/sau GR, mọi price variance hoặc currency.

## 4. Cancellation khác partial credit

### 4.1. Hủy document đã post sai

Cancellation dùng source invoice/credit memo theo quy trình được hỗ trợ, giữ liên kết original và cancellation. SAP mô tả hủy invoice tạo credit memo, hủy credit memo tạo invoice với quantity/amount từ source. Có điều kiện về document đủ khả năng cancellation. [Reversals — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/4071b6531de6b64ce10000000a174cb4.html).

Không dùng một negative invoice không có reference để giả cancellation. Không xóa invoice gốc khỏi history.

### 4.2. Không luôn đảo nguyên từng G/L line

Source amount/quantity được lấy theo invoice không có nghĩa mọi accounting line sẽ đảo chính xác cùng accounts trong mọi tình huống. MAP stock coverage có thể thay đổi giữa posting gốc và cancellation, khiến phần difference đi tài khoản khác.

SAP Learning nêu ví dụ invoice variance từng vào stock nhưng khi reversal không đủ coverage có thể đi price difference; FI items cũng không mặc định được auto-clear chỉ vì cancellation đã tạo. [Handling Credit Memos and Reversals — SAP Learning](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/handling-credit-memos-and-reversals-1).

Cần đối chiếu net effect và clearing riêng, không sửa report để ép mỗi line có một line đối dấu cùng account.

### 4.3. Toàn bộ hoặc một phần

Cancellation thường xử lý toàn document theo action được hỗ trợ. Nếu chỉ điều chỉnh một phần, chọn credit/adjustment phù hợp với bản chất, giữ source allocation.

Không cancellation toàn invoice nhiều items rồi quên repost phần đúng, hoặc chọn nhầm một item trên UI mà tưởng action chỉ hủy dòng đó. Đọc phạm vi action trước.

## 5. Valuation quyết định nơi nhận chênh lệch

### 5.1. Hai câu hỏi khác nhau

- **Quantity/value update:** transaction là invoice, credit memo hay subsequent adjustment?
- **Value destination:** inventory, price difference, GR/IR hoặc expense/cost object nào nhận?

Chọn đúng transaction chưa đủ để biết account cuối. Cần master/context và account determination.

### 5.2. Standard price

Với material S và scope đã có receipt đầy đủ, subsequent debit/credit thường vào price difference theo scenario; inventory value không tăng/giảm vì adjustment đó.

Physical quantity không đổi. Không sửa standard price chỉ để một credit đi vào inventory thay vì PRD.

### 5.3. MAP và stock coverage

Với material V, adjustment có thể vào inventory khi đủ coverage. Nếu quantity còn stock không đủ cho quantity scope, chỉ phần phù hợp vào stock, phần còn lại vào price difference theo process.

Cần ghi stock quantity/value tại thời điểm posting, không chỉ stock tại lúc review hôm sau. Credit lớn có thể gặp validation về value/price; không tăng MAP thủ công để né lỗi khi chưa xác định source sai.

### 5.4. Đã invoice nhưng chưa nhận đủ

Subsequent adjustment có thể áp quantity đã invoice lớn hơn quantity delivered trong PO-based flow. Phần chưa có receipt có thể vào GR/IR; phần đã delivered đi inventory/PRD theo valuation.

SAP mô tả proportional allocation này và điều kiện invoice trước đó. [Posting Subsequent Debit/Credits — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/e770b6531de6b64ce10000000a174cb4.html).

Không viết “subsequent debit không bao giờ tác động GR/IR”. Tác động phụ thuộc source history, không chỉ tên transaction.

### 5.5. Account assignment, thuế và delivery costs

Mua tiêu dùng, services và delivery costs có account/source riêng. Case stock không tự bao phủ mọi expense/asset/WBS.

Net/tax/gross, withholding, FX, price units và tax code cần dữ kiện riêng. Bài chính bỏ chúng để thấy rõ principal. Một credit tiền hàng không tự điều chỉnh mọi khoản freight/tax ngoài scope.

## 6. Case ADJ06: baseline và cách dùng các nhánh

### 6.1. Dữ kiện chung

Không có PRACTICE_CONTEXT riêng được cung cấp. ADJ06 là fixture tự chứa; các nhánh độc lập trừ sequence được ghi rõ.

| Dữ kiện | Giá trị |
|---|---|
| Company/plant | C806/P806 |
| Supplier/invoicing party | SUP-A06, cùng nhau trong case |
| Material S | MAT-S06, S100.000/1 EA |
| Material V | MAT-V06, V, giá/value theo branch |
| PO baseline |100 EA × 100.000 = 10.000.000 |
| Opening trước receipt |0 |
| Baseline GR |100 EA/value 10.000.000 |
| Baseline invoice |100 EA/value 10.000.000, đã post |
| AP baseline |Credit 10.000.000, chưa payment |
| GR/IR baseline |0 |
| Tax/FX/freight/discount |Không có |
| Other events/closing |Không có ngoài branch |
| UoM/currency |EA/VND |
| Cutoff |Thời điểm ngay sau event cuối của từng branch |

Account labels:

~~~text
INV:inventory.
PRD:price differences.
CONS:consumption theo cost object.
GRIR:goods receipt/invoice receipt clearing.
AP:supplier payable.
~~~

Đây không phải số G/L chuẩn. Map valuation class, account determination, supplier reconciliation và quyền thực tế.

PO đã được duyệt và có source reference hợp lệ. Baseline GR/invoice/history là dữ kiện, không post lại nếu dùng bộ chứng từ thử có sẵn.

### 6.2. Role lab

| Nhãn | Trách nhiệm |
|---|---|
| BUY-A06 | Agreement/price/scope PO |
| WH-A06 | Receipt/return đúng thực tế |
| AP-A06 | Chọn/post invoice/credit/adjustment theo quyền |
| FI-A06 | Accounting/AP/clearing |
| CTRL-A06 | Valuation/expense và reconciliation |
| REL-A06 | Review/release ngoại lệ theo policy |
| AUD-A06 | Đọc sources/history |

Không dùng một account chung cho mọi người. Technical authorization không thay business authority.

### 6.3. Branches

| Branch | Nội dung |
|---|---|
| SD-S |Phụ thu 500.000, S, đủ GR/IR |
| SC-S |Giảm giá 200.000, S, đủ GR/IR |
| SD-V-FULL |Phụ thu 500.000, V, stock 100 còn đủ |
| SD-V-LOW |Phụ thu 500.000 cho 100, stock chỉ 20 |
| SC-V-LOW |Giảm 200.000 cho 100, stock chỉ 20 |
| SD-NO-GR |Đã invoice 100, mới GR 60 |
| QTY-OVER |GR 90, invoice nhầm 100, credit 10 |
| RETURN |GR 100/IR 100, trả 10 và credit 10 |
| CANCEL |Hủy một invoice sai đầy đủ theo fixture |
| MIXED |Một document gồm quantity mới và value-only item |

Không cộng số dư các branch để tính nghĩa vụ toàn case. Mỗi nhánh dùng source clone hoặc baseline được ghi rõ.

## 7. SD-S: phụ thu sau invoice, standard price

### 7.1. Dữ kiện và quyết định

Từ baseline MAT-S06:

- Supplier có chứng từ phụ thu 500.000 cho toàn 100 EA đã invoice.
- Hàng không tăng/giảm, không return.
- Agreement và approval lab xác nhận đúng scope.
- Chọn subsequent debit, quantity scope 100 EA, amount 500.000.

Không chọn invoice 5 EA. Không đổi invoice gốc từ 10.000.000 thành 10.500.000 trên file export.

### 7.2. Expected

~~~text
Nợ PRD:500.000
    Có AP:500.000
~~~

Sau posting:

| Chỉ tiêu | Expected |
|---|---:|
| Physical stock |100 EA |
| Inventory value |10.000.000 |
| Cumulative invoice quantity |100 EA |
| Cumulative invoice value |10.500.000 |
| PRD debit mới |500.000 |
| GRIR |0 |
| AP net credit |10.500.000 |

AP có invoice gốc và adjustment documents riêng; không giả một line gốc đã đổi amount. Nếu payment block áp dụng, payable vẫn tồn tại nhưng chưa được trả.

### 7.3. Kiểm price/tolerance

Lab có thể yêu cầu review phụ thu 5% so với baseline; phải map controls thật trước. Đừng gọi 5% là limit chuẩn hoặc khẳng định mọi subsequent debit bị block.

Giữ cumulative value và expected PO basis, tolerance/company và actual status. Release là bước riêng nếu có block.

## 8. SC-S: giảm giá nhưng giữ quantity

Nhánh độc lập từ baseline S, supplier giảm 2.000/EA trên 100 EA:

~~~text
100 × 2.000 = 200.000.
~~~

Chọn subsequent credit, quantity scope 100 EA, value 200.000.

~~~text
Nợ AP:200.000
    Có PRD:200.000
~~~

Expected:

~~~text
Physical stock 100 EA/value 10.000.000.
Cumulative invoice quantity 100 EA.
Cumulative invoice value 9.800.000.
GRIR 0.
AP net credit 9.800.000.
PRD credit 200.000.
~~~

Không nhập Credit memo 100 EA/value 200.000 để giảm giá. Full quantity credit có logic quantity/value checks khác và có thể tạo kết quả không đúng mục tiêu.

Credit có thể chỉ áp 20 EA với total 200.000 nếu agreement khác; quantity scope phải theo source thật, không chọn 100 chỉ vì default. Valuation/coverage của scope khác cần expected tương ứng.

## 9. SD-V-FULL: value vào inventory khi đủ coverage

Từ baseline MAT-V06:

- Stock 100 EA/value 10.000.000.
- GR 100/IR 100 đã hoàn tất, không issue.
- Subsequent debit 500.000 áp 100 EA.
- Fixture đủ coverage, không conditions khác.

~~~text
Nợ INV:500.000
    Có AP:500.000
~~~

Sau:

~~~text
Quantity 100 EA.
Inventory value 10.500.000.
MAP lý thuyết 105.000/EA.
Invoice quantity 100 EA.
Invoice value/AP net credit 10.500.000.
GRIR 0.
~~~

Một adjustment không quantity vẫn có thể đổi inventory value/price. Không tìm thêm GR quantity 500.000/100.000 để giải thích delta.

## 10. Stock coverage thấp: debit và credit độc lập

### 10.1. Dữ kiện chung LOW

Từ baseline V, issue 80 EA ở100.000:

~~~text
Nợ CONS:8.000.000
    Có INV:8.000.000

Stock còn 20 EA/value 2.000.000.
AP vẫn credit 10.000.000.
GRIR 0.
~~~

Dùng clone riêng cho debit và credit dưới đây. Không post credit sau debit rồi áp lại opening 2.000.000.

### 10.2. SD-V-LOW

Subsequent debit 500.000 cho 100 EA đã invoice. Fixture phân bổ theo coverage 20/100:

~~~text
Inventory portion:500.000 × 20/100 = 100.000.
PRD portion:400.000.

Nợ INV:100.000
Nợ PRD:400.000
    Có AP:500.000
~~~

Expected:

- Stock 20 EA.
- Inventory 2.100.000; MAP 105.000/EA.
- Consumption lịch sử 8.000.000 giữ như đã post, không tự đổi.
- PRD debit 400.000.
- Cumulative invoice quantity 100; value 10.500.000.
- AP net credit 10.500.000.

Không hồi tố ghi thêm 400.000 vào cost center của issue nếu không có process revaluation/closing riêng được yêu cầu.

### 10.3. SC-V-LOW

Clone LOW ban đầu, subsequent credit 200.000 áp 100 EA:

~~~text
Inventory credit:200.000 × 20/100 = 40.000.
PRD credit:160.000.

Nợ AP:200.000
    Có INV:40.000
    Có PRD:160.000
~~~

Expected:

~~~text
Stock 20 EA/value 1.960.000.
MAP 98.000/EA.
Consumption 8.000.000 giữ nguyên.
Invoice quantity 100 EA/value 9.800.000.
AP net credit 9.800.000.
~~~

Nếu actual tenant có negative-value/price validation hoặc other valuation conditions, ghi source/messages và đánh giá fixture trước khi post. Không tăng material price để né một credit sai source.

### 10.4. Coverage là trạng thái tại posting

Sau review có thể phát sinh issue/receipt mới. Cần chụp stock quantity/value ngay lúc adjustment; current stock hôm sau không tự chứng minh valuation split hôm trước sai.

Serial/batch identity cũng không đồng nghĩa stock coverage của valuation unit được phân biệt như từng chiếc; giữ cả identity và valuation scope khi cần.

## 11. SD-NO-GR: invoice trước receipt đầy đủ

### 11.1. Fixture độc lập

- MAT-S06/S100.000, PO 100 EA giá 100.000.
- PO-based IV, scenario cho phép invoice trước GR.
- Đã invoice 100 EA/value 10.000.000.
- Mới GR 60 EA/value 6.000.000.
- Không issue hoặc tax.
- Subsequent debit 500.000 áp 100 EA đã invoice.
- Không áp nhánh này cho GR-based chưa có source hợp lệ.

Trước adjustment:

~~~text
Stock 60 EA/value 6.000.000.
GRIR debit 4.000.000.
AP credit 10.000.000.
~~~

### 11.2. Phân bổ

~~~text
Delivered portion 60/100:
  PRD debit 300.000 theo S.

Undelivered portion 40/100:
  GRIR debit 200.000.

Nợ PRD:300.000
Nợ GRIR:200.000
    Có AP:500.000
~~~

Sau:

~~~text
Stock 60 EA/value 6.000.000, quantity không đổi.
GRIR debit 4.200.000.
PRD debit 300.000.
AP net credit 10.500.000.
Invoice quantity 100 EA.
~~~

GRIR không về 0 vì receipt còn thiếu. Đây là branch chứng minh adjustment có thể tác động GRIR; không ép toàn 500.000 vào PRD chỉ vì material S.

Bài chỉ chốt checkpoint này. Receipt tiếp theo, price basis/clearing và restrictions cần fixture bổ sung để kiểm; không tự tính bằng assumption khác rồi cộng vào branch.

## 12. QTY-OVER: sửa lượng invoice thừa, không có physical return

### 12.1. Dữ kiện

- PO 100 EA giá 100.000, S100.000.
- GR thực tế 90 EA/value 9.000.000.
- Invoice 100 EA/value 10.000.000 đã post theo scenario/tolerance fixture.
- Không payment/return.
- Supplier xác nhận credit 10 EA/value 1.000.000 cho phần over-invoiced.

Trước credit:

~~~text
Stock 90 EA/value 9.000.000.
Net GR 90.
Net IR 100.
GRIR debit 1.000.000.
AP credit 10.000.000.
~~~

### 12.2. Credit có quantity effect

~~~text
Nợ AP:1.000.000
    Có GRIR:1.000.000
~~~

Expected:

~~~text
Physical stock vẫn 90 EA/value 9.000.000.
Net GR 90.
Net invoice quantity 90.
Net invoice value 9.000.000.
GRIR 0.
AP net credit 9.000.000.
~~~

Không post return 10 EA vì 10 EA chưa từng được nhận. Không dùng subsequent credit 1.000.000 nếu mục tiêu cần sửa net invoice quantity từ 100 xuống 90; value-only sẽ giữ quantity 100.

Ordered 100 vẫn là demand basis. Quyết định có nhận 10 còn lại hay đóng nhu cầu là PO process riêng.

## 13. RETURN: hàng trả thật và credit lượng

### 13.1. Dữ kiện

Clone baseline S:

- GR 100/IR 100, mỗi bên 10.000.000.
- Stock 100/value 10.000.000, GRIR 0, AP 10.000.000 credit.
- Trả supplier 10 EA/value 1.000.000 theo process được phép.
- Supplier credit 10 EA/value 1.000.000.
- Không payment hoặc other events.

### 13.2. Logistics return trước

~~~text
Nợ GRIR:1.000.000
    Có INV:1.000.000
~~~

Checkpoint:

~~~text
Stock 90 EA/value 9.000.000.
Net GR 90.
Net IR 100 cho đến khi credit.
GRIR debit 1.000.000.
AP vẫn credit 10.000.000.
~~~

Return document là nguồn thay đổi stock. Không lấy supplier credit làm bằng chứng hàng đã rời kho.

### 13.3. Credit memo lượng sau

~~~text
Nợ AP:1.000.000
    Có GRIR:1.000.000
~~~

Cuối:

| Chỉ tiêu | Expected |
|---|---:|
| Stock |90 EA/value 9.000.000 |
| Net GR |90 EA |
| Net IR quantity |90 EA |
| Net invoice value |9.000.000 |
| GRIR |0 |
| AP net credit |9.000.000 |

Net cuối giống QTY-OVER nhưng history khác: RETURN có physical return 10; QTY-OVER không có. Hai cùng số dư không cho phép bỏ source khác biệt.

Nếu có price variance, tax/FX hoặc return value khác, bút toán cần expected riêng. Không sao chép 1.000.000 theo thói quen nếu source valuation không còn giống fixture.

### 13.4. Supplier return PO/item riêng

Một số return processes dùng returns item hoặc nguồn allocation khác. SAP hướng dẫn chọn transaction và source returns/deliveries theo amount phải trả/được hoàn trong process liên quan. [Posting Credit Memos and Invoices for Returns — SAP Help](https://help.sap.com/docs/sap_erp/98eed63ea3a544af84eb972dc68b0e84/4f71b6531de6b64ce10000000a174cb4.html).

Không đưa returns item vào một invoice delivery thông thường chỉ vì amount âm. Chốt document model và được hỗ trợ trong app/release trước test.

## 14. CANCEL: invoice nhập sai cần hủy

### 14.1. Fixture đơn giản

Clone S với receipt 100/value 10.000.000 và invoice 100/value 10.000.000, chưa adjustment/issue/payment. Invoice bị xác định nhập sai source/reference và phải hủy toàn bộ bằng action hỗ trợ.

Expected business effects:

~~~text
Invoice gốc vẫn còn trong history.
Cancellation document nối original.
Invoice quantity/value net về 0 cho cặp này.
Physical GR/stock vẫn 100 EA/value 10.000.000.
GRIR credit 10.000.000 vì receipt chưa có invoice net.
AP original credit 10.000.000 và cancellation debit 10.000.000.
AP net 0, clearing status kiểm riêng.
~~~

Không có goods return chỉ vì invoice bị hủy. Không gọi stock 100 là duplicate receipt cần đảo.

### 14.2. Điều kiện trước cancellation

Kiểm:

- Document đã post trong đúng LIV scope và chưa canceled.
- Có phải cancellation document không.
- Có subsequent debit/credit, credit hoặc invoice follow-on nào không.
- Kỳ được phép và posting date/reason.
- AP đã paid/cleared hay chưa.
- Stock coverage/valuation có đổi không.
- Authorization và business decision.
- Phạm vi toàn document, gồm items nào.

Nếu không đủ điều kiện, ghi BLOCKED và giao owner; không dùng manual FI reversal để thay source cancellation mà bỏ MM history.

### 14.3. Sau cancellation cần đọc lại

Original/cancellation quantities và amounts chưa bảo đảm FI open items tự clear. Xem actual clearing references.

Nếu muốn repost invoice đúng, trước hết xác nhận cancellation đã commit và scope source vẫn hợp lệ; dùng reference đúng và kiểm duplicate controls theo thiết kế. Không post invoice mới trước rồi giả định cancellation sau chắc chắn thành công.

### 14.4. MAP với intervening consumption

Không áp fixture S đơn giản cho MAP có stock change. Một invoice variance vào inventory khi stock đủ, sau issue nhiều units rồi mới cancel có thể có accounting destination khác tại cancellation.

Giữ original FI lines và cancellation FI lines theo source; lập bridge inventory/PRD/AP thay vì ép từng line đảo cùng account. Nếu partial quantity correction mới là yêu cầu, không hủy toàn document chỉ để dễ dùng chức năng.

## 15. MIXED: một chứng từ có nhiều bản chất item

### 15.1. Fixture độc lập

Một supplier document có:

- Item 10 MAT-S06:đã invoice 100 EA; phụ thu 200.000 cho lượng cũ.
- Item 20 MAT-N06:receipt mới 10 EA × 50.000 = 500.000, chưa invoice.
- Không tax/FX; S đúng giá; không events khác.

Expected total phải trả thêm 700.000, nhưng quantity updates khác nhau:

| Item | Loại | Quantity update |
|---|---|---|
|10 |Subsequent debit 200.000 |Cumulative invoice quantity giữ 100 |
|20 |Invoice mới 10 EA/500.000 |Cumulative invoice quantity item 20 tăng 10 |

SAP có hướng dẫn mixed standard/subsequent items bằng transaction/item indicator tương ứng trong phạm vi app hỗ trợ. Không đặt cả document thành value-only rồi làm item 20 không tăng quantity.

### 15.2. Bút toán fixture

~~~text
Nợ PRD item 10:200.000
Nợ GRIR item 20:500.000
    Có AP:700.000
~~~

Actual source allocation và item flags phải được đọc lại. Nếu app không hỗ trợ mixed model theo cách cần dùng, chọn phương án được hỗ trợ và giữ external document/reference bridge; không tự tạo hai liabilities trùng header amount.

### 15.3. Mixed credit

Một credit thương mại có thể vừa giảm giá lượng cũ vừa giảm quantity của item khác. Tách từng item theo bản chất và amounts.

Không dùng header “Credit memo” để suy mọi dòng đều quantity credit. Không dùng header “Subsequent credit” để suy mọi dòng giữ quantity nếu item flags đã được chọn khác.

## 16. Đối chiếu trước và sau posting

### 16.1. Mẫu delta

~~~text
Branch/source:
Original invoice(s):
PO/item và GR allocation nếu có:
Transaction type:
Quantity scope entered:
Cumulative invoice quantity before/after:
Cumulative invoice value before/after:
Physical stock quantity before/after:
Inventory value before/after:
GRIR debit/credit:
PRD/expense debit/credit:
AP original/adjustment/net:
Posting/block/payment/clearing state:
Original/correction links:
~~~

Quantity scope và quantity delta là hai cột khác nhau. Nếu report chỉ có một cột “Quantity”, phải ghi semantic để không cộng adjustment scope vào cumulative invoiced quantity.

### 16.2. Bridge invoice value

~~~text
Net invoice value
  = invoices posted
  - quantity credit values
  + subsequent debit values
  - subsequent credit values
  ± cancellation effects theo sign convention.
~~~

Nếu invoice totals đã net credits/cancellations, không trừ lại. Giữ gross event view và net balance view riêng.

Main branches không có tax; khi thêm thuế, tách net/tax/gross. AP gross không đem so trực tiếp vào invoice net mà không bridge tax/FX.

### 16.3. Bridge quantity

~~~text
Net invoiced quantity
  = posted invoice quantities
  - quantity credit quantities
  ± cancellation quantities.

Subsequent adjustment quantity scope:
  không cộng vào công thức như quantity mới.
~~~

Physical stock bridge chỉ gồm material movements phù hợp. Invoice/credit lượng thay đổi invoice history không tự là goods movement tăng/giảm stock.

### 16.4. AP không chỉ có một line

Invoice gốc, subsequent debit/credit và quantity credit tạo documents/items riêng. Net AP 9.800.000 không có nghĩa invoice gốc 10.000.000 đã bị sửa thành 9.800.000.

Nếu đã payment, AP net có thể là supplier credit balance thay vì tiền hoàn. Clearing/refund/offset cần owner FI; bài không tự quyết định.

### 16.5. Posted, blocked, parked và paid

- Parked không được cộng như actual posted invoice trong bridge này.
- Posted adjustment payment-blocked vẫn có accounting/liability effects theo actual.
- Release không tạo payment.
- AP net 0 chưa chắc open items đã clear.
- Cancellation không xóa gross history.
- Draft/HTTP accepted không tự là local posting thành công.

Đọc trạng thái và references sau mỗi mutation, không suy từ toast hoặc job header.

## 17. Controls trước khi thực hiện

### 17.1. Source và business scope

Xác nhận supplier document, reason, agreement, PO/item, original invoices và scope quantity/value. Giữ proof về việc hàng có return hay không.

Không chọn một PO còn open ngẫu nhiên để hấp thụ credit từ một transaction khác. Non-PO rebate hoặc khoản khác cần design/source riêng, không ép vào material invoice để cân supplier statement.

### 17.2. Duplicate và request retry

Không mặc định duplicate check bảo vệ giống nhau cho mọi adjustment types. Kiểm capability/configuration và dùng external reference, source IDs, item amounts và readback.

Khi timeout:

1. Query invoice/adjustment theo supported reference.
2. Xem processing status và local IDs.
3. Đối chiếu source item/value.
4. Chỉ retry khi biết trạng thái hoặc có cơ chế được hỗ trợ.
5. Giữ logs từng request, không tạo duplicate AP.

Không thay external reference để tránh warning mà chưa xác định chứng từ cũ có thật không.

### 17.3. Sign và transaction

Nhiều apps yêu cầu amount nhập dương và transaction quyết định chiều. Không hướng dẫn chung “nhập số âm là credit” nếu app không dùng như vậy.

Giữ raw amount/sign của source, transaction selected và FI debit/credit sau. Credit 200.000 không được trừ hai lần vì amount export đã âm.

### 17.4. Quyền và periods

AP user có thể tạo draft nhưng không đủ quyền post/release/cancel. Business approval và technical authorization cần được phân biệt.

Không mở kỳ cũ hoặc cấp admin role để làm test đạt. Nếu correction nằm khác kỳ, giữ posting/entry dates và period bridge; không sửa ngày source để giấu timing.

### 17.5. Không né kiểm soát bằng master change

Không tăng MAP, đổi S thành V, đổi account class hoặc tolerance chỉ để một adjustment đi qua. Trước hết xác định source amount, price unit, quantity scope và valuation có đúng không.

Một source correction hợp lệ cần change history và owner. Nó không tự viết lại postings cũ; phải dùng supported correction/reversal khi cần.

## 18. Runbook và evidence

### 18.1. Bộ evidence

| Nhãn | Nội dung |
|---|---|
| E-SOURCE | Supplier document, agreement và reason |
| E-BASE | PO/GR/IR/history và stock/value đầu branch |
| E-TYPE | Transaction/item type và quantity scope |
| E-VAL | Price control, stock coverage và allocation basis |
| E-SIM | Simulation/check nếu app hỗ trợ, chưa phải posting |
| E-POST | Invoice/adjustment/accounting readback |
| E-HIST | Cumulative quantity/value, original/correction links |
| E-AP | AP/block/payment/clearing |
| E-RECON | Inventory/PRD/GRIR/quantity/value bridges |
| E-RESULT | Expected/actual và owner gaps |

Các labels không phải SAP object types.

### 18.2. Trình tự thực hành

1. Chốt branch, môi trường, app/release và accounts thử.
2. Đọc source history và stock tại thời điểm test.
3. Viết business delta và chọn transaction có lý do.
4. Ghi expected quantity/value/accounting.
5. Chọn allocation đúng PO/item/GR/invoice scope.
6. Kiểm proposal, units, creditor và net/tax/gross.
7. Simulate/check nếu được hỗ trợ; lưu messages.
8. Post trong môi trường thử theo quyền.
9. Đọc lại local document và FI references.
10. So cumulative quantity/value và physical stock riêng.
11. So inventory/PRD/GRIR/AP, block/clearing status.
12. Bàn giao PASS/FAIL/BLOCKED/NOT RUN theo evidence.

Không gửi supplier output thật hoặc thực hiện payment để chứng minh branch.

### 18.3. Report grain

Một invoice/adjustment có nhiều items, FI lines và history events. Không nối theo PO number rồi nhân header amount theo mọi source rows.

Quantity scope 100 xuất hiện trên một subsequent debit không có nghĩa có thêm 100 units. Field semantic phải giữ trong dataset.

Không dùng distinct amount để chữa join: hai adjustments thật có thể cùng 500.000 và đều cần tính. Dùng composite keys và event type.

### 18.4. Mẫu actual

~~~text
Branch:
Environment/release/app/actor:
Supplier document/reference:
PO/item:
Original invoice/year/item:
GR/history scope:
Selected transaction/item indicators:
Entered quantity scope/amount:
Price control/stock at posting:
Actual documents:
Quantity before/after:
Value before/after:
INV/PRD/GRIR/AP:
Block/payment/clearing:
Expected vs actual:
PASS / FAIL / BLOCKED / NOT RUN:
Evidence:
Owner:
~~~

## 19. Chẩn đoán sai lệch

| Triệu chứng | Kiểm trước | Tránh xử lý sai |
|---|---|---|
| Subsequent debit trước invoice bị lỗi | Source invoice posted và item | Post invoice quantity giả |
| Value-only làm report quantity tăng | Semantic quantity scope và event type | Sửa GR để khớp report |
| Full quantity credit chỉ nhập giá giảm | Transaction chọn sai cho price-only | Chấp nhận proposed full reversal value vô thức |
| AP đúng tiền nhưng net IR sai lượng | Credit memo hay subsequent credit | Chỉ nhìn header amount |
| Credit quantity đúng nhưng stock chưa giảm | Có physical return hay chỉ over-invoice? | Tự tạo return mọi trường hợp |
| Return rồi AP chưa giảm | Credit/invoice correction đã post chưa? | Giả định logistics tự giảm payable |
| S adjustment không vào stock | Price control/source delivered | Đổi S thành V để né PRD |
| V adjustment một phần vào PRD | Coverage tại posting và quantity scope | Ép toàn amount vào INV |
| Adjustment có GRIR effect | Invoice quantity lớn hơn delivered? | Khẳng định subsequent không dùng GRIR |
| Credit làm value/price validation lỗi | Source amount, units, cumulative value và stock | Tăng MAP tùy ý |
| Cancellation không đảo cùng G/L lines | Intervening movements/coverage/context | Sửa export để trông đối dấu |
| AP net 0 còn open items | Clearing references/status | Ghi cleared từ tổng 0 |
| Credit sau payment tạo supplier credit | Payment/offset/refund process | Tự ghi cash refund |
| Mixed document update quantity sai | Item indicators và allocation | Chỉ nhìn header transaction |
| API accepted nhưng không có local posting | Item status/readback/commit | Retry bằng reference mới mù quáng |
| Amount report nhân đôi | Header/item/FI/history grains | Sửa source accounting |
| Price adjustment đổi stock quantity | Có movement khác hoặc report semantic? | Coi quantity scope là receipt |
| Parked adjustment hiện vendor preview | Actual posting status | Cộng vào posted AP bridge |

### 19.1. Explained và resolved

Một GRIR debit 4.200.000 trong SD-NO-GR có thể được giải thích bởi phần invoice/adjustment trước receipt; không cần journal ép 0 tại checkpoint này.

Một wrong transaction đã có source rõ là explained nhưng chưa resolved nếu quantity history vẫn sai. Correction phải theo supported process và đọc lại.

Rounding cần calculation/precision evidence, không phải nơi đặt residual chưa biết nguyên nhân.

### 19.2. Trạng thái test

- **PASS:** preconditions đủ, actual transaction/update/accounting đạt expected và evidence đủ.
- **FAIL:** đủ điều kiện nhưng chọn/update/control sai.
- **BLOCKED:** thiếu invoice nguồn, quyền, kỳ hoặc dữ kiện cần thiết.
- **NOT RUN:** chưa thực hiện.

Một amount AP đúng chưa đủ PASS nếu quantity/source sai. Một simulation đúng chưa thay readback posted document.

### 19.3. Mẫu defect

~~~text
Title:[branch][layer] Sai lệch cụ thể
Environment/product/release/app:
PO/item và source invoices:
GR/return/history references:
Selected transaction/item type:
Quantity scope/cumulative quantity:
Amount/currency/price unit:
Stock/value tại posting:
Expected INV/PRD/GRIR/AP:
Actual:
Block/clearing/payment:
Evidence:
Owner và bước kiểm tiếp:
~~~

Ví dụ: report SD-S cộng quantity scope 100 vào invoice gốc 100 thành 200. Nếu source history đúng 100, lỗi thuộc report/event mapping; không sửa adjustment SAP để chữa dữ liệu tổng hợp.

## 20. Ma trận kiểm thử đề xuất

Đây là kế hoạch, không phải biên bản đã chạy. Các branches độc lập, trừ sequence được nêu rõ.

| ID | Ca kiểm | Expected trọng tâm |
|---|---|---|
| T01 | Baseline | GR 100/IR 100, stock/value/AP đúng fixture |
| T02 | Chọn SD-S | Value-only, không thêm invoice quantity |
| T03 | SD-S posting | PRD debit 500.000, AP tăng 500.000 |
| T04 | Chọn SC-S | Giảm value 200.000, quantity giữ 100 |
| T05 | SC-S posting | AP giảm 200.000, PRD credit tương ứng |
| T06 | Full quantity credit nhập 200.000 | Phát hiện transaction không đúng mục tiêu price-only |
| T07 | SD-V-FULL | INV tăng 500.000, quantity 100 không đổi |
| T08 | LOW opening | Issue 80, stock 20/value 2.000.000 |
| T09 | SD-V-LOW | INV 100.000, PRD 400.000, AP 500.000 |
| T10 | SC-V-LOW | INV credit 40.000, PRD 160.000, AP giảm 200.000 |
| T11 | Coverage đổi trước post | Dùng actual stock tại posting, không current snapshot khác thời điểm |
| T12 | SD-NO-GR | PRD 300.000 và GRIR 200.000, invoice qty giữ 100 |
| T13 | Subsequent trước invoice | Không hoàn tất hợp lệ khi thiếu precondition |
| T14 | Quantity scope vượt đã invoice | Phát hiện theo controls thực tế, không giả default hợp lệ |
| T15 | QTY-OVER | Credit 10 làm net IR 90, stock vẫn 90 |
| T16 | QTY-OVER không return | Không tạo movement giả cho hàng chưa nhận |
| T17 | RETURN logistics | Net GR 90, AP chưa tự giảm trước credit |
| T18 | RETURN credit | Net IR 90, GRIR 0, AP 9.000.000 |
| T19 | Quantity credit sai amount | Kiểm source/clearing/difference, không chỉ đúng qty |
| T20 | CANCEL S đơn giản | Original/cancellation links, stock giữ 100, GRIR credit 10m |
| T21 | Cancellation toàn document | Phạm vi mọi items đúng, không nhầm partial |
| T22 | MAP cancel sau issue | Kiểm actual accounts/coverage, không ép exact-line reversal |
| T23 | Cancellation/credit AP net 0 | Clearing status được đọc riêng |
| T24 | Đã payment | Không tự refund/cancel payment từ credit |
| T25 | MIXED debit+new invoice | Item 10 giữ qty 100, item 20 tăng 10, total 700.000 |
| T26 | Mixed credit | Từng item quantity/value type đúng |
| T27 | Duplicate/retry | Readback/local refs, không tạo trùng payable |
| T28 | Amount sign | Transaction/input/FI debit-credit nhất quán |
| T29 | Price unit/UoM | Chuẩn hóa đúng scope/amount |
| T30 | Tax/FX extension | Net/tax/gross/currency có expected riêng |
| T31 | Account-assigned/service | Đúng source/expense/acceptance model |
| T32 | Payment block | Posted effects giữ, release/payment tách |
| T33 | Parked | Không cộng như actual posted |
| T34 | Report joins | Không nhân quantity scope hoặc header amount |
| T35 | User thiếu quyền | Không bypass bằng admin để nghiệm thu |
| T36 | Period/cutoff | Dates/entry và kỳ correction rõ |
| T37 | Master/tolerance thay để né lỗi | Phát hiện thay ngoài scope, không gọi correction hợp lệ |
| T38 | Readback cuối | Quantity/value/INV/PRD/GRIR/AP và history cùng scope |

Các ca mở rộng cần fixture trước khi chạy. Nếu thiếu dữ kiện thì BLOCKED/NOT RUN, không thay bằng một scenario khác rồi giữ tên cũ.

## 21. Bài tập độc lập

### 21.1. Quy ước

VND, EA, giá cho 1 EA; không tax/FX/payment hoặc events ngoài đề. Các câu độc lập. Materials S có price 100.000; MAP coverage/proportional allocation theo fixture được nêu. Baseline đã post, không chỉ draft.

### 21.2. Đề bài

**A — Phụ thu S.** GR 100/IR 100 giá 100.000, stock 100. Supplier phụ thu 300.000 cho 100 EA đã invoice, không thêm hàng. Chọn transaction, tính cumulative quantity/value, INV/PRD/GRIR/AP.

**B — Giảm giá S.** Cùng baseline độc lập, giảm 2.000/EA cho 100 EA giữ nguyên. Chọn subsequent credit hay quantity credit? Cumulative quantity/value bao nhiêu?

**C — MAP thiếu coverage.** GR 100/IR 100 tổng 10.000.000; issue 80 tại 100.000, còn 20/value 2.000.000. Subsequent debit 500.000 áp 100. Tính INV/PRD split, ending quantity/value và AP.

**D — Credit MAP thiếu coverage.** Clone độc lập của C trước debit. Subsequent credit 300.000 áp 100. Tính inventory/PRD credits, ending value/MAP và cumulative invoice quantity/value.

**E — Over-invoice.** PO 100, GR 90/value 9.000.000, IR 100/value 10.000.000. Credit 10/value 1.000.000 để sửa quantity sai, không có hàng trả. Tính net GR/IR, stock, GRIR và AP. Có tạo return không?

**F — Return thật.** Baseline GR 100/IR 100, trả 10 EA rồi credit 10/value 1.000.000. Tính trước và sau credit. History khác E ở đâu?

**G — Chưa nhận đủ.** S100.000, invoice 100/value 10.000.000, GR 60/value 6.000.000. Subsequent debit 500.000 áp 100 trong PO-based flow hợp lệ. Tính adjustment vào PRD/GRIR và balances sau.

**H — Hủy invoice.** GR 100/IR 100 không chênh, chưa issue/payment. Cancellation đầy đủ invoice được phép. Stock, net IR, GRIR và AP net thế nào? AP net 0 có tự chứng minh clear không?

**I — Mixed.** Item 10 đã invoice 100 và cần phụ thu 200.000; item 20 có receipt mới 10 × 50.000 chưa invoice. Total supplier document 700.000. Từng item dùng loại update nào?

**J — Report.** Subsequent debit quantity scope 100/value 500.000 nối với invoice gốc 100/value 10.000.000. Report hiển thị cumulative quantity 200. Source thực tế giữ 100. Sửa source hay report? Cần field/type nào?

### 21.3. Tự đối chiếu

| Câu | Checkpoint |
|---|---|
| A | Subsequent debit. Qty 100, value/AP 10.300.000; INV 10.000.000; PRD debit 300.000; GRIR 0. |
| B | Subsequent credit 200.000. Qty 100, value/AP 9.800.000; INV giữ 10.000.000; PRD credit 200.000. |
| C | INV debit 100.000, PRD 400.000, AP 500.000. Stock 20/value 2.100.000, AP net 10.500.000; invoice qty 100. |
| D | INV credit 60.000, PRD 240.000. Stock 20/value 1.940.000, MAP 97.000. Invoice qty 100/value 9.700.000. |
| E | Net GR 90/net IR 90, stock 90/value 9.000.000, GRIR 0, AP 9.000.000. Không return vì không nhận 10 thừa. |
| F | Sau return:stock 90, GRIR debit 1.000.000, AP 10.000.000. Sau credit:GRIR 0/AP 9.000.000; có material return source khác E. |
| G | PRD 300.000, GRIR debit 200.000; closing GRIR debit 4.200.000, AP 10.500.000, stock 60/value 6.000.000. |
| H | Stock 100/value 10.000.000, net IR 0, GRIR credit 10.000.000, AP net 0. Clearing cần evidence riêng. |
| I | Item 10 subsequent debit, quantity giữ 100; item 20 invoice mới 10 EA. Không đặt cả hai thành value-only. |
| J | Sửa semantic/report mapping, không đổi source đúng. Giữ event type, quantity scope và quantity delta riêng. |

### 21.4. Bài viết decision ngắn

Với chứng từ supplier ghi “Credit note 300.000 cho hàng đã giao”, chưa có dữ kiện về quantity, viết những thông tin cần xác minh trước chọn transaction.

Cần tối thiểu:

- Khoản này giảm giá lượng giữ lại, giảm lượng đã invoice hay hủy source sai?
- Original invoice/PO/items nào, quantity/value đã invoice bao nhiêu?
- Có return thật và material document nào?
- Price control/stock coverage/currency/tax ra sao?
- AP đã payment/cleared chưa?
- Phạm vi approval và document references?

Không đủ dữ kiện thì ghi BLOCKED cho posting phụ thuộc câu trả lời. Vẫn có thể đọc source history/stock và chuẩn bị reconciliation.

### 21.5. Câu hỏi giải thích

1. Vì sao quantity scope 100 của subsequent debit không làm invoice quantity tăng 100?
2. Vì sao supplier credit note có thể cần subsequent credit hoặc Credit memo?
3. Vì sao credit lượng không tự thay goods return?
4. Vì sao MAP adjustment không luôn vào inventory toàn bộ?
5. Vì sao subsequent debit có thể tác động GRIR khi invoice trước receipt?
6. Vì sao cancellation không luôn đảo từng G/L line chính xác?
7. Vì sao AP net 0 khác cleared?
8. Vì sao paid invoice có credit không tự có refund?
9. Vì sao transaction đúng chưa đủ để account/value đúng?
10. Vì sao mixed document cần kiểm từng item indicator?

Trả lời bằng source, update behavior và accounting bridge, không chỉ tên app/transaction.

## 22. Nghiệm thu và bàn giao

### 22.1. Điều kiện đạt

1. Bản chất quantity/value/cancellation/return được xác định.
2. Invoice nguồn đã post và đủ preconditions.
3. Transaction/item types đúng từng dòng.
4. Allocation và quantity scope có nguồn.
5. Cumulative invoice quantity/value đúng.
6. Physical stock chỉ đổi theo material events thật.
7. Valuation/coverage và INV/PRD/GRIR split được giải thích.
8. AP original/adjustment/net cùng block/payment/clearing được đọc.
9. Original, cancellation, credit và return links không mất.
10. Net/tax/gross/currency/UoM/price unit trong scope đúng.
11. Không duplicate, quantity giả hoặc master change để né control.
12. Actual và exceptions ghi đúng PASS/FAIL/BLOCKED/NOT RUN.

Không bắt mọi branch làm GRIR 0 hoặc inventory đổi. Expected phụ thuộc source history và transaction đúng bản chất.

### 22.2. Mẫu bàn giao

~~~text
Case/branch:
Environment/product/release/app:
Supplier document/reason/agreement:
PO/items:
Original invoice/GR references:
Selected transaction/item types:
Quantity scope và quantity update:
Value update/net-tax-gross/currency:
Stock/price control/coverage:
INV/PRD/GRIR/AP bridge:
Original/correction/cancellation/return links:
Posting/block/payment/clearing:
Expected vs actual:
PASS / FAIL / BLOCKED / NOT RUN:
Evidence:
Owner và việc còn lại:
~~~

Buyer xác nhận agreement, kho xác nhận hàng thật, AP chọn transaction/source, FI/controlling kiểm valuation và nghĩa vụ, approver quyết định ngoại lệ theo policy. Một PDF credit note hoặc ảnh AP giảm tiền không thay cả chuỗi.

## 23. Tài liệu tham khảo

Chọn đúng product/deployment/release. ADJ06, accounts, quantities và proportional fixtures trong bài là dữ liệu học tập.

- [Subsequent Debits / Subsequent Credits — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/e170b6531de6b64ce10000000a174cb4.html?version=LATEST): value/quantity update và điều kiện source invoice.
- [Posting Subsequent Debit/Credits — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/e770b6531de6b64ce10000000a174cb4.html): inventory/PRD/GRIR allocation theo delivered quantity/coverage.
- [Posting Credit Memos — SAP Help](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/3a71b6531de6b64ce10000000a174cb4.html?version=6.18.latest): credit quantity/value checks.
- [Postings for Credit Memos — SAP Help](https://help.sap.com/docs/SAP_ERP/98eed63ea3a544af84eb972dc68b0e84/3d71b6531de6b64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.latest): clearing/variance và accounting context.
- [Posting Credit Memos and Invoices for Returns — SAP Help](https://help.sap.com/docs/sap_erp/98eed63ea3a544af84eb972dc68b0e84/4f71b6531de6b64ce10000000a174cb4.html): nguồn returns/deliveries trong process liên quan.
- [Reversals — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/4071b6531de6b64ce10000000a174cb4.html): cancellation source và điều kiện.
- [Handling Credit Memos and Reversals — SAP Learning](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/handling-credit-memos-and-reversals-1): reversal accounting, coverage và FI clearing.

Nguồn mô tả chức năng không thay readback của tenant. Kết luận thực hành cần source relationships, quantity/value/accounting effects và trạng thái AP thực tế tại cùng cutoff.
