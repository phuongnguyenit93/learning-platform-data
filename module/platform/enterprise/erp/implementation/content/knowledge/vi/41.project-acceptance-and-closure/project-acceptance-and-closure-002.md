# Bằng chứng nghiệm thu thiết kế, build, test và dữ liệu

## 1. Mục tiêu của bài học

Trong dịch vụ **ERP_IMPLEMENTATION**, dự án đi qua lựa chọn giải pháp, khảo sát chênh lệch, thiết kế quy trình và kiến trúc, cấu hình/build, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, cutover, nghiệm thu và hỗ trợ vận hành. Khi đến giai đoạn nghiệm thu, doanh nghiệp cần chứng minh hệ thống được xây dựng đúng phạm vi đã duyệt, đáp ứng yêu cầu nghiệp vụ/kỹ thuật, dữ liệu được chuyển đổi đáng tin cậy và tổ chức có thể tiếp nhận vận hành.

**Bằng chứng nghiệm thu (acceptance evidence)** là hồ sơ có thể kiểm tra, truy xuất và xác nhận, dùng để chứng minh một yêu cầu hoặc tiêu chí nghiệm thu đã được đáp ứng. Bằng chứng có thể là tài liệu thiết kế đã duyệt, cấu hình/build manifest, log triển khai, kết quả test, biên bản đối soát dữ liệu, defect disposition, biên bản security review hoặc chữ ký chấp thuận của người có thẩm quyền.

Bài học thuộc chương **Nghiệm thu và đóng dự án**, tập trung vào:

- Xây dựng tiêu chí nghiệm thu có thể đo lường và liên kết với hợp đồng/phạm vi.
- Tổ chức bằng chứng theo chuỗi yêu cầu → thiết kế → build → test → dữ liệu → vận hành.
- Xác định bằng chứng cần có cho thiết kế giải pháp, cấu hình/build và phát hành.
- Thu thập bằng chứng kiểm thử chức năng, liên phòng ban, phi chức năng và bảo mật.
- Chứng minh dữ liệu migration đầy đủ, đúng mapping, không trùng và đã đối soát.
- Quản lý defect, ngoại lệ, waiver và điều kiện nghiệm thu có bảo lưu.
- Tổ chức review, sign-off, bàn giao và lưu trữ hồ sơ dự án.

Sau bài học, người học có thể:

1. Lập ma trận truy xuất yêu cầu và tiêu chí nghiệm thu.
2. Phân biệt tài liệu tham khảo, output thực hiện và bằng chứng đã được xác nhận.
3. Xác định hồ sơ cần thu cho thiết kế, build, test và migration.
4. Đánh giá chất lượng bằng chứng về nguồn gốc, phiên bản, môi trường, kết quả và người duyệt.
5. Tổng hợp defect/waiver và đánh giá ảnh hưởng đến quyết định nghiệm thu.
6. Chuẩn bị acceptance pack có thể kiểm toán và bàn giao cho BAU.

**Nguyên tắc:** Không nghiệm thu chỉ dựa trên tuyên bố “đã hoàn thành”, ảnh chụp màn hình rời rạc hoặc log job thành công. Mỗi tiêu chí phải có bằng chứng phù hợp, được tạo đúng môi trường/phiên bản, có người chịu trách nhiệm và được người có thẩm quyền xác nhận.

## 2. Vì sao cần quản lý bằng chứng nghiệm thu?

ERP có nhiều thành phần và nhóm tham gia. Một quy trình có thể đúng ở màn hình nhưng sai ở interface; dữ liệu có thể cân tổng nhưng mapping theo customer/vendor sai; build có thể triển khai thành công nhưng chưa được kiểm thử trên cấu hình production tương ứng.

Nếu hồ sơ nghiệm thu thiếu cấu trúc:

- Không biết yêu cầu nào đã được thiết kế, build và test.
- Không phân biệt test pass thật với test chưa chạy hoặc bị bỏ qua.
- Không xác định được kết quả test áp dụng cho phiên bản nào.
- Sai lệch dữ liệu bị che bởi control total tổng hợp.
- Defect còn mở không có đánh giá tác động hoặc owner.
- Người ký không biết mình đang chấp nhận phạm vi nào.
- Đội vận hành không có baseline, runbook và tài liệu cần thiết.
- Khi audit hoặc phát sinh sự cố, không truy được bằng chứng gốc.

Quản lý bằng chứng giúp:

1. Chứng minh dự án đã đáp ứng các yêu cầu và điều khoản nghiệm thu.
2. Tạo cơ sở ra quyết định Go/No-go, accept, conditional accept hoặc reject.
3. Giảm tranh luận dựa trên cảm nhận.
4. Giữ lịch sử quyết định và trách nhiệm.
5. Bảo đảm dữ liệu và cấu hình có thể truy xuất sau khi vendor rời dự án.
6. Chuyển giao tri thức và kiểm soát sang đội vận hành.

## 3. Phân biệt deliverable, evidence và acceptance

Ba khái niệm liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Deliverable** | Sản phẩm/tài liệu mà dự án cam kết bàn giao | Solution design, cấu hình, interface, tài liệu vận hành |
| **Evidence** | Bằng chứng cho thấy deliverable hoặc tiêu chí đáp ứng yêu cầu | Biên bản duyệt thiết kế, build log, test result, reconciliation |
| **Acceptance** | Quyết định chính thức của người có thẩm quyền rằng phạm vi đáp ứng tiêu chí | Biên bản nghiệm thu có chữ ký và ngoại lệ |

Một tài liệu thiết kế tồn tại chưa chứng minh thiết kế đã được duyệt. Một build package tồn tại chưa chứng minh package đã được triển khai đúng môi trường. Một test case có trạng thái PASS chưa đủ nếu thiếu dữ liệu đầu vào, actual result, bằng chứng và người xác nhận.

### 3.1. Bốn câu hỏi cho mỗi bằng chứng

1. **Nó chứng minh điều gì?** Liên kết tới requirement/acceptance criterion cụ thể.
2. **Nó đến từ đâu?** Nguồn, hệ thống, môi trường, phiên bản và thời điểm.
3. **Có đáng tin không?** Đầy đủ, nguyên vẹn, có thể tái kiểm tra và không bị chỉnh sửa tùy tiện.
4. **Ai xác nhận?** Người thực hiện, reviewer, owner và approver phù hợp.

## 4. Xây dựng tiêu chí nghiệm thu trước khi thu thập bằng chứng

Tiêu chí nghiệm thu phải được xác định trước hoặc được phê duyệt qua change control nếu bổ sung sau.

### 4.1. Nguồn tiêu chí

- Hợp đồng, Statement of Work (SOW) và phụ lục.
- Business requirements và process design.
- Functional/non-functional requirements.
- Solution architecture và integration design.
- Security, privacy, audit và regulatory requirements.
- Data migration strategy và reconciliation rules.
- Test strategy, UAT exit criteria và defect policy.
- Operational readiness và support agreement.

### 4.2. Tiêu chí cần đo lường

Tránh viết “hệ thống hoạt động tốt” hoặc “dữ liệu chính xác”. Nên viết thành điều kiện kiểm tra:

- Tất cả requirement thuộc phạm vi có trạng thái và bằng chứng.
- Các quy trình trọng yếu có test case đã chạy trên phiên bản xác định.
- Không còn defect vượt mức nghiêm trọng được phép.
- Số dư và open items khớp theo control total và chi tiết theo đối tượng.
- Interface có kết quả end-to-end và trạng thái đích được xác nhận.
- Role/SoD được duyệt và kiểm tra.
- Backup/restore, monitoring, runbook và support rota được bàn giao.

Ngưỡng cụ thể phải được doanh nghiệp, process owner và nhà cung cấp thống nhất; không tự đặt một tỷ lệ pass hoặc số defect chung cho mọi dự án.

### 4.3. Phân biệt điều kiện bắt buộc và điều kiện có thể bảo lưu

- **Mandatory:** không đạt thì không được nghiệm thu hoặc mở vận hành.
- **Conditional:** có thể chấp nhận nếu người có thẩm quyền duyệt, tác động được đánh giá và có kế hoạch khắc phục.
- **Informational:** ghi nhận để cải tiến, không ảnh hưởng tiêu chí.

Không phân loại một lỗi tài chính, bảo mật hoặc dữ liệu trọng yếu thành informational chỉ để đạt ngày nghiệm thu.

## 5. Ma trận truy xuất yêu cầu (Requirements Traceability Matrix)

RTM nối yêu cầu với thiết kế, build, test, dữ liệu và quyết định nghiệm thu.

### 5.1. Các cột khuyến nghị

| Trường | Mục đích |
| --- | --- |
| Requirement ID | Mã yêu cầu duy nhất |
| Requirement description | Mô tả và nguồn yêu cầu |
| Priority/criticality | Mức độ quan trọng |
| Design reference | Tài liệu/section thiết kế |
| Build/config reference | Package, config item, release |
| Test case ID | Kịch bản kiểm thử |
| Test result/evidence ID | Kết quả và bằng chứng |
| Data object/control | Dữ liệu và phép đối soát liên quan |
| Defect/exception | Vấn đề còn mở hoặc ngoại lệ |
| Owner/reviewer | Người chịu trách nhiệm và kiểm tra |
| Acceptance status | Trạng thái đáp ứng |

### 5.2. Truy xuất hai chiều

- **Forward traceability:** từ requirement đi tới design, build, test, data evidence và acceptance.
- **Backward traceability:** từ một thành phần/test/build đi ngược về yêu cầu và lý do tồn tại.

Forward traceability giúp phát hiện yêu cầu chưa được thực hiện. Backward traceability giúp phát hiện cấu hình, custom code hoặc test không có căn cứ yêu cầu.

### 5.3. Trạng thái RTM

| Trạng thái | Ý nghĩa |
| --- | --- |
| Not assessed | Chưa đánh giá |
| Designed | Đã có thiết kế tham chiếu |
| Built/configured | Đã cấu hình/build |
| Tested | Đã chạy test |
| Passed/Verified | Đạt tiêu chí và có bằng chứng được kiểm tra |
| Failed | Không đạt |
| Deferred | Hoãn theo quyết định |
| Waived | Có waiver được phê duyệt |
| Accepted | Được nghiệm thu trong phạm vi đã định |

Không dùng một trạng thái “Done” chung cho tất cả các bước.

## 6. Quy tắc chất lượng và cấu trúc evidence

### 6.1. Metadata bắt buộc

Mỗi evidence item nên có:

- Evidence ID.
- Tên/mô tả.
- Loại bằng chứng.
- Requirement/criterion liên quan.
- Project/workstream/module.
- Môi trường và phiên bản.
- Ngày giờ, timezone.
- Người tạo và người review.
- Nguồn gốc (system/tool/document).
- Trạng thái review/approval.
- Vị trí lưu và quyền truy cập.
- Hash/checksum hoặc cơ chế integrity nếu cần.
- Retention/classification.

### 6.2. Bằng chứng tốt phải có ngữ cảnh

Một ảnh chụp màn hình không có ngày, môi trường, role, dữ liệu mẫu và bước kiểm tra thường khó xác định giá trị. Một log không có run ID hoặc version không chứng minh được nó thuộc lượt triển khai nào.

### 6.3. Nguyên tắc toàn vẹn

- Lưu bản gốc hoặc bản xuất chính thức.
- Giữ version và lịch sử thay đổi.
- Không chỉnh sửa log để xóa lỗi.
- Không thay bằng chứng FAIL bằng ảnh chụp của lần chạy khác mà không giữ lịch sử.
- Mask dữ liệu nhạy cảm nhưng giữ đủ trường cần chứng minh.
- Giới hạn quyền sửa/xóa.
- Lưu thời điểm và người xác nhận.

### 6.4. Bằng chứng âm tính và ngoại lệ

Nếu một test không chạy, ghi Not Run và lý do. Nếu test bị block, ghi Blocked và dependency. Nếu có waiver, liên kết waiver với criterion, người duyệt, thời hạn và rủi ro. Không chuyển các trạng thái này thành PASS.

## 7. Bằng chứng nghiệm thu thiết kế giải pháp

Thiết kế phải chứng minh giải pháp đáp ứng yêu cầu và có quyết định rõ cho các điểm chênh lệch.

### 7.1. Hồ sơ thiết kế

- Business process design/to-be process.
- Functional design và configuration specification.
- Solution architecture và deployment topology.
- Data model, master data và ownership.
- Integration/interface design.
- Security/role/SoD design.
- Reporting/analytics design.
- Extension/customization specification.
- NFR: performance, availability, recovery, scalability.
- Decision log, assumption, constraint và risk.

### 7.2. Bằng chứng thiết kế đã được duyệt

- Biên bản workshop và review.
- Comment resolution/decision log.
- Design approval có người duyệt, phạm vi và phiên bản.
- Fit-gap disposition: adopt standard, configure, extend, workaround hoặc out of scope.
- Traceability từ requirement đến design reference.
- Security/privacy review nếu liên quan.

### 7.3. Kiểm tra chất lượng thiết kế

- Có bao phủ quy trình end-to-end và các điểm bàn giao?
- Có xác định system of record cho từng dữ liệu?
- Có mô tả xử lý lỗi, retry, duplicate và reconciliation?
- Có phân quyền theo role và segregation of duties?
- Có nêu giả định, giới hạn và phụ thuộc?
- Có tiêu chí kiểm thử và vận hành tương ứng?
- Có owner phê duyệt từng miền?

Một sơ đồ kiến trúc đẹp không đủ nếu thiếu interface contract, ownership, error handling và yêu cầu phi chức năng.

## 8. Bằng chứng fit-gap và quyết định giải pháp

Mỗi gap phải có quyết định và bằng chứng:

| Trường | Nội dung |
| --- | --- |
| Gap ID | Mã duy nhất |
| Requirement | Yêu cầu chưa đáp ứng |
| Standard capability | Khả năng chuẩn của ERP |
| Gap description | Phần còn thiếu/khác biệt |
| Options | Configure, extend, process change, workaround, out of scope |
| Impact | Chi phí, timeline, vận hành, dữ liệu, bảo mật |
| Decision | Phương án được duyệt |
| Owner/approver | Người chịu trách nhiệm/phê duyệt |
| Evidence | Design, test, change và acceptance reference |

Không được để gap trọng yếu chỉ có ghi chú “sẽ xử lý sau” mà không có owner, thời hạn, phương án và quyết định nghiệm thu.

## 9. Bằng chứng cấu hình và build

Build evidence chứng minh phiên bản được tạo ra và triển khai có thể truy xuất, tái lập theo quy trình.

### 9.1. Hồ sơ build

- Source/configuration repository và commit/tag.
- Package/build number.
- Build pipeline/job ID và kết quả.
- Dependency/library version.
- Configuration baseline và environment-specific values.
- Extension/custom code inventory.
- Static analysis/security scan nếu áp dụng.
- Unit test result.
- Artifact hash/checksum.
- Release notes và change record.

### 9.2. Hồ sơ deployment

- Deployment request/change approval.
- Người triển khai và thời điểm.
- Target environment/system.
- Artifact/package version.
- Deployment log và kết quả.
- Pre/post deployment check.
- Database/schema migration log nếu có.
- Rollback plan và kết quả rehearsal.
- Configuration drift check.

### 9.3. Kiểm tra sau build

- Phiên bản đang chạy khớp package được duyệt.
- Extension/configuration được triển khai đủ.
- Không còn thành phần chưa được phê duyệt.
- Secret/certificate được tham chiếu đúng môi trường.
- Smoke test đạt.
- Monitoring và log được kích hoạt.
- Build được liên kết với requirement và test result.

Không lưu secret hoặc password trực tiếp trong evidence pack. Lưu secret reference và hồ sơ quản lý khóa theo chính sách.

## 10. Bằng chứng cấu hình và thay đổi hệ thống

Với ERP đóng gói, nhiều thay đổi được thực hiện qua cấu hình, transport, workflow, form, report hoặc extension.

Mỗi thay đổi cần:

- Change ID và lý do.
- Requirement/gap liên quan.
- Mô tả trước/sau.
- Người yêu cầu, người thực hiện và người duyệt.
- Môi trường phát triển/test/production.
- Package/transport/version.
- Test evidence và regression impact.
- Kế hoạch triển khai và rollback.
- Kết quả sau triển khai.

Nếu cấu hình thay đổi trực tiếp trong production, cần ghi rõ cơ chế kiểm soát khẩn cấp, người phê duyệt và cách đồng bộ lại baseline. Không coi thay đổi không có change record là đã được nghiệm thu.

## 11. Bằng chứng kiểm thử chức năng

Test evidence cần chứng minh yêu cầu được thực hiện đúng trong điều kiện đã xác định.

### 11.1. Nội dung test record

- Test case ID và requirement ID.
- Mục tiêu và phạm vi.
- Preconditions và role.
- Môi trường, build/version.
- Test data và nguồn dữ liệu.
- Steps.
- Expected result.
- Actual result.
- Pass/Fail/Blocked/Not Run.
- Screenshot/log/report.
- Tester, reviewer và thời điểm.
- Defect ID nếu không đạt.

### 11.2. Các loại test

- Unit/component test.
- System Integration Test (SIT).
- User Acceptance Test (UAT).
- End-to-end/cross-functional test.
- Regression test.
- Interface/API test.
- Report/reconciliation test.
- Security/access test.
- Performance/load/stress test.
- Backup/restore/DR test.

### 11.3. Test coverage

Đánh giá coverage theo:

- Requirement.
- Quy trình nghiệp vụ.
- Module/pháp nhân/site.
- Role và permission.
- Interface.
- Data object.
- Positive/negative/exception path.
- Critical business scenario.

Tỷ lệ test case pass không tự động phản ánh độ bao phủ yêu cầu. Cần biết requirement trọng yếu nào chưa có test hoặc test chưa đủ điều kiện.

## 12. Bằng chứng SIT và kiểm thử liên phòng ban

SIT chứng minh các thành phần phối hợp được; kiểm thử liên phòng ban chứng minh luồng nghiệp vụ đầu cuối hoạt động.

### 12.1. Kịch bản cần bao phủ

- Procure-to-Pay: PR → PO → GR → AP invoice → payment → GL.
- Order-to-Cash: SO → delivery → billing → AR → receipt.
- Record-to-Report: subledger → journal → reconciliation → close.
- Plan-to-Produce: demand → production order → material issue → confirmation → WIP.
- Inventory: receipt, transfer, count, lot/serial và valuation.
- Master data: tạo/sửa/duyệt và phân phối sang hệ thống liên quan.

### 12.2. Bằng chứng đầu-cuối

Với mỗi kịch bản, lưu:

- Business scenario ID.
- Các phòng ban/role tham gia.
- Document ID và correlation ID.
- Thứ tự sự kiện và timestamp.
- Kết quả tại từng hệ thống.
- Điểm bàn giao và trạng thái ACK.
- Đối chiếu số lượng/giá trị/trạng thái.
- Defect và retest.
- Xác nhận process owner.

Không chỉ chụp màn hình giao dịch cuối cùng. Phải chứng minh các bước trung gian và quan hệ chứng từ đúng.

## 13. Bằng chứng UAT và chấp thuận người dùng

UAT xác nhận giải pháp đáp ứng nhu cầu sử dụng của doanh nghiệp trong phạm vi vai trò và quy trình đã thống nhất.

### 13.1. Hồ sơ UAT

- UAT strategy và exit criteria.
- Danh sách user/tester được phê duyệt.
- Test script và data set.
- Attendance/training prerequisite nếu yêu cầu.
- Execution result và evidence.
- Defect log, severity và retest.
- Business scenario coverage.
- UAT summary report.
- Business owner sign-off.

### 13.2. Người ký UAT

Người ký phải có thẩm quyền nghiệp vụ hoặc được ủy quyền. Key user/tester có thể xác nhận kết quả thực hiện, nhưng không mặc nhiên thay process owner hoặc sponsor ký nghiệm thu hợp đồng.

### 13.3. UAT không thay thế test kỹ thuật

UAT pass không chứng minh backup/restore, security penetration, capacity, integration retry hoặc DR đã đạt. Những tiêu chí này cần evidence riêng và owner tương ứng.

## 14. Bằng chứng kiểm thử phi chức năng

### 14.1. Performance và capacity

- Test plan và workload profile.
- Số user đồng thời và transaction mix.
- Data volume và environment configuration.
- P50/P95/P99 latency, throughput và error rate.
- CPU, memory, I/O, network và database wait.
- Ngưỡng/SLO và kết quả so sánh.
- Bottleneck, defect và remediation/retest.

### 14.2. Availability và resilience

- Failover/restart scenario.
- Dependency failure.
- Retry/circuit breaker behavior.
- Monitoring/alert delivery.
- Recovery time và data loss measurement.

### 14.3. Backup/restore và DR

- Backup job/catalog/integrity.
- Restore run log.
- Recovery point.
- Actual RPO/RTO.
- Database/application/data validation.
- Business sign-off.

### 14.4. Security và privacy

- Role/SoD test.
- Access review.
- Authentication/SSO.
- Vulnerability/security scan.
- Penetration test hoặc assessment theo phạm vi.
- Audit log verification.
- Data masking/retention validation.
- Exception/risk acceptance.

Kết quả phải nêu rõ phạm vi test và giới hạn. Một báo cáo scan không có scope hoặc ngày chạy không chứng minh môi trường production hiện tại đã được đánh giá.

## 15. Bằng chứng phân quyền và segregation of duties

Nghiệm thu quyền cần kiểm tra cả cấu hình lẫn hành vi thực tế:

- Role catalogue và role-to-job mapping.
- User-to-role assignment được phê duyệt.
- Company/plant/warehouse scope.
- SoD conflict matrix và kết quả phân tích.
- Privileged/service account inventory.
- Negative test: user không được phép không thể thực hiện.
- Approval workflow và delegation.
- Audit trail cho cấp/thu hồi quyền.
- Access recertification và exception approval.

Không dùng ảnh chụp một tài khoản đăng nhập được làm bằng chứng duy nhất. Cần chứng minh quyền đúng và quyền bị cấm cũng được chặn.

## 16. Bằng chứng migration và chất lượng dữ liệu

Data evidence phải chứng minh dữ liệu được trích xuất, biến đổi, nạp và đối soát đúng.

### 16.1. Hồ sơ nguồn

- Source system, owner và thời điểm snapshot.
- Data scope và extraction criteria.
- Record count/control total.
- Data quality profile.
- Data freeze/late transaction handling.
- Source extract file/hash và quyền truy cập.

### 16.2. Hồ sơ mapping/transform

- Source-to-target mapping.
- Transformation rule và lookup/reference data.
- Default/null handling.
- Currency/UOM/date/rounding rule.
- Key generation/deduplication.
- Data cleansing decisions.
- Rejected record policy.
- Version và approval của mapping.

### 16.3. Hồ sơ load

- Tool/version và migration run ID.
- Batch/object sequence.
- Start/end timestamp.
- Read/processed/rejected/skipped count.
- Error log và rejected record list.
- Target record/reference.
- Retry/rerun history.
- Người thực hiện và phê duyệt.

### 16.4. Đối soát dữ liệu

Đối soát theo nhiều lớp:

1. **Completeness:** số bản ghi nguồn/đích và bản ghi bị từ chối.
2. **Uniqueness:** khóa nguồn không bị mất hoặc nạp trùng.
3. **Mapping:** đối tượng đích đúng customer/vendor/item/account/site.
4. **Value:** số lượng, số tiền, currency, UOM và giá trị quy đổi.
5. **Status:** open/closed, overdue, blocked, paid, cleared.
6. **Relationship:** header-line, document-reference, lot/serial, warehouse/bin.
7. **Control total:** tổng theo ledger, company, account, currency và subledger.

### 16.5. Không chỉ đối chiếu tổng

Trial balance cân không chứng minh chi tiết AR/AP đúng. Tổng tồn kho khớp không chứng minh lot/serial hoặc bin đúng. Phải có đối soát theo đối tượng và ngoại lệ.

### 16.6. Ví dụ control totals

| Miền dữ liệu | Control cần có |
| --- | --- |
| GL | Debit/credit, account, ledger, period, currency |
| AR | Customer, invoice, due date, open amount, currency |
| AP | Vendor, invoice, due date, payment status |
| Inventory | Item, warehouse/bin, UOM, lot/serial, quantity/value |
| Fixed assets | Asset ID, gross cost, accumulated depreciation, net book value |
| Cash/bank | Bank account, statement balance, open item |
| Master data | Source key, target key, count, duplicate/reject |

### 16.7. Giao dịch phát sinh sau snapshot

Giao dịch sau thời điểm freeze phải có recovery/cutover register, source of record, cách nhập bù và kiểm soát duplicate. Không cộng các giao dịch phát sinh sau snapshot vào control total tại thời điểm snapshot mà không phân biệt thời điểm.

## 17. Bằng chứng interface và đối soát hệ thống ngoài

Với từng interface:

- Interface ID và source/target.
- Contract/schema/API version.
- Mapping và validation rule.
- Authentication/certificate và endpoint.
- Test payload đã mask.
- Message ID/correlation ID/business key.
- Request/response hoặc ACK.
- Success/reject/retry/dead-letter.
- End-to-end latency và throughput.
- Reconciliation source/target.
- Partner confirmation nếu cần.

### 17.1. Chứng minh trạng thái nghiệp vụ

Transport success không có nghĩa nghiệp vụ đã commit. Với payment, invoice, shipment hoặc journal, cần bằng chứng từ hệ đích rằng giao dịch đã được xử lý hoặc từ chối rõ ràng.

### 17.2. Replay và duplicate

Nếu test replay:

- Xác định message đã xử lý ở đích hay chưa.
- Kiểm tra idempotency/deduplication.
- Lưu trạng thái trước/sau.
- Đối chiếu không tạo giao dịch trùng.
- Có người duyệt thao tác theo môi trường.

Không dùng log “sent” thay cho ACK cuối hoặc đối soát nghiệp vụ.

## 18. Bằng chứng báo cáo và analytics

Đối với báo cáo quản trị/tài chính:

- Report catalogue và business definition.
- Data source/semantic model.
- Công thức KPI và filter.
- Phân quyền row/column-level nếu áp dụng.
- Test case với dữ liệu đối chiếu.
- So sánh với nguồn chuẩn tại cùng thời điểm.
- Export/render result.
- Reconciliation và business owner sign-off.

Một báo cáo hiển thị đúng giao diện chưa chứng minh công thức KPI đúng. Cần kiểm tra dữ liệu đầu vào, cách tính, bộ lọc, currency và phạm vi người dùng.

## 19. Bằng chứng vận hành và readiness

Trước khi nghiệm thu, đội BAU cần nhận:

- Service map và inventory.
- Runbook batch/interface/incident/restore.
- Monitoring dashboard và alert routing.
- Capacity/performance baseline.
- Backup/restore/DR evidence.
- On-call rota và escalation tree.
- Access matrix và quyền vận hành.
- Known issue, limitation và risk.
- Knowledge base, SOP và training record.
- Vendor contact, license/support agreement.
- Open action và handover owner.

### 19.1. Operational acceptance

Đội vận hành phải thực hành hoặc xác nhận khả năng:

- Tra cứu job và output.
- Tìm message theo correlation ID.
- Xử lý alert theo runbook.
- Đọc capacity forecast.
- Escalate incident.
- Khôi phục hoặc kích hoạt hỗ trợ backup/DR theo vai trò.
- Tiếp nhận release/change và cập nhật tài liệu.

Gửi tài liệu qua email chưa đủ để chứng minh đội BAU đã tiếp nhận và có thể vận hành.

## 20. Quản lý defect và ngoại lệ nghiệm thu

### 20.1. Defect register

Mỗi defect cần:

- Defect ID và mô tả.
- Requirement/test case liên quan.
- Severity/priority.
- Phạm vi ảnh hưởng và business impact.
- Steps to reproduce.
- Expected/actual result.
- Evidence/log.
- Workaround và rủi ro.
- Owner, target fix date.
- Fix version và retest evidence.
- Trạng thái cuối và approver.

### 20.2. Trạng thái defect

- New/Triaged.
- Assigned/In Progress.
- Fixed – Pending Retest.
- Retest Passed.
- Reopened.
- Deferred/Waived.
- Closed.

Chỉ đóng defect sau khi có bằng chứng fix và retest hoặc waiver được phê duyệt.

### 20.3. Waiver/conditional acceptance

Một waiver cần:

- Defect/criterion cụ thể.
- Lý do không khắc phục trước nghiệm thu.
- Tác động/rủi ro còn lại.
- Phạm vi người dùng/dữ liệu bị ảnh hưởng.
- Workaround được duyệt.
- Compensating control.
- Owner và due date.
- Người chấp nhận rủi ro.
- Điều kiện hết hiệu lực và kế hoạch retest.

Không chấp nhận waiver mơ hồ như “sẽ sửa sau” hoặc không có thời hạn. Waiver không được dùng để bỏ qua nghĩa vụ pháp lý, bảo mật hoặc kiểm soát bắt buộc.

## 21. Kiểm tra tính đầy đủ của evidence pack

### 21.1. Checklist cho từng evidence item

- Có ID duy nhất và tên rõ?
- Liên kết đúng requirement/criterion?
- Đúng version/build/environment?
- Có timestamp và timezone?
- Có dữ liệu đầu vào và expected result?
- Có actual result?
- Có log/ảnh/report gốc?
- Có người tạo và reviewer?
- Có approver nếu cần?
- Có defect/exception reference?
- File truy cập được và không bị hỏng?
- Dữ liệu nhạy cảm được bảo vệ?

### 21.2. Kiểm tra chéo

- Requirement trong RTM có evidence tương ứng?
- Evidence có thật sự chứng minh criterion?
- Test result có thuộc build được đề nghị nghiệm thu?
- Migration evidence có đúng snapshot?
- Reconciliation có dùng cùng thời điểm và đơn vị?
- Sign-off có đúng người và đúng phạm vi?
- Waiver có còn hiệu lực?
- Open action có owner và deadline?

## 22. Tổ chức acceptance review

### 22.1. Chuẩn bị trước cuộc họp

- Gửi acceptance pack theo thời hạn đã thống nhất.
- Nêu rõ phạm vi nghiệm thu và tiêu chí.
- Tổng hợp trạng thái RTM.
- Liệt kê defect/waiver.
- Đánh dấu evidence thiếu hoặc chưa duyệt.
- Chuẩn bị báo cáo dữ liệu và reconciliation.
- Mời đúng người có quyền ký.

### 22.2. Agenda tham khảo

1. Xác nhận phạm vi và phiên bản.
2. Review design approval và fit-gap disposition.
3. Review build/deployment evidence.
4. Review SIT/UAT/NFR/security test.
5. Review migration, data quality và reconciliation.
6. Review defect/waiver/risk.
7. Review operational readiness và handover.
8. Kết luận từng criterion.
9. Quyết định accept/conditional accept/reject.
10. Ghi action, owner, due date và chữ ký.

### 22.3. Không dùng họp nghiệm thu để lần đầu phát hiện hồ sơ thiếu

Evidence pack cần được review trước. Cuộc họp tập trung vào ngoại lệ, kết quả và quyết định; thiếu bằng chứng trọng yếu phải được ghi rõ và xử lý theo tiêu chí đã thống nhất.

## 23. Quyết định nghiệm thu

Các trạng thái quyết định có thể gồm:

| Quyết định | Ý nghĩa | Điều kiện |
| --- | --- | --- |
| Accepted | Chấp nhận trong phạm vi | Các mandatory criteria đạt và hồ sơ đầy đủ |
| Conditionally accepted | Chấp nhận có điều kiện | Ngoại lệ được duyệt, có risk owner, due date và control |
| Rejected | Chưa chấp nhận | Tiêu chí bắt buộc không đạt hoặc bằng chứng không đủ |
| Deferred | Hoãn quyết định | Cần thêm bằng chứng hoặc kiểm tra |

Quyết định phải ghi:

- Phạm vi và phiên bản được nghiệm thu.
- Tiêu chí đạt/chưa đạt.
- Evidence pack reference.
- Defect/waiver còn mở.
- Điều kiện và hạn hoàn tất.
- Người có thẩm quyền.
- Ngày giờ và hiệu lực.

## 24. Sign-off và trách nhiệm

| Vai trò | Xác nhận |
| --- | --- |
| Sponsor/Steering | Quyết định nghiệm thu cấp dự án và chấp nhận ngoại lệ theo thẩm quyền |
| Project manager | Đầy đủ deliverable, schedule, scope và closure pack |
| Solution architect | Thiết kế và kiến trúc đã được duyệt |
| Functional/process owner | Quy trình và kết quả nghiệp vụ |
| Technical/application owner | Build, deployment, cấu hình và health |
| QA/Test lead | Test coverage, result, defect và evidence |
| Data owner/Finance | Migration, balances, open items và reconciliation |
| Integration owner | Interface, message và đối soát hệ thống ngoài |
| Security/IAM | Role, SoD, security control và exception |
| Operations/service owner | Runbook, monitoring, capacity, support và BAU readiness |
| Vendor/partner | Deliverable và nghĩa vụ hỗ trợ theo hợp đồng |

Một người có thể giữ nhiều vai trò tùy tổ chức, nhưng người ký phải có thẩm quyền và không tự phê duyệt phần việc mà chính họ thực hiện nếu governance yêu cầu tách nhiệm vụ.

## 25. Hồ sơ nghiệm thu tổng thể (Acceptance Pack)

Một bộ hồ sơ có thể được tổ chức như sau:

| Nhóm | Nội dung |
| --- | --- |
| 01. Governance | Project charter, scope, SOW, acceptance criteria, decision log |
| 02. Requirements | Requirement catalogue, RTM, fit-gap disposition |
| 03. Design | Process, functional, architecture, data, integration, security design |
| 04. Build/Release | Build manifest, package, config baseline, deployment/change log |
| 05. Testing | Unit/SIT/UAT/E2E/NFR/security/regression results |
| 06. Data | Source snapshot, mapping, transform, load log, reject, reconciliation |
| 07. Integration | Interface catalog, contract, message/ACK, target reconciliation |
| 08. Defects/Risks | Defect register, waiver, known issue, risk acceptance |
| 09. Operations | Service map, runbook, monitoring, capacity, backup/DR, rota |
| 10. Training/Change | Training attendance, assessment, knowledge base, communication |
| 11. Sign-off | Domain sign-offs, conditional actions, final acceptance |
| 12. Closure | Handover, open actions, lessons learned, archive index |

### 25.1. Cấu trúc thư mục tham khảo

~~~text
Acceptance-Pack/
  01-Governance/
  02-Requirements-RTM/
  03-Design/
  04-Build-Release/
  05-Testing/
    SIT/
    UAT/
    E2E/
    NFR/
    Security/
  06-Data-Migration/
    Source/
    Mapping/
    Load-Logs/
    Reconciliation/
  07-Integration/
  08-Defects-Waivers-Risks/
  09-Operations/
  10-Training-Change/
  11-Sign-Off/
  12-Closure/
~~~

Tên thư mục là gợi ý. Tổ chức cần tuân theo repository, retention và phân loại dữ liệu đã được phê duyệt.

## 26. Quản lý hồ sơ và lưu trữ

### 26.1. Kho lưu trữ

- Dùng repository được doanh nghiệp phê duyệt.
- Phân quyền đọc/ghi theo vai trò.
- Có versioning và audit trail.
- Backup và retention phù hợp.
- Lưu liên kết ổn định từ RTM tới evidence.
- Có quy tắc tên file và ID nhất quán.

### 26.2. Phân loại thông tin

Evidence có thể chứa dữ liệu tài chính, nhân sự, khách hàng, nhà cung cấp, cấu hình bảo mật hoặc thông tin thương mại. Cần:

- Mask dữ liệu cá nhân/nhạy cảm khi không cần bản đầy đủ.
- Giới hạn quyền xem log và payload.
- Không lưu password, token, private key trong acceptance pack.
- Lưu secret reference theo hệ thống quản lý bí mật.
- Ghi retention và legal hold.
- Kiểm soát chia sẻ với vendor/đối tác.

### 26.3. Retention và legal hold

Thời gian lưu phụ thuộc hợp đồng, kế toán, kiểm toán, pháp luật, chính sách dữ liệu và loại hồ sơ. Không tự đặt một thời hạn chung. Trước khi xóa, phải xác nhận retention policy và legal hold.

## 27. Đóng dự án sau nghiệm thu

Nghiệm thu deliverable và đóng dự án là hai bước liên quan nhưng khác nhau.

Trước khi đóng dự án:

- Acceptance decision đã được ghi nhận.
- Conditional action có owner và hạn xử lý.
- Hợp đồng/deliverable/vendor obligation được đối chiếu.
- Tài liệu và tài sản bàn giao đã được lưu.
- BAU nhận hệ thống và trách nhiệm.
- License, account và quyền dự án được xử lý.
- Resource/contractor access được thu hồi theo kế hoạch.
- Open risk/defect được chuyển owner.
- Financial/commercial closure được xác nhận.
- Lessons learned được ghi nhận.
- Project repository được archive.

Không đóng dự án bằng cách chỉ kết thúc họp cuối. Phải xác định ai chịu trách nhiệm cho các công việc còn mở.

## 28. Ví dụ truy xuất bằng chứng cho quy trình Procure-to-Pay

### 28.1. Yêu cầu

Doanh nghiệp yêu cầu người dùng tạo PR, phê duyệt theo hạn mức, phát hành PO, nhận hàng, ghi nhận hóa đơn và thanh toán theo quy trình được kiểm soát.

### 28.2. Chuỗi bằng chứng

| Bước | Bằng chứng | Tiêu chí xác nhận |
| --- | --- | --- |
| Requirement | BR-P2P-001 và approval rule | Phạm vi/owner được duyệt |
| Design | Process design và role matrix | Đúng bước, hạn mức và segregation |
| Build | Workflow/config version và deployment log | Cấu hình đúng bản được duyệt |
| SIT | PR→PO→GR→Invoice test result | Luồng và interface đúng |
| UAT | Buyer/approver/AP sign-off | Người dùng xác nhận nhiệm vụ |
| Data | Vendor/item/open PO reconciliation | Khóa, số lượng và số dư đúng |
| Security | Role negative/positive test | Đúng quyền và chặn quyền không phù hợp |
| Operations | Monitoring, runbook và support rota | BAU có thể theo dõi và hỗ trợ |
| Acceptance | RTM và final sign-off | Tất cả criterion có trạng thái/bằng chứng |

### 28.3. Một test PASS chưa đủ

Nếu test tạo được PO nhưng chưa kiểm tra hạn mức approval, GR, invoice matching và trạng thái payment, thì mới chứng minh một đoạn của quy trình. Acceptance pack phải chỉ ra các bước chưa được kiểm thử và tác động.

## 29. Ví dụ kiểm tra bằng chứng migration

Giả sử source có 1.250 open AR items, tổng giá trị 18,4 tỷ đồng. Target có 1.250 dòng, tổng cũng 18,4 tỷ đồng.

Điều đó chưa đủ kết luận đạt. Cần kiểm tra:

- Có đúng 1.250 source key duy nhất?
- Mỗi source key có đúng một target reference?
- Tổng theo từng customer có khớp?
- Currency, due date, document type và trạng thái overdue có đúng?
- Credit note/unapplied receipt có được xử lý đúng?
- Không có duplicate do rerun?
- Các dòng reject có được giải quyết hoặc waiver?
- Finance/AR owner đã ký chưa?

Nếu một invoice 100 triệu bị gán nhầm customer nhưng một invoice khác gán ngược lại, tổng vẫn có thể bằng nhau. Đối chiếu theo đối tượng mới phát hiện được sai lệch.

## 30. Các lỗi thường gặp khi lập hồ sơ nghiệm thu

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ có danh sách deliverable | Không chứng minh deliverable đáp ứng tiêu chí | Liên kết evidence và acceptance criterion |
| Không có RTM | Bỏ sót yêu cầu hoặc test | Duy trì truy xuất hai chiều |
| Design chưa duyệt | Không rõ baseline dùng để build | Lưu approval/version |
| Build log thiếu version | Không biết môi trường chạy bản nào | Build manifest và deployment record |
| Test case chỉ ghi PASS | Không tái kiểm tra được | Expected/actual, data, env, log và tester |
| UAT thay cho NFR | Bỏ sót performance/security/DR | Evidence riêng theo loại test |
| Chỉ đối chiếu tổng dữ liệu | Bỏ sót mapping sai | Reconciliation theo đối tượng/khóa |
| Không lưu rejected records | Không biết dữ liệu bị bỏ lại | Reject register và disposition |
| Defect đóng không có retest | Lỗi có thể vẫn tồn tại | Fix version và retest evidence |
| Waiver không có hạn | Ngoại lệ tồn tại vô thời hạn | Risk owner, due date và review |
| Sign-off sai thẩm quyền | Nghiệm thu thiếu hiệu lực quản trị | RACI và approval matrix |
| Evidence nằm trong chat/email | Khó truy xuất và retention | Repository chuẩn và index |
| Bỏ qua BAU readiness | Vận hành không nhận đủ tri thức | Operational acceptance/handover |
| Không giữ lịch sử | Không kiểm toán được | Versioning và audit trail |

## 31. Checklist nghiệm thu thiết kế, build, test và dữ liệu

- [ ] Acceptance criteria được phê duyệt và truy xuất tới hợp đồng/phạm vi.
- [ ] RTM liên kết requirement với design, build, test, data và acceptance.
- [ ] Thiết kế quy trình, kiến trúc, dữ liệu, tích hợp và bảo mật có version/approval.
- [ ] Fit-gap có quyết định, owner và tác động.
- [ ] Build/package/configuration có version, provenance và deployment log.
- [ ] Change record và rollback plan được lưu.
- [ ] Unit/SIT/UAT/E2E/regression test có expected/actual và evidence.
- [ ] NFR/performance/availability/backup-restore/security có kết quả riêng.
- [ ] Test result gắn đúng build, environment, role và test data.
- [ ] Migration có source snapshot, mapping, transform, load log và rejected list.
- [ ] Reconciliation bao phủ completeness, uniqueness, mapping, value, status và relationship.
- [ ] GL, AR, AP, inventory, assets và cash có control totals phù hợp.
- [ ] Interface có message/ACK và xác nhận trạng thái nghiệp vụ ở đích.
- [ ] Role/SoD và negative access test được xác nhận.
- [ ] Defect có severity, owner, fix/retest hoặc waiver.
- [ ] Waiver có risk acceptance, compensating control và due date.
- [ ] Evidence có ID, version, timestamp, source, owner và reviewer.
- [ ] Dữ liệu nhạy cảm được mask/phân quyền và retention phù hợp.
- [ ] Acceptance review có đủ business/technical/data/security/operations owner.
- [ ] Sign-off nêu rõ phạm vi, version, ngoại lệ và hiệu lực.
- [ ] BAU nhận runbook, dashboard, support rota, known issue và open action.
- [ ] Closure pack, lessons learned và repository archive hoàn tất.

## 32. Thuật ngữ cần nhớ

| Thuật ngữ | Diễn giải |
| --- | --- |
| Acceptance criterion | Tiêu chí dùng để quyết định nghiệm thu |
| Acceptance evidence | Bằng chứng chứng minh tiêu chí đã đạt |
| Deliverable | Sản phẩm/tài liệu phải bàn giao |
| RTM | Ma trận truy xuất yêu cầu |
| Forward traceability | Truy xuất từ yêu cầu tới thiết kế/build/test |
| Backward traceability | Truy ngược thành phần về yêu cầu |
| Build manifest | Danh sách phiên bản/artifact tạo nên build |
| SIT | Kiểm thử tích hợp hệ thống |
| UAT | Kiểm thử chấp nhận người dùng |
| Reconciliation | Đối chiếu số lượng, giá trị, khóa và trạng thái |
| Waiver | Chấp nhận ngoại lệ có phê duyệt |
| Conditional acceptance | Nghiệm thu có điều kiện |
| Sign-off | Xác nhận chính thức của người có thẩm quyền |
| BAU | Vận hành thường xuyên |
| Closure pack | Bộ hồ sơ đóng dự án |

**Kết quả mong đợi:** Hồ sơ nghiệm thu có thể chứng minh một cách truy xuất được rằng thiết kế đã được duyệt, build đúng baseline, test đáp ứng yêu cầu, dữ liệu được di chuyển và đối soát, các ngoại lệ được chấp nhận đúng thẩm quyền và đội vận hành đã sẵn sàng tiếp nhận. Khi mỗi tiêu chí gắn với bằng chứng gốc, phiên bản, người xác nhận và quyết định rõ ràng, doanh nghiệp có cơ sở nghiệm thu ERP minh bạch và đóng dự án có trách nhiệm.
