# Kiểm tra người tạo và người duyệt độc lập trước khi cho phép xuất tệp

> **Chương:** Mô phỏng giao dịch ngân hàng  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Thiết kế quy trình tạo, kiểm tra, phê duyệt và xuất tệp thanh toán có phân tách nhiệm vụ.
2. Phân biệt người lập lệnh (maker), người kiểm tra/phê duyệt (checker/approver) và người thực hiện xuất hoặc truyền tệp (releaser/operator).
3. Xác định điều kiện kiểm soát ở cấp lệnh thanh toán, từng dòng, tổng lô và tệp ngân hàng.
4. Thiết lập quyền hệ thống để người tạo không thể tự phê duyệt hoặc tự mở quyền xuất tệp.
5. Bảo vệ tệp đã được duyệt khỏi thay đổi, thay thế hoặc gửi lặp ngoài quy trình.
6. Xử lý ACK, timeout, từ chối một phần, sao kê và kết quả không rõ mà không phát sinh thanh toán trùng.
7. Lưu bằng chứng, audit trail và kiểm thử quy trình maker-checker trong môi trường thử.

## 2. Mục đích của kiểm soát maker-checker

Tệp thanh toán ngân hàng là đầu vào để chuyển tiền ra khỏi doanh nghiệp. Sai người thụ hưởng, số tài khoản, số tiền, tiền tệ hoặc mã ngân hàng có thể gây thất thoát và khó thu hồi. Một người vừa tạo lệnh vừa tự kiểm tra, phê duyệt và xuất tệp có thể vô tình hoặc cố ý đưa giao dịch không hợp lệ ra khỏi ERP.

**Maker-checker** là nguyên tắc tách người chuẩn bị giao dịch khỏi người độc lập kiểm tra và phê duyệt. Với thanh toán, cần thiết kế thêm quyền xuất/truyền tệp để chỉ một phiên bản lệnh đã được duyệt mới có thể rời hệ thống.

Kiểm soát này nhằm bảo đảm:

- Người lập có trách nhiệm chuẩn bị dữ liệu và căn cứ.
- Người duyệt kiểm tra độc lập người thụ hưởng, hóa đơn, số tiền, tài khoản chi và tổng lô.
- Hệ thống thực thi phân tách nhiệm vụ (SoD), không chỉ dựa vào lời nhắc trong quy trình.
- Tệp xuất ra đúng với nội dung đã duyệt.
- Mọi sửa đổi sau phê duyệt làm mất hiệu lực phê duyệt cũ và yêu cầu kiểm tra lại.
- Giao dịch đã gửi được theo dõi đến kết quả ngân hàng và sao kê.

**Nguyên tắc kiểm soát:** không mở quyền xuất tệp khi chưa hoàn tất xác minh dữ liệu, phê duyệt độc lập và kiểm tra toàn vẹn của đúng phiên bản lệnh.

## 3. Phân biệt các đối tượng trong quy trình thanh toán

Không nên dùng từ “payment” cho mọi thành phần vì mỗi đối tượng có trạng thái và kiểm soát khác nhau.

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| **Invoice/open payable** | Khoản phải trả đã được ghi nhận và còn phải thanh toán | IV-81, IV-82, IN-08 |
| **Payment proposal** | Danh sách khoản dự kiến thanh toán theo due date, hold và điều kiện | Đề xuất trả NCC-08 và VC-01 |
| **Payment instruction** | Lệnh thanh toán cho một người thụ hưởng | P1, P2 |
| **Payment batch** | Tập hợp các lệnh được kiểm tra và xử lý cùng đợt | PAY-08 |
| **Payment file** | Tệp theo format đã thỏa thuận với ngân hàng | File XML/CSV/fixed-width theo bank spec |
| **Bank acknowledgement/status** | Phản hồi ngân hàng về việc nhận, chấp nhận, từ chối hoặc xử lý | ACK-08, rejection |
| **Bank statement line** | Dòng sao kê ghi nợ thực tế hoặc trạng thái tiền | BK-81, BK-82 |
| **ERP clearing/reconciliation** | Đối chiếu lệnh, hóa đơn, ngân hàng và bút toán | Payment clearing |

Một invoice được chọn vào payment proposal chưa có nghĩa là đã thanh toán. Một file được export chưa chứng minh ngân hàng đã nhận lệnh. Một ACK xác nhận nhận tệp cũng chưa chắc là tiền đã được ghi nợ. Cần quản lý từng trạng thái riêng.

## 4. Vai trò và phân tách nhiệm vụ

### 4.1. Các vai trò chính

| Vai trò | Trách nhiệm | Quyền không nên có trong cùng giao dịch |
|---|---|---|
| **Requester** | Đề nghị thanh toán và cung cấp căn cứ | Không tự duyệt khoản do mình đề nghị nếu policy yêu cầu độc lập |
| **Maker / Payment preparer** | Chọn hóa đơn, lập payment instruction và payment batch | Không tự checker/approver lệnh do mình tạo |
| **Checker** | Kiểm tra độc lập người thụ hưởng, chứng từ, tài khoản, số tiền và tổng lô | Không sửa dữ liệu rồi tự xác nhận phần vừa sửa |
| **Approver** | Phê duyệt theo hạn mức và thẩm quyền | Không phê duyệt giao dịch ngoài scope/hạn mức |
| **Releaser / File operator** | Xuất hoặc truyền đúng tệp đã duyệt | Không thay nội dung hoặc tự nâng trạng thái approval |
| **Treasury** | Quản lý tài khoản chi, thanh khoản và lịch thanh toán | Không bỏ qua approval workflow |
| **AP Accountant** | Đối chiếu invoice, công nợ và trạng thái thanh toán | Không xác nhận đã thanh toán chỉ dựa trên file export |
| **Bank Integration Operator** | Theo dõi truyền tệp, ACK, trạng thái và lỗi kỹ thuật | Không tự thay người thụ hưởng hoặc số tiền |
| **Control/Audit** | Rà soát SoD, audit trail và bằng chứng | Không tham gia tạo giao dịch rồi tự kiểm toán |

Một nhân viên có thể giữ nhiều vai trò trong tổ chức, nhưng không được thực hiện các vai trò xung đột trên cùng một batch hoặc giao dịch nếu chính sách yêu cầu độc lập.

### 4.2. RACI tham khảo

| Hoạt động | Maker | Checker | Approver | Releaser | Treasury/AP Control |
|---|---|---|---|---|---|
| Chọn invoice đủ điều kiện | R | C | I | I | A/C |
| Lập payment batch | R | C | I | I | A |
| Kiểm tra chi tiết từng dòng | C | R | A theo hạn mức | I | C |
| Kiểm tra tổng lô và tài khoản chi | C | R | A theo hạn mức | I | C |
| Phê duyệt batch | I | C | A/R | I | C |
| Tạo final export package | I | C | A | R theo quyền | C |
| Truyền tệp/nhận ACK | I | I | I | R | A/C |
| Đối chiếu sao kê | I | C | I | C | A/R |
| Xử lý payment unknown/rejection | C | R/C | A theo trường hợp | C | A/R |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Đây là mẫu; doanh nghiệp phải cấu hình theo hạn mức, pháp nhân và quy định kiểm soát của mình.

### 4.3. Người duyệt phải độc lập thực chất

Độc lập không chỉ có nghĩa tên đăng nhập khác nhau. Cần kiểm tra:

- Maker và checker có phải cùng một tài khoản, user alias hoặc service account không?
- Checker có quyền sửa nội dung payment batch trước khi duyệt không?
- Người tạo có thể dùng quyền admin để tự cấp quyền approve/export không?
- Có thể phê duyệt qua tài khoản ủy quyền không hợp lệ hoặc hết hạn không?
- Một người có thể tạo hai user để tự hoàn tất cả hai bước không?
- Releaser có thể xuất một file khác với phiên bản được duyệt không?

Hệ thống phải lưu user ID thực, thời điểm, vai trò, quyền ủy quyền và session/context liên quan. Không chỉ lưu tên hiển thị.

## 5. Xác minh người thụ hưởng và dữ liệu ngân hàng

### 5.1. Kiểm tra trước khi đưa invoice vào batch

Với từng khoản phải trả, maker và checker phải có khả năng xác định:

- Supplier/vendor ID và pháp nhân mua hàng.
- Tên người thụ hưởng đã xác minh.
- Tài khoản ngân hàng và ngân hàng nhận theo hồ sơ được phê duyệt.
- Currency và quốc gia/kênh thanh toán.
- Invoice number, ngày hóa đơn, số dư còn phải trả.
- Payment terms, due date, discount và payment hold.
- Credit memo, payment trước đó hoặc khoản bù trừ liên quan.
- Trạng thái supplier/site và phạm vi cho phép mua/thanh toán.

Không chọn tài khoản ngân hàng chỉ dựa vào nội dung email hoặc file mới gửi từ người yêu cầu thay đổi. Thay đổi bank details cần quy trình xác minh độc lập qua đầu mối đã đăng ký và phê duyệt theo policy.

### 5.2. Phân biệt purchasing block và payment hold

Supplier có thể bị chặn tạo đơn mua mới nhưng vẫn còn hóa đơn hợp lệ cần thanh toán. Ngược lại, supplier có thể được phép nhận hàng nhưng payment bị hold do thay đổi tài khoản đang xác minh.

Trước khi lập payment proposal, phải kiểm tra đúng trạng thái:

- Purchasing block.
- Invoice/payment block.
- Bank detail verification status.
- Legal/compliance hold.
- Dispute hoặc quality hold ảnh hưởng nghĩa vụ thanh toán.

Không tự gỡ khóa đối tác hoặc payment hold chỉ để hoàn tất batch. Chỉ người có thẩm quyền được gỡ đúng loại khóa, đúng phạm vi và có bằng chứng.

### 5.3. Thay đổi tài khoản ngân hàng

Một quy trình an toàn:

1. Requester gửi yêu cầu và tài liệu qua kênh chính thức.
2. Data Steward kiểm tra tính đầy đủ và so sánh với hồ sơ hiện tại.
3. Treasury/AP xác minh độc lập với đầu mối đã đăng ký trước đó.
4. Người phê duyệt độc lập chấp thuận hoặc từ chối.
5. Hệ thống ghi giá trị cũ/mới, effective date, người xác minh và người duyệt.
6. Chỉ sau khi trạng thái verified/approved, payment proposal mới được dùng dữ liệu mới.

Nếu yêu cầu bị từ chối, giữ tài khoản cũ đã xác minh theo quyết định có thẩm quyền; không dùng tài khoản mới chỉ vì nó xuất hiện trong file thanh toán.

## 6. Lập payment proposal có kiểm soát

### 6.1. Điều kiện chọn khoản phải trả

Payment proposal nên được tạo từ AP open items đủ điều kiện, không nhập lại số tiền thủ công nếu đã có invoice được ghi nhận.

Các điều kiện cần kiểm tra:

- Invoice đã được ghi nhận và không bị hủy.
- Goods/service receipt và matching đã hoàn tất theo quy trình.
- Due date phù hợp với lịch thanh toán.
- Không có payment hold, dispute hoặc block chưa được gỡ.
- Số dư còn phải trả lớn hơn 0.
- Không có payment/credit memo/offset đã được ghi nhận cho cùng nghĩa vụ.
- Supplier, bank details và payment method đã được xác minh.
- Currency, legal entity và tài khoản chi phù hợp.

### 6.2. Kiểm soát chọn trùng

Một invoice có thể xuất hiện trong nhiều proposal nếu trạng thái open item không được cập nhật hoặc proposal cũ chưa bị đóng. Cần kiểm tra:

- Invoice ID + legal entity + supplier.
- Open amount còn lại.
- Payment proposal/batch đang giữ khoản đó.
- Payment instruction đã tạo, đã gửi hay đã settle.
- Credit memo hoặc partial payment đã áp dụng.

Nếu một invoice đã được gắn với lệnh thanh toán đang pending, không đưa toàn bộ số tiền vào batch mới trừ khi hệ thống xác định rõ phần còn lại và trạng thái trước đó.

### 6.3. Quy tắc partial payment

Nếu thanh toán một phần:

- Lưu original invoice amount.
- Lưu amount của payment instruction.
- Lưu residual amount sau payment.
- Liên kết payment với invoice gốc.
- Không đánh dấu invoice Paid nếu còn số dư.
- Kiểm tra các lần thanh toán trước và payment đang chờ ngân hàng.

## 7. Lập payment instruction và batch

### 7.1. Các trường của payment instruction

| Trường | Ý nghĩa |
|---|---|
| Payment ID | Mã lệnh duy nhất |
| Supplier/beneficiary ID | Đối tượng nhận tiền |
| Legal entity | Pháp nhân chi trả |
| Bank account reference | Tham chiếu tài khoản đã xác minh |
| Invoice references | Hóa đơn được thanh toán |
| Amount/currency | Số tiền và tiền tệ |
| Value date | Ngày giá trị dự kiến |
| Payment method | Kênh thanh toán |
| Debit account | Tài khoản nguồn chi |
| Payment purpose/reference | Nội dung và tham chiếu chuyển tiền |
| Source document/version | Nguồn tạo lệnh và phiên bản |
| Hold/eligibility status | Kết quả kiểm tra điều kiện |

Không đưa số tài khoản thật hoặc credential vào dữ liệu đào tạo. Trong hệ thống thực, trường nhạy cảm phải được bảo vệ, mask và chỉ hiển thị cho vai trò có quyền.

### 7.2. Các trường của payment batch

- Batch ID và batch version.
- Legal entity, bank account, currency và payment date.
- Danh sách payment instruction IDs.
- Số lượng dòng và tổng tiền.
- Phân loại payment type và bank format.
- Maker, created timestamp và source run.
- Checker/approver và approval timestamp.
- File generation/export status.
- File hash/checksum và transmission reference.
- Bank acknowledgement và reconciliation status.

### 7.3. Kiểm tra tổng lô

Trước khi gửi checker, maker cần kiểm tra:

1. Số dòng trong batch bằng số lệnh đã chọn.
2. Tổng batch bằng tổng các payment instruction.
3. Mỗi dòng có một supplier/invoice reference hợp lệ.
4. Không có dòng trùng payment ID hoặc cùng nghĩa vụ thanh toán.
5. Currency và debit account nhất quán hoặc được tách batch theo rule.
6. Tổng tiền không vượt hạn mức tài khoản/người phê duyệt.
7. Payment hold và bank verification đều đạt.

Ví dụ:

\[
\text{Batch Total}=\sum_{i=1}^{n}\text{Payment Amount}_i
\]

Không chỉ kiểm tra tổng tiền. Cần kiểm tra cả số dòng, danh sách người thụ hưởng, invoice reference và số tiền từng dòng.

## 8. Kiểm tra độc lập của checker

### 8.1. Checker không chỉ nhìn vào tổng tiền

Checker cần đối chiếu dữ liệu trên màn hình/hồ sơ nguồn với nội dung batch:

| Nội dung | Câu hỏi kiểm tra |
|---|---|
| Beneficiary | Đúng supplier/đối tượng nhận và pháp nhân không? |
| Bank details | Tài khoản đã được xác minh và đúng currency/bank không? |
| Invoice | Có invoice thật, đã ghi nhận, còn mở và không bị thanh toán trước không? |
| Amount | Số tiền khớp open amount sau credit memo/partial payment không? |
| Due date | Có đúng kỳ hạn và lịch thanh toán không? |
| Payment hold | Có hold/dispute/bank verification pending không? |
| Debit account | Có đúng pháp nhân, tài khoản nguồn và hạn mức không? |
| Duplicate | Có payment instruction/batch khác cho cùng nghĩa vụ không? |
| Batch total | Tổng và số dòng khớp danh sách chi tiết không? |
| Bank format | Mapping, currency, value date và field bắt buộc hợp lệ không? |

### 8.2. Kiểm tra mẫu hay kiểm tra toàn bộ?

Với batch chuyển tiền, các trường quyết định việc chuyển tiền như beneficiary, bank account, amount, currency và invoice reference cần được kiểm tra đầy đủ theo quy trình kiểm soát đã phê duyệt. Không áp dụng kiểm tra mẫu cho các trường nhạy cảm nếu điều đó có thể để một dòng sai được xuất.

Có thể tự động hóa kiểm tra toàn bộ dòng bằng rule engine và đối chiếu checksum. Checker vẫn cần xem các ngoại lệ, tổng lô, thay đổi nhạy cảm và kết quả validation; không chỉ bấm approve vì hệ thống hiện trạng thái xanh.

### 8.3. Checker cần truy cập nguồn độc lập

Checker nên mở chứng từ nguồn hoặc báo cáo read-only từ ERP, master data và hồ sơ phê duyệt. Không chỉ dựa vào spreadsheet do maker gửi vì spreadsheet có thể bị chỉnh sửa ngoài hệ thống.

Khi bank details vừa thay đổi, checker cần nhìn thấy:

- Giá trị hiện tại đã xác minh.
- Lịch sử thay đổi và approval ID.
- Ngày hiệu lực.
- Người xác minh độc lập.
- Trạng thái hold/verification.

### 8.4. Từ chối phải có lý do

Checker có thể:

- Approve toàn batch.
- Reject toàn batch.
- Return for correction.
- Hold một hoặc nhiều dòng nếu hệ thống hỗ trợ partial approval.

Mỗi hành động phải có reason code, comment khi cần, timestamp và trạng thái. Không sửa trực tiếp nội dung batch dưới danh nghĩa checker rồi tự approve mà không tạo change/version mới.

## 9. Ma trận thẩm quyền phê duyệt

### 9.1. Hạn mức theo vai trò

Doanh nghiệp cần cấu hình ma trận theo:

- Legal entity và debit account.
- Currency và amount.
- Payment type (domestic, cross-border, urgent, payroll, tax).
- Risk class của người thụ hưởng.
- Mức độ thay đổi bank details.
- Người tạo và quan hệ xung đột.

Ví dụ ma trận minh họa:

| Tổng batch | Checker | Approver | Điều kiện |
|---:|---|---|---|
| Đến 50 triệu | AP Checker | Treasury Supervisor | Maker khác checker |
| Trên 50 đến 500 triệu | AP Checker | Treasury Manager | Hai vai trò độc lập |
| Trên 500 triệu | AP Checker | Finance Director + Treasury approver | Hai cấp phê duyệt |
| Bank details vừa thay đổi | AP/Treasury Control | Approver độc lập theo policy | Có xác minh ngoài hệ thống |

Các hạn mức trên chỉ là ví dụ đào tạo, không phải khuyến nghị hay chính sách mặc định.

### 9.2. Phê duyệt từng dòng và phê duyệt batch

Một số tổ chức duyệt tổng batch; tổ chức khác yêu cầu duyệt từng payment instruction hoặc kết hợp cả hai. Dù mô hình nào, phải xác định rõ:

- Approval bao phủ batch version nào?
- Nếu thêm/bớt một dòng, approval cũ còn hiệu lực không?
- Nếu đổi amount hoặc beneficiary, có cần duyệt lại toàn batch không?
- Partial approval tạo batch con hay thay đổi trạng thái từng dòng?
- Người duyệt có nhìn thấy tổng batch và từng dòng không?

### 9.3. Delegation và vắng mặt

Ủy quyền phải có:

- Người ủy quyền và người được ủy quyền.
- Phạm vi pháp nhân, loại thanh toán và hạn mức.
- Ngày bắt đầu/kết thúc.
- Căn cứ và phê duyệt theo policy.
- Audit về người thực tế thực hiện.

Không cho phép maker tự gán mình làm delegate của checker hoặc dùng tài khoản chung để vượt SoD.

## 10. Cổng kiểm soát trước khi xuất tệp

### 10.1. Ba giai đoạn rõ ràng

**Giai đoạn 1 — Prepare:** maker tạo payment instructions và batch; hệ thống có thể tạo preview/draft trong vùng nội bộ nhưng không cho truyền ra ngoài.

**Giai đoạn 2 — Review and approve:** checker kiểm tra từng dòng và tổng batch; approver phê duyệt đúng version. Hệ thống ghi nhận approval gắn với hash/version của nội dung.

**Giai đoạn 3 — Release/export:** chỉ khi mọi điều kiện đạt, hệ thống mới mở nút export/release hoặc cho phép service account tạo tệp cuối. Tệp được tạo từ đúng batch version đã duyệt và khóa nội dung.

### 10.2. Điều kiện mở cổng export

Hệ thống chỉ cho phép xuất khi:

- Batch status = Approved.
- Maker ID khác checker/approver theo SoD policy.
- Approval còn hiệu lực và đúng scope/hạn mức.
- Tất cả dòng có beneficiary, bank details và invoice references hợp lệ.
- Không có hold hoặc exception chưa được duyệt.
- Batch version/hash vẫn khớp nội dung đã duyệt.
- Tổng tiền, số dòng và debit account đã được xác nhận.
- Bank format validation đạt.
- Không có batch/payment duplicate đang pending.
- Người thực hiện export có quyền releaser phù hợp.

Nếu một điều kiện không đạt, export bị khóa và hệ thống phải hiển thị lý do cụ thể.

### 10.3. Mọi thay đổi sau approval phải vô hiệu hóa approval cũ

Nếu thay đổi một trong các trường:

- Beneficiary/bank account.
- Invoice reference.
- Amount/currency.
- Value date/debit account.
- Payment method hoặc bank format.
- Thêm/bớt dòng.

thì batch phải tăng version hoặc tạo batch mới; approval cũ không được tái sử dụng. Checker và approver phải xem lại đúng nội dung cuối cùng trước khi export.

### 10.4. Không cho phép bypass qua API hoặc file system

Kiểm soát phải nằm ở backend/service permission, không chỉ ẩn nút trên giao diện. Cần ngăn:

- Gọi API export trực tiếp khi batch chưa Approved.
- Tải file draft từ thư mục tạm.
- Dùng service account không có kiểm soát.
- Sửa file sau approval rồi gửi qua kênh khác.
- Tái sử dụng URL download/token hết hạn hoặc của batch khác.
- Chạy script/batch job bỏ qua workflow.

## 11. Tạo và bảo vệ tệp thanh toán

### 11.1. Kiểm tra bank format

Tệp phải theo đặc tả ngân hàng/đối tác được xác nhận:

- Encoding và character set.
- Field order, field length và delimiter.
- Date/time format và timezone.
- Currency, decimal precision và rounding.
- Beneficiary/account identifier.
- Bank/branch code và payment method.
- Batch control total và record count.
- Reference/invoice remittance information.
- Header/trailer và checksum nếu định dạng yêu cầu.

Không tự đoán format từ một file mẫu cũ. Cần version bank specification, môi trường thử và xác nhận từ ngân hàng hoặc nhà cung cấp kết nối.

### 11.2. File generation và hash

Sau approval:

1. Hệ thống tạo file từ batch version đã duyệt.
2. Validate schema/format lần cuối.
3. Tính checksum/hash cho đúng bytes của file cuối.
4. Ghi manifest gồm batch ID/version, file name, hash, record count, total amount và timestamp.
5. Nếu cần, ký số/mã hóa theo cơ chế bảo mật và khóa đã được phê duyệt.
6. Khóa file ở vùng staging; không cho sửa nội dung.
7. Releaser chỉ được lấy đúng artifact đã được duyệt.

Hash giúp phát hiện thay đổi file sau khi tạo. Nó không thay thế chữ ký phê duyệt hoặc kiểm tra nội dung. Approval cần gắn với batch version và file manifest/hash để chứng minh file xuất đúng với lệnh đã duyệt.

### 11.3. Tên file và chống ghi đè

Tên file nên có định danh duy nhất theo batch/version/ngày hoặc quy ước ngân hàng. Không dùng tên chung dễ ghi đè. Nếu phải tạo lại:

- Ghi file version mới.
- Giữ file cũ và trạng thái superseded/cancelled.
- Lưu lý do, người yêu cầu và phê duyệt lại.
- Đảm bảo ngân hàng không nhận cả hai phiên bản như hai lệnh độc lập.

### 11.4. Bảo vệ tệp và thông tin nhạy cảm

- Chỉ lưu file ở vùng được phê duyệt và giới hạn quyền.
- Mã hóa khi lưu/truyền theo policy.
- Không gửi file qua email cá nhân hoặc chia sẻ công khai.
- Không log đầy đủ số tài khoản hoặc thông tin xác thực.
- Hạn chế thời gian tồn tại của bản export và bản tải xuống.
- Ghi người tạo, người tải, thời điểm và kênh truyền.
- Xóa bản tạm theo retention policy đã được xác nhận.

## 12. Truyền tệp và theo dõi trạng thái ngân hàng

### 12.1. Các trạng thái sau export

| Trạng thái | Ý nghĩa |
|---|---|
| Draft | Đang chuẩn bị |
| Pending Checker | Chờ kiểm tra độc lập |
| Pending Approval | Chờ người có thẩm quyền |
| Approved | Đã duyệt đúng version |
| Export Ready | Đạt điều kiện tạo file cuối |
| Exported | File đã được tạo/tải ra khỏi ERP |
| Submitted | Đã truyền tới ngân hàng |
| Acknowledged | Ngân hàng xác nhận nhận thông điệp/tệp |
| Accepted/Rejected | Ngân hàng chấp nhận hoặc từ chối toàn bộ/một phần |
| Processing | Đang xử lý |
| Settled/Paid | Đã có kết quả ghi nợ/thanh toán theo xác nhận |
| Unknown | Chưa xác định được kết quả |
| Reconciled | Đã đối chiếu với sao kê và sổ cái |

Không gộp Exported, Submitted, Acknowledged và Settled thành một trạng thái Paid.

### 12.2. ACK không đồng nghĩa thanh toán hoàn tất

ACK có thể chỉ xác nhận ngân hàng đã nhận file hoặc thông điệp. Cần biết rõ contract trả ACK ở bước nào. Trạng thái thanh toán cuối cần dựa vào response status, bank statement hoặc xác nhận chính thức.

### 12.3. Truyền tệp an toàn

Quy trình cần:

- Kênh truyền được phê duyệt (host-to-host/SFTP/API/portal).
- Xác thực và quản lý khóa/credential an toàn.
- File ID/batch reference duy nhất.
- ACK/NACK và correlation reference.
- Retry truyền tải không tạo payment instruction mới.
- Ghi timestamp gửi, nhận, response và file hash.
- Kiểm tra file đã truyền có đúng artifact đã duyệt.

Nếu truyền lại do lỗi mạng, phải xác định ngân hàng đã nhận file chưa. Không đổi file ID hoặc payment IDs để vượt lỗi mà chưa đối chiếu trạng thái.

## 13. Xử lý timeout, unknown outcome và từ chối một phần

### 13.1. Timeout không chứng minh ngân hàng chưa nhận lệnh

Một request có thể đã tới ngân hàng và được xử lý, nhưng phản hồi bị mất. Nếu ERP tạo batch mới và gửi lại toàn bộ, ngân hàng có thể thực hiện thanh toán lần hai.

Khi trạng thái không rõ:

1. Đóng băng việc gửi lại batch hoặc dòng liên quan.
2. Tra cứu theo batch ID, payment ID, file reference và idempotency key.
3. Kiểm tra ACK, bank portal, API status hoặc kênh xác nhận chính thức.
4. Đối chiếu sao kê và trạng thái từng payment instruction.
5. Chỉ retry truyền tải cùng artifact/reference nếu ngân hàng xác nhận chưa nhận hoặc contract hỗ trợ idempotent resubmission.
6. Nếu đã ghi nợ, cập nhật trạng thái và không gửi lại.
7. Nếu vẫn unknown, chuyển Treasury/Finance xử lý; không tự suy đoán.

### 13.2. Phân biệt lỗi tệp và lỗi từng dòng

| Loại kết quả | Ví dụ | Cách xử lý |
|---|---|---|
| File-level rejection | Sai format, signature, account header hoặc tổng kiểm soát | Giữ batch, sửa theo quy trình, tạo version mới và phê duyệt lại |
| Line-level rejection | Mã thụ hưởng không hợp lệ ở P2 | Chỉ xử lý dòng bị từ chối; giữ các dòng đã được chấp nhận |
| Partial acceptance | P1 accepted, P2 rejected | Theo dõi hai trạng thái độc lập |
| Unknown line status | Không có response cho P1 | Tra cứu P1 theo reference và sao kê trước retry |
| Settlement mismatch | Sao kê ghi số tiền khác lệnh | Đưa vào reconciliation exception, không tự điều chỉnh |

Không gửi lại toàn bộ batch khi chỉ một dòng bị từ chối. Việc gửi lại phải giới hạn đúng dòng chưa thanh toán, với ID/replay reference theo contract.

### 13.3. Payment state machine theo từng dòng

Một batch có thể chứa nhiều payment instruction với trạng thái khác nhau. Cần lưu trạng thái riêng:

~~~text
Prepared
  -> Approved
  -> Exported
  -> Submitted
  -> Acknowledged
  -> Accepted / Rejected
  -> Processing
  -> Settled / Failed / Unknown
  -> Reconciled
~~~

Không bắt buộc mọi ngân hàng trả đủ các trạng thái trên; mapping trạng thái cần được định nghĩa theo bank specification. Một dòng Rejected không được làm thay đổi dòng Settled; một dòng Unknown không được coi là Rejected.

### 13.4. Retry và idempotency cho payment

Idempotency key của payment nên được giữ ổn định cho cùng ý định thanh toán, ví dụ:

~~~text
Legal Entity
  + Payment Instruction ID
  + Payment Version
  + Bank Submission Reference
~~~

Không sinh payment ID mới cho mỗi lần retry. Nếu cần sửa người thụ hưởng hoặc số tiền sau khi ngân hàng từ chối, tạo version/correction được duyệt và liên kết với payment instruction gốc. Nếu lệnh đã Settled, điều chỉnh phải theo quy trình nghiệp vụ khác; không replay lệnh đã hoàn tất.

## 14. Đối chiếu sao kê và ghi nhận kế toán

### 14.1. Ba nguồn cần khớp

Đối chiếu thanh toán cần ba lớp:

1. **ERP payment batch/instruction:** ai tạo, ai duyệt, trả invoice nào, số tiền và tài khoản nguồn.
2. **Bank response/statement:** ngân hàng nhận gì, chấp nhận/từ chối gì, ghi nợ khi nào và số tiền thực tế.
3. **AP/GL:** invoice còn phải trả bao nhiêu, payment clearing và cash/bank account đã được hạch toán thế nào.

### 14.2. Trường đối chiếu

- Batch ID, payment ID, bank reference và statement line ID.
- Beneficiary/supplier ID và tài khoản đã mask/đối chiếu.
- Invoice number và legal entity.
- Amount, currency, bank fee và value date.
- Bank status và ERP payment status.
- Payment clearing document và GL journal.
- Duplicate reference, reversal hoặc return nếu có.

### 14.3. Nguyên tắc ghi nhận

- Chỉ ghi nhận payment settled theo chính sách kế toán và bằng chứng ngân hàng phù hợp.
- Không đóng AP invoice chỉ vì file đã export.
- Nếu ngân hàng đã ghi nợ nhưng ERP chưa nhận response, tra cứu và reconcile trước khi tạo payment mới.
- Nếu bank statement có một dòng cho payment, không tạo thêm một dòng clearing vì ACK được gửi lại.
- Bank fee hoặc chênh lệch phải được hạch toán theo tài khoản và quy trình đã duyệt, không gộp vào số tiền invoice nếu không có căn cứ.

### 14.4. Đối chiếu batch control total

Trước gửi:

\[
\text{Approved Total}=\sum \text{Approved Payment Lines}
\]

Sau phản hồi:

\[
\text{Accepted Total}+\text{Rejected Total}+\text{Unknown Total}
=\text{Submitted Total}
\]

Sau settlement, tổng thực ghi nợ phải đối chiếu được với các dòng bank statement, phí và điều chỉnh có căn cứ. Nếu có partial settlement hoặc bank fee, phải tách các thành phần.

## 15. Audit trail và bằng chứng phê duyệt

### 15.1. Audit tối thiểu

Mỗi batch và payment instruction cần lưu:

| Trường | Bằng chứng |
|---|---|
| Batch ID/version | Định danh batch và phiên bản |
| Payment IDs | Danh sách dòng và invoice reference |
| Maker identity/time | Ai lập và lúc nào |
| Checker identity/time | Ai kiểm tra độc lập và lúc nào |
| Approver identity/time | Ai phê duyệt, hạn mức và phạm vi |
| Releaser identity/time | Ai xuất/truyền file |
| Before/after values | Thay đổi sau khi lập batch |
| Approval decision | Approved, rejected, returned, reason |
| Batch totals | Số dòng, tổng tiền, currency và tài khoản nguồn |
| File manifest/hash | File nào được tạo và xuất |
| Transmission reference | Kênh, thời điểm và mã gửi |
| Bank response | ACK/NACK, line status, bank reference |
| Statement reconciliation | Dòng sao kê và kết quả đối chiếu |
| Exception/replay history | Người xử lý, lý do và phê duyệt |

### 15.2. Approval phải gắn với đúng nội dung

Không chỉ lưu một cờ phê duyệt chung. Phải xác định approval bao phủ:

- Batch ID và version.
- Danh sách payment IDs.
- Beneficiary/bank reference và amount.
- Currency, debit account và value date.
- Batch total và file hash/manifest nếu đã tạo.
- Người duyệt, vai trò, thời điểm và điều kiện.

Nếu nội dung thay đổi, approval trước đó phải bị invalidated. Tạo một approval mới cho version mới.

### 15.3. Lưu trữ và bảo vệ audit

- Chỉ người có quyền được xem payload/payment details.
- Mask bank account và thông tin nhạy cảm trong log.
- Bảo vệ audit log khỏi sửa/xóa trái phép.
- Đồng bộ thời gian hệ thống và timezone.
- Lưu hồ sơ theo retention policy đã được xác nhận.
- Ghi lại việc export/download/replay và truy cập file.
- Tách quyền quản trị ứng dụng khỏi quyền phê duyệt thanh toán.

## 16. Xử lý ngoại lệ và manual control

### 16.1. Các ngoại lệ thường gặp

- Supplier đổi bank details ngay trước ngày trả.
- Invoice có số dư nhưng bị hold/dispute.
- Payment batch sai tổng hoặc sai currency.
- Một dòng bị ngân hàng từ chối, các dòng khác accepted.
- Timeout không rõ ngân hàng đã nhận hay chưa.
- Bank statement ghi nợ nhưng ERP không có response.
- Người tạo và người duyệt bị trùng do delegation hoặc cấu hình role.
- File bị thay đổi sau approval hoặc hash không khớp.

### 16.2. Hồ sơ exception

Mỗi exception cần:

- Exception ID và batch/payment ID.
- Error code, mô tả và thời điểm phát hiện.
- Source/target/bank reference.
- Số tiền, currency và beneficiary đã mask.
- Trạng thái giao dịch trước khi xử lý.
- Nguyên nhân gốc và tác động.
- Người chịu trách nhiệm và người phê duyệt.
- Hành động sửa/replay/reverse/close.
- Bằng chứng và kết quả reconciliation.

### 16.3. Không xử lý bằng cách sửa số dư trực tiếp

Nếu ngân hàng đã ghi nợ nhưng ERP đang Pending, không tự sửa AP invoice thành Paid bằng thao tác cơ sở dữ liệu. Cần tra cứu payment reference, xác minh sao kê, tạo/cập nhật payment status theo quy trình được hỗ trợ và đối chiếu GL. Nếu có giao dịch sai, xử lý bằng reversal/adjustment có chứng từ và phê duyệt.

## 17. Tình huống thực hành PAY-08: người lập, người duyệt và tệp thanh toán

> **Phạm vi:** Mô phỏng TM-08 của công ty thương mại TM01, dùng VND và dữ liệu ngân hàng giả lập trong môi trường thử. Không sử dụng tài khoản hoặc thông tin xác thực thật.

### 17.1. Dữ liệu batch ban đầu

Ngày 18/06, NV-LAP lập lô PAY-08 gồm hai payment instructions:

| Payment ID | Người thụ hưởng | Invoice reference | Số tiền |
|---|---|---|---:|
| P1 | NCC-08 | IV-81 và IV-82 | 10.000.000 VND |
| P2 | VC-01 | IN-08 | 1.000.000 VND |
| **Tổng** | | **2 dòng** | **11.000.000 VND** |

P1 thanh toán hai hóa đơn NCC-08: IV-81 là 6.000.000 và IV-82 là 4.000.000. P2 thanh toán hóa đơn cước mua IN-08 của VC-01 là 1.000.000.

NV-LAP là maker, chịu trách nhiệm chọn đúng hóa đơn, người thụ hưởng, tài khoản đã xác minh và số tiền. NV-DUYET là checker/approver độc lập, kiểm tra tổng 11.000.000 và phê duyệt trước khi gửi. Người lập và người duyệt là hai người khác nhau.

### 17.2. Kiểm tra trước khi duyệt PAY-08

Checker phải xác minh:

- P1 thuộc NCC-08, tham chiếu đúng IV-81 và IV-82.
- Tổng P1 là 6.000.000 + 4.000.000 = 10.000.000.
- P2 thuộc VC-01, tham chiếu đúng IN-08, số tiền 1.000.000.
- Tổng batch là 10.000.000 + 1.000.000 = 11.000.000.
- Hai dòng có currency VND và thông tin người thụ hưởng phù hợp hồ sơ đã xác minh.
- Không có invoice bị thanh toán trước, bị hold hoặc xuất hiện trong batch khác.
- Người tạo NV-LAP không phải người duyệt NV-DUYET.

Sau khi kiểm tra, NV-DUYET phê duyệt batch trước khi gửi. Approval phải gắn với đúng batch version và hai payment instructions.

### 17.3. Dòng thời gian ngân hàng

| Giờ ngày 18/06 | Sự kiện | Trạng thái cần ghi |
|---|---|---|
| 09:00 | ACK-08 xác nhận đã nhận tệp | P1 và P2 còn chờ kết quả từng dòng |
| 09:03 | Mất phản hồi P1; P2 bị trả vì sai mã thụ hưởng | P1 = Unknown, P2 = Rejected; không gửi lại cả lô |
| 09:10 | Sao kê BK-81 ghi nợ 10.000.000 cho P1 | P1 được xác nhận đã ghi nợ; đối chiếu IV-81 và IV-82 |
| 10:00 | Sửa mã VC-01, duyệt PAY-08R chỉ có P2R tham chiếu P2 | P2 gốc giữ trạng thái bị từ chối; P2R là phiên bản sửa được duyệt |
| 10:15 | BK-82 ghi nợ 1.000.000 cho P2R; cùng thông báo được gửi lại | Chỉ một dòng ghi nợ cho P2R; tổng chi thực tế vẫn 11.000.000 |

### 17.4. Xử lý P1 khi mất phản hồi

Tại 09:03, P1 không có phản hồi. Đây là unknown outcome, không phải bằng chứng P1 thất bại. Vì vậy:

1. Không tạo P1 mới và không gửi lại toàn bộ PAY-08.
2. Tra cứu P1 theo payment ID và bank reference.
3. Kiểm tra sao kê BK-81.
4. Khi BK-81 ghi nợ 10.000.000 lúc 09:10, đối chiếu đúng NCC-08, IV-81 và IV-82.
5. Đánh dấu P1 đã thanh toán/đang được reconcile theo trạng thái ngân hàng; không gửi P1 lần nữa.

### 17.5. Xử lý P2 bị từ chối

P2 bị từ chối do sai mã thụ hưởng. Đây là lỗi dữ liệu, không được retry nguyên trạng:

1. Giữ P2 với trạng thái Rejected và lưu response.
2. Kiểm tra mã thụ hưởng VC-01 ở nguồn dữ liệu chuẩn.
3. Sửa thông tin theo quy trình được phép và lưu lịch sử.
4. NV-LAP tạo phiên bản sửa PAY-08R chỉ gồm dòng P2R, liên kết tới P2 gốc.
5. NV-DUYET kiểm tra độc lập thông tin đã sửa, hóa đơn IN-08 và số tiền 1.000.000; sau đó phê duyệt.
6. Chỉ xuất/truyền P2R sau approval. Không đưa P1 vào PAY-08R vì P1 đã được ngân hàng ghi nợ.
7. Khi BK-82 ghi nợ 1.000.000 lúc 10:15, đối chiếu P2R với IN-08 và cập nhật trạng thái.

### 17.6. Đối chiếu kết quả cuối

| Payment | Invoice | Số tiền lệnh | Bank statement | Kết quả |
|---|---|---:|---:|---|
| P1 | IV-81 + IV-82 | 10.000.000 | BK-81: 10.000.000 | Một lần ghi nợ |
| P2 | IN-08 | 1.000.000 | Không có ghi nợ; bị từ chối | Giữ lịch sử rejected |
| P2R | IN-08, tham chiếu P2 | 1.000.000 | BK-82: 1.000.000 | Một lần ghi nợ |
| **Tổng đã ghi nợ** | | | **11.000.000** | **2 dòng sao kê duy nhất** |

Việc gửi lại cùng thông báo BK-82 không tạo thêm dòng sao kê. Hệ thống phải nhận diện notification/reference đã xử lý, không tạo một payment mới.

### 17.7. Bằng chứng phải lưu cho PAY-08

- PAY-08 batch version, hai payment IDs và tổng 11.000.000.
- User/time của NV-LAP khi lập batch.
- User/time của NV-DUYET khi kiểm tra và phê duyệt.
- File manifest/hash và transmission reference của PAY-08.
- ACK-08 lúc 09:00.
- Response mất/unknown của P1 và rejection của P2 lúc 09:03.
- Sao kê BK-81 lúc 09:10.
- Lịch sử sửa mã VC-01, PAY-08R/P2R và approval mới lúc 10:00.
- Sao kê BK-82 lúc 10:15 và bằng chứng notification gửi lại không tạo giao dịch thứ hai.
- Reconciliation report chứng minh chỉ có hai dòng ghi nợ tổng 11.000.000.

## 18. Bộ kiểm thử maker-checker và export gate

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| PAY-SOD-01 | NV-LAP tạo batch rồi tự approve | Bị chặn bởi SoD |
| PAY-SOD-02 | NV-DUYET độc lập kiểm tra và approve | Approval được ghi nhận đúng batch version |
| PAY-SOD-03 | Người không có quyền releaser gọi API export | Bị từ chối và audit |
| PAY-GATE-01 | Batch chưa checker review | Không cho export |
| PAY-GATE-02 | Batch đã checker review nhưng chưa approver | Không cho export |
| PAY-GATE-03 | Approval hết hiệu lực hoặc sai hạn mức | Không cho export |
| PAY-GATE-04 | Sửa amount sau approval | Approval cũ bị vô hiệu; yêu cầu review lại |
| PAY-GATE-05 | Thay beneficiary/bank account sau approval | Export bị khóa và phải phê duyệt lại |
| PAY-GATE-06 | Hash file không khớp manifest | Chặn truyền tệp |
| PAY-GATE-07 | Duplicate payment instruction | Chặn hoặc chuyển exception trước export |
| PAY-BNK-01 | ACK xác nhận nhận tệp | Không đánh dấu tất cả payment là Settled |
| PAY-BNK-02 | Timeout P1 sau khi ngân hàng xử lý | Tra cứu status/sao kê trước retry |
| PAY-BNK-03 | P2 bị từ chối do mã thụ hưởng | Chỉ sửa và tạo P2R; không gửi lại P1 |
| PAY-BNK-04 | Gửi lại notification BK-82 | Không tạo dòng sao kê/payment thứ hai |
| PAY-REC-01 | Đối chiếu PAY-08 với BK-81/BK-82 | Hai dòng ghi nợ duy nhất, tổng 11.000.000 |
| PAY-AUD-01 | Sửa batch sau approval | Có before/after, actor, reason và approval mới |

## 19. Bài tập thực hành

### Đề bài

Sử dụng tình huống PAY-08:

1. Phân công maker, checker/approver và releaser. Vì sao NV-LAP không được tự duyệt?
2. Tính tổng batch PAY-08 và nêu các kiểm tra cần hoàn tất trước approval.
3. Tại 09:03, vì sao không gửi lại toàn bộ PAY-08?
4. Khi BK-81 ghi nợ P1 lúc 09:10, hệ thống cần cập nhật những đối tượng nào?
5. P2 bị từ chối do sai mã thụ hưởng. Hãy mô tả cách tạo PAY-08R/P2R và điều kiện duyệt lại.
6. Tại 10:15, BK-82 ghi nợ P2R và cùng thông báo được gửi lại. Làm sao bảo đảm không ghi nợ hoặc hạch toán hai lần?
7. Nêu tối thiểu tám bằng chứng audit cần lưu để chứng minh tệp được xuất sau kiểm tra độc lập.

### Gợi ý tự đối chiếu

1. NV-LAP là maker; NV-DUYET là checker/approver độc lập; releaser là người có quyền xuất/truyền theo quy trình. Tách vai trò giúp ngăn một người tự tạo và tự chuyển tiền.
2. P1 = 10.000.000; P2 = 1.000.000; tổng = **11.000.000 VND**. Kiểm tra invoice, supplier, beneficiary, bank details, due date, hold, amount, currency, duplicate, debit account, số dòng và tổng.
3. P1 có unknown outcome; ngân hàng có thể đã xử lý. P2 đã bị từ chối riêng. Gửi lại toàn bộ có thể trả P1 lần hai.
4. Cập nhật trạng thái P1, liên kết BK-81, đối chiếu IV-81/IV-82, cập nhật AP/payment clearing và GL theo quy trình; lưu bank reference và không gửi lại P1.
5. Giữ P2 rejected; sửa mã VC-01 ở nguồn chuẩn; maker lập PAY-08R chỉ có P2R tham chiếu P2; checker độc lập xác minh và phê duyệt lại trước export.
6. Dùng payment/reference ID và bank statement line ID để deduplicate notification; một bank debit chỉ tạo một kết quả payment/clearing; đối chiếu BK-82 trước khi đóng IN-08.
7. Batch/version, payment IDs, maker identity/time, checker identity/time, approver identity/time, releaser identity/time, file hash/manifest, transmission reference, ACK/NACK, bank statement, exception/replay và reconciliation.

## 20. Sai lầm thường gặp

| Sai lầm | Rủi ro | Cách phòng tránh |
|---|---|---|
| Maker tự duyệt batch | Một người kiểm soát toàn bộ đường chuyển tiền | Enforce SoD ở backend và audit |
| Chỉ khác tên hiển thị, dùng chung tài khoản | Không có độc lập thực chất | Identity riêng, MFA và kiểm tra delegation |
| Checker chỉ xem tổng batch | Một dòng beneficiary/amount sai vẫn lọt | Kiểm tra toàn bộ trường thanh toán trọng yếu |
| Phê duyệt không gắn batch version | Nội dung có thể đổi sau approval | Approval gắn version/hash |
| Sửa beneficiary sau approval nhưng vẫn export | File khác nội dung được duyệt | Invalidate approval và review lại |
| Chỉ ẩn nút export trên giao diện | API/script có thể bypass | Enforce permission ở service/backend |
| Coi ACK là thanh toán hoàn tất | AP bị đóng trước khi ngân hàng ghi nợ | Theo dõi trạng thái từng dòng và sao kê |
| Retry cả batch khi một dòng lỗi | Dòng đã thanh toán có thể bị trả lần hai | Xử lý theo payment ID/line status |
| Timeout được coi là thất bại | Tạo duplicate payment | Unknown outcome, tra cứu bank status |
| Dùng file sửa tay ngoài ERP | Không truy vết version, approval và hash | Correction workflow và file manifest |
| Không xác minh bank detail mới | Chuyển tiền sai tài khoản | Maker-checker và xác minh độc lập |
| Một invoice nằm trong hai batch | Thanh toán trùng nghĩa vụ | Kiểm tra open amount và pending payment |
| Gửi lại notification bị coi là payment mới | Hạch toán hoặc clearing trùng | Dedup theo bank reference/statement line |
| Không đối chiếu GL/AP sau settlement | Bank debit và công nợ lệch nhau | Three-way reconciliation |
| Log chứa đầy đủ thông tin tài khoản | Rò rỉ dữ liệu ngân hàng | Masking, access control và retention |

## 21. Checklist nghiệm thu kiểm soát xuất tệp

- [ ] Có danh sách vai trò requester, maker, checker, approver, releaser và operator.
- [ ] Maker và checker/approver độc lập trên từng batch theo SoD policy.
- [ ] Identity, delegation và service account được kiểm soát.
- [ ] Payment proposal chỉ chọn invoice hợp lệ, còn mở và không bị hold.
- [ ] Supplier, beneficiary, bank details và payment method đã được xác minh.
- [ ] Thay đổi tài khoản ngân hàng có xác minh độc lập và approval riêng.
- [ ] Mỗi payment instruction có payment ID, invoice reference, amount, currency và legal entity.
- [ ] Batch có version, record count, total amount và debit account.
- [ ] Checker kiểm tra toàn bộ trường thanh toán trọng yếu và tổng batch.
- [ ] Approver đúng hạn mức, phạm vi và version.
- [ ] Export gate được enforce ở backend/API, không chỉ giao diện.
- [ ] Thay đổi sau approval làm mất hiệu lực approval cũ.
- [ ] File final được tạo từ batch đã duyệt; có manifest/hash và bảo vệ nội dung.
- [ ] Releaser chỉ lấy đúng artifact đã duyệt.
- [ ] Bank format và kênh truyền được kiểm thử theo specification đã xác nhận.
- [ ] ACK, accepted/rejected, unknown và settled được phân biệt theo từng dòng.
- [ ] Timeout được tra cứu trước retry; không gửi lại cả batch khi chỉ một dòng lỗi.
- [ ] Payment ID, bank reference và statement line có cơ chế chống duplicate.
- [ ] Đối chiếu ERP–bank–AP/GL đạt trước khi đóng công nợ.
- [ ] Audit lưu maker, checker, approver, releaser, file hash, transmission và reconciliation.
- [ ] Error/exception có owner, approval, replay/correction history và evidence.
- [ ] Quyền xem/export/replay dữ liệu nhạy cảm được giới hạn và audit.

## 22. Chỉ số theo dõi hiệu quả kiểm soát

Có thể dùng các chỉ số sau để theo dõi chất lượng quy trình:

| Chỉ số | Cách hiểu |
|---|---|
| **SoD violation count** | Số lần maker trùng checker/approver hoặc có bypass |
| **Pre-export rejection rate** | Tỷ lệ batch/dòng bị checker trả lại trước export |
| **Bank rejection rate** | Tỷ lệ payment bị ngân hàng từ chối |
| **Unknown payment count/age** | Số payment chưa xác định kết quả và thời gian tồn tại |
| **Duplicate prevention count** | Số lần hệ thống chặn duplicate instruction/notification |
| **Approval-to-export time** | Thời gian từ approval tới export |
| **Reconciliation exception rate** | Tỷ lệ dòng không khớp ERP–bank–AP/GL |
| **Bank detail change control coverage** | Tỷ lệ thay đổi bank details có đủ xác minh/phê duyệt |
| **Audit completeness** | Tỷ lệ batch có đầy đủ maker/checker/approver/releaser/file evidence |

Không tối ưu tốc độ export bằng cách bỏ kiểm tra. Một batch bị trả lại trước export thường ít rủi ro và ít chi phí khắc phục hơn một payment sai đã được ngân hàng xử lý.

**Điểm cốt lõi:** Người tạo chuẩn bị lệnh; người duyệt độc lập xác minh từng dòng và tổng batch; hệ thống chỉ mở quyền xuất cho đúng phiên bản đã duyệt. Sau khi gửi, phải theo dõi trạng thái từng payment, tra cứu unknown outcome và đối chiếu sao kê trước khi kết luận đã thanh toán. Tình huống PAY-08 cho thấy P1 đã được ghi nợ dù mất phản hồi, còn P2 phải sửa và duyệt lại riêng; xử lý theo từng dòng giúp tránh gửi lại lệnh đã thanh toán và giữ tổng chi thực tế đúng 11.000.000 VND.
