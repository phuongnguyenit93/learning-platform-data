# Lưu trữ hồ sơ dự án và giải phóng nguồn lực có kiểm soát

> **Chương:** Nghiệm thu và đóng dự án  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định hồ sơ phải lưu khi nghiệm thu và đóng một dự án triển khai ERP.
2. Phân biệt hồ sơ lưu trữ, kho tài liệu vận hành, bản sao lưu và dữ liệu còn hoạt động.
3. Lập inventory hồ sơ theo quy trình, hệ thống, pháp nhân, loại dữ liệu, chủ sở hữu và thời hạn lưu.
4. Phân loại hồ sơ theo giá trị nghiệp vụ, tài chính, pháp lý, bảo mật và yêu cầu kiểm toán.
5. Thiết kế cấu trúc lưu trữ, metadata, version, quyền truy cập và audit trail.
6. Thiết lập retention, legal hold, bảo vệ dữ liệu cá nhân và quy trình tiêu hủy được phê duyệt.
7. Bàn giao tri thức, tài liệu kỹ thuật, runbook, hợp đồng, license và tài sản cho đơn vị vận hành.
8. Lập kế hoạch giải phóng nhân sự, nhà cung cấp, tài khoản, môi trường, thiết bị và ngân sách theo trình tự an toàn.
9. Xác nhận không còn phụ thuộc dự án chưa có owner trước khi đóng mã dự án và giải phóng nguồn lực.
10. Hoàn thiện project closure pack và bằng chứng phê duyệt.

## 2. Vì sao lưu trữ và giải phóng nguồn lực phải được kiểm soát?

Kết thúc dự án ERP không có nghĩa là mọi trách nhiệm chấm dứt cùng ngày ký nghiệm thu. Sau go-live, doanh nghiệp vẫn cần chứng minh quyết định thiết kế, cấu hình đã triển khai, kết quả migration, quyền đã cấp, test đã thực hiện, rủi ro đã chấp nhận và những ngoại lệ còn mở. Khi có audit, tranh chấp hợp đồng, sự cố dữ liệu hoặc yêu cầu tái dựng giao dịch, hồ sơ dự án là căn cứ để xác định điều gì đã được phê duyệt và ai chịu trách nhiệm.

Đồng thời, dự án thường sử dụng nhiều nguồn lực tạm thời: chuyên gia tư vấn, key user, contractor, service account, môi trường test, server, license, thiết bị, ngân sách và hợp đồng. Giải phóng quá sớm có thể làm mất khả năng hỗ trợ, truy cập bằng chứng, phục hồi hoặc hoàn tất nghĩa vụ với nhà cung cấp. Giải phóng quá muộn làm phát sinh chi phí, quyền truy cập dư thừa và tài nguyên không được sử dụng.

Vì vậy, đóng dự án cần hai luồng kiểm soát song song:

- **Records closure:** xác định hồ sơ, chủ sở hữu, nơi lưu, thời hạn, quyền truy cập, khả năng truy xuất và điều kiện tiêu hủy.
- **Resource closure:** xác nhận công việc đã bàn giao, phụ thuộc đã chuyển owner, hợp đồng và chi phí đã chốt, quyền tạm đã thu hồi và nguồn lực được giải phóng đúng lịch.

Hai luồng chỉ hoàn tất khi có bằng chứng. Một thư mục đã được upload không chứng minh hồ sơ có thể tìm lại; một danh sách nhân sự đã kết thúc hợp đồng không chứng minh quyền production đã bị thu hồi.

## 3. Phạm vi hồ sơ cần lưu trong dự án ERP

Hồ sơ dự án thường trải dài từ khởi động đến vận hành:

- Business case, charter, scope, governance và decision log.
- Requirements, fit-gap, process maps, design decisions và solution blueprint.
- Cấu hình, transport, extension, source code, API contract và integration specification.
- Data profiling, cleansing, mapping, migration run, reconciliation và exception.
- Role catalog, access approval, SoD assessment và security test.
- Test strategy, SIT, UAT, regression, defect, evidence và sign-off.
- Cutover plan, runbook, freeze confirmation, rollback/recovery và go-live decision.
- Training, communication, readiness, hypercare và support transition.
- Risk register, issue log, waiver, change request và risk acceptance.
- Vendor deliverables, contract, statement of work, acceptance certificate, invoice và warranty.
- Project plan, budget, forecast, timesheet, procurement và cost close.
- Meeting minutes, status reports, architecture records, approvals và lessons learned.

Không phải mọi tệp phát sinh đều cần lưu vô thời hạn. Cần xác định hồ sơ nào là bản chính thức, hồ sơ nào là bản làm việc, bản nào chứa dữ liệu nhạy cảm và bản nào đã được thay thế bởi phiên bản đã phê duyệt.

## 4. Phân biệt archive, repository, backup và operational record

| Khái niệm | Mục đích | Đặc điểm |
|---|---|---|
| **Project archive** | Giữ hồ sơ chính thức sau khi dự án kết thúc | Có phân loại, owner, retention, access và audit |
| **Working repository** | Hỗ trợ cộng tác trong dự án | Có thể có draft, comment và nhiều version |
| **Operational repository** | Hỗ trợ đội vận hành sau bàn giao | SOP, runbook, configuration baseline, support knowledge |
| **Backup** | Phục hồi dữ liệu/hệ thống sau sự cố | Theo chu kỳ và chính sách backup; không thay thế hồ sơ lưu trữ |
| **System of record** | Nguồn dữ liệu chính thức đang quản lý nghiệp vụ | Có owner và quy tắc cập nhật |
| **Evidence repository** | Lưu bằng chứng kiểm soát, test, phê duyệt và audit | Cần integrity, traceability và quyền hạn chế |

Một bản backup database không thay thế project archive vì khó tìm một quyết định cụ thể, có thể không giữ đúng ngữ cảnh phê duyệt và có thể bị ghi đè theo lịch backup. Tương tự, file PDF export không thay thế được dữ liệu gốc nếu cần tái dựng cấu hình hoặc truy vết một giao dịch.

Có thể một hồ sơ xuất hiện ở nhiều kho vì mục đích khác nhau, nhưng phải chỉ rõ bản authoritative và cách đồng bộ. Không để hai bản có thể sửa độc lập mà không có version control.

## 5. Nguyên tắc quản trị hồ sơ

### 5.1. Đầy đủ và có thể chứng minh

Hồ sơ phải cho biết ai tạo, ai review, ai phê duyệt, nội dung nào được chấp thuận, thời điểm nào có hiệu lực và phiên bản nào được dùng. Với quyết định trọng yếu, cần liên kết tới bằng chứng đã xem.

### 5.2. Tính toàn vẹn

Không ghi đè hoặc xóa lịch sử để thay bằng phiên bản mới. Giữ version, timestamp, actor và change history. Nếu có correction sau khi ký, lưu amendment hoặc superseding record.

### 5.3. Khả năng truy xuất

Người có thẩm quyền phải tìm được hồ sơ theo project ID, process, legal entity, release, document ID, owner hoặc ngày. Tên file tự do không đủ làm cơ chế truy xuất.

### 5.4. Quyền truy cập tối thiểu

Chỉ cấp quyền đọc/ghi cho vai trò cần thiết. Hồ sơ nhân sự, lương, bank detail, thông tin khách hàng, secret, security assessment và dữ liệu cá nhân cần phân loại và bảo vệ riêng.

### 5.5. Retention có căn cứ

Thời hạn lưu dựa trên quy định pháp luật áp dụng, chính sách doanh nghiệp, hợp đồng, yêu cầu thuế/kế toán, kiểm toán, bảo mật và nhu cầu nghiệp vụ. Không tự đặt một thời hạn chung cho tất cả hồ sơ ERP.

### 5.6. Có chủ sở hữu sau dự án

Mỗi nhóm hồ sơ phải có Records Owner hoặc Business/IT Owner nhận trách nhiệm sau khi Project Manager rời dự án. Kho lưu trữ không tự trở thành owner của nội dung.

### 5.7. Có khả năng khôi phục và đọc được

Định dạng, công cụ và quyền cần duy trì khả năng mở hồ sơ trong thời hạn lưu. Với định dạng độc quyền hoặc hệ thống sắp ngừng, phải có kế hoạch export, migration hoặc viewer phù hợp.

## 6. Lập inventory hồ sơ dự án

### 6.1. Các trường inventory tối thiểu

| Trường | Mục đích |
|---|---|
| Record ID | Mã hồ sơ duy nhất |
| Record title/type | Tên và loại hồ sơ |
| Project/workstream | Dự án và luồng công việc |
| Process/module | Quy trình hoặc module ERP |
| Legal entity/site | Pháp nhân/địa điểm liên quan |
| Owner | Người/bộ phận chịu trách nhiệm |
| Approver | Người phê duyệt nếu có |
| Version/status | Draft, Approved, Superseded, Final |
| Classification | Public, Internal, Confidential, Restricted hoặc taxonomy nội bộ |
| Personal/sensitive data | Có chứa dữ liệu nhạy cảm hay không |
| Authoritative location | Kho chính thức |
| Retention trigger | Sự kiện bắt đầu tính thời hạn |
| Retention period | Thời hạn theo policy đã xác minh |
| Legal hold | Có bị giữ lại do tranh chấp/điều tra không |
| Access group | Nhóm được phép truy cập |
| Format/dependency | Định dạng và công cụ cần để mở |
| Integrity reference | Hash, version ID hoặc audit reference nếu áp dụng |

### 6.2. Nguồn lập inventory

Tập hợp từ các workstream: PMO, Finance, Procurement, Business, Functional, Development, Integration, Data, Security, Testing, Change Management, Cutover và Operations. Đối chiếu thêm với danh sách deliverable trong hợp đồng và acceptance criteria.

### 6.3. Kiểm tra completeness

Không chỉ dựa vào thư mục dự án. So sánh:

- Deliverable đã cam kết với deliverable đã nghiệm thu.
- Test case đã chạy với evidence đã lưu.
- Defect/waiver/risk còn mở với quyết định xử lý.
- Change request đã triển khai với config/transport record.
- Migration run với reconciliation và exception.
- User access approval với effective access review.
- Cutover task với decision log và sign-off.

Các mục thiếu phải có owner và quyết định bổ sung hoặc giải thích vì sao không áp dụng.

## 7. Phân loại và cấu trúc hồ sơ

### 7.1. Phân loại theo nội dung

Một taxonomy tham khảo:

1. Governance và project management.
2. Business requirements và process design.
3. Solution architecture và technical design.
4. Configuration, development và release.
5. Integration và interface.
6. Data migration và reconciliation.
7. Security, IAM và SoD.
8. Testing, UAT và acceptance.
9. Cutover, go-live và recovery.
10. Training, change và adoption.
11. Risk, issue, defect và change control.
12. Contract, procurement và vendor.
13. Finance, budget và cost close.
14. Operations handover và support.
15. Project closure và lessons learned.

### 7.2. Cấu trúc thư mục

Nên thiết kế theo project ID và nhóm hồ sơ ổn định, ví dụ:

~~~text
ERP-PROJECT/
  01-Governance/
  02-Requirements-Process/
  03-Architecture-Design/
  04-Configuration-Development/
  05-Integration/
  06-Data-Migration/
  07-Security-Access/
  08-Testing-Acceptance/
  09-Cutover-GoLive/
  10-Change-Training/
  11-Risk-Defect-Change/
  12-Contracts-Vendors/
  13-Finance-Cost/
  14-Operations-Handover/
  15-Closure-Lessons/
~~~

Đây là ví dụ cấu trúc logic; kho lưu trữ thực tế có thể dùng metadata, document library hoặc records management thay vì folder vật lý.

### 7.3. Quy tắc đặt tên

Tên nên có project ID, process/workstream, loại tài liệu, subject/version và ngày hoặc trạng thái khi phù hợp. Tránh tên chung như final-final-new hoặc tên cá nhân không có ngữ cảnh.

Ví dụ:

~~~text
ERP01-P2P-ProcessDesign-v1.3-APPROVED-2026-09-30
ERP01-DATA-AR-Reconciliation-RUN-R2-2026-09-30
ERP01-UAT-Finance-Signoff-v1.0-SIGNED-2026-09-30
ERP01-CUTOVER-GoNoGo-Decision-2026-09-30T2210+07
~~~

Tên file không thay thế metadata và access control. Không đưa dữ liệu cá nhân hoặc bí mật vào tên file.

## 8. Metadata, version và trạng thái hồ sơ

### 8.1. Metadata

Metadata giúp hồ sơ có thể tìm kiếm và hiểu đúng ngữ cảnh. Ngoài tên và owner, cần xác định:

- Project ID, contract/work package và workstream.
- Process, module, legal entity, site và release.
- Record type và classification.
- Author, reviewer, approver và effective date.
- Version, status và superseded-by reference.
- Related requirement, test, defect, change, risk hoặc decision ID.
- Retention trigger, expiry/review date và legal hold.
- Authoritative repository và access group.

### 8.2. Trạng thái tài liệu

| Trạng thái | Ý nghĩa |
|---|---|
| Draft | Bản đang soạn, chưa được duyệt |
| In Review | Đang được kiểm tra |
| Approved | Đã được người có thẩm quyền phê duyệt |
| Signed/Accepted | Đã có bằng chứng ký/nghiệm thu |
| Superseded | Có phiên bản mới thay thế, vẫn giữ lịch sử theo policy |
| Archived | Đã chuyển vào kho lưu trữ chính thức |
| On Legal Hold | Bị giữ lại, không được tiêu hủy |
| Disposed | Đã tiêu hủy theo quy trình được phê duyệt |

Không gắn nhãn Archived cho file chỉ vì đã copy vào một thư mục. Cần kiểm tra metadata, quyền, integrity, khả năng truy xuất và owner.

### 8.3. Version control

- Chỉ định phiên bản chính thức.
- Lưu lịch sử review/approval.
- Liên kết phiên bản cũ và phiên bản thay thế.
- Không sửa nội dung đã ký mà không tạo amendment.
- Ghi ngày hiệu lực và release/config version tương ứng.
- Lưu export hoặc native file theo yêu cầu truy xuất.

### 8.4. Hồ sơ có chữ ký điện tử

Lưu nội dung được ký, certificate/signature evidence, timestamp, signer identity, transaction/audit ID và thông tin xác minh chữ ký theo công cụ sử dụng. Nếu export sang PDF, cần bảo toàn hoặc liên kết bằng chứng xác thực điện tử gốc theo policy.

## 9. Retention schedule và legal hold

### 9.1. Xác định thời hạn lưu

Retention schedule cần được xây theo loại hồ sơ, không theo một mốc chung của dự án. Các yếu tố cần xét:

- Luật và quy định áp dụng tại từng pháp nhân/quốc gia.
- Nghĩa vụ kế toán, thuế, hóa đơn và kiểm toán.
- Hợp đồng khách hàng, nhà cung cấp và license.
- Chính sách records management và security.
- Quy định dữ liệu cá nhân và dữ liệu nhạy cảm.
- Thời hạn bảo hành, tranh chấp và khiếu nại.
- Nhu cầu vận hành, điều tra và tái dựng quyết định.

Pháp chế, Finance, Compliance, Security và Records Management phải xác nhận schedule theo phạm vi áp dụng. Người làm dự án không tự suy đoán số năm lưu nếu chưa có policy.

### 9.2. Retention trigger

Thời hạn có thể bắt đầu từ:

- Ngày nghiệm thu deliverable.
- Ngày kết thúc hợp đồng.
- Ngày đóng dự án.
- Ngày kết thúc năm tài chính.
- Ngày giao dịch/hồ sơ hoàn tất.
- Ngày hết bảo hành hoặc kết thúc nghĩa vụ.

Phải ghi rõ trigger được dùng cho từng loại record. Hai hồ sơ cùng loại nhưng thuộc hợp đồng hoặc pháp nhân khác nhau có thể có trigger khác nhau.

### 9.3. Legal hold

Legal hold có thể phát sinh do tranh chấp, điều tra, audit, khiếu nại, yêu cầu cơ quan quản lý hoặc chỉ đạo của pháp chế. Khi có hold:

- Xác định phạm vi record và hệ thống liên quan.
- Tạm dừng tiêu hủy hoặc ghi đè.
- Bảo toàn bản gốc, version và audit trail.
- Hạn chế quyền thay đổi.
- Ghi người yêu cầu, authority, ngày hiệu lực và phạm vi.
- Rà soát định kỳ và chỉ gỡ hold theo chỉ thị chính thức.

Không được xóa hồ sơ chỉ vì retention period thông thường đã hết nếu legal hold còn hiệu lực.

### 9.4. Review định kỳ

Records Owner rà soát hồ sơ sắp hết hạn, legal hold, access group, format dependency và khả năng truy xuất. Kết quả review phải có ngày, người kiểm tra và action.

## 10. Bảo mật và quyền truy cập kho lưu trữ

### 10.1. Phân loại thông tin

Ví dụ:

- **Internal:** project plan, minutes, process design không chứa dữ liệu nhạy cảm.
- **Confidential:** hợp đồng, giá, ngân sách, kiến trúc chi tiết và risk assessment.
- **Restricted:** dữ liệu lương, bank detail, personal data, security credentials, penetration test, access logs và thông tin nhạy cảm theo policy.

Tên phân loại thực tế phải theo taxonomy của doanh nghiệp. Không tự tạo nhãn làm xung đột với chính sách hiện hành.

### 10.2. Quyền theo vai trò

| Vai trò | Quyền tham khảo |
|---|---|
| Records Manager | Quản lý metadata, retention và archive lifecycle |
| Project Manager (trước đóng) | Đọc/ghi trong phạm vi dự án |
| Process Owner | Đọc hồ sơ quy trình và deliverable được giao |
| Finance/Legal/Security | Truy cập hồ sơ chuyên môn theo domain |
| Operations Owner | Đọc tài liệu vận hành, cấu hình và runbook cần thiết |
| Auditor | Read-only theo phạm vi được ủy quyền |
| Vendor/Contractor | Chỉ truy cập tạm thời, giới hạn và có giám sát |

Quyền ghi/xóa cần hạn chế hơn quyền đọc. Người quản lý kho không mặc nhiên được xem nội dung mọi hồ sơ restricted.

### 10.3. Kiểm soát truy cập

- SSO/MFA theo policy.
- Role-based access và least privilege.
- Access review định kỳ.
- Log truy cập, tải xuống, sửa và chia sẻ.
- Expiry cho tài khoản vendor/contractor.
- Quy trình cấp quyền khẩn cấp và hậu kiểm.
- Mã hóa khi lưu/truyền nếu policy yêu cầu.
- DLP hoặc kiểm soát tải xuống/chia sẻ với dữ liệu nhạy cảm.

### 10.4. Dữ liệu cá nhân và bí mật

Chỉ lưu dữ liệu cá nhân khi có mục đích và căn cứ hợp lệ. Dùng bản che/mask hoặc dữ liệu giả lập trong tài liệu đào tạo và test khi không cần dữ liệu thật. Secret, password, private key và token không được lưu trong project archive dạng đọc thông thường; giữ trong secret vault theo owner và rotation policy.

## 11. Integrity, kiểm tra và khả năng truy xuất

### 11.1. Kiểm tra sau khi chuyển archive

Sau khi chuyển hồ sơ vào kho chính thức:

1. Đối chiếu số lượng hồ sơ với inventory.
2. Kiểm tra metadata bắt buộc.
3. Mở thử các định dạng đại diện.
4. Kiểm tra quyền đọc/ghi theo role.
5. Kiểm tra version và trạng thái phê duyệt.
6. Xác minh liên kết giữa decision, requirement, test và sign-off.
7. Kiểm tra audit trail và timestamp.
8. Kiểm tra integrity reference/hash nếu áp dụng.
9. Thử tìm kiếm theo các khóa quan trọng.
10. Ghi nhận lỗi và xử lý trước khi xác nhận archive acceptance.

### 11.2. Integrity check

Với hồ sơ quan trọng, có thể dùng checksum/hash hoặc cơ chế integrity của hệ thống lưu trữ để phát hiện thay đổi ngoài ý muốn. Hash không chứng minh nội dung đúng về nghiệp vụ; nó chỉ hỗ trợ xác nhận file không thay đổi so với bản đã ghi nhận.

### 11.3. Retrieval test

Chọn mẫu hồ sơ và yêu cầu một người không tham gia dự án tìm theo metadata. Kiểm tra họ có thể xác định đúng phiên bản đã ký, người phê duyệt, bằng chứng liên quan và ngày hiệu lực hay không.

### 11.4. Khả năng đọc lâu dài

Nếu file phụ thuộc công cụ đã ngừng hỗ trợ, cần:

- Lưu bản native nếu có thể.
- Tạo bản export bền vững được chấp thuận.
- Ghi version ứng dụng/schema.
- Lưu hướng dẫn mở hoặc viewer dependency.
- Thử mở sau khi chuyển.
- Lập kế hoạch format migration trước khi hệ thống cũ ngừng hoạt động.

Không chuyển đổi định dạng mà bỏ metadata, chữ ký, hyperlink hoặc cấu trúc dữ liệu quan trọng.

## 12. Tiêu hủy hồ sơ có kiểm soát

### 12.1. Điều kiện trước khi tiêu hủy

- Retention period đã hết theo schedule đã duyệt.
- Không có legal hold, audit hoặc tranh chấp đang mở.
- Records Owner và domain owner xác nhận.
- Legal/Compliance phê duyệt nếu policy yêu cầu.
- Đã xác minh không còn bản authoritative hoặc dependency cần giữ.
- Có danh sách record cụ thể và phương pháp tiêu hủy.

### 12.2. Quy trình tiêu hủy

1. Tạo disposition request.
2. Liệt kê record ID, loại, owner, location và retention trigger.
3. Kiểm tra legal hold và exception.
4. Lấy phê duyệt.
5. Thực hiện xóa/tiêu hủy theo phương pháp phù hợp với media và policy.
6. Xác minh bản sao và replica thuộc phạm vi disposition.
7. Ghi disposition certificate/log, người thực hiện và thời điểm.
8. Cập nhật inventory và retention status.

### 12.3. Bản sao lưu và replica

Tiêu hủy khỏi archive không đồng nghĩa xóa ngay mọi bản backup. Cần tuân thủ backup retention, legal hold và quy trình crypto-erasure hoặc expiry phù hợp. Phải ghi rõ phạm vi hệ thống nào đã disposition và bản sao nào còn tồn tại theo policy.

### 12.4. Không tự xóa

Project Manager hoặc contractor không tự xóa hồ sơ chính thức để giải phóng dung lượng. Disposition là một quyết định records governance có phê duyệt và bằng chứng.

## 13. Bàn giao hồ sơ và tri thức cho vận hành

### 13.1. Hồ sơ cần chuyển cho Operations

Không phải toàn bộ project archive đều trở thành tài liệu vận hành hằng ngày. Cần chọn và bàn giao bộ hồ sơ vận hành dễ dùng:

- Process maps, SOP và work instructions đã được duyệt.
- Role catalog, access matrix, approval matrix và SoD controls.
- Configuration baseline, transport/deployment history và dependency.
- Interface inventory, API contract, certificate/secret owner và monitoring.
- Data model, mapping, data owner, reconciliation và known data issue.
- Job schedule, batch calendar, background processing và recovery procedure.
- Cutover record, rollback plan, known issues và risk acceptance còn hiệu lực.
- Test evidence, regression scope và business sign-off.
- Incident, problem, change và escalation procedure.
- Vendor contact, warranty, support entitlement và SLA.
- Training material, super user network và knowledge base.

### 13.2. Phân biệt project archive với operational handover pack

| Project archive | Operational handover pack |
|---|---|
| Lưu toàn bộ hồ sơ chính thức theo retention | Chỉ chứa tài liệu cần vận hành và support |
| Có draft/superseded theo policy | Ưu tiên bản hiện hành đã duyệt |
| Phục vụ audit, truy xuất lịch sử và tranh chấp | Phục vụ xử lý công việc hằng ngày |
| Quyền theo records classification | Quyền theo support/operations role |
| Có retention/disposition | Có owner cập nhật và release lifecycle |

### 13.3. Knowledge transfer

Knowledge transfer cần có:

- Người bàn giao và người nhận.
- Nội dung/phạm vi.
- Session hoặc walkthrough.
- Tài liệu tham chiếu.
- Thực hành xử lý tình huống.
- Câu hỏi/điểm chưa rõ.
- Kết quả xác nhận năng lực.
- Action còn mở và owner.

Không coi việc gửi link tài liệu là hoàn tất chuyển giao. Người nhận phải biết tìm, hiểu và thực hiện các tác vụ cần thiết.

### 13.4. Handover acceptance

Operations Owner xác nhận:

- Tài liệu cần dùng đã nhận và truy cập được.
- Runbook đã được walkthrough hoặc diễn tập.
- Support roster và escalation rõ.
- Known issue/risk có owner và SLA.
- Monitoring, alert và backup/recovery đã sẵn sàng.
- Vendor support và entitlement còn hiệu lực.
- Quyền production và quyền quản trị đã được rà soát.

Nếu chưa đạt, cần ghi rõ điều kiện, owner và ngày hoàn tất; không ký bàn giao chung chung.

## 14. Quản lý công việc còn mở sau nghiệm thu

### 14.1. Phân loại open items

| Loại | Ví dụ | Owner sau bàn giao |
|---|---|---|
| Critical defect | Lỗi ảnh hưởng posting hoặc payment | Application/Process Owner, theo major incident |
| Minor defect | Lỗi giao diện không ảnh hưởng giao dịch trọng yếu | Product/Application Support |
| Enhancement | Cải tiến ngoài scope đã nghiệm thu | Product Owner/Change Governance |
| Risk acceptance | Rủi ro được chấp nhận có thời hạn | Risk Owner |
| Waiver/condition | Điều kiện còn phải hoàn tất | Condition Owner |
| Data cleanup | Làm sạch master hoặc exception còn lại | Data Owner |
| Technical debt | Tối ưu cấu hình/code/monitoring | IT/Application Owner |
| Vendor action | Deliverable hoặc warranty action còn mở | Vendor Manager/Contract Owner |
| Training/adoption | Nhóm người dùng cần coaching | Process Owner/Change Lead |

### 14.2. Chuyển owner và SLA

Mỗi open item phải có:

- Mã và mô tả.
- Mức độ/tác động.
- Trạng thái và bằng chứng.
- Owner hiện tại và owner nhận.
- Due date/SLA.
- Workaround và risk.
- Escalation path.
- Điều kiện đóng.

Không chuyển một danh sách issue mà không có người nhận xác nhận. Owner mới phải đồng ý nhận trách nhiệm và có đủ quyền/nguồn lực.

### 14.3. Điều kiện để dự án có thể đóng khi còn open items

Chỉ đóng nếu governance cho phép, các mục còn lại không vi phạm hard gate và đã được chuyển chính thức cho tổ chức vận hành/sản phẩm. Không dùng nhãn “post-project” để che defect hoặc nghĩa vụ chưa được chấp nhận.

## 15. Giải phóng nhân sự dự án

### 15.1. Phân loại nguồn lực

- Nhân sự nội bộ được điều động từ đơn vị nghiệp vụ.
- Project manager, architect, functional/technical lead.
- Key user, super user và process owner.
- Contractor và chuyên gia tư vấn.
- Nhân sự vendor theo statement of work.
- Nhân sự support/hypercare chuyển sang vận hành.

### 15.2. Điều kiện trước khi release

- Deliverable và trách nhiệm đã được nghiệm thu/bàn giao.
- Knowledge transfer hoàn tất.
- Open issue và risk có owner nhận.
- Timesheet, expense và invoice được xác nhận.
- Contract milestone, notice period và nghĩa vụ bảo hành được xử lý.
- Tài khoản, quyền và thiết bị được thu hồi hoặc chuyển giao đúng.
- Người quản lý đơn vị gốc xác nhận ngày quay lại công việc.
- Lịch trực/support không bị đứt quãng.

### 15.3. Release theo đợt

Không giải phóng toàn bộ key user, architect hoặc technical lead cùng một thời điểm nếu còn các mốc:

- First close hoặc first payroll.
- First payment/collection cycle.
- First inventory valuation.
- Warranty transition.
- Critical defect remediation.
- Audit hoặc regulatory evidence.

Có thể giảm dần effort theo kế hoạch, giữ một nhóm hỗ trợ chuyển tiếp và chốt ngày release cuối khi Operations nhận đủ năng lực.

### 15.4. Chuyển nhân sự về đơn vị gốc

Với nhân sự nội bộ, ghi rõ:

- Ngày kết thúc phân công dự án.
- Line manager nhận lại.
- Công việc đang bàn giao.
- Kỹ năng/đào tạo đã hoàn tất.
- Quyền dự án cần thu hồi.
- Nghĩa vụ hỗ trợ sau release nếu còn.

Không mặc định rằng kết thúc phân công đồng nghĩa được giữ mọi quyền ERP đã cấp trong dự án.

## 16. Kết thúc hợp đồng và nhà cung cấp

### 16.1. Contract closeout

Kiểm tra:

- Scope of work và deliverable list.
- Acceptance certificate và nghiệm thu theo milestone.
- Timesheet, expense, invoice và payment.
- Change order và claim.
- Warranty/support period.
- SLA, service credit và nghĩa vụ bảo mật.
- IP ownership, source code, documentation và license rights.
- Data return/deletion và subcontractor obligations.
- Open dispute, liability và notice requirement.

### 16.2. Vendor exit

Trước khi vendor rời dự án:

- Xác nhận tài liệu và deliverable đã bàn giao.
- Chuyển knowledge và contact/escalation.
- Thu hồi tài khoản, VPN, remote access, API key và badge.
- Xác nhận dữ liệu công ty đã được trả lại hoặc xử lý theo hợp đồng.
- Xác nhận thiết bị được trả.
- Chuyển license/support entitlement cho owner doanh nghiệp.
- Lưu exit checklist và sign-off.

### 16.3. Warranty và support còn hiệu lực

Đóng dự án không làm mất quyền bảo hành hoặc support đã mua. Contract Owner phải ghi:

- Ngày bắt đầu/kết thúc.
- Phạm vi được hỗ trợ.
- Kênh mở ticket.
- Severity/response target.
- Điều kiện loại trừ.
- Renewal/notice date.
- Người quản lý hợp đồng sau dự án.

### 16.4. Không đóng hợp đồng chỉ dựa trên việc nhà cung cấp đã rời site

Cần xác nhận nghĩa vụ tài chính, IP, bảo mật, dữ liệu, warranty và các claim còn mở theo hợp đồng.

## 17. Thu hồi quyền và danh tính tạm thời

### 17.1. Danh mục cần rà soát

- User account ERP và module.
- Privileged/admin account.
- VPN, remote desktop và bastion.
- Cloud console, subscription và service portal.
- Source control, CI/CD, artifact repository.
- Database, middleware, API gateway và message broker.
- Service account, integration identity, API key và certificate.
- Shared mailbox, group, distribution list và collaboration space.
- Physical access badge, token và thiết bị MFA.

### 17.2. Quy trình deprovisioning

1. Nhận xác nhận kết thúc phân công/hợp đồng.
2. Đối chiếu identity với HR/vendor roster.
3. Xác định account, role, group, token, key và certificate liên quan.
4. Xác định account nào cần chuyển owner thay vì xóa.
5. Thu hồi hoặc disable đúng effective time.
6. Rotate shared secret/key nếu có khả năng contractor từng biết.
7. Kiểm tra session/token còn hiệu lực và revoke khi cần.
8. Xác minh access thực tế đã bị chặn.
9. Lưu ticket, approver, executor và timestamp.

### 17.3. Service account

Service account phục vụ tích hợp có thể cần tồn tại sau khi dự án đóng. Không xóa chỉ vì account được tạo trong dự án. Cần:

- Chỉ định technical và business owner mới.
- Xác nhận purpose, scope và dependency.
- Rotate credential nếu cần.
- Kiểm tra certificate expiry.
- Đưa vào inventory và access review.
- Gỡ các quyền tạm không còn cần.

### 17.4. Emergency access

Break-glass hoặc emergency role phải được review, thu hồi hoặc chuyển thành cơ chế vận hành chính thức có owner, approval, monitoring và expiry. Không để tài khoản khẩn cấp của dự án tồn tại vô thời hạn.

## 18. Giải phóng môi trường, hạ tầng và license

### 18.1. Phân loại môi trường

- Development.
- Sandbox.
- SIT/integration test.
- UAT.
- Performance/security test.
- Rehearsal/pre-production.
- Production.
- Temporary migration/staging.
- Vendor-hosted environment.

Không decommission môi trường chỉ vì go-live đã hoàn tất. Cần kiểm tra warranty, audit, regression, defect remediation và nhu cầu phục hồi.

### 18.2. Điều kiện decommission

- Không còn workload hoặc dependency.
- Data owner xác nhận dữ liệu đã archive/migrate hoặc không cần giữ.
- Backup/restore requirement được đáp ứng.
- Log/evidence đã được lưu theo policy.
- DNS, route, firewall, certificate và secret được xử lý.
- Interface, scheduler, job và monitoring được cập nhật.
- License/subscription được giải phóng đúng điều khoản.
- Cost owner xác nhận chi phí dừng.
- Operations/Infrastructure Owner phê duyệt.

### 18.3. Hạ tầng và tài sản

Kiểm kê server, VM, storage, database, network, cloud resource, endpoint device, test phone, token và thiết bị vendor. Quyết định retain, repurpose, return, wipe hoặc dispose theo owner, security và asset policy.

### 18.4. License và subscription

Kiểm tra:

- Named user/concurrent user.
- Developer/test/production license.
- Database, middleware, monitoring, backup và security tool.
- SaaS subscription và third-party connector.
- License transferability và renewal.
- Data export/portability và termination notice.

Chỉ thu hồi license khi không còn phụ thuộc, không vi phạm hợp đồng và đã có owner cho quyền sử dụng sau dự án.

### 18.5. Decommission có bằng chứng

Ghi resource ID, environment, owner, action, date, approver, backup/archive reference, data disposition và kết quả kiểm tra. Không xóa VM/database/bucket chỉ qua một yêu cầu chat không có change/asset record.

## 19. Chốt ngân sách và nghĩa vụ tài chính dự án

### 19.1. Đối chiếu ngân sách

Trước khi đóng cost center/project code, Finance/PMO cần đối chiếu:

- Approved budget và các lần rebaseline.
- Actual cost đã ghi nhận.
- Accrual và chi phí đã phát sinh nhưng chưa nhận invoice.
- Purchase order/contract còn commitment.
- Invoice, expense, travel và timesheet chưa xử lý.
- Change order, claim và service credit.
- Capex/opex classification.
- Asset capitalization hoặc project-in-progress transfer nếu áp dụng.
- Cost allocation theo pháp nhân, workstream và kỳ.

### 19.2. Xử lý commitment còn lại

Không đóng project code khi còn purchase order hoặc commitment chưa được xử lý. Cần xác định:

- Phần công việc đã hoàn thành và được nghiệm thu.
- Phần chưa thực hiện có cần cancel hay chuyển sang vận hành.
- Invoice còn chờ và accrual cần ghi nhận.
- Retention/holdback hoặc milestone payment.
- Warranty/support cost được chuyển sang budget vận hành.

### 19.3. Đóng mã dự án

Chỉ khóa project code/cost center sau khi Finance xác nhận:

- Actual và accrual đã đối chiếu.
- Commitment được đóng hoặc chuyển owner.
- Chi phí cuối đã được phân bổ.
- Tài sản/project-in-progress được xử lý.
- Báo cáo final cost được phát hành.
- Người có thẩm quyền phê duyệt.

Không khóa mã dự án chỉ vì Project Manager đã hoàn tất báo cáo tổng kết.

## 20. Giải phóng nguồn lực theo trình tự

### 20.1. Nguyên tắc dependency-first

Thứ tự giải phóng phải dựa trên phụ thuộc:

1. Xác nhận deliverable và hồ sơ đã được nghiệm thu.
2. Bàn giao vận hành, knowledge và open items.
3. Chuyển ownership cho tài khoản, license, service account, hợp đồng và môi trường cần duy trì.
4. Thu hồi quyền tạm và quyền của người/vendor kết thúc nhiệm vụ.
5. Decommission resource không còn dependency.
6. Kết thúc hợp đồng, chốt invoice và cost.
7. Release nhân sự theo lịch đã thống nhất.
8. Đóng project code, governance và repository quyền ghi.

Một số bước có thể song song nếu dependency rõ; không thu hồi quyền hoặc hạ tầng trước khi owner nhận đã xác nhận.

### 20.2. Release matrix

| Nguồn lực | Điều kiện release | Người xác nhận |
|---|---|---|
| Key user | Đã chuyển giao và đơn vị gốc nhận lại | Line Manager/Process Owner |
| Contractor | Deliverable, timesheet, access và thiết bị đã xử lý | Contract Owner/Manager |
| Vendor specialist | Knowledge transfer, acceptance và exit obligations | Vendor Manager/Operations |
| Project admin | Governance và archive đã bàn giao | PMO/Records Owner |
| Service account | Có owner vận hành và scope đã rà soát | Integration/Security Owner |
| Test environment | Không còn test/warranty/audit dependency | Test Manager/Operations |
| Cloud/VM/database | Data, backup, logs và dependencies đã xử lý | Infrastructure/Data Owner |
| License | Không còn nhu cầu và hợp đồng cho phép | Application/Procurement Owner |
| Device/asset | Đã return, wipe, reassign hoặc dispose | Asset/Security Owner |
| Project budget/code | Actual, accrual, commitment đã chốt | Finance Controller |

### 20.3. Không release nếu chưa có receiving owner

Mỗi tài nguyên hoặc trách nhiệm chuyển giao phải có người nhận, ngày hiệu lực và bằng chứng chấp thuận. Nếu không có người nhận, phải escalated để chỉ định owner trước khi giải phóng nguồn lực dự án.

## 21. Lập kế hoạch giảm dần và release đội dự án

### 21.1. Resource release plan

Kế hoạch nên ghi:

- Resource/person/team/vendor.
- Vai trò và nhiệm vụ hiện tại.
- Dependency còn lại.
- Receiving owner.
- Knowledge transfer date.
- Last working/support date.
- Access/asset/contract action.
- Approval.
- Status và exception.

### 21.2. Theo mốc vận hành

Có thể release theo các mốc:

- Sau UAT và trước cutover: giảm một phần tester/consultant nếu test scope đã đóng.
- Sau go-live ổn định: giảm hypercare theo xu hướng incident và backlog.
- Sau first close/first payroll/first payment: release các SME chỉ cần trong chu kỳ đầu.
- Sau warranty/critical defect milestone: kết thúc nhóm chuyên gia cuối cùng.

Mốc cụ thể phụ thuộc phạm vi ERP và điều kiện hợp đồng. Không mặc định một số ngày cố định cho mọi dự án.

### 21.3. Giữ continuity

Trước khi release người nắm tri thức độc nhất:

- Tài liệu hóa cấu hình và quyết định.
- Có người thay thế đã walkthrough.
- Chuyển quyền truy cập cần thiết.
- Kiểm tra escalation contact.
- Lưu known issue và workaround.
- Xác nhận support coverage ngoài giờ/ca vận hành.

## 22. Governance và phê duyệt đóng dự án

### 22.1. Các xác nhận chuyên môn

| Domain | Xác nhận |
|---|---|
| Business/Process | Scope, quy trình, acceptance và open item |
| Finance | Reconciliation, cost close, accounting và financial sign-off |
| Data | Data quality, migration evidence, ownership và retention |
| Security/IAM | Access review, SoD, credential và security evidence |
| IT/Architecture | Configuration, integration, technical documentation và dependency |
| Operations | Runbook, monitoring, support, recovery và service ownership |
| Procurement/Legal | Contract, vendor exit, license, warranty và legal hold |
| Records Management | Archive inventory, classification, retention và access |
| PMO | Deliverable, schedule, governance và closure report |

### 22.2. Quyết định cuối

Sponsor/Steering Committee hoặc người được ủy quyền xem:

- Acceptance/sign-off theo domain.
- Open items và risk acceptance.
- Archive acceptance.
- Operations handover.
- Resource release status.
- Contract/financial close.
- Outstanding obligations và kế hoạch theo dõi.

### 22.3. Điều kiện đóng

Một dự án có thể được đề nghị đóng khi:

- Scope/deliverables đã được nghiệm thu hoặc ngoại lệ được xử lý đúng governance.
- Operations nhận ownership và support.
- Critical issue/hard gate không còn mở.
- Risk/waiver còn hiệu lực có owner, scope và expiry.
- Hồ sơ chính thức đã được archive và kiểm tra.
- Contract, vendor và cost được chốt hoặc chuyển owner.
- Quyền tạm, thiết bị và môi trường được giải phóng theo kế hoạch.
- Các nghĩa vụ còn lại có owner và due date.
- Sponsor/Steering phê duyệt closure.

### 22.4. Phân biệt project closure và service acceptance

Project closure xác nhận công việc dự án, hồ sơ, tài chính và nguồn lực đã được xử lý. Service acceptance xác nhận đơn vị vận hành có thể nhận trách nhiệm cung cấp dịch vụ. Hai quyết định liên quan nhưng không thay thế nhau.

## 23. Project closure report

Closure report nên tóm tắt:

- Mục tiêu và phạm vi được duyệt.
- Deliverables đã hoàn thành và acceptance.
- Kết quả vận hành, KPI và lợi ích kỳ vọng.
- Budget baseline, actual và variance.
- Milestone, schedule và thay đổi chính.
- Open items, risk, waiver và nghĩa vụ còn lại.
- Operations handover và support model.
- Archive location, owner và retention governance.
- Vendor/contract closeout.
- Resource release status.
- Lessons learned.
- Quyết định đóng và chữ ký.

Không chỉ ghi “hoàn thành đúng kế hoạch”. Báo cáo cần nêu variance, ngoại lệ và điều gì được chuyển sang vận hành.

## 24. Lessons learned và tái sử dụng tri thức

### 24.1. Thu thập bài học

Tổ chức retrospective với Business, Finance, IT, Data, Security, Vendor và Operations. Thu thập:

- Điều gì hiệu quả và vì sao.
- Điều gì gây chậm hoặc làm tăng chi phí.
- Lỗi thiết kế, migration, integration hoặc cutover.
- Quyết định nào thiếu dữ liệu.
- Kiểm soát nào phát hiện lỗi sớm hoặc thất bại.
- Năng lực và vai trò nào cần cải thiện.
- Điều gì nên chuẩn hóa cho wave/pháp nhân tiếp theo.

### 24.2. Chuyển lessons learned thành hành động

Mỗi bài học cần:

- Context và evidence.
- Root cause hoặc điều kiện góp phần.
- Recommendation.
- Owner.
- Due date.
- Nơi áp dụng.
- Cách đo hiệu lực.

Không ghi lời phê bình cá nhân hoặc suy đoán không có bằng chứng. Tập trung vào quy trình, quyết định và điều kiện hệ thống.

### 24.3. Tái sử dụng

Chỉ đưa tài liệu vào template/knowledge base dùng lại sau khi loại bỏ dữ liệu nhạy cảm, thông tin khách hàng và cấu hình bí mật. Xác định owner cập nhật khi template hoặc nền tảng thay đổi.

## 25. Mẫu Project Records Inventory

~~~text
PROJECT RECORDS INVENTORY

Project ID:
Project Name:
Legal Entity / Country:
Closure Date:
Records Owner:
Authoritative Repository:

Record ID:
Title / Record Type:
Workstream / Process / Module:
Legal Entity / Site:
Author / Reviewer / Approver:
Version / Status:
Approval / Effective Date:
Related Requirement / Test / Change / Risk ID:
Classification:
Personal / Sensitive Data: [Yes/No + category]
Authoritative Location:
File Format / Application Dependency:
Retention Trigger:
Retention Period: [Reference approved schedule]
Legal Hold: [Yes/No + reference]
Access Group:
Integrity Reference:
Last Retrieval Test:
Disposition Eligibility / Review Date:
Notes / Exceptions:
~~~

## 26. Mẫu Archive Transfer and Acceptance

~~~text
ARCHIVE TRANSFER AND ACCEPTANCE

Project ID:
Transfer Date:
From Owner:
Receiving Records Owner:
Repository / Archive Location:

1. SCOPE
Record categories:
Record count:
Excluded records and rationale:
Sensitive/restricted categories:
Legal hold references:

2. COMPLETENESS
Deliverable inventory reconciled:
Requirements/design records:
Configuration/release records:
Migration/reconciliation records:
Security/access records:
SIT/UAT/sign-off records:
Cutover/go-live/risk records:
Contract/finance records:
Operations handover records:

3. INTEGRITY AND ACCESS
Metadata validated:
Version/status validated:
Hash/integrity check:
Read/open test:
Search/retrieval test:
Access control test:
Audit trail available:

4. RETENTION
Retention schedule reference:
Retention triggers:
Legal hold:
Review/disposition owner:

5. EXCEPTIONS
Missing/invalid records:
Action owner:
Due date:
Risk/waiver:

6. ACCEPTANCE
Transferred by:
Checked by:
Receiving Records Owner:
Records Management:
Date/time/timezone:
Acceptance status:
~~~

## 27. Mẫu Resource Release Register

| Resource ID | Person/team/vendor/asset | Current owner | Receiving owner | Dependency | Release action | Effective date | Access/asset/contract check | Approver | Status |
|---|---|---|---|---|---|---|---|---|---|
| [ID] | [Resource] | [Owner] | [Owner] | [Dependency] | [Return/disable/transfer/retain] | [Date] | [Evidence] | [Authority] | [State] |

Resource Release Register cần phản ánh cả nguồn lực được giải phóng và nguồn lực được giữ lại để vận hành. Trạng thái Retained phải có owner, purpose, cost center, review date và điều kiện kết thúc.

## 28. Mẫu Project Closure Decision Record

~~~text
PROJECT CLOSURE DECISION

Project ID / Name:
Closure Date:
Sponsor:
Project Manager:
Receiving Operations Owner:

DELIVERABLE ACCEPTANCE
Scope/deliverable status:
Business sign-off:
Finance sign-off:
Data sign-off:
Security/IAM sign-off:
IT/Architecture sign-off:
Operations/service acceptance:
Procurement/Legal sign-off:

RECORDS AND ARCHIVE
Records inventory complete:
Archive acceptance:
Retention/legal hold:
Retrieval/access/integrity test:
Outstanding archive actions:

RESOURCES AND FINANCIAL CLOSE
People/contractor release:
Vendor/contract close:
Access deprovisioning:
Environment/license/asset release:
Budget/actual/accrual/commitment close:
Project code closure:

OPEN ITEMS AND OBLIGATIONS
Open defects/risks/waivers:
Receiving owner and due date:
Warranty/support obligations:
Audit/legal obligations:
Outstanding decisions:

DECISION
Approve Closure / Conditional Closure / Hold:
Conditions and rationale:
Decision authority:
Date/time/timezone:
Evidence/record references:

SIGN-OFF
Project Manager:
Business Sponsor:
Finance:
Operations:
Records Owner:
Procurement/Legal:
Steering/Authorized Approver:
~~~

## 29. Ma trận kiểm thử archive và resource release

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| CLS-01 | Deliverable đã nghiệm thu nhưng không có bản chính thức | Archive completeness fail |
| CLS-02 | File được copy nhưng metadata thiếu | Chưa được chấp nhận archive |
| CLS-03 | Có hai bản Approved khác nội dung | Xác định authoritative version và giữ history |
| CLS-04 | Hồ sơ UAT thiếu sign-off hoặc evidence | Open action; không đánh dấu complete |
| CLS-05 | Archive không mở được định dạng native | Tạo format/access remediation trước acceptance |
| CLS-06 | Hash thay đổi sau transfer | Điều tra integrity và chuyển lại bản đúng |
| CLS-07 | User không có quyền vẫn đọc được restricted record | Security incident/access remediation |
| CLS-08 | Legal hold đang hiệu lực nhưng record đến hạn retention | Chặn disposition |
| CLS-09 | Retention period chưa có policy reference | Không tự đặt hạn; escalated Records/Legal |
| CLS-10 | Project Manager yêu cầu xóa folder làm việc | Chỉ xóa theo disposition/records policy |
| CLS-11 | Archive chỉ có backup database | Không thay thế hồ sơ chính thức |
| CLS-12 | Không tìm lại được decision record theo ID | Retrieval test fail |
| CLS-13 | Vendor rời dự án nhưng remote account còn active | Deprovisioning incomplete |
| CLS-14 | Contractor kết thúc nhưng VPN token còn hiệu lực | Thu hồi/revoke và xác minh |
| CLS-15 | Service account cần tiếp tục chạy integration | Chuyển owner, review scope và credential |
| CLS-16 | Test environment còn phục vụ warranty/regression | Không decommission trước khi dependency được giải quyết |
| CLS-17 | Cloud resource không có owner/cost center sau closure | Chưa release; chỉ định owner |
| CLS-18 | License được hủy nhưng Operations còn cần support entitlement | Không release license; xác nhận hợp đồng |
| CLS-19 | Vendor deliverable đã nhận nhưng invoice/claim còn mở | Contract closeout chưa hoàn tất |
| CLS-20 | Project code đóng khi còn commitment | Finance closure fail |
| CLS-21 | Key user release trước khi first close và handover | Resource release plan fail |
| CLS-22 | Open defect chuyển sang Operations nhưng không có owner | Handover incomplete |
| CLS-23 | Risk acceptance hết hạn nhưng không có review owner | Closure governance fail |
| CLS-24 | Project archive hoàn tất nhưng Operations chưa nhận runbook | Service acceptance chưa đạt |
| CLS-25 | Resource release register không có approver/effective date | Không đủ bằng chứng release |
| CLS-26 | Project closure report không nêu variance/open obligations | Closure pack incomplete |
| CLS-27 | Lessons learned chứa dữ liệu cá nhân/secret | Redact/classify trước khi tái sử dụng |
| CLS-28 | Backup còn tồn tại sau archive disposition | Kiểm tra backup retention và disposition scope |
| CLS-29 | Người thực hiện decommission tự phê duyệt | Segregation/approval check fail |
| CLS-30 | Project code, access và archive đóng cùng lúc không có dependency check | Reopen closure review và kiểm tra continuity |

## 30. Chỉ số đo lường chất lượng đóng dự án

| Chỉ số | Cách hiểu |
|---|---|
| Archive completeness rate | Tỷ lệ hồ sơ bắt buộc có trong archive |
| Metadata completeness | Tỷ lệ record có đủ metadata bắt buộc |
| Retrieval success rate | Tỷ lệ hồ sơ tìm và mở được trong kiểm tra |
| Integrity exception count | Số lỗi integrity/version sau transfer |
| Legal hold compliance | Tỷ lệ hồ sơ legal hold được bảo toàn |
| Retention schedule coverage | Tỷ lệ record type có schedule đã duyệt |
| Access cleanup rate | Tỷ lệ quyền tạm/vendor được thu hồi đúng hạn |
| Resource release completion | Tỷ lệ nguồn lực release/transfer theo plan |
| Open item ownership coverage | Tỷ lệ open item có owner nhận và due date |
| Contract closeout rate | Tỷ lệ hợp đồng/milestone được chốt |
| Budget close variance | Chênh lệch actual/forecast/final budget |
| Environment/license utilization | Tài nguyên còn giữ có owner và purpose |
| Handover acceptance rate | Tỷ lệ domain/Operations sign-off |
| Post-closure action aging | Tuổi hành động còn mở sau đóng |

Không dùng tỷ lệ archive cao để che việc hồ sơ không truy xuất được; không dùng tỷ lệ release cao để khuyến khích thu hồi tài nguyên trước khi bàn giao hoàn tất.

## 31. Bài tập thực hành

### Đề bài

Một dự án triển khai ERP cho hai pháp nhân đã go-live và hoàn tất nghiệm thu nghiệp vụ. Project Manager chuẩn bị đóng dự án. Qua rà soát, phát hiện:

1. Một số bản UAT sign-off nằm trong thư mục cá nhân; chưa có bản chính thức trong repository.
2. Có hai phiên bản architecture design được đánh dấu Approved nhưng không rõ bản nào là cuối.
3. Hồ sơ test chứa dữ liệu nhân viên thật; thư mục hiện cho toàn bộ nhóm dự án truy cập.
4. Một audit request đang mở và yêu cầu giữ lại hồ sơ migration, access và cutover.
5. Vendor consultant sẽ kết thúc hợp đồng; tài khoản VPN và cloud console vẫn active.
6. Một service account vẫn chạy interface ERP–WMS và cần tiếp tục sau dự án.
7. Môi trường UAT vẫn được dùng cho regression trong thời gian warranty.
8. Có một cloud sandbox không còn workload nhưng vẫn phát sinh chi phí.
9. Một purchase order còn commitment; invoice cuối của vendor chưa nhận.
10. Key user Finance được lên lịch release trước first financial close.

Hãy:

1. Lập nhóm hồ sơ cần bổ sung vào archive và xác định authoritative version.
2. Phân loại hồ sơ nhạy cảm và đề xuất quyền truy cập.
3. Xác định tác động của audit request tới retention/disposition.
4. Lập resource release action cho vendor, service account, UAT và sandbox.
5. Xác định điều kiện trước khi release key user Finance.
6. Xác định việc cần làm với PO, invoice và project code.
7. Chọn domain owner và approver cho archive acceptance, access cleanup, decommission và cost close.
8. Lập điều kiện project closure hoặc conditional closure.

### Gợi ý tự đối chiếu

1. Lấy UAT sign-off từ người sở hữu, xác minh chữ ký/version rồi chuyển bản chính thức; xác định architecture version qua decision/change history và đánh dấu bản cũ Superseded, không xóa.
2. Hồ sơ test có dữ liệu nhân viên thật phải phân loại theo policy, hạn chế access group, mask bản dùng lại và lưu bản evidence theo retention phù hợp.
3. Audit request là legal/audit hold theo chỉ thị chính thức; giữ các record liên quan, tạm dừng disposition và ghi scope/authority.
4. Thu hồi VPN/cloud console của vendor tại thời điểm kết thúc; chuyển owner service account ERP–WMS, review scope/secret/monitoring; giữ UAT tới khi warranty/regression owner xác nhận; decommission sandbox sau khi kiểm tra data, backup, dependency và cost.
5. Key user Finance chỉ release khi first close hoặc coverage được Operations/Finance xác nhận, knowledge transfer hoàn tất và người nhận sẵn sàng.
6. Đối chiếu PO commitment, công việc đã nghiệm thu, invoice/accrual và claim; chỉ đóng project code khi Finance xác nhận actual/commitment/accrual.
7. Records Owner/Records Management và domain owners ký archive; IAM/Security ký access; Infrastructure/Operations ký decommission; Procurement/Legal và Finance ký contract/cost.
8. Chỉ closure khi các hard gate và service acceptance đạt. Nếu một nghĩa vụ không trọng yếu được phép chuyển tiếp, ghi owner, scope, due date và authority trong conditional closure; audit hold và access vendor chưa xử lý là blocker cho các hoạt động tương ứng.

## 32. Checklist nghiệm thu lưu trữ và giải phóng nguồn lực

- [ ] Deliverable inventory đối chiếu với scope, hợp đồng và acceptance.
- [ ] Hồ sơ chính thức có authoritative version, status và approver.
- [ ] Archive inventory có owner, metadata, classification và location.
- [ ] Records được chuyển và kiểm tra số lượng, integrity, format và retrieval.
- [ ] Project archive và operational handover pack được phân biệt.
- [ ] Retention schedule có căn cứ policy/pháp lý đã xác minh.
- [ ] Legal hold/audit hold được ghi nhận và bảo toàn.
- [ ] Restricted/personal data có quyền truy cập và bảo vệ phù hợp.
- [ ] Backup không bị dùng thay cho archive.
- [ ] Disposition có request, approval, scope và evidence.
- [ ] Operations nhận SOP, runbook, role, interface, monitoring và support contact.
- [ ] Knowledge transfer có người nhận và xác nhận năng lực.
- [ ] Open item/risk/waiver có owner, SLA, due date và điều kiện đóng.
- [ ] Nhân sự nội bộ được xác nhận ngày release và line manager nhận lại.
- [ ] Contractor/vendor được xử lý contract, invoice, data và asset.
- [ ] Vendor access, VPN, badge, token và cloud account được thu hồi đúng hạn.
- [ ] Service account còn dùng có owner, purpose, scope và review date.
- [ ] Emergency/privileged access được thu hồi hoặc chuyển governance chính thức.
- [ ] Environment/decommission có dependency, backup, log và approval.
- [ ] License/subscription được giữ hoặc release theo nhu cầu và hợp đồng.
- [ ] Resource Release Register có receiving owner và effective date.
- [ ] Actual, accrual, commitment, invoice và asset được đối chiếu.
- [ ] Project code chỉ đóng sau Finance approval.
- [ ] Lessons learned được làm sạch dữ liệu nhạy cảm trước khi tái sử dụng.
- [ ] Closure report nêu variance, open obligations và support transition.
- [ ] Domain sign-offs và Steering/authorized closure decision được lưu.

**Điểm cốt lõi:** Dự án chỉ đóng an toàn khi hồ sơ chính thức có thể truy xuất và được quản trị theo retention, quyền truy cập và legal hold; đồng thời mọi trách nhiệm, hợp đồng, quyền, tài sản, môi trường và chi phí đã được chuyển giao hoặc giải phóng có phê duyệt. Không xóa hồ sơ để dọn dự án và không thu hồi nguồn lực trước khi có receiving owner, bằng chứng bàn giao và xác nhận continuity.
