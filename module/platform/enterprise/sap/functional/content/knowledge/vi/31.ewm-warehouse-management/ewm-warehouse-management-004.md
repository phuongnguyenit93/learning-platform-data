# Xác định khu vực nhận, loại tồn và vị trí đích theo quy tắc cất hàng

## 1. Mục tiêu: ba quyết định khác nhau trong một lần nhập kho

Trong SAP Extended Warehouse Management (**SAP EWM**), một handling unit (**HU**) được dỡ xuống cửa nhận chưa có nghĩa nó đã nằm ở ô kệ cuối cùng, và một lô hàng đã tạo goods receipt (**GR**) chưa chắc đã **khả dụng để lấy bán**. Khi lập quy trình putaway, nhân viên nghiệp vụ cần trả lời ba câu hỏi độc lập:

1. **Hàng được nhận ở đâu?** Xác định cửa nhận (*door*), khu staging/receiving, điểm công tác nếu có và vị trí nguồn của tác vụ cất hàng.
2. **Hàng đang mang loại/trạng thái tồn nào?** Phân biệt unrestricted/available, quality inspection, blocked hoặc các trạng thái sở hữu/đặc biệt theo thiết kế. Stock type không đồng nghĩa tên bin.
3. **Hàng sẽ được cất đến đâu?** Hệ thống chọn storage type, storage section và **destination storage bin** theo strategy, đặc tính sản phẩm, HU, tồn đang có, dung lượng và trạng thái hàng.

Bài thuộc chương **Quản lý kho SAP EWM**, module **SAP_FUNCTIONAL**: cấu hình và kiểm chứng các luồng nghiệp vụ SAP từ mua hàng, bán hàng, sản xuất, logistics đến FI/CO, đồng thời đối chiếu dữ liệu chủ, chứng từ và bút toán để tìm sai lệch.

**Tình huống thực hành xuyên suốt** có mã `thuong-mai`, công ty **TM01**, kho **K01**, mặt hàng **HH-08**, đơn vị **chiếc**, tháng **06/2026**, giờ Việt Nam. Trọng tâm chỉ là nhánh **nhận hàng, putaway, loại tồn, HU/bin và đối chiếu với xuất/nhập trả**. Những nhánh thanh toán, xe vận tải, thuế, tín dụng và giao dịch nội bộ trong bộ thực hành là **độc lập**, không được cộng vào số lượng kho của HH-08.

Sau bài học, người học có thể:

- Đọc cấu trúc warehouse number → storage type → storage section → storage bin; phân biệt **receiving area** với **destination bin**.
- Xác định stock type/stock category phù hợp trước và sau QM, kiểm **physical quantity** khác **available quantity**.
- Lần theo putaway control indicator, warehouse process type (**WPT**), storage-type search sequence, storage-section/bin determination để giải thích vì sao chọn A01 hoặc A02.
- Đối chiếu từng HU, từng batch và warehouse task (**WT**) với inbound delivery, GR, material document và ERP stock.
- Xử lý **nhận từng phần, hàng trả lại có HU mới, quét lặp, tác vụ chưa confirm và nhánh hàng chờ kiểm** mà không nhân đôi hàng.
- Lập test case và evidence dùng để nghiệm thu quy tắc cất hàng, không nhầm một thao tác kho với posting FI.

> **Ranh giới cấu hình:** tình huống cho biết kho K01 và bin **A01/A02**, nhưng **không cung cấp EWM warehouse number, storage type/section, door, staging bin, WPT hay stock-type code cụ thể**. Các nhãn cấu hình đặt trong ví dụ phía dưới chỉ là **mã giả để minh họa cách quyết định**, không phải dữ liệu thực của TM01 và không được ghi như một mã đã tồn tại trong SAP.

## 2. Dữ liệu thực hành TM01/K01 phải giữ nguyên

### 2.1. Bối cảnh và dòng nhập–xuất liên quan

Công ty **TM01** có kho **K01**, mặt hàng **HH-08** theo chiếc, **batch L8**. Tồn đầu kỳ của ca chính bằng **0**. Hàng mua được xác nhận đạt chất lượng; hàng khách trả lại **đủ điều kiện bán**. Giá mua ban đầu **100.000 đồng/chiếc**; thuế, chiết khấu, tỷ giá trong ca chính bằng 0. Đây là dữ liệu về lượng và trạng thái; số FI chỉ dùng để kiểm **tính nhất quán**, không làm căn cứ chọn bin.

| Ngày 06/2026 | Chứng từ | Diễn biến đúng theo ca chính | Đối tượng EWM/kho cần tra |
| --- | --- | --- | --- |
| **04/06** | **GR-81**, **IV-81** | Nhận **60 chiếc HH-08**, batch **L8**, đóng trong **HU-81**, cất tại **A01**; invoice 6.000.000 đồng | Inbound/GR reference, HU-81, WT cất tới A01 |
| **05/06** | **HOLD-08** | Tạm ngừng **mua mới** từ NCC-08; PO-08 còn **40 chiếc chưa nhận** | Không tự coi hàng hợp lệ đã nhận là stock bị khóa |
| **07/06** | **GR-82**, **IV-82** | Sau phê duyệt nhận nốt PO-08, **40 chiếc** cùng batch **L8**, trong **HU-82**, cất **A02**; invoice 4.000.000 đồng | Inbound/GR reference, HU-82, WT tới A02 |
| **10/06** | **DL-81** | Xuất **50 chiếc** từ **A01** | Pick/warehouse task, GI document, HU-81 residual |
| **11/06** | **DL-82** | Xuất **25 chiếc** từ **A02**; scanner gửi lặp cùng pick task | Pick/WT reference, không xuất 25 hai lần |
| **12/06** | **RT-08** | Khách trả **5 chiếc batch L8 từ DL-82**, trong **HU-RT08 mới**, cất **A02**; hàng bán được | Returns reference, receiving/putaway, HU-RT08 tách HU-82 |
| **Sau RT-08** | Kiểm tồn | **A01: 10 HU-81; A02: 15 HU-82 + 5 HU-RT08 = 20** | Tổng **30 chiếc batch L8**, ba HU riêng |

**Cần nhớ hai quy tắc từ case:** các đợt nhập **GR-81 và GR-82 là hai receipts hợp lệ** của cùng PO/batch; **RT-08 gửi lặp không tạo HU hoặc lượng nhập thứ hai**. Nhóm xuất kho DL-82 có một lần xác nhận pick lặp nhưng chỉ xuất **25** theo chứng từ thật.

### 2.2. Những giả định quan trọng để tính đúng

- **Không tự thêm tồn đầu kỳ**, hàng của nhà cung cấp khác, tồn chuyển công ty hay batch khác vào HH-08/L8.
- **GR-81 = 60**, **GR-82 = 40**, tổng nhập mua **100 chiếc**. Không đưa hàng trả **5** vào dòng số lượng nhận mua của PO-08.
- **DL-81 = 50**, **DL-82 = 25**, tổng xuất khách **75 chiếc**; RT-08 thu hồi thực **5**, nên số lượng ròng đã bán **70** và tồn cuối **30**.
- Hàng **RT-08 đủ điều kiện bán** trong ca chính. Không tự chuyển HU-RT08 sang quality inspection/blocked nếu case không nói thế. Ngược lại, có **nhánh thử riêng** HU-82 gồm **35 đạt + 5 chờ kiểm**, và nhánh này phải **reset dữ liệu trước/sau**, không cộng vào trạng thái cuối ca chính.
- Trạng thái mua bị chặn **HOLD-08** và trạng thái thanh toán của nhà cung cấp **không tự biến thành stock type QI/blocked trong EWM**.
- Không có mã storage type, capacity hay HU type cụ thể; trong môi trường thật phải lấy từ EWM master và customizing.

## 3. Nhận diện các lớp đối tượng EWM trước khi chọn đích

| Đối tượng | Vai trò | Phải phân biệt với |
| --- | --- | --- |
| **Warehouse number** | Phạm vi cấu trúc và quy tắc EWM | Tên nghiệp vụ “K01” có thể là kho/địa điểm, chưa chắc là warehouse number kỹ thuật |
| **Door / staging area** | Điểm xe dỡ hàng, tập kết tạm khi nhận | Ô cất dài hạn A01 hoặc A02 |
| **Storage type** | Khu chức năng: nhận, kệ lưu trữ, high rack, bulk, quality... theo thiết kế | Một storage bin riêng lẻ |
| **Storage section** | Phân vùng bên trong storage type phục vụ tìm bin | Stock type hay tình trạng chất lượng |
| **Storage bin** | Địa chỉ vị trí tồn trong storage type | Mã HU, batch hoặc vật tư |
| **Handling unit (HU)** | Đơn vị đóng gói/di chuyển quản lý lượng hàng, ví dụ HU-81 | Bin; nhiều HU có thể cùng batch nhưng số lượng khác nhau |
| **Batch** | Lô truy xuất chất lượng, ở đây **L8** | HU; L8 xuất hiện trong HU-81, HU-82 và HU-RT08 |
| **EWM stock type / availability group** | Loại tồn và điều kiện khả dụng theo warehouse/process | Việc HU đang nằm ở receiving bin hay rack bin |
| **Warehouse task (WT)** | Lệnh thực thi một movement/putaway/pick theo source–destination | Chứng từ GR ở ERP và FI accounting document |
| **Warehouse order (WO)** | Nhóm warehouse tasks được giao theo warehouse order creation rules | Purchase order PO-08 |
| **Inbound delivery / outbound delivery** | Chứng từ logistics định hướng nhận/xuất; liên kết ERP/EWM | WT, HU hoặc hóa đơn FI |

**Nguyên tắc địa chỉ:** một bin được định danh trong **warehouse number + storage type + storage bin** (và có thể thêm section trong mô hình tìm kiếm). “A02” đơn lẻ không nhất thiết là khóa toàn hệ thống; nhiều storage types hoặc warehouses có thể có cùng chuỗi bin. Khi lấy report hoặc đối chiếu, phải xác định đủ phạm vi.

**Nguyên tắc trạng thái:** hai HU cùng batch L8, cùng nằm A02, có thể mang **stock types khác nhau** và **khả dụng khác nhau**. Ngược lại, HU ở staging/receiving không mặc định là QI; nó có thể đang ở receiving bin nhưng stock type được phép bán sau khi hoàn tất quy trình phù hợp. Chọn bin và chọn stock type là **hai bài toán liên quan nhưng không đồng nhất**.

## 4. Thứ tự quyết định: receiving area → stock type → putaway destination

~~~mermaid
flowchart TD
    IN["Inbound/return reference<br/>GR-81, GR-82 hoặc RT-08"] --> R["Xác định receiving door/staging<br/>WPT, door/area determination"]
    R --> ID["Quét HU, material HH-08, batch L8<br/>quantity, UoM và reference"]
    ID --> T{"Hàng có điều kiện<br/>được bán ngay?"}
    T -->|Có theo ca chính| U["Stock type/availability<br/>được phép cất và dùng theo quy tắc"]
    T -->|Đang chờ kiểm ở nhánh riêng| Q["Stock type quality inspection<br/>5 chiếc chưa khả dụng"]
    U --> S["Putaway: storage type search<br/>section → bin strategy"]
    Q --> QS["Putaway vùng/chiến lược QI<br/>theo cấu hình; không pick bán"]
    S --> D{"Đích đề xuất có hợp lệ?<br/>capacity, mixed HU, stock type"}
    D -->|Có| WT["Tạo và confirm WT<br/>source receiving → destination bin"]
    D -->|Không| EX["Exception/quy tắc fallback<br/>có phê duyệt, không tự chọn"]
    WT --> C["Kiểm HU/bin stock và<br/>ERP/EWM posting status"]
    QS --> C
~~~

Sơ đồ mô tả một **cách thiết kế và kiểm chứng**. Ở SAP thật, thứ tự xác định **warehouse process type, stock type, storage type search sequence, storage section và bin** có thể được phối hợp bởi cấu hình và quy trình inbound, quality hoặc returns; không coi các nút trên là transaction/menu cố định. Một vài triển khai cho phép **direct putaway**, một vài triển khai yêu cầu **GR staging rồi WT đến đích**.

### 4.1. Quyết định 1: receiving area, door và điểm nguồn

Tại cổng tiếp nhận, xác minh **inbound delivery, supplier/returns reference, warehouse number, door/staging assignment, HU label, product/batch/quantity**. Cửa nhận có thể được xác định theo delivery, transportation unit, staging determination hoặc các quy tắc của warehouse. Nếu không có door/staging cụ thể trong case, **không được ghi “GR-81 nhận ở cửa D01” như một dữ kiện có thật**.

Trong lab cấu hình, có thể gọi khu nhận minh họa là **RECV-EX (mã giả)** và bin tạm là **STAGE-EX (mã giả)**. Chúng chỉ giúp người học hình dung **WT source → destination**, tuyệt đối không thay A01/A02 là **vị trí cuối kỳ đã được cung cấp trong tình huống**. Nếu hệ thống chọn receiving location khác, lấy tên thật từ log/WPT của client.

### 4.2. Quyết định 2: loại tồn và tính khả dụng

Ca chính quy định **GR-81/GR-82 hàng đều đạt** và **RT-08 đủ điều kiện bán**. Vì vậy trong báo cáo cuối ca, các số lượng còn lại phải được đối chiếu vào **nhóm tồn có thể sử dụng để bán** theo thiết kế dự án, sau khi hoàn tất các bước quality/availability cần thiết. Không thể suy ra **một stock-type code chuẩn nhất định** từ dữ kiện chỉ có trạng thái “đạt”.

Trong nhánh kiểm thử **35 đạt/5 chờ kiểm**, phải ghi hai stock segments dù cùng batch L8 và cùng nguồn HU-82. **5 đang chờ kiểm không được cộng vào available-to-pick 35**, dù tổng physical quantity vẫn là 40. Nếu QM tích hợp, inspection lot, usage decision và stock posting cần được xem; **UD “accepted” chưa đủ chứng minh quantity đã được chuyển stock type** khi chưa có posting.

### 4.3. Quyết định 3: storage type/section/bin và WT

Sau khi có hàng hợp lệ, EWM xét **putaway control indicator của sản phẩm**, **WPT**, storage type search sequence, HU/storage category, đặc tính sản phẩm và **putaway strategy** của từng storage type. Chiến lược có thể là **fixed bin, next empty bin, addition to existing stock, bulk/pallet storage** hoặc quy tắc cụ thể của kho. Nếu bin được đề xuất không phù hợp **capacity, mixed storage, HU type, stock type, batch separation hoặc lock**, phải tạo exception/quy trình fallback.

Case đã xác định **HU-81 đích A01**, **HU-82 đích A02** và **HU-RT08 đích A02**. Một bài kiểm thử hợp lệ cần chứng minh **vì sao hệ thống đề xuất hoặc người được quyền xác nhận đúng các bin đó**, không tự phát biểu “A01 luôn chứa 60, A02 luôn chứa 40” như một quy tắc SAP mặc định. Bin có thể chứa nhiều HUs khi cấu hình/capacity cho phép; ở ca chính, **A02 có đồng thời HU-82 và HU-RT08 sau return** nên phải kiểm điều kiện này trong môi trường lab.

## 5. Những master data và customizing cần chuẩn bị

### 5.1. Nhóm dữ liệu tổ chức và sản phẩm

| Nhóm | Phải kiểm | Lỗi thường gặp |
| --- | --- | --- |
| **ERP–EWM organizational assignment** | Warehouse số kỹ thuật, plant, storage location, mapping warehouse/K01 | Dùng sai plant/SLoc hoặc kho EWM không trùng ERP |
| **Product master EWM** | HH-08, đơn vị base/alternate UoM, putaway control indicator, storage section indicator nếu có, stock attributes | Tìm sai storage type vì indicator trống hoặc lỗi UoM |
| **Batch** | L8 và dữ liệu batch có hiệu lực | Trộn hàng khác batch hoặc mất trace khi chuyển HU |
| **HU master/packaging** | HU-81/HU-82/HU-RT08, packaging material/HU type, nested HU nếu triển khai | HU đã closed, HU capacity không đủ, nhầm số HU và số chiếc |
| **Storage type/section/bin** | A01/A02 thuộc warehouse/storage type nào, bin có tồn tại/được phép putaway, capacity, mixed storage | Bin có tên đúng nhưng nằm storage type sai hoặc đang blocked |
| **Stock type / availability** | Mapping ERP stock category với EWM stock type/availability group và quality process | Tồn chờ kiểm bị đưa vào available; hàng đạt lại kẹt quality |
| **Warehouse process type** | WPT cho inbound, returns putaway, product/stock characteristics; source/dest determination | WPT sai khiến WT hướng về khu xuất hoặc khu chờ kiểm |
| **Search strategy** | Storage-type search sequence, section/bin search, putaway strategy và fallback | A02 không được chọn hoặc bypass capacity check |
| **User/roles** | Inbound GR, HU handling, WT create/confirm, quality posting, exception handling | Một người tự override bin/trạng thái không có lý do |

### 5.2. Mô tả kiểm cấu hình theo chuỗi

1. **Xác định warehouse scope:** từ TM01/K01 tìm mapping plant/SLoc và EWM warehouse number thực; kiểm product HH-08 có warehouse views phù hợp.
2. **Inbound/return process determination:** tách GR-81/GR-82 từ PO-08 với **RT-08 từ customer return**; chọn WPT thích hợp cho từng luồng.
3. **Receiving location:** kiểm door/staging/receiving determination, có yêu cầu scan HU tại GR area hay direct putaway.
4. **Stock type:** mapping điều kiện hàng “đạt” tới stock available; kiểm loại chờ kiểm của nhánh độc lập và bất kỳ sales/quality restrictions.
5. **Putaway control:** đọc indicator trên HH-08, loại HU và search sequence; không nhảy ngay tới một fixed bin nếu hệ thống không cấu hình fixed-bin strategy.
6. **Storage/bin selection:** xác minh A01, A02 có trong storage type/section phù hợp, không bị chặn, chứa được HU/quantity và phù hợp quy tắc mixed storage.
7. **Task execution:** xem WT source bin, destination bin, actual confirmation, exception codes và queue/warehouse monitor.
8. **ERP reconciliation:** xem kết quả GR/GI/posting ở ERP; putaway confirmation thường là **chuyển vị trí trong kho**, không nhất thiết tự tạo FI accounting document mới.

**Giao dịch/ứng dụng tham khảo:** EWM Warehouse Monitor (trong nhiều hệ thống SAP GUI là **/SCWM/MON**), ứng dụng inbound delivery, handling-unit management, warehouse task creation/confirmation, storage-bin/product master, queue monitor và ERP material document/stock reports. Tên app, màn hình và tcode phụ thuộc **embedded vs decentralized EWM, release và quyền truy cập**; không xem việc tồn tại một tcode là bằng chứng đã cấu hình đúng.

## 6. Thực hành nhập hàng ngày 04/06: GR-81, HU-81 đến A01

### 6.1. Precondition và sự kiện nhận

**Dữ kiện cố định:** PO-08 đặt 100 chiếc HH-08; ngày **04/06** hàng thực nhận **60 chiếc batch L8**, chứng từ **GR-81**, kiện **HU-81**, vị trí cất đích **A01**, supplier invoice **IV-81 = 6.000.000 đồng**. Hàng đạt nên không cần chuyển 60 sang QI trong ca chính.

**Các bước kiểm thử:**

1. Xác nhận PO-08/item, material HH-08, supplier NCC-08, warehouse K01, quantity dự kiến còn nhận và inbound delivery/receiving reference.
2. Quét HU-81 tại receiving location thật của hệ thống; xác minh **product HH-08, batch L8, quantity 60 chiếc, UoM**, không quét 60 HU.
3. Post GR theo quy trình ERP/EWM áp dụng và lưu inbound/GR/material document references; kiểm **một** business effect nhập **60**, không double khi scanner gửi lại.
4. Xác định stock type phù hợp với **hàng đạt**, kiểm WPT và search strategy. Hệ thống đề xuất **A01** hoặc người được quyền putaway chọn A01 theo policy; ghi rõ determination source.
5. Tạo/confirm WT chuyển HU-81 từ **receiving/source bin** tới **A01**; không chỉ chụp danh sách WT chưa confirmed.
6. Kiểm sau putaway: HU-81 chứa **60 chiếc L8 tại A01** khi chưa xuất, tổng nhập mua theo PO là **60**, còn nhận **40**.

**Kiểm FI/MM:** giả định mua giá **100.000 đồng/chiếc**. GR-81 ghi lượng **60**, giá trị mua ban đầu **6.000.000 đồng** theo định giá của case; invoice IV-81 ghi công nợ theo quy trình. Cần kiểm actual account determination ở client thay vì khẳng định một tcode EWM đã tạo bút toán AP. **WT cất tới A01 không tự tăng thêm 60 vào sổ FI**: hàng đã được ghi nhận tại GR theo design.

### 6.2. Bằng chứng đạt

| Lớp | Evidence | Điều kiện PASS |
| --- | --- | --- |
| Receiving | Inbound/GR reference, scan HU-81 | Đúng 60 chiếc HH-08/L8, không duplicate |
| Putaway | WT source/destination/confirmed time | WT tới A01 đã confirm, không còn WT nhận treo |
| EWM stock | HU/batch/bin report | HU-81 ở A01, 60 chiếc theo snapshot ngay sau GR |
| ERP/IM | GR/material document + stock | Tăng 60, không nhân hai lần do WT |
| Purchasing/FI | PO history, IV-81/accounting status | PO còn 40; invoice 6.000.000 theo ca, không lấy invoice làm stock type |

## 7. Thực hành nhập hàng ngày 07/06: GR-82, HU-82 đến A02

Sau GR-81, **PO-08 còn 40 chiếc**. Ngày **05/06** có **HOLD-08** tạm khóa đặt mới với NCC-08 do đề nghị đổi thông tin tài khoản; theo case, **trưởng mua đã phê duyệt tiếp nhận nốt PO-08** vào ngày **07/06**. Vì vậy **GR-82 cho 40 chiếc còn lại** là một nhận hàng hợp lệ trong luồng cũ, không phải tạo PO mới để vượt khóa.

### 7.1. Thao tác và điểm kiểm

1. Tra PO-08/item: đã GR 60; open quantity **40**. Chứng minh đã có phê duyệt tiếp tục đơn cũ; phân biệt purchasing block với **quality stock block**.
2. Tại receiving, quét **HU-82** đúng **40 chiếc batch L8**, không gộp với HU-81 chỉ vì cùng material/batch.
3. Post **GR-82** một lần; kiểm material/inbound document và PO history: cumulative GR **60 + 40 = 100**, open receipt **0**.
4. Kiểm stock type hàng đạt theo case; giải thích storage-type/bin determination làm HU-82 đi tới **A02**. Nếu A02 được khai fixed bin hoặc dựa capacity trong client, đọc chính sách thật thay vì tự gán strategy.
5. Confirm warehouse task đưa **HU-82 đến A02**, ghi source bin, destination bin, user/timestamp và HU.
6. Đối chiếu snapshot trước outbound: **A01 có 60 HU-81, A02 có 40 HU-82**, tổng stock **100 chiếc** batch L8.

### 7.2. Những trường hợp phải chặn hoặc phân loại

- **Đề xuất bin không tương thích HU/capacity:** dừng WT/đề xuất fallback được duyệt; **không ép** A02 thành hợp lệ nếu master/config không cho.
- **GR-82 được post nhưng WT chưa confirm:** ERP stock có thể đã nhận 40, còn HU vẫn ở receiving/staging; **không báo “đã cất vào A02”**.
- **WT confirmed nhưng ERP GR/queue pending:** đối chiếu thực trạng EWM–ERP, không tự post GR lần thứ hai từ ERP chỉ để thấy G/L.
- **HOLD-08:** chặn PO mới theo policy mua, không tự phân loại 40 thành blocked stock. Chỉ chuyển stock type nếu có lý do chất lượng/tuân thủ khác.
- **Sai batch:** không đổi batch L8 thành batch mới chỉ vì HU-82 khác HU-81.

## 8. Quy tắc cất hàng và vì sao đích A01/A02 có thể khác nhau

### 8.1. Mô hình xác định đích có thể kiểm thử

Một bản mô tả cấu hình nên được viết theo dạng **đầu vào → rule → kết quả → bằng chứng**:

| Lớp rule | Đầu vào cần tra | Kết quả phải giải thích |
| --- | --- | --- |
| **WPT determination** | Delivery category, warehouse, process, stock type, product, HU | WPT cho goods receipt/return, không nhầm với picking |
| **Storage type search** | Putaway control indicator của HH-08, WPT, stock type và các điều kiện cấu hình | Danh sách storage types được phép theo thứ tự ưu tiên |
| **Storage section search** | Storage type đã chọn, product/section indicator, nhóm khu vực | Chọn vùng khả dụng trong storage type |
| **Bin strategy** | Fixed-bin/next-empty/addition/bulk, bin/hazard/capacity/HU compatibility | Một bin hợp lệ hoặc thông báo không tìm được bin |
| **HU-level execution** | HU ID, packaging, actual quantity, source bin, destination bin | WT đầy đủ reference và trạng thái confirmed |
| **Integration reconciliation** | Inbound material document, WT/HU/stock, ERP posting status | Không ghi stock thêm khi chỉ dịch chuyển bin |

**Lưu ý:** trường hợp **hai HUs cùng batch L8** không bắt buộc cất cùng bin. Quy tắc **capacity**, tách theo lần nhận, HU type, storage strategy hoặc phân bổ vị trí đã duyệt có thể dẫn tới **A01 và A02**. Dữ liệu ca chỉ xác nhận **đích cuối là A01/A02**, **không xác nhận lý do kỹ thuật chính xác**; người học phải lấy log/config của môi trường để chứng minh quyết định.

### 8.2. Pseudocode nghiệp vụ (không phải chương trình SAP)

~~~text
INPUT: warehouse, inbound item, HH-08, batch L8, HU, quantity, stock status
1. Validate inbound/return reference and actual received quantity.
2. Determine receiving door/staging area as configured.
3. Determine stock type/availability from GR, QM and returns policy.
4. Determine warehouse process type for this movement.
5. Obtain putaway-control indicator and storage-type search sequence.
6. Find eligible storage type and storage section.
7. For each destination bin candidate, validate:
     - bin exists, not blocked for putaway;
     - HU/product/batch/stock type are allowed;
     - weight, volume, quantity and mixed-storage restrictions pass;
     - capacity and process-specific constraints pass.
8. Select the eligible bin per strategy; create warehouse task.
9. Confirm warehouse task with the real HU and destination bin.
10. Compare inbound/GR quantity with HU, bin/stock-type quantity
    and ERP quantity, and keep document references.
ON FAILURE: record exception, do not silently change stock type or bypass capacity.
~~~

Các điều kiện trên là **tiêu chí nghiệp vụ để kiểm hệ thống**, không phải chứng minh EWM chuẩn chạy code theo đúng mười bước. Nếu hệ thống dùng **slotting, fixed-bin assignment, warehouse order creation rule, process-oriented storage control, layout-oriented storage control** hoặc nhiều WT liên tiếp, phải mô tả từng bước thực tế trong test sheet.

### 8.3. Xử lý A02 có nhiều HU

Sau ngày 12/06, **A02 có HU-82 còn 15 và HU-RT08 chứa 5**, tổng **20 chiếc**. Do đó kiểm nghiệm thu cần xác nhận **mixed HU / putaway capacity** cho hai HU cùng material, batch, stock status ở A02 **theo cấu hình thực**. Không “gộp” số HU-RT08 vào HU-82 để cho report gọn, vì việc hàng trả giữ HU mới là dữ kiện truy xuất.

Nếu warehouse master thực tế chỉ cho phép **một HU trên A02**, sự khác biệt với case là **BLOCKED_BY_CONFIG** cần giải thích/điều chỉnh fixture được duyệt. Không sửa dữ kiện bằng cách tự chuyển HU-RT08 sang A03 (mã không được cung cấp).

## 9. Nhận hàng trả RT-08: cùng batch nhưng HU mới và nguồn nghiệp vụ khác

Ngày **12/06**, khách **KH-08** trả **5 chiếc batch L8** từ **DL-82**, được ghi bằng **RT-08**. Ca chính xác định hàng **đủ điều kiện bán**, được đưa vào **HU-RT08 mới** tại **A02**. Trước đó, DL-82 đã xuất thực **25 chiếc** ngày **11/06** và dữ liệu ERP nhận phiếu xuất ngày **12/06 07:30**, **trước RT-08**.

### 9.1. Trình tự đúng

1. Xác minh **return reference RT-08 → DL-82/item** và batch L8; kiểm 5 chiếc này thực sự thuộc hàng trả của khách, không phải **GR-82 thêm 5** từ supplier.
2. Xác nhận inbound/returns warehouse process và receiving area cho hàng trả; kiểm tài liệu kiểm chất lượng/đủ bán theo case.
3. Tạo/scan **HU-RT08 riêng**, số lượng **5 chiếc**, stock type sau acceptance phù hợp hàng được bán; giữ trace tới DL-82/RT-08.
4. Xác định đích **A02**, kiểm bin capacity/compatibility khi tại đây còn **HU-82**; create và confirm WT nếu quy trình yêu cầu.
5. Đối chiếu **EWM HU/stock → ERP material/return posting → SD credit memo CM-08** theo đúng quy trình. Case cho **CM-08 giảm phải thu 800.000 đồng**; không coi credit memo là chứng từ putaway.
6. Gửi lại **cùng RT-08** hoặc scanner event: không tạo thêm **5 chiếc**, không thêm HU thứ hai hay CM-08 thứ hai.

**Điểm bắt buộc:** vì ca chính nói hàng trả lại bán được, **không suy rằng hàng từ khách luôn phải blocked/QI**. Dự án thực tế có thể đưa returns qua inspection trước khi release; nếu có, phải chứng minh đã có decision/posting làm hàng khả dụng. Dữ kiện ca chính là **trạng thái sau xử lý hợp lệ**; thiếu bước trung gian trong mô tả không cho phép bịa ngày/giờ nhận.

### 9.2. Biến động số lượng qua các mốc

| Mốc | HU-81 tại A01 | HU-82 tại A02 | HU-RT08 tại A02 | Tổng kho HH-08/L8 |
| --- | ---: | ---: | ---: | ---: |
| Sau GR-81, 04/06 | **60** | 0 | 0 | **60** |
| Sau GR-82, 07/06 | **60** | **40** | 0 | **100** |
| Sau DL-81, 10/06 | **10** | **40** | 0 | **50** |
| Sau DL-82, 11/06 | **10** | **15** | 0 | **25** |
| Sau RT-08, 12/06 | **10** | **15** | **5** | **30** |

**Công thức đối chiếu:**

~~~text
Total purchase receipts:         60 + 40 = 100 chiếc
Total customer outbound:         50 + 25 =  75 chiếc
Saleable customer returns:                 5 chiếc
Final warehouse stock:         100 - 75 + 5 = 30 chiếc

A01: HU-81                           10 chiếc
A02: HU-82 15 + HU-RT08 5             20 chiếc
Total A01 + A02                       30 chiếc
~~~

Trong ca chính **30 chiếc** là tổng tồn vật lý và hàng trả **được bán lại**. Một bản ghi **return pending** không được cộng vào available stock trước khi accepted/posted theo quy trình; bảng trên là **trạng thái sau RT-08 đã được nhận và xử lý hợp lệ**.

## 10. Biến thể riêng: HU-82 có 35 đạt và 5 chờ kiểm

Bộ tình huống yêu cầu **đặt lại dữ liệu sau mỗi phép thử**. Vì vậy trước thử nghiệm này, quay về trạng thái phù hợp ở thời điểm nhập **HU-82 = 40 chiếc ngày 07/06**, **không giữ các lần xuất DL-81/DL-82 hoặc RT-08 của ca chính** nếu chúng ảnh hưởng tập kiểm. Nhánh này không đổi purchase receipts hoặc invoice amounts của ca chính nếu không có điều kiện mới được duyệt, nhưng thay đổi **stock availability** ở mức warehouse.

### 10.1. Bảng phân loại sau khi tách

| Loại | Quantity trong đợt HU-82 | Khả năng sử dụng |
| --- | ---: | --- |
| **Đạt, được phép sử dụng/bán** | **35 chiếc** | Có thể tham gia kiểm ATP/pick khi phù hợp quyền và quy tắc |
| **Chờ kiểm** | **5 chiếc** | **Không pick như unrestricted**, chờ quality disposition |
| **Tổng vật lý** | **40 chiếc** | **Không đổi** |

~~~text
Physical stock HU-82 receipt         = 40 chiếc
Unrestricted/available portion      = 35 chiếc
Quality-inspection portion           =  5 chiếc
Check: 35 + 5                        = 40 chiếc
~~~

**Không kết luận “40 chiếc đã mất 5”**: năm chiếc chỉ chuyển vào **stock type khác**, không ra khỏi nhà máy. Nếu EWM yêu cầu tách stock segments ra nhiều HU hoặc warehouse tasks khi một HU không thể chứa mixed stock types theo cấu hình, thì phải dùng **cơ chế split HU/stock phù hợp** và lưu references; tình huống chỉ xác định **35/5**, **không đưa mã HU con** nên không tự bịa.

### 10.2. Khu đích theo trạng thái

Với **35 chiếc đạt**, hệ thống có thể đề xuất khu cất hàng khả dụng trong chiến lược thông thường, nhưng vẫn phải kiểm **bin A02** theo fixture và quy tắc. Với **5 chiếc chờ kiểm**, stock type và rule putaway có thể yêu cầu **một storage type/section riêng cho quality** hoặc quản lý trạng thái QI ngay trong một khu cho phép; **không mặc định phải đặt một mã bin Q01** vì tình huống không cấp mã này.

**Cách kiểm cụ thể:** lọc theo **material HH-08 + batch L8 + HU-82 hoặc HU split references + stock type**. So physical 40, available 35, QI 5. Sau **usage decision/stock posting** được phép cho 5 chiếc, mới kiểm chúng chuyển sang available nếu kết quả kiểm đạt. Nếu không đạt, blocked/return/scrap là **quyết định theo chứng từ riêng**, không tự xuất bỏ vì “chờ kiểm”.

### 10.3. Ca biên trong picking

Đề yêu cầu từ HU-82 **25 chiếc cho DL-82** trong ca chính. Trong **nhánh tách 35/5**, nếu thử pick 25 từ **35 chiếc đạt** thì đủ khả dụng theo lượng (nếu không có reservations/locks khác), còn **5 QI phải giữ nguyên**. Ngược lại nếu cố pick **38** từ HU-82 khi chỉ **35 available**, hệ thống phải **chặn hoặc đề xuất phần 35 theo process**, không lấy 3 chiếc QI để lấp đơn.

**Không gộp kết quả nhánh 35/5 với bảng tổng tồn cuối 30 của ca chính.** Muốn tính tồn cuối cho nhánh này, phải chạy lại đầy đủ sự kiện theo cùng snapshot và rule; dữ kiện tập test chỉ yêu cầu chứng minh **physical 40, available 35, QI 5** ở bước split.

## 11. Đối chiếu xuất kho và lặp tác vụ để không phá kết quả putaway

Putaway tạo điểm khởi đầu của stock có thể pick; khi outbound diễn ra, phải ghi đúng **source bin/HU**, lượng đã lấy và status ERP/Warehouse. Theo case:

- **DL-81 ngày 10/06:** pick/issue **50 chiếc từ A01/HU-81**. HU-81 từ 60 còn **10**.
- **DL-82 ngày 11/06:** pick/issue **25 chiếc từ A02/HU-82**. HU-82 từ 40 còn **15**.
- Scanner **gửi lại cùng pick task 25 chiếc DL-82**: phải đối chiếu task identity và confirmation đã post, **không trừ thêm 25**. Nếu trừ trùng, HU-82 sẽ hiện số âm hoặc sai 25 so với thực tế.
- **DL-82** được kho thuê ngoài chuyển phiếu xuất vào ERP ngày **12/06 07:30** trong khi xuất thực ngày **11/06 08:30**: hai mốc phải tách. Giờ gửi muộn không tự tạo một shipment mới vào ngày 12.
- **RT-08 ngày 12/06** trả 5 vào HU-RT08, không sửa tồn lịch sử của HU-82 như thể DL-82 chỉ xuất 20.

### 11.1. Kiểm soát nguồn–đích cho sự kiện lặp

~~~mermaid
flowchart LR
    SC["Scanner/WMS event<br/>DL-82 pick 25"] --> ID{"Cùng task/event identity<br/>đã confirmed?"}
    ID -->|Chưa| P["Confirm đúng một pick/WT<br/>và liên kết delivery"]
    ID -->|Đã có| OLD["Đọc kết quả cũ và log replay<br/>không trừ stock thêm"]
    P --> ERP["Kiểm ERP goods issue status<br/>tham chiếu DL-82"]
    OLD --> ERP
    ERP --> REC["Đối chiếu HU-82 còn 15<br/>không nhân đôi DL/GR"]
~~~

Một ứng dụng EWM/ERP nhất định có thể hỗ trợ chống duplicate theo WT ID, nhưng **không mặc định middleware và mọi giao diện của dự án đều idempotent**. Bài test phải kiểm thực tế **warehouse task + delivery + material document + EWM quantity + ERP quantity** sau replay.

### 11.2. Nhánh picking chưa đủ lượng, không đảo lẫn ca chính

Một nhánh thử riêng có yêu cầu lấy **25 chiếc** nhưng thực tế chỉ lấy được **23 chiếc**, còn **2 chiếc mở**. Phải ghi **pick confirmation 23**, open 2 và xử lý bổ sung/short pick theo quy tắc, không tự coi đã xuất 25.

Nhánh độc lập khác đã pick **25** nhưng khách giảm còn **20 trước khi xuất**: trả **5 về A02** theo WT/cancellation hoặc stock movement phù hợp. Đây là **hàng chưa giao** quay về bin, khác **RT-08 là hàng đã giao rồi khách trả**. Không cộng 5 này vào HU-RT08 của ca chính.

## 12. Đối chiếu EWM, ERP IM và FI theo đúng thời điểm

### 12.1. Những biến động nào có và không có tác động FI?

| Sự kiện | Tác động quản lý kho | Tác động FI/CO thường cần kiểm |
| --- | --- | --- |
| GR-81 và GR-82 có định giá | Tăng physical stock 60/40, tạo inbound/material documents | Inventory và tài khoản đối ứng theo PO/account determination |
| Putaway WT từ khu nhận tới A01/A02 | **Đổi storage bin**, không tự tăng quantity sở hữu | Thường **không sinh thêm bút toán giá trị** chỉ vì chuyển bin nội bộ |
| Tách 35 đạt/5 QI | Chuyển **stock type/availability**, physical vẫn 40 | Tùy stock posting/valuation; không tự ghi loss 5 |
| DL-81, DL-82 GI | Giảm stock xuất khách 50/25 | Có thể giảm inventory và ghi COGS trong luồng bán hàng phù hợp |
| RT-08 nhận 5 | Tăng stock bán được sau returns processing; HU mới | Return/credit/accounting effect theo document và giá trị liên quan |
| Scanner replay pick/return | **Không đổi lượng** nếu business effect đã post | **Không được nhân đôi FI/CO** |
| Hóa đơn IV-81/IV-82 | Không tự tăng HU/bin quantity | AP/GR-IR/tax theo invoice verification |
| IN-08 cước mua phân bổ | Không tự thêm 10 chiếc hoặc HU | Điều chỉnh giá trị inventory/COGS theo quy tắc case |

**Lưu ý:** ERP/IM và EWM có thể cập nhật **khác thời điểm** qua queue, đặc biệt với decentralized EWM. Khi goods receipt/goods issue vẫn pending ở một phía, phải lưu exception và xem **source–target reference/processing status**; không tạo một GR/GI thủ công thứ hai để “khớp” số tổng.

### 12.2. Đối chiếu lượng trước rồi tới giá trị

Công thức ca chính:

~~~text
Opening stock HH-08 / L8            0 chiếc
GR-81                                +60
GR-82                                +40
DL-81                                -50
DL-82                                -25
RT-08                                 +5
End stock                            30 chiếc

A01/HU-81                            10 chiếc
A02/HU-82                            15 chiếc
A02/HU-RT08                           5 chiếc
Physical available                   30 chiếc
~~~

Về giá trị trong nhánh tài chính **cùng ca chính**, nguyên giá mua **100.000 đồng/chiếc**. Ngày **15/06** có hóa đơn **cước mua IN-08 = 1.000.000 đồng**, được phân bổ cho **toàn bộ 100 chiếc** mua, kể cả hàng đã bán, tức **10.000 đồng/chiếc**. Vì vậy sau phân bổ cước mua, giá trị mẫu **110.000 đồng/chiếc**:

~~~text
Ending stock:           30 × 110.000 = 3.300.000 đồng
Net sold quantity:      75 - 5       = 70 chiếc
Net COGS:               70 × 110.000 = 7.700.000 đồng
Cost of inbound freight allocated:   100 × 10.000 = 1.000.000
~~~

Đây là **giá trị sau phân bổ cước mua theo quy ước của case**; nó không làm thay đổi warehouse bin, HU hoặc lượng của bất kỳ movement nào. **Cước giao cho khách** được hạch toán **riêng chi phí bán hàng**, không làm tăng giá nhập HH-08. Trong SAP thật, cơ chế actual costing, moving average, stock capitalization hoặc cost-of-sales adjustment tùy cấu hình; expected FI reports phải dựa **valuation method và chứng từ định giá đã duyệt**.

### 12.3. Cut-off: hai thời điểm cho cùng DL-82

Case nêu **xuất kho DL-82 thực tế lúc 08:30 ngày 11/06**, nhưng ERP nhận phiếu xuất **07:30 ngày 12/06**, chậm **23 giờ**. Phải ghi cả **event time** và **ERP processing timestamp**. **Không tự lùi/ngầm đổi posting date** hay xem dữ liệu nhận trễ như một lần giao thứ hai. Trước khi khóa kỳ **30/06/2026 23:59**, cần bảo đảm goods issue, return, FI document và warehouse movements liên quan đều đã đối chiếu cùng scope/kỳ.

Khi một WT đã confirm mà ERP IM chưa có material document, phải mở trace **queue/message ID → delivery/GR/GI ID → ERP posting**. Trạng thái HU/bin đúng không đủ để báo FI đã ghi; ngược lại FI GR đúng không chứng minh hàng đã cất vào bin cuối.

## 13. Bộ kiểm thử cho quy tắc nhận, loại tồn và chọn vị trí

| Test ID | Kịch bản | Expected result |
| --- | --- | --- |
| **EWM-01** | GR-81 nhập 60 HH-08/L8, HU-81 | Một GR effect, receiving reference đầy đủ |
| **EWM-02** | Putaway HU-81 | Destination **A01**, WT confirmed, stock HU-81 60 |
| **EWM-03** | GR-82 nhập 40 cùng L8, HU-82 | PO received 100, stock batch L8 tổng 100 trước outbound |
| **EWM-04** | Putaway HU-82 | Destination **A02**, HU khác HU-81, WT confirmed |
| **EWM-05** | HOLD-08 của vendor khi PO-08 còn 40 | Quyền mua mới bị chặn theo policy, nhưng GR-82 đơn cũ hợp lệ sau duyệt; không tự đổi stock type |
| **EWM-06** | Bin A02 blocked/quá capacity trong test riêng | WT không bị ép sang A02; rule fallback/exception được log |
| **EWM-07** | Scan lại GR-81 hoặc GR-82 cùng event identity | Không tạo second GR/duplicate stock; reference cũ truy được |
| **EWM-08** | DL-81 pick 50 từ A01 | HU-81 còn 10, source bin đúng |
| **EWM-09** | DL-82 pick 25 từ A02 | HU-82 còn 15, goods issue và warehouse status khớp |
| **EWM-10** | DL-82 pick WT replay | Không trừ 25 lần hai, EWM/ERP quantity bất biến |
| **EWM-11** | RT-08 trả 5 đã bán, HU mới | A02 +5 HU-RT08; giữ link DL-82; saleable theo case |
| **EWM-12** | RT-08 replay | Không thêm HU, không cộng 5 lần hai, không phát sinh credit memo thứ hai |
| **EWM-13** | Snapshot cuối ca | A01 10 + A02 15+5 = 30, cùng batch L8 |
| **EWM-14** | Nhánh HU-82 split 35 đạt/5 chờ kiểm | Physical 40, available 35, QI 5; không mất 5 |
| **EWM-15** | Thử pick 38 khi chỉ 35 available | Không pick từ QI; short pick/blocked theo process |
| **EWM-16** | Putaway WT chưa confirm | Vẫn ở receiving/source; không báo HU đã vào A01/A02 |
| **EWM-17** | ERP queue delayed | Truy message, không post lại GR/GI trùng |
| **EWM-18** | Inventory value sau IN-08 | 30 chiếc còn kho giá 3,3 triệu, physical vẫn 30 |

**Bằng chứng cho mỗi test:** client/warehouse number, inbound hoặc return document/item, HU ID, batch, stock type, source/dest bin, WT number/status, posting time, ERP material document nếu có, số lượng trước–sau và user. Test **PASS** khi cả logic quantity/status/reference và mapping ERP–EWM đều đúng; không dùng duy nhất dòng “WT confirmed” để nghiệm thu FI.

## 14. Bài tập thực hành: xác định receiving, stock type và đích

### 14.1. Đề bài A — hoàn thành luồng kho chính

Công ty TM01, kho K01, hàng **HH-08** batch **L8**, tồn đầu 0. Ngày 04/06, **GR-81** nhận **60 chiếc**, HU-81 cất **A01**; ngày 07/06, **GR-82** nhận thêm **40 chiếc**, HU-82 cất **A02**. Sau đó DL-81 xuất **50 chiếc từ A01**, DL-82 xuất **25 chiếc từ A02**, khách trả **5 chiếc** theo **RT-08** đủ điều kiện bán vào **HU-RT08 mới tại A02**. Không có movement khác. Scanner gửi lặp cùng pick task DL-82 và cùng return RT-08.

Yêu cầu:

1. Xác định đối tượng nào là **receiving area**, đối tượng nào là **destination bin** và đối tượng nào là **HU**. Có được gán receiving area kỹ thuật là A01 chỉ vì HU-81 cuối cùng ở A01 không?
2. Tính lượng tại **A01/HU-81**, **A02/HU-82**, **A02/HU-RT08** và tổng kho cuối kỳ.
3. Quy tắc kiểm để **không ghi trùng** khi pick task DL-82/return RT-08 gửi lại là gì?
4. Vì sao HU-81 và HU-82 cùng batch L8 vẫn phải truy vết riêng, và vì sao không được gộp HU-RT08 vào HU-82?
5. Trước khi quyết định A02 hợp lệ cho cả hai HU, cần xem những rule/storage master nào?

### 14.2. Đề bài B — nhánh kiểm tồn chờ chất lượng

**Reset dữ liệu trước khi thử**, tại mốc HU-82 được nhận **40 chiếc batch L8**. Trong bài thử độc lập, phân loại **35 chiếc đạt** và **5 chiếc chờ kiểm**, chưa có chuyển loại stock sau inspection. Yêu cầu:

1. Lượng tồn vật lý, lượng khả dụng và lượng QI bằng bao nhiêu?
2. Một yêu cầu pick **38 chiếc chỉ từ HU-82** có thể lấy đủ theo stock availability không? Nếu không, thiếu mấy chiếc?
3. Có thể kết luận năm chiếc chờ kiểm phải chuyển đến “Q01” không khi tình huống không có storage bin đó? Giải thích.
4. Khi QM sau này chấp thuận 5 chiếc, phải có bằng chứng gì trước khi nâng available từ 35 lên 40?
5. Có được cộng năm chiếc chờ kiểm này vào bảng tồn cuối ca chính cùng HU-RT08 không?

### 14.3. Đáp án tự đối chiếu

**Bài A:**

1. **Receiving area** là khu nhận/staging do **EWM warehouse configuration** xác định (không có mã cụ thể trong tình huống); **A01/A02** là **destination storage bins** đã được cho; **HU-81/HU-82/HU-RT08** là các handling units. **Không** tự coi A01 là receiving area chỉ vì đó là bin đích.
2. A01/HU-81 = **60−50 = 10**; A02/HU-82 = **40−25 = 15**; A02/HU-RT08 = **5**. Tổng = **10+15+5 = 30 chiếc**, cùng batch L8. GR mua ròng 100, xuất 75, khách trả 5.
3. Tra **source task/event identity, SAP warehouse task confirmations, delivery/return documents và posting effects**; cùng một identity đã xử lý chỉ xác nhận/lấy lại kết quả, không trừ hay cộng quantity lần hai.
4. Batch L8 dùng chung nhưng **HU identity khác** và mỗi HU có nguồn, lịch sử WT, vị trí/tồn riêng. HU-RT08 gắn **RT-08 từ DL-82**, nên phải giữ reference lịch sử hàng trả; không xóa dấu vết bằng cách trộn HU.
5. Xem **warehouse number/storage type/section, bin capacity, mixed-HU restriction, stock-type compatibility, WPT, putaway control indicator và search strategy**. Nếu cấu hình ngăn hai HU cùng bin, đánh BLOCKED_BY_CONFIG, không sửa số case tùy tiện.

**Bài B:**

1. Physical = **40 chiếc**, available = **35**, QI = **5**; physical không mất lượng.
2. **Không**; từ 35 chiếc được pick, yêu cầu 38 thiếu **3 chiếc**. Không lấy hàng QI để bù.
3. **Không**. Stock type QI không quyết định duy nhất bin Q01; destination phải được chọn theo rule/config warehouse thật và case không cấp mã đó.
4. Cần **inspection result/usage decision có hiệu lực và stock-type/stock-posting evidence**, warehouse task nếu có, cùng report sau chuyển loại: QI 0, available 40, physical vẫn 40.
5. **Không.** Đây là **nhánh thử độc lập đã reset**, không thêm năm chiếc “chờ kiểm” vào ca chính, nơi RT-08 là năm chiếc hàng trả được bán lại.

## 15. Checklist nghiệm thu và kinh nghiệm xử lý sai lệch

- **Đúng phạm vi:** TM01/K01, kỳ 06/2026, HH-08 chiếc, batch L8, không cộng các nhánh thanh toán/vận tải/thuế vào stock.
- **Đúng receiving:** inbound/return xác định warehouse number, door/staging/receiving bin theo cấu hình; không bịa mã khu nhận.
- **Đúng loại tồn:** GR-81, GR-82 và RT-08 của ca chính đạt/được bán; nhánh riêng HU-82 có **35 available + 5 QI** và chỉ tính 35 để pick.
- **Đúng putaway:** HU-81 → **A01**, HU-82 → **A02**, HU-RT08 → **A02**; kiểm capacity/strategy và WT confirmed.
- **Đúng HUs và batch:** cả ba HUs thuộc batch **L8** nhưng không bị gộp IDs; RT-08 giữ reference giao hàng DL-82.
- **Đúng quantity:** GR-81 **60**, GR-82 **40**, DL-81 **50**, DL-82 **25**, RT-08 **5**; tồn **A01 10 + A02 15+5 = 30**.
- **Đúng lặp sự kiện:** scanner replay DL-82 không trừ thêm 25; RT-08 replay không tạo HU/return/credit lần hai.
- **Đúng thời gian:** DL-82 xuất thực ngày 11/06, ERP nhận phiếu ngày 12/06; không coi ngày nhận message là ngày xuất hàng mới.
- **Đúng liên phân hệ:** putaway WT không tự tạo GR/FI mới; ERP/EWM material docs, stock và accounting status có thể đối chiếu.
- **Đúng giá trị:** cước mua 1.000.000 phân bổ cho 100 làm giá trị ca **110.000/chiếc**; stock 30 chiếc **3.300.000**, giá vốn thuần **7.700.000** mà không thay đổi bin/quantity.
- **Đúng evidence:** lưu report/run ID, warehouse task, source/dest bin, HU/batch, stock type/available, ERP posting, before–after snapshot và người phê duyệt.

**Tiêu chí đạt bài học:** từ inbound GR-81/GR-82 và return RT-08, người học xác định được **đúng khu nhận (theo cấu hình), đúng stock type/khả dụng và đúng destination bin A01/A02**, bảo toàn **HU-81/HU-82/HU-RT08 và batch L8**, chứng minh **tồn cuối 30 chiếc** không bị nhân đôi bởi scanner/replay, và tách riêng trường hợp **35 đạt/5 chờ kiểm** khỏi ca chính bằng bằng chứng EWM–ERP có thể kiểm thử lại.

