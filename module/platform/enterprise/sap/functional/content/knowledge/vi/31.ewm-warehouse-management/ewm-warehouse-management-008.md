# Theo dõi tác vụ bị treo trong Warehouse Monitor và xác định bước cần xác nhận lại

## 1. Bối cảnh: “tác vụ bị treo” không đồng nghĩa “chưa làm”

Trong SAP Extended Warehouse Management (**SAP EWM**), một **warehouse task (WT)** có thể còn **Open** dù nhân viên đã cầm hàng khỏi vị trí; cũng có thể đã **Confirmed** nhưng **outbound delivery order (ODO)** vẫn chưa đủ điều kiện **Post Goods Issue (PGI)**, hoặc PGI đã thực hiện ở EWM nhưng ERP chưa nhận được cập nhật. Ba tình huống này có cùng lời phàn nàn “kho vẫn treo” nhưng **bước cần xác nhận/xử lý hoàn toàn khác nhau**.

Bài thuộc chương **Quản lý kho SAP EWM** của mô-đun **SAP_FUNCTIONAL**. Phạm vi năng lực bao gồm kiểm chứng nghiệp vụ và đối chiếu tài liệu giữa kho, mua hàng, bán hàng, logistics và kế toán. Mục tiêu là xây chuỗi bằng chứng **warehouse request → warehouse task/warehouse order → vị trí/HU → xác nhận vật lý → delivery/PGI → ERP**, rồi quyết định **có phải xác nhận WT, tạo WT phần còn thiếu, chuyển bước packing/loading, post GI, hay xử lý thông điệp tích hợp**.

Dữ liệu bài học lấy từ **tình huống thực hành `thuong-mai`**, nhánh **“Kho và vận tải”** của công ty `TM01`, kho `K01`, tháng **06/2026**, giờ Việt Nam. Nhánh thanh toán `PAY-08`, credit check và giao dịch nội bộ `IC-08` **không được cộng số liệu** vào tồn kho `HH-08`. Mã EWM warehouse number, WT/WO, RF message ID và queue ID **chưa được cung cấp**: khi thực hành trên SAP phải lấy số thực, không tự coi `K01` là technical warehouse number.

### Kết quả học tập

Sau bài học, người học có thể:

1. Dùng **`/SCWM/MON` – Warehouse Management Monitor** lọc WT/WO theo warehouse, trạng thái, delivery, resource, material, HU, source/destination bin và thời gian.
2. Phân biệt **WT Open**, **WT Confirmed**, **WT Canceled**, **warehouse order (WO)** và các trạng thái **picking, packing, loading, GI** trên ODO.
3. Xác định một **RF confirmation gửi lặp** có làm sinh thêm movement hay không; xử lý bằng **đối chiếu cùng WT/document reference**, không bấm Confirm lần hai.
4. Giải quyết việc **chỉ lấy 23/25 chiếc**, còn **2 chiếc chưa hoàn thành**, bằng residual WT hoặc điều chỉnh lượng giao được duyệt.
5. Xử lý **lấy đủ 25 nhưng khách giảm còn 20 trước PGI** bằng putback/cancel picking hợp lệ cho **5 chiếc**; phân biệt với **khách trả 5 chiếc sau PGI** (`RT-08`).
6. Tách **35 chiếc khả dụng + 5 chiếc chờ kiểm** tại HU nguồn, tránh xác nhận pick từ hàng không được phép.
7. Điều tra tồn kiểm kê khi WT đang mở và thông điệp **DL-82 đến ERP chậm 23 giờ**, xác định đúng mốc vật lý và kế toán.

**Giới hạn:** SAP GUI có `/SCWM/MON`, `/SCWM/PRDO`, `/SCWM/PRDI` và `/SCWM/TO_CONF` ở nhiều hệ EWM on-premise/private edition; S/4HANA Cloud và các release có ứng dụng tương đương. Tên node monitor tùy **monitor profile** và cấu hình warehouse. Các ví dụ về exception code, cách tự tạo residual WT, packing hoặc PGI phải xác nhận theo **warehouse process type, exception handling và process-oriented storage control** của tenant. Nội dung dưới đây là **quy trình điều tra/đề bài**, không phải hướng dẫn thao tác phá dữ liệu production.

## 2. Dữ kiện kho K01 và điều cần bảo toàn

### 2.1. Nhật ký của nhánh EWM

Trong ca chính, hàng `HH-08` được quản lý theo **chiếc**, tất cả cùng **lô `L8`**. Tồn đầu bằng 0, không cho phép tự tạo hàng hay trừ hai lần vì quét lặp.

| Ngày | Tài liệu nghiệp vụ | Diễn biến được cung cấp | Liên kết EWM cần tìm |
|---|---|---|---|
| **04/06** | `GR-81` | Nhập **60 chiếc** `HH-08/L8` vào `HU-81`, vị trí `A01` | Inbound delivery/GR, putaway WT, HU/bin stock. |
| **07/06** | `GR-82` | Nhập thêm **40 chiếc** cùng lô vào `HU-82`, vị trí `A02` | Inbound GR/putaway và stock category. |
| **10/06** | `DL-81` | Giao **50 chiếc** từ `A01` | ODO, picking WT/WO, staging/PGI và giao hàng. |
| **11/06** | `DL-82` | Giao **25 chiếc** từ `A02`; **scanner gửi lại cùng tác vụ picking** | Kiểm đã confirm một WT hay có WT/stock posting trùng. |
| **12/06** | `AR-08` | Lập hóa đơn **12.000.000 đồng** cho hai lần giao, lúc **08:00** | FI/SD theo phạm vi hậu kiểm; **không phải WT**. |
| **12/06** | `RT-08` | Khách trả **5 chiếc từ DL-82** lúc **10:00**, nhập kiện mới `HU-RT08` tại `A02` | Returns inbound GR/putaway, HU mới, reference DL-82. |
| **15/06** | `IN-08` | Cước mua 1.000.000 đồng được phân bổ cho cả **100 chiếc** | Giá trị tồn sau phân bổ; không làm tăng số lượng/WT. |

**Không tự đặt thời điểm xác nhận picking** nếu ca chỉ cung cấp **ngày giao** và giờ **xe rời kho/ERP nhận thông điệp**. RF event time, WT creation time và WT confirmation time cần lấy từ monitor/log thực tế.

### 2.2. Số lượng đích của ca chính

```text
Đã nhận:          60 + 40 = 100 chiếc
Đã giao:          50 + 25 = 75 chiếc
Khách trả:                     5 chiếc
Tồn cuối:         100 - 75 + 5 = 30 chiếc

HU-81 tại A01:    60 - 50     = 10 chiếc
HU-82 tại A02:    40 - 25     = 15 chiếc
HU-RT08 tại A02:  nhập trả    =  5 chiếc
                                  --------
Tổng tồn cuối:                30 chiếc
```

| HU | Bin | Lô | Tồn cuối theo ca chính | Vai trò |
|---|---|---|---:|---|
| `HU-81` | `A01` | `L8` | **10 chiếc** | Phần còn lại sau `DL-81`. |
| `HU-82` | `A02` | `L8` | **15 chiếc** | Phần còn lại sau `DL-82`. |
| `HU-RT08` | `A02` | `L8` | **5 chiếc** | Hàng khách trả, **kiện riêng**. |
| **Tổng** | | | **30 chiếc** | Không tăng vì quét lại WT hoặc gửi lại RT. |

Đây là **tồn sau khi các nghiệp vụ GI và customer-return GR đúng đã hoàn tất**. Ở một snapshot **trước PGI**, hàng đã nhặt có thể nằm ở **staging/interim bin** và vẫn là tồn do doanh nghiệp sở hữu; khi đó **không** lấy 10 + 15 làm tổng tồn toàn EWM nếu 25 chiếc còn chờ PGI tại staging.

Dữ liệu ca nêu hàng trả lại **đủ điều kiện bán**. Trong SAP, vẫn cần kiểm đúng **inspection/return stock type và bước release/putaway** theo cấu hình; không giả định hàng trả đã tự vào unrestricted ngay khi tạo return request.

## 3. Một bước kho, một trạng thái: phân biệt các đối tượng

### 3.1. Các đối tượng có liên quan nhưng không thay thế nhau

| Đối tượng | Mục đích | Câu hỏi khi nghi “treo” |
|---|---|---|
| **Warehouse request / ODO** | Nhu cầu xử lý xuất kho theo delivery item, quantity, batch, target | Delivery `DL-82` yêu cầu 25 hay đã được duyệt giảm? Picking/GI status đến đâu? |
| **Warehouse task (WT)** | Lệnh di chuyển một sản phẩm hoặc HU từ nguồn đến đích | WT target 25, actual 25 hay 23? Open, confirmed, canceled? |
| **Warehouse order (WO)** | Nhóm một hoặc nhiều WT thành gói công việc, có thể gán resource/queue | WO còn WT nào chưa confirm hoặc bị skip? |
| **Handling unit (HU)** | Đơn vị đóng gói vật lý, có thể có product, batch, stock type | `HU-82` đã giảm 25 thật hay chỉ bị đặt giữ? HU đích tại đâu? |
| **Resource/queue/RF device** | Tác nhân nhận và xử lý WO/WT ở kho | Có ack/confirmation từ máy quét không, hay bản ghi đang ở thiết bị? |
| **Goods Issue (GI/PGI)** | Chứng từ xuất hàng khỏi warehouse theo delivery | Picking hoàn thành nhưng PGI vẫn chưa post? |
| **ERP outbound delivery/material document** | Bước nhận thông tin vận động hàng ở ERP và FI | EWM GI đã post nhưng ERP không nhận hoặc chưa cập nhật chứng từ? |
| **Inbound delivery/return** | Nhận hàng từ NCC hoặc khách trả lại | GR/putaway WT của `RT-08` hoàn tất chưa? |
| **Physical inventory document** | Số đếm tồn ở cut-off | Có WT đang mở làm quantity ở bin và staging lệch thời điểm đếm không? |

**WT không phải FI document.** Xác nhận WT chủ yếu chứng minh **một bước di chuyển trong kho**. **PGI** mới là nghiệp vụ xuất hàng thường dẫn đến giảm tồn ở mức ERP/FI theo thiết kế; ERP nhận thông điệp đến trễ cũng không tự có nghĩa EWM WT chưa confirm.

### 3.2. Trạng thái thường cần kiểm

| Đối tượng | Trạng thái hoặc dấu hiệu | Cách hiểu chính xác |
|---|---|---|
| WT **Open** | Chưa được xác nhận hoàn tất trong EWM | Cần xác minh **đã di chuyển vật lý chưa** trước khi confirm. |
| WT **Confirmed** | Đã nhận confirm thành công cho WT hoặc phần được xác nhận | **Không** confirm cùng WT lần nữa; kiểm remaining quantity và follow-up. |
| WT **Canceled** | WT đã được hủy theo luồng cho phép | Không tự xác nhận WT bị hủy; nếu còn nhu cầu thì tạo WT khác theo reference. |
| WO đang xử lý | Gói công việc chưa kết thúc | Xem từng WT bên trong; không assume tất cả đều Open. |
| ODO picking **Partial** | Chưa đáp ứng đủ quantity yêu cầu | Còn WT/quantity cần pick hoặc phải điều chỉnh delivery được duyệt. |
| ODO picking **Complete** | Bước picking đạt điều kiện completed | Chưa chứng minh packing/loading hoặc GI đã hoàn thành. |
| ODO GI **Not Posted** | Hàng chưa xuất ở bước GI | Kiểm điều kiện tiến trình, không confirm lại picking đã hoàn tất. |
| EWM GI posted, ERP chưa cập nhật | Integration pending/error hoặc scope tìm sai | Điều tra interface/queue, **không post GI lần hai**. |

**Lưu ý cấu hình:** partial confirmation có thể để lại **remaining quantity** cần xử lý trên WT hoặc warehouse request; nhiều luồng tạo **WT mới** cho phần còn lại. Ngoài ra **difference quantity** (báo thiếu/hỏng) không đồng nhất với **remaining quantity cần lấy tiếp**. Phải đọc cả **target, actual, difference, remaining và exception code**.

## 4. Sơ đồ trạng thái trước khi xác nhận lại

```mermaid
flowchart TD
    T["Ticket: WT/warehouse process bị treo"]
    S["/SCWM/MON: K01→warehouse no., Delivery/WT/WO/HU và thời điểm"]
    W{"Có WT cho activity đang tìm?"}
    NEW["Chưa có WT: kiểm ODO, wave release, stock, WT creation log"]
    STATE{"WT đang ở trạng thái gì?"}
    OP["Open: đối chiếu vật lý + RF event/ack + stock nguồn/đích"]
    CF["Confirmed: không gửi confirm lặp, kiểm remaining và next step"]
    CN["Canceled: truy lý do hủy và nhu cầu còn mở"]
    PHYS{"Hàng thực sự đã di chuyển?"}
    WAIT["Chưa: điều phối worker, bin/HU/stock block"]
    CHECK["Đã: đối chiếu đúng WT ID, actual quantity, dest HU/bin"]
    POST["Confirm WT một lần nếu chưa post và được phép"]
    NEXT{"ODO picking/packing/loading đã đầy đủ?"}
    PICK["Còn quantity/WT: pick tiếp hoặc adjust delivery theo approval"]
    GI{"PGI đã được post trong EWM?"}
    PGI["Chưa: xử lý điều kiện PGI, không confirm lại WT"]
    ERP{"ERP đã nhận GI cùng source reference?"}
    INT["Chưa: kiểm interface/queue ACK/idempotency"]
    END["Đối chiếu stock/EWM/ERP và đóng ticket"]
    T --> S --> W
    W -->|"Không"| NEW
    W -->|"Có"| STATE
    STATE -->|"Open"| OP --> PHYS
    STATE -->|"Confirmed"| CF --> NEXT
    STATE -->|"Canceled"| CN --> NEW
    PHYS -->|"Chưa"| WAIT
    PHYS -->|"Rồi"| CHECK --> POST --> NEXT
    NEXT -->|"Chưa"| PICK
    NEXT -->|"Đủ"| GI
    GI -->|"Chưa"| PGI
    GI -->|"Rồi"| ERP
    ERP -->|"Chưa"| INT
    ERP -->|"Rồi"| END
```

**Trình tự ưu tiên:** **kiểm trạng thái hiện hữu → kiểm sự kiện vật lý → kiểm chứng từ follow-on → xác định bước thiếu → chỉ thực hiện đúng bước thiếu**. Không phải màn hình nào hiển thị Open cũng có thể “Confirm ngay” bằng thao tác thủ công.

## 5. Thao tác đọc Warehouse Monitor /SCWM/MON

### 5.1. Khóa phạm vi để không đọc sai kho

1. Xác định **EWM warehouse number thực tế** tương ứng với kho nghiệp vụ `K01` của `TM01`; kiểm plant/storage location mapping và warehouse authorization. **K01** là mã tình huống, chưa chắc là EWM warehouse number.
2. Mở **`/SCWM/MON`**, chọn **Warehouse Number** và **Monitor** phù hợp. Có thể bắt đầu với profile chuẩn **`SAP`** nếu được cấu hình, rồi chuyển monitor riêng của doanh nghiệp.
3. Cố định **product `HH-08`**, batch **`L8`**, ngày **04–12/06/2026**, business documents **`GR-81`, `GR-82`, `DL-81`, `DL-82`, `RT-08`** và HU nếu biết.
4. Tại nhóm **Documents → Warehouse Tasks** (hoặc node tương đương), chạy các selection **Open**, **Confirmed**, **Canceled** riêng. Bật cột **warehouse task number/item, warehouse order, warehouse process type, task type, source bin/HU, destination bin/HU, planned/actual quantity, created/confirmed timestamp, user/resource**.
5. Drill từ **WT** sang **WO**, **ODO/inbound delivery** và HU/stock để chứng minh quan hệ; ghi reference gốc chứ không chỉ screenshot một dòng Open.
6. Kiểm **Stock and Bin / HU stock / warehouse order**, đúng stock category (unrestricted, quality/blocked...), batch và bin. Lưu **snapshot timestamp**; khi có WT đang xử lý, không lấy một snapshot bin làm bằng chứng toàn bộ stock đã GI.
7. Nếu profile monitor riêng không có node hoặc filter hoạt động khác, thử **monitor chuẩn** trong phạm vi có quyền và đối chiếu với warehouse config; không suy rằng không có WT chỉ vì chọn sai monitor.
8. **Chỉ sau khi đủ bằng chứng** mới mở chức năng confirmation/change được ủy quyền. Monitor có thể cung cấp action Confirm, nhưng đây là hành động **làm thay đổi stock/task status**.

**Ví dụ công cụ liên quan:** `/SCWM/PRDO` để xem outbound delivery order; `/SCWM/PRDI` để xem inbound deliveries; `/SCWM/TO_CONF` để xác nhận WT khi được phân quyền; `/SCWM/RFUI` hoặc Fiori **Process Warehouse Tasks – Picking/Putaway** cho warehouse worker. Menu và node phụ thuộc release; không coi bất kỳ transaction nào là lệnh “repair all”.

### 5.2. Bộ lọc và trường cần xuất

| Tầng | Selection | Cột cần có | Rủi ro chọn sai |
|---|---|---|---|
| WT | Warehouse, delivery/item, WT number, status, created date | Target, actual, difference, remaining, exception code, status, from/to bin & HU | Chỉ xem Open sẽ bỏ qua WT đã confirm nhưng ERP pending. |
| WO | WO number, assigned resource/queue, status | Các WT trong WO, người xử lý, timestamps, skip | WO chưa close không có nghĩa tất cả WT chưa confirm. |
| ODO | `DL-81/82` source reference | Requested qty, picked qty, packing/loading/GI status, batch/HU | Nhầm pick complete với GI complete. |
| Stock | `HH-08/L8`, HU `HU-81/82`, bin A01/A02 | Physical/available/allocated stock, stock category, HU contents | Nhầm 5 QM hold với 5 unrestricted. |
| Inbound/returns | `GR-81/82` hoặc `RT-08` | GR status, putaway WT, return HU, inspection status | Nhầm đã GR với đã putaway tới A02. |
| Interface | EWM outbound document + ERP doc reference | GI posting, sent/received timestamp, message ID, target status | Gửi thêm GI khi chỉ thiếu acknowledgment. |

### 5.3. Phân biệt trễ thực thi và trễ xác nhận

Có thể dùng bốn thời điểm:

```text
t_physical   = thời điểm hàng thực sự được di chuyển/xe rời kho
t_rf_event   = thời điểm máy quét ghi sự kiện (nếu có)
t_ewm_post   = thời điểm WT/GI được chấp nhận ở EWM
t_erp_recv   = thời điểm ERP nhận/thực hiện thông điệp

RF/interface lag = t_receive - t_event (nếu cùng sự kiện và time zone)
Execution lag    = t_physical - t_planned (chỉ khi có lịch thao tác được duyệt)
```

Không dùng thời điểm ERP nhận phiếu xuất của `DL-82` ngày **12/06** để đánh giá giờ xe giao hàng cho khách vào **11/06**.

## 6. Phân loại nguyên nhân và bước thật sự cần làm

| Quan sát trong monitor | Hành động cần xác minh trước | Bước tiếp theo có điều kiện | Điều tuyệt đối tránh |
|---|---|---|---|
| WT **Open**, hàng còn nguyên ở source HU | WO/resource đã được giao? Có block bin/stock? | Worker thực hiện pick/putaway rồi confirm WT một lần. | Confirm thay nghiệp vụ chưa xảy ra. |
| WT **Open**, hàng đã ở destination | Có RF event bị mất ACK? Đúng WT ID, HU, quantity, batch? | Nếu chứng minh chưa confirm trong EWM và hàng đã di chuyển, xử lý confirmation theo authorization. | Tạo WT mới hoặc confirm cả hai. |
| WT **Confirmed** nhưng màn hình RF báo timeout | Có confirmation document và stock moved không? | Đồng bộ lại trạng thái thiết bị/middleware, **không confirm lại**. | Dùng retry làm thêm movement. |
| WT xác nhận **23/25**, còn 2 | Remaining/difference, exception code, ODO qty, stock available | Pick thêm 2 bằng WT follow-up **hoặc** duyệt giảm delivery còn 23. | PGI 25 khi chỉ pick 23. |
| WT picking đã Confirmed, ODO GI pending | Packing, staging, loading, HU/TU và status còn bước nào? | Hoàn thành bước tiếp theo rồi PGI một lần. | Confirm picking lại để “đẩy GI”. |
| EWM PGI posted, ERP GI chưa hiện | Queue/interface, document link, posting date và processing status | Resolve/reprocess **message gốc** theo owner, kiểm idempotency. | PGI lần thứ hai. |
| Inbound GR posted, putaway WT Open | HU đang ở door/staging hay đúng A01/A02? | Đưa tới bin đích rồi confirm putaway WT. | Nhập GR lần hai. |
| Customer return đã có GR, HU chưa ở A02 | Returns putaway chưa complete hoặc stock type chưa release | Confirm đúng return putaway WT và QM release (nếu cần). | Tạo lại RT-08/CM-08. |
| WO/WT bị canceled | Còn nhu cầu hợp lệ trên ODO/inbound? | Tạo follow-up WT đúng reference sau phân tích cancel reason. | Confirm task đã hủy. |
| Bin count lệch khi WT Open | Hàng đã đi sang staging nhưng task chưa confirm? | Freeze/count theo cut-off, reconcile WT trước khi duyệt difference. | Post inventory shrinkage chỉ từ một bin count. |

**Cốt lõi:** một *tác vụ bị treo* có thể yêu cầu **xác nhận lại hoạt động kho**, nhưng cũng có thể **không cần xác nhận bất kỳ WT nào**. Phải chẩn đoán đến đúng bước chưa hoàn thành.

## 7. Ca chính: từ GR-81/GR-82 đến hai lần xuất

### 7.1. Đối chiếu inbound

| Đợt | Product/batch | HU | Bin cuối sau putaway | Số nhận | Trạng thái kỳ vọng |
|---|---|---|---|---:|---|
| `GR-81` 04/06 | `HH-08/L8` | `HU-81` | `A01` | **60** | GR và putaway vào A01 đã hoàn tất. |
| `GR-82` 07/06 | `HH-08/L8` | `HU-82` | `A02` | **40** | GR và putaway vào A02 đã hoàn tất. |
| **Tổng** | | | | **100** | Không có stock khác trong ca. |

Nếu trong monitor vẫn thấy **putaway WT Open** trong khi HU đã ở A01/A02, cần so **vị trí vật lý/HU scan** với **stock-location trong EWM**. Chỉ khi có đủ bằng chứng chưa confirm mới xác nhận task cũ; không nhập lại GR vì GR posted và putaway pending là **hai bước khác nhau**.

### 7.2. Đối chiếu picking và GI của DL-81/DL-82

| Delivery | Nguồn | Requested/picked | HU/bin còn lại sau GI đúng | Điều phải kiểm |
|---|---|---:|---|---|
| `DL-81` | `HU-81/A01` | **50/50** | `HU-81/A01 = 10` | WT picking confirmed, GI một lần và source document đúng. |
| `DL-82` | `HU-82/A02` | **25/25** | `HU-82/A02 = 15` | WT picking confirmed **một lần** dù RF replay; GI một lần. |
| **Tổng xuất** | | **75** | 25 chiếc tồn trước customer return | Không trùng stock deduction. |

Trong EWM, sau picking nhưng trước PGI, 50 hoặc 25 chiếc có thể ở **staging area**. Bảng “còn lại sau GI” chỉ dùng khi quá trình xuất đã hoàn tất; trạng thái location trung gian phải thể hiện trong monitor cho các cut-off sớm hơn.

### 7.3. Đối chiếu customer return RT-08

Theo ca chính, `RT-08` từ `DL-82` trả **5 chiếc** về kho ngày 12/06. Sau receipt và putaway hoàn tất:

```text
HU-81/A01      10
HU-82/A02      15
HU-RT08/A02     5
              ---
Tồn cuối       30 chiếc
```

Không lấy số **CM-08 giảm phải thu 800.000 đồng** làm chứng cứ kho đã nhận đủ 5 chiếc; phải có **returns delivery + material/warehouse document + HU-RT08 + stock status**. Tương tự, vật lý đã nhận 5 chiếc chưa chứng minh FI credit memo đã được post đúng; việc đối chiếu AR thuộc downstream riêng.

## 8. Tình huống A: scanner gửi lại xác nhận picking 25 chiếc

### 8.1. Triệu chứng

Khi xác nhận `DL-82`, máy quét **gửi lại cùng tác vụ lấy 25 chiếc**. Người trực kho thấy thông điệp được phát lại rồi hỏi: “Có phải xác nhận WT thêm một lần để hoàn tất delivery không?”

**Không.** Chỉ một lần di chuyển **25 chiếc** được phép ghi. Phải đọc trạng thái EWM theo **WT/source reference**, không chỉ đếm số message được gửi.

### 8.2. Trình tự truy sự kiện

1. Tìm `DL-82` ở ODO, xem item `HH-08/L8` requested 25, picking status và GI status.
2. Trong `/SCWM/MON`, lọc toàn bộ WT theo **ODO/source delivery, product, batch, HU-82, A02**, cả Open lẫn Confirmed, để tìm đúng WT picking 25.
3. So **WT ID, task item, warehouse order, actual confirmed quantity, confirmed timestamp/user và exception codes**.
4. Kiểm **HU-82** đã giảm bao nhiêu tại source và liệu 25 chiếc đã được đưa tới **staging/pick HU**. Nếu WT confirmed, đừng bấm Confirm lần nữa.
5. Kiểm RF/middleware **event ID, correlation ID, payload, sent/retry timestamp, acknowledgment**. Hai lần gửi cùng event phải liên kết tới **một** nghiệp vụ WT.
6. Nếu bản gửi đầu bị timeout nhưng WT đã Confirmed, xử lý **resync/acknowledgment** ở RF/interface, **không tạo WT mới**.
7. Nếu WT thực còn Open và kho chưa di chuyển hàng, yêu cầu nhân viên thực hiện và confirm đúng once; nếu vật lý đã di chuyển nhưng WT Open, cần kiểm HU source/destination và một event chưa xử lý trước khi xác nhận có kiểm soát.
8. Hậu kiểm: `HU-82` còn **15**, delivery `DL-82` đã pick đúng **25**, và sau GI tổng xuất hai DL là **75**; không có movement 25 thứ hai.

### 8.3. Kết quả PASS/FAIL

| Phép kiểm | PASS | FAIL |
|---|---|---|
| WT picking | Chỉ **một** confirmation nghiệp vụ hợp lệ cho 25 chiếc | Hai WT/stock movements cùng trừ 25 mà không có nhu cầu khác. |
| HU-82 | **40 − 25 = 15** sau GI/stock movement đúng | HU-82 giảm thêm hoặc physical mismatch. |
| ODO | `DL-82` picked/GI đúng **25** | Picked 50 hoặc tự tạo delivery thứ hai. |
| Integration | RF resend cùng original reference không sinh stock movement thứ hai | Duplicate handling không kiểm, stock bị ghi trùng. |
| End stock (sau RT-08) | **30 chiếc** | 5 hoặc âm/không giải trình vì lặp 25. |

**Trong kho nguồn ban đầu chỉ có 40 chiếc ở HU-82**, nên một WT lặp 25 có thể bị block vì thiếu tồn. Dù hệ thống chặn thành công, vẫn phải lưu bằng chứng **không có second movement**, không coi lỗi “insufficient stock” là một giải pháp sửa dữ liệu. Nếu xảy ra duplicate thật do interface/custom logic, cần xử lý reversal đúng document theo quyền, không tự “bù” bằng receipt.

## 9. Tình huống B: chỉ lấy 23 chiếc trên yêu cầu 25

### 9.1. Cố định nhánh độc lập

**Đặt lại dữ liệu trước khi thử.** `DL-81` đã xuất đúng **50**; `DL-82` yêu cầu **25** từ `HU-82/A02` nhưng nhân viên chỉ lấy được **23**. **Chưa ghi customer return RT-08** trong snapshot nhánh này, và chưa giả định `DL-82` đã PGI. Đó là cách tránh cộng một sự kiện của ca chính vào thử nghiệm thiếu lượng.

### 9.2. Hai thuật ngữ quan trọng: remaining và difference

Theo chức năng EWM:

- **Remaining quantity 2**: đã pick/confirm **23**, còn **2** thuộc nghĩa vụ lấy tiếp; có thể còn open trên warehouse request hoặc theo WT follow-up do cấu hình.
- **Difference quantity 2**: nếu người dùng xác nhận một **khoản chênh** theo exception code, EWM có thể xử lý việc thiếu theo procedure và chuyển sang **Difference Analyzer/adjust delivery** tùy code. Điều này **không tương đương** tự động cam kết sẽ lấy thêm 2.

Không xác nhận một WT ở chế độ **difference 2** rồi vẫn đánh dấu hai chiếc đó “đang chờ pick” mà không xem system xử lý ra sao. Chọn điều kiện **remaining 2** nếu nghiệp vụ sẽ lấy tiếp; chọn **adjust delivery** chỉ khi có thẩm quyền thay đổi lượng giao.

### 9.3. Trạng thái tồn trước PGI

Sau `DL-81` PGI50, trước khi `DL-82` PGI và giả sử 23 chiếc đã được đưa vào staging:

| Vị trí | Số lượng vật lý | Ý nghĩa |
|---|---:|---|
| `HU-81/A01` | **10** | Còn từ GR-81. |
| `HU-82/A02` | **17** | 40 − 23, gồm 2 chiếc chưa pick cho delivery. |
| Staging/pick HU `DL-82` | **23** | Đã physically picked, **chưa GI** trong snapshot. |
| **Tổng hàng sở hữu trong EWM** | **50** | 100 − GI50; không phải 27. |

**27 chiếc** (=10+17) chỉ là **hàng còn ở source bins**. Nếu báo cáo tồn ERP vẫn là 50 vì `DL-82` chưa GI, đó là **có thể đúng**, không tự post chênh lệch kiểm kê 23.

### 9.4. Hai hướng xử lý có điều kiện

| Hướng | Xử lý EWM | Số GI của DL-82 | Hệ quả sau GI, chưa RT |
|---|---|---:|---:|
| **A. Giao đủ 25** | Tạo/confirm **WT follow-up 2 chiếc** theo ODO khi đủ stock và công đoạn | **25** | Tồn **100 − 50 − 25 = 25**. |
| **B. Giao 23 được duyệt** | Dùng **Adjust Delivery Quantity/process code** hợp lệ, xác nhận completion theo picked qty | **23** | Tồn **100 − 50 − 23 = 27**. |

Đối với hướng **A**, tra monitor để biết còn WT Open 2 hay cần tạo WT mới cho warehouse request, rồi confirm thực tế đúng **2**. Đối với hướng **B**, cần sự đồng ý của SD/customer/logistics, kiểm outbound delivery quantity và ERP update trước PGI; không chỉ đóng WT với thiếu 2 nhưng để delivery source vẫn đòi 25.

**Đáp án bài thử:** khi chọn vẫn giao đủ 25, **còn 2 chiếc mở** cho picking cho đến khi WT hợp lệ được confirm. Không tự điều chỉnh −2 vào stock difference nếu 2 chiếc vẫn nằm trong `HU-82`.

## 10. Tình huống C: đã lấy 25 nhưng khách giảm còn 20 trước xuất

### 10.1. Không nhầm với RT-08 sau giao hàng

Đây là **nhánh thử riêng**, reset dữ liệu, giữ `DL-81` đã GI50. `DL-82` ban đầu yêu cầu **25**, đã physically picked **25** nhưng **chưa post GI**. Khách hàng đổi yêu cầu còn **20** trước khi xe rời kho.

- **Năm chiếc dư ở staging** phải được **cancel picking / release from outbound request / putback** về nguồn được phê duyệt.
- **Không tạo customer return RT-08** vì khách **chưa nhận** 5 chiếc đó.
- **Không PGI25** rồi làm một credit memo để “bù” thiếu điều chỉnh quantity trước xuất.
- **Không xác nhận lại WT picking 25** để phản ánh giảm quantity; confirmation gốc đã đúng về thao tác vật lý ban đầu.

### 10.2. Dòng lượng và bước cần confirm

| Mốc | A01 HU-81 | A02 HU-82 | Staging DL-82 | GI của DL-82 |
|---|---:|---:|---:|---:|
| Sau GI `DL-81`, chưa pick DL-82 | 10 | **40** | 0 | 0 |
| Đã pick 25 cho DL-82, chưa PGI | 10 | **15** | **25** | 0 |
| **Putback 5** về A02, chưa PGI | 10 | **20** | **20** | 0 |
| PGI đúng 20 | 10 | **20** | 0 | **20** |
| **Tồn cuối nhánh, không có RT-08** | **10** | **20** | 0 | **30** |

Hành động kiểm soát:

1. Ghi **approved order/delivery reduction** 25 → 20 và reference version; kiểm quy trình reduction được cấu hình hỗ trợ khi warehouse process đã bắt đầu.
2. Trong ODO xác minh **25 đã pick**, GI **chưa post**, 5 có thể đưa về source bin và còn đúng batch/stock type.
3. Dùng quy trình **Cancel Picking / Putback / Release Stock from Outbound Warehouse Request** được hệ thống hỗ trợ; tạo/confirm đúng **WT putback 5** nếu luồng yêu cầu.
4. Truy HU/bin đích: **HU-82/A02 tăng từ 15 lên 20**; staging giảm từ 25 xuống 20. Không để 5 ở staging nhưng đồng thời cũng cộng về A02.
5. Điều chỉnh delivery quantity còn **20** theo owner và process code; kiểm ODO/ERP đối chiếu same reference.
6. PGI **20** sau khi các bước được hoàn thành và authorized.
7. Kết luận stock balance và không có **customer return** hoặc **credit memo** mới.

**Không áp dụng phép giảm 25→20 nếu GI đã post**: khi đó phải tuân thủ luồng reversal/return hợp lệ và xem hậu quả invoice/tax; không gọi quy trình putback trước GI cho một delivery đã giao.

## 11. Tình huống D: HU-82 tách 35 đạt và 5 chờ kiểm

**Đặt lại dữ liệu nhánh riêng trước khi pick DL-82.** `HU-82` chứa tổng **40 chiếc**, nhưng **35 thuộc stock category khả dụng**, **5 chờ kiểm QM**.

| Mục | Số lượng | Quy tắc |
|---|---:|---|
| `HH-08/L8` unrestricted/available trong HU-82 | **35** | Có thể được đề xuất cho WT picking nếu storage type/stock determination cho phép. |
| `HH-08/L8` quality inspection trong HU-82 hoặc HU con riêng | **5** | **Không được** tự chọn để giao khi chưa release. |
| **Tổng vật lý của phần GR-82** | **40** | Không thay đổi khi tách loại stock. |
| Yêu cầu `DL-82` | **25** | Có thể pick đủ từ **35 available** nếu các điều kiện khác thỏa. |
| Sau pick25 và PGI25 | 10 available + 5 inspection còn từ GR-82 | Tách category, không gọi cả 15 là available. |

Trong snapshot **đã GI DL-81 50 + DL-82 25, chưa RT-08**:

- `HU-81/A01`: **10 available**.
- `HU-82/A02`: **10 available + 5 inspection = 15**.
- **Tồn toàn kho = 25**, trong đó **20 available + 5 inspection** theo nhánh thử.

**Lưu ý kỹ thuật:** việc phân chia 35/5 có thể là **stock type change/QM decision, stock item split hoặc HU handling**, không nhất thiết một HU duy nhất luôn cho phép mixed stock categories. Phải kiểm chính cấu hình/storage type/HU policy. Nếu WT không được tạo hoặc bị Open vì 5 chiếc bị block, kiểm yêu cầu 25 vẫn có **35 available**: có thể vướng chọn HU, stock determination, batch status, queue hoặc bin rule chứ **không phải thiếu tổng số lượng**.

Không tạo WT lấy từ **quality stock** chỉ để khép ODO. Khi QM release 5, phải xem **usage decision/stock posting** và tạo/confirm stock-type change/movement hợp lệ; không sửa master bằng tay.

## 12. Tình huống E: return RT-08 bị gửi lặp

### 12.1. Trả hàng **sau** hai lần giao

Trong ca chính, khách đã nhận `DL-82` rồi trả **5 chiếc** vào ngày 12/06, tạo reference **`RT-08`** và HU mới **`HU-RT08`** tại A02. Việc gửi lại **cùng yêu cầu RT-08** không cho phép tạo thêm HU/stock/credit memo.

| Kiểm soát | Expected | Nếu lặp sai |
|---|---|---|
| Return business reference | Một `RT-08` gắn đúng `DL-82` | Hai returns nhận cùng 5 chiếc mà không có physical receipt mới. |
| Inbound receipt | **5 chiếc** được nhận đúng một lần | Stock +10 thay vì +5. |
| HU | Một **`HU-RT08`** theo case | Tạo thêm HU-RT08B cho cùng lần nhận. |
| Bin | `A02` sau putaway | Hàng còn staging nhưng báo ở A02. |
| Stock category | Hàng trả đủ điều kiện bán, kiểm QM/release nếu dùng | Tự giao tiếp từ hàng chưa release. |
| FI/SD credit | Một **`CM-08` giảm AR 800.000 đồng** | Giảm công nợ hai lần. |

### 12.2. Quyết định bước cần xác nhận lại

1. Tìm return delivery và `RT-08` theo **original document/reference**, HU, product, batch, material document và source ID.
2. Kiểm **inbound GR đã post hay chưa**: nếu đã post một lần, không nhận lại 5.
3. Kiểm **putaway WT của HU-RT08**: nếu **Open** và hàng vật lý vẫn ở khu nhận, thực hiện putaway, confirm đúng task; nếu physically ở A02 nhưng WT Open, xác minh actual movement rồi confirm theo quyền.
4. Nếu **putaway confirmed** nhưng stock type vẫn inspection/blocked, xử lý QM/stock-release, **không** confirm WT lần hai.
5. Đối chiếu `HU-RT08/A02` **5**, tồn cuối cả ba HU **30**, và **CM-08 chỉ một** theo tham chiếu return.
6. Ghi RF/message ID phát lại và kết quả idempotency; không xóa bản gốc, vì audit cần giải thích vì sao message có hai lần giao.

**Phân biệt bản chất:** 5 chiếc **putback** ở tình huống C chưa bao giờ ra khỏi kho; 5 chiếc **customer return RT-08** đã có giao hàng và phải đi qua luồng returns inbound/credit riêng.

## 13. Tình huống F: kiểm kê khi WT còn Open

### 13.1. Chênh bin có thể chỉ là hàng đang dịch chuyển

Đặt lại nhánh độc lập và chọn snapshot: `DL-81` đã GI50; nhân viên đã **physically picked 25** từ `HU-82/A02` cho `DL-82`, đưa ra staging, nhưng **WT picking vẫn Open** vì RF confirmation chưa được hệ thống ghi nhận. `DL-82` **chưa GI**.

| Vị trí | System stock theo snapshot WT chưa Confirm | Kiểm đếm vật lý | Chênh thấy ở bin |
|---|---:|---:|---:|
| `HU-82/A02` | **40** | **15** | **−25** |
| Staging `DL-82` | Chưa phản ánh đúng movement | **25** | **+25** vật lý so với trạng thái hệ thống. |
| `HU-81/A01` | **10** | **10** | 0 |
| **Tổng còn sở hữu** | **50** | **50** | **0** nếu cộng đúng phạm vi. |

**Không được post thiếu kiểm kê −25 ở A02 ngay.** Trước tiên xác minh:

- Hai địa điểm nguồn và đích, HU movement, event timestamp và WT ID.
- WT còn Open do người quét chưa finish hay RF message đang pending.
- Có WO khác đang giữ/di chuyển HU-82 không.
- Stock type, batch và người phụ trách.
- Thời điểm **đóng băng kiểm kê** và các giao dịch di chuyển trước/sau snapshot.

### 13.2. Quy trình kiểm đếm có kiểm soát

1. Khoanh phạm vi physical inventory **HH-08/L8/A02**, liên hệ owner để **tạm dừng luồng pick** hoặc quản lý count lock theo cấu hình.
2. Chụp snapshot Open WT, bin stock và staging; lập **time-sequenced movement list**.
3. Kiểm physical event chứng minh 25 chiếc đã di chuyển; nếu chỉ có Open status và không đủ evidence, dừng tại **INVESTIGATING**, không confirm thay thao tác.
4. Sau khi được phép và có bằng chứng, xử lý WT/confirmation/exception đúng, rồi **đếm lại/reconcile** trong phạm vi chốt.
5. Nếu vẫn còn chênh lệch hiện vật thật, dùng **physical inventory document, recount, Difference Analyzer** và approval theo policy; không điều chỉnh kho dựa vào “hàng đang ở staging”.
6. Chỉ đóng kiểm kê khi không còn **unexplained open WT**, count timestamp nhất quán và EWM–ERP reconciliation phù hợp.

SAP EWM có chức năng **Difference Analyzer** cho các chênh lệch phát sinh từ WT hoặc physical inventory; đây là công cụ giải quyết **chênh lệch thực**, không phải nơi xóa sai lệch do timestamp hoặc chưa confirm.

## 14. Tình huống G: EWM đúng nhưng ERP nhận DL-82 chậm

### 14.1. Dữ kiện vận tải liên quan

Tình huống `thuong-mai` cho mốc:

| Delivery/FO | Xuất kho thực | ERP nhận phiếu xuất | Độ trễ thông điệp |
|---|---|---|---|
| `DL-81 / FO-81` | **10/06 08:00** | **10/06 08:05** | **5 phút** |
| `DL-82 / FO-82` | **11/06 08:30** | **12/06 07:30** | **23 giờ** |

```text
DL-82 interface lag:
  11/06 08:30 → 12/06 07:30 = 23 giờ

Khách FO-82 nhận 11/06 11:20,
lịch đã duyệt gần nhất 11/06 11:00:
  Delivery lateness = +20 phút
```

**Không nhầm ba kết luận:** phiếu xuất về ERP **trễ 23 giờ**; khách nhận hàng **trễ 20 phút theo lịch mới**; thời điểm **WT picking confirmed** cần lấy riêng từ EWM và **không thể tự suy là 11/06 08:30** chỉ vì xe rời kho lúc đó.

### 14.2. Cần confirm WT hay xử lý interface?

Giả sử EWM có đủ chứng từ:

- ODO `DL-82` picked 25, đã **PGI25**;
- Warehouse task picking đã **Confirmed**;
- EWM có GI document/source reference;
- ERP delivery hoặc material document **chưa nhận cập nhật**.

**Không xác nhận WT lại, không PGI lần hai.** Điều tra:

1. Kiểm ERP đã có goods issue document hay chỉ người dùng lọc sai posting date/company/plant.
2. So **EWM GI document/reference, outbound delivery ID, posted timestamp**, và message/job ID đã gửi.
3. Xác định mô hình **embedded/synchronous** hay **decentralized EWM/asynchronous**. Chỉ kiểm **qRFC `SMQ1`/`SMQ2`**, IDoc monitor hoặc middleware khi hệ thống thực sự dùng.
4. Kiểm **application log `SLG1`, job `SM37`, queue error/status, locks** theo kiến trúc; giữ original message key và đối chiếu idempotent processing.
5. Với lỗi chắc chắn chưa cập nhật ở ERP, giao owner integration/Basis xử lý **thông điệp gốc** theo cơ chế retry/reprocess được kiểm soát.
6. Đọc lại ERP delivery status, material document, accounting posting date và FI/CO impact nếu có. **Ngày phát sinh vật lý 11/06 không tự làm cho posting date ERP là 11/06** khi ERP nhận 12/06; tuân chính sách backposting/cut-off.

Nếu EWM **chưa PGI**, dù picking đã Confirmed, phải kiểm các bước hoàn tất ODO và thực hiện **PGI**, không xử lý một queue vốn chưa được tạo. Đây là nhánh khác.

### 14.3. Không tạo thêm chuyến vận tải

`FO-82` đã gắn với `DL-82` và xe đã rời kho vào 11/06. Một bản thông điệp gửi chậm tới ERP **không làm phát sinh một chuyến FO mới**. Dùng **DL-82/FO-82 reference** để khớp nguồn–đích và giữ đúng số lượng **25 chiếc**.

## 15. Bảng chẩn đoán tổng hợp

| Triệu chứng | Giả thuyết nên kiểm trước | Cách giải quyết đúng |
|---|---|---|
| WT nằm Open lâu nhưng source HU vẫn đầy | WO chưa được giao, RF worker chưa thực hiện, queue skip hoặc bin blocked | Phân phối WO/kiểm stock; sau di chuyển mới confirm đúng WT. |
| WT Open, source HU đã ít đi | Hàng đã nhặt nhưng confirmation chưa ghi, hoặc WT khác đã ghi | Tra RF event/WT IDs và bin-to-staging; tránh confirm hai lần. |
| Scanner báo retry WT25 | ACK thất lạc, RF duplicate cùng correlation | Nếu WT Confirmed thì xử lý ACK/resync, không tạo movement mới. |
| WO chưa complete dù có WT Confirmed | Có WT khác trong WO còn Open hoặc exception | Xem tất cả WT children; xác nhận riêng step còn mở. |
| Pick23/25, ODO partial | Hai chiếc vẫn cần lấy hoặc phải giảm delivery | Pick2 follow-up hoặc adjust delivery23 có approval. |
| Pick25, khách giảm còn20 trước GI | Cần putback 5, order reduction | Cancel picking/putback đúng step; PGI20, không RT customer. |
| HU82 có 40 nhưng WT báo thiếu | Chỉ35 unrestricted +5 QM, stock determination, HU policy | Kiểm category/bin/batch; không pick từ inspection. |
| Inbound GR posted, putaway vẫn Open | Chưa xác nhận di chuyển đến A01/A02 | Putaway HU đúng bin và confirm once. |
| RT-08 hiện hai message | Return retry hoặc duplicate ID | Truy return material doc và HU-RT08; stock +5 đúng một lần. |
| Sau RT kho chỉ báo 25 thay vì 30 | Return GR pending, putaway stock chưa đúng vị trí hoặc filter bỏ HU RT | Truy GR/return WT/stock category; không tạo thêm sales return vô căn cứ. |
| A02 count −25 và staging +25 khi WT Open | Cut-off di chuyển giữa hai bước | Xác minh physical transfer, xử lý WT và recount; không post shrinkage. |
| EWM PGI complete, ERP chưa nhận | Async queue/error hoặc khác scope/timestamp | Reprocess source GI message có kiểm soát, không repick/re-PGI. |
| ERP posted GI nhưng EWM status chưa đồng bộ | Backflow/integration hoặc trạng thái màn hình stale | Refresh/check source/target logs, không tạo stock movement bù. |
| Stock cuối không phải 30 | Scope có nhánh thử khác, double confirm, return lặp, GI thiếu | Reset test branch và đối chiếu 100−75+5 với HU/bin. |

## 16. Quy trình thực hành từng bước

### Bước 1 — Lập ticket và bảo toàn dữ liệu

Ghi `TM01/K01`, kỳ 06/2026, `HH-08/L8`, HU/locations, `DL-81`, `DL-82` và `RT-08`. Chỉ chạy thử sửa/confirm trong QAS hoặc theo phê duyệt production. Lưu **selection filters, user, timezone, screenshot và timestamp**.

### Bước 2 — Đọc monitor cả Open lẫn Confirmed

Trên `/SCWM/MON`, tìm từng delivery/hàng/hướng di chuyển. Ghi **WT number, WO, quantity, task status, source/destination, confirmation time, exception và follow-up WT**. Nếu cùng business event có nhiều task IDs, phân biệt nhiệm vụ khác nhau với duplicate.

### Bước 3 — Đối chiếu vị trí và hàng vật lý

Kiểm `HU-81/A01`, `HU-82/A02`, staging và `HU-RT08/A02`, batch L8, stock category, bin count. Ghi chính xác cut-off **trước hay sau GI/return**.

### Bước 4 — Xác định đúng nút nghẽn

Phân loại theo cây quyết định: **chưa tạo WT**, **WT Open**, **WT confirmed nhưng remaining**, **ODO picking/packing/load thiếu**, **GI chưa post**, **EWM GI đã post nhưng ERP pending**, **inbound putaway pending**.

### Bước 5 — Xin quyền và xử lý đúng một bước

Chỉ confirm/release/adjust khi có **evidence vật lý, document reference và owner authorization**. Với WT gửi lặp, thực hiện kiểm trùng trước; với 23/25, tách remaining 2; với 25→20, putback 5; với RT-08, kiểm returns GR/putaway; với ERP pending, xử lý interface.

### Bước 6 — Đọc lại trạng thái và đối chiếu số

Sau mỗi thay đổi, mở lại monitor và nguồn ERP. Kiểm WT/WO status, ODO picked/GI status, stock quantities, material documents, return refs và logs; **không tuyên bố PASS chỉ vì hành động UI báo success**.

### Bước 7 — Nghiệm thu và đóng ticket

Lưu before/after, số chứng từ, message IDs, FI/ERP confirmation nếu thuộc scope, bằng chứng không duplicate, số lượng cuối và người phê duyệt. Nếu một interface vẫn pending thì để **Pending Integration**, không đóng như hoàn tất end-to-end.

## 17. Bài thực hành theo tình huống và đáp án

### 17.1. Đề bài cho học viên

Giả sử công ty `TM01` dùng EWM theo quy trình lấy hàng từ HU, staging và post GI. Giữ tất cả số liệu nguồn:

- `GR-81`: 60 chiếc `HH-08/L8` trong `HU-81/A01`.
- `GR-82`: 40 chiếc trong `HU-82/A02`.
- `DL-81`: 50 chiếc ngày 10/06.
- `DL-82`: 25 chiếc ngày 11/06, RF gửi lại **cùng WT**.
- `RT-08`: khách trả 5 chiếc ngày 12/06, `HU-RT08/A02`.
- Các nhánh **23/25**, **25→20**, **35+5 QM** và **kiểm kê WT Open** phải **reset** để thực hành riêng.

**Yêu cầu:**

1. Lập bảng **trạng thái WT/WO/ODO** và xác định bước nào có thể cần confirm trong trường hợp WT Open nhưng hàng đã vật lý chuyển.
2. Tính tồn ca chính theo HU và kiểm không double confirm RF.
3. Đối với `DL-82` lấy được 23/25, tính remaining và nêu hai phương án xử lý.
4. Đối với đã lấy 25 nhưng khách giảm còn20 trước GI, tính return-to-bin và GI mới.
5. Với `HU-82` có 35 available và 5 QM, tính stock available sau pick25.
6. Giải thích vì sao không post inventory difference khi A02 báo −25 nhưng staging có +25 lúc WT Open.
7. Phân tích giãn cách thời gian **11/06 08:30 → 12/06 07:30** của DL82 và quyết định xử lý interface hay WT.
8. Lập checklist xác minh `RT-08` gửi lại nhưng không tăng HU/credit memo hai lần.

### 17.2. Đáp án số học

| Câu | Kết quả |
|---|---|
| Ca chính | **100 − 50 − 25 + 5 = 30 chiếc**. |
| Tồn theo HU | `HU-81` **10**, `HU-82` **15**, `HU-RT08` **5**. |
| Duplicate RF DL82 | **Một** WT confirmation hợp lệ cho **25**, **không** tăng picked lên 50. |
| Lấy 23/25 | **Remaining 2**. Nếu giao đủ, pick follow-up2 rồi GI25. Nếu approved reduction, GI23. |
| Tồn sau GI23, chưa RT | **100 − 50 − 23 = 27 chiếc**. |
| Đã pick25 rồi giảm20 trước GI | **Putback5** về A02; GI20; tồn **10 + 20 = 30** (chưa RT). |
| HU82 split35+5, sau GI25, chưa RT | HU82 **10 available +5 QM**, HU81 **10 available**; total25, available20. |
| Kiểm kê WT Open, sau GI DL81, DL82 đã physically pick25 chưa GI | **50 chiếc sở hữu** gồm A01 10, A02 15, staging25; chênh bin không chứng minh thất thoát. |
| ERP delay DL82 | **23 giờ**, không phải khách nhận chậm23 giờ. |
| FO82 arrival delay theo lịch duyệt 11/06 11:00 | Khách nhận 11/06 11:20 → **20 phút trễ**. |
| RT-08 replay | Receipt5/HU-RT08 và CM-08 chỉ **một** lần. |

### 17.3. Mẫu phiếu kiểm tra và trạng thái PASS

```text
Ticket / Scenario:          EWM-TM08-WT-008
Business company / warehouse: TM01 / K01
Technical EWM warehouse no.:  <real warehouse ID>
Product / batch:             HH-08 / L8
Sales delivery:              DL-81 | DL-82
EWM ODO / WT / WO:            <real IDs>
HU / source bin:             HU-82 / A02
Destination HU/bin:          <real pick HU or staging>
WT target / actual:          25 / 25, or 25 / 23 in branch
WT difference / remaining:   <verified actual fields>
RF event / correlation ID:   <source and retry IDs>
WT status / confirmation:    <Open/Confirmed/Canceled + time>
ODO picking status:          <status>
ODO GI status:               <status>
ERP GI reference/status:     <doc + year + timestamp>
Return reference:            RT-08, if main case
HU at cut-off:               HU-81 10 / HU-82 15 / HU-RT08 5
Owned warehouse total:       30 (after both GI and return)
Stock category:              <unrestricted/quality/blocked>
Pending downstream step:     <WT, packing, PGI, return, ERP queue>
Root cause:                  <verified evidence>
Approved action:             <single correct step>
Before/after snapshots:      <links>
Owner / time / final status: <fields>
```

## 18. Tiêu chí nghiệm thu liên phân hệ

| Kiểm soát | PASS khi |
|---|---|
| Chọn đúng phạm vi | Warehouse technical ID, `HH-08/L8`, ODO, HU, bin và time zone chính xác. |
| Tác vụ kho | Đúng mỗi WT/WO, no unexplained Open, confirmation phản ánh vật lý. |
| Duplicate handling | RF replay của `DL-82` không tạo movement pick25 lần thứ hai. |
| Partial pick | Remaining 2 được xử lý bằng follow-up WT hoặc delivery adjustment có approval. |
| Reduction before GI | Putback 5 đúng nguồn, ODO GI20, không tạo customer return giả. |
| QM/stock category | 5 chiếc QM không được tự pick khi chưa release, available tính riêng. |
| Returns | `RT-08` tạo đúng HU-RT08/stock5, không duplicate CM. |
| Inventory control | Bin và staging khớp snapshot; kiểm kê không post thiếu giả từ WT Open. |
| Goods issue | Một GI hợp lệ cho mỗi delivery/scope; không nhầm picking confirmed là PGI posted. |
| Integration | EWM–ERP GI được đối chiếu theo source reference; đúng time/date và không retry nghiệp vụ hai lần. |
| Main stock reconciliation | `HU-81`10 + `HU-82`15 + `HU-RT08`5 = **30 chiếc**. |
| Audit | WT/WO/ODO, timestamps, exception reason, approvals, before/after và người chịu trách nhiệm được lưu. |

**Không đóng ticket** nếu nhân viên đã physically move nhưng WT vẫn Open chưa giải trình; nếu EWM GI posted mà ERP còn pending không có owner; nếu kho còn 30 nhưng HU/batch/stock category sai; hoặc nếu số tồn đúng nhờ hai lỗi bù nhau (ví dụ duplicate pick và duplicate return).

## 19. Thuật ngữ và câu hỏi ôn tập

### 19.1. Ghi nhớ

- **WT:** một tác vụ di chuyển hàng/HU.
- **WO:** gói nhiều WT theo warehouse order creation rules.
- **ODO:** outbound delivery order; quản lý picking/packing/loading/PGI.
- **RF confirmation:** việc worker gửi kết quả thực hiện; **event gửi lặp không phải hai lần nhặt hàng**.
- **Remaining quantity:** phần còn cần xử lý cho yêu cầu.
- **Difference quantity/exception code:** thông tin chênh và cách hệ thống xử lý, có thể không còn remaining.
- **Putback/Cancel Picking:** hoàn trả hàng đã pick **trước GI** do giảm yêu cầu.
- **Customer return:** nhận lại hàng **sau giao** qua returns reference, khác putback.
- **Physical inventory difference:** chênh hiện vật sau kiểm soát thời điểm và các WT đang xử lý.

### 19.2. Câu hỏi

1. Vì sao WT Confirmed không chứng minh PGI đã hoàn thành?
2. Khi RF gửi lại đúng task `DL-82` 25 chiếc, bước nên làm trước tiên là gì?
3. Nếu warehouse task **Open** nhưng hàng đã ở staging, có nên tạo một WT picking mới không?
4. Phân biệt remaining2 và difference2 trong tình huống pick23/25.
5. Vì sao ca pick25→20 trước GI không dùng `RT-08` customer return?
6. `HU-82` tổng40 nhưng có 5 ở QM thì số available là bao nhiêu?
7. Khi kiểm kê thấy A02 thiếu25 nhưng staging có25 trong khi WT Open, có được post −25 inventory difference không?
8. DL82 xuất 11/06 08:30, ERP nhận 12/06 07:30: độ trễ nào và có phải WT fail không?
9. Vì sao HU-RT08 5 chiếc và CM08 800.000 phải kiểm cả hai nguồn, không thay thế lẫn nhau?
10. Điều kiện nào cho phép đóng ticket khi EWM đã PGI nhưng ERP ban đầu chậm?
11. Vì sao tồn ERP và vị trí bin EWM có thể khác ngay sau picking nhưng trước GI?
12. Cần ghi những khóa nào để phân biệt confirmation retry với warehouse movement thứ hai?

**Đáp án tóm tắt:** (1) ODO còn packing/loading/GI; (2) kiểm WT/confirmation và stock theo reference; (3) không trước khi truy sự kiện; (4) remaining cần pick tiếp, difference xử lý theo exception/adjustment; (5) khách chưa nhận hàng, 5 phải putback; (6) 35; (7) không; (8) 23 giờ interface, chưa đủ kết luận WT fail; (9) kho và AR là hai nghiệp vụ; (10) ERP posted chính xác một lần, EWM–ERP reconciled và log hoàn tất; (11) hàng đang chuyển nội bộ/staging vẫn thuộc tồn; (12) warehouse, ODO, WT/WO, HU/batch, event/correlation ID, message status, time.

## 20. Tài liệu SAP tham khảo

Chọn đúng **release/deployment model, EWM warehouse number, monitor profile và exception-code configuration** của tenant:

- [SAP Help – Open and Confirmed Warehouse Tasks](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/1c25dfad1e354458af1f36820a0a3af7.html): cách nhận diện trạng thái WT và các trường dữ liệu.
- [SAP Help – Warehouse Order Creation](https://help.sap.com/docs/SAP_SUPPLY_CHAIN_MANAGEMENT/dc8e3ce481cc493aad2145b99e6c53eb/48890776d2b21b5ae10000000a42189c.html): node Documents → Warehouse Tasks trong Monitor và quan hệ WO/WT.
- [SAP Help – Confirmation of Product Warehouse Tasks](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/02f7bb66616c4589a8e1115ab799e8f3.html): actual/remaining/difference quantities và exception.
- [SAP Help – Handling Differences When Picking for Warehouse Request](https://help.sap.com/docs/SAP_EXTENDED_WAREHOUSE_MANAGEMENT/3d97bec9bf1649099384bb8167df3cf2/88cdcb53ad377114e10000000a174cb4.html): pick thiếu, WT follow-up hoặc adjust delivery.
- [SAP Help – Outbound Delivery Order](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/0e6f4ddc5007423fb34d3bf189398031.html): picking, cancel picking, loading, PGI, GI reversal.
- [SAP Help – Goods Issue](https://help.sap.com/docs/SAP_SUPPLY_CHAIN_MANAGEMENT/dc8e3ce481cc493aad2145b99e6c53eb/c4c8cb53ad377114e10000000a174cb4.html): WT và những bước trước PGI.
- [SAP Help – Delivery Quantity Adjustment](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/4f5778408e844675e10000000a42189d.html): process code/quantity adjustment.
- [SAP Help – Cancellation of Picking](https://help.sap.com/docs/SAP_SUPPLY_CHAIN_MANAGEMENT/ce32eae1b3db423fb4625f3e41/4f414373dd89535be10000000a421937.html): putback và reverse picking trước GI.
- [SAP Help – Order Reduction](https://help.sap.com/docs/SAP_EXTENDED_WAREHOUSE_MANAGEMENT/3d97bec9bf1649099384bb8167df3cf2/7c39fab4cc9e440e8b6b1e100b29c642.html): giảm nhu cầu khi kho đã bắt đầu xử lý.
- [SAP Help – Delivery Processing](https://help.sap.com/docs/SAP_SUPPLY_CHAIN_MANAGEMENT/f41048b9ca054326bb9774db1d46e866/13cccb53ad377114e10000000a174cb4.html): inbound returns và outbound execution.
- [SAP Help – Difference Analysis](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/4cb4e7d24c1f1921e10000000a15822b.html): xử lý chênh thực sau WT/PI.
- [SAP Help – Processing of Physical Inventory Documents](https://help.sap.com/docs/SAP_SUPPLY_CHAIN_MANAGEMENT/f41048b9ca054326bb9774db1d46e866/4cb4e7d94c1f1921e10000000a15822b.html): stock count, recount và post differences.

**Kết luận:** để xử lý một tác vụ “treo”, đừng nhấn Confirm lặp theo cảm tính. Cần đối chiếu **WT–WO–ODO–HU/bin–GI–ERP** và một **snapshot thời điểm**. Ở ca `TM01/K01`, `DL-82` chỉ được lấy **25 chiếc một lần** dù RF gửi lại, `RT-08` nhập trả **5 chiếc một lần**, và tồn sau nghiệp vụ hoàn tất phải là **10 HU-81 + 15 HU-82 + 5 HU-RT08 = 30 chiếc**. Các nhánh partial pick, putback, QM hold, kiểm kê và interface lag phải thực hành **riêng**, rồi xác nhận **đúng bước còn thiếu**, không tạo thêm chứng từ để che lỗi trạng thái.
