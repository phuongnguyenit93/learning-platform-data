# Phân biệt dữ liệu tồn theo storage location với tồn theo vị trí kho

## 1. Mục tiêu và bối cảnh SAP Functional

Trong SAP, số lượng tồn có thể được hiển thị ở hai cấp khác nhau:

- **Storage location (SLoc, địa điểm lưu kho)** là một đơn vị tổ chức nằm trong **plant**. **SAP Inventory Management (MM-IM)** quản lý lượng tồn ở cấp vật tư – plant – storage location, kèm các chiều như batch, loại tồn và special stock khi phù hợp.
- **Storage bin (ô/vị trí kho)** là địa chỉ tác nghiệp bên trong một **warehouse** được quản lý bởi **SAP LE-WM** hoặc **SAP Extended Warehouse Management (EWM)**. Hệ thống kho có thêm thông tin storage type, vị trí, quant, handling unit và tác vụ di chuyển.

Hai khái niệm trả lời hai câu hỏi riêng: **MM-IM xác nhận bao nhiêu hàng thuộc SLoc nào**, còn **WM/EWM xác định hàng đang nằm ở vị trí nào trong kho và cần thao tác ra sao**. Một SLoc có thể gồm nhiều bin; một plant cũng có thể có những SLoc hoàn toàn không quản lý tới cấp bin.

Bài học thuộc chương **Đối chiếu tồn kho** của **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trọng tâm ở đây là đối chiếu **MM-IM ↔ LE-WM/EWM** theo cùng phạm vi, loại tồn, đơn vị và thời điểm, rồi truy nguyên chênh lệch bằng chứng từ.

Sau bài học, người học có thể:

1. Phân biệt cấp dữ liệu plant/SLoc với warehouse/storage type/storage bin.
2. Chọn đúng bộ lọc và khóa dữ liệu để cộng tồn theo vị trí lên cấp SLoc.
3. Phân biệt **stock quantity**, **stock category**, **available stock**, **stock đang ở vị trí trung gian** và lượng của **warehouse task chưa hoàn thành**.
4. Đối chiếu lệch do sai phạm vi, sai đơn vị, chưa đồng bộ chứng từ, đổi trạng thái, kiểm kê hoặc chuyển hàng.
5. Biết khi nào thao tác kho chỉ đổi vị trí và khi nào giao dịch còn có thể phát sinh chứng từ MM/FI/CO.

## 2. Cấu trúc dữ liệu của hai cấp tồn kho

### 2.1. Cấp storage location trong MM-IM

Một cấu trúc minh họa:

~~~text
Company code 1000
└── Plant 1000
    ├── Storage location 0001: kho nguyên vật liệu
    ├── Storage location 0002: khu phụ trợ
    └── Storage location FG01: kho thành phẩm
~~~

**Storage location không phải một tọa độ giá/kệ vật lý.** Nó là phân đoạn tổ chức của tồn kho trong plant. Một báo cáo IM thường trình bày các chiều:

| Chiều | Ví dụ | Vai trò trong đối chiếu |
|---|---|---|
| Material | MAT-100 | Xác định đúng mã sản phẩm/vật tư và đơn vị cơ sở |
| Plant | 1000 | Phân biệt các nhà máy, phạm vi tồn kho và định giá |
| Storage location | 0001 | Phân biệt phân đoạn tồn được quản lý trong plant |
| Batch | LOT-01 nếu quản lý theo lô | Tránh cộng gộp nhầm những lô khác hạn dùng/xuất xứ |
| Stock type/category | Unrestricted-use, quality inspection, blocked | Không lấy hàng đang kiểm tra hoặc bị khóa làm lượng tự do sử dụng |
| Special stock | Hàng ký gửi, hàng cho đơn bán/dự án… | Xác định đúng sở hữu/đối tượng và báo cáo tương ứng |
| Quantity / UoM | 120 EA | Quy đổi về cùng đơn vị cơ sở trước khi so |
| Posting date/cut-off | Thời điểm kết sổ kiểm tra | Xác định cùng mốc của hai nguồn số liệu |

Các bảng/nguồn như **MARD** có thể chứa thông tin tồn theo material–plant–SLoc, nhưng **không đại diện đầy đủ cho mọi loại batch/special stock hoặc toàn bộ dữ liệu quá khứ**. Khi điều tra số lượng, ưu tiên báo cáo ứng dụng, tài liệu nghiệp vụ và chứng từ vật tư, đồng thời hiểu nguồn của từng cột.

### 2.2. Cấp storage bin trong LE-WM/EWM

Một warehouse được chia thành các **storage type** (khu kệ, khu nhận hàng, khu xuất hàng, khu đặc biệt), có thể có storage section/activity area tùy hệ thống, rồi đến các **storage bin** (địa chỉ ô). Lượng tồn có thể được quản lý theo **quant** hoặc **handling unit (HU)** và các thuộc tính khác như material, batch, stock category, owner.

~~~text
Plant 1000
├── SLoc 0001 (được quản lý bằng kho W001 trong ví dụ)
│   └── Warehouse W001
│       ├── Storage type 001: kệ chứa
│       │   ├── Bin A-01-01
│       │   └── Bin A-01-02
│       ├── Storage type 902: khu nhận hàng trung gian
│       │   └── Bin GR-IN
│       └── Các type/bin khác: kiểm tra, cách ly, xuất hàng…
└── SLoc 0002 (chỉ quản lý bằng MM-IM)
    └── Không có dữ liệu bin tương ứng trong kho W001
~~~

**W001, 001, 902, GR-IN là mã giả định.** Trong hệ thống thật, mã storage type và cách gán warehouse/SLoc tùy cấu hình. Một warehouse có thể phục vụ nhiều SLoc; không thể suy từ tên warehouse ra một SLoc duy nhất. Ngược lại, không thể giả định mọi SLoc đều có tồn trong WM/EWM.

Trong **LE-WM**, hệ thống thường sử dụng quants, transfer order (TO), transfer requirement và các **interim storage type** để phản ánh quá trình nhận/xuất hàng, putaway hoặc picking. Trong **EWM**, các đối tượng đặc trưng gồm warehouse task (WT), warehouse order (WO), handling unit, stock type, warehouse request và các cơ chế tích hợp với ERP/S/4HANA. Tên trường, quy tắc đồng bộ và đối tượng chứng từ **không đồng nhất giữa LE-WM và EWM**.

### 2.3. Bảng so sánh

| Tiêu chí | MM-IM theo storage location | LE-WM/EWM theo storage bin |
|---|---|---|
| Câu hỏi | Có bao nhiêu vật tư tại SLoc thuộc plant? | Vật tư/HU đang ở bin nào trong kho? |
| Cấp tổ chức | Plant + SLoc | Warehouse + storage type + bin |
| Hạt dữ liệu mở rộng | Material, batch, stock type, special stock | Material/product, quant/HU, batch, stock type, owner, vị trí |
| Nghiệp vụ thường gặp | Nhập/xuất/chuyển hàng, đổi trạng thái, kiểm kê IM | Putaway, picking, di chuyển nội bộ, kiểm kê bin |
| Mối liên hệ đến kế toán | Một số goods movement tạo giá trị và bút toán FI/CO | Chuyển bin thuần túy thường chỉ đổi địa chỉ, không tự sinh FI |
| Ví dụ công cụ xem | MMBE, MB52, MB51, MB5B tùy hệ thống | LE-WM: LS24/LX02; EWM: /SCWM/MON |
| Giới hạn | Không xác định chính xác ô kệ | Không mặc nhiên bao phủ mọi SLoc và mọi loại tồn của plant |

**Phân biệt thêm:** lượng tồn sổ sách, lượng thực kiểm đếm, lượng unrestricted, lượng có thể hứa giao (ATP) và lượng sẵn sàng pick **không luôn bằng nhau**. Hàng có thể đã được ghi tồn trong IM nhưng còn ở khu nhận hàng, chưa được chuyển đến vị trí picking; hoặc đang bị ràng buộc bởi đơn hàng hay quy tắc vận hành.

## 3. Nguyên tắc đối chiếu: cùng khóa, cùng mốc, cùng loại tồn

Không nên so một số tổng theo plant với một danh sách bin chỉ thuộc một warehouse. Phải kiểm tra **mapping plant–SLoc–warehouse** trước, rồi xác định chiều tồn ở hai phía tương ứng.

Khóa đối soát tham khảo:

~~~text
Material
+ Plant
+ Storage Location
+ Batch nếu có
+ Stock Type/Category đã đối chiếu mapping
+ Special Stock / Owner / Entitled-to-Dispose nếu có
+ Base Unit of Measure
+ Cut-off (mốc dữ liệu)
~~~

Ở phía warehouse có thêm các chiều **warehouse number, storage type, bin, quant/HU**. Khi cần so tổng theo SLoc, phải **cộng các dòng warehouse về đúng khóa IM**; vẫn giữ dữ liệu bin để truy ngược khi xuất hiện lệch. EWM có thể dùng **stock type** và **availability group** ánh xạ sang nhóm tồn ERP; phải kiểm mapping đã cấu hình, không gán hai mã giống tên là cùng một trạng thái.

Với phạm vi warehouse quản lý đã xác nhận, không có giao dịch chưa hoàn thành gây khác mốc:

\[
Q_{\mathrm{IM,\ SLoc,\ loại\ tồn}}
\overset{?}{=}
\sum_{\mathrm{bin/quant\ thuộc\ đúng\ phạm\ vi}}Q_{\mathrm{WM/EWM,\ cùng\ loại\ tồn}}
\]

Nếu hai bên khác nhau, trước tiên xác định **chênh lệch đã chuẩn hóa**, rồi tìm nguyên nhân:

\[
\Delta Q = Q_{\mathrm{IM}}-Q_{\mathrm{WM/EWM}}
\]

Đây là phương trình **kiểm tra** trong điều kiện cùng phạm vi, chứ không có nghĩa mọi báo cáo IM và EWM lúc bất kỳ phải tự động bằng nhau. Một số giao dịch có thời điểm posting phía MM và cập nhật phía kho khác nhau, hoặc đang chờ tác vụ/đồng bộ. Không được “sửa chênh lệch” trước khi hiểu luồng đó.

## 4. Ví dụ xuyên suốt: đối chiếu SLoc với các vị trí bin

### 4.1. Bộ dữ liệu minh họa

Giả sử tại **16:00 ngày 15/06/2026** có vật tư **MAT-100**, plant **1000**, đơn vị cơ sở **EA**, không có batch hoặc special stock trong ví dụ. SLoc **0001** được quản lý bằng **LE-WM** tại kho **W001**; SLoc **0002** chỉ quản lý bằng MM-IM.

**Ảnh chụp tồn theo MM-IM:**

| Plant | SLoc | Unrestricted-use | Quality inspection | Blocked | Tổng |
|---|---|---:|---:|---:|---:|
| 1000 | 0001 | 120 EA | 30 EA | 10 EA | **160 EA** |
| 1000 | 0002 | 40 EA | 0 EA | 0 EA | **40 EA** |
| **Tổng plant** | | **160 EA** | **30 EA** | **10 EA** | **200 EA** |

**Ảnh chụp LE-WM trong W001, chỉ cho SLoc 0001:**

| Storage type | Storage bin | Loại tồn đã mapping | Lượng |
|---|---|---|---:|
| 001 – kệ | A-01-01 | Unrestricted-use | 70 EA |
| 001 – kệ | A-01-02 | Unrestricted-use | 35 EA |
| 902 – khu nhận hàng trung gian | GR-IN | Unrestricted-use | 15 EA |
| 005 – khu chất lượng | Q-01 | Quality inspection | 30 EA |
| 007 – khu cách ly | BL-01 | Blocked | 10 EA |
| **Tổng W001 trong phạm vi SLoc 0001** | | | **160 EA** |

Mã storage type 005, 007, 902 và cách gắn loại tồn chỉ dùng minh họa; trong thực tế một stock category không nhất thiết tương ứng một storage type, và một storage type có thể chứa nhiều loại stock. Báo cáo phải phân loại bằng **thuộc tính lượng tồn**, không chỉ bằng mã khu.

### 4.2. Đối chiếu đúng

~~~text
SLoc 0001, unrestricted-use: 70 + 35 + 15 = 120 EA
SLoc 0001, quality:                       30 EA
SLoc 0001, blocked:                       10 EA
Tổng SLoc 0001:                           160 EA

SLoc 0002, chỉ MM-IM:                      40 EA
Tổng toàn plant:                          200 EA
~~~

Các điểm cần nhận xét:

1. **160 EA trong warehouse W001 khớp 160 EA của SLoc 0001**. So 160 EA của warehouse với 200 EA toàn plant sẽ tạo chênh lệch giả 40 EA do thiếu SLoc 0002 trong phạm vi WM.
2. Nếu chỉ lấy hai bin trên kệ A-01-01 và A-01-02, thấy **105 EA unrestricted**; IM báo **120 EA unrestricted**. Chênh lệch **15 EA nằm ở khu nhận hàng trung gian GR-IN**, đã được bao gồm trong lượng tồn theo ví dụ.
3. **Unrestricted 120 EA không có nghĩa 120 EA đều đã nằm tại bin picking**, và cũng chưa đủ để xác định ATP hoặc lượng sẵn sàng xuất.
4. Nếu số tổng 160 EA khớp nhưng 20 EA bị gán sai từ **quality** sang **unrestricted** ở WM, tổng vẫn khớp nhưng từng loại tồn lệch **20 EA**. Đây là sai lệch nguy hiểm vì có thể cho phép cấp nhầm hàng chưa được giải phóng kiểm tra.

### 4.3. Vì sao đếm số dòng/HU không đại diện lượng hàng?

Một bin có thể có nhiều quant hoặc HU. Ví dụ bin A-01-01 có hai HU, một HU chứa 40 EA, HU còn lại 30 EA: **70 EA**, không phải 2 EA. Ngược lại, một HU có thể chứa nhiều batch hoặc thành phần tồn tùy phương án quản lý. Khi đối soát cần lấy **quantity + base UoM + các chiều quản lý**, không dùng số bản ghi hoặc số HU thay lượng.

## 5. Bốn tình huống biến động cần phân biệt

### 5.1. Chuyển nội bộ giữa hai bin

Nhân viên kho xác nhận chuyển **5 EA** từ A-01-01 sang A-01-02, cùng SLoc 0001, cùng stock type và ownership:

| Bin | Trước | Sau khi xác nhận |
|---|---:|---:|
| A-01-01 | 70 EA | 65 EA |
| A-01-02 | 35 EA | 40 EA |
| **Tổng hai bin** | **105 EA** | **105 EA** |

Lượng unrestricted của SLoc 0001 vẫn **120 EA** và tổng của plant không đổi. Với di chuyển bin thuần túy, thường **không có bút toán FI chỉ vì đổi địa chỉ bin**.

Nếu **transfer order (LE-WM)** hoặc **warehouse task (EWM)** còn mở, phải xác minh trạng thái thực tế, vị trí trung gian và lượng đã xác nhận. Không cộng cả lượng thực có ở bin nguồn với lượng dự kiến đến bin đích thành hai lượng tồn: **open task là công việc đang xử lý, không phải stock mới**.

### 5.2. Chuyển hàng giữa hai SLoc cùng plant

Giả sử chuyển **20 EA unrestricted** từ SLoc 0001 sang SLoc 0002 và toàn bộ nghiệp vụ MM/warehouse liên quan đã hoàn tất:

| SLoc | Unrestricted trước | Biến động | Unrestricted sau |
|---|---:|---:|---:|
| 0001 | 120 EA | −20 EA | **100 EA** |
| 0002 | 40 EA | +20 EA | **60 EA** |
| **Tổng plant** | **160 EA** | **0 EA** | **160 EA** |

Quality 30 EA và blocked 10 EA giữ nguyên; **tổng mọi loại tồn của plant vẫn là 200 EA**. Trong nhiều quy trình MM, chuyển SLoc cùng plant được thực hiện bằng movement type **311**, nhưng phải xác minh movement và quy tắc được cấu hình cho ca cụ thể. Nếu không đổi valuation/ownership trong cùng valuation area, giao dịch có thể chỉ điều chuyển phân đoạn lượng mà không làm đổi tổng giá trị; không suy diễn chắc chắn việc có hay không có FI chỉ từ mã movement.

Trong ví dụ, SLoc 0002 không thuộc W001, nên 20 EA sau chuyển kho **không còn phải xuất hiện trong tổng W001 của SLoc 0001**. Cần kiểm cả chứng từ IM lẫn thao tác kho để chắc chắn đã hoàn tất.

### 5.3. Chuyển loại tồn

Giả sử nghiệp vụ kiểm tra chất lượng phê duyệt giải phóng **10 EA quality** sang **unrestricted** tại SLoc 0001. Nếu posting và xử lý kho đã hoàn tất:

~~~text
Unrestricted SLoc 0001: 120 + 10 = 130 EA
Quality SLoc 0001:       30 − 10 =  20 EA
Blocked SLoc 0001:                 10 EA
Tổng SLoc 0001:                  160 EA
~~~

Tổng không đổi nhưng **khả năng sử dụng hàng đã thay đổi**. Với EWM phải kiểm cách stock type và availability group được ánh xạ giữa EWM và ERP. Không chọn giải pháp đổi bin vật lý để thay thế cho posting nghiệp vụ đổi loại tồn.

### 5.4. Kiểm kê thấy thiếu tại một bin

Quay lại số ban đầu ở mục 4: kiểm đếm A-01-01 chỉ còn **67 EA** so với số hệ thống **70 EA**. Các bin khác vẫn đúng.

- **Tổng số liệu hệ thống** trước xử lý vẫn là **160 EA** tại SLoc 0001.
- **Tổng lượng theo kết quả đếm** sẽ là **157 EA** nếu tất cả bin khác giữ nguyên.
- **Sai lệch kiểm kê** là thiếu **3 EA unrestricted**, nhưng không nên tự post giảm tồn ngay lúc vừa ghi kết quả đếm.

Trước khi điều chỉnh, cần kiểm cut-off, lịch sử movement, các TO/WT chưa hoàn tất, khả năng đếm lại, quy tắc phê duyệt và quy trình post difference của WM/EWM/IM. Khi chênh lệch được xác nhận và đã hạch toán hoàn chỉnh, phải kiểm lại hai hệ thống cùng mốc sau posting. Tác động giá trị trên FI phụ thuộc định giá và quy tắc posting; tờ kiểm kê chưa phê duyệt **không phải bút toán FI**.

## 6. Phân loại nguyên nhân gây chênh lệch

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần kiểm |
|---|---|---|
| IM 160, báo cáo kệ 145 | Thiếu 15 EA trong bin trung gian/staging | Warehouse stock overview có đầy đủ storage type |
| IM plant 200, W001 160 | 40 EA nằm ở SLoc không được W001 quản lý | Mapping plant/SLoc/warehouse, bộ lọc SLoc |
| Tổng bằng nhưng quality khác | Mapping stock type sai hoặc posting change chưa hoàn tất | Stock category của quant/HU, mapping EWM, chứng từ QM |
| WM có nhiều hơn vì cả nguồn và đích | Đếm trùng lượng open TO/WT | Stock thực, trạng thái tác vụ, lượng đã xác nhận |
| ERP đã ghi nhận receipt, EWM chưa tương ứng | Khác thời điểm cập nhật hoặc luồng tích hợp đang chờ | Material document, inbound delivery, warehouse receipt, queue/log |
| Chênh lệch chỉ ở một batch | Sai batch hoặc phân bổ nhầm khi nhận/di chuyển | Batch data, material document, quant/HU, batch determination |
| Chênh lệch ở consignment/project stock | Khác ownership/special stock | Special stock indicator, stock owner, entitled-to-dispose |
| Khác nhau đúng một hệ số 10, 12, 1000 | Quy đổi EA/case/pallet/kg sai | Base UoM, alternative UoM, conversion, rounding |
| Sai tại ranh giới ngày/tháng | IM dùng posting date, warehouse dùng thời gian xác nhận khác | As-of time, posting date, document date, timezone |
| Có kết quả kiểm kê nhưng IM không đổi | Chưa post difference, chưa phê duyệt hoặc chưa đồng bộ | Phiếu kiểm kê, trạng thái posting và chứng từ liên hệ |

### 6.1. Khác mốc là một nguyên nhân hợp lệ để cần giải thích

Ví dụ **độc lập với dữ liệu ở mục 4**: lúc 16:00 IM có 162 EA, một bản trích xuất kho lúc 15:58 có 150 EA. Một nghiệp vụ nhận hàng 12 EA hoàn tất ở ERP lúc 15:59 nhưng các bước kho tương ứng chưa hoàn thành. Chênh lệch 12 EA **có thể** là do cut-off hoặc trạng thái tích hợp. Chỉ chốt nguyên nhân sau khi xác minh chứng từ gốc và không có movement khác trong khoảng thời gian liên quan.

Trong EWM tích hợp, luồng giữa ERP/S/4HANA và EWM có thể có phần xử lý không đồng bộ, tùy kiến trúc. Khi phát hiện queue hoặc posting lỗi, cần đối chiếu transaction ID và chứng từ gốc trước khi xử lý lại; **không post chứng từ bù chỉ để làm hai báo cáo khớp**.

## 7. Những nguồn dữ liệu SAP cần xem

### 7.1. Phía MM-IM

| Giao dịch/công cụ tham khảo | Nội dung dùng để kiểm chứng |
|---|---|
| **MMBE** | Tổng quan tồn của vật tư theo plant/SLoc và nhóm trạng thái |
| **MB52** | Danh sách tồn tại thời điểm hiện tại theo material, plant/SLoc và điều kiện lọc |
| **MB51** | Truy xuất material document theo vật tư, movement type, thời gian và các điều kiện |
| **MB5B** | Tham khảo tồn tại ngày/khoảng kỳ theo posting date ở hệ thống có hỗ trợ |
| **MIGO** hoặc ứng dụng Fiori phù hợp | Đọc và đối chiếu chứng từ nhập/xuất/chuyển kho |
| **Material master, dữ liệu batch/special stock** | Xác nhận UoM, batch management, ownership, trạng thái tồn |

Các ứng dụng Fiori và tên báo cáo có thể thay đổi theo phiên bản SAP ECC/SAP S/4HANA; dữ liệu MM-IM quá khứ cần được tái dựng bằng nghiệp vụ/chứng từ phù hợp, không lấy số hiện tại làm ảnh chụp của ngày trước.

### 7.2. Phía LE-WM

| Công cụ tham khảo | Điều cần xem |
|---|---|
| **LS24** | Stock/quants theo vật tư, warehouse và các vị trí liên quan |
| **LX02** | Tổng quan stock trong warehouse, storage type, bin |
| Chứng từ **transfer order** và trạng thái xác nhận | Di chuyển nào đã hoàn thành, đang mở hoặc có sai lệch |
| Interim storage type và vùng nhận/xuất | Lượng đã có trong warehouse nhưng chưa ở bin kệ cuối |

### 7.3. Phía EWM

**/SCWM/MON (Warehouse Management Monitor)** là điểm tra cứu phổ biến cho lượng tồn, HU, storage bin, warehouse tasks, inbound/outbound và ngoại lệ. Trong quy trình cụ thể có thể cần xem chứng từ goods movement, warehouse request, posting change và queue/log tích hợp. Không giả định báo cáo EWM và báo cáo MM-IM cùng thời điểm hoàn thành một nghiệp vụ.

**Lưu ý:** trường nhìn thấy, tên node và khả năng sử dụng phụ thuộc cấu hình/phân quyền. Công cụ SAP GUI và EWM/Fiori có thể khác nhau; lấy **business document và trạng thái thực** làm bằng chứng, không chỉ chụp một số tổng từ màn hình.

## 8. Quy trình đối chiếu có thể áp dụng tại dự án

### Bước 1 — Khóa phạm vi nghiệp vụ

Ghi **material, plant, SLoc, warehouse, batch, stock type, special stock/owner, base UoM, cut-off**. Chốt mục tiêu là so **unrestricted**, **tổng mọi loại tồn**, hay **lượng có thể sử dụng**. Không trộn ba chỉ số.

### Bước 2 — Lấy số IM và chứng từ phát sinh

Trích xuất từ MMBE/MB52 hoặc ứng dụng tương đương. Lưu tên báo cáo, bộ lọc, thời điểm, đơn vị và người trích xuất. Nếu lệch, tra material documents, movement types, posting date, reversal và tình trạng chứng từ.

### Bước 3 — Lấy số bin trong đúng warehouse

Chọn đủ storage type, bao gồm interim, staging, khu kiểm tra và cách ly theo quy tắc tồn; kiểm quant/HU, batch, stock type và owner. Chú ý open TO/WT chỉ phản ánh công việc, không tự cộng thành tồn.

### Bước 4 — Chuẩn hóa và cộng gộp

Quy đổi toàn bộ về **base UoM**. Phân loại stock type của EWM theo mapping ERP, nhóm đúng SLoc. Chỉ cộng lượng tồn đã xác định trong phạm vi và trạng thái thích hợp. Không lấy **số bin**, **số dòng** hoặc **số HU** làm số lượng hàng.

Một vấn đề dữ liệu thường gặp là **join một dòng tồn MM-IM với nhiều dòng bin** rồi cộng luôn cột IM. Ví dụ IM của SLoc = 160 EA, warehouse có năm dòng bin: join 1-n có thể lặp giá trị 160 ở năm dòng và cho ra **800 EA** nếu cộng sai.

Cách xử lý trong bảng tính hoặc công cụ phân tích:

~~~text
Bảng A - IM:
  Material, Plant, SLoc, StockCategory, BaseUoM, Cutoff, IM_Qty

Bảng B - WM/EWM sau chuẩn hóa:
  Material, Plant, SLoc, StockCategory, BaseUoM, Cutoff,
  Warehouse, StorageType, Bin, Quant/HU, Bin_Qty

Tổng hợp B theo:
  Material + Plant + SLoc + StockCategory + BaseUoM + Cutoff
  (thêm Batch, SpecialStock, Owner nếu có)

Sau khi B đã group:
  Difference = IM_Qty − SUM(Bin_Qty) tại đúng khóa
~~~

Không gộp các dòng **chung material nhưng khác batch, stock category, owner** khi mục đích đối chiếu yêu cầu chi tiết tương ứng. Với SLoc không quản lý WM/EWM, đánh dấu **ngoài phạm vi**, không tạo chênh lệch giả.

### Bước 5 — Phân tích từng chênh lệch

Lập bảng sai lệch theo khóa, phân loại:

- **Sai phạm vi:** thiếu SLoc, warehouse hoặc interim bin.
- **Sai phân loại:** stock type, batch, special stock hoặc owner.
- **Sai đơn vị:** UoM và rounding.
- **Sai mốc:** posting date so với thời điểm cập nhật kho.
- **Chưa hoàn thành:** TO/WT, inbound/outbound, posting change, queue.
- **Sai thực tế:** mất/thừa hàng được xác nhận bằng kiểm kê.

Không kết luận mất hàng chỉ vì **ΔQ > 0**. Một lượng đã ghi trong IM nhưng chờ putaway hoặc một SLoc ngoài warehouse có thể giải thích phần lớn chênh lệch.

### Bước 6 — Sửa tại nguồn và đọc lại

Nếu lỗi **báo cáo**, sửa mapping/bộ lọc. Nếu lỗi **tác vụ kho**, xử lý TO/WT đúng nghiệp vụ. Nếu lỗi **tích hợp**, xử lý theo cơ chế ứng dụng/queue sau khi nhận diện chứng từ gốc. Nếu **chênh lệch kiểm kê thực**, thực hiện quy trình phê duyệt và post difference. Nếu **material movement ghi sai**, truy chứng từ để xử lý reversal/correction theo đúng kỳ.

Sau sửa, chụp lại **cùng khóa, thời điểm mới, cùng trạng thái**, đối soát lại cả hai phía; lưu số chứng từ và người phê duyệt. Không sửa trực tiếp bảng dữ liệu SAP hay tạo một material document bù chưa rõ lý do.

## 9. Kết nối với kế toán và kiểm soát chi phí

**Storage bin không phải một valuation area độc lập.** Trong nhiều triển khai SAP, **valuation area** là plant hoặc company code theo cấu hình. Giá trị tồn còn tùy material valuation, special stock, split valuation, stock owner và chính sách kế toán.

| Giao dịch | Khả năng ảnh hưởng FI/CO |
|---|---|
| Đổi bin thuần túy, không đổi stock type/owner/phân đoạn định giá | Thường không tự tạo bút toán FI |
| Chuyển SLoc cùng plant, không đổi sở hữu/valuation | Có thể chỉ thay đổi phân đoạn lượng, không đổi tổng giá trị |
| Nhập hàng mua, xuất cho sản xuất, xuất bán, điều chỉnh kiểm kê | Có thể phát sinh bút toán FI/CO theo movement, vật tư, giá và cấu hình |
| Chuyển giữa các loại stock hoặc đổi quyền sở hữu | Cần kiểm tính chất nghiệp vụ; không kết luận chỉ từ thay đổi bin |

Ví dụ kiểm kê tại mục 5 thiếu 3 EA. **Nếu** giá trị tồn phù hợp dùng để tính điều chỉnh là **80.000 VND/EA**, giá trị minh họa là **240.000 VND**. Số tiền và tài khoản thực tế phải căn cứ chứng từ sau khi post; **giá bán** hay **giá mua gần nhất** không tự động là giá trị kế toán.

Khi đối chiếu FI, cần biết **document date**, **posting date**, loại chuyển động, tài khoản, company code, material valuation và kỳ đóng sổ. Lệch số lượng ở bin không nhất thiết là lệch giá trị tồn trên FI, và một chênh lệch kiểm kê chưa được phê duyệt chưa phải một bút toán đã ghi.

## 10. Những lỗi tư duy dễ gặp

1. **“Storage location và storage bin là một.”** Sai cấp tổ chức: SLoc là phân đoạn tồn trong plant, bin là ô tác nghiệp trong warehouse.
2. **“Kho W001 thiếu 40 EA so với plant.”** Có thể 40 EA ở một SLoc khác không quản lý bằng W001.
3. **“Hàng ở khu nhận/đóng gói không tính tồn.”** Cần xem trạng thái nghiệp vụ; interim/staging có thể vẫn nằm trong số tồn được đối chiếu.
4. **“Tổng hai hệ thống khớp thì mọi thứ đều đúng.”** Có thể lệch batch, quality/unrestricted, owner hoặc vị trí.
5. **“Open task nghĩa là hàng tồn mới.”** Không; không cộng lượng dự kiến của TO/WT hai lần.
6. **“Chuyển bin là xuất rồi nhập kho về kế toán.”** Chuyển bin thuần túy thường không đổi tổng quantity hay value của IM.
7. **“Có chênh lệch thì tạo goods movement bù.”** Phải truy cut-off, mapping và chứng từ gốc trước.
8. **“Tồn unrestricted bằng khả năng ATP hoặc pick.”** ATP và khả năng kho thực thi còn chịu ràng buộc về phân bổ, vị trí, chất lượng và quy trình.

## 11. Checklist nghiệm thu

| Điểm kiểm | Điều kiện PASS |
|---|---|
| Plant/SLoc | Biết rõ SLoc nào do kho nào quản lý, SLoc nào ngoài phạm vi WM/EWM |
| Warehouse | Đã bao phủ đúng storage type, kể cả bin trung gian và staging cần tính |
| Material | Cùng material, batch và nguồn đơn vị cơ sở |
| Stock type | Nhóm unrestricted/quality/blocked và các category khác được mapping đúng |
| Ownership | Special stock, owner, entitled-to-dispose được phân biệt khi cần |
| Cut-off | Hai nguồn được đọc cùng mốc hoặc có giải trình các giao dịch chênh thời điểm |
| Open tasks | Không cộng trùng từ TO/WT hoặc chứng từ chưa hoàn thành |
| Đối soát lượng | Tổng bin theo đúng khóa khớp IM hoặc có lý do được ghi nhận |
| Kiểm kê | Sai lệch được xác minh, phê duyệt, post theo đúng quy trình |
| FI/CO | Khi có bút toán, đối chiếu được chứng từ, giá trị và kỳ |
| Hậu kiểm | Có ảnh chụp sau xử lý, nguyên nhân gốc, chủ sở hữu và người duyệt |

Mẫu biên bản ngoại lệ ngắn:

| Trường | Giá trị minh họa |
|---|---|
| Phạm vi | MAT-100, plant 1000, SLoc 0001, W001, cut-off 15/06/2026 16:00 |
| Loại tồn | Unrestricted-use |
| Số IM | 120 EA |
| Số từ kệ A-01-01 + A-01-02 | 105 EA |
| Số bin trung gian GR-IN | 15 EA |
| Số WM sau khi đủ bin | 120 EA |
| Nguyên nhân lệch ban đầu | Bộ lọc thiếu storage type trung gian |
| Hành động | Sửa bộ lọc; không tạo goods movement bù |
| Kiểm chứng sau sửa | IM 120 = WM 70 + 35 + 15 |

## 12. Bài tập và lời giải tự kiểm

Tại plant **P100**, vật tư **MAT-X** sử dụng đơn vị cơ sở **EA**, không quản lý batch hay special stock. Có hai SLoc: **S001** được quản lý bằng LE-WM, **S002** chỉ có MM-IM. Dữ liệu cùng một mốc:

- MM-IM tại S001: unrestricted **85 EA**, quality **15 EA**, blocked **5 EA**.
- MM-IM tại S002: unrestricted **25 EA**, quality/blocked **0 EA**.
- Kho quản lý S001: bin **A1** unrestricted **50 EA**, bin **A2** unrestricted **25 EA**, bin **GR-STAGE** unrestricted **10 EA**, bin **Q1** quality **15 EA**, bin **B1** blocked **5 EA**.
- Nhân viên chỉ lấy báo cáo từ các bin A1, A2, Q1, B1, không lấy GR-STAGE.

**Câu hỏi:**

1. Tính tổng tồn theo S001, S002 và toàn plant.
2. Báo cáo WM đủ bin có bao nhiêu? Báo cáo thiếu GR-STAGE lệch bao nhiêu và có cần tạo chứng từ bù không?
3. Nếu chuyển **8 EA** từ bin A1 sang A2, xác nhận hoàn tất và không đổi loại tồn/SLoc, lượng unrestricted ở S001 có đổi không?
4. Nếu kiểm kê bin B1 thực tế có 4 EA thay vì 5 EA, cần kiểm gì trước khi giảm số blocked của IM?
5. Vì sao tổng warehouse bằng tổng IM vẫn chưa bảo đảm trạng thái tồn đúng?

<details>
<summary>Đáp án tự đối chiếu</summary>

1. S001 = **85 + 15 + 5 = 105 EA**; S002 = **25 EA**; toàn plant = **130 EA**.
2. WM đủ bin = **50 + 25 + 10 + 15 + 5 = 105 EA**, khớp S001. Báo cáo bỏ GR-STAGE chỉ có **95 EA**, thiếu **10 EA** do phạm vi lọc. Sửa báo cáo, **không tạo material movement bù**.
3. Sau chuyển bin: A1 = **42 EA**, A2 = **33 EA**. Tổng hai bin vẫn 75 EA và cùng GR-STAGE 10 EA thành **85 EA unrestricted tại S001**, không đổi.
4. Cần kiểm cut-off, movement/TO chưa hoàn thành, đếm lại và phê duyệt chênh lệch, sau đó posting kiểm kê WM/IM theo quy trình và đối soát FI nếu có. Chưa tự giảm lượng IM chỉ từ một số đếm sơ bộ.
5. Có thể **5 EA bị ghi sai từ blocked sang unrestricted**: tổng vẫn 105 EA nhưng rủi ro cấp nhầm hàng chưa được phép sử dụng.

</details>

## 13. Kết luận và nguồn tham khảo chức năng

Để đối chiếu tồn kho chính xác, người làm SAP Functional phải xác định rõ **storage location thuộc plant** và **storage bin thuộc warehouse**. Tổng theo bin chỉ so được với số SLoc khi **mapping, stock category, batch/owner, UoM và cut-off** tương ứng. Đừng bỏ qua vị trí trung gian hoặc cộng trùng lượng tác vụ chưa xác nhận; đừng ghi một goods movement chỉ nhằm làm số liệu bằng nhau khi chưa hiểu nguyên nhân.

Các chủ đề nên tra trên **SAP Help Portal** theo đúng phiên bản đang triển khai: *Inventory Management – Storage Locations*, *Stock Overview*, *LE-WM – Storage Bins and Quants*, *Interim Storage Types*, *SAP EWM – Stock and Bin Management*, *ERP–EWM Stock Type Mapping*, *Warehouse Tasks* và *Physical Inventory*. Tên giao dịch, tài liệu dữ liệu và hành vi tích hợp có thể khác giữa SAP ECC, SAP S/4HANA, LE-WM, embedded EWM và decentralized EWM; hãy kiểm chứng trên cấu hình thực tế trước khi xử lý số liệu thật.
