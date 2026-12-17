# Tách handling unit có hàng đạt và hàng chờ kiểm tra mà vẫn giữ được thông tin lô

## 1. Mục tiêu, bối cảnh và phạm vi

Trong **SAP Extended Warehouse Management (SAP EWM)**, một **handling unit (HU)** là đơn vị đóng gói có mã nhận diện, nhưng **không nhất thiết mọi chiếc hàng nằm trong HU đều có cùng trạng thái được phép xuất**. Khi một kiện chứa cả hàng **đạt** và hàng **chờ kiểm tra chất lượng**, doanh nghiệp phải tách được phần cần cách ly mà vẫn giữ **material, batch/lot, stock attributes, số lượng và truy vết HU cha–con hoặc HU nguồn–đích**. Tách bao bì vật lý nhưng đánh mất số lô hoặc tự chuyển hàng chờ kiểm thành tồn khả dụng có thể dẫn tới giao nhầm hàng hoặc không thể thu hồi khi phát hiện lỗi.

Bài thuộc chương **Quản lý kho SAP EWM** của **SAP_FUNCTIONAL**: cấu hình và kiểm chứng các nghiệp vụ mua hàng, bán hàng, logistics, tài chính và đối chiếu chứng từ giữa những phân hệ. Trọng tâm là **tách phần đạt/phần chờ kiểm của một HU**, xác minh **stock type/QM status** đúng sau tách, đồng thời đối chiếu **EWM warehouse stock ↔ warehouse tasks ↔ MM/ERP stock ↔ outbound delivery** nếu luồng tích hợp được triển khai.

Sau bài học, người học có thể:

1. Phân biệt **HU**, **product stock item/quant**, **batch**, **stock type**, **warehouse task (WT)** và **inspection document/inspection lot**.
2. Chọn cách **repack/split HU** để chia một kiện thành hai phần có trạng thái xử lý khác nhau mà không làm đổi tổng lượng vật lý.
3. Giữ nguyên **lô L8** trên cả phần đạt và phần chờ kiểm; bảo toàn nguồn gốc **HU-82/GR-82/PO-08**.
4. Kiểm quyền **available-to-pick**, stock type/availability group và trạng thái **QM pending**, không coi “hàng có mặt trong kho” là “hàng được phép bán”.
5. Kiểm soát đồng bộ EWM–ERP, warehouse task chưa hoàn tất, scanner retry, hàng trả lại và tránh tạo giao dịch trùng.
6. Thực hiện bài tập số và bộ **UAT positive/negative** với bằng chứng nguồn, kết quả sau split, quyết định kiểm nghiệm và đối chiếu tồn.

### Phạm vi thực hành được giao

Sử dụng **PRACTICE_CONTEXT_ID = thuong-mai**, tình huống **TM-08 · Từ đơn mua đến khóa sổ công ty thương mại**, chỉ dựa vào **phần nội dung sau YAML front matter**. Dữ liệu chính: **công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam**; hàng **HH-08**, đơn vị **chiếc**, lô **L8**. Chủ đề trực tiếp nằm tại nhánh **“Thử riêng tại kho và trên tuyến”**: *khôi phục dữ liệu trước mỗi phép thử; tách HU-82 thành 35 chiếc đạt và 5 chờ kiểm, tổng tồn vật lý giữ nguyên 40*.

**Giới hạn đầu vào:** Tình huống không chỉ định **mã HU mới**, warehouse number, storage type/bin cách ly, mã stock type cụ thể, inspection document ID, người phê duyệt, thời điểm tách hay giao diện SAP dùng để repack. Mọi mã thao tác và HU đích nếu xuất hiện bên dưới đều được ghi **“minh họa”**; không coi là dữ kiện của TM-08. Các ca thử khác trong hồ sơ **độc lập**, không được cộng số lượng giữa các nhánh.

**Lưu ý hệ thống:** SAP EWM có thể hoạt động **embedded trong S/4HANA** hoặc trong landscape phân tán; kiểm soát QM, stock type, HU, availability group, ERP mapping, posting change và ứng dụng RF/Fiori thay đổi theo release và cấu hình. Bài mô tả **điều kiện nghiệp vụ cần chứng minh**; không áp một transaction hay mã stock type bất biến cho mọi tenant.

## 2. Chốt thời điểm dữ liệu: không nhầm HU-82 có 40 với HU-82 còn 15

### 2.1. Dòng sự kiện thương mại liên quan đến kho

| Ngày trong TM-08 | Chứng từ | Tác động liên quan HH-08/L8 |
| --- | --- | --- |
| **02/06/2026** | **PO-08** | Mua **100 chiếc** HH-08 từ NCC-08, không đồng nghĩa đã nhập kho |
| **04/06/2026** | **GR-81** | Nhập **60 chiếc**, lô **L8**, **HU-81**, bin **A01** |
| **07/06/2026** | **GR-82** | Nhập thêm **40 chiếc**, **cùng lô L8**, **HU-82**, bin **A02** |
| **10–11/06/2026** | **DL-81/DL-82** | Xuất **50 chiếc từ A01**, rồi **25 chiếc từ A02** theo ca chính |
| **12/06/2026** | **RT-08** | Khách trả **5 chiếc L8** từ DL-82 vào **HU-RT08** tại **A02**; hàng trả **đủ điều kiện bán** theo giả định ca chính |

Sau khi hoàn tất **DL-81, DL-82 và RT-08** trong **ca chính**, số liệu là **HU-81 còn 10, HU-82 còn 15, HU-RT08 chứa 5**, cùng lô L8, tổng **30 chiếc**. Đây **không phải trạng thái đầu vào** của bài split **35 + 5 = 40**.

### 2.2. Chọn đúng snapshot cho ca tách HU

Ca tách là **một nhánh độc lập**. Khôi phục dữ liệu về **thời điểm sau GR-82 ngày 07/06/2026, trước khi lấy 25 chiếc từ HU-82 cho DL-82**. Để dễ kiểm thử, có thể dùng snapshot **ngay sau cả GR-81 và GR-82, trước mọi xuất kho**:

| Vị trí/kiện | Hàng | Lô | Số lượng vật lý | Trạng thái theo dữ kiện khi nhập |
| --- | --- | --- | ---: | --- |
| **A01 / HU-81** | HH-08 | L8 | **60 chiếc** | Đợt GR-81 hàng đạt |
| **A02 / HU-82** | HH-08 | L8 | **40 chiếc** | Đợt GR-82 hàng đạt trước khi lập nhánh kiểm thử |
| **Tổng warehouse K01** | HH-08 | L8 | **100 chiếc** | Chưa chạy DL-81/DL-82/RT-08 trong snapshot này |

Đối với riêng HU-82, nhóm thử nghiệm **xác định 5 chiếc cần chờ kiểm** và thực hiện split, còn 35 chiếc ở trạng thái đạt. **Việc chuyển 5 chiếc từ trạng thái đạt sang trạng thái chờ kiểm là một nghiệp vụ kiểm soát có lý do/phê duyệt**, không phát sinh tự động chỉ vì đã chia HU vật lý. Trong quá trình kiểm thử dùng bản sao/tenant kiểm thử để tránh tác động hàng thật.

**Định nghĩa phạm vi đối chiếu:**

- **Cấp HU-82 ban đầu:** 40 chiếc L8.
- **Cấp hai phần sau split:** 35 chiếc đạt + 5 chiếc chờ kiểm = **40 chiếc L8**.
- **Cấp toàn kho trong snapshot sau hai GR, chưa xuất:** HU-81 60 + hai phần HU-82 40 = **100 chiếc L8**.
- **Ca chính sau DL/RT:** 10 + 15 + 5 = **30 chiếc L8**; **không** gộp vào bài split 40.

Nếu chọn snapshot ngay trước DL-82 ngày 11/06, sau khi đã giao DL-81 50 chiếc, thì **HU-81 còn 10 và HU-82 vẫn 40**; tổng kho là **50 chiếc** tại thời điểm ấy. Có thể thực hiện split từ snapshot này, nhưng phải ghi rõ **mốc thời gian** và **không dùng tổng 100 của snapshot trước xuất để làm số dự kiến**.

## 3. Những khái niệm EWM cần phân biệt trước khi tách

| Đối tượng | Bản chất | Áp dụng với bài HU-82 | Điều không được làm |
| --- | --- | --- | --- |
| **Handling unit (HU)** | Đơn vị đóng gói/nhận diện, có thể chứa một hay nhiều stock items và HU lồng nhau nếu cấu hình cho phép | **HU-82** chứa 40 chiếc HH-08/L8 trước split | Coi một HU = một batch hoặc một stock type bất biến |
| **Product stock item/quant** | Phần hàng tồn theo product, batch, stock type, owner/entitlement và attributes có liên quan | Phần **35 đạt** và **5 chờ kiểm** cần phân biệt status/availability | Cộng lặp stock item khi xem HU header và item |
| **Batch/lot** | Định danh lô để truy nguồn, hạn, đặc tính và traceability | **L8** phải giữ trên cả hai phần | Tạo batch mới không có căn cứ chỉ để tách HU |
| **Stock type** | Phân loại tồn phù hợp EWM/ERP: unrestricted/quality inspection/blocked hoặc loại tương đương theo thiết kế | 35 thuộc phân loại **được phép pick**; 5 thuộc **chờ kiểm/không pick** | Cho 5 chờ kiểm nằm trong cùng tập available-to-pick |
| **Availability group / stock mapping** | Cơ chế quy đổi tình trạng tồn EWM sang loại tồn ở ERP theo cấu hình | Phải đối chiếu phần đạt/chờ kiểm sau posting change | Giả định mã stock EWM luôn giống mã ERP |
| **Inspection document / inspection lot** | Hồ sơ kiểm nghiệm QM, kết quả và usage decision nếu quy trình hỗ trợ | Theo dõi lý do và quyết định của **5 chiếc chờ kiểm** | Coi đổi nhãn HU là đã có quyết định chất lượng |
| **Repacking / HU content movement** | Chuyển một phần product stock hoặc đóng gói lại giữa HUs | Chuyển 5 chiếc khỏi HU-82 sang một HU đích minh họa | Dùng WT di chuyển **cả HU** để mô phỏng tách **5 chiếc** |
| **Warehouse task (WT)** | Yêu cầu/ghi nhận chuyển vị trí hoặc sản phẩm, với trạng thái open/confirmed/cancelled | Có thể dùng cho tách, chuyển HU mới tới bin cách ly | Coi WT đang mở là hàng đã chuyển vật lý |
| **Warehouse order (WO)** | Tập nhóm WTs để thực hiện | Có thể nhóm công việc nếu quá trình được cấu hình | Đếm warehouse order như một dòng nhập/xuất stock |
| **Outbound delivery / pick task** | Nhu cầu xuất, tác vụ lấy và xác nhận giao | DL-82 cần tránh dùng 5 chiếc đang chờ kiểm | Gửi một scan lặp thành **hai lần xuất vật lý** |

### 3.1. Batch khác trạng thái chất lượng

Cùng **batch L8** có thể được theo dõi trên nhiều HUs, bins và **phần tồn với trạng thái khác nhau** *nếu* mô hình kho/QM cho phép phân tách ở cấp stock item/inspection quantity. Mục tiêu bài là giữ **L8** ở cả phần **35** và **5**. Tuy nhiên, **nếu batch status ở mức toàn lô** bị khóa hoặc quy trình QM không hỗ trợ **partial release**, toàn bộ L8 có thể bị hạn chế; không được cam kết chắc chắn 35 chiếc được pick chỉ bằng thao tác repack.

Vì vậy cần tách hai câu hỏi:

1. **Truy vết vật lý:** Sau split, hai phần vẫn mang **material HH-08, batch L8**, quantity đúng và có quan hệ nguồn–đích.
2. **Quyền sử dụng:** Có **stock type/availability và QM document** chứng minh 35 chiếc có thể pick, trong khi 5 chiếc **không được pick**. Nếu cấu hình không cho phân quyền theo quantity trong cùng batch, test phải **BLOCKED** cho đến khi có quy tắc kiểm nghiệm hợp lệ, không mở toàn lô để xử lý.

### 3.2. Physical stock khác available stock

**Physical stock** gồm mọi chiếc đang nằm trong kho theo sổ vật lý EWM, kể cả hàng quality inspection hoặc blocked. **Available-to-pick** là phần đã được phép xuất theo stock type và các giới hạn khác. Sau khi chia HU-82 đúng:

~~~text
HU-82-related physical = 35 đạt + 5 chờ kiểm = 40 chiếc
Available from this HU origin = 35 chiếc (nếu 35 thực sự không bị chặn khác)
Quality inspection / not pickable = 5 chiếc
Stock discrepancy from repack itself = 40 before - 40 after = 0 chiếc
~~~

**Tách HU không phải goods receipt hoặc goods issue.** Việc lập một HU mới để chứa 5 chiếc không tạo thêm hàng tồn. **Posting change** về status có thể thay đổi số lượng của từng loại tồn trên báo cáo; nó **không làm tăng hay giảm tổng số chiếc vật lý**.

## 4. Thiết kế kết quả mong muốn cho HU-82

### 4.1. Hai phần hàng sau khi tách

Để minh họa luồng thao tác, giả định hệ thống cho phép **repack một phần** và tạo **HU mới**. Gọi HU đích tạm thời là **HU-Q05-TEST** (*mã minh họa, không có trong hồ sơ TM-08; thực tế phải dùng HU ID do hệ thống cấp*). **HU-82** tiếp tục chứa 35 chiếc; HU-Q05-TEST nhận 5 chiếc. Có thể thiết kế đổi lại cấu trúc HU nếu kho dùng quy trình khác, nhưng phải giữ phép đối chiếu.

| Thuộc tính | **HU-82 trước split** | **HU-82 sau split** | **HU-Q05-TEST sau split** |
| --- | --- | --- | --- |
| Product | HH-08 | **HH-08** | **HH-08** |
| Batch | L8 | **L8** | **L8** |
| Số lượng | **40 chiếc** | **35 chiếc** | **5 chiếc** |
| Physical quantity | 40 | 35 | 5 |
| Chất lượng trong nhánh test | Chưa tách nhóm | **35 đạt** | **5 chờ kiểm** |
| Availability sau xác nhận QM/stock type | Cần kiểm theo snapshot | **Được pick khi đủ điều kiện** | **Không được pick** |
| Bin ban đầu | **A02** | **A02** nếu không có chuyển vị trí | Ban đầu có thể A02 hoặc staging/work center, chuyển bin cách ly nếu thiết kế yêu cầu |
| Nguồn truy vết | GR-82, PO-08 | **GR-82/PO-08** | **HU-82 → HU-Q05-TEST**, tham chiếu GR-82/PO-08 |
| HU ID | HU-82 | **Giữ HU-82** | HU ID mới, duy nhất |

Nếu cấu hình chỉ cho phép chứa **hai stock item khác trạng thái trong cùng HU**, vẫn phải có **phân biệt 35/5 ở cấp stock item** và chứng minh phần chờ kiểm không được pick. Tuy nhiên, đề bài yêu cầu **tách HU**, nên phương án ưu tiên là **đóng gói riêng 5 chiếc vào HU mới** để phản ánh cả cách ly vật lý lẫn kiểm soát dữ liệu.

### 4.2. Quan hệ nguồn–đích và trạng thái

~~~mermaid
flowchart TD
    GR["GR-82: 40 chiếc HH-08, batch L8 tại A02"] --> H["HU-82: 40 chiếc trước tách"]
    H --> DEC{"Phân loại 35 đạt, 5 chờ kiểm\nCó hồ sơ và quyền QM?"}
    DEC -->|"Không"| STOP["Chặn xác nhận stock type; giữ tồn kiểm soát"]
    DEC -->|"Có"| RP["Repack/split: chuyển 5 chiếc vào HU mới"]
    RP --> PASS["HU-82: 35 chiếc HH-08/L8"]
    RP --> WAIT["HU mới: 5 chiếc HH-08/L8"]
    PASS --> AV["Stock type được phép pick, nếu batch/QM cho phép"]
    WAIT --> Q["Inspection/hold: không pick"]
    Q --> UD{"Usage decision được phê duyệt?"}
    UD -->|"Đạt"| RELEASE["Posting change sang trạng thái được phép sử dụng"]
    UD -->|"Không đạt"| REJECT["Blocked/return/scrap theo nghiệp vụ riêng"]
    AV --> REC["Reconcile vật lý 35 + 5 = 40"]
    RELEASE --> REC
    REJECT --> REC
~~~

Sơ đồ là **logic nghiệp vụ**; tùy integration, bước **posting change** có thể phải thực hiện **trước hoặc sau repack**, hoặc do inspection process khởi tạo warehouse tasks. Người thực hành phải ghi thứ tự thật từ EWM/QM. **Không tự thao tác thay đổi stock type bằng quyền quản trị** nếu inspection/usage decision chưa đạt điều kiện.

### 4.3. Điều kiện bảo toàn bất biến

Sau split, cả hai phần phải thỏa:

~~~text
Material_before = Material_after_good = Material_after_QI = HH-08
Batch_before = Batch_after_good = Batch_after_QI = L8
HU_origin_quantity_before = 40 chiếc
HU_origin_quantity_after = 35 chiếc + 5 chiếc = 40 chiếc
Stock quantity created by repacking = 0 chiếc
Stock quantity destroyed by repacking = 0 chiếc
Source document traceability = PO-08 / GR-82 / HU-82
Pending inspection quantity must not enter available-to-pick = 5 chiếc
~~~

Trong EWM, **HU có thể thay mã khi repack**, nhưng **material/batch không được tự thay**. Nếu hệ thống ghi **một HU bị giải thể và hai HU mới**, cần lưu mapping 1 nguồn → 2 đích với tổng vẫn 40. Nếu có **nested HU**, phải báo cáo theo **leaf product-stock items**, không cộng cả HU mẹ và các HU con để tránh tăng ảo.

## 5. Preflight cấu hình EWM, QM và dữ liệu chủ

### 5.1. Mô hình kho và nguồn tồn

Trước khi chạy split trong bản sao thử nghiệm:

1. Chọn đúng **warehouse K01** của **TM01**; nếu hệ thống có **EWM warehouse number** khác mã K01, ghi cả hai và mapping tương ứng, không tự cho rằng chúng giống nhau.
2. Truy **HH-08** có base UoM **chiếc**, batch managed theo cấu hình và batch **L8**; kiểm owner/party entitled to dispose, stock usage và attributes liên quan.
3. Truy **GR-82** ngày **07/06/2026**: **40 chiếc** HH-08/L8 vào **HU-82**, **A02**; không có WT/picking/repacking open trừ khi snapshot khai báo.
4. Xác minh source HU có thể **repack một phần** theo HU type/packing specification, packaging material, capacity, HU status và warehouse process type.
5. Xác nhận **5 chiếc** được đánh dấu **chờ kiểm** dựa trên yêu cầu được phê duyệt; có inspection document/inspection lot hoặc stock status tương ứng, không chỉ là ghi chú free text.
6. Kiểm stock type **hàng đạt** và **hàng chờ kiểm** map đến loại stock phù hợp ở ERP, cùng cơ chế **availability group**; test cách EWM hạn chế picking.
7. Kiểm bin đích hoặc work center cách ly được phép và khả dụng; **đề không cung cấp mã bin cách ly**, không tự tạo bin thật trong production.

### 5.2. Những khác biệt cấu hình cần xác minh

| Thiết lập | Mục đích | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| **HU management / packaging material** | Tạo HU đích hợp lệ, nhận diện barcode | HU mới không tồn tại hoặc scan sai |
| **Warehouse process type & repacking rules** | Di chuyển product quantity giữa HUs/work center | Chuyển cả 40 thay vì 5 |
| **Stock type & availability group** | Phân biệt unrestricted / QI / blocked theo thiết kế | 5 chờ kiểm vẫn lọt vào pickable stock |
| **Inspection rule / inspection document** | Quy tắc khởi tạo/duy trì kiểm tra chất lượng | Không có căn cứ QM để giữ 5 |
| **Partial stock inspection/release** | Cho phép xử lý hai phần khác status cùng batch L8 | Global batch block vô hiệu hóa ý định 35 đạt/5 chờ |
| **ERP ↔ EWM mapping** | Đồng bộ stock categories, plant/storage location và batch | EWM còn 40 nhưng ERP báo sai loại tồn |
| **Storage type, section/bin, putaway** | Phân vùng hàng đạt và hàng chờ, capacity/destination | HU chờ kiểm nằm trong pick face có thể bị lấy |
| **RF/scanner confirmation** | Quét đúng HU, WT và số lượng | Scan lặp tạo transaction trùng |
| **Authorization / separation of duties** | Phân người repack, người QC quyết định và người release stock | Một người tự phân loại rồi giải phóng 5 không có kiểm tra |
| **Stock removal strategy** | Chỉ chọn stock được phép cho outbound picking | WT vẫn lấy 5 ở HU chờ kiểm |

**Lưu ý cốt lõi:** Một **batch L8** có thể có nhiều stock items khác stock type **nếu mô hình cho phép**. Nếu hệ thống dùng trạng thái *restricted batch* áp cho toàn bộ L8, không giả lập 35 chiếc unrestricted cùng lúc với 5 chiếc restricted trên toàn lô nếu điều đó mâu thuẫn kiểm soát; phải theo đúng quy trình QM, cách phân đoạn kiểm nghiệm hoặc quyết định của quản lý chất lượng.

### 5.3. Phân quyền trước khi thao tác

| Vai trò | Quyền cần có trong lab | Không tự được phép |
| --- | --- | --- |
| **Warehouse operator** | Xem HU, tạo/confirm repack/WT trong phạm vi được giao | Tự phê duyệt chất lượng của 5 chiếc |
| **QM inspector/approver** | Xem inspection document, ghi kết quả/usage decision | Sửa lượng vật lý mà không có chứng từ |
| **EWM functional/key user** | Kiểm stock type/WT, logs, test movement | Chuyển QI thành unrestricted bằng cách vượt kiểm soát |
| **ERP inventory accountant/MM** | Đối chiếu stock categories ở ERP và EWM | Điều chỉnh G/L thủ công chỉ để số lượng kho khớp |
| **Supervisor/control owner** | Phê duyệt xử lý ngoại lệ, movement/cancellation | Đóng hồ sơ khi thiếu source-to-target trace |

Không dùng **quyền admin toàn diện** trong bài kiểm thử tiêu cực: mục đích là chứng minh người vận hành **không thể chọn 5 chiếc đang chờ kiểm** để bán nếu chưa được release.

## 6. Quy trình lab: tách HU-82 thành 35 đạt và 5 chờ kiểm

### Bước 1 — Lưu snapshot trước khi đổi tồn

Lấy **EWM stock/HU monitor**, kiểm HU-82 có đúng **40 chiếc HH-08/L8 tại A02**. Ghi stock type, owner, entitlement, source GR-82, HU packaging info, storage location mapping, open WT (nếu có), quantity UoM và timestamp. Đồng thời lưu snapshot ERP/MM stock để đối chiếu theo plant/storage location, batch, stock category. Ghi rõ **thời điểm sau GR-82 nhưng trước DL-82**.

### Bước 2 — Xác nhận cơ sở tách 5 chiếc chờ kiểm

Nhận yêu cầu kiểm tra chất lượng cho **5 chiếc trong HU-82** từ người có thẩm quyền; xác định inspection document/lot hoặc hold reason, stock type target, phép xử lý partial stock của cùng batch L8. Nếu chưa có cơ sở QM hoặc cấu hình không cho phân biệt 35 và 5, ghi **BLOCKED**; không tiếp tục xác nhận rằng 35 được phép pick.

### Bước 3 — Chọn luồng repacking/splitting phù hợp

Tại **work center/repacking** hoặc EWM app được triển khai:

1. Scan/chọn **HU nguồn HU-82**, product **HH-08**, batch **L8**.
2. Xác minh số lượng nguồn **40 chiếc** ở đúng stock item và stock type.
3. Tạo hoặc scan **HU đích mới**: ví dụ **HU-Q05-TEST** chỉ để mô phỏng; mã thật do hệ thống/packing process cấp.
4. Yêu cầu di chuyển **5 chiếc** từ source HU sang destination HU; không scan quantity 40, không đổi material/batch.
5. Kiểm dữ liệu preview: **HU-82 còn 35**, HU đích có **5**, cùng HH-08/L8.
6. Xác nhận thao tác đúng **quy trình WT/repack**; lưu transaction/document ID và user/time. Nếu có WT ở trạng thái open, chưa coi là thao tác vật lý đã hoàn tất.

### Bước 4 — Ghi stock status “chờ kiểm” cho 5 chiếc

Dùng **posting change/inspection-related stock movement** theo quy trình được cấu hình để giữ **5 chiếc** ở trạng thái **QI/pending/not-pickable**. Kiểm logic partial release hoặc stock split theo lượng:

- **35 đạt**: stock type đủ điều kiện pick khi các hạn chế batch/owner/stock removal đều cho phép.
- **5 chờ kiểm**: stock type hoặc quality control object **không cho picking**.
- Chỉ có **40 chiếc tổng vật lý**, kể cả khi báo cáo stock type thể hiện dịch chuyển 5 từ unrestricted sang QI.
- Các **bút toán/ERP posting-change references**, nếu sinh ra, phải map đúng loại tồn, không sinh goods receipt mới.

Thứ tự **repack rồi posting change** trong các bước chỉ là một **luồng kiểm thử đề xuất**. Nếu thiết kế QM bắt buộc chuyển **5 chiếc** sang QI trước rồi mới repack, phải tuân theo thứ tự đó và kiểm số ở **từng bước**, nhất là khi HU nguồn có nhiều stock items.

### Bước 5 — Cách ly HU có 5 chiếc

Nếu warehouse process yêu cầu tách vật lý, tạo **warehouse task di chuyển HU chứa 5** tới khu vực được chỉ định. **Không có mã bin cách ly trong hồ sơ**, nên dùng bin hợp lệ của test tenant và lưu bin thực tế. Trước khi WT confirmed, không coi HU đã đến bin đích. Không dùng một **HU warehouse task chuyển toàn bộ 40** để thay cho chuyển 5; repack phải được thực hiện đúng trước.

### Bước 6 — Kiểm batch traceability và stock totals

Từ **GR-82/PO-08/HU-82** phải lần ra cả phần **35** và **5**. Trên bản lưu kết quả, kiểm material HH-08, batch L8, owner, actual HU IDs, stock types, storage bins và số lượng. Nếu có batch attributes như hạn dùng hay inspection reference, kiểm chúng được giữ theo đúng quy tắc; không tự tạo batch mới L8-Q.

### Bước 7 — Chặn picking thử nghiệm đối với phần chờ kiểm

Trong bản sao không có giao hàng thật, thử yêu cầu pick **5 chiếc từ HU chờ kiểm**: kết quả expected là **không chọn được hàng/WT bị chặn** theo stock type/QM/availability. Thử pick **tối đa 35 chiếc phần đạt** từ nguồn split nếu không có reservation hay hạn chế khác. Nếu pick 36 chiếc chỉ từ **phần đạt của HU-82**, lượng thiếu ít nhất **1 chiếc** trong phạm vi này; **không tự lấy một chiếc chờ kiểm** để bù.

### Bước 8 — QM quyết định và xử lý phần 5 chiếc

Nếu 5 chiếc được **QM phê duyệt đạt**, thực hiện **usage decision và posting change** phù hợp để chuyển 5 sang stock được phép sử dụng; update quantity available **35 → 40** trong phạm vi nguồn HU-82, trong khi physical vẫn **40**. Nếu QM **không đạt**, xử lý chuyển blocked, return/scrap/rework theo quy trình riêng có chứng từ; không tự xóa 5 chiếc khỏi hệ thống chỉ vì không được pick.

### Bước 9 — Đối chiếu EWM ↔ ERP và hoàn thành

Kiểm các posting change/integration messages, WT confirmed, stock category ở EWM và ERP, batch L8 và các HU còn mở. Chỉ đóng ca khi **40 chiếc physical được giải trình**, 35 và 5 có stock type đúng theo trạng thái quyết định, không có duplicate document hoặc stock quantity chênh. Nếu interface đang chờ, ghi **PENDING_SYNC/BLOCKED** thay vì tự kết luận ERP đã khớp.

### Bước 10 — Khôi phục ca thử trước khi chạy kịch bản khác

Theo yêu cầu của **TM-08**, mỗi phép thử kho được **reset** về snapshot riêng. Không dùng HU có 35/5 sau split để đồng thời tính ca chính **DL-82 lấy 25, RT-08 trả 5** hoặc nhánh **pick 23/25** nếu chưa thiết kế một luồng mới có approval và tính lại từng mốc.

## 7. Đối chiếu định lượng trước–sau tách HU

### 7.1. Bảng kiểm cấp HU nguồn

| Chỉ tiêu HH-08/L8 | Trước tách | Sau tách, 5 chờ kiểm | Sau QM release 5, nếu được duyệt |
| --- | ---: | ---: | ---: |
| HU-82, hàng đạt (chiếc) | 40 theo snapshot ban đầu | **35** | **35** |
| HU mới, phần chờ kiểm (chiếc) | 0 | **5** | **0** |
| HU mới, phần đã đạt (chiếc) | 0 | 0 | **5** |
| **Tổng physical thuộc nguồn HU-82** | **40** | **40** | **40** |
| **Available-to-pick thuộc nguồn HU-82** | **40** nếu không có chặn khác | **35** | **40** nếu QM và stock mapping đều release |
| **Pending-QM thuộc nguồn HU-82** | 0 | **5** | **0** |
| Chênh lệch tổng physical do split | – | **0** | **0** |

Giả định **40 chiếc ban đầu đều available** chỉ là trạng thái hàng đã đạt ở đợt GR-82 theo ca chính, **trước khi nhánh thử áp điều kiện 5 chiếc chờ kiểm**. Nếu trạng thái thật trước split đã có stock QI, cần ghi đúng số actual ban đầu; không bỏ qua quá trình tạo hold. Cột cuối mô tả **quyết định QM chấp nhận 5 chiếc**, không phải quyền release tự động sau khi quét HU.

### 7.2. Bảng kiểm toàn kho tại snapshot sau hai lần nhận hàng

Giữ riêng **HU-81 60 chiếc tại A01** và **HU-82 40 chiếc tại A02**; không có outbound/return trong snapshot dùng ở bảng:

| Kiện/khoản sau split | Batch | Physical (chiếc) | Available (chiếc) | Pending QM (chiếc) |
| --- | --- | ---: | ---: | ---: |
| HU-81, A01 | L8 | **60** | **60** | 0 |
| HU-82, phần đạt, A02 | L8 | **35** | **35** | 0 |
| HU mới, phần chờ kiểm, vị trí theo quy trình test | L8 | **5** | 0 | **5** |
| **Tổng kho K01** | L8 | **100** | **95** | **5** |

~~~text
Physical L8 K01 = 60 + 35 + 5 = 100 chiếc
Available L8 K01 = 60 + 35 = 95 chiếc (giả sử không có hold/reservation khác)
Pending inspection L8 K01 = 5 chiếc
100 physical = 95 available + 5 pending
Chênh physical trước–sau split = 100 - 100 = 0 chiếc
~~~

**95 available** chỉ là **stock đủ điều kiện về trạng thái QC theo giả định snapshot**; nếu EWM có reservation, picking task, serial block, entitlement hoặc allocation constraints thì **ATP/available-for-delivery thực tế có thể nhỏ hơn**. Không gắn nhãn “95 được giao ngay” nếu chưa kiểm delivery allocation.

### 7.3. Bảng riêng của dòng giao dịch chính sau DL và RT

Để phát hiện lỗi nhầm mốc thời gian, so với **ca chính** sau **DL-81 50, DL-82 25, RT-08 trả lại 5**:

| HU trong ca chính | Batch | Số lượng cuối ca chính (chiếc) | Diễn giải |
| --- | --- | ---: | --- |
| **HU-81** | L8 | **10** | 60 nhận − 50 giao |
| **HU-82** | L8 | **15** | 40 nhận − 25 giao |
| **HU-RT08** | L8 | **5** | Khách trả lại, đủ điều kiện bán theo đề |
| **Tổng** | L8 | **30** | 100 nhận − 75 giao + 5 trả lại |

Đây **không phải kết quả của split 35/5**. Trong ca chính, **HU-RT08 là HU hàng trả từ khách**, không phải **HU mới được tách 5 chiếc để chờ QM**. Cả hai con số đều là **5 chiếc**, nhưng **khác đối tượng, nguồn và trạng thái**. Không dùng một record “5 chiếc pending” để thay HU-RT08 hoặc dùng hàng trả đủ điều kiện bán của ca chính làm bằng chứng release 5 chiếc đang chờ kiểm trong ca split.

### 7.4. Mẫu reconciliation theo chiều dữ liệu

~~~text
Snapshot / scenario ID: <bản sao sau GR-82, trước outbound>
Warehouse: K01                         Company: TM01
Product: HH-08                         Base UoM: chiếc
Batch: L8                              Origin HU: HU-82
Source GR: GR-82                       Source PO: PO-08
Source physical: 40
Good segment: 35                       Batch: L8
Inspection segment: 5                  Batch: L8
Total dest/source remaining: 35 + 5 = 40
Difference: 0
Available according to status: 35      Pending QA: 5
Destination HU ID: <mã mới trên hệ thống>
Repack document/WT/confirmation: <ID thực tế>
Inspection document / change reference: <ID thực tế>
ERP-EWM stock type sync: <result và timestamp>
Operator, QM approver, audit: <thông tin thực tế>
~~~

Chỉ so các dòng **cùng snapshot, batch, product, owner và UoM**. Khi thống kê toàn kho, **không cộng parent HU và child HU**, hoặc header stock và item stock, vì sẽ nhân số lượng.

## 8. Kiểm tra truy vết lô xuyên EWM, MM và QM

### 8.1. Chuỗi nguồn đến hai HU sau tách

~~~mermaid
flowchart LR
    PO["PO-08: mua HH-08"] --> GR["GR-82: 40 chiếc, batch L8"]
    GR --> HU["HU-82: 40 tại A02"]
    HU --> RP["Repack/split document: 5 chiếc"]
    RP --> HUG["HU-82 còn 35, batch L8"]
    RP --> HUQ["HU đích mới 5, batch L8"]
    HUQ --> QD["Inspection document / hold reason"]
    QD --> UD["QM result / usage decision"]
    HUG --> STM["EWM stock type/stock monitor"]
    HUQ --> STM
    STM --> ERP["ERP stock category & MM references theo tích hợp"]
~~~

Thông tin cần lần lại được trong mỗi bước: **material HH-08; batch L8; quantity 40→35+5; HU nguồn/đích; PO-08/GR-82; stock type; storage bin; user/time; WT/repack/posting change; QC/inspection reference**. Nếu một app không hiện toàn bộ chuỗi, ghép bằng **document references hợp lệ**; không cho phép chỉnh batch tự do để tạo vẻ trùng số.

### 8.2. Một lot L8 nhưng có hai trạng thái tồn

Một lô có thể xuất hiện ở hai dòng stock:

~~~text
HH-08 / Batch L8 / unrestricted-like / source HU-82 / 35 chiếc
HH-08 / Batch L8 / quality-inspection-like / dest HU / 5 chiếc
~~~

Tuy nhiên **mã stock type thực tế** phụ thuộc customizing EWM/ERP, và không phải tenant nào cũng cho **QI riêng một phần batch**. Nếu cả lô L8 đang **restricted trên batch master**, stock type “unrestricted” của 35 chiếc có thể **vẫn không đủ để pick**. Điều kiện cuối là *effective availability*, dựa trên cả **batch status, inspection decision, owner, allocation và warehouse rule**, không chỉ một trường hiển thị.

### 8.3. Usage decision và thay đổi trạng thái

| Kết quả QM cho 5 chiếc | Physical belonging to origin HU-82 | Available from origin | Cần chứng từ |
| --- | ---: | ---: | --- |
| **Chưa có quyết định** | **40** | **35** | Inspection/hold record, 5 không pick |
| **Đạt** và release hợp lệ | **40** | **40** nếu không chặn khác | QM usage decision + posting change/stock sync |
| **Không đạt, chuyển blocked** | **40** | **35** | Usage decision + blocked stock movement |
| **Không đạt, trả nhà cung cấp hoặc scrap** | Có thể giảm sau outbound/scrap thực sự, **không giảm từ riêng quyết định** | Theo actual | Chứng từ movement riêng, quantity và lý do hợp lệ |

Nếu kết quả QM yêu cầu **chuyển hàng chờ kiểm sang kho cách ly** mà không làm giảm physical stock, chỉ có **bin và/hoặc stock type** thay đổi. Nếu có **goods issue for scrapping** hoặc supplier return đã được post, physical stock mới giảm theo giao dịch phù hợp; không coi “reject” = “đã hủy hàng” ngay.

### 8.4. Trường hợp dữ liệu serial number

Hồ sơ TM-08 **không nói HH-08 quản lý serial**, nên không được tự gán số serial cho 40 chiếc. Trong doanh nghiệp có serial management, phải kiểm **chính xác 5 serial** được chuyển sang HU chờ kiểm và 35 serial còn ở HU đạt, không chỉ quantity. Điều đó là **điều kiện bổ sung theo cấu hình**, không thay đổi số liệu bài thực hành.

## 9. Tách HU, posting change và tác động FI/CO

### 9.1. Thao tác nào có thể làm thay đổi giá trị?

| Thao tác | Thay đổi physical quantity của toàn kho? | Thay đổi trạng thái/quyền sử dụng? | Tác động kế toán cần lưu ý |
| --- | --- | --- | --- |
| **Repack 5 chiếc giữa HUs** | **Không**, vẫn 40 cho nguồn HU-82 | Không tự động chuyển QI nếu không có rule | Thông thường không phải tăng/giảm tồn giá trị chỉ từ đóng gói lại |
| **Move HU tới bin khác trong kho** | Không | Có thể đổi khả năng pick theo storage type/process | Thường là hoạt động logistics, không tự là bán hàng |
| **Posting change từ unrestricted sang inspection** | Không | **Có**, available 35/pending 5 | Đồng bộ stock categories; FI impact phụ thuộc valuation/ERP và quy trình |
| **QM release 5 chiếc** | Không | **Có**, có thể tăng available lên 40 | Stock-category transfer, không tự là doanh thu |
| **Return-to-vendor/scrap 5 chiếc** | **Có**, nếu đã post goods issue hợp lệ | Có | Có thể tạo tài liệu MM/FI, chi phí/giảm tồn theo nghiệp vụ |
| **Picking cho outbound delivery** | Có thể chưa giảm tồn ERP/physical tại bước pick tùy luồng; stock chuyển trạng thái/địa điểm | Hàng được giữ/đã lấy cho giao | Không đồng nhất pick confirmation với PGI |
| **Post Goods Issue (PGI)** | Có, theo chứng từ xuất hợp lệ | Giảm số hàng sở hữu theo quy trình | Có thể sinh bút toán tồn kho/COGS tùy valuation |

**Điểm kiểm soát:** Repack HU-82 thành hai HUs **không tạo thêm hàng và không tự tạo doanh thu hoặc giá vốn**. Không dùng một manual FI journal để “tạo đủ 5 chiếc QI”; phải ghi đúng loại giao dịch **EWM/MM** nếu stock category cần đổi.

### 9.2. Đối chiếu EWM–ERP theo đồng nhất phạm vi

Phân tích **cùng company/plant/storage location mapping, product HH-08, batch L8, quantity UoM và thời điểm**:

1. EWM stock monitor cho thấy **40 physical** thuộc nguồn HU-82 trước/sau repack.
2. Phân loại sau hold **35 available, 5 QI** theo EWM; kiểm HU IDs, bins và stock type.
3. ERP stock category tương ứng nếu đã đồng bộ; nếu interface chưa xử lý, ghi **pending synchronization**, không tự khẳng định ERP đã nhận thay đổi.
4. Nếu EWM warehouse number quản lý nhiều storage locations/availability groups, so **đúng mapping** để không gộp tồn không liên quan.
5. So EWM posting-change/reference với ERP material document hoặc confirmation/status theo mô hình triển khai. Không suy từ một số dư ERP rằng toàn bộ stock đã có HU barcode tương ứng.

### 9.3. Thời điểm và sự kiện trong tích hợp

Ghi **business event time**, **EWM confirmation time**, **ERP reception time** và **posting date** riêng nếu hệ thống hỗ trợ. Một message gửi đến ERP trễ có thể tạo chênh tạm thời giữa EWM và ERP, nhưng **không chứng minh đã mất 5 chiếc**. Cần phân biệt **đang xử lý**, **thực sự bị ghi trùng** và **sai source document** qua message ID, status và cross-system reference.

## 10. Các nhánh kiểm thử kho liên quan nhưng phải khôi phục dữ liệu riêng

Hồ sơ TM-08 có một số tình huống **EWM/warehouse** khác cùng hàng **HH-08/L8**. Chúng giúp kiểm tra stock accuracy, nhưng **không phải phát sinh nối tiếp sau split 35/5**. Luôn dùng snapshot đầu tương ứng và lưu **scenario ID** để không biến tổng 40 thành 35, 23 hoặc 15 mà không có chứng từ.

### 10.1. Nhánh thiếu hàng khi picking: yêu cầu 25 nhưng lấy được 23

Trong **nhánh pick độc lập** (không cộng với split), nếu WT/delivery yêu cầu **25 chiếc** và picker xác nhận **23 chiếc**, thì:

~~~text
Requested for pick = 25 chiếc
Actually confirmed as picked = 23 chiếc
Remaining open / exception = 25 - 23 = 2 chiếc
~~~

Cần kiểm **WT status, partial confirmation, exception code, remaining warehouse task/delivery quantity và stock availability**. Không tự xác nhận đủ 25 hoặc tự lấy **2 chiếc đang QI** trong một scenario khác để bù. Nếu có cơ chế short pick/backorder, phải truy theo cấu hình và người phê duyệt.

### 10.2. Nhánh khách giảm yêu cầu từ 25 xuống 20 sau khi đã lấy

Trong **nhánh độc lập khác**, warehouse đã pick **25 chiếc** nhưng khách giảm nhu cầu còn **20 chiếc trước PGI**. Theo dữ kiện:

~~~text
Picked = 25 chiếc
Revised requested quantity = 20 chiếc
Return from picking/staging to A02 = 25 - 20 = 5 chiếc
Net quantity to ship (sau điều chỉnh được duyệt) = 20 chiếc
~~~

Phải thực hiện **unpick/return-to-bin hoặc reversal/warehouse task** đúng quy trình trước goods issue, xác minh **5 chiếc về A02** không còn bị giữ cho delivery. Đây **không phải 5 chiếc QI trong nhánh split**, cũng không phải **5 chiếc khách trả HU-RT08 của ca chính**. Nếu PGI đã thực hiện, dùng **return/cancellation process khác**, không coi việc trả hàng vào bin là đủ để sửa chứng từ xuất đã post.

### 10.3. Nhánh scanner gửi lặp tác vụ lấy 25 chiếc

Trong **ca chính**, khi xác nhận **DL-82** lấy **25 chiếc** từ A02, máy quét gửi lại **cùng tác vụ**. Kết quả đúng là **một lần xác nhận 25**, không thành 50:

| Lần nhận thông điệp | Warehouse task/reference | Tác động lượng được phép |
| --- | --- | ---: |
| Lần đầu | Cùng task DL-82/25 chiếc | **Xác nhận 25** nếu task hợp lệ |
| Lặp lại | **Cùng task và cùng message/confirmation key** | **0 chiếc bổ sung** |
| Tổng ảnh hưởng từ task | Một nghiệp vụ | **25 chiếc**, không phải 50 |

Khi tích hợp RF/MES/3PL, kiểm **idempotency key, device scan reference, WT completion status và duplicate detection**. Một message retry có thể được log là “already processed” hoặc bị reject; không cần giả định giao diện phản hồi cùng một chữ. Điều kiện nghiệm thu là **không có lần chuyển stock thứ hai**.

### 10.4. Nhánh RT-08 được gửi lại

Trong ca chính, **RT-08** ngày **12/06** nhận **5 chiếc L8** từ khách vào **HU-RT08** tại **A02**, hàng trả đủ điều kiện bán theo giả định. Nếu cùng yêu cầu **RT-08** được gửi lần hai, **không tạo HU, goods receipt hoặc credit memo lần hai**. Không lấy RT-08 làm hồ sơ kiểm nghiệm của 5 chiếc tách từ HU-82 vì đó là **nguồn hàng khác**.

### 10.5. Kiểm kê khi warehouse task còn mở

Một nhánh khác trong hồ sơ yêu cầu **tách kiểm kê khi tác vụ vẫn open**. Khi kiểm đếm, cần ghi **count cutoff timestamp, open WT quantity, stock đang ở source/staging/destination và confirmations**. Nếu 5 chiếc đã được repack **về mặt hệ thống** nhưng WT di chuyển bin chưa confirmed, phải xác định nơi vật lý đang nằm để không ghi **chênh ảo**. Chỉ duyệt inventory difference sau khi giải trình các task đang mở và số đã di chuyển; không tự tăng/giảm 5 chiếc để chữa một màn hình monitor chưa refresh.

### 10.6. Bảng tránh cộng lẫn các số 5

| Kịch bản | “5 chiếc” mang ý nghĩa gì? | HU/chứng từ liên quan | Được cộng vào split 35/5? |
| --- | --- | --- | --- |
| **Split độc lập** | **5 chờ kiểm** trong 40 từ HU-82 | HU-82 → HU đích mới, batch L8 | **Có**, là 5 trong tổng 40 |
| **Khách giảm pick 25 → 20** | **5 trả từ staging về A02** trước PGI | WT/delivery của nhánh riêng | **Không** |
| **Ca chính RT-08** | **5 khách trả** từ DL-82, đủ điều kiện bán | **HU-RT08**, RT-08/CM-08 | **Không** |
| **Scanner DL-82 gửi lặp** | Không phát sinh 5; task chính là **25**, retry **0** | DL-82/WT source reference | **Không** |

Đặt **scenario ID, snapshot date/time và business event ID** trên mọi bảng tính, ảnh chụp hoặc báo cáo. Bài này không yêu cầu kết hợp các nhánh để tạo một ca lớn.

## 11. Chẩn đoán sai lệch khi repack và QM không khớp

| Dấu hiệu | Nguyên nhân khả dĩ | Cách kiểm đúng |
| --- | --- | --- |
| HU-82 còn **40**, HU đích có thêm **5** | Repack chưa thực hiện giảm source hoặc có GR trùng | Kiểm source stock item, repack document, WT confirmation; không chấp nhận tổng 45 |
| HU-82 còn **35**, HU đích có **0** | 5 đang ở work center/staging, WT mở hoặc transaction chưa post | Truy location/status và stock items, không kết luận mất 5 ngay |
| HU mới có **5** nhưng batch rỗng | Repack mapping/scan không giữ batch | Dừng release, sửa theo source HU-82/GR-82; không bịa batch |
| HU mới hiển thị **batch khác L8** | Scan sai product/batch hoặc thao tác điều chỉnh sai | Đối chiếu batch attributes, movement/repair audit trail |
| 5 chờ kiểm vẫn được pick | Sai stock type/availability, batch restriction hoặc stock removal rule | Kiểm effective availability và negative pick test |
| 35 đạt cũng không pick được | L8 bị restricted toàn lô, status HU/owner bị chặn hoặc reservation | Kiểm partial QA support và global batch status, không gỡ chặn toàn lô |
| QM đã quyết định đạt nhưng 5 vẫn pending | Posting change chưa confirmed, ERP/EWM sync pending | Truy usage decision, stock type change document và queue |
| 5 blocked tự biến mất khỏi physical | Hạch toán scrap/return nhầm hoặc báo cáo chỉ lọc unrestricted | Xem all stock types và goods movements |
| ERP ghi **40 unrestricted**, EWM ghi **35 + 5 QI** | Chưa sync posting change, mapping availability group không đúng | Kiểm interface queue, plant/storage location, batch và timestamps |
| ERP ghi **45** sau split | Giao dịch repack bị tích hợp thành GR ngoài ý muốn hoặc duplicate posting | Truy material docs/ERP reference, reversal có kiểm soát |
| Warehouse task bị confirm hai lần | Retry không idempotent hoặc task ID khác nhưng cùng nghiệp vụ | So unique task/message keys và stock deltas |
| Báo cáo lô L8 hiển thị **80** vì hai HU sau split | Query join HU header–item hoặc cộng nested HUs | So product stock item grain, không cộng HU level trùng |
| Stock còn 40 nhưng physical count báo 35 | 5 tại khu cách ly/đang trong transit chưa bao gồm trong scope đếm | Ghi bins, WT open, time cutoff, physical scan đầy đủ |
| Product HH-08 đúng, batch L8 đúng nhưng owner sai | Party entitled to dispose/owner mapping thay khi repack | Kiểm authorization, organizational attributes và message fields |
| HU-RT08 bị gộp với HU QI 5 | Nhầm giao dịch trả hàng với hàng tách từ nhập mua | So source RT-08 với GR-82 và timestamp/snapshot |
| Số lượng pick trùng 25 do scanner retry | Duplicate confirmation của DL-82/WT | Kiểm idempotency, task completion và delivery/PGI |
| Có chứng từ kế toán mới sau repack thuần túy | Posting change sai loại hoặc stock valuation khác ngoài ý muốn | Truy EWM/ERP material document và FI reference theo transaction |

### 11.1. Cây kiểm tra nguyên nhân

~~~mermaid
flowchart TD
    A["Sau split: số hoặc trạng thái không khớp"] --> B{"Tổng HH-08/L8 của HU nguồn và đích = 40?"}
    B -->|"Không"| C["Tra WT/repack open, missing/duplicate movements, HU nesting"]
    B -->|"Có"| D{"Cả hai stock items còn batch L8?"}
    D -->|"Không"| E["Kiểm batch transfer, scanner, HU genealogy"]
    D -->|"Có"| F{"35 available và 5 QI đúng quyền?"}
    F -->|"Không"| G["Stock type, partial QM, global batch restriction, posting change"]
    F -->|"Có"| H{"ERP và EWM đã sync theo đúng snapshot?"}
    H -->|"Không"| I["Interface queue, mapping, posted timestamp"]
    H -->|"Có"| J["PASS: số lượng, batch, QC status và traceability"]
~~~

**Không thay đổi tài khoản FI để giải quyết lỗi 35/5 nếu phần chênh thực tế thuộc HU/WT/QM.** Cũng không dùng chức năng inventory adjustment cộng 5 hoặc trừ 5 chỉ vì monitor đang hiển thị sai phạm vi; xác định đúng transaction nguồn, giao dịch chưa xác nhận và trạng thái stock trước.

## 12. Bài thực hành độc lập

### 12.1. Đề bài — tách HU đúng trạng thái và không mất lô

Khôi phục **TM-08** về thời điểm **sau GR-82 ngày 07/06/2026, trước mọi outbound delivery**. Kho **K01** thuộc công ty **TM01**, hàng **HH-08**, UoM **chiếc**, batch **L8**. Lô L8 đã nhập:

- **GR-81:** **60 chiếc** trong **HU-81** ở **A01**.
- **GR-82:** **40 chiếc** trong **HU-82** ở **A02**.

Trong một bài kiểm tra riêng, QC xác định **5 chiếc từ HU-82 cần chờ kiểm**, 35 chiếc còn lại **đạt điều kiện chất lượng**. Hệ thống kiểm thử cho phép tách theo **stock item/quantity** và gắn status QI cho phần 5 chiếc; không có reservation, blocked stock hoặc các hạn chế khác trên phần 35 và HU-81. Sử dụng **một HU đích mới có ID được ghi tại thời điểm thực hiện**, bảo toàn batch L8 và trace GR-82/PO-08. Không tạo goods issue hay goods receipt mới từ riêng thao tác repack.

Hãy giải:

1. Số lượng **physical, available và pending-QM** của riêng nguồn HU-82 trước và sau split?
2. Số lượng **physical, available và pending-QM** của toàn kho K01 sau split, nếu HU-81 vẫn có 60 chiếc đạt?
3. Những **trường bắt buộc giữ nguyên** ở hai phần stock và những chứng từ/ID cần lưu để truy từ HU đích về nguồn?
4. Khi một picker thử lấy **36 chiếc chỉ từ phần đạt của HU-82** sau split, kết quả đúng là gì?
5. Nếu QC **chấp nhận cả 5**, total physical và available từ nguồn HU-82 thành bao nhiêu? Nếu **không đạt nhưng chưa hủy/trả**, số nào thay đổi?
6. Sau ca chính **DL-81/DL-82/RT-08** (tình huống khác), vì sao không thể lấy **35/5** làm số lượng HU-82 cuối ca?
7. Nếu RF gửi lại cùng thông điệp **xác nhận lấy 25 chiếc của DL-82**, tổng ảnh hưởng từ task này phải là bao nhiêu?

### 12.2. Đáp án tự đối chiếu

| Câu | Kết quả chuẩn |
| --- | --- |
| 1 — nguồn HU-82 trước tách | **40 physical**, **40 available** trong giả định không có hold khác, **0 pending QM** |
| 1 — nguồn HU-82 sau tách | **40 physical = 35 đạt + 5 chờ**, **35 available**, **5 pending QM** |
| 2 — kho K01 sau tách | **100 physical = 60 + 35 + 5**, **95 available = 60 + 35**, **5 pending QM** |
| 3 — không thay đổi | **HH-08, batch L8, đơn vị chiếc, nguồn GR-82/PO-08**, owner/entitlement theo quy tắc; lưu source/dest HU IDs, repack/WT, posting change/QM và timestamps |
| 4 — picker đòi 36 từ phần đạt HU-82 | Chỉ **35 eligible**, thiếu **1 chiếc** trong phạm vi HU-82; không lấy chiếc đang QI |
| 5 — QC chấp nhận đủ 5 | **40 physical**, có thể **40 available** sau usage decision + stock type change thành công |
| 5 — QC từ chối nhưng 5 vẫn trong kho | **40 physical**, **35 available**, 5 ở blocked/QI/không pick theo quyết định; chưa có GI |
| 6 — ca chính sau xuất/trả | **HU-81 10, HU-82 15, HU-RT08 5**, tổng **30 chiếc**; đây là snapshot khác |
| 7 — message DL-82 lặp | Task hợp lệ ảnh hưởng **25 chiếc một lần**, message lặp thêm **0 chiếc** |

**Giải thích chính:** Tổng hàng **không đổi chỉ vì chia kiện**. Sau khi hold 5 chiếc, chỉ phân loại **40 = 35 available + 5 pending**. Trong cấp toàn kho **100 = 95 available + 5 pending**, vì **HU-81 60** không bị ảnh hưởng. Cách giữ lô đúng là cả hai stock items/HUs đều mang **L8**, có **traceable split reference**; không được tạo lô khác cho 5 chiếc vì chưa có nghiệp vụ thay đổi batch.

### 12.3. Bài đối chứng không được cộng vào ca split

Khôi phục **ca chính** sau **DL-81 50, DL-82 25, RT-08 5**. Tính lại số lượng:

~~~text
Received GR-81 + GR-82 = 60 + 40 = 100 chiếc
Shipped DL-81 + DL-82 = 50 + 25 = 75 chiếc
Customer return RT-08 = 5 chiếc
Warehouse final physical = 100 - 75 + 5 = 30 chiếc

HU-81 = 60 - 50 = 10 chiếc
HU-82 = 40 - 25 = 15 chiếc
HU-RT08 = 5 chiếc, batch L8, đủ điều kiện bán theo ca chính
Total = 10 + 15 + 5 = 30 chiếc
~~~

**Không có HU chờ kiểm 5 từ nhánh split** trong bảng ca chính; đó là hai phép thử **reset riêng**. Nếu ERP nhận một duplicate **RT-08**, expected total **vẫn là 30**, không được thành 35.

## 13. Bộ kiểm thử UAT

Tạo **test scenario ID** và **reset đúng snapshot** trước mỗi ca. Phải ghi system/tenant/release, user/role, source HU, destination HU, material, batch, stock type, quantity, UoM, WT/repack/inspection/ERP references, thời điểm và actual result. Trong negative UAT, việc bị từ chối đúng quy tắc có thể được đánh **PASS**.

| Mã UAT | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **EWM-01** | Khôi phục sau GR-82, trước giao hàng | **HU-82 40 chiếc HH-08/L8 tại A02**, HU-81 60 tại A01; đúng snapshot |
| **EWM-02** | Tra HU-82 trước split | Ghi đúng HU ID, batch L8, owner, stock type, 40 chiếc và GR-82/PO-08 |
| **EWM-03** | Tạo yêu cầu giữ **5 chiếc chờ QM** | Có hồ sơ/lý do và phân quyền hợp lệ; không tự chấp nhận kiểm nghiệm |
| **EWM-04** | Repack 5 từ HU-82 sang HU mới | HU-82 còn **35**, HU đích **5**, tổng **40** |
| **EWM-05** | Kiểm batch sau repack | Cả hai phần có **L8**, product **HH-08**; không phát sinh batch tùy ý |
| **EWM-06** | Kiểm owner/entitlement/stock attributes sau tách | Bảo toàn attributes hoặc điều chỉnh đúng quy tắc được phê duyệt |
| **EWM-07** | Chuyển 5 chiếc sang QI/not-pickable | **35 eligible, 5 pending**, tổng physical **40** |
| **EWM-08** | Thử pick 5 từ HU chờ kiểm | Không pick trái quyền; negative test PASS khi bị chặn đúng |
| **EWM-09** | Thử pick từ phần đạt của HU-82 | Tối đa **35** eligible nếu không có restriction khác |
| **EWM-10** | Thử pick **36** chỉ từ phần đạt HU-82 | Thiếu ít nhất **1**; không dùng 5 QI bù |
| **EWM-11** | Stock type QI trên 5 nhưng batch L8 global restricted | Không kết luận 35 eligible nếu global batch restriction chặn; phản ánh effective availability |
| **EWM-12** | Hệ thống không hỗ trợ partial QI/partial release cùng batch | Ca BLOCKED hoặc theo process QC hợp lệ, không bypass global lock |
| **EWM-13** | Chuyển HU chứa 5 tới bin cách ly theo WT | Đúng HU, đúng 5, đúng bin thực; chỉ xác nhận đã chuyển sau WT confirmed |
| **EWM-14** | WT chuyển HU còn OPEN | Không coi vị trí/quantity đã chuyển xong; theo dõi pending |
| **EWM-15** | QM phê duyệt 5 chiếc và posting change hợp lệ | Physical **40**, available từ nguồn **40**, QI **0** nếu không chặn khác |
| **EWM-16** | QM kết luận 5 không đạt nhưng chưa GI/scrap | Physical **40**, available **35**, 5 vẫn tồn ở trạng thái không pick |
| **EWM-17** | Scrap hoặc return-to-vendor được duyệt riêng | Physical giảm chỉ sau movement hợp lệ; batch/source reference và FI/MM impacts được truy |
| **EWM-18** | Repack trong snapshot sau hai GR | Tổng K01 **100 physical**, **95 eligible**, **5 pending** theo giả định |
| **EWM-19** | Sau repack, query đếm HU mẹ và HU con | Báo cáo không nhân đôi product quantity; leaf stock items tổng **40** |
| **EWM-20** | Repack sai product hoặc batch ở HU đích | Phát hiện sai HH-08/L8; chặn release/correct theo chứng từ |
| **EWM-21** | Nhập quantity split là 50 khi source có 40 | Hệ thống từ chối, không tạo stock âm hoặc stock ảo |
| **EWM-22** | Thao tác repack bị gửi lặp cùng reference | Không chuyển thêm 5 lần thứ hai; tổng vẫn **40** |
| **EWM-23** | EWM đã posting change, ERP interface đang chờ | Báo **pending sync**, kiểm queue/IDs; không tự kết luận ERP stock type đã cập nhật |
| **EWM-24** | EWM/ERP đã đồng bộ loại stock | Batch L8 và physical totals khớp theo mapping, 35/5 đúng category |
| **EWM-25** | Scanner gửi lặp pick task **25 của DL-82** trong **ca chính độc lập** | Ghi nhận 25 một lần, retry **0**, không trừ thêm 25 |
| **EWM-26** | Yêu cầu pick 25, thực tế chỉ lấy được **23** trong nhánh độc lập | **2 chiếc open/exception**, không tự xác nhận 25 |
| **EWM-27** | Đã pick 25, khách giảm còn 20 **trước PGI** trong nhánh độc lập | Hoàn **5 chiếc về A02** hợp lệ; giao 20, không tạo customer return |
| **EWM-28** | RT-08 5 chiếc được gửi lại trong **ca chính** | Không tạo **HU-RT08/GR/CM** thứ hai; tồn ca chính vẫn **30** |
| **EWM-29** | Kiểm kê khi WT split/transfer đang OPEN | Ghi cutoff và vị trí hàng đang chuyển, không duyệt chênh ảo |
| **EWM-30** | So snapshot chính sau DL-81/DL-82/RT-08 | HU-81 **10**, HU-82 **15**, HU-RT08 **5**, tổng **30**, tách biệt split 40 |
| **EWM-31** | Một user kho cố tự release QI không có quyền QM | Bị từ chối theo authorization/approval; giữ 5 không pick |
| **EWM-32** | Rà soát chứng từ FI sau repack/stock type change | Không tạo GI/doanh thu/COGS do chỉ repack; FI nếu có posting đặc thù phải được giải thích bằng chứng từ |

**Tiêu chí nghiệm thu:** Số lượng vật lý sau split **35 + 5 = 40**, cả hai stock items cùng **HH-08/L8**, phần 5 có QM/stock status thật sự không cho pick, genealogy HU-82 → HU đích được truy vết, WT/repack/posting change xác nhận đúng một lần, EWM–ERP reconciliation cùng mốc/scope, và các tình huống pick/return/scan khác **không bị cộng chung**.

## 14. Mẫu biên bản nghiệm thu và bàn giao

~~~text
LESSON: ewm-warehouse-management-007
PRACTICE_CONTEXT: thuong-mai / TM-08
SCENARIO_ID: SPLIT-HU82-QI5 (mã kiểm thử minh họa)
SNAPSHOT: After GR-82 07/06/2026, before DL-82 picking
COMPANY / WAREHOUSE: TM01 / K01
PRODUCT / BATCH / UOM: HH-08 / L8 / chiếc
SOURCE: PO-08 / GR-82 / HU-82 / A02
SOURCE_QTY: 40
DEST_GOOD: HU-82 / 35 chiếc / batch L8 / <actual stock type>
DEST_PENDING: <HU ID thực tế> / 5 chiếc / batch L8 / <QI status>
WAREHOUSE_PHYSICAL_RECON: 40 - (35 + 5) = 0
WAREHOUSE_K01_AFTER_SPLIT: 60 + 35 + 5 = 100 physical (nếu snapshot sau 2 GR)
AVAILABLE: 95 toàn kho; 35 thuộc nguồn HU-82 (nếu không có hạn chế khác)
QI / HOLD: 5
REPACK / WT ID: <giá trị hệ thống>
QM INSPECTION / USAGE DECISION ID: <giá trị hệ thống>
POSTING CHANGE / ERP REFERENCE: <giá trị hệ thống>
SOURCE/DEST BIN: A02 / <actual authorized bin>
EWM-ERP SYNC STATUS: <posted / pending / failed>
AUDIT: <operator, quality approver, timestamp, reason>
NEGATIVE PICK OF QI 5: <blocked outcome/evidence>
RESULT: PASS / FAIL / BLOCKED
ROOT CAUSE / CORRECTION / RETEST: <nếu có>
~~~

**Bằng chứng tối thiểu gồm:** ảnh/số liệu HU và product-stock **trước–sau**, reference **repack/WT**, trạng thái **inspection/stock type**, danh sách **material+batch+quantity+bin/owner**, kết quả **negative pick**, trạng thái đồng bộ ERP và **user/time**. Bảng tổng mà không có ID truy vết tới **HU-82/GR-82** là chưa đủ để nghiệm thu tính bảo toàn lô.

## 15. Checklist đóng bài thực hành

- [ ] Đã dùng **PRACTICE_CONTEXT_ID = thuong-mai**, nhánh **TM-08 thử riêng tại kho**, không tự áp vào toàn bộ dòng giao dịch chính.
- [ ] Snapshot sau **GR-82 ngày 07/06/2026** có **HU-82 40 chiếc HH-08/L8 tại A02**, source **PO-08/GR-82**.
- [ ] Đã đối chiếu **HU-81 60 chiếc tại A01** nếu sử dụng snapshot sau hai GR và trước mọi xuất kho.
- [ ] Có yêu cầu/phê duyệt kiểm nghiệm hợp lệ cho **5 chiếc**; không tự đổi sang QI bằng ghi chú hoặc dán nhãn.
- [ ] Repack **5 chiếc** sang HU đích có ID duy nhất; HU-82 còn **35** và cả hai phần cùng **batch L8**.
- [ ] Product, UoM, owner/entitlement, source/target HU reference và stock attributes được bảo toàn.
- [ ] **35 đạt + 5 chờ = 40 physical**; nếu so toàn K01 ngay sau hai GR thì **60+35+5=100 physical**.
- [ ] Đã phân biệt **physical**, **QM pending** và **available-to-pick**; phần 5 không được lấy để xuất trước quyết định QM.
- [ ] Đã kiểm trường hợp **global batch restriction** và khả năng **partial QI/partial release** của cấu hình thật.
- [ ] Có chứng từ **repack/WT/stock type change/QM** và xác nhận trạng thái **OPEN vs CONFIRMED**.
- [ ] Nếu có move sang bin cách ly, sử dụng **bin đã được phê duyệt**; không tự tạo mã bin như dữ kiện đề.
- [ ] EWM–ERP cùng product/batch/scope/time, mapping stock types hợp lệ và không còn interface lỗi chưa xử lý.
- [ ] Retry scanner/repack không tạo chuyển stock lần hai; giữ original reference và log.
- [ ] Không nhầm **HU đích QI 5** với **HU-RT08 hàng khách trả 5** của ca chính.
- [ ] Các nhánh **pick 23/25**, **giảm 25→20**, **duplicate DL-82/RT-08** và **kiểm kê WT mở** được reset và kiểm riêng.
- [ ] Không lập FI bút toán giả hoặc điều chỉnh hàng tồn tùy tiện để làm báo cáo split cân.
- [ ] Có hồ sơ trước–sau, audit, kết quả UAT, người duyệt và kế hoạch xử lý nếu ca **FAIL/BLOCKED**.

**Nguyên tắc cốt lõi:** **Tách handling unit không được làm tăng/giảm số hàng vật lý và không được cắt đứt dấu vết lô.** Với **HU-82 của TM-08**, tại snapshot có **40 chiếc HH-08 batch L8**, cần tạo được hai phần **35 đạt + 5 chờ kiểm** với **tổng 40**, cả hai vẫn truy về **L8/GR-82/PO-08**. **Trạng thái kiểm nghiệm** quyết định 5 chiếc có thể pick hay chưa; repack một mình không phải QM release. Mọi số sau tách phải được kiểm cùng **HU, stock type, bin, WT, QM và ERP**, và tuyệt đối không trộn với tình huống ca chính **HU-82 còn 15, HU-RT08 trả 5** sau giao hàng.




