# Cấu hình warehouse process type, quy tắc cất lấy hàng và tạo warehouse task hoặc warehouse order

## 1. Mục tiêu và phạm vi của bài thực hành

Trong **SAP Extended Warehouse Management (EWM)**, một yêu cầu nhập hoặc xuất không tự biến thành thao tác đúng tại từng vị trí kho. Doanh nghiệp phải xác định **warehouse process type (WPT)** cho loại nghiệp vụ, quy tắc tìm nơi **cất hàng (putaway)** hoặc **lấy hàng (stock removal/picking)**, sau đó tạo và xác nhận **warehouse task (WT)**. Khi cần gom các tác vụ phù hợp để giao cho nhân viên/tài nguyên, hệ thống sử dụng **warehouse order (WO)** và các quy tắc tạo WO.

Bài thuộc chương **Quản lý kho SAP EWM** của mô-đun **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu master data, chứng từ, trạng thái và bút toán giữa các phân hệ để xác định sai lệch. Mục tiêu không chỉ nhìn thấy WT/WO đã sinh mà phải **giải thích được vì sao chọn WPT đó, từ bin nào đến bin nào, lượng bao nhiêu, ai đã xác nhận và lần gửi lặp có tạo biến động tồn hay không**.

Bài được xây từ **PRACTICE_CONTEXT_ID = thuong-mai**, phần kho của tình huống giả lập **TM-08**, công ty **TM01**, kho **K01**, tháng **06/2026**, giờ Việt Nam. Phép tính kho dùng sản phẩm **HH-08**, đơn vị **chiếc**, lô **L8**. Các nhánh thanh toán, tín dụng, thuế, công ty nội bộ và vốn lưu động trong nguồn dữ liệu là những bài toán độc lập, **không cộng các số ấy vào nghiệp vụ kho**.

Sau khi hoàn thành, người học có thể:

1. Phân biệt **warehouse number, storage type, storage section, storage bin, handling unit (HU), delivery, WT, WO và goods movement**.
2. Lập bảng cấu hình WPT theo từng luồng **inbound putaway, outbound picking, hàng trả lại** và biết chính xác phần nào là **giả định lab**, phần nào phải đọc cấu hình thực tế.
3. Cấu hình/kiểm chứng **putaway strategy** và **stock removal strategy** cho các kiện HU và bin cụ thể của TM-08.
4. Dựng luồng **GR → putaway WT → confirm → pick WT/WO → confirm → PGI → return receipt/putaway**, không nhầm xác nhận picking với xuất bán đã hạch toán.
5. Đối chiếu tồn cuối sau nhập **100**, xuất **75** và nhận trả lại **5** thành **30 chiếc**, phân bố **10 + 15 + 5** theo HU/bin.
6. Xử lý scan/confirmation gửi lặp, pick thiếu, giảm lượng giao, phân loại stock kiểm tra và kiểm kê khi WT chưa đóng.
7. Chuẩn bị test matrix, message evidence, reconciliation và quyết định nghiệm thu của chủ kho.

> **Ranh giới triển khai:** Tên ứng dụng, màn hình, WPT, phương pháp tạo WT/WO, bước goods receipt/goods issue và cách đồng bộ EWM–ERP phụ thuộc **embedded/decentralized EWM**, release và customizing. Bài không khẳng định SAP luôn tự đặt HU vào bin hoặc sinh chính xác một WT cho mỗi dòng. Những mã WPT, WT, WO được nêu dạng **mẫu thiết kế** không phải mã chứng từ SAP đã tồn tại.

## 2. Đọc đúng dữ liệu nguồn TM-08 trước khi cấu hình

### 2.1. Các mã và số lượng của nhánh kho

| Mốc | Chứng từ/tình huống | Sản phẩm, lô, HU, bin | Lượng |
|---|---|---|---:|
| **04/06/2026** | **GR-81** | HH-08, batch **L8**, **HU-81**, bin **A01** | **Nhập 60 chiếc** |
| **07/06/2026** | **GR-82** | HH-08, batch **L8**, **HU-82**, bin **A02** | **Nhập 40 chiếc** |
| **10/06/2026** | **DL-81** | Giao hàng, lấy từ **A01 / HU-81** | **Xuất 50 chiếc** |
| **11/06/2026** | **DL-82** | Giao hàng, lấy từ **A02 / HU-82** | **Xuất 25 chiếc** |
| **12/06/2026** | **RT-08** | Khách trả từ **DL-82**, batch L8, kiện mới **HU-RT08** tại **A02** | **Nhận trả 5 chiếc** |

Quy tắc nguồn:

- Tổng mua/nhận: **60 + 40 = 100 chiếc**, đều thuộc HH-08, batch **L8**.
- Hai lần giao: **50 + 25 = 75 chiếc**.
- Hàng trả **RT-08** gồm **5 chiếc** đã đủ điều kiện bán theo giả định chung của tình huống; phải theo đúng quy trình nhận trả, không gộp vào HU-82.
- Máy quét khi xác nhận **DL-82** gửi **lặp lại cùng tác vụ lấy 25 chiếc**. Không được lấy/trừ thêm 25 lần nữa.
- Khi **RT-08** được gửi lại với cùng mã, không được tạo **HU hoặc phiếu giảm thứ hai**.
- Khi đi qua kho thuê ngoài, dữ liệu xuất **DL-82 thực tế ngày 11/06** chỉ tới ERP ngày **12/06**; phải truy đúng business key, không xem phản hồi trễ là xuất lần hai.

**Không có trong dữ kiện:** số warehouse number EWM thực, storage type/section, activity area, số warehouse task/order, cấu hình WO creation, movement/document categories, actual RF user, putaway control indicator, stock removal control indicator, hàng bị block trước các biến thể và mapping K01 sang ERP storage location. Vì vậy, **không bịa số chứng từ WT/WO đã sinh hoặc coi A01/A02 là ERP storage location**; chúng là **vị trí kho/bin** theo ngữ cảnh bài.

### 2.2. Số kiểm soát kho cuối ca chính

\[
\begin{aligned}
\text{Total goods received} &=60+40=100\ \text{chiếc},\\
\text{Total goods issued} &=50+25=75\ \text{chiếc},\\
\text{Customer return received} &=5\ \text{chiếc},\\
\text{Closing physical stock} &=100-75+5=\mathbf{30\ chiếc}.
\end{aligned}
\]

Phân bố theo kiện/bin sau khi các thao tác **đã hoàn tất**:

| Storage bin | HU/batch | Lượng đầu vào | Lượng xuất | Lượng trả | Tồn cuối |
|---|---|---:|---:|---:|---:|
| **A01** | HU-81 / L8 | 60 | −50 | 0 | **10** |
| **A02** | HU-82 / L8 | 40 | −25 | 0 | **15** |
| **A02** | HU-RT08 / L8 | 0 | 0 | +5 | **5** |
| **Tổng** | HH-08 / L8 | **100** | **−75** | **+5** | **30** |

**Kết luận kho đúng:** **A01: 10 chiếc HU-81**, **A02: 15 chiếc HU-82 + 5 chiếc HU-RT08**, tổng **30 chiếc** batch L8. Hàng trả phải được ghi riêng **HU-RT08** để giữ nguồn DL-82/RT-08; không “đẩy” năm chiếc quay lại HU-82 chỉ để tổng A02 vẫn 20.

**Lưu ý mốc trạng thái:** khi chỉ mới **confirm picking WT**, hàng có thể đã chuyển từ source bin tới picking/staging area mà **chưa PGI**. Bởi vậy, bảng “tồn cuối” là trạng thái khi **DL-81, DL-82 đã thực xuất và RT-08 đã nhận lại hợp lệ**, không phải số dư ERP/EWM ngay sau từng thao tác RF. Không giảm tồn on-hand một lần khi pick và **giảm thêm lần nữa** khi PGI.

## 3. Các đối tượng EWM và vai trò của từng đối tượng

### 3.1. Cây tổ chức và vị trí

~~~text
Company TM01
   └─ ERP plant / storage location assignment [phải tra thực tế]
        └─ EWM warehouse K01 (mã kho trong tình huống)
             ├─ Storage type [phải tra]
             │    ├─ Storage section [nếu cấu hình]
             │    ├─ Storage bin A01
             │    │    └─ HU-81, HH-08, batch L8
             │    └─ Storage bin A02
             │         ├─ HU-82, HH-08, batch L8
             │         └─ HU-RT08, HH-08, batch L8 (sau return)
             ├─ Goods receipt/staging area [phải tra]
             └─ Goods issue/staging area [phải tra]
~~~

Một **warehouse number** là phạm vi điều hành kho trong EWM; **storage type** mô tả khu vực/đặc tính lưu trữ, **storage section** phân nhóm vị trí khi được dùng, **storage bin** là chỗ đặt hàng cụ thể. **HU** là đơn vị xử lý được đóng gói và định danh, chứa hàng và có trạng thái/vị trí; **WT** là chỉ thị thực hiện di chuyển/xử lý, còn **WO** dùng gom WT cho hoạt động của người/tài nguyên kho.

Không đánh đồng:

- **HU-81** ≠ **warehouse task number**.
- **DL-81** ≠ **warehouse order number**.
- **A01** ≠ mặc định **ERP storage location**.
- **GR-81** ≠ mặc định một **putaway WT đã confirmed**.
- **Một delivery item** ≠ bắt buộc chỉ có **một WT**.

### 3.2. Phân biệt WPT, WT và WO

| Đối tượng | Câu hỏi nó trả lời | Ví dụ ở TM-08 |
|---|---|---|
| **Warehouse Process Type (WPT)** | Đây là loại quy trình kho nào và cần điều khiển bằng quy tắc nào? | Inbound putaway, outbound picking, return putaway |
| **Warehouse Task (WT)** | Cần chuyển/xử lý **lượng hoặc HU nào từ đâu đến đâu** và đã confirm chưa? | Một WT picking **25 chiếc** cho DL-82 nếu thiết kế tạo đúng WT đó |
| **Warehouse Order (WO)** | Nhóm WT nào được giao chung cho một nhân viên/nguồn lực để thực hiện? | Một WO gom các WT cùng khu vực hoạt động, theo WO creation rule |
| **Warehouse Request / Delivery** | Nghiệp vụ yêu cầu thực hiện và số lượng tham chiếu | GR-81/GR-82, DL-81/DL-82, RT-08 |
| **Goods Receipt / Goods Issue** | Mốc nghiệp vụ thay đổi stock/posting ở cấp liên quan | Nhận 60/40, xuất 50/25, nhập lại 5 |
| **Handling Unit** | Kiện nào mang số lượng ở bin hoặc công đoạn xử lý? | HU-81, HU-82, HU-RT08 |

**WPT không phải WT.** WPT là **master/configuration rule** mà hệ thống dùng khi xử lý yêu cầu. WT là **giao dịch thực hiện**; WO là **đơn vị tổ chức thực hiện** được hình thành theo **WO creation rule (WOCR)** hay logic phù hợp. Cấu hình một WPT chưa chứng minh WT/WO đã được sinh.

### 3.3. Vòng đời tiêu biểu của một WT

~~~mermaid
flowchart LR
    A["Warehouse request / delivery item"] --> B["Xác định WPT + chiến lược"]
    B --> C["Tạo WT: source, destination, quantity, HU"]
    C --> D["Tạo/gom WO theo WOCR"]
    D --> E["Giao resource và thực hiện RF"]
    E --> F{"Xác nhận đúng?"}
    F -- "Có" --> G["WT confirmed; cập nhật vị trí/trạng thái"]
    F -- "Không" --> H["Exception, open qty, adjustment/WT mới theo rule"]
    H --> E
    G --> I["Bước nghiệp vụ tiếp: GI/GR, putaway hoàn tất, reconciliation"]
~~~

Trong từng thiết kế, **GR có thể đi trước hay sau putaway ở các bước phù hợp**, còn outbound GI thường đi sau các hoạt động picking/packing/loading tương ứng. Không áp một thứ tự cố định cho tất cả loại kho hoặc S/4HANA edition; cần đọc document flow và event posting thực tế.

## 4. Thiết kế và kiểm WPT: một nghiệp vụ, một cách xử lý đúng

### 4.1. Ma trận WPT đề xuất cho lab

Dưới đây là **mã WPT giả định dùng trong thiết kế bài lab**, không phải WPT SAP standard hay cấu hình có sẵn trên hệ thống:

| Lab WPT | Quy trình | Tài liệu nguồn | Mục tiêu và điều kiện |
|---|---|---|---|
| **ZP01** | Inbound **putaway** | GR-81, GR-82 | Di chuyển HU HH-08/L8 từ khu nhận đến bin được xác định (A01/A02 theo dữ liệu ca) |
| **ZK01** | Outbound **stock removal / picking** | DL-81, DL-82 | Tạo WT lấy 50 và 25 chiếc đúng batch/bin được phép |
| **ZR01** | **Customer return putaway** | RT-08 | Đưa HU-RT08 mới tới A02 sau bước kiểm/nhận trả thích hợp |
| **ZC01** | **Replenishment/return-to-bin adjustment** nếu cần ở nhánh riêng | Giảm pick hoặc tác vụ điều chỉnh | Tổ chức WT di chuyển ngược theo exception/warehouse process được duyệt |

Các mã **ZP01/ZK01/ZR01/ZC01** chỉ để ghi **dòng thiết kế**. Trong dự án, điền **WPT thực của warehouse K01**, nguồn determination, điều kiện kho, loại item, movement/process category và custom logic. Không tự tạo WPT mới nếu có WPT chuẩn/đã triển khai đáp ứng; cũng không dùng một WPT “đại trà” cho cả GR, picking và return khi yêu cầu khác nhau.

### 4.2. Hồ sơ WPT nên có những trường gì?

| Cấu hình/thông số cần đọc | Câu hỏi chức năng |
|---|---|
| **Warehouse number và WPT key** | WPT có hợp lệ và đang được dùng tại K01 không? |
| **Warehouse process category/type** | Xử lý putaway, stock removal hay một quy trình khác? |
| **Determination rule** | Từ loại warehouse request/delivery, item, hàng hóa và điều kiện nào hệ thống chọn WPT? |
| **Stock type/availability restriction** | Có được lấy hàng quality/blocked hay chỉ unrestricted theo chính sách? |
| **Storage type/bin determination** | Chiến lược tìm đích cất hoặc nguồn lấy là gì? Có fallback không? |
| **HU handling and quantity rule** | WT theo HU đầy đủ hay partial quantity? Có được tách kiện không? |
| **Intermediate steps** | Có staging, deconsolidation, packing, quality area, POSC/LOSC không? |
| **Warehouse Order Creation Rule** | WT được nhóm thành WO theo activity area, capacity, workload và giới hạn nào? |
| **Queue/resource assignment** | Ai nhận WO/WT, RF menu và quyền confirm có phù hợp không? |
| **Exception/confirmation behavior** | Short pick, damage, bin change, repeated confirmation được xử lý thế nào? |
| **Integration** | GR/GI/posting changes, status đồng bộ với ERP theo mô hình nào? |

**Phân biệt logic:** WPT là một đầu vào quan trọng nhưng **không tự quyết định toàn bộ putaway/bin search/stock-removal strategy/WOCR**. Những quy tắc này có thể phụ thuộc **product master, storage type search sequence, putaway control indicator, stock removal control indicator, activity area, process type và các determination khác**. Phải lần từng bước trong warehouse monitor và thông tin WT để biết vì sao bin được chọn.

### 4.3. Cách kiểm xác định WPT thực tế

1. Mở **warehouse request/delivery** trong môi trường được phép và xác định đúng warehouse, item, process category, stock type, product/batch/HU.
2. Xem WPT tại **delivery/item hoặc WT** theo giao diện hệ thống, ghi **giá trị thực tế**.
3. Truy nguồn determination: rule/mapping được cấu hình, field dùng và sequence khi có nhiều rule.
4. Dùng một test **positive** có điều kiện khớp rule và một test **negative** có điều kiện khác để chứng minh không chọn nhầm WPT.
5. Khi WPT bị đổi, chạy regression trên **các chứng từ đang mở và tiếp theo**; không kết luận WT cũ được tự cập nhật toàn bộ.

Ví dụ: GR-81 và GR-82 đều là inbound HH-08/L8 nhưng HU khác và có thể được đưa tới bin khác. Điều đó **chưa chứng minh chúng dùng hai WPT khác nhau**; một WPT có thể gọi chiến lược tìm vị trí dẫn tới hai bin. Tương tự hai lần picking DL-81/82 khác bin không đồng nghĩa hệ thống có hai WPT riêng.

## 5. Putaway strategy: từ GR-81/GR-82 tới A01/A02

### 5.1. Luồng inbound đề xuất

~~~mermaid
flowchart TD
    A["GR-81: 60 chiếc HH-08/L8, HU-81"] --> C["Inbound request / kiểm receipt"]
    B["GR-82: 40 chiếc HH-08/L8, HU-82"] --> C
    C --> D["Determine WPT putaway + storage type search"]
    D --> E["Check stock type, HU và bin capacity"]
    E --> F["Create putaway WT(s)"]
    F --> G["Group into WO(s) theo WOCR nếu áp dụng"]
    G --> H["RF confirm putaway: HU-81→A01; HU-82→A02"]
    H --> I["Readback EWM quant/HU/bin và link ERP receipt"]
~~~

Đề bài cho biết kết quả cuối của nhập là **HU-81 ở A01 (60)** và **HU-82 ở A02 (40)**. Trong SAP thật, đây phải là kết quả của **bin determination và WT confirmation** hoặc một quy trình putaway hợp lệ, không phải hệ thống tự mặc định “nhập ngày 04/06 thì chọn A01”.

### 5.2. Các yếu tố xác định bin đích

| Yếu tố | Cần xem | Rủi ro nếu không kiểm |
|---|---|---|
| Storage type search sequence | Thứ tự các loại kho được tìm để cất | Đưa hàng vào khu không được phép |
| Putaway control indicator / product data | Rule theo product HH-08 | Chọn sai chiến lược cho vật tư |
| Storage section/bin determination | Vùng và bin được phép | Chọn A01/A02 do điều kiện sai |
| Capacity check | Sức chứa, trọng lượng, số HU tối đa | Bin quá tải hoặc HU không vừa |
| Mixed storage / mixed batch | Có cho để chung sản phẩm/batch? | Trộn lô không đúng chính sách |
| HU type/packaging | Đặc tính kiện HU-81/HU-82 | Không tạo WT hợp lệ cho HU |
| Stock type / quality | Unrestricted, quality, blocked | Putaway vào khu không cho phép |
| Fixed bin / empty bin | Product cố định hay empty-bin strategy | Một kết quả bin có thể do nhiều rule |
| Activity area/resource | Định tuyến WT để người dùng xác nhận | WT tạo nhưng không được xử lý |

Với dữ liệu của ca TM-08, ta **không biết** rule cụ thể dẫn tới A01/A02. Do đó khi làm lab, phải ghi trong thiết kế: **A01/A02 là kết quả cần tái hiện**, còn **quy tắc nào chọn chúng** phải được chứng minh qua customizing và WT log. Nếu mục tiêu yêu cầu “cất vào A01 và A02” nhưng strategy tự chọn bin khác hợp lệ, cần so lại yêu cầu hoặc cấu hình trước khi đánh dấu PASS.

### 5.3. Warehouse task putaway và trạng thái HU

Một WT putaway theo HU có thể mang **source bin là khu nhận**, **destination bin là A01/A02**, reference tới inbound delivery/HU. Trong bài, có thể đặt **nhãn kiểm thử**:

~~~text
LAB-PU-81:
  Request: GR-81; HU: HU-81; Batch: L8; Quantity: 60 chiếc
  Source: [actual goods receipt area/bin from SAP]
  Destination expected: A01
  Status expected after RF: CONFIRMED

LAB-PU-82:
  Request: GR-82; HU: HU-82; Batch: L8; Quantity: 40 chiếc
  Source: [actual goods receipt area/bin from SAP]
  Destination expected: A02
  Status expected after RF: CONFIRMED
~~~

**LAB-PU-81/82 chỉ là nhãn test, không phải WT ID thực.** Nếu hệ thống tạo nhiều WT do POSC/LOSC, nguồn/tách HU hoặc công đoạn trung gian, phải đối chiếu **mọi WT liên quan** và chỉ xác nhận HU đã ở bin cuối khi **chuỗi WT được hoàn tất**. Tạo WT thành công không tự đồng nghĩa đã cất hàng.

## 6. Stock removal strategy: lấy đúng 50 từ A01 và 25 từ A02

### 6.1. Tồn khả dụng trước picking

Sau khi GR và putaway tương ứng hoàn tất:

| Bin | HU | HH-08/L8 | Nhận xét |
|---|---|---:|---|
| **A01** | **HU-81** | **60 chiếc** | Tồn có thể xem xét để lấy cho DL-81 |
| **A02** | **HU-82** | **40 chiếc** | Tồn có thể xem xét để lấy cho DL-82 |
| **Tổng** | | **100 chiếc** | Cùng batch L8 theo dữ kiện |

Trong ca chính, tất cả hàng nhập đều đạt. Tuy nhiên, **“stock đã đạt” trong tình huống** không thay thế việc kiểm **EWM available quantity, stock type, HU availability, assignment, open WT và reservation** trước khi tạo picking task.

### 6.2. Thiết kế nguồn lấy

| Outbound reference | Nhu cầu | Source bin/HU theo dữ kiện | Số lượng WT mục tiêu | Còn lại ở HU sau GI thành công |
|---|---:|---|---:|---:|
| **DL-81** | 50 chiếc | **A01 / HU-81** | **50 chiếc** | HU-81 còn **10** |
| **DL-82** | 25 chiếc | **A02 / HU-82** | **25 chiếc** | HU-82 còn **15** |

Hai dòng trên là **target outcome** để kiểm chiến lược. Không suy luận EWM mặc định chọn **A01 trước A02** theo FIFO/FEFO chỉ vì GR-81 đến ngày 04/06 và GR-82 ngày 07/06: **hai yêu cầu giao có thời điểm, batch, HU và điều kiện chọn nguồn riêng**; chiến lược stock removal phải được cấu hình và kiểm chứng.

### 6.3. Các bước stock removal determination

1. Xác định **outbound delivery / warehouse request** và item tương ứng **DL-81 hoặc DL-82**.
2. Kiểm product **HH-08**, batch **L8**, quantity, warehouse, requested stock type và restriction.
3. Xác định **WPT picking thực tế**, cùng **stock removal search sequence**, rule/product indicator và khu vực có thể lấy.
4. Kiểm **available stock tại bin/HU**, phân biệt stock vật lý với stock bị giữ cho WT khác.
5. Tạo WT đúng source/destination và **quantity 50 hoặc 25 chiếc**.
6. Gom WO theo WOCR nếu thiết kế áp dụng, giao resource và xác nhận RF.
7. Kiểm chuyển HU/số lượng từ source bin sang staging hoặc pick HU nếu có, **không kết luận đã PGI từ mỗi WT confirm**.
8. Khi nghiệp vụ đã **Post Goods Issue**, xác nhận document flow và lượng tồn cuối tương ứng.

### 6.4. Quy tắc FIFO, FEFO và batch

Các quy tắc **FIFO** (nhập trước, xuất trước), **FEFO** (hạn hết trước, xuất trước), fixed-bin, stock removal theo HU hoặc theo điều kiện khác có thể được thiết kế tùy kho. Trong TM-08:

- Cả hai lần nhận đều là **batch L8**; dữ kiện **không có ngày hết hạn của L8**.
- Không đủ dữ liệu để chứng minh “A01 được chọn do FEFO”.
- Có thể dùng kết quả mong muốn **DL-81 lấy A01/50**, **DL-82 lấy A02/25** để kiểm rule, nhưng nếu rule đang chọn bin khác thì phải truy nguyên do.
- Nếu EWM quyết định stock type hoặc bin khác, hãy xem **determination log, stock search result và item conditions** trước khi ép nguồn lấy bằng thao tác thủ công.

**Phân biệt:** stock removal strategy quyết định **nguồn phù hợp**; WOCR quyết định **gom WT cho công việc thực hiện**. Thay WOCR không phải phương án sửa một lỗi chọn nguồn bin sai.

## 7. Tạo WT và WO: một yêu cầu có thể sinh nhiều tác vụ

### 7.1. Mẫu phân rã từ yêu cầu sang thực hiện

~~~text
Warehouse request DL-82: 25 chiếc HH-08/L8
    |
    +-- WPT picking (xác định theo rule thực tế)
    |    |
    |    +-- Stock removal selection: HU-82 ở A02
    |          |
    |          +-- Warehouse task: pick 25 chiếc
    |                 source A02 -> destination staging/pick area
    |                 status: OPEN -> CONFIRMED (nếu RF hoàn tất)
    |
    +-- Warehouse order: nhóm một/nhiều WT theo WOCR
           |
           +-- Assigned resource/operator theo queue/activity area
~~~

Nếu HU-82 có 40 chiếc và chỉ xuất 25, đây là một **partial-HU pick** theo kết quả bài học. EWM có thể yêu cầu **tách lượng hoặc pick HU**, tạo thêm task, tùy cách xử lý HU. Không coi HU-82 nguyên kiện 40 chiếc đã xuất khi delivery yêu cầu 25.

### 7.2. WO creation rule kiểm những gì?

| Thuộc tính WOCR/nhóm WT | Câu hỏi kiểm |
|---|---|
| Activity/activity area | Putaway và picking có bị gom nhầm vào một WO trái quy trình không? |
| Warehouse process type | WOCR nào được chọn cho WPT/lớp công việc? |
| Number of WTs | Giới hạn số WT/WO có đúng năng lực nhân viên không? |
| Weight, volume, handling units | WO có vượt năng lực thiết bị/vật lý không? |
| Source bin proximity/route | Các bin gom chung có hợp lý về đường đi không? |
| Queue/resource determination | Người/tài nguyên RF nào được phép xử lý? |
| Pick-and-pack/intermediate activities | Có cần thêm WO/WT cho packing/staging không? |
| Split/group logic | Một outbound delivery có thể sinh nhiều WO theo vùng/khối lượng |

**Không xác định được số WO chính xác từ dữ kiện TM-08.** Ví dụ, một cấu hình có thể tạo một WO chứa WT picking 25 chiếc; cấu hình khác có thể gom nhiều WT hoặc tách qua bước trung gian. **Tiêu chí nghiệm thu chính** là toàn bộ task liên quan được xử lý đúng lượng và đúng nguồn/đích, không phát sinh chứng từ trùng, với WO được tạo theo rule có thể giải thích.

### 7.3. Bộ trạng thái phải đọc khi test

| Đối tượng | Trạng thái cần phân biệt |
|---|---|
| Outbound/inbound delivery | Created, ready, blocked, partially processed, completed, GI/GR status |
| WT | Open, assigned, confirmed, cancelled/exception tùy chức năng |
| WO | Open, in process, completed, exception/assigned resource |
| HU | Current bin, assigned stock, moved/staged, available or restricted |
| Stock | Physical on-hand, available, quality inspection, blocked, reserved/open WT |
| ERP document | Material document/goods movement posted, reversed, transferred hoặc chờ interface |

**Một WT confirmed** không tự làm delivery hoàn tất khi còn nhiều task hoặc goods issue chưa post. **Một WO completed** cũng không tự chứng minh ERP đã có accounting/material document mong đợi.

## 8. Đối chiếu end-to-end ca chính của TM-08

### 8.1. Timeline nghiệp vụ

| Ngày | Sự kiện | Số lượng | Mốc cần đối chiếu |
|---|---|---:|---|
| 04/06 | **GR-81 / HU-81 / A01** | +60 | Receipt, putaway, HU/bin status |
| 07/06 | **GR-82 / HU-82 / A02** | +40 | Receipt, putaway, HU/bin status |
| 10/06 | **DL-81 từ A01** | −50 | Picking task(s), WO và PGI |
| 11/06 | **DL-82 từ A02** | −25 | Picking task(s), duplicate RF guard, PGI |
| 12/06 | **RT-08 / HU-RT08 / A02** | +5 | Customer return receipt, HU mới, putaway và credit reference |

**Khi tính tồn:** không lấy ngày ERP nhận báo cáo (12/06) thay cho ngày xuất thực DL-82 (11/06); cũng không ghi RT-08 trước khi hàng thực sự được trả và nhận phù hợp.

### 8.2. Stock bridge theo từng mốc hoàn tất

| Mốc hoàn tất | Tồn A01/HU-81 | Tồn A02/HU-82 | Tồn A02/HU-RT08 | Tổng vật lý |
|---|---:|---:|---:|---:|
| Trước GR | 0 | 0 | 0 | **0** |
| Sau GR-81 và putaway | **60** | 0 | 0 | **60** |
| Sau GR-82 và putaway | **60** | **40** | 0 | **100** |
| Sau DL-81 xuất 50 | **10** | **40** | 0 | **50** |
| Sau DL-82 xuất 25 | **10** | **15** | 0 | **25** |
| Sau RT-08 nhận lại 5 | **10** | **15** | **5** | **30** |

Bảng này mô tả **mốc đã hoàn tất nghiệp vụ và di chuyển tương ứng**; EWM có thể còn tách **storage bin gốc, staging, transit, goods issue area** ở giữa các mốc. Khi kiểm hệ thống, xem đúng **stock snapshot ở thời điểm cụ thể**, không đòi mọi bước trung gian đã có ngay con số cuối.

### 8.3. Đối chiếu giao nhận và FI/MM

Với dữ kiện TM-08, giá mua ban đầu của HH-08 là **100.000 đồng/chiếc**, nhưng bài WPT **không yêu cầu tính lại giá vốn hoặc cước**. Nếu kiểm FI/MM sau PGI hoặc customer return, cần giữ nguyên các nguyên tắc:

- WT/WO chủ yếu quản lý **thao tác kho**; posting giá trị tài chính tùy nghiệp vụ/goods movement và thiết kế tích hợp.
- **DL-81/DL-82 PGI** là mốc cần truy chứng từ xuất để đối chiếu số **75**, không coi **RF pick confirmation** là FI posting.
- **RT-08** phải có quan hệ với chứng từ bán đã xuất/được hoàn trả theo quy trình được duyệt; trong nguồn, return tạo **HU-RT08** và **credit memo CM-08** gắn RT-08, không sinh lặp khi nhận lại thông báo.
- Nếu tích hợp EWM–ERP bất đồng bộ, kiểm **ERP posting document, EWM status và business key** trước khi retry.

Không cộng chi phí vận tải TM hoặc tiền giảm công nợ vào **số lượng còn tại bin**. Giá và tiền thuộc luồng đối chiếu khác, dù có thể dùng chứng từ tham chiếu chung.

## 9. Kiểm soát scan lặp: DL-82 picking chỉ được xác nhận một lần

### 9.1. Hiện tượng nguồn

Ngày xử lý **DL-82**, hệ thống quét gửi lại **cùng tác vụ lấy 25 chiếc**. Nếu cùng thông điệp bị ghi nhận hai lần thành hai lượt picking độc lập, kho có thể:

- Trừ nguồn HU-82 từ 40 → 15 sau lần đầu, rồi từ 15 → âm hoặc chuyển nhầm thêm 25 ở lần hai.
- Chuyển 25 chiếc vào staging hai lần dù outbound delivery chỉ yêu cầu **25**.
- Tạo **material/document movement trùng** nếu downstream tự động post tiếp.
- Làm lệch inventory trên EWM và ERP, khó tái hiện số cuối **15 ở HU-82**.

**Đúng theo tình huống:** chỉ xử lý một tác vụ picking **25 chiếc** có hiệu lực cho DL-82. Sau khi giao 25, **HU-82 còn 15**, không phải −10 hoặc một số dư suy từ gửi lặp.

### 9.2. Nguyên tắc idempotency theo business key

Một phản hồi scanner có thể được xác định bởi tập khóa phù hợp hệ thống:

~~~text
Warehouse / client
+ warehouse task ID (actual)
+ warehouse order / delivery item reference
+ handling unit / stock identifier / source bin
+ confirmation business key or message ID
+ operation/action
~~~

**Không bắt buộc mọi hệ thống dùng chính xác bộ khóa trên.** Phải xác định trường idempotency trong ứng dụng RF, middleware, EWM và ERP, rồi kiểm **same message ID + same WT** có được nhận lại như **replay không gây mutation** hay bị chặn theo policy. Không dựa đơn thuần vào thời gian cách nhau vài giây để đoán trùng.

### 9.3. Quy trình chẩn đoán và retry an toàn

1. Ghi **DL-82**, HH-08, batch L8, HU-82, số lượng **25** và mã WT thực (nếu có).
2. Đọc **WT status**: open, in process, confirmed, exception? Kiểm nguồn và đích.
3. Đọc **WO status**, RF log/message ID và delivery GI status.
4. Nếu WT **đã confirmed đúng 25** và hàng đã được chuyển/ghi xuất theo quy trình, chỉ ghi nhận lại kết quả/acknowledge; **không confirm thêm 25**.
5. Nếu trạng thái chưa rõ do timeout, tra chứng từ/stock và backend log trước khi retry. Không bấm tạo WT khác để “chắc chắn”.
6. Nếu hai tác vụ đã thực sự tạo trùng, lập incident và xử lý bằng **cancellation/reversal/exception** được hỗ trợ, có owner và chứng từ tham chiếu; không sửa trực tiếp bảng tồn.

**Expected regression:** một lần hoặc hai lần gửi cùng xác nhận đều dẫn đến **một biến động nghiệp vụ hợp lệ cho 25 chiếc**, không hai biến động; stock cuối của HU-82 là **15 chiếc** khi DL-82 đã PGI xong.

## 10. Return RT-08: kiện riêng và trạng thái có thể bán

### 10.1. Phân biệt return với putback nội bộ

**RT-08** xảy ra **sau khi khách nhận hàng**, trả **5 chiếc từ DL-82**. Đó là **customer return** có đầu vào chứng từ bán/return, không phải một warehouse task đưa hàng từ staging quay lại bin vì sửa lượng trước PGI.

Đề bài nêu:

- Sản phẩm **HH-08**, batch **L8**.
- Nguồn trả: **DL-82**.
- Kiện mới: **HU-RT08**.
- Bin: **A02**.
- Lượng: **5 chiếc**.
- Hàng trả lại được coi là **đủ điều kiện bán** trong ca chính.

### 10.2. Luồng return có kiểm soát

~~~text
Customer return reference RT-08 (against DL-82)
   -> Physical return receipt / inspection as required
   -> Confirm acceptance of 5 HH-08 / batch L8
   -> New HU-RT08
   -> Putaway WT(s) to A02, confirm
   -> Readback HU-RT08 = 5 at A02
   -> ERP/EWM status and credit reference consistent
~~~

Với EWM thật, customer return có thể đi qua **quality inspection area** rồi mới chuyển unrestricted; không xem việc tạo return delivery là hàng đã đạt QC. Trong ca **TM-08**, dữ liệu nói hàng trả **đủ điều kiện bán**; khi triển khai vẫn phải kiểm chứng **stock type, usage decision nếu cần và quy trình return** trước khi hạch toán stock khả dụng.

### 10.3. Không cho tạo lại RT-08

Khi thông điệp **RT-08** bị gửi lặp:

- Phải truy được **original return reference** và mối quan hệ với DL-82.
- Không sinh **HU-RT08 thứ hai** hoặc một HU không định danh, không cộng thêm 5 vào stock.
- Không tạo **phiếu giảm CM-08 thứ hai** nếu lần đầu đã có và trạng thái phù hợp.
- Kiểm số cuối **HU-RT08 = 5**, tồn **A02 = 15 + 5 = 20**, toàn kho **30**.

Nếu có một lần gửi lại nhưng ứng dụng báo duplicate/processed, đó có thể là **negative test PASS** theo chính sách; điều quan trọng là **không có thêm quantity mutation hoặc tài liệu trùng**.

## 11. Các biến thể kho phải thử riêng, không cộng dồn vào ca chính

Tập dữ liệu **thuong-mai** quy định rõ: **“Đặt lại dữ liệu sau mỗi phép thử.”** Vì vậy, ba biến thể dưới đây là **snapshot/test branch riêng**. Không cộng lượng của biến thể tách HU, pick thiếu hay giảm delivery lên số cuối **30** của ca chính.

### 11.1. Biến thể A — HU-82: 35 chiếc đạt, 5 chiếc chờ kiểm

Tại snapshot thử với **HU-82 40 chiếc sau GR-82**, phân loại:

| Phân loại | Lượng | Điều kiện sử dụng |
|---|---:|---|
| HH-08/L8 **đạt/đủ điều kiện** | **35 chiếc** | Có thể xét picking nếu các kiểm soát khác cho phép |
| HH-08/L8 **chờ QM** | **5 chiếc** | **Không lấy** để giao khách khi chưa được duyệt |
| **Tổng vật lý** | **40 chiếc** | Không tự tạo thêm 5 hoặc làm mất 5 |

**Chú ý:** “tách HU-82 thành 35 đạt và 5 chờ kiểm” là yêu cầu phân biệt **stock type/trạng thái** của 40 chiếc. Cấu trúc HU vật lý sau tách phụ thuộc workflow; nếu thật sự tách kiện, cần log HU mới/WT phù hợp, nhưng bài **không cung cấp ID kiện tách** để tự điền.

Nếu có yêu cầu pick **25** từ phần **35 đạt**, về số học đủ **25**, còn **10 đạt + 5 chờ kiểm** trong snapshot này sau khi **25 đã GI**; 5 chờ kiểm **không được tự chuyển sang unrestricted**. Khi branch kết thúc, **khôi phục bản sao dữ liệu** trước ca tiếp theo.

**Negative test:** cố chỉ định 5 hàng đang chờ QM làm phần picking; hệ thống phải chặn hoặc quy trình phải có control phát hiện. Ghi đúng **stock type, WPT, exception và người phê duyệt**, không sửa status bằng quyền cao để làm bài test “đạt”.

### 11.2. Biến thể B — Pick được 23 trên yêu cầu 25

Đề: một outbound yêu cầu **25**, nhân viên chỉ lấy được **23**.

\[
\text{Open pick quantity} =25-23=\mathbf{2\ chiếc}.
\]

| Chỉ tiêu | Giá trị |
|---|---:|
| Outbound request | **25** |
| Lượng thực đã lấy/xác nhận hợp lệ | **23** |
| Lượng còn mở | **2** |
| Lượng có thể coi là đã giao đủ 25 | **Chưa đạt** |

Trong EWM, tùy cách xử lý **short pick/exception code**, hệ thống có thể ghi partial confirmation, giảm lượng giao theo quy trình, tạo WT bổ sung từ bin khác hoặc giữ phần mở. **Đề bài yêu cầu còn 2 mở**, nên **không tự kết thúc DL-82 ở mức 25 hoặc tự chấp thuận short delivery 23**.

Kiểm actual WT confirmation **23**, open quantity **2**, status delivery và WO/WT; nếu tạo WT bổ sung phải trỏ về **đúng yêu cầu còn 2**, không tạo yêu cầu mới 25.

### 11.3. Biến thể C — Đã pick 25 nhưng khách giảm còn 20 trước xuất

Yêu cầu ban đầu **25** được picking đủ; **trước PGI**, khách giảm delivery xuống **20**.

\[
\text{Quantity to put back} =25-20=\mathbf{5\ chiếc}.
\]

**Cách xử lý đúng:** điều chỉnh lượng giao theo quy trình SD/EWM phù hợp, **đưa lại 5 chiếc về A02** bằng WT/exception/putback được phép và ghi trace nguồn; giữ picking thực dùng cho delivery là **20**. Không gọi đây là **RT-08** vì khách **chưa nhận** số 5 này.

**Đối chiếu ở snapshot độc lập** nếu ban đầu HU-82 tại A02 có 40 chiếc và chỉ nhắm phần đó:

~~~text
Source HU-82 initially at A02: 40 chiếc
Picked into staging:           25 chiếc
Put back to A02 before PGI:     5 chiếc
Actually issued after change: 20 chiếc
Remaining from that source:   20 chiếc
~~~

Số **20 còn lại ở nguồn** là hệ quả toán học của snapshot riêng. Không cộng lại **RT-08 5 chiếc** vào biến thể này, vì đây là **5 chiếc putback trước GI**, không phải hàng khách trả sau GI.

### 11.4. Biến thể D — Kiểm kê khi WT còn mở

Trong nhánh kiểm kê riêng, có tác vụ warehouse **chưa xác nhận hoặc đang mở**. Trước khi duyệt một chênh lệch vật lý:

1. Ghi **thời điểm kiểm kê/cut-off** và danh sách WT/WO open, assigned, in process, confirmed gần thời điểm đó.
2. Xác định hàng ở **bin nguồn, staging, bin đích hoặc trên xe đẩy**, không coi một lượng đang di chuyển là “thất thoát”.
3. Theo quy trình kiểm kê của hệ thống, dừng/hoàn tất/kiểm soát các WT liên quan và làm rõ movement trong cut-off.
4. Đối chiếu số đếm, HU, batch, bin, stock type và document history **trước khi** xác nhận chênh lệch.
5. Chỉ xử lý posting difference khi nguyên nhân đã được kiểm và **owner duyệt**.

**Không dùng điều chỉnh tồn kiểm kê để xóa tác vụ đang mở.** Một WT confirmed muộn có thể làm thay đổi số stock sau khi đã đếm; nếu chưa chặn và đối chiếu timing, chênh lệch chỉ là **cut-off mismatch**.

## 12. Giao diện kho thuê ngoài: thời gian thực xuất và thời gian ERP nhận

Trong TM-08, **DL-82 xuất thực ngày 11/06** và **phiếu xuất đến ERP ngày 12/06**, trước RT-08. Bảng giờ nguồn:

| Trường | Giá trị |
|---|---|
| DL-82 actual goods issue/warehouse dispatch time trong tình huống | **11/06/2026 08:30** |
| ERP nhận phiếu xuất | **12/06/2026 07:30** |
| Độ trễ ghi nhận thông điệp | **23 giờ** |
| FO-82 | Chuyến vận tải liên quan DL-82, ngày 11/06 |

\[
\text{Interface receipt delay}
= \text{12/06 07:30} - \text{11/06 08:30}
=\mathbf{23\ giờ}.
\]

**Độ trễ ERP nhận báo cáo không phải thời gian giao hàng trễ với khách.** Dữ liệu giao khách dùng giờ hẹn đã được khách duyệt, còn ở bài WPT ta kiểm **đúng thời điểm warehouse thực xuất, event/transaction ID và posting result**.

Khi ERP nhận chậm:

- Tra **DL-82 + item + actual issue date/time + warehouse reference + message/correlation ID**.
- Xác định liệu ERP **đã có** chứng từ xuất liên quan DL-82 hay chưa.
- Nếu đã có, phản hồi trễ hoặc resend phải được nhận dạng **duplicate**; không tạo GI/WT thứ hai.
- Nếu chưa có, kiểm **queue/interface status** và nguyên nhân, không tự nhập bù một goods issue không có kiểm soát.
- Nếu ảnh hưởng cut-off FI/MM, phân biệt **document date, posting date, entry timestamp** và chính sách kế toán; không tự sửa ngày để báo cáo khớp.

Tính giờ 23 trong bài không bắt buộc dùng chính mốc ấy làm **SAP posting date**: hệ thống có quy tắc posting/tích hợp riêng. Phải lưu **actual movement time** và **ERP receipt time** rõ ràng, rồi xác nhận ngày ghi sổ được phê duyệt.

## 13. Công cụ SAP và quy trình kiểm chứng cấu hình

### 13.1. Các điểm xem thường dùng

| Nhu cầu | Điểm SAP EWM tham khảo nếu có | Nội dung cần lưu |
|---|---|---|
| Monitor stock, WT, WO, HU | **/SCWM/MON – Warehouse Management Monitor** | Warehouse, stock/bin/HU, open/confirmed tasks và lỗi |
| Inbound delivery | **/SCWM/PRDI** hoặc ứng dụng Fiori tương ứng | Inbound item, GR/putaway status, HU reference |
| Outbound delivery | **/SCWM/PRDO** hoặc ứng dụng tương ứng | DL item, pick/GI status, WPT, quantity |
| RF picking/putaway | **/SCWM/RFUI** hoặc thiết bị RF/middleware triển khai | WT/WO ID, confirmation, exception code |
| Product warehouse data | Product master/warehouse product apps theo release | Storage type/putaway/removal indicators, UoM, batch |
| Customizing | **SPRO/IMG EWM** hoặc cấu hình/cloud app phù hợp | WPT determination, storage process, search sequence, WOCR |
| Interface/queue | EWM application log, qRFC/queue monitoring nếu dùng, integration monitor | Message ID, status, event time, replay/retry |
| ERP goods movement | Material document/stock posting display tại ERP/S/4 | PGI, return/GR reference, posting date/amount |

Các điểm trên thay đổi theo release, mô hình **embedded/decentralized EWM**, quyền và Fiori. Không dùng giao dịch maintain để sửa production chỉ vì đang phân tích một WT. **Warehouse monitor** giúp điều tra nhưng nếu EWM/ERP đồng bộ bất đồng bộ thì phải đọc cả **trạng thái ở hệ thống đích**.

### 13.2. Quy trình Functional lab từng bước

**Bước 1 — Xác nhận phạm vi.** Ghi TM01, K01, HH-08, batch L8, thời điểm 04–12/06/2026, đơn vị chiếc, cùng các chứng từ **GR-81, GR-82, DL-81, DL-82, RT-08**. Xác định warehouse number EWM thực tương ứng K01 trên hệ thống kiểm thử.

**Bước 2 — Kiểm warehouse master.** Xem storage type/section/bin, A01/A02, HU management, product data, bin capacity, stock type và batch. Ghi rõ những giá trị **chưa được tình huống cung cấp**.

**Bước 3 — Kiểm WPT determination.** Với inbound, outbound và return, ghi WPT thực, source item và determination rule; không nhập nguyên mã **ZP01/ZK01/ZR01** nếu hệ thống không có hoặc không được phê duyệt.

**Bước 4 — Kiểm putaway.** Tạo/đọc inbound theo dữ liệu, kiểm WT(s) phù hợp đưa **HU-81 60 → A01** và **HU-82 40 → A02**. Xác minh bin/quantity/stock type **sau confirmation**, không đánh dấu complete khi WT còn mở.

**Bước 5 — Kiểm stock removal.** Với DL-81 chọn **50 từ A01/HU-81**; DL-82 chọn **25 từ A02/HU-82** theo yêu cầu bài. Đọc stock removal determination và cảnh báo nếu hệ thống đề xuất nguồn khác.

**Bước 6 — Kiểm WO.** Xác nhận các WT đã được gộp/giao theo WOCR áp dụng, không có nhiệm vụ vượt capacity/resource constraint. Không đặt cứng số WO khi chưa có output thực.

**Bước 7 — RF confirm và GI.** Xác nhận đúng **mỗi lượng một lần**, kiểm staging và PGI separately. Với DL-82 gửi lặp confirmation **25**, tra WT status/message ID và chứng minh stock không bị giảm thêm.

**Bước 8 — Return.** Xử lý **RT-08/5** theo workflow, tạo **HU-RT08**, đưa vào **A02**, kiểm một lần receipt và không sinh credit/stock duplication khi resend.

**Bước 9 — Reconcile.** So EWM stock at HU/bin với ERP IM stock tại đúng thời điểm/kỳ và document flow. Đóng về **A01=10, A02=15+5=20, tổng=30**.

**Bước 10 — Negative tests.** Khôi phục snapshot trước mỗi biến thể: 35 đạt + 5 QM; short pick 23/25; putback 5 trước GI khi giảm delivery; physical inventory khi WT còn open.

**Bước 11 — Giao diện và cut-off.** Đọc event DL-82 **11/06 08:30**, ERP receipt **12/06 07:30**, tham chiếu/business key, retry status và không tạo thêm goods issue.

**Bước 12 — Nghiệm thu.** Lưu config before/after, determination log, WT/WO actual IDs, RF logs, HU/bin stock report, material documents và chữ ký kho/process owner.

## 14. Ma trận kiểm thử WPT – putaway – picking – WO

| ID | Nhóm | Hành động/điều kiện | Expected result |
|---|---|---|---|
| **CFG-01** | WPT | Inbound GR-81/GR-82 | WPT putaway đúng warehouse/request/item |
| **CFG-02** | WPT | Outbound DL-81/DL-82 | WPT picking đúng, không dùng inbound WPT |
| **CFG-03** | WPT | Customer return RT-08 | WPT/procedure return phù hợp, không xử lý như new purchase |
| **CFG-04** | Determination | WPT rule có scope khác | Không ảnh hưởng document ngoài phạm vi |
| **PUT-01** | Putaway | GR-81, HU-81, 60 | WT(s) dẫn tới A01, confirmed, đúng stock |
| **PUT-02** | Putaway | GR-82, HU-82, 40 | WT(s) dẫn tới A02, confirmed, đúng stock |
| **PUT-03** | Bin strategy | Chọn đích không hợp lệ/capacity không đủ | Rule/exception phát hiện, không confirm sai |
| **PCK-01** | Picking | DL-81 lấy 50 | Nguồn A01/HU-81, remaining 10 sau GI |
| **PCK-02** | Picking | DL-82 lấy 25 | Nguồn A02/HU-82, remaining 15 sau GI |
| **PCK-03** | Stock type | Chọn stock QM/blocked trái policy | Bị loại khỏi picking hoặc xử lý ngoại lệ đúng |
| **WO-01** | WOCR | Gom WT theo quy tắc đã cấu hình | Có WO grouping hợp lệ và resource assignment |
| **WO-02** | Status | WO hoàn tất nhưng delivery GI chưa post | Phân biệt status, không tuyên bố đã xuất bán |
| **RF-01** | Duplicate | DL-82 RF confirm 25 được gửi lại | Không xác nhận/khấu trừ 25 lần thứ hai |
| **RF-02** | Timeout | Không nhận được ACK nhưng WT có thể đã confirmed | Readback trước retry, tránh WT mới |
| **RET-01** | Return | RT-08 5, HU-RT08 A02 | Nhận hàng 5 đúng lô/kiện, cập nhật stock |
| **RET-02** | Duplicate | Resend RT-08 cùng ID | Không có thêm HU, receipt, credit memo |
| **INV-01** | Reconciliation | Sau 100 in, 75 out, 5 return | Closing 30, A01 10, A02 15+5 |
| **VAR-01** | Independent branch | Tách HU-82 35 đạt/5 QM | Tổng 40, chỉ 35 eligible |
| **VAR-02** | Independent branch | Chỉ pick được 23/25 | **2 chiếc còn mở**, delivery chưa đủ |
| **VAR-03** | Independent branch | Pick25 rồi giảm20 trước PGI | Putback **5 về A02**, không tạo customer return |
| **VAR-04** | Physical inventory | WT đang mở lúc kiểm kê | Cut-off, task state và quantity được đối chiếu trước difference posting |
| **INT-01** | Interface | DL-82 actual11/06, ERP receive12/06 | Event time và receipt time được tách, delay23h |
| **INT-02** | Retry | ERP đã có GI cho DL-82 nhưng message lại đến | Không có double posting |
| **SEC-01** | Authorization | User không có quyền confirm/modify WPT | Bị chặn đúng authorization; không xem đó là pass của bin strategy |
| **GOV-01** | Governance | Change WPT/strategy | Có baseline, test/retest, approval và regression |

**Mọi test cần expected, actual, user/role, system/client, time, WT/WO ID nếu có, evidence và defect disposition.** Dòng “create WT succeeded” chỉ chứng minh WT được tạo; muốn PASS cuối còn phải xác nhận đúng **source/destination/quantity, HU/batch, stock và document status**.

## 15. Mẫu hồ sơ cấu hình, WT và bằng chứng

### 15.1. Bảng before–after WPT và chiến lược

| Design item | Before/current | After/proposed | Cách xác nhận |
|---|---|---|---|
| WPT inbound HH-08 | **Chưa có dữ liệu nguồn** | Putaway WPT phù hợp GR-81/82 | Xem delivery/WT thực + determination trace |
| Putaway bin determination | **Chưa có dữ liệu nguồn** | HU-81 tới A01, HU-82 tới A02 | WT confirmed + bin/HU stock |
| WPT outbound HH-08 | **Chưa có dữ liệu nguồn** | Picking WPT phù hợp DL-81/82 | Outbound item/WT |
| Stock removal source | **Chưa có dữ liệu nguồn** | DL-81 A01/50; DL-82 A02/25 | Source HU/bin/WT + GI |
| WOCR/queue/resource | **Chưa có dữ liệu nguồn** | Nhóm WT và giao đúng resource | Actual WO/WT relationship |
| Return process | **Chưa có dữ liệu nguồn** | RT-08 vào HU-RT08, A02 | Return, HU and WT confirmation |
| Replay protection | **Chưa có dữ liệu nguồn** | Same RF/RT message không thêm stock mutation | Two-run compare |

Không tự ghi **BEFORE** là “WPT X” vì nguồn **không cung cấp**. Tại QAS thực, phải lấy snapshot **trước khi thay**, chụp và lưu **key warehouse, condition, version, timestamp, user**. Cột **AFTER** phải được đọc lại sau thay đổi, không đánh dấu PASS trên dự định.

### 15.2. Mẫu evidence bundle

~~~text
Context            : thuong-mai / TM-08
Company / warehouse: TM01 / K01
Product / batch    : HH-08 / L8
Time zone          : Asia/Ho_Chi_Minh
Inbound            : GR-81 +60 HU-81 A01; GR-82 +40 HU-82 A02
Outbound           : DL-81 -50 A01; DL-82 -25 A02
Return             : RT-08 +5 HU-RT08 A02
Expected closing   : 10 + 15 + 5 = 30 chiếc

WPT design/actual  : [inbound, picking, return, their determination]
Storage type/bin   : [real K01 mapping, A01/A02 strategy and capacity]
WT IDs             : [read actual task numbers; do not invent]
WO IDs             : [read actual order numbers; do not invent]
RF confirmation IDs: [read actual confirmations/log]
GI/GR documents    : [read ERP/EWM material posting status]
Duplicate message  : [DL-82 actual WT/message ID and replay trace]
Return replay      : [RT-08 return reference and idempotency check]
Interface          : DL-82 actual 11/06 08:30, ERP receive 12/06 07:30
Stock bridge       : [before/after, each bin, HU, stock type]
Exceptions         : [short pick, QC hold, putback, physical count]
Tester / approver  : [role, timestamp, sign-off]
Final verdict      : [PASS/FAIL/BLOCKED with explanation]
~~~

### 15.3. Các nguồn bằng chứng khác nhau

| Evidence | Chứng minh được | Không chứng minh được |
|---|---|---|
| Config WPT/WOCR screenshot | Rule/key hiện hành tại hệ thống đang xem | WT đúng lượng đã tạo/confirm |
| Warehouse monitor WT row | Task, source/dest, status | ERP FI/PGI chắc chắn đã post |
| RF log | Ai/thiết bị nào đã confirm, exception | Không có duplicate trong interface nếu chưa tra correlation |
| HU/bin stock snapshot | Hàng đang ở đâu theo thời điểm | Kỳ FI/MM và customer return credit đã hạch toán đúng |
| Delivery/ERP material document | Goods movement/PGI/return status | Chọn source bin theo strategy chính xác nếu thiếu WT trace |
| Integration log | Message đã gửi/nhận, queue state | Business event không bị xử lý trùng nếu chưa so stock/docs |

## 16. Bài tập thực hành với đáp án

### 16.1. Đề bài theo ca kho TM-08

Một kho **K01** thuộc công ty **TM01** xử lý sản phẩm **HH-08**, batch **L8**, đơn vị **chiếc**. Ngày **04/06**, chứng từ **GR-81** nhận **60 chiếc** vào **HU-81/A01**; ngày **07/06**, **GR-82** nhận **40 chiếc** vào **HU-82/A02**. **DL-81** giao **50 chiếc từ A01**, **DL-82** giao **25 chiếc từ A02**. Khách trả **5 chiếc từ DL-82** theo **RT-08**, tạo **HU-RT08** ở **A02**. Sau khi scanner xác nhận pick 25 cho DL-82, cùng confirmation được gửi lại. Tất cả các mốc trên được coi đã hoàn tất **khi tính tồn cuối**. Mã WPT, WT, WO thực tế không được cung cấp.

**Câu hỏi:**

1. Tính tồn cuối của **HU-81, HU-82, HU-RT08**, từng bin và tổng kho.
2. Cần thiết kế bao nhiêu **nhóm WPT về mặt nghiệp vụ** để phân biệt luồng inbound, outbound và return? Có được kết luận chính xác bao nhiêu WPT/WT/WO SAP đã sinh không?
3. Với yêu cầu **DL-82 25 chiếc**, kể các trường tối thiểu của WT picking và cách kiểm source/destination.
4. Phải làm gì khi scanner gửi **lại** cùng confirmation 25 chiếc? Nếu retry tạo hai lần stock deduction, tồn HU-82 theo phép tính ngây thơ sẽ ra số nào và vì sao sai?
5. Vì sao **WO completed** chưa đủ để tuyên bố hàng đã xuất khỏi ERP?
6. Phân biệt **RT-08** với một nhánh riêng “đã pick 25, khách giảm còn 20 trước GI, trả 5 về A02”.
7. Khi thử riêng tách **40 chiếc HU-82 thành 35 đạt, 5 chờ kiểm**, có được dùng 5 chờ kiểm để giao không? Tổng vật lý thay đổi không?
8. Khi thử riêng pick được **23 trên yêu cầu 25**, bao nhiêu chiếc còn mở?
9. Phiếu xuất thực **DL-82 11/06 08:30** chỉ tới ERP lúc **12/06 07:30**. Độ trễ ghi nhận là bao nhiêu và có được tạo một phiếu xuất mới vì đến muộn không?
10. Nêu **sáu loại bằng chứng** dùng nghiệm thu WPT, putaway, picking WT/WO và anti-duplicate.

<details>
<summary>Đáp án tự đối chiếu</summary>

**1. Tồn cuối:**

\[
\begin{aligned}
\mathrm{HU\mbox{-}81}&:60-50=\mathbf{10},\\
\mathrm{HU\mbox{-}82}&:40-25=\mathbf{15},\\
\mathrm{HU\mbox{-}RT08}&:\mathbf{5},\\
\text{Toàn kho}&=10+15+5=\mathbf{30\ chiếc}.
\end{aligned}
\]

A01 còn **10**, A02 còn **15+5=20**, tổng **30** batch L8.

**2.** Cần phân biệt ít nhất ba **nhóm nghiệp vụ**: **putaway inbound**, **picking outbound**, **return/putaway**. Có thể có thêm quy trình **putback/replenishment** cho nhánh ngoại lệ. Không suy ra chính xác số **mã WPT** hoặc số **WT/WO** SAP tạo từ dữ liệu; chúng phụ thuộc customization, HU/stock type, storage process và WOCR.

**3.** WT cần warehouse, delivery/item **DL-82**, WPT thực, product **HH-08**, batch **L8**, lượng **25 chiếc**, source **A02/HU-82**, destination staging/pick bin thực, stock type, status, WT ID/WO association khi có. Kết quả sau confirm + PGI hợp lệ: HU-82 còn **15**, không lẫn với lúc mới pick mà chưa GI.

**4.** Tra **same WT ID, RF confirmation/message ID, status, source/destination, delivery GI** trước khi retry. Không confirm thêm. Nếu trừ nhầm 25 hai lần từ 40 sẽ được \(40-25-25=\mathbf{-10}\) chiếc tại HU-82, trái điều kiện tồn và yêu cầu chỉ 25; phải xử lý lỗi bằng cơ chế exception/correction được duyệt, không chấp nhận số âm.

**5.** WO completion chỉ cho biết nhóm WT đã hoàn tất theo trạng thái EWM; goods issue/material posting có thể là bước riêng hoặc chưa đồng bộ ERP. Cần **delivery GI status + material document/integration log**.

**6.** **RT-08** là **customer return sau khi xuất/khách nhận**, có HU mới **HU-RT08**, quantity +5 và reference với DL-82. **Putback** là trả 5 từ picking/staging về A02 **trước PGI** khi yêu cầu giảm 25→20, không tạo return/credit của khách.

**7.** Không được lấy **5 chờ kiểm** khi chưa release phù hợp. Vật lý vẫn **35+5=40 chiếc**; nếu pick 25 từ phần 35 hợp lệ, còn 10 đạt +5 chờ kiểm trong snapshot riêng, không cộng vào ca chính.

**8.** \(25-23=\mathbf{2}\) chiếc còn mở; chỉ xử lý tiếp phần 2 theo nghiệp vụ, không tuyên bố đủ 25.

**9.** Từ 11/06 08:30 đến 12/06 07:30 là **23 giờ**. Trước khi replay, tra **DL-82/business key, EWM status, ERP posting và correlation ID**. Đến trễ không đồng nghĩa một nghiệp vụ xuất mới; không tạo GI lần hai.

**10.** Ví dụ: (i) WPT determination và cấu hình before/after đúng warehouse, (ii) storage type/bin search và product control indicator, (iii) inbound/putaway WT confirmed cùng HU/bin, (iv) outbound WT/WO, RF confirmations và picking quantity, (v) delivery/ERP GI/GR documents + stock bridge 10/15/5, (vi) duplicate RF/RT/message ID log; bổ sung **return HU-RT08, physical inventory cut-off, process owner sign-off**.

</details>

## 17. Checklist bàn giao và nghiệm thu cuối

| Hạng mục | Điều kiện PASS |
|---|---|
| Phạm vi dữ liệu | TM01, K01, HH-08, batch L8, đúng nhánh kho TM-08 |
| Warehouse mapping | K01 có warehouse number và ERP assignment xác minh |
| WPT inbound | GR-81/GR-82 đi theo đúng process type và determination |
| WPT outbound | DL-81/DL-82 đi theo picking process phù hợp |
| WPT return | RT-08 có luồng nhận trả được phê duyệt |
| Putaway strategy | HU-81 tới A01 và HU-82 tới A02 theo rule có chứng cứ |
| Stock removal | DL-81 lấy 50 từ A01/HU-81; DL-82 lấy25 từ A02/HU-82 |
| WT lifecycle | WT tạo/confirm đúng source, destination, quantity, stock type |
| WOCR | Các WT được gom/phân công theo rule và resource phù hợp |
| HU/bin/stock | HU-81=10; HU-82=15; HU-RT08=5; total30 |
| Anti-duplicate picking | Scan DL-82 gửi lặp không trừ thêm25 |
| Anti-duplicate return | RT-08 resend không sinh HU/receipt/credit thứ hai |
| Partial pick | Nhánh 23/25 giữ 2 chiếc còn mở |
| Pick reduction | Nhánh 25→20 putback5 trước GI, không làm customer return |
| Quality hold | Nhánh 35 đạt+5 QM không chọn 5 chưa đạt |
| Physical inventory | Open WT được xét theo cut-off trước khi book differences |
| Interface timing | DL-82 actual11/06, ERP receives12/06, delay23h |
| ERP reconciliation | PGI/return document flow và EWM stock khớp đúng thời điểm |
| Test evidence | Có test ID, actual IDs, status/log, expected-vs-actual |
| Business sign-off | Warehouse/process owner duyệt ngoại lệ và kết quả |

## 18. Kết luận và nguồn tra cứu

**Warehouse process type xác định cách xử lý nghiệp vụ; putaway/stock removal strategy quyết định cách tìm vị trí; warehouse task biểu diễn việc phải làm; warehouse order tổ chức nhiều tác vụ để thực hiện.** Người tư vấn phải nối bốn lớp này với **HU, bin, stock type, delivery, RF confirmation và ERP goods movement**. Một WT/WO được tạo hoặc confirmed không đủ để tuyên bố đã xuất kho đúng nếu chưa đối chiếu GI/GR và số tồn.

Với **TM-08**, các mốc **GR-81 +60, GR-82 +40, DL-81 −50, DL-82 −25 và RT-08 +5** cho tồn cuối **30 chiếc HH-08/L8**, phân theo **HU-81/A01: 10**, **HU-82/A02: 15**, **HU-RT08/A02: 5**. Scan DL-82 và RT-08 gửi lặp **không được làm thay đổi số này thêm lần nào**. Các biến thể 35/5 QM, pick 23/25, giảm 25→20 và kiểm kê với WT mở **là test độc lập, phải reset snapshot**, không cộng vào ca chính.

Để đối chiếu theo release SAP đang triển khai, tham khảo **SAP Help Portal** (https://help.sap.com) với các chủ đề: *Extended Warehouse Management (EWM)*, *Warehouse Process Types*, *Warehouse Process Type Determination*, *Putaway Strategies*, *Stock Removal Strategies*, *Warehouse Tasks*, *Warehouse Order Creation Rules*, *Handling Unit Management*, *Warehouse Monitor*, *RF Framework and Task Confirmation*, *Goods Receipt and Goods Issue*, *Returns Processing*, *Physical Inventory in EWM* và *Integration Between EWM and ERP*. Đối với embedded/decentralized EWM và các ứng dụng Fiori hoặc thiết kế riêng, luôn đối chiếu tài liệu phiên bản và rule/role thực tế; **không sử dụng mã giả định của bài như WPT hoặc chứng từ production**.
