# Cùng tồn tại hệ cũ với hệ mới và nối quy trình giữa các wave

## 1. Vì sao phải thiết kế giai đoạn cùng tồn tại?

Trong dự án **ERP_IMPLEMENTATION**, doanh nghiệp có thể triển khai theo nhiều đợt (*rollout waves*) thay vì chuyển toàn bộ pháp nhân, nhà máy, kho, module và quy trình lên ERP cùng một thời điểm. Trong giai đoạn chuyển tiếp, **hệ thống cũ (legacy)** và **hệ thống mới (ERP)** phải cùng tham gia vận hành. Một quy trình nghiệp vụ có thể bắt đầu ở hệ thống mới, đi qua một bước đang chạy trên hệ thống cũ rồi quay lại ERP để ghi nhận kết quả.

Ví dụ, ERP mới quản lý đơn mua và công nợ phải trả, nhưng kho vẫn dùng WMS cũ trong vài tuần trước khi chuyển sang module kho của ERP. Đơn mua được tạo ở ERP, gửi sang WMS cũ để nhận hàng, kết quả nhận hàng được trả về ERP để đối chiếu hóa đơn và ghi nhận công nợ. Nếu hai hệ thống không thống nhất ID, trạng thái và trách nhiệm dữ liệu, doanh nghiệp có thể nhận hàng nhưng không ghi nhận được, nhận trùng, thanh toán sai hoặc không xác định được hệ thống nào đang có thẩm quyền.

**Cùng tồn tại không chỉ là giữ hai ứng dụng chạy song song.** Đây là một trạng thái vận hành có thời hạn, cần thiết kế rõ:

- Quy trình nào chạy ở hệ cũ, quy trình nào chạy ở ERP và quy trình nào đi qua cả hai.
- Hệ thống nào là nguồn chuẩn (*system of record*) cho từng đối tượng dữ liệu và từng trạng thái giao dịch.
- Dữ liệu được chuyển, đồng bộ, đối soát và sửa sai như thế nào.
- Người dùng làm việc ở đâu, ai được quyền tạo/sửa/duyệt, và bên nào chịu trách nhiệm khi giao dịch bị kẹt.
- Điều kiện nào cho phép chuyển một quy trình hoặc đơn vị sang wave tiếp theo, và khi nào hệ cũ được ngừng ghi giao dịch.

Bài học thuộc chương **Lộ trình và kế hoạch**, giúp nhóm dự án lập kế hoạch rollout theo wave nhưng vẫn giữ được luồng nghiệp vụ xuyên suốt, chất lượng dữ liệu, kiểm soát tài chính và khả năng hỗ trợ vận hành. Nội dung gắn trực tiếp với tích hợp, phân quyền, di chuyển và đối soát dữ liệu, SIT/UAT, cutover, nghiệm thu và hypercare.

Sau bài học, người học có thể:

1. Chọn mô hình cùng tồn tại phù hợp với ranh giới pháp nhân, địa điểm, module và quy trình.
2. Chỉ định system of record, quyền ghi và trách nhiệm dữ liệu trong từng giai đoạn.
3. Thiết kế luồng tích hợp chuyển tiếp và giao dịch đi qua nhiều wave.
4. Quản lý dữ liệu chủ, giao dịch đang mở, ID tham chiếu, trạng thái và đối soát.
5. Lập điều kiện cutover, rollback, ngừng hệ cũ và chuyển giao vận hành theo wave.

## 2. Phân biệt rollout theo wave, cùng tồn tại và chạy song song

Các khái niệm có liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Rollout theo wave** | Chia phạm vi triển khai thành các đợt có ranh giới và tiêu chí sẵn sàng | Wave 1 cho pháp nhân A; Wave 2 cho pháp nhân B |
| **Coexistence – cùng tồn tại** | Hệ cũ và hệ mới cùng tham gia vận hành trong giai đoạn chuyển tiếp | ERP quản lý PO, WMS cũ quản lý nhận hàng |
| **Parallel run – chạy song song** | Hai hệ thống cùng xử lý hoặc tính kết quả trên một tập dữ liệu trong thời gian kiểm chứng | Chạy báo cáo tính lương ở hệ cũ và mới để so sánh trước cutover |
| **Dual entry – nhập liệu hai nơi** | Người dùng nhập cùng một giao dịch vào hai hệ thống | Nhập một hóa đơn vào ERP và nhập lại vào legacy AP |
| **Shadow run – chạy bóng** | Hệ mới nhận bản sao dữ liệu để tính/quan sát nhưng chưa là hệ thống có thẩm quyền ghi nhận nghiệp vụ | ERP mới tính tồn kho thử trong khi WMS cũ vẫn điều hành kho |
| **Cutover** | Thời điểm và chuỗi hành động chuyển quyền vận hành từ hệ cũ sang hệ mới cho phạm vi cụ thể | Khóa nhận hàng trên WMS cũ, nạp số dư/tồn, mở nhận hàng trên ERP |

**Chạy song song có thể hữu ích để đối chiếu**, nhưng nhập cùng một giao dịch vào hai hệ thống trong vận hành thật dễ gây trùng, sai lệch và không rõ nơi nào là bản chính. Nếu bắt buộc chạy song song, cần xác định rõ hệ thống có thẩm quyền, mục đích của bản sao, cách so sánh, thời hạn và cách xử lý chênh lệch.

Một wave không nhất thiết tương ứng với một module. Wave có thể được chia theo pháp nhân, quốc gia, nhà máy, kho, quy trình, đơn vị kinh doanh hoặc kết hợp các yếu tố này. Ranh giới phải đủ rõ để xác định **dữ liệu, giao dịch và người dùng nào chuyển trong đợt đó**.

## 3. Xác định ranh giới wave trước khi thiết kế coexistence

Trước khi quyết định tích hợp chuyển tiếp, lập ma trận phạm vi rollout:

| Chiều phân chia | Câu hỏi cần chốt | Ví dụ |
| --- | --- | --- |
| Pháp nhân/quốc gia | Pháp nhân nào dùng ERP ở từng wave? Có quy tắc thuế/kế toán riêng không? | VN01 ở Wave 1, VN02 ở Wave 2 |
| Địa điểm/kho/nhà máy | Địa điểm nào chuyển trước, địa điểm nào tiếp tục trên hệ cũ? | Kho trung tâm Wave 1, kho miền Nam Wave 2 |
| Quy trình | Quy trình nào đã chuyển đầu cuối, quy trình nào còn chia hệ thống? | Mua hàng và AP lên ERP, WMS vẫn ở legacy |
| Module/năng lực | Module nào được bật và module nào tiếp tục chạy ngoài ERP? | Purchasing/AP mới, Inventory cũ |
| Dữ liệu | Danh mục, số dư, giao dịch mở và lịch sử nào được chuyển? | Supplier master, PO mở, GR chưa invoice |
| Người dùng/quyền | Nhóm nào dùng giao diện mới, nhóm nào dùng hệ cũ? | Mua hàng trên ERP, nhân viên nhận hàng trên WMS |
| Hệ thống ngoài | API, ngân hàng, hóa đơn, POS hoặc WMS nào tham gia? | Middleware chuyển PO và GR |

### 3.1. Lập ma trận hệ thống theo quy trình và wave

Ví dụ doanh nghiệp phân phối triển khai ba wave:

| Phạm vi | Trước dự án | Wave 1 | Giai đoạn cùng tồn tại | Wave 2 | Sau Wave 2 |
| --- | --- | --- | --- | --- | --- |
| Purchasing/PO | Hệ mua hàng cũ | ERP | ERP là nguồn PO | ERP | ERP |
| Nhận hàng/kho | WMS cũ | WMS cũ | WMS nhận PO từ ERP, trả GR | Module kho ERP/WMS đích | ERP |
| AP/công nợ phải trả | Kế toán cũ | ERP | ERP nhận GR và đối chiếu hóa đơn | ERP | ERP |
| Dữ liệu nhà cung cấp | Nhiều nguồn | ERP master | Đồng bộ/mapping với WMS cũ | ERP master | ERP master |
| Báo cáo vận hành | Báo cáo legacy | Báo cáo ERP + bridge report | Báo cáo hợp nhất hai nguồn | Báo cáo ERP | Báo cáo ERP |

Đây là mô hình minh họa. Trong thực tế, nếu một pháp nhân hoặc kho có quy tắc vận hành khác, cần tách rõ phạm vi. **Không nên ghi chung “Wave 1: triển khai ERP”** mà thiếu danh sách đơn vị, quy trình, dữ liệu, giao dịch và hệ thống tiếp tục vận hành.

### 3.2. Phân biệt ranh giới rollout và ranh giới quy trình

Ranh giới rollout cho biết **đơn vị nào đã chuyển**, còn ranh giới quy trình cho biết **giao dịch đi từ đâu đến kết quả nào**. Hai ranh giới không luôn trùng nhau. Ví dụ một PO do ERP tạo có thể được nhận hàng tại WMS cũ; đó là quy trình xuyên ranh giới wave. Cần thiết kế luồng này như một quy trình được hỗ trợ chính thức, không coi là ngoại lệ tạm thời không có owner.

## 4. Nguyên tắc thiết kế cùng tồn tại an toàn

### 4.1. Một nguồn chuẩn cho từng dữ liệu/trạng thái

Với từng đối tượng, phải chỉ ra hệ thống có quyền tạo và cập nhật dữ liệu chuẩn. Có thể có nhiều hệ thống giữ bản sao để xử lý, nhưng **không được mơ hồ hệ nào có quyền quyết định cuối cùng**.

Ví dụ:

- ERP sở hữu PO, giá mua và điều kiện thanh toán.
- WMS cũ sở hữu trạng thái nhận hàng và lượng nhận được xác nhận trong giai đoạn Wave 1.
- ERP sở hữu hóa đơn AP và số dư công nợ.
- Master data owner quản trị supplier master trong ERP; WMS nhận bản sao mã nhà cung cấp cần thiết.

Quyền sở hữu có thể thay đổi tại cutover Wave 2. Việc thay đổi phải có thời điểm hiệu lực và biên bản xác nhận.

### 4.2. Không cho phép hai nơi cùng ghi một nghiệp vụ nếu chưa có cơ chế điều phối

Nếu ERP và hệ cũ cùng tạo PO, cùng xác nhận nhận hàng hoặc cùng ghi nhận AP mà không có quy tắc phân vùng, doanh nghiệp dễ phát sinh trùng và xung đột. Nếu cần nhiều nơi tạo dữ liệu, phải có **phân vùng sở hữu** (theo pháp nhân, địa điểm, loại giao dịch hoặc thời gian) và ID duy nhất xuyên hệ thống.

### 4.3. Giao dịch phải có định danh và truy vết xuyên hệ thống

Giữ business ID, line ID, event ID, correlation ID và ID ánh xạ giữa hệ thống. Không dựa vào tên hàng, số tiền hoặc thứ tự dòng để ghép giao dịch.

### 4.4. Đồng bộ phải có trạng thái và khả năng đối soát

Phân biệt “đã gửi”, “đã nhận”, “đã xử lý”, “bị từ chối”, “đang chờ” và “đã đối soát”. Retry phải chống tạo trùng. Các giao dịch lỗi cần owner, hàng đợi xử lý và lịch đóng.

### 4.5. Cùng tồn tại có thời hạn và tiêu chí kết thúc

Mỗi tích hợp chuyển tiếp cần owner, SLA, cơ chế hỗ trợ, ngày rà soát và điều kiện ngừng. Tránh để bridge hoặc dual maintenance trở thành kiến trúc lâu dài ngoài kế hoạch.

## 5. Chọn mô hình cùng tồn tại

Không có một mô hình phù hợp mọi dự án. Lựa chọn phụ thuộc vào độ độc lập của pháp nhân, tính liên kết của quy trình, khả năng tích hợp, chất lượng dữ liệu và rủi ro cutover.

| Mô hình | Cách vận hành | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- | --- |
| **Theo pháp nhân/địa điểm** | Đơn vị đã chuyển dùng ERP; đơn vị chưa chuyển dùng hệ cũ | Ranh giới tương đối rõ, dễ phân vùng quyền và dữ liệu | Giao dịch liên công ty hoặc dùng chung kho cần tích hợp/đối soát |
| **Theo module/quy trình** | Một số năng lực chuyển sang ERP, phần còn lại ở legacy | Có thể chuyển theo độ sẵn sàng và mức phụ thuộc | Một giao dịch có thể đi qua hai hệ; cần hợp đồng dữ liệu và trạng thái chặt |
| **Theo nhóm giao dịch** | Một số loại giao dịch mới vào ERP, loại khác tiếp tục legacy | Giảm phạm vi cutover từng lần | Dễ nhầm lẫn nếu tiêu chí định tuyến không rõ; người dùng phải biết giao dịch thuộc luồng nào |
| **Theo thời điểm** | Giao dịch phát sinh trước mốc dùng legacy, sau mốc dùng ERP | Hữu ích cho cutover có thời điểm chốt | Cần xử lý open items và giao dịch đến muộn |
| **Shadow/parallel có kiểm soát** | Hệ mới tính hoặc lưu bản sao để so sánh, hệ cũ vẫn có thẩm quyền | Có thể kiểm chứng trước khi chuyển quyền | Tốn nguồn lực, cần quy định chênh lệch và tránh ghi kép |
| **Hybrid** | Kết hợp pháp nhân, module, địa điểm và thời điểm | Phù hợp doanh nghiệp phức tạp | Quản trị khó hơn; cần ma trận ownership và routing chi tiết |

### 5.1. Tiêu chí chọn mô hình

- Mức độ độc lập của từng pháp nhân và khả năng phân tách dữ liệu.
- Số lượng giao dịch xuyên đơn vị, liên kho hoặc liên công ty.
- Mức sẵn sàng của dữ liệu, người dùng, hạ tầng và đối tác tích hợp.
- Tác động khi một bước bị chậm hoặc hệ thống tạm ngừng.
- Khả năng chạy và đối soát giao dịch mở qua thời điểm cutover.
- Khả năng hỗ trợ vận hành trong thời gian hai nền tảng cùng tồn tại.
- Chi phí duy trì bridge, bản quyền, hạ tầng, hỗ trợ và đào tạo.

Không chọn mô hình chỉ vì dễ lập lịch. Nếu ranh giới rollout chia cắt một quy trình trọng yếu mà không có phương án kết nối đáng tin cậy, cần điều chỉnh wave hoặc bổ sung điều kiện kiểm soát.

## 6. Lập bản đồ system of record và quyền ghi

Một **SoR matrix** cần định nghĩa theo đối tượng và trạng thái, không chỉ theo tên module:

| Đối tượng/trạng thái | Wave 1 – nguồn chuẩn | Hệ nhận bản sao | Quyền tạo/sửa | Khi chuyển Wave 2 |
| --- | --- | --- | --- | --- |
| Supplier master | ERP | WMS cũ | Data owner/ERP theo workflow | ERP tiếp tục là nguồn chuẩn |
| PO và PO line | ERP | WMS cũ | Purchasing trong ERP | ERP tiếp tục sở hữu |
| GR/nhận hàng đã xác nhận | WMS cũ | ERP nhận kết quả | Nhân viên kho trong WMS | ERP Inventory tiếp nhận ownership sau cutover |
| Tồn kho khả dụng | WMS cũ | ERP có bản sao/đối soát | WMS theo quyền kho | ERP Inventory là nguồn chuẩn sau khi cutover đạt |
| AP invoice | ERP | Báo cáo/GL | AP theo phân quyền ERP | ERP tiếp tục sở hữu |
| Payment status | Hệ ngân hàng/ERP tùy trạng thái | Hệ còn lại nhận kết quả | Ngân hàng thực thi; ERP ghi nhận đối soát | Quy tắc nguồn chuẩn được duy trì |

**Một đối tượng có thể có nguồn chuẩn khác nhau theo thuộc tính hoặc trạng thái.** Ví dụ ngân hàng là nguồn xác nhận giao dịch thanh toán thực tế, ERP là nguồn ghi nhận công nợ và phân bổ khoản thu. SoR matrix phải giải thích cách hai trạng thái liên kết với nhau.

### 6.1. Quy tắc chuyển quyền sở hữu

Khi Wave 2 chuyển GR và tồn kho từ WMS cũ sang ERP:

1. Chốt thời điểm khóa nhận hàng hoặc khóa thay đổi dữ liệu liên quan.
2. Hoàn tất giao dịch đang chạy, xác định giao dịch chưa xử lý và bản ghi cần phát lại.
3. Trích xuất số dư/tồn, lô/serial/vị trí và open transactions theo phạm vi.
4. Nạp dữ liệu vào ERP và đối soát theo từng kho/mã hàng/đơn vị tính.
5. Xác nhận ERP có thể tạo, cập nhật và truy vết giao dịch mới.
6. Chuyển quyền ghi theo biên bản; WMS cũ chỉ còn quyền tra cứu hoặc xử lý ngoại lệ đã được quy định.

Không được để hai hệ thống cùng là nguồn chuẩn cho tồn kho sau mốc chuyển mà không có phân vùng rõ.

## 7. Nối quy trình xuyên wave bằng hợp đồng dữ liệu

Khi một bước chạy ở ERP và bước sau chạy ở legacy, hai hệ thống phải thống nhất **business event, payload, trạng thái, xác nhận, lỗi và đối soát**.

### 7.1. Các thành phần của hợp đồng tích hợp

| Thành phần | Câu hỏi cần chốt |
| --- | --- |
| **Business key** | ID nghiệp vụ nào xác định PO, dòng PO, GR, hóa đơn hoặc payment? |
| **Event/message ID** | Mỗi lần thay đổi có ID duy nhất để chống xử lý lặp không? |
| **Source/target** | Hệ nào phát, hệ nào nhận; ai chịu trách nhiệm từng đầu? |
| **Payload/schema** | Trường bắt buộc, kiểu dữ liệu, độ dài, đơn vị, tiền tệ và bảng mã? |
| **Mapping** | Mã pháp nhân, kho, supplier, item, UOM và trạng thái chuyển đổi ra sao? |
| **Trigger/timing** | Gửi khi nào, real-time hay batch, độ trễ chấp nhận? |
| **Acknowledgement** | Phản hồi chỉ xác nhận nhận thông điệp hay xác nhận nghiệp vụ đã hoàn tất? |
| **Retry/idempotency** | Timeout, gửi lại, chống trùng và thứ tự sự kiện? |
| **Error handling** | Mã lỗi, hàng đợi lỗi, người xử lý, thời hạn và cách replay? |
| **Security** | Tài khoản dịch vụ, xác thực, quyền, mã hóa và log? |
| **Reconciliation** | Đối chiếu số lượng, giá trị, trạng thái và giao dịch chưa khớp thế nào? |

### 7.2. Ví dụ payload khái niệm

~~~json
{
  "event_id": "EVT-GR-000781",
  "event_type": "GoodsReceiptAccepted",
  "source_system": "LEGACY_WMS",
  "target_system": "ERP",
  "business_key": {
    "po_id": "PO-1008",
    "po_line_id": "10",
    "gr_id": "GR-001",
    "gr_line_id": "10"
  },
  "company_code": "VN01",
  "warehouse_id": "WH-01",
  "item_id": "SKU-A",
  "accepted_qty": 60,
  "uom": "EA",
  "event_time": "2026-11-12T09:30:00+07:00",
  "status": "ACCEPTED"
}
~~~

Đây là dữ liệu minh họa để giải thích cấu trúc, không phải schema API chuẩn của một sản phẩm. Hợp đồng thực cần thêm phiên bản schema, quy tắc null, mã lỗi, thông tin truy vết, quyền và kiểm soát dữ liệu nhạy cảm.

**HTTP 200 hoặc ACK kỹ thuật không tự động có nghĩa ERP đã ghi nhận GR.** Bên nhận cần phản hồi trạng thái xử lý nghiệp vụ, hoặc cung cấp API tra cứu để nguồn biết giao dịch đã được ghi nhận, bị từ chối hay còn chờ.

## 8. Nối giao dịch đầu cuối khi các bước ở nhiều wave

### 8.1. Luồng P2P trong giai đoạn Wave 1

Giả sử ERP mới quản lý Purchasing và AP, WMS cũ quản lý kho:

1. Người dùng tạo và duyệt PR/PO trong ERP.
2. ERP phát hành PO và gửi bản dữ liệu cần thiết sang WMS cũ.
3. WMS nhận hàng, tạo GR và gửi kết quả đã xác nhận về ERP.
4. ERP đối chiếu hóa đơn với PO/GR theo chính sách.
5. AP ghi nhận công nợ, thanh toán và báo cáo trên ERP.

~~~mermaid
flowchart LR
    A["ERP: PR/PO"] --> B["Bridge/API: gửi PO"]
    B --> C["Legacy WMS: nhận và kiểm tra hàng"]
    C --> D["Legacy WMS: GR accepted"]
    D --> E["Bridge/API: trả GR và ID tham chiếu"]
    E --> F["ERP: đối chiếu PO–GR–Invoice"]
    F --> G["ERP: AP/GL và báo cáo"]
~~~

Trong luồng này, **ERP là nguồn chuẩn PO/AP**, WMS cũ là nguồn chuẩn GR/tồn kho cho tới khi chuyển Wave 2. ERP không tự giả định hàng đã nhận chỉ vì PO đã gửi. AP không được ghi nhận theo lượng chưa được xác nhận nếu chính sách đối chiếu yêu cầu GR hợp lệ.

### 8.2. Luồng sau Wave 2

Khi module kho ERP sẵn sàng:

- Các kho đã cutover tạo GR trực tiếp trong ERP.
- Các kho chưa cutover (nếu còn) tiếp tục tạo GR trong WMS cũ theo phân vùng.
- Bridge chỉ định tuyến theo warehouse/site và trạng thái wave đã được phê duyệt.
- ERP nhận GR trực tiếp cho kho đã chuyển; với kho chưa chuyển, ERP nhận sự kiện từ WMS cũ.
- Báo cáo hợp nhất phân biệt nguồn và thời điểm, tránh cộng hai bản sao của cùng một GR.

Không nên đổi routing chỉ bằng cách thay URL API. Phải đồng bộ **danh mục kho, quyền người dùng, trạng thái open PO, tồn đầu kỳ, GR chưa đối soát, test case và báo cáo** trước khi chuyển nguồn.

## 9. Quản lý dữ liệu chủ và mã ánh xạ giữa hai hệ thống

Trong giai đoạn coexistence, cùng một nhà cung cấp hoặc mặt hàng có thể mang mã khác nhau ở ERP và legacy. Cần một **cross-reference/mapping table** có owner và lịch sử.

| Trường | Ví dụ | Quy tắc |
| --- | --- | --- |
| Company code | VN01 | Mapping pháp nhân theo phạm vi |
| ERP supplier ID | SUP-00045 | ID chuẩn do ERP quản trị |
| Legacy supplier ID | V-0098 | ID tham chiếu trong WMS cũ |
| ERP item ID | SKU-A | Mã hàng chuẩn đã duyệt |
| Legacy item ID | ITM-0012 | Mã hàng cũ |
| Warehouse mapping | WH-ERP-01 ↔ W01 | Mapping kho và địa điểm có hiệu lực |
| UOM conversion | Thùng ↔ chiếc | Hệ số và thời điểm hiệu lực được duyệt |
| Mapping status | Active/Retired/Pending | Không sử dụng mapping chưa duyệt |

### 9.1. Quy tắc mapping

- Mapping có **khóa duy nhất, owner, ngày hiệu lực, trạng thái và lịch sử thay đổi**.
- Không tự ghép theo mô tả tên nếu có nhiều mã gần giống.
- Mã không tìm thấy phải tạo lỗi có owner; không tự gán mã mặc định.
- Quy đổi đơn vị tính phải có hệ số, chiều quy đổi, độ chính xác và quy tắc làm tròn.
- Khi mã cũ ngừng dùng, vẫn giữ khả năng tra cứu giao dịch lịch sử.
- Không sửa mapping hồi tố nếu có thể làm thay đổi cách hiểu giao dịch đã ghi nhận; mọi điều chỉnh cần kiểm soát và đánh giá tác động.

### 9.2. Dữ liệu chủ thay đổi trong lúc cùng tồn tại

Nếu ERP là nguồn chuẩn supplier master, thay đổi địa chỉ hoặc trạng thái nhà cung cấp phải được phê duyệt ở ERP rồi đồng bộ sang WMS. Nếu WMS cũ còn cần trường riêng, phải xác định trường nào do WMS quản trị và cách phản hồi. Tránh tình trạng hai nơi cùng cho phép sửa cùng thuộc tính mà không có cơ chế phân giải xung đột.

## 10. Định tuyến giao dịch và quản lý trạng thái

Trong thời gian coexistence, cần quy tắc xác định **giao dịch mới được tạo ở đâu** và **giao dịch cũ tiếp tục hoàn tất ở đâu**.

### 10.1. Ma trận định tuyến ví dụ

| Điều kiện | Hệ tạo giao dịch | Hệ xử lý tiếp | Quy tắc |
| --- | --- | --- | --- |
| PO mới thuộc pháp nhân VN01 trong Wave 1 | ERP | WMS cũ nhận bản sao | ERP giữ PO ID; WMS trả GR theo tham chiếu |
| GR mới của kho chưa cutover | WMS cũ | ERP nhận kết quả | WMS là nguồn GR tới mốc chuyển kho |
| GR mới của kho đã cutover Wave 2 | ERP | ERP Inventory/AP | Không gửi cùng GR sang WMS cũ để ghi nghiệp vụ |
| PO cũ còn mở tại thời điểm cutover | Theo quyết định migration | Hệ đích sau cutover | Chuyển trạng thái và tham chiếu; không tạo PO mới trùng |
| Hóa đơn AP đã ghi ở ERP trước Wave 2 | ERP | ERP | Không migrate lại như hóa đơn mới |
| GR cũ còn chờ đối soát | Theo phương án chuyển tiếp đã ký | ERP/AP hoặc hàng đợi xử lý | Giữ ID gốc, trạng thái và bằng chứng |

### 10.2. Trạng thái cần phân biệt

Một giao dịch có thể có trạng thái ở nhiều lớp:

- **Business status:** Draft, Approved, Partially Received, Received, Invoiced, Paid.
- **Integration status:** Pending, Sent, Acknowledged, Processed, Rejected, Retry Pending.
- **Reconciliation status:** Matched, Mismatch, Pending, Approved Exception.

Không gộp ba lớp thành một trạng thái “Done”. Ví dụ PO có thể đã Approved ở ERP, integration status đã Sent nhưng WMS chưa Processed. Khi đó không được báo cáo như một đơn đã sẵn sàng nhận hàng.

### 10.3. Xử lý giao dịch phát lại

Nếu WMS gửi lại cùng GR sau timeout:

1. ERP kiểm tra event ID hoặc khóa nghiệp vụ đã xử lý.
2. Nếu đã xử lý, trả kết quả cũ/ID đã ghi nhận thay vì tạo GR thứ hai.
3. Nếu chưa xử lý, xác minh PO line, lượng còn nhận, trạng thái và quyền.
4. Ghi kết quả cùng correlation ID để cả hai đầu đối soát.
5. Nếu cùng ID nhưng payload khác, đưa vào hàng đợi lỗi cần xử lý; không ghi đè im lặng.

## 11. Đối soát dữ liệu trong giai đoạn cùng tồn tại

Đối soát không phải chỉ chạy cuối tháng. Trong coexistence, cần đối chiếu thường xuyên để phát hiện sai lệch trước khi chúng ảnh hưởng thanh toán, báo cáo hoặc chuyển wave.

### 11.1. Ba lớp đối soát

| Lớp | Ví dụ | Câu hỏi |
| --- | --- | --- |
| **Số lượng giao dịch** | PO gửi từ ERP so với PO nhận ở WMS; GR gửi so với GR ghi nhận ở ERP | Có thiếu, trùng hoặc còn chờ không? |
| **Giá trị và số dư** | Giá trị nhận, AP, tồn kho, bút toán | Số lượng/giá trị có khớp theo cùng quy tắc và kỳ không? |
| **Trạng thái và tham chiếu** | Approved, Accepted, Rejected, Posted, Paid | Hai hệ có hiểu cùng một giao dịch và trạng thái cuối không? |

### 11.2. Báo cáo đối soát tối thiểu

| Report ID | Nội dung | Tần suất tham khảo | Owner |
| --- | --- | --- | --- |
| **COEX-01** | PO phát từ ERP nhưng WMS chưa nhận/xử lý | Theo lô hoặc hằng ngày | Purchasing + IT tích hợp |
| **COEX-02** | GR ở WMS nhưng chưa ghi nhận/khớp ở ERP | Nhiều lần/ngày hoặc theo mức rủi ro | Kho + IT |
| **COEX-03** | Chênh lệch số lượng/giá trị PO–GR–AP | Hằng ngày trong giai đoạn đầu, sau đó theo chu kỳ đã duyệt | Kho + AP |
| **COEX-04** | Giao dịch lỗi, retry, trùng hoặc quá SLA | Gần thời gian thực hoặc theo lịch vận hành | IT/application owner |
| **COEX-05** | Mapping master data thiếu/sai/không còn hiệu lực | Khi thay đổi và theo lịch kiểm soát | Data owner |
| **COEX-06** | Open transactions và số dư cần chuyển sang wave tiếp | Trước từng cutover | PM, Finance, process owner |

Tần suất thực tế phải dựa trên khối lượng, mức rủi ro và thời hạn nghiệp vụ. Các giao dịch có thể ảnh hưởng tồn kho hoặc thanh toán thường cần theo dõi thường xuyên hơn một báo cáo phân tích ít quan trọng.

### 11.3. Quy trình xử lý sai lệch

1. Phát hiện và tạo **reconciliation exception ID**.
2. Phân loại thiếu, trùng, sai dữ liệu, sai trạng thái, sai thời điểm hoặc khác biệt được phép.
3. Xác định hệ thống nguồn chuẩn và người chịu trách nhiệm sửa.
4. Kiểm tra tác động đến tồn kho, công nợ, bút toán, hóa đơn và các giao dịch tiếp theo.
5. Sửa tại đúng hệ thống sở hữu; phát lại hoặc điều chỉnh theo quy trình được duyệt.
6. Chạy lại đối soát và giữ bằng chứng trước khi đóng ngoại lệ.

**Không chỉnh trực tiếp hai hệ thống cho đến khi số khớp** mà không ghi nguyên nhân, người duyệt và lịch sử. Chênh lệch được chấp thuận phải có căn cứ, giới hạn và người có thẩm quyền xác nhận.

## 12. Quản lý giao dịch đang mở khi chuyển wave

Giao dịch chưa hoàn tất tại thời điểm cutover (*open transactions/open items*) thường là phần khó nhất của rollout. Chỉ migrate master data và số dư tổng hợp có thể làm mất khả năng tiếp tục một quy trình đã bắt đầu ở hệ cũ.

### 12.1. Phân loại giao dịch mở

| Nhóm | Ví dụ | Quyết định cần chốt |
| --- | --- | --- |
| Đã tạo, chưa phê duyệt | PR/PO draft hoặc pending approval | Tiếp tục ở hệ cũ, hủy hoặc chuyển trạng thái sang ERP |
| Đã duyệt, chưa thực hiện | PO đã phát hành, chưa nhận hàng | Chuyển PO và lượng còn nhận, giữ ID tham chiếu |
| Thực hiện một phần | PO nhận một phần, SO giao một phần | Chuyển phần đã hoàn thành và phần còn lại; tránh nhận/giao trùng |
| Đã thực hiện, chưa ghi nhận tài chính | GR đã có nhưng invoice chưa ghi AP | Chuyển GR/open item và liên kết hóa đơn sau cutover |
| Đã ghi nhận, chưa thanh toán | AP invoice đã ghi, còn số dư | Chuyển số dư và chi tiết cần thanh toán/đối soát |
| Đang có lỗi tích hợp | Message gửi nhưng chưa biết đích đã xử lý chưa | Tra cứu trạng thái, xác minh rồi mới replay |
| Đang tranh chấp/điều chỉnh | Hóa đơn bị giữ, trả hàng, khiếu nại | Có owner và quyết định tiếp tục xử lý ở hệ nào |

### 12.2. Ba cách xử lý open transactions

- **Complete in legacy:** Hoàn tất giao dịch đang mở trên hệ cũ trước khi khóa. Phù hợp khi thời gian còn lại ngắn, số lượng ít và quy trình không cần kéo dài.
- **Migrate open items:** Chuyển trạng thái, số dư, tham chiếu và phần còn lại sang ERP. Cần mapping và đối soát chi tiết.
- **Hybrid by transaction cohort:** Chốt theo nhóm giao dịch hoặc ngày phát sinh; giao dịch cũ tiếp tục ở legacy, giao dịch mới vào ERP theo quy tắc. Phải có tiêu chí phân biệt rõ và thời hạn ngừng luồng cũ.

Không nên để cùng một PO vừa tiếp tục nhận ở WMS cũ vừa được tạo lại thành PO mới ở ERP mà không giữ ID/quan hệ. Nếu cần chuyển giữa hai hệ, phải có **mốc chuyển quyền xử lý và số lượng còn lại được xác nhận**.

### 12.3. Đối soát trước và sau chuyển

Trước cutover: chốt số lượng/giá trị, ID, trạng thái, bản ghi lỗi và thời điểm trích xuất. Sau nạp: so sánh số bản ghi, tổng lượng, tổng giá trị, open quantity, open balance và quan hệ tham chiếu. Giao dịch phát sinh trong khoảng khóa dữ liệu phải được xử lý theo runbook, không bỏ qua vì đã trích xuất xong.

## 13. Lập kế hoạch cutover theo từng wave

Cutover không chỉ là chuyển dữ liệu. Đó là **chuyển quyền ghi nhận và vận hành** cho một phạm vi đã xác định.

### 13.1. Các chặng cutover tham khảo

| Chặng | Công việc chính | Điều kiện hoàn tất |
| --- | --- | --- |
| **T-30 đến T-14 ngày** | Xác nhận phạm vi, danh mục open items, mapping, quyền, interface, kế hoạch hỗ trợ | Baseline và runbook được phê duyệt |
| **T-14 đến T-7 ngày** | Diễn tập trích xuất/nạp/đối soát, thử xử lý lỗi, kiểm tra quyền và báo cáo | Kết quả diễn tập đạt tiêu chí; issue trọng yếu có phương án |
| **T-7 đến T-1 ngày** | Chốt lịch khóa, truyền thông, tài khoản, dữ liệu delta, trực hỗ trợ | Các phụ thuộc sẵn sàng; go/no-go sơ bộ |
| **T0 – cutover** | Khóa ghi ở legacy theo phạm vi, trích xuất cuối, nạp delta/open items, đối soát, bật routing mới | Số liệu và trạng thái đạt tiêu chí; cấp có thẩm quyền cho phép mở |
| **T+1 đến hypercare** | Theo dõi giao dịch đầu tiên, đối soát, xử lý lỗi và hỗ trợ người dùng | Luồng ổn định theo tiêu chí exit hypercare |

Mốc T-30/T-14/T0 là ví dụ lập kế hoạch, không phải khoảng thời gian bắt buộc cho mọi dự án. Cần tính theo khối lượng dữ liệu, thời gian dừng, chu kỳ kinh doanh và phụ thuộc bên thứ ba.

### 13.2. Điều kiện go/no-go cho một wave

Một wave chỉ nên được đề xuất go-live khi:

- Phạm vi pháp nhân, địa điểm, quy trình và người dùng đã chốt.
- Dữ liệu chủ, open transactions và số dư đã được nạp/đối soát theo tiêu chí.
- Quyền truy cập, phân tách nhiệm vụ và tài khoản dịch vụ đã được kiểm thử.
- Interface chuyển tiếp hoặc interface đích đã chạy đúng, có retry, giám sát và owner.
- Các luồng SIT/UAT bắt buộc đã đạt; lỗi chặn nghiệp vụ được xử lý hoặc ngoại lệ được phê duyệt đúng thẩm quyền.
- Báo cáo vận hành/đối soát có thể dùng để giám sát sau mở.
- Runbook, rollback/contingency, hỗ trợ và truyền thông người dùng đã sẵn sàng.
- Process owner, data/finance/control owner và cấp phê duyệt go/no-go đã xác nhận phần trách nhiệm của mình.

### 13.3. Cổng readiness giữa các wave

Không nên bắt đầu wave tiếp theo chỉ vì wave trước đã go-live. Cần kiểm tra:

1. Wave trước đã ổn định ở mức nào? Số lượng issue nghiêm trọng và backlog?
2. Tích hợp và dữ liệu dùng chung có đang tạo lỗi cho wave mới?
3. Đội hỗ trợ có đủ năng lực vận hành đồng thời legacy, ERP và bridge?
4. Các bài học và thay đổi kiến trúc đã được cập nhật vào thiết kế wave sau?
5. Các phụ thuộc dùng chung như master data, hạ tầng, quyền và dịch vụ ngoài có sẵn sàng?

## 14. Rollback, contingency và giới hạn đảo ngược

Không phải mọi cutover đều có thể rollback đơn giản. Khi ERP đã tạo giao dịch thật, ghi sổ hoặc phát hành chứng từ bên ngoài, quay lại legacy có thể tạo hai nguồn dữ liệu và sai lệch lớn hơn.

### 14.1. Phân biệt rollback kỹ thuật và khôi phục nghiệp vụ

- **Rollback kỹ thuật:** Quay lại phiên bản ứng dụng/cấu hình trước khi triển khai khi điều kiện cho phép.
- **Contingency vận hành:** Tạm dùng quy trình thay thế được phê duyệt, có giới hạn thời gian, owner và kiểm soát.
- **Business recovery:** Khôi phục dữ liệu/giao dịch, xử lý bút toán điều chỉnh, đối soát và xác định hệ nào có thẩm quyền tiếp tục.

### 14.2. Câu hỏi cần trả lời trước T0

- Sự kiện nào kích hoạt dừng cutover hoặc đề xuất rollback?
- Ai có quyền quyết định và ai điều phối thực hiện?
- Các giao dịch đã phát sinh trên ERP sau mở được giữ, đảo, chuyển hay xử lý thủ công thế nào?
- Làm sao tránh một giao dịch được xử lý ở cả ERP và legacy?
- Tồn kho, AP/AR, hóa đơn, thanh toán và các trạng thái tích hợp sẽ được đối soát ra sao?
- Dữ liệu nào cần backup/snapshot và cách khôi phục đã được diễn tập chưa?

**Không mở ghi song song trên hai hệ thống để chữa cháy** nếu chưa có phương án kiểm soát ID, phân vùng và đối soát được phê duyệt. Nếu phải dùng quy trình thủ công, cần số tham chiếu duy nhất, log, quyền phê duyệt và bước nhập/đối soát bù sau khi hệ thống phục hồi.

## 15. Quản trị tích hợp, hiệu năng và hỗ trợ trong thời gian coexistence

Giai đoạn hai hệ thống thường làm tăng tải vận hành vì có thêm bridge, log, job đồng bộ, hàng đợi lỗi và báo cáo hợp nhất.

### 15.1. Năng lực và độ trễ

- Đo số PO/GR/invoice/event mỗi giờ, đỉnh theo phút, số dòng và tỷ lệ retry.
- Xác định độ trễ tối đa giữa gửi PO và WMS nhận; giữa GR và ERP cập nhật; giữa payment và đối soát.
- Theo dõi backlog, thời gian xử lý hết hàng đợi sau sự cố và thời hạn nghiệp vụ.
- Không dùng phản hồi HTTP hoặc thời gian API đơn lẻ để kết luận quy trình đã hoàn tất.
- Kiểm tra job đồng bộ có chạy trùng với batch tồn kho, chốt sổ hoặc thời điểm cao điểm không.

### 15.2. Giám sát và cảnh báo

| Chỉ số | Ý nghĩa | Hành động khi vượt ngưỡng |
| --- | --- | --- |
| Messages pending | Số thông điệp đang chờ xử lý | Xác định đầu nhận, tải và thời gian tồn |
| Failed/rejected rate | Tỷ lệ thông điệp thất bại/từ chối | Phân loại lỗi dữ liệu, quyền, schema hoặc hệ thống |
| Duplicate detected | Số lần phát hiện gửi/ghi trùng | Kiểm tra idempotency và trạng thái giao dịch |
| Processing latency | Thời gian từ trigger đến xử lý xong | Kiểm tra hàng đợi, batch và SLA nghiệp vụ |
| Reconciliation mismatch | Số giao dịch/số lượng/giá trị không khớp | Mở exception và gán owner |
| Open legacy transactions | Giao dịch còn phải xử lý trên hệ cũ | Lập kế hoạch hoàn tất/chuyển trước ngày sunset |

### 15.3. Mô hình hỗ trợ

Trong hypercare, một giao dịch có thể liên quan ba đội: nghiệp vụ, IT ERP và đội legacy. Cần **một case ID chung**, một đầu mối điều phối và các owner xử lý theo từng hệ thống. Chỉ đóng case khi đầu ra nghiệp vụ và đối soát đã đạt, không đóng chỉ vì đội kỹ thuật đã triển khai bản sửa.

## 16. Phân quyền và kiểm soát trong môi trường hai hệ thống

Cùng tồn tại dễ tạo ra quyền chồng lấn: người dùng có quyền sửa PO ở ERP và quyền sửa bản sao ở WMS; một tài khoản dịch vụ có thể tạo GR mà không kiểm tra trạng thái PO.

Cần lập ma trận:

- Ai được **tạo/sửa/duyệt** ở hệ thống nguồn?
- Hệ đích có cho sửa bản sao không, hay chỉ nhận đồng bộ?
- Nếu bản sao có trường cần cập nhật cục bộ, ai là owner và trường nào được phép?
- Tài khoản dịch vụ chỉ có quyền tối thiểu nào?
- Log ở cả hai đầu có thể ghép bằng ID nào?
- Khi quyền bị thu hồi hoặc người dùng chuyển wave, đồng bộ thay đổi quyền thế nào?

### 16.1. Kiểm soát tối thiểu

1. Phân tách người tạo và người phê duyệt theo chính sách.
2. Khóa hoặc hạn chế sửa bản sao ở hệ không sở hữu dữ liệu.
3. Dùng tài khoản dịch vụ riêng cho bridge, không dùng tài khoản người dùng chung.
4. Ghi log thay đổi mapping, routing, quyền và trạng thái giao dịch.
5. Rà soát quyền trước và sau mỗi cutover; thu hồi quyền legacy khi không còn cần.
6. Kiểm thử cả trường hợp được phép và bị từ chối, kể cả API/service account.

## 17. Đo lường hiệu quả và mức ổn định của coexistence

Ngoài KPI của từng wave, cần có KPI phản ánh chất lượng kết nối hai hệ:

| Nhóm | Chỉ số tham khảo | Cách diễn giải |
| --- | --- | --- |
| Giao dịch xuyên hệ | Tỷ lệ giao dịch hoàn tất đầu cuối / tổng giao dịch đủ điều kiện | Không chỉ tính số thông điệp gửi thành công |
| Đồng bộ | Tỷ lệ xử lý đúng hạn, P95 độ trễ, backlog theo tuổi | Đánh giá đáp ứng SLA giữa các hệ |
| Chất lượng dữ liệu | Tỷ lệ bản ghi khớp, lỗi mapping, bản ghi thiếu/trùng | Đánh giá độ tin cậy của dữ liệu |
| Đối soát | Số và tuổi exception, tỷ lệ đóng đúng hạn | Cho biết tồn đọng và rủi ro |
| Vận hành | Số giao dịch phải nhập lại, số thao tác thủ công, thời gian hỗ trợ | Đo chi phí coexistence |
| Cutover | Tỷ lệ open items chuyển đúng, thời gian dừng, số sai lệch sau mở | Đánh giá chất lượng chuyển wave |
| Ngừng legacy | Số giao dịch mới còn phát sinh ở legacy sau mốc ngừng | Kiểm soát việc sunset |

### 17.1. Ví dụ tính đối soát

Trong một ngày, ERP gửi **500 PO** sang WMS cũ. Báo cáo bridge cho biết:

| Trạng thái | Số PO |
| --- | ---: |
| WMS nhận và xử lý | 492 |
| WMS từ chối do mã hàng không hợp lệ | 5 |
| Chưa có phản hồi cuối | 3 |
| **Tổng** | **500** |

Tỷ lệ đã xử lý thành công theo trạng thái cuối tại thời điểm báo cáo:

\[
\frac{492}{500}\times100\%=\mathbf{98{,}4\%}
\]

Tỷ lệ chưa hoàn tất là \((5+3)/500=\mathbf{1{,}6\%}\). Không được ghi 100% thành công chỉ vì cả 500 thông điệp đã được gửi. Năm giao dịch bị từ chối cần owner dữ liệu xử lý mã hàng; ba giao dịch chưa có phản hồi cần tra cứu trạng thái trước khi retry để tránh tạo trùng. Khi tất cả được giải quyết, chạy lại đối soát theo cùng tập 500 PO và giữ bằng chứng đóng lỗi.

## 18. RACI và quyền quyết định khi các wave giao nhau

RACI cần thể hiện ai chịu trách nhiệm về nghiệp vụ đầu cuối, dữ liệu, hệ cũ, ERP, bridge và quyết định chuyển wave.

| Hoạt động | Process owner E2E | Data owner | IT/Integration | Owner hệ cũ | PM/PMO | Sponsor/Steering |
| --- | --- | --- | --- | --- | --- | --- |
| Chốt quy trình và điểm bàn giao xuyên wave | **A** | C | C | C | R | I |
| Chốt SoR và mapping dữ liệu | C | **A** | R | C | I | I |
| Xây/chỉnh bridge theo SOW | C | C | **A/R** | R (phía legacy) | I | I |
| Đối soát PO–GR–AP | **A** (quy trình) | R | R | R | C | I |
| Chốt open items và kế hoạch migration | C | **A** (dữ liệu thuộc quyền) | R | R | **R** (điều phối) | I |
| Đề xuất go/no-go wave | C | C | C | C | **R** | **A** |
| Phê duyệt sunset hệ cũ | C | C | R | R | R | **A** |

Đây là RACI tham khảo; **A theo từng quyết định phải phù hợp quyền hạn thực tế**. Process owner có thể chịu trách nhiệm kết quả toàn luồng nhưng không tự phê duyệt số dư tài chính, chính sách bảo mật hoặc việc ngừng hệ thống nếu các quyền đó thuộc cấp khác.

### 18.1. Decision log cho giai đoạn cùng tồn tại

Mỗi quyết định quan trọng nên ghi:

- Decision ID và ngày.
- Phạm vi wave, pháp nhân, địa điểm và quy trình liên quan.
- Vấn đề, dữ liệu và phương án đã xem xét.
- Hệ thống nguồn chuẩn trước/sau quyết định.
- Tác động đến giao dịch mở, quyền, báo cáo, tích hợp và cutover.
- Người đề xuất, người phê duyệt, owner thực hiện và ngày hiệu lực.
- Điều kiện rà soát lại hoặc sunset.

## 19. Tình huống minh họa: P2P chuyển từ WMS cũ sang ERP Inventory

### 19.1. Bối cảnh và dữ kiện

Một doanh nghiệp phân phối triển khai theo hai wave:

- **Wave 1:** ERP Purchasing và AP đi vào vận hành cho pháp nhân VN01. WMS cũ tiếp tục quản lý nhận hàng và tồn kho.
- **Wave 2:** Sau giai đoạn cùng tồn tại, module ERP Inventory được đưa vào cho kho WH-01. WMS cũ ngừng ghi nhận giao dịch mới tại kho này sau khi cutover.
- ERP là nguồn chuẩn của PO và AP trong cả hai wave.
- WMS cũ là nguồn chuẩn của GR và tồn kho tại WH-01 trước cutover Wave 2; ERP Inventory trở thành nguồn chuẩn sau mốc chuyển được phê duyệt.
- PO-1008 có 100 chiếc SKU-A. Trước Wave 2, WMS đã ghi nhận GR-001 là 60 chiếc. Còn 40 chiếc chưa nhận.
- Hóa đơn cho 60 chiếc đã được ghi nhận AP trên ERP; chưa có hóa đơn cho 40 chiếc còn lại.

Đây là tình huống giả định để học. Không cộng dồn với ví dụ P2P ở bài khác; mọi số liệu dưới đây chỉ thuộc PO-1008 của tình huống này.

### 19.2. Số liệu tại điểm chuẩn bị cutover

| Chỉ tiêu | Giá trị |
| --- | ---: |
| Số lượng PO ban đầu | 100 chiếc |
| GR hợp lệ trên WMS cũ | 60 chiếc |
| Lượng PO còn nhận | 40 chiếc |
| Hóa đơn đã ghi nhận AP | 60 chiếc |
| Hóa đơn chưa ghi nhận | Phần còn lại, chưa phát sinh trong tình huống |
| Tồn kho đã tăng từ GR-001 theo mô hình thử | 60 chiếc |

Trước khi chuyển kho, nhóm dự án cần xác nhận:

1. GR-001 đã được ERP ghi nhận một lần và đã được đối chiếu với PO-1008/10.
2. Số lượng 40 chiếc còn nhận được tính từ PO trừ lượng GR hợp lệ, không lấy từ số lượng hóa đơn.
3. Không có GR thứ hai đang ở trạng thái gửi nhưng chưa rõ ERP đã xử lý hay chưa.
4. WMS không còn giao dịch nhận hàng đang xử lý dở tại thời điểm khóa.
5. ERP Inventory đã có mapping kho, mã hàng, UOM và quyền cho WH-01.

### 19.3. Kế hoạch chuyển open transaction

| Bước | Hành động | Bằng chứng cần lưu |
| --- | --- | --- |
| 1 | Khóa tạo GR mới trên WMS cho WH-01 theo thời điểm đã duyệt | Log khóa, danh sách giao dịch đang xử lý |
| 2 | Trích xuất tồn kho, GR và PO còn mở theo ID/dòng | File snapshot có timestamp và checksum/quy tắc kiểm soát |
| 3 | Đối soát GR-001 và số dư tồn với ERP/Finance | Biên bản đối soát, exception list |
| 4 | Nạp số lượng tồn đầu kỳ và open PO 40 chiếc vào ERP Inventory | Log nạp, ID mapping, số liệu trước/sau |
| 5 | Chạy test nhận hàng mẫu trên ERP với phần còn lại của PO | GR mới có ID, lượng 40, tồn kho và AP/PO được cập nhật đúng |
| 6 | Chuyển routing cho WH-01 sang ERP; WMS cũ chuyển read-only theo kế hoạch | Routing config, quyền, biên bản phê duyệt |
| 7 | Theo dõi đối soát sau cutover và đóng lỗi | COEX reports, exception closure, sign-off |

### 19.4. Rủi ro và cách kiểm soát

- Nếu GR-001 bị nạp lại như giao dịch mới, tồn kho tăng thêm 60 chiếc. Cần giữ ID GR gốc và phân biệt **số dư tồn đầu kỳ** với giao dịch lịch sử.
- Nếu WMS vẫn gửi GR sau khi ERP Inventory đã nhận quyền sở hữu, có thể phát sinh ghi nhận trùng. Routing phải khóa theo kho và thời điểm hiệu lực.
- Nếu PO-1008 được tạo lại thay vì chuyển 40 chiếc còn nhận, ERP có thể hiển thị hai PO và gây nhận hàng vượt.
- Nếu AP đã ghi nhận hóa đơn 60 chiếc, không migrate lại hóa đơn như chứng từ mới. Chỉ chuyển số dư/open items cần thiết theo kế hoạch.
- Nếu một GR đã gửi nhưng chưa có ACK cuối, phải tra cứu trạng thái ERP trước khi phát lại hoặc đưa vào open exception.

### 19.5. Tiêu chí hoàn tất wave

Wave 2 tại WH-01 chỉ được xác nhận hoàn tất khi:

- Tồn đầu kỳ và lượng PO còn nhận khớp theo biên bản đã ký.
- GR lịch sử không bị ghi trùng; GR mới được tạo ở đúng hệ thống.
- PO-1008 tiếp tục xử lý được 40 chiếc còn lại mà không tạo PO mới.
- AP invoice đã ghi nhận vẫn truy vết được và không bị ghi nhận lần hai.
- Báo cáo tồn, PO còn nhận, GR chưa invoice và AP đối soát đúng.
- Người dùng WH-01 có đúng quyền; WMS cũ không còn quyền ghi nghiệp vụ mới theo phạm vi đã chuyển.
- Owner nghiệp vụ, dữ liệu, tài chính, IT và cấp phê duyệt đã ký phần trách nhiệm của mình.

## 20. Bài tập độc lập: giao dịch xuyên wave và quyết định routing

**Bối cảnh:** Một doanh nghiệp bán lẻ triển khai ERP theo hai wave. Wave 1 đưa Sales và AR lên ERP tại cửa hàng A; POS cũ vẫn ghi nhận bán hàng và gửi giao dịch sang ERP. Wave 2 đưa cửa hàng B và POS mới lên ERP. Trong tuần chuyển wave, cửa hàng B vẫn có một số đơn đặt trước ở POS cũ nhưng hàng được xuất từ kho đã chuyển sang ERP.

Yêu cầu nghiệp vụ:

- Mỗi đơn có order_id duy nhất và dòng hàng có order_line_id.
- ERP quản lý công nợ AR; POS cũ là nguồn giao dịch bán tại cửa hàng B cho tới mốc cutover đã công bố.
- Kho đã chuyển Wave 2 chỉ ghi nhận xuất hàng trên ERP Inventory.
- Đơn đặt trước đã tạo trên POS cũ phải tiếp tục hoàn tất mà không tạo đơn mới trùng ở ERP.
- Nếu POS gửi lại cùng event sau timeout, ERP không được ghi nhận doanh thu hai lần.

**Nhiệm vụ học viên:**

1. Lập ma trận SoR cho order, shipment, invoice/AR và payment status trước/sau Wave 2.
2. Đề xuất quy tắc routing cho đơn mới và đơn đặt trước đã mở tại POS cũ.
3. Nêu tối thiểu bốn trường/ID cần giữ khi đồng bộ POS–ERP–Inventory.
4. Viết ba ca test: đơn mới sau cutover, đơn cũ tiếp tục hoàn tất, retry sau timeout.
5. Xác định báo cáo đối soát và owner khi POS ghi nhận bán nhưng ERP không nhận được kết quả xuất kho.
6. Nêu điều kiện để ngừng ghi giao dịch trên POS cũ tại cửa hàng B.

### 20.1. Gợi ý tự đối chiếu

| Đối tượng | Trước cutover Wave 2 | Sau cutover Wave 2 |
| --- | --- | --- |
| Đơn bán tại B | POS cũ tạo và sở hữu đơn | ERP/POS mới theo kiến trúc đã chọn; đơn cũ vẫn giữ ID gốc |
| Xuất kho | Kho/WMS cũ xử lý | ERP Inventory xử lý |
| Invoice/AR | ERP nhận giao dịch và sở hữu công nợ | ERP tiếp tục sở hữu công nợ |
| Payment thực tế | Ngân hàng là nguồn xác nhận; ERP ghi nhận/đối soát | Duy trì nguyên tắc |

**Routing tham khảo:**

- Đơn mới có thời điểm tạo sau cutover và thuộc cửa hàng B → luồng mới theo ERP/POS mới.
- Đơn đặt trước tạo trước cutover → giữ order_id cũ, chuyển open order hoặc tham chiếu sang ERP; chỉ một hệ thống được phép tiếp tục điều phối phần còn lại theo quyết định cutover.
- Nếu đơn cũ cần xuất từ ERP Inventory, tạo mapping từ legacy_order_id sang erp_order_id hoặc giữ nguyên business ID theo kiến trúc đã duyệt; không tạo bản ghi độc lập không có quan hệ.
- Retry cùng event ID → tra cứu trạng thái đã xử lý, không ghi doanh thu hoặc shipment lần hai.

**Các trường tham chiếu tối thiểu:** order_id, order_line_id, event_id, source_system, warehouse_id, shipment_id và correlation_id. Tùy hợp đồng dữ liệu, cần thêm pháp nhân, cửa hàng, SKU, UOM, số lượng, thời điểm và trạng thái.

**Báo cáo cần có:** đơn POS đã gửi nhưng ERP chưa nhận; đơn ERP đã nhận nhưng chưa có shipment; shipment đã xác nhận nhưng chưa cập nhật AR/invoice; retry/trùng; đơn mở theo hệ nguồn và tuổi tồn. Owner nghiệp vụ bán hàng chịu trách nhiệm kết quả đơn, owner kho xác nhận xuất, IT tích hợp xử lý truyền nhận và Finance/AR xác nhận ghi nhận công nợ.

Điều kiện ngừng POS cũ gồm: không còn đơn mới được phép tạo theo legacy, open orders đã hoàn tất hoặc được chuyển có đối soát, mọi event tồn đọng đã xử lý/được phê duyệt, báo cáo hai đầu khớp, người dùng đã được cấp quyền mới, kế hoạch tra cứu lịch sử và hỗ trợ đã sẵn sàng.

## 21. Những sai lầm thường gặp khi lập kế hoạch cùng tồn tại

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ lập lịch wave, không lập sơ đồ giao dịch xuyên wave | Quy trình bị ngắt tại ranh giới hệ thống | Map E2E, owner, input/output và handoff |
| Hai hệ thống cùng là nguồn chuẩn | Trùng, ghi đè và tranh chấp dữ liệu | SoR matrix và phân vùng quyền ghi |
| Chỉ đồng bộ master, bỏ open transactions | Không tiếp tục được PO, GR, đơn bán hoặc công nợ đang mở | Danh mục open items và phương án complete/migrate |
| Chỉ dựa vào HTTP 200 | Không biết giao dịch đích đã xử lý hay chưa | ACK nghiệp vụ, tra cứu trạng thái và đối soát |
| Retry không idempotent | Nhân đôi đơn, GR, hóa đơn hoặc bút toán | ID duy nhất, chống trùng và kiểm tra trạng thái trước replay |
| Chuyển routing nhưng không khóa hệ cũ | Hai hệ cùng nhận giao dịch mới | Cutover quyền ghi và kiểm thử routing |
| Không có báo cáo đối soát | Lỗi chỉ phát hiện cuối kỳ hoặc khi thanh toán | COEX reports và owner đóng exception |
| Chuyển tồn kho tổng hợp nhưng bỏ lô/serial/vị trí | Không truy vết và cấp phát đúng được | Xác định grain dữ liệu tồn và kiểm tra chi tiết |
| Đóng bridge không có tiêu chí sunset | Tích hợp tạm trở thành phụ thuộc lâu dài | Owner, ngày rà soát, điều kiện ngừng và kế hoạch xóa |
| Cho rằng rollback chỉ là bật lại hệ cũ | Giao dịch sau cutover bị phân đôi | Business recovery, ID và reconciliation plan |
| Phân quyền chỉ trên ERP | User vẫn có quyền ghi sai ở legacy | Rà soát quyền cả hai hệ và tài khoản dịch vụ |
| Hypercare chia ticket theo đội, không theo giao dịch | Case bị chuyển vòng giữa các nhóm | Một case ID chung, E2E owner và tiêu chí đóng theo kết quả |

## 22. Checklist thiết kế và phê duyệt coexistence theo wave

- [ ] Có danh sách wave với pháp nhân, địa điểm, module, quy trình, người dùng và dữ liệu thuộc từng phạm vi.
- [ ] Có bản đồ quy trình đầu cuối xác định bước nào chạy ở ERP, legacy hoặc hệ thống bên thứ ba.
- [ ] Đã lập SoR matrix theo từng đối tượng/trạng thái và thời điểm thay đổi quyền sở hữu.
- [ ] Mỗi hệ thống có ranh giới quyền tạo/sửa/duyệt rõ; không có ghi kép ngoài cơ chế được duyệt.
- [ ] Có business ID, line ID, event ID, correlation ID và mapping xuyên hệ thống.
- [ ] Hợp đồng tích hợp mô tả payload, schema, trạng thái, ACK, retry, lỗi, bảo mật và đối soát.
- [ ] Có quy tắc định tuyến cho giao dịch mới, giao dịch mở và giao dịch đến muộn theo từng wave.
- [ ] Dữ liệu chủ có owner, nguồn chuẩn, mapping, ngày hiệu lực và lịch sử thay đổi.
- [ ] Có danh mục open transactions/open items và quyết định complete in legacy, migrate hoặc hybrid.
- [ ] Có báo cáo đối soát số lượng, giá trị, trạng thái, lỗi và backlog giữa các hệ thống.
- [ ] Các chênh lệch có exception ID, owner, hạn, cách sửa và bằng chứng đóng.
- [ ] Đã thử retry/idempotency, mất kết nối, dữ liệu sai, gửi trùng và xử lý lại.
- [ ] Cutover runbook có khóa hệ cũ, trích xuất cuối, nạp delta, đối soát, routing, mở hệ mới và người phê duyệt.
- [ ] Có tiêu chí go/no-go và rollback/business recovery được diễn tập phù hợp.
- [ ] Quyền người dùng và tài khoản dịch vụ được rà soát ở cả ERP và legacy.
- [ ] SIT/UAT bao phủ quy trình xuyên wave, giao dịch mở, báo cáo và kiểm soát tài chính.
- [ ] Có kế hoạch hỗ trợ hypercare, KPI coexistence và nhịp readiness trước wave kế tiếp.
- [ ] Hệ cũ có điều kiện sunset, quyền read-only/lưu trữ, thời hạn và trách nhiệm hỗ trợ rõ ràng.

**Kết quả mong đợi:** Một kế hoạch rollout tốt cho phép doanh nghiệp biết **mỗi giao dịch được tạo và hoàn tất ở đâu, dữ liệu nào là nguồn chuẩn, bước tiếp theo nhận gì, chênh lệch được ai xử lý và khi nào có thể chuyển quyền sang wave mới**. Thiết kế cùng tồn tại có kiểm soát sẽ giữ cho quy trình liên phòng ban hoạt động xuyên suốt, giảm rủi ro trùng/mất dữ liệu, hỗ trợ cutover an toàn và tạo điều kiện ngừng hệ cũ đúng thời điểm.
