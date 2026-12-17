# Đối chiếu deliverable thực tế với phạm vi được chấp thuận

## 1. Mục tiêu và bối cảnh nghiệm thu, đóng dự án

Khi dự án ERP gần hoàn tất, nhóm dự án cần xác định những gì đã thực sự được bàn giao, những gì đáp ứng tiêu chí nghiệm thu và những gì còn thiếu so với phạm vi đã được phê duyệt. Việc này phải dựa trên baseline phạm vi, danh sách deliverable, tiêu chí chấp nhận và bằng chứng thực tế. Một hạng mục có thể đã được cấu hình hoặc trình diễn nhưng chưa đủ điều kiện nghiệm thu; một tài liệu có thể đã được gửi nhưng chưa được phê duyệt; một chức năng có thể chạy được nhưng chưa đáp ứng quy trình, bảo mật hoặc khả năng vận hành đã cam kết.

**Đối chiếu deliverable thực tế với phạm vi được chấp thuận** là quá trình so sánh kết quả bàn giao với phạm vi, yêu cầu, WBS, hợp đồng và các thay đổi đã được phê duyệt. Mục tiêu là kết luận từng deliverable ở trạng thái đạt, chưa đạt, thiếu, vượt phạm vi, thay đổi hợp lệ hoặc cần xử lý tiếp; đồng thời xác định người có thẩm quyền nghiệm thu và điều kiện đóng dự án.

Bài học thuộc chương **Nghiệm thu và đóng dự án** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, đối chiếu phải bao phủ cả deliverable quản trị, quy trình, cấu hình, tích hợp, dữ liệu, kiểm thử, đào tạo, cutover, vận hành và chuyển giao.

Sau bài học, người học có thể:
- Xác định đúng baseline phạm vi và phiên bản được chấp thuận.
- Chuyển phạm vi và WBS thành danh mục deliverable có thể kiểm chứng.
- Định nghĩa tiêu chí nghiệm thu và bằng chứng cho từng deliverable.
- Đối chiếu cam kết với kết quả thực tế theo từng hạng mục.
- Phân biệt thiếu deliverable, sai chất lượng, sai phạm vi và thay đổi hợp lệ.
- Đánh giá deliverable kỹ thuật và nghiệp vụ theo đúng vai trò.
- Quản lý open item, defect, waiver và điều kiện nghiệm thu.
- Chuẩn bị biên bản nghiệm thu, hồ sơ đóng dự án và bàn giao BAU.
- Đóng dự án dựa trên bằng chứng, quyết định và trách nhiệm rõ ràng.

**Phạm vi:** cách nghiệm thu, thời hạn phản hồi, điều kiện chấp nhận mặc nhiên, bảo hành, thanh toán và quyền sở hữu sản phẩm phải tuân theo hợp đồng, chính sách và thẩm quyền được áp dụng cho dự án cụ thể. Bài không tự đặt ra điều khoản pháp lý hoặc thương mại thay cho hợp đồng đã ký.

## 2. Phân biệt phạm vi, deliverable, hoạt động và kết quả

Các khái niệm này liên quan nhưng không thể thay thế cho nhau:

| Khái niệm | Ý nghĩa | Ví dụ ERP |
|---|---|---|
| Scope | Công việc và kết quả nằm trong phạm vi được duyệt | Triển khai P2P cho hai pháp nhân |
| Requirement | Nhu cầu hoặc điều kiện phải đáp ứng | Invoice phải được đối chiếu PO và GR |
| Deliverable | Sản phẩm/kết quả cụ thể phải bàn giao | Cấu hình 3-way match, tài liệu thiết kế, báo cáo test |
| Work package | Nhóm công việc quản lý trong WBS | Cấu hình AP và payment |
| Activity | Việc thực hiện để tạo deliverable | Thiết lập tolerance, kiểm thử invoice |
| Milestone | Mốc kiểm soát tiến độ hoặc quyết định | UAT sign-off, Go-live |
| Acceptance criteria | Điều kiện để deliverable được chấp nhận | 100% test case critical pass, không còn blocker |
| Evidence | Bằng chứng chứng minh tiêu chí đạt | Test report, configuration export, sign-off |
| Outcome/benefit | Giá trị kỳ vọng sau khi đưa deliverable vào sử dụng | Giảm thời gian xử lý invoice |

Hoàn thành activity không tự động chứng minh deliverable đạt. Ví dụ, hoàn tất cấu hình không chứng minh quy trình hoạt động đúng; chạy xong migration job không chứng minh dữ liệu đúng; tổ chức đào tạo không chứng minh người dùng đã thực hành được tác vụ.

## 3. Xác định baseline phạm vi có thẩm quyền

### 3.1. Các tài liệu làm căn cứ

Tùy governance và hợp đồng, baseline có thể gồm:
- Hợp đồng, statement of work và phụ lục phạm vi.
- Project charter và mục tiêu đã phê duyệt.
- Scope statement và danh sách in-scope/out-of-scope.
- WBS và WBS dictionary.
- Requirement register hoặc backlog baseline.
- Solution blueprint và thiết kế được ký duyệt.
- Interface inventory và integration specification.
- Data migration strategy, mapping và conversion scope.
- Test strategy, UAT scope và exit criteria.
- Training, cutover, support và handover deliverables.
- Change request đã phê duyệt.
- Biên bản quyết định và ngoại lệ được chấp thuận.

Không sử dụng bản nháp, email trao đổi chưa được phê duyệt hoặc tài liệu lỗi thời làm căn cứ duy nhất để kết luận scope. Nếu hai tài liệu mâu thuẫn, Project Manager/Contract Owner phải xác định thứ tự ưu tiên theo governance và hợp đồng.

### 3.2. Quản lý phiên bản

Với mỗi tài liệu baseline, lưu:
- Tên và ID tài liệu.
- Version và ngày hiệu lực.
- Người lập, người review và approver.
- Trạng thái phê duyệt.
- Phạm vi pháp nhân/site/module áp dụng.
- Liên kết đến change request thay đổi nội dung.
- Nơi lưu bản chính thức.

Đối chiếu phải dùng baseline có hiệu lực tại thời điểm nghiệm thu. Nếu scope thay đổi, phải xác định thay đổi nào đã được phê duyệt và thay đổi nào mới chỉ được đề xuất.

### 3.3. Không tự mở rộng scope

Một yêu cầu mới xuất hiện trong giai đoạn nghiệm thu không tự động trở thành deliverable đã cam kết. Cần xác định đó là:
- Requirement ban đầu chưa được đáp ứng.
- Defect so với thiết kế/baseline.
- Change request ngoài baseline.
- Hạng mục bị loại trừ.
- Ý tưởng cải tiến sau go-live.

Phân loại đúng giúp tránh vừa bỏ sót nghĩa vụ đã cam kết, vừa biến mọi mong muốn mới thành lỗi của dự án.

## 4. Từ scope và WBS đến danh mục deliverable

### 4.1. Phân rã theo kết quả bàn giao

WBS thường mô tả công việc theo gói; deliverable register mô tả kết quả cần nghiệm thu. Một work package có thể tạo nhiều deliverable, và một deliverable có thể phụ thuộc nhiều work package.

Ví dụ:
- Work package: Data Migration.
- Deliverables: mapping được duyệt, migration program/configuration, mock load report, reconciliation report, exception disposition, migration sign-off.

Không chỉ liệt kê tên work package rồi đánh dấu hoàn tất. Cần xác định từng đầu ra có thể kiểm tra độc lập.

### 4.2. Deliverable register

Mỗi deliverable cần có tối thiểu:

| Trường | Nội dung |
|---|---|
| Deliverable ID | Mã duy nhất |
| Deliverable name | Tên sản phẩm/kết quả |
| Scope reference | Scope/WBS/requirement ID |
| Contract reference | Điều khoản/phụ lục liên quan nếu có |
| Owner | Người chịu trách nhiệm bàn giao |
| Acceptance authority | Vai trò có quyền nghiệm thu |
| Description | Mô tả đầu ra và phạm vi |
| Acceptance criteria | Tiêu chí đo được |
| Planned version/date | Phiên bản và ngày dự kiến |
| Actual version/date | Phiên bản và ngày thực tế |
| Evidence reference | Vị trí bằng chứng |
| Status | Planned, submitted, under review, accepted, rejected, conditional |
| Gap/issue/change ID | Liên kết sai lệch hoặc thay đổi |
| Decision/date | Kết luận và thời điểm |

### 4.3. Một deliverable phải có ranh giới rõ

Ví dụ “Tích hợp ERP với WMS” quá rộng để nghiệm thu. Nên tách thành:
- Interface specification và mapping.
- Kết nối xác thực và certificate.
- Message create/update/cancel theo scope.
- Retry, idempotency và error handling.
- Monitoring, queue và dead-letter.
- Reconciliation source-to-target.
- Runbook vận hành và hỗ trợ.
- Test evidence và sign-off.

Ranh giới rõ giúp xác định chính xác phần nào đã bàn giao và phần nào còn thiếu.

## 5. Định nghĩa acceptance criteria trước khi đánh giá

### 5.1. Tiêu chí phải đo được

Một tiêu chí tốt nêu:
- Điều kiện hoặc kết quả cần đạt.
- Phạm vi áp dụng.
- Phương pháp kiểm tra.
- Ngưỡng đạt hoặc tolerance.
- Vai trò xác nhận.
- Bằng chứng cần lưu.

Ví dụ:
- “Tích hợp hoạt động tốt” là tiêu chí mơ hồ.
- “Với các message thuộc scope đã duyệt, hệ thống nhận, xử lý, trả trạng thái và đối soát được; retry cùng business key không tạo chứng từ trùng; các trường hợp reject có error code và owner” là tiêu chí có thể kiểm tra.

### 5.2. Các nhóm tiêu chí

| Nhóm | Nội dung | Ví dụ bằng chứng |
|---|---|---|
| Completeness | Đủ các thành phần đã cam kết | Deliverable inventory, checklist |
| Conformance | Đúng yêu cầu/thiết kế đã duyệt | Requirement traceability, design review |
| Functionality | Chức năng thực hiện đúng | SIT/UAT, test evidence |
| Data integrity | Dữ liệu đúng, đủ, duy nhất và đối soát | Reconciliation report |
| Performance | Đạt SLO/capacity được duyệt | Load test report |
| Security/control | Đúng quyền, SoD, audit | Access test, security sign-off |
| Operability | Có monitoring, backup, runbook, support | Operations readiness |
| Usability/training | Người dùng có thể thực hiện tác vụ | Training attendance, competency check |
| Documentation | Tài liệu đủ, đúng phiên bản và được duyệt | Document register |
| Handover | Đội nhận có tài liệu, quyền và năng lực | Handover sign-off |

### 5.3. Không thay đổi tiêu chí sau khi thấy kết quả

Nếu acceptance criteria cần sửa, phải dùng change control, xác định tác động và xin phê duyệt trước khi đánh giá lại. Không hạ ngưỡng sau khi test fail chỉ để đạt tỷ lệ nghiệm thu mong muốn.

## 6. Quy trình đối chiếu deliverable thực tế

Một quy trình có thể áp dụng:

1. **Freeze baseline:** xác định phiên bản scope, WBS, requirement và change đã duyệt.
2. **Build inventory:** liệt kê deliverable phải có theo phạm vi.
3. **Collect actuals:** thu thập sản phẩm, phiên bản, môi trường và bằng chứng thực tế.
4. **Trace:** liên kết deliverable với scope, requirement, thiết kế và test.
5. **Verify:** kiểm tra tính đầy đủ, chất lượng và khả năng sử dụng.
6. **Classify variance:** phân loại thiếu, không phù hợp, ngoài phạm vi, thay đổi hoặc phụ thuộc.
7. **Decide disposition:** sửa, bổ sung, chấp nhận có điều kiện, loại khỏi scope theo change hoặc chuyển sang phase sau.
8. **Sign off:** người có thẩm quyền ký theo từng deliverable.
9. **Close gaps:** theo dõi action, owner, due date và evidence.
10. **Close project:** xác nhận điều kiện đóng, bàn giao và hồ sơ lưu trữ.

Không đánh dấu “accepted” chỉ vì file đã xuất hiện trong thư mục hoặc vendor đã gửi email thông báo hoàn tất.

## 7. Ma trận đối chiếu scope – deliverable – evidence – acceptance

### 7.1. Mẫu ma trận

| Scope/Requirement | Deliverable cam kết | Kết quả thực tế | Evidence | Kết luận | Action/Owner |
|---|---|---|---|---|---|
| REQ-P2P-01 | Cấu hình 3-way match | Đã cấu hình cho company A/B | Config export, UAT-44 | Đạt nếu test và sign-off đạt | AP Owner |
| REQ-INT-03 | Interface WMS→ERP | Có create GR, thiếu cancel flow | Interface test report | Thiếu một phần | Integration Lead |
| REQ-DAT-02 | Chuyển opening AR | Đã nạp, một số BP mapping sai | Source-target reconciliation | Không đạt | Data Lead |
| REQ-SEC-01 | Role và SoD | Role được cấp, còn conflict chưa xử lý | Access review | Không đạt | Security Owner |
| REQ-TRN-01 | Đào tạo key user | Đã tổ chức lớp, thiếu đánh giá thực hành | Attendance, competency result | Chưa đủ bằng chứng | Training Lead |
| REQ-OPS-02 | Runbook và monitoring | Có runbook, alert chưa cấu hình | Document review, alert test | Đạt một phần | Operations Lead |

Bảng minh họa không phải kết quả của một dự án thật. Khi áp dụng, thay ID, evidence, owner và kết luận bằng dữ liệu của dự án.

### 7.2. Quy tắc truy vết hai chiều

Cần truy vết:
- Từ scope/requirement đến deliverable và bằng chứng.
- Từ deliverable thực tế ngược về scope/requirement được duyệt.

Truy vết chiều thuận giúp phát hiện yêu cầu chưa có kết quả bàn giao. Truy vết chiều ngược giúp phát hiện sản phẩm được tạo nhưng không có căn cứ scope, có thể là phát sinh ngoài phạm vi hoặc tài sản cần quản lý riêng.

### 7.3. Đo độ bao phủ

Có thể theo dõi:
- Scope item có deliverable: số item có liên kết / tổng item thuộc scope.
- Deliverable có evidence: số deliverable có evidence hợp lệ / tổng deliverable.
- Acceptance coverage: số deliverable đã có kết luận / tổng deliverable.
- Critical acceptance coverage: số deliverable critical đã đạt / tổng deliverable critical.

Không dùng tỷ lệ tổng để che giấu một deliverable critical còn thiếu. Báo cáo cần hiển thị cả số lượng, tỷ lệ và danh sách ngoại lệ.

## 8. Phân loại sai lệch khi đối chiếu

### 8.1. Missing deliverable

Deliverable cam kết chưa được bàn giao hoặc thiếu thành phần bắt buộc.

Ví dụ:
- Thiếu interface cho một message type nằm trong scope.
- Chưa có runbook recovery.
- Chưa bàn giao mapping file hoặc exception disposition.
- Thiếu báo cáo kiểm thử bắt buộc.

Disposition: hoàn thành và bàn giao, hoặc xử lý qua change/waiver nếu governance và hợp đồng cho phép.

### 8.2. Delivered but not conforming

Đã bàn giao nhưng không đáp ứng tiêu chí:
- Chức năng sai expected result.
- Mapping sai đối tác hoặc tài khoản.
- Hiệu năng thấp hơn SLO.
- Tài liệu sai phiên bản hoặc không phản ánh cấu hình thực tế.
- Role vi phạm SoD.
- Test evidence không bao phủ case critical.

Disposition: sửa, retest/regression và đánh giá lại.

### 8.3. Partial delivery

Một phần deliverable đã đạt, phần còn lại chưa:
- Một số pháp nhân đã cấu hình, pháp nhân khác chưa.
- Interface create đã chạy, update/cancel còn thiếu.
- Tài liệu thiết kế có nhưng thiếu vận hành và recovery.
- Đào tạo key user hoàn tất nhưng nhóm end user chưa được đào tạo.

Phải nêu rõ phần đạt, phần thiếu, dependency và tác động. Không đánh dấu toàn bộ deliverable là đạt nếu tiêu chí yêu cầu đủ các phần.

### 8.4. Out-of-scope delivery

Sản phẩm thực tế không có căn cứ trong baseline:
- Dashboard mới được tạo ngoài scope.
- Custom report phát sinh không có change request.
- Thêm module hoặc interface chưa được phê duyệt.

Ghi nhận nguồn gốc, owner, chi phí và quyết định giữ lại, chuyển giao hoặc loại bỏ. Không tự động coi phần vượt scope là lỗi; cũng không tự động thanh toán hoặc nghiệm thu nếu chưa có cơ chế phê duyệt.

### 8.5. Approved change

Deliverable khác baseline ban đầu nhưng có change request được duyệt:
- Thêm pháp nhân.
- Thay đổi interface contract.
- Thay quy tắc approval.
- Điều chỉnh phạm vi migration.

Đối chiếu với baseline đã cập nhật sau change, đồng thời giữ traceability đến quyết định gốc. Không tiếp tục dùng baseline cũ để đánh giá phần đã thay đổi hợp lệ.

### 8.6. Dependency/external constraint

Một deliverable bị chậm do phụ thuộc khách hàng, bên thứ ba hoặc môi trường:
- Chưa có certificate từ ngân hàng.
- Chưa có endpoint từ đối tác.
- Chưa có dữ liệu nguồn được xác nhận.
- Chưa có quyết định policy từ Process Owner.

Ghi rõ dependency, bên chịu trách nhiệm, ngày yêu cầu, ảnh hưởng và phương án. Dependency không tự động miễn trừ nghĩa vụ; cần đối chiếu hợp đồng và governance.

## 9. Kiểm tra deliverable theo từng nhóm ERP

### 9.1. Quản trị và thiết kế

- Project charter, governance và RACI.
- Scope statement, WBS và schedule baseline.
- Requirement register và fit-gap.
- Solution blueprint và architecture.
- Decision log, risk/issue log và change register.
- Thiết kế process, role, integration và data.

Kiểm tra phiên bản được duyệt, chữ ký, traceability và tính nhất quán giữa tài liệu với cấu hình thực tế.

### 9.2. Cấu hình và phát triển

- Configuration workbook/export.
- Custom code, extension và transport/package.
- Form, report, workflow và approval.
- Role catalog và authorization matrix.
- Technical specification và deployment record.
- Unit test và code review evidence.

Kiểm tra đúng môi trường, version, release và quyền sở hữu; xác nhận cấu hình production khớp bản đã kiểm thử.

### 9.3. Tích hợp

- Interface inventory.
- API/EDI specification.
- Mapping và transformation rules.
- Authentication/certificate setup.
- Retry, idempotency, error handling.
- Monitoring, queue và dead-letter.
- Source-target reconciliation.
- Integration runbook và support contact.

Không nghiệm thu chỉ dựa trên một message thành công. Phải kiểm tra success, reject, timeout, duplicate, replay và unknown outcome theo scope.

### 9.4. Di chuyển dữ liệu

- Data inventory và profiling.
- Source-to-target mapping.
- Cleansing rules và exception register.
- Mock migration report.
- Final migration run log.
- Opening balance/open item reconciliation.
- Control totals và sign-off theo domain.
- Data lineage và ownership.

Đối chiếu theo source key, target key, partner, chứng từ, quantity, amount và status; tổng cân không đủ chứng minh mapping đúng.

### 9.5. Kiểm thử và nghiệm thu người dùng

- Test strategy và test plan.
- SIT/UAT scripts.
- Test execution result và defect log.
- Regression evidence.
- Performance/security test report.
- UAT sign-off và residual risk acceptance.

Kiểm tra test scope so với requirement, test data, expected result, defect disposition và thẩm quyền ký.

### 9.6. Đào tạo và quản lý thay đổi

- Training strategy và role-based curriculum.
- Training material và SOP.
- Attendance và competency assessment.
- Key user/backup roster.
- Communication và adoption plan.
- FAQ và knowledge base.

Attendance chứng minh người dùng có mặt, không chứng minh đã đạt năng lực. Với tác vụ trọng yếu, cần thực hành hoặc đánh giá theo tiêu chí đã duyệt.

### 9.7. Cutover, vận hành và hỗ trợ

- Cutover plan/runbook.
- Go/No-go decision record.
- Backup/restore và rollback evidence.
- Hypercare roster và support model.
- Monitoring/alert dashboard.
- Batch/job schedule.
- Operations runbook và recovery.
- BAU handover và open issue ownership.

Kiểm tra đội vận hành có thể thực hiện tác vụ, truy cập tài liệu, nhận alert và xử lý incident; không chỉ xác nhận đã nhận file.

## 10. Phương pháp xác minh thực tế

Chọn phương pháp phù hợp với loại deliverable:

| Phương pháp | Dùng khi | Ví dụ |
|---|---|---|
| Document review | Deliverable là tài liệu/quy trình | Blueprint, runbook, training material |
| Demonstration | Cần xem hệ thống thực hiện | Approval workflow, report drill-down |
| Test execution | Cần xác minh hành vi | UAT, interface, regression |
| Inspection | Cần kiểm tra cấu hình/sản phẩm | Role, mapping, transport, parameter |
| Reconciliation | Cần so sánh dữ liệu | Opening balance, subledger/GL |
| Operational rehearsal | Cần chứng minh vận hành | Restore, batch restart, incident handling |
| Interview/observation | Cần xác minh năng lực người nhận | Key user thực hành tác vụ |
| Audit/log review | Cần chứng minh kiểm soát | Access log, approval history, change trail |

Bằng chứng nên độc lập với lời khẳng định của người bàn giao khi mức rủi ro yêu cầu. Ví dụ, vendor nói migration thành công cần được kiểm tra bằng report và đối soát do Data/Finance Owner xác nhận.

## 11. Đánh giá chất lượng và mức độ sẵn sàng của deliverable

Một deliverable cần được xem xét theo các chiều:
- **Đầy đủ:** có đủ thành phần theo scope.
- **Đúng:** nội dung phù hợp yêu cầu và thiết kế.
- **Có thể sử dụng:** người nhận có thể vận hành hoặc áp dụng.
- **Có thể bảo trì:** có owner, version, hướng dẫn và dependency.
- **Có thể kiểm toán:** có evidence, log và approval.
- **An toàn:** quyền truy cập, dữ liệu và kiểm soát phù hợp.
- **Đã kiểm thử:** có test evidence tương ứng.
- **Đã chuyển giao:** đội nhận biết cách sử dụng và hỗ trợ.

Không dùng một điểm chất lượng tổng hợp để bù trừ cho tiêu chí bắt buộc bị fail. Ví dụ tài liệu đẹp và đầy đủ không bù được một role có quyền duyệt trái SoD.

## 12. Quyết định nghiệm thu theo deliverable

### 12.1. Các trạng thái đề xuất

| Trạng thái | Ý nghĩa | Điều kiện |
|---|---|---|
| Not submitted | Chưa bàn giao | Chưa có artifact/evidence |
| Submitted | Đã gửi để xem xét | Có version và ngày bàn giao |
| Under review | Đang kiểm tra | Reviewer đã nhận |
| Accepted | Đạt đầy đủ tiêu chí | Có evidence và sign-off |
| Accepted with conditions | Được chấp nhận có điều kiện | Policy/hợp đồng cho phép, điều kiện và hạn rõ |
| Rejected | Không đạt | Có lý do và action để sửa |
| Deferred | Hoãn nghiệm thu | Có quyết định và ngày xem xét lại |
| Not applicable | Không áp dụng | Có căn cứ scope và approval |

“Submitted” không đồng nghĩa “Accepted”. “Accepted with conditions” không nên được dùng để né một lỗi critical hoặc nghĩa vụ bắt buộc.

### 12.2. Điều kiện chấp nhận có điều kiện

Chỉ xem xét khi:
- Sai lệch không vi phạm pháp luật, bảo mật hoặc kiểm soát bắt buộc.
- Ảnh hưởng được giới hạn và hiểu rõ.
- Workaround đã được kiểm chứng.
- Có owner, due date, expiry và trigger.
- Có kế hoạch sửa và retest.
- Người có thẩm quyền chấp nhận.
- Điều khoản hợp đồng/governance cho phép.

Nếu một deliverable critical chưa đạt hoặc có thể gây sai dữ liệu/tài chính trọng yếu, phải reject/defer hoặc No-go theo governance.

### 12.3. Sign-off phải theo phạm vi

Một biên bản có thể nghiệm thu một nhóm deliverable hoặc một phase, nhưng phải ghi rõ:
- Deliverable ID và version.
- Pháp nhân/site/module.
- Tiêu chí đã kiểm tra.
- Ngoại lệ và điều kiện.
- Evidence reference.
- Người ký và vai trò.
- Ngày hiệu lực.
- Các hạng mục chưa nghiệm thu.

Không ký chung chung “dự án đã hoàn thành” nếu các deliverable hoặc điều kiện còn mở chưa được liệt kê.

## 13. Quản lý open items, defect và ngoại lệ

### 13.1. Phân biệt các loại tồn đọng

- **Defect:** kết quả sai so với baseline.
- **Open item:** công việc còn phải hoàn thành hoặc quyết định.
- **Residual risk:** rủi ro còn lại sau kiểm soát.
- **Waiver/deviation:** ngoại lệ được cấp có thẩm quyền chấp nhận theo quy trình.
- **Change request:** thay đổi phạm vi/yêu cầu.
- **Dependency:** việc cần bên khác hoàn thành.

Không chuyển một defect thành risk chỉ bằng cách đổi trạng thái. Phải có phân tích tác động, biện pháp kiểm soát và chấp nhận đúng thẩm quyền.

### 13.2. Open item register

| Trường | Nội dung |
|---|---|
| Item ID | Mã duy nhất |
| Deliverable/Scope ID | Hạng mục liên quan |
| Description | Việc còn mở |
| Classification | Defect, risk, waiver, change, dependency |
| Impact/severity | Ảnh hưởng và mức độ |
| Owner | Người xử lý |
| Due date | Hạn hoàn thành |
| Interim control | Kiểm soát tạm |
| Acceptance authority | Người quyết định |
| Closure evidence | Bằng chứng đóng |

### 13.3. Chuyển việc còn mở sang BAU

Chỉ chuyển sang BAU khi:
- Có owner vận hành cụ thể.
- Có ticket/problem/change record.
- Có SLA và priority.
- Có workaround và expiry nếu đang áp dụng.
- Có runbook, tài liệu và quyền xử lý.
- Có kế hoạch sửa, kiểm thử và triển khai.
- BAU chấp nhận trách nhiệm bằng văn bản.

Việc chuyển sang BAU không đồng nghĩa deliverable đã được nghiệm thu đầy đủ; phải ghi rõ trạng thái và tác động đến đóng dự án/hợp đồng.

## 14. Vai trò và trách nhiệm trong nghiệm thu

| Vai trò | Trách nhiệm |
|---|---|
| Project Manager | Quản lý baseline, lịch nghiệm thu và tổng hợp trạng thái |
| Scope/Change Manager | Xác nhận scope, version và change đã duyệt |
| Deliverable Owner | Chuẩn bị và bàn giao sản phẩm |
| Workstream Lead | Xác nhận phạm vi kỹ thuật/nghiệp vụ của workstream |
| Process Owner | Nghiệm thu quy trình và kết quả nghiệp vụ |
| Data Owner/Finance Controller | Xác nhận dữ liệu và số liệu |
| Technical/Application Owner | Xác nhận cấu hình, tích hợp và kỹ thuật |
| Security Owner | Xác nhận quyền, SoD và kiểm soát |
| Operations/BAU Owner | Xác nhận khả năng vận hành và tiếp nhận |
| Quality/PMO | Kiểm tra evidence, traceability và governance |
| Contract/Commercial Owner | Đối chiếu nghĩa vụ và điều kiện thương mại |
| Sponsor/Steering | Quyết định nghiệm thu cấp dự án theo thẩm quyền |

Người tạo deliverable không nên tự xác nhận độc lập chất lượng của chính sản phẩm nếu governance yêu cầu tách vai trò. Process Owner chịu trách nhiệm nghiệp vụ; Technical Owner chịu trách nhiệm kỹ thuật; Sponsor không thay thế xác nhận chuyên môn.

## 15. Quy trình nghiệm thu theo giai đoạn

Có thể tổ chức các cổng nghiệm thu:
1. **Design acceptance:** blueprint, fit-gap, architecture, process design.
2. **Build/configuration acceptance:** cấu hình, code, role và tài liệu kỹ thuật.
3. **Integration/data acceptance:** interface, mapping, migration và reconciliation.
4. **Test acceptance:** SIT, UAT, performance, security và defect disposition.
5. **Cutover/go-live acceptance:** readiness, runbook, rollback và decision.
6. **Operational handover acceptance:** support model, runbook, monitoring, training và BAU.
7. **Final project acceptance:** toàn bộ deliverable, open item, thương mại và hồ sơ đóng.

Nghiệm thu theo giai đoạn giúp phát hiện thiếu hụt sớm. Tuy nhiên, sign-off từng giai đoạn không tự động thay thế nghiệm thu cuối nếu hợp đồng yêu cầu tổng thể hoặc còn điều kiện chưa hoàn tất.

## 16. Hồ sơ nghiệm thu và đóng dự án

### 16.1. Acceptance package

Gói hồ sơ có thể gồm:
- Approved scope baseline và change register.
- Deliverable register và traceability matrix.
- Từng artifact cuối cùng với version.
- Acceptance criteria và test evidence.
- Reconciliation reports.
- Defect, risk, waiver và open item register.
- UAT, security và performance sign-off.
- Cutover/Go-live decision.
- Training và handover evidence.
- BAU acceptance.
- Commercial/contract closure record nếu thuộc phạm vi.
- Final acceptance certificate hoặc biên bản tương ứng.

### 16.2. Project closure package

Hồ sơ đóng dự án có thể gồm:
- Final deliverable status.
- Scope and schedule performance.
- Budget/actual và forecast cuối.
- Change/claim/contract status.
- Open issue/risk ownership.
- Resource release.
- Vendor and license handover.
- Asset/document repository.
- Lessons learned.
- Benefits owner và post-project review date.
- Formal closure approval.

Lưu theo cấu trúc và retention policy được duyệt. Bản ký chính thức và bằng chứng kỹ thuật phải có liên kết và quyền truy cập phù hợp.

## 17. Đối chiếu thương mại và nghĩa vụ hợp đồng

Khi dự án có nhà cung cấp hoặc hợp đồng triển khai, cần đối chiếu:
- Phạm vi và deliverable theo hợp đồng/phụ lục.
- Milestone và điều kiện thanh toán.
- Change order và phê duyệt chi phí.
- Deliverable đã bàn giao và được chấp nhận.
- Defect/warranty obligation.
- License, subscription và quyền sử dụng.
- Tài liệu, source/configuration và quyền sở hữu theo thỏa thuận.
- Chi phí phát sinh, invoice và khoản giữ lại nếu có.
- Claim, dispute hoặc nghĩa vụ còn mở.

Không mặc định thanh toán chỉ dựa vào email “hoàn thành”. Cũng không tự giữ hoặc từ chối thanh toán ngoài cơ chế hợp đồng. Contract/Commercial Owner và Finance cần đối chiếu điều khoản, biên bản và chứng từ trước khi xác nhận.

## 18. Bàn giao vận hành và chuyển trách nhiệm

Đối chiếu deliverable phải kiểm tra cả việc đội BAU đã thực sự nhận và có thể sử dụng:
- Service catalog và support model.
- Contact tree, escalation và vendor support.
- Operations runbook, backup/restore và recovery.
- Batch/job schedule và dependency.
- Interface inventory, mapping owner và certificate renewal.
- Monitoring, alert, dashboard và log access.
- Role catalog, access request và privileged access process.
- Reconciliation procedure và data ownership.
- Known errors, workarounds, defect và risk register.
- Training material, SOP và knowledge base.
- License, environment, repository và quyền quản trị.

Nên có walkthrough và thực hành. Ví dụ, đội BAU phải thử tra một message pending, xác định business key, kiểm tra target document, tránh retry trùng và ghi nhận kết quả. Chỉ gửi tài liệu mà không xác nhận khả năng thực hiện chưa đủ bằng chứng chuyển giao.

## 19. Đóng dự án và giải phóng nguồn lực

Các bước đóng dự án:
1. Xác nhận deliverable register đã có kết luận.
2. Xác nhận acceptance package và chữ ký cần thiết.
3. Chuyển open item/risk sang owner có thẩm quyền.
4. Hoàn tất nghĩa vụ thương mại theo hợp đồng.
5. Bàn giao tài sản, tài liệu, repository và quyền.
6. Thu hồi quyền dự án và tài khoản tạm.
7. Giải phóng hoặc chuyển nguồn lực.
8. Lưu hồ sơ, log và quyết định.
9. Tổ chức lessons learned.
10. Chỉ định benefits owner và mốc đánh giá sau dự án.
11. Xin phê duyệt đóng chính thức.

Không đóng dự án chỉ vì đã hết ngân sách hoặc nhóm triển khai chuẩn bị giải tán. Các nghĩa vụ chưa hoàn tất phải có disposition, owner và quyết định rõ.

## 20. Lessons learned và đo lường chất lượng bàn giao

Các câu hỏi nên xem xét:
- Scope item nào thường xuyên bị hiểu khác nhau?
- Deliverable nào thiếu acceptance criteria?
- Có hạng mục nào bàn giao nhưng không dùng được?
- Mapping hoặc dữ liệu nào gây lỗi sau go-live?
- Test coverage có bỏ sót quy trình liên phòng ban?
- Đội BAU thiếu tài liệu, quyền hay kỹ năng nào?
- Có thay đổi nào được thực hiện ngoài change control?
- Có evidence nào không truy xuất được?
- Quyết định nghiệm thu có bị trì hoãn vì thiếu owner?
- Hợp đồng hoặc governance cần cải thiện gì?

KPI tham khảo:
- Deliverable acceptance rate.
- Critical deliverable pass rate.
- Scope traceability coverage.
- Evidence completeness.
- Open item aging.
- Defect leakage sau nghiệm thu.
- Handover acceptance rate.
- BAU readiness coverage.
- Change request cycle time.
- Rework do thiếu/không rõ tiêu chí.

KPI phải có công thức, mẫu số, nguồn và owner. Không tối ưu tỷ lệ accepted bằng cách loại các deliverable khó khỏi mẫu mà không có quyết định scope hợp lệ.

## 21. Bộ test case cho đối chiếu deliverable và đóng dự án

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| PAC-01 | Deliverable có trong scope và đủ evidence | Được review theo acceptance criteria |
| PAC-02 | Scope item không có deliverable liên kết | Gap được ghi nhận |
| PAC-03 | Deliverable đã gửi nhưng chưa có reviewer | Trạng thái Submitted/Under review, chưa Accepted |
| PAC-04 | Tài liệu có nhưng sai version | Reject hoặc yêu cầu thay đúng version |
| PAC-05 | Cấu hình đã làm nhưng UAT fail | Không nghiệm thu functionality |
| PAC-06 | Interface chỉ hỗ trợ create, thiếu update/cancel trong scope | Partial delivery, ghi rõ gap |
| PAC-07 | Migration job thành công nhưng AR sai partner | Data deliverable không đạt |
| PAC-08 | Trial Balance cân nhưng key-level reconciliation fail | Không ký data acceptance |
| PAC-09 | Role tồn tại nhưng SoD conflict chưa xử lý | Security deliverable không đạt |
| PAC-10 | Training attendance đủ nhưng competency chưa đánh giá | Chưa đủ evidence đào tạo |
| PAC-11 | Runbook được bàn giao nhưng BAU không thực hiện được recovery | Handover chưa đạt |
| PAC-12 | Hạng mục ngoài scope không có change approval | Ghi nhận out-of-scope, không coi là cam kết tự động |
| PAC-13 | Change request được duyệt và baseline cập nhật | Đối chiếu theo baseline mới |
| PAC-14 | Deliverable có waiver hợp lệ và expiry | Conditional acceptance theo thẩm quyền |
| PAC-15 | Defect được đổi tên thành risk nhưng không có risk acceptance | Không chấp nhận disposition |
| PAC-16 | Open item được chuyển BAU nhưng thiếu owner/SLA | Chưa hoàn tất handover |
| PAC-17 | Commercial milestone chưa có acceptance evidence | Đối chiếu hợp đồng trước khi xác nhận |
| PAC-18 | Bản phát hành cuối khác bản đã ký | Version mismatch, chưa nghiệm thu |
| PAC-19 | Hai deliverable dùng chung evidence nhưng một phần scope chưa test | Chỉ chấp nhận phần có bằng chứng phù hợp |
| PAC-20 | Project closure đề xuất khi deliverable critical còn thiếu | Chưa phê duyệt đóng dự án |

## 22. Checklist nghiệm thu và đóng dự án

### Baseline và traceability
- [ ] Scope baseline, WBS và requirement version đã được xác định.
- [ ] Change request đã duyệt được đưa vào baseline hiện hành.
- [ ] Out-of-scope và assumption được ghi rõ.
- [ ] Mỗi scope item có deliverable hoặc disposition.
- [ ] Mỗi deliverable có ID, owner và acceptance authority.
- [ ] Có traceability hai chiều giữa scope, requirement, deliverable và evidence.

### Kiểm tra deliverable
- [ ] Artifact thực tế có đúng version và phạm vi.
- [ ] Acceptance criteria được xác định trước khi review.
- [ ] Completeness, conformance và quality được kiểm tra.
- [ ] Chức năng, tích hợp và dữ liệu có test/reconciliation evidence.
- [ ] Security, SoD, performance và operability đạt theo scope.
- [ ] Tài liệu và training được xác nhận có thể sử dụng.
- [ ] Deliverable partial/missing/nonconforming được phân loại rõ.

### Ngoại lệ và quyết định
- [ ] Defect, risk, waiver, change và dependency được tách biệt.
- [ ] Open item có owner, due date và disposition.
- [ ] Conditional acceptance có điều kiện, expiry và approver.
- [ ] Không còn blocker critical chưa xử lý hoặc chưa có quyết định hợp lệ.
- [ ] Sign-off ghi rõ deliverable, version, scope, evidence và người ký.

### Bàn giao và đóng dự án
- [ ] BAU nhận runbook, monitoring, access và support contact.
- [ ] Có walkthrough/thực hành và xác nhận năng lực tiếp nhận.
- [ ] License, repository, tài liệu và quyền được bàn giao.
- [ ] Nghĩa vụ thương mại/hợp đồng được đối chiếu theo điều khoản.
- [ ] Open defect/risk và warranty obligation có owner.
- [ ] Tài khoản/quyền dự án được thu hồi hoặc chuyển giao.
- [ ] Lessons learned và benefits owner được ghi nhận.
- [ ] Acceptance package và closure package được lưu.
- [ ] Có phê duyệt đóng dự án đúng thẩm quyền.

**Ghi nhớ:** Đối chiếu deliverable phải bắt đầu từ baseline được phê duyệt, truy đến từng kết quả thực tế và bằng chứng, rồi kết luận rõ đạt, thiếu, sai chất lượng, vượt scope hay thay đổi hợp lệ. Không nghiệm thu chỉ vì đã bàn giao file hoặc hoàn thành hoạt động; cần xác nhận tiêu chí, chất lượng, khả năng sử dụng và người ký đúng thẩm quyền. Đóng dự án chỉ khi các deliverable, open item, nghĩa vụ hợp đồng và bàn giao BAU đều có trạng thái, owner và quyết định rõ ràng.
