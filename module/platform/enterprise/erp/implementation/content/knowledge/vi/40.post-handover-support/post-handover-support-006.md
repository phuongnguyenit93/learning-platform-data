# Chọn cách khôi phục được phê duyệt cho chứng từ sai, tác vụ treo và lô dữ liệu lỗi

> **Chương:** Hỗ trợ ERP sau bàn giao  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân loại sự cố sau bàn giao liên quan đến chứng từ sai, tác vụ treo và lô dữ liệu lỗi.
2. Xác định trạng thái thực tế của giao dịch trước khi hủy, đảo, sửa, chạy lại hoặc replay.
3. Phân biệt cancel, reverse, correction, adjustment, restart, resume, retry và replay.
4. Chọn cách khôi phục theo trạng thái posting, tác động tài chính, phụ thuộc, kỳ kế toán và side effect bên ngoài.
5. Ngăn giao dịch trùng khi timeout, mất response hoặc xử lý một phần.
6. Thiết kế recovery runbook có approval, executor, checker, precondition, expected result và rollback/forward-fix path.
7. Đối soát trước và sau khôi phục ở cấp chứng từ, subledger, GL, interface và báo cáo.
8. Lưu bằng chứng audit, cập nhật incident/problem/change và bàn giao theo dõi cho vận hành.

## 2. Phạm vi khôi phục sau bàn giao

Sau khi dự án ERP bàn giao cho Operations/Support, các tình huống cần khôi phục có thể phát sinh ở:

- **Chứng từ nghiệp vụ:** PO, goods receipt, invoice, payment, sales order, delivery, journal, payroll result hoặc asset transaction sai.
- **Tác vụ nền:** batch, scheduler, workflow, report, posting run, depreciation run, payment run hoặc interface job bị treo.
- **Lô dữ liệu:** file import, API batch, message queue, migration delta hoặc đồng bộ master data bị lỗi một phần.
- **Tích hợp:** message timeout, response mất, queue backlog, duplicate hoặc trạng thái source/target không khớp.
- **Quy trình liên phòng ban:** giao dịch đã qua một bước nhưng bước tiếp theo chưa hoàn tất, ví dụ đã GI nhưng chưa GR, đã invoice nhưng chưa clear, hoặc đã gửi payment nhưng chưa có bank response.

Mục tiêu của recovery là đưa quy trình và dữ liệu về trạng thái đúng, có thể kiểm chứng và tiếp tục vận hành an toàn. Khôi phục không chỉ là làm cho job chuyển sang trạng thái xanh; phải xác nhận chứng từ, số dư, trạng thái nghiệp vụ và hệ thống liên quan đều nhất quán.

## 3. Nguyên tắc chọn cách khôi phục

Trước khi chọn thao tác, phải trả lời:

1. Giao dịch đã được ghi nhận ở hệ thống đích chưa?
2. Chứng từ đang ở trạng thái draft, parked, posted, cleared, settled hay đã gửi ra bên ngoài?
3. Tác vụ dừng ở bước nào; đã tạo side effect hoặc commit một phần chưa?
4. Lô dữ liệu đã xử lý bao nhiêu bản ghi; bản ghi nào thành công, bị từ chối hoặc chưa rõ trạng thái?
5. Có thể xác định duy nhất giao dịch bằng business key, document ID, message ID hoặc run ID không?
6. Có thể retry an toàn bằng idempotency key hay phải kiểm tra trạng thái đích trước?
7. Hành động nào được vendor/application hỗ trợ và ai có quyền phê duyệt?
8. Cần đối soát gì để chứng minh recovery thành công?

**Không chạy lại chỉ vì màn hình báo lỗi hoặc response bị mất.** Một tác vụ có thể đã commit dữ liệu rồi mới mất kết nối. Retry mù có thể tạo chứng từ, bút toán, payment hoặc movement trùng.

## 4. Thuật ngữ recovery cần phân biệt

| Thuật ngữ | Ý nghĩa | Tình huống phù hợp |
|---|---|---|
| **Cancel** | Hủy chứng từ hoặc yêu cầu chưa hoàn tất theo chức năng ứng dụng | Draft/request chưa tạo tác động đã post |
| **Reverse** | Tạo giao dịch đảo có tham chiếu tới giao dịch đã post | Chứng từ đã ghi sổ cần đảo theo quy trình |
| **Correct** | Sửa dữ liệu hoặc tạo chứng từ đúng thay thế | Lỗi thuộc tính hoặc chứng từ cần thay thế |
| **Adjust** | Ghi nhận điều chỉnh được phép theo chính sách | Chênh lệch cần điều chỉnh sau kiểm kê/đối soát |
| **Retry** | Thử lại cùng một thao tác/giao dịch | Lỗi tạm thời, biết chắc chưa tạo side effect hoặc có idempotency |
| **Restart** | Khởi động lại một job/service/process | Thành phần dừng và có cơ chế restart được hỗ trợ |
| **Resume** | Tiếp tục từ checkpoint hoặc trạng thái đã lưu | Job hỗ trợ checkpoint và trạng thái nhất quán |
| **Replay** | Phát lại message/event/file hoặc một phần batch | Interface có cơ chế replay và kiểm soát duplicate |
| **Reprocess** | Xử lý lại dữ liệu sau khi sửa nguyên nhân | Record bị reject hoặc batch được phép chạy lại |
| **Reconcile** | Đối chiếu trạng thái/số liệu giữa các hệ thống | Xác định phần đã xử lý và phần còn thiếu |

Các từ này không đồng nghĩa. Chức năng cụ thể tùy ERP, module và thiết kế tích hợp. Chỉ dùng thao tác được hỗ trợ trong ứng dụng/runbook đã phê duyệt.

## 5. Ma trận quyết định theo trạng thái chứng từ

| Trạng thái | Câu hỏi chính | Hướng xử lý thường xem xét |
|---|---|---|
| Draft/Not submitted | Có phát sinh giao dịch hoặc side effect chưa? | Sửa hoặc cancel theo quyền |
| Submitted/Pending approval | Workflow đã tạo bước tiếp theo chưa? | Recall/return/cancel nếu được phép; không sửa ngoài workflow |
| Parked/On hold | Đã post hoặc tạo downstream document chưa? | Sửa input và submit lại theo kiểm soát |
| Posted | Đã ảnh hưởng sổ sách/tồn kho chưa? | Reverse/correction/repost theo chính sách |
| Partially cleared/settled | Có phần đã thanh toán/đối trừ chưa? | Xác định phần còn lại; không đảo toàn bộ nếu side effect không thể đảo đồng bộ |
| Fully cleared/settled | Có bank/partner confirmation chưa? | Điều tra chuỗi clearing/settlement; correction theo Finance/Treasury |
| Sent externally | Đối tác đã nhận hoặc xử lý chưa? | Xác minh trạng thái bên ngoài trước cancel/retry |
| Unknown | Không biết đích đã xử lý hay chưa | Hold retry, tra cứu theo business key/message ID và escalate |

Không suy ra trạng thái chỉ từ giao diện của hệ thống nguồn. Cần kiểm tra document flow, target document, queue, log và phản hồi của đối tác nếu có.

## 6. Phân loại sự cố và containment

### 6.1. Mức độ ưu tiên

| Mức | Ví dụ | Hành động |
|---|---|---|
| Critical | Payment trùng/không rõ trạng thái, sai GL trọng yếu, mất dữ liệu, truy cập trái phép | Contain ngay, escalated và theo quy trình major incident |
| High | Batch trọng yếu xử lý một phần, job close/payroll/payment bị treo | Giữ luồng liên quan, chỉ định incident lead và xử lý ưu tiên |
| Medium | Một nhóm record bị reject, có workaround an toàn | Tạo ticket, owner và deadline |
| Low | Report phụ chậm hoặc lỗi hiển thị không ảnh hưởng giao dịch | Backlog theo SLA đã thống nhất |

Severity phản ánh tác động; priority phản ánh thứ tự xử lý. Không hạ severity vì có thể làm thủ công.

### 6.2. Containment

Tùy tình huống:

- Pause scheduler hoặc interface producer/consumer.
- Hold payment batch hoặc posting run.
- Đưa message vào quarantine/dead-letter queue theo runbook.
- Chặn record/master data gây lỗi lặp.
- Tạm dừng workflow hoặc giao dịch bị ảnh hưởng.
- Thu hồi quyền sai hoặc tạm khóa service identity.
- Thông báo người dùng không submit/retry cùng giao dịch.
- Đánh dấu báo cáo hoặc số liệu đang điều tra để tránh dùng làm quyết định.

Containment phải có phạm vi, người ra quyết định, thời điểm và điều kiện mở lại. Giữ log và trạng thái trước khi thay đổi.

### 6.3. Khi nào cần major incident?

Kích hoạt quy trình major incident khi có tác động rộng, ảnh hưởng tài chính/khách hàng, nhiều pháp nhân, mất khả năng vận hành, rủi ro bảo mật hoặc không thể xác định giao dịch đã được xử lý. Incident Manager điều phối; Problem Manager theo dõi nguyên nhân gốc và phòng ngừa tái diễn.

## 7. Xác định trạng thái thực tế trước recovery

### 7.1. Chứng từ

Thu thập:

- Document ID và document flow.
- Posting/creation date, period và status.
- Reversal/clearing reference.
- Partner, amount, currency, account, quantity và location.
- Workflow/approval history.
- Downstream documents và external references.

### 7.2. Job hoặc batch

Thu thập:

- Job/run ID và schedule.
- Start/end time, timezone và last heartbeat.
- Current step/checkpoint.
- Input file/hash hoặc source query.
- Total, processed, successful, rejected, skipped và unknown records.
- Commit/transaction boundary nếu có.
- Error stack/application log và retry history.
- Output file/document references.

### 7.3. Integration

Thu thập:

- Interface ID, message ID, correlation ID.
- Business key/idempotency key.
- Producer và consumer status.
- Target document/status.
- Queue depth, oldest age, retry count và dead-letter status.
- Response/acknowledgement hoặc bank/partner confirmation.

### 7.4. Không dựa vào một trạng thái đơn lẻ

Job status Failed không có nghĩa tất cả record đều thất bại. Job status Completed không chứng minh mọi record hợp lệ. Source status Pending không chứng minh target chưa post. Luôn kết hợp trạng thái kỹ thuật với trạng thái nghiệp vụ và đối soát.

## 8. Thẩm quyền và phê duyệt recovery

### 8.1. Các vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Service Desk | Ghi nhận ticket, phân loại ban đầu, thu thập thông tin và điều phối |
| Incident Manager | Điều phối sự cố, containment, cập nhật trạng thái và escalation |
| Application/Technical Support | Phân tích log, job, cấu hình và thực hiện thao tác kỹ thuật được phép |
| Process Owner | Xác nhận tác động nghiệp vụ và chấp nhận cách xử lý quy trình |
| Finance Owner | Phê duyệt/kiểm tra reversal, correction, posting và kỳ kế toán |
| Data Owner | Xác nhận dữ liệu nguồn, master data, mapping và chất lượng |
| Integration Owner | Xác nhận message, queue, retry, replay và trạng thái source/target |
| Security/IAM Owner | Kiểm tra quyền, SoD, service identity và audit |
| Operations Owner | Xác nhận cửa sổ vận hành, monitoring, backup và recovery |
| Independent Checker | Kiểm tra kết quả độc lập với người thực hiện |
| Change/Problem Manager | Quản lý change record và loại bỏ nguyên nhân tái diễn |

### 8.2. Phân biệt người đề xuất, người thực hiện và người duyệt

Người phát hiện lỗi có thể đề xuất cách xử lý nhưng không mặc nhiên có quyền phê duyệt. Người chạy lại job không tự kết luận dữ liệu đúng. Người sửa chứng từ không tự kiểm tra độc lập nếu policy yêu cầu maker-checker.

### 8.3. Khi nào cần phê duyệt chuyên môn?

- Reversal/correction ảnh hưởng GL, AR/AP, tax, payroll hoặc kỳ đã đóng: Finance/Process Owner theo policy.
- Inventory adjustment, scrap hoặc valuation: Warehouse/Inventory và Finance/Costing.
- Replay interface có thể tạo financial/stock document: Integration Owner và Process Owner; Finance nếu có posting.
- Thay cấu hình hoặc sửa mapping: Functional/Data Owner và Change Authority.
- Quyền production hoặc break-glass: Security/IAM và approver theo access policy.
- Khôi phục backup hoặc rollback hệ thống: Operations/Service Owner và incident/change authority.

### 8.4. Nội dung approval tối thiểu

Yêu cầu phê duyệt phải nêu:

- Incident/change ID và phạm vi.
- Trạng thái hiện tại đã xác minh.
- Nguyên nhân hoặc giả thuyết đang kiểm tra.
- Thao tác recovery dự kiến.
- Số chứng từ/record/job/message bị ảnh hưởng.
- Tác động và rủi ro duplicate/loss.
- Preconditions, execution window và owner.
- Expected result và reconciliation.
- Kế hoạch khi thao tác thất bại.

Không xin phê duyệt với mô tả chung như “chạy lại batch giúp”. Người duyệt cần hiểu thao tác sẽ tác động tới dữ liệu nào và vì sao an toàn.

## 9. Khôi phục chứng từ sai

### 9.1. Chứng từ chưa post

Nếu chứng từ còn ở draft/parked hoặc chưa tạo tác động downstream:

1. Xác minh trạng thái và workflow.
2. Xác định field sai và giá trị đúng từ source of truth.
3. Kiểm tra quyền sửa và liệu chứng từ đã được tham chiếu chưa.
4. Return/reject/cancel hoặc sửa theo chức năng ứng dụng.
5. Submit lại và chạy validation/approval.
6. Kiểm tra document flow và trạng thái tiếp theo.

Không sửa trực tiếp ngoài workflow nếu thao tác đó bỏ qua approval hoặc audit trail.

### 9.2. Chứng từ đã post

Khi đã post, chứng từ có thể đã tạo bút toán, thay đổi tồn kho, cập nhật công nợ hoặc phát sinh nghĩa vụ bên ngoài. Thông thường cần:

1. Xác định document chain và downstream impact.
2. Kiểm tra kỳ kế toán, clearing, payment, tax và external settlement.
3. Xác định reversal/correction được hỗ trợ.
4. Lấy phê duyệt chuyên môn.
5. Thực hiện reversal hoặc correction có tham chiếu chứng từ gốc.
6. Tạo chứng từ đúng nếu quy trình yêu cầu.
7. Đối chiếu original, reversal và replacement.
8. Kiểm tra subledger, GL, báo cáo và interface.

Không xóa chứng từ đã post hoặc sửa trực tiếp bảng dữ liệu để làm mất dấu lịch sử.

### 9.3. Chứng từ đã clearing/settlement

Nếu đã clearing hoặc settlement, phải xác định:

- Đã thanh toán/chuyển tiền thực tế chưa?
- Ngân hàng/đối tác đã xác nhận chưa?
- Có partial payment, clearing document hoặc statement item không?
- Có thể reset clearing theo chức năng được hỗ trợ không?
- Có cần giao dịch hoàn tiền, refund, credit/debit memo hoặc điều chỉnh riêng?

Không đảo chứng từ gốc nếu thao tác đó không đảo được side effect bên ngoài. Ví dụ payment đã được ngân hàng xử lý cần quy trình Treasury/bank correction; reverse FI document không tự thu hồi tiền đã chuyển.

### 9.4. Chứng từ sai do master data

Nếu nguyên nhân nằm ở customer, supplier, material, asset hoặc tax master:

- Xác minh record và effective date.
- Kiểm tra giao dịch đã sử dụng record đó.
- Sửa master theo Data Owner approval.
- Đánh giá giao dịch lịch sử có tự cập nhật hay không.
- Correct/reverse các chứng từ đã bị ảnh hưởng theo policy.
- Kiểm tra các giao dịch mới sau sửa.

Sửa master data không tự sửa các chứng từ đã post trước đó.

### 9.5. Chứng từ sai do cấu hình

Nếu lỗi do account determination, tax, currency, workflow, pricing hoặc valuation:

- Tạo change record và phân tích phạm vi rule.
- Kiểm tra config version/effective date.
- Sửa và test ở môi trường phù hợp.
- Phê duyệt và triển khai theo change control.
- Xác định giao dịch đã post bị ảnh hưởng.
- Reversal/correction theo từng loại chứng từ.
- Regression test các luồng dùng chung rule.

Không sửa một journal riêng lẻ để che rule đang tạo lỗi cho nhiều giao dịch.

## 10. Khôi phục tác vụ nền bị treo

### 10.1. Phân loại trạng thái job

| Trạng thái | Cần xác minh | Hướng xử lý |
|---|---|---|
| Scheduled/Queued | Có dependency hoặc lock chưa? | Chờ đúng lịch hoặc xử lý dependency |
| Running/No heartbeat | Process còn sống? Có transaction đang commit? | Kiểm tra log/resource/lock trước khi stop |
| Failed before processing | Có record/document nào được tạo chưa? | Sửa nguyên nhân rồi restart/retry theo runbook |
| Failed after partial processing | Đã xử lý đến checkpoint nào? | Resume/reprocess phần còn lại nếu hỗ trợ |
| Completed with warnings | Record nào reject/skip? | Phân loại exception; không chạy lại toàn bộ |
| Unknown/Timed out | Target đã nhận/commit chưa? | Tra cứu run/document/message trước retry |
| Cancelled | Đã dừng sạch hay còn child job? | Kiểm tra child process, queue và transaction |

### 10.2. Trước khi restart

- Kiểm tra job owner và schedule.
- Xác minh không có instance khác đang chạy.
- Kiểm tra lock, resource, database/application log.
- Xác định last successful checkpoint.
- Kiểm tra output và side effect đã tạo.
- Chụp run status và log.
- Xác nhận restart có an toàn và được hỗ trợ.

Không kill process hoặc xóa lock thủ công nếu chưa hiểu transaction state và chưa có runbook được phê duyệt.

### 10.3. Restart và resume

**Restart** có thể chạy lại job từ đầu. Chỉ dùng khi job được thiết kế idempotent hoặc đã xác minh không có side effect từ lần trước.

**Resume** tiếp tục từ checkpoint. Chỉ dùng khi checkpoint nhất quán, dependency và dữ liệu đầu vào chưa thay đổi ngoài dự kiến.

Trước khi chọn, cần biết job xử lý theo:

- Một transaction toàn bộ.
- Commit theo từng record.
- Commit theo từng nhóm/chunk.
- Ghi staging rồi promote.
- Gửi message ra ngoài trước khi cập nhật trạng thái nội bộ.

Mỗi kiểu có rủi ro khác nhau khi chạy lại.

### 10.4. Child jobs và dependency

Job cha có thể tạo nhiều job con. Trước khi restart:

- Kiểm tra job con nào hoàn tất.
- Xác định job con nào còn chạy.
- Kiểm tra thứ tự dependency.
- Tránh tạo job con trùng.
- Xác nhận output của job trước đã sẵn sàng.

Không restart job cha khi job con vẫn đang xử lý cùng dữ liệu, trừ khi thiết kế hỗ trợ và có kiểm soát.

### 10.5. Kiểm tra sau khi chạy lại

- Job/run ID mới hoặc resumed ID được ghi nhận.
- Tổng input, processed, success, reject và skipped khớp.
- Không có duplicate document/message.
- Output file/report có version và control total.
- Downstream job chạy đúng thứ tự.
- Owner nghiệp vụ xác nhận kết quả.

## 11. Khôi phục lô dữ liệu xử lý một phần

### 11.1. Phân loại kết quả batch

Một batch có thể có nhiều trạng thái đồng thời:

- Success: record đã xử lý và tạo kết quả.
- Rejected: record bị từ chối trước khi hoàn tất.
- Skipped: record bị bỏ qua theo rule.
- Duplicate: record bị nhận diện trùng.
- Pending: record đang chờ xử lý.
- Unknown: chưa xác định target đã commit hay chưa.

Không dùng một trạng thái chung của batch để suy ra trạng thái của mọi record.

### 11.2. Control totals

Trước và sau recovery, đối chiếu:

\[
\text{Input Count}=\text{Success}+\text{Rejected}+\text{Skipped}+\text{Pending}+\text{Unknown}
\]

Nếu hệ thống có duplicate classification riêng, phải xác định duplicate là một nhóm record bị loại khỏi xử lý hay là cảnh báo trên record đã được xử lý. Không cộng cùng một record vào hai nhóm.

Với batch tài chính, kiểm tra thêm tổng amount theo currency, company code, account, partner và document type. Với inventory, kiểm tra quantity/value theo item, plant, location và stock status.

### 11.3. Quy trình xử lý partial success

1. Pause batch/interface nếu còn nguy cơ xử lý thêm.
2. Lưu input file/query, hash/version và run ID.
3. Xuất danh sách record success/rejected/skipped/pending/unknown.
4. Tra cứu target document cho record pending/unknown.
5. Tách record đã xử lý khỏi tập cần reprocess.
6. Xác định root cause của rejected records.
7. Sửa dữ liệu/config ở đúng lớp.
8. Tạo tập retry chỉ gồm record đủ điều kiện.
9. Dùng idempotency/business key để ngăn duplicate.
10. Reprocess và đối chiếu control totals.
11. Lưu run ID mới, record lineage và approval.

### 11.4. Không nạp lại toàn bộ file theo thói quen

Nếu 980/1.000 record đã thành công, chỉ 20 record bị reject, việc nạp lại cả file có thể tạo 980 bản ghi trùng. Chỉ reprocess toàn bộ khi ứng dụng có cơ chế dedup/idempotency đã kiểm thử và runbook cho phép.

### 11.5. Staging và quarantine

Với interface hỗ trợ staging:

- Giữ record lỗi ở khu vực quarantine.
- Ghi reason code và thời điểm.
- Không để record lỗi chặn toàn bộ record độc lập nếu thiết kế cho phép xử lý riêng.
- Chỉ release record sau khi nguyên nhân đã được sửa và phê duyệt.
- Giữ liên kết từ source record tới target document.

Không sửa payload gốc mà không lưu bản gốc và version đã sửa.

## 12. Retry, replay và idempotency

### 12.1. Retry an toàn cần điều kiện

Chỉ retry khi:

- Đã xác định nguyên nhân là tạm thời hoặc đã được sửa.
- Biết chắc giao dịch chưa tạo side effect, hoặc hệ thống có idempotency bảo đảm.
- Cùng business intent giữ nguyên idempotency key theo contract.
- Không có instance khác đang xử lý.
- Đã được phê duyệt theo mức tác động.

Nếu target đã post nhưng response mất, không gửi lại như một giao dịch mới.

### 12.2. Idempotency

Idempotency bảo đảm nhiều lần nhận cùng một yêu cầu hợp lệ không tạo nhiều kết quả nghiệp vụ ngoài ý muốn. Cần xác định:

- Business key hoặc idempotency key.
- Phạm vi duy nhất: theo source system, company, document type hay transaction.
- Thời gian lưu key.
- Cách xử lý khi cùng key nhưng payload khác.
- Cách tra cứu kết quả trước khi retry.
- Cách xử lý key hết hạn hoặc mất trạng thái.

Không tự tạo key mới cho lần retry nếu contract yêu cầu giữ nguyên key cho cùng một giao dịch.

### 12.3. Replay message

Trước replay:

1. Kiểm tra message ID/correlation ID.
2. Tra cứu target document và business status.
3. Xác định message đã ack, reject, timeout hay dead-letter.
4. Kiểm tra thứ tự và dependency.
5. Xác nhận replay range và owner.
6. Phê duyệt nếu có tác động tài chính/kho.
7. Replay từng message hoặc nhóm nhỏ theo runbook.
8. Đối chiếu target result và duplicate.

### 12.4. Poison message

Poison message là message liên tục thất bại do payload, schema, master data hoặc rule. Không để message này retry vô hạn:

- Chuyển vào dead-letter/quarantine theo thiết kế.
- Ghi reason và retry count.
- Xác định owner sửa nguyên nhân.
- Kiểm tra các message tiếp theo có bị block do ordering không.
- Sau sửa, replay có chọn lọc và xác nhận kết quả.

### 12.5. Retry policy

Retry policy cần có:

- Lỗi nào được retry tự động.
- Số lần và khoảng cách retry.
- Exponential backoff nếu phù hợp.
- Timeout và circuit breaker.
- Lỗi nào phải quarantine.
- Ngưỡng cảnh báo và escalation.
- Cách reset retry counter có approval.

Không retry tự động các giao dịch không rõ trạng thái có thể tạo payment, journal hoặc stock movement.

## 13. Dependency và thứ tự khôi phục

### 13.1. Phân tích dependency

Một quy trình có thể phụ thuộc vào:

- Master data.
- Opening balance/open items.
- Role và approval workflow.
- Endpoint/certificate/service account.
- Queue/topic và scheduler.
- Upstream/downstream document.
- Kỳ kế toán và cut-off.
- Hệ thống bên ngoài.

Khôi phục sai thứ tự có thể tạo thêm lỗi. Ví dụ, replay invoice trước khi supplier master được sửa sẽ tạo thêm reject; chạy payment proposal trước khi AP clearing hoàn tất có thể đưa khoản sai vào danh sách chi.

### 13.2. Recovery dependency map

~~~text
Root Cause Fixed
       |
       v
Master Data / Configuration Ready
       |
       v
Access / Endpoint / Dependency Ready
       |
       v
Input / Queue / Job Checkpoint Verified
       |
       v
Approved Recovery Action
       |
       v
Reprocess / Resume / Reverse / Correct
       |
       v
Document and Subledger Reconciliation
       |
       v
GL / External System / Report Reconciliation
       |
       v
Business Sign-off and Monitoring
~~~

### 13.3. Xác định recovery boundary

Recovery boundary là điểm bắt đầu/kết thúc của tập giao dịch cần xử lý. Ghi:

- Source watermark hoặc timestamp.
- Run ID và input range.
- Document IDs đã thành công.
- Record IDs bị reject.
- Unknown/pending IDs.
- Downstream side effects.
- Điểm bắt đầu của lần chạy lại.

Không lấy thời gian job dừng làm boundary duy nhất nếu transaction commit theo record hoặc queue vẫn đang xử lý.

## 14. Chọn rollback hay forward-fix

### 14.1. Rollback

Rollback đưa hệ thống hoặc cấu hình về trạng thái trước thay đổi theo một phương án đã chuẩn bị. Phù hợp khi:

- Thay đổi mới là nguyên nhân trực tiếp.
- Có baseline/backup/config version đáng tin cậy.
- Có thể khôi phục mà không mất giao dịch hợp lệ phát sinh sau đó.
- Thời gian và dependency cho phép.

Rollback cấu hình không tự đảo các chứng từ đã post. Restore database có thể loại bỏ giao dịch hợp lệ phát sinh sau backup nếu không có delta recovery.

### 14.2. Forward-fix

Forward-fix sửa nguyên nhân trên trạng thái hiện tại rồi xử lý phần dữ liệu bị ảnh hưởng. Phù hợp khi:

- Hệ thống đã có giao dịch hợp lệ sau lỗi.
- Rollback sẽ làm mất hoặc phải tái tạo nhiều dữ liệu.
- Có thể xác định và sửa chọn lọc tập record lỗi.
- Correction/reversal được ứng dụng hỗ trợ.

### 14.3. Cơ sở lựa chọn

| Tiêu chí | Rollback | Forward-fix |
|---|---|---|
| Phạm vi thay đổi | Có thể đưa toàn thành phần về version trước | Sửa đúng nguyên nhân/record |
| Giao dịch sau thay đổi | Có nguy cơ mất hoặc phải replay | Thường giữ lại và reconcile |
| Tính chọn lọc | Phụ thuộc backup/config restore | Có thể chọn lọc theo record |
| Thời gian | Cần restore và verify | Cần phân tích, correction và retest |
| Rủi ro duplicate | Phải kiểm soát delta/replay | Phải kiểm soát correction/reprocess |
| Phê duyệt | Operations/Change Authority | Process/Domain Owner và Change Authority |

Không chọn rollback chỉ vì nó nhanh hơn trên lý thuyết. Phải tính cả restore, verification, delta capture và giao dịch phát sinh sau checkpoint.

### 14.4. Quy tắc dừng

Nếu không xác định được trạng thái dữ liệu, không có phương án phục hồi đã thử hoặc không thể đối soát sau recovery, giữ Hold và escalated. Không tiếp tục thao tác dựa trên phỏng đoán.

## 15. Recovery runbook chuẩn

### 15.1. Các bước thực hiện

1. **Open incident:** tạo incident/ticket và liên kết process, system, user, document/job/batch ID.
2. **Contain:** ngăn lỗi lan rộng hoặc phát sinh thêm giao dịch.
3. **Preserve:** lưu log, input, output, status, config version và snapshot liên quan.
4. **Determine state:** xác minh trạng thái source, target, posting, queue và external party.
5. **Assess impact:** xác định affected population, financial/operational impact và severity.
6. **Find root cause:** phân tích data, mapping, config, code, integration, process hoặc access.
7. **Select recovery:** cancel, reverse, correct, adjust, restart, resume, retry, replay hoặc reprocess.
8. **Approve:** lấy phê duyệt theo domain, mức tác động và change policy.
9. **Prepare:** kiểm tra preconditions, backup/checkpoint, dependency, owner và checker.
10. **Execute:** thực hiện trong cửa sổ được phép, theo từng bước và ghi log.
11. **Verify:** đối chiếu chứng từ, record, subledger, GL, queue và downstream.
12. **Close/monitor:** lấy business sign-off, cập nhật problem/CAPA và theo dõi tái diễn.

### 15.2. Recovery task phải có cấu trúc

| Trường | Nội dung |
|---|---|
| Recovery ID | Mã duy nhất |
| Incident/Change ID | Ticket liên quan |
| Scope | Process, legal entity, module và record range |
| Current state | Trạng thái đã xác minh |
| Root cause | Nguyên nhân hoặc giả thuyết |
| Action | Thao tác được phê duyệt |
| Preconditions | Điều kiện phải đạt trước khi chạy |
| Executor | Người thực hiện |
| Checker/Approver | Người kiểm tra và phê duyệt |
| Window | Thời gian thực hiện |
| Expected result | Kết quả cụ thể |
| Reconciliation | Cách đối soát |
| Failure path | Dừng, rollback, retry hay escalation |
| Evidence | Log, document ID, report và timestamp |

### 15.3. Pre-check

Trước khi chạy:

- Đúng production environment, tenant và legal entity.
- Đúng input file/version và record range.
- Không có job khác xử lý cùng dữ liệu.
- Đã xác định target state và side effects.
- Approval còn hiệu lực.
- Backup/checkpoint và recovery window sẵn sàng nếu cần.
- Người thực hiện và checker trực.
- Kênh escalation hoạt động.

### 15.4. Post-check

Sau khi chạy:

- Job/run status và log.
- Input/processed/success/rejected/skipped/unknown totals.
- Document IDs và reversal/correction references.
- Duplicate/missing check.
- Subledger/GL/report reconciliation.
- Queue/dead-letter/retry status.
- Downstream acknowledgements.
- Business owner sign-off.
- Monitoring window và action còn mở.

## 16. Đối soát sau recovery

### 16.1. Đối soát cấp record

Với mỗi source record, xác định:

- Được xử lý đúng một lần.
- Bị reject với lý do rõ.
- Chưa xử lý và có owner.
- Đã xử lý nhưng response mất.
- Được đảo/correction và có reference.

Không để record biến mất giữa source, staging, queue và target.

### 16.2. Đối soát cấp chứng từ

Kiểm tra:

- Document ID, type, date và status.
- Partner/material/asset.
- Amount, currency, quantity và account.
- Workflow/approval.
- Reversal/clearing/settlement chain.
- Downstream document.

### 16.3. Đối soát subledger và GL

Tùy phạm vi:

- AR/AP open items với reconciliation account.
- Inventory quantity/value với inventory GL.
- Fixed asset register với asset GL.
- Payroll result/liability với payroll GL.
- Bank statement/clearing với cash GL.
- Tax report với tax accounts.

Journal adjustment không chứng minh subledger đã đúng. Phải đối chiếu cả chi tiết nghiệp vụ và sổ cái.

### 16.4. Đối soát hệ thống bên ngoài

Với bank, e-invoice, WMS, CRM, carrier hoặc đối tác:

- Xác nhận request/response hoặc acknowledgement.
- Đối chiếu business reference và trạng thái cuối.
- Kiểm tra duplicate, reject và retry.
- Xác định giao dịch đang pending phía đối tác.
- Lưu confirmation/reference có thể truy xuất.

### 16.5. Monitoring sau recovery

Theo dõi một khoảng thời gian phù hợp với chu kỳ giao dịch:

- Error rate và retry rate.
- Queue depth/oldest age.
- Job duration và heartbeat.
- Duplicate/missing records.
- Reconciliation variance.
- Exception aging.
- Business transaction throughput.

Chỉ đóng incident sau khi có đủ evidence và người chịu trách nhiệm nghiệp vụ xác nhận.

## 17. Ví dụ 1: hóa đơn AP đã post sai

### 17.1. Tình huống

Một hóa đơn nhà cung cấp được post với payment term sai. Chứng từ đã tạo AP open item và FI document. Nhà cung cấp chưa được thanh toán.

### 17.2. Phân tích

- Xác minh invoice gốc, supplier, amount, currency, due date và payment term.
- Kiểm tra invoice đã được clearing hoặc đưa vào payment proposal chưa.
- Kiểm tra có tax/withholding hoặc downstream report đã chạy không.
- Xác định lỗi do invoice input hay supplier master/payment term rule.

### 17.3. Cách khôi phục

Nếu ứng dụng cho phép thay đổi hợp lệ trước khi payment và không làm thay đổi audit/approval, có thể dùng correction workflow được phê duyệt. Nếu chứng từ đã post và không thể sửa trường theo quy định, Finance/AP chọn reversal và repost hoặc correction document phù hợp.

Không chỉ sửa supplier master nếu invoice đã lưu payment term sai. Cần xử lý chính chứng từ đã post và đánh giá các invoice khác bị ảnh hưởng.

### 17.4. Kiểm tra sau sửa

- Invoice đúng payment term và due date.
- Original/reversal/replacement liên kết đầy đủ.
- AP open item đúng.
- GL reconciliation account không bị ghi trùng.
- Payment proposal không còn tham chiếu chứng từ cũ.
- Finance/AP Owner xác nhận.

## 18. Ví dụ 2: payment job timeout sau khi gửi ngân hàng

### 18.1. Tình huống

Payment run gửi lệnh sang bank gateway. ERP hiển thị timeout; job status là Failed, nhưng gateway có thể đã nhận file và xử lý một phần.

### 18.2. Hành động an toàn

1. Hold payment batch và ngăn retry tự động.
2. Lưu payment run ID, file hash, batch ID và bank reference.
3. Tra cứu gateway/bank status bằng batch reference.
4. Đối chiếu từng payment instruction với acknowledgement/statement.
5. Phân loại paid, rejected, pending và unknown.
6. Chỉ tạo lại phần bị reject/chưa nhận sau khi xác minh.
7. Giữ nguyên reference hoặc idempotency key theo contract.
8. Treasury và Finance phê duyệt trước khi gửi lại.

### 18.3. Không làm

- Không tạo payment batch mới cho toàn bộ danh sách.
- Không coi timeout là bằng chứng ngân hàng chưa nhận.
- Không reverse FI payment clearing để giả định tiền đã quay lại.
- Không gửi lại lệnh có trạng thái unknown khi chưa xác minh.

### 18.4. Điều kiện đóng

Mỗi instruction có trạng thái cuối và reference; không duplicate; AP/Bank clearing đối chiếu; các lệnh rejected có action; Treasury/Finance ký xác nhận.

## 19. Ví dụ 3: batch master data xử lý một phần

### 19.1. Tình huống

Batch có 1.000 supplier records: 960 success, 25 rejected vì thiếu payment term, 10 duplicate và 5 chưa rõ trạng thái do timeout.

### 19.2. Phân tích và xử lý

- Giữ nguyên file đầu vào, hash và run ID.
- Xác minh 960 bản ghi đã tạo target record.
- Xác minh 10 duplicate có phải bản ghi đã tồn tại hợp lệ hay duplicate do batch.
- Tra cứu 5 unknown trên target trước khi retry.
- Sửa payment term cho 25 record theo Data Owner.
- Tạo retry file chỉ gồm 25 record đã sửa và các unknown được xác nhận chưa xử lý.
- Không đưa 960 success và 10 duplicate vào retry file.
- Đối chiếu supplier key, bank detail, payment term và record count sau reprocess.

### 19.3. Kiểm tra sau batch

Control total phải giải thích được toàn bộ 1.000 input:

- 960 success đã xác minh.
- 25 rejected được sửa và reprocess.
- 10 duplicate được xác minh, phân loại và loại khỏi tạo mới.
- 5 unknown được tra cứu và giải quyết trước khi retry.

Không ghi “1.000 success” nếu 10 duplicate chỉ là bản ghi đã tồn tại hoặc 5 unknown chưa có target evidence.

## 20. Ví dụ 4: job khấu hao bị treo sau một phần xử lý

### 20.1. Tình huống

Depreciation run đã tạo posting cho một số asset nhưng job bị dừng do lỗi ở một nhóm asset có depreciation key không hợp lệ.

### 20.2. Cách xác minh

- Run ID, company code, fiscal year/period và posting status.
- Danh sách asset đã post, bị reject và chưa xử lý.
- FI documents và asset subledger updates.
- Checkpoint, job log và error details.
- Có batch/child job khác đang chạy không.

### 20.3. Cách khôi phục

- Không chạy lại toàn bộ run trước khi xác định asset đã post.
- Sửa master/config cho nhóm lỗi theo Asset/Finance Owner.
- Nếu job hỗ trợ resume, xác minh checkpoint và danh sách chưa xử lý.
- Nếu phải chạy lại, dùng chức năng được hỗ trợ để loại trừ phần đã post hoặc reverse/correct theo policy.
- Đối chiếu depreciation amount theo asset, period và GL.

### 20.4. Điều kiện đóng

Mỗi asset có đúng một kết quả depreciation trong kỳ; không duplicate posting; rejected records được xử lý; asset register khớp GL; Finance/Asset Owner ký.

## 21. Liên kết Incident, Problem và Change Management

### 21.1. Incident Management

Incident tập trung khôi phục dịch vụ và giảm tác động hiện tại. Hồ sơ cần:

- Thời điểm phát hiện và thời điểm bắt đầu ảnh hưởng.
- Người báo cáo và affected users/processes.
- Severity, priority và business impact.
- Containment và recovery action.
- Thời gian khôi phục dịch vụ.
- Bằng chứng xác nhận dịch vụ hoạt động lại.

### 21.2. Problem Management

Problem tìm nguyên nhân gốc và ngăn tái diễn. Một incident có thể đóng khi dịch vụ được phục hồi, nhưng problem record vẫn mở để xử lý nguyên nhân dài hạn.

Problem record cần:

- Root cause và contributing factors.
- Các incident liên quan.
- Known error/workaround nếu có.
- Preventive action và control owner.
- Target date và cách xác minh hiệu lực.

### 21.3. Change Management

Thay cấu hình, mapping, code, interface contract, scheduler hoặc role phải theo change control:

- Change ID và lý do.
- Scope/impact/dependency.
- Test và regression evidence.
- Approver và implementation window.
- Backout/rollback plan.
- Post-implementation review.

Không thực hiện thay đổi production bằng thao tác ngoài luồng chỉ vì incident đang gấp. Nếu cần emergency change, dùng quy trình khẩn cấp đã được phê duyệt và hoàn tất review/audit sau đó.

### 21.4. Liên kết record

Incident, problem, change, recovery run, defect và business reconciliation phải liên kết bằng ID. Điều này giúp truy vết từ triệu chứng đến nguyên nhân, hành động, người duyệt và kết quả.

## 22. SLA, escalation và truyền thông

### 22.1. SLA theo tác động

SLA thực tế do tổ chức và hợp đồng hỗ trợ quy định. Có thể phân loại tham khảo:

| Mức | Ví dụ | Cách điều phối |
|---|---|---|
| P1/Critical | Payment duplicate, close/payroll dừng, mất dữ liệu | Major incident, on-call và cập nhật liên tục |
| P2/High | Một quy trình trọng yếu bị ảnh hưởng, có workaround hạn chế | Ưu tiên cao, owner chuyên môn tham gia |
| P3/Medium | Một nhóm người dùng hoặc batch phụ bị ảnh hưởng | Xử lý theo queue và deadline |
| P4/Low | Lỗi tiện ích hoặc report phụ | Backlog theo lịch |

Không dùng bảng tham khảo thay SLA hợp đồng hoặc quy định nội bộ.

### 22.2. Escalation

Escalate khi:

- Không xác định được target status.
- Recovery có nguy cơ duplicate/loss.
- Vượt cửa sổ vận hành hoặc kỳ kế toán.
- Cần quyền production ngoài role thông thường.
- Có tác động ngân hàng/đối tác hoặc nghĩa vụ pháp lý.
- Recovery thất bại nhiều lần hoặc ảnh hưởng mở rộng.
- Không có owner hoặc approver sẵn sàng.

### 22.3. Cập nhật người dùng

Thông báo nên nêu:

- Quy trình/dịch vụ bị ảnh hưởng.
- Việc người dùng cần tạm dừng hoặc tiếp tục.
- Không retry/submit lại giao dịch nào.
- Workaround được phép.
- Thời điểm cập nhật tiếp theo.
- Kênh hỗ trợ và người liên hệ.

Không gửi thông tin nhạy cảm, token, dữ liệu lương hoặc bank details qua kênh không được phép.

## 23. Bằng chứng và audit trail

### 23.1. Hồ sơ cần lưu

- Incident/ticket ID.
- Document/job/batch/message/run ID.
- Source/target identifiers.
- Before-state và after-state.
- Input/output file version/hash.
- Log và error details.
- Approval và delegation evidence.
- Recovery action, executor, checker và timestamp.
- Reversal/correction/replay references.
- Reconciliation report và business sign-off.
- Monitoring result và closure decision.

### 23.2. Bảo vệ bằng chứng

- Không xóa log hoặc ghi đè input gốc.
- Mask dữ liệu cá nhân/nhạy cảm khi chia sẻ.
- Lưu trong repository chính thức có phân quyền.
- Giữ version và audit trail.
- Không lưu secret/token/private key trong ticket.
- Áp dụng retention theo policy.

### 23.3. Timestamp và thứ tự sự kiện

Ghi timezone rõ ràng và dùng timestamp đồng bộ. Khi điều tra message ordering hoặc cut-off, cần phân biệt created time, sent time, received time, processed time và posting time.

## 24. Biểu mẫu Recovery Request

~~~text
ERP RECOVERY REQUEST

Incident / Ticket ID:
Recovery ID:
Process / Module / Legal Entity:
Environment / Tenant:
Reporter / Date / Timezone:
Severity / Priority:

1. AFFECTED OBJECTS
Document IDs:
Job / Run IDs:
Batch / File / Hash:
Message / Correlation IDs:
Source / Target Business Keys:
Affected record count / amount / quantity:

2. CURRENT STATE
Document status:
Posting / clearing / settlement status:
Job checkpoint / heartbeat:
Batch success / rejected / skipped / pending / unknown:
Target status / external acknowledgement:
Evidence references:

3. ROOT CAUSE AND IMPACT
Observed symptom:
Expected result:
Actual result:
Root cause / hypothesis:
Affected population:
Financial / operational / customer impact:
Containment:

4. PROPOSED RECOVERY
Action: [Cancel / Reverse / Correct / Adjust / Restart / Resume / Retry / Replay / Reprocess]
Scope and record range:
Preconditions:
Dependency:
Duplicate/side-effect assessment:
Expected result:
Reconciliation:
Failure/rollback path:

5. APPROVAL
Process/Domain Owner:
Finance/Data/Security/Integration Owner:
Change/Incident Authority:
Approver:
Approval timestamp:

6. EXECUTION
Executor:
Checker:
Start/end time:
Recovery run ID:
Result:
Unexpected event:

7. POST-RECOVERY VERIFICATION
Record/document check:
Subledger/GL/report reconciliation:
Queue/interface status:
Duplicate/missing/unknown status:
Business sign-off:
Monitoring period:
Closure / follow-up actions:
~~~

## 25. Recovery Decision Log

| Trường | Nội dung |
|---|---|
| Decision ID | Mã quyết định |
| Incident/Recovery ID | Ticket liên quan |
| Current state | Trạng thái đã xác minh |
| Options considered | Các cách xử lý đã cân nhắc |
| Selected action | Thao tác được chọn |
| Reason | Lý do và căn cứ |
| Risk/impact | Tác động và rủi ro |
| Approver | Người có thẩm quyền |
| Executor/checker | Người thực hiện và kiểm tra |
| Scope/window | Phạm vi và thời gian |
| Expected result | Kết quả mong đợi |
| Reconciliation | Cách xác minh |
| Actual result | Kết quả thực tế |
| Follow-up | Hành động tiếp theo |

## 26. Ma trận kiểm thử recovery

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| REC-01 | Draft document có field sai, chưa có side effect | Sửa/cancel qua workflow và audit |
| REC-02 | Posted invoice sai payment term | Chọn correction/reversal theo policy; AP/GL đối chiếu |
| REC-03 | Payment đã gửi bank nhưng ERP timeout | Hold retry, tra bank status và đối chiếu instruction |
| REC-04 | Payment batch có trạng thái unknown | Không tạo batch mới trước khi xác minh |
| REC-05 | Posted document đã clearing | Kiểm tra clearing/settlement trước reversal |
| REC-06 | Master data sửa sau khi đã phát sinh transaction | Đánh giá lịch sử; correction riêng cho chứng từ bị ảnh hưởng |
| REC-07 | Configuration rule sai | Change control, test, approval và correction lịch sử |
| REC-08 | Job fail trước khi xử lý record | Restart/retry sau khi sửa nguyên nhân |
| REC-09 | Job fail sau partial commit | Resume/reprocess phần chưa xử lý; không duplicate |
| REC-10 | Job status Failed nhưng target document đã tạo | Không retry; đồng bộ status và reconcile |
| REC-11 | Job status Completed nhưng có rejected records | Xử lý reject list, không chạy lại toàn bộ |
| REC-12 | Job Running nhưng heartbeat mất | Kiểm tra process/lock/commit trước khi stop |
| REC-13 | Batch 980 success, 20 rejected | Reprocess đúng 20 record sau khi sửa |
| REC-14 | Batch có duplicate và unknown records | Tách nhóm; tra target trước retry |
| REC-15 | Replay message đã post | Idempotency ngăn document thứ hai |
| REC-16 | Poison message retry liên tục | Quarantine, sửa nguyên nhân, replay chọn lọc |
| REC-17 | Queue có ordering dependency | Replay theo thứ tự và watermark |
| REC-18 | Restart job cha khi child job đang chạy | Chặn hoặc điều phối theo dependency |
| REC-19 | Rollback cấu hình sau khi giao dịch mới đã post | Reconcile giao dịch phát sinh; rollback không tự đảo document |
| REC-20 | Database restore có giao dịch hợp lệ sau backup | Delta recovery và đối soát trước mở hệ thống |
| REC-21 | Recovery do người thực hiện tự phê duyệt | Approval/SoD check fail |
| REC-22 | Không lưu before-state và input hash | Recovery evidence incomplete |
| REC-23 | Journal adjustment làm GL cân nhưng subledger sai | Không đóng discrepancy |
| REC-24 | Batch chạy lại tạo record trùng | Duplicate check fail; dừng và contain |
| REC-25 | Finance/Process Owner chưa xác nhận | Incident chưa được đóng |

## 27. Chỉ số chất lượng recovery và support

| Chỉ số | Ý nghĩa |
|---|---|
| Mean Time to Detect (MTTD) | Thời gian trung bình từ khi lỗi xuất hiện đến khi phát hiện |
| Mean Time to Restore (MTTR) | Thời gian trung bình để phục hồi dịch vụ theo định nghĩa của tổ chức |
| First Recovery Success Rate | Tỷ lệ recovery đạt ngay lần đầu |
| Retry Success Rate | Tỷ lệ retry/reprocess thành công và không tạo duplicate |
| Duplicate Transaction Count | Số giao dịch trùng phát sinh trong recovery |
| Partial Batch Backlog | Số record success/reject/pending/unknown chưa được giải quyết |
| Unknown Outcome Aging | Tuổi giao dịch chưa xác định target status |
| Reconciliation Pass Rate | Tỷ lệ đối soát sau recovery đạt |
| Reopened Incident Rate | Tỷ lệ incident phải mở lại |
| Recovery Approval Compliance | Tỷ lệ thao tác recovery có approval đúng thẩm quyền |
| Evidence Completeness | Tỷ lệ hồ sơ có đủ before/after, run ID, log và sign-off |
| Repeat Incident Rate | Tỷ lệ sự cố lặp lại cùng root cause |

Phân đoạn theo module, process, legal entity, severity, interface và recovery action. MTTR thấp không có ý nghĩa nếu đạt được bằng cách bỏ qua reconciliation hoặc tạo thêm giao dịch trùng.

## 28. Bài tập thực hành

### Đề bài

Trong một tuần hỗ trợ sau bàn giao ERP, Service Desk nhận bốn sự cố:

**Sự cố A — Chứng từ sai:** Một AP invoice đã post với payment term sai. Chứng từ chưa thanh toán nhưng đã được đưa vào payment proposal nháp.

**Sự cố B — Job treo:** Job đồng bộ goods receipt báo Failed sau khi mất kết nối. Một số material document đã được tạo; log nguồn chưa nhận acknowledgement.

**Sự cố C — Batch lỗi một phần:** Batch 500 supplier records có 470 success, 20 rejected vì thiếu payment term và 10 unknown do timeout. Có yêu cầu chạy lại toàn bộ file để kịp tiến độ.

**Sự cố D — Payment timeout:** Payment file đã gửi sang bank gateway. ERP timeout; gateway phản hồi chưa đầy đủ và một số instruction chưa rõ trạng thái.

Hãy:

1. Xếp severity và đề xuất containment cho từng sự cố.
2. Xác định bằng chứng cần thu thập để biết trạng thái thực tế.
3. Chọn recovery action cho AP invoice và kiểm tra ảnh hưởng payment proposal.
4. Với job goods receipt, xác định điều kiện để resume/restart hoặc reprocess.
5. Với batch supplier, chia record thành nhóm và xác định tập retry.
6. Với payment timeout, giải thích vì sao không được gửi lại toàn bộ file.
7. Xác định approver, executor và independent checker.
8. Nêu reconciliation và điều kiện đóng cho từng sự cố.

### Gợi ý tự đối chiếu

1. D và B có thể là Critical/High tùy số tiền, phạm vi và trạng thái đối tác; A là High nếu payment sắp chạy; C là Medium/High tùy tác động supplier onboarding. Hold payment/GR flow, pause batch và ngăn retry tự động.
2. A: AP/FI document, payment term, clearing/payment proposal. B: job/run ID, message ID, material document, queue và target status. C: input hash, run ID, từng record status và target supplier ID. D: batch/file hash, bank reference, từng instruction và acknowledgement/statement.
3. A: không sửa master để giả định invoice tự cập nhật; Finance/AP xác định correction/reversal hoặc chức năng sửa được hỗ trợ; loại chứng từ sai khỏi payment proposal nháp và tạo lại sau khi đúng.
4. B: xác định record đã post, checkpoint, child jobs và target acknowledgement; chỉ resume từ checkpoint được hỗ trợ hoặc reprocess record chưa xử lý; không restart toàn bộ nếu đã có material document.
5. C: giữ 470 success; sửa 20 rejected; tra target cho 10 unknown. Retry chỉ 20 record đã sửa và phần unknown được xác minh chưa tạo target record; không chạy lại 500.
6. D: gateway có thể đã xử lý dù ERP timeout. Tra cứu từng instruction trước; giữ trạng thái unknown; chỉ gửi lại phần được xác nhận chưa nhận/reject theo contract và approval.
7. AP/Finance Owner duyệt chứng từ; Warehouse/Process Owner và Integration Owner duyệt recovery GR; Data Owner duyệt supplier correction; Treasury/Finance duyệt payment; người thực hiện khác independent checker theo SoD.
8. Đóng khi mỗi object có trạng thái cuối, không duplicate/missing, subledger/GL và external status khớp, owner nghiệp vụ ký và evidence được lưu.

## 29. Checklist chọn và thực hiện recovery

- [ ] Incident/recovery ID được tạo và liên kết với process/module.
- [ ] Severity, priority và affected population được xác định.
- [ ] Containment được thực hiện nếu có nguy cơ phát sinh thêm giao dịch.
- [ ] Before-state, log, input/output và version được bảo toàn.
- [ ] Document/job/batch/message ID được thu thập.
- [ ] Source và target status được xác minh độc lập.
- [ ] Side effect, posting, clearing, settlement và external acknowledgement được kiểm tra.
- [ ] Batch được chia thành success/rejected/skipped/pending/unknown.
- [ ] Root cause và recovery boundary được xác định.
- [ ] Recovery action được chọn đúng trạng thái và được ứng dụng hỗ trợ.
- [ ] Approval đúng domain, hạn mức và SoD.
- [ ] Preconditions, dependency, executor, checker và failure path được ghi.
- [ ] Retry/replay dùng idempotency và target lookup phù hợp.
- [ ] Không chạy lại toàn bộ batch khi chưa loại trừ record đã thành công.
- [ ] Không sửa trực tiếp database hoặc xóa audit trail.
- [ ] Giao dịch đã post được reverse/correct theo policy.
- [ ] Job resume/restart đúng checkpoint và không trùng child job.
- [ ] Reconciliation record-level và document-level đạt.
- [ ] Subledger, GL, report và external system được đối chiếu khi liên quan.
- [ ] Finance/Process/Data/Integration/Security Owner ký phần thuộc trách nhiệm.
- [ ] Incident, problem và change record được liên kết.
- [ ] Monitoring sau recovery có owner, ngưỡng và thời gian.
- [ ] Discrepancy chỉ Closed khi evidence và business sign-off đầy đủ.
- [ ] CAPA/problem action có owner và due date để ngăn tái diễn.

## 30. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Retry ngay khi thấy timeout | Giao dịch trùng | Tra target status và idempotency trước |
| Job Failed được hiểu là không có record nào xử lý | Bỏ sót partial commit | Kiểm tra từng document/checkpoint |
| Chạy lại toàn bộ batch | Duplicate record đã success | Retry đúng tập record đủ điều kiện |
| Sửa master data và cho rằng lịch sử tự đổi | Chứng từ cũ vẫn sai | Correction/reversal riêng cho giao dịch lịch sử |
| Dùng journal để che subledger sai | GL cân nhưng nghiệp vụ vẫn sai | Đối soát subledger và document chain |
| Reverse payment đã settle mà không hỏi bank | Sổ sách và tiền thực tế lệch | Treasury xác minh external status |
| Restart job cha khi job con còn chạy | Xử lý song song/trùng | Kiểm tra dependency và child job |
| Sửa trực tiếp database | Mất audit, phá tính toàn vẹn | Dùng chức năng được hỗ trợ và change control |
| Bỏ qua approval vì sự cố khẩn | Recovery ngoài thẩm quyền | Emergency procedure và hậu kiểm |
| Đóng ticket khi job xanh | Record lỗi/unknown vẫn còn | Business reconciliation và sign-off |
| Không lưu input hash/run ID | Không thể tái dựng tập dữ liệu | Bảo toàn evidence trước thao tác |
| Không tạo Problem/CAPA | Lỗi tái diễn | Root cause và preventive action |

**Điểm cốt lõi:** Chọn cách khôi phục dựa trên trạng thái thực tế của chứng từ, job, batch và hệ thống đích. Chứng từ đã post cần correction/reversal có kiểm soát; job có thể đã commit một phần phải kiểm tra checkpoint; batch partial success chỉ được reprocess phần đủ điều kiện; message timeout phải tra cứu target trước retry. Mọi recovery cần approval đúng thẩm quyền, idempotency, đối soát sau xử lý và bằng chứng để Operations có thể tiếp tục hỗ trợ an toàn.
