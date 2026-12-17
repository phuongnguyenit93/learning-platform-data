# Xác định khi nào cần lập lịch chi tiết sau MRP và kiểm tra phạm vi PP/DS được cấp

## 1. Mục tiêu và vị trí của bài học

Trong nhà máy, **Material Requirements Planning (MRP)** trả lời chủ yếu: cần vật tư/sản phẩm nào, bao nhiêu, khi nào cần và nên tạo đề xuất cung ứng hoặc sản xuất nào. Tuy nhiên, một tập **planned orders** đủ số lượng và có ngày dự kiến chưa bảo đảm tất cả công đoạn có thể chạy trên một **máy hữu hạn công suất** trong ca làm việc thật. Khi nhiều lệnh tranh cùng nguồn lực, có bảo trì, thời gian đổi sản phẩm, lệnh gấp, quan hệ công đoạn hoặc ngày giao sát, bộ phận điều độ cần xem xét **Production Planning and Detailed Scheduling (PP/DS)**.

Đây là bài mở đầu chương **Lập lịch chi tiết SAP PP/DS**, thuộc dịch vụ **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ. Trong ngữ cảnh PP/DS, tư vấn Functional trước hết phải xác định **khi nào PP/DS thực sự cần thiết, ai được phép sử dụng, sản phẩm/địa điểm nào thuộc phạm vi, lịch có khả thi và được đồng bộ trở lại quy trình thực thi PP/MM/CO/FI hay không**.

Sau bài, người học cần làm được:

1. Phân biệt **MRP (net requirements, procurement proposals)** với **finite detailed scheduling** theo resource, operation, setup, calendar và deadline.
2. Nhận diện trường hợp **không cần PP/DS**, trường hợp chỉ cần **kiểm tra năng lực PP/CRP** và trường hợp nên dùng PP/DS sau MRP.
3. Kiểm tra **phạm vi PP/DS được cấp** trên năm lớp: quyền sử dụng thương mại, phiên bản/kiến trúc, kích hoạt kỹ thuật, product-location/scope và quyền người dùng.
4. Kiểm tra dữ liệu chủ: **material/Advanced Planning, production version, PDS, routing/recipe, resource, setup matrix, lịch ca, downtime, planning horizon và planning procedure**.
5. Dùng tình huống nhà máy **NM01**, ngày **22/06/2026** (giờ Việt Nam) để phân biệt lịch khả thi và lịch trễ; không trộn nhánh bảo trì/lập lịch với các nhánh chi phí khác của cùng bộ thực hành.
6. Đọc kết quả lập lịch, ngoại lệ, tác động ngày giao và đưa ra quyết định **giữ lịch, xin tăng ca, tăng công suất hoặc đàm phán lại ngày giao**, với bằng chứng có thể nghiệm thu.

> **Giới hạn:** Tên transaction, màn hình SAP GUI/Fiori, nhóm chức năng và tùy chọn scope phụ thuộc **SAP S/4HANA release, edition, activation, bản quyền, license agreement và quyền người dùng**. Các mô tả dưới đây lấy embedded PP/DS của SAP S/4HANA làm trục chính; không mặc định SAP APO PP/DS độc lập và embedded PP/DS giống nhau, cũng không mặc định mọi bản S/4HANA Cloud đều có cùng tính năng. Không sử dụng bài học làm bằng chứng về entitlement thương mại của một hệ thống thực tế.

## 2. Hai tầng lập kế hoạch: MRP và PP/DS

### 2.1. MRP giải bài toán thiếu hụt vật tư

MRP xem **nhu cầu (requirements)**, **tồn/các nguồn cung đã có (stock/receipts)**, tham số hoạch định trong material master, BOM, thời gian cung ứng, lot sizing và các trạng thái liên quan để tạo/cập nhật đề xuất cung ứng. Đầu ra có thể gồm planned order, purchase requisition, rescheduling proposal hoặc exception message tùy trường hợp và loại vật tư.

Đối với một sản phẩm cần 40 bộ trước ngày giao, MRP có thể đề xuất sản xuất 40 bộ vào một thời điểm đủ bù nhu cầu. Nhưng đề xuất ấy chưa tự chứng minh có **4 giờ chạy máy, 1 giờ đổi sản phẩm, người vận hành, một ca phù hợp và khoảng dừng bảo trì**. Theo quy trình PP/DS được SAP mô tả, bước MRP thường lập kế hoạch theo hướng **infinite** rồi sử dụng các heuristic/optimization hoặc lập lịch tương tác để xử lý **finite resource availability** ở bước sau, tùy cấu hình cụ thể.

### 2.2. PP/DS xử lý thứ tự và thời điểm công đoạn

PP/DS có thể xem **resource capacity, order operations, processing time, setup/changeover time, availability, material constraints, due date, sequence, pegging** và các quy tắc được cấu hình để tạo hoặc điều chỉnh lịch. Những tác vụ thường gặp:

- **Dispatch**: đặt một operation lên resource vào một khoảng thời gian cụ thể.
- **Reschedule**: chuyển operation đã lên lịch sang giờ hoặc resource phù hợp khác.
- **Deallocate**: gỡ operation khỏi lịch của resource để sắp xếp lại.
- **Sequencing**: sắp thứ tự các operation để giảm trễ, setup, tồn chờ hoặc quá tải theo mục tiêu.
- **Finite planning**: không để các operation tranh cùng một resource hữu hạn vào cùng thời điểm nếu model yêu cầu resource độc quyền.
- **Alert handling**: nhận diện quá tải, trễ hạn, component shortage, vi phạm ràng buộc và đưa ra xử lý.

Lập lịch PP/DS **không thay thế** MRP mọi trường hợp. PP/DS cũng có năng lực lập kế hoạch đề xuất cung ứng trong phạm vi được thiết lập; câu “PP/DS chỉ chạy sau MRP” là **cách triển khai bài học**, không phải quy tắc duy nhất cho mọi kiến trúc. Ở một số product-location được đánh dấu Advanced Planning, phản ứng MRP và PP/DS được phối hợp theo planning procedure. Việc lựa chọn cách triển khai phải dựa vào **business process design và cấu hình thực tế**.

### 2.3. Minh họa đường đi nghiệp vụ

```mermaid
flowchart TD
    A["Nhu cầu bán hàng / tồn mục tiêu"] --> B["MRP: tính thiếu hụt và đề xuất cung"]
    B --> C{"Nguồn lực hữu hạn gây xung đột hoặc trễ?"}
    C -->|Không, kế hoạch đáp ứng| D["Giữ quy trình PP/MRP phù hợp"]
    C -->|Có| E{"Product-location và user trong phạm vi PP/DS?"}
    E -->|Chưa xác nhận| F["Kiểm tra entitlement, scope, master và quyền"]
    E -->|Đã xác nhận| G["PP/DS: đánh giá calendar, resource, setup, sequence"]
    F --> G
    G --> H["Mô phỏng / heuristic / finite scheduling"]
    H --> I{"Khả thi và được duyệt?"}
    I -->|Không| J["Xin capacity, OT hoặc thương lượng deadline"]
    J --> H
    I -->|Có| K["Lưu/đồng bộ lịch, xác nhận kế hoạch"]
    D --> L["Thực thi SAP PP/MM/QM/CO/FI"]
    K --> L
```

Nhánh **F → G** chỉ được tiếp tục sau khi scope và quyền thật sự **đã được phê duyệt**, không phải cho phép người dùng tự bật PP/DS vì thấy lệnh trễ.

### 2.4. Bảng so sánh kỹ thuật

| Góc nhìn | MRP | Lập lịch chi tiết PP/DS |
|---|---|---|
| Câu hỏi | Thiếu bao nhiêu và cần nguồn cung khi nào? | Operation nào chạy trên resource nào, bắt đầu/kết thúc lúc mấy giờ? |
| Đầu vào trọng tâm | Demand, stock, BOM, MRP parameters, lead times | Order operations, resource capacity/calendar, setup, sequence, due dates, pegging |
| Cấp thời gian điển hình | Ngày/period hoặc theo tham số hoạch định | Giờ/phút của operation nếu dữ liệu và công cụ hỗ trợ |
| Phản ánh công suất hữu hạn | Không bảo đảm chỉ từ kết quả MRP; tùy chức năng capacity planning khác | Có thể thực hiện finite scheduling theo resource và constraint được model |
| Kết quả | Planned order, purchase proposal, exception | Operation dispatch, thứ tự, resource assignment, rescheduling alerts |
| Điều kiện đủ để dùng | Material được hoạch định và dữ liệu MRP hợp lệ | Thêm PP/DS scope, valid PDS/resource/calendar, quyền và business approval |
| Giá trị khi xung đột | Nhìn thấy nhu cầu và ngày đề xuất | Tìm lịch có thể thực thi hoặc chứng minh vì sao không khả thi |

**Sai lầm cần tránh:** MRP planned order có ngày hoàn thành 22/06 không có nghĩa được phân bổ phút máy từ 08:00 đến 17:00. Ngược lại, việc PP/DS đặt được operation lên lịch chưa bảo đảm linh kiện thật sự đã đủ nếu **material availability hoặc pegging** không được cấu hình/đối chiếu đúng.

## 3. Khi nào nên yêu cầu detailed scheduling sau MRP?

### 3.1. Bốn dấu hiệu nghiệp vụ mạnh

1. **Bottleneck resource**: một máy/bồn/line quan trọng không được phép chạy song song, nhiều lệnh cùng cần một khung giờ.
2. **Setup phụ thuộc chuỗi**: chuyển từ loại A sang B cần vệ sinh/đổi khuôn/đổi công thức; tổng thời gian chịu ảnh hưởng bởi **thứ tự**.
3. **Calendar và downtime chặt**: ca, giờ nghỉ, bảo trì, shutdown, ngày lễ hoặc overtime được phê duyệt quyết định khả thi.
4. **Due date sát hoặc thay đổi liên tục**: đơn gấp, cut-off xuất hàng, chuyển thứ tự làm trễ đơn ưu tiên, thiếu component hoặc thay đổi operation.

Các yếu tố bổ sung: nhiều nguồn lực thay thế, predecessor/successor giữa công đoạn, nhu cầu kiểm soát campaign/batch, material/pegging constraint, ưu tiên khách hàng, thời gian chờ tối đa giữa công đoạn và nhu cầu mô phỏng kịch bản. **Tăng độ chi tiết chỉ có giá trị khi có dữ liệu đủ tin cậy để điều độ**.

### 3.2. Khi nào chưa cần PP/DS?

| Tình huống | Cách xử lý hợp lý trước |
|---|---|
| Nhu cầu ổn định, capacity dư lớn, chỉ cần planned date và quantity | MRP + kiểm tra capacity thông thường |
| Chỉ một lệnh không bị ràng buộc bởi resource chung | Lập kế hoạch PP/CRP/lead-time scheduling có thể đủ |
| Tồn linh kiện thực tế thiếu, chưa thể xác nhận nguyên liệu | Làm rõ MRP/procurement/material availability trước |
| Resource capacity/master sai hoặc lịch bảo trì chưa ghi | Sửa dữ liệu master/availability, chưa tối ưu một lịch sai dữ liệu |
| Product-location chưa thuộc scope PP/DS hoặc license/quyền chưa được xác nhận | Giữ phương án được cấp, đề xuất đánh giá mở rộng scope |
| KPI chỉ cần forecast tháng, không yêu cầu từng giờ máy | Kế hoạch ở cấp period/IBP/MRP; tránh chi phí lập lịch quá chi tiết |

Không nên đưa **mọi vật tư** vào PP/DS chỉ vì hệ thống có màn hình DS Planning Board. Phạm vi hợp lý thường ưu tiên sản phẩm trọng yếu, bottleneck, lead time dài hoặc tài nguyên cần tối ưu thứ tự.

### 3.3. Quy tắc ra quyết định theo mức độ

| Mức | Bằng chứng | Đề xuất |
|---|---|---|
| **0 – Chưa có vấn đề** | MRP đáp ứng demand, capacity khả dụng và không conflict trọng yếu | Giữ quy trình hiện có, theo dõi alerts |
| **1 – Có dấu hiệu** | MRP ngày giao đúng nhưng operation load chồng ca/thiếu dữ liệu setup | Kiểm tra capacity, routing, calendar và phạm vi PP/DS |
| **2 – Cần finite sequence** | Lệnh cùng tranh bottleneck, một thứ tự đạt due date còn thứ tự khác trễ | Mô phỏng PP/DS trong scope được cấp |
| **3 – Không có lịch khả thi với constraint hiện tại** | Tổng giờ xử lý + setup > capacity; downtime tăng; material về trễ | Escalate OT/công suất/đổi lịch giao, không ép post kế hoạch ảo |

**Mức 2 là ví dụ trọng tâm** của ca nhà máy NM01: thời gian công đoạn cộng setup chiếm toàn bộ 8 giờ khả dụng, và thứ tự A–B quyết định mức đáp ứng deadline.

## 4. Kiểm tra “phạm vi PP/DS được cấp” theo năm lớp

“PP/DS được cấp” có thể nói tới **quyền sử dụng theo hợp đồng**, **feature trong edition**, **scope limitation cho product-location**, hoặc **quyền thao tác của user**. Không được nhập nhằng chúng.

| Lớp xác nhận | Câu hỏi | Bằng chứng và owner |
|---|---|---|
| **1. Entitlement thương mại** | Hợp đồng/đăng ký giải pháp có quyền dùng embedded PP/DS, advanced planning, optimizer và chức năng dự định không? | License/contract/contractual scope do IT license management và SAP account owner xác nhận |
| **2. Kiến trúc/edition/release** | Đây là SAP S/4HANA on-premise, Private Cloud, Public Cloud hay landscape khác; chức năng nào được phiên bản hỗ trợ? | System version/edition, tài liệu sản phẩm đúng release, Solution Architect |
| **3. Activation và tích hợp** | Advanced Planning/Scheduling được kích hoạt, planning objects và tích hợp PP/DS đang hoạt động không? | Functional/Basis checks, settings, application log/integration consistency |
| **4. Product-location / scope** | Material ở đúng plant/location có **Advanced Planning**, **Scope Limitation/Profile**, planning procedure phù hợp không? | Material master Advanced Planning tab, planning scope owner, PDS/resource và data consistency |
| **5. Authorization và quy trình** | User chỉ xem hay được thay đổi/lưu lịch, chạy heuristic/optimizer? Ai duyệt? | PFCG/business role/authorization, scope approval, change/transport, planning governance |

Một user mở được **DS Planning Board** không tự chứng minh doanh nghiệp có đủ **license entitlement** hoặc toàn bộ product-location được phép chạy. Một material được bật **Advanced Planning** cũng không tự chứng minh được quyền dùng optimizer, không tự bảo đảm PDS hoặc capacity đúng.

### 4.1. Kiểm tra chức năng theo edition và hợp đồng

Đối với **embedded PP/DS trên S/4HANA** trong môi trường hỗ trợ, lập bảng tính năng cần dùng rồi xin xác nhận theo **contract và version**. Ví dụ:

- Xem bảng tài nguyên và order/operation.
- Thay đổi thủ công ngày giờ và resource.
- Chạy heuristic lập lịch hữu hạn.
- Chạy optimizer (nếu được cấp và hỗ trợ), xác định objective/cost weights.
- Sử dụng setup matrix và pegging.
- Mô phỏng, lưu phiên bản, khóa vùng đã cố định và tích hợp lại các orders.

Chỉ ghi **Entitled: YES** khi có bằng chứng chính thức từ người phụ trách license và kiến trúc. Không suy “licensed” từ việc một menu xuất hiện, transaction chạy được hoặc môi trường QAS có dữ liệu mẫu. Nếu chưa xác nhận: trạng thái **PENDING_ENTITLEMENT**, không mở rộng phạm vi vận hành.

### 4.2. Product-location và Scope Limitation

Trong tài liệu SAP S/4HANA PP/DS on-premise các bản hỗ trợ, trường **Advanced Planning** trên material/location quyết định relevancy; **Scope Limitation** và **Scope Profile** quy định phạm vi các chức năng PP/DS cho product-location. Một danh sách tùy chọn được SAP Help mô tả gồm:

| Giá trị minh họa ở tài liệu on-premise | Ý nghĩa phạm vi ở cấp cao |
|---|---|
| **1 – PP/DS Display Only** | Tập trung chức năng đọc/xem; không mặc định được thay đổi/lập lịch |
| **2 – PP/DS Restricted for Inhouse Only** | Hạn chế chức năng và áp dụng cho in-house scenarios theo profile |
| **3 – PP/DS Restricted** | Chỉ các heuristics/chức năng được profile cho phép |
| **4 – PP/DS Entire Scope for Inhouse Only** | Phạm vi rộng đối với in-house; không mặc định áp dụng cho external procurement |
| **Blank – PP/DS Entire Scope** | Không áp scope limitation ở cấp product-location trong cách diễn giải của tài liệu |

**Quan trọng:** Đây **không phải năm mức license thương mại** và **không bảo đảm user được phép chạy mọi chức năng**. Phải đối chiếu bản SAP Help theo release và **Scope Profile** thực tế; đổi Scope Limitation trên material đang có dữ liệu PP/DS có thể yêu cầu quy trình deactivate/consistency checks phức tạp. **Không thử đổi flag/scope trên production** chỉ để thấy thêm nút.

### 4.3. Danh sách kiểm tra cấp quyền không bỏ sót

| Câu hỏi thực nghiệm (đọc trước) | Kết quả nên ghi |
|---|---|
| Material A/B ở plant NM01 có được đánh dấu Advanced Planning? | YES / NO / chưa rõ |
| Scope Limitation của từng product-location là gì? | Giá trị và ảnh chụp được cấp quyền |
| Scope Profile có cho phép heuristic/finite DS dự định? | Allowed / Restricted / Not confirmed |
| PP/DS đã có planning master hợp lệ (PDS/resource/calendar)? | Valid / Incomplete / Mismatch |
| User có role mở DS Board và lưu dispatch? | Display / Change / No Access |
| License entitlement cho cách dùng đang dự kiến? | Verified / Pending / Not entitled |
| Ai được phê duyệt thay lịch A/B và công suất tăng ca? | Planning owner / production manager / EAM |

**Nếu một cổng bắt buộc chưa đạt**, không triển khai PP/DS thực tế. Có thể **phân tích bài toán bằng bảng thời gian thủ công trong môi trường học tập** và lập khuyến nghị cho owner, nhưng không gán lịch vào hệ thống không được cấp.

## 5. Dữ liệu cần có trước khi tin vào kết quả PP/DS

### 5.1. Từ material master đến operation trên resource

Để kiểm tra một kế hoạch **finite**, phải truy được chuỗi:

```mermaid
flowchart LR
    A["Material tại plant / location"] --> B["MRP + Advanced Planning settings"]
    B --> C["Production version / BOM / routing hoặc recipe"]
    C --> D["PDS và operations"]
    D --> E["Work center / PP-DS resource"]
    E --> F["Capacity, calendar, downtime, setup"]
    F --> G["Planning procedure / heuristic / horizon"]
    G --> H["Dispatch plan trên resource"]
    H --> I["Order dates, execution và reconciliation"]
```

**Production Data Structure (PDS)** là đối tượng quan trọng mang thông tin kết cấu sản xuất và quan hệ công đoạn cho PP/DS theo nguồn BOM/routing/recipe hoặc loại model khác được hỗ trợ. Không suy từ việc **BOM có hiệu lực trong PP** rằng PP/DS đã có PDS đúng; cần kiểm tra master synchronization, production version, hiệu lực, alternative/mode và các operation thực tế được tính.

### 5.2. Checklist master và technical integration

| Cấu phần | Câu hỏi bắt buộc | Hậu quả nếu sai |
|---|---|---|
| **Material + plant/location** | Product-location đúng, advanced planning được xác nhận? | Order không xuất hiện trong scope PP/DS hoặc được xử lý ở tầng khác |
| **MRP planning data** | MRP type, lot size, procurement type, lead time và date đúng? | Nhu cầu/cung ứng MRP ban đầu sai |
| **Production version** | Có version hợp lệ theo ngày/lot, đúng BOM và routing/recipe? | Lịch dùng định tuyến hoặc cấu trúc sản phẩm sai |
| **PDS** | PDS tồn tại, cập nhật, operation duration/mode và component assignment khớp? | Sai thứ tự, thời gian, resource, hoặc thiếu component |
| **Resource MX-01** | Capacity hữu hạn, exclusive usage, số đơn vị capacity, efficiency đúng? | Hai lệnh bị xếp chồng dù máy không chạy song song |
| **Shift/calendar** | 08:00–17:00, nghỉ bảo trì 12:00–13:00 đã phản ánh? | Lịch “khả thi trên màn hình” nhưng không chạy được |
| **Setup group/matrix** | A→B mất 1 giờ liên tục, có thể khác B→A? | Bị bỏ qua setup hoặc chọn sai thứ tự |
| **Relationships** | A/B có phụ thuộc công đoạn khác, transport/waiting time không? | Thiếu thời gian chờ hoặc lệnh kế tiếp bị kéo sớm |
| **Material availability** | Linh kiện/stock, planned receipts và shortage đã đúng? | Có giờ máy nhưng không đủ vật tư để sản xuất |
| **Pegging/priority** | Demand nào được cấp bởi order nào, due date và priority hợp lệ? | Đẩy lệnh sai khách hàng hoặc hứa giao thiếu căn cứ |
| **Scheduling horizon** | Khoảng thời gian nào được phép chỉnh; mốc đóng băng/fixed operations? | Phá lịch đã phát hành hoặc bỏ lệnh ngoài horizon |
| **Planning version/procedure** | Run đang tác động bản dữ liệu nào; heuristic có được cấp và duyệt? | Sửa nhầm bản vận hành, không kiểm soát change |
| **Data consistency** | Orders, requirements, resources có đồng bộ với S/4HANA PP không? | Planner thấy lịch khác shop floor |

Đối với **bottleneck MX-01**, ba trường quan trọng nhất trong ca học tập là **tính hữu hạn độc quyền của máy**, **downtime 12:00–13:00** và **setup A→B liên tục 60 phút**. Chỉ cần một trường sai, lịch A/B có thể được hệ thống xếp đẹp nhưng không khả thi.

### 5.3. Kiểm tra tích hợp giữa PP, PP/DS và bảo trì

Trong embedded PP/DS, các kế hoạch và dữ liệu liên quan phải nhất quán với thực thi trong S/4HANA. Trên các landscape/phiên bản khác, việc tích hợp có thể sử dụng cơ chế dữ liệu master/transaction khác. Dù thế nào cũng cần:

1. Từ **MRP proposal/order ID** tìm được operation trong planning view, đúng material/plant và quantity.
2. Dữ liệu **resource** có availability tương ứng work center và downtime đã được duyệt.
3. Planned order/production order sau điều độ vẫn có **start/finish**, pegging và dispatch status đúng; các thông số không bị overwrite bởi một planning run kế tiếp chưa được kiểm soát.
4. **EAM/PM maintenance** có thời gian dừng hoặc lịch kỹ thuật được chuyển thành **unavailability trên resource** theo cách cấu hình/tích hợp của dự án. Một maintenance order tồn tại trong PM **không tự chứng minh PP/DS đã khóa capacity**.
5. **PP confirmations, GI/GR và CO/FI postings** xảy ra ở giai đoạn thực thi theo chứng từ nghiệp vụ; việc kéo thả một operation lên DS Board **không tự ghi nhận vật tư hoặc chi phí**.

### 5.4. Tách các khái niệm dễ gây nhầm

| Khái niệm | Nghĩa đúng | Điều không nên khẳng định |
|---|---|---|
| **Production order released** | Đã đạt trạng thái phát hành theo kiểm soát PP | Chắc chắn được xếp lịch hữu hạn đáp ứng hạn giao |
| **Planned order created** | Đã có đề xuất cung ứng/sản xuất | Chắc chắn không thiếu công suất hoặc linh kiện |
| **Resource available** | Khả dụng theo mô hình lịch và trạng thái | Không có sự cố máy/thực tế bảo trì chưa cập nhật |
| **Operation fixed** | Có ràng buộc giữ lịch theo mô hình | Có thể di chuyển tùy ý khi lệnh gấp |
| **Heuristic succeeded** | Tác vụ thuật toán đã chạy theo semantics của nó | Tất cả lệnh đều đạt due date và không còn alerts |
| **PP/DS schedule saved** | Lịch đã được lưu trong phạm vi hệ thống | PP, MES, EAM và cam kết khách đã được xác nhận đồng bộ |

## 6. Tình huống thực hành được cấp: NM01 ngày 22/06/2026

### 6.1. Dữ kiện nguyên bản của nhánh lập lịch

**PRACTICE_CONTEXT_ID: nha-may.** Nhà máy **NM01**, ngày **22/06/2026**, **giờ Việt Nam (UTC+07:00)**. Nhánh lập lịch hữu hạn và bảo trì được phân tích **độc lập** với các nhánh lắp ráp MO-06, mẻ phối trộn ME-20, đơn bán SO-M6 hoặc chi phí bảo trì cuối kỳ trong bộ tình huống.

| Dữ kiện | Giá trị đã cho |
|---|---|
| Resource | **MX-01**; không chạy song song |
| Ca làm việc | **08:00–17:00** ngày 22/06 |
| Khoảng dừng bảo trì | **12:00–13:00** |
| Lệnh A | **4 giờ**, hạn hoàn tất **12:00** |
| Lệnh B | **3 giờ**, hạn hoàn tất **17:00** |
| Thời gian đổi sản phẩm | **1 giờ liên tục** |
| Mức sẵn sàng ban đầu | Máy sẵn sàng chạy **cả A và B từ đầu ca** |
| Ràng buộc operation | Mỗi công đoạn phải **chạy liên tục** |
| Ngoại lệ 1 | Dừng thêm **30 phút sau 13:00** |
| Ngoại lệ 2 | Lệnh A đã cố định; yêu cầu chèn **lệnh gấp 60 phút vào 08:00–12:00** |
| Quyền tăng ca | **Chưa mặc định được phép**; cần phê duyệt |

Không gán thêm material ID, lot size, routing duration khác, work center khác hoặc **một ca ngày 23/06 có giờ cụ thể** vì bộ tình huống không cho. Phần lập lịch này dùng **thời lượng A=4h, B=3h, setup=1h** đã xác định trong case; số lượng sản phẩm, chi phí và thuế của nhánh khác không được cộng sang.

### 6.2. Diễn giải yêu cầu cho MRP và PP/DS

MRP có thể biết nhu cầu dẫn đến hai lệnh A và B, lượng hàng/linh kiện và due dates **12:00, 17:00**. Nhưng câu hỏi điều độ là:

- Hai lệnh có thể chạy **đồng thời** không? **Không**, vì MX-01 chỉ một operation một thời điểm.
- Tổng processing time là bao nhiêu? **4 + 3 = 7 giờ**.
- Có phải đổi sản phẩm khi chuyển A sang B? **Có, 1 giờ liên tục**.
- Tổng thời gian cần trên máy trong giả định có một lần chuyển sản phẩm? **8 giờ**.
- Một ca 08:00–17:00 trừ bảo trì 12:00–13:00 có **8 giờ capacity**.
- Vì sao thứ tự rất quan trọng? **A có hạn 12:00**; chạy B trước sẽ đẩy A qua khoảng bảo trì.

**Kết luận bước đầu:** Đây là ca **nên xét lập lịch hữu hạn sau MRP**, vì tổng giờ vừa khít công suất, máy không chạy song song, có setup và downtime, deadline có thể vi phạm chỉ bởi đổi thứ tự. Điều kiện đủ để **thực hiện trên SAP PP/DS** vẫn cần các kiểm tra entitlement/scope/master ở mục 4–5.

### 6.3. Công thức capacity kiểm tra nhanh

\[
\text{Khả dụng thực trong ca}
=(17{:}00-08{:}00)-(13{:}00-12{:}00)
=9-1=8\ \text{giờ}.
\]

\[
\text{Nhu cầu chiếm resource}
=4\ \text{giờ A}+1\ \text{giờ setup}+3\ \text{giờ B}
=8\ \text{giờ}.
\]

\[
\text{Capacity slack}=8-8=\boxed{0\ \text{giờ}}.
\]

Nếu tính cả setup là thời gian chiếm resource, **utilization của resource đã lên lịch = 8/8 = 100%**. Chỉ tính giờ máy tạo sản phẩm thì **productive processing = 7/8 = 87,5%**, và **setup = 1/8 = 12,5%**. Phải ghi rõ định nghĩa KPI để tránh đọc 87,5% thành “còn 12,5% capacity trống” — 12,5% ấy đã bị chiếm bởi setup.

**Không có 1 giờ “dư” lúc 12:00–13:00**: đó là downtime bảo trì, không được tự dùng cho changeover hoặc sản xuất khi chưa có quyết định và điều kiện an toàn khác.

## 7. Bài giải lịch cơ sở: chạy A trước B

### 7.1. Bảng thời gian khả thi

| Khoảng giờ (22/06/2026, ICT) | Resource MX-01 | Loại thời gian | Kết quả |
|---|---|---|---|
| **08:00–12:00** | Chạy **A** | Production 4h | A hoàn tất đúng hạn 12:00 |
| **12:00–13:00** | **Bảo trì** | Downtime 1h | Không sản xuất/không đổi sản phẩm |
| **13:00–14:00** | **Đổi sản phẩm A→B** | Setup 1h liên tục | Hoàn tất trước B |
| **14:00–17:00** | Chạy **B** | Production 3h | B hoàn tất đúng hạn 17:00 |

```text
MX-01  |08:00         12:00 13:00 14:00         17:00|
       |AAAA (4h)    |PM 1h|SETUP|BBBB (3h)     |
       |A đúng hạn   |     | 1h  |B đúng hạn    |
```

Trong kịch bản, **A chạy liên tục**, **B chạy liên tục**, và **setup A→B liên tục**, không có hai operation chồng nhau, không đưa việc sản xuất vào khoảng bảo trì. Đây là lịch mẫu để người dùng kiểm tra khi lập lịch theo resource, không phải lệnh máy đã được ghi nhận trên một hệ thống thật.

### 7.2. Tiêu chí chấp nhận cho lịch cơ sở

1. **A start=08:00, finish=12:00, lateness=0**.
2. **B start=14:00, finish=17:00, lateness=0**.
3. Một resource **MX-01 không có operation overlap**.
4. Downtime **12:00–13:00** được bảo toàn.
5. Setup **13:00–14:00** là một block liên tục đúng 60 phút.
6. Tổng thời gian được phân loại: **A 4h + PM 1h + setup 1h + B 3h = 9h** theo toàn bộ khung giờ 08:00–17:00; trong đó **8h là thời gian khả dụng bị chiếm**, **1h là downtime**.
7. Không giả định có overtime hoặc công suất bổ sung.

**Điểm kiểm chứng cuối cùng:** Nếu PP/DS hiển thị A và B đúng giờ nhưng **không có setup hoặc downtime**, đó chưa phải dữ liệu phản ánh đúng business constraints. Nếu phần mềm hiển thị cả A và B từ 08:00 trên MX-01, kiểm tra **resource finiteness/capacity** thay vì chấp nhận vì hai lệnh đều “đúng due date”.

## 8. Bài thử đối chứng: đảo thứ tự và tình huống bất khả thi

### 8.1. Đảo B trước A

Nếu cho **B chạy 08:00–11:00**, kế tiếp làm **setup B→A 11:00–12:00** theo giả định một lần đổi sản phẩm 1 giờ, từ **12:00–13:00 bảo trì**, thì A chỉ có thể chạy **13:00–17:00**:

| Khoảng giờ | Resource MX-01 | Hạn liên quan |
|---|---|---|
| 08:00–11:00 | B (3h) | B hoàn thành trước 17:00 |
| 11:00–12:00 | Setup B→A (1h) | Hoàn thành trước bảo trì |
| 12:00–13:00 | PM downtime | Không chạy A |
| 13:00–17:00 | A (4h) | **A trễ 5 giờ** so hạn 12:00 |

**Tardiness của A = 17:00 − 12:00 = 5 giờ**. B dù hoàn tất sớm hơn vẫn làm mất mục tiêu chính là **A đúng hạn**. Nếu setup A→B và B→A khác nhau ở hệ thống thực, phải dùng **setup matrix đúng chiều**; ca học tập chỉ cho một thời lượng đổi sản phẩm 1 giờ, nên phép thử đối chứng này coi B→A cũng là 1 giờ để minh họa. Không khẳng định mặc định setup hai chiều luôn bằng nhau.

### 8.2. Bảo trì kéo dài thêm 30 phút sau 13:00

Giữ **A cố định 08:00–12:00**, downtime kéo dài đến **13:30**. Vì setup phải chạy liên tục và không được dùng thời gian bảo trì để thay sản phẩm:

| Khoảng | Lịch cập nhật |
|---|---|
| 08:00–12:00 | A: vẫn đúng hạn |
| 12:00–13:30 | Downtime thực tế (dài hơn 30 phút) |
| 13:30–14:30 | Setup A→B (1h liên tục) |
| 14:30–17:30 | B (3h liên tục), **kết thúc sớm nhất 17:30 nếu OT được duyệt** |

Nhu cầu resource vẫn **8h**, nhưng capacity trong ca giảm từ 8 xuống **7,5h**. Thiếu **0,5h = 30 phút**:

\[
\text{Thiếu công suất}=8-7{,}5=0{,}5\ \text{giờ}.
\]

**Nhánh 1 — Tăng ca được phê duyệt:** MX-01 tiếp tục chạy tới **17:30**, B hoàn thành và due date 17:00 **bị trễ 30 phút**; bộ phận điều độ cần đánh giá tác động giao hàng và không được gọi là “đúng hạn”. **Nhánh 2 — Không được phê duyệt tăng ca:** chuyển **B sang ca khả dụng kế tiếp**, sau khi xác nhận calendar, setup/công đoạn liên tục, vật tư và ngày giao mới. Vì case không cung cấp giờ ca sau, **không bịa giờ hoàn tất** của B ở ngày kế tiếp.

Nếu hệ thống có thể chia nhỏ B nhưng case quy định công đoạn **phải chạy liên tục**, không dùng phương án B 14:30–17:00 rồi làm tiếp 30 phút ở ca sau; vi phạm điều kiện đầu bài.

### 8.3. Chèn lệnh gấp 60 phút vào 08:00–12:00 khi A cố định

Trong ca cơ sở, 08:00–12:00 được **A chiếm trọn 4 giờ** và A có due date đúng 12:00. Lệnh gấp mới cần **60 phút** không thể chèn vào khoảng này **mà vẫn giữ A cố định**. Cũng không được làm đồng thời A và lệnh gấp vì MX-01 không chạy song song.

Các lựa chọn cần trình owner:

- Xin **resource thay thế/ca bổ sung** nếu thực tế có và được cấp phép/lập dữ liệu.
- Thương lượng **đổi hạn giao hoặc ưu tiên** khi có phê duyệt của điều độ và khách hàng.
- Đánh giá **overtime** hoặc khoảng công suất ngoài 08:00–17:00, không tự mở như đã có.
- Nếu được phép, lập mô phỏng **di chuyển A** nhưng phải công bố ngay tác động vi phạm hạn 12:00; trong giả định A fixed, phương án này **không được chọn**.

**Kết luận:** Lịch hiện tại **không còn 60 phút trống** và yêu cầu chèn lệnh gấp **không khả thi theo ràng buộc đã cho**. Kết quả PP/DS có ý nghĩa khi nó thể hiện xung đột thay vì cho phép thao tác phá lịch cố định.

## 9. Mối liên hệ với EAM/PM: cảnh báo bảo trì phải thành downtime của resource

### 9.1. Dữ kiện bảo trì cùng nhánh nhà máy

Trong phần bảo trì của tình huống **nha-may**, thiết bị **EQ-01** đặt tại vị trí chức năng **FL-01** có mốc bảo dưỡng **2.000 giờ**. Số đo trước là **1.995 giờ**. Một phép đo **2.001 giờ** thực hiện lúc **16:00 ngày 21/06/2026**, nhưng được nhập bù vào ERP lúc **08:00 ngày 22/06/2026**. Lượt kiểm tra cuối ngày 21/06 chỉ thấy 1.995, còn lượt **08:15 ngày 22/06** nhận diện đã đến hạn. Bảo trì được bố trí **12:00–13:00 ngày 22/06**.

Ở bài học PP/DS, ý nghĩa của chuỗi này là:

1. **Measurement time** và **entry time** không giống nhau; planner không được coi thông tin nhập lúc 08:00 là một phép đo mới tại 08:00 nếu thực tế đo từ 16:00 hôm trước.
2. Một cảnh báo quá ngưỡng 2.000 giờ tạo **nhu cầu bảo trì** theo quy trình EAM/PM; việc tạo thông báo/lệnh bảo trì chưa tự chứng minh MX-01 đã có **downtime 12:00–13:00** trong capacity calendar PP/DS.
3. Maintenance planner và production scheduler phải xác nhận **khung dừng đã phê duyệt**, resource liên quan và phương pháp truyền/nhập dữ liệu downtime.
4. Nếu việc bảo trì kéo dài, cập nhật **actual downtime** rồi mô phỏng lại; không giữ nguyên 12:00–13:00 chỉ vì đó là lịch đã duyệt ban đầu.

**Giới hạn nhận dạng:** Bộ tình huống cung cấp resource **MX-01** và thiết bị **EQ-01/FL-01** trong cùng nhánh nhà máy, nhưng không cung cấp một **mapping kỹ thuật chính thức** giữa resource PP/DS, work center và equipment. Trước khi kết luận một maintenance order của EQ-01 đã chặn đúng MX-01, người học phải **kiểm tra mapping trên môi trường thực tế**, không tự nhận mọi equipment trong nhà máy là một resource.

### 9.2. Tách thời gian bảo trì với chi phí bảo trì

Trong nguồn thực hành, công bảo trì **1,5 giờ** có **30 phút chuẩn bị ngoài khoảng dừng máy**, nghĩa là **1,5 giờ lao động không tự bằng 1,5 giờ downtime của MX-01**. Phạm vi lập lịch hữu hạn dùng **12:00–13:00** là thời gian máy ngừng theo dữ kiện; không cộng 30 phút chuẩn bị thành downtime nếu không có thông tin vận hành cho thấy máy đã ngừng thêm.

Chi phí bảo trì trong nhánh EAM/PM được hạch toán/settlement về đối tượng riêng **CC-01** theo quy trình nguồn. **Không cộng chi phí bảo trì vào lệnh A/B hoặc MO-06** khi phân tích feasibility của MX-01; mục tiêu bài này là lịch công suất, không tái tính giá thành các nhánh đã chốt riêng.

### 9.3. Một quyết định vận hành phải có hai dấu vết

| Dấu vết EAM/PM | Dấu vết PP/DS |
|---|---|
| Điểm đo và thời gian đo/nhập, thông báo do đạt mốc | Resource availability trước/sau khi nhận downtime |
| Maintenance order/approval cho 12:00–13:00 | Capacity calendar hoặc interval đã chặn đúng 12:00–13:00 |
| Actual start/end của bảo trì | Operation A, setup, B không chồng downtime |
| Lệnh bảo trì kéo dài 30 phút nếu xảy ra | B được reschedule theo nhánh 17:30 hoặc ca sau |
| Close maintenance theo quy trình EAM | Kế hoạch sản xuất được đồng bộ và giao hàng cập nhật |

Điều này giúp phát hiện một lỗi **MASTER/INTEGRATION** khó thấy: lịch PP/DS đẹp vì **không nhận downtime thật**, chứ không phải vì nhà máy có thêm công suất.

## 10. Quy trình thao tác PP/DS sau MRP trong môi trường được cấp

### 10.1. Bước 0 — Gate xác nhận quyền và phạm vi

Trước khi mở một tác vụ detailed scheduling có quyền cập nhật:

1. Có kết quả **entitlement/edition/feature** và workflow chấp thuận cho phương án sử dụng.
2. Material/plant liên quan thuộc **product-location Advanced Planning** và **Scope Limitation/Profile** phù hợp.
3. Role của người thực hiện phân biệt **display, simulation, change/save, run heuristic/optimizer**.
4. Đã xác định **planning version** hoặc phương thức mô phỏng QAS; biết tác vụ nào ghi dữ liệu vận hành.
5. Có **planning owner** xác nhận ưu tiên A trước B và hạn chót.

Nếu chỉ được **Display Only**, đọc và xuất hiện trạng để lập đề nghị; **không dùng thủ thuật đổi role, bật scope hay transaction khác để vượt hạn chế**.

### 10.2. Bước 1 — Đọc MRP trước khi sửa lịch

Thu thập từ material coverage/stock–requirements và planned orders:

- **Nhu cầu và receipt** dẫn tới A/B: quantity, requirement date, pegging/priority nếu có.
- **Material availability** và các shortage liên quan; nếu component chưa có, finite resource schedule không tự tạo vật tư.
- **Planned/production orders**: order type, status, operation dates, production version, assigned resources.
- **MRP exceptions**: reschedule, shortage, cancellation, lead-time conflict; phân loại trước khi chạy DS.
- **Lịch sử planning run**, người duyệt và mốc đã cố định để không ghi đè.

Không so **lượng planned order** với **giờ capacity** như cùng đơn vị. Cần conversion từ production quantity sang **operation duration** theo routing/PDS; ca nhà máy đã cung cấp trực tiếp durations nên có thể lập lịch mà không suy ra thêm lot size.

### 10.3. Bước 2 — Mở planning view phù hợp

Trong các hệ thống on-premise/Private Edition có cấu hình PP/DS truyền thống, ví dụ các transaction/ứng dụng có thể gặp:

| Công cụ ví dụ | Mục đích | Điều kiện sử dụng |
|---|---|---|
| **Product View** (ví dụ /SAPAPO/RRP3) | Xem cung–cầu, pegging, orders và exceptions theo product | Product-location trong scope và role phù hợp |
| **Detailed Scheduling Planning Board** (ví dụ /SAPAPO/CDPS0) | Quan sát/điều chỉnh thứ tự công đoạn trên resource | Quyền DS, planning profile và resource data hợp lệ |
| **Resource Planning Table** (ví dụ /SAPAPO/RPT) | Xem tải và đổi thứ tự bằng bảng | Chức năng có trong release/scope |
| **Production Planning Run** | Thực thi procedure/heuristic phù hợp | Scope Profile, planning version và quyền execute |
| **Order/Production Data Structure Display** | Kiểm tra order operations, resource và PDS | Master và integration nhất quán |

Các tên transaction trên **không bảo đảm** tồn tại trong mọi bản Cloud hoặc hệ thống; phải dùng giao diện được **IT/SAP Functional xác nhận**. Bài này không yêu cầu thực sự thay dữ liệu trên hệ thống production.

### 10.4. Bước 3 — Chụp capacity trước khi điều độ

Đối với **MX-01**, đánh dấu:

1. Capacity **08:00–12:00**.
2. Downtime **12:00–13:00**.
3. Capacity **13:00–17:00**.
4. Resource **không cho phép concurrent operations**.
5. A=4h, B=3h; setup changeover=1h liên tục.
6. Due date A **12:00**, B **17:00**; A đã fixed nếu đang làm nhánh lệnh gấp.
7. User có được quyền tác động vào **fixed horizon/order** hay không.

Nên chụp **resource utilization trước điều độ**, operation sequence, pegging và alerts. Nếu thấy capacity 9h vì downtime chưa có, **dừng** để bổ sung dữ liệu availability có phê duyệt trước khi tối ưu.

### 10.5. Bước 4 — Mô phỏng A→B và B→A

Sử dụng simulation version hoặc công cụ được phép để thử:

- **A trước B**: A 08–12; maintenance 12–13; setup 13–14; B 14–17. Không có trễ hạn.
- **B trước A**: B 08–11; setup 11–12; maintenance 12–13; A 13–17, trễ 5 giờ theo giả định setup đảo chiều bằng 1 giờ.
- Thêm downtime 13:00–13:30: B chỉ có thể hoàn tất 17:30 với OT, hoặc chuyển ca theo approval.
- Lệnh gấp 60 phút muốn chèn 08–12 trong khi A fixed: báo **conflict, không ghi đè A**.

Không cần tuyên bố một heuristic cụ thể luôn tìm đúng thứ tự A→B: kết quả phụ thuộc **objective, priorities, finite constraints, setup matrix và thời gian tính toán**. Người học phải **kiểm chứng thủ công** trên bảng thời gian, không tin “optimizer success” là tất cả due dates đã đạt.

### 10.6. Bước 5 — Lưu lịch và kiểm tra kết quả tích hợp

Chỉ sau khi production planning owner phê duyệt:

1. Chọn kịch bản đạt điều kiện và **lưu theo cách được cấp**; không tự lưu đè một fixed operation ngoài change scope.
2. Đọc lại start/finish/resource/operation IDs, dispatch/fixed status, setup và downtime.
3. Kiểm tra các order tương ứng bên **PP**, planned/production dates và những ràng buộc supply/demand không bị mất.
4. Đối chiếu với **EAM/PM** về downtime thực và cửa sổ maintenance.
5. Giao lịch đã chốt cho shop floor/MES nếu triển khai có luồng này; **xác nhận nhận lịch** theo quy trình, không mặc định tự đồng bộ.
6. Theo dõi execution: **confirmation, material issue/receipt, quality status, actual start/end**, chênh giờ và exceptions; khi có cập nhật mới, quyết định reschedule có kiểm soát.

**Không dùng GI/GR hoặc confirmation để “xác nhận lịch đã chuẩn”**: đó là chứng từ phát sinh sau thực thi. PP/DS là **kế hoạch vận hành**; FI/CO phản ánh nghiệp vụ thực tế theo chứng từ nguồn.

## 11. Khi PP/DS không khớp shop floor: phân loại lỗi

| Triệu chứng | Giả thuyết | Cách chứng minh |
|---|---|---|
| A và B được xếp chồng trên MX-01 | Resource bị coi là infinite hoặc có nhiều capacity units | Resource master, finite scheduling relevance và planning profile |
| Setup A→B không xuất hiện | Setup matrix/group hoặc PDS/operation linkage sai | Thời gian setup được xác định theo đúng chiều transition không? |
| Lịch chèn qua 12–13 | Downtime chưa được ghi hoặc không có trong resource calendar | So availability trên board với maintenance approval |
| B kết thúc 17:30 nhưng hệ thống báo đúng hạn | Due date, time zone, tolerances hoặc alert logic sai | Due date 17:00 ICT; đối chiếu thời điểm, rule và alert |
| Không thấy material trong DS Board | Advanced Planning flag, product-location scope, selection, dữ liệu PDS/order | Material master/Scope Limitation, integration và planning view |
| Có board nhưng không thể kéo thả/lưu | Display Only, thiếu quyền user, fixed status, horizon restriction | Scope Profile, role, planning procedure và order status |
| Heuristic chạy nhưng không đổi lịch | Profile không cho phép function, selection rỗng, fixed operations, không có khả năng thay đổi | Job log, selected product/resource/orders, alerts và proposal |
| MRP order đúng, PP/DS operation thiếu | PDS/version hoặc integration inconsistency | Nguồn BOM/routing/production version, PDS và consistency tool |
| Lịch đẹp nhưng linh kiện chưa về | Availability/pegging constraints chưa xét hoặc dữ liệu supply sai | Stock, purchase receipts, pegging/availability, MRP exceptions |
| PM có order nhưng PP/DS không chặn resource | Chưa có integration downtime hoặc mapping equipment-resource sai | PM actual/scheduled outage, resource calendar |
| Lệnh gấp được chèn nhưng A bị dời trái approval | Fixed operation/horizon không được tôn trọng | Trước/sau schedule, change log và planning governance |
| Planned dates khác production order sau đồng bộ | Planning version/status, integration, user changes ở PP | Compare IDs, messages, audit trail, actual order dates |

**Gắn nhãn root cause sau khi có bằng chứng:**

- **MASTER_DATA**: resource calendar/setup/PDS/BOM/routing/production version/material data không đúng.
- **CONFIG/SCOPE**: planning procedure/heuristic/finite relevance, Advanced Planning, Scope Profile hoặc interface mapping sai so business design.
- **TRANSACTION/EXECUTION**: order bị sửa/thay status, maintenance kéo dài, confirmation trễ, lệnh gấp mới vào.
- **AUTHORIZATION/ENTITLEMENT**: thiếu quyền/chưa được cấp phạm vi; **không** tìm cách bypass.
- **INTEGRATION/TECHNICAL**: order/resource hoặc downtime không đồng bộ, job lỗi, alerts không phản ánh target data.
- **UNDETERMINED**: còn thiếu log, dữ liệu master hoặc chứng từ, chưa kết luận.

Lỗi **calendar** không giải quyết được bằng cách đổi A thành 3 giờ nếu thực tế operation vẫn mất 4 giờ. Lỗi **entitlement** không giải quyết được bằng cách bật Advanced Planning flag trên production. Lỗi **thiếu vật tư** không giải quyết được bằng cách chỉ đảo thứ tự trên board.

## 12. Nhánh đối chứng độc lập: không nhầm thiếu linh kiện với thiếu công suất

Trong cùng PRACTICE_CONTEXT **nha-may**, có **một nhánh sản xuất theo đơn bán riêng**, không dùng chung order/resource/stock với lịch A/B của MX-01. Nhánh này hữu ích để phân biệt **MRP/material feasibility** với **finite scheduling feasibility**.

**Dữ kiện riêng:** Đơn **SO-M6**, dòng 10 gắn với lệnh **MO-M10** làm **10 bộ**. Khách duyệt thêm **1 linh kiện X/bộ**, cần **10 linh kiện X** nhưng đang có **6**; **4 linh kiện X còn lại chỉ về ngày 25/06/2026**. Khách yêu cầu đẩy hạn giao đủ 10 bộ từ 26/06 sang **24/06**. Hai bên chấp thuận **giao 6 bộ ngày 24/06** và **4 bộ ngày 25/06**. Dòng 20 có tồn riêng, không được tự lấy 4 bộ từ dòng 20 để bù cho dòng 10.

Nhận định:

- Trước tiên, **MRP/material coverage** cho thấy **thiếu 4 X** nếu muốn hoàn tất cả 10 bộ vào 24/06, do thời điểm receipt X là 25/06.
- Dù PP/DS có tìm được **giờ máy** để chạy 10 bộ trước 24/06, không được khẳng định 10 bộ sẵn sàng nếu **4 linh kiện X chưa về**.
- Phương án nghiệp vụ đã chấp thuận là **6 bộ 24/06, 4 bộ 25/06**; các kết quả planning phải phản ánh đúng pegging/demand–supply và tồn riêng.
- Cần biết **resource/operation durations của MO-M10** trước khi lập lịch hữu hạn ở cấp giờ. Dữ liệu nhánh SO-M6 không cho các thời lượng máy đó; không lấy **A 4h/B 3h/MX-01** của nhánh khác để gán tùy tiện.

**Bài học:** Trước khi quyết định “cần PP/DS sau MRP”, tìm **ràng buộc gốc**. Nếu ràng buộc trước mắt là **component không về kịp**, cần giải quyết/sửa cam kết supply; PP/DS chỉ hỗ trợ thêm khi còn xung đột tài nguyên/công đoạn được định nghĩa đầy đủ. Tuyệt đối không gộp **MO-M10, MO-M20, MO-06, ME-20** vào cùng phép tính công suất của **MX-01** nếu nguồn không xác nhận chúng cùng resource.

## 13. Bộ kiểm thử và tiêu chí nghiệm thu

### 13.1. Ma trận UAT trước khi mở rộng PP/DS

| Test ID | Mục đích | Dữ liệu thực hiện | Kỳ vọng |
|---|---|---|---|
| **T01 – MRP baseline** | Xác nhận có nhu cầu và đề xuất cung ứng đúng | Đọc orders A/B trong phạm vi case | Có order/operation reference, due date đúng |
| **T02 – License entitlement** | Không triển khai ngoài quyền sử dụng | Contract/feature approval của owner | Entitled được chứng minh hoặc STOP/PENDING |
| **T03 – Feature/scope** | Đúng edition, product-location và profile | Advanced Planning, Scope Limitation/Profile | Chỉ dùng functions được cấp |
| **T04 – Authorization** | Phân tách display/change/execute | User role và app/transaction | Role đúng, không bypass |
| **T05 – Resource finiteness** | Không chồng A/B | MX-01 exclusive, 1 capacity unit trong case | Không concurrent operations |
| **T06 – Calendar** | Dừng máy đúng giờ | 22/06: 08–17, PM 12–13 | Capacity 8h, không cho dispatch trong downtime |
| **T07 – Setup** | Đổi sản phẩm không bị bỏ sót | A→B 60 phút liên tục | Setup chiếm một block giờ máy |
| **T08 – Base schedule** | Hai hạn đều đạt | A 08–12; setup 13–14; B 14–17 | Lateness A/B = 0 |
| **T09 – Reverse sequence** | Nhìn rõ trễ hạn do thứ tự | B trước A, setup giả định 1h | A hoàn tất 17h, trễ 5h |
| **T10 – Downtime +30** | Xử lý thiếu công suất | PM kéo dài tới 13:30 | Thiếu 30 phút trong ca, B sớm nhất 17:30 với OT |
| **T11 – No OT** | Không tạo công suất ảo | Nhánh downtime +30, OT không duyệt | B chuyển ca tiếp theo, không tự ghi 17:30 là hợp lệ |
| **T12 – Fixed operation** | Không phá lịch đã duyệt | A fixed 08–12; yêu cầu urgent 60 phút | Chặn/alert conflict, không chèn đè A |
| **T13 – Master consistency** | Không sai PDS/resource | BOM/routing, production version, PDS | Operations đúng duration và resource |
| **T14 – EAM integration** | Bảo trì đã thành availability block | EQ-01/FL-01 và resource mapping thực tế | Không suy tự động; bằng chứng resource downtime rõ |
| **T15 – Clock/cut-off** | Không nhầm thời điểm đo với nhập | 21/06 16h đo, 22/06 08h nhập, 08:15 đánh giá | Tái hiện đúng mốc bảo dưỡng đến hạn |
| **T16 – Pegging/material** | Không xếp giờ máy thay cho linh kiện | SO-M6 thiếu 4 X đến 25/06 | Giao đúng 6 bộ 24/06, 4 bộ 25/06 theo thỏa thuận |
| **T17 – Plan vs execution** | Không post nghiệp vụ chỉ vì dispatch | Lịch lưu rồi kiểm tra PP/MES/PM | Order dates được kiểm tra, GI/GR/confirmation riêng |
| **T18 – Regression** | Đổi setting không phá phạm vi khác | Sản phẩm/resource ngoài scope, order đã fixed | Không phát sinh dispatch hoặc đổi lịch ngoài approval |
| **T19 – Exception report** | Trễ hạn có owner và action | Delay/overload/downtime alerts | Bị ghi nhận đúng, có phương án/owner |
| **T20 – Approval/evidence** | Nghiệm thu có truy vết | Test log, screenshot, change ID, owner | Kế hoạch được ký duyệt, không còn vi phạm chưa giải thích |

**Không chạy các negative tests bằng cách cố ý thay đổi scope/master hoặc quyền người dùng trên production.** Khi môi trường không cho tạo tình huống, dùng **bản sao QAS hoặc mô phỏng trên giấy** với cùng dữ kiện và ghi rõ mức chứng cứ.

### 13.2. Nghiệm thu lịch cơ sở trên giấy

Các chỉ tiêu tối thiểu:

| Chỉ tiêu | Giá trị chuẩn |
|---|---:|
| Thời lượng ca theo đồng hồ | **9 giờ** |
| Maintenance downtime | **1 giờ** |
| Available machine capacity | **8 giờ** |
| Processing A | **4 giờ** |
| Processing B | **3 giờ** |
| Setup A→B | **1 giờ** |
| Resource occupied capacity | **8 giờ** |
| Capacity slack | **0 giờ** |
| A finish | **12:00** |
| B finish | **17:00** |
| Late time A/B | **0/0 giờ** |
| Conflict với PM | **0 phút** |
| Overlap A/B/setup | **0 phút** |

Trên hệ thống thật, nếu các order có **secondary resources, labor, component availability, alternate modes hoặc processing duration khác**, bảng trên chỉ là **baseline của ca giả định**; phải mở rộng acceptance criteria theo quy trình đã duyệt.

### 13.3. Mẫu nhật ký quyết định

| Trường | Ví dụ được ghi trong lab |
|---|---|
| Case ID | **NM-06-PPDS-001** (mã theo thực hành) |
| Practice context | **nha-may**; chỉ nhánh **Lập lịch hữu hạn và bảo trì** |
| System | QAS/training hoặc paper simulation |
| Plant / resource | **NM01 / MX-01** |
| Date / time zone | **22/06/2026, Asia/Ho_Chi_Minh (UTC+07:00)** |
| Demand / due dates | A 4h due 12:00; B 3h due 17:00 |
| Setup / constraints | A→B 1h continuous; single-resource; operations continuous |
| Maintenance | **12:00–13:00**; EAM approval đã được kiểm tra |
| Input MRP reference | Điền ID từ môi trường thực tế, **không tự tạo** |
| Scope limitation / profile | Đọc trong product-location tại hệ thống |
| Entitlement / user role | Verified/Pending; Display/Change/Execute |
| Baseline result | A 08–12; setup 13–14; B 14–17 |
| Capacity summary | 8h load/8h available, 0 slack |
| Scenario +30min downtime | B earliest 17:30 with approved OT; otherwise next available shift |
| Urgent order 60min | Cannot insert 08–12 while A fixed |
| Planning owner | Người được dự án phân công |
| Decision & sign-off | Keep base / request OT / renegotiate due date |
| Audit trail | Date, run ID, version, before/after board, alerts, approved action |

Không tự điền **Entitlement=Verified** hoặc **Actual schedule posted** chỉ dựa trên kết quả giấy. Một kế hoạch trên QAS/paper simulation là **bằng chứng bài thực hành**, không thay thế sign-off vận hành.

## 14. Bài tập luyện theo case

Các câu hỏi dưới đây có thể giải chỉ từ thông tin đã nêu; phần **Đề** và **Tự đối chiếu** được tách riêng. Dữ liệu nhánh **MX-01** và **SO-M6** là **hai bài toán độc lập**.

### Đề 1 — MRP có đủ để cam kết giờ giao?

MRP cho ra hai đề xuất sản xuất A và B đúng ngày 22/06. Máy MX-01 chỉ chạy một operation tại một thời điểm. A cần 4h hạn 12:00, B 3h hạn 17:00, setup 1h, bảo trì 12–13. Có thể kết luận ngay “MRP đáp ứng, không cần lập lịch hữu hạn” không? Vì sao?

### Đề 2 — Capacity còn bao nhiêu?

MX-01 làm việc 08:00–17:00 và ngừng 12:00–13:00. A 4h, B 3h, một lần đổi sản phẩm 1h. Tính total time span, available capacity, resource load và slack. Productive utilization khác total occupied utilization thế nào?

### Đề 3 — Lịch cơ sở

Hãy điền thời gian cho A, maintenance, setup A→B và B để đáp ứng cả hai due dates, giữ operation và setup liên tục, không chạy song song.

### Đề 4 — Đảo thứ tự

Giả sử setup B→A cũng 1h trong phép thử độc lập và chọn B 08–11. Trước hạn 12:00, A có thể hoàn tất không? Hãy đưa ra earliest feasible schedule và tardiness của A.

### Đề 5 — Dừng máy kéo dài

Downtime kéo dài thêm **30 phút sau 13:00**, A đã cố định 08–12. Nếu tăng ca được duyệt, B hoàn thành sớm nhất lúc nào? Nếu tăng ca **không** được duyệt, có được cho B chạy 14:30–17:00 rồi tiếp tục 30 phút vào ca kế tiếp không?

### Đề 6 — Chèn đơn gấp

A fixed 08–12 và resource không có capacity song song. Có thể chèn một lệnh urgent 60 phút trong 08–12 mà không thay deadline/vi phạm resource không? Nêu lựa chọn quản trị.

### Đề 7 — Phân biệt license và product scope

Một user có quyền xem DS Planning Board và material A đã bật Advanced Planning, nhưng chưa có biên bản entitlement cho heuristic finite scheduling. Có đủ căn cứ chạy heuristic và lưu lịch không? Cần xác minh các lớp nào?

### Đề 8 — Kiểm tra downtime từ bảo trì

PM có số đo thiết bị 2.001 giờ (đo 16:00 ngày 21/06, nhập ERP 08:00 ngày 22/06), ngưỡng 2.000 giờ; kiểm tra 08:15 đã đến hạn. Maintenance planner duyệt nghỉ 12–13 nhưng resource PP/DS hiển thị MX-01 available liên tục 08–17. Lỗi cần tìm ở đâu trước khi lập lịch A/B?

### Đề 9 — Nhánh SO-M6, không nhầm với A/B

Khách yêu cầu 10 bộ thuộc MO-M10 giao hết 24/06; mỗi bộ cần một X, hiện có 6 X, 4 X về 25/06. Có thể dùng scheduling board để cam kết giao đủ 10 bộ ngày 24/06 không? Hai bên đã thống nhất cách giao nào? Có được lấy 4 bộ từ tồn riêng của dòng 20 để bù?

### Đề 10 — Kết quả optimizer và UAT

Một heuristic trả trạng thái Completed, board hiển thị A 08–12 và B 13–16, nhưng không có setup A→B; downtime 12–13 hiện có. Có thể đánh dấu PASS? Nêu ít nhất ba điểm kiểm tra.

### Đề 11 — Order dates và bút toán

Sau khi kéo operation B sang 14–17, nhân viên xác nhận rằng chi phí sản xuất đã post FI/CO và kho có thêm thành phẩm. Tuyên bố này có đúng chỉ từ DS Board không? Chứng từ nào chứng minh thực thi?

### Đề 12 — Không có quyền change

Product-location có Scope Limitation tương ứng chỉ hiển thị, user cũng chỉ được role đọc. Nhưng lịch hiện tại gây trễ và owner muốn xử lý ngay. Người dùng có nên đổi Advanced Planning flag/scope trên production để có quyền dispatch không? Nêu đường xử lý có kiểm soát.

## 15. Đáp án tự đối chiếu

**Đề 1 — Không đủ.** MRP phản ánh nhu cầu và đề xuất cung, nhưng với **single resource, 1h changeover, downtime và deadline sát**, phải kiểm tra finite resource schedule. Cần xem product-location/entitlement trước khi thực hiện PP/DS; chưa được cấp thì lập đề nghị hoặc tính lịch thủ công, không tự kích hoạt.

**Đề 2 —** Span **9h**; downtime **1h**; available **8h**; load **4+1+3=8h**; slack **0h**. Productive processing **7/8=87,5%**; total occupied (kể setup) **8/8=100%**. Setup là **occupied**, không phải free capacity.

**Đề 3 —** **A 08:00–12:00**, **PM 12:00–13:00**, **setup A→B 13:00–14:00**, **B 14:00–17:00**. A/B đều đúng hạn, operation không chồng, không dùng downtime.

**Đề 4 —** Với B 08:00–11:00, setup 11:00–12:00, downtime 12:00–13:00, A sớm nhất **13:00–17:00**, hoàn thành trễ **5 giờ** so hạn 12:00. Không đổi chiều setup mặc định trong hệ thống thật khi chưa có setup matrix.

**Đề 5 —** PM trở thành **12:00–13:30**; setup **13:30–14:30**, B **14:30–17:30** nếu **OT được duyệt**; B vẫn trễ hạn **30 phút**. Không có OT thì chuyển B sang **ca khả dụng kế tiếp** và cập nhật cam kết. Không chia B vì case yêu cầu **công đoạn chạy liên tục**.

**Đề 6 — Không thể.** A cố định trọn 08–12, MX-01 độc quyền; không có slot 60 phút. Escalate yêu cầu tăng capacity/resource thay thế, OT hoặc đổi hạn/ưu tiên có approval. Không tự kéo A hay xếp chồng operation.

**Đề 7 — Chưa đủ.** Cần **(i) license entitlement theo hợp đồng, (ii) edition/release/feature, (iii) activation/integration, (iv) product-location Scope Limitation/Profile, (v) user authorization/workflow**. Việc thấy board hoặc bật Advanced Planning không chứng minh tất cả điều kiện được phép execute.

**Đề 8 —** Kiểm tra **EAM equipment/work center/resource mapping**, cách công việc bảo trì được chuyển thành downtime, resource calendar và actual availability. Lượt đo/nhập **21/06 16:00 → 22/06 08:00** và kiểm tra 08:15 cho thấy đến hạn; phải chặn **12–13** theo approval trước khi lập lịch. Không suy maintenance order tự động khóa capacity.

**Đề 9 — Không thể bảo đảm 10 bộ ngày 24/06** nếu chỉ có 6 X và 4 X đến 25/06; board không tạo vật tư. Theo thỏa thuận giao **6 bộ ngày 24/06, 4 bộ ngày 25/06**, không lấy 4 bộ từ tồn riêng của dòng 20. Đây là **material constraint/pegging** của nhánh SO-M6, không phải resource MX-01.

**Đề 10 — FAIL.** B 13–16 vi phạm **1h setup A→B** sau downtime. Ít nhất kiểm tra **(1) setup group/matrix/PDS; (2) downtime và resource capacity; (3) operation timing/due date; (4) heuristic selection và finite settings**. Lịch đúng là setup 13–14, B 14–17 trong case cơ sở.

**Đề 11 — Không đúng.** Detailed scheduling chỉ lập/điều chỉnh **planned dates/resources**. Thực thi cần **production confirmations**, material issue/receipt documents, quality status và actual cost/settlement theo quy trình PP/MM/QM/CO/FI; không sinh chi phí hay tồn chỉ bằng dispatch.

**Đề 12 — Không.** Scope/role chỉ hiển thị là cổng kiểm soát bắt buộc. Người dùng lập **simulation/read-only evidence và yêu cầu thay đổi** cho planning owner, license manager, system architect và security/functional owner theo phê duyệt; dùng công cụ/quy trình được cấp. Không tự bật flag/scope để vượt quyền, đặc biệt trên production.

## 16. Tài liệu tham khảo triển khai

Những chủ đề từ **SAP Help Portal**, cần chọn đúng release/edition của landscape:

- [Production Planning and Detailed Scheduling (PP/DS)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/4133c95360267614e10000000a174cb4-1590.html): mục tiêu planning, resource bottlenecks và integration.
- [PP/DS Process](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/f52ec95360267614e10000000a174cb4.html): cách phối hợp procurement proposals/MRP, heuristic, finite scheduling và execution.
- [Detailed Scheduling](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/4c6af71b832821d1e10000000a42189c.html): dispatch, reschedule, deallocate operations.
- [Scope Limitation](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/2aa5a2bf7cab4662b559d443cd5fed13.html): product-location và phạm vi ứng dụng khi có Advanced Planning.
- [PP Planning Procedures](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/c82fc95360267614e10000000a174cb4.html): hành vi PP/DS đối với sự kiện planning và pegging.
- [Display Production Data Structures](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/1447c95360267614e10000000a174cb4.html): PDS sinh từ BOM/routing/recipe hoặc nguồn được hỗ trợ.
- [Resource Planning Table](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/4c69c53f13fc21d1e10000000a42189c.html): sequencing và điều độ nguồn lực qua bảng.

Các trang trên giải thích **tính năng kỹ thuật**, không thay thế **commercial license agreement, security authorization và change approval** của tổ chức. Khi SAP phát hành edition/release khác, phải kiểm tra lại capability và thuật ngữ, nhất là **Scope Limitation/Scope Profile**.

### Thuật ngữ

| Thuật ngữ | Nghĩa trong bài |
|---|---|
| **MRP** | Material Requirements Planning – hoạch định nhu cầu vật tư và đề xuất cung ứng |
| **PP/DS** | Production Planning and Detailed Scheduling – hoạch định sản xuất và lập lịch chi tiết |
| **Finite scheduling** | Xếp lịch theo công suất hữu hạn/ràng buộc nguồn lực được mô hình hóa |
| **Resource** | Nguồn lực mà operation sử dụng, ví dụ máy MX-01 |
| **Operation** | Công đoạn có duration, resource và quan hệ trước/sau |
| **Dispatch** | Gán operation lên resource tại thời điểm cụ thể |
| **Setup/changeover** | Thời gian chuẩn bị/đổi sản phẩm chiếm capacity |
| **PDS** | Production Data Structure – cấu trúc sản xuất phục vụ planning PP/DS |
| **Pegging** | Liên kết nhu cầu với receipt/stock dự kiến để theo dõi đáp ứng |
| **Scope Limitation/Profile** | Ràng buộc chức năng ứng dụng PP/DS ở cấp product-location |
| **Planning horizon** | Khoảng thời gian mà tác vụ planning/scheduling xem xét hoặc được phép tác động |
| **Fixed operation** | Operation được giữ vị trí theo quy tắc/approval, không tự dời |
| **Slack** | Công suất khả dụng trừ thời gian đã chiếm trong cùng cơ sở tính |
| **Tardiness** | Phần thời gian hoàn tất sau deadline được cam kết |
| **OT** | Overtime – tăng ca chỉ khi được phê duyệt |
| **EAM/PM** | Enterprise Asset Management / Plant Maintenance – quản lý/bảo trì thiết bị |
| **UAT** | User Acceptance Testing – kiểm thử nghiệm thu nghiệp vụ |

## 17. Tổng kết: cổng quyết định trước khi lập lịch

Trước khi chọn PP/DS cho một nhóm lệnh sau MRP, cần trả lời **bốn câu**:

1. **Có xung đột mà MRP chưa chứng minh được khả thi?** Với MX-01, đáp án **có**: một bottleneck, downtime và setup chiếm trọn capacity.
2. **Ràng buộc đã được model đúng?** Máy độc quyền, ca 08–17, bảo trì 12–13, A/B chạy liên tục, setup 1h, due dates đúng.
3. **Có quyền thực hiện đúng phạm vi không?** Entitlement/edition/activation/product-location Scope Limitation & Profile/user role phải được kiểm chứng độc lập.
4. **Có kế hoạch được phê duyệt và bằng chứng đối chiếu không?** Lịch cơ sở A 08–12, setup 13–14, B 14–17; nếu mất 30 phút capacity thì OT hoặc ca tiếp theo được duyệt; lệnh gấp không phá A cố định.

**Thông điệp chính:** **MRP trả lời nhu cầu và đề xuất cung; PP/DS giúp kiểm tra/điều chỉnh khả năng chạy thực tế trên nguồn lực hữu hạn.** Chỉ lập lịch trong **phạm vi được cấp, master đúng, ràng buộc đúng và có approval**. Một lịch trên màn hình chỉ đáng tin khi **có thể chứng minh đủ vật tư, đủ công suất, không chồng downtime, đúng setup và due date**, đồng thời giữ được liên kết từ planned/production order tới thực thi PP/MM/EAM và đối chiếu hậu kỳ.
