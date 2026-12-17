# Punch list còn lại cùng chủ sở hữu và thời hạn xử lý

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định punch list trong giai đoạn nghiệm thu và đóng dự án ERP.
2. Phân biệt punch list với defect log, risk register, change request và backlog vận hành.
3. Mô tả từng tồn tại bằng tiêu chí hoàn tất có thể kiểm chứng.
4. Gán một chủ sở hữu chịu trách nhiệm cuối, người thực hiện, người xác nhận và thời hạn cụ thể cho từng hạng mục.
5. Phân loại mức độ ảnh hưởng, xác định hạng mục chặn nghiệm thu và hạng mục có thể chấp nhận có điều kiện.
6. Theo dõi phụ thuộc, tuổi tồn, quá hạn, bằng chứng đóng và quy trình escalation.
7. Kiểm soát hạng mục còn mở khi bàn giao cho vận hành, nhà cung cấp hoặc giai đoạn bảo hành.
8. Xây dựng punch list đủ tin cậy để hỗ trợ quyết định nghiệm thu, quyết toán và đóng dự án.

Bài thuộc chương **Nghiệm thu và đóng dự án** của module **ERP_IMPLEMENTATION**. Một dự án ERP đi qua lựa chọn giải pháp, khảo sát chênh lệch, cấu hình quy trình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi và hỗ trợ vận hành. Khi đến giai đoạn nghiệm thu, thường vẫn còn một số hạng mục chưa hoàn tất: lỗi nhỏ, tài liệu cần cập nhật, báo cáo cần chỉnh, người dùng cần đào tạo bổ sung, cấu hình cần xác minh hoặc một phụ thuộc từ nhà cung cấp chưa được giải quyết. Nếu các tồn tại này chỉ nằm trong email, biên bản họp hoặc trí nhớ của từng nhóm, dự án khó xác định việc gì còn mở, ai chịu trách nhiệm và khi nào có thể đóng.

Punch list là danh sách có kiểm soát các hạng mục còn lại cần hoàn tất, xác minh hoặc được chấp nhận có điều kiện trước/sau nghiệm thu. Mỗi dòng phải có mô tả rõ, tác động, mức ưu tiên, một chủ sở hữu chịu trách nhiệm cuối, người thực hiện, thời hạn, phụ thuộc, tiêu chí hoàn tất và bằng chứng đóng. Punch list giúp ban chỉ đạo và chủ nghiệp vụ quyết định dự án đã đủ điều kiện nghiệm thu hay cần giữ lại một phần phạm vi.

## 1. Punch list là gì và dùng khi nào?

### 1.1. Định nghĩa

Punch list là danh sách hữu hạn các công việc hoặc tồn tại còn mở được ghi nhận trong quá trình kiểm tra hoàn tất, nghiệm thu và bàn giao. Các hạng mục có thể liên quan đến:

- Cấu hình quy trình hoặc vai trò cần hoàn tất.
- Sai lệch dữ liệu cần sửa và đối soát lại.
- Defect còn tồn tại sau SIT/UAT hoặc cutover.
- Báo cáo, biểu mẫu, giao diện hoặc tích hợp cần điều chỉnh.
- Tài liệu vận hành, runbook hoặc hướng dẫn người dùng chưa hoàn chỉnh.
- Đào tạo bổ sung cho nhóm người dùng hoặc quản trị viên.
- Bằng chứng kiểm thử, phê duyệt hoặc biên bản cần bổ sung.
- Công việc bàn giao cho đội vận hành hoặc nhà cung cấp.

Punch list không phải danh sách ghi chú chung. Mỗi hạng mục cần mô tả được trạng thái hiện tại, kết quả cần đạt và cách chứng minh đã hoàn tất.

### 1.2. Thời điểm lập và cập nhật

Punch list có thể được tạo từ các giai đoạn kiểm thử, cutover rehearsal, go-live, Hypercare và nghiệm thu cuối. Đến thời điểm nghiệm thu, các danh sách liên quan phải được rà soát và hợp nhất theo quy tắc quản lý đã thống nhất.

Các điểm kiểm soát thường gồm:

1. Trước UAT sign-off: ghi nhận lỗi, thiếu sót và điều kiện chưa đạt.
2. Trước go/no-go: xác định tồn tại nào chặn chuyển đổi hoặc cần quyết định rủi ro.
3. Trong Hypercare: bổ sung vấn đề mới, theo dõi xử lý và xác nhận vận hành.
4. Trước nghiệm thu: chốt danh sách còn mở, mức độ, owner, due date và đề xuất xử lý.
5. Khi đóng dự án: xác định hạng mục đã đóng, hạng mục chuyển sang vận hành/bảo hành và hạng mục được chấp nhận có điều kiện.

### 1.3. Punch list và các sổ theo dõi khác

| Công cụ | Mục đích chính | Quan hệ với punch list |
|---|---|---|
| Defect/Bug log | Theo dõi lỗi phần mềm hoặc kết quả không đúng yêu cầu | Defect chưa xử lý có thể được đưa vào punch list nghiệm thu |
| Risk register | Theo dõi sự kiện bất định có thể xảy ra và tác động tiềm ẩn | Rủi ro đã xảy ra có thể trở thành incident/defect; rủi ro còn lại cần owner |
| Change request log | Quản lý thay đổi phạm vi, cấu hình, lịch hoặc chi phí | Hạng mục ngoài phạm vi không tự động trở thành punch list; cần đánh giá change |
| Issue/Incident log | Theo dõi vấn đề đang ảnh hưởng vận hành | Issue chưa giải quyết có thể được liên kết với punch list |
| Product backlog | Quản lý cải tiến và tính năng tương lai | Yêu cầu mới không phải mặc nhiên là nghĩa vụ nghiệm thu |
| Action log | Theo dõi việc cần làm sau họp | Action có thể tạo punch item nếu liên quan điều kiện nghiệm thu/bàn giao |

Một hạng mục có thể liên kết nhiều hồ sơ, nhưng chỉ nên có một bản ghi chính làm nguồn theo dõi trạng thái và một mã tham chiếu xuyên suốt. Tránh sao chép cùng một lỗi vào nhiều danh sách rồi cập nhật không đồng bộ.

### 1.4. Phạm vi của punch list

Punch list cần giới hạn vào:

- Việc đã thuộc phạm vi hợp đồng/yêu cầu được duyệt.
- Điều kiện cần để nghiệm thu hoặc vận hành an toàn.
- Cam kết khắc phục đã được xác nhận.
- Tồn tại được chủ nghiệp vụ chấp nhận có điều kiện và có kế hoạch.

Yêu cầu mới, cải tiến ngoài phạm vi hoặc thay đổi quy trình cần được đánh giá theo change control. Không dùng punch list để bổ sung miễn phí một phạm vi mới hoặc che giấu việc dự án chưa kiểm soát thay đổi.

## 2. Cấu trúc một hạng mục punch list

### 2.1. Các trường bắt buộc

| Trường | Ý nghĩa |
|---|---|
| Punch ID | Mã duy nhất, không tái sử dụng |
| Tiêu đề | Mô tả ngắn gọn vấn đề hoặc việc còn thiếu |
| Mô tả hiện trạng | Điều gì đang xảy ra, ở đâu và khi nào |
| Kết quả cần đạt | Trạng thái sau khi hoàn tất |
| Phạm vi ảnh hưởng | Pháp nhân, phân hệ, quy trình, người dùng, dữ liệu |
| Mức độ/ưu tiên | Mức ảnh hưởng và thứ tự xử lý |
| Owner chịu trách nhiệm cuối | Một cá nhân giữ trách nhiệm theo dõi đến khi đóng |
| Người/nhóm thực hiện | Nhóm trực tiếp phân tích hoặc khắc phục |
| Người xác nhận | Chủ nghiệp vụ, kiểm thử hoặc control owner |
| Ngày phát hiện | Mốc bắt đầu theo dõi |
| Ngày đến hạn | Ngày cụ thể đã được thống nhất |
| Phụ thuộc | Hạng mục, nhà cung cấp, quyết định hoặc cửa sổ cần trước |
| Trạng thái | New, Assigned, In Progress, Pending, Ready for Verification, Closed... |
| Tiêu chí hoàn tất | Điều kiện kiểm chứng được để đóng |
| Bằng chứng | Test result, log, đối soát, biên bản, tài liệu |
| Liên kết hồ sơ | Defect, incident, change, vendor case, risk hoặc contract item |
| Ngày cập nhật gần nhất | Theo dõi tính mới của thông tin |
| Lịch sử quyết định | Ai quyết định, lúc nào và căn cứ nào |

### 2.2. Viết mô tả có thể kiểm chứng

Mô tả yếu: “Báo cáo kho chưa tốt.”

Mô tả tốt hơn:

- Báo cáo tồn kho theo vị trí đang hiển thị mã vị trí nguồn thay vì mã vị trí đích đã thống nhất.
- Phạm vi: pháp nhân CT01, kho K01, báo cáo INV-05.
- Kết quả cần đạt: mã vị trí hiển thị khớp master data đã duyệt.
- Tiêu chí hoàn tất: kiểm thử các vị trí mẫu, đối chiếu với danh mục kho và được Warehouse Owner xác nhận.

Mô tả yếu: “Vendor xử lý sớm.”

Mô tả tốt hơn:

- Nhà cung cấp xác nhận nguyên nhân và cung cấp bản sửa hoặc hướng dẫn khắc phục cho lỗi API đồng bộ hóa đơn.
- L2 tái hiện trên môi trường kiểm thử, kiểm tra tương thích, triển khai theo change approval và đối soát số hóa đơn sau sửa.
- Hạn vendor phản hồi và hạn xác minh nội bộ được ghi riêng.

### 2.3. Một owner chịu trách nhiệm cuối

Mỗi hạng mục cần một người chịu trách nhiệm cuối cùng (Accountable Owner). Người này:

- Theo dõi tiến độ và phụ thuộc.
- Bảo đảm có người thực hiện.
- Cập nhật trạng thái và ngày đến hạn.
- Escalate khi có nguy cơ trễ.
- Thu thập bằng chứng.
- Đề nghị xác nhận đóng hoặc xin quyết định chấp nhận rủi ro.

Có thể có nhiều nhóm cùng thực hiện, nhưng không nên ghi “IT/Business/Vendor cùng chịu trách nhiệm” mà không chỉ định một owner cụ thể. Vendor là đơn vị thực hiện theo hợp đồng; phía khách hàng vẫn phải có owner nội bộ theo dõi và xác nhận.

### 2.4. Owner, assignee và approver

- **Accountable Owner:** chịu trách nhiệm cuối cho kết quả và việc đóng.
- **Assignee/Responsible:** người hoặc nhóm trực tiếp làm công việc.
- **Verifier:** kiểm tra kết quả và bằng chứng.
- **Approver/Risk Owner:** phê duyệt chấp nhận ngoại lệ hoặc rủi ro còn lại.

Trong một số hạng mục nhỏ, một người có thể kiêm nhiều vai trò nếu chính sách cho phép. Với dữ liệu tài chính, quyền truy cập hoặc kiểm soát quan trọng, phải giữ phân tách nhiệm vụ và phê duyệt độc lập.

## 3. Phân loại mức độ và điều kiện chặn nghiệm thu

### 3.1. Phân loại theo tác động

| Mức | Đặc điểm | Ví dụ ERP | Hướng xử lý |
|---|---|---|---|
| Critical / Blocker | Nguy cơ sai/mất dữ liệu trọng yếu, vi phạm bảo mật, không thể vận hành quy trình cốt lõi hoặc không đáp ứng điều kiện hợp đồng bắt buộc | Sai số dư diện rộng, thanh toán trùng, quyền truy cập trái phép, không thể ghi sổ | Chặn nghiệm thu/go-live cho phạm vi bị ảnh hưởng; xử lý và kiểm thử lại |
| High | Quy trình quan trọng bị suy giảm đáng kể, không có workaround an toàn hoặc có thể ảnh hưởng kỳ hạn | Tích hợp đơn hàng kẹt diện rộng, payroll không tính đúng, không đối chiếu được tồn | Thường phải đóng trước nghiệm thu phạm vi liên quan; chỉ ngoại lệ khi có phê duyệt cấp có thẩm quyền và kiểm soát |
| Medium | Ảnh hưởng có giới hạn, có workaround được duyệt, dữ liệu không sai và nghĩa vụ chính vẫn được đáp ứng | Một báo cáo phụ chậm, một mẫu in thiếu trường không trọng yếu | Có thể đưa vào punch list sau nghiệm thu với owner và due date |
| Low | Tác động nhỏ, không ảnh hưởng tính đúng đắn hoặc khả năng vận hành cốt lõi | Lỗi căn lề, nhãn hiển thị hoặc tài liệu cần chỉnh câu chữ | Có thể chuyển sang backlog/punch list nếu có cam kết rõ |

Phân loại phải dựa trên tác động thực tế, không chỉ dựa vào độ khó sửa hoặc số giờ ước tính. Một lỗi nhỏ về giao diện nhưng làm lộ lương cá nhân có thể là Critical.

### 3.2. Điều kiện chặn nghiệm thu

Không nên ký nghiệm thu vô điều kiện khi còn:

- Sai lệch dữ liệu tài chính, công nợ, tồn kho hoặc số dư đầu kỳ chưa được giải thích/đối soát.
- Lỗi làm giao dịch trùng, mất, ghi sổ sai hoặc không thể truy vết.
- Lỗ hổng bảo mật nghiêm trọng hoặc quyền vượt phạm vi chưa được xử lý.
- Quy trình cốt lõi không hoạt động và không có workaround an toàn được chấp thuận.
- Tích hợp trọng yếu không ổn định hoặc chưa có cách kiểm soát giao dịch tồn.
- Backup/restore hoặc phương án khôi phục chưa được xác minh theo yêu cầu.
- Thiếu tài liệu hoặc năng lực vận hành cần thiết để duy trì dịch vụ.
- Điều kiện hợp đồng/nghiệm thu bắt buộc chưa đạt.

Nếu vấn đề chỉ ảnh hưởng một pháp nhân hoặc một quy trình, có thể đánh giá nghiệm thu theo phạm vi nếu hợp đồng và chủ nghiệp vụ cho phép tách phạm vi rõ ràng. Không mở rộng kết luận “đã nghiệm thu toàn bộ” từ một phần đã đạt.

### 3.3. Điều kiện chấp nhận có điều kiện

Một hạng mục Medium/Low có thể còn mở sau nghiệm thu khi:

- Không làm sai dữ liệu, sổ sách hoặc quyền kiểm soát trọng yếu.
- Có workaround an toàn, đã kiểm thử và có hướng dẫn.
- Có owner, người thực hiện, ngày đến hạn và nguồn lực.
- Có tiêu chí hoàn tất và cách xác minh.
- Có đánh giá tác động nếu trễ hoặc không hoàn tất.
- Chủ nghiệp vụ/risk owner chấp nhận phần rủi ro còn lại bằng văn bản.
- Hợp đồng cho phép nghiệm thu có punch list hoặc có cơ chế giữ lại/điều kiện thanh toán tương ứng.

Không tự coi mọi tồn tại Low là được chấp nhận. Việc chấp nhận phải dựa trên chính sách, hợp đồng và quyết định được ghi nhận.

## 4. Trạng thái và vòng đời punch item

### 4.1. State model tham khảo

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| New | Vừa ghi nhận, chưa triage | Có mô tả và nguồn phát hiện |
| Triaged | Đã xác định phạm vi, mức độ và loại hồ sơ | Có priority và đề xuất owner |
| Assigned | Đã có owner và assignee | Có due date và tiêu chí hoàn tất |
| In Progress | Đang xử lý | Có cập nhật tiến độ |
| Pending Dependency | Chờ vendor, quyết định, dữ liệu hoặc cửa sổ | Có người/đơn vị phụ thuộc và ngày cập nhật |
| Ready for Verification | Người thực hiện báo hoàn tất, đã đính kèm bằng chứng | Có verifier được chỉ định |
| Rework | Kiểm tra không đạt, cần làm lại | Ghi rõ tiêu chí chưa đạt |
| Closed | Đã xác minh đạt và có người xác nhận | Bằng chứng đóng đầy đủ |
| Accepted with Action | Được chấp nhận có điều kiện và chuyển theo dõi | Có approver, owner, due date và cơ chế theo dõi |
| Cancelled / Duplicate | Không còn hợp lệ hoặc trùng bản ghi | Có lý do và liên kết bản ghi chính |

Không dùng trạng thái “Done” chỉ dựa trên lời báo đã sửa. Chỉ chuyển Closed sau khi verifier kiểm tra kết quả và bằng chứng.

### 4.2. Quy trình xử lý

1. Ghi nhận hạng mục và nguồn phát hiện.
2. Triage: xác định phạm vi, mức độ, loại hồ sơ và điều kiện chặn.
3. Gán owner, assignee, verifier và ngày đến hạn.
4. Xác định phụ thuộc, kế hoạch xử lý và workaround.
5. Theo dõi tiến độ, tuổi tồn và nguy cơ trễ.
6. Người thực hiện nộp bằng chứng.
7. Verifier kiểm tra theo tiêu chí hoàn tất.
8. Nếu đạt, chuyển Closed; nếu không, chuyển Rework.
9. Nếu không đóng trước nghiệm thu, trình phê duyệt Accepted with Action hoặc giữ nghiệm thu.
10. Khi đóng dự án, chuyển đúng hạng mục sang đội vận hành/vendor warranty và xác nhận tiếp nhận.

### 4.3. Không xóa lịch sử

Khi hạng mục bị trùng, hủy hoặc thay đổi phạm vi:

- Giữ ID và lịch sử cũ.
- Liên kết tới bản ghi chính hoặc change request.
- Ghi lý do, người quyết định và ngày.
- Không xóa hạng mục để làm giảm số lượng tồn.

## 5. Xác định owner và thời hạn xử lý

### 5.1. Chọn owner theo khả năng kiểm soát kết quả

Owner nên là người có thẩm quyền điều phối nguồn lực và chịu trách nhiệm về kết quả, không nhất thiết là người trực tiếp sửa lỗi.

Ví dụ:

- Sai mapping khách hàng: Data Owner chịu trách nhiệm; Integration/Data team thực hiện; AR Owner xác minh.
- Lỗi workflow duyệt PO: Procurement Process Owner chịu trách nhiệm; Functional L2 cấu hình; người duyệt nghiệp vụ xác nhận.
- Sai số dư tồn: Warehouse/Inventory Owner chịu trách nhiệm; Data/Migration team xử lý; Finance Controller xác minh giá trị.
- Thiếu runbook: IT Operations Owner chịu trách nhiệm; đội triển khai viết; Service Desk/L2 thực hành và xác nhận.
- Defect sản phẩm: Application Owner nội bộ chịu trách nhiệm theo dõi; vendor thực hiện sửa; Test Lead xác minh bản sửa.

### 5.2. Ghi ngày đến hạn cụ thể

Ngày đến hạn phải là một ngày/giờ xác định, kèm timezone nếu có phụ thuộc ngoài giờ. Tránh các cụm:

- “Sớm nhất có thể”.
- “Sau khi vendor phản hồi”.
- “Trong sprint tới”.
- “Trước khi đóng dự án”.

Nếu phụ thuộc vendor, ghi hai mốc:

1. Hạn vendor phản hồi hoặc cung cấp bản sửa.
2. Hạn nội bộ kiểm thử, triển khai và xác nhận.

Hạn xử lý cuối cùng phải tính cả thời gian kiểm thử, phê duyệt, cửa sổ triển khai và đối soát sau sửa.

### 5.3. Ước lượng và cam kết thời hạn

Khi xác định due date, cần tính:

- Thời gian phân tích và sửa.
- Thời gian chờ dữ liệu, người duyệt hoặc nhà cung cấp.
- Thời gian kiểm thử hồi quy và kiểm tra liên phòng ban.
- Cửa sổ triển khai và rollback.
- Thời gian xác minh bởi Process Owner.
- Ngày nghỉ, lịch đóng sổ và thời hạn nghiệp vụ.

Nếu owner không thể cam kết thời hạn, hạng mục chưa nên được đánh dấu Assigned hoàn chỉnh. Cần ghi rõ ngày đánh giá lại, lý do chưa cam kết và người quyết định ưu tiên.

### 5.4. Phụ thuộc và đường găng

Một hạng mục có thể phụ thuộc vào:

- Dữ liệu chủ hoặc mapping khác.
- Quyết định của Process Owner.
- Vendor case hoặc bản vá.
- Change approval.
- Cửa sổ triển khai.
- Kết quả kiểm thử của phân hệ khác.
- Tài liệu/hướng dẫn hoặc đào tạo người dùng.

Ghi dependency ID và thứ tự. Nếu một punch item chặn nhiều hạng mục khác, owner phải báo tác động tới lịch tổng và escalation trước khi vượt mốc.

## 6. Theo dõi tuổi tồn, quá hạn và escalation

### 6.1. Các chỉ số cần theo dõi

- Tổng số punch item còn mở theo mức độ.
- Số hạng mục Blocker/High.
- Số hạng mục đến hạn trong 3/5 ngày làm việc.
- Số hạng mục quá hạn và số ngày quá hạn.
- Tuổi tồn trung vị và lớn nhất.
- Số hạng mục Pending Vendor/Dependency.
- Số hạng mục Ready for Verification.
- Tỷ lệ đóng đúng hạn.
- Tỷ lệ bị mở lại sau xác minh.
- Số hạng mục Accepted with Action còn đến hạn.

Không chỉ báo cáo tỷ lệ đóng. Nếu các hạng mục dễ đã đóng nhưng còn một lỗi tài chính nghiêm trọng, tỷ lệ tổng thể cao không phản ánh readiness.

### 6.2. Quy tắc escalation

Một quy tắc minh họa:

| Tình trạng | Hành động |
|---|---|
| Owner chưa được gán sau triage | Escalate tới Project/Workstream Manager |
| Còn 2 ngày làm việc đến hạn nhưng chưa có kế hoạch | Owner cập nhật recovery plan |
| Quá hạn 1 ngày | Báo Project Manager và Process Owner |
| Quá hạn 3 ngày hoặc phụ thuộc vendor không phản hồi | Escalate Service Owner/Vendor Manager |
| Hạng mục Blocker/High không có tiến triển | Báo ngay Steering Committee/Change Authority theo tác động |
| Có nguy cơ ảnh hưởng nghiệm thu/go-live | Đưa vào decision log và yêu cầu go/no-go |

Các mốc trên chỉ là ví dụ. Dự án phải thống nhất ngưỡng escalation theo lịch, hợp đồng và mức độ ảnh hưởng.

### 6.3. Cuộc họp punch list

Cuộc họp ngắn nên tập trung vào:

1. Hạng mục mới và thay đổi mức độ.
2. Hạng mục Blocker/High và quyết định cần đưa ra.
3. Hạng mục đến hạn/quá hạn.
4. Phụ thuộc đang chặn tiến độ.
5. Bằng chứng đã nộp và kết quả xác minh.
6. Hạng mục đề nghị chấp nhận có điều kiện.
7. Hạng mục chuyển sang vận hành hoặc vendor warranty.

Không đọc lần lượt mọi dòng. Dashboard và danh sách đã cập nhật cần được gửi trước; cuộc họp dành cho xử lý phụ thuộc và quyết định.

## 7. Bằng chứng đóng và xác minh độc lập

### 7.1. Bằng chứng theo loại hạng mục

| Loại hạng mục | Bằng chứng hoàn tất phù hợp |
|---|---|
| Cấu hình | Change record, cấu hình đã triển khai, test result và approval |
| Dữ liệu/migration | Mapping, manifest, source-to-target reconciliation, số dòng và giá trị |
| Tích hợp | Log/trace, message ID, kết quả replay, xác nhận không duplicate |
| Tài chính | Subledger–GL reconciliation, chứng từ và phê duyệt |
| Kho | Số lượng theo SKU/kho/vị trí, chứng từ movement và xác nhận Warehouse Owner |
| Phân quyền | Role matrix, access test, SoD check và audit |
| Báo cáo | Test theo mẫu, định nghĩa KPI, quyền drill-down/export |
| Hiệu năng | Kết quả đo theo tải và ngưỡng đã duyệt |
| Tài liệu/runbook | Phiên bản tài liệu, owner và biên bản thực hành |
| Đào tạo | Danh sách tham dự, kết quả thực hành hoặc xác nhận năng lực |
| Vendor defect | Vendor case, release note/patch, test và change approval |

### 7.2. Người xác minh

Người thực hiện không nên tự xác nhận một mình các hạng mục có ảnh hưởng trọng yếu. Verifier cần:

- Hiểu tiêu chí hoàn tất.
- Có quyền truy cập bằng chứng.
- Độc lập phù hợp với mức rủi ro.
- Kiểm tra cả kết quả và tác động phụ.
- Ghi rõ Pass/Fail và lý do.

Ví dụ, nhóm Data có thể sửa mapping nhưng AR Owner phải xác nhận công nợ theo từng khách hàng; nhóm kỹ thuật sửa quyền nhưng Security/Process Owner xác minh vai trò và SoD.

### 7.3. Bằng chứng phải truy vết được

Mỗi bằng chứng nên có:

- Punch ID.
- Môi trường và phiên bản/build.
- Thời điểm thực hiện.
- Người thực hiện và người xác minh.
- Test ID hoặc change ID liên quan.
- Business key/chứng từ tham chiếu.
- Kết quả trước/sau.
- Liên kết tới log, báo cáo hoặc biên bản được lưu đúng nơi.

Không dùng ảnh màn hình không có ngữ cảnh làm bằng chứng duy nhất cho sai lệch tài chính hoặc dữ liệu.

### 7.4. Đóng và mở lại

Chuyển Closed khi:

1. Tiêu chí hoàn tất đạt.
2. Bằng chứng được lưu.
3. Verifier ký xác nhận.
4. Không còn phụ thuộc chưa giải quyết.
5. Tài liệu, dashboard hoặc runbook liên quan đã cập nhật.

Mở lại nếu:

- Lỗi tái diễn.
- Kết quả kiểm thử không thể tái lập.
- Bằng chứng không đúng môi trường/phiên bản.
- Tác động phụ xuất hiện sau triển khai.
- Process Owner không chấp nhận kết quả.

Khi mở lại, giữ lịch sử đóng trước đó và ghi lý do mới; không tạo ticket khác nếu cùng một vấn đề.

## 8. Chấp nhận tồn tại còn mở và quản lý rủi ro còn lại

### 8.1. Hồ sơ chấp nhận có điều kiện

Nếu một hạng mục không thể hoàn tất trước nghiệm thu nhưng được phép chấp nhận, hồ sơ cần:

- Punch ID và mô tả tồn tại.
- Tác động hiện tại và tác động nếu không sửa.
- Mức độ rủi ro còn lại.
- Workaround và giới hạn sử dụng.
- Owner chịu trách nhiệm.
- Due date và nguồn lực.
- Người phê duyệt/risk owner.
- Cách giám sát trong thời gian chờ.
- Điều kiện kích hoạt lại/escalation.
- Điều khoản hợp đồng hoặc cơ chế giữ lại thanh toán nếu có.

Không dùng chữ ký nghiệm thu chung để ngầm chấp nhận mọi lỗi còn lại. Từng ngoại lệ cần được liệt kê và phê duyệt rõ.

### 8.2. Những tồn tại không nên chấp nhận chỉ bằng workaround

Thông thường không chấp nhận nếu còn:

- Sai số dư, sai đối tác hoặc sai dữ liệu có ảnh hưởng tài chính chưa được kiểm soát.
- Rủi ro truy cập trái phép hoặc lộ dữ liệu nhạy cảm.
- Giao dịch có thể bị ghi trùng hoặc mất mà không có cách phát hiện/đối soát.
- Quy trình cốt lõi không thể vận hành và không có phương án an toàn.
- Không có khả năng backup/restore phù hợp yêu cầu.
- Vi phạm điều kiện pháp lý, kiểm toán hoặc hợp đồng bắt buộc.

Nếu có ngoại lệ đặc biệt, phải có đánh giá và phê duyệt đúng cấp theo chính sách doanh nghiệp; không tự hạ mức độ để ký nghiệm thu.

### 8.3. Chuyển hạng mục sang vận hành

Một punch item có thể được chuyển thành ticket vận hành hoặc vendor warranty khi:

- Có owner vận hành tiếp nhận.
- Có ticket/record mới và liên kết ID gốc.
- Có due date, SLA/OLA hoặc cam kết vendor.
- Có workaround, known error và runbook.
- Có rủi ro được chấp nhận và người phê duyệt.
- Có bằng chứng bàn giao và xác nhận tiếp nhận.

Chuyển sang vận hành không có nghĩa xóa trách nhiệm dự án nếu hợp đồng vẫn yêu cầu hoàn tất. Phải ghi rõ trách nhiệm sau bàn giao thuộc đội nào và cơ chế theo dõi.

## 9. Liên kết punch list với nghiệm thu và đóng dự án

### 9.1. Nghiệm thu theo phạm vi

Có thể nghiệm thu theo từng phạm vi/module nếu:

- Phạm vi được mô tả rõ.
- Các phụ thuộc liên phân hệ đã được kiểm tra.
- Điều kiện chấp nhận và tiêu chí hoàn tất được phê duyệt.
- Tồn tại còn mở không làm vô hiệu kết quả của phạm vi đã nghiệm thu.
- Hợp đồng cho phép nghiệm thu theo phần.

Ví dụ: Finance và Procurement đã đạt UAT và đối soát, nhưng một dashboard quản trị phụ còn cần chỉnh. Có thể xem xét nghiệm thu hai phân hệ nếu dashboard không phải deliverable bắt buộc và có punch item được phê duyệt. Không được ký toàn bộ dự án nếu dashboard là điều kiện hợp đồng chưa đạt.

### 9.2. Bộ hồ sơ nghiệm thu

Hồ sơ thường gồm:

- Phạm vi và tiêu chí nghiệm thu.
- Kết quả SIT/UAT, integration, migration và cutover.
- Đối soát dữ liệu và số dư.
- Danh sách defect/punch list còn mở.
- Quyết định chấp nhận ngoại lệ và rủi ro.
- Bằng chứng vận hành, backup/restore, monitoring và phân quyền.
- Tài liệu, đào tạo và biên bản bàn giao.
- Biên bản nghiệm thu theo phạm vi.

### 9.3. Đóng dự án

Đóng dự án cần xem xét:

- Deliverables đã được nghiệm thu theo hợp đồng.
- Punch list đã đóng hoặc chuyển giao hợp lệ.
- Change request và phạm vi cuối đã được đối chiếu.
- Chi phí, hóa đơn, thanh toán và khoản giữ lại được đối soát.
- Tài sản, license, tài khoản và quyền truy cập dự án được bàn giao/thu hồi.
- Vendor case, defect và warranty còn hiệu lực có owner.
- Nhân sự dự án được giải phóng theo kế hoạch.
- Tài liệu và hồ sơ dự án được lưu trữ.
- Bài học kinh nghiệm và báo cáo kết thúc được phê duyệt.

Không đóng dự án chỉ vì đã ký nghiệm thu kỹ thuật nếu các nghĩa vụ hợp đồng, tài chính hoặc bàn giao vẫn chưa hoàn tất.

## 10. Mẫu punch list cho dự án ERP

### 10.1. Ví dụ minh họa

Bảng dưới đây là ví dụ cấu trúc, không phải dữ liệu của một dự án thực tế. Ngày đến hạn được thể hiện tương đối để có thể áp dụng theo lịch dự án.

| ID | Hạng mục còn lại | Mức | Owner chịu trách nhiệm cuối | Thực hiện | Due date | Tiêu chí đóng |
|---|---|---|---|---|---|---|
| PL-001 | Đối chiếu lại mapping hai mã khách hàng trong AR | High | AR Process Owner | Data Team | T+2 ngày làm việc | Số dư đúng từng khách hàng, Finance ký |
| PL-002 | Bổ sung quyền xem báo cáo tồn cho vai trò quản lý kho | Medium | Warehouse Process Owner | Security L2 | T+5 ngày làm việc | Access test đúng phạm vi, không vượt quyền |
| PL-003 | Cập nhật runbook xử lý message dead-letter | Medium | Integration Service Owner | Integration L2 | T+4 ngày làm việc | Runbook được reverse-shadow và ký |
| PL-004 | Sửa nhãn hiển thị trên báo cáo phụ | Low | Reporting Owner | BI Team | T+10 ngày làm việc | Kết quả hiển thị đúng mẫu được duyệt |
| PL-005 | Vendor xác nhận patch cho lỗi export | High | Application Owner | Vendor L3 | Vendor phản hồi T+3; kiểm thử nội bộ T+5 | Patch được test, change approved và Process Owner xác nhận |

PL-001 có mức High vì sai đối tác công nợ ảnh hưởng tính đúng đắn tài chính. Không được ký nghiệm thu vô điều kiện khi hạng mục này chưa xử lý hoặc chưa có quyết định ngoại lệ được phép theo hợp đồng/chính sách. PL-004 có thể chấp nhận sau nghiệm thu nếu báo cáo không phải deliverable bắt buộc và không ảnh hưởng quyết định nghiệp vụ.

### 10.2. Mẫu trường dữ liệu có thể sao chép

~~~text
Punch ID:
Tiêu đề:
Mô tả hiện trạng:
Phạm vi ảnh hưởng:
Loại hồ sơ liên kết:
Severity / Priority:
Accountable Owner:
Responsible / Assignee:
Verifier:
Ngày phát hiện:
Due date:
Dependency:
Workaround:
Tiêu chí hoàn tất:
Bằng chứng cần nộp:
Trạng thái:
Ngày cập nhật gần nhất:
Ngày xác minh:
Người phê duyệt đóng/chấp nhận:
Quyết định và lịch sử:
~~~

### 10.3. Báo cáo tổng hợp cho Steering Committee

Báo cáo nên trình bày:

- Tổng số hạng mục mở theo mức độ.
- Hạng mục chặn nghiệm thu.
- Hạng mục đến hạn/quá hạn.
- Hạng mục chờ vendor/phụ thuộc.
- Hạng mục đề nghị chấp nhận có điều kiện.
- Rủi ro nếu trễ.
- Quyết định cần ban chỉ đạo đưa ra.
- Người chịu trách nhiệm và ngày cập nhật tiếp theo.

Không chỉ báo cáo tỷ lệ hoàn thành tổng thể; phải làm nổi bật hạng mục ảnh hưởng đến go-live, dữ liệu, tài chính, bảo mật và điều kiện hợp đồng.

## 11. Vai trò và ma trận RACI

### 11.1. Trách nhiệm chính

| Vai trò | Trách nhiệm |
|---|---|
| Project Manager | Quản trị punch list tổng, lịch, phụ thuộc và escalation |
| Workstream Lead | Triage, phân công và theo dõi hạng mục trong phạm vi |
| Accountable Owner | Chịu trách nhiệm cuối cho kết quả và đóng từng item |
| Responsible/Assignee | Thực hiện sửa chữa hoặc hoàn thiện |
| Verifier/Test Lead | Xác minh theo tiêu chí và bằng chứng |
| Process Owner | Xác nhận kết quả nghiệp vụ và chấp nhận workaround |
| Finance/Control Owner | Xác nhận số liệu, kiểm soát tài chính và rủi ro |
| IT/Service Owner | Nhận hạng mục vận hành, SLA, runbook và support model |
| Vendor Manager | Theo dõi cam kết, case và warranty của nhà cung cấp |
| Steering Committee | Quyết định nghiệm thu, ngoại lệ trọng yếu và đóng dự án |

### 11.2. RACI tham khảo

R = thực hiện; A = chịu trách nhiệm cuối; C = tham vấn; I = được thông báo.

| Hoạt động | Project Manager | Accountable Owner | Assignee | Verifier | Process Owner | Steering Committee |
|---|---|---|---|---|---|---|
| Thiết lập punch list tổng | A | C | I | I | C | I |
| Triage và phân loại item | C | A | C | C | C | I |
| Lập kế hoạch xử lý | C | A | R | C | C | I |
| Thực hiện khắc phục | I | A | R | C | C | I |
| Xác minh kết quả | I | C | C | R | A | I |
| Đề nghị chấp nhận rủi ro | C | R | I | C | A | I |
| Phê duyệt ngoại lệ trọng yếu | C | R | I | C | C | A |
| Chuyển item sang vận hành | C | R | C | C | C | A |
| Quyết định nghiệm thu/đóng dự án | R | C | I | C | C | A |

RACI cần được điều chỉnh theo cơ cấu thực tế. Với từng punch item, cần chỉ định một Accountable Owner cụ thể trong register; ma trận RACI cấp dự án không thay thế việc gán owner cho từng dòng.

## 12. Bộ kiểm thử quản trị punch list

### 12.1. Bộ kiểm thử tối thiểu

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **PLT-01** | Tạo punch item mới | Có ID duy nhất, mô tả, phạm vi và nguồn phát hiện |
| **PLT-02** | Tạo item chỉ có tiêu đề chung | Bị trả lại để bổ sung hiện trạng và kết quả cần đạt |
| **PLT-03** | Gán nhiều owner chịu trách nhiệm cuối | Bắt buộc chọn một Accountable Owner |
| **PLT-04** | Item chưa có due date | Không được coi là kế hoạch đã cam kết |
| **PLT-05** | Due date phụ thuộc vendor | Có hạn vendor và hạn xác minh nội bộ |
| **PLT-06** | Phân loại sai số dư AR | Xếp mức chặn nghiệm thu theo tác động tài chính |
| **PLT-07** | Lỗi hiển thị nhỏ không ảnh hưởng nghiệp vụ | Có thể đưa Low và đánh giá chấp nhận có điều kiện |
| **PLT-08** | Hạng mục Critical còn mở | Không nghiệm thu vô điều kiện |
| **PLT-09** | Owner không cập nhật trước hạn | Escalate theo quy tắc |
| **PLT-10** | Item quá hạn | Hiển thị tuổi tồn và người chịu trách nhiệm |
| **PLT-11** | Assignee báo đã sửa nhưng thiếu bằng chứng | Chưa được chuyển Closed |
| **PLT-12** | Verifier kiểm tra không đạt | Chuyển Rework và ghi tiêu chí chưa đạt |
| **PLT-13** | Item được xác minh đạt | Đóng với bằng chứng và người xác nhận |
| **PLT-14** | Item trùng với defect log | Liên kết bản ghi chính, không theo dõi hai bản độc lập |
| **PLT-15** | Item thực chất là yêu cầu ngoài phạm vi | Tạo/đánh giá change request |
| **PLT-16** | Chấp nhận item còn mở | Có risk owner, approver, workaround và due date |
| **PLT-17** | Item chuyển sang vận hành | Có owner nhận, ticket/record liên kết và SLA/OLA |
| **PLT-18** | Vendor đóng case | Nội bộ vẫn xác minh kết quả và nghiệp vụ |
| **PLT-19** | Mở lại item sau khi lỗi tái diễn | Giữ lịch sử và ghi lý do mở lại |
| **PLT-20** | Đóng dự án | Tất cả item đã đóng hoặc chuyển giao/chấp nhận hợp lệ |

### 12.2. Tiêu chí nghiệm thu punch list

Quy trình quản trị punch list đạt khi:

- Có một danh sách tổng hợp và mã ID duy nhất cho từng item.
- Mỗi item có mô tả, tác động, mức độ, một owner cuối, assignee, verifier và due date.
- Có tiêu chí hoàn tất và bằng chứng cần nộp.
- Hạng mục chặn nghiệm thu được nhận diện và escalated.
- Tồn tại chấp nhận có điều kiện có phê duyệt và risk owner.
- Tuổi tồn, quá hạn, phụ thuộc và vendor case được theo dõi.
- Item đóng có bằng chứng và xác nhận độc lập phù hợp.
- Item chuyển vận hành có owner nhận, SLA/OLA và liên kết ticket.
- Hồ sơ nghiệm thu và đóng dự án phản ánh đúng trạng thái punch list.
- Không xóa hoặc làm mất lịch sử item để làm đẹp báo cáo.

## 13. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Ghi “còn vài việc nhỏ” mà không có danh sách | Không biết phạm vi và trách nhiệm | Tạo punch item có ID và mô tả |
| Gán “IT/Business/Vendor” làm owner chung | Không ai chịu trách nhiệm cuối | Chỉ định một Accountable Owner |
| Không ghi due date | Hạng mục không có cam kết thời gian | Ghi ngày cụ thể và phụ thuộc |
| Chỉ báo tỷ lệ đóng | Che giấu Blocker/High còn tồn | Báo theo severity, tác động và tuổi |
| Coi mọi lỗi Low là được chấp nhận | Có thể bỏ sót điều kiện hợp đồng | Xác nhận scope và approver |
| Đóng theo lời báo đã sửa | Không có bằng chứng đạt | Verifier kiểm tra độc lập |
| Gộp punch list với backlog sản phẩm | Lẫn nghĩa vụ nghiệm thu và cải tiến tương lai | Phân loại và liên kết hồ sơ |
| Chuyển vendor rồi bỏ theo dõi | Ticket nội bộ mất owner | Giữ owner nội bộ và liên kết vendor case |
| Chuyển item sang vận hành mà không bàn giao | Đội vận hành không biết cam kết còn lại | Có xác nhận tiếp nhận, SLA và runbook |
| Xóa item trùng hoặc quá hạn | Mất lịch sử và làm sai báo cáo | Giữ record, liên kết và audit |
| Ký nghiệm thu chung để ngầm chấp nhận lỗi | Rủi ro không có người phê duyệt | Phê duyệt riêng từng ngoại lệ |

## 14. Bài tập thực hành và tự đối chiếu

### Bài 1 — Viết lại punch item

Biên bản họp ghi: “Báo cáo tồn kho cần sửa sớm”.

**Yêu cầu:** Viết lại thành một punch item có thể theo dõi.

**Tự đối chiếu:** Cần có báo cáo/môi trường/pháp nhân/kho bị ảnh hưởng, hiện trạng cụ thể, kết quả cần đạt, mức độ, một owner, assignee, verifier, due date, tiêu chí kiểm thử và bằng chứng. “Sớm” không phải due date.

### Bài 2 — Chọn mức độ và quyết định nghiệm thu

Cuối UAT còn hai hạng mục: (a) một khách hàng bị ánh xạ sai trong AR làm số dư công nợ không đúng; (b) nhãn trên một báo cáo phụ lệch căn lề nhưng số liệu đúng.

**Yêu cầu:** Phân loại và nêu ảnh hưởng đến nghiệm thu.

**Tự đối chiếu:** (a) là High hoặc Blocker tùy phạm vi/tác động, không nghiệm thu vô điều kiện khi chưa xử lý hoặc chưa có ngoại lệ được phép và kiểm soát; (b) có thể Low nếu không phải deliverable bắt buộc và không ảnh hưởng quyết định nghiệp vụ, nhưng vẫn cần owner, due date và phê duyệt chấp nhận.

### Bài 3 — Xác định ngày đến hạn

Một vendor cần 3 ngày làm việc để cung cấp bản sửa. Nội bộ cần thêm 2 ngày để kiểm thử, một ngày để phê duyệt và một cửa sổ triển khai đã lên lịch.

**Yêu cầu:** Cách ghi due date và quản lý phụ thuộc?

**Tự đối chiếu:** Ghi hạn vendor riêng; sau đó cộng thời gian kiểm thử, phê duyệt và cửa sổ triển khai để xác định hạn xác minh/đóng nội bộ. Gán một owner nội bộ, vendor case ID, ngày cập nhật và escalation nếu vendor trễ. Không dùng “sau khi vendor xong” làm hạn cuối.

### Bài 4 — Đóng hay chuyển vận hành?

Một lỗi báo cáo Low chưa sửa nhưng có workaround, không ảnh hưởng số liệu, có owner, due date và Process Owner chấp nhận. Đội vận hành đã nhận ticket, runbook và SLA.

**Yêu cầu:** Cần ghi nhận gì trước khi đóng dự án?

**Tự đối chiếu:** Có thể chuyển sang Accepted with Action/operations nếu hợp đồng cho phép, có phê duyệt/risk owner, ticket vận hành liên kết, owner tiếp nhận, due date, workaround, SLA/OLA và bằng chứng bàn giao. Không xóa punch ID gốc.

### Bài 5 — Kiểm tra bằng chứng đóng

Assignee báo đã sửa quyền truy cập, nhưng chỉ gửi ảnh màn hình role mới; chưa thử tài khoản người dùng và chưa kiểm tra quyền cũ.

**Yêu cầu:** Có thể đóng punch item không?

**Tự đối chiếu:** Chưa. Verifier cần kiểm tra quyền được cấp và quyền bị từ chối, phạm vi dữ liệu, SoD, session/token cũ và audit. Sau đó lưu test result, người xác nhận và thời điểm; nếu không đạt, chuyển Rework.

## Ghi nhớ

Punch list là danh sách có kiểm soát các tồn tại còn lại trong nghiệm thu và đóng dự án. Mỗi item phải có mô tả kiểm chứng được, mức độ, một Accountable Owner, người thực hiện, verifier, due date, phụ thuộc và bằng chứng hoàn tất. Sai lệch dữ liệu, tài chính, bảo mật hoặc quy trình cốt lõi có thể chặn nghiệm thu; tồn tại nhỏ chỉ được chấp nhận khi có workaround, owner, hạn xử lý và phê duyệt rõ ràng. Hạng mục chuyển sang vận hành phải có người nhận, ticket liên kết, SLA/OLA và runbook. **Chỉ đóng item khi kết quả được xác minh; chỉ đóng dự án khi mọi tồn tại đã đóng hoặc được chấp nhận/chuyển giao đúng thẩm quyền và có dấu vết.**
