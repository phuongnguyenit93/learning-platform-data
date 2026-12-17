# Quản lý batch, serial number và yêu cầu truy xuất vật tư

Tổng tồn kho đúng chưa đủ để trả lời hàng của lô nào đang nằm ở đâu, đơn vị nào đã giao cho khách hàng hoặc nguyên liệu nào đã đi vào một lô thành phẩm. Batch và serial number bổ sung định danh cho vật tư, nhưng chỉ có định danh trên master chưa tạo thành chuỗi truy xuất.

Mục tiêu của bài là **ghi nhận đúng định danh trong từng sự kiện, đối chiếu tồn hiện tại với lịch sử và truy ngược/truy xuôi qua chứng từ thật**. Người học cần nối mua hàng, kho, chất lượng, sản xuất, bán hàng và khi cần cả định giá; không chỉ tìm số batch hoặc serial trong một màn hình.

Case TR07 trong bài là dữ liệu giả lập tự chứa. Các mã vật tư, lô, serial, tổ chức và chứng từ là nhãn học tập, phải map vào môi trường thử. Bài không xác nhận đã chạy SAP, không gửi thông báo thu hồi hoặc liên hệ nhà cung cấp/khách hàng thật.

## 1. Batch, serial và các định danh liên quan

### 1.1. Batch nhận diện một tập lượng

Batch dùng để phân biệt phần lượng của cùng material có chung nguồn gốc hoặc các đặc điểm được doanh nghiệp xác định. Một batch có thể có nhiều đơn vị, nằm ở nhiều storage locations và ở nhiều stock types.

Một batch không nhất thiết chỉ tương ứng một receipt document. Nếu nghiệp vụ cho nhận nhiều lần vào cùng batch, cần giữ mỗi receipt và supplier lot/reference tương ứng. Không gộp hai lô vật lý khác nhau vào một batch chỉ vì cùng material hoặc ngày nhận.

Trong vật tư batch-managed, goods movement cần mang batch của lượng liên quan; batch master và batch stock là hai lớp dữ liệu khác nhau. [Working with Batches — SAP Help](https://help.sap.com/docs/SAP_ERP/96bf9ad642cf4b26a29595e3d573fb8c/d664bd534f22b44ce10000000a174cb4.html).

### 1.2. Serial nhận diện từng đơn vị

Serial number dùng theo dõi từng đơn vị vật lý của material. Với fixture EA của bài, một đơn vị đã serialize phải có một serial phù hợp và không được đồng thời xuất hiện như hai đơn vị tồn khả dụng.

Không dùng serial string một mình làm khóa trong mọi hệ thống. Giữ material, logical system/client và các identifiers liên quan; xác minh quy tắc uniqueness của triển khai. Số nhà sản xuất có thể cần mapping thay vì coi mọi nhà sản xuất đều cấp số duy nhất toàn cầu.

Serial profile điều khiển các business procedures, yêu cầu nhập/tạo serial, stock check và quan hệ equipment. Không suy tất cả materials có serial đều bắt buộc serial ở mọi bước.

### 1.3. Hai lớp có thể cùng áp dụng

Một material có thể vừa batch-managed vừa serialized trong scenario được hỗ trợ:

~~~text
Material MAT-S07
  Batch ST-A07
    Serial S07-001
    Serial S07-002
    ...
~~~

Batch trả lời “nhóm sản xuất/nguồn nào”; serial trả lời “đơn vị nào trong nhóm”. Một serial được đưa vào một movement có batch phải phù hợp dữ liệu stock của nó theo control được cấu hình.

Không chọn đúng batch rồi nhập bất kỳ serial nào cho đủ số lượng. Cũng không chọn đúng serial nhưng bỏ batch nếu transaction cần cả hai.

### 1.4. Không nhầm với equipment, HU và valuation type

| Đối tượng | Mục đích chính | Không tự thay thế |
|---|---|---|
| Material | Mã loại vật tư/sản phẩm | Không phân biệt mọi đơn vị vật lý |
| Batch | Nhận diện một tập lượng/lô | Không nhận diện từng chiếc trong lô |
| Serial | Nhận diện từng đơn vị | Không tự tạo genealogy thành phần sản xuất |
| Equipment | Đối tượng kỹ thuật cho dữ liệu/lịch sử bảo trì theo thiết kế | Không đồng nhất mọi equipment với stock unit |
| Handling unit | Đơn vị đóng gói/quản lý logistics | Không thay batch/serial của hàng bên trong |
| Storage bin/location | Vị trí | Không chứng minh nguồn gốc hoặc chủ sở hữu |
| Valuation type | Phân biệt partial stock phục vụ valuation | Không tự là batch hoặc serial |
| Supplier batch | Mã lô từ nhà cung cấp | Không luôn bằng internal SAP batch |

Một pallet HU chứa hai batches không được coi là một batch mới chỉ vì chung pallet. Một batch ở hai pallets vẫn có thể là cùng định danh batch.

Serial có thể gắn equipment và equipment view theo profile/ứng dụng. Không nghiệm thu bằng việc có một equipment number rồi kết luận mọi stock movement của serial đã đúng.

## 2. Thiết kế khóa và phạm vi quản lý

### 2.1. Batch level quyết định phạm vi duy nhất

Tùy sản phẩm/triển khai, batch level có thể được định nghĩa ở plant, material hoặc client. Khóa nghiệp vụ phải phản ánh level thực tế:

| Batch level | Cách hiểu để đối chiếu |
|---|---|
| Plant | Material + plant + batch phân biệt đối tượng |
| Material | Material + batch dùng xuyên plants trong phạm vi hệ thống |
| Client | Batch được kiểm tính duy nhất trên client theo cấu hình |

SAP Learning mô tả các mức này trong quá trình xử lý batch. Không chọn level chỉ từ thói quen đặt số. [Processing Batches — SAP Learning](https://learning.sap.com/courses/processes-in-sap-s-4hana-ewm/processing-batches).

Với Public Cloud, SAP KBA mô tả batch level ở material và class type 023 trong phạm vi sản phẩm đó. Không áp lựa chọn plant-level/class 022 của một hệ thống khác vào Public Cloud. [KBA 3078948 — Batch level usage of class 022 and 023](https://userapps.support.sap.com/sap/support/knowledge/en/3078948).

### 2.2. Level và number assignment là hai quyết định

- Level: phạm vi nào làm batch trở nên duy nhất?
- Number assignment: ai cấp số, nội bộ hay bên ngoài, format/range nào?
- Supplier mapping: mã lô nhà cung cấp được lưu/nối như thế nào?
- Reuse policy: khi nào được dùng một batch đã tồn tại cho receipt mới?
- Cross-system mapping: cùng chuỗi ký tự ở hai systems có cùng đối tượng không?

Một số tự động được cấp không bảo đảm supplier batch được nhập đúng. Một barcode quét thành công không chứng minh số đó thuộc material đang nhận.

Không đổi batch level trên tenant đang có stock để làm một ca thử thuận tiện. Đó là thay đổi nền dữ liệu có prerequisites và phạm vi ảnh hưởng riêng.

### 2.3. Master data khác stock data

Batch master giữ các thuộc tính chung, ví dụ nguồn, ngày sản xuất/SLED hoặc classification theo thiết kế. Stock data giữ lượng theo plant/storage location/stock type và các chiều stock khác.

Ví dụ:

~~~text
MAT-R07 / RM-A07:
  L01 unrestricted:30 KG.
  L02 unrestricted:0 KG.
  Quality inspection:0 KG.
Master batch vẫn tồn tại khi một location về 0.
~~~

Không xóa batch master vì một location hết tồn. Ngược lại, tạo batch master chưa làm xuất hiện quantity; cần receipt/stock event hợp lệ.

### 2.4. Classification phục vụ lựa chọn và mô tả

Characteristics có thể ghi grade, potency, nguồn gốc, supplier lot hoặc các thuộc tính cần truy xuất. Class type phải phù hợp batch level/product.

Cần phân biệt:

1. Characteristic được khai báo.
2. Giá trị được nhập đúng và có nguồn chứng minh.
3. Giá trị được quy trình selection sử dụng.
4. Quyền thay đổi và history khi giá trị đổi.
5. Giá trị hiện tại so với dữ liệu ở thời điểm posting.

Một trường “Quality=Passed” do người dùng nhập không tự thay thế inspection lot/usage decision của QM. Nếu policy dựa trên kết quả kiểm nghiệm, phải nối được hồ sơ nguồn.

### 2.5. Định danh ổn định và lịch sử thay đổi

Một report hiện tại có thể thấy batch characteristic hoặc material/serial relationship mới. Muốn giải thích giao dịch cũ, dùng dữ liệu trên chứng từ/history tại thời điểm đó và master change evidence phù hợp.

SAP có released CDS view về serial–material document cung cấp material/serial tại thời điểm đưa vào document item; thay đổi equipment master sau không được phản ánh ngược như thể document cũ đã dùng định danh mới. [Serial Number Material Document 2 — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/6a39125a261e42fc83a81fbc7a534893.html).

Không sửa file export cũ để mọi dòng dùng current master. Giữ mapping và thời điểm đổi nếu nghiệp vụ cho thay định danh.

## 3. Cấu hình và dữ liệu chủ phải chốt trước

### 3.1. Checklist batch

| Nhóm | Cần xác nhận |
|---|---|
| Material/plant | Batch management requirement đúng scope |
| Batch level | Plant/material/client đúng triển khai |
| Number assignment | Internal/external, format và uniqueness |
| Batch classification | Class/characteristics, nguồn giá trị và quyền maintain |
| Status management | Có dùng không; restricted/unrestricted và quy trình đổi |
| Shelf life | Total/minimum remaining shelf life và checks tại scenario |
| Determination | Search/selection/sort cho IM/production/delivery hoặc warehouse |
| Interfaces | Supplier lot, SLED, batch mapping không bị mất qua message |
| Change/history | Ai sửa, thời điểm, data nào lưu ở document |
| Display/report | Có đủ quyền và phạm vi để trace current/history |

Không bật batch requirement cho material đang có stock mà bỏ qua prerequisites/migration. Với dữ liệu cũ thiếu batch, cần một kế hoạch chuyển đổi đã được duyệt; không tạo một batch “UNKNOWN” rồi tuyên bố đã truy được nguồn.

### 3.2. Checklist serial

Serial profile được gán ở material/plant, xác định procedures cần/có thể/không được nhập serial và các kiểm soát liên quan. [Serial Number Profile — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2bc3ee8d1c83404e8cf62418640004f2/960eb753128eb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2023.latest).

Trước test, ghi:

~~~text
Material và plant:
Serial profile:
Procedures của GR/GI/transfer/delivery/return cần thử:
Yêu cầu serial mandatory/optional:
Có được tạo serial mới trong action không:
Stock check và mức phản ứng khi không nhất quán:
Equipment/category/view requirements:
Cross-plant profile compatibility:
UoM của đơn vị serialize:
Uniqueness/format và external manufacturer mapping:
~~~

Nếu fixture yêu cầu chặn serial sai stock, profile phải thực hiện stock consistency check ở mức phù hợp. Không mặc định chỉ có một trường serial trên UI là đủ ngăn lỗi.

### 3.3. Số serial phải khớp lượng theo đơn vị serialize

Với EA của case:

~~~text
Document quantity 3 EA ->3 serial khác nhau, hợp lệ.
Không dùng 2 serial cho 3 EA.
Không nhập S07-005 hai lần để làm đủ 2 EA.
~~~

Với box/pallet hoặc alternate UoM, phải chuẩn hóa quantity theo đơn vị mà serialization procedure yêu cầu.2 BOX × 5 EA không có nghĩa chỉ cần 2 serial nếu từng EA được serialize.

Không áp quy tắc một serial cho một KG phân số mà không có thiết kế unit/model thích hợp. Fixture dùng EA cho serialized material để tránh mơ hồ.

### 3.4. Equipment có cần đầy đủ hay không phải chốt riêng

Nếu cần bảo trì từng thiết bị, xác định equipment relationship, equipment view/category và lịch sử service. Nếu chỉ kiểm stock serial, không yêu cầu một full equipment view như tiêu chí mặc định.

Đừng dùng việc không tìm thấy equipment ở một app để kết luận serial chưa được tạo; kiểm đúng app/master/reference. Tương tự, một HTTP 201/job success chưa đủ nếu object chưa đọc lại được.

Khi dùng API/mass create, phải kiểm capability/restrictions đúng release và readback từng object, không chỉ tổng job success.

## 4. Stock type, batch status và shelf life

### 4.1. Ba lớp khác nhau

| Lớp | Câu hỏi |
|---|---|
| Stock type | Lượng đang unrestricted, quality inspection, blocked... ở đâu? |
| Batch status | Batch đang restricted/unrestricted nếu dùng status management? |
| Shelf life | SLED/remaining life có đạt điều kiện ngày/quy trình không? |

Một batch status unrestricted vẫn có thể có quantity trong quality inspection stock. Một batch chưa hết hạn cũng có thể bị restricted vì lý do chất lượng khác.

SAP minh họa batch unrestricted nhưng đang trong inspection stock nên chưa khả dụng như stock đã release; status và stock type cần được đọc riêng. [Changes to Batch Status — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4eb099dbc8a6435c9b36a854a7e05522/07feb753128eb44ce10000000a174cb4.html).

Không đổi status để thay usage decision nếu quy trình QM yêu cầu. Không chỉ xem SLED rồi bỏ batch status.

### 4.2. Shelf-life check phụ thuộc cấu hình

Cần xác nhận check được active ở scope liên quan, material/PO có remaining shelf-life requirement và ngày dùng để kiểm.

Khi có total shelf life, hệ thống có thể tính SLED từ production date theo quy tắc. Nếu không có, scenario có thể yêu cầu nhập SLED trực tiếp. Không tự nhập cả hai ngày không nhất quán để vượt field bắt buộc.

SAP mô tả tính/check SLED và vai trò minimum remaining life tại receipt. [Calculating and Checking the Shelf Life Expiration Date — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/1effb753128eb44ce10000000a174cb4.html?q=batch+management).

Warning và error phụ thuộc configuration. Nếu policy lab yêu cầu chặn mà tenant chỉ warning và vẫn post được, đó là control gap/FAIL của policy; không đổi tên warning thành “blocked”.

### 4.3. Batch đã tồn tại, SLED mới khác phải được phát hiện

Khi receipt thêm vào một batch đã có, SLED/production date mâu thuẫn cần được xem như vấn đề dữ liệu. Behavior lưu/ghi đè phụ thuộc sản phẩm, message configuration và luồng; không suy một quy tắc chung cho mọi release.

Giữ:

~~~text
Existing batch/SLED:
Receipt proposed SLED:
Source supplier label/certificate:
Message:
Posting có thực hiện không:
Batch master sau:
Material document date value:
Actor/reason:
~~~

Không mở batch master đổi ngày cho khớp một receipt nghi ngờ trước khi giữ evidence. Nếu hai lô vật lý khác nhau, có thể cần batch riêng thay vì ghi đè thuộc tính của một lô cũ.

### 4.4. FEFO khác FIFO và khác kiểm soát bắt buộc

FEFO ưu tiên hạn dùng gần nhất trong tập đủ điều kiện; FIFO ưu tiên luồng vào trước theo tiêu chí đã chọn. Không gọi một danh sách sort theo batch number là FEFO.

Batch determination có selection criteria, sort và allocation; automatic proposal có thể được sửa thủ công tùy process/quyền. SAP mô tả automatic/manual batch determination và batch splits trong delivery. [Batch Determination for Deliveries — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/55feb753128eb44ce10000000a174cb4.html).

Do đó, test cần kiểm cả proposal và override. Một sort đúng chưa đủ nếu người dùng chọn batch hết hạn mà vẫn post trái policy.

### 4.5. Batch management không tự là split valuation

BatchA vàBatchB có thể được theo dõi lượng riêng nhưng dùng chung valuation theo material/area nếu không có thiết kế split/batch valuation tương ứng.

Serial cũng không tự tạo giá riêng cho từng chiếc. Trong bài, trace identity và financial value là hai đường đối chiếu. Đừng lấy tổng batch count hoặc serial count làm bằng chứng inventory valuation đã đúng.

Nếu cần giá theo valuation type/batch, phải có fixture valuation riêng: class, price control, UoM, accounting và supported process. Không lấy cách tính serial/batch valuation của SAP Business One áp cho SAP S/4HANA.
## 5. Yêu cầu truy xuất phải viết thành câu hỏi có thể kiểm

### 5.1. Truy ngược và truy xuôi

| Hướng | Câu hỏi |
|---|---|
| Truy ngược | Một lô thành phẩm/serial đến từ receipt, supplier lot hoặc các input batches nào? |
| Truy xuôi | Một input batch đã đi vào orders/output batches nào, còn ở đâu và đã giao cho ai? |
| Tồn hiện tại | Tại cutoff, quantity/serial nào còn trong plant/location/stock type? |
| Lịch sử | Những receipt, transfer, issue, production, delivery, return/reversal nào đã xảy ra? |
| Ngoại lệ | Có mắt xích thiếu, planned chưa post, interface lỗi hoặc dữ liệu archived chưa xem không? |

Một danh sách suppliers đã bán cùng material không phải truy ngược batch. Một danh sách customers mua cùng material không phải tập affected customers của một input batch cụ thể.

### 5.2. Genealogy cần sự kiện và liên kết

Chuỗi cơ bản:

~~~mermaid
flowchart LR
    A["Supplier lot / PO / receipt"] --> B["Raw-material batch"]
    B --> C["Goods issue vào order"]
    C --> D["Production/process order"]
    D --> E["Goods receipt output batch"]
    E --> F["Delivery / batch split / goods issue"]
    F --> G["Customer và lượng đã giao"]
~~~

Các liên kết phải đến từ documents/events đã ghi trong phạm vi. BOM cho biết kế hoạch/thành phần chuẩn; không chứng minh một batch đã thực sự được tiêu dùng.

Một production order dùng nhiều input/output batches có thể chỉ cho biết quan hệ ở cấp order. Không tự suy phân bổ chính xác mỗi KG input vào từng chiếc thành phẩm nếu hệ thống không ghi đủ granularity.

### 5.3. Planned allocation khác actual posted usage

Reservation, picking proposal, planned GI hoặc production confirmation chưa có goods movement thành công là thông tin dự kiến/đang xử lý, không tự là usage đã post.

SAP mô tả batch where-used dựa trên goods movements thành công và có thể thêm planned movements dưới dạng temporary allocation; các giới hạn của order nhiều output batches cũng cần được biết. [Batch Where-Used List — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/64feb753128eb44ce10000000a174cb4.html?profile=20037263).

Báo cáo nên có hai tập:

~~~text
Actual posted lineage: dùng để kết luận đã sử dụng/đã giao.
Planned/pending lineage: dùng để cảnh báo, ngăn tiếp tục và xử lý ngoại lệ.
~~~

Không cộng planned 20 KG và actual 20 KG của cùng nhu cầu thành 40 KG.

### 5.4. Phạm vi dữ liệu và giới hạn phải hiển thị

Ghi ít nhất:

- System/client, product/release và app/report.
- Logical systems/warehouses nằm trong scope.
- Posting cutoff và extraction timestamp.
- Levels đã expand, transfers/returns/reversals có được xem không.
- Archived usage có được đưa vào không.
- Planned records có tách riêng không.
- Quyền user có che bớt plant/customer/documents không.
- Mắt xích ngoài hệ thống có dữ liệu xác minh nào.

Một report không tìm thấy không chứng minh “không từng có usage” nếu filter/time range/quyền/archiving chưa đủ. Kết luận nên nêu coverage và exceptions.

## 6. Case TR07-BATCH: nguồn, sản xuất và giao khách

### 6.1. Dữ liệu và giả định

Không có PRACTICE_CONTEXT riêng được cung cấp; đây là fixture tự tạo cho bài.

| Đối tượng | Giá trị giả lập |
|---|---|
| Company | C 807 |
| Plant | P807 |
| Storage locations | L01 và L02 |
| Raw material | MAT-R07, base UoM KG, batch-managed |
| Finished material | MAT-F07, base UoM EA, batch-managed |
| Supplier 1 | SUP-A07 |
| Supplier 2 | SUP-B07 |
| Customers | CUS-107 vàCUS-207 |
| Batch level của fixture | Material |
| Initial stock |0 cho các materials/batches trong case |
| Stock type của nhánh chính | Unrestricted-use, batches được release theo policy lab |
| Dates | Tháng 09/2027, từng event có document/posting date cùng ngày |
| Reversal/return/scrap/transfer ngoài bảng | Không có trong nhánh chính |
| Valuation/tax/FX | Không tính trong nhánh genealogy |
| Warehouse/integration | Local IM fixture; không giả đã chạy EWM/MES |
| Production model | Hai orders, mỗi order đúng một output batch và một receipt output trong fixture |

Raw KG và finished EA không cộng trực tiếp. Case không cung cấp định mức/yield, các thành phần khác hay valuation để cân khối lượng/giá thành toàn order. Mục tiêu là source/usage/output/customer trace và quantity theo từng material/UoM.

### 6.2. Receipts và master mapping

| Ngày | Nhãn | Supplier | Supplier lot | Internal batch | Material | Quantity/đích |
|---|---|---|---|---|---|---|
|01/09 |R-A |SUP-A07 |EXT-A771 |RM-A07 |MAT-R07 |100 KG vào L01 |
|02/09 |R-B |SUP-B07 |EXT-B881 |RM-B07 |MAT-R07 |60 KG vào L01 |

Master batch cần giữ đúng supplier-lot mapping và các nguồn certificate/label thử nếu nằm trong scope. Không dùng một internal batch chung choR-A/R-B rồi mới cố phân biệt supplier bằng comment sau.

Batch level material của fixture nghĩa là MAT-R07/RM-A07 là định danh dùng xuyên locations/plants trong scope; current quantity vẫn được theo dõi theo location và stock type.

### 6.3. Chuỗi giao dịch

| Ngày | Nhãn | Event đã post theo fixture |
|---|---|---|
|03/09 |T-A |Chuyển 30 KG RM-A07 từ L01 sang L02, vẫn cùng material/batch |
|04/09 |GI-P1 |Issue 40 KG RM-A07 từ L01 và20 KG RM-B07 từ L01 vào order ORD-107 |
|05/09 |GR-P1 |Receipt 50 EA MAT-F07/batch FG-107 từ ORD-107 vào L01 |
|06/09 |GI-P2 |Issue 30 KG RM-A07 từ L02 và10 KG RM-B07 từ L01 vào ORD-207 |
|07/09 |GR-P2 |Receipt 30 EA MAT-F07/batch FG-207 từ ORD-207 vào L01 |
|08/09 |D-101 |Goods issue 30 EA FG-107 theo delivery choCUS-107 |
|08/09 |D-201 |Goods issue 10 EA FG-107 theo delivery choCUS-207 |
|09/09 |D-202 |Goods issue 20 EA FG-207 theo delivery choCUS-207 |
|10/09 |CUT-B |Chụp cutoff sau tất cả events trên |

ORD-107/ORD-207 vàR-A/GI-P1 là nhãn, không phải số SAP thật. Khi thực hành giữ document/year/item, order, delivery/batch subitem và references thật.

### 6.4. Checkpoints nguyên liệu

RM-A07:

~~~text
Receipt 100 KG.
Transfer 30 KG L01→L02: tổng không đổi.
Issue vào ORD-107:40 KG từ L01.
Issue vào ORD-207:30 KG từ L02.

L01 cuối =100 -30 -40 = 30 KG.
L02 cuối =30 -30 = 0 KG.
Tổng RM-A07 cuối =30 KG.
Actual issued =70 KG.
~~~

RM-B07:

~~~text
Receipt 60 KG.
Issue ORD-107:20 KG.
Issue ORD-207:10 KG.
L01 cuối =30 KG.
Actual issued =30 KG.
~~~

Tổng MAT-R07 tại cutoff 60 KG:30 của RM-A07 và30 của RM-B07. Tổng raw issue 100 KG. Không cộng raw issue 100 KG với finished receipt 80 EA để tạo một tổng vật tư duy nhất.

### 6.5. Checkpoints thành phẩm

| Batch | Receipt output | GiaoCUS-107 | GiaoCUS-207 | Tồn cuối L01 |
|---|---:|---:|---:|---:|
| FG-107 |50 EA |30 EA |10 EA |10 EA |
| FG-207 |30 EA |0 EA |20 EA |10 EA |
| **Tổng** |80 EA |30 EA |30 EA |20 EA |

Cần kiểm PGI/goods issue đã post; delivery được tạo nhưng chưa xuất hàng thuộc planned/pending scope riêng. Trong bảng chính, D-101/D-201/D-202 đều đã post GI.

Billing/invoice không cần để chứng minh hàng đã được xuất theo delivery của fixture. Nếu cần chứng minh hóa đơn/công nợ, bổ sung chứng từ billing/FI riêng; không dùng PGI làm bằng chứng đã thanh toán.

## 7. Truy ngược và truy xuôi case BATCH

### 7.1. Truy ngược FG-107

Expected lineage:

~~~text
FG-107 / MAT-F07 /50 EA receipt GR-P1
  -> ORD-107
     -> GI-P1 input RM-A07 /40 KG
        -> R-A / SUP-A07 / supplier lotEXT-A771.
     -> GI-P1 input RM-B07 /20 KG
        -> R-B / SUP-B07 / supplier lotEXT-B881.
~~~

Cần có cả input sources, không dừng sau khi thấy supplierA. Nếu query chỉ trả RM-A07 vì filter đang chọn một batch, chưa phải complete backward trace của FG-107.

BOM không thay GI-P1. Một batch có trong component reservation nhưng không được issue thành công không được ghi thành actual input.

### 7.2. Truy xuôi RM-A07

Expected:

~~~text
RM-A07:
  Còn 30 KG tại P807/L01.
  Đã dùng 40 KG vào ORD-107 -> FG-107.
  Đã dùng 30 KG vào ORD-207 -> FG-207.

Output batches có liên hệ:
  FG-107:50 EA; delivered 40, stock 10.
  FG-207:30 EA; delivered 20, stock 10.

Customer links:
  CUS-107:30 EA FG-107.
  CUS-207:10 EA FG-107 + 20 EA FG-207 = 30 EA.
~~~

Tập thành phẩm có liên hệ 80 EA; đã giao 60 EA; còn 20 EA.30 KG raw còn lại và80 EA output là hai loại lượng, không cộng thành 110 “đơn vị affected”.

### 7.3. Mô phỏng cảnh báo chất lượng từ supplierA

Giả định ngày 10/09 có yêu cầu thử đánh giá scope liên quan supplier lotEXT-A771, không khẳng định mọi sản phẩm đó bị lỗi.

Tập cần xem xét theo fixture:

- RM-A07 còn 30 KG ở L01.
- FG-107/FG-207 có actual input từ RM-A07.
-20 EA thành phẩm còn kho thuộc hai batches.
-60 EA thành phẩm đã giao, theo ba delivery links và hai customers.
- Open/planned allocations từ RM-A07 nếu có trong nhánh mở rộng, tách riêng.

RM-B07 tồn 30 KG không tự bị đưa vào tập raw bị cảnh báo chỉ vì cùng material. Nhưng output FG-107/FG-207 dùng cảA vàB vẫn có liên hệA; không loại chúng chỉ vì cũng có nguyên liệu tốt từB.

Tập “có khả năng liên quan” không phải kết luận kiểm nghiệm từng EA lỗi. Quyết định hold/release/recall theo owner nghiệp vụ/chất lượng và dữ kiện được duyệt. Bài không gửi thông báo thật.

### 7.4. Không phân bổ tỷ lệ giả

ORD-107 dùng 40 KG A và20 KG B tạo 50 EA. Không suy rằng chỉ 50 × 40/60 EA thành phẩm thuộcA rồi làm tròn để thu hẹp scope. Hệ thống fixture ghi ở cấp order/output batch, không ghi mỗi EA nhận bao nhiêu KG từA.

Nếu yêu cầu truy chính xác từng chiếc, cần capture/genealogy ở granularity đủ, có thể qua unit serial/MES/process data phù hợp. Batch where-used một mình không tự tạo dữ liệu chưa ghi.

### 7.5. Nhiều output batches trong cùng order

Nhánh mở rộng riêng: một order có hai production runs nhưng dùng chung order number, hai output batches và nhiều input batches. Nếu dữ liệu chỉ gắn ở order level, không mặc định where-used phân biệt được từng run.

Ghi limitation và chọn tập liên quan thận trọng theo mục tiêu. Cần source data theo run/operation/time/container hoặc cơ chế khác được thiết kế để phân biệt; không “suy chính xác” từ thứ tự dòng export.

### 7.6. Giao hàng batch split

Nếu một delivery item chứa FG-107 và FG-207, trace cần xuống batch subitems/actual issue lines. Không gán toàn item cho batch đầu tiên hoặc lặp toàn item quantity cho từng batch.

Ví dụ độc lập:

~~~text
Delivery item total 25 EA.
Batch split:
  FG-107:10 EA.
  FG-207:15 EA.
Tổng vẫn 25 EA, không phải 50 EA.
~~~

Đọc batch/quantity trên source đã post và downstream documents cần thiết. Nếu billing gộp lại một dòng, giữ bridge tới delivery split; không bỏ định danh lô vì output thương mại được gộp.

## 8. Nhánh kiểm shelf life và lựa chọn batch

### 8.1. Fixture FEFO độc lập

Không cộng vào TR07-BATCH. Material MAT-L07, đơn vị EA, ba batches tại cùng location:

| Batch | Quantity unrestricted | SLED | Batch status |
|---|---:|---|---|
| LF-A07 |20 EA |30/09/2027 |Unrestricted |
| LF-B07 |30 EA |31/10/2027 |Unrestricted |
| LF-C07 |40 EA |31/08/2027 |Restricted theo policy lab |

Ngày selection 10/09/2027. Nhu cầu 25 EA. Policy lab yêu cầu batch chưa hết hạn, đủ minimum remaining life đã chốt cho yêu cầu và không restricted; trong fixtureA/B đều đạt yêu cầu remaining life, C không được dùng.

Sort theo SLED tăng dần trong tập hợp lệ:

~~~text
Đề xuấtA20 +B 5 = 25 EA.
A còn 0; B còn 25 nếu GI đúng đề xuất.
C không nằm trong tập được phép.
~~~

Không lấyC có SLED sớm nhất để gọi đó là FEFO. FEFO là chọn sớm nhất trong **tập đủ điều kiện**, không phải bỏ qua expiry/status.

### 8.2. Ca âm cần có

- Thiếu SLED khi receipt bắt buộc.
- Production date/SLED không nhất quán theo dữ liệu.
- Receipt remaining life dưới yêu cầu.
- Batch existing có ngày khác receipt mới.
- Batch hết hạn hoặc restricted được chọn thủ công.
- Automatic proposal đúng nhưng user override sai.
- Batch đủ tổng quantity nhưng phần unrestricted không đủ.
- Ngày selection/cutoff khác ngày post gây expired boundary.

Message code và warning/error thực tế phụ thuộc cấu hình. Case yêu cầu chặn thì phải kiểm action không post thành công ngoài policy, không chỉ chụp một warning.

### 8.3. Không dùng ngày hết hạn thay cho chất lượng

A chưa hết hạn không tự chứng minhA đã đạt inspection. Nếu quantity đang QI hoặc có quality decision chưa hoàn tất, phải giữ condition đó trong selection/control.

Nếu policy chặn xuất nhưng hệ thống vẫn cho override, report phải ghi FAIL/gap hoặc ngoại lệ được duyệt, không xóa action khỏi history.
## 9. Case TR07-SERIAL: cùng batch, từng đơn vị

### 9.1. Fixture độc lập

Không cộng nhánh này vào materials/orders của TR07-BATCH.

| Dữ kiện | Giá trị |
|---|---|
| Material | MAT-S07, base/serialization unit EA |
| Plant | P807 |
| Locations | L01/L02 |
| Management | Batch-managed và serialized trong scenario thử được hỗ trợ |
| Batch level | Material theo fixture |
| Serial control | Mandatory cho các GR/GI/transfer/return đang thử |
| Stock check | Yêu cầu ngăn serial không khớp source stock trong lab |
| Initial stock |0 |
| Supplier | SUP-S07 |
| Customer | CUS-S07 |
| Valuation/FI | Không tính trong nhánh identity |
| Return process | Return vào QI theo fixture; chưa release |
| Additional movements | Không có ngoài bảng |

Profile và movement groups/procedures phải được map trước. Không khẳng định mọi serial profile chuẩn đều đã có controls của lab.

### 9.2. Serial sets ở receipt

| Receipt | Batch | Quantity | Serial list |
|---|---|---:|---|
| SR-A |ST-A07 |6 EA |S07-001,002,003,004,005,006 |
| SR-B |ST-B07 |4 EA |S07-007,008,009,010 |

Các số viết rút gọn 002... trong bảng có cùng prefix S07-. Khi tạo/test input thực tế, dùng đầy đủ S07-002...S07-010, giữ leading zeros như identifiers.

Không để spreadsheet/API tự đổi S07-001 thành số 1 hoặc bỏ prefix. String barcode sau scan phải được đối chiếu với material/batch/document, không chỉ nhìn quantity tăng.

### 9.3. Chuỗi sự kiện đã post theo fixture

| Nhãn | Sự kiện |
|---|---|
| SR-A/SR-B |Nhận đủ 10 EA vào P807/L01/unrestricted với batches/serial sets như trên |
| ST-1 |Chuyển S07-003 và S07-004 từ L01 sang L02, batch ST-A07 giữ nguyên |
| SD-1 |Xuất giaoCUS-S07: S07-001/S07-002 thuộc ST-A07 và S07-007/S07-008 thuộc ST-B07 |
| RT-1 |Khách trả S07-001, nhận vào P807/L01/QI, batch ST-A07; chưa usage decision/release |
| CUT-S |Chụp cutoff sauRT-1 |

SD-1 có thể cần batch split/items theo app. Số lượng theo batch ở delivery phải khớp serial sets của từng batch.

RT-1 là return vật lý/process được phép, không phải cancellation củaSD-1. Gross outbound event vẫn có 4 EA, sau return ròng đang ở customer3 EA. Không xóaSD-1 khỏi history chỉ vì cóRT-1.

### 9.4. Sổ serial tại cutoff

| Serial | Batch | Current location/state theo fixture | History trọng tâm |
|---|---|---|---|
| S07-001 |ST-A07 |P807/L01/QI |GR→outbound GI→customer return |
| S07-002 |ST-A07 |Đã giaoCUS-S07, chưa return |GR→outbound GI |
| S07-003 |ST-A07 |P807/L02/unrestricted |GR→transfer L01→L02 |
| S07-004 |ST-A07 |P807/L02/unrestricted |GR→transfer L01→L02 |
| S07-005 |ST-A07 |P807/L01/unrestricted |GR |
| S07-006 |ST-A07 |P807/L01/unrestricted |GR |
| S07-007 |ST-B07 |Đã giaoCUS-S07, chưa return |GR→outbound GI |
| S07-008 |ST-B07 |Đã giaoCUS-S07, chưa return |GR→outbound GI |
| S07-009 |ST-B07 |P807/L01/unrestricted |GR |
| S07-010 |ST-B07 |P807/L01/unrestricted |GR |

“Đã giao customer” là business state suy từ posted delivery/return history trong fixture. Tên system status thật phải đọc từ serial object; không tự gán một mã status nội bộ cho mọi release.

### 9.5. Checkpoints tổng lượng

~~~text
Current own stock:
  L01 unrestricted:S07-005,006,009,010 ->4 EA.
  L02 unrestricted:S07-003,004 ->2 EA.
  L01 QI:S07-001 ->1 EA.
  Tổng tồn trong plant:7 EA.

Đã giao chưa trả:
  S07-002,007,008 ->3 EA.

Gross receipt 10
  - gross outbound 4
  + customer return 1
  = current plant stock 7 EA.
~~~

Theo batch:

| Batch | Unrestricted | QI | Tổng trong plant | Customer chưa return |
|---|---:|---:|---:|---:|
| ST-A07 |4 EA |1 EA |5 EA |1 EA |
| ST-B07 |2 EA |0 EA |2 EA |2 EA |
| **Tổng** |6 EA |1 EA |7 EA |3 EA |

Một report chỉ đếm 6 serial unrestricted mà so với tổng stock 7 gồm QI sẽ báo chênh giả. Ngược lại, tổng 7 đúng nhưng S07-003 bị ghi L01 thay L02 vẫn là lỗi vị trí.

### 9.6. Serial history không chỉ là current stock list

SAP Serial Number History cho phép theo document liên quan và dữ liệu lắp/tháo khi có; có thể đi tới material, production, sales/delivery, inspection documents trong phạm vi được ghi. [Serial Number History — SAP Help](https://help.sap.com/docs/sap_s4hana_cloud/32da8359c8ee4e8b8e8c5e15cacba5aa/7e0eb753128eb44ce10000000a174cb4.html?locale=en-us&source=redirect).

Do đó:

- Current list trả lời S07-001 đang QI.
- History phải vẫn cho thấy nó từng được giao ởSD-1 và nhận lại ởRT-1.
- Supplier receipt/source của nó vẫn phải truy được.
- Return không tự chứng minh invoice đã credit hay payment đã refund.
- Equipment maintenance history chỉ bổ sung nếu được dùng; không thay stock documents.

Không đánh “chưa từng giao” chỉ vì serial đã trở lại kho.

## 10. Ca âm của serialization và consistency

### 10.1. Quantity 3 nhưng chỉ có 2 serial

Nhánh clone từ stock đủ:

~~~text
Request issue 3 EA.
Serials:S07-005, S07-006.
~~~

Expected lab là không hoàn tất posting thiếu một serial. Giữ message và readback để chứng minh quantity/serial stock chưa thay ngoài ý định.

Không tự tạo một serial mới không có đơn vị vật lý/source receipt chỉ để đủ 3. Nếu app auto-creates serial ở bước được phép, vẫn phải chứng minh đó đúng quy trình và đúng đơn vị, không phải cách né kiểm GI.

### 10.2. Một serial lặp hai lần

Request issue 2 EA bằng S07-005 và S07-005 là hai dòng nhập nhưng chỉ một định danh đơn vị. Expected lab không được tạo issue hợp lệ 2 EA bằng cùng serial.

Phân biệt duplicate trong cùng request với một return/receipt hợp lệ của serial đã từng giao. Case không yêu cầu “serial chưa bao giờ được xuất hiện lần thứ hai trong history”; history một đơn vị phải có nhiều events.

### 10.3. Sai source location

S07-003 hiện ở L02. Request issue nó từ L01 phải được phát hiện theo strict stock consistency của fixture.

Nếu kho thực tế đã đưa nó về L01 nhưng chưa post transfer, đó là gap vật lý–hệ thống cần xử lý. Không đổi current serial location trực tiếp trong master để làm request đi qua, bỏ mất transfer event.

### 10.4. Sai batch

S07-007 thuộc ST-B07 và đã giao ở nhánh chính. Một ca kiểm riêng từ trạng thái trướcSD-1 có thể thử dùng S07-007 cho item ST-A07.

Giữ rõ baseline của ca âm để biết lỗi mong đợi là sai batch, không chỉ “đã giao/không còn stock”. Khi nhiều lỗi cùng tồn tại, message đầu tiên chưa chứng minh mọi control khác đã được kiểm.

Expected lab: batch/serial stock phải nhất quán; không hoàn tất một movement gán serial củaB vào batch A ngoài quy trình thay đổi được hỗ trợ và có reason.

### 10.5. Serial đã giao chưa return

SauCUT-S, request issue lại S07-002 từown stock phải không được coi như một đơn vị tồn khả dụng. Strict stock check cần phát hiện trạng thái/source không phù hợp.

Đừng nhập một positive adjustment receipt giả cho S07-002 để “đưa về kho” khi hàng còn ở customer. Nếu là return thật, dùng return process và reference phù hợp.

### 10.6. Serial trong QI không tự đủ điều kiện xuất

S07-001 sauRT-1 ở QI. Policy lab yêu cầu không dùng nó như unrestricted outbound stock trước khi release được ghi đúng flow.

Một return được nhận không tự có nghĩa hàng tốt hoặc có thể bán lại. Phải giữ inspection/stock status và actual serial trong bước release/correction.

### 10.7. Stock check là control cần kiểm, không phải suy từ UI

SAP mô tả serial stock check có thể kiểm plant/location, stock type, special stock và batch theo profile/procedure. [Serial Numbers in Inventory Management — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/adbae5bcd5994f159bf2847a11397b61/e40eb753128eb44ce10000000a174cb4.html).

Nếu current quantity và serial stock lệch:

1. Chốt cùng material/plant/location/stock type/batch/special stock/cutoff.
2. So count serial hợp lệ với quantity ở cùng đơn vị.
3. Truy movements/reversals/interfaces và source documents.
4. Xác định thiếu cập nhật, sai profile, legacy data hay lỗi report.
5. Dùng correction được hỗ trợ theo owner.
6. Đọc lại history và quantity sau correction.

Không chạy một repair report hoặc direct table update không rõ phạm vi chỉ vì có chênh. Không xóa serial object để làm count bằng quantity.

## 11. Transfer, return, reversal và truy xuất

### 11.1. Transfer giữ lịch sử định danh

Chuyển batch/serial từ L01 sang L02 cần source/target đúng; tổng plant có thể không đổi nhưng location history phải có event.

Với cross-plant, kiểm material master, batch level, serial profiles và supported process ở cả hai đầu. Không suy cùng material ID là đủ điều kiện transfer mọi batch/serial.

Nếu là hai bước có stock in transfer/transit, giữ trạng thái trung gian và source/receipt references. Không báo mất serial chỉ vì nó không còn unrestricted source và chưa đến unrestricted target.

### 11.2. Reversal không xóa sự kiện

Một issue sai được cancel/reverse theo reference khác return thật. Giữ original và reversal:

~~~text
Gross issue 5.
Reversal 5.
Net issue 0.
History vẫn có hai sự kiện.
~~~

Net 0 chưa chứng minh original không từng xảy ra. Với trace/cảnh báo, người kiểm cần biết goods đã di chuyển thật chưa, cancellation phản ánh lỗi nhập hay có hoàn trả vật lý.

Serial/batch selection trên reversal phải được kiểm theo action hỗ trợ. Không giả định mọi app tự điền đúng list hoặc cho partial reversal giống nhau.

### 11.3. Return đúng serial/batch

Khi customer/supplier return:

- Nhận diện material, batch/serial thực tế.
- Nối original delivery/receipt nếu process yêu cầu.
- Kiểm quantity và stock type nhận.
- Kiểm reason và quality decision.
- Giữ outbound/gross history.
- Xử lý invoice/credit/payment riêng nếu scope có.

Một customer trả S07-001 không làm S07-002 quay lại kho dù cùng batch. Một returned batch ghi nhầm batch mới sẽ làm đứt genealogy nếu không có correction/mapping hợp lệ.

### 11.4. Repack, split, merge và rework

Đổi packaging/HU không tự tạo batch mới. Nếu nghiệp vụ thật tạo batch mới do rework/mixing/relabeling, cần một event/process tạo quan hệ input/output đủ rõ.

Không sửa batch string trong master/document để giả lineage:

~~~text
Input RM-X + input RM-Y
  -> process/rework reference
     -> output RM-Z.
~~~

Nếu chỉ có note “gộp lô” mà không quantity/source mapping, chưa đủ truy xuất. Chọn conservative scope và ghi gap, không suy unit-level precision.

## 12. Integration, quét mã và dữ liệu ngoài SAP

### 12.1. Barcode chỉ là phương thức nhập

Một scan thành công chỉ chứng minh chuỗi được đọc. Cần kiểm parsing và binding:

~~~text
Material/GTIN được map:
Internal batch:
Supplier batch:
Serial:
Quantity/UoM:
Production/SLED nếu có:
Document/item và source/target stock:
~~~

Không đưa cả chuỗi barcode vào field batch nếu parser cần tách. Không cắt leading zeros hoặc đổi letter case/characters ngoài quy tắc identifier được thiết kế.

Nếu mã nhà sản xuất khác serial nội bộ, giữ mapping có nguồn và uniqueness. Không nối chỉ theo những ký tự cuối vì “thường giống nhau”.

### 12.2. UI, API và warehouse phải cùng truyền định danh

API/integration payload cần mang các chiều bắt buộc của action. Job success/HTTP success phải được đọc lại bằng object/documents thật.

Với retry:

- Giữ external event ID/reference.
- Biết phần nào đã commit.
- Không tạo receipt/serial/batch trùng.
- Đọc kết quả từng item khi batch request có partial success.
- Kiểm messages bị pending/error và cách reprocess.
- Giữ event time, posting date và entry timestamp.

Một WMS task completed không tự chứng minh ERP material document đã post. Một MES confirmation không tự chứng minh batch input được issue thành công. Phải nối cả hai đầu và đưa lỗi chưa post vào pending scope.

### 12.3. EWM và mô hình batch phụ thuộc triển khai

Embedded/decentralized EWM, phiên bản và batch integration có thể khác. Xác nhận nơi sở hữu master, nơi tạo batch, mapping class/status/SLED và document flow.

Không trộn tài liệu EWM cũ có giới hạn batch level với tài liệu một release mới rồi chọn câu thuận tiện. Ghi product/release và kiểm khả năng thực tế.

Fixture chính là local IM; không tuyên bố đã kiểm EWM chỉ vì trace ở ERP có batch number. Nếu cần extension, bổ sung warehouse number, inbound/outbound, tasks, GI/GR posting và integration states.

### 12.4. Nguồn ngoài hệ thống và chain coverage

Có thể cần supplier certificate, external manufacturing record, transport/HU hoặc service installation data. Ghi source system/reference và thời điểm.

Không kết luận trace toàn supply chain khi chỉ nhìn documents một client. Một logical system key cần đi cùng material/batch/serial khi gộp dữ liệu đa hệ thống để tránh hai đối tượng trùng mã.

Nếu dữ liệu ngoài chưa có, ghi limitation cụ thể: đoạn supplier lot→internal batch hoặc customer delivery→installed unit chưa xác minh. “Không tìm thấy” phải đi cùng scope đã tìm.

## 13. Bộ bằng chứng để truy xuất có thể kiểm lại

### 13.1. Khóa và dữ liệu cần giữ

| Nhóm | Trường/reference |
|---|---|
| Identity | System/client, material, batch level/key, serial, equipment khi dùng |
| Stock | Plant/location/bin nếu scope, stock type, special stock/owner, UoM |
| Source | PO/item, supplier/delivery note/lot, receipt document/year/item |
| Production | Order, actual input issues, output receipts/batches, run/operation data nếu có |
| Sales | Delivery/item/batch subitem, PGI document và customer role liên quan |
| Corrections | Original/reversal/return references và reason |
| Dates | Event/document/posting/entry dates, cutoff/extraction time/timezone |
| Master | Batch characteristics/status/SLED và serial profile/stock data có hiệu lực |
| Evidence coverage | Planned/actual/archived, levels, filters, authorizations |

Customer sold-to/ship-to có thể khác nhau. Nếu yêu cầu “hàng đã đến đâu”, giữ partner role đúng; không chỉ lấy tên đầu tiên trên sales document.

### 13.2. Gói evidence TR07

| Nhãn học tập | Nội dung |
|---|---|
| E-MASTER | Batch level, flags/class, serial profile, status/SLED policies |
| E-OPEN | Tồn đầu và serial list đầu scope |
| E-RECEIPT | Internal/supplier batch mapping và source receipts |
| E-MOVE | Transfer/issue/receipt events theo batch/serial |
| E-PROD | Order input/output actual links |
| E-SALES | Delivery batch splits/PGI/customer links |
| E-RETURN | Returns/reversals và stock type sau |
| E-CURRENT | Current stock theo cùng dimensions |
| E-TRACE | Backward/forward results, filters và limitations |
| E-RECON | Quantity bridges và serial count cùng scope |
| E-RESULT | Expected/actual, kết luận và owner gaps |

Các E-* là labels quản lý hồ sơ, không phải SAP object types. Dùng dữ liệu thử hoặc che thông tin nhạy cảm khi chia sẻ.

### 13.3. Báo cáo không được nhân quantity do join

Một material document item có nhiều serials, nhiều batch links, nhiều FI lines hoặc integration attempts. Nếu nối rồi lặp item quantity cho từng serial, tổng sẽ sai.

Ví dụ:

~~~text
Receipt item 10 EA có 10 serials.
Join một dòng mỗi serial.
Không cộng item quantity 10 trên cả 10 rows thành 100 EA.
Serial count =10.
Document quantity =10 EA một lần theo item key.
~~~

Tương tự, một order liên kết hai input batches không có nghĩa output 50 EA phải cộng thành 100 EA khi truy từng input. Khi tổng affected output theo nhiều paths, deduplicate theo output/batch/document scope phù hợp.

### 13.4. Gross history và net stock cần hai views

- Gross events phục vụ audit và lineage.
- Net quantity/current serial stock phục vụ tồn tại cutoff.
- Planned/pending phục vụ cảnh báo phần chưa post.
- Returned goods cần nhận diện current state nhưng không mất outbound history.

Không bỏ reversals/returns khỏi dataset rồi kết luận net. Cũng không cộng mọi historical serial event để đếm số units hiện có; một đơn vị có nhiều events.

### 13.5. Identity và value đối chiếu theo hai đường

Batch/serial trace không tự xác nhận valuation. Nếu cần kiểm giá trị:

1. Chọn material/valuation area/type và price control.
2. Nối material document với FI/accounting references.
3. Kiểm amount/currency và stock/consumption/CO object.
4. Giữ batch/serial identity đúng source.
5. Không nhân FI item amount theo số serial rows.

Một movement nội bộ giữ valuation area có thể chỉ đổi vị trí và không tạo FI trong fixture. Không tạo journal giả chỉ để mỗi trace event có accounting document.
## 14. Runbook thực hành trong môi trường thử

### 14.1. Chuẩn bị và giới hạn

Trước khi post, điền:

~~~text
Case/branch:
Environment/product/release/app:
System/client:
Batch level:
Material/plant/location:
UoM và conversion:
Batch/serial controls cần thử:
Serial profile/procedures và stock check:
Shelf-life/status/quality policy:
User roles:
Posting cutoff và timezone:
Integration/warehouse scope:
Dữ liệu mở đầu và source references:
Các phần ngoài scope:
~~~

Roles lab gợi ý:

| Nhãn | Trách nhiệm |
|---|---|
| MD-07 | Material/batch/serial master theo quyền |
| BUY-07 | PO/supplier lot và source documents thử |
| WH-07 | Receipt/transfer/issue/return theo process |
| QM-07 | Inspection/status/release theo phạm vi |
| PP-07 | Order input/output và goods movements |
| SD-07 | Delivery/batch split/serial assignments và PGI |
| CTRL-07 | Quantity/value/CO khi nằm trong scope |
| AUD-07 | Đọc trace/history và đối chiếu |
| INT-07 | Interface diagnostics/reprocessing theo quyền |

Các nhãn không phải accounts đã tồn tại. Map quyền thực tế; không dùng admin session để chứng minh warehouse user có quyền đúng.

### 14.2. Một vòng kiểm BATCH

1. **Đọc master và opening.** Xác nhận batch-managed, level/key, units, stock đầu 0 và scope quality/status.
2. **Nhận R-A/R-B.** Đọc lại supplier lot→internal batch, lượng 100/60 KG, source document và current stock.
3. **Transfer T-A.** Kiểm source/target, cùng batch và tổng quantity không đổi.
4. **Post production inputs.** Ghi actual issues theo batch và order; không dùng reservation thay actual.
5. **Post outputs.** Kiểm output batch/quantity và liên hệ order.
6. **Post delivery scope.** Kiểm PGI/batch split/customer đúng; planned delivery giữ ngoài actual.
7. **Trace backward/forward.** Mở đủ levels và các filters đã chốt.
8. **Đối chiếu.** RM-A07 còn 30 KG, RM-B07 còn 30 KG, FG stock 20 EA, delivered 60 EA; các đơn vị giữ riêng.
9. **Mô phỏng affected scope.** Liệt kê source stock/output/customer links, không gửi thông báo thật.
10. **Kết luận.** PASS/FAIL/BLOCKED/NOT RUN và limitations rõ.

### 14.3. Một vòng kiểm SERIAL

1. Chốt profile/procedures và controls mandatory/stock consistency của fixture.
2. Nhận serial sets đúng batches, đọc lại 10 đơn vị và source.
3. Chuyển S07-003/S07-004 sang L02, kiểm count và positions.
4. Giao S07-001/S07-002/S07-007/S07-008 bằng delivery/PGI đúng batch split.
5. Nhận return S07-001 vào QI theo process; không gọi đó là reversal của delivery.
6. Đối chiếu current 7, unrestricted 6, QI 1, customer chưa return 3.
7. Mở history của S07-001/S07-003/S07-007 để thấy ba đường khác nhau.
8. Chạy ca âm trên clones/baselines phù hợp.
9. Ghi actual messages và readback; không tự sửa master để làm ca pass.
10. Hoàn tất evidence theo từng serial/source.

Một serial profile mandatory cho goods movements có thể có restrictions với backflush tùy scenario. Nếu mở rộng production serialization, kiểm compatibility và supported process trước; không bật backflush rồi giả định mọi serial sẽ tự được ghi.

### 14.4. Trạng thái test

- **PASS:** đủ preconditions, identity/quantity/history và controls đạt expected, có evidence truy được.
- **FAIL:** điều kiện đủ nhưng actual sai hoặc control không thực thi policy.
- **BLOCKED:** thiếu điều kiện cần như profile, quyền, master hoặc dữ liệu genealogy chưa được ghi.
- **NOT RUN:** chưa thực hiện.

Một trace có khoảng trống nhưng tổng lượng đúng không được đánh PASS chung. Có thể PASS phần quantity và FAIL/BLOCKED phần source linkage với kết luận tách rõ.

### 14.5. Không sửa dữ liệu để che gap

Các việc cần tránh:

- Đổi batch number trên chứng từ/export để hai nguồn trông giống nhau.
- Tạo serial mới cho một chiếc không có identity nguồn.
- Dùng một serial cho hai units để khớp quantity.
- Nhập receipt giả để serial đã giao trở lại stock.
- Xóa original event vì đã có return/reversal.
- Gán mọi output của một material cho input batch chỉ từ BOM.
- Sửa SLED/status trước khi giữ evidence mâu thuẫn.
- Cho report bỏ rows không có mapping rồi nói trace đầy đủ.
- Chạy repair/direct database update thay correction được hỗ trợ.

Nếu dữ liệu legacy không đủ, ghi mức truy được và kế hoạch bổ sung nguồn.

## 15. Chẩn đoán sai lệch

### 15.1. Triage theo lớp

| Triệu chứng | Kiểm trước | Không kết luận vội |
|---|---|---|
| Movement thiếu batch | Master scope, app/API và source/action | Barcode label thay dữ liệu document |
| Không tạo được batch cùng số | Batch level/key/number range và existing master | Mọi số giống nhau đều là duplicate lỗi |
| Hai supplier bị gộp vào một internal batch ngoài ý định | Supplier lot mapping và reuse policy | Tổng quantity đúng nên truy xuất đủ |
| Batch unrestricted nhưng không xuất được | Stock type/QI/blocked và quality process | Status field một mình quyết availability |
| Batch hết hạn vẫn được chọn | Selection/override/message control | FEFO sort tự là hard block |
| Serial count lệch stock | Cùng dimensions/UoM/cutoff, profile và events | Xóa serial để cân count |
| Serial đúng batch nhưng sai location | Transfer history và current source | Tổng plant đúng nên vị trí không quan trọng |
| Serial đúng string nhưng sai material | Composite identity và scan mapping | String tự duy nhất toàn supply chain |
| Return vẫn có outbound history | Gross và current views | History sai vì hàng đã về kho |
| Where-used không thấy usage dự kiến | Actual GI, planned filter, quyền và archive | BOM chứng minh actual use |
| Order có nhiều runs/output batches | Granularity order/run và limitations | Tỷ lệ input cho chính xác từng chiếc |
| Delivery total đúng nhưng batch trace sai | Batch subitems/PGI và serial sets | Header quantity đủ làm evidence |
| WMS completed nhưng ERP chưa có movement | Integration state và references | Warehouse task tự bằng MM/FI posting |
| Report affected quantity gấp đôi | Multiple paths/order joins, output grain | Sửa stock để khớp report |
| API success nhưng object không đọc được | Capability, item response và readback | HTTP success đủ nghiệm thu |
| Master đổi sau posting | Current và historical values | Document cũ tự dùng current master |
| Value khác theo batch ngoài dự kiến | Split valuation/type/price control | Batch/serial tự tạo unit cost riêng |
| Không xem được customer link | Authorization/scope và sources | Không có record nghĩa là chưa giao |

### 15.2. Mẫu defect

~~~text
Title: [branch][identity/control] Sai lệch cụ thể
Environment/product/release/app:
Material/plant/location/UoM:
Batch level/key hoặc material/serial:
Source documents:
Preconditions:
Action:
Expected:
Actual:
Stock type/status và cutoff:
Before/after/history:
Impact truy xuất hoặc quantity:
Evidence:
Owner và bước kiểm tiếp:
~~~

Ví dụ:

~~~text
TR07-SERIAL: report ghi S07-003 ở L01 sau transfer ST-1 sang L02.
Expected: P807/L02/unrestricted, batch ST-A07.
Actual: report row P807/L01; cần so với serial stock/history nguồn.
Impact: quantity plant vẫn 7 nhưng vị trí từng unit không đáng tin.
~~~

Chưa gọi đó là lỗi stock SAP nếu source serial object đúng mà report mapping sai. So nguồn trước để giao đúng owner.

### 15.3. Batch-level hold và local stock control

Khi batch bị nghi ngờ, owner phải xác định phạm vi hold: toàn batch ở những plants nào, một location, một stock segment hay một tập serial. Tác động của status phụ thuộc level và process.

Không dùng một local spreadsheet ghi “hold” rồi giả định mọi goods issue/delivery interface đều chặn. Test các kênh trong scope và override. Nếu chỉ là cảnh báo, nêu rõ.

Một tập serial có thể là subset của batch. Nếu dữ liệu đủ để giới hạn affected units thì ghi căn cứ; nếu thiếu granularity, không thu hẹp từ batch xuống vài serial bằng phỏng đoán.

## 16. Ma trận kiểm thử đề xuất

Đây là **kế hoạch**, không phải biên bản đã chạy SAP. Các nhánh BATCH, SERIAL và FEFO độc lập; ca âm dùng clones/trạng thái đầu đúng mục đích.

| ID | Tình huống | Expected trọng tâm | Evidence |
|---|---|---|---|
| T01 | Đọc batch level/material flags | Khóa/requirement đúng product và fixture | E-MASTER |
| T02 | R-A/R-B receipts | 100/60 KG đúng batch và supplier lots | E-RECEIPT |
| T03 | Receipt thiếu batch bắt buộc | Không hoàn tất posting thiếu identity | Message/readback |
| T04 | Gộp nguồn khác vào batch ngoài policy | Phát hiện mapping conflict | Source/master |
| T05 | T-A transfer 30 KG | Locations đúng, tổng RM-A07 không đổi | E-MOVE |
| T06 | GI-P1 actual input | 40 KG A và 20 KG B vào ORD-107 | Material docs/order |
| T07 | GR-P1 output | 50 EA FG-107 từ ORD-107 | E-PROD |
| T08 | GI-P2/GR-P2 | 30 KG A/10 KG B, output 30 EA FG-207 | E-PROD |
| T09 | Delivery/PGI | Hai customers mỗi bên 30 EA, đúng batch links | E-SALES |
| T10 | Raw cutoff | RM-A07 và RM-B07 mỗi batch 30 KG | E-CURRENT |
| T11 | FG cutoff | FG-107 và FG-207 mỗi batch 10 EA | E-CURRENT |
| T12 | Backward FG-107 | Đủ A/B sources qua ORD-107 | E-TRACE |
| T13 | Forward RM-A07 | Outputs 80 EA, delivered 60, stock 20; raw còn 30 KG | E-TRACE/E-RECON |
| T14 | Reservation chưa post | Tách khỏi actual usage, không cộng trùng | Planned/actual flags |
| T15 | Order nhiều runs/outputs | Nêu limitation, không phân bổ tỷ lệ giả | Source granularity |
| T16 | Delivery batch split | Split khớp item, đúng batch/quantity | Subitems/PGI |
| T17 | FEFO nhu cầu 25 EA | A 20+B 5; C không được dùng | Proposal/source |
| T18 | Override chọn C | Control ngăn hoặc ghi FAIL/gap thực tế | Action/readback |
| T19 | Batch unrestricted nhưng QI | Không coi QI là unrestricted usable | Stock/status/QM |
| T20 | SLED thiếu/life không đủ | Control đúng policy, không chỉ có field | Source/message |
| T21 | Existing batch SLED mâu thuẫn | Giữ before/after và actual message | Master/document |
| T22 | Serial receipts 10 EA | 10 full serials đúng batches | E-RECEIPT |
| T23 | Transfer S07-003/S07-004 | Sang L02, total plant không đổi | E-MOVE |
| T24 | Serial outbound 4 EA | Đúng 001/002/007/008 và batches | E-SALES |
| T25 | Return S07-001 vào QI | Giữ gross outbound và current QI | E-RETURN |
| T26 | Serial reconciliation | 7 total, 6 unrestricted, 1 QI, 3 chưa return | E-RECON |
| T27 | Issue 3 EA chỉ 2 serials | Không hoàn tất posting thiếu serial | Message/readback |
| T28 | S07-005 lặp cho 2 EA | Không coi là hai units hợp lệ | Request/state |
| T29 | Issue S07-003 từ L01 | Phát hiện sai source location | Profile/history |
| T30 | Serial B gán item batch A | Batch/serial nhất quán theo control lab | Source/result |
| T31 | Issue lại S07-002 đã giao | Không coi là own stock khả dụng | Current/history |
| T32 | S07-001 QI xuất như unrestricted | Chặn tới khi release đúng flow | QM/action |
| T33 | Transfer hai bước/cross-plant | Profiles, mapping và state trung gian đúng | Config/history |
| T34 | Reversal movement | Giữ gốc/đảo, identity và net quantity đúng | E-MOVE/history |
| T35 | API/WMS retry | Readback từng item, không tạo trùng | Integration refs |
| T36 | Barcode prefix/leading zeros | Full identifier và material binding đúng | Scan/readback |
| T37 | Report serial/FI joins | Không nhân quantity/value theo rows | Grain/keys |
| T38 | Archive/filter/quyền | Coverage rõ, không kết luận ngoài phạm vi | Selection/user |
| T39 | Current master khác history | Dùng đúng historical identity/attributes | Change/source docs |
| T40 | Valuation extension | Value kiểm riêng theo area/type | Material/FI bridge |

Ca mở rộng cần dữ kiện trước khi chạy. Khi thiếu EWM/MES hoặc app không hỗ trợ action của fixture, ghi BLOCKED/gap cụ thể; không dùng local IM để đánh PASS cho cả integration.

## 17. Bài tập tự đối chiếu

### 17.1. Quy ước

Các câu A–H độc lập. Ngoài dữ kiện đã nêu, không có giao dịch khác và tồn đầu 0. Event được gọi “đã post” là thành công. Giữ base UoM, không cộng KG với EA. Khi thực hành, map batch/serial controls trước.

### 17.2. Đề bài

**A — Transfer và consumption.** Nhận 100 KG batch A vào L01. Chuyển 25 KG sang L02. Issue 40 KG từ L01 cho order 1 và 10 KG từ L02 cho order 2. Tính tồn từng location/tổng, gross issue và tác động transfer tới tổng batch.

**B — Truy xuôi qua hai outputs.** Actual documents ghi batch A được dùng vào order 1 và order 2. Order 1 tạo 40 EA F1; order 2 tạo 20 EA F2. F1 giao 25, còn 15; F2 giao 5, còn 15. Tính output scope, delivered/current EA. Có thể dùng tỷ lệ input để loại một phần F1 nếu dữ liệu chỉ ở order level không?

**C — Serial receipt/transfer/return.** Nhận 8 EA với serials S1–S8. Chuyển S3/S4 sang L02, giao S1/S2/S7 cho customer. Nhận lại S1 vào QI tại L01. Tính current plant, unrestricted, QI và customer chưa return; liệt kê từng location/state.

**D — Đủ số rows nhưng sai units.** Request issue 3 EA từ L01 bằng S5,S5,S6. Có đạt yêu cầu 3 serial khác nhau không? Nếu đổi thành S3,S5,S6 trong khi S3 ở L02, list đã hợp lệ cho source L01 chưa?

**E — FEFO.** Ngày 10/09 có batch A 10 EA/SLED 30/09, B 30 EA/SLED 31/10 và C 20 EA/SLED 31/08. A/B unrestricted và đạt remaining life; C restricted/expired theo policy. Nhu cầu 15 EA. Đề xuất FEFO thế nào? Chọn C 15 có hợp lệ không?

**F — Planned và actual.** Reservation là 20 KG từ batch A. Actual GI đã post 15 KG, còn 5 KG chưa post do interface error. Report cộng reservation 20 với actual 15 thành 35 KG usage. Actual usage, pending scope và total requirement đúng là bao nhiêu?

**G — Hai paths cùng một output.** Order dùng batch A/B, tạo 50 EA F1. Query theo từng input trả F1 ở hai rows, mỗi row 50 EA. Có 100 EA output không? Cần grain/key nào để tổng affected output không nhân đôi?

**H — History và current.** Serial X đã nhận, giao customer rồi nhận return vào QI. Current report không liệt kê X trong unrestricted. Có đủ căn cứ kết luận X chưa từng giao hoặc bị mất không? Cần xem documents/states nào?

### 17.3. Đáp án

| Câu | Checkpoint |
|---|---|
| A | L01 = 100−25−40 = 35 KG; L02 = 25−10 = 15 KG; tổng 50 KG; gross issue 50 KG. Transfer chỉ đổi vị trí. |
| B | Output scope 60 EA; delivered 30, current 30. Cả F1/F2 có actual liên hệ A; không tự phân bổ tỷ lệ khi thiếu unit/run data. |
| C | Current plant 6: unrestricted 5, QI 1; customer chưa return 2. L02:S3/S4; L01 unrestricted:S5/S6/S8; L01 QI:S1. |
| D | S5 lặp nên chỉ có 2 identifiers khác nhau. List S3/S5/S6 đủ 3 IDs nhưng S3 sai source L01 trong fixture. |
| E | A 10+B 5 = 15 EA; C không được dùng. SLED sớm nhất không làm một batch không hợp lệ trở nên đủ điều kiện. |
| F | Actual 15 KG; pending 5 KG; requirement 20 KG. Reservation và actual không cộng thành 35. |
| G | F1 vẫn 50 EA. Tổng theo output receipt/batch/order scope phù hợp, không nhân theo input paths. |
| H | Không. Current QI giải thích việc không ở unrestricted; history cần GR, PGI/delivery và return/inspection references. |

Câu C có 8 serials, khác case chính 10. Không mang count 7 của TR07-SERIAL vào câu C. Identity sets cần được kiểm cùng totals.

### 17.4. Viết một hồ sơ trace

Từ TR07-BATCH, điền:

~~~text
External supplier/lot:
Internal material/batch key:
Receipts:
Current raw stock/location:
Actual production input links:
Output batches/quantities:
Current FG stock:
Deliveries/customer partners/quantities:
Planned/pending links:
Exceptions/coverage:
Cutoff/extraction timestamp:
Evidence:
~~~

Checkpoint chính:

~~~text
SUP-A07/EXT-A771 -> MAT-R07/RM-A07.
R-A:100 KG.
Current raw:30 KG tại L01.
Actual inputs:ORD-107:40 KG; ORD-207:30 KG.
Outputs:FG-107:50 EA; FG-207:30 EA.
Current FG:20 EA.
Delivered:60 EA, CUS-107:30 và CUS-207:30.
Không có planned/pending trong baseline chính.
~~~

Dùng full identifiers và tách quantity thành cột riêng trong biên bản thực tế. Các nhãn ORD-107/FG-107 không được phân tích như số lượng.

Đây là rehearsal xác định scope/evidence, không phải yêu cầu gửi thông báo. Owner nghiệp vụ quyết định hành động khi có tình huống thật.

### 17.5. Câu hỏi giải thích

1. Vì sao có batch master chưa đủ chứng minh có stock?
2. Vì sao một batch ở hai locations vẫn có thể là cùng lô?
3. Vì sao đúng batch nhưng sai serial vẫn không đạt trace?
4. Vì sao batch unrestricted không tự release quantity QI?
5. Vì sao FEFO proposal đúng chưa đủ nếu override vẫn cho batch không hợp lệ?
6. Vì sao BOM không thay actual goods issue?
7. Vì sao return không xóa outbound history?
8. Vì sao current master không thay historical document data?
9. Vì sao trace nhiều hệ thống cần logical system và coverage?
10. Vì sao inventory value đúng chưa đủ nếu identity sai?

Trả lời bằng master, posted events, current states và source relationships. Chỉ kể tên transactions chưa giải thích độ tin cậy của chuỗi.

## 18. Tiêu chí nghiệm thu và bàn giao

### 18.1. Điều kiện đạt

Một ca đủ bằng chứng khi:

1. Batch level/key, material flags và serial profile đúng scope.
2. Receipt lưu đủ internal/supplier identity theo policy.
3. Mỗi movement giữ đúng batch/serial, quantity, UoM và stock dimensions.
4. Actual production input/output nối bằng references; planned tách riêng.
5. Delivery/PGI/return có đúng batch splits, serial lists và customer roles.
6. Current stock và serial count khớp cùng cutoff/dimensions.
7. Gross history giữ original/reversal/return.
8. SLED/status/QM/override controls đạt policy.
9. Forward/backward trace có coverage/limitations rõ.
10. Report không nhân quantity/value do joins.
11. Đoạn external/archived/pending có owner và gaps rõ.
12. Actual result ghi đúng PASS/FAIL/BLOCKED/NOT RUN.

Không bắt buộc mọi material dùng cả batch và serial. Chọn theo yêu cầu identity/process; case combined kiểm quan hệ hai lớp khi cần.

### 18.2. Mẫu bàn giao

~~~text
Case/branch:
Environment/product/release:
System/client/logical systems:
Material/batch key/serial scope:
Cutoff/extraction/timezone:
Master/profile/status/shelf-life controls:

Source receipts/supplier lots:
Internal movements:
Production actual/planned links:
Output batches:
Delivery/customer links:
Returns/reversals:

Current stock by identity/location/type:
Serial count and exceptions:
Forward trace scope:
Backward trace scope:
Missing/archived/external segments:
Quantity/value bridge if in scope:
Expected vs actual:
PASS / FAIL / BLOCKED / NOT RUN:
Evidence:
Owners and remaining actions:
~~~

Kho cần identity/location/type; production cần actual input/output; quality cần status/SLED/release; sales cần delivery/customer links; FI/controlling cần valuation/cost objects khi thuộc scope. Một ảnh stock overview không thay cả hồ sơ.

### 18.3. Các phát biểu cần viết rõ

| Câu mơ hồ | Cách ghi có thể kiểm |
|---|---|
| “Lô A đã dùng hết” | Current stock tại cutoff; lượng issue/transfer/return và documents |
| “Serial đã giao” | Material/serial, delivery/PGI, time và customer role |
| “Đã về kho nên chưa giao” | Đã giao và return; current state khác gross history |
| “Batch tốt” | Status/stock type, inspection/release và SLED conditions |
| “Truy được toàn bộ” | Systems/period/levels, actual/planned/archive và exceptions |
| “FEFO đã bật” | Selection/sort và override controls đã kiểm |
| “Tồn đúng” | Quantity và identities theo batch/serial/location/type/UoM |
| “Value đúng nên trace đúng” | Value và identity được đối chiếu riêng |

## 19. Tài liệu tham khảo và cách áp dụng

Chọn đúng product/deployment/release trên trang nguồn. TR07, số lượng, controls lab, returns vào QI và cách chia orders là fixture học tập.

- [Working with Batches — SAP Help](https://help.sap.com/docs/SAP_ERP/96bf9ad642cf4b26a29595e3d573fb8c/d664bd534f22b44ce10000000a174cb4.html): batch trong movement và master/stock data.
- [Processing Batches — SAP Learning](https://learning.sap.com/courses/processes-in-sap-s-4hana-ewm/processing-batches): batch level và process context.
- [KBA 3078948 — Batch level usage of class 022 and 023](https://userapps.support.sap.com/sap/support/knowledge/en/3078948): material level/class 023 trong Public Cloud.
- [Serial Number Profile — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2bc3ee8d1c83404e8cf62418640004f2/960eb753128eb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2023.latest): procedures, stock check và equipment requirements.
- [Serial Numbers in Inventory Management — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/adbae5bcd5994f159bf2847a11397b61/e40eb753128eb44ce10000000a174cb4.html): serialization và stock consistency.
- [Serial Number History — SAP Help](https://help.sap.com/docs/sap_s4hana_cloud/32da8359c8ee4e8b8e8c5e15cacba5aa/7e0eb753128eb44ce10000000a174cb4.html?locale=en-us&source=redirect): document history và installation/removal khi có.
- [Serial Number Apps — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/1657b29dcf2a40d99113034af219402e.html): apps cho history, stock quantity và serial master.
- [Serial Number Material Document 2 — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/6a39125a261e42fc83a81fbc7a534893.html): historical material/serial references.
- [Changes to Batch Status — SAP Help](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4eb099dbc8a6435c9b36a854a7e05522/07feb753128eb44ce10000000a174cb4.html): batch status và stock type.
- [Calculating and Checking the Shelf Life Expiration Date — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/1effb753128eb44ce10000000a174cb4.html?q=batch+management): SLED và remaining-life checks.
- [Batch Determination for Deliveries — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/55feb753128eb44ce10000000a174cb4.html): determination và batch splits.
- [Batch Where-Used List — SAP Help](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/64feb753128eb44ce10000000a174cb4.html?profile=20037263): actual/planned usage và constraints.

Nguồn giải thích khả năng chức năng; không thay bằng chứng một batch/serial đã được nhận, dùng, giao hoặc trả trong tenant. Kết luận thực hành dựa trên readback, documents và coverage được ghi rõ.
