# Danh mục dịch vụ, mức ưu tiên và tuyến chuyển cấp xử lý

## 1. Mục tiêu của bàn giao vận hành

Bàn giao vận hành (operations handover) là quá trình chuyển trách nhiệm duy trì, hỗ trợ và kiểm soát hệ thống ERP từ nhóm dự án triển khai sang tổ chức vận hành thường lệ. Bàn giao không chỉ là gửi tài liệu hoặc cấp tài khoản. Đội tiếp nhận phải hiểu dịch vụ nào đang được cung cấp, ai chịu trách nhiệm, cách tiếp nhận yêu cầu, cách xử lý sự cố, mức ưu tiên, thời hạn phản hồi và tuyến chuyển cấp khi vấn đề vượt khả năng xử lý.

Danh mục dịch vụ (service catalogue) giúp người dùng và đội hỗ trợ biết họ có thể yêu cầu dịch vụ gì, cung cấp thông tin nào và kết quả sẽ được trả về ra sao. Mô hình ưu tiên giúp sắp xếp công việc theo tác động và tính khẩn cấp. Tuyến chuyển cấp (escalation path) xác định vấn đề cần được chuyển cho ai, vào thời điểm nào và kèm thông tin gì.

Trong ERP, một sự cố có thể liên quan đồng thời tới nghiệp vụ, dữ liệu, cấu hình, quyền, tích hợp, hạ tầng và nhà cung cấp. Nếu danh mục dịch vụ và tuyến xử lý không rõ, người dùng có thể gửi sai nơi, nhiều nhóm cùng điều tra, ticket bị chuyển vòng quanh hoặc một vấn đề tài chính trọng yếu bị xử lý như yêu cầu thông thường.

Trong dịch vụ ERP_IMPLEMENTATION, operations handover là bước hoàn tất chuyển từ dự án sang hỗ trợ vận hành. Nó cần gắn với runbook, monitoring, role/access, vendor support, Hypercare exit và sự chấp nhận chính thức của service owner.

### Kết quả học tập

Sau bài học, người học có thể:

- Thiết kế service catalogue cho các dịch vụ ERP và nhóm người dùng.
- Phân biệt service request, incident, problem, change, access request và data issue.
- Xác định service owner, resolver group, support hours và service boundary.
- Phân loại severity, urgency và priority dựa trên tác động thực tế.
- Thiết kế SLA, OLA và mục tiêu phản hồi/khôi phục/giải quyết.
- Xây dựng tuyến L1, L2, L3, vendor và business escalation.
- Thực hiện triage, major incident management và shift handover.
- Chuẩn bị tài liệu, knowledge, monitoring và điều kiện nhận bàn giao.

## 2. Service catalogue là gì?

Service catalogue là danh mục có cấu trúc mô tả các dịch vụ hỗ trợ và vận hành mà tổ chức cung cấp cho người dùng hoặc bộ phận nghiệp vụ. Mỗi mục dịch vụ cần giải thích rõ dịch vụ làm gì, áp dụng cho ai, điều kiện sử dụng, cách yêu cầu, thời gian xử lý và đơn vị chịu trách nhiệm.

Ví dụ các mục trong catalogue ERP:

- Hỗ trợ tạo và xử lý purchase order.
- Điều tra invoice bị payment block.
- Hỗ trợ xử lý goods receipt hoặc inventory movement.
- Cấp mới/thay đổi quyền ERP theo phê duyệt.
- Sửa lỗi master data theo quy trình kiểm soát.
- Điều tra interface message bị lỗi.
- Hỗ trợ chạy lại batch/job đã được phê duyệt.
- Khắc phục lỗi báo cáo hoặc truy cập báo cáo.
- Hỗ trợ period-end close.
- Quản lý thay đổi cấu hình và release.

Catalogue phải hướng tới người dùng. Tên dịch vụ nên mô tả kết quả hoặc nhu cầu dễ hiểu; thuật ngữ kỹ thuật và mã resolver group có thể đặt ở phần nội bộ.

## 3. Phân biệt dịch vụ, yêu cầu và sự cố

| Khái niệm | Ý nghĩa | Ví dụ ERP |
|---|---|---|
| Service | Khả năng hoặc kết quả vận hành được cung cấp | Dịch vụ xử lý giao dịch mua hàng |
| Service request | Yêu cầu chuẩn, được phê duyệt theo quy trình | Cấp role Buyer cho nhân viên mới |
| Incident | Gián đoạn hoặc suy giảm dịch vụ ngoài dự kiến | Không thể post goods receipt |
| Problem | Nguyên nhân gốc của một hoặc nhiều incident | Job interface thường xuyên timeout |
| Change | Thay đổi có kiểm soát đối với hệ thống/dịch vụ | Điều chỉnh approval workflow |
| Access request | Yêu cầu cấp, sửa hoặc thu hồi quyền | Thêm quyền xem báo cáo cho Finance |
| Data issue | Dữ liệu sai, thiếu, trùng hoặc không nhất quán | Invoice gắn nhầm supplier |
| How-to/support query | Người dùng cần hướng dẫn | Cách xử lý partial receipt |

Một incident có thể tạo problem record nếu có dấu hiệu nguyên nhân lặp lại. Một service request có thể cần change nếu vượt ngoài catalog chuẩn. Không nên phân loại theo từ ngữ người dùng sử dụng; service desk phải làm rõ bản chất và tác động.

## 4. Cấu trúc một mục service catalogue

Mỗi mục dịch vụ nên có các trường:

| Trường | Nội dung |
|---|---|
| Service ID/name | Mã và tên dịch vụ |
| Description | Mô tả kết quả được cung cấp |
| Scope | Module, quy trình, pháp nhân, site và nhóm người dùng |
| Service owner | Người chịu trách nhiệm tổng thể |
| Requester/eligibility | Ai được yêu cầu và điều kiện |
| Entry channel | Portal, service desk, hotline hoặc kênh được duyệt |
| Required information | Trường dữ liệu và bằng chứng cần gửi |
| Approval | Người/phê duyệt bắt buộc |
| Fulfilment group | Nhóm thực hiện |
| Service hours | Thời gian tiếp nhận và cung cấp |
| SLA/target | Mốc phản hồi, thực hiện hoặc khôi phục |
| Dependencies | Hệ thống, vendor, business owner liên quan |
| Output | Kết quả bàn giao cho requester |
| Exclusions | Những việc không thuộc dịch vụ |
| Escalation | Tuyến xử lý khi quá hạn hoặc vượt quyền |

### 4.1. Mô tả dịch vụ tốt

Tên “Hỗ trợ ERP” quá rộng. Tên “Yêu cầu cấp quyền xem báo cáo tồn kho theo plant” giúp người dùng hiểu đúng nhu cầu và giúp service desk chọn quy trình.

Mô tả cần trả lời:

- Dịch vụ cung cấp điều gì?
- Ai được yêu cầu?
- Cần thông tin nào?
- Có cần approval không?
- Kết quả được trả về ở đâu?
- SLA nào áp dụng?
- Khi nào cần tạo incident hoặc change riêng?

## 5. Nhóm dịch vụ ERP thường gặp

| Nhóm dịch vụ | Ví dụ mục catalogue | Nhóm xử lý thường gặp |
|---|---|---|
| Functional application support | P2P, O2C, Inventory, R2R | Functional L2, process owner |
| User/access management | Cấp, đổi, thu hồi role | IAM/security |
| Master data support | Supplier, customer, material, chart of accounts | Data steward/MDM |
| Integration support | EDI, API, WMS, bank, tax service | Integration L2/L3, vendor |
| Batch/job operations | Monitoring, restart theo runbook | Operations/application support |
| Reporting/analytics | Báo cáo, phân quyền, dữ liệu nguồn | BI/reporting support |
| Infrastructure/platform | Database, network, identity, hosting | Infrastructure L2/L3/vendor |
| Change/release management | Cấu hình, transport, deployment | Change manager/release team |
| Finance close support | Reconciliation, period-end, journal | Finance application support |
| Manufacturing/warehouse support | Production order, picking, movement | Functional support/site super user |

Danh mục cần phản ánh phạm vi hợp đồng và mô hình hỗ trợ thực tế. Không đưa một dịch vụ vào catalogue nếu chưa có owner, năng lực xử lý và tuyến escalation.

## 6. Service owner và trách nhiệm vận hành

Service owner chịu trách nhiệm về chất lượng dịch vụ từ góc độ người dùng và doanh nghiệp. Service owner có thể không trực tiếp giải quyết mọi ticket, nhưng phải bảo đảm có quy trình, nguồn lực, KPI và kế hoạch cải thiện.

Trách nhiệm thường gồm:

- Xác định phạm vi, tiêu chuẩn và mục tiêu dịch vụ.
- Phê duyệt catalogue, SLA và service boundary.
- Bảo đảm resolver group và vendor có trách nhiệm rõ.
- Theo dõi KPI, rủi ro, backlog và sự hài lòng.
- Điều phối cải tiến và xử lý vấn đề lặp lại.
- Chấp nhận bàn giao từ dự án.
- Báo cáo và escalation khi chất lượng dịch vụ suy giảm.

Process owner chịu trách nhiệm về quy trình nghiệp vụ; service owner chịu trách nhiệm về dịch vụ hỗ trợ. Hai vai trò có thể phối hợp chặt nhưng không mặc định là một.

## 7. Service boundary và dependency

Một dịch vụ ERP thường phụ thuộc nhiều thành phần. Cần mô tả:

- Phần nằm trong phạm vi đội ERP.
- Phần do đội hạ tầng hoặc nền tảng quản lý.
- Phần do nhà cung cấp phần mềm/cloud quản lý.
- Phần do business owner hoặc data owner chịu trách nhiệm.
- Phần do đối tác bên ngoài (ngân hàng, logistics, tax, EDI) quản lý.

Ví dụ, lỗi payment file có thể bắt nguồn từ dữ liệu supplier, payment configuration, integration middleware, chứng thư kết nối hoặc phản hồi từ ngân hàng. Service desk cần ghi nhận một ticket đầu mối và điều phối đúng nhóm; người dùng không nên phải tự mở nhiều ticket ở các nhà cung cấp.

Service boundary cũng phải nêu điều kiện chuyển giao. Một nhóm không được đóng ticket chỉ bằng cách ghi “không thuộc phạm vi” mà không chỉ rõ owner tiếp nhận và bảo đảm handoff.

## 8. Kênh tiếp nhận và thông tin bắt buộc

### 8.1. Kênh tiếp nhận

Có thể gồm:

- Self-service portal/service desk.
- Hotline cho Critical incident.
- Email hoặc kênh chat được quản lý và có khả năng tạo ticket.
- Monitoring alert tự động.
- Vendor support portal theo hợp đồng.

Mỗi kênh cần có quy tắc ghi nhận vào hệ thống ticket chính thức. Tin nhắn chat hoặc cuộc gọi không nên là nơi lưu duy nhất lịch sử sự cố.

### 8.2. Thông tin tối thiểu

- Người báo và thông tin liên hệ.
- Công ty/pháp nhân, site và module.
- Role và nhiệm vụ đang thực hiện.
- Thời điểm xảy ra và múi giờ.
- Transaction/document ID hoặc business key.
- Expected result và actual result.
- Số người/giao dịch bị ảnh hưởng.
- Tác động tài chính, vận hành hoặc tuân thủ.
- Screenshot/log đã che dữ liệu nhạy cảm.
- Workaround đã thử và kết quả.

Không yêu cầu người dùng gửi password, token hoặc dữ liệu cá nhân không cần thiết. Với giao dịch tiền hoặc dữ liệu nhạy cảm, sử dụng kênh bảo mật theo chính sách.

## 9. Phân loại và định tuyến ticket

### 9.1. Luồng tiếp nhận

1. Ghi nhận yêu cầu và xác nhận requester.
2. Xác định service/process/module và phạm vi.
3. Phân loại incident, request, problem, change, access, data hoặc how-to.
4. Đánh giá impact, urgency, severity và priority.
5. Kiểm tra knowledge article/runbook và hướng dẫn an toàn.
6. Giao resolver group phù hợp.
7. Theo dõi SLA và dependency.
8. Cập nhật requester, xử lý và xác nhận kết quả.
9. Đóng ticket hoặc liên kết problem/change.

### 9.2. Phân tuyến ban đầu

| Loại ticket | Tuyến ban đầu |
|---|---|
| How-to, lỗi thao tác đơn giản | Service desk L1/key user |
| Lỗi chức năng ERP | Functional application support L2 |
| Lỗi dữ liệu/master | Data steward/MDM L2 |
| Lỗi interface/API | Integration support L2 |
| Lỗi hạ tầng/database/network | Infrastructure/operations L2 |
| Defect sản phẩm hoặc lỗi sâu | Technical L3/vendor |
| Thay đổi cấu hình/phạm vi | Change/release governance |
| Quyết định nghiệp vụ/ngoại lệ policy | Process owner/business control |
| Quyền truy cập/SoD | IAM/security theo approval workflow |

### 9.3. Không định tuyến chỉ theo module

Một lỗi “không thể thanh toán” có thể thuộc AP, master data, authorization, payment interface hoặc bank response. L1 cần xác định symptom, transaction ID và trạng thái trước khi chuyển. Nếu chưa rõ, giao một incident owner điều phối điều tra liên nhóm.

## 10. Severity, urgency và priority

Ba khái niệm này cần được phân biệt:

- **Severity:** mức độ hậu quả nếu vấn đề tồn tại.
- **Urgency:** thời gian còn lại trước khi hậu quả xảy ra hoặc công việc bị chặn.
- **Priority:** thứ tự xử lý được xác định từ severity, urgency, phạm vi và các yếu tố kinh doanh.

Người báo lỗi có thể đề xuất mức ảnh hưởng nhưng service desk/incident manager cần xác minh theo tiêu chí. Chức danh cao của requester không tự động biến mọi yêu cầu thành Critical.

## 11. Ma trận impact

Impact xem xét quy mô và hậu quả:

| Mức impact | Đặc điểm | Ví dụ |
|---|---|---|
| I1 – Enterprise/Critical | Nhiều pháp nhân hoặc quy trình trọng yếu dừng; hậu quả tài chính/tuân thủ lớn | Không thể ghi nhận giao dịch bán hàng hoặc payment run toàn tập đoàn |
| I2 – High | Một pháp nhân/site hoặc quy trình chính bị gián đoạn đáng kể | Kho chính không thể post goods issue |
| I3 – Medium | Nhóm người dùng hoặc một chức năng bị ảnh hưởng, có workaround hạn chế | Một nhóm AP không thể xử lý một loại invoice |
| I4 – Low | Ảnh hưởng cá nhân hoặc chức năng phụ, không chặn hoạt động chính | Một báo cáo phụ hiển thị sai định dạng |

Đánh giá impact theo người dùng, giao dịch, giá trị, pháp nhân, thời điểm, nghĩa vụ pháp lý và khả năng workaround. Một lỗi chỉ xảy ra với một giao dịch vẫn có thể có impact cao nếu giao dịch đó là khoản thanh toán trọng yếu hoặc bút toán đóng kỳ.

## 12. Ma trận urgency

| Mức urgency | Đặc điểm | Ví dụ |
|---|---|---|
| U1 – Immediate | Hậu quả đang xảy ra hoặc sắp xảy ra; cần hành động ngay | Payment sai đang được gửi; hệ thống không thể phục vụ quy trình critical |
| U2 – High | Cần xử lý trong thời gian ngắn để tránh trễ SLA/cut-off | Invoice sắp quá hạn, interface queue tăng nhanh trước shipment |
| U3 – Normal | Có thể chờ theo lịch xử lý mà chưa gây hậu quả đáng kể | Một yêu cầu báo cáo cần xử lý trong ngày làm việc |
| U4 – Planned | Có thể lên lịch | Cải tiến giao diện hoặc yêu cầu hướng dẫn không khẩn |

Urgency cần xét deadline thực tế như payment run, shipment cut-off, period close, payroll hoặc nghĩa vụ thuế. Không chỉ dựa vào câu “gấp” trong mô tả ticket.

## 13. Ma trận priority tham khảo

Priority có thể xác định bằng ma trận Impact × Urgency:

| Impact \ Urgency | U1 Immediate | U2 High | U3 Normal | U4 Planned |
|---|---|---|---|---|
| I1 Enterprise/Critical | P1 | P1 | P2 | P3 |
| I2 High | P1 | P2 | P2 | P3 |
| I3 Medium | P2 | P2 | P3 | P4 |
| I4 Low | P3 | P3 | P4 | P4 |

Ma trận là ví dụ để thống nhất cách phân loại; doanh nghiệp phải phê duyệt ngưỡng, quy tắc override và SLA tương ứng. Một số loại rủi ro như gian lận, mất dữ liệu, vi phạm bảo mật hoặc thanh toán trùng có thể có quy tắc ưu tiên bắt buộc.

### 13.1. Priority P1

Sự cố nghiêm trọng cần điều phối ngay, thường có một hoặc nhiều đặc điểm:

- Quy trình kinh doanh thiết yếu dừng trên phạm vi lớn.
- Có rủi ro sai lệch tài chính hoặc dữ liệu nghiêm trọng.
- Có nguy cơ thanh toán sai, giao dịch trùng hoặc vi phạm kiểm soát.
- Không có workaround an toàn.
- Thời gian xử lý gắn với cut-off hoặc nghĩa vụ pháp lý ngay lập tức.

### 13.2. Priority P2

Ảnh hưởng lớn nhưng còn phạm vi giới hạn hoặc workaround có kiểm soát. Cần xử lý ưu tiên cao và theo dõi chặt.

### 13.3. Priority P3

Ảnh hưởng trung bình, có thể xử lý theo hàng đợi thông thường trong SLA đã cam kết.

### 13.4. Priority P4

Yêu cầu thấp hoặc có thể lên kế hoạch, thường không chặn hoạt động nghiệp vụ.

## 14. SLA, OLA và mục tiêu hỗ trợ

### 14.1. SLA

Service Level Agreement (SLA) là cam kết mức dịch vụ với khách hàng/người dùng hoặc đơn vị nhận dịch vụ. SLA có thể quy định:

- Thời gian tiếp nhận.
- Thời gian phản hồi đầu tiên.
- Thời gian cung cấp workaround.
- Thời gian khôi phục dịch vụ.
- Thời gian giải quyết mục tiêu.
- Tần suất cập nhật requester.
- Thời gian cung cấp dịch vụ và ngoại lệ lịch.

### 14.2. OLA

Operational Level Agreement (OLA) là thỏa thuận vận hành giữa các nhóm nội bộ để cùng đáp ứng SLA. Ví dụ service desk phải chuyển ticket tới Integration L2 trong thời hạn nội bộ để nhóm tích hợp có đủ thời gian điều tra.

### 14.3. Vendor underpinning contract

Nếu dịch vụ phụ thuộc nhà cung cấp, hợp đồng hỗ trợ với vendor cần phù hợp SLA đã cam kết với người dùng. Không thể cam kết khôi phục trong hai giờ nếu hợp đồng vendor chỉ phản hồi sau bốn giờ và không có phương án thay thế.

### 14.4. Đo SLA

Phải định nghĩa:

- Thời điểm bắt đầu/dừng đồng hồ.
- Giờ làm việc hay 24×7.
- Ngày nghỉ và timezone.
- Trạng thái Pending có dừng SLA hay không.
- Trách nhiệm cập nhật requester.
- Cách tính thời gian vendor và dependency.

Không dừng SLA chỉ vì ticket được chuyển nhóm hoặc đang chờ vendor nếu hợp đồng không cho phép.

## 15. Mô hình hỗ trợ L1, L2, L3

### 15.1. L1 – Service desk/key user

- Tiếp nhận và xác minh requester.
- Phân loại, ưu tiên và ghi đủ thông tin.
- Hướng dẫn lỗi phổ biến theo knowledge/runbook.
- Kiểm tra trạng thái dịch vụ và cảnh báo đã biết.
- Thực hiện thao tác an toàn được ủy quyền.
- Theo dõi ticket và cập nhật người dùng.
- Chuyển cấp khi vượt phạm vi hoặc SLA.

L1 không tự thay đổi dữ liệu, quyền hoặc cấu hình nếu không có quyền và quy trình được phê duyệt.

### 15.2. L2 – Functional/technical application support

- Phân tích nghiệp vụ, cấu hình và log ứng dụng.
- Kiểm tra dữ liệu, workflow, master và interface thuộc phạm vi.
- Xác định workaround có kiểm soát.
- Phối hợp process owner, data owner và integration team.
- Tái hiện lỗi và chuẩn bị evidence cho L3/vendor.
- Cập nhật knowledge sau khi xử lý.

### 15.3. L3 – Product/vendor/engineering

- Điều tra lỗi sản phẩm hoặc lỗi kỹ thuật sâu.
- Phân tích code, database, platform hoặc defect.
- Cung cấp hotfix/patch hoặc hướng dẫn khắc phục.
- Xác nhận giới hạn sản phẩm và workaround chính thức.
- Cung cấp root cause analysis khi cần.

L3 không tự quyết định thay đổi nghiệp vụ hoặc chấp nhận rủi ro của doanh nghiệp.

## 16. Tuyến escalation theo loại vấn đề

| Vấn đề | Tuyến chính | Nhóm phối hợp |
|---|---|---|
| Người dùng không biết thao tác | L1 → key user/trainer | Process owner nếu quy trình chưa rõ |
| Không thể tạo/post chứng từ | L1 → Functional L2 | Process owner, Finance/Operations |
| Sai supplier/customer/material | L1 → Data/MDM L2 | Data owner, process owner |
| Sai số dư hoặc mapping | L1 → Data/Finance L2 | Finance controller, migration/data lead |
| Interface timeout/duplicate | L1 → Integration L2 → L3/vendor | Application owner, business owner |
| User vượt quyền/SoD | L1 → IAM/Security | Security owner, Internal Control |
| Job/batch fail | L1/monitoring → Operations L2 | Application/integration owner |
| Hạ tầng/database/network | L1 → Infrastructure L2/L3/vendor | Operations manager |
| Thay đổi workflow/cấu hình | Change process | Process owner, CAB/release manager |
| Ảnh hưởng nhiều pháp nhân | Incident manager/major incident | Service owner, Steering nếu cần |

Escalation có thể theo chuyên môn, quản lý hoặc nhà cung cấp. Cần chỉ định một incident owner duy nhất điều phối và bảo đảm requester nhận cập nhật xuyên suốt.

## 17. Khi nào phải escalation?

Escalation cần được kích hoạt khi:

- P1/P2 được xác nhận.
- SLA có nguy cơ vi phạm hoặc đã vi phạm.
- Không có owner nhận xử lý.
- Vấn đề vượt kỹ năng/quyền của resolver group.
- Có rủi ro tài chính, dữ liệu, bảo mật hoặc tuân thủ.
- Một lỗi ảnh hưởng nhiều pháp nhân/module.
- Workaround có thể làm suy yếu kiểm soát.
- Issue tái diễn hoặc có dấu hiệu problem diện rộng.
- Cần quyết định nghiệp vụ hoặc chấp nhận rủi ro.
- Cần vendor hoặc executive hỗ trợ để khôi phục.

Không chờ hết SLA mới escalation nếu đã rõ vấn đề có nguy cơ nghiêm trọng.

## 18. Major incident management

### 18.1. Tiêu chí major incident

Major incident thường là sự cố có tác động lớn tới dịch vụ hoặc nhiều nhóm người dùng, cần phối hợp tập trung và quyết định nhanh. Ví dụ:

- ERP không thể phục vụ nhiều pháp nhân.
- Payment, shipment hoặc production dừng trên diện rộng.
- Sai lệch dữ liệu hoặc giao dịch trùng có khả năng lan rộng.
- Sự cố bảo mật hoặc mất dữ liệu.
- Interface trọng yếu ngừng xử lý làm tồn đọng lớn.

### 18.2. Vai trò trong major incident

- Major incident manager điều phối và giữ timeline.
- Technical lead điều tra nguyên nhân và phương án phục hồi.
- Business lead đánh giá tác động và ưu tiên quy trình.
- Communications lead phát thông tin đã được xác nhận.
- Service owner/incident commander đưa ra quyết định theo thẩm quyền.

Một người có thể kiêm nhiều vai trò trong tổ chức nhỏ, nhưng cần chỉ rõ ai đang thực hiện vai trò nào.

### 18.3. Nhịp xử lý

1. Xác nhận phạm vi và severity.
2. Kích hoạt war room và gọi đúng resolver group.
3. Bảo toàn log/evidence và tránh thao tác làm mất dấu.
4. Xác định containment/workaround an toàn.
5. Khôi phục dịch vụ và kiểm tra giao dịch trọng yếu.
6. Cập nhật người dùng theo chu kỳ.
7. Xác nhận ổn định, đóng major incident và mở problem record nếu cần.
8. Thực hiện post-incident review.

### 18.4. Truyền thông

Thông báo cần nêu ảnh hưởng, phạm vi, workaround được duyệt, thời điểm cập nhật tiếp theo và kênh liên hệ. Không suy đoán nguyên nhân hoặc đưa thời gian khôi phục chưa có căn cứ.

## 19. Workaround và kiểm soát rủi ro

Workaround giúp duy trì công việc trong lúc xử lý lỗi nhưng có thể tạo rủi ro mới. Mỗi workaround phải có:

- Người phê duyệt phù hợp với tác động.
- Phạm vi và thời hạn áp dụng.
- Hướng dẫn từng bước.
- Kiểm soát maker-checker khi cần.
- Nhật ký giao dịch thực hiện ngoài luồng chuẩn.
- Cách đối chiếu và nhập lại dữ liệu sau phục hồi.
- Owner theo dõi và điều kiện hết hiệu lực.

Không sử dụng tài khoản chung, bỏ qua approval, sửa trực tiếp database hoặc ghi nhận giao dịch ngoài sổ kiểm soát để đạt KPI khôi phục nhanh.

## 20. Handover từ dự án sang service desk

### 20.1. Những gì phải bàn giao

- Service catalogue và service owner.
- Support model, L1/L2/L3 và contact list.
- SLA, OLA và vendor contract reference.
- Runbook, SOP, knowledge article và troubleshooting guide.
- System landscape, integration map và dependency.
- Monitoring, alert, batch/job schedule và queue ownership.
- Access matrix, break-glass và quy trình cấp quyền.
- Backup/restore, disaster recovery và rollback information.
- Open issue/known error, workaround và residual risk.
- License, environment, release/change calendar.
- Training, super user và business escalation contact.

### 20.2. Điều kiện tiếp nhận

Đội vận hành cần xác nhận:

- Có quyền truy cập công cụ và môi trường cần thiết.
- Đã hiểu phạm vi và ranh giới dịch vụ.
- Đã thực hành runbook cho tình huống trọng yếu.
- Có người trực và người thay thế.
- Có vendor contact và quyền mở case.
- Biết cách ưu tiên, escalation và liên lạc.
- Có danh sách vấn đề còn mở với owner.
- Có thể thực hiện hoặc giám sát backup/restore theo trách nhiệm.

Không coi bàn giao hoàn tất chỉ vì tài liệu đã được gửi. Cần walkthrough, diễn tập hoặc xác nhận thực hành cho các nhiệm vụ trọng yếu.

## 21. Quản lý knowledge và known errors

Knowledge article cần giúp L1 hoặc người dùng tự xử lý vấn đề an toàn:

- Triệu chứng và phạm vi áp dụng.
- Điều kiện trước khi thực hiện.
- Các bước kiểm tra/khắc phục.
- Expected result.
- Cảnh báo rủi ro và hành động không được phép.
- Khi nào dừng và escalation.
- Owner, version và ngày review.

Known error record mô tả vấn đề đã biết, nguyên nhân hoặc workaround được chấp thuận. Cần liên kết với incident/problem và cập nhật khi có fix. Không biến workaround tạm thành hướng dẫn chuẩn vĩnh viễn mà không có review.

## 22. KPI cho service desk và escalation

Theo dõi:

- Ticket volume theo loại, severity, module và pháp nhân.
- First response time và SLA attainment.
- Mean time to restore/resolve (MTTR) theo định nghĩa thống nhất.
- First contact resolution.
- Reassignment/reopen rate.
- Backlog và tuổi ticket.
- P1/P2 escalation time.
- Vendor response/restore performance.
- Số issue lặp lại và problem chưa có root cause.
- User satisfaction và mức độ hoàn thành yêu cầu.

Không dùng một KPI đơn lẻ để đánh giá chất lượng. Ví dụ first contact resolution cao có thể do L1 đóng ticket quá sớm; cần xem reopen rate và phản hồi người dùng.

## 23. Bài tập vận dụng

### 23.1. Dữ kiện

Một doanh nghiệp vừa bàn giao ERP cho service desk. Trong cùng buổi sáng có các yêu cầu:

- Một user không thấy chức năng tạo PR vì thiếu role đã được manager phê duyệt.
- Kho trung tâm không post được goods issue cho mọi đơn hàng; shipment cut-off còn 45 phút.
- Một invoice bị payment block do quantity trên invoice lớn hơn GR.
- Interface gửi shipment confirmation sang hệ thống logistics timeout; chưa rõ target đã nhận message hay chưa.
- Người dùng yêu cầu thêm một bước phê duyệt PO cho toàn bộ pháp nhân.
- Báo cáo tồn kho của một user hiển thị dữ liệu plant ngoài phạm vi được cấp.

### 23.2. Yêu cầu

1. Phân loại từng trường hợp thành service request, incident, data issue, integration incident, change hoặc security incident.
2. Đánh giá impact, urgency và priority.
3. Chọn tuyến L1/L2/L3/business/security phù hợp.
4. Xác định thông tin và evidence cần thu thập.
5. Đề xuất escalation trigger và cập nhật requester.
6. Xác định trường hợp nào có thể dùng workaround và điều kiện kiểm soát.

### 23.3. Gợi ý tự đối chiếu

- Yêu cầu role đã có approval là access/service request; IAM xử lý theo workflow, kiểm tra SoD và scope trước khi cấp.
- Kho trung tâm không post goods issue trên mọi đơn với cut-off còn 45 phút là incident có impact cao và urgency cao; ưu tiên P1/P2 theo ma trận đã duyệt, kích hoạt Warehouse/Functional L2 và Operations.
- Invoice bị block do mismatch có thể là exception nghiệp vụ hợp lệ; AP support hướng dẫn kiểm tra PO/GR/invoice và chuyển owner sửa nguồn. Không bỏ payment block chỉ để hoàn tất thanh toán.
- Shipment confirmation timeout là integration incident; cần correlation ID, business key và kiểm tra target status trước retry để tránh gửi trùng.
- Thêm approval step cho toàn pháp nhân là change request, cần process owner, impact assessment và change governance; không xử lý như incident.
- User thấy dữ liệu plant ngoài phạm vi là security incident/access control issue, cần IAM/Security escalation và bảo toàn audit evidence.
- Workaround chỉ được dùng khi process/control owner phê duyệt, có log và bước đối chiếu sau phục hồi. Không dùng account khác hoặc chia sẻ credential.

## 24. Checklist bàn giao danh mục dịch vụ và escalation

- [ ] Service catalogue bao phủ các dịch vụ ERP đang vận hành.
- [ ] Mỗi dịch vụ có owner, scope, requester, entry channel và output.
- [ ] Service boundary và dependency đã được mô tả.
- [ ] Request, incident, problem, change, access và data issue được phân loại rõ.
- [ ] Thông tin bắt buộc khi tạo ticket đã thống nhất.
- [ ] Resolver group L1/L2/L3 và vendor contact đã được xác nhận.
- [ ] Impact, urgency và priority matrix được phê duyệt.
- [ ] SLA, OLA, support hours và cách tính đồng hồ rõ.
- [ ] Escalation trigger và major incident process được diễn tập.
- [ ] Workaround có phê duyệt, log và thời hạn.
- [ ] Handover có runbook, knowledge, monitoring và access.
- [ ] Open issue và known error có owner, severity và next action.
- [ ] Service desk đã thực hành định tuyến tình huống.
- [ ] Có cơ chế shift handover và truyền thông requester.
- [ ] Service owner chấp nhận catalogue và support model.

## 25. Ghi nhớ

Danh mục dịch vụ giúp người dùng biết họ có thể yêu cầu gì và đội hỗ trợ biết trách nhiệm của mình. Mỗi mục dịch vụ cần scope, owner, đầu vào, approval, SLA, output và escalation. Ticket cần được phân loại đúng để chuyển tới nhóm phù hợp; severity phản ánh hậu quả, urgency phản ánh thời gian, priority quyết định thứ tự xử lý.

Tuyến L1/L2/L3, vendor và business owner phải có ranh giới và cách bàn giao rõ. P1/P2, rủi ro tài chính, dữ liệu, bảo mật hoặc quy trình trọng yếu cần escalation sớm. Workaround phải được phê duyệt và kiểm soát. Bàn giao chỉ hoàn tất khi service desk hiểu catalogue, có công cụ và quyền cần thiết, thực hành runbook, nắm SLA/OLA và nhận trách nhiệm với các vấn đề còn mở. Khi đó tổ chức mới có thể duy trì ERP ổn định sau khi nhóm triển khai rút khỏi vận hành hằng ngày.
