# Copy control giữa các loại chứng từ và tác động đến dữ liệu kế thừa

## 1. Mục tiêu: hiểu nguồn của dữ liệu ở chứng từ đích

Tạo sales order với reference tới quotation giúp giảm nhập lại, nhưng không có nghĩa mọi field được sao chép nguyên vẹn. Một phần dữ liệu có thể được giữ từ nguồn; phần khác được xác định lại theo master, ngày, quantity hoặc controls của chứng từ đích.

Một billing document dựa trên delivery có thể lấy lượng từ delivery nhưng lấy price elements từ sales order. Một đơn mới tham chiếu quotation có thể dùng item category khác. Hai invoices tách ra có thể do dữ liệu header đích không đồng nhất, dù người dùng đã chọn cùng một lần billing.

Người làm SAP Functional cần chứng minh:

- Cặp source–target nào đang được dùng.
- Requirement nào cho phép hoặc dừng việc tham chiếu.
- Field nào copy, field nào redetermine hoặc tính lại.
- Quantity/value được cập nhật vào document flow và source status ra sao.
- Pricing, partners, texts, dates và custom fields có giữ đúng ý nghĩa không.
- Actual target và các follow-on có đúng expected behavior đã được duyệt không.

Đầu ra là một ma trận dữ liệu kế thừa và bộ evidence nguồn–đích, kèm giải thích mọi chênh lệch. Không chỉ so hai màn hình rồi kết luận “copy sai”.

Bài tập trung SAP S/4HANA Sales. Các tên Z, quantities, dates, terms và prices là dữ liệu đào tạo độc lập. SAP CRM, Service, CPQ hoặc các sản phẩm khác có cơ chế riêng; không lấy cấu hình của chúng thay thế sales-document copy control khi chưa xác định sản phẩm và tuyến.

Sau bài học, người học có thể:

1. Phân biệt create with reference, nhập độc lập và sao chép một chứng từ để nhập liệu.
2. Đọc đúng chiều source–target và các cấp header/item/schedule phù hợp.
3. Phân biệt copying requirement, data transfer routine và switches.
4. Đối chiếu reference quantity, completion rule và document flow.
5. Kiểm pricing type và lượng billing mà không nhầm copy rate với copy value.
6. Kiểm partners/business data/texts và khả năng invoice split.
7. Thiết kế correction/retest có kiểm soát, không bỏ requirement để vượt quy trình.

## 2. Copy control nằm ở đâu trong dòng nghiệp vụ?

### 2.1. Các cặp không dùng chung một cấu hình

| Luồng minh họa | Cặp source–target cần xác định | Cấp cần khảo sát |
|---|---|---|
| Quotation → sales order | Sales document type nguồn và đích | Header, item và schedule nếu chức năng hỗ trợ |
| Sales order → delivery | Sales source và delivery type | Header/item theo cấu hình delivery |
| Sales order → billing | Sales source và billing type | Header/item; phù hợp order-related billing |
| Delivery → billing | Delivery type và billing type | Header/item; phù hợp delivery-related billing |
| Billing → sales document | Billing source và sales target, ví dụ request được hỗ trợ | Header/item và chức năng liên quan |
| Billing → billing | Billing source và billing target theo quy trình | Header/item; cancellation/correction có controls riêng |

Một entry quotation→order không tự cho phép order→returns hoặc delivery→invoice. Chiều ngược cũng không tự tồn tại.

Trong hệ thống có SAP GUI và chức năng phù hợp, các dự án có thể tham chiếu các transactions như VTAA, VTLA, VTFA, VTFL hoặc VTFF. Tên và khả năng cấu hình phải kiểm đúng edition/release; Public Cloud có configuration activities và released extensions tương ứng. Bài không yêu cầu mọi mã GUI đều có ở mọi tenant.

### 2.2. Khác biệt giữa tham chiếu và tạo độc lập

Khi create with reference, target có quan hệ nghiệp vụ với source, dùng controls và cập nhật trạng thái/quantities theo thiết kế. Nếu user nhập lại material/quantity nhưng chỉ gõ số quotation vào một text field, đó chưa phải reference đúng cấu trúc.

Tương tự, một thao tác “copy” tiện nhập liệu không được mặc định có cùng document flow, source consumption hoặc completion behavior như create with reference. Phải xem chức năng cụ thể, không suy từ chữ “copy” trên nút.

SAP mô tả copy control như một phần kiểm soát nhiều chức năng lúc tạo document tham chiếu predecessor, gồm data transfer, requirements và switches. [SAP — Configuring Copying Control for Sales Documents](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/configuring-copying-control-for-sales-documents_b0eacb8d-5f53-4619-aaca-65383f719acd)

### 2.3. Một target có thể có nhiều nguồn dữ liệu

```mermaid
flowchart LR
    Q["Quotation / preceding sales document"] --> O["Sales order"]
    M["Master data và defaults"] --> O
    D["Determination / target controls"] --> O
    O --> L["Delivery"]
    L --> B["Billing: quantity/source logistics"]
    O --> B
    P["Pricing date, records và pricing type"] --> B
    B --> F["FI posting sau billing<br/>khi accounting-relevant và đủ điều kiện"]
```

Các mũi tên là đường truy vết. Không có nghĩa master hiện tại luôn ghi đè source hoặc mọi source field đều được giữ. Cần thiết kế và kiểm chứng từng nhóm field.

## 3. Ba thành phần của copy control

### 3.1. Copying requirement: có được tham chiếu không?

Requirement kiểm các điều kiện trước khi transfer ở cấp tương ứng. Ví dụ có thể xét:
- Source/target sold-to hoặc tổ chức có phù hợp không.
- Source còn hiệu lực không.
- Item đã rejected hoặc fully referenced chưa.
- Có quantity/value còn mở không.
- Incompletion, block, billing/pricing status có cho phép không.

Kết quả có thể là được tiếp tục, warning, error hoặc dừng theo logic. Một requirement number không tự giải thích mọi rule; cần đọc documentation/logic và test đúng context.

Không bỏ requirement chỉ để target được tạo. Nếu requirement đang giữ một quotation hết hạn hoặc item rejected, đó có thể là kiểm soát đúng.

### 3.2. Data transfer routine: dữ liệu được chuyển thế nào?

Routine có thể điều khiển việc đưa dữ liệu từ source sang target hoặc chọn nguồn khác theo thiết kế. Cần tách:
- General header/item data.
- Business data.
- Partner data.
- Pricing/quantity-related information.
- Custom fields và dữ liệu đặc thù được hỗ trợ.

Requirement không đạt thì transfer ở cấp đó có thể không được thực hiện. Field target khác source có thể do routine, target determination, master/default, manual change hoặc extension; không quy mọi khác biệt cho một routine.

### 3.3. Switches: cách xử lý cụ thể

Các controls có thể gồm copy item number, copy schedules, document-flow update, quantity effect hoặc pricing type theo scenario.

Một checkbox bật không làm mọi field copy. “Copy item number” không tự tạo predecessor reference. “Update document flow” không thay completion rule. “Copy schedules” không tự đảm bảo confirmations của source là cam kết hợp lệ cho target mới.

### 3.4. Requirement và transfer ở từng cấp

```text
Xác định cặp source–target
→ Requirement header
→ Transfer header theo control được hỗ trợ
→ Với từng source item: requirement item
→ Transfer / category handling / quantity / pricing của item
→ Schedule handling khi thuộc scenario
→ Target checks, determination, save và cập nhật flow/status
```

Đây là mô hình suy luận, không phải cam kết thứ tự gọi mọi routine/API trong mọi release. Khi debug/trace, dùng documentation đúng ứng dụng.

SAP có tài liệu riêng về copying requirements trong billing, gồm kiểm status/block/completeness và khả năng lựa chọn nguồn business data như payment terms. [SAP — Copying Requirements](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/eb6fb6535fe6b74ce10000000a174cb4.html?locale=en-US)

## 4. Thiết kế ma trận dữ liệu kế thừa

### 4.1. Ghi expected behavior trước khi cấu hình

| Nhóm field | Các lựa chọn cần xác nhận | Evidence mong đợi |
|---|---|---|
| Identity và references | Copy predecessor ID/item, target numbering riêng | Structured reference và document flow |
| Sales area/customer | Phải giống hay được phép khác theo luồng? | Requirement và actual partner/org |
| Item category | Propose từ copy control hay target determination? | Source/target category và assignment |
| Schedule | Copy thông tin nào, target xác định lại gì? | Dates/quantities/categories/check results |
| Payment/Incoterms | Giữ thỏa thuận source hay xác định lại theo policy? | Source, current master, target và routine |
| Pricing | Copy components, update scales hay pricing mới? | Pricing type, rates/values/origin |
| Text | Duplicate content, reference text hay determination mới? | Text object/ID/language và behavior |
| Custom fields | Được hỗ trợ ở context nào và transfer ra sao? | Field usage, implementation/version và target |
| Blocks/status | Copy/default/check lại theo quy trình? | Actual statuses và conditions to proceed |
| Output/FI reference | Trường in và trường liên kết accounting lấy từ đâu? | Output/source fields và journal link nếu có |

Không yêu cầu “copy tất cả” khi chưa xác định dữ liệu nào cần được xác nhận lại. Ví dụ ATP của một order mới cần kiểm supply/date context; payment terms của một thỏa thuận đã duyệt có thể phải được giữ. Hai nhu cầu không mâu thuẫn nếu ma trận nêu rõ.

### 4.2. Cùng tên field có thể ở cấp khác

Terms có thể nằm ở header và item source nhưng chỉ có một giá trị header ở billing. Dữ liệu khác nhau ở các items có thể dẫn tới split; không ép thành một giá trị tùy ý.

Source item10 và target item20 vẫn có thể đúng nếu target numbering không giữ source item number nhưng structured reference đúng. Không match chỉ theo số dòng hiển thị.

### 4.3. Business data và master data hiện tại

Một field có thể có:
- Giá trị master lúc source tạo.
- Giá trị được sửa và phê duyệt trên source.
- Master đã thay trước lúc target tạo.
- Target-specific override/determination.

Khi target khác source, cần biết policy chọn nguồn nào. Không tự khẳng định current master luôn thắng hoặc source luôn thắng.

### 4.4. Tác động thay đổi sau khi target đã tồn tại

Create with reference không mặc định là đồng bộ trực tiếp mọi field. Thay payment terms, quantity hoặc text ở source sau đó chưa chứng minh target hiện có đã đổi.

Một số chức năng có reference behavior riêng, đặc biệt texts. Cần kiểm setting và actual target. Không dùng một khẳng định “mọi dữ liệu là snapshot” cho toàn bộ cấu trúc.

Giữ timestamps/source version/target creation và change history để phân biệt transfer ban đầu với thay đổi về sau.


## 5. Item category, schedule line và dữ liệu được xác định lại

### 5.1. Source category không mặc định là target category

Quotation item và standard-order item có thể khác category vì vai trò nghiệp vụ khác. Copy control có thể đề xuất category đích khi chức năng hỗ trợ; nếu không có hoặc không hợp lệ, target determination có thể được dùng theo cấu hình.

Cần kiểm:
- Source item category.
- Proposed target category trong cặp copy control.
- Các assignments/defaults/alternatives của target.
- Item category group, usage và higher-level category liên quan.
- Manual change hoặc flexible determination/extension nếu có.

Không copy một category quotation sang order chỉ vì muốn giữ cùng mã. Item đích cần đúng pricing, billing, schedule và logistics behavior.

SAP Learning mô tả việc target item/schedule category cần phù hợp assignments và có thể được xác định từ assignment khi target proposal không được dùng. [SAP — Configuring Copying Control for Sales Documents](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/configuring-copying-control-for-sales-documents_b0eacb8d-5f53-4619-aaca-65383f719acd)

### 5.2. Schedule line copy khác ATP commitment

Một quotation có requested date và quantities không chứng minh order mới có cùng confirmed supply. Kiểm target plant, MRP/ATP context, schedule category, dates, blocks và actual confirmation.

Nếu policy yêu cầu copy requested information rồi kiểm availability lại, target confirmed date khác nguồn có thể đúng. Nếu target giữ source date nhưng không có confirmed quantity, đừng báo đã đáp ứng cam kết.

Không cộng source requested quantity với target confirmed quantity như hai lần bán. Chúng là hai góc nhìn của cùng phần nghiệp vụ đang được tham chiếu.

### 5.3. Higher-level item và cấu trúc BOM/free goods

Copy một item cha có thể kéo theo items con hoặc cần giữ quan hệ cha–con theo thiết kế. Kiểm:
- Source hierarchy và target hierarchy.
- Item numbering khi không giữ số.
- Material, item category và pricing level.
- Quantity factors và unit.
- Rejected/selected items và complete-reference requirements nếu có.

Một target có đủ số items chưa chắc có đúng cấu trúc. Nếu item con mất parent link, pricing/logistics có thể thay đổi dù total tạm giống.

## 6. Quantity, document flow và completion rule

### 6.1. Có nhiều loại “lượng còn lại”

| Lượng | Câu hỏi |
|---|---|
| Source chưa được tham chiếu | Quotation/contract còn phần nào chưa gọi sang target? |
| Order chưa giao | Phần order nào chưa có delivery/fulfillment? |
| Delivered chưa bill | Phần nguồn delivery nào chưa được billing theo quy trình? |
| Billed/credited quantity | Quantity/value nào đã được billing/correction? |
| Confirmed quantity | Có thể đáp ứng vào ngày nào, khác actual delivery |
| Open quantity trong report | Report đang dùng định nghĩa nào, net reversals và cutoff ra sao? |

Không dùng một cột “open” cho tất cả. Quote open40 EA và order undelivered20 EA có thể cùng tồn tại nhưng thuộc hai cấp khác nhau.

### 6.2. Document flow là bằng chứng quan hệ

Flow cần cho biết source/target document và item, loại relation, referenced quantity/value và các statuses phù hợp. Một text “quote number” không thay được quan hệ này.

Document-flow update ở copy control item là một phần cần kiểm khi theo dõi quantity/value được reference. Completion rule của source item category quyết định cách source item trở thành completed theo quy trình.

SAP minh họa rule có thể complete sau lần reference đầu, hoặc chờ toàn quantity được reference; với quotation quantity-based, partial reference vẫn để phần còn lại tiếp tục được gọi. [SAP — Analyzing Copying Control for Sales Documents](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/analyzing-the-copying-control-for-sales-documents_c9bc5197-f6df-4793-b0a8-000fcbb1684b)

### 6.3. Completion không có nghĩa mọi quantity đã giao

Một inquiry có rule “complete sau lần đầu reference” có thể completed khi chỉ một phần được quote. Đó là trạng thái theo rule, không phải xác nhận mọi quantity đã được bán hoặc giao.

Ngược lại, quotation100 đã được order đủ100 có thể completed for reference trong khi orders chưa delivery. Phải đọc status theo object và mục đích.

Không dùng overall Completed của source để báo đã thu tiền. Những statuses khác như rejection cũng có thể ảnh hưởng completion theo quy trình.

### 6.4. Positive/negative quantity effect không phải quantity vật lý âm tùy ý

Một control về ảnh hưởng quantity/value của reference có thể tăng, giảm hoặc không tác động consumption của source tùy luồng. Điều này khác dấu quantity raw trong return hoặc credit.

Không thay dấu để làm source “mở lại” khi không có correction hợp lệ. Khi cancellation/return ảnh hưởng referenced amount, kiểm actual flow và status updates của đúng scenario.

### 6.5. Kiểm partial, full và over-reference

Test ít nhất:
1. Lần đầu reference một phần.
2. Reference phần còn lại.
3. Cố reference khi hết open quantity theo requirement.
4. Source đã rejected.
5. Source hết validity.
6. Target bị cancel/change và source update theo chức năng.

Không tự giả định mọi route đều cho over-reference hoặc luôn cấm. Requirement, tolerances và source status cần được xác minh đúng thiết kế.

## 7. Pricing type: giữ gì và xác định lại gì?

### 7.1. Copy conditions khác giữ nguyên extended value

Một condition rate200.000 VND/EA có thể được giữ, nhưng billing40 EA phải tính value theo quantity40 nếu đó là billing basis. Không mang cả order value60 EA sang một invoice chỉ40 EA.

Pricing type D và E có mô tả khác nhau: D copy pricing elements unchanged; E giữ cả pricing elements và values theo ngữ cảnh được SAP mô tả. Không xem hai lựa chọn là tương đương cho partial billing.

Các types phổ biến còn có A cập nhật scales, B pricing mới, C giữ manual elements và xác định lại phần còn lại. Phải đọc đúng source/target context và item-level setting. [SAP — Pricing and Pricing Types in Billing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e86fb6535fe6b74ce10000000a174cb4.html?advAll=Returns+and+CBAR+Process+)

### 7.2. Phạm vi diễn giải các types

| Type theo tài liệu | Hướng hành vi chính | Điều cần kiểm |
|---|---|---|
| A | Copy elements, cập nhật theo scale | Lượng billing và scales được dùng |
| B | Pricing lại | Records/date/context mới; manual elements có được giữ không |
| C | Copy manual elements, xác định lại phần còn lại | Manual origin và base/value hiện tại |
| D | Copy pricing elements unchanged | Quantity/value basis, không hiểu là giữ mọi extended total |
| E | Copy elements và values unchanged | Chỉ dùng đúng purpose/scenario, không chọn để partial billing tùy tiện |
| G/H và types khác | Có redetermine một số nhóm theo thiết kế | Đọc chi tiết type, không chỉ nhãn ngắn |

Bảng dùng để nhận diện, không phải hướng dẫn đổi type production. Tax, freight, cost, intercompany hoặc cash-discount conditions có thể có hành vi riêng theo type/condition classification.

### 7.3. Manual condition cần giữ origin

Một discount được nhập tay trên quotation không tự là manual ở target theo mọi route. Cần xem origin, procedure controls và actual result khi copy/reprice.

Nếu business muốn giữ một thỏa thuận riêng, specification phải nói rõ:
- Giữ rate hay fixed value.
- Base theo quantity nào.
- Có được cộng với automatic discount mới không.
- Ai phê duyệt khi pricing date thay.
- Có exclusion hoặc limits không.

Không chọn C chỉ vì muốn “giá càng thấp càng tốt”; có thể double discount nếu automatic và manual cùng mục đích mà policy không cho cộng.

### 7.4. Nguồn quantity và nguồn giá trong billing có thể khác

Trong delivery-related billing, SAP mô tả quantities lấy từ delivery còn prices từ sales order, đồng thời có thể redetermine theo pricing types. [SAP — Data Flow in Billing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/e6a740f26c994f63a89b514683e060a0/e26fb6535fe6b74ce10000000a174cb4.html)

Vì vậy, chỉ so billing với delivery condition screen có thể thiếu nguồn giá. Cần theo cả order và delivery references.

Pricing exchange rate cũng có control riêng trong một số copy scenarios; không đồng nhất với mọi tỷ giá FI. Khi có nhiều currency, cần field/date/rate type và actual accounting evidence. Bộ chính không dùng FX để tránh suy một chính sách tỷ giá không được cung cấp.

## 8. Tình huống chính: quotation100 → order60 → delivery40 → billing40

### 8.1. Dữ kiện và controls giả lập

Mọi ID là nhãn đào tạo. Không tax, freight, FX, header allocation hoặc rounding.

| Thuộc tính | Dữ kiện |
|---|---|
| System/company/sales area | S4-TRAIN/CL10/S100-D10-00 |
| Customer/ship-to/payer | C100/S1001/P100 |
| Material | MAT-A, UoM EA |
| Quotation | Q-01, type ZQT, item10 category ZQTI |
| Quotation validity | 01/06–30/06/2026 |
| Quotation quantity | 100 EA |
| Base price | 200.000 VND/EA |
| Manual discount | 10.000 VND/EA, giảm giá trị; không phải fixed amount toàn item |
| Quoted net rate | 190.000 VND/EA |
| Payment terms trên quote | PT30 đã được duyệt |
| Incoterms/location | Bộ giá trị I-OLD/L-OLD đã xác nhận trong hồ sơ đào tạo |
| Order tạo | 20/06, type ZOR, target item category ZSTD |
| Quote→order policy | Cho partial reference; giữ price components/rates đã duyệt; update flow; quantity-based completion |
| Schedule policy | Chuyển requested context phù hợp, target check/confirmation theo supply thực |
| Order→delivery | ZOR→ZLF, quantities theo phần due/open được chọn |
| Delivery→billing | ZLF→ZIV, dùng quantity đã PGI chưa bill, giữ rate/components theo policy D trong ca |
| Controls khác | Copy requirements, incompletion, blocks, authorization đều đạt, trừ biến thể nói khác |

Các codes PT30 và I-OLD/L-OLD chỉ là dữ kiện so sánh. Bài không diễn giải chúng thành bộ luật hay cấu hình chuẩn.

### 8.2. Tạo order60 EA từ quote100

Order O-01 chọn60 EA của Q-01/item10, không thay customer/sales area và tạo trong validity.

```text
Quotation gross = 100 ×200.000 =20.000.000
Quotation manual discount =100 ×10.000 =1.000.000
Quotation net =19.000.000 VND

Order quantity =60 EA
Order gross =60 ×200.000 =12.000.000
Order discount =60 ×10.000 =600.000
Order net =11.400.000 VND
```

Quotation flow theo policy quantity-based:
- Referenced60 EA.
- Chưa reference40 EA.
- Source item chưa complete for full reference.
- Order60 EA chưa tự là đã delivery.

Không lấy quotation net19 triệu copy nguyên sang order60. Giữ rate/components không đồng nghĩa giữ extended value của100 EA.

### 8.3. Business data trước và sau khi master đổi

Giả định ngày18/06 customer master được đổi thành PT45 và bộ delivery terms I-NEW/L-NEW cho các giao dịch mới. Policy của Q-01→O-01 là giữ thỏa thuận đã duyệt của quote: PT30 và I-OLD/L-OLD.

| Nguồn | Payment terms | Delivery terms/location |
|---|---|---|
| Quote được duyệt | PT30 | I-OLD/L-OLD |
| Master hiện tại lúc order tạo | PT45 | I-NEW/L-NEW |
| Order expected theo policy ca | PT30 | I-OLD/L-OLD |

Nếu actual order có PT45, chưa đủ kết luận master sai. Cần kiểm routine/source-selection/defaulting/manual changes so với policy. Nếu business đã duyệt thay PT45 cho riêng order, expected cũng cần phiên bản/approval mới.

### 8.4. Target item number có thể khác mà reference vẫn đúng

Ca chính chọn giữ source item number, nên O-01/item10 reference Q-01/item10. Biến thể có target item20 vẫn có thể hợp lệ nếu numbering policy khác và structured reference đúng.

Kiểm identity:
- Source document/item.
- Target document/item.
- Material/quantity/UoM.
- Category/hierarchy.
- Relation trong flow.

Không dùng số10 giống nhau làm bằng chứng duy nhất của lineage.

### 8.5. Delivery40 EA

Ngày05/07, D-01 giao40 EA của O-01, đã PGI hợp lệ theo dữ kiện.

Các số cùng tồn tại:
- Quote còn40 EA chưa order.
- Order O-01 còn20 EA chưa delivery.
- Delivery D-01 có40 EA đã PGI.
- Billing chưa tạo nên40 EA delivery còn chưa bill.

Quote40 và order20 là hai tập ở các cấp khác nhau. Nếu cần báo “cơ hội chưa gọi” và “backlog đã đặt”, trình bày riêng. Không cộng chúng như cùng một loại open quantity hoặc suy cả60 EA đều đã được khách đặt.

### 8.6. Billing40 EA giữ conditions của order

Ngày06/07 tạo billing B-01 cho40 EA đã PGI; policy D trong ca giữ base200.000 và manual discount10.000/EA.

```text
Billing gross =40 ×200.000 =8.000.000
Billing discount =40 ×10.000 =400.000
Billing net =7.600.000 VND
```

Order net11,4 triệu khác billing7,6 triệu do quantity60 khác40. Đây là kết quả hợp lệ theo ca, không phải mất giá trị1/3.

Sau B-01:
- Delivery40 đã bill đủ trong phạm vi ca.
- O-01 vẫn20 EA chưa delivery, net tương đương3,8 triệu nếu rate giữ.
- Q-01 vẫn40 EA chưa reference sang order.
- Quotation chưa full-reference complete theo policy.
- Billing7,6 triệu chưa tự chứng minh FI posted hoặc khách đã trả.

### 8.7. Kiểm conservation theo cấp

| Cấp | Phép đối chiếu đúng |
|---|---|
| Quote Q-01 | 100 =60 đã reference +40 chưa reference |
| Order O-01 | 60 =40 đã delivery +20 chưa delivery |
| Delivery D-01 | 40 =40 đã bill +0 chưa bill, theo dữ kiện |
| Order value giữ net rate | 11,4 triệu =7,6 triệu cho40 +3,8 triệu cho20 |
| Quote value | 19 triệu là scope100 EA, không cộng với order/billing như doanh thu mới |

Không cộng19+11,4+7,6 triệu để báo tổng sales. Chúng là các giai đoạn của một phần dòng nghiệp vụ, không phải ba nghĩa vụ độc lập.

### 8.8. Reference phần40 EA còn lại

Nếu một order O-02 hợp lệ lấy40 EA còn của Q-01 trước khi hết validity hoặc theo ngoại lệ được phép, referenced total thành100 và source complete theo quantity rule ca.

O-02 value =40 ×190.000 =7,6 triệu nếu cùng policy/rate. Q-01 complete for reference chưa chứng minh O-01/O-02 đã giao hết.

Nếu O-02 tạo sau validity, phải kiểm requirement và approval theo quy trình; không tự backdate để tạo được.


## 9. Các biến thể về dữ liệu kế thừa

Mỗi biến thể độc lập, không tự thay policy của ca chính. Muốn áp dụng thực tế cần approval và cấu hình đúng scope.

### 9.1. Billing pricing mới theo B

Giả định tại ngày billing 06/07: base price mới 210.000 VND/EA, automatic discount 5% trên gross, không freight/tax. Pricing mới theo B trong biến thể không giữ manual discount 10.000/EA của order.

```text
Gross mới = 40 × 210.000 = 8.400.000
Automatic discount 5% = 420.000
Net = 7.980.000 VND
```

Net cao hơn ca D là 380.000. Khác biệt có thể đúng policy B được duyệt. Cần actual pricing type/date, records, manual origins và condition status để giải thích; tổng tiền không tự cho biết nguồn chênh.

### 9.2. Giữ manual và xác định lại automatic theo C

Giữ automatic data ở biến thể B, nhưng policy C giữ manual unit discount 10.000/EA. Giả định procedure cho phép cộng hai discounts theo đúng bases:

```text
Gross = 8.400.000
Automatic discount 5% trên gross = 420.000
Manual discount = 40 × 10.000 = 400.000
Net = 8.400.000 − 420.000 − 400.000 = 7.580.000
```

Net thấp hơn ca D 20.000. Đây là số học của policy đã nêu, chưa chứng minh business muốn cộng hai discounts. Nếu chúng cùng mục đích và chỉ được chọn một, cần exclusion hoặc thiết kế khác.

Không chọn C để giữ mọi giá thấp. Cần đặc tả rate/value manual và cách tính cùng conditions mới.

### 9.3. So sánh cùng 40 EA

| Policy giả định | Nguồn base/discount | Net VND |
|---|---|---:|
| Ca chính giữ components/rates D | 200.000 − 10.000 mỗi EA | 7.600.000 |
| B pricing mới | 210.000 và automatic 5%, không giữ manual | 7.980.000 |
| C theo biến thể | 210.000, automatic 5% và manual 10.000/EA | 7.580.000 |

Không cộng các hàng thành tổng billing. Đây là ba phương án độc lập cho cùng quantity.

Nếu billing 40 EA nhưng net giữ nguyên 11,4 triệu của order 60 EA, kiểm fixed values, billing quantity/base, pricing type và routines. Không gọi đó là “giữ giá” đúng chỉ vì source value được copy nguyên.

### 9.4. Scale và partial billing

Order được giá bậc theo 120 EA có thể bill một phần 60 EA. Policy có thể giữ rate theo thỏa thuận, cập nhật scale theo quantity billing với dữ liệu nguồn, hoặc tìm records/scales mới tại billing.

Các cách có thể cho net khác nhau mà không có lỗi số học. Test các quantity ở biên scale và đọc pricing type. Không dùng order quantity thay billing quantity chỉ để giữ bậc giá khi chưa có policy.

### 9.5. Text copy và text reference

Ca text độc lập: quote text có nội dung v1; policy yêu cầu duplicate thành snapshot tại order. Sau khi order tạo, source text đổi v2. Expected target vẫn v1, trừ change hợp lệ riêng ở target.

Nếu chức năng được cấu hình reference text, behavior có thể khác. Không khẳng định mọi text tự cập nhật hoặc mọi text đều bất biến.

Kiểm text object, ID, language, access/source và reference/duplicate semantics đúng release. SAP mô tả texts có thể lấy từ predecessor hoặc master qua text determination/accesses; đây là một lớp riêng cần kiểm cùng copy control. [SAP — Copying Sales Texts](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/548bc95360267214e10000000a174cb4.html)

Text không có trên PDF có thể do output/form/language. Kiểm dữ liệu target trước rồi output sau.

### 9.6. Partners và địa chỉ

Sold-to, ship-to, bill-to và payer có vai trò khác nhau. Requirement “same customer” không tự giải thích mọi partner ở item/header.

Kiểm source role/ID, target partner determination, địa chỉ, item-specific partners, master changes và policy copy/redetermine. Output recipient cũng cần đúng.

Không đổi payer để gộp invoices nếu nghĩa vụ khác. Không match bằng tên khách hàng thay ID và context.

### 9.7. Payment terms và invoice split

Ca độc lập có hai phần đủ billing: phần A net 7,6 triệu PT30 và phần B net 3,8 triệu PT45. Terms phải giữ đúng ở billing header theo thiết kế.

Split do header terms khác có thể hợp lệ. Tổng 11,4 triệu vẫn giữ, nhưng số invoices có thể nhiều hơn người dùng mong muốn. Không sửa PT45 thành PT30 để gộp nếu thỏa thuận khác.

Dùng actual split analysis để so differing header fields/partners, không đoán chỉ một nguyên nhân. [SAP — Performing a Split Analysis](https://help.sap.com/docs/SAP_S4HANA_ONPREMISE/7b24a64d9d0941bda1afa753263d9e39/f41dc55398dd1f4be10000000a174cb4.html)

### 9.8. Custom field không tự truyền

Source có custom field chưa bảo đảm target nhận. Kiểm field usage/business context, supported transfer logic, routine registration/assignment, target field và default/override behavior.

Public Cloud có released BAdIs và registration cho các process options được hỗ trợ. Không dùng routine number tùy ý hoặc code của sản phẩm khác. [SAP — Custom Logic for Data Transfer and Copying Requirements](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/d309fa912946447ab9bca5a813c9515c.html?locale=en-US)

Tìm layer đầu tiên mất giá trị trước khi thêm logic ghi đè toàn header.

### 9.9. Source hết hạn hoặc rejected

Source đủ material/price vẫn có thể không được reference vì validity, rejection hoặc requirement khác.

Không xóa rejection, đổi customer hay backdate để tạo target khi chưa có quyết định nghiệp vụ. Ngoại lệ phải supported, được duyệt và lưu căn cứ.

### 9.10. Target quantity đổi sau copy

Nếu order 60 đổi thành 70 EA, kiểm quyền/thỏa thuận, source open quantity, referenced status, pricing scales/fixed values, schedule/ATP và follow-on đã có.

Đọc lại source/flow sau save; không chỉ sửa target rồi mặc định consumption đã đúng.

### 9.11. Cancellation và correction

Billing cancellation, credit request và returns có đường xử lý riêng. Không nhập một order mới với amount âm để thay mọi nghiệp vụ correction.

Sau cancellation, kiểm actual source billing status/due quantity. Không mặc định nó khôi phục quotation open quantity hoặc mọi layer upstream. Không sửa quantity-effect sign chỉ để báo cáo hiện tại cân.

## 10. Thiết lập copy control theo chức năng

### 10.1. Specification cần có

Mỗi cặp cần xác định source/target types và chiều; item categories/hierarchy; các cấp được hỗ trợ; requirements và pass/fail cases; fields và nguồn ưu tiên; quantity basis/effect; pricing type/date/manual policy; flow/completion; partner/text/custom fields; blocks; split expectations; owner và test evidence.

Không chọn routine number trước rồi mới hỏi nghiệp vụ muốn gì. Một routine đã dùng ở dự án khác chưa chứng minh phù hợp.

### 10.2. Đúng cặp, đúng cấp

Sales-to-sales header entry không bảo đảm mọi source item copy được; item/schedule controls còn cần cho đúng category.

Service order-related không cần bị ép đi qua delivery-to-billing. Goods delivery-related không nên được đổi sang direct order billing để vượt source chưa giao.

### 10.3. Requirements và tests

Test âm gồm sai customer/tổ chức, source hết hạn, rejected, hết open quantity, incomplete hoặc blocked theo rule, và route/category không được hỗ trợ.

Test dương dùng cùng context sau khi điều kiện hợp lệ. Configuration luôn chặn mọi giao dịch không phải kết quả tốt.

### 10.4. Routine và extension

Xác minh routine type/level, enhancement/filter, active/published status, registration, assignment và transport/configuration version.

Dùng capability được hỗ trợ trong quyền được giao. Nếu thiếu chức năng, lập gap và phương án reviewable. Không sửa database hoặc biến text field thành structured reference giả.

### 10.5. Phụ thuộc cần đánh giá

Một entry dùng chung có thể ảnh hưởng nhiều customers, sales areas, item categories, partial quantities, manual agreements, returns/cancellations, output, integrations, splits và FI references.

Đổi data transfer để sửa payment terms có thể đổi split behavior. Đổi pricing type có thể làm mất manual discount. Retest phải chạm các phụ thuộc thực, không chỉ một document đẹp.

### 10.6. Ranh giới thực hành

Bài không tự yêu cầu delivery, PGI, billing hoặc FI posting thật ở production. Chỉ thực hiện theo task/quyền đã có. Nếu chỉ được xem, vẫn chuẩn bị được ma trận expected–observed và specification cho owner.

Ghi rõ bước chỉ kiểm readiness và bước đã có actual document.

## 11. Quy trình kiểm chứng nguồn–đích

### Bước 1 — Khóa phạm vi

Ghi system/client/release, IDs/types, sales area, partners, categories, dates, currency/UoM và config version. Không lấy master hiện tại làm bản duy nhất khi source/target được tạo ở hai thời điểm.

### Bước 2 — Tái lập nguồn chuẩn

Lưu quantity/rates/conditions, terms, partners, texts và status tại lúc copy, cùng manual changes đã được duyệt. PDF có thể rút gọn; cần dữ liệu đúng version và bằng chứng thương mại.

### Bước 3 — Xác định actual route

Kiểm chức năng create with reference, cặp type/cấp, requirements và items/quantities đã chọn. Reference trong text không đủ. Document nhập độc lập chưa chứng minh copy control đã được dùng.

### Bước 4 — Đọc target sau save

Ghi IDs, categories, quantities/dates, pricing và business data. Kiểm overrides/extensions sau transfer. So với ma trận đã nói rõ field nào giữ, field nào xác định lại.

### Bước 5 — Kiểm flow và source status

Đọc referenced/open quantities và target reference keys; so completion rule. Tránh đếm cùng source quantity nhiều lần vì có nhiều follow-ons.

### Bước 6 — Kiểm từng follow-on

Theo order→delivery→billing→FI hoặc luồng phù hợp. Quantity và price source của billing có thể khác. Delivery ID chưa là PGI; billing ID chưa là journal entry.

### Bước 7 — Ghi exception

Giữ expected, observed, delta, layer đầu tiên khác, độ chắc nguyên nhân, evidence và owner. Không sửa nguồn đúng để bù default đích sai.

### Bước 8 — Correction và retest

Sửa đúng layer đã duyệt, đánh giá follow-ons, giữ history. Retest ca lỗi, ca partial/fallback, manual price và split context liên quan.

### Bước 9 — Bàn giao giới hạn

Báo riêng creation, data inheritance, quantity/flow, pricing và downstream. Chưa xem PGI/FI thì ghi rõ; không báo toàn bộ end-to-end đã hoàn tất.


## 12. Hồ sơ dữ liệu kế thừa và chẩn đoán

### 12.1. Data dictionary tối thiểu

| Nhóm | Trường cần giữ |
|---|---|
| Phạm vi | System/client/release; edition; config/routine version; timestamp |
| Source | Document/type/category; item/category; schedule/category; version/date |
| Target | Document/type; item/category; schedule; creation/change time |
| Lineage | Structured predecessor references; document flow; selected items và quantity |
| Requirement | Cấp; rule/routine; inputs; result; warning/error/log |
| Field source | Source value; master value lúc tạo; expected source priority; target actual |
| Pricing | Pricing type/date; condition origin; rate/base/value; unit/currency/scale/status |
| Quantity | Requested/referenced/open/delivered/billed; UoM; conversion; reversal handling |
| Business data | Payment terms; delivery terms/location; partners và addresses theo role |
| Text/custom | Object/ID/language; duplicate/reference policy; custom usage/logic |
| Status | Completion/reference; delivery/PGI/billing/FI; incompletion/block/approval |
| Split | Source parts; target headers; differing fields; split analysis |
| Điều phối | Result; root-cause confidence; owner; action; due date; evidence/retest |

Giữ raw và normalized values khi chúng có sign/unit semantics khác. Không lưu mỗi tổng cuối rồi mất bases và nguồn field.

### 12.2. Mẫu đối chiếu payment terms

| Trường | Ví dụ |
|---|---|
| Case ID | Q01-O01-PAYTERM |
| Requirement thương mại | O-01 giữ PT30 của quote được duyệt |
| Source | Q-01 PT30 |
| Master khi target tạo | PT45 |
| Actual target | PT45 |
| Kết luận | Khác expected; chưa xác định routine hay manual/default override |
| Evidence | Source version, master change, route/routine và target history |
| Owner | SD functional phối hợp business/master owner |
| Action | Tìm layer đầu tiên chọn PT45; xác nhận approval trước correction |
| Retest | Target giữ nguồn đúng theo policy; ca độc lập dùng master vẫn đúng |
| Điều không làm | Đổi master mọi khách về PT30 để sửa một order |

Nếu business đã duyệt PT45 cho riêng target, phải cập nhật expected và approval trace. Không gắn “defect” chỉ vì source và target khác nhau.

### 12.3. Mẫu đối chiếu quantity

| Trường | Ví dụ |
|---|---|
| Case | Q-01/item10 → O-01/item10 |
| Source quantity | 100 EA |
| Quantity được chọn | 60 EA |
| Expected referenced/open | 60/40 EA |
| Actual target | 60 EA |
| Flow issue giả định | Source vẫn cho thấy reference 0, open100 |
| Vùng điều tra | Structured relation, flow update, quantity effect, completion và status update |
| Retest | Đúng 60/40 sau lưu; reference tiếp40 được xử lý theo policy |
| Điều không làm | Sửa source quantity thành40 để làm “open” trông đúng |

Source original quantity và open quantity có ý nghĩa khác. Không phá số gốc để bù thiếu flow.

### 12.4. Ma trận chẩn đoán

| Triệu chứng | Nên xem trước | Không kết luận ngay |
|---|---|---|
| Không tạo target với reference | Route, requirements, validity/status, message | “Copy routine thiếu” cho mọi lỗi |
| Header copy nhưng một item không có | Item relation/requirement/selection/category | Tất cả source data bị mất |
| Category khác nguồn | Target proposal/determination/alternatives | Sai chỉ vì mã khác |
| Quantity đích nhỏ hơn nguồn | Partial selection/open basis | Copy thiếu |
| Source không cập nhật consumed | Flow update, quantity effect, completion rule | Target chưa từng tạo |
| Payment terms theo master mới | Data transfer/default/manual/approval | Master sai hoặc routine sai ngay |
| Text chỉ sai trên output | Target text, language/form/output | Copy control không chạy |
| Billing giá khác order | Quantity, pricing type/date/records/manual | Integration làm mất giá |
| Billing giữ quá nhiều value | Fixed values, E-like behavior, quantity basis | Giá trên unit đúng nên total đúng |
| Hai invoices thay một | Differing target header fields, split analysis | Duplicate billing |
| Một invoice chứa nhiều sources | Combination eligibility và lineage | Mất reference vì số invoice ít hơn |
| Có billing nhưng chưa FI | Posting status/accounting prerequisites | Copy control luôn quyết định FI |
| Chỉ API khác UI | Released operation, reference input, logic và response | UI pass nghĩa API pass |
| Chỉ document cũ khác current setup | History, version, source creation dates | Current config chứng minh lịch sử sai |

### 12.5. Đếm documents và amounts không trùng

Một quotation có thể tạo hai orders, một order có hai deliveries, một delivery có nhiều billing/correction events. Quan hệ không phải luôn một–một.

Để báo cáo:
- Giữ khóa document/item mỗi cấp.
- Tính quantity/value tại cấp đang báo.
- Giữ relation table riêng cho links.
- Xử lý cancellations/reversals theo lifecycle.
- Không raw join orders, schedules, pricing rows và flow rồi cộng item net.
- Kiểm count và totals trước/sau transform.

Ví dụ Q19 triệu, O11,4 triệu và B7,6 triệu không cộng thành38 triệu sales. Một phần giá trị đang đi qua các giai đoạn.

Nếu muốn “pipeline”, “order backlog”, “delivered unbilled” và “billed revenue”, định nghĩa từng metric/cutoff, không dùng một tổng chung không có nghĩa.

## 13. Kiểm thử copy control

### 13.1. Ma trận test

| Test | Input/biến thể | Kỳ vọng |
|---|---|---|
| T01 | ZQT→ZOR, valid source,60/100 EA | Target60, source reference60/open40 |
| T02 | Source hết validity | Requirement xử lý đúng policy, không bypass |
| T03 | Source rejected item | Không copy như active item nếu rule cấm |
| T04 | Source fully referenced | Đúng behavior over-reference/closed-source |
| T05 | Source/target customer khác | Requirement đúng context |
| T06 | Chỉ header entry, thiếu item relation | Phát hiện cấp thiếu, không báo toàn route đúng |
| T07 | Target item numbering khác | Reference keys vẫn đúng |
| T08 | Target category proposal blank | Target determination được kiểm theo assignment |
| T09 | Copy requested schedule và check lại | Target confirmations theo supply/context, không giả giữ nguyên |
| T10 | Flow update và completion | Partial/full status theo quantity rule ca |
| T11 | Quote terms khác current master | Target chọn nguồn theo policy đã duyệt |
| T12 | D với delivery40 | Net7,6 triệu trong ca |
| T13 | B với dữ liệu July | Net7,98 triệu, không giữ manual theo biến thể |
| T14 | C với dữ liệu July | Net7,58 triệu theo bases/policy giả định |
| T15 | Fixed extended value sai partial quantity | Phát hiện11,4 triệu bị mang sang40 EA |
| T16 | Header terms khác giữa sources | Split/combination đúng policy; total bảo toàn |
| T17 | Text duplicate và source sửa sau tạo | Target behavior đúng policy, không suy mọi text giống nhau |
| T18 | Custom field transfer | Supported usage/routine/assignment và value đúng |
| T19 | Target quantity đổi/cancel | Source flow/status cập nhật đúng scenario |
| T20 | API create with reference | Response/target/lineage đúng, không tạo độc lập giả reference |

Mỗi test có expected result trước khi chạy, source/target IDs, selection và timestamps. Một lỗi có chủ đích ở test âm phải được dọn/xử lý trong môi trường học theo quyền, không để thành chứng từ thật gửi khách.

### 13.2. Ca dương và ca âm cần cùng phạm vi

Nếu test source hết hạn bị chặn, sau khi dùng source hợp lệ cùng route phải tạo được target theo quyền. Configuration luôn dừng không đủ chứng minh setup đúng.

Nếu test partial quantity, giữ nguyên price/unit policy và thay một yếu tố. Đừng đồng thời đổi customer, date, unit, pricing type rồi không biết tác động đến từ đâu.

### 13.3. Regression theo tác động

Sau correction, kiểm các phụ thuộc thực:
- Customer riêng và generic fallback.
- Manual pricing và automatic pricing.
- Partial/full reference.
- Service/order-related và goods/delivery-related nếu shared logic ảnh hưởng.
- Terms/partners gây split.
- Text language/reference mode.
- UI/API paths trong scope.
- Source/target lịch sử khi config đổi.

Không cần chạy mọi quy trình SAP; cũng không chỉ chạy một ca đã được sửa bằng tay.

### 13.4. Tiêu chí chấp nhận

Một route đạt yêu cầu khi:
1. Cặp source–target và levels đúng.
2. Requirements cho pass/fail theo policy.
3. Field inheritance/redetermination có expected và evidence.
4. Target categories và hierarchy hợp lệ.
5. Quantity/UoM và references bảo toàn theo từng cấp.
6. Source completion/document flow khớp rule.
7. Pricing rate/value/manual handling đúng quantity và context.
8. Terms/partners/text/custom fields đúng scope.
9. Split/combination có giải thích và control totals.
10. Correction giữ history, quyền và downstream consistency.

Chỉ báo pass những gì đã kiểm. Chưa có actual PGI/FI hoặc chưa có quyền xem routine thì ghi giới hạn và owner xác minh.

## 14. Bài tập thực hành

Dùng dữ liệu của bài; không tự thêm entry/routine hoặc cho rằng mọi code standard có cùng ý nghĩa. Có thể giải bằng bảng mà không cần quyền tạo chứng từ.

### Bài 1 — Route và chiều

Liệt kê các cặp cần xem khi đi quotation → order → delivery → billing. Có entry quotation → order thì tự có order → returns hoặc chiều ngược không?

### Bài 2 — Ba thành phần

Phân biệt copying requirement, data transfer routine và switches. Nêu một ví dụ mỗi loại và một kết luận sai thường gặp.

### Bài 3 — Ma trận field

Quote PT30, master hiện tại PT45; policy giữ quote nhưng target PT45. Nêu evidence cần lấy và vì sao chưa nên đổi master về PT30.

### Bài 4 — Partial reference

Q-01 có 100 EA, O-01 chọn 60. Tính referenced/open ở quote và order value. Source đã complete theo quantity rule của ca chưa?

### Bài 5 — Các lượng còn mở

O-01 giao 40 EA. Trước billing, nêu quote chưa order, order chưa delivery và delivered chưa bill. Có cộng 40 +20 thành “order open 60” không?

### Bài 6 — Billing 40 theo ca chính

Tính gross, manual discount và net. Vì sao billing khác order 11,4 triệu là hợp lệ? Billing 7,6 triệu có chứng minh AR đã post không?

### Bài 7 — Rate khác value

Rate 200.000/EA và manual discount 10.000/EA đúng, nhưng billing 40 EA giữ nguyên net 11,4 triệu của order 60. Có pass không? Cần xem gì?

### Bài 8 — Pricing B

Billing 40 EA, base July 210.000/EA, automatic discount 5%; manual quote không được giữ theo biến thể B. Tính net và chênh so D.

### Bài 9 — Pricing C

Giữ automatic data July và manual discount 10.000/EA theo bases của bài. Tính net và chênh so D. Cần policy nào trước khi cộng hai discounts?

### Bài 10 — Item numbering

Quote item10 chuyển thành order item20, material/quantity/reference keys đúng. Có phải copy sai không? Evidence nào chứng minh lineage?

### Bài 11 — Target category

Source category ZQTI, target ZSTD. Vì sao khác mã có thể đúng? Nếu target proposal blank, cần xem determination/assignments nào?

### Bài 12 — Schedule copy

Quote requested date 15/07; order confirmed 20/07 do supply. Policy copy request rồi kiểm ATP ở target. Có tự là lỗi không? Phân biệt các quantities/dates cần xem.

### Bài 13 — Source complete

Một source có rule complete sau lần reference đầu; copy 20/100 EA đã complete. Có kết luận 100 EA đã order/giao không? So với quantity rule Q-01.

### Bài 14 — Text

Policy duplicate v1 sang order. Source đổi v2 sau đó, target hiện v2. Nêu mechanisms cần xem. Text không có trên PDF có tự chứng minh không transfer không?

### Bài 15 — Split invoice

Hai phần net 7,6 triệu PT30 và 3,8 triệu PT45, cùng customer. Hai invoices có tự là duplicate không? Cần control total và split evidence gì?

### Bài 16 — Custom field

Source custom field có value, target blank. Nêu ít nhất sáu điểm cần kiểm trước khi viết logic ghi đè header.

### Bài 17 — Missing flow update

Target 60 EA đã save nhưng source vẫn reference 0/open100. Cần kiểm controls/relations nào? Có sửa source quantity xuống 40 để cân report không?

### Bài 18 — Source rejected/hết hạn

User muốn xóa rejection hoặc backdate để tạo order. Nêu hướng xử lý về approval, supported capability và tests, không tự bypass requirement.

### Bài 19 — Đổi/cancel target

O-01 đã delivery 40 và billing 40. User muốn đổi order hoặc cancel billing. Vì sao phải xem từng source level và follow-ons? Có giả định quote open quay về 100 không?

### Bài 20 — Hồ sơ hoàn chỉnh

Lập đối chiếu Q-01/O-01/D-01/B-01: routes, quantities, values, pricing policy, terms/master, references/flow/status, exceptions, owner/action/evidence/retest và limits. Nêu ít nhất ba điều bộ giả lập chưa chứng minh.


## 15. Gợi ý đáp án

### Đáp án 1

Cần kiểm sales-to-sales cho quote→order; sales-to-delivery cho order→delivery; delivery-to-billing cho goods của ca. Nếu billing order-related hoặc billing-to-sales/billing-to-billing thì dùng route riêng.

Entry một chiều không tự tạo chiều ngược hoặc route khác. Header/item/categories và requirements cần đúng cho từng cặp.

### Đáp án 2

Requirement kiểm có được tham chiếu trong context không; data transfer quyết định fields chuyển/chọn nguồn thế nào; switches điều khiển các hành vi như numbering, schedules, flow update hoặc pricing policy tùy route.

Ví dụ: không copy rejected item; giữ source payment terms; bật copy item number. Không coi copy item number là đầy đủ lineage hoặc coi routine chuyển data là quyền bỏ requirements.

### Đáp án 3

Lấy quote version/approval PT30, master change PT45, target creation/history, actual route/routine/defaulting và manual changes.

Expected ca giữ PT30. PT45 ở master có thể đúng cho giao dịch mới, nên không sửa master toàn cục để bù một target sai nguồn. Nếu có approval đổi target PT45, cập nhật expected có trace.

### Đáp án 4

Referenced 60, open 40 EA. Order gross 12 triệu, discount 0,6 triệu, net 11,4 triệu. Quote chưa complete theo quantity rule đến khi reference đủ 100 trong ca.

Không giữ net 19 triệu của quote 100 EA trên target 60 EA.

### Đáp án 5

Quote chưa order 40 EA; O-01 chưa delivery 20 EA; D-01 đã giao/PGI 40 EA chưa bill trước bước billing.

Không gộp quote40 và order20 thành order backlog60. Hai phần thuộc hai cấp và trạng thái khách hàng khác nhau. Trình bày riêng.

### Đáp án 6

Gross 8 triệu; manual discount 0,4 triệu; net 7,6 triệu. Order 60 EA và billing40 EA nên extended values khác hợp lệ dù rates giữ.

Billing number/value chưa chứng minh FI posted. Cần posting status, journal entry/source/company/currency/amount; cũng chưa chứng minh tiền đã thu.

### Đáp án 7

Không pass. Rate đúng chưa bảo đảm billing base/value đúng. Kiểm actual billing quantity, fixed condition values, pricing type, routines, bases và source.

Nếu giữ nguyên11,4 triệu cho40 EA mà policy yêu cầu quantity40, phải điều tra đúng layer; không sửa quantity hiển thị để che value sai.

### Đáp án 8

Gross 8,4 triệu; automatic discount0,42 triệu; net7,98 triệu. Cao hơn D7,6 triệu là0,38 triệu. Manual quote không được giữ trong biến thểB theo dữ kiện.

Cần actual pricing type/date/records và condition origin để chứng minh, không chỉ phép trừ total.

### Đáp án 9

8,4 −0,42 −0,4 =7,58 triệu; thấp hơn D20.000 VND. Business phải cho phép cộng automatic5% và manual unit discount, với bases rõ ràng; nếu không, cần exclusion hoặc policy khác.

Không gọi mọi manual retention là giá thương mại đúng.

### Đáp án 10

Không tự là lỗi. Target numbering có thể khác nếu policy không giữ số. Cần structured source document/item, target document/item, material/UoM/quantity, category/hierarchy và flow relation.

Số item giống nhau hoặc text quote number không đủ một mình.

### Đáp án 11

Quotation và order có vai trò khác nên categories có thể khác. Kiểm proposed target category, target document type, item category group, usage, higher-level category, default/alternative assignments và rule/extension nếu có.

Không copy ZQTI chỉ để mã giống source. Category target phải phù hợp xử lý tiếp.

### Đáp án 12

Không tự là lỗi nếu requested context giữ đúng và ATP tại target xác nhận20/07 hợp lệ theo supply. Cần requested date/quantity, confirmed date/quantity, plant/check context và actual delivery khi có.

Confirmation không phải delivery. Copy một ngày không đảm bảo supply của source còn áp dụng.

### Đáp án 13

Không. Complete sau reference đầu là status theo rule, không phải mọi100 EA đã được order hay giao.

Q-01 trong ca dùng quantity completion: reference60 cònopen40; chỉ complete for reference khi đạt toàn quantity theo controls. Cả hai loại completion đều chưa chứng minh fulfillment hoặc cash.

### Đáp án 14

Kiểm text object/ID/language, duplicate/reference policy, access/source, manual changes/extension, source/target timestamps và output logic.

Nếu policy snapshot mà target theo v2, cần điều tra reference/update hoặc change history. PDF thiếu text có thể do form/language/output; phải xem target data trước.

### Đáp án 15

Không tự là duplicate. Terms khác ở target header có thể yêu cầu split. Control total11,4 triệu; mỗi source part chỉ được bill đúng phần và một lần theo scope.

Lấy split analysis, target header fields/partners, dates/types/terms và custom split logic nếu có. Không đổi terms để gộp khi thỏa thuận khác.

### Đáp án 16

Kiểm business context/field usage, source value/version, target field, supported BAdI/mapping, routine registration/filter, active/published state, assignment đúng route/level, default/override, API/UI path và history.

Không ghi đè toàn header khi chưa biết layer đầu tiên mất value; có thể làm hỏng fields khác.

### Đáp án 17

Kiểm target reference keys, actual create-with-reference route, item-level flow update, quantity effect, source completion rule, lifecycle/status update và report semantics.

Không sửa original source quantity100 thành40. Điều đó làm mất dữ kiện gốc và không tạo flow hợp lệ.

### Đáp án 18

Xác minh requirement có đúng business control không, source status/validity, lý do ngoại lệ và người có quyền. Chọn quy trình supported nếu ngoại lệ được duyệt; không backdate hoặc xóa rejection tùy ý.

Test âm phải giữ rejected/expired theo policy, test dương dùng source hợp lệ hoặc ngoại lệ được duyệt đúng chức năng.

### Đáp án 19

Delivery/PGI/billing và FI nếu có đã tạo các tác động riêng. Đổi/cancel một target có thể cập nhật chỉ một phần flow/status, không mặc định mọi upstream trở lại ban đầu.

Kiểm từng document, quantity/value, correction type và actual relation. Không giả định quote open100 hoặc tồn kho được khôi phục nếu chưa có nghiệp vụ tương ứng.

### Đáp án 20

Hồ sơ đúng có quote100/reference60/open40; order60/delivery40/open20; delivery40/billed40; order net11,4 triệu, billing7,6 và phần20 EA tương đương3,8 triệu.

Terms expected PT30/I-OLD/L-OLD dù master mới khác; pricing giữ rates trong ca chính; quantity billing lấy đúng40 EA. Mọi values cùng scope, không cộng quote/order/billing thành doanh thu mới.

Giới hạn: codes/routines giả lập, chưa có IDs/log/config thật; chưa xác minh role/release/API; chưa chứng minh journal entry hoặc cash; chưa bao phủ tax/FX/BOM/billing plan; texts/partners cần actual configuration. Số học đúng chưa thay kiểm chứng hệ thống.

## 16. Tài liệu SAP tham khảo

Các nguồn hỗ trợ kiến thức chức năng. Khi thực hành, chọn đúng edition, release, scope và giao diện. Không suy rằng một routine number hoặc chức năng trong tài liệu đã được triển khai tại hệ thống học.

| Tài liệu | Mục đích sử dụng |
|---|---|
| [Configuring Copying Control for Sales Documents](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/configuring-copying-control-for-sales-documents_b0eacb8d-5f53-4619-aaca-65383f719acd) | Requirements, transfer, switches và các cấp |
| [Analyzing Copying Control for Sales Documents](https://learning.sap.com/courses/fundamental-customizing-in-sap-s-4hana-sales/analyzing-the-copying-control-for-sales-documents_c9bc5197-f6df-4793-b0a8-000fcbb1684b) | Reference quantity, document flow và completion |
| [Introducing Copy Control](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sales-configuration/introducing-copy-control_aa545c09-ccd9-4734-92e5-d1fc42fdb056) | Source–target relation và nguyên tắc Public Cloud |
| [Copying Requirements](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/eb6fb6535fe6b74ce10000000a174cb4.html?locale=en-US) | Requirements trong billing và data-source controls |
| [Data Flow in Billing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/e6a740f26c994f63a89b514683e060a0/e26fb6535fe6b74ce10000000a174cb4.html) | Quantity và price sources có thể khác |
| [Pricing and Pricing Types in Billing](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e86fb6535fe6b74ce10000000a174cb4.html?advAll=Returns+and+CBAR+Process+) | Copy/repricing và manual/value handling |
| [Copying Sales Texts](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/548bc95360267214e10000000a174cb4.html) | Text sources và determination |
| [Performing a Split Analysis](https://help.sap.com/docs/SAP_S4HANA_ONPREMISE/7b24a64d9d0941bda1afa753263d9e39/f41dc55398dd1f4be10000000a174cb4.html) | Giải thích differing header fields/partners |
| [Invoice Split](https://help.sap.com/docs/SAP_ERP_SPV/b694e51cbe4c488d8c39a672dbbb6e37/f76fb6535fe6b74ce10000000a174cb4.html) | Split criteria theo source và target data |
| [Custom Logic for Data Transfer and Copying Requirements](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/d309fa912946447ab9bca5a813c9515c.html?locale=en-US) | Released extension và registration theo scope |
| [Copy Control Mechanism in Sales and Distribution](https://help.sap.com/docs/SUPPORT_CONTENT/abap/3353525998.html) | Hướng phân tích source–target và quantity controls |

Trước vận hành, thay các mã, policy, fields, owners và hạn bằng thiết kế được xác nhận. Kết luận cần chỉ rõ dữ liệu nào kế thừa, dữ liệu nào được xác định lại, quantity/status nào đã cập nhật và bước downstream nào mới chỉ là giả định.
