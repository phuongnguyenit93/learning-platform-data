# Phân tích delivery split, partial delivery và số lượng còn mở

Một sales order có hai delivery chưa chắc bị lỗi split. Hai ngày xác nhận khác nhau có thể làm hàng được xử lý thành nhiều đợt; ship-to hoặc shipping point khác nhau có thể yêu cầu các chứng từ riêng. Ngược lại, một delivery được tạo đủ 100 EA chưa chứng minh 100 EA đã xuất kho: picking, goods issue và phản hồi từ hệ thống kho còn có trạng thái riêng.

Bài hướng dẫn phân tích **vì sao delivery bị tách, partial delivery có đúng thỏa thuận và phần quantity còn mở đang nằm ở đâu**. Trong SAP Functional, kết luận phải nối order, schedule lines, outbound delivery, warehouse execution và goods movements; không dừng ở số lượng delivery numbers hoặc một status “Complete”.

## 1. Mục tiêu và mô hình áp dụng

### 1.1. Kết quả cần đạt

Sau bài, người học có thể:

1. Phân biệt automatic delivery split, partial delivery và subsequent delivery split.
2. Tách delivery split khỏi batch split, HU split và tách chuyến vận tải.
3. Xác định split do dữ liệu, selection, customer agreement hay logic bổ sung.
4. Đọc complete/partial-delivery agreements, số lần cho phép và tolerances.
5. Đối chiếu order quantity, quantity trong deliveries, picked, goods-issued và quantity còn mở.
6. Xử lý thiếu hàng, giảm quantity, hủy delivery hoặc đảo goods issue theo đúng trạng thái.
7. Đối chiếu ERP với WM/EWM hoặc kho ngoài mà không tính trùng source/target copies.
8. Viết expected/actual, evidence và outcome cho từng checkpoint.

### 1.2. Phạm vi giải pháp

Bài dùng **SAP S/4HANA Sales và outbound delivery processing**. Main case giả định quản lý delivery và goods issue trong hệ thống tích hợp đơn giản; WM/EWM và kho ngoài là các extensions có điều kiện.

Phải ghi product, deployment, release, app/API và warehouse architecture trước khi chạy. Không dùng quy tắc SAP Business One, Business ByDesign hoặc một EWM process độc lập thay cho behavior ERP delivery của tenant.

Không có PRACTICE_CONTEXT riêng được cung cấp cho bài. Tình huống **OD214** dưới đây là dữ liệu học tập giả lập; không lấy mã, lịch hoặc balances của bài khác làm dữ kiện.

### 1.3. Phiếu chốt scope

~~~text
Environment/product/deployment/release:
Order/delivery types và item categories:
Company/sales area/plant/shipping point:
Customer/ship-to/route:
Availability/schedule-line context:
Complete/partial-delivery agreements:
Maximum partial deliveries và cách đếm:
Minimum quantity/under-overdelivery tolerances:
Order-combination permission:
Copying-control/split-relevant rules:
Warehouse execution: ERP/WM/EWM/kho ngoài:
Subsequent split capability/profile/status restrictions:
Quantity/UoM/conversion:
Delivery/GI/billing/cancellation scope:
Roles và timestamp/cutoff:
~~~

Thiếu capability hoặc dữ liệu không có nghĩa được tự sửa controls để một ca đi qua. Ghi assumptions và BLOCKED/NOT RUN cho bước phụ thuộc chưa chuẩn bị.

## 2. Các khái niệm dễ bị gọi chung là “split”

| Khái niệm | Đối tượng bị chia hoặc xử lý | Câu hỏi cần kiểm |
|---|---|---|
| Split khi tạo delivery | Các source items/schedule requirements không cùng grouping criteria | Vì sao tạo nhiều delivery headers? |
| Partial delivery | Chỉ một phần nhu cầu được giao ở một đợt hoặc theo policy cho phép | Còn phải giao tiếp hay được hoàn tất thiếu? |
| Subsequent outbound delivery split | Một delivery đã có được chia bằng chức năng được hỗ trợ | Original/remainder/new deliveries giữ đủ quantity và references không? |
| Batch split | Quantity item chia theo batches/subitems | Có tăng số delivery documents thật không? |
| HU split/repacking | Cấu trúc kiện/packing thay đổi | Tổng quantity/identity và assignments còn đúng không? |
| Freight-unit/transport split | Nhu cầu vận tải/chuyến/xe được chia | Delivery quantity/document đã đổi hay chỉ transport planning? |
| Delivery combination | Nhiều source orders/items cùng tạo một delivery | Có đủ permission và compatibility không? |

Một order có ba items và hai shipping points có thể tạo hai delivery documents dù từng item đều được giao đủ một lần. Đây không nhất thiết là partial fulfillment của mỗi item.

Một order item 100 EA giao 60 rồi 40 là partial deliveries theo thời gian, dù không có chức năng “split existing delivery” nào được gọi.

### 2.1. Split không tự là lỗi

Có ba kết quả khác nhau:

- **Split đúng thiết kế:** ship-to khác hoặc customer agreement yêu cầu.
- **Split không mong muốn do dữ liệu sai:** route hoặc effective partner bị nhập sai.
- **Split do logic bổ sung:** copy routine, warehouse criterion hoặc extension có chủ đích nhưng cần xác nhận.

Mục tiêu là giải thích reason và đối chiếu actual với requirement. Không gộp mọi split thành một defect hoặc cố ép một delivery bằng cách xóa dữ liệu logistics cần thiết.

### 2.2. Một xe không tương đương một delivery

Một vehicle/shipment/freight order có thể phục vụ nhiều deliveries tùy giải pháp. Một delivery cũng có thể cần xử lý split trước khi thực hiện bằng nhiều chuyến nếu process yêu cầu.

Không đổi ship-to hoặc shipping point chỉ để mỗi xe có đúng một delivery number. Chốt model ERP–warehouse–transport trước, rồi kiểm capacity và document assignments đúng scope.

### 2.3. Một delivery chưa là goods issue

Delivery là chứng từ tác nghiệp cho shipping. Quantity đã nằm trong delivery có thể làm order không còn eligible để tạo delivery trùng cho phần đó, trong khi stock vẫn chưa giảm vì chưa goods issue.

SAP mô tả outbound deliveries ban đầu có tính chất planning cho kho/vận tải; subsequent split xử lý nhu cầu chia nhỏ trước các bước tiếp theo theo status restrictions. [Subsequent Outbound Delivery Split — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c9b5e9de6e674fb99fff88d72c352291/d01abf53d25ab64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002).

Không báo hàng đã xuất chỉ vì delivery created hoặc packing list đã in.

## 3. Nhiều loại “số lượng còn mở”

Trước khi tính, phải nói mở **đối với action nào**.

| Measure chức năng | Ý nghĩa trong bài |
|---|---|
| Ordered quantity | Nhu cầu order có hiệu lực theo version |
| Confirmed quantity | Promise quantity/date của ATP/scheduling |
| Quantity đã gán delivery | Phần order đã nằm trong active deliveries theo source references |
| Chưa có delivery | Phần nhu cầu chưa được gán delivery, nếu còn relevant/eligible theo policy |
| Open delivery quantity | Quantity trong delivery còn cần xử lý kho/GI theo trạng thái |
| Picked quantity | Quantity đã xác nhận lấy theo execution model |
| Net goods-issued quantity | Quantity đã GI trừ reversals trong scope |
| Còn chưa GI của nhu cầu | Ordered/effective demand chưa có net GI, cần phân biệt với order completion |
| Billing-open quantity | Phần eligible cho billing còn chưa billed, theo billing relevance |

Các measure này không luôn là fields có tên giống hệt trong mọi API/report. Dùng định nghĩa supported của tenant và ghi business meaning.

### 3.1. Bridge đơn giản chỉ có hiệu lực dưới assumptions

Trong main OD214:

- Không có overdelivery, rejection, returns, underdelivery closure hoặc quantity conversion.
- Mọi order quantity cùng relevant cho delivery.
- Active delivery quantities không overlap.
- Net GI được nối đúng source items.
- Không có GI reversal tại main sequence.

Khi đó có thể dùng:

~~~text
Order quantity
= quantity đã gán active deliveries
+ quantity chưa có delivery.

Order quantity
= net GI
+ quantity trong active deliveries chưa GI
+ quantity chưa có delivery.
~~~

Đây là bridge chức năng cho fixture, không là công thức thay mọi SAP status. Khi có closure, cancellation, returns hoặc document transitions, phải mở rộng ledger và đọc status rules.

### 3.2. Eligible hôm nay khác tổng chưa tạo

Nếu order 100 đã có delivery 60, còn 40 chưa tạo nhưng due date của 40 ở tương lai, quantity due-list hôm nay có thể bằng 0.

Không kết luận 40 bị mất chỉ vì nó chưa nằm trong selection horizon. Giữ requested/confirmed dates, relevant scheduling dates và selection criteria.

### 3.3. Completion không luôn có nghĩa giao đủ số học

Một partial-delivery agreement, underdelivery tolerance hoặc authorized closure có thể làm item hoàn tất trong khi net GI nhỏ hơn original ordered quantity.

Khi đó cần ghi hai thông tin:

~~~text
Physical/economic gap so với quantity gốc là bao nhiêu?
Phần gap còn là nghĩa vụ/requirement mở hay đã được đóng có lý do?
~~~

Không sửa original order quantity trong report để che một tolerated shortfall. Không gọi status complete là proof “đã giao 100%” khi actual quantity khác.

## 4. Case OD214: hai đợt và phần thiếu

### 4.1. Dữ kiện chung

| Dữ kiện | Giá trị giả lập |
|---|---|
| Company/sales area | C 214 / S214-D20-V20 |
| Sold-to/ship-to | ST214 / SH214 |
| Material/plant/storage location | MAT214 / P214 / L214 |
| Shipping point/route | SP214 / R214 |
| Order/item | SO214/item 10 |
| Ordered quantity | 100 EA |
| Starting unrestricted stock | 120 EA |
| Sales/base/picking UoM | EA, conversion 1:1 |
| Confirmed portions | 60 EA đợt D1; 40 EA đợt D3 |
| Partial policy | Cho phép nhiều đợt, tối đa 3 lần theo scope đã chốt |
| Complete delivery header | Không yêu cầu trong main |
| Under/overdelivery tolerance | 0 |
| Minimum delivery quantity | Không hạn chế trong main |
| Order combination | Không dùng main; order độc lập |
| Other movements/returns/billing | Không có ngoài sequence được nêu |

D1/D3/D4 là các mốc làm việc của lab, không phải ngày tháng nguồn cung cấp. Scheduling và supply đủ cho các portions đã chốt; bài cô lập delivery processing.

Nếu môi trường test có credit/delivery/compliance blocks, phải xử lý preconditions bằng quy trình được giao hoặc ghi BLOCKED. Không tự bỏ các controls sản xuất.

### 4.2. Sequence main

| Bước | Sự kiện | Expected |
|---|---|---|
| S0 | SO214 100 EA, chưa delivery | Chưa có delivery 100; stock 120 |
| S1 | Tạo D214A 60 cho đợt D1 | Active delivery 60; chưa có delivery 40; chưa GI |
| S2 | Pick và GI D214A 60 | Net GI 60; stock 60; còn demand chưa GI 40 |
| S3 | Đến D3, tạo D214B 40 | Active deliveries tổng100; chưa có delivery 0; B chưa GI 40 |
| S4 | Kho chỉ hoàn tất38; điều chỉnh B từ40 xuống38 bằng supported process | B 38; order residual 2 không nằm trong delivery; không tự đóng thiếu |
| S5 | GI D214B38 | Cumulative GI 98; stock 22; residual 2 còn mở |
| S6 | Đến D4, tạo D214C2 rồi GI 2 | Tổng GI 100; stock 20; residual 0 |

S4 phải xử lý warehouse tasks/picking/packing dependencies theo kiến trúc thật. Không giả định cứ sửa quantity ở ERP trong khi kho vẫn giữ task40 là hợp lệ.

### 4.3. Expected bridge từng checkpoint

| Checkpoint | Order | Tổng active delivery quantity | Net GI | Trong delivery chưa GI | Chưa có delivery | Stock |
|---|---:|---:|---:|---:|---:|---:|
| S0 |100 |0 |0 |0 |100 |120 |
| S1 |100 |60 |0 |60 |40 |120 |
| S2 |100 |60 |60 |0 |40 |60 |
| S3 |100 |100 |60 |40 |0 |60 |
| S4 |100 |98 |60 |38 |2 |60 |
| S5 |100 |98 |98 |0 |2 |22 |
| S6 |100 |100 |100 |0 |0 |20 |

Active delivery quantity bao gồm documents đã GI và documents chưa GI nhưng không bị hủy trong main. “Trong delivery chưa GI” chỉ là phần chưa GI của các active documents.

Không trừ GI 60 thêm lần nữa khỏi active delivery quantity 60 của D214A; document đó vẫn là lịch sử giao60, không biến thành quantity 0 vì đã hoàn tất.

### 4.4. Tại sao S3 vẫn còn 40 chưa xuất?

Ở S3:

~~~text
Order 100.
Delivery A 60 đã GI.
Delivery B 40 đã tạo nhưng chưa GI.
Chưa có delivery 0.
Quantity chưa GI của order vẫn40.
Stock vẫn60.
~~~

Một report chỉ dùng order remaining-to-create có thể báo0. Điều đó đúng cho “chưa tạo delivery”, nhưng sai nếu đổi nhãn thành “không còn hàng phải xuất”.

### 4.5. Main không phải ca doanh thu

Không có invoice hoặc FI trong main. Giá trị hàng, AR/revenue và COGS cần fixture/accounting riêng.

Stock 120→20 là quantity movement expectation của GI 100. Việc delivery split hoặc giảm B 40→38 trước GI chưa tự làm stock giảm2 hoặc tạo write-off.

## 5. Phân tích split khi tạo delivery

### 5.1. Bắt đầu từ source selection

Khi một lần xử lý tạo hai deliveries, giữ:

~~~text
App/API/scenario và list profile.
Selection criteria/horizon/shipping point.
Orders/items/schedule lines được chọn.
Delivery quantities đề xuất.
Creation log/messages.
Target delivery IDs/items.
Source references và creation times.
Split analysis nếu có.
~~~

Item bị loại vì chưa đến hạn hoặc bị block là không tạo được phần đó, không nhất thiết split thành delivery thứ hai.

Hai jobs riêng hoặc hai selection windows có thể tạo hai documents dù dữ liệu compatible. Đừng gọi mọi kết quả nhiều documents là automatic split do header fields.

### 5.2. Criteria cần kiểm

| Nhóm | Câu hỏi |
|---|---|
| Shipping point | Các items có cùng đơn vị shipping xử lý không? |
| Effective ship-to/address | Có cùng destination theo partner/address model không? |
| Route | Logistics data nào được dùng làm grouping criterion? |
| Relevant dates | Items đều due và compatible scheduling trong selection không? |
| Delivery type/process | Target process/types và requirements có phù hợp không? |
| Order combination | Customer/order/item có cho gộp nguồn không? |
| Incoterms/business data | Fields nào thực sự được copy/configure làm criterion? |
| Warehouse data | Có warehouse-number hoặc architecture criterion không? |
| Custom logic | Combination key/routine/extension nào bổ sung split? |

Đây là hướng kiểm, không khẳng định mọi field luôn split hoặc chỉ có các fields này. Plant khác không tự chứng minh phải split; đọc shipping-point/header derivation và process.

SAP Learning mô tả có thể gộp sales documents nếu shipping criteria phù hợp và order combination cho phép; cũng có thể tách một order khi criteria khác nhau. Một số criteria phụ thuộc copying control hoặc logic bổ sung. [Processing Outbound Deliveries — SAP Learning](https://learning.sap.com/courses/configuring-delivery-processing-in-sap-s-4hana-sales/processing-outbound-deliveries_b8469ca3-2805-479e-9d90-be9b3d407a41).

### 5.3. Quy trình chẩn đoán

1. Xác nhận cùng creation run hay actions khác nhau.
2. Nối target items về exact order/item/schedule context.
3. So effective source data tại thời điểm tạo.
4. So target headers và creation log.
5. Dùng split analysis được hỗ trợ để tìm criterion.
6. Kiểm copy rules/combination key/enhancements trong scope.
7. Phân loại đúng design hay data/config sai.
8. Sửa nguồn/logic đã được owner xác nhận.
9. Chạy lại clone, kiểm flow/quantity và không tạo duplicate.

Header khác nhau là manh mối, chưa tự chứng minh field khác đó gây split. Một value có thể được determine sau split.

### 5.4. Clone SHIPTO214 và POINT214

**SHIPTO214:** item 10 60 EA tới SH-N214, item 20 40 EA tới SH-S214. Fixture yêu cầu hai deliveries theo destinations. Cả hai items có thể được giao đủ một lần; không phải mỗi item bị partial.

Không đổi item 20 sang N để ép một header rồi ghi note giao S.

**POINT214:** hai items cùng ship-to nhưng SP-A 214/SP-B 214 khác. Fixture yêu cầu riêng shipping points. Kiểm determination và target headers; đừng dùng ship-to thay shipping point.

### 5.5. Clone COMBINE214

Hai orders độc lập 20/30 EA:

- Cùng compatible ship-to, shipping point, route và due selection.
- Order combination được phép.
- Không criterion bổ sung/block.
- Expected một delivery 50 EA với hai source links 20/30.

Một delivery không biến hai orders thành một customer PO. Cùng customer/reference number cũng chưa đủ cho combination nếu các controls khác không đáp ứng.

### 5.6. Không ép gộp bằng cách xóa dữ liệu

Blank route, đổi ship-to hoặc sửa combination key chỉ để ra một delivery có thể làm logistics/output sai. Nếu criteria khác nhau thật, cần business/process decision được hỗ trợ.

Extensibility khác theo deployment. Bài không yêu cầu tạo routine hoặc suppress-split enhancement; một thay đổi như vậy cần scope/impact/authorization/verification riêng.

## 6. Partial delivery agreements

### 6.1. Đọc order hiện tại

Defaults có thể từ customer hoặc customer-material data theo setup. Values được copy/override trên order mới là dữ liệu đang điều khiển giao dịch.

SAP có fields về partial permission, maximum partial deliveries, minimum quantity và under/overdelivery tolerances. Maximum được mô tả gồm cả lần giao đầu. [Customer Materials — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/03c04db2a7434731b7fe21dca77440da/818ca99efeea42bcbe995cbe8c6b24be.html).

Không lấy current master maximum 3 để phủ nhận order cũ đang dùng 2. Chốt precedence và change/copy history.

### 6.2. Đặc tả cần đủ

~~~text
Header complete delivery?
Item partial hay phải đủ một lần?
Delivery group phải đi cùng?
Maximum count và event được đếm?
Minimum quantity/rounding?
Under/overdelivery tolerance và completion rules?
Phần thiếu còn requirement hay được đóng?
Ai được thay agreement, cần customer approval gì?
~~~

Không chỉ ghi “partial allowed”. Codes phải theo field help/code list của solution; không dùng A/B/C/D từ một guide cross-system cho mọi tenant.

### 6.3. Header complete và item partial

Clone COMPLETE214 có itemA 60 đủ hôm nay, itemB 40 đủ D3. Customer yêu cầu toàn order một đợt.

Expected business outcome là không ship riêng 60 trước như main. Phải kiểm common dates, agreement và actual delivery action.

Complete-delivery flag không tự làm các items khác shipping points/ship-tos trở thành compatible một header. Nếu requirements xung đột, cần thiết kế lại hợp lệ.

### 6.4. Confirmation khác execution agreement

ATP đề xuất 60/40 ở hai dates chưa chứng minh customer cho hai deliveries. Kiểm actual shipping agreements.

Partial allowed cũng không tạo supply: nếu 40 chưa confirmed/due, không tạo đủ chỉ vì policy cho nhiều đợt.

### 6.5. Maximum partial deliveries

Main maximum 3 cho A 60+B 38+C 2 theo fixture. Clone MAX2-214 giữ đến S5 nhưng maximum 2:

~~~text
A 60 và B 38 đã là hai deliveries của fixture.
Net GI 98.
Residual2.
Maximum2, kể cả lần đầu.
~~~

Không tự coi C 2 được phép. Chốt reaction/counting event thực tế: check ở action nào, warning/error và exception process.

Đạt maximum không tự xóa nghĩa vụ 2 EA hoặc cho báo đã giao 100. Nếu chấp nhận đóng 2, cần authorized closure; nếu cho lần 3, cần agreement change có history.

### 6.6. “Lần giao” cần định nghĩa

Phân biệt delivery documents, GI events, active/canceled documents, batch subitems, EWM split documents và retries.

Main có ba active ERP deliveries, mỗi delivery GI một lần. Clones có deletion, warehouse splits hoặc reversals cần expected count theo actual field semantics.

Batch split không tự là thêm một lần partial. Retry message cũng không là lần giao mới.

### 6.7. Underdelivery và completion

Clone UNDER214 độc lập:

~~~text
Order 100.
Net GI 98.
Underdelivery2% được customer/policy cho phép.
Supported completion action/rules đã xác nhận.
Expected: đóng phần2 hợp lệ, không tạo tiếp.
~~~

Báo cáo giữ original 100, physical GI 98, shortfall 2 có authority/reason và operational open 0 theo fixture. Physical fulfillment vẫn98%, không phải100%.

Tolerance không là stock movement cho 2 thiếu. Không tạo GI 2 giả để status complete.

Overdelivery cũng cần base quantity/upper limit riêng. Delivery tolerance không tự thay billing/credit/pricing rules.

### 6.8. Minimum quantity và rounding

Residual2 nhỏ hơn minimum 5 cần process resolution; không tăng delivery thành5 khi overdelivery không được phép.

Có thể cần agreement change, combine compatible demands hoặc authorized closure. Mỗi lựa chọn có evidence và target quantity/status đúng. Không làm tròn residual thành0 để report hết open.

## 7. Open quantity trong OD214

### 7.1. Delivery 60 đã tạo, chưa GI

~~~text
Order 100.
A 60 active, chưa GI.
40 chưa có delivery.
100 chưa GI.
Stock 120.
~~~

Tạo thêm delivery 100 mà không xét A 60 có thể overlap. Due-list/source status phải ngăn tạo lại phần đã gán theo rules.

Không gọi A 60 là customer đã nhận60 nếu chưa có execution evidence.

### 7.2. Sau GI 60

~~~text
Order 100 = GI 60 + chưa có delivery 40.
Stock 120 −60 =60.
~~~

A vẫn giữ quantity 60 và GI history. Không biến active delivery quantity của A thành0 vì đã complete.

### 7.3. B 40 nhưng picked 38

Trước adjustment, B vẫn40, picked 38/unpicked2. Điều đó chưa tự làm order open-to-create2.

Quy trình:

1. Xác nhận picked 38, shortage2 và tasks/packing.
2. Chốt được ship38 ngay theo agreement.
3. Supported adjustment làm delivery/tasks nhất quán B 38.
4. Xác nhận2 không còn trong active B và source requirement còn mở.
5. GI 38 khi prerequisites đạt.
6. Readback residual 2, net GI 98, stock 22.

Không tạo C 2 khi B còn40 rồi để active total102. Không chỉ sửa report quantity.

### 7.4. Picked lớn hơn quantity muốn giao

REDUCE214: B picked 40, khách chỉ nhận38 trước GI. Không giảm delivery rồi bỏ2 đang staging.

Dùng supported unpick/reverse/repack/return-to-bin, cập nhật task/HU assignments và target delivery. Xác nhận physical location/stock status đúng.

Đây không là customer return vì hàng chưa GI. Picking không đồng nghĩa đã xuất khỏi công ty.

### 7.5. Lần cuối

~~~text
S5: Order 100 = GI 98 + residual chưa delivery 2.
B không còn open-GI quantity; stock 22.

S6: C 2 được tạo và GI theo policy.
Cumulative GI 100.
Open-to-create0; open-to-GI 0.
Stock 20.
~~~

B complete tại38 không đủ nói source order 100 complete nếu residual 2 còn relevant. Đọc source status và ledger.

### 7.6. Ba lớp partial

Short pick là warehouse exception. Partial agreement quyết định được ship38 và tiếp2 hay không. Source completion quyết định gap còn mở hay đóng.

Không gộp ba lớp thành một cột “partial”; chốt exception/adjustment/status đúng architecture.

## 8. Chia delivery đã tồn tại

### 8.1. Ca SPLIT214 độc lập

SPLIT214 không nối tiếp S6 của main. Chuẩn bị một order 100 EA và một delivery 100 EA, chưa GI, chưa billing; số lượng, picking và packing phải phù hợp với chức năng split đang dùng.

Business yêu cầu hai phần 60 và 40 vì kế hoạch vận tải đã đổi:

| Trước | Sau mong muốn |
|---|---|
| Một active delivery 100 EA | Các active portions tổng 100 EA, chia 60/40 |
| Net GI 0 | Net GI vẫn 0 |
| Stock 120 EA | Stock vẫn 120 EA |
| Source demand đã gán 100 EA | Source demand vẫn được gán tổng 100 EA |
| Một output kế hoạch ban đầu | Outputs cuối phản ánh đúng IDs và portions mới |

Original delivery có thể giữ một phần và tạo remainder/new delivery theo chức năng. Không yêu cầu cả hai IDs đều mới nếu solution giữ original ID cho phần còn lại.

Đọc tài liệu đúng chức năng trước khi chọn action. SAP nêu subsequent split có các điều kiện về status và split profile; split quantity chưa được GI/billed và picking confirmation có thể hạn chế action theo process. [Subsequent Outbound Delivery Split — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c9b5e9de6e674fb99fff88d72c352291/d01abf53d25ab64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002).

### 8.2. Precheck trước split

~~~text
Đúng delivery/process được chức năng hỗ trợ?
Status hiện tại: picking, packing, GI, billing?
Đã distribute sang warehouse system chưa?
Hệ thống/role nào đang sở hữu quyền thay đổi?
Open warehouse tasks và confirmations?
HU nesting, serial numbers, batches?
Transport assignments và execution status?
Split profile/rules, số lượng tối thiểu, rounding?
Source references và partial-delivery restrictions?
Output/ASN đã gửi và có cần thay thế không?
~~~

Không thử “bẻ” restriction bằng cách bỏ status hoặc sửa bảng trực tiếp. Nếu profile không hỗ trợ trường hợp, ghi BLOCKED và chuyển đúng owner.

### 8.3. Thực hiện và đọc lại

1. Chụp trạng thái ban đầu, source links và quantity theo UoM chung.
2. Chọn quantity/items/HUs cần chuyển theo chức năng hỗ trợ.
3. Chạy simulation nếu có; đọc cả warnings và quantities được đề xuất.
4. Chỉ lưu khi proposal phù hợp với yêu cầu và execution dependencies.
5. Đọc lại original, new/remainder documents và document flow.
6. Kiểm tổng active quantity 100, không overlap source requirements.
7. Kiểm picking/tasks/HU assignments và transport references sau lưu.
8. Kiểm net GI 0, stock không đổi và outputs được phát lại đúng policy.

Simulation thành công chưa chứng minh split đã lưu. Chụp target IDs sau save và status đọc từ hệ thống, không chỉ màn hình proposal.

### 8.4. Không cộng lịch sử vào kết quả hiện hành

Nếu một extract giữ snapshot delivery ban đầu 100 cùng kết quả 60/40, không cộng thành 200 EA.

Phải biết 100 là snapshot trước thay đổi, canceled quantity, superseded record hay delivery vẫn active. Kết quả hợp lệ của fixture là các portions hiện hành tổng 100; không phải xóa lịch sử 100 để số cộng đẹp.

Nếu original thực tế vẫn active 100 và thêm hai documents 60/40 cùng tham chiếu nhu cầu đó, đây là dấu hiệu overlap cần dừng execution và kiểm process. Đừng tự giả định mọi dòng có nhãn “split” được miễn đối chiếu.

### 8.5. HU và phương tiện

Một HU có 100 EA không thể được gán toàn bộ vào cả delivery 60 lẫn delivery 40. Cần split/repack nội dung theo chức năng, giữ identity và assignments nhất quán.

SAP mô tả chia outbound delivery để phù hợp vận tải và xử lý quantity/HUs bằng các thao tác được hỗ trợ. Không suy ra chỉ cần nhập tải trọng xe là hệ thống nào cũng tự chia đúng sales quantities. [Working with Outbound Deliveries — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/7e1bbf53d25ab64ce10000000a174cb4.html).

Nếu xe chứa tối đa một trọng lượng, còn material có EA/BOX và gross weight, phải quy đổi bằng dữ liệu đã xác nhận. Số kiện, volume, stacking, route và hàng không được đi cùng có thể hạn chế kết quả dù tổng trọng lượng chưa vượt.

## 9. Đối chiếu với WM, EWM hoặc kho ngoài

### 9.1. Một nhu cầu có nhiều biểu diễn

Một chain minh họa, tùy deployment:

~~~text
Sales order item
  → ERP outbound delivery item
    → warehouse outbound delivery order/request
      → warehouse tasks/HUs/execution documents
        → goods-issue confirmation
          → ERP goods movement và delivery status.
~~~

Đây là luồng tham chiếu, không là các nhu cầu độc lập để cộng. ERP delivery 100 và warehouse request 100 thường biểu diễn cùng nhu cầu 100, không tạo nghĩa vụ 200 EA.

SAP Learning trình bày EWM có thể xử lý partial delivery bằng split và phản hồi goods issue về ERP. Cần đọc rõ kiến trúc và loại chứng từ của hệ thống đang dùng. [Processing Goods for Shipping — SAP Learning](https://learning.sap.com/courses/processes-in-sap-s-4hana-ewm-jp/processing-goods-for-shipping).

### 9.2. Quyền sở hữu thay đổi

Sau distribution, một số fields/actions trong ERP có thể không còn là điểm thay đổi hợp lệ. Kho có thể đã tạo tasks hoặc packing dựa trên phiên bản cũ.

Phiếu thay đổi cần ghi:

| Nội dung | Evidence cần có |
|---|---|
| Nhu cầu nguồn | Order/item, ERP delivery/item |
| Bản sao warehouse | External reference và warehouse document/item |
| Owner action | ERP shipping, warehouse execution hay integration |
| Trước/sau | Quantity, UoM, status và version/timestamp |
| Xử lý tồn tại | Tasks/HUs/confirmations nào phải đổi |
| Phản hồi | Message/event ID, trạng thái nhận và target posting |
| Kết quả | Quantity/status đồng nhất tại cutoff đã chốt |

Không sửa giảm 2 ở cả hai hệ thống bằng hai action độc lập nếu interface đã tự truyền adjustment; có thể làm giảm hai lần.

### 9.3. Ca EWM214 độc lập

Giả định request 100 EA; kho chỉ GI 60, business vẫn phải giao 40. Conservation ở mức nhu cầu:

~~~text
Demand 100 = net GI 60 + demand còn phải thực hiện 40.
~~~

40 có thể còn trong original warehouse document, nằm ở remainder/split document hoặc quay về source eligibility theo process được cấu hình. Không áp một mô hình lưu trữ cho mọi release/architecture.

Để kết luận, cần chỉ ra:

- Những active ERP/warehouse documents nào đại diện cho 40.
- Quantity nào còn chưa GI ở từng layer.
- Phần nào đã được loại khỏi original để tránh overlap.
- Nguồn nào eligible tạo tiếp và nguồn nào đang bị delivery hiện có giữ.
- Customer/partial policy có cho phép thực hiện đợt sau không.

Không chỉ nhìn ERP creation-open 0 rồi kết luận không còn nhu cầu; cũng không tạo thêm 40 nếu warehouse remainder đã giữ phần đó.

### 9.4. Short pick 2 không tự là mất hàng

Short pick có thể do bin thiếu, batch không hợp lệ, thiếu replenishment, quantity bị giữ hoặc tồn thực tế khác sổ.

Các hướng có thể được hỗ trợ là tiếp tục task, replenishment, quantity adjustment/remainder, thay batch/bin hoặc authorized closure. Phải kiểm cause và process.

Nếu order cần 100, GI 98, stock sổ còn 22 trong main, phần thiếu 2 để giao không tự chứng minh inventory loss 2. Phải có kiểm kê/đối chiếu riêng trước khi posting adjustment tồn kho.

### 9.5. Message chậm và retry

Giả định B 38 đã GI trong kho, message đến ERP muộn. Trước retry hoặc manual posting:

1. Tra exact message/event ID và correlation/source reference.
2. Kiểm target delivery, material document và posting quantity.
3. Kiểm queue/error cùng thời điểm xử lý.
4. Phân biệt “chưa nhận”, “nhận nhưng lỗi”, “đã post nhưng acknowledgement chưa về”.
5. Dùng reprocessing được hỗ trợ cho đúng trạng thái.
6. Đọc lại một net GI 38, không thành 76.

Hai lần gửi cùng business event không được xem là hai lần giao hàng. Duplicate protection phụ thuộc interface; bài không giả định mọi endpoint tự xử lý trùng.

Event time trong kho khác ERP receive/posting time. Chọn cutoff rõ khi reconciliation; một message đang chờ chưa tự là lý do tạo delivery hoặc chuyến mới.

### 9.6. Khi nên ghi BLOCKED

Nếu không biết owner sửa quantity, không tra được mapping hoặc không có quyền đọc target posting, dừng bước có nguy cơ tạo duplicate. Vẫn hoàn thành ledger và evidence có thể đọc.

Handoff phải nêu rõ phần chưa kiểm: “Warehouse GI 38 đã xác nhận; ERP posting chưa xác minh do thiếu quyền đọc material document”, thay vì kết luận chung “interface lỗi”.

## 10. Giảm, xóa, đảo goods issue và trả hàng

Các hành động dưới đây có ý nghĩa quantity khác nhau. Dùng các clones độc lập; không cộng stock của chúng vào main.

### 10.1. DELETE214: xóa phần chưa GI

Bắt đầu sau A đã GI 60 và B 40 đã tạo, chưa picking/packing/GI trong fixture. Xóa B bằng action được hỗ trợ.

Expected sau khi source update hoàn tất:

~~~text
Net GI vẫn 60.
Stock vẫn 60.
A active 60, B không còn active demand assignment.
40 quay về phần chưa có delivery nếu vẫn relevant/eligible.
Quantity chưa GI của order là 40.
~~~

Đọc source status thực tế, không mặc định delete được ở mọi trạng thái. Nếu B đã distribute hoặc có tasks, cần xử lý dependencies trước.

Xóa delivery không hủy sales order. Nếu khách hủy luôn 40, cần order change/rejection/closure có authority riêng.

### 10.2. Giảm quantity trước GI

B 40 giảm còn 38 trước GI làm nhu cầu delivery giảm 2 nếu action và nguồn được cập nhật hợp lệ. Nó không phải GI reversal vì chưa có outbound goods movement của 2 đó.

Không tạo inbound movement 2 chỉ vì quantity trên delivery giảm. Nếu hàng đã picked/staged, xử lý vị trí/stock status theo kho, nhưng không gọi đó là customer return.

### 10.3. REVERSE214: đảo GI 38

Clone bắt đầu ở trạng thái giống S5: A 60 và B 38 đã GI, order 100, residual 2 chưa có delivery, stock 22. B GI 38 được đảo bằng process hỗ trợ; giả định không có blockers khác.

| Measure | Sau GI A 60+B 38 | Sau reversal B 38 |
|---|---:|---:|
| Cumulative outbound GI gốc | 98 | 98 trong lịch sử |
| Reversal quantity của B | 0 | 38 |
| Net GI | 98 | 60 |
| Stock | 22 | 60 |
| B delivery quantity nếu chưa xóa | 38 | 38 |
| Trong B chưa GI sau reversal | 0 | 38 |
| Source quantity chưa có delivery | 2 | 2 |

Bridge sau reversal:

~~~text
Order 100 = net GI 60 + B chưa GI 38 + chưa có delivery 2.
Quantity toàn nhu cầu chưa GI = 40.
~~~

Reversal không nhất thiết xóa delivery B hoặc làm source open-to-create tăng thành 40. B vẫn có thể giữ assignment 38; phải đọc trạng thái thực tế.

Nếu sau đó được phép xóa B 38, source eligibility có thể mở thêm 38. Đây là action tiếp theo với evidence riêng, không nhập làm một kết quả mặc định của reversal.

### 10.4. Dependencies của reversal

Billing, warehouse execution, accounting period, transport execution và các subsequent documents có thể hạn chế reversal hoặc yêu cầu thứ tự correction.

Không cưỡng ép reverse bằng sửa status. Handoff phải liệt kê dependencies và chủ sở hữu. Nếu hủy billing là điều kiện, dùng authorized process và đối chiếu cả logistics lẫn accounting; không giả định mọi invoice tự bị hủy theo GI reversal.

Stock tăng từ 22 lên 60 là expected quantity của clone sạch. Accounting values, posting period và material valuation không được suy ra chỉ từ 38 EA.

### 10.5. RETURN214: hàng khách trả lại

Clone bắt đầu sau main hoàn tất GI 100, stock 20. Khách trả 5 EA bằng returns process riêng; giả định goods receipt trả hàng đã post và 5 được đưa về đúng stock category trong fixture.

~~~text
Original outbound history: GI 100.
Return receipt: 5.
Stock của fixture sau return: 25.
Net inventory outbound so với opening: 95.
~~~

Return 5 không tự làm original sales order có open-to-create5. Replacement, credit, returns order và subsequent delivery là các quyết định/process riêng.

Không sửa original outbound GI 100 thành95 trong lịch sử. Report có thể trình bày gross outbound 100, return 5 và net95, với labels và references rõ.

Nếu hàng về blocked/inspection stock thay vì unrestricted, tổng stock và unrestricted stock khác nhau; fixture phải ghi category. Không lấy receipt total để báo unrestricted tăng nếu chưa được release.

### 10.6. Thay order 100 thành98 và đóng thiếu2

Hai kết quả đều có thể làm operational open 0 nhưng nguyên nhân khác:

| Cách xử lý | Phải giữ gì |
|---|---|
| Authorized order quantity change 100→98 | Change history, customer agreement, effective demand98 và baseline100 nếu báo cáo cần |
| Giữ order 100, authorized underdelivery completion sau GI 98 | Original100, actual98, closed shortfall 2 và reason |
| Giữ order 100, chưa closure sau GI 98 | Residual2 vẫn mở |

Không dùng report lấy current order 98 để che việc KPI theo original promise100 bị short2. Chọn baseline đúng mục đích phân tích.

### 10.7. Billing correction không thay logistics correction

Credit memo hoặc hủy invoice không tự giải phóng phần demand đang nằm trong delivery. Tương tự, xóa delivery chưa GI không tự chứng minh customer receivable đã được sửa.

Đối chiếu từng layer và reference chain. Khi logistics duplicate có thật, cần correction logistics đúng status; không chỉ bù tiền để số dư tài chính nhìn hợp lý.

## 11. Batch split, HU và đơn vị tính

### 11.1. BATCH214: parent và subitems

Clone delivery 60 EA có batch subitems 35 và 25 EA:

~~~text
Business delivery quantity = 60 EA.
Batch allocation = 35 + 25 = 60 EA.
~~~

Nếu extract có parent 60 và subitems35/25, cộng mọi dòng thành120 là tính trùng hai cấp. Report cần chọn parent business quantity hoặc leaf batch quantities đúng semantics.

Hai batch subitems không tự là hai delivery documents hoặc hai lần partial delivery. Đếm distinct document/event theo rule, không đếm rows.

### 11.2. HU214: repack không làm tăng demand

Delivery 60 được đóng hai HU30/30. Sau repack thành20/40, tổng vẫn60.

Cần kiểm HU IDs, nesting, material/batch/serial content và assignments mới. Không cộng HU cũ30/30 với HU mới20/40 nếu cũ đã bị thay thế.

Nếu một HU có nhiều materials, một HU row không đủ để suy quantity của từng order item. Nối HU item content tới đúng delivery item.

### 11.3. UOM214: quy đổi trước khi trừ

Clone order 10 BOX, conversion cố định của fixture 1 BOX = 10 EA:

| Phần | Sales UoM | Base UoM |
|---|---:|---:|
| Order | 10 BOX | 100 EA |
| Delivery A | 6 BOX | 60 EA |
| Delivery B | 4 BOX | 40 EA |

Không tính 10 − 60 = −50 vì hai số khác UoM. Lưu conversion, numerator/denominator, precision và rounding tại relevant document.

Nếu B giao 38 EA, phải kiểm có cho 3,8 BOX hay chỉ full boxes, picking UoM và rounding rules. Main dùng EA 1:1 để tránh giả định này.

### 11.4. Batch-specific conversion

Một số process có batch-specific units/conversion. Không áp conversion cố định của UOM214 cho mọi batch.

SAP nêu quantity/conversion có thể phụ thuộc batch và conversion thực tế cần được phản ánh theo process; thay đổi conversion không có nghĩa mọi existing document tự cập nhật. [Batch-Specific Units of Measure in Logistics — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4eb099dbc8a6435c9b36a854a7e05522/7cfeb753128eb44ce10000000a174cb4.html).

Nếu kg/EA conversion khác theo batch, đối chiếu cả quantity vật lý và commercial/base quantity. Không kết luận overdelivery từ phép trừ hai đại lượng khác bản chất.

### 11.5. Serial numbers

Serial assignment là identity control, không là delivery quantity thêm. Một item 10 EA có10 serials vẫn10 EA, không20.

Sau split phải kiểm serial nào ở phần60/40 phù hợp quantity và physical packing. Không tự sao chép cùng serial sang cả hai target deliveries.

## 12. Billing, vận tải và outputs sau split

### 12.1. Delivery split không quyết định duy nhất invoice split

Hai outbound deliveries có thể được billing chung nếu billing criteria và process cho phép; một delivery cũng có thể có billing behavior riêng theo relevance và rules.

Không dùng invoice count để suy delivery count hoặc partial-delivery count. Nối invoice items về delivery/source bằng references và kiểm billed/canceled quantities.

Main không đưa billing amounts. Các ca billing cần điều kiện GI relevance, billing blocks, payer, dates và grouping riêng.

### 12.2. Quantity vận tải không là demand thêm

Freight units, freight orders, shipments hoặc loading records có thể biểu diễn vận tải cho quantity delivery. Không cộng quantity trên chúng thêm vào sales demand.

Sau subsequent split, kiểm document assignments của các portions và quantities đã được truyền. Một freight object cũ giữ100 trong khi active deliveries60/40 chưa tự là sai nếu object đó hợp lệ chứa cả hai; cần đọc item assignments.

Nếu freight object đã canceled/superseded mà report vẫn cộng, phải sửa selection/status logic.

### 12.3. Packing list và ASN

Sau split100→60/40, output dùng để thực hiện phải có đúng target IDs, destination, quantity và packing.

~~~text
Output gốc100: còn hiệu lực hay đã được thay thế?
Output60/40: đã phát hành, gửi và nhận đúng recipients?
ASN/customer reference: có cần change/cancel theo interface không?
Labels/HU references: còn map đúng delivery/item không?
Reprint: chỉ in lại version nào?
~~~

Không sửa tay PDF100 thành60 để chứng từ nhìn khớp. Sửa source/process rồi phát output theo quy trình, giữ history và evidence gửi.

Một output đã gửi không chứng minh goods issue; một GI đã post không chứng minh customer đã nhận đúng ASN.

### 12.4. Customer receipt

Nếu doanh nghiệp cần proof of delivery hoặc actual customer receipt, thêm process và evidence riêng. Delivery created, picked, GI và carrier handover là các mốc khác nhau.

Khi khách báo thiếu2 nhưng ERP GI 100, không giảm original GI thành98 chỉ để khớp claim. Điều tra picking/packing/loading/POD và dùng correction/claim process phù hợp.

## 13. Thiết kế report và triage số lượng

### 13.1. Grain tối thiểu

Một ledger phục vụ phân tích cần có:

| Nhóm | Các thành phần cần ghi |
|---|---|
| Scope | Product, company, sales area, plant, warehouse, cutoff |
| Source | Order, item, relevant schedule context, original/effective quantity |
| Agreement | Partial/complete, maximum, tolerances, minimum quantity |
| Target | Delivery, item/subitem, active/canceled/superseded state |
| Execution | Delivery quantity, picked, net GI, reversal references |
| Warehouse | External references, tasks/HUs ở grain cần thiết |
| UoM | Quantity UoM, base conversion, rounding |
| Timing | Created, changed, GI/event/posting/receive times |
| Completion | Open reason hoặc authorized closure reason |
| Evidence | App/API/log/document IDs và người kiểm |

Không bắt buộc một report vật lý chứa mọi field. Có thể dùng ledger liên kết nhiều extracts, miễn traceable và không tính trùng.

### 13.2. Chọn measure trước khi đặt nhãn

Ví dụ cho S3:

| Nhãn report | Expected | Có phù hợp không? |
|---|---:|---|
| Chưa tạo delivery | 0 | Có, theo main |
| Chưa GI | 40 | Có |
| Chưa picked B | Tùy checkpoint picking thực tế | Không suy chỉ từ created40 |
| Customer chưa nhận | Chưa đủ dữ kiện | Không dùng GI thay POD |
| Billing-open | Ngoài scope main | Không suy từ stock |
| Total delivery quantity | 100 | Không gọi đó là net GI |

Report nói “open 0” nhưng không định nghĩa action là report thiếu nghĩa nghiệp vụ, dù phép cộng không sai.

### 13.3. Cutoff và snapshot

Không cộng snapshot S1/S2/S3 để tìm total deliveries. Đây là trạng thái khác thời điểm của cùng documents.

Chọn một cutoff hoặc dựng event ledger có keys và reversal signs. Nếu report ERP lấy lúc10:00, warehouse lấy10:05 trong khi GI được truyền10:03, cần reconcile thời gian trước khi kết luận quantity mismatch.

Không dùng timestamp gần nhau làm bằng chứng cùng event; dùng references/correlation IDs.

### 13.4. Join gây nhân dòng

Các quan hệ one-to-many như delivery→batches→HUs→tasks→serials có thể nhân quantity của parent.

Ví dụ delivery 60 có2 batches và3 task records. Join thiếu grain có thể lặp parent 60 nhiều dòng; SUM(parent quantity) không còn đúng.

Biện pháp là tổng hợp từng measure ở grain của nó trước, hoặc dùng key/leaf selection phù hợp. DISTINCT không tự chữa mọi trường hợp vì hai legitimate items có thể cùng quantity.

### 13.5. Đọc status và quantity cùng nhau

Status complete + GI 98 có thể đúng trong UNDER214; cùng cặp đó có thể sai trong main không tolerance/closure.

Status open + creation-open 0 có thể đúng ở S3 do B 40 chưa GI. Đừng sửa report thành closed chỉ vì source không còn eligible tạo mới.

Kết luận phải nêu rule và active documents đang giữ quantity. Status text chỉ là một evidence trong chuỗi.

## 14. Runbook thực hành OD214

Runbook này là hướng dẫn thực hiện trong môi trường lab đã chuẩn bị. Các expected values là thiết kế tình huống, chưa phải kết quả đã chạy trên một tenant.

### 14.1. Trước khi tạo delivery

1. Ghi scope theo mục 1.3 và xác nhận stock opening120 EA đúng plant/storage location.
2. Đọc SO214/item 10 quantity 100 EA, source relevance và statuses.
3. Kiểm schedule confirmations60 ở D1,40 ở D3; không thay dates để giả lập đủ hàng mà thiếu evidence.
4. Kiểm partial allowed, maximum 3, complete delivery không yêu cầu, tolerances0.
5. Kiểm effective ship-to SH214, shipping point SP214, route R214.
6. Xác nhận không có delivery cũ giữ quantity, không có GI hoặc returns ngoài fixture.
7. Ghi checkpoint S0, evidence E-SOURCE và E-AGREEMENT.

Nếu số dư mở đầu khác120 hoặc đã có delivery, clone/reset bằng quy trình lab được phép. Không thực hiện cùng sequence rồi dùng expected stock của fixture sạch.

### 14.2. Tạo và thực hiện A 60

1. Chọn đúng horizon D1 và source item.
2. Đọc proposal60; ghi selection và creation log.
3. Save D214A, đọc source links và target quantity 60 EA.
4. Ghi S1: chưa có delivery 40, chưa GI 100, stock 120.
5. Pick/pack theo execution model, xác nhận đúng60.
6. GI bằng action được hỗ trợ.
7. Đọc movement reference, net GI 60, stock 60 và source residual 40.
8. Ghi S2 với E-CREATE, E-WH, E-GI và E-STATE.

Không dùng planned GI date làm proof GI đã post. Phải có actual posting/status và quantity tương ứng.

### 14.3. Tạo B 40 và short pick

1. Đến horizon D3, chọn residual 40.
2. Tạo B 40 và đọc lại S3: creation-open 0, GI-open 40, stock 60.
3. Ghi actual picked 38 và reason thiếu2.
4. Chốt agreement cho phép ship38, giữ2 còn mở.
5. Thực hiện quantity adjustment bằng đúng owner/process, đồng bộ tasks/HUs.
6. Đọc lại B 38 và source residual 2 trước khi GI.
7. Ghi S4: active delivery total98, net GI 60, trong delivery chưa GI 38, stock 60.
8. GI B 38 khi prerequisites đạt.
9. Ghi S5: net GI 98, residual 2, stock 22.

Nếu adjustment chỉ đổi warehouse task còn ERP delivery 40, chưa đạt S4. Nếu ERP B 38 nhưng warehouse còn active task40, cũng chưa đạt. Ghi layer đang lệch và dừng bước phụ thuộc.

### 14.4. Thực hiện C 2

1. Kiểm residual 2 thật sự eligible và chưa được giữ ở remainder delivery nào.
2. Kiểm maximum/partial policy vẫn cho phép lần tiếp theo.
3. Chọn due horizon D4 và tạo C 2.
4. Readback source mapping và quantity 2.
5. Pick/GI 2 theo supported process.
6. Đọc net GI 100, source open 0, delivery GI-open 0, stock 20.
7. Ghi S6 và đóng execution record.

Source completion chỉ được kết luận khi residual và status cùng phù hợp. Nếu report còn2 do snapshot cũ, giữ evidence mới rồi xử lý refresh/cutoff; không tạo thêm C 2 lần nữa.

### 14.5. Nếu action không được hỗ trợ

Ghi action, message code/text, document/status và owner cần xử lý. Phân loại:

- BLOCKED: thiếu capability, role hoặc prerequisite.
- FAIL: action đã chạy nhưng actual khác expected đã chốt.
- NOT RUN: bước chưa thực hiện vì phụ thuộc.
- PASS: có evidence actual đáp ứng expected của checkpoint.

Không đổi label BLOCKED thành PASS vì biết cách làm ở môi trường khác.

## 15. Bộ bằng chứng và mẫu kết quả

### 15.1. Evidence map

| Mã | Nội dung tối thiểu | Dùng để chứng minh |
|---|---|---|
| E-SOURCE | Order/item, quantity/UoM, dates, status, source history | Nhu cầu và eligibility ban đầu |
| E-AGREEMENT | Effective complete/partial policy, max, min, tolerances | Đợt giao/closure có đúng thỏa thuận |
| E-CREATE | Selection, creation log, target IDs/items, source links | Phần nào đã tạo và phần nào bị loại |
| E-SPLIT | Split analysis hoặc simulation/save result và criteria | Nguyên nhân split hoặc kết quả chia đã lưu |
| E-WH | Picked/task/HU quantities, confirmations, external refs | Kho đang thực hiện quantity nào |
| E-GI | GI/reversal movement references, quantity, UoM, dates | Net movement thực tế trong scope |
| E-FLOW | Source→target→warehouse→movement chain | Không overlap hoặc mất phần remainder |
| E-STATE | Readback quantities/statuses tại từng checkpoint | Expected/actual sau action |
| E-REPORT | Extract selection, grain, active/canceled rules, cutoff | Số report có thể tái hiện |
| E-RESULT | Kết luận, residual reason, owner, PASS/FAIL/BLOCKED | Quyết định và việc còn lại |

Screenshots cần thấy document key và thời điểm. Không lưu chỉ một số100 mà thiếu UoM/source.

Nếu hệ thống cho export/API read, giữ response fields cần thiết và filters. Không đưa credentials hoặc dữ liệu khách thật vào evidence đào tạo.

### 15.2. Execution record

~~~text
Case/clone ID:
Environment/release/architecture:
Timestamp/cutoff:
Executor/role:

Source order/item:
Active delivery IDs/items:
Warehouse references:
Movement/reversal references:

Preconditions và opening balances:
Action/app/API:
Expected:
Actual:
UoM/conversion:
Source creation-open:
Active delivery quantity:
Delivery quantity chưa GI:
Net GI:
Stock theo category:
Agreement/completion reason:

Evidence IDs:
Result: PASS / FAIL / BLOCKED / NOT RUN
Deviation:
Owner và next action:
~~~

Một record không cần nhồi mọi field nếu action không liên quan, nhưng không được bỏ measure quyết định kết luận. Ví dụ test quantity reduction phải có before/after của delivery và source eligibility.

### 15.3. Mẫu defect

~~~text
Title:
B 40 giảm38 nhưng source residual vẫn0 sau supported adjustment.

Scope:
Tenant/release, order/item, ERP/warehouse architecture, cutoff.

Preconditions:
Order 100; A GI 60; B 40 chưa GI; partial/max/tolerances như main.

Steps:
Action adjustment, owner, quantity 38, save/readback/refresh đã dùng.

Expected:
B 38; source residual 2; active total98; net GI 60; stock 60.

Actual:
Ghi chính xác từng layer, messages và thời điểm.
Không ghi “SAP tính sai” nếu chưa chốt report definition.

Evidence:
E-SOURCE, E-AGREEMENT, E-WH, E-STATE, E-FLOW và correlation IDs.

Impact:
2 EA chưa có đường thực hiện, hoặc nguy cơ duplicate nếu tạo bù ngoài source.

Owner/request:
SD shipping / warehouse / integration / reporting theo evidence.
~~~

Ví dụ này là mẫu mô tả, không khẳng định một defect đã xuất hiện.

### 15.4. Handoff cho nhóm khác

Functional owner cần gửi business meaning và exact references, không chỉ transaction code.

- SD/shipping: grouping, agreements, source eligibility và delivery status.
- Warehouse: shortage, tasks/HUs, physical quantity và adjustment ownership.
- Integration: message mapping, idempotency/reprocessing, posting acknowledgement.
- Reporting: grain, UoM, status/cutoff và duplicate joins.
- Finance/billing: các subsequent accounting/billing dependencies khi correction cần đến.

Một issue có thể có nhiều owner nhưng phải có người chịu trách nhiệm bước tiếp theo. Không chạy hai correction cạnh tranh cho cùng38 EA.

## 16. Ma trận kiểm chứng đề xuất

Các tests dưới đây là thiết kế cho lab. Chỉ đánh PASS sau khi có actual evidence; không xem bảng là log thực thi.

| ID | Tình huống | Expected trọng tâm |
|---|---|---|
| T01 | Preflight OD214 | Đúng order 100, stock 120, EA 1:1, policy main |
| T02 | D1 chỉ60 due | Tạo A 60; không gọi40 tương lai là lost quantity |
| T03 | A 60 created chưa GI | Creation-open 40, GI-open 100, stock 120 |
| T04 | A 60 GI | Net GI 60, stock 60, residual 40 |
| T05 | B 40 created | Creation-open 0 nhưng GI-open 40 |
| T06 | B picked 38, chưa adjustment | Delivery vẫn40; residual 2 chưa tự mở |
| T07 | Supported adjustment B 38 | Source residual 2, warehouse/ERP nhất quán |
| T08 | GI B 38 | Net GI 98, stock 22, source residual 2 |
| T09 | C 2 đủ điều kiện tạo/GI | Net GI 100, stock 20, open 0 |
| T10 | Tạo lại quantity đã nằm trong active delivery | Không chấp nhận overlap trong expected process |
| T11 | SHIPTO214 | Hai target destinations đúng; từng item full một lần |
| T12 | POINT214 | Hai shipping points được xử lý riêng theo fixture |
| T13 | COMBINE214: 20+30 | Một delivery 50 và giữ hai source references |
| T14 | Combination bị chặn bởi criterion hợp lệ | Không ép gộp; log/analysis giải thích kết quả |
| T15 | COMPLETE214 availability lệch ngày | Không ship riêng60 trái agreement đã chốt |
| T16 | Source selection có item blocked/not due | Đọc log; không gọi item không tạo là target split |
| T17 | MAX2-214 sau A 60+B 38 | Residual2 không tự bị đóng; lần3 cần policy resolution |
| T18 | UNDER214 authorized closure 2 | Operational open 0, actual GI 98, closed shortfall 2 |
| T19 | Minimum 5 nhưng residual 2 | Không tự giao5 hoặc làm tròn về0 |
| T20 | SPLIT214: 100→60/40 | Active total100; net GI 0; stock không đổi |
| T21 | Split simulation nhưng chưa save | Không báo target documents đã tồn tại |
| T22 | Split có GI/billing/status restriction | Chặn hoặc xử lý theo supported capability; không ép |
| T23 | HU100 cần chia60/40 | Content/assignments được chia hợp lệ, không nhân đôi HU |
| T24 | EWM214 GI 60 còn40 | Xác định đúng nơi giữ40 qua mapping/status |
| T25 | Short pick2 | Không tự posting inventory loss2 |
| T26 | Replay cùng GI 38 event | Một business posting38; không thành76 |
| T27 | DELETE214 B 40 chưa GI | Net GI 60/stock 60; source40 mở lại nếu còn relevant |
| T28 | REVERSE214 B 38 | Net GI 60/stock 60; B 38 chưa GI + source2 |
| T29 | RETURN214 receipt5 | Original outbound 100; return 5; stock 25 theo fixture |
| T30 | BATCH214 parent 60 và35/25 | Report business quantity 60, không120 |
| T31 | HU30/30 repack20/40 | Total60; chỉ assignments hiện hành được cộng |
| T32 | UOM2146 BOX/60 EA | Quy đổi cùng basis; không trừ khác đơn vị |
| T33 | Join batches/tasks/serials | Parent quantity không bị nhân theo số rows |
| T34 | Hai snapshots khác cutoff | Chọn đúng trạng thái/event; không cộng snapshots |
| T35 | Outputs sau split | IDs/quantities/destinations và obsolete handling đúng |
| T36 | GI và billing/POD khác trạng thái | Không dùng một status thay cho các mốc còn lại |

### 16.1. Tiêu chí khi dựng test negative

Expected negative phải là business invariant hoặc behavior đã xác nhận của tenant. Không tự viết một message code/error text mà chưa đọc hệ thống.

Ví dụ T10 không khẳng định mọi API đều trả cùng error. Expected là không thực hiện duplicate demand hợp lệ; actual có thể bị source eligibility ngăn, validation chặn hoặc yêu cầu correction nếu đã tạo sai ngoài supported flow.

T17 cũng không hứa mọi release chặn tại cùng màn hình. Chốt action kiểm maximum và reaction trong test preparation.

### 16.2. Tách test theo clone

Không chạy RETURN214 rồi dùng stock 25 làm opening của REVERSE214. Mỗi clone phải có preconditions và balances riêng.

Các tests chỉ đọc có thể dùng cùng checkpoint khi không thay đổi state. Tests thay agreements, delete, reverse hoặc split phải dùng fixture được quản lý rõ và lưu cleanup/correction theo lab policy.

## 17. Bài tập tự làm

Giải trước khi đọc phần tự đối chiếu. Dùng EA và main assumptions trừ khi đề nói clone khác; không cộng các bài độc lập.

### A. Delivery đã tạo nhưng chưa GI

Ở S1, order 100, A 60 mới tạo, stock opening120. Tính:

1. Quantity chưa có delivery.
2. Quantity của order còn chưa GI.
3. Stock.
4. Vì sao report delivery quantity 60 không chứng minh khách nhận60?

### B. Source hết eligible tạo mới

Ở S3, A 60 đã GI, B 40 đã tạo chưa GI.

Tính creation-open, delivery-GI-open, net GI và stock. Viết một câu trả lời người dùng nói “open bằng0 nghĩa là giao đủ rồi”.

### C. Short pick và residual

B 40 mới picked 38; quantity trên B chưa thay đổi. Có được tạo C 2 ngay không?

Sau supported adjustment B 38 và GI 38, tính tổng active delivery quantity, cumulative net GI, residual và stock. Nêu evidence cần có để nói2 đã quay lại source.

### D. Maximum2

Clone MAX2-214 đã GI A 60 và B 38; maximum 2 gồm lần đầu, chưa có underdelivery closure.

Có thể kết luận order complete không? Đề xuất hai hướng xử lý business khác nhau và evidence cần cho mỗi hướng. Không giả định tự tạo được C 2.

### E. Underdelivery được chấp nhận

Clone UNDER214 order 100, GI 98, được phép đóng2 qua supported process. Tính operational open, physical fulfillment %, shortfall được đóng và quantity movement có phải tạo thêm hay không.

### F. Subsequent split

Delivery 100 chưa GI, stock 120, được chia hiệu lực60/40. Một extract còn snapshot100 trước split.

Tính active delivery total, net GI, stock. Giải thích vì sao SUM ba rows không phải quantity hợp lệ.

### G. Đảo GI của B

Clone REVERSE214 sau GI A 60+B 38, residual 2, stock 22. Đảo GI 38 của B, không xóa B.

Tính net GI, stock, quantity trong delivery chưa GI, quantity chưa có delivery và tổng demand chưa GI. Source có tự mở40 để tạo mới không?

### H. Batch và đơn vị

1. Delivery 60 có parent 60 và batch subitems35/25. Report hiện120; lỗi ở đâu?
2. Order 10 BOX,1 BOX=10 EA, A 6 BOX. Residual là bao nhiêu BOX/EA?
3. Có thể trừ order 10 BOX với delivery 60 EA trực tiếp không?

### I. Return5

Clone RETURN214 outbound 100 đã GI, stock 20. Khách trả5 và receipt về unrestricted stock đã post.

Tính stock, gross outbound, return và net inventory outbound. Original order có tự mở lại5 không?

### J. Combination và references

Hai orders20/30 compatible và được phép combination tạo một delivery 50.

Cần giữ những source references nào? Một report group theo delivery number có được ghi mỗi order đều đã giao50 không?

### K. Kho báo GI nhưng ERP chưa cập nhật

Warehouse có event GI 38, ERP delivery chưa hiển thị GI tại cutoff ban đầu. Người vận hành đề nghị manual GI 38 rồi retry interface.

Nêu những kiểm tra phải làm trước. Phân biệt target posting chưa xảy ra với posting đã xảy ra nhưng acknowledgement chậm.

### L. Complete delivery và split criteria

Hai items60/40 có complete-delivery agreement nhưng khác shipping points. Người dùng muốn một delivery 100 và đề nghị đổi shipping point của item 40 cho giống item 60.

Giải thích vì sao agreement chưa đủ để quyết định thay đổi. Nêu thông tin cần chuyển cho owner để có phương án hợp lệ.

## 18. Tự đối chiếu bài tập

| Bài | Kết quả và lập luận chính |
|---|---|
| A | Chưa delivery 40; chưa GI 100; stock 120. Created60 chỉ chứng minh assignment/planning của60, chưa là GI hoặc receipt. |
| B | Creation-open 0; delivery chưa GI 40; net GI 60; stock 60. “0 là chưa cần tạo delivery thêm; B 40 vẫn phải thực hiện GI.” |
| C | Chưa được tạo bù chỉ vì picked 38 khi B vẫn40. Sau adjustment/GI: active98, net GI 98, residual 2, stock 22. Cần B 38, source residual 2 và warehouse assignments nhất quán. |
| D | Chưa thể gọi giao đủ/complete theo main. Có thể xin authorized agreement change cho lần3, hoặc authorized closure2 nếu customer/policy chấp nhận; giữ history/reason và đọc status. |
| E | Operational open 0; physical98%; closed shortfall 2; không tạo GI 2 giả hoặc inventory movement cho phần không giao. |
| F | Active100, net GI 0, stock 120. Row100 là trạng thái cũ theo đề, không cộng với active60/40 thành200. |
| G | Net GI 60; stock 60; trong B chưa GI 38; chưa delivery 2; chưa GI tổng40. Reversal không tự xóa B nên source chưa tự mở40. |
| H | Parent và batch detail là hai cấp của cùng60. Residual4 BOX =40 EA; phải quy đổi trước phép trừ. |
| I | Stock 25; gross outbound 100; return 5; net inventory outbound 95. Original order không tự mở5; replacement/credit cần process riêng. |
| J | Giữ order/item 20 và order/item 30 tương ứng. Phân bổ source contribution20/30, không gán toàn50 cho từng order. |
| K | Tra event/correlation, queue và target material document/status. Không manual post rồi replay khi chưa biết posting hiện có; cùng event phải được xử lý thành một business GI 38. |
| L | Complete agreement không xóa logistics incompatibility. Kiểm shipping-point determination, destinations, dates, supported grouping và yêu cầu khách; sửa dữ liệu chỉ khi dữ liệu thực sự sai và owner xác nhận. |

### 18.1. Giải thích thêm bài C

Ngay trước adjustment:

~~~text
A 60 GI.
B 40 active, trong đó picked 38 và phần chưa pick2.
Source chưa có delivery 0.
Net GI 60.
Stock 60.
~~~

Sau adjustment hợp lệ nhưng trước GI:

~~~text
A 60 GI.
B 38 active chưa GI.
Source chưa có delivery 2.
100 = 60 + 38 + 2.
Stock 60.
~~~

Sau GI B 38:

~~~text
100 = 98 + 0 + 2.
Stock 120 − 98 =22.
~~~

Picked không thay net GI; adjustment không tự là stock decrease; GI mới làm giảm stock trong fixture. Ba actions phải có checkpoint riêng.

### 18.2. Giải thích thêm bài G

Sau reversal, không dùng “cumulative GI gốc98” làm net GI. Phải trừ reversal38:

~~~text
Gross outbound postings98 − reversal38 = net GI 60.
Opening stock 120 − net GI 60 = stock 60.
~~~

Delivery B vẫn38 theo đề, nên creation-open chỉ2. Nếu report lấy order 100 − net GI 60 =40 rồi đặt nhãn “có thể tạo delivery 40”, report đã nhầm measure.

## 19. Triage nhanh khi số không khớp

| Hiện tượng | Kiểm trước | Hướng xử lý |
|---|---|---|
| Order 100 tạo hai delivery | Cùng run hay khác run; criteria/source dates | Split analysis và creation log; xác nhận design |
| Due-list không có40 | Horizon, due dates, block, active assignment | Giải thích selection; không tạo bù thủ công |
| Creation-open 0 nhưng kho còn40 | Active delivery chưa GI và warehouse mapping | Theo dõi execution; không gọi source complete theo GI |
| Picked38 nhưng source residual 0 | Delivery còn40 không, adjustment đã save/ack chưa | Hoàn tất supported quantity adjustment |
| Delivery 38 nhưng warehouse task40 | Owner, queue, task/HU state | Đồng bộ bằng process, không sửa report |
| GI 98, status complete | Tolerances/closure/order version | Phân biệt authorized shortfall với missing quantity |
| Maximum reached còn2 | Agreement và counting semantics | Business resolution, không tự xóa2 |
| GI reverse nhưng source không mở40 | Delivery assignment còn38 | Đọc đúng bridge, xử lý delivery tiếp nếu được phép |
| Return5 nhưng original không mở | Returns/replacement flow | Quyết định replacement/credit đúng process |
| Report quantity gấp đôi | Parent/batch/HU/task/serial joins | Chỉnh grain và active/history selection |
| Kho và ERP lệch tại một cutoff | Event/posting/receive times và queues | Reconcile references trước retry |
| Output vẫn100 sau split60/40 | Version và output status | Source correction/reissue, kiểm recipients |
| Hai invoices cho một delivery | Billing criteria/subsequent documents | Phân tích billing riêng, không gọi delivery duplicate |

### 19.1. Câu hỏi quyết định trước correction

~~~text
Con số này đo order demand, delivery assignment, picked hay GI?
Đang so cùng UoM và cùng cutoff chưa?
Có canceled/superseded/snapshot rows không?
Document nào đang giữ residual?
Có closure/rejection/order change hay returns không?
Action được đề nghị sẽ đổi demand, execution hay chỉ reporting?
Ai sở hữu action và dependency nào phải xử lý trước?
Sau action, readback nào chứng minh không lost/duplicate quantity?
~~~

Nếu chưa trả lời được document nào giữ residual, chưa đủ căn cứ tạo thêm delivery.

## 20. Tiêu chí hoàn thành và kết quả cần bàn giao

### 20.1. Main OD214

Bài thực hành main đạt khi có evidence cho toàn bộ sequence, đặc biệt:

- A 60, B 38, C 2 cùng trace về SO214/item 10 và không overlap.
- Tại S3, creation-open 0 được phân biệt với GI-open 40.
- Tại S4, ERP/warehouse quantity 38 nhất quán và source residual 2 thật.
- Tại S5, net GI 98, residual 2, stock 22; không đóng thiếu ngoài policy.
- Tại S6, net GI 100, residual 0, stock 20.
- Active document quantity, movement quantity và stock bridge dùng đúng grain/UoM/cutoff.
- Không lấy batch/HU/task rows hoặc integration copies làm demand thêm.

Các partial/complete/split/reverse/return clones có acceptance riêng theo đề. Main pass không thay cho pass các capabilities không có trong tenant.

### 20.2. Kết quả phân tích chức năng

Bàn giao một lời giải có thể kiểm tra lại:

~~~text
Hiện tượng:
Split hoặc partial nào, xảy ra khi tạo hay sau tạo?

Nguyên nhân:
Selection/data/agreement/configuration/extension/execution/integration/reporting?
Evidence nào chứng minh, phần nào còn là giả thuyết?

Quantity:
Original/effective demand, active assignment, net GI,
delivery chưa GI, chưa có delivery, closed shortfall nếu có.

Trạng thái:
Source/delivery/warehouse/GI/billing theo scope và cutoff.

Kết luận:
Đúng thiết kế / cần sửa / chưa đủ evidence.
Expected/actual và tác động business.

Hành động:
Owner, supported correction, dependencies và readback cần có.
~~~

Không chốt “delivery split đúng” chỉ vì tổng60+40=100. Còn phải đúng destination, source references, agreements, execution và status. Cũng không chốt “quantity mất” chỉ vì một due-list tại hôm nay không hiện phần tương lai.

### 20.3. Năng lực sau bài

Người học cần giải thích được một phần quantity đang ở nguồn, trong delivery, đã GI hay đã được đóng có lý do. Từ đó mới chọn tạo tiếp, chờ execution, điều chỉnh quantity, subsequent split hoặc correction phù hợp.

Một kết luận tốt nói được cả **tại sao có những documents đó** và **mỗi EA của nhu cầu100 hiện được đại diện ở đâu**, với evidence đủ để người khác đọc lại.

## 21. Nguồn tham khảo và cách áp dụng

Các nguồn chính thức dưới đây hỗ trợ khái niệm; behavior chi tiết cần đối chiếu đúng release/deployment của hệ thống thực hành:

1. [Processing Outbound Deliveries — SAP Learning](https://learning.sap.com/courses/configuring-delivery-processing-in-sap-s-4hana-sales/processing-outbound-deliveries_b8469ca3-2805-479e-9d90-be9b3d407a41): grouping, order combination, split criteria và phân tích.
2. [Subsequent Outbound Delivery Split — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c9b5e9de6e674fb99fff88d72c352291/d01abf53d25ab64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.002): chia delivery hiện có và điều kiện thực hiện.
3. [Working with Outbound Deliveries — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/7e1bbf53d25ab64ce10000000a174cb4.html): nhu cầu chia theo vận tải và xử lý HUs.
4. [Customer Materials — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/03c04db2a7434731b7fe21dca77440da/818ca99efeea42bcbe995cbe8c6b24be.html): các thuộc tính partial delivery, maximum, minimum quantity và tolerances.
5. [Processing Goods for Shipping — SAP Learning](https://learning.sap.com/courses/processes-in-sap-s-4hana-ewm-jp/processing-goods-for-shipping): chứng từ và goods issue trong EWM, phản hồi về ERP.
6. [Batch-Specific Units of Measure in Logistics — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4eb099dbc8a6435c9b36a854a7e05522/7cfeb753128eb44ce10000000a174cb4.html): quantity/conversion phụ thuộc batch.

Các mã OD214 và clones, số lượng, checkpoints, tests và bài tập là fixture minh họa của bài. Chúng không đại diện cho một lần chạy SAP đã được xác minh. Khi thực hành, thay IDs bằng chứng từ lab thật và ghi actual/evidence vào mẫu kết quả.
