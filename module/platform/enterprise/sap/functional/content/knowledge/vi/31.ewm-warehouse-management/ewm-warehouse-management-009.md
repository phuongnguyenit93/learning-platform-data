# Kiểm chứng wave, picking, packing, bổ sung vị trí và xuất hàng khi delivery tách hoặc giao từng phần

> **Phạm vi:** **SAP_FUNCTIONAL**, chương **Quản lý kho SAP EWM**. Bài thực hành hướng dẫn kiểm chứng liên kết **đơn bán → delivery → wave → warehouse task/picking → packing/handling unit → staging/loading → goods issue → xác nhận ERP → vận tải → trả hàng**, trong trường hợp cùng một đơn được **giao hai đợt** hoặc có **lấy hàng một phần**. Bối cảnh sử dụng **TM-08 · Từ đơn mua đến khóa sổ công ty thương mại**, mã thực hành **thuong-mai**: công ty **TM01**, kho **K01**, tháng **06/2026**, giờ Việt Nam. Chỉ dùng dữ liệu của nhánh kho/vận tải và các chứng từ thương mại liên quan; các nhánh độc lập như chặn tín dụng, bán chiếc cuối, mô phỏng ngân hàng, thuế và giao dịch nội bộ **không được cộng vào số lượng của ca chính**. Các transaction/app EWM, quy tắc tạo delivery và phương thức tích hợp ERP phụ thuộc phiên bản S/4HANA embedded/decentralized EWM và thiết kế của dự án.

## 1. Kết quả học tập và hồ sơ đầu ra

Sau bài, người học có thể:

1. Giải thích khác nhau giữa **wave**, **warehouse task (WT)**, **warehouse order (WO)**, **picking confirmation**, **packing**, **handling unit (HU)**, **staging/loading** và **post goods issue (PGI)**.
2. Thiết kế ca kiểm thử khi **SO-08 có 75 chiếc** nhưng giao theo **DL-81 (50)** và **DL-82 (25)**, khác ngày, từ hai vị trí/HU khác nhau.
3. Kiểm tra wave grouping/release, tạo và xác nhận WT đúng số lượng/stock attributes, không nhầm “wave released” với “hàng đã xuất”.
4. Đối chiếu vị trí **A01/A02**, **HU-81/HU-82**, lô **L8** và HU hàng trả **HU-RT08** bằng các phép cân đối quantity.
5. Xác định khi nào cần **replenishment** vị trí picking, và vì sao **chuyển hàng nội kho không làm tăng tổng tồn hay tạo GI**.
6. Xử lý **short pick 23/25**, khách giảm số giao **25→20 sau khi đã pick**, xác nhận scan lặp và return request lặp mà không tạo double movement.
7. Tách **ngày giờ xuất thực 11/06/2026** của DL-82 khỏi **ERP nhận phiếu xuất 12/06/2026**, tính độ trễ **23 giờ** nhưng không gán ngày xuất sai để làm báo cáo kịp thời.
8. Kiểm tra đóng gói, trọng lượng, xe giới hạn **50 kg**, chứng từ FO-81/FO-82, thời điểm giao và đối chiếu với SD/FI.
9. Thiết kế bảng **SIT/UAT, expected result, evidence, defect, reconciliation** và điều kiện đóng một delivery giao từng phần.

**Đầu ra:** một bộ kịch bản test từ SO-08 đến **hai delivery**, lịch sử wave/WT/HU, xác nhận GI đúng một lần, remaining stock **30 chiếc** sau trả hàng, thời điểm ERP/TM khớp và bảng đối chiếu các biến thể độc lập.

## 2. Đối tượng SAP EWM cần phân biệt

| Đối tượng | Chức năng | Không được đồng nhất với |
| --- | --- | --- |
| **Sales order (SO)** | Nhu cầu khách hàng, quantity/giá và điều kiện giao | Picking WT hoặc chứng từ GI |
| **ERP outbound delivery / EWM outbound delivery order** | Yêu cầu xử lý giao hàng, item, quantity, due date, status | Hàng đã được pick/PGI |
| **Wave** | Nhóm công việc outbound để lập kế hoạch/release theo cut-off, tuyến, khu vực, priority và tài nguyên | Một delivery duy nhất hoặc một lần xuất kho |
| **Warehouse task (WT)** | Công việc di chuyển/lấy hàng từ source bin/stock/HU tới destination | Tự động ghi FI/CO hoặc PGI |
| **Warehouse order (WO)** | Nhóm WT giao cho người/nguồn lực thực hiện | Sales order/production order |
| **Picking confirmation** | Xác nhận lượng thực sự lấy và trạng thái WT, có thể partial/exception | Một chứng từ giao hàng đã hoàn tất |
| **Packing/HU** | Gom hàng và quản lý đóng gói/nhãn/định danh, HU đầu vào và HU outbound có thể khác nhau | Shipping quantity mặc định đã GI |
| **Staging/loading** | Đưa hàng tới khu/cửa xuất và gắn tuyến/xe theo quy trình | Bảo đảm ERP đã ghi nhận PGI |
| **PGI / goods issue** | Điểm ghi giảm inventory và kích hoạt nghiệp vụ kế toán phù hợp | Thời điểm tạo wave hoặc scan pick |
| **Replenishment WT** | Chuyển hàng từ reserve vào pick face theo rule | Hàng mua/GR mới hoặc hàng giao cho khách |
| **Return receipt** | Nhận lại từ khách, kiểm tra quality và cập nhật stock | Đảo picking chưa GI hoặc nhận hàng mua |

**Status theo tầng phải tách riêng:** delivery created, wave assigned/released, WT open/confirmed, picking partial/completed, packed, staged, loaded, GI posted, ERP received/replicated, billing, return posted. Tên kỹ thuật của status có thể khác theo thiết kế; chỉ chốt Pass khi đối tượng đích và chứng từ nguồn khớp.

## 3. Bộ dữ liệu TM-08: khóa scope và dòng chứng từ

### 3.1. Scope thực hành

| Thuộc tính | Giá trị từ tình huống | Điều kiện đối chiếu |
| --- | --- | --- |
| Company/warehouse | **TM01 / K01** | Không trộn công ty/kho khác |
| Mặt hàng | **HH-08**, UoM **chiếc** | Không cộng một đơn vị chưa quy đổi |
| Batch | **L8** | Hai lần nhập và trả đều liên quan L8 |
| Tồn đầu kỳ | **0 chiếc** | Không có receipts/issues khác trong ca chính |
| Supplier/PO | **NCC-08 / PO-08** | Đặt **100 chiếc**, giá mua ban đầu **100.000 đồng/chiếc** |
| GR thứ nhất | **GR-81**, 04/06 | **60 chiếc** vào **HU-81 / A01** |
| GR thứ hai | **GR-82**, 07/06 | **40 chiếc** vào **HU-82 / A02** |
| SO bán | **SO-08**, 09/06 | **75 chiếc**, giá bán **160.000 đồng/chiếc** |
| Delivery đợt 1 | **DL-81**, 10/06 | **50 chiếc** từ **A01** |
| Delivery đợt 2 | **DL-82**, 11/06 | **25 chiếc** từ **A02** |
| Tác vụ scan lặp | Cùng picking của DL-82 | **Không trừ thêm 25 chiếc** |
| Khách trả | **RT-08**, 12/06 | **5 chiếc** từ **DL-82** trở lại lô L8, **HU-RT08 tại A02** |
| Sau nhận trả | A01 **10**, HU-82/A02 **15**, HU-RT08/A02 **5** | Tổng **30 chiếc** |
| Trọng lượng | **1 kg/chiếc** | Chỉ là trọng lượng hàng, bao bì chưa có dữ kiện |
| Xe | Tải tối đa **50 kg** | Không gộp 75 kg lên một xe |
| Phân luồng vận tải | **FO-81** chở DL-81; **FO-82** chở DL-82 | Mỗi chuyến phải nối đúng delivery |

Các mốc trên tạo ra **hai delivery vật lý**, không phải một delivery 75 chiếc được mặc nhiên xuất cùng lúc. Đợt GR-82 trong ca chính diễn ra **07/06**, dù hồ sơ PR dự kiến đợt hai **06/06**; không thay dữ liệu nhận thực tế cho đẹp KPI.

### 3.2. Dòng chứng từ và kết quả cần nối

```mermaid
flowchart TD
    PO["PO-08 100 chiếc"] --> GR1["GR-81 60 • HU-81 • A01 • batch L8"]
    PO --> GR2["GR-82 40 • HU-82 • A02 • batch L8"]
    SO["SO-08 75 chiếc"] --> D1["DL-81 • 50 • 10/06"]
    SO --> D2["DL-82 • 25 • 11/06"]
    GR1 --> P1["Pick/pack DL-81 • 50 từ A01"]
    GR2 --> P2["Pick/pack DL-82 • 25 từ A02"]
    D1 --> P1
    D2 --> P2
    P1 --> GI1["PGI DL-81 • FO-81"]
    P2 --> GI2["PGI DL-82 • FO-82"]
    GI1 --> ERP["ERP/SD document flow và FI/CO"]
    GI2 --> ERP
    GI2 --> RT["RT-08 • +5 • HU-RT08 • A02"]
    RT --> CM["CM-08 • giảm AR 800.000 đồng"]
```

Một **wave có thể chứa một hoặc nhiều delivery items** tùy template, cut-off, dates và workload. Trong TM-08, hai đợt giao khác ngày là lý do thường tách wave vận hành; **không tự đặt một wave ID cố định hoặc khẳng định SAP mặc định luôn tạo đúng hai wave**. Khi chạy QA, lưu wave IDs do hệ thống sinh, danh sách delivery/items thuộc wave và rule grouping được phê duyệt.

## 4. Cân đối tồn trước khi thao tác wave

### 4.1. Các mốc có thể đo độc lập

| Mốc giao dịch | A01 / HU-81 | A02 / HU-82 | A02 / HU-RT08 | Tổng tồn vật lý ở K01 |
| --- | ---: | ---: | ---: | ---: |
| Đầu kỳ | 0 | 0 | 0 | **0** |
| Sau GR-81 (04/06) | **60** | 0 | 0 | **60** |
| Sau GR-82 (07/06) | 60 | **40** | 0 | **100** |
| Sau GI DL-81 50 | **10** | 40 | 0 | **50** |
| Sau GI DL-82 25 | 10 | **15** | 0 | **25** |
| Sau RT-08 nhập lại 5 | **10** | **15** | **5** | **30** |

```text
Tồn nhận = 60 + 40 = 100 chiếc
Tổng giao theo hai delivery = 50 + 25 = 75 chiếc
Tồn trước trả hàng = 100 − 75 = 25 chiếc
Hàng khách trả RT-08 = +5 chiếc
Tồn sau trả = 100 − 75 + 5 = 30 chiếc

Theo vị trí/handling unit:
  A01/HU-81: 60 − 50 = 10
  A02/HU-82: 40 − 25 = 15
  A02/HU-RT08: 5
  Tổng: 10 + 15 + 5 = 30 chiếc
```

**Chốt scope khi so:** “stock còn trong bin”, “stock trên staging/pick HU”, “stock đã PGI” và “stock khách đã nhận” khác nhau theo thời điểm. Bảng trên là **tồn sau khi các goods issue đã post** và sau khi RT-08 đã nhập lại; tại lúc mới **pick nhưng chưa GI**, tổng tồn thuộc kho có thể vẫn bao gồm hàng ở staging và phải dùng báo cáo trạng thái phù hợp.

### 4.2. Tại sao 75 chiếc giao nhưng 70 chiếc bán thuần?

- **75 chiếc** là số **đã giao** theo DL-81/DL-82 trước hàng trả.
- **5 chiếc RT-08** được khách trả hợp lệ, nên số giữ lại ròng bởi khách trong ca là **70 chiếc**.
- **30 chiếc** cuối kỳ nằm tại kho K01, gồm **25 chưa giao + 5 trả lại**.
- Hàng trả được nêu là **đủ điều kiện bán** trong bối cảnh, nhưng vẫn cần **chứng từ return receipt** và quality check theo quy trình, không gán tự động “sẵn bán” chỉ từ mã RT-08.

Không lập một delivery thứ ba cho 5 hàng trả hoặc ghi **SO-08 = 70 chiếc đặt hàng** sau return. Đơn gốc **75** và document flow **50 + 25 − 5 return** phải được giữ để truy vết.

## 5. Cấu hình EWM phải kiểm chứng trước khi chạy

### 5.1. Danh mục cấu hình liên quan

| Cấu hình hoặc master | Kiểm tra gì trong QA | Hệ quả nếu sai |
| --- | --- | --- |
| **Warehouse number / ERP–EWM mapping** | TM01, warehouse K01, storage location, integration route | ERP/EWM cùng vật tư nhưng khác scope |
| **Storage types / bins** | A01, A02 là vị trí hợp lệ, HU storage type, loại putaway/picking | Pick nhầm bin, HU hoặc stock type |
| **Product master / batch L8** | UoM chiếc, batch, stock usage, SLED/QM nếu có | Quantity sai hoặc hàng không đạt bị pick |
| **Outbound delivery process** | SO–delivery item, confirmed/requested qty, warehouse-relevant statuses | Không tạo được WT hoặc GI sai delivery |
| **Wave template/rules** | Cut-off, date/time, route, pick area, priority, capacity/resource | Trộn DL-81/DL-82 sai ngày hoặc không release đúng |
| **Warehouse process type (WPT)** | Picking, packing/staging, replenishment, source/destination behavior | WT chuyển hàng nhưng chọn nhầm loại nghiệp vụ |
| **Stock removal/search strategy** | Bin/HU selection, stock type, batch L8, FEFO/FIFO nếu áp dụng | Lấy hàng không phù hợp quality/batch |
| **WO creation & resource assignment** | Grouping WT, queue/resource/user, activity area | Một lần scan xác nhận không đúng task |
| **Packing / HU type** | Packaging material, packing work center, labels, HU hierarchy, gross/net weight | Không truy được hàng đã đóng, sai tải trọng |
| **Staging area/door/TU** | Door, loading, transportation unit/freight order mapping | Hàng đã pick nhưng chưa vào xe đúng chuyến |
| **PGI integration** | EWM goods issue posting, outbound delivery status, ERP replication/queue | EWM báo GI nhưng ERP chưa nhận hoặc bị nhân đôi |
| **Replenishment control** | Fixed-bin/pick-face, min/max, reserve source, WT rules, triggers | Pick face thiếu hàng dù tổng kho còn |
| **Exception codes/partial picking** | Short pick, difference, WT cancellation, quantity change | 23/25 bị coi như pick đủ 25 |
| **Returns/putaway** | RT-08 return, new HU, batch, inspection/availability | Return bị cộng hai lần hoặc nhầm HU-82 |

**Không tự sửa production customizing.** Trước lab, chụp giá trị setup và cấu hình đã phê duyệt; các thông số **min/max replenishment, wave cut-off, packing tare weight, route capacity khác** không được bịa thành mặc định SAP.

### 5.2. Công cụ và màn hình tham khảo

Tùy môi trường, nhóm nghiệp vụ có thể dùng **/SCWM/MON** để theo dõi warehouse objects, giao diện xử lý outbound delivery, wave management, WT/WO monitoring, RF picking/packing, HU monitor, ứng dụng Fiori Warehouse Management và các monitor ERP delivery/PGI tương ứng. Mã transaction/menu khả dụng khác nhau theo **embedded/decentralized EWM** và release. Quan trọng nhất là ghi **object ID, status, quantity, bin, batch, HU và timestamp**, không coi tên một transaction là tiêu chí Pass.

## 6. Kiểm chứng wave: grouping, release và lượng công việc

### 6.1. Chuyển yêu cầu giao thành workload

Từ **SO-08 75 chiếc**, hệ SD/ERP có hai outbound deliveries:

- **DL-81: 50 chiếc** giao ngày **10/06**, nguồn **HU-81/A01**.
- **DL-82: 25 chiếc** giao ngày **11/06**, nguồn **HU-82/A02**.

**Wave planning** có thể phân nhóm từng delivery theo ngày/route/cut-off; ví dụ tạo **một wave cho mỗi ngày** trong một môi trường QA phù hợp. Đây là **cách thiết kế kiểm thử**, không phải mã wave có sẵn từ bối cảnh hoặc quy tắc SAP luôn tự chia như vậy.

| Checkpoint | DL-81 | DL-82 |
| --- | --- | --- |
| Delivery nhu cầu | 50 chiếc | 25 chiếc |
| Shipping/dispatch date ca chính | **10/06** | **11/06** |
| Batch nguồn | L8 | L8 |
| HU/bin được dùng | HU-81 / A01 | HU-82 / A02 |
| Lượng WT cần tạo/phân công | Tổng expected pick **50** | Tổng expected pick **25** |
| Trạng thái sau wave release | Warehouse picking work được lập theo cấu hình | Warehouse picking work được lập theo cấu hình |
| Trạng thái không được suy ra | **Chưa mặc định PGI** | **Chưa mặc định PGI** |

### 6.2. Các bước thực thi wave

1. Xác nhận outbound delivery order/item EWM tương ứng **DL-81/DL-82** có đủ thông tin **material HH-08, batch L8, UoM chiếc và requested qty**.
2. Kiểm tra **giờ cut-off, planned shipping date, route, activity area và resource**; không chọn DL-82 vào wave xuất thực ngày 10/06 khi chưa có phê duyệt dời lịch.
3. Thực hiện **wave assignment/release** trên client QA với cấu hình đã duyệt.
4. Ghi **wave ID, member delivery items, quantities**, tình trạng release, timestamp, và danh sách **WT/WO** được tạo (có thể hơn một WT/WO).
5. So **tổng WT picking demand** với 50/25 trên cùng item; phân biệt **WT replenishment** với **WT picking** để tránh đếm gấp đôi.
6. Khi có lỗi/partial picking, giữ đúng **open quantity**; chỉ hoàn tất wave không có nghĩa delivery đã ship đủ.

### 6.3. Wave release không được tạo double tasks

Nếu wave được release lại, app/user thao tác lại hoặc job retry, cần kiểm tra **WT active/completed/cancelled** theo cùng delivery item. Không đếm một task cancel và task re-created như **hai lần đã pick**. Nếu hệ cho phép bổ sung WT cho lượng còn thiếu, reference phải nối tới **open quantity**, không tạo thêm đủ 25 khi 23 đã confirmed.

## 7. Picking theo source HU/bin và xác nhận RF

### 7.1. Ca chính DL-81

**Precondition:** sau GR-81 và GR-82, A01/HU-81 có **60 chiếc HH-08 lô L8**. DL-81 cần **50 chiếc**.

**Expected:** WT xác nhận lấy **50 chiếc** từ đúng **A01/HU-81**, cùng L8 và DL-81 item, đưa vào pick HU/staging theo thiết kế; **HU-81 còn 10 chiếc**, không làm giảm HU-82/A02. Sau GI được xác nhận, stock vật lý còn 10 tại A01 và 40 tại A02.

### 7.2. Ca chính DL-82

**Precondition:** A02/HU-82 có **40 chiếc**. DL-82 cần **25 chiếc**.

**Expected:** các WT picking của DL-82 confirmed **tổng 25 chiếc một lần** từ đúng A02/HU-82, không pick HU-81/A01 nhầm. Sau GI, **HU-82 còn 15 chiếc**, và tổng K01 trước return **10 + 15 =25 chiếc**.

### 7.3. Mẫu proof cho một picking WT

```text
Process: SO-08 → DL-82 / EWM outbound delivery item
Requested quantity: 25 chiếc HH-08 / batch L8
Expected source: K01 / bin A02 / HU-82
Expected picked quantity: 25 chiếc
Task(s): <WT numbers generated by SAP>
Warehouse order/resource: <WO/user generated by SAP>
Confirmation timestamps: <actual>
HU destination / staging: <actual object>
Remaining HU-82 after pick/GI: 15 chiếc
Status: Pick completed only after confirmed quantity =25
PGI: separate, after outbound checks
```

**Không chỉ xem “RF success” hoặc tiếng bíp của máy quét.** Kiểm chứng actual picked quantity từ **WT confirmation**, stock movement, HU content và document reference. Picking có thể gồm nhiều WT hợp lệ; nếu một item được split thành nhiều WT, tổng **confirmed net qty** phải là 50 hoặc 25 tùy delivery.

## 8. Packing: HU nguồn, HU outbound và cân đối tải

### 8.1. HU đầu vào không mặc định là HU xuất

**HU-81 và HU-82** được nhắc trong TM-08 là HU dùng để nhận/giữ stock ở A01/A02. Khi pick 50/25, hệ EWM có thể **giữ nguyên HU**, **tách HU**, **repack** hoặc tạo **HU outbound mới**, tùy thiết kế. Không tự gán mã outbound **HU-81/HU-82** nếu thực tế đã repack; phải ghi **packed HU ID mới và quan hệ với source HU**.

**Packing acceptance criteria:**

- Nội dung outbound HU của **DL-81** tổng **50 chiếc HH-08/L8**.
- Nội dung outbound HU của **DL-82** tổng **25 chiếc HH-08/L8**.
- Không đóng gói **5 chiếc RT-08** vào HU xuất cũ như thể chưa từng giao; return tạo **HU-RT08 riêng** sau đó.
- HU status, packaging material, gross/net weight, label, delivery item, staging/door/transport reference phải khớp.
- Không được coi packed là GI; **PGI** là checkpoint riêng và phải bảo vệ khỏi double posting.

### 8.2. Trọng lượng kiểm tra theo dữ kiện

```text
1 chiếc HH-08 = 1 kg (trọng lượng hàng theo bối cảnh)

DL-81: 50 chiếc × 1 kg = 50 kg hàng
DL-82: 25 chiếc × 1 kg = 25 kg hàng

Tổng hai lần giao = 75 kg hàng
Xe tối đa = 50 kg
=> Không thể ghép cả 75 kg hàng lên 1 xe 50 kg.
```

**Giới hạn thực tế:** bối cảnh chỉ cho **trọng lượng mỗi chiếc** và **tải tối đa**; không có tare weight/pallet gross weight. Với FO-81, **50 kg hàng đã dùng hết tải danh nghĩa**; nếu xe được giới hạn theo **gross vehicle payload**, phải kiểm tra bao bì/HU và có thể phải điều chỉnh kế hoạch. **Không khẳng định FO-81 chắc chắn hợp lệ theo gross weight** khi thiếu dữ kiện tare. Trong bài tính của tình huống, các con số tải được xem theo trọng lượng hàng đã nêu.

### 8.3. Vì sao packing không được tạo thêm hàng?

Packing/repacking thay đổi **cấu trúc HU/địa điểm**, không thay đổi bản chất đã nhận **100 chiếc** hay số giao **75 chiếc**. Một test âm cần bắt thao tác **scan lại carton/HU label** không được làm packed qty thành **50+50** hoặc **25+25** nếu sự kiện cùng reference đã confirmed.

## 9. Bổ sung vị trí picking: điều kiện và kiểm soát lượng

**Replenishment** là chuyển stock từ **reserve/bulk bin** sang **forward picking face**, để WT picking có thể lấy đủ quantity. Nó khác hoàn toàn với **goods receipt từ supplier** và **return receipt từ customer**. Replenishment có thể là planned, automatic, order-related hoặc manual theo cấu hình; trigger min/max, split/rounding, storage type, HU và batch đều phải ghi từ **design thực tế**.

### 9.1. Trong ca chính có bắt buộc replenishment không?

TM-08 nêu rõ **DL-81 lấy 50 chiếc tại A01 từ HU-81 (60 chiếc)** và **DL-82 lấy 25 chiếc tại A02 từ HU-82 (40 chiếc)**. Tại baseline đã cung cấp, **hai vị trí đều đủ lượng**, nếu stock đúng loại và có thể pick.

Vì vậy **không được tự kết luận** EWM phải bổ sung A01 hay A02 trước wave; cũng không được bịa thêm reserve bin/hàng tồn không được nêu. Bài kiểm thử cần hỏi:

1. A01/A02 là **pick face** hay source bin thuộc storage type nào?
2. 60/40 chiếc có đang **available stock** không, có WT đang giữ hoặc QM block nào không?
3. Chiến lược **replenishment threshold**, max qty và rounding là gì?
4. Có **reserve stock thực tế** cùng batch L8 và quyền xuất không?
5. Nếu replenishment được tạo theo policy, nó có được **confirmed trước WT picking** và có reference đúng không?

Nếu tổng A02 có 40 chiếc khả dụng, picking 25 từ A02 **không cần một receipt mới**. Hãy đối chiếu actual WTs thay vì bấm “replenish” theo thói quen.

### 9.2. Nhánh kiểm thử bổ sung vị trí riêng

Có thể dùng **bản sao QA độc lập** với một forward pick face chỉ có **23 chiếc pickable cho delivery yêu cầu 25** và reserve có **ít nhất 2 chiếc thực sự còn khả dụng**, *nếu* hệ thử cung cấp bộ dữ liệu này. Đây là **giả định kiểm thử bổ sung**, không phải vị trí/thực trạng A02 trong ca chính.

| Bước | Kiểm chứng |
| --- | --- |
| Xác định thiếu | Pick face eligible **23**, demand **25**, gap **2** |
| Xác minh reserve | Có **ít nhất 2** cùng material HH-08/batch L8, đúng stock type và không bị reservation khác |
| Tạo replenishment WT | Movement nội kho **2 chiếc** từ reserve sang pick face nếu rule cho phép |
| Confirm replenishment | Pick face từ 23 → 25, reserve giảm 2; **tổng warehouse không đổi** |
| Pick 25 | Sau replenishment hợp lệ, confirm delivery pick25; chỉ PGI mới ghi giảm stock outbound |
| Test negative | Nếu không có reserve hợp lệ hoặc có QM block, **không** tạo phantom stock / âm kho |

```text
Minh họa riêng, không cộng vào số liệu TM-08:
  Pick face before = 23
  Reserve moved = 2
  Pick face after replenishment = 25

  Total warehouse stock before WT replenishment
  = Total warehouse stock after WT replenishment

  Outbound pick = 25 (sau khi replenishment confirmed)
  PGI = hoạt động riêng, không tự do replenishment làm GI
```

Nhánh này **không thay thế kết quả** A01=10, HU-82=15, HU-RT08=5 của ca chính và không làm thay đổi chứng từ PO-08/GR-81/GR-82.

### 9.3. Một replenishment WT open không đồng nghĩa có thể pick

Nếu replenishment WT **đang mở/chưa confirm**, số lượng chỉ đang được lên kế hoạch chuyển, **không nhất thiết đã pickable**. Trên QA phải đọc **source/reserve quantity, destination bin, WT status, queue/resource và stock availability** trước khi cho phép pick tiếp. Nếu không thể bổ sung đủ, xử lý theo nhánh **short pick** hoặc thay đổi cam kết giao, không tự ghi hàng ảo.

## 10. Xuất hàng hai delivery: trạng thái, GI và giao ERP

### 10.1. Các checkpoint bắt buộc

| Mốc | DL-81 | DL-82 | Không được suy từ mốc này |
| --- | --- | --- | --- |
| Delivery created | 50 chiếc | 25 chiếc | Hàng đã pick |
| Wave released | Công việc 50 được giao theo config | Công việc 25 được giao theo config | Hàng đã ra khỏi kho |
| WT picking confirmed | 50 chiếc nguồn A01/HU-81 | 25 chiếc nguồn A02/HU-82 | FI COGS đã chắc chắn post |
| Packing/staging | HU và cửa xuất theo delivery | HU và cửa xuất theo delivery | Xe đã đi/khách đã nhận |
| Loading/transport | FO-81 | FO-82 | ERP đã nhận đủ posting |
| **PGI** | **50 chiếc** | **25 chiếc** | Hóa đơn đã phát hành |
| ERP integration | Tìm material/delivery document reference | Phiếu xuất DL-82 về ERP **12/06** | Ngày ERP nhận là ngày xuất thực |
| Billing | Một AR-08 **12 triệu** sau hai lần giao | Cùng một AR-08 theo ca | Mỗi delivery bắt buộc một invoice |

Theo TM-08, hai đợt giao có một **hóa đơn AR-08 cho cả hai lần giao**, được lập ngày **12/06 lúc 08:00**. Vì vậy không tạo **hai billing documents 8 triệu/4 triệu** chỉ vì có hai delivery nếu specification đã định một hóa đơn gộp; giá trị tổng vẫn **75 × 160.000 = 12.000.000 đồng**.

### 10.2. Quy tắc không double GI

- Nếu máy quét lặp một picking confirmation, kiểm tra **WT đã confirmed, quantity đã trừ, HU content và EWM status**; không tạo GI khác cho cùng delivery item.
- Nếu outbound GI message tới ERP **mất acknowledgment**, xác minh trước **ERP material document/PGI status** bằng business reference, rồi mới quyết định retry.
- Nếu EWM đã giảm stock, ERP chưa thấy, **không tạo thêm một outbound delivery/PGI thủ công** để che độ trễ tích hợp.
- Khi gặp delivery split/cancel/reversal, giữ quan hệ **original delivery, subsequent document và reversal link**; không cộng cả chứng từ gốc và reversal như hai lần giao.

### 10.3. Thời điểm giao DL-82 và độ trễ xác nhận

Bối cảnh nêu **phiếu xuất của kho thuê ngoài** về ERP **ngày 12/06 trước RT-08**, còn **ngày xuất thực của DL-82 là 11/06/2026**. Các mốc cụ thể:

| Chuyến/delivery | Xuất kho thực | ERP nhận phiếu xuất | Độ trễ ghi nhận |
| --- | --- | --- | --- |
| **FO-81 / DL-81** | **10/06 08:00** | **10/06 08:05** | **5 phút** |
| **FO-82 / DL-82** | **11/06 08:30** | **12/06 07:30** | **23 giờ** |

```text
Độ trễ ERP nhận DL-82
= (12/06/2026 07:30) − (11/06/2026 08:30)
= 23 giờ

Chậm ERP ingest != chậm giao hàng cho khách.
Ngày xuất thực DL-82 = 11/06/2026
Ngày ERP nhận thông tin = 12/06/2026
```

**Lưu ý hệ SAP thật:** technical timestamp có thể khác posting date/document date và hệ thống có kiểm soát backposting/cut-off. Với ca TM-08 phải **dùng ngày xuất thực 11/06 và khóa DL-82 để khớp FO-82**, đồng thời giữ **ERP receipt timestamp 12/06 07:30** cho KPI integration delay; không sửa/xóa timestamps. Nếu posting period đã đóng hoặc hệ không cho backdate, cần finance/business approval theo quy trình, không tự vượt quyền.

## 11. Delivery tách và giao từng phần: ba trường hợp khác nhau

### 11.1. Hai delivery khác nhau từ cùng một SO

**SO-08 75** được thực thi bằng **DL-81 50** và **DL-82 25**. Đây là **delivery split về chứng từ và ngày giao**, nhưng tổng requested/fulfilled không thay đổi:

```text
SO-08 ordered = 75 chiếc
DL-81 confirmed GI = 50 chiếc
DL-82 confirmed GI = 25 chiếc

Total GI = 50 + 25 = 75 chiếc
Remaining SO open-to-deliver = 75 − 75 = 0 chiếc
```

Không đánh dấu một delivery là 75 trong khi thực tế 50/25; phải giữ hai document references để đối chiếu vận tải và thời điểm.

### 11.2. Short pick: chỉ lấy được 23 trên yêu cầu 25

Nhánh thử kho **độc lập**, reset baseline trước khi chạy:

- **Requested pick quantity DL-82 =25 chiếc.**
- **Actual confirmed pick =23 chiếc.**
- **Open picking quantity =2 chiếc.**

```text
Required pick = 25
Confirmed = 23
Still open = 25 − 23 = 2 chiếc
```

**Expected:** WT/status phản ánh **23 confirmed + 2 open**, không tự gán DL-82 hoàn tất 25; không tự post GI 25 khi chỉ có 23 physical picked. Nếu policy cho **partial GI 23** và follow-on processing 2, phải có **delivery quantity/document updates có approval** và không đánh mất residual. Nếu policy yêu cầu full picking trước GI, giữ DL-82 trong trạng thái **partial/blocked** đến khi lấy đủ hai chiếc. Dữ kiện không xác định SAP tenant cho phép cách nào, nên expected **không có phantom 2 chiếc** và status phản ánh đúng thực tế.

**Phân biệt với replenishment:** short pick23/25 trong bài **không nói chắc do thiếu reserve/pick face**. Kiểm tra stock bin/HU/quality và task exception trước khi quy nguyên nhân “chưa replenishment”.

### 11.3. Đã pick 25 nhưng khách giảm đơn còn 20 trước GI

Nhánh thử riêng, phục hồi baseline **trước GI**:

1. WT đã xác nhận **pick25 chiếc** cho delivery.
2. Khách thay đổi số cần xuất còn **20 chiếc** và thay đổi được phê duyệt.
3. Phải **trả 5 chiếc về A02** hoặc xử lý bằng WT/reversal phù hợp để giải phóng stock khỏi pick HU/staging.
4. Cập nhật delivery/pick/pack status cho **20 chiếc thực xuất**, không ghi GI25 rồi coi 5 như customer return khi hàng chưa rời kho.

```text
Picked before change = 25
Approved shipping quantity = 20
Quantity to return from pick/staging to A02 = 25 − 20 = 5
Goods issue target after approved change = 20
```

**Không cộng nhánh này vào ca chính**: dữ kiện gốc DL-82 vẫn giao **25** và có return **5 sau khi giao**. Trong nhánh giảm xuống 20 **trước GI**, 5 chiếc trả từ staging về A02 là **internal movement**, không phải **RT-08 return receipt** và không tự tạo **CM-08**.

## 12. Máy quét lặp 25 chiếc: idempotency và chứng từ thực

### 12.1. Tình huống nguồn

Bối cảnh nêu **khi xác nhận DL-82, máy quét gửi lại cùng tác vụ lấy 25 chiếc**. Đây là một **retry của cùng action**, không phải một đợt khách mua thêm.

```text
DL-82 requested = 25 chiếc
First picking confirmation = 25 chiếc
Repeat of same picking task = 25 chiếc (duplicate event)

Correct net picking effect = 25 chiếc, không phải 50 chiếc
Correct HU-82 remainder = 40 − 25 = 15 chiếc
```

### 12.2. Các khóa cần kiểm tra

- **WT ID + confirmation/event reference**, WO/task item, resource/user.
- **Outbound delivery item**, material **HH-08**, batch **L8**, HU-82 và bin A02.
- Timestamp nguồn và lần retry, message ID/correlation ID nếu qua RF/middleware.
- WT status đã **confirmed** hay có một WT mới được tạo hợp lệ cho **open quantity**.
- EWM inventory changes, staging HU contents, GI documents và ERP replication references.

Một cùng thiết bị scan hai lần trên **hai WT hợp lệ khác nhau** có thể là hai công việc thực; không chặn tất cả thao tác cùng user. Tiêu chí chống lặp là **cùng nghiệp vụ nguồn / cùng reference đã hoàn thành**, không chỉ cùng số lượng 25.

### 12.3. Hành vi kỳ vọng khi retry

- Hệ thống nhận biết duplicate hoặc giữ trạng thái confirmed cũ; **không ghi thêm stock removal**.
- Không có double wave/WOs/WT confirmations làm tăng net pick.
- Không phát sinh thêm một PGI khi ERP reply chậm.
- Khi audit, giữ cả lịch sử **retry attempt** và **một kết quả nghiệp vụ có hiệu lực**.
- Nếu có duplicate đã phát sinh trong QA, ghi defect có WT/material/GI reference và khắc phục theo quy trình reversal/stock reconciliation có quyền, **không sửa trực tiếp table/stock quantities**.

## 13. Trả hàng RT-08: HU mới, chứng từ riêng và chống nhận trùng

### 13.1. Đầu vào và thứ tự nghiệp vụ

Ngày **12/06**, sau khi đã giao 75 chiếc và phát hành **AR-08 lúc 08:00**, khách trả **5 chiếc HH-08/L8 từ DL-82** qua **RT-08**, tiếp nhận lúc **10:00** vào **HU-RT08 tại A02**. Hàng trả được nêu là **đủ điều kiện bán** trong bối cảnh chính.

**Điều kiện trước ghi giảm công nợ:** cần có chứng từ nhận trả hàng theo quy trình; không phát hành giảm phải thu trước khi nhận hàng nếu bài yêu cầu như vậy. **CM-08** giảm **5 × 160.000 =800.000 đồng**.

### 13.2. Quantity bridge tại kho

```text
Trước RT-08 (sau hai GI):
  HU-81/A01 = 10
  HU-82/A02 = 15
  Tổng = 25 chiếc

RT-08 nhận lại = +5 chiếc HH-08/L8
  New HU-RT08/A02 = 5

Sau return:
  A01 10 + A02 HU-82 15 + A02 HU-RT08 5 = 30 chiếc
```

**Giữ riêng HU-RT08** dù cùng bin A02 và batch L8: nó là nguồn hàng trả, phục vụ truy vết quality, credit memo, kiểm kê và tránh nhầm với **15 chiếc còn lại của HU-82**. Có thể chuyển về HU khác ở bước putaway sau, nhưng phải có chứng từ/HU history nếu diễn ra.

### 13.3. Gửi lại RT-08

Bối cảnh yêu cầu **gửi lại RT-08 giữ nguyên mã không tạo kiện hoặc phiếu giảm thứ hai**. Kỳ vọng:

- Có **một nghiệp vụ return receipt hợp lệ 5 chiếc**.
- Có **một HU-RT08** cho lần nhận đó, không tự nhân đôi thành 10.
- Có **một CM-08 giảm 800.000**, không nhân đôi thành 1.600.000.
- Stock cuối không tăng thành **35 chiếc**.
- Tìm được duplicate attempt trong logs/trace với **mã nghiệp vụ RT-08**, nhưng business effect duy nhất.

Đây là **return sau GI**, hoàn toàn khác **đặt lại 5 chiếc từ picking/staging trước GI** trong nhánh giảm giao còn 20.

## 14. Nhánh HU-82 tách hàng đạt và hàng chờ kiểm

Tình huống yêu cầu **reset baseline trước mỗi thử**, rồi tách **HU-82 40 chiếc** thành:

- **35 chiếc đạt**.
- **5 chiếc chờ QM**.
- Tổng vật lý **40 chiếc không đổi**.

### 14.1. Cân đối ngay sau khi tách

```text
HU-82 physical total before split = 40
Good/usable = 35
Pending inspection = 5
Physical total after split = 35 + 5 = 40
```

Nếu đang chuẩn bị DL-82 pick **25 chiếc**, chỉ **35** trong HU-82 được coi là đạt/usable theo tình huống, nên vẫn đủ pick25 nếu rule chọn đúng stock. Không được pick **5 chờ kiểm** chỉ để giải quyết thiếu hàng khi những chiếc đạt chưa được hệ thống chọn đúng.

### 14.2. Điều phải chứng minh trong SAP

| Kiểm tra | Expected |
| --- | --- |
| Tách HU/stock attributes | 35 đạt và 5 pending; trace HU/task/stock type/batch rõ |
| Tồn vật lý tổng | Vẫn **40**, không phát sinh GR/GI |
| Wave/picking eligibility | Chỉ stock được phép theo QM/stock type mới là candidate |
| Source bin/HU | Giữ reference từ **HU-82/A02**, không nhầm HU-RT08 của ca khác |
| Nếu pick25 từ 35 đạt | **10 đạt + 5 pending** còn lại trong nhánh này |
| Nếu QM release 5 về sau | Thay đổi eligibility, **không tạo thêm 5 physical stock** |

Kết quả “10 đạt + 5 pending sau pick25” chỉ thuộc **nhánh tách HU-82 độc lập**, không tự thêm vào snapshot cuối của ca chính (HU-82 15 + HU-RT08 5).

## 15. Kiểm kê khi warehouse task vẫn mở

Tình huống nêu **một nhánh kiểm kê riêng khi tác vụ còn mở**; phải ghi **giờ chốt** và hoàn tất đối chiếu trước khi duyệt chênh lệch. Nguyên tắc:

1. Chốt **snapshot date/time** và kho/bin/HU/stock type; ghi WT IDs **open/confirmed/cancelled** đúng thời điểm.
2. Phân biệt **physical on-bin qty**, **stock đang ở pick HU/staging** và **EWM book stock** có liên quan.
3. Xác định liệu WT đã physical moved nhưng chưa confirmed, hoặc confirmed nhưng kiểm kê ghi theo ảnh chụp trước thao tác.
4. Nếu quy trình cần chặn/đóng hoạt động ở bin trước count, sử dụng **inventory/warehouse procedures được phê duyệt**; không tự xóa WT.
5. Chỉ tính **difference** sau khi accounting for open WTs, timing và status. Không tự post physical inventory adjustment trước khi reviewer xác nhận nguồn lệch.
6. Lưu count document, bin/HU, timestamps, actual counted qty, system qty, WT reconciliation và approval.

Ví dụ nếu **5 chiếc đang nằm trong pick HU nhưng WT vẫn open**, không kết luận ngay A02 “mất 5 chiếc”: cần xác định **chúng đã chuyển vật lý hay chỉ mới reserve trong hệ**. Bài không cung cấp số count chuẩn cho nhánh kiểm kê này, nên **không tự gán variance 5 chiếc** như kết quả bắt buộc.

## 16. Giao vận tải với hai FO và xe giới hạn 50 kg

### 16.1. Hai chuyến trong ca chính

| Chuyến | Delivery | Lượng | Net product load | Actual dispatch | Quan hệ |
| --- | --- | ---: | ---: | --- | --- |
| **FO-81** | **DL-81** | **50 chiếc** | **50 kg** | **10/06 08:00** | Xe đợt 1 |
| **FO-82** | **DL-82** | **25 chiếc** | **25 kg** | **11/06 08:30** | Xe đợt 2 sau đổi lịch |

**Không gộp** 50 +25 thành **75 kg trên một xe 50 kg**. Trường hợp xuất hàng thật phải kiểm tra tare/packaging weight, trọng tải cho phép và ràng buộc riêng của freight order.

### 16.2. Bài toán hai đơn độc lập cùng tuyến

Bối cảnh còn một **nhánh thử riêng**: hai đơn **30 kg** và **25 kg**, cùng tuyến, xe chỉ **50 kg**. Đây **không phải** hai delivery DL-81/DL-82 của ca chính; phải reset dữ liệu.

```text
Demand order 1 = 30 kg
Demand order 2 = 25 kg
Combined = 55 kg
Vehicle capacity = 50 kg
Overload = 55 − 50 = 5 kg
```

Nếu nhà vận tải **từ chối chuyến thứ hai**, giữ **25 kg** của đơn thứ hai **chờ phân công**, không đánh dấu loaded/PGI như đã giao. Cập nhật ETA/hạn giao với business; không tự ghi một chuyến mới hay hẹn cụ thể khi chưa có phương tiện được xác nhận.

### 16.3. Phân biệt “đã packed” và “xe đã nhận”

Một delivery **packed 25 kg** chưa chắc đã loaded hay dispatch. Khi từ chối chuyến, phải bảo toàn status **staged/awaiting transport** nếu chưa PGI, không làm stock rời kho trong FI chỉ vì đã dán nhãn HU. Nếu đã GI rồi cần thay tuyến, dùng quy trình điều chỉnh chứng từ/vận tải được duyệt, không đơn giản sửa status packing.

## 17. Đối chiếu giờ giao với lịch khách đã duyệt

Bối cảnh cung cấp các mốc độc lập:

| Chuyến | Hẹn đầu | Hẹn đã duyệt gần nhất | Khách nhận | Độ lệch theo hẹn đã duyệt |
| --- | --- | --- | --- | --- |
| **FO-81** | **10/06 10:00** | **10/06 10:00** | **10/06 09:50** | **Sớm 10 phút** |
| **FO-82** | **10/06 11:00** | **11/06 11:00** | **11/06 11:20** | **Trễ 20 phút** |

Khách duyệt dời lịch FO-82 lúc **09:00 ngày 10/06**. Nếu đo theo hẹn đầu, FO-82 trễ **24 giờ 20 phút**, nhưng KPI theo quy ước là **actual received − latest customer-approved appointment**, nên **trễ 20 phút**.

```text
FO-81 customer variance
  = 10/06 09:50 − 10/06 10:00 = −10 phút

FO-82 customer variance against latest approved appointment
  = 11/06 11:20 − 11/06 11:00 = +20 phút

FO-82 variance against original appointment (only for comparison)
  = 11/06 11:20 − 10/06 11:00
  = +24 giờ 20 phút

ERP document ingestion lag DL-82
  = 12/06 07:30 − 11/06 08:30
  = 23 giờ
```

**Không dùng ERP receipt timestamp để tính khách nhận trễ**. ERP nhận lúc **07:30 12/06** là hệ thống kho gửi phiếu xuất trễ, không phải khách nhận sau ngày 12/06. Khi đối chiếu, giữ đủ ba mốc **actual dispatch, customer receipt, ERP ingestion** cùng timezone.

## 18. Giao diện với SD, MM, FI/CO và số liệu kinh doanh

### 18.1. Quantity bridge xuyên phân hệ

```text
PO-08 / GR-81+GR-82 = 100 chiếc HH-08/L8

SO-08 = 75 chiếc
DL-81 PGI = 50 chiếc
DL-82 PGI = 25 chiếc
Total PGI = 75 chiếc

RT-08 = 5 chiếc từ DL-82
Net sold/retained by customer = 75 − 5 = 70 chiếc
Ending K01 = 100 − 75 + 5 = 30 chiếc
```

EWM phải có bằng chứng **wave/WT/HU/picking/packing/PGI**, SD phải có **SO→DL→AR→RT→CM references**, MM inventory phải thể hiện **đúng stock and batch**, FI phải có accounting impact phù hợp. Tuy nhiên, **không có FI posting chỉ vì tạo wave hoặc packing HU**.

### 18.2. Đối chiếu giá trị theo bối cảnh TM-08

Ca chính giả định **thuế, chiết khấu và FX bằng 0**. Giá mua ban đầu **100.000 đồng/chiếc**; cước mua từ **IN-08 ngày 15/06** là **1.000.000 đồng phân bổ cho toàn bộ 100 chiếc**, kể cả hàng đã bán. Vì vậy giá vốn kiểm thử **110.000 đồng/chiếc** sau phân bổ theo dữ kiện.

```text
Sales before return = 75 × 160.000 = 12.000.000 đồng
Credit memo CM-08 = 5 × 160.000 = 800.000 đồng
Net sales = 12.000.000 − 800.000 = 11.200.000 đồng

Purchase baseline cost = 100 × 100.000 = 10.000.000 đồng
Purchase freight IN-08 = 1.000.000 đồng
Allocated freight per item = 1.000.000 / 100 = 10.000 đồng
Adjusted unit cost = 110.000 đồng

Net COGS for 70 items = 70 × 110.000 = 7.700.000 đồng
Ending inventory = 30 × 110.000 = 3.300.000 đồng
Check 7.700.000 + 3.300.000 = 11.000.000 đồng

AR-08 invoice gross = 12.000.000 đồng
CM-08 reduction = 800.000 đồng
Customer receipt RC-08 = 8.000.000 đồng
AR still open = 12.000.000 − 800.000 − 8.000.000
              = 3.200.000 đồng
```

**Không buộc EWM tự tính COGS trên mỗi WT.** Kế toán tồn kho/giá vốn được thực hiện tại các bước ERP FI/MM/SD có hạch toán theo thiết kế. Cước mua ghi ngày 15/06 **sau** hai lần GI, nên việc phân bổ phần thuộc hàng đã bán vào COGS có thể qua adjustment/settlement/valuation reporting; phải chứng minh **tổng cuối kỳ** 7,7 triệu COGS và 3,3 triệu stock theo ca, không giả định tại thời điểm GI10–11/06 hệ đã biết cước mua.

### 18.3. Cước giao khách phải nằm ngoài giá nhập

Biểu cước **VC-02**: **200.000 đồng/chuyến + 8.000 đồng/kg thực giao + phụ phí 50.000 đồng/chuyến**.

```text
FO-81:
  200.000 + 50 × 8.000 = 600.000 trước phụ phí
  + 50.000 = 650.000 đồng

FO-82:
  200.000 + 25 × 8.000 = 400.000 trước phụ phí
  + 50.000 = 450.000 đồng

Tổng cước bán hợp lệ = 650.000 + 450.000 = 1.100.000 đồng
VC-02 đòi 1.150.000 = dư 50.000 do lặp phụ phí
Chấp nhận theo ca = 1.100.000 đồng
```

Khoản cước **1.100.000 đồng là chi phí bán hàng**, không cộng vào **1.000.000 đồng cước mua IN-08** hoặc giá trị inventory. Kết quả sau cước bán theo tình huống: **lãi gộp 3.500.000 − 1.100.000 = 2.400.000 đồng**. Đây là đối chiếu FI/CO của luồng giao nhận, không phải dữ kiện để thay đổi quantity trong EWM.

## 19. Ma trận kiểm thử SIT/UAT 48 ca cho TM-08

Các ca **TC30–TC42** có các nhánh độc lập phải **khôi phục baseline trước mỗi lần**, không cộng số lượng qua các nhánh. Với những thứ không có cấu hình rõ (wave template, replenishment threshold, HU packaging tare, policy partial GI), expected được định nghĩa **có điều kiện theo approved design** thay vì bịa quy tắc SAP mặc định.

| ID | Kịch bản | Expected cần chứng minh |
| --- | --- | --- |
| **TC01** | EWM mapping TM01/K01 | Đúng warehouse, storage location và ERP company, không trộn company |
| **TC02** | GR-81 60 chiếc ngày 04/06 | HU-81/A01, batch L8, stock +60 |
| **TC03** | GR-82 40 chiếc ngày 07/06 | HU-82/A02, batch L8, stock tổng100 |
| **TC04** | Xác nhận SO-08 75 | Requested outbound 75, không mặc định đã pick |
| **TC05** | Tạo DL-81 | 50 chiếc ngày10/06, đúng SO/item |
| **TC06** | Tạo DL-82 | 25 chiếc ngày11/06, đúng SO/item |
| **TC07** | Tổng delivery split | DL-81 50 + DL-82 25 =75, open-to-deliver 0 sau full GI |
| **TC08** | Wave group theo shipping date | Group/release theo template; không đưa DL-82 sai ngày nếu chưa duyệt |
| **TC09** | Wave release | WT/WO hợp lệ theo delivery items; **chưa tự GI** |
| **TC10** | Release lại wave | Không nhân đôi confirmed picking hoặc xuất kho |
| **TC11** | DL-81 pick50 từ A01/HU-81 | WT confirmed50, batch L8, A01 còn10 |
| **TC12** | DL-82 pick25 từ A02/HU-82 | WT confirmed25, A02 HU-82 còn15 |
| **TC13** | Scan lại cùng WT DL-82 25 | Net pick vẫn25, không thành50 |
| **TC14** | RF confirmation thiếu liên kết WT | Không ghi business effect mơ hồ; log/error theo setup |
| **TC15** | Pick nhầm batch khác L8 | Không cho Pass; phải ghi batch source đúng hoặc xử lý exception |
| **TC16** | Packing DL-81 | HU outbound tổng50 HH-08/L8; source HU links còn truy được |
| **TC17** | Packing DL-82 | HU outbound tổng25; không trộn HU-RT08 |
| **TC18** | Repack thành HU outbound mới | Giữ genealogy source HU→outbound HU, không double qty |
| **TC19** | Staging/loading FO-81 | 50 chiếc =50kg product, tham chiếu DL-81 |
| **TC20** | Staging/loading FO-82 | 25 chiếc =25kg product, tham chiếu DL-82 |
| **TC21** | Chỉ packing chưa GI | Inventory FI/PGI chưa được coi là posted |
| **TC22** | PGI DL-81 | Goods issue đúng50, ngày xuất thực10/06 |
| **TC23** | PGI DL-82 | Goods issue đúng25, ngày xuất thực11/06 |
| **TC24** | ERP nhận DL-82 muộn | Nhận 12/06 07:30, lag23h, giữ actual dispatch11/06 |
| **TC25** | Retry PGI replication | Không tạo duplicate FI/material/delivery documents |
| **TC26** | Lịch khách FO-81 | Nhận sớm10ph so hẹn 10/06 10:00 |
| **TC27** | Lịch khách FO-82 | Nhận trễ20ph so hẹn mới 11/06 11:00 |
| **TC28** | So với hẹn gốc FO-82 | Trễ24h20ph, nhưng không dùng làm KPI theo latest approved |
| **TC29** | Sau 2 PGI, trước RT-08 | A01=10, HU-82/A02=15, total25 |
| **TC30** | Short pick23 trên request25 | Confirmed23, open2, không ghi phantom GI25 |
| **TC31** | Short pick23 và vẫn còn reserve | Điều tra WT/stock; replenishment chỉ khi có stock pickable hợp lệ |
| **TC32** | Nhánh replenish khi pick face23, reserve≥2 (fixture riêng) | Transfer2 tới pick face, tổng stock không đổi, rồi pick25 khi confirmed |
| **TC33** | Replenishment WT còn open | Không tự coi destination pickable, không double count |
| **TC34** | Đã pick25, khách giảm giao còn20 trước GI | Trả5 từ staging/pick HU về A02; GI target20 theo approval |
| **TC35** | Nhầm trả5 trước GI thành return RT-08 | Không tạo credit memo/return receipt cho hàng chưa xuất |
| **TC36** | HU-82 tách35 đạt +5 chờ QM | Vật lý vẫn40, available35, pending5 |
| **TC37** | Pick25 từ phần35 đạt | Còn10 đạt +5 pending; không pick 5 pending |
| **TC38** | Kiểm kê khi WT open | Ghi cutoff/status và đối chiếu WT trước variance approval |
| **TC39** | Hai đơn độc lập 30kg +25kg cùng xe50kg | Total55, overload5; không load cả hai |
| **TC40** | Carrier từ chối chuyến thứ hai của nhánh55kg | 25kg giữ chờ phân công, không giả PGI |
| **TC41** | Return RT-08 5 chiếc từ DL-82 | HU-RT08/A02 +5, chứng từ return đúng |
| **TC42** | Retry RT-08 cùng mã | Không có HU, goods receipt hoặc CM-08 thứ hai |
| **TC43** | Inventory sau return ca chính | HU-81/A01=10, HU-82/A02=15, HU-RT08/A02=5; total30 |
| **TC44** | AR-08 và CM-08 | Invoice12m, giảm800k đúng sau return |
| **TC45** | Cước mua IN-08 phân bổ 100 | +10k/chiếc, ending stock3,3m, net COGS7,7m |
| **TC46** | Cước VC-02 | 650k FO81 +450k FO82 =1,1m, không chấp nhận1,15m |
| **TC47** | Khách trả RC-08 8m | AR còn3,2m sau CM, không ảnh hưởng kho |
| **TC48** | Đóng hồ sơ TM-08/EWM | Có wave/WT/HU/PGI, ERP timestamps, GI75, RT5, ending30, approvals và signed reconciliation |

**Cần tách rõ** TC32 là **fixture replenishment riêng**, không dùng HU-82/A02 40 chiếc như thể mặc định chỉ có 23 chiếc; TC34 là **giảm giao trước GI**, còn TC41 là **return sau GI**. Nếu test cả ba trên cùng chứng từ mà không reset, các expected **không còn độc lập**.

## 20. Hướng dẫn điều tra defect theo điểm đứt EWM–ERP–TM

| Triệu chứng | Lớp nghi vấn | Cách lấy bằng chứng |
| --- | --- | --- |
| Wave release nhưng không có WT | Wave/template, stock determination, WPT, status/authorization | Wave items, release log, EWM monitor |
| WT tạo hai lần cho DL-82 | Retry wave, WO/WT generation, active/cancelled task handling | WT IDs, source reference, status chronology |
| Scanner lặp25 làm HU-82 còn−10 | Duplicate confirmation hoặc thiếu idempotency | RF message IDs, actual stock movements và GI reference |
| 23 picked nhưng delivery Complete25 | Incorrect partial picking/exception processing | WT confirmation qty, remaining open qty, delivery status |
| 25 đã pick nhưng khách chỉ nhận20 trước GI | Change/cancel/return-to-bin chưa đúng | Pick HU, return WT5, revised delivery qty |
| Có replenishment WT nhưng source/dest không khớp | Replenishment WPT/stock selection, reserve availability | Replen WT, bin source/destination, batch/stock type |
| Pick từ 5 pending của HU-82 | QM/stock type eligibility hoặc source stock selection | HU split, QI, batch status, WT source |
| HU outbound 25 nhưng xe FO82 có 50 | Packing/TM integration, wrong delivery association | HU content, FO items, load units/weights |
| FO-82 ngày11/06, ERP phiếu xuất ngày12/06 | Async integration delay, posting vs ingestion timestamp | EWM actual GI, ERP document ref, queue timestamp |
| EWM PGI hoàn tất nhưng ERP chưa có | Queue, interface, application processing, document mapping | Message/correlation ID, logs, EWM/ERP PGI status |
| RT-08 gửi lại tạo 2 HU | Duplicate return ingestion | RT reference, receipt doc, HU history, CM |
| FI stock khác 30 sau return | Posting cutoff, stock type, FI material valuation, purchase freight | Material docs, FI G/L/COGS, stock type & price analysis |

**Phân công nhanh:** MM/EWM Functional chịu trách nhiệm quantity/WT/HU/warehouse, SD kiểm delivery/billing/return, TM kiểm tuyến/FO, FI/CO kiểm giá trị/ledger và Integration/Basis/ABAP chỉ vào khi log/interface/logic custom có dấu hiệu. Không reverse delivery/GI hay tự điều chỉnh stock để dập lỗi khi chưa biết **chứng từ đã post ở ERP hay chưa**.

### 20.1. Ticket mẫu cho duplicate scan DL-82

```text
Defect ID: <do hệ thống quản lý lỗi cấp>
Environment/company/warehouse: <QA>, TM01 / K01
Business ref: SO-08 → DL-82
Material/batch: HH-08 / L8
Source HU/bin: HU-82 / A02
Requested: 25 chiếc
First RF confirmation: <WT ID, event ID, timestamp>
Repeated RF message: <same source-event reference, timestamp>
EXPECTED:
  Confirmed picked qty = 25, net stock removal once
  HU-82 remaining = 15 after DL-82 GI
  No additional GI or ERP stock posting
ACTUAL:
  <Số từ WT/HU/material documents; không tự đặt>
Impact:
  <Số delivery/HU, physical and financial exposure>
Evidence:
  WT status history, RF log, HU content, PGI, ERP delivery/material doc
Corrective action:
  <technical/functional approval, fix and retest>
Closure:
  Same request replayed, net pick25, original documents preserved
```

## 21. Bài luyện thực hành độc lập và đáp án

### 21.1. Đề bài

Trong ca chính **TM01/K01, HH-08/L8**, tồn đầu **0**, GR-81 nhập **60 chiếc tại A01/HU-81**, GR-82 nhập **40 chiếc tại A02/HU-82**. SO-08 **75 chiếc**, giao **DL-81 50** và **DL-82 25**; sau đó RT-08 nhận lại **5 chiếc** vào HU-RT08 tại A02. Mỗi chiếc **1 kg**, xe tối đa **50 kg**. DL-82 xuất thực **11/06 08:30**, ERP nhận phiếu lúc **12/06 07:30**, khách nhận **11/06 11:20** so hẹn mới **11/06 11:00**.

**Yêu cầu:** (a) tính tồn sau mỗi GI và RT; (b) nêu bằng chứng wave/WT/packing/PGI cho cả hai delivery; (c) tính lags và kiểm tra tải; (d) nêu kết quả khi scan lặp25; (e) phân biệt với nhánh chỉ pick23/25 hoặc khách giảm giao25→20 trước GI.

### 21.2. Đáp án

```text
Sau hai GR: 60 + 40 = 100 chiếc
Sau DL-81 GI50: 100 − 50 = 50 chiếc
  A01=10, A02=40
Sau DL-82 GI25: 50 − 25 = 25 chiếc
  A01=10, A02 HU-82=15
Sau RT-08 +5: 25 +5 = 30 chiếc
  A01/HU-81=10; A02/HU-82=15; A02/HU-RT08=5

DL-81 product load = 50kg
DL-82 product load = 25kg
Combined 75kg > vehicle max50kg

DL-82 ERP ingestion lag = 23h
FO-82 customer lateness vs approved appointment = 20min

Duplicate pick scan25:
  Net picked =25, not50
  HU-82 remaining =15

Independent variants:
  Short pick: 25−23 =2 open
  Reduce delivery before GI: picked25−approved20=5 return-to-bin
  Neither variant is post-GI return RT-08.
```

**Bằng chứng:** delivery items 50/25; wave membership and release, WT/WO actual confirmations, HU/bin source and outbound packing, stage/load, PGI docs, EWM/ERP status messages, FO associations, RT receipt and HU-RT08. Nếu chỉ có một ảnh “delivery completed” mà không thấy **25 picked once**, không đủ kết luận EWM đã xử lý đúng retry.

## 22. Tiêu chí nghiệm thu và hồ sơ bàn giao

Một bài kiểm thử **wave, picking, packing, replenishment và split/partial delivery** chỉ Pass khi hồ sơ thể hiện:

1. **SO-08 75 chiếc** được nối đúng **DL-81 50** và **DL-82 25**, khác ngày giao, không có third delivery giả.
2. **GR-81 60 HU-81/A01**, **GR-82 40 HU-82/A02**, cùng **HH-08/L8**; dữ liệu master/bin/HU có trace.
3. Wave assignment/release có **delivery item, cut-off/route, actual wave ID, WTs/WOs và status**, không đánh dấu GI chỉ vì wave xanh.
4. Pick/pack/GI đúng quantity **50+25**, có source bin/HU, packing HU IDs nếu được tạo, stage/load reference, không double scan25.
5. Replenishment chỉ được yêu cầu khi pick face thực sự thiếu và reserve hợp lệ; WT replenishment **không tạo stock mới hoặc GI**, không bịa threshold từ dữ kiện.
6. **Short pick23/25 để 2 open**; **đổi giao 25→20 trước GI trả5 về A02**, và **return5 sau GI** là ba nhánh khác nhau, không cộng dồn.
7. **RT-08** có đúng một return receipt5, HU-RT08/A02 và một CM-08 giảm800k, dù request được gửi lại.
8. Tồn cuối ca chính **A01=10, A02 HU-82=15, HU-RT08=5**, tổng **30 chiếc**, reconciliation với ERP/SD/MM đúng batch/kỳ.
9. **FO-81 50kg và FO-82 25kg** tách theo capacity50kg; không hứa gross load hợp lệ khi chưa có packaging tare, và không coi packed/staged là PGI.
10. DL-82 giữ **ngày xuất thực 11/06**, ERP nhận **12/06 07:30**, lag **23h**; KPI khách **trễ20 phút** theo lịch đã duyệt.
11. **IN-08 cước mua1m** phân bổ cho 100 chiếc, kết quả **stock3,3m / net COGS7,7m** theo quy ước ca; **VC-02 cước bán1,1m** hạch toán riêng, không cộng vào inventory.
12. Mỗi ca có **test ID, precondition, data version, expected vs actual, document keys, timestamps, owner, defect, approval và recheck**, với reviewer xác nhận trước sign-off.

**Kết luận:** trong SAP EWM, **tạo wave, xác nhận picking, packing, chuyển vị trí, staging và xuất hàng là các sự kiện khác nhau**. Ca TM-08 cho thấy nếu kiểm tra đúng **source HU/bin, WT confirmation, delivery split 50/25, thời điểm PGI và idempotency của scan/return**, kho vẫn phải khớp **30 chiếc sau RT-08** dù hai delivery đi khác ngày và một phiếu xuất tới ERP sau **23 giờ**. Không được sửa số lượng bằng các chứng từ “bù cho khớp” khi khác biệt thực ra là **task chưa hoàn tất, chứng từ đến muộn hoặc một sự kiện được gửi lặp**.
