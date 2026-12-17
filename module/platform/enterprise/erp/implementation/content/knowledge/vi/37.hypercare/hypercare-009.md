# Tiêu chí rời hypercare và chuyển đầu mối hỗ trợ

## 1. Mục tiêu và phạm vi

Trong dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp lựa chọn giải pháp ERP, khảo sát chênh lệch, thiết kế quy trình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Sau go-live, hệ thống bước vào giai đoạn hypercare để theo dõi sát hoạt động thực tế, xử lý nhanh vấn đề phát sinh và ổn định quy trình. Khi điều kiện phù hợp, trách nhiệm hỗ trợ được chuyển từ nhóm dự án sang tổ chức vận hành thường xuyên.

Rời hypercare là một quyết định về mức độ sẵn sàng vận hành. Quyết định này cần chứng minh hệ thống ổn định, các quy trình trọng yếu hoạt động đúng, dữ liệu được kiểm soát, lỗi còn lại có phương án, đội hỗ trợ nhận đủ kiến thức và quyền, và các đầu mối chịu trách nhiệm đã chấp nhận bàn giao.

Bài học hướng dẫn:
- Xác định hypercare bắt đầu/kết thúc và phạm vi hỗ trợ tăng cường.
- Xây dựng tiêu chí exit có thể đo lường, gắn với rủi ro và được duyệt trước.
- Đánh giá incident, defect, backlog, dữ liệu, tích hợp và vận hành.
- Chuyển trách nhiệm giữa L1, L2, L3, Process Owner và nhà cung cấp.
- Bàn giao runbook, known errors, monitoring, access, lịch batch và tài liệu.
- Tổ chức sign-off, xử lý ngoại lệ và kế hoạch hỗ trợ sau hypercare.
- Theo dõi chất lượng sau chuyển giao để bảo đảm tổ chức tiếp nhận vận hành độc lập.

## 2. Hypercare là gì?

Hypercare là giai đoạn hỗ trợ tăng cường có thời hạn sau go-live hoặc sau một đợt triển khai lớn. Nhóm dự án, chuyên gia nghiệp vụ, kỹ thuật, đối tác và đội vận hành phối hợp với tần suất cao hơn bình thường để phát hiện và xử lý vấn đề trong điều kiện sử dụng thật.

Hypercare thường có:
- Kênh hỗ trợ ưu tiên và quy trình triage nhanh.
- War room hoặc checkpoint hằng ngày.
- Theo dõi sát giao dịch, interface, batch và số dư.
- Phân công chuyên gia theo process/module.
- Theo dõi incident, defect, workaround và root cause.
- Cập nhật hướng dẫn và knowledge article dựa trên vấn đề thực tế.
- Kế hoạch giảm dần mức hỗ trợ khi hệ thống ổn định.

Hypercare không phải một trạng thái vận hành kéo dài vô hạn. Ngay từ đầu cần xác định thời gian dự kiến, tiêu chí exit, người quyết định và phương án nếu chưa đạt.

## 3. Phân biệt hypercare, warranty và support thường xuyên

| Hoạt động | Mục tiêu | Chủ trì điển hình |
|---|---|---|
| Hypercare | Ổn định sau go-live, xử lý nhanh vấn đề mới phát sinh. | Project/Hypercare Lead phối hợp Operations. |
| Warranty/Defect Warranty | Sửa lỗi thuộc trách nhiệm hợp đồng trong thời hạn bảo hành. | Nhà cung cấp/đối tác theo SOW. |
| Application Support | Hỗ trợ ứng dụng thường xuyên, xử lý incident và service request. | Application Support/L2. |
| Infrastructure/Platform Support | Vận hành hạ tầng, database, network, backup và monitoring. | Infrastructure/Platform Operations. |
| Business Process Ownership | Chịu trách nhiệm quy trình, policy và quyết định nghiệp vụ. | Process Owner/Business Owner. |
| Continuous Improvement | Quản lý cải tiến, thay đổi và tối ưu sau ổn định. | Product/Application Owner và Change Governance. |

Kết thúc hypercare không làm mất nghĩa vụ warranty của đối tác. Một defect được phát hiện sau bàn giao vẫn phải đi theo hợp đồng, severity, SLA và quy trình quản lý lỗi. Bàn giao cũng không chuyển trách nhiệm phê duyệt nghiệp vụ sang đội IT.

## 4. Mục tiêu của quyết định exit

Quyết định rời hypercare phải trả lời được:
1. Hệ thống có vận hành ổn định qua các chu kỳ nghiệp vụ quan trọng không?
2. Các quy trình trọng yếu có đạt kết quả và số liệu đúng không?
3. Incident nghiêm trọng đã được xử lý hoặc có quyết định ngoại lệ hợp lệ chưa?
4. Backlog còn lại có owner, priority, workaround và ngày xử lý không?
5. Đội hỗ trợ thường xuyên có đủ năng lực, quyền và tài liệu không?
6. Monitoring, alert, backup, recovery và escalation có hoạt động không?
7. Process Owner, Data Owner, Security, Finance và Operations đã ký phần trách nhiệm chưa?
8. Có kế hoạch hỗ trợ sau chuyển giao và cơ chế quay lại hỗ trợ tăng cường khi cần không?

Nếu chưa trả lời được bằng chứng cho các câu hỏi trọng yếu, chỉ vì đã hết số ngày hypercare không đủ căn cứ để đóng giai đoạn.

## 5. Nguyên tắc xây dựng exit criteria

Tiêu chí exit cần:
- Được thống nhất trước go-live hoặc trước khi bắt đầu hypercare.
- Gắn với process, module, pháp nhân, site và release cụ thể.
- Có metric, cách tính, nguồn dữ liệu và cửa sổ quan sát.
- Có ngưỡng và owner phê duyệt.
- Phân biệt tiêu chí bắt buộc với tiêu chí theo dõi.
- Có bằng chứng và người xác nhận.
- Xem xét chu kỳ giao dịch đủ đại diện, không chỉ một ngày ít giao dịch.
- Có quy tắc xử lý ngoại lệ và điều kiện quay lại hypercare.

Không dùng một tỷ lệ ticket đóng hoặc số ngày cố định làm tiêu chí duy nhất. Ngưỡng incident, thời gian xử lý, tỷ lệ batch thành công, đối soát và số chu kỳ cần quan sát phải được doanh nghiệp phê duyệt theo rủi ro.

## 6. Các nhóm exit gate

Một bộ exit gate thường bao gồm:

| Nhóm gate | Điều kiện cần chứng minh |
|---|---|
| Business process | Quy trình trọng yếu chạy đúng và owner chấp nhận. |
| Incident/defect | Không còn lỗi nghiêm trọng chưa kiểm soát; backlog có kế hoạch. |
| Data/Finance | Số dư, open items, tồn kho và báo cáo được đối soát. |
| Integration/Batch | Interface, queue, job và retry ổn định. |
| Security/Access | Quyền, SoD, tài khoản đặc quyền và audit đạt. |
| Operations | Monitoring, backup, recovery, capacity và runbook sẵn sàng. |
| Service desk | Ticket routing, priority, SLA, escalation và support roster rõ. |
| Knowledge transfer | Tài liệu và tri thức đã được tiếp nhận, thực hành và xác nhận. |
| Vendor/Contract | Warranty, support obligation và đầu mối đối tác được xác nhận. |
| Governance | Các owner ký và người có thẩm quyền quyết định exit. |

Một gate bắt buộc không đạt có thể ngăn exit dù các gate khác đạt. Không cộng điểm trung bình để bù một rủi ro dữ liệu hoặc bảo mật trọng yếu.

## 7. Đánh giá độ ổn định theo chu kỳ nghiệp vụ

ERP cần được quan sát qua các chu kỳ có ý nghĩa. Ví dụ:
- O2C: đơn bán, giữ chỗ, giao hàng, POD, billing, credit memo và thu tiền.
- P2P: PR/PO, nhận hàng, invoice matching, payment proposal và đối chiếu ngân hàng.
- R2R: subledger posting, journal, reconciliation, close và báo cáo.
- Inventory: nhập, xuất, chuyển kho, kiểm kê và hàng trả.
- Fixed Assets: ghi tăng, khấu hao, điều chuyển và thanh lý.
- Payroll/HCM nếu thuộc scope: tính lương, phê duyệt, posting và thanh toán.
- Reporting: refresh, KPI, drill-down và phân quyền.

Exit không nhất thiết phải chờ hết một năm tài chính, nhưng phải có bằng chứng đủ cho những chu kỳ trọng yếu thuộc phạm vi. Nếu chưa diễn ra kỳ đóng sổ, cần ghi rõ giới hạn và kế hoạch hỗ trợ đặc biệt cho kỳ đầu tiên.

## 8. Chỉ số incident và defect

Theo dõi tối thiểu:
- Số incident theo severity và process.
- Incident mới, đang mở, đã giải quyết và reopen.
- Tuổi ticket và số ticket quá SLA.
- Mean/median time to acknowledge và restore.
- Tỷ lệ xử lý đúng SLA.
- Số incident lặp lại cùng root cause.
- Số defect có workaround và không có workaround.
- Số lỗi ảnh hưởng dữ liệu, tài chính, quyền hoặc báo cáo.
- Tỷ lệ ticket chuyển đúng nhóm ngay lần đầu.
- Xu hướng ticket theo ngày/tuần và theo lượng giao dịch.

Không chỉ nhìn số ticket giảm. Ticket có thể giảm vì người dùng ngừng báo lỗi hoặc chuyển sang xử lý ngoài hệ thống. Cần kết hợp ticket với telemetry, đối soát và phản hồi của người dùng.

## 9. Severity, priority và điều kiện lỗi còn mở

Doanh nghiệp cần định nghĩa severity theo tác động, ví dụ:
- **Sev 1/Critical:** ngừng quy trình trọng yếu, rủi ro mất dữ liệu/giao dịch, sai số dư trọng yếu, vi phạm bảo mật hoặc không có workaround an toàn.
- **Sev 2/High:** ảnh hưởng lớn tới một nhóm/quy trình, workaround hạn chế hoặc cần xử lý nhanh.
- **Sev 3/Medium:** ảnh hưởng cục bộ, có workaround phù hợp.
- **Sev 4/Low:** lỗi nhỏ, yêu cầu cải tiến hoặc vấn đề ít tác động.

Ngưỡng exit tham chiếu:
- Không còn Sev 1/Critical chưa giải quyết.
- Sev 2/High còn mở chỉ được chấp nhận khi có owner, workaround an toàn, đánh giá rủi ro, deadline và phê duyệt đúng thẩm quyền.
- Sev 3/4 được đưa vào backlog thường xuyên với priority và release dự kiến.
- Không còn ticket quá SLA mà chưa có action hoặc thông báo.
- Không có incident lặp lại chưa xác định root cause đối với quy trình trọng yếu.

Mức severity và ngưỡng cụ thể phải dùng định nghĩa ITSM của tổ chức. Không hạ severity để đủ điều kiện exit.

## 10. Quản lý backlog sau hypercare

Backlog còn lại cần được phân loại:
- Defect thuộc warranty của vendor.
- Incident cần xử lý ngay.
- Problem cần root cause analysis.
- Service request.
- Enhancement/change request.
- Data cleanup hoặc reconciliation action.
- Training/documentation gap.
- Technical debt hoặc capacity improvement.

Mỗi item cần ID, mô tả, business impact, severity/priority, owner, target date, workaround, dependency, release dự kiến và người chấp nhận rủi ro nếu có.

Không chuyển ticket đang mở sang queue chung mà không có owner tiếp nhận. Khi chuyển trạng thái hoặc nhóm hỗ trợ, giữ nguyên lịch sử, SLA và liên kết incident/problem/change.

## 11. Đối soát dữ liệu và tài chính trước exit

Data/Finance gate cần chứng minh:
- Opening balances và số dư hiện tại khớp theo tiêu chí.
- AR/AP open items đúng partner, chứng từ, due date, currency và amount.
- Inventory đúng item, warehouse, location, lot/serial, status, quantity và value.
- Bank/cash khớp sao kê và receipt/payment status.
- Fixed asset đúng nguyên giá, hao mòn và giá trị còn lại.
- Subledger khớp GL theo account, company code, ledger, currency và period.
- Không có giao dịch Unknown, duplicate hoặc pending không có owner.
- Các giao dịch điều chỉnh sau cutover có chứng từ và phê duyệt.

Nếu số liệu đang chờ xác nhận từ Finance hoặc Data Owner, chưa thể coi gate đã đạt. Một dashboard tổng hợp cân không thay thế đối chiếu theo đối tượng.

## 12. Ổn định tích hợp, batch và tác vụ nền

Integration/Operations gate cần kiểm tra:
- Interface catalog có owner và support contact.
- Endpoint, certificate, credential và expiry được quản lý.
- Queue depth và oldest message age nằm trong ngưỡng.
- Dead-letter và failed message được xử lý hoặc có owner.
- Retry không tạo giao dịch trùng.
- Message Unknown có cơ chế inquiry/reconciliation.
- Batch/job chạy đúng lịch và hoàn thành trong cửa sổ.
- File inbound/outbound được đối chiếu số lượng và checksum khi áp dụng.
- Alert khi job/interface lỗi được gửi đúng nhóm.
- Monitoring có dashboard, log và correlation ID.
- Có lịch bảo trì và quy trình xoay credential.

Một interface có thể “xanh” trên dashboard nhưng vẫn bỏ sót message nghiệp vụ. Cần đối chiếu số message nguồn, message đích và chứng từ thực tế.

## 13. Security, quyền truy cập và SoD

Trước khi rời hypercare:
- Quyền production của đội dự án/đối tác được rà soát và thu hồi hoặc chuyển theo phê duyệt.
- Tài khoản đặc quyền có owner, thời hạn, MFA và audit theo policy.
- User thuộc đúng company code, plant, warehouse và data scope.
- Role maker/checker và SoD được xác nhận.
- Tài khoản service/API có owner, rotation và secret storage.
- Tài khoản nghỉ việc hoặc không còn nhiệm vụ bị thu hồi.
- Quyền support tạm thời có expiry.
- Audit log được giữ và có người giám sát.
- Security incident và exception còn mở được xử lý đúng governance.

Không để nhóm hypercare giữ quyền admin vô thời hạn chỉ vì bàn giao chưa hoàn tất. Quyền hỗ trợ sau chuyển giao phải tối thiểu và được cấp theo quy trình.

## 14. Monitoring, backup, recovery và capacity

Operations cần chứng minh có thể phát hiện và xử lý sự cố:
- Application availability và response time.
- CPU, memory, database, storage và connection pool.
- Interface/queue/job status.
- Batch duration và failed record.
- Certificate/secret expiry.
- Backup success và backup retention.
- Restore test và recovery procedure.
- RTO/RPO theo mức dịch vụ đã duyệt.
- Capacity trend và ngưỡng cảnh báo.
- Alert routing, on-call và escalation.

Không coi backup job thành công là bằng chứng restore được. Cần có bằng chứng khôi phục hoặc drill phù hợp. Nếu chưa thực hiện full DR test, ghi rõ giới hạn, risk owner và kế hoạch.

## 15. Mô hình hỗ trợ L1, L2 và L3

Một mô hình phổ biến:

| Cấp hỗ trợ | Trách nhiệm | Ví dụ |
|---|---|---|
| L1 Service Desk | Tiếp nhận, phân loại, xác thực người dùng, hướng dẫn cơ bản, ghi ticket và điều phối. | Không đăng nhập, yêu cầu quyền, câu hỏi thao tác. |
| L2 Application/Process Support | Phân tích nghiệp vụ/ứng dụng, cấu hình được phép, dữ liệu và xử lý lỗi thường gặp. | Đơn bị hold, invoice matching, lỗi báo cáo. |
| L3 Product/Vendor/Engineering | Phân tích code, kiến trúc, lỗi phức tạp, sửa sản phẩm hoặc middleware. | Defect phần mềm, lỗi API, database, performance. |
| Process/Data/Security Owner | Quyết định nghiệp vụ, dữ liệu, quyền và chấp nhận rủi ro trong thẩm quyền. | Phê duyệt ngoại lệ, mapping, SoD. |

L1/L2/L3 không thay thế ownership nghiệp vụ. Ví dụ, L2 có thể phân tích sai số dư AR nhưng Finance Controller quyết định cách xử lý kế toán.

## 16. RACI cho bàn giao hỗ trợ

| Hoạt động | Hypercare Lead | L1 Service Desk | L2 App Support | L3 Vendor/Engineering | Process Owner | Operations |
|---|---|---|---|---|---|---|
| Triage incident | A/R | R | C | C | C | C |
| Xử lý yêu cầu cơ bản | C | A/R | C | I | I | I |
| Phân tích lỗi ứng dụng | C | C | A/R | R | C | C |
| Sửa defect sản phẩm | C | I | C | A/R | C | C |
| Chấp nhận workaround nghiệp vụ | C | I | C | C | A/R | I |
| Monitoring/backup | C | I | C | C | I | A/R |
| Knowledge transfer | A/R | R | R | R | C | C |
| Exit recommendation | R | C | C | C | C | C |
| Exit approval | C | I | C | C | A/R theo governance | A/R theo service ownership |

RACI phải điều chỉnh theo tổ chức. Mỗi hoạt động cần một Accountable rõ ràng. Service Owner hoặc người được ủy quyền phê duyệt nhận dịch vụ; Process Owner ký phần nghiệp vụ; không để Hypercare Lead tự chấp nhận thay tất cả bên.

## 17. Quy trình incident sau khi chuyển giao

Quy trình tham chiếu:
1. Người dùng báo sự cố qua kênh chính thức.
2. L1 xác thực người dùng, ghi impact, thời điểm, quy trình và chứng từ.
3. L1 phân loại severity/priority và kiểm tra known error.
4. L1 xử lý hướng dẫn cơ bản hoặc chuyển L2 theo routing.
5. L2 phân tích log, dữ liệu và cấu hình trong phạm vi quyền.
6. Nếu cần, L2 chuyển L3/vendor kèm evidence và reproduction steps.
7. Process/Data/Security Owner tham gia khi cần quyết định nghiệp vụ hoặc kiểm soát.
8. Khôi phục dịch vụ, xác nhận với người dùng và ghi workaround.
9. Đóng incident theo tiêu chí; mở problem nếu có nguy cơ lặp.
10. Cập nhật knowledge article/runbook nếu có tri thức mới.

Không đóng incident chỉ vì đã chuyển ticket cho vendor. Incident chỉ được đóng theo quy tắc service desk sau khi khôi phục hoặc có quyết định xử lý rõ ràng.

## 18. Problem management và known error

Hypercare thường phát hiện nhóm incident có cùng nguyên nhân. Trước khi kết thúc, cần:
- Gom incident liên quan vào problem record.
- Xác định root cause đã xác minh hoặc ghi rõ còn giả thuyết.
- Đánh giá phạm vi ảnh hưởng.
- Ghi workaround đã kiểm chứng và giới hạn.
- Gán owner và target fix.
- Liên kết change/release nếu cần sửa.
- Cập nhật known error article và hướng dẫn L1/L2.
- Theo dõi recurrence sau chuyển giao.

Không gọi workaround là permanent fix. Không đưa một workaround có rủi ro tài chính hoặc bảo mật vào knowledge base như hướng dẫn mặc định nếu chưa được owner phê duyệt.

## 19. Runbook và tài liệu vận hành phải bàn giao

Gói runbook tối thiểu:
- System landscape và dependency map.
- Application/service owner và support contacts.
- Start/stop/restart procedure theo quyền.
- Interface catalog, endpoint reference và certificate owner.
- Batch/job schedule và recovery.
- Monitoring dashboard, alert rule và threshold.
- Backup/restore, DR và escalation.
- User/role provisioning và access review.
- Data reconciliation và period close checklist.
- Incident, problem, change và release procedure.
- Known errors, workaround và vendor case process.
- Cutover/hypercare retrospective và open action list.

Runbook phải có version, owner, ngày hiệu lực, approver và ngày review. Không lưu password/token trong runbook; tham chiếu secret manager được phê duyệt.

## 20. Knowledge transfer và kiểm tra năng lực tiếp nhận

Không coi việc gửi tài liệu hoặc tổ chức một buổi trình bày là hoàn tất knowledge transfer.

Quy trình:
- Walkthrough kiến trúc, process, interface và vận hành.
- Shadowing: đội nhận quan sát đội hypercare xử lý.
- Reverse shadowing: đội nhận tự xử lý, đội hypercare quan sát.
- Tabletop exercise cho incident nghiêm trọng.
- Thử khôi phục batch/interface và đối chiếu.
- Kiểm tra khả năng tìm known error và runbook.
- Xác nhận escalation và liên hệ vendor.
- Ghi câu hỏi, gap và action owner.
- Sign-off competency theo vai trò.

Đội nhận cần chứng minh có thể thực hiện các tác vụ trong phạm vi được giao. Nếu vẫn cần chuyên gia dự án làm thay, bàn giao chưa hoàn tất.

## 21. Service level, support hours và escalation

Trước exit, cần thống nhất:
- Kênh tiếp nhận và giờ hỗ trợ.
- Lịch on-call và ngày nghỉ.
- SLA response/restore theo severity.
- Priority matrix và cách tính thời gian SLA.
- Escalation khi quá SLA hoặc ảnh hưởng nhiều đơn vị.
- Vendor support entitlement và contract reference.
- Người liên hệ nghiệp vụ ngoài giờ.
- Kênh thông báo incident diện rộng.
- Quy trình major incident và post-incident review.
- Cách chuyển ticket đang mở khi đổi queue/owner.

SLA cần phù hợp mức độ quan trọng của quy trình và hợp đồng. Không sao chép SLA của hypercare sang support thường xuyên nếu năng lực và giờ trực khác nhau.

## 22. Đào tạo người dùng và support team sau go-live

Đánh giá hai nhóm:
- **End users/key users:** biết thực hiện quy trình, nhận diện lỗi và gửi ticket có đủ thông tin.
- **Support team:** biết triage, tìm log, tra known error, kiểm tra trạng thái, chuyển cấp và xác nhận khôi phục.

Tài liệu và đào tạo cần phù hợp version đang vận hành. Cập nhật FAQ dựa trên câu hỏi thực tế; phân biệt lỗi thao tác, thiếu quyền, dữ liệu sai và defect hệ thống. Theo dõi nhóm người dùng cần đào tạo bổ sung nếu incident tập trung ở một quy trình hoặc site.

## 23. Quản lý vendor và warranty sau bàn giao

Trước exit:
- Xác nhận danh sách defect thuộc warranty và thời hạn.
- Xác nhận severity, SLA và quy trình mở vendor case.
- Chỉ định vendor service manager và escalation contact.
- Bàn giao ticket, log, reproduction steps và evidence.
- Xác định deliverable tài liệu còn thiếu.
- Xác nhận quyền truy cập từ xa và cách phê duyệt.
- Xác nhận license, support contract và giờ hỗ trợ.
- Xác định ai phê duyệt transport/release hoặc sửa production.
- Chốt cách xử lý khi vendor không đáp ứng SLA.

Không phụ thuộc vào một cá nhân consultant. Tổ chức nhận cần biết kênh mở case, mã hợp đồng và người có quyền escalation.

## 24. Dashboard readiness và exit metrics

Dashboard nên theo dõi theo process/module/site:
- Incident theo severity và xu hướng.
- SLA response/restore và reopen rate.
- Defect backlog theo priority, owner và tuổi.
- Số incident lặp lại và problem chưa có root cause.
- Batch success, duration và failure.
- Interface success, queue depth, oldest age và dead-letter.
- Data reconciliation status và open exceptions.
- Security/access review và privileged account.
- Backup/restore, monitoring và capacity.
- Knowledge transfer completion và runbook acceptance.
- Training/competency sign-off.
- Ticket routing và readiness của L1/L2/L3.
- Gate status, approver và exception.

Dashboard phải chỉ ra nguồn số liệu, cửa sổ đo và ngưỡng. Không dùng đèn xanh nếu dữ liệu metric chưa được cập nhật hoặc một gate bắt buộc chưa có xác nhận.

## 25. Định nghĩa ngưỡng và cửa sổ quan sát

Mỗi metric exit cần mô tả:

| Thành phần | Câu hỏi |
|---|---|
| Metric | Đo điều gì? |
| Population | Process, module, site và ticket nào thuộc phạm vi? |
| Measurement window | Quan sát từ ngày nào đến ngày nào, qua bao nhiêu chu kỳ? |
| Threshold | Giá trị đạt/không đạt là bao nhiêu? |
| Data source | ITSM, monitoring, ERP report, reconciliation hay log? |
| Owner | Ai phê duyệt ngưỡng và xác nhận kết quả? |
| Exception | Điều kiện nào được chấp nhận có kiểm soát? |
| Evidence | Báo cáo, log, ticket và sign-off nào chứng minh? |

Ví dụ ngưỡng có thể là “không còn Sev1 mở”, “tỷ lệ job thành công đạt mức đã phê duyệt trong 10 ngày làm việc”, hoặc “đối soát AR/AP không có sai lệch khóa và amount”. Đây là ví dụ cách viết, không phải chuẩn chung cho mọi ERP. Doanh nghiệp phải chốt ngưỡng trước khi đánh giá exit.

## 26. Kế hoạch giảm dần hypercare

Không nên tắt hỗ trợ tăng cường đột ngột. Có thể dùng các bước:
1. **High-touch:** war room, triage nhiều lần mỗi ngày, chuyên gia trực theo process.
2. **Stabilizing:** giảm tần suất war room, L1/L2 chủ động xử lý, L3 hỗ trợ theo escalation.
3. **Transition:** đội vận hành dẫn dắt; hypercare quan sát và hỗ trợ khi được yêu cầu.
4. **Exit:** service owner nhận trách nhiệm, backlog và exception đã được bàn giao.
5. **Post-exit review:** theo dõi ngắn hạn để xác nhận không có dấu hiệu suy giảm.

Mỗi bước cần entry/exit criteria riêng. Nếu metric xấu đi hoặc phát sinh incident nghiêm trọng, quay lại mức hỗ trợ cao hơn theo quyền quyết định đã thống nhất.

## 27. Quy trình ra quyết định exit

Quy trình tham chiếu:
1. Hypercare Lead chuẩn bị dashboard, backlog và evidence.
2. L1/L2/L3 xác nhận quy trình support và khả năng xử lý.
3. Process Owner xác nhận các quy trình nghiệp vụ.
4. Finance/Data Owner ký số dư và đối soát.
5. Integration/Operations xác nhận interface, batch, monitoring và recovery.
6. Security xác nhận quyền và SoD.
7. Vendor xác nhận warranty và open case.
8. Service Owner đánh giá khả năng tiếp nhận.
9. Project Manager ghi nhận rủi ro, dependency và kế hoạch còn lại.
10. Steering Committee/Change Authority hoặc người được ủy quyền phê duyệt exit.

Nếu một gate chưa đạt, quyết định là tiếp tục hypercare, hoãn exit hoặc chấp nhận ngoại lệ có kiểm soát đúng thẩm quyền. Ghi rõ ngày xem xét lại và action owner.

## 28. Điều kiện quay lại hypercare sau exit

Sau bàn giao có thể xuất hiện incident nghiêm trọng hoặc suy giảm dịch vụ. Cần quy định trigger để tái kích hoạt hỗ trợ tăng cường, ví dụ:
- Incident Sev1/Critical hoặc ảnh hưởng diện rộng.
- Sai lệch dữ liệu/tài chính vượt guardrail.
- Queue hoặc batch backlog vượt ngưỡng trong thời gian đã định.
- Lỗi lặp lại cùng root cause sau release.
- Không có đủ năng lực L1/L2 để khôi phục trong SLA.
- Sự cố bảo mật hoặc nghi ngờ mất dữ liệu.

Quy trình re-entry cần có người quyết định, thời hạn, nguồn lực dự phòng, phạm vi, kênh war room và điều kiện thoát lại. Không dùng re-entry để thay thế problem management hoặc quy trình major incident.

## 29. Handover pack và biên bản tiếp nhận

Hồ sơ bàn giao tối thiểu:
- Service description, scope, architecture và dependency.
- Danh sách module/process/site và business owner.
- Support model, RACI, contact và on-call roster.
- SLA, priority matrix và escalation path.
- Runbook, monitoring, batch, interface và recovery.
- Known errors, open incidents, defects và problems.
- Change/release calendar và warranty cases.
- Data reconciliation, close checklist và exception.
- Access matrix, privileged accounts và access review.
- Training records, competency sign-off và knowledge transfer.
- Backup/restore evidence và DR limitation.
- Hypercare metrics, exit decision và action register.

Biên bản cần nêu người bàn giao, người nhận, phạm vi, version, ngày hiệu lực, điều kiện còn mở và người chấp nhận.

## 30. Ví dụ exit gate cho luồng Order-to-Cash

Một công ty triển khai ERP cho O2C. Trước khi exit, Process Owner, Warehouse, Transport, AR và Finance cùng xác nhận:
- Sales order được tạo và duyệt theo policy.
- Reservation/picking/dispatch khớp theo SKU, location và quantity.
- POD dùng actual receipt timestamp và lịch hẹn đã duyệt.
- Billing không lập trùng cho delivery.
- Return/credit memo tham chiếu chứng từ gốc và không giảm AR hai lần.
- Cash receipt phân bổ đúng customer/invoice.
- Revenue, COGS, inventory, AR và GL được đối chiếu.
- WMS/TMS event duplicate hoặc đến muộn không tạo tác động lặp.
- Incident còn lại có owner và workaround được duyệt.
- Key User biết mở ticket và L1/L2 biết tra cứu chuỗi chứng từ.

Nếu tổng AR đúng nhưng một customer bị gán nhầm open item, gate dữ liệu chưa đạt. Nếu một POD đến muộn nhưng đã có quy trình xử lý và không ảnh hưởng billing/control, có thể đánh giá theo threshold và risk approval đã duyệt.

## 31. Ví dụ exit gate cho P2P và ngân hàng

Với P2P, cần xác nhận:
- Vendor master và tài khoản người thụ hưởng được kiểm soát maker-checker.
- PO, GR và invoice matching đúng quantity/value.
- Payment maker/checker tách biệt.
- Timeout không dẫn tới gửi lại khoản đã bị debit.
- Rejected payment có lịch sử và replacement link đúng.
- Bank statement được deduplicate.
- AP open item và GL clearing đúng.
- L1/L2 có hướng dẫn tra cứu payment Unknown và escalation tới Treasury/Bank Integration.

Không rời hypercare nếu còn khoản payment Unknown có rủi ro gửi trùng hoặc không có người chịu trách nhiệm tra cứu.

## 32. Xử lý ngoại lệ khi chưa đạt đủ tiêu chí

Ngoại lệ chỉ nên xem xét khi:
- Không vi phạm luật, chính sách bắt buộc hoặc guardrail không được miễn.
- Tác động và xác suất rủi ro đã được đánh giá.
- Có workaround an toàn đã kiểm chứng.
- Có owner, deadline và kế hoạch khắc phục.
- Có giám sát hoặc kiểm soát bù đắp.
- Business/Control/Service Owner có thẩm quyền chấp nhận.
- Ngoại lệ được ghi trong exit decision và backlog.
- Có trigger tái đánh giá hoặc re-entry nếu rủi ro tăng.

Không dùng ngoại lệ để che lỗi Critical, mất dữ liệu, sai số dư trọng yếu, truy cập trái phép hoặc payment duplicate. Nếu rủi ro không thể kiểm soát, tiếp tục hypercare.

## 33. Mẫu biên bản exit hypercare

~~~text
Project / Release / Legal Entity:
Hypercare start date:
Proposed exit date:
Service / process scope:
Environment / version:

Exit gate:
- Business process:
- Incident / defect:
- Data / Finance reconciliation:
- Integration / batch:
- Security / SoD:
- Monitoring / backup / recovery:
- Service desk / SLA:
- Knowledge transfer / runbook:
- Vendor warranty:
- Operations readiness:

Measurement window:
Metric source and threshold version:
Actual results:
Open incidents / defects / problems:
Accepted exceptions:
Risk owner and due date:
Re-entry trigger:

Handover pack version:
L1 receiving owner:
L2 receiving owner:
L3/vendor contact:
Service Owner:
Process Owner sign-off:
Finance/Data sign-off:
Security sign-off:
Operations sign-off:
Hypercare Lead:
Decision authority:
Decision: EXIT / EXTEND / EXIT WITH APPROVED EXCEPTION
Decision date and time:
Next review:
~~~

Biên bản phải liên kết ticket, report và run ID; không chỉ ghi nhận chữ ký chung.

## 34. Checklist nghiệm thu rời hypercare

- [ ] Exit criteria và ngưỡng đã được phê duyệt trước.
- [ ] Đã quan sát đủ chu kỳ nghiệp vụ trọng yếu trong phạm vi.
- [ ] Không còn Sev1/Critical chưa xử lý.
- [ ] Sev2/High còn mở có owner, workaround, risk acceptance và deadline.
- [ ] Incident lặp lại đã có problem/root cause hoặc kế hoạch rõ.
- [ ] AR/AP, inventory, bank, fixed asset và GL đối chiếu đạt theo scope.
- [ ] Không có Unknown/duplicate/pending transaction không có owner.
- [ ] Interface, queue, batch và job ổn định theo ngưỡng.
- [ ] Monitoring, alert, backup, restore và recovery được xác nhận.
- [ ] Security, SoD, service account và quyền đối tác được rà soát.
- [ ] L1/L2/L3, on-call, SLA và escalation sẵn sàng.
- [ ] Runbook, known error, architecture và contact list được bàn giao.
- [ ] Reverse shadowing/tabletop hoặc kiểm tra năng lực tiếp nhận hoàn tất.
- [ ] Vendor warranty, open case và support contract được xác nhận.
- [ ] Dashboard và backlog có owner, nguồn dữ liệu và ngày cập nhật.
- [ ] Process, Finance, Data, Security và Operations ký phần trách nhiệm.
- [ ] Service Owner và decision authority phê duyệt exit.
- [ ] Có kế hoạch post-exit review và trigger re-entry.

## 35. Checklist cho đội hỗ trợ tiếp nhận

- [ ] Biết service scope, module, process, site và business owner.
- [ ] Có quyền truy cập đúng mức và biết quy trình xin quyền.
- [ ] Biết nhận ticket, phân loại severity/priority và tính SLA.
- [ ] Biết tra cứu chứng từ, correlation ID, interface và batch log.
- [ ] Biết dùng runbook và known error.
- [ ] Biết khi nào chuyển L2, L3, Vendor, Finance, Security hoặc Process Owner.
- [ ] Biết xử lý payment Unknown, duplicate event và queue backlog theo hướng dẫn.
- [ ] Biết monitoring, backup/restore và escalation ngoài giờ.
- [ ] Biết danh sách defect/problem/warranty còn mở.
- [ ] Đã thực hành reverse shadowing hoặc tabletop.
- [ ] Có lịch review sau bàn giao và kênh re-entry hypercare.

**Kết luận:** rời hypercare chỉ phù hợp khi hệ thống đã ổn định qua các chu kỳ nghiệp vụ đại diện, dữ liệu và kiểm soát trọng yếu được xác nhận, backlog còn lại có chủ sở hữu và kế hoạch, và đội hỗ trợ thường xuyên chứng minh có thể tiếp nhận công việc. Việc bàn giao phải chuyển cả trách nhiệm, tri thức, quyền, quy trình incident, monitoring, runbook và nghĩa vụ warranty. Exit là quyết định có bằng chứng của Process Owner, Finance/Data, Security, Operations và Service Owner; không chỉ là kết thúc lịch hỗ trợ tăng cường. Cần duy trì post-exit review và điều kiện tái kích hoạt hypercare để xử lý kịp thời nếu rủi ro hoặc mức độ sự cố tăng trở lại.
