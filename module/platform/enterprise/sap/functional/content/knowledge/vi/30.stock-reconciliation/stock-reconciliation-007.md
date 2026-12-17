# Truy nguyên chênh lệch do thông điệp chưa xử lý hoặc bước kho chưa xác nhận

## 1. Mục tiêu và phạm vi

Trong quy trình **Đối chiếu tồn kho**, số lượng trên SAP S/4HANA (hoặc SAP ERP) có thể khác số lượng trên SAP Extended Warehouse Management (**EWM**), trên báo cáo kho theo bin hoặc trên số liệu kiểm đếm tại cùng thời điểm. Một nguyên nhân phổ biến là nghiệp vụ đã diễn ra ở hệ thống nguồn nhưng **thông điệp tích hợp chưa được xử lý thành công**. Một nguyên nhân khác là hệ thống đã tạo **warehouse task (WT)** hoặc chứng từ giao/nhận nhưng **nhân viên kho chưa xác nhận tác nghiệp** hoặc chưa thực hiện bút toán **goods receipt (GR)/goods issue (GI)**. Hai nguyên nhân này cần xử lý khác nhau.

Bài thuộc mô-đun **SAP_FUNCTIONAL**: cấu hình, kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics trên SAP; đối chiếu dữ liệu chủ, chứng từ và bút toán xuyên phân hệ để phát hiện sai lệch. Phạm vi tập trung vào **MM-IM – LE – EWM**, có liên hệ **SD, PP, QM, FI/CO** khi chứng từ có tác động kế toán hoặc tồn kho bị giữ bởi bước nghiệp vụ khác.

Sau bài học, người học có thể:

1. Chuẩn hóa số liệu và xác định **chênh lệch thực** so với khác biệt do thời điểm, phạm vi stock hoặc mức độ chi tiết báo cáo.
2. Truy dấu nghiệp vụ theo luồng **ERP document ↔ delivery/warehouse request ↔ warehouse task ↔ goods movement ↔ qRFC/IDoc**.
3. Sử dụng đúng nhóm công cụ kiểm tra: **/SCWM/MON**, **/SCWM/PRDI**, **/SCWM/PRDO**, **SMQ1/SMQ2**, **SM58**, **WE02/WE05**, **BD87**, **SLG1**, báo cáo tồn và material document tại ERP.
4. Phân biệt **WT chưa xác nhận**, **GR/GI chưa post** và **GR/GI đã post nhưng thông điệp chưa cập nhật hệ thống còn lại**.
5. Đề xuất xử lý có kiểm soát, kiểm tra tính duy nhất của chứng từ và đối chiếu lại cả **số lượng, trạng thái, giá trị FI**.

**Giới hạn:** tên transaction được minh họa theo SAP S/4HANA on-premise/private edition và SAP EWM sử dụng SAP GUI. Trong **embedded EWM**, **decentralized EWM**, SAP S/4HANA Cloud hoặc tích hợp middleware, giao diện và công nghệ truyền tin có thể khác; chỉ sử dụng màn hình và cơ chế thực tế đang được kích hoạt. Những mã/giá trị trong ví dụ là giả định.

## 2. Hiểu đúng “lệch tồn”

### 2.1. Ba số tồn khác bản chất

| Góc nhìn | Dữ liệu biểu diễn | Câu hỏi cần hỏi |
|---|---|---|
| **MM-IM (ERP)** | Số dư vật tư theo plant, storage location, stock type, batch, special stock, chủ sở hữu... | ERP đã **post** goods movement nào và vào ngày hạch toán nào? |
| **EWM physical stock** | Quants/stock theo warehouse, storage bin, HU, batch, owner, entitled-to-dispose, stock type và các đặc tính có liên quan | Hàng đang được EWM ghi nhận ở đâu, số lượng bao nhiêu? |
| **EWM available/allocatable stock và tiến độ** | Phần lượng có thể dùng cho WT hoặc đã bị giữ/đặt trước; trạng thái open/confirmed WT, delivery và step | Lượng còn sẵn cho thao tác mới là bao nhiêu, công việc đã được hoàn tất chưa? |

**Physical stock** và **available stock** không phải lúc nào cũng bằng nhau. WT picking có thể giữ lượng cho nhiệm vụ và làm giảm lượng khả dụng cho một nhiệm vụ mới nhưng **không** đồng nghĩa goods issue đã được post và hàng đã rời tổng tồn ERP. Tương tự, **putaway WT chưa xác nhận** có thể để 40 EA tại goods-receipt area; hàng đã GR vẫn có thể tồn trong tổng stock EWM dù chưa nằm ở final bin.

### 2.2. Thống nhất khóa và thời điểm trước khi trừ số

Đối chiếu tối thiểu theo các chiều:

- **Thời điểm chốt:** múi giờ, thời điểm chạy báo cáo, ngày hạch toán (*posting date*), thời gian tạo tài liệu (*entry date/time*) và thời điểm đồng bộ; chênh lệch trong vài phút khi queue còn đang xử lý chưa tự động là lỗi.
- **Danh tính:** material/product ID, plant, storage location, warehouse number, *party entitled to dispose*, owner, batch/valuation type; chú ý quy đổi mã khi hệ thống nguồn và đích khác nhau.
- **Loại tồn:** unrestricted/quality/blocked, stock in transit, sales order stock, consignment, returns, đặc tính owner; không trộn stock đặc biệt vào stock sở hữu doanh nghiệp.
- **Đơn vị:** base unit, alternate unit, hệ số chuyển đổi, decimal precision; không cộng EA và BOX khi chưa chuyển cùng đơn vị.
- **Phạm vi kho:** một EWM warehouse có thể ánh xạ tới **nhiều ERP storage locations**; mapping availability group/stock type cần đúng. Không so một bin với toàn warehouse hoặc một storage location với tất cả kho.
- **Tình trạng chứng từ:** open, posted, reversed, canceled, partially processed, error queue; thống kê **net movements** theo đúng kỳ.

Với **cùng tập stock có thể so sánh** và tại thời điểm chốt `T`:

```text
Delta(T) = Stock_EWM(T) - Stock_ERP_IM(T)
Stock_EWM(T) = ERP_IM(T) + Delta(T)

Delta > 0: EWM đang ghi nhận nhiều hơn ERP.
Delta < 0: EWM đang ghi nhận ít hơn ERP.
Delta = 0: tổng lượng bằng nhau; vẫn có thể lệch bin/stock type/trạng thái.
```

Dấu của `Delta` chỉ giúp định hướng, **không đủ chứng minh nguyên nhân**: GR chưa sang ERP, GI chưa sang ERP, khác stock type hoặc trích xuất khác thời điểm đều có thể biểu hiện tương tự.

### 2.3. Bốn trạng thái không được đánh đồng

| Trạng thái | Có WT xác nhận? | Có GR/GI đã post? | ERP và EWM bắt buộc đã đổi tổng tồn giống nhau? |
|---|---|---|---|
| Warehouse request/delivery được tạo | Không nhất thiết | Chưa chắc | **Không** suy ra có thay đổi tổng tồn. |
| WT tạo nhưng chưa confirm | **Chưa** | Tùy nghiệp vụ | Phần lớn là vấn đề tiến độ/bin/reservation; tổng tồn có thể không đổi. |
| WT đã confirm nhưng delivery chưa post GI | **Có** | GI có thể **chưa** | Hàng có thể chuyển tới staging/GI bin trong EWM, nhưng chưa được xuất khỏi tổng tồn ERP. |
| GR/GI đã post ở hệ nguồn, message sang hệ kia chưa hoàn tất | Có thể có/không | **Có tại hệ nguồn** | **Có thể** phát sinh lệch tổng ERP–EWM cho đến khi thông điệp xử lý thành công. |

**Lưu ý ngoại lệ:** có các quy trình mà xác nhận WT kích hoạt posting bổ sung, như staging sản xuất, thao tác GI tự động hoặc storage control. Luôn kiểm tra **document flow** và customizing của đúng nghiệp vụ; không khẳng định rằng “xác nhận WT không bao giờ làm đổi số ERP”.

## 3. Bản đồ luồng chứng từ và thông điệp

### 3.1. Luồng inbound điển hình

```mermaid
flowchart TD
    PO["PO / Inbound Delivery ở ERP"] --> ID["EWM Inbound Delivery / Warehouse Request"]
    ID --> GR{"GR đã post tại hệ nào?"}
    GR -->|"Chưa"| PRE["Chưa tăng tổng tồn theo bước GR"]
    GR -->|"Đã post tại EWM"| EWMGR["EWM stock tăng ở GR area / work center"]
    EWMGR --> MSG["Delivery / goods movement message → ERP"]
    MSG --> QUE{"Thông điệp xử lý thành công?"}
    QUE -->|"Không"| DIFF["ERP chưa cập nhật: có thể lệch tổng tồn"]
    QUE -->|"Có"| ERPGR["ERP material document / stock cập nhật"]
    EWMGR --> PUT["Putaway WT"]
    PUT --> CONF{"WT xác nhận?"}
    CONF -->|"Chưa"| STG["Stock có thể còn ở GR area"]
    CONF -->|"Có"| BIN["Stock chuyển vào bin đích"]
    ERPGR --> REC["Đối chiếu cùng snapshot, material, stock type"]
    BIN --> REC
    STG --> REC
```

Trong tích hợp khác, ERP có thể **post GR trước** rồi gửi inbound/delivery hoặc thông tin tồn sang EWM. Vì vậy phải xác định **hệ phát sinh posting đầu tiên**, tránh mặc định chiều dữ liệu EWM → ERP.

### 3.2. Luồng outbound điển hình

```mermaid
flowchart TD
    OD["ERP Outbound Delivery / STO"] --> EODO["EWM Outbound Delivery Order"]
    EODO --> PWT["Picking WT được tạo"]
    PWT --> POK{"Picking WT confirm?"}
    POK -->|"Chưa"| OPEN["Open WT; chưa hoàn tất pick"]
    POK -->|"Có"| STG["Stock chuyển đến staging/GI area"]
    STG --> PGI{"PGI đã post?"}
    PGI -->|"Chưa"| NPGI["ERP stock thường chưa giảm theo delivery GI"]
    PGI -->|"Đã post ở EWM"| EMGI["EWM GI + outbound message"]
    EMGI --> QA{"ERP đã nhận/post?"}
    QA -->|"Chưa"| QERR["Queue pending/error; ERP chưa cập nhật"]
    QA -->|"Có"| RGI["ERP GI material document và stock giảm"]
```

**Picking hoàn tất ≠ PGI hoàn tất.** Goods issue posting mới là mốc nghiệp vụ xuất hàng; với outbound delivery thông dụng, material document có thể dùng movement type **601**, nhưng movement type thực tế còn phụ thuộc loại giao dịch (STO, production staging, returns…) và cấu hình.

### 3.3. Loại giao tiếp cần kiểm tra

| Kênh | Ví dụ phù hợp | Công cụ xác minh | Nguyên tắc |
|---|---|---|---|
| **qRFC** | Đồng bộ delivery/goods movement EWM–ERP, đặc biệt decentralized EWM | `SMQ1` (outbound của hệ đang xem), `SMQ2` (inbound của hệ đang xem), `/SCWM/MON` → Tools / Message Queue nếu có | Message có thứ tự và phụ thuộc nhau; xác nhận phía gửi **và** phía nhận. |
| **tRFC** | Lời gọi RFC không xếp hàng trong một số tích hợp | `SM58` | Kiểm tra lỗi kết nối/đích, transaction ID và việc đã xử lý. |
| **IDoc** | Những luồng qua ALE/EDI hoặc tích hợp đã thiết kế dùng IDoc | `WE02`/`WE05`, `BD87`, partner profile/port khi được phân quyền | `51` thường là lỗi ứng dụng, `53` thường là xử lý ứng dụng thành công, `64` là chờ xử lý. Không kết luận từ status đơn lẻ nếu chứng từ nghiệp vụ chưa được kiểm tra. |
| **Application Interface Framework/middleware** | Luồng có SAP AIF, Integration Suite hoặc hệ thống đối tác | App giám sát tương ứng, `SLG1`, correlation/message ID | Không cố tìm qRFC nếu cấu hình thực tế dùng kênh khác. |
| **EWM nội bộ** | WT, warehouse order, PPF action, delivery status | `/SCWM/MON`, `/SCWM/PRDI`, `/SCWM/PRDO` | Không phải mọi WT mở đều có queue EWM–ERP lỗi. |

Trong EWM cổ điển, **giao dịch hàng hóa gắn với delivery** được truyền bằng thông điệp delivery; các biến động khác như **posting change** hoặc chênh lệch kiểm kê có thể dùng **goods movement message** (ví dụ interface `/SPE/GOODSMVT_CREATE` theo một số phiên bản). **Không dùng cùng một kiểu thông điệp cho mọi quy trình** và không suy tên queue chỉ từ movement type.

## 4. Quy trình truy nguyên có hệ thống

### Bước 1. Tái hiện chênh lệch từ hai bản chụp đồng phạm vi

1. Chốt thời điểm `T0`, giờ hệ thống và kỳ hạch toán, lấy **Stock Overview / MMBE / MB52** hoặc ứng dụng tương đương tại ERP.
2. Từ `/SCWM/MON`, lấy **Stock and Bin** / warehouse stock hoặc node phù hợp theo product, batch, owner, stock type; xuất danh sách gồm tất cả **interim bins, GR area, GI area, HU và resource/TU** theo phạm vi được quản lý.
3. Đặt cùng đơn vị cơ sở và mapping giữa EWM `warehouse / party entitled / owner / stock type` và ERP `plant / storage location / stock category`.
4. Tính delta theo **material × plant/storage location × batch × stock type × owner** và sắp xếp giá trị chênh lớn nhất; giữ cả số liệu tổng lẫn số liệu theo bin.
5. Xem có tình trạng nghiệp vụ hợp lệ đang xử lý không: hàng đang đi đường, cross-system in-flight, HU đang làm việc, QM inspection hoặc posting change. Phải giải thích khác biệt hợp lệ trước khi ghi “lệch kho”.

Mẫu sheet đối chiếu:

| Product | Plant/SLoc | Batch | ERP stock (EA) | EWM stock tương ứng (EA) | Delta (EA) | Cut-off |
|---|---|---|---:|---:|---:|---|
| FG-200 | PL01 / E001 | B24 | 200 | 240 | **+40** | 10:00 ngày 04/01/2027 |

**Đây là ví dụ giả định;** `E001` là storage location ví dụ được mapping tới kho EWM `WH01`. Trong vận hành, nếu hai hệ thống lấy snapshot lệch nhau vài phút, phải lưu lại cả thời gian cập nhật mới nhất và phân loại `in transit / pending` trước khi quyết định xử lý.

### Bước 2. Lần theo chứng từ ứng với số lượng chênh

Bắt đầu từ dấu và trị tuyệt đối của delta, truy các biến động có số lượng tương ứng trong khoảng `T0`:

- **ERP:** tra `MB51` hoặc **Display Material Document** theo material, plant, storage location, movement date, delivery/PO/order; ghi **material document number + fiscal year + item**, movement type, quantity, reversal status và accounting document nếu có.
- **EWM inbound:** trong `/SCWM/PRDI` kiểm tra inbound delivery, GR status, số lượng GR, HU, stock type, putaway status, open WT, log; trong `/SCWM/MON` xem stock ở GR area và các bin.
- **EWM outbound:** trong `/SCWM/PRDO` kiểm tra outbound delivery order, picking status, loading/status, **goods issue status**, số lượng thực GI, delivery document flow.
- **EWM WT/WO:** xem số WT, warehouse order, source/destination bin, created/confirmed quantity, difference/exception code, thời điểm và người xác nhận; phân biệt **open** với **confirmed**. Một WT được tạo chưa chứng minh hàng đã di chuyển.
- **Hệ tích hợp:** tra message/queue theo **document reference** và khoảng thời gian, tìm message đầu tiên tạo/đổi chứng từ. Kiểm tra log gửi/nhận và các thông điệp tiền nhiệm cùng queue.

Ví dụ bảng nối khóa:

| Tầng | Khóa đối chiếu | Kết quả ví dụ |
|---|---|---|
| ERP PO / delivery | Số chứng từ + item | `45001234/10` → `18002001/10` |
| EWM inbound delivery | EWM document + item / ERP reference | `19003001/10` |
| EWM GR | Số lượng đã post + thời điểm | `40 EA, 09:10` |
| WT putaway | WT number, source/destination, status | `30004001`, GR-AREA → A-01, **Open** |
| Message | Queue/message ID, RFC destination, system, status | `Q-EXAMPLE-01`, **SYSFAIL** (mã giả định) |
| ERP material document | Document + fiscal year + item | **Chưa có** trước khi xử lý message; có sau khi xử lý thành công |

Các khóa ở bảng là **ký hiệu bài tập**, không phải mẫu ID thực tế và không hàm ý queue tên `Q-EXAMPLE-01` tồn tại trong SAP.

### Bước 3. Kiểm tra thông điệp ở cả hai phía

Khi có cơ sở nghi ngờ chênh lệch do truyền tin:

1. Xác định **nguồn và đích** bằng system/client và logical system. Ở **hệ gửi**, mở **SMQ1** xem outbound queues; ở **hệ nhận**, mở **SMQ2** xem inbound queues. Không nhầm rằng SMQ1 luôn là ERP hay SMQ2 luôn là EWM.
2. Nếu có **/SCWM/MON → Tools → Message Queue**, dùng để đọc context nghiệp vụ (warehouse, delivery, stock), sau đó đi vào chi tiết kỹ thuật theo quyền.
3. Ghi **queue name, LUW/unit, destination, status, time, function module hoặc message class/number, error text**. Đối chiếu document reference trong payload/log; không cần trích xuất nội dung nhạy cảm ngoài phạm vi điều tra.
4. Phân biệt hàng đợi **error/STOP/SYSFAIL** với hàng đợi **READY/WAITING** đang chờ xử lý hợp lệ hoặc bị chặn bởi **một LUW lỗi đứng trước**. Không giải quyết các message sau khi tiền nhiệm chưa khôi phục tính nhất quán.
5. Nếu không có qRFC trong luồng này, kiểm tra **SM58**, **WE02/WE05/BD87**, application log **SLG1** hoặc hệ middleware theo kiến trúc thật.
6. Tìm **nguyên nhân gốc**: RFC destination/tài khoản/authorization, kết nối, khóa lệnh, hệ đích không có material/batch/storage location, mapping UoM, tồn âm không được phép, kỳ hạch toán đóng, inbound/outbound delivery sai status, thiếu customizing, thiếu stock hoặc duplicate object.
7. Sau khi sửa nguyên nhân, **reprocess có kiểm soát** theo phương pháp SAP cho đúng loại message; theo dõi **tới trạng thái kết thúc ở hệ đích** và đối chiếu chứng từ nghiệp vụ. Không chỉ xem queue đã biến mất ở hệ gửi.

**Không xóa queue/LUW, chỉnh database hoặc tự post bù bằng MIGO** để làm cho delta về 0 khi chưa xác nhận message có thể được chạy lại. Nếu thông điệp đã post ở phía đích nhưng acknowledgment thất bại, chạy lại có thể tạo **duplicate** hoặc lỗi duplicate; kiểm tra chứng từ và cơ chế idempotency trước.

### Bước 4. Kiểm tra bước kho chưa xác nhận

Khi chênh lệch chỉ xuất hiện theo bin, available stock hoặc trạng thái delivery:

1. Tra **open warehouse tasks** trong `/SCWM/MON`; xem destination bin, HU, resource, warehouse order, planned versus confirmed quantity và exception code.
2. Kiểm tra **thực tế vật lý**: hàng còn ở GR/GI area hay đã đưa lên bin; có dán nhãn HU đúng không, có serial/batch/stock type khác không, có task bị hủy rồi tạo lại không?
3. Nếu **WT chưa thực hiện**, giao đúng warehouse operator thực hiện; nếu **đã thực hiện vật lý nhưng chưa ghi xác nhận**, xác minh bằng scan/biên bản để xác nhận lại theo luồng nghiệp vụ được cấp quyền. Không đánh dấu Confirm giả khi hàng chưa chuyển.
4. Nếu **WT confirmed** nhưng delivery GR/GI chưa post, xác định bước kế tiếp (GR posting, PGI, warehouse order packing/loading, PPF/background job) và xử lý phần đang chờ; **không** kết luận rằng chỉ cần xác nhận thêm một WT.
5. Nếu có **exception** như shortage/difference, xem Difference Analyzer, posting change, physical inventory document và approval xử lý chênh lệch theo quy trình được cấp quyền.
6. Sau khi hoàn tất, lấy lại stock theo **tất cả bin** và theo **delivery status**; so tổng EWM và ERP trước/sau để xác nhận có thực sự cần posting sang ERP hay chỉ chuyển vị trí nội bộ.

### Bước 5. Đối chiếu chứng từ và kế toán sau xử lý

Kiểm tra ba lớp:

- **Số lượng:** hàng có đúng material/batch, base UoM, stock type, owner, SLoc và số dư cuối không? Dùng delta mới tại `T1` sau khi tất cả messages trong phạm vi đã xử lý.
- **Trạng thái:** delivery GR/GI đúng status; WT open/confirmed thực tế; queue không còn error/blocked; không còn error process/reversal pending.
- **Giá trị tài chính:** với goods movement có valuation impact, có **material document và accounting document** ở ERP/S/4HANA tương ứng hay chưa? Mốc ghi nhận có đúng kỳ? Biến động nội bộ giữa bin EWM thường **không** tạo bút toán FI; luồng nghiệp vụ như GR/GI có thể tạo chứng từ MM/FI tùy loại movement/valuation.

Nếu delta lượng bằng 0 nhưng chênh giá trị còn tồn tại, chuyển điều tra sang **price control, material ledger, FI posting, reversal, GR/IR, kỳ kế toán, stock in transit, special stock**, không tạo thêm bút toán kho để che lệch kế toán.

## 5. Chẩn đoán nhanh theo triệu chứng

| Triệu chứng quan sát | Giả thuyết ưu tiên | Bằng chứng cần tìm | Hướng xử lý |
|---|---|---|---|
| EWM nhiều hơn ERP đúng lượng GR mới | GR đã post EWM, delivery/goods movement message về ERP bị treo | GR status posted; queue error; thiếu ERP material document | Sửa root cause rồi xử lý queue; xác minh ERP posting một lần. |
| EWM ít hơn ERP đúng lượng GI | GI đã post EWM nhưng ERP chưa nhận | EWM GI posted, outbound qRFC pending, ERP chưa có GI document | Khôi phục thông điệp, kiểm tra trạng thái delivery và chứng từ ERP. |
| EWM stock tổng = ERP nhưng bin A thiếu 40 EA | Putaway WT open; hàng còn GR area | Stock GR area +40, destination bin thiếu 40, WT unconfirmed | Kiểm tra vật lý, xác nhận WT đúng; không tạo GR bổ sung. |
| ERP tổng = EWM tổng nhưng EWM available stock giảm | Picking WT đã reserve stock hoặc stock type khác | WT open, reservation, difference/stock type | Hoàn tất hoặc hủy WT theo nghiệp vụ; không chỉnh stock ERP. |
| Picking WT confirmed nhưng delivery chưa GI | PGI chưa post, packing/loading/step còn mở | `/SCWM/PRDO`: picking complete, GI not posted | Hoàn tất bước được yêu cầu, post GI nếu thực tế đã xuất. |
| Queue không lỗi nhưng thiếu delivery mới | Chưa gửi, chờ PPF/background job, sai phạm vi lọc, lỗi middleware | Job/PPF action, source document status, application log | Xử lý điểm chưa tạo/gửi message; không “retry” queue chưa tồn tại. |
| Queue lặp SYSFAIL vì material/batch | Master data mapping hoặc batch chưa replicated | Error text, mã ở hai hệ, validity | Sửa/đồng bộ master data rồi reprocess. |
| Lệch đúng một lượng có dấu ngược sau correction | Duplicate/replay hoặc reversal thiếu/đôi | Material documents cùng reference và timestamps | Truy vết từng posting, hoàn tác đúng chứng từ gốc qua nghiệp vụ được duyệt. |
| ERP/EWM stock type lệch nhưng tổng sở hữu bằng nhau | Posting change/QM usage decision chưa hoàn tất hoặc chưa đồng bộ | Stock-category mapping, inspection status, posting change message | Hoàn tất hoặc truyền posting change chính xác; so lại theo stock type. |
| ERP FI thiếu bút toán trong khi EWM đã làm xong WT | WT có thể chỉ thay đổi vị trí trong kho | Không có GR/GI ERP-relevant, chưa material doc | Xác minh loại bước; chỉ đòi FI document nếu nghiệp vụ có valuation impact. |

**Nguyên tắc chẩn đoán:** đối chiếu **status thực của chứng từ**, không suy từ việc màn hình người dùng báo “saved”, “created” hay “picking completed”.

## 6. Ca thực hành A: GR đã post tại EWM, thông điệp về ERP bị kẹt

### 6.1. Dữ kiện cố định

Ngày **04/01/2027**, doanh nghiệp vận hành kho **WH01** (EWM) ánh xạ với plant **PL01**, storage location **E001** (ERP). Sản phẩm **FG-200**, batch **B24**, đơn vị **EA**, stock unrestricted, cùng owner/party entitled-to-dispose. Không có special stock, movement khác hay lỗi quy đổi trong khoảng thử.

- **09:00:** ERP IM tồn **200 EA**; EWM physical stock có **200 EA** ở bin `A-01`.
- **09:10:** inbound delivery `INB-7001` được post **GR 40 EA** tại **EWM**, hàng vào `GR-AREA`. Theo mô hình tích hợp giả định, việc cập nhật ERP phụ thuộc **outbound qRFC từ EWM**.
- **09:12:** thông điệp chuyển GR 40 EA sang ERP gặp **SYSFAIL** do cấu hình/mapping dữ liệu đích chưa hợp lệ. ERP chưa tạo material document phản ánh 40 EA này.
- **09:15:** EWM đã tạo putaway WT `WT-8101`, `GR-AREA → A-01`, **status Open**; nhân viên chưa chuyển hàng vật lý.
- **10:00:** hai bên được đối chiếu tại cùng thời điểm; không có movement khác.

Hãy xác định: (a) tổng EWM, tổng ERP, delta; (b) phân bố EWM theo bin; (c) vì sao có hai vấn đề nhưng chỉ một vấn đề giải thích chênh lệch tổng EWM–ERP; (d) thứ tự khôi phục và bằng chứng kết thúc.

### 6.2. Kết quả tự đối chiếu trước khi sửa

| Mốc | ERP IM (EA) | EWM bin A-01 (EA) | EWM GR-AREA (EA) | Tổng EWM (EA) | Delta = EWM − ERP |
|---|---:|---:|---:|---:|---:|
| 09:00 – trước GR | 200 | 200 | 0 | 200 | **0** |
| 09:10 – GR EWM đã post | 200 | 200 | 40 | 240 | **+40** |
| 10:00 – queue lỗi, WT chưa confirm | 200 | 200 | 40 | 240 | **+40** |

Kiểm tra số học:

```text
EWM = 200 (A-01) + 40 (GR-AREA) = 240 EA
ERP = 200 EA
Delta = 240 - 200 = +40 EA
```

**Kết luận nguyên nhân:**

- **Queue lỗi** khiến ERP thiếu 40 EA dù EWM đã post GR: đây là nguyên nhân **chênh lệch tổng tồn**.
- **WT chưa xác nhận** khiến 40 EA còn ở GR-AREA, chưa lên A-01: đây là nguyên nhân **lệch vị trí và tiến độ putaway**, không phải một lần GR bổ sung. Nếu chỉ nhìn A-01 = 200 so ERP = 200 thì dễ kết luận sai rằng hai hệ thống đã khớp.

### 6.3. Các bước khôi phục và kết quả kỳ vọng

1. Trong `/SCWM/PRDI` xác nhận `INB-7001` đã post GR 40 EA đúng stock type; lấy timestamp và document references.
2. Mở `/SCWM/MON` xem total physical stock = 240 EA, 40 EA ở GR-AREA và `WT-8101` Open.
3. Dùng `SMQ1` tại EWM, `SMQ2` tại ERP (đúng với giả định luồng này); xác định queue, LUW, RFC destination và nguyên nhân SYSFAIL. Xác minh ERP **chưa có material document** cho 40 EA.
4. Sau khi người có quyền sửa **root cause** của mapping, xử lý lại **đúng LUW** qua chức năng quản trị chuẩn. Đọc trạng thái xử lý ở ERP; xác nhận **chỉ một** material document ERP tương ứng 40 EA được post. Chụp stock ERP **240 EA**.
5. Nhân viên kho thực sự chuyển 40 EA từ GR-AREA đến A-01 và xác nhận `WT-8101` theo đúng destination bin. EWM total stock **không đổi**, nhưng phân bố đổi thành A-01 **240 EA**, GR-AREA **0 EA**.
6. Lấy snapshot `T1` cùng phạm vi: ERP = EWM = 240 EA, delta = 0; inbound status/WT/queue khớp và material document/FI được kiểm tra theo cấu hình.

| Mốc | ERP | EWM A-01 | EWM GR-AREA | Tổng EWM | Delta |
|---|---:|---:|---:|---:|---:|
| Sau xử lý qRFC, trước putaway confirm | **240** | 200 | 40 | 240 | **0** |
| Sau putaway confirm | **240** | **240** | **0** | 240 | **0** |

**Không sửa bằng:** MIGO nhập thêm 40 EA trực tiếp ở ERP trong khi queue vẫn có thể chạy lại; tạo GR thứ hai trong EWM; xác nhận WT mà hàng chưa đặt ở A-01; xóa queue chỉ để hết SYSFAIL; điều chỉnh inventory difference để ép hai số bằng nhau.

## 7. Ca thực hành B: picking chưa xác nhận, sau đó GI chưa đồng bộ

**Đây là ca độc lập với ca A; không cộng tồn hay chứng từ của hai ca.**

Kho `WH02` quản lý sản phẩm `FG-300` tại plant `PL02`, storage location `E002`. Đầu kỳ ERP và tổng EWM đều có **180 EA**, trong đó 180 EA tại pick bin `B-01`. Outbound delivery cần giao **30 EA**.

| Mốc xử lý | ERP IM (EA) | Tổng EWM (EA) | Vị trí EWM | Ý nghĩa |
|---|---:|---:|---|---|
| 1. Chỉ tạo picking WT 30 EA, **Open** | 180 | 180 | 180 EA B-01; có lượng được giữ cho WT | Chưa có GI, tổng hai hệ thống vẫn bằng nhau. |
| 2. Picking WT **confirmed**, chưa PGI | 180 | 180 | 150 EA B-01; 30 EA GI staging | Kho đã chuyển nội bộ, nhưng hàng vẫn nằm trong phạm vi tồn trước PGI. |
| 3. EWM post PGI 30 EA, ERP queue lỗi | 180 | **150** | 150 EA còn lại trong EWM | EWM đã GI, ERP chưa giảm: **Delta = −30**. |
| 4. ERP nhận đúng thông điệp GI | **150** | **150** | 150 EA EWM | Delta = 0; ERP có goods movement phù hợp. |

Phân biệt **ba câu hỏi**: WT đã confirm chưa, PGI đã post chưa, và thông điệp cập nhật ERP đã đến chưa. Tại bước 2, **không tạo 601 thủ công** vì delivery PGI chưa chạy; tại bước 3, **không post 601 thủ công** nếu queue GI có thể được xử lý lại. Phải tra EWM outbound delivery `/SCWM/PRDO`, WT, message và material document của ERP theo thứ tự.

Khi có sản xuất staging, cross-docking, STO hoặc goods issue qua EWM đặc thù, bước WT confirm có thể kích hoạt GI/posting change; vì vậy bảng trên chỉ áp dụng **kịch bản outbound delivery với bước PGI tách riêng** đã nêu.

## 8. Truy nguyên lỗi khó hơn

### 8.1. Queue chưa thấy hoặc message bị chặn phía trước

Không phải mọi mismatch đều có một queue tên đúng số delivery. Có thể:

- Chưa thực hiện **PPF action/job** tạo hoặc gửi message: không có outbound queue nào để retry.
- Một LUW trong **cùng chuỗi serialization** bị lỗi trước, nên các LUW mới **WAITING** dù dữ liệu của chúng đúng.
- Queue đã chạy nhưng thông điệp nhận ở middleware hoặc inbound application **rejected**, nên phải truy tiếp log phía nhận.
- RFC destination kết nối được nhưng người dùng kỹ thuật thiếu quyền hoặc khóa business object khiến hệ thống đích từ chối.
- Người vận hành đã reprocess rồi nhưng báo cáo ERP/EWM vẫn dùng dữ liệu cache hoặc snapshot trước khi queue hoàn tất.

Hướng xử lý: xác nhận có **source business event**, **trigger**, **outbound message**, **inbound execution**, **target material document**, **acknowledgment** và **stock post-state** theo đúng trình tự. Ghi rõ bước đầu tiên không đạt.

### 8.2. Chứng từ đã post nhưng document flow lỗi

Có trường hợp EWM đã post GI và giảm stock nhưng outbound delivery order không cập nhật liên kết/document flow, khiến ERP **chưa nhận confirmation message** dù qRFC chưa tồn tại. Cần dùng **check/log/document flow correction** có hỗ trợ chính thức, nhờ đội phụ trách EWM rà soát và chỉ sửa đúng theo quy trình hãng. Không tạo GI lặp vì EWM stock đã giảm. Điều tra này khác với lỗi qRFC thông thường.

### 8.3. QM, batch, serial và HU

Nếu hàng đang ở **quality inspection stock** hoặc lot inspection chưa quyết định, ERP unrestricted stock có thể thấp hơn EWM physical total dù tổng bao gồm quality stock vẫn đúng. Kiểm tra **inspection lot, stock type/availability group, usage decision và posting change** trước khi xem đó là quantity discrepancy.

Batch và serial phải đối chiếu ở **đúng material/stock segment**. Một HU được dời bằng WT nhưng chưa confirm có thể ở resource/GR staging thay vì destination bin; không lấy HU location dự kiến làm vị trí đã nhận. Số lượng theo batch có thể lệch trong khi tổng vật tư bằng nhau.

### 8.4. Inventory differences và Stock Comparison ERP

EWM có công cụ **Stock Comparison ERP** để so tồn và trong một số phiên bản có chức năng posting chênh lệch **ở ERP**. Đây **không** phải thao tác sửa mặc định cho mọi mismatch. Nếu nguyên nhân là qRFC chưa xử lý, công cụ correction có thể làm phát sinh bút toán ERP bổ sung rồi thông điệp gốc đến sau đó gây lệch ngược hoặc duplicate. Chỉ dùng chức năng correction sau khi đã chứng minh không còn nghiệp vụ/message đang chờ, đã phê duyệt kết quả kiểm kê và hiểu tác động FI/CO.

Với phát hiện thiếu hàng vật lý thực sự, xử lý theo **physical inventory/difference analyzer** và phê duyệt hạch toán chênh lệch; không dùng WT confirmation giả hoặc xóa chứng từ lịch sử.

## 9. Checklist nghiệm thu và nhật ký điều tra

### 9.1. Bảng nghiệm thu

| Lớp kiểm tra | PASS khi nào? | Nguồn bằng chứng |
|---|---|---|
| Scope | ERP/EWM so cùng product, plant/SLoc mapped, batch, owner, stock type, UoM, thời điểm | Snapshot mapping và stock extract. |
| Chứng từ nguồn | Xác định đúng PO/delivery/STO/order và trạng thái GR/GI | ERP delivery; `/SCWM/PRDI` hoặc `/SCWM/PRDO`. |
| Warehouse tasks | Open/confirmed quantity và bin/HU khớp thực tế | `/SCWM/MON`; RF/WT log. |
| Interface | Không còn message liên quan lỗi/chờ không giải thích; message đã tạo đúng chứng từ đích | `SMQ1/SMQ2` hoặc integration monitor; log xử lý. |
| Document uniqueness | Một biến động nghiệp vụ có đúng số lần post và reversal được phép | Material document + fiscal year + item; EWM document flow. |
| Inventory | Sau cut-off `T1`, delta theo scope bằng 0 hoặc chênh lệch còn lại có nguyên nhân hợp lệ đã thống nhất | ERP/EWM stock extract và bảng delta. |
| Accounting | Có FI/accounting document cho movement valuation-relevant hoặc giải thích được tại sao không có | Chứng từ kế toán và kỳ hạch toán. |
| Audit | Ghi thời gian, người xử lý, căn nguyên, thao tác, ảnh trước/sau, xác nhận kho và SAP support | Incident/ticket và nhật ký xử lý. |

### 9.2. Mẫu nhật ký xử lý

```text
Mã sự cố:                INV-CASE-001
Cut-off T0:             04/01/2027 10:00 (múi giờ xác nhận)
Product / Batch:        FG-200 / B24
ERP Plant / SLoc:       PL01 / E001
EWM Warehouse:          WH01
ERP stock T0:           200 EA
EWM stock T0:           240 EA
Delta T0:               +40 EA
Business reference:     INB-7001
Bước kho:               WT-8101 Open, 40 EA GR-AREA → A-01
Thông điệp:             <queue ID/LUW thực tế>, SYSFAIL
Nguyên nhân xác minh:   <error message + mapping/screenshot>
Biện pháp:              <sửa nguyên nhân + reprocess đúng LUW>
ERP material document:  <số/năm/item; một lần post>
WT confirmation:        <số, giờ, người xác nhận>
Cut-off T1:             <ngày/giờ>
ERP / EWM tại T1:       240 EA / 240 EA
Delta T1:               0 EA
Đối chiếu FI:           <số accounting document / lý do không phát sinh>
Người xác nhận:         <MM-IM, kho EWM, tích hợp, FI nếu cần>
```

Trong thực tế, ghi **mã thông điệp lỗi, tài liệu gốc, tài liệu đích và thời điểm** là quan trọng nhất. Tên queue, warehouse task và material document là những đối tượng khác nhau; không nhầm dùng một ID của tầng này để suy ra tầng còn lại.

## 10. Bài tự kiểm tra nhanh

1. ERP = 500 EA; EWM bin chính = 460 EA và GR area = 40 EA; tổng EWM = 500 EA. Có thể kết luận ERP đang thiếu 40 EA không? Vì sao?
2. Khi outbound WT picking **confirmed** và hàng đã vào GI staging nhưng **PGI chưa post**, cần sửa tồn ERP hay tiếp tục bước nghiệp vụ nào?
3. Một inbound delivery đã post GR 20 EA ở EWM, message qRFC đang SYSFAIL và ERP chưa có material document. Hành động nào có nguy cơ làm phát sinh double receipt?
4. Cả ERP và EWM đều hiện 100 EA, nhưng ERP unrestricted = 100 trong khi EWM 60 unrestricted + 40 quality stock. Tổng đúng có đủ kết luận stock type đúng không?
5. Tại sao một queue `READY` có thể không chạy mặc dù bản thân message không có lỗi?
6. Sau khi xử lý message, delta = 0 nhưng kế toán chưa nhìn thấy giá trị nhập kho. Các chứng từ và điều kiện nào cần kiểm tra?

**Gợi ý tự đối chiếu:** (1) Không, tổng EWM = 500; phải nhìn cả interim bin. (2) Kiểm tra delivery và post PGI theo quy trình khi hàng thực sự đã xuất. (3) Post thêm GR thủ công trong ERP hoặc replay không kiểm tra chứng từ đích. (4) Không; phải mapping stock type và trạng thái QM. (5) Có LUW lỗi/serialization đứng trước, thiếu scheduler hoặc dependency. (6) Material document, accounting document, movement valuation, posting period, GR/IR, stock valuation, lỗi tích hợp FI.

## 11. Nguồn tra cứu SAP

Các liên kết sau mô tả cơ chế tiêu chuẩn; khi thao tác cần đọc tài liệu tương ứng **SAP S/4HANA release, EWM embedded/decentralized, giao diện và customizing** đang dùng:

- [SAP Help — Quant và mapping stock EWM–ERP, Stock Comparison ERP](https://help.sap.com/docs/SAP_EXTENDED_WAREHOUSE_MANAGEMENT/3d97bec9bf1649099384bb8167df3cf2/4bc49585921f4c88e10000000a42189e.html).
- [SAP Help — Communication of Goods Movements from EWM to SAP ERP](https://help.sap.com/docs/SAP_SUPPLY_CHAIN_MANAGEMENT/ce32eae1b3db423fb4625f3d692cae6f/9df36e12019b499fa616a2314edf0c1a.html).
- [SAP Help — EWM Goods Issue (WT confirmation và bước post GI)](https://help.sap.com/docs/SAP_SUPPLY_CHAIN_MANAGEMENT/dc8e3ce481cc493aad2145b99e6c53eb/c4c8cb53ad377114e10000000a174cb4.html).
- [SAP Help — Product Warehouse Task, các trạng thái và chênh lượng khi confirm](https://help.sap.com/saphelp_SCM700_ehp02/helpdata/en/76/cdcb53ad377114e10000000a174cb4/content.htm?no_cache=true).
- [SAP Help — Confirmation of Product Warehouse Tasks](https://help.sap.com/saphelp_ewm700_ehp02/helpdata/en/02/f7bb66616c4589a8e1115ab799e8f3/content.htm?no_cache=true).
- [SAP Help — Shipping related Warehouse Monitor, transaction /SCWM/MON](https://help.sap.com/docs/SUPPORT_CONTENT/sewm/5007031381.html).
- [SAP Help — Outbound Scenarios, tra delivery/queue và document flow](https://help.sap.com/docs/SUPPORT_CONTENT/erpscm/3362168846.html).
- [SAP Help — Document Flow Checks for Outbound Process](https://help.sap.com/docs/SUPPORT_CONTENT/sewm/3354621878.html).
