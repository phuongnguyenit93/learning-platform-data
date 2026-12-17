# Đợt thanh toán, đối chiếu ngân hàng và thu hồi công nợ đầu tiên

## 1. Mục tiêu của chu kỳ vận hành đầu tiên

Sau go-live, một trong những phép thử quan trọng nhất của ERP là doanh nghiệp có thể thực hiện trọn vẹn chu kỳ tiền đầu tiên hay không: chọn và thanh toán các khoản phải trả đến hạn, xác nhận ngân hàng đã thực thi lệnh, đối chiếu sao kê với sổ kế toán, ghi nhận tiền khách hàng chuyển về và thu hồi các khoản phải thu còn mở.

Đây là chu kỳ liên phòng ban. Accounts Payable (AP) chuẩn bị khoản thanh toán; Procurement xác nhận nghĩa vụ với nhà cung cấp; người có thẩm quyền phê duyệt; Treasury/Finance quản lý tiền và ngân hàng; ngân hàng thực hiện lệnh; kế toán ngân hàng đối chiếu; Accounts Receivable (AR) theo dõi khách hàng, phân bổ tiền thu và xử lý chênh lệch. Nếu một mắt xích chưa sẵn sàng, doanh nghiệp có thể thanh toán sai, thanh toán trùng, bỏ sót khoản đến hạn hoặc ghi nhận tiền thu sai khách hàng.

Trong dịch vụ **ERP_IMPLEMENTATION**, chu kỳ đầu vận hành xác nhận rằng cấu hình, dữ liệu chủ, phân quyền, workflow, tích hợp ngân hàng, báo cáo và quy trình hỗ trợ đã hoạt động với giao dịch thật. Kết quả cần chứng minh được bằng payment run log, approval history, bank acknowledgment/statement, reconciliation, open item aging và xác nhận của Finance/Treasury.

### Kết quả học tập

Sau bài này, người học có thể:

1. Chuẩn bị dữ liệu và điều kiện cho đợt thanh toán AP đầu tiên.
2. Chọn khoản phải trả theo ngày đến hạn, trạng thái và chính sách thanh toán.
3. Kiểm tra payment proposal, approval và file gửi ngân hàng.
4. Phân biệt file đã gửi, ngân hàng đã nhận, lệnh được chấp nhận và lệnh đã thực thi.
5. Đối chiếu sao kê ngân hàng với cash book và General Ledger.
6. Phân bổ tiền thu khách hàng vào đúng open item.
7. Xử lý tiền chưa xác định, thanh toán một phần, thiếu/thừa tiền và tranh chấp.
8. Theo dõi aging, dunning và cam kết thanh toán.
9. Tổ chức lịch, vai trò, kiểm soát và báo cáo cho chu kỳ đầu.

## 2. Bức tranh end-to-end của dòng tiền

Chu kỳ đầu gồm hai luồng chính, cùng hội tụ tại ngân hàng và sổ cái.

### 2.1. Luồng thanh toán nhà cung cấp (AP)

1. Xác nhận hóa đơn hợp lệ và nghĩa vụ phải trả.
2. Kiểm tra ngày đến hạn, điều khoản và payment block.
3. Chạy payment proposal.
4. Rà soát khoản được chọn, khoản bị loại và số tiền.
5. Phê duyệt theo hạn mức và SoD.
6. Tạo payment file/lệnh thanh toán.
7. Gửi ngân hàng qua kênh được phê duyệt.
8. Nhận acknowledgment và trạng thái thực thi.
9. Hạch toán/clearing theo thiết kế.
10. Đối chiếu sao kê và xử lý ngoại lệ.

### 2.2. Luồng thu hồi công nợ (AR)

1. Rà soát open items và aging.
2. Xác định khách hàng đến hạn/quá hạn và tranh chấp.
3. Liên hệ khách hàng theo chính sách collection.
4. Nhận remittance advice hoặc thông tin thanh toán.
5. Nhận tiền trên sao kê ngân hàng.
6. Xác định khách hàng và hóa đơn liên quan.
7. Phân bổ tiền vào open items.
8. Xử lý khoản thu một phần, thừa, thiếu hoặc chưa xác định.
9. Cập nhật số dư, aging và trạng thái collection.
10. Escalate khoản quá hạn hoặc tranh chấp.

### 2.3. Sơ đồ tổng quan

~~~mermaid
flowchart TD
    A["AP open items and due-date review"] --> B["Payment proposal"]
    B --> C["Business review and approval"]
    C --> D["Payment instruction to bank"]
    D --> E["Bank status and statement"]
    E --> F["Bank reconciliation and GL"]
    G["AR aging and collection"] --> H["Customer remittance"]
    H --> E
    E --> I["Cash application to AR open items"]
    I --> J["Unapplied cash / short-pay / dispute handling"]
    J --> K["Updated AR aging and collection actions"]
    F --> L["Cash position and first-cycle sign-off"]
    K --> L
~~~

## 3. Điều kiện sẵn sàng trước đợt thanh toán đầu tiên

Không nên tạo payment proposal khi dữ liệu nhà cung cấp, tài khoản ngân hàng, điều khoản hoặc workflow chưa được xác nhận. Sai sót tại bước chuẩn bị có thể dẫn tới chuyển tiền nhầm hoặc thanh toán không đúng nghĩa vụ.

### 3.1. Dữ liệu chủ cần kiểm tra

| Nhóm dữ liệu | Nội dung xác nhận |
| --- | --- |
| Company/legal entity | Đúng pháp nhân, currency và tài khoản thanh toán |
| Supplier master | Mã nhà cung cấp, trạng thái, địa chỉ và thông tin thuế |
| Supplier bank details | Tên người thụ hưởng, số tài khoản, ngân hàng, chi nhánh, currency |
| Payment terms | Số ngày, baseline date, cash discount và due date |
| Payment method | Chuyển khoản, phương thức nội địa/quốc tế theo policy |
| House bank/bank account | Tài khoản nguồn, currency, bank key và cấu hình kết nối |
| AP reconciliation account | Tài khoản đối chiếu và mapping GL |
| Payment block/reason | Điều kiện chặn và người được phép gỡ |
| Approval matrix | Hạn mức, người duyệt, maker/checker và ủy quyền |
| Bank interface | Endpoint, certificate, file format, encryption và acknowledgment |

### 3.2. Kiểm soát thay đổi tài khoản nhà cung cấp

Thay đổi tài khoản ngân hàng của nhà cung cấp là dữ liệu nhạy cảm. Cần:

- Có yêu cầu thay đổi từ kênh xác minh đã được doanh nghiệp phê duyệt.
- Xác minh độc lập với thông tin liên hệ đã biết, không chỉ dùng số điện thoại/email trong yêu cầu mới.
- Người nhập thay đổi không tự phê duyệt thay đổi nếu policy yêu cầu maker/checker.
- Lưu lịch sử trước/sau, người tạo, người duyệt và thời điểm hiệu lực.
- Kiểm tra khoản thanh toán đầu tiên sau thay đổi theo chính sách tăng cường.

Không sử dụng email thay đổi tài khoản chưa xác minh làm căn cứ cập nhật hoặc thanh toán.

### 3.3. Điều kiện kỹ thuật

- Payment format được ngân hàng chấp nhận.
- Chữ ký, certificate, encryption và kênh truyền còn hiệu lực.
- Tài khoản service/interface được cấp quyền tối thiểu.
- Có cơ chế lưu file, mã tham chiếu và trạng thái gửi.
- Có phương án xử lý timeout hoặc acknowledgment không rõ.
- Sao kê có thể được nhận qua kênh đã cấu hình.
- Đồng hồ hệ thống, timezone và ngày giá trị được cấu hình đúng.

### 3.4. Điều kiện nghiệp vụ

- AP open items đã được đối soát với GL.
- Invoice, credit memo và payment block được rà soát.
- Ngân sách/tiền khả dụng được xác nhận.
- Payment calendar và cut-off ngân hàng đã biết.
- Người lập, người kiểm tra và người duyệt đã được chỉ định.
- Quy trình khẩn cấp và escalation đã sẵn sàng.

## 4. Rà soát khoản phải trả trước payment run

### 4.1. Xác định khoản đến hạn

Ngày đến hạn phụ thuộc vào payment terms, baseline date, ngày chứng từ và điều khoản đã thỏa thuận. Không chỉ nhìn ngày hóa đơn. Cần xác nhận ERP tính due date đúng theo cấu hình và ngày nghỉ ngân hàng.

### 4.2. Các nhóm open item

| Nhóm | Cách xử lý trước payment run |
| --- | --- |
| Đến hạn và hợp lệ | Có thể đưa vào proposal |
| Chưa đến hạn | Giữ lại trừ khi có quyết định thanh toán sớm |
| Quá hạn | Ưu tiên rà soát và xử lý theo policy |
| Payment blocked | Không thanh toán cho tới khi block được gỡ hợp lệ |
| Disputed invoice | Giữ theo dispute/payment block workflow |
| Credit memo | Xác định có thể bù trừ với invoice nào |
| Duplicate suspected | Dừng để xác minh, không thanh toán cả hai |
| Missing bank details | Không tạo lệnh cho tới khi dữ liệu được xác nhận |
| Vendor on hold | Tuân thủ trạng thái khóa và quy trình gỡ hold |

### 4.3. Kiểm tra trùng hóa đơn

Kiểm tra các khóa như supplier, invoice number, invoice date, amount, currency và company code. Quy tắc duplicate có thể khác theo loại hóa đơn hoặc nhà cung cấp. Nếu hệ thống cảnh báo trùng, AP phải tra cứu chứng từ gốc trước khi bỏ qua cảnh báo.

### 4.4. Đối chiếu AP subledger với GL

Trước khi thanh toán, xác nhận tổng open items của AP khớp tài khoản đối chiếu theo pháp nhân/currency và thời điểm chốt. Chênh lệch có thể do posting chưa hoàn tất, mapping sai, giao dịch đang chờ hoặc tài khoản clearing. Không chạy payment để che một chênh lệch chưa giải thích.

## 5. Tạo payment proposal

Payment proposal là danh sách các khoản ERP đề xuất thanh toán theo tham số đã chọn. Đây chưa phải lệnh đã được ngân hàng thực thi.

### 5.1. Tham số chạy

- Company code/legal entity.
- Payment run date và posting date.
- Next payment date hoặc due-date horizon.
- Payment method.
- House bank/bank account.
- Currency.
- Supplier/customer range nếu có.
- Payment block/exclusion.
- Minimum/maximum amount và grouping rule.
- Các tham số cash discount.

Mọi tham số cần được lưu trong run log để tái lập kết quả.

### 5.2. Nội dung cần rà soát

- Danh sách invoice được chọn.
- Danh sách invoice bị loại và lý do.
- Tổng tiền theo currency, pháp nhân và tài khoản ngân hàng.
- Số lượng payment instruction.
- Beneficiary và bank account.
- Due date, discount và net amount.
- Credit memo và bù trừ.
- Khoản bị block hoặc disputed.
- Khoản có thay đổi master gần ngày chạy.

### 5.3. Kiểm tra proposal

Người rà soát phải kiểm tra cả tổng và chi tiết. Tổng tiền có thể đúng nhưng beneficiary sai; số lượng chứng từ có thể đúng nhưng invoice bị chọn nhầm; payment date có thể vượt cut-off ngân hàng. Dùng danh sách ngoại lệ để xác định khoản cần xử lý trước khi phê duyệt.

### 5.4. Sửa proposal

Nếu cần thay đổi:

1. Ghi lý do.
2. Xác định chứng từ/nhà cung cấp bị ảnh hưởng.
3. Kiểm tra quyền người thay đổi.
4. Chạy lại hoặc cập nhật proposal theo cơ chế ERP.
5. So sánh phiên bản trước/sau.
6. Lấy lại phê duyệt nếu tổng tiền hoặc beneficiary thay đổi theo policy.

Không sửa file payment sau khi đã ký hoặc phê duyệt ngoài quy trình kiểm soát.

## 6. Phê duyệt payment và phân tách nhiệm vụ

### 6.1. Maker-checker

Thông thường cần tách:

- Người tạo/chuẩn bị payment proposal.
- Người rà soát chứng từ và thông tin thụ hưởng.
- Người phê duyệt lệnh theo hạn mức.
- Người phát hành/gửi lệnh hoặc hệ thống service account.
- Người đối chiếu sao kê và đóng ngoại lệ.

Một người có thể kiêm nhiều vai trò tùy quy mô và policy, nhưng các xung đột SoD phải được nhận diện và có kiểm soát bù được phê duyệt.

### 6.2. Approval matrix

| Điều kiện | Kiểm soát cần có |
| --- | --- |
| Tổng tiền trong hạn mức | Người duyệt thuộc cấp được ủy quyền |
| Vượt hạn mức | Escalate lên cấp cao hơn |
| Thay đổi beneficiary gần ngày thanh toán | Kiểm tra tăng cường theo policy |
| Payment ngoài lịch | Lý do và approval ngoại lệ |
| Thanh toán khẩn cấp | Người có thẩm quyền, bằng chứng và review sau |
| Tách một khoản thành nhiều lệnh | Kiểm tra nguy cơ né hạn mức |

### 6.3. Bằng chứng phê duyệt

Lưu workflow ID, approver, timestamp, tổng tiền, currency, beneficiary, phiên bản proposal và trạng thái. Nếu file được thay đổi sau approval, cần đánh giá phê duyệt có còn hiệu lực hay phải duyệt lại.

## 7. Tạo và gửi payment instruction

### 7.1. Payment file

Payment file có thể chứa:

- Debtor account và debtor identity.
- Beneficiary name/account/bank.
- Amount/currency.
- Payment reference và invoice reference.
- Execution/value date.
- Remittance information.
- Batch/file ID và control total.

Định dạng cụ thể tùy ngân hàng và kênh thanh toán. Không tự thay đổi field hoặc encoding khi chưa kiểm thử với ngân hàng.

### 7.2. Kiểm soát file

- File được tạo từ proposal đã duyệt.
- Control total và số lượng lệnh khớp proposal.
- File có mã định danh duy nhất.
- Chữ ký hoặc cơ chế xác thực đúng yêu cầu.
- File được mã hóa/bảo vệ khi lưu và truyền theo policy.
- Quyền truy cập và lưu giữ file được giới hạn.
- Có log gửi, response và người/ứng dụng thực hiện.

### 7.3. Các trạng thái ngân hàng

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| Generated | ERP đã tạo file/lệnh | Kiểm tra file và approval |
| Transmitted | Đã gửi qua kênh truyền | Chờ acknowledgment |
| Received | Ngân hàng xác nhận nhận | Chưa đồng nghĩa đã chấp nhận |
| Accepted | Ngân hàng chấp nhận xử lý | Theo dõi execution/value date |
| Rejected | Ngân hàng từ chối | Phân tích reason code và xử lý |
| Executed/Settled | Ngân hàng đã thực thi/ghi nợ | Đối chiếu sao kê |
| Unknown/Pending | Chưa rõ kết quả hoặc đang xử lý | Tra cứu trạng thái trước khi gửi lại |

### 7.4. Timeout và trạng thái chưa rõ

Nếu kết nối bị timeout sau khi gửi, không gửi lại ngay một file mới. Ngân hàng có thể đã nhận và đang xử lý. Cần tra cứu bằng file ID/payment reference, xác nhận trạng thái, rồi mới quyết định retry. Nếu không có cơ chế tra cứu, escalate Treasury/bank support và giữ lệnh ở trạng thái chờ xác minh.

### 7.5. Chống thanh toán trùng

- Dùng payment instruction ID/file ID duy nhất.
- Không đổi reference khi retry nếu ngân hàng yêu cầu idempotency.
- Lưu trạng thái từng lệnh.
- Kiểm tra statement trước khi phát hành lại lệnh chưa rõ.
- Reconcile payment reference và amount.
- Chỉ đóng AP open item theo trạng thái thanh toán được thiết kế.

## 8. Xác nhận ngân hàng và hạch toán payment

### 8.1. Bank acknowledgment

Acknowledgment xác nhận ngân hàng đã nhận hoặc xử lý thông điệp theo trạng thái trả về. Cần đọc đúng ý nghĩa message type: nhận file không đồng nghĩa accepted; accepted không nhất thiết đồng nghĩa settled.

### 8.2. Posting và clearing

Tùy thiết kế ERP, payment run có thể:

- Tạo payment document và clear AP open item.
- Ghi nhận khoản chuyển tiền qua tài khoản bank clearing.
- Chờ sao kê để xác nhận giao dịch thực tế.

Phải xác định rõ thời điểm và tài khoản clearing trong thiết kế. Không giả định mọi hệ thống chỉ ghi sổ khi nhận statement hoặc đều clear AP ngay khi tạo file.

### 8.3. Payment rejected

Khi ngân hàng từ chối:

- Lưu reason code và bank reference.
- Xác định lỗi beneficiary, tài khoản, currency, format, hạn mức hay compliance.
- Không tự sửa master và gửi lại khi chưa có xác minh.
- Xử lý trạng thái AP theo thiết kế: mở lại open item hoặc giữ ở clearing/rejected status.
- Tạo payment mới chỉ sau khi xác nhận lệnh cũ không được thực thi.
- Ghi nhận phí hoặc khoản ngân hàng nếu có.

### 8.4. Payment chưa rõ kết quả

Giữ ở trạng thái pending/unknown. Không coi là đã trả và cũng không coi là chưa trả cho tới khi có bằng chứng. Treasury cần liên hệ ngân hàng qua kênh được phê duyệt, tra cứu reference và ghi quyết định.

## 9. Đối chiếu ngân hàng (Bank Reconciliation)

Bank reconciliation xác nhận các giao dịch trong sao kê khớp với giao dịch đã ghi nhận trong ERP/cash book và phát hiện các khoản cần xử lý.

### 9.1. Nguồn dữ liệu

- Bank statement chính thức.
- Payment file và bank acknowledgment.
- ERP bank subledger/cash book.
- General Ledger bank account.
- Receipt/remittance information.
- Bank fee, interest và FX transaction.
- Outstanding checks/transfers hoặc giao dịch đang chuyển tiếp theo phương thức sử dụng.

### 9.2. Các chiều đối chiếu

| Chiều | Kiểm tra |
| --- | --- |
| Amount | Số tiền và currency |
| Value date | Ngày giá trị ngân hàng |
| Posting date | Ngày ghi nhận trong ERP |
| Reference | Payment ID, invoice, bank reference |
| Counterparty | Beneficiary/payer |
| Bank account | Đúng tài khoản và pháp nhân |
| Status | Executed, pending, reversed hoặc rejected |
| Fee/FX | Phí, lãi và chênh lệch tỷ giá |

### 9.3. Công thức đối chiếu số dư

Theo góc nhìn ngân hàng:

\[
\text{Closing Bank Balance}
= \text{Opening Bank Balance}
+ \text{Credits}
- \text{Debits}
\]

Theo góc nhìn sổ tiền:

\[
\text{Adjusted Book Balance}
= \text{Book Balance}
+ \text{Unrecorded Credits}
- \text{Unrecorded Debits}
\pm \text{Approved Adjustments}
\]

Các khoản đang chuyển tiếp, chưa ghi sổ hoặc chưa có trên sao kê phải được liệt kê riêng. Không ép hai số dư bằng nhau bằng một journal không có căn cứ.

### 9.4. Matching tự động

ERP có thể tự động match theo amount, currency, reference, date range, bank account và transaction type. Cần kiểm tra quy tắc ưu tiên và tolerance. Nếu nhiều giao dịch cùng số tiền, không match chỉ dựa trên amount.

### 9.5. Manual matching

Manual match phải có bằng chứng: bank reference, chứng từ gốc, đối tác và người kiểm tra. Trường hợp không chắc chắn cần để unmatched/suspense theo policy, không gán vào một invoice chỉ để đóng reconciliation.

## 10. Xử lý ngoại lệ bank reconciliation

### 10.1. Phí ngân hàng

Phí ngân hàng có thể chưa được ghi trong ERP trước khi nhận statement. Xác nhận loại phí, tài khoản chi phí, VAT nếu áp dụng và pháp nhân trước khi ghi nhận.

### 10.2. Lãi tiền gửi

Đối chiếu số tiền, kỳ tính lãi, tài khoản và thuế/khấu trừ theo chứng từ ngân hàng. Không dùng một journal tổng nếu cần chi tiết theo tài khoản hoặc pháp nhân.

### 10.3. Giao dịch chưa xác định

Đưa vào danh sách unmatched/suspense theo quy trình; ghi ngày, amount, reference, ngân hàng, owner và hạn xử lý. Không tự phân bổ tiền thu hoặc ghi giảm AP khi chưa xác minh.

### 10.4. Payment bị trả lại

Nếu ngân hàng trả lại tiền:

- Xác nhận tiền đã quay về tài khoản.
- Liên kết với payment gốc.
- Đảo/reopen khoản phải trả theo thiết kế.
- Ghi phí phát sinh nếu có.
- Cập nhật reason code và sửa nguyên nhân trước lần thanh toán sau.

### 10.5. Chênh lệch ngày giá trị

Giao dịch có thể xuất hiện trên statement với value date khác posting date. Phải tuân thủ chính sách cut-off và kỳ kế toán; không sửa ngày chỉ để làm khớp màn hình.

### 10.6. Chênh lệch tỷ giá

Với thanh toán/thu tiền ngoại tệ, kiểm tra currency, exchange rate source, ngày tỷ giá, realized gain/loss và tài khoản chênh lệch. Đối chiếu theo currency gốc và currency hạch toán.

## 11. Rà soát công nợ phải thu trước collection

### 11.1. AR open item

Mỗi khoản phải thu cần xác định:

- Customer và payer.
- Invoice/document number.
- Invoice date và due date.
- Original amount, paid amount và open balance.
- Currency.
- Dispute/deduction/credit note.
- Collection owner và trạng thái liên hệ.
- Promise-to-pay date nếu có.

### 11.2. Aging

Aging phân nhóm theo số ngày quá hạn hoặc theo chính sách. Ví dụ:

| Nhóm | Diễn giải |
| --- | --- |
| Not due | Chưa đến hạn |
| 1–30 days past due | Quá hạn ngắn |
| 31–60 days past due | Cần theo dõi tăng cường |
| 61–90 days past due | Cần escalation theo policy |
| Over 90 days | Rủi ro thu hồi cao, xem xét biện pháp chuyên sâu |

Các bucket cụ thể phải theo chính sách tín dụng và báo cáo doanh nghiệp. Không coi khoản chưa đến hạn là nợ quá hạn chỉ vì invoice đã phát hành lâu.

### 11.3. Xác minh trước collection

- Invoice đã phát hành hợp lệ và gửi khách hàng.
- Không có credit memo chưa ghi nhận.
- Không có dispute đang chờ xử lý.
- Đã nhận đủ hàng/dịch vụ theo điều khoản.
- Số tiền và due date đúng.
- Khoản thu chưa được ghi nhận ở ngân hàng hoặc unapplied cash.

Không nhắc khách thanh toán một khoản đã được nhận nhưng chưa phân bổ chỉ vì open item vẫn hiển thị.

## 12. Lập kế hoạch thu hồi công nợ

### 12.1. Phân nhóm ưu tiên

Có thể ưu tiên theo:

- Số tiền và mức độ quá hạn.
- Rủi ro tín dụng và lịch sử thanh toán.
- Tranh chấp và khả năng giải quyết.
- Cam kết thanh toán.
- Tầm quan trọng của khách hàng.
- Ngày đóng kỳ và dòng tiền dự kiến.

### 12.2. Collection action

| Trạng thái | Hành động |
| --- | --- |
| Chưa đến hạn | Nhắc lịch nhẹ hoặc xác nhận hóa đơn đã nhận nếu policy cho phép |
| Sắp đến hạn | Gửi statement/reminder |
| Quá hạn | Liên hệ theo collection policy và ghi kết quả |
| Có dispute | Chuyển owner xử lý nguyên nhân, theo dõi phần không tranh chấp |
| Có promise to pay | Ghi ngày, số tiền và người cam kết |
| Hứa nhưng không trả | Escalate theo policy |
| Không liên hệ được | Cập nhật contact issue và escalation |
| Nợ rủi ro cao | Chuyển credit/management/legal theo thẩm quyền |

### 12.3. Dunning

Dunning là quy trình nhắc nợ theo cấp độ, có thể gồm thư nhắc, email, phí/lãi nếu hợp đồng và policy cho phép, escalation hoặc hạn chế tín dụng. Cấu hình cần được kiểm tra theo:

- Dunning procedure và level.
- Grace period và ngày tính.
- Ngưỡng số tiền.
- Dispute/payment promise exclusion.
- Language và template.
- Contact và địa chỉ nhận.
- Approval trước khi gửi nếu cần.

Không tự gửi thư nhắc cho khoản đang tranh chấp hoặc đã nhận tiền nhưng chưa phân bổ nếu policy yêu cầu loại trừ.

## 13. Nhận tiền và phân bổ cash application

### 13.1. Remittance advice

Remittance advice cho biết khách hàng thanh toán invoice nào, amount nào và có deduction hay không. Nguồn có thể là email/kênh portal hoặc nội dung trên statement. Phải xác minh payer, reference và thông tin invoice.

### 13.2. Matching

Ưu tiên match theo:

1. Bank transaction/reference.
2. Customer/payer.
3. Invoice/document reference.
4. Amount/currency.
5. Payment date và remittance advice.

Không tự động match mơ hồ khi một khoản tiền có thể thuộc nhiều khách hàng hoặc nhiều invoice.

### 13.3. Thu một phần

Nếu khách thanh toán một phần, phân bổ amount đã nhận và giữ phần còn lại là open item. Không clear toàn bộ invoice chỉ vì đã nhận một phần, trừ khi có quy tắc write-off/short-pay được phê duyệt.

### 13.4. Thu nhiều invoice một lần

Một bank receipt có thể thanh toán nhiều invoice. Cần phân bổ theo remittance advice và kiểm tra tổng phân bổ bằng số tiền nhận. Phần chênh lệch cần được ghi nhận rõ.

### 13.5. Tiền chưa xác định (unapplied cash)

Khi chưa xác định được customer/invoice:

- Ghi nhận tiền vào tài khoản/loại trạng thái tạm theo policy.
- Giữ bank reference và ngày nhận.
- Tạo case tìm kiếm payer/remittance.
- Giao owner và hạn xử lý.
- Không tự gán vào khách hàng gần đúng.
- Khi xác định được, chuyển phân bổ theo quy trình và giữ audit trail.

### 13.6. Short-pay và overpayment

Short-pay có thể do deduction, dispute, phí ngân hàng hoặc thanh toán thiếu. Overpayment có thể được giữ làm khoản chưa phân bổ hoặc xử lý hoàn/credit theo policy. Không tự động write-off chênh lệch nếu chưa có tolerance và approval.

## 14. Đối chiếu AR, AP, ngân hàng và GL

### 14.1. Các đối chiếu cần thực hiện

| Đối chiếu | Mục tiêu |
| --- | --- |
| AP subledger ↔ AP control account | Open payable khớp GL |
| Payment run ↔ payment document | Tổng và chi tiết lệnh khớp |
| Payment document ↔ bank statement | Xác nhận tiền ra |
| Bank statement ↔ bank GL | Xác nhận số dư và giao dịch |
| AR subledger ↔ AR control account | Open receivable khớp GL |
| Bank receipt ↔ cash application | Tiền vào được phân bổ đúng |
| AR open item ↔ collection status | Aging phản ánh đúng số còn phải thu |
| Cash book ↔ bank statement | Số dư tiền khớp sau điều chỉnh hợp lệ |

### 14.2. Không bù trừ sai chiều

Không dùng tiền chưa xác định để giảm AR của khách hàng khác; không dùng khoản AP bị từ chối để coi là đã thanh toán; không dùng bank fee để che một payment variance. Mỗi chênh lệch phải có bản chất và tài khoản xử lý đúng.

### 14.3. Clearing account

Tài khoản clearing cần có mục đích, owner, quy tắc aging và tiêu chí đóng. Khoản treo lâu phải được điều tra; không để số dư clearing trở thành nơi chứa mọi giao dịch không giải thích.

## 15. Lịch vận hành cho chu kỳ tiền đầu tiên

Lịch dưới đây là mẫu tổ chức; ngày cụ thể phải khớp payment calendar, cut-off ngân hàng, lịch hóa đơn và kỳ kế toán.

| Mốc | Hoạt động | Owner chính | Đầu ra |
| --- | --- | --- | --- |
| T-5 đến T-3 | Rà soát supplier bank data, AP due items, duplicate và block | AP/Procurement | AP payment readiness |
| T-3 đến T-2 | Kiểm tra cash forecast, house bank và payment format | Treasury/IT | Bank readiness |
| T-2 đến T-1 | Chạy proposal thử, rà soát và xử lý ngoại lệ | AP/Finance | Approved proposal |
| Ngày thanh toán | Phê duyệt, tạo file và gửi ngân hàng | Approver/Treasury | Payment run evidence |
| Sau gửi | Theo dõi acknowledgment và execution status | Treasury | Bank status report |
| Khi có statement | Import, match và xử lý ngoại lệ | Bank reconciliation accountant | Reconciliation report |
| Hằng ngày trong chu kỳ | Rà soát AR aging, receipt và unapplied cash | AR/Collections | Collection action list |
| Cuối chu kỳ | Đối chiếu AP/AR/Bank/GL và ký xác nhận | Finance controller | First-cycle close pack |

## 16. Vai trò và phân tách trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| AP accountant | Rà soát invoice, due date, payment block và proposal |
| Procurement/vendor master owner | Xác nhận nghĩa vụ và dữ liệu nhà cung cấp |
| Payment approver | Phê duyệt theo hạn mức và SoD |
| Treasury | Quản lý tiền, bank account, payment file và liên hệ ngân hàng |
| Bank reconciliation accountant | Import statement, match và xử lý ngoại lệ |
| AR accountant | Ghi nhận receipt và cash application |
| Collections specialist | Theo dõi aging, dunning, promise-to-pay và dispute |
| Finance controller | Đối chiếu subledger/GL và ký close pack |
| IT/integration support | Hỗ trợ interface, file, certificate, scheduler và log |
| Process owner | Chấp nhận quy trình, workaround và ngoại lệ nghiệp vụ |

### 16.1. RACI tham khảo

| Hoạt động | AP | Treasury | Approver | Bank Reconciliation | AR/Collections | Finance Controller |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Rà soát AP open items | A/R | C | I | I | I | C |
| Tạo payment proposal | R | C | I | I | I | A |
| Phê duyệt payment | C | R | A | I | I | C |
| Gửi lệnh ngân hàng | C | A/R | C | I | I | I |
| Đối chiếu sao kê | I | C | I | A/R | C | C |
| Cash application | I | C | I | C | A/R | C |
| Collection/dunning | I | I | I | C | A/R | C |
| Ký xác nhận chu kỳ | C | C | I | R | R | A |

RACI cần điều chỉnh theo cơ cấu thực tế. Người tạo payment không nên tự phê duyệt payment nếu policy yêu cầu maker-checker.

## 17. Ví dụ thực hành: đợt thanh toán và sao kê đầu tiên

### 17.1. Dữ liệu minh họa

Một pháp nhân có số dư ngân hàng đầu ngày là 500 triệu đồng. AP có các khoản:

| Invoice | Nhà cung cấp | Giá trị | Due/status | Xử lý |
| --- | --- | ---: | --- | --- |
| AP-001 | SUP-A | 120 | Đến hạn, hợp lệ | Đưa vào proposal |
| AP-002 | SUP-B | 80 | Đến hạn nhưng payment block | Loại khỏi proposal |
| AP-003 | SUP-C | 50 | Chưa đến hạn | Giữ lại |

Proposal chọn AP-001 là 120 triệu. AP-002 và AP-003 không được đưa vào đợt này. Người có thẩm quyền rà soát beneficiary, bank account, reference và phê duyệt.

### 17.2. Kết quả ngân hàng

Ngân hàng thực thi payment 120 triệu và ghi phí 0,05 triệu. Sao kê còn có tiền thu khách hàng tổng cộng 175 triệu. Trong đó:

- Khách hàng X chuyển 90 triệu cho invoice AR-X-001.
- Khách hàng Y chuyển 80 triệu cho invoice AR-Y-001.
- 5 triệu còn lại chưa xác định được payer/reference.

### 17.3. Số dư ngân hàng

Giả sử không có giao dịch khác trong ví dụ:

\[
\text{Closing Bank Balance}
= 500 - 120 - 0.05 + 175
= 554.95\ \text{triệu VND}
\]

Phí 0,05 triệu được ghi nhận riêng theo tài khoản phí ngân hàng và policy thuế/kế toán áp dụng. Không gộp phí vào số tiền thanh toán nhà cung cấp nếu statement thể hiện thành giao dịch riêng.

### 17.4. Phân bổ AR

| Khách hàng | Invoice trước thu | Tiền nhận được phân bổ | Open balance sau thu |
| --- | ---: | ---: | ---: |
| X / AR-X-001 | 150 | 90 | 60 |
| Y / AR-Y-001 | 80 | 80 | 0 |
| Chưa xác định | — | 0 | 5 unapplied cash |

Tiền nhận 175 triệu gồm 170 triệu đã phân bổ và 5 triệu chưa xác định. Không ghi giảm AR của X hoặc Y thêm 5 triệu khi chưa có căn cứ.

### 17.5. Kiểm tra AP

- AP-001 được thanh toán 120 triệu khi có bằng chứng ngân hàng thực thi.
- AP-002 còn mở 80 triệu do payment block.
- AP-003 còn mở 50 triệu vì chưa đến hạn.
- Tổng AP open balance của ba invoice sau chu kỳ là 130 triệu.

### 17.6. Bài tập

1. Xác định vì sao AP-002 và AP-003 bị loại khỏi proposal.
2. Liệt kê bằng chứng cần có trước khi gửi file thanh toán.
3. Giải thích vì sao trạng thái Transmitted chưa đủ để clear AP.
4. Tính closing bank balance.
5. Xác định số tiền đã phân bổ AR và unapplied cash.
6. Xác định số dư còn mở của X, Y và AP.
7. Nêu cách xử lý nếu ngân hàng timeout sau khi nhận file nhưng ERP chưa nhận acknowledgment.
8. Nêu cách xử lý 5 triệu chưa xác định.

## 18. Tự đối chiếu ví dụ

- Payment proposal chỉ có AP-001: 120 triệu.
- AP-002 bị chặn nên không thanh toán; AP-003 chưa đến hạn nên giữ lại.
- Chỉ xác nhận AP-001 đã trả khi có trạng thái thực thi hoặc bằng chứng theo thiết kế ngân hàng/ERP.
- Closing bank balance: \(500 - 120 - 0.05 + 175 = 554.95\) triệu đồng.
- AR đã phân bổ: \(90 + 80 = 170\) triệu đồng.
- Unapplied cash: \(175 - 170 = 5\) triệu đồng.
- AR-X-001 còn 60 triệu; AR-Y-001 còn 0.
- AP còn mở: \(80 + 50 = 130\) triệu đồng.
- Nếu timeout, tra cứu file/payment reference trước khi gửi lại.
- 5 triệu chưa xác định phải có owner, case và thời hạn tra cứu; không tự gán cho khách hàng.

## 19. Kiểm soát rủi ro trong chu kỳ đầu

| Rủi ro | Tác động | Kiểm soát |
| --- | --- | --- |
| Sai beneficiary/bank account | Chuyển tiền nhầm | Maker-checker, xác minh thay đổi master |
| Duplicate payment file | Trả tiền hai lần | Unique ID, bank status inquiry, reconciliation |
| Payment block bị bỏ qua | Thanh toán khoản tranh chấp | Review exception và approval |
| Payment run sai ngày | Lỡ cut-off hoặc trả sớm | Kiểm tra due date, value date và calendar |
| Bank interface lỗi | Trạng thái payment không rõ | Queue, acknowledgment, retry có kiểm soát |
| Statement thiếu dòng | Reconciliation sai | Kiểm tra statement sequence/completeness |
| Cash application nhầm khách | AR và aging sai | Match nhiều chiều, review unmatched |
| Unapplied cash tồn lâu | Báo cáo công nợ sai | Owner, aging và escalation |
| Dunning nhầm khoản đã trả | Ảnh hưởng quan hệ khách hàng | Kiểm tra receipt/unapplied trước khi nhắc |
| Clearing account treo | Sai lệch không được xử lý | Aging, owner và reconciliation định kỳ |

## 20. Báo cáo và chỉ số theo dõi

### 20.1. AP/payment

- Tổng giá trị và số lệnh trong proposal.
- Số khoản bị block và lý do.
- Tỷ lệ payment accepted/executed/rejected.
- Payment exception theo ngân hàng/nhà cung cấp.
- Số payment pending/unknown.
- Tỷ lệ thanh toán đúng hạn.
- Số payment trùng bị phát hiện.
- Giá trị AP open items theo aging.

### 20.2. Bank reconciliation

- Tỷ lệ statement lines được match tự động.
- Số dòng unmatched và tuổi tồn.
- Số tiền trong clearing/suspense.
- Bank fee/interest chưa ghi nhận.
- Chênh lệch bank balance và book balance.
- Thời gian hoàn tất reconciliation.
- Statement completeness theo tài khoản/ngày.

### 20.3. AR/collections

- AR aging theo customer và bucket.
- DSO theo định nghĩa được phê duyệt.
- Collection effectiveness.
- Promise-to-pay kept/broken.
- Disputed amount và dispute aging.
- Unapplied cash và tuổi tồn.
- Short-pay/write-off theo lý do.
- Tỷ lệ thu hồi khoản quá hạn.

### 20.4. Nguyên tắc diễn giải

Một tỷ lệ match tự động cao không đủ nếu các dòng unmatched có giá trị lớn. DSO giảm có thể do thay đổi cơ cấu bán hàng hoặc thời điểm ghi nhận, không nhất thiết do collection tốt hơn. Cần đọc chỉ số cùng với chất lượng dữ liệu, ngoại lệ và xu hướng theo khách hàng.

## 21. Xử lý ngoại lệ và escalation

### 21.1. Ma trận xử lý

| Ngoại lệ | Owner đầu tiên | Hướng xử lý |
| --- | --- | --- |
| Supplier bank data sai | Vendor master owner/Treasury | Xác minh độc lập, sửa và duyệt lại |
| Invoice duplicate suspected | AP | Tra chứng từ gốc, giữ payment block |
| Payment rejected | Treasury/AP | Đọc reason code, xác minh trạng thái, sửa nguyên nhân |
| Payment status unknown | Treasury | Tra cứu ngân hàng, không gửi lại mù |
| Bank statement thiếu | Bank reconciliation/Treasury | Yêu cầu statement đầy đủ, kiểm tra sequence |
| Bank fee không rõ | Treasury/Finance | Xác nhận biểu phí và chứng từ |
| Receipt chưa rõ payer | AR/Collections | Theo remittance, liên hệ khách hàng qua kênh chuẩn |
| Short-pay/dispute | AR/Commercial | Phân loại deduction và xử lý phần tranh chấp |
| GL/subledger lệch | Finance controller | Trace posting, clearing và cutoff |
| Interface lỗi | IT/integration | Kiểm tra queue, message ID và replay có kiểm soát |

### 21.2. Khi nào cần dừng?

Dừng phát hành payment nếu beneficiary không được xác minh, proposal sai, approval thiếu hoặc trạng thái lệnh cũ chưa rõ. Dừng cash application nếu không xác định được payer/invoice. Dừng đóng reconciliation nếu statement chưa đầy đủ hoặc có chênh lệch trọng yếu chưa giải thích.

### 21.3. Escalation

Escalate theo mức độ ảnh hưởng, giá trị, thời gian cut-off, rủi ro tiền và khả năng vi phạm SoD. Mỗi ngoại lệ phải có owner, next action, due date và bằng chứng đóng.

## 22. Đóng chu kỳ đầu và ký xác nhận

### 22.1. First-cycle close pack

Hồ sơ chu kỳ đầu nên gồm:

- Payment run parameters và run ID.
- Payment proposal, excluded items và approval history.
- Payment file ID, control total và transmission log.
- Bank acknowledgment/execution status.
- Bank statement và completeness check.
- Bank reconciliation và unmatched item register.
- AP/AR subledger-to-GL reconciliation.
- AR aging, collection action và promise-to-pay.
- Unapplied cash và dispute register.
- Bank fee/interest/FX journals.
- Ticket/incident/known issue liên quan.
- Sign-off của AP, Treasury, AR và Finance controller.

### 22.2. Điều kiện hoàn tất

- Payment được xác nhận theo trạng thái ngân hàng.
- Không có payment unknown bị gửi lại hoặc clear sai.
- AP open items và GL control account khớp.
- Statement đầy đủ và bank reconciliation có kết quả.
- Bank fee/interest và giao dịch ngoài dự kiến có owner.
- AR receipt được phân bổ đúng hoặc ghi nhận unapplied cash có kiểm soát.
- Aging và collection actions được cập nhật.
- Clearing/suspense có owner và hạn xử lý.
- Các ngoại lệ trọng yếu được xử lý hoặc chấp nhận theo thẩm quyền.

### 22.3. Người ký

AP xác nhận proposal và open items; Treasury xác nhận payment và trạng thái ngân hàng; bank reconciliation accountant xác nhận statement; AR/Collections xác nhận cash application và aging; Finance controller xác nhận subledger/GL và close pack. Người ký cần đúng thẩm quyền và độc lập với thao tác cần kiểm soát.

## 23. Sai lầm thường gặp trong chu kỳ tiền đầu tiên

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chạy payment trước khi rà master | Chuyển sai tài khoản | Xác minh supplier bank details |
| Coi proposal là payment đã hoàn tất | AP bị clear trước khi ngân hàng thực thi | Theo dõi trạng thái ngân hàng |
| Gửi lại file sau timeout ngay lập tức | Payment duplicate | Tra cứu reference trước retry |
| Bỏ qua payment block | Thanh toán khoản tranh chấp | Review block và approval |
| Match sao kê chỉ theo amount | Gán nhầm giao dịch | Match nhiều chiều |
| Gán tiền chưa rõ cho khách gần đúng | Sai AR và aging | Unapplied cash có owner |
| Dunning khi chưa kiểm tra receipt | Nhắc nợ nhầm | Kiểm tra bank/cash application |
| Đóng clearing không có chứng từ | Che giấu sai lệch | Bằng chứng và approval |
| Không đối chiếu subledger với GL | Báo cáo tài chính sai | Reconciliation theo kỳ |
| Không có owner cho ngoại lệ | Khoản treo tồn lâu | Owner, due date và escalation |

## 24. Checklist nghiệm thu chu kỳ thanh toán, ngân hàng và thu hồi công nợ đầu tiên

- [ ] Supplier/customer master và bank details đã được xác minh.
- [ ] Payment terms, due date, calendar và payment method đúng.
- [ ] AP open items khớp GL và các payment block được rà soát.
- [ ] Payment proposal có tham số, run ID và excluded-item reason.
- [ ] Beneficiary, bank account, amount và currency được kiểm tra.
- [ ] Maker/checker và approval matrix hoạt động đúng.
- [ ] Payment file có control total, bảo vệ và transmission log.
- [ ] Bank acknowledgment được phân biệt với accepted/executed.
- [ ] Timeout/unknown status được tra cứu trước retry.
- [ ] Payment rejected được xử lý và AP status cập nhật đúng.
- [ ] Bank statement đầy đủ theo tài khoản và ngày.
- [ ] Bank reconciliation match theo amount, reference, date và account.
- [ ] Bank fee, interest, FX và unmatched item có owner.
- [ ] AR aging và collection priority được rà soát.
- [ ] Remittance advice được xác minh trước cash application.
- [ ] Partial payment, short-pay và overpayment được xử lý theo policy.
- [ ] Unapplied cash có owner, case và hạn xử lý.
- [ ] Dunning loại trừ khoản dispute/đã trả theo policy.
- [ ] AR/AP subledger khớp GL control accounts.
- [ ] First-cycle close pack có đầy đủ bằng chứng và chữ ký.

**Nguyên tắc cần nhớ:** một đợt thanh toán chỉ hoàn tất khi trạng thái ngân hàng được xác nhận và AP được xử lý đúng; bank reconciliation chỉ hoàn tất khi sao kê đầy đủ, giao dịch được match hoặc có ngoại lệ với owner; thu hồi công nợ chỉ đáng tin khi tiền được phân bổ đúng khách hàng và hóa đơn. Không gửi lại lệnh chưa rõ trạng thái, không gán tiền chưa xác định và không đóng chênh lệch khi chưa có bằng chứng.
