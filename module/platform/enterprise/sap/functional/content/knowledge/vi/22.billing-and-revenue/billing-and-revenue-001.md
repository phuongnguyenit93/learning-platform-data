# Billing type và điều kiện lập hóa đơn theo order hoặc delivery

Một order có thể chứa hàng vật lý cần goods issue trước billing và dịch vụ được billing trực tiếp từ order. Cùng một billing type như F2 không tự quyết định hai items phải đi cùng luồng. Muốn giải thích vì sao item chưa xuất hiện trong billing due list hoặc invoice có quantity sai, phải nối **billing type, item billing relevance, copying control và trạng thái giao dịch thực tế**.

Bài hướng dẫn cấu hình và kiểm chứng các điều kiện đó trong SAP Functional, đồng thời đối chiếu order, delivery, billing và accounting. Invoice được tạo chưa tự chứng minh đã posted FI, đã thu tiền hoặc doanh thu đã được ghi nhận đúng theo một mô hình revenue accounting riêng.

## 1. Mục tiêu và phạm vi

### 1.1. Kết quả học tập

Sau bài, người học có thể:

1. Giải thích billing type điều khiển gì ở cấp chứng từ.
2. Phân biệt billing type với order type, delivery type, item category và FI document type.
3. Xác định source reference của order-related và delivery-related billing.
4. Đọc billing relevance và trigger của từng item thay vì suy từ tên material.
5. Kiểm copying control ở header/item cho source→target đúng.
6. Đối chiếu billable quantity, already billed, residual và billing status.
7. Phân tích billing blocks, incompletion, dates, GI và các prerequisites riêng.
8. Tách invoice creation, posting FI, output, payment và revenue recognition.
9. Kiểm chứng các ca hàng hóa, dịch vụ, mixed order, pro forma và billing plan.
10. Ghi expected/actual, evidence và blocker có thể tái hiện.

### 1.2. Phạm vi sản phẩm

Bài dùng SAP S/4HANA Sales và Sales Billing. Main case là hàng tồn kho standard customer sale và một service item billing từ sales order; không có external billing request, subscription hay revenue-accounting integration riêng.

Cloud Public Edition, Private Edition/on-premise có thể khác configuration environment, apps và extensibility. Chốt deployment/release trước khi tra field codes hoặc dùng transaction.

Không có PRACTICE_CONTEXT riêng được cung cấp. **BR221** là fixture học tập tự chứa trong bài; không dùng IDs, balances hoặc assumptions của bài khác.

### 1.3. Scope cần chốt trước thực hành

~~~text
Product/deployment/release:
Company/sales area/currency:
Order/delivery/billing types:
Item categories và billing relevance:
Delivery relevance/schedule-line context:
Billing trigger của từng item:
Source→target copying control:
Billing quantity/pricing/data-transfer requirements:
Billing date/service date/pricing date:
Billing blocks/incompletion/rejection:
Partner/payer/payment terms/tax/account assignment:
FI transfer behavior và posting periods:
Output/eDocument/customer transmission:
Role/app/API/transaction:
Cutoff và baseline quantity/value:
~~~

Nếu thiếu dữ kiện cho một nhánh đặc biệt, ghi assumption hoặc BLOCKED cho bước phụ thuộc. Không tự đổi item category để “thấy due list” mà chưa xác nhận business requirement.

## 2. Các lớp điều khiển billing

### 2.1. Billing type là thuộc tính cấp document

Billing type phân loại invoice, credit memo, debit memo, pro forma và cancellation, đồng thời điều khiển cách hệ thống xử lý document. Các controls có thể liên quan cancellation type, accounting transfer/account determination, partners và outputs. F2 trong SAP S/4HANA có thể dùng cho invoice theo delivery hoặc order. [Billing Document Type — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/d96fb6535fe6b74ce10000000a174cb4.html?locale=en-US&q=Change+Billing+documents).

Vì vậy, câu “F2 nghĩa là phải có delivery” không đủ chính xác. Phải đọc source document và item billing relevance/copy rules thực tế.

### 2.2. Bốn câu hỏi tách biệt

| Câu hỏi | Lớp điều khiển cần đọc |
|---|---|
| Chứng từ cuối là invoice hay pro forma/credit/cancellation? | Billing type và process |
| Item lấy order hay delivery làm billing reference? | Item billing relevance và scenario |
| Source có đủ điều kiện được copy không, quantity/price nào được lấy? | Copying control và source state |
| Chứng từ đã tạo có được post FI, gửi output và thu tiền không? | Posting/account determination/output/payment processes |

Không dùng một field để thay mọi câu hỏi. F2 đúng nhưng item không billing-relevant vẫn không tạo invoice bình thường được chỉ bằng cách chọn F2.

### 2.3. Những “type” không được nhầm

| Đối tượng | Vai trò |
|---|---|
| Sales document/order type | Điều khiển sales process và proposals theo setup |
| Sales item category | Hành vi item, gồm billing relevance theo scenario |
| Schedule-line category | Có thể liên quan delivery/inventory execution của item thường |
| Delivery type | Điều khiển outbound delivery process |
| Billing type | Điều khiển toàn billing document |
| Billing item | Giữ references, quantities, pricing và account-assignment data |
| FI document type | Phân loại accounting document và controls riêng của FI |
| Output type/template | Chứng từ/thông điệp được phát hành, không thay source billing semantics |

Các keys có thể giống hoặc ngắn tương tự nhau nhưng thuộc different objects. Một FI document number không thay billing document number; một PDF có chữ “Invoice” không tự chứng minh source là accounting-relevant invoice.

### 2.4. Ma trận quan hệ

~~~text
Business requirement
  → order type + item category/relevance
    → source order/delivery thực tế và prerequisites
      → copying control source→billing type
        → billing document/items
          → FI posting theo trạng thái
          → output/eDocument
          → payment/clearing theo process riêng.
~~~

Thay billing type có thể không sửa source relevance đang sai. Thay relevance có thể làm thay quantity/status flow; đó là configuration change cần thiết kế và kiểm chứng, không là sửa nhãn.

### 2.5. Ví dụ billing types thường gặp

| Key tiêu biểu | Ý nghĩa tham khảo | Cần kiểm trên tenant |
|---|---|---|
| F2 | Invoice theo order hoặc delivery trong scenario phù hợp | Proposal, copy paths, posting/outputs |
| F5 | Pro forma dựa trên order | Source, non-FI behavior và status |
| F8 | Pro forma dựa trên delivery | GI prerequisite khác regular invoice |
| G2 | Credit memo | Source request/reference, sign và accounting |
| L2 | Debit memo | Source request/reference và amount |
| S1 | Invoice/debit cancellation theo assignment | Original/cancellation mapping |
| S2 | Credit cancellation theo assignment | Mapping và accounting effect |

Các keys là standard examples, không là danh sách cho mọi business solution. Custom types có thể dùng keys khác nhưng vẫn phải có documented controls. Không tạo type mới chỉ để có số hóa đơn khác mà bỏ qua copy, posting, cancellation và output.

## 3. Order-related và delivery-related

### 3.1. Source reference khác trigger

| Khía cạnh | Delivery-related | Order-related |
|---|---|---|
| Billing reference chính | Outbound delivery/item | Sales document/item hoặc billing-plan context |
| Ví dụ thông dụng | Hàng kho giao cho khách | Dịch vụ, credit/debit requests, billing plan theo setup |
| Quantity basis | Delivery/billable quantity theo copy rule | Order/target/plan/receipt quantity theo relevance và rule |
| Trigger điển hình | Goods issue và các prerequisites khác của regular sale | Source/plan/business milestone đủ điều kiện |
| Status cần đọc | Delivery billing status, source flow và GI | Order/plan/item billing status và source events |

Bảng mô tả các luồng chính, không khẳng định mọi order-related item được bill ngay khi save hoặc mọi delivery-related document đều bắt buộc GI. Pro forma và special processes có behavior riêng.

SAP Learning minh họa hàng hóa có thể invoice từ delivery, dịch vụ từ order; cũng có thể gộp references của cả hai khi các điều kiện kết hợp đáp ứng. [Learning How to Configure the Billing Process — SAP Learning](https://learning.sap.com/courses/configuring-billing-in-sap-s-4hana-sales/learning-how-to-configure-the-billing-process_b9fe78ba-10d2-4614-83b4-fb1c64d6e9d3).

### 3.2. Billing relevance ở item

Trong classic S/4HANA SD configuration, billing relevance được thiết lập cho sales item category. Một số values tiêu biểu là delivery-related, order-related theo order quantity, theo billing plan hoặc theo supplier-invoice quantity trong third-party scenario. [Billing Relevance — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/3e71b6535fe6b74ce10000000a174cb4.html).

Phải đọc exact field help/code list của release; không copy một bảng codes vào mọi product. Các codes “A”, “B”, “F”, “I” chỉ có nghĩa trong đúng field/context, không là billing type.

Main chỉ cần hai business meanings:

~~~text
Item10 hàng hóa: regular delivery-related billing, GI required theo fixture.
Item20 dịch vụ: order-related, bill từ order khi service release/block rule đạt.
~~~

Không tự chọn code dựa vào chữ “service”. Service scenario có thể dùng billing request hoặc process chuyên biệt khác ngoài main.

### 3.3. Order-related không nghĩa “không có logistics ở bất cứ đâu”

Một order-related flow có thể phụ thuộc supplier invoice, goods receipt, delivered quantity hoặc milestone theo cấu hình. Reference là order nhưng trigger có thể đến từ event khác.

Ngược lại, có order items không relevant cho delivery và không cần tạo một outbound delivery giả để billing. Việc “mọi thứ phải qua delivery để lên invoice” có thể làm sai quantity/status và stock movements.

### 3.4. Delivery-related không nghĩa copy toàn order

Nếu order 8 EA nhưng mới GI delivery 6 EA, main invoice cho6 EA.2 chưa giao vẫn là unfulfilled demand, chưa phải billable delivery quantity.

Billing không tự lấy8 vì order tổng8 nếu item đang dùng delivery-related rule của fixture. Nếu proposal ra8, kiểm exact reference/copy quantity/setup trước save.

### 3.5. One order, nhiều item behaviors

Một order có thể chứa:

~~~text
Item10:stock material8 EA, delivery-related.
Item20:service 1 AU, order-related.
Item30:text, không tạo invoice amount riêng.
~~~

Due-list eligibility và references phải được kiểm item level. Không chọn order header rồi kết luận mọi items được billed cùng lúc.

Khi source được tham chiếu qua order nhưng một item đã billed bằng delivery, hệ thống cần flow/status đúng để không bill lại từ order. Không lập invoice thủ công không references chỉ để “đủ tổng order”.

## 4. Case BR221: hàng hóa và dịch vụ

### 4.1. Dữ kiện chung

| Dữ kiện | Giá trị giả lập |
|---|---|
| Company/sales area | C221 / S221-D20-V20 |
| Sold-to/ship-to/payer | ST221 / SH221 / PY221 |
| Plant/storage location/shipping point | P221 / L221 / SP221 |
| Sales order | SO221 |
| Item10 | MAT221,8 EA,250.000 VND/EA |
| Item20 | SERV221,1 AU,500.000 VND/AU |
| Item10 carrying cost |150.000 VND/EA, cố định trong fixture |
| Opening material stock |20 EA unrestricted |
| Currency |VND |
| Tax/discount/freight/exchange differences |Không có trong fixture |
| Item10 billing |Delivery-related regular invoice, GI prerequisite |
| Item20 billing |Order-related, không delivery; service acceptance và release block trước billing |
| Confirmed goods portions |6 EA ở D1;2 EA ở D3 |
| Service readiness |Accepted ở D2; trước đó có billing block |
| Billing type target |F2 hoặc equivalent type đã chốt có copy paths đúng |
| Other payments/returns/cancellations |Không có trong main |

EA và AU là hai UoM khác nhau; không cộng8 EA+1 AU thành9 “đơn vị hàng”. AU chỉ là đơn vị service giả lập của fixture.

D1/D2/D3 là mốc lab, không phải ngày nguồn cung cấp. No-tax assumption phục vụ số học, không là hướng dẫn thuế cho giao dịch thật.

### 4.2. Business outcome

Đợt đầu giao6 EA, invoice goods 1.500.000. Dịch vụ accepted/released sau đó, invoice service 500.000. Hai invoices được tạo trong hai runs riêng để đọc rõ reference paths.

Tổng order value:

~~~text
Goods 8×250.000=2.000.000.
Service 1×500.000=500.000.
Total 2.500.000.
~~~

Sau goods 6 và service 1 được billed:

~~~text
Net billed goods 1.500.000 + service 500.000 =2.000.000.
Goods 2 EA tương đương500.000 còn chưa giao/bill.
~~~

Đây là amount bridge, không thay quantity ledgers theo từng UoM.

### 4.3. Sequence main

| Mốc | Event | Expected trọng tâm |
|---|---|---|
| B0 | SO221 saved | Goods 8 chưa GI; service 1 blocked; chưa invoice |
| B1 | D221A 6 created, chưa GI | Goods chưa eligible regular billing theo fixture; stock 20 |
| B2 | GI D221A 6 | Goods 6 đủ điều kiện nếu các gates khác đạt; stock 14 |
| B3 | Invoice goods 6 và post FI | Reference D221A/item; goods billed 6, amount 1.500.000 |
| B4 | Service accepted, authorized release block | Order item20 eligible1 AU |
| B5 | Invoice service 1 và post FI | Reference SO221/item20, amount 500.000 |
| B6 | Đến D3, delivery/GI/billing goods 2 | Goods total billed 8, stock 12, order fulfilled theo scope main |

Không bắt buộc số document names phải như aliases này. Điền actual IDs khi chạy lab.

### 4.4. Quantity ledger item10

| Mốc | Order EA | Delivery hiện hành EA | Net GI EA | Net billed EA | Chưa có delivery EA | Đã GI chưa billed EA | Stock EA |
|---|---:|---:|---:|---:|---:|---:|---:|
| B0 |8 |0 |0 |0 |8 |0 |20 |
| B1 |8 |6 |0 |0 |2 |0 |20 |
| B2 |8 |6 |6 |0 |2 |6 |14 |
| B3/B5 |8 |6 |6 |6 |2 |0 |14 |
| B6 |8 |8 |8 |8 |0 |0 |12 |

B1 có6 nằm trong delivery nhưng chưa GI. Không dùng “order 8−billed 0=8” làm billable quantity hôm nay;8 chưa billed gồm6 chưa GI và2 chưa delivery.

### 4.5. Quantity ledger item20

| Mốc | Order AU | Accepted/released AU | Net billed AU | Billing-open theo fixture |
|---|---:|---:|---:|---|
| B0–B3 |1 |0 |0 |Chưa eligible vì block/acceptance |
| B4 |1 |1 |0 |1 AU eligible |
| B5/B6 |1 |1 |1 |0 AU |

Không tạo delivery hoặc GI cho SERV221 trong main. Service acceptance là business gate được mô hình hóa bằng process/block release; không khẳng định mọi standard service item có sẵn một status tên “Accepted”.

### 4.6. Amount và accounting checkpoints

| Mốc | Stock value | Net COGS | Net invoice/revenue effect | Net AR |
|---|---:|---:|---:|---:|
| B0/B1 |3.000.000 |0 |0 |0 |
| B2 |2.100.000 |900.000 |0 |0 |
| B3 |2.100.000 |900.000 |1.500.000 |1.500.000 |
| B5 |2.100.000 |900.000 |2.000.000 |2.000.000 |
| B6 |1.800.000 |1.200.000 |2.500.000 |2.500.000 |

Bảng giả định invoices đã posted FI, immediate revenue accounting theo setup đơn giản và chưa payment. Main không mô hình service cost, tax hoặc deferred revenue.

Billing created nhưng chưa FI không được đặt vào cột “revenue effect posted” như đã xong. Giữ billing amount và accounting amount riêng nếu checkpoint dừng trước transfer.

## 5. Cấu hình billing type và proposal

### 5.1. Bắt đầu từ yêu cầu nghiệp vụ

Trước khi chọn/copy type, ghi:

~~~text
Document phục vụ invoice, credit/debit, pro forma hay cancellation?
Source nào được phép: order, delivery, billing document/request?
Có relevant cho FI hay không?
Ai là payer, currency/payment terms nào?
Cancellation type/process nào?
Outputs/eDocument nào?
Đánh số và roles theo business policy nào?
Các dates và accounting controls nào?
~~~

Không tạo custom billing type chỉ để đổi logo hoặc tên hiển thị nếu output configuration đáp ứng được; cũng không dùng pro forma thay invoice vì nó tạo được sớm.

### 5.2. Proposal khác permission

Order/delivery process có thể đề xuất billing type. Người dùng hoặc app có thể cho nhập alternative trong phạm vi hỗ trợ, nhưng proposal không thay copying control và prerequisites.

| Tình huống | Kết luận |
|---|---|
| System proposes F2 | Chưa chứng minh mọi source items eligible |
| User nhập F2 | Chưa chứng minh source→F2 copy path tồn tại |
| User nhập F8 | Có thể là pro forma, không phải regular invoice hoàn tất billing |
| Custom type giống F2 về tên | Phải đọc controls, copy paths và posting behavior thật |
| Alternative type bị chặn | Tra app restrictions, configuration và role, không ép qua API khác |

Main chốt type có hai source paths phù hợp cho goods và service. Không mặc định mọi standard/custom type có sẵn cả hai.

### 5.3. Checklist controls của type

- Business category và sign/economic intent.
- Cancellation type assignment.
- Numbering behavior theo deployment.
- FI transfer/posting block và account determination procedure.
- Partner determination ở relevant levels.
- Output/text procedures và country-specific integrations.
- Authorization và allowed use cases.
- Copying control từ các source types.
- Behavior của existing data khi đổi configuration.

Bài không yêu cầu thay toàn bộ configuration. Nếu tenant đã có type phù hợp, đọc và kiểm chứng trước. Nếu cần change, dùng isolated lab/customizing process được phép và ghi before/after.

### 5.4. Type và FI document type

Billing type F2 không phải FI document type. Billing document và accounting document có identifiers/statuses riêng và được nối qua references.

Khi FI posting lỗi, phải biết:

~~~text
Billing đã save hay chưa?
Posting bị intentionally blocked hay lỗi?
Accounting document đã được tạo chưa?
Company/year/currency của FI document?
Error thuộc account determination, tax, period hay dữ liệu khác?
~~~

Không đổi billing type ngẫu nhiên để qua lỗi FI. Nó có thể thay cancellation/output và làm sai business classification trong khi nguyên nhân account assignment vẫn còn.

### 5.5. Configuration record tối thiểu

~~~text
Requirement ID:
Source scenario và item categories:
Chosen billing type và lý do:
Proposal source:
Copy paths được dùng:
Billing quantity/pricing behavior:
FI relevance/transfer controls:
Cancellation type:
Partner/output/numbering controls:
Existing transactions affected:
Tests và expected results:
Owner/transport/change reference theo lab:
~~~

Configuration evidence phải đủ giải thích behavior. Chỉ chụp screen type key mà không thấy source/copy path không đủ chứng minh invoice lấy đúng quantity.

## 6. Copying control: source, điều kiện, quantity và giá

### 6.1. Chọn đúng direction

Trong main:

~~~text
Delivery type của D221A → invoice type, cho item10 goods.
Sales document type của SO221 → invoice type, cho item20 service.
~~~

Đây là hai copy paths dù cuối cùng cùng invoice type. Billing-document→billing-document là path khác, dùng cho các use cases như cancellation/correction theo configuration.

SAP mô tả copying control quyết định source types được tham chiếu, requirements, data flow, billable quantity và cách lấy/redetermine prices. [Copying Control — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/dc6fb6535fe6b74ce10000000a174cb4.html).

Không chỉnh path order→billing rồi mong sửa quantity delivery→billing nếu actual đang dùng direction khác.

### 6.2. Header và item

| Level | Hướng đọc |
|---|---|
| Header | Source/target types, requirements, header data, reference/assignment fields |
| Item | Source item category/context, copying requirement, quantity, pricing, data transfer |
| Result | Target item reference, quantity/UoM, conditions, status update và accounting data |

Field names/activities khác theo environment. Trong classic GUI, VTFA/VTFL/VTFF là examples cho các directions khi tenant cung cấp; trong Public Edition dùng configuration activities được hỗ trợ. Không mở transaction không tồn tại rồi kết luận capability thiếu.

### 6.3. Requirement không phải quantity routine

Copying requirement trả lời source có được copy theo conditions không. Quantity logic trả lời được bill bao nhiêu. Pricing/data transfer quyết định rates/conditions và fields.

Ba loại lỗi có thể khác nhau:

~~~text
Không tạo được item vì requirement không đạt.
Tạo được nhưng quantity 8 thay vì6.
Quantity6 đúng nhưng price/rate hoặc payer sai.
~~~

Không sửa quantity routine để vượt một business block. Không bỏ requirement chỉ để source xuất hiện trong invoice.

### 6.4. Quantity basis trong main

Item10:

~~~text
D221A quantity 6, GI 6.
Already regular-billed 0.
Billable fixture6 EA.
Invoice quantity 6, không phải order 8.
~~~

Item20:

~~~text
SO221/item20 quantity 1 AU.
Accepted/released1, already billed 0.
Billable fixture1 AU.
Invoice quantity 1 AU.
~~~

Nếu cùng order header được chọn, item10 không tự chuyển sang order quantity 8. Phải giữ đúng relevance/path của nó.

### 6.5. Data flow có nhiều nguồn

Delivery-related invoice thường dùng delivery quantity nhưng có thể lấy pricing/business data từ order và các nguồn theo rules. Không gọi “delivery-related” là mọi field đều copy trực tiếp từ delivery.

SAP nêu quantity có thể copy từ delivery, prices từ sales order và pricing có thể được redetermine theo pricing type. [Data Flow — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/e26fb6535fe6b74ce10000000a174cb4.html).

Main giả định price250.000/EA và500.000/AU được giữ theo agreement; phải kiểm target conditions để chứng minh, không chỉ nhân đơn giá ghi trong bài.

### 6.6. Pricing type và dates

Phân biệt:

- Pricing date để xác định relevant conditions.
- Billing date cho document/accounting process theo setup.
- Service-rendered/tax-related date khi applicable.
- GI/delivery date của logistics.
- Entry time khi document được tạo.

Một billing date mới không tự có nghĩa price mới hoặc tax date mới theo cùng cách. Copy rule và country/process configuration quyết định.

Clone PRICE221 có rate tại order 250.000 và condition mới260.000. Expected invoice là250.000 hay260.000 phải được chốt theo pricing type/agreement trước test; không gọi khác order là defect ngay.

### 6.7. Scale và partial quantity

Order 8 EA có pricing scale, delivery 6 EA. Copy unchanged và redetermine theo quantity 6 có thể tạo values khác nhau nếu setup dùng scales.

Main không có scale để số học rõ. Trong clone SCALE221, nêu:

~~~text
Scale basis:order 8 hay billed 6?
Rate/value conditions nào copied/redetermined?
Manual conditions nào giữ?
Rounding, header conditions và allocation thế nào?
Expected amount được owner xác nhận?
~~~

Không chia total order value theo6/8 một cách máy móc nếu có fixed charges, scales hoặc nonproportional conditions.

### 6.8. Không dùng copy-control change để che dữ liệu nguồn sai

Payer thiếu hoặc wrong tax classification phải sửa tại owner/source/process phù hợp. Data-transfer routine gán cứng một payer để invoices tạo được có thể làm sai các orders khác.

Nếu requirement hợp lệ nhưng source chưa đạt, xử lý source. Nếu logic được thiết kế sai thật, lập change với impact và tests; không sửa trực tiếp production configuration ngoài scope bài.

## 7. Điều kiện đủ để một item được bill

### 7.1. Gate model

~~~text
Billing-relevant item?
  → Source reference đúng?
    → Trigger/event đã đạt?
      → Due date/horizon phù hợp?
        → No effective billing block/incompletion/rejection?
          → Copy requirements và quantity open hợp lệ?
            → Data/pricing/partners/accounting inputs đủ?
              → Create/save billing document.
~~~

Đây là model phân tích, không phải mọi hệ thống kiểm theo thứ tự màn hình giống nhau. Một source có thể fail nhiều gates.

### 7.2. Regular delivery-related goods trong BR221

Expected trước B3:

| Gate | Evidence |
|---|---|
| Delivery-relevant và billing-relevant đúng | Item category/relevance và source path |
| D221A 6 tồn tại | Delivery/item và source SO221/item10 |
| GI 6 posted | Movement reference và GI status |
| Quantity chưa billed 6 | Billing flow/status, không có invoice active trước |
| Dates/selection phù hợp | Billing date và due-list filters |
| No effective block/incompletion | Actual flags/messages |
| Copy/pricing/partners đủ | Creation proposal và log |
| FI inputs nếu posting trong scope | Account/tax/company/period data hợp lệ |

GI là gate của fixture, chưa đủ tự động bảo đảm bill được. Billing block hoặc missing data vẫn có thể chặn.

### 7.3. Order-related service trong BR221

Expected trước B5:

~~~text
SO221/item20 tồn tại và relevant cho order-related billing.
Quantity1 AU, price500.000.
Service đã accepted theo business evidence.
Authorized owner đã release billing block.
Due date/horizon đúng.
Already billed 0.
Copy path order→invoice hỗ trợ item20.
Partners/pricing/accounting inputs hợp lệ.
~~~

Không tạo GI cho service để vượt gate thiếu acceptance. Nếu tenant không có built-in acceptance integration, phải mô tả process/block owner và evidence; không bịa một standard checkbox.

### 7.4. Billing block khác posting block

| Loại | Điểm kiểm | Expected effect cần xác minh |
|---|---|---|
| Billing block trên source/header/item/plan | Trước hoặc trong billing creation theo scenario | Ngăn hoặc hạn chế tạo billing khi block effective |
| Posting block/transfer suppression | Billing đã tạo | Chưa chuyển/post FI cho tới khi release/đạt conditions |
| Output block/error | Billing và có thể FI đã tồn tại | Chưa gửi/in output thành công |
| Payment/clearing state | Sau receivable | Chưa có hoặc chưa allocated cash |

Không gọi mọi trạng thái “blocked invoice”. Ghi exact layer vì recovery khác nhau.

Billing-block behavior có thể phụ thuộc billing type và configuration. Kiểm effective block đối với target type đang dùng; không suy chỉ từ thấy một code trên order.

### 7.5. Incompletion và rejection

Incompletion có thể liên quan general, shipping hoặc invoicing. Một source có thể đã GI nhưng thiếu data cần billing.

Rejection/closure của order item cũng phải được đọc theo exact reason/status and process. Không tự bỏ rejection để “bill cho đủ” nếu business đã hủy nghĩa vụ.

Khi report nói order chưa billed, hỏi phần đó còn relevant hay đã được đóng. “Chưa billed” không đồng nghĩa “eligible billing ngay”.

### 7.6. POD hoặc các gates bổ sung

Một số processes cần proof of delivery/customer acknowledgement hoặc rules khác trước billing. Main không có gate POD.

Nếu tenant có, GI posted chưa đủ. Thêm exact status/date/quantity và copy requirement vào test preparation. Không lấy process đơn giản để chứng minh gate POD có lỗi.

### 7.7. Data prerequisites

Payer, payment terms, currency, addresses, sales/company assignments, material/customer account-assignment groups, tax/pricing data hoặc account determination có thể ảnh hưởng billing/FI.

Không mọi lỗi đều ngăn save billing tại cùng thời điểm. Phân biệt lỗi creation với document đã save nhưng FI transfer fail; giữ target ID nếu đã tồn tại.

## 8. Billing due list và thao tác tạo

### 8.1. Due list là worklist theo selection

Không thấy source trong list có thể do:

~~~text
Đang chọn delivery-related nhưng source là order-related.
Billing date nằm ngoài horizon.
Sai sales area/payer/customer filters.
Source chưa trigger hoặc còn block.
Quantity đã billed hoặc không relevant.
Scenario/app list không bao phủ loại source.
Update/queue/extract chưa đồng bộ.
~~~

Không lập invoice không reference chỉ vì một filter đang sai.

SAP Learning mô tả due list tập hợp các sources đủ điều kiện cho các luồng order/delivery và kiểm triggers/blocks. Khi dùng, cần đọc đúng scenario và không suy tất cả invoices luôn tự posted FI thành công. [Processing Standard and Collective Billing — SAP Learning](https://learning.sap.com/courses/applying-business-processes-in-sap-s-4hana-sales-execution-and-order-management/processing-standard-and-collective-billing_b4e2a7c9-3d1f-4b85-9c6a-2f7e4d8b3c91).

### 8.2. Run hàng hóa

1. Chọn relevant app và delivery-related selection.
2. Ghi horizon, organizational filters và target type/defaults.
3. Tìm D221A/item, đọc proposed6 EA.
4. Kiểm GI 6, no prior active billing và gates khác.
5. Create/simulate theo app capability, đọc log.
6. Save và ghi billing ID/item reference.
7. Đọc lại quantity 6, amount 1.500.000 và statuses.
8. Kiểm FI posting/result riêng.
9. Ghi B3 và evidence.

Simulation/proposal không phải saved invoice. Nếu create chạy thành công nhưng client timeout, tra target trước retry.

### 8.3. Run dịch vụ

1. Xác nhận acceptance và block release có authority.
2. Chọn order-related selection phù hợp.
3. Tìm SO221/item20, proposed1 AU.
4. Kiểm chỉ item20 được billed từ order trong main.
5. Save invoice service và đọc source reference.
6. Kiểm amount 500.000 và FI status.
7. Ghi B5, source billed 1 AU và không có outbound movement service.

Nếu chọn SO221 mà proposal đưa goods 8 từ order, dừng để kiểm relevance/copy path; không save rồi dự định credit sau cho xong.

### 8.4. Interactive và scheduled

Interactive thuận cho xem proposal/log của từng case. Scheduled run cần filters, variant/job, cutoff, result log và duplicate/concurrency controls.

Hai users/jobs cùng chọn source có thể cần lock/status management của process. Không suy hai clicks nghĩa hai invoices hợp lệ. Đọc actual IDs/source quantities sau run và xử lý errors/retries theo scope.

Không sửa quantity report để giấu duplicate thật; cũng không reverse invoice chỉ vì một job log lặp dòng thông báo khi target chỉ có một document.

### 8.5. Entry points

Create Billing Documents, Manage Billing Documents và Schedule Billing Creation là các ví dụ theo availability. Classic VF01/VF04/VF03 là examples khi deployment cung cấp.

Bài ưu tiên business actions và readback. Một transaction code không chứng minh role đủ, copy rule đúng hoặc invoice FI-posted.

## 9. Quantity và trạng thái billing

### 9.1. Billed, billable và remaining demand

Ở B3 của item10:

~~~text
Order 8.
GI 6.
Billed6.
Đã GI chưa billed 0.
Chưa delivery 2.
Chưa billed tổng2.
Billable thêm hôm nay theo main0 nếu2 chưa giao.
~~~

Không đổi label “unbilled2” thành “due-to-bill2” khi trigger của2 chưa đạt.

### 9.2. Công thức chỉ cho fixture sạch

Với item10 main:

~~~text
Order quantity
= net GI + quantity trong delivery chưa GI + chưa có delivery.

Net GI
= net billed quantity + GI quantity chưa billed,
khi không có prebilling, cancellations, credits hoặc special quantity rules.
~~~

Công thức thứ hai không là luật universal của SAP. Pro forma, order-related invoicing before shipment, billing plan và returns làm cần model riêng.

### 9.3. Already billed và chống double billing

After B3, chọn lại D221A không được coi6 vẫn billable chỉ vì delivery quantity vẫn6. Billing history/status và quantity rules phải ngăn regular billing trùng theo process.

Nếu cancellation invoice xảy ra ở clone, source có thể open lại billing theo rules. Trừ cancellation theo references/status đúng; không simply xóa original invoice row khỏi audit history.

### 9.4. Partial billing của một delivery

Main bill toàn delivery 6 một lần. Nếu muốn bill chỉ4 của delivery 6, phải xác nhận scenario/capability/relevance/copy rule hỗ trợ partial billing; không giả định mọi F2 input cho sửa quantity tự do.

Clone PART221 chỉ được dựng sau khi chốt:

~~~text
Delivery 6 đã GI.
Lần billing đầu4 có được phép?
Remaining2 nằm ở source status/quantity nào?
Lần sau2 được chọn và chống duplicate ra sao?
Amounts/pricing allocation theo quantity có đúng?
~~~

Không dùng partial delivery 6/2 của order 8 để suy partial billing4/2 trên cùng delivery 6 đã được hỗ trợ.

### 9.5. Item status và header status

Một order có goods partial và service billed hết có thể có header tổng hợp khác từng item. Đọc item10 residual 2 và item20 complete1 AU riêng.

Một delivery completed shipping chưa tự complete billing. Một invoice completed output chưa tự cleared payment.

Khi báo “order complete”, nêu dimension: delivery, billing, overall processing hay customer obligation; không dựa vào một chữ Complete không context.

## 10. Mixed order và collective billing

### 10.1. Hai source paths có thể hội tụ

Clone MIX221 giữ dữ kiện goods 6 đã GI và service 1 đã accepted/released, nhưng chưa tạo invoices riêng.

Business muốn một invoice:

~~~text
Goods item: reference D221A/item,6 EA,1.500.000.
Service item: reference SO221/item20,1 AU,500.000.
Target invoice total 2.000.000.
~~~

Chỉ được kỳ vọng một invoice khi target type/copy paths, partner/currency/dates và grouping criteria compatible. Cùng sold-to hoặc cùng order number chưa đủ bảo đảm combination.

Main hai invoices là do hai runs riêng. Clone một invoice không thay quantity hoặc tạo thêm revenue; khác document grouping.

### 10.2. Quantity references không bị gộp mất

Một invoice có hai items không biến goods 6 EA và service 1 AU thành7 EA. Giữ references/UoM/pricing riêng.

Report theo invoice header có thể total amount 2.000.000 nhưng quantity phải theo item/material/UoM. Không phân bổ full header amount 2.000.000 cho mỗi source item.

### 10.3. Split criteria cần kiểm

| Nhóm | Câu hỏi |
|---|---|
| Payer/partners | Effective payer và header data có phù hợp một invoice không? |
| Currency | Các items có cùng billing currency theo process không? |
| Billing date | Dates/rules có cho cùng document không? |
| Payment terms/business data | Có header incompatibility không? |
| Organization/type | Target type và organizational assignments phù hợp? |
| Copy/data transfer | Có combination/split-relevant fields hoặc routines? |
| User/run settings | Có yêu cầu separate invoice per source/item không? |
| Custom logic | Có extension bổ sung criterion không? |

Field khác là clue, chưa tự chứng minh root cause. Dùng split analysis/log nếu capability có, và đọc effective source/target data tại thời điểm tạo.

### 10.4. Không ép gộp bằng thay payer

Nếu goods và service có payers thật khác nhau, không đổi payer để ra một invoice rồi gửi thủ công chia tiền. Business cần quyết định hợp lệ về parties/process.

Tương tự, không xóa reference/assignment fields có ý nghĩa chỉ để suppress split. Một custom data-transfer change có thể ảnh hưởng all invoices dùng path đó; cần impact và regression scope.

### 10.5. Collective billing không nghĩa billed cả phần chưa due

Một run chọn nhiều sources vẫn phải kiểm từng item eligibility. MIX221 không được kéo goods 2 tương lai vào invoice 2.000.000.

Nếu source thứ ba bị block, record phải ghi nguồn đó excluded/failed và reasons. Không chia đều invoice total cho mọi rows được selection ban đầu.

## 11. Pro forma, billing plan và các nhánh riêng

### 11.1. Pro forma không thay regular invoice

SAP mô tả F5 tham chiếu order, F8 tham chiếu delivery; pro forma không post FI và không cập nhật regular billing status của source. Delivery-related pro forma không cần GI như regular delivery invoice của luồng chuẩn. [Creating a Pro Forma Invoice — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/1e70b6535fe6b74ce10000000a174cb4.html?locale=en-US&q=CDS+Views+for+Billing+and+Invoicing&state=PRODUCTION&version=2025.001).

Clone PRO221 ở B1, D221A 6 chưa GI:

~~~text
Có thể tạo delivery pro forma theo supported setup.
Stock vẫn20, net GI 0.
Không có customer AR/revenue posting do pro forma.
Regular invoice 6 chưa được coi completed chỉ vì có pro forma.
~~~

Không gắn pro forma amount vào posted revenue report. Một PDF thương mại cho customs/planning có mục đích riêng và cần label đúng.

### 11.2. Repeated pro forma

Pro forma có thể được tạo nhiều lần mà source regular billing chưa complete. Đếm pro forma documents không là count customer invoices đã tạo receivable.

Nếu pro forma cũ sai, dùng lifecycle/change/complete behavior của product, không mặc định dùng regular cancellation type. Giữ version/output history đúng policy.

Main không yêu cầu tạo pro forma; nhánh này giải thích exception khi người dùng nói “delivery chưa GI mà đã có invoice”.

### 11.3. Billing plan

Clone PLAN221 độc lập có contract/service value 1.000.000 VND, hai milestones:

| Milestone | Amount | Readiness |
|---|---:|---|
| M1 |300.000 |Due/released |
| M2 |700.000 |Future/blocked theo fixture |

Order-related reference không cho phép bill cả1.000.000 chỉ vì order đã save. Billing-plan dates, blocks/statuses và rules quyết định portion nào due.

Expected đợt đầu300.000, remaining plan700.000. Không suy quantity 0,3 AU trừ khi scenario thực sự mô hình theo quantity đó; milestone amounts và physical/service quantities có thể khác semantics.

### 11.4. Down payment request

Down-payment request và final invoice là các objects/processes riêng. Không coi mọi billing-plan document là posted revenue invoice.

Nếu tenant dùng down payments, cần model request, incoming payment, clearing/settlement và final invoice đúng scope. Main không có down payment; không thêm cash hoặc giảm AR của BR221 theo giả định.

### 11.5. Third-party order

Clone THIRD221 có order 10 EA, supplier invoice receipt 6 EA. Customer billing được cấu hình order-related theo supplier-invoice quantity, không có outbound delivery nội bộ của doanh nghiệp cho items đó.

SAP Learning mô tả third-party billing có thể chờ supplier invoice và dùng quantity đó, dù customer invoice reference là sales order. [Billing the Customer in Third-Party Order Processing — SAP Learning](https://learning.sap.com/courses/configuring-cross-application-processes-in-sap-s-4hana-sales-and-procurement/billing-the-customer-in-third-party-order-processing_bc5dda8c-5cc9-4b21-983a-0adfb94227f9).

Expected billable 6 theo clone, không tự10; kiểm invoice receipt/copy rule và already billed. Không tạo outbound delivery giả để satisfy GI gate của main vì clone dùng different process.

### 11.6. Order-related theo delivered quantity

Một order-related model có thể dùng delivered cumulative quantity làm basis theo relevant configuration. Vì vậy “source order” không đồng nghĩa “quantity luôn order total”.

Nếu gặp scenario này, ghi source reference, trigger, quantity rule và status semantics. Không đổi reference thành delivery chỉ vì quantity giống delivered quantity.

### 11.7. Credit/debit và returns

Credit/debit memo có commercial direction khác normal invoice. Source có thể là request hoặc billing reference; target type, signs, blocks và approval requirements riêng.

Returns có logistics/receipt và credit process riêng. Một credit memo không tự là GI reversal hoặc return receipt.

Bài chỉ giới thiệu để tránh chọn nhầm billing type. Không dùng G2/L2 để khắc phục invoice quantity sai mà chưa tra source/cancellation/correction plan.

### 11.8. Intercompany và external billing

Intercompany billing, advanced intercompany, billing document requests từ external systems và subscription/service processes có nguồn, parties và accounting chain khác.

Không áp payer/customer AR bridge của BR221 cho mọi invoice type. Chốt legal entities, reference types, integration ownership và amounts trước.

Nếu capability không có trong tenant lab, ghi NOT RUN cho nhánh đó; không dựng screenshots giả hoặc suy từ main F2.

## 12. Billing, FI và revenue

### 12.1. Năm mốc riêng

~~~text
Source đủ điều kiện
→ billing saved
→ accounting posted nếu relevant và transfer thành công
→ output/eDocument xử lý
→ cash received/cleared theo payment process.
~~~

Revenue recognition có thể theo accounting model riêng, không nhất thiết trùng đủ năm mốc này. Bài main giả định immediate standard revenue posting để minh họa; không dạy một nguyên tắc ghi nhận doanh thu pháp lý chung.

### 12.2. Main accounting bridge

| Event | Debit minh họa | Credit minh họa |
|---|---|---|
| GI 6 goods |COGS 900.000 |Inventory900.000 |
| Invoice goods 6, FI posted |Customer AR 1.500.000 |Goods revenue 1.500.000 |
| Invoice service 1, FI posted |Customer AR 500.000 |Service revenue 500.000 |
| GI 2 cuối |COGS 300.000 |Inventory300.000 |
| Invoice goods 2, FI posted |Customer AR 500.000 |Goods revenue 500.000 |

Không có tax/service cost trong fixture. Actual account numbers, account-assignment objects và currency views phải đọc từ tenant.

GI làm stock/COGS theo material process; invoice goods không giảm stock thêm lần nữa. Service invoice không tự giảm stock MAT221.

### 12.3. Created nhưng chưa FI

Clone NOFI221: goods invoice 6 saved, posting blocked/error; stock 14, GI 6.

~~~text
Billing quantity 6 và amount 1.500.000 có document thật.
Stock/COGS của GI vẫn14/900.000.
FI revenue/AR từ invoice chưa được kết luận posted.
~~~

Không tạo invoice 6 thứ hai để sửa FI transfer. Tra original billing ID, posting state/log và data/account assignment; release/reprocess đúng document nếu supported.

Một target invoice tồn tại có thể đã consume source billing eligibility dù FI chưa post. Không suy “không thấy AR” nghĩa source chưa billed và có thể tạo lại.

### 12.4. Posted nhưng chưa output

Clone OUT221: billing/FI thành công, output gửi lỗi.

Receivable có thể đã tồn tại dù khách chưa nhận output. Sửa output/version/recipient/process đúng scope; không hủy invoice mặc định chỉ để gửi lại PDF.

Nếu output có country-specific eDocument restrictions, xử lý đúng solution. Bài không áp một thứ tự cancellation pháp lý cho mọi địa phương.

### 12.5. Posted nhưng chưa paid

B5 của main có AR 2.000.000 vì chưa payment. Không gọi invoice 2.000.000 là cash collected.

Payment/currency differences/clearing/residuals thuộc FI flow riêng. Nối billing→accounting→customer items/clearing references thay vì suy từ invoice print status.

### 12.6. Revenue recognition

Tên chương “Billing và doanh thu” không có nghĩa mọi billing type tạo revenue ngay. Pro forma không FI; down-payment requests và deferred/revenue-accounting scenarios cần model riêng.

Đối với event-based revenue recognition hoặc SAP Revenue Accounting and Reporting, phải bổ sung contract/performance obligations/events/postings theo scope. Không dùng invoice amount thay recognized revenue khi chưa có bridge.

Main “revenue 2.000.000” chỉ có hiệu lực dưới assumptions đã nêu. Một implementation khác có deferred revenue cần expected accounting khác mà quantity/reference billing vẫn có thể đúng.

### 12.7. Cancellation và rebilling

Clone CANCEL221: goods invoice 6 đã FI, sau đó được hủy bằng supported cancellation.

Cần giữ original/cancellation references, accounting offset và source billing status. Billing cancellation không tự reverse GI 6 hoặc tăng stock từ14 về20.

Nếu source regular billing mở lại, rebill phải dùng correct references/amounts và tránh automatic job chạy trước correction. Không xóa original invoice khỏi audit để net amount nhìn đúng.

### 12.8. Sửa giá khác sửa quantity logistics

Nếu quantity 6/GI đúng nhưng price sai, correction commercial/billing không tự cần đảo logistics. Nếu delivery/GI quantity sai, money-only credit không tự sửa stock/COGS/source flow.

Chọn correction theo root business error và dependencies. Bài không yêu cầu thực hiện correction trong main; đây là phạm vi cần handoff khi billing test phát hiện discrepancy.

## 13. Chẩn đoán theo từng lớp

### 13.1. Source không xuất hiện trong due list

Runbook:

1. Xác nhận source/item và scenario.
2. Đọc billing relevance thực tế.
3. Chọn đúng order/delivery selection.
4. Kiểm dates/horizon/organizational filters.
5. Kiểm trigger GI/plan/receipt/acceptance tương ứng.
6. Kiểm effective blocks, incompletion và rejection.
7. Kiểm active billing/cancellation history.
8. Đọc copying requirements/logs và update/integration state.
9. Ghi actual reason trước khi thay configuration.

Đừng bắt đầu bằng xóa billing block nếu chưa biết ai đặt và vì sao. Đừng đổi target type sang pro forma để chứng minh regular invoice “đã tạo được”.

### 13.2. Source có trong list nhưng creation fail

Phân biệt proposal item với saved target. Đọc message theo source line:

~~~text
Source/item:
Proposed type/quantity/UoM:
Creation requirement/message:
Header/item data đang thiếu:
Target ID có tồn tại sau failure/timeout không:
FI transfer có chạy không:
~~~

Nếu target đã tồn tại, không gọi lại create chỉ vì UI kết thúc bằng error ở bước sau. Tra document flow và result log để tránh duplicate.

### 13.3. Quantity sai

| Actual | Kiểm |
|---|---|
| Goods invoice 8 thay vì6 | Source reference, relevance, copy quantity và already-billed logic |
| Service không được bill | Block/acceptance, due selection, order copy path |
| Goods 6 được bill lại6 | Original/cancellation state, active billing refs và concurrency |
| Invoice chỉ có service | Goods GI/filters/requirements, không tự là split error |
| Report total quantity 7 EA | Heterogeneous UoM và item aggregation |
| Report goods billed 12 sau cancellation6 | Signs/reference/status selection |
| Remaining demand2 bị gọi due-to-bill2 | Trigger/date và billable quantity definition |

Kiểm transaction data trước routine changes. Source quantity sai có thể do prior actions; copy logic đúng vẫn tạo target theo source sai.

### 13.4. Amount sai

Đọc target pricing elements, rates/base/scale, quantity/UoM, dates, rounding, manual/header conditions và currencies.

Không lấy order header2.500.000 rồi kỳ vọng invoice goods 6 cũng2.500.000. Không tính service fixed amount bằng goods quantity.

Nếu FI amount khác billing amount, so cùng currency/ledger/tax scope và account lines trước kết luận. Main no-tax không bao phủ gross/net/tax differences thật.

### 13.5. Split không mong muốn

Kiểm creation runs/options, compatible header data, copy transfer rules và split analysis. Hai invoices trong main là do hai runs có chủ ý; không là configuration defect.

Trong MIX221 expected một invoice, actual hai cần reason. Cùng total 2.000.000 chưa đủ pass grouping requirement; nhưng cũng không sai monetary quantity chỉ vì count documents khác.

### 13.6. Status nói complete nhưng quantity khác

Có thể do billing relevance khác, plan completion, closure/rejection/cancellation hoặc report dùng wrong baseline. Đọc exact dimension và history.

Nếu item10 billed 6/order 8 theo main, status “complete” của D221A 6 có thể đúng; header SO221 vẫn còn2 hàng chưa giao. Không đổi status trên report để mọi objects cùng “complete”.

### 13.7. Timeout và message chậm

Trước retry:

~~~text
Có billing target ID/source reference chưa?
Có accounting document chưa?
Request/job/message nào đã xử lý?
UI timeout ở create, FI transfer hay output?
Có retry tự động đang chạy?
Source billing eligibility đã thay đổi chưa?
~~~

Một error output sau invoice creation không cho phép tạo thêm invoice. Một missing acknowledgement không chứng minh target chưa post.

## 14. Thực hành cấu hình có kiểm soát

### 14.1. Before/after theo requirement

Nếu lab cần thêm copy path hoặc custom type:

1. Ghi requirement và baseline behavior.
2. Xác nhận source/target types, item contexts và intended trigger.
3. Đọc existing controls trong phạm vi được phép.
4. Thiết kế change nhỏ nhất đáp ứng yêu cầu.
5. Ghi type/relevance/copy rules/quantity/pricing/partners/posting/output impacts.
6. Thực hiện qua supported configuration environment.
7. Test positive và negative phù hợp.
8. Readback configuration và transaction results.
9. Bàn giao change reference và residual risks.

Không chỉnh existing transactions bằng direct table update. Không giả định changing default master/config tự cập nhật mọi order/delivery cũ.

### 14.2. Minimum test khi đổi relevance

Relevance thay có thể đổi trigger, quantity basis và status updates. Cần kiểm:

- Source mới và source đã tồn tại theo copy/default behavior thực tế.
- Partial fulfillment và already-billed quantities.
- No-GI/block/future-date negative cases.
- Correct reference và status nơi cần update.
- Pricing/FI/output/cancellation path.
- Mixed items và grouping nếu requirement có.
- Retry/concurrency hoặc job scope liên quan.

Không thêm test mọi product nếu ngoài scope; tests phải kiểm material behavior của change.

### 14.3. Không dùng production như fixture sạch

Bài dùng dữ liệu giả lập. Khi tenant có live orders, không thay billing relevance hoặc release controls chỉ để học.

Trong lab, chốt authority và data scope trước mutations. Nếu chỉ được read, có thể hoàn thành diagnosis/evidence và ghi NOT RUN cho actions; không giả tạo execution result.

## 15. Runbook BR221 và checkpoints

Đây là kế hoạch thực hành, không là execution log. Chỉ đánh PASS sau khi có actual/evidence trên tenant.

### 15.1. Trước billing

1. Chốt scope/release và values của BR221.
2. Đọc SO221 item10/20, quantities/UoM và prices.
3. Kiểm actual item categories và billing relevance.
4. Kiểm source→target copy paths của goods/service.
5. Chốt goods GI gate và service acceptance/block release.
6. Kiểm partners/payer, dates, currency, pricing và data cần FI.
7. Đọc document flow để không có prior active billing ngoài fixture.
8. Ghi B0 và opening stock 20, value 3.000.000.

Nếu source đã billed hoặc stock khác20, không chạy expected balances của fixture sạch lên state đó. Clone/reset theo lab process hoặc ghi assumptions khác rõ ràng.

### 15.2. Test no-GI tại B1

~~~text
Input:
D221A 6 đã tạo, chưa GI.
Service còn block.

Action:
Đọc regular billing eligibility/proposal/log trong scope được phép.

Expected:
Goods 6 chưa bill regular theo GI gate của fixture.
Service 1 chưa bill theo block/acceptance rule.
Stock 20; chưa FI billing.
~~~

Đừng đổi target type sang F8 rồi coi test regular invoice PASS. Nếu tenant cho behavior khác, ghi actual và kiểm exact requirement/relevance; chưa đủ căn cứ kết luận hệ thống lỗi.

### 15.3. Goods billing B2→B3

1. GI 6 và đọc movement/status thực tế.
2. Kiểm stock 14, COGS 900.000 theo assumptions.
3. Chọn delivery-related due-list scope.
4. Tìm D221A 6, proposal6 và relevant dates.
5. Create/save invoice goods.
6. Đọc target item source reference D221A/item.
7. Kiểm6 EA, price250.000, net1.500.000.
8. Tra accounting status/document, AR/revenue effects.
9. Kiểm source billing state và goods residual 2 chưa eligible.
10. Lưu B3 evidence.

Nếu invoice saved nhưng FI fail, dùng branch NOFI221, không ghi B3 full PASS cho accounting.

### 15.4. Service billing B4→B5

1. Ghi service acceptance evidence và owner.
2. Authorized release effective billing block.
3. Chọn order-related due-list scope.
4. Tìm SO221/item20, proposal1 AU.
5. Kiểm goods item10 không bị bill8 từ order.
6. Create/save service invoice.
7. Đọc source reference, quantity 1 AU, amount 500.000.
8. Kiểm FI status/AR/revenue theo scope.
9. Kiểm service billing complete, no material GI cho service.
10. Lưu B5 và total billed amount 2.000.000.

Acceptance evidence và block release là hai facts có thể liên quan; không bỏ evidence customer/business readiness chỉ vì field block đã blank.

### 15.5. Đợt cuối B6

1. Đến D3, xác nhận goods 2 chưa nằm trong active delivery khác.
2. Tạo D221B 2, pick/GI 2 theo process.
3. Đọc net goods GI 8 và stock 12.
4. Bill D221B 2 với amount 500.000.
5. Đọc goods net billed 8, service billed 1 AU.
6. Kiểm total billed 2.500.000, AR/revenue effects theo main.
7. Kiểm source/item statuses ở delivery và billing dimensions.
8. Lưu final flow và result.

Không bill2 trước chỉ để total invoice bằng order 2.500.000 trong khi delivery-related trigger chưa đạt.

### 15.6. Nếu quy trình dừng giữa chừng

| State | Ghi nhận | Next action |
|---|---|---|
| GI 6 xong, invoice chưa tạo | Stock 14, GI 6, billable 6 nếu gates đủ | Sửa creation cause rồi bill source6 |
| Invoice 6 saved, FI blocked | Billing ID và source state thật | Release/reprocess FI đúng document |
| Service accepted nhưng block chưa release | Acceptance có, eligibility chưa đạt | Đúng owner xử lý block |
| Service invoice xong, goods 2 chưa due | Service complete, goods residual 2 | Chờ fulfillment/due condition |
| Output error sau FI | Billing/FI có, output pending | Sửa output theo version/recipient |
| Client timeout | Target existence chưa rõ | Tra source/target/log trước retry |

Resume từ state đã xác minh, không chạy lại toàn runbook bằng cách tạo thêm invoices.

## 16. Bộ evidence và mẫu kết quả

### 16.1. Evidence map

| Mã | Nội dung cần giữ |
|---|---|
| E-SCOPE |Product/deployment/release, roles, app, cutoff và fixture assumptions |
| E-TYPE |Target billing type, business purpose, proposal và relevant controls |
| E-RELEVANCE |Item category/relevance và trigger/source mapping |
| E-COPY |Đúng copy direction, header/item requirements, quantity/pricing/data flow |
| E-SOURCE |SO221 items, dates, prices, blocks, prior billing và quantities |
| E-GI |Delivery/source links, GI documents, stock và quantities |
| E-SERVICE |Acceptance/release authority, effective block và due state |
| E-DUE |Filters/horizon, proposed source/items, quantity và logs |
| E-BILL |Saved billing IDs/items, references/UoM/pricing/statuses |
| E-FI |Accounting transfer/documents, signed amounts/currency và AR/revenue |
| E-OUTPUT |Output/eDocument/recipient/version/error hoặc sent state theo scope |
| E-FLOW |Source→delivery/order→billing→accounting chain và cancellation nếu có |
| E-RESULT |Expected/actual, deviations, owners và PASS/FAIL/BLOCKED/NOT RUN |

Ảnh cần thấy object key và context, không chỉ một ô amount. Nếu dùng API/export, giữ filters, field meanings và timestamp/cutoff.

Không đưa credentials hoặc dữ liệu khách thật vào bài thực hành chia sẻ. Evidence của clone phải gắn clone ID để không trộn với main.

### 16.2. Execution record

~~~text
Case/clone:
Environment/deployment/release:
Executor/role:
Timestamp/cutoff:

Business requirement:
Source document/type/item:
Item category/billing relevance:
Trigger và readiness evidence:
Target billing type/proposal:
Copy direction và requirements:
Quantity basis/UoM:
Pricing behavior/dates:
Blocks/incompletion/rejection:
Prior billing/cancellation refs:

Action/app/API/job/selection:
Expected:
Actual source/proposed/billed quantity:
Actual amount/currency/conditions:
Saved billing IDs/items và references:
FI status/document/effects:
Output status:
Source residual/status:

Evidence IDs:
Result:
Deviation:
Owner/next action:
~~~

Không cần mọi row cho test chỉ đọc một field, nhưng phải giữ các facts quyết định kết luận. Test no-GI cần GI state; test FI transfer cần accounting evidence, không chỉ invoice number.

### 16.3. Defect template

~~~text
Title:
Invoice goods lấy8 EA từ order thay vì delivery 6 EA.

Scope:
Product/release, source/target types, item category,
copy direction và billing app/run settings.

Preconditions:
Order 8 EA; delivery 6 EA đã GI;
2 chưa delivery; không prior active billing.

Steps:
Exact selection/action và proposed/saved target.

Expected:
Invoice 6 EA, reference delivery/item, amount 1.500.000.

Actual:
Ghi exact quantity/reference/amount và messages.

Evidence:
E-RELEVANCE, E-COPY, E-SOURCE, E-GI, E-DUE, E-BILL.

Impact:
Nguy cơ bill trước2 EA hoặc duplicate phần còn lại.

Owner:
SD billing/configuration/data owner theo evidence.
Root cause chưa xác nhận nếu chưa đọc controls.
~~~

Đây là mẫu mô tả, không khẳng định một defect thực tế đã xuất hiện.

### 16.4. Blocker template

~~~text
Status:
BLOCKED tại bước service billing.

Observed:
Service acceptance có evidence.
Order item20 còn effective billing block.
Executor không có role release; chưa tạo invoice.

Expected prerequisite:
Owner release sau khi kiểm business readiness.

Preserved state:
Goods invoice 6/FI đã xong nếu có;
service net billed 0; không có delivery service.

Next owner/action:
Tên vai trò và exact object/block cần xử lý.
~~~

Không sửa block bằng quyền khác hoặc chạy API để vượt role chỉ vì cần kết thúc bài test.

### 16.5. Kết luận theo evidence

- PASS: actual đáp ứng expected trong scope và có evidence.
- FAIL: discrepancy đã xác minh so với expected đã chốt.
- BLOCKED: capability/role/data/prerequisite chưa đủ.
- NOT RUN: chưa chạy hoặc ngoài scope.
- UNKNOWN: chưa đủ readback để xác định state; không xem như không có posting.

Một branch như billing plan hoặc third-party không được PASS theo suy luận từ main goods/service.

## 17. Ma trận kiểm chứng đề xuất

Các rows là thiết kế test cho lab, không là kết quả tenant đã chạy.

| ID | Tình huống | Expected trọng tâm |
|---|---|---|
| T01 |Preflight BR221 |Goods 8 EA/service 1 AU, prices, stock 20 và assumptions đúng |
| T02 |Đọc billing type |Phân biệt invoice/pro forma/cancellation và controls |
| T03 |F2 từ hai sources |Không suy source chỉ từ type; copy paths/relevance phù hợp |
| T04 |Item10 relevance |Regular delivery-related theo fixture |
| T05 |Item20 relevance |Order-related, no delivery trong main |
| T06 |B1 no GI |Không regular-bill goods 6 trước GI gate |
| T07 |B2 GI 6 |Stock 14/COGS 900.000; eligible nếu gates khác đạt |
| T08 |Goods billing6 |Reference delivery,6 EA, amount 1.500.000 |
| T09 |Bill lại D221A |Không tạo duplicate regular 6 theo flow/status rules |
| T10 |Service còn block |Chưa eligible dù order saved |
| T11 |Service accepted/released |Order item20 eligible1 AU |
| T12 |Service invoice |Reference order,1 AU, amount 500.000, no stock GI |
| T13 |Wrong due selection |Order-related source có thể bị filter; không kết luận mất source |
| T14 |Future billing date |Phân biệt not selected today và total unbilled |
| T15 |Incomplete billing data |Log chỉ rõ gate; không thay relevance ngẫu nhiên |
| T16 |Copy path thiếu/sai direction |Chẩn đoán source→target đúng, không chỉnh path khác |
| T17 |Quantity8 thay vì6 |Tra relevance/reference/copy quantity trước save |
| T18 |Pricing copy/redetermine |Expected theo rule/date/agreement, không mặc định luôn giữ giá |
| T19 |SCALE221 |Quantity basis/scale/fixed conditions được chốt |
| T20 |MIX221 compatible |Một invoice 2.000.000 nếu grouping requirements đạt |
| T21 |MIX221 incompatible |Split reason rõ, không thay payer để ép gộp |
| T22 |Mixed UoM |Không cộng6 EA+1 AU thành7 EA |
| T23 |PRO221 trước GI |Pro forma behavior riêng, no FI/no regular billing completion |
| T24 |Repeated pro forma |Không tính như regular invoices/AR trùng |
| T25 |PLAN221 M1 |Bill300.000, future700.000 theo plan/status |
| T26 |THIRD221 receipt 6/order 10 |Billable6 theo supplier-invoice rule đã chốt |
| T27 |NOFI221 |Billing saved khác FI posted; không create lần2 |
| T28 |OUT221 |Output fail không tự xóa receivable hoặc cần invoice mới |
| T29 |CANCEL221 |Billing cancellation không reverse GI/stock |
| T30 |Partial billing capability |Chỉ kỳ vọng4/2 trên delivery 6 khi scenario hỗ trợ |
| T31 |Scheduled retry/timeout |Tra target/source/log và tránh duplicates |
| T32 |B6 goods 2 cuối |Net goods GI/billed 8, stock 12, total 2.500.000 |
| T33 |Header/item statuses |Goods partial/service complete không bị gộp nghĩa |
| T34 |FI document type |Không nhầm với billing type/number |
| T35 |Revenue recognition branch |Không lấy invoice amount thay recognized revenue khi ngoài main |
| T36 |Report joins/cutoff |Không nhân quantity/amount theo detail rows/snapshots |
| T37 |Effective block theo type |Kiểm target type/rule thật và authority release |
| T38 |Custom type change |Copy/posting/cancellation/output impacts được kiểm |

### 17.1. Negative tests cần expected hợp lệ

Không bịa error code/text khi chưa chạy. Một source chưa đạt gate có thể không được chọn, có proposal warning hoặc creation error tùy app/process.

Expected của T06 là không tạo regular bill trái GI gate đã chốt, không phải một message string chung cho mọi release.

T20 cũng không hứa một invoice chỉ nhờ cùng payer. Cần fixture compatible đầy đủ và run options phù hợp trước khi expected count1 có ý nghĩa.

### 17.2. Không cộng clones

PRO221, PLAN221, THIRD221 và CANCEL221 là các ca độc lập. Không cộng supplier receipt 6 vào main stock, không cộng milestone300.000 vào BR221 order value 2.500.000.

Các tests thay configuration/cancel/rebill cần fixture riêng hoặc cleanup được quản lý. Tests chỉ đọc có thể dùng cùng checkpoint khi không làm đổi state.

## 18. Bài tập tự làm

Giải trước khi đọc phần tự đối chiếu. Dùng no-tax/no-payment và fixed prices/cost của BR221 trừ khi đề nói clone khác.

### A. Type hay reference?

Hai billing documents đều F2. Document thứ nhất reference D221A/item, document thứ hai reference SO221/item20.

Có thể kết luận cái thứ hai sai vì F2 chỉ dùng delivery không? Cần đọc ba lớp controls nào để xác minh?

### B. Trước goods issue

Ở B1, order goods 8 EA, delivery 6 đã tạo chưa GI, stock 20; service 1 AU còn block.

Tính goods chưa billed tổng, goods billable regular theo fixture và stock. Tạo F8 pro forma có chứng minh goods đã regular billed không?

### C. Sau GI 6, trước invoice

Ở B2, GI 6 đã post, chưa billing goods; mọi gates khác đáp ứng.

Tính billable goods EA/value, stock/value và COGS.2 EA chưa delivery có phải billable thêm không?

### D. Sau invoice goods

B3 goods 6 đã billed/FI, service còn block.

Tính goods net billed, unbilled demand, GI-unbilled, billable thêm hôm nay, AR và revenue theo main. Vì sao order 8−billed 6=2 chưa đủ để bill2?

### E. Service release

Service accepted và authorized block release ở B4. Chưa có service invoice.

Cần tạo delivery/GI cho SERV221 không? Invoice service lấy reference/quantity/value nào? Nếu run chỉ chọn delivery-related, vì sao không thấy service?

### F. Mixed invoice

Clone MIX221 chưa có invoices, goods 6 đã GI và service 1 accepted/released; compatibility và copy paths đã được chốt.

Tính amount một invoice mong muốn. Có được ghi invoice quantity 7 EA không? Source references cần giữ thế nào?

### G. Invoice saved nhưng FI fail

Clone NOFI221 có goods invoice 6 saved, FI transfer error. Người dùng muốn tạo lại một invoice 6 khác vì chưa thấy AR.

Nêu readback cần làm và vì sao create lần2 không là recovery mặc định. Stock/COGS của original GI có bị hủy bởi FI error không?

### H. Pro forma trước GI

PRO221 tạo F8 cho D221A 6 trước GI. Đề cho supported configuration và creation thành công.

Tính net GI/stock, regular billed quantity, FI AR/revenue effect do pro forma. Có phải source regular billing complete không?

### I. Billing plan và third-party

Hai bài độc lập:

1. PLAN221 value 1.000.000, M1 due/released300.000, M2 future700.000. Bill đợt đầu bao nhiêu? Có suy0,3 AU không?
2. THIRD221 order 10 EA, supplier invoice receipt 6 EA, configuration dùng invoice-receipt quantity và chưa billed. Customer billable bao nhiêu? Có cần outbound GI nội bộ của main không?

### J. Hoàn tất BR221

Sau B6, goods 8 đã GI/billed và service 1 đã billed/FI; chưa payment.

Tính stock/value, net COGS, total invoice/revenue/AR và remaining goods/service quantities. Chỉ dựa vào invoice amount có chứng minh đã thu tiền không?

### K. Cancellation

Clone CANCEL221 goods 6 đã GI/billed; regular invoice 6 được hủy và FI offset hoàn tất. Chưa reverse GI.

Stock có tự về20 không? COGS có về0 không? Cần đọc source billing eligibility và references nào trước rebill?

### L. Sai giá hay sai lượng?

Goods 6/GI 6 đúng, invoice 6 có price260.000 trong khi agreement kỳ vọng250.000, chưa biết pricing type.

Có thể kết luận copying control sai ngay không? Nêu data cần kiểm và vì sao không cần mặc định reverse logistics khi lỗi chỉ nằm ở giá.

## 19. Tự đối chiếu

| Bài | Kết quả và lập luận |
|---|---|
| A |Không. F2 có thể dùng order/delivery theo scenario. Đọc billing type, item relevance và copy path/requirements cùng source state. |
| B |Unbilled goods 8; regular billable 0 theo no-GI gate; stock 20. Pro forma không hoàn tất regular billing hoặc post AR/revenue. |
| C |Billable6 EA/value 1.500.000; stock 14/value 2.100.000; COGS 900.000.2 chưa delivery chưa billable trong main. |
| D |Billed6, unbilled demand2, GI-unbilled0, billable thêm0; AR/revenue 1.500.000.2 chưa đạt delivery/GI trigger. |
| E |Không delivery/GI service trong main. Reference SO221/item20,1 AU,500.000. Delivery-only selection không bao phủ source order-related đó. |
| F |Amount2.000.000; quantities6 EA và1 AU riêng. Giữ goods→delivery/item và service→order/item references. |
| G |Tra saved billing ID/source flow, posting status/log và target FI document. Sửa/release/reprocess đúng invoice nếu supported; không create duplicate. Stock 14/COGS 900.000 từ GI vẫn tồn tại. |
| H |GI 0, stock 20; regular billed 0; no AR/revenue FI từ pro forma. Regular billing status chưa complete vì pro forma. |
| I |PLAN:300.000, còn700.000; không tự suy0,3 AU. THIRD:6 EA theo receipt rule; không tạo outbound GI giả của main. |
| J |Stock 12/value 1.800.000; COGS 1.200.000; invoice/revenue/AR 2.500.000 theo assumptions; goods/service residual 0. Chưa payment nên không kết luận cash collected. |
| K |Stock vẫn14, COGS vẫn900.000. Đọc original/cancellation links và source open/billing state trước rebill; billing cancellation không GI reversal. |
| L |Chưa đủ root cause. Kiểm agreement, pricing type/dates/conditions/scales/manual changes và source data; correction giá không tự buộc đảo goods movement đúng. |

### 19.1. Bridge số học main

~~~text
Goods total 8×250.000=2.000.000.
Service 1×500.000=500.000.
Order total 2.500.000.

B3 goods 6×250.000=1.500.000.
B5 thêm service 500.000 → total 2.000.000.
Unbilled goods 2×250.000=500.000.

B6 thêm goods 2 → total 2.500.000.
~~~

Inventory/cost:

~~~text
Opening20×150.000=3.000.000.
GI 6:COGS 900.000; stock 14/value 2.100.000.
GI 2 cuối:COGS thêm300.000.
Net goods GI 8; closing stock 12/value 1.800.000.
Net COGS 1.200.000.
~~~

Không lấy service invoice 500.000 trừ stock value. Main không ghi service cost; nếu có service-cost process riêng cần bổ sung evidence/accounting bridge khác.

### 19.2. Câu trả lời chức năng cho bài D

“Goods 2 còn chưa billed nhưng chưa có delivery/GI nên chưa due cho regular delivery-related billing.6 đã GI đã billed đủ; không có GI quantity nào còn chờ invoice ở checkpoint này.”

Câu trả lời phân biệt remaining order demand với billing worklist hôm nay. Chỉ nói “còn2” dễ dẫn đến tạo invoice sớm.

### 19.3. Câu trả lời chức năng cho bài G

“Invoice đã saved nên cần giữ ID và kiểm posting state trước. Không thấy AR chưa chứng minh source chưa billed; FI transfer failure cần được xử lý trên document hiện có.”

Đây cũng là nguyên tắc khi client timeout hoặc output fail sau save. Luôn xác định target existence trước retry create.

## 20. Triage và acceptance

### 20.1. Triage nhanh

| Hiện tượng | Kiểm đầu tiên | Hướng xử lý |
|---|---|---|
| F2 nhưng source order |Item relevance/copy path |Có thể đúng; không suy từ type |
| Goods không vào due list |GI, block, dates/filters, already billed |Xác định gate thay vì đổi type |
| Service không vào due list |Order-related selection, acceptance/block |Đúng source và owner release |
| Invoice lấy8 thay vì6 |Reference/relevance/quantity rule |Dừng save nếu proposal sai, sửa cause |
| Invoice amount khác order |Quantity/price/date/scale/conditions |So theo item, không lấy full header |
| Invoice saved nhưng FI fail |Posting log/account data |Reprocess đúng document |
| Output fail |Output/version/recipient state |Không tạo invoice mới mặc định |
| Pro forma có trước GI |Type/process |Không gọi regular invoice đã hoàn tất |
| Mixed sources ra hai invoices |Run settings/header data/split analysis |Giải thích grouping theo requirement |
| Header complete nhưng goods còn2 |Dimension và item statuses |Đọc source quantity ledger |
| Report quantity nhân đôi |Join grain/UoM/cancellation/snapshot |Sửa reporting, không posting bù |
| Invoice canceled, stock không tăng |GI history |Đúng nếu chưa reverse GI |
| Có billing nhưng revenue khác |FI/revenue-accounting model |Dựng bridge thay vì giả định |

### 20.2. Main acceptance

BR221 đạt khi có evidence:

- Item10 dùng delivery reference và bill đúng6 rồi2 EA.
- Item20 dùng order reference, chỉ bill1 AU sau readiness/release.
- No-GI và blocked-service cases được xử lý đúng gates.
- Prices/amounts và source references đúng từng invoice item.
- FI status/effects được kiểm riêng với billing save.
- Stock 20→14→12 và COGS 900.000→1.200.000 theo fixture.
- Total billed/FI2.500.000 sau B6, no payment trong main.
- Không double bill, không sum khác UoM hoặc header amounts lặp.
- Source/items và billing statuses phù hợp checkpoints.
- Blocked/not-run branches được nêu rõ, không suy pass.

MIX221, PRO221, PLAN221 và THIRD221 có acceptance riêng. Main pass không thay tenant execution của những capabilities đó.

### 20.3. Bàn giao kết quả chức năng

~~~text
Business requirement:
Billing type và lý do:
Item-level source/relevance/trigger:
Copy paths và quantity/pricing rules:
Dates/blocks/prerequisites:
Actual order/delivery/billing/FI IDs:
Quantity/value bridge và cutoff:
Output/payment/revenue scope:
Expected/actual và deviations:
PASS/FAIL/BLOCKED/NOT RUN theo case:
Owner/next action/evidence index:
~~~

Một kết quả tốt giải thích được **vì sao item được bill ở thời điểm đó, reference nào được dùng và mỗi amount/quantity đến từ đâu**. Đó là cơ sở để phân biệt data issue, configuration issue, process gap và report error.

## 21. Nguồn tham khảo

Các nguồn chính thức hỗ trợ khái niệm; hãy chọn đúng release/deployment khi thực hành:

1. [Billing Document Type — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/d96fb6535fe6b74ce10000000a174cb4.html?locale=en-US&q=Change+Billing+documents): billing types và controls.
2. [Billing Relevance — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/3e71b6535fe6b74ce10000000a174cb4.html): item-level billing basis.
3. [Learning How to Configure the Billing Process — SAP Learning](https://learning.sap.com/courses/configuring-billing-in-sap-s-4hana-sales/learning-how-to-configure-the-billing-process_b9fe78ba-10d2-4614-83b4-fb1c64d6e9d3): source order/delivery và configuration concepts.
4. [Copying Control — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/dc6fb6535fe6b74ce10000000a174cb4.html): allowed sources, requirements, quantity, pricing và data transfer.
5. [Data Flow — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/e26fb6535fe6b74ce10000000a174cb4.html): nguồn dữ liệu của billing items.
6. [Processing Standard and Collective Billing — SAP Learning](https://learning.sap.com/courses/applying-business-processes-in-sap-s-4hana-sales-execution-and-order-management/processing-standard-and-collective-billing_b4e2a7c9-3d1f-4b85-9c6a-2f7e4d8b3c91): due-list và billing workflows.
7. [Creating a Pro Forma Invoice — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/1e70b6535fe6b74ce10000000a174cb4.html?locale=en-US&q=CDS+Views+for+Billing+and+Invoicing&state=PRODUCTION&version=2025.001): pro forma references/status/FI differences.
8. [Billing the Customer in Third-Party Order Processing — SAP Learning](https://learning.sap.com/courses/configuring-cross-application-processes-in-sap-s-4hana-sales-and-procurement/billing-the-customer-in-third-party-order-processing_bc5dda8c-5cc9-4b21-983a-0adfb94227f9): order-related trigger theo supplier-invoice quantity.

BR221, clones, checkpoints, tests và bài tập là fixtures minh họa. Khi thực hành, thay aliases bằng exact documents của lab và ghi actual/evidence; không coi expected tables trong bài là kết quả tenant đã được xác minh.
