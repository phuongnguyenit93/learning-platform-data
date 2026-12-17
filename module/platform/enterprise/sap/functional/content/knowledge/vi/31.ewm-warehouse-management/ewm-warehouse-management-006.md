# Ghi nhận thiếu hàng khi xác nhận warehouse task và kiểm tra số lượng còn mở

## 1. Vì sao xác nhận thiếu phải gắn với lượng còn mở?

Ở kho triển khai **SAP Extended Warehouse Management (SAP EWM)**, người lấy hàng nhận nhiệm vụ chuyển **25 chiếc** từ vị trí nguồn ra khu vực tập kết giao. Nếu nhân viên thực sự lấy được **23 chiếc**, việc nhập “25 đã xác nhận” để hoàn thành màn hình sẽ tạo ra một dữ liệu sai; nhưng nếu ghi nhận “23 đã lấy” mà không giữ dấu vết **2 chiếc chưa hoàn tất**, yêu cầu giao hàng cũng có thể bị đóng thiếu. Sai lệch sẽ lan sang tồn theo HU/bin, xác nhận warehouse task, outbound delivery, hàng đã xuất, chứng từ FI và đối chiếu khách hàng.

Bài thuộc chương **Quản lý kho SAP EWM** trong module `SAP_FUNCTIONAL`. Mục tiêu không phải chỉ biết nút *Confirm Warehouse Task*, mà là giải thích được mối liên hệ **delivery requirement → warehouse task (WT) → confirmed quantity/difference → outstanding quantity → stock/HU → goods issue (GI/PGI)**. Người học có thể:

1. Phân biệt **lượng được yêu cầu, lượng đã lấy/xác nhận, lượng chênh lệch và lượng còn mở** ở đúng từng cấp chứng từ.
2. Xử lý trường hợp warehouse task yêu cầu **25 chiếc** nhưng chỉ lấy được **23**, bảo lưu **2 chiếc chưa được đáp ứng**, đồng thời phân biệt thiếu hàng vật lý với chưa hoàn thành picking.
3. Kiểm tồn vị trí **A01/A02**, kiện **HU-81/HU-82**, trạng thái chất lượng và tính sẵn dùng của lô **L8**; không suy tồn khả dụng chỉ từ tổng tồn vật lý.
4. Chặn việc máy quét gửi lặp xác nhận lấy **25 chiếc** của **DL-82** gây trừ kho hoặc tăng số lượng pick lần hai.
5. Xử lý tình huống khác: đã lấy **25 chiếc** nhưng khách giảm nhu cầu còn **20** trước xuất; trả đúng **5 chiếc** về A02 theo chứng từ, không nhầm đó là thiếu picking.
6. Lưu test evidence liên kết EWM với **delivery/ERP IM–FI** và nghiệm thu theo bước với quyền phù hợp.

**Dữ liệu thực hành:** `PRACTICE_CONTEXT_ID=thuong-mai`, tình huống **TM-08 · Từ đơn mua đến khóa sổ công ty thương mại**. Phạm vi ca là công ty **TM01**, kho **K01**, tháng **06/2026**, giờ Việt Nam, hàng **HH-08** tính bằng **chiếc**, lô **L8**. Tệp thực hành đã xác định các phép thử kho phải **đặt lại trạng thái ban đầu trước mỗi nhánh**; vì vậy các nhánh thiếu 2, kiểm tra chất lượng 5, giảm yêu cầu còn 20 và luồng chính có RT-08 **không được cộng dồn**.

**Giới hạn áp dụng:** SAP EWM có thể chạy embedded hoặc decentralized, dùng các loại warehouse process, cấu hình exception code, xác nhận một phần, tạo task tiếp, giao diện RF/Fiori khác nhau. Những trạng thái kỹ thuật, khóa chứng từ và đường posting cụ thể cần được kiểm theo **warehouse number, system release, integration model và customizing** của doanh nghiệp. Bài dùng mã của tình huống như **mã nghiệp vụ mô phỏng**; không khẳng định `DL-82` chính là SAP outbound delivery order number hay một WT ID thật.

## 2. Bốn tầng số lượng không được đồng nhất

### 2.1. Từ yêu cầu giao hàng đến vị trí lưu trữ

| Đối tượng | Vai trò | Số cần đọc | Điều dễ nhầm |
|---|---|---|---|
| **ERP outbound delivery / EWM outbound delivery order** | Nhu cầu giao khách, dòng hàng và trạng thái fulfillment | Requested/delivery quantity, picked quantity, goods issue quantity, item status | Có delivery 25 chưa có nghĩa đã lấy hoặc xuất 25 |
| **Warehouse request / warehouse task (WT)** | Yêu cầu kho và tác vụ di chuyển hàng từ source bin/HU sang destination bin hoặc staging | WT planned/requested quantity, actual confirmed quantity, difference, completion status | WT confirmed with difference có thể đã đóng **task gốc** nhưng yêu cầu **2 chiếc** vẫn chưa được đáp ứng |
| **Handling unit (HU) và storage bin** | Vị trí vật lý/đơn vị đóng gói chứa hàng | Stock by HU, bin, batch, stock type, available/reserved quantity | Trừ hàng khỏi bin nguồn không nhất thiết là trừ khỏi tồn toàn kho |
| **Goods issue (PGI/GI) và ERP material document** | Xác nhận hàng rời khỏi tồn theo nghiệp vụ xuất giao | Actual goods-issued quantity, posting date, document flow | Xác nhận pick 23 không đồng nghĩa đã PGI 23 |
| **Business requirement còn mở** | Phần khách cần nhưng kho chưa đáp ứng | Requested quantity trừ fulfilled/confirmed theo đúng cấp | Ghi difference 2 không được hiểu là hủy nhu cầu 2 nếu chưa có phê duyệt |

Trong **nhánh lấy thiếu** của tình huống:

```text
Yêu cầu pick / WT:             25 chiếc HH-08
Số lấy thực tế:                23 chiếc
Phần chưa được lấy:             2 chiếc

Đối chiếu cấp yêu cầu:
25 = 23 đã lấy + 2 còn phải giải quyết
```

**Không gán máy móc công thức `open WT = 25 − 23` cho mọi cấu hình.** Trong SAP EWM, tùy cách xác nhận chênh lệch, **WT gốc** có thể còn xử lý hoặc đã được xác nhận hoàn tất với difference; hệ thống có thể sinh **WT tiếp theo** hoặc giữ **outstanding warehouse request/delivery quantity**. Điều bắt buộc là **2 chiếc còn thiếu phải truy được trong một trạng thái chưa đáp ứng hoặc một quyết định nghiệp vụ được phê duyệt**, không bị “biến mất” khi WT gốc đóng.

### 2.2. “Thiếu lấy” không tự đồng nghĩa “tồn kho thất thoát”

Một nhân viên chỉ lấy được 23/25 có thể do:

- **Không tìm thấy 2 chiếc** ở đúng HU/bin được chỉ định dù tồn hệ thống hiển thị đủ.
- Có **2 chiếc đang bị giữ kiểm tra/blocked**, không được phép lấy.
- Một phần hàng ở **bin khác**, cùng lô nhưng cần task/route mới.
- Thiết bị quét, HU, bin, batch, serial number hoặc **authorization** không khớp.
- Hàng đã **được lấy vật lý** nhưng bước xác nhận điện tử thất bại hoặc bị kẹt queue.
- Có chênh lệch kiểm kê thật cần xử lý theo **difference/physical inventory** có phê duyệt.

Kết luận đúng trước khi điều tra: **`PICK_SHORT_2_UNRESOLVED`**, chứ không tự ghi **inventory loss = 2 chiếc** và không tự điều chỉnh giá trị tồn/FI.

### 2.3. Công thức nhìn theo tầng, không cộng trùng

| Tầng | Công thức kiểm soát | Phạm vi |
|---|---|---|
| Tác vụ lấy hàng | `Task requested = picked confirmed + task difference/unexecuted portion`, theo cách cấu hình ghi nhận | Một WT hoặc nhóm WT cho cùng yêu cầu |
| Yêu cầu kho | `Open demand = requested demand − quantity already fulfilled`, xét các điều chỉnh được duyệt | Delivery item/warehouse request |
| Kho nội bộ trước PGI | `Tổng tồn vật lý theo location/stock type = stock tại source + stock đã chuyển sang staging + các bin khác` | Không trừ hai lần khi chỉ di chuyển nội bộ |
| Khi hàng thực sự xuất | `Tồn sau PGI = tồn trước PGI − quantity goods-issued` | Phải có goods issue posting hợp lệ |
| Sau trả hàng khách hợp lệ | `Tồn sau return receipt = tồn trước return + quantity đã nhập lại` | Tách return khỏi thiếu lấy/đổi yêu cầu |

Để tính đúng, phải ghi **cutoff time** và loại tồn (physical, available, reserved, picked/staged, blocked, GI-posted), tránh lấy tổng ở hai thời điểm khác nhau rồi quy chênh cho lỗi.

## 3. Bộ chứng từ `thuong-mai` liên quan trực tiếp EWM

### 3.1. Từ nhận hàng đến giao hàng

| Ngày trong 06/2026 | Chứng từ/nghiệp vụ | Lượng | Bin/HU/batch | Ghi chú liên phân hệ |
|---|---|---:|---|---|
| **02/06** | `PO-08` mua HH-08 của `NCC-08` | **100 chiếc** | Chưa có HU kho | Giá ban đầu **100.000 đồng/chiếc**; không coi PO là stock |
| **04/06** | `GR-81`, `IV-81` | **60 chiếc nhập** | Lô **L8**, **HU-81**, **A01** | Invoice **6.000.000 đồng** |
| **07/06** | `GR-82`, `IV-82` | **40 chiếc nhập** | Cùng lô **L8**, **HU-82**, **A02** | Invoice **4.000.000 đồng** |
| **09/06** | `SO-08` bán chịu `KH-08` | **75 chiếc** | Nhu cầu xuất kho K01 | Giá bán **160.000 đồng/chiếc**, chưa phải PGI |
| **10/06** | `DL-81` giao từ A01 | **50 chiếc** | **HU-81 / A01** | Kết hợp chuyến **FO-81** |
| **11/06** | `DL-82` giao từ A02 | **25 chiếc** | **HU-82 / A02** | Máy quét gửi **lặp cùng tác vụ lấy 25**; kết hợp **FO-82** |
| **12/06** | `AR-08` | **75 chiếc đã giao** | Theo hai deliveries | Một hóa đơn **12.000.000 đồng** cho 50 + 25 |
| **12/06** | `RT-08` và `CM-08` | **5 chiếc khách trả** | **HU-RT08** mới tại **A02** | Hàng đủ điều kiện bán; giảm phải thu **800.000 đồng** |

**Các ngày trong bảng là ngày nghiệp vụ trong tình huống**, không phải số liệu lấy từ tenant thật. Phiếu xuất `DL-82` của kho thuê ngoài đến ERP **ngày 12/06**, trong khi hàng được xuất thực tế **11/06**. Cần giữ **ngày xuất thực, tham chiếu delivery và inbound message identity**, không tự phát sinh thêm một lần xuất khi nhận trễ.

### 3.2. Tồn của luồng chính và định vị theo HU

| Checkpoint luồng chính | A01, HU-81 | A02, HU-82 | A02, HU-RT08 | Tổng hàng tại K01 theo case |
|---|---:|---:|---:|---:|
| Sau `GR-81` và `GR-82`, trước xuất | **60** | **40** | 0 | **100** |
| Sau `DL-81` xuất **50** | **10** | **40** | 0 | **50** |
| Sau `DL-82` xuất đủ **25** | **10** | **15** | 0 | **25** |
| Sau `RT-08` trả lại **5** | **10** | **15** | **5** | **30** |

```text
Nhập:    60 + 40           = 100 chiếc
Đã giao: 50 + 25           =  75 chiếc
Trả lại:                   =   5 chiếc
Tồn cuối chính: 100 − 75 + 5 = 30 chiếc

Theo vị trí:
A01/HU-81   = 10
A02/HU-82   = 15
A02/HU-RT08 =  5
Tổng        = 30 chiếc, cùng lô L8 nhưng HU khác nhau
```

**Không trộn nhánh thiếu 2 vào bảng này.** Bảng là **luồng chính hoàn thành đủ 25 chiếc của DL-82**. Nhánh “chỉ lấy được 23/25” là **bản thử độc lập**, phải đặt lại dữ liệu theo mốc thích hợp và không tự giảm doanh thu, công nợ hay tồn cuối được cố định của `SO-08` trong ca chính.

## 4. Tạo và xác nhận warehouse task: kiểm đúng chứng từ gốc

### 4.1. Chuỗi chuẩn ở mức chức năng

```mermaid
flowchart TD
    A[SO-08: nhu cầu giao 75] --> B[DL-81 50 từ A01 và DL-82 25 từ A02]
    B --> C[EWM outbound warehouse request]
    C --> D[Warehouse task: source HU/bin, destination staging]
    D --> E{Số thực lấy so với WT 25?}
    E -- Đủ 25 --> F[Xác nhận đầy đủ, kiểm document flow]
    E -- Chỉ 23 --> G[Ghi actual 23 và shortage/difference 2]
    G --> H[Kiểm WT status và outstanding request 2]
    H --> I{Nguồn bổ sung và xử lý được duyệt?}
    I -- Có --> J[WT tiếp hoặc xử lý phần còn mở, rồi xác nhận]
    I -- Chưa --> K[Giữ mở/exception, không ép PGI 25]
    F --> L[Goods issue khi đủ điều kiện và được phê duyệt]
    J --> L
    L --> M[ERP delivery/IM/FI reconciliation]
```

**Luồng trên là sơ đồ nghiệp vụ**, không phải khẳng định EWM bắt buộc sinh một WT riêng trên mọi item hoặc rằng mọi difference code sẽ tự tạo follow-on WT. Cần kiểm delivery process, warehouse process type, stock removal strategy, staging bin, warehouse order creation và quy tắc exception của hệ thống thử.

### 4.2. Trước khi xác nhận WT cho `DL-82`

| Check | Giá trị chuẩn của tình huống | Thông tin bắt buộc bổ sung từ SAP |
|---|---|---|
| Delivery/warehouse request | `DL-82`, yêu cầu **25 chiếc HH-08** | ERP delivery ID, EWM outbound delivery order/item |
| Warehouse task | Lấy **25 chiếc** | WT number, warehouse order, process type, WT status |
| Location | Kho `K01`, source **A02** | Warehouse number, storage type/section/bin, staging destination |
| Handling unit | **HU-82** | HU technical ID và stock assignment |
| Batch/material | **L8 / HH-08** | SAP material code, batch stock, stock type, ownership |
| Requested/available stock | Nhánh chính trước pick ở A02 **40** | Available/allocated stock, open WT khác và quality restriction |
| Người thao tác | Người lấy hàng được quyền xác nhận | RF/Fiori role, activity, device/session |
| Thời gian | Tình huống giao `DL-82` ngày **11/06** | WT creation/confirmation timestamp, ERP outbound integration timestamp |

Một WT có thể tham chiếu trực tiếp HU hoặc stock item tùy quy trình. Phải kiểm **source bin/HU**, không chỉ mã `DL-82`: hai WT trên cùng delivery có thể lấy từ hai vị trí khác nhau; xác nhận nhầm WT có thể làm số yêu cầu tổng trông đúng nhưng location stock sai.

### 4.3. Các thao tác logic khi đủ 25

1. Nhận nhiệm vụ có **delivery item, source A02, HU-82, lô L8, yêu cầu 25 chiếc**.
2. Quét/kiểm đúng HU, bin, batch; xác nhận **25 chiếc thực lấy**; kiểm destination/staging và đơn vị tính.
3. Ghi **một** xác nhận hợp lệ; kiểm WT/warehouse order status và số được đưa vào staging.
4. So delivery request với tổng confirmed picks, xác minh không còn phần picking mở cho item.
5. Chỉ thực hiện hoặc theo dõi **GI/PGI** khi đủ điều kiện shipping và được duyệt; xác minh ERP nhận đúng `DL-82` **một lần**.
6. Trong luồng chính, A02/HU-82 còn **15** sau khi 25 thật sự được xuất, A01/HU-81 còn **10**; khách trả 5 thành **HU mới** riêng ngày 12/06.

Không đồng nhất **confirmed pick** với **GI posted**: trước PGI, 25 có thể chỉ **chuyển từ A02 sang staging**, vẫn thuộc tồn vật lý trong kho; bảng tồn cuối ở mục 3 là **sau khi xuất hàng thật**, không phải ngay tại lúc xác nhận WT.

## 5. Nhánh thiếu 2: xác nhận 23 trên WT yêu cầu 25

### 5.1. Chốt snapshot và số lượng

**Reset độc lập:** bắt đầu từ trạng thái đã xuất `DL-81` **50 chiếc**, **chưa hoàn tất picking/PGI của `DL-82`**, trước `RT-08`. Khi đó:

```text
A01/HU-81: 10 chiếc
A02/HU-82: 40 chiếc
K01 total before the DL-82 pick: 50 chiếc
DL-82 requested picking: 25 chiếc

Actual physically picked/confirmed: 23 chiếc
Short pick / unresolved demand:     2 chiếc
```

Đề nói **“Nếu chỉ lấy được 23 trên yêu cầu 25 thì còn 2 mở”**, nhưng **không nói nguyên nhân**. Không suy A02 chỉ còn 23 chiếc, không tự trừ 2 chiếc tồn kiểm kê, không nói có loss/shortage G/L ngay lập tức. Hãy kiểm xem 2 chiếc không thể lấy vì **stock type, HU status, bin, availability, physical count hay task conflict**.

### 5.2. Ghi nhận số thực tế và difference

Quy trình chức năng cần có:

1. **Xác thực nhiệm vụ:** `DL-82`, material `HH-08`, batch `L8`, HU `HU-82`, source bin `A02`, demand **25 chiếc** và quyền user.
2. **Đếm đúng 23 đã lấy**; không nhập 25 chỉ để tránh warning. Kiểm physical stock và HU data trước khi áp mã ngoại lệ.
3. **Ghi lý do/exception phù hợp** với thiết kế: partial pick, stock short, unavailable stock, damaged/quality-blocked, source-bin discrepancy... **không tự chọn mã code SAP cụ thể** vì đề không cung cấp warehouse exception customizing.
4. **Confirm theo hành vi của tenant:** có thể xác nhận WT với quantity **23** và difference **2**, sau đó WT gốc kết thúc với exception hoặc còn trạng thái mở theo luồng thiết kế.
5. **Kiểm cấp warehouse request/delivery:** outstanding demand **2 chiếc** phải còn được nhận diện. Nếu task gốc đóng, tìm **follow-on WT / remaining warehouse request / delivery item status** chứ không kết luận “không còn mở”.
6. **Không ép PGI 25**; nếu đã nhận đủ 23 cho staging, phải đánh giá **cho phép partial GI, pick bổ sung 2, hoặc hold shipment** theo rule khách hàng và delivery, không tự chọn một phương án.
7. Đưa owner điều tra source bin/HU/stock availability và thời điểm xử lý phần 2; gắn test evidence.

**Kết quả tối thiểu của ca:** `requested 25`, `confirmed 23`, `difference/unfulfilled 2`, có **một logic exception**, **không tự động coi 2 chiếc đã được xuất hoặc hủy nhu cầu**.

### 5.3. Ba nơi cần kiểm “còn mở”

| Cấp kiểm | Câu hỏi | Kết quả cần thể hiện |
|---|---|---|
| **WT gốc** | Đã được `Confirmed with difference`, còn `Open`, hay đã bị hủy và thay thế? | Status và quantity/difference thực, không chỉ icon màu |
| **WT tiếp theo / warehouse request** | Có phần **2 chiếc chưa đáp ứng**, task thay thế hoặc exception queue không? | Unfulfilled quantity **2** ở đúng delivery item |
| **Outbound delivery/PGI** | Delivery có được xác nhận chỉ 23, còn 2 chưa pick, đã hoặc chưa PGI? | Không ghi 25 hàng đã giao khi mới lấy 23; có quyết định ship/hold |

**Cẩn thận thuật ngữ:** `2 còn mở` là **nghĩa vụ picking chưa hoàn tất của yêu cầu DL-82**, không nhất thiết có nghĩa **field `Open Quantity` của WT gốc luôn bằng 2** sau confirm. Khi EWM tự tạo follow-on WT, con số 2 có thể hiện ở một đối tượng khác.

### 5.4. Kiểm tồn nguồn và staging đúng cutoff

Nếu **23 chiếc được di chuyển vật lý khỏi HU-82/A02 tới staging**, tất cả 40 chiếc đầu mốc đều tồn tại và không có posting discrepancy/PGI nào khác, phép kiểm giả định **trước GI** là:

| Vị trí tại thời điểm sau pick, trước PGI | Số chiếc | Ghi chú |
|---|---:|---|
| A01/HU-81 | **10** | Tồn sau DL-81 |
| A02/HU-82 | **17** | `40 − 23`; **chỉ đúng nếu** 40 thực có, 23 đã move và không có stock adjustment khác |
| Staging cho DL-82 | **23** | Đã lấy, chưa coi là hàng ra khỏi kho |
| **Tổng trong K01** | **50** | `10 + 17 + 23`; nội bộ chưa PGI lần hai |
| Picking chưa đáp ứng cho DL-82 | **2** | **Không** phải “2 mất khỏi kho” |

Trong tenant thực tế, **picking từ HU** có thể cần HU repacking/movement, source HU status và destination HU khác; không tự gán cả 23 vẫn nằm trong HU-82 sau khi chuyển. Nếu có chênh tồn vật lý thực được xác minh, bảng stock phải **tính lại theo postings được duyệt**. Bảng trên chỉ là **snapshot điều kiện**, không được dùng làm số tồn chuẩn của ca chính sau `RT-08`.

### 5.5. Nếu sau đó tìm được và lấy thêm 2 chiếc

Khi có nguồn hợp lệ, task bổ sung hoặc cơ chế hoàn thành phần còn mở:

```text
Pick first pass:       23
Pick remaining:         2
Total picked:          25
Open picking demand:    0

A02/HU-82 before pick: 40
Moved in total:        25
A02/HU-82 after move:  15, nếu cùng HU và không có posting khác
```

**Chỉ sau khi đủ điều kiện xuất và PGI đúng 25**, số cuối trước hàng trả trong luồng chính mới là **10 A01 + 15 A02 = 25** tại K01. Nếu 2 chưa được giải quyết, không tự nối tiếp bảng luồng chính để kết luận AR-08, tồn kho và kỳ kế toán đã hoàn thành.

## 6. Máy quét gửi lại WT 25: phân biệt retry với lần lấy mới

Tình huống quy định khi xác nhận `DL-82`, **máy quét gửi lại cùng tác vụ lấy 25 chiếc**. Đây là một phép kiểm độc lập với **nhánh chỉ lấy được 23**. Trong **luồng chính**, một confirmation hợp lệ cho **25** được ghi nhận **một lần**, retry không được làm tồn kho giảm thêm 25 hoặc tăng picked quantity thành 50.

### 6.1. Mô hình logical event identity

```text
Business operation:
  warehouse request/delivery: DL-82
  WT technical identity: [tra hệ thống, đề không cho]
  material/batch: HH-08 / L8
  source: A02 / HU-82
  actual picked quantity: 25 chiếc
  confirmation type: PICK_CONFIRMATION

Delivery attempt 1: confirmation request
Delivery attempt 2: retry of the SAME WT confirmation

Expected business effects:
  one valid WT confirmation: 25
  additional picking from retry: 0
  additional stock decrease from retry: 0
  additional PGI from retry: 0
```

**Idempotency:** một logical confirmation phải được thực hiện **tối đa một lần về mặt nghiệp vụ** dù máy quét gửi lại. Khóa nhận diện nên dùng **warehouse/task/order reference + action + source system/device transaction ID hoặc external confirmation ID ổn định** theo thiết kế; **không dùng chỉ** số lượng 25, batch L8 hay timestamp, vì có thể tồn tại hai task khác nhau cùng quantity.

Trong nhiều trường hợp, EWM có cơ chế **ngăn xác nhận lần hai trên WT đã confirmed**; nhưng quy tắc tích hợp RF/middleware vẫn phải xử lý **retry sau timeout, double tap, queue replay, network failure sau posting**. Nếu lần đầu đã commit mà ACK bị mất, lần hai cần **tra kết quả đã post và trả lại trạng thái cũ**, không xác nhận bù 25 ở một WT khác.

### 6.2. Test matrix cho retry

| Tình huống | Expected | Không được xảy ra |
|---|---|---|
| Confirm 25 lần đầu, đầy đủ điều kiện | One WT effect 25; source/staging được cập nhật đúng | Không phải 50 |
| Replay cùng logical confirmation | Duplicate/no-new-effect, log traceability | Không trừ thêm 25 khỏi HU-82 |
| ACK mất sau first successful post | Lookup theo WT/external reference rồi trả outcome cũ | Không chạy lại move/PGI một lần nữa |
| Hai WT khác nhau, mỗi WT số 25 | Phân biệt bằng WT ID và delivery item | Không drop một event hợp lệ vì cùng quantity |
| Same WT reference nhưng payload sửa 25 thành 23 | Conflict/correction workflow, không silently overwrite | Không ghi đè kết quả đã posted bằng retry mâu thuẫn |
| Hai scanner gần đồng thời | Lock/concurrency control để chỉ một confirmation commit | Không âm kho hoặc double pick |

### 6.3. Không dựa vào HTTP ACK làm evidence hàng đã xuất

Ghi rõ `device sent`, `interface received`, `EWM confirmed`, `ERP delivery updated`, `PGI posted` là **những trạng thái khác nhau**. Nếu máy quét báo *sent OK* nhưng EWM queue còn lỗi, cần tra WT status và stock. Nếu EWM đã confirmed nhưng ERP delivery chưa đồng bộ, **không tự gửi một PGI mới thủ công** chỉ vì thông điệp thứ nhất tới ERP muộn.

## 7. HU-82 tách 35 đạt và 5 chờ kiểm: tồn vật lý khác tồn khả dụng

**Nhánh chất lượng độc lập của `thuong-mai`:** đặt lại dữ liệu ở mốc **HU-82 có 40 chiếc tại A02**, chưa pick cho DL-82. Tách HU-82 thành **35 chiếc đạt** và **5 chiếc chờ kiểm**, **tổng tồn vật lý vẫn là 40**.

| Tình trạng ở A02 | Số lượng | Quy tắc picking |
|---|---:|---|
| HH-08/L8 **đạt/khả dụng** | **35** | Có thể dùng cho yêu cầu nếu không bị giữ khác |
| HH-08/L8 **chờ kiểm/không khả dụng** | **5** | Không được lấy nếu chưa có quyết định giải phóng hợp lệ |
| **Tổng vật lý** | **40** | Không phải 40 đều khả dụng |

Trong case này, yêu cầu **25 chiếc** vẫn có thể được đáp ứng từ **35 chiếc đạt**, nếu các ràng buộc khác cho phép:

```text
Available before picking: 35
Required:                 25
Can pick:                 25
Available good remainder: 10
Quality pending:           5 (still pending, not auto-released)
Physical HU/location remainder: 10 + 5 = 15
```

**Không tính 5 chiếc chờ kiểm là “mất kho”.** Khi có sự kiện QM thay trạng thái từ **quality** sang **unrestricted/available**, cần đúng usage decision, stock posting và EWM integration; không tự đổi stock type chỉ để hoàn thành WT. Nếu chỉ lấy được **23** dù có 35 đạt, đó là **một nhánh tình huống mới** cần truy nguyên nguyên nhân riêng; không được kết luận 2 thiếu chính là 5 chờ kiểm.

**Mô hình EWM:** EWM và ERP IM/QM có thể có **stock types, stock categories, inspection documents và posting change** tương ứng. Tên loại stock/transaction khác theo cấu hình; người kiểm cần xem số lượng ở **HU/bin + availability group/stock type**, không chỉ tổng của report warehouse.

## 8. Đã lấy 25 nhưng khách giảm còn 20 trước xuất: trả 5, không ghi thiếu

**Nhánh độc lập:** khôi phục trạng thái sau `DL-81` đã xuất **50**, HU-82 tại A02 còn **40**, và **DL-82 dự kiến lấy 25**. Kho đã **lấy đủ 25** ra staging, nhưng **trước khi goods issue**, khách chấp thuận giảm số sẽ giao xuống **20**.

### 8.1. Đây là giảm nhu cầu, không phải lỗi lấy thiếu

| Khoản mục | Trước thay đổi | Sau khi phê duyệt giảm |
|---|---:|---:|
| Yêu cầu giao `DL-82` | **25** | **20** |
| Thực tế đã pick | **25** | **25 đã pick, cần hoàn 5** |
| Phần được phép giao sau đổi | 25 | **20** |
| **Lượng phải chuyển trả về nguồn** | 0 | **5** |
| Lượng chưa lấy cần tiếp tục pick | 0 | **0**, không phải 5 |

Sau khi điều chỉnh hợp lệ **trước PGI**:

```text
At A02 HU-82 before DL-82 pick:       40
Moved to staging originally:         -25
Returned from staging to A02:         +5
Remaining A02 after return:           20
Staging ready for revised DL-82:      20

A01 HU-81 after DL-81:                10
Before DL-82 PGI, total at K01: 10 + 20 + 20 staged = 50
After authorized PGI of 20, K01 stock = 10 + 20 = 30
```

**Không tự gán nơi hoàn trả luôn là cùng HU-82**: có thể cần HU movement/repacking và bin/stock placement được chứng minh. Số **20 còn ở A02** là phép kiểm số lượng theo điều kiện trả về A02 đúng yêu cầu, không phải chứng minh một HU kỹ thuật vẫn mang ID cũ.

### 8.2. Quy trình cần kiểm

1. Có **phê duyệt giảm số giao từ 25 xuống 20** trong sales/delivery workflow; xác định ảnh hưởng warehouse request và WT đã confirmed.
2. Tạo/confirm **warehouse task hoàn 5** hoặc process movement tương đương từ staging về A02; giữ movement/reference và tránh xuất/nhập hai lần.
3. Đối chiếu **staging còn 20**, source A02 được hoàn lại **5** và không còn picking obligation chưa giải thích.
4. Chỉ PGI **20** khi delivery đã phản ánh quantity mới và các điều kiện giao hàng được đáp ứng.
5. Nếu trước đó **PGI 25 đã post**, đây không còn là return-to-bin đơn giản; phải xử lý **goods issue reversal/return/correction** qua quy trình được duyệt, xét hàng đã bàn giao và FI/SD.

**Không cộng nhánh này vào ca chính có giao 25 và RT-08 trả 5 từ khách.** Trả **5 về A02 trước xuất** là **warehouse internal movement**; `RT-08` là **customer return sau giao**, tạo **HU-RT08** và **credit memo CM-08**. Hai cơ chế không thay thế nhau và không có cùng hệ quả FI/AR.

## 9. Khi task còn mở: kiểm kê, chốt thời điểm và chênh lệch vật lý

Trong tình huống có một **nhánh kiểm kê độc lập khi warehouse task vẫn mở**. Không nhập số kiểm kê mới vào ca chính; dữ liệu thực hành không cho số đếm kiểm kê cụ thể. Điểm cốt lõi là **kiểm soát cutoff** để tránh cùng 23 chiếc đang ở trạng thái chuyển dở bị đếm vừa tại source vừa tại staging.

### 9.1. Bốn câu hỏi trước khi duyệt chênh lệch

1. **Thời điểm kiểm kê là lúc nào?** Ghi ngày/giờ Việt Nam, warehouse number, storage bin, HU, stock type, batch.
2. **WT có trạng thái nào tại cutoff?** `Open`, `In Process`, `Partially Confirmed`, `Confirmed with Difference`, `Cancelled` hoặc status phù hợp hệ thống? Có goods movement chưa đồng bộ không?
3. **Stock đang ở đâu về mặt vật lý và hệ thống?** Đã lấy 23 khỏi A02 nhưng chưa put vào staging, hay đã confirm move? Phân biệt physical possession với logical WT status.
4. **Chênh lệch có thật sau đối chiếu pending movements không?** Chỉ cân nhắc difference posting khi đã loại trừ double count, open WT, inbound/outbound chưa post và role/stock restrictions.

Ví dụ conditional ở nhánh lấy thiếu: nếu hệ thống chưa PGI và **23 chiếc đã chuyển thật tới staging**, tổng kho vẫn **50**; kiểm kê chỉ tại A02 thấy **17**, nhưng chênh với snapshot source **40** mà chưa trừ WT **23** thì **không phải mất 23 chiếc**. Phải đối chiếu task movement với bin quantities và cutoff trước.

### 9.2. Vì sao không tự post inventory difference 2?

`2 còn mở` chỉ là số **chưa hoàn thành yêu cầu pick**. Một khác biệt tồn thực sự cần được **kiểm đếm, phân loại, phê duyệt và post vào đối tượng đúng**; điều này có thể làm thay đổi stock EWM và ERP FI tùy tích hợp. Khi chưa có chứng cứ hai chiếc bị thất thoát, việc post difference sẽ vừa làm sai inventory vừa có thể phá khả năng pick đủ yêu cầu sau khi tìm được hàng.

Nếu WT và physical inventory liên quan đang mở, cần theo **freeze/block/recount/process guidance** của tổ chức; không đồng thời tiếp tục move/confirm và post difference mà không có kế hoạch đồng bộ.

## 10. Phiếu xuất `DL-82` tới ERP muộn: tách thời điểm xuất và nhận tin

Ngoài retry máy quét, ca `thuong-mai` cho **một vấn đề thời gian khác**: **phiếu xuất của kho thuê ngoài tới ERP ngày 12/06, trước RT-08**, mặc dù giao dịch xuất thực tế liên quan FO-82 diễn ra **11/06**.

| Mốc | Thời điểm | Diễn giải |
|---|---|---|
| Xe FO-82 xuất kho thực | **11/06 08:30** | Thời điểm thực hiện giao hàng theo tình huống |
| Khách nhận FO-82 | **11/06 11:20** | Sau giờ hẹn đã duyệt 11:00 **20 phút** |
| ERP nhận phiếu xuất `DL-82` | **12/06 07:30** | Đến **23 giờ** sau mốc xuất |
| Hóa đơn `AR-08` | **12/06 08:00** | Ghi hóa đơn cho hai lần giao 50 + 25 theo luồng chính |
| Nhận hàng trả `RT-08` | **12/06 10:00** | Phải xử lý sau chứng từ xuất thật, không phải trước |

**Lưu ý:** thời điểm xuất 08:30 của FO-82 và thời điểm nhận phiếu xuất 07:30 ngày kế tiếp tạo **độ trễ thông tin 23 giờ**, không phải 23 giờ 30 phút. Ngày/giờ kế toán ghi sổ GI có thể khác event time; phải xác minh thực tế posting date và chính sách kỳ. Giữ khóa **`DL-82`** để link đúng **`FO-82`**, không lập shipment/PGI lần hai chỉ vì payload về trễ.

Từ đây cần phân biệt:

- **WT confirmation retry:** một tác vụ lấy 25 được máy quét gửi lại; phải đảm bảo **một picking effect**.
- **Late ERP outbound message:** một delivery thực đã xuất, thông tin tới ERP chậm; phải bảo đảm **một goods issue event** và đúng event date/reference.
- **Customer return RT-08:** một nghiệp vụ **nhập trả** 5 và **credit memo** 800.000; resend cùng RT-08 không tạo lại HU hoặc credit memo thứ hai.

Ba loại event có **khóa nghiệp vụ và downstream effects khác nhau**. Không deduplicate tất cả bằng mỗi `HH-08/L8` hoặc một số lượng bất kỳ; cần identity theo event type + document reference.

## 11. Đối chiếu EWM với SD, MM và FI theo đúng lúc phát sinh

### 11.1. Nhu cầu 25, picking 23 và PGI là ba mức riêng

| Trạng thái | EWM quantity | ERP delivery/IM/FI phải được diễn giải |
|---|---|---|
| Delivery `DL-82` yêu cầu 25 | `Request = 25` | Chưa thể kết luận có GI 25 |
| WT xác nhận thực lấy 23 | `Picked = 23`; còn **2 chưa đáp ứng** | Có thể phải hold hoặc tiếp tục pick/partial ship theo approval; **không ghi tự động AR đủ 25** |
| WT còn 2 chưa xử lý | Outstanding warehouse request/follow-up **2** | Không mặc định GR/IR, AR, COGS hay inventory difference phát sinh |
| Đã hoàn thành đủ 25 và post GI hợp lệ | `Picked/GI = 25` | ERP được cập nhật xuất **25**, stock giảm theo valuation; FI/COGS tùy cấu hình |
| RT-08 nhập hàng trả 5 | EWM nhận **HU-RT08 mới**, đủ điều kiện bán | ERP return/credit memo có kiểm soát, không là compensation cho partial pick |

**Kiểm SAP:** EWM thường quản trị **vị trí và task nội bộ**, còn các posting tài chính phụ thuộc sự kiện vật tư/SD có liên quan. WT move trong cùng kho **không mặc định** tạo bút toán FI; posting goods issue, returns hoặc difference có thể làm thay đổi valuation và FI theo quy tắc được cấu hình.

### 11.2. Cầu nối tài chính của ca chính — chỉ sau khi đã giao thật

Theo tình huống, **giá bán 160.000 đồng/chiếc**, bỏ qua thuế, chiết khấu/FX bằng 0 trong ca chính:

```text
DL-81: 50 chiếc × 160.000 =  8.000.000 đồng
DL-82: 25 chiếc × 160.000 =  4.000.000 đồng
AR-08 cho cả 75 chiếc       = 12.000.000 đồng

RT-08: 5 chiếc × 160.000    =    800.000 đồng
CM-08 giảm phải thu         =    800.000 đồng
Doanh thu thuần             = 11.200.000 đồng

RC-08 khách trả             =  8.000.000 đồng
Phải thu còn                =  3.200.000 đồng
```

Các phép tính trên **chỉ thuộc ca chính** có giao đủ **50 + 25** và nhận trả **5**. Không dùng chúng làm expected AR của nhánh chỉ pick23 (chưa xác định partial PGI/invoice) hoặc nhánh giảm yêu cầu còn20. Tình huống có **cước mua 1.000.000 phân bổ cho 100 chiếc** làm giá vốn/tồn cuối thay đổi; **cước giao khách** được ghi chi phí bán hàng riêng, không làm giá nhập HH-08. Khi kiểm posting FI từ delivery, dùng valuation/actual posting của tenant thay vì tự coi 100.000 đồng/chiếc luôn là giá vốn cuối sau phân bổ.

Ở ca chính sau hàng trả:

```text
Net sold quantity = 75 − 5 = 70 chiếc
Closing K01 stock = 100 − 70 = 30 chiếc
Price with apportioned inbound freight = 100.000 + 10.000 = 110.000 / chiếc
Closing inventory value = 30 × 110.000 = 3.300.000 đồng
Net COGS = 70 × 110.000 = 7.700.000 đồng
```

Đây là **số kiểm soát giả lập sau phân bổ cước của chính `thuong-mai`**, không phải hướng dẫn SAP EWM tự tính invoice/COGS. Nếu chỉ có chứng từ pick, chưa được coi là chứng cứ FI xuất hàng hoặc thu nhập.

## 12. Chẩn đoán khi 2 chiếc “còn mở” nhưng dashboard báo không còn task

### 12.1. Bảng root-cause định hướng

| Triệu chứng | Hướng kiểm đầu tiên | Phân loại ban đầu |
|---|---|---|
| WT gốc `Confirmed`, nhưng lấy chỉ 23/25 | Difference code, follow-on WT, warehouse request remaining 2, delivery item status | Có thể **đúng luồng confirmed with difference**, chưa phải lỗi |
| Delivery item báo full picked 25 dù scanner xác nhận 23 | Mapping actual vs planned, manual override, interface status, posted confirmation | **Lỗi số lượng** nếu trái actual |
| System trừ A02 thành 15 sau khi mới chuyển 23 | Có task khác di chuyển 2? pre-existing stock adjustment? cutoff? | Cần đối chiếu movements; không suy mất 2 ngay |
| A02 thấy 17 nhưng source record trước pick vẫn 40 | Đã chuyển 23 vào staging, report timing/location | Có thể là **chênh snapshot**, không phải tồn thiếu |
| Có 5 chiếc quality pending nhưng available report tính đủ 40 | Stock type/availability group/filter, release status, warehouse monitor | **Sai khả dụng** hoặc report filter |
| Máy quét gửi lại cùng task 25 và picked tăng lên 50 | Retry identity, WT status, queue, duplicate business effect | **Idempotency defect** |
| Hệ thống giảm delivery còn 20 nhưng 5 đã pick vẫn ở staging | Return-to-bin/reverse picking task chưa chạy, delivery/Wave status | **Chưa hoàn nguyên quantity** |
| ERP nhận phiếu xuất 12/06 và tạo thêm GI 25 | External delivery ID, event type, duplicate processing, posting references | **Duplicate integration/posting** |
| Có “thiếu 2” rồi user post inventory shrink 2 mà không recount | Physical inventory evidence, difference authorization | **Control failure** |
| Đếm tồn khi WT mở làm lệch 23 | Physical source vs staging, pending WTs, cutoff | **Snapshot/counting scope mismatch** |

### 12.2. Bản chất “chờ” và “hoàn thành”

Đội vận hành cần thống nhất cách hiển thị:

```text
Required pick for DL-82: 25
Completed pick:         23
Unfulfilled:             2

Original WT status:     [check in system]
Follow-up WT status:    [check in system]
Warehouse request open: [must explain 2]
Goods issue posted:     [not inferred from picking]
Root cause of short 2:  [not given by practice]
Owner/next action:      [assigned after investigation]
```

**Không hiển thị “WT Open = 0” rồi suy warehouse request đã đủ** nếu task gốc đóng có difference. Đồng thời, không buộc mọi hệ thống giữ WT gốc open khi exception-confirm là hành vi đúng theo design. Test phải đối chiếu **kết quả nghiệp vụ 23+2=25** và trạng thái chứng từ thật.

## 13. Quyền, evidence và nguyên tắc sửa sai

### 13.1. Quyền thử phù hợp

| Môi trường | Thao tác được đề xuất | Không nên làm |
|---|---|---|
| **DEV/sandbox** | Cấu hình thử, tạo fixture HU/bin, test difference code, rollback giả lập theo quyền | Dùng data lẫn các nhánh khiến kết luận sai |
| **QAS/UAT** | Xác nhận WT, test pick23/25, split quality, return-to-bin, retry và integration theo scenario | Đánh Pass khi thiếu log WT/stock/delivery |
| **PREPROD** | Rehearsal với role, warehouse process, queue và timing giống thực tế | Ngầm thay số tồn để khớp báo cáo |
| **PRD** | Theo dõi task thực, kiểm chứng từ và đối chiếu theo đúng quyền | Tạo picking/PGI/return giả, mượn admin, post stock difference không phê duyệt |

Người xác nhận task không mặc nhiên có quyền thay stock type, duyệt physical inventory difference, sửa outbound delivery hoặc post GI; các quyền đó phải tách theo thiết kế **authorization và segregation of duties (SoD)**.

### 13.2. Checklist evidence cho một bản xác nhận thiếu

| Nhóm | Trường cần ghi | Vì sao |
|---|---|---|
| Business identity | `TM01/K01`, `SO-08`, `DL-82`, item, `HH-08/L8`, `HU-82`, `A02` | Chọn đúng request/source |
| EWM identity | SAP warehouse number, outbound delivery order, WT/WO IDs, warehouse process type | Không nhầm task với delivery |
| Quantity | Planned **25**, actual **23**, diff/open **2**, UoM `chiếc` | Chứng minh số còn mở |
| Stock snapshot | Before/after bin, HU, batch, quality/available, staging | Phân biệt di chuyển và thất thoát |
| Time | Source event, scanner confirmation, EWM processing, ERP receive/PGI date và cutoff | Phát hiện retry/late records |
| Exception | Code thực tế, reason, người xác nhận, pending task/warehouse request | Giải thích chênh lệch |
| Downstream | GI/IM documents, delivery item status, billing/AR nếu thuộc scope | Không nhầm pick với posting FI |
| Approval | Người xử lý thiếu, warehouse supervisor, inventory/QM/SD owner nếu cần | Không vượt quyền |
| Verification | Test case, actual/expected, evidence link, defect/retest, sign-off | Có thể nghiệm thu khách quan |

**Mẫu hồ sơ tự chứa** (chỉ mô phỏng, không phải API/schema SAP chuẩn):

```yaml
practiceContext: thuong-mai
company: TM01
warehouse: K01
businessFlow: SO-08
delivery: DL-82
material: HH-08
batch: L8
sourceBin: A02
sourceHu: HU-82
quantityUnit: piece
requestPickQty: 25
confirmedPickQty: 23
unfulfilledPickQty: 2
exceptionReason: PENDING_INVESTIGATION
technicalWtId: PENDING_SYSTEM_REFERENCE
technicalWarehouseRequestId: PENDING_SYSTEM_REFERENCE
originalWtStatus: PENDING_SYSTEM_EVIDENCE
followOnWtOrExceptionRef: PENDING_SYSTEM_EVIDENCE
goodsIssueStatus: NOT_ASSUMED
qualityStatusOfSource: PENDING_SYSTEM_EVIDENCE
testRunStatus: PENDING_EXECUTION
```

Nếu chưa chạy ở SAP, phải ghi `PENDING_EXECUTION` và không đặt `PASS` chỉ vì `25 − 23 = 2` đã tính đúng.

### 13.3. Cách xử lý nếu đã confirm sai 25

1. **Giữ nguyên dấu vết:** lưu WT, HU, bin, user, timestamps, scanner payload, ERP delivery/PGI status và mọi material document đã tạo.
2. **Khoanh vùng tác động:** 25 đã được ghi là picked trong khi thực tế chỉ 23, hay cả goods issue đã post 25? Có hàng ở staging/xe/khách không?
3. **Phê duyệt correction:** EWM/warehouse lead cùng SD/IM/FI chọn **cancellation/reversal/correction theo chức năng được hỗ trợ**; khác biệt căn bản nếu đã PGI hoặc đã billing.
4. **Không dùng post difference 2 để che picking sai** nếu tồn thật vẫn còn và chưa có recount; không sửa trực tiếp database/logs hoặc tự lập journal bù.
5. **Retest** trên dữ liệu tách biệt với requested25/actual23/difference2, kiểm task/request/stock/PGI/queue và retry.
6. **Regression** đủ trường hợp full25, quality35+5, reduction25→20, late message và two distinct WTs; ký nghiệm thu theo quyền.

## 14. Bộ test case theo trạng thái và số lượng

### 14.1. Matrix các nhánh độc lập

| Test ID | Tiền điều kiện được reset | Thao tác | Expected assertion |
|---|---|---|---|
| `EWM-PICK-01` | A01=10, A02=40, DL-82 cần 25, chưa pick | Pick đủ 25 rồi confirm | Confirmed 25; open0; sau PGI hợp lệ A02=15 |
| `EWM-PICK-02` | Giống `EWM-PICK-01` | **Chỉ pick 23**, confirm difference 2 | Actual 23, **unfulfilled 2** theo request/follow-up; chưa được khẳng định PGI25 |
| `EWM-PICK-03` | Sau ca partial 23; nguồn 2 đã được xác minh | Confirm phần 2 bằng task/flow hợp lệ | Tổng pick25, open0; không tạo GI trùng |
| `EWM-PICK-04` | Ca full25 có một confirmation thành công | Scanner replay **cùng task 25** | No second stock/pick/PGI effect |
| `EWM-HU-QM-01` | HU-82 40 ở A02, chưa pick | Split 35 đạt, 5 chờ kiểm | Physical40, available35, quality pending5 |
| `EWM-HU-QM-02` | Nhánh 35/5, pick25 | Confirm đúng 25 hàng đạt | Good remaining10, quality pending5; không pick hàng chưa đạt |
| `EWM-CHANGE-01` | Staging có 25 trước GI | Khách giảm delivery còn20; return5 A02 | Staging20, A02=20; open picking0 |
| `EWM-COUNT-01` | WT mở, warehouse snapshot chưa khóa | Chụp cutoff và kiểm đếm | Không tính stock moving vào cả hai bin; chưa duyệt difference khi chưa reconcile |
| `EWM-INT-01` | DL-82 đã xuất hợp lệ ngày11/06, payload tới ERP ngày12 | Reconcile late message theo delivery ID | Không PGI hoặc tạo shipment lần hai |
| `EWM-RETURN-01` | Luồng chính 75 đã xuất và đã billing | RT-08 nhập5 đủ điều kiện bán, resend RT-08 | Một HU-RT08, một CM-08 giảm800.000; tồn cuối30 |

**Lưu ý về partial WT status:** `EWM-PICK-02` đạt khi hệ thống giữ được nghĩa vụ **2 chiếc chưa hoàn tất** và task/delivery states đúng policy. Nếu configuration định nghĩa “confirmed with difference + follow-on request” thì **không yêu cầu WT gốc vẫn `Open`**. Yêu cầu nghiệm thu là **dấu vết nhất quán**, không phải một tên trạng thái duy nhất.

### 14.2. Test chống sai chéo giữa stock và financial posting

- Sau **confirm WT 23 nhưng chưa PGI**, nếu chuyển vật lý 23 từ A02 sang staging thì **tổng K01 vẫn 50** ở mốc sau DL-81, trước GI2; **không kết luận đã bán 23**.
- Sau **full GI25** của luồng chính, hàng tại K01 còn **25** trước return5; sau return5 còn **30**.
- **Chỉ** ở luồng chính đã giao đủ 75, doanh thu gộp trước giảm **12.000.000**, CM-08 **800.000**, doanh thu thuần **11.200.000**.
- Sau nhánh **giảm delivery còn20 trước GI**, không tự tạo RT-08 hoặc CM-08; đây là thay đổi delivery/pick nội bộ, **không phải return từ khách**.
- Khi HH-08 còn **5 chờ kiểm**, báo cáo available cần loại phần chưa được giải phóng phù hợp chính sách, không tự đổi stock type thành unrestricted.

## 15. Bài tập độc lập

Người học dùng đúng dữ liệu thực hành `thuong-mai`, **TM01 / K01 / HH-08 / L8 / 06-2026 / VND, giờ Việt Nam**. Mọi nhánh thực hành phải **reset** trước khi làm; test thiếu23, split35/5, giảm25→20, retry và luồng chính RT-08 là những **tình huống phân biệt**, không cộng lượng chênh giữa chúng.

### Bài 1 — Phân loại chứng từ và lượng còn mở

1. Phân biệt **outbound delivery, EWM warehouse request, WT, HU và PGI**; chứng từ nào cho biết phần 2 chưa lấy?
2. Tại sao **WT gốc confirmed with difference** có thể không còn mở mà **delivery vẫn thiếu 2**?
3. Chọn snapshot sau khi `DL-81` đã GI50, trước picking `DL-82`: ghi lượng `HU-81/A01`, `HU-82/A02`, delivery request và tổng K01.
4. Nếu lấy thực tế **23/25**, ghi requested, confirmed, difference, unfulfilled; nêu ít nhất ba nguyên nhân cần điều tra trước khi quyết định stock shortage.

### Bài 2 — Tính tồn ở mốc picking, staging và PGI

**Nhánh riêng, giả định 40 chiếc HU-82 đều vật lý có mặt, 23 được chuyển vào staging, không có stock adjustment khác.**

1. Tính A02 sau chuyển 23, staging23 và tổng kho trước GI.
2. Nếu tìm được và pick thêm 2 ở đúng nguồn, tính A02 sau tổng 25 và remaining request.
3. Chỉ sau PGI25, tính tồn K01 trước return; sau return5 của luồng chính, tính stock theo HU và tổng.
4. Giải thích vì sao lấy **40 − 23 = 17** chưa đủ chứng minh mất hàng, và khi nào cần physical inventory exception.

### Bài 3 — HU quality và nhu cầu mới

**Nhánh riêng**: HU-82 có 40, chia 35 đạt và 5 chờ kiểm.

1. Tính physical stock và available stock.
2. Yêu cầu pick25 có thể lấy đủ từ hàng đạt không? Sau khi lấy đủ còn bao nhiêu hàng đạt/chờ kiểm?
3. Nếu người kiểm chỉ thấy available35 nhưng dashboard cộng physical40, có phải stock discrepancy không? Cần giải thích bộ lọc/stock type nào?
4. Nếu 5 chờ kiểm được giải phóng vào hôm sau, cần loại chứng từ/phê duyệt nào? Có được tự backdate confirmation trước quyết định QM không?

### Bài 4 — Giảm giao khi đã pick và retry máy quét

1. **Nhánh giảm yêu cầu riêng:** đã pick25 vào staging, sau đó customer giảm còn20 trước GI. Tính quantity cần return, A02 sau trả, staging mới, số lượng còn mở picking.
2. Vì sao 5 trả về A02 **không phải** `RT-08` và không tự sinh CM-08?
3. **Nhánh retry riêng:** máy quét lặp confirmation của cùng WT pick25. Nêu stable event identity, số lượng được phép tăng thêm và chứng cứ cần lưu.
4. Nếu ACK lần đầu bị mất nhưng EWM confirmation đã commit, consumer cần làm gì khi nhận lần thứ hai?

### Bài 5 — Cutoff kiểm kê và delayed integration

1. Một inventory counter nhìn thấy **17 chiếc ở A02** trong khi report cũ trước pick là 40, nhưng có 23 đã chuyển staging. Tính stock tổng liên quan; có được post chênh23 ngay không?
2. Trình bày **thời điểm xuất FO-82, khách nhận, ERP nhận phiếu xuất**; tính độ trễ ERP và độ trễ khách theo lịch đã duyệt.
3. Nếu ERP nhận thông điệp `DL-82` ngày12 rồi cố post một GI25 nữa, xác định nguy cơ và các khóa tham chiếu để ngăn.
4. Với delivery chỉ picked23 còn2 unresolved, có được dùng phép tính **AR-08 12 triệu/CM-08 800 nghìn** của ca chính để kết luận đã hoàn tất không? Giải thích.

### Bài 6 — Điều kiện nghiệp thu warehouse task thiếu 2

Thiết kế biên bản test gồm: `warehouse number, environment/client, delivery item, WT/WO, HU/bin, material/batch/stock type, requested, actual confirmed, difference, open demand, follow-on WT/exception, posting status, timestamps, evidence, owner, sign-off`. Nêu ít nhất **năm điều kiện** để kết luận hệ thống xử lý đúng partial pick và ít nhất **ba regression cases** sau khi sửa defect.

## 16. Đáp án và tiêu chí tự đối chiếu

<details>
<summary>Mở đáp án sau khi hoàn thành các phép tính và sơ đồ chứng từ</summary>

### Bài 1

- Outbound delivery/warehouse request là **yêu cầu cần giao**, WT là **tác vụ thực thi**, HU/bin thể hiện **hàng nằm đâu**, PGI là **xuất tồn theo nghiệp vụ giao**. Outstanding demand **2** phải được kiểm ở request/delivery và follow-on task/exception tùy workflow, **không chỉ WT gốc**.
- Sau `DL-81` GI50: **A01 HU-81=10**, **A02 HU-82=40**, tổng K01 **50**; `DL-82` yêu cầu pick **25**.
- Pick23: **confirmed 23**, **difference/unfulfilled 2**. Chưa có căn cứ nói mất hàng; kiểm HU/bin/quality, stock available/allocated, RF/WT errors và timing.

### Bài 2

| Checkpoint | A01 | A02 | Staging | Tổng K01 nếu chưa GI DL-82 |
|---|---:|---:|---:|---:|
| Trước picking DL-82 | **10** | **40** | **0** | **50** |
| Sau chuyển23, trước GI | **10** | **17** | **23** | **50** |
| Sau lấy bổ sung2, trước GI | **10** | **15** | **25** | **50** |

Sau GI25 chính, K01 **10+15=25**; sau khách trả5 đúng HU-RT08, **10 HU-81 +15 HU-82 +5 HU-RT08=30**. Không post inventory difference23 chỉ vì A02 còn17; 23 ở staging. Nếu hai chiếc bị mất thật, phải xác nhận bằng physical count, transaction history và approval.

### Bài 3

- HU-82 physical **40**, good/available **35**, quality pending **5**.
- Nhu cầu25 có thể lấy đủ từ35 đạt, sau pick còn **10 đạt +5 chờ kiểm**.
- Report 40 physical và 35 available mô tả **hai cấp tồn khác nhau**, không phải thất thoát. QM release cần chứng từ/decision, stock posting/integration và quyền; không tự backdate trước khi đạt.

### Bài 4

- Đã lấy25 nhưng giảm giao xuống20: **return5** từ staging về A02, **A02=20**, staging **20**, open picking **0** sau điều chỉnh hợp lệ; tổng K01 trước GI vẫn50 và sau GI20 là **30**.
- Return-to-bin trước GI không phải customer return `RT-08`; **không** có CM-08 trong nhánh này.
- Scanner retry same WT25: **0** quantity effect bổ sung; khóa theo WT/business confirmation reference ổn định, ghi inbound attempts và status, query prior result nếu ACK mất.

### Bài 5

- Source A02 từ **40 xuống17**, staging có **23**, A01 có **10** → total K01 **50** trước PGI2; chênh23 không phải mất stock.
- FO-82 xuất **11/06 08:30**, khách nhận **11/06 11:20**, ERP nhận **12/06 07:30** → ERP ghi nhận **trễ23 giờ**; khách **trễ20 phút** so với lịch duyệt 11/06 11:00 (so lịch gốc trễ **24 giờ 20 phút**).
- Late `DL-82` phải match delivery ID, shipment/FO-82, message/event type, GI document reference và idempotency; không tạo GI thứ hai.
- Khi chỉ pick23, **chưa có bằng chứng giao đủ25** nên không tự áp AR-08 và CM-08 của luồng chính vào kịch bản partial.

### Bài 6

Nghiệm thu khi: (1) đúng delivery/WT/HU/bin/batch; (2) actual23 và difference2 có reference; (3) remaining demand2 hiển thị đúng cấp request/follow-on; (4) stock source/staging/available không trừ hai lần; (5) chưa PGI25 trái thực tế; (6) retry không double pick; (7) role/cutoff/exception và owner rõ; (8) QA/warehouse/SD owner xác nhận test evidence. Regression: full pick25, replay scanner, pick bổ sung2, quality split35/5, giảm25→20, count-with-open-task hoặc late delivery message.

</details>

## 17. Checklist nghiệm thu ghi nhận thiếu và lượng còn mở

- [ ] Dùng đúng ngữ cảnh **`thuong-mai`, TM01/K01, HH-08, L8, tháng 06/2026**; chỉ đọc dữ liệu thực hành được giao và không cộng các nhánh thử riêng.
- [ ] Nhận diện đúng `SO-08`, `DL-81` **50**, `DL-82` **25**, `GR-81` **60** tại **A01/HU-81** và `GR-82` **40** tại **A02/HU-82**.
- [ ] Trước picking DL-82 sau GI DL-81, **A01=10, A02=40, K01=50**; có cutoff rõ.
- [ ] Ca thiếu: **requested25, confirmed23, difference/unfulfilled2**, có exception reason và business reference.
- [ ] Kiểm WT gốc **và** follow-on WT / warehouse request / outbound delivery item; không đánh mất 2 chiếc vì WT đã `Confirmed with difference`.
- [ ] Không tự quy 2 chưa pick là **inventory loss** khi chưa kiểm HU/bin/physical inventory/availability.
- [ ] Nếu 23 đã chuyển từ A02 vào staging và chưa PGI, **A02=17, staging=23, A01=10, tổng K01=50** theo giả định snapshot.
- [ ] Nếu bổ sung hợp lệ2, tổng pick25, outstanding0; không tự tạo PGI/AR trước điều kiện nghiệp vụ.
- [ ] Scanner gửi lặp cùng WT pick25 **không trừ thêm25** hoặc tự sinh GI mới; giữ audit/ACK và event identity.
- [ ] Nhánh HU-82 **35 đạt +5 chờ kiểm**: tổng physical40, available35; không pick hàng chưa được release.
- [ ] Nhánh giảm đã pick25 xuống giao20 trước PGI: hoàn **5 về A02**, staging20, A02=20, không coi là customer return.
- [ ] Không trộn nhánh giảm với `RT-08` hàng trả từ khách: **HU-RT08** mới nhận5 và **CM-08** giảm800.000 chỉ ở ca chính.
- [ ] Khi WT mở và kiểm kê, có **cutoff, source/staging movement references, HU/bin/stock type** trước khi approve stock difference.
- [ ] Theo dõi `DL-82` thực xuất 11/06 nhưng thông điệp về ERP12/06; không tạo GI thứ hai do late delivery.
- [ ] Luồng chính sau giao đủ 75 và nhập trả5: **HU-81=10, HU-82=15, HU-RT08=5, tổng30**, AR/CM chỉ áp tại scope đúng.
- [ ] Mọi bản test có expected vs actual, client/build, WT/delivery docs, owner, trạng thái exception/follow-up và bằng chứng đối chiếu với IM/SD/FI.
- [ ] Defect được sửa ở đúng lớp (task/exception, stock status, queue, delivery integration) và retest/regression theo quyền; không dùng FI journal hoặc stock adjustment để che lỗi.

**Nguyên tắc chốt:** khi warehouse task yêu cầu **25** nhưng thực chỉ lấy được **23**, hệ thống phải thể hiện **23 đã thực hiện + 2 chưa được đáp ứng** ở đúng tầng chứng từ, đồng thời bảo toàn số lượng theo **HU, bin, stock type, staging và goods issue**. Xác nhận thiếu, xác nhận lặp và điều chỉnh delivery là **ba nghiệp vụ khác nhau**; chỉ khi cả ba được phân biệt và đối chiếu, số lượng còn mở mới là thông tin đáng tin cậy để điều hành kho và nghiệm thu SAP EWM.
