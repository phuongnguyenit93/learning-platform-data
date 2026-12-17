# Nghiệm thu lô PAY-08 khi hai dòng đã thanh toán đủ qua hai lượt gửi và không còn khoản trùng

## 1. Mục tiêu và bối cảnh

Trong triển khai ERP, quy trình thanh toán nhà cung cấp thường kết nối sổ phải trả (Accounts Payable – AP), workflow phê duyệt, hệ thống ngân hàng và sao kê. Một lô thanh toán có thể gồm nhiều lệnh chi. Ngân hàng có thể nhận tệp nhưng xử lý từng lệnh với kết quả khác nhau: một lệnh đã được ghi nợ nhưng phản hồi bị mất, lệnh khác bị từ chối do sai mã người thụ hưởng. Khi đó, kế toán phải xác định nghĩa vụ nào đã thanh toán, nghĩa vụ nào còn mở và cách gửi lại phần bị từ chối mà không trả tiền hai lần.

Bài học này tập trung vào nghiệm thu lô PAY-08 khi hai dòng thanh toán hoàn tất qua hai lượt gửi. Lượt đầu gửi P1 và P2 trong lô PAY-08. P1 mất phản hồi nhưng được xác minh bằng sao kê BK-81; P2 bị ngân hàng trả do sai mã người thụ hưởng. Sau khi sửa thông tin và phê duyệt, chỉ P2 được thay thế bằng P2R trong lô PAY-08R. Sao kê BK-82 xác nhận P2R đã ghi nợ. Kết quả cần chứng minh là hai nghĩa vụ đã được thanh toán đúng một lần, tổng chi 11.000.000 VND, không có lệnh hoặc bút toán trùng.

Sau bài học, người học có thể:

- Phân biệt ACK nhận tệp, trạng thái xử lý lệnh và bằng chứng ghi nợ trên sao kê.
- Theo dõi trạng thái ở cấp batch, payment instruction, invoice và bank statement line.
- Xử lý lệnh mất phản hồi bằng tra cứu và đối soát trước khi retry.
- Xử lý lệnh bị từ chối bằng thông tin đã sửa, phê duyệt lại và tham chiếu lệnh gốc.
- Nhận diện duplicate notification và duplicate debit.
- Đối chiếu P1 với hai hóa đơn NCC-08 và P2R với hóa đơn cước IN-08.
- Giữ lịch sử lệnh bị từ chối, lệnh thay thế và các lần truyền.
- Xây dựng tiêu chí nghiệm thu, test SIT/UAT và runbook sau go-live.

Các số liệu trong bài là dữ liệu mô phỏng cho công ty TM01, tháng 06/2026, giờ Việt Nam. Không dùng thông tin tài khoản ngân hàng thật.

## 2. Phạm vi và dữ liệu của lô PAY-08

### 2.1. Vai trò và kiểm soát phê duyệt

- **NV-LAP** lập lô thanh toán, chọn các hóa đơn phải trả và tạo dữ liệu gửi ngân hàng.
- **NV-DUYET** kiểm tra tổng tiền, người thụ hưởng, hóa đơn và phê duyệt lô trước khi gửi.
- Kế toán AP theo dõi trạng thái hóa đơn và thực hiện clearing khi có bằng chứng thanh toán hợp lệ.
- Người vận hành tích hợp theo dõi truyền tệp, ACK, phản hồi và lỗi kỹ thuật.
- Người đối soát ngân hàng kiểm tra sao kê và liên kết giao dịch ngân hàng với lệnh thanh toán.

Người lập không tự phê duyệt lô của mình. Việc sửa mã người thụ hưởng sau khi P2 bị từ chối phải đi qua xác minh dữ liệu và phê duyệt theo quyền; không được tự sửa rồi gửi ngay.

### 2.2. Hai lệnh trong PAY-08

| Lệnh | Người thụ hưởng | Hóa đơn được thanh toán | Số tiền | Tiền tệ |
| --- | --- | --- | ---: | --- |
| P1 | NCC-08 | IV-81: 6.000.000; IV-82: 4.000.000 | 10.000.000 | VND |
| P2 | VC-01 | IN-08: 1.000.000 | 1.000.000 | VND |
| **Tổng lô PAY-08** | | | **11.000.000** | **VND** |

P1 là một lệnh thanh toán 10.000.000 VND dùng để thanh toán hai hóa đơn của NCC-08. P2 là một lệnh 1.000.000 VND cho hóa đơn cước IN-08 của VC-01. Đây là hai dòng lệnh trong tệp thanh toán; không nhầm số dòng lệnh với số hóa đơn được tất toán.

### 2.3. Trường dữ liệu trong tệp

Tệp giả lập cần có tối thiểu:

- Batch ID.
- Payment instruction ID.
- Người thụ hưởng đã xác minh.
- Số hóa đơn hoặc danh sách tham chiếu hóa đơn.
- Số tiền và tiền tệ.
- Tham chiếu gốc hoặc business reference.
- Ngày giá trị/ngày yêu cầu thanh toán nếu hợp đồng yêu cầu.
- Thông tin đối soát để nối kết quả ngân hàng về ERP.

Không đưa số tài khoản thật hoặc thông tin xác thực vào dữ liệu kiểm thử, log hay tài liệu bàn giao. Dữ liệu người thụ hưởng phải được lấy từ hồ sơ đã xác minh theo quy trình của doanh nghiệp.

## 3. Phân biệt batch, payment instruction, invoice và bank statement

Một lô thanh toán không phải một khoản thanh toán duy nhất. Cần tách bốn đối tượng:

| Đối tượng | Ý nghĩa | Ví dụ PAY-08 |
| --- | --- | --- |
| Payment batch | Nhóm lệnh được kiểm tra và gửi cùng một lượt | PAY-08 |
| Payment instruction | Lệnh chi riêng cho một người thụ hưởng/nghĩa vụ | P1 hoặc P2 |
| AP invoice | Khoản phải trả được tất toán bằng lệnh | IV-81, IV-82 hoặc IN-08 |
| Bank statement line | Dòng sao kê chứng minh ngân hàng ghi nợ/ghi có | BK-81 hoặc BK-82 |

P1 liên kết tới hai hóa đơn IV-81 và IV-82. P2 liên kết tới IN-08. Khi P2 bị từ chối và thay bằng P2R, hóa đơn IN-08 vẫn là một nghĩa vụ phải trả duy nhất. Không tạo hóa đơn mới chỉ vì phải tạo một lệnh thanh toán thay thế.

Cần lưu cả quan hệ batch–instruction–invoice–statement. Nếu chỉ lưu tổng batch 11.000.000, kế toán không thể xác định hóa đơn nào đã được thanh toán hoặc khoản nào còn mở.

## 4. Diễn biến PAY-08 theo thời gian

### 4.1. Trước khi gửi

Ngày 18/06, NV-LAP lập lô PAY-08:

- P1 thanh toán IV-81 và IV-82 cho NCC-08, tổng 10.000.000 VND.
- P2 thanh toán IN-08 cho VC-01, 1.000.000 VND.
- Tổng lô là 11.000.000 VND.

NV-DUYET kiểm tra tổng, người thụ hưởng, hóa đơn, tiền tệ và tham chiếu gốc, sau đó phê duyệt trước khi gửi. Chỉ lô đã được phê duyệt mới được chuyển sang trạng thái sẵn sàng gửi ngân hàng.

### 4.2. Nhật ký sự kiện

| Giờ Việt Nam | Sự kiện | Kết quả cần hiểu |
| --- | --- | --- |
| 09:00 | ACK-08 xác nhận ngân hàng nhận tệp PAY-08 | P1 và P2 vẫn chờ kết quả nghiệp vụ |
| 09:03 | Mất phản hồi P1; P2 bị trả do sai mã người thụ hưởng | P1 chưa rõ kết quả; P2 bị từ chối |
| 09:10 | Sao kê BK-81 ghi nợ 10.000.000 cho P1 | P1 đã được xác nhận thanh toán; khớp hai hóa đơn NCC-08 |
| 10:00 | Sửa mã VC-01, duyệt PAY-08R chỉ có P2R tham chiếu P2 | Chỉ gửi lại nghĩa vụ IN-08 bị từ chối |
| 10:15 | Sao kê BK-82 ghi nợ 1.000.000 cho P2R; thông báo được gửi lại | P2R đã thanh toán; thông báo lặp không được ghi nhận thành giao dịch mới |

### 4.3. Kết quả cần đạt

- P1 được xác nhận bằng BK-81, chỉ một lần ghi nợ 10.000.000 VND.
- P2 giữ trạng thái bị từ chối, không ghi nhận đã thanh toán và không tạo bút toán clearing.
- P2R thay thế P2 sau khi sửa mã người thụ hưởng và được duyệt.
- P2R được xác nhận bằng BK-82, chỉ một lần ghi nợ 1.000.000 VND.
- Tổng hai dòng sao kê duy nhất là 11.000.000 VND.
- IV-81, IV-82 và IN-08 được tất toán đúng một lần.
- Lịch sử P2 bị từ chối vẫn được lưu để truy vết.

~~~~mermaid
flowchart TD
    A["PAY-08: P1 + P2"] --> B["ACK-08: nhận tệp"]
    B --> C["P1: mất phản hồi"]
    B --> D["P2: bị từ chối"]
    C --> E["Tra cứu BK-81: ghi nợ 10 triệu"]
    E --> F["Đối chiếu IV-81 + IV-82; không gửi lại P1"]
    D --> G["Xác minh mã VC-01 và duyệt PAY-08R/P2R"]
    G --> H["BK-82: ghi nợ 1 triệu"]
    H --> I["Deduplicate thông báo lặp; không ghi nợ lần hai"]
    F --> J["Đối soát hai dòng sao kê: 11 triệu"]
    I --> J
~~~~
## 5. Trạng thái cần quản lý ở từng cấp

### 5.1. Trạng thái batch

| Trạng thái tham chiếu | Ý nghĩa |
| --- | --- |
| DRAFT | Đang lập, chưa gửi duyệt |
| PENDING_APPROVAL | Chờ người có thẩm quyền duyệt |
| APPROVED | Đã duyệt, sẵn sàng gửi |
| SUBMITTED | Đã gửi ngân hàng/trung gian |
| ACKNOWLEDGED | Đã nhận ACK kỹ thuật |
| PARTIALLY_COMPLETED | Một số lệnh hoàn tất, một số lệnh lỗi/chờ |
| COMPLETED | Tất cả nghĩa vụ thuộc batch đã có kết quả cuối và đối soát đạt |
| REJECTED | Batch bị từ chối toàn bộ |
| PENDING_RECONCILIATION | Có lệnh chưa rõ kết quả |
| CLOSED | Đã hoàn tất đối soát và đóng hồ sơ |

PAY-08 không được đánh dấu COMPLETED lúc 09:00 chỉ vì có ACK-08. Sau 09:03, batch có kết quả một phần: P1 chưa rõ, P2 bị từ chối. Sau BK-81, nghĩa vụ P1 đã xác minh nhưng P2 vẫn mở. PAY-08R là batch thay thế chứa P2R. Có thể quản lý PAY-08 và PAY-08R như hai batch kỹ thuật liên kết với một payment group nghiệp vụ, để cuối cùng chứng minh đủ hai nghĩa vụ đã được trả.

### 5.2. Trạng thái payment instruction

- CREATED: lệnh được lập.
- APPROVED: lệnh được duyệt.
- SUBMITTED: đã gửi.
- ACKNOWLEDGED: đã nhận xác nhận vận chuyển.
- PROCESSING: ngân hàng đang xử lý.
- UNKNOWN_OUTCOME: mất phản hồi, chưa xác định đã ghi nợ hay chưa.
- REJECTED: ngân hàng từ chối.
- DEBIT_CONFIRMED: có bằng chứng ngân hàng đã ghi nợ.
- RECONCILED: đã ghép với sao kê và clearing AP.
- SUPERSEDED: lệnh được thay thế theo quy trình; vẫn giữ lịch sử.

Trong tình huống này, P1 chuyển sang UNKNOWN_OUTCOME lúc 09:03 rồi DEBIT_CONFIRMED/RECONCILED sau khi đối chiếu BK-81. P2 chuyển sang REJECTED. P2R được tạo trong PAY-08R, duyệt, gửi và sau đó chuyển DEBIT_CONFIRMED/RECONCILED qua BK-82.

### 5.3. Trạng thái invoice AP

Invoice có vòng đời riêng. Trạng thái lệnh thanh toán không tự động chứng minh hóa đơn đã được tất toán. Chỉ clearing khi có bằng chứng đủ tin cậy theo chính sách:

- IV-81: được P1 thanh toán 6.000.000.
- IV-82: được P1 thanh toán 4.000.000.
- IN-08: P2 bị từ chối nên còn mở; sau đó được P2R thanh toán 1.000.000.

Không tạo hóa đơn mới cho P2R. P2R là lệnh thanh toán thay thế cho cùng nghĩa vụ IN-08.

## 6. ACK-08 không phải bằng chứng thanh toán

ACK-08 lúc 09:00 chỉ xác nhận tệp đã được nhận. Nó không chứng minh ngân hàng đã chấp nhận, xử lý hoặc ghi nợ cả hai lệnh.

Cần phân biệt:

1. File receipt/transport ACK: tệp đã đến đầu nhận.
2. Technical validation: cấu trúc và dữ liệu tệp được đọc.
3. Payment instruction acceptance: ngân hàng chấp nhận từng lệnh để xử lý.
4. Payment execution/debit: ngân hàng thực hiện ghi nợ.
5. Statement reconciliation: doanh nghiệp ghép dòng sao kê với lệnh và hóa đơn.

Một ACK cấp tệp có thể bao phủ nhiều payment instruction có kết quả khác nhau. Vì vậy, phản hồi nghiệp vụ phải được quản lý theo từng lệnh, không chỉ theo batch.

### 6.1. Không được clearing AP theo ACK

Nếu clearing IV-81, IV-82 và IN-08 ngay khi ACK-08 tới, sổ AP sẽ thể hiện đã thanh toán dù P2 thực tế bị từ chối. Điều này làm sai công nợ và có thể dẫn tới thanh toán lần hai.

Quy tắc an toàn của bài là chỉ ghi nhận đã thanh toán khi có kết quả ngân hàng đủ tin cậy và được đối soát với đúng lệnh/hóa đơn. ACK-08 được lưu như bằng chứng vận chuyển, không thay cho BK-81 hoặc BK-82.

## 7. Xử lý P1 mất phản hồi bằng sao kê BK-81

### 7.1. Trạng thái chưa rõ không có nghĩa là thất bại

Lúc 09:03, P1 bị mất phản hồi. Có thể ngân hàng đã xử lý nhưng response không quay lại, hoặc lệnh chưa được xử lý. Không thể kết luận chỉ dựa trên timeout.

Nếu gửi lại P1 ngay, ngân hàng có thể ghi nợ lần thứ hai. Vì vậy, cần chuyển P1 sang UNKNOWN_OUTCOME và tra cứu bằng các tham chiếu đã gửi.

### 7.2. Tra cứu và đối chiếu BK-81

Lúc 09:10, sao kê BK-81 ghi nợ 10.000.000 VND cho P1. Kế toán đối chiếu:

- Người thụ hưởng là NCC-08 đã xác minh.
- Tham chiếu giao dịch khớp P1/lô PAY-08 theo hợp đồng.
- Số tiền và tiền tệ là 10.000.000 VND.
- Khoản chi bao phủ IV-81 6.000.000 và IV-82 4.000.000.
- Chỉ có một dòng ghi nợ tương ứng với P1.
- Không có lệnh P1 thứ hai đang được xử lý hoặc đã ghi nợ.

Khi các điều kiện khớp, P1 được xác nhận đã thanh toán. Không gửi lại P1. Nếu sao kê không đủ thông tin để khẳng định, giữ UNKNOWN_OUTCOME và yêu cầu tra cứu bổ sung qua kênh ngân hàng đã được phê duyệt.

### 7.3. Phân bổ khoản thanh toán cho hai hóa đơn

Một lệnh thanh toán 10.000.000 có thể tất toán hai hóa đơn:

| Hóa đơn | Số tiền phải trả | Phân bổ từ P1 | Còn lại |
| --- | ---: | ---: | ---: |
| IV-81 | 6.000.000 | 6.000.000 | 0 |
| IV-82 | 4.000.000 | 4.000.000 | 0 |
| **Tổng** | **10.000.000** | **10.000.000** | **0** |

Không ghi một khoản chi 10.000.000 vào cả IV-81 và IV-82. Phải có allocation rõ: 6.000.000 cho IV-81 và 4.000.000 cho IV-82. Tổng allocation bằng đúng bank debit P1.

## 8. Xử lý P2 bị từ chối và tạo lệnh thay thế P2R

### 8.1. Giữ trạng thái từ chối của P2

Lúc 09:03, P2 bị trả do sai mã người thụ hưởng VC-01. Cần:

- Ghi trạng thái REJECTED và reason code.
- Giữ nguyên message ID, batch ID và nội dung lệnh ban đầu.
- Không ghi nhận bank debit.
- Không clearing IN-08.
- Không tự retry vô hạn với cùng dữ liệu sai.
- Tạo exception để xác minh thông tin người thụ hưởng.

P2 không bị xóa hoặc đổi nội dung lịch sử thành P2R. Việc giữ lịch sử giúp giải thích tại sao có hai lượt gửi và chứng minh P2 không được thanh toán.

### 8.2. Xác minh và sửa dữ liệu

Mã người thụ hưởng phải được sửa dựa trên hồ sơ đã xác minh. Trong mô phỏng, mã VC-01 được sửa lúc 10:00. Người lập không tự xác nhận dữ liệu của chính mình; người có thẩm quyền kiểm tra và phê duyệt lệnh thay thế.

Không sửa trực tiếp lệnh P2 đã gửi rồi giả định ngân hàng sẽ hiểu nội dung mới. Tạo một payment instruction mới có tham chiếu P2 để phân biệt thao tác sửa hợp lệ với lần truyền ban đầu.

### 8.3. PAY-08R chỉ chứa P2R

PAY-08R được duyệt lúc 10:00 và chỉ gồm P2R:

- P2R tham chiếu P2.
- P2R thanh toán cùng hóa đơn IN-08.
- Số tiền vẫn là 1.000.000 VND.
- Mã người thụ hưởng đã được sửa và xác minh.
- Lô thay thế không chứa P1.
- P2 vẫn giữ trạng thái REJECTED.

Việc chỉ đưa P2R vào PAY-08R ngăn P1 bị gửi lại. Nếu đưa cả P1 vào lô thay thế, nguy cơ thanh toán trùng 10.000.000 VND sẽ xuất hiện dù P1 đã được xác minh bằng BK-81.

## 9. Phân biệt lệnh thay thế với lệnh thanh toán bổ sung

P2R không phải một khoản chi mới ngoài nghĩa vụ IN-08. Nó là lệnh thay thế cho P2 bị từ chối. Cần quản lý quan hệ:

~~~~text
Invoice IN-08
    └── Payment obligation: 1.000.000 VND
          ├── P2  (PAY-08)  → REJECTED, no debit
          └── P2R (PAY-08R) → DEBIT_CONFIRMED, BK-82
~~~~

Các quy tắc:

- Một nghĩa vụ AP có thể có nhiều lần thử thanh toán, nhưng chỉ một lần ghi nợ hợp lệ cho số tiền được thanh toán.
- Lệnh bị từ chối không làm giảm số dư AP.
- Lệnh thay thế phải tham chiếu lệnh gốc và cùng nghĩa vụ.
- Trước khi gửi P2R, xác nhận P2 không còn trạng thái pending/unknown tại ngân hàng.
- Nếu trạng thái P2 chưa rõ, không được tạo P2R cho tới khi xác minh.
- P2R phải có phê duyệt riêng theo quy trình thay đổi dữ liệu thanh toán.
- Lịch sử P2 và P2R phải cùng được giữ.

Nếu P2 không được ngân hàng xác nhận là từ chối rõ ràng mà chỉ mất phản hồi, cần xử lý như UNKNOWN_OUTCOME, không được tạo P2R ngay.

## 10. Chống ghi nhận trùng khi thông báo BK-82 được gửi lại

Lúc 10:15, sao kê BK-82 ghi nợ 1.000.000 VND cho P2R. Thông báo này được gửi lại. Hệ thống phải phân biệt gửi lại thông báo về cùng giao dịch ngân hàng với một giao dịch ghi nợ mới.

### 10.1. Khóa nhận diện dòng sao kê

Ưu tiên dùng mã giao dịch ngân hàng duy nhất hoặc statement line ID do ngân hàng cấp. Nếu giao diện không có một ID ổn định, phải thiết kế khóa ghép đã được hai bên xác nhận, có thể gồm:

- Bank/source identifier.
- Statement ID và line reference.
- Payment reference hoặc end-to-end ID.
- Ngày giá trị/ngày ghi nhận.
- Currency và amount.
- Beneficiary reference đã được che/mã hóa phù hợp.

Không dùng riêng số tiền, ngày hoặc tên file làm khóa. Hai khoản chi khác nhau có thể cùng số tiền và cùng ngày.

### 10.2. Xử lý thông báo lặp

Khi nhận lại thông báo BK-82:

1. Tìm statement line ID hoặc khóa giao dịch đã lưu.
2. Nếu đã có dòng sao kê với cùng khóa và cùng nội dung, đánh dấu duplicate notification.
3. Không tạo bank transaction mới.
4. Không tạo bút toán chi tiền thứ hai.
5. Không clearing IN-08 lần thứ hai.
6. Trả ACK xử lý lặp hoặc lưu receipt theo contract.
7. Giữ log lần nhận lại để truy vết.

Nếu cùng khóa nhưng số tiền, tiền tệ hoặc tham chiếu khác, không tự coi là duplicate; tạo exception vì có thể là dữ liệu xung đột hoặc khóa được thiết kế chưa đủ tốt.

### 10.3. Idempotency ở các lớp

Cần kiểm soát riêng:

- Nhận file/notification.
- Nhập statement line.
- Tạo bank transaction/accounting entry.
- Clearing AP invoice.
- Cập nhật trạng thái payment instruction.

Chỉ chống trùng ở lớp file không đủ nếu cùng một statement line được nhập lại qua kênh khác. Mỗi tác động nghiệp vụ cần có khóa hoặc kiểm tra trạng thái tương ứng.
## 11. Đối chiếu số tiền và trạng thái cuối cùng

### 11.1. Bảng đối chiếu payment instruction

| Lệnh | Batch | Số tiền | Kết quả cuối | Bằng chứng |
| --- | --- | ---: | --- | --- |
| P1 | PAY-08 | 10.000.000 | Đã ghi nợ, đã đối soát | BK-81 |
| P2 | PAY-08 | 1.000.000 | Bị từ chối, không ghi nợ | Reject response |
| P2R | PAY-08R | 1.000.000 | Đã ghi nợ, đã đối soát | BK-82 |

Không cộng P2 và P2R thành 2.000.000 chi phí thanh toán. P2 bị từ chối không có bank debit; P2R là lần thực hiện thành công của cùng nghĩa vụ IN-08.

### 11.2. Đối chiếu hóa đơn

| Hóa đơn | Nhà cung cấp | Số phải trả | Payment instruction | Bank debit | Số còn mở |
| --- | --- | ---: | --- | ---: | ---: |
| IV-81 | NCC-08 | 6.000.000 | P1 | 6.000.000 | 0 |
| IV-82 | NCC-08 | 4.000.000 | P1 | 4.000.000 | 0 |
| IN-08 | VC-01 | 1.000.000 | P2R (P2 bị từ chối) | 1.000.000 | 0 |
| **Tổng** | | **11.000.000** | | **11.000.000** | **0** |

### 11.3. Control totals

~~~~text
Initial PAY-08 instruction total = P1 + P2
                              = 10,000,000 + 1,000,000
                              = 11,000,000 VND

Confirmed bank debit total = BK-81 + BK-82
                           = 10,000,000 + 1,000,000
                           = 11,000,000 VND

Outstanding amount after reconciliation
                           = IV-81 + IV-82 + IN-08 remaining
                           = 0 VND

Unique bank debit lines = 2
Duplicate BK-82 notification = 1 received again, 0 new debit
Rejected P2 debit = 0 VND
~~~~

Control total phải được so theo đúng phạm vi và ý nghĩa. Tổng batch ban đầu 11 triệu không có nghĩa cả hai lệnh đều đã được ngân hàng xử lý trong PAY-08. Một triệu của P2 chỉ được thanh toán ở lượt thay thế P2R.

## 12. Bút toán và clearing trong ERP

Tùy cấu hình ERP, ghi nhận thanh toán và clearing có thể gồm nhiều bước. Bài tập không áp đặt tài khoản GL cụ thể; kế toán phải dùng chart of accounts và payment configuration đã được phê duyệt.

### 12.1. P1

Khi có BK-81 và đối soát khớp:

- Ghi nhận dòng tiền ra 10.000.000 VND một lần.
- Phân bổ 6.000.000 cho IV-81.
- Phân bổ 4.000.000 cho IV-82.
- Clearing hai open AP item theo chứng từ.
- Lưu tham chiếu P1, PAY-08 và BK-81.

### 12.2. P2 và P2R

Khi P2 bị từ chối:

- Không ghi nhận thanh toán thành công.
- Không giảm AP của IN-08.
- Giữ reject response và exception.

Khi P2R được BK-82 xác nhận:

- Ghi nhận dòng tiền ra 1.000.000 VND một lần.
- Clearing IN-08 đúng một lần.
- Lưu quan hệ P2R → P2 → IN-08 và BK-82.
- Giữ P2 là lệnh bị từ chối trong lịch sử.

### 12.3. Tránh hai lần hạch toán

Một số ERP ghi nhận clearing ngay khi nhận file thanh toán hoặc khi payment run được tạo; một số hệ thống chờ bank statement hoặc confirmation. Thiết kế phải làm rõ điểm ghi nhận, tài khoản trung gian và cách đảo/reconcile khi ngân hàng từ chối. Không tạo thêm journal thủ công nếu payment interface đã tự ghi nhận cùng giao dịch.

## 13. Bảo toàn phân tách nhiệm vụ và dữ liệu người thụ hưởng

Thay đổi mã người thụ hưởng là thay đổi nhạy cảm. Kiểm soát cần bảo đảm:

- Người đề nghị thay đổi không tự xác minh và phê duyệt.
- Dữ liệu mới lấy từ nguồn xác minh độc lập đã đăng ký.
- Người có thẩm quyền phê duyệt lệnh thay thế.
- PAY-08R chỉ chứa payment line đã được duyệt.
- Không sửa ngược lịch sử P2 đã gửi.
- Log không lưu thông tin tài khoản ngân hàng đầy đủ nếu không cần.
- Quyền xem/sửa người thụ hưởng được giới hạn.
- Mọi thay đổi có timestamp, actor, reason và evidence reference.

Trong tình huống mô phỏng, hồ sơ NCC-88 có cùng mã đăng ký mẫu DK08 nhưng khai tài khoản khác nên phải chuyển xác minh trước khi cấp mã. Quy tắc này nhấn mạnh không tự thay tài khoản chỉ dựa trên một yêu cầu gửi đến. Ca PAY-08 dùng thông tin người thụ hưởng đã xác minh; không đưa dữ liệu tài khoản thật vào môi trường thử.

## 14. Xử lý ngoại lệ và trạng thái chưa rõ

| Tình huống | Trạng thái | Hành động |
| --- | --- | --- |
| Chỉ có ACK cấp tệp | ACKNOWLEDGED | Chờ kết quả từng payment instruction |
| P1 mất phản hồi | UNKNOWN_OUTCOME | Tra cứu ngân hàng/sao kê; không gửi lại ngay |
| P1 khớp BK-81 | DEBIT_CONFIRMED | Không retry; phân bổ cho IV-81/IV-82 |
| P2 bị từ chối rõ ràng | REJECTED | Giữ lịch sử, không clearing IN-08 |
| P2 bị mất phản hồi thay vì reject | UNKNOWN_OUTCOME | Không tạo P2R cho tới khi xác minh |
| Mã VC-01 chưa xác minh | DATA_HOLD | Chặn gửi; chuyển owner xác minh |
| P2R chưa có kết quả | UNKNOWN_OUTCOME | Tra cứu theo P2R và tham chiếu gốc |
| BK-82 được gửi lại cùng khóa/nội dung | DUPLICATE_NOTIFICATION | Không tạo debit/accounting entry mới |
| Cùng khóa BK-82 nhưng amount khác | RECONCILIATION_EXCEPTION | Cách ly và điều tra, không tự gộp |
| P2 và P2R đều có bank debit | POSSIBLE_DUPLICATE_PAYMENT | Chặn đóng hồ sơ, xử lý thu hồi/điều chỉnh theo quy trình |

### 14.1. Không xử lý UNKNOWN như REJECTED

Mất phản hồi có nghĩa là chưa biết kết quả. Từ chối là kết quả nghiệp vụ rõ ràng. Nếu đánh đồng hai trạng thái, hệ thống có thể gửi lệnh thứ hai trong khi lệnh đầu đã được ghi nợ.

### 14.2. Khi không thể xác minh

Nếu ngân hàng hoặc sao kê chưa cung cấp đủ thông tin, giữ khoản thanh toán ở trạng thái chờ đối soát. Chuyển case cho người phụ trách treasury/AP và ngân hàng theo kênh hỗ trợ đã phê duyệt. Không tạo lệnh thay thế hoặc clearing chỉ dựa trên phỏng đoán.

## 15. Runbook xử lý lô có một dòng mất phản hồi và một dòng bị từ chối

1. Đối chiếu batch ID PAY-08 với file gửi và danh sách hai payment instruction.
2. Xác nhận ACK-08 chỉ là nhận tệp.
3. Ghi P1 là UNKNOWN_OUTCOME và P2 là REJECTED với reason code.
4. Tra cứu P1 bằng payment reference và kiểm tra BK-81.
5. Khớp BK-81 với NCC-08, P1, IV-81 và IV-82; xác nhận một debit 10 triệu.
6. Đóng P1 sau khi đối soát; không gửi lại P1.
7. Giữ IN-08 mở vì P2 bị từ chối.
8. Xác minh mã người thụ hưởng VC-01 theo quy trình độc lập.
9. Lập PAY-08R chỉ gồm P2R tham chiếu P2 và IN-08.
10. NV-DUYET kiểm tra và phê duyệt PAY-08R.
11. Gửi P2R và theo dõi kết quả.
12. Khớp BK-82 1 triệu với P2R và IN-08.
13. Khi nhận lại cùng thông báo BK-82, kiểm tra khóa sao kê và không tạo tác động mới.
14. Đối chiếu tổng chi 11 triệu, hai dòng ghi nợ duy nhất và ba hóa đơn đã tất toán.
15. Đóng payment group sau khi log, sao kê, AP clearing và phê duyệt được lưu đủ.

Không để hai nhân viên hoặc tác vụ nền cùng gửi lại P1/P2R. Mỗi exception cần một owner và trạng thái xử lý rõ ràng.

## 16. Kiểm thử SIT/UAT và tiêu chí nghiệm thu

### 16.1. Test case tham chiếu

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| PAY-01 | NV-LAP lập PAY-08 gồm P1 10 triệu và P2 1 triệu | Tổng batch 11 triệu; có hai payment instruction và tham chiếu hóa đơn |
| PAY-02 | NV-LAP tự thử phê duyệt lô | Bị chặn theo maker-checker |
| PAY-03 | ACK-08 lúc 09:00 | Chỉ cập nhật trạng thái nhận tệp; P1/P2 chưa được coi là đã thanh toán |
| PAY-04 | P1 mất phản hồi lúc 09:03 | Chuyển UNKNOWN_OUTCOME; không tự retry |
| PAY-05 | BK-81 ghi nợ 10 triệu cho P1 | Đối chiếu đúng NCC-08 và phân bổ IV-81 6 triệu, IV-82 4 triệu; một debit |
| PAY-06 | P2 bị từ chối do mã người thụ hưởng sai | P2 REJECTED; IN-08 còn mở; không ghi debit |
| PAY-07 | Sửa VC-01 và duyệt PAY-08R chỉ có P2R | P2R tham chiếu P2; không có P1 trong batch thay thế |
| PAY-08 | BK-82 ghi nợ 1 triệu cho P2R | Clearing IN-08 một lần |
| PAY-09 | Gửi lại thông báo BK-82 cùng khóa và nội dung | Nhận diện duplicate notification; không tạo debit hoặc journal mới |
| PAY-10 | Cùng statement key nhưng amount/currency khác | Cách ly thành exception; không tự coi là duplicate |
| PAY-11 | P2/P2R đều có bằng chứng ghi nợ | Phát hiện possible duplicate payment; không đóng payment group |
| PAY-12 | Đối soát cuối cùng | Hai dòng sao kê duy nhất, tổng 11 triệu, ba hóa đơn còn mở bằng 0 |

### 16.2. Tiêu chí nghiệm thu

- Batch PAY-08 có tổng 11.000.000 VND và đúng hai lệnh ban đầu.
- ACK-08 không làm clearing AP.
- P1 được xác minh qua BK-81 và không bị gửi lại.
- P2 giữ lịch sử từ chối và không làm giảm AP.
- PAY-08R chỉ chứa P2R, có tham chiếu P2 và được phê duyệt độc lập.
- P2R được xác minh qua BK-82.
- Thông báo BK-82 gửi lại không tạo thêm bank transaction, journal hoặc clearing.
- IV-81, IV-82 và IN-08 đều còn mở bằng 0 sau đối soát.
- Có đúng hai dòng ghi nợ ngân hàng, tổng 11.000.000 VND.
- Log thể hiện batch, instruction, invoice, statement line, actor và thời điểm.
- Không có thông tin tài khoản thật trong dữ liệu thử hoặc log không được phép.
- Finance/AP, Treasury, Integration và QA ký xác nhận theo trách nhiệm.

## 17. Bài tập thực hành

### 17.1. Đề bài

Công ty TM01 chạy mô phỏng ngân hàng ngày 18/06. NV-LAP lập lô PAY-08 gồm:

| Lệnh | Người thụ hưởng | Hóa đơn | Số tiền |
| --- | --- | --- | ---: |
| P1 | NCC-08 | IV-81 6.000.000 + IV-82 4.000.000 | 10.000.000 |
| P2 | VC-01 | IN-08 | 1.000.000 |
| **Tổng** | | | **11.000.000 VND** |

NV-DUYET kiểm tra và phê duyệt trước khi gửi.

Diễn biến:

- 09:00: ACK-08 xác nhận ngân hàng đã nhận tệp; cả hai lệnh vẫn chờ kết quả.
- 09:03: P1 mất phản hồi; P2 bị trả do sai mã người thụ hưởng.
- 09:10: BK-81 ghi nợ 10.000.000 cho P1.
- 10:00: mã VC-01 được sửa và duyệt lô PAY-08R chỉ có P2R tham chiếu P2.
- 10:15: BK-82 ghi nợ 1.000.000 cho P2R; cùng thông báo BK-82 được gửi lại.

**Yêu cầu:**

1. Phân loại trạng thái PAY-08, P1 và P2 tại từng mốc thời gian.
2. Giải thích vì sao ACK-08 không đủ để clearing hóa đơn.
3. Nêu bằng chứng cần dùng để kết luận P1 đã thanh toán và giải thích vì sao không được gửi lại P1.
4. Phân bổ 10.000.000 của P1 cho IV-81 và IV-82.
5. Thiết kế quan hệ giữa P2, P2R, PAY-08R và IN-08.
6. Xác định dữ liệu cần kiểm tra trước khi phê duyệt PAY-08R.
7. Xử lý thông báo BK-82 được gửi lại để không tạo bút toán hoặc clearing trùng.
8. Tính tổng số dòng ghi nợ duy nhất, tổng chi và số dư còn mở của ba hóa đơn.
9. Đưa ra ít nhất sáu test case bổ sung và bằng chứng cần lưu.
10. Nêu điều kiện để đóng payment group và nghiệm thu lô.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- 09:00: batch đã nhận ACK; P1 và P2 chưa có kết quả cuối.
- 09:03: P1 UNKNOWN_OUTCOME; P2 REJECTED.
- 09:10: BK-81 xác nhận P1 đã ghi nợ 10.000.000; không retry P1.
- Phân bổ P1: IV-81 là 6.000.000; IV-82 là 4.000.000.
- P2 không thanh toán IN-08; giữ hóa đơn mở 1.000.000.
- PAY-08R chỉ có P2R tham chiếu P2 và IN-08; phải được phê duyệt sau khi sửa/xác minh mã người thụ hưởng.
- BK-82 xác nhận P2R ghi nợ 1.000.000; thông báo lặp phải được deduplicate theo statement line/bank transaction identity.
- Có hai dòng ghi nợ duy nhất: BK-81 10.000.000 và BK-82 1.000.000; tổng chi 11.000.000.
- IV-81, IV-82 và IN-08 còn mở bằng 0; P2 vẫn giữ lịch sử REJECTED, P2R là lệnh hoàn tất.
- Đóng payment group khi payment, bank statement, AP clearing và tổng kiểm soát đều khớp, không có unknown outcome hoặc duplicate chưa xử lý.

</details>

## 18. Hồ sơ bàn giao và checklist

### 18.1. Hồ sơ cần lưu

1. Payment proposal PAY-08 và danh sách hóa đơn.
2. Bằng chứng maker-checker: NV-LAP lập, NV-DUYET kiểm tra/phê duyệt.
3. File gửi và ACK-08.
4. Reject response của P2 và reason code.
5. Bằng chứng tra cứu P1 và sao kê BK-81.
6. Bảng phân bổ P1 cho IV-81/IV-82.
7. Bằng chứng xác minh mã người thụ hưởng VC-01.
8. Approval record PAY-08R và quan hệ P2R tham chiếu P2.
9. File gửi PAY-08R và phản hồi tương ứng.
10. Sao kê BK-82 và log thông báo được gửi lại.
11. Báo cáo deduplication và đối soát hai dòng ghi nợ.
12. AP clearing report cho IV-81, IV-82 và IN-08.
13. Exception register, người xử lý và thời điểm đóng.
14. Biên bản nghiệm thu của Finance/Treasury/Integration/QA.

### 18.2. Checklist nghiệm thu

- [ ] PAY-08 có hai payment instruction P1/P2 và tổng 11.000.000 VND.
- [ ] NV-LAP và NV-DUYET là hai vai trò độc lập.
- [ ] ACK-08 được lưu là xác nhận nhận tệp, không phải xác nhận thanh toán.
- [ ] P1 mất phản hồi được tra cứu qua ngân hàng/sao kê trước khi retry.
- [ ] BK-81 khớp P1, NCC-08, IV-81 và IV-82.
- [ ] P1 chỉ có một bank debit và hai invoice allocation tổng 10.000.000.
- [ ] P2 được giữ trạng thái REJECTED, IN-08 chưa clearing trước khi có P2R.
- [ ] Mã VC-01 được xác minh và PAY-08R được duyệt.
- [ ] PAY-08R chỉ chứa P2R, không gửi lại P1.
- [ ] P2R tham chiếu P2 và IN-08.
- [ ] BK-82 khớp P2R với số tiền 1.000.000.
- [ ] Thông báo BK-82 gửi lại không tạo bank transaction, journal hoặc clearing mới.
- [ ] Có đúng hai dòng sao kê ghi nợ duy nhất, tổng 11.000.000.
- [ ] IV-81, IV-82 và IN-08 được tất toán đúng một lần.
- [ ] Không còn UNKNOWN_OUTCOME hoặc exception chưa có owner.
- [ ] Log và hồ sơ không chứa thông tin ngân hàng thật ngoài phạm vi được phép.

**Điểm cần ghi nhớ:** nghiệm thu PAY-08 không dựa vào ACK của tệp hay tổng số tiền đã lập. Phải chứng minh P1 thực sự được ghi nợ qua BK-81, P2 bị từ chối và chỉ được thay bằng P2R đã duyệt, P2R được ghi nợ qua BK-82, còn thông báo lặp không tạo tác động lần hai. Khi đối chiếu đủ payment instruction, hóa đơn AP, sao kê và bút toán, doanh nghiệp chứng minh được hai nghĩa vụ đã thanh toán đúng một lần với tổng chi 11.000.000 VND.




