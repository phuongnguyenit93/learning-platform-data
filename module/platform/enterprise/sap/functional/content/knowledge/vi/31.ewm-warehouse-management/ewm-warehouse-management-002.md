# Thiết lập warehouse, storage type, bin, warehouse product và handling unit cho mô hình kho

## 1. Mục tiêu, phạm vi và kết quả cần kiểm chứng

Trong **Quản lý kho SAP EWM**, một con số tồn kho không đủ để mô tả vị trí và trạng thái hàng. Cùng một vật tư có thể đang ở nhiều **storage bins**, nằm trong những **handling units (HU)** khác nhau, hoặc bị ràng buộc bởi **stock type, batch, owner, availability group và warehouse task chưa hoàn tất**. Một cấu hình đặt hàng sai storage type hoặc không tạo đúng liên kết HU–bin có thể làm chênh lệch giữa tồn thực, tồn ở SAP EWM và tồn tổng theo Inventory Management (IM), dù tổng nhập–xuất kế toán không thay đổi.

Đối với **SAP_FUNCTIONAL**, cần cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đồng thời đối chiếu **dữ liệu chủ, chứng từ và bút toán liên phân hệ**. Bài này tập trung đúng chủ đề **thiết lập warehouse, storage type, bin, warehouse product và handling unit cho mô hình kho**, rồi dùng chứng từ nghiệp vụ để kiểm chứng thiết lập có vận hành đúng hay không.

Sau khi học, người đọc có thể:

1. Vẽ mô hình tổ chức **plant/storage location ở ERP/IM ↔ warehouse number ở EWM ↔ storage type ↔ storage bin** và xác định những mã chưa được cung cấp phải tra trong SAP.
2. Giải thích vai trò của **warehouse product data**, vì sao nó khác material master, stock record và warehouse bin.
3. Phân biệt **HU header, packaging material, stock item, batch, số lượng và vị trí HU**; xây dựng kiểm tra tính duy nhất của HU.
4. Thiết kế luồng **inbound putaway, outbound picking, goods issue và customer return**; kiểm tra trạng thái warehouse request/task/order và trừ tồn **đúng một lần**.
5. Đối chiếu tồn theo **material–batch–stock type–storage bin–HU** với tổng IM và các chứng từ mua, bán, trả hàng.
6. Tạo bộ test về **HU split, hàng chờ kiểm, picking thiếu, giảm lượng đã lấy, tin nhắn máy quét lặp, trả hàng lặp và kiểm kê khi task còn mở**.

**Ngữ cảnh thực hành:** **thuong-mai**, tình huống **TM-08 · Từ đơn mua đến khóa sổ công ty thương mại**, phạm vi công ty **TM01**, kho nghiệp vụ **K01**, tháng **06/2026**, giờ Việt Nam. Hàng **HH-08** tính theo **chiếc**, lô **L8**, dữ liệu giá trị chính bằng **VND**, giả định thuế/chiết khấu/chênh tỷ giá bằng 0. Bài sử dụng **nhánh kho và vận tải** của hồ sơ để minh họa cấu trúc kho, không nhập thêm số liệu từ các nhánh thanh toán, tín dụng, giao dịch nội bộ hoặc vốn lưu động vào lượng hàng HH-08. **Mỗi phép thử nhánh phải đặt lại baseline**, không cộng dồn số liệu giữa các nhánh độc lập.

**Lưu ý phiên bản:** SAP EWM có thể chạy embedded trong SAP S/4HANA hoặc theo kiến trúc decentralized; tên customizing, màn hình, quản lý HU, warehouse process type (WPT), storage type/bin search, stock ownership và tích hợp ERP khác theo hệ thống. Các transaction như **/SCWM/MON**, **/SCWM/MAT1** chỉ là ví dụ trong những triển khai có hỗ trợ. Mã K01, A01, A02 và HU-81/HU-82/HU-RT08 ở đây là **định danh nghiệp vụ của tình huống**, không khẳng định chúng đã là mã kỹ thuật warehouse number hoặc storage type được cấu hình trong một tenant SAP cụ thể.

## 2. Bản đồ cấu trúc kho: từ ERP đến HU

### 2.1. Các cấp cần tách bạch

~~~mermaid
flowchart TD
    A[Company TM01 / ERP enterprise structure] --> B[Plant và storage location liên kết EWM]
    B --> C[Warehouse number của EWM - cần xác minh SAP ID]
    C --> D[Storage types theo chức năng kho]
    D --> E[Storage sections / activity areas nếu cấu hình]
    E --> F[Storage bins - ví dụ vị trí A01 và A02 sau khi xác minh mapping]
    F --> G[Handling units HU-81, HU-82, HU-RT08]
    G --> H[HU stock items: HH-08, batch L8, stock type, quantity]
    I[Product master HH-08] --> J[Warehouse product data của HH-08 theo warehouse]
    J --> D
    J --> F
    K[Inbound/outbound delivery] --> L[Warehouse tasks / process steps]
    L --> F
    L --> G
~~~

**Ý nghĩa chính:** Một **storage type** là loại vùng chứa trong một EWM warehouse, còn **storage bin** là địa chỉ thực tế hoặc logic bên trong vùng tương ứng. **Warehouse product** mô tả cách sản phẩm được xử lý trong warehouse, **không phải lượng tồn**. **HU** là một đơn vị đóng gói có thể mang một hoặc nhiều stock items theo cấu hình; HU thường được theo dõi theo vị trí và có thể chuyển bin thông qua task.

### 2.2. Bảng đối chiếu đối tượng

| Đối tượng | Trả lời câu hỏi | Ví dụ trong TM-08 | Không được nhầm với |
|---|---|---|---|
| **Company code / plant** | Đơn vị pháp lý và cơ sở logistics nào? | **TM01** là tên công ty thực hành; plant SAP cần xác minh | Warehouse number |
| **ERP storage location** | IM ghi hàng theo kho con nào của plant? | Chưa cung cấp mã kỹ thuật | Storage bin A01 |
| **EWM warehouse number** | Kho EWM nào điều khiển putaway/picking? | Mô hình kho **K01**; mã warehouse number cần đối chiếu | Company code TM01 |
| **Storage type** | Vùng lưu trữ, pick, nhận/trả hoặc work center nào? | Chưa có mã storage type thật | Bin A01/A02 |
| **Storage bin** | Địa chỉ chứa/tác nghiệp cụ thể nào? | **A01**, **A02** | HU |
| **Warehouse product** | HH-08 được cất và lấy theo tham số nào? | Product **HH-08**, có thể cần warehouse-specific controls | Tồn 100 chiếc |
| **Handling unit** | Kiện/đơn vị đóng gói cụ thể nào? | **HU-81**, **HU-82**, **HU-RT08** | Material HH-08 hoặc batch L8 |
| **Stock item** | Trong HU/bin có hàng gì, lô nào, loại tồn nào, bao nhiêu? | HH-08/L8 với quantity theo chiếc | HU header hoặc order item |
| **Warehouse task (WT)** | Di chuyển/lấy bao nhiêu từ đâu đến đâu? | Pick 50 từ A01 hoặc 25 từ A02 | Goods issue đã post ERP |
| **Warehouse order (WO)** | Nhóm thực thi task theo quy tắc kho | Có thể gom task phục vụ picking | Sales order hoặc purchase order |

**Không suy mã:** Bài không cung cấp plant, storage location, storage type, storage section, warehouse process type hay packing material ID của SAP. Khi thao tác thật, bắt buộc đọc **organizational assignment và master data**. Có thể đề xuất loại vùng chức năng để thiết kế, nhưng không tự gán các mã A01/A02 thành **storage type** hoặc K01 thành **warehouse number** khi chưa có bằng chứng.

## 3. Đóng băng dữ kiện thực hành trước khi thiết lập

### 3.1. Các chứng từ chính của kho TM01/K01

| Mốc | Chứng từ | Hành động kho | Trạng thái/số lượng theo tình huống |
|---|---|---|---|
| **04/06/2026** | **GR-81** | Nhận hàng HH-08/L8, đưa vào **HU-81, vị trí A01** | **60 chiếc** |
| **07/06/2026** | **GR-82** | Nhận tiếp cùng lô L8, đưa vào **HU-82, vị trí A02** | **40 chiếc** |
| **10/06/2026** | **DL-81** | Giao lấy hàng từ **A01** | **50 chiếc** |
| **11/06/2026** | **DL-82** | Giao lấy hàng từ **A02** | **25 chiếc** |
| **12/06/2026** | **RT-08** | Khách trả **5 chiếc L8** từ **DL-82** vào kiện mới **HU-RT08 tại A02** | **5 chiếc**, hàng trả đủ điều kiện bán |

Không có tồn đầu kỳ trong ca chính. Giá mua ban đầu **100.000 đồng/chiếc**; invoice cước mua ngày **15/06** tổng **1.000.000 đồng** được phân bổ theo số lượng cho lô **100 chiếc**, kể cả phần đã bán. Các phép tính giá trị cần tuân theo giả định học tập, không coi đây là chính sách valuation mặc định của EWM.

### 3.2. Số lượng làm đối chứng

~~~text
Inbound GR-81                  = 60 chiếc
Inbound GR-82                  = 40 chiếc
Total received                = 100 chiếc
Outbound DL-81                = 50 chiếc
Outbound DL-82                = 25 chiếc
Total shipped                 = 75 chiếc
Return RT-08                  =  5 chiếc

Ending physical stock         = 100 - 75 + 5
                              = 30 chiếc HH-08 / batch L8
~~~

Sau RT-08, tồn kho chính được cung cấp rõ:

| Storage bin | HU | Material/batch | Tồn cuối (chiếc) |
|---|---|---|---:|
| **A01** | **HU-81** | HH-08 / L8 | **10** |
| **A02** | **HU-82** | HH-08 / L8 | **15** |
| **A02** | **HU-RT08** | HH-08 / L8 – hàng trả đã được chấp nhận | **5** |
| **K01 tổng** | **3 HU còn chứa hàng** | **HH-08 / L8** | **30** |

**Bằng chứng kiểm tra:** A01 = 60 − 50 = **10**; A02 = 40 − 25 + 5 = **20**; tổng **10 + 20 = 30**. Không gộp **HU-RT08** vào **HU-82** chỉ vì cùng batch L8 và cùng bin A02; định danh kiện được giữ riêng nhằm truy xuất hàng trả.

## 4. Thiết lập mô hình warehouse và liên kết ERP/EWM

### 4.1. Bước 1 – Xác định warehouse number và nguồn sở hữu tồn

Trước khi tạo storage types hoặc bins, phải xác định:

1. **TM01** ứng với company code nào trên SAP và plant nào sở hữu vật tư HH-08; mã thực tế chưa có trong bài.
2. Kho nghiệp vụ **K01** tương ứng một **warehouse number EWM** nào hay cần ánh xạ sang kho có mã khác.
3. ERP **plant/storage location** nào được liên kết với EWM warehouse; hàng thuộc **available stock của IM** hay location đang do EWM quản lý.
4. Tích hợp **embedded/decentralized**: delivery, goods movement, stock synchronization và queues/messages đi qua đâu?
5. Stock ownership/entitled-to-dispose, company code và định giá FI/MM phù hợp chưa?
6. Có outsourced warehouse/3PL hay chỉ một phiếu xuất kho thuê ngoài gửi về ERP không? Không mặc định cả K01 thuộc mô hình 3PL chỉ vì DL-82 có phiếu gửi trễ.

Đặc trưng của EWM: một kho logistics có thể chứa hàng của nhiều organizational scopes trong những cấu hình được phép, và IM storage location **không phải một-to-one tương đương storage bin**. Vì vậy, không dùng tên công ty TM01 hoặc mã K01 làm bằng chứng để suy tất cả mapping.

### 4.2. Ma trận organizational assignment

| Cặp quan hệ | Kiểm tra | Điều kiện đạt |
|---|---|---|
| Company code → plant | Plant gắn với pháp nhân có liên quan | Không ghi tồn của TM01 sang pháp nhân khác |
| Plant → storage location | Đúng nơi IM ghi nhận hàng | Không dùng storage location ngoài phạm vi EWM quản lý |
| Plant/storage location → warehouse | Assignment hợp lệ cho warehouse được chọn | Inbound/outbound delivery đi vào đúng kho EWM |
| Warehouse → storage types | Có vùng lưu trữ theo quy trình đã duyệt | WT không đưa hàng sang loại vùng bị cấm |
| Storage type → bins | A01/A02 được tạo và hoạt động đúng vùng | Bin thuộc warehouse hợp lệ; không bin trùng ngoài phạm vi |
| Warehouse → product | HH-08 có dữ liệu warehouse phù hợp | Putaway/picking xác định được chiến lược và kiểm soát |
| Delivery → stock owner/HU | Người sở hữu hàng, batch L8, quantity liên kết đúng | Tồn HU sau GR/GI/RT và IM được đối chiếu |

### 4.3. Quy trình thiết lập được kiểm soát

~~~text
Confirm ERP organizational assignments
  -> Confirm/create EWM warehouse number as approved
  -> Define storage types and process/control attributes
  -> Define sections/activity areas when required
  -> Create and validate storage bins
  -> Extend HH-08 to warehouse product data
  -> Prepare packing material/HU requirements
  -> Configure/test WPT, putaway, stock removal and HU controls
  -> Integrate inbound/outbound/return delivery flow
  -> Dry-run GR-81/GR-82, DL-81/DL-82, RT-08
  -> Reconcile stock by batch/bin/HU and ERP IM
~~~

**Quản trị thay đổi:** Cấu hình warehouse, storage type, determination và HU constraints nên được thực hiện trong môi trường phát triển/QA, được phê duyệt và chuyển theo quy trình transport/deployment; **master data và warehouse tasks là dữ liệu nghiệp vụ**, không được coi là đã chuyển chỉ nhờ một transport customizing.

## 5. Thiết kế storage type: chức năng, capacity và chiến lược

### 5.1. Storage type dùng để làm gì?

**Storage type** gom các bin có cùng cách xử lý kho: khu lưu trữ, lấy hàng, nhận hàng tạm, staging, trả hàng/kiểm chất lượng hoặc work center theo thiết kế. Nó là **đối tượng customizing EWM**, không chỉ một nhãn bố trí.

| Nhóm kiểm soát | Ý nghĩa | Ví dụ cần hỏi cho HH-08 |
|---|---|---|
| Storage type role/category | Vùng chứa tồn, interim/staging hoặc work center? | A01/A02 là bin lưu trữ hay staging? |
| Putaway strategy | Bin nào được đề xuất khi nhận HU? | GR-81 vào A01 và GR-82 vào A02 là chọn tay hay tự động? |
| Stock removal strategy | Khi pick, chọn bin/HU nào? | DL-81 pick từ A01, DL-82 từ A02 có theo rule? |
| Mixed storage | Một bin được chứa nhiều sản phẩm/batch/stock types? | A02 có được chứa HU-82 và HU-RT08 cùng lúc? |
| Addition to existing stock | Được gộp stock item vào lượng hiện có? | Return phải giữ HU mới dù cùng lô L8 |
| Storage capacity | Giới hạn số lượng, trọng lượng/thể tích hoặc HU theo bin | A01/A02 đủ chứa kiện và hàng chưa? |
| HU requirement | Storage type có bắt buộc HU? Cho những HU types nào? | HU-81, HU-82, HU-RT08 được nhận diện và phép đặt có hợp lệ? |
| Putaway/withdrawal blocking | Bin bị khóa hoặc stock không được lấy? | Không cấp hàng chờ kiểm theo nhánh thử |
| Replenishment | Khi pick face thiếu hàng, có chuyển từ reserve? | Chỉ cấu hình nếu thiết kế kho có vùng reserve |
| Warehouse process control | WT, confirmation, exceptions và chuyển trạng thái thế nào? | Scanner gửi lặp phải không gây trừ tồn thêm |

Không tự khẳng định A01/A02 nằm ở **cùng một storage type**. Dữ kiện chỉ nói “vị trí A01” và “vị trí A02”; mã storage type của chúng phải được xác minh bằng bin master.

### 5.2. Đề xuất loại vùng chức năng – không phải mã đã được cấp

Một bản thiết kế kho K01 có thể cần:

- **Vùng receiving/inbound staging:** tập kết HU mới, kiểm nhận và tạo task putaway.
- **Vùng lưu trữ/picking:** nơi HU-81, HU-82 được quản lý bằng bin A01, A02.
- **Vùng hàng trả/kiểm chất lượng:** tùy quy trình kiểm tra, có thể giữ hàng trả ở status riêng trước khi được chấp thuận bán.
- **Vùng outbound staging:** nơi tập kết hàng đã pick trước goods issue và bàn giao cho vận tải.

Đây là **các chức năng gợi ý**, không phải bốn storage types chắc chắn có trong hệ thống. Do thực hành quy định hàng RT-08 **đủ điều kiện bán** và nằm trong **HU-RT08 tại A02** sau xử lý, không được tự giữ 5 chiếc như blocked stock cuối kỳ; chỉ nêu khả năng kiểm tra tạm thời nếu quy trình thực có bước kiểm nhận.

### 5.3. Các kiểm thử của storage type

1. WT putaway vào A01/A02 phải xác thực **storage type và bin tồn tại**, còn hiệu lực và cho phép inbound.
2. Nếu storage type yêu cầu HU, không được tự đưa một lượng loose stock vào bin làm sai traceability của HU-81/HU-82.
3. Nếu bin bị khóa, quá dung lượng hoặc stock type không hợp lệ, việc cố xác nhận WT phải bị chặn hoặc được xử lý theo exception được duyệt.
4. Nếu A02 không cho phép hai HU đồng thời, việc cùng chứa HU-82 và HU-RT08 cần thay đổi bố trí hoặc kiểm chứng cấu hình, **không ép PASS**.
5. Strategy tự chọn bin phải được test cả **positive và negative**, không dựa duy nhất vào một WT làm thủ công.

## 6. Tạo storage bin A01/A02 và kiểm tra địa chỉ kho

### 6.1. Bin master cần lưu gì?

| Thuộc tính | Vai trò | Thực hành TM-08 |
|---|---|---|
| Warehouse number | Mã kho EWM chứa bin | Từ mapping K01 được xác nhận |
| Storage type | Loại vùng quản lý bin | Chưa có mã kỹ thuật trong tình huống |
| **Storage bin** | Khóa vị trí trong warehouse/type | **A01**, **A02** |
| Storage section / activity area | Phục vụ chiến lược và đường picking | Kiểm tra theo thiết kế, không tự đoán |
| Bin type, HU type constraints | Tương thích kiện và vị trí | HU-81/HU-82/HU-RT08 phải đặt được |
| Capacity/weight/volume | Kiểm sức chứa | Dữ liệu kiện/tare/dimensions chưa được cấp |
| Block status | Bin có đang bị khóa putaway/picking? | Không được coi là bin khả dụng nếu đang blocked |
| Coordinates/sort sequence | Đường đi picker và work assignment | Không suy địa chỉ vật lý từ chuỗi “A01” |

Mã **A01** có thể tồn tại trong nhiều warehouse/storage types theo thiết kế kỹ thuật; tra bin luôn cùng **warehouse + storage type + bin key** phù hợp. Không dùng một cột “Bin=A01” đơn lẻ để xác định duy nhất hàng nếu hệ thống cho phép tái sử dụng tên ở bối cảnh khác.

### 6.2. Tạo và xác minh

~~~text
PRECONDITIONS
  Warehouse assignment được duyệt.
  Storage type phù hợp đã thiết lập.
  Bin naming/capacity strategy và HU constraints đã xác định.

ACTION
  Tạo hoặc duy trì bin A01 và A02 qua giao diện được hỗ trợ.
  Gắn đúng warehouse/storage type và attributes.
  Thực hiện stock/bin/putaway validation trong QA.

EXPECTED
  Bin có thể được truy theo khóa tổ chức thực.
  HU putaway/stock display giữ đúng nguồn tham chiếu.
  Không phát sinh stock chỉ vì tạo bin master.
~~~

**Tạo bin không tự tạo stock**: inventory chỉ thay đổi qua business processes/stock postings hợp lệ. Nếu vừa tạo bin vừa gán stock bằng thao tác thủ công không có chứng từ, đã đánh mất bằng chứng movement.

## 7. Warehouse product HH-08: dữ liệu chủ phục vụ lưu trữ và lấy hàng

### 7.1. Phân biệt ba thực thể

| Thực thể | Chứa gì? | Kiểm chứng ở TM-08 |
|---|---|---|
| **ERP material/product master** | Product HH-08, base UoM **chiếc**, các view/plant data, batch relevance và dữ liệu định giá | Đúng material, UoM, batch L8 và organizational extensions |
| **EWM warehouse product data** | Các tham số xử lý sản phẩm theo warehouse/đôi khi theo storage type | Putaway/removal control, storage section indicator, HU/capacity, replenishment hoặc packing properties theo cấu hình |
| **EWM stock/quant trong HU/bin** | Số chiếc thực theo material/batch/stock type/owner/HU/bin | HU-81 A01=10, HU-82 A02=15, HU-RT08 A02=5 |

**Không bao giờ** nhập “warehouse product stock = 100” như thể warehouse product là một sổ kho. Đây là dữ liệu chủ, có thể tồn tại trước khi kho nhận chiếc hàng đầu tiên. Ngược lại, stock không chứng minh product master đã đầy đủ các tham số cần dùng cho determination.

### 7.2. Các thuộc tính cần kiểm tra

1. **Product ID HH-08** có đúng với ERP material và EWM product ID tương ứng không?
2. **Warehouse-specific view** của HH-08 đã được tạo/đồng bộ phù hợp tại warehouse quản lý K01 chưa?
3. **Unit of measure** base là **chiếc**; trong thực hành **mỗi chiếc nặng 1 kg** cho kiểm vận tải, nhưng **net/gross weight của HU** vẫn phải tính riêng theo packing data.
4. **Batch management/characteristics:** batch **L8** được quản lý và đọc đúng ở receipts, picks, returns không?
5. **Putaway control/storage type search sequence:** GR-81/GR-82 có thể vào bin được chỉ định khi đủ constraints không?
6. **Stock removal rule:** khi xác nhận DL-81/DL-82, warehouse có cho phép lựa chọn đúng HU/bin và quantity không?
7. **Capacity/packing data:** packaging material type, dimensions, max HU quantity nếu thiết kế yêu cầu; tình huống không có kích thước hoặc tare weight, **không tự điền**.
8. **Special handling:** serial number, hazardous material, shelf-life, temperature hoặc QM flags chỉ thêm nếu master/policy xác nhận; không tự suy từ mã HH-08.
9. **Replenishment/min/max settings:** chỉ cấu hình nếu quy trình cần, không tự đặt mức min/max từ số nhập 100.
10. **Authorization:** người duy trì product data khác người xác nhận task khi phân nhiệm; thay đổi hàng loạt phải có owner/approval.

### 7.3. Ví dụ sai dữ liệu chủ

Nếu HH-08 được tạo trên ERP nhưng **chưa có warehouse product view hợp lệ**, một số quy trình putaway/removal có thể không đề xuất đúng vùng/bin hoặc báo lỗi theo cấu hình. **Không cấp quyền admin hoặc bỏ chiến lược kho** chỉ để cưỡng ép nạp. Phải kiểm product mapping, replication, view và customizing.

Nếu base UoM là chiếc nhưng một scanner truyền “25 carton” không có conversion, phép xác nhận 25 có thể không tương đương 25 chiếc. Cần **unit in message**, material conversion và quantity validation; tuy nhiên ca TM-08 có số lượng theo chiếc, **không tự gán quy đổi carton** cho dữ liệu gốc.

## 8. Handling Unit (HU): kiện hàng, nội dung và tính duy nhất

### 8.1. Cấu trúc HU cơ bản

**Handling unit** thường gồm thông tin **HU header** và các **HU stock items** hoặc packaging contents theo loại quy trình. Header nhận diện kiện và packing material/type (nếu sử dụng); item xác định product/batch, quantity/UoM và stock attributes. HU có thể chuyển giữa bin qua warehouse task; việc đổi bin **không tự tạo xuất/nhập kinh tế mới**.

~~~text
HU HEADER
  HU identification / external number
  Packaging material/type and allowed nesting/handling data
  Current warehouse/bin or process location
  Parent HU if nested, operational/blocked status

HU STOCK ITEMS
  Material/product: HH-08
  Batch: L8
  Quantity in base UoM: chiếc
  Stock type / owner / entitled party / availability group
  Delivery/order/reference as relevant
~~~

**Không mặc định** HU header chính là stock type; **stock item** mới mang các thuộc tính tồn tương ứng. Một HU có thể có nhiều stock items nếu cấu hình cho phép, vì vậy **1 HU không nhất thiết = 1 batch hoặc 1 dòng stock**.

### 8.2. Ba HU của ca chính

| HU | Khi xuất hiện | Vị trí ban đầu/đích đã được cấp | Quantity ban đầu | Quantity cuối ca |
|---|---|---|---:|---:|
| **HU-81** | GR-81 ngày 04/06 | **A01** | **60 chiếc** | **10 chiếc** |
| **HU-82** | GR-82 ngày 07/06 | **A02** | **40 chiếc** | **15 chiếc** |
| **HU-RT08** | RT-08 ngày 12/06 | **A02** | **5 chiếc hàng trả** | **5 chiếc** |

**Không thay HU-82 bằng HU-RT08** khi nhận hàng trả; đây là kiện khác dù cùng vật tư HH-08, batch L8, bin A02. Nếu việc picking 50/25 yêu cầu tháo kiện, split hoặc tạo HU xuất theo process thiết kế, phải giữ **HU source→destination lineage** và không để quantity xuất bị trừ hai lần. Thực hành chỉ cấp số kiện và lượng còn trong những HU trên; **không có mã HU outbound/tare material**, nên không tự bịa.

### 8.3. Quy tắc định danh và đóng gói

- Mã HU phải **duy nhất trong namespace do hệ thống áp dụng**, tra được với warehouse/process context.
- Nếu tạo HU theo external number, phải kiểm quy tắc số và duplicate detection; không dùng lại HU-RT08 cho lần return khác.
- HU type/packaging material và **bin capacity** phải tương thích; case không cấp cân nặng bao bì/giới hạn kích thước nên chưa kết luận chắc chắn từng HU vừa bin về mặt vật lý.
- **Nested HU** chỉ dùng nếu quy trình yêu cầu; không được tự tạo một kiện cha giả định bao cả ba HU.
- Hàng trả dù **đủ điều kiện bán** vẫn nên giữ source document reference **RT-08 / DL-82** và HU identity để truy vết.
- HU có thể được **tách, gộp, repack** qua nghiệp vụ được hỗ trợ; muốn gộp cần business approval và giữ batch/status/owner.

## 9. Thiết lập inbound: GR-81 và GR-82

### 9.1. Luồng chứng từ và warehouse tasks

~~~mermaid
flowchart TD
    A[PO-08 / inbound expectation] --> B[GR-81: 60 HH-08 batch L8]
    A --> C[GR-82: 40 HH-08 batch L8]
    B --> D[HU-81 at A01]
    C --> E[HU-82 at A02]
    D --> F[Putaway WT confirm and EWM stock]
    E --> F
    F --> G[ERP/IM goods receipt and reconciliation]
    G --> H[100 chiếc received, correct ownership and batch]
~~~

Trong hệ thống thật, thứ tự **ERP goods receipt, EWM delivery, putaway WT** phụ thuộc inbound process và integration. Sơ đồ chỉ thể hiện **liên kết phải đối chiếu**, không quy định GR luôn xảy ra sau putaway. Không tạo thêm một GR chỉ vì WT hoàn tất, và không coi warehouse task được confirm là đã phát sinh tài khoản phải trả.

### 9.2. Điều kiện đầu vào/đầu ra

| Check | GR-81 | GR-82 |
|---|---|---|
| Source reference | PO-08/receipt **GR-81** | PO-08/receipt **GR-82** |
| Ngày | **04/06/2026** | **07/06/2026** |
| Product / batch | HH-08 / L8 | HH-08 / L8 |
| Số nhận | **60 chiếc** | **40 chiếc** |
| HU | **HU-81** | **HU-82** |
| Target bin | **A01** | **A02** |
| Các kiểm tra SAP | Warehouse assignment, HU validity, bin capacity, putaway WT status, IM link | Tương tự; không nhầm 40 chiếc với outstanding PO ở thời điểm khác |

Thực hành còn ghi invoice **IV-81 = 6.000.000 đồng**, **IV-82 = 4.000.000 đồng**, tương ứng giá mua ban đầu **100.000 đồng/chiếc**. Invoice thuộc **MM/FI**, không phải thuộc tính của HU. Khi kiểm EWM chỉ dùng invoice để đối chiếu liên phân hệ; không tạo invoice bằng thao tác putaway.

### 9.3. Baseline sau hai đợt nhận, trước xuất

~~~text
Date: after GR-82, before DL-81 / DL-82
A01 / HU-81 / HH-08 L8 = 60 chiếc
A02 / HU-82 / HH-08 L8 = 40 chiếc
Total warehouse stock       = 100 chiếc
All subsequent tests reset to the appropriate snapshot.
~~~

Đây là baseline phù hợp cho các phép thử **tách HU-82 35/5** và pick 23/25. Không dùng snapshot cuối kỳ đã xuất 75/nhận trả 5 để chạy lại nhánh độc lập, vì như vậy nguồn tính sẽ khác.

## 10. Outbound: chọn bin, xác nhận picking và goods issue

### 10.1. Mạch nghiệp vụ cần đối chiếu

| Giai đoạn | Bản ghi/đối tượng cần kiểm | Không được đồng nhất |
|---|---|---|
| Sales order **SO-08** | Nhu cầu **75 chiếc HH-08** | Không phải 75 chiếc đã xuất kho |
| Outbound delivery **DL-81** | Yêu cầu giao **50 chiếc** | Không tự chứng minh WT đã confirm |
| Outbound delivery **DL-82** | Yêu cầu giao **25 chiếc** | Không tự chứng minh ERP đã nhận phiếu xuất cùng ngày |
| WT/WO picking | Từ bin/HU/source stock tới destination/picking status | Không phải luôn là Post Goods Issue (PGI) |
| Packing/loading | HU outbound, staging, shipment references nếu có | Không mặc định tạo thêm GR/GI |
| Goods issue | Chứng từ trừ stock IM, giao hàng, có thể phát sinh FI/COGS | Cần kiểm material/accounting document một lần |
| Transport | **FO-81**, **FO-82** theo tải xe/ngày giao | Freight order không tự thay thế delivery/PGI |

### 10.2. Diễn biến đúng của hai delivery

~~~text
Before picking:
  A01/HU-81 = 60
  A02/HU-82 = 40

DL-81, 10/06:
  Pick and ship 50 from A01
  A01/HU-81 remains = 60 - 50 = 10

DL-82, 11/06:
  Pick and ship 25 from A02
  A02/HU-82 remains = 40 - 25 = 15

After both deliveries, before RT-08:
  A01 = 10; A02 = 15; total = 25 chiếc
~~~

Một quy tắc picking có thể đề xuất A01 trước A02, nhưng **không thể suy FIFO/FEFO từ dữ kiện**: tình huống quy định chứng từ DL-81 lấy từ A01 rồi DL-82 lấy từ A02. Khi cấu hình stock removal strategy, kiểm vì sao quy tắc hệ thống **cho phép/đề xuất** các bin/HU đó, và nếu chọn tay thì phải có quyền/kiểm soát tương ứng.

### 10.3. Đừng trừ tồn hai lần giữa pick và PGI

Ví dụ DL-82 yêu cầu 25 chiếc:

- Warehouse task xác nhận **pick 25 chiếc** có thể chuyển stock từ source bin sang picking/staging stock **theo tiến trình EWM**; không nhất thiết là ngay lúc ấy IM đã hạch toán giảm 25.
- Khi **goods issue** được ghi đúng, stock doanh nghiệp giảm theo nghiệp vụ; việc kiểm tổng kho EWM phải xem stock đang ở đâu, task state và as-of.
- **Máy quét gửi lặp cùng tác vụ pick 25 chiếc**: phải nhận diện **cùng task/message/reference**, không tự chạy một lần pick mới khiến tồn bị trừ thêm 25.
- Nếu hệ thống trả thông báo đã confirm, cần lưu response và timestamp; không coi request gửi lại là một outbound mới.

**Nguyên tắc idempotency:** một sự kiện warehouse task xác nhận thành công phải có **một tác động nghiệp vụ được ghi nhận hợp lệ**. Kiểm task ID, warehouse request/item, message/event ID, LUW/commit status và monitor khi nghi timeout. Không giải quyết bằng cách post thủ công thêm goods issue.

## 11. Customer return RT-08: kiện mới và nguồn gốc hàng trả

Ngày **12/06**, khách hàng trả **5 chiếc HH-08, batch L8**, lấy từ **DL-82**, sau khi hàng đã giao. Hàng trả **đủ điều kiện bán** theo giả định bài tập. Warehouse nhận vào **HU-RT08**, đưa tới **A02**, giữ identity riêng với **HU-82**.

### 11.1. Phương trình sau return

~~~text
Stock after DL-81/DL-82 = 100 - 50 - 25 = 25 chiếc
Accepted return RT-08    = 5 chiếc
Ending stock             = 25 + 5 = 30 chiếc

A01 / HU-81   = 10 chiếc
A02 / HU-82   = 15 chiếc
A02 / HU-RT08 =  5 chiếc
A02 combined  = 15 + 5 = 20 chiếc
Total K01     = 10 + 20 = 30 chiếc
~~~

### 11.2. Các đối tượng cần kiểm

| Đối tượng | Kỳ vọng |
|---|---|
| **RT-08** | Có reference của return request và nguồn **DL-82**, không trở thành một sales shipment khác |
| **HU-RT08** | Kiện **mới**, nhận đúng 5 chiếc HH-08/L8 vào A02 |
| **HU-82** | Giữ **15 chiếc**, không tự tăng lên 20 do return |
| **Stock type** | Hàng trả **đủ điều kiện bán** sau xử lý được duyệt; nếu có QM step thì phải có chứng từ chuyển trạng thái hợp lệ |
| **Warehouse receipt/WT** | Return receipt và putaway được liên kết, không tạo trùng stock |
| **SD/FI** | Chứng từ giảm liên quan **CM-08 = 800.000 đồng** nếu đã đủ điều kiện sau nhận; không tự phát sinh credit memo lần hai |

### 11.3. Gửi lại RT-08

Tình huống quy định **gửi lại RT-08 với cùng mã** không tạo thêm kiện hoặc phiếu giảm thứ hai:

~~~text
First valid RT-08:
  +5 chiếc in HU-RT08
  Associated credit memo: CM-08 once, if issued

Duplicate RT-08 with same business/event reference:
  +0 new stock
  +0 new HU
  +0 additional CM-08 value

Correct ending warehouse stock remains = 30 chiếc
~~~

Nếu API/queue trả timeout, phải tra **delivery/return ID, HU ID, material document, confirmation và ERP posting** trước khi retry. **Không chỉ dựa vào dòng chữ “chưa có ACK”** để tạo thêm 5 chiếc. Khi đã có target document, bổ sung trạng thái phản hồi/tham chiếu, không replay thành giao dịch thứ hai.

## 12. Kiểm đếm cuối kỳ theo bin, HU, batch và trạng thái

### 12.1. Đối chiếu vật lý và số EWM

| Control bucket | Tồn trước xuất | Xuất | Hàng trả | Tồn cuối |
|---|---:|---:|---:|---:|
| **A01 / HU-81 / HH-08 / L8** | **60** | **50** | 0 | **10** |
| **A02 / HU-82 / HH-08 / L8** | **40** | **25** | 0 | **15** |
| **A02 / HU-RT08 / HH-08 / L8** | 0 | 0 | **5** | **5** |
| **Tổng** | **100** | **75** | **5** | **30** |

**Bộ khóa so sánh phù hợp:** warehouse ID thực, storage type, storage bin, product HH-08, batch L8, HU ID, stock type, owner/entitled-to-dispose, quantity in **chiếc**, thời điểm chốt và trạng thái task. Chỉ so **material HH-08 tổng 30** có thể che việc HU-RT08 mất 5 chiếc hoặc bị dồn vào HU-82.

### 12.2. Không kết luận tồn âm/thiếu khi task đang mở

Trong một nhánh kiểm kê **độc lập**, tình huống yêu cầu **đặt lại dữ liệu** và kiểm đếm khi warehouse task vẫn **open**. Trước khi duyệt chênh lệch:

1. Ghi **inventory cut-off timestamp kèm timezone** và snapshot EWM/IM liên quan.
2. Xác định stock **source bin, destination/staging, goods issue hoặc warehouse task đang mở/đang confirm**.
3. Đếm thật theo **HU, stock item, bin, batch, stock type**, tránh đếm cùng HU ở hai vị trí khi đang chuyển.
4. Truy task status, timestamps và interface queues để biết **stock ở đâu** tại cut-off.
5. Giải quyết task mở, tiếp tục đối chiếu theo quy trình kiểm kê có phê duyệt.
6. **Chỉ duyệt chênh lệch/adjustment sau khi giải thích được các task đang mở** và tuân thủ policy.

Một WT đã tạo nhưng chưa confirm không đồng nghĩa IM đã xuất hàng. Một WT confirmed có thể đang chờ outbound goods issue. Phải xác định **cơ chế stock status và posting stage cụ thể** của hệ thống, không lấy tổng “task planned” thay stock physically counted.

## 13. Nhánh độc lập 1: tách HU-82 thành hàng đạt và chờ kiểm

**Khôi phục dữ liệu trước picking**: HU-82 ở A02 có **40 chiếc HH-08/L8**. Thử **tách thành 35 chiếc đạt và 5 chiếc chờ kiểm**, giữ tổng tồn vật lý **40 chiếc**.

~~~text
HU-82 original stock     = 40 chiếc
Accepted/usable portion  = 35 chiếc
Pending inspection       =  5 chiếc
Physical total           = 35 + 5 = 40 chiếc
Lost/gained by split     = 0 chiếc
~~~

### 13.1. Thiết lập và ràng buộc cần kiểm

| Mục | Kiểm chứng |
|---|---|
| **HU handling** | Hệ thống có cho phép HU chứa nhiều stock items với hai stock types? Nếu không, phải **repack/split thành HU hợp lệ** qua quy trình được duyệt; mã HU mới **chưa được cấp trong case** |
| **Quality status** | 35 chiếc ở stock type/availability cho phép bán, 5 chiếc **không** được pick cho đơn thường khi chưa release |
| **Bin policy** | Nếu A02 không cho mixed stock hoặc HU/storage type không hỗ trợ, cần đích hợp lệ theo thiết kế |
| **Batch** | Cùng batch L8 trong dữ kiện; không tự tạo batch khác |
| **Quantity** | Tổng 40 trước/sau split; số khả dụng thực hành còn **35** |
| **GI/GR** | Split/repack nội bộ **không phải mua thêm 5 hoặc bán đi 5**; chỉ posting tình trạng kho phù hợp |

**Không kết luận** “HU-82 giữ nguyên HU ID cho cả hai phần” khi storage type/HU model có quy tắc không cho mixed stock, và cũng **không tự đặt HU ID mới** như dữ kiện cố định. Điều người kiểm chứng cần xác nhận là **lineage 40 → 35 + 5, khác stock type, không phát sinh thêm physical quantity**.

### 13.2. Tại sao không cộng nhánh này vào tồn cuối?

Nhánh **35 đạt + 5 chờ kiểm** thuộc snapshot **HU-82 có 40 chiếc** trước giao; **không** cộng 5 chiếc chờ kiểm vào **HU-RT08 5 chiếc trả lại** của ca chính. Đó là **hai tình huống độc lập** và nếu cộng sẽ đếm hai lần một nguồn dữ liệu khác nhau.

## 14. Nhánh độc lập 2: picking chỉ được 23/25 chiếc

Khôi phục baseline trước picking cho nhánh thử. Warehouse request/tác vụ yêu cầu **25 chiếc** nhưng picker **chỉ lấy được 23 chiếc**.

~~~text
Requested / planned to pick = 25 chiếc
Actual pick confirmed       = 23 chiếc
Open / shortage quantity    = 25 - 23 = 2 chiếc
~~~

Kỳ vọng:

- Xác nhận được đúng **23 chiếc** theo exception/partial-confirmation procedure hệ thống hỗ trợ.
- **2 chiếc** vẫn là phần cần xử lý, không tự tạo 2 chiếc hàng hoặc tự đánh dấu cả request hoàn tất.
- Nếu **2 chiếc** thực còn ở bin và cần pick bổ sung, tạo/xử lý task liên quan theo quy tắc; nếu **không khả dụng**, báo shortage, thay bin/source hoặc điều chỉnh delivery có phê duyệt.
- Không post goods issue cho đủ **25 chiếc** nếu chưa có đủ quantity picked/shipped theo policy.
- Nếu có stock ở staging, phải phân biệt 23 đã pick với 2 chưa pick, tránh xem cả 25 là hàng thực xuất.

Sự khác biệt ở đây là **open warehouse execution quantity 2 chiếc**, không phải một nghiệp vụ customer return. Không ghi RT-08 hoặc tăng HU-RT08 vì 2 chiếc còn mở.

## 15. Nhánh độc lập 3: đã pick 25, khách giảm còn 20 trước xuất

Khôi phục dữ liệu trước outbound. Tác vụ đã pick **25 chiếc** từ A02, nhưng **khách giảm lượng giao còn 20 chiếc trước goods issue**.

~~~text
Previously picked = 25 chiếc
Revised required shipment = 20 chiếc
Quantity to put back = 25 - 20 = 5 chiếc
Correct planned GI = 20 chiếc, not 25
~~~

Phải phân biệt:

1. **Đã pick** không đồng nghĩa **đã post GI**. Trong nhánh này thay đổi xảy ra **trước xuất**.
2. Điều chỉnh số lượng chứng từ outbound với authorization và warehouse task handling phù hợp.
3. **Trả 5 chiếc về A02** qua thao tác putback/WT được hệ thống hỗ trợ, bảo toàn material/batch/HU reference.
4. Chỉ post goods issue **20 chiếc** khi tất cả điều kiện giao hàng đạt.
5. Kiểm A02 stock và staging stock để đảm bảo không cùng đếm 5 chiếc ở cả hai nơi.

Nếu phát hiện **GI 25 đã post trước lúc khách đổi**, đây là **tình huống khác**, phải xử lý qua quy trình reversal/return được duyệt, không tự “trả bin” mà bỏ qua accounting/document trail. Không dùng **RT-08** của ca chính để hợp thức hóa thay đổi trước xuất.

## 16. Tích hợp EWM–ERP, vận tải và đối chiếu giá trị

### 16.1. Phiếu xuất DL-82 về ERP trễ

Tình huống **thuong-mai** ghi:

- DL-82 **xuất thực tế ngày 11/06/2026** và liên quan chuyến **FO-82**.
- **Phiếu xuất kho thuê ngoài của DL-82 tới ERP ngày 12/06**, **trước RT-08**.
- Phải dùng **ngày xuất thực 11/06** và **khóa chứng từ DL-82** để đối chiếu chuyến; **không tạo chuyến FO-82 hoặc GI khác** khi nhận thông điệp muộn.

Đây là ví dụ rất rõ về **hai đồng hồ thời gian**:

| Thời điểm | Dùng cho | Không được dùng nhầm |
|---|---|---|
| **11/06 – goods issue thực** | Chứng cứ giao hàng và ngày nghiệp vụ theo dữ kiện | Không thay bằng ngày ERP nhận message |
| **12/06 – ERP nhận phiếu xuất** | Độ trễ hệ thống/đối soát integration | Không chứng minh hàng xuất ngày 12/06 |
| **12/06 08:00 – lập AR-08** | Hóa đơn cho cả hai lần giao | Không phải một lần xuất kho EWM mới |
| **12/06 10:00 – nhận RT-08** | Bắt đầu ghi nhận khách trả 5 chiếc | Không cộng trả hàng vào chứng từ xuất DL-82 đã post |

Trong hệ thống thực tế, việc SAP có cho nhập lại **posting date** và xử lý **period control** phải được đánh giá theo cấu hình/kiểm soát. Không tự backdate hoặc tự post GI lần nữa khi chỉ cần xử lý một message muộn. Ghi audit của actual event timestamp và receiving timestamp riêng.

### 16.2. Đối chiếu vận tải bằng kg, không nhầm trọng lượng HU

Tình huống cho **1 chiếc HH-08 = 1 kg**. Vì vậy **trọng lượng hàng hóa** tương ứng:

~~~text
FO-81 / DL-81 = 50 chiếc × 1 kg = 50 kg
FO-82 / DL-82 = 25 chiếc × 1 kg = 25 kg
Truck maximum = 50 kg of load in practice
FO-81 fits at exactly 50 kg.
FO-82 fits at 25 kg.
~~~

Không cộng hai chuyến vào một xe cùng lúc nếu tổng **75 kg > 50 kg**. **Gross HU weight** có thể bao gồm bao bì; vì case không cấp packing-material tare weights, **không kết luận gross-weight fit** trong SAP chỉ từ phép tính 1 kg/chiếc. Với nhánh riêng có **hai đơn 30 kg + 25 kg**, tổng **55 kg > 50 kg**, phải giữ **25 kg chờ phân công** nếu nhà vận tải không nhận chuyến thứ hai. Đây là kiểm tra liên quan **TM/loading**, không thay đổi cấu hình bin hay số HH-08 của ca chính.

### 16.3. Đối chiếu giá trị kho với MM/FI sau phân bổ cước mua

Trong **ca chính**: 100 chiếc mua giá **100.000 đồng/chiếc**, cước mua **1.000.000 đồng** phân bổ đều cho **toàn bộ 100 chiếc**, kể cả hàng đã bán. Giá trị phân bổ mỗi chiếc:

~~~text
Purchase unit cost                = 100.000 đồng/chiếc
Inbound freight allocation       = 1.000.000 / 100
                                 = 10.000 đồng/chiếc
Simplified inventory unit value  = 110.000 đồng/chiếc
Ending physical stock            = 30 chiếc
Ending inventory value           = 30 × 110.000
                                 = 3.300.000 đồng

Net issued quantity              = 75 shipped - 5 returned = 70 chiếc
Simplified cost of goods sold    = 70 × 110.000
                                 = 7.700.000 đồng
Inventory + COGS                 = 3.300.000 + 7.700.000
                                 = 11.000.000 đồng
Total purchase + inbound freight = 10.000.000 + 1.000.000
                                 = 11.000.000 đồng
~~~

Đây là **giả định tính giá của đề bài**, không phải công thức EWM tự tính khi tạo warehouse product, storage type hay HU. Phải kiểm **valuation trong MM/FI** với price control, landed-cost postings, account determination và return cost treatment thực tế. **Cước giao cho khách** được ghi riêng vào **chi phí bán hàng**, không cộng vào **giá nhập HH-08**.

### 16.4. Hai lớp chứng từ phải khớp

| Lớp | Số/đối tượng | Người kiểm chứng |
|---|---|---|
| **EWM physical/bin/HU** | 30 chiếc cuối kỳ theo 3 HU | Warehouse operator/functional |
| **ERP IM material stock** | 30 chiếc HH-08/L8 theo plant/storage location cùng phạm vi và thời điểm | MM/EWM integration |
| **SD delivery/returns** | Giao **75**, khách trả **5** | SD/Logistics |
| **FI inventory/COGS** | **3.300.000** tồn, **7.700.000** giá vốn thuần theo giả định | FI/CO/MM valuation |
| **Transport** | FO-81 50 kg, FO-82 25 kg, ngày xuất 10/06 và 11/06 | TM/3PL |

**Một số khớp không thay thế kiểm tra khác.** IM tổng 30 có thể đúng nhưng stock nằm sai HU/bin; FI tồn 3,3 triệu có thể khớp trong khi lệnh pick bị confirm lặp hoặc stock bị đặt nhầm vùng.

## 17. Quyền, kiểm soát dữ liệu và thay đổi cấu hình

### 17.1. Những vai trò cần phân nhiệm

| Nhiệm vụ | Kiểm soát |
|---|---|
| Thiết lập warehouse/storage type | Người có quyền customizing, transport approval |
| Tạo/sửa bin master | Warehouse master-data role, lịch sử đổi location/capacity |
| Duy trì warehouse product HH-08 | Người phụ trách master data, kiểm tra giá trị trước/sau |
| Đăng ký/cập nhật HU và repacking | Warehouse operator, scanner/user ID, validation |
| Confirm warehouse tasks | Operator được giao WO/WT, idempotency và log |
| Điều chỉnh kiểm kê | Người đếm tách khỏi người duyệt chênh lệch khi policy yêu cầu |
| Post goods issue/return | Quy trình có kiểm soát giữa EWM, SD/MM và FI |
| Xử lý interface errors | Integration/support theo quyền, không replay mù |

**Không gỡ quyền hoặc hạ validation** chỉ để cho một task sai được confirm. Khi một user thấy stock khác user khác, cần kiểm **warehouse authorizations, bin/activity area access, stock ownership, saved filters và session** trước khi kết luận mất hàng.

### 17.2. Những thay đổi phải có regression tests

- Chuyển A01/A02 sang **storage type khác** hoặc đổi search sequence.
- Bật/tắt HU requirement, mixed storage, capacity check hoặc stock type restrictions.
- Đổi warehouse product control indicators của HH-08.
- Thay source bin selection cho outbound DL-81/DL-82.
- Đổi HU numbering, pack/unpack hoặc repack process.
- Thay liên kết plant/storage location/warehouse hay tích hợp 3PL.
- Sửa duplicate-message handling của RF/scanner hoặc return interfaces.

Sau mỗi thay đổi, chạy **GR → putaway → pick → GI → return → stock reconciliation** trên dữ liệu kiểm thử trước khi áp dụng sản xuất.

## 18. Bảng chẩn đoán lỗi theo tầng

| Triệu chứng | Tầng nghi vấn | Bằng chứng cần thu |
|---|---|---|
| HU-81 không putaway được A01 | Storage type/bin assignment, capacity, HU type | Warehouse ID, bin master, WT error |
| HU-82 vào A01 thay vì A02 | Putaway search sequence hoặc manual bin selection | Warehouse product, WPT, destination WT, approval |
| A02 không cho hai HU cuối kỳ | Mixed storage, bin capacity hoặc HU restriction | Bin/storage type rule, HU-82/HU-RT08 physical position |
| HH-08 có stock nhưng không pick được | Stock type, warehouse product, authorization, HU/block | Stock item, batch L8, removal strategy, picker role |
| DL-82 pick 25 nhưng còn hiển thị 25 ở staging | Task state / cross-bin counting | Source/destination WT, confirmed and open quantities |
| Máy quét xác nhận DL-82 lần hai và stock giảm tiếp | Duplicate event không idempotent | WT key, event ID, business posting trace |
| Return RT-08 tạo 2 HU-RT08 hoặc 10 chiếc | Return event replay/duplicate object creation | Return key, HU creation log, material documents |
| EWM 30 chiếc, ERP IM chỉ 25 | RT-08 inbound chưa sync/post hoặc khác as-of | Goods movement/queue, ERP event timestamp, stock statuses |
| ERP ghi DL-82 ngày 12/06 | Đến muộn của phiếu xuất 11/06 | Actual GI date, event time, ERP receive time, period controls |
| HU-82 40 chiếc mà 5 chiếc chờ kiểm vẫn pick được | Sai stock type/availability hoặc mixed-stock control | QM status, HU stock items, picking eligibility |
| Pick 23/25 nhưng delivery đóng đủ 25 | Partial confirmation/shortage handling | WT confirmed 23, open 2, delivery/PGI state |
| Khách giảm 25→20 nhưng không trả 5 | Putback chưa confirm hoặc GI đã post | Warehouse tasks, physical bin/staging, delivery state |
| Kết quả kiểm kê mất 5 khi task open | Cut-off/stock đang di chuyển | Physical HU location, open WT, source/target snapshots |
| EWM 30 đúng nhưng FI giá trị không phải 3,3 triệu | MM valuation, landed cost, return price | GR/IV/freight postings, price control, FI material document |

**Thứ tự điều tra:** organizational mapping → storage type/bin/warehouse product → HU stock item → warehouse request/WT state → delivery/GR/PGI/RT → ERP IM snapshot → FI/MM valuation. Không tự tạo goods movement điều chỉnh để “ép” khớp một báo cáo khi chưa xác định mismatch.

## 19. Quy trình triển khai và nghiệm thu EWM

~~~mermaid
flowchart TD
    A[Confirm TM01, K01 and ERP plant/sloc mapping] --> B[Configure EWM warehouse and storage type rules]
    B --> C[Create and validate A01, A02 bins]
    C --> D[Extend HH-08 warehouse product and packaging controls]
    D --> E[Dry-run GR-81 60 / HU-81 / A01]
    E --> F[Dry-run GR-82 40 / HU-82 / A02]
    F --> G[Pick DL-81 50 and DL-82 25]
    G --> H[Post/check GI and prevent duplicate pick]
    H --> I[Accept RT-08 5 into HU-RT08 at A02]
    I --> J[Reconcile HU/bin/batch stock 10+15+5=30]
    J --> K[Reconcile IM, SD, MM/FI and transport timestamps]
    K --> L{All mandatory controls PASS?}
    L -->|Không| M[Fix correct layer, re-run independent QA branch]
    M --> J
    L -->|Có| N[Business sign-off and controlled deployment]
~~~

### 19.1. Preflight trước cấu hình

1. Có diagram **company code, plant, storage location, warehouse number** được chủ quy trình ký duyệt.
2. Định nghĩa **storage type roles**, putaway/removal strategy, HU handling, mixed storage, capacity, stock types.
3. Xác nhận **A01/A02** là những bin hợp lệ trong storage types thật, có khả năng chứa các HU cần thiết.
4. **HH-08** có product/warehouse product data, batch management L8 và base UoM **chiếc**.
5. Có cơ chế tạo/đọc lại HU theo unique IDs, record source→target khi repack/split.
6. Có inbound/outbound/return delivery integration và duplicate-event control; user authorization đủ và không quá rộng.
7. Kế hoạch kiểm inventory có cut-off, xử lý WT chưa confirm và nguyên tắc FI/MM/SD reconciliation.

### 19.2. Nghiệm thu sau cấu hình

1. Truy được **GR-81 60/HU-81/A01** và **GR-82 40/HU-82/A02** sau putaway.
2. Truy được **DL-81 50 từ A01** và **DL-82 25 từ A02** với WT, delivery và goods issue không bị trùng.
3. Truy được **RT-08 5 từ DL-82 vào HU-RT08/A02**, không tạo thêm object khi retry.
4. Xác nhận **A01 10**, **A02 15+5=20**, tổng **30 chiếc HH-08/L8** cuối ca chính.
5. So stock by **HU, bin, batch, stock type và owner**, không chỉ tổng material.
6. Đối chiếu ERP IM, FI inventory/COGS và SD delivered/returned cùng cutoff.
7. Chạy lại **ba phép thử riêng** split 35/5, pick 23/25, pick 25 đổi giao 20; **reset baseline** sau từng nhánh.
8. Kiểm duplicate scanner, duplicate RT-08 và open WT physical inventory test.
9. Lưu expected vs actual, root cause, approval, logs và sign-off trước triển khai.

## 20. Bộ ca kiểm thử chức năng

Mỗi ca ghi **environment/client, warehouse number thực, product/batch/stock type, bin/HU, WT/delivery reference, before/after quantity và kết quả**. Khi kiểm thử nhánh lỗi, khôi phục snapshot phù hợp; không post chứng từ thực trên production chỉ để chứng minh một lỗi.

| Test ID | Dữ kiện/tác vụ | Kỳ vọng |
|---|---|---|
| **TC01** | Kiểm sơ đồ TM01/K01 | Có ERP plant/sloc ↔ EWM warehouse thực được xác nhận; không tự đoán K01 là SAP warehouse ID |
| **TC02** | Kiểm storage types | Vai trò, putaway/removal, HU requirement, capacity và stock type constraints có thiết kế/approval |
| **TC03** | Tra bin A01 và A02 | Đúng warehouse/storage type, bin master không bị blocked |
| **TC04** | Kiểm khả năng cùng bin A02 chứa HU-82 và HU-RT08 | Phù hợp mixed-storage/HU/capacity rule; nếu không phải thiết kế lại, không ép tồn |
| **TC05** | Tra warehouse product HH-08 | Có warehouse-specific controls đúng, không nhầm với stock record |
| **TC06** | Kiểm material HH-08 | UoM chiếc, batch L8 và organizational assignment đúng |
| **TC07** | Tra HU-81/HU-82 | HU IDs duy nhất, product/batch/stock items truy được |
| **TC08** | GR-81 ngày 04/06 | Nhận **60** HH-08/L8 trong **HU-81 tại A01** |
| **TC09** | GR-82 ngày 07/06 | Nhận **40** HH-08/L8 trong **HU-82 tại A02** |
| **TC10** | Sau GR-82, trước xuất | **A01 60 + A02 40 = 100 chiếc** |
| **TC11** | DL-81 ngày 10/06 | Pick/ship **50 từ A01**, HU-81 còn **10** |
| **TC12** | DL-82 ngày 11/06 | Pick/ship **25 từ A02**, HU-82 còn **15** |
| **TC13** | Máy quét gửi lại cùng task pick 25 của DL-82 | Không confirm thêm 25; chỉ một business event có hiệu lực |
| **TC14** | Sau hai delivery trước return | Warehouse physical balance = **25 chiếc** (10+15) |
| **TC15** | RT-08 ngày 12/06 | Return **5** L8 từ DL-82 vào **HU-RT08/A02** |
| **TC16** | Gửi lại RT-08 với cùng reference | Không thêm HU, không nhập thêm 5, không CM-08 lần hai |
| **TC17** | Cuối ca chính | HU-81 **10**, HU-82 **15**, HU-RT08 **5**, tổng **30** |
| **TC18** | Kiểm kết quả theo bin | A01 **10**, A02 **20** (15+5), không gộp 2 HU |
| **TC19** | Kiểm theo batch L8 | Tổng **30 chiếc**, owner/stock type và status đúng |
| **TC20** | Nhánh split HU-82 trước picking | **35 đạt + 5 chờ kiểm = 40**, không tăng/giảm physical |
| **TC21** | Nhánh split: cố pick 5 chờ kiểm | Không cho pick như hàng khả dụng cho đến QM release hợp lệ |
| **TC22** | Split HU cần đóng gói riêng | Có repack/new-HU reference khi hệ thống yêu cầu; không bịa mã trước |
| **TC23** | Partial pick 23 trên yêu cầu 25 | **23 confirmed / 2 open**, không tự đóng delivery đủ 25 |
| **TC24** | Pick đủ 25, sau đó giảm giao xuống 20 trước GI | **5 put back A02**, chỉ GI **20** nếu đủ điều kiện |
| **TC25** | Nhánh GI 25 đã post trước khi đổi giao | Chuyển quy trình reversal/return chính thức; không giả định putback đơn thuần |
| **TC26** | Kiểm kê khi WT còn open | Ghi as-of, source/destination WT và physical HU; không vội duyệt difference |
| **TC27** | Phiếu xuất DL-82 gửi ERP ngày 12/06 | Sử dụng actual dispatch **11/06** trong bằng chứng, một DL-82, không tạo FO mới |
| **TC28** | AR-08 12/06 08:00 và RT-08 10:00 | Chronology đúng, return sau invoice và không tạo shipping mới |
| **TC29** | Trọng lượng HH-08 1kg/chiếc | FO-81 **50 kg**, FO-82 **25 kg** hàng hóa, không tự tính gross HU tare |
| **TC30** | Xe max 50kg, nhánh độc lập 30+25kg | 55kg > 50kg; không xếp hai đơn cùng xe; 25kg pending khi không có chuyến thứ hai |
| **TC31** | Cước mua 1m phân bổ 100 chiếc | **10.000/chiếc**, giá giản lược **110.000/chiếc** |
| **TC32** | Cuối kỳ 30 chiếc theo giả định valuation | Inventory **3.300.000 đồng**, không tính cước giao khách vào stock |
| **TC33** | Net sold 75–5 = 70 chiếc | COGS giản lược **7.700.000 đồng** |
| **TC34** | Xác nhận WT nhưng stock ở staging/ERP chưa PGI | Phân biệt EWM task move vs IM stock decrease và thời điểm |
| **TC35** | User sửa warehouse product/bin strategy | Có approval, change log, test GR→pick→return, không tự cấp quyền rộng |
| **TC36** | IM tổng 30 nhưng HU-RT08 mất reference | FAIL truy vết HU dù tổng material trùng; tìm WT/return mapping |

### 20.1. Mẫu bằng chứng cho test case

~~~text
TEST_ID / PRACTICE_CONTEXT_ID: thuong-mai
System, client, EWM deployment, user/role:
Company/plant/storage location and actual warehouse mapping:
Warehouse number / storage type / bin / activity area:
Product HH-08 / batch L8 / UoM chiếc:
Warehouse product data and controls:
HU ID, packaging material, stock items, owner, stock type:
Source delivery/return/GR reference and date:
Warehouse request / WT / WO and confirmation status:
ERP IM/material document, actual GI date, integration timestamp:
Baseline stock by bin and HU:
Task/return quantity before and after:
Idempotency/event ID, duplicate detection:
Physical count cut-off and pending tasks if relevant:
Expected vs actual and signed difference:
MM/FI/SD/TM reconciliation, approval and retest:
Evidence location/redaction, reviewer sign-off:
~~~

## 21. Bài thực hành theo ngữ cảnh thuong-mai

Các đề **độc lập**. Đọc đề rồi tự tính trước khi xem đáp án; khi một nhánh yêu cầu **reset**, quay về snapshot được chỉ định. Không cộng số lượng của nhánh split/partial pick/truck capacity vào ca chính.

### Đề A – Thiết lập sơ đồ kho

Doanh nghiệp có tên công ty **TM01**, mô hình kho **K01**, vật tư **HH-08**, batch **L8**, hai vị trí được ghi là **A01** và **A02**. Hồ sơ đề nghị tạo ngay storage type **A01** và gọi K01 là warehouse number SAP.

**Yêu cầu:** chỉ ra ít nhất năm thông tin phải tra trước khi ký thiết kế; giải thích vì sao không được suy **A01 là storage type**, và vai trò warehouse product trong mô hình.

### Đề B – Tồn cuối theo HU

Tồn đầu 0. GR-81 nhận **60 chiếc** HH-08/L8 vào HU-81/A01, GR-82 nhận **40 chiếc** vào HU-82/A02. DL-81 lấy **50** từ A01; DL-82 lấy **25** từ A02. RT-08 trả **5** từ DL-82 vào kiện **HU-RT08/A02**.

**Yêu cầu:** tính lượng cuối theo từng HU, từng bin và tổng kho; làm rõ vì sao không được cộng hàng trả vào HU-82.

### Đề C – Hai thông điệp bị gửi lại

Trong ca chính, máy quét gửi lại cùng WT lấy **25 chiếc** của DL-82. Sau đó hệ thống nhận lại cùng **RT-08** trả **5 chiếc**, giữ nguyên reference.

**Yêu cầu:** mỗi message gửi lại phải làm thay đổi stock bao nhiêu? Nêu khóa và chứng từ phải kiểm trước khi retry.

### Đề D – Tách HU theo chất lượng

**Reset tới snapshot sau GR-82, trước picking**. HU-82 đang chứa **40 chiếc**. Tách thành **35 chiếc đạt + 5 chiếc chờ kiểm**, tổng vật lý vẫn 40. Giả định chưa QM release phần 5.

**Yêu cầu:** nêu tổng physical, tổng available, phần không được pick, và hai điều kiện cấu hình HU/bin cần kiểm khi phân tách.

### Đề E – Picking thiếu

Một yêu cầu độc lập là **25 chiếc**, picker xác nhận thực được **23 chiếc**, không có nghiệp vụ xuất khác.

**Yêu cầu:** tính phần còn mở, nêu trạng thái delivery/tác vụ phù hợp; có được post GI đủ 25 không?

### Đề F – Đã pick rồi giảm giao

Một yêu cầu độc lập đã **pick 25 chiếc** từ A02. Trước khi post GI, khách giảm còn **20 chiếc**.

**Yêu cầu:** tính lượng putback về A02, lượng có thể xuất sau điều chỉnh và vì sao tình huống này không phải RT-08.

### Đề G – Đối chiếu giá trị cuối kỳ

Trong **ca chính**, 100 chiếc mua giá **100.000 đồng/chiếc**, cước mua **1.000.000 đồng** phân bổ đều, 75 chiếc giao và 5 chiếc trả đủ điều kiện bán. Bỏ qua thuế/discount/FX theo dữ kiện.

**Yêu cầu:** tính giá sau phân bổ, tồn cuối, tồn trị giá và COGS thuần; phân biệt nơi kiểm số **EWM**, **MM** và **FI**.

### Đề H – Kiểm kê và chứng từ gửi muộn

Một WT đang open tại thời điểm kiểm kê. Ngoài ra DL-82 xuất thực ngày **11/06**, chứng từ gửi về ERP ngày **12/06** trước RT-08.

**Yêu cầu:** nêu các timestamp/trạng thái phải giữ để không coi stock đang di chuyển là thiếu, và vì sao không lập thêm FO-82 hay GI khi nhận message trễ.

## 22. Đáp án tự đối chiếu

| Đề | Kết quả/điều kiện đúng | Điểm cần chú ý |
|---|---|---|
| **A** | Cần ERP company/plant/sloc, warehouse number thực, storage type codes, bin masters A01/A02, HU/packing controls, warehouse product HH-08 và strategy | **A01/A02 là vị trí theo case**, không là storage type đã được xác nhận; warehouse product không phải tồn |
| **B – HU** | HU-81 **60−50=10**; HU-82 **40−25=15**; HU-RT08 **5** | Giữ riêng identity để truy RT-08, không gộp tự động cùng batch |
| **B – bin** | A01 **10**; A02 **15+5=20**; tổng K01 **30 chiếc** | **100 nhận−75 giao+5 trả=30** |
| **C** | Duplicate scanner pick 25 **không trừ thêm**; duplicate RT-08 **không tăng thêm** | Mỗi message replay có **delta quantity = 0**; kiểm WT ID, event ID, delivery/RT key, HU và documents |
| **D** | Physical **40**, available **35**, pending QM **5** | Kiểm mixed-stock/HU content và bin constraints; nếu cần repack phải có HU lineage hợp lệ |
| **E** | **25−23=2 chiếc còn mở** | Partial confirm 23, còn 2 pending/exception, không tự post GI đủ 25 |
| **F** | **25−20=5 chiếc putback A02**, GI mục tiêu **20 chiếc** | Trước GI nên là putback/correct delivery; không coi là customer return |
| **G – giá** | **100.000 + 1.000.000/100 = 110.000 đồng/chiếc** | Là giả định valuation học tập, không phải thuộc tính HU |
| **G – tồn** | **30 chiếc × 110.000 = 3.300.000 đồng** | EWM kiểm lượng/HU/bin, MM kiểm material valuation, FI kiểm inventory G/L |
| **G – COGS** | **(75−5) × 110.000 = 7.700.000 đồng** | Cước giao khách không nằm trong cost nhập kho |
| **H** | Ghi inventory cut-off, WT open/confirmed, source/destination stock, GI actual 11/06, ERP receipt 12/06 | Message đến trễ phải được match cùng DL-82/FO-82, không phát sinh outbound thứ hai |

Một đáp án chỉ đưa tổng **30 chiếc** nhưng không xác định được **10 HU-81/A01, 15 HU-82/A02 và 5 HU-RT08/A02** là **chưa hoàn thành kiểm chứng EWM**. Cũng không thể kết luận bin/HU có capacity hợp lệ khi case chưa cấp kích thước, loại bao bì và sức chứa.

## 23. Checklist nghiệm thu và ghi nhớ

| Câu hỏi nghiệm thu | PASS khi |
|---|---|
| Organizational mapping đúng? | TM01/K01 được nối với company code/plant/sloc/warehouse number SAP **đã tra và duyệt** |
| Storage type được thiết kế đúng? | Có putaway/removal, HU, mixed storage, bin capacity/stock type rules rõ ràng |
| Storage bins hợp lệ? | A01/A02 nằm trong đúng warehouse/storage type, không bị block và chứa đúng HU theo điều kiện |
| Warehouse product đầy đủ? | HH-08 có dữ liệu warehouse-specific phù hợp, không nhầm stock quantities |
| HU có truy xuất? | HU-81, HU-82, HU-RT08 riêng, stock item HH-08/L8 và references đúng |
| Inbound đúng? | GR-81 60/A01, GR-82 40/A02; không tạo stock trùng khi xử lý task |
| Outbound đúng? | DL-81 50/A01, DL-82 25/A02, không duplicate pick/PGI |
| Return đúng? | RT-08 một lần 5 chiếc vào HU-RT08/A02, không tạo HU/CM-08 thứ hai khi replay |
| Tồn cuối đúng? | HU-81 10, HU-82 15, HU-RT08 5; **K01 tổng 30 chiếc** |
| Các ca lỗi riêng được thử? | Split 35/5, partial pick 23/25, putback 25→20, kiểm kê với task open |
| Hệ thống đồng bộ đúng? | EWM by-bin/HU khớp ERP IM và chứng từ SD/MM/FI theo cùng cut-off |
| Đồng hồ nghiệp vụ đúng? | DL-82 xuất thực 11/06, ERP nhận message 12/06; không làm sai ngày xuất |
| Có nghiệm thu giá trị? | MM/FI tồn cuối 3.300.000 đồng theo giả định sau phân bổ cước mua |
| Có an toàn và audit? | Quyền phù hợp, config changes có phê duyệt, event IDs và before/after logs |

**Ghi nhớ:**

- **Warehouse number, storage type, storage bin, warehouse product và HU là năm loại đối tượng khác nhau.** Thiết lập bin không tạo stock; mở rộng warehouse product không làm thay đổi tồn.
- **A01/A02 là vị trí, không được tự ghi thành storage types**; **K01** là mã kho nghiệp vụ, cần đối chiếu với warehouse number thật.
- **HU phải giữ danh tính riêng**: sau nhận/giao/trả, HU-81 **10**, HU-82 **15**, HU-RT08 **5**, tổng **30 chiếc HH-08/L8**.
- **WT confirmed không phải lúc nào cũng là ERP PGI**. Khi máy quét hoặc return message gửi lặp, phải đối chiếu **business key/event ID** và không tạo giao dịch thứ hai.
- **Nhánh 35 đạt + 5 chờ kiểm**, pick **23/25**, putback **5** và kiểm kê WT đang open là **các bài thử độc lập**; không cộng số của chúng vào ca chính.
- **EWM xác nhận vị trí/kiện/lượng; MM–FI xác nhận định giá và bút toán; SD/TM xác nhận delivery/return/transport.** Một tổng số đúng không thay thế kiểm chứng toàn bộ chứng từ và trạng thái.
- Với **SAP_FUNCTIONAL**, hồ sơ đạt phải truy được **organization mapping → storage type/bin/product → HU/WT → inbound/outbound/return → IM/FI** cùng timestamp, quyền và phép đối chiếu rõ ràng.
