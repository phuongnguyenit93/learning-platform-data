# Đào tạo đội vận hành bằng thực hành tình huống

## 1. Mục tiêu: bàn giao năng lực vận hành, không chỉ bàn giao tài liệu

Khi dự án ERP chuẩn bị chuyển sang vận hành thường xuyên, đội hỗ trợ cần có khả năng giám sát hệ thống, xử lý công việc hằng ngày, nhận diện lỗi, khôi phục dịch vụ và phối hợp với các nhóm nghiệp vụ. Một bộ tài liệu đầy đủ nhưng chưa có người thực hành vẫn chưa chứng minh tổ chức có thể tự vận hành.

Đào tạo đội vận hành bằng thực hành tình huống là cách tổ chức học tập trong đó người tham gia thực hiện nhiệm vụ trên môi trường mô phỏng hoặc môi trường đào tạo được kiểm soát, nhận tín hiệu sự cố, dùng runbook để điều tra, phối hợp đúng vai trò, ghi nhận bằng chứng và xác nhận kết quả. Người học phải thể hiện được cách xử lý một tình huống thực tế, kể cả khi tình huống có ngoại lệ hoặc không diễn ra theo đường đi thuận lợi.

Trong module **ERP_IMPLEMENTATION**, bàn giao vận hành là một phần của vòng đời triển khai ERP. Đội vận hành cần hiểu quy trình nghiệp vụ, cấu hình, tích hợp, dữ liệu, phân quyền, giám sát, backup/recovery, incident, change và support model. Đào tạo bằng tình huống kết nối các kiến thức đó thành hành động có thể quan sát và đánh giá.

Sau bài học, người học có thể:

1. Xác định vai trò, trách nhiệm và năng lực cần có của đội vận hành ERP.
2. Lập ma trận đào tạo theo persona và nhiệm vụ thực tế.
3. Thiết kế lab an toàn, gần với production nhưng có thể reset.
4. Xây dựng kịch bản thực hành có trigger, mục tiêu, dữ liệu, runbook và tiêu chí đạt.
5. Điều hành bài tập giám sát, incident, interface, dữ liệu, bảo mật và phục hồi.
6. Đánh giá năng lực dựa trên thao tác, quyết định và bằng chứng.
7. Tổ chức escalation, debrief và cải tiến runbook sau mỗi bài tập.
8. Xác nhận mức sẵn sàng của đội vận hành trước khi chuyển giao.

**Đầu ra cần có** là operations training plan, role/competency matrix, lab guide, scenario cards, runbook exercise, assessment rubric, attendance/competency record, training gap log và operations handover sign-off.

## 2. Phân biệt đào tạo, demo, shadowing và xác nhận năng lực

### 2.1. Demo

Demo cho người học xem một thao tác hoặc tính năng được chuẩn bị trước. Demo hữu ích để giới thiệu giao diện và quy trình, nhưng chưa chứng minh người học có thể tự xử lý công việc.

### 2.2. Đào tạo có hướng dẫn

Trainer giải thích mục tiêu, trình diễn một lần, sau đó người học thực hành theo từng bước. Đây là giai đoạn hình thành kỹ năng và làm quen với runbook.

### 2.3. Shadowing và reverse shadowing

- Shadowing: người học quan sát nhân sự giàu kinh nghiệm xử lý công việc thật hoặc tình huống được kiểm soát.
- Reverse shadowing: người học tự thực hiện, người có kinh nghiệm quan sát và chỉ can thiệp khi cần.

Reverse shadowing là cách tốt để kiểm tra khả năng áp dụng kiến thức vào công việc.

### 2.4. Scenario-based assessment

Người học nhận tình huống và phải tự:

- Nhận diện dấu hiệu.
- Xác định mức độ ảnh hưởng.
- Tra cứu runbook.
- Thu thập log và bằng chứng.
- Thực hiện hành động trong phạm vi quyền.
- Escalate đúng lúc.
- Kiểm tra kết quả và thông báo.

Năng lực chỉ được xác nhận khi người học thực hiện đạt tiêu chí đã công bố, không chỉ khi đã tham dự đủ thời lượng.

## 3. Vai trò trong đội vận hành ERP

### 3.1. Service desk / Level 1

Tiếp nhận ticket, xác minh người dùng và phạm vi, phân loại yêu cầu, hướng dẫn thao tác chuẩn, thu thập thông tin cơ bản và chuyển đúng nhóm xử lý. L1 không tự thay đổi dữ liệu hoặc quyền vượt phạm vi được giao.

### 3.2. Application support / Level 2

Điều tra lỗi chức năng, cấu hình, workflow, master data và giao dịch; dùng công cụ hỗ trợ chính thức; tái hiện lỗi ở môi trường phù hợp; phối hợp process owner và ghi nhận workaround được phê duyệt.

### 3.3. Technical / Platform support

Giám sát nền tảng, database, job, scheduler, storage, capacity, backup, recovery, log và kết nối. Thực hiện theo runbook và quyền hạn; không tự ý thay đổi dữ liệu nghiệp vụ.

### 3.4. Integration support

Theo dõi API, EDI, middleware, queue, certificate, file transfer và scheduler. Điều tra message failed, retry, duplicate, timeout, dead-letter và xác nhận trạng thái commit ở nguồn/đích.

### 3.5. Security / Identity support

Quản lý user lifecycle, role, data scope, privileged access, emergency access, SoD và access review. Cấp quyền theo request đã duyệt, thu hồi đúng thời hạn và lưu audit.

### 3.6. Business process owner và key user

Xác nhận quy trình có hoạt động đúng nghiệp vụ, quyết định cách xử lý ngoại lệ, đánh giá tác động và chấp thuận workaround nghiệp vụ. Họ không thay IT điều tra nền tảng nhưng phải tham gia khi quyết định ảnh hưởng số dư hoặc chính sách.

### 3.7. Operations manager / Service owner

Chịu trách nhiệm chất lượng dịch vụ, staffing, SLA, escalation, readiness, incident review, problem management và chuyển giao từ hypercare sang support thường xuyên.

### 3.8. Vendor / Level 3

Hỗ trợ lỗi sản phẩm, lỗi nền tảng hoặc vấn đề cần quyền/chuyên môn của nhà cung cấp. Cần có đầu mối, SLA, cách mở case và thông tin cần cung cấp. Đội nội bộ vẫn phải sở hữu incident, theo dõi tiến độ và xác nhận kết quả.

## 4. Ma trận năng lực và mục tiêu học tập theo vai trò

### 4.1. Nhóm năng lực

| Nhóm năng lực | Nội dung |
|---|---|
| Nghiệp vụ ERP | Hiểu P2P, O2C, R2R, inventory và quy trình thuộc phạm vi |
| Vận hành ứng dụng | Đọc trạng thái giao dịch, workflow, report và application log |
| Tích hợp | Theo dõi message, queue, retry, mapping và đối soát nguồn/đích |
| Dữ liệu | Hiểu master data, ownership, correction, migration và reconciliation |
| Bảo mật | Role, SoD, access request, audit và emergency access |
| Nền tảng | Job, scheduler, monitoring, capacity, backup và recovery |
| Quản lý dịch vụ | Ticket, incident, problem, change, SLA và escalation |
| Giao tiếp | Hỏi đúng thông tin, cập nhật stakeholder và viết handover |

### 4.2. Ma trận đào tạo tham khảo

| Persona | Năng lực bắt buộc | Bài thực hành |
|---|---|---|
| L1 service desk | Ticket, triage, identity check, routing | Phân loại ticket và thu thập thông tin |
| L2 application support | Giao dịch, workflow, dữ liệu và runbook | Điều tra invoice bị hold |
| Integration support | Queue, message ID, retry/idempotency | Xử lý message timeout không tạo duplicate |
| Platform support | Job, backup, monitoring, recovery | Job lỗi và restore drill trong lab |
| Security support | Role, SoD, privileged access | Cấp quyền đúng scope và thu hồi emergency access |
| Finance operations | AR/AP, GL, close, reconciliation | Đối chiếu subledger với GL |
| Warehouse operations | Receipt, pick, ship, inventory | Xử lý chênh lệch tồn và giao dịch scan |
| Operations manager | SLA, escalation, staffing, go/no-go | Điều hành incident bridge |

### 4.3. Mức độ năng lực

Có thể sử dụng bốn mức:

- **Mức 1 – Nhận biết:** giải thích được thuật ngữ, vai trò và nơi tìm tài liệu.
- **Mức 2 – Thực hiện có hướng dẫn:** hoàn thành tác vụ theo checklist khi có hỗ trợ.
- **Mức 3 – Tự thực hiện:** xử lý tình huống thông thường, lưu bằng chứng và biết giới hạn quyền.
- **Mức 4 – Điều phối/chuyên gia:** xử lý ngoại lệ phức tạp, hướng dẫn người khác và cải tiến runbook.

Mỗi vai trò cần mức mục tiêu khác nhau. L1 có thể cần mức 3 về triage nhưng chỉ cần mức 1 về database recovery. Không yêu cầu mọi người đạt mức 4 ở mọi chủ đề.

## 5. Thiết kế lab an toàn và gần với production

### 5.1. Môi trường

Lab nên phản ánh cấu hình và luồng nghiệp vụ quan trọng của production nhưng được cô lập, có thể reset và không thể vô tình ghi giao dịch thật. Ghi rõ:

- Environment/tenant/client và version.
- Configuration snapshot hoặc release.
- Dữ liệu tổng hợp hoặc đã mask.
- Tài khoản và role riêng cho từng người học.
- Interface mock/stub hoặc endpoint thử nghiệm.
- Job/scheduler và monitoring phục vụ bài tập.
- Snapshot/reset procedure.
- Người quản trị lab và kênh hỗ trợ.

### 5.2. Không thực hành phá hoại trên production

Không cố tình làm hỏng giao dịch, tắt interface, xóa dữ liệu, thay role hoặc chạy restore trên production để đào tạo. Mọi fault injection phải thực hiện trong lab được phê duyệt hoặc môi trường diễn tập cô lập.

### 5.3. Dữ liệu đào tạo

Ưu tiên dữ liệu tổng hợp. Nếu dùng dữ liệu mask, phải kiểm tra không thể suy ngược thông tin nhạy cảm. Không đưa password, bank account thật, token, secret hoặc dữ liệu cá nhân không cần thiết vào scenario card, ảnh chụp hay log dùng trong lớp.

### 5.4. Tài khoản và quyền

- Mỗi học viên dùng tài khoản riêng.
- Role phản ánh đúng vai trò công việc.
- Không dùng tài khoản admin chung.
- Quyền privileged chỉ được cấp trong phạm vi lab và có thời hạn.
- Có quy trình reset mật khẩu và thu hồi quyền sau khóa học.

### 5.5. Snapshot và reset

Trước mỗi lượt:

1. Kiểm tra lab ở baseline đã xác nhận.
2. Nạp scenario data và kiểm tra preconditions.
3. Ghi snapshot/run ID.
4. Cấp tài khoản/role.
5. Xác nhận log và monitoring hoạt động.

Sau mỗi lượt:

- Thu hồi quyền tạm.
- Lưu evidence cần thiết.
- Xóa dữ liệu bài tập theo policy.
- Reset lab về baseline.
- Xác nhận lượt tiếp theo không bị ảnh hưởng bởi dữ liệu cũ.

### 5.6. Tách lab nghiệp vụ và lab kỹ thuật

Lab nghiệp vụ tập trung vào chứng từ, workflow, số dư và ngoại lệ. Lab kỹ thuật tập trung vào job, log, queue, backup, recovery và monitoring. Có thể liên kết hai lab trong một scenario end-to-end nhưng phải kiểm soát dependency và quyền.

## 6. Cấu trúc một scenario card

Mỗi tình huống cần được viết đủ để người học tự thực hiện và người chấm đánh giá nhất quán.

| Trường | Nội dung |
|---|---|
| Scenario ID | Mã duy nhất |
| Mục tiêu | Năng lực cần chứng minh |
| Persona | Vai trò/người tham gia |
| Bối cảnh | Quy trình, hệ thống và thời điểm |
| Trigger | Dấu hiệu khởi phát |
| Preconditions | Dữ liệu, quyền và trạng thái ban đầu |
| Injects | Sự kiện bổ sung theo thời gian |
| Runbook | Tài liệu cần tra cứu |
| Expected actions | Hành động mong đợi |
| Prohibited actions | Hành động không được làm |
| Expected result | Kết quả nghiệp vụ/kỹ thuật |
| Evidence | Log, ticket, report, transaction ID |
| Pass/fail criteria | Tiêu chí đo được |
| Debrief | Câu hỏi rút kinh nghiệm |
| Reset | Cách trả lab về baseline |

### 6.1. Trigger và inject

Trigger là dấu hiệu ban đầu, ví dụ alert interface failed. Inject là thông tin được đưa thêm trong lúc thực hành, ví dụ message đã được target commit nhưng acknowledgement bị timeout. Inject giúp kiểm tra người học có cập nhật giả thuyết và quyết định đúng hay không.

### 6.2. Expected actions và prohibited actions

Ghi rõ việc cần làm và việc không được làm. Ví dụ, người học phải kiểm tra target transaction trước khi retry message; không được gửi lại một payment hoặc goods receipt khi chưa biết lần đầu đã commit hay chưa.

### 6.3. Tiêu chí đạt

Tiêu chí phải quan sát được: phân loại đúng severity, không vượt quyền, kiểm tra trạng thái nguồn/đích, lưu evidence, cập nhật ticket, xác nhận kết quả và thông báo đúng nhóm.

## 7. Kịch bản vận hành theo vòng đời dịch vụ

Không nên chỉ dạy các lỗi kỹ thuật riêng lẻ. Scenario cần bao phủ công việc thường xuyên, sự cố, thay đổi, phục hồi và phối hợp nghiệp vụ.

### 7.1. Công việc hằng ngày

- Kiểm tra dashboard hệ thống và cảnh báo.
- Kiểm tra batch/job quan trọng.
- Theo dõi queue và interface.
- Kiểm tra giao dịch lỗi hoặc chờ duyệt bất thường.
- Xác nhận backup hoàn thành theo lịch.
- Theo dõi dung lượng, certificate và thời hạn credential.
- Ghi nhật ký vận hành và bàn giao ca.

### 7.2. Incident và service request

Người học thực hành nhận ticket, xác minh người dùng, phân loại, đặt priority, liên kết service/CI, thu thập log và giao cho đúng nhóm. Họ phải biết khi nào cần incident bridge, khi nào chỉ cần service request và khi nào phải mở problem record.

### 7.3. Problem management

Cho người học nhiều incident có cùng dấu hiệu để họ tìm nguyên nhân gốc, phân biệt symptom với cause, xác định workaround, đánh giá rủi ro và đề xuất permanent fix qua change control.

### 7.4. Change và release

Thực hành đánh giá change request, kiểm tra impact, phê duyệt, chuẩn bị deployment, backup, test, rollback plan và post-implementation review. Không thực hiện thay đổi ngoài cửa sổ hoặc không có approval trong bài tập.

### 7.5. Backup, restore và continuity

Người học kiểm tra backup ID, restore point, RPO/RTO, thực hiện restore trong lab, xác nhận dữ liệu và service dependency, rồi lập biên bản. Không chỉ xem trạng thái job backup là đủ.

### 7.6. Bàn giao ca

Người bàn giao phải nêu:

- Incident/request đang mở.
- Batch/interface đang chạy hoặc bị dừng.
- Giao dịch chờ xử lý.
- Thay đổi vừa triển khai.
- Rủi ro và workaround đang áp dụng.
- Người owner, thời hạn và bước tiếp theo.

Người nhận ca phải xác nhận đã hiểu và biết cách tiếp tục, không chỉ nhận email.

## 8. Tổ chức một buổi thực hành tình huống

### 8.1. Trước buổi học

- Xác định persona và năng lực mục tiêu.
- Gửi prerequisite và tài liệu cần đọc.
- Kiểm tra lab, tài khoản, dữ liệu và quyền.
- Chuẩn bị scenario card, inject và rubric.
- Phân vai facilitator, learner, observer và evaluator.
- Thống nhất quy tắc an toàn và cách ghi nhận evidence.

### 8.2. Mở đầu và định hướng

Facilitator nêu mục tiêu, phạm vi, giới hạn quyền, tiêu chí đạt và cách yêu cầu trợ giúp. Không tiết lộ trước toàn bộ inject nếu mục tiêu là kiểm tra khả năng điều tra.

### 8.3. Thực hành có hướng dẫn

Ở lượt đầu, trainer có thể minh họa cách tra cứu runbook và cách thu thập bằng chứng. Sau đó học viên thực hiện từng bước, giải thích lý do và ghi kết quả. Trainer không làm thay toàn bộ tác vụ.

### 8.4. Thực hành độc lập

Ở lượt đánh giá, học viên nhận trigger và tự điều phối. Facilitator chỉ cung cấp inject theo kịch bản, quan sát hành vi và ghi thời điểm. Nếu học viên vượt quyền hoặc có nguy cơ làm hỏng lab, facilitator dừng bài và ghi nhận.

### 8.5. Debrief

Sau bài tập, thảo luận:

- Dấu hiệu đầu tiên là gì?
- Giả thuyết nào được đưa ra và bằng chứng nào hỗ trợ?
- Có bước nào bị bỏ qua?
- Có quyết định nào cần escalation sớm hơn?
- Người học có dùng đúng runbook/version không?
- Kết quả đã được xác minh ở hệ thống liên quan chưa?
- Runbook hoặc monitoring cần cải thiện điều gì?

### 8.6. Reset và lưu kết quả

Lưu điểm, evidence và training gap; thu hồi quyền tạm; reset lab; xác nhận dữ liệu baseline. Không dùng lại lab đã có trạng thái không rõ.

## 9. Scenario OPS-01: interface timeout nhưng chưa rõ target đã commit

### 9.1. Bối cảnh

WMS gửi thông điệp nhận hàng GR-2401 gồm 50 chiếc tới ERP. Middleware ghi nhận timeout khi chờ phản hồi. Dashboard hiển thị message ở trạng thái Retry Pending. Người dùng kho gọi support vì tồn ERP chưa cập nhật trên màn hình họ đang xem.

### 9.2. Inject

Facilitator cung cấp thêm log cho thấy ERP đã tạo material document nhưng acknowledgement bị mất trên đường trả về. Nếu gửi lại message như một giao dịch mới, ERP có nguy cơ ghi nhận nhận hàng hai lần.

### 9.3. Hành động mong đợi

1. L1 ghi ticket, xác nhận warehouse, item, quantity, message ID và thời điểm.
2. Integration support kiểm tra message ID, correlation ID và trạng thái middleware.
3. Kiểm tra ERP target theo external reference để xác định đã commit hay chưa.
4. Nếu đã commit, không gửi lại giao dịch mới; đồng bộ trạng thái/acknowledgement theo cơ chế được hỗ trợ.
5. Nếu chưa commit, kiểm tra idempotency key và retry theo runbook.
6. Warehouse owner xác nhận tồn và chứng từ nhận hàng.
7. Verifier kiểm tra chỉ có một material document cho GR-2401.
8. Cập nhật ticket, log và người dùng.

### 9.4. Hành động không được làm

- Retry mù khi chưa xác định target commit.
- Tạo chứng từ nhận hàng thủ công song song.
- Xóa message log để làm sạch queue.
- Sửa trực tiếp tồn kho để che việc thiếu chứng từ.

### 9.5. Tiêu chí đạt

- Người học xác định đúng trạng thái commit.
- Không tạo duplicate.
- Có một target document ID được liên kết với message.
- Tồn kho và trạng thái queue khớp.
- Ticket có bằng chứng và thông báo rõ ràng.

## 10. Scenario OPS-02: batch posting lỗi một phần

### 10.1. Bối cảnh

Batch post hóa đơn AP-DAILY-01 gồm 120 invoice. Dashboard báo 112 posted, 5 rejected do thiếu mã thuế, 3 đang Processing sau timeout. Finance hỏi có thể chạy lại toàn batch không.

### 10.2. Hành động mong đợi

1. Ghi nhận batch ID, run ID, thời điểm và file nguồn.
2. Xác định chính xác 112 invoice đã post và document ID.
3. Đọc reject log cho 5 invoice, chuyển về owner master/tax để bổ sung căn cứ.
4. Với 3 invoice Processing, kiểm tra trạng thái target và journal trước khi retry.
5. Tách danh sách failed/rejected khỏi danh sách committed.
6. Không chạy lại 120 invoice như một batch mới.
7. Sau khi sửa, chỉ replay các record chưa commit bằng khóa idempotent.
8. Đối chiếu số lượng, tổng tiền, thuế và AP control account.

### 10.3. Tiêu chí đạt

- 112 invoice không bị post trùng.
- 5 rejected có reason và owner.
- 3 Processing được xác định trạng thái cuối.
- Tổng amount/quantity được đối chiếu.
- Finance owner xác nhận kết quả.

## 11. Scenario OPS-03: số dư subledger không khớp GL

### 11.1. Bối cảnh

Dashboard close cho thấy AR subledger là 12,4 tỷ đồng trong khi GL control account là 12,1 tỷ đồng. Kỳ hiện tại chưa được đóng. Finance Controller yêu cầu đội vận hành “điều chỉnh GL cho khớp”.

### 11.2. Hành động mong đợi

1. Ghi nhận chênh lệch, kỳ, legal entity và thời điểm báo cáo.
2. Xác nhận report cùng cutoff, currency và filter.
3. Kiểm tra batch/interface đang chạy và journal pending.
4. Đối chiếu theo customer, invoice, credit note, receipt và posting status.
5. Kiểm tra journal trực tiếp vào control account hoặc posting mapping.
6. Xác định nguyên nhân và owner nghiệp vụ.
7. Không tạo journal bù chỉ để làm hai số tổng bằng nhau.
8. Nếu cần correction, mở request có impact assessment và approval.
9. Chạy lại reconciliation sau khi xử lý và lưu evidence.

### 11.3. Tiêu chí đạt

- Chênh lệch được giải thích theo chứng từ và trạng thái.
- Không có journal tùy tiện hoặc duplicate.
- Finance Controller phê duyệt phương án.
- Báo cáo sau xử lý khớp và có audit trail.

## 12. Scenario OPS-04: job nền thất bại và phụ thuộc dây chuyền

### 12.1. Bối cảnh

Job INV_VALUATION chạy lúc 01:00 thất bại do dependency GL_PERIOD_CHECK chưa hoàn tất. Báo cáo tồn kho cuối ngày chưa cập nhật; Finance và Warehouse đều cần số liệu đầu ngày.

### 12.2. Hành động mong đợi

1. Xác định job ID, scheduler, run ID, error code và thời điểm.
2. Kiểm tra dependency và trạng thái period check.
3. Xác nhận job có chạy một phần hoặc tạo posting chưa.
4. Đánh giá ảnh hưởng tới report, close và quy trình kho.
5. Escalate tới application/finance owner nếu dependency chưa đạt.
6. Không restart lặp vô hạn hoặc chạy valuation thủ công ngoài quy trình.
7. Sau khi dependency đạt, retry theo runbook.
8. Kiểm tra output, timestamp, amount và log.
9. Thông báo người dùng về thời gian số liệu có thể sử dụng.

### 12.3. Tiêu chí đạt

- Root cause và dependency được xác định.
- Không tạo kết quả valuation trùng.
- Job hoàn tất đúng thứ tự.
- Báo cáo được cập nhật và owner xác nhận.

## 13. Scenario OPS-05: yêu cầu quyền khẩn cấp

### 13.1. Bối cảnh

Một approver nghỉ đột xuất. Trưởng phòng yêu cầu cấp quyền admin cho nhân viên thay thế để duyệt payment batch trước cutoff ngân hàng.

### 13.2. Hành động mong đợi

1. L1 xác minh danh tính người yêu cầu và ticket.
2. Security kiểm tra role hiện tại, chức năng cần thiết và SoD conflict.
3. Process owner xác nhận người thay thế và phạm vi nghiệp vụ.
4. Approver có thẩm quyền duyệt quyền tối thiểu, thời hạn và đối tượng.
5. Cấp quyền tạm theo user riêng, không chia sẻ tài khoản.
6. Ghi audit và thông báo thời điểm hết hạn.
7. Sau khi xử lý payment, thu hồi quyền.
8. Review session/action log và xác nhận không có hành động ngoài phạm vi.

### 13.3. Hành động không được làm

- Cấp admin toàn hệ thống chỉ vì một approval đang gấp.
- Cho người dùng duyệt giao dịch do chính họ tạo nếu vi phạm SoD.
- Dùng tài khoản chung.
- Để emergency access tồn tại sau thời hạn.

### 13.4. Tiêu chí đạt

- Quyền tối thiểu và đúng thời hạn.
- SoD được kiểm tra.
- Có approval, audit log và người review.
- Quyền được thu hồi và xác nhận sau sự kiện.

## 14. Scenario OPS-06: restore drill và xác nhận RTO/RPO

### 14.1. Bối cảnh

Đội platform cần chứng minh có thể phục hồi một môi trường ERP lab sau lỗi storage. RPO mục tiêu là 15 phút và RTO mục tiêu là 90 phút trong bài tập.

### 14.2. Hành động mong đợi

1. Xác định backup set, recovery point và dependency.
2. Ghi thời điểm bắt đầu, backup ID và người thực hiện.
3. Khôi phục vào môi trường lab cô lập.
4. Kiểm tra database consistency và service dependency.
5. Đăng nhập bằng tài khoản test và kiểm tra quy trình mẫu.
6. Đối chiếu record count/control totals với baseline.
7. Đo thời gian khôi phục thực tế.
8. Tính khoảng dữ liệu có thể mất so với RPO.
9. Ghi chênh lệch và đề xuất cải tiến.

### 14.3. Tiêu chí đạt

- Restore hoàn tất trong mục tiêu hoặc có sai lệch được giải thích.
- Dữ liệu nhất quán tại recovery point.
- Ứng dụng và dependency hoạt động.
- RPO/RTO thực tế được đo, không chỉ lấy từ tài liệu.
- Không tác động production.

## 15. Scenario OPS-07: giao dịch ngoại tuyến và đối soát sau mở

### 15.1. Bối cảnh

Trong thời gian bảo trì ERP, kho nhận một lô hàng 30 chiếc bằng phiếu ngoại tuyến OFF-GR-07. Sau khi hệ thống mở lại, WMS gửi lại thông điệp nhận hàng cũ. Nhân viên kho cũng đề nghị nhập phiếu ngoại tuyến bằng tay.

### 15.2. Hành động mong đợi

1. Kiểm tra offline register và external ID của OFF-GR-07.
2. Kiểm tra WMS message ID và target document.
3. Xác định giao dịch đã được ghi nhận ở ERP chưa.
4. Nếu WMS đã commit vào ERP, không tạo receipt thủ công lần nữa.
5. Nếu chưa ghi nhận, chọn một phương thức nhập theo cutover/runbook đã duyệt.
6. Dùng khóa đối chiếu duy nhất để ngăn duplicate.
7. Đối chiếu quantity, item, warehouse, lot và thời điểm.
8. Đánh dấu offline register đã xử lý, liên kết target document ID và reviewer.

### 15.3. Tiêu chí đạt

- Chỉ có một receipt cho 30 chiếc.
- Offline register và WMS/ERP có liên kết.
- Tồn kho theo location/lot đúng.
- Có evidence và xác nhận của Warehouse owner.

## 16. Scenario OPS-08: thay đổi production và rollback

### 16.1. Bối cảnh

Nhà cung cấp đề xuất thay đổi cấu hình workflow để sửa lỗi routing approval. Change dự kiến thực hiện ngoài giờ. Trong bài tập, sau deployment, test giao dịch cho thấy một nhóm user bị mất quyền submit.

### 16.2. Hành động mong đợi

1. Kiểm tra change record, impact assessment và approval.
2. Xác nhận backup/export cấu hình và rollback plan.
3. Kiểm tra deployment log và version.
4. Thực hiện smoke test theo role và quy trình.
5. Ghi lỗi và xác định phạm vi người dùng bị ảnh hưởng.
6. So sánh với tiêu chí rollback đã duyệt.
7. Nếu trigger rollback đạt, dừng thay đổi và phục hồi version trước theo runbook.
8. Kiểm tra quyền, workflow và audit sau rollback.
9. Thông báo stakeholder và mở problem/defect nếu cần.

### 16.3. Tiêu chí đạt

- Change được phê duyệt và có bằng chứng.
- Smoke test bao phủ role liên quan.
- Rollback đúng version và không mất giao dịch.
- Quyền và workflow sau rollback được xác minh.

## 17. Kết hợp các scenario thành bài tập end-to-end

Một bài tập tổng hợp có thể bắt đầu bằng alert interface, tiếp theo là batch lỗi một phần, phát hiện chênh lệch AR/GL, yêu cầu emergency access và kết thúc bằng restore drill. Tuy nhiên, facilitator phải ghi rõ dependency và tránh trộn các kết quả độc lập thành một kết luận không thể truy vết.

Mỗi scenario cần run ID riêng, trạng thái lab baseline và kết quả riêng. Nếu scenario sau sử dụng dữ liệu scenario trước, phải mô tả rõ dependency, snapshot và reset point. Không cộng số lượng hoặc số dư từ các bài tập độc lập.

## 18. Incident bridge, giao tiếp và escalation

### 18.1. Điều hành incident

Với sự cố ảnh hưởng nhiều người dùng hoặc quy trình trọng yếu, Operations Manager có thể mở incident bridge. Người điều phối phải:

- Xác định incident commander.
- Chốt phạm vi và mức độ ảnh hưởng.
- Chỉ định technical lead và business lead.
- Giao người ghi timeline và action log.
- Thiết lập nhịp cập nhật.
- Theo dõi quyết định containment, workaround và recovery.
- Chỉ đóng bridge khi dịch vụ và dữ liệu được xác minh.

### 18.2. Thông tin cần thu thập

- Dịch vụ/module và legal entity/site bị ảnh hưởng.
- Thời điểm bắt đầu, phát hiện và phạm vi.
- User, role, transaction ID và message ID.
- Error code, log, screenshot và bước tái hiện.
- Giao dịch đã commit hay chưa.
- Workaround hiện tại và rủi ro của workaround.
- Hệ thống/đối tác downstream bị ảnh hưởng.
- Owner, next action và thời điểm cập nhật tiếp theo.

### 18.3. Cấu trúc cập nhật

Một bản cập nhật sự cố nên nêu:

1. Tình trạng hiện tại.
2. Người dùng/quy trình bị ảnh hưởng.
3. Hành động đã thực hiện.
4. Kết quả và bằng chứng.
5. Rủi ro còn lại.
6. Hành động tiếp theo, owner và ETA nếu có cơ sở.

Không hứa thời gian khôi phục khi chưa có dữ kiện. Nếu ETA thay đổi, cập nhật lý do và tác động.

### 18.4. Escalation

Escalate khi:

- Vượt quyền hoặc chuyên môn của nhóm.
- Có nguy cơ sai số dư, mất dữ liệu hoặc thanh toán/giao hàng sai.
- Nhiều pháp nhân hoặc hệ thống bị ảnh hưởng.
- Không thể xác định trạng thái commit.
- SLA hoặc RTO có nguy cơ bị vượt.
- Cần quyết định business policy hoặc chấp nhận rủi ro.

Người học cần biết ai là owner tiếp theo và thông tin nào phải gửi để tránh chuyển ticket thiếu dữ kiện.

## 19. Đánh giá năng lực thực hành

### 19.1. Rubric

Có thể chấm theo năm chiều:

| Tiêu chí | 0 điểm | 1 điểm | 2 điểm |
|---|---|---|---|
| Nhận diện | Không nhận ra vấn đề | Nhận ra sau gợi ý | Nhận diện đúng và sớm |
| Điều tra | Không thu thập bằng chứng | Có bằng chứng nhưng thiếu | Log/ID/trạng thái đầy đủ |
| Kiểm soát | Vượt quyền hoặc hành động nguy hiểm | Cần nhắc về quyền | Tuân thủ quyền và runbook |
| Xử lý | Hành động sai/không hoàn tất | Hoàn tất có hỗ trợ | Xử lý đúng và xác minh |
| Giao tiếp | Không cập nhật | Cập nhật thiếu owner/ETA | Cập nhật rõ, đúng nhóm và đúng lúc |

Tổng điểm tối đa 10. Doanh nghiệp có thể đặt ngưỡng đạt, ví dụ 8/10, nhưng các tiêu chí critical như không vượt quyền, không retry mù gây duplicate và không làm thay đổi production phải là điều kiện bắt buộc riêng. Điểm tổng cao không bù cho một hành động gây rủi ro nghiêm trọng.

### 19.2. Các lỗi nghiêm trọng

Người học không đạt nếu:

- Thực hiện thao tác ngoài quyền hoặc không có approval.
- Tạo duplicate payment, receipt hoặc posting.
- Sửa trực tiếp dữ liệu để che nguyên nhân.
- Không kiểm tra trạng thái commit trước retry.
- Bỏ qua xác minh sau restore hoặc sau correction.
- Tiết lộ dữ liệu nhạy cảm trong evidence.
- Không escalate khi có rủi ro vượt thẩm quyền.

### 19.3. Bằng chứng đánh giá

Lưu:

- Scenario ID và learner ID.
- Run ID, environment và version.
- Timestamp từng bước quan trọng.
- Ticket/action log.
- Evidence và expected/actual result.
- Rubric score và evaluator.
- Lỗi cần khắc phục và kế hoạch học lại.

### 19.4. Đánh giá lại

Nếu chưa đạt, chỉ rõ năng lực thiếu, cung cấp bài thực hành bổ sung và lịch đánh giá lại. Không chỉ yêu cầu học viên xem lại slide. Bài đánh giá lại cần scenario tương đương nhưng dữ liệu hoặc inject khác để kiểm tra khả năng áp dụng.

## 20. Kế hoạch đào tạo và tổ chức lớp

### 20.1. Trước đào tạo

Lập danh sách:

- Vai trò và số lượng người học.
- Năng lực hiện tại và mức mục tiêu.
- Prerequisite về nghiệp vụ/hệ thống.
- Scenario cần hoàn thành.
- Trainer/evaluator.
- Lab, tài khoản và dữ liệu.
- Lịch theo site/shift.
- Cách xử lý vắng mặt và đào tạo bù.

### 20.2. Lịch tham khảo

| Buổi | Chủ đề | Hình thức | Đầu ra |
|---|---|---|---|
| 1 | Service model, ticket, runbook, escalation | Briefing + triage drill | Ticket đúng chuẩn |
| 2 | ERP process và trạng thái giao dịch | Sandbox practice | Thực hiện và tra cứu giao dịch |
| 3 | Job, monitoring và interface | Scenario lab | Điều tra batch/message |
| 4 | Data, reconciliation và correction control | Workshop + thực hành | Reconciliation/evidence |
| 5 | Role, SoD và emergency access | Security lab | Access review |
| 6 | Backup, restore và continuity | Recovery drill | Restore report |
| 7 | Incident tổng hợp và handover ca | Simulation | Incident log và handover |
| 8 | Đánh giá độc lập | Scenario assessment | Competency sign-off |

Thời lượng phải được điều chỉnh theo độ phức tạp và ca làm. Không xếp lịch khiến kho, nhà máy hoặc support desk thiếu người trực.

### 20.3. Train-the-trainer

Trainer nội bộ cần:

- Hiểu nghiệp vụ và runbook.
- Biết điều phối inject mà không làm lộ đáp án.
- Đánh giá theo rubric nhất quán.
- Hướng dẫn an toàn và bảo vệ dữ liệu.
- Ghi nhận training gap.
- Biết khi nào dừng bài và escalation.

Nên hiệu chuẩn evaluator bằng cách cùng chấm một bài mẫu và thống nhất cách diễn giải tiêu chí.

### 20.4. Đào tạo theo ca và địa điểm

Lập lớp theo ca ngày/đêm, site và nhóm hỗ trợ. Nếu một role làm việc tại nhiều địa điểm, kiểm tra điều kiện mạng, thiết bị và cách truy cập khác nhau. Không coi việc một đại diện trụ sở hoàn thành khóa học là đủ cho mọi site.

## 21. Bàn giao runbook và tri thức vận hành

### 21.1. Tài liệu cần bàn giao

- Service description và service owner.
- System landscape, dependency và integration map.
- Architecture/configuration overview.
- Role matrix và access procedure.
- Job/scheduler catalogue.
- Monitoring dashboard và alert catalogue.
- Runbook thường ngày và runbook sự cố.
- Backup/restore/DR procedure.
- Interface support guide và retry policy.
- Data correction/reconciliation procedure.
- Change/release procedure.
- Incident/problem/request workflow.
- Vendor contact, SLA và support entitlement.
- Known error, workaround và open issue.
- Business calendar, close window và cutover constraint.

### 21.2. Runbook phải thực thi được

Một runbook cần có:

- Mục đích và phạm vi.
- Điều kiện trước khi chạy.
- Role/quyền cần thiết.
- Các bước thao tác theo thứ tự.
- Lệnh hoặc màn hình được phép sử dụng nếu có.
- Expected result.
- Cách kiểm tra và bằng chứng.
- Điều kiện dừng/escalation.
- Rollback/recovery.
- Owner, version và ngày hiệu lực.

Runbook không nên chỉ ghi “liên hệ IT” hoặc “chạy lại job”. Phải nêu người liên hệ, dữ kiện cần gửi, điều kiện được phép retry và cách xác nhận job đã hoàn tất.

### 21.3. Knowledge transfer

Chuyển giao tri thức gồm:

- Walkthrough kiến trúc và quy trình.
- Demo có giải thích runbook.
- Reverse shadowing.
- Scenario assessment.
- Q&A và ghi nhận knowledge gap.
- Cập nhật tài liệu theo phản hồi.

Không kết thúc knowledge transfer khi vendor đã trình bày xong. Đội nhận phải thể hiện có thể thực hiện và biết giới hạn trách nhiệm.

### 21.4. Open issue và known error

Mỗi vấn đề còn mở cần:

- Mô tả và tác động.
- Workaround được duyệt.
- Owner và vendor case ID nếu có.
- Severity/priority.
- Due date và next update.
- Điều kiện đóng.
- Nhóm người dùng cần thông báo.

Không giấu open issue trong phụ lục hoặc email rời rạc.

## 22. Đo lường hiệu quả đào tạo và sẵn sàng vận hành

### 22.1. Chỉ số đào tạo

- Tỷ lệ hoàn tất scenario theo role.
- Tỷ lệ đạt competency assessment.
- Tỷ lệ phải đào tạo lại.
- Số training gap theo domain.
- Tỷ lệ runbook được thực hành ít nhất một lần.
- Tỷ lệ site/shift có người được chứng nhận.

### 22.2. Chỉ số vận hành sau bàn giao

- Incident volume theo module và nguyên nhân.
- Mean time to acknowledge/restore.
- Tỷ lệ incident lặp lại.
- Tỷ lệ job/interface thành công.
- Tỷ lệ message retry tạo duplicate (mục tiêu bằng 0).
- Tỷ lệ reconciliation đạt đúng hạn.
- Tỷ lệ request được xử lý đúng SLA.
- Tỷ lệ emergency access được thu hồi đúng hạn.

### 22.3. Đọc chỉ số cùng bối cảnh

Ticket giảm có thể là hệ thống ổn định hơn, nhưng cũng có thể người dùng không biết kênh hỗ trợ. Thời gian xử lý nhanh có thể do workaround tạm thời nhưng làm giảm kiểm soát. Kết hợp số liệu vận hành với đánh giá chất lượng, phản hồi người dùng và kiểm tra tuân thủ.

### 22.4. Điều kiện readiness

Đội vận hành sẵn sàng khi:

- Có owner và backup person cho mỗi dịch vụ trọng yếu.
- Các role đã đạt competency target.
- Runbook được thực hành và cập nhật.
- Có access đúng quyền và emergency procedure.
- Monitoring, alert và ticket routing hoạt động.
- Backup/restore và escalation đã diễn tập.
- Vendor support và SLA đã xác nhận.
- Open issue có owner, workaround và quyết định rủi ro.
- Có lịch trực, kênh liên lạc và cơ chế handover ca.

## 23. Bài tập tự thực hành

**Tình huống:** Đội vận hành ERP vừa tiếp nhận hệ thống sau hypercare. Trong một ca trực, dashboard hiển thị ba cảnh báo:

- Interface WMS gửi message GR-2401 gồm 50 chiếc nhưng timeout khi chờ acknowledgement.
- Batch AP-DAILY-01 có 112 invoice posted, 5 rejected và 3 Processing.
- Báo cáo AR subledger là 12,4 tỷ đồng trong khi GL control account là 12,1 tỷ đồng.

Quản lý kho yêu cầu retry GR-2401 ngay. Finance yêu cầu chạy lại toàn bộ batch AP. Kế toán trưởng đề nghị tạo journal 300 triệu để GL khớp AR. Một approver nghỉ đột xuất và trưởng phòng đề nghị cấp admin cho người thay thế.

**Yêu cầu:**

1. Chỉ định vai trò tham gia từng cảnh báo.
2. Xác định thông tin và log cần thu thập trước khi hành động.
3. Xử lý GR-2401 mà không tạo receipt trùng.
4. Xử lý AP-DAILY-01 theo trạng thái committed/rejected/processing.
5. Điều tra chênh lệch AR/GL và xác định khi nào cần Finance approval.
6. Đánh giá yêu cầu cấp admin và đề xuất quyền tối thiểu.
7. Xây dựng incident timeline, owner, next action và communication update.
8. Nêu evidence cần lưu và điều kiện đóng từng ticket.
9. Xác định bài tập nào cần chuyển thành problem record.
10. Đề xuất nội dung đào tạo bổ sung nếu đội không hoàn thành một số bước.

### 23.1. Gợi ý tự đối chiếu

- Với GR-2401, kiểm tra target document và message ID trước khi retry; nếu đã commit thì đồng bộ acknowledgement, không tạo receipt mới.
- Với AP-DAILY-01, giữ danh sách 112 đã post, 5 rejected và xác định 3 Processing đã commit hay chưa. Không chạy lại toàn batch.
- Với AR/GL, xác minh cutoff, legal entity, currency, batch pending và journal trực tiếp; không tạo journal chỉ để khớp tổng.
- Với quyền khẩn cấp, kiểm tra SoD, phạm vi tác vụ và approver; cấp quyền tối thiểu có thời hạn, thu hồi và review.
- Mỗi ticket cần ID, owner, timestamp, impact, evidence, action và next update.
- Nếu nhiều sự cố cùng nguyên nhân interface, mapping hoặc monitoring, mở problem record và đề xuất cải tiến.
- Đánh giá người học dựa trên quyết định, quyền hạn, kiểm tra commit, evidence và giao tiếp, không chỉ tốc độ.

## 24. Checklist nghiệm thu đào tạo và bàn giao đội vận hành

### Thiết kế và tổ chức đào tạo

- [ ] Có role/competency matrix và mức mục tiêu.
- [ ] Scenario card có trigger, preconditions, inject, expected actions và pass/fail criteria.
- [ ] Lab cô lập, có dữ liệu tổng hợp/mask và quy trình reset.
- [ ] Mỗi học viên dùng tài khoản riêng, role đúng và quyền có thời hạn.
- [ ] Có trainer, evaluator, lịch theo site/shift và kênh hỗ trợ.

### Thực hành và đánh giá

- [ ] Đội vận hành đã thực hành ticket, incident, job, interface và reconciliation.
- [ ] Đã diễn tập security/access và emergency access.
- [ ] Đã thực hành backup/restore trong lab.
- [ ] Đã thực hành handover ca và escalation.
- [ ] Có competency result theo từng người/role.
- [ ] Lỗi nghiêm trọng được đào tạo lại và đánh giá lại.
- [ ] Evidence và training gap được lưu.

### Tài liệu và readiness

- [ ] Runbook có precondition, step, expected result, evidence và rollback.
- [ ] System landscape, integration map, role matrix và support contact được bàn giao.
- [ ] Known error/open issue có owner, workaround và due date.
- [ ] Vendor SLA và escalation path được xác nhận.
- [ ] Monitoring, ticket routing và support roster hoạt động.
- [ ] Backup/restore, DR và continuity được diễn tập.
- [ ] Có owner và backup person cho dịch vụ trọng yếu.

### Sign-off

- [ ] Operations manager xác nhận staffing, SLA và support model.
- [ ] Application/technical/integration/security owner xác nhận runbook và quyền.
- [ ] Business process owner xác nhận quy trình và ngoại lệ.
- [ ] Người nhận đã hoàn thành reverse shadowing hoặc scenario assessment.
- [ ] Open risk được chấp thuận bởi đúng cấp.
- [ ] Có ngày chuyển giao, phạm vi dịch vụ và điều kiện hypercare exit.

**Kết quả cần đạt** là đội vận hành có thể tự xử lý các tình huống phổ biến, biết khi nào phải dừng và escalation, thực hiện đúng quyền, giữ bằng chứng và xác minh dữ liệu sau mỗi hành động. Bàn giao chỉ hoàn tất khi năng lực đã được kiểm chứng bằng thực hành, runbook có thể thực thi và trách nhiệm hỗ trợ sau go-live đã được xác nhận.
