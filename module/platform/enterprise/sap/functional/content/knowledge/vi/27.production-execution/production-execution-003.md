# Phát hành lệnh cùng kiểm tra khả dụng vật tư và trạng thái thực hiện

## 1. Mục tiêu và phạm vi

Trong **SAP Production Planning (PP)**, một **lệnh sản xuất** (*production order*) chỉ thực sự có ý nghĩa điều hành khi có thể thực hiện theo đúng số lượng, ngày cần, định mức vật tư và khả năng của nguồn lực. Việc chọn **Release** là một quyết định nghiệp vụ: cho phép triển khai lệnh theo các quy tắc của hệ thống, đồng thời chuyển trách nhiệm từ lập kế hoạch sang thực hiện và kiểm soát sai lệch.

Bài học thuộc chương **Thực hiện sản xuất** trong năng lực **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Trọng tâm là **lệnh sản xuất rời rạc (discrete manufacturing) trong SAP ERP/SAP S/4HANA PP**. Giao diện SAP GUI/Fiori, ứng dụng, quy tắc kiểm tra và mã trạng thái chi tiết phụ thuộc phiên bản sản phẩm, quyền người dùng và cấu hình của doanh nghiệp.

Sau bài này, người học có thể:

1. Phân biệt lệnh kế hoạch, lệnh sản xuất, kiểm tra khả dụng vật tư và phát hành lệnh.
2. Kiểm tra dữ liệu chủ, nhu cầu thành phần, nguồn cung và các ràng buộc trước thời điểm phát hành.
3. Nhận diện thiếu vật tư; chọn giữ lệnh, đổi lịch, cấp bổ sung, chia lệnh hoặc phát hành theo ngoại lệ có thẩm quyền.
4. Đọc các **trạng thái thực hiện** của production order và liên hệ với confirmation, goods issue, goods receipt.
5. Đối soát số lượng/chứng từ giữa PP–MM–kho vận–CO/FI, điều tra chênh lệch và thiết kế tình huống kiểm thử chức năng.

> **Giới hạn quan trọng:** Các mã giao dịch SAP GUI và system status nêu dưới đây là những ví dụ thường gặp ở môi trường PP truyền thống. Tên app Fiori, phạm vi hoạt động của material availability check và điều kiện Release/TECO/Close cần xác nhận trên **hệ thống đã cấu hình**. Lệnh công đoạn trong PP-PI (*process order*) hoặc repetitive manufacturing có luồng tương tự về mục tiêu kiểm soát nhưng không đồng nhất mọi thao tác.

## 2. Những đối tượng dễ nhầm lẫn

| Đối tượng/hoạt động | Bản chất | Không được hiểu thành |
|---|---|---|
| **Planned order** | Đề xuất sản xuất từ MRP/lập kế hoạch, có số lượng và ngày | Lệnh sản xuất đã cho phép ghi nhận thực tế |
| **Production order** | Đối tượng thực thi gồm header, operations, components, dates, quantities, costs và trạng thái | Bằng chứng nguyên liệu đã tồn tại hoặc thành phẩm đã hoàn thành |
| **Reservation/component requirement** | Nhu cầu vật tư liên kết với lệnh để chuẩn bị xuất kho và lập kế hoạch | Chứng từ đã xuất kho hay bảo đảm vật tư luôn khả dụng |
| **Material availability check** | Kiểm tra khả năng đáp ứng component theo **ngày cần** và phạm vi kiểm tra đã cấu hình | Một phép đọc riêng tổng tồn kho hiện tại |
| **Capacity check** | Kiểm tra tải và năng lực work center/resource so với lịch sản xuất | Kiểm tra đủ vật tư; hai loại kiểm tra độc lập |
| **Release** | Thay đổi trạng thái nghiệp vụ cho phép bước thực hiện tiếp theo theo cấu hình | Goods issue, production confirmation hoặc goods receipt |
| **Goods issue (GI)** | Ghi nhận tiêu hao thành phần, thường movement type **261** cho production order | Hoàn thành lệnh hoặc nhập thành phẩm |
| **Confirmation** | Ghi nhận sản lượng tốt, phế phẩm, thời gian và hoạt động tại công đoạn/lệnh | Chứng từ nhập kho thành phẩm nếu không có cơ chế nhập tự động |
| **Goods receipt (GR)** | Nhập thành phẩm, thường movement type **101** theo production order | Bằng chứng tất cả công đoạn/chi phí đã được đóng |
| **TECO / CLSD** | Hoàn tất kỹ thuật / đóng lệnh theo vòng đời và chính sách | Đồng nghĩa với số lượng sản xuất và đối soát tài chính đều đúng |

Trong mô hình **make-to-stock**, lệnh phục vụ nhu cầu tồn kho; trong **make-to-order**, có thể gắn với sales order/segment tồn kho riêng. Vì thế cùng một lượng vật tư trên cùng plant chưa chắc có thể dùng cho mọi lệnh: phải kiểm tra **stock category, batch, special stock, storage location, ngày khả dụng và phân bổ**.

## 3. Luồng nghiệp vụ chuẩn và điểm kiểm soát

~~~mermaid
flowchart TD
    A[MRP / kế hoạch sản xuất] --> B[Tạo hoặc chuyển planned order thành production order]
    B --> C[Kiểm tra BOM, routing, work center, thời gian, số lượng]
    C --> D[Kiểm tra khả dụng vật tư và năng lực]
    D --> E{Thiếu vật tư hoặc nguồn lực?}
    E -->|Có| F[Phân tích shortage và điều chỉnh kế hoạch]
    F --> D
    E -->|Không hoặc được duyệt ngoại lệ| G[Phát hành lệnh - REL]
    G --> H[Chuẩn bị cấp vật tư và sản xuất]
    H --> I[GI thành phần / ghi nhận tự động nếu cấu hình]
    I --> J[Confirmation: sản lượng, scrap, thời gian]
    J --> K[GR thành phẩm và đối chiếu]
    K --> L[TECO, xử lý WIP/variance/settlement, Close khi đủ điều kiện]
~~~

Sơ đồ thể hiện **trình tự kiểm soát khuyến nghị**, không áp đặt thứ tự tuyệt đối cho mọi doanh nghiệp. Ví dụ: khi cấu hình **backflush**, GI có thể phát sinh cùng lúc với confirmation; khi cấu hình **automatic GR**, nhập thành phẩm có thể được thực hiện tại một bước xác nhận phù hợp. Một lệnh cũng có thể có nhiều lần GI, confirmation và GR trong suốt quá trình.

### 3.1. Ai thực hiện việc gì?

| Vai trò | Quyết định/tác vụ | Bằng chứng cần lưu |
|---|---|---|
| Production planner | Tạo/chuyển lệnh, kiểm tra ngày–số lượng–nguồn lực, yêu cầu Release | Số production order, lịch dự kiến, log kiểm tra |
| Material planner / MRP controller | Kiểm tra nhu cầu component, đơn mua, tồn khả dụng và ngoại lệ | Phân tích stock/requirements, mã shortage, thời hạn bổ sung |
| Purchasing | Xác nhận PO và ngày nhận nguyên liệu thiếu | PO, confirmation NCC, ASN/GR nếu có |
| Warehouse / logistics | Xác nhận vị trí hàng, lot/batch, cấp phát và thời điểm giao vật tư | Phiếu chuẩn bị hàng, material document GI/GR |
| Shop-floor supervisor | Xác nhận nguồn lực thực tế, thao tác công đoạn, sản lượng/scrap | Confirmation, lý do dừng máy/sai lệch |
| Quality | Kiểm tra batch/status chất lượng và điều kiện chấp nhận | Kết quả kiểm tra, quyết định sử dụng nếu có |
| CO/FI | Theo dõi chi phí thực tế, WIP, variance, settlement theo kỳ | Chứng từ vật tư/tài chính, báo cáo order cost |
| Người có thẩm quyền Release | Phê duyệt phát hành hoặc ngoại lệ thiếu vật tư theo quy định | Dấu vết phê duyệt/nhật ký thay đổi |

**Nguyên tắc phân quyền:** người lập lệnh không nhất thiết có quyền phát hành hàng loạt; việc cho phép release khi còn shortage cần có quy tắc và trách nhiệm rõ ràng, đặc biệt với đơn hàng ưu tiên khách hàng hoặc vật tư kiểm soát chất lượng.

## 4. Chuẩn bị dữ liệu chủ và điều kiện trước Release

Một thông báo "thiếu vật tư" có thể phản ánh tình trạng vật lý, nhưng cũng có thể do BOM sai, ngày nhận chưa cập nhật hoặc phạm vi kiểm tra chưa đúng. Trước khi can thiệp thủ công, cần xác nhận:

| Thành phần | Dữ liệu cần kiểm tra | Rủi ro nếu sai |
|---|---|---|
| **Material master** | Mã sản phẩm/linh kiện, plant, đơn vị tính, planning strategy, procurement type, thông tin kiểm tra khả dụng | Sai phân đoạn tồn kho, sai UoM, nhu cầu không xuất hiện đúng |
| **BOM** | Component, quantity/base quantity, alternative BOM, ngày hiệu lực, scrap, phantom/substitute | Thiếu/thừa nhu cầu, dùng component đã hết hiệu lực |
| **Production version** | Liên kết BOM và routing phù hợp theo plant, sản phẩm, lot size và thời gian | Lệnh dùng công thức/sơ đồ sản xuất sai |
| **Routing/work center** | Operations, thời gian chuẩn, số nguồn lực, lịch làm việc, năng lực | Lệnh đủ vật tư nhưng không đủ giờ máy/nhân công |
| **Order type & parameters** | Loại lệnh, quy tắc release, scheduling, kiểm tra vật tư/công suất, xác nhận, costing | Thiếu vật tư nhưng vẫn release hoặc bị chặn ngoài mong đợi |
| **Stock & receipts** | Unrestricted stock, blocked/QI stock, special stock, batch, open PO/stock transfer, expected receipt date | Tưởng có đủ hàng dù chưa thể cấp vào ngày cần |
| **Reservations / issues khác** | Nhu cầu của lệnh khác, lịch xuất, lượng đã cấp và tồn còn mở | Phân bổ cùng lượng tồn cho nhiều production orders |
| **Warehouse / EWM** | Storage location, staging, bin, HU và tình trạng warehouse task nếu tích hợp | ATP đạt nhưng vật tư không đến đúng vị trí sản xuất |

Với component có kiểm soát batch, serial, hạn dùng hoặc chất lượng, phải kiểm tra **đúng chủng loại và trạng thái sử dụng**. Tồn kho đang kiểm định không mặc nhiên cấp được cho sản xuất; chi tiết phụ thuộc chính sách kho và scope of check.

### 4.1. Tách kiểm tra vật tư và kiểm tra năng lực

| Kiểm tra | Câu hỏi | Kết luận đúng |
|---|---|---|
| Vật tư | Mỗi component có đủ lượng **đúng ngày cần** không? | Có/thiếu theo danh sách thành phần, lượng và ngày |
| Năng lực | Work center có đủ giờ khả dụng theo lịch và thời gian thao tác không? | Có/quá tải theo công đoạn, work center và time bucket |
| Tính thực thi tại xưởng | Nhân sự, dụng cụ, chất lượng, khu vực cấp phát đã sẵn sàng chưa? | Có/ngoại lệ thao tác thực địa |

Ví dụ lệnh có đầy đủ linh kiện A/B nhưng công đoạn đóng gói đã kín lịch 3 ngày: **material availability = đủ** không giải quyết được **capacity overload**. Nếu đổi lịch để xử lý công suất, phải kiểm tra lại vật tư theo **ngày yêu cầu mới**.

### 4.2. Hiểu đúng cách hệ thống đánh giá khả dụng

Phần kiểm tra có thể phụ thuộc **checking group**, **checking rule**, **scope of check**, loại lệnh, thời điểm kiểm tra (tạo lệnh/phát hành/kiểm tra thủ công), loại receipts được tính và loại requirements được loại trừ. Doanh nghiệp có thể cấu hình hệ thống cảnh báo thiếu, chặn release, hoặc cho release dù thiếu với ngoại lệ đã kiểm soát.

Không đánh giá bằng công thức đơn giản "có tồn kho 120 chiếc lớn hơn nhu cầu 100 chiếc, vậy chắc chắn đủ": 120 chiếc có thể đang có nhu cầu ưu tiên khác, nằm trong kho chặn, có ngày không phù hợp, hoặc thuộc phân đoạn special stock khác. Khi minh họa phép tính định lượng, có thể dùng:

~~~text
Lượng khả dụng sơ bộ tại ngày D
  = Tồn thực sự dùng được đầu kỳ
  + Receipts đủ điều kiện đến trước hoặc tại D
  - Requirements đã cam kết trước hoặc tại D

Thiếu sơ bộ component = MAX(0, Nhu cầu component của lệnh - Khả dụng sơ bộ)
~~~

Đây là **công thức đối soát chức năng ở mức đơn giản**, không thay thế logic ATP/material availability check của SAP. Các thứ tự ưu tiên requirement, quy tắc tích lũy theo ngày, scope of check và phân đoạn tồn kho có thể làm kết quả SAP khác phép cộng tổng hợp.

## 5. Thao tác phát hành production order

Các bước điển hình khi dùng SAP GUI có thể liên quan **CO01** (tạo), **CO02** (thay đổi/phát hành), **CO03** (hiển thị), **COHV** (xử lý lệnh hàng loạt) hoặc các app Fiori tương đương nếu môi trường đã kích hoạt. Với lệnh sinh từ MRP, người lập kế hoạch có thể **chuyển planned order thành production order** theo chức năng hệ thống đã triển khai. Không nên giả định mọi ứng dụng hoặc menu có cùng tên ở mọi phiên bản.

### Bước 1 — Xác định phạm vi lệnh

Kiểm tra số lệnh, material, plant, sản lượng, basic start/finish, scheduled dates, order type, production version, order component list và operations. Xác nhận lệnh chưa bị nhân đôi sau khi chuyển planned order; nếu là make-to-order, kiểm tra liên kết sales order và stock segment.

### Bước 2 — Đối soát BOM/routing và nhu cầu component

Mở danh sách component của lệnh, xem lượng yêu cầu, requirement date, storage location, backflush indicator, lượng đã xuất, còn phải xuất và reservation. Không lấy BOM hiện hành để kết luận chắc chắn lệnh cũ dùng đúng BOM đó: dữ liệu component có thể đã được sao chép vào lệnh tại thời điểm tạo và có thể được điều chỉnh có kiểm soát.

### Bước 3 — Chạy kiểm tra khả dụng

Thực hiện kiểm tra theo chức năng **material availability** dành cho lệnh. Đọc **danh sách thiếu**, quantity, date, plant, storage location và phần giải thích nguồn cung. Nếu có chênh lệch, so với danh sách tồn và nhu cầu theo thời gian (ví dụ stock/requirements view **MD04** trong môi trường SAP GUI), sau đó xác nhận PO, STO, tồn đã giữ cho lệnh khác, và khả năng cấp phát thực tế. Với vật tư batch-managed, xem hạn chế batch/quality trước khi kết luận.

Đối chiếu thêm kiểm tra công suất và trạng thái thực địa. Không sửa component requirement xuống thấp hơn BOM chỉ nhằm làm báo cáo thiếu vật tư biến mất.

### Bước 4 — Ra quyết định khi thiếu vật tư

| Lựa chọn | Khi phù hợp | Bước kiểm soát cần có |
|---|---|---|
| **Đổi lịch lệnh** | Component có ngày nhập đáng tin nhưng đến sau ngày cần | Reschedule operations, cập nhật cam kết giao, chạy lại ATP/capacity |
| **Mua/chuyển kho bổ sung** | NCC/kho khác có hàng đúng hạn | Xác nhận PO/STO, vận tải, chất lượng, cập nhật receipt thực tế |
| **Chia lệnh hoặc sản xuất phần khả thi** | Có thể đáp ứng một phần mà không phá vỡ batch/lot/yêu cầu khách hàng | Phân bổ lại số lượng và reservation, giữ truy vết lô/lệnh, kiểm tra lại |
| **Thay thế component** | Có vật tư tương đương **được phê duyệt kỹ thuật/chất lượng** | BOM/định mức/engineering change, costing, batch traceability |
| **Dùng nguồn lực khác/tăng ca** | Vướng công suất thay vì vật tư | Phê duyệt capacity, kiểm tra ảnh hưởng chi phí và lịch |
| **Phát hành có ngoại lệ** | Chính sách cho phép release trước, component chắc chắn sẽ đến kịp bước sử dụng | Ghi rõ thiếu bao nhiêu, owner, ngày bù, quyết định phê duyệt và theo dõi |
| **Giữ lệnh ở trạng thái chưa Release** | Thiếu trọng yếu, không có ngày bù đáng tin | Escalation tới kế hoạch, mua hàng và kinh doanh |

**Cảnh báo quan trọng:** Tình trạng shortage **không mặc nhiên ngăn phát hành** ở mọi hệ thống. Hành vi chặn hay cảnh báo phụ thuộc release control và cấu hình kiểm tra. Người dùng phải đối chiếu log kiểm tra với **trạng thái cuối cùng của lệnh**, tránh giả định đã thấy cảnh báo nghĩa là lệnh vẫn chưa được release.

### Bước 5 — Release, xác minh trạng thái và truyền thông

Người có quyền phát hành lệnh theo quy trình phê duyệt. Kiểm tra trạng thái thực tế có **REL** nếu đã release thành công, đồng thời xem thông điệp thiếu vật tư/công suất còn tồn tại. Lưu dấu vết mã lệnh, người thao tác, thời điểm, exception và thời hạn xử lý. Gửi thông tin đúng lệnh/phiên bản đến warehouse và xưởng; nếu có EWM/MES, xác nhận luồng staging và giao tiếp hoạt động.

### Bước 6 — Theo dõi đến hoàn tất

Sau Release, giám sát cấp phát (GI), hoàn thành công đoạn (confirmation), phế phẩm/rework, nhập thành phẩm (GR), tồn WIP, chi phí thực tế và thời điểm TECO/Close. Mỗi lần phát sinh exception ảnh hưởng số lượng/ngày giao, người điều phối cập nhật kế hoạch theo quy trình thay đổi.

## 6. Ví dụ định lượng: lệnh 100 thành phẩm thiếu 20 linh kiện B

Tình huống **giả định** của nhà máy P01 sản xuất 100 bộ **KIT-01**. Mỗi bộ cần **2 chiếc COMP-A** và **1 chiếc COMP-B**; giả định không có scrap/BOM scrap, chênh lệch đơn vị tính hoặc tồn WIP. Toàn bộ nhu cầu component ban đầu rơi vào đầu ngày **D1**. Chỉ xét cùng plant và stock category có thể xuất cho lệnh; chưa tính thêm receipts trước D1.

| Chỉ số | COMP-A (chiếc) | COMP-B (chiếc) |
|---|---:|---:|
| Tồn vật lý dùng được tại D1 | 230 | 88 |
| Đã cam kết cho các lệnh khác đến D1 | 30 | 8 |
| Receipts đủ điều kiện trước hoặc tại D1 | 0 | 0 |
| **Khả dụng sơ bộ cho lệnh KIT-01** | **200** | **80** |
| BOM cho 100 KIT-01 | 200 | 100 |
| **Thiếu cho KIT-01 tại D1** | **0** | **20** |

Diễn giải:

- COMP-A: 230 − 30 = **200** chiếc khả dụng, đúng nhu cầu 100 × 2.
- COMP-B: 88 − 8 = **80** chiếc khả dụng, thiếu 100 − 80 = **20** chiếc.
- Trực tiếp thấy **88 chiếc B đang có trên kho** không có nghĩa B đủ cho lệnh 100; 8 chiếc đã được cam kết cho nhu cầu khác.

Planner kiểm tra nguyên nhân: PO bổ sung B có đến kịp D1 không, 8 chiếc đã cam kết có được ưu tiên lại hợp lệ không, có batch tồn khác đủ điều kiện không. Nếu không có nguồn thay thế trước D1, planner phải xin quyết định nghiệp vụ.

### 6.1. Phương án kiểm soát: chia tiến độ 80 + 20

Giả định NCC xác nhận cung cấp **20 chiếc B vào D2**, ngày D2 vẫn đáp ứng cam kết giao 20 bộ cuối; công suất D1 và D2 đủ. Doanh nghiệp quyết định điều chỉnh tiến độ thành **80 bộ ở D1** và **20 bộ ở D2**, có thể bằng hai lệnh sản xuất hoặc lệnh với lịch cấp phát nhiều đợt **nếu hệ thống và quy trình thực tế hỗ trợ**.

| Giai đoạn | Cấp COMP-A | Cấp COMP-B | Nhập KIT-01 | Ghi chú |
|---|---:|---:|---:|---|
| D1 — 80 bộ | 160 | 80 | 80 | Đủ khả dụng sau khi giữ cam kết cho lệnh khác |
| D2 — nhận 20 B từ PO | 0 | 0 | 0 | Chứng từ nhập nguyên liệu làm tăng tồn B |
| D2 — 20 bộ | 40 | 20 | 20 | Kiểm tra lại ngày yêu cầu và lượng trước khi release/cấp |
| **Tổng** | **200** | **100** | **100** | Đúng BOM 2A + 1B/bộ |

**Đối chiếu tồn vật lý với phần cam kết khác**, giả định không có giao dịch nào khác trong hai ngày:

| Chỉ số | Sau khi sản xuất 80 bộ D1 | Sau khi nhận 20 B và sản xuất 20 bộ D2 |
|---|---:|---:|
| COMP-A tồn vật lý | 230 − 160 = **70** | 70 − 40 = **30** |
| COMP-B tồn vật lý | 88 − 80 = **8** | 8 + 20 − 20 = **8** |
| Cam kết lệnh khác giữ nguyên | A = 30; B = 8 | A = 30; B = 8 |
| Còn khả dụng cho yêu cầu chưa phân bổ | A = 40; B = 0 | A = 0; B = 0 |
| Thành phẩm KIT-01 nhập cộng dồn | 80 | 100 |

Kết quả logic: tổng 100 KIT đã nhập; component còn trên kho A30 và B8 tương ứng đúng lượng đã giữ cho các lệnh khác. Việc tách lịch không làm mất nhu cầu 20 bộ hay "giải phóng" nhầm 8 chiếc B đã cam kết.

**Điều kiện để phương án hợp lệ:** kiểm tra số lượng tối thiểu/lot size, ngày hiệu lực BOM, tính khả thi công đoạn, sức chứa kho, tracing component, xác nhận NCC, quyền thay đổi lệnh và cam kết giao khách hàng. Nếu hàng B đến trễ hơn ngày cần thực tế của 20 bộ, thiếu vật tư vẫn còn và phải điều chỉnh tiếp.

### 6.2. Đối soát chứng từ phát sinh

Giả định luồng **GI thủ công + confirmation + GR thủ công**, movement type điển hình:

| Nghiệp vụ | Mã chuyển động thường gặp | Chứng từ và lượng trong ví dụ |
|---|---|---|
| Cấp phát A cho lệnh ngày D1 | **261** | GI 160 chiếc A |
| Cấp phát B cho lệnh ngày D1 | **261** | GI 80 chiếc B |
| Xác nhận công đoạn/sản lượng D1 | Confirmation | Yield 80 KIT, scrap 0 |
| Nhập kho thành phẩm D1 | **101** theo order | GR 80 KIT |
| Nhận B từ PO ngày D2 | **101** theo PO | GR 20 chiếc B, không phải GR thành phẩm |
| Cấp phát cho phần D2 | **261** | GI 40 A + 20 B |
| Xác nhận hoàn tất D2 | Confirmation | Yield 20 KIT, scrap 0 |
| Nhập kho thành phẩm D2 | **101** theo order | GR 20 KIT |

Một mã movement type 101 có thể được dùng ở **nhập nguyên liệu từ PO** hoặc **nhập thành phẩm từ production order**; phải đọc **tham chiếu đối tượng** của material document, không suy từ mã movement type rằng mọi lần 101 là cùng nghiệp vụ.

Nếu bật backflush hoặc automatic GR, một số material document có thể sinh ngay khi xác nhận công đoạn; khi đó **không đăng thủ công lần nữa** vì sẽ gây xuất/nhập trùng. Hủy/đảo chứng từ cần theo quan hệ tham chiếu; movement type đảo chiều thường gặp là **262** cho 261 và **102** cho 101, nhưng phải xử lý toàn bộ tác động warehouse, confirmation và accounting theo cấu hình.

### 6.3. Tác động chi phí minh họa

Giả định giá trị để kiểm chứng lượng nguyên liệu xuất theo order: **A = 50.000 VND/chiếc**, **B = 120.000 VND/chiếc**; dùng một mức định giá thống nhất cho toàn bộ kỳ ví dụ.

~~~text
Tổng tiêu hao A = 200 × 50.000  = 10.000.000 VND
Tổng tiêu hao B = 100 × 120.000 = 12.000.000 VND
Tổng chi phí vật tư minh họa        = 22.000.000 VND
Chi phí vật tư quy đổi một KIT       =    220.000 VND
~~~

Đây chỉ là phần **material consumption**. Chi phí hoạt động (labor/machine), overhead, scrap, đánh giá WIP và variance chưa được cộng; giá trị hạch toán thực tế còn tùy price control, valuation, account determination và cấu hình CO/FI. **Release không tự hạch toán 22 triệu VND**. Chi phí phát sinh ở các bước thực thi và kỳ kế toán theo chứng từ tương ứng.

## 7. Đọc trạng thái lệnh đúng ngữ nghĩa

Trong SAP, production order có thể có **nhiều system status cùng lúc**; các trạng thái không phải là một biến đơn có thể đọc theo chuỗi một chiều. Người dùng cũng có thể thấy **user status** do doanh nghiệp cấu hình, độc lập với system status.

| Status thường gặp | Diễn giải | Cần kiểm tra thêm |
|---|---|---|
| **CRTD** | Lệnh đã tạo, chưa được release | Lệnh đã tính lịch, BOM/routing hợp lệ chưa? |
| **REL** | Lệnh đã release | Có thiếu vật tư/công suất còn mở không? Đã bắt đầu ghi thực tế chưa? |
| **MANC** | Thông tin cho biết vật tư chưa được kiểm tra theo cơ chế tương ứng | Có cần chủ động chạy kiểm tra trước release không? |
| **MSPT** | Có thiếu vật tư theo kết quả kiểm tra | Thiếu component nào, tại ngày nào, số lượng bao nhiêu? |
| **MACM** | Kết quả kiểm tra ghi nhận vật tư cam kết/đủ theo quy tắc tương ứng | Có thay đổi tồn, receipts, lịch hoặc yêu cầu từ lúc kiểm tra không? |
| **PCNF** | Đã xác nhận một phần | Operation nào, yield/scrap bao nhiêu, còn open confirmation không? |
| **CNF** | Đã có final confirmation theo ngữ nghĩa áp dụng | Sản lượng thực tế có đạt kế hoạch không? Có thiếu GR/GI không? |
| **PDLV** | Giao/nhập thành phẩm một phần theo logic status hệ thống | GR đã đăng bao nhiêu, có tolerance/indicator không? |
| **DLV** | Được hệ thống đánh dấu delivered theo quy tắc delivery | Đã kiểm tra quantity, batch, quality và stock type chưa? |
| **TECO** | Hoàn tất kỹ thuật, kết thúc trách nhiệm kế hoạch thường lệ | Có open reservations, lỗi GI/GR, WIP, variance cần xử lý không? |
| **CLSD** | Đóng lệnh sau các bước hoàn tất theo chính sách | Settlement và đối soát cuối kỳ đã hoàn tất chưa? |

Các trạng thái liên quan **material check** (ví dụ MANC/MSPT/MACM) và cách hiển thị phụ thuộc chức năng, thời điểm chạy và cấu hình; không lấy riêng một status để kết luận lượng có thể xuất kho theo từng batch. Trạng thái REL cũng có thể **đồng tồn tại** với thông báo thiếu vật tư nếu chính sách cho phép release có cảnh báo.

### 7.1. Những kết luận sai thường gặp

**Sai:** **REL** = "đã có vật tư". **Đúng:** REL chỉ phản ánh release; phải kiểm tra component availability và lượng GI thực tế.

**Sai:** **CNF** = "nhập đủ thành phẩm". **Đúng:** Confirmation là xác nhận thao tác/sản lượng; GR và status delivered có luồng riêng, trừ khi tích hợp tự động. Final confirmation cũng có thể kết thúc phần xác nhận còn lại dù sản lượng thực tế thấp hơn planned yield.

**Sai:** **DLV** = "mọi chi phí đã hạch toán và lệnh được đóng". **Đúng:** Delivery liên quan số lượng/nhập theo logic của order, không chứng minh settlement hay quyết toán variance.

**Sai:** **TECO** = "không còn sai sót và tự hoàn thành tất cả bút toán". **Đúng:** TECO phản ánh kết thúc kỹ thuật và ảnh hưởng đến kế hoạch/chức năng theo cấu hình; các chứng từ sai, thiếu hoặc WIP/variance vẫn có thể phải xử lý riêng.

### 7.2. Bảng diễn giải tình huống trạng thái

| Tình huống quan sát | Kết luận nghiệp vụ hợp lý | Bước xác minh tiếp |
|---|---|---|
| **CRTD** và log thiếu B | Chưa release; chưa có đủ B theo kiểm tra | Tồn, open PO, scope of check, ngày cần |
| **REL** kèm shortage B | Release đã xảy ra dù thiếu được cảnh báo/ghi nhận | Quy tắc release; người phê duyệt ngoại lệ; kế hoạch bù |
| **REL + PCNF**, GR 80/100 | Lệnh đang thực hiện một phần | Còn 20 cần confirm/GR? Có component mở? |
| **REL + CNF**, GR 80/100 | Đã final-confirm nhưng thành phẩm chưa nhập đủ số kế hoạch | Đối chiếu actual yield, scrap, GR, điều chỉnh planned qty/variance nếu hợp lệ |
| **DLV** nhưng chưa **TECO** | Thành phẩm có thể đã nhập theo quy tắc delivered nhưng chưa hoàn tất kỹ thuật | Open item, chi phí, kiểm tra điều kiện TECO |
| **TECO** nhưng có giá trị WIP/chi phí chưa settle | Kết thúc kỹ thuật không thay việc kế toán cuối kỳ | Kiểm tra settlement, variance và chính sách close |

**Không suy ngược từ trạng thái cuối về toàn bộ lịch sử.** Khi nghi ngờ phải mở change documents/status history, confirmations, material documents và chứng từ kế toán liên quan.

## 8. Kiểm chứng liên phân hệ sau phát hành

### 8.1. PP ↔ MM / Warehouse

Số lượng component planned và thực tế cần đối chiếu theo **material, plant, storage location, batch, UoM, order, movement date và document reference**:

~~~text
Lượng component chưa cấp theo phép tính sơ bộ
  = Required quantity đã điều chỉnh
    - GI tiêu hao thuần đã cấp cho order

Thành phẩm nhập thuần cho lệnh
  = Tổng GR hợp lệ - Tổng GR reversals liên quan
~~~

Phép tính phải xác định rõ cách SAP đang thể hiện **withdrawn quantity, backflush, scrap, reservation clearing** và các điều chỉnh trước khi áp dụng; không trừ xuất kho hai lần nếu lượng đã được phản ánh trong key figure hoặc trường đang kiểm tra.

Ví dụ ở mục 6: order yêu cầu A200/B100 và GI thuần A200/B100, nghĩa là lượng nguyên liệu đã cấp đủ theo BOM giả định. Nếu confirmation yield100 nhưng GR chỉ80, **còn 20 KIT chưa được nhập hoặc có chênh lệch báo cáo**, phải xem production order và material documents trước khi quyết định tạo GR bổ sung.

### 8.2. PP ↔ CO/FI

Mỗi nghiệp vụ có dấu vết khác nhau:

| Sự kiện | Tác động quản trị/hạch toán thường gặp | Lưu ý kiểm chứng |
|---|---|---|
| Tạo/Release order | Có đối tượng tập hợp chi phí và planned costs nếu tính giá | Release đơn thuần không chứng minh actual posting |
| GI 261 cho order | Giảm tồn component; ghi nhận giá trị tiêu hao vào order theo định khoản | Đọc material/accounting documents, kiểm tra order cost |
| Confirmation | Ghi nhận yield, scrap, work time; có thể phát sinh activity allocation và backflush | Tránh suy mọi confirmation đều ghi một bút toán giống nhau |
| GR 101 thành phẩm | Tăng tồn thành phẩm; giảm/đối ứng giá trị tại order theo quy tắc định giá | Kiểm tra price control, movement reference và kỳ ghi sổ |
| TECO/period-end | Căn cứ cho bước đánh giá WIP, variance, settlement theo quy trình | Không mặc nhiên settle tự động ngay khi TECO |
| Reversal GI/GR/confirmation | Điều chỉnh số lượng và có thể đảo các giá trị liên quan | Cần xem cả linked postings, không tự xóa lịch sử |

**Đối soát 3 chiều:** (1) số planned theo BOM/order; (2) actual material documents + confirmations; (3) actual costs/settlements theo CO/FI. Nếu ba số không trùng, phân loại chênh lệch do **lượng, giá, thời điểm, đơn vị, scrap/rework, reversals, hay dữ liệu chủ**.

### 8.3. PP ↔ SD/ATP / giao hàng

Với sản phẩm làm theo đơn, kiểm tra order liên kết sales order, ngày hẹn giao, stock segment và khả năng giao từ tồn thành phẩm phù hợp. GR đã có nhưng stock nằm trong quality inspection hoặc special stock khác thì không tự động đủ điều kiện giao cho đơn bán.

Với sản phẩm làm để tồn kho, đối chiếu kế hoạch cung ứng, tiến độ order release/GR với MRP và tồn mục tiêu. Mọi trì hoãn đến mức ảnh hưởng khách hàng phải phản ánh lại thời hạn supply; không chỉ thay status lệnh cho "xanh" báo cáo.

## 9. Tình huống lỗi thường gặp và cách truy nguyên

| Hiện tượng | Khả năng nguyên nhân | Cách kiểm chứng |
|---|---|---|
| Có tồn kho vật tư nhưng availability check báo thiếu | Stock ở plant/sloc khác, batch bị chặn, nhu cầu khác chiếm, ngày cần sớm, scope of check | Kiểm tra segment, dates, stock category, demand/receipt timeline và log ATP |
| Material check trước Release đủ nhưng xưởng báo thiếu | Đã có requirement mới; giao dịch kho xảy ra sau check; hàng chưa staged tới line | Chạy lại kiểm tra; đối chiếu current stock, timestamp, EWM/WM |
| Lệnh không Release được | Quyền thao tác, thiếu material/capacity với chính sách chặn, thiếu master data hoặc lỗi xử lý | Đọc thông báo chi tiết, user authorization, order log và release control |
| Có thiếu vật tư mà lệnh vẫn **REL** | Hệ thống cảnh báo nhưng cho Release; thay đổi sau lần check | Rà soát rule, status history và phê duyệt ngoại lệ |
| GI vượt BOM hoặc xuất kho 2 lần | Backflush + GI thủ công; BOM/quantity sai; rework không kiểm soát | Đối chiếu GI 261/262 theo order, confirmation, backflush indicator |
| **CNF** nhưng nhập thành phẩm chưa đủ | GR thủ công chưa đăng; scrap; final confirmation thấp hơn kế hoạch | So actual yield/scrap, GR 101/102, delivery status |
| Có GR thành phẩm nhưng GI component thiếu | Backflush lỗi; thao tác bỏ sót; stock/batch không cho xuất | Kiểm tra posting errors, reservations, cost, material documents |
| **TECO** vẫn còn số dư/variance | Chưa chạy bước cuối kỳ, phát sinh chi phí muộn, lỗi settlement rule | So order balance, WIP/variance, settlement và kỳ kế toán |
| Kết quả lệch đơn vị | BOM theo kg còn nhập kho theo piece; conversion/scrap sai | Đối chiếu base UoM và alternative UoM; kiểm tra BOM base qty |

### 9.1. Trình tự khoanh vùng lỗi

1. Chốt **mã production order, material, plant, period** và thời điểm phát sinh sự cố.
2. Chụp hoặc lưu **system/user status thực tế** và thông báo lỗi; đọc change/status history.
3. Xem **component list + requirement dates + reservation + material check result**.
4. So stock/requirements và **PO/STO/GR/GI** liên quan theo thời điểm; phân biệt posting date và document date.
5. Đối chiếu **confirmation** (yield, scrap, time), GI/GR thuần sau reversals và order costs.
6. Xác định lỗi thuộc **master data, customizing, integration, phân quyền hay thao tác**, giao owner và thử lại trên tình huống kiểm soát.

Không sửa trực tiếp dữ liệu hệ thống hoặc đăng bút toán bù trừ chỉ để làm trạng thái "đúng". Phải xác định **chứng từ gốc và mối quan hệ** trước khi đảo và tạo lại.

## 10. Thiết kế kiểm thử chức năng (UAT) cho Release và theo dõi thực hiện

Trước UAT cần chụp baseline cấu hình (release control, checking rule/scope, backflush, auto GR, tolerance), xác định test plant/storage location và làm rõ **kỳ vọng riêng của hệ thống**. Không mô tả "thiếu vật tư phải chặn Release" nếu yêu cầu nghiệp vụ thực tế chỉ là cảnh báo.

| ID | Thiết lập đầu vào | Hành động | Kết quả cần kiểm chứng |
|---|---|---|---|
| UAT-01 | BOM/routing đầy đủ; component khả dụng đúng hạn | Tạo → kiểm tra → Release | Có kết quả check hợp lệ, **REL**; reservation và order log đúng |
| UAT-02 | Thiếu 20 B, chính sách **block Release** | Check rồi thử Release | Có thông báo thiếu và không đạt **REL**; kiểm tra người duyệt và rule |
| UAT-03 | Thiếu 20 B, chính sách **warning/override** | Check → release bằng quyền phù hợp | **REL** nếu được phép; shortage vẫn truy vết được; có quyết định ngoại lệ |
| UAT-04 | Sufficient stock nhưng work center quá tải | Kiểm tra vật tư và năng lực | Material check và capacity check cho kết quả khác nhau; quyết định xử lý đúng |
| UAT-05 | Đã Release, hoàn thành 80/100 bộ | GI → partial confirmation → GR 80 | Số lượng thuần đúng, trạng thái partial phù hợp; còn 20 open |
| UAT-06 | Đã ghi GI tự động qua backflush | Confirmation, kiểm tra material document | GI phát sinh đúng một lần; không có double posting |
| UAT-07 | Đã ghi GR 101 nhầm 10 bộ | Reversal đúng tham chiếu | GR thuần giảm 10, tồn và FI/CO nhất quán, history giữ nguyên vết |
| UAT-08 | Đã xác nhận và nhập đủ, chi phí đã đối chiếu | TECO rồi xử lý nghiệp vụ Close | Trạng thái và khả năng thao tác sau TECO/Close đúng policy; đối soát kỳ hoàn tất |

UAT cần lưu **đầu vào, expected behavior theo cấu hình, actual result, document IDs, status before/after, người kiểm thử và bằng chứng**. Với lệnh hàng loạt, kiểm thêm trường hợp Release nhiều lệnh để chắc chắn không có lệnh thiếu vật tư bị bỏ qua ngoại lệ.

## 11. Bài thực hành tự kiểm tra

Một lệnh **FG-60** sản xuất 60 thành phẩm, cần **2 chiếc X và 3 chiếc Y mỗi thành phẩm**. Tại ngày cần D:

| Chỉ số (chiếc) | X | Y |
|---|---:|---:|
| Tồn dùng được | 150 | 190 |
| Đã cam kết cho lệnh khác | 40 | 20 |
| Receipt xác nhận đủ điều kiện tới D | 20 | 0 |
| BOM cho một thành phẩm | 2 | 3 |

Giả định mọi vật tư đồng nhất, không hao hụt, không có yêu cầu/receipt khác và các số ở trên cùng phân đoạn tồn kho; hệ thống dùng chính sách **chặn release nếu shortage vật tư**.

**Yêu cầu:**

1. Tính khả dụng sơ bộ X/Y, nhu cầu để làm đủ 60 thành phẩm và lượng thiếu theo thành phần.
2. Nếu tách một lệnh chỉ sản xuất **56 thành phẩm** tại D thì nhu cầu X/Y là bao nhiêu? Có đủ không?
3. Để hoàn thành phần **4 thành phẩm còn lại** sau khi xuất đủ cho 56 thành phẩm, cần bổ sung tối thiểu loại vật tư nào và bao nhiêu chiếc, nếu vẫn giữ cam kết của lệnh khác?
4. Khi chỉ 56 thành phẩm được confirm và GR, có thể khẳng định một production order dự kiến 60 thành phẩm đã **DLV, TECO và CLSD** chưa? Giải thích.

<details>
<summary>Đáp án và phép đối chiếu</summary>

1. X khả dụng = 150 + 20 − 40 = **130**. Y khả dụng = 190 − 20 = **170**. Nhu cầu cho 60: X = **120**, Y = **180**. X dư 10, Y **thiếu 10**. Khả năng tối đa theo X là 65 (= lấy phần nguyên của 130/2), theo Y là 56 (= lấy phần nguyên của 170/3), nên Y là ràng buộc chính.
2. Làm 56 thành phẩm cần **112 X và 168 Y**. Cả hai đều đáp ứng khả dụng sơ bộ, nếu khả năng sản xuất và ngày giao phù hợp.
3. Sau khi cấp cho 56, phần khả dụng còn lại là X = 130 − 112 = **18**, Y = 170 − 168 = **2**. Để làm 4 cần thêm **8 X và 12 Y**, do đó X đủ còn Y **thiếu 10 chiếc**. Không dùng 20 Y đã cam kết cho lệnh khác để che thiếu.
4. **Không.** Confirmation và GR 56 cho biết actual movement theo chứng từ, không khẳng định trạng thái cuối của lệnh 60. Cần đọc system status, cấu hình delivery tolerance/final delivery, remaining quantity, điều kiện TECO/Close và chứng từ liên quan.

</details>

## 12. Checklist thao tác vận hành

- [ ] Production order có **material, plant, order type, planned quantity, dates** và liên kết nhu cầu đúng.
- [ ] BOM, routing, production version, resource, UoM và batch/quality requirement đã được xác nhận.
- [ ] Material availability check thực hiện theo **ngày cần thực tế** và scope phù hợp, có log kết quả.
- [ ] Thiếu vật tư phân tích được **component – quantity – date – nguyên nhân – người xử lý**.
- [ ] Capacity check và tình trạng warehouse staging được rà soát riêng với material check.
- [ ] Quyết định Release/chặn Release/ngoại lệ tuân thủ **chính sách và quyền thao tác**.
- [ ] Sau thao tác, đọc lại **REL và các system/user status liên quan**, không chỉ dựa vào nút bấm.
- [ ] GI, confirmation, GR, reversal đối chiếu được theo **order, batch, UoM, posting date**.
- [ ] Trước TECO/Close, kiểm tra **open components, actual yield, scrap, order costs và nghiệp vụ kế toán cuối kỳ**.
- [ ] Mọi chênh lệch PP–MM–kho–CO/FI có nguyên nhân, chứng từ và owner xử lý.

Một production order được quản trị tốt khi **ngày phát hành phù hợp khả năng vật tư và nguồn lực**, các bước GI/confirmation/GR có chứng từ kiểm chứng được, và trạng thái của lệnh phản ánh đúng tiến độ thực tế. Người làm SAP Functional cần xem Release là một **cổng kiểm soát nghiệp vụ có bằng chứng**, sau đó tiếp tục giám sát chênh lệch vật tư, sản lượng và chi phí đến khi lệnh được xử lý hoàn tất.
