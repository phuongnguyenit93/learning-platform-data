# Liên kết quản lý batch hoặc serial number với yêu cầu giao hàng

## 1. Mục tiêu của kiểm tra danh tính hàng giao

Một delivery có đủ quantity chưa chứng minh hàng giao đáp ứng yêu cầu. Với batch-managed material, phải xác định đúng lô, thuộc tính, tình trạng và hạn dùng. Với serialized material, phải xác định đúng từng đơn vị vật lý và lịch sử của nó.

Bài học nối:

~~~text
Customer/source requirement
→ Material management settings
→ Batch selection hoặc serial assignment
→ Stock và warehouse execution
→ Delivery item/child items/HU nếu có
→ PGI và actual goods-movement identity
→ Trace tới customer, return hoặc correction
~~~

Mục tiêu là giao đúng hàng có thể truy vết, không chỉ làm các field bắt buộc hết trống.

### 1.1. Kết quả cần đạt

Người học cần có thể:

- Phân biệt batch, serial number, material, HU và supplier lot.
- Xác định batch management/serial profile thực tế của material/plant.
- Đọc yêu cầu khách hàng về specification, shelf life và số lô được phép.
- Tách selection criteria, sort sequence và quantity proposal.
- Kiểm batch split không đếm parent và subitems hai lần.
- Đối chiếu serial count, distinct identity, stock location/status và physical labels.
- Kiểm sự nhất quán giữa delivery, warehouse tasks/HUs và posted movement.
- Xử lý shortage, manual override, đổi ngày và retries có kiểm soát.
- Truy giao hàng và return bằng actual identities, không tạo batch/serial mới để che lỗi.

### 1.2. Phạm vi sản phẩm

Bài tập trung vào SAP S/4HANA Delivery Management/SD kết hợp Batch Management, Serial Number Management và Inventory Management. Nếu có WM/EWM/HU, cần kiểm mapping và execution ở lớp tương ứng.

Không dùng SAP Digital Manufacturing, SAP Business ByDesign, SAP Business One hoặc một giải pháp ngành làm nguồn quy trình chung cho mọi outbound delivery.

Các apps, profile procedures, characteristic fields và integration capabilities phụ thuộc edition/release/scope. Ghi actual environment trước khi dùng mã hoặc navigation.

### 1.3. Dữ liệu và trạng thái thực hành

Lượt giao bài không có PRACTICE_CONTEXT. Các ca bên dưới là dữ liệu học tập độc lập, không lấy stock hoặc chứng từ của bài khác.

Các mã batch/serial, materials và document labels là giả định. Không phải actual SAP data. Execution hiện tại là NOT RUN; bảng số học và test outcomes là expected results theo assumptions.

Không tạo giả log, ảnh màn hình hoặc số material document để hoàn thành bài. Khi thiếu environment/quyền/data, ghi BLOCKED hoặc NOT RUN theo scope.

### 1.4. Ba mức “đúng”

| Mức | Câu hỏi |
|---|---|
| Đúng quantity | Tổng lượng được phép giao có đủ và không trùng không? |
| Đúng identity/eligibility | Đúng batch/serial, location/status/specification không? |
| Đúng evidence/history | Actual physical scan và posted documents có nối được tới customer không? |

Một tổng50EA đúng không làm batch hết hạn thành hợp lệ. Một list5serial không đúng nếu một serial được lặp hai lần. Một field đã nhập không chứng minh nhãn trên hàng khớp.

## 2. Phân biệt các đối tượng

### 2.1. Material và batch

Material định danh loại sản phẩm. Batch định danh một lượng/nhóm đồng nhất thuộc material với các specifications/lịch sử riêng.

SAP mô tả batch luôn gắn với material; keys bao gồm material/batch và plant khi batch level làm plant relevant. Nguồn: [SAP Help – Batch](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f340785101c548c9beeda9284efd18a0/8bfeb753128eb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2025.001).

Không tìm batch chỉ bằng chuỗi “L001” rồi bỏ qua material/system/plant context.

### 2.2. Batch level phải đúng edition

SAP S/4HANA Cloud Public Edition nêu batch numbers unique tại material level và level này không đổi trong configuration. Nguồn: [SAP Help – Batch Number Assignment](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/bcfdb753128eb44ce10000000a174cb4.html?locale=en-US).

Các deployments khác có batch-level context khác. Trong hồ sơ, ghi actual level và full keys; không hướng dẫn đổi batch level để làm hai batches trùng tên thành một.

Plant/storage location vẫn quan trọng cho stock dù batch identity có thể unique across plants theo material.

### 2.3. Material và serial number

Serial number phân biệt từng đơn vị của material. SAP dùng serial để trace individual material qua goods movements và delivery. Nguồn: [SAP Help – Working with Serial Numbers in Deliveries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/7e1cbf53d25ab64ce10000000a174cb4.html).

Trong standard context được SAP FAQ mô tả, identity là combination material+serial; cùng chuỗi serial có thể tồn tại ở material khác. Nguồn: [SAP Help – Serial Number Management FAQ](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/abea6043acbc42c4b4efa19ffd887961.html).

Do đó không kết luận duplicate toàn hệ thống chỉ vì cùng text serial ở hai material khác nhau. Ngược lại, không chấp nhận một thiết bị khác material chỉ vì serial text giống yêu cầu.

### 2.4. Batch và serial có thể cùng áp dụng

Một material có thể được quản lý theo batch và từng unit có serial theo thiết kế.

Khi đó một shipped unit cần giữ liên kết:

~~~text
Material
Batch
Serial number
Plant/storage location/stock context
Delivery/item or subitem
HU nếu có
Posted material document
Customer/ship-to
~~~

Đủ serial count nhưng serial thuộc batch khác vẫn có thể không đáp ứng yêu cầu. Không coi batch và serial là lựa chọn luôn loại trừ nhau.

### 2.5. HU khác batch và serial

HU là đơn vị đóng gói/xử lý logistics. Một batch có thể nằm trong nhiều HUs. Một HU có thể chứa nhiều product items theo rules. Serial là identity của sản phẩm, không phải carton label.

Ví dụ:

- BatchB có30EA.
- HU1 chứa20EA củaB.
- HU2 chứa10EA củaB.

Không có hai batches chỉ vì có hai HUs. Nếu sản phẩm serialized, mỗi EA có serial riêng và phải nằm trong correct HU/item nếu scope yêu cầu.

### 2.6. Supplier batch khác internal batch

Một supplier lot/reference có thể được lưu cùng internal batch nhưng không tự là cùng key. Cần mapping đúng, đặc biệt khi một supplier lot được nhập nhiều lần/locations hoặc từ different suppliers.

Trace sheet nên lưu cả internal material/batch và supplier/reference khi relevant. Không thay internal batch number bằng supplier text để bỏ qua batch master.

### 2.7. Batch classification khác stock availability

Batch attributes trả lời sản phẩm có specifications gì. Stock data trả lời quantity ở đâu và ở tình trạng tồn nào. Batch status, quality stock và commercial customer acceptance là các lớp có thể khác nhau.

Một batch:

- Đạt specification nhưng hết available stock.
- Có stock nhưng bị quality hold.
- Không restricted nhưng không đủ remaining shelf life.
- Đúng hạn dùng nhưng không đúng customer characteristic.

Cần kiểm cả eligibility và availability, không dùng một flag để thay mọi điều kiện.

## 3. Chuyển yêu cầu giao thành điều kiện kiểm

### 3.1. Requirement sheet

~~~text
Source order/customer/material:
Delivery item/quantity:
Delivery/arrival date used by requirement:
Required specification/characteristics:
Minimum remaining shelf life:
Days or percentage:
Date-counting convention:
Batch mixing allowed:
Maximum number of batches if any:
Requested/preassigned batch:
Serial requirement:
Existing-only or allowed creation:
Specific serials requested:
Allowed stock/location/status:
HU/packing requirements:
Physical-label evidence:
Owner/approval of requirement:
~~~

“Lấy lô mới” hoặc “giao hàng còn hạn” chưa đủ để viết expected selection. Cần criterion đo được.

### 3.2. Yêu cầu lô đơn khác cho phép split

Với order50EA, eligible batches30 và35:

- Nếu split được phép, total65 có thể đủ.
- Nếu một lô duy nhất bắt buộc, không batch nào đủ50.
- Không chọn restricted70EA để chữa single-batch shortage.

Test phải giữ đúng policy. Nếu customer đồng ý đổi, lưu amendment/approval rồi test lại; không tự bật split để làm order pass.

### 3.3. Shelf life: ngày tham chiếu là yếu tố bắt buộc

“Còn30ngày” có thể tính tại:

- Planned goods issue.
- Planned customer delivery.
- Actual receipt.
- Một date khác theo hợp đồng/process.

Phải nêu rõ date và actual characteristic mapping. SAP search-strategy documentation mô tả remaining shelf life và delivery-date characteristics dùng để chọn batches động. Nguồn: [SAP Help – Definition of a Batch Search Strategy](https://help.sap.com/docs/SAP_S4HANA_CLOUD/2bba750d1e124e1ea2a039bb1cd9b6c5/16feb753128eb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2608.500).

Không lấy ngày người dùng mở màn hình thay ngày mà requirement muốn kiểm.

### 3.4. Days và percentage không thay nhau

Minimum30days khác minimum30% total shelf life. Muốn dùng percentage cần production date/total shelf life và correct calculation/configuration.

Các ca chính của bài dùng calendar-day differences:

~~~text
Remaining days = Expiration date - Customer delivery date
Accepted if remaining days ≥ required minimum
~~~

Không tính cả hai ngày theo kiểu inclusive trong ví dụ. Đây là convention của bài; actual SAP characteristic/date logic phải được đối chiếu trước so số.

### 3.5. FEFO chỉ sắp thứ tự các lô hợp lệ

FEFO trong test nghĩa chọn earliest-expiring eligible stock trước. Nó không cho phép lấy batch expired hoặc shelf-life-insufficient.

Thứ tự hợp lý:

~~~text
Requirement/specification/status filter
→ Availability
→ Sort eligible candidates
→ Quantity proposal/split
~~~

Nếu chỉ sort mọi batch theo expiration rồi lấy đầu tiên, test đã bỏ qua selection.

### 3.6. Specific serial requirement

Nếu khách yêu cầu đúng serial trong approved order, phải kiểm exact identity, không chỉ đủ số lượng. Nếu không có specific serials, vẫn cần đúng material/plant/location/status và physical scan.

Không thay một serial requested bằng một serial tương đương về model mà không có correction/approval phù hợp.

### 3.7. Physical trace

Các fields có thể đúng nhưng hàng thực tế khác. Trong execution cần planned identity và scanned/confirmed identity:

| Planned | Physical/actual |
|---|---|
| BatchB30EA | Scan batchB trên actual picked quantity |
| SerialSN101 | Label/device serialSN101 |
| HU-H1 | Correct HU contents |
| Delivery item | Actual staged/shipped item |
| Customer requirement | Certificate/label/output theo scope |

Không nhập số từ màn hình để thay việc scan/kiểm physical label mà test requirement đòi hỏi.

### 3.8. Requirement ownership

Sales/customer owner xác nhận commercial requirement. Quality/batch owner xác nhận specifications/status/expiration data. Warehouse xác nhận physical selection. Configuration owner thiết kế enforcement. Không để người picking tự sửa SLED hoặc batch status để làm hàng đủ điều kiện.

## 4. Chuẩn bị batch management và search controls

### 4.1. Master/configuration baseline

Kiểm:

- Material batch-management relevance trong actual scope.
- Batch level/key.
- Batch master/classification.
- Required characteristics/values.
- Expiration/production dates theo setup.
- Batch status và stock types.
- Plant/storage location quantities.
- Search procedure/strategy type/records.
- Selection class.
- Sort sequence.
- Quantity proposal và allowed split.
- Trigger tại sales order, delivery hoặc warehouse.

Không cần thay toàn bộ setup để chẩn đoán một delivery. Đọc exact controls của material/customer đang kiểm.

### 4.2. Search procedure, strategy và record

SAP mô tả batch determination tìm search procedure/valid strategy, dùng selection characteristics, kiểm availability, sort theo rule rồi đề xuất quantity. Nguồn: [SAP Help – Batch Determination](https://help.sap.com/docs/SAP_S4HANA_CLOUD/61e246f4b34c4e1790d8b7651c0b40a8/0dfeb753128eb44ce10000000a174cb4.html).

Khi không tìm batch, kiểm từng bước:

1. Trigger có chạy không?
2. Có procedure/strategy phù hợp không?
3. Actual keys/customer/material/plant/date đúng không?
4. Selection criteria là gì?
5. Candidate nào bị loại vì specifications/status?
6. Quantity khả dụng bao nhiêu?
7. Sort/proposal/split controls gì?

Không tạo thêm stock trước khi biết quantity thiếu vì physical availability hay do wrong criteria.

### 4.3. Classification và selection class

SAP Help nêu batch classification là điều kiện cần cho batch determination, đồng thời phân biệt standard characteristics dùng trong selection với actual batch class. Nguồn: [SAP Help – Batch Classification](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/7e40bd53e3acb64ce10000000a174cb4.html).

Không sao chép mọi characteristic trong search strategy vào batch class. Một số dynamic/reference characteristics có rules riêng. Khi chưa hiểu mapping, ghi field/class evidence và owner thay vì thêm characteristic để thử.

### 4.4. Sort sequence

SAP cho phép ascending/descending theo characteristics trong sort sequence, với restrictions riêng cho một số fields. Nguồn: [SAP Help – Definition of a Batch Sort Sequence](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4eb099dbc8a6435c9b36a854a7e05522/9d6c49f60a1840959a70a852f5db168f.html).

Trong test FEFO, xác nhận actual expiration-date ordering. Không mặc định số batch nhỏ hơn nghĩa expired sớm hơn; batch labels không phải date data.

Nếu cùng expiry, cần tie-breaker hoặc chấp nhận nhiều results hợp lệ theo design. Không đánh FAIL chỉ vì system chọn batch khác cùng rank mà policy không quy định tiếp.

### 4.5. Order batch đã chỉ định và delivery determination

SAP Help nêu nếu batch đã được specified trong sales order, batch được copy sang delivery và không đổi tại delivery trong flow được mô tả. Nguồn: [SAP Help – Batch Determination for Deliveries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/55feb753128eb44ce10000000a174cb4.html).

Do đó một delivery không tự chọn FEFO khác có thể do source batch đã cố định. Kiểm source requirement/copy context trước khi báo sort rule sai.

Không xóa source batch để né customer-specific requirement. Cần approved amendment và downstream-consistency check.

### 4.6. Manual determination có nhiều action khác nhau

SAP phân biệt New Batch Determination, Change Batch Determination và Display; new determination có thể discard selections cũ và reset quantities của discarded batches, trong khi change có phạm vi khác. Nguồn: [SAP Help – Trigger Manual Batch Determination for Deliveries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/58feb753128eb44ce10000000a174cb4.html).

Trước action, lưu current selections và warehouse/picking state. Không nhấn “new” nhiều lần trên item đã picked để thử mà không hiểu hệ quả.

Display analysis là lựa chọn phù hợp khi chỉ cần diagnosis.

### 4.7. Batch check và manual override

Manual entry không tự miễn specification/shelf-life/status constraints. Kiểm actual batch-check behavior và message severity.

Nếu approved process cho exception:

- Lưu reason và authority.
- Không sửa true SLED/quality data.
- Ghi requirement đã thay đổi hay chỉ exception nào được chấp nhận.
- Kiểm shipping/output/trace và downstream consistency.

Không đổi expiration date để một batch thiếu hạn dùng thành “đạt”. Sửa master date chỉ khi có bằng chứng dữ liệu sai và owner xác nhận.

### 4.8. Date/status changes trước PGI

Selected batch có thể mất eligibility sau khi:

- Delivery/arrival date dời.
- Batch bị quality restriction.
- Stock được chuyển/đã issue cho nhu cầu khác.
- Specification updated.
- Customer đổi minimum shelf life.
- Physical picking khác planned batch.

Cần revalidate theo process trước shipping. Không dùng snapshot determination cũ làm bằng chứng đủ cho mọi thay đổi sau.

## 5. Chuẩn bị serial-number controls

### 5.1. Profile là điều kiện xử lý

SAP mô tả serial profile ở material/plant xác định business procedures nào có thể, phải, tự động hoặc không serialization, cũng như existing/new serial và stock-check behavior. Nguồn: [SAP Help – Serial Number Profile](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/960eb753128eb44ce10000000a174cb4.html?form=MG0AV3).

Không dùng việc field Serial Numbers hiện trên UI để kết luận mandatory ở mọi stage. Cần actual profile/procedures.

### 5.2. Count theo serialized unit

Trong case đơn giản serialized từng EA:

~~~text
Delivery quantity5EA
Required5 valid distinct material-serial identities
~~~

Nếu sales UoM làBOX, xác định conversion và serialized base unit. Không gán một serial cho1BOX chứa10serialized units chỉ vì delivery quantity là1.

Không dùng serial text length hoặc numeric sequence làm quantity.

### 5.3. Existing-only và allowed creation

Một process có thể cho tạo serial master khi delivery hoặc goods movement; process khác yêu cầu serial đã tồn tại.

SAP master-data documentation nêu profile điều khiển transactions, new/existing serials và equipment creation. Nguồn: [SAP Help – Maintaining Master Data for Serial Numbers in Shipping](https://help.sap.com/docs/SAP_ERP_SPV/072e1e902dfa4546970c7966a47c42da/811cbf53d25ab64ce10000000a174cb4.html).

Không tự generate serial để lấp số lượng thiếu nếu hàng thực tế có serial nhà sản xuất đã biết hoặc profile existing-only. Nếu cho creation, serial mới phải gắn đúng physical unit theo approved numbering process.

### 5.4. Mandatory assignment và PGI gate

SAP nêu khi serials mandatory trong delivery, phải enter serials cho relevant items trước PGI trong flow được mô tả. Nguồn: [SAP Help – Assigning Serial Numbers in Deliveries](https://help.sap.com/docs/SAP_ERP/072e1e902dfa4546970c7966a47c42da/841cbf53d25ab64ce10000000a174cb4.html?version=6.17.latest).

Test cần đọc actual stage của validation: entry, save, picking confirmation hay PGI. Không khẳng định mọi invalid assignment bị chặn ngay tại một field; một số checks diễn ra muộn hơn tùy setup.

Expected business control là không post shipment với wrong/missing identities theo requirement.

### 5.5. Stock consistency

Serial count đủ chưa chứng minh serial có ở plant/location/stock type của delivery. SAP Inventory Management có stock-check settings để phản ứng khi serial stock data không nhất quán. Nguồn: [SAP Help – Serial Numbers in Inventory Management](https://help.sap.com/docs/SAP_S4HANA_CLOUD/adbae5bcd5994f159bf2847a11397b61/e40eb753128eb44ce10000000a174cb4.html).

Kiểm:

- Correct material.
- Correct plant/storage location.
- Stock type/special stock.
- Current status/location.
- Previous shipment/return.
- Profile/procedure và actual error behavior.
- Physical existence.

Không chuyển warning thành pass nếu business requirement đòi strict stock consistency mà configuration chưa enforce.

### 5.6. Equipment không đồng nghĩa serial

Một serial có thể có hoặc không có equipment master theo profile/process. Không tạo equipment hàng loạt chỉ để tìm serial trong một app đang filter Equipment Data Exists.

Nếu không thấy serial, kiểm material/key/filter/authorization và equipment filter trước khi tạo master mới.

### 5.7. Scanner và normalization

Đọc exact value từ physical label/payload:

- Leading zeros.
- Letter case nếu process nhạy.
- Prefix/check digits.
- Whitespace/formatting.
- Material mapping.
- Duplicate scans.

Không tự bỏ số0 đầu hoặc đổi case để làm match khi chưa biết numbering rules. Nếu interface normalization cần thiết, nó phải được xác định và test riêng.

### 5.8. Một list đủ dòng có thể vẫn sai

Ví dụ delivery5EA:

~~~text
SN101
SN102
SN102
SN104
SN105
~~~

Có5dòng nhưng chỉ4distinct serials. Không nhập thêm serialSN106 khi physical unit thứ3 thực sự làSN103 mà bị scan nhầm. Sửa mapping/scan đúng sự thật.

Cần quantity check, distinct identity check và stock/physical check riêng.

### 5.9. Serialization ở LE và EWM

EWM có các mức serialization và điểm ghi nhận khác nhau. Document-level và stock-level serialized processes không phải cùng control với một LE profile code.

SAP Best Practices phân biệt document serialization có thể nhập tại outbound delivery order, còn stock-level serials đã được ghi khi confirm picking tasks trong process được mô tả. Nguồn: [SAP Help – Enter Serial Number for Outbound Delivery Order](https://help.sap.com/docs/s4hana-cloud-best-practices/produce-and-sell-standard-products-warehouse-managed-54v-cz/enter-serial-number-for-outbound-delivery-order-optional?version=2608).

Không dùng manual list trong ERP để thay việc confirm đúng serial ở warehouse nếu actual design yêu cầu stock-level tracking.

## 6. Ca B1: batch đáp ứng hạn dùng còn lại và split50EA

### 6.1. Baseline độc lập

~~~text
Test reference: B1-SHELF
Material: MAT-B1
Plant: P-B1
Storage location: S-B1
Customer: CUST-B1
Source order label: SO-B1
Delivery label: DEL-B1
Delivery quantity: 50EA
Planned goods issue date: 20/12/2026
Customer delivery date used by requirement: 23/12/2026
Minimum remaining shelf life at customer delivery: 30calendar days
Execution: NOT RUN
~~~

Assumptions:

- Material batch-managed, unitEA.
- Customer cho phép tối đa2batches cho delivery này.
- Search strategy chọn đúng customer/material/plant.
- Selection enforce minimum30days tại23/12/2026 và permitted batch/stock status.
- Sort eligible batches theo SLED ascending, FEFO.
- Quantity proposal lấy đủ từ batch sớm trước rồi phần còn lại từ batch tiếp.
- No other demands/movements.
- No UoM conversion, batch-specific potency, serials hoặc mandatoryHU.
- Basic IM/shipping, no EWM/WM task integration.
- Không specific batch được cố định trên sales order.
- Chỉ quantities đủ eligibility mới được xuất.
- No unit costs được cung cấp; bài không tính FI amount.

### 6.2. Candidate batches

| Batch | QtyEA | Stock/status cho case | Expiration date | Ghi chú |
|---|---:|---|---|---|
| B-A |40 |Unrestricted/permitted status |20/01/2027 |Không đủ remaining shelf life tại customer date |
| B-B |30 |Unrestricted/permitted status |31/01/2027 |Candidate |
| B-C |35 |Unrestricted/permitted status |15/02/2027 |Candidate |
| B-D |20 |Restricted; không được giao theo requirement |15/03/2027 |Bị loại bởi status |
| B-E |10 |Ledger stock còn ghi nhận, không permitted vì expired |10/12/2026 |Bị loại bởi expiry |

~~~text
Total physical/book quantity = 40 + 30 + 35 + 20 + 10 = 135EA
~~~

Không gọi135EA là available cho customer requirement này. Physical stock và eligible delivery quantity là hai population khác nhau.

B-E còn hiện trong inventory không có nghĩa được giao. Case không giả định hệ thống tự chuyển mọi expired stock sang blocked stock.

### 6.3. Shelf-life threshold

Theo convention của bài:

~~~text
Customer date23/12/2026 + minimum30days
= Minimum acceptable expiration22/01/2027
~~~

| Batch | Expiration minus23/12/2026 | Shelf criterion |
|---|---:|---|
| B-A |28days |Fail |
| B-B |39days |Pass |
| B-C |54days |Pass |
| B-D |82days |Pass về days nhưng fail status |
| B-E |-13days |Fail |

B-D đủ days nhưng không eligible tổng thể. Không cộng quantity20 củaB-D chỉ vì expiry xa.

### 6.4. Vì sao không kiểm tại ngàyPGI

~~~text
B-A at20/12/2026:
20/01/2027 - 20/12/2026 = 31days

B-A at customer date23/12/2026:
20/01/2027 - 23/12/2026 = 28days
~~~

Nếu dùngPGI date, B-A trông đạt30days. Requirement là customer date nên B-A bị loại. Khi chạy SAP, phải chứng minh actual dynamic date/characteristic mapping dùng đúng23/12.

### 6.5. Selection trước sort

~~~text
Excluded:
B-A40EA — insufficient shelf life
B-D20EA — restricted
B-E10EA — expired

Eligible:
B-B30EA
B-C35EA
Total65EA
~~~

Đây là expected selection theo assumptions, chưa phải actual log. Nếu actual result khác, đọc criteria/date/status/availability trước khi đổi sort.

### 6.6. FEFO và quantity proposal

Eligible order làB-B trướcB-C theo expiration date.

~~~text
Required50EA
Take B-B30EA
Remaining20EA
Take B-C20EA
Remaining0
Batch count2, đúng maximum2
~~~

Không chọnB-C35 trướcB-B nếu requirement strict FEFO và không có criteria khác. Khi cùng sort rank, chỉ đánh FAIL nếu approved design quy định tie-breaker mà actual không theo.

### 6.7. Delivery batch split

| Delivery level | Batch | QtyEA | Meaning |
|---|---|---:|---|
| Main item10 |Aggregate |50 |Requirement/parent representation |
| Batch childA |B-B |30 |Physical batch portion |
| Batch childB |B-C |20 |Physical batch portion |

Child IDs trong bảng là nhãn minh họa, không phải numbering chuẩn.

~~~text
30 + 20 = 50
Không cộng50 + 30 + 20 = 100
~~~

SAP mô tả batch split tạo subitems cho các contributing batches; billing main/subitems có controls riêng về quantity/value representation. Nguồn: [SAP Help – Flexible Billing of Batch Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/cdcfaf28af0949dba769fea8e9081636.html).

Không suy billing semantics từ một delivery aggregate. Bài đang kiểm delivery identities và physical quantity.

### 6.8. Picking khớp selected batches

Evidence cần giữ:

- B-B30 physical units.
- B-C20 physical units.
- Correct plant/location.
- Labels khớp batch master.
- Không substitution B-A/B-D/B-E.
- Picked quantities/status ở đúng relevant level.
- Không issue thêm khi scanner gửi lại cùng event.

Nếu actualB-C18 thay vì20, picked total48 chưa đủ50. Không xác nhận20 khi chỉ có18.

### 6.9. Checklist trướcPGI

~~~text
[ ] Source requirement50EA đúng
[ ] Customer date23/12 và minimum30days đúng
[ ] Current batch/status/SLED được xác minh
[ ] Actual selection/sort/proposal match design
[ ] B-B30 + B-C20 = 50
[ ] Batch-count limit2 đạt
[ ] Physical labels/picking đúng
[ ] Không có date/status/requirement change chưa revalidate
[ ] Relevant gates/period/authorization đạt
[ ] Đọc lại actual movement references nếu post
~~~

Batch assignment đã lưu không chứng minh đãPGI hoặc hàng đã đến khách.

### 6.10. Expected stock sau authorizedPGI

| Batch | Opening | Issue | Ending |
|---|---:|---:|---:|
| B-A |40 |0 |40 |
| B-B |30 |30 |0 |
| B-C |35 |20 |15 |
| B-D |20 |0 |20 |
| B-E |10 |0 |10 |
| Total |135 |50 |85 |

~~~text
135 = 50 + 85
Eligible remaining = B-C15EA nếu không có change khác
Excluded quantities still held = 70EA
15 + 70 = 85
~~~

Excluded không phải write-off/destruction. Không giảm B-A/D/E chỉ vì không được chọn cho delivery này. Bài không có unit cost để tính giá vốn; actual FI effects cần evidence riêng.

### 6.11. Branch B1-SINGLE — Chỉ một batch

Reset baseline, thay requirement thành single-batch50EA.

EligibleB-B30 vàB-C35. Không batch nào đủ50. Total65 không giải quyết single-batch requirement.

Expected là shortage/hold hoặc customer amendment theo approved process. Không dùng restricted stock, đổi nhãn hoặc tạo new batch giả để gom hai lô thành một. Nếu có nghiệp vụ mixing/repacking thật, cần process và trace riêng.

### 6.12. Branch B1-DELAY — Arrival05/01/2027

Reset baseline trướcPGI; date mới05/01/2027, minimum30days.

~~~text
New minimum acceptable expiry04/02/2027
~~~

| Batch | Remaining tại05/01 | Eligibility |
|---|---:|---|
| B-A20/01 |15days |Fail |
| B-B31/01 |26days |Fail |
| B-C15/02 |41days |Pass |
| B-D15/03 |69days |Fail status |
| B-E10/12 |-26days |Fail |

~~~text
Eligible35EA
Required50 - eligible35 = shortage15EA
~~~

Không giữ allocationB-B30+B-C20 chỉ vì nó đúng tại date cũ. Revalidate cùng warehouse state.

### 6.13. Nếu partial35 được authorized

Đây là lựa chọn nghiệp vụ bổ sung:

- Customer/policy cho phép ship35, remaining15.
- Delivery revised35 bằng supported action.
- B-C35 được pick/PGI.
- Source còn15 nếu chưa có cancellation được duyệt.
- Stock cuối100EA vì135-35.

Không báo fulfilled50. Không đổi source order35 để làm mất remainder khi chưa có amendment.

### 6.14. Branch B1-STATUS — Restriction trướcPGI

Reset baseline; B-B30 được chọn rồi quality/batch owner áp restriction hợp lệ.

Expected:

- Current eligibility phản ánh restriction theo actual enforcement.
- Không issueB-B30 chỉ vì trước đó đã được chọn.
- B-C35 alone không đủ50.
- Hold/reselect/partial theo approved process.
- Warehouse user không tự gỡ batch restriction.

Giữ old selection và new status event. Không sửa history để giả vờB-B chưa từng selected.

### 6.15. Kết luận B1

> Với customer date23/12/2026 và minimum30days, eligible stock làB-B30+B-C35. FEFO/split tối đa2 cho allocation30+20, expected ending stock85. B-A có31days tạiPGI nhưng28days tại customer date nên không đạt. Branch single-batch/delay/status độc lập và chưa được thực thi trên SAP.

## 7. Ca S1: serial5EA, đúng count và đúng thiết bị

### 7.1. Baseline độc lập

~~~text
Test reference: S1-SERIAL
Material: MAT-S1
Plant: P-S1
Storage location: S-S1
Customer: CUST-S1
Delivery: DEL-S1
Delivery quantity: 5EA
Serialization unit: 1serial perEA
No batch management in this case
Execution: NOT RUN
~~~

Assumptions:

- Profile củaMAT-S1/P-S1 yêu cầu serial tại relevant delivery/GI procedures.
- Existing serials only cho test.
- Strict stock consistency theo approved profile/process.
- Không EWM/WM/HU trong baseline.
- Customer không yêu cầu specific list; phải giao đúng eligible physical units.
- Không other/concurrent movements.
- Không unit costs.
- Actual validation stage/message phải đọc từ system; expected control là không post invalid identities.

### 7.2. Candidates

| Material/serial | Current context | Eligible |
|---|---|---|
| MAT-S1/SN101 |P-S1/S-S1, permitted stock/status |Yes |
| MAT-S1/SN102 |P-S1/S-S1, permitted stock/status |Yes |
| MAT-S1/SN103 |P-S1/S-S1, permitted stock/status |Yes |
| MAT-S1/SN104 |P-S1/S-S1, permitted stock/status |Yes |
| MAT-S1/SN105 |P-S1/S-S1, permitted stock/status |Yes |
| MAT-S1/SN106 |P-S1/S-S1, permitted stock/status |Yes |
| MAT-S1/SN107 |Quality hold, không permitted |No |
| MAT-S1/SN108 |Plant khác, chưa có authorized transfer |No |
| MAT-S1/SN109 |Đã giao customer, chưa return |No |
| MAT-OTHER/SN101 |Material khác |No choMAT-S1 |

Eligible pool6units củaMAT-S1. Không cộngSN107/108/109 thành available stock tạisource location.

### 7.3. Planned và physical list

Chọn:

~~~text
MAT-S1/SN101
MAT-S1/SN102
MAT-S1/SN103
MAT-S1/SN104
MAT-S1/SN105
~~~

Expected:

- Count5.
- Distinct identities5.
- Material đúng5.
- Source stock đúng5.
- Physical labels khớp5.
- SN106 không shipped.
- No invalid candidates.

Order của serial list không phảiFEFO. Nếu actual chọnSN102–SN106 và mọi điều kiện/physical evidence đúng, nó có thể hợp lệ khi customer không yêu cầu exact list. Hồ sơ phải ghi actual list, không copy expected example cho tiện.

### 7.4. Assignment và save

Dùng chức năng serial trên authorized delivery app/process; chọn existing records hoặc scan theo design.

~~~text
Delivery/item:
Quantity5EA:
Assigned count:
Distinct material-serial count:
Plant/storage/stock-check result:
Actual selected list:
Physical scan evidence:
Save result:
~~~

Không dùng success message một mình. Đọc exact list được lưu vì selection/filter/scan mapping có thể đưa serial khác vào.

### 7.5. Branch S1-MISSING — Chỉ4serials

Reset; delivery5 nhưng listSN101–SN104.

Expected:

- Serialization chưa đủ theo mandatory requirement.
- Relevant gate ngăn posted shipment5 với only4identities.
- Actual message/stage được ghi.
- Không generate serial ngẫu nhiên để đủ count.
- Warehouse kiểm unit thứ5 và scan identity thật.

Nếu configuration optional dù requirement mandatory, ghi gap. Save được không đồng nghĩa control đạt.

### 7.6. Branch S1-DUP —5dòng,4distinct

Reset, attempted list:

~~~text
SN101, SN102, SN102, SN104, SN105
~~~

Expected control:

- Không coi đây là5distinct units.
- Xác minh physical unit bị scan nhầm.
- Không thêm một serial còn trống bất kỳ.
- Lưu actual error/checkpoint.
- No duplicate stock identity shipped.

Duplicate scan event khác hai physical units mang nhãn trùng. Trường hợp nhãn thật trùng cần quality/master/inventory owner, không chỉ đổi text trênUI.

### 7.7. Branch S1-LOCATION —SN108ởplant khác

ListSN101/102/103/104/108 có count5 và distinct5 nhưng source context không hợp lệ.

Expected:

- Stock/location check và operational review phát hiện.
- Nếu có transfer thật, phải có source posting/evidence đúng.
- Không sửa serial location field để giả vờ đã chuyển.
- Không issue5 từS-S1 khi một unit không có ở đó.

Count PASS không làm stock consistency PASS.

### 7.8. Branch S1-SHIPPED —SN109chưa return

Serial master tồn tại không đủ làmSN109 eligible. Nó đã có customer shipment, chưa có return trong case.

Đọc actual status, stock và history. Không xóa customer/delivery history hoặc tạo record cùng text để “đưa lại vào tồn”.

Nếu hàng thật đã về nhưng system chưa cập nhật, đó là reverse-logistics issue cần evidence, không phải quyền gán lại serial bằng tay.

### 7.9. Branch S1-WRONGMAT

MAT-OTHER/SN101 không thay đượcMAT-S1/SN101. Cùng text không nghĩa cùng product identity.

Test lưu material+serial. Nếu scanner chỉ gửi serial, interface phải xác định material/context đúng và phát hiện ambiguity; không lấy record đầu tiên trong kết quả tìm.

### 7.10. Trước và sauPGI

TrướcPGI:

- Delivery5 và valid distinct list5.
- Physical units khớp.
- Current source location/status khớp.
- Other gates đạt.
- Chưa có existing successfulPGI cho cùng obligation.

Sau authorizedPGI:

- Posted quantity5.
- Material/serial references đúngactual list.
- Eligible source pool6 còn1 làSN106 trong baseline.
- History/location/status phản ánh shipment theo actual process.
- Customer/ship-to trace được.
- SN107/108/109 không bị sửa để khớp.

Không hardcode một status code chung cho mọi profile. Đọc actual code/text và ý nghĩa.

### 7.11. Timeout

NếuUI timeout nhưngGI status và linked material documents chứng minhshipment5 đúngserials, không gửiPGI lại mà chưa kiểm.

Missing feedback khác actualposting failure. Serial có thể xuất hiện trong nhiều history documents; mục tiêu là không duplicate business effect hoặc trạng thái không hợp lệ, không phải cấm identity xuất hiện trong lịch sử.

### 7.12. Kết luận S1

> Delivery5EA cần5valid distinct material-serial identities, khớp hàng thật và source stock. Baseline chọnSN101–SN105 từeligible pool6, cònSN106 sauPGI. Missing/duplicate/wrong location/wrong material/previous shipment là các branches độc lập. Chưa có SAP execution.

## 8. Khi material vừa có batch vừa có serial

### 8.1. Ma trận identity

Ca kết hợp độc lập C1:

- MaterialMAT-C1.
- Delivery4EA.
- BatchB-X có2eligible units: SX01, SX02.
- BatchB-Y có2eligible units: SY01, SY02.
- Both batches đáp ứng requirement.
- Split được phép.
- Mỗi unit có một serial.
- No HU/EWM trong baseline.
- Execution NOT RUN.

Expected:

| Delivery batch portion | Batch qty | Serial set |
|---|---:|---|
| B-X |2EA |SX01, SX02 |
| B-Y |2EA |SY01, SY02 |
| Total |4EA |4distinct identities |

Không chỉ kiểm total4. NếuSX02bị gắn vàoB-Y trong system trong khi physical unit thuộcB-X, cần xử lý batch/serial association, dù total và count đều đúng.

### 8.2. Batch quantities và serial counts

Với serialization1perEA:

~~~text
Batch B-X quantity2 ↔ 2valid serials thuộcB-X
Batch B-Y quantity2 ↔ 2valid serials thuộcB-Y
Total4 ↔ distinct4
~~~

Nếu một batch portion có quantity2nhưng3serials, không bù bằng portion khác cóonly1. Kiểm từng posting-relevant level và sum toàn item.

### 8.3. Scan substitution

Nếu plannedSX01 nhưng physical scanner ghiSX03:

- Xác minh label và material/batch củaSX03.
- Kiểm stock/status/location.
- Kiểm customer specific-serial request.
- Kiểm task/reservation state.
- Chọn supported substitution/correction nếu được phép.
- Đọc lại exact list và batch portions.
- Không đổi scanned value thànhSX01 chỉ để khớp plan.

NếuSX03không eligible, giữ gate và chuyển owner. Một substitution thực sự phải có evidence, không là edit cho đẹp.

### 8.4. Quantity change

Nếu customer giảm4xuống3trướcPGI:

- Xác định unit nào không giao.
- Hủy/điều chỉnh picking/HU/tasks theo process.
- Gỡ đúng assignment/reservation của unit không giao.
- Update delivery/batch split/serial lists nhất quán.
- Giữ source remainder/cancellation theo approved agreement.
- Không xóa toàn bộ list rồi nhập ba serial ngẫu nhiên.

NếuPGIđãpost4, đó là correction/return khác; không sửa delivery quantity3để che issue4.

## 9. HU, warehouse tasks và ranh giới tích hợp

### 9.1. HU contents là một nguồn identity

Trong HU-managed process, cần map:

~~~text
HU external/internal ID
→ HU item/material
→ Batch
→ Quantity/base unit
→ Serial set
→ Delivery/item
→ Stock location and movement status
~~~

Một labelHUđúng nhưng contents trong system sai vẫn có thể dẫn tới shipment sai. Kiểm packed physical contents và recorded contents.

SAP Help mô tả serials gắn với HU có thể được copy tới subsequent delivery/material documents; một số behaviors khi PGI có thể dùng HU serial list thay list manual của delivery. Nguồn: [SAP Help – Serial Numbers in Handling Units](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/c328b753128eb44ce10000000a174cb4.html).

Vì vậy kiểm final posted identities, không chỉ list nhập đầu trên delivery.

### 9.2. Điều kiện HU serialization

Actual profile/procedures phải cho phép HU serialization, và batch/configuration/valuation context phải được xác định theo process trước assignment liên quan.

Không tự bật HU requirement hoặc tạo HUs để chữa serial mismatch. Nếu scope không dùngHU, ghi N/A; nếu scope có, cần exact test coverage.

### 9.3. EWM document level và stock level

| Scope | Điểm kiểm |
|---|---|
| Document-level serials | List gắn delivery item và required trước shipping/GI theo design |
| Stock-level serials | Physical stock identity và task confirmation cần khớp |
| Predetermined serials | Source yêu cầu exact list, tasks phải tôn trọng |
| No serialization | Không áp mandatory list nếu material thực sự không yêu cầu |

Các tên/profile codes phải theo actual release/configuration. Không map một LE serial profile sang EWM bằng cách tên mã giống nhau.

### 9.4. Predetermined serials

SAP EWM mô tả predetermined serials từS/4HANA có thể ảnh hưởng task creation; outbound predetermined identities không được tùy tiện thay bằng identities khác tại task confirmation trong flow được mô tả. Nguồn: [SAP Help – Specifying Serial Numbers for Warehouse Task Creation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/afc9cb53ad377114e10000000a174cb4.html).

Khi task không tìm được exact unit/location:

- Đọc pick-denial/error và invalid indicators nếu có.
- Kiểm source/target serial list.
- Kiểm actual bin/HU/location.
- Sửa underlying source hoặc thực hiện approved exception/correction.
- Không scan một unit khác rồi sửa text về predetermined identity.

### 9.5. EWM batch selection

Batch đã định trongERP và batch được warehouse chọn có thể cần mapping/constraints. Cần biết lớp nào chịu determination trong actual design:

- Sales/order.
- LE delivery.
- WM/EWM stock removal.
- Một interface/custom process.

Không cho hai lớp chọn độc lập mà không reconcile. Nếu warehouse gửi batch khác, kiểm eligibility và approved substitution trước cập nhật source.

### 9.6. Shipping readiness

SAP EWM documentation nêu các prerequisites như đủ warehouse tasks, picking complete và serials document-level đã nhập trước shipping readiness/GI trong process được mô tả. Nguồn: [SAP Help – Update Delivery in Delivery Management Before Goods Issue](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/00e5a9847beb42708fc8e28a8ec87401.html).

Đừng set Ready for Shipping để che identities chưa đủ. Nếu readiness đã gửi sangLE rồi phải correction, dùng supported reverse/correct/reconfirm path; không chỉ edit một list ở một hệ thống.

### 9.7. UI capability khác nhau

Manage Outbound Delivery OrdersF6498 có capabilities cho serial handling theo requirement level, task progress vàGI trong Warehouse Management. Nguồn: [SAP Help – Manage Outbound Delivery Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD/87f9b54f9c4f4e75aff0061860a6589a/93f35227d4574d8bbfebacbb8f2cef22.html).

Không kết luận không có serial vì LE app đang dùng không hiển thị đủ EWM detail. Dùng related authorized app hoặc actual integration evidence.

### 9.8. Integration sheet

| Identity/event | Source | Target | Cần reconcile |
|---|---|---|---|
| Material/product |ERPmaterial |Warehouse product |Mapping |
| Batch |Full internal key |Targetbatch |Meaning/specifications |
| Serial |Material+serial |Targetserialcontext |Exact identity |
| Delivery item |LEkey |EWM/3PLkey |Correlation |
| Quantity |Document/baseUoM |Task/HUunit |Conversion |
| Picking event |Warehouse confirmation |Deliveryfeedback |One accepted effect |
| PGI |Posting source |Feedback target |One stock issue |
| Reversal |Original+reversal refs |Both systems |Net effect/history |

Message accepted không tự chứng minh physical stock issued. Nhiều transport retries không có nghĩa phải có nhiều business postings.

## 10. Truy vết sau giao, return và correction

### 10.1. Batch trace

Một câu hỏi truy batch cần đủ:

~~~text
System/material/batch/plant context:
Question and cutoff:
Relevant receipt/production/source evidence:
Stock/location/status at cutoff:
Delivery/item/subitems:
Material issue/reversal documents:
Customers/ship-to:
Quantity per shipment:
Return/correction:
Remaining stock:
Unresolved movements:
~~~

Không dùng batch label riêng để gửi danh sách khách; cần actual posted movement và document linkage.

### 10.2. Selected khác shipped

Batch được chọn trong order/delivery mới là planned allocation cho đến khi actual goods movement được post. SAP batch where-used documentation phân biệt posted usage với planned movements/temporary allocations khi feature có. Nguồn: [SAP Help – Batch Where-Used List](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/64feb753128eb44ce10000000a174cb4.html?profile=20037263).

Không báo customer đã nhận batch chỉ vì batch nằm trong planned delivery. Nếu inquiry hỏi actual customer receipt, còn cần receipt/POD evidence theo scope.

### 10.3. Batch apps

Manage Batches và Batch Information Cockpit hỗ trợ xem master/classification/stock/lifecycle theo permissions. Nguồn: [SAP Help – Manage Batches](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/34b021588aee0a02e10000000a44147b.html), [SAP Help – Batch Information Cockpit](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/ab71572cd4064fa3b3641e7eb22167d2.html).

Chọn đúng filter/current/key-date context. Timestamps có thể hiển thị theo app/system/browser time zones; ghi timezone khi so history.

Không sửa master/classification khi mục tiêu chỉ đọc trace.

### 10.4. Serial trace

Serial trace cần:

- Material+serial.
- Current stock/location/status.
- Previous delivery/material documents.
- Customer/partner liên quan.
- Returns/reversals.
- Equipment link khi applicable.
- Physical-label verification nếu đang xử lý unit thật.

SAP Serial Number Apps gồm history, display serials và serialized-stock comparison apps trong scope được hỗ trợ. Nguồn: [SAP Help – Serial Number Apps](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/1657b29dcf2a40d99113034af219402e.html).

Một app search không thấy serial chưa chứng minh master không tồn tại; kiểm filters/authorization/material context.

### 10.5. Recall hoặc điều tra chất lượng

Nếu batch B-B cần review sau shipment:

- Xác định actual shipments và quantities.
- Tách planned/open deliveries khỏi hàng đã xuất.
- Tách các lượng đã reverse hoặc return.
- Ghi customers và remaining stock.
- Chuyển quality/business owner xử lý theo quy trình.
- Không coi mọi stock cùng material đều thuộc cùng batch.
- Không tự gửi thông báo đối tác khi chỉ được giao trace dữ liệu.

Bài hướng dẫn truy dữ liệu, không thay quyết định chất lượng sản phẩm.

### 10.6. Return đúng identity

Serial return cần match đúng unit đã giao hoặc làm rõ khác biệt. Không gán một serial đang có trong kho cho return của unit khác.

Batch return cần:

- Đọc actual returned batch.
- Match original delivery theo yêu cầu của quy trình.
- Kiểm tình trạng hàng và stock type khi nhận.
- Giữ HU/label identity nếu relevant.
- Có quality disposition trước khi coi hàng đủ điều kiện bán lại.

Return không xóa original shipment. History phải giữ original và return/correction effects.

### 10.7. Reversal khác physical return

GI reversal có thể sửa một posting sai bằng supported process. Physical return từ customer có nghiệp vụ, chứng từ kho và kiểm tra chất lượng riêng.

Không reverse shipment đúng chỉ để đặt lại serial về trạng thái tồn khi unit thực tế vẫn ở customer. Cần đúng sự kiện vật lý và approved process.

Nếu đã có billing hoặc downstream documents, correction cần thêm owner tương ứng. Không áp một cancellation sequence chung cho mọi implementation.

### 10.8. Reconcile quantities có dấu

Ví dụ độc lập:

~~~text
Batch BX issued20EA
Physical return5EA posted đúngBX
Net shipped15EA
~~~

Không cộng20+5 thành25 shipped. Không xóa original issue20 khỏi history.

Với serials, năm units returned phải có năm identities đúng. Nếu return mang batch/serial khác, cần variance analysis; không tự đổi identity để khớp original.

### 10.9. Batch split và billing

Delivery main/subitems có thể được trình bày khác ở billing. Nếu scope có invoice trace, đọc actual copying/billing controls và level mang quantities/values.

Không cộng net value của parent aggregate thêm một lần với child values. Yêu cầu in batch/serial trên customer output phải được xác nhận và test riêng, không suy từ một dự án khác.

### 10.10. Tách identity trace và financial trace

Identity trace trả lời đã xuất hoặc nhận batch/serial nào. Financial trace trả lời quantity value, cost, AR hoặc credit đã post thế nào.

Hai lớp cần liên kết nhưng không thay nhau. Cost amount đúng không chứng minh serial đúng; list đúng không chứng minh accounting transfer thành công.

## 11. Chẩn đoán sai lệch

### 11.1. Không tìm được batch

Kiểm theo thứ tự:

1. Actual trigger có chạy không.
2. Search procedure, strategy keys và validity.
3. Source batch đã được cố định chưa.
4. Selection class, characteristics và reference date.
5. Status, quality và stock-type eligibility.
6. Plant, location và special-stock scope.
7. Available quantities.
8. Sort, proposal và split limits.
9. Logs và custom logic nếu có.

SAP troubleshooting documentation phân biệt không tìm batch, chọn batch ngoài mong muốn và split quantity không đúng; determination log là bằng chứng quan trọng. Nguồn: [SAP Help – Trouble Shooting in Batch Determination](https://help.sap.com/docs/SUPPORT_CONTENT/batchman/3363505730.html).

Không tạo batch mới khi nguyên nhân là strategy sai hoặc stock đã được dùng cho nhu cầu khác.

### 11.2. Đủ stock nhưng thiếu eligible

B1 có135EA physical/book stock nhưng chỉ65EA eligible trước delay và35EA sau delay. Đây không tự là inventory error.

Báo rõ:

~~~text
Physical/book quantity:
Excluded by shelf life:
Excluded by status:
Eligible quantity:
Required quantity:
Shortage:
~~~

Nếu sales chỉ xem stock total, cung cấp breakdown thay vì hạ requirement.

### 11.3. Eligible đúng nhưng sort khác

Đọc actual sort rule, direction, characteristic values và tie-breakers. FEFO không phải batch-number ascending hoặc goods-receipt FIFO.

Không sửa expiration date để thay selection order. Nếu policy thực tế là FIFO thì expected FEFO của người kiểm chưa đúng; cần xác nhận policy trước.

### 11.4. Shelf-life calculation lệch

Kiểm:

- Reference date.
- Days hay percentage.
- Date-count convention.
- Actual SLED/production date.
- Calendar/date conversion.
- Dynamic characteristic mapping.
- Delivery rescheduling.
- Customer-specific strategy.

Chênh lệch vài ngày cần kiểm dates trước khi gọi là rounding. Không tự thêm buffer mà dữ kiện không yêu cầu.

### 11.5. Batch đúng nhưng split quantity sai

Kiểm required/base UoM, stockkeeping quantity, conversion, split limit, quantity proposal và existing picks/reservations.

Nếu material có batch-specific UoM hoặc potency, quantities theoEA,KG hoặc active ingredient có thể khác. Chỉ test khi assumptions và actual ratios rõ. Không coi hai display quantities khác nhau là lỗi ngay.

### 11.6. Serial list đủ nhưng posting lỗi

Kiểm distinct identity, material, source location/stock, profile/procedure, current status, HU/task associations và existing postings. Đọc exact message.

Không generate serial mới để thoát lỗi serial đã được issue. Đó có thể là physical, mapping hoặc history discrepancy cần owner.

### 11.7. Stock quantity và serial count không khớp

Inventory owner cần đối chiếu physical units với system records trong đúng scope. Bật stricter profile không tự sửa stock đã inconsistent.

Không edit stock information tùy ý chỉ để báo cáo balanced. Cần approved inventory/correction process và actual readback.

### 11.8. Physical identity khác document

Giữ affected shipment step theo quy trình khi requirement chưa đạt. Thu scan, label, task và source evidence; xác định đãPGI hay chưa rồi chọn supported correction.

Không sửa scanned value về planned value khi hàng thật khác. Nếu shipment đã xảy ra, giữ history và xử lý theo actual customer/quality/accounting state.

### 11.9. ERP và warehouse không khớp

Map full keys, quantity/UoM và timestamps. Kiểm message correlation, target records và physical state.

Không post lại ởERP khi warehouse đã post nhưng feedback thiếu. Không xóa target document để gửi lại source như một cách xử lý mặc định.

### 11.10. Owner/action matrix

| Proven issue | Owner cần tham gia |
|---|---|
| Customer requirement chưa rõ |Sales/customer owner |
| Selection/sort/proposal sai |Batch/SD configuration owner |
| SLED/classification/status sai |Batch/quality master-data owner |
| Physical shortage hoặc scan sai |Warehouse operations |
| Serial profile/stock check sai |Serial/MM configuration owner |
| Stock và serial inconsistent |Inventory owner theo approved process |
| HU/task/warehouse mapping sai |Warehouse configuration/integration owner |
| Feedback thiếu hoặc lặp |Integration owner |
| Return/correction sauGI |Sales/logistics/quality/FI theo scope |

Ghi proven facts và hypotheses riêng. Không gọi một routine là root cause khi chưa có configuration/code evidence.

## 12. Quy trình kiểm thử và bằng chứng

### 12.1. Chuẩn bị

~~~text
Environment/product/release:
System/client:
Warehouse mode:
Test material/plant:
Batch level or serial profile:
Customer/source requirement:
Quantity/UoM:
Stock/status baseline:
Date convention:
Allowed mutations:
Roles:
Test isolation/reset:
~~~

Không sửa live batch status hoặc profile dùng chung để tạo negative test. Dùng môi trường và dữ liệu được giao.

### 12.2. Baseline read-only

Chụp source requirement, delivery items, candidates, current stock/status và configuration references.

B1 dùng customer date23/12 và minimum30days. S1 dùng5EA với existing valid serials. Không dùng evidence của case khác dù cùng một material label trong tài liệu.

### 12.3. Batch checkpoints

| Evidence | Nội dung |
|---|---|
| E-B1 |Customer requirement/date/minimum/batch-count limit |
| E-B2 |Material, batch, classification, SLED, status và stock |
| E-B3 |Actual strategy keys/selection/sort/proposal |
| E-B4 |Determination log và candidate exclusions |
| E-B5 |Saved batch split/source links |
| E-B6 |Physical picking/labels |
| E-B7 |PGI/material documents nếu executed |
| E-B8 |Stock sau và trace |

Nếu chỉ tính trên giấy, ghi NOT RUN cho execution evidence; không tạo evidence giả.

### 12.4. Serial checkpoints

| Evidence | Nội dung |
|---|---|
| E-S1 |Material/plant/profile/procedures |
| E-S2 |Source quantity và serialized-unit conversion |
| E-S3 |Candidate stock/status/location/history |
| E-S4 |Exact scanned/assigned list |
| E-S5 |Count, distinct, material và context checks |
| E-S6 |Save/validation messages |
| E-S7 |PGI và posted identities nếu executed |
| E-S8 |Remaining stock/history/customer trace |

Count là một check, không phải toàn bộ case.

### 12.5. Negative và boundary suite

| ID | Trigger | Expected control |
|---|---|---|
| B-N1 |SLED ngay dưới threshold |Exclude/hold theo design |
| B-N2 |SLED đúng threshold |Pass shelf criterion nếu các điều kiện khác đạt |
| B-N3 |Single-batch requirement |Không gom nhiều batches trái policy |
| B-N4 |Date dời sau selection |Revalidation phát hiện thay đổi eligibility |
| B-N5 |Restriction trướcGI |Không ship restricted batch trái requirement |
| B-N6 |Physical batch khác plan |Correction/hold và trace |
| S-N1 |Missing serial |Mandatory gate |
| S-N2 |Duplicate scan |Không count trùng |
| S-N3 |Wrong material/location/status |Không post invalid identity |
| S-N4 |Đã shipped, chưa return |Không tự đưa về source stock |
| S-N5 |Quantity change |Lists/tasks/HU/source nhất quán |
| I-N1 |Replay/timeout |One intended business effect |

Stage và message cụ thể phải theo actual configuration. Không chỉ đọc UI error mà bỏ qua target posting.

### 12.6. Readback và acceptance

Case PASS khi:

- Đúng identities và source.
- Requirement được biểu diễn đúng.
- Actual selection/assignment giải thích được.
- Quantities, distinct counts và batch portions reconcile.
- Physical evidence khớp system.
- Gates đúng; exception có approval nếu áp dụng.
- Posted effects đúng scope và không duplicate.
- History/customer/return trace đủ.
- Saved readback khớp.

Case NOT RUN khi mới có expected values. Case BLOCKED khi thiếu environment, quyền hoặc dữ liệu bắt buộc. N/A chỉ dùng khi nhánh thực sự ngoài scope.

### 12.7. Retest theo phần ảnh hưởng

Sau fix:

- Selection/date: test threshold và date change.
- Sort: test eligible pool và ordering.
- Split: test từng contributing batch và remainder.
- Serial profile: test missing, duplicate và stock context ở actual gate.
- Mapping: so planned, physical và posted identity ở cả hai hệ thống.
- Retry: test original event và replay cùng identity.
- HU: kiểm contents và trace sauGI.

Configuration/master data đã sửa chưa phải execution PASS. Cần actual retest và readback.

## 13. Bài tập độc lập

Làm phần đề trước khi đọc phần tự đối chiếu. Các bài không cộng số liệu vào B1, S1, C1 hoặc vào nhau. Mỗi bài cần baseline riêng.

### 13.1. Bài 1 — Eligible quantity và FEFO

Dữ kiện:

- Material quản lý batch, yêu cầu giao50EA.
- Ngày khách nhận10/01/2027.
- Hạn dùng còn lại tối thiểu30ngày lịch.
- Quy ước: expiry trừ ngày khách nhận; đạt nếu kết quả≥30.
- Mọi batches có status được phép.
- FEFO, tối đa2batches, không nhu cầu hoặc movement khác.

| Batch | QtyEA | Expiry |
|---|---:|---|
| P-A |20 |05/02/2027 |
| P-B |25 |15/02/2027 |
| P-C |40 |01/03/2027 |

Yêu cầu:

1. Tính minimum acceptable expiry.
2. Tính remaining days của từng batch.
3. Tính physical total và eligible total.
4. Đề xuất allocation50 theo FEFO.
5. Tính remaining stock sauPGI.
6. Nếu customer chỉ cho một batch, có đủ50 không?

### 13.2. Bài 2 — Sales unit và serial count

Dữ kiện:

- Delivery2BOX, conversion được xác nhận1BOX=8EA.
- Serialization một serial cho mỗiEA.
- Profile mandatory, existing-only, source stock hợp lệ.
- Physical pick đủ16EA nhưng chỉ assign15distinct serials.
- Không batch, HU hoặc EWM.

Yêu cầu:

1. Số serial cần có và phần còn thiếu.
2. Có được dùng2serials vì delivery hiển thị2BOX không?
3. Có được generate serial mới để lấp thiếu không?
4. Evidence cần để hoàn tất case.

### 13.3. Bài 3 — Batch và serial cùng áp dụng

Dữ kiện:

- Delivery5EA.
- BatchPX có3units: X1, X2, X3.
- BatchPY có2units: Y1, Y2.
- Cả hai batches eligible, split được phép.
- Physical units đúng như danh sách trên.
- System gắnPX vớiX1, X2, Y1; gắnPY vớiX3, Y2.

Yêu cầu:

1. Total quantity và serial count có đúng không?
2. Batch-serial association có đúng không?
3. Có thể đánhPASS từ total5 không?
4. Correction trướcPGI cần kiểm gì?
5. Nếu đãPGI, vì sao không chỉ sửa list hoặc text?

### 13.4. Bài 4 — Reschedule làm mất eligibility

Dữ kiện:

- Order40EA, ngày khách nhận01/03/2027.
- Minimum20days tại ngày khách nhận.
- R1 có25EA, expiry25/03/2027.
- R2 có30EA, expiry10/04/2027.
- FEFO, split được phép, mọi status permitted.
- Planned allocationR1:25 vàR2:15.
- TrướcPGI, ngày khách nhận đổi thành10/03/2027.
- Không thay đổi khác.

Yêu cầu:

1. Remaining days ban đầu củaR1/R2.
2. Original allocation có hợp lệ tại ngày cũ không?
3. Remaining days tại ngày mới.
4. Eligible quantity và shortage sau reschedule.
5. Có được giữ original allocation vì đãpicked không?
6. Nếu partial30 được phê duyệt, source remainder bao nhiêu?

### 13.5. Bài 5 — HU và final serial list

Dữ kiện:

- Delivery3EA, manual list ban đầu A1, A2, A3.
- Physical HU-H chứa A1, A2, A4; system HU cũng ghi như vậy.
- A4 cùng material nhưng chưa kiểm source status và customer requirement.
- Process dùng HU serial transfer tới subsequent document theo actual setup.
- ChưaPGI.

Yêu cầu:

1. Count3 có đủ chứng minh đúng hàng không?
2. Cần kiểm identity list ở những lớp nào?
3. Có được sửa system HU thànhA3 khi physical unit làA4 không?
4. Nếu A4 eligible và customer cho substitution, cần gì?
5. SauPGI phải đọc evidence nào?

### 13.6. Bài 6 — Shipment, return và trace

Dữ kiện:

- Original shipment4units: Z1, Z2, Z3, Z4 của cùng material.
- Customer thực trảZ2 vàZ4.
- Authorized return được post cho đúng hai units.
- Không return/reversal khác.
- Một report cộng4issued và2returned thành6shipped.

Yêu cầu:

1. Net units còn ởcustomer.
2. Serial nào đãreturn và serial nào còn shipped?
3. Vì sao tổng6 sai?
4. Có tạo new serials cho hai units returned không?
5. Cần gì để kết luận returned units đủ điều kiện bán lại?

### 13.7. Bài 7 — Batch split và scan replay

Dữ kiện:

- Delivery20EA, physical pick đúngS-A12 vàS-B8.
- Scanner gửiEV1 choS-A12; do mất response nên gửi lại cùngEV1.
- EV2 choS-B8 là event khác, hợp lệ.
- Requirement tích hợp: một accepted effect cho mỗi event identity.
- Chưa có evidencePGI.

Yêu cầu:

1. Expected accepted picked quantity.
2. Có cộngEV1 hai lần thành32 không?
3. Message count khác business effect thế nào?
4. Có thể kết luận shipped20 không?
5. Evidence cần trước retry vàPGI.

## 14. Tự đối chiếu

### 14.1. Đáp án bài 1

Minimum acceptable expiry là09/02/2027, bằng10/01 cộng30ngày.

| Batch | Remaining days | Result |
|---|---:|---|
| P-A |26 |Không đạt |
| P-B |36 |Đạt |
| P-C |50 |Đạt |

Physical total85EA; eligible total65EA. FEFO chọnP-B25 vàP-C25 để đủ50 trong2batches.

| Batch | Opening | Issue | Ending |
|---|---:|---:|---:|
| P-A |20 |0 |20 |
| P-B |25 |25 |0 |
| P-C |40 |25 |15 |
| Total |85 |50 |35 |

Nếu single-batch50, không batch eligible nào đủ: P-B25 vàP-C40. Không dùng total65 để kết luận đủ một lô.

### 14.2. Đáp án bài 2

2BOX×8EA/BOX=16EA. Cần16serials; mới có15distinct nên thiếu1.

Không dùng2serials theo sales display. Không tạo mới vì profile existing-only và physical unit đã tồn tại; cần xác minh và scan serial thật của unit còn thiếu.

Evidence gồm conversion, profile/procedures, physical pick16, exact list16distinct, correct material/source stock/status, validation/save và posted identities nếuPGI được thực hiện.

### 14.3. Đáp án bài 3

Total5 và serial count5 đúng về số. Association sai vìY1 thuộcPY nhưng bị gắnPX, cònX3 thuộcPX lại bị gắnPY. ChưaPASS.

TrướcPGI:

1. Xác minh physical labels và master associations.
2. Giữ batch portionsPX3 vàPY2.
3. Sửa associations bằng supported action.
4. Kiểm tasks/HUs/picking nếu có.
5. ReadbackPX:{X1,X2,X3}, PY:{Y1,Y2}.
6. Revalidate stock và các gates.

SauPGI, list liên quan posted history. Không sửa text để che sai lệch; cần approved correction theo actual documents và giữ audit trail.

### 14.4. Đáp án bài 4

Tại01/03/2027:

- R1 còn24days.
- R2 còn40days.
- Cả hai đạt minimum20; allocation25+15 phù hợp assumptions.

Tại10/03/2027:

- R1 còn15days, không đạt.
- R2 còn31days, đạt.
- Eligible quantity30EA.
- Shortage40−30=10EA.

Đãpicked không miễn requirement tại ngày mới. Phải xử lý picked stock, tasks hoặc HUs theo process trước reallocation/shipment.

Nếu partial30 được phê duyệt, còn10EA trên source trừ khi có cancellation được duyệt. Không báo fulfilled40.

### 14.5. Đáp án bài 5

Count3 chưa đủ vì planned list khác physical/HU list ởA3/A4. Cần kiểm delivery list, HU record, physical labels, source stock/status và actual transfer behavior.

Không ghiHU cóA3 khi hàng thật làA4. NếuA4 eligible và substitution được phép, cần approval, supported update và readback ở mọi layers liên quan.

SauPGI, đọc posted material/delivery identities cùngHU/history theo actual integration; không chỉ dùng manual list ban đầu.

### 14.6. Đáp án bài 6

Issued4−returned2=net2units còn shipped.

- Returned: Z2, Z4.
- Còn ởcustomer theo events của bài: Z1, Z3.

6 là tổng số hoạt động, không phải net shipped. History giữ original4 và return2 với vai trò/dấu đúng.

Không tạo new serial cho cùng physical units. Match exact identities và source references.

Đủ điều kiện bán lại cần inspection/quality disposition và stock/status/location được phê duyệt. Return posting một mình chưa chứng minh điều đó.

### 14.7. Đáp án bài 7

EV1 tạo accepted effect12EA; replay không thêm quantity. EV2 tạo8EA. Total picked20EA.

Có thể có3message attempts nhưng chỉ2business events. Không cộngEV1 lại thành32EA.

Chưa cóPGI evidence nên chưa kết luận shipped20. Cần accepted-event records, delivery/task quantities, physical batches và source links. Trước retry đọc target state; trướcPGI kiểm đúng20EA và các prerequisites. NếuPGI đã xảy ra, cần actual status/material documents trước mọi action mới.

## 15. Mẫu báo cáo và kết luận

### 15.1. Hồ sơ requirement đến identity

| Nhóm | Nội dung cần điền |
|---|---|
| Context |Test ID, environment/release, system/client, warehouse mode, roles, timestamp/timezone |
| Source |Order/customer/delivery/item, quantity/UoM, scope execution |
| Requirement |Specification, shelf-life minimum/reference date, batch-count policy, specific identities |
| Batch setup |Level/keys, classification, SLED/status, strategy/selection/sort/proposal |
| Serial setup |Profile/procedures, existing/new policy, serialized unit, stock-check behavior |
| Warehouse |Task/HU/integration mapping, physical-label process |
| Actual selection |Batch portions, serial sets theo item/batch/HU, count và distinct count |
| Eligibility |Stock/location/status, characteristic và date checks |
| Execution |Physical scan, approvals/messages, save/readback |
| Posting |Material/PGI references, posted identities, one intended effect |
| Trace |Customer/ship-to, source remainder, remaining stock, return/reversal |
| Conclusion |Expected/actual, result, evidence, owner, next action và retest criterion |

Không điền actual references khi mới làm bài tính. Ghi NOT RUN để người đọc biết ranh giới bằng chứng.

### 15.2. Mẫu kết luận batch

> Theo baselineB1, customer date23/12/2026 và minimum30days loạiB-A, B-D vàB-E khỏi eligible pool. Expected FEFO làB-B30+B-C20; không đếm parent aggregate50 lần hai. Cần actual strategy/log, physical picking và saved/posted evidence để xác nhận trên tenant. Tài liệu hiện tại chưa thực thiSAP.

Khi nộp actual test, thay expected bằng actual result và references thật. Không tuyên bố đãpost nếu mới simulation.

### 15.3. Mẫu kết luận serial

> Delivery5EA cần5distinct material-serial identities đúng material, source context và hàng thật. Đủ5dòng chưa đủ nếu có duplicate, wrong location hoặc wrong batch. SauPGI phải trace exact identities tới delivery/customer và remaining stock. Ca trong bài chưa được thực thi trênSAP.

### 15.4. Điểm hoàn tất

Batch/serial management đáp ứng yêu cầu giao khi quantity, eligibility, physical identity và posted trace nhất quán. Batch có stock chưa chắc đủ shelf life; serial có master chưa chắc ở đúng nguồn; list đã lưu chưa chắc là list cuối từHU/warehouse; planned allocation chưa phải actual shipment.

Một kết luận hữu ích nêu điều đã chứng minh, phần còn thiếu evidence và owner/action ở đúng lớp. Không sửa dữ liệu danh tính hoặc bỏ controls chỉ để chuyển trạng thái giao hàng sang hoàn tất.
