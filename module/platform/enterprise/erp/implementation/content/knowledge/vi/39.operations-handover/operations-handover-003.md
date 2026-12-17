# Bàn giao runbook, sơ đồ tích hợp và cấu hình quan trọng

## 1. Mục tiêu bàn giao vận hành ERP

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (fit–gap) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Sau khi dự án triển khai hoàn tất, trách nhiệm duy trì hệ thống cần được chuyển giao có kiểm soát cho đội vận hành và các chủ quy trình.

**Bàn giao vận hành (operations handover)** là quá trình chuyển giao kiến thức, tài liệu, cấu hình, quyền truy cập, trách nhiệm hỗ trợ, công cụ giám sát và quy trình xử lý từ đội dự án/đối tác triển khai sang đội chịu trách nhiệm vận hành lâu dài. Bàn giao hoàn tất khi bên nhận có thể giám sát, xử lý công việc thường ngày, phản ứng với sự cố, thực hiện thay đổi được phép và khôi phục dịch vụ theo các quy trình đã được phê duyệt.

Ba nhóm tài liệu trọng tâm của bài:

- **Runbook:** hướng dẫn thực hiện và kiểm chứng một tác vụ vận hành hoặc xử lý một tình huống cụ thể.
- **Sơ đồ tích hợp:** mô tả hệ thống, luồng dữ liệu, giao thức, phụ thuộc, trạng thái và điểm kiểm soát giữa ERP với hệ thống liên quan.
- **Cấu hình quan trọng:** tập hợp cấu hình có ảnh hưởng đến hành vi hệ thống, tích hợp, bảo mật, lịch xử lý và dữ liệu; có owner, phiên bản, nguồn chuẩn và quy trình thay đổi.

Các tài liệu này phải được bàn giao cùng với quyền truy cập phù hợp, lịch vận hành, danh mục dịch vụ, thông tin hỗ trợ, bằng chứng kiểm thử và hồ sơ rủi ro còn lại. Một thư mục chứa nhiều file nhưng không có người nhận trách nhiệm, không biết bản nào hiện hành hoặc không thể thực hiện theo hướng dẫn thì chưa phải bàn giao vận hành.

**Nguyên tắc:** Bên bàn giao phải chứng minh tài liệu đúng với cấu hình và phiên bản đã nghiệm thu; bên nhận phải thực hành và xác nhận có thể sử dụng tài liệu để vận hành. Không bàn giao mật khẩu hoặc secret bằng cách ghi trực tiếp vào runbook, sơ đồ hay bảng cấu hình.

## 2. Phạm vi và kết quả cần bàn giao

### 2.1. Phạm vi dịch vụ ERP

Trước khi chuẩn bị hồ sơ, xác định chính xác dịch vụ được bàn giao:

- Pháp nhân, đơn vị, nhà máy, kho và địa điểm sử dụng.
- Module và quy trình nghiệp vụ trong phạm vi.
- Môi trường production và các môi trường hỗ trợ.
- Hệ thống tích hợp, đối tác và dịch vụ bên ngoài.
- Batch, scheduler, báo cáo và tác vụ cuối ngày/cuối kỳ.
- Customization, extension, workflow và thành phần dùng chung.
- Nhóm người dùng, vai trò hỗ trợ và thời gian hỗ trợ.
- Những thành phần nằm ngoài phạm vi và owner tương ứng.

Không giả định toàn bộ ERP do một đội duy nhất vận hành. Có thể có đội ứng dụng, database, hạ tầng, middleware, bảo mật, dữ liệu, Finance, kho, nhà cung cấp phần mềm và đối tác tích hợp cùng tham gia.

### 2.2. Các nhóm đầu ra

| Nhóm bàn giao | Nội dung tối thiểu |
|---|---|
| Service overview | Phạm vi dịch vụ, kiến trúc, owner, giờ hỗ trợ và phụ thuộc. |
| Runbooks | Vận hành thường ngày, batch, interface, incident, backup/restore và recovery. |
| Integration documentation | Sơ đồ, interface inventory, mapping, contract, retry và reconciliation. |
| Configuration baseline | Cấu hình quan trọng, phiên bản, owner, nguồn chuẩn và lịch sử thay đổi. |
| Access and security | Role matrix, quy trình cấp/thu hồi quyền, SoD và tài khoản khẩn cấp. |
| Monitoring and alerting | Dashboard, ngưỡng, cảnh báo, người nhận và hành động. |
| Job and calendar | Lịch batch, dependency, cut-off, business date và lịch đóng kỳ. |
| Data operations | Đối soát, chất lượng dữ liệu, correction và retention. |
| Continuity and recovery | Backup, restore, RTO/RPO, DR và rollback. |
| Support model | Service desk, escalation, vendor support và on-call. |
| Known issues and risks | Defect còn mở, workaround, giới hạn và kế hoạch xử lý. |
| Knowledge transfer | Phiên hướng dẫn, thực hành, recording được phép và xác nhận năng lực. |
| Acceptance records | Checklist, biên bản, owner ký và ngày hiệu lực chuyển trách nhiệm. |

### 2.3. Phân biệt tài liệu dự án và tài liệu vận hành

Tài liệu dự án giải thích thiết kế, quyết định và kết quả triển khai. Tài liệu vận hành cần trả lời người trực phải làm gì khi một điều kiện xảy ra, kiểm tra ở đâu, kết quả đúng là gì, khi nào dừng và gọi ai.

Có thể tái sử dụng tài liệu thiết kế, test case hoặc biên bản nghiệm thu, nhưng cần chuyển hóa thành hướng dẫn vận hành. Ví dụ, test case “WMS gửi Goods Receipt thành công” cần được bổ sung thành runbook theo dõi queue, xác định message bị kẹt, kiểm tra material document và reconciliation khi không có ACK.

## 3. Mô hình trách nhiệm sau bàn giao

### 3.1. Các vai trò chính

| Vai trò | Trách nhiệm vận hành |
|---|---|
| Business/process owner | Chịu trách nhiệm quy trình nghiệp vụ, ưu tiên và chấp nhận tác động. |
| Service owner | Chịu trách nhiệm chất lượng dịch vụ ERP đầu-cuối và phối hợp các đội. |
| Application support | Theo dõi ứng dụng, cấu hình, lỗi chức năng và hỗ trợ người dùng. |
| Functional support/key user | Hướng dẫn quy trình, dữ liệu và xử lý ngoại lệ nghiệp vụ. |
| Integration/middleware support | Theo dõi API, message, queue, file, mapping và kết nối. |
| DBA/data platform | Vận hành database, backup, performance và phục hồi dữ liệu. |
| Infrastructure/cloud/network | Vận hành compute, storage, network, DNS và nền tảng. |
| Security/IAM | Quản lý danh tính, quyền, privileged access, chứng thư và kiểm soát. |
| Operations/SRE | Monitoring, incident response, automation, runbook và reliability. |
| Service desk | Tiếp nhận yêu cầu, phân loại, cập nhật người dùng và chuyển cấp. |
| Vendor/implementation partner | Hỗ trợ theo hợp đồng, xử lý lỗi sản phẩm và tư vấn chuyên sâu. |
| Change/release manager | Điều phối thay đổi, lịch phát hành, phê duyệt và rollback. |

Một người có thể đảm nhiệm nhiều vai trò ở tổ chức nhỏ, nhưng trách nhiệm và quyền phê duyệt phải được xác định rõ. Với thao tác có rủi ro cao, cần phân tách người yêu cầu, người thực hiện và người phê duyệt theo chính sách.

### 3.2. RACI cho hoạt động vận hành

| Hoạt động | Service owner | Application/Integration | Operations/Infra | Business owner | Security/DBA |
|---|---|---|---|---|---|
| Theo dõi dịch vụ hằng ngày | A | R | R | I | C |
| Xử lý lỗi nghiệp vụ | C | R | C | A | C |
| Xử lý lỗi interface | A | R | C | C | C |
| Backup/restore | A | C | R | I | R/C |
| Cấp quyền nghiệp vụ | C | R/C | I | A | R/C |
| Thay đổi cấu hình | A | R | C | C | C |
| Đóng kỳ tài chính | I | C | C | A/R | C |
| DR exercise | A | C | R | C | R/C |

RACI là khung tham chiếu. Cần điều chỉnh theo hợp đồng, mô hình tổ chức và ma trận thẩm quyền. Mỗi hoạt động cần một A (Accountable) rõ ràng; không để trách nhiệm bị chia đều đến mức không ai có quyền quyết định.

### 3.3. Xác định ranh giới hỗ trợ

Với mỗi dịch vụ hoặc thành phần, ghi:

- Đội tiếp nhận cấp 1, cấp 2 và cấp 3.
- Điều kiện chuyển từ cấp này sang cấp khác.
- Thời gian hỗ trợ và lịch trực.
- Ai có quyền dừng job/interface hoặc mở lại dịch vụ.
- Ai có quyền sửa cấu hình, dữ liệu hoặc role.
- Nhà cung cấp nào hỗ trợ sản phẩm, middleware hoặc hạ tầng.
- Hợp đồng/SLA nào áp dụng và cách mở ticket vendor.

Không ghi chung “liên hệ IT” mà thiếu kênh, owner, mức ưu tiên và thông tin cần gửi.

## 4. Quy trình chuyển giao từ dự án sang vận hành

### 4.1. Các giai đoạn

1. **Prepare:** thống nhất phạm vi, owner, danh sách deliverable và tiêu chí bàn giao.
2. **Document:** hoàn thiện runbook, sơ đồ, baseline, inventory và hồ sơ hỗ trợ.
3. **Review:** bên nhận rà soát độ chính xác, phiên bản, quyền và khoảng trống.
4. **Knowledge transfer:** đội dự án hướng dẫn, demo và giải thích quyết định thiết kế.
5. **Shadow:** đội vận hành quan sát đội dự án thực hiện tác vụ.
6. **Reverse shadow:** đội vận hành tự thực hiện, đội dự án quan sát và hỗ trợ.
7. **Acceptance:** thực hành đạt tiêu chí, rủi ro được chấp nhận và trách nhiệm được ký.
8. **Hypercare transition:** xác định thời gian hỗ trợ tăng cường và cách escalation.
9. **Steady state:** vận hành theo mô hình hỗ trợ thường lệ.

### 4.2. Sơ đồ quy trình bàn giao

~~~~mermaid
flowchart TD
    A[Chốt phạm vi và owner] --> B[Lập danh mục deliverable]
    B --> C[Hoàn thiện runbook, sơ đồ, config baseline]
    C --> D[Operations review]
    D --> E{Tài liệu đủ và đúng?}
    E -- Không --> C
    E -- Có --> F[Knowledge transfer và demo]
    F --> G[Shadow: quan sát đội dự án]
    G --> H[Reverse shadow: vận hành tự thực hiện]
    H --> I{Đạt tiêu chí?}
    I -- Không --> J[Khắc phục khoảng trống và đào tạo lại]
    J --> F
    I -- Có --> K[Sign-off và chuyển trách nhiệm]
    K --> L[Hypercare transition]
    L --> M[Steady-state operations]
~~~~

### 4.3. Không chuyển giao chỉ bằng việc gửi file

Bên nhận cần có cơ hội:

- Tìm đúng bản tài liệu hiện hành.
- Thực hiện các bước trong runbook.
- Truy cập dashboard/log theo quyền được cấp.
- Xác định owner của một interface hoặc job.
- Xử lý một tình huống giả lập hoặc môi trường thử.
- Gọi đúng cấp hỗ trợ và tạo ticket đủ thông tin.
- Thực hiện kiểm tra sau tác vụ và lưu bằng chứng.

Nếu đội vận hành chỉ được xem demo mà chưa tự thực hiện, phải ghi nhận đây là khoảng trống năng lực và có kế hoạch reverse shadow.

## 5. Thiết kế runbook vận hành

### 5.1. Runbook là gì?

Runbook là hướng dẫn có thể thực hiện lặp lại để kiểm tra, vận hành hoặc phục hồi một dịch vụ/tác vụ. Runbook tốt phải đủ cụ thể để người trực có năng lực phù hợp thực hiện mà không phải đoán bước tiếp theo.

Runbook có thể dành cho:

- Kiểm tra sức khỏe ERP và các service phụ thuộc.
- Mở/đóng ca, batch hoặc tác vụ cuối ngày.
- Theo dõi và xử lý interface.
- Xử lý queue backlog, dead-letter và message lỗi.
- Kiểm tra job thất bại và restart từ checkpoint.
- Backup, restore và DR.
- Cấp/thu hồi quyền theo workflow.
- Gia hạn certificate hoặc credential qua vault.
- Đối soát dữ liệu sau migration hoặc correction.
- Xử lý sự cố hiệu năng và dung lượng.

### 5.2. Cấu trúc chuẩn của runbook

| Thành phần | Nội dung |
|---|---|
| Runbook ID/title | Mã duy nhất và tên tác vụ. |
| Service/component | Dịch vụ, module, interface hoặc job liên quan. |
| Purpose | Mục tiêu và kết quả mong đợi. |
| Trigger | Khi nào cần chạy runbook. |
| Owner/executor | Người chịu trách nhiệm và người thực hiện. |
| Preconditions | Quyền, trạng thái, dependency, cửa sổ và phê duyệt. |
| Inputs | ID, tham số, ngày nghiệp vụ, run ID và dữ liệu cần có. |
| Steps | Các bước thực hiện theo thứ tự. |
| Expected result | Kết quả/trạng thái đúng sau từng bước. |
| Verification | Cách kiểm tra độc lập và bằng chứng cần lưu. |
| Stop conditions | Điều kiện phải dừng, không tiếp tục tự xử lý. |
| Rollback/recovery | Cách phục hồi hoặc chuyển sang phương án an toàn. |
| Escalation | Khi nào chuyển cấp và gửi thông tin gì. |
| References | Sơ đồ, ticket, change ID, cấu hình và tài liệu liên quan. |
| Version/review date | Phiên bản, ngày hiệu lực và ngày rà soát tiếp theo. |

### 5.3. Viết bước có thể thực hiện và kiểm chứng

Mỗi bước nên nêu:

- Vai trò nào thực hiện.
- Truy cập công cụ hoặc màn hình nào.
- Kiểm tra trường/ID nào.
- Thực hiện thao tác gì và trong điều kiện nào.
- Kết quả mong đợi là gì.
- Bằng chứng nào phải lưu.
- Khi nào không được tiếp tục.

Ví dụ không đủ rõ: “Kiểm tra interface và chạy lại nếu lỗi.”

Ví dụ rõ hơn: “Tra cứu interface ID và message ID trong dashboard; xác nhận message chưa được ghi nhận ở ERP bằng business key; kiểm tra reason code và trạng thái consumer; chỉ replay khi integration owner xác nhận idempotency và không có target document đã commit. Nếu trạng thái target chưa xác định, giữ message và chuyển cấp, không gửi lại.”

### 5.4. Phân loại runbook

| Loại | Ví dụ | Chu kỳ |
|---|---|---|
| Routine | Kiểm tra dashboard, dung lượng, queue và job. | Theo ca/ngày/tuần. |
| Scheduled | Chạy batch, close checklist, reconciliation. | Theo lịch nghiệp vụ. |
| Event-driven | Xử lý alert, failed job, certificate warning. | Khi có trigger. |
| Recovery | Restart, restore, failover và DR. | Khi có sự cố/diễn tập. |
| Change | Deploy, cấu hình, role hoặc certificate rotation. | Theo change approval. |
| Audit/control | Access review, evidence retention và kiểm tra SoD. | Theo kỳ/chính sách. |

### 5.5. Kiểm soát an toàn trong runbook

- Không nhúng mật khẩu, token, private key hoặc secret vào nội dung.
- Dùng tham chiếu tới vault/secret manager và quy trình cấp quyền.
- Ghi rõ thao tác có tác động dữ liệu hoặc tài chính cần phê duyệt.
- Nêu điều kiện dừng nếu không xác định được trạng thái giao dịch.
- Không hướng dẫn sửa trực tiếp database nếu không có phương pháp được hỗ trợ và phê duyệt.
- Có bước xác minh sau thao tác và cách ghi ticket/change record.
- Ghi rõ môi trường: production, staging, test hay DR.

## 6. Runbook cho hoạt động thường ngày

### 6.1. Kiểm tra sức khỏe dịch vụ

Checklist đầu ca/ngày có thể gồm:

- Trạng thái ứng dụng, service và node.
- Kết nối database, middleware và hệ thống bên ngoài.
- Dashboard error rate, latency và resource utilization.
- Queue depth, oldest message age và dead-letter.
- Job scheduler và batch đã chạy/đang chờ/thất bại.
- Dung lượng storage, database log và file interface.
- Certificate/credential sắp hết hạn.
- Ticket/incident nghiêm trọng còn mở.
- Trạng thái backup gần nhất.

Ngưỡng cụ thể phải lấy từ SLA, NFR và baseline được phê duyệt. Không tự đặt một giá trị chung cho mọi ERP hoặc mọi môi trường.

### 6.2. Kiểm tra batch và scheduler

Runbook cần chỉ rõ:

- Job name, job ID và lịch dự kiến.
- Business date, timezone và pháp nhân.
- Predecessor/successor.
- Thời gian bắt đầu/kết thúc dự kiến.
- Số record/amount và trạng thái.
- Cách xác định job đã commit hay chưa.
- Điều kiện restart, rerun hoặc skip.
- Người phê duyệt khi chạy lại tác vụ tài chính.

Không restart job chỉ vì trạng thái hiển thị Failed. Trước tiên phải xác định job đã ghi dữ liệu một phần, đã commit hay đã gửi message downstream.

### 6.3. Kiểm tra đóng ngày/đóng kỳ

Checklist có thể gồm:

- Giao dịch trước cut-off đã được xử lý hoặc phân loại.
- Interface nguồn đã hoàn tất hoặc backlog được kiểm soát.
- Inventory movement và valuation đạt điều kiện.
- AR/AP/subledger posting hoàn tất.
- Bank reconciliation và intercompany được xử lý.
- GL reconciliation và báo cáo kiểm soát đạt.
- Ngoại lệ có owner, lý do và phê duyệt.
- Chỉ người có thẩm quyền mới được đóng/mở kỳ.

Thứ tự job và điều kiện đóng phải theo calendar của doanh nghiệp. Không dùng checklist chung để thay chính sách kế toán hoặc phê duyệt của Finance.

## 7. Bàn giao sơ đồ tích hợp

### 7.1. Mục đích của sơ đồ

Sơ đồ tích hợp giúp đội vận hành hiểu dữ liệu đi từ đâu đến đâu, thành phần nào xử lý, phụ thuộc nào có thể gây gián đoạn và cần kiểm tra ở đâu khi lỗi. Sơ đồ phải đủ rõ để truy vết một giao dịch từ hệ thống nguồn đến chứng từ ERP và kết quả downstream.

### 7.2. Các mức sơ đồ nên có

| Sơ đồ | Nội dung |
|---|---|
| Context diagram | ERP và các hệ thống/đối tác xung quanh, ranh giới dịch vụ. |
| Integration landscape | Danh sách hệ thống, middleware, API gateway, broker, file transfer. |
| Data flow | Producer, consumer, hướng dữ liệu, trigger và đầu ra. |
| Sequence diagram | Trình tự request/response, ACK, retry và callback. |
| Deployment/network view | Vùng mạng, endpoint logic, trust boundary và dependency hạ tầng. |
| Operational dependency | Queue, job, certificate, database, scheduler và service cần có. |

Không cần một sơ đồ duy nhất chứa mọi chi tiết. Nên có sơ đồ tổng quan để định hướng và sơ đồ chi tiết cho interface quan trọng.

### 7.3. Thông tin tối thiểu trên sơ đồ

- Tên và ID hệ thống nguồn/đích.
- Owner kỹ thuật và owner nghiệp vụ.
- Hướng dữ liệu và trigger.
- Pattern: synchronous API, asynchronous message, file, batch hoặc CDC.
- Thành phần trung gian.
- Tên interface/contract và schema version.
- Business key/correlation ID.
- Trạng thái ACK/accept/reject/processed.
- Retry, timeout, ordering và dead-letter.
- Lịch chạy, cut-off và dependency.
- Cách reconciliation và báo cáo lỗi.
- Trust boundary và loại xác thực ở mức khái quát.

Sơ đồ không ghi secret, private key, token hoặc thông tin xác thực. Endpoint nội bộ nhạy cảm chỉ được đưa vào tài liệu có phân loại và quyền truy cập phù hợp.

### 7.4. Ví dụ luồng WMS – ERP

~~~~mermaid
flowchart LR
    A[WMS: xác nhận nhận hàng] --> B[Integration layer / message broker]
    B --> C[ERP: validate PO, material, plant, UOM]
    C --> D{Business validation}
    D -- Hợp lệ --> E[ERP tạo Goods Receipt]
    D -- Không hợp lệ --> F[Reject / quarantine]
    E --> G[Business ACK và material document ID]
    G --> H[WMS cập nhật trạng thái]
    F --> I[Exception queue và owner xử lý]
    E --> J[Inventory / valuation / AP]
    J --> K[Reconciliation]
~~~~

Sơ đồ là ví dụ logic, không phải mô tả một nền tảng cụ thể. Khi bàn giao, phải thay bằng tên hệ thống, interface ID, luồng và trạng thái đã triển khai thực tế.

### 7.5. Sequence và trạng thái message

Với interface bất đồng bộ, sơ đồ chi tiết nên thể hiện:

1. Producer tạo event và business key.
2. Middleware nhận message và trả technical ACK.
3. Consumer validate schema và nghiệp vụ.
4. ERP commit transaction hoặc trả reject.
5. Consumer phát business ACK có target reference.
6. Producer cập nhật trạng thái.
7. Reconciliation phát hiện message thiếu kết quả hoặc lệch số lượng.

Phải phân biệt technical ACK với business acceptance. Nếu consumer đã commit nhưng ACK bị mất, retry cần idempotent và phải tra cứu target trước khi tạo giao dịch mới.

## 8. Interface inventory và hợp đồng tích hợp

### 8.1. Danh mục interface

Mỗi interface cần một dòng quản trị có:

- Interface ID/name.
- Business process và mục đích.
- Source/producer và target/consumer.
- Technical/business owner hai phía.
- Pattern và middleware.
- Schema/contract version.
- Business key, correlation ID và mapping reference.
- Tần suất, volume, peak và SLA.
- Timeout, retry, ordering và idempotency.
- Authentication/encryption ở mức mô tả.
- Monitoring, alert và log location.
- Reconciliation/control total.
- Error handling/dead-letter.
- Dependency và lịch thay đổi.
- Runbook ID và vendor support.

### 8.2. Interface contract

Hợp đồng tích hợp cần định nghĩa:

- Schema, kiểu dữ liệu, trường bắt buộc và versioning.
- Mã hóa, đơn vị tính, tiền tệ và timezone.
- Business key và quy tắc uniqueness.
- Điều kiện validate và reason code.
- Trạng thái gửi/nhận/xử lý.
- SLA, timeout và giới hạn tốc độ.
- Retry/backoff và idempotency.
- Thứ tự message và xử lý event đến muộn.
- Cách thay đổi schema tương thích ngược.
- Cách đối chiếu và xử lý ngoại lệ.

Không chỉ bàn giao sơ đồ mà thiếu contract. Khi interface thay đổi, đội vận hành cần biết thay đổi có tương thích với producer/consumer hiện tại không và ai phê duyệt.

### 8.3. Sổ tay vận hành interface

Với mỗi interface quan trọng, runbook nên chỉ ra:

- Dashboard và bộ lọc theo interface ID.
- Cách tra message ID, business key và target document.
- Cách phân biệt queued, received, accepted, processed và rejected.
- Cách kiểm tra consumer lag và oldest message.
- Điều kiện pause/resume.
- Điều kiện replay và người phê duyệt.
- Cách kiểm tra duplicate và reconciliation.
- Escalation khi lỗi ở hệ thống đối tác.

## 9. Bàn giao cấu hình quan trọng

### 9.1. Cấu hình là gì?

Cấu hình quan trọng là các tham số điều khiển hành vi, phạm vi, bảo mật hoặc lịch xử lý của ERP và thành phần phụ thuộc. Ví dụ:

- Company code, plant, storage location và organizational assignment.
- Workflow, approval limit và routing rule.
- Role, authorization, SoD và privileged access.
- Master data validation, number range và status profile.
- Tax, currency, UOM và account determination.
- API endpoint logic, schema version và mapping.
- Queue/topic, consumer group và retry policy.
- Batch schedule, timezone và dependency.
- Logging, monitoring, alert và retention.
- Backup policy, restore point và DR configuration.
- Customization, extension, feature flag và parameter.

Không phải mọi giá trị cấu hình đều cần phổ biến cho mọi người. Một số thông tin có thể nhạy cảm và phải lưu trong kho cấu hình có phân quyền.

### 9.2. Configuration register

| Trường | Nội dung |
|---|---|
| Config ID/name | Mã và tên tham số/nhóm cấu hình. |
| Component | ERP module, middleware, database, scheduler hoặc hạ tầng. |
| Environment | DEV, TEST, UAT, PRE-PROD, PROD hoặc DR. |
| Current value/reference | Giá trị hoặc tham chiếu đến kho cấu hình được bảo vệ. |
| Purpose/impact | Chức năng và tác động nếu sai. |
| Owner | Người chịu trách nhiệm nội dung. |
| Source of truth | Repository/configuration management chính thức. |
| Version/change ID | Phiên bản và lịch sử thay đổi. |
| Approval | Người phê duyệt và ngày hiệu lực. |
| Dependency | Thành phần hoặc quy trình phụ thuộc. |
| Verification | Cách xác nhận cấu hình đang áp dụng đúng. |
| Classification | Mức nhạy cảm và quyền truy cập. |

### 9.3. Baseline theo môi trường

Ghi rõ cấu hình giữa các môi trường khác nhau ở đâu và vì sao:

- Endpoint/URL theo môi trường.
- Client/tenant/company scope.
- Queue/topic và consumer group.
- Scheduler/job calendar.
- Role/permission.
- Feature flag.
- Timeout/retry/rate limit.
- Logging/monitoring.
- Certificate reference và secret reference.

Không sao chép nguyên cấu hình DEV sang PROD mà không kiểm tra endpoint, quyền, dữ liệu và giới hạn. Cần xác định giá trị nào được promote, giá trị nào phải được cấp riêng theo môi trường.

### 9.4. Cấu hình và secret

Phân biệt:

- **Configuration:** tham số vận hành không phải bí mật, ví dụ timeout, batch window, tên queue hoặc feature flag.
- **Secret/credential:** mật khẩu, token, private key, client secret, connection string có credential.
- **Certificate/key material:** chứng thư và khóa cần quy trình lưu, gia hạn và thu hồi riêng.

Runbook chỉ tham chiếu vị trí secret manager/vault và cách yêu cầu quyền. Không ghi giá trị secret vào Markdown, sơ đồ, ticket, email hoặc bảng cấu hình dùng chung.

### 9.5. Configuration drift

Configuration drift xảy ra khi cấu hình production khác baseline được phê duyệt do thay đổi thủ công, hotfix, emergency change hoặc đồng bộ không đầy đủ.

Để kiểm soát:

- Lưu baseline và version.
- Ghi change ID cho mỗi thay đổi.
- So sánh định kỳ với cấu hình đang chạy.
- Cảnh báo thay đổi ngoài quy trình.
- Xác định owner và phê duyệt trước khi sửa lại.
- Kiểm tra dependency sau khi reconcile.

Không tự động ghi đè cấu hình production về baseline nếu chưa xác định lý do drift và tác động của việc khôi phục.

## 10. Quản lý thay đổi cấu hình và release

### 10.1. Quy trình thay đổi

1. Tạo change request với lý do và phạm vi.
2. Xác định cấu hình, service và dependency bị ảnh hưởng.
3. Đánh giá rủi ro nghiệp vụ, dữ liệu, bảo mật và vận hành.
4. Xác định giá trị trước/sau và cách kiểm tra.
5. Phê duyệt theo change authority.
6. Thử trên môi trường phù hợp.
7. Lập deployment/rollback plan.
8. Triển khai theo cửa sổ được duyệt.
9. Verify cấu hình và kiểm tra giao dịch liên quan.
10. Cập nhật register, sơ đồ, runbook và thông báo.

### 10.2. Thay đổi khẩn cấp

Emergency change cần có lý do, người phê duyệt, artifact/config version, test evidence, rollback và hậu kiểm. Nếu phải rút gọn bước trước triển khai, ghi rõ kiểm soát thay thế và thời hạn hoàn tất hậu kiểm.

### 10.3. Đồng bộ tài liệu

Khi thay endpoint, schema, queue, role, workflow hoặc lịch job, đánh giá tài liệu bị ảnh hưởng:

- Integration diagram/interface inventory.
- Runbook và escalation.
- Configuration register.
- Monitoring dashboard/alert.
- Access matrix và SoD.
- Training/job aid.
- Backup/DR hoặc continuity plan.

Không chỉ cập nhật file cấu hình mà quên runbook, sơ đồ và người trực.

## 11. Monitoring, alert và dashboard vận hành

### 11.1. Nguyên tắc giám sát

Monitoring phải kết hợp:

- Technical health: service, node, database, network và middleware.
- Application health: error, latency, resource và job.
- Integration health: queue, message, API, file và consumer.
- Business health: chứng từ, số lượng, giá trị, trạng thái và reconciliation.

Một service xanh không đảm bảo quy trình nghiệp vụ thành công. Ví dụ API vẫn phản hồi nhưng message không được consumer xử lý hoặc posting bị giữ.

### 11.2. Alert catalog

Mỗi alert cần có:

- Alert ID/name và điều kiện kích hoạt.
- Severity và ngưỡng.
- Hệ thống/đối tượng bị ảnh hưởng.
- Người/đội nhận cảnh báo.
- Runbook liên quan.
- Hành động ban đầu.
- Điều kiện escalation/clear.
- Cách ghi nhận ticket và evidence.

Ngưỡng phải dựa trên SLA, baseline và đặc điểm workload. Tránh cảnh báo quá nhạy gây nhiễu hoặc ngưỡng quá rộng khiến lỗi được phát hiện muộn.

### 11.3. Dashboard tối thiểu

| Dashboard | Chỉ số chính |
|---|---|
| ERP service health | Availability, response time, error rate, node/database health. |
| Interface operations | Message count, queue age, consumer lag, retry, reject, dead-letter. |
| Batch operations | Job status, duration, start delay, throughput, dependency. |
| Business operations | Chứng từ pending/blocked, đối soát, variance và backlog. |
| Security/access | Login failure, privileged activity, access review và certificate expiry. |
| Backup/recovery | Backup status, last successful restore test, RTO/RPO exercise. |

Dashboard phải chỉ ra dữ liệu được cập nhật lúc nào, timezone nào, nguồn nào và ai chịu trách nhiệm xử lý cảnh báo.

## 12. Job calendar và lịch vận hành

### 12.1. Job inventory

Mỗi job/batch cần:

- Job ID/name và mục đích.
- Owner nghiệp vụ/kỹ thuật.
- Lịch chạy và timezone.
- Business date/cut-off.
- Predecessor/successor.
- Input/output và volume dự kiến.
- SLA/thời gian hoàn tất.
- Điều kiện restart/rerun.
- Log, alert và runbook.
- Tác động nếu trễ hoặc thất bại.

### 12.2. Dependency và lịch đóng kỳ

Sơ đồ job cần cho thấy:

- Job nào phải hoàn tất trước.
- Job nào được chạy song song.
- Tài nguyên hoặc bảng dữ liệu dùng chung.
- Điều kiện bắt đầu và điều kiện hoàn tất.
- Các bước cần phê duyệt thủ công.
- Điểm reconciliation và close gate.

Không restart successor nếu predecessor chưa đạt điều kiện. Khi một job thất bại sau khi đã commit một phần, phải xác định checkpoint và trạng thái dữ liệu trước khi chạy lại.

### 12.3. Calendar theo pháp nhân

Với ERP nhiều pháp nhân:

- Business date có thể khác ngày hệ thống.
- Múi giờ và lịch nghỉ có thể khác.
- Kỳ kế toán và ngày đóng có thể khác.
- Một job tổng hợp có thể phải chờ nhiều pháp nhân.

Ghi rõ timezone trong scheduler, dashboard và runbook. Không dùng thời gian máy chủ làm business date nếu nền tảng phục vụ nhiều múi giờ.

## 13. Bàn giao vận hành dữ liệu và đối soát

### 13.1. Data ownership

Mỗi miền dữ liệu cần owner:

- Customer/vendor.
- Material/service và UOM.
- Chart of accounts, cost center và profit center.
- Inventory, batch/serial và location.
- Asset.
- Employee/payroll.
- Bank/payment.
- Tax và master data pháp nhân.

Data owner chịu trách nhiệm định nghĩa, chất lượng và quyền thay đổi; data steward vận hành quy trình tạo/sửa, validation và theo dõi chất lượng.

### 13.2. Quy trình đối soát thường kỳ

Runbook reconciliation cần nêu:

- Nguồn và đích.
- Kỳ/ngày và phạm vi dữ liệu.
- Khóa đối chiếu.
- Tổng số lượng, giá trị và trạng thái.
- Ngưỡng variance được chấp nhận.
- Cách phân loại chênh lệch.
- Owner sửa nguồn/đích.
- Quy trình correction và phê duyệt.
- Bằng chứng trước/sau.

Không chỉ đối chiếu tổng. Với công nợ, cần theo khách hàng/nhà cung cấp/chứng từ; với tồn kho, cần theo material/plant/storage location/UOM/batch; với GL, cần theo tài khoản/kỳ/pháp nhân.

### 13.3. Data correction

Không sửa trực tiếp database production theo cách ngoài quy trình. Dùng chức năng nghiệp vụ/API/công cụ được hỗ trợ và lưu:

- Record/source key và target key.
- Giá trị trước/sau.
- Lý do và ticket/change ID.
- Người đề nghị, người duyệt và người thực hiện.
- Thời điểm và reference chứng từ.
- Kết quả reconciliation.

Nếu chưa xác định được giao dịch đã commit hay chưa, giữ trạng thái và chuyển cấp; không chạy lại mù quáng.

## 14. Bàn giao bảo mật và quản lý truy cập

### 14.1. Role matrix

Role matrix cần ghi:

- Role ID/name và mục đích.
- Nhóm người dùng được gán.
- Phạm vi pháp nhân/plant/kho.
- Quyền xem, tạo, sửa, duyệt, post và export.
- Xung đột SoD.
- Owner và approver.
- Quy trình cấp, thay đổi, thu hồi.
- Ngày rà soát và bằng chứng recertification.

### 14.2. Tài khoản kỹ thuật và đặc quyền

Bàn giao:

- Inventory service account và owner.
- Mục đích, hệ thống sử dụng và quyền tối thiểu.
- Secret/certificate reference trong vault.
- Quy trình rotate, expire và revoke.
- Cách theo dõi sử dụng và cảnh báo.
- Break-glass account và phê duyệt.

Không bàn giao credential dùng chung không có owner hoặc không có audit. Tài khoản đặc quyền phải có kiểm soát truy cập, logging và rà soát định kỳ.

### 14.3. Access review

Sau bàn giao, cần lịch rà soát:

- Người dùng nghỉ việc/chuyển vị trí.
- Quyền tạm thời hết hạn.
- Vendor/partner access.
- Privileged access.
- Service account không còn sử dụng.
- Xung đột SoD mới phát sinh.

Runbook phải nêu ai tạo danh sách, ai xác nhận với quản lý, ai thu hồi và nơi lưu bằng chứng.

## 15. Backup, restore, DR và tính liên tục

### 15.1. Backup inventory

Ghi:

- Thành phần được backup.
- Lịch, retention và vị trí lưu.
- Mã hóa và quyền truy cập.
- Backup owner và cảnh báo.
- Dependency transaction log.
- Bằng chứng integrity.
- Mốc restore point và RPO.

Backup cần xem xét database, file đính kèm, document repository, cấu hình, interface file cần lưu, scheduler và các thành phần phụ thuộc theo kiến trúc.

### 15.2. Restore runbook

Runbook restore cần chỉ rõ:

1. Điều kiện kích hoạt và người phê duyệt.
2. Backup/restore point được chọn.
3. Môi trường đích và dung lượng.
4. Thứ tự khôi phục database, log và thành phần phụ thuộc.
5. Khởi động dịch vụ và kiểm tra kết nối.
6. Xác minh quyền, job và interface.
7. Đối chiếu dữ liệu trọng yếu.
8. Đo thời gian phục hồi và lưu bằng chứng.

Không coi database online là dịch vụ đã phục hồi. Nghiệp vụ chỉ được mở lại khi ứng dụng, dữ liệu, kết nối, quyền và quy trình cần thiết đã được xác nhận.

### 15.3. DR và diễn tập

Hồ sơ DR cần:

- RTO/RPO được business owner phê duyệt.
- Kiến trúc và vùng phục hồi.
- Dependency và thứ tự failover.
- DNS/network/certificate/secret.
- Người quyết định kích hoạt DR.
- Runbook, liên lạc và escalation.
- Kịch bản test và tiêu chí thành công.
- Kết quả diễn tập, gap và hành động khắc phục.

Tần suất diễn tập theo chính sách và mức trọng yếu. Bàn giao phải nêu ngày diễn tập gần nhất, kết quả và ngày diễn tập tiếp theo.

## 16. Incident, problem, change và release operations

### 16.1. Incident management

Runbook incident phải quy định:

- Kênh tiếp nhận và phân loại.
- Severity/priority và SLA phản hồi.
- Containment và người có quyền dừng luồng.
- Thông báo người dùng và stakeholder.
- Escalation cấp 2/3/vendor.
- Evidence và timeline.
- Điều kiện khôi phục và đóng ticket.

### 16.2. Problem management

Incident lặp lại cần được phân tích nguyên nhân gốc, theo dõi known error và permanent fix. Không để workaround tồn tại không thời hạn mà không có owner, rủi ro và kế hoạch kết thúc.

### 16.3. Change/release management

Đội vận hành cần biết:

- Lịch release và freeze window.
- Quy trình standard/normal/emergency change.
- Approval matrix và SoD.
- Cách test, deploy, rollback và verify.
- Cách cập nhật configuration baseline và runbook.
- Cách thông báo thay đổi đến người dùng.

### 16.4. Vendor escalation

Với sự cố cần nhà cung cấp, ticket nên có:

- Contract/service ID.
- Product/version và environment.
- Incident ID, timestamp/timezone.
- Steps to reproduce.
- Log/payload đã mask.
- Business impact và workaround.
- Severity theo hợp đồng.
- Người liên hệ và thời gian cập nhật.

Không gửi secret hoặc dữ liệu production nhạy cảm cho vendor qua kênh không được phê duyệt.

## 17. Knowledge transfer và xác nhận năng lực

### 17.1. Kế hoạch chuyển giao kiến thức

Mỗi chủ đề cần có:

- Người hướng dẫn và người nhận.
- Tài liệu/runbook liên quan.
- Mục tiêu năng lực.
- Demo và hands-on exercise.
- Điều kiện đạt.
- Bằng chứng tham gia và đánh giá.
- Khoảng trống và lịch đào tạo lại.

### 17.2. Shadow và reverse shadow

**Shadow:** đội vận hành quan sát đội dự án thực hiện tác vụ, hỏi về quyết định và điều kiện dừng.

**Reverse shadow:** đội vận hành tự thực hiện theo runbook; đội dự án quan sát, chỉ can thiệp khi cần và ghi nhận điểm chưa rõ.

Nên thực hành các tình huống:

- Job thất bại nhưng đã commit một phần.
- Message nhận được nhưng chưa có business ACK.
- Queue backlog tăng.
- Certificate sắp hết hạn.
- Người dùng bị thiếu role.
- Backup cần restore.
- Chênh lệch đối soát cần owner xử lý.
- Emergency change cần rollback.

### 17.3. Tiêu chí năng lực

Người nhận cần chứng minh có thể:

- Tìm đúng tài liệu và phiên bản.
- Xác định owner/dependency.
- Thực hiện runbook đúng quyền.
- Kiểm tra expected result.
- Dừng đúng lúc và escalation.
- Ghi ticket/evidence đầy đủ.
- Không thực hiện thao tác ngoài thẩm quyền.

Không ký xác nhận năng lực chỉ dựa trên attendance hoặc việc đã xem demo.

## 18. Tiêu chí nghiệm thu bàn giao

### 18.1. Điều kiện bắt buộc

- Phạm vi dịch vụ và ranh giới hỗ trợ được xác nhận.
- Runbook trọng yếu đầy đủ, đúng phiên bản và đã thực hành.
- Sơ đồ tích hợp và interface inventory phản ánh production.
- Configuration baseline có owner, source of truth và change history.
- Role matrix, service account và secret reference được bàn giao an toàn.
- Dashboard, alert, scheduler và job calendar hoạt động.
- Backup/restore/DR evidence đáp ứng tiêu chí đã duyệt.
- Known issue, workaround và risk register có owner/hạn xử lý.
- Vendor contact, support contract và escalation rõ ràng.
- Đội nhận đã hoàn thành knowledge transfer và reverse shadow.
- Service desk có hướng dẫn tiếp nhận và chuyển cấp.
- Có chữ ký của bên giao, bên nhận và service/process owner.

### 18.2. Khoảng trống và ngoại lệ

Nếu deliverable chưa hoàn tất, ghi:

- Mã gap/risk.
- Mô tả và tác động.
- Lý do chưa hoàn tất.
- Workaround/kiểm soát bù.
- Owner và người chấp nhận.
- Hạn hoàn tất.
- Điều kiện không được phép vận hành nếu chưa khắc phục.

Không dùng chữ ký bàn giao để mặc nhiên chấp nhận mọi rủi ro. Những gap ảnh hưởng an toàn dữ liệu, khả năng phục hồi, quyền hoặc tính đúng tài chính có thể là điều kiện chặn bàn giao.

### 18.3. Biên bản bàn giao

Biên bản nên ghi:

- Dịch vụ/phạm vi và ngày chuyển trách nhiệm.
- Tài liệu, repository và version.
- Runbook đã thực hành.
- Sơ đồ/inventory đã xác nhận.
- Configuration baseline và quyền truy cập.
- Đào tạo và năng lực đội nhận.
- Known issue/risk/exception.
- Trách nhiệm hỗ trợ sau bàn giao.
- Chữ ký và thời điểm hiệu lực.

## 19. Theo dõi sau bàn giao và KPI vận hành

| KPI | Ý nghĩa |
|---|---|
| Runbook coverage | Tỷ lệ tác vụ trọng yếu có runbook đã duyệt và kiểm thử. |
| Runbook execution success | Tỷ lệ lần thực hiện đạt expected result. |
| Incident volume by service | Số sự cố theo module/interface/job. |
| Mean time to acknowledge/restore | Tốc độ tiếp nhận và khôi phục. |
| Batch success/window compliance | Tỷ lệ job hoàn tất trong cửa sổ. |
| Interface reconciliation rate | Tỷ lệ giao dịch được đối soát đúng. |
| Queue oldest age | Tuổi message chờ lâu nhất. |
| Backup/restore test pass | Mức thành công backup integrity và restore rehearsal. |
| Change failure rate | Tỷ lệ thay đổi gây incident/rollback. |
| Access review completion | Mức hoàn tất rà soát quyền đúng hạn. |
| Knowledge coverage | Tỷ lệ vai trò vận hành có người đủ năng lực. |
| Documentation freshness | Tỷ lệ tài liệu được rà soát đúng hạn và khớp cấu hình. |

Mỗi KPI cần định nghĩa tử số/mẫu số, nguồn dữ liệu, lịch đo, ngưỡng và owner. Không dùng số lượng runbook lớn làm bằng chứng chất lượng nếu nội dung không được thực hành hoặc đã lỗi thời.

## 20. Ví dụ bàn giao: vận hành tích hợp WMS – ERP

### 20.1. Bối cảnh

Một doanh nghiệp sử dụng WMS để quản lý nhận/xuất kho và ERP để quản lý PO, tồn kho, valuation và công nợ. WMS gửi Goods Receipt event sang ERP qua middleware/message broker. ERP kiểm tra PO, material, plant, UOM và tạo material document. Kết quả được gửi lại WMS.

### 20.2. Tài liệu cần bàn giao

| Deliverable | Nội dung |
|---|---|
| Context/data flow diagram | WMS, middleware, ERP, queue và downstream. |
| Interface inventory | Interface ID, owner, schema, SLA, retry và business key. |
| Runbook health check | Queue, consumer, error rate, oldest age và kết nối. |
| Runbook message failure | Tra message, kiểm tra target, reason code và escalation. |
| Runbook replay | Điều kiện replay, idempotency, approval và reconciliation. |
| Configuration register | Endpoint reference, queue/topic, retry policy, mapping version. |
| Security handover | Service account owner, secret vault reference và certificate rotation. |
| Monitoring | Dashboard, alert, threshold và notification group. |
| Reconciliation procedure | WMS receipt ↔ ERP material document theo event/PO/line. |
| Known issues | Lỗi còn mở, workaround và owner. |

### 20.3. Runbook xử lý message không có business ACK

1. Service desk ghi incident ID, WMS event ID, PO/line, material, plant và thời điểm.
2. Integration support kiểm tra queue, consumer lag và technical ACK.
3. Tra ERP theo event/business key để xác định material document đã commit hay chưa.
4. Nếu đã commit nhưng ACK mất, không replay tạo giao dịch mới; kiểm tra cơ chế dedup và phát lại business status theo thủ tục được hỗ trợ.
5. Nếu chưa commit, kiểm tra reason code, master data và trạng thái PO.
6. Chỉ replay khi owner xác nhận điều kiện idempotency, phạm vi và phê duyệt cần thiết.
7. Đối chiếu số event, số material document và số lượng theo UOM.
8. Cập nhật ticket, log và người dùng WMS.

### 20.4. Tiêu chí vận hành ổn định

- Mỗi event hợp lệ tạo đúng một material document.
- Event gửi lặp không làm tăng tồn kho lần hai.
- Event lỗi có reason code và owner.
- Queue oldest age và consumer lag trong SLA.
- WMS và ERP reconciliation đạt theo event/PO/line.
- Batch valuation chỉ chạy khi movement đạt dependency.
- Runbook replay đã được đội vận hành thực hành.

## 21. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Gửi thư mục tài liệu mà không có owner | Không ai duy trì hoặc xử lý lỗi. | Service owner, document owner và RACI rõ. |
| Runbook chỉ có mô tả chung | Người trực phải đoán thao tác. | Trigger, bước, expected result, stop condition và evidence. |
| Sơ đồ không khớp production | Tìm sai thành phần khi incident. | Xác nhận với interface inventory và cấu hình thực tế. |
| Ghi secret vào tài liệu | Rò rỉ credential. | Vault reference, least privilege và rotation. |
| Không có configuration baseline | Drift không được phát hiện. | Register, source of truth và change history. |
| Chỉ bàn giao technical ACK | Không biết giao dịch đã xử lý nghiệp vụ chưa. | Business status và reconciliation. |
| Không thực hành restore | Backup không dùng được khi cần. | Restore rehearsal có đo RTO/RPO. |
| Không reverse shadow | Đội nhận chưa tự vận hành được. | Thực hành và đánh giá năng lực. |
| Không ghi known issue/workaround | Sự cố cũ bị phát hiện lại, không có cách xử lý. | Risk register và owner/hạn. |
| Không xác định ranh giới vendor | Ticket bị chuyển vòng quanh. | Support model và escalation matrix. |
| Không cập nhật tài liệu sau change | Runbook/sơ đồ lỗi thời. | Gắn document update vào release checklist. |
| Ký bàn giao dù gap trọng yếu còn mở | Rủi ro vận hành không được chấp nhận đúng cấp. | Gate, exception approval và điều kiện chặn. |

## 22. Checklist và bài tập áp dụng

### 22.1. Checklist runbook

- [ ] Có ID, owner, trigger và phạm vi rõ.
- [ ] Preconditions, quyền và phê duyệt được nêu.
- [ ] Các bước thực hiện cụ thể và theo thứ tự.
- [ ] Expected result và verification có thể kiểm tra.
- [ ] Stop condition, rollback và escalation rõ.
- [ ] Không chứa secret hoặc credential.
- [ ] Có version, ngày hiệu lực và ngày review.
- [ ] Đã được đội vận hành thực hành.

### 22.2. Checklist sơ đồ tích hợp

- [ ] Có source, target, owner và ranh giới hệ thống.
- [ ] Thể hiện pattern, middleware và hướng dữ liệu.
- [ ] Có interface ID/schema/business key.
- [ ] Có ACK, trạng thái nghiệp vụ và retry.
- [ ] Có timeout, ordering, idempotency và dead-letter.
- [ ] Có dependency, monitoring và reconciliation.
- [ ] Không lộ secret hoặc thông tin xác thực.
- [ ] Đã đối chiếu với production inventory.

### 22.3. Checklist cấu hình và vận hành

- [ ] Configuration register có owner và source of truth.
- [ ] Baseline theo môi trường và dependency rõ.
- [ ] Secret/certificate được quản lý qua kho an toàn.
- [ ] Change/approval/version history đầy đủ.
- [ ] Dashboard, alert và scheduler có owner.
- [ ] Role matrix, service account và access review được bàn giao.
- [ ] Backup/restore/DR runbook và bằng chứng có sẵn.
- [ ] Vendor/support contract và escalation được xác nhận.

### 22.4. Bài tập

Một doanh nghiệp bàn giao vận hành ERP sau go-live. Trong tuần đầu, đội vận hành gặp ba vấn đề:

1. Job định giá tồn kho chạy trễ vì interface WMS còn message trong queue, nhưng runbook chỉ ghi “kiểm tra job và chạy lại”.
2. Sơ đồ tích hợp thể hiện WMS gửi thẳng vào ERP, trong khi production thực tế đi qua middleware và hai queue.
3. Configuration spreadsheet chứa client secret và không có owner; một thay đổi timeout được thực hiện thủ công nhưng không có change ID.

Đội vận hành chưa từng tự thực hiện restore rehearsal. Họ chỉ xem đội dự án demo. Một message Goods Receipt bị timeout; chưa rõ ERP đã commit material document hay chưa.

Hãy trả lời:

1. Những khoảng trống nào khiến bàn giao chưa đủ điều kiện nghiệm thu?
2. Runbook job valuation và interface WMS cần bổ sung trường/thao tác nào?
3. Cần cập nhật sơ đồ tích hợp ra sao để thể hiện đúng middleware, queue và business ACK?
4. Xử lý client secret và configuration drift như thế nào?
5. Vì sao không được replay message Goods Receipt khi chưa xác định target đã commit?
6. Thiết kế nội dung reverse shadow cho đội vận hành.
7. Nêu điều kiện nghiệm thu backup/restore và các vai trò cần ký.
8. Đề xuất các KPI theo dõi trong tháng đầu vận hành.

### 22.5. Gợi ý tự đối chiếu

1. Thiếu runbook có precondition/stop condition/verification; sơ đồ không khớp production; secret lộ; config không có owner/source of truth/change history; restore chưa được thực hành; trạng thái message chưa được xác định; chưa chứng minh đội nhận tự xử lý được.
2. Runbook valuation cần job ID, business date, timezone, predecessor, điều kiện movement hoàn tất, input/output count, control totals, checkpoint, trạng thái commit, restart rule, owner và escalation. Runbook interface cần event ID, queue, consumer, technical/business ACK, target document lookup, reason code, idempotency, replay approval và reconciliation.
3. Thể hiện WMS → middleware/broker → queue → ERP consumer → validation → material document → business ACK → WMS; thêm queue/consumer owner, retry/dead-letter, business key, correlation ID, dependency valuation và luồng reconciliation.
4. Thu hồi/rotate secret đã lưu sai theo quy trình, chuyển sang vault/secret manager, phân quyền và audit. Với timeout, ghi nhận change/incident, xác định giá trị trước/sau, owner và phê duyệt; so sánh production với baseline sau khi biết lý do drift, không tự ghi đè.
5. Timeout không chứng minh transaction thất bại. Nếu ERP đã commit nhưng ACK mất, replay có thể tạo material document và tăng tồn kho lần hai. Tra business key/event ID và trạng thái target trước; chỉ replay khi cơ chế idempotency và owner cho phép.
6. Đội vận hành tự tra queue, xác định consumer lag, kiểm tra target document, phân loại lỗi, quyết định hold/replay theo quyền, lưu evidence, đối chiếu số lượng/UOM và cập nhật ticket. Đội dự án quan sát và chỉ can thiệp khi cần.
7. Có backup ID, integrity check, restore vào môi trường được phép, khởi động các thành phần phụ thuộc, xác nhận kết nối/quyền/job/interface, đối chiếu dữ liệu và đo thời gian so với RTO/RPO. DBA/Operations ký kỹ thuật; service owner và business owner xác nhận dịch vụ/dữ liệu; security tham gia nếu quyền hoặc secret liên quan.
8. Theo dõi availability, incident/restore time, batch window compliance, interface reconciliation, queue oldest age, duplicate count, backup/restore test pass, change failure, access review và runbook execution success. Drill-down theo module/site/pháp nhân.

**Điểm cần ghi nhớ:** Bàn giao vận hành là chuyển giao khả năng chịu trách nhiệm, không chỉ chuyển file. Runbook phải thực hiện và kiểm chứng được; sơ đồ tích hợp phải khớp luồng production; cấu hình phải có owner, nguồn chuẩn, phiên bản và kiểm soát secret. Đội nhận cần reverse shadow, thực hành recovery và hiểu cách escalation trước khi ký. Chỉ khi các bằng chứng và khoảng trống được xử lý hoặc chấp nhận đúng thẩm quyền, dịch vụ mới sẵn sàng chuyển sang vận hành ổn định.
