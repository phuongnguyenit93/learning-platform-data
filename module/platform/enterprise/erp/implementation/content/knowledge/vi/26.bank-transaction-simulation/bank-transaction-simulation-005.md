# Phân biệt biên nhận tệp với kết quả xử lý từng lệnh và dòng thực ghi nợ

## 1. Mục tiêu và bối cảnh mô phỏng ngân hàng

Trong quy trình thanh toán ERP, doanh nghiệp thường gom nhiều lệnh thanh toán vào một tệp và gửi đến ngân hàng qua kênh kết nối đã thỏa thuận. Ngân hàng có thể phản hồi rằng đã nhận tệp, từ chối cấu trúc của một dòng, đang xử lý một lệnh, hoặc đã thực hiện ghi nợ trên tài khoản. Những phản hồi này thể hiện các giai đoạn khác nhau. Nếu hệ thống ERP xem thông báo nhận tệp như bằng chứng mọi khoản đã thanh toán, công nợ có thể bị tất toán sai. Nếu không nhận được phản hồi và gửi lại toàn bộ tệp ngay, doanh nghiệp có thể trả tiền hai lần.

Bài học tập trung vào việc phân biệt ba bằng chứng quan trọng:

- **Biên nhận tệp (file receipt/ACK):** chứng minh ngân hàng hoặc cổng kết nối đã nhận được tệp tại một thời điểm.
- **Kết quả xử lý từng lệnh (payment instruction status):** cho biết một lệnh cụ thể được chấp nhận, từ chối, đang xử lý hoặc đã có kết quả.
- **Dòng ghi nợ thực tế trên sao kê (bank statement debit):** bằng chứng giao dịch tiền đã được ngân hàng ghi nhận trên tài khoản, cần đối chiếu với lệnh và công nợ tương ứng.

Một tệp có thể chứa nhiều lệnh, và từng lệnh có thể có kết quả khác nhau. Một lệnh đã được ngân hàng chấp nhận xử lý cũng chưa chắc đã xuất hiện ngay trên sao kê. Ngược lại, khi không nhận được phản hồi trực tuyến, giao dịch vẫn có thể đã được thực hiện. Vì vậy, phải tra cứu bằng mã tham chiếu gốc và đối chiếu sao kê trước khi gửi lại.

Bài học thuộc chương **Mô phỏng giao dịch ngân hàng** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Mô phỏng thanh toán ngân hàng cần kết nối AP, Treasury, master data nhà cung cấp, phân quyền maker-checker, tích hợp ngân hàng, sao kê, clearing và đối soát sổ cái.

Sau bài học, người học có thể:

- Phân biệt ACK nhận tệp, kết quả kiểm tra tệp, kết quả xử lý từng lệnh và giao dịch ghi nợ trên sao kê.
- Thiết kế trạng thái thanh toán riêng cho batch, payment instruction và bank statement transaction.
- Xử lý tình huống mất phản hồi mà không gửi lại mù toàn bộ lô.
- Xử lý một lệnh bị từ chối và tạo lệnh thay thế có liên kết đến lệnh gốc.
- Nhận diện thông báo sao kê được gửi lặp và chỉ ghi nhận một giao dịch ngân hàng.
- Đối chiếu lệnh thanh toán, hóa đơn AP, dòng sao kê và bút toán clearing.
- Áp dụng maker-checker, xác minh người thụ hưởng và kiểm soát thay đổi thông tin ngân hàng.
- Xây dựng test case, runbook và tiêu chí nghiệm thu tích hợp thanh toán.

**Phạm vi:** tình huống PAY-08 trong bài là mô phỏng ở môi trường thử, dùng VND và dữ liệu giả lập. Không sử dụng thông tin tài khoản thật. Các trạng thái, định dạng ACK, API và mã phản hồi thực tế phụ thuộc ngân hàng, cổng kết nối và hợp đồng tích hợp của doanh nghiệp; cần xác nhận bằng tài liệu giao diện chính thức.

## 2. Ba lớp bằng chứng không được đánh đồng

### 2.1. Biên nhận tệp

Biên nhận tệp thường trả lời các câu hỏi:
- Ngân hàng/cổng kết nối có nhận được tệp không?
- Tệp được nhận lúc nào?
- Mã tệp hoặc mã lô nào đã được nhận?
- Kênh truyền có hoàn tất hay bị timeout?
- Tệp có thể được tra cứu bằng reference nào?

ACK nhận tệp không tự chứng minh:
- Mọi dòng trong tệp đều hợp lệ.
- Mọi lệnh đều được ngân hàng chấp nhận.
- Tất cả người thụ hưởng đã được xác minh.
- Tài khoản doanh nghiệp đã bị ghi nợ.
- Các hóa đơn AP đã được clearing trong ERP.

Trong tình huống PAY-08, ACK-08 lúc 09:00 chỉ xác nhận ngân hàng đã nhận tệp. Tại thời điểm đó, cả P1 và P2 vẫn chờ kết quả từng lệnh.

### 2.2. Kết quả xử lý từng lệnh

Kết quả ở cấp lệnh cho biết trạng thái của từng yêu cầu thanh toán:
- Được tiếp nhận để xử lý.
- Đang xử lý.
- Bị từ chối do dữ liệu hoặc điều kiện không hợp lệ.
- Đã thực hiện.
- Thất bại hoặc bị trả lại.
- Chưa xác định vì chưa có phản hồi cuối cùng.

Một tệp có thể có một ACK chung nhưng mỗi lệnh có trạng thái riêng. Vì vậy, hệ thống phải lưu kết quả theo payment instruction ID, không chỉ theo batch ID.

### 2.3. Dòng ghi nợ trên sao kê

Dòng ghi nợ trên sao kê thể hiện ngân hàng đã ghi nhận tiền ra khỏi tài khoản theo thông tin sao kê. Cần xác định:
- Tài khoản ngân hàng và tiền tệ.
- Mã giao dịch ngân hàng hoặc statement line ID.
- Ngày giao dịch và ngày giá trị nếu có.
- Số tiền, dấu ghi nợ và nội dung.
- Reference liên quan đến lệnh thanh toán.
- Trạng thái đã import/đối chiếu trong ERP.

Sao kê là bằng chứng tiền thực tế đã được ghi nhận, nhưng vẫn cần match với lệnh và hóa đơn để xác định khoản công nợ nào được thanh toán. Một dòng ghi nợ đúng số tiền nhưng không rõ người thụ hưởng hoặc reference không đủ căn cứ để tự động tất toán một hóa đơn.

### 2.4. Bảng phân biệt nhanh

| Bằng chứng | Cấp độ | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|---|
| ACK nhận tệp | File/transport | Tệp đã tới điểm nhận | Lệnh đã trả tiền |
| File validation result | File | Cấu trúc/định dạng tệp đạt hoặc không đạt | Từng lệnh đã ghi nợ |
| Batch acceptance | Batch | Lô được tiếp nhận theo quy tắc của ngân hàng | Mọi dòng đã thành công |
| Payment instruction result | Từng lệnh | Lệnh cụ thể được chấp nhận/từ chối/đang xử lý/đã có kết quả | ERP đã clearing đúng hóa đơn |
| Bank statement debit | Giao dịch ngân hàng | Tiền đã bị ghi nợ trên tài khoản | Hóa đơn nào đã được tất toán nếu chưa match |
| ERP clearing document | Sổ phụ/AP | Khoản công nợ được clearing trong ERP | Sao kê thực tế nếu chưa đối chiếu với ngân hàng |

## 3. Mô hình dữ liệu và các định danh cần có

Không nên lưu mọi trạng thái vào một trường duy nhất trên payment batch. Cần phân biệt tối thiểu ba đối tượng.

### 3.1. Payment batch

Thông tin cấp lô:
- Batch ID.
- File ID/file name hoặc file hash theo chính sách.
- Payment run ID.
- Ngày lập, ngày dự kiến thanh toán và currency.
- Tổng số lệnh và tổng giá trị.
- Người lập, người duyệt và thời điểm phê duyệt.
- Bank channel/endpoint.
- ACK reference và thời điểm nhận.
- File validation status.
- Submission attempt và trạng thái truyền.
- Run/version và audit reference.

### 3.2. Payment instruction

Thông tin cấp từng lệnh:
- Payment instruction ID.
- Batch ID.
- Original instruction ID nếu là lệnh thay thế.
- Người thụ hưởng và beneficiary code.
- Vendor/business partner ID.
- Invoice/document reference.
- Amount, currency và payment date.
- Bank account alias/reference được xác minh.
- Nội dung remittance/reference.
- Approval status và approver.
- Bank instruction reference.
- Line-level status, response code và response timestamp.
- Retry/replacement relationship.
- AP clearing status và ERP document ID.

### 3.3. Bank statement transaction

Thông tin cấp dòng sao kê:
- Bank statement ID và statement line ID.
- Bank transaction/reference ID do ngân hàng cung cấp.
- Bank account alias và currency.
- Booking date/value date.
- Debit/credit indicator.
- Amount.
- Bank narrative/remittance information.
- End-to-end reference nếu có.
- Import batch ID.
- Duplicate detection key.
- Match status và payment instruction ID được ghép.
- ERP cash/bank posting ID và AP clearing document.

Không dùng số tiền làm định danh duy nhất. Hai khoản thanh toán khác nhau có thể cùng số tiền; thông báo lặp của cùng giao dịch có thể xuất hiện ở nhiều lần truyền. Cần ưu tiên transaction ID/reference ổn định do ngân hàng cấp, kết hợp tài khoản, ngày, currency và các thuộc tính phù hợp.

## 4. Vòng đời trạng thái từ lập lệnh đến clearing

### 4.1. Trạng thái cấp batch

Một mô hình tham khảo:

| Trạng thái | Ý nghĩa |
|---|---|
| Draft | Đang lập, chưa gửi duyệt |
| Validated | Đã qua kiểm tra dữ liệu nội bộ |
| Pending Approval | Chờ người có thẩm quyền |
| Approved | Đã được duyệt |
| Submitted | Đã gửi qua kênh ngân hàng |
| File Received | Đã có ACK nhận tệp |
| File Rejected | Tệp bị từ chối ở cấp file |
| Processing | Đang chờ xử lý lệnh |
| Partially Completed | Các lệnh trong batch có kết quả khác nhau |
| Completed | Các lệnh trong phạm vi đã có kết quả cuối theo tiêu chí của hệ thống |
| Exception | Có lỗi cần xử lý |

Batch status là trạng thái tổng hợp. Nếu P1 đã ghi nợ còn P2 bị từ chối, batch không nên bị hiển thị đơn giản là “Paid” hoặc “Failed” mà phải thể hiện kết quả từng lệnh.

### 4.2. Trạng thái cấp payment instruction

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Draft | Lệnh được tạo từ AP payment proposal | Validation |
| Pending Approval | Chờ maker-checker | Approver review |
| Approved | Được phép gửi | Submit |
| Submitted | Đã gửi ngân hàng | Chờ ACK/kết quả |
| Received | Có xác nhận đã nhận | Chờ line result |
| Processing | Ngân hàng đang xử lý | Poll/query hoặc chờ sao kê |
| Rejected | Bị từ chối cụ thể | Sửa nguyên nhân, tạo replacement có liên kết |
| Unknown/Pending Investigation | Không có kết quả cuối, chưa rõ đã thực hiện hay chưa | Tra cứu reference và sao kê; không gửi lại mù |
| Bank Debit Observed | Có dòng ghi nợ đã match | Hạch toán/clearing theo quy trình |
| Reconciled/Paid | Đã match ngân hàng và xử lý clearing ERP | Đóng lệnh |
| Returned/Reversed | Tiền bị trả/đảo sau đó | Mở lại hoặc điều chỉnh công nợ theo quy trình |

Tên trạng thái cụ thể tùy ERP. Điều quan trọng là không chuyển từ Received thẳng sang Paid chỉ vì có ACK nhận file.

### 4.3. Trạng thái cấp sao kê

Một dòng sao kê có thể có:
- Imported: đã nạp vào ERP.
- Unmatched: chưa tìm được lệnh tương ứng.
- Candidate Match: có ứng viên ghép.
- Matched: đã xác định đúng lệnh.
- Posted: đã ghi nhận vào tài khoản ngân hàng/GL.
- Cleared: đã clearing đúng open item.
- Duplicate Notice: thông báo lặp của cùng giao dịch đã được nhận diện.
- Exception: sai tiền, reference, tài khoản hoặc không rõ giao dịch.

Không xóa dòng sao kê lặp khỏi audit. Đánh dấu duplicate notice và giữ reference để chứng minh hệ thống không tạo thêm giao dịch kế toán.

## 5. Trước khi tạo tệp: kiểm tra nguồn công nợ và người thụ hưởng

### 5.1. Chọn khoản phải trả đủ điều kiện

Trước khi đưa hóa đơn vào payment run:
- Hóa đơn đã được ghi nhận và duyệt.
- Số dư còn mở đúng.
- Không có payment block hoặc dispute chưa xử lý.
- Điều khoản và ngày đến hạn phù hợp.
- Supplier/business partner đang hợp lệ.
- Beneficiary code và tài khoản thanh toán đã xác minh.
- Currency và payment method được hỗ trợ.
- Không có lệnh thanh toán khác đang xử lý cho cùng khoản.
- Reference hóa đơn được giữ nguyên.

Payment proposal phải tham chiếu open AP item hiện hữu. Không tạo một hóa đơn mới chỉ để gửi lại thanh toán cho hóa đơn đã tồn tại.

### 5.2. Kiểm soát thay đổi thông tin ngân hàng

Thông tin tài khoản/beneficiary là dữ liệu nhạy cảm. Khi nhà cung cấp yêu cầu thay đổi:
1. Ghi nhận yêu cầu và người gửi.
2. Đưa thay đổi vào trạng thái pending verification.
3. Giữ payment lock độc lập theo policy.
4. Xác minh qua đầu mối đã đăng ký hoặc kênh độc lập được phê duyệt.
5. Người xác minh độc lập với người yêu cầu.
6. Data Owner/approver duyệt thay đổi.
7. Cập nhật master data có hiệu lực và audit.
8. Chỉ bỏ lock khi đủ bằng chứng và đúng thẩm quyền.

Không dùng thông tin tài khoản mới chỉ vì nó xuất hiện trong email hoặc chứng từ. Không cho người đề nghị tự gỡ payment lock hoặc tự phê duyệt thay đổi của mình.

### 5.3. Liên hệ với dữ kiện TM-08

Trong tình huống TM-08:
- NCC-08 có hồ sơ đăng ký mẫu DK08 và tài khoản thử TK08 đã xác minh.
- Hồ sơ mới NCC-88 có cùng DK08 nhưng khai tài khoản khác; phải chuyển xác minh trước khi cấp mã.
- Ngày 05/06, việc đề nghị đổi tài khoản làm phát sinh đình chỉ mua mới và payment lock độc lập.
- Trưởng mua duyệt tiếp nhận nốt PO-08 cũ, không mở quyền đặt mới.
- Kế toán khóa thanh toán đến khi kiểm soát viên xác minh qua đầu mối đã đăng ký vào ngày 16/06.
- Đề nghị đổi ngân hàng bị bác; tiếp tục dùng tài khoản cũ đã xác minh.
- NV-LAP là người lập lô PAY-08; NV-DUYET kiểm tra và phê duyệt.

Những kiểm soát này là điều kiện trước khi tạo lệnh. Việc một payment file được nhận không thể thay thế xác minh người thụ hưởng.

## 6. Maker-checker và phê duyệt lô thanh toán

### 6.1. Tách người lập và người duyệt

Mô hình maker-checker:
- Maker lập payment proposal/tệp và kiểm tra dữ liệu ban đầu.
- Checker kiểm tra người thụ hưởng, hóa đơn, số tiền, currency, tổng lô và điều kiện phê duyệt.
- Người gửi hoặc hệ thống tích hợp chỉ gửi lệnh đã được duyệt.
- Người đối soát kiểm tra phản hồi ngân hàng và sao kê theo quyền.

Trong PAY-08:
- NV-LAP lập lô.
- NV-DUYET kiểm tra tổng 11.000.000 đồng và phê duyệt trước khi gửi.

Phê duyệt 11 triệu chỉ xác nhận nội dung lô được phép gửi theo thẩm quyền. Nó không chứng minh ngân hàng đã thực hiện cả P1 và P2.

### 6.2. Nội dung cần kiểm tra trước khi duyệt

- Số lượng lệnh và tổng tiền.
- Từng beneficiary/vendor.
- Invoice reference và open amount.
- Currency, ngày thanh toán và payment method.
- Tài khoản/beneficiary code đã xác minh.
- Payment block và trạng thái master data.
- Lệnh trùng hoặc lệnh đang pending.
- Hạn mức phê duyệt.
- Tách biệt maker và checker.
- File content/hash và version được duyệt.

Nếu nội dung tệp thay đổi sau khi duyệt, approval cũ không tự động còn hiệu lực. Phải kiểm tra hash/version hoặc cơ chế tương đương để bảo đảm ngân hàng nhận đúng nội dung đã duyệt.

### 6.3. Phê duyệt không đồng nghĩa thực hiện

Các mốc phải được ghi riêng:
- Approved internally.
- Submitted to bank.
- File received.
- Instruction accepted/rejected.
- Debit observed on statement.
- ERP cash posting and AP clearing completed.

Không rút gọn toàn bộ thành một trường status chung làm mất khả năng biết lệnh đang dừng ở đâu.

## 7. Tệp thanh toán và ACK nhận tệp

### 7.1. Trước khi gửi

Hệ thống cần:
- Tạo batch ID duy nhất.
- Tạo payment instruction ID cho từng lệnh.
- Gắn original reference nếu lệnh thay thế.
- Kiểm tra schema, encoding, độ dài và trường bắt buộc.
- Kiểm tra tổng tiền và số lượng dòng.
- Kiểm tra duplicate theo invoice/payment reference.
- Lưu file version/hash và approval.
- Ghi thời điểm gửi, kênh và response correlation ID.

### 7.2. Khi nhận ACK

Khi ACK đến:
- Kiểm tra ACK thuộc file/batch nào.
- Kiểm tra chữ ký/kênh xác thực theo thiết kế tích hợp.
- Lưu timestamp, response code và nội dung.
- Cập nhật batch ở trạng thái File Received.
- Giữ các payment instruction ở trạng thái chờ line-level result.
- Không tự tạo bank posting hoặc AP clearing.

Trong PAY-08, ACK-08 lúc 09:00 chỉ xác nhận tệp đã được nhận. Hai lệnh P1 và P2 vẫn cần theo dõi kết quả riêng.

### 7.3. Nếu file-level validation bị từ chối

Nếu ngân hàng từ chối toàn bộ file do format, checksum hoặc cấu trúc:
- Xác định tệp có được xử lý một phần hay không theo hợp đồng interface.
- Không giả định mọi lệnh đều chưa được gửi nếu phản hồi không rõ.
- Tra cứu batch/file reference.
- Sửa lỗi và tạo submission version mới theo quy trình.
- Bảo toàn log và trạng thái lần gửi trước.
- Kiểm tra idempotency trước khi gửi lại.

Nếu ngân hàng xác nhận file không được tiếp nhận vào xử lý, có thể tạo lại batch theo quy tắc. Nếu không rõ, phải tra cứu trước khi gửi.

## 8. Mất phản hồi: trạng thái Unknown và quy tắc không gửi lại mù

### 8.1. Vì sao timeout nguy hiểm?

Khi client không nhận được response, có ít nhất ba khả năng:
1. Tệp/lệnh chưa tới ngân hàng.
2. Ngân hàng đã nhận nhưng response bị mất trên đường truyền.
3. Ngân hàng đã xử lý và ghi nợ nhưng ERP chưa nhận được thông báo.

Nếu gửi lại ngay, trường hợp 2 hoặc 3 có thể tạo thanh toán trùng.

### 8.2. Quy trình xử lý

1. Đánh dấu lệnh là Unknown/Pending Investigation.
2. Giữ nguyên original payment instruction ID và batch reference.
3. Tra cứu trạng thái bằng reference gốc qua kênh inquiry được hỗ trợ.
4. Kiểm tra ACK/file result và line-level result.
5. Kiểm tra sao kê hoặc bank transaction inquiry.
6. Đối chiếu beneficiary, amount, currency, invoice reference và transaction ID.
7. Nếu đã ghi nợ, không gửi lại; chuyển sang bank debit observed và tiếp tục clearing.
8. Nếu ngân hàng xác nhận chưa nhận/chưa xử lý, mới cân nhắc gửi lại theo quy trình idempotent.
9. Nếu vẫn chưa rõ, giữ hold và escalation đến Treasury/bank operations.
10. Ghi quyết định, người kiểm tra và bằng chứng.

Không tự đổi payment ID khi retry để né duplicate check. Nếu ngân hàng yêu cầu reference mới, phải liên kết nó với instruction gốc và lưu quyết định.

### 8.3. Áp dụng cho P1

Trong PAY-08:
- 09:00: ACK-08 xác nhận đã nhận tệp.
- 09:03: không có phản hồi kết quả P1; P2 bị trả do sai mã thụ hưởng.
- 09:10: sao kê BK-81 ghi nợ 10.000.000 đồng cho P1.

P1 không được gửi lại chỉ vì thiếu phản hồi lúc 09:03. BK-81 xác nhận giao dịch 10 triệu đã được ghi nợ. Phải match BK-81 với P1 và hai hóa đơn IV-81, IV-82 của NCC-08; chỉ ghi nhận một lần.

### 8.4. Nếu sao kê chưa xuất hiện

Không thấy dòng sao kê ngay lập tức không có nghĩa giao dịch chắc chắn thất bại. Cần kiểm tra thời gian cập nhật statement, inquiry endpoint, bank processing window và trạng thái giao dịch. Giữ Unknown cho đến khi có bằng chứng. Chỉ retry khi xác nhận đủ điều kiện và được phép theo quy trình.

## 9. Lệnh bị từ chối và tạo replacement instruction

### 9.1. Phân biệt rejected với unknown

- **Rejected:** có phản hồi rõ ràng cho biết lệnh không được thực hiện/không được tiếp nhận theo mã lỗi cụ thể. Cần sửa nguyên nhân.
- **Unknown:** chưa có kết quả cuối; có thể đã thực hiện. Không được tạo lệnh mới trước khi tra cứu.

Một lệnh bị từ chối do beneficiary code không hợp lệ không nên được xử lý giống timeout. Nhưng vẫn phải kiểm tra phản hồi thuộc đúng lệnh và ngân hàng xác nhận lệnh không tạo giao dịch tiền.

### 9.2. Quy trình replacement

1. Giữ lệnh rejected và response gốc.
2. Xác định nguyên nhân cụ thể.
3. Sửa dữ liệu nguồn theo quyền và bằng chứng.
4. Kiểm tra lại invoice còn mở và chưa được thanh toán.
5. Tạo replacement instruction ID mới.
6. Lưu original instruction ID mà replacement thay thế.
7. Chỉ đưa lệnh bị lỗi vào batch mới; không gửi lại toàn bộ batch cũ.
8. Thực hiện maker-checker lại theo policy.
9. Theo dõi response và sao kê của replacement.
10. Đối soát để bảo đảm chỉ một lần thanh toán được ghi nhận.

### 9.3. Áp dụng cho P2 và P2R

Trong PAY-08:
- P2 là lệnh trả VC-01 cho hóa đơn IN-08, số tiền 1.000.000 đồng.
- P2 bị từ chối lúc 09:03 do sai mã thụ hưởng.
- Sửa mã VC-01 theo dữ liệu đã xác minh.
- NV-DUYET duyệt batch PAY-08R chỉ chứa P2R.
- P2R tham chiếu P2; P2 cũ vẫn giữ trạng thái Rejected và lịch sử lỗi.
- BK-82 ghi nợ 1.000.000 đồng cho P2R lúc 10:15.

Không tạo thêm hóa đơn IN-08. P2R là lệnh thanh toán thay thế cho cùng khoản công nợ, không phải một nghĩa vụ AP mới.

### 9.4. Không trộn khoản phải trả khác

Trong bộ dữ liệu TM-08, VC-02 là nhà vận tải khác và có khoản cước 1.100.000 đồng được chấp nhận sau điều chỉnh, chưa chi. Khoản này không thuộc P2 hoặc PAY-08R. Không đưa VC-02 vào tổng thanh toán 11.000.000 đồng của PAY-08 và không dùng nó để giải thích dòng sao kê BK-82.

## 10. Dòng sao kê và nhận diện thông báo lặp

### 10.1. Một giao dịch có thể được thông báo nhiều lần

Sao kê hoặc notification có thể được:
- Gửi lại do retry của ngân hàng.
- Nạp lại do job import chạy lại.
- Nhận qua hai kênh.
- Gửi lại cùng transaction ID nhưng timestamp truyền khác nhau.

Nếu mỗi notification tạo một bank transaction mới, ERP sẽ ghi tăng số tiền chi và giảm số dư tiền hai lần dù ngân hàng chỉ ghi nợ một lần.

### 10.2. Khóa nhận diện và chống trùng

Ưu tiên:
1. Bank transaction ID/statement line ID duy nhất do ngân hàng cấp.
2. Bank account + statement ID + line reference.
3. End-to-end/payment reference.
4. Amount, currency, booking date và beneficiary/narrative như thuộc tính hỗ trợ.

Không dedupe chỉ theo amount và date. Hai khoản thanh toán hợp lệ có thể cùng số tiền và cùng ngày. Nếu ngân hàng không cung cấp ID duy nhất, cần tổ hợp khóa theo hợp đồng tích hợp, có xử lý candidate duplicate và review thủ công.

### 10.3. Áp dụng cho BK-82

BK-82 ghi nợ 1.000.000 đồng cho P2R lúc 10:15. Cùng thông báo BK-82 được gửi lại. Hệ thống phải:
- Nhận diện cùng statement transaction/reference.
- Đánh dấu notification thứ hai là duplicate delivery.
- Không tạo bank posting thứ hai.
- Không clearing IN-08 lần thứ hai.
- Giữ cả log lần nhận đầu và lần nhận lặp.
- Tổng hợp sao kê chỉ có hai dòng giao dịch duy nhất: BK-81 10.000.000 và BK-82 1.000.000.

Tổng ghi nợ duy nhất là **11.000.000 đồng**.

## 11. Ghép payment instruction với invoice và sao kê

### 11.1. Match nhiều thuộc tính

Để match một dòng sao kê với payment instruction, dùng tổ hợp:
- Bank account/currency.
- Bank transaction ID hoặc end-to-end reference.
- Payment instruction reference.
- Beneficiary code/name theo master đã xác minh.
- Amount và debit/credit indicator.
- Booking/value date.
- Invoice/remittance reference.
- Batch/payment run reference.

Amount trùng chỉ là điều kiện hỗ trợ, không đủ để kết luận match.

### 11.2. Đối soát ba chiều và bốn chiều

Có thể dùng bốn nguồn:
1. **AP open item:** nghĩa vụ phải trả hợp lệ.
2. **Payment instruction:** doanh nghiệp đã yêu cầu ngân hàng thanh toán.
3. **Bank statement:** tiền đã thực sự bị ghi nợ.
4. **ERP clearing/GL:** khoản công nợ và tiền đã được hạch toán đúng.

Đối soát phải bảo đảm:
- Lệnh tham chiếu đúng invoice/open item.
- Beneficiary đúng vendor.
- Amount/currency khớp số dư còn mở.
- Sao kê có dòng ghi nợ duy nhất.
- ERP clearing đúng hóa đơn và tài khoản.
- Không còn phần dư không giải thích.
- Không thanh toán vượt open amount.

### 11.3. Trạng thái bank debit và AP clearing

Khi sao kê đã có dòng ghi nợ nhưng ERP chưa clearing:
- Ghi nhận trạng thái Bank Debit Observed.
- Giữ lệnh trong hàng đợi reconciliation.
- Match với payment instruction và AP item.
- Post/clear theo quy trình kế toán.
- Xác nhận số dư AP giảm và cash/bank GL giảm đúng.
- Lưu clearing document/reference.

Không tự đóng invoice chỉ vì sao kê có một dòng cùng số tiền; phải xác nhận đúng vendor và invoice.

## 12. Tình huống PAY-08: dựng lại toàn bộ diễn biến

### 12.1. Dữ kiện lô

Ngày 18/06, NV-LAP lập lô PAY-08:
- P1: NCC-08, thanh toán IV-81 và IV-82, tổng 10.000.000 đồng.
- P2: VC-01, thanh toán IN-08, số tiền 1.000.000 đồng.
- Tổng lô: 11.000.000 đồng.
- NV-DUYET kiểm tra tổng và phê duyệt trước khi gửi.
- Mẫu dòng gồm batch ID, payment instruction ID, người thụ hưởng, hóa đơn, số tiền, tiền tệ và tham chiếu gốc.
- Dữ liệu ngân hàng chỉ là dữ liệu thử, không chứa tài khoản thật.

### 12.2. Timeline và trạng thái đúng

| Giờ | Sự kiện | P1 | P2 | Kết luận |
|---|---|---|---|---|
| Trước 09:00 | PAY-08 được NV-DUYET duyệt | Approved | Approved | Tổng duyệt 11 triệu |
| 09:00 | ACK-08 nhận tệp | Chờ kết quả | Chờ kết quả | Chỉ xác nhận nhận tệp |
| 09:03 | Mất phản hồi P1; P2 bị trả do sai mã thụ hưởng | Unknown | Rejected | Không gửi lại cả lô |
| 09:10 | BK-81 ghi nợ 10 triệu cho P1 | Bank debit observed | Rejected | Match P1 với IV-81 và IV-82 |
| 10:00 | PAY-08R được duyệt, chỉ có P2R tham chiếu P2 | Đã xử lý | P2R submitted | P2 gốc vẫn Rejected |
| 10:15 | BK-82 ghi nợ 1 triệu cho P2R; notification gửi lại | Đã xử lý | Bank debit observed | Chỉ nhận một giao dịch BK-82 |

### 12.3. Kết quả cuối cùng

| Lệnh | Nghĩa vụ AP | Kết quả ngân hàng | Xử lý ERP |
|---|---|---|---|
| P1 | IV-81 + IV-82 = 10.000.000 | BK-81 ghi nợ 10.000.000 | Match và clearing đúng hai hóa đơn |
| P2 | IN-08 = 1.000.000 | Bị từ chối, không ghi nợ | Giữ rejected history; không clearing |
| P2R | Thay thế P2 cho IN-08 = 1.000.000 | BK-82 ghi nợ 1.000.000 | Match và clearing IN-08 một lần |

Kết quả:
- Hai dòng sao kê duy nhất: BK-81 và BK-82.
- Tổng tiền ghi nợ: 10.000.000 + 1.000.000 = **11.000.000 đồng**.
- P2 bị từ chối không được tính là một khoản chi.
- P2R thay thế P2, không tạo hóa đơn mới.
- Notification BK-82 gửi lặp không tạo giao dịch thứ hai.
- Các hóa đơn IV-81, IV-82 và IN-08 chỉ được clearing một lần nếu các bước AP posting đã hoàn tất.

## 13. Kiểm soát nhà cung cấp và beneficiary trước thanh toán

### 13.1. Phân biệt supplier ID và beneficiary

Một supplier có thể có:
- Supplier/business partner ID trong ERP.
- Registration/tax identifier.
- Beneficiary code theo ngân hàng.
- Bank account alias/reference.
- Các địa chỉ hoặc chi nhánh khác nhau.

Không dùng một trường thay thế cho trường khác. Mã thụ hưởng ngân hàng phải được map với supplier và tài khoản đã xác minh.

### 13.2. Thay đổi beneficiary phải có maker-checker riêng

Các kiểm soát:
- Requester không tự xác minh yêu cầu của mình.
- Xác minh qua contact đã đăng ký, không dùng riêng số điện thoại/email mới trong yêu cầu.
- Có người phê duyệt độc lập.
- Payment lock giữ nguyên đến khi thay đổi được chấp thuận.
- Lưu before/after, effective date và bằng chứng.
- Rà soát payment run đang mở trước khi bỏ lock.
- Có audit cho việc thay beneficiary và lệnh thanh toán đầu tiên sau thay đổi.

### 13.3. Áp dụng với NCC-08/NCC-88

NCC-88 có cùng DK08 với NCC-08 nhưng khai tài khoản khác. Điều đó không chứng minh NCC-88 là cùng đối tượng hợp lệ hoặc được phép dùng tài khoản mới. Hồ sơ phải xác minh trước khi cấp mã. Trong nhánh TM-08, đề nghị đổi tài khoản bị bác vào ngày 16/06 và tiếp tục dùng tài khoản cũ đã xác minh của NCC-08. Đây là lý do P1 phải giữ đúng beneficiary của NCC-08, không được tự thay theo hồ sơ mới.

## 14. Hạch toán và clearing trong ERP

### 14.1. Trình tự kế toán tham khảo

Tùy cấu hình ERP, một luồng thường gồm:
1. Invoice được ghi nhận vào AP.
2. Payment proposal chọn open item.
3. Payment run tạo payment instruction.
4. Maker-checker phê duyệt.
5. Gửi lệnh ngân hàng.
6. Nhận line result hoặc tra cứu.
7. Import bank statement.
8. Match bank debit với payment instruction.
9. Post bank transaction và clearing AP.
10. Reconcile bank, AP subledger và GL.

Không phải ERP nào cũng tạo bút toán ở cùng một thời điểm. Cần xác định rõ bút toán payment clearing được tạo khi gửi lệnh, khi nhận xác nhận, khi import sao kê hay theo bước trung gian; không ghi hai lần cùng nghiệp vụ.

### 14.2. Điều kiện đóng open item

Một invoice chỉ được đóng khi:
- Payment đã được xác nhận theo policy.
- Amount/currency khớp hoặc có partial payment được quản lý.
- Beneficiary đúng.
- Bank debit được match hoặc bằng chứng thanh toán khác được chấp thuận.
- Clearing document được tạo.
- Không có reversal/return đang mở.
- Audit và reference được lưu.

Nếu bank debit được ghi nhận nhưng AP item chưa clear do interface lỗi, đưa vào reconciliation exception; không bỏ qua để làm sạch aging.

### 14.3. Partial payment và bank fee

Nếu ngân hàng ghi nợ một số tiền khác do phí hoặc thanh toán một phần:
- Tách bank fee theo tài khoản/loại phí được phê duyệt.
- Không gán phần chênh vào invoice một cách tùy tiện.
- Giữ open balance còn lại.
- Ghi payment allocation và clearing reference.
- Escalate khi amount mismatch không có căn cứ.

Trong PAY-08 giả định thuế, chiết khấu và chênh lệch tỷ giá bằng 0; không tự thêm phí hoặc chênh lệch vào số liệu mô phỏng.

## 15. Thiết kế integration và xử lý thông báo lặp

### 15.1. Correlation và idempotency

Mỗi tầng cần ID riêng:
- File/batch ID.
- Payment instruction ID.
- Original/replacement instruction reference.
- Bank transaction/statement line ID.
- ERP posting/clearing document ID.
- Correlation ID xuyên suốt integration.

Khi nhận lại một response hoặc statement notification:
- Tra ID trước khi xử lý.
- Nếu đã ghi nhận, trả kết quả idempotent và không tạo side effect.
- Nếu chưa rõ trạng thái, đưa vào pending investigation.
- Nếu cùng reference nhưng payload khác, tạo conflict exception thay vì ghi đè.

### 15.2. Retry theo loại lỗi

| Loại lỗi | Cách xử lý |
|---|---|
| Network timeout, chưa rõ ngân hàng nhận | Query original reference trước khi retry |
| File format rejected | Sửa file/version và gửi theo thủ tục, giữ log cũ |
| Line rejected do beneficiary | Sửa master/beneficiary đã xác minh, tạo replacement instruction |
| Duplicate notification | Dedupe, không tạo posting mới |
| Bank debit đã có trên statement | Không gửi lại; match và clearing |
| Amount/reference mismatch | Hold, kiểm tra ngân hàng và AP owner |
| Bank inquiry unavailable | Giữ Unknown, escalation; không suy đoán success/failure |

Không retry vô hạn và không dùng retry để vượt qua lỗi quyền, beneficiary hoặc dữ liệu.

### 15.3. Dead-letter và hàng đợi ngoại lệ

Các thông báo không xử lý được cần:
- Message ID và raw response theo policy.
- Source endpoint và timestamp.
- Batch/instruction/transaction reference.
- Lý do lỗi.
- Retry count.
- Owner và SLA.
- Cách replay an toàn.
- Kết quả sau xử lý.

Replay phải giữ idempotency key gốc. Không tạo ID mới mỗi lần replay nếu điều đó khiến hệ thống coi cùng một giao dịch là giao dịch mới.

## 16. Bảo mật và kiểm soát dữ liệu ngân hàng

- Chỉ dùng dữ liệu giả lập trong môi trường test.
- Không đưa tài khoản ngân hàng thật vào ví dụ, log đào tạo hoặc file test.
- Mã hóa file và thông tin thanh toán khi lưu/truyền theo chuẩn doanh nghiệp.
- Quản lý certificate, token và secret trong kho được phê duyệt.
- Giới hạn quyền xem beneficiary và payment file.
- Tách maker, checker, sender và bank reconciler khi cần.
- Audit việc tạo, sửa, duyệt, gửi và clearing.
- Kiểm soát tải xuống/export payment file.
- Xác thực endpoint và chữ ký message theo hợp đồng tích hợp.
- Thu hồi quyền vendor/service account sau khi hết nhiệm vụ.
- Có quy trình incident nếu file bị gửi sai hoặc thông tin beneficiary bị thay đổi trái phép.

Không lưu PAN, account number hoặc thông tin bí mật thật trong tài liệu học tập. Trong bài này, TK08 chỉ là mã tài khoản thử, không phải dữ liệu ngân hàng có thể sử dụng.

## 17. Runbook xử lý một payment batch

### 17.1. Trước khi gửi

1. Lấy AP open items đủ điều kiện.
2. Kiểm tra supplier, beneficiary và payment block.
3. Kiểm tra invoice reference, amount, currency và due date.
4. Kiểm tra duplicate payment và pending instruction.
5. Tạo batch/instruction IDs.
6. Tạo file và lưu version/hash.
7. Maker kiểm tra nội dung.
8. Checker kiểm tra tổng và từng dòng.
9. Phê duyệt theo hạn mức.
10. Gửi qua endpoint được xác thực.

### 17.2. Sau khi gửi

1. Lưu submission timestamp và correlation ID.
2. Nhận ACK và phân loại đúng cấp độ.
3. Theo dõi line-level status cho từng instruction.
4. Nếu timeout, chuyển Unknown và query reference.
5. Nếu rejected, giữ response và xử lý replacement riêng.
6. Import sao kê và dedupe statement line.
7. Match bank debit với instruction và invoice.
8. Post bank/cash và clearing AP theo thiết kế.
9. Reconcile số tiền, số dòng và trạng thái.
10. Đóng batch khi mọi lệnh có kết quả cuối hoặc exception được disposition.

### 17.3. Điều kiện escalation

Escalate đến Treasury/Bank Operations khi:
- Lệnh Unknown quá SLA.
- Có bank debit không match được instruction.
- Một instruction có nhiều debit.
- Beneficiary mismatch.
- Amount/currency mismatch.
- Bank statement có giao dịch không rõ nguồn.
- Có dấu hiệu thay đổi master trái quyền.
- Response lặp với payload khác.
- AP đã clear nhưng ngân hàng không ghi nợ hoặc có reversal.

## 18. Bộ test case SIT/UAT cho mô phỏng ngân hàng

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| PAY-01 | ACK chỉ xác nhận nhận tệp | Batch File Received; từng lệnh vẫn pending |
| PAY-02 | Một batch có hai lệnh, một lệnh timeout và một lệnh reject | Hai trạng thái line-level độc lập |
| PAY-03 | P1 không có phản hồi nhưng sao kê có BK-81 | Match P1; không gửi lại |
| PAY-04 | P2 bị reject do beneficiary code sai | Giữ rejected status và response |
| PAY-05 | Sửa beneficiary đã xác minh, tạo P2R tham chiếu P2 | Replacement riêng; không tạo invoice mới |
| PAY-06 | Gửi lại toàn bộ batch cũ sau khi P1 đã ghi nợ | Duplicate control chặn; không tạo payment thứ hai |
| PAY-07 | Bank gửi lại notification BK-82 | Nhận diện duplicate delivery; chỉ một posting |
| PAY-08 | Hai giao dịch hợp lệ cùng số tiền/ngày | Không dedupe chỉ theo amount/date |
| PAY-09 | Sao kê debit đúng tiền nhưng sai beneficiary/reference | Unmatched/exception; không tự clear AP |
| PAY-10 | ACK đến trước line result | Không đánh dấu Paid |
| PAY-11 | File bị reject ở cấp file | Xử lý file-level; xác định có dòng nào đã được xử lý không |
| PAY-12 | Bank inquiry chưa sẵn sàng sau timeout | Giữ Unknown, escalation, không blind retry |
| PAY-13 | Một invoice đã được thanh toán bởi lệnh khác | Không chọn lại vào payment proposal |
| PAY-14 | Maker tự duyệt lệnh của mình khi policy yêu cầu tách biệt | Deny và audit |
| PAY-15 | Người yêu cầu tự gỡ payment lock | Deny; yêu cầu xác minh/approval độc lập |
| PAY-16 | Beneficiary master đổi sau khi payment batch đã duyệt | Invalidate/review approval theo policy |
| PAY-17 | Payment instruction có amount vượt open AP | Validation fail hoặc partial allocation có duyệt |
| PAY-18 | Currency trên sao kê khác currency lệnh | Hold và xử lý theo FX/contract rule |
| PAY-19 | Bank debit đã match nhưng ERP clearing thất bại | Bank Debit Observed; tạo reconciliation exception |
| PAY-20 | Một lệnh bị return/reverse sau khi đã ghi nợ | Mở exception và điều chỉnh AP/cash theo quy trình |

### 18.1. Tiêu chí pass/fail

- ACK nhận file không tự chuyển payment instruction thành Paid.
- Mỗi instruction có trạng thái và reference độc lập.
- Unknown không được tự retry khi chưa tra cứu.
- Rejected được giữ lịch sử; replacement tham chiếu lệnh gốc.
- Duplicate statement notification không tạo thêm cash posting hoặc AP clearing.
- Payment chỉ được match khi beneficiary, reference, amount và currency phù hợp.
- Maker-checker và beneficiary verification được thực thi.
- AP subledger, bank statement và GL reconcile được.
- Mọi exception có owner, trạng thái, SLA và evidence.
- Không có thông tin tài khoản thật trong môi trường thử.

## 19. Bài tập thực hành PAY-08

### 19.1. Đề bài

Ngày 18/06, công ty TM01 dùng VND và lập lô thanh toán PAY-08:
- P1 trả NCC-08 cho IV-81 và IV-82, tổng 10.000.000 đồng.
- P2 trả VC-01 cho IN-08, số tiền 1.000.000 đồng.
- NV-LAP lập lô; NV-DUYET kiểm tra tổng 11.000.000 đồng và phê duyệt trước khi gửi.

Các sự kiện:
- 09:00: ACK-08 xác nhận ngân hàng đã nhận tệp. Cả P1 và P2 còn chờ kết quả.
- 09:03: P1 mất phản hồi; P2 bị trả do sai mã thụ hưởng.
- 09:10: sao kê BK-81 ghi nợ 10.000.000 đồng cho P1.
- 10:00: sửa mã VC-01 đã xác minh, duyệt PAY-08R chỉ chứa P2R tham chiếu P2.
- 10:15: BK-82 ghi nợ 1.000.000 đồng cho P2R; cùng thông báo BK-82 được gửi lại.

Dữ liệu master:
- NCC-08 có hồ sơ DK08 và tài khoản thử TK08 đã xác minh.
- NCC-88 có cùng DK08 nhưng khai tài khoản khác, phải xác minh trước khi cấp mã.
- Đề nghị đổi tài khoản NCC-08 bị bác ngày 16/06; tiếp tục dùng tài khoản cũ đã xác minh.
- Payment lock được kiểm soát độc lập; người yêu cầu, người xác minh và người duyệt tách biệt.

**Yêu cầu:**
1. Giải thích ACK-08 lúc 09:00 chứng minh điều gì và không chứng minh điều gì.
2. Xác định trạng thái P1 và P2 tại 09:03.
3. Giải thích vì sao không gửi lại toàn bộ PAY-08 khi P1 mất phản hồi.
4. Xác định cách match BK-81 với P1 và IV-81/IV-82.
5. Mô tả cách tạo P2R và lưu lịch sử P2 bị reject.
6. Xử lý notification BK-82 được gửi lặp.
7. Tính tổng số dòng sao kê duy nhất và tổng tiền ghi nợ.
8. Nêu các bước AP clearing và đối soát bank/GL.
9. Xác định các kiểm soát beneficiary và maker-checker cần bằng chứng.
10. Nêu tiêu chí đóng batch và xử lý exception.

### 19.2. Phần tự đối chiếu

- ACK-08 chỉ chứng minh tệp được nhận; P1 và P2 vẫn pending line-level result.
- Tại 09:03, P1 là Unknown/Pending Investigation; P2 là Rejected do sai beneficiary code.
- Không gửi lại PAY-08 vì P1 có thể đã được xử lý dù response mất.
- BK-81 ghi nợ 10 triệu cho P1; match với NCC-08 và IV-81 + IV-82. Không tạo lần thanh toán thứ hai.
- P2 bị giữ nguyên trạng thái Rejected. Sau khi sửa mã VC-01 đã xác minh, tạo P2R trong PAY-08R và lưu original reference P2.
- BK-82 ghi nợ 1 triệu cho P2R. Notification lặp được dedupe theo transaction/statement reference; không tạo posting thứ hai.
- Có **hai dòng sao kê duy nhất**, tổng debit **11.000.000 đồng**.
- AP clearing chỉ hoàn tất khi các dòng sao kê match đúng open items và ERP tạo clearing reference. Nếu bank debit đã có nhưng clearing chưa xong, giữ Bank Debit Observed và mở exception.
- Không đưa VC-02 vào PAY-08; khoản 1,1 triệu của VC-02 vẫn là nghĩa vụ riêng chưa thanh toán.
- Batch chỉ đóng khi P1 và P2R có kết quả cuối, P2 rejected được lưu lịch sử, bank statement đã đối chiếu, AP/GL clearing hoàn tất và không còn exception trọng yếu.

## 20. KPI và giám sát vận hành

| KPI | Cách đo | Ý nghĩa |
|---|---|---|
| File ACK latency | Thời gian từ submit đến file receipt ACK | Hiệu quả kênh truyền |
| Instruction result latency | Thời gian từ submit đến kết quả từng lệnh | Khả năng theo dõi ngân hàng |
| Unknown instruction aging | Tuổi lệnh chưa có kết quả cuối | Rủi ro gửi trùng/treo thanh toán |
| Rejection rate | Lệnh rejected / tổng lệnh | Chất lượng dữ liệu và cấu hình |
| Beneficiary mismatch rate | Lệnh sai beneficiary / tổng lệnh | Chất lượng master/control |
| Statement match rate | Dòng sao kê match được / tổng dòng cần match | Chất lượng reconciliation |
| Duplicate notification rate | Notification lặp / tổng notification | Độ ổn định của kênh gửi |
| Duplicate posting count | Giao dịch ngân hàng bị ghi nhận trùng | Mục tiêu bằng 0 |
| AP clearing latency | Thời gian từ bank debit đến clearing | Hiệu quả kế toán |
| Payment exception aging | Tuổi exception chưa đóng | Năng lực xử lý |
| Unauthorized approval attempts | Lần vi phạm maker-checker/SoD | Hiệu quả phân quyền |
| Bank-to-GL variance | Chênh lệch sao kê và GL theo tài khoản/kỳ | Độ chính xác số dư |

Không tối ưu tỷ lệ ACK hoặc tốc độ gửi tệp bằng cách tự động đánh dấu mọi dòng là Paid. Theo dõi riêng file-level, instruction-level và statement-level.

## 21. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Xem ACK nhận tệp là thanh toán thành công | AP bị clear trước khi ngân hàng ghi nợ | Chờ line result và sao kê theo policy |
| Một batch chỉ có một trạng thái Paid/Failed | Che giấu kết quả khác nhau giữa các lệnh | Theo dõi status từng instruction |
| Không có response thì gửi lại cả file | Có thể trả tiền hai lần | Unknown, query original reference và kiểm tra sao kê |
| Chỉ match theo số tiền | Gắn nhầm giao dịch ngân hàng | Dùng transaction ID, beneficiary, invoice và currency |
| Xóa lệnh rejected khi tạo replacement | Mất audit và có thể tạo hai nghĩa vụ | Giữ rejected history, link replacement |
| Tạo hóa đơn mới khi payment bị reject | Trùng AP liability | Giữ nguyên invoice, chỉ thay payment instruction |
| Import notification lặp thành hai debit | Cash/GL sai | Idempotent statement ingestion |
| Cập nhật beneficiary theo email mới | Chuyển tiền sai tài khoản | Xác minh qua registered contact và maker-checker |
| Maker tự duyệt | Mất kiểm soát độc lập | Tách người lập và người duyệt |
| Bank debit đã có nhưng không clearing AP | Aging và GL lệch | Reconciliation queue và clearing owner |
| Dùng amount/date làm duplicate key | Loại nhầm giao dịch hợp lệ | Dùng bank transaction/statement reference |
| Đóng batch khi còn Unknown | Mất kiểm soát khoản chưa rõ kết quả | Giữ exception đến khi có bằng chứng cuối |

## 22. Checklist nghiệm thu mô phỏng giao dịch ngân hàng

- [ ] Payment batch và từng payment instruction có ID riêng.
- [ ] Mỗi instruction lưu invoice, vendor, beneficiary, amount, currency và reference.
- [ ] ACK nhận tệp được phân biệt với file validation và line result.
- [ ] ACK không tự chuyển instruction thành Paid.
- [ ] Có trạng thái Unknown/Pending Investigation khi mất phản hồi.
- [ ] Timeout xử lý bằng inquiry/original reference trước khi retry.
- [ ] Không gửi lại toàn bộ batch khi chỉ một dòng gặp lỗi.
- [ ] Rejected instruction giữ response, lý do và lịch sử.
- [ ] Replacement instruction có ID mới và liên kết original instruction.
- [ ] Replacement không tạo hóa đơn AP mới.
- [ ] Bank statement transaction có khóa nhận diện và cơ chế chống trùng.
- [ ] Notification lặp không tạo cash posting hoặc clearing lặp.
- [ ] Match dựa trên bank transaction ID, beneficiary, invoice, amount và currency.
- [ ] Bank debit và ERP AP clearing là hai trạng thái có bằng chứng riêng.
- [ ] Maker-checker và SoD được kiểm tra.
- [ ] Beneficiary/bank master change có xác minh độc lập và payment lock.
- [ ] Không dùng dữ liệu tài khoản thật trong môi trường test.
- [ ] AP subledger, bank statement và GL reconcile được.
- [ ] P1, P2, P2R, BK-81 và BK-82 được truy vết đầy đủ.
- [ ] Có runbook cho timeout, reject, duplicate, return và mismatch.
- [ ] Exception có owner, SLA, evidence và escalation.
- [ ] Batch chỉ đóng khi mọi instruction có kết quả cuối hoặc exception được chấp thuận.

**Ghi nhớ:** ACK nhận tệp chỉ xác nhận một mốc truyền nhận. Kết quả từng lệnh cho biết ngân hàng xử lý từng yêu cầu ra sao. Dòng ghi nợ trên sao kê xác nhận tiền đã ra khỏi tài khoản. Hệ thống ERP phải giữ ba lớp bằng chứng riêng, liên kết bằng reference ổn định và đối soát với hóa đơn AP trước khi clearing. Khi mất phản hồi, tra cứu lệnh gốc; khi bị từ chối, tạo replacement có liên kết; khi thông báo sao kê lặp, chỉ ghi nhận một giao dịch. Đây là cách tránh thanh toán trùng và bảo đảm số dư ngân hàng, công nợ và sổ cái cùng phản ánh một sự kiện.
