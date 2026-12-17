# Liên kết purchase order, goods receipt và invoice receipt

PO đã nhận 70 EA và đã invoice 50 EA chưa cho biết hóa đơn thuộc lần giao nào, phần còn thiếu là nhận hàng hay hóa đơn, hoặc GR/IR đang có số dư vì lý do gì. Cần đọc từng PO item, từng GR và từng invoice item trong cùng phạm vi.

Mục tiêu của bài là nối cam kết mua, sự kiện nhận và nghĩa vụ hóa đơn bằng source references, rồi đối chiếu lượng, giá trị và bút toán. Đây là nội dung SAP Functional về mua hàng, kho, FI và controlling. Case LIV01 là dữ liệu giả lập tự chứa; các mã, accounts và policy cần được map vào môi trường thử. Bài không xác nhận đã chạy SAP hoặc gửi chứng từ cho đối tác thật.

## 1. Mỗi chứng từ trả lời một câu hỏi

| Chứng từ | Câu hỏi chính | Không tự chứng minh |
|---|---|---|
| PO | Đặt mua gì, lượng, giá và điều kiện nào? | Hàng đã nhận hoặc invoice đã post |
| GR | Đã ghi nhận nhận bao nhiêu, tại đâu, tham chiếu nào? | Supplier đã invoice hoặc được trả tiền |
| IR | Hóa đơn/credit/correction nào đã được ghi nhận? | Hàng đã nhận đủ hoặc tiền đã trả |
| Accounting document | Accounts nào được ghi debit/credit? | Mọi source nghiệp vụ đều đúng |
| Payment/clearing | Khoản phải trả được xử lý thế nào? | Thay cho kiểm tra invoice |

GR stock được định giá thường tạo inventory và GR/IR. IR có thể tạo payable, clearing, variance và tax. Account assignment, services, nonvaluated GR và consignment có cách xử lý riêng; không áp một bút toán cho mọi PO.

Ba lớp cần kiểm:

~~~text
Nghiệp vụ: đúng supplier, item, delivery và invoice?
Lượng: ordered, net received, net invoiced và remaining?
Giá trị: PO basis, GR value, IR value, GR/IR và AP?
~~~

Quantity bằng nhau chưa bảo đảm giá/thuế đúng. GR/IR net 0 chưa chứng minh không có duplicate hoặc đã thanh toán.

## 2. PO item điều khiển cách nối

### 2.1. Các trường cần đọc

| Dữ liệu | Ý nghĩa |
|---|---|
| Material/service/item category | Bản chất nhu cầu |
| Quantity/UoM/conversion | Basis lượng |
| Net price/price unit/currency | Basis giá trị |
| Plant/company/purchasing organization | Phạm vi tổ chức |
| Account assignment | Stock, cost center, order, WBS... |
| GR indicator | Yêu cầu nhận của scenario |
| GR nonvaluated | Nhận lượng có/không ghi value ở bước đó |
| Invoice receipt indicator | Có xử lý invoice cho item không? |
| GR-based IV indicator | Allocation theo receipt/delivery |
| Final delivery/final invoice | Tín hiệu hoàn tất, không xóa history |
| Supplier/invoicing party | Ai giao và ai được ghi payable |
| Tolerance/quality/workflow | Kiểm soát variance và release |

Không đổi indicators chỉ để invoice đi qua. Restrictions sau follow-on documents phải được tôn trọng.

### 2.2. Supplier, invoicing party và payee

Các vai trò này có thể khác theo master/partner setup. Kiểm quan hệ được phép và invoice header; không tự coi một creditor bất kỳ là hợp lệ vì có cùng PO.

Bank/payment details thuộc kiểm soát FI riêng. Invoice đúng lượng/giá nhưng ghi sai creditor vẫn là sai nghĩa vụ.

### 2.3. Đơn vị và price unit

~~~text
100 EA, giá 100.000 cho 1 EA.
Khác 100 EA, giá 100.000 cho 10 EA.
~~~

Nếu receipt dùng BOX, invoice dùng EA, giữ conversion hợp lệ. Không so 10 với 100 mà bỏ đơn vị. Quantity scope của subsequent debit không phải quantity invoice mới.

## 3. PO-based và GR-based invoice verification

### 3.1. PO-based

PO-based IV phân tích ở cấp PO item theo history. Không mặc định có direct link một–một tới mỗi GR.

Receipt và invoice totals vẫn được kiểm. Tùy indicators, configuration và scenario, invoice có thể đến trước GR. Đây là phương thức allocation, không phải miễn kiểm nhận hàng hoặc tự cho thanh toán.

### 3.2. GR-based

GR-based IV nối invoice với từng delivery/GR item. PO vẫn cung cấp bối cảnh mua, nhưng allocation không dừng ở tổng item.

SAP nêu cần bật GR-based IV cho PO item và có GR trước invoice trong quy trình này. Có thể dùng delivery note hoặc GR document và đọc assignment trong PO history. [Goods-Receipt-Based Invoice Verification — SAP Help](https://help.sap.com/docs/SAP_ERP/7de135920d6b44298b1d498e57882cf6/a97eb65334e6b54ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.latest).

Không suy rằng GR-based tự chặn mọi over-invoice sau khi đã có GR. Message/tolerance behavior phải được kiểm riêng. Case lab sẽ nêu controls mong đợi, không gọi chúng là mặc định SAP.

### 3.3. Cách nhóm history

SAP mô tả PO-based structure theo PO item và totals; GR-based có thể nhóm theo GR/delivery note. Services có entry sheet trong phạm vi được hỗ trợ. [PO Structure — SAP Help](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/706fb6531de6b64ce10000000a174cb4.html).

Cùng tổng nhưng khác grouping chưa tự là lỗi. Cần biết allocation thực tế được lưu ở đâu.

### 3.4. Delivery note không phải khóa duy nhất

Delivery note giúp matching, nhất là interface. Vẫn cần supplier, PO/item và source keys vì số tham chiếu có thể trùng.

SAP mô tả GR-based EDI matching và các nguyên nhân không tìm thấy receipt: sai delivery note hoặc GR chưa nhập. [Goods Receipt Determination — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/3c6fb6531de6b64ce10000000a174cb4.html?locale=en-US).

Hàng đã đến vật lý nhưng chưa post GR là gap cần xử lý, không phải lý do tạo GR giả.

### 3.5. Phạm vi sản phẩm

Local S/4HANA LIV, SAP Ariba reconciliation và Business Network có objects/statuses riêng. Bài chính dùng local MM–FI.

Ariba IR document không tự là local invoice đã post. Nếu mở rộng integration, giữ external/local IDs, status từng đầu và readback phía nhận.

## 4. Khóa và quan hệ item

### 4.1. Khóa tối thiểu

~~~text
System/client:
PO number/item:
GR material document/year/item:
Delivery note/reference:
LIV invoice document/year/item:
Accounting company/document/fiscal year/line:
Supplier/invoicing party:
Currency/UoM/price unit:
Original/reversal/credit references:
Document/posting/entry dates:
~~~

Không join bằng giả định invoice number bằng GR number. Amount, supplier và date chỉ là kiểm bổ sung khi có references chính xác.

### 4.2. Cardinality

~~~mermaid
flowchart LR
    P["PO item"] --> A["GR-A item"]
    P --> B["GR-B item"]
    A --> I1["Invoice allocation 1"]
    A --> I2["Invoice allocation 2"]
    B --> I2
    I1 --> F1["Accounting lines"]
    I2 --> F2["Accounting lines"]
~~~

Đây là mô hình GR-based minh họa. Invoice thương mại có thể gộp dòng, còn allocation/history phải truy được source theo khả năng sản phẩm.

Một PO item có nhiều GR/IR; một GR có thể được invoice từng phần; một invoice có thể gồm nhiều PO/items. Không ép tất cả thành một–một.

### 4.3. History và source document

Đọc gross/net GR, IR, returns, cancellations và subsequent debit/credit, rồi mở source/accounting documents.

Reference hiển thị trống chưa đủ kết luận không có link. Kiểm ý nghĩa field và delivery note của GR. SAP KBA giải thích reference field theo nguồn GR trong Public Cloud. [KBA 3499407 — Update Issue in Purchase Order History](https://userapps.support.sap.com/sap/support/knowledge/en/3499407).

Không sửa bảng backend hoặc export để điền một reference chưa có source.

### 4.4. Direct link khác aggregate match

GR 40 + 30, IR 25 + 25 cho tổng received 70/invoiced 50. Tổng đúng chưa chứng minh allocation đúng receipt.

Với PO-based, cũng không bịa direct GR assignment nếu hệ thống chỉ lưu quan hệ tổng PO item. Report cần ghi link type: PO-item aggregate, GR-item allocation, service-entry allocation hoặc unresolved.

## 5. Trạng thái invoice và tác động kế toán

| Trạng thái | Cần kiểm |
|---|---|
| Draft/held | Đã chỉ lưu nháp hay có posting? |
| Parked/parked complete | Chưa coi như actual posted liability đầy đủ |
| Posted | Đọc invoice và accounting documents |
| Posted, payment blocked | Payable có thể đã ghi; payment chưa được phép |
| Released for payment | Block được xử lý, chưa đồng nghĩa đã trả |
| Paid/cleared | Đọc payment/clearing references |
| Canceled | Giữ original/reversal và trạng thái nguồn |

Tên status và workflow tùy app/release. Một preliminary/parked vendor item xuất hiện trong FI app không đủ chứng minh full accounting đã post. SAP KBA phân biệt parked MM invoice với đầy đủ FI lines sau posting. [KBA 3685396 — Parked Supplier Invoices Do Not Display Offsetting G/L or Cost Object Lines](https://userapps.support.sap.com/sap/support/knowledge/en/3685396).

Không cộng parked và posted invoice cùng source thành hai nghĩa vụ. Không loại invoice payment-blocked khỏi AP chỉ vì chưa được trả.

### 5.1. Matching, workflow và payment là các lớp khác nhau

Matching kiểm source/variance. Workflow thực hiện approval theo thiết kế. Payment block kiểm khả năng chi trả. Một lớp thành công không tự xác nhận các lớp còn lại.

Release block cần đúng quyền, lý do và evidence. Không dùng admin override để thay quyết định nghiệp vụ hoặc sửa quantity/price để làm variance biến mất.
## 6. Case LIV01: nhiều receipts và invoices

### 6.1. Dữ kiện tự chứa

Không có PRACTICE_CONTEXT riêng được cung cấp. Các dữ kiện dưới đây là fixture học tập.

| Dữ kiện | Giá trị |
|---|---|
| Company | C801 |
| Plant | P801 |
| Purchasing organization | O801 |
| Supplier/invoicing party | SUP-L01, cùng nhau trong fixture |
| PO label | PO-LIV01 |
| Currency | VND |
| UoM/price unit | EA, giá cho 1 EA |
| Initial stock/liability của case | 0 |
| Tax, FX, freight, discount | Không xét |
| GR/IR/payment ngoài bảng | Không có |
| Reversal/return | Không có trong nhánh chính |
| Price change/closing | Không có |
| Cutoff | Hết 31/10/2027, sau mọi events chính |

Các account labels:

- INV: tồn kho sở hữu của doanh nghiệp.
- CONS: chi phí tiêu dùng.
- GRIR: clearing nhận hàng/hóa đơn.
- AP: khoản phải trả supplier.
- PRD: price difference trong nhánh riêng.

Đây không phải số G/L mặc định. Map automatic account determination, supplier reconciliation account và cost object hợp lệ trước khi thực hành.

### 6.2. PO items

| Item | Nhu cầu | Quantity | Net price | Net value | Cách quản lý |
|---|---|---:|---:|---:|---|
| 10 | MAT-L01 mua stock | 100 EA | 100.000 | 10.000.000 | S100.000/EA, không account assignment |
| 20 | MAT-C01 mua tiêu dùng | 50 EA | 40.000 | 2.000.000 | Cost center CC-L01, valuated GR theo fixture |
| **Total** | | | | **12.000.000** | |

Cả hai items được map GR, IR và GR-based IV phù hợp fixture. Item 20 là ví dụ mua tiêu dùng có nhận được định giá, không phải blanket rule cho mọi service/account-assigned PO.

PO đã được duyệt theo policy lab. Điều đó chưa có GR hoặc AP. Commitment/budget update, nếu có, được phân biệt với actual accounting của GR/IR.

### 6.3. Receipts

| Ngày | Nhãn | PO item | Delivery note | Quantity | GR value |
|---|---|---:|---|---:|---:|
| 12/10/2027 | GR-A | 10 | DN-A01 | 40 EA | 4.000.000 |
| 15/10/2027 | GR-B | 10 | DN-B01 | 30 EA | 3.000.000 |
| 16/10/2027 | GR-C | 20 | DN-C01 | 20 EA | 800.000 |

Từng nhãn cần thay bằng material document/year/item thật trong tenant thử. DN-A01 là nguồn tham chiếu, không thay composite key.

Không có issue từ item 10 trong nhánh chính. Stock 70 EA còn nguyên theo fixture; không suy điều đó cho môi trường có movements ngoài scope.

### 6.4. Invoices và allocation dự kiến

| Ngày | Nhãn | Invoice reference giả lập | Allocation |
|---|---|---|---|
| 18/10/2027 | IR-1 | INV-EXT-101 | Item 10, GR-A:25 EA × 100.000 = 2.500.000 |
| 20/10/2027 | IR-2 | INV-EXT-102 | Item 10, GR-A:15 EA và GR-B:10 EA, tổng 2.500.000 |
| 22/10/2027 | IR-3 | INV-EXT-103 | Item 20, GR-C:20 EA × 40.000 = 800.000 |

IR-2 là một invoice thương mại có allocation vào hai receipt sources. App có thể tạo các items/allocations riêng; phải đọc cách thể hiện được hỗ trợ, không ép một dòng UI mang hai keys nếu app không hỗ trợ.

Các invoices đã post thành công, không blocked trong nhánh chính. Payment chưa có. Không dùng trạng thái nháp/parked để thay cho dữ kiện posted.

## 7. Đọc chuỗi theo từng checkpoint

### 7.1. Sau GR-A

~~~text
Item 10 ordered 100 EA.
Net received 40 EA.
Net invoiced 0.
Stock 40 EA/value 4.000.000.

Nợ INV:4.000.000
    Có GRIR:4.000.000

AP 0.
~~~

Nghĩa vụ accrual ở GR/IR chưa phải supplier open item của invoice. Không kết luận “chưa invoice nên không có ảnh hưởng tài chính”.

### 7.2. Sau cả ba GR, trước invoice

Item 10:

~~~text
Received 40 + 30 = 70 EA.
Inventory value 7.000.000.
GRIR credit 7.000.000.
~~~

Item 20:

~~~text
Received 20 EA.
Consumption CC-L01:800.000 debit.
GRIR credit 800.000.
~~~

Tổng GR value 7.800.000; AP vẫn 0 trước IR. Không ghi inventory 7.800.000 vì 800.000 thuộc consumption item trong fixture.

### 7.3. Sau IR-1

~~~text
Nợ GRIR:2.500.000
    Có AP:2.500.000
~~~

Allocation GR-A:

~~~text
GR-A received 40.
IR-1 invoiced 25.
GR-A remaining uninvoiced 15 EA/value 1.500.000.
~~~

GR-B vẫn 30 EA uninvoiced; GR-C vẫn 20 EA uninvoiced tại checkpoint này. Tổng received-uninvoiced value 5.300.000, đúng GRIR credit còn lại.

IR-1 không tăng stock thêm 25 EA. Nó ghi invoice quantity/history và kế toán, không phải receipt vật lý mới.

### 7.4. Sau IR-2

Allocation:

| Source | Received | Invoice IR-1 | Invoice IR-2 | Uninvoiced |
|---|---:|---:|---:|---:|
| GR-A/item 10 |40 |25 |15 |0 |
| GR-B/item 10 |30 |0 |10 |20 |

Item 10 invoiced 50 EA/value 5.000.000. GRIR item 10 còn credit 2.000.000. AP của IR-1/IR-2 là 5.000.000.

Không nói IR-2 chỉ thuộc GR-B vì đây là receipt mới nhất. Nó dùng cả 15 EA còn lại của GR-A và 10 EA từ GR-B trong fixture.

### 7.5. Sau IR-3 và tại cutoff

~~~text
IR-3:
Nợ GRIR:800.000
    Có AP:800.000
~~~

Item 20 net GR 20/net IR 20, không còn received-uninvoiced value trong scope. Ordered 50 chưa nhận hết: còn nhu cầu nhận 30 EA theo fixture, không phải còn 30 EA đã nhận nhưng thiếu invoice.

## 8. Bảng đối chiếu cuối của LIV01

### 8.1. Quantity theo PO item

| Chỉ tiêu | Item 10 | Item 20 |
|---|---:|---:|
| Ordered |100 EA |50 EA |
| Net GR |70 EA |20 EA |
| Net IR quantity |50 EA |20 EA |
| Chưa nhận so với order, fixture không returns |30 EA |30 EA |
| Đã nhận chưa invoice |20 EA |0 EA |

Các phép trừ này hợp lệ trong fixture không cancellations/returns/subsequent quantity corrections. Mở rộng phải dùng net history và completion rules thật.

Không cộng remaining-to-receive 30 của item 10 với remaining-uninvoiced 20 rồi nói còn 50 EA cần mua thêm.20 EA đã nằm trong 70 EA received.

### 8.2. Value theo item

| Chỉ tiêu | Item 10 | Item 20 | Tổng |
|---|---:|---:|---:|
| PO net value |10.000.000 |2.000.000 |12.000.000 |
| Net GR value |7.000.000 |800.000 |7.800.000 |
| Invoice principal |5.000.000 |800.000 |5.800.000 |
| Received-uninvoiced value |2.000.000 |0 |2.000.000 |
| Chưa nhận theo PO basis |3.000.000 |1.200.000 |4.200.000 |

Value chưa nhận 4.200.000 không phải GR/IR. Nó là PO basis cho nhu cầu còn lại trong fixture. GR/IR 2.000.000 nằm ở phần đã nhận nhưng chưa invoice.

### 8.3. Accounting bridge

~~~text
INV debit:7.000.000.
CONS debit:800.000, CC-L01.
GRIR credit net:2.000.000.
AP credit:5.800.000 trước payment.

Inventory +consumption 7.800.000
  =GRIR 2.000.000 +AP 5.800.000.
~~~

Đây là bridge trong scope không tax/FX/other events. Không dùng tổng company G/L có nhiều materials/suppliers để ép vào cùng expected.

Stock item 10 vẫn 70 EA/value 7.000.000. Invoice 50 EA không làm stock còn 20 hoặc tăng 120. Stock quantity giảm khi có issue/return liên quan, không do invoice nhận.

### 8.4. GRIR net 0 không phải lúc nào cũng là mục tiêu ngay

Trong cutoff này, GR-B còn 20 EA chưa invoice, nên credit 2.000.000 là explained balance. Ép GRIR về 0 bằng journal sẽ làm mất dấu tình trạng thực tế.

Nếu toàn bộ GR đã invoice đúng scope và không có variance khác, expected có thể về 0. Nhưng partial receipts/invoices, invoice-before-GR, returns hoặc timing cần bridge riêng.

Việc account open items đã clear khác với tổng net 0. Giữ clearing status/reference khi mục tiêu yêu cầu.

## 9. Nhánh PO-BASED-BEFORE-GR

### 9.1. Dữ kiện độc lập

- Clone stock item 100 EA giá 100.000, S100.000.
- GR-based IV không bật, scenario cho phép invoice trước GR.
- Invoice 20 EA/value 2.000.000 được post theo controls đã chốt.
- Chưa có receipt tại checkpoint đầu.
- Không tax/FX hoặc price difference.
- Không dùng branch này để chứng minh GR-based behavior.

### 9.2. Expected accounting

Invoice trước:

~~~text
Nợ GRIR:2.000.000
    Có AP:2.000.000
Stock quantity 0.
~~~

Sau GR 20 EA cùng basis:

~~~text
Nợ INV:2.000.000
    Có GRIR:2.000.000
Stock 20 EA/value 2.000.000.
GRIR net 0.
~~~

SAP mô tả GR/IR và valuation phụ thuộc thứ tự GR/IR, price control và coverage. [Invoices for Purchase Orders — SAP Help](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/be5eb6531de6b64ce10000000a174cb4.html).

Invoice được phép post không tự nghĩa được trả ngay. Block/workflow/payment policy phải được kiểm riêng.

### 9.3. Ca đối chiếu GR-based chưa có GR

Clone độc lập cùng nhu cầu nhưng bật GR-based IV. Khi chưa có receipt, không được coi một invoice posted hợp lệ theo GR-based source của fixture.

App có thể cho lưu draft/parked hoặc báo lỗi ở bước khác; ghi actual. Không tạo receipt giả hoặc tắt flag để hoàn thành ca rồi gọi đó là PASS.

## 10. Nhánh PRICE-VARIANCE và payment block

### 10.1. Dữ kiện

- Stock item 20 EA, PO 100.000, S100.000.
- GR 20 EA/value 2.000.000 đã post.
- Invoice 20 EA giá 102.000, total 2.040.000.
- Policy lab: variance 40.000 cần payment block và owner review.
- Mapping/tolerance được chuẩn bị để cho phép posting nhưng block payment.
- Không tax/FX, payment hoặc price change.

Đây là chính sách lab, không phải tolerance mặc định SAP.

### 10.2. Posted nhưng payment-blocked

~~~text
Nợ GRIR:2.000.000
Nợ PRD:40.000
    Có AP:2.040.000
~~~

Stock vẫn 20 EA/value 2.000.000 theo S. Invoice đã post và payable đã có, dù payment blocked.

Không loại 2.040.000 khỏi AP report chỉ vì chưa release. Không gán variance thành thêm 0,4 EA hoặc receipt mới.

### 10.3. Release không đồng nghĩa payment

Owner xác minh agreement/source/correction cần thiết. Chỉ release bằng chức năng/quyền được phép và giữ reason/time/actor.

SAP nêu automatic release xử lý blocking reasons không còn áp dụng; manual header block cần được xử lý riêng, không tự biến mất cùng item variances. [Releasing Invoices Automatically — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/7371b6531de6b64ce10000000a174cb4.html).

Không hứa rằng thêm GR hoặc sửa PO sẽ tự release mọi block ngay lập tức. Kiểm block reason, release processing/job và actual status.

Sau release, payable vẫn còn cho tới payment/clearing phù hợp. Bài không yêu cầu chạy ngân hàng thật.
## 11. Return, cancellation và credit

### 11.1. Phân biệt hành động

| Hành động | Ý nghĩa cần kiểm |
|---|---|
| GR cancellation/reversal | Sửa/đảo receipt đã post theo reference |
| Supplier return | Hàng thực sự trả về supplier |
| Invoice cancellation | Đảo invoice theo quy trình được hỗ trợ |
| Credit memo có quantity effect | Giảm quantity/value đã invoice trong scope phù hợp |
| Subsequent credit | Điều chỉnh value của quantity đã invoice, không tăng/giảm cumulative invoice quantity |
| Payment correction | Quy trình FI riêng nếu đã chi trả/cleared |

Không dùng một negative amount để kết luận hàng đã trả. Không xóa source gốc khỏi history khi có reversal.

### 11.2. RETURN-BEFORE-IR

Nhánh độc lập:

- Ordered 100 EA, price 100.000, stock S100.000.
- GR 40 EA/value 4.000.000.
- Chưa invoice.
- Trả supplier 5 EA, source/value được map theo fixture.
- Không events khác.

Expected:

~~~text
Net GR 35 EA/value 3.500.000.
Stock 35 EA/value 3.500.000.
GRIR credit 3.500.000.
AP 0.
~~~

Không cần credit AP cho 500.000 chưa từng được invoice trong branch. Ordered quantity 100 không tự thành 35; replacement/cancellation/open demand cần quyết định theo PO controls.

### 11.3. RETURN-AFTER-IR

Nhánh độc lập khác:

- GR 40 EA/value 4.000.000.
- IR 40 EA/value 4.000.000 đã post.
- Không payment.
- Trả supplier 5 EA/value 500.000.
- Sau đó có invoice credit cho 5 EA/value 500.000, được xử lý đúng source.

Sau GR/IR trước return:

~~~text
Stock 40 EA/value 4.000.000.
GRIR 0.
AP credit 4.000.000.
~~~

Sau physical return, trước credit:

~~~text
Stock 35 EA/value 3.500.000.
GRIR debit 500.000 theo fixture.
AP vẫn credit 4.000.000.
~~~

Credit có quantity effect theo scope:

~~~text
Nợ AP:500.000
    Có GRIR:500.000
~~~

Cuối branch:

~~~text
Net GR 35 EA.
Net IR quantity 35 EA.
GRIR 0.
AP credit 3.500.000.
~~~

Không tự khái quát bút toán này cho mọi return process, movement, price control hoặc tax setup. Đọc source/context thật. Branch giả lập chứng minh logistics return và AP correction là hai events cần nối, không phải một action tự hoàn tất cả hai.

### 11.4. Nếu invoice đã trả tiền

Credit không tự hoàn tiền mặt. Cần xem payment/clearing, supplier credit balance và phương án bù trừ/refund theo FI.

Không tự hủy payment, mở kỳ hoặc đảo GR đang có dependencies. Giao owner đúng phạm vi và giữ case BLOCKED nếu điều kiện correction chưa đủ.

## 12. Subsequent debit/credit và lượng đã invoice

### 12.1. Nhánh VALUE-ADJUST độc lập

Clone một stock item đã GR và IR 50 EA ở100.000, net value 5.000.000. Material S100.000, không tax/payment hoặc corrections khác.

Hai bên đồng ý phụ thu 50.000 cho quantity đã invoice. Subsequent debit có value 50.000:

~~~text
Nợ PRD:50.000
    Có AP:50.000

Cumulative invoice quantity vẫn 50 EA.
Cumulative invoice value 5.050.000.
Original invoice giữ nguyên.
~~~

SAP mô tả subsequent debit/credit cập nhật value và PO history, không đổi cumulative invoiced quantity; nó cần một transaction đã invoice trước đó. [Subsequent Debits / Subsequent Credits — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/e170b6531de6b64ce10000000a174cb4.html?version=LATEST).

Quantity scope nhập cho adjustment không được report thành physical receipt hoặc invoice quantity mới. Không tạo thêm 0,5 EA ở100.000 chỉ để đủ50.000.

### 12.2. Standard và MAP có value destination khác

Trong fixture S, adjustment vào difference account. Với MAP và đủ coverage, inventory có thể nhận phần variance phù hợp; thiếu coverage có thể chia sang difference account.

Tài khoản/amount cần kiểm theo valuation, không chỉ transaction label. Không nói subsequent debit luôn tăng inventory hoặc luôn tăng cost center.

### 12.3. Quantity credit khác value-only credit

Giảm tiền 50.000 cho 50 EA đã invoice nhưng không trả hàng khác với credit 5 EA × 100.000. Một cái giữ cumulative quantity 50; cái kia có quantity effect theo source process.

Khi supplier dùng từ “credit note”, AP cần xác định bản chất source trước khi chọn transaction. Tên file PDF không đủ để quyết định quantity/value update.

## 13. Services và các quy trình ngoài fixture

### 13.1. Service entry/acceptance

PO services có thể cần SES/acceptance hoặc một model khác theo item category/product type và release. Không lấy material GR label để thay service acceptance.

Trước kiểm, ghi:

- Service model, item và account assignment.
- SES number/item/state.
- Acceptance/reversal status.
- Invoice basis và source quantity/value.
- Actual expense/cost object.
- Restrictions sau follow-on.

Một SES draft không tự là accepted service. Một invoice posted không tự chứng minh dịch vụ đã nghiệm thu đúng.

### 13.2. Nonvaluated GR

Nhận có thể cập nhật quantity/history nhưng không tạo value tại GR theo thiết kế. Expense/value có thể phát sinh ở IR hoặc bước khác của scenario.

Không dùng bút toán valuated GR của item 20 trong LIV01 để nghiệm thu nonvaluated/service branch. Phải có expected riêng về thời điểm và source accounting.

### 13.3. Consignment và automatic settlement

Supplier consignment không dùng cùng luồng supplier invoice thông thường cho receipt K; withdrawal/settlement có nguồn nghĩa vụ riêng. ERS cũng có cơ chế tự quyết toán dựa trên điều kiện được cấu hình.

Bài chỉ phân biệt phạm vi. Không tạo supplier invoice thường cho mọi receipt ký gửi hoặc post manual invoice trùng một settlement đã có.

### 13.4. Planned/unplanned delivery costs và thuế

Delivery costs có thể có supplier, conditions, accruals và accounts riêng; GR-based behavior cho goods không được suy ra áp giống mọi condition.

Tax, withholding, FX và rounding cần dữ kiện cụ thể. Main case bỏ chúng để thấy rõ principal. Khi mở rộng, tách net, tax, gross và currencies trước đối chiếu AP.

## 14. Duplicate, integration và thời điểm

### 14.1. Duplicate invoice check

Nhiều GR hoặc PO mở không có nghĩa cùng một supplier invoice được nhập lại nhiều lần.

Giữ invoice reference, supplier/invoicing party, company, date, currency, gross/net và source allocations. SAP mô tả duplicate checking phụ thuộc master/configuration và reference; phản ứng warning/error cũng theo settings. [Check for Duplication of Invoice Entry — SAP Help](https://help.sap.com/docs/sap_erp/98eed63ea3a544af84eb972dc68b0e84/a971b6531de6b64ce10000000a174cb4.html).

Không hứa hệ thống chặn mọi duplicate nếu đổi reference hoặc thiếu fields. Lab cần ca âm cho cùng source invoice và readback AP/history.

Hai invoices khác nhau có cùng amount không tự là duplicate. Dùng business identity và supporting evidence, không chỉ distinct amount.

### 14.2. Interface phải bảo toàn keys

Khi dùng API/EDI:

~~~text
External invoice/event ID:
Local supplier/company:
PO/item:
Delivery note/GR references:
Quantity/UoM/price unit:
Net/tax/gross/currency:
Invoice reference/date:
Processing status từng đầu:
Local invoice/accounting IDs:
Retry và source đã commit:
~~~

Một message accepted/HTTP success không tự chứng minh invoice posted. Một external invoice received không tự là AP đã có.

Retry cần biết đã có local document chưa. Không post thủ công lần nữa rồi để interface reprocess cùng source mà không kiểm tránh trùng.

### 14.3. Missing GR có thể là posting gap

Hàng vật lý có thể đã tới, delivery note đã có nhưng GR chưa post hoặc đang interface error. GR-based invoice không tìm được source trong trường hợp này là vấn đề cần xử lý ở receipt flow.

Không chuyển sang một PO item khác còn open hoặc tạo GR giả. Giữ source event và owner kho/interface.

### 14.4. Cutoff

Giữ document date, posting date, entry timestamp và extraction time. Một invoice tháng 10 nhập tháng 11 với posting date tháng 10 làm report chạy lại khác snapshot cũ.

Phân biệt:

~~~text
PO commitment date.
GR posting period.
Invoice posting period.
Payment/due date.
Data extraction time.
~~~

Không lấy invoice date làm mặc định posting date của mọi GR/IR. Due date/payment terms cần đọc ở AP item; ngày đến hạn khác ngày payable được ghi.

## 15. Runbook và evidence

### 15.1. Bộ evidence

| Nhãn | Nội dung |
|---|---|
| E-PO | PO items, indicators, price/unit và approval baseline |
| E-GR | Receipt sources, delivery notes, quantity/value và accounting |
| E-IR | Invoice header/items/status, references và allocations |
| E-HIST | PO history với original/reversal/credits |
| E-FI | Inventory/consumption/GRIR/AP/PRD và currencies |
| E-STATE | Parked/posted/block/release/payment states |
| E-RECON | Quantity/value bridge tại cùng cutoff |
| E-CTRL | Tolerance/duplicate/quality/workflow policy thực tế |
| E-LINK | Composite keys và source relationships |
| E-RESULT | Expected/actual, conclusion và owner |

Các nhãn là cách tổ chức hồ sơ, không phải SAP object types.

### 15.2. Các bước thực hành

1. Chốt environment/release/app, role và scope.
2. Đọc PO/indicators/master trước source events.
3. Chụp từng GR và accounting effect phù hợp.
4. Kiểm invoice reference, creditor, units và amounts.
5. Xem proposals nhưng xác nhận actual allocations.
6. Simulate/check nếu app hỗ trợ; không gọi preview là posted.
7. Post trong môi trường thử theo quyền, đọc invoice/FI IDs.
8. Đọc PO history và source links sau posting.
9. Đối chiếu net quantities, values, GRIR và AP.
10. Kiểm block/release/payment riêng.
11. Giữ exceptions và correction references.
12. Kết luận theo từng branch, không ghi PASS chung cho phần chưa chạy.

Không dùng admin account thay người AP/kho khi kiểm quyền nghiệp vụ. Không gửi email hoặc supplier output thật để chứng minh case.

### 15.3. Source grain và join

PO item, GR item, invoice item/allocation và FI line là các grains khác nhau. Một invoice allocation có thể liên quan nhiều accounting lines; một PO item có nhiều history rows.

Không nối tất cả bằng PO number rồi cộng item quantity. Giữ PO/item, GR/year/item, invoice/year/item và accounting composite keys.

Ví dụ IR-2 total 2.500.000 có hai allocations. Nếu join mỗi allocation với invoice header rồi cộng header amount hai lần, report sẽ ra 5.000.000. Tổng allocations phải được tính từ amount của từng allocation, hoặc header chỉ được đếm một lần theo đúng grain.

Tương tự, source material quantity không được nhân theo số FI lines. Giữ quantities và financial measures ở grains của chúng trước khi combine.

### 15.4. Mẫu actual

~~~text
Case/branch:
Environment/app/release/actor:
PO/item:
GR source/year/item:
Invoice/year/item:
Allocation type:
Invoice reference/creditor:
Quantity/UoM/price unit:
Net/tax/gross/currency:
Status/block reason:
Accounting references:
Net GR/net IR/value/GRIR/AP tại cutoff:
Expected:
Actual:
Evidence:
PASS / FAIL / BLOCKED / NOT RUN:
Owner:
~~~
## 16. Chẩn đoán sai lệch

| Triệu chứng | Kiểm trước | Tránh xử lý sai |
|---|---|---|
| Invoice không tìm thấy GR | GR-based flag, source keys, delivery note và posting status | Tạo receipt giả |
| Tổng PO đúng nhưng allocation sai | PO item, từng GR và invoice allocation | Chỉ so header totals |
| Item đã nhận đủ nhưng chưa invoice hết | Net GR/IR và credits theo cutoff | Đóng bằng journal |
| Invoice quantity vượt GR | Tolerance/message, source availability và policy | Khẳng định GR-based luôn hard block |
| Posted, payment blocked | FI document, AP và block reason | Loại khỏi liability |
| Parked có vendor preview | Actual posted status và full accounting | Coi như payable đã post |
| GRIR còn credit | Received-uninvoiced, timing và returns | Ép net 0 ngay |
| GRIR có debit | Invoice-before-GR, return-before-credit và source context | Gọi sai account chỉ từ sign |
| Stock value khác invoice | Price control, coverage, tax/FX và price differences | Cộng invoice vào stock lần nữa |
| Supplier/AP sai | Invoicing party/master/source | Sửa GR quantity |
| Release chưa có payment | Payment/clearing status | Ghi paid chỉ từ release |
| Manual block còn sau variance fix | Header/manual và item blocks riêng | Lặp invoice posting |
| Credit không đổi quantity | Subsequent credit hay quantity credit? | Đếm adjustment như invoice units mới |
| Return không giảm AP | Credit/payment correction đã có chưa? | Giả định logistics tự xóa công nợ |
| History reference trống | Ý nghĩa field, source delivery note và links | Sửa trực tiếp history |
| Interface báo thành công, không có IR | Local status, item logs và readback | Retry mù quáng |
| Report IR value gấp đôi | Header/item/allocation/FI grains | Sửa source documents |
| Report chạy lại kỳ cũ thay đổi | Posting và entry dates, cutoff | Xóa late entries |

### 16.1. Explained khác resolved

GRIR credit 2.000.000 ở LIV01 được giải thích bởi 20 EA GR-B chưa invoice; chưa cần correction chỉ để account về 0.

Một duplicate đã tìm thấy source là explained nhưng chưa resolved nếu AP vẫn bị ghi trùng. Một journal làm tổng bằng nhau không chứng minh source link đã được sửa.

Giữ residual/unresolved riêng. Không dùng “rounding” cho số chênh lớn khi chưa có calculation và precision evidence.

### 16.2. Mẫu defect

~~~text
Title:[branch][layer] Sai lệch cụ thể
Environment/product/release/app:
PO/item và indicators:
GR/invoice/accounting references:
Preconditions:
Action/actor:
Expected allocation/quantity/value/status:
Actual:
Block/release/payment state:
Cutoff và currencies:
Impact:
Evidence:
Owner và bước kiểm tiếp:
~~~

Ví dụ: IR-2 gán 25 EA vào GR-B thay vì 15 EA GR-A và 10 EA GR-B. Total invoice vẫn 2.500.000 nhưng allocation không đạt fixture. Nếu source SAP đúng mà report sai, giao report owner thay vì sửa invoice.

## 17. Ma trận kiểm thử đề xuất

Đây là **kế hoạch**, không phải biên bản đã chạy. Các nhánh độc lập trừ sequence LIV01 đã nêu.

| ID | Ca kiểm | Expected trọng tâm | Evidence |
|---|---|---|---|
| T01 | Đọc PO-LIV01 | Hai items, total 12.000.000 và indicators đúng | E-PO |
| T02 | GR-A |40 EA/4.000.000 vào item 10 | E-GR |
| T03 | GR-B |30 EA/3.000.000, source DN-B01 riêng | E-GR |
| T04 | GR-C |20 EA/800.000 vào consumption CC-L01 | E-GR/E-FI |
| T05 | Sau ba GR | Inventory 7.000.000, consumption 800.000, GRIR 7.800.000 credit | E-RECON |
| T06 | IR-1 |25 EA/2.500.000 allocation GR-A | E-IR/E-LINK |
| T07 | IR-2 |GR-A15/GR-B10, total 25 EA/2.500.000 | E-IR/E-LINK |
| T08 | IR-3 |20 EA/800.000 allocation GR-C | E-IR |
| T09 | Net quantities cuối | Item 10 GR 70/IR 50, item 20 GR 20/IR 20 | E-HIST |
| T10 | GRIR cuối | Credit 2.000.000 thuộc GR-B20 EA | E-RECON |
| T11 | AP cuối | Credit 5.800.000 trước payment | E-FI |
| T12 | Remaining demand | Item 10/20 mỗi item 30 EA chưa nhận, value 4.200.000 | PO/history |
| T13 | GR-based chưa có GR | Không coi invoice posted hợp lệ theo fixture | Flag/message/readback |
| T14 | PO-based invoice trước GR | GRIR debit trước, receipt sau clearing đúng | Source/FI |
| T15 | GR-based over-quantity | Control theo policy thực tế; không suy default hard block | Tolerance/message |
| T16 | PRICE-VARIANCE | Posted AP 2.040.000, PRD40.000 và payment block | E-STATE/E-FI |
| T17 | Release variance | Actor/reason và actual block status đúng | Release log |
| T18 | Manual header block | Không tự mất chỉ vì item variance hết | Header/item state |
| T19 | Parked invoice | Chưa cộng như actual posted liability | Invoice/FI state |
| T20 | RETURN-BEFORE-IR | Net GR 35/value 3.500.000, AP 0 | Return/history |
| T21 | RETURN-AFTER-IR | Return và credit tách events, cuối GRIR 0/AP 3.500.000 | Return/credit/FI |
| T22 | Subsequent debit 50.000 | Quantity vẫn 50, value 5.050.000 | E-HIST/E-FI |
| T23 | Duplicate invoice | Phát hiện theo configured checks và policy, không tạo trùng | E-CTRL |
| T24 | Sai invoice creditor | Phát hiện dù price/quantity khớp | Header/master |
| T25 | UoM/price unit | Conversion đúng, không so raw numbers | Source units |
| T26 | Delivery note sai/missing | Truy source, không tự match theo receipt mới nhất | E-LINK |
| T27 | Invoice nhiều PO/items | Giữ từng allocation và total đúng grain | Header/items |
| T28 | Interface retry | Readback local IDs, không duplicate posting | External/local refs |
| T29 | Late entry khác kỳ | Giữ posting/document/entry/extraction dates | Cutoff |
| T30 | Quantity/value credits | Phân biệt quantity effect và value-only | Transaction/source |
| T31 | Service/nonvaluated mở rộng | SES/acceptance/value timing đúng model | Source/state |
| T32 | Report nhiều allocations/FI lines | Không nhân invoice header amount | Grain/keys |
| T33 | GR/IR reversal | Gốc/đảo còn truy được và net đúng | References |
| T34 | Payment scope | Release khác paid, clearing refs riêng | AP/payment |
| T35 | User không đủ quyền | Không bypass bằng admin để gọi pass | Actor/messages |
| T36 | PO change sau GR/IR | History cũ không bị kỳ vọng đổi ngược | Change/source docs |

T15/T31/T33/T36 cần fixture và controls cụ thể trước khi chạy. Nếu không có dữ liệu, ghi NOT RUN/BLOCKED thay vì lấy case gần giống.

## 18. Bài tập độc lập

### 18.1. Quy ước

Các câu độc lập, trừ khi ghi nối tiếp. Dùng VND, EA, giá cho 1 EA; không tax/FX/freight/payment hoặc event ngoài đề. Các GR/IR được gọi đã post là posted thực sự. Không cộng parked documents vào net posted IR.

### 18.2. Đề bài

**A — Partial chain.** PO 100 EA giá 100.000. GR-A nhận 40, GR-B nhận 30. IR-1 lấy 25 từ A; IR-2 lấy 15 từ A và 10 từ B. Tính net GR/net IR, remaining từng GR, chưa nhận và GRIR với giá không đổi.

**B — Hai loại item.** Stock item đã GR 70 EA/value 7.000.000 và IR 50 EA/value 5.000.000. Consumption item đã GR 20 EA/value 800.000 và IR 20 EA/value 800.000. Tính inventory, consumption, GRIR và AP. Có được gọi toàn bộ 7.800.000 là inventory không?

**C — Không có GR.** Hai clones cùng PO 20 EA giá 100.000. Clone 1 GR-based, chưa có receipt. Clone 2 PO-based, scenario cho invoice trước GR. Nêu khác biệt cần kiểm. Clone 2 IR 20 trước, sau đó GR 20 đúng giá: GRIR/AP/stock thế nào?

**D — Block khác chưa post.** Đã GR 20 EA giá 100.000, S100.000. Invoice 20 EA giá 102.000 đã post nhưng payment blocked. Tính AP, GRIR, PRD và stock. Có bỏ AP khỏi liability report không? Release có bằng paid không?

**E — Return và credit.** Nhánh độc lập GR 40/IR 40 giá 100.000, chưa payment. Trả 5 EA rồi nhận quantity credit 5 EA. Tính stock, net GR/net IR, GRIR và AP sau cả hai events. Trước credit, AP có tự giảm không?

**F — Value-only.** Đã invoice 50 EA/value 5.000.000. Subsequent debit 50.000 cho quantity đã invoice. Tính cumulative quantity/value. Có tạo 0,5 EA invoice mới để đủ tiền không?

**G — Join.** Invoice header 2.500.000 có hai allocations 1.500.000 và 1.000.000. Report nối header vào mỗi allocation rồi cộng thành 5.000.000. Total đúng là bao nhiêu? Cần grain/key nào?

**H — Receipt chưa ghi.** Hàng 40 EA đã tới kho, nhưng interface GR lỗi. PO item GR-based. AP không tìm được receipt. Có tạo GR giả hoặc tắt flag để post invoice không? Giữ evidence và owner nào?

### 18.3. Tự đối chiếu

| Câu | Checkpoint |
|---|---|
| A | Net GR 70/net IR 50; A uninvoiced 0, B20; unreceived 30; GRIR credit 2.000.000. |
| B | Inventory 7.000.000; consumption 800.000; GRIR credit 2.000.000; AP credit 5.800.000. Không gộp consumption vào inventory. |
| C | Clone 1 cần receipt trước cho GR-based. Clone 2 sau IR có GRIR debit 2.000.000, AP credit 2.000.000, stock 0. Sau GR:stock 20/value 2.000.000, GRIR 0. |
| D | AP 2.040.000 credit, GRIR 0, PRD40.000 debit, stock 20/value 2.000.000. Không loại AP; release chưa phải payment. |
| E | Stock 35/value 3.500.000; net GR 35/net IR 35; GRIR 0; AP credit 3.500.000. Return không tự giảm AP trước credit. |
| F | Quantity 50 EA/value 5.050.000. Không tạo quantity giả. |
| G | Total 2.500.000. Cộng allocation amounts hoặc đếm header một lần theo invoice key. Không sửa invoice vì report sai. |
| H | Xử lý GR/interface theo source thật. Giữ physical evidence, PO/item, delivery note, error/time và owner kho/interface/AP. |

Câu E dùng credit có quantity effect theo fixture. Subsequent credit value-only không tự làm net IR quantity xuống 35; đó là transaction khác.

### 18.4. Viết hồ sơ allocation

Từ IR-2 của LIV01, điền:

~~~text
Invoice header reference:
Invoice/year/items thật:
PO/item:
Source GR-A/year/item:
Quantity/value allocation A:
Source GR-B/year/item:
Quantity/value allocation B:
Total invoice quantity/value:
Accounting references:
Status/block/payment:
Cutoff:
Evidence:
~~~

Checkpoint:

~~~text
PO item 10.
GR-A:15 EA/value 1.500.000.
GR-B:10 EA/value 1.000.000.
Total:25 EA/value 2.500.000.
Nợ GRIR 2.500.000 / Có AP 2.500.000.
Không có physical stock increase do IR-2.
~~~

Không cần mọi app thể hiện cùng layout. Cần references và totals truy được theo actual document model.

### 18.5. Câu hỏi giải thích

1. Vì sao approved PO chưa chứng minh đã nhận?
2. Vì sao posted GR chưa chứng minh đã invoice?
3. Vì sao một invoice có thể nối nhiều GR?
4. Vì sao GR-based vẫn cần kiểm quantity/tolerance?
5. Vì sao parked khác posted-payment-blocked?
6. Vì sao GRIR credit có thể đúng tại cutoff?
7. Vì sao received-uninvoiced không cộng vào unreceived demand như nhu cầu mới?
8. Vì sao return không tự hoàn tiền?
9. Vì sao subsequent debit không tăng cumulative quantity?
10. Vì sao direct link và aggregate match phải được ghi rõ?

Trả lời bằng source, trạng thái và quantity/value effects. Chỉ kể tên transaction chưa đủ chứng minh liên kết.

## 19. Nghiệm thu và bàn giao

### 19.1. Điều kiện đạt

1. PO indicators và master đúng scenario.
2. GR/IR sources có đầy đủ composite keys.
3. Allocation theo PO-based/GR-based/service model được ghi đúng.
4. Quantities và UoM/price units đúng.
5. Net/tax/gross/currency và creditor đúng scope.
6. History giữ original, return, reversal và adjustments.
7. GRIR/AP/inventory/consumption/PRD được giải thích.
8. Parked/posted/block/release/payment được tách.
9. Không duplicate hoặc nhân amount do joins.
10. Cutoff/entry/integration gaps có owner.
11. Correction theo quy trình được hỗ trợ.
12. Phần chưa chạy không bị ghi PASS.

Một header total đúng chưa đủ nếu source allocation sai. Một GRIR net 0 chưa đủ nếu duplicate hoặc wrong creditor.

### 19.2. Trạng thái

- **PASS:** đủ preconditions, actual đạt expected và evidence đủ.
- **FAIL:** đủ điều kiện nhưng linkage/amount/control sai.
- **BLOCKED:** thiếu dữ kiện hoặc khả năng cần thiết.
- **NOT RUN:** chưa thực hiện.

### 19.3. Mẫu bàn giao

~~~text
Case/branch:
Environment/product/release/apps:
Company/supplier/invoicing party:
PO/items và indicators:
GR sources:
Invoice header/items/allocations:
Accounting references:
Ordered/net GR/net IR/remaining:
Net/tax/gross/currency:
Inventory/consumption/GRIR/AP/PRD:
Invoice/block/release/payment states:
Return/reversal/subsequent adjustments:
Cutoff và extraction time:
Expected vs actual:
Unresolved exceptions:
PASS / FAIL / BLOCKED / NOT RUN:
Evidence:
Owner và việc còn lại:
~~~

Buyer giải thích PO/price/units; kho giải thích receipt/source; AP giải thích invoice/credit; FI giải thích liabilities/clearing; report owner giải thích grains và measures. Một ảnh “posted” không thay cả hồ sơ.

## 20. Tài liệu tham khảo

Chọn đúng product/deployment/release. LIV01, accounts, quantities và policy lab là dữ liệu học tập, không phải defaults cần sao chép.

- [Goods-Receipt-Based Invoice Verification — SAP Help](https://help.sap.com/docs/SAP_ERP/7de135920d6b44298b1d498e57882cf6/a97eb65334e6b54ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.latest): điều kiện và nguồn allocation GR-based.
- [PO Structure — SAP Help](https://help.sap.com/docs/SAP_ERP_SPV/98eed63ea3a544af84eb972dc68b0e84/706fb6531de6b64ce10000000a174cb4.html): grouping theo PO/GR/service entry.
- [Goods Receipt Determination — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/3c6fb6531de6b64ce10000000a174cb4.html?locale=en-US): matching bằng delivery note trong interface.
- [KBA 3499407 — Update Issue in Purchase Order History](https://userapps.support.sap.com/sap/support/knowledge/en/3499407): reference field và source delivery note.
- [Invoices for Purchase Orders — SAP Help](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/be5eb6531de6b64ce10000000a174cb4.html): GR/IR, thứ tự events và valuation.
- [KBA 3685396 — Parked Supplier Invoices Do Not Display Offsetting G/L or Cost Object Lines](https://userapps.support.sap.com/sap/support/knowledge/en/3685396): parked invoice và full accounting sau posting.
- [Releasing Invoices Automatically — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMI-SE/af9ef57f504840d2b81be8667206d485/7371b6531de6b64ce10000000a174cb4.html): blocking reasons, release và manual block.
- [Subsequent Debits / Subsequent Credits — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0e602d466b99490187fcbb30d1dc897c/e170b6531de6b64ce10000000a174cb4.html?version=LATEST): quantity/value effects của subsequent adjustments.
- [Check for Duplication of Invoice Entry — SAP Help](https://help.sap.com/docs/sap_erp/98eed63ea3a544af84eb972dc68b0e84/a971b6531de6b64ce10000000a174cb4.html): duplicate checks theo master/configuration/reference.

Tài liệu mô tả khả năng chức năng, không thay readback của tenant. Kết luận thực hành phải dựa trên source relationships, trạng thái thực tế và quantity/value bridge tại cùng cutoff.
