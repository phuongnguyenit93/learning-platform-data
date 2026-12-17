# Theo dõi lệnh chi từ đề xuất thanh toán đến xác nhận ngân hàng và sao kê

## 1. Mục tiêu, phạm vi và tình huống thực hành

Một lệnh chi đi qua nhiều hệ thống và nhiều loại trạng thái. Đề xuất thanh toán có thể đã được duyệt, chứng từ FI có thể đã post, tệp có thể đã được nhận, nhưng ngân hàng chưa thực hiện. Ngược lại, ngân hàng có thể đã ghi nợ trong khi phản hồi trạng thái bị chậm hoặc chưa được gắn đúng vào SAP.

Bài học thuộc SAP_FUNCTIONAL, tập trung vào nối dữ liệu chủ, chứng từ công nợ, payment run/batch, message, kết quả từng lệnh và sao kê. Người học cần xác định chính xác khoản nào chỉ mới được đề nghị, khoản nào được duyệt, khoản nào chưa rõ kết quả, khoản nào bị trả và khoản nào đã được đối chiếu.

Sau bài học, người học cần:

- Phân biệt proposal, payment document, payment batch, payment medium, thông báo truyền nhận, bank status và statement.
- Theo dõi từng lệnh trong một batch có kết quả hỗn hợp.
- Giữ quan hệ giữa invoice, payment instruction, lần gửi sửa và dòng ngân hàng.
- Xử lý mất phản hồi bằng tra cứu, không tự coi timeout là thất bại để chi lại.
- Hiểu yêu cầu mở lại/điều chỉnh công nợ khi một payment không thành công, tùy chứng từ FI đã có.
- Kiểm chứng số tiền chi duy nhất, clearing và số dư tiền, tránh post lại thông báo trùng.

Bài dùng **PRACTICE_CONTEXT thuong-mai, TM-08**. Phạm vi là TM01, tháng 06/2026, giờ Việt Nam, chốt sổ 23:59 ngày 30/06/2026. Ca chính dùng VND; thuế, chiết khấu và chênh lệch tỷ giá bằng 0.

Trọng tâm thực hành là **mô phỏng PAY-08 ngày 18/06**. Chỉ dùng tệp giả lập trong môi trường thử, không đưa tài khoản thật vào dữ liệu thử. Bài dựng luồng và kết quả kỳ vọng từ dữ kiện; nó không khẳng định đã chạy một quy trình SAP thực tế. Khi thực hành trên hệ thống, ghi lại sản phẩm, release, cấu hình, chứng từ và thời điểm đã kiểm chứng.

Không cộng các nhánh độc lập về thuế, IC-08, tín dụng, chiếc cuối hoặc vốn lưu động vào PAY-08. Các số công nợ và tiền dùng ở đây lấy đúng phần liên quan của ca chính.

## 2. Những mốc có ý nghĩa khác nhau

### 2.1. Chuỗi kiểm soát

~~~text
Chứng từ đủ điều kiện
       |
       v
Payment proposal và xử lý exception
       |
       v
Payment run / payment document / batch theo cấu hình
       |
       v
Phê duyệt cần thiết trước khi gửi
       |
       v
Payment medium và message outbound
       |
       v
ACK truyền nhận / phản hồi ngân hàng từng lệnh
       |
       v
Thực hiện hoặc từ chối / kết quả còn chưa rõ
       |
       v
Bank statement + FI posting + clearing + đối chiếu
~~~

Đây là chuỗi mốc kiểm soát, không phải khẳng định một thứ tự tạo chứng từ kỹ thuật duy nhất. Thời điểm post payment document, tạo BCM batch và tạo payment medium phụ thuộc giải pháp và cấu hình.

Ví dụ trong các luồng có BCM, payment document có thể đã tồn tại trước khi batch hoàn tất approval và payment medium cuối được tạo. Không suy mọi hệ thống chỉ ghi FI sau khi ngân hàng xác nhận.

### 2.2. Ý nghĩa của từng mốc

| Mốc | Có thể kết luận | Chưa được tự kết luận |
|---|---|---|
| Proposal created | Có danh sách đề nghị và exception theo selection | Đã chi tiền |
| Proposal được kiểm tra | Những item dự kiến được chấp nhận theo kiểm soát hiện tại | Ngân hàng đã nhận lệnh |
| Payment document posted | FI đã ghi nhận nghiệp vụ theo luồng | Bank execution đã thành công |
| Batch approved | Người có quyền đã duyệt nội dung/phạm vi cần gửi | Tệp đã tới ngân hàng hoặc tiền đã ghi nợ |
| Payment medium created | Có đầu ra thanh toán theo format | Ngân hàng đã nhận và chấp nhận từng lệnh |
| Message sent/technical receipt | Kênh truyền đã đạt một mốc xác định | Mọi instruction đã thực hiện |
| Bank accepted instruction | Có phản hồi ngân hàng chấp nhận ở mức được định nghĩa | Đã đối chiếu statement hoặc đã nhận tiền ở bên thụ hưởng |
| Statement có debit đúng | Có bằng chứng ngân hàng ghi nợ tài khoản theo dòng đó | FI đã post/clearing đầy đủ nếu bước xử lý chưa xong |
| Statement post và clearing đúng | Các khoản liên quan đã được hạch toán/ghép theo chứng từ | Những lệnh khác trong batch cũng thành công |

Không thay thế mọi cột trạng thái bằng một nhãn “Paid”. Cần biết nhãn đó được tạo từ nguồn nào.

### 2.3. Ba trục trạng thái cần đọc song song

| Trục | Ví dụ trạng thái cần quản lý |
|---|---|
| Nghiệp vụ và phê duyệt | Đề nghị, cần sửa, chờ duyệt, được duyệt, bị từ chối |
| Truyền nhận và ngân hàng | Chưa gửi, đã gửi, đã nhận tệp, chưa rõ, ngân hàng từ chối, có xác nhận thực hiện |
| Kế toán và đối chiếu | Chưa post, payment đã post, invoice đã clearing, đã mở lại, statement chưa post, clearing ngân hàng hoàn tất |

Một invoice có thể đã clearing ở FI trong khi lệnh đang chờ ngân hàng. Trạng thái đó cần được phản ánh ở payment/clearing account và màn hình theo dõi, không được gọi nhầm là bằng chứng tiền đã rời ngân hàng.

## 3. Các đối tượng và khóa theo dõi

### 3.1. Một lệnh có thể trả nhiều invoice

Trong PAY-08, P1 trả IV-81 và IV-82 cho NCC-08. Một bank debit 10.000.000 giải quyết hai invoice 6.000.000 và 4.000.000.

Không tìm đúng một invoice bằng amount 10.000.000 rồi kết luận dữ liệu thiếu. Cần quan hệ một payment — nhiều invoice.

P2 và P2R cùng hướng tới IN-08 nhưng là hai lần xử lý khác nhau của cùng nghĩa vụ: P2 bị trả; P2R là lần sửa được duyệt lại. Không tạo invoice IN-08 mới cho P2R.

### 3.2. Bộ khóa cần giữ

| Cấp | Dữ liệu theo dõi |
|---|---|
| Công nợ | Company code, supplier/payee, fiscal year, accounting document/item và invoice reference |
| Payment run | Run date, identification, paying company code, selection và log |
| Batch | Batch ID/UUID, số item, currency, tổng, người lập/duyệt và phiên bản nội dung |
| Instruction | Mã lệnh, người hưởng, invoice references, amount/currency, original/root reference |
| Lần gửi | Message/file ID, thời gian gửi, format/version và nội dung gắn với approval |
| Bank status | Original message/payment/instruction references, status/reason, thời gian sự kiện và nhận |
| Statement | Bank account, statement/item identity, bank transaction reference, date, amount/currency |
| FI kết quả | Payment/statement/clearing/reversal documents và ngày hạch toán/clearing |

Tên khóa cụ thể tùy format, ngân hàng và hệ thống. Không mặc định số invoice là đủ để tra mọi payment. Một invoice có thể được trả từng phần hoặc có nhiều lần xử lý không thành công.

### 3.3. Không dùng một khóa cho mọi mục đích

Message ID nhận diện một lần trao đổi; instruction ID nhận diện lệnh theo hợp đồng tích hợp; root reference nối lịch sử nghiệp vụ. Chúng có quan hệ nhưng không phải cùng một trường.

Một notification được gửi lại có thể có message envelope mới nhưng cùng bank transaction/statement item. Nếu chỉ chống trùng theo message ID, hệ thống vẫn có thể ghi cùng debit thêm lần nữa.

Ngược lại, hai giao dịch cùng amount và currency không tự là duplicate. Cần đúng reference và phạm vi tài khoản.

### 3.4. Mẫu dữ liệu giả lập tối thiểu

Các dòng dưới đây chỉ minh họa trường dữ liệu của bài, không phải format ngân hàng chuẩn để gửi thật:

~~~text
batch_id|instruction_id|payee|invoice_refs|amount|currency|root_reference
PAY-08|P1|NCC-08|IV-81;IV-82|10000000|VND|P1
PAY-08|P2|VC-01|IN-08|1000000|VND|P2
PAY-08R|P2R|VC-01|IN-08|1000000|VND|P2
~~~

Tên người hưởng VC-01 đúng trên dòng không chứng minh mã thụ hưởng trong payload đã đúng. P2 bị trả vì mã đó sai theo dữ kiện; phải kiểm tra field thực tế và nguồn mapping.

Không bổ sung số tài khoản thật để làm tệp thử “giống thật hơn”. Tài khoản thử TK08 và các định danh giả lập của bối cảnh là dữ liệu học tập.

## 4. Những kiểm tra trước đề xuất và trước gửi

### 4.1. Điều kiện công nợ và dữ liệu đối tác

Trong TM-08:

- IV-81 là invoice đúng cho 60 chiếc, 6.000.000.
- IV-82 cho 40 chiếc, 4.000.000.
- IN-08 của VC-01 là cước mua 1.000.000.
- Cước bán của VC-02 được chấp nhận 1.100.000 nhưng chưa chi trong ca.
- Hồ sơ đổi ngân hàng NCC-08 bị bác; tiếp tục dùng tài khoản cũ đã xác minh.
- Khóa thanh toán được kiểm soát độc lập tới khi kiểm soát viên xác minh qua đầu mối đã đăng ký ngày 16/06.
- Người đề nghị không được tự gỡ khóa.

Không nhầm việc cho phép nhận nốt PO-08 với việc tự động mở quyền mua mới hoặc tự gỡ khóa thanh toán. Trước PAY-08 ngày 18/06, cần bằng chứng kiểm soát ngày 16/06 đã được hoàn tất đúng thẩm quyền và dữ liệu ngân hàng có hiệu lực vẫn là dữ liệu được xác minh.

Nếu chưa có bằng chứng cần thiết hoặc một block vẫn còn áp dụng, proposal phải được xử lý như exception theo cấu hình; không tự bỏ block để đạt tổng 11 triệu.

### 4.2. Nội dung cần đọc trên proposal

| Nội dung | Câu hỏi |
|---|---|
| Company code/phạm vi | Có đúng TM01 và bộ invoice cần chi không? |
| Supplier/payee | NCC-08 và VC-01 có đúng chủ thể không? |
| Item/amount | IV-81 6 triệu, IV-82 4 triệu, IN-08 1 triệu có đúng không? |
| Block/exception | Có item bị khóa hoặc thiếu dữ liệu cần xử lý không? |
| Payment method/currency | Đúng phương thức và VND theo ca không? |
| Bank/payee details | Đúng nguồn tiền và tài khoản/mã hưởng đã xác minh không? |
| Ngày | Dữ liệu kỳ, payment date và điều kiện đến hạn có phù hợp không? |
| Trùng lặp | Item đã nằm trong payment khác hoặc đã được thanh toán chưa? |

Bối cảnh không cung cấp toàn bộ payment terms hoặc ngày đến hạn trong hệ thống. Khi thực hành, phải đọc chúng; không tự bịa ngày để ép item được chọn.

Manage Automatic Payments cho phép xem proposal/payment status và log kiểm tra payment method, house bank information cùng các danh sách liên quan; xem [Manage Automatic Payments](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/45698054f87c033de10000000a441470.html).

### 4.3. Kiểm soát proposal khác phê duyệt gửi ngân hàng

Một proposal hợp lệ về selection chưa thay approval gửi batch. NV-LAP lập PAY-08; NV-DUYET kiểm tra và phê duyệt tổng 11.000.000 trước gửi theo dữ kiện.

Approval cần gắn đúng nội dung và phiên bản. Nếu sửa amount, payee, beneficiary code hoặc danh sách lệnh sau duyệt, phải xác định lại yêu cầu duyệt trước khi gửi; không dùng bằng chứng duyệt payload cũ cho payload đã đổi.

Với PAY-08R lúc 10:00, phải duyệt riêng nội dung chỉ có P2R 1.000.000 sau sửa mã VC-01. Không coi approval ban đầu của cả PAY-08 là đủ cho lần sửa bất kỳ.

### 4.4. Tổng kiểm soát trước gửi

| Chỉ tiêu PAY-08 ban đầu | Giá trị |
|---|---:|
| Invoice được giải quyết | 3: IV-81, IV-82, IN-08 |
| Người hưởng | 2: NCC-08, VC-01 |
| Instruction ban đầu | 2: P1, P2 |
| P1 | 10.000.000 VND |
| P2 | 1.000.000 VND |
| Tổng batch | 11.000.000 VND |
| Cước VC-02 trong batch | 0 |

Không gọi số invoice 3 là số instruction 3. Không thêm VC-02 vào PAY-08 vì nó cũng là nhà vận chuyển; VC-01 và VC-02 là hai nghĩa vụ khác nhau.

## 5. Theo dõi trong SAP và tầng kết nối

### 5.1. Công cụ theo từng câu hỏi

| Câu hỏi | Công cụ/nhóm màn hình phù hợp theo phiên bản |
|---|---|
| Item nào được đề xuất, item nào exception? | Manage Automatic Payments/Revise Payment Proposals hoặc chức năng GUI tương ứng |
| Payment document nào đã có? | Payment list và journal/supplier line items |
| Batch đang chờ ai duyệt? | Monitor Payments, approval/workflow inbox theo giải pháp |
| File/payment medium đã tạo chưa? | Manage Payment Media và log |
| Message đã đi/đến đâu? | Manage Bank Messages/connector monitor khi dùng MBC |
| Bank status chứa reference/reason gì? | Batch/item detail, incoming status messages và payload được cấp quyền |
| Statement đã post/clearing tới đâu? | Statement item, Reprocess Bank Statement Items và G/L open items |

Không dùng một màn hình thay mọi bằng chứng. Chức năng và tên app phụ thuộc giải pháp được triển khai.

### 5.2. Batch status và item status

Monitor Payments có thể hiển thị trạng thái batch và từng payment ở các mốc như tạo batch, approval, tạo medium, accepted by bank và statement received. SAP phân biệt các mốc này trong [Monitor Payments](https://help.sap.com/docs/s4hana-cloud-best-practices/accounts-payable-j60-pl/monitor-payments).

Một batch có P1 chưa rõ và P2 rejected cần được drill-down. Header không thể chứng minh cả hai item đã chi đủ.

Tên trạng thái dùng trong các bảng TM-08 của bài là diễn giải nghiệp vụ, không phải danh sách mã SAP bắt buộc. Khi chạy thử, ghi lại nhãn/mã thực và mapping external→internal của hệ thống.

### 5.3. Kết nối không thay kết quả nghiệp vụ

Connector/MBC có thông tin về message nhận được, chuyển tới ngân hàng và thông tin phản hồi. Manage Bank Messages hỗ trợ xem message processing status và log theo phạm vi được cấp quyền; xem [Connector for SAP Multi-Bank Connectivity](https://help.sap.com/docs/r/e200555127f24878bed8d1481c9d5a0b/LATEST/en-US/aeee1a7fdff645e586d42fafdc2268eb.html).

Status “đã được connector nhận” hoặc “đã forward” không tự là bank settlement. Trong TM-08, ý nghĩa ACK-08 đã được cho rõ là xác nhận nhận tệp; cả hai lệnh vẫn chờ kết quả.

### 5.4. Message type và mapping

Trong các tích hợp được hỗ trợ, pain.002 có thể được chuyển sang BCM để tìm và cập nhật batch; MBC_STATUS là thông điệp tình trạng kết nối và chuyển tiếp. Bank statement là loại bằng chứng khác. SAP mô tả trong [Automatically Processed Message Types](https://help.sap.com/docs/CONNECTOR_FOR_SAP_MULTI-BANK_CONNECTIVITY/0145dc921a3743cbbfab61ee5fc03a47/08fe0fa3e2514f878a0251076aebf43c.html?locale=en-US).

Không áp một mã từ format khác vào nội bộ chỉ theo tên gần giống. Cần status code, reason text, cấp file/item, original reference và cấu hình mapping đúng phiên bản/ngân hàng.

Khi nhận notification nhưng batch không đổi như mong đợi, kiểm tra incoming status/reference và mapping; SAP nêu cách phân tích tại [Display Incoming Status Messages](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e200555127f24878bed8d1481c9d5a0b/5a7ad0531d8b4208e10000000a174cb4.html).

## 6. TM-08: theo đúng diễn biến PAY-08

### 6.1. Bộ chứng từ và nghĩa vụ chi

| Lệnh gốc | Người hưởng | Invoice | Số tiền |
|---|---|---|---:|
| P1 | NCC-08 | IV-81 + IV-82 | 10.000.000 |
| P2 | VC-01 | IN-08 | 1.000.000 |
| Tổng PAY-08 | | | 11.000.000 VND |

IV-81 6.000.000 và IV-82 4.000.000 chỉ được thanh toán một lần cho tổng 10.000.000. P2/P2R cùng giải quyết IN-08 1.000.000, không phải hai invoice cước.

Cước VC-02 1.100.000 vẫn chưa chi trong ca. Không đưa nó vào PAY-08 hoặc dùng nó để đối ứng phần P2 bị trả.

### 6.2. Trước 09:00 ngày 18/06

NV-LAP lập lô hai lệnh và kiểm tra dữ liệu thử. NV-DUYET kiểm tra tổng 11 triệu, đúng người hưởng, invoice references, VND và dữ liệu thụ hưởng có hiệu lực, rồi phê duyệt trước gửi.

Điểm kiểm chứng:

- Có bằng chứng approval của đúng payload/phiên bản.
- Lô chỉ có P1/P2.
- P1 tham chiếu đủ IV-81/IV-82.
- P2 tham chiếu IN-08.
- Không có lệnh đã gửi thành công khác cho cùng nghĩa vụ.
- Dữ liệu NCC-08 vẫn theo tài khoản cũ đã xác minh; không áp đề nghị đổi bị bác.

Nếu payment document đã được tạo trong FI ở giai đoạn này, vẫn phải theo dõi tới kết quả ngân hàng. Bài sẽ minh họa riêng mô hình FI ở phần sau.

### 6.3. 09:00 — ACK-08 xác nhận đã nhận tệp

Theo dữ kiện, **cả hai dòng còn chờ kết quả**. Không chuyển cả P1/P2 thành “đã chi” hoặc “đã đối chiếu” chỉ từ ACK-08.

| Đối tượng | Điều đã biết lúc 09:00 |
|---|---|
| PAY-08 | Tệp đã được nhận theo ACK-08 |
| P1 | Chưa có kết quả thực hiện được xác nhận trong dữ kiện này |
| P2 | Chưa có kết quả thực hiện được xác nhận trong dữ kiện này |
| Statement debit duy nhất đã chứng minh ở mốc này | Chưa có dòng BK-81/BK-82 trong chuỗi được cung cấp |

“Chưa có bằng chứng debit tại mốc này” không đồng nghĩa ngân hàng chắc chắn chưa xử lý. Nó chỉ là giới hạn thông tin hiện có của người theo dõi.

### 6.4. 09:03 — P1 mất phản hồi, P2 bị trả

Hai item phải được tách:

| Lệnh | Dữ kiện | Kết luận đúng | Bước tiếp |
|---|---|---|---|
| P1 | Mất phản hồi | Kết quả chưa rõ, không tự là rejected | Tra cứu theo mã gốc và các reference liên quan |
| P2 | Bị trả vì sai mã thụ hưởng | Có kết quả từ chối cho lần P2 | Giữ/mở lại IN-08, sửa đúng nguồn và chuẩn bị duyệt lại riêng |

Không gửi lại cả PAY-08. P1 có thể đang thực hiện hoặc đã thực hiện dù phản hồi bị mất. Một lần gửi mới với ID khác có thể bị ngân hàng hiểu là yêu cầu chi thêm.

IN-08 còn mở ở mốc này theo yêu cầu của ca. Nếu FI chưa từng clearing IN-08 thì giữ nguyên. Nếu đã clearing từ payment run, cần xử lý mở lại/đảo đúng chứng từ payment của P2 theo chức năng và cấu hình, không chạm phần P1 chỉ vì cùng batch.

Sai mã VC-01 không phải bằng chứng phải sửa tài khoản NCC-08 hoặc tự gỡ block của NCC-08. Hai vấn đề có đối tượng và nguyên nhân riêng.

### 6.5. Tra cứu P1 theo mã gốc

Người theo dõi lần theo:

~~~text
TM01
  -> PAY-08
  -> P1
  -> IV-81 và IV-82
  -> outbound message/payment references
  -> bank status/query result
  -> statement debit nếu đã có
~~~

Dùng mã gốc để tránh biến truy vấn thành một payment mới. Ghi thời điểm tra cứu, nguồn trả lời và kết quả.

Nếu chưa có kết quả cuối, giữ trạng thái chưa rõ và owner theo dõi. Timeout tạo nhu cầu điều tra/tra cứu; nó không tự cấp cơ sở chi lại.

### 6.6. 09:10 — BK-81 ghi nợ 10.000.000 cho P1

BK-81 là bằng chứng ngân hàng ghi nợ P1 đúng 10 triệu. Đối chiếu tới hai invoice NCC-08:

~~~text
IV-81 6.000.000 + IV-82 4.000.000 = P1 10.000.000
~~~

Cần đúng người hưởng, currency, tài khoản chi và reference. Một dòng 10 triệu không được ghép sang một nghĩa vụ khác chỉ vì cùng amount.

Kết quả:

- P1 có một bank debit duy nhất.
- Không phát sinh P1R hoặc một lần chi lại P1 trong ca.
- P2 vẫn giữ lịch sử rejected, IN-08 chưa được xem là ngân hàng đã trả.
- Tổng debit đã xác nhận qua statement trong chuỗi tới 09:10 là 10 triệu.

P1 có kết quả thực hiện rõ dù phản hồi trước đó đã mất. Không chờ sửa riêng thông báo cũ rồi mới thừa nhận bằng chứng BK-81.

### 6.7. 10:00 — PAY-08R chỉ chứa P2R

Sau sửa mã thụ hưởng VC-01, NV-DUYET duyệt lô PAY-08R chỉ có P2R 1 triệu, tham chiếu P2. Vẫn dùng IN-08; không lập invoice mới.

| Thuộc tính | Giá trị cần giữ |
|---|---|
| Batch mới của lần sửa | PAY-08R |
| Instruction của lần sửa | P2R |
| Root/original reference | P2 |
| Người hưởng | VC-01 |
| Invoice | IN-08 |
| Amount/currency | 1.000.000 VND |
| P1 có trong lô sửa không? | Không |

Lịch sử P2 rejected phải còn. Không sửa dòng cũ thành “thành công” rồi mất dấu lý do và lần sửa.

Tổng 11 triệu đã được duyệt ban đầu không thay thế việc kiểm tra lại payload đã sửa. Approval mới phải đúng P2R và số tiền 1 triệu.

### 6.8. 10:15 — BK-82 ghi nợ 1.000.000 cho P2R và được gửi lại

BK-82 được ghi nhận như **một** bank debit 1 triệu. Thông báo gửi lại không tạo bank debit hoặc statement FI posting thứ hai.

| Quan sát | Diễn giải |
|---|---|
| Có notification BK-82 lần đầu | Nhận diện giao dịch mới và xử lý đúng một lần |
| Nhận lại cùng thông báo BK-82 | Nhận diện là cùng sự kiện/giao dịch đã xử lý |
| Số bank debit duy nhất của P2R | 1 |
| Amount debit kinh tế của P2R | 1.000.000 |
| Số invoice IN-08 | Vẫn 1 |
| Trạng thái P2 gốc | Lịch sử bị từ chối được giữ |

Bằng chứng kỹ thuật có thể lưu nhiều lần nhận, nhưng tác động kế toán và trạng thái nghiệp vụ chỉ phản ánh giao dịch gốc một lần. Cơ chế chống trùng phải được kiểm chứng theo format, import và connector đang dùng; không chỉ dựa vào việc người dùng nhớ không bấm Post lần hai.

### 6.9. Bảng theo dõi kết quả từng mốc

| Thời điểm 18/06 | P1 | P2 gốc | P2R | Debit duy nhất đã có bằng chứng trong chuỗi |
|---|---|---|---|---:|
| Trước gửi | Được duyệt trong PAY-08 | Được duyệt trong PAY-08 | Chưa có | Chưa có BK-81/BK-82 |
| 09:00 | Chờ kết quả | Chờ kết quả | Chưa có | Chưa có BK-81/BK-82 |
| 09:03 | Chưa rõ, tra cứu mã gốc | Rejected | Chưa có | Chưa có BK-81/BK-82 |
| 09:10 | BK-81 xác nhận debit | Rejected | Chưa có | 10.000.000 |
| 10:00 | Đã xác nhận, không gửi lại | Rejected, giữ lịch sử | Đã sửa và duyệt riêng | 10.000.000 |
| 10:15 | Không đổi | Giữ lịch sử | BK-82 xác nhận một debit | 11.000.000 |
| Nhận lại BK-82 | Không đổi | Không đổi | Không post thêm | 11.000.000 |

Header PAY-08 ban đầu không cần bị viết lại như thể P2 chưa từng bị từ chối. Việc hoàn thành nghĩa vụ của ca được xác nhận bằng P1 và lần sửa P2R, đồng thời giữ lịch sử lần thất bại.

## 7. Minh họa quan hệ với chứng từ FI

### 7.1. Giả định mô hình kế toán của phần minh họa

Bối cảnh không quy định payment document FI được tạo chính xác ở mốc kỹ thuật nào. Để thấy rõ quan hệ, phần này chọn mô hình:

1. Payment run đã post cho P1/P2 qua outgoing clearing trước khi nhận kết quả ngân hàng.
2. Khi P2 bị từ chối trước debit, chứng từ payment liên quan P2 được xử lý mở lại/đảo đúng cách để IN-08 còn mở.
3. P1 chỉ được đối ứng clearing với BK-81.
4. P2R được post theo nghĩa vụ IN-08 sau khi đủ điều kiện và duyệt.
5. BK-82 chỉ đối ứng một lần.

Đây là mô hình giải thích, không bổ sung một lần ngân hàng chi hay nhận tiền ngoài nhật ký TM-08. Nếu hệ thống thực chưa post payment cho P2, không đảo một chứng từ không tồn tại; kiểm tra log/document trước thao tác.

Dùng BANK_MAIN cho tài khoản tiền chính và BANK_OUT cho tài khoản trung gian chi. Không có thuế, phí ngân hàng hoặc tỷ giá phát sinh thêm trong phần này.

### 7.2. Công nợ trước lô

| Đối tác/nghĩa vụ | Phải trả |
|---|---:|
| NCC-08: IV-81 + IV-82 | 10.000.000 |
| VC-01: IN-08 | 1.000.000 |
| VC-02: cước bán được chấp nhận, chưa chi | 1.100.000 |

PAY-08 chỉ giải quyết hai hàng đầu. Việc chi tiền không tạo lại chi phí mua hàng hoặc cước mua; các invoice và phân bổ giá trị đã có nghiệp vụ riêng.

### 7.3. Payment document của P1/P2 qua clearing

P1:

| Nợ | Có | Số tiền |
|---|---|---:|
| NCC-08/phải trả | BANK_OUT | 10.000.000 |

P2, nếu đã post theo mô hình:

| Nợ | Có | Số tiền |
|---|---|---:|
| VC-01/phải trả IN-08 | BANK_OUT | 1.000.000 |

BANK_OUT Có 11 triệu; BANK_MAIN chưa giảm do riêng hai dòng này của mô hình. Invoice có thể đã clearing kế toán, nhưng kết quả bank chưa được khẳng định.

Không nói “ngân hàng đã chi 11 triệu” chỉ vì payment list hoặc AP line item thể hiện payment document đã post.

### 7.4. P2 rejected: mở lại đúng nghĩa vụ

Nếu P2 đã clearing IN-08, dùng xử lý chuẩn để reset/reverse theo trạng thái và cấu hình. Logic hoàn lại tác động FI của payment P2 là:

| Nợ | Có | Số tiền |
|---|---|---:|
| BANK_OUT | VC-01/phải trả IN-08 | 1.000.000 |

Kết quả mong đợi: IN-08 mở 1 triệu; BANK_OUT còn Có 10 triệu thuộc P1; BANK_MAIN chưa có debit cho P2 nên không tạo một dòng tiền vào 1 triệu gọi là “hoàn”.

Từ chối trước chi khác hoàn tiền sau khi ngân hàng đã debit. Nếu có debit rồi return thực tế, cần cả dòng debit/return và quy trình khác tương ứng.

SAP có kịch bản xử lý payment rejection pain.002 làm các item liên quan mở lại; hành vi phải được kiểm tra đúng scope/cấu hình, không suy mọi status rejected đều tự mở FI giống nhau. Xem [pain.002 Format – Bank Integration with File Interface](https://help.sap.com/docs/s4hana-cloud-best-practices/bank-integration-with-file-interface-1eg-ch/pain-002-format?locale=en-US&state=PRODUCTION&version=2608).

### 7.5. BK-81 đối ứng P1

| Nợ | Có | Số tiền |
|---|---|---:|
| BANK_OUT | BANK_MAIN | 10.000.000 |

BANK_OUT của P1 được clearing với đúng payment document. Hai invoice NCC-08 không được ghi giảm thêm một lần nếu chúng đã được payment document xử lý.

Statement confirms debit của P1 không có nghĩa cần post thêm Nợ NCC-08/Có BANK_MAIN bên cạnh cả payment và statement clearing ở trên. Đó có thể là trả trùng nếu không giải quyết chuỗi cũ.

### 7.6. P2R và BK-82

Payment P2R theo nghĩa vụ IN-08 đã mở:

| Nợ | Có | Số tiền |
|---|---|---:|
| VC-01/phải trả IN-08 | BANK_OUT | 1.000.000 |

BK-82:

| Nợ | Có | Số tiền |
|---|---|---:|
| BANK_OUT | BANK_MAIN | 1.000.000 |

Nhận lại BK-82: không thêm bút toán tiền hoặc clearing mới cho cùng giao dịch. Kiểm tra hệ thống nhận diện đúng entry đã có.

Sau đó NCC-08 và VC-01 hết phải trả trong ca; VC-02 còn 1.100.000.

### 7.7. Bảng vận động tài khoản trung gian và tiền

Theo mô hình minh họa, trước chi của PAY-08 tổng tiền ca là 20 triệu:

| Sau bước | BANK_MAIN, triệu | BANK_OUT có dấu: Nợ dương/Có âm | IN-08 mở, triệu |
|---|---:|---:|---:|
| Trước payment | 20 | 0 | 1 |
| Post P1/P2 | 20 | -11 | 0 nếu P2 đã clearing |
| Xử lý P2 rejected | 20 | -10 | 1 |
| BK-81 cho P1 | 10 | 0 | 1 |
| Post P2R | 10 | -1 | 0 theo payment |
| BK-82 lần duy nhất | 9 | 0 | 0 |
| Nhận lại BK-82 | 9 | 0 | 0 |

IN-08 mở ở 09:03 và sau đó được xử lý bởi P2R. Bảng này cho thấy kế toán payment và bank settlement là hai mốc, không thay thế nhau.

BANK_OUT balance 0 chưa đủ nếu còn các open item Nợ/Có chưa clearing. Cần document/date cho từng cặp P1↔BK-81 và P2R↔BK-82.

### 7.8. Cầu nối tiền của toàn ca tháng 6

PAY-08/PAY-08R có **tổng chi duy nhất 11 triệu**. RC-08 ngày 20/06 là thu khách 8 triệu, không phải một dòng chi hay một phần trong PAY-08.

Theo sổ tiền giản lược của TM-08:

~~~text
Tiền đầu kỳ = 20.000.000
Chi NCC-08 = 10.000.000
Chi VC-01  = 1.000.000
Thu RC-08  = 8.000.000

Dòng tiền thuần = 8.000.000 - 11.000.000 = -3.000.000
Tiền cuối kỳ = 20.000.000 - 3.000.000 = 17.000.000
~~~

Không gọi riêng hai dòng BK-81/BK-82 là toàn bộ giao dịch thu/chi của tháng. Không tự tạo một statement ID cho RC-08 khi dữ kiện chỉ cung cấp nghiệp vụ thu.

VC-02 chưa chi 1,1 triệu vẫn là phải trả cuối kỳ; không trừ vào tiền cuối kỳ chỉ vì invoice đã được chấp nhận.

## 8. Xử lý mất phản hồi, từ chối và gửi lại

### 8.1. Chưa rõ không phải rejected

| Tình trạng | Cách hiểu | Hành động có cơ sở |
|---|---|---|
| Chưa gửi và có log chắc chắn chưa chuyển | Chưa có lần gửi thành công theo bằng chứng | Xử lý lỗi gửi theo chức năng, giữ định danh và phê duyệt phù hợp |
| Đã gửi nhưng mất phản hồi | Có thể đang xử lý hoặc đã thực hiện | Tra cứu/correlation/statement, không tự chi lại |
| Bank rejected rõ trước debit | Lần đó không thành công theo dữ kiện | Sửa nguyên nhân và xử lý FI trước retry hợp lệ |
| Đã có statement debit đúng | Ngân hàng đã ghi nợ theo dòng | Đối chiếu và không gửi lại cùng nghĩa vụ |
| Debit đã có rồi có return | Một chuỗi debit/return mới cần xử lý | Theo quy trình returned payment, không coi như chưa từng gửi |

Timeout có thể cần cảnh báo và owner. SAP có cơ chế payment batch timeout khi chưa đạt trạng thái kế tiếp trong thời gian cấu hình; xem [Payment Batch Timeout](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/e7cbaad4303e4fde8e83a29117c84d6c.html).

Cảnh báo timeout hỗ trợ phát hiện, không tự là lệnh tái gửi hay bằng chứng tiền chưa ra.

### 8.2. Chọn đúng cấp gửi lại

PAY-08 có hai item, nhưng chỉ P2 được xác định rejected và cần sửa. Vì vậy PAY-08R chỉ có P2R.

Nếu gửi lại cả lô, P1 có thể bị xử lý thêm 10 triệu. Nếu đổi ID rồi cho rằng ngân hàng “sẽ biết là cùng lệnh”, có thể phá cơ chế chống trùng đã thỏa thuận.

Quy tắc retry phải xác định được: nguyên nhân, bằng chứng kết quả cũ, cấp item/file, ID của lần mới, original reference, nội dung được duyệt và tình trạng FI. Không dùng thao tác resend như một phép thử xem tiền có đi không.

### 8.3. Phân biệt tái xử lý kỹ thuật với lệnh chi mới

Một message đã đến nhưng handler lỗi có thể cần reprocess cùng dữ liệu. Một instruction bị rejected vì beneficiary sai cần sửa nội dung và duyệt lại theo quy trình. Hai việc không có cùng semantics.

Cần biết nút retry/resend/reprocess của công cụ thực hiện gì ở layer nào. Có thể chỉ gửi lại message, có thể tạo medium mới, hoặc có thể tạo payment mới. Đọc log và hướng dẫn phiên bản trước khi áp dụng.

### 8.4. Không xóa output để coi ngân hàng đã hủy

Reset một payment run lỗi, delete output hoặc xóa proposal là thao tác trong SAP theo điều kiện riêng. Nó không tự hủy một lệnh đã gửi tới ngân hàng.

SAP mô tả những bước khác nhau tùy payment document/payment order đã tồn tại trong [Resetting Unsuccessful Payments or Proposals](https://help.sap.com/docs/sap_s4hana_cloud/031c345485b84c8c94265be9ef61d3a8/26996f2bdf2f4dc0bbc318db34eeb203.html?q=payment+media).

Không dùng hướng dẫn xử lý job failed cho P1 đang chưa rõ kết quả bank mà chưa xác minh phạm vi. Nếu cần cancel tại ngân hàng, yêu cầu hủy và xác nhận hủy là các sự kiện riêng theo luồng được hỗ trợ.

### 8.5. Phản hồi đến muộn hoặc không đúng thứ tự

Lưu cả thời gian sự kiện và thời gian nhận. Một ACK cũ đến sau BK-81 không được tự hạ P1 từ đã có debit xác nhận thành chỉ mới nhận tệp.

Ngược lại, một return thực sự phát sinh sau debit là sự kiện mới có ý nghĩa, không được bỏ vì P1 từng thành công. Cần phân biệt duplicate/stale notification với thay đổi nghiệp vụ mới bằng reference, event type và thời gian.

## 9. Nhận thông báo nhiều lần nhưng ghi nhận giao dịch một lần

### 9.1. Phân biệt lần nhận và sự kiện ngân hàng

Với BK-82, có thể có nhiều dòng log tiếp nhận nhưng chỉ có một debit 1 triệu. Hai đại lượng cần được giữ riêng:

| Đại lượng | Cách đếm |
|---|---|
| Delivery/notification nhận được | Mỗi lần hệ thống nhận một thông báo |
| Business bank event duy nhất | Theo định danh statement entry/giao dịch và quan hệ nguồn |
| FI posting có hiệu lực | Chứng từ đã ghi nhận đúng sự kiện |
| Clearing có hiệu lực | Quan hệ ghép đúng các item liên quan |

Không xóa log nhận lại để bảng trông như chỉ nhận một lần. Có thể giữ bằng chứng delivery trùng nhưng không tạo thêm tác động kế toán.

### 9.2. Khóa chống trùng phải theo hợp đồng dữ liệu

Các trường nên được kiểm tra gồm bank account, statement number/item hoặc bank transaction reference, currency, amount, date và original payment reference. Bộ khóa thật phụ thuộc format và khả năng ngân hàng cung cấp.

Không tuyên bố “account + amount + ngày” luôn là khóa duy nhất. TM01 có thể có hai khoản 1 triệu hợp lệ trong cùng ngày. Cũng không chỉ dùng một message envelope ID nếu lần gửi lại cùng business event có envelope mới.

Trong ca, BK-82 đã được xác định là cùng thông báo/giao dịch được gửi lại. Kỳ vọng chức năng là lần nhận lại tìm được kết quả đã có và không post thêm.

### 9.3. Khi log và journal chưa đồng bộ trạng thái

Có tình huống xử lý bị ngắt sau khi journal đã tạo nhưng trước khi màn hình/log được cập nhật đầy đủ. Lần reprocess phải kiểm tra document/statement relation hiện có, không mặc định status chưa Completed nghĩa là chưa hạch toán.

Người kiểm chứng cần thấy:

1. Message/event gốc đã được nhận diện.
2. Chứng từ nào đã tạo, có hiệu lực hay đã đảo.
3. Item nào đã clearing.
4. Lần xử lý lại bổ sung bước còn thiếu nào.
5. Không có bank/main hoặc supplier posting mới trùng sự kiện.

Cách triển khai thuộc connector/import/ứng dụng theo release. Bài không khẳng định một cờ cấu hình đơn lẻ sẽ giải quyết mọi dạng duplicate.

### 9.4. Sai lầm post BK-82 lần thứ hai

Theo mô hình FI của phần 7, sau BK-82 đúng: BANK_MAIN 9 triệu, BANK_OUT 0. Nếu post lại cùng dòng Nợ BANK_OUT/Có BANK_MAIN 1 triệu:

~~~text
BANK_MAIN sai = 9 - 1 = 8 triệu
BANK_OUT sai = 0 + 1 = Nợ 1 triệu
~~~

Ngân hàng thực chỉ có hai debit tổng 11 triệu, nên main 8 triệu không khớp số 9 triệu sau chi theo mô hình.

Tổng main cộng clearing có dấu lại là 8 + 1 = 9. Vì vậy chỉ nhìn tổng bộ account có thể che lỗi main bị ghi giảm hai lần và clearing treo. Phải kiểm tra từng account và từng event.

Không tạo invoice cước 1 triệu mới để đối ứng phần BANK_OUT Nợ 1 triệu. Nguyên nhân là duplicate statement posting, không phải phát sinh cước.

### 9.5. Không chặn retry hợp lệ như chặn duplicate notification

P2R có cùng IN-08 và amount với P2 nhưng không phải bản thông báo BK-82 gửi lại. P2R là lần sửa đã được duyệt cho nghĩa vụ chưa được ngân hàng chi ở P2, có original reference P2.

Một quy tắc chỉ “invoice + amount trùng thì chặn tất cả” có thể làm không xử lý được P2R hợp lệ. Cần phân biệt:

- Nghĩa vụ invoice gốc.
- Attempt bị từ chối và tác động FI của nó.
- Attempt thay thế đã được duyệt.
- Notification lặp của một attempt đã thực hiện.

Nguyên tắc một nghĩa vụ không chi trùng vẫn được giữ, đồng thời cho phép xử lý lại đúng trường hợp đã xác minh thất bại.

## 10. Đối chiếu số tiền, chứng từ và kết quả cuối

### 10.1. Các tổng khác nhau không được dùng thay nhau

| Chỉ tiêu của ca | Giá trị | Ý nghĩa |
|---|---:|---|
| Nghĩa vụ gốc trong PAY-08 | 11.000.000 | NCC-08 10 triệu + VC-01 1 triệu |
| Tổng danh nghĩa các lô được lập để gửi | 11.000.000 + 1.000.000 = 12.000.000 | Gồm lần P2 thất bại và lần sửa P2R |
| Attempt instruction được nêu | 3: P1, P2, P2R | Không phải ba lần chi thành công |
| Attempt bị từ chối | 1: P2 | Giữ lịch sử nguyên nhân |
| Attempt có debit xác nhận | 2: P1 và P2R | Tổng 11.000.000 |
| Dòng statement debit duy nhất | 2: BK-81 và BK-82 | Không tăng khi nhận lại BK-82 |
| Invoice được giải quyết | 3 | IV-81, IV-82, IN-08 |

Tổng danh nghĩa lần gửi 12 triệu không phải dòng tiền chi 12 triệu. Dữ liệu PAY-08R tồn tại để giải quyết phần đã bị từ chối, không cộng thành một nghĩa vụ mới.

Không suy số file vật lý luôn bằng số batch. Nếu cấu hình chia medium hoặc đóng gói khác, cần đếm đúng tầng; các số ở bảng là tầng nghiệp vụ của ca.

### 10.2. Cầu nối invoice tới statement

| Nghĩa vụ | Số cần chi | Attempt được thực hiện | Statement | Số được xác nhận |
|---|---:|---|---|---:|
| IV-81 + IV-82 của NCC-08 | 10.000.000 | P1 | BK-81 | 10.000.000 |
| IN-08 của VC-01 | 1.000.000 | P2R, liên kết P2 rejected | BK-82 | 1.000.000 |
| Tổng | 11.000.000 | | | 11.000.000 |

Không dùng BK-81 10 triệu để tự ghép chỉ IV-81 6 triệu rồi bỏ IV-82. Không ghi BK-82 vào invoice mới. Cần theo đúng clearing/payment relationship.

### 10.3. Kết quả công nợ cuối ca chính

| Đối tượng | Kết quả theo TM-08 |
|---|---:|
| NCC-08 | Phải trả 0 |
| VC-01 | Phải trả 0 |
| VC-02 | Phải trả 1.100.000 |
| KH-08 sau AR-08, CM-08 và RC-08 | Phải thu 3.200.000 |
| Tiền cuối kỳ giản lược | 17.000.000 |

Phải thu KH-08 không phải đối tượng để clearing khoản P2 bị trả. RC-08 là thu 8 triệu của khách, không bù trạng thái bank của lệnh chi.

Không cộng đối chứng thuế giả lập hoặc IC-08 vào số tiền trên. Những nhánh đó được bối cảnh yêu cầu giữ riêng.

### 10.4. Thời gian quan sát được

Theo các mốc được cho, từ ACK-08 09:00 tới BK-81 09:10 là 10 phút. Từ ACK-08 tới BK-82 10:15 là 75 phút; từ lô sửa được lập/duyệt 10:00 tới BK-82 là 15 phút.

Những khoảng này mô tả các mốc của bài, không phải SLA chuẩn SAP hoặc ngân hàng. Không gọi 09:03 là ngưỡng timeout mặc định.

Nếu đo toàn bộ chu kỳ từ lúc tạo proposal, phải có timestamp proposal; dữ kiện hiện tại không đủ để tính chính xác khoảng đó. Tương tự, statement debit của bên chi không tự là thời điểm bên hưởng đã hạch toán tiền vào sổ của họ.

### 10.5. Điều kiện kết luận hoàn tất

Với phạm vi của PAY-08, cần đồng thời có:

- Hai nghĩa vụ gốc 10 triệu và 1 triệu đã được xử lý đúng.
- P1 không bị gửi/chi lại vì timeout.
- P2 giữ lịch sử rejected, P2R có phê duyệt và liên kết đúng.
- BK-81/BK-82 là hai debit duy nhất tổng 11 triệu.
- Statement posting/clearing và supplier items đúng.
- Không có bút toán cash hoặc invoice trùng từ thông báo lặp.
- Số tiền và công nợ cuối tháng phù hợp các số kiểm soát liên quan.

Một header batch xanh không thay toàn bộ điều kiện này.

## 11. Cấu hình và dữ liệu cần kiểm chứng

### 11.1. Proposal và payment run

Kiểm tra selection, payment terms/date, payment block, payment method, house bank/account và payee details. Xem exception log, không sửa tham số để item “lọt vào” khi nguyên nhân bị block chưa được giải quyết.

Nếu payment run dừng hoặc lỗi, xác định proposal, payment order và payment document nào đã được tạo trước khi xử lý lại. Một job failed không luôn có nghĩa chưa có chứng từ nào.

### 11.2. Batch, approval và medium

Kiểm tra quy tắc gom batch, currency, amount, người duyệt, các bước duyệt và phiên bản nội dung. Xác nhận thời điểm medium được tạo trong giải pháp thực tế.

Không tự cho rằng mọi mô hình dùng đủ APM, BCM và MBC. Nếu một doanh nghiệp dùng file interface trực tiếp, các mốc kiểm soát vẫn cần nhưng công cụ/log khác.

Khi lỗi medium creation hoặc status không khớp, một số phiên bản có Remediations với các chức năng được cấu hình và điều kiện riêng. Không dùng chúng như nút “đánh dấu thành công” bất kể bằng chứng. SAP mô tả tại [Remediations](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/71514e1fdea44abf92b230670a797ea3.html?locale=en-US).

### 11.3. Message và external status mapping

Cần kiểm tra format/version, original references, cấp file/item và mapping external status/reason về trạng thái nội bộ. Nếu thông báo P2 bị gắn nhầm P1, có thể xử lý sai cả retry và FI.

Khi một status update không tới batch, tìm raw incoming message và log matching trước. Có thể message chưa được xử lý, thiếu reference hoặc mapping không đúng, không phải ngân hàng không phản hồi.

Alert theo timeout hoặc payment rejection cần được cấu hình và vận hành theo phạm vi; SAP mô tả trong [Define Alerts](https://help.sap.com/docs/PRODUCT_ID/e200555127f24878bed8d1481c9d5a0b/4e7ad0531d8b4208e10000000a174cb4.html). Alert hỗ trợ phát hiện, không tự quyết định gửi lại hoặc xóa nợ.

### 11.4. Statement và clearing

Kiểm tra account identity, external transaction, dấu, amount/currency, payment reference, posting rule/processing rule và kết quả từng bước. Một statement item có thể đã post main nhưng còn bước clearing cần xử lý.

Không reprocess theo cách tạo lại bank debit chỉ vì một bước subledger chưa hoàn tất. Tìm document đã có và xử lý phần còn thiếu.

### 11.5. Phân quyền và dữ liệu thay đổi

Trong TM-08, NV-LAP và NV-DUYET là hai vai trò khác nhau. Người đề nghị đổi tài khoản NCC-08 không được tự gỡ khóa; kiểm soát viên xác minh theo đầu mối đã đăng ký.

Đối với P2, việc sửa mã hưởng phải có dữ liệu đúng và bằng chứng duyệt lô sửa. Không sửa kết quả rejection để xóa dấu lỗi. Không xem quyền kỹ thuật bấm retry là quyền nghiệp vụ được chi lại một khoản chưa rõ kết quả.

## 12. Bảng chẩn đoán sự cố

| Hiện tượng | Kiểm tra trước | Tránh kết luận vội |
|---|---|---|
| Proposal thiếu IN-08 | Block, ngày, dữ liệu payee và selection | Không tự thêm invoice mới |
| Tổng batch sai | Item set, grouping và currency | Không sửa total header bỏ qua detail |
| Batch không có người duyệt | Approval rule, master/role và log | Không tự phê duyệt thay người có thẩm quyền |
| Medium chưa tạo | Approval completion, format và creation log | Chưa phải ngân hàng từ chối |
| Connector báo đã forward | Message status và bank response | Chưa chứng minh debit |
| P1 timeout | Original reference, query, status và statement | Chưa phải failed để gửi lại |
| P2 rejected | Reason và payload field đúng đối tượng | Không sửa dữ liệu NCC-08 thay VC-01 |
| Nhận status nhưng batch không đổi | Incoming message, matching và mapping | Không gửi lại tiền để làm status đổi |
| Bank debit có, AP còn mở | Luồng posting, payment/statement docs | Không post thêm debit cùng tiền |
| AP cleared, bank chưa rõ | Payment doc, clearing account và execution state | Chưa kết luận tiền đã chi |
| BK-82 lặp | Business event key và document hiện có | Không post thêm vì message delivery mới |
| Main khớp net tổng nhưng clearing treo | Từng account, event và item | Có thể hai sai bù nhau |
| Lô gốc có mixed result | Item status và retry chain | Không dùng một trạng thái chung cho mọi item |
| Rejected payment không mở lại invoice | Actual FI docs và cấu hình xử lý | Không xóa clearing tùy ý hoặc tạo invoice thay thế |
| Late status khác status hiện tại | Event time/type/reference | Phân biệt stale message với return thật |

Sau xử lý, đọc lại cùng phạm vi và chứng từ liên quan. Không chỉ kiểm tra thông báo lỗi đã biến mất.

## 13. Cách thực hành kiểm chứng PAY-08

### 13.1. Giữ riêng các lớp bằng chứng

| Lớp | Bằng chứng của bài |
|---|---|
| Nghiệp vụ | IV-81, IV-82, IN-08; dữ liệu NCC-08 được xác minh |
| Phê duyệt | NV-DUYET duyệt PAY-08 11 triệu, duyệt PAY-08R chỉ P2R 1 triệu |
| Lệnh/message | PAY-08/P1/P2, PAY-08R/P2R→P2, payload giả lập |
| Ngân hàng | ACK-08, rejection P2, BK-81, BK-82 và lần gửi lại |
| Kế toán | Payment/return-reset/reversal/statement/clearing theo mô hình được áp dụng |
| Đối chiếu | Hai debit duy nhất, tổng 11 triệu và số kiểm soát cuối |

Không gộp ACK-08 vào cột “statement” vì cả hai đều đến từ ngân hàng. Chúng chứng minh những sự kiện khác nhau.

### 13.2. Các điểm kiểm chứng có ý nghĩa

- Proposal chọn đúng ba invoice, không chọn VC-02.
- Dữ liệu ngân hàng NCC-08 giữ tài khoản cũ đã xác minh sau khi bác thay đổi.
- Tách người lập và người duyệt trước gửi.
- Sau ACK-08, cả P1/P2 vẫn chờ kết quả.
- Mất phản hồi P1 không tạo lệnh mới.
- Rejection P2 giữ/mở lại IN-08 đúng trạng thái.
- PAY-08R chỉ có P2R, giữ root reference P2 và approval mới.
- BK-81 ghép đủ hai invoice của NCC-08.
- BK-82 nhận lại không thêm posting.
- Kết quả được đọc ở cả bank debit, main/clearing và công nợ.

Các kiểm chứng bổ sung như nhận message cũ sau khi đã có statement phải được mô phỏng như nhánh riêng, đặt lại dữ liệu và không cộng vào ca chính. Ghi rõ phần chỉ phân tích tài liệu và phần đã chạy thử, cùng release, cấu hình và timestamp.

### 13.3. Hồ sơ bàn giao

Ghi đủ run/batch/message/instruction IDs, invoice links, approver/version, status/reason và nguồn, statement references, FI documents cùng kết luận đối chiếu.

Với một lỗi, nêu điều đã biết và điều chưa biết. Ví dụ lúc 09:03: “P1 chưa rõ, đang tra cứu mã gốc; P2 bị từ chối, IN-08 còn mở” rõ hơn “PAY-08 lỗi”.

## 14. Bài tập thực hành

Dùng đúng TM-08 và các số của PAY-08. Các câu phân tích sai lầm là đối chứng độc lập, không thay nhật ký chính và không được cộng số sai vào kết quả ca.

### Bài 1 — Đọc mốc trạng thái

Đánh giá đúng/sai và nêu bằng chứng cần thêm:

1. ACK-08 lúc 09:00 chứng minh P1/P2 đã chi đủ.
2. P1 mất phản hồi lúc 09:03 nghĩa là được phép gửi lại cả PAY-08.
3. Payment document đã clearing supplier luôn chứng minh ngân hàng đã debit.
4. BK-81 10 triệu có thể giải quyết IV-81 và IV-82 cùng nhau.
5. P2R cần invoice mới vì P2 đã bị rejected.
6. Nhận lại BK-82 phải tạo thêm bank debit vì có một lần message mới.
7. Batch gốc có thể giữ lịch sử P2 rejected dù nghĩa vụ IN-08 sau đó được P2R giải quyết.

### Bài 2 — Xử lý tại 09:03

Tại mốc đã cho, P1 mất phản hồi và P2 bị trả vì sai mã thụ hưởng.

Yêu cầu:

- Nêu trạng thái và bước tiếp riêng cho P1/P2.
- Nêu vì sao không gửi lại cả lô.
- Nêu trạng thái IN-08 cần đạt.
- Nếu P2 đã post/clearing FI, phải kiểm tra gì trước khi xử lý P2R?
- Vì sao không sửa tài khoản NCC-08 để giải quyết lỗi P2?

### Bài 3 — Đếm và cộng đúng phạm vi

Tính:

- Số invoice, số người hưởng và số instruction ban đầu.
- Tổng PAY-08 và tổng PAY-08R.
- Tổng danh nghĩa hai lô được lập để gửi.
- Số attempt được nêu và attempt bị từ chối.
- Số debit duy nhất cùng tổng tiền theo BK-81/BK-82.
- Giải thích vì sao tổng danh nghĩa lần gửi không phải tổng tiền ngân hàng chi.

### Bài 4 — Cầu nối FI theo mô hình minh họa

Giả sử trước PAY-08, BANK_MAIN 20 triệu và BANK_OUT 0. P1/P2 đã post qua clearing trước kết quả bank; P2 rejected được xử lý đảo/mở lại đúng 1 triệu. Sau đó BK-81, P2R và BK-82 được xử lý đúng một lần.

Lập bảng BANK_MAIN, BANK_OUT có dấu và IN-08 mở sau từng bước. Nêu công nợ NCC-08, VC-01, VC-02 cuối ca và số tiền cuối tháng khi thêm RC-08 đúng 8 triệu.

### Bài 5 — Nếu post BK-82 hai lần

Đối chứng độc lập: sau khi BK-82 đúng đã đưa main về 9 triệu và clearing về 0, người dùng post lại Nợ clearing/Có main 1 triệu cho cùng BK-82.

Tính main và clearing sai. Vì sao tổng hai account có dấu có thể vẫn bằng 9 nhưng quy trình chưa đúng? Có được tạo thêm invoice VC-01 1 triệu để làm clearing hết dư không?

### Bài 6 — Nếu chi lại cả lô

Đối chứng sai lầm độc lập: P1 thực tế đã debit 10 triệu như BK-81. Sau đó người dùng gửi một lô mới gồm P1 thêm 10 triệu và lệnh VC-01 đã sửa 1 triệu; giả sử cả hai lần trong lô mới đều được ngân hàng thực hiện. P2 ban đầu vẫn không debit.

Tính tổng chi thực tế, phần chi thừa so với nghĩa vụ và tiền cuối tháng nếu các dòng tiền khác của ca chính không đổi. Nêu dấu vết giúp phát hiện chi trùng. Không dùng kết quả sai này thay số kiểm soát chính.

### Bài 7 — Tệp sửa, approval và lịch sử

Một người đề nghị đổi P2 trong hồ sơ cũ thành “thành công”, bỏ reason rejected, rồi dùng approval PAY-08 ban đầu cho payload đã sửa.

Nêu các quan hệ và bằng chứng cần giữ thay cho cách đó. PAY-08R phải chứa gì và không chứa gì? Root reference của P2R là gì?

### Bài 8 — Kết luận hoàn tất

Sau 10:15, người theo dõi thấy một header trạng thái thuận lợi nhưng chưa xem clearing documents và log duplicate BK-82.

Nêu những kiểm tra còn thiếu trước kết luận hoàn tất. Phân biệt số chi duy nhất 11 triệu, số tiền còn lại sau chi 9 triệu và số tiền cuối tháng 17 triệu.

## 15. Tự đối chiếu

### Đối chiếu Bài 1

| Câu | Kết luận | Lý do |
|---|---|---|
| 1 | Sai | ACK chỉ xác nhận nhận tệp theo dữ kiện; cả hai vẫn chờ |
| 2 | Sai | Chưa rõ không phải rejected; cần tra cứu mã gốc |
| 3 | Sai | FI clearing và bank execution là hai trục |
| 4 | Đúng | P1 liên kết IV-81 6 triệu và IV-82 4 triệu |
| 5 | Sai | P2R trả cùng IN-08, không tạo invoice mới |
| 6 | Sai | Cùng BK-82 chỉ có một debit và tác động kế toán |
| 7 | Đúng | Lần gốc bị từ chối vẫn giữ lịch sử; lần sửa có quan hệ riêng |

### Đối chiếu Bài 2

P1: kết quả chưa rõ, tra cứu theo P1/PAY-08 và các reference gửi/nhận, kiểm tra bank status/statement; không tạo P1R hoặc gửi lại cả lô.

P2: rejected vì mã hưởng VC-01, xác minh và sửa đúng nguồn, giữ lịch sử, để IN-08 mở và chuẩn bị P2R được duyệt lại.

Nếu FI đã clearing IN-08, cần biết payment document, clearing relation, trạng thái và cơ chế reset/reverse trước khi thực hiện retry. Nếu FI chưa post, không đảo chứng từ không tồn tại.

NCC-08 thuộc P1, dữ liệu ngân hàng cũ đã được xác minh và đề nghị đổi bị bác. Lỗi của P2 không cho cơ sở sửa nó.

### Đối chiếu Bài 3

| Chỉ tiêu | Đáp án |
|---|---:|
| Invoice | 3 |
| Người hưởng | 2 |
| Instruction ban đầu | 2 |
| PAY-08 | 11 triệu |
| PAY-08R | 1 triệu |
| Tổng danh nghĩa các lô | 12 triệu |
| Attempt IDs | 3: P1, P2, P2R |
| Attempt rejected | 1: P2 |
| Debit duy nhất | 2: BK-81, BK-82 |
| Tổng debit thật trong ca | 11 triệu |

P2 ban đầu 1 triệu không debit; P2R giải quyết lại cùng nghĩa vụ, nên số danh nghĩa 12 triệu chứa một lần không thành công. Không biến nó thành cash outflow 12 triệu.

### Đối chiếu Bài 4

Đơn vị triệu VND; clearing Nợ dương, Có âm.

| Sau bước | Main | Clearing | IN-08 mở |
|---|---:|---:|---:|
| Ban đầu | 20 | 0 | 1 |
| Post P1/P2 | 20 | -11 | 0 theo payment đã post |
| Xử lý P2 rejected | 20 | -10 | 1 |
| BK-81 | 10 | 0 | 1 |
| Post P2R | 10 | -1 | 0 theo payment |
| BK-82 đúng một lần | 9 | 0 | 0 |

NCC-08 0, VC-01 0, VC-02 còn 1,1 triệu. Sau chi 11 triệu còn 9 triệu theo mô hình tiền của ca; thêm RC-08 thu 8 triệu ngày 20/06, tiền cuối tháng 17 triệu.

Không ghi thêm cash receipt 1 triệu chỉ vì P2 rejected; P2 chưa có bank debit trong dữ kiện.

### Đối chiếu Bài 5

Main sai 8, clearing Nợ 1. Tổng có dấu 8 + 1 = 9, nhưng main không khớp bank sau chi và clearing có dòng không có nghiệp vụ chi mới.

Không tạo invoice VC-01 thêm. Cần nhận diện duplicate BK-82 và xử lý chứng từ trùng theo nguồn/trạng thái phù hợp; giữ statement debit kinh tế duy nhất.

### Đối chiếu Bài 6

~~~text
Chi thực theo giả định sai = 10 + 10 + 1 = 21 triệu
Nghĩa vụ đúng = 11 triệu
Chi thừa = 10 triệu

Tiền cuối tháng sai = 20 + 8 - 21 = 7 triệu
~~~

P2 ban đầu không debit nên không cộng thêm 1 triệu của attempt đó vào cash outflow. Dấu vết phát hiện gồm hai debit cho cùng nghĩa vụ P1/IV-81/IV-82, root references, hai lần gửi và số tiền NCC-08 nhận vượt 10 triệu.

Không tăng giá trị invoice hoặc ghi chi phí 10 triệu giả để hợp thức hóa chi trùng. Đây chỉ là đối chứng phân tích, kết quả chính của TM-08 vẫn là chi 11 triệu và tiền cuối 17 triệu.

### Đối chiếu Bài 7

Giữ PAY-08/P2, payload cũ, rejection reason/time và FI state tương ứng. Ghi dữ liệu sửa VC-01, PAY-08R/P2R, approval mới và liên kết gốc.

PAY-08R chỉ chứa P2R 1 triệu cho VC-01/IN-08, không có P1. Root reference là P2. Giữ bằng chứng NV-DUYET đã duyệt nội dung sửa trước gửi.

Không xóa lịch sử rejected hoặc dùng approval cũ cho payload khác.

### Đối chiếu Bài 8

Cần xem item statuses, mapping P1→BK-81 và P2R→P2→IN-08→BK-82, số debit unique, main/clearing journals, clearing document/date, công nợ và việc nhận lại BK-82 không tạo tác động mới.

Ba số có ý nghĩa riêng:

- 11 triệu: tổng chi duy nhất của PAY-08 và lần sửa hợp lệ.
- 9 triệu: tiền còn sau các khoản chi 18/06 theo mô hình, trước RC-08.
- 17 triệu: tiền cuối tháng sau thêm thu RC-08 8 triệu của ca chính.

Không lấy một header thuận lợi thay toàn bộ đối chiếu hoặc bỏ qua khoản VC-02 còn phải trả.

## 16. Tiêu chí bàn giao

Một lệnh chi được theo dõi rõ khi có thể đi từ invoice tới proposal/run, approval, instruction/message, bank result, statement và FI clearing bằng các reference nhất quán. Cần giữ phần chưa rõ, phần bị từ chối và lần sửa hợp lệ riêng với phần đã được xác nhận.

Với PAY-08, kết quả đúng là P1 được tra cứu rồi xác nhận bằng BK-81, P2 giữ lịch sử rejected và IN-08 được giải quyết bằng P2R trong PAY-08R đã duyệt. BK-82 gửi lại không tạo debit hoặc journal mới. Hai dòng sao kê duy nhất tổng 11 triệu dẫn tới công nợ NCC-08/VC-01 bằng 0, còn VC-02 1,1 triệu; tiền cuối kỳ ca chính là 17 triệu sau RC-08. Hồ sơ cần ghi rõ phạm vi đã chạy thử và phần mới là kỳ vọng từ tài liệu.

