# Đảo goods issue và xử lý các chứng từ đã phát sinh tiếp theo

Một lần goods issue bị post nhầm có thể đã tạo material document, accounting document và trạng thái cho phép billing. Nếu invoice, thanh toán hoặc phản hồi kho đã phát sinh, sửa quantity trên delivery không đủ để đưa quy trình về đúng trạng thái.

Bài hướng dẫn xác định **có nên đảo goods issue, phải xử lý dependencies nào trước và đọc lại kết quả ở đâu**. Trong SAP Functional, mục tiêu là nối dữ liệu chủ, chứng từ logistics, quantity và bút toán giữa các phân hệ để xác định sai lệch; không chỉ làm một status trở lại “Not Started”.

## 1. Mục tiêu và phạm vi

### 1.1. Sau bài học

Người học có thể:

1. Phân biệt GI reversal, billing cancellation, unpick, xóa delivery và customer return.
2. Dựng document/dependency map trước khi correction.
3. Xác định phạm vi reversal của một delivery hoặc một posting group.
4. Xử lý invoice đã tạo, accounting transfer và cleared receivable theo đúng owner.
5. Đối chiếu stock, inventory value, COGS, revenue và receivable trước/sau.
6. Làm rõ ảnh hưởng đến delivery, source order và phần quantity còn mở.
7. Tách luồng ERP shipping đơn giản khỏi WM/EWM và kho ngoài.
8. Đọc log, queue, movement references và tránh duplicate reversal/reposting.
9. Thực hiện recovery rồi kiểm chứng kết quả bằng evidence.
10. Bàn giao blocker/deviation với expected, actual và next owner cụ thể.

### 1.2. Mô hình chính

Main dùng SAP S/4HANA Sales/LE-SHP với outbound delivery và valuated material, không có warehouse system phân tán. Correction được thực hiện qua business application của delivery; material/accounting documents được đối chiếu sau đó.

WM/EWM, Cloud Warehouse Management, intercompany, stock transport, payment, eDocument và transport execution là các nhánh riêng có điều kiện. Không ghép tất cả thành một chuỗi nút bấm dùng cho mọi tenant.

Không có PRACTICE_CONTEXT riêng được cung cấp. Case **GI 217** và các clones trong bài là dữ liệu học tập tự chứa, không phải kết quả đã chạy trên một SAP tenant.

### 1.3. Phiếu chốt môi trường

~~~text
Product/deployment/release:
Company/sales area/plant/storage location:
Order type/delivery type/item category:
Movement type và reversal movement type:
Warehouse architecture và owner posting:
Business app/API/transaction được hỗ trợ:
Billing relevance/type/cancellation type:
Accounting transfer/clearing status:
Tax/eDocument/output scope:
Posting dates/open periods/reversal reason:
Batch/serial/HU/quality/stock-category scope:
Transport/carrier/POD status:
External messages/queues và correlation IDs:
Roles/authorization, lab/change authority:
Cutoff để reconciliation:
~~~

Tên app, action và transaction có thể khác theo deployment. Nếu chức năng không được cấp hoặc không hỗ trợ kiến trúc, ghi BLOCKED; không đổi kiến trúc trên giấy để tiếp tục.

### 1.4. Kết quả cần kiểm độc lập

| Lớp | Câu hỏi sau correction |
|---|---|
| Business | Hàng thực tế đang ở đâu? Khách còn cần quantity nào? |
| Source demand | Order/item còn relevant, open hoặc đã được đóng có lý do? |
| Delivery | Document còn tồn tại? Quantity và GI/picking status nào có hiệu lực? |
| Inventory | Movement/reversal nào đã post? Stock đúng plant/category không? |
| Accounting | Inventory/COGS và billing/AR có đúng offset hoặc remaining balance không? |
| Warehouse | Tasks/HUs/bins/serials và ERP state đã đồng nhất chưa? |
| Integration | Event đã nhận, post, acknowledge hay đang chờ? |
| Output | Invoice, ASN, packing list và carrier messages nào còn hiệu lực? |

Một lớp PASS không thay cho cả quy trình PASS. Cancellation invoice có thể đã tạo nhưng chưa post FI; GI reversal có thể thành công nhưng hàng vẫn đang trên xe.

## 2. Hiểu đúng “đảo goods issue”

### 2.1. Các hành động không thay thế nhau

| Hành động | Tác động chính | Không tự chứng minh |
|---|---|---|
| GI reversal | Hủy hiệu lực của posting GI bằng reversal/cancellation document | Picking đã được trả về bin hoặc delivery đã bị xóa |
| Billing cancellation | Hủy billing bằng cancellation document, xử lý accounting theo trạng thái | Stock đã tăng lại hoặc GI đã đảo |
| Unpick/cancel picking | Hoàn tác execution/picking theo process kho | Có reversal của GI đã post |
| Unpack/repack | Đổi cấu trúc/assignments HU và nội dung packing | Nhu cầu nguồn đã bị hủy |
| Delete/reject/zero delivery | Loại hoặc hoàn tất delivery theo capability/status | Customer order đã hủy hoặc invoice đã được sửa |
| Customer return | Nhận hàng thực tế trả về bằng returns process | Original outbound GI phải bị xóa |
| Credit memo | Điều chỉnh nghĩa vụ tiền theo billing process | Hàng đã được nhận lại hoặc logistics duplicate đã được sửa |
| Order quantity change/rejection | Đổi demand có hiệu lực hoặc đóng phần không còn thực hiện | Existing delivery/GI tự được đảo |

Correction phải chọn theo business event. Nếu hàng đã được khách nhận đúng rồi trả lại một phần, thường cần returns/claim flow phù hợp, thay vì đảo toàn bộ GI để làm như hàng chưa từng xuất.

### 2.2. Quy tắc của luồng LE-SHP trong bài

SAP Help mô tả GI reversal tạo cancellation document, dùng quantity và valuation từ posting gốc, cập nhật quantity/value và document flow. Trong luồng này reversal áp dụng toàn delivery; delivery đã billed một phần hoặc toàn bộ cần hủy billing trước. GI status được đưa về chưa bắt đầu và delivery requirements được reset theo process. [Goods Issue Reversal — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/021cbf53d25ab64ce10000000a174cb4.html).

Không suy quy tắc trên thành “mọi hệ thống SAP chỉ có một reversal unit”. EWM có posting group và status rules riêng; các nhánh chuyên biệt phải đọc đúng tài liệu của chúng.

Reset delivery requirements không đồng nghĩa mọi quantity của sales order trở thành eligible tạo delivery mới. Delivery hiện có vẫn có thể giữ assignment; cần kiểm source→target quantities.

### 2.3. Không sửa trực tiếp posting gốc

Sau khi GI đã post, không chỉnh quantity/value trong material document để che sai lệch. SAP hướng dẫn muốn đổi dữ liệu liên quan GI thì đảo GI, sửa outbound delivery và post GI lại. [Goods Issue — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/aff0b3f5f46c42a2b2c0fabfc233bab2/64f81a71edf5490ab522a829be075827.html?locale=en-US&version=LATEST).

Cũng không dùng một manual FI journal để thay cho logistics reversal: journal có thể thay số dư kế toán nhưng không sửa delivery status, material quantity hoặc source assignment.

### 2.4. Reversal giữ lịch sử

GI gốc và reversal đều phải trace được. Net GI là kết quả bù trừ theo references, không là thao tác xóa dấu vết.

~~~text
Original outbound GI 12 EA.
Reversal của đúng GI đó 12 EA.
Net GI hiện tại 0 EA.
~~~

Report gross postings vẫn có thể hiện12 outbound và12 reversal. Nhãn “đã xuất24” do cộng trị tuyệt đối là sai business meaning.

### 2.5. Kỹ thuật thành công và business đúng

Nếu xe đã rời cổng với12 EA, một reversal đưa ERP stock từ38 về50 không làm hàng quay về kho vật lý. Việc system cho phép một action chưa đủ chứng minh nên làm action đó.

Chốt physical custody, business intent và transport status trước. Nếu dùng reversal để sửa lỗi posting trong khi hàng thật chưa xuất, phải có evidence tình trạng hàng và kế hoạch execution tiếp theo.

## 3. Dựng dependency map trước correction

### 3.1. Các nhánh của một delivery

~~~text
Sales order/item
  └─ Outbound delivery/item
       ├─ Picking/tasks/HUs/serial assignments
       ├─ Goods issue → material document → inventory/COGS journal entries
       ├─ Billing → billing accounting document → clearing/payment
       ├─ Warehouse distribution → execution → messages về ERP
       ├─ Transport/carrier/POD
       └─ Packing list/ASN/customer outputs/eDocument references.
~~~

Các nhánh liên kết nhau nhưng không phải lúc nào cũng phát sinh theo một thứ tự tuyệt đối. Ví dụ một interface có thể đang chờ acknowledgement trong khi target posting đã tồn tại.

### 3.2. Dữ liệu tối thiểu phải thu thập

~~~text
Order/item và original/effective quantity:
Delivery/item và quantity/UoM:
GI material document/item/year và posting date:
Reversal document nếu đã có:
Accounting company/document/year:
Billing IDs/items, cancellation references và transfer status:
Clearing document/payment refs nếu có:
Warehouse/transport IDs, ownership và execution statuses:
Output/message IDs, sent/received state:
Change history và cutoff:
~~~

Document number đơn lẻ có thể chưa duy nhất nếu thiếu fiscal year/company context. Không retry theo một số chụp trên màn hình mà chưa xác định exact business object.

### 3.3. Phân loại dependency

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| Hard prerequisite của chức năng | Delivery đã billed trong main LE-SHP | Xử lý billing trước rồi xác minh |
| Warehouse execution constraint | HU/task/loading/transit status | Đúng owner và supported reversal sequence |
| Accounting constraint | Period, clearing, currency/valuation | FI/MM owner kiểm theo posting thực tế |
| External commitment | ASN/carrier/eInvoice đã gửi | Correction/cancel/change theo process tương ứng |
| Reporting delay | Extract trước reversal | Reconcile cutoff, không post bù |
| Duplicate/in-flight event | Request timeout nhưng posting có thể đã xảy ra | Tra target và message trước retry |

Không coi mọi dependency là nút “hủy” phải bấm. Có dependency chỉ cần xác minh và giữ nguyên, có dependency phải được xử lý thành một correction riêng.

### 3.4. Chặn tự động hóa lặp trong correction

Nếu billing job hoặc GI interface có thể chạy lại trong lúc sửa, cần kiểm soát đúng scope bằng job/filter/block/correction window được phép trong lab.

Không tắt toàn hệ thống hoặc bỏ controls chung chỉ để sửa một delivery. Ghi object được giữ, owner, thời điểm bắt đầu/kết thúc và điều kiện release.

Sau billing cancellation, source có thể trở lại billing eligibility. Đừng để job tạo invoice mới trước khi GI/delivery quantity được sửa.

### 3.5. Bản kế hoạch correction có thể kiểm tra

Một kế hoạch tối thiểu gồm:

1. Lỗi business và physical state đã xác minh.
2. Exact documents trong scope, gồm các documents liên quan cùng posting group.
3. Action owner cho billing, logistics, warehouse, FI và integration.
4. Prerequisites, dates/reasons và expected state sau từng action.
5. Cách xử lý nếu action dừng giữa chuỗi.
6. Evidence và readback để release lại execution.

Không ghi “hủy ngược tất cả” thay cho kế hoạch. Hủy payment không phải mặc định của mọi cancellation, và một shipment đã thực hiện cần quyết định riêng.

## 4. Case GI 217: đảo12, giao lại10, còn2

### 4.1. Dữ kiện của fixture

| Dữ kiện | Giá trị giả lập |
|---|---|
| Company/sales area | C217 / S217-D20-V20 |
| Material/plant/storage location | MAT217 / P217 / L217 |
| Sold-to/ship-to/shipping point | ST217 / SH217 / SP217 |
| Order/item | SO217/item10, 12 EA |
| Main delivery | D217A, ban đầu12 EA |
| Sales/base/picking UoM | EA, 1:1 |
| Opening stock | 50 EA unrestricted |
| Standard carrying cost giả định | 80.000 VND/EA, không đổi trong sequence |
| Selling price giả định | 120.000 VND/EA |
| Tax/discount/freight/exchange differences | Không có trong fixture |
| Partial policy | Được phép giao10 trước và2 ở đợt sau; không đóng thiếu |
| Warehouse | Main không dùng WM/EWM phân tán |
| Dates/periods | D0/D1 là mốc lab trong cùng kỳ mở, không là ngày thực |
| Other movements/payment/returns | Không có trong main |

Các giá trị tiền chỉ phục vụ đối chiếu. Trong tenant phải dùng currency, valuation, account determination và business data hợp lệ; không hardcode account numbers theo bài.

### 4.2. Vì sao cần correction?

12 EA đã được picked/staged nhưng **chưa rời công ty**. Theo yêu cầu shipping đã xác nhận, đợt hiện tại chỉ được ship10;2 còn ở kho để giao sau.

Người vận hành post GI 12 sớm và hệ thống đã tạo invoice 12, posted FI, chưa nhận payment. Cần:

~~~text
Hủy hiệu lực invoice 12.
Đảo toàn bộ GI 12 của D217A.
Đưa execution về quantity 10 bằng supported process.
GI 10 và billing10.
Giữ residual 2 mở của SO217.
~~~

Đây không phải khách trả2 sau khi đã nhận12. Cũng không phải khách giảm tổng order từ12 xuống10.

### 4.3. Document labels

| Nhãn trong bài | Ý nghĩa |
|---|---|
| GI217-1 | Original GI 12 |
| FI-GI217-1 | Journal effect của GI 12 |
| BILL217-1 | Original invoice 12 |
| FI-BILL217-1 | Accounting effect của invoice 12 |
| BILL217-C1 | Cancellation billing của BILL217-1 |
| GI217-R1 | Reversal của GI217-1 |
| GI217-2 | GI 10 sau correction |
| BILL217-2 | Invoice 10 sau correction |

Đây là aliases học tập, không phải yêu cầu hệ thống tạo document numbers như vậy. Khi chạy lab, điền exact IDs/company/year và references thật.

### 4.4. Expected quantity checkpoints

| Mốc | Trạng thái | Delivery active | Net GI | Trong delivery chưa GI | Chưa có delivery | Stock |
|---|---|---:|---:|---:|---:|---:|
| Q0 | SO12, chưa delivery | 0 | 0 | 0 | 12 | 50 |
| Q1 | D217A 12 created/picked | 12 | 0 | 12 | 0 | 50 |
| Q2 | GI 12 bị post nhầm | 12 | 12 | 0 | 0 | 38 |
| Q3 | Invoice 12 posted | 12 | 12 | 0 | 0 | 38 |
| Q4 | Invoice 12 đã canceled, FI offset đủ | 12 | 12 | 0 | 0 | 38 |
| Q5 | Đảo GI 12, D217A còn12 | 12 | 0 | 12 | 0 | 50 |
| Q6 | Điều chỉnh execution/delivery còn10 | 10 | 0 | 10 | 2 | 50 |
| Q7 | GI 10 | 10 | 10 | 0 | 2 | 40 |
| Q8 | Invoice 10 posted | 10 | 10 | 0 | 2 | 40 |

Active delivery quantity ở đây là quantity hiện hành của D217A, gồm phần đã GI; không cộng snapshot12 cũ vào quantity 10 mới.

Bridge cho fixture sạch:

~~~text
Order 12 = net GI + active delivery chưa GI + chưa có delivery.
~~~

Ở Q5: 12 =0+12+0. Ở Q6: 12 =0+10+2. Ở Q8: 12 =10+0+2.

Reversal làm net GI về0, nhưng chưa tự mở source12 để tạo delivery mới vì D217A vẫn giữ12.

### 4.5. Expected value checkpoints

Đơn vị tiền: VND. COGS/revenue/AR là net effects của riêng fixture, không phải toàn số dư tài khoản công ty.

| Mốc | Inventory value | Net COGS | Net revenue | Net AR |
|---|---:|---:|---:|---:|
| Q0/Q1 | 4.000.000 | 0 | 0 | 0 |
| Q2 | 3.040.000 | 960.000 | 0 | 0 |
| Q3 | 3.040.000 | 960.000 | 1.440.000 | 1.440.000 |
| Q4 | 3.040.000 | 960.000 | 0 | 0 |
| Q5/Q6 | 4.000.000 | 0 | 0 | 0 |
| Q7 | 3.200.000 | 800.000 | 0 | 0 |
| Q8 | 3.200.000 | 800.000 | 1.200.000 | 1.200.000 |

Không có payment nên net AR ở Q8 là receivable1.200.000. Nếu có clearing/payment, phải dùng clone riêng.

### 4.6. Stock vật lý và stock sổ

Q2–Q4 stock sổ38 trong khi50 EA vẫn nằm trong công ty theo physical evidence. Reversal Q5 sửa posting sai để stock sổ trở lại50; không là một lần nhận hàng mới từ khách.

Q6 unpick/repack2 xử lý nội bộ để chỉ10 tiếp tục shipment. Chỉ sau execution/GI đúng ở Q7 mới có outbound 10 theo fixture; còn40 EA thuộc stock của công ty.

Không suy unrestricted-by-bin từ bảng tổng nếu picking/staging process dùng stock categories khác. Main cô lập inventory total đơn giản; warehouse details phải chốt riêng khi triển khai.

## 5. Xử lý billing và accounting dependencies trước GI reversal

### 5.1. Tra tất cả billing references

Trước khi reverse D217A, đọc document flow ở item level:

~~~text
D217A/item → BILL217-1/item.
BILL217-1 → accounting document?
BILL217-1 → cancellation document đã có chưa?
Có invoice khác/partial invoice cho cùng delivery không?
Có billing document chứa thêm deliveries/items khác không?
Có credit/debit memo, payment, clearing hoặc eDocument liên quan không?
~~~

Không dừng ở một invoice header tìm được đầu tiên. Nếu delivery đã billed qua nhiều documents, phải xác định toàn bộ billed scope đang cản reversal.

Đừng dùng invoice list hoặc customer statement làm bằng chứng invoice gốc đã canceled. Cần exact billing cancellation reference/status.

### 5.2. Kết quả của billing cancellation

SAP mô tả cancellation tạo một billing document đối ứng và mở lại billed reference cho billing. Nếu invoice đã được posted FI, cancellation cũng phải được posted để offset; nếu chưa transfer FI thì không tạo journal entries cho cặp đã canceled theo scenario đó. [Canceling Billing Documents — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/2a70b6535fe6b74ce10000000a174cb4.html).

Trong main, BILL217-1 đã posted FI. Chỉ thấy BILL217-C1 created chưa đủ đạt Q4; phải kiểm accounting effect của cancellation.

~~~text
BILL217-1: original12, amount1.440.000.
BILL217-C1: hủy đúng BILL217-1.
FI effects của cặp được offset đúng1.440.000.
Net revenue 0 và net AR 0 của fixture.
GI vẫn12, stock vẫn38.
~~~

Không suy cancellation billing đã sửa stock hoặc COGS.

### 5.3. Trình tự thực hiện trong main

1. Kiểm invoice, cancellation capability, role và dates/reason.
2. Giữ D217A khỏi automatic rebilling trong correction window theo process lab.
3. Thực hiện cancel đúng BILL217-1.
4. Lưu cancellation ID và reference tới original.
5. Kiểm original/cancellation status, messages và accounting transfer.
6. Tra journal entries theo company/year, xác minh offset đúng.
7. Đọc lại delivery billing state cho bước reversal tiếp theo.
8. Ghi Q4 và evidence.

Manage Billing Documents hoặc Change Billing Documents có thể là entry point theo deployment. Trong classic GUI, VF11 là ví dụ transaction cancellation khi tenant cung cấp. Không dùng tên transaction thay cho việc xác minh scope và result.

### 5.4. Invoice chưa transfer FI

Clone NOFI217: invoice 12 đã tạo nhưng chưa post FI; không có payment.

Sau cancellation thành công theo supported process, kiểm original và cancellation posting/cancellation state. Không tự tạo journal entry “bù”1.440.000 nếu không có original FI posting để offset.

Quantity side vẫn như trước: stock 38 và net GI 12 cho tới khi GI thật sự được đảo. NOFI217 chỉ thay trạng thái billing/accounting transfer, không thay original GI.

### 5.5. Partial billing

Clone PARTBILL217: D217A 12 đã GI,6 EA đã billed qua invoice riêng;6 chưa billed.

Trong main LE-SHP rule, delivery đã billed một phần vẫn có dependency billing. Không giả định được reverse “6 chưa invoice” trong delivery 12 bằng action partial GI reversal.

Expected plan:

- Xác định invoice 6 và mọi follow-on của invoice đó.
- Xử lý cancellation đúng scope được hỗ trợ.
- Đọc lại billed/cancellation status.
- Chỉ khi prerequisites đạt mới reverse entire delivery theo chức năng.
- Điều chỉnh execution/delivery rồi post lại quantity hợp lệ.

Nếu invoice 6 có payment hoặc eDocument, mở nhánh riêng trước khi chốt plan. Không lấy case không payment để suy toàn bộ correction là vài nút bấm.

### 5.6. Collective invoice

Clone COLLECT217 có một invoice chứa D217A 12 và D217B 8. Người dùng chỉ muốn sửa A.

Cancellation scope và khả năng cancel item phụ thuộc billing scenario/app. Đọc supported capability; nếu phải hủy toàn invoice, cả B cũng chịu tác động billing và có thể trở lại due list.

Handoff phải nêu:

~~~text
Items bị ảnh hưởng ngoài A:
Original amounts/quantities của từng reference:
Cancellation scope thực tế:
Những deliveries nào cần rebill và khi nào:
Cách tránh rebill trùng hoặc bỏ sót B:
Accounting/output/customer impacts:
~~~

Không reverse GI của B chỉ vì B nằm cùng invoice nếu business không cần và không có dependency buộc làm vậy.

### 5.7. Invoice đã cleared hoặc đã có payment

Clone PAY217: invoice 12 đã được khách thanh toán/cleared. Không áp net AR của main và không hủy bank receipt mặc định.

Phải tra customer line items, clearing document, payment và any residual/difference items. FI owner quyết định cancellation/clearing/refund/reallocation process phù hợp.

Các khả năng cần phân biệt:

| Nghiệp vụ | Điều cần xác minh |
|---|---|
| Invoice bị hủy nhưng cash receipt là thật | Cash không tự biến mất; tiền được giữ như khoản nào? |
| Clearing liên kết sai invoice | Có cần reset clearing để phân bổ lại? |
| Payment bản thân bị post nhầm | Có correction payment riêng hay không? |
| Khách cần hoàn tiền | Refund process và approval/evidence riêng |
| Rebill10 sau cancellation 12 | Chênh lệch payment còn dư được xử lý thế nào? |

Không khẳng định invoice cleared luôn cấm billing cancellation hoặc luôn bắt buộc reset clearing trước. Reaction phụ thuộc process/configuration và trạng thái accounting. SAP có riêng hướng dẫn xử lý clearing và billing-cancellation issues; phải đọc actual log và FI state. [FAQ in Billing Cancellation — SAP Help](https://help.sap.com/docs/SUPPORT_CONTENT/sd/3362914887.html).

Nếu cần reset clearing, đó là action có log và ảnh hưởng open items, không phải refund. SAP mô tả reset clearing loại clearing data; xử lý clearing document còn phụ thuộc trường hợp. [Resetting Clearing — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/ab80d1538cdf4608e10000000a174cb4.html?locale=en-US&q=reset+transaction+data&state=PRODUCTION&version=2608.500).

### 5.8. Không reverse FI đơn độc để vượt billing prerequisite

Nếu invoice originated từ Sales billing, dùng correction tại business process và kiểm accounting link. Một manual reversal journal không tự làm SD invoice có cancellation reference hoặc delivery đủ điều kiện reverse GI.

Nếu FI correction đặc biệt được yêu cầu, cần plan của owner và reconciliation trở lại SD; không coi đó là đường tắt mặc định trong bài.

## 6. Thực hiện GI reversal trong main LE-SHP

### 6.1. Gate trước action

| Gate | Expected trước Q5 |
|---|---|
| Object | Đúng D217A và GI217-1,12 EA |
| Billing | Các relevant billing dependencies đã được xử lý |
| Quantity | Không có reversal thành công trước đó của cùng GI mà chưa nhận diện |
| Physical | 12 EA chưa rời công ty theo evidence |
| Posting | Date/reason và kỳ kế toán/kho được phép |
| Configuration | Movement có reversal movement được hỗ trợ |
| Ownership | Main ERP shipping, không có warehouse system đang sở hữu action |
| Automation | Không có job/message cạnh tranh sẽ post lại ngoài plan |
| Identity | Batch/serial/HU nếu có phù hợp scope reversal |
| Role | Executor có quyền cho exact action/object |

Movement type601/602 có thể là cặp điển hình của standard customer GI và reversal trong fixture phù hợp; không nhập tay602 để thay delivery reversal. Với custom types, kiểm mapping, account determination và business action thật.

### 6.2. Chọn delivery và đọc selection

Trong classic LE-SHP, VL09 là ví dụ entry point khi được cung cấp. Fiori/app/API tương ứng cần xác nhận theo deployment.

SAP hướng dẫn chọn deliveries theo criteria, thực hiện cancel/reverse và đọc reversal log/errors. [Reverse Goods Issue — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/051cbf53d25ab64ce10000000a174cb4.html).

Thực hành main:

1. Mở business action reverse GI.
2. Chọn exact delivery hoặc selection hẹp đủ nhận diện D217A.
3. Kiểm selected rows trước execution; không để cả route/day bị chọn vô ý.
4. Kiểm original quantity 12 EA và posting reference.
5. Nhập date/reason theo app/process nếu có.
6. Execute một lần.
7. Đọc log từng object và ghi result, không chỉ tổng số dòng processed.
8. Đọc lại delivery/document flow/material movements và journals.

Một selection trả nhiều deliveries không có nghĩa tất cả được phép đảo theo business request. Selection là scope kỹ thuật; phải khớp scope correction.

### 6.3. Không reverse chỉ2 của delivery 12

Trong main, lỗi là cần shipment10 thay vì12. Không gọi reverse GI 2 cho riêng phần chênh lệch trên delivery 12 vì chức năng đang dùng đảo toàn delivery.

Phương án:

~~~text
GI 12 gốc → reversal 12 → delivery/execution10 → GI 10.
~~~

Net outbound cuối là12−12+10=10. Chỉ post inbound2 bằng manual movement có thể làm stock total giống40 nhưng không tạo đúng correction chain, GI status hoặc document semantics.

### 6.4. Đọc lại Q5

| Đối tượng | Expected sau success |
|---|---|
| GI217-1 | Vẫn có history, liên kết tới reversal |
| GI217-R1 | Reversal12 của đúng GI217-1 |
| Net GI | 0 |
| Stock | 50 EA |
| Inventory value | 4.000.000 VND theo fixture |
| Net COGS | 0 |
| D217A | Còn12 EA, GI status được reset theo main |
| Source | Chưa có delivery 0; nhu cầu12 vẫn được D217A đại diện |
| Billing | Original invoice/cancellation history còn đầy đủ |

Không suy picking status đã về0 chỉ từ GI status. Đọc actual picking/tasks/packing để chọn bước execution tiếp theo.

Nếu cancellation document có nhưng stock/journal readback chưa như expected, giữ scope correction và điều tra postings/cutoff. Không tiếp tục GI 10 để che lệch.

### 6.5. Status reset không là xóa chứng từ

Reversal không tự xóa D217A, không tự hủy SO217 và không tự quyết định residual được giao tiếp hay canceled.

Nếu business muốn bỏ cả delivery, phải xử lý dependencies sau reversal bằng supported delete/reject/zero/completion process của solution. Nếu muốn giao tiếp, giữ delivery và chỉnh execution đúng quantity.

### 6.6. Khi timeout hoặc không thấy success

Một timeout chỉ cho biết client chưa nhận đủ kết quả. Trước khi bấm lại:

1. Đọc document flow và material reversal references.
2. Kiểm GI status và posting logs.
3. Kiểm accounting effect và stock ở đúng cutoff.
4. Tra technical request/message/correlation ID nếu có.
5. Phân loại chưa post, đã post, hoặc state chưa chắc.
6. Retry/reprocess theo supported process cho trạng thái đã xác minh.

Nếu reversal đã post, không tạo thêm manual receipt 12. Đừng dùng stock tăng như bằng chứng duy nhất vì có thể có movements khác ngoài scope.

## 7. Hoàn tác picking, packing và chỉnh delivery

### 7.1. Sau reversal hàng vẫn phải được quản lý vật lý

Ở Q5,50 EA thuộc stock của công ty;12 đang staged theo fixture. Đợt hiện tại chỉ cần10.

Cần xác nhận:

~~~text
12 đang ở bins/staging/HUs nào?
Có serial/batch restrictions không?
2 sẽ được trả vị trí nào?
Quantity nào còn assigned cho D217A?
Action nào cập nhật picking/packing và delivery nhất quán?
~~~

Không chỉ giảm delivery 12→10 rồi để pick/HU assignments12 tiếp tục được load.

### 7.2. Q6 trong main

1. Chọn supported cancel/unpick/repack process theo setup.
2. Trả2 khỏi assignment của shipment hiện tại; ghi vị trí/category.
3. Giữ hoặc dựng lại picking/packing10 hợp lệ.
4. Điều chỉnh D217A quantity 10 bằng business application.
5. Kiểm source residual 2 được mở đúng.
6. Kiểm delivery 10, picked/packed10 theo prerequisites và không còn active assignment của2.
7. Stock tổng vẫn50, net GI 0.
8. Ghi Q6.

Thứ tự cụ thể giữa unpick, unpack và quantity change phụ thuộc capability. Invariant cần đạt là delivery 10 và execution quantities/identity đồng nhất trước GI.

### 7.3. Không unpick hai lần

Nếu chức năng correction đã tự xử lý một phần warehouse state, không chạy lại một action độc lập mà chưa đọc result. Tương tự, đừng vừa unpick trong warehouse system vừa sửa picking quantity thủ công trong ERP nếu kiến trúc có interface đồng bộ.

Readback phải chỉ ra2 đã được giải phóng ở layer nào, không chỉ ghi “đã unpick”.

### 7.4. Nếu hàng vẫn phải giao đủ12

Clone SAME12-217: lỗi chỉ là GI bị post quá sớm; quantity 12 và business intent không đổi.

Sau reversal, kiểm execution12 còn hợp lệ; khi hàng thật đủ điều kiện xuất, GI 12 lại và billing theo plan. Không giảm xuống10 theo main vì clone có business event khác.

Net GI sau original12−reversal 12+repost12 là12. Có hai outbound postings trong lịch sử không có nghĩa khách được giao24.

### 7.5. Nếu business hủy toàn bộ

Clone CANCEL217: customer không còn cần12, goods chưa rời công ty.

Sau billing/GI correction, cần xử lý unpick/unpack/tasks, loại hoặc close delivery bằng supported process, rồi cập nhật/reject/close source demand có authority.

Nếu chỉ xóa delivery sau reversal mà SO217 vẫn relevant12, source có thể mở lại12 và tạo delivery mới. Do đó completion phải bao gồm source business outcome, không chỉ delivery biến mất khỏi list.

## 8. Post lại GI và billing đúng quantity

### 8.1. Precheck của GI217-2

~~~text
D217A hiện10 EA, source link đúng.
2 còn mở theo order agreement, không nằm trong delivery khác.
Picking/packing/serial/batch/HU quantity 10 hợp lệ.
Old GI đã reversed; không có pending duplicate posting.
Physical shipment10 đã đủ điều kiện.
Dates/periods/reason/cost assumptions đã chốt.
Billing cancellation/automation state được kiểm soát.
~~~

Không dùng original GI date như proof hàng10 đã xuất. Actual execution/posting mới phải có evidence riêng.

### 8.2. Q7 và Q8

GI 10 xong:

~~~text
Gross outbound postings:12+10=22.
Reversal quantity:12.
Net GI:10.
Stock:50−10=40.
Inventory value:40×80.000=3.200.000.
Net COGS:10×80.000=800.000.
Source residual chưa delivery:2.
~~~

Tạo invoice 10 theo billing prerequisites và release FI đúng process:

~~~text
Gross invoice quantity:12+10=22.
Canceled invoice quantity:12.
Net billed quantity:10.
Net revenue và AR:10×120.000=1.200.000.
~~~

Các công thức ở đây dùng fixture không taxes/payment/credit memo khác. Trong report thật, phải map billing types/signs và cancellation references, không trừ mọi số có chữ “credit” một cách máy móc.

### 8.3. Delivery complete, order vẫn còn2

D217A quantity 10 đã GI có thể hoàn tất bước shipping của nó, trong khi SO217 quantity 12 vẫn partial/open2 theo main.

Không đánh order 100% delivered chỉ vì mọi active delivery hiện có đều complete. Ledger cần giữ2 chưa được gán delivery và reason/next date.

Phần2 có thể tạo delivery mới khi due và policy cho phép. Đó là fulfillment tiếp theo; không tạo trong correction main nếu fixture chưa yêu cầu execution đợt sau.

### 8.4. Release automation

Sau final readback:

1. Xác nhận không còn cancellation/reversal messages pending ngoài dự kiến.
2. Kiểm due-list của order/delivery với quantity đúng.
3. Release object/job filter/block theo process đã dùng.
4. Giám sát một vòng xử lý phù hợp để không tạo invoice hoặc GI trùng.
5. Lưu evidence kết thúc correction window.

Không bỏ block trước khi quantity 10 và residual 2 được đối chiếu; cũng không để block vô thời hạn làm2 không thể thực hiện mà không có owner.

## 9. Đối chiếu bút toán và giá trị

### 9.1. Bút toán minh họa của fixture

Không đưa account numbers; tenant dùng actual account determination.

| Sự kiện | Debit | Credit |
|---|---|---|
| GI217-1: GI 12 | COGS 960.000 | Inventory960.000 |
| BILL217-1: invoice 12 | Customer AR 1.440.000 | Revenue1.440.000 |
| BILL217-C1: cancellation 12 | Revenue1.440.000 | Customer AR 1.440.000 |
| GI217-R1: reverse12 | Inventory960.000 | COGS 960.000 |
| GI217-2: GI 10 | COGS 800.000 | Inventory800.000 |
| BILL217-2: invoice 10 | Customer AR 1.200.000 | Revenue1.200.000 |

Đây là economic direction theo giả định đơn giản. SAP có thể trình bày reversal bằng negative posting hoặc line representation tùy configuration; kiểm signed amounts/debit-credit và references, không chỉ vị trí dòng.

### 9.2. Hai loại giá khác nhau

GI cost 80.000/EA và invoice selling price 120.000/EA không thay thế nhau.

~~~text
GI reversal 12 dùng quantity/value của GI gốc trong main.
Billing cancellation 12 offset invoice amounts tương ứng.
Corrected GI 10 có value800.000 trong fixture.
Corrected invoice 10 có amount1.200.000 trong fixture.
~~~

Không lấy invoice 1.440.000 làm inventory receipt value. Không lấy current sales price để tính GI reversal.

### 9.3. Khi valuation phức tạp hơn

Moving average, split valuation, Material Ledger/actual costing, special stock, multiple currencies, price changes hoặc subsequent revaluation có thể làm actual journal presentation cần phân tích thêm.

Trước khi kết luận sai:

- Nối reversal tới exact original material document/item.
- Đọc quantities, valuation areas/types và currencies.
- Tách original/reversal khỏi price differences/revaluations khác.
- Kiểm posting dates và periods.
- So ledger/currency view cùng scope.
- Chuyển discrepancy tới MM/FI/CO owner với evidence.

Không đưa manual journal “cho khớp” trước khi biết nguyên nhân. Các số tiền main không là công thức tuyệt đối cho mọi valuation method.

### 9.4. AR zero khác payment refunded

Ở Q4, net AR 0 là vì invoice và cancellation offset trong main không payment. Nó không có nghĩa một khoản cash đã được hoàn.

Trong PAY217 có payment thật, cần đọc customer balance/open items/clearing và bank effect riêng. Statement “invoice canceled” không đủ để nói “khách không còn tiền trong hệ thống”.

### 9.5. Posting dates và periods

Phân biệt GI date, reversal posting date, billing date, cancellation billing date, document date, entry time và fiscal period.

Main cùng kỳ mở để tập trung correction chain. Với kỳ đã đóng:

~~~text
Không tự chọn ngày cũ chỉ để báo cáo cùng tháng.
Không tự mở MM/FI period.
Không dùng current stock để suy stock ở posting period trước.
Không đổi posting date mà bỏ qua valuation/accounting và business policy.
~~~

Owner phải xác nhận date/reason và process hợp lệ của product. Nếu supported app không cho date cần thiết hoặc period chưa được phép, ghi BLOCKED với exact message và state hiện tại.

### 9.6. Cross-period không là mất lịch sử

Nếu authorized reversal nằm kỳ sau, kỳ gốc có thể vẫn thể hiện original posting và kỳ sau có correction. Report phải trình bày cả posting-period view lẫn business-event chain theo mục đích.

Không “di chuyển” original document trong report sang kỳ sau mà không nói rõ transformation. Khi KPI theo shipment date khác financial period, định nghĩa hai views riêng và giữ references.

## 10. WM/EWM và kho ngoài: chọn đúng owner

### 10.1. Không chuyển nguyên runbook ERP sang EWM

Delivery đã distributed có thể được warehouse system sở hữu execution. ERP chỉ giữ một phần dữ liệu và nhận confirmation; sửa hoặc reverse trực tiếp ở ERP có thể bị chặn hoặc tạo state không đồng nhất.

Ghi rõ embedded/decentralized EWM, Cloud WM hoặc external WMS. Không đồng nhất “decentralized Warehouse Management” trong một tài liệu LE-SHP với mọi khả năng reversal của EWM hiện đại.

SAP EWM có hướng dẫn reverse GI từ delivery apps của outbound process. Điều đó cho thấy cần đúng entry point của kiến trúc, thay vì kết luận warehouse-managed delivery không bao giờ đảo được. [Reversal of Goods Issue — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/dc252be566274d87b0d9c75f3171a794.html).

### 10.2. Mapping tối thiểu cho EWM217

Clone EWM217 dùng12 EA nhưng thay warehouse architecture. Trước correction, nối:

~~~text
SO217/item10
→ ERP outbound delivery/item
→ EWM outbound delivery order/item
→ EWM outbound delivery/GI document
→ warehouse tasks/HUs/serial/batch contents
→ GI confirmation message
→ ERP material/accounting documents.
~~~

Objects có thể khác theo deployment; không giả định mọi hệ thống đều có outbound delivery request trung gian. Dùng mapping thực tế và external references.

ERP12 và EWM12 là hai biểu diễn của cùng demand 12, không cộng thành24. Reversal confirmation về ERP cũng không phải receipt hàng độc lập cần post thêm lần nữa.

### 10.3. Reversal unit có thể lớn hơn một delivery

SAP EWM mô tả khi nhiều outbound deliveries được GI chung thành một material document, cancellation áp dụng toàn material document; không thể chọn một delivery riêng trong nhóm đó bằng cách giả định group không tồn tại. [Outbound Delivery — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/82391b566b1c4d9ea5d4c131e95ba1d8.html).

Clone GROUP217:

~~~text
A12 và B8 được GI chung theo grouping của fixture.
Business chỉ yêu cầu sửa A.
Posting group/cancellation unit thực tế bao gồm cả A và B.
~~~

Trước execution phải xác nhận group scope và tác động lên B. Không hứa reverseA12 riêng nếu chức năng yêu cầu group20; cũng không tự reverse group20 mà chưa có correction plan cho B.

Nếu doanh nghiệp cần các deliveries được correction độc lập, đây là yêu cầu thiết kế execution/posting từ trước, không là quyền tách tùy ý material document đã post.

### 10.4. HUs, tasks, loading và transit status

EWM reversal có thể phụ thuộc HU grouping, related deliveries, warehouse tasks, loading/out-of-yard state và billing integration. SAP KBA nêu các nhóm lỗi liên quan những điều kiện này. Dùng exact message của tenant để xác định prerequisite, không dùng danh sách lỗi như lệnh bỏ qua controls. [KBA 2576316 — SAP Support](https://userapps.support.sap.com/sap/support/knowledge/en/2576316).

Precheck:

| Nhóm | Câu hỏi |
|---|---|
| Group | Có deliveries/items phải reverse cùng nhau không? |
| HU | Một HU chứa nhiều delivery contents? HU ở đâu? |
| Execution | Loading, goods movement, leave-yard/transit trạng thái gì? |
| Tasks | Open/confirmed/canceled tasks nào liên quan? |
| Serial/batch | Identity có còn đúng và available cho correction? |
| Integration | ERP đã nhận GI gốc chưa? Có queue pending? |
| Billing | Hủy billing manual hay integration behavior chuyên biệt? |
| Authorization | Warehouse/quality actions nào cần role? |

Không sao chép HU chứa12 vào hai objects để vượt group restriction. Không set out-of-yard về chưa bắt đầu nếu xe thật đã rời mà chưa có business correction.

### 10.5. Chuỗi EWM có kiểm soát

Một plan chức năng, không là menu path áp cho mọi tenant:

1. Xác minh physical/transport state và dependency map.
2. Xác nhận warehouse system là owner action.
3. Giải quyết billing/accounting prerequisites theo actual integration.
4. Reverse GI tại supported warehouse app cho exact cancellation unit.
5. Tra warehouse reversal document và changed statuses.
6. Tra outbound message/queue và ERP target reversal.
7. Kiểm stock/valuation/net GI ở cả hai systems theo cùng cutoff.
8. Xử lý picking/HU/task correction tiếp theo.
9. Chỉ post/release lại khi source, warehouse và ERP đều nhất quán.

Nếu warehouse success nhưng ERP pending, kết quả là đang đồng bộ hoặc blocked theo evidence, chưa đủ end-to-end PASS.

### 10.6. Cloud WM: zero quantity không phải universal delete

SAP có hướng dẫn riêng cho S/4HANA Cloud Public Edition warehouse-managed delivery không còn cần: reverse GI, xử lý tasks/picking, điều chỉnh quantity về0 và hoàn tất flow để cập nhật LE. Đây là nhánh product/process cụ thể. [KBA 3052822 — SAP Support](https://userapps.support.sap.com/sap/support/knowledge/en/3052822).

Không áp zero-and-complete cho main muốn giao10, hoặc cho mọi ERP/EWM deployment. Không gọi zero quantity là đã xóa vật lý mọi document/history.

Trước khi dùng nhánh này, xác nhận:

~~~text
Đúng product/deployment và scenario của hướng dẫn?
Business muốn cancel toàn delivery hay chỉ sửa quantity?
Warehouse tasks/picking/packing đã xử lý đúng?
Zero completion gửi message gì về LE?
Source demand cần mở lại hay phải được cancel/reject?
Output và customer commitments đã xử lý?
~~~

### 10.7. External WMS

Nếu kho ngoài không có supported reversal interface hoặc mapping chưa đủ, không post đảo ở ERP rồi coi WMS tự hiểu.

Cần integration contract mô tả command/event, original reference, reversal identity, quantity/UoM, posting dates, acknowledgement và duplicate handling. Có thể phải thực hiện correction tại WMS rồi gửi reversal event, hoặc một orchestrated process khác đã được thiết kế.

Functional owner phải ghi business invariant: cùng một outbound 12 được đảo đúng một lần ở inventory/accounting, warehouse state tương ứng và source assignment không bị nhân đôi.

## 11. Message, queue và retry

### 11.1. Ba trạng thái cần tách

| Tình huống | Evidence | Kết luận |
|---|---|---|
| Command chưa đến target | Không có target posting; queue/request state xác minh | Reprocess theo supported path |
| Target đã post nhưng reply/ack chậm | Có reversal/material document và reference đúng | Không post bù; xử lý acknowledgement |
| Target xử lý lỗi | Error log, no successful posting theo exact reference | Sửa cause và reprocess đúng object |
| Chưa xác minh target | Thiếu quyền hoặc chưa tra được reference | BLOCKED/UNKNOWN, không đoán để retry |
| Partial orchestration | Một layer xong, layer khác chưa | Giữ từng state và owner; không báo toàn chuỗi xong |

Không dùng “màn hình còn Complete” làm bằng chứng target chưa post nếu screen/cache hoặc interface state đang trễ.

### 11.2. EVENT217

Clone EVENT217: warehouse đã tạo reversal 12, ERP client timeout. Người vận hành đề nghị manual goods receipt 12 để bù.

Cần kiểm:

1. Original GI reference và reversal event/correlation ID.
2. Warehouse result và timestamp.
3. ERP material document đã có reversal 12 chưa.
4. ERP accounting effect và delivery GI state.
5. Queue/error/ack status.
6. Có retry tự động đang chạy không.

Nếu ERP đã post reversal 12 thì receipt 12 thêm làm stock tăng sai từ50 lên62 trong fixture sạch. Dù physical stock vẫn50, một action “bù” thiếu evidence sẽ tạo lỗi mới.

### 11.3. Idempotency phải được xác nhận

Không giả định mọi SAP API hoặc middleware đều tự nhận diện duplicates cùng cách. Request ID kỹ thuật mới có thể vẫn đại diện cùng business event.

Ghi key của original posting và business reversal identity. Khi retry, dùng cơ chế supported của interface; không tạo delivery/reversal event mới chỉ vì lần gửi trước bị timeout.

Sau reprocessing, verify một reversal hợp lệ của original GI, không chỉ queue xanh.

### 11.4. Đồng bộ thời gian

Warehouse event time, ERP posting date, entry time, middleware receive time và report extraction time có thể khác.

Ví dụ:

~~~text
10:00 warehouse reverse thành công.
10:01 message gửi.
10:03 ERP reversal post.
10:05 acknowledgement về.
~~~

Report ERP lúc10:02 và warehouse lúc10:04 có thể lệch tạm thời. Không yêu cầu chúng khớp như cùng cutoff.

Khi reconciliation, ghi state tại cutoff và pending events. Sau processing xong, chạy lại readback đúng scope thay vì ghi inventory adjustment để ép hai extracts bằng nhau.

### 11.5. Nếu phải can thiệp thủ công

Plan phải xác định manual action thay thế event nào, cách ngăn duplicate khi message cũ tiếp tục và reconciliation sau đó.

Không tự “xóa queue rồi post tay” chỉ để màn hình hết lỗi. Queue có thể mang evidence và dependencies của các events khác; intervention thuộc owner có thẩm quyền và cần exact scope.

Bài không yêu cầu thao tác technical queue trên hệ thống thật. Trong lab, ghi BLOCKED nếu chưa có approved supported recovery procedure.

## 12. Chứng từ tiếp theo ngoài billing

### 12.1. Transport và carrier

GI reversal không tự thu hồi hàng, hủy hợp đồng vận tải hoặc đảo departure/loading statuses.

Trước correction, kiểm:

- Xe/consignment đang planning, loaded, departed hay completed.
- HUs/containers đang ở kho, yard hoặc trên đường.
- Carrier booking/label/tracking đã phát sinh.
- Có freight settlement hoặc carrier invoice không.
- Delivery assignments có đổi khi quantity 12→10 không.
- Ai thông báo change/cancel và bằng chứng phản hồi là gì.

Trong main hàng chưa rời công ty, nhưng labels hoặc booking vẫn có thể cần thay theo process. Không giả định carrier sẽ hiểu quantity mới khi chỉ ERP đổi delivery.

### 12.2. Packing list, ASN và invoice outputs

Sau cancellation/repost:

~~~text
Packing list12 cũ: có còn dùng để load không?
ASN12 đã gửi: cần change/cancel/new message nào?
Invoice 12: cancellation output nào đã được phát hành?
Invoice 10: đúng amount/quantity và customer reference chưa?
Labels/HUs: có map đúng10 thực giao không?
Obsolete outputs: được kiểm soát version và history thế nào?
~~~

Không sửa PDF12 thành10 bằng tay để thay source correction. Output phải được tạo từ source state hợp lệ và phát hành theo policy.

Trong report kết thúc, “billing canceled” và “cancellation output sent” là hai facts riêng. Không lấy một fact thay cho cái còn lại.

### 12.3. eDocument và tax-related process

Nếu invoice gắn eDocument/tax authority/network, đọc đúng country solution, status và supported cancellation/change procedure. Bài không quy định một thứ tự pháp lý chung.

Có thể source cancellation và external acceptance khác thời điểm hoặc có restrictions riêng. Chuyển exact IDs/status/rejection messages tới owner; không tự đổi ngày hoặc số invoice để vượt trạng thái.

Main không có tax/eDocument để tránh giả định địa phương. Nhánh này phải được bổ sung khi tenant có use case thật.

### 12.4. Proof of delivery và customer receipt

Nếu customer đã nhận hàng, dữ kiện đó thay đổi business choice. Một GI reversal thuần kỹ thuật không xóa receipt/POD thực tế.

Clone POD217:12 đã giao đúng cho khách, sau đó khách báo2 lỗi và muốn trả2. Cần returns/claim process cho2 theo policy, giữ original outbound history12; không tự reverse12 rồi GI 10 để làm như khách chưa từng nhận12.

Credit quantity, replacement và physical return receipt có thể khác thời điểm. Theo dõi từng object thay vì ép mọi thứ thành net quantity duy nhất.

### 12.5. Credit/debit memo đã có

Nếu invoice 12 đã có credit 2 trước khi correction, billing cancellation 12 có thể làm net commercial effects khác main.

Tra original invoice, credit/debit memo requests/documents, cancellation references và FI postings. Không bỏ qua credit 2 rồi tạo invoice 10 với giả định net revenue tự thành1.200.000.

Correction plan phải chỉ ra commercial entitlement cuối cùng và documents nào được giữ/hủy/tạo lại. Không nhân đôi customer credit.

### 12.6. Intercompany và stock transport

Không áp main customer sale cho STO hoặc advanced intercompany chain. Những scenarios này có inbound delivery, receipt, intercompany invoice, supplier invoice, stock-in-transit hoặc value-chain documents riêng.

SAP có hướng dẫn correction chuyên biệt cho advanced intercompany scopes, nhấn mạnh reversing từ business applications tương ứng. [KBA 3251600 — SAP Support](https://userapps.support.sap.com/sap/support/knowledge/en/3251600).

Nếu assigned case thuộc nhánh này, dựng full chain và prerequisites riêng. Không reverse issuing GI khi receiving side vẫn giữ receipt/consumption mà chưa có kế hoạch xử lý.

### 12.7. Batch, serial và quality

Reversal quantity 12 cần identity đúng12 đã GI. Nếu serials đã chuyển state, HU chứa nhiều items hoặc batch/quality status thay đổi, phải xử lý theo capability.

Đừng tạo receipt vào batch khác để stock total khớp. Đừng bỏ serial assignment trong report để tránh duplicate identity.

Nếu hàng quay về quality/blocked stock theo returns process, đó là khác main reversal trả stock theo original posting. Không gán cùng expected unrestricted balance cho cả hai.

## 13. Chọn reversal, return hay correction khác

### 13.1. Bảng quyết định nghiệp vụ

| Dữ kiện | Hướng cần phân tích | Evidence quyết định |
|---|---|---|
| GI post nhầm, hàng chưa rời công ty | GI reversal và sửa/repost | Physical custody, original posting, dependencies |
| Quantity12 phải thành10 trước shipment | Main reverse12 rồi execution10/GI 10 | Shipping instruction, picking/HU adjustment |
| Hàng đã giao đúng12, khách trả2 | Returns/claim flow cho2 | POD, return authorization/receipt |
| Chỉ giá bán sai, logistics12 đúng | Billing/pricing correction | Invoice pricing, commercial agreement |
| Chỉ customer invoice reference sai | Supported billing correction theo status | Reference/output requirements |
| GI đúng nhưng report tính trùng | Reporting fix | Grain/joins, source documents không duplicate |
| ERP thiếu ack nhưng reversal đã post | Integration recovery | Target posting và message identity |
| Delivery chưa GI | Delivery/execution change; chưa cần GI reversal | GI status và movement history |
| Customer hủy residual 2 chưa delivery | Source demand closure/change | Authority, open quantity và no target assignment |

Bảng định hướng không thay solution design. Mỗi action phải tương thích product/status và business authorization.

### 13.2. Không sửa lỗi report bằng posting

Clone REPORT217: original12, reversal 12, repost10 đã đúng. Report SUM mọi outbound quantities báo22 và người dùng đề nghị reverse thêm12.

Actual net GI 10 và stock 40 đúng. Sửa logic report để nhận diện reversal references/signs; thêm reversal sẽ tạo logistics sai.

Ngược lại, nếu report đúng nhưng real duplicate posting có thật, không chỉ chỉnh report để giấu dòng. Cần correction tại business process với full evidence.

### 13.3. Không sửa quantity bằng money-only adjustment

Nếu invoice giảm2 nhưng GI vẫn12 trong main hàng thật chỉ ship10, stock sổ còn38 trong khi physical40 sau shipment. Credit2 có thể sửa amount nhưng không sửa stock/COGS/delivery quantity.

Cần phân tích logistics và commercial corrections cùng scope. Mỗi layer phải có document chain hợp lệ; không dùng net money để kết luận net physical quantity.

### 13.4. Order quantity và fulfillment obligation

Sau main Q8, order 12 vẫn còn2. Ba lựa chọn khác nhau:

~~~text
Giữ12, giao2 đợt sau.
Authorized change order 12→10.
Giữ original12, đóng thiếu2 theo policy được phép.
~~~

Chỉ lựa chọn đầu thuộc main. Hai lựa chọn sau cần reason/history/customer authority và report baseline phù hợp.

Không để source demand 12 tiếp tục mở mà nói customer canceled toàn bộ; cũng không tự giảm order để tránh test residual 2.

## 14. Runbook kiểm soát từng checkpoint

Runbook là kế hoạch thực hành cho main GI 217, không là log đã chạy. Điền actual IDs và evidence khi thực hiện trên lab.

### 14.1. Chuẩn bị và chụp trạng thái Q3

1. Chốt product, architecture, role và exact business reason.
2. Xác minh physical12 vẫn trong công ty, shipment cần10 và tổng order vẫn12.
3. Đọc SO217/item10, D217A 12 và source references.
4. Tra GI217-1, stock 38, inventory value3.040.000 và COGS 960.000 theo fixture.
5. Tra BILL217-1, amount1.440.000 và FI posting tương ứng.
6. Xác nhận chưa payment/clearing, chưa credit memo/returns ngoài scope.
7. Kiểm period/date/reason và relevant automation.
8. Lưu document flow, statuses, stock/value evidence tại cutoff.
9. Ghi Q3 và correction plan.

Nếu actual không khớp main, không tiếp tục giả vờ fixture sạch. Ghi clone khác hoặc BLOCKED và bổ sung plan tương ứng; không sửa số đầu vào trên giấy.

### 14.2. Billing cancellation Q4

~~~text
Action:
Cancel đúng BILL217-1.

Readback:
Cancellation reference đúng.
Original/cancellation statuses đúng.
Accounting cancellation posted nếu original đã posted.
Net revenue 0 và AR 0 của fixture.
GI 12/stock 38 vẫn giữ trước reversal.
Không có invoice mới do job chạy xen vào.
~~~

Nếu cancellation created nhưng FI error, ghi state đó và chuyển owner. Không báo Q4 PASS chỉ vì có cancellation number.

### 14.3. GI reversal Q5

~~~text
Action:
Reverse toàn GI của D217A 12 qua supported business app.

Readback:
GI217-R1 tham chiếu đúng GI217-1.
Quantity12 EA, không có duplicate reversal.
Net GI 0, stock 50.
Inventory value4.000.000, net COGS 0 theo fixture.
GI status reset của D217A.
D217A vẫn12; source creation-open0.
Picking/packing actual được ghi riêng.
~~~

Nếu app selection có nhiều deliveries, kiểm log per delivery. Không chọn result tổng “1 error,2 success” rồi kết luận D217A success khi chưa nối keys.

### 14.4. Execution/delivery correction Q6

~~~text
Action:
Supported unpick/repack/adjust để chỉ10 tiếp tục shipment.

Readback:
D217A 10 EA.
Execution contents10 đúng batch/serial/HU nếu có.
2 được giải phóng về vị trí/category theo process.
SO217 residual 2 mở và không nằm trong delivery khác.
Net GI 0; stock tổng50.
~~~

Nếu source residual chưa mở do update/queue chưa hoàn tất, chưa tạo delivery 2 riêng và chưa release automation ngoài plan.

### 14.5. Repost Q7/Q8

~~~text
Action:
GI 10 theo actual shipment readiness.
Billing10 và release FI theo prerequisites.

Readback:
Original GI 12 − reversal 12 + new GI 10 = net GI 10.
Stock 40; inventory value3.200.000; COGS 800.000.
Original billing12 − cancellation 12 + new billing10 = net billed10.
Revenue1.200.000 và AR 1.200.000, chưa payment.
Source residual 2, không được đóng ngoài policy.
Outputs/customer references cập nhật đúng.
~~~

Kết quả này không yêu cầu original documents biến mất. Phải giữ đầy đủ history và references.

### 14.6. Nếu dừng giữa chuỗi

| Điểm dừng | State cần ghi | Next action được kiểm soát |
|---|---|---|
| Sau cancel invoice, trước reverse GI | Net billed0, GI 12, stock 38 | Giữ khỏi rebilling; giải quyết reversal blocker |
| Reverse GI đã xong, chưa adjust | GI 0, delivery 12, stock 50 | Xử lý execution, không tạo delivery 12 trùng |
| Adjust10 xong, chưa GI | Delivery 10, residual 2, GI 0 | Kiểm readiness/identity rồi GI 10 |
| GI 10 xong, invoice chưa post FI | Stock 40/COGS 800.000; billing/FI state cụ thể | Sửa billing transfer, không GI thêm |
| Warehouse reverse xong, ERP chưa xác minh | Hai layer khác state | Tra message/target, chưa manual receipt |
| Có payment/clearing ngoài main | Main assumptions không còn đủ | FI owner lập nhánh PAY217 |

Không restart toàn runbook từ đầu khi đã có partial success. Bắt đầu từ state đã đọc lại và bảo toàn identity của actions đã hoàn tất.

## 15. Evidence và mẫu ghi nhận

### 15.1. Bộ bằng chứng

| Mã | Nội dung |
|---|---|
| E01-SCOPE | Product/release, architecture, roles, cutoff, fixture assumptions |
| E02-PHYSICAL | Vị trí/custody hàng, readiness, loading/POD state theo scope |
| E03-SOURCE | Order/item12, source relevance, partial policy và residual |
| E04-FLOW | Delivery→GI→billing→FI/clearing cùng reversal/cancellation links |
| E05-BILL | Invoice/cancellation IDs, amounts, statuses, output references |
| E06-FI-BILL | Journal entries, transfer state, signed amounts, clearing/payment nếu có |
| E07-GI | Original/reversal/new material documents, quantity/UoM, dates và movement refs |
| E08-FI-GI | Inventory/COGS effects, currencies/valuation và reversal links |
| E09-EXEC | Pick/task/HU/serial/batch quantities trước/sau adjustment |
| E10-INTEGRATION | Message/correlation IDs, queue/error/ack và target posting |
| E11-STATE | Delivery/source statuses và stock/value readback tại từng Q |
| E12-OUTPUT | Packing list/ASN/invoice/cancellation/carrier output version/state |
| E13-RESULT | Expected/actual, PASS/FAIL/BLOCKED, owner và next step |

Evidence cần chứa document key và context. Không giữ ảnh chỉ có ô “Success” mà không thấy object nào được xử lý.

Dùng dữ liệu lab và lược bỏ credentials/customer data thật khỏi tài liệu chia sẻ. Không thay exact quantity/reference bằng ảnh minh họa không cùng fixture.

### 15.2. Execution record

~~~text
Case/clone:
Environment/deployment/release:
Architecture/owner:
Executor/role:
Timestamp/cutoff:

Business reason và physical state:
Source order/item:
Delivery IDs/items:
Original GI document/item/year:
Reversal/new GI references:
Billing/cancellation IDs:
Accounting company/document/year:
Clearing/payment refs nếu có:
Warehouse/HU/task/transport refs:
Message/correlation IDs:

Action và supported app/API:
Preconditions:
Expected:
Actual quantity/UoM:
Actual stock/category/value:
Actual billing/FI/clearing state:
Actual source/delivery/execution statuses:
Dates/reason:
Evidence IDs:

Result: PASS / FAIL / BLOCKED / NOT RUN
Deviation:
Next owner/action:
Automation hold/release state:
~~~

### 15.3. Mẫu defect: net GI đúng nhưng source sai

~~~text
Title:
Sau reverse12 và adjustment D217A 10, source residual vẫn0.

Preconditions:
Order 12; GI 12 đã reverse; delivery 10 hiện hành;
không có delivery khác hoặc closure/rejection.

Expected:
Net GI 0, delivery chưa GI 10, source chưa delivery 2, stock 50.

Actual:
Ghi exact quantities/statuses ở source, delivery và warehouse.
Ghi thời điểm/cutoff, refresh/queue state và supported action đã dùng.

Evidence:
Source history, delivery change, document flow,
warehouse assignments và integration logs nếu có.

Impact:
2 EA chưa có đường thực hiện; nguy cơ tạo bù ngoài source.

Owner:
SD/source update hoặc integration theo evidence;
không kết luận root cause chỉ từ report.
~~~

Mẫu này không khẳng định hệ thống đang có defect; nó hướng dẫn mô tả discrepancy có thể tái hiện.

### 15.4. Mẫu blocker: invoice canceled nhưng FI pending

~~~text
Status:
BLOCKED tại Q4, chưa chạy GI reversal.

Observed:
Cancellation billing created, original reference đúng.
Accounting transfer error; net FI offset chưa xác minh/hoàn tất.

Required:
FI/billing owner xử lý exact transfer message.
Đọc lại original/cancellation journal effects.

Preserved state:
GI 12 và stock 38 theo checkpoint hiện tại.
Automatic rebilling của object còn được giữ theo correction plan.

Next:
Chỉ tiếp tục khi dependency và business plan được xác nhận.
~~~

Không ghi “chưa hủy invoice” nếu SD cancellation đã tạo; nêu chính xác layer pending. Đó là thông tin quyết định recovery.

### 15.5. Kết luận có giới hạn evidence

Dùng các mức:

- PASS: actual và evidence đáp ứng expected của checkpoint trong scope.
- FAIL: actual đã xác minh khác expected đã chốt.
- BLOCKED: prerequisite/capability/role/data còn thiếu.
- NOT RUN: chưa chạy vì dependency hoặc ngoài scope.
- UNKNOWN: chưa có đủ read access/evidence để xác định state; không dùng như PASS.

Không gộp UNKNOWN với “no posting”. Không đánh EWM branch PASS nếu chỉ chạy ERP main.

## 16. Ma trận kiểm chứng đề xuất

Các tests là thiết kế kiểm chứng. Chỉ điền actual/result sau khi chạy tenant phù hợp.

| ID | Tình huống | Expected trọng tâm |
|---|---|---|
| T01 | Preflight main | Order 12, stock 50, cost 80.000, price 120.000, periods mở |
| T02 | Physical check |12 chưa rời công ty; shipment hiện tại cần10, tổng demand 12 |
| T03 | GI 12 đã post | Stock 38, COGS 960.000 và material/FI references đúng |
| T04 | Invoice 12 posted | Revenue/AR 1.440.000, không payment trong main |
| T05 | Reverse khi invoice còn active | Phát hiện billing prerequisite theo main, không bypass |
| T06 | Cancel invoice 12 | Cancellation link đúng; không đổi GI/stock |
| T07 | Cancellation chưa transfer FI | Không kết luận net FI0 khi chưa readback |
| T08 | Main Q4 | Net revenue/AR 0, GI 12, stock 38 |
| T09 | Reverse toàn delivery 12 | Reversal12, net GI 0, stock 50, COGS 0 |
| T10 | Yêu cầu reverse chỉ2 | Không áp partial reversal cho main delivery 12 |
| T11 | Q5 source eligibility | Delivery 12 còn giữ demand, creation-open0 |
| T12 | Picking sau reversal | Đọc actual, không mặc định picked 0 |
| T13 | Adjust execution/delivery 10 | Picking/HU/quantity 10 nhất quán; residual 2 |
| T14 | Repost GI 10 | Net GI 10, stock 40, COGS 800.000 |
| T15 | Rebill10 | Net billed10, revenue/AR 1.200.000 |
| T16 | Source cuối main | Order 12 chưa hoàn tất toàn bộ, còn2 mở |
| T17 | NOFI217 invoice chưa FI | Cancellation không tạo bù một journal gốc không tồn tại |
| T18 | PARTBILL217 billed6 | Xử lý partial-billing dependency trước entire GI reversal |
| T19 | COLLECT217 invoice có A/B | Xác định cancellation scope và impact trên B |
| T20 | PAY217 invoice cleared | Không tự reverse cash/reset clearing ngoài plan FI |
| T21 | SAME12-217 | Reversal12/repost12 cho net12, không giảm quantity theo main |
| T22 | CANCEL217 bỏ toàn order | Delivery/execution và source closure cùng được xử lý |
| T23 | EVENT217 timeout | Tra target posting trước retry/manual receipt |
| T24 | Replay cùng reversal event | Một business reversal; không duplicate inventory increase |
| T25 | EWM217 owner | Action tại đúng warehouse process; ERP target readback |
| T26 | GROUP217 A12+B8 GI chung | Cancellation unit/group impact được xác định |
| T27 | HU/task/transit restriction | Đọc exact message, không sửa status trực tiếp |
| T28 | Cloud WM zero completion | Chỉ áp đúng cancel/reject scenario và product |
| T29 | Posting period closed | Ghi blocker/authorized date plan, không tự mở kỳ |
| T30 | Price/valuation thay đổi | Nối original/reversal values, tách revaluation khác |
| T31 | POD217 đã giao, trả2 | Returns/claim process, không giả lập chưa từng giao12 |
| T32 | Chỉ price sai | Billing correction, không tự đảo logistics đúng |
| T33 | Credit memo đã có | Không nhân đôi customer credit khi cancellation/rebill |
| T34 | Report gross22 | Nhận diện reversal 12 để net GI 10 |
| T35 | Source join/batch/HU nhân dòng | Không SUM parent lặp theo detail rows |
| T36 | ASN/invoice outputs cũ | Đúng version/change/cancel và recipients |
| T37 | Warehouse/ERP khác cutoff | Phân biệt timing gap và failed posting |
| T38 | Partial success giữa runbook | Resume theo actual state, không chạy lại mọi action |
| T39 | Intercompany/STO branch | Dựng chain riêng, không áp main đơn giản |
| T40 | Automation release | Không tạo duplicate GI/invoice hoặc bỏ residual 2 |

### 16.1. Expected negative không phải message tự bịa

T05/T10/T27 cần đọc actual reaction của app/release. Không hardcode error text nếu chưa thu thập.

Một case không hỗ trợ có thể bị disable action, validation error hoặc restriction ở bước khác. Expected business invariant vẫn là không bypass dependency hoặc tạo partial reversal trái capability.

### 16.2. Quản lý clones

NOFI217, PAY217, EWM217 và POD217 không được cộng dồn stock vào main. Mỗi clone có starting state, actors và evidence riêng.

Tests chỉ đọc có thể dùng cùng checkpoint nếu không làm đổi state. Tests delete/cancel/clear/reverse/repost phải có fixture management và cleanup theo lab policy.

## 17. Bài tập tự làm

Giải trước khi đọc phần tự đối chiếu. Mỗi bài độc lập trừ khi nói nối tiếp main. Không dùng payment/return/tax assumptions ngoài đề.

### A. Hủy billing trước

Main ở Q3: GI 12, invoice 12 đã FI, stock 38. Cancellation billing12 và accounting offset đã hoàn tất.

Tính net GI, stock, inventory value, COGS, revenue và AR tại Q4. Giải thích vì sao stock chưa về50.

### B. Sau GI reversal

Tiếp main, reverse GI 12 thành công; D217A vẫn12, chưa đổi picking/delivery.

Tính net GI, stock, COGS, quantity chưa GI trong delivery và quantity chưa có delivery. Có được tạo thêm delivery 12 ngay không?

### C. Điều chỉnh còn10

Sau Q5, supported execution adjustment và delivery quantity 10 đã hoàn tất;2 quay lại source còn mở.

Tính bridge order 12, stock và net GI tại Q6. Nếu kho vẫn giữ HU content12, Q6 đã đạt chưa?

### D. Kết quả cuối main

GI 10 và billing10 posted FI, chưa payment. Tính:

1. Gross outbound GI postings và reversal quantity.
2. Net GI và stock.
3. Inventory value và net COGS.
4. Net billing quantity, revenue và AR.
5. Source residual.

### E. Chỉ đảo2?

Một delivery 12 đã GI, người dùng muốn quantity thực giao10 và đề nghị reverse GI 2 của riêng delivery đó trong main LE-SHP.

Nêu plan đúng với capability của bài. So sánh với manual receipt 2 và giải thích vì sao stock total khớp chưa đủ.

### F. Invoice chưa FI

Clone NOFI217: invoice 12 đã tạo, chưa FI; GI 12 đã post. Cancellation invoice thành công, chưa chạy GI reversal.

Có cần manual journal hủy revenue 1.440.000 không? Stock và GI đang là bao nhiêu? Cần kiểm evidence nào?

### G. Timeout sau reversal

Warehouse đã reverse12; ERP request timeout. Operator đề nghị post receipt 12 rồi retry queue.

Nêu ít nhất4 kiểm tra trước action. Nếu ERP reversal 12 thực tế đã post, receipt 12 thêm làm stock fixture thành bao nhiêu?

### H. Payment đã có

Invoice 12 đã paid/cleared. Business sửa shipment còn10. Người dùng nói “cứ hủy payment trước rồi làm main”.

Giải thích vì sao không được dùng mặc định đó. Những objects/decisions nào phải được FI owner làm rõ?

### I. Hàng đã tới khách

Clone POD217:12 đã giao đúng và khách nhận; sau đó trả2 lỗi, receipt 2 sẽ vào quality stock. Người vận hành muốn reverse12 rồi GI 10.

Nêu khác biệt với main và các quantity/status cần giữ trong returns process. Có được báo unrestricted stock tăng2 ngay từ return receipt không?

### J. Group reversal trong EWM

A12 và B8 được GI chung trong cancellation unit của fixture. Chỉ A cần sửa.

Có thể hứa reverseA riêng không? Cần xác nhận scope và plan cho B thế nào trước execution?

### K. Report22

Main cuối cùng có original GI 12, reversal 12, new GI 10. Report SUM outbound rows hiển thị22 và đề nghị correction thêm12.

Kết luận đúng là gì? Nêu keys/signs/references cần cho report thay vì thêm posting.

### L. Order completion

Main D217A 10 đã GI/billed, mọi active deliveries hiện có đều complete. Order vẫn12, residual 2 chưa có delivery.

Có được gọi order 100% delivered không? Nếu customer quyết định không nhận2, cần business action/evidence gì khác?

## 18. Tự đối chiếu

| Bài | Kết quả chính |
|---|---|
| A | GI 12, stock 38, inventory 3.040.000, COGS 960.000; revenue/AR 0. Billing cancellation chưa đảo goods movement. |
| B | Net GI 0, stock 50, COGS 0; delivery chưa GI 12, chưa có delivery 0. D217A vẫn giữ12 nên không tạo thêm12 trùng. |
| C |12=0+10+2; stock 50, GI 0. HU/task12 còn active chưa đồng nhất với10 nên Q6 chưa đạt. |
| D | Gross outbound 22, reversal 12, net GI 10, stock 40; inventory 3.200.000, COGS 800.000; net billed10, revenue/AR 1.200.000; residual 2. |
| E | Reverse entire12, sửa execution/delivery 10 rồi GI 10. Manual receipt 2 không thay supported delivery reversal/history/status. |
| F | Không tạo journal bù khi original FI không tồn tại. GI 12, stock 38; kiểm billing/cancellation transfer state và no journal effect theo scenario. |
| G | Tra original/reversal keys, target material/FI docs, queue/error/ack, delivery status/cutoff và retry tự động. Nếu đã reverse, receipt 12 thêm đẩy stock 50→62 sai. |
| H | Cash receipt thật không tự bị hủy vì invoice sai. Tra invoice/FI, clearing/payment, residuals; quyết định reset/reallocate/refund hoặc correction payment theo business facts. |
| I | Giữ original outbound 12 và return2 với receipt/category riêng; replacement/credit theo policy. Quality stock tăng không đồng nghĩa unrestricted tăng. |
| J | Không hứa action trái group unit. Xác định group20, physical/billing/warehouse impacts và cách giữ/repost B nếu process cần. |
| K | Net GI 10 đúng, stock 40; sửa report theo original/reversal references và signed event quantities, không reverse thêm12. |
| L | Không; source còn2. Muốn bỏ2 cần authorized order change/rejection/closure có history và completion readback; không suy từ delivery complete. |

### 18.1. Lời giải số học main

Quantity:

~~~text
Opening50.
Original GI 12:50−12=38.
Billing cancellation:stock vẫn38.
GI reversal 12:38+12=50.
Delivery correction12→10:stock vẫn50.
New GI 10:50−10=40.

Net GI 12−12+10=10.
Order 12=net GI 10+delivery chưa GI 0+chưa delivery 2.
~~~

Value:

~~~text
Opening inventory 50×80.000=4.000.000.
Original GI cost 12×80.000=960.000.
Reversal cost 960.000.
New GI cost 10×80.000=800.000.

Net COGS 960.000−960.000+800.000=800.000.
Closing inventory 4.000.000−800.000=3.200.000.

Original invoice 12×120.000=1.440.000.
Cancellation1.440.000.
New invoice 10×120.000=1.200.000.

Net revenue/AR 1.440.000−1.440.000+1.200.000=1.200.000.
~~~

Đây là bridge theo fixture sạch. Nó không thay actual journal readback khi có taxes, payment, currencies, valuation changes hoặc subsequent credits.

### 18.2. Câu trả lời chức năng cho bài B

“Goods issue đã được đảo nên chưa có outbound net nào. Delivery 12 vẫn tồn tại và giữ toàn demand 12; cần sửa execution/delivery trước, chưa có quantity để tạo trùng delivery mới.”

Câu này nêu cả movement lẫn assignment. Chỉ nói “order mở lại12” sẽ làm người đọc nhầm quantity chưa GI với quantity eligible tạo delivery.

### 18.3. Câu trả lời chức năng cho bài H

“Cần xác minh invoice, payment và clearing thực tế trước. Invoice bị hủy không làm khoản tiền khách đã chuyển biến mất; FI owner phải quyết định phân bổ lại, giữ dư hoặc hoàn tiền theo business agreement.”

Không dùng “reset clearing” như đồng nghĩa “trả lại tiền”. Cũng không giả định mọi invoice cleared phải bị hủy payment trước khi cancellation.

## 19. Phân tích report và triage

### 19.1. Grain phù hợp

Ledger cần có source order/item, delivery/item, original material document/item/year, reversal reference, event type/sign, UoM, posting date và active/history state.

Billing ledger dùng invoice/item, cancellation relationship, reference delivery/item và FI transfer/clearing context. Không join các ledgers one-to-many rồi SUM lặp parent quantities.

Nếu delivery có batches/HUs/serials/tasks, chọn measure tại grain tương ứng.12 EA với12 serials không thành144 EA chỉ vì parent quantity 12 lặp12 rows.

### 19.2. Gross, reversal và net

| Measure | Cuối main |
|---|---:|
| Gross outbound GI postings |22 EA |
| Reversal quantity của original GI |12 EA |
| Net GI |10 EA |
| Current active delivery quantity |10 EA |
| Source chưa có delivery |2 EA |
| Gross invoiced quantity |22 EA |
| Canceled invoice quantity |12 EA |
| Net billed quantity |10 EA |

Các measure gross phục vụ audit/activity có ý nghĩa riêng. Không đổi label gross thành net để làm đẹp dashboard, cũng không gọi22 là actual customer receipt.

### 19.3. Bảng triage

| Hiện tượng | Kiểm trước | Hướng xử lý |
|---|---|---|
| Reverse GI bị chặn | Billing, architecture, scope/status/log | Xử lý đúng prerequisite, không bypass |
| Cancellation có ID nhưng FI chưa0 | Accounting transfer và exact journals | Sửa transfer/reconciliation, giữ correction state |
| Reverse xong stock chưa tăng | Target movement, stock category/cutoff, valuation scope | Tra posting trước retry |
| GI status reset nhưng picked vẫn12 | Execution state thực tế | Supported unpick/repack/adjust |
| Source không mở12 sau reversal | Delivery 12 vẫn giữ demand | Phân biệt creation-open và GI-open |
| Source residual 0 sau giảm10 | Assignment, closure/rejection, update/queue | Readback source→target, không tạo bù ngoài source |
| ERP/EWM lệch sau reverse | Owner/message/target posting/cutoff | Reprocess đúng event sau xác minh |
| Stock 62 thay vì50 | Duplicate receipt/reversal, other movements | Xác định exact duplicate và correction đúng process |
| Revenue âm ngoài dự kiến | Credit/cancellation/rebill chain | Không bỏ subsequent credit khỏi scope |
| Invoice canceled nhưng cash còn | Payment/clearing facts | FI allocation/refund decision, không tự hủy cash |
| Report outbound 22 | Signed events/reversal refs | Sửa measure net10 |
| Order vẫn open2 | Agreement/source residual | Đúng main; không tự đóng |
| Carrier/POD vẫn completed | Physical execution và transport process | Correction transport/returns theo business facts |

### 19.4. Khi evidence mâu thuẫn

Không chọn screenshot thuận với expected rồi bỏ log còn lại. Ghi:

~~~text
Measure nào mâu thuẫn:
Object keys của mỗi source:
Timestamp/cutoff:
UoM/currency/status scope:
Last successful action:
Pending messages/jobs:
Chưa xác minh được:
Owner cần cung cấp evidence:
~~~

Một disparity chưa rõ cause là vấn đề cần điều tra, không là authorization cho manual posting.

## 20. Tiêu chí hoàn tất và bàn giao

### 20.1. Main GI 217 đạt khi

- Có full chain invoice 12→cancellation 12 và GI 12→reversal 12→new GI 10.
- Cancellation/FI effects được đọc lại, không chỉ created status.
- Delivery/execution10 nhất quán trước repost.
- Net GI 10, stock 40, inventory 3.200.000, COGS 800.000 theo fixture.
- Net billed10, revenue/AR 1.200.000, chưa payment trong main.
- Source residual 2 còn mở đúng policy.
- Không có duplicate/in-flight events gây repost ngoài kế hoạch.
- Outputs và automation được release ở state đã xác minh.
- Original history còn trace được và report không tính trùng.

Không đánh PASS chỉ vì closing stock 40. Manual receipt 2 cũng có thể cho tổng40 sau GI 12, nhưng không đáp ứng correction chain và delivery semantics của main.

### 20.2. Handoff cuối

~~~text
Business reason và physical outcome:
Correction scope và architecture:
Original/cancellation/reversal/new document IDs:
Expected/actual quantity và value bridge:
Source/delivery/warehouse/billing/FI states:
Dates/cutoff và pending events:
Outputs/customer/transport handling:
Remaining obligation2 hoặc authorized closure khác:
Tests đã chạy, blocked/not-run branches:
Owner và next action:
Evidence index:
~~~

Handoff phải cho người khác tái dựng được mỗi posting và quantity. Đừng dùng một dòng “VL09 done” làm bằng chứng toàn quy trình.

### 20.3. Năng lực cần giữ

Trước reversal, biết **đang đảo posting nào và dependencies nào đã phát sinh**. Sau reversal, biết **hàng, demand, delivery và money đang ở trạng thái nào**.

Chỉ khi hai phía này được đối chiếu mới chọn được sửa delivery, giao lại, hủy nhu cầu hoặc returns flow phù hợp. Một status reset là checkpoint của correction, chưa là toàn bộ business outcome.

## 21. Nguồn tham khảo

Áp dụng nguồn đúng product/deployment/release. Các cases, số tiền và expected checkpoints trong bài là fixture minh họa.

1. [Goods Issue Reversal — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/021cbf53d25ab64ce10000000a174cb4.html): khái niệm và phạm vi reversal của LE-SHP.
2. [Reverse Goods Issue — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/051cbf53d25ab64ce10000000a174cb4.html): selection, execution và log.
3. [Goods Issue — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/aff0b3f5f46c42a2b2c0fabfc233bab2/64f81a71edf5490ab522a829be075827.html?locale=en-US&version=LATEST): correction bằng reverse/change/repost.
4. [Canceling Billing Documents — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/2a70b6535fe6b74ce10000000a174cb4.html): cancellation billing và accounting transfer.
5. [FAQ in Billing Cancellation — SAP Help](https://help.sap.com/docs/SUPPORT_CONTENT/sd/3362914887.html): các nhánh cancellation/clearing cần đối chiếu.
6. [Resetting Clearing — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/ab80d1538cdf4608e10000000a174cb4.html?locale=en-US&q=reset+transaction+data&state=PRODUCTION&version=2608.500): reset clearing và xử lý clearing document.
7. [Reversal of Goods Issue — SAP Help, EWM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/dc252be566274d87b0d9c75f3171a794.html): entry point của outbound warehouse process.
8. [Outbound Delivery — SAP Help, EWM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/82391b566b1c4d9ea5d4c131e95ba1d8.html): cancellation unit khi GI nhiều deliveries chung.
9. [KBA 2576316 — SAP Support](https://userapps.support.sap.com/sap/support/knowledge/en/2576316): các nhóm restriction khi EWM GI reversal.
10. [KBA 3052822 — SAP Support](https://userapps.support.sap.com/sap/support/knowledge/en/3052822): nhánh Cloud WM reversal/rejection và zero completion.
11. [KBA 3251600 — SAP Support](https://userapps.support.sap.com/sap/support/knowledge/en/3251600): correction của advanced intercompany scopes.

KBA preview có thể chỉ cung cấp symptom/scope; nếu cần full resolution mà bị giới hạn truy cập, ghi giới hạn đó và yêu cầu owner tra qua kênh support được cấp. Không suy workaround từ tiêu đề rồi áp vào tenant khác.
