# Nhận diện lỗi do master data, cấu hình, quyền, tích hợp hoặc trình tự thực hiện

## 1. Mục tiêu: xác định nguyên nhân, không chỉ mô tả triệu chứng

Trong một quy trình SAP, người dùng có thể báo: **“Không tạo được đơn mua”**, **“Đã nhập hàng mà tồn kho chưa tăng”**, **“Không thấy bút toán FI”** hoặc **“Đã xuất thành phẩm nhưng không lập được hóa đơn”**. Cùng một câu mô tả có thể xuất phát từ những nguyên nhân hoàn toàn khác nhau:

- Dữ liệu chủ (master data) chưa được mở ở đúng cấp tổ chức, đã hết hiệu lực hoặc bị chặn.
- Cấu hình (customizing) chưa định nghĩa hoặc ánh xạ sai tổ chức, quy tắc xác định, tài khoản, loại chứng từ.
- Người dùng thiếu quyền (authorization) thực hiện hành động trong một phạm vi nhất định.
- Giao diện tích hợp (integration) chưa gửi, chưa nhận hoặc xử lý lỗi một thông điệp giữa các hệ thống.
- Một bước nghiệp vụ tiên quyết chưa hoàn tất hoặc các bước bị thực hiện sai trình tự.

Trong phạm vi **SAP_FUNCTIONAL**, nhiệm vụ không chỉ là vận hành SAP mà còn là **cấu hình và kiểm chứng** các quy trình **FI/CO, MM, SD, PP và logistics**; đối chiếu **dữ liệu chủ, chứng từ và bút toán** xuyên phân hệ để xác định sai lệch. Bài thuộc chương **Chẩn đoán sai lệch** và hướng dẫn một phương pháp phân tích có thể lặp lại, có bằng chứng và có chủ sở hữu xử lý.

Sau bài học, người học có thể:

1. Phân biệt **năm nhóm nguyên nhân** bằng dấu hiệu và bằng chứng có thể kiểm tra.
2. Xây dựng **đường chứng từ kỳ vọng** từ dữ liệu đầu vào đến MM/SD/PP/FI/CO và phát hiện điểm đứt thực sự.
3. Đặt giả thuyết, thiết kế phép thử loại trừ và ghi **mức độ chắc chắn**, tránh kết luận từ một thông báo lỗi.
4. Phân tích sự khác biệt giữa lỗi **không tạo được chứng từ**, **chứng từ đã tạo nhưng chưa post**, **post thành công nhưng chưa tích hợp** và **báo cáo lấy sai phạm vi**.
5. Lập hồ sơ defect/incident, phân công nhóm chịu trách nhiệm và xác minh kết quả sau khi sửa.

**Lưu ý phiên bản:** Các giao dịch SAP GUI trong bài là điểm tra cứu tham khảo ở các hệ thống thích hợp. SAP S/4HANA, SAP S/4HANA Cloud và kiến trúc tích hợp có thể sử dụng ứng dụng Fiori, màn hình cấu hình, công cụ theo dõi và cơ chế phân quyền khác. Quy trình chẩn đoán phải dựa trên **hệ thống và phiên bản thực tế**, không áp máy móc một t-code cho mọi triển khai.

## 2. Năm nhóm nguyên nhân và cách phân biệt nhanh

| Nhóm | Câu hỏi chẩn đoán | Ví dụ | Bằng chứng ưu tiên |
|---|---|---|---|
| **Master data** | Đối tượng nghiệp vụ có tồn tại **đúng tổ chức, ngày hiệu lực và trạng thái** không? | Supplier có general data nhưng thiếu purchasing data tại P100; material chưa mở tại plant 2000 | Business Partner/material views, role/org extension, validity, status/block |
| **Cấu hình** | Quy tắc hệ thống để **cho phép, xác định, định giá hoặc hạch toán** nghiệp vụ có được thiết lập phù hợp không? | Plant chưa được gán đúng company code; valuation class thiếu G/L mapping | Organizational assignments, account/condition determination, document settings và test ở nhiều đối tượng |
| **Quyền** | Người dùng có được phép thực hiện hành động **đúng tổ chức, đối tượng và ứng dụng** không? | User A tạo PO thành công, user B bị từ chối ở cùng dữ kiện | Authorization failure/trace, user roles và phạm vi quyền, đối chiếu người được phép |
| **Tích hợp** | Thông điệp/sự kiện đã thực sự **rời nguồn, đến đích và được xử lý** chưa? | EWM xác nhận nghiệp vụ nhưng IM chưa ghi nhận; IDoc ở trạng thái lỗi | Interface message/correlation ID, queue, IDoc/AIF/application log và chứng từ đích |
| **Trình tự** | Các **tiền điều kiện**, bước release, approval, stock posting, kỳ kế toán hoặc trạng thái tài liệu đã hoàn thành chưa? | Lập invoice cho PO có GR-based IV trước khi GR; PGI khi stock còn QI | Document flow, statuses, timestamps, posting records, workflow/warehouse tasks |

**Năm nhóm này không loại trừ lẫn nhau.** Ví dụ, lỗi tích hợp có thể do một trường master data bắt buộc bị thiếu; thông điệp đến đích nhưng bị từ chối vì cấu hình tài khoản. Khi đó cần ghi **triệu chứng tại tầng tích hợp** và **nguyên nhân gốc tại master/config**, tránh gán một nhãn duy nhất khi dữ liệu chứng minh chuỗi nguyên nhân.

Các khả năng khác, như lỗi chương trình tùy chỉnh, lỗi sản phẩm, bất nhất dữ liệu hoặc hạ tầng, vẫn có thể tồn tại. Chỉ chuyển sang giả thuyết đó **sau khi các tiền điều kiện thuộc năm nhóm trên đã được kiểm tra**, có bằng chứng tái hiện và có nhóm kỹ thuật cùng đánh giá.

### 2.1. Khung câu hỏi “ai – cái gì – ở đâu – khi nào – đến đâu?”

Mỗi ca điều tra phải mô tả được:

| Chiều | Dữ kiện cần thu |
|---|---|
| **Ai** | User/role, team, business partner, đối tượng liên quan; không ghi mật khẩu |
| **Cái gì** | Transaction/app, business action, material/PO/production order/delivery/accounting document |
| **Ở đâu** | System, client, environment, company code, plant, purchasing organization, sales area, warehouse |
| **Khi nào** | Thời điểm lỗi và múi giờ, document date, posting date, pricing/effective date, fiscal period |
| **Đã tới đâu** | Có document ID chưa; trạng thái lưu, release, post, confirm, send/receive/clear như thế nào? |
| **Kỳ vọng** | Kết quả đúng căn cứ theo requirement/test case nào, số lượng và giá trị bao nhiêu? |
| **Quan sát** | Thông báo lỗi nguyên văn, mã thông báo, log, chứng từ nguồn/đích, ảnh màn hình đúng thời điểm |

Một báo cáo “GR không chạy” mà thiếu **PO item, posting date, movement type, plant, user và log** chưa đủ để sửa an toàn. Trước tiên phải dựng lại được giao dịch đang được thử.

## 3. Khoanh vùng điểm đứt thay vì nhìn màn hình cuối

Một quy trình SAP không phải một nút bấm duy nhất. Hãy mô tả từng bước cùng **đầu vào, tiền điều kiện, chứng từ đầu ra**:

~~~mermaid
flowchart TD
    A["Nhận incident, mô tả expected vs actual"] --> B["Khóa system/client, tổ chức, ngày, user, chứng từ"]
    B --> C["Dựng luồng chứng từ và xác định bước đầu tiên sai"]
    C --> D{"Đã có dữ liệu chủ hợp lệ?"}
    D -->|Chưa| E["Master: org / validity / status / dependencies"]
    D -->|Có| F{"Quy tắc cấu hình phù hợp?"}
    F -->|Chưa| G["Customizing / determination / posting rules"]
    F -->|Có| H{"Có lỗi authorization thực tế?"}
    H -->|Có| I["Role/authorization owner phân tích và cấp đúng quyền"]
    H -->|Không| J{"Bước trước đã hoàn tất?"}
    J -->|Chưa| K["Sequence: approval / release / GR / confirmation / period"]
    J -->|Có| L{"Có ranh giới hệ thống hay queue?"}
    L -->|Có| M["Integration: message, queue, mapping, target posting"]
    L -->|Không| N["Xem log ứng dụng, validation, data inconsistency, code"]
    E --> O["Thử lại có kiểm soát và đối chiếu chứng từ"]
    G --> O
    I --> O
    K --> O
    M --> O
    N --> O
~~~

**Sơ đồ là thứ tự khoanh vùng gợi ý, không phải cây quyết định tuyệt đối.** Một lỗi authorization có thể xảy ra ngay ở bước đọc master; một lỗi cấu hình có thể chỉ xuất hiện khi interface đích post FI; một bước bị thiếu có thể được hệ thống cho phép thực hiện sau theo cấu hình. Hướng đi đúng là **dùng bằng chứng kiểm tra giả thuyết**, không chỉ thử lần lượt cho tới khi có một thao tác thành công.

### 3.1. Điểm đứt đầu tiên (first failing transition)

Ví dụ với **Procure-to-Pay**:

~~~text
Supplier/BP + Material + Source/Conditions
    → Purchase Order
    → Approval/Release (nếu yêu cầu)
    → Goods Receipt / material document
    → Inventory + FI posting theo định giá
    → Invoice Receipt
    → AP/GRIR/Tax
    → Payment/Clearing
~~~

Nếu PO không tạo được, **chưa cần phân tích GR/IR**. Nếu PO và GR đã post đúng nhưng invoice bị chặn, tập trung invoice verification, matching, quyền và các tiền điều kiện của **invoice**, không tự tạo lại PO. Nếu invoice đã post nhưng báo cáo FI không thấy, kiểm tra **company code, ledger, posting date, document status và account mapping** trước khi gán lỗi tích hợp.

### 3.2. Một giao dịch phải có cả trạng thái lẫn bằng chứng

| Trạng thái quan sát | Suy luận được | Chưa thể suy luận |
|---|---|---|
| Người dùng nhập xong form nhưng chưa Save | Có dữ liệu nhập dự kiến | Chưa có giao dịch được post |
| Có số chứng từ nhưng đang parked/held hoặc chờ phê duyệt | Có đối tượng/chứng từ trong hệ thống | Chưa chắc đã cập nhật tồn kho hoặc sổ cái |
| Material document đã post | Có biến động vật tư theo nghiệp vụ | Chưa chắc có accounting document nếu giao dịch không định giá |
| Accounting document đã post | Bút toán FI được ghi nhận theo posting date/ledger phù hợp | Chưa chắc báo cáo đang lọc đúng company code/kỳ |
| Source system hiển thị “sent” | Có nỗ lực gửi hoặc trạng thái phát hành ở nguồn | Chưa chứng minh đích đã xử lý và post thành công |
| Interface đích báo “processed” | Thông điệp đã được xử lý theo định nghĩa status | Phải kiểm tra **business document** thực sự được tạo, không trùng lặp |

## 4. Nhận diện lỗi master data

Lỗi dữ liệu chủ thường có tính **đặc thù theo object hoặc tổ chức**: cùng giao dịch, material A chạy được nhưng material B lỗi; supplier S1 tạo được PO tại purchasing organization P100 nhưng không tạo được ở P200.

### 4.1. Những khóa và điều kiện cần đối chiếu

| Object | Khóa tổ chức hoặc phụ thuộc | Dấu hiệu thường gặp |
|---|---|---|
| **Material/Product** | Plant, storage/valuation views, sales organization/distribution channel, UoM, valuation class, price control, batch status | Mã tồn tại nhưng không thể dùng trong plant/sales area; post lỗi valuation hay conversion |
| **Business Partner – supplier** | Role và purchasing-organization/company-code data, purchasing/posting blocks, payment/tax data | Supplier chỉ có general data; PO hoặc supplier invoice không dùng được |
| **Business Partner – customer** | Sales-area/company-code data, sold-to/ship-to/bill-to/payer, credit/block flags | Sales order, delivery hoặc billing thiếu dữ liệu hoặc bị chặn |
| **BOM/routing/production version** | Plant, usage/alternative, work center, ngày hiệu lực, lot-size range, status | Production order không chọn được cấu trúc phù hợp |
| **Pricing/source determination** | Key combination, condition validity, source list/contract/info record, tổ chức | Không tìm giá hoặc nguồn cung mong đợi, chọn record khác |
| **FI/CO master** | G/L account, cost center, profit center, functional/controlling assignments và hiệu lực | Posting không hợp lệ, CO object bị khóa hoặc thiếu |

**Cách chứng minh:** Xem đúng object tại **cấp tổ chức và ngày giao dịch**, so với một object chạy thành công ở cùng điều kiện; tìm trường thiếu, khác hiệu lực hoặc bị block. Một ảnh chụp material tại plant 1000 **không chứng minh** material đó đã được extend sang plant 2000.

### 4.2. Ngày hiệu lực và trạng thái thường bị bỏ qua

- Giá bán tồn tại nhưng **pricing date** của sales order nằm ngoài valid-from/valid-to.
- BOM có hiệu lực nhưng **production version** không phù hợp ngày hoặc lot size.
- Supplier được mở cho company code nhưng chưa có **purchasing data** tại purchasing organization.
- Material có plant-specific status **cảnh báo ở một nghiệp vụ, chặn ở nghiệp vụ khác** theo cấu hình.
- Stock còn trong **quality inspection/blocked**, khiến người dùng lầm tưởng material master bị khóa.

Trạng thái hàng tồn không phải master data của material; phải phân biệt **material status** với **stock type** và **document status**. Một lỗi có thể được báo thành một câu “Material not available” dù nguyên nhân là stock chưa được release từ QM.

### 4.3. Bài kiểm tra phân loại

Nếu user A và user B dùng cùng supplier tại cùng P100 đều không tạo được PO, nhưng với supplier khác thì chạy, **master data là giả thuyết mạnh**. Tuy nhiên vẫn cần kiểm tra supplier đó có điều kiện chiết khấu, tax classification hoặc account group đặc biệt kích hoạt cấu hình khác. **So hai object chưa chứng minh nguyên nhân**, chỉ giúp thu hẹp phạm vi.

## 5. Nhận diện lỗi cấu hình (customizing)

Lỗi cấu hình thường xuất hiện khi **một quy tắc áp dụng cho cả lớp đối tượng**: mọi material có valuation class VC-X ở plant 1000 không post được, trong khi VC-Y thì được; hoặc tất cả billing documents thuộc một loại hóa đơn không chuyển được sang FI.

| Vùng cấu hình | Ví dụ thiếu/sai | Dấu vết cần xem |
|---|---|---|
| **Enterprise structure** | Thiếu gán plant ↔ company code, sales org/distribution channel/plant, purchasing org/plant | Organizational assignment và org keys trong document |
| **MM movement & account determination** | Movement type/valuation class thiếu G/L account hoặc account modifier | Material document, accounting log, cấu hình BSX/GBB/WRX/PRD khi liên quan |
| **SD pricing & billing** | Access sequence, condition type, tax/account determination, document copy control sai | Pricing analysis, billing document flow, FI transfer log |
| **PP production** | Order type, scheduling, production version selection, confirmation/backflush/GR controls | Production order status, master selection log, controlling settings |
| **FI/CO** | Posting period variant, field status, document type, controlling assignments, settlement rules | Error message, FI/CO document, account and company code settings |
| **QM/EWM integration rules** | Inspection type/stock posting, warehouse-stock category mapping, movement/process type | Inspection lot, stock status, warehouse task và application log |

**Không phân loại mọi lỗi G/L thành “config”.** Một material thiếu valuation class là **master data**, còn valuation class đã đúng nhưng hệ thống chưa gán account cho transaction/valuation area mới là **account determination configuration**. Một G/L có thể bị khóa posting ở master FI thay vì thiếu account determination.

### 5.1. Kiểm tra cấu hình có thẩm quyền

- Xác định **transaction key, account modifier, valuation area/grouping code, valuation class** hoặc keys khác mà chứng từ đã sử dụng.
- So **business process flow** và **expected config design**, không chỉ so hai client DEV và QA.
- Xác minh change transport đã vào đúng system/client, còn hiệu lực và không có cấu hình bị ghi đè.
- Kiểm tra kết quả ở **các test cases đại diện**, vì sửa một điều kiện determination có thể ảnh hưởng nhiều loại nghiệp vụ.

Chỉ người được phép mới thay customizing; **không sửa trực tiếp trong môi trường production** chỉ để đưa một chứng từ lỗi đi qua. Mọi thay đổi cần chủ sở hữu, thử nghiệm hồi quy và phê duyệt theo change control.

## 6. Nhận diện lỗi quyền (authorization)

Lỗi quyền thường liên quan **user, vai trò hoặc organizational authorization**, ví dụ một user xem được PO nhưng không được tạo/approve; được thao tác tại company code VN01 nhưng không được thao tác ở VN02.

### 6.1. Phép thử có kiểm soát

1. Ghi **user ID**, application/transaction, system/client, thời điểm, organization và thao tác chính xác gây lỗi.
2. Thu **mã thông báo authorization** hoặc bằng chứng từ security trace, không dựa trên ảnh “Access denied” bị cắt mất phần chi tiết.
3. Kiểm tra **đối tượng quyền (authorization object)**, hoạt động (activity) và giá trị organization theo hệ thống thực tế.
4. So với một **test account được phép theo chính sách**, cùng dữ liệu/cùng bước, nếu được nhóm security phê duyệt.
5. Giao IAM/Security owner đánh giá vai trò phù hợp; chỉ thực hiện lại sau khi thay đổi quyền được duyệt.

Trong SAP GUI, **SU53** có thể hiển thị kiểm tra quyền thất bại gần nhất; nó **không bảo đảm** lúc nào cũng là điểm thất bại cần tìm (một bước khác có thể ghi đè). Người có quyền quản trị có thể sử dụng **STAUTHTRACE** hoặc công cụ trace authorization phù hợp để kiểm tra có hệ thống. Trong ứng dụng Fiori cần kiểm tra cả **role/catalog/authorization ở ứng dụng, OData/service access** và backend, theo kiến trúc/phiên bản được triển khai.

### 6.2. Dấu hiệu không đủ để kết luận thiếu quyền

| Hiện tượng | Vì sao chưa chắc là authorization |
|---|---|
| User B thấy một nút bị disable | Có thể là document status, workflow hoặc app logic |
| User A chạy được, user B chạy không được | Có thể khác default plant, selection variant, dữ liệu nhập hoặc ngày |
| Người dùng không thấy PO trong danh sách | Có thể bộ lọc, company code khác hoặc search authorization; cần kiểm tra từng khả năng |
| Không post được FI | Có thể kỳ đóng, G/L blocked, thiếu đối tượng CO, chứ không chỉ thiếu quyền |

**Không cấp SAP_ALL hay quyền quản trị rộng để “thử cho nhanh”.** Thử nghiệm quyền phải tuân thủ nguyên tắc quyền tối thiểu (*least privilege*) và phân tách nhiệm vụ (*segregation of duties*). Không hướng dẫn vượt quyền, mượn tài khoản hay tắt security controls để khắc phục một lỗi nghiệp vụ.

## 7. Nhận diện lỗi tích hợp

Một quy trình tích hợp có **hai ranh giới** cần xác nhận: **nguồn đã gửi thành công chưa** và **đích đã xử lý/post chứng từ chưa**. “Sent” ở nguồn và “posted” ở đích không đồng nghĩa.

### 7.1. Dấu vết tối thiểu của một thông điệp

| Điểm | Bằng chứng |
|---|---|
| **Source business document** | ID, object type, event/time, status, số lượng và currency |
| **Outbound message** | Message ID, interface/channel, gửi lúc nào, payload key, status |
| **Middleware/transport** | Correlation ID, mapping status, retry/error, queue và receiver |
| **Inbound processing** | Message đã tới, validation, authorization/service availability và application log |
| **Target business posting** | Material/financial/delivery document đã tạo hay chưa, reference đến source |
| **Reconciliation** | Số lượng/value trên source và target, xử lý duplicate và trạng thái hoàn tất |

### 7.2. Các công cụ chẩn đoán thường gặp

- **IDoc:** Có thể tra cứu **WE02/WE05**, phân biệt trạng thái đã xử lý, lỗi ứng dụng hay đang chờ; trong hệ thống phù hợp có thể có **BD87** để xử lý lại theo quy trình được duyệt.
- **qRFC/queue:** Các màn hình như **SMQ1/SMQ2** có thể hữu ích khi kiến trúc dùng queue; cần xem tên queue, lỗi, receiver và thứ tự message.
- **Application log:** **SLG1** hoặc log ứng dụng tương đương để xem lỗi validation/business object.
- **SAP Application Interface Framework (AIF):** Một số giải pháp dùng màn hình/ứng dụng AIF để phân tích thông điệp, mapping, reprocess có thẩm quyền.
- **SAP EWM:** Dùng warehouse monitor và tình trạng warehouse task/delivery/interface thực tế; số liệu EWM và IM có thể không đồng thời.
- **OData/Fiori và các tích hợp khác:** Người được phép có thể dùng service/application error log và giám sát integration platform theo kiến trúc đã triển khai.
- **Background job:** Nếu nghiệp vụ cần batch processing, kiểm tra job scheduler/log (ví dụ **SM37** trong hệ thống thích hợp); thiếu job chạy không nhất thiết là lỗi master data.

**Mỗi công cụ phải phù hợp giao thức thực tế.** Nếu interface dùng API synchronous, không có lý do tìm IDoc. Nếu không có EWM, một chênh lệch giữa stock reports không nên tự động phân loại là EWM queue error.

### 7.3. Lỗi ở lớp transport hay lỗi dữ liệu tại đích?

Giả sử nguồn gửi **50 EA** và middleware báo “delivered”, nhưng đích không tạo material document:

- Nếu inbound không nhận thông điệp, kiểm tra **routing, endpoint, connectivity, queue** và trạng thái truyền.
- Nếu inbound nhận nhưng trả “material not extended to plant 1000”, nguyên nhân gốc là **master data tại đích**, dù lỗi được hiển thị trên giao diện tích hợp.
- Nếu inbound báo thiếu account determination, nguyên nhân gốc là **customizing/valuation** tại đích.
- Nếu inbound đang chờ chứng từ nguồn hoặc release trước đó, vấn đề có thể thuộc **sequence/dependency**.

Do vậy, phân loại defect có thể ghi **Detection layer = Integration**, **Root cause = Master Data**; giữ cả hai để định tuyến đúng team và không bỏ qua điểm giám sát interface.

### 7.4. Nguyên tắc xử lý lại

Trước khi *retry/reprocess*:

1. Xác định hệ thống đích **đã tạo chứng từ hay chưa**; có thể thông điệp bị timeout sau khi commit.
2. Kiểm tra **business key và cơ chế tránh trùng (idempotency/duplicate detection)**, không gửi lại mù quáng.
3. Khắc phục nguyên nhân gốc và xem quy trình hỗ trợ retry, reset hoặc cancel.
4. So sánh source–target sau xử lý; ghi message ID, document ID và audit log.

**Gửi lại một goods receipt đã post** có thể làm tăng tồn trùng nếu interface không chặn duplicate. Tuyệt đối không dùng “resend” như một thao tác thử vô hại.

## 8. Nhận diện lỗi trình tự thực hiện và trạng thái chứng từ

Trình tự thường tạo **điều kiện trạng thái** cho các bước sau. SAP có thể cho phép biến thể, nhưng mọi test phải tuân theo **quy trình được cấu hình và chính sách phê duyệt**.

| Quy trình | Tiền điều kiện điển hình | Nếu thiếu bước |
|---|---|---|
| **P2P** | PO hợp lệ; release/approval nếu có; GR khi GR-based invoice verification yêu cầu | Invoice không được nhận như dự kiến hoặc không tìm được GR tham chiếu |
| **PP** | Production order đã đủ điều kiện release; vật tư có thể xuất; xác nhận/GR theo thiết kế | GI, confirmation hoặc GR bị từ chối/không đúng giá trị |
| **QM → SD** | Hàng đang ở quality stock cần usage decision và stock posting phù hợp trước khi giao từ unrestricted | Kho có tổng tồn nhưng không có stock khả dụng cho picking/PGI |
| **SD O2C** | Sales order hợp lệ, delivery/picking/PGI theo luồng delivery-related billing | Không lập billing mong đợi; tùy cấu hình có thể có order-related billing khác |
| **FI/CO close** | Chi phí, GI/GR, invoice, WIP/variance/settlement và kỳ mở phù hợp | Đánh giá sai số dư, báo cáo kết kỳ chưa phản ánh đủ posting |
| **Warehouse/EWM** | Warehouse task xác nhận, goods movement và queue tích hợp hoàn tất đúng thứ tự | Tồn kho nguồn/đích hoặc hàng sẵn giao thể hiện khác nhau |

**Lưu ý:** “Chưa release” là trạng thái **chứng từ**, không tự động là lỗi dữ liệu chủ. “Kỳ FI đã đóng” có thể là **control/cấu hình kế toán và quy trình cut-off**, không phải lỗi quyền. Nguyên nhân phải được ghi theo **điều kiện thực tế gây chặn**.

### 8.1. Ví dụ invoice trước GR

Một purchase order chọn **GR-based invoice verification**. Test yêu cầu invoice tham chiếu GR, nhưng người dùng chạy MIRO trước khi post GR. Khi đó vấn đề có thể là **thiếu bước tiên quyết**, không phải supplier master hoặc FI configuration. Tuy nhiên, với PO/item không sử dụng GR-based IV, invoice trước GR có thể là luồng **được phép**. Phải kiểm tra **PO item flags và expected process** thay vì khẳng định mọi trường hợp MIRO trước MIGO đều sai.

### 8.2. Trạng thái “post thành công” nhưng bước sau bị chặn

Một production order đã có GR thành phẩm 100 EA vào **quality inspection stock**. Người dùng muốn PGI 100 EA từ unrestricted stock nhưng thấy thiếu hàng. Master material có thể hoàn toàn đúng; điểm thiếu là **QM usage decision/stock posting chuyển stock** hoặc điều kiện ATP/batch/warehouse khác. Kiểm tra stock type, inspection lot và actual documents; **không tạo thêm GR 101** để tăng ảo hàng có sẵn.

## 9. Phương pháp kiểm chứng có thể tái hiện (reproducible diagnosis)

Một quy trình điều tra tốt có **phép thử xác nhận** và **phép thử bác bỏ giả thuyết**:

| Giả thuyết | Thử nghiệm có kiểm soát | Điều kiện bác bỏ |
|---|---|---|
| Thiếu supplier purchasing data | So BP supplier với P100/P200, thử cùng PO data trên supplier chuẩn | Đã đủ role/org, không block, lỗi vẫn lặp ở nhiều supplier cùng tổ chức |
| Thiếu account determination | Kiểm tra valuation class/transaction key, đối chiếu cùng movement với material khác | Config mapping đầy đủ, accounting document lỗi vì nguyên nhân khác |
| Thiếu authorization | Thu trace quyền của user lỗi với cùng transaction/org | Không có failed auth liên quan và lỗi lặp với user có quyền, ở cùng dữ kiện |
| Interface bị kẹt | Truy message ID, queue, target posting | Đích đã post chứng từ đúng, báo cáo chỉ lọc sai hoặc chưa refresh |
| Sai thứ tự | Kiểm tra trạng thái bước trước, thực hiện prerequisite hợp lệ trong test cô lập | Prerequisite đã đủ từ trước mà lỗi vẫn xảy ra |

Để kiểm soát rủi ro, phép thử trong QA/UAT nên **chỉ thay đổi một biến mỗi lần**: cùng user, cùng organization, cùng ngày, cùng object, chỉ khác một master view hoặc trạng thái đã được cho phép. Khi có sự khác biệt, ghi rõ **giá trị trước/sau**, không chỉ ghi “đã sửa chạy được”.

### 9.1. Cấu trúc bằng chứng Before–Action–After

~~~text
BEFORE:
  System/client; company code/plant/org; user/role
  Business document IDs; relevant master values/status/validity
  Error message ID/text, log/message ID, timestamp + timezone
ACTION:
  Thay đổi có phê duyệt, owner, transport/master record
  Transaction/app, timestamp, reference
AFTER:
  Repeat same test scenario và cùng các keys
  Document ID mới, status, accounting/material document
  Số lượng/value expected vs actual; regression result
CONCLUSION:
  Root cause classification + supporting evidence
  Detection layer, downstream impact, residual issues
~~~

Nguyên tắc **“một biến mỗi lần”** có thể khó tuyệt đối trong integration; khi cần xử lý nhiều phụ thuộc cùng lúc, phải ghi rõ thứ tự thay đổi và bằng chứng xác nhận từng bước.

## 10. Tình huống xuyên suốt MM–PP–SD–FI/CO

Đây là **dữ kiện đào tạo độc lập**, không cộng với các ví dụ khác trong bài. Doanh nghiệp có:

- **Company code VN01**, **plant 1000**, purchasing organization **P100**, sales area **S100/10/00**; storage locations **RM01** cho nguyên vật liệu và **FG01** cho thành phẩm.
- Material **RM-420** (base UoM EA), giá nhập hàng và giá trị xuất giả định **125.000 VND/EA**, tồn đầu **0 EA**; material **FG-520**, standard price **300.000 VND/EA**, tồn đầu **0 EA**.
- BOM: **2 EA RM-420 cho 1 EA FG-520**; production version/routing hợp lệ cho lệnh **20 EA FG** ngày **15/01/2027**.
- Supplier **SUP-A** phải có dữ liệu mua hàng ở **P100**, customer **CUS-B** phải có sales area **S100/10/00**; giá bán FG-520 là **450.000 VND/EA** tại ngày pricing 15/01/2027.
- Không có thuế, chênh tỷ giá, chiết khấu, QM/EWM, special stock, hao hụt hoặc biến động khác; mọi giá trị dùng **VND**. Chi phí hoạt động sản xuất được ghi lên lệnh **1.000.000 VND**, tạo tổng chi phí lệnh bằng giá trị GR thành phẩm trong giả định.

### 10.1. Luồng chuẩn cần kiểm chứng

| Bước | Sự kiện chuẩn | Expected quantity và amount |
|---|---|---|
| 1 | PO **50 EA RM-420**, giá 125.000/EA | PO net **6.250.000 VND**; chưa tăng tồn |
| 2 | GR 101 từ PO 50 EA | RM stock **50 EA**, tăng giá trị **6.250.000 VND**; có đối ứng GR/IR trong mô hình giả định |
| 3 | Supplier invoice cho 50 EA, đúng giá | Công nợ AP **6.250.000 VND**, đối ứng GR/IR theo cấu hình |
| 4 | Production order 20 FG, đã release | BOM cần **40 EA RM** |
| 5 | GI 261: 40 EA RM vào order | RM còn **10 EA**, giá trị tồn RM **1.250.000 VND**; Nợ order **5.000.000 VND** |
| 6 | Xác nhận và ghi chi phí hoạt động | Thêm **1.000.000 VND** trên order theo dữ kiện |
| 7 | GR 101 thành phẩm 20 EA | FG tăng **20 EA**, giá trị **6.000.000 VND**, order credit tương ứng |
| 8 | Sales order/delivery/PGI 12 EA FG | FG còn **8 EA**, giá trị tồn FG **2.400.000 VND**, COGS giả định **3.600.000 VND** |
| 9 | Billing 12 EA với giá 450.000/EA | Doanh thu chưa thuế **5.400.000 VND**, AR theo quy trình |

Tổng giá trị hàng tồn sau các bước, khi không có biến động khác:

~~~text
RM cuối = 50 - 40 = 10 EA; giá trị = 10 x 125.000 = 1.250.000 VND
FG cuối = 20 - 12 =  8 EA; giá trị =  8 x 300.000 = 2.400.000 VND
Tổng giá trị tồn cuối           = 3.650.000 VND

Chi phí lệnh = 40 x 125.000 + 1.000.000 = 6.000.000 VND
Giá trị GR FG = 20 x 300.000            = 6.000.000 VND
Chênh minh họa giữa debit và GR credit  = 0 VND, trước nghiệp vụ khác
Doanh thu billing 12 FG                 = 5.400.000 VND
COGS giả định PGI                       = 3.600.000 VND
Lãi gộp minh họa                        = 1.800.000 VND
~~~

Các số được cố định để người học đối chiếu quantity/value, **không phải cam kết số dư production order thực tế luôn bằng 0** hay FI luôn post một đối ứng giống nhau. Trong dự án thật phải kiểm tra cost estimate, price control, account determination, taxes và settlement.

### 10.2. Năm ca sai lệch trong cùng thiết kế test

Mỗi ca dưới đây được **chạy riêng từ dữ liệu đầu vào sạch** hoặc môi trường/bản sao test được kiểm soát. **Không cộng dồn** các trạng thái lỗi của năm ca vào luồng chuẩn.

| Ca | Quan sát | Giả thuyết ưu tiên | Bằng chứng xác nhận | Việc không nên làm |
|---|---|---|---|---|
| **A – Master data** | PO không nhận SUP-A tại P100; BP general data có | Thiếu supplier purchasing extension/role hoặc bị purchasing block | BP role và data tại P100, trạng thái, thông báo khi tạo PO | Tạo supplier mới ngẫu nhiên hoặc tắt kiểm soát BP |
| **B – Cấu hình** | GR từ PO đã được ghi nhận nhưng accounting posting báo thiếu G/L cho valuation class của RM | Account determination chưa map phù hợp với BSX/WRX theo nghiệp vụ thực | Valuation class, valuation area, transaction key, application/posting log và thiết kế G/L | Ghi journal FI tùy ý để thay một lỗi cấu hình MM |
| **C – Quyền** | User X xem PO, nhưng bị chặn phê duyệt PO; user được ủy quyền có thể duyệt | Authorization/workflow responsibility thiếu tại phạm vi P100 | Trace authorization, workflow assignment, role/org; exact message | Cấp quyền quản trị toàn hệ thống hoặc chia sẻ tài khoản |
| **D – Tích hợp** | Scanner/warehouse source hiển thị gửi GR 50 EA, IM chưa có material document | Thông điệp pending/lỗi ở interface; nguyên nhân gốc còn phải xác định | Source reference, message/queue log, target status, tồn trước/sau | Post thêm GR thủ công khi chưa kiểm tra duplicate |
| **E – Trình tự** | GI 261 bị chặn vì production order chưa được release theo quy trình | Bước release chưa hoàn tất | Order status, release authorization/approval, lỗi GI, flow | Sửa BOM hay tăng stock để tránh bước release |

**Đọc đúng ca B:** GR “đã ghi nhận” ở đây có thể là **người dùng đã nhập và hệ thống đang cố post** nhưng accounting posting chưa thành công; cần kiểm tra **material document có được commit hay không**. Không mặc định đã có material document hoặc đã tăng tồn khi FI posting báo lỗi. Trong hệ thống thật, kiểm chứng **atomicity/transaction status** qua document IDs thay vì suy từ lời kể.

### 10.3. Phân tích sâu ca D: integration hay master?

Giả sử message đến đích và application log báo:

~~~text
Source: Warehouse GR reference EXT-GR-501
Quantity: 50 EA RM-420
Target plant: 1000
Inbound processing: FAILED
Cause reported: Material RM-420 not maintained for plant 1000
Target material document: NOT CREATED
~~~

Lúc này:

1. **Triệu chứng quan sát:** interface không post GR vào SAP IM.
2. **Tầng phát hiện:** integration/inbound application processing.
3. **Nguyên nhân gốc được kiểm chứng cần tìm:** material master chưa được mở đúng plant 1000; xác minh tại material view và log.
4. **Owner:** MM master-data steward xử lý data; integration team giám sát retry, kiểm soát duplicate.
5. **Validation sau sửa:** cùng message/bối cảnh được reprocess qua cơ chế hỗ trợ, **một** material document 101 tạo cho 50 EA, stock RM tăng 50 EA và FI đối ứng đúng theo định giá.

Như vậy **“integration failed” không tự đồng nghĩa phần mềm middleware sai**. Ghi **hai nhãn tầng phát hiện và nguyên nhân gốc** giúp báo cáo defect chính xác hơn.

## 11. Mẫu hồ sơ defect/incident và định tuyến owner

| Trường | Mẫu nội dung |
|---|---|
| **Incident ID** | SAP-INC-2027-014 (minh họa) |
| **Business impact/priority** | Không nhận GR cho đơn mua hợp lệ, có nguy cơ thiếu tồn để chạy PP |
| **System/client và release** | QA system/client được ghi chính xác, có thông tin deployment |
| **Org scope** | Company code VN01; plant 1000; purchasing organization P100 |
| **Source/target references** | PO/item, external GR ID, message ID, target document nếu có |
| **Expected / actual** | Expected GR 50 EA, value 6.250.000; actual không có material document |
| **Time & dates** | Timestamp có múi giờ, posting date, thời điểm interface queue |
| **Evidence** | Error message gốc, source data, interface log, master data/authorization/config snapshot |
| **Hypotheses & exclusions** | Đã loại trừ mismatch UoM, sai plant, PO bị chặn chưa? |
| **Detection layer / root cause** | Interface / master-data extension (chỉ khi đủ bằng chứng) |
| **Owner & approver** | MM Data Steward, Integration Lead; Finance/Security nếu liên quan |
| **Remediation/change ID** | Master change hoặc transport, approval, số lần retry đã thực hiện |
| **Retest/closure evidence** | Material doc 101, FI doc nếu định giá, stock và PP flow cập nhật |

Nên có thêm **mức độ chắc chắn**:

- **Confirmed:** Đã chỉ ra được trường/cấu hình/status/log và retest có kiểm soát chứng minh lỗi hết.
- **Probable:** Có bằng chứng phù hợp nhưng còn ít nhất một giả thuyết khác chưa loại trừ.
- **Unknown/Pending:** Mới có triệu chứng; chưa khẳng định root cause và chưa được sửa dựa trên phỏng đoán.

### 11.1. RACI/owner theo nhóm

| Nhóm nguyên nhân | Owner xử lý điển hình | Vai trò xác minh liên quan |
|---|---|---|
| Master data | Data Steward/BP/Material Master Lead | MM/SD/PP/FI key user xác nhận business rules |
| Cấu hình | SAP Functional Lead, Solution Architect | Finance/Process Owner duyệt thiết kế, Basis/transport khi cần |
| Quyền | IAM/SAP Security | Business role owner, SoD reviewer, người dùng được phép |
| Tích hợp | Integration/AIF/API/EWM Lead | Source owner, target Functional Lead, Basis monitoring |
| Trình tự | Business Process Owner/Key User | Functional consultant xác minh preconditions và test script |
| Lỗi program/sản phẩm nếu phát sinh | Development/Technical Support | Functional tái hiện, xác minh master/config/integration đã loại trừ |

Một incident có thể cần nhiều owner; người điều phối phải chỉ rõ ai chịu trách nhiệm **nguyên nhân gốc**, ai **giám sát hồi phục downstream** và ai **ký xác nhận nghiệp vụ**.

## 12. Điểm kiểm chứng FI/CO: lỗi số lượng, giá trị hay báo cáo?

Ngay cả khi **material document đã post**, bút toán kế toán và báo cáo cần được truy độc lập:

| Hiện tượng | Hướng kiểm chứng | Nhóm lỗi có thể |
|---|---|---|
| GR 101 có stock quantity nhưng không có FI journal như người dùng mong | Vật tư/stock có được định giá không; tài liệu FI có cần phát sinh trong nghiệp vụ này? | Bản chất transaction, master valuation, cấu hình hoặc báo cáo |
| Có FI journal nhưng inventory account khác | Valuation class, plant/valuation area, transaction key, account determination | Master hoặc customizing |
| Tồn MM đúng, số dư FI lệch | Currency/ledger/cutoff, manual journal vào inventory, ML adjustments | Trình tự closing, config/accounting policy, dữ liệu report |
| Production order có dư Nợ sau GR thành phẩm | Order cost/GR credit, WIP/variance/settlement đã hoàn tất chưa | Trình tự thực hiện, master costing hoặc cấu hình CO |
| COGS chưa xuất hiện sau SD billing | Delivery PGI đã post chưa, luồng billing loại nào, FI document và date | Trình tự, loại nghiệp vụ, config, quyền |
| Hạch toán chỉ lỗi với một user | Role posting/ledger/company code, account assignment và workflow | Quyền; không loại trừ các nguyên nhân khác |
| FI report không thấy chứng từ mà màn hình source đã thấy | Chứng từ có posted/parked không; company code, ledger, kỳ, posting date | Filter/report scope, sequence/status, integration |

Ví dụ, **FI inventory lớn hơn MM stock value** không tự chứng minh interface lỗi. Có thể **FI journal trực tiếp**, khác ledger hoặc khác kỳ; cần lập **bridge từ chứng từ FI và material valuation** cùng valuation area/currency trước khi kết luận.

## 13. Bài thực hành chẩn đoán theo bằng chứng

### Đề bài

Trong một môi trường SAP UAT, company code **VN20**, plant **2000**, purchasing organization **P200**, sales area **S200/20/00**, kỳ FI/MM mở. Các case bên dưới **độc lập**, không cộng dồn số liệu hoặc cho rằng mọi lỗi xảy ra cùng lúc.

**Case 1 – Mua hàng:** Supplier **SUP-20** có general BP data và company-code role ở VN20 nhưng thiếu purchasing data của P200. Người thử dùng supplier này tạo PO 80 EA material RM-20, gặp lỗi, trong khi supplier SUP-21 có đủ data tại P200 tạo được PO cùng loại. Chưa có PO document của SUP-20.

**Case 2 – Giá trị FI:** Material **RM-30** có valuation class **VC-30** và đã mở đầy đủ view ở plant 2000. Khi thử GR 101 có định giá, SAP báo không xác định được G/L inventory cho tổ hợp transaction key/valuation class; kiểm tra mapping hiện tại cho thấy chưa duy trì account determination phù hợp với VC-30. Giao dịch chưa post thành công.

**Case 3 – Quyền:** User U-A xem được PO nhưng không release được ở P200. User U-B có quyền được phê duyệt theo policy release thành công cùng một PO; authorized trace của U-A cho thấy kiểm tra quyền liên quan bị từ chối. Không có thay đổi master hoặc PO giữa hai lần thử.

**Case 4 – Tích hợp:** Hệ thống kho ngoài SAP gửi thông điệp GR cho **40 EA** material RM-40 tới plant 2000; outbound log ghi sent, inbound queue báo lỗi và **không có material document ở IM**. Cần xác định liệu transport, mapping, master data hay thứ tự chứng từ tại đích là nguyên nhân gốc.

**Case 5 – Trình tự/QM:** Thành phẩm FG-50 đã được GR **100 EA** vào quality inspection stock, inspection lot có nhưng chưa có usage decision/stock posting. Đội bán hàng muốn PGI **60 EA** từ unrestricted stock và bị báo thiếu stock khả dụng. Chưa có xuất kho hay chuyển stock.

**Yêu cầu:**

1. Phân loại **nhóm nguyên nhân ưu tiên** cho năm case; với case 4, tách **tầng phát hiện** và **nguyên nhân gốc chưa xác định**.
2. Nêu ít nhất **hai bằng chứng** phải kiểm tra cho mỗi case, và **một thao tác không nên làm**.
3. Với case 5, tính số lượng tồn **trong quality inspection stock** trước khi xử lý và giải thích vì sao không nên post thêm GR 101.
4. Với case 4, nếu sau điều tra thấy inbound log báo **“material RM-40 not extended to plant 2000”**, hãy sửa lại phân loại nguyên nhân gốc và mô tả retest an toàn.
5. Thiết kế một dòng **defect record** có đủ keys để team khác tái hiện một case và kiểm tra kết quả sau sửa.

<details>
<summary><strong>Gợi ý đáp án và cách tự đối chiếu</strong></summary>

**1. Phân loại:**

| Case | Phân loại ưu tiên | Căn cứ |
|---|---|---|
| 1 | **Master data** | Supplier không có purchasing data ở đúng P200 |
| 2 | **Customizing/account determination** | VC-30 đã có trong master; thiếu mapping G/L cho nghiệp vụ |
| 3 | **Authorization** | Trace U-A ghi nhận failed authorization, U-B được phép theo policy |
| 4 | **Integration failure tại tầng quan sát; root cause UNKNOWN** | Sent không chứng minh đã post; inbound queue lỗi nhưng chưa đọc nội dung |
| 5 | **Trình tự/QM stock posting** | 100 EA đã GR vào QI, chưa được giải phóng để PGI từ unrestricted |

**2. Bằng chứng và tránh thao tác sai:** Case 1: BP supplier role/organization P200, message khi tạo PO; tránh tạo trùng vendor. Case 2: valuation class và account determination key/mapping, application log; tránh journal FI tự tạo. Case 3: authorization trace, release strategy/workflow và user roles; tránh cấp toàn quyền. Case 4: message/correlation ID, inbound error, target material document/stock; tránh resend khi chưa kiểm tra duplicate. Case 5: stock overview theo stock type, inspection lot/UD và material document 101; tránh GR 101 thêm.

**3.** Trước xử lý, **quality inspection stock có 100 EA**, unrestricted tăng từ GR này **0 EA** theo dữ kiện. Thiếu **60 EA unrestricted khả dụng cho PGI** không chứng minh thiếu hàng vật lý. Cần thực hiện kiểm định, UD/stock posting phù hợp, chỉ giải phóng số lượng được phê duyệt; không tạo lại 101 vì 100 EA đã được hạch toán vào QI.

**4.** Tầng phát hiện vẫn là **Integration**, nhưng nguyên nhân gốc ưu tiên là **Master data** tại đích (RM-40 chưa mở view ở plant 2000). Xác minh material master, bổ sung qua quy trình được phép, kiểm tra inbound trước/sau; sau đó **reprocess thông điệp hiện có theo cơ chế idempotent được phê duyệt**, xác nhận tạo **một** material document 101 đúng **40 EA**, đối chiếu tồn/FI và message status. Nếu log còn chỉ ra thiếu dữ liệu khác, tiếp tục điều tra.

**5.** Ví dụ một dòng record:

~~~text
INC-ID: UAT-INC-004
System/client: QA/200 (giả định)
Org: VN20 / Plant 2000 / Purchasing P200
Object/source: RM-40 / external GR-REF / inbound message ID
Time: timestamp + timezone; posting date
Expected: GR 101 40 EA, target material document + FI nếu có định giá
Actual: message inbound failed, target document NOT CREATED
Detection: Integration | Root cause: Master data after evidence
Evidence: inbound log, material view, message/correlation ID, stock before
Action: approved material extension + controlled reprocessing
Retest: one 101 40 EA, correct stock/accounting, no duplicate
Owner/approver/status: MM Data Steward / Integration Lead / Verified
~~~

</details>

## 14. Checklist kết luận và đóng incident

- [ ] Đã khóa **system/client, org keys, user, thời điểm, document IDs, expected/actual**.
- [ ] Đã tìm **bước đầu tiên sai** trong luồng thay vì nhìn mỗi màn hình cuối.
- [ ] Đã kiểm tra **master data**: role/view, tổ chức, valid date, status/block và phụ thuộc.
- [ ] Đã kiểm tra **customizing**: org assignments, determination rules, movement/account/posting control.
- [ ] Đã kiểm tra **authorization** bằng thông báo/trace và owner được phép, không nới quyền quá mức.
- [ ] Nếu có tích hợp, đã truy **source → outbound → middleware/queue → inbound → target document**.
- [ ] Đã xác minh **prerequisite và sequence**: release/approval, GI/GR, QM UD/stock posting, PGI/billing, kỳ kế toán.
- [ ] Đã phân biệt **reported symptom/detection layer** với **root cause được xác nhận**.
- [ ] Đã phân loại đúng **master/config/auth/integration/sequence** hoặc chuyển kỹ thuật khi có bằng chứng.
- [ ] Đã kiểm tra **duplicate risk** trước retry, reversal hoặc điều chỉnh tồn/GL.
- [ ] Đã thực hiện retest có kiểm soát và **đối chiếu document flow, quantity, value, FI/CO**.
- [ ] Có **issue ID, evidence, owner, approval, change reference, before/after và regression status**.
- [ ] Không sửa trực tiếp database, tạo chứng từ bù, cấp quyền rộng hay ghi FI journal để che lỗi chưa rõ nguồn.

**Kết luận nghiệp vụ:** Một sai lệch trên SAP chỉ được xử lý bền vững khi phân biệt được **đối tượng dữ liệu chủ bị thiếu**, **quy tắc cấu hình sai**, **quyền không phù hợp**, **thông điệp tích hợp chưa hoàn tất** hay **bước nghiệp vụ chưa đủ điều kiện**. Phải truy từ **chứng từ đầu nguồn, trạng thái và logs** qua **material/SD/PP documents** đến **accounting/CO results**, ghi giả thuyết và bằng chứng bác bỏ/xác nhận. Chỉ khi retest chứng minh đúng quy trình, đúng số lượng, giá trị và không phát sinh trùng lặp, defect mới đủ điều kiện đóng.
