# Đối chiếu mã lệnh ERP với tham chiếu ngân hàng khi một lô có hai khoản chi

## 1. Vì sao phải đối chiếu từng khoản chi trong một lô thanh toán?

Trong ERP, kế toán thường lập một lô thanh toán gồm nhiều lệnh chi, kiểm tra tổng tiền rồi gửi tệp hoặc thông điệp sang ngân hàng. Ngân hàng có thể xác nhận đã nhận cả tệp, nhưng kết quả xử lý từng lệnh lại khác nhau: một lệnh đã thực hiện, một lệnh bị từ chối, một lệnh chưa rõ kết quả vì mất phản hồi. Sao kê sau đó có thể đến theo từng giao dịch, và thông báo sao kê cũng có thể được gửi lặp.

Nếu chỉ đối chiếu tổng lô, doanh nghiệp có thể kết luận sai rằng toàn bộ khoản chi đã hoàn tất hoặc gửi lại một lệnh đã được ngân hàng thực hiện. Điều này dẫn đến thanh toán trùng, công nợ bị tất toán sai, hóa đơn còn mở bị đóng nhầm hoặc tài khoản ngân hàng không khớp sổ cái.

Trong dịch vụ **ERP_IMPLEMENTATION**, đối chiếu mã lệnh ERP với tham chiếu ngân hàng là điểm nối giữa thiết kế tích hợp, kiểm soát thanh toán, phân quyền, đối soát dữ liệu, kiểm thử liên phòng ban và hỗ trợ vận hành. Cần truy vết được từng khoản chi từ hóa đơn và nhà cung cấp, qua lệnh ERP và lô thanh toán, đến phản hồi ngân hàng và dòng sao kê. Một khoản chỉ được xem là đã đối chiếu khi có bằng chứng phù hợp ở cấp giao dịch, không chỉ vì lô đã được gửi hoặc ngân hàng đã nhận tệp.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt mã lô, mã lệnh ERP, mã hóa đơn, mã người thụ hưởng và tham chiếu ngân hàng.
2. Thiết kế bảng liên kết từ một lệnh thanh toán tới một hoặc nhiều hóa đơn.
3. Phân biệt xác nhận nhận tệp, chấp nhận lệnh, từ chối, thực hiện và ghi nợ trên sao kê.
4. Xử lý lệnh mất phản hồi theo trạng thái chưa rõ, tránh gửi lại trước khi tra cứu.
5. Xử lý lệnh bị từ chối bằng lệnh thay thế có tham chiếu đến lệnh gốc.
6. Chống ghi nhận trùng khi ngân hàng gửi lại cùng thông báo sao kê.
7. Đối chiếu tổng lô và từng dòng, giữ nguyên lịch sử và bằng chứng.
8. Thiết kế kiểm thử, phân quyền, runbook và tiêu chí nghiệm thu.

## 2. Phân biệt các mã định danh trong quy trình thanh toán

Một giao dịch thanh toán đi qua nhiều hệ thống nên có nhiều mã khác nhau. Không được dùng lẫn chúng chỉ vì đều là chuỗi ký tự.

| Mã | Được tạo bởi | Phạm vi | Ví dụ trong bài |
| --- | --- | --- | --- |
| Batch ID | ERP/payment hub | Một lô gửi ngân hàng | PAY-08 |
| ERP payment instruction ID | ERP | Một lệnh chi trong lô | P1, P2 |
| Invoice/document ID | ERP/AP | Hóa đơn được thanh toán | IV-81, IV-82, IN-08 |
| Beneficiary/vendor ID | ERP master data | Nhà cung cấp/người thụ hưởng | NCC-08, VC-01 |
| Bank beneficiary code | Danh mục ngân hàng hoặc cấu hình thanh toán | Mã người thụ hưởng tại ngân hàng | Mã đã đăng ký cho VC-01 |
| Original payment reference | ERP/bên gửi | Liên kết lệnh thay thế với lệnh ban đầu | P2 trong P2R |
| Bank transaction/reference ID | Ngân hàng | Một giao dịch ghi nợ hoặc kết quả xử lý | BK-81, BK-82 |
| Statement line ID | Ngân hàng hoặc bộ nhập sao kê | Một dòng sao kê cụ thể | Dòng ghi nợ tương ứng BK-81/BK-82 |
| Notification/event ID | Kênh thông báo | Một lần phát thông báo | Có thể thay đổi khi cùng một dòng được gửi lại |

Trong tình huống thực hành, BK-81 và BK-82 là tham chiếu của hai giao dịch ghi nợ trên sao kê. Chúng không thay thế mã lệnh P1/P2R hoặc mã hóa đơn IV-81/IV-82/IN-08. Khi thiết kế tích hợp thật, cần xác định ngân hàng cung cấp trường nào là transaction reference ổn định và trường nào chỉ là notification ID.

### 2.1. Quan hệ một-nhiều giữa lệnh và hóa đơn

Một lệnh thanh toán có thể tất toán nhiều hóa đơn. Trong bài này:

- P1 thanh toán IV-81 là 6.000.000 VND và IV-82 là 4.000.000 VND.
- Tổng lệnh P1 là 10.000.000 VND cho NCC-08.
- P2 thanh toán IN-08 là 1.000.000 VND cho VC-01.

Do đó, một dòng sao kê BK-81 trị giá 10.000.000 VND có thể khớp với một lệnh P1 và hai hóa đơn AP. Không được yêu cầu phải có một dòng sao kê riêng cho từng hóa đơn nếu ngân hàng thực hiện một lệnh gộp.

### 2.2. Bảng liên kết cần lưu

Nên có bảng liên kết thể hiện:

| Batch ID | ERP payment ID | Invoice ID | Vendor | Amount allocated | Currency |
| --- | --- | --- | --- | ---: | --- |
| PAY-08 | P1 | IV-81 | NCC-08 | 6.000.000 | VND |
| PAY-08 | P1 | IV-82 | NCC-08 | 4.000.000 | VND |
| PAY-08 | P2 | IN-08 | VC-01 | 1.000.000 | VND |

Tổng phân bổ theo P1 phải bằng 10.000.000 VND; theo P2 là 1.000.000 VND; tổng batch là 11.000.000 VND. Bảng liên kết giúp truy vết cả hai chiều: từ dòng sao kê về lệnh và hóa đơn, hoặc từ hóa đơn đến khoản chi ngân hàng.

## 3. Vòng đời một lệnh thanh toán

Không nên dùng một trạng thái chung “Sent” hoặc “Success” cho toàn bộ quy trình. Mỗi trạng thái phải có ý nghĩa và bằng chứng riêng.

| Trạng thái | Ý nghĩa | Bằng chứng phù hợp |
| --- | --- | --- |
| Draft | Lệnh được lập nhưng chưa gửi duyệt | Bản ghi ERP, người lập |
| Submitted for approval | Đã gửi người duyệt | Workflow/task ID |
| Approved | Đã được người có thẩm quyền duyệt | Approval log, tổng tiền được duyệt |
| File generated | Đã tạo tệp/thông điệp thanh toán | File ID, checksum, batch ID |
| Sent | Đã gửi sang kênh ngân hàng | Gateway request ID, timestamp |
| Received/ACK | Ngân hàng hoặc gateway xác nhận đã nhận | ACK-08 hoặc receipt |
| Accepted | Ngân hàng chấp nhận lệnh để xử lý | Trạng thái chấp nhận theo từng payment ID |
| Rejected | Lệnh bị từ chối | Reject code/reason |
| Unknown/Pending confirmation | Chưa có kết quả xác định | Timeout/mất phản hồi, chưa có bằng chứng quyết toán |
| Executed/Settled | Ngân hàng đã thực hiện khoản chi | Bank transaction reference hoặc trạng thái quyết toán |
| Statement matched | Đã khớp với dòng sao kê | Bank statement line và reconciliation result |
| Reconciled/Closed | Lệnh, hóa đơn và sao kê đã khớp, ngoại lệ đã đóng | Biên bản/bằng chứng đối soát |

### 3.1. ACK cấp lô không phải kết quả cấp lệnh

ACK-08 trong bài thực hành chỉ xác nhận ngân hàng đã nhận tệp. Tại thời điểm này, cả P1 và P2 vẫn chờ kết quả riêng. Không được:

- Đóng cả hai hóa đơn.
- Ghi nhận cả hai khoản đã thanh toán.
- Coi tổng 11.000.000 VND đã rời tài khoản.
- Bỏ qua kết quả từ chối hoặc mất phản hồi ở cấp từng lệnh.

Nếu ngân hàng trả một ACK cấp batch và các status cấp payment instruction, phải lưu chúng thành các sự kiện riêng.

### 3.2. Trạng thái lô phải tổng hợp từ trạng thái từng lệnh

Ví dụ lô có ba lệnh: một đã thực hiện, một bị từ chối, một đang chờ. Trạng thái lô phù hợp là Partial/Partially processed hoặc trạng thái tương đương theo thiết kế, không phải Completed. Chỉ đóng lô khi mọi lệnh thuộc phạm vi đã có kết quả cuối và các khoản sao kê đã được đối chiếu hoặc ngoại lệ được phê duyệt.

## 4. Thiết kế dữ liệu tích hợp ERP – ngân hàng

### 4.1. Trường dữ liệu tối thiểu

| Nhóm | Trường cần có | Mục đích |
| --- | --- | --- |
| Lô | Batch ID, file ID, created time, total amount, currency | Nhận diện và kiểm soát tổng |
| Lệnh ERP | Payment ID, payment method, payment date, amount | Truy vết từng khoản chi |
| Hóa đơn | Invoice ID/number, allocated amount, vendor | Tất toán đúng công nợ |
| Người thụ hưởng | Vendor ID, beneficiary code, verified account reference | Gửi đúng người nhận |
| Gửi nhận | Request ID, ACK ID, sent/received time | Phân biệt gửi và nhận |
| Kết quả ngân hàng | Accepted/rejected/executed, reason code, bank reference | Xác định kết quả cấp lệnh |
| Sao kê | Bank account, statement date, transaction reference, debit amount | Xác nhận tiền thực tế ghi nợ |
| Truy vết | Correlation ID, original payment reference, replacement ID | Liên kết retry/thay thế |
| Kiểm soát | Created by, approved by, approval time, mapping/config version | Audit và phân tách nhiệm vụ |

### 4.2. Quy tắc khóa đối chiếu

Ưu tiên các khóa ổn định do hệ thống cung cấp:

1. Bank transaction reference hoặc payment reference do ngân hàng trả.
2. ERP payment instruction ID được truyền và phản hồi lại.
3. Original payment reference đối với lệnh thay thế.
4. Invoice reference và phân bổ hóa đơn.
5. Vendor/beneficiary, tài khoản nhận đã xác minh, currency, amount và ngày.

Số tiền và ngày chỉ là thuộc tính hỗ trợ. Không tự động ghép hai giao dịch chỉ vì cùng số tiền, cùng ngày và cùng nhà cung cấp. Hai lệnh độc lập có thể trùng giá trị.

### 4.3. Bảng ánh xạ ngân hàng

Nên duy trì mapping có version giữa:

- Mã vendor ERP.
- Mã người thụ hưởng phía ngân hàng.
- Tham chiếu tài khoản đã xác minh (không lưu số tài khoản đầy đủ trong log thông thường).
- Loại tiền và phương thức thanh toán được phép.
- Ngày hiệu lực và trạng thái xác minh.
- Người đề nghị, người xác minh và người phê duyệt.

Thay đổi người thụ hưởng phải đi qua quy trình master data riêng. Không sửa mã người thụ hưởng ngay trong file thanh toán để né kiểm soát nhà cung cấp.

## 5. Phân tách người lập, người duyệt và người xác minh

Một lô thanh toán cần kiểm soát ít nhất ba vai trò:

- **Người lập (maker):** tạo đề nghị thanh toán, gắn hóa đơn và chuẩn bị lô.
- **Người duyệt (checker/approver):** kiểm tra người thụ hưởng, chứng từ, tổng tiền và phê duyệt gửi.
- **Người xác minh master/bank details:** xác minh thay đổi thông tin người thụ hưởng qua đầu mối đã đăng ký.

Trong ca PAY-08, NV-LAP lập lô PAY-08; NV-DUYET kiểm tra tổng 11.000.000 VND và phê duyệt trước khi gửi. Người lập không được tự duyệt lô của mình. Người đề nghị đổi tài khoản nhà cung cấp cũng không được tự xác minh hoặc gỡ khóa thanh toán.

### 5.1. Kiểm tra trước khi duyệt

- Tổng các lệnh bằng tổng lô.
- Mỗi lệnh có hóa đơn và phân bổ hợp lệ.
- Vendor và beneficiary code đang ở trạng thái đã xác minh.
- Tài khoản nhận thuộc đúng người thụ hưởng.
- Không có hóa đơn bị thanh toán trước đó hoặc đang nằm trong lô khác.
- Không có lệnh trùng cùng hóa đơn và cùng nghĩa vụ.
- Người duyệt khác người lập và có đúng hạn mức.

### 5.2. Kiểm soát thay đổi tài khoản

Nếu nhà cung cấp yêu cầu đổi tài khoản, phải xác minh qua đầu mối đã đăng ký, ghi nhận bằng chứng và phê duyệt độc lập. Không xác minh bằng cách gọi lại số điện thoại hoặc email mới chỉ được nêu trong chính yêu cầu thay đổi.

Trong dữ kiện thương mại liên quan, NCC-08 tiếp tục dùng tài khoản cũ đã xác minh; hồ sơ đề nghị đổi ngân hàng bị bác. NCC-88 có cùng mã đăng ký mẫu DK08 nhưng khai tài khoản khác, phải chuyển xác minh trước khi cấp mã. Khi xử lý P1, không tự thay người thụ hưởng NCC-08 bằng NCC-88 hoặc thay tài khoản chưa được xác minh.

## 6. Cách đối chiếu một lệnh với nhiều hóa đơn

### 6.1. Kiểm tra tổng phân bổ

Với mỗi payment instruction:

\[
\text{Payment Amount} = \sum \text{Allocated Invoice Amounts}
\]

Đối với P1:

\[
6.000.000 + 4.000.000 = 10.000.000\ \text{VND}
\]

Đối với P2:

\[
1.000.000 = 1.000.000\ \text{VND}
\]

Tổng batch:

\[
10.000.000 + 1.000.000 = 11.000.000\ \text{VND}
\]

### 6.2. Kiểm tra điều kiện phân bổ

Mỗi hóa đơn cần:

- Thuộc đúng pháp nhân và vendor.
- Còn số dư phải trả tại thời điểm thanh toán.
- Không bị payment block hoặc dispute chưa được gỡ.
- Có currency tương thích với lệnh.
- Không bị phân bổ vượt số dư còn phải trả.
- Chỉ được tất toán một lần.

Nếu một lệnh gộp nhiều hóa đơn, sao kê có thể chỉ có một dòng ghi nợ. ERP phải giữ chi tiết phân bổ để sau này truy vấn được hóa đơn nào đã được thanh toán.

### 6.3. Hạch toán và trạng thái hóa đơn

Việc tạo payment proposal, gửi file hoặc nhận ACK chưa nhất thiết làm hóa đơn chuyển sang Paid. Điểm ghi nhận thanh toán phụ thuộc thiết kế ERP: có thể ghi nhận qua tài khoản clearing khi lệnh được gửi/được chấp nhận và clear khi sao kê xác nhận, hoặc ghi nhận khi có xác nhận quyết toán. Phải kiểm tra cấu hình thực tế và tránh tất toán hóa đơn trước khi có bằng chứng phù hợp.

## 7. Quy tắc đối chiếu sao kê với lệnh ERP

### 7.1. Thứ tự ghép khuyến nghị

1. Tìm bank transaction reference/payment reference chính xác.
2. Ghép với ERP payment instruction ID được truyền qua kênh ngân hàng.
3. Kiểm tra vendor/beneficiary code và tài khoản nhận đã xác minh.
4. Kiểm tra currency và debit amount.
5. Kiểm tra ngày giao dịch, ngày giá trị và trạng thái.
6. Kiểm tra phân bổ hóa đơn của lệnh.
7. Ghi kết quả match, partial match, unmatched hoặc duplicate.

### 7.2. Các loại kết quả

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| Exact match | Đúng tham chiếu, số tiền, currency và người thụ hưởng | Có thể chuyển sang xác nhận nghiệp vụ |
| Partial match | Khớp một phần hoặc ngân hàng thực hiện một phần | Giữ phần còn lại mở và đối soát riêng |
| Unmatched | Chưa tìm được lệnh ERP tương ứng | Đưa vào exception, điều tra |
| Amount mismatch | Tham chiếu đúng nhưng số tiền lệch | Không tự đóng; kiểm tra phí, split hoặc lỗi |
| Beneficiary mismatch | Người nhận không đúng mapping | Chặn xác nhận và điều tra |
| Duplicate notification | Cùng giao dịch sao kê được gửi lại | Idempotent, không tạo dòng thứ hai |
| Unknown outcome | Chưa có kết quả cuối | Tra cứu ngân hàng, không gửi lại mù quáng |
| Rejected | Ngân hàng từ chối lệnh | Giữ hóa đơn mở, sửa nguyên nhân theo quy trình |

### 7.3. Không ghép tự động chỉ theo số tiền

Nếu hai lệnh đều 1.000.000 VND trong cùng ngày, ghép theo amount/date có thể gán sai. Khi thiếu reference ổn định, dùng tập thuộc tính hỗ trợ để tạo candidate nhưng yêu cầu người kiểm tra xác nhận. Ghi rõ mức tin cậy và lý do.

## 8. Xử lý lệnh mất phản hồi: trạng thái Unknown

Timeout hoặc mất phản hồi không chứng minh ngân hàng chưa thực hiện lệnh. Có thể ngân hàng đã nhận và thực hiện, nhưng ACK hoặc callback bị mất trên đường truyền.

### 8.1. Những việc không được làm ngay

- Không gửi lại cùng lệnh với ID mới.
- Không tạo payment instruction mới cho cùng hóa đơn.
- Không đóng hóa đơn như đã thanh toán.
- Không kết luận thất bại chỉ vì gateway timeout.

### 8.2. Quy trình điều tra

1. Giữ nguyên ERP payment ID và batch ID.
2. Tra cứu trạng thái theo payment reference gốc trên kênh ngân hàng được hỗ trợ.
3. Kiểm tra bank transaction reference và sao kê trong khoảng thời gian phù hợp.
4. Kiểm tra người thụ hưởng, số tiền, currency và ngày.
5. Kiểm tra callback/ACK có bị mất hoặc đến muộn không.
6. Ghi kết quả là Executed, Rejected, Pending hoặc vẫn Unknown.
7. Chỉ tạo lệnh thay thế khi đã xác nhận lệnh gốc chưa được thực hiện và quy trình cho phép.

### 8.3. Trạng thái Unknown cần có thời hạn và owner

Một lệnh Unknown phải có:

- Thời điểm phát hiện.
- Người phụ trách tra cứu.
- Thời hạn phản hồi ngân hàng.
- Kênh và mã tra cứu.
- Số tiền và hóa đơn liên quan.
- Trạng thái tạm thời của công nợ.
- Điều kiện được phép tiếp tục hoặc thay thế.

Không để lệnh Unknown tồn tại vô thời hạn trong dashboard mà không có escalation.

## 9. Xử lý lệnh bị từ chối

Lệnh Rejected khác Unknown. Khi ngân hàng trả lý do từ chối rõ ràng, cần lưu reason code và giữ nguyên lịch sử lệnh gốc.

### 9.1. Các nhóm lý do từ chối

- Mã người thụ hưởng không hợp lệ.
- Tài khoản nhận không hoạt động hoặc không phù hợp.
- Thông tin người thụ hưởng không khớp.
- Currency hoặc phương thức thanh toán không được hỗ trợ.
- Số tiền hoặc định dạng tệp sai.
- Tài khoản nguồn không đủ điều kiện.
- Lệnh vi phạm hạn mức hoặc quy tắc kiểm soát.
- Ngân hàng từ chối theo kiểm soát tuân thủ.

### 9.2. Cách xử lý

1. Ghi nhận lệnh gốc là Rejected.
2. Giữ reason code, thời gian và phản hồi ngân hàng.
3. Không đánh dấu hóa đơn đã thanh toán.
4. Xác định lỗi thuộc dữ liệu người thụ hưởng, lệnh hay hệ thống ngân hàng.
5. Sửa dữ liệu qua quy trình được duyệt.
6. Tạo lệnh thay thế có liên kết tới lệnh gốc nếu được phép.
7. Duyệt lại lệnh thay thế theo phân quyền.
8. Đối chiếu tham chiếu ngân hàng mới và sao kê.

### 9.3. Không xóa hoặc ghi đè lệnh bị từ chối

Lệnh gốc là bằng chứng kiểm soát và phải giữ trạng thái Rejected. Lệnh thay thế cần mã riêng, liên kết original payment reference và lý do tạo lại. Nhờ đó kiểm toán có thể thấy lệnh nào thất bại, ai sửa và lệnh nào thực sự được thực hiện.

## 10. Lệnh thay thế và quan hệ với lệnh gốc

Khi một lệnh bị từ chối do lỗi có thể sửa, hệ thống có thể tạo payment instruction mới. Quan hệ cần thể hiện:

- Original payment ID.
- Replacement payment ID.
- Lý do thay thế.
- Trạng thái lệnh gốc.
- Người sửa và người duyệt.
- Hóa đơn được giữ nguyên.
- Số tiền và currency được kiểm tra lại.

Trong bài thực hành, P2 bị từ chối do sai mã người thụ hưởng VC-01. Sau khi sửa mã theo danh mục đã xác minh, lô PAY-08R chỉ chứa P2R và P2R tham chiếu P2. P2 gốc vẫn ở trạng thái Rejected; P2R là lệnh mới để thanh toán chính hóa đơn IN-08 trị giá 1.000.000 VND.

Không tạo hóa đơn IN-08 mới để thay thế payment instruction. Hóa đơn là nghĩa vụ AP gốc; chỉ lệnh thanh toán được thay thế.

## 11. Chống trùng khi ngân hàng gửi lại thông báo sao kê

Một thông báo có thể được gửi lại do retry, mất ACK hoặc lỗi kết nối. Nếu mỗi lần nhận thông báo đều tạo một bank statement line mới, sổ ngân hàng sẽ ghi nhận trùng.

### 11.1. Phân biệt transaction ID và notification ID

- Transaction ID/reference nhận diện giao dịch ghi nợ tại ngân hàng.
- Notification ID có thể nhận diện một lần gửi thông báo.
- Cùng một giao dịch có thể có nhiều notification ID nhưng chỉ có một transaction reference.

Nếu ngân hàng gửi lại cùng BK-82, hệ thống phải nhận ra đây là cùng giao dịch đã xử lý. Không được tạo thêm dòng ghi nợ hoặc tất toán hóa đơn lần thứ hai.

### 11.2. Khóa chống trùng

Ưu tiên khóa duy nhất theo:

1. Bank account + bank transaction reference.
2. Nếu ngân hàng không cung cấp reference ổn định: dùng composite key được thiết kế và kiểm soát, ví dụ account + statement date + amount + currency + value date + bank sequence, kèm bước review khi có khả năng trùng thật.
3. Lưu notification ID riêng để biết thông báo nào đã nhận.

Không dùng notification ID làm khóa giao dịch nếu ID thay đổi mỗi lần gửi lại.

### 11.3. Idempotent processing

Khi nhận một statement event:

1. Kiểm tra transaction reference đã tồn tại chưa.
2. Nếu đã tồn tại và nội dung tương đương, ghi nhận duplicate notification và trả ACK mà không tạo posting mới.
3. Nếu reference đã tồn tại nhưng amount/currency khác, đưa vào exception.
4. Nếu chưa tồn tại, tạo statement line, lưu reference và bắt đầu reconciliation.
5. Ghi trạng thái xử lý và correlation ID.

## 12. Đối chiếu số tiền, phí và tổng lô

### 12.1. Kiểm soát tổng

Với từng batch:

\[
\text{Batch Total} = \sum \text{Payment Instruction Amounts}
\]

Với từng lệnh:

\[
\text{Payment Amount} = \sum \text{Invoice Allocations}
\]

Với các dòng sao kê đã thực hiện:

\[
\text{Executed Total} = \sum \text{Unique Bank Debit Lines}
\]

Executed Total chỉ tính mỗi giao dịch ngân hàng một lần. Không cộng thông báo gửi lại cùng tham chiếu.

### 12.2. Phí ngân hàng

Nếu ngân hàng ghi nợ phí riêng hoặc trừ phí vào số tiền chuyển, cần phân biệt:

- Amount yêu cầu thanh toán.
- Amount thực chuyển cho người thụ hưởng.
- Bank fee.
- Net debit trên tài khoản nguồn.

Không tự coi chênh lệch là phí nếu chưa có dòng sao kê hoặc quy tắc hợp đồng. Bài thực hành PAY-08 giả định không có thuế, chiết khấu hoặc chênh lệch tỷ giá; không có phí ngân hàng trong số kiểm soát.

### 12.3. Đối chiếu theo từng hóa đơn

P1 có tổng 10.000.000 VND nhưng phải giữ phân bổ:

| Hóa đơn | Nhà cung cấp | Phân bổ từ P1 | Trạng thái sau khi BK-81 khớp |
| --- | --- | ---: | --- |
| IV-81 | NCC-08 | 6.000.000 | Đã thanh toán theo P1 |
| IV-82 | NCC-08 | 4.000.000 | Đã thanh toán theo P1 |
| **Tổng P1** |  | **10.000.000** | **Khớp BK-81** |

P2R thanh toán IN-08 trị giá 1.000.000 VND. Sau khi BK-82 được đối chiếu, IN-08 mới được xác nhận đã thanh toán theo quy tắc posting của ERP.

## 13. Hạch toán và trạng thái công nợ

### 13.1. Không đồng nhất gửi lệnh với thanh toán hoàn tất

Tùy thiết kế ERP, khi lập hoặc gửi lệnh có thể chỉ tạo trạng thái payment in transit/clearing; khi ngân hàng thực hiện mới xác nhận thanh toán; khi sao kê khớp mới hoàn tất bank reconciliation. Cần xác định rõ:

- Thời điểm giảm công nợ AP.
- Tài khoản clearing/payment in transit nếu có.
- Thời điểm ghi giảm tiền gửi.
- Cách đảo hoặc xử lý lệnh bị từ chối.
- Cách xử lý lệnh Unknown.

### 13.2. Lệnh bị từ chối

Nếu lệnh bị từ chối trước khi có bút toán thanh toán, hóa đơn vẫn mở. Nếu ERP đã tạo bút toán clearing khi gửi, cần dùng quy trình đảo/giải phóng clearing được hỗ trợ. Không xóa chứng từ thanh toán hoặc sửa trực tiếp số dư AP.

### 13.3. Lệnh thay thế

Lệnh thay thế phải thanh toán đúng nghĩa vụ gốc. Khi P2 bị từ chối và P2R thành công, IN-08 chỉ được tất toán một lần. Lịch sử phải thể hiện P2 rejected và P2R executed/reconciled.

## 14. Kiểm soát người thụ hưởng và thay đổi master data

### 14.1. Kiểm tra trước khi gửi

- Vendor đang active và được phép thanh toán.
- Mã người thụ hưởng thuộc đúng vendor/site/pháp nhân.
- Tài khoản nhận đã xác minh và còn hiệu lực.
- Không có payment hold hoặc compliance hold.
- Tên, mã và thông tin thanh toán khớp hồ sơ đã duyệt.

### 14.2. Xử lý thay đổi thông tin ngân hàng

Thay đổi tài khoản nhận là thay đổi master data có rủi ro cao. Cần:

1. Ghi nhận yêu cầu và người đề nghị.
2. Xác minh độc lập qua đầu mối đã đăng ký.
3. Kiểm tra bằng chứng và mã định danh pháp lý.
4. Người có thẩm quyền phê duyệt.
5. Cập nhật master data và effective date.
6. Kiểm tra lại mapping ngân hàng trước khi thanh toán.

Không cho phép maker vừa sửa tài khoản vừa duyệt thanh toán. Không thay tài khoản trong file thanh toán để né workflow master data.

### 14.3. Tách lỗi beneficiary code khỏi lỗi hóa đơn

Trong PAY-08, P2 bị từ chối do sai mã người thụ hưởng VC-01. Đây là lỗi thông tin người nhận, không phải lỗi hóa đơn IN-08. Sau khi sửa mã và tạo P2R, vẫn sử dụng IN-08 gốc; không lập hóa đơn mới hoặc thay đổi số tiền công nợ.

## 15. Trạng thái batch khi có kết quả một phần

Một batch có thể có nhiều kết quả:

| Tình huống | Trạng thái batch phù hợp | Xử lý |
| --- | --- | --- |
| Tất cả lệnh được thực hiện và khớp sao kê | Reconciled/Completed | Đóng batch |
| Một lệnh thực hiện, một lệnh bị từ chối | Partially processed | Giữ lệnh từ chối và xử lý thay thế |
| Một lệnh Unknown, một lệnh Rejected | Pending investigation/Partial | Tra cứu Unknown, không gửi lại mù |
| Một lệnh thay thế đã thực hiện | Original batch/replacement batch linked | Liên kết hai batch và đối chiếu tổng nghĩa vụ |
| Sao kê được gửi lại | No new financial effect | Ghi nhận duplicate notification |

Không gộp lệnh thay thế vào batch gốc bằng cách ghi đè trạng thái. Có thể tạo quan hệ parent/child giữa PAY-08 và PAY-08R để báo cáo được toàn bộ lịch sử.

## 16. Bài thực hành PAY-08: đối chiếu lô có hai khoản chi

### 16.1. Bối cảnh

**Ngữ cảnh thực hành:** id=thuong-mai, tình huống TM-08. Ngày **18/06/2026**, công ty TM01 sử dụng tệp thanh toán giả lập trong môi trường thử. Ca chính dùng VND; thuế, chiết khấu và chênh lệch tỷ giá bằng 0. Không đưa thông tin tài khoản thật vào dữ liệu kiểm thử. NV-LAP lập lô PAY-08 gồm hai lệnh:

| Lệnh | Người thụ hưởng | Hóa đơn | Số tiền | Currency |
| --- | --- | --- | ---: | --- |
| P1 | NCC-08 | IV-81: 6.000.000; IV-82: 4.000.000 | 10.000.000 | VND |
| P2 | VC-01 | IN-08: 1.000.000 | 1.000.000 | VND |
| **PAY-08** | **2 người thụ hưởng** | **3 hóa đơn** | **11.000.000** | **VND** |

NV-DUYET kiểm tra tổng 11.000.000 VND và phê duyệt trước khi gửi. Mẫu dòng thanh toán có mã lô, mã lệnh, người thụ hưởng, hóa đơn, số tiền, tiền tệ và tham chiếu gốc. Không dùng dữ liệu tài khoản thật.

### 16.2. Nhật ký ngân hàng

| Giờ | Sự kiện | Trạng thái cần kiểm tra |
| --- | --- | --- |
| 09:00 | ACK-08 xác nhận đã nhận tệp | Cả P1 và P2 còn chờ kết quả riêng |
| 09:03 | Mất phản hồi P1; P2 bị trả do sai mã người thụ hưởng | P1 = Unknown; P2 = Rejected |
| 09:10 | Sao kê BK-81 ghi nợ 10.000.000 cho P1 | P1 được xác nhận thực hiện một lần |
| 10:00 | Sửa mã VC-01, duyệt PAY-08R chỉ có P2R tham chiếu P2 | Giữ P2 gốc Rejected; P2R là lệnh thay thế |
| 10:15 | BK-82 ghi nợ 1.000.000 cho P2R; cùng thông báo được gửi lại | Chỉ ghi nhận một giao dịch BK-82 |

### 16.3. Yêu cầu thực hành

1. Lập bảng liên kết PAY-08 → P1/P2 → hóa đơn.
2. Xác định ACK-08 chứng minh điều gì và không chứng minh điều gì.
3. Xử lý trạng thái P1 khi mất phản hồi lúc 09:03.
4. Xác định vì sao P2 phải giữ trạng thái Rejected và hóa đơn IN-08 còn mở.
5. Tạo quan hệ P2R → P2 và kiểm tra PAY-08R chỉ chứa P2R.
6. Ghép BK-81 với P1 và hai hóa đơn IV-81/IV-82.
7. Ghép BK-82 với P2R và IN-08.
8. Xử lý thông báo BK-82 được gửi lại mà không tạo giao dịch ghi nợ thứ hai.
9. Tính tổng số dòng sao kê duy nhất và tổng chi.
10. Nêu bằng chứng cần lưu trước khi đóng đối soát.

## 17. Tự đối chiếu kết quả PAY-08

### 17.1. Bảng liên kết cuối cùng

| Batch | ERP payment ID | Invoice | Vendor | Amount | Bank reference | Kết quả |
| --- | --- | --- | --- | ---: | --- | --- |
| PAY-08 | P1 | IV-81 | NCC-08 | 6.000.000 | BK-81 | Paid/reconciled |
| PAY-08 | P1 | IV-82 | NCC-08 | 4.000.000 | BK-81 | Paid/reconciled |
| PAY-08R | P2R (original P2) | IN-08 | VC-01 | 1.000.000 | BK-82 | Paid/reconciled |

P2 gốc vẫn được lưu là Rejected với reason sai mã người thụ hưởng. P2R tham chiếu P2 và thanh toán cùng nghĩa vụ IN-08.

### 17.2. Kiểm tra tổng tiền

\[
6.000.000 + 4.000.000 = 10.000.000\ \text{VND}
\]

\[
10.000.000 + 1.000.000 = 11.000.000\ \text{VND}
\]

Hai dòng sao kê duy nhất:

- BK-81: ghi nợ 10.000.000 VND.
- BK-82: ghi nợ 1.000.000 VND.

\[
\text{Unique Bank Debit Total} = 10.000.000 + 1.000.000
= 11.000.000\ \text{VND}
\]

Thông báo BK-82 gửi lại không làm tổng tăng lên 12.000.000 VND. Nó chỉ là lần gửi lại thông tin của giao dịch 1.000.000 VND đã có.

### 17.3. Trạng thái cuối từng lệnh

| Lệnh | Trạng thái cuối | Lý do |
| --- | --- | --- |
| P1 | Executed/Reconciled | BK-81 xác nhận ghi nợ 10.000.000 VND |
| P2 | Rejected | Sai mã người thụ hưởng VC-01; giữ lịch sử |
| P2R | Executed/Reconciled | BK-82 xác nhận ghi nợ 1.000.000 VND |
| PAY-08 | Partial/original batch with rejected item | Có lệnh gốc bị từ chối |
| PAY-08R | Reconciled | Lệnh thay thế duy nhất đã khớp |
| Overall payment obligation | Reconciled | Ba hóa đơn được tất toán đúng một lần, tổng 11.000.000 VND |

Không nên đổi P2 gốc thành Paid. Việc P2R thanh toán thành công không làm lịch sử từ chối của P2 biến mất.

## 18. Ví dụ thuật toán đối chiếu và chống trùng

### 18.1. Pseudocode đối chiếu sao kê

~~~text
reconcile(statementLine):
    bankKey = stableBankTransactionKey(
        statementLine.bankAccount,
        statementLine.bankTransactionReference
    )

    if statementLedger.has(bankKey):
        if statementLedger.sameFinancialContent(bankKey, statementLine):
            recordDuplicateNotification(statementLine.notificationId)
            return ALREADY_RECONCILED
        else:
            createException("REFERENCE_CONTENT_MISMATCH")
            return MANUAL_REVIEW

    payment = findByBankOrErpPaymentReference(statementLine)

    if payment is null:
        createException("UNMATCHED_BANK_DEBIT")
        return UNMATCHED

    validateBeneficiaryCurrencyAndAmount(payment, statementLine)
    matchInvoiceAllocations(payment)
    persistStatementLineAndReconciliation(bankKey, payment)
    return RECONCILED
~~~

Đây là logic minh họa. Hệ thống thật phải xử lý transaction đồng thời, statement line được gửi lại trong lúc lần đầu đang xử lý, bank reference rỗng hoặc không duy nhất và trường hợp giao dịch bị đảo/hoàn tiền sau đó.

### 18.2. Không đánh dấu duplicate chỉ dựa trên amount

Hai khoản cùng 1.000.000 VND có thể là hai khoản chi hợp lệ. Chỉ kết luận duplicate khi khóa giao dịch ngân hàng hoặc quy tắc composite được xác nhận. Nếu reference trùng nhưng amount khác, cần mở exception thay vì bỏ qua bản tin mới.

## 19. Kiểm soát hoàn tiền, đảo và giao dịch ngân hàng điều chỉnh

Một khoản ghi nợ đã khớp có thể được ngân hàng hoàn lại hoặc đảo sau đó. Đây là giao dịch mới có quan hệ với giao dịch gốc, không phải thông báo duplicate.

Phải phân biệt:

- Duplicate notification: cùng giao dịch, cùng bank reference và cùng nội dung.
- Reversal: giao dịch đảo có tham chiếu đến giao dịch gốc.
- Refund/return: tiền được trả lại sau khi đã ghi nợ.
- Fee/adjustment: dòng phí hoặc điều chỉnh riêng.

Không xóa dòng BK-81/BK-82 nếu sau đó ngân hàng phát sinh reversal. Giữ cả giao dịch gốc và giao dịch đảo, liên kết chúng và điều chỉnh công nợ theo nghiệp vụ được phê duyệt.

## 20. Kiểm thử SIT/UAT cho tích hợp thanh toán

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| PAY-T01 | Một batch có P1 và P2, tổng 11 triệu | Tổng batch bằng tổng hai lệnh |
| PAY-T02 | P1 phân bổ cho IV-81 và IV-82 | Hai phân bổ cộng đúng 10 triệu |
| PAY-T03 | ACK cấp batch thành công | Không tự đánh dấu từng lệnh Paid |
| PAY-T04 | P1 mất phản hồi | Trạng thái Unknown; tra cứu trước khi gửi lại |
| PAY-T05 | Sao kê BK-81 xuất hiện sau mất phản hồi | Match P1 một lần, tất toán đúng hai hóa đơn |
| PAY-T06 | P2 bị từ chối do beneficiary code | P2 Rejected, IN-08 vẫn mở |
| PAY-T07 | Tạo P2R thay P2 | Có original reference P2, giữ nguyên IN-08 |
| PAY-T08 | PAY-08R chứa P2R | Không gửi lại P1 đã thực hiện |
| PAY-T09 | BK-82 ghi nợ cho P2R | Match đúng P2R và IN-08 |
| PAY-T10 | Cùng thông báo BK-82 được gửi lại | Không tạo statement line hoặc posting thứ hai |
| PAY-T11 | Reference BK-82 trùng nhưng amount khác | Mở exception, không tự bỏ qua |
| PAY-T12 | Hai payment cùng amount và ngày | Không auto-match chỉ theo amount/date |
| PAY-T13 | Maker và approver là cùng người | Workflow từ chối phê duyệt |
| PAY-T14 | Beneficiary code không được xác minh | Chặn gửi thanh toán |
| PAY-T15 | Bank statement có reversal | Ghi dòng đảo liên kết giao dịch gốc |
| PAY-T16 | Retry khi trạng thái ngân hàng còn Unknown | Không tạo lệnh mới trước khi tra cứu |

### 20.1. Bằng chứng kiểm thử

Mỗi test cần lưu:

- Batch ID và payment ID.
- Invoice IDs và allocated amounts.
- Vendor/beneficiary mapping version.
- File ID, checksum, thời điểm gửi và ACK.
- Bank reference, statement date và debit amount.
- Notification ID và số lần nhận.
- ERP status trước/sau.
- Log đối chiếu, exception và người xác nhận.

Không lưu số tài khoản thật, token hoặc thông tin xác thực trong log SIT/UAT.

## 21. Runbook xử lý sai lệch thanh toán

Khi nhận cảnh báo, người trực cần:

1. Xác định batch, payment ID, vendor và các hóa đơn liên quan.
2. Kiểm tra trạng thái ACK cấp lô và trạng thái từng lệnh.
3. Nếu Unknown, tra cứu ngân hàng theo payment reference gốc.
4. Nếu Rejected, đọc reason code và giữ hóa đơn mở.
5. Nếu đã ghi nợ, tìm bank transaction reference và dòng sao kê.
6. Kiểm tra amount, currency, beneficiary và invoice allocation.
7. Kiểm tra transaction reference đã được xử lý chưa.
8. Chọn retry, replacement, reversal hoặc manual investigation theo trạng thái.
9. Đối chiếu lại AP subledger, clearing account và bank statement.
10. Lưu bằng chứng, owner và phê duyệt trước khi đóng exception.

Không retry lệnh Unknown trước khi có tra cứu; không replay thông báo sao kê đã được xử lý; không sửa trực tiếp số dư AP hoặc ngân hàng để làm dashboard cân.

## 22. KPI và dashboard đối chiếu thanh toán

| KPI | Cách đo | Mục đích |
| --- | --- | --- |
| Batch acknowledgement rate | Batch ACK / batch sent | Đo tiếp nhận tệp |
| Instruction execution rate | Lệnh executed / lệnh gửi | Đo kết quả cấp lệnh |
| Statement match rate | Giao dịch sao kê matched / giao dịch cần đối chiếu | Đo đối soát ngân hàng |
| Unknown payment count | Số lệnh chưa có kết quả cuối | Theo dõi rủi ro gửi trùng |
| Rejected payment rate | Lệnh rejected / lệnh gửi | Theo dõi chất lượng dữ liệu |
| Duplicate notification count | Số notification gửi lại | Theo dõi kênh thông báo |
| Duplicate financial effect count | Số giao dịch ghi nhận trùng | Kiểm soát tổn thất |
| Unmatched debit amount | Tổng ghi nợ chưa ghép được | Theo dõi tiền ra chưa rõ |
| Invoice allocation accuracy | Số phân bổ đúng / tổng phân bổ | Bảo toàn công nợ |
| Beneficiary validation failures | Số lệnh lỗi người thụ hưởng | Theo dõi master data |
| Payment reconciliation time | Thời gian từ gửi đến đối soát cuối | Đo vận hành |

Dashboard cần drill-down từ batch tới payment ID, invoice ID, vendor, bank reference, statement line và notification ID. Không hiển thị đầy đủ thông tin tài khoản ngân hàng cho người không có quyền.

## 23. RACI và trách nhiệm

| Hoạt động | NV-LAP/Maker | NV-DUYET/Approver | AP/Finance | Integration/IT | Bank reconciliation |
| --- | :---: | :---: | :---: | :---: | :---: |
| Lập lệnh và phân bổ hóa đơn | R | I | A | C | I |
| Kiểm tra tổng và phê duyệt lô | I | A/R | C | I | I |
| Gửi tệp và nhận ACK | I | I | C | A/R | I |
| Tra cứu lệnh Unknown | I | C | A | R | R |
| Xử lý lệnh Rejected | R | A | R | C | I |
| Xác minh beneficiary master | C | A theo thẩm quyền | R | C | I |
| Nhập và chống trùng sao kê | I | I | C | R | A/R |
| Đối soát hóa đơn và AP | I | C | A/R | C | R |
| Đóng exception | I | C | A | R | R |

RACI cần được điều chỉnh theo cơ cấu doanh nghiệp. Maker không được tự phê duyệt lô do mình lập; người xác minh thay đổi ngân hàng phải độc lập với người đề nghị.

## 24. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Coi ACK cấp batch là thanh toán thành công | Đóng nhầm mọi hóa đơn trong lô | Theo dõi kết quả từng payment ID |
| Coi mất phản hồi là thất bại | Gửi lại lệnh đã được ngân hàng thực hiện | Giữ Unknown và tra cứu reference |
| Coi lệnh Rejected là Paid | Công nợ bị tất toán sai | Giữ hóa đơn mở, xử lý lệnh thay thế |
| Xóa lệnh gốc khi tạo lệnh mới | Mất audit trail | Giữ original và replacement relationship |
| Dùng amount/date để auto-match | Ghép nhầm giao dịch cùng giá trị | Ưu tiên bank reference và payment ID |
| Gộp một dòng sao kê thành một hóa đơn | Mất chi tiết phân bổ | Giữ payment-to-invoice allocation |
| Nhận lại cùng notification và tạo posting mới | Ghi nợ ngân hàng trùng | Idempotency theo bank transaction reference |
| Dùng notification ID làm transaction ID | Không phát hiện thông báo lặp | Tách notification ID và bank reference |
| Sửa beneficiary code trong file mà không xác minh | Rủi ro chuyển tiền sai người nhận | Master data verification và approval |
| Gửi lại cả lô khi chỉ một lệnh bị lỗi | Thanh toán lại lệnh đã thành công | Tạo batch thay thế chỉ cho lệnh bị từ chối |
| Không đối chiếu AP subledger với clearing/GL | Sổ phụ và sổ cái lệch | Reconciliation theo posting design |
| Ghi log tài khoản thật và thông tin xác thực | Rủi ro bảo mật | Masking và access control |

## 25. Checklist nghiệm thu đối chiếu mã lệnh ERP với ngân hàng

- [ ] Batch ID, payment ID, invoice ID, vendor ID và bank reference được phân biệt rõ.
- [ ] Một payment instruction có thể liên kết nhiều hóa đơn và tổng phân bổ được kiểm tra.
- [ ] Tổng lô bằng tổng các lệnh; tổng lệnh bằng tổng phân bổ hóa đơn.
- [ ] ACK cấp batch không tự đóng trạng thái từng lệnh.
- [ ] Có trạng thái riêng cho Unknown, Rejected, Executed và Reconciled.
- [ ] Lệnh Unknown được tra cứu trước khi retry hoặc thay thế.
- [ ] Lệnh Rejected được giữ lịch sử và có reason code.
- [ ] Lệnh thay thế có original payment reference và người duyệt độc lập.
- [ ] Beneficiary code/tài khoản nhận được xác minh trước khi gửi.
- [ ] Bank transaction reference được dùng làm khóa chống trùng phù hợp.
- [ ] Duplicate notification không tạo statement line hoặc posting thứ hai.
- [ ] Match kiểm tra người thụ hưởng, amount, currency, ngày và hóa đơn.
- [ ] Reversal/refund được lưu như giao dịch riêng liên kết với giao dịch gốc.
- [ ] AP subledger, clearing account và bank statement khớp theo thiết kế.
- [ ] Log giữ batch, payment, invoice, bank reference và approval evidence.
- [ ] Dashboard có danh sách Unknown, Rejected, Unmatched và Duplicate.
- [ ] SIT/UAT kiểm tra mất phản hồi, từ chối, thay thế và thông báo lặp.
- [ ] Maker, approver, master-data verifier và bank reconciler có phân quyền phù hợp.

**Nguyên tắc cần nhớ:** đối chiếu thanh toán phải đi từ **nghĩa vụ hóa đơn → lệnh ERP → lô gửi → kết quả từng lệnh → tham chiếu ngân hàng → dòng sao kê**. ACK chỉ xác nhận tiếp nhận; mất phản hồi phải được tra cứu; từ chối phải giữ lịch sử và tạo lệnh thay thế có liên kết; thông báo lặp phải được xử lý idempotent. Chỉ khi từng khoản chi và từng hóa đơn được ghép đúng, không trùng và có bằng chứng ngân hàng, doanh nghiệp mới có thể đóng đối soát.
