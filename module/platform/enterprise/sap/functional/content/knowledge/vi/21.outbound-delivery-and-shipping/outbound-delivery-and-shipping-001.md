# Xác định shipping point và dữ liệu phục vụ tạo outbound delivery

## 1. Mục tiêu: xác định đúng nơi chịu trách nhiệm giao hàng và phần được giao

Shipping point đúng là một điều kiện nền tảng của outbound delivery. Nhưng một sales order đã có shipping point chưa chắc tạo được delivery: item có thể chưa đến hạn, không có quantity đủ điều kiện, bị block, incomplete hoặc không thuộc luồng giao hàng vật lý.

Người làm SAP Functional cần chứng minh hai kết quả riêng:

1. **Determination đúng:** shipping point được chọn từ các inputs và cấu hình phù hợp.
2. **Delivery readiness đúng:** phần order được chọn có đủ dữ liệu, quantity/date/status và quyền để tạo delivery.

Đầu ra của bài là một bảng truy vết cho từng order item/schedule: plant, shipping condition, loading group, proposed/actual shipping point, dates, quantities và lý do được hoặc chưa được tạo delivery.

Sau bài, người học có thể:
- Phân biệt shipping point, delivering plant, storage location, warehouse và route.
- Kiểm nguồn delivering plant và shipping condition.
- Áp dụng tổ hợp determination thông thường, kể cả alternatives.
- Nhận diện quy tắc theo storage location khi môi trường thực sự dùng.
- Chuẩn bị dữ liệu sales order, scheduling và controls để tạo outbound delivery.
- Giải thích delivery split theo shipping point mà không ép nhiều điểm xuất vào một delivery.
- Lập test/evidence và xử lý sai lệch ở đúng master/configuration/document.

Phạm vi chính là sell-from-stock theo sales order tại S/4HANA. STO, returns, third-party, EWM/TM và các quy trình đặc thù được nêu như phạm vi cần kiểm riêng. Các mã và số liệu là dữ liệu đào tạo độc lập, không tự tồn tại trên hệ thống thật.

## 2. Shipping point là gì, và khác các đối tượng nào?

| Đối tượng | Vai trò | Không được đồng nhất với |
|---|---|---|
| Delivering plant | Plant cung ứng của item trong context bán hàng | Shipping point hoặc địa chỉ khách |
| Shipping point | Đơn vị chịu trách nhiệm xử lý shipping/outbound | Một storage location hoặc toàn warehouse |
| Storage location | Cấp quản lý tồn kho trong plant | Điểm xử lý giao hàng duy nhất |
| Warehouse/EWM warehouse | Tổ chức và thực thi kho theo thiết kế | Shipping point của SD/LE |
| Loading group | Phân loại yêu cầu/cách xếp hàng của material | Transportation group |
| Shipping condition | Yêu cầu/chiến lược giao hàng trong sales context | Incoterms hoặc route |
| Route | Hành trình/phương thức/chặng vận chuyển theo thiết kế | Shipping point hoặc một delivery |
| Ship-to party | Bên/nơi nhận hàng của giao dịch | Sold-to hoặc payer trong mọi trường hợp |

Một plant có thể có nhiều shipping points. Một sales order có thể có items thuộc các shipping points khác nhau. Trong một outbound delivery, các items phải thuộc cùng shipping point theo chức năng chuẩn được SAP mô tả. Vì vậy khác shipping point là ràng buộc quan trọng khi tạo/split delivery. [SAP — Shipping Points](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/5d1bbf53d25ab64ce10000000a174cb4.html?locale=en-US)

Cùng shipping point chưa đủ để mọi items chắc chắn gộp chung: còn các split criteria, partners, dates và controls khác. “Một shipping point cho một delivery” không có nghĩa “mỗi shipping point chỉ tạo đúng một delivery”.

Shipping point không tự quyết pick bin, batch, EWM warehouse task hoặc carrier. Các dữ liệu này có cơ chế riêng và có thể dùng thông tin từ chuỗi shipping nhưng không phải cùng đối tượng.

## 3. Chuỗi dữ liệu để xác định shipping point

### 3.1. Mô hình thông thường

```text
Delivering plant của item
+ Shipping condition có hiệu lực trong sales order
+ Loading group của material ở context plant
→ Proposed shipping point
  và các alternative shipping points được cấu hình
```

Đây là mô hình thông thường của ca chính. Một số thiết kế có thể đơn giản hóa theo plant hoặc dùng storage-location-dependent determination khi supported và được bật. Không coi tổ hợp ba inputs là mô tả duy nhất cho mọi scope.

### 3.2. Thứ tự suy luận

```mermaid
flowchart TD
    A["Source/master và sales context"] --> B["Delivering plant hợp lệ"]
    A --> C["Shipping condition thực tế"]
    B --> D["Loading group đúng material/plant"]
    B --> E["Rule và assignment shipping point"]
    C --> E
    D --> E
    E --> F["Proposed / permitted alternatives"]
    F --> G["Actual shipping point ở item"]
    G --> H["Route, scheduling và delivery selection"]
    H --> I["Prerequisites khác<br/>quantity, due date, blocks, relevance"]
    I --> J["Outbound delivery và document flow"]
```

Sơ đồ là đường kiểm chứng, không phải một chương trình tự động. Nếu plant sai, shipping point có thể được xác định chính xác cho plant sai; cần sửa nguyên nhân ở đầu chuỗi.

### 3.3. Ba loại assignment khác nhau

1. **Organizational assignment:** shipping point được gán cho plant theo cấu trúc tổ chức.
2. **Determination assignment:** tổ hợp inputs đề xuất shipping point nào và alternatives nào.
3. **Actual document data:** shipping point cuối cùng đang lưu trên order item, có thể chịu manual change hoặc logic khác.

Chỉ tạo shipping point trong tổ chức chưa bảo đảm determination tự tìm được. Ngược lại, một mapping entry có mã nhưng organizational/master context chưa hợp lệ vẫn cần xử lý.

Không sửa actual field bằng tay rồi báo automatic determination đã pass. Cần lưu default và lý do thay nếu có.

## 4. Delivering plant: kiểm trước khi kiểm shipping point

### 4.1. Nguồn master thông thường

SAP mô tả thứ tự đề xuất delivering plant:
1. Customer-material/product information record.
2. Customer master của ship-to party.
3. Material master.

Giá trị phải hợp lệ cho material/tổ chức và context; nếu không có plant phù hợp, item có thể incomplete và cần được xử lý. [SAP — Delivering Plants](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/168bc95360267214e10000000a174cb4.html)

Không tìm plant ở sold-to rồi mặc định đó là nguồn ưu tiên như ship-to. Sold-to và ship-to có thể khác nhau; customer-material record cũng có key/context riêng cần đọc.

### 4.2. Plant có giá trị nhưng chưa đủ hợp lệ

Kiểm:
- Plant được phép trong sales organization/distribution channel.
- Material đã có views/extensions và dữ liệu cần thiết tại plant.
- Customer/product record đang dùng đúng customer/material/sales context.
- Actual ship-to của item/header.
- Manual change, copy/reference hoặc extension nếu có.
- Availability/stock và supply context riêng.

Plant có stock không tự là plant phải dùng. Một record riêng khách hàng có thể chỉ định plant khác theo chính sách. Đổi sang plant có hàng để tạo được delivery có thể thay supply, tax, shipping point, route và accounting context.

### 4.3. Ví dụ nguồn ưu tiên

Giả sử cùng giao dịch:
- Customer-material record hợp lệ cho M-C chỉ định P200.
- Ship-to master đề xuất P100.
- Material master đề xuất P100.
- Không có manual override.

Expected plant M-C là P200 theo dữ kiện. Shipping point khác item dùng P100 có thể là kết quả đúng, không phải lỗi vì “cùng customer thì phải cùng shipping point”.

Khi actual khác expected, lưu cả ba nguồn và timestamps. Một master change sau khi order tạo không tự chứng minh order lịch sử đã sai.

## 5. Shipping condition: kiểm actual sales context

### 5.1. Không mặc định luôn lấy sold-to

Shipping condition có thể được xác định từ sales document type hoặc customer partner theo setting của loại sales document. Nếu document type có giá trị override theo chức năng được cấu hình, nó có thể ưu tiên so với master.

Trong Public Edition được SAP mô tả, cấu hình có thể chọn sold-to, ship-to hoặc fallback phù hợp cho nguồn shipping condition. Kiểm setting đúng release trước khi kết luận. [SAP Learning — Determining Shipping Data](https://learning.sap.com/courses/configuring-supply-chain-business-scenarios-in-sap-s4hana-cloud-public-edition/determining-shipping-data_e5cff2ff-9cb7-4fa5-84a7-9632877d83c5)

Một ticket nên ghi:
- Document type và override nếu có.
- Sold-to/ship-to IDs.
- Shipping condition ở từng master.
- Partner-source setting.
- Actual shipping condition trên order.
- Manual/default/copy history.

Không sửa ship-to master nếu actual order đang lấy sold-to theo thiết kế. Cũng không dùng Incoterms code thay shipping condition chỉ vì đều liên quan giao hàng.

### 5.2. Điều kiện giao nhanh không tự tạo supply

Shipping condition EX trong ví dụ có thể chọn shipping point xử lý express. Nó không tự tạo stock, rút thời gian vận chuyển thực tế hoặc bỏ credit block.

Nếu đổi ST thành EX, phải kiểm lại shipping point, route, scheduling và cam kết với khách theo chức năng. Không coi đó là thay một nhãn báo cáo.

## 6. Loading group, transportation group và rules đặc biệt

### 6.1. Loading group

Loading group phân loại cách xử lý hàng khi xếp, ví dụ forklift hoặc crane. Nó được duy trì trong dữ liệu material/plant phù hợp và tham gia determination của ca chính.

SAP phân biệt vai trò loading group và vị trí master data của nó. [SAP — Loading Groups](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/8fd7e5ec3c984728aadc19f6b9364988.html)

Material được mở rộng ở plant khác có thể có loading group hoặc dữ liệu khác. Không chỉ kiểm một view ở plant mặc định khi actual item dùng P200.

Loading group trống có thể là nguyên nhân thiếu mapping, hoặc không được dùng trong một rule đơn giản hóa. Đọc rule/assignment thực; không tự nhập “FORK” cho mọi material.

### 6.2. Transportation group

Transportation group mô tả đặc tính vận chuyển và có thể tham gia route determination. Nó không thay loading group trong tổ hợp shipping point của ca chính.

Ví dụ hàng cần cẩu để xếp và cần xe lạnh khi vận chuyển là hai yêu cầu khác nhau. Điền transportation group đúng không tự sửa loading group thiếu.

### 6.3. Rule theo storage location

Khi supported và được cấu hình, determination có thể dùng plant, loading group, shipping condition và storage location. Cần biết:
- Rule có thật sự active cho scenario đó không.
- Storage location đã có ở thời điểm determination chưa.
- Assignment theo storage location và alternatives.
- Order-related/STO context được hỗ trợ.
- Actual document change/redetermination behavior.

SAP nêu plant-specific và storage-location-specific methods trong Public Edition cùng phạm vi áp dụng của rule. Không chỉ thêm storage location vào báo cáo rồi khẳng định hệ thống đang dùng nó. [SAP — Shipping Point Determination Rules](https://userapps.support.sap.com/sap/support/knowledge/en/3546236)

Ca chính dưới đây **không dùng storage location trong key determination**. Các storage locations vẫn có thể cần cho kho/PGI về sau.

### 6.4. Manual alternatives

Alternative là shipping point được phép chọn trong context, không phải bất kỳ mã shipping point nào có tồn tại.

Khi cần chuyển từ proposed sang alternative, kiểm quyền, lý do vận hành, năng lực xử lý, organizational validity, route/date và follow-ons đã tồn tại. Giữ change history.

Nếu chọn một shipping point không được phép hoặc không hợp lệ, không thêm nó vào alternatives chỉ để test chạy; cần requirement và impact review.


## 7. Route, scheduling và ngày được chọn tạo delivery

### 7.1. Shipping point ảnh hưởng scheduling, chưa đủ xác định mọi ngày

Shipping point là một nguồn dữ liệu quan trọng cho route và scheduling. Route còn liên quan departure/destination zones, shipping condition, transportation group và các controls của scenario.

Không dùng công thức shipping point để đoán route. Một shipping point có thể phục vụ nhiều routes/khách; cùng route không làm hai shipping points trở thành một.

SAP mô tả route proposal theo dữ liệu điểm xuất, sales shipping condition, material transportation group và nơi nhận. [SAP — Route Determination](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/601bbf53d25ab64ce10000000a174cb4.html)

### 7.2. Các ngày cần phân biệt

| Ngày | Ý nghĩa kiểm chứng |
|---|---|
| Requested delivery date | Khách mong nhận hàng khi nào |
| Confirmed delivery date | Cam kết theo kết quả scheduling/availability |
| Goods issue date | Mốc xuất hàng theo lịch |
| Loading date | Mốc xếp hàng |
| Material availability date | Khi vật tư cần sẵn sàng để thực hiện pick/pack theo lịch |
| Transportation planning/scheduling date | Khi cần bắt đầu tổ chức vận chuyển |
| Selection date | Ngày/phạm vi người dùng hoặc job dùng để tìm phần due |
| Actual delivery creation/PGI date | Sự kiện thực đã tạo delivery hoặc post goods issue |

Không so selection date chỉ với requested delivery date rồi kết luận chưa đến hạn. Shipping có thể cần bắt đầu trước ngày khách nhận.

### 7.3. Ví dụ scheduling số học

Giả định đào tạo:
- Ngày giao khách được xác nhận:20/07/2026.
- Transit2 ngày.
- Loading1 ngày.
- Pick/pack2 ngày trước loading.
- Transportation lead3 ngày trước loading.
- Lịch giả lập làm việc mọi ngày, bỏ qua giờ, ngày lễ và cutoff.

```text
Goods issue date =20/07 −2 =18/07
Loading date =18/07 −1 =17/07
Material availability date =17/07 −2 =15/07
Transportation planning date =17/07 −3 =14/07
```

Với policy/due logic của ca dựa trên mốc bắt đầu shipping thích hợp, selection14/07 đã có thể tìm phần này vì transportation planning date14/07, dù khách nhận20/07. Selection13/07 chưa tới mốc đó trong giả lập.

Đây là phép tính lịch đơn giản, không phải hướng dẫn bỏ factory calendar, working times hoặc route calendars trong SAP. Thực tế phải xem actual scheduling fields và cấu hình.

SAP phân biệt transit, loading, pick/pack và transportation lead times trong scheduling; thời gian còn phụ thuộc calendar/working time. [SAP — Transportation and Delivery Scheduling](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/9dbdba53422bb54ce10000000a174cb4.html)

### 7.4. Requested quantity khác confirmed/due/open quantity

Một item order100 EA có thể:
- Confirm70 EA cho đợt sớm.
- Confirm30 EA cho đợt sau.
- Chỉ70 EA đến hạn trong lần selection.
- Một phần70 đã có delivery từ lần trước.

Cần lấy quantity còn mở phù hợp cho lần tạo mới. Không dùng order100 làm quantity delivery mặc định mà bỏ qua dates và existing flow.

Không cộng order100 + confirmed70 + confirmed30 thành200. Các columns phản ánh cùng quantity theo các lớp.

## 8. Dữ liệu cần trước khi tạo outbound delivery

### 8.1. Dữ liệu tổ chức và master

| Nhóm | Cần xác minh |
|---|---|
| Sales organization/distribution channel/plant | Plant được phép cung ứng trong context |
| Shipping point | Đã định nghĩa, gán plant, rule/assignment và actual item đúng |
| Customer/partners | Sold-to, ship-to, địa chỉ, shipping condition và các dữ liệu giao liên quan |
| Material | Sales/plant data, loading group, transportation group, UoM, weights/volume khi cần |
| Product/customer status | Không có hạn chế đang giữ delivery |
| Unit conversion | Quan hệ sales/base/delivery units đúng material |
| Warehouse context | Storage/EWM/warehouse data theo quy trình; không nhầm với shipping point |

Một material có sales view nhưng thiếu dữ liệu plant cần cho logistics vẫn có thể không đủ. Một master nhìn đúng hôm nay chưa chứng minh order lưu từ trước đã được xác định lại.

### 8.2. Dữ liệu sales document

Kiểm:
- Đúng order type và item/schedule categories.
- Item/schedule có delivery relevance.
- Plant/shipping point/routes/dates actual.
- Confirmed/due/open quantities và unit.
- Partial/complete delivery policy, delivery grouping và tolerances.
- Blocks ở header/item/schedule, credit/approval/compliance khi liên quan.
- Incompletion ảnh hưởng delivery.
- Source chưa bị rejected, completed hoặc đã xử lý phần quantity đó theo cách không còn due.
- Copy control source–delivery type phù hợp.

Shipping point trống chỉ là một trong nhiều nguyên nhân. Ngược lại, shipping point có giá trị nhưng delivery relevance sai thì không phải sửa assignment shipping point.

### 8.3. Lần chạy tạo delivery

Ghi rõ:
- Shipping point selection.
- Selection/due date range và timezone nếu có giờ.
- Sales document/items hoặc collective criteria.
- Delivery type khi chức năng cho lựa chọn.
- User/job, variant và mode test/simulation/update nếu có.
- Result/log và actual delivery IDs.

Một due list trống có thể do filter sai, date chưa due hoặc source đã có follow-on. Không tự kết luận “mất đơn” hoặc “thiếu shipping point”.

### 8.4. Delivery creation, picking và PGI là các bước khác nhau

Tạo delivery khởi động shipping activities và tạo document/status. Nó chưa tự chứng minh:
- Đã pick/pack.
- Hàng đã ra khỏi kho.
- Inventory/accounting đã post.
- Billing đã tạo hoặc FI đã ghi nhận.
- Khách đã nhận hàng.

SAP mô tả một delivery xử lý qua một shipping point và kiểm order/material/quantity trong lúc tạo. [SAP — Creating Outbound Deliveries](https://help.sap.com/docs/SAP_ERP_SPV/072e1e902dfa4546970c7966a47c42da/c81fbf53f106b44ce10000000a174cb4.html)

Bài chính kiểm determination và dữ liệu tạo delivery. PGI/FI chỉ dùng để xác định ranh giới, không tự yêu cầu thực hiện production postings.

## 9. Bộ dữ kiện đào tạo

### 9.1. Phạm vi chung

- System S4-TRAIN; sales area SO10/D10/00.
- Sold-to C100, ship-to SH100.
- Sales order type ZOR không override shipping condition; setting ca lấy từ sold-to.
- Sold-to shipping condition ST; ship-to EX. Actual ZOR condition là ST theo setting đã nêu.
- Ship-to default delivering plant P100.
- Không manual plant override, copy/reference hoặc extension trong ca chính.
- Plant/material extensions và organizational assignments đều hợp lệ.
- Rule determination dùng shipping condition + loading group + plant; không dùng storage location.
- Partial delivery được phép.
- Không credit/block/compliance/incompletion ngoài những biến thể nêu riêng.
- Không có delivery trước đó trong main case.
- Các mã ST/EX/FORK/CRAN và shipping points là ký hiệu đào tạo.

### 9.2. Master data của items

| Material | Plant source | Actual plant | Loading group tại plant | Giá trị đào tạo |
|---|---|---|---|---|
| M-A | Không customer-material record riêng; ship-to P100 | P100 | FORK | 200.000 VND/EA |
| M-B | Không record riêng; ship-to P100 | P100 | CRAN | 500.000 VND/EA |
| M-C | Customer-material record hợp lệ P200, ưu tiên ship-to P100 | P200 | FORK | 100.000 VND/EA |
| M-D | Không record riêng; ship-to P100 | P100 | FORK | 150.000 VND/EA |
| SRV-E | Dịch vụ không có stock delivery trong ca | Không áp dụng cho phép thử shipping point | Không áp dụng | 1.000.000 VND/DAY |

Material master của M-C có thể đề xuất P100 nhưng record riêng P200 thắng theo dữ kiện. Phải nhìn nguồn ưu tiên, không chỉ một view.

### 9.3. Organizational và determination assignments

P100 có các shipping points hợp lệ S101/S102/S103/S104; P200 có S201. Đây là organizational scope của bài.

| Shipping condition | Loading group | Plant | Proposed shipping point | Manual alternative được phép trong ca |
|---|---|---|---|---|
| ST | FORK | P100 | S101 | S103 |
| ST | CRAN | P100 | S102 | Không có |
| EX | FORK | P100 | S104 | Không có |
| ST | FORK | P200 | S201 | Không có |

Không có entry khác được cung cấp. Nếu testcase dùng EX/CRAN/P100, bài không cho tự suy S104. Ghi missing assignment hoặc dữ liệu cần xác minh.

S103 là alternative cho ST/FORK/P100, không phải proposed default. Không báo automatic determination dùng S103 nếu actual chỉ có vì user đổi bằng tay.

### 9.4. Sales order SO-OUT-01

| Item | Material | Order quantity | Schedule nghiệp vụ trong ca | Delivery relevance |
|---|---|---:|---|---|
| 10 | M-A | 100 EA | 70 EA đợt20/07;30 EA đợt25/07 | Có |
| 20 | M-B | 20 EA | Toàn20 EA đợt20/07 | Có |
| 30 | M-C | 30 EA | Toàn30 EA đợt20/07 | Có |
| 40 | M-D | 40 EA | Toàn40 EA đợt20/07 | Có |
| 50 | SRV-E | 2 DAY | Không stock-delivery schedule | Không trong ca |

Các quantities đã được confirmed hợp lệ theo dữ kiện; không cần tự chạy ATP để suy lại. Các đợt20/07 dùng lịch số học ở mục7.3, nên transportation planning14/07 và material availability15/07. Đợt25/07 có transportation planning19/07 và material availability20/07 theo cùng assumptions.

Các bảng mô tả phân bổ nghiệp vụ, không khẳng định mọi raw API schedule field có cùng layout. Khi trích dữ liệu thật phải xem semantics requested/confirmed/open.

### 9.5. Expected shipping point

| Item | Tổ hợp thực tế | Kết quả |
|---|---|---|
| 10 | ST/FORK/P100 | S101 |
| 20 | ST/CRAN/P100 | S102 |
| 30 | ST/FORK/P200 | S201 |
| 40 | ST/FORK/P100 | S101 |
| 50 | Service ngoài stock delivery | Không ép shipping point từ bảng goods |

Item30 khác plant và shipping point do customer-material record. Item20 cùng P100 với item10 nhưng khác loading group nên S102. “Cùng order/cùng customer/cùng plant” chưa bảo đảm cùng shipping point.

### 9.6. Selection ngày14/07 theo shipping point

Giả định chạy đúng due logic, các prerequisites khác đều đạt:

| Shipping point | Phần được chọn | Quantity giữ theo material | Value của phần due |
|---|---|---|---:|
| S101 | Item10 đợt70 vàitem40 | 70 M-A +40 M-D EA | 14.000.000 +6.000.000 =20.000.000 |
| S102 | Item20 | 20 M-B EA | 10.000.000 |
| S201 | Item30 | 30 M-C EA | 3.000.000 |

Item10 phần30 EA/value6 triệu chưa due ở14/07. Service2 DAY/value2 triệu không thuộc đợt stock delivery.

Control totals theo value giả lập:

```text
Toàn sales order:
M-A20m + M-B10m + M-C3m + M-D6m + service2m =41m VND

Goods due đợt14/07:
20m tạiS101 +10m tạiS102 +3m tạiS201 =33m

Goods chưa due:
30EA M-A ×200.000 =6m

Service ngoài stock-delivery scope:
2DAY ×1.000.000 =2m

41m =33m +6m +2m
```

Không dùng33 triệu như giá trị accounting của delivery hoặc doanh thu đã post. Đây là control value quy đổi theo giá bài để kiểm phạm vi quantity.

### 9.7. Số deliveries và combination

Có ba shipping points trong phần goods due nên không gộp tất cả vào một outbound delivery. Nếu xử lý toàn bộ, cần ít nhất các groups theo S101/S102/S201.

Không cam kết đúng ba delivery documents chỉ từ bảng này. Cùng shipping point vẫn có thể split do criteria khác; test thực cần log/IDs và dữ liệu header phù hợp.

Trong một lần tạo chọn S101, việc items S102/S201 không vào delivery không phải mất dữ liệu. Chúng thuộc selections khác.

### 9.8. Kết quả sau tạo chưa phải PGI

Nếu delivery cho phần S101 được tạo đúng:
- Đọc actual shipping point S101.
- Kiểm item10 quantity70, item40 quantity40 và references.
- Kiểm source open/delivery status và không tạo trùng ở lần chạy lại.
- Phần30 EA của item10 vẫn ở đợt sau.
- PGI, billing và FI chưa được kết luận nếu chưa có evidence.

Giá trị20 triệu trong group không tự là một invoice hoặc journal entry. Tạo delivery không thay mục đích của kiểm chứng quantity và shipping data.


## 10. Các biến thể độc lập và cách kết luận

Mỗi biến thể chỉ thay dữ kiện được nêu, không cộng dồn vào ca chính. Kết quả phải dựa trên actual document và cấu hình, không phải chọn một mã giúp delivery tạo được.

### 10.1. Document type override shipping condition

Giả định dùng type ZEX có shipping condition EX được cấu hình override master. Sold-to vẫn ST; ship-to vẫn EX.

Với item M-A tại P100, loading FORK:
- Actual shipping condition expected là EX.
- Tổ hợp EX/FORK/P100 chọn S104.
- S101 không còn là proposed point của tổ hợp mới.

Các goods khác cần assignment cho actual keys:
- EX/CRAN/P100 của M-B chưa có entry trong bảng.
- EX/FORK/P200 của M-C cũng chưa có entry.

Không suy tất cả items tự chọn S104. Tạo rule express cho một material chưa chứng minh toàn order có mapping phù hợp. Khi thiết kế type mới, test đủ loading groups và plants cần dùng.

Không đổi EX thành ST chỉ để tránh missing assignment nếu yêu cầu express là đúng. Giao configuration/business owner xác nhận phạm vi dịch vụ và entries cần có.

### 10.2. Type lấy shipping condition từ ship-to

Giả định một type khác không có override nhưng setting của ca lấy từ ship-to. Ship-to EX có giá trị nên actual condition là EX, dù sold-to ST.

Nếu tester chỉ đọc sold-to và kỳ vọng S101, expected đã sai nguồn. Phải xem source-partner setting và actual header trước khi sửa determination.

Nếu setting có fallback khi ship-to không có giá trị, test cả ship-to có và không có data theo chức năng được release hỗ trợ. Không tự bịa fallback nếu setting không quy định.

### 10.3. M-C có customer-material record sai plant

Trong ca chính P200 là dữ kiện đúng. Trong biến thể, business xác nhận record riêng đã lỗi và plant hợp lệ phải là P100.

Correction cần:
1. Chứng minh record đang làm nguồn ưu tiên.
2. Xác nhận plant mới hợp lệ và material được mở rộng.
3. Sửa master qua owner/quy trình.
4. Kiểm hành vi redetermination của document hiện có.
5. Kiểm shipping point, route, confirmations và dates sau thay plant.
6. Đánh giá follow-on đã tạo trước đó.

Không chỉ đổi shipping point S201 sang S101 trên item vẫn P200. Như vậy che plant source sai và có thể tạo context tổ chức không hợp lệ.

### 10.4. Loading group bị thiếu hoặc sai

Nếu M-B tại P100 bị nhập FORK thay vì CRAN, bảng sẽ có thể chọn S101 thay vì S102. Determination engine đang làm đúng với input sai; root cause ở dữ liệu loading group hoặc nguồn actual context.

Nếu loading group trống và bảng không có blank mapping trong rule đang dùng, không tự coi blank là wildcard. Kiểm actual assignment và supported determination strategy.

Sửa loading group cần phản ánh cách xử lý hàng thật. Không dùng FORK cho hàng cần CRAN chỉ vì S101 đang có người trực.

### 10.5. Alternative S103 được sử dụng hợp lệ

Đối với ST/FORK/P100, user được giao có thể chọn S103 theo alternative list của ca, có lý do vận hành được duyệt và chưa có follow-on cản trở thay đổi.

Report phải ghi:
- Proposed S101.
- Actual S103.
- Alternative permitted.
- Người/thời điểm/lý do đổi.
- Các dates/route/confirmation sau thay đổi đã được kiểm.
- Delivery actual dùng S103 nếu tạo tiếp.

Đây không phải automatic determination fail. Tuy nhiên, quyền chọn được mã không thay approval nghiệp vụ. Nếu S102 không phải alternative của tổ hợp này, không dùng nó chỉ vì cũng gán P100.

### 10.6. Shipping point đúng nhưng chưa due

Item10 phần30 EA có shipping point S101 nhưng transportation planning19/07 và material availability20/07. Selection14/07 không chọn phần này theo giả định.

Không thay shipping point để làm nó xuất hiện sớm. Kiểm dates/scheduling, source quantity và selection. Nếu khách yêu cầu sớm hơn, đó là thay đổi yêu cầu và khả năng cung ứng cần xử lý đúng quy trình.

Selection19/07 có thể làm phần này đến hạn theo lịch giả lập; vẫn cần kiểm các controls và open quantities tại thời điểm đó.

### 10.7. Shipping point đúng nhưng block còn hiệu lực

Một delivery block ở header hoặc schedule có thể giữ phần due dù shipping point đã đủ. Credit, approval hoặc compliance status cũng có thể hạn chế bước tiếp theo.

Đừng xóa block để “test shipping point” trên giao dịch thật. Trong môi trường học, dùng ca đã được phép và cô lập control; nếu không có quyền release, ghi determination pass nhưng delivery readiness chưa đạt vì lý do cụ thể.

### 10.8. Partial/complete delivery policy khác

Main case cho partial. Biến thể yêu cầu hoàn tất toàn quantity100 EA của M-A trong một lần, còn chỉ70 EA đủ đợt sớm.

Một chính sách complete delivery hoặc delivery group có thể làm kết quả selection khác. Cần kiểm fields và actual messages; không coi sự vắng mặt của70 EA là lỗi shipping point.

Không thay policy khách hàng để xuất một phần khi chưa có chấp thuận. “Có70 EA stock” chưa tự cho phép giao70.

### 10.9. Đã có delivery từ lần chạy trước

Nếu70 EA M-A đã nằm trong một delivery trước, lần chạy mới không được tạo lại cùng phần chỉ vì sales order vẫn có quantity100.

Kiểm:
- Source open/delivery quantities.
- Document flow và existing delivery status.
- Delivery bị xóa/cancel/PGI reversal theo lifecycle nào nếu có.
- Selection/report cập nhật đến thời điểm nào.

Một response timeout không chứng minh chưa tạo delivery. Trước retry tạo, tìm actual target và log; không tạo trùng để có một số chứng từ hiện trên màn hình.

### 10.10. Rule theo storage location đang active

Ca độc lập: cùng ST/FORK/P100 nhưng rule dùng storage location; SL01 và SL02 có assignments khác nhau được cung cấp trong thiết kế thực.

Lúc này bảng ba keys của main case chưa đủ để kết luận. Ghi storage location actual, thời điểm xác định và assignment theo rule. Nếu storage location được xác định muộn hơn, cần kiểm hành vi đúng của function, không tự đặt một thứ tự chạy.

Không đổi storage location chỉ để chọn shipping point mong muốn. Điều đó ảnh hưởng stock/warehouse sourcing và các bước tiếp theo.

### 10.11. Storage location hoặc EWM data thiếu sau khi đã tạo delivery

Một delivery có shipping point đúng vẫn có thể chưa pick/PGI do storage, batch, serial, warehouse tasks hoặc các dữ liệu cần thiết khác.

Không gọi mọi vấn đề kho là shipping-point defect. Tách:
- Determination và creation.
- Warehouse execution.
- Goods issue/accounting.
- Transportation execution/billing.

Nếu EWM/TM tích hợp, theo object IDs và statuses của cả hai phía. Shipping point không thay warehouse number, staging area hoặc transportation plan.

## 11. Quy trình cấu hình và kiểm chứng

### Bước 1 — Chốt yêu cầu tổ chức và cách phục vụ

Viết rõ plant nào phục vụ sales context nào, các cách loading/shipping nào cần hỗ trợ, các shipping points được dùng và alternatives.

Đừng tạo một shipping point mới chỉ để có thêm filter trong report. Cần ý nghĩa tổ chức, năng lực vận hành, assignments và downstream impact.

### Bước 2 — Kiểm dữ liệu nguồn

Lập bảng customer-material, ship-to, material, actual plant, shipping condition source và loading group tại plant.

Kiểm validity/version/time khi có thay đổi master. Giữ raw IDs và roles; customer name không là khóa đủ.

### Bước 3 — Xác nhận determination rule

Xác định rule dùng plant-only, tổ hợp thông thường hay storage-location-dependent trong scenario supported. Kiểm organizational assignment khác determination entry.

Không mở thêm rule phức tạp chỉ vì một entry ba keys thiếu. Trước tiên xem inputs và requirement đã đúng chưa.

### Bước 4 — Đọc assignments và alternatives

Ghi proposed point và từng alternative được phép. Nếu entry thiếu, báo missing combination với đầy đủ keys. Nếu entry có nhưng actual khác, kiểm manual change, copy/reference hoặc extension.

Một point gán plant nhưng không có trong permitted alternatives của context chưa được tự chọn.

### Bước 5 — Kiểm scheduling và route

Đọc actual requested/confirmed dates, route, transportation planning, material availability và selection logic. Không tính lại bằng ngày lịch nếu hệ thống đang dùng working calendar/giờ.

Khi point/plant/condition đổi, kiểm redetermination và các dates liên quan theo chức năng; không mặc định mọi field đổi ngay hoặc giữ nguyên.

### Bước 6 — Kiểm delivery prerequisites

Xem item/schedule relevance, quantities, blocks, incompletion, statuses, copy control và partial policies. Ghi rõ control nào đang giữ.

SAP có prerequisites tại header và item/schedule; cần kiểm toàn chuỗi chứ không chỉ shipping point. [SAP — Prerequisites for Processing Deliveries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/571bbf53d25ab64ce10000000a174cb4.html)

### Bước 7 — Tạo hoặc mô phỏng theo quyền

Trong môi trường được cấp, dùng công cụ tạo delivery theo source đơn lẻ hoặc collective processing. Chọn shipping point và ngày phù hợp; lưu variant/selection và mode.

Nếu chỉ được xem, vẫn lập được expected result và review log có sẵn. Ghi rõ chưa thực hiện creation thay vì báo delivery đã tạo.

### Bước 8 — Đọc kết quả và source update

Kiểm delivery ID, shipping point, source item refs, actual quantities/UoM và dates; xem source remaining quantities/document flow.

Đừng dùng number of delivery documents để suy quantity đúng. Một delivery thiếu item hoặc hai deliveries trùng quantity vẫn có thể mang cùng shipping point.

### Bước 9 — Correction đúng layer

Nếu plant source sai, sửa theo master/business process. Nếu loading group sai, sửa dữ liệu vật tư. Nếu assignment thiếu/sai, configuration owner xử lý. Nếu selection sai, sửa variant/filter và chạy lại an toàn.

Không sửa shipping point thủ công để bù mọi nguyên nhân. Nếu alternative hợp lệ là phương án vận hành được duyệt, ghi rõ đây là override hợp lệ và retest các tác động.

### Bước 10 — Bàn giao evidence và monitoring

Bàn giao expected/observed, source keys, selection, log, follow-on IDs và exceptions. Một rule dùng chung cần test hồi quy các combinations bị ảnh hưởng.

Monitoring nên phân biệt missing plant, missing loading group, missing assignment, not due, block và already delivered. “Không tạo được delivery” quá chung để phân công hiệu quả.

## 12. Hồ sơ đối chiếu và tìm nguyên nhân

### 12.1. Data dictionary tối thiểu

| Nhóm | Nội dung |
|---|---|
| Scope | System/client/edition/release; sales area; rule/config version; extraction time |
| Source | Order/type; item/category; schedule/category; material; partners |
| Plant | Actual plant; source ưu tiên; customer-material/ship-to/material values |
| Shipping condition | Actual; document-type override; partner-source setting; master values |
| Loading | Actual loading group của đúng material/plant; master version |
| Determination | Rule; input keys; proposed/alternatives; actual shipping point |
| Shipping context | Route, departure/destination data cần thiết, actual scheduling dates |
| Quantity | Order/confirmed/due/open/previously delivered; UoM và conversion |
| Controls | Delivery relevance, partial/complete policy, blocks, incompletion, credit/approval |
| Selection | Shipping point/date/source filters, job/variant/user/mode |
| Result | Delivery IDs/items, source references, quantities, status và log |
| Action | Expected/observed; reason; root-cause confidence; owner; action/due/evidence/retest |

Không nhất thiết một bảng phẳng chứa tất cả. Có thể dùng summary/detailed evidence, miễn giữ khóa và tránh nhân dữ liệu.

### 12.2. Mẫu case missing shipping point

| Trường | Ví dụ |
|---|---|
| Case | SO-OUT-01/item20 trong biến thể ZEX |
| Actual keys | EX/CRAN/P100 |
| Expected theo bảng hiện có | Chưa có entry được cung cấp |
| Observed | Shipping point trống, delivery incompletion/log liên quan |
| Root cause | Missing assignment đã xác minh; không phải loading group sai nếu CRAN đúng thực tế |
| Owner | SD/logistics configuration; business xác nhận express crane handling |
| Next action | Chốt point/route/service capability; cấu hình đúng scope và retest |
| Retest | Exact combination, một ST case đang hợp lệ và EX/FORK đã có |
| Điều không làm | Đổi CRAN thành FORK để lấy S104 |

### 12.3. Mẫu actual khác proposed

| Trường | Ví dụ |
|---|---|
| Case | SO-OUT-01/item10 |
| Proposed | S101 từ ST/FORK/P100 |
| Actual | S103 |
| Evidence | S103 nằm alternative list; history có người/thời điểm/lý do đổi |
| Kết luận | Có thể là manual alternative hợp lệ; không tự báo determination defect |
| Việc tiếp theo | Xác nhận approval/năng lực; kiểm route/dates và delivery theo S103 |
| Closure | Actual target và nguồn quantity đúng; không còn control unresolved trong phạm vi |

Nếu không có evidence override, ghi “đang xác minh”. Không đoán một user đã sửa chỉ từ việc hai mã khác nhau.

### 12.4. Ma trận triệu chứng

| Triệu chứng | Kiểm trước | Không nên sửa ngay |
|---|---|---|
| Plant trống | Nguồn ưu tiên, organizational/material validity | Assignment shipping point |
| Plant khác material master | Customer-material/ship-to/context/history | Xóa record riêng có thể đang đúng |
| Condition khác sold-to | Type override và source-partner setting | Master ship-to hoặc mapping |
| Point trống | Actual keys và active rule | Nhập bất kỳ point cùng plant |
| Point khác hai items cùng plant | Loading group/condition/actual override | Ép cả hai cùng point |
| Point đúng, due list trống | Selection date/filter, relevance, quantities, statuses | Thêm determination entries |
| Chỉ một phần quantity được delivery | Dates, confirmations, prior deliveries, partial policy | Tăng quantity delivery tùy ý |
| Items bị split | Shipping point và các split criteria khác | Đổi point để gộp |
| Delivery có nhưng chưa PGI | Warehouse/inventory/status prerequisites | Kết luận creation fail |
| Chỉ order cũ khác master hiện tại | History/version/manual changes | Áp current master ngược vào lịch sử |
| API tạo không giống UI | Operation, reference/input/defaults, response và target | Báo UI pass nghĩa mọi channel pass |
| Point đúng nhưng route thiếu | Route inputs/config và scheduling | Dùng loading group thay transportation group |

### 12.5. Quyền và phân công

| Vấn đề | Owner chính gợi ý | Phối hợp |
|---|---|---|
| Plant source/customer-material sai | Master data/business owner | SD/MM |
| Loading/transportation data sai | Material master owner | Logistics |
| Shipping-condition policy | SD process owner | Sales/master |
| Point organizational/determination assignment | SD/logistics configuration | Warehouse/transport operations |
| Scheduling/calendar/route | Logistics/transport configuration | Sales/ATP owner |
| Block/credit/approval | Owner của control tương ứng | Sales/SD |
| Creation job/filter/log | Delivery processing owner | SD/integration nếu lỗi kỹ thuật |
| EWM/TM downstream | Warehouse/transport owner | Integration/SD |

Một owner điều phối cần được nêu rõ. Người có quyền nhập field không tự có quyền thay chính sách giao hoặc release mọi controls.


## 13. Bộ kiểm thử và tiêu chí chấp nhận

### 13.1. Ma trận kiểm thử

| Test | Dữ kiện hoặc thay đổi độc lập | Expected |
|---|---|---|
| T01 | ST/FORK/P100 | Proposed S101, alternative S103 |
| T02 | ST/CRAN/P100 | Proposed S102 |
| T03 | M-C có record riêng hợp lệ P200 | Plant P200, point S201 |
| T04 | Type ZEX override EX cho M-A | EX/FORK/P100 chọn S104 |
| T05 | Type lấy condition từ ship-to | Dùng EX theo setting ca, không mặc định ST |
| T06 | EX/CRAN/P100 chưa có entry | Missing combination, không suy S104 |
| T07 | Loading group M-B bị đổi sai thành FORK | Phát hiện input sai, không báo engine sai |
| T08 | Chọn alternative S103 hợp lệ | Ghi proposed/actual/history; kiểm lại dates/route |
| T09 | Chọn point không nằm permitted context | Không coi mã tồn tại là đủ hợp lệ |
| T10 | Selection13/07 cho đợt20/07 trong lịch giả lập | Chưa due theo mốc đã nêu |
| T11 | Selection14/07 | Đợt sớm đủ scope due theo assumptions |
| T12 | Selection14/07 cho phần30 EA đợt25/07 | Không chọn phần30 |
| T13 | Point S101, phần goods due | Item10/40 đúng quantities; không lấy S102/S201 vào cùng delivery |
| T14 | Cùng point nhưng split criteria khác | Có thể nhiều deliveries; totals/lineage vẫn đúng |
| T15 | Block còn hiệu lực | Determination có thể pass nhưng readiness chưa đạt |
| T16 | Complete-delivery policy thay partial | Kiểm policy/message, không áp expected partial của main case |
| T17 | Đã có delivery cho phần quantity | Không tạo lại cùng phần ở lần chạy tiếp |
| T18 | Rule storage-location-dependent active | Đưa storage location vào đúng keys/context |
| T19 | Service ngoài stock-delivery scope | Không ép shipping point/delivery vật lý |
| T20 | Delivery tạo thành công, chưa PGI | Báo creation pass; inventory/accounting chưa được chứng minh |

Một test âm phải dừng đúng lý do. Một test dương phải thực hiện được bước được cấp quyền khi prerequisites đạt. Cấu hình luôn chặn hoặc luôn cho qua đều chưa chứng minh requirement.

### 13.2. Kiểm hồi quy theo phạm vi thay đổi

Nếu sửa một determination entry, kiểm tổ hợp lỗi và các tổ hợp liền kề cùng plant/condition/loading group. Nếu đổi nguồn shipping condition của type, kiểm đủ partners và material groups dùng type đó.

Nếu sửa customer-material plant, kiểm:
- Material/customer liên quan.
- Plant cũ/mới và alternatives.
- Shipping point, route, dates và confirmations.
- Orders mới và orders hiện hữu theo hành vi hỗ trợ.
- Follow-ons đã tạo nếu có, không tự rewrite.

Nếu chỉ sửa selection variant, kiểm không mở rộng sang orders/points ngoài scope và không tạo quantity trùng. Không cần chạy mọi nghiệp vụ SAP nhưng phải bao phủ những phụ thuộc đã thay đổi.

### 13.3. Control totals của bài

| Chỉ tiêu | Expected |
|---|---:|
| Giá trị toàn order giả lập | 41.000.000 VND |
| Goods due đợt14/07 | 33.000.000 VND theo giá bài |
| Group S101 | 70 M-A +40 M-D;20.000.000 VND |
| Group S102 | 20 M-B;10.000.000 VND |
| Group S201 | 30 M-C;3.000.000 VND |
| Goods chưa due | 30 M-A;6.000.000 VND |
| Service ngoài stock delivery | 2 DAY;2.000.000 VND |
| Số shipping-point groups của goods due | 3 |
| Số actual delivery documents | Cần đọc kết quả thực; không suy luôn bằng3 |

Giá trị chỉ là control để đối chiếu scope; nó không thay quantity/UoM và không chứng minh doanh thu hay COGS. Không cộng EA và DAY hoặc amounts khác currency trong cùng chỉ tiêu không được định nghĩa.

### 13.4. Điều kiện chấp nhận lần kiểm chứng

1. Plant source và actual plant được giải thích bằng master/context hợp lệ.
2. Shipping condition source/override đúng loại document và partner setting.
3. Loading group lấy từ đúng material/plant.
4. Active rule, organizational assignment, determination entry và alternatives được xác minh.
5. Proposed khác actual có evidence manual/copy/logic hợp lệ nếu áp dụng.
6. Route/scheduling và selection dates được phân biệt.
7. Quantities còn mở, due và thuộc delivery relevance đúng.
8. Blocks/incompletion/partial policies và checks liên quan được giải thích.
9. Target delivery có đúng shipping point, source references và quantities nếu đã tạo.
10. PGI/billing/FI và phần chưa kiểm được ghi rõ.

Một kết quả “chưa đủ evidence” vẫn là bàn giao có ích nếu nêu chính xác dữ liệu thiếu, owner và bước tiếp theo. Không thay bằng một mã shipping point đoán.

## 14. Bài tập thực hành

Các bài dùng bảng dữ kiện của bài, không tự thêm assignments. Có thể giải bằng bảng mà không cần tạo delivery. Trong SAP, chỉ dùng môi trường, dữ liệu và quyền được cấp.

### Bài 1 — Phân biệt tổ chức

Lập bảng phân biệt delivering plant, shipping point, storage location, warehouse, route, loading group và transportation group. Vì sao một shipping point đúng chưa chứng minh EWM pick task đã có?

### Bài 2 — Plant source

M-C có customer-material P200 hợp lệ; ship-to và material đề xuất P100. Không manual override. Xác định plant và giải thích source priority. Nếu user chỉ nhìn product master P100 thì expected có đủ cơ sở không?

### Bài 3 — Shipping condition

ZOR không override và lấy sold-to; sold-to ST, ship-to EX. Actual condition nào trong ca? Nếu đổi setting sang ship-to thì cần xem lại keys nào?

### Bài 4 — Determination

Dùng bảng assignments, xác định point cho M-A, M-B, M-C và M-D. Cùng P100 có buộc M-A và M-B cùng point không?

### Bài 5 — Express override

ZEX override EX. Xác định point của M-A. Với M-B và M-C có đủ assignment để kết luận không? Có tự dùng S104 cho cả order không?

### Bài 6 — Missing loading group

Một material dùng P100, ST nhưng loading group trống; bảng không có entry blank. Nêu cách điều tra và vì sao không nhập FORK cho mọi vật tư để delivery tạo được.

### Bài 7 — Alternative

M-A proposed S101, actual S103. S103 được phép alternative. Nêu evidence cần xem để phân biệt override hợp lệ với determination defect. S102 cùng plant có tự là alternative cho M-A không?

### Bài 8 — Lịch số học

Từ confirmed delivery20/07, transit2, loading1, pick/pack2 và transport lead3, tính GI/loading/material availability/transport planning dates theo lịch giả lập. Vì sao selection14/07 có thể tìm đợt này?

### Bài 9 — Đợt sau

Item10 phần30 EA giao25/07 có planning19/07 và material availability20/07. Nó có vào selection14/07 không? Nếu không, có sửa point S101 để làm nó hiện ra không?

### Bài 10 — Scope tạo delivery

Tại14/07, chạy S101. Những items/quantities nào thuộc scope? Những phần nào không có trong lần này nhưng vẫn hợp lệ ở order?

### Bài 11 — Totals

Tính goods due value tại S101/S102/S201, goods chưa due, service và total order. Vì sao33 triệu không là AR hoặc giá trị inventory posting đã chứng minh?

### Bài 12 — Số deliveries

Ba shipping points của phần due. Có thể tạo một delivery cho tất cả không? Có đủ dữ liệu khẳng định đúng ba actual delivery documents không?

### Bài 13 — Shipping point đúng nhưng không delivery

M-A có point S101 đúng, due quantity dương nhưng schedule đang blocked. Kết luận determination và readiness thế nào? Ai xử lý block?

### Bài 14 — Complete delivery

Main case partial cho70/100 EA đợt sớm. Biến thể khách yêu cầu complete delivery toàn100. Expected selection có giữ nguyên không? Cần evidence/policy gì?

### Bài 15 — Đã có target

Job timeout, user chưa thấy delivery number. Lần trước có thể đã tạo delivery70 EA. Trước retry cần làm gì? Có tạo lại để lấy một số chứng từ mới không?

### Bài 16 — Storage-location rule

Actual system dùng storage-location-dependent determination. Tester chỉ dùng ST/FORK/P100 rồi kết luận S101. Expected có đủ chưa? Cần fields và configuration nào?

### Bài 17 — Route thiếu

Point đã đúng nhưng route trống. Có sửa loading group để tạo route không? Nêu route inputs và layer cần kiểm theo scope.

### Bài 18 — Delivery khác PGI

Delivery S101 đã có item10 quantity70 và item40 quantity40. Picking chưa hoàn tất và chưa PGI. Có báo stock đã giảm hoặc billing/FI đã post không? Nêu evidence từng bước.

### Bài 19 — Master thay sau order

Ngày tạo order plant/point đúng theo master lúc đó; sau này master đổi. Hiện order vẫn point cũ. Có tự kết luận lỗi không? Nêu history/version/redetermination và follow-on checks.

### Bài 20 — Hồ sơ hoàn chỉnh

Lập đối chiếu SO-OUT-01: plant sources, actual condition/loading keys, proposed/actual points, dates, quantities, selection, exceptions, target references và limits. Chọn ba biến thể độc lập và giao owner/action/evidence/retest.

## 15. Gợi ý đáp án

### Đáp án 1

Plant cung ứng material trong sales context; shipping point tổ chức shipping; storage location quản lý tồn trong plant; warehouse/EWM thực thi kho; route mô tả đường/chặng vận chuyển; loading group phân loại cách xếp; transportation group phân loại đặc tính vận chuyển.

Shipping point không thay warehouse task. Cần object/status của warehouse execution nếu muốn kết luận pick đã có hoặc hoàn tất.

### Đáp án 2

P200 từ customer-material record hợp lệ có ưu tiên theo dữ kiện. Product master P100 là nguồn khác có priority sau, chưa đủ để đặt expected P100.

Cần key/customer/material/sales context, plant validity và actual document/history; không sửa record riêng nếu business chưa xác nhận sai.

### Đáp án 3

Actual ST theo ZOR của ca. Nếu lấy ship-to thì EX, cần kiểm lại condition/loading/plant combinations, proposed/alternatives, route/scheduling và readiness.

Không sửa master chỉ vì actual khác một partner mà setting không dùng.

### Đáp án 4

M-A S101; M-B S102; M-C S201; M-D S101. M-A và M-B cùng P100 nhưng FORK khác CRAN nên points khác.

Cùng customer/order/plant không đủ để bắt mọi item có cùng shipping point.

### Đáp án 5

M-A EX/FORK/P100 → S104. EX/CRAN/P100 của M-B và EX/FORK/P200 của M-C chưa có entry trong bảng, nên chưa đủ kết luận.

Không tự dùng S104 cho cả order. Ghi missing combinations và xác nhận dịch vụ express phù hợp trước configuration.

### Đáp án 6

Kiểm actual material/plant, loading group master/version, rule active và entry blank nếu có. Trong bảng không có blank thì không tự đoán.

Loading group phải phản ánh cách xử lý hàng. Nhập FORK tùy tiện có thể chọn sai point/năng lực, ảnh hưởng vận hành và che dữ liệu thiếu.

### Đáp án 7

Giữ proposed S101, actual S103, alternative list, user/time/reason/approval và kết quả route/dates/confirmations. Nếu evidence đầy đủ, không tự báo engine sai.

S102 không là alternative của ST/FORK/P100 chỉ vì cùng plant. Organizational assignment và permitted alternative là hai điều khác nhau.

### Đáp án 8

GI18/07, loading17/07, material availability15/07, transport planning14/07. Selection14 có thể tìm phần due theo transportation planning của ca dù khách nhận20/07.

Lịch thật cần calendar/working times và actual fields; không áp phép trừ ngày lịch cho mọi tenant.

### Đáp án 9

Không vào14/07 theo dữ kiện; mốc sớm19/07 chưa tới. Không sửa shipping point để thay đổi due result.

Nếu cần giao sớm, xác nhận yêu cầu/supply/scheduling theo quy trình và đọc lại dates/quantities.

### Đáp án 10

S101 gồm item10 phần70 M-A vàitem40 40 M-D. Item10 phần30 chưa due; item20 S102 vàitem30 S201 thuộc selections khác; service không stock delivery.

Việc không xuất hiện trong lần S101 không tự là mất order. Giữ reason theo từng phần.

### Đáp án 11

S10120 triệu, S10210 triệu, S2013 triệu, goods due33 triệu; goods later6 triệu; service2 triệu; total41 triệu.

Values theo giá giả lập chỉ kiểm scope. Delivery creation chưa là PGI, billing hoặc FI. Inventory valuation và AR dùng chứng từ/accounting riêng.

### Đáp án 12

Không gộp items ba shipping points vào cùng một delivery theo ràng buộc của bài. Cần ít nhất các groups theo point nếu xử lý toàn bộ.

Chưa đủ khẳng định đúng ba documents vì cùng point có thể split bởi criteria khác. Cần actual logs/IDs và header context.

### Đáp án 13

Determination có thể pass; readiness chưa đạt vì block. Ghi block level/reason/object/authority và owner của control.

Không xóa block để chứng minh shipping point đúng. Release cần căn cứ; sau đó kiểm các prerequisites còn lại.

### Đáp án 14

Không mặc định giữ expected partial. Kiểm complete/partial fields, delivery grouping, confirmed/due quantities và actual messages, cùng thỏa thuận khách.

Không đổi policy để giao70 nếu chưa được chấp thuận. Shipping point đúng không vượt complete-delivery requirement.

### Đáp án 15

Tìm document flow/target theo order, item, quantity, shipping point, time và job/log; kiểm status, retries và source open quantity.

Không tạo lại mù. Timeout hoặc thiếu số trên UI chưa chứng minh target chưa tồn tại; có thể tạo duplicate quantities.

### Đáp án 16

Chưa đủ. Cần active rule, storage location actual/timing, assignment theo storage location, alternatives và scenario scope được hỗ trợ.

Không đổi storage location để ép point. Cần kiểm stock/warehouse consequences và redetermination behavior.

### Đáp án 17

Không dùng loading group như một field bù route. Kiểm departure country/zone của point, shipping condition, material transportation group, ship-to destination country/zone và các rules/extensions đúng scope.

Route determination và shipping point determination liên quan nhưng là hai chức năng khác nhau.

### Đáp án 18

Chỉ chứng minh delivery creation/data khi IDs và quantities đúng. Chưa có bằng chứng stock giảm, COGS, billing hoặc FI.

Cần warehouse/picking status, PGI/material document và accounting khi applicable; billing source/ID; journal entry; cash/clearing nếu hỏi đã thu. Không gộp thành “done”.

### Đáp án 19

Không tự là lỗi. Xem master/config versions, document creation/change, manual override, copy source và việc redetermination đã xảy ra chưa.

Nếu có delivery/follow-on, đánh giá correction theo quyền trước khi đổi plant/point. Current master không tự rewrite lịch sử.

### Đáp án 20

Hồ sơ đúng có ST, plants P100/P200 theo nguồn; keys và points S101/S102/S201; đợt14/07 giữ70 M-A,20 M-B,30 M-C,40 M-D; later30 M-A; service2 DAY riêng.

Control values33+6+2=41 triệu. Proposed/actual/alternatives, due dates và existing quantities được giữ riêng. Exceptions gắn layer sai, owner và retest không tạo trùng.

Giới hạn: codes/config giả lập, chưa có delivery/material/FI IDs thật, chưa xác minh role/release/API, calendar đơn giản, chưa bao phủ EWM/TM/STO/FX/tax. Phép tính đúng chưa thay kiểm chứng môi trường.

## 16. Tài liệu SAP tham khảo

Các nguồn hỗ trợ chức năng. Khi thực hành, chọn đúng edition/release/scenario và configuration environment; không suy mọi feature đã active.

| Tài liệu | Nội dung dùng trong bài |
|---|---|
| [Shipping Points](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/5d1bbf53d25ab64ce10000000a174cb4.html?locale=en-US) | Point theo item, một point cho delivery và alternatives |
| [Delivering Plants](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/168bc95360267214e10000000a174cb4.html) | Nguồn và ưu tiên plant |
| [Determining Shipping Data](https://learning.sap.com/courses/configuring-supply-chain-business-scenarios-in-sap-s4hana-cloud-public-edition/determining-shipping-data_e5cff2ff-9cb7-4fa5-84a7-9632877d83c5) | Shipping condition source, point và route |
| [Understanding Sales Functions](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sales-fundamental-business-processes/understanding-sales-functions_c385afd5-c15f-431b-904a-a394fe7ed4e9) | Chuỗi plant, point, route và scheduling |
| [Loading Groups](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/8fd7e5ec3c984728aadc19f6b9364988.html) | Loading master data và vai trò determination |
| [Shipping Point Determination Rules](https://userapps.support.sap.com/sap/support/knowledge/en/3546236) | Plant-specific và storage-location-specific scope |
| [Route Determination](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/601bbf53d25ab64ce10000000a174cb4.html) | Các inputs của route |
| [Transportation and Delivery Scheduling](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/9dbdba53422bb54ce10000000a174cb4.html) | Các mốc thời gian và calendars/working time |
| [Prerequisites for Processing Deliveries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/571bbf53d25ab64ce10000000a174cb4.html) | Header/item/schedule prerequisites |
| [Creating Outbound Deliveries](https://help.sap.com/docs/SAP_ERP_SPV/072e1e902dfa4546970c7966a47c42da/c81fbf53f106b44ce10000000a174cb4.html) | Shipping point, due logic và creation checks |
| [Shipping Points per Storage Location](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/34b28f3819cc45efa4ef1bc4c199b177.html) | Dữ liệu proposed/alternatives khi dùng rule phù hợp |

Khi áp dụng, thay mã, prices, owners và lịch giả lập bằng dữ liệu thực. Kết luận cần nói rõ **shipping point được xác định thế nào, phần quantity nào đủ tạo delivery và những bước thực thi nào chưa được chứng minh**.
