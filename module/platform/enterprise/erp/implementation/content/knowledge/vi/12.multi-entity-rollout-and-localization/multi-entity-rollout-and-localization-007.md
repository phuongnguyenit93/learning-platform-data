# Nghiệm thu tệp thanh toán giả lập bị ngân hàng từ chối một phần và kiểm tra khi gửi lại

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt xác nhận đã nhận tệp, kết quả xử lý từng lệnh thanh toán và xác nhận ghi nợ trên sao kê ngân hàng.
2. Đọc một kết quả xử lý có nhiều trạng thái: một lệnh chưa nhận được phản hồi, một lệnh bị từ chối và một lệnh khác đã được thanh toán.
3. Thiết kế kiểm soát trước khi lập, duyệt và gửi tệp thanh toán giả lập trong ERP.
4. Xử lý an toàn trường hợp mất phản hồi, từ chối một phần, sửa dữ liệu người thụ hưởng và gửi lại đúng phần cần xử lý.
5. Ngăn thanh toán trùng, ghi nợ trùng hoặc giảm công nợ hai lần khi thông báo sao kê được gửi lại.
6. Đối soát được lệnh thanh toán, hóa đơn phải trả, tệp gửi ngân hàng và sao kê theo mã tham chiếu, số tiền, tiền tệ và trạng thái.
7. Xây dựng tiêu chí nghiệm thu SIT/UAT và bộ bằng chứng có thể truy vết trong triển khai ERP nhiều đơn vị và bản địa hóa.

## 1. Phạm vi bài thực hành

Bài này tập trung vào một tình huống kiểm thử duy nhất: **tệp thanh toán giả lập PAY-08 được ngân hàng xác nhận đã nhận, nhưng một phần kết quả bị từ chối; một lệnh mất phản hồi rồi được xác nhận đã ghi nợ; phần bị từ chối được sửa và gửi lại bằng một lệnh mới có tham chiếu về lệnh cũ.**

Tình huống thuộc module **ERP_IMPLEMENTATION**, nơi việc triển khai phải tổ chức quy trình tài chính, phân quyền, tích hợp, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống và hỗ trợ vận hành. Với một hệ thống ERP có nhiều pháp nhân, tệp thanh toán phải được gắn đúng pháp nhân, tài khoản thanh toán, tiền tệ, người duyệt và phạm vi nhà cung cấp. Bài thực hành dùng duy nhất công ty TM01 và tiền VND theo dữ liệu mẫu.

**Toàn bộ thao tác chỉ thực hiện trên môi trường giả lập.** Không đưa số tài khoản thật, thông tin xác thực, khóa ký, token hoặc dữ liệu ngân hàng thật vào tệp thử. Tên mã nhà cung cấp và mã lệnh dưới đây là dữ liệu kiểm thử.

### Phạm vi nghiệp vụ

Trong lần lập lô thanh toán ngày 18/06/2026:

- NV-LAP lập lô PAY-08 gồm hai lệnh.
- P1 thanh toán cho NCC-08 hai hóa đơn IV-81 và IV-82, tổng 10.000.000 VND.
- P2 thanh toán cho VC-01 hóa đơn IN-08, số tiền 1.000.000 VND.
- NV-DUYET kiểm tra tổng 11.000.000 VND và phê duyệt trước khi gửi.
- ACK-08 xác nhận ngân hàng giả lập đã nhận tệp lúc 09:00; cả hai dòng vẫn đang chờ kết quả.
- Lúc 09:03, phản hồi của P1 bị mất; P2 bị từ chối do mã người thụ hưởng sai.
- Sao kê BK-81 lúc 09:10 ghi nợ 10.000.000 VND cho P1.
- Lúc 10:00, sau khi sửa mã người thụ hưởng và phê duyệt, tạo lô PAY-08R chỉ có lệnh P2R, tham chiếu lệnh P2.
- Lúc 10:15, BK-82 ghi nợ 1.000.000 VND cho P2R; thông báo này được gửi lại cùng nội dung.
- Kết quả cuối cùng chỉ có **hai dòng ghi nợ ngân hàng**, tổng 11.000.000 VND.

### Mục tiêu nghiệm thu

ERP chỉ được coi là xử lý đúng khi:

1. Không coi ACK-08 là bằng chứng cả hai lệnh đã thanh toán.
2. Không gửi lại P1 chỉ vì phản hồi bị mất.
3. Giữ P2 ở trạng thái bị từ chối và hóa đơn IN-08 còn mở cho tới khi P2R được xác nhận.
4. Gửi lại riêng P2R, không gửi lại toàn bộ PAY-08.
5. Không tạo thêm hóa đơn, khoản phải trả hoặc dòng sao kê khi thông báo BK-82 được gửi lặp.
6. Đối soát được tổng thanh toán cuối cùng 11.000.000 VND với hai dòng ghi nợ hợp lệ.

## 2. Hiểu đúng ba lớp trạng thái của thanh toán

Một giao dịch thanh toán qua tệp thường có nhiều mốc xác nhận. Không được gộp chúng thành một trạng thái duy nhất.

| Lớp | Câu hỏi | Ví dụ trong bài |
|---|---|---|
| **Truyền tệp** | Hệ thống nhận có nhận được tệp không? | ACK-08 xác nhận đã nhận PAY-08 |
| **Xử lý lệnh** | Từng dòng lệnh được chấp nhận, chờ hay từ chối? | P1 chưa rõ kết quả; P2 bị từ chối |
| **Ghi nợ/đối soát** | Tiền có thực sự bị ghi nợ và khớp với lệnh/hóa đơn không? | BK-81 ghi nợ P1; BK-82 ghi nợ P2R |

**ACK tệp không đồng nghĩa thanh toán thành công.** Một ngân hàng hoặc cổng giả lập có thể xác nhận tệp hợp lệ về cấu trúc, sau đó mới xử lý từng dòng. Một dòng có thể được chấp nhận, một dòng bị từ chối, trong khi dòng khác chưa có phản hồi.

Cần quản lý riêng:

- Trạng thái tệp (*file status*).
- Trạng thái từng lệnh (*payment instruction status*).
- Trạng thái ghi nợ/ngân hàng (*bank debit/settlement status*).
- Trạng thái phân bổ thanh toán vào hóa đơn và công nợ (*AP allocation status*).

Ví dụ, PAY-08 có thể được ghi nhận là đã gửi và đã được tiếp nhận ở cấp tệp, nhưng ở cấp lệnh có một lệnh chưa xác định kết quả và một lệnh bị từ chối. Nếu ERP chỉ có một trường “Paid/Unpaid” ở cấp lô, người vận hành có thể gửi lại cả lô và trả tiền hai lần.

## 3. Dữ liệu đầu vào và số kiểm soát của PAY-08

Tại thời điểm lập lô, ba hóa đơn phải trả trong phạm vi bài thử là:

| Nhà cung cấp | Hóa đơn | Số tiền | Lệnh thanh toán dự kiến |
|---|---|---:|---|
| NCC-08 | IV-81 | 6.000.000 VND | P1 |
| NCC-08 | IV-82 | 4.000.000 VND | P1 |
| VC-01 | IN-08 | 1.000.000 VND | P2 |
| **Tổng** | | **11.000.000 VND** | **PAY-08** |

P1 là một lệnh thanh toán 10.000.000 VND được phân bổ cho hai hóa đơn NCC-08. P2 là một lệnh 1.000.000 VND cho hóa đơn IN-08 của VC-01.

### Bảng kiểm soát trước khi gửi

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Tổng số hóa đơn được chọn | 3 hóa đơn |
| Tổng số lệnh thanh toán | 2 lệnh |
| Tổng giá trị hóa đơn | 11.000.000 VND |
| Tổng giá trị lệnh | 10.000.000 + 1.000.000 = 11.000.000 VND |
| Tổng giá trị tệp | 11.000.000 VND |
| Tiền tệ | VND cho cả hai lệnh |
| Người lập | NV-LAP |
| Người duyệt | NV-DUYET |
| Môi trường | Ngân hàng giả lập |
| Dữ liệu tài khoản | Chỉ mã thử, không có thông tin ngân hàng thật |

Tổng kiểm soát cần được đối chiếu ở **ba cấp**: hóa đơn được chọn, lệnh thanh toán và tổng tệp. Nếu một lệnh gồm nhiều hóa đơn, cần lưu phân bổ chi tiết để biết chính xác hóa đơn nào đã được thanh toán khi ngân hàng ghi nợ.

### Mẫu dòng tệp giả lập

Các trường cần có theo tình huống gồm mã lô, mã lệnh, người thụ hưởng, hóa đơn, số tiền, tiền tệ và tham chiếu gốc.

~~~text
batch_id,instruction_id,beneficiary_code,invoice_refs,amount,currency,original_ref
PAY-08,P1,NCC-08,IV-81|IV-82,10000000,VND,P1
PAY-08,P2,VC-01,IN-08,1000000,VND,P2
~~~

Đây là **mẫu logic minh họa**, không phải chuẩn định dạng của ngân hàng thật. Ký tự phân cách, encoding, thứ tự trường, checksum, chữ ký và cấu trúc header/trailer phải theo đặc tả của môi trường giả lập hoặc giao diện đã được phê duyệt. Không thêm số tài khoản thật vào ví dụ.

## 4. Phân quyền và kiểm soát trước khi lập tệp

### Tách người lập và người duyệt

Trong bài thực hành:

- **NV-LAP** lập lệnh, chọn hóa đơn và tạo tệp PAY-08.
- **NV-DUYET** kiểm tra tổng 11.000.000 VND, người thụ hưởng, hóa đơn, tiền tệ và phê duyệt trước khi gửi.

Người lập không tự phê duyệt lô mình tạo. Người duyệt cần nhìn được chi tiết P1 và P2, không chỉ nhìn tổng tiền.

### Các kiểm tra bắt buộc

1. Hóa đơn đã được ghi nhận hợp lệ và còn số dư phải trả.
2. Hóa đơn chưa bị thanh toán, giữ thanh toán hoặc đưa vào một lô khác đang chờ xử lý.
3. Người thụ hưởng khớp hồ sơ đã xác minh và được phép nhận tiền.
4. Mã nhà cung cấp và thông tin định danh không mâu thuẫn với hồ sơ đăng ký.
5. Tiền tệ, số tiền, tham chiếu và pháp nhân phù hợp với lệnh.
6. Người lập, người duyệt và tài khoản tích hợp có quyền đúng phạm vi.
7. Tổng tệp khớp tổng các dòng và tổng các hóa đơn được phân bổ.
8. Môi trường gửi là sandbox/giả lập; không có tuyến gửi tới ngân hàng thật.

### Kiểm soát hồ sơ người thụ hưởng

Trong dữ liệu mẫu, mã NCC-08 đã được xác minh. Một hồ sơ mới có cùng mã đăng ký mẫu nhưng khai tài khoản khác phải chuyển xác minh trước khi cấp mã hoặc thay đổi thông tin thanh toán. Không được xem yêu cầu đổi tài khoản qua email hoặc tin nhắn là bằng chứng xác thực.

Đối với VC-01, mã người thụ hưởng trong P2 bị sai. Khi sửa, người thực hiện phải dùng dữ liệu đã được xác minh trong hồ sơ kiểm thử và lưu dấu vết giá trị cũ/mới, người sửa, người xác nhận và thời điểm. Không cho người đề nghị tự gỡ khóa hoặc tự xác nhận thay đổi thông tin thụ hưởng.

Trong triển khai nhiều pháp nhân, hồ sơ người thụ hưởng và quyền thanh toán phải được kiểm tra theo pháp nhân, đơn vị thanh toán, tiền tệ và phạm vi hợp đồng. Một mã thụ hưởng hợp lệ cho pháp nhân này không mặc nhiên hợp lệ cho pháp nhân khác.

## 5. Vòng đời tệp và trạng thái từng lệnh

Một mô hình trạng thái tham khảo:

~~~text
Tệp:
DRAFT -> REVIEWED -> APPROVED -> SENT -> FILE_ACKNOWLEDGED
                                             |
                                             v
                                     LINE_PROCESSING
                                             |
                         +-------------------+-------------------+
                         |                   |                   |
                       PAID               REJECTED             UNKNOWN
                         |                   |                   |
                         v                   v                   v
                    RECONCILED          CORRECT_AND_RETRY   INQUIRY / RECONCILE

Lệnh gửi lại:
NEW_INSTRUCTION -> APPROVED -> SENT -> BANK_CONFIRMED -> RECONCILED
~~~

Các trạng thái là quy ước thiết kế minh họa. Tên trạng thái thật phụ thuộc ERP, adapter ngân hàng và quy trình kế toán. Điều quan trọng là phân biệt:

- **FILE_ACKNOWLEDGED:** tệp đã được nhận ở cấp truyền tải.
- **PENDING:** lệnh chưa có kết quả cuối.
- **UNKNOWN:** không biết lệnh đã được xử lý hay chưa vì phản hồi bị mất/timeout.
- **REJECTED:** có phản hồi từ chối xác định, ví dụ sai mã người thụ hưởng.
- **BANK_CONFIRMED:** có bằng chứng ngân hàng đã ghi nợ.
- **RECONCILED:** đã khớp với sao kê và phân bổ vào đúng hóa đơn.

Không tự chuyển UNKNOWN thành REJECTED. Không tự chuyển FILE_ACKNOWLEDGED thành PAID. Không chuyển REJECTED thành PAID chỉ vì đã tạo lệnh thay thế; phải chờ kết quả của lệnh mới.

## 6. Đọc timeline PAY-08 theo từng mốc

| Thời điểm 18/06/2026 | Sự kiện | Trạng thái đúng cần ghi |
|---|---|---|
| Trước 09:00 | NV-LAP lập, NV-DUYET kiểm tra và duyệt PAY-08 tổng 11.000.000 VND | Tệp APPROVED |
| 09:00 | ACK-08 xác nhận đã nhận tệp | Tệp đã được nhận; P1 và P2 vẫn PENDING |
| 09:03 | Phản hồi P1 bị mất; P2 bị từ chối do mã thụ hưởng sai | P1 UNKNOWN; P2 REJECTED |
| 09:10 | BK-81 ghi nợ 10.000.000 VND cho P1 | P1 BANK_CONFIRMED, chờ/hoàn tất đối soát |
| 10:00 | Sửa mã thụ hưởng VC-01, duyệt PAY-08R chỉ có P2R tham chiếu P2 | P2 cũ vẫn REJECTED; P2R đã APPROVED/SENT |
| 10:15 | BK-82 ghi nợ 1.000.000 VND cho P2R; cùng thông báo được gửi lại | P2R BANK_CONFIRMED; thông báo trùng không tạo giao dịch mới |

### Trạng thái cuối theo từng lệnh

| Lệnh | Số tiền | Kết quả | Hóa đơn được phân bổ |
|---|---:|---|---|
| P1 | 10.000.000 VND | Ghi nợ được xác nhận bằng BK-81 | IV-81: 6.000.000; IV-82: 4.000.000 |
| P2 | 1.000.000 VND | REJECTED, giữ lịch sử | IN-08 vẫn mở cho tới khi lệnh thay thế hoàn tất |
| P2R | 1.000.000 VND | Ghi nợ được xác nhận bằng BK-82 | IN-08: 1.000.000 |

P2R là **lệnh thanh toán mới** để thực hiện lại nghĩa vụ chưa được thanh toán. Nó tham chiếu P2 để giữ quan hệ lịch sử, nhưng không tạo hóa đơn mới và không làm tăng số dư phải trả.

## 7. Xử lý P1 bị mất phản hồi: không gửi lại khi chưa xác minh

P1 có giá trị 10.000.000 VND. Lúc 09:03, phản hồi của P1 bị mất. Đây là tình huống **không xác định được kết quả**, không phải bằng chứng ngân hàng đã từ chối.

### Quy trình xử lý đúng

1. Giữ P1 ở trạng thái **UNKNOWN** hoặc **PENDING_RECONCILIATION**.
2. Ghi nhận timeout, thời điểm gửi, mã tệp PAY-08, mã lệnh P1 và tham chiếu gốc.
3. Tra cứu trạng thái theo mã lệnh/tham chiếu đã gửi qua kênh truy vấn giả lập được phê duyệt.
4. Đối chiếu thông báo xử lý và sao kê ngân hàng giả lập.
5. Khi BK-81 xuất hiện với khoản ghi nợ 10.000.000 VND và tham chiếu P1, đối chiếu người thụ hưởng NCC-08 và hai hóa đơn IV-81/IV-82.
6. Chỉ sau khi xác minh được một khoản ghi nợ duy nhất, chuyển P1 sang BANK_CONFIRMED/RECONCILED theo quy tắc kế toán.

### Vì sao không được gửi lại PAY-08 ngay?

Nếu ngân hàng đã xử lý P1 nhưng phản hồi bị mất trên đường truyền, gửi lại toàn bộ tệp có thể tạo **khoản thanh toán thứ hai** cho cùng hai hóa đơn. Tệp đã được ACK không cho biết từng lệnh đã hoàn tất, còn timeout không cho biết lệnh bị từ chối.

Quy tắc vận hành:

- Có kết quả từ chối rõ ràng: xử lý theo mã lỗi và tạo lệnh thay thế khi được duyệt.
- Không có kết quả: tra cứu và đối soát trước; giữ trạng thái UNKNOWN.
- Có sao kê ghi nợ khớp: không gửi lại; đối soát và phân bổ.
- Có bằng chứng xác định ngân hàng chưa nhận/chưa xử lý: chỉ gửi lại theo cơ chế retry được phê duyệt, giữ mã tham chiếu và chống trùng.
- Có giao dịch không khớp: chuyển ngoại lệ cho kế toán/đội tích hợp, không tự đánh dấu đã thanh toán.

**BK-81 là bằng chứng trong bài thực hành xác nhận P1 đã bị ghi nợ một lần.** Vì vậy P1 không được gửi lại.

## 8. Xử lý P2 bị từ chối: tạo lệnh thay thế có liên kết

P2 bị từ chối lúc 09:03 vì mã người thụ hưởng VC-01 không đúng. Đây là kết quả có trạng thái rõ ràng, khác với P1 mất phản hồi.

### Các bước xử lý

1. Lưu kết quả REJECTED của P2 và mã/lý do từ chối.
2. Giữ hóa đơn IN-08 ở trạng thái còn phải trả; không ghi giảm công nợ vì chưa có khoản ghi nợ thành công.
3. Kiểm tra hồ sơ người thụ hưởng VC-01 trong môi trường thử và xác minh mã đúng.
4. Ghi lịch sử giá trị mã cũ, mã mới, người sửa và người xác nhận.
5. Tạo lệnh mới **P2R** trong tệp **PAY-08R**, chỉ gồm khoản 1.000.000 VND cho IN-08.
6. Ghi tham chiếu gốc P2 trong P2R để truy vết lần gửi bị từ chối.
7. NV-DUYET phê duyệt PAY-08R trước khi gửi.
8. Khi BK-82 ghi nợ 1.000.000 VND, đối chiếu tham chiếu P2R và hóa đơn IN-08.
9. Chuyển IN-08 sang trạng thái đã thanh toán/đã đối soát theo chính sách.

### Mẫu dòng lệnh thay thế

~~~text
batch_id,instruction_id,beneficiary_code,invoice_refs,amount,currency,original_ref
PAY-08R,P2R,VC-01,IN-08,1000000,VND,P2
~~~

Dòng trên chỉ mô tả cấu trúc logic. Mã thụ hưởng được sửa phải lấy từ hồ sơ đã xác minh trong sandbox; không tự đoán hoặc điền một số tài khoản.

### Giữ lịch sử lệnh cũ

P2 không bị xóa, sửa đè thành P2R hoặc đánh dấu thành công. Lịch sử cần thể hiện:

- P2 thuộc PAY-08, bị từ chối vì mã thụ hưởng sai.
- IN-08 vẫn còn mở sau kết quả từ chối.
- P2R thuộc PAY-08R, tham chiếu P2 và được phê duyệt riêng.
- BK-82 xác nhận ghi nợ cho P2R.
- IN-08 chỉ được giảm công nợ một lần, theo khoản thanh toán P2R.

Nhờ vậy, người kiểm toán có thể thấy rõ tại sao cùng một hóa đơn xuất hiện trong hai lệnh thanh toán nhưng chỉ có **một lệnh thành công**.

## 9. Gửi lại thông báo BK-82: chống ghi nhận sao kê trùng

Lúc 10:15, BK-82 ghi nợ 1.000.000 VND cho P2R. Cùng thông báo này được gửi lại. Hệ thống phải nhận ra đây là **cùng một sự kiện ngân hàng**, không phải một khoản ghi nợ mới.

### Khóa chống trùng

Tùy cấu trúc dữ liệu của ngân hàng giả lập, khóa nhận diện có thể kết hợp:

- Mã thông báo/sự kiện hoặc mã dòng sao kê duy nhất.
- Mã giao dịch ngân hàng.
- Tài khoản giả lập, ngày giá trị, tiền tệ và số tiền.
- Tham chiếu lệnh P2R.
- Mã tệp/đợt sao kê và số thứ tự dòng.

Không nên chỉ dùng số tiền và ngày để chống trùng, vì hai khoản hợp lệ có thể có cùng số tiền trong cùng ngày. Ưu tiên ID sự kiện/giao dịch duy nhất do nguồn cung cấp; khi không có, phải xác định quy tắc khóa tổng hợp và xử lý trường hợp trùng hợp lệ.

### Quy tắc xử lý thông báo lặp

1. Nhận thông báo BK-82 lần đầu và kiểm tra chữ ký/nguồn trong môi trường giả lập theo đặc tả.
2. Tìm khóa sự kiện đã ghi nhận.
3. Nếu chưa tồn tại, lưu dòng sao kê và xử lý đối soát P2R.
4. Nếu đã tồn tại cùng nội dung, ghi log lần nhận lại nhưng không tạo thêm dòng sao kê, bút toán hoặc phân bổ công nợ.
5. Nếu cùng khóa nhưng nội dung khác, đưa vào hàng chờ ngoại lệ; không tự ghi đè dữ liệu cũ.

Kết quả đúng là **hai dòng sao kê duy nhất**:

| Dòng sao kê | Tham chiếu | Số tiền ghi nợ | Lệnh khớp |
|---|---|---:|---|
| BK-81 | P1 | 10.000.000 VND | P1 |
| BK-82 | P2R | 1.000.000 VND | P2R |
| **Tổng** | | **11.000.000 VND** | |

Thông báo BK-82 gửi lại không làm tổng ghi nợ tăng thành 12.000.000 VND. Hệ thống có thể lưu hai lần nhận thông điệp ở tầng tích hợp để phục vụ giám sát, nhưng chỉ có **một sự kiện nghiệp vụ và một dòng sao kê có hiệu lực**.

## 10. Đối soát ba chiều: hóa đơn, lệnh thanh toán và sao kê

Một tệp được gửi thành công không đủ để kết luận công nợ đã được thanh toán. Phải đối chiếu ít nhất ba lớp:

1. **Hóa đơn phải trả:** nghĩa vụ gốc và số dư còn mở.
2. **Lệnh thanh toán:** số tiền, người thụ hưởng, tiền tệ, trạng thái và tham chiếu.
3. **Sao kê ngân hàng:** khoản ghi nợ thực tế, mã giao dịch, ngày và số tiền.

### Đối soát theo hóa đơn

| Hóa đơn | Số dư trước PAY-08 | Khoản thanh toán thành công | Số dư sau đối soát |
|---|---:|---:|---:|
| IV-81 | 6.000.000 | P1: 6.000.000 | 0 |
| IV-82 | 4.000.000 | P1: 4.000.000 | 0 |
| IN-08 | 1.000.000 | P2R: 1.000.000 | 0 |
| **Tổng** | **11.000.000** | **11.000.000** | **0** |

P2 bị từ chối không xuất hiện ở cột thanh toán thành công. Nếu ERP ghi giảm IN-08 ngay khi tệp PAY-08 được ACK, số dư công nợ sẽ sai. Nếu ERP ghi giảm lần nữa khi BK-82 bị gửi lại, công nợ có thể bị giảm trùng.

### Phương trình kiểm soát

**Tổng hóa đơn được thanh toán = Tổng lệnh thành công = Tổng ghi nợ ngân hàng đã đối soát**

Trong tình huống này:

- Hóa đơn: 6.000.000 + 4.000.000 + 1.000.000 = **11.000.000 VND**.
- Lệnh thành công: P1 10.000.000 + P2R 1.000.000 = **11.000.000 VND**.
- Sao kê: BK-81 10.000.000 + BK-82 1.000.000 = **11.000.000 VND**.

P2 gốc bị từ chối và P2R thay thế là hai bản ghi lịch sử, nhưng chỉ P2R được tính vào tổng lệnh thành công.

### Kiểm tra trạng thái cuối

- PAY-08: đã gửi, đã được nhận ở cấp tệp; P1 thành công, P2 bị từ chối.
- PAY-08R: chỉ chứa P2R và đã được phê duyệt/gửi.
- P1: đã đối soát với BK-81.
- P2: REJECTED, giữ lịch sử và tham chiếu.
- P2R: đã đối soát với BK-82.
- IV-81, IV-82 và IN-08: được phân bổ thanh toán đúng một lần.
- Sao kê: hai dòng ghi nợ, tổng 11.000.000 VND.
- Thông báo BK-82 lặp: không phát sinh dòng sao kê hay bút toán mới.

## 11. Hạch toán và thời điểm giảm công nợ

ERP cần phân biệt **lập lệnh**, **gửi tệp**, **ngân hàng ghi nợ** và **đối soát**. Thời điểm ghi nhận kế toán cụ thể phụ thuộc chính sách và thiết kế tài khoản thanh toán của doanh nghiệp; bài lab không áp đặt một sơ đồ bút toán cho mọi ERP.

Một thiết kế thường có thể sử dụng tài khoản trung gian thanh toán/clearing để phản ánh lệnh đã gửi hoặc tiền đang chuyển, sau đó đối chiếu với sao kê. Nếu tổ chức ghi giảm công nợ ở thời điểm khác, phải có quy tắc đảo/điều chỉnh khi lệnh bị từ chối.

### Các nguyên tắc cần kiểm tra

- Không giảm công nợ IN-08 khi P2 bị từ chối.
- Không giảm công nợ P1 hai lần khi phản hồi mất nhưng BK-81 xác nhận ghi nợ.
- Không giảm công nợ IN-08 lần thứ hai khi BK-82 được gửi thông báo lặp.
- Không tạo hóa đơn mới để thay thế một lệnh thanh toán bị từ chối.
- Lưu riêng ngày gửi, ngày phản hồi, ngày ghi nợ và ngày hạch toán.
- Dùng đúng pháp nhân, tiền tệ, tài khoản thanh toán giả lập và kỳ kế toán.
- Ghi được tham chiếu từ bút toán về lệnh, dòng sao kê và hóa đơn gốc.

### Bảng trạng thái công nợ theo sự kiện

| Sự kiện | IV-81/IV-82 | IN-08 |
|---|---|---|
| Trước PAY-08 | Còn phải trả 10.000.000 | Còn phải trả 1.000.000 |
| ACK-08 | Chưa được coi là đã thanh toán | Chưa được coi là đã thanh toán |
| P2 bị từ chối | Không ảnh hưởng | Vẫn mở 1.000.000 |
| BK-81 khớp P1 | Giảm 10.000.000 theo phân bổ | Vẫn mở 1.000.000 |
| PAY-08R được gửi | Không phát sinh thay đổi | Chưa giảm chỉ vì đã gửi |
| BK-82 khớp P2R | Không thay đổi | Giảm 1.000.000 |
| BK-82 thông báo lặp | Không thay đổi | Không giảm thêm |

Nếu hệ thống ghi nhận thanh toán tạm trước sao kê, phải chứng minh được cách xử lý khi bị từ chối, khi kết quả không rõ và khi thông báo sao kê đến trùng. Đây là nội dung phải được chủ kế toán và chủ quy trình xác nhận trong thiết kế.

## 12. Thiết kế tích hợp để gửi lại an toàn

Một luồng tích hợp ổn định phải quản lý được **định danh, trạng thái, thứ tự, retry, phản hồi và đối soát**.

### Các định danh cần giữ

| Định danh | Vai trò |
|---|---|
| Batch ID | Nhận diện tệp/đợt gửi, ví dụ PAY-08 hoặc PAY-08R |
| Instruction ID | Nhận diện từng lệnh, ví dụ P1, P2, P2R |
| Original reference | Liên kết lệnh thay thế về lệnh bị từ chối, ví dụ P2R → P2 |
| Invoice reference | Liên kết nghĩa vụ phải trả, ví dụ IN-08 |
| Bank transaction/statement ID | Nhận diện khoản ghi nợ, ví dụ BK-81, BK-82 |
| Message/event ID | Chống xử lý lặp khi cùng thông báo được gửi lại |
| Correlation ID | Truy vết toàn bộ luồng từ ERP qua adapter tới ngân hàng giả lập |

Không tái sử dụng Instruction ID của lệnh đã bị từ chối nếu quy tắc giao diện yêu cầu định danh mới. Trong tình huống này, dùng **P2R** là lệnh mới và giữ **P2** trong trường tham chiếu gốc.

### Quy tắc retry

| Tình huống | Hành động |
|---|---|
| Tệp chưa gửi, lỗi kiểm tra nội bộ | Sửa dữ liệu, kiểm tra lại và duyệt theo quy trình |
| Tệp đã gửi, ACK chưa về | Tra cứu trạng thái truyền; không tạo lô mới ngay |
| ACK tệp đã về, một dòng không có kết quả | Giữ dòng UNKNOWN/PENDING, truy vấn và đối soát |
| Một dòng bị từ chối rõ ràng | Lưu mã lỗi, sửa nguyên nhân, tạo lệnh thay thế được duyệt |
| Có sao kê ghi nợ khớp lệnh | Không gửi lại; phân bổ và đối soát |
| Cùng thông báo sao kê được gửi lại | Nhận diện event trùng, không hạch toán lần hai |
| Cùng ID nhưng số tiền hoặc người thụ hưởng khác | Chặn và chuyển ngoại lệ để điều tra |

**Retry truyền tải** và **tạo lại lệnh nghiệp vụ** là hai thao tác khác nhau. Retry truyền tải phải đảm bảo ngân hàng giả lập nhận ra cùng một giao dịch nếu đã nhận trước đó. Tạo lệnh nghiệp vụ mới chỉ được thực hiện sau khi biết lệnh cũ không được thanh toán và có phê duyệt hợp lệ.

### Xử lý bản tin đến sai thứ tự

Có thể có trường hợp sao kê tới trước phản hồi lệnh hoặc thông báo phản hồi tới sau sao kê. ERP nên:

- Lưu thông điệp gốc và thời điểm nhận.
- Ghép theo mã lệnh/tham chiếu và giao dịch ngân hàng.
- Cho phép chuyển trạng thái khi có bằng chứng đủ mạnh, không phụ thuộc cứng vào thứ tự thông điệp.
- Không xóa trạng thái trung gian hoặc lịch sử sự kiện.
- Đưa bản tin không khớp vào hàng chờ xử lý thủ công có owner.

## 13. Kiểm soát tệp và môi trường giả lập

### Kiểm tra tệp trước khi gửi

- Đúng pháp nhân TM01 và đơn vị tiền tệ VND.
- Mã lô và mã lệnh không trùng với lần gửi trước ngoài chủ đích retry.
- Tổng số tiền ở header/trailer khớp tổng các dòng.
- Mỗi dòng có người thụ hưởng, hóa đơn, số tiền, tiền tệ và tham chiếu.
- Không có hóa đơn bị chọn hai lần hoặc đã thanh toán.
- Dữ liệu người thụ hưởng đã được xác minh theo hồ sơ mẫu.
- Người lập và người duyệt là hai vai trò tách biệt.
- Tệp chỉ được định tuyến tới môi trường sandbox.

### Bảo vệ dữ liệu và quyền

Không dùng tài khoản ngân hàng thật, số thẻ, mật khẩu, khóa ký hoặc token trong ví dụ, tệp, ảnh chụp và log. Tài khoản thử phải được quản lý riêng, quyền tối thiểu và có thời hạn. Nếu cần kiểm tra cấu trúc dữ liệu, dùng mã giả lập thay cho số tài khoản thật.

Nhóm vận hành chỉ được retry lệnh trong phạm vi quyền. Việc sửa người thụ hưởng, phê duyệt thanh toán, điều chỉnh công nợ và xác nhận sao kê phải có vai trò phù hợp. Người quản trị kỹ thuật không mặc nhiên có quyền phê duyệt nghiệp vụ.

### Lưu vết không thể thay thế bằng ảnh màn hình đơn lẻ

Bằng chứng cần có mã tham chiếu, bản phiên, thời gian, người thực hiện, trạng thái trước/sau và dữ liệu đầu vào. Ảnh chụp chỉ là bằng chứng bổ trợ; log, bản ghi lệnh, kết quả xử lý và sao kê giả lập phải liên kết được.

## 14. Bộ kịch bản SIT/UAT cho PAY-08

Các kịch bản dưới đây dùng cùng dữ liệu và tình huống PAY-08; mỗi lần chạy cần reset dữ liệu hoặc dùng bộ dữ liệu có mã riêng để tránh cộng dồn kết quả.

| Test ID | Kịch bản | Kết quả mong đợi | Bằng chứng chính |
|---|---|---|---|
| PAY-SIT-01 | Lập PAY-08 gồm P1 10 triệu và P2 1 triệu | Tổng tệp 11 triệu, đúng 2 lệnh, đúng hóa đơn | Tệp, bảng phân bổ, kiểm soát tổng |
| PAY-SIT-02 | NV-LAP cố tự phê duyệt PAY-08 | Bị chặn theo SoD | Log quyền và lịch sử duyệt |
| PAY-SIT-03 | ACK-08 xác nhận đã nhận tệp | P1/P2 vẫn chờ kết quả, chưa tự giảm công nợ | ACK, trạng thái tệp và dòng |
| PAY-SIT-04 | P1 mất phản hồi, P2 bị từ chối | P1 UNKNOWN, P2 REJECTED | Log timeout và thông báo từ chối |
| PAY-SIT-05 | BK-81 ghi nợ 10 triệu cho P1 | P1 đối soát thành công, không gửi lại | Sao kê, tham chiếu P1, phân bổ IV-81/IV-82 |
| PAY-SIT-06 | Sửa mã VC-01 và tạo PAY-08R chỉ có P2R | P2 giữ REJECTED, P2R tham chiếu P2 | Tệp PAY-08R, phê duyệt và lịch sử mã |
| PAY-SIT-07 | BK-82 ghi nợ 1 triệu cho P2R | IN-08 được thanh toán một lần | Sao kê BK-82 và phân bổ IN-08 |
| PAY-SIT-08 | Gửi lại cùng thông báo BK-82 | Không tạo dòng sao kê, bút toán hoặc phân bổ thứ hai | Event ID, log dedup và số dư sau xử lý |
| PAY-SIT-09 | Đối soát tổng cuối | Hai dòng sao kê, tổng 11 triệu | Báo cáo invoice–instruction–statement |
| PAY-UAT-01 | Người dùng tài chính xem lịch sử PAY-08/PAY-08R | Phân biệt được lệnh gốc, lệnh bị từ chối và lệnh thay thế | Audit trail và màn hình tra cứu |
| PAY-UAT-02 | Kế toán xác nhận công nợ cuối | IV-81, IV-82, IN-08 được phân bổ đúng; không dư/thiếu | Báo cáo công nợ và sign-off |

### Tiêu chí PASS tổng thể

- Tổng lô PAY-08 được duyệt là 11.000.000 VND.
- ACK-08 không làm hai lệnh tự động chuyển thành thanh toán thành công.
- P1 chỉ có một lần ghi nợ 10.000.000 VND, đối soát qua BK-81.
- P2 bị từ chối, không ghi giảm IN-08.
- PAY-08R chỉ chứa P2R trị giá 1.000.000 VND và tham chiếu P2.
- BK-82 chỉ tạo một dòng sao kê có hiệu lực dù thông báo được gửi lại.
- Tổng ghi nợ ngân hàng là 11.000.000 VND, gồm hai dòng.
- Tổng công nợ của ba hóa đơn được thanh toán đúng một lần.
- Lịch sử lệnh, tệp, phản hồi và sao kê còn truy xuất được.
- Không có dữ liệu tài khoản hoặc xác thực ngân hàng thật trong môi trường thử.

## 15. Bằng chứng nghiệm thu cần lưu

Một hồ sơ nghiệm thu đầy đủ nên chứa:

| Nhóm bằng chứng | Nội dung |
|---|---|
| Yêu cầu | Yêu cầu nghiệp vụ về lập tệp, xử lý từ chối, retry và đối soát |
| Dữ liệu kiểm thử | Hóa đơn IV-81, IV-82, IN-08; người thụ hưởng NCC-08, VC-01; tiền tệ VND |
| Tệp gốc | PAY-08 và bản đã duyệt |
| Xác nhận nhận tệp | ACK-08 cùng thời gian và mã tương quan |
| Phản hồi dòng | P2 bị từ chối, P1 không nhận phản hồi |
| Tra cứu/đối soát | Bằng chứng P1 chưa bị gửi lại và BK-81 xác nhận ghi nợ |
| Tệp thay thế | PAY-08R chỉ có P2R, tham chiếu P2 |
| Sao kê | BK-81, BK-82 và log thông báo BK-82 gửi lặp |
| Kết quả công nợ | Phân bổ ba hóa đơn và số dư cuối |
| Phân quyền | Bằng chứng tách NV-LAP/NV-DUYET |
| Log tích hợp | Correlation ID, event ID, retry, dedup và lỗi |
| Sign-off | Người xác nhận nghiệp vụ, kế toán, tích hợp và kiểm soát |

### Mẫu biên bản nghiệm thu

~~~text
TEST / UAT ID:
WAVE / PHÁP NHÂN / MÔI TRƯỜNG:
ERP VERSION / BANK SIMULATOR VERSION:
BATCH ID:
INSTRUCTION ID:
ORIGINAL REFERENCE:
INVOICE REFERENCES:
CURRENCY / AMOUNT:
EXPECTED RESULT:
ACTUAL RESULT:
FILE ACKNOWLEDGEMENT:
LINE-LEVEL RESPONSE:
BANK STATEMENT REFERENCE:
DUPLICATE NOTIFICATION TEST:
AP ALLOCATION RESULT:
CONTROL TOTAL BEFORE / AFTER:
EVIDENCE LINKS / RUN ID / TIMESTAMP:
DEFECT / EXCEPTION:
BUSINESS OWNER SIGN-OFF:
FINANCE OWNER SIGN-OFF:
INTEGRATION / CONTROL OWNER SIGN-OFF:
STATUS: PASS / FAIL / BLOCKED / NOT RUN
~~~

Không ghi PASS nếu chỉ có ACK-08. Không ghi PASS nếu thiếu BK-81 hoặc BK-82, hoặc chưa chứng minh thông báo BK-82 lặp không tạo giao dịch thứ hai.

## 16. Xử lý ngoại lệ và điều kiện dừng

| Dấu hiệu | Xử lý cần thực hiện |
|---|---|
| Tổng tệp không khớp tổng dòng | Dừng gửi, kiểm tra file và dữ liệu nguồn |
| Mã người thụ hưởng sai | Giữ lệnh REJECTED, xác minh dữ liệu rồi tạo lệnh thay thế |
| Mất phản hồi sau gửi | Giữ UNKNOWN, tra cứu/đối soát trước khi retry |
| Sao kê không khớp mã lệnh | Đưa vào hàng chờ ngoại lệ, không tự phân bổ |
| Cùng thông báo nhưng số tiền khác | Chặn, bảo toàn bản gốc và điều tra |
| Một hóa đơn bị gắn vào hai lệnh thành công | Dừng phân bổ tiếp, đối soát và xử lý trùng |
| Thông báo lặp | Deduplicate theo định danh sự kiện/giao dịch |
| Người lập tự duyệt | Chặn theo phân quyền, ghi audit |
| Phát hiện tuyến gửi ra ngân hàng thật | Dừng thử nghiệm và xử lý theo quy trình an toàn của tổ chức |

### Khi nào phải giữ trạng thái UNKNOWN?

Khi không có phản hồi cuối và chưa có bằng chứng đủ để kết luận ngân hàng đã xử lý hoặc từ chối, trạng thái phải tiếp tục là UNKNOWN/PENDING_RECONCILIATION. Không ép trạng thái thành REJECTED chỉ để tạo nút retry.

Nếu sao kê có khoản ghi nợ nhưng thiếu tham chiếu, chưa đủ để tự ghép chỉ bằng số tiền. Cần xác minh thêm tài khoản giả lập, thời điểm, người thụ hưởng, giao dịch nguồn và quy tắc ghép đã phê duyệt.

## 17. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Xem ACK tệp là thanh toán thành công | Giảm công nợ trước khi có kết quả từng lệnh | Tách file status, line status và bank status |
| Gửi lại cả lô khi chỉ một dòng bị từ chối | Thanh toán trùng dòng đã thành công | Retry ở cấp instruction |
| Xem timeout là từ chối | Có thể gửi lại khoản đã được ngân hàng xử lý | Dùng UNKNOWN và tra cứu trước |
| Sửa đè lệnh cũ | Mất lịch sử và không kiểm toán được | Tạo lệnh mới có original reference |
| Tạo hóa đơn mới để thử lại | Tăng công nợ sai | Giữ hóa đơn gốc, chỉ thay lệnh thanh toán |
| Ghi giảm công nợ khi gửi tệp | Công nợ sai khi ngân hàng từ chối | Chốt sự kiện kế toán theo chính sách và đối soát |
| Xử lý BK-82 lặp như giao dịch mới | Ghi nợ và giảm công nợ hai lần | Idempotency và event dedup |
| Chống trùng chỉ theo số tiền/ngày | Có thể chặn nhầm giao dịch hợp lệ | Dùng ID giao dịch hoặc khóa kết hợp đã duyệt |
| Cho người lập tự duyệt | Mất kiểm soát độc lập | SoD và kiểm tra quyền âm tính |
| Dùng dữ liệu tài khoản thật trong sandbox | Rủi ro dữ liệu và thanh toán ngoài ý muốn | Mã giả lập và endpoint sandbox |
| Không lưu phân bổ P1 tới hai hóa đơn | Không xác định hóa đơn nào đã được thanh toán | Lưu allocation detail và đối soát |
| Không kiểm thử thông báo đến lặp | Lỗi chỉ xuất hiện khi vận hành thật | SIT cho duplicate event và replay |

## 18. Bài tập vận dụng

### Đề bài

Dựa trên PAY-08:

- P1 thanh toán IV-81 và IV-82 tổng 10.000.000 VND.
- P2 thanh toán IN-08 1.000.000 VND.
- PAY-08 có tổng 11.000.000 VND và được NV-DUYET phê duyệt.
- ACK-08 xác nhận đã nhận tệp.
- Phản hồi P1 bị mất, P2 bị từ chối do mã người thụ hưởng sai.
- BK-81 ghi nợ 10.000.000 VND cho P1.
- PAY-08R chỉ có P2R, tham chiếu P2, sau khi mã người thụ hưởng được sửa và phê duyệt.
- BK-82 ghi nợ 1.000.000 VND cho P2R; cùng thông báo BK-82 được gửi lại.

Hãy trả lời:

1. Trạng thái chính xác của PAY-08, P1 và P2 ngay sau ACK-08 và sau sự kiện 09:03 là gì?
2. Vì sao không được gửi lại P1 hoặc toàn bộ PAY-08 khi phản hồi P1 bị mất?
3. Hóa đơn IN-08 được xử lý thế nào sau khi P2 bị từ chối?
4. Những thông tin nào cần giữ trong P2R để liên kết với P2 mà vẫn bảo toàn lịch sử?
5. Khi BK-82 được gửi lại, ERP phải xử lý ở lớp thông điệp, sao kê và công nợ ra sao?
6. Lập bảng đối soát cuối cùng theo từng hóa đơn, từng lệnh và từng dòng sao kê.
7. Nêu tối thiểu năm bằng chứng cần có để nghiệm thu tình huống.

### Gợi ý tự đối chiếu

- Ngay sau ACK-08: file đã được nhận; P1 và P2 vẫn chờ kết quả. Sau 09:03: P1 UNKNOWN, P2 REJECTED.
- P1 không được gửi lại vì BK-81 đã xác nhận khoản ghi nợ 10.000.000 VND. Timeout không chứng minh thất bại.
- IN-08 tiếp tục mở 1.000.000 VND khi P2 bị từ chối; không tạo hóa đơn mới.
- P2R là instruction ID mới, thuộc PAY-08R, tham chiếu P2, giữ nguyên hóa đơn IN-08, số tiền 1.000.000 VND và mã thụ hưởng đã được xác minh.
- BK-82 lần đầu tạo một dòng sao kê có hiệu lực; thông báo lặp được nhận diện theo event/transaction ID và không tạo thêm dòng hoặc bút toán.
- Đối soát: IV-81 6.000.000 và IV-82 4.000.000 được thanh toán bởi P1/BK-81; IN-08 1.000.000 được thanh toán bởi P2R/BK-82. Tổng ba hóa đơn, hai lệnh thành công và hai dòng ghi nợ đều là 11.000.000 VND.
- Bằng chứng có thể gồm PAY-08, ACK-08, phản hồi từ chối P2, log timeout P1, BK-81, PAY-08R, phê duyệt NV-DUYET, BK-82 và log dedup thông báo lặp, báo cáo phân bổ công nợ.

## 19. Checklist nghiệm thu

### Trước khi gửi tệp

- [ ] Chọn đúng pháp nhân và môi trường giả lập.
- [ ] Hóa đơn IV-81, IV-82, IN-08 còn mở và không bị chọn trùng.
- [ ] P1/P2 đúng người thụ hưởng, số tiền, tiền tệ và tham chiếu.
- [ ] Tổng các hóa đơn và tổng tệp cùng bằng 11.000.000 VND.
- [ ] NV-LAP và NV-DUYET tách biệt.
- [ ] Không có thông tin tài khoản hoặc xác thực thật.

### Sau khi ngân hàng giả lập phản hồi

- [ ] ACK-08 chỉ xác nhận đã nhận tệp.
- [ ] P1 được giữ UNKNOWN khi mất phản hồi.
- [ ] P2 được ghi REJECTED và IN-08 còn mở.
- [ ] BK-81 được ghép đúng với P1 và hai hóa đơn NCC-08.
- [ ] P1 không được gửi lại.

### Sau khi gửi PAY-08R

- [ ] Chỉ có P2R trong PAY-08R.
- [ ] P2R tham chiếu P2, không tạo hóa đơn mới.
- [ ] Mã người thụ hưởng được sửa có bằng chứng xác minh.
- [ ] PAY-08R được NV-DUYET phê duyệt.
- [ ] BK-82 khớp P2R và IN-08.
- [ ] Thông báo BK-82 gửi lại không tạo giao dịch thứ hai.

### Trước khi ký nghiệm thu

- [ ] Chỉ có hai dòng ghi nợ ngân hàng có hiệu lực.
- [ ] Tổng ghi nợ là 11.000.000 VND.
- [ ] Ba hóa đơn được phân bổ đúng một lần.
- [ ] P2 vẫn giữ lịch sử từ chối; P2R giữ liên kết về P2.
- [ ] Log, bản tệp, ACK, phản hồi và sao kê có thể truy vết.
- [ ] Người nghiệp vụ, kế toán, tích hợp và kiểm soát đã xác nhận phạm vi của mình.

## 20. Ghi nhớ

Nghiệm thu một tệp thanh toán bị từ chối một phần đòi hỏi ERP phân biệt **tệp đã nhận**, **kết quả từng lệnh** và **khoản ghi nợ đã đối soát**. Trong PAY-08, P1 mất phản hồi nhưng được xác nhận bằng BK-81 nên không gửi lại; P2 bị từ chối nên giữ lịch sử, còn IN-08 được thanh toán bằng P2R trong PAY-08R. Thông báo BK-82 gửi lặp không được tạo thêm dòng sao kê hoặc bút toán.

Kết quả chỉ đáng tin khi số hóa đơn, lệnh thanh toán và sao kê khớp nhau; phân quyền lập/duyệt được kiểm soát; mọi lần gửi, từ chối, sửa, retry và đối soát có dấu vết. Đây là điều kiện quan trọng để kiểm thử tích hợp tài chính, triển khai nhiều pháp nhân, chuyển đổi hệ thống và bàn giao vận hành ERP an toàn.

