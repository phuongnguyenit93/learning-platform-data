# Đọc quan hệ giữa nhu cầu và nguồn cung qua pegging để tìm đơn bị ảnh hưởng

## 1. Bài toán và mục tiêu

Trong một nhà máy, việc nhìn thấy một **lệnh sản xuất trễ** hoặc **một linh kiện thiếu** chưa trả lời được câu hỏi quan trọng nhất: **những nhu cầu khách hàng, lệnh cha và lịch giao nào sẽ bị ảnh hưởng?** SAP Production Planning and Detailed Scheduling (**PP/DS**) cung cấp cơ chế **pegging** để liên kết các phần tử nhu cầu (*requirements*) với các phần tử cung ứng (*receipts*) và tồn kho (*stock*). Từ đó người lập kế hoạch truy ngược nhu cầu gây ra một lệnh, hoặc truy xuôi từ một nguồn cung bị trễ đến các đơn đặt hàng có nguy cơ giao trễ.

Bài thuộc chương **Lập lịch chi tiết SAP PP/DS**, dịch vụ **SAP_FUNCTIONAL**. Người làm SAP Functional cần cấu hình và kiểm chứng quy trình SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu **dữ liệu chủ, chứng từ và bút toán giữa các phân hệ** để xác định sai lệch. Trong PP/DS, đối chiếu cần bắt đầu bằng **đúng product/location, planning segment, số lượng và ngày** trước khi đánh giá ảnh hưởng đến sản xuất, mua hàng, giao hàng hoặc chi phí.

Sau bài, người học có thể:

1. Đọc **pegging area, receipt/requirement, pegged quantity, ngày sẵn sàng/ngày cần**, và phân biệt **dynamic pegging** với **fixed pegging**.
2. Truy từ **sales order → nguồn cung thành phẩm → nhu cầu linh kiện → nguồn cung linh kiện** và theo chiều ngược lại để lập danh sách đơn bị ảnh hưởng.
3. Không nhầm **quan hệ pegging** với **MRP/net requirements, ATP confirmation, tồn riêng theo đơn hay việc đã cấp phát vật lý**.
4. Đối chiếu pegging với **lịch hữu hạn tài nguyên, setup, downtime, planned/production orders, MTO stock**, và phát hiện cảnh báo lượng/ngày.
5. Thiết kế kịch bản kiểm thử, báo cáo tác động và hành động khắc phục có đủ bằng chứng.

**Ngữ cảnh thực hành:** dùng tình huống **PRACTICE_CONTEXT id=nha-may – NM-06, nhà máy NM01, tháng 06/2026, múi giờ Việt Nam**. Các nhánh **lắp ráp theo đơn SO-M6**, **lắp ráp MO-06/MO-07** và **lập lịch MX-01** phải được phân tích **độc lập**, không cộng các kho, lệnh, giá trị hay công suất của nhánh này vào nhánh khác. Tất cả mã và số trong ca thực hành là định danh giả lập. Bài tập chỉ đề xuất cách **quan sát/kiểm chứng** PP/DS; không khẳng định dữ liệu giả lập đã có sẵn trong một hệ thống SAP đang chạy.

## 2. Pegging là gì và không phải là gì?

### 2.1. Các phần tử trong một quan hệ

| Thuật ngữ | Hiểu đúng | Ví dụ có thể xuất hiện trong PP/DS |
|---|---|---|
| **Requirement element (nhu cầu)** | Phần tử cần một lượng sản phẩm tại một thời điểm. | Sales order requirement, dependent requirement của planned/production order, yêu cầu chuyển kho. |
| **Receipt element (nguồn cung đến)** | Phần tử dự kiến hoặc đã tạo để đưa lượng sản phẩm vào trạng thái khả dụng. | Planned order receipt, production order receipt, purchase requisition, purchase order/schedule line hoặc stock transfer receipt. |
| **Stock element (tồn)** | Lượng sản phẩm đã có, thuộc segment và trạng thái được phép sử dụng. | Unrestricted stock trong một product/location/segment phù hợp; tồn riêng đơn bán nếu cấu hình. |
| **Pegging relationship (liên kết cung–cầu)** | Phân bổ một phần hay toàn bộ receipt/stock cho requirement **ở tầng lập kế hoạch**. | Receipt FG 6 EA liên kết nhu cầu giao 6 EA; stock linh kiện X 6 EA liên kết dependent requirement X 10 EA. |
| **Pegging quantity** | Lượng được gắn trên một quan hệ, có thể là **partial quantity**. | 6 EA từ stock X và 4 EA từ receipt X dự kiến cho tổng requirement X 10 EA. |
| **Pegging structure / context** | Mạng các quan hệ qua nhiều cấp BOM, từ nhu cầu cuối đến các yêu cầu và nguồn linh kiện. | SO item → MO thành phẩm → dependent requirement component → purchase receipt/stock. |

**Pegging chỉ mô tả một cách liên hệ giữa các phần tử lập kế hoạch.** Nó không tự đồng nghĩa rằng:

- Hàng đã **được giữ chỗ vật lý**, có picking/GR/GI hoặc material document.
- Một planned receipt đã **được sản xuất xong, đạt QM** hay đã nhập kho.
- Khách đã có **ATP confirmation** chắc chắn theo ngày trên Sales Order.
- Lệnh đang được **xếp lịch khả thi trên nguồn lực hữu hạn**.
- Một liên kết dynamic sẽ **cố định mãi mãi**, kể cả sau khi MRP hay planning run thay đổi.

SAP nêu rõ **pegging khác net requirements calculation**: phép tính net requirements phát hiện shortage để tạo các receipt mới; pegging xác định **những receipt/stock hiện có đang được gắn với requirement nào** và dùng để nhận diện vấn đề về lượng/ngày.

### 2.2. Hướng mũi tên khi điều tra

~~~mermaid
flowchart LR
    A["Nhu cầu đơn bán / forecast / dependent requirement"] -->|"Cần hàng"| B["Receipt FG: planned/production order"]
    B -->|"Order tạo nhu cầu linh kiện"| C["Requirement linh kiện từ BOM/PDS"]
    C -->|"Được bao phủ bởi"| D["Stock / PO / PR / planned receipt linh kiện"]
    D -. "Nguồn bị trễ: truy xuôi những yêu cầu phụ thuộc" .-> C
    C -. "Tìm lệnh cha và demand cuối" .-> B
    B -. "Tìm sales order bị ảnh hưởng" .-> A
~~~

Trong sơ đồ trên, các mũi tên mô tả **cách đọc chuỗi nguyên nhân**; giao diện SAP có thể vẽ network theo chiều **dòng nguyên liệu**, không nhất thiết cùng hướng mũi tên ở sơ đồ. Hai bước là khác nhau:

1. **Requirement FG ↔ receipt FG**: pegging giữa nhu cầu thành phẩm và nguồn cung thành phẩm trong cùng product/location/segment.
2. **Production order FG → dependent requirement X**: quan hệ **cấu trúc BOM/PDS của lệnh**, sau đó **dependent requirement X ↔ stock/receipt X** là pegging ở cấp linh kiện.

Vì vậy khi truy nhiều cấp, phải **đi qua lệnh sản xuất và component requirements**, không coi một đường nối trực tiếp từ PO linh kiện sang SO thành phẩm là một quan hệ pegging đơn cấp.

### 2.3. Pegging area: điều kiện có thể ghép

Một quan hệ pegging được xác định trong **pegging area**. Theo mô hình PP/DS phổ biến, các phần tử cần tương thích:

- **Cùng product** và **location** ở cấp so pegging đơn cấp.
- **Cùng planning version**.
- **Cùng account assignment / planning segment** (chẳng hạn stock thường, stock riêng theo sales order hoặc WBS).
- **Requirements strategy** cho phép các loại phần tử được liên kết.
- Các điều kiện về **availability date, pegging interval/strategy** và quy tắc sản phẩm trong customizing.

**Hậu quả:** receipt thuộc tồn riêng **SO-M6/item 20** không mặc nhiên dùng để đáp ứng nhu cầu **SO-M6/item 10**, ngay cả khi cùng material/plant và số lượng còn dư. Muốn thay đổi quyền sử dụng tồn phải dùng nghiệp vụ được hỗ trợ và được phê duyệt; **không chỉnh pegging để vượt ràng buộc MTO/stock assignment**.

### 2.4. Dynamic pegging và fixed pegging

| Đặc điểm | **Dynamic pegging** | **Fixed pegging** |
|---|---|---|
| Ai tạo? | Hệ thống tính khi đọc/đổi planning tình huống. | Planner tạo thủ công hoặc heuristic phù hợp tạo tự động. |
| Có bền qua planning run? | **Không đảm bảo**: hệ thống có thể xóa/tính lại quan hệ khi receipt/requirement/date thay đổi. | **Manually fixed** không bị planning tự đổi theo cách dynamic; fixed do heuristic tạo có thể được điều chỉnh trong planning run sau theo loại/thiết lập. |
| Dùng khi nào? | Phân tích ngắn hạn, đọc nguồn đang đáp ứng và tác động khi lịch thay đổi. | Cần ưu tiên/mức gán cụ thể và chính sách điều khiển phân bổ, trong phạm vi được phép. |
| Có được tự ý sửa? | Không sửa trực tiếp quan hệ dynamic để tạo “reservation” lâu dài. | Chỉ sửa/cố định có kiểm soát, xác nhận quantity, account assignment, dates và tác động các demand khác. |
| Rủi ro kiểm thử | Chạy lại heuristic khiến đơn nguồn–đích liên kết khác trước. | Lượng fixed không hợp lý có thể hạn chế net requirements và không còn receipt khả dụng cho demand khác. |

**Phân biệt hai chữ “fixed”:** một operation bị **fixed trên DS planning board** (không cho dịch giờ bắt đầu/kết thúc) **không tự động là một fixed pegging relationship**. Một cái cố định **lịch nguồn lực**, cái kia cố định **mối quan hệ nguồn cung–nhu cầu**.

## 3. Đọc đúng từng cột Pegging Overview

Trong **Product View** hoặc **Pegging Overview**, các cột thực tế phụ thuộc layout/release. Những nhóm thông tin cần xuất/chụp gồm:

| Nhóm trường | Câu hỏi người kiểm tra phải trả lời |
|---|---|
| **Product/Location/Planning Version/Segment** | Có đang so cùng product/location, version và stock account assignment không? |
| **Receipt category / document / item** | Nguồn là stock, planned order, production order, purchase requisition, PO hay chuyển kho? Có số/id để truy không? |
| **Requirement category / document / item** | Demand là sales order, independent requirement hay dependent requirement từ order nào? |
| **Receipt quantity / Requirement quantity / UoM** | Tổng nguồn và nhu cầu là bao nhiêu, cùng **base UoM** chưa? |
| **Dynamic pegging quantity** | Lượng hiện tại hệ thống động gắn cho cặp receipt–requirement này. |
| **Fixed pegging quantity / Actual pegging quantity** | Lượng cố định mong muốn và lượng thực sự được truyền trên liên kết; có chênh nhau không? |
| **Pegging type** | Dynamic, manually fixed, automatically fixed hay combined theo cách UI thể hiện. |
| **Receipt availability date/time** | Khi nào thành phẩm/nguyên liệu thực sự sẵn sàng theo planning? |
| **Requirement date/time** | Khi nào demand cần hàng theo kế hoạch? |
| **Alerts/exception messages** | Có shortage, surplus hoặc receipt quá sớm/quá trễ vượt ngưỡng cấu hình không? |

Ở tài liệu SAP APO/PP/DS, **Pegging Type** có thể có **D** (dynamic), **M** (manually fixed), **A** (automatically fixed), **C** (combined), tùy bản phát hành và màn hình. Không quy các mã này thành trạng thái của sales order, delivery hay production confirmation.

### 3.1. Quan hệ một–nhiều và nhiều–một

Một requirement **10 EA** có thể được đáp ứng từ nhiều nguồn:

~~~text
Requirement R-FG (10 EA, cần ngày D)
  ← Stock S-01 (6 EA, khả dụng trước D)
  ← Planned Receipt P-02 (4 EA, dự kiến khả dụng tại D)

Tổng pegged quantity = 6 + 4 = 10 EA
Uncovered quantity số học = 10 − 10 = 0 EA
~~~

**Uncovered quantity = 0 không chứng minh ngày giao khả thi**: receipt 4 EA có thể tới cuối ngày D trong khi lệnh cha cần nguyên liệu đầu ca; có setup/duration, QM hoặc logistics lead time. Cần so **thời điểm chính xác, operation start và available date**, không chỉ cùng ngày.

Ngược lại, một receipt 20 EA có thể có **partial pegging** 8 EA cho requirement R1, 12 EA cho R2. Nếu receipt trễ, cả R1 và R2 có thể bị ảnh hưởng. **Không được ghi chỉ một demand** vì nhấp từ một row của receipt.

### 3.2. Cách tính chênh cho một nhóm đã xác định

~~~text
Receipt coverage for requirement R
   = Σ actual pegged quantity của các receipt/stock đủ điều kiện

Quantity gap (để phân tích)
   = max(0, Requirement quantity − Receipt coverage)

Unassigned receipt (để phân tích)
   = max(0, Receipt quantity − Σ pegged quantities của receipt)

Date gap
   = Receipt availability timestamp − Requirement timestamp
     [dương = tới sau thời điểm cần; âm = tới sớm]
~~~

Đây là **phép đối chiếu đơn giản để học**, không thay thế cách SAP tính alerts theo **pegging strategy, intervals, lot size, threshold và từng loại receipt**. Chỉ cộng **một lần mỗi liên kết hợp lệ**, không cộng cả row subtotal và item detail, không cộng X của BOM vào quantity thành phẩm. Một cặp receipt–requirement có fixed và dynamic quantity thì cần đọc **actual/cumulative pegging quantity** đúng ngữ nghĩa UI, không tự cộng fixed + dynamic nếu chúng mô tả phần trùng.

### 3.3. Cảnh báo lượng và cảnh báo thời gian là hai vấn đề khác nhau

| Tình trạng | Nhận diện | Cách điều tra |
|---|---|---|
| **Shortage / Undercoverage** | Requirement lớn hơn nguồn phù hợp được gắn. | Xem quantity, planning horizon, procurement, BOM requirement. |
| **Surplus / Overcoverage** | Receipt/stock không được gắn hết với requirement tương thích. | Kiểm segment, date window, demand bị xóa/dời, MTO restriction. |
| **Receipt late** | Nguồn sẵn sàng sau requirement date/time. | Truy receipt → order → resource/PO/component và downstream demand. |
| **Receipt too early** | Nguồn đến quá sớm theo tolerance, phát sinh lưu kho. | Kiểm setup, resource availability, storage constraints và cost/trade-off. |
| **No pegging relation** | Không có row gắn hoặc liên kết bị loại do selection/profile. | Kiểm pegging area, strategy, planning version, product planning, filters. |

**Alert Monitor** chỉ hiển thị những loại alert trong **alert profile** đã cấu hình. Không thấy cảnh báo **không tự chứng minh** không có trễ/thiếu, nhất là khi selection rule, time horizon hoặc ngưỡng chưa bao gồm dữ liệu đang xét.

## 4. Mở đúng màn hình và truy vết tới chứng từ

| Công cụ SAP thường gặp | Dùng để đọc | Điều phải xác minh |
|---|---|---|
| **/SAPAPO/RRP3 – Product View** | Stock, receipts, requirements, pegging overview của một product/location. | Planning version, planning segment, selection horizon/categories, thời gian và quantity. |
| **/SAPAPO/PEG1 – Pegging Overview** | Các cặp receipt–requirement và lượng gắn trong pegging area. | Fixed/dynamic type, actual pegged quantities, gaps, document IDs. |
| **/SAPAPO/RRP1 – Requirements View** | Tập nhu cầu theo chiều requirement. | Nguồn nào đáp ứng; nhu cầu nào chưa cover. |
| **/SAPAPO/RRP4 – Receipts View** | Tập nguồn cung theo chiều receipt. | Receipt phục vụ những demand nào, leftover và availability. |
| **/SAPAPO/RRP2 – Order View/Order Processing** | Operation, receipt và dependent requirements của một order. | BOM/PDS, thời điểm component needed, order status, pegging context. |
| **/SAPAPO/CDPS0 – DS Planning Board** | Lịch operation/resource và network view của orders. | Setup, downtime, finite capacity, scheduling fixes và pegging network nếu được bật. |
| **PP/DS Alert Monitor** | Date/time, quantity, resource và pegging-related exceptions. | Alert profile, threshold, object reference, thời điểm cập nhật. |
| **Sales Order/Production Order/Purchasing documents** | Document flow thực tế theo SD/PP/MM. | Confirmed quantity, MTO account assignment, material movements/GR/GI, status. |

**Tính khả dụng và tên menu phụ thuộc release/authorization**, nhất là Embedded PP/DS trong S/4HANA so với SAP APO. SAP Help có danh mục giao dịch PP/DS tương ứng nhưng không yêu cầu mọi người dùng phải được quyền sửa planned orders. Chạy bước quan sát ở **display mode** trước; chỉ thay đổi lịch/pegging trong QA và theo quyền của planner.

### 4.1. Trình tự đọc từ một nhu cầu bán hàng

1. Xác định **SO/item/schedule line**, requested delivery date, confirmed delivery date, quantity, plant, material và **MTO account assignment/stock segment**.
2. Tìm product/location tương ứng ở **Product View**; đặt đúng selection rule và horizon chứa requirement/receipt.
3. Chọn requirement → xem **Pegging Overview**: receipt(s) nào đáp ứng, mỗi receipt bao nhiêu, **availability** ra sao.
4. Từ receipt planned/production order → mở **Order View** và lần tới **component dependent requirements**, dates, quantities.
5. Với từng component → mở product view cùng location/segment được phép; xem **stock/PO/PR/planned receipts** và pegged quantities của chúng.
6. Nếu có shortage/late receipt, truy **ngược lên FG order và sales order** để lập danh sách bị ảnh hưởng; đồng thời kiểm **DS resource schedule**.
7. Đối chiếu kết quả planning với **SD confirmation và PP/MM actual**; chỉ kết luận ngày giao cam kết sau khi ATP/scheduling và business owner xác nhận.

### 4.2. Trình tự đọc từ một nguồn cung bị trễ

1. Chọn receipt lỗi: **PO item, planned receipt, production order receipt hoặc stock event**; ghi product/location/segment/quantity/date.
2. Trong **Pegging Overview**, liệt kê **tất cả** requirements liên kết, lượng mỗi quan hệ; phân biệt dynamic và fixed.
3. Với requirement là **dependent requirement**, mở parent production/planned order → tiếp tục tới receipt FG → demand bán hàng hoặc independent requirements liên quan.
4. Nếu một receipt gắn nhiều demand, tính **affected pegged quantity** từng demand; không đếm trùng một demand qua nhiều cấp.
5. Kiểm **chênh thời điểm**: liệu receipt thay thế khả dụng kịp? Có resource bottleneck hay setup/maintenance ngăn lịch không?
6. Đánh dấu **direct affected / indirectly affected / at risk / not affected**, lý do và bằng chứng, rồi báo planner/SD/supplier owner để quyết định rescheduling hoặc điều chỉnh cam kết.

> Quan hệ **dynamic có thể được tính lại** khi kế hoạch thay đổi. Báo cáo tác động cần có **as-of timestamp, planning version, snapshot trước/sau heuristic**; không suy một quan hệ hiện thời là cam kết cung ứng cố định.

## 5. Tình huống nha-may: SO-M6, MO-M10 và linh kiện X đến trễ

### 5.1. Dữ liệu đúng của nhánh lắp ráp theo đơn

**Nhánh SO-M6 là một bài kiểm thử độc lập** với MO-06 và MX-01. Đơn bán **SO-M6** của khách **KH-M** gồm **hai dòng**, mỗi dòng có **lệnh sản xuất và tồn riêng theo đơn**. Giá trị đều là **đồng, không thuế**; giá vốn mẫu bằng chi phí số đã giao, không phế và không có chênh lệch giá. Kế hoạch nguồn được phép sử dụng trong nhánh như sau:

| SO-M6 item | Lệnh sản xuất | Số bộ | Đơn giá bán | Chi phí ban đầu/bộ | Chi phí cuối/bộ | Điều kiện cung–cầu |
|---|---|---:|---:|---:|---:|---|
| **10** | **MO-M10** | **10** | **150.000 đồng** | **90.000 đồng** | **100.000 đồng** | Khách duyệt thêm **1 linh kiện X giá 10.000 đồng/bộ**, giá bán giữ nguyên. |
| **20** | **MO-M20** | **5** | **140.000 đồng** | **80.000 đồng** | **80.000 đồng** | Hàng đã đủ **5 bộ từ 23/06**, dự kiến giao hết **25/06**. |

Ban đầu khách đề nghị **đẩy hạn giao đủ SO-M6 từ 26/06 lên 24/06**. Vấn đề của **item 10**:

- Tổng nhu cầu linh kiện bổ sung **X = 10 bộ × 1 X/bộ = 10 X**.
- Đã có **6 X**; **4 X còn lại chỉ về ngày 25/06**.
- Khách và nhà máy **chấp thuận giao item 10 thành hai đợt**: **6 bộ ngày 24/06**, **4 bộ ngày 25/06**.
- Item 20 giữ **5 bộ tồn riêng**, giao hết ngày **25/06**. Thử lấy **4 bộ item 20** để hoàn tất item 10 ngày 24/06 **phải bị từ chối**; cần lưu bằng chứng về dòng đơn và stock assignment.

Trong số liệu trên, **khách đã chấp thuận hai lần giao** là kết quả nghiệp vụ của tình huống. Khi kiểm trong PP/DS thực tế, việc liệu **4 X nhận ngày 25/06 có kịp sản xuất/giao 4 bộ cùng ngày** còn cần xét **giờ nhận, kiểm tra chất lượng, operation duration, setup, resource calendar và logistics lead time**. Không tự khẳng định khả thi từng phút vì tình huống **không cung cấp thời gian sản xuất MO-M10**.

### 5.2. Dựng chuỗi quan hệ cần tìm trong PP/DS

~~~mermaid
flowchart TB
    SO10["SO-M6 / item 10: 10 bộ, hai mốc 6 ngày 24 và 4 ngày 25"] --> MO10["Receipt từ MO-M10: 10 bộ thành phẩm"]
    MO10 --> DX["Dependent requirement X: 10 chiếc"]
    X6["Stock X sẵn có: 6 chiếc"] --> DX
    X4["Receipt X còn lại: 4 chiếc, ngày 25/06"] --> DX
    SO20["SO-M6 / item 20: 5 bộ, giao 25/06"] --> MO20["Receipt từ MO-M20: 5 bộ đã sẵn sàng 23/06"]
    MO20 -. "Tồn riêng item 20 không dùng bù item 10" .-> SO10
~~~

**Cách đọc đúng:** biểu đồ thể hiện **quan hệ mong đợi để kiểm tra** theo dữ kiện ca, không phải một ảnh chụp hệ thống SAP. Trong thực tế:

1. Demand **SO-M6/item 10** phải được liên hệ với nguồn thành phẩm **MO-M10** (qua PP/DS receipt hoặc chứng từ sản xuất có nguồn gốc đúng).
2. BOM của **MO-M10** sau khi khách duyệt tăng linh kiện phải sinh/được cập nhật **dependent requirement X = 10 chiếc**; kiểm master/BOM và order change log, không chỉ nhìn số chi phí.
3. Requirement X phải được bao phủ bởi **6 X sẵn có** và **4 X receipt ngày 25/06**, nếu hai nguồn thuộc **pegging area hợp lệ** và đủ điều kiện ngày.
4. Demand **SO-M6/item 20** phải gắn **MO-M20 / stock riêng**; chỉ quan sát tồn riêng này để xác minh **không cấp sang item 10**.

**Không tự giả định** 4 X tương ứng PO cụ thể hoặc một planned order đã được tạo, bởi tình huống chỉ nêu **ngày chúng về**. Khi kiểm hệ thống, planner cần truy đúng **loại receipt thực tế** (PO, inbound, stock transfer, planned receipt…) và điều kiện availability.

### 5.3. Bảng pegging kỳ vọng từ nhu cầu xuống linh kiện

| Cấp | Requirement | Expected receipt/stock | Quantity quan hệ | Mốc thời gian / cách kết luận |
|---|---|---|---:|---|
| **FG** | SO-M6/item 10, phần giao 24/06 | Nguồn từ MO-M10 / phần thành phẩm 6 bộ | **6 bộ** | Có thể dự kiến đáp ứng phần 6 theo tình huống. |
| **FG** | SO-M6/item 10, phần giao 25/06 | Nguồn từ MO-M10 / phần thành phẩm 4 bộ | **4 bộ** | Cần kiểm operation finish và FG availability thật. |
| **X** | Dependent requirement X của MO-M10 | Stock X hiện có | **6 chiếc** | Nguồn sẵn có, sau khi kiểm segment/batch/quality. |
| **X** | Dependent requirement X của MO-M10 | Receipt X dự kiến ngày 25/06 | **4 chiếc** | **Rủi ro thời gian** cho 4 bộ nếu X chỉ về sau lúc operation cần. |
| **FG độc lập** | SO-M6/item 20 | MO-M20/tồn riêng item 20 | **5 bộ** | Hàng sẵn từ 23/06, giao 25/06; không dùng cho item 10. |

Các dòng **6+4 của cùng MO-M10** là mô tả **chia lượng theo nhu cầu giao**, không chứng minh SAP đã **tách MO-M10 thành hai production orders**. Trong hệ thống, điều này có thể được phản ánh bằng **partial confirmations, receipts, delivery schedule lines**, hoặc cấu trúc planned orders thích hợp. Ghi đúng receipt element/item có thật trước khi xuất dữ liệu pegging.

### 5.4. Từ shortage X đến danh sách đơn bị ảnh hưởng

Giả sử tại lần kiểm ngày 24/06, chỉ có **6 X** và receipt 4 X vẫn được xác nhận sẽ tới 25/06. Nếu yêu cầu **giao đủ 10 bộ ngày 24/06** chưa được sửa, phần thiếu tối thiểu là:

~~~text
Demand X để hoàn thành 10 bộ = 10 chiếc
Stock X có thể dùng          =  6 chiếc
Receipt X ngày 25/06         =  4 chiếc (trễ cho yêu cầu đầy đủ ngày 24)

Shortage cho mục tiêu 10 bộ đúng ngày 24/06 = 10 − 6 = 4 chiếc
Số bộ chưa đủ X nếu cần 1 X/bộ             = 4 bộ
~~~

Sau khi khách **đồng ý hai lần giao**, mô hình nghiệp vụ mục tiêu đổi thành **6 bộ ngày 24/06** và **4 bộ ngày 25/06**. Về **số lượng cộng dồn** có đủ 10 X khi receipt 4 về ngày 25, nhưng **date/time alert** vẫn cần đánh giá nếu nguồn X không tới trước thời điểm MO-M10 phải lắp. Đây là khác biệt giữa **quantity coverage** và **schedule feasibility**.

Nếu nhà cung cấp báo **4 X dời từ 25/06 sang 26/06** (đây là **biến thể giả định phục vụ kiểm thử**, không phải dữ kiện gốc của nha-may):

| Đơn/nhu cầu | Ảnh hưởng trực tiếp/gián tiếp | Quantity có nguy cơ | Lý do |
|---|---|---:|---|
| **Dependent requirement X của MO-M10** | **Trực tiếp** | **4 X** | Receipt X lùi 1 ngày so kế hoạch 25/06. |
| **MO-M10** | **Gián tiếp qua BOM** | Tương ứng **4 bộ** | Cần 1 X/bộ, không có nguồn thay thế được phê duyệt. |
| **SO-M6/item 10, đợt 25/06** | **Đơn bán bị ảnh hưởng** | **4 bộ** | Phải kiểm lại hẹn giao, sản xuất và giao hàng; không tự xác nhận sẽ giao ngày 26. |
| **SO-M6/item 10, đợt 24/06** | **Không bị ảnh hưởng bởi 4 X muộn** trong dữ kiện đã biết | **0 bộ** | 6 X sẵn có đủ cho 6 bộ, nếu công suất/QM cũng đạt. |
| **SO-M6/item 20** | **Không bị ảnh hưởng bởi nguồn X này** | **0 bộ** | Được sản xuất qua MO-M20, tồn riêng; không có quan hệ X được mô tả. |

**Điểm cốt lõi:** không ghi “toàn bộ SO-M6 15 bộ đều trễ” chỉ vì cùng sales order header. Quyết định phải dựa trên **item, pegged quantity, BOM và planning segment**. Khi có dynamic pegging/nguồn thay thế hợp lệ, cần tính lại rồi **xác minh ảnh hưởng thực sau re-pegging**, không cố giữ danh sách cũ.

### 5.5. Không “mượn” bốn bộ của dòng 20

Theo tình huống, **SO-M6/item 10** và **item 20** gắn từng lệnh/tồn riêng. Dù item 20 có **5 bộ đã đủ từ 23/06**, thử dùng **4 bộ** để bù item 10 vào 24/06 phải **bị từ chối**. Trong PP/DS:

- Xem **pegging area và account assignment** của requirement item 10 và stock/receipt MO-M20; xác minh chúng **không phải cùng planning segment được phép thay thế**.
- Không dùng việc nhìn thấy **surplus** trên màn hình tổng product/location để kết luận stock đó có thể cấp.
- Kiểm **MTO sales order stock/special stock assignment** và, nếu cần, ATP/delivery stock determination trong SD/MM; pegging chỉ là một lớp kiểm.
- Ghi bằng chứng yêu cầu dùng 4 bộ **không được phép** và lý do, không thay assignment, material hoặc order type chỉ để vượt test.

**Kiểm chứng kết quả giao hàng của ca gốc** (không cộng lại ở các nhánh khác):

| Mốc | SO-M6/item 10 | SO-M6/item 20 | Lưu ý |
|---|---|---|---|
| **Hết 24/06** | Đã giao **6**, còn **4**; doanh thu **900.000**, giá vốn **600.000 đồng** | Tồn dành riêng **5 bộ**, giá trị **400.000 đồng** | Đây là kết quả nghiệp vụ nguồn, không suy chỉ từ pegging. |
| **Hết 25/06** | Giao đủ **10**; doanh thu **1.500.000**, giá vốn **1.000.000**, lãi gộp **500.000 đồng** | Giao đủ **5**; doanh thu **700.000**, giá vốn **400.000**, lãi gộp **300.000 đồng** | Tổng hai dòng: doanh thu **2.200.000**, giá vốn **1.400.000**, lãi gộp **800.000 đồng**. |

**Pegging không tạo doanh thu hay COGS.** Muốn khẳng định đã giao/hạch toán, truy **production confirmation/GR, stock theo sales order item, outbound delivery/GI, billing và FI/CO**. Trong tình huống, giá thành cuối của item 10 tăng từ **90.000** lên **100.000 đồng/bộ** do bổ sung X; **không cộng tiếp 10.000 X** vào giá vốn 100.000 đã là chi phí cuối.

## 6. Nhánh độc lập: MO-06/MO-07 và ảnh hưởng theo phiên bản BOM

Tình huống **MO-06/MO-07** của nhà máy NM01 dùng để kiểm tra **quan hệ nhu cầu linh kiện nào thuộc lệnh nào**. **Không cộng** tồn kho/thời điểm của nhánh này với SO-M6.

### 6.1. B1, B2 và yêu cầu linh kiện khác nhau

| Đối tượng | Ngày/hiệu lực | BOM / lệnh sử dụng | Nhu cầu liên quan |
|---|---|---|---|
| **MO-06** | Phát hành **14/06** cho **100 bộ V6** | **B1** có hiệu lực đến hết 14/06; MO-06 tiếp tục giữ B1 theo phê duyệt **EC-06 ký 13/06** | **100 thân + 200 vòng G1** theo BOM ban đầu. |
| **MO-06 làm lại** | **16/06** | Cấp thêm **6 vòng G1 lô G-16**, thay 6 vòng cũ | **Requirement bổ sung 6 G1**, không sinh lại 100 thân và 200 vòng. |
| **MO-07** | Phát hành **15/06** cho **10 bộ mới** | **B2**, thay 2 G1 bằng 2 G2/bộ | **10 thân + 20 vòng G2**; lệnh đối chứng trên bản sao, không cấp phát từ kho MO-06. |

Nếu planner truy một receipt **vòng G1** bị thiếu, chuỗi bị ảnh hưởng thuộc **MO-06/B1** (và phần làm lại theo đúng mã G1), **không được đưa MO-07/B2** vào danh sách chỉ vì cả hai là lệnh lắp ráp. Kiểm **effective BOM version, production order component list, change approval EC-06** thay vì chỉ nhìn ngày hiện tại và suy MO-06 đã tự chuyển sang B2.

### 6.2. Bản sao thiếu G1: phát hiện hai mức thiếu

Trong **bản sao kiểm thử thiếu vật tư** của nhánh, lúc phát hành chỉ có **190 vòng G1**. Nhu cầu ban đầu MO-06 theo B1 là **200 G1**. Sau khi biết cần **6 vòng G1 làm lại** ngày 16/06, tổng lượng cần là **206 G1**. Các dữ kiện đủ để tính:

~~~text
G1 có trong bản sao lúc phát hành       = 190 vòng
G1 cho 100 bộ theo BOM B1               = 200 vòng
Shortage so với lắp ráp ban đầu         = 200 − 190 = 10 vòng

G1 bổ sung cho làm lại                  =   6 vòng
Tổng nhu cầu G1 đã biết                = 200 + 6 = 206 vòng
Shortage toàn chuỗi nếu không bổ sung   = 206 − 190 = 16 vòng

Bổ sung đã nêu trong tình huống         = 16 vòng
Nguồn G1 sau bổ sung                    = 190 + 16 = 206 vòng
Tồn G1 cuối bản sao theo tình huống     = 206 − 206 = 0 vòng
~~~

Điểm cần đọc qua pegging:

1. **Dependent requirement G1 ban đầu** của MO-06 cần 200 và receipt/stock ban đầu chỉ có 190 ⇒ **shortage 10**.
2. Sau cập nhật **làm lại hợp lệ 6 G1**, yêu cầu tổng theo nhánh tăng lên 206 ⇒ **shortage 16** nếu chưa có receipt bổ sung.
3. Receipt bổ sung **16 G1** (loại chứng từ cụ thể phải kiểm trong hệ thống) chỉ được gắn với **requirement G1 của MO-06** khi cùng pegging area/segment và sẵn sàng đúng thời điểm.
4. **MO-07 cần G2**, không phải demand G1; nó **không thuộc chuỗi impacted orders vì thiếu G1**. Chỉ đánh giá MO-07 bị ảnh hưởng nếu thực tế có nút thắt tài nguyên/linh kiện **G2 hoặc thân** được chứng minh riêng.

Trong nhánh chính khác của MO-06, có **220 G1** ban đầu, cấp **206 G1** và còn **14 G1** cuối cùng. **Không lấy 14 G1 tồn từ nhánh chính cộng với 190 G1 bản sao**, vì đó là **hai trạng thái đầu vào độc lập**.

### 6.3. Kiểm thêm thông tin thực tế mà pegging không thay thế

Tình huống MO-06 có **100 bộ lắp ráp**, đến 17/06 có **95 bộ tốt**, **5 bộ phế**, thành phẩm tồn **65 bộ** sau khi xuất **30 bộ**. Những con số này thuộc **QM, production confirmation, GR/GI và stock thực**, không thể được chứng minh bằng một liên kết pegging từ G1 sang MO-06. Pegging giúp tìm **lệnh cha có nhu cầu G1**; để kiểm lượng vật tư đã tiêu hao và đầu ra phải truy **material documents, confirmation, lot status và FI/CO**.

Nhận bản tin MES làm lại **CF-16** lúc **14:20 và lặp lại 14:25 ngày 16/06**, người kiểm thử phải xác minh **chỉ một lần** ghi sáu vòng thay và chi phí liên quan theo dữ kiện. **Không lập thêm receipt/request hoặc cấp thêm 6 G1 chỉ vì một message đã được nhận lần thứ hai**. Đây là kiểm soát tích hợp thực tế nằm **bên cạnh pegging**, không phải thay thế cho đánh giá công suất.

## 7. Nhánh độc lập: MX-01, lịch hữu hạn và pegging-dependent impact

### 7.1. Lịch nguồn lực chuẩn ngày 22/06/2026

Trong nhánh **Lập lịch hữu hạn và bảo trì** của NM-06:

- Máy **MX-01** có **một ca 08:00–17:00 ngày 22/06**, **không chạy hai lệnh song song**.
- Dừng bảo trì đúng **12:00–13:00**.
- Lệnh **A** cần **4 giờ liên tục**, hạn **12:00**.
- Lệnh **B** cần **3 giờ liên tục**, hạn **17:00**.
- Đổi sản phẩm cần **1 giờ liên tục**; cả hai lệnh sẵn sàng từ đầu ca.

Lịch khả thi đã được tình huống xác nhận:

| Thời gian | Nguồn lực MX-01 | Kỳ vọng |
|---|---|---|
| **08:00–12:00** | **Lệnh A** – chạy 4 giờ | Kết thúc đúng hạn 12:00. |
| **12:00–13:00** | **Bảo trì** – không sản xuất | Giữ đúng maintenance downtime. |
| **13:00–14:00** | **Setup/đổi sản phẩm** – 1 giờ liên tục | Đủ điều kiện sang lệnh B. |
| **14:00–17:00** | **Lệnh B** – chạy 3 giờ | Kết thúc đúng hạn 17:00. |

**Đảo thứ tự B trước A làm A trễ**, vì A không thể kết thúc trước 12:00 khi phải chờ 3 giờ B và setup 1 giờ. Nếu A được **fixed scheduling 08:00–12:00**, không được chèn thêm một **lệnh gấp 60 phút vào chính khung 08:00–12:00**; lịch hiện tại không có giờ trống, cần thêm capacity hoặc thương lượng hạn.

### 7.2. Bảo trì tăng thêm 30 phút và chuỗi ảnh hưởng

Giả sử máy dừng thêm **30 phút ngay sau 13:00**, giữ nguyên A và thứ tự. Khi được phép **tăng ca**:

~~~text
A                         = 08:00–12:00 (không đổi)
Maintenance               = 12:00–13:30
Setup, liên tục 1 giờ      = 13:30–14:30
B, liên tục 3 giờ         = 14:30–17:30
B trễ so hạn 17:00        = 30 phút
~~~

Nếu **không được duyệt tăng ca**, B không thể hoàn tất trong ca 22/06 và phải chuyển sang **ca khả dụng tiếp theo** theo lịch tài nguyên thực tế; tình huống **không cho lịch ca sau**, nên không tự bịa giờ hoàn tất. Cần thông báo lại hạn giao.

~~~mermaid
flowchart TD
    M["MX-01 dừng thêm 30 phút sau 13:00"] --> S["Setup dịch 13:30–14:30"]
    S --> B["Lệnh B dịch 14:30–17:30 nếu được tăng ca"]
    B --> R["Receipt / output của B có nguy cơ sẵn sàng trễ 30 phút"]
    R --> P{"Những requirement nào thực sự pegged với receipt B?"}
    P -->|"Có pegging"| D["Truy demand/order cha, pegged quantity, required date"]
    P -->|"Không hoặc chưa rõ"| K["Kiểm planning version, segment, pegging filter và order context"]
    D --> C["Đánh giá SO/delivery bị ảnh hưởng; đề xuất reschedule"]
~~~

**Không được tự khẳng định B thuộc SO-M6, MO-M10 hoặc MO-06.** Ca MX-01 là **nhánh độc lập** và chỉ cho số **A, B, tài nguyên, thời gian**; **không cung cấp sales order hoặc BOM cho B**. Từ B → sales order chỉ kết luận được **nếu hệ thống thực tế cho thấy receipt B có pegging tới demand đó**.

Nếu A đã fixed, vấn đề bổ sung 60 phút là **bài toán finite resource scheduling**, không phải tự động một **fixed pegging**. Việc planner đổi lịch B chỉ tác động đến downstream requirement khi có **pegging relationship/structure và requirement dates** tương ứng. Kiểm **DS scheduling strategy** có xem fixed/dynamic pegging và **operation time relationships** hay không; kể cả khi hệ thống tự propagate dates, vẫn phải kiểm alert/replanning trên từng product.

### 7.3. Tác động của bảo trì không giống shortage vật tư

| Loại sự cố | Đầu mối xác minh | Nếu hỏi “đơn nào bị ảnh hưởng?” |
|---|---|---|
| **Thiếu X cho MO-M10** | Product View X → dependent requirement → MO-M10 → SO-M6/item 10 | Dựa vào **pegged quantity X**, số bộ theo BOM, receipt date và MTO segment. |
| **MX-01 thêm downtime** | DS Planning Board MX-01 → operation B → receipt B → Pegging Overview | Dựa vào **order B**, receipt availability mới, các demand **đã liên kết thực**, không tự suy theo tên order. |
| **Lệnh A cố định và có lệnh gấp 60 phút** | Resource chart, time relationships, fixed scheduling | Xác nhận **không chèn được** trong 08–12; chỉ báo demand bị ảnh hưởng sau khi thử phương án rescheduling hợp lệ. |
| **MO-06 thiếu G1** | Product G1 → dependent requirement MO-06 → BOM B1 | Ảnh hưởng MO-06 và các demand thực sự liên kết với nó; **không kéo MO-07/B2** vào. |

Đây là lý do người làm SAP Functional phải **kết hợp thông tin supply-demand với lịch công suất**, không dùng một loại màn hình thay thế cho tất cả.

## 8. Phương pháp tìm tất cả đơn bị ảnh hưởng

### 8.1. Bắt đầu bằng một sự kiện có thể kiểm chứng

Không nên mở PP/DS rồi lập tức kết luận dựa trên một alert đỏ. Hãy định nghĩa **root event** trước:

| Root event | Khóa cần lưu | Phạm vi đánh giá |
|---|---|---|
| **Receipt nguyên liệu trễ** | Product/location, source PO/receipt item, old/new availability, quantity | Requirements được pegged tới receipt nguyên liệu ấy và orders cha ở nhiều cấp. |
| **Giảm stock usable** | Product/location/segment, stock type, batch, old/new quantity | Các requirements dùng stock và các receipt thay thế hợp lệ. |
| **Production order receipt bị trễ** | Order ID, FG product/location, receipt quantity, old/new end date | Các sales orders/independent requirements có liên kết tới FG receipt. |
| **Resource downtime** | Resource, lịch ca, downtime old/new, affected operations | Orders bị xê dịch trên resource, tiếp đến demands liên kết với receipts của orders. |
| **BOM/engineering change** | Order, effective BOM/PDS, component, quantity old/new | Component requirements thay đổi và các downstream orders cần điều chỉnh. |
| **Nhu cầu giao đẩy sớm** | SO/item/schedule line, old/new requirement date, confirmed date | Receipt FG, component receipts và resource constraints liên quan. |

### 8.2. Thuật toán khái niệm để truy xuôi và truy ngược

~~~text
INPUT:
  root_event:
    source_element_id, product, location, planning_version,
    pegging_area, quantity, old_date, new_date
  snapshot_time
  receipt_requirement_links_at_snapshot
  order_BOM_or_PDS_structure
  order_receipt_and_dependent_requirement
  resource_schedule_and_calendar

1. Định vị root receipt/stock/order và các thông tin trước/sau thay đổi.
2. Kiểm cùng product/location/version/segment, bỏ các phần tử ngoài phạm vi.
3. Nếu root là receipt/stock:
     Lấy tất cả requirements trực tiếp được pegged với nguồn.
     Với mỗi relation, ghi quantity, link type, need date, available date.
4. Nếu requirement là dependent requirement của một order:
     Truy tới order cha và receipt FG của order đó.
     Tìm các higher-level requirements pegged với receipt FG.
     Lặp lại đến khi gặp sales order hoặc independent requirement.
5. Nếu root là resource downtime:
     Tìm operations/orders bị dịch lịch trước.
     Sau đó truy theo các receipt và pegging links của từng order.
6. Xác định shortage/late theo từng quan hệ; kiểm nguồn thay thế phù hợp.
7. Group kết quả theo demand_key = (SO, item, schedule line,
                                      product/location/segment, date).
8. Không cộng trùng quantity của một demand qua nhiều đường BOM.
9. Đối chiếu ATP, production status, QM, warehouse và delivery actual.
10. Xuất bảng affected / at-risk / not-affected, bằng chứng và owner.
~~~

Thuật toán là **pseudocode nghiệp vụ**, không phải mã triển khai đọc trực tiếp database SAP. Trong SAP, relation đã thay đổi sau heuristic hoặc khi đổi filter sẽ dẫn đến **kết quả snapshot khác**. Khi nhiều đường BOM hội tụ hoặc một requirement được chia bởi nhiều receipts, dùng **demand key + pegged portion** để tránh cộng trùng một sales order item nhiều lần.

### 8.3. Không đồng nhất “liên quan” với “chắc chắn giao trễ”

Nên chia kết quả thành bốn trạng thái:

| Phân loại | Điều kiện | Hành động |
|---|---|---|
| **Directly affected** | Requirement trực tiếp mất receipt/stock hoặc bị thay availability. | Tính pegged quantity/date gap, kiểm nguồn thay thế. |
| **Indirectly affected** | Requirement FG/đơn bán phụ thuộc order cha có component bị thiếu hoặc order bị dịch lịch. | Truy BOM và các pegging level, kiểm operation start/end và actual. |
| **At risk – not yet proven late** | Có shortage/date alert nhưng chưa xác nhận ATP, scheduling hoặc khả năng bù. | Chạy phương án planning trong QA, trao đổi mua hàng/sản xuất/sales. |
| **Not affected under known scope** | Khác planning segment, không có chuỗi cung–cầu và không chung bottleneck đã chứng minh. | Ghi lý do loại khỏi danh sách; vẫn theo dõi nếu kế hoạch thay đổi. |

**Ví dụ:** trong biến thể X đến ngày 26/06, **SO-M6/item 10, đợt bốn bộ** là **at risk**; đây chưa phải khẳng định giao đúng 26/06. Ngày hoàn tất thực tế phụ thuộc thời gian nhận vật tư, lệnh MO-M10, nguồn lực và vận chuyển. **SO-M6/item 20** là **not affected by X shortage** theo dữ kiện. Với MX-01, lệnh **B** bị dịch lịch, nhưng danh sách sales order bị ảnh hưởng **chưa biết** nếu không có pegging từ receipt B.

## 9. Đối chiếu trước/sau một thay đổi lập kế hoạch

### 9.1. Snapshot một thay đổi phải chứa gì?

| Thuộc tính | Trước (T0) | Sau (T1) | Giải thích |
|---|---|---|---|
| **Root receipt/stock ID** | ID và số lượng ban đầu | ID và số lượng sau thay đổi | Xác nhận đúng đối tượng bị đổi, tránh nhầm PO item. |
| **Pegging area/segment** | Product/location/version/account assignment | Cùng thuộc tính tại T1 | Kiểm liệu quan hệ đổi do phân đoạn nguồn hay do receipt. |
| **Pegging type & quantity** | Dynamic/fixed, actual pegged qty từng demand | Loại và lượng mới từng demand | Phân biệt re-pegging tự động với thay assignment có chủ đích. |
| **Required / availability timestamp** | Ngày/giờ need–supply | Ngày/giờ mới | Tính ngày trễ và early/late theo cùng time zone. |
| **Order start/end và resource** | Operation schedule cũ | Operation schedule mới | Phát hiện capacity/setup/maintenance impact. |
| **Alerts** | Quantity/date/resource alert | Alert mới/đã hết | Kiểm profile, không chỉ số lượng alert. |
| **SO/ATP confirmation** | Confirmed qty/date cũ | Kết quả ATP/điều chỉnh được duyệt | Không suy confirmation tự đổi chỉ vì PP/DS lập lịch lại. |
| **Actual MM/PP/SD** | Production order/GR/GI/delivery status | Các actual đã post | Chỉ kỳ vọng thay actual khi có giao dịch nghiệp vụ, không từ pegging tự động. |

### 9.2. Mẫu bảng impact report cho planner và customer service

| Root cause | Impacted demand | Pegged qty | Date requirement | New availability | Risk/decision | Owner |
|---|---|---:|---|---|---|---|
| Receipt X 4 chiếc lùi 25 → 26/06 (biến thể) | **SO-M6/item 10, phần 4 bộ** | **4 X → 4 bộ** | **25/06** | X dự kiến **26/06** | At risk; kiểm lịch MO-M10, xác nhận lại giao | Materials planner + production + sales |
| Cùng root X | SO-M6/item 10, phần 6 bộ | **0 bị thiếu** | 24/06 | 6 X đã có | Không bị root X làm trễ theo dữ kiện | Materials planner |
| Cùng root X | SO-M6/item 20 | **0** | 25/06 | MO-M20 đã đủ từ 23/06 | Không liên quan nguồn X | Sales/process owner |
| MX-01 dừng thêm 30 phút | **Lệnh B** | Không có quantity thành phẩm trong ca | Hạn lệnh **17:00 ngày 22/06** | **17:30 nếu tăng ca** | Kiểm pegging của receipt B để tìm demand cuối | Detailed scheduler |

**Không cộng 4 X với số giờ lệnh B** hoặc quy thành một delivery duy nhất. Đây là **hai nhánh thử nghiệm khác nhau**. Nếu một báo cáo impact hiển thị “SO-M6 = 4 X + B 30 phút” từ dữ liệu này thì chính việc ghép hai nhánh đã sai.

### 9.3. Báo cáo lượng bị tác động khi có nhiều nguồn

Với một requirement R có **N** receipt/stock hợp lệ và cùng quantity UoM:

~~~text
Requirement R = 20 EA
Receipt A = 8 EA pegged, đã confirmed available
Receipt B = 7 EA pegged, hiện bị trễ
Receipt C = 5 EA pegged, chưa đến nhưng vẫn đúng hạn

Tổng lượng được gắn = 8 + 7 + 5 = 20 EA
Quantity trực tiếp nằm trên nguồn trễ B = 7 EA
Quantity được cover đúng hạn trước khi có phương án thay thế = 8 + 5 = 13 EA
Affected portion để điều tra = 7 EA, không phải toàn bộ 20 EA
~~~

Ví dụ này là **bài toán minh họa độc lập**, không thuộc dữ kiện nha-may. Không coi cả receipt B bị trễ 7 EA đồng nghĩa demand chắc chắn mất 7 EA: dynamic pegging có thể chuyển sang nguồn khác, hoặc nguồn C có thể được điều chỉnh khi planner chọn kịch bản mới. Dữ liệu **T0/T1** phải được so sau lần tính lại.

### 9.4. Dấu hiệu cần cảnh giác khi relationship “biến mất”

- Selection rule của Product View lọc **category, period interval** hoặc loại stock.
- Planner đang ở **planning version khác**, không phải active version của case.
- Receipt đã được **convert sang production order/PO**, thay document ID nhưng có predecessor/successor hợp lệ.
- Demand đã được **partial delivery** nên quantity open thay đổi; Planning Procedure của PP/DS có thể xác định **desired hay confirmed customer quantity** dùng trong pegging.
- Dynamic pegging được **tính lại**; receipt cũ hiện gắn cho một requirement tương thích khác.
- Receipt và demand thuộc **khác account assignment/segment**, ví dụ MTO stock riêng.
- Requirement đã hoàn tất bằng actual GR/GI hoặc order bị đóng, làm các phần tử planning thay đổi.

**Không sửa pegging type thành fixed chỉ vì muốn “giữ đường dây” trong ảnh báo cáo**, nếu không có yêu cầu và phê duyệt nghiệp vụ.

## 10. Cấu hình, dữ liệu chủ và logic cần kiểm khi pegging sai

| Thành phần | Kiểm chứng | Triệu chứng khi sai |
|---|---|---|
| **Advanced Planning/PP/DS relevance** | Material/location được lập kế hoạch trong PP/DS, integration active, product master phù hợp. | Product View không có receipt/requirement kỳ vọng. |
| **Planning version và model** | Đúng version, scope simulation/live. | Tồn/số lệnh khác màn hình ERP. |
| **Pegging area** | Product, location, account assignment/stock segment và strategy tương thích. | Tồn dư nhưng demand không được pegged. |
| **Pegging strategy/interval** | Thứ tự chọn requirement/receipt, admissible dates và interval. | Receipt tồn tại nhưng không được gắn hoặc gắn cho demand khác. |
| **Planning Procedure** | Desired/confirmed quantity của customer requirement có liên quan; event-action behavior. | Demand quantity PP/DS không giống open order trên SD theo kỳ vọng người dùng. |
| **BOM/PDS/Production Version** | Component quantity, effectivity date và order master/engineering change được áp dụng. | MO-06 sai G1/G2 hoặc MO-M10 không có dependent requirement X 10 chiếc. |
| **Available supply** | Stock type, actual GR, PO/PR/planned receipt, date, QM/batch/serial. | Product View báo cover nhưng stock chưa đủ điều kiện dùng. |
| **Finite resource** | Resource capacity calendar, downtime, setup sequence, fixed operation. | B receipt date trễ do máy, không phải thiếu vật tư. |
| **DS strategy** | Có xem fixed/dynamic pegging và time relationships trong scheduling hay không. | Dịch một operation mà các order phụ thuộc không được reschedule. |
| **Alert profile** | Quantity/date alerts, thresholds, scope/selection. | Không hiện cảnh báo dù ngày nguồn sau ngày cần. |

### 10.1. Cẩn trọng với heuristic

Trong PP/DS có heuristic **SAP_PP_019** để tạo **fixed pegging relationships** trên cơ sở thiết lập, kể cả qua nhiều cấp khi được tích hợp vào planning run phù hợp; SAP cũng có logic xóa/tạo fixed relationship phục vụ các kịch bản. **Không chạy heuristic chỉ để minh họa trên production** vì nó có thể làm thay đổi kết nối cung–cầu hoặc quantity được cố định.

Khi cần test:

1. Lưu **snapshot trước** (product, segment, receipts, requirements, pegged quantities, dates, fixed/manual indicators).
2. Chọn **QA/simulation version** được phê duyệt; kiểm heuristic selection scope.
3. Chạy với người có quyền và kiểm **log + relationships sau**.
4. Đối chiếu order status, source/supply assignments và alerts; nếu một manual fixed relationship còn giữ thì phải hiểu đây là chủ đích cấu hình.
5. **Không coi một dynamic edge đổi receipt là lỗi** khi planning context đã đổi; xác định tính đúng của kết quả mới theo strategy.

### 10.2. Ranh giới với ATP và logistics

**PP/DS pegging** chủ yếu cho thấy nguyên nhân và nguồn phù hợp theo planning. Đối với trường hợp SO-M6:

- **SD/ATP:** xác minh **confirmed date/quantity** cho item 10 và item 20; khách chấp nhận chia giao hàng không tự cập nhật schedule line nếu chưa được ghi trong SAP.
- **PP:** kiểm nguồn sản xuất MO-M10/MO-M20, yield/GR và BOM component X.
- **MM:** kiểm tồn X và chứng từ receipt 4 X ngày 25/06, UoM và stock segment.
- **Kho:** kiểm thành phẩm đã thực nhập, dùng đúng **special stock**, delivery/GI 6 và 4 bộ theo hai mốc nếu có chứng từ.
- **FI/CO:** giá thành item 10 100.000 đồng/bộ trong dữ kiện đã **bao gồm** linh kiện X bổ sung; pegging không tự định giá stock hoặc ghi doanh thu.

Một planner có thể xác định đúng “4 bộ có nguy cơ giao trễ” từ pegging nhưng một báo cáo doanh thu vẫn chưa thay đổi cho đến khi có giao dịch **delivery/billing** theo quy trình. Không dùng pegging graph làm bằng chứng FI posting.

## 11. Bộ kiểm thử chức năng UAT cho pegging và tác động lịch

Chạy trong **DEV/QA/simulation** với cùng mô hình NM-06 được cung cấp, đúng planning version/plant/product và các receipt/requirement được tạo theo dữ liệu bài tập. **Không tự nạp thêm receipt hoặc mở fixed pegging trên production**. Mỗi UAT có **expected vs actual, ảnh/đường dẫn Product View/Pegging Overview, order ID, ngày và quantity**.

| Test ID | Đầu vào/biến thể | Kỳ vọng cần xác minh |
|---|---|---|
| **U01 – Đọc Product View** | Chọn product/location/planning version đúng. | Đủ receipt, stock, requirement, dates, đúng selection rule. |
| **U02 – Pegging đơn cấp** | Requirement 10 EA, stock 6, receipt 4. | Quan hệ có tổng pegged qty 10 nếu cùng area và điều kiện cho phép; không cộng trùng. |
| **U03 – Dynamic re-pegging** | Thêm một nguồn phù hợp hoặc đổi date trong QA. | Dynamic relation có thể được tính lại; snapshot trước/sau phản ánh đúng strategy. |
| **U04 – Manually fixed pegging** | Tạo fixed pegging có quyền trong cùng area. | Manual link và pegged quantity được giữ theo quy tắc, không trùng allocation. |
| **U05 – Automatically fixed pegging** | Dùng heuristic được phê duyệt. | Kiểm fixed-type, scope, log và khác biệt với manual fixed. |
| **U06 – Khác pegging area** | Một stock ở account assignment của SO item khác. | Không ghép cross-segment; báo lý do rõ ràng. |
| **U07 – SO-M6 trước thỏa thuận** | Yêu cầu giao đủ 10 bộ item 10 ngày 24/06, X chỉ có 6. | Thiếu **4 X** cho mốc 24; phải đánh giá quantity/date. |
| **U08 – SO-M6 chia đợt** | Chấp thuận giao 6 bộ 24/06, 4 bộ 25/06. | Hai mốc demand và pegging được đối chiếu riêng; không tự đổi ATP confirmation. |
| **U09 – 4 X đến ngày 25** | Stock X 6 và receipt X 4 ngày 25. | Tổng đủ 10 X, còn kiểm giờ nhận/operation requirement để kết luận date feasibility. |
| **U10 – Biến thể X lùi 26** | Receipt X 4 bị trì hoãn thêm một ngày. | Phần **4 bộ SO-M6/item 10** at risk; **item 20** không bị ảnh hưởng bởi X. |
| **U11 – Tồn riêng MTO** | Thử dùng 4 bộ từ stock item 20 cho item 10. | Bị từ chối trong phạm vi dữ kiện MTO, lưu sales-order stock/pegging area evidence. |
| **U12 – BOM change X** | Khách duyệt bổ sung 1 X/bộ cho MO-M10. | Requirement X = **10**, tăng cost/bộ theo dữ kiện; không cộng X lần hai trong CO. |
| **U13 – MO-M20 independent** | Item 20 có 5 bộ sẵn 23/06, giao 25/06. | Receipt/demand item 20 đúng account assignment, không dùng cho item 10. |
| **U14 – B1 hiệu lực MO-06** | MO-06 phát hành 14/06, giữ B1 theo EC-06. | 100 thân + **200 G1** cho lắp ráp, không tự chuyển sang G2. |
| **U15 – B2 hiệu lực MO-07** | MO-07 phát hành 15/06, 10 bộ. | **10 thân + 20 G2**; không tính là demand của G1. |
| **U16 – G1 thiếu lúc phát hành** | Bản sao MO-06 chỉ có 190 G1. | Shortage ban đầu **10 G1** trên nhu cầu 200. |
| **U17 – G1 thêm cho làm lại** | Bổ sung requirement 6 G1 cho MO-06. | Nhu cầu tổng **206 G1**, shortage **16** trước bổ sung. |
| **U18 – G1 nhận thêm 16** | Bản sao bổ sung 16 G1. | Tổng cung 206 = nhu cầu 206, tồn cuối 0; không dùng 14 G1 ở nhánh chính. |
| **U19 – MES duplicate CF-16** | Xác nhận làm lại đến 14:20 và lặp 14:25. | Không tạo thêm 6 G1 issue hoặc dependent requirement trùng; kiểm material refs. |
| **U20 – MX-01 lịch chuẩn** | A 4h, maintenance 12–13, setup 1h, B 3h. | A **08–12**, setup **13–14**, B **14–17**; không overlap, đúng hạn. |
| **U21 – Đảo thứ tự** | Thử B trước A trên MX-01. | A bị trễ so hạn 12:00; không gọi đó là lịch đạt. |
| **U22 – Bảo trì tăng 30 phút** | Dừng máy thêm tới 13:30, có overtime. | Setup **13:30–14:30**, B **14:30–17:30**, trễ 30 phút. |
| **U23 – Không cho overtime** | Cùng downtime nhưng ca kết thúc 17:00. | B chuyển sang ca khả dụng tiếp theo; không tự bịa giờ ca sau. |
| **U24 – Lệnh gấp 60 phút** | A đã fixed 08–12 và resource không còn giờ trống. | Không chèn được vào 08–12; lập phương án capacity/ngày khác. |
| **U25 – DS pegging propagation** | Reschedule một receipt có linked demand. | Kiểm DS strategy cho fixed/dynamic relationships và alerts; không suy tự lan truyền nếu config không cho. |
| **U26 – Ẩn alert do profile** | Có late receipt nhưng alert profile/selection thiếu. | Không thấy alert không đồng nghĩa hết trễ; xem raw pegging dates. |
| **U27 – Pegging vs posted goods** | Lệnh đã có pegging nhưng chưa PGI/billing. | Không ghi đã giao hàng/doanh thu; phải kiểm SD/MM/FI thực. |
| **U28 – Convert receipt** | Planned order chuyển thành production order. | Truy predecessor/successor; không đánh dấu “mất supply” chỉ vì document ID đổi. |
| **U29 – Desired vs confirmed customer qty** | SO quantity khác confirmed qty trong test. | Xác định Planning Procedure lấy quantity nào để pegging, không tự dùng confirmed làm mặc định. |
| **U30 – Impact audit** | Lập danh sách đơn bị ảnh hưởng sau thay X date. | Có root event, version, as-of time, correct pegged portion, từng SO item và phê duyệt. |

### 11.1. Tiêu chí PASS/FAIL cụ thể

Một ca UAT **PASS** khi có cả:

- **Planning scope** đúng product/location/version/segment, kỳ và ngày giờ.
- **Pegging relationship** được đọc ở đúng cấp, lượng mỗi link hợp lý theo source element, không ghép sai do BOM hoặc account assignment.
- **Availability/need date** và **finite capacity** được kiểm riêng, nhất là các đợt giao cùng ngày nhận linh kiện.
- **Ảnh hưởng chỉ gồm các demand thực sự liên quan**, không tính các phần 6 bộ và 5 bộ không bị root X làm trễ.
- **SAP actual và SD commitment** được xác minh riêng nếu test có bước confirmation, GR, GI, billing.
- Có **evidence và kết luận sau test**, không chỉ ảnh một màn hình Pegging Overview.

Với **negative test**, kết quả **bị từ chối đúng** (ví dụ mượn tồn riêng item 20 cho item 10) là PASS, nếu hệ thống ngăn theo logic đã thiết kế hoặc quy trình thủ công dừng đúng với bằng chứng.

### 11.2. Biểu mẫu testcase

~~~text
Test ID / Scenario / Practice Case ID: nha-may
System / SAP Release / Planning Version / Client:
Product / Location / Pegging Area / Account Assignment:
Sales Order + Item + Schedule Line + Required Qty/Date:
Production/Planned Order Receipt + Qty + Available Date:
Dependent Requirement (BOM Component) + Qty + Need Date:
Stock/PO/PR Receipt + Qty + Available Date:
Pegging Type: Dynamic / Manual Fixed / Automatic Fixed:
Pegged Qty by Each Receipt-Requirement Link:
Resource / Operation / Calendar / Setup / Downtime:
Old Dates / New Dates / As-of Time / Time Zone:
Alert Profile and Quantity/Date Alerts:
Impacted SO/Item and Quantity; Explicitly Excluded Orders:
Confirmed Delivery Qty/Date; GR/GI/Billing Status (if applicable):
Expected Result / Actual Result / Delta:
Root Cause / Proposed Action / Decision Owner:
Evidence (Product View, Pegging Overview, DS Board, Order Context):
Tester / Timestamp / Result / Retest:
~~~

## 12. Bảng chẩn đoán sai lệch pegging thường gặp

| Triệu chứng | Nhóm nguyên nhân khả dĩ | Cách kiểm theo thứ tự |
|---|---|---|
| SO có demand nhưng không thấy receipt liên kết | Thiếu receipt; receipt khác version/segment; pegging chưa tính; selection ẩn | Kiểm Product View Elements, account assignment, pegging interval và logs. |
| Product View có tồn nhưng pegging báo shortage | Stock khác pegging area, stock type không usable, ngày tới sau need, pegging strategy | So product/location/version/special stock và availability. |
| Receipt lùi nhưng SO không hiện alert | Alert profile/threshold, confirmed-vs-desired qty, scope, dynamic pegging tái phân bổ | So date trực tiếp, profile, strategy và snapshot. |
| SO bị gắn sai production order | Dynamic pegging đã chạy lại hoặc fixed link được tạo nhầm, account assignment/mapping | Kiểm type M/A/D/C và original documents/sales order reference. |
| Một receipt xuất hiện nhiều dòng | Partial pegging tới nhiều requirements, nhiều planning elements hoặc join trùng | Tổng pegged by receipt, kiểm row IDs và không nhân bản quantity. |
| MO-M10 thiếu X sau khi khách duyệt | BOM/order component list chưa cập nhật hoặc effectivity sai | So approved change, dependent req X 10 và order master. |
| MO-06 bị chuyển G1 → G2 ngoài ý muốn | Áp hiệu lực B2 cho lệnh giữ B1 theo EC-06 | Kiểm BOM version, order BOM snapshot và approval. |
| MO-07 hiển thị trong danh sách thiếu G1 | Ghép sai theo product family thay vì thực component G2, join order không đúng | Kiểm 10 thân + 20 G2 của MO-07, loại khỏi G1 impact. |
| X tổng đủ nhưng đợt 25 vẫn trễ | Receipt có ngày 25 nhưng tới quá muộn cho start operation; setup, transport, QM | So exact timestamps, lead time và DS resource schedule. |
| DS board có B 17:30 nhưng không biết khách bị ảnh hưởng | Chưa truy receipt B tới pegged requirements, hoặc không có sales order trong nhánh | Mở pegging/context của receipt B, không tự đoán sales order. |
| A đã fixed mà thuật toán vẫn dời A | Fixed scheduling strategy, rescheduling settings, resource/calendar hay user action | Kiểm DS board fixed indicator/log và scope changed. |
| Fixed pegging không đổi sau heuristic | Manual fixed có tính bền, heuristic scope không áp, strategy không cho | Xác minh fixed type và ai tạo; không xóa link để “làm mới” thiếu phê duyệt. |
| SO-M6 item 10 được đề nghị dùng stock item 20 | Bỏ qua MTO account assignment, giao chéo tồn theo đơn | Kiểm special stock, SO item assignment và business policy. |
| Pegging report ghi đã giao 10 bộ nhưng SD chỉ GI 6 | Nhầm planning receipt/pegged qty với actual goods movement | Truy production GR, stock, delivery, GI và billing. |
| MES gửi lặp làm apparent material shortage | Backflush/posting hoặc dependent req được tạo trùng sau event duplicate | So CF-16 ID, material documents và dedup logic; không tự issue lại. |

### 12.1. Cây quyết định truy từ sự cố đến demand

~~~mermaid
flowchart TD
    A["Có shortage hoặc receipt/date trễ?"] --> B["Xác nhận source event, product/location/segment"]
    B --> C{"Tìm được receipt và pegging links?"}
    C -->|Không| D["Kiểm planning version, filter, strategy, master và receipt"]
    C -->|Có| E["Lấy tất cả pegged requirements và portions"]
    E --> F{"Requirement có parent order?"}
    F -->|Có| G["Truy order/PDS tới receipt thành phẩm"]
    G --> H["Tìm requirements cấp cao hơn, lặp theo BOM"]
    F -->|Không| I["Xác định sales order/forecast/independent requirement"]
    H --> I
    I --> J["Kiểm dates, DS finite schedule, ATP và nguồn thay thế"]
    J --> K["Báo ảnh hưởng theo SO/item/qty; loại trừ đúng segment"]
    D --> L["Báo thiếu bằng chứng, chưa kết luận đơn cuối"]
~~~

### 12.2. Phân công điều tra

| Vai trò | Cần xác nhận |
|---|---|
| **Materials Planner / MRP** | Receipt/requirement, shortage, stock type, purchase availability, BOM quantities. |
| **PP/DS Detailed Scheduler** | Resource calendar, setup, downtime, fixed operations, scheduling strategy và dates. |
| **Production/Process Owner** | Order status, năng lực thực tế, yield/QM, xác nhận ngày sản xuất khả thi. |
| **SD/Customer Service** | SO item/schedule line, ATP confirmation, ngày giao đã đồng ý và khách bị ảnh hưởng. |
| **MM/Purchasing** | PO/PR và xác nhận nhà cung cấp, 4 X đến ngày 25 hay bị lùi; dữ liệu receipt thực tế. |
| **Warehouse/EWM** | Stock by segment, goods receipt/issue, batch/serial, delivery và HU. |
| **SAP Functional/Integration** | Product/location mapping, planning procedure, PDS/BOM, order integration, change records và message failures. |
| **FI/CO** | Chứng từ thực, chi phí đơn, stock value và billing/COGS nếu phải kết luận tác động tiền. |

**Không thay đổi data master, fixed pegging hay ngày SO confirmed tùy ý để làm biểu đồ “hết đỏ”**. Mọi điều chỉnh phải được process owner phê duyệt và kiểm lại tác động chuỗi.

## 13. Bài tập thực hành: nhận diện đơn bị ảnh hưởng theo nha-may

Ba bài dưới đây dùng các **nhánh độc lập của PRACTICE_CONTEXT nha-may**. Mỗi bài có đề trước, phần tự đối chiếu sau. Không dùng số tồn, lệnh hay lịch của bài A để tính bài B hoặc C.

### 13.1. Đề A – Thiếu linh kiện X và tác động lên SO-M6

Đơn **SO-M6** của **KH-M**, item **10**, gắn với **MO-M10** sản xuất **10 bộ**. Khách đã duyệt bổ sung **1 linh kiện X/bộ** (giá X **10.000 đồng**), giá bán của item 10 giữ **150.000 đồng/bộ**. Có **6 X** sẵn và **4 X** chỉ về ngày **25/06/2026**. Khách đề nghị giao đủ 10 bộ vào **24/06**, sau đó chấp thuận **6 bộ giao 24/06, 4 bộ giao 25/06**.

Item **20** của cùng SO-M6 gắn **MO-M20**, có **5 bộ riêng** đã đủ từ **23/06**, giao hết **25/06**. Item 20 **không phải nguồn được phép cấp cho item 10**. Giả sử không có source X khác được phép sử dụng.

1. Xác định **requirement X**, lượng sẵn 24/06, lượng còn thiếu cho yêu cầu giao đủ ban đầu 10 bộ ngày 24/06.
2. Sau khi chấp thuận hai đợt, nêu **hai phần nhu cầu** cần theo dõi, và giải thích tại sao vẫn phải kiểm **giờ về của 4 X** khi cam kết giao 4 bộ ngày 25/06.
3. Với biến thể **4 X đến ngày 26/06** thay vì 25/06, lập danh sách **direct, indirect, at-risk, not affected**, theo đúng SO item và quantity.
4. Nếu planner thấy stock item 20 có 5 bộ, có được đổi pegging để cấp 4 bộ cho item 10 không? Cần lấy evidence gì?
5. Nêu hai loại bằng chứng cần kiểm ngoài pegging để xác nhận **đã giao 6 bộ ngày 24/06**.

### 13.2. Tự đối chiếu A

~~~text
Nhu cầu X của MO-M10   = 10 bộ × 1 X/bộ = 10 X
X sẵn để giao 24/06    = 6 X
Shortage cho 10 bộ 24/06 = 10 − 6 = 4 X

Đợt đã chấp thuận:
  24/06 = 6 bộ cần 6 X → có nguồn X theo số lượng
  25/06 = 4 bộ cần 4 X → nguồn X dự kiến tới ngày 25
  Total = 6 + 4 = 10 bộ; không có shortage cộng dồn nếu receipt đạt đúng thời điểm

Biến thể X đến 26/06:
  Directly affected      = receipt X 4 và dependent requirement X của MO-M10
  Indirectly affected    = MO-M10 cho phần 4 bộ
  Sales order at risk    = SO-M6/item 10, đợt 25/06, quantity 4 bộ
  Không bị sự cố X tác động = SO-M6/item 10 đợt 24/06 (6 bộ),
                             SO-M6/item 20 (5 bộ)
~~~

**Giải thích:** X về cùng ngày cần giao thành phẩm không đủ để kết luận **lịch từng giờ** khả thi. Phải so **receipt availability của X** với **component requirement time**, operations, quality/warehouse và delivery lead time. Nếu thiếu dữ liệu này, kết luận phù hợp là **có nguy cơ**; không tự ấn định ngày giao mới.

**Không dùng stock item 20**: kiểm **sales-order stock assignment, pegging area, document/item reference và ERP/warehouse stock segment**; đây là lỗi dùng nhầm tồn riêng dù cùng SO header.

**Bằng chứng thực giao:** production confirmation và **GR thành phẩm / tồn theo SO item**, sau đó **outbound delivery/PGI, billing/FI** nếu nghiệp vụ tương ứng đã post. Pegging chỉ là quan hệ planning, không chứng minh GI/billing.

### 13.3. Đề B – MX-01 có bảo trì và lệnh B trễ

Ngày **22/06/2026**, máy **MX-01** có ca **08:00–17:00**, dừng **12:00–13:00**, không sản xuất song song. Lệnh **A cần 4 giờ**, hạn **12:00**; **B cần 3 giờ**, hạn **17:00**; đổi sản phẩm cần **1 giờ liên tục**. Cả hai sẵn sàng từ đầu. Ở biến thể, dừng bảo trì kéo thêm **30 phút ngay sau 13:00**. A được cố định lịch **08:00–12:00**. Không có sales order ID hoặc BOM của B trong nhánh này.

1. Viết lịch chạy đạt hạn cho cả A và B khi bảo trì đúng 12:00–13:00.
2. Nếu bảo trì dài thêm 30 phút và có **tăng ca được duyệt**, khi nào B kết thúc? Trễ bao lâu so hạn?
3. Nếu **không có tăng ca**, có được khẳng định B kết thúc 08:00 hôm sau không? Vì sao?
4. Nếu một lệnh gấp 60 phút muốn chiếm 08:00–12:00, có thể chen vào khi A đã cố định không?
5. Trên PP/DS, muốn tìm **sales order có thể trễ do B** thì bắt đầu từ đối tượng nào? Có được gọi đây là **fixed pegging** chỉ vì A đã fixed lịch không?

### 13.4. Tự đối chiếu B

~~~text
Lịch gốc:
  A           08:00–12:00  (4 giờ, đúng hạn)
  Bảo trì     12:00–13:00  (1 giờ)
  Setup       13:00–14:00  (1 giờ liên tục)
  B           14:00–17:00  (3 giờ, đúng hạn)

Bảo trì thêm 30 phút:
  A           08:00–12:00
  Bảo trì     12:00–13:30
  Setup       13:30–14:30
  B           14:30–17:30 nếu được tăng ca
  Trễ so hạn B 17:00 = 30 phút
~~~

Không được tự đặt **08:00 ngày 23/06** là giờ hoàn thành của B trong phương án không tăng ca: tình huống **không cung cấp lịch ca tiếp theo và điều kiện setup qua ngày**. Cần xem resource calendar; theo dữ kiện, B chuyển tới **ca khả dụng tiếp theo** và phải báo lại ngày giao nếu cần.

Với A đã cố định 08:00–12:00, **không chèn được** lệnh gấp 60 phút vào khung đó; phải có phương án công suất/thỏa thuận hạn. **Fixed operation schedule ≠ fixed pegging relationship**.

Để tìm đơn bị ảnh hưởng do B, mở **DS Planning Board → order B/receipt B → Pegging Overview/Order Context → requirement(s) cấp cao**, kiểm **pegging quantity và required date**. Vì dữ kiện không có SO ID cho B, **không gán B với SO-M6 hay MO-06**.

### 13.5. Đề C – BOM G1/G2 và bản sao thiếu vật tư

Nhánh lắp ráp của NM-06 có **MO-06** phát hành **14/06**, sản xuất **100 bộ V6**, giữ **BOM B1** theo **EC-06**. B1 cần **2 vòng G1/bộ**. Tình huống còn có **MO-07** phát hành **15/06**, 10 bộ mới theo B2 cần **2 vòng G2/bộ**; MO-07 chỉ kiểm phiên bản trên bản sao, không cấp phát từ kho MO-06.

Trong **bản sao thiếu vật tư**, lúc phát hành MO-06 có **190 vòng G1**, sau đó cần **6 vòng G1** cho làm lại. Không có nguồn G1 nào khác ngoài phần bổ sung được duyệt.

1. Tính shortage G1 cho MO-06 **trước khi biết làm lại**.
2. Tính nhu cầu G1 tổng sau khi biết làm lại và số cần bổ sung.
3. Nếu bổ sung đúng **16 G1**, số dư cuối của bản sao là bao nhiêu?
4. Có được gộp demand G2 của MO-07 vào G1 shortage không? Khi truy pegging cần kiểm những trường gì để phân biệt?
5. Nhánh chính có 220 vòng G1 lúc đầu và còn 14 sau khi xuất 206. Có được cộng 14 này sang bản sao thiếu vật tư không?

### 13.6. Tự đối chiếu C

~~~text
B1 của MO-06: 100 bộ × 2 G1 = 200 G1
Nguồn G1 đầu trong bản sao       = 190 G1
Shortage ban đầu                = 200 − 190 = 10 G1

Làm lại cần thêm                = 6 G1
Tổng nhu cầu cuối              = 200 + 6 = 206 G1
Shortage trước bổ sung          = 206 − 190 = 16 G1
Nguồn sau bổ sung 16            = 190 + 16 = 206 G1
Số dư G1 cuối bản sao           = 206 − 206 = 0 G1
~~~

**MO-07 không thuộc shortage G1:** nó dùng **20 G2**, BOM **B2**, order khác, ngày hiệu lực khác. Cần kiểm **material code G1/G2, BOM/PDS, order ID, effectivity, planning version, pegging area**. Không cộng **14 G1 dư của nhánh chính** vào bản sao thiếu vật tư: hai nhánh có điều kiện tồn độc lập.

## 14. Checklist cuối cùng khi bàn giao kết quả phân tích pegging

| Kiểm soát | Bằng chứng tối thiểu |
|---|---|
| **Root event** | Receipt/requirement/order ID, product/location/segment, old/new quantity/date, timestamp. |
| **Pegging links** | Requirement/receipt IDs, type dynamic/fixed, pegged quantity từng link, cùng planning version/area. |
| **Multi-level trace** | Dependent requirement → order cha → receipt FG → SO item/schedule line. |
| **BOM/Production Version** | MO-M10 đã thêm X, MO-06 giữ B1 theo EC-06, MO-07 dùng B2/G2. |
| **Stock MTO** | Item 10 và item 20 không dùng nhầm tồn riêng của nhau. |
| **Finite schedule** | Resource MX-01, setup, maintenance, lịch A/B, fixed scheduling, overtime được duyệt. |
| **Quantity and date** | Shortage theo lượng **và** độ trễ theo timestamp, không chỉ cộng số EA. |
| **Alerts** | Profile/threshold và kết quả alerts; nhận diện các loại cảnh báo bị lọc. |
| **Business confirmation** | SO request vs ATP confirmed quantity/date, kịch bản giao đã được khách chấp nhận. |
| **Actual verification** | PP confirmation, MM stock/GR, SD delivery/GI/billing, FI/CO nếu yêu cầu kiểm thực tế. |
| **Impact exclusions** | Những item/order **không bị ảnh hưởng** kèm lý do (khác segment, BOM, resource). |
| **Decision** | Planner, buyer, production, sales owner; action, phương án thay thế, retest và sign-off. |

## 15. Những điều cần nhớ

1. **Pegging trả lời “nguồn nào đang phục vụ nhu cầu nào”**. Nó không tự thực hiện MRP, ATP, GI hoặc billing.
2. Phải đọc đúng **product/location/planning version/pegging area**, rồi mới kết luận receipt có thể dùng cho requirement.
3. **Dynamic pegging có thể đổi khi planning chạy lại**; **manual fixed pegging** có tính cố định khác và phải được quản lý có quyền.
4. Luôn kiểm **pegged portion**, tránh gọi toàn bộ sales order bị trễ chỉ vì một receipt con thiếu một phần.
5. Với **SO-M6**, sự cố X 4 chiếc ảnh hưởng **item 10/đợt 4 bộ**, không tự ảnh hưởng **item 20 có tồn riêng 5 bộ**.
6. Với **MO-06/MO-07**, **B1/G1 và B2/G2** là hai đường nhu cầu khác; không cộng bản sao tồn hay dùng BOM hiện tại thay BOM đã được chốt cho lệnh.
7. Với **MX-01**, **resource setup/downtime** quyết định lịch A/B; tìm sales order bị ảnh hưởng chỉ sau khi truy **receipt B → pegged demand**.
8. **Fixed scheduling** không phải **fixed pegging**; đổi thời gian trên DS board có thể tạo date alerts hoặc đổi quan hệ dynamic.
9. **Truy nhiều cấp cần đi qua BOM/order structure**; stock/receipt linh kiện không phải một liên kết pegging đơn cấp trực tiếp với SO FG.
10. Báo cáo tác động tốt phải nêu **root event, affected SO/item, quantity, need/availability time, scenario assumptions, excluded orders, evidence và owner**.

## Tài liệu tham khảo

Những tài liệu SAP sau dùng để tra cứu khái niệm và cách thao tác. Chọn **đúng phiên bản SAP S/4HANA/embedded PP/DS hoặc SAP APO** và kiểm **customizing thực tế**; một số trang SAP Help theo bản 2025 FPS01/FPS02 (cập nhật năm 2026), một số hướng dẫn Product View là mô tả màn hình cổ điển.

1. [SAP Help – Pegging in SAP S/4HANA PP/DS](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/02e4ab50135e0c0be10000000a423f68.html): pegging purpose, dynamic/fixed, pegging area, quantity/date alerts.
2. [SAP Help – Dynamic Pegging](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/862ac95360267614e10000000a174cb4.html): recalculation khi thay nguồn, nhu cầu và dates.
3. [SAP Help – Pegging Overview](https://help.sap.com/saphelp_scm700_ehp02/helpdata/EN/f2/dcab50135e0c0be10000000a423f68/content.htm): receipt, requirement, pegging quantity, type D/M/A/C, fixed vs actual.
4. [SAP Help – Product View](https://help.sap.com/saphelp_scm700_ehp02/helpdata/en/b6/2ec95360267614e10000000a174cb4/content.htm): Elements, Stock, Quantities, Periods và Pegging Overview.
5. [SAP Help – Pegging Strategy](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/892ac95360267614e10000000a174cb4.html): thứ tự gán receipt/stock cho các requirements.
6. [SAP Help – PP Planning Procedures](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/c82fc95360267614e10000000a174cb4.html): quantity desired/confirmed của customer requirement được dùng cho pegging.
7. [SAP Help – Considering Pegging Relationships](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/4fb3e524921d4b27e10000000a42189b-803.html): strategy khi scheduling/rescheduling orders có quan hệ fixed và dynamic.
8. [SAP Help – Considering Dynamic Pegging Relationships](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/064fc95360267614e10000000a174cb4-753.html): khi nào date propagation và re-pegging được xét.
9. [SAP Help – Displaying Pegging Relationships Between Orders](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/f44dc95360267614e10000000a174cb4.html): network view trong DS planning board và biểu diễn fixed/dynamic links.
10. [SAP Help – Monitoring PP/DS Alerts](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/4fb3e1b35882209de10000000a42189d.html): alert profile, date/time và quantity problems.
11. [SAP Help – SAP_PP_019 Creation of Fixed Pegging Relationships](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/402ac95360267614e10000000a174cb4.html): heuristic tạo fixed links và khả năng thực hiện nhiều cấp.
12. [SAP Help – Fixed Pegging and Net Requirements Calculation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/102ac95360267614e10000000a174cb4.html): hiệu ứng fixed pegging lên quyết định tăng/giảm receipts.
13. [SAP Help – List of PP/DS Related Transactions](https://help.sap.com/docs/SUPPORT_CONTENT/sapo/3354622890.html): danh mục /SAPAPO/RRP1–RRP4, /SAPAPO/PEG1, /SAPAPO/CDPS0.
14. [SAP Help – Selection Rule for the Product View](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/1730c95360267614e10000000a174cb4.html): filter categories và intervals có thể ẩn các phần tử.
15. [SAP Help – Integration of Pegging](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/2d52c95360267614e10000000a174cb4.html): pegging đa cấp và một số giới hạn khi aggregated requirements được sử dụng.

> **Ghi chú thực hành:** Bài dùng nguyên dữ kiện đúng của nhánh liên quan trong tình huống **nha-may / NM-06**. Những giả định mở rộng như “4 X chuyển sang 26/06”, ví dụ receipt R 20 EA và bảng pseudocode đã được đánh dấu **biến thể hoặc ví dụ độc lập**. Không trộn số liệu lắp ráp theo đơn SO-M6 với MO-06 hoặc lịch MX-01; không thực hiện thay đổi trên SAP production chỉ để đạt kết quả bài học.
