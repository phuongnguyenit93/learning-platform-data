# Gửi bù dòng bị trả với tham chiếu đến lệnh gốc và thử nhận lại cùng phản hồi

## 1. Mục tiêu và phạm vi

Trong dịch vụ **ERP_IMPLEMENTATION**, triển khai ERP bao gồm lựa chọn giải pháp, khảo sát chênh lệch, thiết kế quy trình, tích hợp hệ thống, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi và hỗ trợ vận hành. Kết nối ngân hàng là một điểm tích hợp nhạy cảm vì một lệnh gửi đi có thể dẫn đến dòng tiền thực tế. Do đó, phải kiểm soát cả chiều gửi lệnh, nhận phản hồi, nhận sao kê, đối chiếu công nợ và xử lý trường hợp thông báo bị gửi lặp.

Bài học tập trung vào hai tình huống:
- Một dòng thanh toán bị ngân hàng từ chối rõ ràng; doanh nghiệp sửa dữ liệu và gửi bù với mã lệnh mới nhưng vẫn tham chiếu lệnh gốc.
- Một phản hồi hoặc thông báo ngân hàng được gửi lại; ERP phải nhận biết đó là cùng một sự kiện và không ghi nhận thanh toán, bút toán hoặc trạng thái hai lần.

Ngoài ra, bài phân biệt trường hợp mất phản hồi sau khi gửi lệnh với trường hợp bị từ chối. Mất phản hồi tạo trạng thái chưa rõ, không phải bằng chứng lệnh thất bại. Trước khi gửi lại, phải tra cứu theo mã lệnh gốc và đối chiếu sao kê hoặc trạng thái ngân hàng.

Sau bài này, người học có thể:
1. Phân biệt payment batch, payment instruction, payment request, bank acknowledgement, bank rejection và bank statement.
2. Xử lý timeout hoặc mất phản hồi mà không gửi trùng.
3. Gửi bù riêng dòng bị từ chối, giữ tham chiếu đến lệnh gốc và lịch sử từ chối.
4. Thiết kế khóa chống trùng cho lệnh đi và thông báo đến.
5. Đối chiếu lệnh thanh toán với hóa đơn, công nợ, tài khoản ngân hàng và sao kê.
6. Thiết kế trạng thái, quyền maker-checker, audit trail, exception và kiểm thử.
7. Xác nhận tổng tiền, số dòng và số lần ghi nhận sau khi gửi bù.

**Lưu ý:** tên trạng thái, định dạng tệp, API, cơ chế idempotency và khả năng tra cứu lệnh phụ thuộc ngân hàng, middleware và ERP được chọn. Cần xác nhận hợp đồng tích hợp và tài liệu kỹ thuật trước khi cấu hình. Ví dụ sử dụng dữ liệu giả lập ở môi trường thử, không sử dụng thông tin tài khoản thật.

## 2. Các đối tượng cần phân biệt

Một lô thanh toán có thể chứa nhiều lệnh. Mỗi lệnh có thể trả một hoặc nhiều hóa đơn. Ngân hàng có thể phản hồi ở cấp tệp, cấp lô hoặc từng dòng. Nếu không phân biệt các cấp này, một dòng bị trả có thể khiến người vận hành gửi lại cả lô.

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Payment proposal | Đề xuất các khoản phải thanh toán được chọn từ AP. | Danh sách hóa đơn đến hạn. |
| Payment batch | Nhóm các lệnh được gửi cùng một lần hoặc cùng một tệp. | PAY-08. |
| Payment instruction | Một chỉ thị thanh toán riêng, có mã duy nhất. | P1 hoặc P2. |
| Invoice reference | Hóa đơn công nợ được thanh toán. | IV-81, IV-82, IN-08. |
| Bank acknowledgement (ACK) | Xác nhận ngân hàng hoặc cổng đã nhận tệp/thông điệp. | ACK-08. |
| Bank result/rejection | Kết quả xử lý của một dòng lệnh. | Accepted, rejected hoặc pending. |
| Bank statement line | Dòng ghi nợ/ghi có thực tế trên sao kê. | BK-81, BK-82. |
| Replacement instruction | Lệnh thay thế/gửi bù cho dòng bị từ chối, có liên kết lệnh gốc. | P2R tham chiếu P2. |

Một ACK xác nhận đã nhận tệp không đồng nghĩa ngân hàng đã chuyển tiền thành công. Một dòng lệnh được chấp nhận về mặt kỹ thuật cũng chưa chắc đã được quyết toán. Phải xác định rõ sự kiện nào là bằng chứng cuối cùng để ghi nhận thanh toán theo quy trình và thỏa thuận ngân hàng.

## 3. Vòng đời của một lệnh thanh toán

Một vòng đời tham chiếu:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Validated: Validate
    Validated --> Approved: Maker-checker approval
    Approved --> Submitted: Send to bank
    Submitted --> Acknowledged: File received
    Submitted --> Unknown: Timeout / response lost
    Acknowledged --> PendingResult: Await line result
    PendingResult --> Paid: Bank result and settlement evidence
    PendingResult --> Rejected: Definitive rejection
    Unknown --> Paid: Inquiry / statement confirms debit
    Unknown --> NotProcessed: Bank confirms not processed
    NotProcessed --> Submitted: Controlled retry
    Rejected --> Corrected: Fix rejected fields
    Corrected --> ReplacementApproved: New review
    ReplacementApproved --> Submitted: Send replacement
    Paid --> Reconciled: Match statement and AP
    Reconciled --> [*]
~~~

Tên trạng thái có thể khác trong ERP. Điều quan trọng là giữ được sự khác biệt giữa:
- Đã tạo lệnh.
- Đã phê duyệt nội bộ.
- Đã gửi sang ngân hàng.
- Ngân hàng đã nhận tệp.
- Ngân hàng đã chấp nhận hoặc từ chối dòng.
- Tài khoản thực tế đã bị ghi nợ.
- ERP đã đối chiếu và tất toán công nợ.

Không chuyển thẳng từ Submitted hoặc Acknowledged sang Paid chỉ vì nhận được ACK.

## 4. Phân biệt timeout và rejection

Đây là quyết định đầu tiên khi có sự cố.

| Tình huống | Điều đã biết | Hành động |
|---|---|---|
| ACK thành công | Ngân hàng/cổng nhận được tệp. | Chờ kết quả từng dòng và đối chiếu. |
| Definitive rejection | Có phản hồi rõ ràng rằng dòng bị từ chối, kèm mã/lý do. | Giữ lệnh gốc ở trạng thái Rejected; sửa lỗi và tạo lệnh gửi bù có liên kết. |
| Timeout/mất phản hồi | Không biết ngân hàng đã xử lý hay chưa. | Đưa vào Unknown/Pending inquiry; tra cứu trước khi retry. |
| Statement confirms debit | Sao kê ghi nợ và khớp lệnh. | Đánh dấu đã thanh toán/đối chiếu; không gửi lại. |
| Bank confirms not processed | Có bằng chứng ngân hàng chưa xử lý lệnh. | Chỉ retry theo cơ chế được ngân hàng hỗ trợ và policy nội bộ. |
| Duplicate notification | Cùng một sự kiện được gửi lại. | Nhận biết trùng, không tạo tác động nghiệp vụ lần hai. |

**Không phản hồi không đồng nghĩa với từ chối.** Khi kết nối bị ngắt sau lúc gửi, ngân hàng có thể đã nhận và xử lý lệnh nhưng ERP chưa nhận được kết quả. Gửi lại ngay có thể tạo hai lần chuyển tiền.

**Từ chối rõ ràng không đồng nghĩa có thể sửa đè lệnh cũ.** Cần giữ lịch sử lệnh gốc và tạo bản gửi bù có mã riêng để truy vết.

## 5. Kiểm tra trước khi lập lô thanh toán

Trước khi gửi tệp, hệ thống cần kiểm tra:
- Hóa đơn còn số dư phải trả và đủ điều kiện thanh toán.
- Nhà cung cấp còn hiệu lực, không bị khóa thanh toán.
- Tài khoản/người thụ hưởng đã được xác minh theo quy trình.
- Currency, amount, due date và payment method hợp lệ.
- Không có lệnh thanh toán khác đang xử lý cho cùng hóa đơn.
- Tổng tiền lô khớp với tổng các dòng.
- Người lập và người duyệt là hai vai trò phù hợp theo SoD.
- Các dòng có reference duy nhất và truy ngược được về hóa đơn.

Không cho phép người lập tự duyệt lô nếu policy yêu cầu maker-checker. Nếu hồ sơ nhà cung cấp đang bị khóa để xác minh tài khoản, không được bỏ khóa chỉ để gửi thanh toán nhanh.

## 6. Cấu trúc dữ liệu của payment instruction

Mỗi dòng thanh toán nên có tối thiểu:

| Trường | Mục đích |
|---|---|
| Payment batch ID | Nhận diện lô chứa lệnh. |
| Payment instruction ID | Nhận diện duy nhất lệnh thanh toán. |
| Original instruction ID | Liên kết tới lệnh gốc nếu đây là lệnh gửi bù. |
| Supplier/vendor ID | Đối tác nhận tiền. |
| Beneficiary code | Mã người thụ hưởng theo hồ sơ ngân hàng. |
| Invoice reference(s) | Hóa đơn được thanh toán. |
| Amount/currency | Số tiền và tiền tệ. |
| Bank account reference | Tham chiếu tài khoản đã được xác minh. |
| Value date | Ngày giá trị theo quy tắc ngân hàng. |
| Payment purpose | Nội dung thanh toán. |
| Idempotency/reference key | Khóa chống tạo lệnh trùng theo thiết kế tích hợp. |
| Approval reference | Người duyệt, thời điểm và phiên bản phê duyệt. |

Với lệnh gửi bù, cần có cả mã lệnh mới và mã lệnh gốc. Mã lệnh mới giúp ngân hàng phân biệt lần gửi mới; mã gốc cho phép ERP, ngân hàng và người vận hành hiểu đây là lần xử lý tiếp theo của cùng nghĩa vụ thanh toán.

Không tái sử dụng mã lệnh gốc cho một lệnh mới nếu ngân hàng yêu cầu mã giao dịch duy nhất. Cũng không bỏ tham chiếu gốc khi tạo replacement instruction.

## 7. Phân biệt retry, resend và replacement

Các từ này thường bị dùng lẫn nhau nhưng có ý nghĩa vận hành khác nhau.

| Hành động | Khi nào dùng? | Cách xử lý |
|---|---|---|
| Retry cùng request | Request timeout, chưa rõ kết quả và API hỗ trợ idempotency. | Gửi lại cùng idempotency key; hệ thống phía nhận phải trả cùng kết quả hoặc trạng thái. |
| Status inquiry | Không rõ ngân hàng đã xử lý lệnh chưa. | Tra cứu bằng mã lệnh gốc/reference; không phát sinh lệnh chuyển tiền mới. |
| Resend file/message | Tệp/thông điệp cần truyền lại do lỗi truyền tải. | Dùng cùng batch/message identity nếu giao thức yêu cầu; chống nhận trùng. |
| Replacement instruction | Dòng bị từ chối rõ ràng và cần sửa dữ liệu. | Tạo mã lệnh mới, tham chiếu lệnh gốc và giữ lịch sử rejection. |
| New payment | Nghĩa vụ thanh toán mới, độc lập. | Tạo lệnh mới theo quy trình phê duyệt từ đầu. |

Không dùng replacement để che giấu một payment đã thành công. Không tạo payment mới khi chỉ cần truy vấn trạng thái hoặc truyền lại một thông điệp kỹ thuật.

## 8. Quy trình xử lý dòng bị ngân hàng từ chối

Một dòng bị từ chối cần được xử lý theo thứ tự:

1. Nhận kết quả từ ngân hàng và xác định chính xác payment instruction ID.
2. Kiểm tra rejection code, mô tả, thời điểm và cấp phản hồi.
3. Đánh dấu lệnh gốc là Rejected nếu đó là kết quả cuối cùng.
4. Giữ nguyên payload, tệp, approval và phản hồi gốc.
5. Xác định trường cần sửa: beneficiary code, tài khoản, currency, format hoặc dữ liệu bắt buộc.
6. Kiểm tra quyền sửa và yêu cầu xác minh độc lập nếu trường nhạy cảm.
7. Tạo replacement instruction ID mới.
8. Gắn original instruction ID và invoice reference(s) của lệnh gốc.
9. Tính lại tổng lô mới và xin phê duyệt theo policy.
10. Gửi riêng dòng được sửa hoặc lô gửi bù có phạm vi rõ.
11. Nhận kết quả và đối chiếu sao kê.
12. Chỉ tất toán hóa đơn khi có bằng chứng thanh toán hợp lệ.

Không sửa payload của lệnh đã gửi rồi gửi lại dưới cùng ID nếu điều đó làm mất khả năng tái dựng nội dung mà ngân hàng đã nhận.

## 9. Quy trình xử lý timeout hoặc mất phản hồi

Khi không nhận được phản hồi, phải coi trạng thái lệnh là chưa xác định.

1. Ghi nhận timeout, thời điểm, endpoint/channel và request ID.
2. Đặt lệnh vào trạng thái Unknown/Pending inquiry.
3. Kiểm tra ACK, file transfer log và trạng thái message.
4. Tra cứu ngân hàng theo original instruction ID hoặc reference đã gửi.
5. Đối chiếu sao kê ngân hàng nếu đã có dữ liệu.
6. Nếu có debit khớp, ghi nhận lệnh đã thực hiện và không gửi lại.
7. Nếu ngân hàng xác nhận chưa xử lý, áp dụng retry theo giao thức/idempotency đã thỏa thuận.
8. Nếu ngân hàng chưa thể xác định, giữ trạng thái chờ và chuyển exception cho Treasury/Bank Integration Support.
9. Ghi quyết định, người xác nhận và bằng chứng trước khi retry.

Không tạo replacement instruction chỉ vì không nhận được callback. Replacement dùng cho dòng bị từ chối đã xác định; timeout cần status inquiry trước.

## 10. Gửi bù có tham chiếu lệnh gốc

Replacement instruction phải là một đối tượng mới, liên kết rõ với lệnh bị từ chối.

Các trường liên kết quan trọng:
- Original instruction ID.
- Replacement instruction ID.
- Original batch ID và replacement batch ID.
- Original rejection code/reason.
- Corrected field(s) và bằng chứng sửa.
- Approval reference mới.
- Invoice reference(s) không thay đổi nếu nghĩa vụ thanh toán vẫn là cũ.
- Ngày tạo, người tạo, người duyệt và thời điểm gửi.

Quan hệ giữa lệnh gốc và lệnh gửi bù thường là một-nhiều về mặt lịch sử: một lệnh gốc có thể có nhiều lần xử lý tiếp theo nếu các lần gửi bù trước cũng bị từ chối, nhưng tại một thời điểm chỉ được có một lệnh thay thế đang có hiệu lực cho cùng phần nghĩa vụ. Cần kiểm soát tổng số tiền còn được phép thanh toán để tránh nhiều replacement cùng được trả.

### 10.1. Sơ đồ liên kết

~~~mermaid
flowchart TD
    A["Invoice / AP obligation"] --> B["Original instruction P2"]
    B --> C["Bank rejection"]
    C --> D["Preserve original payload and response"]
    D --> E["Correct beneficiary data"]
    E --> F["Create P2R with reference to P2"]
    F --> G["Approve replacement"]
    G --> H["Send replacement batch"]
    H --> I["Bank statement / result"]
    I --> J["Reconcile invoice once"]
~~~

### 10.2. Không nhân đôi nghĩa vụ

Lệnh gửi bù là cách thực hiện lại nghĩa vụ thanh toán hiện có. Nó không tạo hóa đơn AP mới và không làm tăng số dư phải trả. Hóa đơn gốc vẫn mở cho đến khi có bằng chứng thanh toán hợp lệ; khi replacement được thanh toán, chỉ tất toán đúng số dư của hóa đơn đó một lần.

Nếu hóa đơn đã được thanh toán qua một kênh khác trong lúc replacement đang chờ, phải hủy/stop replacement theo quy trình và xác minh ngân hàng trước khi có thể phát sinh thêm khoản chi.

## 11. Chống nhận trùng phản hồi từ ngân hàng

Ngân hàng hoặc middleware có thể gửi lại cùng một callback khi không nhận được ACK từ hệ thống ERP, khi retry message hoặc khi kết nối được khôi phục. ERP phải xử lý theo hướng idempotent: cùng một sự kiện được nhận nhiều lần nhưng chỉ tạo một tác động nghiệp vụ.

### 11.1. Khóa nhận diện sự kiện

Ưu tiên dùng định danh do ngân hàng cung cấp:
- Bank event ID/message ID.
- Bank transaction ID hoặc end-to-end reference.
- Payment instruction ID.
- Statement line ID.
- Batch/file ID và sequence number.

Nếu giao thức không cung cấp một ID duy nhất, thiết kế khóa tổng hợp từ các trường ổn định như bank account, transaction reference, value date, amount, currency và transaction type. Khóa tổng hợp chỉ là phương án dự phòng; cần kiểm tra va chạm vì hai giao dịch hợp lệ có thể cùng số tiền và ngày.

Không dùng riêng amount + date làm khóa duy nhất.

### 11.2. Quy trình nhận callback

1. Xác thực nguồn gửi, chữ ký hoặc cơ chế bảo mật theo giao thức.
2. Kiểm tra event/message ID đã được xử lý chưa.
3. Nếu là sự kiện mới, lưu raw message và correlation reference.
4. Kiểm tra instruction ID, amount, currency và trạng thái có khớp lệnh không.
5. Ghi nhận kết quả theo state transition hợp lệ.
6. Tạo hoặc cập nhật reconciliation item theo khóa duy nhất.
7. Gửi ACK kỹ thuật theo giao thức.
8. Nếu cùng event ID đến lần nữa, trả ACK phù hợp nhưng không tạo payment posting hoặc journal thứ hai.
9. Nếu cùng instruction có event ID mới nhưng nội dung mâu thuẫn, đưa vào exception thay vì ghi đè trạng thái.

### 11.3. Không nhầm duplicate với correction

Một callback lặp có cùng event ID và cùng nội dung là duplicate. Một event ID mới với trạng thái khác có thể là cập nhật nghiệp vụ, ví dụ pending sau đó settled, hoặc reversal. Phải kiểm tra sequence, event type và quy tắc ngân hàng. Không loại bỏ mọi message đến sau chỉ vì instruction ID đã xuất hiện trước đó.

## 12. Idempotency cho cả chiều gửi và chiều nhận

Có hai điểm chống trùng riêng:

- **Outbound idempotency:** ngăn ERP tạo nhiều lệnh thanh toán cho cùng yêu cầu do retry, timeout hoặc người dùng nhấn gửi nhiều lần.
- **Inbound idempotency:** ngăn ERP xử lý cùng ACK/callback/statement notification nhiều lần.

Hai cơ chế này không thay thế nhau. Outbound key giúp nhận diện lệnh đã gửi; inbound event key giúp nhận diện thông báo đã nhận. Cần lưu cả hai và liên kết với payment instruction.

### 12.1. Quy tắc xử lý

| Trường hợp | Kết quả mong đợi |
|---|---|
| Cùng outbound key, cùng payload | Trả trạng thái/kết quả cũ, không tạo lệnh mới. |
| Cùng outbound key, payload khác | Chặn conflict; không ghi đè. |
| Event ID đã xử lý, payload giống | ACK lại, không tạo tác động nghiệp vụ lần hai. |
| Event ID đã xử lý, payload khác | Cảnh báo bảo mật/tích hợp và exception. |
| Instruction ID giống, event ID mới, trạng thái tiến triển hợp lệ | Xử lý theo state transition và sequence. |
| Instruction ID giống, event ID mới, trạng thái mâu thuẫn | Hold/review, không ghi đè tự động. |

### 12.2. Transaction boundary

Việc đánh dấu event đã xử lý và cập nhật trạng thái nghiệp vụ cần được thiết kế nguyên tử hoặc có cơ chế recovery tương đương. Nếu hệ thống đánh dấu message processed trước khi cập nhật payment status rồi bị crash, sự kiện có thể bị bỏ sót. Nếu cập nhật payment status trước nhưng không lưu event key, callback lặp có thể tạo duplicate.

Dùng inbox/event ledger, unique constraint hoặc cơ chế tương đương để bảo đảm việc nhận message, lưu idempotency key và tạo tác động nghiệp vụ có thể khôi phục sau lỗi.

## 13. Đối chiếu payment instruction với AP và sao kê

Một lệnh thanh toán chỉ được xem là hoàn tất theo quy trình khi trạng thái và bằng chứng phù hợp.

### 13.1. Ba chiều đối chiếu

1. **ERP/AP:** hóa đơn, nhà cung cấp, số dư còn mở, payment reference.
2. **Payment instruction:** mã lệnh, người thụ hưởng, số tiền, currency, trạng thái và lệnh gốc.
3. **Bank statement:** tài khoản ngân hàng, ngày giá trị, số tiền ghi nợ, bank transaction reference.

Đối chiếu theo từng dòng, không chỉ theo tổng batch. Một lệnh P1 có thể thanh toán nhiều hóa đơn; cần xác định phân bổ số tiền tới từng hóa đơn. Một hóa đơn không được tất toán hai lần do hai callback hoặc hai statement import.

### 13.2. Sai lệch thường gặp

- Bank debit đã xảy ra nhưng ERP chưa nhận callback.
- Callback báo accepted nhưng sao kê chưa có debit.
- Sao kê có debit nhưng amount/currency khác instruction.
- Cùng statement line được import hai lần.
- Replacement đã trả nhưng hóa đơn đã được thanh toán qua kênh khác.
- Bank fee hoặc FX khác với số tiền hóa đơn.
- Bank statement reference không khớp payment instruction.

Các trường hợp này phải được đưa vào reconciliation exception với owner và deadline. Không tự điều chỉnh số dư AP hoặc GL chỉ để đóng trạng thái thanh toán.

## 14. Phân quyền và maker-checker

Một quy trình ngân hàng cần tách vai trò:
- **Payment preparer:** chọn hóa đơn và lập payment proposal.
- **Payment approver:** kiểm tra tổng tiền, người thụ hưởng và phê duyệt.
- **Bank integration operator:** theo dõi truyền file, callback và trạng thái tích hợp.
- **Treasury/Bank reconciler:** đối chiếu sao kê và xác nhận dòng tiền.
- **Vendor master verifier:** xác minh thay đổi thông tin người thụ hưởng nếu có.
- **Control owner:** xử lý ngoại lệ, override và quyền truy cập.

Người lập không tự duyệt nếu policy yêu cầu độc lập. Người yêu cầu thay đổi tài khoản nhà cung cấp không tự xác minh hoặc tự gỡ khóa thanh toán. Người xử lý lỗi kỹ thuật không mặc nhiên có quyền duyệt payment.

Trước khi gửi replacement, kiểm tra lại:
- Hóa đơn còn mở.
- Lệnh gốc đã bị từ chối rõ ràng.
- Dữ liệu sửa có bằng chứng.
- Người lập và người duyệt đúng thẩm quyền.
- Không có replacement khác đang chờ.
- Số tiền còn được phép thanh toán không vượt nghĩa vụ còn lại.

## 15. Xử lý các tình huống đặc biệt

| Tình huống | Hành động |
|---|---|
| Cả batch bị từ chối do lỗi định dạng | Sửa cấu trúc tệp; kiểm tra ngân hàng chưa xử lý dòng nào; gửi lại theo quy tắc batch/reference. |
| Một dòng bị từ chối, dòng khác đã trả | Chỉ tạo replacement cho dòng bị từ chối; giữ trạng thái các dòng thành công. |
| Không có phản hồi cho một dòng | Tra cứu status và sao kê; không tự đánh dấu reject. |
| Callback thành công đến trước ACK | Kiểm tra instruction/reference; lưu kết quả và xử lý ACK đến sau theo sequence. |
| Callback duplicate | Deduplicate theo event identity; không post lần hai. |
| Sao kê đến trước callback | Đối chiếu theo reference; lưu statement evidence, chờ/đối chiếu trạng thái callback nếu cần. |
| Replacement cũng bị từ chối | Giữ cả hai rejection; tạo exception và chỉ lập replacement tiếp theo sau khi xử lý nguyên nhân. |
| Hóa đơn được thanh toán bằng cách khác | Chặn hoặc hủy replacement theo policy sau khi xác minh ngân hàng. |
| Số tiền bị trừ hai lần | Mở incident, khóa retry liên quan, đối chiếu statement và xử lý hoàn tiền/tra soát theo quy trình Treasury. |

Không tự động coi hai dòng cùng số tiền là một giao dịch. Cần đối chiếu reference, tài khoản, đối tác, ngày giá trị và chứng từ.

## 16. Bằng chứng và audit trail

Hồ sơ cần cho phép tái dựng từ hóa đơn đến lệnh gốc, phản hồi từ chối, lệnh gửi bù, thông báo lặp và dòng sao kê.

Trường audit tối thiểu:
- Payment batch ID, instruction ID và original instruction ID.
- Invoice reference(s), vendor ID và beneficiary reference.
- Amount, currency, value date và payment purpose.
- Payload version/hash và outbound idempotency key.
- Người lập, người duyệt, role, timestamp và approval reference.
- File/message ID, ACK ID, bank event ID và raw response reference.
- Rejection code/reason và corrected fields.
- Replacement batch/instruction ID.
- Bank transaction/statement line ID và reconciliation result.
- Duplicate detection result, retry count và status inquiry.
- Exception ID, owner, decision và closure evidence.

Lưu raw bank response theo retention và quyền truy cập được duyệt. Không đưa tài khoản thật, credential hoặc secret vào tài liệu đào tạo, log không bảo vệ hoặc dữ liệu thử.

## 17. Quy trình vận hành và runbook

### 17.1. Khi nhận rejection

1. Xác định đúng batch và instruction.
2. Lưu phản hồi gốc và rejection code.
3. Xác định lỗi thuộc dữ liệu nhà cung cấp, tài khoản, format hay policy.
4. Kiểm tra trạng thái thanh toán thực tế.
5. Sửa dữ liệu qua workflow được duyệt.
6. Tạo replacement ID mới, liên kết original ID.
7. Phê duyệt và gửi bù đúng dòng.
8. Đối chiếu statement và AP.
9. Đóng exception khi có bằng chứng.

### 17.2. Khi nhận duplicate callback

1. Xác thực nguồn message.
2. Tra event ID trong inbound ledger.
3. Nếu đã xử lý và payload giống, trả ACK theo giao thức và kết thúc xử lý nghiệp vụ.
4. Nếu mới, kiểm tra instruction, amount, currency và state.
5. Lưu event và cập nhật trạng thái một cách nguyên tử.
6. Nếu payload mâu thuẫn, tạo exception và giữ nguyên trạng thái đã xác minh.
7. Kiểm tra không có payment posting hoặc journal thứ hai.

### 17.3. Khi mất phản hồi

1. Ghi timeout và chuyển trạng thái Unknown.
2. Tra cứu ngân hàng theo mã lệnh gốc.
3. Kiểm tra statement và debit thực tế.
4. Nếu đã debit, đối chiếu và không resend.
5. Nếu chưa xử lý, retry theo giao thức.
6. Nếu không xác định, escalates Treasury/Bank Integration Support.

## 18. Ví dụ end-to-end PAY-08

### 18.1. Bối cảnh và phân công

Mô phỏng ngày **18/06/2026** trong môi trường thử, dùng dữ liệu giả lập.

- NV-LAP lập lô PAY-08 gồm:
  - **P1:** thanh toán NCC-08 cho hai hóa đơn IV-81 và IV-82, tổng **10.000.000 VND**.
  - **P2:** thanh toán VC-01 cho hóa đơn IN-08, số tiền **1.000.000 VND**.
- Tổng lô: **11.000.000 VND**.
- NV-DUYET kiểm tra tổng 11.000.000 và phê duyệt trước khi gửi.
- Tệp có mã lô, mã lệnh, người thụ hưởng, hóa đơn, số tiền, tiền tệ và tham chiếu gốc.
- Không sử dụng thông tin tài khoản thật.

### 18.2. Timeline và kết quả

| Giờ | Sự kiện | Cách xử lý |
|---|---|---|
| 09:00 | ACK-08 xác nhận đã nhận tệp. | Cả P1 và P2 vẫn chờ kết quả từng dòng. |
| 09:03 | Mất phản hồi P1; P2 bị trả do sai mã thụ hưởng. | P1 chuyển Unknown để tra cứu; P2 chuyển Rejected. Không gửi lại cả lô. |
| 09:10 | Sao kê BK-81 ghi nợ 10.000.000 cho P1. | Đối chiếu hai hóa đơn NCC-08; xác nhận một lần ghi nợ, không gửi lại P1. |
| 10:00 | Sửa mã VC-01; duyệt PAY-08R chỉ có P2R tham chiếu P2. | Giữ lịch sử P2 bị từ chối; không lập hóa đơn mới. |
| 10:15 | BK-82 ghi nợ 1.000.000 cho P2R; cùng thông báo được gửi lại. | Nhận diện duplicate; chỉ ghi nhận một dòng sao kê và một lần tất toán IN-08. |

### 18.3. Xử lý P1: mất phản hồi nhưng ngân hàng đã ghi nợ

Lúc 09:03, ERP không nhận được phản hồi cho P1. Không được kết luận P1 thất bại. P1 được giữ ở trạng thái Unknown/Pending inquiry và tra cứu theo mã lệnh gốc.

Lúc 09:10, sao kê BK-81 xác nhận ghi nợ 10.000.000 VND cho P1. Số tiền khớp với hai hóa đơn IV-81 và IV-82 của NCC-08. Kết quả:
- Đánh dấu P1 đã được ngân hàng thực hiện và đối chiếu.
- Phân bổ thanh toán đúng cho hai hóa đơn.
- Không tạo P1R và không gửi lại PAY-08 cho P1.
- Giữ log timeout 09:03 và bằng chứng BK-81 để giải thích vì sao không có callback ban đầu.

### 18.4. Xử lý P2: bị từ chối và gửi bù

P2 bị trả vì sai mã thụ hưởng. Đây là rejection rõ ràng, không phải timeout.

- Giữ P2 với trạng thái Rejected và phản hồi gốc.
- Sửa mã VC-01 theo hồ sơ đã được xác minh/duyệt.
- Tạo lệnh mới **P2R** và batch **PAY-08R**.
- P2R phải tham chiếu lệnh gốc **P2**.
- Chỉ đưa P2R vào PAY-08R; không đưa P1 đã thanh toán vào lô gửi bù.
- Giữ nguyên hóa đơn **IN-08**; không tạo hóa đơn AP thứ hai.
- NV-DUYET kiểm tra và phê duyệt lệnh gửi bù theo quyền.

### 18.5. Xử lý BK-82 và thông báo lặp

Lúc 10:15, sao kê BK-82 ghi nợ 1.000.000 VND cho P2R. Cùng thông báo được gửi lại. Hệ thống tra event/statement identity và xác định đây là cùng một phản hồi.

Kết quả:
- Lưu một dòng sao kê BK-82.
- Ghi nhận P2R đã thanh toán một lần.
- Tất toán IN-08 một lần.
- Thông báo lặp được ACK/ghi nhận là duplicate, không tạo journal hoặc payment posting thứ hai.
- Giữ P2 ở trạng thái Rejected trong lịch sử; không đổi P2 thành Paid chỉ vì P2R thành công.

### 18.6. Bảng đối chiếu cuối

| Lệnh | Hóa đơn | Giá trị | Kết quả | Bằng chứng |
|---|---|---:|---|---|
| P1 | IV-81 + IV-82 | 10.000.000 | Đã thanh toán một lần | BK-81 |
| P2 | IN-08 | 1.000.000 | Rejected, không ghi nợ | Rejection response |
| P2R tham chiếu P2 | IN-08 | 1.000.000 | Đã thanh toán một lần | BK-82 |

Tổng chi thực tế theo hai dòng sao kê duy nhất:

\[
10.000.000 + 1.000.000 = 11.000.000\ \text{VND}
\]

Kết quả kiểm soát:
- Hai dòng sao kê duy nhất: BK-81 và BK-82.
- Tổng tiền ghi nợ: 11.000.000 VND.
- P1 không bị gửi lại.
- P2 vẫn giữ lịch sử từ chối.
- P2R liên kết P2.
- IN-08 không bị tạo hoặc tất toán hai lần.
- Thông báo lặp cho BK-82 không tạo tác động nghiệp vụ lần hai.

## 19. Thiết kế kiểm thử

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| PAY-01 | ACK nhận tệp nhưng chưa có kết quả dòng. | Không đánh dấu Paid. |
| PAY-02 | P1 timeout nhưng statement xác nhận debit. | Tra cứu và đối chiếu; không resend. |
| PAY-03 | P2 bị rejection rõ ràng. | Giữ lệnh gốc Rejected và rejection evidence. |
| PAY-04 | Tạo P2R tham chiếu P2. | Mã mới, parent reference đúng, invoice không đổi. |
| PAY-05 | Gửi lại cả batch có P1 đã trả. | Chặn nguy cơ trả trùng hoặc chỉ cho phép dòng được phép. |
| PAY-06 | Callback BK-82 đến hai lần với cùng event ID. | Một statement line, một lần posting. |
| PAY-07 | Cùng event ID nhưng payload khác. | Chặn và tạo exception. |
| PAY-08 | Event mới cho instruction đã có nhưng trạng thái tiến triển hợp lệ. | Xử lý theo sequence/state transition. |
| PAY-09 | Replacement P2R cũng bị từ chối. | Giữ cả hai rejection; không mất lịch sử. |
| PAY-10 | IN-08 đã thanh toán qua kênh khác trước khi gửi P2R. | Chặn/hủy replacement theo quy trình. |
| PAY-11 | Timeout xảy ra sau khi bank đã nhận lệnh nhưng chưa có statement. | Unknown; inquiry trước retry. |
| PAY-12 | Hai người cùng tạo replacement cho một invoice. | Chỉ một replacement active được phép gửi. |
| PAY-13 | Tổng batch không bằng tổng dòng. | Không cho approve/send. |
| PAY-14 | Người lập tự duyệt payment. | Chặn theo maker-checker/SoD. |
| PAY-15 | Statement line đã import được gửi lại. | Deduplicate; không ghi công nợ hoặc tiền hai lần. |

## 20. Điều kiện nghiệm thu

Quy trình gửi bù và nhận phản hồi chỉ sẵn sàng khi:
- Có định danh duy nhất cho batch, instruction và event.
- Phân biệt được ACK, accepted, rejected, unknown và settled/reconciled.
- Timeout không kích hoạt gửi lệnh mới tự động khi chưa inquiry.
- Replacement có mã mới, original reference và invoice reference đúng.
- Lệnh gốc và phản hồi rejection được giữ nguyên.
- Một hóa đơn không có nhiều payment đang active vượt số dư được phép.
- Callback/statement duplicate không tạo tác động nghiệp vụ lần hai.
- Maker-checker, role, quyền và kiểm soát thay đổi beneficiary hoạt động.
- AP, payment instruction và bank statement đối chiếu được từng dòng.
- Có runbook, exception owner, audit, dashboard và hỗ trợ ngân hàng.
- SIT/UAT bao phủ timeout, rejection, duplicate, out-of-order event và recovery.

## 21. Dashboard và vận hành sau go-live

Dashboard nên theo dõi:
- Batch đã gửi, ACK, pending và kết quả từng dòng.
- Payment instruction ở trạng thái Unknown/Pending inquiry.
- Dòng bị từ chối theo rejection code.
- Replacement đang chờ duyệt, đã gửi và đã thanh toán.
- Duplicate callback/statement notification.
- Statement line chưa match hoặc match nhiều lệnh.
- Hóa đơn đã thanh toán nhưng vẫn còn open, hoặc hóa đơn bị tất toán trùng.
- Tổng tiền lệnh, tổng tiền sao kê và chênh lệch.
- Retry count, inquiry aging, exception aging và owner.
- Lệnh có thay đổi beneficiary hoặc override.

Runbook phải xác định Treasury, AP, Bank Integration Support và người phê duyệt. Khi không rõ ngân hàng đã xử lý hay chưa, không để người vận hành tự tạo một lệnh mới để thử. Phải có inquiry, đối chiếu và quyết định được lưu.

## 22. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách phòng ngừa |
|---|---|---|
| Xem ACK là bằng chứng đã chuyển tiền | Tất toán AP quá sớm. | Phân biệt file received với settlement. |
| Gửi lại cả batch khi chỉ một dòng bị trả | Thanh toán trùng dòng đã thành công. | Xử lý theo instruction ID. |
| Timeout bị coi là rejection | Tạo payment thứ hai. | Unknown + status inquiry. |
| Sửa đè lệnh đã gửi | Mất bằng chứng payload ngân hàng nhận. | Giữ original và tạo replacement version. |
| Replacement không tham chiếu lệnh gốc | Không truy vết được chuỗi xử lý. | Parent/original instruction reference bắt buộc. |
| Tạo hóa đơn mới khi gửi bù | Nhân đôi công nợ. | Giữ invoice reference gốc. |
| Callback lặp tạo journal thứ hai | Sai tiền và sai công nợ. | Inbound idempotency và unique event ledger. |
| Chỉ dùng amount/date để deduplicate | Có thể gộp nhầm hai giao dịch thật. | Ưu tiên bank event/transaction reference. |
| Đổi beneficiary mà bỏ xác minh | Rủi ro chuyển sai người thụ hưởng. | Maker-checker và verification độc lập. |
| Không đối chiếu sao kê | Trạng thái ERP không phản ánh tiền thực tế. | Reconcile theo statement line. |
| Retry khi replacement đang active | Hai lệnh cùng trả một nghĩa vụ. | Kiểm tra active instruction và remaining payable. |
| Xóa rejection history sau khi gửi bù | Mất audit và khó giải thích. | Giữ nguyên lịch sử P2 và liên kết P2R. |

## 23. Checklist triển khai và nghiệm thu

- [ ] Batch ID, instruction ID và invoice reference được định nghĩa.
- [ ] Replacement instruction có ID mới và original instruction reference.
- [ ] ACK, accepted, rejected, unknown và settled được phân biệt.
- [ ] Có status inquiry cho timeout/mất phản hồi.
- [ ] Không resend lệnh khi chưa xác định trạng thái ngân hàng.
- [ ] Dòng bị từ chối được sửa, duyệt và gửi bù riêng.
- [ ] Không tạo invoice/AP obligation mới khi replacement.
- [ ] Chỉ có một replacement active cho phần nghĩa vụ đang xử lý.
- [ ] Outbound idempotency được kiểm tra.
- [ ] Inbound event/statement idempotency được kiểm tra.
- [ ] Duplicate callback không tạo payment posting hoặc journal lần hai.
- [ ] Callback mới nhưng trạng thái mâu thuẫn được đưa vào exception.
- [ ] Sao kê được đối chiếu theo account, reference, amount, currency và value date.
- [ ] AP được tất toán đúng một lần.
- [ ] Maker-checker và quyền beneficiary được kiểm soát.
- [ ] Run log, raw response, rejection, replacement và statement evidence được lưu.
- [ ] Dashboard, runbook, owner và escalation sẵn sàng.
- [ ] SIT/UAT bao phủ timeout, rejection, resend, duplicate và recovery.

**Kết luận:** gửi bù an toàn cần giữ nguyên lệnh gốc, tạo lệnh thay thế có mã riêng và tham chiếu đến lệnh bị từ chối. Timeout phải được tra cứu trước khi retry; rejection rõ ràng mới đi vào luồng sửa và replacement. Ở chiều nhận, cùng một phản hồi hoặc dòng sao kê có thể được gửi lại nhưng chỉ được tạo một tác động nghiệp vụ. Khi payment instruction, hóa đơn AP, event ngân hàng và sao kê được liên kết bằng định danh ổn định, doanh nghiệp có thể chứng minh mỗi nghĩa vụ chỉ được thanh toán một lần và mọi lần gửi bù đều truy vết được.
