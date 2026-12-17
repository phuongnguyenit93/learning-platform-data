# Ánh xạ warehouse cùng đơn vị tổ chức và điểm tích hợp phù hợp

## 1. Mục tiêu bài học và vấn đề nghiệp vụ

Trong **đối chiếu tồn kho SAP**, câu hỏi “tồn kho ở warehouse nào?” chưa đủ để quyết định nên lấy số từ **Inventory Management (IM)**, **Warehouse Management (WM)** hay **Extended Warehouse Management (EWM)**. Tồn tại ít nhất hai góc nhìn:

- **IM** quản lý số lượng tồn theo các chiều tổ chức và trạng thái hàng: material, plant, storage location, batch/stock type và các phân đoạn đặc biệt khi áp dụng. Những biến động có hiệu lực kế toán kho thường được ghi bằng **material document**.
- **WM/EWM** quản lý nơi hàng đang nằm và các bước thực thi trong kho: warehouse number, storage type, storage section, storage bin, quant/stock item, warehouse task, handling unit và trạng thái xử lý. Một dịch chuyển bin nội bộ có thể không thay đổi tổng tồn IM.

Nếu ánh xạ sai **plant – storage location – warehouse number**, cùng một lượng hàng có thể xuất hiện ở hai báo cáo nhưng bị cộng hai lần, hoặc tồn kho “thiếu” vì báo cáo đã bỏ quên khu nhận hàng, khu kiểm tra chất lượng hay hàng đang chờ xuất. Sự khác biệt giữa **đơn vị tổ chức** và **điểm tích hợp** cũng quyết định nơi tìm lỗi khi một nghiệp vụ đã hoàn tất trong kho nhưng chưa được phản ánh ở IM.

Bài học thuộc phạm vi **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán liên phân hệ để phát hiện sai lệch. Trọng tâm là thiết kế và kiểm chứng **mapping tổ chức kho**, xác định **điểm giao tiếp IM–WM/EWM với MM, SD, PP, QM** và lập đối chiếu tồn kho có bằng chứng.

Sau bài này, người học có thể:

1. Phân biệt **company code, plant, storage location, warehouse number, storage type và storage bin**; giải thích chiều nào được sử dụng để tổng hợp tồn.
2. Lập bảng ánh xạ có khóa **hệ thống/client, plant, storage location, warehouse** và hiệu lực, không suy mapping chỉ từ tên kho ngoài đời.
3. Chọn điểm tích hợp đúng cho nhập mua, xuất bán, cấp phát sản xuất, chuyển kho, QM và kiểm kê; xác định chứng từ nguồn và điều kiện coi giao dịch là hoàn tất.
4. Đối chiếu số liệu IM với WM/EWM theo **vật tư, phân đoạn, trạng thái hàng, đơn vị tính, thời điểm chốt**; tránh trùng lượng do bin, delivery hoặc chứng từ chuyển kho chưa hoàn tất.
5. Khoanh vùng sai lệch do cấu hình, chuyển đổi trạng thái tồn, giao tiếp bất đồng bộ, tính thời điểm hoặc nghiệp vụ thực tế.

> **Nguyên tắc kiểm soát:** cùng một kho vật lý có thể được biểu diễn qua nhiều đơn vị SAP, và cùng một warehouse number có thể phục vụ nhiều storage location. **Tên “kho A” không phải khóa đối chiếu đáng tin cậy.**

## 2. Từ cấu trúc tổ chức tài chính đến vị trí vật lý

### 2.1. Các cấp quản lý và chức năng

| Đối tượng SAP | Ý nghĩa | Ví dụ minh họa | Vai trò khi đối chiếu |
| --- | --- | --- | --- |
| **Client / SAP system / logical system** | Phạm vi dữ liệu và hệ thống giao dịch, đặc biệt khi EWM tách hệ thống | S/4 client 100 và EWM client 200 | Phân biệt hai khóa trùng tên ở các hệ thống |
| **Company code** | Đơn vị kế toán lập báo cáo tài chính | C100 | Gắn plant với pháp nhân; đối chiếu giá trị/ghi sổ |
| **Plant** | Đơn vị tổ chức phục vụ quản lý vật tư, kế hoạch/cung ứng và tồn kho | 1100 | Chiều cơ bản của material/stock; liên kết company code |
| **Storage location (SLoc)** | Nơi quản lý lượng tồn IM trong plant | 0001 – thành phẩm; 0002 – nguyên liệu | Chìa khóa quan trọng để tổng hợp số IM |
| **Warehouse number** | Đơn vị quản lý kho trong WM hoặc EWM; có thể quản nhiều vị trí lưu trữ của ERP | W001 hoặc E001 | Mối nối giữa tổ chức IM và vận hành kho |
| **Storage type / section / bin** | Chi tiết khu/kệ/ô trong WM/EWM | 001 / A / A-01-01 | Vị trí tác nghiệp; dùng cộng lên tổng theo warehouse |
| **Quant / EWM stock item** | Lượng hàng theo material và các thuộc tính tồn tại vị trí, trạng thái, batch/HU... | FG-100, batch B01, bin A-01-01 | Đơn vị chi tiết để kiểm thực tế và tìm chênh lệch |

**Plant thường được gán cho một company code** trong hệ thống ERP; cách quản lý định giá vật tư có thể theo **plant hoặc company code** tùy thiết lập valuation level. **Warehouse number và storage bin không phải cấp định giá tồn kho thay thế plant/company code.** Không so sánh trực tiếp số tiền ở sổ cái với tổng lượng bin nếu thiếu phép chuyển đơn vị và giá trị đúng phạm vi.

Một **storage location** là đối tượng IM; nó không nhất thiết trùng một tòa nhà hoặc một khu kệ thực tế. Doanh nghiệp có thể phân biệt nguyên liệu/thành phẩm, hàng EWM-managed và non-EWM-managed hoặc loại quy trình bằng storage location. Ngược lại, warehouse number cũng là một **mã tổ chức logic**, chưa đủ để định nghĩa địa chỉ kho vật lý.

### 2.2. Sơ đồ quan hệ và giới hạn diễn giải

```mermaid
flowchart TD
    C["Company code C100"] --> P["Plant 1100"]
    P --> S1["Storage location 0001<br/>thành phẩm"]
    P --> S2["Storage location 0002<br/>nguyên liệu"]
    S1 --> M1["Ánh xạ được cấu hình"]
    S2 --> M2["Ánh xạ được cấu hình"]
    M1 --> W["Warehouse number E001<br/>EWM / WM theo phạm vi thiết kế"]
    M2 --> W
    W --> T1["Storage type: lưu trữ"]
    W --> T2["Storage type: staging / nhận hàng"]
    W --> T3["Storage type: khu kiểm tra"]
    T1 --> B1["Storage bin / stock / HU"]
    T2 --> B2["Storage bin / stock / HU"]
    T3 --> B3["Storage bin / stock / HU"]
```

Sơ đồ chỉ minh họa **một warehouse quản lý nhiều storage location**. Trong **classic SAP WM**, việc gán warehouse number với tổ hợp **plant + storage location** là điểm cốt lõi để bật WM cho storage location đó. Với **SAP EWM**, cần xem thêm mô hình tích hợp EWM-managed storage location, warehouse number, business system và các đối tượng liên quan tới stock type/availability group. **Không sao chép nguyên xi quy tắc customizing của WM sang EWM.**

Những quan hệ phải xác minh theo thiết kế thực tế:

- Một **plant** có thể có nhiều storage location, một số quản lý bằng WM/EWM và một số chỉ quản lý ở IM.
- Trong cấu hình WM/EWM phù hợp, **một warehouse number** có thể phục vụ nhiều plant/storage-location combination. Đừng cộng toàn bộ warehouse rồi so với **một** storage location.
- Một **storage location** được kết nối với phạm vi warehouse theo cấu hình; không tự gán hàng từ một SLoc sang hai warehouse chỉ vì hàng di chuyển giữa hai nhà kho ngoài đời.
- Trong **decentralized EWM**, mã ERP plant/storage location và kho EWM cần được nối qua business system/organizational mapping và cơ chế trao đổi chứng từ. Trong **embedded EWM**, cùng hệ thống S/4HANA nhưng vẫn phải đối chiếu lớp IM và lớp vận hành EWM theo từng nghiệp vụ.
- Với sản phẩm dùng **batch, special stock, stock owner/entitled-to-dispose**, việc gán warehouse đúng mới chỉ xác định một phần khóa; vẫn có thể đếm sai nếu gộp tồn của những chủ sở hữu khác nhau.

## 3. Phân biệt IM, classic WM, Stock Room Management và EWM

| Tiêu chí | Inventory Management (IM) | Classic WM / các khả năng Stock Room Management | Extended Warehouse Management (EWM) |
| --- | --- | --- | --- |
| Trọng tâm | Số lượng theo tổ chức, loại tồn và chứng từ vật tư | Bin, quant, transfer requirement/order, vận hành kho dạng WM | Warehouse task/order, HU, resource, warehouse process, warehouse stock |
| Cấp vị trí | Plant + storage location; thông thường không chi tiết tới bin | Warehouse number → storage type/section/bin | Warehouse number → storage type/section/bin, HU và stock attributes |
| Chứng từ nổi bật | Material document, goods movement; tồn kho IM | Transfer order và các đối tượng WM theo cấu hình | Inbound/outbound delivery, warehouse task/order, posting change và các đối tượng EWM |
| Chuyển bin | Không phải giao dịch chuyển bin của IM | Thường dùng transfer order | Thường dùng warehouse task |
| Điểm đối chiếu | Tổng lượng theo stock type, plant/SLoc và phân đoạn | Tổng quant trong phạm vi location tương ứng + interim storage | Warehouse stock sau lọc đúng stock category/availability, owner, entitled và map ERP |
| Điểm rủi ro | Sai movement/posting date/stock type | TO chưa xác nhận, interim storage, quant chưa di chuyển | Queue/interface, status WT/delivery, stock category, HU/owner, EWM GR/GI |

**Classic WM** và **EWM** có các mô hình dữ liệu và customizing khác nhau. “Stock Room Management” trong những bản S/4HANA có thể hỗ trợ phạm vi nghiệp vụ được định nghĩa riêng; không được coi mọi tính năng classic WM đều có sẵn. Khi khảo sát dự án, xác nhận **sản phẩm, release, mô hình embedded/decentralized và phạm vi chức năng thực sự được kích hoạt** trước khi chọn bước cấu hình hay giao dịch.

Dù công cụ vận hành khác nhau, phép đối chiếu cần trả lời chung: **chứng từ nào làm biến động tồn IM, chứng từ nào chỉ di chuyển hàng trong kho, và khi nào hai phía đã đạt trạng thái đủ điều kiện để chụp cùng một mốc tồn?**

## 4. Thiết kế bảng ánh xạ warehouse với tổ chức SAP

### 4.1. Bảng mapping tối thiểu để vận hành

Một bảng ánh xạ phục vụ đối chiếu phải ghi **cả khóa nguồn và khóa đích** cùng chiều thời gian:

| Nhóm | Thuộc tính bắt buộc hoặc cần xác minh | Tác dụng |
| --- | --- | --- |
| Định danh hệ thống | ERP system, client, logical system; EWM system/client nếu tách | Tránh trùng mã kho giữa hai hệ thống |
| Cơ cấu tổ chức ERP | Company code, plant, storage location, hiệu lực từ/đến | Chốt phạm vi chịu trách nhiệm và tổng IM |
| Tổ chức kho | WM/EWM indicator, warehouse number, physical site nếu có | Quy định kho chi tiết phục vụ location |
| Phân đoạn hàng | Stock type/category mapping, batch, special stock/owner/entitled khi áp dụng | Bảo đảm so lượng cùng tính khả dụng/quyền sở hữu |
| Điểm tích hợp | Mô hình embedded/decentralized, interface/message, source/target business system | Tìm nguyên nhân khi tài liệu hai bên lệch |
| Chính sách phạm vi | Khu staging/interim, QI/blocked, stock in transit, hàng đang giao/nhận | Quy tắc bao gồm hoặc loại khỏi snapshot |
| Quản trị | Ngày áp dụng, người sở hữu mapping, tài liệu cấu hình, phiên bản | Truy xuất đúng cấu hình tại ngày phát sinh |

**Không dùng khóa duy nhất bằng warehouse number.** Khóa hữu ích thường là **source system + plant + storage location + thời gian hiệu lực**, sau đó nối warehouse system/number và phân đoạn stock. Tùy mô hình tích hợp, cần thêm **availability group, stock type determination và entitled-to-dispose** để ánh xạ EWM với phạm vi IM.

### 4.2. Ví dụ ánh xạ có chủ đích

Ví dụ giả định: ERP **S4P/client 100**, company code **C100**, plant **1100**. Kho EWM **E001** quản lý cả storage location thành phẩm và nguyên liệu của plant này.

| ERP system | Company code | Plant | SLoc | Phạm vi nghiệp vụ | Warehouse system / no. | Phạm vi kiểm kê |
| --- | --- | --- | --- | --- | --- | --- |
| S4P/100 | C100 | 1100 | 0001 | Thành phẩm | EWM1 / E001 | Hàng FG, staging và khu chờ xuất thuộc 0001 |
| S4P/100 | C100 | 1100 | 0002 | Nguyên liệu | EWM1 / E001 | Hàng RM, khu nhận và cấp phát thuộc 0002 |
| S4P/100 | C100 | 1100 | 0090 | Tồn phụ trợ chỉ theo IM | Không gán EWM | Chỉ đối chiếu từ lớp IM; **không** ghép ngẫu nhiên với E001 |

Đây là ví dụ mô hình **có thể được cấu hình**, không phải bản ghi customizing thực tế. Khi cộng stock E001 phải phân tách **0001** và **0002**, nếu không có thể mang nguyên liệu vào báo cáo thành phẩm. Nếu EWM dùng availability group/stock type khác với mã SLoc gốc, cần áp dụng quy tắc mapping đã xác nhận thay vì tìm một trường LGORT giống hệt trong mọi dòng EWM.

### 4.3. Bốn kiểu lỗi mapping phổ biến

1. **Gộp hai SLoc thành một kho mà không giữ source dimension:** dữ liệu warehouse E001 gồm 0001 và 0002 bị SUM rồi so với 0001. Kết quả là lệch tăng giả.
2. **Đọc hai warehouse numbers như hai kho vật lý không trùng:** một site được chia thành hai warehouse vì quy trình, báo cáo lại chỉ chọn một.
3. **Dùng tên kho thay cho mã tổ chức:** tên “Main Warehouse” trùng giữa hai plant/client hoặc đã đổi theo thời gian.
4. **Đổi mapping giữa kỳ:** hàng phát sinh khi SLoc còn thuộc warehouse cũ nhưng báo cáo lịch sử áp dụng cấu hình hiện tại, tạo chênh lệch không có thật.

Để kiểm soát, version hóa ánh xạ theo ngày hiệu lực, lưu ví dụ chứng từ đúng và thử **một vật tư trên từng cặp plant/SLoc** trước khi mở rộng toàn bộ kho.

## 5. Chọn đúng điểm tích hợp theo luồng nghiệp vụ

```mermaid
flowchart LR
    MM["MM / Procurement<br/>PO, inbound"] --> IN["Inbound / GR<br/>WM hoặc EWM"]
    IN --> W["Kho thực thi<br/>bins, HU, tasks"]
    W --> OUT["Picking / packing / PGI"]
    OUT --> SD["SD / Sales<br/>outbound delivery"]
    PP["PP / Manufacturing<br/>lệnh sản xuất"] <--> W
    QM["QM / Quality<br/>lot, UD, posting"] <--> W
    W <--> IM["ERP IM<br/>plant, SLoc, stock type<br/>material document"]
    IM --> FI["FI / Valuation<br/>ghi nhận giá trị khi áp dụng"]
```

Mũi tên thể hiện **điểm cần đối chiếu chứng từ**, không quy định hệ thống nào luôn phát lệnh trước. Ví dụ goods receipt có thể được khởi tạo từ IM hoặc từ EWM theo triển khai; giao tiếp có thể đồng bộ hoặc bất đồng bộ.

| Luồng | Chứng từ/sự kiện tác nghiệp | Điểm làm thay đổi tồn IM cần kiểm | Những bước **không tự làm** thay đổi tổng IM |
| --- | --- | --- | --- |
| **Mua hàng (MM)** | PO/ASN, inbound delivery, goods receipt, putaway | GR có hiệu lực và material document tương ứng (ví dụ 101 theo ngữ cảnh phù hợp) | Tạo PO, tạo inbound delivery, putaway từ GR zone sang bin lưu trữ |
| **Bán hàng (SD)** | Sales order, outbound delivery, picking, packing, goods issue | PGI có hiệu lực và material document theo quy trình | Tạo sales order/delivery, pick/pack hoặc chuyển từ bin sang staging |
| **Sản xuất (PP)** | Production order, staging đến PSA, cấp nguyên liệu, GR thành phẩm | Goods issue/consumption cho lệnh (thường 261) và GR thành phẩm (thường 101), nếu được post | Chuyển bin nội bộ để staging khi chưa có goods issue/consumption |
| **Chuyển kho** | Stock transfer order, transfer posting, warehouse movement | Movement/posting change có hiệu lực làm thay đổi SLoc/plant/stock type nếu nghiệp vụ yêu cầu | Chuyển giữa hai bin trong cùng stock segment, cùng phạm vi IM |
| **Quản lý chất lượng (QM)** | Inspection lot, results, usage decision, stock posting | Chuyển giữa QI, unrestricted, blocked hoặc scrap khi post được ghi nhận | Chỉ tạo lot, ghi kết quả, hoặc UD mà chưa có stock posting phù hợp |
| **Kiểm kê** | Count, difference handling, điều chỉnh được phê duyệt | Material document của chênh lệch đã post về IM theo thiết kế | Ghi số đếm trên hệ thống kho nhưng chưa được điều chỉnh IM |

Đặc biệt:

- Trong WM, **transfer order (TO) được tạo/xác nhận** là bằng chứng tác nghiệp kho; **material document** mới xác nhận biến động ở cấp IM khi nghiệp vụ phát sinh sự kiện IM. Những vị trí **interim storage** vẫn có thể chứa lượng cần tính vào số kho.
- Trong EWM, **warehouse task (WT) đã xác nhận** có thể chỉ là chuyển bin. Cần xem **warehouse delivery, goods movement/posting change và trạng thái giao tiếp ERP** để kết luận hàng đã được nhập/xuất trên IM.
- Với mô hình **decentralized EWM**, việc post bên kho và phản ánh về ERP có thể đi qua **queue/qRFC hoặc interface được dự án thiết kế**. Một message ở trạng thái lỗi/chờ chưa chứng minh đã được ghi sổ ERP; phải kiểm số chứng từ đích và trạng thái hoàn thành.
- Với **embedded EWM**, không vì chung nền S/4HANA mà mặc định bỏ được bước đối chiếu; vẫn cần phân biệt document flow IM, EWM stock và task/delivery status.
- Với **stock transfer**, hàng “đã xuất ở kho nguồn” có thể còn thuộc **stock in transit** trước khi kho đích nhận. Hai mốc phải được so với mô hình sở hữu/ghi nhận chuyển giao, không cộng cùng một lượng vừa ở transit vừa ở bin đích.

### 5.1. Phân biệt điểm tích hợp với điểm thao tác

**Điểm tích hợp** là mốc khiến dữ liệu/quan hệ liên hệ giữa MM, SD, PP, QM, IM và warehouse được tạo hoặc thay đổi theo quy trình. Ví dụ:

- PO → inbound delivery mang tham chiếu PO; xác nhận GR sinh movement có hiệu lực.
- Outbound delivery → picking confirmation; PGI sinh biến động tồn và có thể kéo theo bút toán kế toán.
- Production order → staging; goods issue 261 ghi nhận tiêu hao, không đồng nhất với xe nâng vừa đưa hàng đến production supply area.
- Inspection lot → usage decision; stock posting cập nhật loại tồn khi được phép.
- Warehouse physical inventory → inventory difference → điều chỉnh IM có phê duyệt.

**Điểm thao tác** như “warehouse task confirmed” là dữ liệu quan trọng để tìm hàng thực tế, nhưng nếu chưa đến mốc tích hợp thì thường **chưa đủ** để nói tồn IM phải thay đổi. Khi thiết kế quy trình đối chiếu, ghi **mốc nào là nguồn sự thật** cho từng trạng thái, cùng điều kiện hoàn thành và chứng từ đối ứng.

## 6. Quy trình tạo và kiểm chứng mapping ở dự án SAP

### Bước 1 — Chốt phạm vi, hệ thống và chủ sở hữu

Xác định SAP landscape: ECC + WM, S/4HANA với các chức năng kho dạng WM, embedded EWM hay decentralized EWM. Ghi system/client, plant, company code, SLoc, warehouse number và kho vật lý thực tế. Chốt ai chịu trách nhiệm nghiệp vụ ở **MM-IM**, ai ở **WM/EWM**, ai theo dõi **FI**, **QM** và tích hợp.

Làm rõ vật tư nào phải được quản lý ở cấp bin, vật tư nào chỉ IM, có batch/HU/serial hay special stock, và warehouse có quản nhiều plant/SLoc hay không.

### Bước 2 — Xác nhận quan hệ tổ chức trong customizing/master

Ở phần ERP, đối chiếu gán **plant → company code**, các **storage locations thuộc plant**, tình trạng WM/EWM-managed của từng storage location và quyền sử dụng stock type. Với WM, kiểm tra quan hệ gán warehouse number với **plant + storage location** trong cấu hình Enterprise Structure/Logistics Execution phù hợp.

Với EWM, xác minh **ERP plant/SLoc → EWM warehouse number** qua thiết lập tích hợp đúng phiên bản và mapping **business system/availability group/stock types** theo mô hình triển khai; kiểm owner/entitled-to-dispose nếu quy trình dùng. Hệ thống có thể dùng giao dịch/cấu hình hoặc ứng dụng riêng của release; dùng tài liệu customizing đã được dự án chấp thuận làm bằng chứng, không phỏng đoán quan hệ từ tên menu SPRO.

### Bước 3 — Kiểm tra stock categories và điều kiện cộng số

Dựng ma trận trạng thái, ghi rõ:

| Mục cần chuẩn hóa | ERP IM | Warehouse WM/EWM | Điều kiện đối chiếu |
| --- | --- | --- | --- |
| Hàng dùng được | Unrestricted-use stock | Stock type/category tương ứng | Đúng plant/SLoc, material, batch, owner và hiệu lực |
| Hàng chờ chất lượng | Quality inspection stock | Stock category/QI tương ứng | Không cộng vào unrestricted để kết luận ATP |
| Hàng bị chặn | Blocked stock | Stock category/block tương ứng | Không lẫn blocked với quantity có physical bin |
| Hàng đặt riêng | Special stock (customer/order/project/consignment...) | Owner/entitled, stock segment và stock type theo hệ thống | Không nhập chung với tồn sở hữu của công ty |
| Hàng đang chuyển | Stock in transit/stock in transfer theo luồng | Goods issue/receipt và staging/in-transit references | Định nghĩa bên nào đang ghi nhận trước/sau mốc chuyển giao |
| Hàng ở staging/interim | Vẫn có thể thuộc lượng IM đã post | Bin staging hoặc interim storage/quant | Tính vào tổng nếu vẫn thuộc đúng stock segment |

Ở đây tên stock type của EWM **không nhất thiết giống** ký hiệu ở IM. Cần bảng chuyển đổi có duyệt và dùng mapping đó khi đối chiếu. **Availability** (có thể pick/ATP) và **book stock** (số tồn ghi nhận) cũng khác nhau: một lượng đã được reserve/pick có thể vẫn nằm trong tổng book stock trước PGI.

### Bước 4 — Xác minh sự kiện của từng luồng bằng chứng từ

Lấy một trường hợp kiểm thử cho **inbound, outbound, chuyển bin, chuyển SLoc, kiểm tra QM và cấp phát sản xuất** thuộc phạm vi dự án. Với mỗi trường hợp, ghi:

1. Tổ hợp material/plant/SLoc/warehouse trước và sau, UoM và stock category.
2. Chứng từ nguồn (PO, delivery, production order, inspection lot...) cùng item.
3. Material document, posting date, movement type và bút toán liên quan nếu có.
4. Warehouse task/transfer order, delivery status, bin/HU và timestamp.
5. Interface ID, queue/message status và chứng từ hệ thống nhận trong kiến trúc phân tán.

Chỉ xác nhận mapping đạt khi **có thể truy từ chứng từ ERP sang đối tượng warehouse và ngược lại** mà không ghép theo tên hoặc số lượng trùng ngẫu nhiên.

### Bước 5 — Chốt phép đối chiếu và xử lý ngoại lệ

Thiết lập mốc chụp tồn (cut-off), múi giờ và **posting time/status** thống nhất. So số liệu ở cấp chi tiết đủ phân biệt trạng thái/segment; sau đó cộng lên storage location, plant và warehouse bằng **cặp mapping có hiệu lực tại thời điểm đó**.

Nếu thấy lệch, phân nhóm: **sai mapping**, **thiếu stock type/bin**, **tồn đang ở interim/staging**, **chưa đồng bộ ERP–EWM**, **open putaway/picking chưa đến mốc IM**, **movement đã đảo**, **batch/UoM khác** hay **kiểm kê/điều chỉnh chưa post**.

Không giải quyết bằng cách sửa trực tiếp một bên cho số bằng nhau. Xác định **chứng từ nghiệp vụ còn thiếu hoặc sai**, khôi phục/điều chỉnh theo quyền và quy trình kiểm soát thay đổi, sau đó chạy lại báo cáo cùng phạm vi.

## 7. Phương pháp đối chiếu số lượng và giá trị

### 7.1. Khóa đối chiếu và đại lượng

Một **khóa đối chiếu tối thiểu** thường gồm:

```text
ERP system/client + plant + storage location
+ material + base unit of measure
+ stock type/category
+ batch (nếu quản lý)
+ special stock/owner/entitled/stock segment (nếu có)
+ cut-off timestamp / kỳ ghi sổ
+ mapping version
```

**Warehouse number** là chiều nối sang lớp kho. **Storage type/bin/HU** cần để cộng toàn bộ stock của một segment warehouse **một lần**. Một HU chứa nhiều dòng hàng hoặc một vật tư xuất hiện ở nhiều bin không tạo thêm một quyền sở hữu tồn kho.

Với các giao dịch cùng kỳ và cùng phạm vi, phép kiểm cơ bản:

**Tồn cuối IM = tồn đầu IM + nhập đã post − xuất đã post ± chuyển loại/chuyển kho/điều chỉnh đã có hiệu lực.**

Đối chiếu hai hệ thống tại cùng cut-off:

**Chênh lệch lượng = IM book quantity − warehouse book quantity đã quy đổi và ánh xạ cùng phạm vi.**

Khi tính tồn tổng theo warehouse và SLoc, phải **tránh double count** stock in transit, staging và quantities được hiển thị nhiều lần trên báo cáo quan hệ delivery → WT → bin. Chỉ SUM ở một cấp ghi nhận **stock item/quant duy nhất**, sau đó phân tổ theo trạng thái; delivery open quantity là **yêu cầu thực hiện**, không mặc nhiên là tồn kho bổ sung.

**Lượng và giá trị khác nhau:** FI/MM có thể định giá theo plant hoặc company code, moving average/standard price và các cơ chế khác. Đối chiếu **giá trị** phải dựa trên chứng từ kế toán/valuation scope và xử lý exchange rate/price difference; **không nhân bừa tổng bin với một giá đơn vị lấy từ kho khác**. Các dịch chuyển bin thuần túy thường không phát sinh bút toán giá trị tồn kho.

### 7.2. Các trạng thái dễ bị cộng sai

- **Bin staging / interim storage:** có thể là hàng đã ghi IM nhưng chưa putaway hoặc đã pick nhưng chưa PGI; thường **vẫn** thuộc kho ghi sổ.
- **Quality inspection / blocked:** hàng có mặt vật lý nhưng không cùng nhóm unrestricted, nên khác nhau giữa báo cáo “tổng tồn vật lý” và “khả dụng để bán”.
- **Sales order/project/consignment stock:** có thể ở cùng warehouse nhưng khác đối tượng sở hữu/được quyền sử dụng.
- **Stock in transit:** phải xét mốc GI/GR và cơ chế lập bút toán giữa plant/SLoc; không coi là bin stock đích khi chưa nhận.
- **Open warehouse task/transfer order:** liên quan location và operational status; tùy cách truy xuất có thể phản ánh lượng tại bin nguồn, đích hoặc planned movement. Không lấy open WT quantity cộng vào on-hand.
- **Đảo nghiệp vụ:** goods issue reversal, GR reversal hoặc cancellation phải được net-off theo chứng từ đối ứng; không chỉ nhìn event nguyên thủy.

### 7.3. Cách làm báo cáo kỹ thuật an toàn

Ưu tiên **ứng dụng đã được dự án phê duyệt** và khả năng drilldown:

- **MMBE**, stock overview và các ứng dụng quản lý tồn kho S/4HANA để kiểm vật tư/plant/SLoc/stock type.
- **MB52** hoặc báo cáo IM tương đương để tổng hợp số theo plant/SLoc; chú ý tiêu chí chọn, ngày và phân đoạn stock.
- **Material documents** và ứng dụng hiển thị lịch sử goods movements để xác định posting, reversal, quantity, movement type. Trong ECC thường thấy MKPF/MSEG; S/4HANA dùng mô hình dữ liệu MATDOC và các lớp tương thích phù hợp.
- **Classic WM**: đối chiếu warehouse/quant/bin và transfer orders qua các giao dịch hoặc báo cáo WM được cấp quyền; các bảng như LQUA chỉ để định hướng khi kiểm kỹ thuật, không thay thế việc hiểu interim storage và stock category.
- **EWM**: **/SCWM/MON** hoặc các ứng dụng theo dõi kho tương ứng để đọc stock, bins, warehouse tasks, delivery và exceptions; kiểm queue/interface bằng công cụ giám sát được cấu hình cho cảnh quan hệ thống.

Một truy vấn trực tiếp bảng dữ liệu không phải phương pháp chuẩn chung cho mọi release; cần hiểu phạm vi stock, thời điểm và trạng thái document. Khi xuất báo cáo, giữ **khóa định danh và số chứng từ gốc**, không chỉ xuất một cột tổng số lượng.

## 8. Ví dụ thực hành: cùng warehouse, nhiều SLoc và chênh lệch do bộ lọc

### 8.1. Dữ kiện của tình huống mô phỏng

Doanh nghiệp có **ERP S4P/client 100**, company code **C100**, plant **1100**. Storage location **0001** là thành phẩm được quản lý tại **EWM1/E001**; storage location **0002** là nguyên liệu, cũng tại E001 nhưng **không thuộc số liệu thành phẩm cần đối chiếu**. Vật tư **FG-100**, batch **B26**, đơn vị cơ sở **PC**, thuộc stock của công ty; không có special stock và không có movement khác trước mốc chốt **T0**.

IM ở **1100/0001**, material FG-100, batch B26:

| Stock type IM | Quantity (PC) |
| --- | ---: |
| Unrestricted-use | 100 |
| Quality inspection | 20 |
| Blocked | 0 |
| **Tổng book stock phạm vi bài** | **120** |

EWM tại E001 với stock type đã ánh xạ về đúng **1100/0001**, FG-100/B26:

| Khu/bin EWM | Stock category quy đổi | Quantity (PC) | Trạng thái |
| --- | --- | ---: | --- |
| A-01 | Unrestricted | 60 | Bin lưu trữ |
| A-02 | Unrestricted | 25 | Bin lưu trữ |
| ST-01 | Unrestricted | 15 | Staging, chưa PGI |
| Q-01 | Quality inspection | 20 | Khu chờ chất lượng |
| **Tổng stock item thuộc 0001** | | **120** | |

Giả định các item ở staging và khu chất lượng được tính vào **book stock** của cùng SLoc theo mô hình đã duyệt; không có HU/quants bị đếm lặp.

### 8.2. Đối chiếu tại T0

Nếu báo cáo EWM chỉ lấy các bin **A-01 và A-02**, kết quả là **85 PC**. So trực tiếp với tổng IM **120 PC** tạo một “chênh lệch” **35 PC**. Nhưng nguồn chênh lệch là **bỏ 15 PC ở staging và 20 PC ở quality inspection**:

```text
IM 1100/0001, FG-100/B26:
  Unrestricted                     100 PC
  Quality inspection               20 PC
  Tổng                              120 PC

EWM E001, thuộc 1100/0001, FG-100/B26:
  Unrestricted A-01                  60 PC
  Unrestricted A-02                  25 PC
  Unrestricted ST-01                 15 PC
  Quality inspection Q-01            20 PC
  Tổng                              120 PC

Chênh lệch sau khi đủ phạm vi:
  IM book - EWM book = 120 - 120 =    0 PC
```

Đối chiếu theo **từng stock category**: IM unrestricted **100** so với EWM unrestricted **60 + 25 + 15 = 100**; IM QI **20** so với EWM QI **20**. Đây là số **khớp**, dù các bin bên trong kho có thể tiếp tục di chuyển.

Giả sử nhân viên chuyển **10 PC** từ A-01 sang ST-01 bằng warehouse task nội bộ, không có posting change về IM: sau task, A-01 còn **50**, ST-01 tăng lên **25**, tổng EWM unrestricted vẫn **100**, IM unrestricted vẫn **100**. **Warehouse task nội bộ không phải lý do ghi xuất hàng khỏi IM**.

### 8.3. Biến thể có chênh lệch giao tiếp thực sự

Trong **mô hình decentralized EWM có bước hạch toán bất đồng bộ** của ví dụ, giả sử tại thời điểm **T1** kho đã post goods issue hợp lệ **6 PC** từ staging, lượng EWM unrestricted giảm từ **100** xuống **94**, nhưng message cập nhật ERP **đang lỗi/chờ** nên **ERP IM chưa post PGI**. EWM khi đó có **94 unrestricted + 20 QI = 114 PC**, còn ERP vẫn **100 unrestricted + 20 QI = 120 PC**.

**IM − EWM = 120 − 114 = 6 PC**. Cần kiểm **outbound delivery/item, EWM goods issue, interface message/queue, ERP material document và thời điểm cut-off**. Nếu kiểm chứng được ERP chưa ghi sổ vì message lỗi, nhóm tích hợp phải xử lý nguyên nhân và reprocess theo quy trình, tránh tạo thủ công một goods issue thứ hai.

Khi ERP PGI được post đúng **6 PC**, IM unrestricted còn **94**, QI **20**, tổng **114**; chênh lệch bằng **0** nếu không có giao dịch khác. Đây là **kịch bản mô phỏng đặc thù kiến trúc bất đồng bộ**; trình tự thời điểm ghi nhận có thể khác ở hệ thống thực. Nếu hai snapshot không cùng cut-off hoặc event chưa hoàn tất trong cả hai hệ thống, phải đánh dấu là **timing/interface difference** thay vì tuyên bố mất hàng vật lý.

## 9. Điều tra sai lệch theo dấu vết chứng từ

Một quy trình điều tra hiệu quả có thể đi từ tổng xuống item theo thứ tự:

1. **Chốt ảnh chụp cùng thời điểm:** hệ thống, client, timezone, posting date, transaction status và lần cập nhật dữ liệu/queue gần nhất.
2. **Xác minh mapping tổ chức:** company code, plant, SLoc và warehouse, thời gian hiệu lực; có SLoc không EWM-managed bị kéo vào không?
3. **Chuẩn hóa đơn vị và phân đoạn:** material/UoM, batch, stock type, special stock, owner/entitled; tách QI/blocked/unrestricted.
4. **Tính tổng EWM/WM từ stock item/quant:** bao gồm bin staging/interim phù hợp, không SUM cả open WT và cùng lượng on-hand.
5. **Lần theo movement:** material document, inbound/outbound delivery, TO/WT, goods issue/receipt, reversal, QM posting.
6. **Kiểm hệ thống tích hợp:** lỗi/chờ queue, không có chứng từ đích, sai mapping và thời điểm hoàn tất; đặc biệt EWM phân tán.
7. **Phân loại và xử lý có kiểm soát:** sửa dữ liệu chủ/cấu hình qua change process hoặc sửa chứng từ/messaging theo quyền; chạy lại phép đối chiếu để chứng minh đã khép lệch.

| Dấu hiệu | Nguyên nhân cần ưu tiên kiểm | Bằng chứng |
| --- | --- | --- |
| IM một SLoc thấp hơn tổng EWM warehouse | Warehouse chứa nhiều SLoc/plant, filter mapping thiếu | Warehouse stock phân theo ERP organizational stock, mapping version |
| IM 120, EWM 85 nhưng hàng vẫn thấy đủ trong kho | Bỏ staging/QI/interim hoặc lọc stock type sai | Bin/stock-category detail và số liệu sau điều chỉnh filter |
| IM còn 120, EWM chỉ 114 sau PGI | ERP posting chưa thành công hoặc lệch cut-off | EWM GI, outbound item, queue, ERP material document |
| EWM có hai HU, báo cáo nhân đôi stock | Join HU → WT → bin/stock item dạng 1-n | Unique stock item key, reconciliation trước/sau join |
| Số theo batch không khớp, tổng vật tư lại khớp | Batch split, chuyển batch, ghi nhầm batch hoặc lọc batch sai | Batch ở material doc và EWM stock detail |
| Warehouse task đã confirmed, IM không giảm | Chỉ chuyển bin/pick/stage; PGI chưa post | WT type/status, outbound delivery PGI status |
| GR đã ghi IM nhưng thiếu hàng ở storage bin | Putaway chưa hoàn tất hoặc interim area chưa được tính | Material document, inbound receipt, interim stock, WT/TO |
| IM QI khác EWM QI nhưng tổng bằng nhau | Sai mapping stock category hoặc posting change/UD chưa đồng bộ | QM lot/UD, stock type conversion, material document |
| Kho đích chưa nhận nhưng ERP nguồn đã xuất | Hàng in transit hoặc GI/GR khác thời điểm | STO/transfer posting, stock in transit và hai chứng từ GI/GR |
| Giá trị FI không khớp báo cáo theo bin | Khác valuation level, material price, posting period hoặc phạm vi stock | Valuation data, FI/MM material docs, account/period |
| Sai lệch chỉ xuất hiện sau thay đổi cấu hình | Mapping plant/SLoc/warehouse hoặc interface version bị đổi | Change record, hiệu lực mapping, test transaction đối chứng |

**Tài liệu xử lý sự cố cần có**: snapshot IM và WM/EWM theo cùng khóa, warehouse/stock filters, nguồn chứng từ, log giao tiếp, giả thuyết đã xác minh, hành động khắc phục được duyệt, người thực hiện và kết quả đối chiếu sau sửa. Không xóa hay đảo chứng từ gốc chỉ để tổng hai báo cáo trông bằng nhau.

## 10. Mẫu thiết kế bàn giao mapping và kiểm thử tích hợp

### 10.1. Bảng quyết định mapping

| Câu hỏi kiểm thử | Kết quả cần chốt | Chủ trách nhiệm thường gặp |
| --- | --- | --- |
| Vật tư/plant/SLoc thuộc kho nào? | Quy tắc mapping có hiệu lực và bằng chứng cấu hình | MM-IM + WM/EWM |
| Warehouse chứa những SLoc/plant nào? | Danh sách đầy đủ các tổ hợp tổ chức được quản lý | WM/EWM consultant |
| Stock types ERP đổi sang loại nào ở EWM? | Ma trận unrestricted/QI/blocked, special stock và owner | MM/QM + EWM |
| PO GR được post ở hệ thống nào? | Event, số chứng từ ERP/EWM, interface và ownership | MM/Inbound + integration |
| Picking/staging đã làm giảm IM chưa? | Quy tắc PGI, trạng thái delivery, material document | SD/Outbound + EWM |
| Production staging có tiêu hao IM không? | Điểm goods issue 261/consumption và bước staging | PP + EWM/MM |
| Kiểm kê chênh lệch đi vào sổ nào? | Trình tự count → approve difference → IM adjustment | Kho + MM/FI |
| Chênh lệch tích hợp được giám sát thế nào? | Queue/interface monitor, SLA, owner và chứng từ cần kiểm | Integration/Operations |

### 10.2. Bộ ca kiểm thử tối thiểu

- **Ca nhập mua:** nhận 10 PC theo PO vào EWM-managed SLoc; kiểm lượng có thể đang ở GR/staging nhưng tổng warehouse book và IM khớp tại mốc posting hoàn tất.
- **Ca chuyển bin:** chuyển 4 PC giữa hai bin cùng phân đoạn; vị trí thay đổi, tổng IM và tổng kho không thay đổi.
- **Ca xuất bán:** pick/pack 6 PC; kiểm IM không bị trừ trước mốc PGI nếu quy trình chưa post, sau PGI đối chiếu cả hai bên.
- **Ca chuyển SLoc:** chuyển 5 PC giữa các SLoc theo luồng được hỗ trợ; kiểm quantity từng SLoc và chứng từ nguồn/đích, không chỉ tổng warehouse.
- **Ca QM:** 3 PC từ QI sang unrestricted theo quy trình; tổng book stock vật tư có thể giữ nguyên, từng stock type phải chuyển đúng.
- **Ca lỗi giao tiếp:** mô phỏng message ERP/EWM bị chặn trong môi trường test; kiểm dashboard hiển thị pending/failed và sau reprocess không nhân đôi posting.
- **Ca kiểm kê:** đếm một bin khác sổ, xử lý qua phê duyệt/điều chỉnh; kiểm số bin và IM cùng khớp ở cut-off hoàn tất.

**Pass criteria** của mỗi ca không chỉ là “hệ thống có số chứng từ”, mà cần **reference hai chiều**, đúng material/plant/SLoc/warehouse, đúng stock type, lượng và đơn vị tính, đúng thời điểm ghi sổ, không duplicate posting, và có log trạng thái giao tiếp khi áp dụng.

## 11. Bài tập tự kiểm tra

**Đề bài:** ERP client 100 có plant **1200**, hai storage location **0010** (thành phẩm) và **0020** (nguyên liệu). Cả hai được mapping hợp lệ vào EWM warehouse **E010**. Ở thời điểm T0, material **FG-A** tại **1200/0010**, UoM **EA**, có **90 EA unrestricted** và **10 EA quality inspection**. EWM E010 cùng phân đoạn FG-A/0010 ghi **65 EA** ở bin thường, **25 EA** ở staging và **10 EA** ở bin QI. Không có special stock, giao dịch treo hay lượng khác. Warehouse E010 đồng thời có **200 EA** nguyên liệu khác thuộc SLoc 0020.

1. Tồn FG-A/0010 ở IM và EWM có khớp không? Tại sao không cộng thêm 200 EA nguyên liệu ở SLoc 0020?
2. Nếu người dùng chỉ lọc bin thường và thấy 65 EA, sẽ báo lệch bao nhiêu khi so với tổng 100 EA IM? Sai ở đâu?
3. Một warehouse task chuyển 15 EA từ bin thường sang staging trong cùng stock segment nhưng chưa PGI. Có phát sinh giảm tồn IM không? Sau chuyển, mỗi khu còn bao nhiêu EA?
4. Sau đó 5 EA từ staging được **post PGI thành công ở EWM**, nhưng thông điệp sang ERP đang **chờ** trong kiến trúc bất đồng bộ giả định; số lượng mỗi bên là bao nhiêu và ưu tiên kiểm đâu trước?
5. Muốn báo cáo **available-to-sell**, có được lấy 100 EA tổng stock rồi khẳng định cả 100 EA bán được ngay không?

### Đáp án tự đối chiếu

1. IM tổng **90 + 10 = 100 EA**. EWM tổng **65 + 25 + 10 = 100 EA** ⇒ khớp. **200 EA** thuộc material/SLoc khác, không cùng khóa đối chiếu.
2. Lệch giả **100 − 65 = 35 EA** vì bỏ **25 staging + 10 QI**. Nếu so riêng unrestricted, phải lấy **90 IM** so với **65 + 25 = 90 EWM**.
3. Chỉ chuyển bin: **IM không giảm**. Bin thường **65 − 15 = 50 EA**, staging **25 + 15 = 40 EA**, QI vẫn **10 EA**; EWM và IM vẫn **100 EA**.
4. Trong kịch bản đã cho, EWM unrestricted còn **85 EA** (50 ở bin thường và 35 ở staging), QI **10 EA**, tổng **95 EA**. ERP chưa cập nhật nên vẫn **90 unrestricted + 10 QI = 100 EA**, lệch tạm thời **5 EA**. Kiểm PGI reference, queue/message và ERP material document; khi ERP post thành công, tổng sẽ về **95 EA** nếu không có biến động khác.
5. **Không**. Tồn QI **10 EA** không phải unrestricted, và trong số 90 EA unrestricted còn có thể tồn tại reservation, allocation, hold, picking hoặc hạn chế ATP khác. Available-to-sell cần theo quy tắc ATP/availability và thời điểm, không đồng nghĩa book stock.

## 12. Checklist chốt thiết kế trước khi vận hành

- **Tổ chức:** xác định đúng company code, plant, SLoc, warehouse, EWM/WM scope, effective mapping và business system.
- **Phân đoạn:** có ma trận stock category/stock type, batch, special stock, owner/entitled, UoM và các khu staging/interim áp dụng.
- **Tích hợp:** với từng luồng MM/SD/PP/QM/stock transfer, có document flow rõ và phân biệt warehouse task với material posting.
- **Đối chiếu:** cùng cut-off, cùng key và cùng đơn vị; không đếm trùng HU/WT/delivery hoặc cộng cả tồn của SLoc khác.
- **Sai lệch:** log chênh theo loại, chứng từ và interface, owner, thời hạn xử lý và bằng chứng reprocess/điều chỉnh.
- **Kế toán:** số lượng IM được đối chiếu với chứng từ vật tư, giá trị với đúng valuation scope và FI posting; không định giá ở cấp bin nếu thiết kế không có lớp giá trị tương ứng.
- **Kiểm thử:** có ca nhập, xuất, chuyển bin, chuyển SLoc, kiểm kê, QM và message lỗi với trạng thái pass/fail rõ ràng.

**Tiêu chí hoàn thành:** từ một tổ hợp **material + plant + storage location**, người học phải xác định được **warehouse và phân đoạn stock tương ứng**, phân biệt đúng **chuyển động vật lý với biến động IM**, rồi chứng minh một chênh lệch là do **mapping, lọc dữ liệu, thời điểm tích hợp hay nghiệp vụ chưa hoàn tất**, có thể truy ngược đến chứng từ và đội chịu trách nhiệm.

