# Kiểm tra delivery type, item category và các điều kiện giao hàng

## 1. Mục tiêu và cách đọc phạm vi

Một outbound delivery được tạo thành công chưa chắc đã dùng đúng delivery type, đúng item category hoặc đúng điều kiện giao. Sai sót có thể chỉ xuất hiện ở bước picking, chia delivery, xác định vị trí lấy hàng hoặc post goods issue.

Bài học kiểm tra chuỗi:

~~~text
Sales/source context
→ Delivery type và copying relationship
→ Item category và schedule-line controls liên quan
→ Shipping point, route, dates và quantity eligibility
→ Blocks/completeness/partial-delivery agreements
→ Picking/storage-location/other prerequisites
→ Saved delivery và trạng thái cho phép đi tiếp
~~~

Mục tiêu là giải thích vì sao delivery có cấu trúc và hành vi hiện tại, rồi xác định đúng lớp cần xử lý khi không khớp thiết kế.

### 1.1. Kết quả học tập

Người học cần có thể:

- Phân biệt header delivery type, delivery item category và order schedule line category.
- Đọc source-to-delivery copy controls và actual source references.
- Kiểm delivery relevance của normal item và text/value item.
- Truy shipping conditions đến shipping-point determination.
- Kiểm route, scheduling dates và selection date.
- Phân biệt delivery block, credit block, billing block và incompletion.
- Giải thích vì sao một order bị tách deliveries hoặc nhiều orders có thể được gộp.
- Kiểm picking relevance, storage location và các prerequisites trước PGI.
- Lập expected/actual matrix và evidence cho configuration/data/process defects.

### 1.2. Phạm vi hệ thống

Bài tập trung vào SAP SD/Logistics Execution Delivery Management trong SAP S/4HANA. Các concepts của EWM có thể xuất hiện ở ranh giới tích hợp, nhưng không được coi EWM document type/item type là cùng object với LE delivery type/item category.

Tên app, transaction, field labels, configuration activities và scope hỗ trợ phụ thuộc edition/release/roles. Khi thực hành, ghi môi trường cụ thể và đọc actual configuration.

Không tự áp controls của inbound delivery, stock transport, customer returns, service hoặc một ngành đặc thù cho standard customer outbound flow.

### 1.3. Dữ liệu của bài

Không có PRACTICE_CONTEXT trong lượt giao này. Các mã Z, document labels, customer/material IDs và dữ liệu thực hành là giả định độc lập. Chúng không phải bộ cấu hình được SAP giao sẵn và không dùng chung số liệu với bài khác.

Các ca chưa được chạy trên SAP. Execution status hiện tại là NOT RUN. Bài cung cấp expected calculations/behaviors và kế hoạch kiểm chứng, không cung cấp actual logs hoặc số chứng từ.

Chỉ đọc/sửa configuration khi phạm vi công việc và quyền được giao cho phép. Một bài kiểm tra có thể hoàn tất diagnosis bằng read-only evidence mà không thay configuration.

### 1.4. “Điều kiện giao hàng” gồm nhiều loại

Trong giao tiếp nghiệp vụ, cụm này có thể chỉ:

- Shipping conditions.
- Incoterms và địa điểm liên quan.
- Partial/complete delivery agreements.
- Delivery dates và time windows.
- Credit/commercial release.
- Availability/confirmed quantity.
- Delivery priority, receiving/unloading information.
- Warehouse readiness, packing, batch/serial requirements.

Chúng là các controls/data khác nhau. Không dùng một field Shipping Conditions để đại diện mọi điều kiện được phép giao.

## 2. Ba cấp điều khiển cần phân biệt

### 2.1. Delivery type ở header

Delivery type phân loại và điều khiển delivery document. Với order-related outbound delivery, loại delivery được đề xuất gắn với source sales document type; một alternative delivery type chỉ dùng được khi copying relationship cho phép. Nguồn: [SAP Learning – Controlling Delivery Documents](https://learning.sap.com/courses/configuring-delivery-processing-in-sap-s-4hana-sales/controlling-delivery-documents_ad69c188-e863-4751-a07d-fc1508f7b72b).

Khi kiểm, ghi:

~~~text
Source document type:
Proposed delivery type:
Actual delivery type:
Manual alternative used:
Allowed copying relationship:
Reason/approval for deviation:
~~~

Không đổi delivery type để tránh một block hoặc tạo được document khi source item không đủ điều kiện.

### 2.2. Delivery item category ở item

Item category quy định xử lý của từng dòng trong delivery, chẳng hạn picking relevance, storage-location requirements và các controls phù hợp loại item.

Cùng delivery có thể có:

- Stock material items.
- Text items.
- Packing items.
- Batch-split subitems.
- Other items theo process.

Không đặt cùng expected picking/stock behavior cho tất cả dòng chỉ vì chúng nằm trong một header.

### 2.3. Order schedule line category không biến mất khỏi phân tích

Với normal sales-order items, delivery relevance và movement-type link thường phải được kiểm ở schedule-line controls. Text/value items có cách kiểm relevance ở cấp item khác. Nguồn: [SAP Learning – Controlling Delivery Documents, Shipping-Relevant Controls](https://learning.sap.com/courses/configuring-delivery-processing-in-sap-s-4hana-sales/controlling-delivery-documents_ad69c188-e863-4751-a07d-fc1508f7b72b).

Trong hồ sơ, giữ cả:

- Order item category.
- Order schedule line category.
- Delivery item category.
- Actual goods movement context khi PGI được test.

Không nói “item có trong order nên phải vào delivery” nếu schedule không delivery relevant hoặc chưa due.

### 2.4. Header đúng chưa đủ

Một delivery type đúng nhưng stock item bị xác định thành text/non-picking category có thể tạo document mà không enforce expected warehouse processing.

Ngược lại, item category đúng nhưng shipping point hoặc selection date sai có thể làm item không vào delivery.

Bảng kiểm:

| Cấp | Câu hỏi |
|---|---|
| Header/source | Đúng loại chứng từ và allowed source không? |
| Item | Đúng loại dòng và controls không? |
| Schedule | Có relevant/due/open quantity không? |
| Shipping data | Plant/shipping point/route/ship-to đúng không? |
| Process state | Có block, incompletion hoặc phần đã xử lý không? |

### 2.5. Không chỉ kiểm mã

Một tên mã như LF, TAN hoặc mã Z không tự chứng minh behavior đúng. Mã tiêu chuẩn có thể được dùng trong một implementation với settings cụ thể; mã Z có thể sao chép và thay controls.

Test nên mô tả expected meaning:

> Standard customer outbound delivery, stock items relevant for picking, storage location required, own PGI movement được xác định đúng, text line không tạo stock movement.

Sau đó mapping sang actual codes được owner xác nhận.

### 2.6. LE và EWM terminology

Nếu có EWM:

- LE outbound delivery và EWM outbound delivery order có identities/controls riêng.
- EWM document type, item type, warehouse process type, status profiles không phải cùng setting với LE delivery type.
- Cần mapping/correlation và actual statuses ở cả hai bên.
- Picking có thể do warehouse tasks xác nhận, không phải nhập trực tiếp số vào delivery.
- Không tắt picking relevance của LE item để bỏ một EWM task chưa xong.

SAP có tài liệu riêng cho documents trong warehouse delivery processing, với document category/type và item category/type. Nguồn: [SAP Help – Documents in Delivery Processing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/eacdcb53ad377114e10000000a174cb4.html).

Trong bài chính, giả định IM/basic shipping không có EWM/WM task integration để tập trung controls. Nhánh EWM chỉ kiểm khi actual scope có.

## 3. Chuẩn bị hồ sơ kiểm tra

### 3.1. Environment và source

~~~text
Test ID:
Product/edition/release:
System/client:
Configuration environment:
Shipping implementation: IM / WM / EWM / third-party warehouse
Source process:
Company/sales area:
Plant/shipping point/storage location:
Source order/item/schedule:
Actual delivery number if existing:
Tester/roles:
Timestamp/timezone:
Execution scope:
~~~

Không dùng screenshot từ một client khác để giải thích configuration của delivery đang kiểm.

### 3.2. Source-to-target snapshot

| Source | Target |
|---|---|
| Sales document type | Delivery type |
| Order item category | Delivery item category |
| Schedule category/relevance | Delivery item eligibility |
| Ordered/confirmed/open quantities | Delivery quantity |
| Plant/shipping point | Actual shipping header/item data |
| Ship-to/address | Delivery recipient/address |
| Route/dates | Delivery route/deadlines |
| Blocks/completeness | Creation and processing status |

Nếu delivery đã tồn tại, source data có thể đã thay đổi sau creation. Cần actual change history/timestamps để phân biệt copied snapshot và current master data.

### 3.3. Configuration evidence tối thiểu

- Proposal/default delivery type của source process.
- Allowed source-to-delivery header/item relationship.
- Actual item-category determination/copy path.
- Schedule line relevance và movement mapping cần thiết.
- Shipping-point determination inputs.
- Route determination/redetermination controls.
- Picking/storage-location controls.
- Applicable blocks và incompletion.
- Partial delivery/order combination requirements.
- Custom routines nếu có.

Không cần export toàn bộ configuration hoặc đọc bảng kỹ thuật khi UI/documentation đủ chứng minh. Nếu thiếu quyền, ghi exact setting cần owner xác nhận.

### 3.4. Master-data evidence

Customer/partner:

- Sold-to và ship-to.
- Address/unloading/receiving information cần cho case.
- Shipping conditions source.
- Delivery priority.
- Order combination/partial-delivery agreements theo implementation.
- Incoterms/version/location khi in scope.

Material/plant:

- Sales/item-category group fields liên quan.
- Loading group.
- Transportation group.
- Storage condition.
- UoM/conversion, gross/net weights và volume.
- Batch/serial/packing requirements nếu có.
- Stock type và availability.

Không dùng một material description thay cho relevant master fields.

### 3.5. Mã nguồn và nguồn dữ liệu của shipping conditions

Cần ghi field ở document và origin thực tế. Shipping condition có thể được lấy từ sales document type hoặc customer partner tùy configuration. Không mặc định luôn từ sold-to.

SAP Learning mô tả document-type shipping condition có thể ưu tiên hơn master value; selection sold-to/ship-to có options theo configuration. Nguồn: [SAP Learning – Determining Shipping Data](https://learning.sap.com/courses/configuring-supply-chain-business-scenarios-in-sap-s4hana-cloud-public-edition/determining-shipping-data_e5cff2ff-9cb7-4fa5-84a7-9632877d83c5).

Nếu source changed, kiểm actual document value; không chỉ nhìn master hiện tại.

### 3.6. Những dữ liệu không được suy đoán

Không tự điền:

- Movement type.
- Actual delivery type/category.
- Picking completion status.
- Confirmed dates.
- Storage location hoặc bin.
- Shipment capacity.
- Credit approval.
- FI posting success.

Mỗi mục cần actual setup/data hoặc explicit exercise assumption. Thiếu thông tin có thể là blocker của execution, không phải lý do chọn một giá trị bất kỳ.

## 4. Kiểm delivery type và copying control

### 4.1. Các câu hỏi ở header

1. Delivery là order-related, no-order-reference hay một process khác?
2. Source document type đề xuất loại nào?
3. Actual delivery type có đúng design không?
4. Alternative type có được phép không?
5. Copy requirements có đạt không?
6. Data transfer có dùng custom routines không?
7. Có route/storage-location/other controls liên quan không?
8. Có block association hoặc incompletion effects nào?

Không bắt đầu bằng thay type rồi xem lỗi hết hay không. Đọc source/target relationship trước.

### 4.2. Copy control không chỉ copy text

SAP mô tả copying control có thể quy định permitted source/target types và item categories, checking requirements, data transfer, quantities/statuses và document flow. Nguồn: [SAP Learning – Introducing Copy Control](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sales-configuration/introducing-copy-control_aa545c09-ccd9-4734-92e5-d1fc42fdb056).

Với delivery, evidence nên có:

~~~text
Source type/item:
Target delivery type/item:
Header requirement:
Item requirement:
Data transfer:
Quantity/status update behavior:
Document-flow linkage:
Custom logic owner if applicable:
~~~

Không tự khẳng định số routine hoặc source table nếu chưa đọc actual configuration.

### 4.3. Order-related và no-reference khác nhau

Order-related delivery có source order/item để kiểm requested/open quantity và copy behavior.

No-reference delivery không có một real sales order làm source. Nó có thể dùng reference controls/defaults trong configuration nhưng không được coi như đã trace một source order kinh doanh.

Nếu test requirement là “chỉ giao theo order đã approved”, tạo delivery no-reference để qua lỗi source là thất bại về control.

### 4.4. Không dùng delivery type của process khác

Ví dụ một outbound stock transport hoặc returns delivery có thể có control và movement context khác standard customer shipment.

Không chọn loại đó vì standard delivery báo “not due”. Cần xử lý due-date/eligibility của đúng source process.

Nếu dự án có nhiều types, lập mapping có owner:

| Process | Expected type | Source | Inventory direction | Billing relation |
|---|---|---|---|---|
| Standard customer outbound | Actual | Sales order | Own issue theo setup | Theo design |
| Returns | Actual riêng | Returns source | Return receipt theo setup | Credit/correction riêng |
| Stock transport | Actual riêng | STO | Stock-transfer context | Theo scope |
| No-reference | Actual riêng | Không real SO | Theo authorized process | Theo design |

Không điền mã tiêu chuẩn bằng trí nhớ như một yêu cầu bắt buộc cho mọi hệ thống.

### 4.5. Data-copy sai cần chỉ ra field

Nếu delivery dùng sai route/ship-to/date:

- Xác định source value tại creation.
- Xác định target value.
- Kiểm có redetermination hoặc manual change.
- Kiểm requirement/data-transfer logic.
- Đọc history.
- Xác định owner.

“Copy control sai” chỉ là hypothesis nếu chưa đọc evidence. Một master field hoặc manual override cũng có thể là nguyên nhân.

### 4.6. Đổi delivery type không đồng nghĩa đổi toàn bộ flow an toàn

Ngay cả khi alternative type được allowed, cần test:

- Item categories.
- Partner/dates/route.
- Storage-location/picking.
- Blocks và quantity rules.
- PGI context.
- Output/warehouse integration.
- Billing/source status nếu relevant.

Không dùng saved document number làm bằng chứng alternative type đã tương đương hoàn toàn.

## 5. Kiểm delivery item category

### 5.1. Phân loại từng dòng

| Dòng | Expected behavior cần xác nhận |
|---|---|
| Normal stock item | Quantity/UoM, picking/storage, own goods movement |
| Text item | Nội dung được copy nếu relevant, không lấy hàng như stock |
| Packing item | Packing/stock/billing behavior theo thiết kế |
| Batch-split subitem | Batch quantities và parent/child semantics |
| Free-of-charge item | Stock/picking có thể vẫn cần dù sales amount0 |
| Non-delivery-relevant source item | Không xuất hiện trong own delivery của baseline |
| Other custom item | Actual controls và requirements |

Không coi amount0 là không có logistics. Một free item vẫn có thể cần picking và PGI.

### 5.2. Picking relevance và storage-location requirement

SAP nêu delivery item category xác định item có relevant for picking và có yêu cầu storage location; text items là ví dụ không cần picking/storage location. Nguồn: [SAP Help – Specifying Picking Location](https://help.sap.com/docs/SAP_ERP/072e1e902dfa4546970c7966a47c42da/931bbf53d25ab64ce10000000a174cb4.html).

Trong test:

- Stock item picking required phải có correct quantity/status trước gate liên quan.
- Text item không bị giữ vì thiếu picked quantity vật lý.
- Storage location đúng source stock, không phải bin tùy ý.
- Nếu warehouse integration quản lý picking, dùng actual tasks/status.

Không tắt flag picking để cho PGI qua khi kho chưa xác nhận.

### 5.3. Automatic storage-location determination

SAP mô tả picking-location determination dùng shipping point, plant và storage condition, với prerequisites ở delivery type/item category. Nguồn: [SAP Help – Determining the Picking Location Automatically](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/961bbf53d25ab64ce10000000a174cb4.html).

Kiểm:

~~~text
Actual shipping point:
Plant:
Material storage condition:
Delivery-type rule:
Item-category determination flag:
Expected storage location:
Actual storage location:
Manual override/history:
Picking started or not:
~~~

Storage location là inventory-management location. Không nhầm với WM/EWM storage bin hoặc staging area.

### 5.4. Chỉnh vị trí lấy hàng sau picking

SAP Help ghi restriction của storage-location change khi picking đã bắt đầu trong flow được mô tả. Nguồn: [SAP Help – Storage Condition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/aff0b3f5f46c42a2b2c0fabfc233bab2/fdf3dfb993464e5c87f9f356e764cffa.html).

Nếu actual process có tasks/picked stock, phải xử lý warehouse state theo supported procedure trước thay đổi. Không sửa field để che stock đã lấy ở vị trí khác.

Khi một app cho nhập không có nghĩa mọi downstream consistency đã được giải quyết.

### 5.5. Batch, serial và packing controls

Chỉ kiểm khi in scope, nhưng cần biết thiếu các dữ liệu này có thể làm PGI fail dù picked quantity bằng delivery quantity.

Evidence:

- Batch assignment và stock.
- Serial count/identity theo quantity.
- Handling-unit/packing status nếu mandatory.
- Parent/subitem quantities.
- Warehouse task completion.
- Relevant incompletion/messages.

Không thêm batch/serial giả hoặc mark packing complete khi chưa thực hiện.

### 5.6. Không đếm parent và child hai lần

Batch split có thể tạo parent item và subitems. Một report hiển thị parent10EA cùng subitems6+4 không có nghĩa total20.

Trước khi SUM, xác định field/level chứa physical quantities và posting relevance. Cần reconcile:

~~~text
Subitem total = intended item quantity
Không cộng parent aggregate thêm lần nữa
~~~

Packing items và stock items cũng cần UoM/role riêng; pallet count không tự cộng với product EA để ra shipping quantity.

### 5.7. Quantity0, over/underdelivery

Không đặt universal expected “zero luôn error” hoặc “overdelivery luôn được phép”. Kiểm actual type/item controls, source tolerances, remaining open quantity và messages.

Test plan nên nêu rõ:

- Allowed/not allowed zero quantity.
- Overdelivery tolerance.
- Underdelivery/partial behavior.
- User authority.
- Stage trước/sau picking/PGI.

Nếu requirement zero tolerance, chứng minh configured zero tolerance và actual rejected/blocked result; không dùng tolerance của một ca khác.

### 5.8. Goods movement context

Kiểm movement mapping ở đúng cấp/source process. Không nhập một movement type được nhớ từ dự án khác để làm test.

Khi PGI nằm trong scope, actual material document cần nối:

- Delivery/item.
- Plant/storage location.
- Quantity/base UoM.
- Batch/serial khi có.
- Movement direction/type.
- Posting date.
- Accounting effect nếu applicable.

Text item xuất hiện trong delivery không tự tạo physical goods movement.

## 6. Kiểm shipping conditions, shipping point và route

### 6.1. Shipping conditions khác Incoterms

Shipping conditions mô tả yêu cầu phục vụ vận chuyển như standard/express theo mã được cấu hình. Incoterms/version/location là dữ liệu thương mại riêng.

Không suy:

- Express shipping tự nghĩa delivery type đặc biệt.
- Incoterm khác tự nghĩa shipping point khác.
- Shipping conditions đúng nghĩa address đúng.
- Một field đúng tự chứng minh hợp đồng/chi phí/rủi ro đã được xử lý đầy đủ.

Trong bài chỉ kiểm dữ liệu truyền và tác động được cấu hình. Không đưa kết luận pháp lý về chuyển quyền hoặc trách nhiệm từ một mã Incoterms trên màn hình.

### 6.2. Shipping point không phải plant hoặc kho

| Object | Vai trò |
|---|---|
| Plant | Cơ sở cung ứng/organizational context của item |
| Shipping point | Đơn vị chịu trách nhiệm shipping processing |
| Storage location | Vị trí quản lý tồn ở IM |
| Warehouse number/bin | Context quản lý kho nếu dùng WM/EWM |
| Loading point/staging area | Điểm tác nghiệp riêng theo scope |
| Route | Tuyến/cách vận chuyển tới destination |

Một plant có thể được gán nhiều shipping points. Một delivery được xử lý qua một shipping point trong outbound flow thông thường. Không gộp items hai shipping points vào một delivery chỉ vì cùng plant/customer.

### 6.3. Shipping-point determination

SAP Learning mô tả combination thường gồm delivering plant, loading group và shipping conditions; correct shipping point ảnh hưởng scheduling, route và delivery creation. Nguồn: [SAP Learning – Understanding Sales Functions, Shipping Point Determination](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sales-fundamental-business-processes/understanding-sales-functions_c385afd5-c15f-431b-904a-a394fe7ed4e9).

Trace sheet:

| Input | Source cần kiểm | Actual |
|---|---|---|
| Plant | Determined/entered order item | Điền |
| Loading group | Material/plant-relevant data | Điền |
| Shipping condition | Actual document value và origin | Điền |
| Assignment | Actual config combination | Điền |
| Result | Shipping point/allowed alternative | Điền |

Không tìm shipping point chỉ bằng material description hoặc customer country.

### 6.4. Priority của shipping condition

Ví dụ giả định:

- Sold-to có Standard.
- Ship-to có Express.
- Document type không áp override.
- Actual configuration lấy từ ship-to.

Expected document shipping condition là Express. Nếu người kiểm chỉ xem sold-to, họ có thể kết luận sai.

Test khác có document-type override Standard thì result có thể là Standard theo setup. Hai cases phải ghi rõ configurations, không cộng logic ưu tiên bằng suy đoán.

### 6.5. Manual shipping-point alternative

Manual alternative phải thuộc allowed assignment và phù hợp business process. SAP Learning nêu khả năng đổi sang shipping point được Customizing cho phép. Nguồn: [SAP Learning – Posting the Goods Issue for a Sales Order, Shipping Point](https://learning.sap.com/courses/exploring-business-processes-for-supply-chain-execution-in-sap-s-4hana-cloud-private-edition/posting-the-goods-issue-for-a-sales-order_c0ec19d1-076a-4974-927d-67f6540aa719).

Trước khi đổi, kiểm:

- Đã có delivery chưa?
- Source shipping point và downstream document có đồng nhất không?
- Stock/location/warehouse responsibility.
- Route/scheduling phải tính lại hay không.
- Approved operational reason.
- History/readback.

Không đổi shipping point để đưa item vào một due-list filter thuận tiện mà không có thực tế tác nghiệp.

### 6.6. Route determination

Route là dữ liệu riêng sau shipping-point/source/customer/material context. Inputs thường liên quan departure/destination zones, shipping conditions và transportation group; delivery có thể redetermine theo controls và weight group.

Khi kiểm route:

~~~text
Shipping point and departure country/zone:
Ship-to country/transportation zone:
Shipping condition:
Material transportation group:
Weight/weight group if relevant:
Source order route:
Delivery route:
Redetermination setting:
Manual override:
Expected route:
~~~

Không nhầm loading group với transportation group. Loading group dùng cho yêu cầu bốc xếp/shipping-point logic; transportation group thuộc route-related context.

### 6.7. Route khác truck assignment

Có route R-A không chứng minh:

- Đã có xe.
- Xe đủ tải.
- Carrier đã nhận chuyến.
- Load plan hoàn tất.
- Khách đã nhận hàng.

Nếu scope có TM/transport planning, kiểm thêm freight order/capacity/acceptance theo process riêng. Bài chính dừng ở data/gates của delivery, không suy mọi capacity constraint đều được standard delivery tự chặn.

### 6.8. Weight/UoM và volume

Một route hoặc processing rule có thể phụ thuộc weight. Kiểm actual master weights và units, không chỉ quantityEA.

Ví dụ độc lập:

~~~text
Item A: 10EA × 2KG/EA = 20KG
Item B: 5EA × 4KG/EA = 20KG
Product weight total40KG
~~~

Packing weight hoặc HU tare có thể làm gross shipment weight khác product weight. Nếu policy dùng gross weight, cần đúng scope và actual calculation. Không cộng KG với LB trước conversion.

Nếu transportation capacity50KG, product40KG chưa đủ kết luận loaded gross≤50 nếu tare chưa được cho. Ghi missing data, không bịa0KG.

### 6.9. Multiple addresses

Nếu multiple-address handling được bật, cùng BP có thể có address-dependent shipping data. SAP Help mô tả delivering plant, shipping conditions và Incoterms là ví dụ dữ liệu có thể phụ thuộc address theo scope. Nguồn: [SAP Help – Feature Overview for Multiple Address Handling](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/589d635467744384b6d9800bd023e43f.html).

Do đó cùng ship-to BP number chưa đủ nếu actual selected addresses khác. Trace actual address ID/content/date validity và copied data.

Không sửa BP address toàn cục để chữa một delivery đã chọn nhầm địa chỉ.

## 7. Kiểm các ngày giao hàng và delivery due

### 7.1. Không dùng một chữ “ngày giao” cho mọi mốc

| Mốc | Câu hỏi |
|---|---|
| Requested delivery date | Khách muốn hàng đến khi nào? |
| Confirmed delivery date | Lịch nào hệ thống/process xác nhận? |
| Material availability date | Khi nào phải bắt đầu chuẩn bị picking/packing? |
| Transportation scheduling date | Khi nào phải bắt đầu tổ chức vận tải? |
| Loading date | Khi nào hàng/phương tiện sẵn sàng bốc? |
| Planned GI date | Dự kiến hàng rời doanh nghiệp? |
| Actual GI date | Actual goods movement được post ngày nào? |
| Document entry timestamp | Hệ thống ghi nhận lúc nào? |

Actual customer receipt time cần evidence riêng. Planned GI date không chứng minh giao đúng hẹn cho khách.

### 7.2. Backward và forward scheduling

SAP Help mô tả backward scheduling từ requested delivery qua transit/loading/pick-pack/transport lead times; khi deadline không khả thi trong quá khứ hoặc hàng chưa sẵn sàng, forward scheduling xác định lịch khả thi hơn. Calendars/working times/rounding ảnh hưởng kết quả. Nguồn: [SAP Help – Transportation and Delivery Scheduling](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/9dbdba53422bb54ce10000000a174cb4.html).

Phép tính trên giấy chỉ là expected khi durations/calendar được giả định rõ. Không trừ calendar days rồi báo SAP sai nếu actual calendar có ngày nghỉ/working hours khác.

### 7.3. Due date không nhất thiết là requested arrival date

SAP mô tả schedule line có thể due for shipping khi material-availability hoặc transportation-scheduling date tới hạn. Nguồn: [SAP Help – Outbound Delivery Creation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/c81fbf53f106b44ce10000000a174cb4.html).

Vì vậy order khách nhận22/12 có thể phải tạo delivery trước22/12 nhiều ngày để tổ chức vận tải/picking. Không đợi requested date mới tìm due items.

### 7.4. Selection date là điều kiện tìm, không phải actual GI

Khi tạo delivery với order reference, SAP Help nêu restriction theo material-availability/transportation-scheduling dates so với selection date. Nguồn: [SAP Help – Creating Outbound Deliveries with Order Reference](https://help.sap.com/docs/PRODUCT_ID/aff0b3f5f46c42a2b2c0fabfc233bab2/1ba4bf53f106b44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2602.500).

Ghi cả:

~~~text
Selection shipping point:
Selection date:
Source schedule deadlines:
Relevant open quantity:
Selected items:
Excluded items and log reason:
~~~

Thay selection date để chẩn đoán due-list là khác với thay actual posting date. Không backdate PGI chỉ để làm một test pass.

### 7.5. Nhiều schedule lines

Nếu item30EA có:

-20EA due17/12.
-10EA due20/12.

Selection17/12 không mặc định lấy30. Cần actual confirmed/open relevant quantities và partial-delivery policy.

Ghi schedule identities và eligible portions. Không chỉ chụp item total30 rồi báo delivery20 thiếu10.

### 7.6. Calendar và timezone

Test cần ghi:

- Shipping point working calendar/time.
- Route/carrier calendar nếu áp dụng.
- System/user/business timezone.
- Date-only hay time-specific fields.
- Rounding/buffer times.
- Cutoff selection.

Không áp một giả định “mỗi ngày24giờ, tuần7ngày” vào system có ca làm việc. Trong case tính toán dưới đây, giả định này chỉ phục vụ expected example.

### 7.7. Requested vs confirmed và late arrival

Nếu forward scheduling làm confirmed date muộn hơn requested, ghi chênh lệch và business communication/approval theo scope. Không sửa requested date thành confirmed date để xóa dấu trễ.

Khi đo actual on-time delivery, dùng customer-approved promise và actual receipt evidence theo KPI definition; ERP message arrival time là measure khác.

Bài không xây KPI giao nhận hoàn chỉnh, nhưng yêu cầu giữ đúng meaning của dates trong trace.

## 8. Kiểm blocks, completeness và partial/complete agreements

### 8.1. Một item không vào delivery có nhiều nguyên nhân

| Lớp | Ví dụ cần kiểm |
|---|---|
| Source relevance | Item/schedule không delivery relevant |
| Due/open | Chưa tới date hoặc không còn open quantity |
| Organization | Wrong shipping point |
| Data | Thiếu plant/partner/shipping data |
| Availability | Quantity chưa confirm/không đủ theo setup |
| Blocks | Delivery/credit/commercial controls |
| Agreement | Complete delivery, partial limits/delivery group |
| Copy controls | Requirement không đạt |
| Status | Rejection, already delivered, active downstream |
| Technical | Error/log/integration/authorization |

Không dùng “không tìm thấy do lỗi hệ thống” trước khi loại trừ actual filters và eligibility.

### 8.2. Delivery block ở các cấp

Ghi cấp block:

- Header.
- Item theo UI/process.
- Schedule line.
- Master/source block nếu có.
- Delivery/warehouse execution block riêng.

Với LE/SD setup được tài liệu mô tả, header delivery block cần association với relevant delivery type, còn schedule-line block có behavior riêng. Nguồn: [SAP Help – Blocking Sales Orders](https://help.sap.com/docs/SAP_ERP/78e0627c34ef43879d72718e21ea517b/0865b65334e6b54ce10000000a174cb4.html).

Không kiểm bằng text reason một mình. Xác minh block code, cấp, configuration applicability và actual gate.

### 8.3. Block quantity confirmation có thể khác block delivery

Một block có thể ảnh hưởng confirmation theo controls. Khi gỡ block, cần đọc actual availability/reconfirmation, không giả định quantities cũ vẫn giữ nguyên.

Không tắt quantity-confirmation blocking để “giữ ATP” nếu policy muốn hold. Đọc approved design và test đúng behavior.

### 8.4. Credit block không phải delivery-block field

Credit decision có workflow/authority riêng. Xóa delivery block thủ công không thay credit approval. Sau release credit, delivery vẫn có thể bị giữ bởi incompletion hoặc operational block khác.

Test phải chỉ ra relevant gate trước/sau action. Không kết luận credit release fail khi UI đang hiển thị một delivery hold độc lập.

### 8.5. Billing block không tự nghĩa cấm picking

Billing block nhắm tới billing scope; không tự giả định nó chặn mọi delivery/picking/PGI. Một implementation có workflow bổ sung có thể làm khác, nhưng phải có design evidence.

Trong test chỉ kiểm billing block, không dùng nó làm expected guarantee rằng hàng không rời kho.

### 8.6. Incompletion khác block do người dùng đặt

Incompletion có thể do thiếu required fields và có status groups ảnh hưởng các bước. Ghi exact missing field/message và affected step.

Không thêm giá trị giả để xóa incompletion. Nếu master data thiếu, sửa theo owner; nếu field không khả dụng trong app, dùng related authorized app hoặc ghi blocker.

### 8.7. Partial delivery và complete delivery

Một test phải nói rõ:

~~~text
Partial delivery allowed:
Complete delivery required:
Maximum deliveries/other agreements:
Relevant delivery group:
Confirmed quantity/dates:
Attempted delivery quantity:
Expected reaction:
~~~

Nếu customer yêu cầu complete delivery, tạo partial một phần có thể trái policy dù hệ thống mặc định cho phép. Nếu policy cho partial, đừng đổi order quantity để làm remainder biến mất.

### 8.8. Remainder là nghĩa vụ cần theo dõi

Ví dụ order24EA, PGI22EA hợp lệ sau shortage correction thì còn2EA chưa fulfillment theo baseline. Đừng coi order fully completed vì current delivery đã post đủ22.

Cần phân biệt:

- Delivery quantity ban đầu24.
- Picked22.
- Revised delivery quantity22 theo supported approved action.
- PGI22.
- Source remaining2.

Nếu system policy không cho revise/partial, expected là giữ gate; không tự post22 trên delivery24.

### 8.9. Không gỡ block để thử đường đi

Nếu đang diagnosis một blocked order, có thể đọc logs/config và chuẩn bị test case riêng. Không cần gỡ block trên chứng từ thật để xem PGI có chạy không.

Khi test release được giao, dùng authorized role, ghi approval/reason, action và saved readback. Không biến “field editable” thành authorization.

## 9. Delivery split và order combination

### 9.1. Một order không luôn bằng một delivery

Một order có items khác ship-to, shipping point, route/date hoặc header-relevant criteria có thể bị tách theo design. Không coi delivery count>1 tự là duplicate.

Ngược lại, nhiều orders có cùng shipping criteria và được phép combination có thể vào một delivery trong relevant process. Nguồn: [SAP Help – Creating Outbound Deliveries](https://help.sap.com/docs/SAP_ERP_SPV/072e1e902dfa4546970c7966a47c42da/c81fbf53f106b44ce10000000a174cb4.html).

Phải đọc actual split criteria/copy logic và source-to-target item links.

### 9.2. Shipping point là ranh giới quan trọng

Nếu order có:

- Item10 shipping pointSP-A.
- Item20 shipping pointSP-B.

Expected trong baseline normal shipping là xử lý separate deliveries theo respective shipping points. Cùng customer không xóa khác biệt này.

Không sửa SP-B thànhSP-A chỉ để có một delivery nếu không có operational/configuration căn cứ.

### 9.3. Same ship-to BP chưa đủ

Actual address, route, dates hoặc other header data có thể khác. Nếu cần combine, kiểm toàn bộ required criteria, not just customer number.

Không overwrite dữ liệu delivery header bằng giá trị của item đầu để ép combine các destinations khác nhau.

### 9.4. Order-combination permission

Nếu multi-order combination in scope, kiểm actual customer/source permissions và config. Việc cùng ship-to và ngày không tự bảo đảm combine.

Test nên có:

- Case đủ điều kiện combine.
- Case chỉ đổi một split criterion.
- Total quantities/source references.
- No lost/duplicated item.
- Explanation của delivery count.

### 9.5. Created split khác duplicate

| Split hợp lệ | Duplicate effect |
|---|---|
| Source portions khác nhau | Cùng source portion bị xử lý lặp ngoài ý định |
| Total quantity reconcile | Total vượt intended/open quantity |
| Criteria có căn cứ | Không có business reason hoặc source allocation |
| Mỗi delivery có correct own header | Hai deliveries tranh cùng obligation |

Không xóa delivery thứ hai chỉ vì expected ban đầu là một; trước hết tìm xem nó chứa phần nào.

### 9.6. Subsequent split trước PGI

SAP có optional Split Outbound Delivery step để tách items/quantities từ delivery đã picking trước goods issue, theo scope/profile. Nguồn: [SAP Help – Split Outbound Delivery, Optional](https://help.sap.com/docs/s4hana-cloud-best-practices/sell-from-stock-bd9-kr/split-outbound-delivery-optional).

Không áp một sample profile cho mọi tenant. Khi dùng:

- Kiểm before-state.
- Split quantities.
- Picking/packing/tasks transferred.
- New/old source references.
- Total quantity unchanged.
- No PGI duplicated.
- Integration/transport assignments reconciled.

Sau PGI, không dùng split trước-PGI như cách thay thế goods-issue reversal/correction.

### 9.7. Billing split khác delivery split

Một delivery có thể dẫn đến billing behavior riêng; một invoice gộp nhiều deliveries không làm chúng thành một delivery.

Bài tập này ưu tiên delivery header/item/gates. Nếu scope mở rộng billing, giữ separate test criteria và source linkage. Không dùng invoice count để chứng minh delivery split đúng.

## 10. Ca chính A: xác minh type/category, dates và picking gate

### 10.1. Baseline tự chứa

~~~text
Test reference: OUT-A
Source order label: SO-OUT-A
Plant: P-A
Shipping point expected: SP-A
Ship-to: SHIP-A, một địa chỉ đã xác nhận
Shipping condition: STD-A
Route: R-A
Warehouse mode: IM/basic shipping, không WM/EWM tasks
Execution: NOT RUN
~~~

Các mã sau là nhãn configuration giả định:

| Cấp | Nhãn | Behavior đã giả định cho case |
|---|---|---|
| Source sales type | ZSO-A | Đề xuất delivery type ZDL-A |
| Delivery type | ZDL-A | Standard customer outbound của bài |
| Stock order/delivery category | ZST-A | Normal stock, picking required |
| Text category | ZTX-A | Relevant để copy text, không picking/stock movement |
| Schedule category | ZSC-A | Delivery relevant, actual GI mapping được owner xác nhận |

Không yêu cầu tenant tạo các mã này. Khi chạy, map sang actual configured codes có behavior tương đương.

### 10.2. Items và stock

| Source item | Material/loại | Order quantity | Opening stock | Unit gross weight | Expected delivery role |
|---|---|---:|---:|---:|---|
| 10 | MAT-A, stock | 24 EA | 100 EA | 2 KG/EA | Pick/issue24 |
| 20 | MAT-B, stock | 12 EA | 50 EA | 3 KG/EA | Pick/issue12 |
| 30 | Text: hướng dẫn nhận hàng | Không quantity vật lý để cộng | Không áp dụng | Không áp dụng | Copy text |

Giả định:

- Base/sales UoM đều EA, không conversion.
- Stock đủ, unrestricted, no other transactions/demands.
- Hai stock items cùng plant/shipping point/ship-to/route và relevant dates.
- No blocks/incompletion trong baseline.
- Partial delivery được phép khi branch riêng có shortage correction.
- Không batch/serial/mandatory HU/packing.
- Storage-condition inputs được cấu hình để lấy S-A cho MAT-A và S-B cho MAT-B.
- Cả hai storage locations thuộc correct plant và có đủ stock.
- Source-to-delivery copy requirements đạt.
- Không custom split ngoài criteria đã nêu.
- Không test billing/payments trong ca chính.

### 10.3. Shipping-point inputs

| Item | Plant | Loading group | Actual shipping condition | Expected shipping point |
|---|---|---|---|---|
| 10 | P-A | LG-A | STD-A | SP-A |
| 20 | P-A | LG-A | STD-A | SP-A |

Condition STD-A là actual document value sau determination. Trong case, không có document-type override và selected customer source cho STD-A đã được xác nhận.

Nếu actual item20 có loading group khác dẫn đếnSP-B, đó là input/configuration variant khác; không dùng expected one-delivery result của baseline.

### 10.4. Scheduling assumptions

Ngày yêu cầu khách nhận:22/12/2026.

Để tính tay đơn giản:

- Mỗi ngày đều là working day.
- Duration tính theo trọn ngày, không hours/time zones/rounding/buffers.
- Transit time2ngày.
- Loading time1ngày.
- Pick/pack time1ngày.
- Transportation lead time2ngày.
- Cả hai stock items có cùng các durations và availability đủ.
- Đây là test arithmetic, không mô tả calendar thực tế của tenant.

### 10.5. Backward calculation

~~~text
Requested arrival22/12
Minus transit2days
→ Planned GI20/12

Planned GI20/12
Minus loading1day
→ Loading19/12

Loading19/12
Minus pick/pack1day
→ Material availability18/12

Loading19/12
Minus transport lead2days
→ Transportation scheduling17/12

Earliest of18/12 and17/12
→ Due-for-shipping basis17/12
~~~

Do tổ chức vận tải phải bắt đầu sớm hơn picking, delivery có thể cần được tạo từ17/12 theo assumptions. Không lấy22/12 làm ngày bắt đầu mọi hoạt động.

### 10.6. Selection boundary

| Selection | Expected date eligibility của case |
|---|---|
|16/12/2026, SP-A | Chưa due theo các deadlines đã định |
|17/12/2026, SP-A | Đạt date criterion |
|18/12/2026, SP-A | Đạt date criterion |
|17/12/2026, SP-B | Không thuộc đúng shipping point |

“Đạt date criterion” không tự đủ tạo delivery nếu có block hoặc requirements khác. Baseline đã giả định chúng đạt; negative branches sẽ thay từng điều kiện riêng.

Nếu actual system dùng khác calendar/durations, expected dates phải được tính lại theo actual inputs; không sửa lịch để làm đúng bảng.

### 10.7. A-01 — Đọc source trước creation

Evidence cần có:

~~~text
SO-OUT-A actual key:
Header type and partners:
Items10/20/30:
Actual order item categories:
Actual schedule categories:
Quantity24/12:
Shipping point SP-A:
Route R-A:
Relevant dates:
No relevant blocks/incompletion:
Existing deliveries/open quantities:
Copy controls allowed:
~~~

Không tạo delivery thứ hai khi source đã có một delivery active cho toàn bộ quantities mà chưa kiểm open portion.

### 10.8. A-02 — Tạo delivery tại đúng selection

Theo baseline, create with order reference, shipping pointSP-A và selection17/12. Expected delivery label DEL-OUT-A có:

- Header type ZDL-A theo mapping thực tế.
- Shipping pointSP-A.
- Ship-toSHIP-A và đúng địa chỉ.
- RouteR-A.
- Stock items24EA/12EA.
- Text line được copy theo requirement.
- Storage locations S-A/S-B được xác định đúng.
- Source links về SO-OUT-A/items.
- Picking chưa complete trước thực hiện.
- PGI chưa posted.

Một delivery có thể chứa36EA product units vì cả hai materials cùng EA, nhưng vẫn nên reconcile từng material. Không cộng text quantity nếu UI dùng placeholder.

### 10.9. A-03 — Kiểm weight

~~~text
MAT-A24 × 2KG = 48KG
MAT-B12 × 3KG = 36KG
Product gross-weight control = 84KG
~~~

Giả định unit weights của case đã là relevant gross-product weights, không có thêm tare/packing. Actual shipment weight có HU/packaging phải kiểm riêng nếu scope bật.

Weight84KG không tự chứng minh đã có xe đủ tải hoặc route được redetermine đúng. Đó là input/control cho step tương ứng.

### 10.10. A-04 — Kiểm header/item/schedule cùng nhau

| Check | Expected |
|---|---|
| Delivery type | Actual code mapped to ZDL-A |
| Source relationship | Allowed ZSO-A→ZDL-A |
| Stock item categories | Picking required/storage required |
| Text item category | Không picking/stock movement |
| Source schedules | Relevant/due/open |
| Shipping data | SP-A/SHIP-A/R-A |
| Storage location | Item10 S-A; item20 S-B |
| Stock quantities |24EA và12EA |
| Text | Nội dung nhận hàng đúng |

Nếu text không copy, investigate relevance/copy path. Không tạo một stock item giả có material để đưa text vào delivery.

### 10.11. A-05 — Picking hoàn tất

Thực hiện physical test process theo quyền được giao:

~~~text
Delivery item10 quantity24, picked24
Delivery item20 quantity12, picked12
Text item: picking not relevant
~~~

Expected relevant picking statuses complete sau save/readback. Đừng nhập picked quantity cho text để làm header status thay đổi.

SAP Best Practices có bước basic picking mà trạng thái hoàn tất dựa trên picked quantity so với delivery quantity; quantity deviations phải xử lý bằng supported process. Nguồn: [SAP Help – Process Picking for Outbound Delivery](https://help.sap.com/docs/SAP_S4HANA_CLOUD_BEST_PRACTICES/a12f5cbb5399b36085490b6beda9b337/c1e0518ee7654d99abb9a0a68d5b6269.html).

Trong ca chưa thực thi, không tự chuyển evidence status thành PASS.

### 10.12. A-06 — Kiểm PGI readiness hoặc post trong scope

Trước PGI, kiểm:

- Relevant picking complete.
- Correct plant/storage locations.
- Stock available đúng type.
- Source/delivery quantities correct.
- No relevant blocks/incompletion.
- Batch/serial/packing N/A theo baseline.
- Actual goods-movement mapping và dates hợp lệ.
- Period/authorization/financial setup đủ cho test.

Nếu bài chỉ được giao readiness review, dừng ở “đủ evidence cho relevant prerequisites đã kiểm”; không post thật.

Nếu PGI được giao và thực hiện, đọc material/accounting documents theo actual process. Không dùng ready-for-GI worklist làm bằng chứng GI đã posted.

### 10.13. Expected stock sau PGI của baseline

~~~text
MAT-A100 - 24 = 76EA
MAT-B50 - 12 = 38EA
~~~

Text không làm stock thay đổi.

Cần actual stock/material-document evidence; delivery creation hoặc picking không tự chứng minh posted inventory reduction.

Bài không cho unit costs nên không tính FI amount. Không tự điền giá vốn để làm journal table trông đầy đủ.

### 10.14. Branch A-SHORT — Reset rồi chỉ pick22/24

Đây là branch độc lập, reset baseline trước thử:

- Item10 delivery24, physical picked22.
- Item20 delivery12, picked12.
- Không assumptions mới về stock shortage root cause.
- Partial correction allowed only theo approved process.

Expected trước correction:

- Item10 chưa picked đủ theo delivery24.
- Không báo toàn bộ relevant picking hoàn tất.
- PGI gate theo configured picking requirement cần được kiểm.
- Không thay picked22 thành24 khi chỉ có22.

Hai cách xử lý có căn cứ tùy nghiệp vụ:

1. Bổ sung đúng2EA rồi pick complete24.
2. Nếu authorized shortage/partial process cho phép, sửa delivery quantity22 bằng supported action và giữ2EA source remainder.

Không chọn cách2 chỉ để làm test qua khi khách yêu cầu complete delivery.

### 10.15. A-SHORT sau approved quantity reduction

Giả định branch chọn delivery22/12 và PGI hợp lệ:

~~~text
MAT-A actual issue22
MAT-B actual issue12
MAT-A ending stock78
MAT-B ending stock38

Source item10 ordered24
Issued22
Remaining2EA
~~~

Weight control sau revision:

~~~text
22 × 2KG + 12 × 3KG = 44 + 36 = 80KG
~~~

Không báo DEL completed đồng nghĩa SO hoàn tất24EA. Hai units còn mở cần owner/action.

### 10.16. Branch A-SPLIT — Reset rồi item20 có SP-B

Dữ kiện thay duy nhất để kiểm shipping-point split:

- Item10 SP-A.
- Item20 SP-B do approved inputs/config.
- Cùng customer/address.
- Các điều kiện khác đủ.

Expected:

- Khi xử lýSP-A, chỉ relevant stock item10 cùng eligible text handling theo design.
- Item20 cần delivery xử lý bởiSP-B.
- Không tạo một delivery header vừaSP-A vừaSP-B.
- Total stock quantities vẫn24 và12.
- Không sửa item20 vềSP-A chỉ để giữ delivery count1.

Text-copy behavior tới một hoặc nhiều deliveries cần actual design. Không dùng text line để suy physical quantity split.

### 10.17. Branch A-BLOCK — Reset rồi thêm effective hold

Thêm một delivery block code được approved test configuration xác nhận có hiệu lực cho target type/cấp đang thử.

Expected:

- Relevant creation/processing gate bị giữ theo scope block.
- Reason/log đúng.
- Source quantities/stock không bị xóa.
- Người test không tự gỡ ngoài authorization.
- Sau authorized removal, re-evaluate eligibility và đọc saved result.

Nếu block chỉ áp một schedule, không mặc định mọi items đều blocked. Nếu header block không mapped cho target type, test phải ghi control gap so với requirement, không PASS vì text code hiện trên header.

### 10.18. Kết luận expected của A

> Baseline OUT-A cần đúng delivery type/copy relationship, stock categories picking required, text không picking và đúng shipping data. Theo calendar giả định, due basis17/12 dù arrival22/12. Delivery quantities24/12 có product-weight control84KG; sau authorized full PGI expected stocks76/38. Branch shortage/split/block là các test độc lập và không thay số baseline. Chưa có actual SAP execution.

## 11. Trình tự kiểm tra trong môi trường thật

### 11.1. Bước1 — Xác định câu hỏi

Ví dụ:

- Vì sao item20 không vào delivery?
- Vì sao hệ thống chọn type khác?
- Vì sao stock item không bắt picking?
- Vì sao một order tách hai deliveries?
- Vì sao picked đủ nhưng PGI vẫn lỗi?
- Vì sao gỡ credit block rồi delivery vẫn không tạo?

Mỗi câu hỏi cần source/document/time cụ thể. Không bắt đầu bằng “kiểm hết shipping configuration”.

### 11.2. Bước2 — Chụp current state

Lưu:

- Source order/item/schedules.
- Existing delivery/item keys.
- Current quantities/statuses.
- Header/item shipping data.
- Blocks/incompletion.
- Relevant log/message.
- Timestamp và filters/authorization.

Không mutate trước khi biết hiện trạng, đặc biệt khi delivery đã được picking/PGI hoặc có warehouse integration.

### 11.3. Bước3 — Đọc actual controls

Map requirement sang controls:

| Requirement | Evidence |
|---|---|
| Chỉ dùng đúng type | Source proposal + allowed copy |
| Normal goods phải pick | Delivery item category + actual status |
| Text được giao kèm | Relevance/copy mapping + content |
| Chọn đúng nơi shipping | Inputs + actual shipping point |
| Không giao trước eligibility | Schedules/due selection + log |
| Hold effective | Code/level/type association + gate |
| Split đúng | Different header criteria + item links |
| PGI đúng stock | Movement context + location/quantity |

Một lỗi có thể nằm ở master data, source document, config hoặc process state. Đọc đủ để phân loại.

### 11.4. Bước4 — Reproduce trong scope

Nếu chỉ được đọc, tạo expected analysis và owner recommendation. Nếu được test mutation trong sandbox, thay một biến mỗi lần và ghi before/after.

Không thử đổi delivery type, route, shipping point và dates đồng thời rồi kết luận một setting cụ thể là nguyên nhân.

### 11.5. Bước5 — Đọc creation/processing logs

SAP Help hướng dẫn delivery processing có error logs khi schedule/item bị loại hoặc thiếu availability; no documents found cần được đọc cùng selection criteria. Nguồn: [SAP Help – Working with Outbound Deliveries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/7e1bbf53d25ab64ce10000000a174cb4.html).

Ghi nguyên message có ích, source item và action time. Không chỉ chụp “0 documents created” rồi báo general failure.

### 11.6. Bước6 — Saved readback

Sau action quan trọng, mở lại document:

- Type/category vẫn đúng.
- Header/item fields đúng.
- Quantities/statuses correct.
- Source relationships còn đúng.
- No duplicate deliveries/PGIs.
- Logs/action outcome clear.
- Stock/accounting effect nếu execution đã post.

Một value nhập được nhưng save fail không phải result đã áp dụng.

### 11.7. Bước7 — Phân quyền và app capability

SAP có feature comparison cho các outbound-delivery apps; khả năng picking, batch/serial, document flow và PGI khác nhau giữa apps. Nguồn: [SAP Help – Feature Comparison for Outbound Deliveries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/aff0b3f5f46c42a2b2c0fabfc233bab2/2e378508a6ce43b9b712cd2d43167044.html).

Không kết luận “SAP không hỗ trợ” vì một app không có function. Dùng related authorized app hoặc ghi đúng capability limitation.

Không tự cấp thêm quyền hoặc đổi item controls để làm nút xuất hiện.

### 11.8. Bước8 — Viết kết luận theo evidence

~~~text
Document/source:
As-of time:
Expected type/category:
Actual type/category:
Relevant shipping conditions:
Eligibility:
Block/completeness:
Picking/storage/other gates:
Variance:
Proven cause or hypothesis:
Owner:
Next action:
Retest criterion:
Execution status:
~~~

Nếu chỉ chứng minh shipping-point filter sai, kết luận vào filter; không chỉnh configuration toàn bộ.

## 12. Chẩn đoán và sửa đúng lớp

### 12.1. Sai delivery type

Kiểm source order type, manual predefinition, allowed copy, custom determination và actual history.

Nếu config đúng nhưng người tạo chọn allowed alternative không đúng business case, đó có thể là process/authorization design issue. Không xóa alternative dùng cho process khác mà chưa đánh giá phạm vi.

### 12.2. Sai delivery item category

Kiểm source item/category, reference/no-reference, usage và special subitem processing nếu có. Nếu stock material xác định thành text-like behavior, xác minh controls chứ không sửa picked quantity bằng tay.

Không coi cùng material number ở hai contexts sẽ luôn cùng category.

### 12.3. Không có item trong due list

Thứ tự kiểm hữu ích:

1. Correct source/open quantity.
2. Relevance.
3. Shipping point filter.
4. Material-availability/transport dates và selection date.
5. Blocks/incompletion/rejection.
6. Confirmed/available quantity và partial agreement.
7. Copy requirement.
8. Authorization/log/technical status.

Không đổi requested delivery date trước khi hiểu due-date computation.

### 12.4. Delivery tạo được nhưng storage location trống

Kiểm whether automatic determination expected, delivery-type rule, item-category flags, material storage condition, shipping point/plant assignments và manual process.

Nếu storage location mandatory cho picking mà chưa xác định, creation có thể chưa nghĩa PGI-ready. Thu actual message/stage.

Không điền location có stock bất kỳ nếu không thuộc nguồn nghiệp vụ hoặc làm sai warehouse responsibility.

### 12.5. Picked đủ nhưng PGI không được

Kiểm:

- Batch/serial.
- Packing/HU.
- Warehouse distribution/task status.
- Stock/type/location.
- Blocks/incompletion.
- Movement mapping.
- Posting date/period.
- Authorization/account determination.
- Current GI status để tránh post lại.

Picking complete là một prerequisite, không phải mọi prerequisite.

### 12.6. PGI đã có nhưng UI không trả kết quả

Nếu timeout:

1. Tìm material/document flow và GI status.
2. Match đúng delivery/item.
3. Đọc stock/accounting effect.
4. Kiểm message status.
5. Chỉ retry phần còn thiếu bằng supported action.

Không post lại hoặc tạo delivery mới để thay response bị mất. Message retry có thể nhiều records nhưng intended stock issue chỉ một lần.

### 12.7. Split không như dự kiến

So header-relevant fields theo từng source item: shipping point, actual recipient/address, route/date và configured split rules/custom routines.

Nếu expected combine nhưng actual split, lưu differences. Nếu system combine nhưng destinations khác, đó là data-transfer/control concern cần owner xử lý trước giao.

Không quyết định đúng/sai từ delivery count một mình.

### 12.8. Block hiện nhưng không chặn

Đọc level, type assignment, code criteria, process action và source/target state. Có thể block chỉ nhắm billing hoặc quantity confirmation, không action đang test.

Báo cáo phải nêu:

~~~text
Block expected to stop:
Configured block scope:
Actual action performed:
Actual result:
Evidence:
Gap:
~~~

Không đổi block code sang loại khác chỉ để screen đỏ nếu chưa có policy.

### 12.9. Text item làm header status lạ

Xác minh text picking/GI/billing relevance và status aggregation. Một text line không có physical quantity không cần invented picking. Nếu header overall status khác expected, đọc relevant item statuses.

Không cộng text placeholder quantity vào total EA.

### 12.10. Owner/action matrix

| Evidence/root cause | Owner thường cần |
|---|---|
| Wrong source partner/date | Sales order owner |
| Missing loading/transport/storage groups | Material/master-data owner |
| Wrong shipping condition source | SD/master-data/configuration owner |
| Wrong type/copy/category control | SD/LE configuration owner |
| Warehouse tasks/picking mismatch | Warehouse operations/integration |
| Credit decision | Credit owner |
| Route/planning data | Shipping/transport owner |
| GI accounting/period issue | FI/MM configuration/accounting owner |
| Interface duplicate/feedback | Integration owner |
| Filter/authorization | User/admin owner theo scope |

Không dùng configuration change để che một physical picking issue. Không dùng manual data change để làm log mất dấu nguyên nhân.

### 12.11. Retest sau correction

Retest failed checkpoint và dependencies có thể bị ảnh hưởng:

- Type/copy change: source references, item controls, status và downstream gate.
- Shipping-point mapping: determination, due selection, route/storage/warehouse context.
- Item picking flag: stock và text cases, completion/PGI gate.
- Block mapping: effective/removed cases theo đúng type/cấp.
- Date/calendar change: before/on/after boundary và confirmed schedule.
- Split rule: eligible combine và one-field difference.
- Duplicate control: original event và replay.

Không đánh dấu PASS khi mới sửa configuration; actual retest/readback vẫn cần.

## 13. Bộ kiểm thử và tiêu chí nghiệm thu

### 13.1. Happy path

| Test | Input/assumption | Expected |
|---|---|---|
| HP-01 | Source type/item/schedules đúng | Delivery type/category đúng mapping |
| HP-02 | Due17/12, selection17/12, SP-A | Relevant items được chọn nếu gates khác đạt |
| HP-03 | Stock24/12 và text | Stock picking required; text không picking |
| HP-04 | Storage inputs đủ | S-A/S-B được xác định đúng |
| HP-05 | Pick24/12 | Relevant picking complete sau save |
| HP-06 nếu PGI in scope | Các prerequisites đạt | One goods issue, correct quantities/locations |
| HP-07 | Readback | Type/category/source/status/effects khớp |

Trong tài liệu, tất cả execution là NOT RUN. Bảng chỉ đưa expected tests.

### 13.2. Boundary của ngày

Dùng cùng source/customer/material và chỉ thay selection date:

- Trước due.
- Đúng due.
- Sau due.
- Sai shipping point tại đúng date.

Expected “no item” trước due không phải failure nếu đúng design. Expected “item due” không bảo đảm create khi separate block đang active.

Không làm date-only test bằng cách thêm time giả vào UI không có trường time.

### 13.3. Negative về controls

| Test | Thay đổi có kiểm soát | Expected cần chứng minh |
|---|---|---|
| NG-TYPE | Chọn target type không allowed | Message/control ngăn copy hoặc kết quả đúng policy |
| NG-ITEM | Material/source determination khác | Actual category/relevance được giải thích |
| NG-BLOCK | Effective block trên relevant scope | Correct gate bị giữ |
| NG-PICK | Delivery24, picked22 | Không coi picked complete24 |
| NG-SLOC | Missing required location | Required-data/gate phản ánh đúng |
| NG-SPLIT | SP-A vsSP-B | Separate delivery responsibility |
| NG-TEXT | Text line | Không tạo stock/picking requirement sai |
| NG-DUP | Replay sau timeout | One intended delivery/PGI effect |
| NG-AUTH | User không đủ quyền | Không tự release/change/post ngoài quyền |
| NG-PERIOD | Controlled posting issue nếu được giao | Error ở đúng lớp, không duplicate post |

Không cố tạo lỗi bằng cách thay production configuration. Dùng test setup do owner chuẩn bị.

### 13.4. Complete-delivery test

Case độc lập:

- Item10 requested24.
- Only22 available/picked.
- Complete-delivery requirement active và được cấu hình enforce theo test design.

Expected là không silently giao22 như full24. Actual gate/message/status phải được ghi. Nếu process cho phép authorized exception, ghi approval/action riêng; đừng đổi requirement sau thất bại mà không lưu history.

Partial allowed test là case khác, không dùng cùng expected control.

### 13.5. Text và free-of-charge test

Text:

- Có thể cần copy để truyền hướng dẫn.
- Không physical stock effect trong baseline.
- Không picked quantity để cộng.

Free-of-charge goods:

- Sales amount có thể0 theo design.
- Vẫn có physical quantity, stock/picking/PGI nếu item được thiết kế như vậy.
- Không được loại khỏi delivery chỉ vì amount0.

Hai loại này không thay thế nhau. Test phải nhìn category/controls, không chỉ net value.

### 13.6. Batch split test nếu in scope

Định nghĩa trước:

~~~text
Parent intended quantity:
Child batch quantities:
Relevant stock:
Picking/status level:
Posting-relevant lines:
Expected total:
~~~

Ví dụ độc lập: parent10EA, batchA6EA, batchB4EA. Expected physical total10EA. Không cộng20EA bằng cách thêm parent10.

Giữ batch identity và quality/stock status. Không chọn batch khác để đi qua system error nếu không đáp ứng nghiệp vụ.

### 13.7. Route/redetermination test

Dùng một variation có căn cứ:

- Source routeR1.
- Delivery-type setting được xác nhận có redetermination.
- Inputs/weight group làm expected routeR2.
- No manual override.

Evidence phải chứng minh actual rule và inputs. Nếu actual delivery giữR1, không mặc định lỗi; kiểm redetermination setting và data trước.

Không dùng thay route để giải quyết thiếu shipping point hoặc wrong ship-to.

### 13.8. Order combination test

Chỉ khi actual scope có combination:

1. Hai orders cùng relevant header criteria và permission.
2. Expect combine theo design.
3. Reset.
4. Đổi một split criterion.
5. Expect separate theo design.
6. Reconcile source quantities và no duplication.

Delivery count không phải tiêu chí duy nhất. Chứng minh đúng identities/addresses và quantities trong từng target.

### 13.9. Warehouse-integration test

Nếu WM/EWM/3PL in scope, bổ sung:

- LE source delivery distributed đúng.
- Target document keys/mapping.
- Type/item/warehouse-process mappings.
- Task quantities/status.
- Picking/packing/GI feedback.
- Error/retry handling.
- No double PGI khi message được gửi lại.

Không dùng basic manual-picking case để tuyên bố warehouse integration PASS. Nếu thiếu environment/roles, ghi BLOCKED cho nhánh đó.

### 13.10. Acceptance matrix cuối

| Check | Điều kiện đạt |
|---|---|
| Identity | Đúng source/target/item/schedule và time |
| Delivery type | Đúng approved process và allowed copying relationship |
| Item categories | Normal/text/other controls đúng design |
| Relevance | Relevant schedule/item được xử lý đúng |
| Shipping conditions | Actual source/origin và document value được xác minh |
| Shipping point | Inputs/assignment/alternative đúng |
| Route | Copied/redetermined/manual result có căn cứ |
| Dates | Calendar/durations/selection giải thích được eligibility |
| Quantities | Ordered/open/delivery/picked/GI/remainder không trùng |
| Blocks | Effective scope và authorized removal có evidence |
| Storage | Correct location và determination/manual reason |
| Picking/other prerequisites | Actual status đúng, không giả quantity |
| Split/combine | Criteria và source portions reconcile |
| Posting nếu in scope | One intended stock/accounting effect |
| Readback | Saved document/results khớp |
| Scope reporting | PASS/FAIL/BLOCKED/NOT RUN/N/A dùng đúng |

Không đổi một row amount/quantity PASS thành toàn bộ case PASS nếu type/source/authority còn sai.

## 14. Bài tập tự thực hành

Làm phần đề trước phần đáp án. Các bài là cases độc lập, không thay baseline OUT-A và không cộng số liệu giữa các bài.

### 14.1. Bài1 — Ba cấp điều khiển

Dữ kiện:

- Source order type đề xuất standard outbound typeD1.
- Copy control cho phép source→D1.
- Item10 là stock item, schedule relevant cho delivery/own GI.
- Item20 là text item, configured copy vào delivery nhưng không picking.
- Actual delivery dùngD1.
- Item10 bị determined thành category không yêu cầu picking, trái approved design.

Yêu cầu:

1. Header type đúng đã đủ PASS chưa?
2. Cần kiểm các categories/controls nào?
3. Vì sao không nhập picked quantity bất kỳ để chữa?
4. Nêu expected text behavior.
5. Viết defect statement ngắn.

### 14.2. Bài2 — Due date từ scheduling

Giả định calendar7ngày, durations trọn ngày, không rounding:

- Customer arrival30/12/2026.
- Transit3ngày.
- Loading1ngày.
- Pick/pack2ngày.
- Transportation lead4ngày.

Yêu cầu:

1. Planned GI date.
2. Loading date.
3. Material-availability date.
4. Transportation-scheduling date.
5. Earliest due basis.
6. Selection21/12 và22/12 có đạt date criterion không?
7. Có được kết luận delivery chắc chắn tạo chỉ từ due calculation không?

### 14.3. Bài3 — Shipping-point split

Dữ kiện:

| Item | Qty | Plant | Loading group | Shipping condition | Result |
|---|---:|---|---|---|---|
|10 |15EA |P1 |LG1 |STD |SP1 |
|20 |10EA |P1 |LG2 |STD |SP2 |

Cùng ship-to/address/date, source open quantities đủ và no blocks.

Yêu cầu:

1. Có bắt buộc một delivery cho cả hai vì cùng plant/customer không?
2. Expected responsibility của mỗi delivery.
3. Điều gì phải kiểm nếu người dùng muốn đổiSP2 thànhSP1?
4. Evidence để phân biệt split hợp lệ với duplicate.
5. Tổng physical quantity của hai materials có thể dùng thế nào mà không làm mất item identity?

### 14.4. Bài4 — Short picking và remainder

Dữ kiện:

- Order20EA.
- Delivery20.
- Actual picked17.
- Partial delivery được approved; supported action giảm delivery quantity17.
- Source ordered20 giữ nguyên.
- PGI17 sau correction.
- Opening stock60, no other movements.

Yêu cầu:

1. Trước correction, picking17 có bằng required20 không?
2. Stock sau PGI.
3. Source remainder.
4. Có thể báo order completed20 không?
5. Nếu complete-delivery rule active thay vì partial allowed, có dùng cùng action mặc định không?

### 14.5. Bài5 — Text và stock cùng delivery

Dữ kiện:

- StockA8EA, weight2KG/EA.
- StockB6EA, weight5KG/EA.
- Text instruction line có UI placeholder quantity1 nhưng không physical logistics relevance.
- Packing/tare không nằm trong case.
- Stock items relevant for picking; text không picking.

Yêu cầu:

1. Product weight.
2. Physical product quantity theo material.
3. Có cộng placeholder text1 để báo15EA không?
4. Có yêu cầu picked1 cho text không?
5. Những evidence nào xác nhận behavior text đúng?

### 14.6. Bài6 — Block có text nhưng không effective

Dữ kiện:

- Header source có delivery blockB1.
- Test requirement muốn chặn delivery typeD2.
- Actual configuration không gánB1 choD2 trong relevant LE control.
- Schedule lines không có block.
- Due/stock/other requirements đạt.
- Delivery vẫn tạo được.

Yêu cầu:

1. Vì sao chỉ nhìnB1 trên header không đủ?
2. Test expected control đã đạt chưa?
3. Cần owner kiểm/sửa lớp nào?
4. Có gỡB1 rồi đặt một code khác để báo PASS được không?
5. Retest tối thiểu sau approved correction.

### 14.7. Bài7 — Timeout sau PGI

Dữ kiện:

- DeliveryQ7 quantity10EA.
- User nhấn PGI, UI timeout.
- GI status sau mở lại là posted.
- Material document liên kếtQ7 ghi issue10EA đúng location.
- Stock đã giảm10.
- Chưa có evidence duplicate issue.
- User định tạoQ7B và PGI10 lần nữa để có thông báo success.

Yêu cầu:

1. Actual business effect hiện có.
2. Vì sao không tạoQ7B?
3. Cần thêm evidence nào theo scope?
4. Missing UI feedback khác failed stock posting thế nào?
5. Viết kết luận giới hạn.

## 15. Tự đối chiếu

### 15.1. Đáp án bài1

HeaderD1 đúng là một checkpoint, chưa đủ PASS. Stock item cần đúng delivery category/picking/storage controls và relevant schedule/movement context. Actual non-picking category trái design phải được điều tra determination/copy/source/configuration.

Không nhập quantity giả hoặc tắt requirement; điều đó không sửa category và có thể che missing warehouse control.

Text item phải copy đúng nội dung nhưng không tạo physical picking/stock movement trong baseline.

Defect mẫu:

> DeliveryD1 được tạo đúng header type nhưng source stock item10 nhận category không enforce picking theo approved design. Cần kiểm source-to-delivery category path và item controls; header success không đủ chứng minh readiness.

### 15.2. Đáp án bài2

~~~text
Arrival30/12 - transit3days = GI27/12
GI27/12 - loading1day = loading26/12
Loading26/12 - pick/pack2days = material availability24/12
Loading26/12 - transport lead4days = transportation scheduling22/12
Earliest due basis22/12
~~~

Selection21/12 chưa đạt date criterion;22/12 đạt trong assumptions.

Chưa chắc delivery tạo được vì còn shipping point, relevance, open/confirmed quantities, blocks, completeness và copying requirements. Actual calendars/times phải match assumptions trước so kết quả.

### 15.3. Đáp án bài3

Cùng plant/customer không đủ để gộp hai shipping points. Baseline normal outbound xử lý item10 quaSP1 và item20 quaSP2.

Nếu muốn đổi, kiểm allowed alternatives, physical responsibility, stock/warehouse/route/scheduling, source/downstream state và approval. Không đổi chỉ để có count1.

Split hợp lệ có source portions khác nhau, correct header per delivery và total15/10. Duplicate là same intended portion bị tạo/issue lặp ngoài design.

Có thể ghi total25EA vì cùng unitEA nhưng vẫn giữ material/item quantities15 và10; không dùng total25 thay item-level reconciliation.

### 15.4. Đáp án bài4

~~~text
Before correction17 ≠ 20, chưa pick đủ delivery20
After approved correction:
Delivery17, picked17, PGI17
Stock60 - 17 = 43EA
Order remainder20 - 17 = 3EA
~~~

Không báo order fulfilled20. Current delivery completed17 không xóa remaining3.

Nếu complete-delivery active, không mặc định dùng partial action; giữ gate hoặc authorized exception/correction theo approved process.

### 15.5. Đáp án bài5

~~~text
WeightA = 8 × 2 = 16KG
WeightB = 6 × 5 = 30KG
Product total46KG
~~~

Product quantities làA8EA vàB6EA. Có thể tổng14EA trong same-unit summary, nhưng không cộng text placeholder1 thành15EA.

Text không cần picked1. Evidence gồm actual item category/relevance, copied text content, picking status not relevant theo UI/setup và no physical goods-movement line cho text trong scope.

### 15.6. Đáp án bài6

B1 hiện trên header chỉ chứng minh field có value. Cần actual applicability đối vớiD2 và relevant gate. Theo dữ kiện, requirement chặnD2 chưa đạt.

SD/LE configuration owner cần kiểm approved block mapping/criteria và impacts. Không tự đổi code hoặc gỡ block rồi báo PASS.

Retest:

1. Same source/type/schedules với effectiveB1 sau correction.
2. Delivery action bị giữ đúng reason.
3. Authorized removal.
4. Relevant eligibility được đánh giá lại.
5. Creation/readback đúng.
6. Không unintentionally chặn type/process khác trong phạm vi ảnh hưởng đã xác định.

### 15.7. Đáp án bài7

Actual evidence cho thấy issue10EA đã posted một lần choQ7. TạoQ7B có thể gây thêm issue10 ngoài ý định, không sửa missing UI feedback.

Cần actual keys/date/source linkage, accounting document nếu applicable/in scope và message/correlation outcome để xử lý response issue. Đọc target trước retry.

Kết luận:

> Q7 có GI-posted status và linked material document issue10EA đúng location; stock đã giảm10 trong population đã kiểm. Chưa có evidence posting thất bại hoặc duplicate. Vấn đề còn lại là UI/message feedback; không tạo delivery/PGI mới để lấy success message.

## 16. Mẫu báo cáo và điểm hoàn tất

### 16.1. Mẫu hồ sơ

~~~text
Context:
- Requirement/test ID:
- Product/edition/release:
- System/client:
- Shipping/warehouse mode:
- Source order/item/schedule:
- Delivery/item:
- Timestamp/timezone:
- Execution scope:

Expected controls:
- Delivery type/source relationship:
- Order/delivery item categories:
- Schedule relevance/movement context:
- Picking/storage requirement:
- Shipping-condition source:
- Shipping point/route:
- Calendar/due dates:
- Blocks/completeness:
- Partial/split/combination:
- Batch/serial/packing if in scope:

Actual evidence:
- E01 Source data:
- E02 Configuration:
- E03 Master inputs:
- E04 Selection/log:
- E05 Saved delivery:
- E06 Picking/warehouse:
- E07 PGI/material/FI if executed:
- E08 Source remainder:
- E09 Readback/history:

Reconciliation:
- Ordered/open:
- Delivery:
- Picked:
- Posted GI:
- Remaining:
- Stock per material/location:
- Weight/UoM:
- Split/parent-child portions:
- Unexplained variances:

Conclusion:
- PASS/FAIL/BLOCKED/NOT RUN/N/A:
- Proven cause:
- Remaining hypothesis:
- Owner:
- Next action:
- Retest/closure criterion:
~~~

### 16.2. Tiêu chí đóng theo phạm vi

| Phạm vi được giao | Đóng khi |
|---|---|
| Configuration review | Actual type/category/controls và dependencies có evidence, gaps được ghi |
| Diagnosis | Reason của observed behavior được chứng minh hoặc narrowed với owner/action |
| Delivery creation test | Eligible sources, correct target và saved readback |
| Picking-readiness test | Relevant controls/status/quantity đúng, các missing prerequisites rõ |
| PGI test | Actual one-time stock/material/accounting effect theo scope |
| Split/combination test | Correct headers/source portions, total reconcile |
| Warehouse integration | Hai hệ thống/status/messages reconcile theo actual design |

Không dùng một document number để thay mọi row. Không báo “đã giao khách” khi mới có delivery created hoặc PGI mà chưa có receipt evidence.

### 16.3. Kết luận của bài

Delivery type, item category và điều kiện giao phải được kiểm cùng source schedules và current process state. Header đúng không bảo đảm stock item có picking controls đúng; item đúng không bảo đảm đã due; due không bảo đảm hết blocks; picking đủ không tự chứng minh mọi prerequisites của PGI.

Một hồ sơ đạt cần cho người khác lần theo đúng inputs, controls, eligibility, actual saved document và quantity effects. Trong các ca của bài, số liệu và behaviors là expected; chỉ chuyển sang executed PASS khi actual evidence đã có.
