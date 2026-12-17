# Giữ trạng thái chờ xác minh khi mất phản hồi sau khi ngân hàng đã tiếp nhận lệnh

## 1. Vì sao phải giữ trạng thái chờ xác minh?

Trong tích hợp thanh toán ngân hàng, hệ thống ERP có thể gửi thành công tệp lệnh nhưng không nhận được phản hồi cuối cùng cho từng khoản thanh toán. Nguyên nhân có thể là timeout, gián đoạn mạng, callback bị mất, hệ thống trung gian lỗi hoặc ngân hàng đã xử lý lệnh nhưng thông báo không quay lại ERP. Khi đó, người vận hành không biết chắc tiền đã được chuyển hay chưa.

Đây là trạng thái **kết quả chưa xác định (unknown outcome)**. Nếu gửi lại lệnh ngay, ngân hàng có thể thực hiện cả lệnh cũ lẫn lệnh mới, gây thanh toán hai lần. Nếu đánh dấu đã thanh toán chỉ vì ngân hàng xác nhận đã nhận tệp, công nợ có thể bị đóng trước khi tiền thực sự được chuyển. Nếu đánh dấu thất bại trong khi ngân hàng đã ghi nợ, ERP có thể tiếp tục tạo một lệnh mới cho cùng hóa đơn.

Vì vậy, khi ngân hàng đã tiếp nhận tệp nhưng phản hồi của một lệnh bị mất, ERP phải giữ lệnh ở trạng thái **chờ xác minh**, khóa thao tác gửi lại có nguy cơ trùng và tra cứu bằng mã tham chiếu ban đầu. Chỉ chuyển trạng thái sau khi có bằng chứng đủ tin cậy từ ngân hàng hoặc sao kê.

**ACK tiếp nhận tệp không đồng nghĩa với xác nhận ngân hàng đã thực hiện thanh toán.** Đây là ranh giới quan trọng nhất của bài học.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — quy trình này phải được thiết kế cùng payment run, phân quyền phê duyệt, tích hợp ngân hàng, xử lý công nợ, sao kê và đối soát sổ cái.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt trạng thái gửi tệp, ngân hàng tiếp nhận, lệnh được chấp nhận, lệnh bị từ chối và tiền đã được ghi nợ.
2. Nhận diện trạng thái unknown outcome khi phản hồi bị mất.
3. Giữ lệnh chờ xác minh và tra cứu bằng đúng mã lệnh gốc.
4. Đối chiếu payment instruction với bank statement và công nợ nhà cung cấp.
5. Xử lý lệnh bị từ chối độc lập với lệnh đang chờ xác minh.
6. Thiết kế idempotency, chống xử lý lặp callback/sao kê và audit trail.
7. Xây dựng runbook, SIT/UAT và tiêu chí đóng payment batch.

## 2. Phạm vi quy trình thanh toán

Một luồng thanh toán ERP–ngân hàng thường gồm các bước:

1. Chọn hóa đơn hoặc khoản phải trả đủ điều kiện.
2. Lập đề xuất thanh toán (payment proposal).
3. Kiểm tra nhà cung cấp, tài khoản nhận tiền, hạn thanh toán và điều kiện khóa.
4. Tạo payment instruction hoặc tệp thanh toán.
5. Người có thẩm quyền duyệt lô và tổng số tiền.
6. Gửi tệp qua kênh ngân hàng.
7. Nhận ACK xác nhận tiếp nhận tệp.
8. Nhận kết quả từng lệnh: accepted, rejected, pending hoặc trạng thái khác theo ngân hàng.
9. Tra cứu các lệnh chưa rõ kết quả.
10. Nhận sao kê, đối chiếu khoản ghi nợ và cập nhật ERP.
11. Đối soát công nợ, tài khoản ngân hàng và clearing account nếu có.
12. Đóng lô sau khi mọi dòng được giải thích và có bằng chứng.

Một payment batch có thể chứa nhiều lệnh. Trạng thái của batch không thay thế trạng thái từng lệnh. Một tệp có thể được tiếp nhận trong khi một lệnh bị từ chối và một lệnh khác chưa có kết quả. Hệ thống phải theo dõi ở cả cấp batch và cấp payment instruction.

## 3. Phân biệt các trạng thái ngân hàng

Không nên dùng một trường chung như Paid = Yes/No cho toàn bộ vòng đời. Cần tách các sự kiện và trạng thái.

| Trạng thái | Ý nghĩa | Bằng chứng thường có | Có được coi là đã thanh toán? |
|---|---|---|---|
| Draft | Lệnh mới lập, chưa duyệt | Payment proposal | Không |
| Approved | Đã được người có thẩm quyền duyệt | Approval record | Không |
| Submitted/Sent | Đã gửi qua kênh tích hợp | Send log, file hash, timestamp | Không |
| File received/ACK | Ngân hàng xác nhận đã nhận tệp | ACK ID, batch reference | Không |
| Pending bank result | Chưa có kết quả cuối cho lệnh | Trạng thái inquiry/callback còn thiếu | Không |
| Unknown outcome | Mất phản hồi, chưa biết ngân hàng đã thực hiện hay chưa | Timeout, lỗi callback, inquiry chưa kết luận | Không; phải chờ xác minh |
| Accepted for processing | Ngân hàng chấp nhận lệnh để xử lý | Bank instruction reference/status | Chưa chắc tiền đã ghi nợ |
| Rejected | Ngân hàng từ chối lệnh | Reject code/reason | Không |
| Executed/Processed | Ngân hàng xác nhận lệnh đã thực hiện theo định nghĩa dịch vụ | Execution reference hoặc xác nhận giao dịch | Cần đối chiếu theo quy trình |
| Statement matched | Dòng sao kê khớp với lệnh và khoản phải trả | Statement transaction ID, match evidence | Có thể đóng theo chính sách kế toán |
| Reconciled/Closed | Lệnh và bút toán đã được đối soát, không còn ngoại lệ | Reconciliation sign-off | Hoàn tất |

Tên trạng thái thực tế phụ thuộc ngân hàng và giao thức. Data contract phải định nghĩa rõ ACK, accepted, processed, settled và rejected có nghĩa gì. Không suy luận ý nghĩa từ tên gọi hoặc mã HTTP đơn lẻ.

### 3.1. ACK ở cấp tệp và kết quả ở cấp lệnh

ACK tệp chỉ cho biết kênh nhận đã tiếp nhận gói dữ liệu theo giao thức. Nó có thể xác nhận file format hoặc batch reference, nhưng không nhất thiết cho biết mọi lệnh trong tệp hợp lệ hoặc đã được chuyển tiền.

Một lô gồm P1 và P2 có thể có trạng thái:

- Batch: received.
- P1: đang chờ kết quả hoặc unknown outcome.
- P2: rejected do mã người thụ hưởng không hợp lệ.

Không được đổi toàn bộ batch thành Paid chỉ vì ACK-08 đã đến.

## 4. Các mã định danh phải được giữ xuyên suốt

Muốn tra cứu và chống gửi trùng, mỗi lớp phải có khóa định danh riêng và liên kết được với nhau.

| Khóa | Vai trò |
|---|---|
| Payment batch ID | Định danh lô do ERP lập |
| Payment instruction ID | Định danh một lệnh thanh toán trong ERP |
| Original instruction reference | Mã lệnh gốc dùng khi inquiry hoặc tạo lệnh thay thế |
| Idempotency key | Khóa chống thực hiện cùng yêu cầu nhiều lần |
| Bank batch reference | Mã ngân hàng trả khi nhận tệp |
| Bank instruction reference | Mã tham chiếu từng lệnh ở ngân hàng |
| Bank transaction ID | Định danh giao dịch ghi nợ trên sao kê |
| Statement ID/sequence | Định danh sao kê và thứ tự dòng |
| Supplier invoice ID | Hóa đơn phải trả được thanh toán |
| Beneficiary ID | Mã người thụ hưởng đã xác minh |
| Correlation ID | Mã truy vết qua ERP, middleware và ngân hàng |

Không dùng số tiền hoặc tên nhà cung cấp làm khóa duy nhất. Hai hóa đơn có thể có cùng số tiền; một nhà cung cấp có thể nhận nhiều khoản thanh toán trong cùng ngày.

Khi ngân hàng trả mã tham chiếu, phải lưu mã đó cùng payment instruction ID ban đầu. Nếu ngân hàng không trả mã riêng cho từng lệnh, cần dùng tổ hợp khóa được hai bên thống nhất, ví dụ batch reference + instruction sequence + beneficiary reference.

## 5. Kiểm soát trước khi tạo và gửi lệnh

Trạng thái chờ xác minh chỉ an toàn khi các kiểm soát trước gửi được thực hiện đúng. Nếu người thụ hưởng hoặc hóa đơn sai, việc tra cứu sau đó sẽ phức tạp hơn.

### 5.1. Kiểm tra công nợ và hóa đơn

- Hóa đơn tồn tại, đã được duyệt và chưa thanh toán.
- Nhà cung cấp, pháp nhân, đồng tiền và tài khoản phải trả đúng.
- Không có hóa đơn trùng theo khóa nghiệp vụ.
- Số tiền lệnh khớp số tiền còn phải trả sau khấu trừ/điều chỉnh được duyệt.
- Lệnh không thuộc khoản đang tranh chấp, bị giữ hoặc bị khóa thanh toán.
- Payment method và ngày giá trị phù hợp chính sách.

### 5.2. Kiểm tra người thụ hưởng và thay đổi tài khoản

Thay đổi tài khoản ngân hàng của nhà cung cấp là thay đổi nhạy cảm. Cần:

1. Tiếp nhận yêu cầu thay đổi và ghi người đề nghị.
2. Xác minh độc lập qua đầu mối đã đăng ký trước đó.
3. So sánh thông tin mới với hồ sơ có thẩm quyền.
4. Tách người đề nghị, người xác minh và người phê duyệt.
5. Giữ khóa thanh toán cho tới khi hoàn tất xác minh.
6. Lưu kết quả, bằng chứng, người xác minh và thời điểm.
7. Không cho người đề nghị tự gỡ khóa.

Nếu yêu cầu thay đổi bị bác, tiếp tục dùng tài khoản cũ đã xác minh theo phê duyệt hiện hành. Một hồ sơ nhà cung cấp mới có cùng định danh pháp lý nhưng khai tài khoản khác phải được xác minh trước khi cấp mã hoặc thanh toán.

### 5.3. Phân tách nhiệm vụ

Người lập payment batch không nên tự phê duyệt lô của mình nếu chính sách yêu cầu kiểm soát độc lập. Người vận hành tích hợp cũng không được tự sửa beneficiary master và gửi lại lệnh mà không qua workflow. Lưu đầy đủ người lập, người kiểm tra, người duyệt và người phát hành.

## 6. Mẫu payment instruction và batch control

Một payment instruction nên có tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| Batch ID | Mã lô |
| Instruction ID | Mã lệnh duy nhất |
| Original reference | Mã lệnh gốc nếu là lệnh thay thế |
| Supplier/beneficiary ID | Người thụ hưởng |
| Invoice reference(s) | Hóa đơn được thanh toán |
| Amount/currency | Số tiền và đồng tiền |
| Value date | Ngày giá trị |
| Beneficiary bank reference | Mã ngân hàng/người thụ hưởng theo chuẩn |
| Payment method | Phương thức thanh toán |
| Idempotency key | Khóa chống lặp |
| Created by/approved by | Người lập và phê duyệt |
| Correlation ID | Mã truy vết |

Ở cấp batch, lưu tổng số lệnh, tổng số tiền theo từng currency, số lệnh được duyệt, checksum hoặc hash tệp nếu áp dụng, thời điểm gửi, ACK reference và trạng thái từng dòng.

Không lưu số tài khoản thật hoặc secret vào tài liệu đào tạo, log mở rộng hay môi trường thử. Dữ liệu bài tập chỉ dùng mã người thụ hưởng giả lập.

## 7. Quy trình gửi tệp và xử lý ACK

### 7.1. Trước khi gửi

- Xác nhận batch đã được duyệt.
- Kiểm tra số lệnh, tổng tiền, currency và người thụ hưởng.
- Đảm bảo lệnh không bị gửi trước đó hoặc đang chờ xác minh.
- Tạo file/batch reference và idempotency key.
- Lưu snapshot của nội dung đã duyệt.
- Ghi người phát hành và thời điểm gửi.

### 7.2. Khi nhận ACK

Khi nhận ACK, cập nhật trạng thái batch là FILE_RECEIVED hoặc trạng thái tương đương theo data contract. Mỗi instruction vẫn chờ kết quả riêng cho tới khi có phản hồi hoặc bằng chứng khác.

ACK cần được kiểm tra:
- Có đúng batch reference không?
- Có đúng file/batch ID không?
- Có đúng thời điểm và môi trường không?
- ACK chỉ xác nhận nhận tệp hay xác nhận đã qua validation?
- Có danh sách kết quả từng instruction kèm theo không?

Nếu ACK không chứa kết quả từng lệnh, không được suy ra mọi lệnh đều accepted.

### 7.3. Sơ đồ trạng thái khái niệm

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Approved
    Approved --> Submitted
    Submitted --> FileReceived
    FileReceived --> PendingResult
    PendingResult --> UnknownOutcome: Response lost / timeout
    PendingResult --> Rejected: Bank rejects
    PendingResult --> Accepted: Bank accepts instruction
    UnknownOutcome --> InquiryPending: Query original reference
    InquiryPending --> Executed: Bank confirms execution
    InquiryPending --> Rejected: Bank confirms rejection
    InquiryPending --> PendingResult: No final result yet
    Accepted --> Executed: Execution confirmed
    Executed --> StatementMatched
    StatementMatched --> Reconciled
    Rejected --> CorrectedReplacement: Correct data and approve replacement
    CorrectedReplacement --> Submitted
~~~

Đây là state model tham khảo. Một số ngân hàng có trạng thái trung gian hoặc quy tắc riêng; cần mapping chính thức và không tự đổi nghĩa trạng thái.

## 8. Khi mất phản hồi: giữ lệnh ở trạng thái unknown outcome

Đây là quy trình trọng tâm.

**Không gửi lại lệnh ngay sau timeout.** Timeout chỉ cho biết hệ thống gửi chưa nhận được phản hồi đúng hạn; nó không chứng minh ngân hàng chưa thực hiện giao dịch.

### 8.1. Hành động ngay khi phát hiện mất phản hồi

1. Giữ nguyên payment instruction ID và idempotency key.
2. Chuyển lệnh sang UNKNOWN_OUTCOME hoặc PENDING_VERIFICATION.
3. Khóa nút resend tự động và không tạo payment instruction mới cho cùng hóa đơn.
4. Giữ batch gốc và các lệnh khác ở trạng thái riêng của chúng.
5. Lưu thời điểm gửi, ACK, timeout, correlation ID và lỗi kết nối.
6. Kiểm tra middleware có gửi lại tự động hay không.
7. Tra cứu trạng thái qua kênh ngân hàng bằng mã lệnh gốc.
8. Theo dõi sao kê và các thông báo bất đồng bộ.
9. Ghi người xử lý và thời hạn xác minh.

Không sửa nội dung lệnh gốc sau khi đã gửi. Nếu cần sửa dữ liệu, tạo bản ghi thay thế có liên kết tới lệnh gốc sau khi xác định lệnh gốc chưa được thực hiện hoặc đã bị từ chối.

### 8.2. Tra cứu đúng cách

Ưu tiên các nguồn theo thứ tự đã thỏa thuận với ngân hàng:

- API/status inquiry theo bank instruction reference.
- Cổng giao dịch ngân hàng hoặc báo cáo trạng thái theo batch.
- Callback/webhook có chữ ký và event ID.
- Sao kê ngân hàng có bank transaction ID và tham chiếu lệnh.
- Xác nhận từ đầu mối hỗ trợ ngân hàng theo quy trình khẩn.

Khi tra cứu, xác minh ít nhất: mã lệnh, batch, người thụ hưởng, số tiền, đồng tiền, ngày giá trị, trạng thái và tham chiếu giao dịch. Không chỉ tìm một dòng có cùng số tiền.

### 8.3. Nếu chưa có kết quả

Giữ UNKNOWN_OUTCOME hoặc PENDING_VERIFICATION. Đặt thời hạn inquiry theo SLA ngân hàng, cảnh báo khi quá hạn và escalation cho Treasury/Finance cùng integration support. Không chuyển thành FAILED chỉ vì hết thời gian chờ nội bộ; cũng không chuyển thành PAID chỉ vì batch đã có ACK.

## 9. Quy tắc quyết định sau inquiry

| Kết quả xác minh | Hành động ERP | Có được gửi lệnh mới? |
|---|---|---|
| Ngân hàng xác nhận đã thực hiện | Liên kết bank reference/statement, cập nhật thanh toán theo policy | Không |
| Ngân hàng xác nhận đã từ chối | Lưu reject reason, mở lại khoản phải trả nếu cần | Chỉ sau khi sửa nguyên nhân và phê duyệt |
| Ngân hàng xác nhận chưa nhận/chưa xử lý | Theo quy trình gửi lại an toàn bằng khóa được ngân hàng chấp nhận | Chỉ sau xác nhận rõ và kiểm tra duplicate |
| Ngân hàng chưa thể kết luận | Tiếp tục chờ, escalation, đối chiếu sao kê | Không |
| Sao kê ghi nợ khớp lệnh | Match transaction và hoàn tất theo policy | Không |
| Sao kê không có dòng phù hợp | Tiếp tục inquiry; kiểm tra value date, statement cycle và reference | Không tự suy ra thất bại |
| Có dấu hiệu ghi nợ trùng | Khóa xử lý, mở incident và tra soát ngân hàng | Không gửi thêm |

Nếu ngân hàng xác nhận lệnh chưa được xử lý, cần làm theo hướng dẫn cụ thể của ngân hàng về retry. Một số kênh cho phép gửi lại cùng idempotency key; một số yêu cầu mã instruction mới có tham chiếu lệnh cũ. Quy tắc này phải nằm trong interface contract, không để người vận hành tự chọn.

## 10. Đối chiếu sao kê ngân hàng

Sao kê là nguồn bằng chứng quan trọng để xác nhận dòng tiền đã ghi nợ hoặc ghi có. Tuy nhiên, một dòng sao kê chỉ được match khi các thuộc tính đủ tin cậy.

### 10.1. Trường đối chiếu

- Bank transaction ID hoặc statement line ID.
- Payment instruction ID/bank reference.
- Beneficiary hoặc tài khoản đích đã được mask.
- Amount và currency.
- Value date và booking date.
- Bank charge/fee nếu có.
- Nội dung/reference trên sao kê.
- Trạng thái debit/credit.
- Batch và invoice reference.

### 10.2. Quy tắc match

1. Match chính xác theo bank reference hoặc transaction ID nếu có.
2. Kiểm tra beneficiary và currency.
3. So số tiền, ngày giá trị và số tiền phí theo quy tắc.
4. Liên kết payment instruction với hóa đơn được thanh toán.
5. Xác nhận không có dòng sao kê nào đã được dùng cho một payment khác.
6. Lưu bằng chứng match và người xác nhận.
7. Đối chiếu tài khoản ngân hàng/clearing và công nợ.

Nếu ngân hàng gộp nhiều lệnh thành một dòng hoặc tách một lệnh thành nhiều dòng, cần có quy tắc matching theo batch/reference và tổng giá trị. Không tự match chỉ dựa trên số tiền bằng nhau.

### 10.3. Lệnh thanh toán cho nhiều hóa đơn

Một payment instruction có thể thanh toán nhiều hóa đơn của cùng nhà cung cấp. Cần lưu quan hệ một lệnh–nhiều invoice và đối chiếu tổng số tiền. Khi sao kê xác nhận khoản chuyển tiền, ERP phải phân bổ đúng vào từng hóa đơn, không tạo một khoản thanh toán mới ngoài các invoice reference đã duyệt.

## 11. Xử lý lệnh bị từ chối độc lập với lệnh đang chờ

Trong cùng một batch, lệnh bị từ chối có thể được sửa và gửi lại trong khi lệnh khác vẫn đang chờ xác minh. Không được gộp hai nhánh thành một thao tác resend toàn batch.

### 11.1. Lệnh bị từ chối

Với reject có nguyên nhân rõ như sai mã người thụ hưởng:
- Lưu reject code, reject message, thời gian và bank reference.
- Giữ trạng thái rejected của lệnh cũ.
- Sửa dữ liệu master qua workflow có phê duyệt.
- Kiểm tra hóa đơn vẫn còn mở và chưa được thanh toán bằng kênh khác.
- Tạo payment instruction thay thế có ID mới và tham chiếu lệnh gốc.
- Phê duyệt lại theo chính sách.
- Gửi đúng dòng thay thế, không gửi lại toàn bộ batch.
- Đối chiếu sao kê và công nợ sau khi ngân hàng thực hiện.

### 11.2. Lệnh đang unknown outcome

Không sửa beneficiary, amount hoặc invoice allocation trong lệnh đang unknown. Trước tiên phải xác định ngân hàng đã thực hiện hay chưa. Nếu đã thực hiện, không tạo lệnh thay thế. Nếu ngân hàng xác nhận từ chối hoặc chưa xử lý và cho phép thay thế, mới tạo bản ghi mới theo quy trình.

### 11.3. Giữ lịch sử

Không xóa lệnh rejected hoặc sửa trực tiếp nó thành lệnh mới. Giữ liên kết:

Original instruction → Rejection → Corrected master data → Replacement instruction → Bank debit → Statement match

Liên kết này giúp kiểm toán biết tại sao có lệnh mới, lệnh nào bị từ chối và khoản tiền cuối cùng đã được chuyển bằng lệnh nào.

## 12. Chống xử lý lặp callback và sao kê

Ngân hàng hoặc middleware có thể gửi lại cùng callback khi không nhận được HTTP acknowledgement. Sao kê cũng có thể được tải hoặc gửi lại nhiều lần. Mỗi lần nhận thông điệp không được tạo thêm hiệu ứng kế toán.

### 12.1. Idempotency cho callback

- Xác minh chữ ký hoặc cơ chế xác thực của callback.
- Dùng event ID hoặc bank transaction reference làm khóa duy nhất.
- Lưu payload reference, thời gian nhận và trạng thái xử lý.
- Nếu event ID đã được xử lý, trả ACK kỹ thuật nhưng không tạo lại payment posting.
- Nếu cùng key nhưng nội dung khác, đưa vào exception để điều tra.
- Không dùng thời gian nhận làm khóa duy nhất.

### 12.2. Idempotency cho sao kê

- Dùng statement ID + line ID hoặc transaction ID theo định dạng ngân hàng.
- Lưu hash file và metadata để phát hiện file tải lại.
- Không tạo bank statement item thứ hai cho cùng transaction ID.
- Nếu file được gửi lại với nội dung thay đổi, so sánh và đưa khác biệt vào kiểm tra.
- Ghi nhận duplicate notification nhưng giữ một giao dịch tài chính duy nhất.

### 12.3. Bảo vệ khỏi duplicate payment

Ngoài idempotency kỹ thuật, cần kiểm tra nghiệp vụ:
- Hóa đơn đã được phân bổ vào payment instruction nào?
- Có payment instruction khác đang approved, submitted hoặc unknown cho cùng hóa đơn không?
- Có giao dịch ngân hàng đã ghi nợ không?
- Có lệnh thủ công ngoài ERP hoặc lệnh qua cổng khác không?
- Có reversal/refund hợp lệ không?

Idempotency key không thay thế kiểm soát công nợ và payment allocation.

## 13. Hạch toán và trạng thái công nợ

ERP có thể ghi nhận thanh toán theo các chính sách khác nhau. Một số hệ thống tạo bút toán khi lệnh được phát hành vào tài khoản thanh toán đang chuyển; một số cập nhật khi nhận xác nhận thực hiện hoặc khi đối soát sao kê. Thiết kế phải thống nhất với controller và cách tích hợp ngân hàng.

### 13.1. Nguyên tắc chung

- Không đóng hóa đơn chỉ vì tệp đã gửi hoặc ACK đã nhận.
- Không ghi giảm tiền ngân hàng trước khi có căn cứ theo chính sách hạch toán.
- Nếu dùng tài khoản payment-in-transit/clearing, phải đối soát số dư với các lệnh đang chờ.
- Khi sao kê ghi nợ, không tạo thêm bút toán thanh toán nếu lệnh đã được ghi nhận trước đó; chỉ thực hiện bước clearing/matching cần thiết.
- Lệnh bị từ chối không được để lại trạng thái đã thanh toán; xử lý reversal/clear theo quy trình nếu hệ thống đã ghi bút toán tạm.
- Một khoản thanh toán cho nhiều hóa đơn phải phân bổ đúng từng invoice.

### 13.2. Ví dụ bút toán khái niệm

Tùy cấu hình và chính sách:
- Khi ghi nhận thanh toán: Nợ phải trả nhà cung cấp / Có tài khoản thanh toán đang chuyển.
- Khi sao kê xác nhận: Nợ tài khoản thanh toán đang chuyển / Có tiền gửi ngân hàng.

Hoặc hệ thống có thể hạch toán trực tiếp Nợ phải trả / Có tiền gửi khi xác nhận thanh toán. Đây chỉ là mô hình khái niệm; tài khoản, thời điểm post và xử lý phí phải theo thiết kế kế toán đã duyệt.

### 13.3. Đối soát cuối

Với từng lệnh, xác nhận:
- Invoice/AP open item được đóng đúng một lần.
- Supplier balance giảm đúng số tiền.
- Bank statement debit được match đúng payment instruction.
- Bank GL và clearing account không còn số dư treo không giải thích.
- Reject hoặc unknown không bị hiển thị thành paid.
- Payment batch có đủ trạng thái và bằng chứng.

## 14. Quy trình vận hành khi mất phản hồi

Runbook sau đây dùng cho L1/L2/Treasury khi một lệnh đã gửi và ngân hàng đã ACK tệp nhưng không có kết quả cuối.

### Bước 1 — Tiếp nhận cảnh báo

Ghi batch ID, instruction ID, thời điểm gửi, ACK reference, timeout/callback error, amount, currency và beneficiary ID.

### Bước 2 — Đóng băng thao tác có nguy cơ trùng

Chuyển lệnh sang unknown outcome; tắt auto-resend và không cho người dùng tạo lệnh mới cho cùng invoice allocation. Các lệnh khác trong batch giữ trạng thái riêng.

### Bước 3 — Kiểm tra log tích hợp

Kiểm tra outbound file, checksum, correlation ID, transport response, callback endpoint và retry history. Xác định middleware có tự gửi lại hay không.

### Bước 4 — Inquiry ngân hàng

Tra cứu bằng bank reference hoặc khóa lệnh gốc. Lưu query ID, thời điểm, người thực hiện và phản hồi. Nếu inquiry chưa kết luận, tiếp tục giữ unknown.

### Bước 5 — Kiểm tra sao kê

Tìm dòng ghi nợ theo reference, beneficiary, amount, currency và value date. Kiểm tra statement ID/line ID đã được dùng chưa.

### Bước 6 — Quyết định trạng thái

- Executed và statement matched: hoàn tất đối soát.
- Rejected: giữ reject, sửa nguyên nhân và tạo replacement theo approval.
- Confirmed not processed: làm theo retry procedure đã thống nhất.
- Still unknown: escalation và giữ khóa gửi lại.

### Bước 7 — Đối soát công nợ

Kiểm tra invoice allocation, supplier balance, bank GL/clearing và payment status. Không đóng incident khi chỉ có phản hồi kỹ thuật mà chưa có kết quả nghiệp vụ.

### Bước 8 — Đóng incident

Lưu root cause, timeline, người xử lý, quyết định, bằng chứng ngân hàng và kết quả đối soát. Nếu có lệnh trùng hoặc chênh lệch, chuyển problem record để xử lý nguyên nhân gốc.

## 15. Sơ đồ xử lý unknown outcome

~~~mermaid
flowchart TD
    A[Đã gửi payment instruction] --> B[Ngân hàng ACK nhận tệp]
    B --> C{Có kết quả từng lệnh?}
    C -->|Có| D{Trạng thái lệnh}
    C -->|Không / timeout| E[Đánh dấu UNKNOWN OUTCOME]
    E --> F[Khóa resend và giữ ID gốc]
    F --> G[Inquiry ngân hàng theo reference gốc]
    G --> H{Có kết luận?}
    H -->|Đã thực hiện| I[Đối chiếu sao kê]
    H -->|Bị từ chối| J[Lưu reject, sửa dữ liệu có duyệt]
    H -->|Chưa xử lý rõ| K[Giữ chờ và escalation]
    I --> L[Match payment và AP]
    J --> M[Tạo replacement có liên kết lệnh gốc]
    M --> N[Phê duyệt và gửi riêng lệnh thay thế]
    N --> O[Đối chiếu sao kê]
    D -->|Executed| I
    D -->|Rejected| J
    D -->|Pending| E
    L --> P[Reconciled / Closed]
    O --> P
~~~

Sơ đồ mô tả quyết định nghiệp vụ. Tên trạng thái và nguồn xác minh cụ thể phải theo ngân hàng đang kết nối.

## 16. Tình huống thực hành TM-08: PAY-08

### 16.1. Bối cảnh và dữ kiện

Công ty thương mại TM01 dùng VND, tháng 06/2026. Đây là tệp giả lập trong môi trường thử; không dùng thông tin tài khoản thật.

Ngày 18/06:
- NV-LAP lập payment batch PAY-08.
- P1 thanh toán NCC-08 cho hai hóa đơn IV-81 và IV-82, tổng 10.000.000 đồng.
- P2 thanh toán VC-01 cho hóa đơn cước mua IN-08, số tiền 1.000.000 đồng.
- NV-DUYET kiểm tra tổng 11.000.000 đồng và phê duyệt trước khi gửi.
- Tệp có batch ID, instruction ID, beneficiary, invoice, amount, currency và reference gốc.

Hồ sơ nhà cung cấp NCC-08 từng có yêu cầu đổi tài khoản ngân hàng. Đề nghị đổi bị bác; tài khoản cũ được kiểm soát viên xác minh độc lập qua đầu mối đã đăng ký vào ngày 16/06. Khóa thanh toán chỉ được gỡ theo kết quả xác minh và người có thẩm quyền; người đề nghị không tự gỡ. NCC-88 có cùng mã đăng ký mẫu DK08 nhưng khai tài khoản khác, phải xác minh riêng và không được dùng làm người thụ hưởng của P1.

### 16.2. Nhật ký sự kiện ngân hàng

| Giờ | Sự kiện | Trạng thái cần xác định |
|---|---|---|
| 09:00 | ACK-08 xác nhận ngân hàng đã nhận tệp PAY-08 | P1 và P2 còn chờ kết quả từng lệnh |
| 09:03 | Mất phản hồi P1; P2 bị trả vì sai mã người thụ hưởng | P1 unknown outcome; P2 rejected |
| 09:10 | Sao kê BK-81 ghi nợ 10.000.000 cho P1 | P1 đã được thực hiện; đối chiếu hai hóa đơn |
| 10:00 | Sửa mã VC-01, duyệt PAY-08R chỉ có P2R tham chiếu P2 | Giữ P2 rejected; P2R là lệnh thay thế |
| 10:15 | BK-82 ghi nợ 1.000.000 cho P2R; cùng thông báo được gửi lại | Chỉ ghi nhận một giao dịch sao kê P2R |

### 16.3. Cách xử lý P1

Sau ACK-08, P1 chưa có kết quả cuối. Khi mất phản hồi lúc 09:03, ERP phải:
1. Giữ P1 ở UNKNOWN_OUTCOME.
2. Giữ nguyên instruction ID và idempotency key.
3. Không gửi lại toàn bộ PAY-08 và không tạo P1 mới.
4. Tra cứu ngân hàng theo mã P1 gốc.
5. Đối chiếu BK-81 lúc 09:10: ghi nợ 10.000.000 đúng tham chiếu P1.
6. Match P1 với IV-81 (6.000.000) và IV-82 (4.000.000) của NCC-08.
7. Xác nhận hai hóa đơn được thanh toán đúng một lần; lưu statement ID và bank transaction reference.

P1 được giải quyết bằng bằng chứng sao kê, không phải bằng việc ACK-08 đã đến. Không tạo một khoản chi thứ hai hoặc đóng công nợ trước khi có bằng chứng.

### 16.4. Cách xử lý P2

P2 bị ngân hàng từ chối do sai mã người thụ hưởng. Đây là kết quả xác định, khác với unknown outcome của P1.

1. Giữ trạng thái rejected và reject reason của P2.
2. Không xóa P2 hoặc đổi nó thành một lệnh mới.
3. Xác minh/sửa mã người thụ hưởng VC-01 qua quy trình có thẩm quyền.
4. Kiểm tra hóa đơn IN-08 vẫn còn mở và chưa được thanh toán bằng kênh khác.
5. Tạo PAY-08R chỉ gồm P2R, tham chiếu P2.
6. NV-DUYET phê duyệt lại theo quy trình.
7. Gửi lệnh thay thế và đối chiếu BK-82 lúc 10:15.
8. Chỉ đóng IN-08 sau khi P2R được match với giao dịch ghi nợ 1.000.000.

PAY-08R không chứa P1. P1 đã được ngân hàng thực hiện và có sao kê BK-81.

### 16.5. Xử lý thông báo BK-82 bị gửi lặp

BK-82 ghi nợ 1.000.000 cho P2R. Ngân hàng gửi lại cùng thông báo. Hệ thống phải nhận diện cùng bank transaction ID/statement line ID hoặc khóa duy nhất đã thống nhất, ghi nhận duplicate notification và không tạo thêm dòng sao kê hay bút toán thanh toán.

Kết quả cuối:
- Có đúng hai giao dịch ghi nợ duy nhất: BK-81 = 10.000.000 và BK-82 = 1.000.000.
- Tổng chi được đối soát là 11.000.000 đồng.
- P1 thanh toán hai hóa đơn NCC-08 đúng một lần.
- P2 bị từ chối được giữ lịch sử; P2R thanh toán IN-08 đúng một lần.
- Thông báo BK-82 lặp không làm tăng số giao dịch hoặc số tiền.
- Không có lệnh P1 thứ hai và không có hóa đơn mới được tạo để xử lý lỗi beneficiary của P2.

### 16.6. Câu hỏi thực hành

1. Vì sao ACK-08 không đủ để chuyển P1 và P2 sang trạng thái đã thanh toán?
2. Sau khi mất phản hồi P1 lúc 09:03, hệ thống phải khóa thao tác nào và giữ những khóa định danh nào?
3. Bằng chứng nào cho phép giải quyết P1 lúc 09:10?
4. Vì sao P2 có thể được sửa và gửi lại trong khi P1 vẫn đang chờ xác minh?
5. PAY-08R cần chứa những gì và phải liên kết với lệnh nào?
6. Làm sao bảo đảm thông báo BK-82 gửi lặp không tạo thêm bút toán?
7. Những bước nào cần phân tách giữa NV-LAP, NV-DUYET và kiểm soát viên xác minh tài khoản?

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. ACK-08 chỉ xác nhận ngân hàng nhận tệp. Nó không chứng minh từng lệnh đã được thực hiện, bị từ chối hay ghi nợ.
2. Khóa auto-resend, nút gửi lại và việc tạo payment instruction khác cho cùng allocation. Giữ batch ID, P1 instruction ID, original reference, idempotency key, correlation ID và bank reference nếu đã có.
3. Dòng BK-81 ghi nợ 10.000.000 khớp P1 theo bank reference, beneficiary, currency, amount và statement transaction ID; đồng thời phân bổ đúng IV-81 và IV-82.
4. P2 đã có kết quả rejected rõ ràng do sai mã người thụ hưởng; P1 chưa rõ kết quả. Hai instruction có trạng thái và nguyên nhân riêng. Việc sửa P2 không được tác động P1.
5. PAY-08R chỉ có P2R, amount 1.000.000, beneficiary VC-01 đã sửa và xác minh, invoice IN-08, currency VND, idempotency key mới theo quy tắc ngân hàng và original reference tới P2. Giữ nguyên P2 rejected.
6. Dùng bank transaction ID/statement line ID hoặc khóa duy nhất theo contract, lưu trạng thái đã xử lý và trả ACK cho thông báo lặp mà không tạo thêm statement line/payment posting.
7. NV-LAP lập lô; NV-DUYET kiểm tra tổng 11.000.000 và phê duyệt; kiểm soát viên xác minh tài khoản NCC-08 độc lập qua đầu mối đăng ký. Người đề nghị không tự gỡ khóa. Người vận hành không tự sửa beneficiary rồi phát hành thanh toán.

</details>

## 17. Các lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Kiểm soát |
|---|---|---|
| Coi ACK tệp là thanh toán thành công | Đóng công nợ trước khi tiền được chuyển | Tách trạng thái batch và instruction |
| Retry ngay sau timeout | Thanh toán trùng | Unknown outcome, inquiry và idempotency |
| Gửi lại toàn bộ batch khi một lệnh lỗi | Lệnh đã thực hiện bị gửi lại | Xử lý từng instruction độc lập |
| Đánh dấu thất bại khi chưa có kết luận | Tạo lệnh thay thế trong khi lệnh cũ đã chạy | Giữ trạng thái chờ xác minh |
| Sửa lệnh gốc sau khi gửi | Mất bằng chứng nội dung đã duyệt | Giữ immutable original, tạo replacement |
| Match sao kê chỉ theo số tiền | Gán nhầm giao dịch | Match reference, beneficiary, currency, date |
| Xử lý callback lặp như giao dịch mới | Bút toán hoặc statement line trùng | Event ID và idempotent consumer |
| Để người đề nghị tự đổi bank account | Gian lận chuyển hướng tiền | Xác minh độc lập và SoD |
| Đóng hóa đơn khi mới có ACK | Công nợ và ngân hàng lệch | Đóng theo bằng chứng thực hiện/đối soát |
| Xóa lệnh rejected | Mất audit trail | Giữ reject và liên kết replacement |

## 18. Giám sát và chỉ số vận hành

Dashboard payment integration nên theo dõi cả batch và từng lệnh.

| Chỉ số | Ý nghĩa |
|---|---|
| Batch sent/ACK rate | Tỷ lệ batch được kênh nhận xác nhận |
| Instruction final-status rate | Tỷ lệ lệnh có kết quả cuối |
| Unknown outcome count/aging | Số lệnh và tuổi lệnh chờ xác minh |
| Inquiry turnaround time | Thời gian từ inquiry tới kết luận |
| Rejection rate by reason | Tỷ lệ bị từ chối theo nguyên nhân |
| Duplicate callback count | Số thông báo lặp đã được deduplicate |
| Duplicate payment incident count | Số sự cố thanh toán trùng |
| Statement match rate | Tỷ lệ giao dịch được match sao kê |
| Unmatched bank debit aging | Tuổi khoản ghi nợ chưa xác định |
| AP clearing difference | Chênh lệch công nợ/clearing sau thanh toán |
| Beneficiary change exception | Số hồ sơ đổi tài khoản đang chờ xác minh |

Alert cần có owner, mức độ, ngưỡng và runbook. Ví dụ, lệnh unknown outcome quá SLA phải được escalation; một statement debit không match phải mở exception; thông báo lặp bị chặn nên được đếm để theo dõi chất lượng kênh.

Không tối ưu KPI bằng cách chuyển unknown thành rejected hoặc đóng ticket khi chưa có kết luận ngân hàng.

## 19. Bảo mật, audit và lưu bằng chứng

Payment instruction và sao kê có thể chứa thông tin tài chính nhạy cảm. Cần:
- Mã hóa tệp và kênh truyền theo yêu cầu ngân hàng.
- Bảo vệ private key, certificate và credential trong kho bí mật.
- Phân quyền theo least privilege.
- Mask tài khoản và thông tin cá nhân trong log/ticket.
- Lưu file hash, batch reference, instruction ID và statement reference.
- Ghi lại ai lập, ai duyệt, ai gửi, ai inquiry, ai sửa master và ai đóng đối soát.
- Giữ bản gốc payment instruction, ACK, reject, inquiry, callback và statement.
- Áp dụng thời hạn lưu theo chính sách và nghĩa vụ áp dụng.

Audit trail phải tái dựng được: lệnh nào được duyệt, gửi lúc nào, ngân hàng trả lời gì, ai quyết định chờ hay gửi lại, bằng chứng nào xác nhận thanh toán và hóa đơn nào được đóng.

## 20. Kiểm thử SIT/UAT

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| PAY-ACK-01 | Nhận ACK cấp tệp nhưng chưa có kết quả từng lệnh | Batch received; instructions vẫn pending |
| PAY-UNK-01 | Timeout sau khi ngân hàng nhận lệnh | Chuyển unknown outcome, không resend |
| PAY-UNK-02 | Inquiry xác nhận lệnh đã thực hiện | Match statement, đóng đúng invoice |
| PAY-UNK-03 | Inquiry chưa có kết luận | Giữ pending, escalation theo SLA |
| PAY-UNK-04 | Ngân hàng xác nhận chưa xử lý | Chỉ retry theo quy tắc chính thức |
| PAY-REJ-01 | Một instruction bị từ chối | Giữ reject reason; các lệnh khác không đổi |
| PAY-REJ-02 | Sửa beneficiary và tạo replacement | Replacement tham chiếu lệnh gốc, được duyệt |
| PAY-DUP-01 | Callback cùng event ID gửi hai lần | Chỉ một lần cập nhật trạng thái |
| PAY-DUP-02 | Cùng statement line được import hai lần | Chỉ một bank transaction |
| PAY-MATCH-01 | Sao kê khớp reference, beneficiary, amount | Match đúng instruction và invoice |
| PAY-MATCH-02 | Cùng amount nhưng khác beneficiary | Không auto-match |
| PAY-AP-01 | Payment cho nhiều hóa đơn | Phân bổ đúng từng open item |
| PAY-AP-02 | Unknown outcome nhưng AP batch chạy lại | Chặn tạo lệnh mới cho cùng invoice |
| PAY-SEC-01 | Người lập tự phê duyệt | Bị chặn theo SoD |
| PAY-SEC-02 | Người đề nghị tự gỡ khóa bank account | Bị chặn, audit sự kiện |
| PAY-REC-01 | Tổng lô 11 triệu nhưng một dòng bị reject | Chỉ phần có bằng chứng được reconciled |
| PAY-REC-02 | BK-82 notification bị gửi lại | Tổng chi vẫn 11 triệu, hai giao dịch duy nhất |

Negative test cần kiểm tra sai currency, sai beneficiary, thiếu invoice reference, lệnh hết hiệu lực, callback sai chữ ký, inquiry không khớp và statement line đã được sử dụng. Kết quả mong đợi là giữ trạng thái an toàn, tạo exception có owner và không phát sinh thanh toán/bút toán ngoài dự kiến.

## 21. Cutover và điều kiện vận hành

Trước khi đưa tích hợp ngân hàng vào production:
1. Xác nhận kênh kết nối, certificate, encryption và quyền truy cập.
2. Xác nhận data contract, trạng thái ACK, inquiry và reject code.
3. Chốt idempotency key, payment reference và statement transaction ID.
4. Kiểm tra workflow lập–duyệt–gửi và SoD.
5. Kiểm tra quy trình thay đổi beneficiary và khóa thanh toán.
6. Chạy SIT/UAT với timeout-after-acceptance và callback lặp.
7. Đối chiếu payment batch, bank statement, AP và GL/clearing.
8. Diễn tập unknown outcome và escalation với Treasury/Finance.
9. Chuẩn bị runbook, đầu mối ngân hàng, service hours và SLA.
10. Chỉ mở thanh toán thật khi owner nghiệp vụ, tài chính, bảo mật và vận hành ký xác nhận.

Trong hypercare, theo dõi sát lệnh pending, inquiry quá hạn, reject, statement mismatch và payment allocation. Không cho phép bỏ qua lệnh unknown để đóng batch.

## 22. Checklist nghiệm thu trạng thái chờ xác minh

1. **Tách trạng thái:** batch ACK và instruction final status được quản lý riêng.
2. **Unknown outcome:** có trạng thái chờ xác minh và không tự động chuyển thành failed/paid.
3. **Khóa resend:** lệnh unknown bị chặn gửi lại và tạo lệnh trùng.
4. **Định danh:** batch ID, instruction ID, original reference, idempotency key và bank reference được lưu.
5. **Inquiry:** có cách tra cứu ngân hàng và SLA kết luận.
6. **Statement match:** có quy tắc match theo reference, beneficiary, amount, currency và date.
7. **Reject handling:** reject reason được giữ, replacement có liên kết và phê duyệt.
8. **Idempotent callback:** thông báo lặp không tạo thêm hiệu ứng.
9. **Idempotent statement:** file/dòng sao kê gửi lại không ghi nhận hai lần.
10. **AP/GL:** invoice allocation, clearing và bank GL được đối soát.
11. **SoD:** người lập, người duyệt, người xác minh và người vận hành được phân tách.
12. **Security:** credential, certificate và dữ liệu nhạy cảm được bảo vệ.
13. **Monitoring:** unknown aging, reject, duplicate và unmatched debit có alert/owner.
14. **Audit:** giữ bản gốc, log, inquiry, statement và quyết định xử lý.
15. **SIT/UAT:** có test timeout-after-acceptance, reject độc lập và callback/statement duplicate.
16. **Runbook:** L1/L2/Treasury biết khi nào chờ, inquiry, escalation và khi nào được retry.
17. **Cutover:** có sign-off tài chính, bảo mật, tích hợp và vận hành.

Giữ trạng thái chờ xác minh khi mất phản hồi là một kiểm soát bảo vệ tiền và tính toàn vẹn công nợ. Hệ thống chỉ được coi một lệnh hoàn tất khi trạng thái ngân hàng và bằng chứng đối soát phù hợp; lệnh bị từ chối phải được sửa theo quy trình riêng, còn thông báo lặp phải được nhận diện mà không tạo thêm hiệu ứng tài chính.
