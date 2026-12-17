# Dữ liệu MRP trong material master và ảnh hưởng đến đề xuất cung ứng

## 1. Bối cảnh và mục tiêu học tập

Trong SAP, **Material Requirements Planning (MRP)** dùng nhu cầu, tồn kho, nguồn cung dự kiến và các tham số hoạch định để phát hiện thiếu hụt vật tư, tính số lượng cần bổ sung, xác định thời điểm cần có hàng và tạo **đề xuất cung ứng**. Đề xuất này có thể là **planned order** (lệnh kế hoạch), **purchase requisition – PR** (yêu cầu mua hàng) hoặc dòng lịch giao hàng theo thỏa thuận, tùy quy trình và cấu hình.

Với vai trò **SAP_FUNCTIONAL**, người triển khai cần cấu hình và kiểm chứng quy trình nghiệp vụ trên SAP ở các mảng tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đồng thời đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trong bài này, trọng tâm là nối dữ liệu chủ của vật tư với kết quả chạy MRP và chứng từ cung ứng ở PP/MM; chỉ ra điểm liên hệ với SD, kho và FI/CO khi thực hiện các bước tiếp theo.

Sau bài học, người học có thể:

1. Nhận biết các trường MRP quan trọng trong **material master** và cơ chế chúng tác động đến kế hoạch.
2. Giải thích vì sao cùng một thiếu hụt có thể cho ra loại đề xuất, số lượng hoặc ngày cung ứng khác nhau.
3. Đọc kết quả MRP trong **stock/requirements list** và truy ngược về tham số vật tư, nhu cầu và nguồn cung.
4. Thử thay đổi một tham số có kiểm soát ở môi trường đào tạo, so sánh kết quả trước/sau, khoanh vùng nguyên nhân khi kế hoạch bất thường.

**Phạm vi:** cách hiểu nghiệp vụ dùng được cho SAP ERP/ECC và SAP S/4HANA. Tên tab, giao dịch, chức năng MRP Live, cơ chế firming và mức độ hỗ trợ của từng tham số có thể khác theo phiên bản và cấu hình của hệ thống thực tế.

## 2. Material master đứng ở đâu trong chuỗi MRP?

Một bản ghi material master có dữ liệu chung theo vật tư và dữ liệu theo **plant**; trong một số mô hình còn có dữ liệu riêng theo **MRP area**. Vì vậy, không thể chỉ nhìn mã vật tư mà bỏ qua plant/MRP area đang chạy kế hoạch.

~~~mermaid
flowchart TD
    A["Nhu cầu: PIR, đơn bán, dự trữ, nhu cầu phụ thuộc BOM"] --> C["MRP: tính thiếu hụt theo ngày"]
    B["Nguồn cung: tồn kho, PO, lệnh sản xuất, receipt đã có"] --> C
    M["Material master: MRP type, lot size, procurement type, lead time..."] --> C
    K["Cấu hình plant/MRP group, lịch làm việc, MRP area"] --> C
    C --> D["Số lượng và ngày cần bổ sung"]
    D --> E{"Cách cung ứng"}
    E -->|Sản xuất nội bộ| F["Planned order"]
    E -->|Mua ngoài| G["PR hoặc planned order theo loại MRP run"]
    E -->|Scheduling agreement phù hợp| H["Delivery schedule line, nếu được hỗ trợ/cấu hình"]
    F --> I["Production/process order khi chuyển đổi"]
    G --> J["PR → PO theo quy trình mua hàng"]
    H --> L["Nhận hàng / cấp phát / cập nhật tồn kho"]
    I --> L
    J --> L
~~~

**Điểm phân biệt quan trọng:** MRP là bước **đề xuất kế hoạch**. Planned order không tự động cấp phát vật tư, tạo hàng thực tế hoặc ghi bút toán FI. PR cũng chưa phải PO. Bút toán tồn kho/chi phí phát sinh ở các nghiệp vụ thực thi liên quan, chẳng hạn nhập hàng, xuất vật tư, xác nhận sản xuất, hóa đơn, quyết toán lệnh; thời điểm hạch toán tùy quy trình.

## 3. Các nhóm dữ liệu MRP trong material master

Đường truy cập thường gặp: **MM03** để xem, **MM02** để thay đổi material master; chọn đúng mã vật tư, plant, các tab MRP và MRP area nếu dùng. Tên trường sau đây là cách gọi phổ biến trong SAP GUI; ở giao diện Fiori có thể được nhóm khác.

| Nhóm dữ liệu | Trường tiêu biểu | Quyết định của MRP chịu ảnh hưởng |
|---|---|---|
| **MRP 1 – Có hoạch định không?** | MRP type; MRP controller; MRP group | Chọn logic hoạch định; phân công người phụ trách; lấy một số tham số theo nhóm/cấu hình. |
| **MRP 1 – Đặt bao nhiêu?** | Lot-sizing procedure; minimum/maximum/fixed lot size; rounding value/profile; maximum stock level | Quy đổi lượng thiếu thành một hay nhiều đề xuất cung ứng; có thể tạo dư có chủ đích để tuân thủ lô. |
| **MRP 1 – Điểm kích hoạt bổ sung** | Reorder point, khi dùng thủ tục reorder point | Xác định ngưỡng tồn để kích hoạt bổ sung theo logic dựa vào mức tồn. |
| **MRP 2 – Lấy từ đâu?** | Procurement type; special procurement | Phân biệt sản xuất nội bộ, mua ngoài, cả hai hoặc hình thức đặc biệt như chuyển kho/gia công ngoài tùy customizing. |
| **MRP 2 – Cần trước bao lâu?** | In-house production time; planned delivery time; goods receipt processing time; scheduling margin key | Tính ngược các mốc bắt đầu sản xuất, giao hàng, xử lý nhập kho và ngày cần phát hành đề xuất. |
| **MRP 2 – Dự phòng** | Safety stock | Ảnh hưởng lượng tồn cần bảo vệ và cách xác định thiếu hụt theo thủ tục hoạch định. |
| **MRP 3 – Nhu cầu nào được tính?** | Strategy group; consumption mode/periods; availability check; total replenishment lead time | Tác động việc nhu cầu dự báo/PIR và đơn hàng được tiêu thụ, phân đoạn hoặc kiểm tra như thế nào. |
| **MRP 4 – Sản xuất và nhu cầu phụ thuộc** | Production version/BOM selection settings, individual/collective requirements, discontinuation và các chỉ báo liên quan | Ảnh hưởng lựa chọn nguồn sản xuất/cấu trúc BOM và cách truyền nhu cầu xuống thành phần, tùy phiên bản và cấu hình. |
| **Theo MRP area (nếu kích hoạt)** | MRP area segment với các tham số được phép duy trì riêng | Cùng vật tư có thể được hoạch định khác nhau giữa plant MRP area và các area được gán. |

**Không nên suy luận rằng mọi trường đều trực tiếp sinh PR/planned order.** Một số trường chỉ điều khiển cách tính nhu cầu, một số chỉ ảnh hưởng thời gian hoặc lô, còn loại chứng từ thực tế phụ thuộc thêm vào tham số chạy MRP, cấu hình và dữ liệu nguồn cung.

### 3.1. MRP type: hệ thống có lập kế hoạch và lập theo nguyên tắc nào?

Các giá trị chuẩn thường gặp:

| Ví dụ MRP type | Ý nghĩa nghiệp vụ | Hệ quả dễ quan sát |
|---|---|---|
| **PD** | MRP tiêu chuẩn theo nhu cầu | Xem các nhu cầu có ngày, đối chiếu tồn kho/receipt theo thời gian để xác định thiếu hụt. |
| **VB** | Manual reorder point planning | Dựa trên điểm đặt hàng lại do người dùng duy trì; logic kích hoạt khác PD. |
| **VM** | Automatic reorder point planning | Điểm đặt hàng lại được hệ thống tính theo dữ liệu/thiết lập dự báo phù hợp. |
| **ND** | Không lập kế hoạch bằng MRP | Thông thường không tạo đề xuất cung ứng qua lượt chạy MRP tiêu chuẩn cho vật tư này. |

Các mã MRP type có thể được mở rộng bằng customizing. Muốn hiểu một mã lạ, kiểm tra định nghĩa của chính hệ thống; không mặc nhiên gán ý nghĩa của PD/VB cho tất cả mã.

- Với **PD**, nhu cầu bán hàng, PIR, reservations và nhu cầu phụ thuộc có thể dẫn đến đề xuất khi thiếu sau khi đối chiếu receipt/tồn kho.
- Với **reorder point planning**, ngưỡng tồn là tín hiệu cốt lõi. Không nên áp công thức ngắn của PD cho VB/VM, bởi quy tắc tính nhận hàng, tồn hiện tại và ngày cung ứng có thể khác.
- **MRP controller** chủ yếu phục vụ phân công và quản trị danh sách vật tư/ngoại lệ; điền mã người phụ trách khác không tự động đổi mua thành sản xuất.
- **MRP group** có thể tham gia xác định tham số hoạch định, rescheduling hoặc tạo chứng từ theo customizing; cần xem nó cùng plant.

### 3.2. Lot sizing: từ lượng thiếu sang lượng đề xuất

Lượng thiếu ròng và lượng đề xuất không nhất thiết bằng nhau. MRP áp thủ tục lô cùng các ràng buộc về kích thước lô, làm tròn và kỳ hoạch định.

| Thủ tục thường gặp | Cách hiểu | Ví dụ minh họa khi thiếu 50 EA |
|---|---|---|
| **EX – Lot-for-lot** | Bổ sung gần theo đúng nhu cầu ròng của kỳ/tình huống xét | Dự kiến 50 EA nếu không có ràng buộc khác. |
| **FX – Fixed lot size** | Bổ sung bằng các lô có kích thước cố định | Nếu lô cố định 40 EA, cần 2 lô × 40 = 80 EA. |
| **HB – Replenish to maximum stock level** | Mục tiêu bổ sung tới mức tồn tối đa đã cấu hình | Kết quả phụ thuộc mức tối đa, trạng thái tồn/receipt, loại MRP và giới hạn lô. |

Ví dụ, **minimum lot size = 100 EA** có thể khiến lượng đề xuất lớn hơn lượng thiếu 50 EA. **Maximum lot size** có thể tách một nhu cầu lớn thành nhiều đề xuất; **rounding value/profile** có thể làm tròn theo bội số đóng gói (thùng, pallet). Các quy tắc có thứ tự áp dụng và ngoại lệ theo thủ tục cụ thể; cần xác nhận trên MD04 sau khi chạy.

Khi kiểm tra số lượng, luôn so sánh **đơn vị cơ sở của vật tư**, đơn vị trên đề xuất và quy đổi đơn vị, đồng thời kiểm tra hao hụt (scrap), nhu cầu từ BOM và các receipt đã có.

### 3.3. Procurement type: đề xuất mua ngoài hay sản xuất nội bộ?

Trường **Procurement type** thường nằm ở **MRP 2**:

- **E – In-house production:** khi MRP cần bổ sung, thông thường tạo **planned order** để lập kế hoạch sản xuất; planned order có thể được chuyển thành production order hoặc process order theo loại hình sản xuất.
- **F – External procurement:** kết quả có thể là **purchase requisition** hoặc **planned order để chuyển thành PR**, tùy loại lượt chạy và chức năng được hỗ trợ.
- **X – Both procurement types:** cho phép cả hai cơ chế; không thể kết luận hệ thống sẽ chia tỷ lệ mua/sản xuất nếu chưa xem cấu hình, special procurement và các nguồn cung liên quan.

**Special procurement** có thể chỉ định mô hình như gia công ngoài, chuyển kho giữa plant hoặc sản xuất ở plant khác. Giá trị key cụ thể phải tra trong **customizing của hệ thống**, không giả định mọi khách hàng dùng chung một mã key.

**Khác biệt cần nhớ giữa các cách chạy MRP:**

- **Classic MRP**: với mua ngoài, chỉ báo tạo purchase requisition trong tham số chạy có thể quy định tạo PR ngay hoặc tạo planned order trước; kết quả còn phụ thuộc các quy tắc/ngoại lệ của hệ thống.
- **MRP Live (S/4HANA, phần chức năng xử lý bằng MRP Live)**: đối với mua ngoài, SAP mô tả việc tạo **PR trực tiếp**; cách tạo planned order trước để chuyển PR không được hỗ trợ như classic MRP. Với vật tư/chức năng chuyển sang xử lý classic, phải kiểm chứng đường chạy thực tế.
- Trường hợp **scheduling agreement** và source list phù hợp, hệ thống có thể tạo delivery schedule line nếu cách chạy hỗ trợ và bật tạo lịch giao hàng.

Đối với PR/PO, việc xác định nhà cung cấp còn liên quan **source list, quota arrangement, purchasing info record, hợp đồng/scheduling agreement** và logic source determination. Procurement type **F** tự nó không đồng nghĩa rằng MRP đã chọn được nhà cung cấp.

### 3.4. Lead time và ngày cung ứng

MRP vừa tính **bao nhiêu** vừa tính **khi nào**. Các tham số chính:

| Tham số | Thường dùng khi | Ý nghĩa |
|---|---|---|
| **Planned delivery time** | Mua ngoài | Thời gian dự kiến từ đặt mua đến nhận hàng; trong cách tính chuẩn của lịch mua ngoài, đơn vị là **ngày lịch**. |
| **Purchasing processing time** | Mua ngoài | Thời gian xử lý mua hàng trong cấu hình plant; thường tính theo **ngày làm việc**. |
| **Goods receipt processing time** | Mua ngoài hoặc sản xuất | Thời gian từ nhận/xuất hiện thành phẩm đến khi khả dụng; thường tính theo **ngày làm việc**. |
| **In-house production time** | Sản xuất nội bộ | Thời gian sản xuất để xác định ngày bắt đầu/kết thúc cơ bản; có thể tính độc lập hoặc phụ thuộc kích thước lô và dữ liệu định tuyến/công đoạn. |
| **Scheduling margin key** | Lập kế hoạch sản xuất | Áp dụng các khoảng đệm trước/sau sản xuất, opening period theo cấu hình. |

Minh họa: vật tư mua ngoài cần **khả dụng vào 30/06/2027**, có **goods receipt processing time = 2 ngày làm việc**, **planned delivery time = 5 ngày lịch** và **purchasing processing time = 1 ngày làm việc**. Hệ thống phải xếp ngày nhận hàng trước ngày khả dụng để dành 2 ngày xử lý, rồi tính ngược 5 ngày lịch để tìm mốc đặt hàng/đề xuất, thêm thời gian xử lý mua hàng. Ngày thực tế phụ thuộc **factory calendar, ngày nghỉ, cấu hình lịch và cách chạy**; không thể chỉ trừ ba con số như cùng một loại ngày.

Khi ngày bắt đầu tính ngược đã nằm trong quá khứ, kết quả có thể hiển thị ngoại lệ hoặc dùng lịch xuôi tùy cấu hình. **Ngày trong planned order/PR là kế hoạch**, chưa phải cam kết năng lực sản xuất hoặc lịch giao của nhà cung cấp.

### 3.5. Safety stock, reorder point và chiến lược nhu cầu

Ba khái niệm dễ bị lẫn:

1. **Safety stock:** lượng tồn dự phòng cần bảo vệ, ảnh hưởng kết quả thiếu hụt theo phương thức MRP và cấu hình liên quan. Không đồng nhất với reorder point.
2. **Reorder point:** ngưỡng kích hoạt tái bổ sung của các MRP type tương ứng; không phải một lượng PR cố định.
3. **Maximum stock level:** mức mục tiêu dùng trong các thủ tục bổ sung đến tối đa, không mặc nhiên là mức trần cho mọi thuật toán MRP.

Trong **MRP 3**, **strategy group** và tham số **consumption** có thể quyết định cách nhu cầu bán hàng tiêu thụ **planned independent requirements (PIR)**. Chẳng hạn một quy trình make-to-stock dùng chiến lược và quy tắc consumption phù hợp có thể tránh cộng trùng phần dự báo đã được đơn bán thực tế thay thế. Nếu thiếu cấu hình consumption thích hợp, nhu cầu có thể bị tính lớn hơn mong đợi. Mô hình **make-to-order** còn có thể tách nhu cầu/tồn theo phân đoạn đơn bán, nên không được cộng cơ học mọi tồn chung để tính lượng thiếu.

Đối với sản xuất nhiều cấp, **BOM** biến lượng planned order thành **dependent requirements** cho linh kiện; quy tắc chọn BOM/production version, scrap, base quantity và đơn vị sẽ tác động lượng cần mua ở cấp dưới. Material master của thành phẩm và của từng linh kiện đều cần được kiểm tra.

### 3.6. Plant, MRP area và các yếu tố bên ngoài material master

Kết quả còn phụ thuộc:

- **Plant và MRP area đang chạy:** cùng một mã vật tư có thể có tham số riêng cho area đã được gán. Không được tự cộng tồn của hai area nếu hệ thống đang hoạch định tách biệt.
- **Stock segment và loại tồn:** không phải mọi tồn vật lý đều được MRP coi là khả dụng. Kiểm tra trạng thái kho, tồn chất lượng/blocked, special stock, storage-location/MRP-area planning, các yếu tố phân đoạn.
- **Nhu cầu/receipt:** PIR, sales order, reservations, dependent requirements, purchase order, production order, PR, planned order, lịch giao hàng, ngày nhận, lượng chưa hoàn thành và chỉ báo firming.
- **Planning file, planning horizon, tham số run:** vật tư không được chọn vào lượt **net change planning** có thể không được hoạch định lại, dù người dùng đang mong kết quả đổi.
- **Customizing:** MRP type, nhóm MRP, tham số tạo PR, rescheduling horizon, ngày làm việc, nguồn cung và hỗ trợ của classic/MRP Live.

Vì thế, việc nhìn riêng một trường trong MM03 hiếm khi đủ để giải thích toàn bộ một đề xuất.

## 4. Cách đọc logic tạo đề xuất cung ứng

Để phân tích một dòng PR/planned order, lần lượt trả lời bốn câu hỏi:

**Bước 1 – MRP có hoạch định vật tư không?** Kiểm tra MRP type, plant/MRP area, phạm vi lượt chạy, planning file và trạng thái dữ liệu. Với **ND**, việc không có đề xuất có thể là hành vi đúng.

**Bước 2 – Thiếu từ ngày nào và bao nhiêu?** Lần theo nhu cầu đến hạn; trừ tồn/receipt được tính ở đúng ngày. Receipt đến **sau** nhu cầu không tương đương receipt đã sẵn sàng trước ngày cần, dù tổng hai phía có thể cân bằng. Xem các receipt đã firmed và đề xuất rescheduling.

**Bước 3 – Quy tắc lô biến lượng thiếu ra sao?** Kiểm tra EX/FX/HB, minimum, maximum, rounding, scrap, phân đoạn đơn hàng và kỳ gộp nhu cầu. Lượng đề xuất lớn hơn lượng thiếu chưa chắc là lỗi.

**Bước 4 – Đề xuất là gì và được xếp vào ngày nào?** Kiểm tra procurement type, special procurement, classic/MRP Live, creation indicators, lead time, lịch nhà máy và source determination. Sau đó so với ngày/loại chứng từ trên MD04.

Một công thức **minh họa đơn giản** cho một kỳ với PD, một phân đoạn tồn, không có ngoại lệ:

~~~text
Lượng khả dụng trước nhu cầu
    = Tồn kho được MRP chấp nhận + Receipt khả dụng đúng hạn

Thiếu hụt để giữ mức dự phòng
    ≈ max(0, Nhu cầu đến hạn + Safety stock mục tiêu
             - Lượng khả dụng trước nhu cầu)

Lượng đề xuất = lượng thiếu hụt sau khi áp quy tắc lot sizing,
                làm tròn, kích thước lô và các điều kiện kế hoạch.
~~~

Đây là **mô hình học tập**, không phải công thức thay thế thuật toán MRP của SAP. Với reorder point, dynamic safety stock, phân đoạn riêng, nhiều mốc ngày, rescheduling hoặc receipt bị hạn chế, cần đọc chuỗi stock/requirements thực tế thay vì áp một công thức tổng.

## 5. Tình huống nghiệp vụ: thiếu 50 EA nhưng đề xuất có thể khác nhau

**Dữ liệu giả định, độc lập với dữ liệu sản xuất của doanh nghiệp:**

| Thuộc tính | Giá trị |
|---|---|
| Material / Plant | **RM-PP-002 / VN01** |
| Đơn vị cơ sở | **EA** |
| Ngày cần vật tư | **30/06/2027** |
| Unrestricted-use stock được tính vào MRP | **80 EA** |
| PO receipt đã có, khả dụng trước hạn | **20 EA** |
| Nhu cầu phụ thuộc từ lệnh kế hoạch sản xuất | **120 EA** |
| Safety stock | **30 EA** |
| MRP type / Lot size | **PD / EX** |
| Procurement type | **F – External** |
| Giả định khác | Chỉ một plant/MRP area, không có receipt/requirement khác, không có firming hay làm tròn, không tồn bị loại trừ. |

### 5.1. Kịch bản gốc: PD + EX + F

Tính theo giả định trên:

~~~text
Nguồn cung đúng hạn = 80 + 20               = 100 EA
Nhu cầu cần phục vụ                        = 120 EA
Tồn dự phòng cần giữ                       =  30 EA
Thiếu hụt kế hoạch = 120 + 30 - 100        =  50 EA
Lot size EX, không có giới hạn khác        →  50 EA đề xuất
Tồn cuối kỳ sau bổ sung = 100 + 50 - 120    =  30 EA
~~~

Nếu phần vật tư mua ngoài được xử lý bằng **MRP Live** phù hợp, dự kiến thấy **PR 50 EA**. Nếu dùng **classic MRP**, có thể thấy **PR 50 EA** hoặc **planned order 50 EA** để chuyển PR theo tham số chạy. Đây là hai khả năng của quy trình, không phải lỗi “cùng dữ liệu nhưng SAP tính ngẫu nhiên”.

Khi mở **MD04**, cần kiểm tra đủ các dòng: tồn đầu kỳ, PO nhận đúng hạn, dependent requirement, đề xuất mới và running available quantity. Đối chiếu theo **ngày**, đặc biệt nếu ngày PO được cập nhật lại sau ngày cần vật tư.

### 5.2. Đổi một tham số: lot size EX → FX, fixed lot = 40 EA

Giữ nguyên mọi dữ liệu khác. Thiếu hụt kinh tế vẫn là **50 EA**, nhưng FX buộc cung ứng theo lô **40 EA**:

~~~text
Số lô tối thiểu = ceil(50 / 40) = 2 lô
Tổng lượng đề xuất = 2 × 40   = 80 EA
Tồn cuối kỳ sau bổ sung       = 80 + 20 + 80 - 120 = 60 EA
Phần lớn hơn mức safety stock = 60 - 30 = 30 EA
~~~

Đây là ví dụ có chủ đích về **dư tồn do chính sách lô**. Hãy kiểm tra liệu hệ thống tạo hai đề xuất 40 EA hay một biểu diễn khác theo thủ tục và cấu hình trong hệ thống cụ thể; mục tiêu kiểm chứng là **tổng lượng bổ sung 80 EA** theo giả định.

### 5.3. Đổi một tham số khác: procurement F → E

Khôi phục **EX**, giữ nhu cầu và lượng thiếu **50 EA**, giả sử vật tư này thực sự có thể sản xuất nội bộ và dữ liệu sản xuất cần thiết đã đủ. Khi **procurement type = E**, kết quả hoạch định dự kiến là **planned order 50 EA** thay vì một PR mua ngoài. MRP có thể tiếp tục triển khai BOM để tạo nhu cầu cho các linh kiện. Planned order chỉ chuyển thành lệnh sản xuất khi nghiệp vụ PP thực hiện bước chuyển đổi phù hợp.

Không đổi procurement type của nguyên liệu thực tế chỉ để ép ra một loại chứng từ mong muốn; tình huống này dùng cho môi trường học tập hoặc đánh giá thiết kế quy trình.

### 5.4. Đổi ngày receipt hoặc lead time

Nếu **PO 20 EA** chuyển sang một ngày **sau 30/06/2027**, tại ngày cần hàng sẽ chỉ còn nguồn cung đúng hạn **80 EA**. Khi chưa có quyết định reschedule PO, thiếu hụt theo phép tính đơn giản tăng từ **50 lên 70 EA**:

~~~text
120 EA nhu cầu + 30 EA safety - 80 EA nguồn cung đúng hạn = 70 EA
~~~

Trong hệ thống thực tế, MRP có thể đưa **exception message đề nghị kéo PO về sớm** theo rescheduling horizon và cấu hình. Vì vậy, phải kiểm tra receipt muộn có được MRP gợi ý điều chỉnh hay không trước khi kết luận bắt buộc tạo thêm 70 EA. Thay đổi planned delivery time không làm thay đổi số thiếu của ví dụ, nhưng có thể khiến ngày phát hành PR hoặc ngày bắt đầu kế hoạch bị đẩy sớm hơn và phát sinh ngoại lệ về thời hạn.

### 5.5. So sánh tác động của từng thay đổi

| Thay đổi duy nhất | Lượng thiếu tính theo giả định | Kết quả dự kiến | Nguyên nhân |
|---|---:|---|---|
 PD + EX + F, receipt 20 EA đúng hạn | 50 EA | 50 EA bổ sung, PR hoặc planned order theo cách chạy | Thiếu ròng và lô đúng lượng. |
 EX → FX 40 EA | 50 EA | Tổng 80 EA theo hai lô cố định | Chính sách kích thước lô. |
 F → E, giữ EX | 50 EA | Planned order sản xuất 50 EA | Phương thức cung ứng nội bộ. |
 PO 20 EA đến muộn, giữ EX + F | 70 EA trước rescheduling | Có thể cần 70 EA đúng hạn hoặc xuất hiện đề nghị dời PO | Thời điểm receipt không phủ đúng nhu cầu. |
 Planned delivery time tăng, giữ các dữ kiện lượng | 50 EA | Lượng cơ bản không đổi; ngày phát hành sớm hơn | Tính ngược lead time. |

**Ranh giới kiểm chứng:** đây là các thử nghiệm độc lập; **không cộng** chồng lượng bổ sung của năm dòng thành một kế hoạch duy nhất.

## 6. Từ MRP đến chứng từ thực tế: chuỗi đối chiếu PP–MM–SD–kho–FI/CO

Để giải thích một đề xuất, cần theo được quan hệ trước/sau chứng từ:

| Giai đoạn | Dữ liệu cần tìm | Câu hỏi kiểm chứng |
|---|---|---|
| **Nguồn nhu cầu** | PIR, sales order từ SD, reservation, dependent requirement từ BOM | Nhu cầu xuất phát từ đâu? Có bị nhân đôi vì consumption hoặc BOM không? Ngày cần hàng là ngày nào? |
| **Hoạch định PP-MRP** | Material master, MRP area, planned order/PR, MD04/MD05, exception message | Vì sao thiếu, vì sao lượng/loại/ngày đề xuất là như vậy? |
| **Mua hàng MM** | PR, source of supply, PO hoặc scheduling agreement | PR đã được chuyển PO chưa? Nhà cung cấp, ngày giao và lượng mở là gì? |
| **Sản xuất PP** | BOM, production version, production/process order, component reservations | Planned order đã chuyển lệnh chưa? Lượng thành phẩm/linh kiện có khớp BOM và scrap không? |
| **Kho và logistics** | Goods receipt, goods issue, stock type, movement documents | Hàng đã thực nhập/xuất chưa? Có đúng plant/storage location, loại tồn, đơn vị và thời điểm không? |
| **FI/CO** | Bút toán từ nghiệp vụ nhập/xuất, hóa đơn, chi phí và settlement theo cấu hình | Có bút toán thực tế chưa? Chênh lệch nằm ở dữ liệu kế hoạch hay ở nghiệp vụ hạch toán? |

Ví dụ: một PR sinh từ MRP không xuất hiện dưới dạng PO vì bộ phận mua hàng chưa chuyển đổi là trạng thái quy trình hợp lệ. Một planned order được tạo hôm nay cũng không phải bằng chứng hàng đã sản xuất hoặc tồn đã tăng. Để điều tra sai lệch kế hoạch–thực tế, phải gắn **document number, material, plant, ngày, số lượng, UoM và trạng thái** qua từng bước.

## 7. Quy trình kiểm chứng trên SAP

Thực hiện ở **hệ thống đào tạo/QA** hoặc dưới quy trình thay đổi đã được phê duyệt. Giữ bản ghi kết quả trước/sau khi thay đổi tham số để có thể truy nguyên.

1. **Xác nhận đối tượng:** ghi material, plant, MRP area, đơn vị cơ sở, thời điểm chạy và phiên bản SAP/cơ chế MRP đang sử dụng.
2. **Xem material master:** dùng **MM03** (hoặc app tương đương), ghi MRP type, MRP controller/group, lot size và giới hạn lô, procurement/special procurement, safety stock, reorder point, các lead time, strategy group. Nếu có MRP area segment, xem dữ liệu của đúng area.
3. **Đối chiếu nguồn nhu cầu:** kiểm tra PIR, sales order, reservation, BOM và dependent requirements liên quan. Xác nhận số lượng, ngày, phân đoạn/tồn riêng và việc tiêu thụ dự báo.
4. **Đối chiếu nguồn cung/tồn:** xem tồn khả dụng, open PO, production order, firmed receipt, stock type và ngày MRP availability. Phân biệt receipt đã cam kết với đề xuất còn có thể thay đổi.
5. **Đọc MD04:** mở **Stock/Requirements List** để thấy bức tranh cập nhật của vật tư theo ngày; đối chiếu từng requirement/receipt và dòng ngoại lệ. **MD05** là MRP list tại thời điểm chạy, nếu hệ thống tạo/lưu danh sách đó; nó không nhất thiết giống MD04 khi dữ liệu đã thay đổi sau run.
6. **Chạy MRP theo quyền hạn/phạm vi:** trong môi trường phù hợp có thể dùng **MD03** (một vật tư/một cấp), **MD02** (một vật tư/nhiều cấp) hoặc **MD01N** (MRP Live, S/4HANA, theo phạm vi chức năng) và ghi rõ tham số chạy. Các lựa chọn giao dịch có thể khác ở môi trường Fiori hoặc bản SAP cụ thể.
7. **So kết quả trước/sau:** xác định có đề xuất mới không, loại chứng từ, tổng lượng, số lô, ngày availability/start/release, exception messages và các đơn đã firmed. Với PR, có thể xem trong giao dịch **ME53N**; planned order thường xem bằng **MD13**, nếu các giao dịch được cấp quyền và hỗ trợ.
8. **Truy chứng từ bước sau:** nếu PR đã chuyển PO, đối chiếu trong quy trình MM; nếu planned order đã chuyển production order, đối chiếu trong PP. Chỉ khi có goods movement/hóa đơn thực tế mới tiếp tục đối chiếu bút toán liên quan trong FI/CO.

**Mẫu biên bản kiểm chứng ngắn:**

| Mục | Trước thay đổi | Sau thay đổi |
|---|---|---|
| Material / plant / MRP area | ... | ... |
| Tham số được đổi | Ví dụ EX | Ví dụ FX 40 EA |
| Run type, thời điểm, tham số tạo PR | ... | ... |
| Nhu cầu đến hạn, receipt đúng hạn, safety stock | ... | ... |
| Loại đề xuất / số chứng từ | ... | ... |
| Tổng số lượng đề xuất và số lô | ... | ... |
| Ngày available / ngày phát hành / ngoại lệ | ... | ... |
| Kết luận và bằng chứng từ MD04 | ... | ... |

Chỉ so sánh khi **các điều kiện còn lại được giữ nhất quán**: nếu người dùng khác tạo PO hoặc thay đổi sales order giữa hai lượt, không được quy toàn bộ khác biệt cho field vừa sửa.

## 8. Chẩn đoán những kết quả MRP “không như mong đợi”

| Triệu chứng | Giả thuyết cần kiểm tra | Dấu hiệu/bước phân biệt |
|---|---|---|
| Không có đề xuất dù người dùng nói thiếu hàng | MRP type ND; chọn sai plant/MRP area; vật tư không được run chọn; đã có receipt bao phủ; nhu cầu không MRP-relevant | Xem MM03, run scope/planning file, toàn bộ dòng MD04 theo ngày. |
| Có PR trong khi người dùng chờ planned order | Procurement F; MRP Live; classic creation indicator; special procurement | Kiểm tra cơ chế chạy và loại đề xuất được SAP hỗ trợ; không suy từ mỗi field F. |
| Có planned order nhưng không thành lệnh sản xuất | Chưa chuyển đổi; thiếu dữ liệu production version/BOM/routing hoặc quy trình chưa duyệt | Xem trạng thái/chức năng chuyển đổi, quy trình PP và dữ liệu sản xuất. |
| Số lượng đề xuất cao hơn thiếu hụt thủ công | FX/HB, min lot, rounding, scrap, safety stock, nguồn nhu cầu cộng trùng | Dựng phép tính theo ngày, xem lô cố định/bội số, BOM và consumption. |
| Đề xuất ngày quá sớm hoặc quá muộn | Planned delivery/in-house production time, GR processing time, purchasing processing, factory calendar, lịch sản xuất | Kiểm tra loại ngày lịch/ngày làm việc và mốc backward/forward scheduling. |
| MRP muốn mua thêm dù tổng PO tương lai rất lớn | PO về trễ; receipt không tính vào đúng ngày/area/segment; rescheduling horizon | So ngày receipt với ngày requirement và exception message kéo sớm. |
| Xuất hiện thông báo dời hoặc hủy receipt | Firmed receipt đến sớm, muộn hoặc không còn nhu cầu; rescheduling settings | Đọc exception và tình trạng firming trước khi tạo thêm chứng từ. |
| Đơn bán và PIR làm nhu cầu tăng bất thường | Strategy group, consumption mode/period hoặc requirement type chưa phù hợp | Kiểm tra PIR đã bị tiêu thụ bởi sales order chưa, đối chiếu từng requirement trong MD04. |
| Linh kiện thiếu khác xa BOM tưởng tượng | BOM version, production version, base quantity, component scrap, UoM, hiệu lực BOM | Truy từ planned order thành phẩm xuống dependent requirement và phiên bản BOM thực tế. |
| Hai kho/đơn vị cùng mã vật tư ra kế hoạch khác nhau | MRP area, special stock, loại tồn không khả dụng, quy tắc storage location | So đúng plant/area/stock segment, không gộp tồn cơ học. |

Không nên “sửa cho ra số đẹp” bằng cách tăng safety stock, đổi procurement type hoặc tạo PR thủ công trước khi xác định **nguyên nhân gốc**. Một thao tác che thiếu hụt ở cấp vật tư có thể gây tồn dư, mua trùng hoặc sai kế hoạch ở cấp BOM và các kỳ tiếp theo.

## 9. Bài thực hành tự kiểm tra

Một nhà máy muốn mua vật tư **RM-B** (đơn vị **EA**) bằng **MRP type PD, procurement type F**. Trong cùng một MRP area, tại ngày cần hàng có tồn khả dụng **45 EA**, PO được dự kiến nhận đúng hạn **15 EA**, nhu cầu **90 EA**, safety stock **10 EA**. Giả sử không có yếu tố khác ảnh hưởng tính thiếu hụt, không có receipt muộn hoặc firming, không hao hụt, không hạn chế phân đoạn.

**Yêu cầu:**

1. Với lot sizing **EX**, tính lượng cần bổ sung để giữ safety stock.
2. Nếu thay EX bằng **FX, fixed lot size = 30 EA**, tính tổng lượng đề xuất và tồn cuối kỳ dự kiến.
3. Nêu loại chứng từ có thể xuất hiện trong **classic MRP** và trong **MRP Live** đối với procurement F.
4. Giả sử PO 15 EA dời sang sau ngày cần hàng: nêu số thiếu theo phép tính đơn giản **trước khi xem xét rescheduling** và công cụ cần dùng để kiểm chứng tình huống.

### Gợi ý tự đối chiếu

- Nguồn cung đúng hạn: **45 + 15 = 60 EA**; thiếu hụt mục tiêu: **90 + 10 - 60 = 40 EA**.
- Với **EX**: đề xuất **40 EA**, tồn cuối kỳ = **60 + 40 - 90 = 10 EA**.
- Với **FX 30 EA**: cần **2 lô × 30 = 60 EA**; tồn cuối kỳ = **60 + 60 - 90 = 30 EA**.
- Với procurement **F**: classic MRP có thể tạo PR hoặc planned order rồi chuyển PR tùy tham số; phần xử lý của **MRP Live** tạo PR trực tiếp.
- PO 15 EA đến muộn: nguồn cung đúng hạn còn **45 EA**, lượng thiếu sơ bộ **90 + 10 - 45 = 55 EA**. Trong **MD04**, kiểm tra ngày receipt và exception/rescheduling trước khi chốt lượng đề xuất.

**Câu hỏi mở:** Nếu nhà máy muốn giảm số lần mua hàng nhưng tránh dư tồn quá nhiều, nên đánh giá kết hợp những trường nào? Gợi ý: lot-sizing procedure, fixed/minimum/maximum lot size, rounding, chu kỳ nhu cầu và lead time; đánh giá theo chi phí tồn kho, chi phí đặt hàng và mức phục vụ, không chỉ theo số lượng PR.

## 10. Ghi nhớ khi làm SAP Functional

- **MRP type** định hình **khi nào và theo nguyên tắc nào** phải hoạch định; **lot sizing** định hình **bao nhiêu**; **procurement type/special procurement** định hình **cung ứng bằng cách nào**; **lead time và lịch** định hình **mốc thời gian**.
- Một yêu cầu kinh doanh “cần mua 50 EA” chưa chứng minh SAP sai khi đề xuất 80 EA: trước hết đọc **FX/minimum lot/rounding** và dữ liệu demand/safety stock.
- Luôn đối chiếu theo **material + plant + MRP area + ngày + đơn vị + chứng từ**. Trùng mã vật tư chưa đồng nghĩa trùng phạm vi hoạch định.
- Phân biệt **đề xuất MRP** với **PR/PO/lệnh sản xuất đã xử lý**, và phân biệt dữ liệu kế hoạch với **goods movement/bút toán FI/CO** phát sinh sau đó.
- Khi nghiên cứu kết quả của SAP, hãy ghi rõ **classic MRP hay MRP Live**, phiên bản và cấu hình. Hai cơ chế có khác biệt có chủ đích về loại đề xuất mua ngoài.

## Tài liệu tham khảo

1. SAP Help Portal – [Net Requirements Calculation for MRP](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/fe39e10a9a864a8f8dc9537704f0fa13/46abce5314894208e10000000a174cb4.html): các nguồn nhu cầu, receipt và tính thiếu hụt theo ngày.
2. SAP Help Portal – [Determining the Procurement Proposal](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/fe39e10a9a864a8f8dc9537704f0fa13/7cbbb853dcfcb44ce10000000a174cb4.html): planned order, PR và điều kiện tạo theo cách cung ứng.
3. SAP Help Portal – [MRP Live: Incompatible Changes](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/fe39e10a9a864a8f8dc9537704f0fa13/1d4ee5514ec5c90ae10000000a44176d.html): lưu ý về việc MRP Live tạo PR cho mua ngoài.
4. SAP Help Portal – [Scheduling for External Procurement](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/fe39e10a9a864a8f8dc9537704f0fa13/e007b953495bb44ce10000000a174cb4.html): planned delivery, purchasing processing và goods receipt processing time.
5. SAP Help Portal – [Static Lot-Sizing Procedures – The Basics](https://help.sap.com/docs/SUPPORT_CONTENT/mrp/3138697918.html): ví dụ EX, fixed lot, bổ sung tới tồn tối đa.
6. SAP Help Portal – [MRP Area Segments in the Material Master](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/fe39e10a9a864a8f8dc9537704f0fa13/6c7ac053f89eb64ce10000000a174cb4.html): lập kế hoạch riêng theo MRP area.

> **Lưu ý phiên bản:** Các nguồn giải thích hành vi SAP chuẩn để học và đặt giả thuyết. Cần xác minh lại trên release, customizing và dữ liệu thực tế trước khi kết luận hoặc điều chỉnh quy trình nghiệp vụ.
