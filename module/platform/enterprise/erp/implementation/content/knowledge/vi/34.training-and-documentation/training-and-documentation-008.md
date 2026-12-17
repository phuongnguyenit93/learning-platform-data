# Quản lý phiên bản tài liệu sau thay đổi cấu hình

## 1. Mục tiêu và bối cảnh triển khai ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, cấu hình ERP thường thay đổi qua các vòng fit-gap, SIT, UAT, rehearsal, cutover và tối ưu sau go-live. Một thay đổi ở workflow, posting rule, organizational scope, master data hoặc interface có thể làm cho hướng dẫn thao tác, quy trình, ma trận phân quyền, test script và tài liệu hỗ trợ không còn đúng.

Nếu cấu hình đã được cập nhật nhưng tài liệu vẫn mô tả cách làm cũ, người dùng có thể thao tác sai, phê duyệt sai cấp, ghi sổ sai kỳ hoặc xử lý ngoại lệ không đúng. Ngược lại, tài liệu được sửa trước khi cấu hình được phê duyệt có thể khiến người dùng học một quy trình chưa được triển khai. Vì vậy, quản lý phiên bản tài liệu phải gắn với quản lý thay đổi cấu hình và release ERP.

Bài này hướng dẫn cách:

- Xác định tài liệu nào bị ảnh hưởng bởi một thay đổi cấu hình.
- Quản lý baseline, version, trạng thái phê duyệt và ngày hiệu lực.
- Liên kết tài liệu với change request, cấu hình, test evidence và release.
- Thu hồi bản cũ, kiểm soát bản đang sử dụng và phát hành bản mới.
- Cập nhật tài liệu đào tạo, SOP, quick reference và runbook.
- Chứng minh người dùng nhận đúng tài liệu cho đúng phiên bản hệ thống.

Mục tiêu là bảo đảm tại mỗi thời điểm vận hành, người dùng và đội hỗ trợ có thể xác định tài liệu nào đang có hiệu lực, tài liệu đó áp dụng cho cấu hình/release nào và ai đã phê duyệt.

## 2. Nguyên tắc quản lý phiên bản

### 2.1. Một nguồn chính thức cho mỗi tài liệu

Mỗi tài liệu kiểm soát cần có một bản gốc được quản lý tại kho tài liệu chính thức. Bản tải xuống, bản in hoặc bản gửi qua email chỉ là bản phân phối; chúng không trở thành nguồn chính thức độc lập.

Tài liệu phải có ID ổn định, owner, version, trạng thái và vị trí lưu. Không tạo bản sao có tên gần giống nhau để các nhóm tự chỉnh sửa song song mà không có cơ chế hợp nhất và phê duyệt.

### 2.2. Cấu hình thay đổi phải dẫn tới đánh giá tài liệu

Mỗi change request cần có bước đánh giá tác động tới tài liệu. Kết quả có thể là:

- Cần sửa tài liệu và phát hành version mới.
- Cần bổ sung ghi chú hoặc phụ lục.
- Không cần sửa tài liệu, có lý do và người xác nhận.
- Cần tạo tài liệu mới vì phạm vi/quy trình mới.

Không được mặc định rằng thay đổi cấu hình chỉ ảnh hưởng kỹ thuật.

### 2.3. Chỉ sử dụng bản đã phê duyệt và có hiệu lực

Draft, bản đang review hoặc bản đã obsolete không được dùng làm hướng dẫn vận hành. Nếu cần chuẩn bị trước ngày release, tài liệu có thể ở trạng thái Approved nhưng chưa Effective; ngày hiệu lực phải gắn với release/cutover đã được phê duyệt.

### 2.4. Lưu lịch sử, không ghi đè dấu vết

Version đã phát hành phải được bảo toàn cùng lịch sử thay đổi, người phê duyệt và ngày hiệu lực. Khi có lỗi, phát hành version sửa đổi hoặc rollback theo quy trình; không sửa lặng lẽ nội dung của bản đang có hiệu lực mà không tạo audit trail.

## 3. Phân loại tài liệu trong triển khai và vận hành ERP

### 3.1. Tài liệu thiết kế và cấu hình

- Business process design và fit-gap decision.
- Functional/solution design.
- Configuration workbook và configuration decision log.
- Organizational structure, master data rule và mapping.
- Role matrix, authorization design và SoD matrix.
- Integration/interface specification và API contract.
- Reporting, form và output specification.

### 3.2. Tài liệu kiểm thử và chuyển đổi

- Test strategy, test plan, test case và regression pack.
- SIT/UAT evidence và defect resolution.
- Data migration mapping, reconciliation rule và sign-off.
- Cutover plan, runbook, rollback plan và rehearsal report.
- Release note và known issue.

### 3.3. Tài liệu người dùng và vận hành

- SOP/work instruction.
- Role-based user guide.
- Quick reference card.
- Video/demo và tài liệu đào tạo.
- FAQ và troubleshooting guide.
- Support runbook, monitoring guide và escalation matrix.
- Chính sách kiểm soát, quy trình phê duyệt và biểu mẫu.

Mỗi loại tài liệu có mức độ kiểm soát khác nhau. Tài liệu ảnh hưởng tới tài chính, phân quyền, dữ liệu nhạy cảm, an toàn vận hành hoặc tuân thủ cần review và approval chặt hơn tài liệu tham khảo ít rủi ro.

## 4. Hồ sơ định danh và metadata tài liệu

Mỗi tài liệu kiểm soát nên có metadata tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| Document ID | Mã ổn định, không đổi khi phát hành version mới. |
| Title | Tên tài liệu dễ nhận biết. |
| Document type | SOP, configuration design, user guide, runbook, test script... |
| Process/module | Quy trình và module ERP liên quan. |
| Owner | Người chịu trách nhiệm nội dung và tính đúng đắn. |
| Author/editor | Người soạn và cập nhật. |
| Reviewer | Người kiểm tra nội dung/chuyên môn. |
| Approver | Người có thẩm quyền phê duyệt. |
| Version | Phiên bản tài liệu. |
| Status | Draft, In Review, Approved, Effective, Obsolete... |
| Effective date | Ngày/giờ tài liệu bắt đầu áp dụng. |
| Supersedes | Version hoặc tài liệu được thay thế. |
| Change ID | Change request làm phát sinh thay đổi. |
| ERP release/config baseline | Phiên bản hệ thống hoặc baseline cấu hình tương ứng. |
| Audience/access class | Đối tượng sử dụng và mức độ truy cập. |
| Review date | Ngày rà soát tiếp theo. |
| Repository/location | Vị trí bản gốc chính thức. |

Metadata cần đủ để tìm, lọc, truy vết và kiểm tra hiệu lực. Không nhúng thông tin thay đổi liên tục như tên người phụ trách vào Document ID.

## 5. Liên kết tài liệu với cấu hình và change request

### 5.1. Change request là điểm khởi đầu

Khi có thay đổi cấu hình, change record cần mô tả:

- Change ID và lý do nghiệp vụ.
- Module, process, organizational scope và môi trường bị ảnh hưởng.
- Cấu hình trước/sau.
- Rủi ro, dependency và kiểm soát liên quan.
- Ngày dự kiến áp dụng và release đích.
- Người yêu cầu, functional owner, technical owner và approver.
- Test cần chạy và kết quả.
- Tài liệu cần sửa, người phụ trách và ngày phát hành.

### 5.2. Impact assessment tài liệu

Đánh giá ảnh hưởng theo các câu hỏi:

1. Quy trình hoặc bước thao tác có đổi không?
2. Vai trò, quyền, hạn mức hoặc người phê duyệt có đổi không?
3. Dữ liệu, trường, mã, mapping hoặc chứng từ có đổi không?
4. Interface, endpoint, message, file hoặc lịch batch có đổi không?
5. Báo cáo, biểu mẫu, output hoặc KPI có đổi không?
6. Kiểm soát, SoD, audit hoặc yêu cầu tuân thủ có đổi không?
7. Nội dung đào tạo, bài thực hành, FAQ hoặc runbook có cần cập nhật không?
8. Có bản dịch hoặc bản phân phối nào cần phát hành lại không?

### 5.3. Ma trận truy vết

| Change ID | Đối tượng cấu hình | Tài liệu bị ảnh hưởng | Test/evidence | Release |
|---|---|---|---|---|
| CHG-P2P-021 | Ngưỡng duyệt PO theo purchasing org | CFG-P2P-001, SOP-P2P-004, RACI-P2P-002, QRG-BUY-003, TRN-P2P-006 | CFG-07, SIT/UAT PO approval | ERP-R1.8 |
| CHG-INT-014 | Endpoint WMS và callback | INT-WMS-003, SOP-WH-009, OPS-INT-002, QRG-WH-004 | CFT-01..CFT-12, smoke/E2E | ERP-R1.9 |
| CHG-SEC-008 | Scope role theo company code | SEC-ROLE-005, SOP-AP-007, TRN-AP-004 | AUTH-01..AUTH-14 | ERP-R2.0 |

Các mã trên là ví dụ minh họa. Ma trận phải dùng ID thật từ hệ thống quản lý thay đổi và kho tài liệu của dự án.

### 5.4. Thay đổi không ảnh hưởng tài liệu

Nếu đánh giá kết luận không cần sửa tài liệu, phải ghi:

- Tài liệu đã được xem xét.
- Lý do nội dung hiện tại vẫn đúng.
- Người review xác nhận.
- Change ID và ngày đánh giá.

Điều này tránh việc một thay đổi bị bỏ qua chỉ vì không ai được giao nhiệm vụ kiểm tra tài liệu.

## 6. Quy ước version và loại thay đổi

### 6.1. Quy tắc version

Doanh nghiệp có thể dùng major/minor/patch hoặc quy tắc số khác. Ví dụ:

**vMAJOR.MINOR.PATCH**

- **Major:** thay đổi đáng kể quy trình, vai trò, kiểm soát, dữ liệu hoặc cách thực hiện; có thể cần đào tạo lại.
- **Minor:** bổ sung bước, tình huống hoặc hướng dẫn có ý nghĩa nhưng không làm thay đổi nền tảng quy trình.
- **Patch:** sửa lỗi chính tả, liên kết, ảnh chụp hoặc diễn đạt mà không đổi ý nghĩa nghiệp vụ.

Quy tắc phải được định nghĩa trong document control procedure. Không tự tăng version tùy ý theo người sửa.

### 6.2. Ví dụ quyết định version

| Thay đổi | Mức version tham khảo | Lý do |
|---|---|---|
| Sửa lỗi chính tả và link | Patch | Không đổi cách làm. |
| Thêm ảnh màn hình mới sau đổi giao diện | Minor hoặc patch theo policy | Cần giữ hướng dẫn khớp giao diện. |
| Thay thứ tự thao tác nhưng không đổi kiểm soát | Minor | Người dùng cần cập nhật hướng dẫn. |
| Đổi hạn mức/phê duyệt hoặc SoD | Major | Thay đổi quyền và trách nhiệm. |
| Thêm pháp nhân hoặc quy trình mới | Major hoặc tài liệu mới | Phạm vi áp dụng thay đổi đáng kể. |

Đây là ví dụ; policy chính thức của dự án quyết định cách đánh version.

### 6.3. Phân biệt version tài liệu và version hệ thống

Version tài liệu và version ERP là hai chuỗi độc lập. Một tài liệu có thể được cập nhật nhiều lần trong cùng release; một release có thể bao gồm nhiều tài liệu. Cần lưu quan hệ tương thích:

- Tài liệu áp dụng từ ERP release/config baseline nào.
- Tài liệu thay thế version nào.
- Có cần đồng bộ với transport, package hoặc deployment nào không.
- Nếu cấu hình được rollback, tài liệu nào trở lại hiệu lực.

Không giả định Document v2.0 đồng nghĩa ERP v2.0.

## 7. Trạng thái tài liệu và vòng đời phát hành

### 7.1. Các trạng thái tham khảo

| Trạng thái | Ý nghĩa | Có được dùng làm hướng dẫn vận hành? |
|---|---|---|
| Draft | Đang soạn. | Không. |
| In Review | Đang review. | Không. |
| Rework | Cần sửa theo nhận xét. | Không. |
| Approved | Đã phê duyệt nhưng có thể chưa đến ngày hiệu lực. | Chỉ khi được cho phép trong phạm vi chuẩn bị. |
| Scheduled | Đã phê duyệt, chờ release/ngày hiệu lực. | Không dùng trước thời điểm hiệu lực. |
| Effective/Published | Đã phát hành và đang có hiệu lực. | Có. |
| Superseded | Đã bị version mới thay thế. | Không; chỉ tra cứu lịch sử. |
| Obsolete/Withdrawn | Không còn được sử dụng. | Không. |

Tên trạng thái có thể khác theo DMS. Điều quan trọng là mọi người hiểu được trạng thái nào cho phép sử dụng và ai có quyền chuyển trạng thái.

### 7.2. Workflow phát hành

1. Change owner tạo yêu cầu và đánh giá tác động.
2. Document owner xác định tài liệu bị ảnh hưởng.
3. Author cập nhật bản Draft từ version hiện hành.
4. Reviewer kiểm tra nội dung, tính đúng, phạm vi và liên kết.
5. Process/security/data owner review phần chuyên môn tương ứng.
6. Approver phê duyệt version và ngày hiệu lực.
7. Release manager xác nhận cấu hình đã triển khai hoặc có lịch triển khai tương ứng.
8. Document controller phát hành bản chính thức.
9. Hệ thống đánh dấu version cũ Superseded/Obsolete và lưu archive.
10. Training/change team truyền thông và cập nhật nội dung đào tạo.
11. Owner xác minh người dùng tiếp cận đúng version.

### 7.3. Tách phê duyệt nội dung và triển khai cấu hình

Tài liệu có thể được chuẩn bị và phê duyệt trước ngày release. Tuy nhiên, ngày hiệu lực phải khớp quyết định triển khai. Nếu release bị hoãn, tài liệu Scheduled phải được hoãn hiệu lực theo; không tự chuyển Effective chỉ vì đã phê duyệt.

## 8. Review, approval và trách nhiệm

### 8.1. Các vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Document Owner | Chịu trách nhiệm nội dung, phạm vi và chu kỳ review. |
| Author | Soạn/sửa và cập nhật change history. |
| Functional Reviewer | Xác minh cấu hình, quy trình và nghiệp vụ ERP. |
| Process Owner | Xác nhận quy trình và kiểm soát nghiệp vụ. |
| Security/Data Owner | Xác nhận nội dung quyền, dữ liệu và phân loại truy cập. |
| Technical/Integration Owner | Xác nhận interface, endpoint và hướng dẫn kỹ thuật. |
| Approver | Phê duyệt theo thẩm quyền. |
| Document Controller | Quản lý version, metadata, phân phối và archive. |
| Training/Change Lead | Cập nhật khóa học, quick guide, truyền thông và xác nhận tiếp nhận. |
| Release Manager | Đồng bộ ngày hiệu lực với deployment/cutover. |

### 8.2. Nguyên tắc phân tách

Người soạn không nên tự phê duyệt tài liệu trọng yếu của chính mình nếu quy trình yêu cầu review độc lập. Người có quyền sửa kho tài liệu không mặc nhiên có quyền phê duyệt nội dung nghiệp vụ. Người phê duyệt cần có đúng thẩm quyền và phạm vi.

### 8.3. Ma trận phê duyệt theo loại tài liệu

| Loại tài liệu | Review chính | Phê duyệt chính |
|---|---|---|
| Configuration workbook | Functional lead/solution architect | Process/configuration owner |
| SOP/work instruction | Functional consultant và Unit Manager | Process Owner |
| Role/SoD matrix | Security/IAM và process owner | Security owner/authorized business owner |
| Interface specification | Integration/technical lead | Integration owner và system owner |
| Test script/evidence | QA/Test Lead | Test Manager hoặc process owner theo loại test |
| Cutover/runbook | Operations, functional, integration | Cutover/Release Manager |
| User guide/training | Key user, Training Lead | Process Owner/Training Owner |

Quyền phê duyệt cuối cùng phải theo governance thực tế của doanh nghiệp.

## 9. Nội dung bắt buộc trong lịch sử thay đổi

Mỗi version mới nên có change history:

| Trường | Nội dung |
|---|---|
| Version | Phiên bản mới. |
| Date | Ngày sửa và ngày hiệu lực nếu khác nhau. |
| Change ID | Mã yêu cầu thay đổi. |
| Change summary | Nội dung thay đổi ngắn gọn. |
| Affected sections | Mục, hình, bảng hoặc bước quy trình được sửa. |
| Reason/impact | Lý do và tác động tới người dùng/quy trình. |
| Author | Người cập nhật. |
| Reviewer/approver | Người review và phê duyệt. |
| ERP baseline/release | Cấu hình hoặc release liên quan. |
| Supersedes | Version bị thay thế. |

Không ghi thông tin nhạy cảm hoặc bí mật kỹ thuật vào change history công khai. Thông tin chi tiết cần được lưu trong change record có quyền truy cập phù hợp.

## 10. Phát hành, phân phối và kiểm soát bản sao

### 10.1. Phát hành có kiểm soát

Khi tài liệu chuyển sang Effective:

- Xuất bản tại kho chính thức.
- Gắn version, ngày hiệu lực và release liên quan.
- Cập nhật danh mục tài liệu và liên kết trong cổng người dùng.
- Thông báo đúng nhóm người dùng bị ảnh hưởng.
- Thu hồi hoặc gắn cảnh báo bản in/bản tải cũ.
- Cập nhật liên kết trong LMS, SOP portal, knowledge base và support portal.

### 10.2. Kiểm soát bản in và bản tải xuống

Nếu người dùng cần in hoặc tải file:

- Hiển thị Document ID, version, ngày hiệu lực và trạng thái.
- Có cảnh báo “bản in/bản tải xuống có thể không phải bản hiện hành” nếu hệ thống không kiểm soát bản sao.
- Quy định cách thay thế bản in tại vị trí làm việc.
- Không gửi file sửa đổi qua email rồi coi đó là bản chính thức.

### 10.3. Thu hồi bản cũ

Document Controller cần:

1. Đánh dấu version cũ Superseded/Obsolete.
2. Gỡ khỏi vị trí truy cập thường dùng.
3. Giữ trong archive theo retention policy.
4. Thay liên kết ở LMS/portal và tài liệu liên quan.
5. Thu hồi bản in có kiểm soát nếu cần.
6. Ghi nhận đơn vị/người đã được thông báo.

Không xóa lịch sử version đã phát hành nếu cần phục vụ audit, điều tra hoặc chứng minh cách vận hành tại thời điểm trước.

## 11. Đồng bộ tài liệu với đào tạo và năng lực người dùng

### 11.1. Phân tích tác động đào tạo

Không phải mọi thay đổi tài liệu đều cần đào tạo lại toàn bộ người dùng. Phân loại:

- **No training impact:** sửa lỗi chính tả hoặc liên kết, không đổi thao tác.
- **Awareness update:** người dùng cần biết có thay đổi nhưng không cần thực hành lại.
- **Targeted refresher:** một nhóm vai trò cần học lại bước hoặc ngoại lệ cụ thể.
- **Formal retraining/recertification:** thay đổi quyền, kiểm soát, phê duyệt hoặc thao tác có rủi ro cao.

Quyết định phải dựa trên mức thay đổi và rủi ro, có Training Lead/Process Owner xác nhận.

### 11.2. Ma trận người dùng nhận tài liệu

| Nhóm người dùng | Nội dung cần nhận | Cách xác nhận |
|---|---|---|
| Requester/Buyer | SOP và quick reference tạo/điều chỉnh yêu cầu, PO. | Thông báo và bài thực hành nếu thay đổi thao tác. |
| Approver | Hạn mức, workflow, ngoại lệ và trách nhiệm. | Xác nhận đọc và tình huống duyệt. |
| Warehouse | Hướng dẫn nhận/xuất, thiết bị và xử lý lỗi. | Thực hành theo ca. |
| Accountant/AP | Quy tắc ghi sổ, đối chiếu và kỳ kế toán. | Bài tập nghiệp vụ và sign-off. |
| Super User/Help Desk | FAQ, troubleshooting, runbook và escalation. | Drill xử lý ticket. |
| Administrator | Configuration/security procedure và release note. | Review kỹ thuật, phân quyền truy cập. |

### 11.3. Xác nhận tiếp nhận

Có thể dùng LMS completion, acknowledgment hoặc bài kiểm tra. Với thay đổi có rủi ro, cần chứng minh người dùng thực hiện được task theo version mới; việc mở email hoặc bấm “đã đọc” chưa chứng minh năng lực.

## 12. Tài liệu nhiều ngôn ngữ và bản địa hóa

Nếu ERP triển khai ở nhiều quốc gia/đơn vị, tài liệu dịch phải gắn với version nguồn:

- Ghi language, locale và source document/version.
- Xác định thuật ngữ ERP được giữ nguyên hoặc dịch theo glossary.
- Review bởi người hiểu nghiệp vụ và ngôn ngữ địa phương.
- Đồng bộ ngày hiệu lực với bản nguồn và release địa phương.
- Khi bản nguồn thay đổi, đánh giá các bản dịch bị ảnh hưởng.
- Không phát hành bản dịch cũ như thể tương đương bản nguồn mới.

Nếu có khác biệt do quy định địa phương, ghi rõ phạm vi áp dụng và owner phê duyệt; không âm thầm thay đổi bản dịch.

## 13. Tài liệu khẩn cấp và thay đổi ngoài kế hoạch

Một số sự cố yêu cầu thay đổi nhanh cấu hình hoặc hướng dẫn tạm thời. Vẫn cần kiểm soát tối thiểu:

1. Incident/change ID và lý do khẩn cấp.
2. Phạm vi, người dùng và rủi ro bị ảnh hưởng.
3. Người có thẩm quyền phê duyệt tạm thời.
4. Nội dung hướng dẫn tạm, version hoặc trạng thái rõ ràng.
5. Thời hạn hết hiệu lực và phương án thay thế.
6. Thông báo tới đúng nhóm người dùng.
7. Review hậu kiểm và cập nhật tài liệu chính thức.

Tài liệu tạm phải có nhãn rõ “Temporary/Emergency”, owner và ngày hết hạn. Không để hướng dẫn tạm tồn tại vô thời hạn hoặc bị hiểu là SOP chính thức.

## 14. Ví dụ thực hành: thay đổi ngưỡng phê duyệt PO

**Tình huống minh họa:** Doanh nghiệp thay đổi ngưỡng phê duyệt PO tại purchasing organization VN01 từ 100 triệu VND lên 150 triệu VND, có hiệu lực từ 01/08/2026. Các ngưỡng là dữ liệu ví dụ; dự án thực tế phải dùng quyết định được phê duyệt.

### 14.1. Đánh giá tác động

Thay đổi làm một số PO trước đây cần cấp quản lý cao hơn có thể được duyệt ở cấp mới. Cần kiểm tra:

- Cấu hình workflow và approval matrix.
- RACI và quyền của Buyer/Approver.
- SOP tạo và duyệt PO.
- Quick reference cho Buyer và Approver.
- Tài liệu đào tạo và bài thực hành theo hạn mức.
- Test case cho dưới, bằng và trên ngưỡng.
- Runbook hỗ trợ khi workflow định tuyến sai.
- Release note và change log.

### 14.2. Danh mục version minh họa

| Document ID | Version cũ | Version mới | Thay đổi |
|---|---|---|---|
| CFG-P2P-001 | 1.3 | 1.4 | Cập nhật tham số ngưỡng VN01. |
| RACI-P2P-002 | 1.0 | 2.0 | Cập nhật trách nhiệm/phê duyệt. |
| SOP-P2P-004 | 1.2 | 2.0 | Thay đổi bước và cấp duyệt. |
| QRG-BUY-003 | 1.1 | 1.2 | Cập nhật bảng hạn mức và ảnh màn hình. |
| TRN-P2P-006 | 1.0 | 1.1 | Thêm bài thực hành theo ngưỡng mới. |
| OPS-P2P-002 | 1.0 | 1.1 | Cập nhật cách xử lý lỗi định tuyến. |

Các version là ví dụ theo quy ước major/minor/patch giả định của bài.

### 14.3. Trình tự phát hành

1. Tạo CHG-P2P-021 và ghi cấu hình trước/sau.
2. Document Owner đánh giá danh mục tài liệu bị ảnh hưởng.
3. Functional Consultant cập nhật configuration workbook và SOP.
4. Process Owner/Finance xác nhận approval matrix và trách nhiệm.
5. QA kiểm thử các PO dưới, bằng và trên ngưỡng; xác nhận đúng approver.
6. Training Lead cập nhật QRG và bài thực hành cho Buyer/Approver.
7. Approver phê duyệt tài liệu và ngày hiệu lực 01/08/2026.
8. Release Manager xác nhận cấu hình được triển khai trong release tương ứng.
9. Document Controller phát hành version mới đúng thời điểm, đánh dấu version cũ superseded.
10. Đơn vị VN01 xác nhận đã nhận tài liệu và hoàn thành refresher nếu được yêu cầu.

### 14.4. Test nội dung và tài liệu

| Giá trị PO | Kết quả cấu hình kỳ vọng | Nội dung tài liệu cần khớp |
|---:|---|---|
| 90 triệu VND | Theo cấp duyệt áp dụng cho giao dịch dưới ngưỡng. | SOP/QRG chỉ đúng cấp duyệt. |
| 150 triệu VND | Áp dụng quy tắc tại ngưỡng theo policy đã phê duyệt. | Tài liệu mô tả rõ điều kiện bằng ngưỡng. |
| 160 triệu VND | Chuyển cấp theo quy tắc trên ngưỡng. | Tài liệu chỉ đúng cấp phê duyệt tiếp theo. |

Nếu policy quy định ngưỡng là “nhỏ hơn 150 triệu” và “từ 150 triệu trở lên”, test tại đúng 150 triệu phải đi theo nhánh thứ hai. Tài liệu phải dùng cùng toán tử và cách diễn đạt với cấu hình; không để từ “trên 150 triệu” gây mơ hồ.

### 14.5. Đóng thay đổi

Chỉ đóng change khi:

- Cấu hình mới đã triển khai đúng baseline.
- Test workflow đạt và có bằng chứng.
- Các tài liệu liên quan đã được phê duyệt/phát hành.
- Bản cũ đã bị thay thế tại các kênh sử dụng.
- Người dùng/approver bị ảnh hưởng đã nhận thông tin.
- Training impact đã được xử lý.
- Ngày hiệu lực của cấu hình và tài liệu khớp nhau.

## 15. Đo lường hiệu quả quản lý phiên bản

Theo dõi các chỉ số:

| Chỉ số | Ý nghĩa |
|---|---|
| Document coverage per change | Tỷ lệ change có impact assessment tài liệu. |
| On-time document release | Tỷ lệ tài liệu sẵn sàng trước/ngày hiệu lực. |
| Approval cycle time | Thời gian từ Draft đến Approved. |
| Obsolete copy incidents | Số lần người dùng dùng nhầm bản cũ. |
| Training update coverage | Tỷ lệ nhóm bị ảnh hưởng đã nhận nội dung cập nhật. |
| Review overdue | Số tài liệu quá hạn review. |
| Traceability completeness | Tỷ lệ tài liệu có Change ID, release và test evidence. |
| Document-related incidents | Sự cố do hướng dẫn sai, thiếu hoặc không đồng bộ. |

Không đặt mục tiêu chỉ để tăng số lượng version. Mục tiêu là tài liệu đúng, kịp thời, dễ tìm và phù hợp với cấu hình đang vận hành.

## 16. Kiểm toán và lưu trữ hồ sơ

Khi cần điều tra một giao dịch cũ, doanh nghiệp phải xác định được tại thời điểm đó:

- ERP release và configuration baseline nào đang có hiệu lực.
- Version SOP/user guide nào áp dụng.
- Ai đã phê duyệt tài liệu và thay đổi.
- Người dùng thuộc nhóm nào và đã được thông báo/đào tạo ra sao.
- Bằng chứng test và quyết định release nào hỗ trợ phát hành.

Lưu change record, version history, approval log, distribution record, training acknowledgment và bản archive theo retention policy. Giới hạn quyền sửa/xóa lịch sử; bảo đảm bản archive có thể đọc và truy xuất.

## 17. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ sửa cấu hình, quên tài liệu. | Người dùng làm theo quy trình cũ. | Bắt buộc impact assessment trong change request. |
| Gửi file mới qua email mà không cập nhật kho chính thức. | Tồn tại nhiều bản khác nhau. | Một source of truth và controlled publication. |
| Đổi nội dung bản Effective mà không tăng version. | Mất audit trail. | Phát hành version mới và giữ lịch sử. |
| Tài liệu có hiệu lực trước cấu hình. | Người dùng làm theo quy tắc chưa được triển khai. | Đồng bộ effective date với release. |
| Chỉ cập nhật SOP, quên QRG/LMS/runbook. | Người dùng vẫn tra bản cũ ở kênh khác. | Dùng document impact matrix. |
| Không thu hồi bản in/bản tải cũ. | Hướng dẫn lỗi thời tiếp tục được sử dụng. | Obsolete marker và kiểm soát bản sao. |
| Coi “đã đọc” là đã thành thạo. | Người dùng không thực hiện được thao tác mới. | Bổ sung refresher hoặc practical assessment. |
| Không cập nhật bản dịch. | Đơn vị địa phương dùng quy trình không nhất quán. | Liên kết bản dịch với source version. |
| Đóng change khi tài liệu chưa phát hành. | Release thiếu hướng dẫn vận hành. | Đưa document readiness vào release gate. |

## 18. Checklist quản lý phiên bản tài liệu sau thay đổi cấu hình

### Tác động và truy vết

- [ ] Change request có đánh giá ảnh hưởng tới tài liệu.
- [ ] Xác định đủ SOP, configuration workbook, role matrix, interface, test, training và runbook.
- [ ] Tài liệu có Document ID, owner, version và release/config baseline.
- [ ] Có lý do nếu kết luận một thay đổi không cần sửa tài liệu.

### Soạn, review và phê duyệt

- [ ] Bản mới được tạo từ version chính thức hiện hành.
- [ ] Nội dung khớp cấu hình và quy trình đã được duyệt.
- [ ] Reviewer và approver đúng thẩm quyền, có review độc lập khi cần.
- [ ] Change history ghi rõ phần sửa, Change ID và người phê duyệt.
- [ ] Ngày hiệu lực khớp release/cutover.

### Phát hành và đào tạo

- [ ] Bản chính thức được xuất bản ở source of truth.
- [ ] Bản cũ được đánh dấu superseded/obsolete và lưu archive.
- [ ] LMS, portal, link, bản in và bản tải được cập nhật/thu hồi.
- [ ] Nhóm người dùng bị ảnh hưởng nhận thông báo.
- [ ] Training impact được đánh giá; refresher/recertification hoàn thành nếu cần.

### Kiểm toán và vận hành

- [ ] Có thể truy từ giao dịch về release, config và document version.
- [ ] Approval log, distribution record và evidence được lưu.
- [ ] Có owner và lịch review tiếp theo.
- [ ] Dashboard theo dõi tài liệu quá hạn, bản cũ và incident liên quan.

**Kết quả cần đạt:** mỗi thay đổi cấu hình ERP phải được đánh giá tác động tới toàn bộ tài liệu mà người dùng, quản lý và đội hỗ trợ dựa vào. Version mới chỉ được phát hành khi nội dung đã được review/phê duyệt, ngày hiệu lực khớp release, bản cũ được kiểm soát và nhóm chịu tác động nhận đúng hướng dẫn. Lịch sử change, test, approval và phân phối phải đủ để truy vết tài liệu nào đã áp dụng tại từng thời điểm vận hành.
