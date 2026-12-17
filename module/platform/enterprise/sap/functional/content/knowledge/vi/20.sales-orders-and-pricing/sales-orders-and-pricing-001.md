# Thiết kế inquiry, quotation, sales order và quan hệ tham chiếu

Một đơn bán có cùng khách hàng, vật tư và giá với báo giá chưa chứng minh nó được tạo **với tham chiếu** tới báo giá đó. Một inquiry đã hoàn tất chưa chứng minh toàn bộ quantity inquiry đã trở thành sales order. Một quotation được tham chiếu hết cũng chưa chứng minh hàng đã giao, khách đã nhận hóa đơn hoặc doanh thu đã được ghi nhận.

Bài thuộc SAP Functional của chương **Đơn bán và giá bán**. Mục tiêu là thiết kế đúng vai trò inquiry, quotation và sales order; xác định dữ liệu được kế thừa, controls khi tham chiếu và cách đọc quan hệ chứng từ. Việc kiểm chứng nối master data, conditions, item references, quantities và actual status, thay vì chỉ nhìn một số tổng trên header.

## 1. Kết quả cần đạt và phạm vi

### 1.1. Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt yêu cầu thông tin, chào bán và đơn hàng tác nghiệp.
2. Chọn các đường đi có/không có presales documents phù hợp nhu cầu.
3. Thiết kế source–target document types, item rules và reference requirements.
4. Nêu rõ field nào copy, field nào xác định lại và field nào cần kiểm.
5. Kiểm quotation validity, partial reference, completion và rejection.
6. Giải thích vì sao reference không tự bảo đảm mọi conditions giữ nguyên.
7. Đọc document flow ở item level và tránh cộng trùng pipeline/order/revenue.
8. Viết expected/actual cùng evidence cho ca tạo có tham chiếu.

### 1.2. Mô hình áp dụng

Bài tập trung **SAP S/4HANA Sales**, luồng vật tư bán thông thường, không phải SAP Business One, Sales Cloud quote, service quotation hoặc một CPQ quote bên ngoài. Nếu dữ liệu đến từ CRM/CPQ, cần thêm mapping và source ownership riêng.

Inquiry/quotation là các presales documents có thể dùng khi cần quản lý nhu cầu và offer trước order. SAP nêu chúng không bắt buộc trong mọi sales process; doanh nghiệp chọn dùng theo tình huống và controls. [Using Presales Documents — SAP Learning](https://learning.sap.com/courses/exploring-sap-s-4hana-sales-essentials-br/using-presales-documents_b23b2418-88db-4494-99d1-bda90e0af1f1).

Tên app, document type, item category, status code và configuration tool có thể khác theo deployment/release. Các nhãn I201/Q201/O201 trong bài là mã tình huống, không là số chứng từ thật phải tạo nguyên văn.

Không có PRACTICE_CONTEXT riêng được cung cấp. Tình huống **SQ201** dưới đây là dữ liệu giả lập tự chứa; không có yêu cầu gửi báo giá hoặc đơn hàng cho khách thật.

### 1.3. Phiếu chốt scope

~~~text
Product/deployment/release:
Sales organization/distribution channel/division:
Customer/partner/master readiness:
Inquiry/quotation/order types:
Item categories và determination:
Schedule-line relevance:
Các cặp source → target được phép:
Reference bắt buộc ở đâu:
Copying requirements và data-transfer rules:
Quantity/reference/completion policy:
Pricing copy/redetermination policy:
Validity/approval/incompleteness controls:
Output và evidence khách chấp nhận:
Các bước delivery/billing/accounting có trong scope không:
Roles và môi trường thử:
~~~

Thiếu một phần không có nghĩa phải chọn tùy ý. Có thể viết thiết kế chức năng với assumptions rõ; bước thực thi phụ thuộc capability/master chưa có phải ghi BLOCKED hoặc NOT RUN.

## 2. Ba đối tượng có mục đích khác nhau

| Đối tượng | Ý nghĩa trong thiết kế | Chưa chứng minh |
|---|---|---|
| Inquiry | Ghi nhận khách hỏi sản phẩm, quantity, giá hoặc ngày cung ứng | Seller đã phát hành một offer cuối cùng hoặc customer đã đặt hàng |
| Quotation | Chào bán với điều kiện, quantity, giá và validity được quản lý | Customer đã chấp nhận, order đã tạo hoặc hàng đã giao |
| Sales order | Ghi nhận đơn hàng tác nghiệp theo controls bán hàng | Stock đã xuất, billing/FI đã hoàn tất hoặc customer đã thanh toán |

Quotation cần quản lý validity và nội dung cam kết thương mại theo chính sách doanh nghiệp. Bài chỉ thiết kế dữ liệu và controls trong SAP, không xác định hiệu lực pháp lý của một văn bản hoặc giao dịch cụ thể.

### 2.1. Ba góc nhìn của cùng nhu cầu

Ví dụ customer hỏi 200 EA, seller chào 100 EA và customer đặt 60 EA:

~~~text
Inquiry demand recorded: 200 EA.
Quotation offered: 100 EA.
Order accepted/recorded in first order: 60 EA.
~~~

Đây không phải ba lần nhu cầu cần cộng thành 360 EA để kế hoạch giao hàng. Cũng không tự coi difference inquiry–quotation là lost sales đã được xác nhận; cần outcome/reason và quy tắc báo cáo.

### 2.2. Sales order khác customer purchase order

Customer PO/reference number là tham chiếu thương mại do khách cung cấp, không phải SAP sales document number.

SQ201 có customer reference CPO201 cho O201. Reference đó cần được lưu theo field phù hợp để phục vụ kiểm trùng, đối chiếu và output. Nó không thay predecessor quotation/item reference của SAP.

Một text “Theo báo giá Q201” trong note cũng không tự tạo quan hệ copy control/document flow.

### 2.3. Inquiry và quotation không tự tạo nhận tiền

Trong ca SQ201, tạo inquiry, quotation và sales order chưa tạo goods issue, billing hoặc FI receivable/revenue. Order có thể ảnh hưởng requirements, credit exposure hoặc các chỉ tiêu khác theo configuration; những effects đó khác actual shipment/accounting.

Không lấy quotation net value làm doanh thu. Không lấy order quantity làm lượng đã xuất kho.

## 3. Chọn đường đi theo nhu cầu nghiệp vụ

### 3.1. Các paths cần được thiết kế riêng

| Path | Khi nào có ích | Điều phải kiểm |
|---|---|---|
| Inquiry → Quotation → Order | Cần lưu yêu cầu ban đầu và offer trước acceptance | Hai cặp copy control, item links và completion của từng bước |
| Quotation → Order | Có nhu cầu chào giá nhưng không cần inquiry riêng | Quote validity, conditions và reference controls |
| Direct order | Giao dịch không cần quote theo policy | Master/pricing/order controls và source khách đặt |
| Inquiry → Order | Chỉ dùng nếu scenario/configuration hỗ trợ và policy cho phép | Đừng giả định có quote approval/price commitment đã xảy ra |
| Copy order → new order | Đơn lặp dùng document cũ làm proposal | Không gọi order cũ là quotation hoặc tự tiêu quote quantity |
| Quote qua CPQ/CRM → S/4HANA | Có hệ thống ngoài quản lý offer | Source of truth, version, item mapping và actual predecessor model |

Không bắt mọi direct order phải tạo inquiry/quotation giả để report đủ ba cột. Nếu policy yêu cầu quote cho một nhóm giao dịch, phải dùng control phù hợp để enforced scope đó.

### 3.2. Sơ đồ nghiệp vụ

~~~mermaid
flowchart LR
    A["Customer inquiry"] --> I["Inquiry nếu cần"]
    I --> Q["Quotation"]
    A --> Q
    Q --> C{"Customer decision"}
    C -->|"Chấp nhận một phần/toàn bộ"| O["Order với reference"]
    C -->|"Không chấp nhận"| R["Rejection/outcome được ghi"]
    D["Nhu cầu đủ điều kiện direct order"] --> O2["Direct order"]
    O --> F["Fulfillment theo controls"]
    O2 --> F
~~~

Sơ đồ không yêu cầu tất cả inquiry tạo quotation hoặc tất cả quotation tạo order. Chỉ có quan hệ thực tế khi target được tạo với link và save thành công theo process.

### 3.3. Roles

| Role học tập | Trách nhiệm |
|---|---|
| SALES201 | Ghi inquiry, tạo quotation và order theo quyền |
| PRC201 | Price/discount policy và conditions |
| MGR201 | Approval cho offer/discount theo policy |
| MD201 | Customer/material/sales-area/partner data |
| SD201 | Document types, item rules, copying control và status behavior |
| WH201 | Availability/fulfillment evidence trong extension |
| FI201 | Credit/billing/accounting evidence trong extension |
| AUD201 | Đối chiếu documents, quantities, values và history |

Technical admin có quyền tạo không thay phê duyệt thương mại. Người làm pricing không tự kéo dài quote validity đã hết mà không có owner quyết định.

## 4. Case SQ201: dữ kiện và expected

### 4.1. Dữ kiện chung

| Dữ kiện | Giá trị giả lập |
|---|---|
| Company/sales organization | C201/S201 |
| Distribution channel/division | D20/V20 |
| Sales area | S201/D20/V20 |
| Sold-to | CUST201 |
| Ship-to | SHIP201 |
| Bill-to/payer | BILL201/PAY201, hợp lệ theo partner setup của lab |
| Material | MAT201 |
| Unit | EA |
| Currency | VND |
| Price unit | 1 EA |
| Tax/freight/FX/scales | Không xét trong main case |
| Delivery/billing/payment | Chưa thực hiện trong main case |

Không có BOM, free goods, alternative item, variant configuration, CO account assignment đặc biệt hoặc contract trong main case. Các trường hợp đó cần fixture riêng.

### 4.2. Inquiry I201

~~~text
Inquiry date: 01/03/2027.
Item10: MAT201, 200 EA.
Requested delivery date: 30/03/2027.
Customer yêu cầu thông tin/offer cho nhu cầu.
~~~

Policy completion của inquiry trong fixture: **hoàn tất item khi có reference đầu tiên hợp lệ sang quotation**, dù quotation chỉ dùng một phần quantity. Đây là lựa chọn được chốt để minh họa completion rule; không suy inquiry open quantity bằng phép trừ đơn giản sau đó.

### 4.3. Quotation Q201

Tạo ngày02/03/2027 với reference I201/item10:

~~~text
Q201/item10: MAT201, 100 EA.
Validity: 01/03/2027 đến31/03/2027.
Base price: 1.000.000 VND/EA.
Discount: 5% trên base.
Net unit price: 950.000 VND/EA.
Quotation net value: 95.000.000 VND.
Price unit:1 EA.
~~~

Những dates là fixture tương lai độc lập; khi thực hành cần môi trường test/kỳ và dữ liệu phù hợp, không tự backdate chứng từ thật.

Policy quotation: được reference nhiều lần đến tổng quantity100; completion theo full referenced quantity. Không có overreference, rejection hoặc cancellation trong main sequence.

Pricing policy của main Q201→orders: giữ base/discount được chấp nhận cho quantities được copy; không có scale/tax/FX nên net unit price vẫn950.000. Đây là expected chức năng, không phải tuyên bố mọi reference tự giữ toàn bộ prices.

### 4.4. Hai sales orders

| Order | Ngày fixture | Reference | Quantity | Net unit | Net value |
|---|---|---|---:|---:|---:|
| O201 | 10/03/2027 | Q201/item10 | 60 EA | 950.000 | 57.000.000 |
| O202 | 20/03/2027 | Q201/item10 | 40 EA | 950.000 | 38.000.000 |
| Tổng | | | 100 EA | | 95.000.000 |

O201 và O202 là sequence cùng Q201. Các extensions sau mang clone khác, không cộng với sequence này.

### 4.5. Current-price clone để so sánh

Trong clone DIRECT201 độc lập tại10/03/2027:

~~~text
Direct order không reference Q201.
Quantity:60 EA.
Current base condition:1.100.000 VND/EA.
Discount theo fixture:5%.
Net unit:1.045.000 VND/EA.
Net order value:62.700.000 VND.
~~~

Chênh với O201 có reference là5.700.000. Hai kết quả có thể đều đúng theo hai policies khác nhau; nếu customer đã chấp nhận Q201 và process yêu cầu reference thì DIRECT201 không đáp ứng yêu cầu liên kết/giá của case.

Không nhập giá950.000 thủ công vào direct order rồi gọi là copy reference PASS. Giá bằng nhau chưa đủ chứng minh predecessor link.

### 4.6. Checkpoints chính

Sau Q201:

~~~text
I201 quantity gốc vẫn200 EA.
Q201 quantity gốc100 EA.
I201 item hoàn tất theo first-reference policy.
Chưa có sales order trong checkpoint này.
~~~

Sau O201:

~~~text
Q201 quantity gốc100.
Referenced quantity60.
Remaining quantity có thể reference theo fixture40.
Q201 item partially referenced.
O201 quantity60, net57.000.000.
~~~

Sau O202:

~~~text
Q201 quantity gốc100.
Cumulative referenced quantity100.
Remaining0.
Q201 item fully referenced/complete theo fixture.
O201+O202 net95.000.000.
Chưa có delivery/billing/FI/payment.
~~~

Source quotation không bị sửa quantity từ100 thành40 sau order đầu. Remaining reference quantity là chỉ tiêu trạng thái/lịch sử, khác original offered quantity.

## 5. Master data và cấu trúc chứng từ

### 5.1. Sales area và partners

CUST201 cần sales-area data hợp lệ cho S201/D20/V20. SHIP201/BILL201/PAY201 phải có quan hệ và roles phù hợp.

Tạo Q201 với reference có thể lấy partners/business data theo copy rules; tạo direct order có thể derive từ master/context. Nếu partner master thay đổi giữa quote và order, cần policy field nào giữ snapshot và field nào xác định lại.

Không gán toàn bộ roles thành sold-to chỉ để save nếu business process cần các bên khác nhau. Đúng amount nhưng giao nhầm ship-to vẫn FAIL.

### 5.2. Material và đơn vị

MAT201 cần sales data, sales UoM/plant-relevant fields và item-category-related attributes theo scope. EA ở inquiry/quote/order không tự chứng minh quantity values dùng cùng conversion.

Nếu quotation dùng BOX và order dùng EA trong extension, cần source/target UoM, conversion và reference quantity basis. Không lấy raw quantity100BOX trừ60EA ra40 mà không quy đổi.

Main case dùng EA và price unit1 để cô lập reference behavior.

### 5.3. Header, item và schedule line

| Cấp | Dữ liệu/controls thường phải kiểm |
|---|---|
| Header | Sales area, sold-to, currency, validity/business data, customer references |
| Item | Material, quantity/UoM, item category, conditions, predecessor item và rejection |
| Schedule line | Requested/confirmed dates/quantities và logistics relevance theo scenario |

Một sales order item có thể có nhiều schedule lines. Quotation reference quantity của60EA không được nhân theo hai schedule lines rồi báo đã reference120.

ATP confirmation của order có thể ít hơn ordered quantity. Không dùng confirmed quantity để tự thay reference-consumed quantity của quote nếu policy/status dùng order reference quantity.

### 5.4. Incompleteness và approval

Có thể lưu draft/incomplete document trong một số configurations. Save không chứng minh quotation đủ điều kiện output hoặc order đủ điều kiện delivery/billing.

Phải chốt:

~~~text
Fields bắt buộc.
Incompleteness procedure và consequence.
Approval/block criteria.
Ai được release/approve.
Khi edit price/validity/partner thì điều gì phải kiểm lại.
Evidence actual status sau action.
~~~

Một quote có net price đúng nhưng thiếu validity hoặc required partner chưa đạt thiết kế. Một quote đã được duyệt nội bộ chưa chứng minh customer chấp nhận hoặc order được tạo.

## 6. Thiết kế document types và cặp tham chiếu

### 6.1. Document category khác document type

Inquiry, quotation và order là các nhóm nghiệp vụ. Trong tenant, mỗi nhóm có thể có nhiều document types phục vụ channels, organizations hoặc policies khác nhau.

Một type mới không chỉ là tên hoặc number range mới. Cần chốt các controls liên quan và quan hệ với item categories, incompleteness, reference requirements và processing flow.

Không mặc định tên Z-variant có cùng behavior với standard type đã copy từ lúc triển khai. Đọc configuration thực tế và các enhancements áp dụng.

### 6.2. Matrix source–target của SQ201

| Source | Target | Business decision | Expected chính |
|---|---|---|---|
| Inquiry type của I201 | Quotation type của Q201 | Cho phép | Copy chọn item/quantity và update link |
| Quotation type của Q201 | Order type của O201/O202 | Cho phép | Partial reference, đúng conditions và status |
| Không có presales source | Direct-order type của DIRECT201 | Cho phép trong clone | Current pricing và không có quote predecessor |
| Không có quote source | Order type dành riêng cho quoted-sales policy | Không cho vượt yêu cầu reference | Target phải có reference hợp lệ hoặc action bị chặn theo design |
| Order cũ | Order lặp | Chỉ khi extension cho phép | Proposal/reference behavior riêng; không tự tiêu quote quantity |
| Quote đã rejected/complete | Order mới dùng cùng item | Không cho trong fixture | Message/action phù hợp, không tạo thêm consumption trái policy |

Đây là đặc tả nghiệp vụ. Actual types/copy pairs phải được map theo sản phẩm/deployment; không phải lệnh tạo thêm mọi loại document trong bảng.

### 6.3. Khi nào cần reference mandatory?

Nếu toàn bộ một loại order dùng để thực hiện offer đã được duyệt, có thể thiết kế loại đó yêu cầu source reference theo capability. Nếu chỉ một nhóm items/customer/channel có yêu cầu, cần controls đúng scope và supported validation.

Không bật bắt buộc quote cho mọi order của doanh nghiệp chỉ vì một case cần nó. Ngược lại, chỉ hướng dẫn “hãy nhớ nhập quote number” chưa đủ cho một requirement phải chặn direct creation.

Test phải phân biệt:

~~~text
Target có predecessor reference thật.
Target chỉ có quote number trong text.
Target có giá bằng quote nhưng không có link.
Target reference sai document/item.
Target đúng type nhưng source không đủ điều kiện.
~~~

### 6.4. Deployment ảnh hưởng cách cấu hình

On-premise/private-edition projects có thể có công cụ customizing và extensibility khác Public Edition. SAP mô tả Public Edition dùng các copy-control pairings được cung cấp sẵn và không thêm/xóa entries như private edition. Phải thiết kế trong khả năng được hỗ trợ của release. [Introducing Copy Control — SAP Learning](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sales-configuration/introducing-copy-control_aa545c09-ccd9-4734-92e5-d1fc42fdb056).

Nếu tenant không hỗ trợ pairing mong muốn, ghi gap và chọn quy trình/capability thích hợp. Không đưa hướng dẫn tạo routine tùy ý hoặc sửa table trực tiếp cho một cloud scenario không cho phép.

## 7. Copying control: điều kiện, dữ liệu và effects

### 7.1. Ba câu hỏi thiết kế

1. **Có được copy không?** Source/target type, business state và required context có hợp lệ?
2. **Copy hoặc xác định lại cái gì?** Header/item/partner/schedule/pricing data nào dùng rule nào?
3. **Cập nhật source/flow ra sao?** Reference quantities, document flow và completion effects nào áp dụng?

SAP mô tả copying requirements kiểm điều kiện trước khi copy và data-transfer routines điều khiển dữ liệu sang target; document-flow update và quantity controls ảnh hưởng reference history. [Copy Control Mechanism in Sales and Distribution — SAP Help](https://help.sap.com/docs/SUPPORT_CONTENT/abap/3353525998.html).

Không dùng một cặp types có entry trong customizing làm bằng chứng mọi item và mọi trạng thái đều có thể copy.

### 7.2. Các cấp kiểm

| Cấp | Yêu cầu của SQ201 |
|---|---|
| Header source/target | Sales area/customer/currency và type pairing đúng |
| Item source/target | MAT201/UoM/quantity/category/reference eligibility đúng |
| Schedule-related data | Requested date và confirmation behavior theo order controls |
| Pricing | Main giữ base/discount; clone repricing có expected riêng |
| Document flow | Source item nối target item, quantity/value semantics rõ |
| Source status | Completion policy đúng inquiry hoặc quotation |

Item category ở target có thể được determine/propose theo rules; không yêu cầu nó phải có cùng mã với source category. Inquiry item, quotation item và order item có vai trò khác nhau.

### 7.3. Data transfer specification

| Dữ liệu | Expected main SQ201 | Readback cần có |
|---|---|---|
| Source ID/item | I201→Q201; Q201→O201/O202 | Actual predecessor links |
| Sales area | S201/D20/V20 | Header target và source context |
| Sold-to | CUST201 | Partner roles đúng |
| Ship-to | SHIP201 theo main | Target partner/address snapshot |
| Material | MAT201 | Source/target item |
| Quantity | Q100; O20160; O20240 | UoM và reference quantities |
| Currency/price unit | VND/1EA | Conditions và item totals |
| Base/discount | Giữ conditions của offer theo main policy | Pricing elements/source/basis |
| Validity | Kiểm source còn trong window của fixture | Dates và copy/action result |
| Requested date | 30/03/2027 theo main | Order schedule lines/requested date |
| Customer PO reference | Nhập/kiểm theo order của customer | CPO201 hoặc value thích hợp |
| Text/attachments | Chỉ theo scope và rules đã chốt | Target content, không suy tất cả tự copy |

Copying control không làm target thành một bản sao bất biến của source. Target có thể có nhiều determinations/validations cần chạy theo document type và current context.

### 7.4. Header defaults không thay item-specific data

Nếu quotation có ship-to/business data riêng cho một item trong extension, phải kiểm item-level transfer. Một ảnh header SHIP201 chưa chứng minh item có địa chỉ giao đúng.

Tương tự, một item có quantity60 và hai schedule lines không phải hai items quantity60. Giữ key đúng cấp khi đối chiếu.

### 7.5. Copy failure phải gắn điều kiện cụ thể

Ví dụ source quote item đã rejected, source thiếu bắt buộc, target type không được hỗ trợ hoặc customer/sales-area context không phù hợp.

Bằng chứng cần:

~~~text
Source ID/item/type/status.
Target type và action.
Source quantity/remaining/validity.
Copy requirements hoặc control liên quan.
Message đầy đủ.
Target có save/commit không.
Document flow trước và sau.
Owner xử lý.
~~~

Không sửa master hoặc mở toàn bộ copying requirements chỉ để một test case đi qua. Xác định requirement có đúng business policy không và sửa đúng lớp.

## 8. Quantity reference và completion

### 8.1. Original, referenced và remaining

Đối với Q201/item10:

~~~text
Original offered quantity:100 EA.
Sau O201:
  Referenced:60.
  Remaining theo fixture:40.
Sau O202:
  Referenced cumulative:100.
  Remaining:0.
~~~

Original quantity100 không giảm sau mỗi reference. Remaining không phải stock on hand. Referenced không phải delivered hoặc billed quantity.

### 8.2. Inquiry completion theo first reference

I201 có200EA. Q201 chỉ100EA nhưng fixture inquiry item dùng first-reference completion:

~~~text
Inquiry original quantity:200.
Quotation created with reference:100.
Inquiry item completion:complete theo policy.
~~~

Không báo inquiry “còn100EA có thể tiếp tục reference” chỉ dựa vào200−100. Completion policy quyết định khả năng xử lý tiếp của item.

SAP minh họa completion rule A cho inquiry hoàn tất sau reference đầu tiên, còn rule B cho quotation chờ toàn quantity được reference. Muốn hiểu status phải đọc item completion rule và document-flow update. [Analyzing the Copying Control for Sales Documents — SAP Learning](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/analyzing-the-copying-control-for-sales-documents_c9bc5197-f6df-4793-b0a8-000fcbb1684b).

Policy này không chứng minh customer không còn nhu cầu100EA hoặc mọi inquiry đều nên dùng first-reference. Nếu business cần nhiều quotations từ một inquiry, phải thiết kế rules và outcome tương ứng.

### 8.3. Quotation completion theo full quantity

Q201 cần nhiều partial orders:

| Checkpoint | Original | Referenced | Remaining | Expected item reference state |
|---|---:|---:|---:|---|
| Trước orders |100 |0 |100 |Not referenced/open cho reference |
| Sau O201 |100 |60 |40 |Partially referenced |
| Sau O202 |100 |100 |0 |Fully referenced/complete theo fixture |

Header status tổng hợp có thể phụ thuộc nhiều items. Main chỉ có một relevant item để dễ kiểm. Với quotation nhiều items, đọc từng item trước khi kết luận header complete.

Không gắn trạng thái fully referenced với việc O201/O202 đã delivery hoặc billed. Nó chỉ thể hiện relation/quantity completion trong scope.

### 8.4. Quantity consumption phải theo rules và history

Khi tạo reference, các controls về copy quantity và quantity effect ảnh hưởng source history. Copy order thành order lặp có thể dùng policy khác quote→order; không tự trừ quantity một lần nữa khỏi quote gốc.

Nếu actual có source100, order60 nhưng status complete, đừng sửa quote quantity thành60 ngay. Kiểm completion rule, item characteristics, requirements/CO-related scenario và source/target flow trước.

Một scenario có CO account assignment đặc biệt có thể có behavior khác simple quotation của SQ201. Main không chứng minh mọi quotation đều được reference nhiều lần.

### 8.5. Overreference và thao tác đồng thời

Clone OVER201 độc lập:

~~~text
Quote100.
Đã có order60 hợp lệ.
Người dùng cố tạo order50 tiếp.
Remaining theo policy40.
Requirement:không tiêu quá100.
~~~

Expected business control là không có additional referenced quantity50 làm cumulative110 trái policy. Công cụ có thể cảnh báo, chặn, đề xuất remaining hoặc cần một control bổ sung được hỗ trợ; design phải chốt severity và actual result.

Không giả định mọi standard setup tự chặn tuyệt đối overreference. Nếu actual chỉ warning và cho save110 nhưng requirement là cấm, đó là gap/FAIL cần SD/process owner xử lý.

Clone CONCURRENT201 có hai users cùng đọc remaining40 trước save. Cần kiểm actual save outcomes và cumulative history sau cả hai actions, không lấy hai previews hợp lệ làm bằng chứng tổng không vượt source.

### 8.6. UoM và nhiều schedule lines

Trong extension, quote10BOX, conversion1BOX=10EA, order60EA thì consumed-equivalent6BOX, remaining4BOX nếu fixture hỗ trợ.

Phải giữ source/target units và conversion snapshot. Không so raw quantity10 với60 để kết luận overreference.

Trong main order60EA có thể confirmed40EA ở một ngày và20EA ở ngày khác trong ATP extension. Tổng order reference vẫn60, không cộng quote consumption thêm một lần theo mỗi schedule line.

### 8.7. Rejection và phần không chuyển thành order

Nếu customer từ chối toàn quote trước order, ghi reason/outcome theo quy trình; không tạo order0 để “đóng” quote.

Nếu đã reference một phần và không tiếp tục phần còn lại, dùng supported rejection/closure xử lý source item theo business decision. Giữ referenced orders đã tạo và reason cho phần không tiếp tục. Không xóa lịch sử O20160 chỉ để quote trông như chưa từng được chấp nhận.

Việc source item complete do rejection khác việc source quantity100 đã được đặt đủ100. KPI cần phân biệt hai outcomes.

### 8.8. Reversal/cancellation của follow-on không tự suy trạng thái nguồn

Nếu O201 bị rejection/cancel/change quantity, source reference quantity/status có thể được cập nhật theo controls và supported action. Không mặc định “hủy order thì quote luôn mở lại đủ100”.

Phải đọc:

~~~text
Original O201 và action/status hiện tại.
Quote item reference history.
Cumulative effective quantity theo rules.
Có delivery/billing hoặc subsequent dependencies không.
Copy/quantity update behavior.
Actual remaining và reference eligibility.
~~~

Nếu business muốn re-offer, có thể cần sửa/extend/new quote theo policy. Không mở lại status bằng thao tác tùy ý ngoài quy trình.

## 9. Validity, approval và kết quả thương mại

### 9.1. Ngày hiệu lực không phải mọi loại ngày

Q201 validity01/03–31/03/2027 khác:

- Quotation creation/document date.
- Pricing date.
- Customer acceptance date.
- Order creation/document date.
- Requested delivery date.
- Confirmed delivery dates.
- Output sent timestamp.
- Report extraction time.

Validity dùng để quản lý offer window; delivery requested30/03 không tự chứng minh order được tạo trong window.

### 9.2. Ca hết hiệu lực

Clone EXPIRE201: quote hết hiệu lực31/03, user tạo order02/04. Requirement của lab: không thực hiện offer cũ ngoài window nếu chưa có gia hạn/phê duyệt theo policy.

Expected phải nêu rõ action bị chặn hoặc đi quy trình gia hạn được phép, cùng evidence before/after validity. Không chỉ ghi “expired” trong report rồi vẫn order như quote còn hiệu lực.

Một validity date đã qua không tự đồng nghĩa source reference status fully referenced, rejected hoặc all items complete. Đọc từng status dimension và actual control.

### 9.3. Gia hạn quote

Nếu owner chấp thuận gia hạn:

1. Giữ lý do và người có thẩm quyền.
2. Kiểm giá/conditions còn được phép áp không.
3. Thay validity bằng action được hỗ trợ.
4. Kiểm có approval/output version cần làm lại không.
5. Gửi/ghi nhận version customer chấp nhận theo scope.
6. Tạo order với đúng source/item.
7. Đối chiếu dates/conditions/reference status.

SAP app Manage Sales Quotations hỗ trợ actions như tạo subsequent order, extend validity và reject items với reason theo capability được mô tả. Điều đó không thay business authorization của từng action. [Manage Sales Quotations — SAP Help](https://help.sap.com/docs/PRODUCT_ID/a376cd9ea00d476b96f18dea1247e6a5/eac49356c2968251e10000000a4450e5.html).

### 9.4. Approval khác output và acceptance

Một quotation có thể đã được duyệt giá nội bộ nhưng chưa gửi khách. Một email/output gửi thành công không chứng minh customer chấp nhận. Một customer PO đến chưa chứng minh order đã save thành công.

Bằng chứng cần tách:

~~~text
Internal approval/version.
Output content/status/version và recipient.
Customer acceptance/customer PO reference.
Sales order/reference/save result.
Quote item reference status.
~~~

Nếu output version cũ có giá1.000.000 còn Q201 đã sửa conditions, phải xác nhận khách chấp nhận version nào. Không dùng latest screen như bằng chứng toàn bộ lịch sử.

## 10. Thiết kế giá khi tạo với tham chiếu

### 10.1. Reference link và pricing behavior là hai phép kiểm

Tạo O201 với predecessor Q201/item10 chứng minh quan hệ chứng từ. Giá950.000/EA chứng minh kết quả pricing theo main policy. Cần đạt cả hai.

| Actual | Kết luận với main SQ201 |
|---|---|
| Có link Q201 và net950.000 | Có thể đạt, còn kiểm conditions/quantity/fields khác |
| Có link Q201 nhưng net1.045.000 | Link đúng, pricing policy không đạt main |
| Không link Q201 nhưng nhập tay950.000 | Amount bằng expected, reference/control không đạt |
| Không link và net1.045.000 | Phù hợp clone direct, không đạt quoted-order main |

Không chọn một cột đúng để bỏ qua cột còn lại.

### 10.2. Pricing policy của main

Main đã chốt:

~~~text
Quotation base1.000.000/EA.
Discount5%.
Không scales/tax/freight/FX.
Giữ agreed conditions khi copy60 hoặc40.
Net unit950.000/EA.
O20160 →57.000.000.
O20240 →38.000.000.
~~~

Functional design cần map behavior này sang pricing/copy settings được hỗ trợ. Không chỉ đặt text “copy price” rồi bỏ qua conditions đã active/inactive, calculation type và quantity basis.

### 10.3. Những lựa chọn cần quyết định

| Dimension | Câu hỏi |
|---|---|
| Base condition | Giữ quoted record/amount hay tìm record mới? |
| Manual conditions | Copy, kiểm lại authority hay bỏ theo policy? |
| Scales | Giữ mức giá quote hay tính lại theo target quantity? |
| Tax | Xác định lại theo dates/partners/context nào? |
| Freight/header charges | Copy/prorate/redetermine thế nào khi partial? |
| Exchange rate/currency | Copy hoặc xác định lại theo date/type nào? |
| Pricing date | Dùng ngày nào ở target? |
| Manual repricing action | Ai được thực hiện, ảnh hưởng conditions nào? |

Các lựa chọn có thể khác theo type pair/item category. Không khẳng định một pricing type phù hợp tất cả.

SAP có ví dụ Public Edition khi tạo order từ quotation dùng behavior copy elements/redetermine scales và không tìm condition records mới như full repricing. Điều này cho thấy “tạo với reference” không đồng nghĩa mọi pricing logic đều chạy lại như direct order. [Pricing requirement routine not working when creating sales order from quotation — SAP KBA 3551653](https://userapps.support.sap.com/sap/support/knowledge/en/3551653).

### 10.4. Tính amount main

~~~text
Base cho Q201:
100 ×1.000.000 =100.000.000.
Discount5% =5.000.000.
Net quotation =95.000.000.

O201:
60 ×1.000.000 =60.000.000.
Discount5% =3.000.000.
Net =57.000.000.

O202:
40 ×1.000.000 =40.000.000.
Discount5% =2.000.000.
Net =38.000.000.

57.000.000 +38.000.000 =95.000.000.
~~~

O201 value thấp hơn quote vì quantity60 thay100, không phải mất discount hoặc lost price. So effective unit/base/discount trước khi so header totals.

### 10.5. Direct/current-price clone

DIRECT20160EA:

~~~text
Current base1.100.000.
Discount5%=55.000/EA.
Net unit1.045.000.
Value60×1.045.000=62.700.000.
Difference với O201:5.700.000.
~~~

Nếu policy khách đã accepted quote950.000, cần source reference và behavior đúng. Không dùng direct pricing62.700.000 làm expected cho O201 chỉ vì condition master đã đổi.

Nếu đơn mới không dùng offer cũ và policy cho direct order, current pricing có thể là đúng. Không tự sửa quote history để hai paths có cùng net value.

### 10.6. Scale clone

Clone SCALE201 độc lập:

~~~text
Quote quantity100.
Base1.000.000/EA.
Discount theo scale fixture:
  Quantity>=100:10%.
  Quantity<100:0%.
Quote net unit900.000.
Customer đặt60.
~~~

Hai thiết kế cho kết quả khác:

| Scale policy | Net unit cho order60 | Net order |
|---|---:|---:|
| Giữ discount offer10% cho partial acceptance |900.000 |54.000.000 |
| Re-evaluate scale theo target quantity60 |1.000.000 |60.000.000 |

Chỉ một expected được dùng sau khi business chốt policy và supported configuration. Không gọi một kết quả sai chỉ vì khác quote header mà chưa biết scale treatment.

Main SQ201 không có scales, nên test main không chứng minh scale behavior đã đúng.

### 10.7. Header discount/charge khi partial

Nếu quotation có một fixed header discount hoặc charge, cần quy tắc allocation/copy cho partial orders. Không copy nguyên charge nhiều lần khiến tổng các partial orders vượt offer trái policy.

Extension phải ghi:

~~~text
Source header amount và condition type.
Item allocation basis.
Target copy/proration/redetermination.
Cumulative amount qua nhiều references.
Rounding/residual.
Tax/currency treatment nếu có.
~~~

Không đưa header discount mới vào main để “giải thích” chênh số học. Main chỉ có discount5% trên base theo từng quantity.

### 10.8. Price unit và currency

950.000 cho1EA khác950.000 cho100EA. Kiểm condition unit, pricing unit, sales UoM và conversion cùng amount.

Trong extension ngoại tệ, quote currency, order currency và exchange-rate date/type phải được chốt. Không so cùng con số trong hai currencies hoặc lấy tỷ giá hiện tại để kết luận source price sai.

Main VND/EA/price unit1 không kiểm FX. Chỉ ghi PASS cho scope đơn vị/tiền tệ đã thực thi.

### 10.9. Không tự cập nhật order khi quote/master đổi

Giả sử O201 đã save, sau đó quote hoặc condition master đổi. Không mặc định O201 tự nhận mọi thay đổi.

Cần xác định event/repricing/change process nào được thực hiện, permissions, approval cần chạy lại và order/customer acceptance version. Giữ historical conditions và change log để giải thích.

Một user mở order và chọn pricing update có thể làm kết quả khác initial copy. Nếu audit chỉ nhìn current order net sẽ bỏ qua nguyên nhân; cần timestamps/actions.

### 10.10. Evidence pricing

~~~text
Source quote/item và conditions tại thời điểm acceptance/copy.
Target order/item và conditions sau save.
Base/discount/scales/calculation type.
Active/inactive/statistical/manual flags theo scope.
Pricing date/currency/UoM/price unit.
Copy/pricing configuration behavior.
Manual changes/repricing history.
Expected arithmetic và actual net.
Approval/output/customer acceptance evidence.
~~~

Không lấy PDF quote price làm bằng chứng target condition source đã đúng. PDF và actual pricing elements cần nối qua source/item và thời điểm.

## 11. Document flow và reference keys

### 11.1. Link nghiệp vụ không phải text tìm kiếm

Quan hệ của main:

~~~text
I201/item10
  → Q201/item10
      → O201/item10,60EA.
      → O202/item10,40EA.
~~~

Actual item numbers có thể khác theo target; phải giữ predecessor item mapping. Cùng MAT201 xuất hiện ở item10 và20 trong một quote không cho phép join bằng material ID rồi cộng quantity tùy ý.

Customer PO reference CPO201, output form number hoặc email subject là evidence bổ sung; chúng không thay SAP item predecessor links.

### 11.2. Đọc từ nguồn và từ đích

Từ Q201:

- Có O201 và O202 đúng items không?
- Referenced quantities/values có semantics đúng không?
- Source reference status phản ánh sequence không?
- Có order clone/cancel/rejected follow-on khác trong scope không?

Từ O201:

- Preceding document/item có phải Q201 không?
- Data/price policy có đúng reference đó không?
- Có item direct/manual khác mà header source không thể hiện hết không?
- Actual saved quantity có phải60 không?

Không chỉ đọc một phía. Nếu app hiển thị document flow rút gọn, dùng detail/capability được cấp để chứng minh item relationships.

### 11.3. Nhiều nguồn hoặc nhiều targets

Một quotation có thể tạo nhiều partial orders như main. Nếu nghiệp vụ muốn gộp nhiều quotations vào một order, phải kiểm compatibility và capability: sold-to/sales area/currency/terms/partners cũng như item mappings.

Không hứa mọi quotations cùng customer đều gộp được. Một order có items từ nhiều nguồn cần trace theo item, không lấy một header quote number áp cho mọi lines.

Extension MIX201 gồm item10 từQ201 và item20 direct chỉ dùng nếu policy/API/app hỗ trợ. Item20 phải giữ nguồn pricing/approval riêng; không coi nó được quote approval bao phủ.

### 11.4. Document flow không phải bảo đảm mọi bước sau đã xong

Main dừng ở orders. Một sơ đồ có node delivery hoặc billing trong extension cần đọc trạng thái actual: created, goods issue posted, billing posted, accounting transfer, cancellation và clearing.

Status relevance phụ thuộc document/item controls. SAP phân biệt reference status ở quotation/contract với các trạng thái confirmed/delivered/billed của order thông thường. Không gộp chúng thành một chữ “Complete” chung. [Status Overview — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/4464b65334e6b54ce10000000a174cb4.html).

### 11.5. Copy làm template khác reference consumption

Một order được copy như template có thể giữ dữ liệu và tạo document relationship theo controls, nhưng mục đích reference/quantity effect khác quote→order.

Nếu source order O201 được dùng để tạo repeat order O20360 trong extension, không tự báo Q201 đã reference160 chỉ vì O203 giống O201. Đọc actual predecessor/indirect chain và quantity-update rules.

Báo cáo cần phân biệt direct reference từ quote với quan hệ gián tiếp hoặc source được dùng làm proposal. Không tạo quan hệ ảo chỉ bằng customer/material/date gần nhau.

## 12. Status phải đọc theo từng chiều

### 12.1. Bảng trạng thái chức năng

| Chiều | Câu hỏi |
|---|---|
| Incompleteness | Dữ liệu đã đủ cho action nào? |
| Internal approval | Offer/order đang chờ ai duyệt? |
| Output | Version nào đã gửi/được gửi thành công? |
| Validity | Offer nằm trong window nào tại thời điểm xử lý? |
| Reference | Chưa/partial/full reference theo rules? |
| Rejection/outcome | Item nào không tiếp tục, reason gì? |
| ATP/confirmation | Order quantity được xác nhận ngày nào? |
| Delivery/billing | Logistics/billing đã đến bước nào? |
| Credit/accounting | Có block, FI transfer hoặc open item nào? |

Một quote hết validity vẫn có thể chưa được reference. Một quote rejected có thể complete về xử lý nhưng conversion không đạt100%. Một order reference đúng vẫn có thể bị credit hoặc delivery block.

### 12.2. Header và item aggregation

Clone ITEMS201 có hai quote items độc lập:

~~~text
Item10:100EA MAT201.
Item20:50EA MAT202.
Order chỉ reference toàn item10.
Item20 chưa reference.
~~~

Item10 full không đủ nói toàn quote full. Nếu item20 rejected theo supported process, header xử lý có thể complete, nhưng đó là sự pha trộn full reference và rejection, không phải hai items đều chuyển thành orders.

Không cộng quantities khác UoM/material thành một conversion measure rồi suy business outcome nếu định nghĩa không có cơ sở.

### 12.3. Reference status code cần đọc theo ngữ cảnh

Một app có thể biểu diễn not/partial/full bằng A/B/C; nơi khác dùng labels hoặc status tổng hợp khác. Không lấy chữ C trong một field làm bằng chứng tất cả controls đã hoàn tất.

Giữ field definition, object level và timestamp trong evidence. Nếu status hiện khác expected, kiểm actual flow/quantities trước khi quy là report display bug.

### 12.4. Requested khác confirmed

Clone ATP201: O201 ordered60, requested30/03, chỉ confirmed40 vào30/03 và20 vào05/04 theo fixture.

Expected:

~~~text
Order quantity60.
Quote referenced quantity60 theo main policy.
Confirmation split40+20=60.
Requested date khác một phần confirmed date.
Không có goods issue chỉ từ confirmations.
~~~

Nếu customer không chấp nhận ngày mới, cần order/change/rejection process. Không tự giảm quote reference xuống40 chỉ vì40 được confirmed ở ngày requested.

## 13. Reporting: pipeline, conversion và actual sales

### 13.1. Không cộng mọi document values thành doanh thu

Sau main sequence:

~~~text
Inquiry quantity200.
Quotation quantity100/net95.000.000.
Orders60+40/net95.000.000.
Billing/FI/payment chưa có.
~~~

Không cộng quote95.000.000 với order95.000.000 thành sales190.000.000. Inquiry quantity200 cũng không cộng vào order requirements nếu process không coi nó là actual order demand.

### 13.2. Định nghĩa conversion trước khi tính

Với quotation Q201:

| Checkpoint | Quantity conversion theo fixture | Value conversion theo giá cố định |
|---|---:|---:|
| Sau O201 |60/100=60% |57.000.000/95.000.000=60% |
| Sau O202 |100/100=100% |95.000.000/95.000.000=100% |

Hai tỷ lệ tình cờ bằng nhau vì cùng material/unit price và không charges/scales. Trong dữ liệu nhiều items/prices, không suy quantity ratio bằng value ratio.

Inquiry I201 complete sau reference đầu tiên không đồng nghĩa inquiry quantity conversion100%. Nếu báo cáo muốn inquiry-to-quote quantity ratio trong fixture thì100/200=50%, tách với completion status.

### 13.3. Giá trị report measure phải có nguồn

Chốt:

~~~text
Population:quotation items nào?
Date basis:created/validity/accepted/order date?
Denominator:offered quantity/value nào và version nào?
Numerator:referenced orders nào?
Rejection/cancellation/change effects:
Currency và conversion rate/date:
Direct orders có nằm trong measure không?
Snapshot/cutoff:
Header/item/schedule/condition grain:
~~~

Một quote rejected sau partial order không được biến thành100% order conversion vì header complete. Một order direct giống quote price không được tính như referenced conversion nếu không có actual link theo định nghĩa.

### 13.4. Tránh nhân amount khi join

Một Q201/item10 nối tới hai order items. Nếu join quote header95.000.000 vào cả hai rows rồi SUM, sẽ thành190.000.000. Quote value phải được giữ một lần ở source grain hoặc aggregate theo thiết kế.

Một order item có nhiều schedule lines và pricing conditions. Không nhân order quantity60 hoặc net57.000.000 theo số dòng điều kiện.

Khóa cần giữ:

~~~text
Source document/item.
Target document/item.
Relationship type và quantity/UoM.
Schedule-line key nếu phân tích confirmation.
Condition key nếu phân tích pricing.
Document version/change timestamp nếu dùng.
Currency và measure basis.
~~~

### 13.5. Revenue/accounting cần scope khác

Order entry và quote conversion là chỉ tiêu bán hàng. Actual revenue/receivable cần billing/accounting evidence và chính sách ghi nhận của quy trình. Main chưa có các bước đó.

Nếu extension tạo billing, đừng dùng mỗi billing status để suy mọi revenue recognition hoặc payment đã xong. Đọc FI transfer, cancellation và settlement trong đúng scope.

## 14. Quản trị thay đổi và trách nhiệm

### 14.1. Thay offer trước và sau acceptance

Khi thay price/quantity/validity/partners:

1. Xác định source quote và phiên bản/nội dung khách đã nhận.
2. Chốt authority cần duyệt lại.
3. Kiểm các orders đã reference.
4. Chọn supported change/new-quote process.
5. Ghi output/acceptance mới nếu cần.
6. Kiểm remaining/reference status và target conditions sau action.

Không viết lại Q201 để làm O201 cũ có vẻ đúng với một offer khác. Nếu giá order sai, xử lý order/correction theo dependencies và quyền được giao.

### 14.2. Interface/API tạo order

Nếu order được tạo từ hệ thống ngoài:

- Payload phải có source document/item references đúng cấu trúc.
- External customer PO key/idempotency design phải rõ.
- Pricing mode và manual conditions được truyền phải có authority.
- API supported behavior có thể khác thao tác UI.
- Target document phải được đọc lại sau create.
- Timeout cần kiểm commit trước retry.
- Error feedback phải chỉ rõ source/item và owner.

Text quote number trong payload không tự là technical reference. Một interface tạo order có price950.000 nhưng không có flow link vẫn không đạt quoted-order policy.

### 14.3. Phân công

| Công việc | Owner chính |
|---|---|
| Nhu cầu/offer/acceptance | Sales business owner |
| Price/discount/validity authority | Pricing/sales manager theo policy |
| Customer/material/partner data | Master-data owner |
| Type/category/copy/status behavior | SD functional owner |
| API mapping/retry/feedback | Integration owner cùng SD |
| ATP/fulfillment | Logistics owner trong extension |
| Billing/credit/FI | FI/SD owner trong extension |
| Conversion/report measures | Sales analytics owner |
| End-to-end acceptance | Process owner |

Giải thích được nguyên nhân chưa đồng nghĩa issue đã resolved. Cần actual documents/status/values sau xử lý và owner xác nhận tiêu chí đóng.

## 15. Runbook kiểm chứng end-to-end

### 15.1. Trước khi tạo chứng từ

~~~text
Case/clone ID:
Environment/product/deployment/release:
Sales area/customer/partner/material master:
Source/target document types:
Item categories/schedule rules:
Copying requirements/data transfer:
Reference mandatory/optional policy:
Completion/quantity policy:
Pricing policy and amount basis:
Validity/approval/incompleteness:
Roles and authorizations:
Cutoff/timezone:
Expected source/target references:
~~~

Dùng dữ liệu master và kỳ thử được dự án cho phép. Không tạo chứng từ thật cho khách để hoàn thành bài.

### 15.2. Chạy main sequence SQ201

1. Tạo hoặc đọc I201 / item10 với200EA và dates fixture.
2. Tạo Q201 có reference I201, quantity100, price/discount/validity đúng.
3. Kiểm quote/item status, conditions và document flow trước order.
4. Tạo O201 **với reference** Q201 / item10, quantity 60.
5. Đọc target order/item, pricing, predecessor link và quote referenced quantity.
6. Tạo O202 **với reference** Q201 / item10, quantity 40.
7. Đọc cumulative reference, remaining, completion và net values.
8. Ghi rõ delivery/billing/FI/payment là chưa chạy trong main.
9. Đối chiếu source/target/conditions/status theo từng checkpoint.

Không tạo O201 từ scratch rồi nhập 950.000 để tiết kiệm thời gian. Nếu UI/API không tạo được reference, ghi lỗi/blocked và kiểm capability/configuration; đừng biến clone direct thành main PASS.

### 15.3. Chạy clones có kiểm soát

Mỗi clone dùng documents/master context độc lập:

~~~text
DIRECT201: direct order/current price.
OVER201: cố reference quá remaining.
EXPIRE201: order sau validity.
SCALE201: scales và policy copy/redetermine.
ATP201: ordered vs confirmed dates.
ITEMS201: nhiều items, một item referenced.
MIX201: quoted và direct items nếu được hỗ trợ.
CONCURRENT201: hai actions gần đồng thời.
~~~

Không tạo clones trên cùng Q201 rồi cộng reference quantity ngoài main. Ghi source IDs/version và reset opening/scope trước mỗi run.

### 15.4. Kiểm pricing sau save

1. Đọc source conditions tại thời điểm reference.
2. Đọc target pricing elements và net value.
3. Kiểm base/discount/scales/tax/charges/FX theo policy.
4. Kiểm price unit/UoM/currency.
5. Kiểm manual repricing/change history.
6. Kiểm approval/output/customer acceptance version.
7. Ghi expected arithmetic và residual/rounding.
8. Nếu target reprices, phân loại behavior theo config, không sửa report để khớp.

### 15.5. Kiểm reference status sau save

Đối với từng source item:

~~~text
Original source quantity.
Each target reference document/item.
Quantity copied/effective.
Cumulative quantity.
Remaining/reference eligibility.
Completion/rejection/status.
Document-flow timestamps.
Reversal/change/cancel effects nếu có.
~~~

Một source item được coi là fully referenced chỉ khi actual status/quantity semantics và policy cho phép. Không suy từ số target rows hoặc header status rút gọn.

### 15.6. Evidence pack

| Nhãn | Nội dung |
|---|---|
| E-SCOPE | Product/release/sales area/type pair và policy |
| E-MASTER | Customer/partner/material/UoM/sales data |
| E-INQ | Inquiry header/item, requested quantity/date/status |
| E-QUOTE | Quote header/item, validity, conditions, approval/output |
| E-ORDER | Each order/item, quantity, price, customer reference |
| E-COPY | Requirements/data transfer/pricing/reference controls |
| E-FLOW | Predecessor links, item references, cumulative quantities |
| E-STATUS | Incomplete/approval/validity/reference/rejection states |
| E-REPORT | Conversion/pipeline measure, grain, cutoff |
| E-EXCEPTION | Error, overreference, expiry, retries, corrections |
| E-RESULT | Expected/actual, outcome, owner và việc còn lại |

Các nhãn phục vụ bài học, không phải object type SAP.

### 15.7. PASS/FAIL/BLOCKED/NOT RUN

- **PASS:** actual reference, quantities, pricing, status và evidence đạt expected của clone.
- **FAIL:** đủ preconditions nhưng behavior, link, amount, status hoặc report sai.
- **BLOCKED:** thiếu master, capability, quyền, kỳ, source hoặc dữ liệu cần thiết.
- **NOT RUN:** chưa thực hiện bước/clone đó.

Q201 PASS không làm O201 PASS tự động. O201 reference đúng nhưng price sai là FAIL pricing của clone, không cần gọi link sai nếu link đã đúng. Main chưa delivery/billing thì ghi NOT RUN hoặc ngoài scope, không đánh FAIL.

## 16. Ma trận kiểm thử đề xuất

Đây là kế hoạch kiểm, chưa phải kết quả đã chạy trên tenant.

| ID | Ca kiểm | Expected trọng tâm |
|---|---|---|
| T01 | Scope/release | Chốt S/4HANA/deployment và supported presales path |
| T02 | Master readiness | CUST201/SHIP201/PAY201/MAT201/sales area hợp lệ |
| T03 | Inquiry creation | I201 200EA, dates và status đúng |
| T04 | Inquiry→quote reference | Q201 100 EA, item link và completion first-reference |
| T05 | Quote conditions | Base1.000.000, discount5%, net 950.000 |
| T06 | Quote validity | 01/03–31/03/2027 và output/version evidence |
| T07 | Quote approval | Đúng actor/policy nếu scope có approval |
| T08 | O201 reference | Q201 / item10→60EA, net57.000.000 |
| T09 | Partial quote status | Referenced60, remaining 40, partial status |
| T10 | O202 reference | Q201 / item10→40EA, cumulative 100 |
| T11 | Quote completion | Fully referenced theo fixture, không delivery/billing claim |
| T12 | Document flow | Item-level links đúng, không chỉ text/reference |
| T13 | Direct order clone | Current price 1.045.000, không quote reference |
| T14 | Direct vs quoted report | Không gộp conversion như referenced nếu link thiếu |
| T15 | Overreference | Quote 100 không thành cumulative 110 |
| T16 | Expired quote | Không order ngoài validity nếu chưa authorized extension |
| T17 | Quote extension | Audit/version/output/conditions/status sau gia hạn |
| T18 | Scale behavior | Policy giữ hay redetermine được chứng minh |
| T19 | Header charge/discount | Partial allocation/cumulative không nhân charge |
| T20 | UoM conversion | BOX/EA semantics và consumed-equivalent đúng |
| T21 | Multiple schedule lines | Không nhân reference quantity theo schedule lines |
| T22 | Inquiry completion | First-reference policy vs actual quantity semantics |
| T23 | Quote rejection | Reason/outcome không tạo order giả |
| T24 | Partial+rejection | Source statuses tách referenced và rejected items |
| T25 | Follow-on reversal | Cumulative/reference status sau cancel/reversal đúng rules |
| T26 | Multiple quotation sources | Item-level source links và compatibility |
| T27 | Customer PO reference | CPO201 khác SAP predecessor link |
| T28 | Customer/partner change | Snapshot/re-determination policy đúng |
| T29 | Pricing date/currency | Amount/rate/date basis đúng |
| T30 | Manual repricing | Authority/history/effect on quote commitment |
| T31 | Incomplete document | Không đánh complete chỉ vì save draft |
| T32 | Approval/output/acceptance | Tách ba evidence/version |
| T33 | ATP extension | Ordered60, confirmation 40 + 20 không đổi reference |
| T34 | Delivery/billing extension | Trạng thái logistics/FI riêng với quote reference |
| T35 | API create | Payload source/item refs, idempotency và target readback |
| T36 | Timeout/retry | Target commit check trước retry |
| T37 | Concurrent reference | Cumulative source quantity không vượt policy |
| T38 | Item categories | Source/target item rules và copy pair đúng |
| T39 | Report conversion | Quantity/value denominator/numerator đúng |
| T40 | Report grain | Không nhân quote/order/schedule/condition rows |
| T41 | Security/roles | SALES/PRC/SD/AUD làm đúng scope |
| T42 | Cutoff/timezone | Status/reference/value snapshot cùng basis |
| T43 | Correction/change | Original/corrected refs, pricing và status history |
| T44 | Final handoff | Expected/actual, unresolved exceptions và owner |

Các extension chưa có data/capability phải ghi BLOCKED/NOT RUN. Không dùng main VND case để đánh PASS cho scales, FX, multiple UoM, delivery hoặc billing.

## 17. Bài tập độc lập

### 17.1. Quy ước

Dùng SQ201 trừ khi đề ghi clone. Không có tax/FX/freight/delivery/billing/payment ngoài dữ kiện. Các câu độc lập; không cộng values giữa main và clones.

### 17.2. Đề bài

**A — Inquiry và quotation.** I201 / item10 là200EA. Q201 tạo với reference100EA theo first-reference inquiry policy. Inquiry item status và quantity reference cần kết luận thế nào? Có được báo inquiry remaining 100 để tạo quote thứ hai không?

**B — Hai orders từ một quote.** Q201 100 EA net 950.000. O201 reference 60, O202 reference 40. Tính referenced/remaining sau từng order, values và quote status. Có sửa original quote quantity thành40 sau O201 không?

**C — Direct order.** DIRECT20160EA không reference quote, current base1.100.000 và discount5%. Tính net unit/value. Có thể PASS quoted-order control chỉ vì giá bằng Q201 nếu người dùng nhập tay950.000 không?

**D — Pricing copy.** O201 có link Q201 nhưng target net 1.045.000 do pricing policy redetermine current conditions. Reference check và pricing check kết luận ra sao?

**E — Overreference.** Quote 100 đã reference 60; user cố tạo thêm order50. Tính cumulative 110 theo proposal. Expected control và evidence trước/after save là gì?

**F — Expiry.** Q201 validity hết31/03; order tạo02/04. Có dùng quote price/reference không nếu chưa extension? Cần owner và evidence nào?

**G — Report join.** Q201 header 95.000.000 nối với O201 / O202. Report cộng thành190.000.000. Source values có sai không? Grain và measure nào phải sửa?

**H — ATP.** O201 order60, confirmation40 ngày30/03 và20 ngày05/04. Quote referenced quantity là bao nhiêu? Có goods issue chỉ từ confirmations không?

**I — Nhiều items.** Quote item10 100EA được reference đủ; item20 50EA bị reject. Header quote xử lý thế nào? Có thể nói cả quote “converted 100% to orders” không?

**J — Retry.** API timeout sau khi target O201 đã commit nhưng source chưa nhận response. Có tạo order mới với CPO201 để lấy success không? Trình tự xử lý?

### 17.3. Tự đối chiếu

| Câu | Checkpoint |
|---|---|
| A | Inquiry complete theo first-reference fixture sau Q201; không suy remaining 100 có thể reference. Original inquiry quantity vẫn200 và status/flow cần đọc. |
| B | Sau O201: referenced 60, remaining 40, partial; sau O202: referenced 100, remaining 0, full/complete. Values57m+38m=95m. Không sửa original quote quantity. |
| C | Net unit1.045.000, value 62.700.000. Không PASS quoted-order control vì thiếu predecessor link dù nhập tay950.000. |
| D | Reference link có thể đúng; pricing behavior FAIL main policy nếu expected giữ950.000. Tách hai kết luận, kiểm copy/pricing config. |
| E | Không chấp nhận cumulative 110 trái policy; kiểm source remaining 40, target save/commit, message và document flow trước retry/correction. |
| F | Không dùng offer cũ theo main policy nếu chưa gia hạn/approval. Owner sales/pricing; evidence validity, extension/version, approval/output và target action. |
| G | Source Q/O values không tự sai; report nhân header theo hai target rows. Giữ quote header một lần và order values ở target grain. |
| H | Quote referenced 60, confirmation split40+20 chỉ là ATP/date. Không có goods issue chỉ vì confirmations. |
| I | Item10 referenced full; item20 rejected. Header outcome phải tách full reference/rejection; không nói cả quote converted to orders 100%. |
| J | Đọc target commit/source refs/queue trước; reprocess feedback. Không tạo order business mới cùng CPO201 chỉ để lấy success. |

### 17.4. Bridge B

~~~text
Q201 original: 100 EA ×950.000 =95.000.000.
O201 referenced: 60 EA ×950.000 =57.000.000.
Q remaining after O201:40EA.
O202 referenced: 40 EA ×950.000 =38.000.000.
Q cumulative referenced:100EA.
Q remaining after O202:0.
57.000.000 +38.000.000 =95.000.000.
~~~

Không cộng Q201 value 95.000.000 vào O201 / O202 để báo285.000.000. Quote và orders là các lớp của cùng offer/order sequence.

### 17.5. Câu hỏi giải thích

1. Vì sao inquiry completion có thể khác inquiry remaining quantity?
2. Vì sao quote reference link và price copy là hai checks?
3. Vì sao direct order cùng giá không thay referenced order?
4. Vì sao completion rule phải đọc ở item level?
5. Vì sao quote validity khác requested delivery date?
6. Vì sao output/approval/customer acceptance cần version?
7. Vì sao ATP confirmations không làm tăng reference quantity?
8. Vì sao quote header không cộng với order values trong sales conversion?
9. Vì sao retry cần kiểm target commit trước?
10. Vì sao item10 full và item20 rejected không đồng nghĩa mọi quote item đã thành orders?

Trả lời bằng source/target item keys, pricing/reference rules và actual status; không chỉ nêu “có tham chiếu”.

## 18. Nghiệm thu và bàn giao

### 18.1. Điều kiện đạt

Một ca inquiry/quotation/order đạt khi:

1. Sales area/customer/material/partners và UoM hợp lệ.
2. Source/target document types và item categories đúng scope.
3. Copying pair/requirements/data transfer được xác nhận.
4. Inquiry/quote/order references là technical links ở đúng item.
5. Original/reference/remaining quantities có semantics rõ.
6. Completion/rejection/validity status đúng rule.
7. Pricing behavior và amounts đúng policy, date/currency/price unit.
8. Approval/output/customer acceptance tách riêng.
9. Direct/quoted paths không bị gộp sai.
10. Report conversion dùng đúng population, grain và measure.
11. API/retry/correction giữ idempotency và lịch sử.
12. Các bước delivery/billing/FI/payment được đánh giá đúng scope.

Không yêu cầu mọi sales order phải có inquiry hoặc quotation. Mục tiêu là path được thiết kế có controls và evidence đủ để xác nhận kết quả của chính path đó.

### 18.2. Mẫu defect

~~~text
Title: [source-target/pricing/status/report] Sai lệch cụ thể
Environment/product/deployment/release:
Sales area/customer/partner/material:
Source document/type/item/version:
Target document/type/item/version:
Reference/quantity/UoM/remaining:
Validity/approval/output/acceptance:
Expected pricing/conditions/value:
Actual pricing/conditions/value:
Copying requirement/data-transfer evidence:
Message/status/document flow:
API/retry/correction history:
Impact:
Owner SD/pricing/master/integration/report:
Tiêu chí đóng:
Evidence/timestamps:
~~~

Ví dụ: “O201 có predecessor Q201 / item10 nhưng net 1.045.000 thay950.000; reference PASS, pricing FAIL theo main policy”. Không gọi lỗi là “quote không liên kết” khi link đã đúng.

### 18.3. Mẫu bàn giao

~~~text
Case/clone:
Environment/product/deployment/release:
Sales area/customer/partners/material/UoM:
Inquiry/reference:
Quotation/reference/validity/conditions:
Order(s)/reference/quantities/values:
Copy/pricing/completion policies:
Statuses/approval/output/acceptance:
Document-flow keys và remaining:
Direct/extension paths:
Delivery/billing/FI/payment scope:
Report conversion measure/grain/cutoff:
Expected vs actual:
PASS / FAIL / BLOCKED / NOT RUN theo checkpoint:
Exceptions/owners:
Evidence:
Việc tiếp theo:
~~~

Sales owner chịu nhu cầu/acceptance; pricing manager chịu conditions/discount; master-data owner chịu customer/material/partners; SD functional owner chịu types/copy/status; integration owner chịu payload/trace/retry; analytics owner chịu conversion measures. Process owner tập hợp kết quả, không thay quyết định chuyên trách.

## 19. Tài liệu tham khảo

Chọn đúng product/deployment/release. SQ201, document IDs, dates, quantities, values và pricing rules là dữ liệu học tập; không phải số chứng từ hoặc giá mặc định của tenant.

- [Using Presales Documents — SAP Learning](https://learning.sap.com/courses/exploring-sap-s-4hana-sales-essentials-br/using-presales-documents_b23b2418-88db-4494-99d1-bda90e0af1f1): inquiry/quotation và việc sử dụng không bắt buộc trong mọi process.
- [Processing a Sales Quotation and Converting It to a Sales Order — SAP Learning](https://learning.sap.com/courses/applying-business-processes-in-sap-s-4hana-sales-execution-and-order-management/processing-a-sales-quotation-and-converting-it-to-a-sales-order_c4f2a8b1-3e9d-4c7f-8b3a-2d5e9f1c4b07): validity, conversion with reference và giá quote.
- [Manage Sales Quotations — SAP Help](https://help.sap.com/docs/PRODUCT_ID/a376cd9ea00d476b96f18dea1247e6a5/eac49356c2968251e10000000a4450e5.html): actions trên quotation như subsequent order, extend validity và reject.
- [Analyzing the Copying Control for Sales Documents — SAP Learning](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/analyzing-the-copying-control-for-sales-documents_c9bc5197-f6df-4793-b0a8-000fcbb1684b): completion rules, document flow và reference quantities.
- [Introducing Copy Control — SAP Learning](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sales-configuration/introducing-copy-control_aa545c09-ccd9-4734-92e5-d1fc42fdb056): Public Edition copy-control scope và requirements.
- [Copy Control Mechanism in Sales and Distribution — SAP Help](https://help.sap.com/docs/SUPPORT_CONTENT/abap/3353525998.html): copying requirements, data transfer, quantity, pricing type và document flow.
- [Pricing requirement routine not working when creating sales order from quotation — SAP KBA](https://userapps.support.sap.com/sap/support/knowledge/en/3551653): ví dụ behavior pricing khi tạo order từ quote.
- [Status Overview — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/4464b65334e6b54ce10000000a174cb4.html): reference status khác các status delivery/billing/confirmation.

Tài liệu mô tả cơ chế. Nghiệm thu cần actual source/target items, conditions, references, statuses, quantities và report readback cùng cutoff.
