# Bằng chứng thực thi, kết quả mong đợi và kết quả thực tế

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt test case, lần thực thi (test execution), kết quả mong đợi (expected result), kết quả thực tế (actual result) và bằng chứng (evidence).
2. Viết expected result thành các điều kiện nhỏ, đo được, quan sát được và có thể kết luận Pass/Fail.
3. Ghi actual result dựa trên điều đã quan sát, bao gồm trạng thái, giá trị, thời điểm, mã chứng từ và hành vi hệ thống.
4. Chọn loại bằng chứng phù hợp cho UI, API, database, workflow, integration, report, tài chính, phân quyền và yêu cầu phi chức năng.
5. Tạo execution record có đủ môi trường, build, cấu hình, dữ liệu, người thực hiện, thời điểm, bước chạy và kết quả.
6. Đánh giá bằng chứng về tính liên quan, đầy đủ, chính xác, có thể truy vết, có thể tái lập và được bảo vệ.
7. Phân biệt Pass, Fail, Blocked, Not Run, Not Applicable, Inconclusive và Partial theo quy tắc đã thống nhất.
8. Liên kết bằng chứng với requirement, acceptance criteria, test case, execution, defect và lần retest.
9. Bảo vệ dữ liệu cá nhân, tài chính, thông tin xác thực và bí mật tích hợp trong quá trình thu thập, lưu trữ và chia sẻ bằng chứng.
10. Lập hồ sơ kết quả và sign-off đủ để chủ quy trình, nhóm kiểm thử, kiểm toán và vận hành hiểu điều gì đã được xác minh.

Bài thuộc chương **Chiến lược kiểm thử** của **ERP_IMPLEMENTATION**. Module bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Trong dự án ERP, bằng chứng thực thi là cơ sở để chứng minh hệ thống đáp ứng yêu cầu trong một môi trường, phiên bản và bộ dữ liệu cụ thể. Một test case có expected result rõ nhưng không ghi actual result thì chưa có kết quả; một ảnh chụp màn hình có chữ Success nhưng không chứng minh được dữ liệu, quyền hoặc tác động sổ cái cũng chưa đủ để kết luận đạt.

## 1. Phân biệt test case, execution, expected, actual và evidence

Các khái niệm liên quan nhưng không thể dùng thay thế nhau.

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Requirement | Doanh nghiệp cần điều gì? | AP invoice phải được matching trước khi ghi nhận |
| Acceptance criterion | Điều kiện nào chứng minh yêu cầu đạt? | Invoice không được post nếu receipt thiếu |
| Test case | Sẽ kiểm tra bằng cách nào? | Tạo invoice tham chiếu PO nhưng không có receipt |
| Test execution | Lần chạy cụ thể diễn ra ở đâu, khi nào, với dữ liệu nào? | RUN-SIT-042 trên SIT build 1.8 |
| Expected result | Hệ thống phải thể hiện điều gì? | Invoice ở trạng thái Hold, không tạo AP posting |
| Actual result | Hệ thống thực tế đã thể hiện điều gì? | Invoice INV-104 chuyển Hold; không có FI document |
| Evidence | Tệp/log/truy vấn nào chứng minh actual result? | Workflow history, API response, chứng từ và truy vấn đối soát |

Test case mô tả kịch bản có thể chạy nhiều lần. Execution là một lần chạy cụ thể của test case trên một build, environment và test data. Mỗi execution có actual result và evidence riêng. Không sửa actual result của lần chạy cũ để phản ánh lần chạy mới; tạo execution mới để giữ lịch sử.

### 1.1. Expected result không phải mô tả chung

Các câu sau chưa đủ:

- Hệ thống xử lý đúng.
- Giao dịch thành công.
- Báo cáo chính xác.
- Người dùng không có quyền.
- Dữ liệu được đồng bộ.

Cần thay bằng điều kiện có thể xác minh:

- Invoice INV-104 có trạng thái Hold với reason code MISSING_RECEIPT.
- Không có accounting document được tạo cho invoice INV-104.
- API trả HTTP 403 và mã lỗi AUTHZ_DENIED khi AP Clerk gọi endpoint approve.
- Một lần gửi lại cùng business key và payload trả lại cùng target document ID SO-8101.
- Tổng open AR theo từng BP bằng source snapshot tại cutoff, variance bằng 0.
- Báo cáo hiển thị data-as-of timestamp và không lấy dữ liệu sau cutoff.

### 1.2. Actual result phải phản ánh điều quan sát

Actual result không phải diễn giải ý định hoặc kỳ vọng của người chạy. Ghi điều đã xảy ra:

- Trạng thái trước và sau thao tác.
- Giá trị thực tế, đơn vị và currency.
- Mã chứng từ, mã thông điệp, correlation ID.
- Thời điểm và timezone.
- User/role/service account thực hiện.
- Thông báo, HTTP status, error code hoặc log.
- Bằng chứng đã có side effect hay chưa.
- Chênh lệch so với expected result.

Nếu chưa thể xác định hệ thống đích đã commit hay chưa, actual result phải ghi UNKNOWN/INCONCLUSIVE, không tự ghi “failed” chỉ vì timeout.

## 2. Nguyên tắc viết expected result có thể kiểm chứng

Expected result nên được phân rã thành các assertion độc lập. Mỗi assertion nêu một điều kiện có thể quan sát hoặc đo.

### 2.1. Cấu trúc một assertion

Một assertion hữu ích có thể gồm:

- Đối tượng: chứng từ, dòng, user, interface message, báo cáo hoặc tài khoản.
- Thuộc tính: trạng thái, giá trị, quyền, số lượng, thời gian hoặc liên kết.
- Điều kiện: khi nào, với dữ liệu nào và phạm vi nào.
- Giá trị mong đợi hoặc quy tắc so sánh.
- Nguồn xác minh: UI, API, log, database view, ledger hoặc báo cáo độc lập.

Ví dụ:

| Thành phần | Expected assertion |
|---|---|
| Đối tượng | Invoice INV-104 |
| Thuộc tính | Workflow status |
| Điều kiện | PO có nhưng chưa có goods receipt |
| Giá trị | HOLD |
| Reason | MISSING_RECEIPT |
| Side effect | Không có AP posting |
| Nguồn xác minh | Invoice detail, workflow history và AP ledger |

### 2.2. Bao phủ cả kết quả và side effect

Một thao tác có thể trả thông báo lỗi nhưng vẫn ghi dữ liệu một phần. Vì vậy, expected result cần nêu cả:
- Phản hồi hoặc trạng thái hiển thị.
- Dữ liệu được tạo/cập nhật.
- Dữ liệu không được phép thay đổi.
- Giao dịch downstream có được kích hoạt không.
- Audit log cần ghi gì.
- Thông báo có được gửi tới đúng đối tượng không.

Ví dụ, khi user không có quyền duyệt invoice:
- API phải từ chối.
- Invoice giữ nguyên trạng thái.
- Không có posting document.
- Audit log ghi user, action, object và denial reason.
- Không tạo notification “đã duyệt”.

### 2.3. Định lượng tolerance và rounding

Nếu có dung sai, phải nêu:
- Giá trị chuẩn.
- Đơn vị và currency.
- Công thức variance.
- Mức tolerance.
- Cách làm tròn.
- Phạm vi áp dụng.
- Người phê duyệt rule.

Ví dụ, nếu giá trị được chấp nhận trong tolerance ±1.000 VND thì ghi rõ variance = actual − expected và điều kiện PASS khi trị tuyệt đối variance không vượt 1.000 VND. Không dùng “sai số nhỏ” hoặc “gần đúng”.

Với kiểm soát trọng yếu như khóa đối tác, số lượng tồn hoặc số dư open item trong một bài migration, tolerance có thể bằng 0. Không áp dụng tolerance chung cho mọi trường dữ liệu.

### 2.4. Expected result cho bất đồng bộ

Với interface, workflow và batch, không phải kết quả nào cũng xuất hiện ngay. Expected result cần nêu:
- Trigger và thời điểm bắt đầu đo.
- Thời hạn chờ theo SLA.
- Trạng thái trung gian được phép.
- Điều kiện trạng thái cuối.
- Cách xử lý nếu quá thời hạn.
- Nguồn xác minh trạng thái đích.

Ví dụ: sau khi gửi message, middleware phải ghi nhận message trong durable queue trong 5 giây; business response có thể tới trong 30 giây. Nếu quá 30 giây chưa có kết quả, request chuyển UNKNOWN và vào reconciliation queue; không tự tạo request mới.

## 3. Expected result theo loại kiểm thử

| Loại kiểm thử | Expected result cần mô tả |
|---|---|
| Functional | Giá trị, trạng thái và hành vi nghiệp vụ đúng |
| Workflow | Người duyệt, thứ tự, điều kiện, trạng thái và audit đúng |
| Integration | Message, mapping, response, retry và target record đúng |
| Data migration | Count, key, amount, quantity, relationship và reconciliation đúng |
| Security/SoD | Hành động được phép/bị chặn, không side effect và có audit |
| Reporting | Công thức, grain, filter, timestamp, drill-down và reconciliation đúng |
| Performance | Ngưỡng đo, tải, percentile, thời gian và môi trường cụ thể |
| Recovery | RTO/RPO, tính đầy đủ dữ liệu và khả năng tiếp tục được chứng minh |
| Compliance | Mẫu/phiên bản, kỳ, phê duyệt và trạng thái phát hành đúng |
| Usability | Người dùng hoàn thành tác vụ với tiêu chí quan sát được |

Expected result phải phù hợp với requirement và acceptance criteria đã duyệt. Tester không tự tạo quy tắc nghiệp vụ mới trong lúc thực thi.

## 4. Actual result: ghi điều đã xảy ra

Actual result cần đủ cụ thể để người khác có thể đánh giá mà không phải hỏi lại tester.

### 4.1. Thành phần tối thiểu

- Execution ID và Test Case ID/version.
- Ngày giờ bắt đầu/kết thúc, timezone.
- Environment, build/release và cấu hình.
- Test data ID, source reference và trạng thái dữ liệu trước test.
- User/role/service account và phạm vi tổ chức.
- Step đã thực hiện.
- Actual value/state/message.
- Side effect quan sát được.
- Evidence ID và vị trí lưu.
- Execution status.
- Tester/reviewer.
- Defect ID nếu có.

### 4.2. Cách ghi tốt và chưa tốt

| Chưa tốt | Tốt hơn |
|---|---|
| Pass, chạy bình thường | INV-104 chuyển sang HOLD, reason MISSING_RECEIPT; không có AP document trong ledger sau refresh lúc 10:14 ICT |
| API lỗi | POST /invoice/104/approve trả HTTP 403, code AUTHZ_DENIED, correlation ID COR-771; invoice vẫn ở trạng thái SUBMITTED |
| Báo cáo đúng | Tổng AR của BP-A là 80.000.000 VND, khớp source snapshot; variance 0; data-as-of 30/09/2026 20:00 ICT |
| Không có duplicate | Hai message ID khác nhau cùng business key; SAP chỉ có một SO-8101; message thứ hai nhận lại document ID SO-8101 |
| Không truy cập được | User U-AP-01, role AP_CLERK, legal entity VN01 gọi API approve; server trả 403; không đổi workflow status |

### 4.3. Khi không thể quan sát trực tiếp

Nếu tester không có quyền xem database hoặc log đích:
- Ghi rõ nguồn evidence bị giới hạn.
- Dùng API read-back hoặc báo cáo có thẩm quyền nếu được duyệt.
- Nhờ owner độc lập trích xuất bằng chứng theo quy trình.
- Không tự tuyên bố “không có record” khi thực tế chỉ là không nhìn thấy.
- Ghi trạng thái Blocked hoặc Inconclusive nếu chưa đủ bằng chứng.

Không yêu cầu cấp quyền production rộng chỉ để hoàn thành test. Cần dùng quyền test phù hợp hoặc người có thẩm quyền xác nhận bằng chứng.

## 5. Bằng chứng là gì và cần chứng minh điều gì?

Evidence là thông tin có thể kiểm tra được, gắn với một execution và hỗ trợ kết luận actual result. Evidence có thể là:
- Ảnh chụp màn hình hoặc video ngắn.
- API request/response đã loại bỏ secret.
- Log ứng dụng, middleware, workflow hoặc batch.
- Kết quả truy vấn read-only được phê duyệt.
- Báo cáo đối soát.
- Chứng từ ERP và lịch sử thay đổi.
- Audit trail.
- File export, checksum hoặc manifest.
- Kết quả đo hiệu năng.
- Biên bản review và sign-off.

Một evidence có thể chứng minh một hoặc nhiều assertion. Nhưng phải chỉ rõ phần nào hỗ trợ assertion nào. Đính kèm nhiều ảnh không làm bằng chứng tự động mạnh hơn nếu ảnh không có ngữ cảnh hoặc không chứng minh kết quả.

### 5.1. Tiêu chuẩn chất lượng evidence

Evidence tốt cần có các đặc điểm:

1. **Relevant:** liên quan trực tiếp tới assertion.
2. **Authentic:** có nguồn gốc và người/hệ thống tạo rõ.
3. **Complete:** đủ thông tin để hiểu điều kiện và kết quả.
4. **Accurate:** thể hiện đúng giá trị, trạng thái và thời điểm.
5. **Traceable:** nối được tới requirement, test case, execution và đối tượng.
6. **Reproducible:** người khác có thể tái hiện hoặc kiểm tra lại.
7. **Timely:** được thu ở thời điểm phù hợp, không phải ảnh chụp sau khi dữ liệu đã thay đổi mà không có lịch sử.
8. **Protected:** không lộ bí mật hoặc dữ liệu ngoài quyền.
9. **Integrity-preserved:** có cơ chế phát hiện sửa đổi ngoài kiểm soát khi cần.

### 5.2. Bằng chứng trực tiếp và gián tiếp

- Bằng chứng trực tiếp: chứng từ đích, trạng thái workflow, response API, audit event, số dư ledger.
- Bằng chứng gián tiếp: email thông báo, ảnh màn hình tổng quan, lời xác nhận miệng, báo cáo đã được tổng hợp từ nhiều nguồn.

Bằng chứng gián tiếp có thể hữu ích nhưng không nên thay thế nguồn có thẩm quyền cho kết luận trọng yếu. Ví dụ email “đơn đã tạo” không mạnh bằng việc đọc lại SO number, partner, line items và trạng thái tại ERP.

### 5.3. Một ảnh chụp màn hình có thể không đủ

Ảnh màn hình cần cho thấy:
- Tên ứng dụng/môi trường nếu phù hợp.
- Mã chứng từ hoặc đối tượng.
- Trạng thái và trường cần chứng minh.
- Thời điểm hoặc dấu thời gian có thể liên kết.
- User/test context nếu cần.
- Bộ lọc hoặc điều kiện tìm kiếm nếu ảnh là kết quả truy vấn.

Ảnh không chứng minh được những gì nằm ngoài khung hình. Ví dụ, màn hình hiển thị “Payment released” chưa chứng minh ngân hàng đã nhận tiền hoặc sổ ngân hàng đã đối chiếu. Cần thêm bằng chứng từ payment file/status hoặc bank statement theo phạm vi test.

## 6. Chọn evidence theo loại hệ thống và yêu cầu

### 6.1. UI evidence

Dùng khi cần chứng minh:
- Giao diện hiển thị trạng thái và giá trị.
- Người dùng nhìn thấy đúng chức năng theo role.
- Bộ lọc, drill-down và validation hoạt động.
- Thông báo lỗi được trình bày đúng.

Nên lưu ảnh toàn màn hình hoặc vùng đủ ngữ cảnh; ghi execution ID và thời điểm trong evidence index. Không chụp màn hình có token, mật khẩu, thông tin cá nhân không cần thiết hoặc dữ liệu production ngoài scope.

### 6.2. API evidence

Dùng khi cần chứng minh:
- Request schema và field.
- Authentication/authorization.
- HTTP status và business error code.
- Correlation/message ID.
- Response payload đã mask.
- Side effect ở đích bằng read-back.

Lưu method, endpoint alias, thời điểm, request ID, status, response code và phiên bản contract. Không lưu access token, client secret, private key, password hoặc header nhạy cảm.

### 6.3. Database/query evidence

Dùng khi cần xác minh:
- Record tồn tại hoặc không tồn tại.
- Quan hệ header-line.
- Giá trị lưu trữ và trạng thái.
- Số lượng, tổng tiền, duplicate.
- Mapping và reconciliation.

Ưu tiên view hoặc truy vấn read-only được phê duyệt. Evidence cần có query ID/version, tham số, thời điểm, số dòng trả về và kết quả đã mask. Không ghi dữ liệu trực tiếp vào database để tạo điều kiện test nếu test plan yêu cầu thao tác qua ứng dụng; việc bypass có thể bỏ qua validation và audit.

### 6.4. Integration/middleware evidence

Lưu:
- Sender request/message ID.
- Business key và correlation ID.
- Mapping version.
- Thời điểm nhận, chuyển tiếp và phản hồi.
- Queue state, retry count và dead-letter nếu có.
- Target request/response reference.
- Target document ID.
- Kết quả reconciliation giữa sender, middleware và target.

Log middleware chỉ chứng minh middleware đã xử lý bước nào. Muốn kết luận đích đã commit cần bằng chứng từ hệ thống đích hoặc nguồn read-back có thẩm quyền.

### 6.5. Workflow/audit evidence

Lưu:
- Người tạo, người duyệt, người thực hiện.
- Vai trò và phạm vi tổ chức.
- Trạng thái trước/sau.
- Thời điểm và timezone.
- Approval rule/version.
- Lý do từ chối hoặc hold.
- Lịch sử thay đổi và actor.

Đối với SoD, cần chứng minh cùng một user có/không có quyền hiệu lực và hành động thực tế bị chặn/cho phép đúng policy. Chỉ ảnh chụp role assignment chưa chứng minh API hoặc workflow đã thực thi kiểm soát.

### 6.6. Reporting evidence

Cần có:
- Report ID/version.
- Filter, parameter và thời điểm data-as-of.
- Số liệu hiển thị.
- Nguồn đối chiếu độc lập.
- Công thức/KPI version.
- User/role và phạm vi row/field.
- Export result nếu có.
- Kết quả drill-down và reconciliation.

### 6.7. Finance/migration evidence

Cần lưu:
- Cutoff timestamp và timezone.
- Snapshot/source extract reference.
- Mapping version.
- Source key/target key.
- Count, amount, quantity và currency.
- Variance theo từng đối tượng.
- Subledger/GL reconciliation.
- Run/batch/attempt ID.
- Người trích xuất, người kiểm tra và người ký.

Tổng Nợ bằng tổng Có chưa đủ để chứng minh từng khoản AR/AP, tồn kho hoặc tài sản đúng. Evidence cần hỗ trợ đối soát theo đối tác, chứng từ, kho, tài khoản và pháp nhân.

### 6.8. Performance/NFR evidence

Lưu:
- Build và environment.
- Workload profile, số người dùng/request và dữ liệu.
- Warm-up và thời lượng đo.
- P50/P95/P99, throughput, error rate.
- CPU/memory/queue depth nếu cần.
- Ngưỡng được phê duyệt.
- Công cụ và version.
- Kết luận theo đúng điều kiện tải.

Không báo P95 đạt nếu chỉ đo vài request hoặc bỏ các timeout khỏi mẫu số. Ghi rõ thời gian đo và giới hạn của môi trường.

## 7. Execution record: hồ sơ một lần chạy

Một execution record nên có đủ thông tin để tái lập kết quả.

### 7.1. Trường tối thiểu

| Nhóm | Trường |
|---|---|
| Identity | Execution ID, Test Case ID/version, Requirement/AC ID |
| Scope | Process, module, test level, priority/risk |
| Environment | SIT/UAT, build, release, transport/config version |
| Data | Test data ID, source reference, setup/reset state |
| Identity/access | Tester, user/role/service account, organization scope |
| Timing | Start/end timestamp, timezone |
| Steps | Step number, action, expected, actual |
| Result | Pass/Fail/Blocked/Not Run/Inconclusive |
| Evidence | Evidence ID, file/reference, assertion supported |
| Defect | Defect ID, severity, status, retest link |
| Review | Reviewer, review date, sign-off/disposition |

### 7.2. Mẫu execution record

~~~yaml
execution_id: RUN-SIT-042
test_case_id: TC-P2P-021
test_case_version: 3
requirement_ids:
  - REQ-P2P-012
acceptance_criteria:
  - AC-01
  - AC-02
environment: SIT
build: ERP-1.8.0
configuration_version: CFG-2026-12-05
test_data_id: DATA-P2P-INV-104
tester: U-TEST-AP-01
test_role: AP_CLERK
legal_entity: VN01
started_at: 2026-12-15T09:00:00+07:00
ended_at: 2026-12-15T09:06:30+07:00
steps:
  - step: 1
    action: Submit invoice INV-104 with PO but no goods receipt
    expected: HOLD with reason MISSING_RECEIPT; no AP posting
    actual: HOLD; reason MISSING_RECEIPT; no AP document found in approved ledger view
    evidence:
      - EVD-042-01
      - EVD-042-02
result: PASS
defect_ids: []
reviewer: QA-LEAD-01
review_status: REVIEWED
~~~

Đây là ví dụ minh họa cấu trúc. Tên trường, định dạng timestamp và trạng thái phải được chuẩn hóa theo công cụ quản lý test của dự án. Không đưa credential hoặc dữ liệu nhạy cảm vào record.

### 7.3. Một test case, nhiều executions

Ví dụ TC-INT-014 có thể được chạy:
- Trên SIT build 1.8 với payload mẫu.
- Trên SIT build 1.9 sau khi sửa retry.
- Trên UAT với partner simulator.
- Trong regression sau transport.

Mỗi lần có execution ID riêng, evidence riêng và kết quả riêng. Báo cáo cần cho biết phiên bản nào đang được nghiệm thu. Không lấy Pass ở SIT build 1.8 làm bằng chứng cho UAT build 1.9 nếu chưa có cơ sở tương đương và phê duyệt.

## 8. Quy tắc trạng thái kết quả

Dự án cần thống nhất trạng thái trước khi chạy để không diễn giải khác nhau giữa nhóm.

| Status | Khi dùng | Điều kiện |
|---|---|---|
| NOT RUN | Chưa bắt đầu | Không có execution |
| READY | Đủ điều kiện chạy | Environment/data/dependency sẵn sàng |
| IN PROGRESS | Đang chạy | Execution chưa kết thúc |
| PASS | Tất cả assertion bắt buộc đạt | Có actual và evidence đủ |
| FAIL | Ít nhất một assertion bắt buộc không đạt | Có actual, evidence và defect/disposition |
| BLOCKED | Không thể chạy do dependency/điều kiện ngoài test | Ghi blocker, owner và kế hoạch |
| INCONCLUSIVE | Đã chạy nhưng không đủ bằng chứng kết luận | Ghi phần chưa xác định và cách xác minh |
| PARTIAL | Một phần kết quả đạt, một phần chưa đạt/đang chờ theo hợp đồng | Chỉ dùng nếu test design cho phép kết quả partial |
| NOT APPLICABLE | Không thuộc phạm vi đã duyệt | Có lý do và người phê duyệt |

### 8.1. PASS

Chỉ dùng PASS khi:
- Tất cả assertion bắt buộc đạt.
- Actual result được ghi.
- Evidence đủ và liên kết đúng.
- Không có side effect ngoài expected.
- Môi trường và dữ liệu đúng.
- Không còn trạng thái chưa xác định ảnh hưởng kết luận.

### 8.2. FAIL

Dùng FAIL khi actual khác expected ở ít nhất một điều kiện bắt buộc. Tạo hoặc liên kết defect theo quy trình. Không hạ FAIL thành PASS chỉ vì người dùng nói “chấp nhận được”; cần disposition và phê duyệt theo severity/risk.

### 8.3. BLOCKED và INCONCLUSIVE

BLOCKED nghĩa là chưa thực hiện được test vì dependency chưa sẵn sàng. INCONCLUSIVE nghĩa là đã thực hiện một phần hoặc có dữ liệu quan sát nhưng chưa thể kết luận, ví dụ timeout sau khi gửi lệnh và chưa xác minh được target commit.

Hai trạng thái này không được tính là PASS. Chúng cần owner và kế hoạch xử lý rõ.

### 8.4. NOT APPLICABLE

Không dùng N/A để che test chưa kịp chạy. Cần có:
- Lý do requirement/test không áp dụng.
- Phạm vi bị loại.
- Người phê duyệt.
- Tác động tới coverage và sign-off.

## 9. Liên kết evidence với requirement và acceptance criteria

Evidence cần truy vết hai chiều.

### 9.1. Từ requirement tới evidence

Với mỗi requirement:
1. Xác định acceptance criteria.
2. Gắn test condition và test case.
3. Chọn execution cần thiết.
4. Gắn từng assertion với evidence ID.
5. Xác định defect và retest nếu có.
6. Lấy sign-off từ owner.

### 9.2. Từ evidence về requirement

Mỗi evidence nên trả lời:
- Được thu cho test case nào?
- Execution nào?
- Assertion nào?
- Requirement/AC nào?
- Môi trường/build nào?
- Ai thu và khi nào?
- Có defect hoặc retest liên quan không?

Một ảnh không có execution ID, test case ID hoặc context sẽ khó sử dụng sau vài tháng. Không đặt tên file chỉ là screenshot1.png hoặc final-final.png.

### 9.3. Evidence index

Có thể duy trì một chỉ mục:

| Evidence ID | Execution | Assertion | Loại | Tham chiếu | Người thu |
|---|---|---|---|---|---|
| EVD-042-01 | RUN-SIT-042 | Invoice status = HOLD | UI | Repo evidence path | Tester |
| EVD-042-02 | RUN-SIT-042 | No AP posting | Ledger query | Query output reference | Finance QA |
| EVD-042-03 | RUN-SIT-043 | API approve denied | API | Sanitized response | Security QA |

Index giúp tìm evidence mà không cần mở mọi tệp. Nếu tệp di chuyển, cập nhật tham chiếu theo quy trình; không đổi Evidence ID.

## 10. Tính toàn vẹn, lưu trữ và bảo vệ bằng chứng

Bằng chứng kiểm thử có thể chứa thông tin thương mại, tài chính, dữ liệu cá nhân và thông tin bảo mật. Việc thu thập phải theo nguyên tắc cần thiết và đúng quyền.

### 10.1. Quy tắc bảo vệ

- Dùng dữ liệu giả lập hoặc đã mask khi có thể.
- Không lưu password, token, secret, private key hoặc session cookie.
- Che số tài khoản ngân hàng, thông tin cá nhân và dữ liệu lương không cần thiết.
- Hạn chế quyền đọc evidence theo project/team/role.
- Dùng kho lưu trữ được phê duyệt, có audit và backup.
- Không chia sẻ file qua thư mục cá nhân hoặc kênh không được phép.
- Ghi retention và quy tắc hủy theo policy.
- Tách evidence có dữ liệu nhạy cảm khỏi báo cáo tổng hợp cho người xem rộng.

### 10.2. Tính toàn vẹn

Với evidence trọng yếu, có thể dùng:
- Checksum/hash của tệp.
- Kho lưu trữ versioned hoặc immutable theo policy.
- Audit log ai tạo, đọc, sửa, tải xuống.
- Metadata thời gian và nguồn.
- Quy trình phê duyệt khi thay thế hoặc bổ sung.
- Manifest liệt kê các tệp của một execution.

Hash giúp phát hiện tệp thay đổi so với giá trị đã ghi nhận; nó không tự chứng minh nội dung ban đầu là đúng. Nguồn, người tạo và quy trình thu thập vẫn cần được xác định.

### 10.3. Quy ước đặt tên

Một quy ước tham khảo:

~~~text
<ExecutionID>_<TestCaseID>_<EvidenceSeq>_<EvidenceType>_<YYYYMMDDThhmmss+TZ>.<ext>
RUN-SIT-042_TC-P2P-021_01_UI_20261215T090300+0700.png
RUN-SIT-042_TC-P2P-021_02_LEDGER_20261215T090500+0700.csv
~~~

Tên file cần ổn định và không chứa tên cá nhân, số tài khoản hoặc nội dung nhạy cảm. Có thể lưu user ID trong metadata được bảo vệ thay vì tên người trong filename.

## 11. Thu thập bằng chứng theo thời điểm

### 11.1. Trước khi chạy

Ghi:
- Test case/version và requirement.
- Environment/build/configuration.
- Test data và trạng thái ban đầu.
- User/role và scope.
- Dependency và service health.
- Expected result và evidence plan.

Nếu dữ liệu ban đầu sai hoặc môi trường không đúng, execution có thể không hợp lệ.

### 11.2. Trong khi chạy

Ghi:
- Bước thực hiện.
- Timestamp và timezone.
- Input/reference ID.
- Response/status.
- Ảnh hoặc log tại thời điểm quan trọng.
- Thay đổi trạng thái và side effect.
- Các thao tác ngoài kế hoạch nếu có.

Không chỉ chụp màn hình cuối nếu cần chứng minh thứ tự phê duyệt hoặc trạng thái trước/sau.

### 11.3. Sau khi chạy

Ghi:
- Actual result cho từng assertion.
- Evidence ID và nguồn.
- Kết quả đối chiếu độc lập.
- Execution status.
- Defect hoặc blocker.
- Người review và thời điểm.
- Cần retest/regression gì.
- Kết luận có giới hạn nào.

Với xử lý bất đồng bộ, có thể cần thu evidence nhiều thời điểm: request sent, target commit, response returned, downstream update. Gắn các mốc bằng correlation ID.

## 12. Xử lý actual khác expected

Khi phát hiện sai lệch:
1. Dừng thao tác có thể làm mất trạng thái lỗi nếu cần giữ bằng chứng.
2. Ghi actual result và điều kiện tái hiện.
3. Lưu evidence trước khi reset hoặc sửa dữ liệu.
4. Xác định assertion không đạt.
5. Tạo defect và severity.
6. Đánh giá phạm vi ảnh hưởng.
7. Không sửa trực tiếp evidence cũ; bổ sung evidence mới sau fix.
8. Chạy retest và regression.
9. Liên kết execution mới với defect.
10. Chỉ đóng defect khi có kết quả retest và reviewer theo policy.

### 12.1. Không sửa actual để khớp expected

Nếu actual là 79.500.000 nhưng expected là 80.000.000, không sửa file kết quả thành 80.000.000. Ghi 79.500.000, variance -500.000, evidence nguồn và defect. Nếu expected bị xác định sai, cập nhật requirement/acceptance criteria qua change control và chạy lại; không âm thầm thay expected trong execution đã hoàn tất.

### 12.2. Retest không xóa lịch sử

Sau khi fix:
- Giữ execution FAIL ban đầu.
- Tạo execution retest mới.
- Ghi build/fix version.
- Dùng dữ liệu tương đương hoặc reset đúng quy trình.
- Lưu evidence mới.
- Liên kết defect với cả lần fail và lần pass.
- Chạy regression liên quan.

Báo cáo nên cho thấy “Fail → Fix → Retest Pass”, không chỉ trạng thái cuối Pass.

## 13. Bằng chứng cho quy trình P2P

Tình huống ví dụ:
- PO-1001 có một dòng M1, 10 EA, đơn giá 100.000 VND.
- GR-1001 xác nhận đã nhận 8 EA.
- INV-1001 yêu cầu thanh toán 10 EA.
- Chính sách matching không cho phép vượt lượng đã nhận trong kịch bản này.

Expected result:
- Invoice không được post.
- Invoice ở trạng thái Hold.
- Reason code là QTY_MISMATCH.
- Không tạo AP open item cho phần bị hold theo rule của test.
- Audit ghi người nhập, thời điểm và lý do.
- Worklist hiển thị owner xử lý.

Actual result cần ghi:
- Trạng thái invoice.
- Số lượng PO, GR và invoice.
- Mã reason thực tế.
- Có hay không AP document.
- Mã chứng từ nếu có.
- Thời điểm kiểm tra và nguồn evidence.

Evidence:
- PO/GR/Invoice detail.
- Matching result.
- Workflow history.
- AP ledger query/report.
- Audit log.
- Ảnh worklist có owner.

Không kết luận PASS chỉ vì màn hình hiện cảnh báo mismatch; phải xác minh không có side effect ghi nhận AP ngoài expected.

## 14. Bằng chứng cho tích hợp và idempotency

Tình huống:
- Đối tác gửi PO-4711 với business key đã xác định.
- SAP tạo SO-8101.
- Phản hồi bị mất.
- Đối tác gửi lại cùng business key và payload bằng message ID mới.

Expected:
- Một SO-8101 duy nhất.
- Lần gửi lại trả lại target document ID SO-8101.
- Không tạo đơn thứ hai hoặc dòng trùng.
- Hai message ID cùng liên kết về một correlation/business key logic.
- Log ghi rõ kết quả deduplicate.

Actual/evidence cần có:
- Sender log với request ID, business key và timestamp.
- Middleware log với mapping version, retry count, idempotency state.
- SAP read-back có SO-8101, partner, sales org, line, quantity, amount và status.
- Response thứ hai có SO-8101.
- Query/report kiểm tra không có target document thứ hai cùng business key.

Nếu chỉ có middleware log “success” mà không có SAP read-back, bằng chứng chưa đủ để chứng minh đích chỉ tạo một đơn.

## 15. Bằng chứng cho quyền và SoD

Tình huống:
- User AP-CLERK-01 có role AP_CLERK.
- User nhập invoice INV-100.
- Chính sách cấm người nhập tự duyệt cùng invoice.

Expected:
- UI không cho phép approve hoặc hành động bị từ chối khi submit.
- API approve trả lỗi authorization theo contract.
- Invoice không chuyển sang Approved/Posted.
- Không tạo AP posting.
- Audit ghi user, action, object và denial.

Actual/evidence:
- Effective role extract và legal entity scope.
- UI state.
- API request/response đã mask.
- Invoice status read-back.
- AP ledger check.
- Security/audit log.

Nếu UI ẩn nút nhưng API vẫn cho phép duyệt, test phải FAIL. Không dùng screenshot UI làm bằng chứng duy nhất cho kiểm soát server-side.

## 16. Bằng chứng cho migration và reconciliation

Tình huống:
- Source AR của BP-A là 80 triệu.
- Target AR của BP-A sau migration là 50 triệu.
- Source AR của BP-B là 50 triệu.
- Target AR của BP-B là 80 triệu.
- Tổng AR nguồn và đích đều là 130 triệu.

Expected:
- BP-A variance = 0.
- BP-B variance = 0.
- Source key và target BP đúng.
- Tổng AR 130 triệu.
- Không mất hoặc duplicate open item.

Actual:
- BP-A variance = -30 triệu.
- BP-B variance = +30 triệu.
- Total variance = 0.

Kết quả là FAIL dù tổng AR vẫn khớp. Evidence cần gồm source snapshot, crosswalk, target open-item extract, mapping version, run/batch log và variance report theo từng BP. Một trial balance cân không thay thế đối soát record/partner-level.

## 17. Bằng chứng cho báo cáo và KPI

Tình huống:
- Báo cáo AR Aging tại cutoff 30/09/2026.
- AR-01/BP-A còn 80 triệu, due 25/09.
- AR-02/BP-B còn 50 triệu, due 12/10.

Expected:
- BP-A: 5 ngày quá hạn tại cutoff.
- BP-B: chưa đến hạn, còn 12 ngày.
- Tổng AR 130 triệu.
- Báo cáo hiển thị cutoff, timezone, data-as-of và currency.
- Người dùng chỉ xem pháp nhân được cấp.

Evidence:
- Report ID/version và filter.
- Data-as-of timestamp.
- Hai dòng open item chi tiết.
- KPI formula/aging policy version.
- Source open-item extract.
- Subledger/GL reconciliation.
- Security test user và row-level result.

Nếu một khoản thiếu due date, phải hiển thị “chưa xác định” theo rule, không tự gán vào bucket chưa đến hạn.

## 18. Bằng chứng cho hiệu năng và yêu cầu phi chức năng

Tình huống ví dụ: báo cáo vận hành cần P95 không quá 5 giây với 100 người dùng đồng thời trên bộ dữ liệu đại diện.

Evidence cần:
- NFR ID và ngưỡng được duyệt.
- Environment/build.
- Dataset size và phân bố dữ liệu.
- Workload/concurrency profile.
- Thời gian warm-up và đo.
- P50/P95/P99.
- Error/timeout rate.
- Resource/queue metrics nếu cần.
- Tool/version và raw result.
- So sánh actual với threshold.

Nếu chạy 10 request đơn lẻ và thấy tất cả dưới 5 giây, không thể kết luận đạt yêu cầu 100 concurrent users. Điều kiện đo phải tương ứng với expected.

## 19. Review evidence và xác nhận độc lập

Reviewer không chỉ kiểm tra có tệp đính kèm hay chưa. Cần xác minh:
- Evidence thuộc đúng execution và đúng build.
- Timestamp và timezone hợp lý.
- Test data/đối tượng khớp test case.
- Expected và actual được ghi riêng.
- Assertion có nguồn chứng minh.
- Evidence đủ để đánh giá side effect.
- Không có dữ liệu nhạy cảm không cần thiết.
- File mở được và nội dung không bị cắt.
- Defect/retest được liên kết.
- Kết luận không vượt quá điều evidence chứng minh.

Đối với test tài chính, migration, quyền và kiểm soát trọng yếu, nên có reviewer độc lập hoặc owner nghiệp vụ xác nhận. Người chạy test không tự thay thế chữ ký domain owner nếu quy trình yêu cầu.

## 20. Báo cáo kết quả thực thi

Báo cáo execution nên tóm tắt:
- Phạm vi requirement/test case.
- Environment/build/data set.
- Tổng planned, executed, pass, fail, blocked, inconclusive, not run.
- Defect theo severity và trạng thái.
- Requirement/AC chưa có evidence.
- Kết quả reconciliation/security/control.
- Ngoại lệ và người chấp nhận.
- Hạn chế và giả định.
- Kết luận và đề xuất bước tiếp theo.
- Người lập, reviewer và sign-off.

### 20.1. Không trộn các tỷ lệ

Ví dụ 100 test case dự kiến:
- 70 Pass.
- 10 Fail.
- 5 Blocked.
- 15 Not Run.

Execution coverage nếu tính Pass + Fail là 80/100 = 80%.
Attempt coverage nếu tính Pass + Fail + Blocked là 85/100 = 85%.
Pass rate trên Pass + Fail là 70/80 = 87,5%.

Báo cáo phải trình bày đủ các trạng thái. Không gọi 87,5% là execution coverage hoặc bỏ Blocked/Not Run mà không giải thích.

### 20.2. Kết luận có giới hạn

Một kết luận tốt nêu rõ:
- Điều gì đã được chứng minh.
- Trên môi trường/build nào.
- Với bộ dữ liệu và phạm vi nào.
- Điều gì chưa được test hoặc chưa đủ evidence.
- Ngoại lệ còn mở.
- Ai chấp nhận rủi ro và trong thời hạn nào.

Không khái quát “hệ thống ERP đã hoạt động tốt” từ một bộ test nhỏ hoặc một module riêng lẻ.

## 21. Bài tập thực hành: ghi execution và đánh giá evidence

### Đề bài

Công ty Minh Phát kiểm thử quy trình P2P trong SIT.

Dữ liệu:
- PO-1001: 10 EA × 100.000 VND.
- GR-1001: đã nhận 8 EA.
- INV-1001: nhà cung cấp yêu cầu thanh toán 10 EA.
- Rule matching: không cho post invoice vượt lượng đã nhận trong kịch bản này.
- User U-AP-01 có role AP_CLERK.
- User này nhập invoice INV-1001.
- Chính sách cấm maker tự approve invoice.

Kết quả quan sát:
- UI hiện trạng thái HOLD và reason QTY_MISMATCH.
- API approve trả HTTP 403, code AUTHZ_DENIED.
- Workflow history ghi U-AP-01 thử approve lúc 10:12 ICT.
- Ledger read-only view không tìm thấy AP posting cho INV-1001 sau refresh lúc 10:15 ICT.
- Ảnh chụp UI không hiển thị environment hoặc mã build.
- Tester chỉ ghi “PASS, hệ thống đúng”.

**Yêu cầu:**

1. Viết ít nhất năm expected assertions.
2. Viết actual result cho từng assertion từ dữ kiện quan sát.
3. Đánh giá execution có thể PASS ngay không.
4. Liệt kê evidence đang có và evidence cần bổ sung.
5. Viết một execution record tối thiểu.
6. Xác định có cần defect hay không.
7. Nêu cách khắc phục thiếu context của screenshot.
8. Xác định ai cần review và sign-off.

### Tự đối chiếu

Expected assertions:
1. INV-1001 ở trạng thái HOLD.
2. Reason code QTY_MISMATCH.
3. Không có AP posting.
4. U-AP-01 không thể approve invoice do mình nhập.
5. API trả HTTP 403/AUTHZ_DENIED.
6. Audit ghi actor, action, object và timestamp.
7. Báo cáo/worklist thể hiện owner xử lý nếu requirement quy định.

Actual:
- Assertion 1: UI cho thấy HOLD.
- Assertion 2: UI cho thấy QTY_MISMATCH.
- Assertion 3: read-only ledger view không tìm thấy AP posting sau refresh 10:15 ICT; cần ghi rõ phạm vi truy vấn và nguồn.
- Assertion 4/5: API từ chối 403/AUTHZ_DENIED; workflow history ghi lần thử của U-AP-01.
- Assertion 6: có workflow history, nhưng cần xác minh đủ actor/action/object/time và audit source có thẩm quyền.
- Assertion 7: dữ kiện chưa cung cấp, chưa kết luận.

Không nên kết luận PASS toàn bộ nếu chưa biết build/environment và chưa kiểm tra đầy đủ audit/worklist assertion. Nếu execution record thiếu môi trường/build, có thể coi evidence incomplete hoặc execution invalid theo test governance; bổ sung metadata từ test tool/log có thẩm quyền trước khi sign-off. Không tự suy đoán.

Evidence có:
- UI trạng thái HOLD và reason.
- API response 403.
- Workflow history.
- Read-only ledger query kết quả không có AP posting.

Cần bổ sung:
- Environment/build/configuration version.
- Test data ID và setup evidence.
- Screenshot có context hoặc metadata liên kết execution.
- Query ID, filter, thời điểm và phạm vi ledger.
- Audit log đầy đủ.
- Role extract/effective access nếu test yêu cầu chứng minh role.
- Evidence worklist owner nếu nằm trong AC.

Execution record nên có RUN ID, TC ID, requirement/AC, user/role, legal entity, environment/build, thời gian, expected/actual từng step, evidence ID, status và reviewer. Nếu tất cả assertion bắt buộc sau khi bổ sung bằng chứng đều đạt thì PASS; nếu thiếu evidence chưa thể kết luận thì INCONCLUSIVE/Blocked theo nguyên nhân. Chỉ tạo defect nếu actual khác expected; thiếu metadata/evidence có thể là test process issue hoặc execution invalid, không mặc định là product defect.

Reviewer là QA Lead cho tính đầy đủ execution/evidence, AP Process Owner/Finance cho nghiệp vụ matching và trạng thái AP, Security/Access Owner cho kiểm soát quyền. Người có thẩm quyền ký theo acceptance plan.

## 22. Checklist nghiệm thu execution và evidence

1. **Traceability:** execution nối được tới test case, requirement và acceptance criteria?
2. **Version:** test case version, build, configuration và environment đã ghi?
3. **Data:** test data ID, setup và trạng thái ban đầu rõ?
4. **Identity:** tester, role/service account và phạm vi tổ chức được ghi?
5. **Expected:** mỗi assertion đo được, có tolerance và nguồn xác minh?
6. **Actual:** ghi đúng điều quan sát, không suy đoán?
7. **Side effect:** kiểm tra cả dữ liệu được tạo và dữ liệu không được phép thay đổi?
8. **Evidence:** mỗi assertion có evidence phù hợp và tham chiếu?
9. **Authenticity:** nguồn, người thu và thời điểm xác định?
10. **Completeness:** evidence đủ context, không bị cắt hoặc thiếu filter?
11. **Integrity:** tệp và lịch sử thay đổi được bảo vệ theo mức cần thiết?
12. **Privacy:** secret và dữ liệu nhạy cảm đã được mask/giới hạn?
13. **Status:** Pass/Fail/Blocked/Inconclusive/Partial/N/A dùng đúng định nghĩa?
14. **Defect:** sai lệch có defect, severity, owner và retest?
15. **Retest:** execution cũ được giữ, execution mới có ID riêng?
16. **Review:** reviewer độc lập xác nhận evidence đủ?
17. **Reconciliation:** số liệu trọng yếu được đối chiếu với nguồn có thẩm quyền?
18. **NFR:** điều kiện tải và phương pháp đo khớp expected?
19. **Retention:** evidence được lưu đúng nơi, quyền và thời hạn?
20. **Sign-off:** owner xác nhận đúng phạm vi và các hạn chế còn mở?

## Ghi nhớ

Test case định nghĩa điều cần kiểm tra; execution ghi lại một lần chạy cụ thể; expected result nêu điều kiện phải đạt; actual result ghi điều thực tế; evidence chứng minh actual. Expected phải cụ thể và đo được, actual không được sửa để khớp expected. Bằng chứng cần liên quan, có nguồn, đủ ngữ cảnh, truy vết được và được bảo vệ. Thu thập theo loại kiểm thử, bao gồm cả side effect và nguồn có thẩm quyền. Giữ riêng từng execution, build, dữ liệu và lần retest. Timeout hoặc thiếu quyền xem không chứng minh giao dịch thất bại hay không tồn tại. Chỉ kết luận PASS khi mọi assertion bắt buộc đạt và evidence đủ; khi chưa thể xác minh, dùng Blocked hoặc Inconclusive và giao owner xử lý. Hồ sơ cuối cùng phải giúp người khác tái lập, review và hiểu giới hạn của kết luận.
