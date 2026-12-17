# Xác nhận điều kiện chuyển sang hỗ trợ và vận hành thường xuyên

## 1. Mục tiêu và bối cảnh

Khi dự án ERP hoàn thành triển khai và hệ thống bắt đầu phục vụ nghiệp vụ, trách nhiệm phải chuyển từ nhóm dự án sang tổ chức vận hành một cách có kiểm soát. Đội vận hành cần biết hệ thống đang chạy phiên bản nào, quy trình nào thuộc phạm vi hỗ trợ, ai sở hữu từng dịch vụ, cách tiếp nhận và xử lý sự cố, cách phát hành thay đổi, cách khôi phục dữ liệu và cách liên hệ nhà cung cấp khi vượt khả năng nội bộ.

Một quyết định chuyển giao thiếu bằng chứng có thể khiến hệ thống được mở cho người dùng nhưng không có người chịu trách nhiệm khi lỗi xảy ra. Runbook có thể chưa hoàn chỉnh, quyền production chưa được cấp, cảnh báo chưa có người nhận, backup chưa từng restore thử, hoặc hợp đồng hỗ trợ của nhà cung cấp chưa có hiệu lực. Khi đó, dự án đã “go-live” nhưng dịch vụ chưa thực sự sẵn sàng để vận hành thường xuyên.

Bài học này hướng dẫn xác nhận điều kiện chuyển từ dự án ERP sang hỗ trợ và vận hành thường xuyên. Trọng tâm là xác định phạm vi dịch vụ, quyền sở hữu, mô hình hỗ trợ, tài liệu và cấu hình, kiểm soát truy cập, giám sát, backup/DR, knowledge transfer, hypercare và tiêu chí nghiệm thu vận hành.

Sau bài học, người học có thể:

- Phân biệt nghiệm thu dự án, nghiệm thu dịch vụ và kết thúc hypercare.
- Xác định phạm vi, owner và ranh giới trách nhiệm vận hành.
- Thiết kế mô hình hỗ trợ L1/L2/L3 và cơ chế escalation.
- Xác nhận SLA, OLA, lịch trực và hợp đồng hỗ trợ.
- Kiểm tra CMDB/service catalog, tài liệu as-built và runbook.
- Xác nhận quyền truy cập, service account, secret và phân tách nhiệm vụ.
- Kiểm tra monitoring, alert, batch, interface và quy trình incident.
- Xác nhận backup, restore, RPO/RTO và khả năng DR.
- Đánh giá knowledge transfer bằng shadow và reverse shadow.
- Quản lý known issue, technical debt và rủi ro còn lại.
- Xác định điều kiện bắt đầu, duy trì và kết thúc hypercare.
- Lập hồ sơ sign-off để chuyển trách nhiệm sang vận hành thường xuyên.

## 2. Phân biệt ba quyết định: nghiệm thu dự án, chuyển giao dịch vụ và đóng hypercare

Ba quyết định có liên quan nhưng không thay thế cho nhau.

| Quyết định | Câu hỏi được trả lời | Bên chịu trách nhiệm chính |
| --- | --- | --- |
| Project acceptance | Phạm vi, deliverable và tiêu chí hợp đồng của dự án đã hoàn thành chưa? | Sponsor/Project Board và Business Owner |
| Operational service acceptance | Đội vận hành có thể tiếp nhận, hỗ trợ và duy trì dịch vụ theo mức đã thống nhất không? | Service Owner/IT Operations |
| Hypercare exit | Dịch vụ đã ổn định đủ để chuyển từ hỗ trợ tăng cường sang mô hình thường xuyên chưa? | Service Owner, Process Owner và Change/Project Lead |

Dự án có thể được nghiệm thu về phạm vi nhưng vẫn còn một số điều kiện vận hành phải hoàn tất trước khi chuyển trách nhiệm. Dịch vụ có thể được chấp nhận có điều kiện để bắt đầu hypercare, trong khi một số tài liệu hoặc cải tiến mức thấp tiếp tục được xử lý theo kế hoạch. Hypercare chỉ kết thúc khi tiêu chí ổn định và năng lực hỗ trợ thường xuyên được chứng minh.

### 2.1. Không dùng một chữ ký thay cho mọi quyết định

- Business Owner xác nhận quy trình và kết quả nghiệp vụ.
- Project Sponsor xác nhận deliverable và quyết định dự án.
- Service Owner xác nhận dịch vụ có thể vận hành theo mô hình hỗ trợ.
- Security/IAM xác nhận kiểm soát truy cập.
- Infrastructure/Platform xác nhận nền tảng, backup và monitoring.
- Process Owner xác nhận trách nhiệm nghiệp vụ và xử lý ngoại lệ.

Nếu cùng một người giữ nhiều vai trò, hồ sơ vẫn phải thể hiện rõ họ ký ở tư cách nào và xác nhận tiêu chí nào.

## 3. Xác định dịch vụ ERP được chuyển giao

Trước khi ký, cần mô tả dịch vụ đủ rõ để Service Desk và người dùng biết phạm vi được hỗ trợ.

### 3.1. Service definition

Một service definition nên có:

- Tên dịch vụ và mô tả mục đích.
- Phân hệ/quy trình: P2P, O2C, Inventory, Finance, Manufacturing...
- Pháp nhân, địa điểm, plant, kho và nhóm người dùng.
- Môi trường: production, non-production và DR.
- Giờ hoạt động, ngày nghỉ và thời gian hỗ trợ.
- Mức độ criticality và tác động khi gián đoạn.
- Service Owner và Process Owner.
- Nhà cung cấp/đối tác tham gia.
- Phụ thuộc vào identity, network, database, middleware, bank, tax hoặc dịch vụ ngoài.
- Kênh yêu cầu hỗ trợ và phạm vi loại trừ.

### 3.2. Ranh giới dịch vụ

Ghi rõ thành phần nào do doanh nghiệp quản lý, thành phần nào do vendor/SI/cloud provider quản lý. Ví dụ, đội nội bộ có thể sở hữu cấu hình ERP và interface, trong khi vendor sở hữu platform SaaS hoặc database managed service. Không giao trách nhiệm xử lý sự cố vượt quyền kiểm soát của một bên mà không có cơ chế escalation và hợp đồng hỗ trợ tương ứng.

### 3.3. Service catalog và CMDB

Service catalog mô tả dịch vụ người dùng có thể yêu cầu hoặc sử dụng. CMDB hoặc repository cấu hình lưu các thành phần kỹ thuật và quan hệ phụ thuộc. Cả hai cần có owner và quy trình cập nhật.

Thông tin tối thiểu:

- Service ID, tên, mô tả và trạng thái.
- Service Owner và support group.
- Business service/process được hỗ trợ.
- Application/component và environment.
- Database, integration, network zone và external dependency.
- Criticality, support hours và SLA.
- Runbook, architecture diagram và monitoring dashboard.
- Vendor contract và escalation contact.
- Ngày cập nhật và nguồn xác nhận.

## 4. Mô hình hỗ trợ và phân định trách nhiệm

Mô hình phổ biến chia hỗ trợ thành nhiều tầng. Tên nhóm và số tầng có thể khác theo tổ chức, nhưng cần quy định rõ ai tiếp nhận, ai điều tra và ai có quyền thay đổi.

| Tầng | Trách nhiệm điển hình | Ví dụ |
| --- | --- | --- |
| L1 – Service Desk | Tiếp nhận, phân loại, kiểm tra thông tin, hướng dẫn cơ bản, cập nhật người dùng | Không đăng nhập, cách gửi yêu cầu, tra cứu trạng thái ticket |
| L2 – Application/Functional Support | Phân tích quy trình, cấu hình trong phạm vi, dữ liệu và lỗi ứng dụng | PO không chuyển trạng thái, invoice bị hold, lỗi posting |
| L2 – Technical/Platform | Hạ tầng, database, network, job, monitoring và hiệu năng | Job thất bại, dung lượng, kết nối, queue backlog |
| L3 – Vendor/Engineering | Lỗi sản phẩm, code, defect phức tạp hoặc hỗ trợ chuyên sâu | Bug ERP core, lỗi extension, patch từ vendor |
| Process Owner/Business SME | Quyết định chính sách, quy trình và ngoại lệ nghiệp vụ | Chấp thuận xử lý ngoại lệ, xác nhận tác động nghiệp vụ |
| Security/IAM | Truy cập, SoD, incident bảo mật và quyền đặc biệt | Role sai, nghi ngờ lộ dữ liệu, service account |

### 4.1. RACI cho hoạt động thường xuyên

| Hoạt động | Service Desk | App/Platform Ops | Process Owner | Security | Vendor |
| --- | --- | --- | --- | --- | --- |
| Tiếp nhận và phân loại ticket | R | C | I | I | I |
| Điều tra lỗi ứng dụng | C | R | C | C | A/R theo hợp đồng |
| Quyết định ngoại lệ nghiệp vụ | I | C | A/R | C | C |
| Cấp quyền production | I | C | A theo quy trình | R | I |
| Phát hành thay đổi | I | R | A nghiệp vụ | C | R/C |
| Incident bảo mật | C | R | I | A/R | C |
| Backup/restore | I | R/A | I | C | R/C theo hợp đồng |
| Xác nhận kết quả nghiệp vụ | I | C | A/R | I | C |

R = thực hiện, A = chịu trách nhiệm cuối, C = được tham vấn, I = được thông báo. Một hoạt động cần có một đầu mối A rõ ràng; không để trách nhiệm bị chia đều giữa nhiều nhóm.

### 4.2. Escalation

Mỗi loại sự cố cần có:

- Nhóm tiếp nhận đầu tiên.
- Điều kiện chuyển L2/L3.
- Thời gian phản hồi nội bộ.
- Đầu mối vendor và cách mở case.
- Thông tin tối thiểu phải đính kèm.
- Người có quyền quyết định workaround hoặc dừng quy trình.
- Cách cập nhật người dùng và lãnh đạo.

## 5. SLA, OLA và hợp đồng hỗ trợ

SLA mô tả cam kết dịch vụ với khách hàng/người dùng; OLA mô tả cam kết phối hợp giữa các nhóm nội bộ; hợp đồng underpinning/vendor quy định phần dịch vụ do nhà cung cấp cung cấp.

### 5.1. Các chỉ tiêu cần thống nhất

- Service hours và lịch hỗ trợ ngoài giờ.
- Thời gian acknowledge/response.
- Thời gian cập nhật tiếp theo.
- Mục tiêu khôi phục hoặc workaround.
- Mức độ ưu tiên và cách phân loại.
- Kênh liên hệ khi major incident.
- Thời gian escalation tới vendor.
- Điều kiện tạm dừng SLA khi chờ thông tin.
- Báo cáo định kỳ và cách tính chỉ số.
- Quy trình khi vi phạm SLA.

Không dùng “thời gian giải quyết” như cam kết tuyệt đối nếu chưa phân biệt response, workaround, restore và permanent fix.

### 5.2. Ma trận mức độ sự cố tham khảo

| Mức | Tác động | Ví dụ | Cách xử lý |
| --- | --- | --- | --- |
| P1/Critical | Dừng quy trình trọng yếu, nhiều đơn vị hoặc rủi ro tài chính/an toàn dữ liệu | Không thể post giao dịch trọng yếu, payment bị ảnh hưởng diện rộng | Major incident, gọi trực, escalation ngay |
| P2/High | Một quy trình/đơn vị bị ảnh hưởng đáng kể, workaround hạn chế | Một kho không nhận được GR | Ưu tiên cao, cập nhật thường xuyên |
| P3/Medium | Một nhóm người dùng hoặc chức năng bị ảnh hưởng, có workaround | Một báo cáo không chạy nhưng dữ liệu giao dịch vẫn xử lý được | Xử lý theo queue ưu tiên |
| P4/Low | Yêu cầu thông tin hoặc cải tiến nhỏ | Hỏi cách lọc báo cáo, đề xuất đổi layout | Xử lý theo lịch service request/change |

Mức độ phải dựa trên tác động và urgency, không dựa trên chức danh người gửi ticket.

### 5.3. Kiểm tra hiệu lực hợp đồng

- SLA và giờ hỗ trợ đã có hiệu lực.
- Vendor support entitlement còn hạn.
- Đầu mối và quy trình mở case được xác nhận.
- Phạm vi hỗ trợ bao gồm đúng phiên bản ERP và extension.
- Điều khoản bảo mật, xử lý dữ liệu và quyền truy cập từ xa được duyệt.
- Quy trình gia hạn, thay đổi hoặc kết thúc hợp đồng có owner.

## 6. Danh mục tài liệu bắt buộc

Bên vận hành cần một kho tài liệu chính thức, có quyền truy cập và phiên bản.

| Nhóm tài liệu | Nội dung tối thiểu |
| --- | --- |
| Business/process | Quy trình mục tiêu, role, approval, exception và control |
| Architecture/as-built | System landscape, component, data flow, deployment topology |
| Configuration | Cấu hình, tham số, workflow, role mapping và version |
| Integration | API, interface, schema, mapping, retry, idempotency và reconciliation |
| Data | Data dictionary, owner, lineage, retention, migration và known issue |
| Operations | Runbook, job schedule, health check, monitoring và escalation |
| Security | Role matrix, SoD, access request, secret reference, certificate renewal |
| Release/change | Release calendar, deployment, smoke test, rollback và approval |
| Continuity | Backup, restore, DR, RPO/RTO và kết quả diễn tập |
| Support | Service catalog, SLA, OLA, ticket category, vendor contacts |
| Training | User guide, key user material và knowledge transfer record |

### 6.1. Chất lượng tài liệu

Mỗi tài liệu cần có owner, version, ngày cập nhật, phạm vi, trạng thái phê duyệt và vị trí lưu chính thức. Phải phân biệt tài liệu thiết kế ban đầu với tài liệu as-built. Nếu có khác biệt giữa thiết kế và production, cập nhật hoặc ghi rõ gap, tác động và thời hạn.

### 6.2. Tài liệu không thay thế quyền truy cập

Một runbook có thể hướng dẫn kiểm tra job nhưng người nhận vẫn cần role và quyền phù hợp để thực hiện. Bàn giao phải kiểm tra cả tài liệu lẫn quyền thực tế.

## 7. Runbook và quy trình vận hành

Runbook cần hướng dẫn người trực xử lý tình huống cụ thể theo trình tự an toàn.

### 7.1. Cấu trúc runbook

1. Mục đích và phạm vi.
2. Triệu chứng và điều kiện kích hoạt.
3. Mức độ tác động và người cần thông báo.
4. Điều kiện tiên quyết và quyền cần thiết.
5. Dashboard, log, job hoặc transaction cần kiểm tra.
6. Các bước xử lý theo thứ tự.
7. Cảnh báo side effect và hành động không được phép.
8. Cách xác minh kết quả.
9. Điều kiện dừng và escalation.
10. Cách cập nhật ticket và người dùng.
11. Owner, version và ngày rà soát.

### 7.2. Các runbook ERP cần ưu tiên

- Lỗi đăng nhập/SSO và yêu cầu quyền.
- Job/batch thất bại hoặc chạy chậm.
- Interface không nhận/gửi dữ liệu.
- Queue backlog và dead-letter.
- Timeout sau khi giao dịch có thể đã commit.
- Duplicate hoặc trạng thái giao dịch chưa rõ.
- Posting period đóng hoặc lỗi posting.
- Sai lệch reconciliation.
- Lỗi master data và workflow approval.
- Hiệu năng suy giảm.
- Certificate sắp hết hạn.
- Backup thất bại và restore/DR.
- Release lỗi và rollback.

Không khuyến khích operator chạy lại job hoặc replay message khi chưa xác định trạng thái lần trước; phải kiểm tra chứng từ đích và bảo vệ khỏi duplicate.

## 8. CMDB, asset và cấu hình production

CMDB cần phản ánh các thành phần thực tế đang hỗ trợ dịch vụ, không chỉ sơ đồ kiến trúc lý thuyết.

### 8.1. Configuration Item (CI)

Có thể gồm:

- ERP tenant/instance và module.
- Application server/runtime.
- Database/service.
- Middleware, API gateway và message broker.
- Interface endpoint và certificate.
- Scheduled job, scheduler và service account.
- Extension, package, plugin và release artifact.
- Network, DNS, storage và backup target.
- Monitoring agent, dashboard và alert.
- External service và vendor support reference.

### 8.2. Quan hệ phụ thuộc

Mô tả service phụ thuộc vào CI nào. Ví dụ, quy trình P2P phụ thuộc ERP application, identity provider, supplier integration, database, workflow service và email notification. Khi một thành phần lỗi, đội vận hành phải xác định quy trình và pháp nhân nào bị ảnh hưởng.

### 8.3. Quản lý thay đổi cấu hình

- Có baseline cấu hình production.
- Thay đổi qua change request và approval.
- Ghi người thực hiện, thời điểm và giá trị trước/sau theo chính sách.
- Kiểm tra ảnh hưởng đến interface, job và báo cáo.
- Có cách khôi phục cấu hình.
- Cập nhật CMDB và tài liệu sau change.

## 9. Quyền truy cập và kiểm soát bảo mật

Đội vận hành cần đủ quyền để hỗ trợ nhưng không được cấp quyền rộng không cần thiết.

### 9.1. Access readiness

- Tài khoản cá nhân theo danh tính và MFA/SSO.
- Role theo job function và phạm vi pháp nhân/plant.
- SoD giữa maker, checker, approver và release.
- Service account có owner, purpose và rotation.
- Break-glass access có approval, thời hạn và audit.
- Quy trình joiner/mover/leaver.
- Access review định kỳ.
- Quyền vendor/remote support có giới hạn và giám sát.

### 9.2. Secret và certificate

Không ghi plaintext password, API token hoặc private key trong runbook hay ticket. Chỉ ghi reference tới vault/secret manager, owner và cách yêu cầu quyền. Xác nhận credential dùng trong giai đoạn dự án đã được rotate hoặc thu hồi nếu cần.

Certificate cần có inventory, expiry, owner, endpoint, cảnh báo gia hạn và runbook renewal. Không để việc hết hạn certificate chỉ được phát hiện khi interface ngừng hoạt động.

### 9.3. Audit và dữ liệu

- Log truy cập và thay đổi nhạy cảm.
- Bảo vệ dữ liệu cá nhân, khách hàng và tài chính.
- Quy định retention và purge.
- Che dữ liệu nhạy cảm khi gửi ticket/vendor.
- Phân quyền xem log, export và backup.
- Quy trình xử lý security incident và data breach.

## 10. Monitoring, alert và vận hành chủ động

Monitoring phải giúp đội vận hành phát hiện vấn đề trước khi người dùng báo hoặc trước khi tác động lan rộng.

| Lớp | Chỉ số/cảnh báo gợi ý |
| --- | --- |
| Application | Availability, response time, error rate, failed login |
| Database | Connection, storage, query latency, backup status |
| Integration | Success/reject, timeout, retry, queue depth, oldest message |
| Batch/job | Duration, missed schedule, failure, dependency delay |
| Business process | Posting failure, order backlog, GR/IR mismatch, invoice hold |
| Security | Privileged access, failed authentication, certificate expiry |
| Continuity | Backup age, restore test, replication lag, DR readiness |

### 10.1. Alert phải có owner và hành động

Mỗi alert cần:

- Severity và điều kiện kích hoạt.
- Nhóm nhận cảnh báo.
- Runbook liên quan.
- Hành động đầu tiên.
- Ngưỡng escalation.
- Cách xác minh đã phục hồi.
- Cách đóng alert và liên kết incident.

Alert không có người nhận hoặc không có hành động rõ ràng sẽ tạo nhiễu thay vì tăng khả năng vận hành.

### 10.2. Business monitoring

Ngoài CPU, memory và HTTP status, cần theo dõi chỉ số nghiệp vụ: số đơn chưa xử lý, invoice bị hold, batch reconciliation chưa hoàn tất, queue message quá hạn và số giao dịch chưa rõ kết quả. Một ứng dụng có thể vẫn “up” nhưng quy trình ERP đã ngừng hoạt động.

## 11. Backup, restore và disaster recovery

Đội nhận phải biết dữ liệu nào được bảo vệ, khôi phục theo thứ tự nào và làm sao xác minh sau restore.

### 11.1. Điều kiện bàn giao

- Phạm vi database, file, attachment và configuration được backup.
- Frequency, retention và encryption.
- Backup location và quyền truy cập.
- RPO/RTO được phê duyệt.
- Restore order và dependency.
- DR site/region, failover/failback criteria.
- Đầu mối vendor và cloud provider.
- Kết quả restore/DR test và các hạn chế.
- Lịch diễn tập tiếp theo.

### 11.2. Phân biệt backup thành công và restore thành công

Trạng thái job “backup completed” chỉ cho biết tác vụ tạo bản sao đã báo hoàn tất. Cần có bằng chứng restore vào môi trường kiểm tra, xác minh tính toàn vẹn dữ liệu, ứng dụng khởi động, giao dịch mẫu đọc được và thời gian thực tế so với RTO.

### 11.3. Kịch bản DR

- Xác định điều kiện kích hoạt DR.
- Ai có quyền tuyên bố disaster.
- Cách thông báo người dùng và vendor.
- Thứ tự khôi phục identity, network, database, ERP và integration.
- Kiểm tra dữ liệu theo RPO.
- Smoke test và reconciliation.
- Quyết định failback.
- Báo cáo kết quả và bài học sau diễn tập.

## 12. Quản lý incident, problem, request và change

Các loại công việc vận hành cần có luồng xử lý riêng.

| Loại | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Incident | Khôi phục dịch vụ bị gián đoạn | Không thể post invoice |
| Problem | Tìm và loại bỏ nguyên nhân gốc của incident lặp | Interface thường timeout vào cuối ngày |
| Service request | Cung cấp dịch vụ chuẩn theo catalog | Yêu cầu cấp role đã duyệt |
| Change | Thay đổi cấu hình, code, dữ liệu hoặc hạ tầng có kiểm soát | Nâng version extension |
| Release/deployment | Đưa gói thay đổi đã duyệt vào môi trường | Deploy hotfix |
| Access request | Cấp/sửa/thu hồi quyền theo policy | Chuyển nhân viên sang plant khác |

### 12.1. Major incident

Với sự cố P1, cần một Incident Manager điều phối, một đầu mối kỹ thuật xử lý, một đầu mối nghiệp vụ đánh giá tác động và một người cập nhật thông tin. Ghi timeline, quyết định workaround, phạm vi bị ảnh hưởng và thời điểm phục hồi.

### 12.2. Problem management

Sau khi khôi phục, phân tích nguyên nhân gốc, xác định known error, workaround, permanent fix và owner. Không đóng incident rồi bỏ qua nguyên nhân lặp lại.

### 12.3. Change control

Mọi thay đổi production cần impact assessment, test evidence, approval, deployment window, rollback plan và post-change verification. Emergency change vẫn phải có ghi nhận và review sau thực hiện.

## 13. Support capacity và lịch trực

Mô hình hỗ trợ phải tương ứng với khối lượng và criticality của ERP.

- Xác định giờ cao điểm và chu kỳ close.
- Lập lịch trực theo múi giờ, ca làm và ngày nghỉ.
- Có backup cho vai trò key person.
- Xác định coverage cho plant/kho/pháp nhân.
- Có người nhận cảnh báo ngoài giờ nếu SLA yêu cầu.
- Duy trì danh sách liên hệ nội bộ và vendor.
- Đánh giá năng lực L1/L2/L3 và nhu cầu đào tạo.
- Có kế hoạch khi nhân sự chủ chốt nghỉ hoặc rời tổ chức.

Không coi một Super User duy nhất là mô hình hỗ trợ bền vững cho quy trình trọng yếu. Cần người thay thế và cách chuyển giao kiến thức.

## 14. Knowledge transfer và chứng minh năng lực nhận bàn giao

Đọc tài liệu hoặc tham dự buổi trình bày không chứng minh đội nhận có thể vận hành.

### 14.1. Ba bước chuyển giao

1. **Walkthrough:** bên dự án/vendor giải thích kiến trúc, quy trình, dependency, runbook và known issue.
2. **Shadow:** đội vận hành quan sát bên giao thực hiện một tác vụ hoặc diễn tập.
3. **Reverse shadow:** đội vận hành tự thực hiện, bên giao quan sát và chỉ can thiệp khi có nguy cơ.

### 14.2. Bài kiểm tra reverse shadow

Bên nhận cần chứng minh có thể:

- Tra cứu service/component và version production.
- Tìm đúng runbook và dashboard.
- Phân loại một incident và mở ticket đủ thông tin.
- Kiểm tra job/interface thất bại.
- Tra cứu trạng thái giao dịch trước khi retry.
- Xác định quyền cần thiết và gửi access request đúng quy trình.
- Mở vendor case và cung cấp evidence phù hợp.
- Thực hiện smoke test sau release hoặc restore rehearsal.
- Escalate khi vượt quyền hoặc thiếu bằng chứng.

### 14.3. Ghi nhận kết quả

Lưu người thực hiện, assessor, kịch bản, kết quả, lỗi, hỗ trợ cần thiết và hành động remediation. Tác vụ critical phải đạt độc lập hoặc có phương án giám sát/backup được Service Owner phê duyệt.

## 15. Hypercare sau go-live

Hypercare là giai đoạn hỗ trợ tăng cường ngay sau khi đưa ERP vào sử dụng. Mục tiêu là phát hiện và xử lý nhanh các vấn đề phát sinh trong điều kiện vận hành thực tế.

### 15.1. Điều kiện bắt đầu hypercare

- Go-live được phê duyệt theo governance.
- Service Desk biết kênh tiếp nhận và mức ưu tiên.
- L1/L2/L3 và vendor có lịch trực.
- Major incident bridge và escalation hoạt động.
- Monitoring/dashboard và alert đã bật.
- Runbook cho sự cố trọng yếu sẵn sàng.
- Key User/Super User và Process Owner có mặt.
- Known issue và workaround đã được thông báo.
- Giao dịch, queue và reconciliation có người theo dõi.
- Hệ thống backup/restore và phương án rollback được xác nhận.

### 15.2. Cách vận hành hypercare

- Daily review ticket, defect và business impact.
- Theo dõi transaction backlog, interface và batch.
- Phân loại incident, problem, request và change.
- Đánh giá lỗi lặp và nguyên nhân gốc.
- Cập nhật known issue và workaround.
- Theo dõi adoption và nhu cầu hỗ trợ.
- Báo cáo trạng thái cho Sponsor/Service Owner.
- Chuyển issue chưa giải quyết sang backlog có owner và hạn.

### 15.3. Không kết thúc hypercare chỉ theo ngày

Một mốc thời gian có thể là điều kiện tối thiểu nhưng không đủ. Nếu còn incident P1/P2 mở, đối soát chưa đạt hoặc đội thường xuyên chưa thể xử lý, không kết thúc hypercare chỉ vì đã hết số tuần dự kiến.

## 16. Tiêu chí kết thúc hypercare và chuyển sang vận hành thường xuyên

Service Owner và Process Owner cần phê duyệt tiêu chí trước khi bắt đầu hypercare.

Các tiêu chí tham khảo:

- Không còn incident P1 mở; incident P2 trọng yếu đã xử lý hoặc có phương án được phê duyệt.
- Tỷ lệ incident mới và ticket lặp giảm ổn định qua các kỳ review.
- Các quy trình trọng yếu hoàn tất được trong điều kiện vận hành thực tế.
- Batch, interface và reconciliation chạy ổn định theo lịch.
- Không còn backlog giao dịch vượt ngưỡng đã duyệt.
- Dữ liệu và báo cáo kỳ đầu được đối chiếu.
- Monitoring và alert có owner, không còn cảnh báo trọng yếu chưa xử lý.
- Service Desk/L2/L3 đã thực hiện reverse shadow.
- Tài liệu, CMDB và runbook cập nhật theo production.
- SLA, vendor support và lịch trực có hiệu lực.
- Known issue còn lại có owner, deadline, workaround và risk acceptance.
- Process Owner và Service Owner ký xác nhận.

### 16.1. Điều kiện hoãn hypercare exit

- Incident nghiêm trọng chưa có workaround an toàn.
- Lỗi dữ liệu ảnh hưởng số dư hoặc báo cáo chưa đối chiếu.
- Không có người trực cho quy trình trọng yếu.
- Vendor support chưa sẵn sàng hoặc hợp đồng chưa hiệu lực.
- Backup/restore hoặc DR chưa có bằng chứng cần thiết.
- Quyền truy cập vận hành chưa hoàn tất.
- Runbook thiếu bước quan trọng hoặc chưa ai thực hành.
- Ticket/queue chưa có owner và trạng thái.

## 17. Quản lý known issue, technical debt và rủi ro còn lại

Không phải mọi issue đều phải đóng trước khi chuyển sang vận hành thường xuyên, nhưng mọi ngoại lệ phải minh bạch và có người chấp nhận đúng thẩm quyền.

### 17.1. Exception register

| Trường | Nội dung |
| --- | --- |
| Issue ID | Mã tham chiếu |
| Description | Mô tả và cách tái hiện |
| Impact | Tác động nghiệp vụ/kỹ thuật |
| Severity/Priority | Mức độ |
| Workaround | Biện pháp tạm và giới hạn |
| Owner | Người chịu trách nhiệm |
| Target date | Hạn xử lý |
| Dependency | Vendor/component/team liên quan |
| Risk acceptance | Người có thẩm quyền chấp nhận |
| Review date | Ngày xem xét lại |
| Evidence | Ticket, log, test hoặc decision record |

### 17.2. Không chấp nhận ngoại lệ mơ hồ

Một issue không thể được ghi “theo dõi sau” mà không có owner, hạn và workaround. Không được chuyển một rủi ro bảo mật, sai lệch tài chính hoặc lỗi kiểm soát trọng yếu thành known issue thông thường chỉ để ký bàn giao.

### 17.3. Technical debt

Ghi nhận code chưa refactor, custom extension khó nâng cấp, manual operation, thiếu automation, dependency EOL hoặc giới hạn hiệu năng. Đánh giá ảnh hưởng đến supportability, upgrade, security và chi phí vận hành; đưa vào roadmap có ưu tiên.

## 18. Điều kiện nghiệm thu vận hành

Có thể tổ chức sign-off theo các nhóm điều kiện sau:

| Nhóm | Bằng chứng cần có | Người xác nhận |
| --- | --- | --- |
| Service ownership | Service definition, owner, scope, RACI | IT Service Owner |
| Process ownership | Quy trình, ngoại lệ, control và business sign-off | Process Owner |
| Support model | L1/L2/L3, SLA/OLA, lịch trực, vendor escalation | Support Manager |
| Documentation | As-built, CMDB, interface catalog, runbook | Application Owner |
| Security | Role, SoD, service account, secret/certificate | Security/IAM |
| Monitoring | Dashboard, alert, threshold và owner | Operations |
| Continuity | Backup/restore, RPO/RTO, DR evidence | Infrastructure/BCM |
| Knowledge transfer | Walkthrough, shadow, reverse shadow | Operations Manager |
| Stability | Incident trend, batch/interface, reconciliation | Service Owner |
| Exceptions | Risk register, workaround, owner và approval | Risk Owner/Business Owner |

### 18.1. Go/no-go cho chuyển giao thường xuyên

- **GO:** tất cả điều kiện trọng yếu đạt, bên nhận thực hiện được nhiệm vụ và owner ký.
- **GO WITH CONDITIONS:** chỉ dùng cho gap không trọng yếu, có risk acceptance, workaround, owner và deadline rõ.
- **NO-GO:** còn rủi ro không kiểm soát, thiếu năng lực hỗ trợ, thiếu quyền, thiếu bằng chứng khôi phục hoặc chưa xác định owner.

Không dùng GO WITH CONDITIONS để bỏ qua điều kiện bắt buộc về bảo mật, tính đúng dữ liệu, phân tách nhiệm vụ hoặc khả năng khôi phục.

## 19. Hồ sơ bàn giao và đóng dự án

Gói hồ sơ cần cho phép truy vết từ deliverable dự án sang dịch vụ vận hành.

- Project acceptance record và danh sách deliverable.
- Operational service acceptance record.
- Service catalog/CMDB và owner.
- RACI, SLA/OLA và vendor support agreement.
- Architecture/as-built và configuration baseline.
- Repository/release reference và dependency inventory.
- Data ownership, interface catalog và reconciliation.
- Role matrix, SoD và access review.
- Monitoring/dashboard và alert list.
- Runbook, job schedule và incident procedure.
- Backup/restore/DR evidence.
- Knowledge transfer và reverse shadow record.
- Hypercare report và exit criteria.
- Known issue/technical debt/risk register.
- Change backlog và release calendar.
- Contact/escalation list.
- Biên bản ký xác nhận của các bên.

### 19.1. Bàn giao không đồng nghĩa chuyển hết mọi quyền

Chỉ chuyển quyền sở hữu và quyền truy cập theo least privilege. Thu hồi quyền của đối tác hoặc tài khoản dự án không còn cần thiết; giữ lại quyền hỗ trợ vendor theo hợp đồng và thời hạn. Service Owner phải biết ai đang có quyền production và cách rà soát/thu hồi.

## 20. Ví dụ thực hành: chuyển P2P sang vận hành thường xuyên

Một doanh nghiệp đã go-live P2P cho ba pháp nhân và hai kho. Sau giai đoạn hypercare, nhóm dự án đề nghị chuyển sang support thường xuyên.

Tình trạng giả định:

- PO, GR và invoice xử lý được trong ngày.
- Một interface supplier có một số timeout nhưng retry đã được kiểm soát.
- Có hai incident P2 chưa đóng; cả hai có workaround và owner.
- Finance đã ký reconciliation kỳ đầu.
- Warehouse đã xác nhận số lượng tồn.
- L1/L2 có lịch trực; vendor L3 có hợp đồng support.
- Một ca kho chưa có người backup được đào tạo.
- Backup job thành công nhưng chưa có restore rehearsal gần đây.
- Runbook interface đã có nhưng chưa được đội L2 reverse shadow.

### 20.1. Đánh giá

Không nên kết thúc hypercare chỉ vì các giao dịch chính chạy được. Các khoảng trống về backup/restore, ca kho và reverse shadow ảnh hưởng khả năng duy trì dịch vụ. Hai incident P2 có thể được giữ lại nếu workaround an toàn, owner và deadline được chấp thuận, nhưng các gap về continuity và support coverage phải được khắc phục hoặc có biện pháp bù được phê duyệt trước khi chuyển thường xuyên.

### 20.2. Kế hoạch khắc phục

1. Tổ chức restore rehearsal và lưu kết quả.
2. Đào tạo/đánh giá người backup cho ca kho.
3. Thực hiện reverse shadow runbook interface.
4. Kiểm tra vendor escalation ngoài giờ.
5. Cập nhật exception register cho hai incident P2.
6. Service Owner review stability trend và ký lại sau khi bằng chứng hoàn tất.

Ví dụ này cho thấy service acceptance phải dựa trên khả năng vận hành liên tục, không chỉ dựa trên việc các giao dịch happy path đã chạy.

## 21. Bộ test nghiệm thu chuyển giao tham chiếu

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| OAC-01 | Xác định service scope và owner | Service catalog có scope, owner và dependency |
| OAC-02 | Kiểm tra RACI | Mỗi hoạt động trọng yếu có A và R rõ |
| OAC-03 | Mở ticket P1 mô phỏng | L1 nhận, phân loại và escalation đúng |
| OAC-04 | Vendor support case | Đội vận hành biết mở case và cung cấp evidence |
| OAC-05 | Tra cứu runbook job/interface | Tài liệu đúng version và có bước xác minh |
| OAC-06 | Reverse shadow xử lý interface timeout | Đội nhận kiểm tra đích trước retry |
| OAC-07 | Kiểm tra role production | Least privilege và SoD đạt |
| OAC-08 | Kiểm tra service account/secret | Owner, vault reference và rotation rõ |
| OAC-09 | Alert job failure | Alert đến đúng nhóm và có runbook |
| OAC-10 | Kiểm tra business monitoring | Phát hiện backlog/reconciliation exception |
| OAC-11 | Restore database backup | Có bằng chứng restore và validation |
| OAC-12 | DR tabletop hoặc technical test | Người tham gia biết trigger, sequence và sign-off |
| OAC-13 | Review known issues | Mỗi issue có impact, owner, due date và risk acceptance |
| OAC-14 | Kiểm tra lịch trực và backup role | Mỗi ca trọng yếu có coverage |
| OAC-15 | Hypercare exit review | Tiêu chí ổn định và chữ ký được xác nhận |

## 22. Bài tập thực hành

### Đề bài

Một doanh nghiệp đã go-live ERP cho P2P, O2C, Inventory và Finance. Nhóm dự án đề nghị kết thúc hypercare và chuyển sang vận hành thường xuyên. Trong buổi review, đội nhận ghi nhận:

- Service Desk chưa có ma trận phân loại P1–P4.
- Application Support có quyền xem log nhưng chưa có quyền xử lý job theo runbook.
- Vendor L3 có tên liên hệ nhưng hợp đồng support chưa xác nhận ngày hiệu lực.
- Một interface supplier có timeout; người dùng thường gửi lại thủ công khi chưa biết trạng thái tại ERP.
- Backup job báo thành công nhưng chưa có restore test.
- Ca đêm kho chưa có người backup đã được đánh giá năng lực.
- Hai incident P2 có workaround, owner và deadline.
- Finance và Warehouse đã ký đối chiếu kỳ đầu.
- Dashboard kỹ thuật có CPU và memory nhưng chưa có cảnh báo backlog nghiệp vụ.

**Yêu cầu:**

1. Phân biệt project acceptance, operational service acceptance và hypercare exit.
2. Phân loại từng phát hiện thành blocker, gap cần khắc phục hoặc exception có thể chấp nhận.
3. Lập RACI và escalation path cho incident interface.
4. Đề xuất SLA/OLA và cách phân loại mức độ sự cố.
5. Liệt kê tài liệu, CMDB và runbook còn thiếu.
6. Đề xuất kiểm soát quyền xử lý job và service account.
7. Xác định bằng chứng cần có cho restore test và monitoring nghiệp vụ.
8. Lập kế hoạch reverse shadow cho L1/L2.
9. Đề xuất tiêu chí hypercare exit và quyết định GO/GO WITH CONDITIONS/NO-GO.
10. Liệt kê người ký và hồ sơ cần lưu khi chuyển trách nhiệm.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Finance/Warehouse đã ký reconciliation là bằng chứng tốt về dữ liệu, nhưng không thay thế service readiness.
- Không có ma trận P1–P4 là gap của support process; cần hoàn thiện trước khi kết thúc hypercare.
- Quyền xử lý job phải được cấp theo least privilege, có approval, audit và SoD; không cấp quyền rộng chỉ để thuận tiện.
- Vendor contact không đủ nếu hợp đồng/SLA chưa có hiệu lực.
- Interface timeout phải tra cứu trạng thái chứng từ đích trước retry, tránh tạo duplicate.
- Backup success chưa thay thế restore test.
- Ca đêm thiếu backup đủ năng lực là gap về coverage.
- Hai incident P2 có thể giữ lại nếu workaround an toàn, owner, deadline và risk acceptance rõ.
- Dashboard cần thêm business backlog/reconciliation alert.
- Chỉ kết thúc hypercare khi các điều kiện trọng yếu đạt và đội vận hành chứng minh có thể xử lý tác vụ thường xuyên.

</details>

## 23. Checklist xác nhận chuyển sang vận hành thường xuyên

- [ ] Service scope, service owner và process owner đã xác nhận.
- [ ] Ranh giới trách nhiệm doanh nghiệp/vendor được ghi rõ.
- [ ] Service catalog và CMDB có thông tin production hiện tại.
- [ ] RACI, L1/L2/L3 và escalation path đã được công bố.
- [ ] SLA/OLA và vendor support agreement có hiệu lực.
- [ ] Lịch trực và backup cho vai trò trọng yếu đã sẵn sàng.
- [ ] Tài liệu as-built, interface, data và configuration được cập nhật.
- [ ] Runbook có điều kiện, bước xử lý, xác minh và escalation.
- [ ] Access, role, SoD và service account đã được rà soát.
- [ ] Secret/certificate có owner và quy trình rotation/renewal.
- [ ] Monitoring kỹ thuật và business alert đã bật.
- [ ] Job, batch, queue và interface có owner theo dõi.
- [ ] Backup/restore và DR có bằng chứng phù hợp.
- [ ] Incident/problem/request/change process đã hoạt động.
- [ ] Knowledge transfer, shadow và reverse shadow hoàn tất.
- [ ] Known issue và technical debt có owner, deadline và risk acceptance.
- [ ] Hypercare metrics và exit criteria đã được đánh giá.
- [ ] Process Owner, Service Owner, Security và Operations ký đúng phạm vi.
- [ ] Hồ sơ bàn giao và quyết định được lưu ở kho chính thức.
- [ ] Quyền dự án/vendor không còn cần thiết đã được thu hồi hoặc giới hạn.

**Điểm cần ghi nhớ:** chuyển sang hỗ trợ và vận hành thường xuyên là một quyết định về khả năng duy trì dịch vụ. Hãy xác nhận phạm vi và owner, mô hình hỗ trợ, SLA, tài liệu, quyền, monitoring, khôi phục và năng lực đội nhận bằng bằng chứng thực hành. Go-live chỉ mở đầu giai đoạn vận hành; hypercare chỉ kết thúc khi dịch vụ ổn định và đội thường xuyên có thể tự tiếp nhận, xử lý, escalation và phục hồi theo cam kết.

