# Phân biệt go-live, nghiệm thu giai đoạn và nghiệm thu cuối

## 1. Mục tiêu và bối cảnh

Trong dự án ERP, các nhóm thường dùng những cụm từ “đã go-live”, “đã nghiệm thu” và “đã đóng dự án” như thể chúng cùng chỉ một sự kiện. Trên thực tế, đây là các quyết định khác nhau, được đưa ra ở những thời điểm khác nhau và có mục đích, tiêu chí, người có thẩm quyền cũng như hệ quả riêng.

- **Go-live** là thời điểm hệ thống bắt đầu phục vụ giao dịch thật theo phạm vi đã phê duyệt. Quyết định go-live xác nhận mức sẵn sàng vận hành và chấp nhận rủi ro còn lại trong giới hạn được phép.
- **Nghiệm thu giai đoạn** xác nhận một nhóm công việc hoặc deliverable đã hoàn thành và đáp ứng tiêu chí đã thống nhất. Nó có thể là một mốc trong hợp đồng hoặc kế hoạch dự án.
- **Nghiệm thu cuối** xác nhận toàn bộ phạm vi deliverable theo hợp đồng/dự án đã được hoàn thành, các điều kiện nghiệm thu cuối được đáp ứng và các nghĩa vụ bàn giao liên quan đã được xử lý.

Một hệ thống có thể đã go-live nhưng một số deliverable vẫn chưa được nghiệm thu cuối. Ngược lại, một giai đoạn thiết kế hoặc cấu hình có thể được nghiệm thu trước khi hệ thống được phép mở cho giao dịch thật. Nghiệm thu cuối thường diễn ra sau khi các giai đoạn và nghĩa vụ còn lại được hoàn tất, nhưng thời điểm cụ thể phải theo hợp đồng và governance dự án.

Trong dịch vụ ERP_IMPLEMENTATION, phân biệt đúng ba mốc giúp quản lý cutover, nghiệm thu deliverable, thanh toán theo milestone, bảo hành/hỗ trợ, bàn giao vận hành và đóng dự án mà không đánh đồng trạng thái kỹ thuật với chấp nhận thương mại hoặc nghiệp vụ.

### Kết quả học tập

Sau bài học, người học có thể:

- Giải thích mục đích và hệ quả của go-live, nghiệm thu giai đoạn và nghiệm thu cuối.
- Xác định tiêu chí và bằng chứng cho từng loại quyết định.
- Phân biệt readiness gate với acceptance criteria.
- Xác định người đề xuất, người xác nhận chuyên môn và người có quyền ký nghiệm thu.
- Xử lý deliverable chưa đạt, defect còn mở và nghiệm thu có điều kiện.
- Liên kết nghiệm thu với thay đổi phạm vi, nghĩa vụ hợp đồng, bàn giao và bảo hành.
- Chuẩn bị hồ sơ nghiệm thu và quyết định đóng dự án có thể truy nguyên.

## 2. Định nghĩa ba mốc

### 2.1. Go-live

Go-live là việc đưa hệ thống ERP hoặc một phạm vi triển khai cụ thể vào sử dụng thật. Trước thời điểm này, dự án phải có quyết định cho phép mở hệ thống dựa trên các điều kiện sẵn sàng đã thống nhất.

Quyết định go-live tập trung vào:

- Dữ liệu và số dư đã được đối chiếu ở mức yêu cầu.
- Quy trình trọng yếu và kiểm soát đã được kiểm thử.
- Role, quyền và phạm vi pháp nhân phù hợp.
- Tích hợp, batch, monitoring và hỗ trợ sẵn sàng.
- Người dùng, tài liệu, runbook và nhân sự trực đã được chuẩn bị.
- Phương án phục hồi, rollback hoặc xử lý sự cố có thể thực hiện.
- Rủi ro còn lại đã được đánh giá và chấp nhận đúng thẩm quyền.

Go-live không mặc nhiên chứng minh mọi deliverable trong hợp đồng đã được nghiệm thu. Nó cũng không thay thế biên bản nghiệm thu cuối nếu hợp đồng yêu cầu hồ sơ riêng.

### 2.2. Nghiệm thu giai đoạn

Nghiệm thu giai đoạn (phase/milestone acceptance) là việc bên có thẩm quyền xác nhận một giai đoạn, deliverable hoặc phạm vi công việc đã đáp ứng tiêu chí được duyệt.

Ví dụ:

- Nghiệm thu tài liệu khảo sát và blueprint quy trình.
- Nghiệm thu thiết kế solution architecture và integration design.
- Nghiệm thu cấu hình hoặc prototype.
- Nghiệm thu kết quả migration rehearsal và reconciliation.
- Nghiệm thu SIT/UAT theo phạm vi.
- Nghiệm thu một wave triển khai hoặc một pháp nhân.
- Nghiệm thu bộ tài liệu đào tạo hoặc runbook.

Nghiệm thu giai đoạn tạo bằng chứng về việc hoàn thành một phần phạm vi. Nó không tự động xác nhận các giai đoạn sau đã đạt, toàn bộ dự án đã hoàn tất hoặc hệ thống đã sẵn sàng go-live.

### 2.3. Nghiệm thu cuối

Nghiệm thu cuối (final acceptance) là việc xác nhận toàn bộ deliverable và nghĩa vụ thuộc phạm vi nghiệm thu cuối đã đáp ứng điều kiện theo hợp đồng, SOW, change order và tiêu chí dự án.

Phạm vi xem xét thường gồm:

- Deliverable đã cam kết được hoàn thành và có bằng chứng.
- Các giai đoạn/milestone cần thiết đã được nghiệm thu.
- Defect và punch list được xử lý hoặc có quyết định chấp nhận hợp lệ.
- Dữ liệu, báo cáo, quy trình và kiểm soát được xác nhận.
- Hệ thống đã bàn giao cho đơn vị vận hành theo yêu cầu.
- Tài liệu, source/configuration record, license, credential custody và knowledge transfer được bàn giao theo thỏa thuận.
- Đào tạo và hỗ trợ sau triển khai đã hoàn tất theo phạm vi.
- Các nghĩa vụ thương mại/hợp đồng cần thiết được đối chiếu.

Nghiệm thu cuối là quyết định chấp nhận toàn bộ phạm vi theo điều kiện đã thống nhất. Nó không tự động chấm dứt bảo hành, support hoặc các nghĩa vụ tồn tại sau nghiệm thu nếu hợp đồng quy định các nghĩa vụ đó tiếp tục.

## 3. So sánh trực tiếp

| Tiêu chí | Go-live | Nghiệm thu giai đoạn | Nghiệm thu cuối |
|---|---|---|---|
| Câu hỏi chính | Có thể mở hệ thống để vận hành thật không? | Deliverable/giai đoạn này đã đáp ứng tiêu chí chưa? | Toàn bộ phạm vi nghiệm thu cuối đã hoàn thành chưa? |
| Đối tượng | Hệ thống, pháp nhân, site, module hoặc wave | Một deliverable hoặc nhóm công việc | Toàn bộ phạm vi hợp đồng/dự án thuộc final acceptance |
| Trọng tâm | Readiness, rủi ro vận hành, cutover | Chất lượng và tính đầy đủ của deliverable | Hoàn thành tổng thể, bàn giao và nghĩa vụ cuối |
| Bằng chứng | Readiness checklist, reconciliation, test, access, operations readiness | Deliverable, review, test report, acceptance criteria | Tổng hợp nghiệm thu, closure evidence, handover, defect disposition |
| Người quyết định | Go-live authority theo governance | Đại diện nghiệm thu được chỉ định | Đại diện có thẩm quyền ký final acceptance |
| Hệ quả | Cho phép mở giao dịch thật trong phạm vi | Chấp nhận phần deliverable/milestone tương ứng | Xác nhận hoàn tất phạm vi cuối theo điều kiện hợp đồng |
| Có thể còn việc mở? | Có, nếu được kiểm soát và chấp nhận | Có, nếu tiêu chí/contract cho phép và ghi rõ | Chỉ còn nghĩa vụ được phép tồn tại sau nghiệm thu theo hợp đồng |

Không nên dùng một biên bản chung cho cả ba quyết định nếu nội dung, tiêu chí và thẩm quyền khác nhau. Nếu tổ chức dùng chung một cuộc họp hoặc một bộ hồ sơ, cần tách rõ quyết định, phạm vi và chữ ký.

## 4. Mối quan hệ theo vòng đời dự án

Một dự án ERP thường có các giai đoạn: khảo sát, thiết kế, cấu hình/phát triển, migration, kiểm thử, cutover, go-live, Hypercare, bàn giao và đóng dự án. Nghiệm thu giai đoạn có thể diễn ra sau từng deliverable; go-live là một cổng vận hành; nghiệm thu cuối xác nhận tổng thể phạm vi theo hợp đồng.

Ví dụ trình tự:

1. Hoàn thành khảo sát và blueprint → nghiệm thu giai đoạn thiết kế.
2. Hoàn thành cấu hình và SIT → nghiệm thu deliverable cấu hình/kiểm thử theo tiêu chí.
3. Hoàn thành UAT, migration rehearsal và readiness → quyết định Go/No-Go.
4. Mở hệ thống thật → go-live.
5. Theo dõi Hypercare, xử lý issue và bàn giao support → nghiệm thu các deliverable sau go-live nếu có.
6. Hoàn tất punch list, hồ sơ và nghĩa vụ cuối → final acceptance và project closure.

Đây là trình tự tham khảo. Hợp đồng có thể quy định milestone, acceptance window và hồ sơ khác nhau. Cần theo đúng thỏa thuận thực tế, không suy ra thời điểm nghiệm thu từ tên giai đoạn.

## 5. Readiness gate khác acceptance criteria

### 5.1. Readiness gate

Readiness gate xác định điều kiện để cho phép một hoạt động bắt đầu hoặc chuyển sang trạng thái vận hành. Với go-live, gate có thể bao gồm:

- Dữ liệu đủ chính xác để vận hành.
- Quy trình trọng yếu đã được kiểm thử.
- Không còn lỗi Critical chưa xử lý.
- Role và SoD đúng.
- Interface và batch thiết yếu hoạt động.
- Backup/restore, monitoring và support roster sẵn sàng.
- Go-live authority đã xem xét residual risk.

Readiness là câu hỏi “có thể vận hành an toàn trong phạm vi đã định không?”.

### 5.2. Acceptance criteria

Acceptance criteria mô tả điều kiện một deliverable được xem là đáp ứng yêu cầu. Ví dụ với tài liệu integration design:

- Có source/target system và owner.
- Có mapping, data contract và error handling.
- Có security/authentication design.
- Có retry/idempotency và monitoring.
- Có review và approval theo quy trình.

Acceptance là câu hỏi “deliverable này có đáp ứng yêu cầu đã cam kết không?”.

### 5.3. Vì sao không thể dùng thay thế?

Một deliverable thiết kế có thể được nghiệm thu nhưng hệ thống chưa sẵn sàng go-live vì migration chưa đối chiếu. Một hệ thống có thể go-live theo phạm vi giới hạn dù còn một số deliverable khác đang hoàn thiện, nếu governance và hợp đồng cho phép. Hai quyết định cần tiêu chí và bằng chứng riêng.

## 6. Xác định cơ sở nghiệm thu

Trước khi thực hiện bất kỳ nghiệm thu nào, cần xác định bộ tiêu chí có thẩm quyền:

- Hợp đồng, SOW và phụ lục phạm vi.
- Change order đã được phê duyệt.
- Deliverable register và milestone plan.
- Requirement, acceptance criteria và traceability matrix.
- Process design, solution design và configuration baseline.
- Kế hoạch kiểm thử và test result.
- Tiêu chí data reconciliation và cutover.
- Tiêu chuẩn tài liệu, đào tạo và bàn giao.
- Điều kiện bảo hành, support và final acceptance.

Nếu hai tài liệu mâu thuẫn, xử lý theo thứ tự ưu tiên và cơ chế giải quyết tranh chấp đã được quy định trong hợp đồng/governance. Không tự chọn tiêu chí dễ đạt hơn.

## 7. Nghiệm thu giai đoạn theo deliverable

### 7.1. Blueprint và khảo sát

Tiêu chí có thể gồm:

- Phạm vi quy trình và pháp nhân được mô tả.
- As-is/to-be và fit-gap có owner xác nhận.
- Requirement được phân loại và truy nguyên.
- Assumption, dependency và risk được ghi nhận.
- Quyết định thiết kế được phê duyệt.

Không nghiệm thu blueprint chỉ vì tài liệu đủ trang. Phải kiểm tra nội dung có phản ánh đúng nghiệp vụ và quyết định đã thống nhất.

### 7.2. Solution architecture và integration design

Kiểm tra:

- System landscape và boundary.
- Data flow, interface contract và mapping.
- Security, identity và authorization.
- Error handling, retry, idempotency và monitoring.
- Non-functional requirement và khả năng phục hồi.
- Các review/approval cần thiết.

### 7.3. Configuration và development

Kiểm tra:

- Cấu hình đáp ứng requirement đã duyệt.
- Transport/release reference có thể truy nguyên.
- Unit/component test đạt.
- Không có thay đổi ngoài baseline chưa phê duyệt.
- Tài liệu cấu hình và hướng dẫn được cập nhật.

### 7.4. Data migration

Kiểm tra:

- Source-to-target mapping được duyệt.
- Record count, control totals và rejected records được giải thích.
- Master, open items và opening balances đối chiếu theo khóa.
- Không có duplicate hoặc thiếu quan hệ.
- Rerun/idempotency được kiểm chứng.
- Data owner và Finance ký phần thuộc trách nhiệm.

### 7.5. SIT/UAT

Kiểm tra:

- Test scope và expected result được duyệt.
- Coverage bao gồm happy path và ngoại lệ trọng yếu.
- Test evidence truy nguyên được tới build, user, data và document.
- Defect có disposition rõ.
- Process owner ký xác nhận theo phạm vi.

### 7.6. Đào tạo và tài liệu

Kiểm tra:

- Population/role đã xác định.
- Curriculum và learning objective phù hợp.
- Tài liệu đúng version.
- Attendance và assessment có bằng chứng.
- Người chưa đạt có remediation plan.
- Job aid, runbook và knowledge được bàn giao.

## 8. Go-live approval: điều kiện và hồ sơ

Go-live decision cần được chuẩn bị như một cổng riêng. Hồ sơ thường gồm:

- Phạm vi mở: hệ thống, pháp nhân, site, module và quy trình.
- Kết quả cutover và migration reconciliation.
- Smoke test, SIT/UAT và defect summary.
- Security/SoD/access sign-off.
- Integration, batch, monitoring và performance status.
- Operations readiness, support roster và runbook.
- Backup/restore, rollback window và decision deadline.
- Residual risk, workaround và người chấp nhận.
- Go-live recommendation và quyết định của authority.

### 8.1. Kết quả quyết định

- **Go:** các gate bắt buộc đạt và rủi ro còn lại được chấp nhận.
- **Conditional Go:** chỉ dùng khi điều kiện cho phép, không còn hard gate Critical, có workaround và owner.
- **Hold:** cần thêm bằng chứng hoặc xử lý trong cửa sổ còn cho phép.
- **No-Go/Postpone:** chưa đủ điều kiện mở theo kế hoạch.
- **Rollback:** thực hiện phục hồi theo runbook khi đã kích hoạt tiêu chí.

Go-live approval không phải là chứng nhận rằng toàn bộ dự án đã hoàn thành hoặc khách hàng đã nghiệm thu cuối.

## 9. Nghiệm thu cuối toàn dự án

### 9.1. Phạm vi kiểm tra

Final acceptance cần rà soát tổng thể:

- Toàn bộ deliverable trong scope baseline và change order.
- Các nghiệm thu giai đoạn/milestone bắt buộc.
- Defect, deviation và punch list.
- Data reconciliation và báo cáo cuối.
- Hệ thống, quy trình và quyền sau go-live.
- Training, documentation và knowledge transfer.
- Operations handover và support model.
- Warranty/support obligations và vendor responsibilities.
- Hồ sơ thương mại, invoice/payment milestone và tài sản bàn giao theo hợp đồng.

### 9.2. Đối chiếu phạm vi

Sử dụng deliverable register hoặc requirement traceability matrix để đối chiếu:

| Deliverable/requirement | Tiêu chí nghiệm thu | Bằng chứng | Owner | Trạng thái | Biên bản |
|---|---|---|---|---|---|
| Blueprint | Nội dung và quy trình được duyệt | Blueprint, review record | Process owner | Accepted | PA-01 |
| Configuration | Đáp ứng requirement và test | Config baseline, test report | Solution owner | Accepted | PA-02 |
| Migration | Mapping và số dư đối chiếu | Reconciliation pack | Data/Finance | Accepted/Exception | PA-03 |
| UAT | Scenario trọng yếu đạt | Test run, defect summary | Business owner | Accepted | PA-04 |
| Handover | Runbook và support model sẵn sàng | Handover pack | Service owner | Accepted | PA-05 |

Bảng trên là ví dụ cách theo dõi; mã biên bản và trạng thái phải dùng theo hệ thống dự án.

### 9.3. Không nghiệm thu bằng cảm nhận tổng thể

Nhận xét “hệ thống đang chạy tốt” không thay thế việc kiểm tra deliverable. Cần có bằng chứng cho từng nhóm yêu cầu và ghi rõ phần chưa hoàn thành, ngoại lệ hoặc điều kiện còn lại.

## 10. Nghiệm thu có điều kiện và punch list

Một deliverable có thể được chấp nhận có điều kiện nếu hợp đồng/governance cho phép và các vấn đề còn lại không làm mất mục đích chính của deliverable. Cần ghi:

- Hạng mục còn thiếu hoặc defect.
- Mức độ ảnh hưởng và rủi ro.
- Workaround hoặc biện pháp bù.
- Owner chịu trách nhiệm.
- Due date và tiêu chí đóng.
- Người có thẩm quyền chấp nhận.
- Hệ quả nếu không hoàn tất đúng hạn.

Punch list là danh sách công việc còn lại được kiểm soát. Nó không phải cách ghi chung chung để trì hoãn việc xử lý các lỗi trọng yếu.

### 10.1. Không chấp nhận có điều kiện khi

- Dữ liệu tài chính trọng yếu sai hoặc chưa đối chiếu.
- Lỗi có thể gây thanh toán, posting hoặc giao dịch trùng.
- Quyền truy cập vi phạm SoD hoặc vượt pháp nhân.
- Quy trình cốt lõi không thể vận hành.
- Không có workaround an toàn.
- Bằng chứng nghiệm thu không đủ hoặc không truy nguyên được.

### 10.2. Nghiệm thu từng phần

Nếu hợp đồng cho phép nghiệm thu từng phần, phải ghi rõ phần được chấp nhận, phần chưa được chấp nhận và phần không thuộc đợt nghiệm thu đó. Không để biên bản nghiệm thu một module bị hiểu thành nghiệm thu toàn bộ hệ thống.

## 11. Xử lý defect và thay đổi phạm vi

### 11.1. Defect

Defect phải được phân loại theo severity, tác động và điều kiện nghiệm thu. Với mỗi defect, ghi:

- ID, mô tả, bước tái hiện.
- Requirement/test case liên quan.
- Severity và business impact.
- Workaround, owner và due date.
- Fix reference và retest evidence.
- Quyết định đóng, chấp nhận hoặc chuyển punch list.

### 11.2. Change request

Yêu cầu mới phát sinh sau baseline không tự động là defect. Cần xác định:

- Requirement gốc có cam kết hành vi đó không?
- Hành vi hiện tại có khác tiêu chí đã duyệt không?
- Đây là lỗi, làm rõ yêu cầu hay thay đổi phạm vi?
- Có change order hoặc approval không?
- Tác động đến chi phí, lịch, test và nghiệm thu thế nào?

Không dùng change request để né sửa một defect thuộc phạm vi đã cam kết. Cũng không dùng nghiệm thu để đưa thêm yêu cầu chưa được phê duyệt vào phạm vi.

## 12. Thẩm quyền và vai trò nghiệm thu

| Vai trò | Trách nhiệm |
|---|---|
| Project manager | Tổng hợp tiến độ, deliverable, dependency và đề xuất nghiệm thu |
| Delivery/workstream lead | Xác nhận nội dung và bằng chứng deliverable |
| Process owner | Xác nhận quy trình và kết quả nghiệp vụ |
| Data owner/Finance | Xác nhận dữ liệu, số dư và đối soát |
| Security/IAM owner | Xác nhận quyền, SoD và kiểm soát truy cập |
| IT/Integration owner | Xác nhận kỹ thuật, interface và vận hành |
| Operations/service owner | Xác nhận runbook, support model và khả năng tiếp nhận |
| Contract/commercial manager | Đối chiếu điều khoản, milestone và hồ sơ thương mại |
| Customer/project sponsor | Ký nghiệm thu theo thẩm quyền hợp đồng/governance |
| Steering Committee | Quyết định các ngoại lệ hoặc vấn đề vượt thẩm quyền dự án |

Người thực hiện deliverable không nên là người duy nhất xác nhận deliverable đó. Quyền ký nghiệm thu phải căn cứ hợp đồng, ủy quyền và governance; không tự suy ra từ chức danh.

## 13. Quy trình thực hiện nghiệm thu

1. **Xác định phạm vi:** deliverable, milestone, pháp nhân, module và version.
2. **Xác nhận tiêu chí:** đối chiếu hợp đồng, SOW, requirement và acceptance criteria.
3. **Chuẩn bị hồ sơ:** deliverable, test, reconciliation, defect và evidence.
4. **Review nội bộ:** delivery lead kiểm tra tính đầy đủ và chất lượng.
5. **Review bên nhận:** process owner/customer representative kiểm tra nội dung.
6. **Triage ngoại lệ:** ghi defect, punch list, change request và residual risk.
7. **Ra quyết định:** Accept, Accept with conditions, Reject hoặc Hold theo quy định.
8. **Ký biên bản:** đúng đại diện và thẩm quyền.
9. **Theo dõi điều kiện:** owner, due date và bằng chứng đóng.
10. **Cập nhật register:** trạng thái deliverable, milestone và nghĩa vụ liên quan.

### 13.1. Kết quả nghiệm thu

- **Accepted:** đáp ứng tiêu chí.
- **Accepted with conditions:** chỉ dùng khi hợp đồng/governance cho phép và điều kiện được ghi rõ.
- **Rejected:** không đáp ứng tiêu chí.
- **On hold/pending:** chưa đủ bằng chứng hoặc đang chờ review.

Không tự coi im lặng hoặc hết thời gian review là chấp nhận, trừ khi hợp đồng có điều khoản deemed acceptance và các điều kiện áp dụng đã được đáp ứng.

## 14. Hồ sơ nghiệm thu và khả năng truy nguyên

Hồ sơ có thể gồm:

- Acceptance criteria và scope baseline.
- Deliverable register.
- Requirement traceability matrix.
- Design/configuration approval.
- Test plan, test result và defect disposition.
- Migration/reconciliation report.
- Security/access sign-off.
- Training attendance và assessment.
- Runbook, SOP, knowledge và handover record.
- Open issue/punch list.
- Change order và decision log.
- Biên bản nghiệm thu và chữ ký.

Mỗi hồ sơ cần version, ngày, owner, reviewer, approval và liên kết tới deliverable liên quan. Không chỉ lưu bản PDF cuối mà bỏ mất bằng chứng review và lịch sử thay đổi.

## 15. Bàn giao vận hành và nghiệm thu

Bàn giao vận hành có thể là một deliverable riêng hoặc một điều kiện của nghiệm thu cuối. Cần xác định rõ trong hợp đồng và kế hoạch:

- Service catalogue, owner và support boundary.
- L1/L2/L3, vendor contact và SLA/OLA.
- Runbook, monitoring, alert và batch schedule.
- Access matrix và quy trình cấp quyền.
- Backup/restore và disaster recovery.
- Known errors, open issues và workaround.
- License, environment, configuration record và tài liệu kỹ thuật.
- Training và knowledge transfer.
- Service owner acceptance.

Không ký xác nhận bàn giao chỉ vì tài liệu đã gửi. Đội vận hành cần walkthrough, thực hành hoặc xác nhận có thể thực hiện nhiệm vụ trọng yếu.

## 16. Bảo hành, hỗ trợ và nghĩa vụ sau nghiệm thu

Final acceptance không nhất thiết kết thúc mọi nghĩa vụ. Cần đọc điều khoản về:

- Thời điểm bắt đầu và thời hạn bảo hành.
- Phạm vi lỗi được bảo hành.
- SLA hỗ trợ và thời gian phản hồi.
- Điều kiện loại trừ.
- Quy trình mở case và cung cấp evidence.
- Trách nhiệm vendor và khách hàng.
- Nghĩa vụ bảo mật, lưu trữ và xử lý dữ liệu.
- Nghĩa vụ thanh toán/giữ lại thanh toán nếu có.

Không tự mặc định warranty bắt đầu từ ngày go-live hoặc ngày ký nghiệm thu cuối; mốc hiệu lực phải theo hợp đồng. Tương tự, việc nghiệm thu và thanh toán milestone chỉ có quan hệ như điều khoản hợp đồng quy định.

## 17. Đóng dự án sau nghiệm thu cuối

Project closure là hoạt động quản trị để kết thúc dự án sau khi các điều kiện đóng được đáp ứng. Nó thường bao gồm:

- Xác nhận final acceptance.
- Đối chiếu deliverable và change order.
- Đóng hoặc bàn giao issue còn lại theo quyết định hợp lệ.
- Đối chiếu ngân sách, chi phí, invoice và nghĩa vụ thương mại.
- Bàn giao tài sản, license, tài khoản và hồ sơ.
- Giải phóng nguồn lực theo kế hoạch.
- Lưu trữ hồ sơ và decision log.
- Tổng kết lessons learned.
- Chuyển trách nhiệm sang service owner.

Đóng dự án không đồng nghĩa xóa bỏ trách nhiệm bảo hành hoặc hỗ trợ còn hiệu lực. Những nghĩa vụ tiếp tục sau dự án phải có owner và nơi lưu hồ sơ.

## 18. Các tình huống thường gây nhầm lẫn

| Tình huống | Kết luận đúng |
|---|---|
| ERP đã mở giao dịch thật nhưng tài liệu bàn giao chưa đủ | Go-live đã diễn ra; deliverable bàn giao vẫn có thể chưa nghiệm thu |
| UAT đã ký nhưng migration cutover chưa đối chiếu | UAT acceptance không thay thế data readiness/go-live gate |
| Một pháp nhân đã go-live, pháp nhân khác chưa mở | Go-live chỉ áp dụng phạm vi đã phê duyệt |
| Blueprint được nghiệm thu nhưng cấu hình còn chưa hoàn tất | Chỉ nghiệm thu giai đoạn blueprint |
| Hypercare kết thúc nhưng punch list hợp đồng còn mở | Cần xử lý hoặc chấp nhận theo điều khoản; không tự động final acceptance |
| Hệ thống chạy tốt nhưng chưa bàn giao runbook/knowledge | Operational handover có thể chưa đạt |
| Có defect nhỏ sau nghiệm thu | Xử lý theo warranty/support hoặc punch list tùy thỏa thuận |
| Nhà cung cấp gửi hóa đơn milestone | Đối chiếu điều kiện thanh toán trong hợp đồng; không tự coi hóa đơn là bằng chứng nghiệm thu |

## 19. Bài tập vận dụng

### 19.1. Bối cảnh

Một doanh nghiệp triển khai ERP theo ba wave. Wave 1 cho pháp nhân LE01 đã go-live và qua hai tuần Hypercare. Wave 2 cho LE02 đã hoàn tất UAT nhưng chưa chạy cutover rehearsal cuối. Một deliverable integration design đã được review và ký nghiệm thu giai đoạn. Trong khi đó:

- Hai issue Medium trong báo cáo tồn kho còn mở, có workaround đã được process owner chấp nhận.
- Một issue High về interface shipment chưa xác định được trạng thái target sau timeout.
- Runbook vận hành đã gửi nhưng đội support chưa thực hành restore.
- Một số tài liệu đào tạo đã cập nhật nhưng danh sách người chưa đạt assessment chưa được bàn giao.
- Nhà cung cấp đề nghị ký final acceptance và phát hành invoice milestone cuối.

### 19.2. Yêu cầu

1. Xác định trạng thái go-live của LE01 và LE02.
2. Deliverable integration design đã ký có ý nghĩa gì?
3. Có thể ký final acceptance ngay không? Vì sao?
4. Issue nào cần được xử lý hoặc đánh giá trước khi quyết định?
5. Cần bổ sung bằng chứng nào cho operations handover?
6. Phân biệt điều kiện nghiệm thu cuối với điều kiện thanh toán.
7. Đề xuất các bước tiếp theo và người có trách nhiệm.

### 19.3. Gợi ý tự đối chiếu

- LE01 đã go-live trong phạm vi wave 1; việc này không chứng minh toàn dự án hoặc LE02 đã go-live.
- LE02 đã hoàn tất UAT nhưng chưa chạy cutover rehearsal cuối; UAT không thay thế readiness gate. Chưa đủ cơ sở kết luận LE02 sẵn sàng mở.
- Integration design đã được nghiệm thu giai đoạn; chỉ xác nhận deliverable thiết kế theo tiêu chí và phạm vi của biên bản đó.
- Issue High về shipment timeout cần xác định trạng thái target, business transaction và nguy cơ duplicate/mất giao dịch. Không coi là vấn đề nhỏ chỉ vì một phần hệ thống đang chạy.
- Hai issue Medium có thể nằm trong punch list nếu hợp đồng/governance cho phép, có owner, due date, workaround và chấp nhận đúng thẩm quyền.
- Runbook restore chưa được thực hành là khoảng trống operational readiness/handover; cần walkthrough hoặc diễn tập và bằng chứng.
- Danh sách người chưa đạt assessment cần owner, remediation và bàn giao cho service owner.
- Final acceptance chỉ nên xem xét sau khi đối chiếu toàn bộ scope, defect disposition, handover và điều kiện hợp đồng. Invoice milestone phải được xử lý theo điều khoản thanh toán; không tự động suy ra từ việc go-live hoặc nghiệm thu một deliverable.

## 20. Mẫu biểu sử dụng

### 20.1. Mẫu acceptance record

~~~text
ACCEPTANCE ID:
ACCEPTANCE TYPE: PHASE / MILESTONE / FINAL
PROJECT / RELEASE / LEGAL ENTITY:
DELIVERABLE / SCOPE:
CONTRACT / SOW / CHANGE REFERENCE:
ACCEPTANCE CRITERIA:
EVIDENCE REFERENCES:
DEFECTS / PUNCH LIST:
DECISION: ACCEPTED / CONDITIONAL / REJECTED / HOLD
CONDITIONS / OWNER / DUE DATE:
AUTHORIZED SIGNATORY:
DATE / VERSION:
~~~

### 20.2. Mẫu Go-live decision record

~~~text
GO-LIVE SCOPE:
SYSTEM / MODULE / LEGAL ENTITY / SITE:
PLANNED DATE AND TIME:
DATA RECONCILIATION:
SIT / UAT / SMOKE TEST:
SECURITY / ACCESS:
INTEGRATION / OPERATIONS:
BACKUP / RESTORE / ROLLBACK:
OPEN RISKS:
GO-LIVE AUTHORITY:
DECISION: GO / CONDITIONAL GO / HOLD / NO-GO
RATIONALE / CONDITIONS:
~~~

### 20.3. Mẫu final acceptance checklist

~~~text
CONTRACT / SOW SCOPE CONFIRMED:
ALL REQUIRED DELIVERABLES:
PHASE ACCEPTANCE RECORDS:
REQUIREMENT TRACEABILITY:
DATA / RECONCILIATION:
TEST / DEFECT DISPOSITION:
TRAINING / DOCUMENTATION:
OPERATIONS HANDOVER:
OPEN PUNCH LIST / RISK ACCEPTANCE:
WARRANTY / SUPPORT OBLIGATIONS:
COMMERCIAL / FINANCIAL CLOSE:
AUTHORIZED FINAL ACCEPTANCE:
~~~

## 21. Checklist phân biệt và thực hiện nghiệm thu

- [ ] Đã xác định rõ đây là quyết định Go-live, nghiệm thu giai đoạn hay nghiệm thu cuối.
- [ ] Phạm vi hệ thống/pháp nhân/deliverable được ghi rõ.
- [ ] Tiêu chí được lấy từ hợp đồng, SOW, requirement hoặc baseline đã duyệt.
- [ ] Readiness gate được tách khỏi acceptance criteria.
- [ ] Đúng người có thẩm quyền đề xuất, xác nhận và ký.
- [ ] Bằng chứng có version, timestamp và khả năng truy nguyên.
- [ ] Defect, punch list và change request được phân loại đúng.
- [ ] Nghiệm thu có điều kiện chỉ dùng khi được phép và có owner/due date.
- [ ] Data, security, UAT và operational readiness có xác nhận phù hợp.
- [ ] Bàn giao runbook, knowledge, access và support model đã được kiểm chứng.
- [ ] Warranty và nghĩa vụ sau nghiệm thu được làm rõ.
- [ ] Thanh toán milestone được đối chiếu riêng theo hợp đồng.
- [ ] Final acceptance bao phủ toàn bộ phạm vi thuộc nghiệm thu cuối.
- [ ] Decision/acceptance record được lưu và truyền thông đúng bên.
- [ ] Project closure không xóa bỏ nghĩa vụ hỗ trợ/bảo hành còn hiệu lực.

## 22. Ghi nhớ

Go-live, nghiệm thu giai đoạn và nghiệm thu cuối là ba quyết định khác nhau. Go-live cho phép hệ thống phục vụ giao dịch thật trong phạm vi đã phê duyệt và dựa trên readiness gate. Nghiệm thu giai đoạn xác nhận một deliverable hoặc milestone đáp ứng acceptance criteria. Nghiệm thu cuối xác nhận toàn bộ phạm vi cuối và nghĩa vụ liên quan đã hoàn thành theo hợp đồng/governance.

Không dùng một quyết định thay cho quyết định khác. UAT pass không tự động cho phép go-live; go-live không tự động nghiệm thu toàn bộ deliverable; nghiệm thu một giai đoạn không chứng minh dự án đã đóng. Mỗi quyết định cần phạm vi, tiêu chí, bằng chứng, người có thẩm quyền và hệ quả được ghi rõ. Khi phân biệt được các mốc này, dự án ERP có thể kiểm soát cutover, chất lượng deliverable, trách nhiệm hợp đồng, bàn giao vận hành và đóng dự án một cách minh bạch.
