# Lập thông báo chất lượng cho nhà cung cấp và theo dõi hành động khắc phục

> **Chương:** Quản lý chất lượng SAP QM  
> **Phạm vi SAP_FUNCTIONAL:** Cấu hình và kiểm chứng quy trình nghiệp vụ trên SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch. Bài này tập trung vào **quality notification đối với nhà cung cấp**, cách giao và giám sát hành động khắc phục (CAPA), cùng dấu vết kiểm tra xuyên SAP QM–MM–FI/CO.

## 1. Mục tiêu và bức tranh nghiệp vụ

Sau bài này, người học có thể:

1. Xác định thời điểm nên tạo **thông báo chất lượng cho nhà cung cấp** (supplier quality notification), khác với ghi kết quả kiểm tra, quyết định sử dụng hàng hay xử lý trả hàng.
2. Lập thông báo có dữ liệu truy vết được: nhà cung cấp, vật tư, lô, chứng từ mua/nhận hàng, inspection lot, lỗi, nguyên nhân, người phụ trách và bằng chứng.
3. Tổ chức **containment → root-cause analysis → corrective/preventive action → effectiveness verification → closure**; phân biệt **notification item**, **cause**, **task** và **activity**.
4. Theo dõi thời hạn, trạng thái thực hiện và nghiệm thu hành động, đồng thời phối hợp mua hàng, kho, kế toán và chất lượng.
5. Kiểm thử cấu hình, luồng chứng từ và số liệu mà không suy diễn rằng tạo/đóng thông báo tự động chặn kho, trả hàng hoặc hạch toán.

**Tình huống xuất phát:** Một lô nguyên vật liệu vừa nhận bị phát hiện không đạt tiêu chuẩn. Bộ phận chất lượng cần khoanh vùng vật tư có nguy cơ, báo nhà cung cấp, theo dõi giải pháp ngăn tái diễn và chỉ đóng hồ sơ khi có bằng chứng. **SAP QM quality notification** là hồ sơ quản lý vấn đề và hành động, còn tồn kho, trả hàng, công nợ hay chi phí vẫn do chứng từ nghiệp vụ tương ứng xử lý.

## 2. Định nghĩa: Q2 là gì và không phải là gì?

SAP QM hỗ trợ một số notification type chuẩn, thường thấy:

| Loại tham chiếu | Mục đích điển hình | Chủ thể liên quan |
|---|---|---|
| **Q1** | Customer complaint — khiếu nại từ khách hàng | Khách hàng, giao hàng/bán hàng |
| **Q2** | Complaint against supplier/vendor — khiếu nại về chất lượng hàng hoặc dịch vụ nhà cung cấp | Nhà cung cấp, mua hàng, kiểm tra đầu vào |
| **Q3** | Internal problem — vấn đề chất lượng nội bộ | Sản xuất, kho, bộ phận nội bộ |

Trong triển khai thực tế, doanh nghiệp có thể dùng loại thông báo **Z*** được tạo theo **notification origin** liên quan; không nên giả định màn hình thực tế luôn dùng mã Q2. Tên “vendor” trong tài liệu SAP cũ tương ứng cách gọi “supplier” trong nhiều tài liệu S/4HANA.

**Quality notification** ghi vấn đề không phù hợp, các đối tượng tham chiếu, người liên quan, lỗi, nguyên nhân, nhiệm vụ và hoạt động xử lý. Q2 có thể tham chiếu đến **supplier, material/batch, purchase order, goods receipt material document, purchasing organization, inspection lot** và các đối tượng khác tùy định nghĩa loại thông báo. Một thông báo có thể có nhiều **defect items** nhưng phải kiểm tra quy tắc liên kết supplier/material và giới hạn nghiệp vụ của follow-up action, đặc biệt khi xử lý trả hàng.

Phân biệt các đối tượng thường đi cùng nhau:

| Đối tượng | Hỏi điều gì? | Bằng chứng chính |
|---|---|---|
| **Inspection lot (QM)** | Kiểm tra mẫu/lô nào, kết quả đo ra sao? | Lô kiểm, inspection characteristics, result/defect records |
| **Usage decision — UD (QM)** | Lô kiểm được chấp nhận, từ chối hoặc xử lý thế nào? | UD code, quyết định và stock posting liên quan nếu thực hiện |
| **Quality notification (QM)** | Vấn đề gì, ai chịu trách nhiệm, xử lý nguyên nhân và chống tái diễn ra sao? | Notification, item/cause/task/activity, status, attachments |
| **Purchase order / material document (MM)** | Đã mua, nhận, chuyển kho hoặc trả hàng số lượng nào? | PO/item, GR/return document, movement type, posting date |
| **FI/CO document** | Giao dịch nào tạo ra giá trị kế toán, công nợ, chi phí? | Accounting document, journal entry, cost object, posting period |

**Không nhầm:** Kiểm tra đầu vào **không tự động** tạo Q2 trong mọi hệ thống; tạo Q2 **không đồng nghĩa** tự chuyển toàn bộ hàng sang blocked stock. Liên kết inspection lot, defect recording, automatic notification creation, action box và stock movement phụ thuộc cấu hình/phạm vi triển khai.

### Lưu ý riêng với SAP S/4HANA Cloud

SAP có thể cung cấp cả **quality notification loại Q2** và đối tượng **complaint against supplier** thuộc tính năng **nonconformance management**. Đây là những đối tượng khác nhau, không mặc định có liên kết dữ liệu tự động. Tài liệu SAP Cloud 2608 ghi rõ với triển khai mới nên cân nhắc đối tượng của nonconformance management. Vì vậy, trước khi hướng dẫn người dùng vào app, phải xác minh doanh nghiệp đang vận hành giải pháp nào, phiên bản nào và quy trình nào đã được thiết kế. Phần còn lại của bài mô tả chủ yếu **QM quality notification** truyền thống.

## 3. Khi nào tạo thông báo chất lượng cho nhà cung cấp?

Các trigger có thể gặp:

- Kiểm tra đầu vào phát hiện kích thước, độ bền, thành phần, nhãn, bao bì hoặc chứng từ chất lượng không phù hợp.
- Phát hiện lỗi tiềm ẩn khi cấp vật tư vào sản xuất, truy ngược được về **batch** và nhà cung cấp.
- Nhận phản hồi từ khách hàng cho một linh kiện đã mua ngoài; cần xác minh nguồn gốc trước khi mở Q2.
- Nhiều lô giao từ cùng nhà cung cấp lặp lại một lỗi, cần chương trình phân tích nguyên nhân và hành động phòng ngừa.
- Nhà cung cấp cung cấp dịch vụ không đúng đặc tính đã thỏa thuận.

**Điều kiện quan trọng:** Hồ sơ Q2 cần vấn đề được mô tả và liên kết hợp lý với nhà cung cấp. Nếu chưa đủ căn cứ quy lỗi, vẫn ghi nhận sự kiện thực tế và kết quả điều tra; không gán “root cause = supplier” chỉ vì lỗi được phát hiện ở hàng mua. Một vấn đề có thể liên quan vận chuyển, bảo quản nội bộ, phương pháp kiểm tra hoặc sai thông số kỹ thuật.

Trước khi tạo thông báo mới, tìm thông báo đang mở theo **material, supplier, batch, PO, symptom và thời gian**. Tránh tạo hai hồ sơ độc lập cùng một vấn đề rồi cho chạy hai quy trình trả hàng khác nhau. Ngược lại, không nhập chung các lỗi khác nguyên nhân đến mức không còn phân biệt được chủ thể, phạm vi và hành động.

## 4. Mô hình dữ liệu của một quality notification

| Thành phần | Dữ liệu cần ghi | Mục đích kiểm chứng |
|---|---|---|
| **Header** | Notification type/origin, số thông báo, short/long text, priority, ngày phát hiện, người phụ trách | Xác định vấn đề tổng thể và SLA |
| **Reference objects** | Supplier/BP, material, plant, batch, PO/item, GR material document, inspection lot | Truy ngược từ vấn đề tới vật tư và giao dịch |
| **Item / defect** | Lỗi cụ thể, vị trí/đặc tính, số lượng ảnh hưởng *đã được chứng minh*, defect code, mô tả và ảnh | Tách các kiểu lỗi có thể cùng xuất hiện |
| **Cause** | Nguyên nhân đã phân tích hoặc giả thuyết cần xác minh; cause code và bằng chứng | Tránh quyết định sửa chữa chỉ theo triệu chứng |
| **Task** | Việc **phải thực hiện**, người chịu trách nhiệm, mốc bắt đầu/hạn hoàn thành, trạng thái, kết quả | Theo dõi CAPA và nhắc việc |
| **Activity** | Việc **đã làm**, thời điểm, người thực hiện, liên kết biên bản/chứng cứ | Có nhật ký kiểm soát và kiểm toán |
| **Partners** | Supplier, quality coordinator, buyer và các role cấu hình | Phân quyền và định tuyến xử lý |
| **Statuses** | System status; user status nếu có; trạng thái từng task | Chặn hoặc cho phép tiến trình theo điều kiện |
| **Attachments / long text** | Ảnh lỗi, kết quả đo, bản 8D, thư nhà cung cấp, phiếu thử lại | Lưu chứng cứ, tránh chỉ viết “đã xử lý” |

### Item, cause, task và activity: ví dụ ngắn

- **Item:** “Bề mặt phôi bị rỗ”, phát hiện trên một số mẫu kiểm.
- **Cause:** “Thông số sấy ở ca đêm không được kiểm soát”, cần biên bản phân tích và dữ liệu máy để xác nhận.
- **Task:** “Nhà cung cấp cập nhật hướng dẫn sấy, đào tạo công nhân, nộp bằng chứng trước ngày được duyệt”.
- **Activity:** “Ngày X đã cách ly batch B1”; “Ngày Y đã gửi email yêu cầu báo cáo 8D”.

**Task** đại diện cho công việc được giao; **activity** chứng minh hoạt động đã diễn ra. “Đã gửi email” chỉ là hoạt động giao tiếp và **không chứng minh** nguyên nhân đã được loại bỏ.

### Catalog và mã hóa thông tin

Defect code, cause code, task code và activity code có thể đến từ **catalog/code group** được cho phép qua **catalog profile** của notification type. Ví dụ cần chuẩn hóa mã lỗi “KÍCH_THƯỚC_NGOÀI_DUNG_SAI” khác “TEM_NHÃN_SAI” để báo cáo xu hướng. Không tự áp mã ví dụ như mã chuẩn SAP nếu cấu hình của doanh nghiệp không có. Nếu catalog chưa sẵn sàng, mô tả bằng văn bản và báo người phụ trách cấu hình, tránh tạo mã không nhất quán.

## 5. Quy trình nghiệp vụ từ phát hiện đến xác nhận CAPA

~~~mermaid
flowchart TD
    A["Phát hiện hàng/dịch vụ không phù hợp<br/>Inspection, sản xuất hoặc phản hồi"] --> B["Ngăn rủi ro lan rộng<br/>Khoanh vùng batch/stock/process"]
    B --> C["Xác định đối tượng nguồn<br/>Supplier, PO, GR, material, inspection lot"]
    C --> D["Tạo Q2 hoặc loại notification phù hợp<br/>Header + defect items + chứng cứ"]
    D --> E["Liên hệ supplier, thống nhất phạm vi<br/>Immediate containment + thời hạn"]
    E --> F["Phân tích nguyên nhân gốc<br/>5 Why / Ishikawa / 8D"]
    F --> G["Giao tasks corrective + preventive<br/>Owner, due date, acceptance criteria"]
    G --> H["Ghi activities và bằng chứng thực hiện"]
    H --> I{"Kiểm tra hiệu quả và rủi ro tái diễn"}
    I -- "Không đạt" --> F
    I -- "Đạt" --> J["Xác nhận mọi tasks đã xử lý<br/>Quyết định đóng notification"]
    J --> K["Theo dõi KPI nhà cung cấp<br/>và rút kinh nghiệm"]
~~~

Một số hoạt động diễn ra song song: trong khi supplier phân tích nguyên nhân, kho/MM có thể cách ly hoặc xử lý hàng bị lỗi theo **quyết định riêng**, còn buyer xử lý hàng thay thế. Q2 giữ liên kết và chứng cứ giữa các nhánh; **không thay thế** phê duyệt stock posting, PO thay thế hoặc chứng từ tài chính.

### Bước 1 — Phát hiện và containment

1. Ghi thời điểm, địa điểm, vật tư, lô/batch, người phát hiện, đặc tính không phù hợp, yêu cầu kỹ thuật đối chiếu.
2. Xác định **phạm vi có nguy cơ**: chỉ các mẫu đã thấy lỗi hay toàn bộ lô giao, batch trước đó, vật tư đã cấp sản xuất?
3. Thỏa thuận biện pháp trước mắt: tạm ngừng sử dụng, gắn nhãn, kiểm tra 100%, cách ly trong QM/warehouse theo quy trình đã được phê duyệt.
4. Nếu cần chuyển stock, kiểm tra trạng thái hiện tại và tạo **chứng từ MM/QM tương ứng**; action box (nếu cấu hình) có thể hỗ trợ thao tác, nhưng phải xác minh chuyển động hàng đã post thành công.
5. Lưu danh sách batch/stock/PO và phân biệt **số lượng nghi ngờ** với **số lượng lỗi đã xác nhận**.

Containment giúp chặn hệ quả trước mắt, **chưa phải corrective action ngăn nguyên nhân gốc tái diễn**.

### Bước 2 — Tạo quality notification và thông tin tham chiếu

Trong hệ thống có SAP GUI cổ điển, thường dùng:

- **QM01:** tạo quality notification.
- **QM02:** thay đổi/bổ sung và xử lý notification.
- **QM03:** hiển thị, truy vết thông báo.

Tùy SAP S/4HANA edition và role, người dùng có thể sử dụng app tương ứng thay giao dịch GUI. Quy trình tham chiếu:

1. Mở chức năng tạo, chọn **Q2** hoặc loại tùy biến đúng **origin complaint against supplier**.
2. Khai báo short text dễ truy tìm, ví dụ “RM-105 — lỗi kích thước tại GR số …”; thêm long text mô tả tiêu chuẩn, phương pháp đo và mức sai lệch.
3. Gán **supplier, material, plant, batch**, tham chiếu **PO/item**, **goods receipt material document** và **inspection lot** nếu có. Đối tượng xuất hiện trên màn hình phụ thuộc cấu hình.
4. Thiết lập priority, đối tác/processor, ngày phát hiện và hạn xử lý theo quy trình SLA nội bộ.
5. Tạo từng **item** cho lỗi riêng, dùng defect code phù hợp và ghi chính xác số lượng **đã xác nhận**.
6. Đính kèm biên bản đo, hình ảnh, phiếu kiểm và log cách ly; lưu để nhận notification number.
7. Dùng số notification làm **mã tham chiếu xuyên hồ sơ** khi trao đổi với buyer, supplier và nhóm kho.

Không kết luận mọi trường “supplier/PO/inspection lot” đều bắt buộc nhập trong chuẩn SAP. **Mandatory fields và field selection do notification type/cấu hình kiểm soát**, nhưng doanh nghiệp nên đặt quy tắc dữ liệu tối thiểu để đủ truy vết.

### Bước 3 — Phân tích lỗi và nguyên nhân gốc

Phân loại **triệu chứng** riêng **nguyên nhân**. Dùng 5 Why, Ishikawa hoặc 8D theo mức độ nghiêm trọng:

| Câu hỏi điều tra | Ví dụ minh họa |
|---|---|
| Hiện tượng có thể đo được? | Chiều dài chi tiết vượt giới hạn bản vẽ phiên bản R03 |
| Điều kiện phát sinh? | Ba batch liên tiếp, sau công đoạn cắt |
| Chứng cứ nào kết luận nguồn gốc? | Báo cáo calibration, log máy, mẫu lưu, kết quả đo chéo |
| Vì sao hệ thống kiểm soát không phát hiện sớm? | Tần suất lấy mẫu chưa cập nhật theo thay đổi công cụ |
| Nguyên nhân gốc có được xác nhận? | Có bằng chứng tái lập và người QA duyệt, hoặc vẫn là giả thuyết |

**Root cause** có thể nằm ở máy móc, quy trình, vật liệu, con người, đo lường hoặc thay đổi thiết kế. Nhà cung cấp cần nộp tài liệu chứng minh; người quản lý QA phải kiểm tra tính logic thay vì chấp nhận câu trả lời “operator error” thiếu bằng chứng.

### Bước 4 — Giao và theo dõi hành động khắc phục

Một task tốt nên có: **hành động cụ thể, owner, deadline, deliverable, điều kiện nghiệm thu, trạng thái và bằng chứng**.

| Loại hành động | Ví dụ | Tiêu chí hoàn thành |
|---|---|---|
| **Correction (sửa lỗi trực tiếp)** | Phân loại/đổi các chi tiết vượt dung sai của lô đang nhận | Số lượng đã xử lý có chứng từ và đối chiếu được |
| **Containment (khoanh vùng)** | Tạm giữ các batch nghi ngờ, bổ sung kiểm tra ngắn hạn | Có danh sách batch/stock đã bảo vệ và kết quả kiểm |
| **Corrective action (loại bỏ nguyên nhân)** | Khóa thông số máy và lắp cơ chế cảnh báo khi vượt giới hạn | Thay đổi đã đưa vào vận hành, bằng chứng hiệu quả |
| **Preventive action (ngăn nguy cơ ở phạm vi tương tự)** | Cập nhật FMEA/control plan, rà soát máy cùng loại | Đã duyệt tài liệu và đào tạo, kiểm tra áp dụng |
| **Effectiveness verification** | Kiểm tra các lô tiếp theo theo kế hoạch lấy mẫu được duyệt | Đạt tiêu chí đo được trong khoảng thời gian theo dõi |

Quy tắc theo dõi: task chưa đến hạn nhưng chưa có bằng chứng vẫn **open**; task quá hạn phải có escalation và ngày xử lý mới được duyệt; task hoàn thành phải có reviewer xác nhận hiệu quả nếu đó là yêu cầu nghiệm thu, không chỉ do người thực hiện tự báo.

Trong SAP, có thể tạo task ở **header** (áp dụng toàn vấn đề) hoặc **item** (gắn với một lỗi cụ thể). Các trạng thái và cơ chế thông báo/response monitoring phụ thuộc notification type, partner determination, task catalogs, follow-up actions, action box, workflow và phân quyền đã được cấu hình.

### Bước 5 — Kiểm chứng hiệu quả trước khi đóng

Sau khi nhà cung cấp xác nhận hành động, người phụ trách QM phải tách hai câu hỏi:

1. **Implementation verified:** nhà cung cấp đã lắp cơ chế, cập nhật SOP và đào tạo đúng cam kết chưa?
2. **Effectiveness verified:** bằng dữ liệu của các lô/sự kiện mới, lỗi đã giảm tới mức chấp nhận theo kế hoạch đánh giá chưa?

Ví dụ: Supplier gửi biên bản thay đầu đo là **bằng chứng triển khai**; một số kết quả kiểm tra hàng sau sửa đổi mới là **bằng chứng hiệu quả**. Không có cơ sở khẳng định “loại bỏ hoàn toàn lỗi” chỉ vì vài mẫu tiếp theo đều đạt.

SAP QM cho phép đánh dấu hoàn tất notification khi không còn xử lý thêm; trong tài liệu S/4HANA, trạng thái hoàn tất thường là **NOCO**. Các **task còn outstanding** có thể cản việc complete. Việc tự động đóng khi task xong hay yêu cầu duyệt hiệu quả cần xác minh theo quy trình và cấu hình. Khi hoàn tất, notification không còn chỉnh sửa như khi đang mở; nếu cần điều tra mới, theo quy định dự án để tạo liên kết/hồ sơ tiếp theo.

## 6. Công cụ 8D và cách ánh xạ vào SAP QM

**8D** là cách phối hợp giải quyết vấn đề với supplier, không mặc định là một workflow sẵn có giống nhau ở mọi SAP QM. Một cách ánh xạ thực tế:

| Bước 8D | Nội dung | Thông tin/bằng chứng liên quan trong notification |
|---|---|---|
| D1 | Lập nhóm liên chức năng | Partners, responsible persons, long text |
| D2 | Mô tả hiện tượng | Header + defect items + chỉ tiêu đo |
| D3 | Containment tạm thời | Activities đã làm; tasks chưa xong; stock movement chứng minh riêng |
| D4 | Xác định root cause | Cause codes, analysis report, bằng chứng xác minh |
| D5 | Chọn permanent corrective action | Tasks, owner, due date, acceptance criteria |
| D6 | Thực hiện và kiểm chứng | Activities, bằng chứng thử nghiệm, kết quả nghiệm thu |
| D7 | Phòng ngừa tái diễn | Task cập nhật FMEA/control plan/đào tạo, follow-up audit |
| D8 | Xác nhận đóng và công nhận nhóm | Reviewer, completion decision, biên bản kết luận |

Nếu doanh nghiệp dùng **action box** để tạo mẫu 8D, thư cho supplier hoặc thao tác tiếp theo, hãy kiểm tra thiết lập để biết đầu ra thực tế. Bản PDF/8D được sinh ra không tự chứng minh mọi task đã hoàn thành hoặc nhà cung cấp đã nhận thông báo.

## 7. Thiết lập chức năng cần kiểm tra

Các phần sau là **nhóm cấu hình thường liên quan**, không phải một script customizing cố định cho mọi S/4HANA edition:

| Nhóm cấu hình | Hành vi cần xác nhận | Sai sót điển hình |
|---|---|---|
| **Define Notification Types** | Loại Q2/ZQ2, origin, dữ liệu reference, number range, trường bắt buộc, màn hình | Người dùng tạo nhầm internal problem, thiếu supplier/PO |
| **Catalog Profiles / Code Groups** | Mã defect, cause, task, activity dùng được theo loại notification | Cùng lỗi nhưng chọn nhiều mã không đồng nghĩa |
| **Partner Determination** | Vai trò supplier, buyer, coordinator/processor, phân công | Không tìm được owner hoặc liên hệ supplier sai |
| **Priority / Dates / Task Response Monitoring** | Priority, target dates, cảnh báo quá hạn | Task trễ vẫn không ai nhận ra |
| **Status Profile / Business Transaction Control** | User statuses, giới hạn các hành động theo trạng thái | Đóng hồ sơ dù chưa có quyết định hoặc status gây tắc |
| **Action Box / Follow-up Functions** | Gửi thông báo, tạo tài liệu, xử lý stock/return nếu được kích hoạt | Người dùng tưởng action đã post nhưng chứng từ thiếu |
| **QM in Procurement / Inspection Setup** | QM view, inspection type cho GR purchasing nếu dùng, quality info record, source status | Không sinh inspection lot dù mong đợi, hoặc kiểm sai source |
| **MM Returns / FI-CO Integration** | Return PO/delivery, stock postings, credit memo, chi phí không phù hợp | Q2 đã đóng nhưng vật tư/công nợ vẫn lệch |
| **Roles / Authorization / Attachments** | Ai được tạo, thay đổi, hoàn tất và xem chứng cứ | Task owner thấy hồ sơ nhưng không thể xử lý |

### Các thiết lập liên quan inspection lot nhưng thuộc lớp riêng

Với kiểm tra đầu vào từ nhà cung cấp, dự án thường cấu hình **inspection type 01 (goods receipt for purchase order)** trong material master/QM view, cùng inspection plan, sampling procedure, và xử lý stock theo inspection setup. Việc một inspection lot được tạo khi GR phụ thuộc các điều kiện kích hoạt liên quan; **không thể sửa lỗi thiếu inspection lot chỉ bằng thay notification type**.

Với nhà cung cấp, **QM info record for procurement** và các kiểm soát nguồn cung có thể tác động việc mua/nhận hàng theo thiết kế. Tuy nhiên, tạo Q2 **không mặc định** thay đổi trạng thái chặn supplier hay cấm tạo PO; cần hành động/quy tắc liên quan và phê duyệt nếu doanh nghiệp muốn kiểm soát nguồn cung.

### Cấu hình vendor evaluation: phải kiểm chứng riêng

Trong một số triển khai SAP, khi **hoàn tất Q2** và phân loại nguyên nhân là **external**, thông tin có thể được dùng để tính **complaint factor** cho tiêu chí chất lượng của vendor evaluation. Cơ chế này tùy phiên bản và mô hình đánh giá nhà cung cấp đang dùng; không được kết luận “mỗi Q2 tự động trừ điểm nhà cung cấp” nếu chưa kiểm tra cấu hình, phương pháp chấm điểm và dữ liệu được chuyển vào đánh giá.

## 8. Ca thực hành xuyên QM–MM–FI/CO

### 8.1. Dữ kiện giả lập

Công ty nhận **1.000 EA** linh kiện **RM-105** từ supplier **S-020** cho plant **P100** theo PO **4500012345**, item **10**. Sau goods receipt, bộ phận IQC kiểm tra một mẫu **80 EA**, phát hiện **12 EA có kích thước ngoài dung sai**. Hàng thuộc batch **B-2412**; một inspection lot đã được tạo theo quy trình QM đầu vào.

Thông tin giả lập để lập hồ sơ:

| Trường | Giá trị |
|---|---|
| Supplier | S-020 |
| Material / plant | RM-105 / P100 |
| Batch | B-2412 |
| PO / item | 4500012345 / 10 |
| GR quantity | 1.000 EA |
| Inspection sample | 80 EA |
| Confirmed defective sample units | 12 EA |
| Inspected sample units meeting this criterion | 68 EA |
| Uninspected units | 920 EA |
| Notification type | Q2 hoặc loại được cấu hình cùng origin |
| Short text | “RM-105 — batch B-2412 vượt dung sai kích thước” |
| Người nhận xử lý | IQC, Supplier Quality, Buyer, Warehouse; nhà cung cấp S-020 |

**Tính đúng và không suy diễn:**

- Tỷ lệ lỗi **quan sát trên mẫu** = 12 / 80 × 100% = **15%**.
- Đã chứng minh lỗi ở **12 EA được kiểm**; **không được suy ra** 15% × 1.000 = 150 EA là số lỗi thực tế của toàn bộ lô.
- Nếu quyết định bảo vệ toàn bộ 1.000 EA chưa kiểm chứng đầy đủ, báo cáo **phạm vi giữ/kiểm soát = 1.000 EA**; số này khác **số lỗi đã xác nhận = 12 EA**.
- Việc tồn bị giữ ở quality inspection hoặc blocked stock phải xem **stock type và material document thực tế**; Q2 chỉ ghi biên bản điều phối.

### 8.2. Thực hiện trong SAP QM

**Bước 1 — Phát hiện:** Trên inspection lot, lưu 12 kết quả ngoài dung sai và phương pháp đo. Nếu phát hiện từ defect recording, kiểm tra liên kết thông báo được tạo theo chức năng đang dùng; nếu không, tạo Q2 theo quy trình.

**Bước 2 — Kiểm soát hàng:** IQC thông báo warehouse không cấp lô nghi ngờ vào sản xuất; người có thẩm quyền quyết định duy trì quality inspection stock hoặc chuyển stock theo thiết kế. Ghi chứng từ vật tư tương ứng nếu có posting. Không ghi “đã chặn 1.000 EA” nếu không có bằng chứng kho thực hiện.

**Bước 3 — Tạo Q2:** Gán supplier S-020, RM-105/P100/B-2412, PO 4500012345/10, GR và inspection lot thực tế; tạo **defect item** mô tả kích thước lỗi, ghi “12 EA lỗi trong 80 EA đã kiểm”, liên kết báo cáo đo và ảnh.

**Bước 4 — Gửi yêu cầu cho nhà cung cấp:** Buyer/Supplier Quality gửi thông báo yêu cầu **containment 24 giờ** và **phân tích nguyên nhân, đề xuất CAPA trong 5 ngày làm việc**. Đây là các SLA **giả định riêng của bài học**, không phải thời hạn chuẩn SAP.

**Bước 5 — Ghi causes/tasks:** Ban đầu ghi giả thuyết “tool wear” nhưng chưa coi là xác nhận. Sau khi nhận log bảo trì và kết quả tái lập từ nhà cung cấp, reviewer mới chấp thuận nguyên nhân gốc. Tạo tasks:

| Task | Owner | Hạn giả lập | Bằng chứng nghiệm thu |
|---|---|---|---|
| T1. Xác định phạm vi batch và thực hiện cách ly tại supplier | Supplier Quality S-020 | Ngày làm việc thứ 1 | Danh sách batch bị ảnh hưởng và xác nhận containment |
| T2. Phân tích 5 Why/8D và xác nhận nguyên nhân | Supplier engineering | Ngày làm việc thứ 5 | 8D, dữ liệu đo/máy, log bảo trì được QA duyệt |
| T3. Thay dụng cụ, cập nhật thông số và control plan | Supplier production | Ngày làm việc thứ 10 | Bản sửa SOP/control plan, biên bản đào tạo, thử máy |
| T4. Kiểm tra hiệu quả ở các lô kế tiếp | IQC P100 + Supplier Quality | Theo kế hoạch giám sát 4 lô | Các record kiểm tra và kết luận của reviewer |
| T5. Đối chiếu xử lý tồn/trả hàng/điều chỉnh công nợ nếu có | Buyer + Warehouse + FI/AP | Theo phương án disposition | Số PO/return/material document và credit memo có thật |

**Bước 6 — Theo dõi:** Ghi activity khi supplier gửi báo cáo, khi kiểm chứng dụng cụ đã đổi và khi warehouse xử lý stock. Không đánh dấu T3/T4 completed chỉ vì nhà cung cấp gửi email cam kết.

**Bước 7 — Đánh giá hiệu quả:** Giả sử theo kế hoạch đã phê duyệt, **4 lô tiếp theo, mỗi lô lấy 80 EA**, không phát hiện lỗi cùng loại. Quan sát: **0 lỗi trong 320 EA được kiểm**. Đây là bằng chứng hỗ trợ theo dõi hiệu quả trong **phạm vi mẫu và thời gian**; chưa chứng minh tỷ lệ lỗi của mọi lô tương lai bằng 0. Reviewer xem xét tiêu chí chấp nhận, điều kiện sản xuất và tác động rủi ro trước khi hoàn tất T4.

**Bước 8 — Đóng Q2:** Chỉ hoàn tất khi đủ evidence, không còn task outstanding, phương án xử lý hàng được xác nhận và người chịu trách nhiệm phê duyệt. Đối chiếu **NOCO** hoặc trạng thái tương ứng sau thao tác complete; ghi thời gian và người đóng.

### 8.3. Điểm đối soát tài chính và kho

Giả sử doanh nghiệp **ước tính** chi phí sàng lọc bằng **1.000 EA × 1.200 VND/EA = 1.200.000 VND**, chưa có hóa đơn hay chứng từ nội bộ ghi nhận. Đây là **estimated cost of nonconformance**, không tự biến thành khoản hạch toán FI/CO khi nhập vào Q2.

Khi xử lý thực tế, có thể phát sinh:

| Nhánh xử lý | Chứng từ cần đối chiếu | Câu hỏi của SAP Functional |
|---|---|---|
| Giữ và kiểm tra tiếp | Inspection/stock postings và material documents nếu có | Stock type và số lượng tại plant có đúng sau UD/transfer? |
| Trả hàng cho nhà cung cấp | Return delivery/return PO và các goods movements được cấu hình | Trả bao nhiêu EA? Có đúng batch, giá trị và tham chiếu PO không? |
| Nhận hàng thay thế | PO/GR hoặc chứng từ phù hợp quy trình | Số lượng nhận thay thế có bị cộng trùng vào lượng đã trả/đã ghi công nợ? |
| Credit memo/claim | Chứng từ MM invoice verification/FI theo quy trình | Nhà cung cấp đã chấp thuận khoản giảm trừ hay mới là yêu cầu? |
| Chi phí xử lý | Chứng từ nội bộ, supplier invoice, QM order/cost object nếu dùng | Actual postings ghi kỳ nào, có đủ căn cứ và đối tượng chi phí? |

Các **movement type** trả hàng khác nhau tùy quy trình (ví dụ return delivery liên quan GR hoặc returns PO). Không chọn movement type chỉ từ chất lượng lỗi; phải theo tài liệu nghiệp vụ, trạng thái chứng từ, batch và stock type hiện tại. Nếu dùng action box để khởi tạo trả hàng, phải đọc lại **material document và posting status** — không dừng ở trạng thái task “đã thực hiện”.

## 9. Phân công trách nhiệm và chỉ số theo dõi

### 9.1. Vai trò trong CAPA

| Vai trò | Trách nhiệm chính |
|---|---|
| **IQC / Quality Inspector** | Ghi kết quả kiểm, mô tả defect, bảo quản chứng cứ, cảnh báo rủi ro lô |
| **Supplier Quality Engineer (SQE)** | Chủ hồ sơ Q2, phân tích nguyên nhân, giao CAPA, duyệt hiệu quả |
| **Buyer / Procurement** | Liên lạc supplier, hàng thay thế, thương mại, PO/claim |
| **Warehouse / Logistics** | Xác nhận vị trí/tồn/lô, thực hiện movement được duyệt, trả hàng |
| **Supplier** | Containment tại nguồn, báo cáo 8D, sửa nguyên nhân và cung cấp bằng chứng |
| **FI/AP và Controlling** | Đối chiếu credit memo, thu hồi/chi phí thực tế và đối tượng hạch toán |
| **Quality Manager** | Duyệt quyết định đối với lỗi nghiêm trọng, escalation và đóng hồ sơ |

Tùy quy mô tổ chức, vai trò có thể gộp; hệ thống cần vẫn xác định rõ **một owner chịu trách nhiệm** cho mỗi task và **người duyệt** kết quả.

### 9.2. KPI có ý nghĩa

| KPI | Công thức/nguồn | Cạm bẫy |
|---|---|---|
| Tỷ lệ task đúng hạn | Tasks completed trong hạn / tổng tasks đến hạn, cùng khoảng đo | Không tính task chưa đến hạn thành trễ; quản trị scope ngày |
| Lead time đóng Q2 | Ngày complete − ngày tạo/nhận vấn đề, theo quy định | Close quá nhanh có thể phản ánh bỏ qua hiệu quả CAPA |
| Tỷ lệ lỗi tái diễn | Số trường hợp tái diễn cùng defect/cause / tập có rủi ro tương đương | Phải thống nhất thời gian, mã lỗi và cửa sổ theo dõi |
| Supplier PPM | Số units không phù hợp / số units nhận hoặc kiểm theo chính sách × 1.000.000 | Nếu số 12 chỉ đến từ mẫu 80, không được dùng tùy ý để suy ra PPM của 1.000 EA đã nhận |
| Overdue open tasks | Số task còn mở có due date trước ngày báo cáo | Cần loại trừ task bị hủy theo quy tắc, không xóa lịch sử |
| Cost of poor quality | Tổng chi phí đã định nghĩa theo nguồn dữ liệu và kỳ báo cáo | Phân biệt **estimated**, **claimed** và **actual posted** để tránh tính đôi |

Theo dõi theo supplier, material, defect type, plant, mức độ nghiêm trọng và nguyên nhân sẽ hữu ích hơn chỉ thống kê số Q2; nhưng trước tiên phải kiểm soát **chất lượng dữ liệu notification**.

## 10. Kịch bản kiểm thử chức năng (UAT)

| ID | Given | When | Then — bằng chứng phải có |
|---|---|---|---|
| **QM-SUP-01** | Loại Q2 hoặc type tương ứng đã được cấu hình | Tạo notification với supplier và PO thực có | Có số thông báo, đúng notification origin, các reference liên kết |
| **QM-SUP-02** | PO có nhiều item và GR ở các batch khác nhau | Chọn reference đúng item/batch | Không trộn lỗi giữa các vật tư/lô |
| **QM-SUP-03** | Inspection lot bị ghi defect | Tạo/liên kết notification theo luồng thiết kế | Quan hệ inspection lot–item có thể truy về, không tạo trùng ngoài ý muốn |
| **QM-SUP-04** | Catalog profile không cho phép một mã lỗi | Thử chọn mã đó | Hệ thống chỉ cho chọn mã được phép hoặc cảnh báo đúng thiết kế |
| **QM-SUP-05** | Task T2 có owner và due date | Đến hạn mà chưa complete | Danh sách quá hạn/response monitoring hiển thị và escalation chạy nếu cấu hình |
| **QM-SUP-06** | Có task open | Thử complete notification | Hệ thống ngăn hoặc xử lý theo điều kiện status quy định; ghi bằng chứng |
| **QM-SUP-07** | Supplier gửi 8D nhưng thiếu dữ liệu hiệu quả | Cập nhật activity đã nhận báo cáo | T4 effectiveness vẫn chưa completed; reviewer không chấp nhận đóng |
| **QM-SUP-08** | Hàng nghi ngờ cần chuyển stock | Thực hiện qua MM/QM hoặc action box được cho phép | Có material document thật, stock type/qty đúng, không nhân đôi |
| **QM-SUP-09** | Được duyệt trả một phần hàng | Thực hiện return trong MM | Return qty, batch, PO reference và kế toán theo chứng từ; Q2 tham chiếu đúng |
| **QM-SUP-10** | Có đề nghị supplier credit memo | Ghi cập nhật vào Q2 | Chưa ghi nhận công nợ nếu không có chứng từ FI/MM thực tế |
| **QM-SUP-11** | Tất cả task đã hoàn tất và đủ bằng chứng | Reviewer complete Q2 | Status NOCO hoặc tương đương, ngày/người complete, hồ sơ tra cứu được |
| **QM-SUP-12** | Có thay đổi code group, partner hoặc status profile | Tạo Q2 mới và kiểm tra Q2 đã mở | Hành vi đúng phạm vi áp dụng; không giả định chứng từ cũ tự cập nhật giống chứng từ mới |

### Bộ chứng cứ tối thiểu cho mỗi ca kiểm thử

Ghi **notification number + type + status + owner**, material/plant/batch, supplier, PO/item và GR/inspection lot; item defect và số lượng *đã được xác nhận*; cause và bằng chứng; task owner/due date/status; activity log; stock/material documents; kết quả hiệu quả CAPA; thời điểm đóng và FI/CO postings nếu có. Dùng cùng ID xuyên các nhóm thay vì bảng đối chiếu không có khóa.

## 11. Các lỗi thường gặp và cách chẩn đoán

### 11.1. Không chọn được supplier/PO/inspection lot

Kiểm tra **notification type/origin**, reference object availability, material/plant/PO hợp lệ, quyền và màn hình field selection. Với reference không bắt buộc, người dùng có thể lưu thông báo thiếu liên kết — cần xây quy tắc dữ liệu tối thiểu và báo lỗi nghiệp vụ nếu cần.

### 11.2. Không nhận được nhắc việc hoặc task nằm “treo”

Đối chiếu task owner, partner function, due date, status, response monitoring/job, thông tin liên hệ/workflow. Việc tạo task trong QM02 chưa chắc gửi email hoặc giao việc qua workflow nếu không có cơ chế tương ứng.

### 11.3. Supplier gửi báo cáo nhưng không thể complete Q2

Tìm **outstanding tasks**, status/business transaction restriction, task chưa được completed, hồ sơ thiếu approval. Hoạt động gửi file 8D trong attachment không tự thay trạng thái tất cả tasks.

### 11.4. Q2 đóng rồi nhưng lô vẫn ở quality inspection hoặc blocked

Quality notification closure và **stock disposition** là hai quá trình khác nhau. Kiểm tra inspection lot UD, post stock, material document, batch/plant/storage location và quy tắc kho. Không post lại nếu movement đã thành công nhưng giao diện chưa cập nhật.

### 11.5. Có return task nhưng supplier chưa nhận hàng hoặc công nợ chưa điều chỉnh

Đối chiếu **return material document**, chứng từ vận chuyển thực tế, **supplier credit memo** hoặc điều chỉnh hóa đơn, posting dates, status EWM/MM. Một task “return completed” chỉ cho biết kết quả trạng thái trong QM; chưa thay thế chứng từ logistics và FI/AP.

### 11.6. Số PPM hoặc số lượng lỗi trên dashboard không khớp kho

Xác định tử số là **defective units đã xác nhận**, sample defect units hay total quarantined; mẫu số là **inspected quantity** hay **received quantity**. Sai lệch có thể do định nghĩa KPI, không phải do thiếu hàng. Truy về inspection lot, defect recording, material document và Q2 item để giải thích.

### 11.7. Supplier quality score thay đổi bất ngờ

Trong một số cấu hình vendor evaluation, **Q2 completed với nguyên nhân external** có thể ảnh hưởng complaint factor. Kiểm tra kỳ đánh giá, quy tắc scoring, nguyên nhân được phân loại, Q2 được tính và phương thức chuyển dữ liệu; không tự suy từ một Q2 bất kỳ.

## 12. Bài tập tự đánh giá

### Phần A — Phân loại công việc

Với ca RM-105 mục 8, hãy cho biết công việc nào thuộc **QM notification**, công việc nào cần chứng từ **MM**, công việc nào cần chứng từ **FI/CO**:

1. Ghi “kích thước ngoài dung sai” và 12 EA lỗi trong 80 EA được kiểm.
2. Chuyển 1.000 EA sang stock type không được cấp vào sản xuất.
3. Giao cho supplier nhiệm vụ gửi 8D trước ngày làm việc thứ 5.
4. Trả 200 EA cho supplier theo phương án đã phê duyệt.
5. Xác nhận supplier thực hiện action và kiểm bốn lô kế tiếp.
6. Ghi nhận khoản bồi hoàn chi phí phân loại đã được supplier chấp thuận.

### Phần B — Tư duy kiểm chứng

1. Nếu mẫu 80 EA có 12 EA lỗi, có được kết luận toàn bộ lô 1.000 EA chứa 150 EA lỗi không? Vì sao?
2. Có thể đóng Q2 ngay sau khi buyer gửi email yêu cầu nhà cung cấp trả lời 8D không?
3. Nếu có **0 lỗi trong 320 EA của bốn lô tiếp theo**, điều đó chứng minh điều gì và chưa chứng minh điều gì?
4. Supplier đã xác nhận hàng trả, nhưng Q2 vẫn mở. Các nhóm dữ liệu nào cần xem trước khi đóng?
5. Nếu Q2 đã đóng mà warehouse vẫn hiển thị hàng trong quality inspection, điều tra theo khóa nào?

<details>
<summary><strong>Đáp án và diễn giải</strong></summary>

**Phần A**

1. **QM** (inspection/defect record và Q2 item); cần bằng chứng đo.
2. **QM phối hợp MM/warehouse** thực hiện stock disposition và material posting có thật; Q2 lưu quyết định/bằng chứng.
3. **QM notification task** có owner/due date; activity gửi yêu cầu được lưu riêng.
4. **MM/warehouse** xử lý return theo chứng từ và batch/PO, liên kết lại Q2; xem FI nếu có điều chỉnh giá trị.
5. **QM** theo dõi CAPA/effectiveness bằng task, activity và inspection results.
6. **FI/AP hoặc MM invoice verification** xử lý bằng chứng từ hợp lệ; Q2 theo dõi claim và chi phí liên quan.

**Phần B**

1. **Không.** 12/80 = **15% chỉ là tỷ lệ mẫu**; kiểm toàn bộ/khảo sát thống kê có phương pháp mới cho kết luận về số lỗi 1.000 EA; không nhân thẳng tỷ lệ mẫu ra số lỗi thực tế.
2. **Không đủ căn cứ.** Email gửi đi là activity; cần hoàn thành tasks, xác minh nguyên nhân, thực thi và hiệu quả CAPA, cùng điều kiện đóng theo quy trình.
3. Có bằng chứng **không quan sát thấy lỗi cùng loại** trong 320 EA được lấy mẫu theo kế hoạch; chưa chứng minh mọi sản phẩm tương lai không có lỗi hay nguyên nhân đã loại trừ ở mọi tình huống.
4. Kiểm tra trạng thái mọi task, bằng chứng CAPA, quyết định stock disposition, return documents/credit memo khi có, quyền reviewer và quy tắc closure.
5. Dùng **material/plant/batch, inspection lot, UD/stock postings, material document, storage location và posting date**; trạng thái Q2 hoàn tất không tự điều chuyển stock.

</details>

## 13. Checklist bàn giao cho SAP Functional

Trước khi nghiệm thu một quy trình Q2/CAPA, cần xác minh:

- [ ] Loại notification/origin đúng; quyền người dùng và dữ liệu **supplier + material + PO + GR/inspection lot** liên kết được.
- [ ] Defect code/description, số lượng **đã chứng minh** và phạm vi **đang bị kiểm soát** được ghi tách biệt.
- [ ] Có containment, điều tra nguyên nhân, corrective/preventive tasks và hoạt động thực hiện phù hợp.
- [ ] Mỗi task có owner, due date, kết quả, chứng cứ; task quá hạn được nhận diện.
- [ ] Tiêu chí đánh giá hiệu quả có thể đo được, được QA duyệt trước closure.
- [ ] Stock type, movement, hàng trả/hàng thay, PO/GR và kế toán chỉ cập nhật khi có chứng từ nghiệp vụ thật.
- [ ] Trạng thái thông báo và từng task giải thích được; không hoàn tất trước khi thỏa điều kiện.
- [ ] Chênh lệch actual/estimated cost, mẫu kiểm/tồn thực và KPI supplier được đối chiếu theo cùng định nghĩa.
- [ ] Có người chịu trách nhiệm đóng hồ sơ, ngày đóng và cách lưu chứng cứ phục vụ kiểm toán.

**Nguyên tắc điều hành:** một thông báo chất lượng có thể được coi là hoàn thành khi **vấn đề, phạm vi rủi ro, nguyên nhân, việc khắc phục và bằng chứng hiệu quả** đã được quản trị đầy đủ theo quy trình, đồng thời các giao dịch kho và tài chính liên quan được đối chiếu. Việc đóng hồ sơ Q2 **không thay thế** điều kiện kiểm soát riêng của inspection lot, PO, material document hoặc bút toán FI/CO.

## 14. Tài liệu SAP tham khảo

- [SAP Help — Quality Notification, SAP S/4HANA On-Premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2bc3ee8d1c83404e8cf62418640004f2/1c78b8535c39b44ce10000000a174cb4.html): cấu trúc header, items, causes, tasks, activities và các chức năng theo dõi.
- [SAP Help — Complaint Against a Supplier](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/0dd6552bb884415f93aaa24c788ae644/076db6535fe6b74ce10000000a174cb4.html): Q2 và các reference objects.
- [SAP Learning — Using Quality Notifications](https://learning.sap.com/courses/applying-sap-s-4hana-quality-management/using-quality-notifications_cbfede70-e185-42e3-b0ba-81c631317b3a): quy trình tạo, xử lý defect, task, activity và complete.
- [SAP Learning — Configuring Quality Notifications](https://learning.sap.com/courses/implementing-sap-s-4hana-quality-management/configuring-quality-notifications_dde9a609-13f6-483c-b250-af8ecebc83ca): notification type, catalog, action box, các tùy chọn cấu hình.
- [SAP Help — Completion of Quality Notifications](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/0dd6552bb884415f93aaa24c788ae644/de6db6535fe6b74ce10000000a174cb4.html): điều kiện hoàn tất, NOCO, tác động có điều kiện đối với supplier evaluation.
- [SAP Help — Processing Return Deliveries to Suppliers](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2bc3ee8d1c83404e8cf62418640004f2/a46eb6535fe6b74ce10000000a174cb4.html): quan hệ QM notification với quy trình trả hàng, stock movements và giới hạn follow-up.
- [SAP Help — Quality Notifications, SAP S/4HANA Cloud](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d1e58be39d884a0dbf75a7526a9acbf4/f673bd534f22b44ce10000000a174cb4.html): ghi chú phân biệt quality notification Q2 với complaint against supplier trong nonconformance management.

> **Khi áp dụng:** Đối chiếu tài liệu đúng SAP S/4HANA release và edition đang triển khai, notification type đã cấu hình, giao diện người dùng, quyền, kiểm soát stock và mô hình supplier evaluation. Ví dụ số liệu, mã vật tư, batch, nhà cung cấp, PO và SLA trong bài chỉ phục vụ học tập.
