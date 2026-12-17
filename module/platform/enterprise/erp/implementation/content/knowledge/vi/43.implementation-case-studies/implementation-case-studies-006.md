# Thiết kế interface có retry, chống trùng và kênh xử lý lỗi

## 1. Mục tiêu thiết kế interface tin cậy

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (fit–gap) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Interface kết nối ERP với đối tác và các hệ thống như WMS, CRM, ngân hàng hoặc nền tảng thương mại. Một interface tốt phải xử lý được cả giao dịch bình thường lẫn tình huống timeout, mất phản hồi, gửi lại, xử lý đồng thời, dữ liệu không hợp lệ và hệ thống tạm ngừng.

**Retry** là việc gửi hoặc xử lý lại một yêu cầu khi kết quả trước đó chưa được xác nhận hoặc một lỗi tạm thời đã xảy ra. **Chống trùng (duplicate prevention)** là tập cơ chế bảo đảm cùng một ý định nghiệp vụ không tạo nhiều hiệu ứng nghiệp vụ ngoài mong muốn, dù có nhiều lần truyền, nhiều lần nhận hoặc xử lý đồng thời. **Kênh xử lý lỗi (error-handling channel)** là luồng phân loại, lưu giữ, điều tra, sửa và xử lý lại thông điệp không thể hoàn tất theo luồng bình thường.

Ba khái niệm phải được thiết kế cùng nhau. Retry không có chống trùng có thể tạo đơn hàng, phiếu nhập hoặc thanh toán nhiều lần. Chống trùng chỉ lưu trong bộ nhớ middleware không đủ nếu hệ thống đích đã commit nhưng trung gian mất trạng thái. Kênh lỗi không có owner và quy tắc replay có thể khiến nhân viên vận hành gửi lại một giao dịch đã được ghi nhận.

Mục tiêu của bài:

- Phân biệt business key, message ID, correlation ID và idempotency key.
- Thiết kế khóa nghiệp vụ đủ phân biệt đối tác và ý định giao dịch.
- Xử lý an toàn khi đích đã ghi nhận nhưng phản hồi bị mất.
- Thiết kế retry có giới hạn, backoff, timeout và kiểm tra trạng thái.
- Chống trùng khi gửi lại, nhận đồng thời và phát lại sau restart.
- Phân biệt technical ACK với phản hồi nghiệp vụ.
- Thiết kế error queue, dead-letter, quarantine và quy trình xử lý thủ công.
- Quản lý partial acceptance, phiên bản sự kiện và cập nhật đồng thời.
- Đo hiệu năng, đối soát và bàn giao vận hành.

**Nguyên tắc:** Không suy ra giao dịch thất bại chỉ vì bên gửi timeout. Trước khi retry hoặc replay, phải xác định trạng thái nghiệp vụ ở hệ thống đích bằng khóa có thẩm quyền. Nếu không xác định được, giữ yêu cầu ở trạng thái chờ xác minh và chuyển giao rõ owner; không tạo một giao dịch mới theo phỏng đoán.

## 2. Mô hình giao dịch và các định danh

### 2.1. Phân biệt các loại khóa

Một interface thường cần nhiều định danh cho các mục đích khác nhau:

| Định danh | Mục đích | Đặc điểm |
|---|---|---|
| Business key | Nhận diện một ý định nghiệp vụ ở phạm vi nguồn/đối tác/tổ chức. | Ổn định qua các lần truyền lại cùng yêu cầu. |
| Message ID | Nhận diện một lần truyền cụ thể. | Mỗi lần gửi có thể có ID mới. |
| Correlation ID | Liên kết các bước, lần gửi và phản hồi trong cùng luồng theo dõi. | Duy trì để truy vết đầu-cuối. |
| Idempotency key | Nhận diện một hiệu ứng nghiệp vụ cần chỉ được áp dụng một lần. | Phải ổn định khi retry cùng ý định. |
| Target document ID | Nhận diện chứng từ đã được tạo ở hệ thống đích. | Là bằng chứng quan trọng về kết quả nghiệp vụ. |
| Event/version ID | Nhận diện sự kiện và phiên bản thay đổi. | Dùng để kiểm soát thứ tự và cập nhật. |

Không dùng message ID làm business key nếu mỗi lần retry tạo message ID mới. Khi đó, hai lần truyền cùng một đơn sẽ bị hiểu là hai yêu cầu khác nhau. Cũng không dùng một correlation ID duy nhất thay cho khóa chống trùng nếu nó không biểu diễn đúng phạm vi nghiệp vụ.

### 2.2. Business key phải phân biệt đúng chủ thể

Khóa nghiệp vụ phải bao gồm các chiều cần thiết để nhận diện duy nhất yêu cầu trong hợp đồng tích hợp. Tùy quy trình, khóa có thể gồm:

- Hệ thống nguồn.
- Đối tác/tenant.
- Pháp nhân hoặc tổ chức bán.
- Loại thao tác, ví dụ tạo đơn hay thay đổi đơn.
- Số PO hoặc số tham chiếu nghiệp vụ.
- Phạm vi phiên bản hoặc dòng nghiệp vụ nếu hợp đồng yêu cầu.

Số PO có thể được tái sử dụng bởi các đối tác khác nhau. Vì vậy, chỉ dùng PO number làm khóa có thể khiến dữ liệu của đối tác này bị trả về cho đối tác khác hoặc bị coi nhầm là duplicate.

### 2.3. Payload fingerprint

Ngoài khóa nghiệp vụ, hệ thống nên tạo dấu vân tay nội dung (payload fingerprint) sau khi chuẩn hóa theo hợp đồng:

- Thứ tự dòng được xử lý theo quy tắc rõ ràng.
- Quantity và UOM được chuẩn hóa.
- Mã vật tư và tổ chức được chuẩn hóa.
- Tiền tệ, giá và quy tắc làm tròn được thống nhất.
- Trường không ảnh hưởng nghiệp vụ được xử lý theo quy tắc canonicalization.

Fingerprint giúp phân biệt:

- Cùng business key, cùng nội dung: có thể là retry của cùng yêu cầu.
- Cùng business key, nội dung khác: xung đột hoặc yêu cầu thay đổi, cần quy trình khác.
- Business key khác: yêu cầu nghiệp vụ độc lập, kể cả khi số tham chiếu hiển thị giống nhau.

Không so payload bằng chuỗi JSON thô nếu thứ tự thuộc tính hoặc định dạng có thể khác mà ý nghĩa nghiệp vụ không đổi. Ngược lại, không loại bỏ trường có ảnh hưởng đến giá trị hoặc hiệu lực giao dịch khi chuẩn hóa.

## 3. Semantics của xử lý: at-most-once, at-least-once và effectively-once

### 3.1. At-most-once

At-most-once cố gắng không xử lý một yêu cầu quá một lần, nhưng có thể mất giao dịch nếu hệ thống không retry sau lỗi. Cách này không phù hợp với nhiều luồng ERP cần bảo đảm đơn hàng, hóa đơn hoặc movement không bị mất.

### 3.2. At-least-once

At-least-once bảo đảm tiếp tục gửi/xử lý cho đến khi có xác nhận hoặc hết chính sách retry. Cách này tăng khả năng giao dịch đến đích, nhưng có thể gửi cùng một ý định nhiều lần. Consumer phải có cơ chế deduplication/idempotency.

### 3.3. Effectively-once

Trong hệ thống phân tán, không nên hứa hẹn một lần truyền duy nhất trên toàn bộ mạng. Mục tiêu thực tế thường là **effectively-once business effect**: có thể có nhiều lần truyền, nhưng hệ thống đích chỉ tạo một hiệu ứng nghiệp vụ cho cùng một idempotency key/business key hợp lệ.

Điều này cần:

- Khóa ổn định qua retry.
- Kiểm tra khóa và ghi nhận kết quả có tính nguyên tử tại đích.
- Unique constraint hoặc cơ chế tương đương ở nơi commit nghiệp vụ.
- Tra cứu trạng thái đích khi phản hồi không rõ.
- Lưu target document ID và kết quả cuối.
- Xử lý đồng thời để hai request không cùng vượt qua bước kiểm tra rồi cùng tạo chứng từ.

Không thể đạt effectively-once chỉ bằng cache trong middleware. Nếu SAP đã lưu đơn nhưng iFlow chưa lưu trạng thái, bộ nhớ iFlow không chứng minh được SAP chưa ghi nhận.

## 4. Thiết kế vòng đời yêu cầu

### 4.1. Trạng thái đề xuất

Một yêu cầu có thể đi qua các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| Received | Đã nhận request ở đầu vào. |
| Validating | Đang kiểm tra schema, quyền và dữ liệu. |
| Accepted | Hợp đồng nghiệp vụ cho phép tiếp tục xử lý. |
| Processing | Đang tạo/cập nhật giao dịch ở đích. |
| Committed | Hiệu ứng nghiệp vụ đã được ghi nhận tại đích. |
| Responded | Phản hồi nghiệp vụ đã được tạo/gửi. |
| Rejected | Bị từ chối theo quy tắc nghiệp vụ, có reason code. |
| Pending verification | Không xác định được kết quả; cần tra cứu đích. |
| Retry scheduled | Đã lên lịch retry theo policy. |
| Quarantined | Được giữ riêng để điều tra, không tự động xử lý tiếp. |
| Dead-letter | Đã vượt điều kiện retry hoặc không thể tự xử lý. |
| Reconciled/Closed | Kết quả đã được đối chiếu và đóng. |

Trạng thái transport và trạng thái nghiệp vụ nên được lưu riêng. Ví dụ, một message có thể ở trạng thái transport Delivered nhưng nghiệp vụ vẫn Processing hoặc Rejected.

### 4.2. Không đồng nhất ACK với kết quả nghiệp vụ

| Phản hồi | Điều chứng minh | Điều chưa chứng minh |
|---|---|---|
| HTTP 200/202 hoặc technical ACK | Kênh/API đã nhận hoặc chấp nhận xử lý request theo giao thức. | Đơn hàng đã được tạo hoặc posting đã commit. |
| Message broker ACK | Consumer/broker đã nhận message theo semantics của broker. | Giao dịch ERP đã hoàn tất. |
| Business accepted | Đích chấp nhận yêu cầu nghiệp vụ. | Tất cả bước downstream đã hoàn tất nếu hợp đồng chưa quy định. |
| Business completed/posted | Hiệu ứng nghiệp vụ đã được ghi nhận và có target reference. | Các hệ thống khác đã đồng bộ xong nếu chưa có reconciliation. |

Hợp đồng interface phải quy định phản hồi nào là technical receipt, phản hồi nào là business acceptance và phản hồi nào là completion. Đội vận hành cần biết trạng thái nào cho phép bên gửi dừng retry.

### 4.3. Lưu kết quả cuối tại nơi có thẩm quyền

Khi tạo giao dịch thành công, hệ thống đích hoặc thành phần có tính nhất quán với transaction phải lưu:

- Business key/idempotency key.
- Payload fingerprint hoặc version đã xử lý.
- Target document ID.
- Kết quả nghiệp vụ và thời điểm commit.
- Correlation ID và message ID liên quan.
- Trạng thái trả kết quả.

Nếu lần gửi sau có cùng khóa và cùng nội dung, trả lại kết quả đã lưu cùng target document ID; không tạo chứng từ mới.

## 5. Thiết kế idempotency và chống trùng

### 5.1. Kiểm tra trước khi tạo

Luồng xử lý điển hình:

1. Nhận request và xác thực đối tác.
2. Tính business key/idempotency key.
3. Chuẩn hóa payload và tính fingerprint.
4. Tra cứu trạng thái khóa tại nơi có thẩm quyền.
5. Nếu đã hoàn tất với cùng fingerprint, trả lại kết quả trước.
6. Nếu đang xử lý, trả trạng thái đang chờ hoặc cho phép query.
7. Nếu cùng khóa nhưng fingerprint khác, trả conflict hoặc chuyển quy trình change.
8. Nếu chưa tồn tại, giành quyền xử lý khóa một cách nguyên tử.
9. Validate và tạo giao dịch đích.
10. Commit giao dịch cùng trạng thái idempotency hoặc cơ chế bảo đảm nhất quán tương đương.
11. Lưu target document ID và tạo business response.

### 5.2. Chống race condition

Hai request đồng thời có thể cùng kiểm tra “chưa tồn tại” rồi cùng tạo chứng từ. Vì vậy, kiểm tra và chiếm khóa phải có tính nguyên tử. Có thể dùng unique constraint, lock có thời hạn và fencing/version, hoặc cơ chế idempotency native của hệ thống đích.

Nếu request thứ hai không giành được khóa:

- Chờ kết quả của request thứ nhất trong giới hạn.
- Hoặc trả trạng thái pending kèm correlation reference.
- Hoặc query kết quả theo business key.

Không tự chuyển request thứ hai thành giao dịch mới.

### 5.3. Cùng khóa nhưng payload khác

Cùng business key không có nghĩa mọi payload đều là duplicate hợp lệ. Nếu payload fingerprint khác:

- Không ghi đè đơn đã tạo.
- Trả conflict hoặc mã lỗi theo contract.
- Chỉ cho phép thay đổi qua nghiệp vụ change/amendment có thẩm quyền.
- Ghi version, người yêu cầu và lịch sử.

Điều này ngăn một lần retry vô tình biến thành cập nhật đơn.

### 5.4. Phạm vi lưu idempotency key

Chính sách lưu khóa phải dài hơn khoảng thời gian có thể retry, gửi lại, phục hồi và đối soát. Cần xem:

- SLA retry của đối tác.
- Độ trễ batch hoặc outage tối đa.
- Lịch replay sau DR.
- Thời gian lưu audit và chứng từ.
- Quy tắc xử lý yêu cầu đến muộn.

Nếu khóa hết hạn, không mặc định yêu cầu mới. Tra cứu target document theo business key và lịch sử nghiệp vụ trước khi tạo lại. Việc xóa khóa tạm trong middleware không được phép xóa bằng chứng ở hệ thống đích.

## 6. Retry policy

### 6.1. Phân biệt lỗi retry được và không được

| Loại lỗi | Ví dụ | Hành động |
|---|---|---|
| Transient technical | Network reset, gateway 503, broker tạm ngừng. | Retry có giới hạn sau khi kiểm tra trạng thái. |
| Timeout/unknown outcome | Không nhận response sau khi gửi; đích có thể đã commit. | Query trạng thái đích trước retry. |
| Throttling | HTTP 429 hoặc vượt giới hạn tốc độ. | Tôn trọng Retry-After/backoff và rate limit. |
| Validation/business rejection | Thiếu master data, PO không hợp lệ, thiếu trường bắt buộc. | Không retry tự động nếu dữ liệu chưa sửa. |
| Authentication/authorization | Token hết hạn, credential sai, quyền bị thu hồi. | Sửa xác thực/quyền theo quy trình; không lặp vô hạn. |
| Schema/contract mismatch | Version không tương thích, sai kiểu dữ liệu. | Quarantine và phối hợp owner hợp đồng. |
| Permanent target error | Đối tượng bị khóa, kỳ đóng, trạng thái không cho phép. | Trả reason code và chờ quyết định nghiệp vụ. |

Không retry mọi lỗi với cùng một chính sách. Retry lỗi validation sẽ tạo tải và log nhiễu mà không giải quyết nguyên nhân.

### 6.2. Exponential backoff và jitter

Một chính sách phổ biến là tăng khoảng chờ theo số lần retry:

\[
d_n=\min(d_{\max},d_0\times 2^n)+jitter
\]

Trong đó:

- \(d_0\): thời gian chờ ban đầu.
- \(n\): số lần retry.
- \(d_{\max}\): thời gian chờ tối đa.
- jitter: độ lệch ngẫu nhiên để tránh nhiều client retry cùng lúc.

Giá trị cụ thể phải theo SLA, timeout và năng lực hệ thống. Không áp dụng cùng một lịch cho mọi interface.

### 6.3. Giới hạn retry và tổng thời gian

Policy cần xác định:

- Số lần retry tối đa.
- Thời gian tối đa một request.
- Tổng thời gian được phép retry.
- Backoff và jitter.
- Điều kiện dừng.
- Khi nào chuyển sang pending verification hoặc dead-letter.
- Người/đội nhận cảnh báo.

Khi hết retry, không xóa yêu cầu. Chuyển sang trạng thái cần xử lý, lưu đầy đủ khóa, payload reference, lỗi và lịch sử.

### 6.4. Timeout và unknown outcome

Timeout chỉ cho biết bên gửi không nhận được phản hồi trong thời hạn. Nó không cho biết đích đã commit hay chưa. Xử lý:

1. Giữ nguyên business key và idempotency key.
2. Tra target theo khóa nghiệp vụ.
3. Nếu tìm thấy chứng từ đã commit, liên kết kết quả và trả response.
4. Nếu target xác nhận chưa commit, retry theo policy.
5. Nếu không thể xác định, đưa vào pending verification.

Không tạo key mới để “thử lại cho chắc”. Cũng không chỉ dựa vào bộ nhớ khóa tạm ở iFlow hoặc gateway.

## 7. Kênh xử lý lỗi: retry, quarantine và dead-letter

### 7.1. Các tầng xử lý

- **Automatic retry:** lỗi tạm thời, có thể phục hồi tự động.
- **Pending verification:** kết quả không rõ, cần truy vấn hệ thống đích.
- **Quarantine:** message được giữ riêng vì lỗi dữ liệu, schema hoặc rủi ro.
- **Dead-letter queue (DLQ):** message vượt retry hoặc không còn được consumer xử lý bình thường.
- **Manual work queue:** danh sách tác vụ cần người có thẩm quyền điều tra và quyết định.

Không nên đưa mọi lỗi vào một queue chung. Phân loại theo nguyên nhân và mức độ để tránh một lỗi dữ liệu chặn toàn bộ luồng hoặc một message chưa rõ kết quả bị replay nhầm.

### 7.2. Thông tin cần lưu cho message lỗi

- Message ID và correlation ID.
- Business key/idempotency key.
- Đối tác và hệ thống nguồn.
- Payload reference hoặc bản payload đã bảo vệ.
- Fingerprint và schema version.
- Thời điểm nhận, xử lý và retry.
- Số lần thử và lỗi cuối.
- Target lookup result.
- Trạng thái commit/unknown.
- Reason code và nhóm lỗi.
- Owner, người xử lý và hạn.
- Quyết định hold/replay/correct/reject.

Không ghi payload nhạy cảm hoặc credential trực tiếp vào log. Dùng reference đến kho lưu trữ được phân quyền và tuân thủ retention.

### 7.3. Quy trình xử lý thủ công

1. Nhận cảnh báo và tạo ticket.
2. Xác minh message, business key, đối tác và phạm vi.
3. Tra trạng thái tại hệ thống đích.
4. Phân loại lỗi kỹ thuật, dữ liệu, nghiệp vụ hoặc hợp đồng.
5. Chọn sửa dữ liệu, chờ, reject, replay hoặc correction.
6. Xin phê duyệt theo loại giao dịch.
7. Thực hiện một hành động duy nhất có kiểm soát.
8. Đối chiếu kết quả với source/target.
9. Cập nhật trạng thái queue và ticket.
10. Lưu người thực hiện, người kiểm tra và bằng chứng.

Không cho phép cả tác vụ nền lẫn nhân viên xử lý cùng một message đồng thời. Cần ownership/lease hoặc cơ chế khóa để tránh double handling.

### 7.4. Replay an toàn

Trước replay:

- Xác nhận đích chưa có hiệu ứng nghiệp vụ hoặc replay chỉ trả lại kết quả cũ.
- Giữ business key/idempotency key gốc.
- Xác nhận payload và version.
- Kiểm tra dependency/master data đã được sửa.
- Xác định phạm vi một message hay một phần dòng.
- Có approval nếu giao dịch tài chính/tồn kho/đơn hàng yêu cầu.
- Ghi run ID và người thực hiện.

Sau replay, đối chiếu target document, số dòng, quantity, amount và trạng thái. Replay cùng mã bổ sung không được tạo dòng thứ ba nếu hợp đồng chỉ cho phép một lần bổ sung.

## 8. Phản hồi đối tác và hợp đồng API

### 8.1. Phân biệt biên nhận và kết quả

Hợp đồng nên quy định:

- Technical ACK: xác nhận message/file đã đến.
- Business response: kết quả chấp nhận/từ chối theo nghiệp vụ.
- Completion reference: số chứng từ đích hoặc trạng thái hoàn tất.
- Error response: reason code, dòng lỗi và hành động cần thiết.

Mỗi response cần gắn đúng message ID, correlation ID, business key và đối tác. Không trả số chứng từ của đối tác A cho đối tác B chỉ vì cả hai dùng cùng PO number.

### 8.2. Response khi duplicate hợp lệ

Khi cùng đối tác gửi lại cùng business key và cùng payload:

- Không tạo chứng từ mới.
- Trả lại cùng target document ID đã tạo.
- Ghi nhận message ID mới như một lần truyền khác.
- Liên kết correlation/history để truy vết.
- Bảo đảm kết quả trả về đúng endpoint/hồ sơ đối tác đã xác minh.

### 8.3. Response khi conflict

Nếu cùng business key nhưng payload thay đổi:

- Trả conflict hoặc mã lỗi theo contract.
- Không sửa chứng từ đã tạo.
- Hướng dẫn đối tác dùng quy trình change/amendment.
- Lưu payload fingerprint trước/sau và reason code.

### 8.4. Bảo mật kênh trả kết quả

Đường trả kết quả phải khớp hồ sơ đối tác đã xác minh. Kiểm tra:

- Partner identity/tenant.
- Endpoint/callback đã đăng ký.
- Chứng thư hoặc cơ chế xác thực.
- Quyền truy cập response.
- Không lộ dữ liệu của đối tác khác.
- Audit log cho thay đổi endpoint và credential.

Không chọn callback chỉ từ dữ liệu không tin cậy trong payload nếu chưa xác thực với hồ sơ đối tác.

## 9. Xử lý nguyên đơn và chấp nhận một phần

### 9.1. Nguyên đơn (all-or-nothing)

Với hợp đồng nguyên đơn:

- Validate tất cả dòng và điều kiện trước khi tạo chứng từ.
- Nếu một dòng không hợp lệ, không tạo đơn.
- Trả lỗi có chỉ rõ dòng và nguyên nhân.
- Đối tác sửa dữ liệu và gửi lại theo quy tắc contract.

Điều này tránh trạng thái nửa đơn khi hệ thống nghiệp vụ không hỗ trợ bổ sung an toàn.

### 9.2. Chấp nhận từng dòng (partial acceptance)

Chỉ dùng khi giao diện và quy trình đích hỗ trợ:

- Tạo một chứng từ cha có định danh ổn định.
- Ghi trạng thái từng dòng accepted/rejected.
- Có target reference cho dòng đã nhận.
- Cho phép bổ sung riêng dòng bị từ chối.
- Chống trùng cho từng line-level request.
- Đối soát tổng cuối và lịch sử thay đổi.

Không giả định mọi ERP API có thể append line vào chứng từ đã tạo. Nếu không hỗ trợ, áp dụng nguyên đơn hoặc quy trình sửa được phê duyệt.

### 9.3. Phản hồi partial acceptance

Phản hồi cần nêu:

- Số đơn đích.
- Dòng được chấp nhận và giá trị.
- Dòng bị từ chối và reason code.
- Trạng thái toàn đơn.
- Cách gửi bổ sung/sửa.
- Idempotency key cho thao tác bổ sung.

Đối tác không nên phải suy ra dòng nào đã tạo chỉ từ tổng tiền hoặc ACK kỹ thuật.

## 10. Thứ tự sự kiện và cập nhật đồng thời

### 10.1. Event ordering

Sự kiện có thể đến sai thứ tự do retry, queue partition hoặc network delay. Cần có:

- Aggregate/business key.
- Event ID.
- Version/sequence number.
- Event timestamp và thời điểm nhận.
- Quy tắc stale event.
- Cách xử lý gap/missing version.
- Quy trình giữ chờ hoặc đọc lại trạng thái gốc.

Không dùng timestamp của máy gửi làm thứ tự duy nhất nếu đồng hồ giữa các hệ thống không đồng bộ. Version do hệ thống có thẩm quyền cấp thường phù hợp hơn để kiểm soát cập nhật.

### 10.2. Chặn cập nhật lùi phiên bản

Nếu version 2 đến trước version 1:

- Xác định version 2 có được phê duyệt hợp lệ không.
- Đọc trạng thái hiện hành ở đích.
- Chỉ áp dụng version mới nếu điều kiện phiên bản đạt.
- Giữ version cũ đến muộn ở trạng thái stale/rejected hoặc chờ theo contract.
- Không để version cũ ghi đè trạng thái mới.

Nếu không thể xác định version, giữ chờ và chuyển owner; không tự đoán thứ tự.

### 10.3. Optimistic concurrency

Với thao tác sửa đơn, có thể dùng version/ETag và điều kiện If-Match:

1. Client đọc bản ghi cùng version hiện tại.
2. Client gửi thay đổi kèm version đã đọc.
3. Server chỉ cập nhật nếu version vẫn là phiên bản hiện tại.
4. Nếu version đã đổi, trả conflict/stale version.
5. Client đọc lại bản mới và để người dùng quyết định thay đổi lại.

Không tự gửi lại thay đổi cũ bằng version mới vì có thể ghi đè thay đổi của người khác.

### 10.4. Kiểm soát quyền

Concurrency control không thay thế authorization. Người có quyền đọc không được phép sửa chỉ vì gửi được ETag hợp lệ. Kiểm tra role/permission trước khi áp dụng cập nhật và ghi audit theo người dùng, đối tượng, version trước/sau.

## 11. Tính nhất quán dữ liệu và transaction boundary

### 11.1. Commit và lưu kết quả

Thiết kế cần tránh trường hợp chứng từ đã commit nhưng idempotency record không được lưu, hoặc ngược lại. Nếu hệ thống hỗ trợ, ghi transaction nghiệp vụ và trạng thái chống trùng trong cùng transaction boundary. Nếu không, dùng mẫu thiết kế như transactional outbox/inbox, reconciliation và tra cứu target có thẩm quyền.

### 11.2. Outbox/inbox pattern

- **Outbox:** hệ thống nguồn ghi sự kiện cần gửi cùng transaction với thay đổi nghiệp vụ, sau đó publisher gửi đi.
- **Inbox:** consumer lưu message/event đã xử lý theo khóa duy nhất cùng kết quả hoặc transaction nghiệp vụ.

Pattern này giảm rủi ro mất sự kiện giữa commit nghiệp vụ và gửi message. Tuy nhiên, vẫn cần idempotency ở consumer và quản lý retry, backlog, schema version.

### 11.3. Saga/compensation

Với quy trình nhiều hệ thống không có distributed transaction, có thể dùng saga và hành động bù (compensation). Hành động bù không phải xóa lịch sử; cần chứng từ đảo hoặc thao tác nghiệp vụ tương ứng, có liên kết với giao dịch gốc.

Ví dụ, nếu tạo đơn ERP thành công nhưng bước downstream thất bại, hệ thống phải quyết định chờ retry downstream, giữ đơn ở trạng thái pending hay thực hiện cancellation theo quy trình được phê duyệt. Không tự xóa đơn để giả lập rollback.

## 12. Quan sát, log và đối soát

### 12.1. Log cần có

- Timestamp và timezone.
- Partner/source/target.
- Message ID, correlation ID và business key.
- Payload fingerprint/schema version.
- Attempt number và retry reason.
- Technical ACK/business response.
- Target document ID.
- Processing status và reason code.
- Latency từng bước.
- Error queue/DLQ reference.
- Người xử lý thủ công và approval/change ID.

Không ghi secret, token hoặc dữ liệu nhạy cảm không cần thiết. Log phải đủ để truy vết nhưng tuân thủ phân loại dữ liệu và retention.

### 12.2. Metrics

Theo dõi:

- Requests received/success/rejected.
- Duplicate detected và duplicate prevented.
- Retry count theo loại lỗi.
- Unknown outcome/pending verification count.
- Queue depth và oldest message age.
- DLQ/quarantine volume.
- Business completion latency.
- p50/p95/p99 latency.
- Throughput và drain time.
- Manual replay/correction count.
- Duplicate business effect sau xử lý.

Không báo cáo tỷ lệ success chỉ dựa trên HTTP response. Cần đo kết quả nghiệp vụ và số yêu cầu chưa rõ kết quả.

### 12.3. Reconciliation

Đối chiếu:

- Số lượt gửi.
- Số business key duy nhất.
- Số chứng từ đích.
- Số dòng chứng từ.
- Quantity và amount.
- Accepted/rejected/pending/duplicate.
- Message ID và target document ID.

Tổng amount khớp chưa chứng minh đúng đối tác hoặc đúng dòng. Cần đối chiếu theo business key, partner, target ID và line.

## 13. Bảo mật, quyền và bảo vệ dữ liệu

### 13.1. Xác thực đối tác

Mỗi đối tác phải được nhận diện qua cơ chế tin cậy như client identity, certificate hoặc credential được quản lý. Không lấy partner identity chỉ từ trường văn bản do caller tự khai báo nếu không có xác minh.

### 13.2. Phân quyền

- Partner chỉ được tạo/tra cứu yêu cầu thuộc phạm vi của mình.
- Response chỉ được gửi đến endpoint đã xác minh.
- Nhân viên xử lý lỗi chỉ có quyền cần thiết.
- Replay/correction giao dịch nhạy cảm cần phê duyệt phù hợp.
- Tài khoản kỹ thuật được quản lý qua vault/secret manager.
- Thao tác đặc quyền phải có audit.

### 13.3. Bảo vệ payload và log

- Mask dữ liệu cá nhân/tài chính khi log.
- Mã hóa dữ liệu truyền và lưu theo chính sách.
- Giới hạn quyền xem DLQ/quarantine.
- Có retention và quy trình xóa an toàn.
- Không gửi payload đầy đủ qua email/chat không được phép.
- Lưu checksum/fingerprint nếu cần chứng minh nội dung không đổi.

## 14. Kiểm thử interface có retry và chống trùng

### 14.1. Test case bắt buộc

| Nhóm | Kịch bản | Kết quả mong đợi |
|---|---|---|
| Normal | Gửi request hợp lệ lần đầu. | Một hiệu ứng nghiệp vụ, một target reference. |
| Retry after lost ACK | Đích commit nhưng response mất; gửi lại cùng khóa. | Trả lại cùng target ID, không tạo thêm. |
| Same key, same payload | Gửi lại nội dung giống hệt. | Deduplicate và trả kết quả đã lưu. |
| Same key, changed payload | Cùng khóa nhưng thay quantity/line. | Conflict hoặc quy trình change; không ghi đè. |
| Different partner, same PO | Hai đối tác dùng cùng số PO. | Hai giao dịch độc lập, response đúng đối tác. |
| Concurrent create | Hai request cùng khóa đến đồng thời. | Chỉ một request tạo; request kia chờ/query. |
| Key expiry | Xóa khóa tạm trong mô phỏng rồi gửi lại. | Tra cứu target, không tạo trùng. |
| Partial acceptance | Một dòng accepted, dòng khác rejected. | Response chi tiết; bổ sung chỉ dòng được phép. |
| Event out of order | Version mới đến trước version cũ. | Không rollback trạng thái về version cũ. |
| DLQ/replay | Message lỗi được sửa và replay. | Một hiệu ứng, có approval và reconciliation. |
| Load | Tải đồng thời và duplicate mix. | Đạt SLA đo được, không duplicate business effect. |

### 14.2. Kiểm thử trạng thái trước và sau

Với mỗi yêu cầu:

- Ghi trạng thái đối tượng trước khi gửi.
- Gửi request và lưu response.
- Đọc lại trạng thái ở đích bằng khóa có thẩm quyền.
- So số chứng từ, số dòng, quantity, amount và version.
- Gửi lại hoặc tạo tranh chấp theo test case.
- Đọc lại trạng thái sau mỗi lần.

Không kết luận chỉ từ response code hoặc log middleware. Cần bằng chứng tại hệ thống đích.

### 14.3. Tiêu chí chấp nhận

- Không tạo duplicate business effect cho cùng idempotency key hợp lệ.
- Hai đối tác khác nhau không bị gộp nhầm.
- Cùng khóa nhưng payload khác được xử lý như conflict.
- Unknown outcome được giữ để xác minh, không tạo mới.
- Retry có giới hạn và không tạo retry storm.
- Lỗi nghiệp vụ có reason code và kênh xử lý.
- Replay có kiểm soát và đối soát.
- Event version cũ không ghi đè version mới.
- Quyền đọc/sửa được kiểm tra riêng.
- Hiệu năng đạt mục tiêu khi có số đo thực tế.

## 15. Tình huống thực hành PO-4711: đối tác gửi lại đơn sau khi mất phản hồi

### 15.1. Hợp đồng giả lập

Môi trường mô phỏng, giờ Việt Nam ngày **18/06/2026**. Đối tác A gửi đơn mua tới công ty bán VN01; ở phía SAP, kết quả là đơn bán. Khóa yêu cầu gồm:

- Hệ thống nguồn: EXT.
- Đối tác.
- Tổ chức bán: VN01.
- Loại thao tác: tạo.
- Số PO.

Mã thông điệp phân biệt từng lượt truyền. Correlation ID dùng theo dõi luồng: A dùng COR-A, B dùng COR-B. Dòng hàng:

| Dòng | Vật tư | Số lượng | Đơn giá | Thành tiền |
|---|---|---:|---:|---:|
| 10 | M1 | 3 chiếc | 100.000 VND | 300.000 VND |
| 20 | M2 | 5 chiếc | 80.000 VND | 400.000 VND |
| **Tổng** |  | **8 chiếc** |  | **700.000 VND** |

Không thuế. So nội dung sau khi chuẩn hóa số lượng, đơn vị và thứ tự dòng. Không dùng một mình số PO, mã thông điệp hoặc tổng tiền làm khóa. A mua cho A-01 và B mua cho B-01. Chấp nhận nguyên đơn trong ca chính. Đường trả kết quả phải khớp hồ sơ đối tác đã xác minh.

### 15.2. Diễn biến chính

| Giờ Việt Nam | Sự kiện | Kết quả cần đạt |
|---|---|---|
| 09:00:00 | A gửi MSG-A1 cho PO-4711. | Ghi nhận yêu cầu và khóa nghiệp vụ, COR-A. |
| 09:00:02 | SAP lưu SO-8101 rồi mất phản hồi. | Đích có một đơn; bên gửi timeout, trung gian chưa xác định kết quả. |
| 09:00:10 | A gửi MSG-A2 cùng nội dung. | Tra cứu khóa tại đích, liên kết lại SO-8101 và trả đúng số đơn cho A. |
| 09:00:12 | Thông báo kết quả A1 về muộn. | Giữ một kết quả cuối và lịch sử hai lần truyền, không tạo thêm đơn. |
| 09:01:00 | B gửi MSG-B1 cũng dùng PO-4711 với cùng hai dòng. | Tạo SO-8102 cho B, theo dõi COR-B; B không nhận số đơn của A. |
| 09:02:00 | A gửi MSG-A3 cùng khóa tạo, đổi M2 thành 6 chiếc. | Trả xung đột theo hợp đồng; muốn sửa đơn phải dùng quy trình thay đổi có thẩm quyền. |

Sau A2, A có đúng một đơn, đủ hai dòng, 8 chiếc và 700.000 VND. Sau B1, có hai đơn độc lập, tổng 16 chiếc và 1.400.000 VND. A3 không làm tăng số đơn hay thay đổi số lượng. Nếu không kiểm chứng được trạng thái tại đích, giữ yêu cầu chờ đối chiếu, không mặc định đã thất bại.

### 15.3. Khóa và phản hồi trong ca chính

Khóa nghiệp vụ không được chỉ là PO-4711. Phải có nguồn EXT, partner A hoặc B, tổ chức bán VN01 và thao tác tạo; như vậy A và B có hai yêu cầu độc lập. Mỗi lần truyền có message ID riêng; A1/A2/A3 được liên kết bằng khóa nghiệp vụ và COR-A, B1 bằng COR-B.

Khi A2 đến, hệ thống tra cứu target theo khóa nghiệp vụ:

- Nếu SO-8101 đã commit với cùng nội dung, trả lại SO-8101.
- Không tạo SO mới chỉ vì MSG-A2 có message ID mới.
- Nếu cùng khóa nhưng payload đổi M2 từ 5 thành 6, trả conflict.
- Khi B gửi cùng PO, khóa partner khác nên tạo SO-8102 độc lập.
- Response phải được gửi theo hồ sơ endpoint của A hoặc B đã xác minh.

Thông báo A1 đến muộn không được làm thay đổi kết quả hoặc tạo đơn. Lưu lịch sử cả hai lần truyền và một kết quả nghiệp vụ cuối.

## 16. Các nhánh thử độc lập

Mỗi nhánh dưới đây là một lần diễn tập riêng. **Đặt lại trạng thái trước mỗi nhánh; không cộng kết quả hoặc số liệu của các nhánh vào ca chính hay vào nhau.**

### 16.1. Gửi đồng thời

Hai lần gửi của A tới khi chưa có đơn. Tạo tranh chấp có kiểm soát. Chỉ một lượt được tạo đơn; lượt kia chờ hoặc truy vấn lại. Thử dừng sau khi SAP ghi thành công nhưng trước khi middleware lưu kết quả. Kết luận dựa trên chứng từ đích. Bộ nhớ khóa của riêng iFlow không chứng minh được SAP chưa ghi đơn.

Kiểm tra:

- Cả hai request dùng cùng business key/idempotency key.
- Một request giành được quyền xử lý khóa.
- Request còn lại không tạo chứng từ.
- Sau khi có kết quả, cả hai lần gửi liên kết về cùng target ID.
- Log thể hiện message ID riêng và correlation phù hợp.

### 16.2. Chấp nhận một phần

Chỉ dùng khi giao diện thử hỗ trợ bổ sung dòng vào đơn đã có. Tệp EDI-12 chứa PO-4712 với hai dòng như PO-4711:

- ACK-12 lúc 10:00 chỉ cho biết tệp đã tới.
- ORD-12 lúc 10:02 gắn đơn SO-8201 với dòng 10 được chấp nhận, trị giá 300.000 VND; dòng 20 bị từ chối do thiếu ánh xạ M2.
- Phản hồi phải có số đơn, dòng 10 đã nhận và lỗi dòng 20.
- Lúc 10:10, sửa ánh xạ và gửi bù riêng dòng 20 trị giá 400.000 VND cho SO-8201 bằng thao tác bổ sung.
- Phát lại cùng mã bổ sung không tạo dòng thứ ba.
- Kết quả cuối: một đơn đủ hai dòng, tổng 700.000 VND.

Nếu hợp đồng yêu cầu nguyên đơn thì lần đầu không tạo chứng từ. Không áp dụng partial acceptance khi hệ thống đích hoặc quy trình không hỗ trợ bổ sung an toàn.

### 16.3. Tạm ngừng và xác minh

Thử truy vấn kết quả sau 5, 15 và 30 giây tính từ lúc mất phản hồi. Sau lần thứ ba vẫn chưa xác định thì đưa vào danh sách cần xác minh, giao ca kèm khóa và người phụ trách. Không để tác vụ nền và nhân viên cùng xử lý.

Thử xóa trạng thái tạm trong bộ mô phỏng để kiểm tra việc tra cứu chứng từ đích khi hết hạn lưu khóa. Hệ thống phải tìm được kết quả nghiệp vụ tại đích hoặc tiếp tục giữ pending; không được mặc định tạo mới.

### 16.4. Sự kiện đến sai thứ tự

Bản sửa hợp lệ phiên bản 2 với 6 chiếc M2 đến trước bản tạo phiên bản 1 với 5 chiếc M2. Phiên bản 2 phải được duyệt theo quy trình sửa đơn, độc lập với MSG-A3.

- Đọc trạng thái gốc hoặc giữ chờ theo hợp đồng.
- Thử dừng sau khi API mô phỏng đã cập nhật nhưng trước khi xác nhận thông điệp.
- Phát lại phiên bản 2 không được lặp tác động.
- Gửi phiên bản 1 muộn không được làm lùi trạng thái.

Phân biệt event version với message ID. Một message đến muộn không có quyền ghi đè phiên bản mới hơn.

### 16.5. Kiểm thử tải

Phát **1.000 yêu cầu tạo có khóa khác nhau**, sau đó gửi lặp **100 yêu cầu** trong số đó bằng mã mới. Mỗi đơn dùng cùng hai dòng mẫu. Mục tiêu mô phỏng:

| Chỉ tiêu | Kết quả mong đợi |
|---|---:|
| Tổng lượt gửi | 1.100 |
| Đơn được tạo | 1.000 |
| Dòng đơn | 2.000 |
| Tổng giá trị | 700.000.000 VND |
| Tốc độ gửi mục tiêu | 20 lượt/giây |
| p95 từ lúc nhận đến kết quả nghiệp vụ | Không quá 3 giây |
| Thời gian hết tồn sau khi dừng gửi | Không quá 120 giây |

Đo từ lúc nhận đến kết quả nghiệp vụ, không chỉ đo thời gian HTTP ACK. Báo riêng lỗi và yêu cầu chưa rõ kết quả. Không ghi là đã đạt nếu chưa có số đo thực tế. 100 lần gửi lặp không làm tăng số đơn hoặc số dòng; 1.000 đơn độc lập mới là số hiệu ứng nghiệp vụ kỳ vọng.

### 16.6. Hóa đơn mua vào – luồng độc lập

Trong luồng độc lập, nhà cung cấp C gửi INV-C trước phiếu nhận GR-C của đơn mua PO-C. Theo quy tắc bài tập, chờ nhận đủ **4 chiếc × 50.000 VND/chiếc** rồi mới xét ghi nhận.

Khi GR-C đến:

- Kiểm tra đơn PO-C, số lượng, giá và tham chiếu.
- Chỉ ghi nhận hóa đơn sau khi điều kiện nhận đủ 4 chiếc được đáp ứng.
- Gửi lặp INV-C chỉ tạo một khoản phải trả **200.000 VND**.
- Không liên kết hóa đơn này với SO-8101; đây là luồng mua vào độc lập với đơn bán trong ca chính.

## 17. Hai người sửa cùng một đơn

### 17.1. Bối cảnh và trạng thái ban đầu

Dùng bản sao SO-8101 của A sau MSG-A2, tách khỏi yêu cầu tạo MSG-A3. Theo hợp đồng thử, hai người SUA-1 và SUA-2 được phép sửa đơn của A. Tài khoản XEM chỉ được đọc. Mỗi lần sửa phải kèm phiên bản đã đọc, ví dụ ETag qua If-Match khi giao diện hỗ trợ.

### 17.2. Diễn biến

| Lúc | Thao tác | Trạng thái tại đích |
|---|---|---|
| 11:00 | Hai người cùng đọc V1. | 3 M1, 5 M2, tổng 700.000 VND. |
| 11:01 | SUA-1 ghi 6 M2 với V1, mạng mất phản hồi sau khi lưu. | V2, 3 M1, 6 M2, tổng 780.000 VND. |
| 11:02 | SUA-2 gửi 4 M2 với V1. | Từ chối phiên bản cũ, giữ V2 và 780.000 VND. |
| 11:03 | SUA-1 tra cứu lại, SUA-2 tải bản mới và bỏ thay đổi cũ. | Một đơn, một lần sửa thành công. |
| 11:04 | XEM thử sửa bằng V2 hợp lệ. | Từ chối vì thiếu quyền, dữ liệu giữ nguyên. |

### 17.3. Bằng chứng cần kiểm tra

- Lịch sử theo người sửa, khóa đơn và version trước/sau.
- Response của SUA-1 khi mất phản hồi và kết quả đọc lại.
- SUA-2 nhận lỗi stale version, không ghi đè V2.
- SUA-2 đọc bản mới và tự quyết định thay đổi; không tự gửi lại payload cũ với version mới.
- XEM bị từ chối dù có version hợp lệ vì không có quyền sửa.
- Ở bài kiểm thử RAP, kiểm tra trạng thái đối tượng trước và sau mỗi yêu cầu.

Phân biệt lỗi quyền, xung đột phiên bản và phản hồi bị mất. Trong dự án ứng dụng, lưu phản hồi API, bằng chứng đọc lại và cách giao diện hiển thị thông báo cho người dùng.

## 18. Quy trình triển khai và vận hành

### 18.1. Trước khi đưa interface vào production

- Chốt contract, business key và quy tắc canonicalization.
- Chọn nơi lưu idempotency state có thẩm quyền.
- Thiết kế transaction boundary và unique constraint.
- Quy định technical ACK/business response.
- Thiết kế retry, timeout, backoff, jitter và retry limit.
- Xác định pending verification, quarantine và DLQ.
- Định nghĩa replay, correction và approval.
- Thiết lập dashboard, alert và reconciliation.
- Kiểm thử concurrency, lost ACK, key expiry, event ordering và load.
- Xác nhận bảo mật partner, callback và secret.
- Bàn giao runbook và người trực.

### 18.2. Khi xảy ra sự cố

1. Ghi incident ID, message ID, correlation ID và business key.
2. Xác định đối tác, hệ thống, thời điểm và phạm vi.
3. Phân loại lỗi transient, unknown outcome hay business rejection.
4. Tra trạng thái đích trước retry.
5. Nếu không rõ, chuyển pending verification.
6. Nếu dữ liệu lỗi, quarantine và giao owner.
7. Nếu replay, dùng khóa gốc và approval phù hợp.
8. Đối chiếu số chứng từ, dòng, quantity, amount và trạng thái.
9. Thông báo đối tác đúng endpoint đã xác minh.
10. Lưu bằng chứng và đóng incident khi kết quả được xác nhận.

### 18.3. RACI tham chiếu

| Hoạt động | Business owner | Integration team | ERP/application team | Operations | Security |
|---|---|---|---|---|---|
| Định nghĩa business key/contract | A | R | C | I | C |
| Xây retry/idempotency | C | R | R | C | C |
| Xác minh target document | A/C | R | R | C | I |
| Quản lý DLQ/replay | C | R | C | A/R | I |
| Phê duyệt correction nghiệp vụ | A | C | R/C | I | C |
| Quản lý credential/callback | I | R/C | C | C | A/R |
| Reconciliation và sign-off | A/R | C | C | C | I |

Điều chỉnh RACI theo mô hình doanh nghiệp. Mỗi giao dịch nhạy cảm cần đúng người phê duyệt; đội tích hợp không tự quyết định thay đổi đơn hàng, hóa đơn hoặc thanh toán.

### 18.4. KPI vận hành interface

| KPI | Ý nghĩa |
|---|---|
| Business completion rate | Tỷ lệ request có kết quả nghiệp vụ cuối. |
| Duplicate prevented | Số lần gửi lặp được nhận diện mà không tạo hiệu ứng thứ hai. |
| Duplicate business effect | Số hiệu ứng nghiệp vụ bị tạo trùng. |
| Unknown outcome count/age | Số và tuổi yêu cầu chưa xác định kết quả. |
| Retry rate by reason | Tỷ lệ retry theo nguyên nhân. |
| DLQ/quarantine volume | Tồn đọng cần xử lý thủ công. |
| p95/p99 business latency | Độ trễ đến kết quả nghiệp vụ. |
| Throughput | Số lượt xử lý trong một đơn vị thời gian. |
| Drain time | Thời gian hết backlog sau khi dừng gửi. |
| Reconciliation match rate | Tỷ lệ source-target khớp theo khóa và nội dung. |

Không chỉ tối ưu retry count thấp. Retry thấp nhưng mất giao dịch là không đạt; retry cao nhưng chống trùng tốt vẫn có thể gây quá tải. Đánh giá đồng thời độ tin cậy, hiệu năng và backlog.

## 19. Checklist thiết kế và nghiệm thu

### 19.1. Khóa và chống trùng

- [ ] Business key phân biệt source, partner, tổ chức và thao tác.
- [ ] Message ID riêng cho từng lần truyền.
- [ ] Correlation ID liên kết toàn luồng.
- [ ] Idempotency key ổn định qua retry.
- [ ] Payload fingerprint phân biệt cùng nội dung và nội dung thay đổi.
- [ ] Kiểm tra/chiếm khóa có tính nguyên tử.
- [ ] Target document ID và kết quả được lưu.
- [ ] Có cách tra target khi key tạm hết hạn.

### 19.2. Retry và error channel

- [ ] Phân loại lỗi retryable/non-retryable.
- [ ] Có timeout, backoff, jitter và giới hạn.
- [ ] Unknown outcome chuyển pending verification.
- [ ] Có quarantine/DLQ và owner.
- [ ] Replay giữ business key gốc.
- [ ] Có approval và reconciliation sau replay.
- [ ] Không để background job và nhân viên xử lý cùng message.

### 19.3. Contract và dữ liệu

- [ ] Phân biệt technical ACK và business response.
- [ ] Response gắn đúng partner và target ID.
- [ ] Quy định nguyên đơn hoặc partial acceptance.
- [ ] Có reason code theo dòng.
- [ ] Event version/order được kiểm soát.
- [ ] Có concurrency control và authorization.
- [ ] Quantity/UOM/amount được chuẩn hóa.
- [ ] Có reconciliation theo business key và dòng.

### 19.4. Vận hành và hiệu năng

- [ ] Log đủ ID, status, attempt và target reference.
- [ ] Dashboard có retry, unknown outcome, DLQ và duplicate.
- [ ] Test lost ACK, concurrent request và key expiry.
- [ ] Test event out of order và stale version.
- [ ] Load test có số đo p95, throughput và drain time.
- [ ] Runbook replay và escalation đã được thực hành.
- [ ] Không tuyên bố đạt SLA khi chưa có bằng chứng đo.

## 20. Bài tập áp dụng

Sử dụng ca chính PO-4711 tại mục 15 làm dữ liệu đầu vào. Giờ Việt Nam ngày 18/06/2026. A gửi từ EXT đến VN01, PO-4711, hai dòng M1: 3 chiếc × 100.000 VND và M2: 5 chiếc × 80.000 VND; tổng 8 chiếc, 700.000 VND, không thuế. Khóa gồm source, partner, VN01, thao tác tạo và PO. A dùng COR-A; B dùng COR-B. A-01 và B-01 là hai chủ thể mua khác nhau.

Diễn biến: A gửi MSG-A1 lúc 09:00:00; SAP lưu SO-8101 lúc 09:00:02 nhưng phản hồi mất. A gửi MSG-A2 lúc 09:00:10 cùng nội dung; hệ thống phải trả lại SO-8101. Kết quả A1 về muộn lúc 09:00:12. B gửi MSG-B1 lúc 09:01:00 cũng dùng PO-4711 nhưng phải tạo SO-8102 độc lập. A gửi MSG-A3 lúc 09:02:00 cùng khóa tạo nhưng đổi M2 thành 6 chiếc; phải trả conflict, không tự sửa đơn. Ca chính chấp nhận nguyên đơn.

**Nhánh độc lập 1 – concurrent create:** đặt lại trạng thái. Hai request A cùng khóa đến đồng thời; chỉ một request tạo đơn. Dừng sau khi SAP commit nhưng trước khi middleware lưu kết quả. Bằng chứng phải lấy từ chứng từ đích, không chỉ từ bộ nhớ iFlow.

**Nhánh độc lập 2 – partial acceptance:** chỉ khi interface hỗ trợ bổ sung dòng. EDI-12/PO-4712 có hai dòng như mẫu. ACK-12 lúc 10:00 chỉ xác nhận file đến; ORD-12 lúc 10:02 trả SO-8201, dòng 10 được nhận 300.000 VND, dòng 20 bị từ chối vì thiếu mapping M2. Sửa mapping lúc 10:10 và gửi riêng dòng 20 trị giá 400.000 VND vào SO-8201. Gửi lặp cùng mã bổ sung không tạo dòng thứ ba. Nếu contract nguyên đơn, lần đầu không tạo chứng từ.

**Nhánh độc lập 3 – pending verification:** truy vấn sau 5, 15 và 30 giây từ lúc mất phản hồi. Nếu vẫn chưa rõ, đưa vào danh sách xác minh, giao ca có khóa và owner; không để job nền và nhân viên cùng xử lý. Thử xóa khóa tạm để xác minh việc tra cứu chứng từ đích.

**Nhánh độc lập 4 – event ordering:** version 2 hợp lệ với 6 M2 đến trước version 1 với 5 M2. Version 2 phải được duyệt theo quy trình sửa đơn, độc lập với MSG-A3. Dừng sau khi API mô phỏng cập nhật nhưng trước ACK; replay version 2 và gửi version 1 muộn không được lặp tác động hoặc làm lùi trạng thái.

**Nhánh độc lập 5 – load:** 1.000 yêu cầu tạo có khóa khác nhau, sau đó gửi lặp 100 yêu cầu bằng mã mới. Mỗi đơn có hai dòng mẫu. Kỳ vọng 1.100 lượt gửi, 1.000 đơn, 2.000 dòng, tổng 700 triệu VND; tốc độ mục tiêu 20 lượt/giây; p95 từ lúc nhận đến kết quả nghiệp vụ không quá 3 giây; backlog hết trong 120 giây sau khi dừng gửi. Báo riêng lỗi và yêu cầu chưa rõ kết quả, không ghi đạt nếu chưa đo.

**Nhánh độc lập 6 – hóa đơn mua vào:** nhà cung cấp C gửi INV-C trước GR-C của PO-C. Chờ nhận đủ 4 chiếc × 50.000 VND/chiếc rồi mới xét ghi nhận. Khi GR-C đến, kiểm tra đơn, số lượng, giá và tham chiếu. Gửi lặp INV-C chỉ tạo một khoản phải trả 200.000 VND. Không liên kết với SO-8101.

**Nhánh độc lập 7 – hai người sửa đơn:** dùng bản sao SO-8101 sau MSG-A2. SUA-1 và SUA-2 cùng đọc V1. SUA-1 ghi 6 M2 với V1 lúc 11:01, mạng mất phản hồi sau khi lưu; đích ở V2, 3 M1, 6 M2, tổng 780.000 VND. SUA-2 gửi 4 M2 với V1 lúc 11:02; bị từ chối stale version, giữ V2. SUA-1 tra cứu lại, SUA-2 tải bản mới và bỏ thay đổi cũ. XEM chỉ đọc, thử sửa bằng V2 lúc 11:04 phải bị từ chối do thiếu quyền.

Hãy trả lời:

1. Thiết kế business key và idempotency key cho A và B; vì sao PO-4711 không đủ làm khóa?
2. Xử lý MSG-A2 sau khi SO-8101 đã commit nhưng phản hồi A1 bị mất như thế nào?
3. Vì sao MSG-A3 phải trả conflict thay vì coi là retry?
4. Phân biệt ACK-12 và ORD-12 trong nhánh partial acceptance.
5. Thiết kế pending verification sau các lần truy vấn 5/15/30 giây và khi khóa tạm hết hạn.
6. Cần làm gì để version 1 đến muộn không ghi đè version 2?
7. Tính các kết quả load test và nêu những số đo phải thu thập.
8. Vì sao INV-C phải giữ tách khỏi SO-8101?
9. SUA-2 xử lý stale version thế nào và vì sao XEM bị từ chối dù có V2?
10. Đội phát triển, tích hợp và vận hành phải nộp bằng chứng gì để nghiệm thu?

## 21. Gợi ý tự đối chiếu

1. Khóa của A gồm EXT, partner A, VN01, thao tác tạo và PO-4711; B có cùng các thành phần khác partner B. Message ID riêng từng lần gửi; correlation COR-A/COR-B theo luồng; idempotency key giữ ổn định cho cùng yêu cầu. PO-4711 không đủ vì A và B cùng dùng số này nhưng là hai chủ thể độc lập.
2. MSG-A2 giữ nguyên business key/idempotency key, tra cứu tại SAP. Nếu SO-8101 đã commit với cùng nội dung, trả lại SO-8101 cho A, không tạo đơn mới. Lưu MSG-A2 và phản hồi A1 muộn trong cùng lịch sử. Nếu không xác định được target, chuyển pending verification.
3. MSG-A3 cùng khóa nhưng payload đổi M2 từ 5 thành 6; đây không phải retry cùng nội dung. Trả conflict theo contract. Thay đổi đơn cần quy trình amendment có thẩm quyền và version.
4. ACK-12 lúc 10:00 chỉ xác nhận file EDI-12 đã đến. ORD-12 lúc 10:02 là phản hồi nghiệp vụ, xác nhận SO-8201, dòng 10 accepted 300.000 VND và dòng 20 rejected do thiếu mapping M2. Chỉ sau khi sửa mapping mới gửi bổ sung riêng dòng 20.
5. Sau 5/15/30 giây, query theo khóa và target reference. Nếu vẫn unknown, giữ pending verification, tạo ticket, giao owner và bàn giao khóa/ID. Khi khóa tạm hết hạn, vẫn tra cứu chứng từ đích; không tạo mới chỉ vì cache/middleware key đã mất. Tránh job nền và nhân viên cùng xử lý bằng lease/ownership.
6. Gắn version/sequence với aggregate key. Chỉ áp dụng version 2 đã được duyệt; version 1 đến muộn bị stale/rejected hoặc giữ chờ theo contract. Khi replay version 2, idempotency ngăn tác động lặp. Không dùng timestamp đơn thuần nếu đồng hồ không đồng bộ.
7. 1.000 yêu cầu độc lập + 100 lần gửi lặp = 1.100 lượt gửi; chỉ 1.000 đơn, 2.000 dòng và 700.000.000 VND. Mỗi đơn 700.000 VND. Đo throughput thực tế, p50/p95/p99 từ receive đến business result, error/unknown count, duplicate prevented, duplicate effect, queue depth và drain time. Mục tiêu p95 ≤ 3 giây ở 20 lượt/giây và drain ≤ 120 giây; chỉ kết luận đạt nếu phép đo xác nhận.
8. INV-C/GR-C/PO-C là luồng mua vào của nhà cung cấp C, tạo khoản phải trả; SO-8101 là đơn bán được tạo từ yêu cầu mua của đối tác A. Khác quy trình, chủ thể, chứng từ và khóa; không gộp hoặc liên kết nhầm.
9. SUA-2 dùng V1 đã cũ nên server từ chối cập nhật và giữ V2/780.000 VND. SUA-2 đọc lại bản mới và tự quyết định thay đổi; không tự gửi lại payload cũ với V2. XEM thiếu quyền sửa nên bị từ chối dù version đúng; concurrency token không thay authorization.
10. Nhóm phát triển nộp API contract và kiểm thử trạng thái ứng dụng. Nhóm tích hợp nộp mapping, khóa, lịch sử gửi lại và bảng liên kết message tới chứng từ. Nhóm vận hành nộp alert, quyết định xử lý lại, người phê duyệt và xác nhận sau khôi phục. Cần thêm test evidence, log đã mask, reconciliation, load metrics, runbook và sign-off theo trách nhiệm.

**Điểm cần ghi nhớ:** Interface tin cậy không dựa vào giả định mỗi request chỉ được gửi một lần. Thiết kế phải giữ ổn định business key qua retry, phân biệt từng message, tra cứu trạng thái tại hệ thống đích khi mất phản hồi, xử lý conflict và concurrency có kiểm soát, đồng thời đưa lỗi không tự phục hồi vào kênh có owner. Technical ACK không thay business result; replay không thay reconciliation; chỉ bằng chứng ở đích mới chứng minh hiệu ứng nghiệp vụ đã xảy ra đúng một lần.
