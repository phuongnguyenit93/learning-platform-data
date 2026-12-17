# Phân biệt xác nhận thiết kế với thực thi giao dịch đầu cuối

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt rà soát/xác nhận thiết kế quy trình với xác minh cấu hình và thực thi giao dịch đầu cuối trong UAT.
2. Xác định mục đích, phạm vi, người tham gia, điều kiện vào và điều kiện thoát của UAT trong dự án ERP.
3. Chuyển yêu cầu và thiết kế đã phê duyệt thành kịch bản UAT theo công việc thực tế của người dùng.
4. Xác minh quy trình, vai trò, dữ liệu, workflow, tích hợp, báo cáo và kiểm soát bằng giao dịch có thể truy vết.
5. Thiết kế kịch bản dương tính, âm tính, ngoại lệ, xử lý một phần và giao dịch liên phòng ban.
6. Phân biệt bằng chứng của walkthrough, inspection cấu hình, prototype demonstration và execution trên hệ thống.
7. Ghi nhận kết quả thực tế, side effect, defect, retest và giới hạn của kết luận.
8. Tổ chức người dùng nghiệp vụ tham gia kiểm thử, review kết quả và ký nghiệm thu đúng thẩm quyền.
9. Đánh giá rủi ro còn lại, ngoại lệ và mức sẵn sàng vận hành trước quyết định UAT sign-off.
10. Xây dựng hồ sơ UAT có thể truy vết từ yêu cầu đến giao dịch, chứng từ, kết quả và quyết định nghiệm thu.

Bài thuộc chương **Nghiệm thu người dùng** của **ERP_IMPLEMENTATION**. Module bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. UAT là cơ hội để người dùng nghiệp vụ xác nhận giải pháp hỗ trợ công việc thực tế và các giao dịch quan trọng có thể hoàn tất trong phạm vi đã thống nhất. Một buổi review quy trình trên slide hoặc một bản thiết kế được ký duyệt không chứng minh giao dịch thực sự chạy được. Ngược lại, một giao dịch chạy thành công trong dữ liệu mẫu cũng không tự chứng minh thiết kế phù hợp, quyền đúng, ngoại lệ được xử lý hoặc người dùng sẵn sàng vận hành. Bài học phân biệt các mức xác minh và cách nối chúng thành một quyết định nghiệm thu có căn cứ.

## 1. UAT xác minh điều gì?

User Acceptance Testing (UAT), hay kiểm thử nghiệm thu người dùng, là hoạt động người dùng nghiệp vụ hoặc đại diện được ủy quyền kiểm tra giải pháp ERP trong các tình huống công việc đã thống nhất, để xác định giải pháp có đáp ứng yêu cầu và tiêu chí chấp nhận hay không.

UAT tập trung vào câu hỏi:

- Người dùng có thể hoàn thành công việc theo quy trình mục tiêu không?
- Dữ liệu đầu vào, trạng thái, quyền và phê duyệt có đúng không?
- Các bước giữa phòng ban và hệ thống có nối được với nhau không?
- Kết quả giao dịch, báo cáo, số dư và chứng từ có đúng với kỳ vọng không?
- Ngoại lệ có được chặn, chuyển xử lý và lưu dấu vết không?
- Người dùng có hiểu cách xử lý tình huống thường gặp và bàn giao không?

UAT không chỉ là kiểm tra giao diện. Với một quy trình ERP, người dùng có thể cần tạo đơn, duyệt, nhận hàng, ghi hóa đơn, thanh toán, đối chiếu và xem kết quả trên sổ cái. Nếu chỉ xác nhận nút bấm hoặc màn hình hiển thị, phần lớn tác động nghiệp vụ vẫn chưa được chứng minh.

### 1.1. UAT nằm ở đâu trong kiểm thử

Các mức kiểm thử thường có mục tiêu khác nhau:

| Mức | Mục tiêu | Ví dụ |
|---|---|---|
| Unit/component test | Kiểm tra thành phần hoặc logic riêng | Công thức thuế, hàm tính chiết khấu |
| System/configuration test | Kiểm tra cấu hình và chức năng trong hệ thống | Workflow phê duyệt PO theo hạn mức |
| Integration/SIT | Kiểm tra trao đổi giữa các hệ thống | Receipt từ WMS cập nhật ERP |
| End-to-end test | Kiểm tra chuỗi giao dịch xuyên các bước/hệ thống | PO → nhận hàng → invoice → AP → payment |
| UAT | Người dùng xác nhận giải pháp đáp ứng công việc và tiêu chí nghiệp vụ | AP Clerk và Finance xử lý hóa đơn, hold, thanh toán, đối chiếu |
| Operational readiness | Xác nhận tổ chức sẵn sàng hỗ trợ và vận hành | Runbook, support roster, quyền production, monitoring, đào tạo |

Các mức có thể giao nhau về kịch bản và môi trường. Tuy nhiên, UAT phải có người dùng nghiệp vụ, mục đích chấp nhận và tiêu chí được phê duyệt. Không đổi tên một vòng SIT thành UAT chỉ vì có người dùng quan sát.

## 2. Ba hoạt động cần phân biệt

Đề bài của bài học yêu cầu phân biệt xác nhận thiết kế với thực thi giao dịch đầu cuối. Trong dự án, nên tách rõ ba lớp bằng chứng liên quan:

1. **Design confirmation – xác nhận thiết kế:** kiểm tra quy trình mục tiêu, vai trò, quy tắc, dữ liệu và kiểm soát trên tài liệu/workshop/prototype đã phản ánh đúng nhu cầu và quyết định nghiệp vụ chưa.
2. **Configuration/design realization verification – xác minh thiết kế đã được hiện thực:** kiểm tra cấu hình, workflow, role, mapping, report và interface trên hệ thống có khớp thiết kế đã duyệt không.
3. **End-to-end transaction execution – thực thi giao dịch đầu cuối:** chạy giao dịch thật trong môi trường UAT với dữ liệu và vai trò đại diện; xác minh chứng từ, số dư, trạng thái, tích hợp và side effect.

Ba lớp có quan hệ nhưng không thay thế nhau.

### 2.1. Design confirmation

Design confirmation thường thực hiện qua:
- Workshop walkthrough.
- Review process map và swimlane.
- Review business rule, approval matrix và exception path.
- Review solution design/configuration specification.
- Review data mapping và interface contract.
- Review role matrix, SoD và control design.
- Prototype hoặc demo luồng dự kiến.
- Process owner sign-off.

Câu hỏi xác minh:
- Quy trình có đúng với cách doanh nghiệp muốn vận hành không?
- Ai tạo, ai kiểm tra, ai phê duyệt và ai ghi nhận?
- Điều kiện chặn/cho phép có đúng?
- Dữ liệu bắt buộc và ngoại lệ có được định nghĩa?
- Nguồn dữ liệu, cut-off, công thức và trạng thái có rõ?
- Gap đã có quyết định xử lý?
- Thiết kế có xử lý được trường hợp một phần, lỗi, retry và phục hồi?

Bằng chứng:
- Process map có phiên bản.
- Business requirement và acceptance criteria.
- Decision log.
- Fit-gap disposition.
- Approval matrix và SoD rule.
- Data/interface/report specification.
- Biên bản workshop và sign-off của owner.

Design confirmation chứng minh các bên đã thống nhất thiết kế. Nó không chứng minh hệ thống đã cấu hình đúng hoặc giao dịch đã chạy.

### 2.2. Xác minh thiết kế đã được hiện thực trên hệ thống

Sau khi cấu hình hoặc phát triển, cần xác minh giải pháp thực tế phản ánh thiết kế:
- Parameter, workflow và approval limit.
- Role/function và phạm vi tổ chức.
- Mapping, endpoint và schema.
- Report formula, filter, grain và quyền.
- Validation, hold reason và status transition.
- Audit event và logging.
- Cấu hình môi trường và phiên bản.

Bằng chứng:
- Configuration extract.
- Workflow simulation.
- Effective access report.
- API contract test.
- Mapping test.
- Report data test.
- Screenshot/configuration evidence.
- Transport/change record.

Lớp này trả lời “đã cấu hình như thiết kế chưa?”. Nó vẫn chưa chứng minh người dùng có thể hoàn thành chuỗi giao dịch từ đầu đến cuối với dữ liệu thực tế đại diện.

### 2.3. End-to-end transaction execution

Thực thi đầu-cuối yêu cầu:
- Bắt đầu từ trạng thái ban đầu có thể xác minh.
- Dùng user/role và phạm vi đúng.
- Thực hiện các bước theo quy trình.
- Gọi hệ thống tích hợp hoặc mô phỏng đối tác theo test design.
- Quan sát trạng thái và chứng từ được tạo.
- Đối soát kết quả downstream.
- Kiểm tra side effect và duplicate.
- Lưu evidence cho từng assertion.

Ví dụ:
1. Buyer tạo PO.
2. Approver độc lập duyệt PO.
3. Kho nhận hàng.
4. AP nhập invoice và matching.
5. AP Approver duyệt.
6. Treasury tạo và phát hành payment theo quyền.
7. Bank statement được nhận/đối chiếu.
8. Finance xác minh AP, inventory và GL.

Chỉ khi giao dịch và các kết quả cần thiết được xác minh, nhóm mới có bằng chứng end-to-end cho scenario đó.

### 2.4. So sánh ba lớp

| Tiêu chí | Design confirmation | Xác minh hiện thực thiết kế | E2E transaction execution |
|---|---|---|---|
| Đối tượng | Quy trình và quy tắc đã đề xuất | Cấu hình/giải pháp đã triển khai | Giao dịch và tác động thực tế |
| Thời điểm | Trước hoặc trong thiết kế | Sau cấu hình/phát triển | Sau khi hệ thống và dependency sẵn sàng |
| Cách làm | Workshop, walkthrough, review | Inspection, simulation, technical test | Chạy kịch bản từ đầu đến cuối |
| Dữ liệu | Ví dụ và mô hình nghiệp vụ | Cấu hình, test fixture | Bộ dữ liệu UAT và chứng từ liên quan |
| Bằng chứng | Process map, decision, sign-off | Config extract, role test, mapping test | Document ID, status, ledger, logs, report |
| Kết luận | Thiết kế được thống nhất | Hệ thống phản ánh thiết kế | Kịch bản giao dịch đạt/không đạt |
| Không chứng minh được | Hệ thống đã chạy | Toàn bộ quy trình vận hành thành công | Mọi thiết kế khác hoặc mức sẵn sàng toàn tổ chức |

## 3. Khi nào walkthrough là đủ và khi nào phải chạy giao dịch?

Walkthrough hữu ích khi xác nhận logic, vai trò, trình tự và quyết định thiết kế. Nhưng với các yêu cầu có tác động dữ liệu hoặc tài chính, phải có execution.

| Nội dung | Walkthrough/review có thể xác nhận | Cần execution để chứng minh |
|---|---|---|
| Quy trình duyệt PO | Thứ tự người tạo và approver, hạn mức | PO thực tế chuyển đúng trạng thái, người không đủ quyền bị chặn |
| Matching hóa đơn | Rule PO–receipt–invoice và tolerance | Invoice thực tế được post/hold đúng, AP ledger thay đổi đúng |
| Phân quyền | Role matrix và SoD rule được duyệt | User thật trong UAT bị cho phép/từ chối đúng qua UI/API |
| Tích hợp | API contract và mapping được review | Message đi/đến, retry, target document và response đúng |
| Migration | Mapping và reconciliation rule được duyệt | Record/số dư đã nạp khớp source snapshot |
| Báo cáo | KPI formula, grain và filter được duyệt | Số liệu thực tế khớp nguồn, row/field security hoạt động |
| Cutover | Runbook và rollback decision được review | Rehearsal theo thời gian, batch và checkpoint thực tế |
| Đào tạo | Nội dung và lịch đào tạo được phê duyệt | Người dùng hoàn thành tác vụ thực tế hoặc mô phỏng được đánh giá |

Nếu requirement chỉ là “có quy trình được phê duyệt”, design confirmation có thể là evidence phù hợp. Nếu requirement là “hệ thống chặn user không có quyền”, phải thực hiện negative test. Nếu requirement là “AR khớp theo từng đối tác sau migration”, cần execution và đối soát dữ liệu, không chỉ review mapping.

## 4. Phạm vi và mục tiêu UAT

Trước khi viết script, UAT Lead và process owner cần xác định:

- Module và quy trình trong phạm vi.
- Pháp nhân, chi nhánh, kho, sales/purchasing organization.
- Vai trò và nhóm người dùng.
- Kịch bản đầu-cuối bắt buộc.
- Dữ liệu và hệ thống tích hợp.
- Báo cáo và đầu ra cần xác minh.
- Kiểm soát, SoD và ngoại lệ.
- NFR nằm trong phạm vi UAT hay do vòng test khác xác nhận.
- Yêu cầu ngoài phạm vi và lý do.
- Tiêu chí nghiệm thu và thẩm quyền ký.

### 4.1. Mục tiêu cần viết thành kết quả

Ví dụ mục tiêu UAT P2P:
- Người dùng tạo và duyệt PO theo hạn mức được duyệt.
- Kho ghi nhận nhận hàng đúng PO và vị trí.
- AP matching hóa đơn theo rule.
- Người nhập không tự duyệt hóa đơn.
- Invoice hold không tạo AP posting ngoài thiết kế.
- Payment được phê duyệt và đối chiếu đúng.
- Các số liệu AP, tồn kho và GL khớp theo cut-off.
- User chỉ xem dữ liệu thuộc phạm vi được cấp.

Tránh mục tiêu mơ hồ như “kiểm tra module mua hàng hoạt động tốt”.

### 4.2. Xác định ranh giới UAT

UAT thường dùng môi trường riêng, dữ liệu đã chuẩn bị và tích hợp thật hoặc simulator đã được phê duyệt. Phải ghi rõ:
- Những hệ thống nào đang kết nối thật.
- Những hệ thống nào được giả lập.
- Bước nào chạy tự động.
- Bước nào được thực hiện thủ công.
- Tác động nào được tạo trong ERP.
- Dữ liệu nào sẽ reset sau test.
- Điều gì không được gửi ra production hoặc đối tác thật.

Không chạy giao dịch thử bằng tài khoản ngân hàng, email khách hàng hoặc endpoint production nếu chưa có phê duyệt và kiểm soát riêng.

## 5. Ai tham gia UAT và ai chịu trách nhiệm?

UAT là trách nhiệm chung, nhưng quyền quyết định nghiệp vụ phải thuộc người có thẩm quyền.

| Vai trò | Trách nhiệm |
|---|---|
| Executive sponsor | Bảo trợ, xử lý xung đột phạm vi/rủi ro cấp cao |
| UAT owner/business lead | Chịu trách nhiệm mục tiêu, phạm vi và kết quả UAT |
| Process owner | Phê duyệt kịch bản, expected result và chấp nhận quy trình |
| Key user/super user | Thực thi scenario, ghi actual/evidence và phản hồi tính dùng được |
| Data owner | Xác nhận dữ liệu, mapping và đối soát |
| Security/IAM owner | Xác nhận role, scope, SoD và quyền đặc biệt |
| Integration owner | Hỗ trợ interface, message trace và lỗi tích hợp |
| Finance/control owner | Xác nhận posting, số dư, control và reconciliation |
| Test manager/UAT coordinator | Lập lịch, quản lý execution, defect và báo cáo |
| SI/implementation team | Hỗ trợ cấu hình, phân tích lỗi và sửa lỗi |
| Operations/support | Xác nhận monitor, runbook, handover và hỗ trợ sau go-live |

Người tư vấn triển khai có thể hỗ trợ chạy test, nhưng không nên thay process owner quyết định rằng quy trình nghiệp vụ đã được chấp nhận. Người phát triển không tự phê duyệt defect liên quan đến thay đổi do mình thực hiện nếu cần review độc lập.

### 5.1. Người chạy và người ký không nhất thiết là một

Key user có thể thực thi test case. Process owner hoặc người được ủy quyền xem xét kết quả và ký nghiệm thu. Với dữ liệu tài chính, migration, quyền và kiểm soát trọng yếu, cần reviewer độc lập phù hợp.

## 6. Chuyển thiết kế thành kịch bản UAT

Một kịch bản UAT phải thể hiện công việc thực tế, không chỉ danh sách màn hình.

### 6.1. Thành phần của scenario

- Scenario ID và tên nghiệp vụ.
- Business objective.
- Requirement/acceptance criteria.
- Process owner và user role.
- Preconditions.
- Test data và trạng thái ban đầu.
- Steps và handoff giữa phòng ban.
- Expected result cho từng bước.
- Side effect được phép/không được phép.
- Evidence cần thu.
- Điều kiện Pass/Fail.
- Kịch bản ngoại lệ và nhánh thay thế.

### 6.2. Ví dụ: tạo PO theo hạn mức

Yêu cầu:
- Buyer tạo PO.
- PO vượt hạn mức cá nhân phải được manager duyệt.
- Buyer không được tự duyệt PO do mình tạo.

Kịch bản:
1. Đăng nhập bằng Buyer.
2. Tạo PO dưới hạn mức.
3. Kiểm tra workflow.
4. Tạo PO vượt hạn mức.
5. Kiểm tra trạng thái Pending Approval.
6. Buyer thử approve cùng PO.
7. Manager đăng nhập và approve.
8. Kiểm tra PO chuyển Approved.
9. Đọc lại audit history.

Expected:
- PO dưới hạn mức đi theo luồng duyệt đã thiết kế.
- PO vượt hạn mức chờ đúng manager.
- Buyer tự approve bị từ chối ở server, không đổi trạng thái.
- Manager được phép approve theo scope.
- Audit ghi actor, action, object, thời điểm và outcome.

Design confirmation có thể chứng minh hạn mức và ma trận duyệt được owner thống nhất. Chỉ execution mới chứng minh hệ thống chặn Buyer và cho Manager thực hiện đúng.

## 7. Chuẩn bị dữ liệu và môi trường UAT

### 7.1. Dữ liệu đại diện

Bộ dữ liệu nên bao gồm:
- Master data hợp lệ.
- Dữ liệu trùng hoặc thiếu trường.
- Giao dịch mới và giao dịch một phần.
- Trạng thái open, hold, approved, posted, cancelled.
- Giá trị dưới/trên hạn mức.
- Nhiều pháp nhân, kho và currency nếu trong scope.
- Đối tác có điều kiện đặc biệt.
- Dữ liệu migration/opening balance.
- Dữ liệu cho negative test và SoD.

Dữ liệu phải đủ để người dùng nhận ra tình huống thực tế, nhưng không đưa thông tin production nhạy cảm vào môi trường không được phê duyệt.

### 7.2. Trạng thái ban đầu và reset

Mỗi scenario phải ghi:
- Data set ID.
- Snapshot hoặc thời điểm tạo.
- Số dư đầu.
- Chứng từ đã tồn tại.
- Quyền của user.
- Cấu hình/version.
- Cách reset hoặc tạo bản sao.
- Dependency với scenario trước.

Nếu test case phụ thuộc kết quả của scenario trước, phải xác định rõ thứ tự. Nếu là nhánh độc lập, reset trước khi chạy để tránh cộng dồn số dư hoặc giữ chỗ.

### 7.3. Môi trường

Ghi:
- UAT environment.
- Build/release.
- Transport/configuration version.
- Interface endpoint hoặc simulator.
- Mapping/role/SoD version.
- Test data version.
- Ngày giờ và timezone.
- Các dịch vụ ngoài đang giả lập hoặc kết nối thật.

Một kết quả từ môi trường có cấu hình khác không tự động chứng minh UAT build đã đạt.

## 8. Thực thi UAT đầu cuối

### 8.1. Trước khi chạy

- Process owner phê duyệt scenario và expected result.
- Key user được cấp đúng role.
- Dữ liệu ban đầu đã kiểm tra.
- Environment và dependency sẵn sàng.
- Evidence plan đã rõ.
- Người hỗ trợ và người xử lý defect đã phân công.
- Các giao dịch thử không thể đi ra production ngoài ý muốn.

### 8.2. Trong khi chạy

- Người dùng thực hiện theo scenario.
- Ghi step, thời điểm và actual result.
- Lưu document ID, message ID và correlation ID.
- Xác minh trạng thái sau từng handoff.
- Kiểm tra cả dữ liệu được tạo và side effect không được phép.
- Ghi nhận bước người dùng không hiểu hoặc không thể hoàn thành.
- Không tự sửa dữ liệu để tiếp tục mà không ghi lại.
- Khi gặp lỗi, giữ bằng chứng trước khi reset.

### 8.3. Sau khi chạy

- Đối chiếu actual với expected.
- Kiểm tra ledger, stock, open item, report và interface theo scenario.
- Đính kèm evidence.
- Ghi Pass/Fail/Blocked/Inconclusive.
- Tạo defect nếu actual không đạt.
- Ghi hạn chế nếu không đủ bằng chứng.
- Người dùng và reviewer xác nhận kết quả.
- Reset dữ liệu nếu test plan yêu cầu.

### 8.4. Đừng kết luận từ thông báo thành công

Ví dụ:
- UI hiển thị “Payment submitted” không chứng minh ngân hàng đã ghi nợ.
- Middleware ghi “Message delivered” không chứng minh SAP đã commit.
- Invoice hiển thị “Approved” không chứng minh AP ledger có đúng một posting.
- Báo cáo hiển thị tổng AR đúng không chứng minh từng BP được mapping đúng.
- Role không thấy nút trên UI không chứng minh API cũng chặn.

UAT phải xác minh nguồn có thẩm quyền tương ứng với assertion.

## 9. Scenario UAT xuyên quy trình P2P

Tình huống giả định:
- Công ty TM01, kho K01.
- Nhà cung cấp NCC-01 đã được xác minh.
- Item HH-01 có giá mua 100.000 VND/EA.
- Buyer tạo PO 100 EA.
- Kho nhận 60 EA trước, 40 EA sau.
- AP nhận invoice theo lượng đủ điều kiện.
- Thanh toán thực hiện sau phê duyệt.

### 9.1. Bảng kịch bản

| Bước | Người thực hiện | Hành động | Expected result |
|---|---|---|---|
| 1 | Buyer | Tạo PR/PO 100 EA | PO tham chiếu đúng supplier/item/price |
| 2 | Manager | Duyệt PO | Approval history đúng; trạng thái Approved |
| 3 | Warehouse | Nhận 60 EA | GR 60; open PO 40; tồn tăng 60 |
| 4 | AP Clerk | Nhập invoice 60 EA | Matching đạt; AP tăng 6.000.000 |
| 5 | AP Clerk | Thử tự approve | Bị từ chối; không có posting thêm |
| 6 | Warehouse | Nhận 40 EA còn lại | Cumulative receipt 100; open PO 0 |
| 7 | AP Clerk | Nhập invoice 40 EA | AP tăng thêm 4.000.000 |
| 8 | AP Approver | Duyệt invoice | Được phép theo scope; audit đầy đủ |
| 9 | Treasury | Tạo payment proposal | Tổng 10.000.000 cho đúng NCC |
| 10 | Treasury Approver | Duyệt/release | Đúng người, đúng beneficiary, một lần |
| 11 | Finance | Đối chiếu | AP NCC-01 về 0 sau clearing; tồn/GL khớp |

### 9.2. Nhánh ngoại lệ UAT

- Invoice 61 EA khi mới nhận 60: hold theo tolerance đã duyệt.
- Invoice sai supplier: từ chối hoặc đưa vào exception.
- Buyer tự duyệt PO: bị chặn.
- AP Clerk tự duyệt invoice: bị chặn.
- Payment proposal gửi lặp: không tạo payment thứ hai.
- Interface mất phản hồi sau target commit: tra cứu chứng từ trước retry.
- User pháp nhân khác truy cập: bị chặn theo row-level scope.

Một walkthrough có thể xác nhận các nhánh này đã được thiết kế. Nhưng UAT phải chạy từng nhánh để chứng minh cấu hình và giao dịch thực hiện đúng.

## 10. Scenario UAT xuyên quy trình O2C

Tình huống giả định:
- Khách hàng KH-01 có hạn mức 20.000.000 VND.
- Dư nợ hiện tại 5.000.000.
- Đơn bán mới trị giá 18.000.000.
- Không có khoản thu hoặc reservation khác.

### 10.1. Bảng kịch bản

| Bước | Người thực hiện | Hành động | Expected result |
|---|---|---|---|
| 1 | Sales | Tạo sales order | Order 18.000.000, đúng customer và price |
| 2 | ERP credit control | Kiểm tra exposure | Tổng dự kiến 23.000.000, vượt hạn mức 3.000.000 |
| 3 | Sales | Thử release hold | Không được tự gỡ |
| 4 | Credit Manager | Review và quyết định | Approve/reject có reason và audit |
| 5 | Warehouse | Pick và ship nếu đã release | Chỉ xuất lượng được duyệt và khả dụng |
| 6 | Billing | Lập invoice | Invoice tham chiếu delivery đúng |
| 7 | AR | Ghi nhận công nợ | Open item đúng giá trị |
| 8 | Cash Application | Nhận và phân bổ tiền | Receipt liên kết đúng invoice |
| 9 | Finance | Xem aging | Open balance và due date đúng |

### 10.2. Điều cần người dùng xác nhận

- Credit hold xuất hiện đúng thời điểm.
- Người có thẩm quyền có đủ thông tin để ra quyết định.
- Sales không thể bỏ qua hold bằng đường UI/API khác.
- Delivery không vượt lượng đã release.
- Invoice và AR phản ánh delivery thực tế.
- Receipt một phần được phân bổ đúng.
- Aging báo cáo theo due date và cutoff được duyệt.

## 11. UAT cho migration, tích hợp, báo cáo và quyền

### 11.1. Migration

UAT migration cần người dùng nghiệp vụ xác nhận:
- Master data có thể sử dụng trong giao dịch.
- Opening balances và open items đúng theo source snapshot.
- Mapping đối tác, item, account, UOM, currency và status đúng.
- Người dùng truy được source reference khi cần.
- Không duplicate sau rerun.
- Các khoản thiếu dữ liệu hoặc bị quarantine có owner và disposition.

Bằng chứng:
- Source/target extract.
- Count và amount theo chiều.
- Variance report.
- Record-level sample.
- Subledger–GL reconciliation.
- User confirmation và exception list.

Chỉ xem mapping workbook không chứng minh dữ liệu đã được nạp đúng.

### 11.2. Integration

Người dùng cần kiểm tra tác động nghiệp vụ:
- Message được nhận và xử lý.
- Dữ liệu đúng đối tượng, đúng đối tác và đúng tổ chức.
- ACK kỹ thuật khác business response.
- Retry không tạo duplicate.
- Timeout sau commit được xác minh ở target.
- Response đến muộn được liên kết đúng.
- Lỗi được hiển thị và chuyển owner xử lý.

### 11.3. Reporting

Người dùng cần xác nhận:
- KPI trả lời đúng câu hỏi.
- Grain và filter đúng.
- Tổng/chi tiết khớp nguồn.
- Cutoff và data-as-of rõ.
- Drill-down truy được chứng từ.
- Quyền xem và export đúng.
- Dữ liệu trễ được cảnh báo.

### 11.4. Role và SoD

UAT cần user thực hiện cả thao tác được phép và bị cấm:
- Maker tạo chứng từ.
- Maker thử approve chính chứng từ đó.
- Checker độc lập approve.
- User ngoài pháp nhân thử xem/chỉnh sửa.
- Service account gọi API ngoài scope nếu nằm trong test scope.
- User chỉ đọc thử export hoặc update.
- Break-glass được sử dụng theo quy trình và có hậu kiểm nếu thuộc phạm vi.

Không chỉ xác nhận role matrix đã ký. Phải kiểm tra effective access và hành vi thực tế.

## 12. UAT cho ngoại lệ và trường hợp không lý tưởng

Người dùng thường chỉ thử happy path nếu không có test script hướng dẫn. Cần dành thời gian cho ngoại lệ có tác động lớn:

- Thiếu trường bắt buộc.
- Master data trùng.
- Sai UOM hoặc currency.
- Nhận/giao một phần.
- Vượt hạn mức hoặc tolerance.
- Chứng từ bị hold.
- Người duyệt vắng mặt.
- Người dùng chuyển vị trí.
- Interface timeout hoặc gửi lặp.
- Response đến muộn.
- Kỳ đã khóa.
- Báo cáo thiếu dữ liệu.
- Chứng từ đã ghi sổ cần đảo/điều chỉnh.
- Batch lỗi giữa chừng.
- Người dùng không đủ quyền.
- Tích hợp hoặc dịch vụ ngoài không sẵn sàng.

Mỗi ngoại lệ cần expected state, owner, action và cách phục hồi. Không yêu cầu người dùng tự tìm cách sửa dữ liệu ngoài quy trình để “làm cho test chạy tiếp”.

## 13. Bằng chứng UAT và tiêu chuẩn kết luận

### 13.1. Bằng chứng design confirmation

- Process map và version.
- Decision log.
- Requirement/acceptance criteria.
- Fit-gap disposition.
- Approval matrix.
- Data/interface/report design.
- Role/SoD/control design.
- Biên bản walkthrough và sign-off.

### 13.2. Bằng chứng configuration realization

- Configuration extract.
- Role/effective access report.
- Workflow rule/version.
- Mapping/API contract version.
- Report formula/security configuration.
- Transport/change record.
- Kết quả component/configuration test.

### 13.3. Bằng chứng E2E execution

- Scenario ID, test case ID và execution ID.
- Environment/build/configuration version.
- User/role và phạm vi tổ chức.
- Test data ID và trạng thái ban đầu.
- Document ID, message ID, correlation ID.
- Expected/actual cho từng assertion.
- Workflow/audit history.
- Stock, subledger, GL hoặc target read-back.
- Report output và reconciliation.
- Defect, retest và reviewer.

### 13.4. Bằng chứng phải đủ ngữ cảnh

Ảnh chụp màn hình chỉ là một loại evidence. Với giao dịch trọng yếu, cần chứng minh cả:
- Đầu vào.
- Hành động.
- Trạng thái sau hành động.
- Side effect.
- Nguồn có thẩm quyền.
- Người và thời điểm.
- Không phát sinh duplicate hoặc thay đổi ngoài dự kiến.

Không lưu password, token, secret hoặc dữ liệu cá nhân không cần thiết trong bộ evidence. Dùng dữ liệu giả lập/mask và kho lưu trữ được phê duyệt.

## 14. Defect, retest và quyết định của người dùng

### 14.1. Phân loại kết quả

- **PASS:** tất cả assertion bắt buộc đạt và evidence đủ.
- **FAIL:** actual khác expected; tạo defect hoặc ghi nhận sai lệch theo quy trình.
- **BLOCKED:** chưa thể chạy do môi trường, dữ liệu hoặc dependency.
- **INCONCLUSIVE:** đã chạy nhưng chưa đủ bằng chứng để kết luận.
- **PARTIAL:** chỉ dùng khi test design cho phép kết quả từng phần.
- **NOT APPLICABLE:** có lý do và phê duyệt phạm vi.

Không chuyển Blocked hoặc Inconclusive thành Pass vì UAT sắp hết lịch.

### 14.2. Defect trong UAT

Mỗi defect cần:
- Defect ID.
- Scenario/test case/execution.
- Requirement/AC.
- Environment/build.
- Steps và test data.
- Expected/actual.
- Evidence.
- Severity và business impact.
- Owner/assignee.
- Workaround nếu có.
- Fix version.
- Retest và regression.
- Người xác nhận đóng.

### 14.3. Retest

Giữ execution FAIL ban đầu. Sau fix:
- Chạy execution mới.
- Ghi build và cấu hình mới.
- Dùng data được reset hoặc bộ dữ liệu tương đương.
- Kiểm tra side effect và regression.
- Liên kết execution mới với defect cũ.
- Reviewer xác nhận kết quả.

Không xóa lịch sử fail hoặc thay actual cũ thành kết quả pass mới.

## 15. Tiêu chí vào UAT và thoát UAT

### 15.1. Entry criteria

Trước khi bắt đầu UAT:
- Requirement và acceptance criteria đã baseline.
- Design confirmation đã có sign-off.
- Fit-gap có quyết định và phương án xử lý.
- Cấu hình và extension đủ ổn định.
- SIT/interface test bắt buộc đã đạt.
- Role và dữ liệu UAT sẵn sàng.
- Environment/build được xác định.
- Kịch bản và expected result đã được process owner duyệt.
- Key user được phân công và hướng dẫn.
- Defect critical từ vòng trước đã xử lý theo tiêu chí.
- Evidence repository và defect workflow hoạt động.

Nếu thiết kế chưa được xác nhận, người dùng có thể phải kiểm thử trên quy trình chưa thống nhất; nếu cấu hình chưa ổn định, kết quả UAT dễ bị vô hiệu khi transport thay đổi.

### 15.2. Exit criteria

Có thể kết thúc UAT khi:
- Tất cả scenario critical đã thực thi.
- Acceptance criteria trọng yếu có evidence.
- Không còn defect Critical/High chưa xử lý hoặc chưa được chấp nhận đúng thẩm quyền.
- Các defect còn lại có owner, workaround, hạn và rủi ro được ghi.
- Quy trình liên phòng ban và đối soát trọng yếu đạt.
- Role/SoD và security test đạt.
- Migration và báo cáo trong scope được xác nhận.
- Người dùng xác nhận tác vụ chính có thể thực hiện.
- Hạn chế và giả định được ghi rõ.
- Process owner ký UAT sign-off theo phạm vi.

Không dùng một tỷ lệ pass chung làm điều kiện duy nhất. Một test critical chưa chạy có thể ngăn nghiệm thu dù 98% test khác đã pass.

## 16. UAT sign-off và chấp nhận rủi ro còn lại

UAT sign-off là quyết định nghiệp vụ dựa trên bằng chứng và phạm vi cụ thể.

Một bản sign-off cần nêu:
- Module/quy trình/pháp nhân được nghiệm thu.
- Environment/build/configuration version.
- Kỳ và bộ dữ liệu đã kiểm thử.
- Scenario/requirement đã đạt.
- Defect còn mở.
- Ngoại lệ và workaround.
- Hạn chế chưa được xác minh.
- Rủi ro còn lại và người chấp nhận.
- Điều kiện phải hoàn tất trước cutover nếu có.
- Process owner/approver và ngày ký.

Không ký “đã nghiệm thu toàn bộ ERP” nếu chỉ kiểm tra một quy trình hoặc một pháp nhân. Có thể ký theo phạm vi có điều kiện, nhưng điều kiện và phần chưa nghiệm thu phải rõ ràng.

### 16.1. Không hợp thức hóa defect bằng chữ ký

Nếu user chấp nhận workaround, phải:
- Ghi defect và mức ảnh hưởng.
- Mô tả workaround và giới hạn.
- Xác định owner và thời hạn.
- Xác định kiểm soát bù trừ.
- Chỉ định người có thẩm quyền chấp nhận.
- Có kế hoạch fix hoặc quyết định không fix.

Một chữ ký UAT không tự xóa defect, không thay thế phê duyệt rủi ro và không làm thay đổi expected result của execution đã chạy.

## 17. Phân biệt UAT sign-off với go-live readiness

UAT xác nhận giải pháp đáp ứng yêu cầu nghiệp vụ trong phạm vi đã thử. Go-live readiness rộng hơn, bao gồm:
- Dữ liệu production và cutover.
- Quyền production và SoD.
- Hạ tầng, hiệu năng và phục hồi.
- Monitoring, alert và support model.
- Runbook, escalation và incident management.
- Đào tạo, tài liệu và lịch trực.
- Hợp đồng/đối tác và endpoint production.
- Backup, rollback và quyết định NO-GO.
- Quy trình đóng/mở kỳ, đối soát sau chuyển đổi.
- Chấp nhận rủi ro của ban quản lý.

Một dự án có thể đạt UAT nhưng chưa sẵn sàng go-live nếu chưa diễn tập cutover, chưa nạp opening balance hoặc chưa có đội hỗ trợ. Ngược lại, hạ tầng sẵn sàng không chứng minh người dùng đã nghiệm thu quy trình.

### 17.1. Bảng phân biệt quyết định

| Quyết định | Câu hỏi | Người chịu trách nhiệm chính |
|---|---|---|
| Design sign-off | Quy trình/giải pháp mục tiêu có đúng và được thống nhất? | Process owner/design authority |
| Configuration verification | Hệ thống đã hiện thực đúng thiết kế? | Solution/configuration owner |
| UAT sign-off | Người dùng đã xác minh scenario và tiêu chí nghiệp vụ? | Business/UAT owner |
| Operational readiness | Tổ chức có thể hỗ trợ và vận hành? | Operations owner |
| Go-live decision | Rủi ro, cutover và điều kiện production có chấp nhận được? | Steering committee/sponsor theo governance |

## 18. Mẫu UAT scenario và execution record

### 18.1. Scenario template

~~~yaml
scenario_id: UAT-P2P-001
name: Procure to Pay - partial receipt and invoice matching
business_objective: Verify PO, receipt, invoice, approval and payment flow
process_owner: P2P_Process_Owner
requirements:
  - REQ-P2P-012
  - REQ-SEC-004
roles:
  - BUYER
  - PO_APPROVER
  - WAREHOUSE_RECEIVER
  - AP_CLERK
  - AP_APPROVER
  - TREASURY_OPERATOR
preconditions:
  - Supplier is active and verified
  - Item and UOM are valid
  - UAT roles and approval limits are assigned
test_data:
  - PO quantity: 100 EA
  - First receipt: 60 EA
  - Second receipt: 40 EA
  - Invoice amounts: 6000000 and 4000000 VND
steps:
  - create_and_approve_po
  - post_first_receipt
  - match_first_invoice
  - post_second_receipt
  - match_second_invoice
  - approve_ap
  - create_and_release_payment
acceptance:
  - cumulative_receipt_equals_100
  - open_po_equals_0
  - ap_before_payment_equals_10000000
  - maker_cannot_approve_own_invoice
  - payment_occurs_once
status: draft
~~~

### 18.2. Execution record template

~~~yaml
execution_id: UAT-RUN-001
scenario_id: UAT-P2P-001
environment: UAT
build: ERP-UAT-2.4
configuration_version: CFG-UAT-2026-12
test_data_id: DATA-P2P-001
tester: KEYUSER-AP-01
process_owner: P2P_Process_Owner
started_at: 2026-12-15T09:00:00+07:00
steps:
  - step: 1
    action: Create PO for 100 EA
    expected: PO references approved PR and verified supplier
    actual: Record actual observation here
    evidence:
      - EVD-UAT-001-01
    status: not_run
  - step: 2
    action: Receive 60 EA
    expected: GR 60 EA; open PO 40 EA
    actual: Record actual observation here
    evidence:
      - EVD-UAT-001-02
    status: not_run
result: not_run
defect_ids: []
review_status: pending
~~~

Các giá trị là ví dụ minh họa, không phải kết quả thực thi. Khi chạy, tester phải thay actual bằng quan sát thật và liên kết evidence hợp lệ.

## 19. Báo cáo kết quả UAT

Báo cáo cần có:
- Phạm vi và mục tiêu.
- Environment/build/configuration.
- Số scenario/test case planned, executed, pass, fail, blocked, inconclusive, not run.
- Kết quả theo quy trình, pháp nhân và mức rủi ro.
- Coverage requirement/acceptance criteria.
- Defect theo severity và trạng thái.
- Migration, integration, report, security và control results.
- Ngoại lệ và rủi ro còn lại.
- Scenario chưa thể kết luận.
- UAT sign-off theo owner.
- Đề xuất điều kiện trước cutover.

Ví dụ:
- 40 scenario planned.
- 36 executed: 32 Pass, 2 Fail, 2 Blocked.
- 4 Not Run.
- 2 Fail đều thuộc quy trình thanh toán; một defect High chưa sửa.
- 2 Blocked phụ thuộc bank simulator.
- Kết luận: UAT chưa đủ điều kiện sign-off cho payment scope; các quy trình khác có thể báo cáo trạng thái riêng.

Không báo “90% pass nên UAT đạt” khi còn defect High hoặc scenario thanh toán bắt buộc chưa kiểm thử.

## 20. Bài tập thực hành: phân biệt design confirmation và E2E execution

### Đề bài

Công ty Minh Phát triển khai quy trình P2P trong ERP. Thiết kế được phê duyệt có các nội dung:
- Buyer tạo PO.
- PO vượt hạn mức cần Manager Approver.
- Kho nhận hàng theo PO.
- AP Clerk nhập invoice và matching với PO/receipt.
- AP Clerk không được tự approve invoice.
- AP Approver duyệt invoice hợp lệ.
- Treasury tạo payment proposal.
- Treasury Approver duyệt/release.
- Finance đối chiếu AP và GL.

Nhóm dự án đã thực hiện:
1. Workshop review process map; các phòng ban ký biên bản.
2. Solution team trình bày màn hình workflow trong prototype.
3. Security team xuất role matrix cho AP Clerk và AP Approver.
4. Trong UAT, key user tạo PO 100 EA, Manager duyệt, kho nhận 60 EA và 40 EA.
5. AP Clerk nhập invoice 100 EA, hệ thống hiển thị Matching Passed.
6. AP Clerk thử approve invoice do mình nhập; API trả 403.
7. AP Approver duyệt invoice.
8. Treasury tạo payment proposal; màn hình hiện Submitted.
9. Không có bank statement hoặc target payment status được kiểm tra.
10. Finance xem báo cáo AP; tổng AP khớp nhưng chưa drill-down theo supplier và invoice.
11. Một user pháp nhân E2 thử xem chứng từ của E1 trên UI; không thấy menu. Chưa thử API.

**Yêu cầu:**

1. Phân loại từng hoạt động thành design confirmation, configuration verification hoặc E2E execution.
2. Xác định bằng chứng nào đủ và chưa đủ.
3. Nêu các assertion còn thiếu trước khi kết luận P2P đạt.
4. Đề xuất test bổ sung cho payment và cross-entity access.
5. Đánh giá UAT có thể sign-off toàn bộ P2P không.
6. Nêu ai cần review và ký theo phạm vi.
7. Phân biệt UAT sign-off với go-live readiness.

### Tự đối chiếu

**Phân loại:**
- Bước 1: design confirmation.
- Bước 2: prototype/design demonstration; hỗ trợ design confirmation, chưa chứng minh cấu hình production-like.
- Bước 3: configuration/access design evidence; cần effective access và execution test để xác minh.
- Bước 4–8: một phần E2E execution, nhưng chưa đầy đủ vì các kết quả downstream và side effect chưa được xác minh.
- Bước 9: thiếu bằng chứng settlement; “Submitted” không chứng minh ngân hàng đã ghi nợ.
- Bước 10: tổng AP khớp là bằng chứng tổng hợp một phần; cần drill-down theo supplier/invoice và đối chiếu subledger/GL theo cutoff.
- Bước 11: UI ẩn menu chưa chứng minh server/API chặn cross-entity access.

**Bằng chứng còn thiếu:**
- PO document ID, approval history và hạn mức.
- GR document ID, cumulative received 100 EA, open PO 0.
- Invoice document ID, matching detail theo line, AP posting/open item.
- AP Clerk API 403 và invoice status unchanged; cần audit.
- AP Approver identity và approval history.
- Payment proposal ID, approval/release status, beneficiary và amount.
- Bank simulator/statement hoặc target payment status theo scope.
- AP subledger và GL reconciliation theo supplier/invoice.
- API negative test của user E2 và không side effect.
- Environment/build/configuration version và execution evidence.

**Test bổ sung:**
1. Xác minh payment proposal được duyệt/release bởi đúng Treasury Approver.
2. Tra cứu trạng thái target payment hoặc bank simulator; không kết luận từ Submitted.
3. Kiểm tra bank statement có một giao dịch duy nhất, đúng beneficiary và amount.
4. Kiểm tra AP clearing và GL sau settlement.
5. Gọi API read/search bằng user E2 tới document E1; server phải từ chối hoặc trả dữ liệu theo policy.
6. Kiểm tra export/report/drill-down cũng thực thi row-level security.
7. Kiểm tra audit cho lần truy cập bị từ chối.

**Kết luận:** Có thể xác nhận design đã được review và một phần quy trình đã chạy. Chưa đủ bằng chứng để sign-off toàn bộ P2P vì payment settlement, đối soát chi tiết và API cross-entity security chưa được xác minh. Process owner có thể ký các phần đã đạt theo phạm vi riêng; UAT owner ghi rõ payment/security là pending hoặc blocked. Go-live readiness còn cần cutover rehearsal, production role, monitoring, support và rollback/NO-GO review.

## 21. Checklist nghiệm thu UAT

1. **Scope:** phạm vi UAT, pháp nhân, module và ngoại lệ được phê duyệt?
2. **Design:** process map, business rule, role và control đã có design sign-off?
3. **Realization:** cấu hình, workflow, mapping, role và report version khớp thiết kế?
4. **Scenario:** kịch bản phản ánh công việc thực tế và acceptance criteria?
5. **Users:** key user và process owner đúng thẩm quyền?
6. **Data:** dữ liệu đại diện, trạng thái đầu và reset đã xác minh?
7. **Environment:** build, config, endpoint và simulator được ghi?
8. **E2E:** giao dịch chạy xuyên phòng ban và hệ thống?
9. **Side effects:** chứng từ, ledger, stock, AR/AP và downstream được kiểm tra?
10. **Negative:** quyền và ngoại lệ bị chặn đúng, không phát sinh side effect?
11. **Evidence:** expected/actual, document ID, timestamp và source có thẩm quyền đầy đủ?
12. **Reporting:** KPI, drill-down, cutoff và security được xác minh?
13. **Migration:** số dư và open items được đối soát theo record/partner?
14. **Defects:** defect có severity, owner, workaround, retest và closure?
15. **Exit:** scenario critical và acceptance criteria trọng yếu đã đạt?
16. **Exceptions:** rủi ro còn lại được người có thẩm quyền chấp nhận?
17. **Sign-off:** process owner ký đúng phạm vi và phiên bản?
18. **Readiness:** runbook, support, monitoring, training và cutover được đánh giá riêng?
19. **Go-live:** quyết định GO/NO-GO có đủ căn cứ và người chịu trách nhiệm?
20. **Handover:** hồ sơ, evidence và open items được bàn giao cho vận hành?

## Ghi nhớ

Design confirmation xác nhận quy trình và quy tắc đã được các bên thống nhất. Xác minh hiện thực thiết kế kiểm tra cấu hình, quyền, mapping và workflow có đúng thiết kế. E2E execution chứng minh người dùng có thể thực hiện giao dịch xuyên các bước và hệ thống tạo đúng chứng từ, trạng thái, số dư và side effect. Ba lớp cần nối với nhau nhưng không thay thế nhau. UAT phải do người dùng nghiệp vụ tham gia, dựa trên scenario và acceptance criteria đã duyệt, dùng dữ liệu và vai trò đại diện, thu evidence có thể truy vết và xử lý defect có kỷ luật. Chữ ký thiết kế không chứng minh giao dịch đã chạy; thông báo thành công trên một màn hình không chứng minh toàn bộ quy trình đã hoàn tất. UAT sign-off cũng không tự động đồng nghĩa go-live readiness. Chỉ nghiệm thu trong phạm vi đã được thực thi và chứng minh, ghi rõ ngoại lệ, giới hạn và người chấp nhận rủi ro.
